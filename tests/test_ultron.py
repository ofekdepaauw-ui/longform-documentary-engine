import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ultron.agent import Agent, AgentConfig, AgentError, _NoRedirect


class UltronTools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir()
        (self.root / "docs" / "hello.md").write_text("hello ultron\nsecond line\n", encoding="utf-8")
        self.approvals = []
        self.agent = Agent(self.root, AgentConfig(), approve=lambda summary: self.approvals.append(summary) or True, output=lambda _: None)

    def tearDown(self):
        self.tmp.cleanup()

    def test_read_and_search(self):
        self.assertIn("hello ultron", self.agent.read_file("docs/hello.md")["content"])
        found = self.agent.search_text("ultron")
        self.assertEqual(found["matches"][0]["path"], "docs/hello.md")

    def test_path_traversal_blocked(self):
        with self.assertRaises(AgentError):
            self.agent.read_file("../outside.txt")

    def test_symlink_write_and_episode_target_blocked(self):
        (self.root / "episodes").mkdir()
        (self.root / "episodes" / "001.md").write_text("locked", encoding="utf-8")
        link = self.root / "alias.md"
        link.symlink_to(self.root / "episodes" / "001.md")
        with self.assertRaises(AgentError):
            self.agent.write_file("alias.md", "bad")
        link2 = self.root / "doclink.md"
        link2.symlink_to(self.root / "docs" / "hello.md")
        with self.assertRaises(AgentError):
            self.agent.write_file("doclink.md", "bad")
        with self.assertRaises(AgentError):
            self.agent.edit_file("doclink.md", "hello", "hi")

    def test_secret_paths_blocked_and_env_example_allowed(self):
        (self.root / ".env.example").write_text("GEMINI_API_KEY=\n", encoding="utf-8")
        self.assertIn("GEMINI_API_KEY", self.agent.read_file(".env.example")["content"])
        for bad in (".env", ".env.production", ".netrc", "cookies.txt", "config/secrets.json", "id_rsa_work"):
            with self.assertRaises(AgentError, msg=bad):
                self.agent.read_file(bad)
        with self.assertRaises(AgentError):
            self.agent.write_file("config/secrets.json", "{}")
        with self.assertRaises(AgentError):
            self.agent.edit_file("config/secrets.json", "a", "b")

    def test_production_data_write_blocked(self):
        with self.assertRaises(AgentError):
            self.agent.write_file("episodes/001/script.md", "draft")
        with self.assertRaises(AgentError):
            self.agent.write_file("library/pieces.js", "// changed")
        with self.assertRaises(AgentError):
            self.agent.edit_file("episodes/001/script.md", "a", "b")
        with self.assertRaises(AgentError):
            self.agent.edit_file("library/pieces.js", "a", "b")

    def test_write_requires_approval_with_diff(self):
        result = self.agent.write_file("docs/new.md", "café\n")
        self.assertTrue(result["approved"])
        self.assertEqual(result["bytes_written"], len("café\n".encode("utf-8")))
        self.assertIn(f"{result['bytes_written']} bytes", self.approvals[0])
        self.assertIn("+café", self.approvals[0])
        self.assertEqual((self.root / "docs/new.md").read_text(encoding="utf-8"), "café\n")
        self.agent.write_file("docs/new.md", "tea\n")
        self.assertIn("-café", self.approvals[1])
        self.assertIn("+tea", self.approvals[1])

    def test_declined_write_does_not_change_file(self):
        (self.root / "docs/hello.md").write_text("original", encoding="utf-8")
        self.agent.approve = lambda _: False
        result = self.agent.write_file("docs/hello.md", "replacement")
        self.assertFalse(result["approved"])
        self.assertEqual((self.root / "docs/hello.md").read_text(encoding="utf-8"), "original")

    def test_edit_file_diff_and_guards(self):
        (self.root / "docs/note.md").write_text("alpha\nbeta\nalpha\n", encoding="utf-8")
        with self.assertRaises(AgentError):
            self.agent.edit_file("docs/note.md", "missing", "x")
        with self.assertRaises(AgentError):
            self.agent.edit_file("docs/note.md", "alpha", "gamma")
        res = self.agent.edit_file("docs/note.md", "beta", "BETA")
        self.assertTrue(res["approved"])
        self.assertEqual(res["replacements"], 1)
        self.assertIn("-beta", self.approvals[-1])
        self.assertIn("+BETA", self.approvals[-1])
        self.assertEqual((self.root / "docs/note.md").read_text(encoding="utf-8"), "alpha\nBETA\nalpha\n")

        self.agent.approve = lambda _: False
        declined = self.agent.edit_file("docs/note.md", "alpha", "omega", replace_all=True)
        self.assertFalse(declined["approved"])
        self.assertEqual((self.root / "docs/note.md").read_text(encoding="utf-8"), "alpha\nBETA\nalpha\n")

        self.agent.approve = lambda s: self.approvals.append(s) or True
        all_res = self.agent.edit_file("docs/note.md", "alpha", "omega", replace_all=True)
        self.assertEqual(all_res["replacements"], 2)
        self.assertEqual((self.root / "docs/note.md").read_text(encoding="utf-8"), "omega\nBETA\nomega\n")

    def test_no_arbitrary_shell_tool(self):
        names = {item["function"]["name"] for item in self.agent.tool_specs()}
        self.assertNotIn("shell", names)
        self.assertNotIn("exec", names)
        self.assertTrue({"edit_file", "episode_status", "check_episode"}.issubset(names))

    def test_base_url_and_redirect_and_env_validation(self):
        with mock.patch.dict(os.environ, {"ULTRON_TIMEOUT": "bad"}):
            with self.assertRaises(AgentError):
                AgentConfig.from_env()
        agent = Agent(self.root, AgentConfig(base_url="file:///etc/passwd"))
        with self.assertRaises(AgentError):
            agent._request([])
        self.assertIsNone(_NoRedirect().redirect_request(None, None, 302, "", {}, "http://evil.example/"))

    def test_run_accepts_dict_arguments(self):
        replies = iter([
            {"tool_calls": [{"id": "1", "function": {"name": "read_file", "arguments": {"path": "docs/hello.md"}}}]},
            {"content": "done"},
        ])
        with mock.patch.object(self.agent, "_request", side_effect=lambda _: next(replies)):
            self.assertEqual(self.agent.run("read hello"), "done")

    def test_multi_turn_history_rollback_and_reset(self):
        seen_counts = []

        def fake_req(messages):
            seen_counts.append(len(messages))
            if any(m.get("content") == "boom" for m in messages):
                raise AgentError("network down")
            return {"content": f"reply-{len(seen_counts)}"}

        with mock.patch.object(self.agent, "_request", side_effect=fake_req):
            self.assertEqual(self.agent.run("first"), "reply-1")
            self.assertEqual(self.agent.run("second"), "reply-2")
            self.assertEqual(seen_counts, [2, 4])
            saved = list(self.agent.history)
            with self.assertRaises(AgentError):
                self.agent.run("boom")
            self.assertEqual(self.agent.history, saved)
            self.agent.reset_history()
            self.assertEqual(self.agent.history, [])

    def test_episode_status_and_check_episode(self):
        ep = self.root / "episodes/001-demo"
        (ep / "voice").mkdir(parents=True)
        (ep / "ask").mkdir()
        (ep / "answers").mkdir()
        (ep / "episode.json").write_text(json.dumps({"mode": "ready-made"}), encoding="utf-8")
        (ep / "script.md").write_text("# Demo Film\n\n## 1. Intro\n\nHello world.\n", encoding="utf-8")
        (ep / "claims.json").write_text("[]", encoding="utf-8")
        (ep / "script.json").write_text(json.dumps([{"text": "Hello world."}]), encoding="utf-8")
        (ep / "voice/00.wav").write_bytes(b"wav")
        (ep / "ask/1-topic.md").write_text("question", encoding="utf-8")
        (self.root / "episodes/link-ep").symlink_to(ep)

        all_status = self.agent.episode_status()
        self.assertEqual([e["id"] for e in all_status["episodes"]], ["001-demo"])
        detail = self.agent.episode_status("001-demo")
        self.assertEqual(detail["title"], "Demo Film")
        self.assertEqual(detail["mode"], "ready-made")
        self.assertEqual(detail["recorded_lines"], 1)
        self.assertEqual(detail["waiting_questions"], ["1-topic.md"])
        self.assertEqual(detail["chapters"], ["Intro"])
        with self.assertRaises(AgentError):
            self.agent.episode_status("../docs")
        with self.assertRaises(AgentError):
            self.agent.episode_status("link-ep")

        tools_dir = self.root / "tools"
        tools_dir.mkdir()
        for name in ("claims.py", "story.py", "check_scenes.py"):
            (tools_dir / name).write_text("print('ok')\n", encoding="utf-8")
        checked = self.agent.check_episode("001-demo")
        self.assertEqual(set(checked["checks"].keys()), {"claims", "story"})
        self.assertTrue(checked["checks"]["claims"]["ok"])
        self.assertTrue(checked["checks"]["story"]["ok"])
        with self.assertRaises(AgentError):
            self.agent.check_episode("../docs")

    def test_search_skips_binary_and_oversized_files(self):
        (self.root / "docs" / "bin.dat").write_bytes(b"ultron\x00binary")
        (self.root / "docs" / "huge.txt").write_text("ultron " * 80_000, encoding="utf-8")
        found = self.agent.search_text("ultron")
        self.assertEqual([m["path"] for m in found["matches"]], ["docs/hello.md"])

    def test_provider_switching(self):
        from ultron.agent import GEMINI_OPENAI_BASE
        cfg_local = AgentConfig.for_provider("ollama", model="llama3.2:latest")
        self.assertEqual(cfg_local.provider, "ollama")
        self.assertEqual(cfg_local.model, "llama3.2:latest")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            with self.assertRaises(AgentError):
                AgentConfig.for_provider("gemini")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "g-key-example"}, clear=False):
            cfg_gem = AgentConfig.for_provider("gemini")
            self.assertEqual(cfg_gem.provider, "gemini")
            self.assertEqual(cfg_gem.base_url, GEMINI_OPENAI_BASE)
            self.assertEqual(cfg_gem.api_key, "g-key-example")
        with self.assertRaises(AgentError):
            AgentConfig.for_provider("unknown")

    def test_episode_insights_edit_and_backups(self):
        ep = self.root / "episodes/002-story"
        (ep / "voice").mkdir(parents=True)
        (ep / "script.md").write_text("# Story\n\n## 1. Hook\n\n*(curious)* You see a red light. It matters.\n", encoding="utf-8")
        (ep / "grades.md").write_text("Used: 84/100, passed.\n", encoding="utf-8")
        (ep / "voice/report.txt").write_text(
            "00 curious   natural 4.50  ending -40 dB  Good line.\n"
            "01 tense     natural 3.45  ending -38 dB  Flat line.\n",
            encoding="utf-8",
        )
        (ep / "shots.json").write_text(json.dumps([{"kind": "phone"}, {"kind": "phone"}, {"kind": "number"}]), encoding="utf-8")
        (ep / "scenes.js").write_text("shot(T(0), {}, () => pop(t, 0));\n", encoding="utf-8")
        (ep / "claims.json").write_text("[]", encoding="utf-8")
        (self.root / "tools").mkdir(exist_ok=True)
        (self.root / "tools/story.py").write_text("def spoken(md): return md\ndef measure(t): return {'words': len(t.split())}\n", encoding="utf-8")

        ins = self.agent.episode_insights("002-story")
        self.assertEqual(ins["shot_kinds"], {"phone": 2, "number": 1})
        self.assertEqual(ins["scene_pops"], 1)
        self.assertEqual(len(ins["voice_low_scores"]), 1)
        self.assertIn("3.45", ins["voice_low_scores"][0])

        # Disallowed filenames and traversal blocked
        for bad in ("claims.json", "episode.json", "../x.md", "voice/report.txt"):
            with self.assertRaises(AgentError, msg=bad):
                self.agent.edit_episode_file("002-story", bad, "a", "b")

        # Invalid JSON rejected before approval
        self.approvals.clear()
        with self.assertRaises(AgentError):
            self.agent.edit_episode_file("002-story", "say.json", "", "{bad json")
        self.assertEqual(self.approvals, [])

        # Creating say.json succeeds with approval
        created = self.agent.edit_episode_file("002-story", "say.json", "", '{"EY": "E Y"}\n')
        self.assertTrue(created["approved"])
        self.assertEqual(json.loads((ep / "say.json").read_text(encoding="utf-8")), {"EY": "E Y"})

        # Declined edit leaves file untouched
        self.agent.approve = lambda _: False
        declined = self.agent.edit_episode_file("002-story", "script.md", "red light", "blue light")
        self.assertFalse(declined["approved"])
        self.assertIn("red light", (ep / "script.md").read_text(encoding="utf-8"))

        # Approved edit creates backup inside .ultron-backups/
        self.agent.approve = lambda s: self.approvals.append(s) or True
        edited = self.agent.edit_episode_file("002-story", "script.md", "red light", "blue light")
        self.assertTrue(edited["approved"])
        self.assertIn("-*(curious)* You see a red light. It matters.", self.approvals[-1])
        self.assertTrue((self.root / edited["backup"]).is_file())
        self.assertIn("blue light", (ep / "script.md").read_text(encoding="utf-8"))

    def test_run_episode_step_guards_and_execution(self):
        ep = self.root / "episodes/003-step"
        ep.mkdir(parents=True)
        (self.root / "tools").mkdir(exist_ok=True)
        (self.root / "tools/lines.py").write_text("print('lines ok')\n", encoding="utf-8")
        with self.assertRaises(AgentError):
            self.agent.run_episode_step("003-step", "shell")
        with self.assertRaises(AgentError):
            self.agent.run_episode_step("003-step", "stills", "1;rm -rf /")
        res = self.agent.run_episode_step("003-step", "lines")
        self.assertTrue(res["approved"])
        self.assertEqual(res["returncode"], 0)
        self.assertIn("lines ok", res["output"])
        self.agent.approve = lambda _: False
        declined = self.agent.run_episode_step("003-step", "lines")
        self.assertFalse(declined["approved"])

    def test_persistent_sessions(self):
        a1 = Agent(self.root, AgentConfig(), session_id="ep-001-demo", output=lambda _: None)
        with mock.patch.object(a1, "_request", return_value={"content": "hello back"}):
            self.assertEqual(a1.run("hi"), "hello back")
        self.assertTrue((self.root / ".ultron_sessions/ep-001-demo.json").is_file())
        a2 = Agent(self.root, AgentConfig(), session_id="ep-001-demo", output=lambda _: None)
        self.assertEqual(a2.load_session("ep-001-demo"), 1)
        self.assertEqual(a2.history[-1]["content"], "hello back")
        a2.clear_session()
        self.assertFalse((self.root / ".ultron_sessions/ep-001-demo.json").exists())

    def test_v04_defaults_seo_feedback_insights_and_plan_step(self):
        from ultron.agent import DEFAULT_OLLAMA_BASE

        self.assertEqual(DEFAULT_OLLAMA_BASE, "http://127.0.0.1:11434/v1")

        ep = self.root / "episodes/004-growth"
        (ep / "voice").mkdir(parents=True)
        (ep / "script.md").write_text("# Growth Film\n\n## 1. Hook\n\n*(curious)* Numbers tell stories.\n", encoding="utf-8")
        (ep / "claims.json").write_text("[]", encoding="utf-8")
        (ep / "performance.json").write_text(
            json.dumps({"views": 1200, "ctr_pct": 6.4, "avg_view_pct": 48.2, "subs_gained": 42, "revenue_usd": 9.5}),
            encoding="utf-8",
        )
        (self.root / "docs/PRODUCTION_CHECKLIST.md").write_text("# Checklist\n", encoding="utf-8")

        # Invalid seo.json schema rejected before asking approval
        self.approvals.clear()
        with self.assertRaises(AgentError):
            self.agent.edit_episode_file("004-growth", "seo.json", "", json.dumps({"title": 123}))
        with self.assertRaises(AgentError):
            self.agent.edit_episode_file("004-growth", "seo.json", "", json.dumps({"tags": "not-a-list"}))
        self.assertEqual(self.approvals, [])

        # Create seo.json and feedback.md
        seo_doc = {
            "title": "Why Banks Quietly Merged",
            "description": "Hook line.",
            "tags": ["documentary", "finance"],
            "target_keywords": ["bank merger"],
            "pinned_comment": "Which industry next?",
            "thumbnail_idea": "FOUR LOGOS",
        }
        res_seo = self.agent.edit_episode_file("004-growth", "seo.json", "", json.dumps(seo_doc, indent=2) + "\n")
        self.assertTrue(res_seo["approved"])
        res_fb = self.agent.edit_episode_file("004-growth", "feedback.md", "", "## Viewer comments\n- Loved the map.\n")
        self.assertTrue(res_fb["approved"])

        # Edit seo.json creates backup
        res_seo_edit = self.agent.edit_episode_file("004-growth", "seo.json", "Why Banks Quietly Merged", "How Four Banks Won")
        self.assertTrue(res_seo_edit["approved"])
        self.assertTrue((self.root / res_seo_edit["backup"]).is_file())

        status = self.agent.episode_status("004-growth")
        self.assertTrue(status["has_seo"])
        self.assertTrue(status["has_feedback"])
        self.assertEqual(status["performance"]["views"], 1200)
        self.assertEqual(status["performance"]["ctr_pct"], 6.4)

        ins = self.agent.episode_insights("004-growth")
        self.assertEqual(ins["seo"]["title"], "How Four Banks Won")
        self.assertIn("Loved the map.", ins["feedback_md"])
        self.assertEqual(ins["performance"]["subs_gained"], 42)
        self.assertIsInstance(ins["checklist"], list)
        self.assertTrue(len(ins["checklist"]) > 0)
        self.assertTrue(ins["playbooks"]["checklist"])

        # run_episode_step("plan") passes --mode ready when auto.json is absent, omits it when present
        tools_dir = self.root / "tools"
        tools_dir.mkdir(exist_ok=True)
        (tools_dir / "auto.py").write_text("import json, sys; print(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
        plan_ready = self.agent.run_episode_step("004-growth", "plan")
        self.assertTrue(plan_ready["approved"])
        self.assertEqual(plan_ready["returncode"], 0)
        self.assertEqual(json.loads(plan_ready["output"]), ["--id=004-growth", "--until", "shots", "--mode", "ready"])

        (ep / "auto.json").write_text("{}", encoding="utf-8")
        plan_auto = self.agent.run_episode_step("004-growth", "plan")
        self.assertTrue(plan_auto["approved"])
        self.assertEqual(json.loads(plan_auto["output"]), ["--id=004-growth", "--until", "shots"])


if __name__ == "__main__":
    unittest.main()
