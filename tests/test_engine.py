"""Unit tests for engine/, library/, tools/check_scenes.py, tools/claims.py, tools/qc.py, research/, retention.py, and string-anchor contracts."""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "research"))

import audit
import check_scenes
import claims
import qc
import topics

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

_ret_spec = importlib.util.spec_from_file_location("retention_mod", ROOT / ".claude/skills/yt-retention/retention.py")
retention = importlib.util.module_from_spec(_ret_spec)
_ret_spec.loader.exec_module(retention)


class ToolGuards(unittest.TestCase):
    def test_check_scenes_said_bounds_and_k_cues(self):
        with tempfile.TemporaryDirectory() as d:
            ep = pathlib.Path(d)
            (ep / "script.json").write_text(json.dumps([{"text": "Hello \"world\" today."}]), encoding="utf-8")
            (ep / "scenes.js").write_text('shot(T(0), {}, () => said(0, "world"));\n', encoding="utf-8")
            self.assertFalse(check_scenes.check(ep))
            (ep / "scenes.js").write_text(
                'shot(T(5), {}, () => said(9, "nope"));\n'
                'shot(...K({"kind": "number", "at": [0, "missing"], "hit": [0, "hello"]}));\n',
                encoding="utf-8",
            )
            self.assertTrue(check_scenes.check(ep))

    def test_claims_missing_section_exits_cleanly(self):
        with tempfile.TemporaryDirectory() as d:
            ep = pathlib.Path(d)
            (ep / "claims.json").write_text("[]", encoding="utf-8")
            (ep / "script.md").write_text("# Title without sections\n\nSome text.\n", encoding="utf-8")
            with self.assertRaises(SystemExit) as e:
                claims.main(ep)
            self.assertIn("no part like", str(e.exception))

    def test_qc_missing_loudnorm_json(self):
        probe = json.dumps({
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "30/1"},
                {"codec_type": "audio"},
            ],
            "format": {"duration": "10.0"},
        })
        with mock.patch.object(qc.subprocess, "run", return_value=mock.Mock(stdout=probe)), mock.patch.object(qc, "ff", return_value=""):
            bad, end = qc.check("dummy.mp4", [])
        self.assertEqual(end, 10.0)
        self.assertTrue(any("could not measure loudness" in x for x in bad))

    def test_research_zero_median_and_none_title(self):
        s = audit.summary([{"views": 0, "min": 10, "age": 40}, {"views": 0, "min": 10, "age": 50}])
        self.assertEqual(s["hit3x"], 0.0)
        self.assertEqual(topics.on_topic([None, {"title": None, "duration": 600, "view_count": 10}], "enron"), [])

    def test_retention_multiple_spaces(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "curve.txt"
            p.write_text("0:00   100%\n0:30  80%\n1:00\t70%\n", encoding="utf-8")
            self.assertEqual(retention.read_curve(p), [(0.0, 100.0), (30.0, 80.0), (60.0, 70.0)])

    def test_mix_parse_loudnorm_with_trailing_ffmpeg6_output(self):
        engine_dir = str(ROOT / "engine")
        if engine_dir not in sys.path:
            sys.path.insert(0, engine_dir)
        import mix

        stderr = (
            "[Parsed_loudnorm_0 @ 0x1] \n"
            "{\n"
            '\t"input_i" : "-18.42",\n'
            '\t"input_tp" : "-2.10",\n'
            '\t"input_lra" : "6.50"\n'
            "}\n"
            "[out#0/null @ 0x2] video:0KiB audio:135475KiB subtitle:0KiB other streams:0KiB global headers:0KiB muxing overhead: unknown\n"
            "size=N/A time=00:12:48.00 bitrate=N/A speed=123x\n"
        )
        m = mix.parse_loudnorm(stderr)
        self.assertEqual(m["input_i"], "-18.42")
        self.assertEqual(m["input_tp"], "-2.10")

        with self.assertRaises(SystemExit) as missing:
            mix.parse_loudnorm("[out#0/null @ 0x2] no json here\nlast stderr line")
        self.assertIn("loudnorm did not report measurements", str(missing.exception))
        self.assertIn("last stderr line", str(missing.exception))

        with self.assertRaises(SystemExit) as nonfinite:
            mix.parse_loudnorm('{\n  "input_i": "-inf",\n  "input_tp": "-inf"\n}\n')
        self.assertIn("non-finite", str(nonfinite.exception))


class Anchors(unittest.TestCase):
    def test_cues_js_anchors_in_pieces_js(self):
        pieces = (ROOT / "library/pieces.js").read_text(encoding="utf-8")
        for needle in (
            "const pop = (t, a, d = .4) => ",
            "} = {}) => { const k = grow ?",
            "=> { if (t < when) return; const k = 1 + 1.6",
        ):
            self.assertIn(needle, pieces)

    def test_brand_make_js_anchors_in_stage_js(self):
        stage = (ROOT / "engine/stage.js").read_text(encoding="utf-8")
        for needle in ("const W = 1920, H = 1080", "TS = 1.6"):
            self.assertIn(needle, stage)


@unittest.skipUnless(HAS_NUMPY, "numpy not installed")
class AudioEngine(unittest.TestCase):
    def test_mix_when_and_voice_helpers(self):
        sys.path.insert(0, str(ROOT / "engine"))
        import mix
        import voice
        self.assertEqual(mix.when([{"start": 0.1, "end": 0.5, "words": [['"Bank."', 0.2, 0.4]]}], [0, "bank", -1.0]), 0)
        self.assertEqual(voice.plain(["eighth", "euro"]), voice.plain(["8th", "€"]))
        self.assertEqual(voice.tail(np.zeros(100)), 0.0)
        self.assertEqual(len(voice.trim(np.zeros(100))), 100)
        import voice_score
        wave = voice_score.prepare_wave(np.zeros((100, 2), dtype=np.float32), 16000)
        self.assertEqual(wave.shape, (1, voice_score.MIN_SAMPLES))
        with self.assertRaises(ValueError):
            voice_score.prepare_wave(np.array([], dtype=np.float32), 16000)


class SfxManifest(unittest.TestCase):
    def test_manifest_matches_ogg_files_on_disk(self):
        sfx_dir = ROOT / "library/sfx"
        manifest = json.loads((sfx_dir / "manifest.json").read_text(encoding="utf-8"))
        entries = manifest["sounds"]
        names = [e["name"] for e in entries]
        files = [e["file"] for e in entries]
        self.assertEqual(len(names), len(set(names)), "duplicate SFX names in manifest.json")
        self.assertEqual(len(files), len(set(files)), "duplicate SFX files in manifest.json")
        on_disk = {p.name for p in sfx_dir.glob("*.ogg")}
        self.assertEqual(set(files), on_disk)
        for e in entries:
            self.assertEqual(e["files"], [e["file"]])
            self.assertGreater(e["dur_s"], 0)
            self.assertTrue(e["ok"])


class VoiceScore(unittest.TestCase):
    def test_sha256_and_mismatch_refused(self):
        sys.path.insert(0, str(ROOT / "engine"))
        import voice_score
        with tempfile.TemporaryDirectory() as d:
            bad = pathlib.Path(d) / "utmos22_strong.onnx"
            bad.write_bytes(b"not-the-real-model")
            self.assertNotEqual(voice_score._sha256(bad), voice_score.SHA256)
            fake_hub = mock.Mock(hf_hub_download=mock.Mock(return_value=str(bad)))
            fake_ort = mock.Mock()
            with mock.patch.object(voice_score, "_session", None), mock.patch.dict(sys.modules, {"huggingface_hub": fake_hub, "onnxruntime": fake_ort}):
                with self.assertRaises(SystemExit) as ctx:
                    voice_score.load_session()
            self.assertIn("not the file this project knows", str(ctx.exception))
            fake_ort.InferenceSession.assert_not_called()

    def test_score_with_mock_session(self):
        sys.path.insert(0, str(ROOT / "engine"))
        import voice_score
        fake_sf = mock.Mock(read=mock.Mock(return_value=([0.0] * 400, 16000)))
        fake_sess = mock.Mock(run=mock.Mock(return_value=[[4.236]]))
        with mock.patch.dict(sys.modules, {"soundfile": fake_sf}), \
             mock.patch.object(voice_score, "load_session", return_value=fake_sess), \
             mock.patch.object(voice_score, "prepare_wave", return_value="WAVE"):
            self.assertEqual(voice_score.score(["a.wav", "b.wav"]), [4.24, 4.24])
            self.assertEqual(fake_sess.run.call_count, 2)
        bad_sess = mock.Mock(run=mock.Mock(return_value=[[float("nan")]]))
        with mock.patch.dict(sys.modules, {"soundfile": fake_sf}), \
             mock.patch.object(voice_score, "load_session", return_value=bad_sess), \
             mock.patch.object(voice_score, "prepare_wave", return_value="WAVE"):
            with self.assertRaises(ValueError):
                voice_score.score(["a.wav"])

    def test_prepare_wave_without_librosa_at_16k(self):
        if not HAS_NUMPY:
            self.skipTest("numpy not installed")
        sys.path.insert(0, str(ROOT / "engine"))
        import voice_score
        with mock.patch.dict(sys.modules, {"librosa": None}):
            wave = voice_score.prepare_wave(np.zeros((100, 2), dtype=np.float32), 16000)
        self.assertEqual(wave.shape, (1, voice_score.MIN_SAMPLES))

    def test_low_ram_subprocess_isolation_and_render_workers(self):
        if not HAS_NUMPY:
            self.skipTest("numpy not installed")
        sys.path.insert(0, str(ROOT / "engine"))
        import voice
        fake_res = mock.Mock(stdout="[4.1, 4.3]\n")
        with mock.patch.dict("os.environ", {"SCORER_PY": "", "VOICE_LOW_RAM": "1"}, clear=False), \
             mock.patch.object(voice.subprocess, "run", return_value=fake_res) as run_mock:
            scores = voice.natural(["a.wav", "b.wav"])
        self.assertEqual(scores, [4.1, 4.3])
        self.assertEqual(run_mock.call_args[0][0][0], sys.executable)
        self.assertTrue(run_mock.call_args[0][0][1].endswith("voice_score.py"))

        # Check render.js parses RENDER_WORKERS cleanly without launching Chromium
        src = (ROOT / "engine/render.js").read_text(encoding="utf-8")
        self.assertIn("process.env.RENDER_WORKERS", src)

    def test_cpu_whisper_pin_and_render_workers(self):
        voice_src = (ROOT / "engine/voice.py").read_text(encoding="utf-8")
        self.assertIn("device='cpu'", voice_src)
        self.assertIn("ears = WhisperModel('small.en', **ears_kw)", voice_src)
        render_src = (ROOT / "engine/render.js").read_text(encoding="utf-8")
        self.assertIn("process.env.RENDER_WORKERS", render_src)

    def test_voice_sharding_and_check_shard(self):
        sys.path.insert(0, str(ROOT / "engine"))
        import io
        import contextlib
        import voice
        self.assertEqual(voice.parse_shard("0/6"), (0, 6))
        self.assertEqual(voice.parse_shard("5/6"), (5, 6))
        for bad in ("6/6", "-1/6", "0/0", "abc", "1/2/3"):
            with self.assertRaises(ValueError):
                voice.parse_shard(bad)
        with tempfile.TemporaryDirectory() as d:
            ep = pathlib.Path(d)
            v = ep / "voice"
            v.mkdir()
            script = [{"text": f"Line {i}", "mood": "calm", "rate": 14, "gain": 0, "pause": 0.3, "pick": "flat"} for i in range(6)]
            (ep / "script.json").write_text(json.dumps(script), encoding="utf-8")
            # Mark line 0 complete and line 1 broken JSON
            (v / "00.wav").write_bytes(b"wav")
            (v / "00.json").write_text('{"words": [], "natural": 4.2, "ending": -30}', encoding="utf-8")
            (v / "01.wav").write_bytes(b"wav")
            (v / "01.json").write_text("{broken", encoding="utf-8")
            self.assertEqual(voice.missing_lines(str(ep), script, shard=(0, 3)), [3])
            self.assertEqual(voice.missing_lines(str(ep), script, shard=(1, 3)), [1, 4])
            self.assertEqual(voice.missing_lines(str(ep), script, shard=(2, 3)), [2, 5])
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = voice.main(str(ep), shard=(0, 3), check_shard=True)
            self.assertEqual(rc, 0)
            self.assertIn("missing=1", buf.getvalue())

    def test_voice_fast_helpers_and_sha_guard(self):
        sys.path.insert(0, str(ROOT / "engine"))
        import hashlib
        import io
        import urllib.error
        import urllib.request
        import voice_fast
        self.assertAlmostEqual(voice_fast.rate_to_speed(14), 1.0)
        self.assertLess(voice_fast.rate_to_speed(11), 1.0)
        self.assertGreater(voice_fast.rate_to_speed(15), 1.0)
        self.assertEqual(voice_fast.rate_to_speed(1), 0.85)
        self.assertEqual(voice_fast.rate_to_speed(99), 1.15)

        redir = voice_fast._SafeModelRedirect()
        req = urllib.request.Request(
            "https://github.com/thewh1teagle/kokoro-onnx/releases/download/x/y",
            headers={"Authorization": "Bearer secret", "Cookie": "c=1", "Proxy-Authorization": "Basic x"},
        )
        ok_req = redir.redirect_request(req, None, 302, "Found", {}, "https://objects.githubusercontent.com/file.onnx")
        lower_keys = {k.lower() for k, _ in ok_req.header_items()}
        self.assertNotIn("authorization", lower_keys)
        self.assertNotIn("cookie", lower_keys)
        self.assertNotIn("proxy-authorization", lower_keys)
        with self.assertRaises(urllib.error.HTTPError):
            redir.redirect_request(req, None, 302, "Found", {}, "https://evil.example.com/file.onnx")
        with self.assertRaises(urllib.error.HTTPError):
            redir.redirect_request(req, None, 302, "Found", {}, "http://objects.githubusercontent.com/file.onnx")

        with tempfile.TemporaryDirectory() as d:
            cache = pathlib.Path(d)
            bad_bytes = b"tampered-model"
            with mock.patch.object(voice_fast._opener, "open", side_effect=lambda *a, **kw: io.BytesIO(bad_bytes)):
                with self.assertRaises(SystemExit) as ctx:
                    voice_fast.ensure_models(cache)
            self.assertIn("SHA-256 mismatch", str(ctx.exception))
            self.assertEqual(list(cache.iterdir()), [])

            good_m, good_v = b"good-model", b"good-voices"
            m_sha = hashlib.sha256(good_m).hexdigest()
            v_sha = hashlib.sha256(good_v).hexdigest()
            def fake_open(request, timeout=180):
                return io.BytesIO(good_m if "kokoro-v1.0.onnx" in request.full_url else good_v)
            with mock.patch.object(voice_fast, "MODEL_SHA256", m_sha), \
                 mock.patch.object(voice_fast, "VOICES_SHA256", v_sha), \
                 mock.patch.object(voice_fast._opener, "open", side_effect=fake_open):
                mp, vp = voice_fast.ensure_models(cache)
            self.assertEqual(mp.read_bytes(), good_m)
            self.assertEqual(vp.read_bytes(), good_v)



class JsRuntime(unittest.TestCase):
    def test_stage_and_kit_guards(self):
        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const noop = () => {};
const ctx = () => ({
  canvas: null,
  save: noop, restore: noop, setTransform: noop, clearRect: noop, translate: noop,
  rotate: noop, scale: noop, fillRect: noop, beginPath: noop, closePath: noop,
  moveTo: noop, lineTo: noop, quadraticCurveTo: noop, bezierCurveTo: noop, arc: noop,
  ellipse: noop, roundRect: noop, fill: noop, stroke: noop, clip: noop, drawImage: noop,
  fillText: noop, rect: noop,
  createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }),
  putImageData: noop,
  createRadialGradient: () => ({ addColorStop: noop }),
  createLinearGradient: () => ({ addColorStop: noop }),
  createPattern: () => ({}),
  measureText: s => ({ width: String(s).length * 10 }),
  globalAlpha: 1, globalCompositeOperation: 'source-over', filter: 'none', fillStyle: '', strokeStyle: '',
});
const makeCanvas = (w, h) => { const c = { width: w, height: h, _c: ctx() }; c._c.canvas = c; c.getContext = () => c._c; return c; };
const sandbox = {
  console, Math, Array, Object, Number, String, JSON, Map, Set, Date,
  document: { createElement: () => makeCanvas(10, 10) },
  Path2D: function () { this.moveTo = noop; this.quadraticCurveTo = noop; this.closePath = noop; },
  WORDS: [{ start: 0, end: 2, words: [['Hello', 0, 0.5]] }],
  DURATION: 2,
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync('engine/stage.js', 'utf8'), sandbox);
vm.runInContext(fs.readFileSync('library/pieces.js', 'utf8'), sandbox);
vm.runInContext(fs.readFileSync('library/kit.js', 'utf8'), sandbox);
vm.runInContext('globalThis.T = { warm, Stage, tally, who, KINDS, LOOKS, at, ramp };', sandbox);
const T = sandbox.T;
assert.strictEqual(T.warm('#fff'), '#ffffff');
assert.strictEqual(T.warm('#000000'), '#000000');
const st = new T.Stage(ctx());
st.begin(0, '#000000');
T.tally(st, 100, 100, { mood: 'unknown_mood', mood2: 'also_unknown' });
assert.strictEqual(typeof T.who('constructor', 0), 'function');
T.KINDS.compare(st, 0.5, 0, 2, { seed: 0, place: 'burst', left: { value: '0', label: 'a', size: 0, at: [0, ''] }, right: { value: '0', label: 'b', size: 0, at: [0, ''] } }, T.LOOKS[0]);
const alphas = [], rec = ctx();
Object.defineProperty(rec, 'globalAlpha', { set(v) { alphas.push(v); }, get() { return 1; } });
// A row fading in from .2s to .45s must be a quarter of the way in at .2625s (the old inverted ramp gave .75).
const rw = Math.max(0.2, (T.at([0, '']) ?? 0) - 0.1), want = T.ramp(rw + 0.0625, rw, rw + 0.25);
const sr = new T.Stage(rec);
sr.begin(rw + 0.0625, '#000000');
assert(want > 0 && want < 0.5, 'ramp should rise: ' + want);
T.KINDS.screen(sr, rw + 0.0625, 0, 2, { seed: 0, place: 'room', title: 'Mail', rows: [{ text: 'Row', at: [0, ''] }] }, T.LOOKS[0]);
assert(alphas.some(v => Math.abs(v - want) < 1e-9), 'screen row fade should progress forward: ' + alphas);
console.log('js ok');
"""
        r = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("js ok", r.stdout)


if __name__ == "__main__":
    unittest.main()
