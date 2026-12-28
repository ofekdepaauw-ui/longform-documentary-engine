"""python engine/mix.py episodes/<id>: voice + music + effects from sound.json, laid under picture.mp4 -> sample.mp4, plus credits.txt.
Music and beds dip while Jett talks. The result is set to YouTube's level (-14 LUFS)."""
import json, os, re, subprocess, sys
import numpy as np
SR, ROOT = 44100, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
def load(p, ch=2): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', str(ch), '-ar', str(SR), '-'], capture_output=True, check=True).stdout, '<f4').reshape(-1, ch)
db = lambda v: 10 ** (v / 20)

def when(lines, spec):
    i, w, off = spec; L = lines[i]
    if w is None: return max(0, L['start'] + off)
    if w == '!end': return L['end'] + off
    hit = [x[1] for x in L['words'] if x[0].lower().startswith(w)]
    if not hit: raise SystemExit(f'sound.json: line {i} has no word "{w}"')
    return hit[0] + off
assert when([{'start': 1, 'end': 3, 'words': [['Bank.', 2, 3]]}], [0, 'bank', -.5]) == 1.5

def main(ep):
    lines, S = json.load(open(f'{ep}/voice/lines.json')), json.load(open(f'{ep}/sound.json'))
    pic = f'{ep}/picture.mp4'; N = int(float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', pic], capture_output=True, text=True, check=True).stdout) * SR)
    voice = load(f'{ep}/voice/voice.wav')[:N]; voice = np.pad(voice, ((0, N - len(voice)), (0, 0)))
    talk = np.zeros(N, 'f4')
    for L in lines: talk[int(max(0, L['start'] - .12) * SR):int((L['end'] + .15) * SR)] = 1
    k = np.hanning(18); talk = np.interp(np.arange(N) / 441, np.arange(N // 441 + 1), np.convolve(talk[::441][:N // 441 + 1], k / k.sum(), 'same')).astype('f4')   # smoothed at 100 steps a second: fast enough for a long film
    bed, fx = np.zeros((N, 2), 'f4'), np.zeros((N, 2), 'f4')
    def put(bus, name, x, a, g, b=None, fade=.35):
        i = int(a * SR)
        if b is not None:
            n = min(int(b * SR), N) - i; x = np.tile(x, (n // len(x) + 1, 1))[:n].copy(); f = min(int(fade * SR), n // 2); r = np.linspace(0, 1, f)[:, None]; x[:f] *= r; x[-f:] *= r[::-1]
            x = x / max(1e-6, np.sqrt((x ** 2).mean())) * db(g)          # beds: gain is the average level
        else: x = x[:max(0, N - i)] / max(1e-6, abs(x).max()) * db(g)     # hits: gain is the peak
        bus[i:i + len(x)] += x
    for name, a, b, g in S['music']: put(bed, name, load(f'{ROOT}/library/music/{name}.ogg'), when(lines, a), g - 3, when(lines, b))
    for name, a, b, g in S['loops']: put(bed, name, load(f'{ROOT}/library/sfx/{name}.ogg'), when(lines, a), g - 3, when(lines, b))
    hits = [(name, when(lines, a), g) for name, a, g in S['hits']]
    if S.get('auto'):          # {"kind": [["sound", gain], ...]} on the moments tools/cues.js found; a hand-placed hit within 0.35 s wins
        hand, turn = [t for _, t, _ in hits], {}
        for i, off, kind in json.load(open(f'{ep}/cues.json')):
            t = lines[i]['start'] + off; pool = S['auto'].get(kind)
            if pool and all(abs(t - h) > .35 for h in hand): turn[kind] = turn.get(kind, -1) + 1; name, g = pool[turn[kind] % len(pool)]; hits.append((name, max(0, t), g))
    sounds = {name: load(f'{ROOT}/library/sfx/{name}.ogg') for name in {h[0] for h in hits}}
    for name, a, g in hits: put(fx, name, sounds[name], a, g)
    v = voice / np.sqrt((voice[talk > .9] ** 2).mean()) * db(-17)
    mix = v + bed * (1 - .74 * talk)[:, None] + fx * (1 - .25 * talk)[:, None]
    gap = 20 * np.log10(np.sqrt((v[talk > .9] ** 2).mean()) / np.sqrt(((mix - v)[talk > .9] ** 2).mean())); print(f'voice is {gap:.1f} dB above everything else while he talks'); assert gap > 6, 'the voice would be drowned'
    wav = f'{ep}/mix.f32'; mix.astype('<f4').tofile(wav); out = f'{ep}/sample.mp4'
    src = ['-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', wav]; m = json.loads(re.search(r'\{[^{}]*\}\s*$', subprocess.run(['ffmpeg', '-hide_banner', *src, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr)[0])
    af = f"volume={-14 - float(m['input_i']):.2f}dB,alimiter=limit=0.8:level=false:attack=2:release=60"
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', pic, *src, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', af, '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', out], check=True); os.remove(wav)
    c = open(f'{ROOT}/library/music/CREDITS.md').read(); used = {n.replace('-', ' ') for n, *_ in S['music']}
    open(f'{ep}/credits.txt', 'w').write('\n'.join(l[2:] for l in c.splitlines() if l.startswith('- ') and l.split('"')[1].lower() in used) + '\nThe narrator is an AI voice (ZONOS3-Mini preset "Jett"), not a real person.\n'); print(out)
main(sys.argv[1].rstrip('/'))
