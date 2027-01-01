"""PyInstaller build script for the standalone Windows Documentary Studio app."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESKTOP = ROOT / "desktop"


def main() -> int:
    icon_path = DESKTOP / "icon.ico"
    subprocess.run([sys.executable, str(DESKTOP / "make_icon.py")], cwd=ROOT, check=True)

    sep = ";" if sys.platform.startswith("win") else ":"
    datas = [
        ("studio/static", "studio/static"),
        ("library/sfx", "library/sfx"),
        ("library/music", "library/music"),
        ("library/kit.js", "library"),
        ("library/auto-sounds.json", "library"),
        ("docs", "docs"),
        ("research", "research"),
        ("tools", "tools"),
        (".claude/skills/yt-retention/retention.py", ".claude/skills/yt-retention"),
    ]
    hidden = [
        "studio.server",
        "studio.cloud",
        "studio.settings",
        "studio.jobs",
        "studio.ultron_bridge",
        "ultron.agent",
        "yt_dlp",
        "webview",
        "clr",
        "pythonnet",
    ]
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--paths",
        str(ROOT),
        "--name",
        "DocumentaryStudio",
        "--icon",
        str(icon_path),
    ]
    for src, dst in datas:
        cmd += ["--add-data", f"{ROOT / src}{sep}{dst}"]
    for mod in hidden:
        cmd += ["--hidden-import", mod]
    for pkg in ("webview", "pythonnet", "clr_loader"):
        cmd += ["--collect-all", pkg]
    cmd += ["--collect-submodules", "yt_dlp"]
    cmd.append(str(DESKTOP / "app.py"))

    print("Running PyInstaller:", " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
