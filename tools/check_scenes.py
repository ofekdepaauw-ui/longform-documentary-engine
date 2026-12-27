"""python3 tools/check_scenes.py episodes/<id>: every said(line, 'word') in scenes.js must exist in script.json (a typo would silently move a picture)."""
import json, re, sys
ep = sys.argv[1].rstrip('/'); L = json.load(open(f'{ep}/script.json')); bad = []
for i, _, w in re.findall(r"""said\((\d+), (["'])((?:(?!\2).)+)\2""", open(f'{ep}/scenes.js').read()):
    if not any(re.sub(r'^["“]+', '', x.lower()).startswith(w) for x in L[int(i)]['text'].split()): bad.append(f'line {i} has no "{w}": {L[int(i)]["text"]}')
print('\n'.join(bad) or 'all cue words exist'); sys.exit(bool(bad))
