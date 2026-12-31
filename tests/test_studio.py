"""Tests for Local Documentary Studio server, security guards, Range media streaming, job lock, and Ultron approval bridge."""
from __future__ import annotations

import http.client
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from studio.server import StudioApp

REAL = Path(__file__).resolve().parent.parent


class StudioServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "episodes").mkdir()
        shutil.copytree(REAL / "library/sfx", self.root / "library/sfx")
        shutil.copytree(REAL / "library/music", self.root / "library/music")
        shutil.copytree(REAL / "tools", self.root / "tools")
        # Create one sample episode with a waiting question
        ep = self.root / "episodes/001-demo"
        (ep / "ask").mkdir(parents=True)
        (ep / "answers").mkdir()
        (ep / "script.md").write_text("# Demo Documentary\n\n## 1. Hook\n\n*(curious)* You see a number.\n", encoding="utf-8")
        (ep / "claims.json").write_text("[]", encoding="utf-8")
        (ep / "episode.json").write_text(json.dumps({"mode": "ready-made"}), encoding="utf-8")
        (ep / "ask/1-topic.md").write_text("Pick a title.", encoding="utf-8")

        self.app = StudioApp(self.root, port=0)
        self.srv = self.app.start(0)
        self.port = self.app.port
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.app.jobs.stop()
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None, headers: dict | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        hdrs = dict(headers or {})
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        if method != "GET" and "X-Studio-Token" not in hdrs:
            hdrs["X-Studio-Token"] = self.app.csrf_token
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        out_hdrs = dict(resp.getheaders())
        conn.close()
        return resp.status, data, out_hdrs

    def test_html_security_and_system_redaction(self):
        st, html, _ = self._req("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn(self.app.csrf_token.encode(), html)

        # Host header check
        st, _, _ = self._req("GET", "/api/health", headers={"Host": "evil.example"})
        self.assertEqual(st, 403)

        # CSRF & Origin checks
        st, _, _ = self._req("POST", "/api/episodes/new", body={}, headers={"X-Studio-Token": ""})
        self.assertEqual(st, 403)
        st, _, _ = self._req("POST", "/api/episodes/new", body={}, headers={"Origin": "http://evil.example"})
        self.assertEqual(st, 403)

        # GEMINI_API_KEY never leaks
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "super-secret-value"}, clear=False):
            st, data, _ = self._req("GET", "/api/system")
        self.assertEqual(st, 200)
        self.assertNotIn(b"super-secret-value", data)
        self.assertTrue(json.loads(data)["gemini_key_configured"])

    def test_episode_crud_and_checks(self):
        st, data, _ = self._req("GET", "/api/episodes")
        self.assertEqual(st, 200)
        eps = json.loads(data)["episodes"]
        self.assertEqual(eps[0]["id"], "001-demo")

        st, data, _ = self._req("GET", "/api/episodes/001-demo")
        self.assertEqual(st, 200)
        detail = json.loads(data)
        self.assertEqual(detail["waiting_questions"][0]["stem"], "1-topic")

        # Create ready-made episode
        st, data, _ = self._req("POST", "/api/episodes/new", body={
            "mode": "ready-made",
            "id": "005-fresh",
            "script": "# Fresh Film\n\n## 1. Start\n\n*(calm)* Hello world.\n",
        })
        self.assertEqual(st, 200, data)
        self.assertTrue((self.root / "episodes/005-fresh/script.md").is_file())

        # Hostile episode name refused
        st, _, _ = self._req("POST", "/api/episodes/new", body={"mode": "ready-made", "id": "../bad", "script": "# X\n"})
        self.assertEqual(st, 400)

        # Dry-run & real script save with backup
        st, data, _ = self._req("POST", "/api/episodes/001-demo/script", body={
            "script": "# Demo Documentary\n\n## 1. Hook\n\n*(curious)* Updated line.\n",
            "dry_run": True,
        })
        self.assertEqual(st, 200)
        self.assertIn("You see a number.", (self.root / "episodes/001-demo/script.md").read_text(encoding="utf-8"))
        st, data, _ = self._req("POST", "/api/episodes/001-demo/script", body={
            "script": "# Demo Documentary\n\n## 1. Hook\n\n*(curious)* Updated line.\n",
        })
        self.assertEqual(st, 200)
        self.assertTrue((self.root / json.loads(data)["backup"]).is_file())

        # Pronunciation overrides & answer saving
        st, data, _ = self._req("POST", "/api/episodes/001-demo/say", body={"say": {"EY": "E Y"}})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads((self.root / "episodes/001-demo/say.json").read_text(encoding="utf-8")), {"EY": "E Y"})
        st, _, _ = self._req("POST", "/api/episodes/001-demo/answer", body={"stem": "1-topic", "content": "{\"title\":\"Ok\"}"})
        self.assertEqual(st, 200)
        self.assertTrue((self.root / "episodes/001-demo/answers/1-topic.txt").is_file())

        # Validators run cleanly
        st, data, _ = self._req("POST", "/api/episodes/001-demo/checks", body={})
        self.assertEqual(st, 200)
        self.assertIn("story", json.loads(data)["checks"])

    def test_audio_library_and_range_streaming(self):
        st, data, _ = self._req("GET", "/api/library/audio")
        self.assertEqual(st, 200)
        lib = json.loads(data)
        self.assertEqual(len(lib["sfx"]), 31)
        self.assertEqual(len(lib["music"]), 11)

        st, body, hdrs = self._req("GET", "/media/library/sfx/gavel.ogg", headers={"Range": "bytes=0-99"})
        self.assertEqual(st, 206)
        self.assertEqual(len(body), 100)
        self.assertTrue(hdrs.get("Content-Range", "").startswith("bytes 0-99/"))

        # Traversal rejected
        (self.root / ".env").write_text("SECRET=1", encoding="utf-8")
        st, _, _ = self._req("GET", "/media/episode/001-demo/../../.env")
        self.assertIn(st, (403, 404))

    def test_job_single_instance_lock_and_stop(self):
        # Replace lines.py with a tiny sleeper so we can test single-job lock and stop safely
        (self.root / "tools/lines.py").write_text("import time; print('sleeping', flush=True); time.sleep(30)\n", encoding="utf-8")
        st, data, _ = self._req("POST", "/api/jobs/start", body={"action": "lines", "episode": "001-demo"})
        self.assertEqual(st, 200, data)
        self.assertEqual(json.loads(data)["status"], "running")

        st, _, _ = self._req("POST", "/api/jobs/start", body={"action": "lines", "episode": "001-demo"})
        self.assertEqual(st, 409)

        st, data, _ = self._req("POST", "/api/jobs/stop", body={})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(data)["status"], "stopped")

    def test_ultron_bridge_approval_flow(self):
        replies = iter([
            {"tool_calls": [{"id": "c1", "function": {"name": "edit_episode_file", "arguments": {"episode": "001-demo", "filename": "script.md", "old_text": "number", "new_text": "chart"}}}]},
            {"content": "Updated script.md."},
        ])
        with mock.patch.object(self.app.ultron._agent, "_request", side_effect=lambda _: next(replies)):
            st, _, _ = self._req("POST", "/api/ultron/chat", body={"session": "ep-001-demo", "message": "Swap number for chart"})
            self.assertEqual(st, 200)
            pending = None
            for _ in range(40):
                st, data, _ = self._req("GET", "/api/ultron/state?session=ep-001-demo")
                info = json.loads(data)
                if info["pending_approval"]:
                    pending = info["pending_approval"]
                    break
                time.sleep(0.05)
            self.assertIsNotNone(pending, "Expected Ultron approval card with diff")
            self.assertIn("-*(curious)* You see a number.", pending["diff"])
            self.assertIn("+*(curious)* You see a chart.", pending["diff"])

            st, _, _ = self._req("POST", "/api/ultron/approve", body={"approval_id": pending["id"], "allow": True})
            self.assertEqual(st, 200)
            for _ in range(40):
                st, data, _ = self._req("GET", "/api/ultron/state?session=ep-001-demo")
                info = json.loads(data)
                if not info["busy"]:
                    break
                time.sleep(0.05)
            self.assertFalse(info["busy"])
            self.assertIn("You see a chart.", (self.root / "episodes/001-demo/script.md").read_text(encoding="utf-8"))
            self.assertEqual(info["messages"][-1]["content"], "Updated script.md.")


if __name__ == "__main__":
    unittest.main()
