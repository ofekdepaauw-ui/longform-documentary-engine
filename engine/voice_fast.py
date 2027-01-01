"""Optional fast CPU narrator using Kokoro-82M ONNX (Apache 2.0, ~2-3 min per 10-min video).

Downloads pinned model files from thewh1teagle/kokoro-onnx release model-files-v1.0 and
verifies exact SHA-256 digests before moving them into ~/.cache/kokoro-onnx.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from fractions import Fraction
from pathlib import Path

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
MODEL_SHA256 = "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5"
VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"
VOICES_SHA256 = "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"
DEFAULT_VOICE = "am_michael"
ALLOWED_REDIRECT_SUFFIXES = (".github.com", ".githubusercontent.com", ".amazonaws.com")


class _SafeModelRedirect(urllib.request.HTTPRedirectHandler):
    """Allow HTTPS redirects only to trusted hosts and strip credential headers."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlsplit(newurl)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not any(host.endswith(s) or host == s.lstrip(".") for s in ALLOWED_REDIRECT_SUFFIXES):
            raise urllib.error.HTTPError(newurl, code, f"Refused redirect to untrusted host: {host}", headers, fp)
        clean_headers = {
            k: v for k, v in req.header_items()
            if k.lower() not in ("authorization", "cookie", "proxy-authorization")
        }
        return urllib.request.Request(newurl, headers=clean_headers, method="GET")


_opener = urllib.request.build_opener(_SafeModelRedirect)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def ensure_models(cache_dir: Path | None = None) -> tuple[Path, Path]:
    """Ensure pinned Kokoro ONNX model and voice pack exist with verified SHA-256."""
    dest = (cache_dir or (Path.home() / ".cache" / "kokoro-onnx")).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    results: list[Path] = []
    for fname, url, expected_sha in (
        ("kokoro-v1.0.onnx", MODEL_URL, MODEL_SHA256),
        ("voices-v1.0.bin", VOICES_URL, VOICES_SHA256),
    ):
        target = dest / fname
        if target.is_file() and not target.is_symlink() and _sha256(target) == expected_sha:
            results.append(target)
            continue
        tmp = dest / f".{fname}.part"
        print(f"Downloading {fname}...", flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": "DocumentaryStudio/1.3"})
        try:
            with _opener.open(req, timeout=180) as resp, open(tmp, "wb") as out_fh:
                shutil.copyfileobj(resp, out_fh, length=1 << 20)
            got = _sha256(tmp)
            if got != expected_sha:
                tmp.unlink(missing_ok=True)
                sys.exit(f"{fname} SHA-256 mismatch (got {got}, expected {expected_sha}); refused.")
            os.replace(tmp, target)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
        results.append(target)
    return results[0], results[1]


def rate_to_speed(rate: float | int) -> float:
    """Map lines.py speaking rate (11..15, center 14) to Kokoro speed multiplier."""
    try:
        r = float(rate)
    except (TypeError, ValueError):
        r = 14.0
    return round(max(0.85, min(1.15, 1.0 + (r - 14.0) * 0.035)), 3)


def _copy_to_shard_out(out: str, i: int, shard_out: str | None) -> None:
    if not shard_out:
        return
    os.makedirs(shard_out, exist_ok=True)
    for ext in ("wav", "json"):
        shutil.copy2(f"{out}/{i:02}.{ext}", os.path.join(shard_out, f"{i:02}.{ext}"))


def main(
    ep: str,
    only: list[int] | None = None,
    *,
    no_stitch: bool = False,
    check_shard: bool = False,
    shard_out: str | None = None,
) -> int:
    engine_dir = str(Path(__file__).resolve().parent)
    if engine_dir not in sys.path:
        sys.path.insert(0, engine_dir)
    import voice as voice_mod

    with open(f"{ep}/script.json", encoding="utf-8") as f:
        script = json.load(f)
    out = f"{ep}/voice"
    os.makedirs(out, exist_ok=True)

    if check_shard:
        todo = voice_mod.missing_lines(ep, script, only=only)
        print(f"missing={len(todo)}", flush=True)
        return 0

    todo = voice_mod.missing_lines(ep, script, only=only)
    if not todo:
        if no_stitch:
            print("fast voice: 0 lines to record", flush=True)
            return 0
        voice_mod.stitch(ep, script)
        return 0

    import numpy as np
    import soundfile
    from faster_whisper import WhisperModel
    from kokoro_onnx import Kokoro
    from scipy.signal import resample_poly

    model_path, voices_path = ensure_models()
    voice_name = (os.environ.get("FAST_VOICE_NAME") or DEFAULT_VOICE).strip() or DEFAULT_VOICE
    if not re.fullmatch(r"[a-z0-9_]+", voice_name):
        sys.exit(f"Invalid FAST_VOICE_NAME: {voice_name!r}")

    kokoro = Kokoro(str(model_path), str(voices_path))
    ears = WhisperModel("small.en", device="cpu", compute_type="int8", revision="d1d751a5f8271d482d14ca55d9e2deeebbae577f")
    score_fast = os.environ.get("VOICE_SCORE_FAST") == "1"

    def _resample(arr, src_sr: int, dst_sr: int):
        if src_sr == dst_sr:
            return arr.astype(np.float32)
        if src_sr == 24000 and dst_sr == 44100:
            return resample_poly(arr, 147, 80).astype(np.float32)
        frac = Fraction(dst_sr, src_sr).limit_denominator(500)
        return resample_poly(arr, frac.numerator, frac.denominator).astype(np.float32)

    for pos, i in enumerate(todo):
        L = script[i]
        say = L.get("say", L["text"])
        spd = rate_to_speed(L.get("rate", 14))
        samples, sr = kokoro.create(say, voice=voice_name, speed=spd, lang="en-us")
        raw = _resample(np.asarray(samples, dtype=np.float32).reshape(-1), int(sr), voice_mod.SR)
        end = voice_mod.tail(raw)
        x = voice_mod.trim(raw)
        wav16 = _resample(x, voice_mod.SR, 16000)
        segs, _ = ears.transcribe(wav16, word_timestamps=True, beam_size=1)
        heard = [[w.word.strip(), w.start, w.end] for s in segs for w in s.words]
        wav_path = f"{out}/{i:02}.wav"
        normed = (x / max(1e-6, float(np.sqrt((x ** 2).mean()))) * 0.07).astype(np.float32)
        soundfile.write(wav_path, normed, voice_mod.SR, subtype="FLOAT")
        nat = float(voice_mod.natural([wav_path])[0]) if score_fast else 4.5
        voice_mod._write_text(
            f"{out}/{i:02}.json",
            json.dumps({"words": heard, "natural": round(nat, 2), "ending": round(end)}),
        )
        _copy_to_shard_out(out, i, shard_out)
        print(f"fast voice line {pos + 1}/{len(todo)} (#{i}): {len(x) / voice_mod.SR:.1f}s (speed={spd}, ending={end:.0f} dB)", flush=True)

    if no_stitch:
        print(f"fast voice shard done: {len(todo)} lines recorded", flush=True)
        return 0
    voice_mod.stitch(ep, script)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Record fast CPU narration via Kokoro-82M ONNX")
    parser.add_argument("ep")
    parser.add_argument("only", nargs="*", type=int)
    parser.add_argument("--no-stitch", action="store_true")
    parser.add_argument("--check-shard", action="store_true")
    parser.add_argument("--shard-out", default="")
    opts = parser.parse_args()
    raise SystemExit(main(
        opts.ep.rstrip("/"),
        opts.only or None,
        no_stitch=opts.no_stitch,
        check_shard=opts.check_shard,
        shard_out=opts.shard_out or None,
    ))
