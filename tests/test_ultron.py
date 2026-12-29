import tempfile
import unittest
from pathlib import Path

from ultron.agent import Agent, AgentConfig, AgentError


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

    def test_secret_paths_blocked(self):
        with self.assertRaises(AgentError):
            self.agent.read_file(".env")
        with self.assertRaises(AgentError):
            self.agent.write_file("config/secrets.json", "{}")

    def test_production_data_write_blocked(self):
        with self.assertRaises(AgentError):
            self.agent.write_file("episodes/001/script.md", "draft")
        with self.assertRaises(AgentError):
            self.agent.write_file("library/pieces.js", "// changed")

    def test_write_requires_approval(self):
        result = self.agent.write_file("docs/new.md", "approved\n")
        self.assertTrue(result["approved"])
        self.assertEqual((self.root / "docs/new.md").read_text(), "approved\n")
        self.assertEqual(len(self.approvals), 1)

    def test_declined_write_does_not_change_file(self):
        (self.root / "docs/hello.md").write_text("original", encoding="utf-8")
        self.agent.approve = lambda _: False
        result = self.agent.write_file("docs/hello.md", "replacement")
        self.assertFalse(result["approved"])
        self.assertEqual((self.root / "docs/hello.md").read_text(), "original")

    def test_no_arbitrary_shell_tool(self):
        names = {item["function"]["name"] for item in self.agent.tool_specs()}
        self.assertNotIn("shell", names)
        self.assertNotIn("exec", names)


if __name__ == "__main__":
    unittest.main()
