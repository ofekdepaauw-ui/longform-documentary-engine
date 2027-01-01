"""OpenAI-compatible local agent runtime (v0.4). No arbitrary shell or network tools."""
from __future__ import annotations

import collections
import difflib
import http.client
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

SECRET_FILES = re.compile(
    r"(^|/)(\.env(?!\.example$)([.-][\w.-]+)?|[^/]*\.(key|pem|p12|pfx|jks|keystore|kdbx|ppk)"
    r"|id_(rsa|dsa|ecdsa|ed25519)(?!\.pub$)[\w.-]*|\.netrc|\.npmrc|\.pypirc|\.git-credentials"
    r"|[^/]*cookies[^/]*\.(txt|json|sqlite)|credentials[^/]*(\.json)?|client_secret[^/]*\.json"
    r"|service[-_]?account[^/]*\.json|token[^/]*\.(json|pickle))$",
    re.I,
)
EPISODE_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,60}")
SESSION_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,60}")
STILLS_SPEC = re.compile(r"\d+(,\d+){0,11}")
EDITABLE_EPISODE_FILES = frozenset({"script.md", "say.json", "sound.json", "scenes.js", "loops.md", "feedback.md", "seo.json"})
CREATABLE_EPISODE_FILES = frozenset({"say.json", "loops.md", "feedback.md", "seo.json"})
SEO_STRING_FIELDS = ("title", "description", "pinned_comment", "thumbnail_idea")
SEO_LIST_FIELDS = ("tags", "target_keywords")
PERF_FLOAT_FIELDS = ("ctr_pct", "avg_view_pct", "revenue_usd")
PERF_INT_FIELDS = ("views", "subs_gained")
PLAYBOOK_PATHS = {
    "checklist": "docs/PRODUCTION_CHECKLIST.md",
    "keywords": "docs/KEYWORDS.md",
    "monetization": "docs/MONETIZATION.md",
    "retention": "docs/RETENTION_NOTES.md",
}
GEMINI_OPENAI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_OLLAMA_BASE = "http://127.0.0.1:11434/v1"
DEFAULT_OLLAMA_MODEL = "qwen2.5-coder:7b"
DEFAULT_GEMINI_MODEL = "gemini-flash-latest"
BLOCKED_DIRS = frozenset({
    ".git",
    ".venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".ultron_sessions",
    ".ultron-backups",
})
SYSTEM_PROMPT = (
    "You are Ultron, a careful co-producer and engineering agent for this cut-paper animated narrated documentary studio. "
    "Note that videos are animated cut-paper documentaries narrated by Jett (no live-action cameras or lighting). "
    "Inspect before proposing changes. Use only the provided tools. Never invent tool results. "
    "Do not request secrets, delete episodes, publish, upload, spend money, change repository visibility, "
    "rewrite Git history, or bypass approval. There is no arbitrary shell tool. "
    "File roles: "
    "(1) episodes/<id>/say.json is STRICTLY Jett narrator pronunciation overrides ({\"written\": \"spoken\"}) — NEVER put SEO metadata in say.json. "
    "(2) episodes/<id>/seo.json holds YouTube SEO metadata (title, description, tags, target_keywords, pinned_comment, thumbnail_idea). "
    "(3) episodes/<id>/feedback.md documents viewer comments, questions, and sequel ideas. "
    "(4) episodes/<id>/performance.json holds local-only private YouTube metrics (views, ctr_pct, avg_view_pct, subs_gained, revenue_usd). "
    "(5) Channel playbooks live at docs/PRODUCTION_CHECKLIST.md, docs/KEYWORDS.md, docs/MONETIZATION.md, and docs/RETENTION_NOTES.md (editable via edit_file). "
    "For repository code/docs, prefer edit_file over write_file (both block episodes/ and library/). "
    "For a specific documentary, use episode_insights to coach on hooks, pacing, voice scores, shot variety, SEO, feedback, checklist readiness, and performance; "
    "use edit_episode_file only for allowlisted studio files (script.md, say.json, sound.json, scenes.js, loops.md, feedback.md, seo.json), "
    "which creates a backup and asks owner approval with a diff; and use run_episode_step for allowlisted studio runs "
    "(plan, lines, voice, produce, qc, stills), which also asks owner approval. "
    "Report exact findings clearly in plain English and note what remains unverified."
)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def _validate_base_url(url: str) -> str:
    if not isinstance(url, str) or not url or re.search(r"[\x00-\x20\x7f]", url):
        raise AgentError("ULTRON_BASE_URL must be a clean http:// or https:// URL")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise AgentError("ULTRON_BASE_URL must use http:// or https:// with a valid hostname")
    return url.rstrip("/")


def list_ollama_models(base_url: str = DEFAULT_OLLAMA_BASE, timeout: float = 2.0) -> list[str]:
    """Return sorted installed Ollama model names, or [] if Ollama is unreachable."""
    try:
        parsed = urllib.parse.urlsplit(_validate_base_url(base_url))
        host = f"[{parsed.hostname}]" if parsed.hostname and ":" in parsed.hostname else (parsed.hostname or "localhost")
        origin = f"{parsed.scheme}://{host}" + (f":{parsed.port}" if parsed.port else "")
        req = urllib.request.Request(f"{origin}/api/tags", method="GET")
        with _opener.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read(500_000))
        models = data.get("models") if isinstance(data, dict) else []
        if not isinstance(models, list):
            return []
        return sorted({str(m["name"]) for m in models if isinstance(m, dict) and m.get("name")})
    except (AgentError, OSError, http.client.HTTPException, ValueError, TypeError):
        return []


def _diff_preview(path: str, old: str, new: str, max_lines: int = 80) -> str:
    if old == new:
        return "(no textual changes)"
    lines = list(
        difflib.unified_diff(
            old.splitlines(),
            new.splitlines(),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
            lineterm="",
        )
    )
    if len(lines) > max_lines:
        extra = len(lines) - max_lines
        lines = lines[:max_lines] + [f"... (+{extra} more lines)"]
    return "\n".join(lines)


def _atomic_write(target: Path, content: str) -> int:
    byte_len = len(content.encode("utf-8"))
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return byte_len


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def validate_seo_dict(data: Any) -> dict[str, Any]:
    """Validate and normalize an episode seo.json object."""
    if not isinstance(data, dict):
        raise AgentError("seo.json must be a JSON object")
    clean: dict[str, Any] = {}
    for k in SEO_STRING_FIELDS:
        if k in data:
            if not isinstance(data[k], str):
                raise AgentError(f"seo.json field '{k}' must be a string")
            clean[k] = data[k].strip()
    for k in SEO_LIST_FIELDS:
        if k in data:
            val = data[k]
            if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                raise AgentError(f"seo.json field '{k}' must be a list of strings")
            clean[k] = [x.strip() for x in val if x.strip()]
    return clean


def sanitize_performance(data: Any) -> dict[str, Any]:
    """Return a clean subset of episode performance.json fields."""
    if not isinstance(data, dict):
        return {}
    out: dict[str, Any] = {}
    for k in ("published_date", "youtube_url", "notes"):
        if isinstance(data.get(k), str) and data[k].strip():
            out[k] = data[k].strip()
    for k in PERF_INT_FIELDS:
        v = data.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 and v == v and abs(v) != float("inf"):
            out[k] = int(v)
    for k in PERF_FLOAT_FIELDS:
        v = data.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 and v == v and abs(v) != float("inf"):
            out[k] = round(float(v), 2)
    return out


def build_episode_checklist(ep: Path, status: dict[str, Any], voice_low_count: int) -> list[dict[str, Any]]:
    """Compute real cut-paper documentary production checklist items from episode files."""
    a = status.get("artifacts") or {}
    line_count = int(status.get("lines") or 0)
    recorded = int(status.get("recorded_lines") or 0)
    seo = _read_json(ep / "seo.json")
    has_seo = isinstance(seo, dict) and bool((seo.get("title") or "").strip())
    voice_ok = bool(a.get("voice/voice.wav")) and (not line_count or recorded >= line_count) and voice_low_count == 0
    return [
        {"key": "script", "label": "Script written (script.md)", "ok": bool(a.get("script.md")), "detail": f"{status.get('words', 0)} words"},
        {"key": "claims", "label": "Sources / claims file", "ok": bool(a.get("claims.json")), "detail": "claims.json present" if a.get("claims.json") else "Optional in ready-made mode"},
        {"key": "lines", "label": "Narration lines split", "ok": bool(a.get("script.json")), "detail": f"{line_count} lines" if line_count else "Run Split Lines"},
        {
            "key": "voice",
            "label": "Jett voice & naturalness (>= 4.0)",
            "ok": voice_ok,
            "detail": (
                f"{recorded}/{line_count} lines · {voice_low_count} flagged"
                if line_count else "Not recorded yet"
            ),
        },
        {"key": "visuals", "label": "Cut-paper storyboard & picture", "ok": bool(a.get("scenes.js") and a.get("picture.mp4")), "detail": f"{status.get('shots', 0)} shots" if status.get("shots") else "scenes.js missing"},
        {"key": "mix", "label": "Sound mix & QC preview", "ok": bool(a.get("sample.mp4")), "detail": "sample.mp4 ready" if a.get("sample.mp4") else "Run Render & Mix"},
        {"key": "packaging", "label": "Upload kit & film.mp4", "ok": bool(a.get("upload/film.mp4")), "detail": f"{len(status.get('upload_files') or [])} file(s)" if status.get("upload_files") else "Build Upload Kit"},
        {"key": "seo", "label": "YouTube SEO metadata (seo.json)", "ok": has_seo, "detail": "Title/tags saved" if has_seo else "Fill in Review & Upload"},
    ]


@dataclass(frozen=True)
class AgentConfig:
    base_url: str = DEFAULT_OLLAMA_BASE
    model: str = DEFAULT_OLLAMA_MODEL
    api_key: str = "ollama"
    timeout: int = 180
    max_turns: int = 12
    provider: str = "ollama"

    @classmethod
    def for_provider(
        cls,
        provider: str,
        *,
        model: str = "",
        base_url: str = "",
        api_key: str = "",
        timeout: int = 180,
        max_turns: int = 12,
    ) -> "AgentConfig":
        kind = (provider or "ollama").strip().lower()
        t = max(10, min(int(timeout), 600))
        m = max(1, min(int(max_turns), 30))
        if kind == "ollama":
            return cls(
                provider="ollama",
                base_url=_validate_base_url(base_url or os.getenv("ULTRON_BASE_URL", DEFAULT_OLLAMA_BASE)),
                model=(model or os.getenv("ULTRON_MODEL", DEFAULT_OLLAMA_MODEL)).strip() or DEFAULT_OLLAMA_MODEL,
                api_key=api_key or "ollama",
                timeout=t,
                max_turns=m,
            )
        if kind == "gemini":
            key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
            if not key:
                raise AgentError("GEMINI_API_KEY is not set. Export GEMINI_API_KEY or switch Ultron back to Local Ollama.")
            return cls(
                provider="gemini",
                base_url=GEMINI_OPENAI_BASE,
                model=(model or os.getenv("GEMINI_MODEL", "") or DEFAULT_GEMINI_MODEL).strip(),
                api_key=key,
                timeout=t,
                max_turns=m,
            )
        if kind == "custom":
            url = _validate_base_url(base_url or os.getenv("ULTRON_BASE_URL", DEFAULT_OLLAMA_BASE))
            return cls(
                provider="custom",
                base_url=url,
                model=(model or os.getenv("ULTRON_MODEL", DEFAULT_OLLAMA_MODEL)).strip() or DEFAULT_OLLAMA_MODEL,
                api_key=api_key or os.getenv("ULTRON_API_KEY", "ollama"),
                timeout=t,
                max_turns=m,
            )
        raise AgentError(f"Unsupported Ultron provider: {provider!r}. Choose ollama, gemini, or custom.")

    @classmethod
    def from_env(cls) -> "AgentConfig":
        try:
            timeout = int(os.getenv("ULTRON_TIMEOUT", "180"))
            max_turns = int(os.getenv("ULTRON_MAX_TURNS", "12"))
        except ValueError as exc:
            raise AgentError("ULTRON_TIMEOUT and ULTRON_MAX_TURNS must be integers") from exc
        provider = (os.getenv("ULTRON_PROVIDER") or "ollama").strip().lower()
        return cls.for_provider(
            provider,
            model=os.getenv("ULTRON_MODEL", "") if provider != "gemini" else os.getenv("GEMINI_MODEL", ""),
            base_url=os.getenv("ULTRON_BASE_URL", ""),
            api_key=os.getenv("ULTRON_API_KEY", "") if provider != "gemini" else os.getenv("GEMINI_API_KEY", ""),
            timeout=timeout,
            max_turns=max_turns,
        )


class AgentError(RuntimeError):
    pass


class Agent:
    """A single agent with a deliberately narrow, auditable tool surface."""

    def __init__(
        self,
        root: Path,
        config: AgentConfig | None = None,
        approve: Callable[[str], bool] | None = None,
        output: Callable[[str], None] = print,
        on_event: Callable[[dict[str, Any]], None] | None = None,
        session_id: str | None = None,
        tools_root: Path | None = None,
    ) -> None:
        self.root = root.resolve()
        self.tools_root = (tools_root or self.root).resolve()
        self.config = config or AgentConfig.from_env()
        self.approve = approve or (lambda summary: input(f"\nUltron requests approval: {summary}\nAllow? [y/N] ").strip().lower() == "y")
        self.output = output
        self.on_event = on_event
        self.session_id: str | None = None
        self.history: list[dict[str, Any]] = []
        self.tools: dict[str, Callable[..., Any]] = {
            "list_files": self.list_files,
            "read_file": self.read_file,
            "search_text": self.search_text,
            "git_status": self.git_status,
            "episode_status": self.episode_status,
            "episode_insights": self.episode_insights,
            "check_episode": self.check_episode,
            "run_tests": self.run_tests,
            "edit_file": self.edit_file,
            "write_file": self.write_file,
            "edit_episode_file": self.edit_episode_file,
            "run_episode_step": self.run_episode_step,
        }
        if session_id:
            self.load_session(session_id)

    @staticmethod
    def tool_specs() -> list[dict[str, Any]]:
        def spec(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
            return {"type": "function", "function": {"name": name, "description": description,
                    "parameters": {"type": "object", "properties": properties, "required": required, "additionalProperties": False}}}
        path = {"type": "string", "description": "Repository-relative path"}
        episode = {"type": "string", "description": "Episode folder name inside episodes/, e.g. 001-big-four"}
        ep_file = {"type": "string", "enum": sorted(EDITABLE_EPISODE_FILES), "description": "Allowlisted studio file inside the episode folder"}
        return [
            spec("list_files", "List repository files. Excludes Git internals and common generated directories.", {"path": path}, []),
            spec("read_file", "Read a UTF-8 text file inside the repository.", {"path": path}, ["path"]),
            spec("search_text", "Search tracked-style text files for a literal string.", {"query": {"type": "string"}, "path": path}, ["query"]),
            spec("git_status", "Read-only git status and diff summary.", {}, []),
            spec("episode_status", "Read-only summary of all documentary episodes (with SEO/feedback flags and local performance metrics), or detailed status for one episode.", {"episode": episode}, []),
            spec("episode_insights", "Read-only coaching insights for one episode: story metrics, grades, low voice scores, say.json overrides, shot variety, pops, SEO metadata, audience feedback, local performance, checklist readiness, playbooks, and retention notes.", {"episode": episode}, ["episode"]),
            spec("check_episode", "Run the fixed read-only episode validators (claims, scenes, story) on one episode.", {"episode": episode}, ["episode"]),
            spec("run_tests", "Run the repository's fixed test/security check: bash tests/check.sh. No shell arguments are accepted.", {}, []),
            spec("edit_file", "Replace an exact substring inside an existing UTF-8 repository file (not episodes/ or library/). Shows a diff and requires owner approval.", {"path": path, "old_text": {"type": "string"}, "new_text": {"type": "string"}, "replace_all": {"type": "boolean"}}, ["path", "old_text", "new_text"]),
            spec("write_file", "Create or replace a UTF-8 repository file (not episodes/ or library/). Shows a diff and requires owner approval. Prefer edit_file for targeted changes.", {"path": path, "content": {"type": "string"}}, ["path", "content"]),
            spec("edit_episode_file", "Propose a targeted edit to one allowlisted episode studio file (script.md, say.json, sound.json, scenes.js, loops.md, feedback.md, seo.json), or create say.json/loops.md/feedback.md/seo.json when empty old_text. Validates JSON schemas, shows a diff, saves a backup, and requires owner approval.", {"episode": episode, "filename": ep_file, "old_text": {"type": "string"}, "new_text": {"type": "string"}, "replace_all": {"type": "boolean"}}, ["episode", "filename", "new_text"]),
            spec("run_episode_step", "Run one allowlisted documentary pipeline step on an episode (plan, lines, voice, produce, qc, stills) after owner approval.", {"episode": episode, "step": {"type": "string", "enum": ["plan", "lines", "voice", "produce", "qc", "stills"]}, "stills": {"type": "string", "description": "Comma-separated shot numbers when step is stills, e.g. 1,5,12"}}, ["episode", "step"]),
        ]

    def _emit(self, event: dict[str, Any]) -> None:
        if self.on_event is not None:
            try:
                self.on_event(event)
            except Exception as exc:
                logging.getLogger(__name__).debug("ultron event callback failed: %s", exc)

    def _path(self, relative: str, *, for_write: bool = False) -> Path:
        if not isinstance(relative, str) or not relative or "\x00" in relative:
            raise AgentError("Invalid repository path")
        raw = self.root / relative
        p = raw.resolve()
        try:
            rel_parts = p.relative_to(self.root).parts
        except ValueError as exc:
            raise AgentError("Path escapes the repository") from exc
        parts = Path(relative).parts
        if any(part in BLOCKED_DIRS for part in parts) or any(part in BLOCKED_DIRS for part in rel_parts):
            raise AgentError("Access to generated or Git-internal paths is blocked")
        name = p.name.lower()
        rel_posix = p.relative_to(self.root).as_posix()
        if name != ".env.example" and (
            SECRET_FILES.search(rel_posix)
            or any(x in name for x in ("secret", "credential", "token"))
        ):
            raise AgentError("Potentially sensitive files are blocked")
        if for_write:
            if "episodes" in parts or "library" in parts or "episodes" in rel_parts or "library" in rel_parts:
                raise AgentError("Ultron cannot write episode or shared asset data")
            if raw.is_symlink():
                raise AgentError("Refusing to write through a symlink")
            if p.exists() and p.is_dir():
                raise AgentError("Cannot overwrite a directory")
        return p

    def _episode_dir(self, episode: str) -> Path:
        if not isinstance(episode, str) or not EPISODE_NAME.fullmatch(episode):
            raise AgentError("Invalid episode name")
        ep_home = (self.root / "episodes").resolve()
        raw = self.root / "episodes" / episode
        if raw.is_symlink() or not raw.is_dir():
            raise AgentError(f"Episode folder not found: {episode}")
        p = raw.resolve()
        if p.parent != ep_home:
            raise AgentError("Episode path escapes episodes/")
        return p

    def _session_path(self, session_id: str) -> Path:
        if not isinstance(session_id, str) or not SESSION_NAME.fullmatch(session_id):
            raise AgentError("Invalid session name")
        return self.root / ".ultron_sessions" / f"{session_id}.json"

    def load_session(self, session_id: str) -> int:
        target = self._session_path(session_id)
        self.session_id = session_id
        data = _read_json(target) if target.is_file() else None
        if isinstance(data, list) and all(isinstance(m, dict) and "role" in m for m in data):
            self.history = data
        else:
            self.history = []
        return sum(1 for m in self.history if m.get("role") == "user")

    def save_session(self, session_id: str | None = None) -> None:
        sid = session_id or self.session_id
        if not sid:
            return
        target = self._session_path(sid)
        _atomic_write(target, json.dumps(self.history, ensure_ascii=False, indent=1))

    def clear_session(self, session_id: str | None = None) -> None:
        sid = session_id or self.session_id
        self.history.clear()
        if sid:
            target = self._session_path(sid)
            target.unlink(missing_ok=True)

    def list_files(self, path: str = ".") -> dict[str, Any]:
        base = self._path(path)
        if not base.is_dir():
            raise AgentError("Path is not a directory")
        found: list[str] = []
        for current, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in BLOCKED_DIRS)
            for filename in sorted(files):
                full = Path(current) / filename
                rel = full.relative_to(self.root).as_posix()
                try:
                    self._path(rel)
                except AgentError:
                    continue
                found.append(rel)
                if len(found) >= 500:
                    return {"files": found, "truncated": True}
        return {"files": found, "truncated": False}

    def read_file(self, path: str) -> dict[str, Any]:
        target = self._path(path)
        if not target.is_file():
            raise AgentError("File does not exist")
        if target.stat().st_size > 500_000:
            raise AgentError("File is larger than the 500 KB read limit")
        try:
            return {"path": path, "content": target.read_text(encoding="utf-8")}
        except UnicodeDecodeError as exc:
            raise AgentError("File is not UTF-8 text") from exc

    def search_text(self, query: str, path: str = ".") -> dict[str, Any]:
        if not isinstance(query, str) or not query:
            raise AgentError("Search query cannot be empty")
        base = self._path(path)
        candidates = [base] if base.is_file() else [self.root / p for p in self.list_files(path).get("files", [])]
        matches: list[dict[str, Any]] = []
        for file in candidates:
            try:
                if file.stat().st_size > 500_000:
                    continue
                with open(file, "rb") as stream:
                    if b"\x00" in stream.read(8192):
                        continue
                for line_no, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
                    if query.casefold() in line.casefold():
                        matches.append({"path": file.relative_to(self.root).as_posix(), "line": line_no, "text": line[:500]})
                        if len(matches) >= 100:
                            return {"matches": matches, "truncated": True}
            except (OSError, UnicodeDecodeError):
                continue
        return {"matches": matches, "truncated": False}

    def git_status(self) -> dict[str, str]:
        status = subprocess.run(["git", "status", "--short", "--branch"], cwd=self.root, capture_output=True, text=True, timeout=15)
        diff = subprocess.run(["git", "diff", "--stat"], cwd=self.root, capture_output=True, text=True, timeout=15)
        if status.returncode:
            raise AgentError(status.stderr.strip() or "git status failed")
        return {"status": status.stdout[:12000], "diff_stat": diff.stdout[:12000]}

    def _summarize_episode(self, ep: Path, *, detailed: bool = False) -> dict[str, Any]:
        meta = _read_json(ep / "episode.json")
        mode = meta.get("mode") if isinstance(meta, dict) else None
        if not mode:
            mode = "automated" if (ep / "auto.json").exists() else "manual"
        md_path = ep / "script.md"
        md = md_path.read_text(encoding="utf-8-sig", errors="replace") if md_path.is_file() else ""
        title_match = re.search(r"^#\s+(.+)", md, re.M)
        title = title_match.group(1).strip() if title_match else ""
        body = md.split("\n## ", 1)[1] if "\n## " in md else ""
        words = len(re.sub(r"\*\(\w+\)\* |\[c\d+\]|^## .*", " ", body, flags=re.M).split()) if body else 0
        script_data = _read_json(ep / "script.json")
        line_count = len(script_data) if isinstance(script_data, list) else 0
        shots_data = _read_json(ep / "shots.json")
        shot_count = len(shots_data) if isinstance(shots_data, list) else 0
        voice_dir = ep / "voice"
        recorded_lines = sum(1 for p in voice_dir.glob("[0-9]*.wav") if p.stem.isdigit()) if voice_dir.is_dir() else 0
        ask_dir, ans_dir = ep / "ask", ep / "answers"
        waiting_questions: list[str] = []
        if ask_dir.is_dir():
            for q in sorted(ask_dir.iterdir()):
                if q.is_file() and q.suffix in (".md", ".txt") and not (ans_dir / f"{q.stem}.txt").exists():
                    waiting_questions.append(q.name)
        artifact_names = (
            "script.md",
            "claims.json",
            "script.json",
            "scenes.js",
            "sound.json",
            "voice/voice.wav",
            "picture.mp4",
            "sample.mp4",
            "upload/film.mp4",
        )
        artifacts = {name: (ep / name).is_file() for name in artifact_names}
        upload_dir = ep / "upload"
        upload_files = sorted(p.name for p in upload_dir.iterdir() if p.is_file()) if upload_dir.is_dir() else []
        if waiting_questions:
            next_step = f"Answer {len(waiting_questions)} waiting question(s) in ask/"
        elif not artifacts["script.md"]:
            next_step = "Write or provide script.md"
        elif not artifacts["script.json"]:
            next_step = "Generate script.json with tools/lines.py"
        elif not artifacts["voice/voice.wav"] or (line_count and recorded_lines < line_count):
            next_step = "Record narration with tools/run.py --until voice"
        elif not artifacts["scenes.js"] or not artifacts["sound.json"]:
            next_step = "Write scenes.js and sound.json"
        elif not artifacts["picture.mp4"] or not artifacts["sample.mp4"]:
            next_step = "Render and mix with tools/run.py"
        elif not artifacts["upload/film.mp4"]:
            next_step = "Prepare upload kit"
        else:
            next_step = "Ready for owner review and upload"
        perf = sanitize_performance(_read_json(ep / "performance.json"))
        info: dict[str, Any] = {
            "id": ep.name,
            "mode": mode,
            "title": title,
            "words": words,
            "lines": line_count,
            "shots": shot_count,
            "recorded_lines": recorded_lines,
            "waiting_questions": waiting_questions,
            "artifacts": artifacts,
            "upload_files": upload_files,
            "has_seo": (ep / "seo.json").is_file(),
            "has_feedback": (ep / "feedback.md").is_file(),
            "performance": perf,
            "next_step": next_step,
        }
        if detailed:
            info["chapters"] = re.findall(r"^## \d+\.\s*(.+)", md, re.M)
            grades = ep / "grades.md"
            report = ep / "voice/report.txt"
            info["grades_summary"] = grades.read_text(encoding="utf-8", errors="replace").splitlines()[-10:] if grades.is_file() else []
            info["voice_report_tail"] = report.read_text(encoding="utf-8", errors="replace").splitlines()[-10:] if report.is_file() else []
        return info

    def episode_status(self, episode: str = "") -> dict[str, Any]:
        if episode:
            return self._summarize_episode(self._episode_dir(episode), detailed=True)
        ep_root = self.root / "episodes"
        if not ep_root.is_dir():
            return {"episodes": []}
        home = ep_root.resolve()
        episodes: list[dict[str, Any]] = []
        for entry in sorted(ep_root.iterdir()):
            if entry.is_symlink() or not entry.is_dir() or not EPISODE_NAME.fullmatch(entry.name):
                continue
            if entry.resolve().parent != home:
                continue
            episodes.append(self._summarize_episode(entry, detailed=False))
        return {"episodes": episodes}

    def episode_insights(self, episode: str) -> dict[str, Any]:
        ep = self._episode_dir(episode)
        status = self._summarize_episode(ep, detailed=True)
        story_metrics: dict[str, Any] = {}
        md_path = ep / "script.md"
        if md_path.is_file():
            md = md_path.read_text(encoding="utf-8-sig", errors="replace")
            tools_dir = str((self.root / "tools") if (self.root / "tools/story.py").is_file() else (self.tools_root / "tools"))
            added = tools_dir not in sys.path
            try:
                if added:
                    sys.path.insert(0, tools_dir)
                import story
                story_metrics = story.measure(story.spoken(md))
            except Exception:
                story_metrics = {}
            finally:
                if added and tools_dir in sys.path:
                    sys.path.remove(tools_dir)
        grades_path = ep / "grades.md"
        grades_md = grades_path.read_text(encoding="utf-8", errors="replace").splitlines()[-40:] if grades_path.is_file() else []
        voice_low_scores: list[str] = []
        report_path = ep / "voice/report.txt"
        if report_path.is_file():
            for line in report_path.read_text(encoding="utf-8", errors="replace").splitlines():
                m = re.search(r"natural\s+(\d+(?:\.\d+)?)", line)
                if "FAILED" in line or (m and float(m.group(1)) < 4.0):
                    voice_low_scores.append(line[:200])
        say_data = _read_json(ep / "say.json")
        say_overrides = say_data if isinstance(say_data, dict) else {}
        shots_data = _read_json(ep / "shots.json")
        shot_kinds: dict[str, int] = {}
        if isinstance(shots_data, list):
            shot_kinds = dict(collections.Counter(str(q.get("kind", "unknown")) for q in shots_data if isinstance(q, dict)).most_common())
        scenes_path = ep / "scenes.js"
        scene_pops = 0
        if scenes_path.is_file():
            sc_text = scenes_path.read_text(encoding="utf-8", errors="replace")
            scene_pops = len(re.findall(r"\bpop\(|grow\s*:\s*1\b", sc_text))
        ret_path = self.root / "docs/RETENTION_NOTES.md"
        retention_notes = ret_path.read_text(encoding="utf-8", errors="replace")[:2500] if ret_path.is_file() else ""
        seo_data = _read_json(ep / "seo.json")
        seo_out = seo_data if isinstance(seo_data, dict) else {}
        fb_path = ep / "feedback.md"
        feedback_md = fb_path.read_text(encoding="utf-8", errors="replace")[:3000] if fb_path.is_file() else ""
        perf = status.get("performance") or {}
        checklist = build_episode_checklist(ep, status, len(voice_low_scores))
        playbooks = {k: (self.root / p).is_file() for k, p in PLAYBOOK_PATHS.items()}
        return {
            "status": status,
            "story_metrics": story_metrics,
            "grades_md": grades_md,
            "voice_low_scores": voice_low_scores,
            "say_overrides": say_overrides,
            "shot_kinds": shot_kinds,
            "scene_pops": scene_pops,
            "seo": seo_out,
            "feedback_md": feedback_md,
            "performance": perf,
            "checklist": checklist,
            "playbooks": playbooks,
            "retention_notes": retention_notes,
        }

    def _tool_script(self, rel: str) -> Path:
        local = self.root / rel
        return local if local.is_file() else (self.tools_root / rel)

    def _run_kwargs(self, timeout: int, env: dict[str, str] | None = None) -> dict[str, Any]:
        kw: dict[str, Any] = {
            "cwd": self.root,
            "capture_output": True,
            "text": True,
            "timeout": timeout,
        }
        if env is not None:
            kw["env"] = env
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        return kw

    def check_episode(self, episode: str) -> dict[str, Any]:
        ep = self._episode_dir(episode)
        frozen = bool(getattr(sys, "frozen", False))
        specs = [
            ("claims", self._tool_script("tools/claims.py"), (ep / "claims.json").is_file() and (ep / "script.md").is_file()),
            ("scenes", self._tool_script("tools/check_scenes.py"), (ep / "scenes.js").is_file() and (ep / "script.json").is_file()),
            ("story", self._tool_script("tools/story.py"), (ep / "script.md").is_file()),
        ]
        results: dict[str, Any] = {}
        env = {**os.environ, "STUDIO_WORKSPACE": str(self.root), "STUDIO_BUNDLE": str(self.tools_root)}
        for name, script, applicable in specs:
            if not applicable or (not frozen and not script.is_file()):
                continue
            cmd = [sys.executable, "--worker", "check", name, str(ep)] if frozen else [sys.executable, str(script), str(ep)]
            try:
                proc = subprocess.run(cmd, **self._run_kwargs(60, env=env))
                combined = (proc.stdout + ("\n" + proc.stderr if proc.stderr else "")).strip()[:8000]
                results[name] = {"ok": proc.returncode == 0, "returncode": proc.returncode, "output": combined}
            except subprocess.TimeoutExpired:
                results[name] = {"ok": False, "returncode": 124, "output": f"{name} check timed out after 60 seconds"}
        return {"episode": episode, "checks": results}

    def edit_episode_file(
        self,
        episode: str,
        filename: str,
        old_text: str = "",
        new_text: str = "",
        replace_all: bool = False,
    ) -> dict[str, Any]:
        ep = self._episode_dir(episode)
        if not isinstance(filename, str) or filename not in EDITABLE_EPISODE_FILES:
            raise AgentError(f"Only these episode files can be edited: {', '.join(sorted(EDITABLE_EPISODE_FILES))}")
        if not isinstance(old_text, str) or not isinstance(new_text, str):
            raise AgentError("old_text and new_text must be strings")
        target = ep / filename
        if target.is_symlink():
            raise AgentError("Refusing to edit a symlink inside episodes/")
        existed = target.is_file()
        if existed:
            if target.stat().st_size > 500_000:
                raise AgentError("File is larger than the 500 KB edit limit")
            if not old_text:
                raise AgentError("old_text must be non-empty when editing an existing file")
            if old_text == new_text:
                raise AgentError("old_text and new_text are identical")
            try:
                current = target.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                raise AgentError("File is not UTF-8 text") from exc
            count = current.count(old_text)
            if count == 0:
                raise AgentError("old_text not found in file")
            if count > 1 and not replace_all:
                raise AgentError(f"old_text matched {count} times; pass more surrounding context or set replace_all=true")
            updated = current.replace(old_text, new_text) if replace_all else current.replace(old_text, new_text, 1)
            replacements = count if replace_all else 1
        else:
            if filename not in CREATABLE_EPISODE_FILES or old_text != "" or not new_text:
                creatable = ", ".join(sorted(CREATABLE_EPISODE_FILES))
                raise AgentError(f"{filename} does not exist (only {creatable} can be created with empty old_text)")
            current = ""
            updated = new_text
            replacements = 1

        byte_len = len(updated.encode("utf-8"))
        if byte_len > 500_000:
            raise AgentError("Resulting file exceeds the 500 KB write limit")
        if filename.endswith(".json"):
            try:
                parsed = json.loads(updated)
            except ValueError as exc:
                raise AgentError(f"Invalid JSON for {filename}: {exc}") from exc
            if not isinstance(parsed, dict):
                raise AgentError(f"{filename} must be a JSON object")
            if filename == "say.json" and not all(isinstance(k, str) and isinstance(v, str) for k, v in parsed.items()):
                raise AgentError("say.json must map written strings to spoken strings")
            if filename == "seo.json":
                validate_seo_dict(parsed)

        diff = _diff_preview(f"episodes/{episode}/{filename}", current, updated)
        summary = f"edit episode {episode}/{filename} ({replacements} change(s), {byte_len} bytes)\n{diff}"
        if not self.approve(summary):
            return {"approved": False, "message": "Owner declined episode edit"}

        backup_rel = ""
        if existed:
            backup_dir = ep / ".ultron-backups"
            backup_dir.mkdir(parents=True, exist_ok=True)
            backup_path = backup_dir / f"{filename}.{int(time.time())}.bak"
            _atomic_write(backup_path, current)
            backup_rel = backup_path.relative_to(self.root).as_posix()
        _atomic_write(target, updated)
        return {
            "approved": True,
            "episode": episode,
            "filename": filename,
            "replacements": replacements,
            "bytes_written": byte_len,
            "backup": backup_rel,
        }

    def run_episode_step(self, episode: str, step: str, stills: str = "") -> dict[str, Any]:
        ep = self._episode_dir(episode)
        frozen = bool(getattr(sys, "frozen", False))
        if frozen and step in ("voice", "produce", "qc", "stills"):
            raise AgentError(
                "Local voice/video rendering isn't bundled in the lightweight Windows desktop app. "
                "Use Cloud Render (GitHub Actions) instead."
            )
        plan_args = [f"--id={episode}", "--until", "shots"]
        if not (ep / "auto.json").is_file():
            plan_args += ["--mode", "ready"]
        plan_cmd = (
            [sys.executable, "--worker", "auto", *plan_args]
            if frozen
            else [sys.executable, str(self._tool_script("tools/auto.py")), *plan_args]
        )
        lines_cmd = (
            [sys.executable, "--worker", "lines", str(ep)]
            if frozen
            else [sys.executable, str(self._tool_script("tools/lines.py")), str(ep)]
        )
        cmds: dict[str, tuple[list[str], int]] = {
            "plan": (plan_cmd, 600),
            "lines": (lines_cmd, 120),
            "voice": ([sys.executable, str(self._tool_script("tools/run.py")), str(ep), "--until", "voice"], 900),
            "produce": ([sys.executable, str(self._tool_script("tools/run.py")), str(ep)], 900),
            "qc": ([sys.executable, str(self._tool_script("tools/qc.py")), str(ep)], 300),
        }
        if step == "stills":
            if not isinstance(stills, str) or not STILLS_SPEC.fullmatch(stills):
                raise AgentError("stills must be 1 to 12 comma-separated shot numbers, e.g. 1,5,12")
            cmd, timeout = (["node", str(self._tool_script("engine/render.js")), str(ep), "--stills", stills], 300)
        elif step in cmds:
            cmd, timeout = cmds[step]
        else:
            raise AgentError("Allowed steps: plan, lines, voice, produce, qc, stills")
        label = f"Run studio step '{step}' on episodes/{episode}" + (f" (stills {stills})" if step == "stills" else "")
        if not self.approve(label):
            return {"approved": False, "message": "Owner declined studio step"}
        env = {**os.environ, "STUDIO_WORKSPACE": str(self.root), "STUDIO_BUNDLE": str(self.tools_root)}
        try:
            proc = subprocess.run(cmd, **self._run_kwargs(timeout, env=env))
        except subprocess.TimeoutExpired:
            return {"approved": True, "step": step, "returncode": 124, "output": f"Studio step '{step}' timed out after {timeout} seconds"}
        combined = (proc.stdout + ("\n" + proc.stderr if proc.stderr else "")).strip()
        return {"approved": True, "step": step, "returncode": proc.returncode, "output": combined[-15000:]}

    def run_tests(self) -> dict[str, Any]:
        test_file = self.root / "tests" / "check.sh"
        if not test_file.is_file():
            raise AgentError("tests/check.sh is missing")
        if not self.approve("Run bash tests/check.sh (tests, secret scan, dependency audit and static analysis)"):
            return {"approved": False, "message": "Owner declined test execution"}
        try:
            result = subprocess.run(["bash", "tests/check.sh"], cwd=self.root, capture_output=True, text=True, timeout=900)
        except subprocess.TimeoutExpired:
            return {"returncode": 124, "output": "Test command timed out after 15 minutes"}
        return {"returncode": result.returncode, "output": (result.stdout + "\n" + result.stderr)[-30000:]}

    def edit_file(self, path: str, old_text: str, new_text: str, replace_all: bool = False) -> dict[str, Any]:
        target = self._path(path, for_write=True)
        if not target.is_file():
            raise AgentError("File does not exist")
        if target.stat().st_size > 500_000:
            raise AgentError("File is larger than the 500 KB edit limit")
        if not isinstance(old_text, str) or not old_text:
            raise AgentError("old_text must be a non-empty string")
        if not isinstance(new_text, str):
            raise AgentError("new_text must be a string")
        if old_text == new_text:
            raise AgentError("old_text and new_text are identical")
        try:
            current = target.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise AgentError("File is not UTF-8 text") from exc
        count = current.count(old_text)
        if count == 0:
            raise AgentError("old_text not found in file")
        if count > 1 and not replace_all:
            raise AgentError(f"old_text matched {count} times; pass more surrounding context or set replace_all=true")
        updated = current.replace(old_text, new_text) if replace_all else current.replace(old_text, new_text, 1)
        replacements = count if replace_all else 1
        byte_len = len(updated.encode("utf-8"))
        if byte_len > 500_000:
            raise AgentError("Resulting file exceeds the 500 KB write limit")
        diff = _diff_preview(path, current, updated)
        summary = f"edit {path} ({replacements} replacement(s), {byte_len} bytes)\n{diff}"
        if not self.approve(summary):
            return {"approved": False, "message": "Owner declined file edit"}
        _atomic_write(target, updated)
        return {"approved": True, "path": path, "replacements": replacements, "bytes_written": byte_len}

    def write_file(self, path: str, content: str) -> dict[str, Any]:
        target = self._path(path, for_write=True)
        if not isinstance(content, str):
            raise AgentError("Content must be UTF-8 text no larger than 500 KB")
        byte_len = len(content.encode("utf-8"))
        if byte_len > 500_000:
            raise AgentError("Content must be UTF-8 text no larger than 500 KB")
        existed = target.exists()
        old = target.read_text(encoding="utf-8", errors="replace") if existed else ""
        diff = _diff_preview(path, old, content)
        summary = f"write {path} ({'replace existing file' if existed else 'create new file'}, {byte_len} bytes)\n{diff}"
        if not self.approve(summary):
            return {"approved": False, "message": "Owner declined file write"}
        _atomic_write(target, content)
        return {"approved": True, "path": path, "bytes_written": byte_len}

    def reset_history(self) -> None:
        self.history.clear()

    def _trim_history(self, max_chars: int = 120_000) -> None:
        while len(json.dumps(self.history, ensure_ascii=False)) > max_chars:
            user_indices = [i for i, m in enumerate(self.history) if i > 0 and m.get("role") == "user"]
            if len(user_indices) <= 1:
                break
            del self.history[user_indices[0]:user_indices[1]]

    def _scrub(self, text: str) -> str:
        key = self.config.api_key
        if key and key != "ollama":
            return text.replace(key, "[REDACTED]")
        return text

    def _request(self, messages: list[dict[str, Any]]) -> dict[str, Any]:
        base = _validate_base_url(self.config.base_url)
        body = json.dumps({"model": self.config.model, "messages": messages, "tools": self.tool_specs(), "tool_choice": "auto", "temperature": 0.2}).encode()
        req = urllib.request.Request(base + "/chat/completions", data=body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.config.api_key}"})
        try:
            with _opener.open(req, timeout=self.config.timeout) as response:
                data = json.loads(response.read(8_000_000))
        except urllib.error.HTTPError as exc:
            with exc:
                detail = self._scrub(exc.read(4000).decode("utf-8", errors="replace"))
            raise AgentError(f"Model endpoint returned HTTP {exc.code}: {detail}") from exc
        except (OSError, http.client.HTTPException, TimeoutError, json.JSONDecodeError) as exc:
            raise AgentError(f"Could not reach model endpoint {base}: {self._scrub(str(exc))}") from exc
        try:
            return data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AgentError("Model endpoint returned an unsupported chat-completions response") from exc

    def run(self, prompt: str, *, keep_history: bool = True) -> str:
        if not prompt.strip():
            raise AgentError("Prompt cannot be empty")
        prior = list(self.history)
        if keep_history:
            messages = list(self.history) if self.history else [{"role": "system", "content": SYSTEM_PROMPT}]
        else:
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.append({"role": "user", "content": prompt})
        try:
            for _ in range(self.config.max_turns):
                message = self._request(messages)
                calls = message.get("tool_calls") or []
                messages.append({"role": "assistant", "content": message.get("content"), **({"tool_calls": calls} if calls else {})})
                if not calls:
                    if keep_history:
                        self.history = messages
                        self._trim_history()
                        if self.session_id:
                            self.save_session()
                    return message.get("content") or "Ultron finished without a text response."
                for call in calls:
                    if not isinstance(call, dict) or not isinstance(call.get("function"), dict):
                        messages.append({"role": "tool", "tool_call_id": "", "content": json.dumps({"error": "AgentError: Malformed tool call"})})
                        continue
                    fn = call["function"]
                    name = fn.get("name")
                    call_id = call.get("id") or call.get("tool_call_id") or ""
                    ok = True
                    args: dict[str, Any] = {}
                    try:
                        if name not in self.tools:
                            raise AgentError(f"Tool is not allowed: {name}")
                        raw_args = fn.get("arguments")
                        if isinstance(raw_args, dict):
                            args = raw_args
                        else:
                            args = json.loads(raw_args or "{}")
                        if not isinstance(args, dict):
                            raise AgentError("Tool arguments must be a JSON object")
                        self._emit({"type": "tool_start", "tool": name, "args": args})
                        result = self.tools[name](**args)
                        payload = json.dumps(result, ensure_ascii=False)
                    except Exception as exc:  # tool errors are returned to the model, not hidden
                        ok = False
                        payload = json.dumps({"error": f"{type(exc).__name__}: {str(exc)[:1000]}"})
                    self._emit({"type": "tool_end", "tool": name or "unknown", "ok": ok})
                    messages.append({"role": "tool", "tool_call_id": call_id, "content": payload})
            raise AgentError(f"Ultron reached its {self.config.max_turns}-turn limit")
        except Exception:
            if keep_history:
                self.history = prior
            raise
