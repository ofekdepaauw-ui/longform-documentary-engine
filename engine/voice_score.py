"""python engine/voice_score.py a.wav b.wav: how natural each recording sounds, 1 to 5, as JSON (UTMOS22 ONNX, MIT licence, free, runs locally).
Uses onnxruntime inside ~/jett (no separate torch 2.6 venv needed). voice.py calls score() directly or through SCORER_PY if set."""
import hashlib, json, math, sys

REPO = 'OpenVoiceOS-Model-Exports/utmos-onnx'
FILE = 'utmos22_strong.onnx'
REV = 'ff41b8f440cb12ecda18261f9ff7326d058275ce'
SHA256 = 'ece7ddb0999d0f12ffe8d7586b3618b8b6fa89269b5152288e4440d686409f69'
SR, MIN_SAMPLES = 16000, 400
_session = None


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def load_session():
    global _session
    if _session is not None:
        return _session
    import onnxruntime as ort
    from huggingface_hub import hf_hub_download
    got = hf_hub_download(REPO, FILE, revision=REV)
    if _sha256(got) != SHA256:
        sys.exit('utmos22_strong.onnx is not the file this project knows; not opened')
    _session = ort.InferenceSession(got, providers=['CPUExecutionProvider'])
    return _session


def prepare_wave(x, sr):
    import numpy as np
    x = np.asarray(x, dtype=np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    x = x.reshape(-1)
    if x.size == 0:
        raise ValueError('cannot score empty audio')
    if sr != SR:
        import librosa
        x = librosa.resample(x, orig_sr=sr, target_sr=SR)
    x = x / max(1e-6, float(abs(x).max())) * 0.8
    if x.size < MIN_SAMPLES:
        x = np.pad(x, (0, MIN_SAMPLES - x.size))
    return x.astype(np.float32)[None, :]


def score(files):
    import soundfile
    sess, out = load_session(), []
    for f in files:
        x, sr = soundfile.read(f, dtype='float32')
        wave = prepare_wave(x, sr)
        raw = sess.run(['mos'], {'wave': wave})[0]
        mos = float(raw.reshape(-1)[0]) if hasattr(raw, 'reshape') else float(raw[0])
        if not math.isfinite(mos):
            raise ValueError(f'UTMOS produced a non-finite score for {f}')
        out.append(round(mos, 2))
    return out


def main(files):
    print(json.dumps(score(files)))


if __name__ == '__main__':
    main(sys.argv[1:])
