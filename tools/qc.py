"""python3 tools/qc.py episodes/<id> [video]: checks the finished film and prints PASS or what is wrong, with times.
Also writes review/sheet-N.jpg: one frame from the middle of every shot, in order (or every 5 s if the shots are unknown)."""
import json, re, subprocess, sys
from pathlib import Path

def ff(*a): return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *map(str, a)], capture_output=True, text=True).stderr

def spans(log, name):
    """[(start, end)] from ffmpeg's blackdetect / freezedetect / silencedetect lines; a span still open at the end gets None."""
    a, b = ([float(v) for v in re.findall(rf"{name}_{w}: ?(-?[\d.]+)", log)] for w in ("start", "end"))
    return [(x, b[i] if i < len(b) else None) for i, x in enumerate(a)]
assert spans("silence_start: 1.5\nsilence_end: 4 | silence_duration: 2.5\nsilence_start: 9", "silence") == [(1.5, 4.0), (9.0, None)]
clock = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"

def check(film, lines):
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate,duration:format=duration", "-of", "json", film], capture_output=True, text=True, check=True).stdout)
    info = probe["streams"]; fmt_dur = float((probe.get("format") or {}).get("duration") or 0)
    v, a = (next((s for s in info if s["codec_type"] == k), None) for k in ("video", "audio"))
    if not v or not a: return ["no picture" if not v else "no sound"], 0
    end, bad = float(v.get("duration") or fmt_dur), []
    a_dur = float(a.get("duration") or fmt_dur)
    if (v["width"], v["height"], v["r_frame_rate"]) != (1920, 1080, "30/1"): bad.append(f"picture is {v['width']}x{v['height']} at {v['r_frame_rate']}, not 1920x1080 at 30")
    if abs(end - a_dur) > .25: bad.append(f"picture lasts {clock(end)} but sound {clock(a_dur)}")
    if lines and lines[-1]["end"] > end: bad.append(f"Jett is cut off: he talks until {clock(lines[-1]['end'])}, the film ends at {clock(end)}")
    log = ff("-i", film, "-vf", "blackdetect=d=0.4:pix_th=0.06,scale=480:-2,freezedetect=n=-60dB:d=1", "-af", "silencedetect=n=-45dB:d=2,loudnorm=I=-14:TP=-1.5:print_format=json", "-f", "null", "-")
    for name, what in (("black", "black picture"), ("freeze", "frozen picture"), ("silence", "silence")):
        for x, y in spans(log, name):
            y = y or end
            if not (x < .1 and y < 1.5 or y > end - .3 and y - x < 3): bad.append(f"{what} from {clock(x)} to {clock(y)}")   # fading in and out is fine
    m = re.search(r"\{[^{}]*input_i[^{}]*\}", log)
    if m is None: bad.append("could not measure loudness (ffmpeg failed)")
    else:
        data = json.loads(m[0]); loud, peak = float(data["input_i"]), float(data["input_tp"])
        if abs(loud + 14) > 1: bad.append(f"loudness is {loud} LUFS, not -14")
        if peak > -.5: bad.append(f"sound peaks at {peak} dB, it may crackle")
    return bad, end

def sheets(film, ep, end):
    plan = ep / "shots/plan.json"; mid = [a + n / 2 for a, n in json.loads(plan.read_text(encoding="utf-8"))] if plan.exists() else [t + 2.5 for t in range(0, int(end), 5)]
    mid = [t for t in mid if t < end - .1]; out = ep / "review"; out.mkdir(exist_ok=True); [f.unlink() for f in out.glob("*.jpg")]
    for i, t in enumerate(mid): ff("-ss", f"{t:.3f}", "-i", film, "-frames:v", 1, "-vf", "scale=320:-2", "-y", out / f"f{i:04}.jpg")
    for n in range(0, len(mid), 48):
        part = mid[n:n + 48]; ff("-start_number", n, "-i", out / "f%04d.jpg", "-frames:v", 1, "-vf", f"tile=6x{-(-len(part) // 6)}:padding=6", "-y", out / f"sheet-{n // 48 + 1}.jpg")
        print(f"{out}/sheet-{n // 48 + 1}.jpg, rows start at", *[clock(t) for t in part[::6]])
    [f.unlink() for f in out.glob("f*.jpg")]

if __name__ == "__main__":
    ep = Path(sys.argv[1]); film = sys.argv[2] if len(sys.argv) > 2 else str(ep / "sample.mp4"); said = ep / "voice/lines.json"
    bad, end = check(film, json.loads(said.read_text(encoding="utf-8")) if said.exists() else [])
    if end > 0: sheets(film, ep, end)
    print("PASS, " + clock(end) if not bad else "FAIL\n- " + "\n- ".join(bad)); sys.exit(bool(bad))
