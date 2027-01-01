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
        (self.root / "research").mkdir()
        (self.root / "research/channels.csv").write_text(
            "name,handle,subs,views,focus\nDemo Channel,@demo,10000,500000,business\n",
            encoding="utf-8",
        )
        (self.root / "research/topics.txt").write_text("why malls failed\n", encoding="utf-8")
        (self.root / "research/channels.txt").write_text("@demo\n", encoding="utf-8")
        (self.root / "docs").mkdir()
        for fname, heading in (
            ("PRODUCTION_CHECKLIST.md", "# Production Checklist\n"),
            ("KEYWORDS.md", "# Keywords\n"),
            ("MONETIZATION.md", "# Monetization\n"),
            ("RETENTION_NOTES.md", "# Retention notes\n"),
        ):
            (self.root / "docs" / fname).write_text(heading, encoding="utf-8")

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

    def test_v11_seo_performance_feedback_retention_and_playbooks(self):
        # SEO validation, save, and upload/ export
        st, _, _ = self._req("POST", "/api/episodes/001-demo/seo", body={"seo": {"title": 123}})
        self.assertEqual(st, 400)
        st, data, _ = self._req("POST", "/api/episodes/001-demo/seo", body={
            "seo": {
                "title": "Demo SEO Title",
                "description": "Strong hook line.",
                "tags": ["doc", "history"],
                "target_keywords": ["demo history"],
                "pinned_comment": "What next?",
                "thumbnail_idea": "BIG CHART",
            },
            "export_upload": True,
        })
        self.assertEqual(st, 200, data)
        self.assertTrue(json.loads(data)["exported"])
        exported = (self.root / "episodes/001-demo/upload/title-and-description.txt").read_text(encoding="utf-8")
        for section in ("TITLE\nDemo SEO Title", "DESCRIPTION\nStrong hook line.", "TAGS\ndoc, history", "PINNED COMMENT\nWhat next?"):
            self.assertIn(section, exported)

        # Performance validation & save + analytics rollup
        st, _, _ = self._req("POST", "/api/episodes/001-demo/performance", body={"performance": {"youtube_url": "javascript:alert(1)"}})
        self.assertEqual(st, 400)
        st, _, _ = self._req("POST", "/api/episodes/001-demo/performance", body={"performance": {"ctr_pct": 120}})
        self.assertEqual(st, 400)
        st, data, _ = self._req("POST", "/api/episodes/001-demo/performance", body={
            "performance": {
                "published_date": "2026-12-30",
                "youtube_url": "https://www.youtube.com/watch?v=abc123",
                "views": 2500,
                "ctr_pct": 7.5,
                "avg_view_pct": 51.2,
                "subs_gained": 80,
                "revenue_usd": 14.25,
                "notes": "Hook outperformed.",
            },
        })
        self.assertEqual(st, 200, data)
        self.assertTrue((self.root / "episodes/001-demo/performance.json").is_file())

        # Feedback save + visible in episode detail
        st, data, _ = self._req("POST", "/api/episodes/001-demo/feedback", body={"content": "## Comments\n- Great pacing.\n"})
        self.assertEqual(st, 200, data)
        st, data, _ = self._req("GET", "/api/episodes/001-demo")
        self.assertEqual(st, 200)
        detail = json.loads(data)
        self.assertIn("Great pacing.", detail["feedback_md"])
        self.assertIsInstance(detail["checklist"], list)
        self.assertTrue(len(detail["checklist"]) > 0)

        # Retention analysis validation, auto-match voice/lines.json, drops & spikes, and retention note append
        st, _, _ = self._req("POST", "/api/episodes/001-demo/retention/analyze", body={"curve": "0:00 100%\n0:30 70%"})
        self.assertEqual(st, 400)
        (self.root / "episodes/001-demo/voice").mkdir(parents=True, exist_ok=True)
        (self.root / "episodes/001-demo/voice/lines.json").write_text(
            json.dumps([
                {"start": 0.0, "end": 30.0, "text": "Intro hook line."},
                {"start": 30.0, "end": 90.0, "text": "Slow backstory detour."},
                {"start": 90.0, "end": 120.0, "text": "Big reveal payoff."},
                {"start": 120.0, "end": 180.0, "text": "Final twist."},
            ]),
            encoding="utf-8",
        )
        curve = "\n".join([
            "0:00 100%",
            "0:30 70%",
            "1:00 69%",
            "1:30 55%",
            "2:00 58%",
            "2:30 57%",
            "3:00 56%",
        ])
        st, data, _ = self._req("POST", "/api/episodes/001-demo/retention/analyze", body={"curve": curve})
        self.assertEqual(st, 200, data)
        ret = json.loads(data)
        self.assertTrue(ret["used_voice_lines"])
        self.assertTrue(len(ret["drops"]) >= 1)
        self.assertIn("Slow backstory detour.", ret["drops"][0]["said"])
        self.assertTrue(len(ret["spikes"]) >= 1)
        self.assertIn("Big reveal payoff.", ret["spikes"][0]["said"])

        st, data, _ = self._req("POST", "/api/retention/note", body={
            "title": "Demo Film",
            "at": "1:00",
            "why": "Backstory dragged",
            "fix": "Cut to the reveal sooner",
        })
        self.assertEqual(st, 200, data)
        notes = (self.root / "docs/RETENTION_NOTES.md").read_text(encoding="utf-8")
        self.assertIn("Demo Film, 1:00", notes)
        self.assertIn("Cut to the reveal sooner", notes)

        # Research overview & list editing
        st, data, _ = self._req("GET", "/api/research")
        self.assertEqual(st, 200, data)
        res = json.loads(data)
        self.assertEqual(len(res["channels_benchmark"]), 1)
        self.assertEqual(res["channels_benchmark"][0]["handle"], "@demo")
        self.assertEqual(res["analytics"]["totals"]["total_views"], 2500)
        self.assertEqual(res["analytics"]["totals"]["best_episode"]["id"], "001-demo")

        st, _, _ = self._req("POST", "/api/research/lists", body={"kind": "bad", "content": "x"})
        self.assertEqual(st, 400)
        st, _, _ = self._req("POST", "/api/research/lists", body={"kind": "topics", "content": "new topic\n"})
        self.assertEqual(st, 200)
        self.assertEqual((self.root / "research/topics.txt").read_text(encoding="utf-8"), "new topic\n")

        # Playbooks list, allowlist guard, and save
        st, data, _ = self._req("GET", "/api/playbooks")
        self.assertEqual(st, 200, data)
        pbs = json.loads(data)["playbooks"]
        self.assertEqual({p["key"] for p in pbs}, {"checklist", "keywords", "monetization", "retention"})
        st, _, _ = self._req("POST", "/api/playbooks/unknown", body={"content": "x"})
        self.assertEqual(st, 404)
        st, _, _ = self._req("POST", "/api/playbooks/checklist", body={"content": "# Updated Checklist\n"})
        self.assertEqual(st, 200)
        self.assertEqual((self.root / "docs/PRODUCTION_CHECKLIST.md").read_text(encoding="utf-8"), "# Updated Checklist\n")

    def test_v11_job_commands(self):
        from studio.jobs import JobError

        with mock.patch("studio.jobs.importlib.util.find_spec", return_value=None):
            with self.assertRaises(JobError):
                self.app.jobs.build_command({"action": "research_topics"})
            with self.assertRaises(JobError):
                self.app.jobs.build_command({"action": "research_channels"})

        with mock.patch("studio.jobs.importlib.util.find_spec", return_value=object()):
            cmd_t, scope_t, _, _ = self.app.jobs.build_command({"action": "research_topics"})
            self.assertEqual(scope_t, "research")
            self.assertTrue(cmd_t[1].endswith("research/topics.py"))
            self.assertTrue(cmd_t[2].endswith("research/topics.txt"))
            self.assertTrue(cmd_t[3].endswith("research/out/topics.csv"))

            cmd_c, scope_c, _, _ = self.app.jobs.build_command({"action": "research_channels"})
            self.assertEqual(scope_c, "research")
            self.assertTrue(cmd_c[1].endswith("research/audit.py"))
            self.assertTrue(cmd_c[2].endswith("research/channels.txt"))
            self.assertTrue(cmd_c[3].endswith("research/out/channels.json"))

        cmd_p, ep_p, label_p, _ = self.app.jobs.build_command({
            "action": "auto",
            "mode": "ready-made",
            "episode": "001-demo",
            "until": "shots",
        })
        self.assertEqual(ep_p, "001-demo")
        self.assertEqual(label_p, "plan storyboard & assets")
        self.assertEqual(cmd_p[1:], [str(self.root / "tools/auto.py"), "--until", "shots", "--mode", "ready", "--id=001-demo"])

    def test_v12_low_ram_smart_gemini_and_cloud_render(self):
        from studio.cloud import copy_safe_episode_files
        from studio.jobs import JobError
        from studio.ultron_bridge import UltronBridge

        # UltronBridge defaults to Gemini when GEMINI_API_KEY is set and ULTRON_PROVIDER is unset
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key", "ULTRON_PROVIDER": ""}, clear=False):
            b_gem = UltronBridge(self.root)
            self.assertEqual(b_gem._config.provider, "gemini")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key", "ULTRON_PROVIDER": "ollama"}, clear=False):
            b_oll = UltronBridge(self.root)
            self.assertEqual(b_oll._config.provider, "ollama")

        # Low-RAM env flags
        _, _, _, env_low = self.app.jobs.build_command({"action": "lines", "episode": "001-demo", "low_ram": True})
        self.assertEqual(env_low["RENDER_WORKERS"], "1")
        self.assertEqual(env_low["VOICE_LOW_RAM"], "1")
        self.assertEqual(env_low["OMP_NUM_THREADS"], "2")
        _, _, _, env_std = self.app.jobs.build_command({"action": "lines", "episode": "001-demo", "low_ram": False})
        self.assertNotIn("VOICE_LOW_RAM", env_std)

        # cloud_render and cloud_download command builders & guards
        cmd_cr, scope_cr, label_cr, _ = self.app.jobs.build_command({
            "action": "cloud_render",
            "mode": "ready-made",
            "episode": "001-demo",
            "voice": "fast",
            "takes": "2",
        })
        self.assertEqual(scope_cr, "001-demo")
        self.assertEqual(label_cr, "render in cloud (GitHub Actions)")
        self.assertEqual(cmd_cr[1:5], ["-m", "studio.cloud", "render", "--mode"])
        self.assertEqual(cmd_cr[5], "ready-made")
        ep_idx = cmd_cr.index("--episode")
        self.assertEqual(cmd_cr[ep_idx + 1], "001-demo")
        self.assertEqual(cmd_cr[cmd_cr.index("--voice") + 1], "fast")
        self.assertEqual(cmd_cr[cmd_cr.index("--takes") + 1], "2")
        self.assertEqual(cmd_cr[cmd_cr.index("--root") + 1], str(self.root))
        self.assertEqual(cmd_cr[cmd_cr.index("--tools-root") + 1], str(self.root))

        cmd_cd, scope_cd, _, _ = self.app.jobs.build_command({"action": "cloud_download", "episode": "009-cloud-new"})
        self.assertEqual(scope_cd, "009-cloud-new")
        self.assertEqual(cmd_cd[1:5], ["-m", "studio.cloud", "download", "--episode"])
        self.assertEqual(cmd_cd[5], "009-cloud-new")
        self.assertEqual(cmd_cd[cmd_cd.index("--root") + 1], str(self.root))
        self.assertEqual(cmd_cd[cmd_cd.index("--tools-root") + 1], str(self.root))

        with self.assertRaises(JobError):
            self.app.jobs.build_command({"action": "cloud_download", "episode": "../bad"})
        with self.assertRaises(JobError):
            self.app.jobs.build_command({"action": "cloud_render", "mode": "ready-made", "episode": ""})

        # Safe episode file sync excludes performance.json, run.json, backups, voice, and mp4/wav binaries
        src_ep = self.root / "episodes/001-demo"
        (src_ep / "seo.json").write_text('{"title": "Ok"}\n', encoding="utf-8")
        (src_ep / "performance.json").write_text('{"revenue_usd": 999}\n', encoding="utf-8")
        (src_ep / "run.json").write_text("{}\n", encoding="utf-8")
        (src_ep / "sample.mp4").write_bytes(b"mp4")
        (src_ep / "voice").mkdir(exist_ok=True)
        (src_ep / "voice/00.wav").write_bytes(b"wav")
        (src_ep / "upload").mkdir(exist_ok=True)
        (src_ep / "upload/film.mp4").write_bytes(b"film")
        (src_ep / ".ultron-backups").mkdir(exist_ok=True)
        (src_ep / ".ultron-backups/old.md").write_text("backup", encoding="utf-8")
        (src_ep / "answers/1-topic.txt").write_text("ans", encoding="utf-8")

        dst_ep = self.root / "cloud_out/001-demo"
        copied = copy_safe_episode_files(src_ep, dst_ep)
        self.assertIn("script.md", copied)
        self.assertIn("seo.json", copied)
        self.assertIn("answers/1-topic.txt", copied)
        for forbidden in ("performance.json", "run.json", "sample.mp4", "voice/00.wav", "upload/film.mp4", ".ultron-backups/old.md"):
            self.assertNotIn(forbidden, copied)
            self.assertFalse((dst_ep / forbidden).exists(), forbidden)

        # GET /api/cloud/status when gh is missing and when mocked
        with mock.patch("studio.cloud.shutil.which", return_value=None):
            st, data, _ = self._req("GET", "/api/cloud/status?force=1")
        self.assertEqual(st, 200)
        info = json.loads(data)
        self.assertFalse(info["gh_installed"])
        self.assertFalse(info["gh_authenticated"])

        fake_status = {
            "gh_installed": True,
            "gh_authenticated": True,
            "repo": "ofekdepaauw-ui/longform-documentary-engine",
            "is_private": False,
            "url": "https://github.com/ofekdepaauw-ui/longform-documentary-engine",
            "runs": [],
            "releases": [{"tagName": "001-demo", "name": "001-demo"}],
            "error": "",
            "setup_hint": "",
        }
        with mock.patch.object(self.app.cloud, "status", return_value=fake_status):
            st, data, _ = self._req("GET", "/api/cloud/status")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(data)["releases"][0]["tagName"], "001-demo")

    def test_settings_and_workspace_bootstrap(self) -> None:
        from studio import settings as st_mod

        fake_gem = "AIza" + "A" * 35
        fake_gh = "github_pat_" + "B" * 24
        with tempfile.TemporaryDirectory() as cfg_dir, mock.patch.dict(
            os.environ,
            {"STUDIO_CONFIG_DIR": cfg_dir, "GEMINI_API_KEY": "", "STUDIO_GITHUB_TOKEN": "", "ULTRON_PROVIDER": ""},
            clear=False,
        ):
            # Invalid repo rejected with HTTP 400
            st, _, _ = self._req("POST", "/api/settings", {"github_repo": "not-valid-repo"})
            self.assertEqual(st, 400)

            # Save keys via API; verify raw secrets never come back and Ultron switches to Gemini
            st, data, _ = self._req(
                "POST",
                "/api/settings",
                {"gemini_api_key": f"  {fake_gem}\n", "github_token": fake_gh, "github_repo": "octo/demo"},
            )
            self.assertEqual(st, 200)
            raw_text = data.decode("utf-8")
            self.assertNotIn(fake_gem, raw_text)
            self.assertNotIn(fake_gh, raw_text)
            payload = json.loads(raw_text)
            self.assertTrue(payload["settings"]["gemini_key_configured"])
            self.assertTrue(payload["settings"]["github_token_configured"])
            self.assertEqual(payload["settings"]["github_repo"], "octo/demo")
            self.assertEqual(self.app.ultron.state()["provider"], "gemini")

            # GET /api/settings never leaks raw secrets
            st, get_data, _ = self._req("GET", "/api/settings")
            self.assertEqual(st, 200)
            self.assertNotIn(fake_gem, get_data.decode("utf-8"))
            self.assertNotIn(fake_gh, get_data.decode("utf-8"))

            # Clear keys and confirm reload_env falls back to Ollama
            st, clr_data, _ = self._req(
                "POST",
                "/api/settings",
                {"clear_gemini": True, "clear_github": True},
            )
            self.assertEqual(st, 200)
            clr_settings = json.loads(clr_data)["settings"]
            self.assertFalse(clr_settings["gemini_key_configured"])
            self.assertFalse(clr_settings["github_token_configured"])
            self.assertEqual(self.app.ultron.state()["provider"], "ollama")

            # bootstrap_workspace copies starter docs & research without overwriting existing files
            ws_dir = Path(cfg_dir) / "workspace"
            (ws_dir / "docs").mkdir(parents=True)
            (ws_dir / "docs" / "KEYWORDS.md").write_text("user custom keywords", encoding="utf-8")
            st_mod.bootstrap_workspace(REAL, ws_dir)
            self.assertEqual((ws_dir / "docs" / "KEYWORDS.md").read_text(encoding="utf-8"), "user custom keywords")
            self.assertTrue((ws_dir / "research" / "channels.csv").is_file())
            self.assertTrue((ws_dir / "episodes").is_dir())

    def test_cloud_https_and_secret_scan(self) -> None:
        import urllib.error
        import urllib.request
        from studio.cloud import GitHubApiClient, _SafeAssetRedirect, scan_episode_secrets

        # 1. Secret scan catches fake Gemini key and accepts clean episode
        bad_ep = self.root / "episodes/002-leak"
        bad_ep.mkdir(parents=True)
        (bad_ep / "script.md").write_text("# Leak\n\n## 1. Test\n" + ("AIza" + "9" * 35) + "\n", encoding="utf-8")
        hits = scan_episode_secrets(bad_ep, REAL)
        self.assertTrue(hits)
        self.assertTrue(any("looks like a key or token" in h for h in hits))

        clean_ep = self.root / "episodes/003-clean"
        clean_ep.mkdir(parents=True)
        (clean_ep / "script.md").write_text("# Clean\n\n## 1. Test\nA quiet harbor morning.\n", encoding="utf-8")
        self.assertEqual(scan_episode_secrets(clean_ep, REAL), [])

        # 2. _SafeAssetRedirect strips sensitive headers on allowed HTTPS hosts and rejects untrusted hosts
        redir = _SafeAssetRedirect()
        orig = urllib.request.Request(
            "https://api.github.com/repos/a/b/releases/assets/1",
            headers={"Authorization": "Bearer secret", "Cookie": "sid=1", "Proxy-Authorization": "Basic x", "Accept": "application/octet-stream"},
        )
        ok_req = redir.redirect_request(orig, None, 302, "Found", {}, "https://objects.githubusercontent.com/file.mp4")
        lower_keys = {k.lower() for k, _ in ok_req.header_items()}
        self.assertNotIn("authorization", lower_keys)
        self.assertNotIn("cookie", lower_keys)
        self.assertNotIn("proxy-authorization", lower_keys)
        with self.assertRaises(urllib.error.HTTPError):
            redir.redirect_request(orig, None, 302, "Found", {}, "https://evil.example.com/file.mp4")
        with self.assertRaises(urllib.error.HTTPError):
            redir.redirect_request(orig, None, 302, "Found", {}, "http://objects.githubusercontent.com/file.mp4")

        # 3. GitHubApiClient sync + dispatch (mocked _api)
        calls: list[tuple[str, str, object]] = []

        def fake_api(method: str, path: str, payload=None, timeout=20):
            calls.append((method, path, payload))
            if method == "GET" and path.endswith("/ref/heads/films"):
                return 200, {"object": {"sha": "abc111"}}
            if method == "GET" and path.endswith("/commits/abc111"):
                return 200, {"tree": {"sha": "tree000"}}
            if method == "POST" and path.endswith("/git/trees"):
                return 201, {"sha": "tree999"}
            if method == "POST" and path.endswith("/git/commits"):
                return 201, {"sha": "commit999"}
            if method == "PATCH" and path.endswith("/refs/heads/films"):
                return 200, {"object": {"sha": "commit999"}}
            if method == "POST" and path.endswith("/dispatches"):
                return 204, None
            if method == "GET" and path.endswith("/repos/octo/demo"):
                return 200, {"full_name": "octo/demo", "private": False, "html_url": "https://github.com/octo/demo"}
            if method == "GET" and "runs?per_page=" in path:
                return 200, {"workflow_runs": []}
            if method == "GET" and "/releases?per_page=" in path:
                return 200, [{"tag_name": "003-clean", "name": "003-clean", "published_at": "2026-12-31T00:00:00Z"}]
            raise AssertionError(f"Unexpected API call: {method} {path}")

        client = GitHubApiClient("ghp_" + "x" * 20, "octo/demo")
        with mock.patch.object(client, "_api", side_effect=fake_api), mock.patch.object(
            client, "_api_optional", side_effect=lambda m, p, timeout=20: (404, None) if "contents/" in p else fake_api(m, p, timeout=timeout)
        ):
            client.sync_episode_to_films(self.root, "003-clean", REAL)
            client.dispatch_workflow(mode="ready-made", ep_id="003-clean", topic="", minutes=10, rounds=3, links="", accept=False, voice="fast", takes="4")
        self.assertTrue(any(m == "PATCH" and p.endswith("/git/refs/heads/films") for m, p, _ in calls))
        dispatch_calls = [pl for m, p, pl in calls if m == "POST" and p.endswith("/dispatches")]
        self.assertTrue(dispatch_calls)
        self.assertEqual(dispatch_calls[0]["inputs"]["voice"], "fast")
        self.assertEqual(dispatch_calls[0]["inputs"]["takes"], "4")

        # 4. CloudService.status() uses token API even when gh CLI is absent
        with tempfile.TemporaryDirectory() as cfg_dir, mock.patch.dict(
            os.environ,
            {"STUDIO_CONFIG_DIR": cfg_dir, "STUDIO_GITHUB_TOKEN": "ghp_" + "y" * 20, "STUDIO_GITHUB_REPO": "octo/demo"},
            clear=False,
        ), mock.patch("studio.cloud.shutil.which", return_value=None), mock.patch(
            "studio.cloud.GitHubApiClient._api", side_effect=fake_api
        ):
            status = self.app.cloud.status(force=True)
        self.assertTrue(status["gh_authenticated"])
        self.assertEqual(status["repo"], "octo/demo")
        self.assertEqual(status["releases"][0]["tagName"], "003-clean")

    def test_desktop_icon_and_worker_smoke(self) -> None:
        import contextlib
        import io
        from desktop import app as desktop_app
        from desktop import make_icon

        with tempfile.TemporaryDirectory() as tmp:
            ico = make_icon.write_icon(Path(tmp) / "icon.ico")
            self.assertTrue(ico.is_file())
            self.assertTrue(ico.read_bytes().startswith(b"\x00\x00\x01\x00"))
            self.assertGreater(ico.stat().st_size, 500)

        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"STUDIO_WORKSPACE": str(self.root), "STUDIO_BUNDLE": str(REAL)}, clear=False), contextlib.redirect_stdout(buf):
            rc = desktop_app.run_worker(["check"])
        self.assertEqual(rc, 0)
        self.assertIn("DESKTOP_SMOKE_OK", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
