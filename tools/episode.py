"""One film's folder: where it may be, how files are written, who works on it, and what is done. Used by auto.py and run.py.
episode.json in the folder holds {"mode": "automated" | "ready-made", "stages": {name: state}, "made": {file: hash}}."""
import contextlib, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
try: import fcntl
except ImportError: fcntl = None   # Windows without WSL: no lock
ROOT = Path(__file__).resolve().parent.parent
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,60}")
AUTO, READY = "automated", "ready-made"
WAITING = 3   # exit code: a question waits for a pasted answer


def folder(name, new=False):
    """episodes/<name> as a real folder of this project. Refuses anything that would lead somewhere else, links included."""
    home = (ROOT / "episodes").resolve()
    if not NAME.fullmatch(name): sys.exit(f"Not a film name: {name[:60]!r}. Use small letters, numbers and hyphens, like 003-my-film.")
    ep = home / name
    if ep.is_symlink() or ep.exists() and (not ep.is_dir() or ep.resolve() != ep): sys.exit(f"episodes/{name} is a link or a file, not a film folder.")
    if new: ep.mkdir(parents=True, exist_ok=True)
    elif not ep.is_dir(): sys.exit(f"There is no film called {name} in episodes/. Check the name, or start a new film.")
    return ep


def folder_of(path):
    """The same for a path such as episodes/002-fake-billion."""
    p = Path(path)
    if not p.is_symlink() and p.resolve().parent != (ROOT / "episodes").resolve(): sys.exit(f"{path} is not a film folder in episodes/.")
    return folder(p.name if p.is_symlink() else p.resolve().name)


def save(path, text):
    """The whole file or nothing: a run that breaks off never leaves half a file. A link is replaced, not written through."""
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".part", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f: f.write(text); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    finally: Path(tmp).unlink(missing_ok=True)


def notes(ep):
    try: d = json.loads((ep / "episode.json").read_text(encoding="utf-8"))
    except (OSError, ValueError): d = {}
    return d if isinstance(d, dict) else {}

def note(ep, **more): save(ep / "episode.json", json.dumps({**notes(ep), **more}, ensure_ascii=False, indent=1))


def made(ep, name, text):
    """Writes a file the machine makes, unless a person changed it since (or made it): their work is kept."""
    f, known, h = ep / name, notes(ep).get("made", {}), lambda t: hashlib.sha256(t.encode()).hexdigest()[:16]
    if f.exists() and (now := f.read_text(encoding="utf-8", errors="replace")) != text and known.get(name) != h(now):
        print(f"{name}: changed by hand, so it stays as it is. Move it away to get a new one."); return False
    save(f, text); note(ep, made={**known, name: h(text)}); return True


@contextlib.contextmanager
def alone(ep):
    """Only one run works on a film at a time. A run started by this one passes; a lock never stays behind after a crash."""
    ep_key = str(ep.resolve())
    if fcntl is None or os.environ.get("FILM_LOCK") == ep_key: yield; return
    fd = os.open(ep / ".lock", os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "r+") as f:
        try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: sys.exit(f"Another run is already working on {ep.name}. Wait for it, or stop it first.")
        os.environ["FILM_LOCK"] = ep_key
        try: yield
        finally: del os.environ["FILM_LOCK"]


@contextlib.contextmanager
def stage(ep, name, hint=""):
    """Says and remembers which step runs, how it ended and what to do when it broke."""
    mark = lambda state: note(ep, stages={**notes(ep).get("stages", {}), name: state}); tag, t = f"[{ep.name} | {notes(ep).get('mode', '?')}] {name}", time.time()
    if (free := shutil.disk_usage(ep).free) < 3e9: print(f"{tag}: only {free / 1e9:.1f} GB of disk left; a 10-minute film needs about 6", file=sys.stderr)
    print(f"{tag}: started", flush=True); mark("started")
    again = f"What is finished is kept. {hint + ' ' if hint else ''}Continue with: python3 tools/auto.py --id {ep.name}"
    try: yield
    except SystemExit as e:
        if e.code in (0, None): mark("done"); raise
        if e.code == WAITING: mark("waiting for an answer"); print(f"{tag}: waiting for you", flush=True); raise
        mark("failed"); print(f"{tag}: FAILED. {again}", file=sys.stderr, flush=True); raise
    except KeyboardInterrupt: mark("stopped"); print(f"\n{tag}: stopped. {again}", file=sys.stderr); sys.exit(130)
    except Exception as e: mark("failed"); print(f"{tag}: FAILED: {type(e).__name__}: {str(e)[:300]}\n{again}", file=sys.stderr, flush=True); raise
    else: mark("done"); print(f"{tag}: done in {time.time() - t:.0f}s", flush=True)


def node_env():
    """The environment for node, so it finds Playwright in this folder or installed for the whole computer."""
    path = os.environ.get("NODE_PATH")
    if not path and not (ROOT / "node_modules/playwright").exists(): path = subprocess.run([shutil.which("npm") or "npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    return {**os.environ, **({"NODE_PATH": path} if path else {})}
