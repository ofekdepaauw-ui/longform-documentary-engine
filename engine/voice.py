"""python engine/voice.py episodes/<id>: Jett reads script.json, one line at a time, each with its own feeling.
The model (ZONOS3-Mini) has no emotion setting. Per line we direct speed, pitch, melody, loudness and pause, record several takes,
drop any that Whisper hears wrongly, and keep the most lively or the most restrained one ("pick": wide / flat).
Writes voice/voice.wav and voice/lines.json (word times plus the loudness curve that moves Tally's mouth)."""
import difflib, json, os, re, sys
import numpy as np
SR, ROOT = 44100, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
norm = lambda w: re.sub(r'[^a-z0-9.]', '', w.lower()).strip('.')

def align(words, heard, dur):
    """Times for the script's words from what Whisper heard; words it wrote differently share the gap between their neighbours."""
    a, b, t = [norm(w) for w in words], [norm(w[0]) for w in heard], [None] * len(words)
    for i, j, n in difflib.SequenceMatcher(None, a, b, False).get_matching_blocks():
        for k in range(n): t[i + k] = (heard[j + k][1], heard[j + k][2])
    i = 0
    while i < len(t):
        if t[i]: i += 1; continue
        j = i
        while j < len(t) and not t[j]: j += 1
        lo, hi = t[i - 1][1] if i else 0, t[j][0] if j < len(t) else dur
        for k in range(i, j): t[k] = (lo + (hi - lo) * (k - i) / (j - i), lo + (hi - lo) * (k - i + 1) / (j - i))
        i = j
    return [[w, round(x[0], 3), round(x[1], 3)] for w, x in zip(words, t)]
assert align(['a', '61', 'b'], [['A', 0, 1], ['sixty', 1, 2], ['one', 2, 3], ['b.', 3, 4]], 4)[1] == ['61', 1, 3]

def trim(x):
    e = np.sqrt(np.convolve(x ** 2, np.ones(441) / 441, 'same')); on = np.where(e > e.max() * .02)[0]
    return x[max(0, on[0] - 1300):on[-1] + 3000]

def main(ep, only=None):
    import librosa, parselmouth, soundfile, torch
    from parselmouth.praat import call
    from faster_whisper import WhisperModel
    from transformers import AutoProcessor, Zonos3MiniForConditionalGeneration
    script = json.load(open(f'{ep}/script.json')); out = f'{ep}/voice'; os.makedirs(out, exist_ok=True)
    proc = AutoProcessor.from_pretrained('Zyphra/ZONOS3-Mini'); model = Zonos3MiniForConditionalGeneration.from_pretrained('Zyphra/ZONOS3-Mini').eval()
    who = torch.tensor(json.load(open(f'{ROOT}/library/voice/jett.json'))['jett'])[None]; ears = WhisperModel('small.en', compute_type='int8')
    f0 = lambda x: (lambda f: f[f > 0])(parselmouth.Sound(x.astype(float), SR).to_pitch(pitch_floor=60, pitch_ceiling=500).selected_array['frequency'])
    def take(L, seed):
        torch.manual_seed(seed); say = re.sub(r'!$', '!! —', L.get('say', L['text']))
        q = proc.apply_chat_template([{'role': 'user', 'content': [{'type': 'audio'}, {'type': 'text', 'text': say}]}], tokenize=True, return_dict=True, language='en', speaker_embeddings=who, condition_values={'speaking_rate': L['rate'], 'loudness': -17, 'fmax': 20500})
        with torch.no_grad(): o = model.generate(**q, return_dict_in_generate=True)
        return trim(proc.decode(o.audio_sequences, input_ids=o.sequences)[0].float().numpy().flatten())
    def hear(x):
        segs, _ = ears.transcribe(librosa.resample(x, orig_sr=SR, target_sr=16000), word_timestamps=True, beam_size=5)
        return [[w.word.strip(), w.start, w.end] for s in segs for w in s.words]
    for i, L in enumerate(script):
        if only and i not in only or not only and os.path.exists(f'{out}/{i:02}.wav'): continue
        best = None
        for seed in range(4):
            x = take(L, 100 * i + seed + 7 * bool(only)); h = hear(x)
            plain = lambda s: norm(''.join(s)).replace('.', '')
            match = max(difflib.SequenceMatcher(None, plain([w[0] for w in h]), plain(v), False).ratio() for v in (L['text'].split(), L.get('say', L['text']).split()))
            f = f0(x); width = float(np.std(np.log2(f)) * 12) if len(f) > 5 else 0
            score = (match > .93, match > .8, width if L['pick'] == 'wide' else -width); print(i, seed, f'match {match:.2f} melody {width:.1f} {len(x) / SR:.1f}s', ' '.join(w[0] for w in h), flush=True)
            if not best or score > best[0]: best = (score, x, h, match)
        x, h = best[1], best[2]; mid = float(np.median(f0(x)))
        y = call(parselmouth.Sound(x.astype(float), SR), 'Change gender', 60, 500, 1.0, mid * L['pitch'], L['melody'], 1.0).values[0]; y = np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]
        soundfile.write(f'{out}/{i:02}.wav', (y / max(1e-6, np.sqrt((y ** 2).mean())) * .07).astype(np.float32), SR, subtype='FLOAT'); json.dump(h, open(f'{out}/{i:02}.json', 'w'))
        if best[3] <= .8: print(f'CHECK line {i}: no clean take')
    t, track, lines = .4, [np.zeros(int(.4 * SR))], []
    for i, L in enumerate(script):
        x, _ = soundfile.read(f'{out}/{i:02}.wav'); d = len(x) / SR; h = json.load(open(f'{out}/{i:02}.json')); hop = SR // 30
        e = np.array([np.sqrt((x[k:k + hop] ** 2).mean()) for k in range(0, len(x), hop)]); e = np.clip(e / np.percentile(e, 92), 0, 1)
        lines.append({'start': round(t, 3), 'end': round(t + d, 3), 'mood': L['mood'], 'words': [[w, round(a + t, 3), round(b + t, 3)] for w, a, b in align(L['text'].split(), h, d)], 'env': [round(float(v), 2) for v in e]})
        track += [x * 10 ** (L['gain'] / 20), np.zeros(int(L['pause'] * SR))]; t += (len(x) + int(L['pause'] * SR)) / SR
    soundfile.write(f'{out}/voice.wav', np.concatenate(track).astype(np.float32), SR, subtype='FLOAT'); json.dump(lines, open(f'{out}/lines.json', 'w')); print(f'{t:.1f}s')

if __name__ == '__main__': main(sys.argv[1].rstrip('/'), [int(a) for a in sys.argv[2:]])
