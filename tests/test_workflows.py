"""The GitHub workflows: least rights, pinned actions, and nothing typed in the form is ever run as a command."""
import os, re, subprocess, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FLOWS = {f.name: f.read_text() for f in (ROOT / ".github/workflows").glob("*.yml")}

def steps(text):
    """(name, script) of every run block."""
    out = []
    for m in re.finditer(r"^( +)(?:- )?run: (\|\n)?", text, re.M):
        if not m[2]: out.append(text[m.end():].split("\n", 1)[0]); continue
        body = []
        for l in text[m.end():].split("\n"):
            if l.strip() and len(l) - len(l.lstrip()) <= len(m[1]): break
            body.append(l)
        out.append("\n".join(l[len(m[1]) + 2:] for l in body))
    return out


class Rules(unittest.TestCase):
    def test_actions_are_pinned(self):
        for name, t in FLOWS.items():
            uses = re.findall(r"uses: (.*)", t); self.assertTrue(uses, name)
            for u in uses: self.assertRegex(u, r"^actions/[\w/-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+", name)
    def test_rights(self):
        for name, t in FLOWS.items():
            self.assertRegex(t, r"(?m)^permissions: \{ contents: read \}$", name); self.assertNotRegex(t, r"write-all|pull_request_target|workflow_run|self-hosted", name)
            self.assertEqual(t.count("actions/checkout@"), t.count("persist-credentials: false"), name)
        self.assertEqual(len(re.findall(r"contents: write", FLOWS["make-video.yml"])), 2); self.assertNotIn("contents: write", FLOWS["checks.yml"]); self.assertNotIn("secrets.", FLOWS["checks.yml"])
        self.assertEqual(FLOWS["make-video.yml"].count("secrets."), 1)
        voice = FLOWS["make-video.yml"].split("\n  voice:")[1].split("\n  film:")[0]; self.assertNotIn("write }", voice); self.assertNotIn("github.token", voice)
    def test_no_expressions_in_scripts(self):
        for name, t in FLOWS.items():
            for s in steps(t): self.assertNotIn("${{", s, name)


class Form(unittest.TestCase):
    """Runs the real script of the write job with a stand-in for auto.py that only notes what it was given."""
    def run_step(self, **form):
        script = next(s for s in steps(FLOWS["make-video.yml"]) if "tools/auto.py" in s)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / "bin").mkdir(); (d / "episodes/003-mine").mkdir(parents=True); (d / "episodes/003-mine/script.md").write_text("x"); fake = d / "bin/python3"; fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$OUT"\n'); fake.chmod(0o755)
            env = {"PATH": f"{d / 'bin'}:{os.environ['PATH']}", "OUT": str(d / "args"), "GITHUB_OUTPUT": str(d / "o"), "GITHUB_STEP_SUMMARY": str(d / "s"), "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_SERVER_URL": "https://github.com", "GITHUB_REPOSITORY": "a/b", "GITHUB_REF_NAME": "main",
                   **{k: "" for k in ("TOPIC", "MINUTES", "FILM", "LINKS", "ROUNDS", "ACCEPT", "MODE")}, **form}
            for n in "os": (d / n).touch()
            code = subprocess.run(["bash", "-e", "-c", script], cwd=d, env=env, capture_output=True, text=True).returncode
            return code, (d / "args").read_text().splitlines() if (d / "args").exists() else None, sorted(p.name for p in d.iterdir()), (d / "s").read_text()
    def test_normal(self):
        code, args, _, _ = self.run_step(MODE="automated", TOPIC="the tower", MINUTES="9"); self.assertEqual((code, args), (0, ["tools/auto.py", "--until", "shots", "--rounds=5", "--minutes=9", "--links=", "--", "the tower"]))
        self.assertIn("--id=003-mine", self.run_step(MODE="automated", FILM="003-mine")[1])
    def test_ready(self):
        _, args, _, _ = self.run_step(MODE="ready-made", FILM="003-mine", TOPIC="ignored", ACCEPT="true"); self.assertEqual(args, ["tools/auto.py", "--until", "shots", "--rounds=5", "--mode", "ready", "--id=003-mine", "--", ""])
        for film in ("", "not-there"): code, args, _, page = self.run_step(MODE="ready-made", FILM=film); self.assertEqual((code, args), (1, None)); self.assertIn("new/main?filename=episodes/", page)
    def test_hostile(self):
        for evil in ("$(touch HACKED)", "`touch HACKED`", "x; touch HACKED", '"; touch HACKED; "', "a\ntouch HACKED", "--id=../../etc", "-h"):
            for field in ("TOPIC", "LINKS", "FILM", "MINUTES", "ROUNDS", "MODE"):
                _, args, left, _ = self.run_step(**{field: evil}); self.assertNotIn("HACKED", left, (field, evil))
                if field == "TOPIC" and "\n" not in evil: self.assertEqual(args[args.index("--") + 1], evil)

if __name__ == "__main__": unittest.main()
