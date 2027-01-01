"""python engine/mix.py episodes/<id>: voice + music + effects from sound.json, laid under picture.mp4 -> sample.mp4, plus credits.txt.
Music and beds dip while Jett talks. The result is set to YouTube's level (-14 LUFS)."""
import json, math, os, re, subprocess, sys
try: import numpy as np
except ImportError: np = None
SR, ROOT = 44100, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
def load(p, ch=2):
    if np is None: raise ImportError('numpy is required; run: bash setup.sh film')
    return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', str(ch), '-ar', str(SR), '-'], capture_output=True, check=True).stdout, '<f4').reshape(-1, ch)
db = lambda v: 10 ** (v / 20)

def when(lines, spec):
    i, w, off = spec; L = lines[i]
    if w is None: return max(0, L['start'] + off)
    if w == '!end': return max(0, L['end'] + off)
    hit = [x[1] for x in L['words'] if re.sub(r'^["“\'‘(]+', '', x[0].lower()).startswith(w.lower())]
    if not hit: raise SystemExit(f'sound.json: line {i} has no word "{w}"')
    return max(0, hit[0] + off)
assert when([{'start': 1, 'end': 3, 'words': [['Bank.', 2, 3]]}], [0, 'bank', -.5]) == 1.5

def parse_loudnorm(stderr):
    matches = re.findall(r'\{[^{}]*"input_i"[^{}]*\}', stderr, re.DOTALL)
    if not matches:
        tail = '\n'.join(stderr.splitlines()[-10:])
        raise SystemExit(f'loudnorm did not report measurements\n{tail}')
    m = json.loads(matches[-1])
    if not math.isfinite(float(m['input_i'])):
        raise SystemExit(f"loudnorm reported non-finite input_i: {m['input_i']!r}")
    return m

def main(ep):
    if np is None: raise ImportError('numpy is required; run: bash setup.sh film')
    with open(f'{ep}/voice/lines.json', encoding='utf-8') as f: lines = json.load(f)
    with open(f'{ep}/sound.json', encoding='utf-8') as f: S = json.load(f)
    pic = f'{ep}/picture.mp4'; N = int(float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', pic], capture_output=True, text=True, check=True).stdout) * SR)
    voice = load(f'{ep}/voice/voice.wav')[:N]; voice = np.pad(voice, ((0, N - len(voice)), (0, 0)))
    talk = np.zeros(N, 'f4')
    for L in lines: talk[int(max(0, L['start'] - .12) * SR):int((L['end'] + .15) * SR)] = 1
    k = np.hanning(18); c = talk[::441]; talk = np.interp(np.arange(N) / 441, np.arange(len(c)), np.convolve(c, k / k.sum(), 'same')).astype('f4')   # smoothed at 100 steps a second: fast enough for a long film
    bed, fx = np.zeros((N, 2), 'f4'), np.zeros((N, 2), 'f4')
    def put(bus, name, x, a, g, b=None, fade=.35):
        if len(x) == 0: return
        i = max(0, int(a * SR))
        if i >= N: return
        if b is not None:
            n = min(int(b * SR), N) - i
            if n <= 0: return
            x = np.tile(x, (n // len(x) + 1, 1))[:n].copy(); f = min(int(fade * SR), n // 2)
            if f > 0: r = np.linspace(0, 1, f)[:, None]; x[:f] *= r; x[-f:] *= r[::-1]
            x = x / max(1e-6, np.sqrt((x ** 2).mean())) * db(g)          # beds: gain is the average level
        else: x = x[:max(0, N - i)] / max(1e-6, abs(x).max()) * db(g)     # hits: gain is the peak
        bus[i:i + len(x)] += x
    for name, a, b, g in S['music']: put(bed, name, load(f'{ROOT}/library/music/{name}.ogg'), when(lines, a), g - 3, when(lines, b))
    for name, a, b, g in S['loops']: put(bed, name, load(f'{ROOT}/library/sfx/{name}.ogg'), when(lines, a), g - 3, when(lines, b))
    hits = [(name, when(lines, a), g) for name, a, g in S['hits']]
    if S.get('auto'):          # {"kind": [["sound", gain], ...]} on the moments tools/cues.js found; a hand-placed hit within 0.35 s wins
        hand, turn = [t for _, t, _ in hits], {}
        with open(f'{ep}/cues.json', encoding='utf-8') as f: cues = json.load(f)
        for i, off, kind in cues:
            t = lines[i]['start'] + off; pool = S['auto'].get(kind)
            if pool and all(abs(t - h) > .35 for h in hand): turn[kind] = turn.get(kind, -1) + 1; name, g = pool[turn[kind] % len(pool)]; hits.append((name, max(0, t), g))
    sounds = {name: load(f'{ROOT}/library/sfx/{name}.ogg') for name in {h[0] for h in hits}}
    for name, a, g in hits: put(fx, name, sounds[name], a, g)
    mask = talk > .9
    v_rms = float(np.sqrt((voice[mask] ** 2).mean())) if mask.any() else 0.0
    v = voice / max(1e-6, v_rms) * db(-17)
    mix = v + bed * (1 - .74 * talk)[:, None] + fx * (1 - .25 * talk)[:, None]
    if mask.any():
        v_lvl = max(1e-12, float(np.sqrt((v[mask] ** 2).mean())))
        bg_lvl = max(1e-12, float(np.sqrt(((mix - v)[mask] ** 2).mean())))
        gap = 20 * np.log10(v_lvl / bg_lvl); print(f'voice is {gap:.1f} dB above everything else while he talks'); assert gap > 6, 'the voice would be drowned'
    wav = f'{ep}/mix.f32'; mix.astype('<f4').tofile(wav); out = f'{ep}/sample.mp4'
    try:
        src = ['-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', wav]
        probe = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', *src, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True, check=True)
        m = parse_loudnorm(probe.stderr)
        af = f"volume={-14 - float(m['input_i']):.2f}dB,alimiter=limit=0.8:level=false:attack=2:release=60"
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', pic, *src, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', af, '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', out], check=True)
    finally:
        if os.path.exists(wav): os.remove(wav)
    with open(f'{ROOT}/library/music/CREDITS.md', encoding='utf-8') as f: c = f.read()
    used = {n.replace('-', ' ') for n, *_ in S['music']}
    report_path = f'{ep}/voice/report.txt'
    narrator = 'ZONOS3-Mini preset "Jett"'
    if os.path.exists(report_path):
        with open(report_path, encoding='utf-8') as rf:
            if 'Kokoro' in rf.read(): narrator = 'Kokoro-82M'
    with open(f'{ep}/credits.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(l[2:] for l in c.splitlines() if l.startswith('- ') and l.split('"')[1].lower() in used) + f'\nThe narrator is an AI voice ({narrator}), not a real person.\n')
    print(out)

if __name__ == '__main__': main(sys.argv[1].rstrip('/'))
