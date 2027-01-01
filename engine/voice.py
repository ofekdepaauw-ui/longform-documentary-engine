"""python engine/voice.py episodes/<id> [line numbers]: Jett reads script.json, one line at a time, each with its own feeling.
The model (ZONOS3-Mini) has no emotion setting: we direct speed, punctuation, loudness and pause, record several takes and choose.
A take is thrown away when Whisper hears other words or when it stops while the voice is still loud (cut off).
Of the clean ones, only those close to the most natural score stay (voice_score.py), then the liveliest or the calmest wins ("pick": wide / flat).
No pitch effects: on 27 Dec they made 13 of 14 test takes sound less natural (up to 0.65 of 5) and the owner heard it.
Writes voice/voice.wav, voice/lines.json (word times plus the loudness curve that moves Tally's mouth), voice/report.txt and voice/voice.sha."""
import argparse, difflib, gc, hashlib, json, os, re, shutil, subprocess, sys, time
try: import numpy as np
except ImportError: np = None   # allows --check-shard on bare Python before installing audio deps
SR, ROOT = 44100, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
norm = lambda w: re.sub(r'[^a-z0-9.]', '', w.lower()).strip('.')

UNITS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS = {w: 10 * i for i, w in enumerate('- - twenty thirty forty fifty sixty seventy eighty ninety'.split())}; ORD = {'first': 'one', 'second': 'two', 'third': 'three', 'fifth': 'five', 'eighth': 'eight', 'ninth': 'nine', 'twelfth': 'twelve'}
def plain(words):
    """One spelling for both sides: Whisper writes $100 million where Jett says a hundred million dollars."""
    out, n, last = [], None, 0          # n = number being built, last = size of its last part
    def flush():
        nonlocal n, last
        if n is not None: out.append(str(n))
        n, last = None, 0
    for w in re.sub(r'(?<=\d),(?=\d)', '', ' '.join(words).lower()).replace('-', ' ').replace('.', ' ').split():
        w = re.sub(r'[^a-z0-9]', '', w); w = re.sub(r'(?<=\d)(st|nd|rd|th)$', '', w); o = ORD.get(w) or (w[:-2] if w.endswith('th') and w[:-2] in UNITS else w)
        v = UNITS.get(o, TENS.get(o))
        if v is not None:
            if n is not None and last > v and (last >= 100 or last >= 20 and v < 10): n += v
            else: flush(); n = v
            last = v or 1
        elif w == 'hundred': n, last = (n or 1) * 100, 100
        elif w == 'thousand': n, last = (n or 1) * 1000, 1000
        elif w == 'and' and last >= 100: continue
        elif w in ('dollars', 'dollar', 'euros', 'euro', 'pounds', 'pound', 'percent', 'a', 'point'): flush()
        elif w: flush(); out.append(w)
    flush(); return ''.join(out)
for _a, _b in (('Eleven months', '11 months.'), ('a hundred million dollars', '$100 million'), ('In twenty twenty two it', 'In 2022, it'), ('October thirty-first, two thousand and one', 'October 31st, 2001'), ('one hundred and ten million euros', '€110 million'),
               ('three hundred and fifty', '350'), ('nineteen ninety-nine', '1999'), ('one point nine billion euros', '€1.9 billion'), ('eighty-five thousand people', '85,000 people'), ('about eighty percent', 'about 80%')): assert plain(_a.split()) == plain(_b.split()), (_a, plain(_a.split()), plain(_b.split()))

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

def tail(x):
    """How loud the last 30 ms are, in dB against the loud parts. Near 0 = the model stopped mid-sound."""
    if len(x) < 441 * 3: return 0.0
    f = x[:len(x) // 441 * 441].reshape(-1, 441); d = 20 * np.log10(np.sqrt((f ** 2).mean(1)) + 1e-7); return float(d[-3:].max() - np.percentile(d, 95))
if np is not None:
    _v = np.sin(np.arange(SR) * .05); assert tail(_v) > -5 and tail(_v * np.clip(1.5 - np.arange(SR) / SR * 1.6, 0, 1)) < -25

def trim(x):
    """Cut silence only: from 40 ms before the first sound to 150 ms after the last one, with soft edges."""
    if len(x) == 0: return x
    e = np.sqrt(np.convolve(x ** 2, np.ones(441) / 441, 'same'))
    if e.max() == 0: return x
    on = np.where(e > e.max() * .004)[0]
    x = x[max(0, on[0] - 1764):on[-1] + 6615].copy()
    f_in, f_out = min(220, len(x)), min(1323, len(x))
    if f_in > 0: x[:f_in] *= np.linspace(0, 1, f_in)
    if f_out > 0: x[-f_out:] *= np.linspace(1, 0, f_out)
    return x

def natural(files):
    py = os.environ.get('SCORER_PY') or (sys.executable if os.environ.get('VOICE_LOW_RAM') == '1' else '')
    if py:
        return json.loads(subprocess.run([py, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'voice_score.py'), *files], capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
    try: from voice_score import score
    except ImportError: from engine.voice_score import score
    return score(files)

def _write_text(path, text):
    part = f'{path}.part'
    with open(part, 'w', encoding='utf-8') as f: f.write(text)
    os.replace(part, path)

def _valid_json(path):
    try:
        with open(path, encoding='utf-8') as f: json.load(f)
        return True
    except (OSError, ValueError):
        return False

def _script_sha(ep):
    h = hashlib.sha1(usedforsecurity=False)
    with open(f'{ep}/script.json', 'rb') as f:
        while b := f.read(1 << 20): h.update(b)
    return h.hexdigest()

def parse_shard(spec):
    if not spec: return None
    parts = str(spec).strip().split('/')
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError(f'Invalid shard {spec!r}; expected K/N (for example 0/6)')
    k, n = int(parts[0]), int(parts[1])
    if n < 1 or k < 0 or k >= n:
        raise ValueError(f'Invalid shard {spec!r}; require 0 <= K < N')
    return k, n

def missing_lines(ep, script, shard=None, only=None):
    out = f'{ep}/voice'
    only_set = set(only) if only else None
    todo = []
    for i in range(len(script)):
        if only_set is not None:
            if i not in only_set: continue
        else:
            if shard is not None and i % shard[1] != shard[0]: continue
            if os.path.exists(f'{out}/{i:02}.wav') and _valid_json(f'{out}/{i:02}.json'): continue
        todo.append(i)
    return todo

def _copy_to_shard_out(out, i, shard_out):
    if not shard_out: return
    os.makedirs(shard_out, exist_ok=True)
    for ext in ('wav', 'json'):
        shutil.copy2(f'{out}/{i:02}.{ext}', os.path.join(shard_out, f'{i:02}.{ext}'))

def stitch(ep, script=None):
    """Join finished NN.wav + NN.json lines into voice.wav, lines.json, report.txt and voice.sha without loading TTS models."""
    import soundfile
    if script is None:
        with open(f'{ep}/script.json', encoding='utf-8') as f: script = json.load(f)
    out = f'{ep}/voice'
    missing = missing_lines(ep, script)
    if missing: sys.exit('still to record: ' + ' '.join(map(str, missing)))
    t, track, lines, report = .4, [np.zeros(int(.4 * SR))], [], []
    for i, L in enumerate(script):
        x, _ = soundfile.read(f'{out}/{i:02}.wav'); d = len(x) / SR
        with open(f'{out}/{i:02}.json', encoding='utf-8') as f: info = json.load(f)
        h = info['words']; report.append(f"{i:02} {L['mood']:9} natural {info['natural']:.2f}  ending {info['ending']} dB  {L['text']}"); hop = SR // 30
        e = np.array([np.sqrt((x[k:k + hop] ** 2).mean()) for k in range(0, len(x), hop)]); p92 = float(np.percentile(e, 92)) if len(e) else 0.0; e = np.clip(e / p92, 0, 1) if p92 > 0 else np.zeros_like(e)
        lines.append({'start': round(t, 3), 'end': round(t + d, 3), 'mood': L['mood'], 'words': [[w, round(a + t, 3), round(b + t, 3)] for w, a, b in align(L['text'].split(), h, d)], 'env': [round(float(v), 2) for v in e]})
        track += [x * 10 ** (L['gain'] / 20), np.zeros(int(L['pause'] * SR))]; t += (len(x) + int(L['pause'] * SR)) / SR
    soundfile.write(f'{out}/voice.wav', np.concatenate(track).astype(np.float32), SR, subtype='FLOAT')
    _write_text(f'{out}/lines.json', json.dumps(lines))
    _write_text(f'{out}/report.txt', '\n'.join(report) + '\n')
    _write_text(f'{out}/voice.sha', _script_sha(ep) + '\n')
    print('\n'.join(report), f'\n{t:.1f}s', flush=True)

def main(ep, only=None, *, shard=None, no_stitch=False, stitch_only=False, check_shard=False, shard_out=None):
    with open(f'{ep}/script.json', encoding='utf-8') as f: script = json.load(f)
    out = f'{ep}/voice'; os.makedirs(out, exist_ok=True)
    if check_shard:
        todo = missing_lines(ep, script, shard=shard)
        print(f'missing={len(todo)}', flush=True)
        return 0
    if stitch_only:
        stitch(ep, script)
        return 0
    todo = missing_lines(ep, script, shard=shard, only=only)
    if not todo:
        if no_stitch:
            print('voice: 0 lines to record in this shard', flush=True)
            return 0
        stitch(ep, script)
        return 0

    import librosa, parselmouth, soundfile, torch
    from faster_whisper import WhisperModel
    from transformers import AutoProcessor, Zonos3MiniForConditionalGeneration
    takes = max(1, min(4, int(os.environ.get('VOICE_TAKES') or 4)))
    max_tries = max(takes, min(10, int(os.environ.get('VOICE_MAX_TRIES') or max(6, takes * 3))))
    beam = max(1, min(5, int(os.environ.get('VOICE_BEAM') or (1 if os.environ.get('CI') else 5))))
    max_minutes = float(os.environ.get('VOICE_MAX_MINUTES') or 0)
    print(f'voice: recording {len(todo)} line(s) (takes={takes}, max_tries={max_tries}, beam={beam}' + (f', max_minutes={max_minutes:g}' if max_minutes > 0 else '') + ')', flush=True)

    jett = dict(pretrained_model_name_or_path='Zyphra/ZONOS3-Mini', revision='8843977b1f3340c2bd8d7082692809ad5189e33c')   # exact versions, so a changed or hijacked upload is never loaded
    proc = AutoProcessor.from_pretrained(**jett); model = Zonos3MiniForConditionalGeneration.from_pretrained(**jett).eval()
    low_ram = os.environ.get('VOICE_LOW_RAM') == '1'
    if low_ram:
        try:
            torch.set_num_threads(max(1, min(4, int(os.environ.get('VOICE_THREADS') or 2))))
        except (ValueError, RuntimeError):
            pass
    with open(f'{ROOT}/library/voice/jett.json', encoding='utf-8') as f: who = torch.tensor(json.load(f)['jett'])[None]
    ears_kw = dict(device='cpu', compute_type='int8', revision='d1d751a5f8271d482d14ca55d9e2deeebbae577f')
    if low_ram:
        try:
            ears_kw['cpu_threads'] = max(1, min(4, int(os.environ.get('VOICE_THREADS') or 2)))
        except ValueError:
            pass
    ears = WhisperModel('small.en', **ears_kw)
    f0 = lambda x: (lambda f: f[f > 0])(parselmouth.Sound(x.astype(float), SR).to_pitch(pitch_floor=60, pitch_ceiling=500).selected_array['frequency'])
    def take(L, seed):
        torch.manual_seed(seed); say = re.sub(r'!$', '!! —', L.get('say', L['text']))
        q = proc.apply_chat_template([{'role': 'user', 'content': [{'type': 'audio'}, {'type': 'text', 'text': say}]}], tokenize=True, return_dict=True, language='en', speaker_embeddings=who, condition_values={'speaking_rate': L['rate'], 'loudness': -17, 'fmax': 20500})
        with torch.no_grad(): o = model.generate(**q, return_dict_in_generate=True)
        audio = proc.decode(o.audio_sequences, input_ids=o.sequences)[0].float().numpy().flatten()
        del o, q
        return audio
    def hear(x):
        segs, _ = ears.transcribe(librosa.resample(x, orig_sr=SR, target_sr=16000), word_timestamps=True, beam_size=beam)
        return [[w.word.strip(), w.start, w.end] for s in segs for w in s.words]
    CARRY = ' And after that, everything was quiet.'
    def first_part(raw):
        """Two-word lines get clipped by the model, so they are said with a second sentence; this cuts it off in the silence between."""
        h = hear(raw); j = next((k for k in range(1, len(h) - 1) if norm(h[k][0]) == 'and' and norm(h[k + 1][0]) == 'after'), None)
        if j is None: return raw
        lo, hi = max(0, min(len(raw), int(max(0, h[j - 1][2] - .15) * SR))), max(0, min(len(raw), int((h[j][1] + .1) * SR)))
        if hi - lo < 1764: return raw
        e = np.convolve(raw[lo:hi] ** 2, np.ones(1764) / 1764, 'same'); return raw[:lo + int(e.argmin())]

    t0, done_n = time.monotonic(), 0
    for pos, i in enumerate(todo):
        if max_minutes > 0 and (time.monotonic() - t0) >= max_minutes * 60:
            print(f'voice checkpoint: reached {max_minutes:g}m time budget; {done_n}/{len(todo)} shard lines saved', flush=True)
            break
        L = script[i]
        print(f'=== line {i}/{len(script) - 1} ({pos + 1}/{len(todo)} in shard) ===', flush=True)
        clean = []
        for seed in range(max_tries):
            short = len(L['text'].split()) < 7; raw = take({**L, 'say': L.get('say', L['text']) + CARRY} if short else L, 100 * i + seed + 50 * bool(only)); raw = first_part(raw) if short else raw; end = tail(raw); x = trim(raw); h = hear(x)
            match = max(difflib.SequenceMatcher(None, plain([w[0] for w in h]), plain(v), False).ratio() for v in (L['text'].split(), L.get('say', L['text']).split()))
            f = f0(x); width = float(np.std(np.log2(f)) * 12) if len(f) > 5 else 0; ok = match > .93 and end < -25
            print(f'line {i} take {seed}: match {match:.2f}, ending {end:.0f} dB, melody {width:.1f}, {len(x) / SR:.1f}s', '' if ok else 'REJECTED', flush=True)
            if ok: clean.append((width, x, h, end)); soundfile.write(f'{out}/try{i:02}_{len(clean) - 1}.wav', x, SR, subtype='FLOAT')
            if len(clean) == takes: break
        if not clean: print(f'line {i}: FAILED, {max_tries} takes and none clean. Slow it down or reword it.', flush=True); continue
        tries = [f'{out}/try{i:02}_{k}.wav' for k in range(len(clean))]; marks = natural(tries); [os.remove(p) for p in tries]
        near = [k for k in range(len(clean)) if marks[k] >= max(marks) - .15]; k = (max if L['pick'] == 'wide' else min)(near, key=lambda k: clean[k][0]); _, x, h, end = clean[k]
        soundfile.write(f'{out}/{i:02}.wav', (x / max(1e-6, np.sqrt((x ** 2).mean())) * .07).astype(np.float32), SR, subtype='FLOAT')
        _write_text(f'{out}/{i:02}.json', json.dumps({'words': h, 'natural': marks[k], 'ending': round(end)}))
        _copy_to_shard_out(out, i, shard_out)
        done_n += 1
        print(f'line {i}: naturalness {marks}, kept {marks[k]}', flush=True)
        if low_ram:
            clean.clear()
            gc.collect()
    if no_stitch:
        print(f'voice shard done: {done_n}/{len(todo)} lines recorded', flush=True)
        return 0
    stitch(ep, script)
    return 0

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Record Jett narration lines for script.json')
    parser.add_argument('ep')
    parser.add_argument('only', nargs='*', type=int)
    parser.add_argument('--shard', default='')
    parser.add_argument('--no-stitch', action='store_true')
    parser.add_argument('--stitch-only', action='store_true')
    parser.add_argument('--check-shard', action='store_true')
    parser.add_argument('--shard-out', default='')
    opts = parser.parse_args()
    shard_val = parse_shard(opts.shard) if opts.shard else None
    raise SystemExit(main(
        opts.ep.rstrip('/'),
        opts.only or None,
        shard=shard_val,
        no_stitch=opts.no_stitch,
        stitch_only=opts.stitch_only,
        check_shard=opts.check_shard,
        shard_out=opts.shard_out or None,
    ))
