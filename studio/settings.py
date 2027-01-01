"""Private local app settings, key testing, and workspace bootstrap for Documentary Studio."""
from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
DEFAULT_GITHUB_REPO = "ofekdepaauw-ui/longform-documentary-engine"
STARTER_RESEARCH_FILES = ("channels.csv", "topics.txt", "channels.txt", "formats.txt")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_no_redirect_opener = urllib.request.build_opener(_NoRedirect)


def config_dir() -> Path:
    override = os.environ.get("STUDIO_CONFIG_DIR", "").strip()
    if override:
        return Path(override)
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "DocumentaryStudio"
    return Path.home() / ".config" / "documentary-studio"


def settings_path() -> Path:
    return config_dir() / "settings.json"


def _atomic_write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        if os.name != "nt":
            try:
                os.chmod(tmp_name, 0o600)
            except OSError:
                pass
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def load_settings() -> dict[str, str]:
    p = settings_path()
    raw: dict[str, Any] = {}
    if p.is_file() and not p.is_symlink():
        try:
            loaded = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                raw = loaded
        except (OSError, ValueError):
            raw = {}
    repo = str(raw.get("github_repo") or "").strip() or DEFAULT_GITHUB_REPO
    if not REPO_RE.fullmatch(repo):
        repo = DEFAULT_GITHUB_REPO
    return {
        "gemini_api_key": str(raw.get("gemini_api_key") or "").strip(),
        "github_token": str(raw.get("github_token") or "").strip(),
        "github_repo": repo,
    }


def apply_settings_to_env(data: dict[str, str] | None = None, *, overwrite: bool = False) -> None:
    cfg = data if data is not None else load_settings()
    gem = str(cfg.get("gemini_api_key") or "").strip()
    gh_tok = str(cfg.get("github_token") or "").strip()
    repo = str(cfg.get("github_repo") or "").strip() or DEFAULT_GITHUB_REPO

    if overwrite:
        if gem:
            os.environ["GEMINI_API_KEY"] = gem
        else:
            os.environ.pop("GEMINI_API_KEY", None)
        if gh_tok:
            os.environ["STUDIO_GITHUB_TOKEN"] = gh_tok
        else:
            os.environ.pop("STUDIO_GITHUB_TOKEN", None)
        os.environ["STUDIO_GITHUB_REPO"] = repo
    else:
        if gem and not os.environ.get("GEMINI_API_KEY", "").strip():
            os.environ["GEMINI_API_KEY"] = gem
        if gh_tok and not os.environ.get("STUDIO_GITHUB_TOKEN", "").strip():
            os.environ["STUDIO_GITHUB_TOKEN"] = gh_tok
        if not os.environ.get("STUDIO_GITHUB_REPO", "").strip():
            os.environ["STUDIO_GITHUB_REPO"] = repo


def save_settings(updates: dict[str, Any]) -> dict[str, str]:
    if not isinstance(updates, dict):
        raise ValueError("Settings payload must be a JSON object.")
    cur = load_settings()

    if updates.get("clear_gemini"):
        cur["gemini_api_key"] = ""
    elif isinstance(updates.get("gemini_api_key"), str) and updates["gemini_api_key"].strip():
        cur["gemini_api_key"] = "".join(updates["gemini_api_key"].split())

    if updates.get("clear_github"):
        cur["github_token"] = ""
    elif isinstance(updates.get("github_token"), str) and updates["github_token"].strip():
        cur["github_token"] = "".join(updates["github_token"].split())

    if "github_repo" in updates and isinstance(updates["github_repo"], str):
        candidate = updates["github_repo"].strip()
        if candidate:
            if not REPO_RE.fullmatch(candidate):
                raise ValueError("GitHub repository must be in 'owner/repo' format.")
            cur["github_repo"] = candidate
        else:
            cur["github_repo"] = DEFAULT_GITHUB_REPO

    _atomic_write_private(settings_path(), json.dumps(cur, ensure_ascii=False, indent=2) + "\n")
    apply_settings_to_env(cur, overwrite=True)
    return cur


def masked_settings(workspace: Path, desktop_mode: bool) -> dict[str, Any]:
    """Return safe settings metadata without ever exposing secret values."""
    cfg = load_settings()
    gem_configured = bool(os.environ.get("GEMINI_API_KEY", "").strip() or cfg["gemini_api_key"])
    gh_configured = bool(os.environ.get("STUDIO_GITHUB_TOKEN", "").strip() or cfg["github_token"])
    repo = os.environ.get("STUDIO_GITHUB_REPO", "").strip() or cfg["github_repo"]
    return {
        "gemini_key_configured": gem_configured,
        "github_token_configured": gh_configured,
        "github_repo": repo,
        "workspace_dir": str(workspace),
        "settings_file": str(settings_path()),
        "desktop_mode": bool(desktop_mode),
    }


def _scrub(text: str, secret: str) -> str:
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


def test_gemini_key(api_key: str) -> dict[str, Any]:
    key = "".join((api_key or "").split())
    if not key:
        return {"ok": False, "message": "No Gemini API key configured."}
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models",
        headers={"x-goog-api-key": key},
        method="GET",
    )
    try:
        with _no_redirect_opener.open(req, timeout=10) as resp:
            code = getattr(resp, "status", 200)
            resp.read(1024)
            return {"ok": 200 <= code < 300, "message": f"Gemini connected (HTTP {code})"}
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(4000).decode("utf-8", errors="replace") if exc.fp else ""
        finally:
            exc.close()
        if "API_KEY_INVALID" in body or "API key not valid" in body or exc.code in (400, 401, 403):
            return {"ok": False, "message": f"Gemini rejected the key (HTTP {exc.code}). Create a fresh key at aistudio.google.com/apikey."}
        return {"ok": False, "message": f"Gemini returned HTTP {exc.code}."}
    except (OSError, http.client.HTTPException, ValueError) as exc:
        return {"ok": False, "message": f"Could not reach Gemini: {_scrub(str(exc), key)[:160]}"}


def test_github_token(token: str, repo: str) -> dict[str, Any]:
    tok = "".join((token or "").split())
    target = (repo or DEFAULT_GITHUB_REPO).strip()
    if not tok:
        return {"ok": False, "message": "No GitHub token configured."}
    if not REPO_RE.fullmatch(target):
        return {"ok": False, "message": "Repository must be in 'owner/repo' format."}
    req = urllib.request.Request(
        f"https://api.github.com/repos/{target}",
        headers={
            "Authorization": f"Bearer {tok}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DocumentaryStudio/1.3",
        },
        method="GET",
    )
    try:
        with _no_redirect_opener.open(req, timeout=10) as resp:
            data = json.loads(resp.read(100_000).decode("utf-8", errors="replace"))
        full_name = str(data.get("full_name") or target)
        is_private = bool(data.get("private"))
        vis = "private" if is_private else "public"
        return {
            "ok": True,
            "repo": full_name,
            "is_private": is_private,
            "message": f"Connected to {full_name} ({vis} repo).",
        }
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code == 401:
            return {"ok": False, "message": "GitHub rejected the token (HTTP 401). Check that it hasn't expired."}
        if exc.code in (403, 404):
            return {"ok": False, "message": f"Cannot access {target} (HTTP {exc.code}). Grant Contents & Actions Read/Write."}
        return {"ok": False, "message": f"GitHub returned HTTP {exc.code}."}
    except (OSError, http.client.HTTPException, ValueError) as exc:
        return {"ok": False, "message": f"Could not reach GitHub: {_scrub(str(exc), tok)[:160]}"}


def bootstrap_workspace(bundle_root: Path, workspace_root: Path) -> Path:
    """Prepare a writable user workspace folder with starter docs and research benchmarks."""
    bundle = bundle_root.resolve()
    ws = workspace_root.resolve()
    for sub in ("episodes", "docs", "research"):
        (ws / sub).mkdir(parents=True, exist_ok=True)

    src_docs = bundle / "docs"
    if src_docs.is_dir():
        for src in src_docs.glob("*.md"):
            dst = ws / "docs" / src.name
            if not dst.exists() and not src.is_symlink():
                shutil.copy2(src, dst)

    src_res = bundle / "research"
    if src_res.is_dir():
        for fname in STARTER_RESEARCH_FILES:
            src = src_res / fname
            dst = ws / "research" / fname
            if src.is_file() and not src.is_symlink() and not dst.exists():
                shutil.copy2(src, dst)

    return ws
