import importlib.util
import io
import pathlib
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("retention", ROOT / ".claude/skills/yt-retention/retention.py")
retention = importlib.util.module_from_spec(spec)
spec.loader.exec_module(retention)


class Retention(unittest.TestCase):
    def test_finds_the_drop_and_what_was_said(self):
        curve = [(0, 100), (30, 75), (60, 73), (90, 71), (100, 55), (130, 53), (160, 51)]
        out = io.StringIO()
        with redirect_stdout(out):
            retention.drops(curve, [(88, 99, "a long detour")], 3)
        self.assertIn("1. 1:30 to 1:40: 71% to 55%", out.getvalue())
        self.assertIn("a long detour", out.getvalue())

    def test_notes_stay_in_the_repository(self):
        self.assertEqual(pathlib.Path(retention.NOTES), ROOT / "docs/RETENTION_NOTES.md")
        keep = retention.NOTES
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            retention.NOTES = f"{d}/n.md"
            try:
                retention.note("Film", "1:30", "detour", "cut it")
                self.assertIn("Film, 1:30:** detour. Fix: cut it.", pathlib.Path(retention.NOTES).read_text())
            finally:
                retention.NOTES = keep


if __name__ == "__main__":
    unittest.main()
