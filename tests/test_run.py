"""tools/run.py and tools/episode.py: broken-off runs, double runs, folder names, links."""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
REAL = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(REAL / "tools"))
import brain, episode, run


class Temp(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve(); self.addCleanup(shutil.rmtree, self.root); (self.root / "episodes/001-a").mkdir(parents=True); self.ep = self.root / "episodes/001-a"
        for m in (episode, run): p = mock.patch.object(m, "ROOT", self.root); p.start(); self.addCleanup(p.stop)
        o = contextlib.redirect_stdout(io.StringIO()); o.__enter__(); self.addCleanup(o.__exit__, None, None, None); e = contextlib.redirect_stderr(io.StringIO()); e.__enter__(); self.addCleanup(e.__exit__, None, None, None)


class Folders(Temp):
    def test_names(self):
        self.assertEqual(episode.folder("001-a"), self.ep); self.assertEqual(episode.folder_of(self.ep), self.ep)
        for bad in ("", "..", "../..", "../episodes/001-a", "/etc", "a/b", "001-a/", ".hidden", "-rf", "A", "a b", "a;ls", "$(id)", "a\n", "a\x00", "é", "x" * 80):
            with self.assertRaises(SystemExit, msg=repr(bad)): episode.folder(bad, new=True)
        for bad in ("/etc", self.root, self.root / "episodes", self.ep / "..", self.ep / "voice", "../x"):
            with self.assertRaises(SystemExit, msg=str(bad)): episode.folder_of(bad)
        self.assertEqual(os.listdir(self.root / "episodes"), ["001-a"])
    def test_links_lead_nowhere(self):
        out = self.root / "outside"; out.mkdir(); (self.root / "episodes/002-b").symlink_to(out); (self.root / "episodes/003-c").symlink_to(self.ep)
        for n in ("002-b", "003-c"):
            with self.assertRaises(SystemExit): episode.folder(n)
            with self.assertRaises(SystemExit): episode.folder_of(self.root / "episodes" / n)
        secret = self.root / "secret.txt"; secret.write_text("keep"); (self.ep / "script.json").symlink_to(secret); episode.save(self.ep / "script.json", "new"); self.assertEqual(secret.read_text(), "keep"); self.assertFalse((self.ep / "script.json").is_symlink())
    def test_save_is_whole_or_nothing(self):
        f = self.ep / "a.json"; episode.save(f, "old")
        with mock.patch.object(episode.os, "replace", side_effect=OSError("disk")), self.assertRaises(OSError): episode.save(f, "new")
        self.assertEqual(f.read_text(), "old"); self.assertEqual([p.name for p in self.ep.iterdir()], ["a.json"])
    def test_one_run_at_a_time(self):
        code = f"import sys; sys.path.insert(0, {str(REAL / 'tools')!r}); import episode\nfrom pathlib import Path\nwith episode.alone(Path({str(self.ep)!r})): print('in')"; clean = {k: v for k, v in os.environ.items() if k != "FILM_LOCK"}
        with episode.alone(self.ep):
            other = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=clean); self.assertIn("already working", other.stderr); self.assertNotEqual(other.returncode, 0)
            self.assertEqual(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout, "in\n")   # a step this run started itself
        self.assertEqual(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=clean).stdout, "in\n")
    def test_broken_notes(self): (self.ep / "episode.json").write_text('{"mode": "rea'); self.assertEqual(episode.notes(self.ep), {})


class Voice(Temp):
    def lines(self, words): return [{"text": w, "rate": 1, "pick": "flat"} for w in words]
    def record(self, words):
        v = self.ep / "voice"; v.mkdir(exist_ok=True)
        for i, w in enumerate(words): (v / f"{i:02}.wav").write_text(w); (v / f"{i:02}.json").write_text(json.dumps(w))
        run.sync_voice(v, self.lines(words)); return v
    def state(self, v): return {f.name: f.read_text() for f in v.glob("[0-9]*.wav")}
    def test_renumber(self):
        v = self.record("abc"); run.sync_voice(v, self.lines("axc")); self.assertEqual(self.state(v), {"00.wav": "a", "02.wav": "c"}); self.assertEqual([f.read_text() for f in (v / "old").glob("*.wav")], ["b"])
    def test_broken_off_anywhere(self):
        """Stops at every single rename in turn; the next run must always end with each recording at its own line."""
        for stop in range(1, 40):
            shutil.rmtree(self.ep / "voice", ignore_errors=True); v = self.record("abcd"); real, n = os.replace, [0]
            def cut(a, b):
                n[0] += 1
                if n[0] == stop: raise KeyboardInterrupt
                return real(a, b)
            with mock.patch.object(os, "replace", cut):
                try: run.sync_voice(v, self.lines("xdca")); stopped = False
                except KeyboardInterrupt: stopped = True
            run.sync_voice(v, self.lines("xdca")); self.assertEqual(self.state(v), {"01.wav": "d", "02.wav": "c", "03.wav": "a"}, stop); self.assertEqual([f.read_text() for f in (v / "old").glob("*.wav")], ["b"]); self.assertEqual({json.loads(f.read_text()) for f in v.glob("0*.json")}, set("dca"))
            if not stopped: break
        self.assertFalse(stopped); self.assertGreater(stop, 10)


class Steps(Temp):
    def test_cut_off_step_runs_again(self):
        a, out, done = self.ep / "in", self.ep / "out.mp4", {}; a.write_text("1"); save = lambda: None; ok = [sys.executable, "-c", f"open({str(out)!r}, 'w').write('film')"]
        run.step("picture", [a], out, ok, done, save); self.assertIn("picture", done); before = dict(done)
        with mock.patch.object(run.subprocess, "run", side_effect=AssertionError("ran again")): run.step("picture", [a], out, ok, done, save)
        a.write_text("2"); fail = [sys.executable, "-c", f"open({str(out)!r}, 'w').write('half'); raise SystemExit(1)"]
        with self.assertRaises(SystemExit): run.step("picture", [a], out, fail, done, save)
        self.assertEqual(done, {}); a.write_text("1"); run.step("picture", [a], out, ok, done, save); self.assertEqual(out.read_text(), "film"); self.assertEqual(done, before)
    def test_broken_files_count_as_missing(self): f = self.ep / "x.json"; f.write_text('{"a": '); self.assertFalse(run.whole(f)); f.write_bytes(b"\xff\xfe"); self.assertFalse(run.whole(f)); self.assertFalse(run.whole(self.ep / "none"))
    def test_voice_sha_handoff_skips_voice_without_run_json(self):
        v = self.ep / "voice"; v.mkdir(); lines = [{"text": "Hi.", "mood": "calm", "rate": 14, "gain": 0, "pause": 0.4, "pick": "flat"}]
        (self.ep / "script.json").write_text(json.dumps(lines))
        (v / "00.wav").write_bytes(b"w"); (v / "00.json").write_text("{}"); (v / "voice.wav").write_bytes(b"v"); (v / "lines.json").write_text("[]")
        (v / "voice.sha").write_text(run.sha(self.ep / "script.json") + "\n")
        with mock.patch.dict(os.environ, {"VOICE_PY": "/nonexistent", "SCORER_PY": "/nonexistent"}):
            run.produce(self.ep, "voice")
    def test_voice_runs_without_scorer_py(self):
        v = self.ep / "voice"; v.mkdir(); lines = [{"text": "Hi.", "mood": "calm", "rate": 14, "gain": 0, "pause": 0.4, "pick": "flat"}]
        (self.ep / "script.json").write_text(json.dumps(lines))
        fake_py = self.root / "fake_jett"; fake_py.write_text("#!/bin/sh\n")
        seen = {}
        def fake_sub(cmd, **kw):
            seen["cmd"] = [str(c) for c in cmd]; seen["env"] = dict(kw.get("env") or {})
            (v / "00.wav").write_bytes(b"w"); (v / "00.json").write_text("{}"); (v / "voice.wav").write_bytes(b"v"); (v / "lines.json").write_text("[]")
            return mock.Mock(returncode=0)
        with mock.patch.dict(os.environ, {"VOICE_PY": str(fake_py)}, clear=False), mock.patch.object(run.subprocess, "run", fake_sub):
            os.environ.pop("SCORER_PY", None)
            run.produce(self.ep, "voice")
        self.assertEqual(seen["cmd"][:2], [str(fake_py), "engine/voice.py"])
        self.assertNotIn("SCORER_PY", seen["env"])
    def test_cues_step_runs_and_invalidates_mix(self):
        v = self.ep / "voice"; v.mkdir(); (self.ep / "script.json").write_text(json.dumps([{"text": "Hi.", "mood": "calm", "rate": 14, "gain": 0, "pause": 0.4, "pick": "flat"}]))
        (v / "00.wav").write_bytes(b"w"); (v / "00.json").write_text("{}"); (v / "voice.wav").write_bytes(b"v"); (v / "lines.json").write_text("[]")
        (v / "voice.sha").write_text(run.sha(self.ep / "script.json") + "\n")
        (self.ep / "scenes.js").write_text("// ok\n"); (self.ep / "sound.json").write_text(json.dumps({"music": [], "loops": [], "hits": [], "auto": {"pop": [["paper_pick", -16]]}}))
        for d in ("library", "engine", "tools"):
            (self.root / d).mkdir(exist_ok=True)
        for p in ("library/pieces.js", "engine/stage.js", "engine/render.js", "engine/page.html", "engine/mix.py", "tools/cues.js", "tools/qc.py"):
            (self.root / p).write_text("// stub")
        ran = []
        def fake_sub(cmd, **kw):
            s = [str(c) for c in cmd]; ran.append(s)
            if any("render.js" in c for c in s): (self.ep / "picture.mp4").write_bytes(b"p")
            if any("cues.js" in c for c in s): (self.ep / "cues.json").write_text('[[0, 0.1, "pop"]]')
            if any("mix.py" in c for c in s): (self.ep / "sample.mp4").write_bytes(b"s")
            return mock.Mock(returncode=0)
        with mock.patch.object(run.subprocess, "run", fake_sub):
            run.produce(self.ep, None)
        self.assertTrue(any("cues.js" in " ".join(c) for c in ran))
        ran.clear(); (self.ep / "cues.json").write_text('[[0, 0.5, "pop"]]')
        done = json.loads((self.ep / "run.json").read_text())
        with mock.patch.object(run.subprocess, "run", fake_sub):
            run.step("mix", [self.ep / "picture.mp4", v / "voice.wav", v / "lines.json", self.ep / "sound.json", self.root / "engine/mix.py", self.ep / "cues.json"], self.ep / "sample.mp4", [sys.executable, "engine/mix.py", self.ep], done, lambda: None)
        self.assertTrue(any("mix.py" in " ".join(c) for c in ran))

    def test_sync_voice_only_and_stream(self):
        v = self.ep / "voice"; v.mkdir()
        (self.ep / "script.json").write_text(json.dumps([{"text": "Hi.", "mood": "calm", "rate": 14, "gain": 0, "pause": 0.4, "pick": "flat"}]))
        with mock.patch.dict(os.environ, {"VOICE_PY": "/nonexistent"}):
            run.produce(self.ep, "voice", sync_voice_only=True)
        self.assertTrue((v / "keys.json").is_file())
        self.assertFalse((v / "voice.wav").exists())

        fake_py = self.root / "fake_jett"; fake_py.write_text("#!/bin/sh\n")
        class _FakeProc:
            def __init__(self, *a, **kw):
                self.stdout = io.StringIO("line 0 take 0: ok\n")
            def wait(self):
                (v / "00.wav").write_bytes(b"w"); (v / "00.json").write_text("{}"); (v / "voice.wav").write_bytes(b"v"); (v / "lines.json").write_text("[]")
                return 0
        with mock.patch.dict(os.environ, {"VOICE_PY": str(fake_py), "VOICE_STREAM": "1"}, clear=False), \
             mock.patch.object(run.subprocess, "Popen", _FakeProc):
            os.environ.pop("SCORER_PY", None)
            run.produce(self.ep, "voice")
        self.assertIn("line 0 take 0: ok", (self.ep / "voice.log").read_text(encoding="utf-8"))


class Answers(Temp):
    def ask(self, *a, **k):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": ""}): return brain.ask(self.ep, *a, **k)
    def test_bad_answers_step_aside(self):
        """Three useless answers end the run; the next run asks again instead of failing on the same three."""
        with mock.patch.object(brain, "gemini", return_value='{"x": 1}') as g:
            with self.assertRaises(SystemExit): self.ask("1-topic", "q", lambda a: ["bad"])
            self.assertEqual(self.ask("1-topic", "q", lambda a: []), {"x": 1}); self.assertEqual(g.call_count, 4); self.assertEqual(self.ask("1-topic", "q", lambda a: []), {"x": 1}); self.assertEqual(g.call_count, 4)
        self.assertEqual(len(list((self.ep / "answers/unusable").iterdir())), 3)
    def test_edited_script_is_asked_again(self):
        with mock.patch.object(brain, "gemini", side_effect=['{"x": 1}', '{"x": 2}']) as g:
            for prompt, words, x in (("q", "old words", 1), ("the question itself was improved", "old words", 1), ("q", "new words", 2), ("q", "new words", 2)): self.assertEqual(self.ask("8-package", prompt, lambda a: [], about=words), {"x": x})
        self.assertEqual(g.call_count, 2)
    def test_no_key_leaves_a_question(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "", "GITHUB_STEP_SUMMARY": str(self.root / "page"), "GITHUB_REPOSITORY": "a/b"}), self.assertRaises(SystemExit) as e: brain.ask(self.ep, "1-topic", "text\n~~~~~~\n# not outside the box", lambda a: [])
        self.assertEqual(e.exception.code, 3); self.assertIn("~" * 10 + "text", (self.root / "page").read_text())
    def test_no_ai(self):
        with mock.patch.object(brain, "OFFLINE", True), mock.patch.object(brain, "gemini", side_effect=AssertionError("asked")), self.assertRaises(SystemExit): self.ask("8-package", "q", lambda a: [])
    def test_key_stays_with_google(self):
        self.assertIsNone(brain.Stay().redirect_request(None, None, 302, "", {}, "http://evil.example/")); self.assertTrue(any(isinstance(h, brain.Stay) for h in brain.web.handlers)); self.assertFalse(any(type(h) is brain.urllib.request.HTTPRedirectHandler for h in brain.web.handlers))
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k", "GEMINI_MODEL": "../../evil?x="}), self.assertRaises(SystemExit): brain.gemini("q")
    def test_key_never_printed(self):
        err = io.StringIO()
        def boom(*a, **k): raise brain.urllib.error.HTTPError("https://x", 500, "no", {}, io.BytesIO(b"test-key-value"))
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key-value", "GEMINI_MODEL": ""}), mock.patch.object(brain.web, "open", side_effect=boom), mock.patch.object(brain.time, "sleep"), contextlib.redirect_stderr(err): self.assertIsNone(brain.gemini("q"))
        self.assertNotIn("test-key-value", err.getvalue())
    def test_parse_stray_braces_and_fences(self):
        self.assertEqual(brain.parse('Note {ignore}\n```json\n{"ok": 1}\n```\nTrailing {x}'), {"ok": 1})
        self.assertEqual(brain.parse('Before {bad} then {"ok": 2} after'), {"ok": 2})
    def test_gemini_dedup_and_incomplete_read(self):
        seen = []
        def opener(req, timeout=0):
            seen.append(req.full_url.split("/models/")[1].split(":")[0])
            raise brain.http.client.IncompleteRead(b"partial")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "secret-k", "GEMINI_MODEL": brain.MODELS[0]}), mock.patch.object(brain.web, "open", opener), mock.patch.object(brain.time, "sleep"), mock.patch.object(brain, "_out", set()), mock.patch.object(brain, "_slow", set()):
            self.assertIsNone(brain.gemini("q"))
        self.assertEqual(seen[:len(brain.MODELS)], brain.MODELS)
        self.assertEqual(seen.count(brain.MODELS[0]), 3)
    def test_gemini_503_two_strike_skip(self):
        seen = []
        def opener(req, timeout=0):
            seen.append(req.full_url.split("/models/")[1].split(":")[0])
            raise brain.urllib.error.HTTPError(req.full_url, 503, "busy", {}, io.BytesIO(b"busy"))
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "secret-k", "GEMINI_MODEL": brain.MODELS[0]}), \
             mock.patch.object(brain.web, "open", opener), \
             mock.patch.object(brain.time, "sleep"), \
             mock.patch.object(brain, "_out", set()), \
             mock.patch.object(brain, "_slow", set()), \
             mock.patch.object(brain, "_busy", set()):
            self.assertIsNone(brain.gemini("q"))
        self.assertEqual(seen.count(brain.MODELS[0]), 2)

if __name__ == "__main__": unittest.main()
