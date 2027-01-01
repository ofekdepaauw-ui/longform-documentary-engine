"""The GitHub workflows: least rights, pinned actions, and nothing typed in the form is ever run as a command."""
import json, os, re, subprocess, tempfile, unittest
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
    def test_claude_marketplaces_are_pinned(self):
        cfg = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
        markets = cfg["extraKnownMarketplaces"]
        self.assertTrue(markets)
        for name, entry in markets.items():
            src = entry["source"]
            if src.get("source") == "github":
                self.assertRegex(src.get("ref", ""), r"^[0-9a-f]{40}$", name)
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
        _, args_u, _, _ = self.run_step(MODE="ready-made", FILM="003_mine"); self.assertIn("--id=003-mine", args_u)
        for film in ("", "not-there"): code, args, _, page = self.run_step(MODE="ready-made", FILM=film); self.assertEqual((code, args), (1, None)); self.assertIn("new/films?filename=episodes/", page)
    def test_hostile(self):
        for evil in ("$(touch HACKED)", "`touch HACKED`", "x; touch HACKED", '"; touch HACKED; "', "a\ntouch HACKED", "--id=../../etc", "-h"):
            for field in ("TOPIC", "LINKS", "FILM", "MINUTES", "ROUNDS", "MODE"):
                code, args, left, _ = self.run_step(**{field: evil}); self.assertNotIn("HACKED", left, (field, evil))
                if field == "FILM": self.assertEqual(code, 1, evil)
                if field == "TOPIC" and "\n" not in evil: self.assertEqual(args[args.index("--") + 1], evil)
        self.assertEqual(self.run_step(MODE="ready-made", FILM="../docs")[0], 1)


class Films(unittest.TestCase):
    """tools/films.sh against a repository that refuses every push to main, like ours does."""
    def test_save_and_continue(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); summary = d / "summary.md"; env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
            def sh(cwd, *a, ok=True, extra_env=None):
                r = subprocess.run(a, cwd=cwd, env={**env, **(extra_env or {})}, capture_output=True, text=True)
                if ok: self.assertEqual(r.returncode, 0, r.stderr)
                return r
            films = lambda cwd, *a, **k: sh(cwd, "bash", str(ROOT / "tools/films.sh"), *a, **k)
            def job(name): sh(d, "git", "clone", "-q", "--depth=1", "-b", "main", f"file://{d / 'origin'}", name); return d / name
            sh(d, "git", "init", "-q", "--bare", "-b", "main", "origin"); sh(d, "git", "init", "-q", "-b", "main", "seed"); s = d / "seed"
            (s / "episodes/003-mine").mkdir(parents=True); (s / "episodes/003-mine/script.md").write_text("one"); sh(s, "git", "add", "-A"); sh(s, "git", "commit", "-qm", "1"); sh(s, "git", "push", "-q", str(d / "origin"), "main")
            hook = d / "origin/hooks/update"; hook.write_text('#!/bin/sh\n[ "$1" != refs/heads/main ]\n'); hook.chmod(0o755)
            a = job("a"); r_a = films(a, "get"); self.assertNotIn("diverged", r_a.stderr)
            (a / "episodes/005-new").mkdir(); (a / "episodes/005-new/script.md").write_text("new"); films(a, "save", "005-new"); films(a, "save", "005-new")
            hook.unlink(); (s / "episodes/003-mine/script.md").write_text("two"); sh(s, "git", "commit", "-qam", "2"); sh(s, "git", "push", "-q", str(d / "origin"), "main")
            b = job("b"); r_b = films(b, "get", extra_env={"GITHUB_STEP_SUMMARY": str(summary)})
            self.assertIn("003-mine", r_b.stderr); self.assertIn("diverged", r_b.stderr)
            self.assertIn("003-mine", summary.read_text(encoding="utf-8"))
            self.assertEqual((b / "episodes/005-new/script.md").read_text(), "new"); self.assertEqual((b / "episodes/003-mine/script.md").read_text(), "two")
            self.assertEqual(sh(b, "git", "show", "--name-only", "--format=", "FETCH_HEAD").stdout.split(), ["episodes/005-new/script.md"])   # how a pasted answer tells which film it is for
            summary.write_text("", encoding="utf-8")
            r_save = films(b, "save", "003-mine", extra_env={"GITHUB_STEP_SUMMARY": str(summary)})
            self.assertIn("003-mine", r_save.stderr); self.assertIn("diverged", r_save.stderr)
            self.assertIn("003-mine", summary.read_text(encoding="utf-8"))
            for bad in ("../x", "-rf", "999-missing"):
                self.assertNotEqual(films(b, "save", bad, ok=False).returncode, 0, bad)

if __name__ == "__main__": unittest.main()
