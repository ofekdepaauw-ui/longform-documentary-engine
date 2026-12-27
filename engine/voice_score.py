"""python engine/voice_score.py a.wav b.wav: how natural each recording sounds, 1 to 5, as JSON (UTMOS, MIT licence, free, runs locally).
Needs its own Python with torch 2.6, librosa and soundfile, because newer torch can't open this model. voice.py calls it through SCORER_PY."""
import json, os, sys, zipfile
import librosa, numpy as np, soundfile, torch
from huggingface_hub import hf_hub_download
cpu = os.path.expanduser('~/.cache/utmos_cpu.jit')
if not os.path.exists(cpu):   # the published file is fixed to a graphics card: same model, pointed at the CPU
    with zipfile.ZipFile(hf_hub_download('balacoon/utmos', 'utmos.jit')) as a, zipfile.ZipFile(cpu + '.part', 'w') as b:
        for i in a.infolist():
            if '.debug_pkl' in i.filename: continue
            d = a.read(i); b.writestr(i.filename, d.replace(b'"cuda:0"', b'"cpu"').replace(b'"cuda"', b'"cpu"') if i.filename.endswith('.py') else d)
    os.replace(cpu + '.part', cpu)
model, out = torch.jit.load(cpu, map_location='cpu'), []
for f in sys.argv[1:]:
    x, sr = soundfile.read(f, dtype='float32'); x = librosa.resample(x, orig_sr=sr, target_sr=16000); x = x / max(1e-6, abs(x).max()) * .8
    with torch.no_grad(): out.append(round(model(torch.tensor((x * 32767).astype(np.int16))[None]).item(), 2))
print(json.dumps(out))
