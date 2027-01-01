"""GitHub Actions cloud render & release download helper for Documentary Studio.

Supports two zero-overlap backends:
1. Pure-HTTPS GitHub REST API (zero `git` or `gh` CLI needed — powers the native Windows app).
2. Local `gh` CLI + `git` fallback (when no STUDIO_GITHUB_TOKEN is saved).

Always runs secret/size scanning before syncing and strictly excludes performance.json,
secrets, backups, and media binaries from uploads.
"""
from __future__ import annotations

import argparse
import base64
import http.client
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .settings import DEFAULT_GITHUB_REPO, REPO_RE, apply_settings_to_env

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
SAFE_REDIRECT_SUFFIXES = (".githubusercontent.com", ".github.com", ".amazonaws.com")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _SafeAssetRedirect(urllib.request.HTTPRedirectHandler):
    """Allow GitHub release asset redirects only to trusted HTTPS hosts, stripping auth headers."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlsplit(newurl)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not any(host.endswith(s) or host == s.lstrip(".") for s in SAFE_REDIRECT_SUFFIXES):
            raise urllib.error.HTTPError(newurl, code, f"Refused redirect to untrusted host: {host}", headers, fp)
        clean_headers = {
            k: v for k, v in req.header_items()
            if k.lower() not in ("authorization", "cookie", "proxy-authorization")
        }
        return urllib.request.Request(newurl, headers=clean_headers, method="GET")


_api_opener = urllib.request.build_opener(_NoRedirect)
_asset_opener = urllib.request.build_opener(_SafeAssetRedirect)


def _run_cmd(args: list[str], cwd: Path, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    kwargs: dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        args,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        errors="replace",
        **kwargs,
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


def _load_gate_module(tools_root: Path):
    gate_path = tools_root / "tools/gate.py"
    if not gate_path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("studio_gate", gate_path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def scan_episode_secrets(ep_dir: Path, tools_root: Path) -> list[str]:
    """Pure-Python secret and size scan using tools/gate.py rules (works without git)."""
    gate = _load_gate_module(tools_root)
    if gate is None:
        return ["tools/gate.py is missing; refusing to sync without secret scanning."]
    bad: list[str] = []
    for item in sorted(ep_dir.rglob("*")):
        if item.is_symlink() or not item.is_file():
            continue
        rel = item.relative_to(ep_dir)
        if not should_sync_episode_file(rel):
            continue
        rel_str = f"episodes/{ep_dir.name}/{rel.as_posix()}"
        if gate.SECRET_FILES.search(rel_str):
            bad.append(f"{rel_str}: secret file blocked")
            continue
        try:
            with open(item, "rb") as fh:
                raw = fh.read(gate.HUGE + 1)
        except OSError as exc:
            bad.append(f"{rel_str}: unreadable ({exc})")
            continue
        if len(raw) > gate.HUGE:
            bad.append(f"{rel_str}: larger than {gate.HUGE // 1_000_000} MB")
            continue
        if b"\0" in raw[:8000]:
            continue
        for lineno, line in enumerate(raw.decode("utf-8", "replace").splitlines(), 1):
            if gate.KEYS.search(line):
                bad.append(f"{rel_str}:{lineno}: looks like a key or token")
    return bad


def _parse_json_output(raw: str, default: Any) -> Any:
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return default


def _scrub(text: str, secret: str) -> str:
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


class GitHubApiClient:
    """Pure-HTTPS GitHub REST API client (zero git or gh CLI dependency)."""

    def __init__(self, token: str, repo: str) -> None:
        tok = "".join((token or "").split())
        target = (repo or DEFAULT_GITHUB_REPO).strip()
        if not tok:
            raise ValueError("GitHub token is empty.")
        if not REPO_RE.fullmatch(target):
            raise ValueError("GitHub repository must be in 'owner/repo' format.")
        self._token = tok
        self.repo = target

    def _headers(self, accept: str = "application/vnd.github+json") -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": accept,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DocumentaryStudio/1.3",
        }

    def _api(self, method: str, path: str, payload: dict[str, Any] | None = None, timeout: int = 20) -> tuple[int, Any]:
        url = f"https://api.github.com{path}"
        data = None
        headers = self._headers()
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with _api_opener.open(req, timeout=timeout) as resp:
                raw = resp.read(5_000_000)
                if not raw:
                    return getattr(resp, "status", 200), None
                return getattr(resp, "status", 200), json.loads(raw.decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            try:
                raw_err = exc.read(100_000).decode("utf-8", errors="replace") if exc.fp else ""
            finally:
                exc.close()
            raise RuntimeError(f"GitHub API HTTP {exc.code}: {_scrub(raw_err, self._token)[:220]}") from exc
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise RuntimeError(f"GitHub API error: {_scrub(str(exc), self._token)[:220]}") from exc

    def _api_optional(self, method: str, path: str, timeout: int = 20) -> tuple[int, Any]:
        try:
            return self._api(method, path, timeout=timeout)
        except RuntimeError as exc:
            if "HTTP 404:" in str(exc):
                return 404, None
            raise

    def repo_info(self) -> dict[str, Any]:
        _, data = self._api("GET", f"/repos/{self.repo}")
        if not isinstance(data, dict):
            return {"nameWithOwner": self.repo, "isPrivate": None, "url": ""}
        return {
            "nameWithOwner": str(data.get("full_name") or self.repo),
            "isPrivate": data.get("private"),
            "url": str(data.get("html_url") or ""),
        }

    def list_runs(self) -> list[dict[str, Any]]:
        status, data = self._api_optional("GET", f"/repos/{self.repo}/actions/workflows/make-video.yml/runs?per_page=8")
        if status == 404 or not isinstance(data, dict):
            return []
        out: list[dict[str, Any]] = []
        for r in data.get("workflow_runs") or []:
            if not isinstance(r, dict):
                continue
            out.append({
                "databaseId": r.get("id"),
                "displayTitle": r.get("display_title") or r.get("name") or "make-video.yml",
                "status": r.get("status") or "",
                "conclusion": r.get("conclusion") or "",
                "createdAt": r.get("created_at") or "",
                "updatedAt": r.get("updated_at") or "",
                "url": r.get("html_url") or "",
            })
        return out

    def list_releases(self) -> list[dict[str, Any]]:
        _, data = self._api("GET", f"/repos/{self.repo}/releases?per_page=20")
        if not isinstance(data, list):
            return []
        out: list[dict[str, Any]] = []
        for r in data:
            if not isinstance(r, dict):
                continue
            out.append({
                "tagName": r.get("tag_name") or "",
                "name": r.get("name") or "",
                "publishedAt": r.get("published_at") or "",
            })
        return out

    def sync_episode_to_films(self, root: Path, ep_id: str, tools_root: Path) -> None:
        ep_id = _check_episode_id(ep_id)
        ep_home = (root / "episodes").resolve()
        raw_ep = root / "episodes" / ep_id
        if raw_ep.is_symlink() or not raw_ep.is_dir() or raw_ep.resolve().parent != ep_home:
            raise SystemExit(f"Episode folder not found locally: episodes/{ep_id}")
        src_ep = raw_ep.resolve()

        print(f"Security gate: scanning episodes/{ep_id} before cloud sync...", flush=True)
        bad = scan_episode_secrets(src_ep, tools_root)
        if bad:
            raise SystemExit("Security gate failed; refusing to sync to GitHub:\n" + "\n".join(bad[:20]))

        # Warn if main already has a different copy of script.md (main wins in make-video.yml).
        st_m, remote_m = self._api_optional("GET", f"/repos/{self.repo}/contents/episodes/{ep_id}/script.md?ref=main")
        local_script_p = src_ep / "script.md"
        if st_m == 200 and isinstance(remote_m, dict) and remote_m.get("content") and local_script_p.is_file():
            try:
                remote_txt = base64.b64decode(remote_m["content"]).decode("utf-8", errors="replace")
                local_txt = local_script_p.read_text(encoding="utf-8", errors="replace")
                if remote_txt != local_txt:
                    print(
                        f"WARNING: main already contains episodes/{ep_id}/script.md with different text. "
                        "make-video.yml keeps main's copy. Create a new folder name for cloud edits.",
                        flush=True,
                    )
            except (ValueError, TypeError):
                pass

        # Ensure films branch exists.
        st_f, ref_f = self._api_optional("GET", f"/repos/{self.repo}/git/ref/heads/films")
        if st_f == 404 or not isinstance(ref_f, dict):
            print("Creating remote 'films' branch from main...", flush=True)
            _, ref_m = self._api("GET", f"/repos/{self.repo}/git/ref/heads/main")
            main_sha = str(ref_m["object"]["sha"])
            _, ref_f = self._api("POST", f"/repos/{self.repo}/git/refs", {"ref": "refs/heads/films", "sha": main_sha})
        films_sha = str(ref_f["object"]["sha"])

        _, commit_obj = self._api("GET", f"/repos/{self.repo}/git/commits/{films_sha}")
        base_tree = str(commit_obj["tree"]["sha"])

        tree_entries: list[dict[str, str]] = []
        for item in sorted(src_ep.rglob("*")):
            if item.is_symlink() or not item.is_file():
                continue
            rel = item.relative_to(src_ep)
            if not should_sync_episode_file(rel):
                continue
            raw_bytes = item.read_bytes()
            if b"\0" in raw_bytes[:8000]:
                continue
            try:
                text = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                continue
            tree_entries.append({
                "path": f"episodes/{ep_id}/{rel.as_posix()}",
                "mode": "100644",
                "type": "blob",
                "content": text,
            })

        if not tree_entries:
            print(f"No safe text files found to sync for episodes/{ep_id}.", flush=True)
            return

        print(f"Uploading {len(tree_entries)} safe file(s) for episodes/{ep_id} via HTTPS...", flush=True)
        _, new_tree = self._api("POST", f"/repos/{self.repo}/git/trees", {"base_tree": base_tree, "tree": tree_entries})
        new_tree_sha = str(new_tree["sha"])
        if new_tree_sha == base_tree:
            print(f"origin/films already matches local safe files for episodes/{ep_id}.", flush=True)
            return

        _, new_commit = self._api(
            "POST",
            f"/repos/{self.repo}/git/commits",
            {"message": f"Studio sync: {ep_id}", "tree": new_tree_sha, "parents": [films_sha]},
        )
        self._api(
            "PATCH",
            f"/repos/{self.repo}/git/refs/heads/films",
            {"sha": str(new_commit["sha"]), "force": False},
        )
        print(f"Synced episodes/{ep_id} to films branch.", flush=True)

    def dispatch_workflow(
        self,
        *,
        mode: str,
        ep_id: str,
        topic: str,
        minutes: int,
        rounds: int,
        links: str,
        accept: bool,
        voice: str = "jett",
        takes: str = "2",
    ) -> None:
        voice_val = "fast" if str(voice).strip().lower() == "fast" else "jett"
        takes_val = "4" if str(takes).strip() == "4" else "2"
        inputs: dict[str, str] = {
            "mode": mode,
            "minutes": str(minutes),
            "rounds": str(rounds),
            "links": links,
            "accept": "true" if accept else "false",
            "voice": voice_val,
            "takes": takes_val,
        }
        if ep_id:
            inputs["film"] = ep_id
        if mode == "automated" and not ep_id and topic:
            inputs["topic"] = topic
        print(f"Starting GitHub Actions workflow make-video.yml via HTTPS (voice={voice_val}, takes={takes_val})...", flush=True)
        self._api(
            "POST",
            f"/repos/{self.repo}/actions/workflows/make-video.yml/dispatches",
            {"ref": "main", "inputs": inputs},
        )
        print(
            f"Cloud render queued! Watch live progress: https://github.com/{self.repo}/actions/workflows/make-video.yml",
            flush=True,
        )

    def _pull_episode_texts_from_films(self, ep_dir: Path, ep_id: str) -> None:
        st, entries = self._api_optional("GET", f"/repos/{self.repo}/contents/episodes/{ep_id}?ref=films")
        if st != 200 or not isinstance(entries, list):
            return
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("type") != "file":
                continue
            name = str(entry.get("name") or "")
            if not should_sync_episode_file(Path(name)):
                continue
            st_f, fdata = self._api_optional("GET", f"/repos/{self.repo}/contents/episodes/{ep_id}/{name}?ref=films")
            if st_f == 200 and isinstance(fdata, dict) and fdata.get("content"):
                try:
                    raw = base64.b64decode(fdata["content"])
                except (ValueError, TypeError):
                    continue
                dst = ep_dir / name
                if not dst.exists():
                    ep_dir.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(raw)

    def download_release(self, root: Path, ep_id: str) -> None:
        ep_id = _check_episode_id(ep_id)
        ep_home = (root / "episodes").resolve()
        ep_dir = root / "episodes" / ep_id
        if ep_dir.is_symlink():
            raise SystemExit(f"Refusing to write through symlink: episodes/{ep_id}")
        if not (ep_dir / "script.md").is_file():
            self._pull_episode_texts_from_films(ep_dir, ep_id)
        ep_dir.mkdir(parents=True, exist_ok=True)
        if ep_dir.resolve().parent != ep_home:
            raise SystemExit(f"Invalid episode destination: episodes/{ep_id}")
        upload_dir = ep_dir / "upload"
        upload_dir.mkdir(parents=True, exist_ok=True)

        print(f"Fetching GitHub Release '{ep_id}' metadata...", flush=True)
        _, rel = self._api("GET", f"/repos/{self.repo}/releases/tags/{ep_id}")
        assets = rel.get("assets") if isinstance(rel, dict) else []
        if not assets:
            raise SystemExit(f"Release '{ep_id}' has no downloadable files yet.")

        downloaded: list[str] = []
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            raw_name = Path(str(asset.get("name") or "")).name
            if not raw_name or raw_name in (".", "..") or "/" in raw_name or "\\" in raw_name:
                continue
            asset_id = asset.get("id")
            if not asset_id:
                continue
            print(f"Downloading {raw_name}...", flush=True)
            req = urllib.request.Request(
                f"https://api.github.com/repos/{self.repo}/releases/assets/{asset_id}",
                headers=self._headers(accept="application/octet-stream"),
                method="GET",
            )
            dst = upload_dir / raw_name
            tmp = upload_dir / f".{raw_name}.part"
            try:
                with _asset_opener.open(req, timeout=600) as resp, open(tmp, "wb") as out:
                    while chunk := resp.read(256 * 1024):
                        out.write(chunk)
                os.replace(tmp, dst)
                downloaded.append(raw_name)
            except urllib.error.HTTPError as exc:
                exc.close()
                raise SystemExit(f"Failed downloading {raw_name} (HTTP {exc.code})") from exc
            except (OSError, http.client.HTTPException) as exc:
                raise SystemExit(f"Failed downloading {raw_name}: {_scrub(str(exc), self._token)[:200]}") from exc
            finally:
                if tmp.exists():
                    tmp.unlink(missing_ok=True)

        print(f"Downloaded {len(downloaded)} file(s): {', '.join(sorted(downloaded))}", flush=True)


class CloudService:
    """Cached read-only status wrapper using HTTPS token API first, then `gh` CLI fallback."""

    def __init__(self, root: Path, tools_root: Path | None = None) -> None:
        self.root = root.resolve()
        self.tools_root = (tools_root or self.root).resolve()
        self._lock = threading.Lock()
        self._repo_cache: tuple[float, dict[str, Any]] = (0.0, {})
        self._runs_cache: tuple[float, tuple[list[dict[str, Any]], list[dict[str, Any]], str]] = (0.0, ([], [], ""))

    def invalidate_cache(self) -> None:
        with self._lock:
            self._repo_cache = (0.0, {})
            self._runs_cache = (0.0, ([], [], ""))

    def _status_via_token(self, token: str, repo: str, force: bool) -> dict[str, Any]:
        gh_installed = bool(shutil.which("gh"))
        try:
            client = GitHubApiClient(token, repo)
        except ValueError as exc:
            return {
                "auth_mode": "token",
                "gh_installed": gh_installed,
                "gh_authenticated": False,
                "repo": repo,
                "is_private": None,
                "url": "",
                "runs": [],
                "releases": [],
                "error": str(exc),
                "setup_hint": "Check your GitHub token & repository in System & Setup.",
            }

        now = time.monotonic()
        with self._lock:
            repo_ts, repo_data = self._repo_cache
            runs_ts, runs_bundle = self._runs_cache
        refresh_repo = force or not repo_data or (now - repo_ts >= 60.0)
        refresh_runs = force or (now - runs_ts >= 15.0) or runs_ts == 0.0

        err_parts: list[str] = []
        if refresh_repo:
            try:
                repo_data = client.repo_info()
            except RuntimeError as exc:
                return {
                    "auth_mode": "token",
                    "gh_installed": gh_installed,
                    "gh_authenticated": False,
                    "repo": repo,
                    "is_private": None,
                    "url": "",
                    "runs": [],
                    "releases": [],
                    "error": str(exc),
                    "setup_hint": "Check your GitHub token permissions in System & Setup.",
                }
            with self._lock:
                self._repo_cache = (now, repo_data)

        if refresh_runs:
            runs: list[dict[str, Any]] = []
            releases: list[dict[str, Any]] = []
            try:
                runs = client.list_runs()
            except RuntimeError as exc:
                err_parts.append(str(exc)[:200])
            try:
                releases = client.list_releases()
            except RuntimeError as exc:
                err_parts.append(str(exc)[:200])
            err_msg = " · ".join(p for p in err_parts if p)
            with self._lock:
                self._runs_cache = (now, (runs, releases, err_msg))
        else:
            runs, releases, err_msg = runs_bundle

        return {
            "auth_mode": "token",
            "gh_installed": gh_installed,
            "gh_authenticated": True,
            "repo": str(repo_data.get("nameWithOwner") or repo),
            "is_private": repo_data.get("isPrivate"),
            "url": str(repo_data.get("url") or ""),
            "runs": runs,
            "releases": releases,
            "error": err_msg,
            "setup_hint": "",
        }

    def status(self, force: bool = False) -> dict[str, Any]:
        token = os.getenv("STUDIO_GITHUB_TOKEN", "").strip()
        repo = os.getenv("STUDIO_GITHUB_REPO", "").strip() or DEFAULT_GITHUB_REPO
        if token:
            return self._status_via_token(token, repo, force=force)

        gh_path = shutil.which("gh")
        if not gh_path:
            return {
                "auth_mode": "none",
                "gh_installed": False,
                "gh_authenticated": False,
                "repo": repo,
                "is_private": None,
                "url": "",
                "runs": [],
                "releases": [],
                "error": "",
                "setup_hint": "Add a GitHub token in System & Setup (or install gh CLI on Linux/WSL).",
            }
        try:
            auth = _run_cmd([gh_path, "auth", "status"], cwd=self.root, timeout=6)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {
                "auth_mode": "gh",
                "gh_installed": True,
                "gh_authenticated": False,
                "repo": repo,
                "is_private": None,
                "url": "",
                "runs": [],
                "releases": [],
                "error": str(exc),
                "setup_hint": "Add a GitHub token in System & Setup (or run: gh auth login).",
            }
        if auth.returncode != 0:
            return {
                "auth_mode": "gh",
                "gh_installed": True,
                "gh_authenticated": False,
                "repo": repo,
                "is_private": None,
                "url": "",
                "runs": [],
                "releases": [],
                "error": "",
                "setup_hint": "Add a GitHub token in System & Setup (or run: gh auth login).",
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

        if refresh_runs:
            err_parts: list[str] = []
            runs: list[dict[str, Any]] = []
            releases: list[dict[str, Any]] = []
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
            "auth_mode": "gh",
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
        raise SystemExit("Add a GitHub token in System & Setup (or install gh CLI on Linux/WSL).")
    auth = _run_cmd([gh_path, "auth", "status"], cwd=root, timeout=10)
    if auth.returncode != 0:
        raise SystemExit("Add a GitHub token in System & Setup (or run: gh auth login).")
    return gh_path


def sync_episode_to_films(root: Path, ep_id: str, tools_root: Path | None = None) -> None:
    """Safely push episodes/<ep_id> text files to origin/films via git after secret scanning."""
    ep_id = _check_episode_id(ep_id)
    ep_home = (root / "episodes").resolve()
    raw_ep = root / "episodes" / ep_id
    if raw_ep.is_symlink() or not raw_ep.is_dir() or raw_ep.resolve().parent != ep_home:
        raise SystemExit(f"Episode folder not found locally: episodes/{ep_id}")
    src_ep = raw_ep.resolve()
    troot = (tools_root or root).resolve()

    print(f"Security gate: scanning repository before sync ({ep_id})...", flush=True)
    gate = _run_cmd([sys.executable, str(troot / "tools/gate.py")], cwd=root, timeout=60)
    if gate.returncode != 0:
        raise SystemExit(f"Security gate failed; refusing to sync to GitHub:\n{(gate.stdout + gate.stderr).strip()}")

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


def cli_render(root: Path, tools_root: Path, args: argparse.Namespace) -> None:
    apply_settings_to_env(overwrite=False)
    mode = args.mode
    if mode not in ("ready-made", "automated"):
        raise SystemExit(f"Invalid mode: {mode!r}")
    ep_id = _check_episode_id(args.episode) if args.episode else ""
    if mode == "ready-made" and not ep_id:
        raise SystemExit("Ready-made cloud render requires --episode.")
    minutes = max(1, min(int(args.minutes or 10), 60))
    rounds = max(1, min(int(args.rounds or 3), 15))
    voice = "fast" if str(getattr(args, "voice", "jett") or "jett").strip().lower() == "fast" else "jett"
    takes = "4" if str(getattr(args, "takes", "2") or "2").strip() == "4" else "2"
    links = " ".join((args.links or "").split())

    token = os.getenv("STUDIO_GITHUB_TOKEN", "").strip()
    repo = os.getenv("STUDIO_GITHUB_REPO", "").strip() or DEFAULT_GITHUB_REPO
    if token:
        client = GitHubApiClient(token, repo)
        if ep_id:
            client.sync_episode_to_films(root, ep_id, tools_root)
        client.dispatch_workflow(
            mode=mode,
            ep_id=ep_id,
            topic=(args.topic or "").strip(),
            minutes=minutes,
            rounds=rounds,
            links=links,
            accept=bool(args.accept),
            voice=voice,
            takes=takes,
        )
        return

    gh_path = _ensure_gh_auth(root)
    if ep_id:
        sync_episode_to_films(root, ep_id, tools_root)

    cmd = [gh_path, "workflow", "run", "make-video.yml", "-f", f"mode={mode}"]
    if ep_id:
        cmd += ["-f", f"film={ep_id}"]
    if mode == "automated" and not ep_id and args.topic:
        cmd += ["-f", f"topic={args.topic.strip()}"]
    cmd += [
        "-f",
        f"minutes={minutes}",
        "-f",
        f"rounds={rounds}",
        "-f",
        f"links={links}",
        "-f",
        f"accept={'true' if args.accept else 'false'}",
        "-f",
        f"voice={voice}",
        "-f",
        f"takes={takes}",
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
    apply_settings_to_env(overwrite=False)
    token = os.getenv("STUDIO_GITHUB_TOKEN", "").strip()
    repo = os.getenv("STUDIO_GITHUB_REPO", "").strip() or DEFAULT_GITHUB_REPO
    if token:
        GitHubApiClient(token, repo).download_release(root, ep_id)
        return

    gh_path = _ensure_gh_auth(root)
    ep_id = _check_episode_id(ep_id)
    ep_home = (root / "episodes").resolve()
    ep_dir = root / "episodes" / ep_id
    if ep_dir.is_symlink():
        raise SystemExit(f"Refusing to write through symlink: episodes/{ep_id}")
    if not ep_dir.exists():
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
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="GitHub Actions cloud render & download helper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_render = sub.add_parser("render")
    p_render.add_argument("--mode", required=True, choices=["ready-made", "automated"])
    p_render.add_argument("--episode", default="")
    p_render.add_argument("--topic", default="")
    p_render.add_argument("--minutes", type=int, default=10)
    p_render.add_argument("--rounds", type=int, default=3)
    p_render.add_argument("--voice", default="jett", choices=["jett", "fast"])
    p_render.add_argument("--takes", default="2", choices=["2", "4"])
    p_render.add_argument("--links", default="")
    p_render.add_argument("--accept", action="store_true")
    p_render.add_argument("--root", default="")
    p_render.add_argument("--tools-root", default="")

    p_dl = sub.add_parser("download")
    p_dl.add_argument("--episode", required=True)
    p_dl.add_argument("--root", default="")
    p_dl.add_argument("--tools-root", default="")

    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else default_root
    tools_root = Path(args.tools_root).resolve() if args.tools_root else root
    if args.cmd == "render":
        cli_render(root, tools_root, args)
    elif args.cmd == "download":
        cli_download(root, args.episode)


if __name__ == "__main__":
    main()
