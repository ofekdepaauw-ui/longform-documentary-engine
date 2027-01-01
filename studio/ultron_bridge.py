"""Thread-safe bridge connecting the Studio UI sidebar to Ultron v0.3 with interactive approvals."""
from __future__ import annotations

import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ultron.agent import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_OLLAMA_BASE,
    DEFAULT_OLLAMA_MODEL,
    SESSION_NAME,
    Agent,
    AgentConfig,
    AgentError,
    list_ollama_models,
)


@dataclass
class PendingApproval:
    id: str
    header: str
    diff: str
    raw_summary: str
    created_at: float
    event: threading.Event = field(default_factory=threading.Event)
    decision: bool = False


class UltronBridge:
    """Runs Ultron v0.3 turns off the HTTP thread and pauses for UI approval cards."""

    def __init__(self, root: Path, config: AgentConfig | None = None, tools_root: Path | None = None) -> None:
        self.root = root.resolve()
        self.tools_root = (tools_root or self.root).resolve()
        self._lock = threading.Lock()
        self._config = config or self._initial_config()
        self._busy = False
        self._active_session = "studio"
        self._activity: list[str] = []
        self._last_error = ""
        self._pending: PendingApproval | None = None
        self._models_cache: tuple[float, list[str]] = (0.0, [])
        self._agent = self._make_agent(self._config, self._active_session)

    def _initial_config(self) -> AgentConfig:
        if not os.getenv("ULTRON_PROVIDER", "").strip() and os.getenv("GEMINI_API_KEY", "").strip():
            try:
                return AgentConfig.for_provider("gemini")
            except AgentError:
                pass
        try:
            return AgentConfig.from_env()
        except AgentError:
            return AgentConfig.for_provider("ollama")

    def reload_env(self) -> None:
        """Refresh provider/API key from environment after Settings change."""
        with self._lock:
            if self._busy:
                return
            forced = os.getenv("ULTRON_PROVIDER", "").strip().lower()
            gem_key = os.getenv("GEMINI_API_KEY", "").strip()
            if forced == "ollama":
                new_cfg = AgentConfig.for_provider("ollama")
            elif gem_key and (not forced or forced == "gemini"):
                model = self._config.model if self._config.provider == "gemini" else ""
                new_cfg = AgentConfig.for_provider("gemini", model=model)
            elif self._config.provider == "gemini" and not gem_key:
                new_cfg = AgentConfig.for_provider("ollama")
            else:
                return
            self._config = new_cfg
            self._agent.config = new_cfg
            self._last_error = ""

    def _make_agent(self, config: AgentConfig, session_id: str) -> Agent:
        return Agent(
            self.root,
            config=config,
            approve=self._request_approval,
            output=lambda _: None,
            on_event=self._on_event,
            session_id=session_id,
            tools_root=self.tools_root,
        )

    def _valid_session(self, session_id: str) -> str:
        sid = (session_id or "studio").strip().lower()
        if not SESSION_NAME.fullmatch(sid):
            raise AgentError("Invalid Ultron session id.")
        return sid

    def _on_event(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        tool = str(event.get("tool") or "")
        with self._lock:
            if kind == "tool_start":
                label = f"Running {tool}…"
                self._activity.append(label)
                self._activity = self._activity[-8:]
            elif kind == "tool_end":
                status = "done" if event.get("ok") else "returned an error"
                self._activity.append(f"{tool} {status}")
                self._activity = self._activity[-8:]

    def _request_approval(self, summary: str) -> bool:
        lines = summary.split("\n", 1)
        header = lines[0]
        diff = lines[1] if len(lines) > 1 else ""
        pending = PendingApproval(
            id=uuid.uuid4().hex[:12],
            header=header,
            diff=diff,
            raw_summary=summary,
            created_at=time.time(),
        )
        with self._lock:
            self._pending = pending
            self._activity.append("Waiting for your approval…")
            self._activity = self._activity[-8:]
        decided = pending.event.wait(timeout=600)
        with self._lock:
            if self._pending and self._pending.id == pending.id:
                self._pending = None
            return bool(decided and pending.decision)

    def decide(self, approval_id: str, allow: bool) -> dict[str, Any]:
        with self._lock:
            pending = self._pending
            if not pending or pending.id != approval_id:
                raise AgentError("No matching approval request is waiting.")
            pending.decision = bool(allow)
            pending.event.set()
            self._activity.append("Approved — applying…" if allow else "Declined")
            self._activity = self._activity[-8:]
            return {"ok": True, "approval_id": approval_id, "approved": bool(allow)}

    def _ollama_models(self, force: bool = False) -> list[str]:
        now = time.monotonic()
        ts, cached = self._models_cache
        if not force and now - ts < 15.0:
            return cached
        models = list_ollama_models(
            self._config.base_url if self._config.provider == "ollama" else DEFAULT_OLLAMA_BASE,
            timeout=1.5,
        )
        self._models_cache = (now, models)
        return models

    def configure(self, provider: str, model: str = "") -> dict[str, Any]:
        with self._lock:
            if self._busy:
                raise AgentError("Wait for Ultron's current reply to finish before switching models.")
            new_cfg = AgentConfig.for_provider(provider, model=model)
            self._config = new_cfg
            self._agent.config = new_cfg
            self._last_error = ""
        return self.state(self._active_session)

    def send(self, session_id: str, prompt: str) -> dict[str, Any]:
        sid = self._valid_session(session_id)
        text = (prompt or "").strip()
        if not text:
            raise AgentError("Message cannot be empty.")
        with self._lock:
            if self._busy:
                raise AgentError("Ultron is already working on a message. Wait a moment or resolve the approval card.")
            if sid != self._active_session:
                self._active_session = sid
                self._agent.load_session(sid)
            self._busy = True
            self._last_error = ""
            self._activity = ["Thinking…"]
            agent = self._agent

        def worker() -> None:
            try:
                agent.run(text, keep_history=True)
            except Exception as exc:
                with self._lock:
                    self._last_error = agent._scrub(str(exc))
            finally:
                with self._lock:
                    self._busy = False
                    if self._pending is not None:
                        self._pending.decision = False
                        self._pending.event.set()
                        self._pending = None

        threading.Thread(target=worker, daemon=True).start()
        return self.state(sid)

    def clear(self, session_id: str) -> dict[str, Any]:
        sid = self._valid_session(session_id)
        with self._lock:
            if self._busy:
                raise AgentError("Cannot clear chat while Ultron is working.")
            if sid != self._active_session:
                self._active_session = sid
            self._agent.clear_session(sid)
            self._activity = []
            self._last_error = ""
        return self.state(sid)

    def _visible_messages(self, history: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for m in history:
            role = m.get("role")
            if role == "user":
                out.append({"role": "user", "content": str(m.get("content") or "")})
            elif role == "assistant":
                content = m.get("content")
                calls = m.get("tool_calls") or []
                if content:
                    out.append({"role": "assistant", "content": str(content)})
                elif calls:
                    names = [str(c.get("function", {}).get("name") or "tool") for c in calls if isinstance(c, dict)]
                    out.append({"role": "tool_note", "content": "Used tools: " + ", ".join(names)})
        return out

    def state(self, session_id: str = "") -> dict[str, Any]:
        sid = self._valid_session(session_id or self._active_session)
        with self._lock:
            if not self._busy and sid != self._active_session:
                self._active_session = sid
                self._agent.load_session(sid)
            pending = None
            if self._pending is not None:
                pending = {
                    "id": self._pending.id,
                    "header": self._pending.header,
                    "diff": self._pending.diff,
                }
            messages = self._visible_messages(self._agent.history)
            cfg = self._config
            busy = self._busy
            activity = list(self._activity)
            error = self._last_error
        ollama_models = self._ollama_models()
        return {
            "session": sid,
            "provider": cfg.provider,
            "model": cfg.model,
            "default_ollama_model": DEFAULT_OLLAMA_MODEL,
            "default_gemini_model": DEFAULT_GEMINI_MODEL,
            "ollama_models": ollama_models,
            "ollama_online": bool(ollama_models),
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "busy": busy,
            "activity": activity,
            "error": error,
            "pending_approval": pending,
            "messages": messages,
        }
