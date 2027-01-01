"""Loopback-only HTTP server for Local Documentary Studio (127.0.0.1 only, zero external deps)."""
from __future__ import annotations

import csv
import datetime
import hmac
import importlib.util
import io
import json
import math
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

from ultron.agent import AgentError, _atomic_write, build_episode_checklist, sanitize_performance, validate_seo_dict

from . import __version__
from .cloud import CloudService
from .jobs import JobError, JobManager
from .settings import (
    DEFAULT_GITHUB_REPO,
    apply_settings_to_env,
    load_settings,
    masked_settings,
    save_settings,
    test_gemini_key,
    test_github_token,
)
from .ultron_bridge import UltronBridge

ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
EPISODE_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,60}")
QUESTION_STEM = re.compile(r"[a-z0-9-]+")
MEDIA_EXTS = frozenset({".mp4", ".jpg", ".jpeg", ".png", ".webp", ".wav", ".ogg"})
ALLOWED_STATIC = {"styles.css": "text/css; charset=utf-8", "app.js": "application/javascript; charset=utf-8"}
PLAYBOOKS = {
    "checklist": ("Production Checklist", "docs/PRODUCTION_CHECKLIST.md"),
    "keywords": ("SEO & Keywords Bank", "docs/KEYWORDS.md"),
    "monetization": ("Monetization Roadmap", "docs/MONETIZATION.md"),
    "retention": ("Retention Lessons", "docs/RETENTION_NOTES.md"),
}
RESEARCH_LISTS = {
    "topics": "research/topics.txt",
    "channels": "research/channels.txt",
}


def _parse_meminfo() -> dict[str, float]:
    info: dict[str, float] = {}
    p = Path("/proc/meminfo")
    if p.is_file():
        try:
            for line in p.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[0] in ("MemTotal:", "MemAvailable:", "SwapTotal:"):
                    info[parts[0][:-1]] = round(int(parts[1]) / (1024 * 1024), 1)
        except (OSError, ValueError):
            return {}
        return info
    if os.name == "nt":
        try:
            import ctypes

            class _MemStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemStatus()
            stat.dwLength = ctypes.sizeof(_MemStatus)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                gb = 1024 ** 3
                info["MemTotal"] = round(stat.ullTotalPhys / gb, 1)
                info["MemAvailable"] = round(stat.ullAvailPhys / gb, 1)
                swap = max(0, stat.ullTotalPageFile - stat.ullTotalPhys)
                info["SwapTotal"] = round(swap / gb, 1)
        except Exception:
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


def _import_tools(root: Path, bundle_root: Path | None = None):
    tools_home = root if (root / "tools/episode.py").is_file() else (bundle_root or root)
    tools_dir = str(tools_home / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import episode
    import ready
    episode.ROOT = root
    return episode, ready


class StudioApp:
    """Holds server state, CSRF token, JobManager, CloudService, and UltronBridge."""

    def __init__(
        self,
        root: Path,
        port: int = 8765,
        bundle_root: Path | None = None,
        desktop_mode: bool = False,
    ) -> None:
        apply_settings_to_env(overwrite=False)
        self.root = root.resolve()
        self.bundle_root = (bundle_root or self.root).resolve()
        self.desktop_mode = bool(desktop_mode)
        self.requested_port = port
        self.csrf_token = secrets.token_urlsafe(32)
        self.jobs = JobManager(self.root, bundle_root=self.bundle_root)
        self.cloud = CloudService(self.root, tools_root=self.bundle_root)
        self.ultron = UltronBridge(self.root, tools_root=self.bundle_root)
        self.server: ThreadingHTTPServer | None = None
        self.port = port

    def _lib_dir(self, kind: str) -> Path:
        local = self.root / "library" / kind
        if local.is_dir():
            return local.resolve()
        return (self.bundle_root / "library" / kind).resolve()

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
        cfg = load_settings()
        return {
            "studio_version": __version__,
            "desktop_mode": self.desktop_mode,
            "workspace_dir": str(self.root),
            "python": sys.version.split()[0],
            "jett_installed": jett_py.is_file(),
            "node": _probe_cmd(["node", "--version"]) if shutil.which("node") else "",
            "ffmpeg": _probe_cmd(["ffmpeg", "-version"]) if shutil.which("ffmpeg") else "",
            "ffprobe": bool(shutil.which("ffprobe")),
            "chromium_installed": chromium_ok,
            "yt_dlp_installed": importlib.util.find_spec("yt_dlp") is not None,
            "gh_installed": bool(shutil.which("gh")),
            "github_token_configured": bool(os.getenv("STUDIO_GITHUB_TOKEN", "").strip() or cfg["github_token"]),
            "github_repo": os.getenv("STUDIO_GITHUB_REPO", "").strip() or cfg["github_repo"] or DEFAULT_GITHUB_REPO,
            "ollama_online": ultron_state["ollama_online"],
            "ollama_models": ultron_state["ollama_models"],
            "gemini_key_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "wsl_detected": wsl,
            "memory_gb": _parse_meminfo(),
            "repo_root": str(self.root),
            "local_only": True,
        }

    def save_settings_api(self, body: dict[str, Any]) -> dict[str, Any]:
        try:
            saved = save_settings(body)
        except ValueError as exc:
            raise JobError(str(exc), 400) from exc
        apply_settings_to_env(saved, overwrite=True)
        self.ultron.reload_env()
        self.cloud.invalidate_cache()
        tests: dict[str, Any] = {}
        if body.get("test"):
            gem_key = os.getenv("GEMINI_API_KEY", "").strip()
            gh_tok = os.getenv("STUDIO_GITHUB_TOKEN", "").strip()
            repo = os.getenv("STUDIO_GITHUB_REPO", "").strip() or DEFAULT_GITHUB_REPO
            if gem_key:
                tests["gemini"] = test_gemini_key(gem_key)
            if gh_tok:
                tests["github"] = test_github_token(gh_tok, repo)
        return {
            "ok": True,
            "settings": masked_settings(self.root, self.desktop_mode),
            "tests": tests,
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
        voice_report = _read_text(ep / "voice/report.txt", 100_000)
        voice_low = sum(
            1
            for line in voice_report.splitlines()
            if "FAILED" in line or ((m := re.search(r"natural\s+(\d+(?:\.\d+)?)", line)) and float(m.group(1)) < 4.0)
        )
        return {
            "status": status,
            "script_md": _read_text(ep / "script.md"),
            "say_json": _read_json(ep / "say.json") or {},
            "seo_json": _read_json(ep / "seo.json") or {},
            "performance_json": sanitize_performance(_read_json(ep / "performance.json")),
            "feedback_md": _read_text(ep / "feedback.md", 100_000),
            "sound_json": _read_text(ep / "sound.json"),
            "shots_json": _read_json(ep / "shots.json") or [],
            "scenes_js": _read_text(ep / "scenes.js", 200_000),
            "claims_count": len(claims_data) if isinstance(claims_data, list) else 0,
            "grades_md": _read_text(ep / "grades.md", 50_000),
            "voice_report": voice_report,
            "checklist": build_episode_checklist(ep, status, voice_low),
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
        sfx_dir = self._lib_dir("sfx")
        sfx_manifest = _read_json(sfx_dir / "manifest.json") or {}
        sfx = sfx_manifest.get("sounds", []) if isinstance(sfx_manifest, dict) else []
        music_dir = self._lib_dir("music")
        credits_raw = _read_text(music_dir / "CREDITS.md")
        credit_map: dict[str, str] = {}
        for line in credits_raw.splitlines():
            if line.startswith("- ") and '"' in line:
                title = line.split('"')[1].lower()
                credit_map[title] = line[2:]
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
            ep_mod, ready_mod = _import_tools(self.root, self.bundle_root)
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
            if bool(body.get("cloud", False)):
                job = self.jobs.start({
                    "action": "cloud_render",
                    "mode": "automated",
                    "topic": body.get("topic", ""),
                    "minutes": body.get("minutes", 10),
                    "rounds": body.get("rounds", 3),
                    "links": body.get("links", ""),
                    "voice": body.get("voice", "jett"),
                    "takes": body.get("takes", "2"),
                })
                return {"ok": True, "job": job}
            job = self.jobs.start({
                "action": "auto",
                "mode": "automated",
                "topic": body.get("topic", ""),
                "minutes": body.get("minutes", 10),
                "rounds": body.get("rounds", 3),
                "links": body.get("links", ""),
                "until": "shots",
                "no_ai": bool(body.get("no_ai", False)),
            })
            return {"ok": True, "job": job}
        raise JobError("Mode must be 'ready-made' or 'automated'.")

    def save_script(self, ep_id: str, body: dict[str, Any]) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        ep_mod, ready_mod = _import_tools(self.root, self.bundle_root)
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
        ep_mod, _ = _import_tools(self.root, self.bundle_root)
        data = body.get("say")
        if not isinstance(data, dict) or not all(isinstance(k, str) and isinstance(v, str) and k.strip() for k, v in data.items()):
            raise JobError("Pronunciation overrides must be a JSON object mapping written words to spoken words.")
        clean = {k.strip(): v.strip() for k, v in data.items() if v.strip()}
        ep_mod.save(ep / "say.json", json.dumps(clean, ensure_ascii=False, indent=2) + "\n")
        return {"ok": True, "say": clean}

    def save_answer(self, ep_id: str, body: dict[str, Any]) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        ep_mod, _ = _import_tools(self.root, self.bundle_root)
        stem = str(body.get("stem") or "").strip()
        if not QUESTION_STEM.fullmatch(stem):
            raise JobError("Invalid question name.")
        content = str(body.get("content") or "").strip()
        if not content:
            raise JobError("Answer cannot be empty.")
        ep_mod.save(ep / "answers" / f"{stem}.txt", content + "\n")
        return {"ok": True, "stem": stem}

    def save_seo(self, ep_id: str, body: dict[str, Any]) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        seo_input = body.get("seo") if isinstance(body.get("seo"), dict) else body
        try:
            clean = validate_seo_dict(seo_input)
        except AgentError as exc:
            raise JobError(str(exc)) from exc
        if len(json.dumps(clean, ensure_ascii=False).encode("utf-8")) > 200_000:
            raise JobError("SEO metadata is too large.")
        _atomic_write(ep / "seo.json", json.dumps(clean, ensure_ascii=False, indent=2) + "\n")
        exported = False
        if bool(body.get("export_upload", False)):
            parts = [f"TITLE\n{clean.get('title', '')}"]
            if clean.get("description"):
                parts.append(f"DESCRIPTION\n{clean['description']}")
            if clean.get("tags"):
                parts.append(f"TAGS\n{', '.join(clean['tags'])}")
            if clean.get("pinned_comment"):
                parts.append(f"PINNED COMMENT\n{clean['pinned_comment']}")
            _atomic_write(ep / "upload/title-and-description.txt", "\n\n".join(parts) + "\n")
            exported = True
        return {"ok": True, "seo": clean, "exported": exported}

    def save_performance(self, ep_id: str, body: dict[str, Any]) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        raw = body.get("performance") if isinstance(body.get("performance"), dict) else body
        if not isinstance(raw, dict):
            raise JobError("Performance metrics must be a JSON object.")
        url = str(raw.get("youtube_url") or "").strip()
        if url:
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname:
                raise JobError("YouTube URL must be empty or start with https://")
        checked: dict[str, Any] = {
            "published_date": str(raw.get("published_date") or "").strip()[:32],
            "youtube_url": url[:300],
            "notes": str(raw.get("notes") or "").strip()[:5000],
        }
        for k in ("views", "subs_gained"):
            val = raw.get(k)
            if val in (None, ""):
                continue
            if isinstance(val, bool):
                raise JobError(f"Metric '{k}' must be a whole number.")
            try:
                num = float(val)
            except (TypeError, ValueError) as exc:
                raise JobError(f"Metric '{k}' must be a number.") from exc
            if not math.isfinite(num) or num < 0:
                raise JobError(f"Metric '{k}' must be a non-negative number.")
            checked[k] = int(round(num))
        for k in ("ctr_pct", "avg_view_pct", "revenue_usd"):
            val = raw.get(k)
            if val in (None, ""):
                continue
            if isinstance(val, bool):
                raise JobError(f"Metric '{k}' must be a number.")
            try:
                num = float(val)
            except (TypeError, ValueError) as exc:
                raise JobError(f"Metric '{k}' must be a number.") from exc
            if not math.isfinite(num) or num < 0:
                raise JobError(f"Metric '{k}' must be a non-negative number.")
            if k in ("ctr_pct", "avg_view_pct") and num > 100:
                raise JobError(f"Metric '{k}' must be between 0 and 100.")
            checked[k] = round(num, 2)
        clean = sanitize_performance(checked)
        _atomic_write(ep / "performance.json", json.dumps(clean, ensure_ascii=False, indent=2) + "\n")
        return {"ok": True, "performance": clean}

    def save_feedback(self, ep_id: str, body: dict[str, Any]) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        content = body.get("content")
        if not isinstance(content, str):
            raise JobError("Feedback content must be text.")
        if len(content.encode("utf-8")) > 200_000:
            raise JobError("Feedback file exceeds the 200 KB limit.", 413)
        _atomic_write(ep / "feedback.md", content)
        return {"ok": True, "bytes_written": len(content.encode("utf-8"))}

    def _load_retention_module(self):
        candidates = [
            self.root / ".claude/skills/yt-retention/retention.py",
            self.bundle_root / ".claude/skills/yt-retention/retention.py",
            ROOT_DIR / ".claude/skills/yt-retention/retention.py",
        ]
        target = next((p for p in candidates if p.is_file()), None)
        if target is None:
            raise JobError("Retention analyzer script is missing.", 500)
        spec = importlib.util.spec_from_file_location("studio_retention", target)
        if spec is None or spec.loader is None:
            raise JobError("Could not load retention analyzer.", 500)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def analyze_retention(self, ep_id: str, body: dict[str, Any]) -> dict[str, Any]:
        ep = self.episode_dir(ep_id)
        ret = self._load_retention_module()
        curve_text = str(body.get("curve") or "").replace("\r\n", "\n")
        transcript_text = str(body.get("transcript") or "").replace("\r\n", "\n").strip()
        try:
            top = max(1, min(int(body.get("top") or 5), 10))
        except (TypeError, ValueError):
            top = 5

        pts: list[tuple[float, float]] = []
        for line in curve_text.splitlines():
            m = re.match(r"\s*([\d:.]+)\s*(?:[,;\t]\s*|\s+)([\d.]+)\s*%?", line)
            if m:
                try:
                    pts.append((ret.secs(m.group(1)), float(m.group(2))))
                except ValueError:
                    continue
        pts.sort()
        curve: list[tuple[float, float]] = []
        for t, p in pts:
            if not curve or t != curve[-1][0]:
                curve.append((t, p))
        if len(curve) < 3:
            raise JobError("Paste at least 3 retention points (for example: '0:00 100%' on each line).")

        cues: list[tuple[float, float, str]] = []
        used_voice_lines = False
        if transcript_text:
            if "-->" in transcript_text:
                for block in re.split(r"\n\s*\n", transcript_text):
                    blines = block.strip().split("\n")
                    for i, bl in enumerate(blines):
                        m = re.match(r"\s*([\d:.,]+)\s*-->\s*([\d:.,]+)", bl)
                        if m:
                            words = re.sub(r"<[^>]+>", "", " ".join(x.strip() for x in blines[i + 1:] if x.strip()))
                            cues.append((ret.secs(m.group(1)), ret.secs(m.group(2)), words))
                            break
            else:
                cues = ret.read_plain(transcript_text)
        else:
            wdata = _read_json(ep / "voice/lines.json")
            if isinstance(wdata, list):
                for row in wdata:
                    if isinstance(row, dict) and isinstance(row.get("text"), str):
                        try:
                            s = float(row.get("start") or 0)
                            e = float(row.get("end") or (s + 4))
                            cues.append((s, max(e, s + 0.5), row["text"]))
                        except (TypeError, ValueError):
                            continue
                used_voice_lines = bool(cues)

        steps: list[dict[str, float]] = []
        for (t0, p0), (t1, p1) in zip(curve, curve[1:]):
            dt = max(t1 - t0, 0.001)
            steps.append({"a": t0, "b": t1, "from": p0, "to": p1, "rate": (p0 - p1) / dt * 10})
        body_rates = sorted(s["rate"] for s in steps if s["a"] >= ret.INTRO and s["rate"] > 0) or [0.0]
        typical = body_rates[len(body_rates) // 2]
        steep = max(3 * typical, 1.5)
        falls: list[dict[str, float]] = []
        cur: dict[str, float] | None = None
        for i, s in enumerate(steps):
            if s["a"] >= ret.INTRO and s["rate"] >= steep:
                if cur and abs(cur["b"] - s["a"]) < 1e-6:
                    cur["b"] = s["b"]
                    cur["to"] = s["to"]
                else:
                    cur = {**s, "rose": 0.0}
                    j = i - 1
                    while j >= 0 and steps[j]["to"] > steps[j]["from"]:
                        cur["rose"] += steps[j]["to"] - steps[j]["from"]
                        j -= 1
                    falls.append(cur)
            else:
                cur = None
        for f in falls:
            f["lost"] = f["from"] - f["to"] - f["rose"]
            f["rate"] = (f["from"] - f["to"]) / max(f["b"] - f["a"], 0.001) * 10
        later = [f for f in falls if f["lost"] >= 1.0]
        ranked = sorted(later, key=lambda f: f["lost"] * f["rate"], reverse=True)[:top]

        spikes: list[dict[str, float]] = []
        up: dict[str, float] | None = None
        for s in steps:
            if s["to"] > s["from"]:
                if up and abs(up["b"] - s["a"]) < 1e-6:
                    up["b"] = s["b"]
                    up["to"] = s["to"]
                else:
                    up = dict(s)
                    spikes.append(up)
            else:
                up = None
        top_spikes = sorted((x for x in spikes if x["to"] - x["from"] >= 1.0), key=lambda x: x["to"] - x["from"], reverse=True)[:3]

        intro_pts = [p for t, p in curve if t <= ret.INTRO]
        intro_lost = round(curve[0][1] - min(intro_pts), 1) if intro_pts and any(s["a"] < ret.INTRO for s in steps) else 0.0
        return {
            "ok": True,
            "points": len(curve),
            "duration": ret.clock(curve[-1][0]),
            "end_pct": round(curve[-1][1], 1),
            "intro_lost": intro_lost,
            "used_voice_lines": used_voice_lines,
            "drops": [
                {
                    "at": ret.clock(f["a"]),
                    "end": ret.clock(f["b"]),
                    "from_pct": round(f["from"], 1),
                    "to_pct": round(f["to"], 1),
                    "lost": round(f["lost"], 1),
                    "ratio": round(f["rate"] / typical, 1) if typical > 0 else 0.0,
                    "said": ret.said_at(cues, f["a"], f["b"]) if cues else "",
                }
                for f in ranked
            ],
            "spikes": [
                {
                    "at": ret.clock(s["a"]),
                    "end": ret.clock(s["b"]),
                    "gained": round(s["to"] - s["from"], 1),
                    "said": ret.said_at(cues, s["a"], s["b"]) if cues else "",
                }
                for s in top_spikes
            ],
        }

    def append_retention_note(self, body: dict[str, Any]) -> dict[str, Any]:
        title = str(body.get("title") or "").strip()[:120]
        at = str(body.get("at") or "").strip()[:24]
        why = str(body.get("why") or "").strip().rstrip(".")[:500]
        fix = str(body.get("fix") or "").strip().rstrip(".")[:500]
        if not title or not at or not why or not fix:
            raise JobError("Title, timestamp, reason, and fix are all required.")
        notes_path = self.root / "docs/RETENTION_NOTES.md"
        notes_path.parent.mkdir(parents=True, exist_ok=True)
        existing = _read_text(notes_path, 200_000)
        if not existing:
            existing = "# Retention notes\n\nWhere viewers left, why, and the fix. Read this before every script. Public file: no view counts, percentages or income.\n"
        entry = f"\n- **{datetime.date.today().isoformat()}, {title}, {at}:** {why}. Fix: {fix}.\n"
        updated = existing + entry
        _atomic_write(notes_path, updated)
        return {"ok": True, "path": "docs/RETENTION_NOTES.md", "content": updated}

    def _read_csv_rows(self, path: Path, limit: int = 200) -> list[dict[str, str]]:
        raw = _read_text(path, 500_000)
        if not raw:
            return []
        try:
            reader = csv.DictReader(io.StringIO(raw))
            return [{k: (v or "") for k, v in row.items() if k} for _, row in zip(range(limit), reader)]
        except csv.Error:
            return []

    def research_overview(self) -> dict[str, Any]:
        eps = self.ultron._agent.episode_status()["episodes"]
        analytics_rows: list[dict[str, Any]] = []
        views_total = 0
        subs_total = 0
        revenue_total = 0.0
        ctrs: list[float] = []
        rets: list[float] = []
        best_ep: dict[str, Any] | None = None
        for ep in eps:
            perf = ep.get("performance") or {}
            row = {
                "id": ep["id"],
                "title": ep["title"],
                "mode": ep["mode"],
                "words": ep["words"],
                "has_seo": ep.get("has_seo", False),
                "has_feedback": ep.get("has_feedback", False),
                "performance": perf,
                "next_step": ep["next_step"],
            }
            analytics_rows.append(row)
            if isinstance(perf.get("views"), int):
                views_total += perf["views"]
                if best_ep is None or perf["views"] > (best_ep.get("views") or 0):
                    best_ep = {"id": ep["id"], "title": ep["title"], "views": perf["views"]}
            if isinstance(perf.get("subs_gained"), int):
                subs_total += perf["subs_gained"]
            if isinstance(perf.get("revenue_usd"), (int, float)):
                revenue_total += float(perf["revenue_usd"])
            if isinstance(perf.get("ctr_pct"), (int, float)):
                ctrs.append(float(perf["ctr_pct"]))
            if isinstance(perf.get("avg_view_pct"), (int, float)):
                rets.append(float(perf["avg_view_pct"]))

        audit_raw = _read_json(self.root / "research/out/channels.json")
        audit_results = audit_raw if isinstance(audit_raw, list) else []
        return {
            "yt_dlp_installed": importlib.util.find_spec("yt_dlp") is not None,
            "channels_benchmark": self._read_csv_rows(self.root / "research/channels.csv"),
            "topics_results": self._read_csv_rows(self.root / "research/out/topics.csv"),
            "formats_results": self._read_csv_rows(self.root / "research/out/formats.csv"),
            "audit_results": audit_results,
            "topics_txt": _read_text(self.root / "research/topics.txt", 100_000),
            "channels_txt": _read_text(self.root / "research/channels.txt", 100_000),
            "retention_notes": _read_text(self.root / "docs/RETENTION_NOTES.md", 50_000),
            "analytics": {
                "episodes": analytics_rows,
                "totals": {
                    "total_views": views_total,
                    "avg_ctr": round(sum(ctrs) / len(ctrs), 2) if ctrs else None,
                    "avg_retention": round(sum(rets) / len(rets), 2) if rets else None,
                    "total_subs": subs_total,
                    "total_revenue": round(revenue_total, 2),
                    "best_episode": best_ep,
                },
            },
        }

    def save_research_list(self, body: dict[str, Any]) -> dict[str, Any]:
        kind = str(body.get("kind") or "").strip().lower()
        if kind not in RESEARCH_LISTS:
            raise JobError("List kind must be 'topics' or 'channels'.")
        content = body.get("content")
        if not isinstance(content, str):
            raise JobError("List content must be text.")
        if len(content.encode("utf-8")) > 100_000:
            raise JobError("List file exceeds the 100 KB limit.", 413)
        rel = RESEARCH_LISTS[kind]
        _atomic_write(self.root / rel, content)
        return {"ok": True, "kind": kind, "path": rel}

    def playbooks(self) -> dict[str, Any]:
        items = []
        for key, (title, rel) in PLAYBOOKS.items():
            items.append({
                "key": key,
                "title": title,
                "path": rel,
                "content": _read_text(self.root / rel, 200_000),
            })
        return {"playbooks": items}

    def save_playbook(self, key: str, body: dict[str, Any]) -> dict[str, Any]:
        if key not in PLAYBOOKS:
            raise JobError("Unknown playbook key.", 404)
        content = body.get("content")
        if not isinstance(content, str):
            raise JobError("Playbook content must be text.")
        if len(content.encode("utf-8")) > 200_000:
            raise JobError("Playbook exceeds the 200 KB limit.", 413)
        title, rel = PLAYBOOKS[key]
        _atomic_write(self.root / rel, content)
        return {"ok": True, "key": key, "title": title, "path": rel}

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
                    if path == "/api/research":
                        self._send_json(app.research_overview())
                        return
                    if path == "/api/playbooks":
                        self._send_json(app.playbooks())
                        return
                    if path == "/api/cloud/status":
                        force = (qs.get("force") or [""])[0] == "1"
                        self._send_json(app.cloud.status(force=force))
                        return
                    if path == "/api/settings":
                        self._send_json(masked_settings(app.root, app.desktop_mode))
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
                        lib_dir = app._lib_dir(kind)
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
                    if path == "/api/settings":
                        self._send_json(app.save_settings_api(body))
                        return
                    if path == "/api/episodes/new":
                        self._send_json(app.create_episode(body))
                        return
                    m = re.fullmatch(
                        r"/api/episodes/([a-z0-9][a-z0-9-]{0,60})/(script|say|answer|checks|insights|seo|performance|feedback|retention/analyze)",
                        path,
                    )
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
                        elif sub == "seo":
                            self._send_json(app.save_seo(ep_id, body))
                        elif sub == "performance":
                            self._send_json(app.save_performance(ep_id, body))
                        elif sub == "feedback":
                            self._send_json(app.save_feedback(ep_id, body))
                        elif sub == "retention/analyze":
                            self._send_json(app.analyze_retention(ep_id, body))
                        return
                    if path == "/api/research/lists":
                        self._send_json(app.save_research_list(body))
                        return
                    if path == "/api/retention/note":
                        self._send_json(app.append_retention_note(body))
                        return
                    pm = re.fullmatch(r"/api/playbooks/([a-z]+)", path)
                    if pm:
                        self._send_json(app.save_playbook(pm.group(1), body))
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
