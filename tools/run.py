"""python3 tools/run.py episodes/<id>: from the approved script.md to a checked film. Run it again after any change or crash: it only redoes what is out of date.
  script.md -> script.json (lines.py) -> voice/ (engine/voice.py) -> picture.mp4 (only changed shots) -> sample.mp4 (mix.py) -> checks and a contact sheet (qc.py)
It stops and says so when Claude has to write scenes.js or sound.json. --until voice stops after the recording.
VOICE_PY = the Python with the voice model (default: this one); SCORER_PY as in CLAUDE.md. Approvals are the owner's: this never publishes."""
import hashlib, json, os, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent

def sha(*paths): return hashlib.sha1(b"\0".join(Path(p).read_bytes() for p in paths)).hexdigest()
def key(L): return hashlib.sha1(json.dumps([L.get("say", L["text"]), L["text"], L["rate"], L["pick"]]).encode()).hexdigest()

def moves(old, new, have):
    """Which recording belongs to which line after a script edit. old = keys the files were recorded for, new = keys now, have = numbers that exist.
    Returns ({new number: old number}, [old recordings that fit no line any more])."""
    left = {i: old[i] for i in sorted(have) if i < len(old)}; to = {}
    for i, k in enumerate(new):
        j = i if left.get(i) == k else next((j for j, v in left.items() if v == k and (j >= len(new) or new[j] != v)), None)
        if j is not None: to[i] = j; del left[j]
    return to, sorted(have - set(to.values()))
assert moves(list("abc"), list("axbc"), {0, 1, 2}) == ({0: 0, 2: 1, 3: 2}, [])
assert moves(list("abc"), list("aBc"), {0, 1, 2}) == ({0: 0, 2: 2}, [1])
assert moves(list("aab"), list("ab"), {0, 2}) == ({0: 0, 1: 2}, [])

def sync_voice(v, lines):
    """Renumber recordings after lines were added or removed. Ones that fit no line go to voice/old/, never deleted."""
    book, now = v / "keys.json", [key(L) for L in lines]
    if book.exists():
        have = {int(f.stem) for f in v.glob("*.wav") if f.stem.isdigit() and f.with_suffix(".json").exists()}; to, gone = moves(json.loads(book.read_text()), now, have)
        if gone or any(a != b for a, b in to.items()):
            (v / "old").mkdir(exist_ok=True); was = json.loads(book.read_text())
            for e in ("wav", "json"):
                for j in have: (v / f"{j:02}.{e}").rename(v / f"tmp{j}.{e}")
                for i, j in to.items(): (v / f"tmp{j}.{e}").rename(v / f"{i:02}.{e}")
                for j in gone: (v / f"tmp{j}.{e}").rename(v / "old" / f"{was[j][:12] if j < len(was) else j}.{e}")
            print(f"voice: kept {len(to)} recordings, {len(gone)} no longer fit the script (moved to voice/old)")
    elif any(v.glob("[0-9]*.wav")): print("voice: these recordings have no record of their words yet, so I take them as matching the script")
    book.write_text(json.dumps(now))

def step(name, inputs, output, cmd, done, env=None):
    """Run cmd unless output exists and was made from these exact inputs."""
    mark = sha(*inputs)
    if Path(output).exists() and done.get(name) == mark: return print(f"{name}: up to date")
    print(f"{name}: working", flush=True); log = Path(output).parent / f"{name}.log"
    with open(log, "w") as f: code = subprocess.run([str(c) for c in cmd], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env={**os.environ, **(env or {})}).returncode
    if code or not Path(output).exists(): sys.exit(f"{name} FAILED, end of {log}:\n" + "\n".join(log.read_text().splitlines()[-8:]))
    done[name] = mark

def main(ep, until):
    ep = Path(ep).resolve(); v = ep / "voice"; v.mkdir(exist_ok=True); state = ep / "run.json"; done = json.loads(state.read_text()) if state.exists() else {}
    save = lambda: state.write_text(json.dumps(done, indent=1)); py = sys.executable
    try:
        if (ep / "script.md").exists():
            for c in (["tools/claims.py"] if (ep / "claims.json").exists() else []) + ["tools/lines.py"]:
                if subprocess.run([py, ROOT / c, ep]).returncode: sys.exit(f"{c} found a problem in script.md")
        lines = json.loads((ep / "script.json").read_text()); sync_voice(v, lines)
        missing = lambda: [i for i in range(len(lines)) if not (v / f"{i:02}.json").exists() or not (v / f"{i:02}.wav").exists()]
        if missing() or done.get("voice") != sha(ep / "script.json") or not (v / "voice.wav").exists():
            for i in missing(): (v / f"{i:02}.wav").unlink(missing_ok=True)   # a recording without its notes was broken off; voice.py would skip it
            print(f"voice: {len(missing())} of {len(lines)} lines to record", flush=True); log = ep / "voice.log"
            with open(log, "w") as f: code = subprocess.run([os.environ.get("VOICE_PY", py), "engine/voice.py", str(ep)], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
            if code or missing(): sys.exit(f"voice stopped, lines still missing: {missing()}. End of {log}:\n" + "\n".join(log.read_text().splitlines()[-8:]))
            done["voice"] = sha(ep / "script.json"); save()
        else: print("voice: up to date")
        if until == "voice": return
        need = [f for f in ("scenes.js", "sound.json") if not (ep / f).exists()]
        if need: sys.exit("Claude's turn: write " + " and ".join(need))
        # the renderer itself knows which shots are out of date
        root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
        step("picture", [ep / "scenes.js", v / "lines.json", ROOT / "library/pieces.js", *(ROOT / "engine" / f for f in ("stage.js", "render.js", "page.html"))], ep / "picture.mp4", ["node", "engine/render.js", ep, "--shots"], done, {"NODE_PATH": os.environ.get("NODE_PATH") or root}); save()
        step("mix", [ep / "picture.mp4", v / "voice.wav", v / "lines.json", ep / "sound.json", ROOT / "engine/mix.py"], ep / "sample.mp4", [py, "engine/mix.py", ep], done); save()
        mark = sha(ep / "sample.mp4", ROOT / "tools/qc.py")
        if done.get("checks") == mark: return print("checks: passed already")
        if subprocess.run([py, ROOT / "tools/qc.py", ep]).returncode: sys.exit(1)
        done["checks"] = mark
    finally: save()

if __name__ == "__main__":
    a = sys.argv[1:]; until = a[a.index("--until") + 1] if "--until" in a else None; main(a[0], until)
