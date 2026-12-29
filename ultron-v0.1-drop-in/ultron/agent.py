"""Small OpenAI-compatible agent runtime. No arbitrary shell or network tools."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class AgentConfig:
    base_url: str = "http://localhost:11434/v1"
    model: str = "qwen2.5-coder:7b"
    api_key: str = "ollama"
    timeout: int = 180
    max_turns: int = 12

    @classmethod
    def from_env(cls) -> "AgentConfig":
        return cls(
            base_url=os.getenv("ULTRON_BASE_URL", cls.base_url).rstrip("/"),
            model=os.getenv("ULTRON_MODEL", cls.model),
            api_key=os.getenv("ULTRON_API_KEY", "ollama"),
            timeout=max(10, min(int(os.getenv("ULTRON_TIMEOUT", "180")), 600)),
            max_turns=max(1, min(int(os.getenv("ULTRON_MAX_TURNS", "12")), 30)),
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
    ) -> None:
        self.root = root.resolve()
        self.config = config or AgentConfig.from_env()
        self.approve = approve or (lambda summary: input(f"\nUltron requests approval: {summary}\nAllow? [y/N] ").strip().lower() == "y")
        self.output = output
        self.tools: dict[str, Callable[..., Any]] = {
            "list_files": self.list_files,
            "read_file": self.read_file,
            "search_text": self.search_text,
            "git_status": self.git_status,
            "run_tests": self.run_tests,
            "write_file": self.write_file,
        }

    @staticmethod
    def tool_specs() -> list[dict[str, Any]]:
        def spec(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
            return {"type": "function", "function": {"name": name, "description": description,
                    "parameters": {"type": "object", "properties": properties, "required": required, "additionalProperties": False}}}
        path = {"type": "string", "description": "Repository-relative path"}
        return [
            spec("list_files", "List repository files. Excludes Git internals and common generated directories.", {"path": path}, []),
            spec("read_file", "Read a UTF-8 text file inside the repository.", {"path": path}, ["path"]),
            spec("search_text", "Search tracked-style text files for a literal string.", {"query": {"type": "string"}, "path": path}, ["query"]),
            spec("git_status", "Read-only git status and diff summary.", {}, []),
            spec("run_tests", "Run the repository's fixed test/security check: bash tests/check.sh. No shell arguments are accepted.", {}, []),
            spec("write_file", "Create or replace a UTF-8 text file. Requires interactive owner approval every time. Never use for secrets or episode production data.", {"path": path, "content": {"type": "string"}}, ["path", "content"]),
        ]

    def _path(self, relative: str, *, for_write: bool = False) -> Path:
        if not isinstance(relative, str) or not relative or "\x00" in relative:
            raise AgentError("Invalid repository path")
        p = (self.root / relative).resolve()
        try:
            p.relative_to(self.root)
        except ValueError as exc:
            raise AgentError("Path escapes the repository") from exc
        parts = Path(relative).parts
        blocked = {".git", ".venv", "node_modules", "__pycache__"}
        if any(part in blocked for part in parts):
            raise AgentError("Access to generated or Git-internal paths is blocked")
        name = p.name.lower()
        if name in {".env", ".env.local", "id_rsa", "id_ed25519"} or any(x in name for x in ("secret", "credential", "token")) or p.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}:
            raise AgentError("Potentially sensitive files are blocked")
        if for_write and ("episodes" in parts or "library" in parts):
            raise AgentError("Ultron v0.1 cannot write episode or shared asset data")
        return p

    def list_files(self, path: str = ".") -> dict[str, Any]:
        base = self._path(path)
        if not base.is_dir():
            raise AgentError("Path is not a directory")
        ignored = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
        found: list[str] = []
        for current, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in ignored)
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

    def write_file(self, path: str, content: str) -> dict[str, Any]:
        target = self._path(path, for_write=True)
        if not isinstance(content, str) or len(content.encode("utf-8")) > 500_000:
            raise AgentError("Content must be UTF-8 text no larger than 500 KB")
        summary = f"write {path} ({'replace existing file' if target.exists() else 'create new file'}, {len(content)} bytes)"
        if not self.approve(summary):
            return {"approved": False, "message": "Owner declined file write"}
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
        return {"approved": True, "path": path, "bytes_written": len(content.encode("utf-8"))}

    def _request(self, messages: list[dict[str, Any]]) -> dict[str, Any]:
        body = json.dumps({"model": self.config.model, "messages": messages, "tools": self.tool_specs(), "tool_choice": "auto", "temperature": 0.2}).encode()
        req = urllib.request.Request(self.config.base_url + "/chat/completions", data=body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.config.api_key}"})
        try:
            with urllib.request.urlopen(req, timeout=self.config.timeout) as response:
                data = json.loads(response.read(8_000_000))
        except urllib.error.HTTPError as exc:
            detail = exc.read(4000).decode("utf-8", errors="replace")
            raise AgentError(f"Model endpoint returned HTTP {exc.code}: {detail}") from exc
        except (OSError, TimeoutError, json.JSONDecodeError) as exc:
            raise AgentError(f"Could not reach model endpoint {self.config.base_url}: {exc}") from exc
        try:
            return data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AgentError("Model endpoint returned an unsupported chat-completions response") from exc

    def run(self, prompt: str) -> str:
        if not prompt.strip():
            raise AgentError("Prompt cannot be empty")
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": (
                "You are Ultron, a careful engineering agent for this repository. "
                "Inspect before proposing changes. Use only the provided tools. Never invent tool results. "
                "Do not request secrets, alter production episode data, publish, upload, spend money, "
                "change repository visibility, rewrite Git history, or bypass approval. "
                "File writes and test execution require owner approval. There is no arbitrary shell tool. "
                "Prefer small, tested changes and report exactly what changed and what remains unverified."
            )},
            {"role": "user", "content": prompt},
        ]
        for _ in range(self.config.max_turns):
            message = self._request(messages)
            calls = message.get("tool_calls") or []
            messages.append({"role": "assistant", "content": message.get("content"), **({"tool_calls": calls} if calls else {})})
            if not calls:
                return message.get("content") or "Ultron finished without a text response."
            for call in calls:
                fn = call.get("function", {})
                name = fn.get("name")
                call_id = call.get("id") or call.get("tool_call_id") or ""
                try:
                    if name not in self.tools:
                        raise AgentError(f"Tool is not allowed: {name}")
                    args = json.loads(fn.get("arguments") or "{}")
                    if not isinstance(args, dict):
                        raise AgentError("Tool arguments must be a JSON object")
                    result = self.tools[name](**args)
                    payload = json.dumps(result, ensure_ascii=False)
                except Exception as exc:  # tool errors are returned to the model, not hidden
                    payload = json.dumps({"error": f"{type(exc).__name__}: {str(exc)[:1000]}"})
                messages.append({"role": "tool", "tool_call_id": call_id, "content": payload})
        raise AgentError(f"Ultron reached its {self.config.max_turns}-turn limit")
