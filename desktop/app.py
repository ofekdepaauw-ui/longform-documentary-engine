"""Native Windows desktop launcher and frozen --worker dispatcher for Documentary Studio."""
from __future__ import annotations

import argparse
import os
import runpy
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any

if not getattr(sys, "frozen", False):
    _REPO_ROOT = str(Path(__file__).resolve().parent.parent)
    if _REPO_ROOT not in sys.path:
        sys.path.insert(0, _REPO_ROOT)

from studio.server import StudioApp
from studio.settings import apply_settings_to_env, bootstrap_workspace


def _bundle_root() -> Path:
    env_b = os.environ.get("STUDIO_BUNDLE", "").strip()
    if env_b:
        return Path(env_b).resolve()
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)).resolve()


def _workspace_root(default_cwd: bool = False) -> Path:
    env_w = os.environ.get("STUDIO_WORKSPACE", "").strip()
    if env_w:
        return Path(env_w).resolve()
    if default_cwd:
        return Path.cwd().resolve()
    return (Path.home() / "Documents" / "Documentary Studio").resolve()


def _ensure_library_helpers(bundle: Path, ws: Path) -> None:
    """Copy small JS/JSON assets that tools/auto.py reads relative to ROOT."""
    for rel in ("library/kit.js", "library/auto-sounds.json"):
        src = bundle / rel
        dst = ws / rel
        if src.is_file() and not src.is_symlink() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def _patch_frozen_subprocess(ws: Path, bundle: Path) -> None:
    """Redirect frozen sys.executable calls back through --worker instead of opening a new GUI."""
    real_run = subprocess.run

    def _wrapped_run(cmd: Any, *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and str(cmd[0]) == sys.executable:
            first = str(cmd[1]).replace("\\", "/")
            if first in ("tools/claims.py", "tools/lines.py") or first.endswith(("/tools/claims.py", "/tools/lines.py")):
                kind = ["check", "claims"] if first.endswith("claims.py") else ["lines"]
                cmd = [sys.executable, "--worker", *kind, *[str(x) for x in cmd[2:]]]
            elif len(cmd) >= 3 and first == "-m" and str(cmd[2]) == "yt_dlp":
                cmd = [sys.executable, "--worker", "ytdlp", *[str(x) for x in cmd[3:]]]
            env = dict(kwargs.get("env") or os.environ)
            env.setdefault("STUDIO_WORKSPACE", str(ws))
            env.setdefault("STUDIO_BUNDLE", str(bundle))
            kwargs["env"] = env
            if os.name == "nt":
                kwargs.setdefault("creationflags", getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return real_run(cmd, *args, **kwargs)

    subprocess.run = _wrapped_run  # type: ignore[assignment]


def _run_check(argv: list[str], ws: Path, bundle: Path) -> int:
    tools_dir = str(bundle / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)

    if len(argv) == 1:
        # Smoke test: verify bundled modules and assets can be loaded cleanly.
        for rel in ("studio/static/index.html", "library/kit.js", "tools/gate.py"):
            asset = bundle / rel
            if not asset.is_file():
                print(f"MISSING_ASSET={rel}", file=sys.stderr, flush=True)
                return 1
        import studio.cloud  # noqa: F401
        import studio.jobs  # noqa: F401
        import studio.server  # noqa: F401
        import studio.settings  # noqa: F401
        import studio.ultron_bridge  # noqa: F401
        import ultron.agent  # noqa: F401

        for mod_name in ("episode", "lines", "auto", "ready", "story", "claims", "check_scenes", "gate", "brain", "webfetch"):
            __import__(mod_name)
        if getattr(sys, "frozen", False):
            import webview  # noqa: F401
            import yt_dlp

            yt_dlp.YoutubeDL({"quiet": True})
        else:
            try:
                import yt_dlp  # noqa: F401
            except ImportError:
                print("yt_dlp=missing", flush=True)
        print("DESKTOP_SMOKE_OK", flush=True)
        return 0

    if len(argv) < 3:
        print("Usage: --worker check <claims|story|scenes> <episode_dir>", file=sys.stderr, flush=True)
        return 2

    check_name = argv[1].strip().lower()
    ep_path = Path(argv[2]).resolve()
    import episode

    episode.ROOT = ws
    if check_name == "claims":
        import claims

        claims.main(str(ep_path))
        return 0
    if check_name == "story":
        import story

        md = (ep_path / "script.md").read_text(encoding="utf-8-sig")
        for k, v in story.measure(story.spoken(md)).items():
            print(f"{k:42} {v:>6}   breakout videos {story.REF[k]}", flush=True)
        return 0
    if check_name == "scenes":
        import check_scenes

        return 1 if check_scenes.check(str(ep_path)) else 0

    print(f"Unknown check: {check_name!r}", file=sys.stderr, flush=True)
    return 2


def run_worker(argv: list[str]) -> int:
    """Execute bundled CLI tasks inside the frozen app without requiring system Python."""
    if not argv:
        print("Missing worker command.", file=sys.stderr, flush=True)
        return 2

    apply_settings_to_env(overwrite=False)
    ws = _workspace_root(default_cwd=True)
    bundle = _bundle_root()
    os.environ.setdefault("STUDIO_WORKSPACE", str(ws))
    os.environ.setdefault("STUDIO_BUNDLE", str(bundle))

    tools_dir = str(bundle / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)

    kind = argv[0].strip().lower()
    try:
        if kind == "check":
            return _run_check(argv, ws, bundle)

        if kind == "cloud":
            from studio.cloud import main as cloud_main

            cloud_main(argv[1:])
            return 0

        if kind == "lines":
            if len(argv) < 2:
                print("Usage: --worker lines <episode_dir>", file=sys.stderr, flush=True)
                return 2
            import episode
            import lines

            episode.ROOT = ws
            lines.main(argv[1])
            return 0

        if kind == "auto":
            _ensure_library_helpers(bundle, ws)
            import auto
            import episode

            episode.ROOT = ws
            auto.ROOT = ws
            if getattr(sys, "frozen", False):
                _patch_frozen_subprocess(ws, bundle)
            parser = argparse.ArgumentParser(prog="auto.py")
            arg = parser.add_argument
            arg("topic", nargs="?", default="")
            arg("--id", default="")
            arg("--mode", choices=["auto", "ready"])
            arg("--script", default="")
            arg("--script-text", default="")
            arg("--title", default="")
            arg("--until", choices=["script", "shots", "voice"])
            arg("--no-ai", action="store_true")
            arg("--minutes", type=float, default=0)
            arg("--links", default="")
            arg("--rounds", type=int, default=5)
            arg("--accept", action="store_true")
            auto.main(parser.parse_args(argv[1:]))
            return 0

        if kind in ("topics", "audit"):
            script_name = "topics.py" if kind == "topics" else "audit.py"
            script_path = bundle / "research" / script_name
            if not script_path.is_file():
                print(f"Bundled research script missing: {script_name}", file=sys.stderr, flush=True)
                return 1
            if getattr(sys, "frozen", False):
                _patch_frozen_subprocess(ws, bundle)
            old_argv = sys.argv
            sys.argv = [str(script_path), *argv[1:]]
            try:
                runpy.run_path(str(script_path), run_name="__main__")
            finally:
                sys.argv = old_argv
            return 0

        if kind == "ytdlp":
            import yt_dlp

            yt_dlp.main(argv[1:])
            return 0

        print(f"Unknown worker kind: {kind!r}", file=sys.stderr, flush=True)
        return 2
    except SystemExit as exc:
        if exc.code is None:
            return 0
        if isinstance(exc.code, int):
            return exc.code
        print(str(exc.code), file=sys.stderr, flush=True)
        return 1


def _start_server(app: StudioApp) -> Any:
    last_err: OSError | None = None
    for port in range(8765, 8800):
        try:
            return app.start(port)
        except OSError as exc:
            last_err = exc
    raise RuntimeError(f"Could not bind Documentary Studio on ports 8765-8799: {last_err}")


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        return run_worker(sys.argv[2:])

    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    bundle_root = _bundle_root()
    workspace_root = _workspace_root(default_cwd=False)
    bootstrap_workspace(bundle_root, workspace_root)
    _ensure_library_helpers(bundle_root, workspace_root)
    os.environ["STUDIO_WORKSPACE"] = str(workspace_root)
    os.environ["STUDIO_BUNDLE"] = str(bundle_root)
    apply_settings_to_env(overwrite=False)

    app = StudioApp(workspace_root, port=8765, bundle_root=bundle_root, desktop_mode=True)
    srv = _start_server(app)
    url = f"http://127.0.0.1:{app.port}/"
    server_thread = threading.Thread(target=srv.serve_forever, daemon=True)
    server_thread.start()

    try:
        try:
            import webview

            webview.create_window(
                "Documentary Studio",
                url,
                width=1360,
                height=840,
                min_size=(1024, 660),
            )
            try:
                webview.start(gui="edgechromium")
            except Exception:
                webview.start()
        except Exception as exc:
            print(f"Native WebView unavailable ({exc}); opening default browser at {url}", file=sys.stderr, flush=True)
            webbrowser.open(url)
            server_thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        app.jobs.stop()
        srv.shutdown()
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
