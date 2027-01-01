"""python3 tools/run.py episodes/<id>: from the approved script.md to a checked film. Run it again after any change or crash: it only redoes what is out of date.
  script.md -> script.json (lines.py) -> voice/ (engine/voice.py) -> picture.mp4 (only changed shots) -> sample.mp4 (mix.py) -> checks and a contact sheet (qc.py)
It stops and says so when Claude has to write scenes.js or sound.json. --until voice stops after the recording.
VOICE_PY = the Python with the voice and ONNX scorer models (default: where setup.sh puts it, ~/jett); SCORER_PY is an optional override. Approvals are the owner's: this never publishes."""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
from episode import alone, folder_of, node_env, notes, save as write
ROOT = Path(__file__).resolve().parent.parent

def sha(*paths):
    """One mark for the contents of these files (a film is read in pieces, not into memory at once)."""
    h = hashlib.sha1(usedforsecurity=False)
    for n, p in enumerate(paths):
        if n: h.update(b"\0")
        with open(p, "rb") as f:
            while b := f.read(1 << 20): h.update(b)
    return h.hexdigest()
def whole(p):
    """A JSON file that can be read; one that was broken off counts as missing."""
    try: json.loads(Path(p).read_text(encoding="utf-8")); return True
    except (OSError, ValueError): return False
def key(L): return hashlib.sha1(json.dumps([L.get("say", L["text"]), L["text"], L["rate"], L["pick"]]).encode(), usedforsecurity=False).hexdigest()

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
    """Renumber recordings after lines were added or removed. Ones that fit no line go to voice/old/, never deleted.
    The plan is written down first (moving.json), so a run that breaks off halfway is finished by the next one."""
    book, now, plan = v / "keys.json", [key(L) for L in lines], v / "moving.json"
    if whole(plan): carry(v, json.loads(plan.read_text()))
    if whole(book):
        have = {int(f.stem) for f in v.glob("*.wav") if f.stem.isdigit() and f.with_suffix(".json").exists()}; to, gone = moves(json.loads(book.read_text()), now, have)
        if gone or any(a != b for a, b in to.items()):
            was = json.loads(book.read_text()); files = {}
            for e in ("wav", "json"):
                files.update({f"{j:02}.{e}": f"{i:02}.{e}" for i, j in to.items()}); files.update({f"{j:02}.{e}": f"old/{was[j][:12] if j < len(was) else j}.{e}" for j in gone})
            write(plan, json.dumps({"files": files, "keys": now})); carry(v, json.loads(plan.read_text()))
            print(f"voice: kept {len(to)} recordings, {len(gone)} no longer fit the script (moved to voice/old)")
    elif any(v.glob("[0-9]*.wav")): print("voice: these recordings have no record of their words yet, so I take them as matching the script")
    write(book, json.dumps(now))

def carry(v, plan):
    """Every file first steps aside, then goes to its new name. Doing it again after a crash does no harm."""
    (v / "old").mkdir(exist_ok=True)
    if not plan.get("aside"):
        for a in plan["files"]:
            if (v / a).exists(): os.replace(v / a, v / f"moving-{a}")
        plan["aside"] = True; write(v / "moving.json", json.dumps(plan))
    for a, b in plan["files"].items():
        if (v / f"moving-{a}").exists(): os.replace(v / f"moving-{a}", v / b)
    write(v / "keys.json", json.dumps(plan["keys"])); (v / "moving.json").unlink()

def step(name, inputs, output, cmd, done, save, env=None):
    """Run cmd unless output exists and was made from these exact inputs."""
    mark = sha(*inputs)
    if Path(output).exists() and done.get(name) == mark: return print(f"{name}: up to date")
    done.pop(name, None); save()   # from here on the old result doesn't count, also when this run is cut off
    print(f"{name}: working", flush=True); log = Path(output).parent / f"{name}.log"
    with open(log, "w") as f: code = subprocess.run([str(c) for c in cmd], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env={**os.environ, **(env or {})}).returncode
    if code or not Path(output).exists(): sys.exit(f"{name} FAILED, end of {log}:\n" + tail(log) + "\nWhat was finished is kept: run the same command again after the fix.")
    done[name] = mark; save()

def tail(log): return "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-8:])

def main(ep, until, sync_voice_only=False):
    ep = folder_of(ep); print(f"[{ep.name} | {notes(ep).get('mode', 'made by hand')}]", flush=True)
    with alone(ep): produce(ep, until, sync_voice_only=sync_voice_only)

def produce(ep, until, sync_voice_only=False):
    v = ep / "voice"; v.mkdir(exist_ok=True); state = ep / "run.json"; done = json.loads(state.read_text()) if whole(state) else {}
    save = lambda: write(state, json.dumps(done, indent=1)); py = sys.executable
    try:
        if (ep / "script.md").exists():
            for c in (["tools/claims.py"] if (ep / "claims.json").exists() else []) + ["tools/lines.py"]:
                if subprocess.run([py, ROOT / c, ep]).returncode: sys.exit(f"{c} found a problem in script.md")
        lines = json.loads((ep / "script.json").read_text(encoding="utf-8")); sync_voice(v, lines)
        if sync_voice_only: return
        missing = lambda: [i for i in range(len(lines)) if not whole(v / f"{i:02}.json") or not (v / f"{i:02}.wav").exists()]
        vmark, vsha = sha(ep / "script.json"), v / "voice.sha"
        voice_done = done.get("voice") == vmark or (vsha.is_file() and vsha.read_text(encoding="utf-8").strip() == vmark)
        if missing() or not voice_done or not (v / "voice.wav").exists() or not whole(v / "lines.json"):
            for i in missing(): (v / f"{i:02}.wav").unlink(missing_ok=True)   # a recording without its notes was broken off; voice.py would skip it
            voice_py = os.environ.get("VOICE_PY") or str(Path.home() / "jett/bin/python")
            pythons = {"VOICE_PY": voice_py}
            if os.environ.get("SCORER_PY"):
                pythons["SCORER_PY"] = os.environ["SCORER_PY"]
            if gone := [k for k, p in pythons.items() if not Path(p).exists()]: sys.exit(f"The narrator is not installed ({', '.join(gone)}). Run: bash setup.sh voice")
            done.pop("voice", None); vsha.unlink(missing_ok=True); save(); print(f"voice: {len(missing())} of {len(lines)} lines to record", flush=True); log = ep / "voice.log"
            cmd = [pythons["VOICE_PY"], "engine/voice.py", str(ep)]
            env = {"HF_HUB_DISABLE_TELEMETRY": "1", **os.environ, **pythons}
            if os.environ.get("VOICE_STREAM") == "1":
                with open(log, "w", encoding="utf-8") as f:
                    proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1, env=env)
                    assert proc.stdout is not None
                    for line in proc.stdout:
                        f.write(line); f.flush()
                        sys.stdout.write(line); sys.stdout.flush()
                    code = proc.wait()
            else:
                with open(log, "w") as f: code = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env=env).returncode
            if code or missing() or not (v / "voice.wav").exists() or not whole(v / "lines.json"): sys.exit(f"voice stopped, lines still missing: {missing()}. End of {log}:\n" + tail(log) + "\nRecorded lines are kept: run the same command again.")
            done["voice"] = vmark; write(vsha, vmark + "\n"); save()
        else: print("voice: up to date")
        if until == "voice": return
        need = [f for f in ("scenes.js", "sound.json") if not (ep / f).exists()]
        if need: sys.exit("Claude's turn: write " + " and ".join(need))
        if (ep / "script.json").exists() and subprocess.run([py, ROOT / "tools/check_scenes.py", ep]).returncode: sys.exit("tools/check_scenes.py found a problem in scenes.js")
        # the renderer itself knows which shots are out of date
        step("picture", [ep / "scenes.js", v / "lines.json", ROOT / "library/pieces.js", *(ROOT / "engine" / f for f in ("stage.js", "render.js", "page.html"))], ep / "picture.mp4", ["node", "engine/render.js", ep, "--shots"], done, save, node_env())
        has_auto = whole(ep / "sound.json") and bool(json.loads((ep / "sound.json").read_text(encoding="utf-8")).get("auto"))
        if has_auto:
            step("cues", [ep / "scenes.js", v / "lines.json", ROOT / "library/pieces.js", ROOT / "engine/stage.js", ROOT / "engine/page.html", ROOT / "tools/cues.js"], ep / "cues.json", ["node", "tools/cues.js", ep], done, save, node_env())
        mix_in = [ep / "picture.mp4", v / "voice.wav", v / "lines.json", ep / "sound.json", ROOT / "engine/mix.py"] + ([ep / "cues.json"] if has_auto else [])
        step("mix", mix_in, ep / "sample.mp4", [py, "engine/mix.py", ep], done, save)
        mark = sha(ep / "sample.mp4", ROOT / "tools/qc.py")
        if done.get("checks") == mark: return print("checks: passed already")
        if subprocess.run([py, ROOT / "tools/qc.py", ep]).returncode: sys.exit(1)
        done["checks"] = mark
    finally: save()

if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("film"); a.add_argument("--until", choices=["voice"]); a.add_argument("--sync-voice-only", action="store_true"); o = a.parse_args(); main(o.film, o.until, sync_voice_only=o.sync_voice_only)
