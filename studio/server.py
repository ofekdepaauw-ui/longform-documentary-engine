"""Loopback-only HTTP server for Local Documentary Studio (127.0.0.1 only, zero external deps)."""
from __future__ import annotations

import hmac
import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import __version__
from .jobs import JobError, JobManager
from .ultron_bridge import UltronBridge

ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
EPISODE_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,60}")
QUESTION_STEM = re.compile(r"[a-z0-9-]+")
MEDIA_EXTS = frozenset({".mp4", ".jpg", ".jpeg", ".png", ".webp", ".wav", ".ogg"})
ALLOWED_STATIC = {"styles.css": "text/css; charset=utf-8", "app.js": "application/javascript; charset=utf-8"}


def _parse_meminfo() -> dict[str, float]:
    info: dict[str, float] = {}
    p = Path("/proc/meminfo")
    if not p.is_file():
        return info
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] in ("MemTotal:", "MemAvailable:", "SwapTotal:"):
                info[parts[0][:-1]] = round(int(parts[1]) / (1024 * 1024), 1)
    except (OSError, ValueError):
        return {}
    return info


def _probe_cmd(args: list[str]) -> str:
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=3)
        if r.returncode == 0:
            return (r.stdout or r.stderr).strip().splitlines()[0][:80]
    except (OSError, subprocess.TimeoutExpired, IndexError):
        pass
    return ""


def _read_text(path: Path, limit: int = 300_000) -> str:
    if not path.is_file() or path.is_symlink():
        return ""
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")[:limit]
    except OSError:
        return ""


def _read_json(path: Path) -> Any:
    raw = _read_text(path)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def _import_tools(root: Path):
    tools_dir = str(root / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import episode
    import ready
    # Point episode.ROOT at this StudioApp's repo root so tests against temp dirs are isolated.
    episode.ROOT = root
    return episode, ready


class StudioApp:
    """Holds server state, CSRF token, JobManager, and UltronBridge for one repository root."""

    def __init__(self, root: Path, port: int = 8765) -> None:
        self.root = root.resolve()
        self.requested_port = port
        self.csrf_token = secrets.token_urlsafe(32)
        self.jobs = JobManager(self.root)
        self.ultron = UltronBridge(self.root)
        self.server: ThreadingHTTPServer | None = None
        self.port = port

    def episode_dir(self, ep_id: str) -> Path:
        if not isinstance(ep_id, str) or not EPISODE_NAME.fullmatch(ep_id):
            raise JobError("Invalid episode name.", 400)
        home = (self.root / "episodes").resolve()
        raw = self.root / "episodes" / ep_id
        if raw.is_symlink() or not raw.is_dir() or raw.resolve().parent != home:
            raise JobError(f"Episode not found: {ep_id}", 404)
        return raw.resolve()

    def system_info(self) -> dict[str, Any]:
        jett_py = Path(os.environ.get("VOICE_PY") or (Path.home() / "jett/bin/python"))
        pw_cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or (Path.home() / ".cache/ms-playwright"))
        chromium_ok = pw_cache.is_dir() and any(pw_cache.glob("chromium*"))
        proc_ver = _read_text(Path("/proc/version"), 500).lower()
        wsl = "microsoft" in proc_ver or "wsl" in proc_ver
        ultron_state = self.ultron.state()
        return {
            "studio_version": __version__,
            "python": sys.version.split()[0],
            "jett_installed": jett_py.is_file(),
            "node": _probe_cmd(["node", "--version"]) if shutil.which("node") else "",
            "ffmpeg": _probe_cmd(["ffmpeg", "-version"]) if shutil.which("ffmpeg") else "",
            "ffprobe": bool(shutil.which("ffprobe")),
            "chromium_installed": chromium_ok,
            "ollama_online": ultron_state["ollama_online"],
            "ollama_models": ultron_state["ollama_models"],
            "gemini_key_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "wsl_detected": wsl,
            "memory_gb": _parse_meminfo(),
            "repo_root": str(self.root),
            "local_only": True,
        }

    def episode_detail(self, ep_id: str) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        status = self.ultron._agent.episode_status(ep_id)
        ask_dir, ans_dir = ep / "ask", ep / "answers"
        questions: list[dict[str, str]] = []
        if ask_dir.is_dir():
            for q in sorted(ask_dir.iterdir()):
                if q.is_file() and q.suffix in (".md", ".txt") and not (ans_dir / f"{q.stem}.txt").exists():
                    questions.append({"name": q.name, "stem": q.stem, "content": _read_text(q, 50_000)})
        review_dir = ep / "review"
        review_sheets = sorted(f"review/{p.name}" for p in review_dir.glob("sheet-*.jpg")) if review_dir.is_dir() else []
        upload_dir = ep / "upload"
        thumbnails = sorted(f"upload/{p.name}" for p in upload_dir.glob("thumbnail-*.jpg")) if upload_dir.is_dir() else []
        claims_data = _read_json(ep / "claims.json")
        return {
            "status": status,
            "script_md": _read_text(ep / "script.md"),
            "say_json": _read_json(ep / "say.json") or {},
            "sound_json": _read_text(ep / "sound.json"),
            "shots_json": _read_json(ep / "shots.json") or [],
            "scenes_js": _read_text(ep / "scenes.js", 200_000),
            "claims_count": len(claims_data) if isinstance(claims_data, list) else 0,
            "grades_md": _read_text(ep / "grades.md", 50_000),
            "voice_report": _read_text(ep / "voice/report.txt", 100_000),
            "waiting_questions": questions,
            "review_sheets": review_sheets,
            "upload_kit": {
                "film": "upload/film.mp4" if (upload_dir / "film.mp4").is_file() else "",
                "sample": "sample.mp4" if (ep / "sample.mp4").is_file() else "",
                "thumbnails": thumbnails,
                "title_description": _read_text(upload_dir / "title-and-description.txt", 50_000),
                "check_facts": _read_text(upload_dir / "check-the-facts.md", 50_000),
            },
        }

    def audio_library(self) -> dict[str, Any]:
        sfx_manifest = _read_json(self.root / "library/sfx/manifest.json") or {}
        sfx = sfx_manifest.get("sounds", []) if isinstance(sfx_manifest, dict) else []
        credits_raw = _read_text(self.root / "library/music/CREDITS.md")
        credit_map: dict[str, str] = {}
        for line in credits_raw.splitlines():
            if line.startswith("- ") and '"' in line:
                title = line.split('"')[1].lower()
                credit_map[title] = line[2:]
        music_dir = self.root / "library/music"
        music: list[dict[str, Any]] = []
        if music_dir.is_dir():
            for p in sorted(music_dir.glob("*.ogg")):
                slug = p.stem
                key = slug.replace("-", " ").lower()
                music.append({
                    "name": slug,
                    "file": p.name,
                    "size_kb": round(p.stat().st_size / 1024, 1),
                    "credit": credit_map.get(key, ""),
                })
        return {"sfx": sfx, "music": music}

    def create_episode(self, body: dict[str, Any]) -> dict[str, Any]:
        mode = str(body.get("mode") or "ready-made").strip().lower()
        if mode == "ready-made":
            ep_mod, ready_mod = _import_tools(self.root)
            name = str(body.get("id") or "").strip().lower()
            if not EPISODE_NAME.fullmatch(name):
                raise JobError("Episode name must use lowercase letters, numbers, and hyphens (for example: 005-my-film).")
            if (self.root / "episodes" / name).exists():
                raise JobError(f"Episode '{name}' already exists.", 409)
            raw_script = str(body.get("script") or "")
            title = str(body.get("title") or "").strip()
            try:
                prepared, warnings = ready_mod.prepare(raw_script, title=title)
            except ready_mod.Bad as exc:
                raise JobError(f"Script problem: {exc}") from exc
            try:
                ep = ep_mod.folder(name, new=True)
            except SystemExit as exc:
                raise JobError(str(exc)) from exc
            ep_mod.save(ep / "script.md", prepared)
            ep_mod.save(ep / "episode.json", json.dumps({"mode": "ready-made", "stages": {}, "made": {}}, indent=1))
            return {"ok": True, "episode": name, "warnings": warnings}

        if mode == "automated":
            job = self.jobs.start({
                "action": "auto",
                "mode": "automated",
                "topic": body.get("topic", ""),
                "minutes": body.get("minutes", 10),
                "rounds": body.get("rounds", 5),
                "links": body.get("links", ""),
                "until": "shots",
                "no_ai": bool(body.get("no_ai", False)),
            })
            return {"ok": True, "job": job}
        raise JobError("Mode must be 'ready-made' or 'automated'.")

    def save_script(self, ep_id: str, body: dict[str, Any]) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        ep_mod, ready_mod = _import_tools(self.root)
        raw = str(body.get("script") or "")
        dry_run = bool(body.get("dry_run", False))
        try:
            prepared, warnings = ready_mod.prepare(raw)
        except ready_mod.Bad as exc:
            raise JobError(f"Script check failed: {exc}") from exc
        if dry_run:
            return {"ok": True, "prepared": prepared, "warnings": warnings, "saved": False}
        script_path = ep / "script.md"
        backup_rel = ""
        if script_path.is_file():
            bdir = ep / ".ultron-backups"
            bdir.mkdir(parents=True, exist_ok=True)
            bp = bdir / f"script.md.{int(time.time())}.bak"
            ep_mod.save(bp, script_path.read_text(encoding="utf-8-sig", errors="replace"))
            backup_rel = bp.relative_to(self.root).as_posix()
        ep_mod.save(script_path, prepared)
        return {"ok": True, "prepared": prepared, "warnings": warnings, "saved": True, "backup": backup_rel}

    def save_say(self, ep_id: str, body: dict[str, Any]) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        ep_mod, _ = _import_tools(self.root)
        data = body.get("say")
        if not isinstance(data, dict) or not all(isinstance(k, str) and isinstance(v, str) and k.strip() for k, v in data.items()):
            raise JobError("Pronunciation overrides must be a JSON object mapping written words to spoken words.")
        clean = {k.strip(): v.strip() for k, v in data.items() if v.strip()}
        ep_mod.save(ep / "say.json", json.dumps(clean, ensure_ascii=False, indent=2) + "\n")
        return {"ok": True, "say": clean}

    def save_answer(self, ep_id: str, body: dict[str, Any]) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        ep_mod, _ = _import_tools(self.root)
        stem = str(body.get("stem") or "").strip()
        if not QUESTION_STEM.fullmatch(stem):
            raise JobError("Invalid question name.")
        content = str(body.get("content") or "").strip()
        if not content:
            raise JobError("Answer cannot be empty.")
        ep_mod.save(ep / "answers" / f"{stem}.txt", content + "\n")
        return {"ok": True, "stem": stem}

    def make_handler(self):
        app = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:
                return

            def _allowed_hosts(self) -> set[str]:
                p = app.port
                return {f"127.0.0.1:{p}", f"localhost:{p}", "127.0.0.1", "localhost"}

            def _allowed_origins(self) -> set[str]:
                p = app.port
                return {f"http://127.0.0.1:{p}", f"http://localhost:{p}"}

            def _check_host(self) -> bool:
                host = (self.headers.get("Host") or "").strip().lower()
                if host not in self._allowed_hosts():
                    self._send_json({"error": "Forbidden host header"}, 403)
                    return False
                return True

            def _check_csrf(self) -> bool:
                origin = (self.headers.get("Origin") or "").strip().lower()
                if origin and origin not in self._allowed_origins():
                    self._send_json({"error": "Forbidden origin"}, 403)
                    return False
                token = self.headers.get("X-Studio-Token") or ""
                if not hmac.compare_digest(token, app.csrf_token):
                    self._send_json({"error": "Missing or invalid session token"}, 403)
                    return False
                return True

            def _send_bytes(self, data: bytes, content_type: str, status: int = 200, extra: dict[str, str] | None = None) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                if extra:
                    for k, v in extra.items():
                        self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def _send_json(self, obj: Any, status: int = 200) -> None:
                self._send_bytes(
                    json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                    "application/json; charset=utf-8",
                    status,
                    {"Cache-Control": "no-store"},
                )

            def _read_json_body(self) -> dict[str, Any]:
                try:
                    length = int(self.headers.get("Content-Length") or "0")
                except ValueError as exc:
                    raise JobError("Invalid Content-Length.") from exc
                if length > 2_000_000:
                    raise JobError("Request body is too large (2 MB max).", 413)
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as exc:
                    raise JobError("Invalid JSON request body.") from exc
                if not isinstance(data, dict):
                    raise JobError("JSON body must be an object.")
                return data

            def _stream_media(self, target: Path) -> None:
                if not target.is_file() or target.is_symlink() or target.suffix.lower() not in MEDIA_EXTS:
                    self._send_json({"error": "Media file not found"}, 404)
                    return
                size = target.stat().st_size
                ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                rng = self.headers.get("Range")
                start, end = 0, size - 1
                status = 200
                if rng and rng.startswith("bytes="):
                    spec = rng[6:].split(",", 1)[0].strip()
                    m = re.fullmatch(r"(\d*)-(\d*)", spec)
                    if not m or (not m[1] and not m[2]):
                        self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                        self.send_header("Content-Range", f"bytes */{size}")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    if m[1]:
                        start = int(m[1])
                        end = int(m[2]) if m[2] else size - 1
                    else:
                        suffix = int(m[2])
                        start = max(0, size - suffix)
                        end = size - 1
                    if start >= size or end < start:
                        self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                        self.send_header("Content-Range", f"bytes */{size}")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    end = min(end, size - 1)
                    status = 206
                length = max(0, end - start + 1) if size > 0 else 0
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(length))
                if status == 206:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.end_headers()
                if length == 0:
                    return
                with open(target, "rb") as fh:
                    fh.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = fh.read(min(65536, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)

            def do_GET(self) -> None:
                if not self._check_host():
                    return
                parsed = urllib.parse.urlsplit(self.path)
                path = urllib.parse.unquote(parsed.path)
                qs = urllib.parse.parse_qs(parsed.query)
                try:
                    if path == "/":
                        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
                        html = html.replace("__STUDIO_TOKEN__", app.csrf_token)
                        self._send_bytes(
                            html.encode("utf-8"),
                            "text/html; charset=utf-8",
                            200,
                            {
                                "Cache-Control": "no-store",
                                "Content-Security-Policy": (
                                    "default-src 'self'; "
                                    "script-src 'self'; "
                                    "style-src 'self' 'unsafe-inline'; "
                                    "img-src 'self' data:; "
                                    "media-src 'self'; "
                                    "connect-src 'self'; "
                                    "frame-ancestors 'none'"
                                ),
                            },
                        )
                        return
                    if path == "/favicon.ico":
                        self.send_response(204)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    if path.startswith("/static/"):
                        fname = path[len("/static/"):]
                        if fname not in ALLOWED_STATIC:
                            self._send_json({"error": "Not found"}, 404)
                            return
                        data = (STATIC_DIR / fname).read_bytes()
                        self._send_bytes(data, ALLOWED_STATIC[fname], 200, {"Cache-Control": "no-store"})
                        return
                    if path == "/api/health":
                        self._send_json({"ok": True, "version": __version__, "local_only": True})
                        return
                    if path == "/api/system":
                        self._send_json(app.system_info())
                        return
                    if path == "/api/episodes":
                        eps = app.ultron._agent.episode_status()["episodes"]
                        self._send_json({"episodes": eps, "job": app.jobs.current()})
                        return
                    if path.startswith("/api/episodes/"):
                        ep_id = path[len("/api/episodes/"):]
                        self._send_json(app.episode_detail(ep_id))
                        return
                    if path == "/api/library/audio":
                        self._send_json(app.audio_library())
                        return
                    if path == "/api/jobs/current":
                        self._send_json(app.jobs.current())
                        return
                    if path == "/api/ultron/state":
                        sid = (qs.get("session") or [""])[0]
                        self._send_json(app.ultron.state(sid))
                        return
                    if path.startswith("/media/library/"):
                        parts = path[len("/media/library/"):].split("/")
                        if len(parts) != 2 or parts[0] not in ("sfx", "music"):
                            self._send_json({"error": "Invalid media path"}, 403)
                            return
                        kind, fname = parts
                        if not re.fullmatch(r"[A-Za-z0-9._-]+\.ogg", fname):
                            self._send_json({"error": "Invalid media filename"}, 403)
                            return
                        lib_dir = (app.root / "library" / kind).resolve()
                        raw = lib_dir / fname
                        if raw.is_symlink() or raw.resolve().parent != lib_dir:
                            self._send_json({"error": "Forbidden media path"}, 403)
                            return
                        self._stream_media(raw.resolve())
                        return
                    if path.startswith("/media/episode/"):
                        rest = path[len("/media/episode/"):]
                        if "/" not in rest:
                            self._send_json({"error": "Invalid media path"}, 403)
                            return
                        ep_id, rel = rest.split("/", 1)
                        if "\\" in rel or rel.startswith("/") or ".." in Path(rel).parts:
                            self._send_json({"error": "Forbidden media path"}, 403)
                            return
                        ep = app.episode_dir(ep_id)
                        raw = ep / rel
                        if raw.is_symlink():
                            self._send_json({"error": "Forbidden media symlink"}, 403)
                            return
                        target = raw.resolve()
                        try:
                            target.relative_to(ep)
                        except ValueError:
                            self._send_json({"error": "Forbidden media path"}, 403)
                            return
                        self._stream_media(target)
                        return
                    self._send_json({"error": "Not found"}, 404)
                except JobError as exc:
                    self._send_json({"error": str(exc)}, exc.status_code)
                except Exception as exc:
                    self._send_json({"error": str(exc)}, 400)

            def do_POST(self) -> None:
                if not self._check_host() or not self._check_csrf():
                    return
                path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
                try:
                    body = self._read_json_body()
                    if path == "/api/episodes/new":
                        self._send_json(app.create_episode(body))
                        return
                    m = re.fullmatch(r"/api/episodes/([a-z0-9][a-z0-9-]{0,60})/(script|say|answer|checks|insights)", path)
                    if m:
                        ep_id, sub = m.group(1), m.group(2)
                        if sub == "script":
                            self._send_json(app.save_script(ep_id, body))
                        elif sub == "say":
                            self._send_json(app.save_say(ep_id, body))
                        elif sub == "answer":
                            self._send_json(app.save_answer(ep_id, body))
                        elif sub == "checks":
                            self._send_json(app.ultron._agent.check_episode(ep_id))
                        elif sub == "insights":
                            self._send_json(app.ultron._agent.episode_insights(ep_id))
                        return
                    if path == "/api/jobs/start":
                        self._send_json(app.jobs.start(body))
                        return
                    if path == "/api/jobs/stop":
                        self._send_json(app.jobs.stop())
                        return
                    if path == "/api/ultron/config":
                        self._send_json(app.ultron.configure(str(body.get("provider") or "ollama"), str(body.get("model") or "")))
                        return
                    if path == "/api/ultron/chat":
                        self._send_json(app.ultron.send(str(body.get("session") or "studio"), str(body.get("message") or "")))
                        return
                    if path == "/api/ultron/approve":
                        self._send_json(app.ultron.decide(str(body.get("approval_id") or ""), bool(body.get("allow", False))))
                        return
                    if path == "/api/ultron/clear":
                        self._send_json(app.ultron.clear(str(body.get("session") or "studio")))
                        return
                    self._send_json({"error": "Not found"}, 404)
                except JobError as exc:
                    self._send_json({"error": str(exc)}, exc.status_code)
                except Exception as exc:
                    self._send_json({"error": str(exc)}, 400)

        return Handler

    def start(self, bind_port: int | None = None) -> ThreadingHTTPServer:
        port = self.requested_port if bind_port is None else bind_port
        srv = ThreadingHTTPServer(("127.0.0.1", port), self.make_handler())
        self.server = srv
        self.port = srv.server_address[1]
        return srv
