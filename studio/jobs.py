"""Single-job background pipeline runner for Local Documentary Studio (safe for 16 GB RAM)."""
from __future__ import annotations

import collections
import importlib.util
import os
import re
import signal
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

EPISODE_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,60}")
STILLS_SPEC = re.compile(r"\d+(,\d+){0,11}")


class JobError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class JobManager:
    """Runs at most one documentary pipeline subprocess at a time with live log streaming."""

    def __init__(self, root: Path, bundle_root: Path | None = None) -> None:
        self.root = root.resolve()
        self.bundle_root = (bundle_root or self.root).resolve()
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._current: dict[str, Any] | None = None
        self._logs: collections.deque[str] = collections.deque(maxlen=2000)

    def _script_path(self, script_rel: str) -> Path:
        local = self.root / script_rel
        return local if local.is_file() else (self.bundle_root / script_rel)

    def _py_worker(self, kind: str, script_rel: str, args: list[str]) -> list[str]:
        if getattr(sys, "frozen", False):
            return [sys.executable, "--worker", kind, *args]
        return [sys.executable, str(self._script_path(script_rel)), *args]

    def _episode_dir(self, episode: str) -> Path:
        if not isinstance(episode, str) or not EPISODE_NAME.fullmatch(episode):
            raise JobError("Invalid episode name.")
        ep_home = (self.root / "episodes").resolve()
        raw = self.root / "episodes" / episode
        if raw.is_symlink() or not raw.is_dir() or raw.resolve().parent != ep_home:
            raise JobError(f"Episode folder not found: {episode}", 404)
        return raw.resolve()

    def build_command(self, spec: dict[str, Any]) -> tuple[list[str], str, str, dict[str, str]]:
        action = str(spec.get("action") or "").strip().lower()
        ep_id = str(spec.get("episode") or "").strip()
        frozen = bool(getattr(sys, "frozen", False))
        env = dict(os.environ)
        env["PYTHONUNBUFFERED"] = "1"
        env["HF_HUB_DISABLE_TELEMETRY"] = "1"
        env["STUDIO_WORKSPACE"] = str(self.root)
        env["STUDIO_BUNDLE"] = str(self.bundle_root)
        if "NODE_PATH" not in env and (self.root / "node_modules").is_dir():
            env["NODE_PATH"] = str(self.root / "node_modules")

        low_ram = bool(spec.get("low_ram", True))
        if low_ram:
            try:
                req_workers = int(spec.get("workers") or 1)
            except (TypeError, ValueError):
                req_workers = 1
            env["RENDER_WORKERS"] = str(req_workers if req_workers in (1, 2) else 1)
            env["VOICE_LOW_RAM"] = "1"
            env.setdefault("OMP_NUM_THREADS", "2")
            env.setdefault("MKL_NUM_THREADS", "2")
        else:
            env.pop("VOICE_LOW_RAM", None)

        if action == "cloud_render":
            mode = str(spec.get("mode") or "ready-made").strip().lower()
            if mode not in ("ready-made", "automated"):
                raise JobError("Mode must be 'automated' or 'ready-made'.")
            base = [sys.executable, "--worker", "cloud"] if frozen else [sys.executable, "-m", "studio.cloud"]
            cmd = [*base, "render", "--mode", mode, "--root", str(self.root), "--tools-root", str(self.bundle_root)]
            if ep_id:
                self._episode_dir(ep_id)
                cmd += ["--episode", ep_id]
            elif mode == "ready-made":
                raise JobError("Ready-made cloud render needs an episode ID.")
            try:
                minutes = max(1, min(int(spec.get("minutes") or 10), 60))
                rounds = max(1, min(int(spec.get("rounds") or 3), 15))
            except (TypeError, ValueError) as exc:
                raise JobError("Minutes and rounds must be integers.") from exc
            voice = str(spec.get("voice") or "jett").strip().lower()
            if voice not in ("jett", "fast"):
                raise JobError("Voice must be 'jett' or 'fast'.")
            takes = str(spec.get("takes") or "2").strip()
            if takes not in ("2", "4"):
                raise JobError("Takes must be '2' or '4'.")
            cmd += ["--minutes", str(minutes), "--rounds", str(rounds), "--voice", voice, "--takes", takes]
            topic = str(spec.get("topic") or "").strip()
            if mode == "automated" and not ep_id and topic:
                cmd += ["--topic", topic]
            links = " ".join(str(spec.get("links") or "").split())
            if links:
                cmd += ["--links", links]
            if spec.get("accept"):
                cmd.append("--accept")
            return cmd, ep_id or "cloud", "render in cloud (GitHub Actions)", env

        if action == "cloud_download":
            if not ep_id or not EPISODE_NAME.fullmatch(ep_id):
                raise JobError("Invalid episode name.")
            base = [sys.executable, "--worker", "cloud"] if frozen else [sys.executable, "-m", "studio.cloud"]
            cmd = [*base, "download", "--episode", ep_id, "--root", str(self.root), "--tools-root", str(self.bundle_root)]
            return cmd, ep_id, "download cloud film", env

        if action == "research_topics":
            if importlib.util.find_spec("yt_dlp") is None:
                raise JobError("Install yt-dlp first: python3 -m pip install --break-system-packages yt-dlp")
            out_dir = self.root / "research/out"
            out_dir.mkdir(parents=True, exist_ok=True)
            formats = bool(spec.get("formats"))
            src = self.root / ("research/formats.txt" if formats else "research/topics.txt")
            dst = out_dir / ("formats.csv" if formats else "topics.csv")
            args = [str(src), str(dst)] + (["formats"] if formats else [])
            cmd = self._py_worker("topics", "research/topics.py", args)
            return cmd, "research", "scan breakout formats" if formats else "scan breakout topics", env

        if action == "research_channels":
            if importlib.util.find_spec("yt_dlp") is None:
                raise JobError("Install yt-dlp first: python3 -m pip install --break-system-packages yt-dlp")
            out_dir = self.root / "research/out"
            out_dir.mkdir(parents=True, exist_ok=True)
            args = [str(self.root / "research/channels.txt"), str(out_dir / "channels.json")]
            cmd = self._py_worker("audit", "research/audit.py", args)
            return cmd, "research", "audit competitor channels", env

        if action == "auto":
            mode = str(spec.get("mode") or "automated").strip().lower()
            if mode not in ("automated", "ready-made"):
                raise JobError("Mode must be 'automated' or 'ready-made'.")
            args = []
            until = str(spec.get("until") or "").strip().lower()
            if until in ("shots", "voice", "script"):
                args += ["--until", until]
            if mode == "ready-made":
                if not ep_id:
                    raise JobError("Ready-made mode needs an episode ID.")
                self._episode_dir(ep_id)
                args += ["--mode", "ready", f"--id={ep_id}"]
                if spec.get("no_ai"):
                    args.append("--no-ai")
                label = "plan storyboard & assets" if until == "shots" else "build upload kit" if not until else f"auto ({until})"
                return self._py_worker("auto", "tools/auto.py", args), ep_id, label, env
            if ep_id:
                self._episode_dir(ep_id)
                args.append(f"--id={ep_id}")
            if not ep_id or spec.get("minutes") is not None:
                try:
                    minutes = max(1, min(int(spec.get("minutes") or 10), 60))
                except (TypeError, ValueError) as exc:
                    raise JobError("Minutes must be an integer.") from exc
                args.append(f"--minutes={minutes}")
            if not ep_id or spec.get("rounds") is not None:
                try:
                    rounds = max(1, min(int(spec.get("rounds") or 5), 15))
                except (TypeError, ValueError) as exc:
                    raise JobError("Rounds must be an integer.") from exc
                args.append(f"--rounds={rounds}")
            links = " ".join(str(spec.get("links") or "").split())
            if links:
                args.append(f"--links={links}")
            if spec.get("accept"):
                args.append("--accept")
            if spec.get("no_ai"):
                args.append("--no-ai")
            topic = str(spec.get("topic") or "").strip()
            if topic or not ep_id:
                args += ["--", topic]
            label = "plan storyboard & assets" if until == "shots" and ep_id else "build upload kit" if not until and ep_id else "auto (automated)"
            return self._py_worker("auto", "tools/auto.py", args), ep_id or "new-film", label, env

        ep = self._episode_dir(ep_id)
        if frozen and action in ("run", "qc", "stills"):
            raise JobError(
                "Local voice & video rendering isn't bundled in the lightweight Windows desktop app — "
                "click 'Render in Cloud (GitHub Actions)' below (~80 MB RAM, free on public repo)."
            )
        if action == "run":
            cmd = [sys.executable, str(self._script_path("tools/run.py")), str(ep)]
            if str(spec.get("until") or "").strip().lower() == "voice":
                cmd += ["--until", "voice"]
                return cmd, ep_id, "record voice", env
            return cmd, ep_id, "render & mix", env
        if action == "lines":
            return self._py_worker("lines", "tools/lines.py", [str(ep)]), ep_id, "split script lines", env
        if action == "qc":
            return [sys.executable, str(self._script_path("tools/qc.py")), str(ep)], ep_id, "quality check", env
        if action == "stills":
            stills = str(spec.get("stills") or "").strip()
            if not STILLS_SPEC.fullmatch(stills):
                raise JobError("Stills must be 1 to 12 comma-separated shot numbers (for example: 1,5,12).")
            return ["node", str(self._script_path("engine/render.js")), str(ep), "--stills", stills], ep_id, f"stills ({stills})", env
        raise JobError(f"Unsupported action: {action!r}")

    def start(self, spec: dict[str, Any]) -> dict[str, Any]:
        cmd, episode, label, env = self.build_command(spec)
        with self._lock:
            if self._current and self._current["status"] == "running":
                raise JobError("Another studio job is already running. Wait for it to finish or stop it first.", 409)
            self._logs.clear()
            job = {
                "id": uuid.uuid4().hex[:12],
                "episode": episode,
                "action": label,
                "status": "running",
                "started_at": time.time(),
                "finished_at": None,
                "returncode": None,
            }
            self._current = job
            self._logs.append(f"$ {label} [{episode}]")
            try:
                popen_kwargs: dict[str, Any] = {
                    "cwd": self.root,
                    "stdout": subprocess.PIPE,
                    "stderr": subprocess.STDOUT,
                    "text": True,
                    "errors": "replace",
                    "bufsize": 1,
                    "env": env,
                }
                if os.name == "nt":
                    popen_kwargs["creationflags"] = (
                        getattr(subprocess, "CREATE_NO_WINDOW", 0)
                        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                    )
                else:
                    popen_kwargs["start_new_session"] = True
                proc = subprocess.Popen(cmd, **popen_kwargs)
            except OSError as exc:
                job["status"] = "failed"
                job["finished_at"] = time.time()
                job["returncode"] = -1
                self._logs.append(f"Failed to start: {exc}")
                return self._current_locked()
            self._proc = proc
            t = threading.Thread(target=self._watch, args=(job["id"], proc), daemon=True)
            t.start()
            return self._current_locked()

    def _watch(self, job_id: str, proc: subprocess.Popen[str]) -> None:
        try:
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line = raw_line.rstrip("\r\n")
                with self._lock:
                    if self._current and self._current["id"] == job_id:
                        self._logs.append(line[:2000])
        finally:
            if proc.stdout is not None:
                proc.stdout.close()
            code = proc.wait()
            with self._lock:
                if self._current and self._current["id"] == job_id:
                    if self._current["status"] == "running":
                        if code == 0:
                            self._current["status"] = "done"
                        elif code == 3:
                            self._current["status"] = "waiting"
                        else:
                            self._current["status"] = "failed"
                    self._current["returncode"] = code
                    self._current["finished_at"] = time.time()
                if self._proc is proc:
                    self._proc = None

    def stop(self) -> dict[str, Any]:
        with self._lock:
            proc = self._proc
            job = self._current
            if not proc or not job or job["status"] != "running":
                return self._current_locked()
            job["status"] = "stopped"
            self._logs.append("--- Stopping job cleanly (finished work is kept) ---")
        try:
            if os.name == "nt":
                proc.terminate()
            else:
                os.killpg(proc.pid, signal.SIGTERM)
        except OSError:
            pass
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            time.sleep(0.1)
        if proc.poll() is None:
            try:
                if os.name == "nt":
                    proc.kill()
                else:
                    os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
        return self.current()

    def _current_locked(self) -> dict[str, Any]:
        if not self._current:
            return {"status": "idle", "logs": []}
        return {**self._current, "logs": list(self._logs)}

    def current(self) -> dict[str, Any]:
        with self._lock:
            return self._current_locked()
