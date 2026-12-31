"""GitHub Actions cloud render & release download helper for Local Documentary Studio.

Uses the authenticated `gh` CLI and `git` with zero shell=True, strict episode validation,
and safe text-only syncing (never uploads performance.json, secrets, backups, or large binaries).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

EPISODE_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,60}")
SYNC_SKIP_DIRS = frozenset({
    "voice",
    "shots",
    "upload",
    "preview",
    "review",
    ".ultron-backups",
    "__pycache__",
})
SYNC_SKIP_FILES = frozenset({"performance.json", "run.json", ".lock"})
SYNC_SKIP_EXTS = frozenset({".mp4", ".wav", ".ogg", ".mp3", ".log", ".part", ".tmp"})


def _run_cmd(args: list[str], cwd: Path, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        errors="replace",
    )


def should_sync_episode_file(rel: Path) -> bool:
    """Return True if a relative path inside episodes/<id>/ is safe to push to the films branch."""
    if not rel.parts:
        return False
    for part in rel.parts[:-1]:
        if part in SYNC_SKIP_DIRS or part.startswith("."):
            return False
    name = rel.name
    if not name or name.startswith(".") or name in SYNC_SKIP_FILES:
        return False
    if rel.suffix.lower() in SYNC_SKIP_EXTS or ".part" in name.lower():
        return False
    return True


def copy_safe_episode_files(src_ep: Path, dst_ep: Path) -> list[str]:
    """Copy safe non-binary, non-private episode files from src_ep into dst_ep."""
    copied: list[str] = []
    dst_ep.mkdir(parents=True, exist_ok=True)
    for item in sorted(src_ep.rglob("*")):
        if item.is_symlink() or not item.is_file():
            continue
        rel = item.relative_to(src_ep)
        if not should_sync_episode_file(rel):
            continue
        target = dst_ep / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)
        copied.append(rel.as_posix())
    return copied


def _parse_json_output(raw: str, default: Any) -> Any:
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return default


class CloudService:
    """Cached read-only status wrapper for GitHub Actions `make-video.yml` and releases."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self._lock = threading.Lock()
        self._repo_cache: tuple[float, dict[str, Any]] = (0.0, {})
        self._runs_cache: tuple[float, tuple[list[dict[str, Any]], list[dict[str, Any]], str]] = (0.0, ([], [], ""))

    def status(self, force: bool = False) -> dict[str, Any]:
        gh_path = shutil.which("gh")
        if not gh_path:
            return {
                "gh_installed": False,
                "gh_authenticated": False,
                "repo": "",
                "is_private": None,
                "url": "",
                "runs": [],
                "releases": [],
                "error": "",
                "setup_hint": "sudo apt update && sudo apt install -y gh && gh auth login",
            }
        try:
            auth = _run_cmd([gh_path, "auth", "status"], cwd=self.root, timeout=6)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {
                "gh_installed": True,
                "gh_authenticated": False,
                "repo": "",
                "is_private": None,
                "url": "",
                "runs": [],
                "releases": [],
                "error": str(exc),
                "setup_hint": "gh auth login",
            }
        if auth.returncode != 0:
            return {
                "gh_installed": True,
                "gh_authenticated": False,
                "repo": "",
                "is_private": None,
                "url": "",
                "runs": [],
                "releases": [],
                "error": "",
                "setup_hint": "gh auth login",
            }

        now = time.monotonic()
        with self._lock:
            repo_ts, repo_data = self._repo_cache
            runs_ts, runs_bundle = self._runs_cache
        refresh_repo = force or not repo_data or (now - repo_ts >= 60.0)
        refresh_runs = force or (now - runs_ts >= 15.0) or runs_ts == 0.0

        if refresh_repo:
            try:
                r = _run_cmd([gh_path, "repo", "view", "--json", "nameWithOwner,isPrivate,url"], cwd=self.root, timeout=10)
                parsed = _parse_json_output(r.stdout, {}) if r.returncode == 0 else {}
                if isinstance(parsed, dict):
                    repo_data = parsed
            except (OSError, subprocess.TimeoutExpired):
                repo_data = repo_data or {}
            with self._lock:
                self._repo_cache = (now, repo_data)

        runs: list[dict[str, Any]]
        releases: list[dict[str, Any]]
        err_msg: str
        if refresh_runs:
            err_parts: list[str] = []
            runs = []
            releases = []
            try:
                rr = _run_cmd(
                    [
                        gh_path,
                        "run",
                        "list",
                        "--workflow",
                        "make-video.yml",
                        "--limit",
                        "8",
                        "--json",
                        "databaseId,displayTitle,status,conclusion,createdAt,updatedAt,url",
                    ],
                    cwd=self.root,
                    timeout=12,
                )
                if rr.returncode == 0:
                    parsed_runs = _parse_json_output(rr.stdout, [])
                    if isinstance(parsed_runs, list):
                        runs = [x for x in parsed_runs if isinstance(x, dict)]
                else:
                    err_parts.append((rr.stderr or rr.stdout).strip()[:200])
            except (OSError, subprocess.TimeoutExpired) as exc:
                err_parts.append(str(exc)[:200])

            try:
                rl = _run_cmd(
                    [gh_path, "release", "list", "--limit", "20", "--json", "tagName,name,publishedAt"],
                    cwd=self.root,
                    timeout=12,
                )
                if rl.returncode == 0:
                    parsed_rel = _parse_json_output(rl.stdout, [])
                    if isinstance(parsed_rel, list):
                        releases = [x for x in parsed_rel if isinstance(x, dict)]
                elif "no releases" not in (rl.stderr or "").lower():
                    err_parts.append((rl.stderr or rl.stdout).strip()[:200])
            except (OSError, subprocess.TimeoutExpired) as exc:
                err_parts.append(str(exc)[:200])

            err_msg = " · ".join(p for p in err_parts if p)
            with self._lock:
                self._runs_cache = (now, (runs, releases, err_msg))
        else:
            runs, releases, err_msg = runs_bundle

        return {
            "gh_installed": True,
            "gh_authenticated": True,
            "repo": str(repo_data.get("nameWithOwner") or ""),
            "is_private": repo_data.get("isPrivate"),
            "url": str(repo_data.get("url") or ""),
            "runs": runs,
            "releases": releases,
            "error": err_msg,
            "setup_hint": "",
        }


def _check_episode_id(ep_id: str) -> str:
    clean = (ep_id or "").strip().lower()
    if not EPISODE_NAME.fullmatch(clean):
        raise SystemExit(f"Invalid episode name: {ep_id!r}")
    return clean


def _ensure_gh_auth(root: Path) -> str:
    gh_path = shutil.which("gh")
    if not gh_path:
        raise SystemExit("GitHub CLI (gh) is not installed. Run: sudo apt update && sudo apt install -y gh && gh auth login")
    auth = _run_cmd([gh_path, "auth", "status"], cwd=root, timeout=10)
    if auth.returncode != 0:
        raise SystemExit("GitHub CLI is not logged in. Run: gh auth login")
    return gh_path


def sync_episode_to_films(root: Path, ep_id: str) -> None:
    """Safely push episodes/<ep_id> text files to origin/films after running tools/gate.py."""
    ep_id = _check_episode_id(ep_id)
    ep_home = (root / "episodes").resolve()
    raw_ep = root / "episodes" / ep_id
    if raw_ep.is_symlink() or not raw_ep.is_dir() or raw_ep.resolve().parent != ep_home:
        raise SystemExit(f"Episode folder not found locally: episodes/{ep_id}")
    src_ep = raw_ep.resolve()

    print(f"Security gate: scanning repository before sync ({ep_id})...", flush=True)
    gate = _run_cmd([sys.executable, str(root / "tools/gate.py")], cwd=root, timeout=60)
    if gate.returncode != 0:
        raise SystemExit(f"Security gate failed; refusing to sync to GitHub:\n{(gate.stdout + gate.stderr).strip()}")

    # Warn if origin/main already has a different script.md (make-video.yml keeps main's copy on checkout).
    _run_cmd(["git", "fetch", "-q", "--depth=1", "origin", "main"], cwd=root, timeout=30)
    remote_script = _run_cmd(["git", "show", f"origin/main:episodes/{ep_id}/script.md"], cwd=root, timeout=15)
    local_script_path = src_ep / "script.md"
    if remote_script.returncode == 0 and local_script_path.is_file():
        local_script = local_script_path.read_text(encoding="utf-8", errors="replace")
        if remote_script.stdout != local_script:
            print(
                f"WARNING: origin/main already contains episodes/{ep_id}/script.md with different text. "
                "make-video.yml prefers main's files over films. Create a new folder name for cloud edits.",
                flush=True,
            )

    exists = _run_cmd(["git", "ls-remote", "--exit-code", "--heads", "origin", "refs/heads/films"], cwd=root, timeout=20)
    if exists.returncode == 2:
        print("Creating remote 'films' branch from origin/main...", flush=True)
        base_ref = "origin/main"
        check_main = _run_cmd(["git", "rev-parse", "--verify", "origin/main"], cwd=root, timeout=10)
        if check_main.returncode != 0:
            base_ref = "HEAD"
        mk = _run_cmd(["git", "push", "-q", "origin", f"{base_ref}:refs/heads/films"], cwd=root, timeout=30)
        if mk.returncode != 0:
            raise SystemExit(f"Could not create origin/films:\n{(mk.stderr or mk.stdout).strip()}")
    elif exists.returncode != 0:
        raise SystemExit(f"Could not reach origin/films:\n{(exists.stderr or exists.stdout).strip()}")

    fetch = _run_cmd(["git", "fetch", "-q", "--depth=1", "origin", "refs/heads/films"], cwd=root, timeout=30)
    if fetch.returncode != 0:
        raise SystemExit(f"Could not fetch origin/films:\n{(fetch.stderr or fetch.stdout).strip()}")

    with tempfile.TemporaryDirectory(prefix="studio-films-") as tmp:
        wt = Path(tmp) / "films"
        try:
            add_wt = _run_cmd(["git", "worktree", "add", "-q", "--force", "--detach", str(wt), "FETCH_HEAD"], cwd=root, timeout=30)
            if add_wt.returncode != 0:
                raise SystemExit(f"git worktree failed:\n{(add_wt.stderr or add_wt.stdout).strip()}")
            dst_ep = wt / "episodes" / ep_id
            if dst_ep.exists():
                shutil.rmtree(dst_ep)
            copied = copy_safe_episode_files(src_ep, dst_ep)
            print(f"Prepared {len(copied)} safe file(s) for episodes/{ep_id} (private metrics & media excluded).", flush=True)
            _run_cmd(["git", "-C", str(wt), "add", "-A", f"episodes/{ep_id}"], cwd=root, timeout=20)
            diff = _run_cmd(["git", "-C", str(wt), "diff", "--cached", "--quiet"], cwd=root, timeout=10)
            if diff.returncode == 0:
                print(f"origin/films already matches local safe files for episodes/{ep_id}.", flush=True)
                return
            _run_cmd(["git", "-C", str(wt), "config", "user.name", "Documentary Studio"], cwd=root, timeout=10)
            _run_cmd(["git", "-C", str(wt), "config", "user.email", "studio@users.noreply.github.com"], cwd=root, timeout=10)
            cm = _run_cmd(["git", "-C", str(wt), "commit", "-qm", f"Studio sync: {ep_id}"], cwd=root, timeout=20)
            if cm.returncode != 0:
                raise SystemExit(f"git commit on films worktree failed:\n{(cm.stderr or cm.stdout).strip()}")
            rev = _run_cmd(["git", "-C", str(wt), "rev-parse", "HEAD"], cwd=root, timeout=10).stdout.strip()
            push = _run_cmd(["git", "push", "-q", "origin", f"{rev}:refs/heads/films"], cwd=root, timeout=45)
            if push.returncode != 0:
                raise SystemExit(f"Could not push episodes/{ep_id} to origin/films:\n{(push.stderr or push.stdout).strip()}")
            print(f"Synced episodes/{ep_id} to origin/films.", flush=True)
        finally:
            _run_cmd(["git", "worktree", "remove", "--force", str(wt)], cwd=root, timeout=20)


def cli_render(root: Path, args: argparse.Namespace) -> None:
    gh_path = _ensure_gh_auth(root)
    mode = args.mode
    if mode not in ("ready-made", "automated"):
        raise SystemExit(f"Invalid mode: {mode!r}")
    ep_id = _check_episode_id(args.episode) if args.episode else ""
    if mode == "ready-made" and not ep_id:
        raise SystemExit("Ready-made cloud render requires --episode.")
    if ep_id:
        sync_episode_to_films(root, ep_id)

    cmd = [gh_path, "workflow", "run", "make-video.yml", "-f", f"mode={mode}"]
    if ep_id:
        cmd += ["-f", f"film={ep_id}"]
    if mode == "automated" and not ep_id and args.topic:
        cmd += ["-f", f"topic={args.topic.strip()}"]
    minutes = max(1, min(int(args.minutes or 10), 60))
    rounds = max(1, min(int(args.rounds or 5), 15))
    links = " ".join((args.links or "").split())
    cmd += [
        "-f",
        f"minutes={minutes}",
        "-f",
        f"rounds={rounds}",
        "-f",
        f"links={links}",
        "-f",
        f"accept={'true' if args.accept else 'false'}",
    ]
    print("Starting GitHub Actions workflow make-video.yml...", flush=True)
    res = _run_cmd(cmd, cwd=root, timeout=30)
    if res.returncode != 0:
        raise SystemExit(f"Could not start make-video.yml:\n{(res.stderr or res.stdout).strip()}")
    if res.stdout.strip():
        print(res.stdout.strip(), flush=True)
    repo_info = _run_cmd([gh_path, "repo", "view", "--json", "url", "-q", ".url"], cwd=root, timeout=10)
    if repo_info.returncode == 0 and repo_info.stdout.strip():
        print(f"Cloud render queued! Watch live progress: {repo_info.stdout.strip()}/actions/workflows/make-video.yml", flush=True)
    else:
        print("Cloud render queued on GitHub Actions (make-video.yml).", flush=True)


def cli_download(root: Path, ep_id: str) -> None:
    gh_path = _ensure_gh_auth(root)
    ep_id = _check_episode_id(ep_id)
    ep_home = (root / "episodes").resolve()
    ep_dir = root / "episodes" / ep_id
    if ep_dir.is_symlink():
        raise SystemExit(f"Refusing to write through symlink: episodes/{ep_id}")
    if not ep_dir.exists():
        # Attempt to pull safe text files from origin/films for brand-new cloud-written episodes.
        fetch = _run_cmd(["git", "fetch", "-q", "--depth=1", "origin", "refs/heads/films"], cwd=root, timeout=30)
        if fetch.returncode == 0:
            arc = subprocess.run(
                ["git", "archive", "--format=tar", "FETCH_HEAD", f"episodes/{ep_id}"],
                cwd=root,
                capture_output=True,
                timeout=30,
            )
            if arc.returncode == 0 and arc.stdout:
                subprocess.run(["tar", "-x", "--skip-old-files"], cwd=root, input=arc.stdout, check=False, timeout=30)
    ep_dir.mkdir(parents=True, exist_ok=True)
    if ep_dir.resolve().parent != ep_home:
        raise SystemExit(f"Invalid episode destination: episodes/{ep_id}")
    upload_dir = ep_dir / "upload"
    upload_dir.mkdir(parents=True, exist_ok=True)

    print(f"Downloading finished GitHub Release '{ep_id}' into episodes/{ep_id}/upload/...", flush=True)
    dl = _run_cmd([gh_path, "release", "download", ep_id, "--dir", str(upload_dir), "--clobber"], cwd=root, timeout=600)
    if dl.returncode != 0:
        raise SystemExit(f"Could not download release '{ep_id}':\n{(dl.stderr or dl.stdout).strip()}")
    files = sorted(p.name for p in upload_dir.iterdir() if p.is_file())
    print(f"Downloaded {len(files)} file(s): {', '.join(files)}", flush=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="GitHub Actions cloud render & download helper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_render = sub.add_parser("render")
    p_render.add_argument("--mode", required=True, choices=["ready-made", "automated"])
    p_render.add_argument("--episode", default="")
    p_render.add_argument("--topic", default="")
    p_render.add_argument("--minutes", type=int, default=10)
    p_render.add_argument("--rounds", type=int, default=5)
    p_render.add_argument("--links", default="")
    p_render.add_argument("--accept", action="store_true")

    p_dl = sub.add_parser("download")
    p_dl.add_argument("--episode", required=True)

    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    if args.cmd == "render":
        cli_render(root, args)
    elif args.cmd == "download":
        cli_download(root, args.episode)


if __name__ == "__main__":
    main()
