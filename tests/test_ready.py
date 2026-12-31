"""Ready-made mode and automated mode, from the command line to the finished upload folder. The AI model, the web, the voice, the pictures and ffmpeg are stand-ins; nothing is sent and nothing costs money."""
import contextlib, io, json, os, re, shutil, sys, tempfile, time, types, unittest
from pathlib import Path
from unittest import mock
REAL = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(REAL / "tools"))
import auto, brain, episode, lines, ready, webfetch

GOOD = "# My own film\n\n## 1. The start\n\n*(curious)* You find a phone in the street, and it rings. Somebody asks for $5 million by 2027.\n\n## 2. The end\n\n*(calm)* You hang up. It was only a dream, and your phone was at home the whole time.\n"


class Base(unittest.TestCase):
    """A small copy of the project in a temporary folder, with stand-ins for everything slow or outside."""
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve(); self.addCleanup(shutil.rmtree, self.root); self.addCleanup(self.unlock)
        for d in ("docs", "library"): (self.root / d).symlink_to(REAL / d)
        (self.root / "episodes").mkdir(); self.asked, self.ran = [], []
        env = {k: "" for k in ("GEMINI_API_KEY", "GEMINI_MODEL", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY")}
        for p in (mock.patch.object(auto, "ROOT", self.root), mock.patch.object(episode, "ROOT", self.root), mock.patch.object(auto, "ask", self.answer), mock.patch.object(auto, "fetch", self.nothing_outside), mock.patch.object(auto.subprocess, "run", self.child),
                  mock.patch.object(auto, "node_env", lambda: {}), mock.patch.dict(os.environ, env)): p.start(); self.addCleanup(p.stop)

    def unlock(self): brain.ONLY = None; brain.OFFLINE = webfetch.OFF = False
    def nothing_outside(self, *a, **k): raise AssertionError("a web page was asked for")

    def child(self, cmd, **k):
        cmd = [str(c) for c in cmd]; ep = next((Path(c) for c in cmd if Path(c).parent.name == "episodes"), None); self.ran.append(" ".join(Path(c).name for c in cmd[1:]))
        if any(c.endswith("lines.py") for c in cmd):
            md = (ep / "script.md").read_text(); L = [{"text": t, "mood": "calm", "section": int(s), "source": re.findall(r"\[(c\d+)\]", p)} for s, b in re.findall(r"## (\d+)\. [^\n]*\n(.*?)(?=\n## |\Z)", md, re.S) for p in b.strip().split("\n\n") for t in lines.split(re.sub(r"\*\(\w+\)\* | ?\[c\d+\]", "", p))]; (ep / "script.json").write_text(json.dumps(L))
        if any(c.endswith("run.py") for c in cmd):
            (ep / "voice").mkdir(exist_ok=True); (ep / "voice/lines.json").write_text(json.dumps([{"start": 4.0 * i} for i in range(200)])); (ep / "sample.mp4").write_bytes(b"film"); (ep / "credits.txt").write_text("Music: test")
        if cmd[0] == "ffmpeg": Path(cmd[-1]).write_bytes(b"small film")
        return types.SimpleNamespace(returncode=self.broke(cmd) if hasattr(self, "breaks") else 0, stdout="")
    def broke(self, cmd): return int(any(self.breaks in c for c in cmd))

    def answer(self, ep, name, prompt, check, start=0, tries=3, soft=False, about=""):
        if brain.ONLY and not name.startswith(brain.ONLY): raise RuntimeError(name)
        self.asked.append(name); self.prompts = getattr(self, "prompts", []) + [prompt]
        if name == "8-package": return {"thumbnails": [{"scene": s, "words": ["THEY", "KNOW"]} for s in ("eyes", "blind", "know")], "intro": "Watch this.", "invented": ""}
        if name.startswith("7-shots"): return {"shots": []}
        if name == "1-topic": return {"topic": "T", "slug": "t", "angle": "A", "articles": ["X"]}
        raise AssertionError(name)

    def go(self, *args):
        """Runs auto.py like the command line does. Returns (exit code or message, printed text)."""
        a = {"topic": "", "id": "", "mode": None, "script": "", "script_text": "", "title": "", "until": None, "no_ai": False, "minutes": 0, "links": "", "rounds": 5, "accept": False, **dict(args)}; out = io.StringIO(); self.unlock()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try: auto.main(types.SimpleNamespace(**a)); code = 0
            except SystemExit as e: code = e.code
        return code, out.getvalue()
    def file(self, text, name="my-script.md"): f = self.root / name; f.write_bytes(text if isinstance(text, bytes) else text.encode()); return str(f)
    def films(self): return sorted(p.name for p in (self.root / "episodes").iterdir())


class ReadyMode(Base):
    def test_whole_way(self):
        research = [mock.patch.object(auto, n, mock.Mock(side_effect=AssertionError(n + " was called"))) for n in ("idea", "gather", "facts", "outline", "write", "grade", "improve", "script")]
        with contextlib.ExitStack() as s: [s.enter_context(p) for p in research]; code, out = self.go(("script", self.file(GOOD)))
        self.assertEqual(code, 0, out); ep = self.root / "episodes/001-my-own-film"; self.assertEqual((ep / "script.md").read_text(), GOOD)
        self.assertEqual(self.asked, ["8-package", "7-shots-1", "7-shots-2"]); self.assertEqual([r for r in self.ran if "run.py" in r], ["run.py 001-my-own-film --until voice", "run.py 001-my-own-film"])
        self.assertEqual({p.name for p in (ep / "upload").iterdir()}, {"film.mp4", "title-and-description.txt", "check-the-facts.md"})
        d = json.loads((ep / "episode.json").read_text()); self.assertEqual(d["mode"], "ready-made"); self.assertEqual(set(d["stages"].values()), {"done"}); self.assertIn("[001-my-own-film | ready-made] voice: done", out)
        text = (ep / "upload/title-and-description.txt").read_text(); self.assertNotIn("Sources", text); self.assertNotIn("are real", text); self.assertIn("came ready-made", (ep / "upload/check-the-facts.md").read_text())

    def test_research_is_locked(self):
        """Even code that tries to look something up or write a script can't, once this mode is on."""
        self.go(("script", self.file(GOOD)), ("until", "script"))
        with self.assertRaises(RuntimeError): webfetch.fetch("https://en.wikipedia.org/")
        for q in ("1-topic", "2-facts", "3-plan", "4-script", "5-grade-1a", "6-rewrite-1"):
            with self.assertRaises(RuntimeError): brain.ask(self.root, q, "", lambda a: [])

    def test_ways_in(self):
        self.assertEqual(self.go(("script_text", GOOD), ("until", "script"))[0], 0)
        with mock.patch.object(ready.sys, "stdin", types.SimpleNamespace(buffer=io.BytesIO(GOOD.replace("own", "second").encode()))): self.assertEqual(self.go(("script", "-"), ("until", "script"))[0], 0)
        ep = self.root / "episodes/050-mine"; ep.mkdir(); (ep / "script.md").write_text(GOOD); self.assertEqual(self.go(("id", "050-mine"), ("mode", "ready"), ("until", "script"))[0], 0)
        self.assertEqual(self.go(("script", self.file("One line about nothing much at all.", "the_big-day.txt")), ("until", "script"))[0], 0)
        self.assertEqual(self.films(), ["001-my-own-film", "002-my-second-film", "050-mine", "051-the-big-day"]); self.assertEqual(self.asked, [])

    def test_mode_is_remembered(self):
        self.go(("script", self.file(GOOD)), ("until", "script")); code, out = self.go(("id", "001-my-own-film"), ("until", "script")); self.assertEqual(code, 0); self.assertIn("(ready-made)", out)
        self.assertIn("started as ready-made", self.go(("id", "001-my-own-film"), ("mode", "auto"))[0])

    def test_same_script_twice_is_one_film(self):
        f = self.file(GOOD); self.go(("script", f), ("until", "script")); self.go(("script", f), ("until", "script")); self.assertEqual(self.films(), ["001-my-own-film"])

    def test_no_mode_no_guess(self):
        ep = self.root / "episodes/050-mine"; ep.mkdir(); (ep / "script.md").write_text(GOOD); code, _ = self.go(("id", "050-mine")); self.assertIn("--mode ready", code); self.assertEqual([p.name for p in ep.iterdir()], ["script.md"])

    def test_never_overwrites(self):
        self.go(("script", self.file(GOOD)), ("until", "script")); code, _ = self.go(("script", self.file(GOOD.replace("phone", "dog"), "b.md")), ("id", "001-my-own-film")); self.assertIn("already has a different script.md", code)
        self.assertEqual((self.root / "episodes/001-my-own-film/script.md").read_text(), GOOD)
        ep = self.root / "episodes/001-my-own-film"; self.go(("id", ep.name), ("until", "shots")); (ep / "scenes.js").write_text("// drawn by hand"); _, out = self.go(("id", ep.name), ("until", "shots")); self.assertEqual((ep / "scenes.js").read_text(), "// drawn by hand"); self.assertIn("changed by hand", out)

    def test_own_text_is_kept(self):
        raw = "Hello there. 🎉 This is plain text.\n\n[SCENE: a dog]\n\nAnd it goes on."; code, out = self.go(("script_text", raw), ("title", "Plain"), ("until", "script")); ep = self.root / "episodes/001-plain"
        self.assertEqual(code, 0); self.assertEqual((ep / "script.original.md").read_text(), raw); self.assertNotIn("SCENE", (ep / "script.md").read_text()); self.assertIn('note not read aloud: "[SCENE: a dog]"', out)

    def test_bad_input_leaves_nothing(self):
        for bad in ("", "  \n ", b"\xff\xfeh\x00i\x00", b"abc\x00def", "# Only a title", "# T\n\n## 1. A\n\n***", "x" * 300_000):
            code, _ = self.go(("script", self.file(bad))); self.assertIsInstance(code, str, bad[:40]); self.assertTrue(code.startswith("This script can't be used"), code)
        for o in ([("script", "/no/such/file")], [("script", str(self.root))], [("mode", "ready")], [("id", "nope"), ("mode", "ready")], [("script_text", GOOD), ("topic", "x")], [("script_text", GOOD), ("mode", "auto")], [("script_text", GOOD), ("script", "a")], [("script_text", GOOD), ("links", "http://x")]): self.assertIsInstance(self.go(*o)[0], str, o)
        self.assertEqual(self.films(), []); self.assertEqual(self.asked, [])

    def test_with_own_sources(self):
        ep = self.root / "episodes/050-mine"; ep.mkdir(); (ep / "script.md").write_text(GOOD.replace("2027.", "2027. [c1]")); f = ep / "claims.json"; f.write_text('[{"id": "c1", "claim": "He asked for 5 million", "url": "https://x.org/a"}]')
        code, out = self.go(("id", "050-mine"), ("mode", "ready")); self.assertEqual(code, 0, out); self.assertIn("Sources\nhttps://x.org/a", (ep / "upload/title-and-description.txt").read_text())
        for bad in ("{", "[1]", '[{"id": "c1"}]', "null", '[{"id": 1, "claim": "a", "url": "b"}]'): f.write_text(bad); self.assertIn("not in the right form", self.go(("id", "050-mine"))[0], bad)

    def test_a_broken_stage(self):
        self.breaks = "run.py"; code, out = self.go(("script", self.file(GOOD))); self.assertTrue(code); self.assertIn("voice: FAILED", out); self.assertIn("--id 001-my-own-film", out)
        ep = self.root / "episodes/001-my-own-film"; self.assertEqual(json.loads((ep / "episode.json").read_text())["stages"]["voice"], "failed"); self.assertTrue((ep / "script.md").exists())
        del self.breaks; self.assertEqual(self.go(("id", ep.name))[0], 0); self.assertEqual(json.loads((ep / "episode.json").read_text())["stages"]["voice"], "done")

    def test_finished_film_is_not_encoded_again(self):
        self.go(("script", self.file(GOOD))); self.ran.clear(); self.go(("id", "001-my-own-film")); self.assertFalse([r for r in self.ran if "film.part" in r])


class Automated(Base):
    CLAIM = [{"id": "c1", "kind": "press", "claim": "He sold it", "quote": "he sold the tower twice", "url": "https://x.org/a", "title": "X"}]
    def test_whole_way(self):
        plan = {"title": "A tower", "score": "s", "small_object": "o"}; done = []
        def step(name, result=None):
            def f(*a, **k): done.append(name); return result
            return mock.patch.object(auto, name, f)
        def script(ep, *a): done.append("script"); (ep / "script.md").write_text(GOOD.replace("rings.", "rings. [c1]")); (ep / "claims.json").write_text(json.dumps(self.CLAIM))
        with step("idea", {"articles": ["X"]}), step("gather", []), step("facts", self.CLAIM), step("outline", plan), mock.patch.object(auto, "script", script): code, out = self.go(("topic", "the tower"))
        self.assertEqual(code, 0, out); self.assertEqual(done, ["idea", "gather", "facts", "outline", "script"]); ep = self.root / "episodes/001-the-tower"; self.assertEqual(json.loads((ep / "episode.json").read_text())["mode"], "automated")
        text = (ep / "upload/title-and-description.txt").read_text(); self.assertIn("X: https://x.org/a", text); self.assertIn("other cases are real", text); self.assertIn("claims.py 001-the-tower", self.ran)

    def test_older_film_goes_on(self):
        """A folder from before there were modes has auto.json and no episode.json."""
        ep = self.root / "episodes/003-old"; ep.mkdir(); (ep / "auto.json").write_text('{"topic": "", "minutes": 2, "links": []}'); (ep / "script.md").write_text(GOOD)
        with mock.patch.object(auto, "idea", return_value={"articles": []}), mock.patch.object(auto, "gather"), mock.patch.object(auto, "facts", return_value=[]), mock.patch.object(auto, "outline", return_value={"title": "x", "score": "s", "small_object": "o"}): code, out = self.go(("id", "003-old"), ("until", "script"))
        self.assertEqual(code, 0, out); self.assertIn("(automated)", out); self.assertEqual((ep / "script.md").read_text(), GOOD)

    def test_nothing_unpublished_is_sent(self):
        """The questions hold no title, no script and no thumbnail of our own films."""
        ep = self.root / "episodes/002-secret"; ep.mkdir(); (ep / "script.md").write_text("# The secret film\n\n## 1. A\n\n" + "\n\n".join(["Bernie Madoff did it."] * 6)); new = self.root / "episodes/003-new"; new.mkdir()
        auto.idea(new, "", [])
        sent = self.prompts[0] + auto.example() + auto.rules("Rules for our scripts", "Writing the title") + auto.rules("Writing the title", "Title and thumbnail") + auto.rules("Title and thumbnail", "Ad breaks") + auto.rules("For the grader", "Video 1 against")
        for secret in ("The secret film", "Fake a $1B Company", "THEY KNOW", "ALL GOOD", *[re.search("^# (.*)", (REAL / f"episodes/{n}/script.md").read_text())[1] for n in ("001-big-four", "002-fake-billion") if (REAL / f"episodes/{n}/script.md").exists()]): self.assertNotIn(secret, sent)

    def test_same_story_is_refused_here(self):
        ep = self.root / "episodes/002-a"; ep.mkdir(); (ep / "script.md").write_text("# T\n\n## 1. A\n\n" + "\n\n".join(["Bernie Madoff did it."] * 6)); new = self.root / "episodes/003-b"; new.mkdir(); seen = []
        with mock.patch.object(auto, "ask", lambda ep, n, p, check, **k: seen.append(check) or {}): auto.idea(new, "", [])
        a = {"topic": "t", "slug": "a-b", "angle": "x", "articles": ["Bernie Madoff", "Enron", "Wirecard"]}; self.assertTrue(seen[0](a)); a["articles"].reverse(); self.assertFalse(seen[0](a))


class Rewrite(Base):
    def test_useless_rewrite_keeps_the_best_script(self):
        ep = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, ep); g = {"total": 83, "scores": {}, "low": ["originality"], "unsupported": [], "fixes": []}
        go = lambda accept: auto.script(ep, {}, {"title": "T"}, [], 10, 5, accept)
        with mock.patch.object(auto, "write", return_value={"parts": []}), mock.patch.object(auto, "grade", return_value=g), mock.patch.object(auto, "improve", side_effect=brain.Useless("bad")), mock.patch.object(auto, "markdown", return_value="# T\n"), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as e: go(False)
            self.assertIn("83/100", str(e.exception)); self.assertFalse((ep / "script.md").exists())
            go(True); self.assertEqual((ep / "script.md").read_text(), "# T\n"); self.assertIn("NOT passed", (ep / "grades.md").read_text())

class Pages(unittest.TestCase):
    def test_reads_like_before(self):
        self.assertEqual(auto.page_text("<ul><li><p>" + "One long sentence here. " * 3 + "</p></li></ul><script>var a = '<p>" + "x " * 40 + "</p>'</script><svg><h1>" + "y " * 40 + "</h1></svg><h2>" + "Two &lt;b&gt; <i>words</i> " * 4 + "</h2>"), ("One long sentence here. " * 3).strip() + "\n" + ("Two <b> words " * 4).strip())
    def test_hostile_pages_are_quick(self):
        for part in ("<svg", "<svg>", "<p", "<p>", "<", "<script><", "<title>", "<p><", "&#", "</p>", "<nav></form>"):
            s = time.monotonic(); auto.page_text(part * (3_000_000 // len(part))); self.assertLess(time.monotonic() - s, 15, part)


class Prepare(unittest.TestCase):
    def test_existing_scripts_stay_the_same(self):
        for f in REAL.glob("episodes/*/script.md"): t = f.read_text(); self.assertEqual(ready.prepare(t)[0], t, f)
    def test_forms(self):
        md, w = ready.prepare("My film\n\n*(joyful)* Hi **you**, look at [this](http://x.y/z).\n\nNARRATOR: He left (pause) at once.\n\n- one thing\n- two things", "T"); self.assertIn("Hi you, look at this.", md); self.assertIn("\nHe left at once.\n", md); self.assertIn("one thing. two things.", md); self.assertNotIn("joyful", md); self.assertIn("unknown mood", " ".join(w))
        md, _ = ready.prepare("# T\n\nHello out there.\n\n# Two\ntext here\n\n### 7) Three\n\nmore text"); self.assertEqual(re.findall("^## .*", md, re.M), ["## 1. Part 1", "## 2. Two", "## 3. Three"])
        md, w = ready.prepare("# T\n\n" + "\n\n".join(["Word " * 50 + "end."] * 20)); self.assertGreater(md.count("\n## "), 2)
        md, _ = ready.prepare(GOOD.replace("\n", "\r\n")); self.assertEqual(md, GOOD)
    def test_line_per_sentence(self): self.assertEqual(ready.prepare("# T\nOne here.\nTwo here.\n## End\nThree here.")[0], "# T\n\n## 1. Part 1\n\nOne here.\n\nTwo here.\n\n## 2. End\n\nThree here.\n")
    def test_hostile_text_is_quick(self):
        """Texts made to keep the text rules busy for hours (found in the self-attack of 28 Dec 2026: 90 seconds and more)."""
        for t in ("*" * 150_000, "*a " * 50_000, "[" * 150_000, "(pause " * 25_000, "`a" * 70_000, "<!--" * 40_000, "# " * 70_000, "\n" * 150_000 + "a", "word" + " " * 150_000 + "x", "[a](" * 40_000, 'A. "' * 40_000, "*(a)* *a. " * 15_000, "9" * 2400, "1," * 1200, "a\n" * 70_000):
            s = time.monotonic()
            with contextlib.suppress(ready.Bad): ready.prepare("# T\n\n" + t)
            self.assertLess(time.monotonic() - s, 5, t[:20])
    def test_windows_file(self): self.assertEqual(ready.decode(b"\xef\xbb\xbf" + GOOD.replace("\n", "\r\n").encode()), GOOD)
    def test_year_paragraph_and_empty_mood_tag(self):
        md, w = ready.prepare("# T\n\n## 1. A\n\n1998. Everything changed.\n\n*(calm)*\n\nDone.")
        self.assertIn("1998. Everything changed.", md)
        self.assertIn('mood tag "*(calm)*" had no words after it', w)


class Regressions(Base):
    def test_lines_spoken_edge_cases(self):
        self.assertEqual(lines.spoken("$1.5B"), "One point five billion dollars")
        self.assertEqual(lines.spoken("$500M"), "Five hundred million dollars")
        self.assertEqual(lines.spoken("$40K"), "Forty thousand dollars")
        self.assertEqual(lines.spoken("€1.9B"), "One point nine billion euros")
        self.assertEqual(lines.spoken("The 2010s"), "The twenty tens")
        self.assertEqual(lines.spoken("The 1910s"), "The nineteen tens")
        self.assertEqual(lines.spoken("May 0"), "May zero")
        self.assertEqual(lines.spoken("1,000,000,000,000"), "One trillion")
        with self.assertRaises(AssertionError): lines.spoken("9" * 20)

    def test_lines_cli_skips_blank_paragraphs_and_crlf(self):
        ep = self.root / "episodes/010-blank"; ep.mkdir()
        (ep / "script.md").write_bytes("# T\r\n\r\n## 1. A\r\n\r\n\r\nFirst line.\r\n\r\n\r\nSecond line.\r\n".encode())
        with contextlib.redirect_stdout(io.StringIO()):
            lines.main(str(ep))
        data = json.loads((ep / "script.json").read_text())
        self.assertEqual([x["text"] for x in data], ["First line.", "Second line."])

    def test_build_rejects_bool_nan_and_zero_compare(self):
        L = [{"text": "One two three.", "source": [], "mood": "calm"}]
        _, b_bool = auto.build([{"kind": "tally", "line": True}], L, 0, 1, [], 0)
        self.assertTrue(any("line must be" in x for x in b_bool))
        s_nan, b_nan = auto.build([{"kind": "free", "line": 0, "items": [{"what": "coin", "x": float("nan"), "y": 500, "size": 1, "move": "pop"}]}], L, 0, 1, [], 0)
        self.assertEqual(s_nan[0]["kind"], "tally"); self.assertTrue(any("must be a number" in x for x in b_nan))
        s_cmp, b_cmp = auto.build([{"kind": "compare", "line": 0, "left": {"value": "0", "label": "a", "size": 0}, "right": {"value": "0", "label": "b", "size": 0}}], L, 0, 1, [], 0)
        self.assertEqual(s_cmp[0]["kind"], "tally"); self.assertTrue(any("positive" in x for x in b_cmp))

    def test_storyboard_uses_existing_fix2_without_key(self):
        ep = self.root / "episodes/011-fix2"; (ep / "answers").mkdir(parents=True)
        L = [{"text": "One two.", "source": [], "mood": "calm", "section": 1}]
        (ep / "answers/7-shots-1.txt").write_text('{"shots": [{"kind": "bad", "line": 0}]}')
        (ep / "answers/7-shots-1-fix1.txt").write_text('{"shots": [{"kind": "bad", "line": 0}]}')
        (ep / "answers/7-shots-1-fix2.txt").write_text('{"shots": [{"kind": "phone", "line": 0}]}')
        with mock.patch.object(auto, "ask", brain.ask), mock.patch.object(brain, "has_key", return_value=False), contextlib.redirect_stdout(io.StringIO()):
            auto.storyboard(ep, {"title": "T", "score": "s", "small_object": "o"}, [], L)
        shots = json.loads((ep / "shots.json").read_text())
        self.assertEqual(shots[0]["kind"], "phone")

    def test_publish_kit_non_sequential_sections(self):
        ep = self.root / "episodes/012-secs"; ep.mkdir(); (ep / "voice").mkdir()
        (ep / "script.md").write_text("# My Title\n\n## 1. First\n\nHello.\n\n## 3. Third\n\nWorld.\n")
        (ep / "voice/lines.json").write_text(json.dumps([{"start": 0.0}, {"start": 12.0}]))
        (ep / "sample.mp4").write_bytes(b"video"); (ep / "credits.txt").write_text("Music: test")
        L = [{"section": 1}, {"section": 3}]
        pack = {"thumbnails": [], "intro": "Intro.", "invented": ""}
        auto.publish_kit(ep, {"title": "My Title"}, pack, L)
        txt = (ep / "upload/title-and-description.txt").read_text()
        self.assertIn("0:00 First\n0:12 Third", txt)

    def test_story_measure_empty(self):
        m = auto.story.measure("")
        self.assertEqual(m["you per 100 words"], 0.0)
        self.assertEqual(m["% sentences opening on but/so/because..."], 0)

if __name__ == "__main__": unittest.main()
