"""python3 tools/check_scenes.py episodes/<id>: every said(line, 'word') in scenes.js must exist in script.json (a typo would silently move a picture).
It also says how many things pop up out of nothing: above one for every three shots it reads as machine-made (docs/STORY_RULES.md, "Signs of AI editing")."""
import json, re, sys
def check(ep):
    ep = str(ep).rstrip('/')
    with open(f'{ep}/script.json', encoding='utf-8') as f: L = json.load(f)
    with open(f'{ep}/scenes.js', encoding='utf-8') as f: src = f.read()
    bad = []
    def word_ok(idx, w):
        if idx < 0 or idx >= len(L): bad.append(f'line {idx} is out of range (0..{len(L) - 1})'); return
        if w and not any(re.sub(r'^["“\'‘(]+', '', x.lower()).startswith(w.lower()) for x in L[idx]['text'].split()):
            bad.append(f'line {idx} has no "{w}": {L[idx]["text"]}')
    for i, _, w in re.findall(r"""said\((\d+),\s*(["'])((?:(?!\2).)+)\2""", src): word_ok(int(i), w)
    for fn, i in re.findall(r'\b([TE])\((\d+)\)', src):
        if int(i) >= len(L): bad.append(f'{fn}({i}) is out of range (0..{len(L) - 1})')
    def walk_cues(v):
        if isinstance(v, dict):
            for k, q in v.items():
                if k in ('at', 'hit') and isinstance(q, list) and len(q) == 2 and isinstance(q[0], int) and not isinstance(q[0], bool) and isinstance(q[1], str):
                    word_ok(q[0], q[1])
                else: walk_cues(q)
        elif isinstance(v, list):
            for q in v: walk_cues(q)
    for m in re.finditer(r'^shot\(\.\.\.K\((\{.*\})\)\);', src, re.M):
        try: walk_cues(json.loads(m[1]))
        except ValueError as e: bad.append(f'invalid K() JSON: {e}')
    pops, shots = len(re.findall(r"\bpop\(|\bpop: true", src)), len(re.findall(r'^(?:shot\(|\[\(\) ?=>)', src, re.M))
    print(f'{pops} pops in {shots} shots' + (': too many, let most things simply be there' if pops * 3 > shots else ''))
    print('\n'.join(bad) or 'all cue words exist')
    return bool(bad)

if __name__ == '__main__': sys.exit(check(sys.argv[1]))
