# Running Documentary Studio on Windows 11 (16 GB RAM)

**Documentary Studio** turns this repository into a calm, desktop-style app that runs **only on your laptop** (`127.0.0.1`). It sends nothing to the internet unless you use Gemini, run YouTube research scans, or click **Render in Cloud (GitHub Actions)**.

## Option 1: Native Windows Desktop App (Recommended — Zero WSL2)

A real standalone Windows installer (`DocumentaryStudio-Setup.exe`, ~25–40 MB) that uses **~80–120 MB RAM** and needs **no WSL2, no Ubuntu, no Git, and no `gh` CLI**.

1. **Download `DocumentaryStudio-Setup.exe`** from this repository's **GitHub Releases** page (tag `desktop-v1.3.1` or newer).
2. **Install it:** run `DocumentaryStudio-Setup.exe`. Because it's an unsigned personal build, Windows SmartScreen may show a warning on first launch — click **More info → Run anyway**. No administrator rights are required.
3. **Configure your keys inside the app:** open **Documentary Studio** from the Start Menu or Desktop shortcut, go to **System & Setup → App Settings & Keys**, and enter:
   - A fresh **Gemini API key** (free at `https://aistudio.google.com/apikey`) — stored privately in `%APPDATA%\DocumentaryStudio\settings.json`, outside Git.
   - A **fine-grained GitHub token** (optional, for **Render in Cloud**) with **Contents: Read & Write** and **Actions: Read & Write** on this repository only.
   - Click **Save & Test Connections**. *(Also add the same fresh `GEMINI_API_KEY` in GitHub → Settings → Secrets and variables → Actions if you want automated cloud scripting.)*

When you click **Render in Cloud (GitHub Actions)**, pick **Jett** (6× parallel GitHub servers, ~30–45 min for a 10-minute film — zero 6-hour timeouts!) or **Fast CPU Voice (Kokoro-82M)** (~2–3 min for quick drafts). Progress streams live in GitHub Actions, and if a run ever pauses early, all finished lines stay cached so resuming picks up automatically.

Your episodes, scripts, notes, and downloaded `upload/film.mp4` kits live cleanly in **`Documents\Documentary Studio\episodes\`**.

---

## Option 2: WSL2 Local Mode (Optional — Local Voice & Video Rendering)

1. **Install WSL2 with Ubuntu 24.04** (open PowerShell as Administrator):
   ```powershell
   wsl --install -d Ubuntu-24.04
   ```
   Restart your laptop when asked.

2. **Give WSL2 a safe memory cap for a 16 GB laptop.**
   Create `C:\Users\<YourName>\.wslconfig` with:
   ```ini
   [wsl2]
   memory=6GB
   swap=10GB
   processors=4
   networkingMode=mirrored
   ```
   Then run `wsl --shutdown` once in PowerShell. This hard-caps WSL2 so it **cannot starve Windows 11**, leaves ~10 GB free for Windows/browser, and lets Ubuntu reach Windows **Ollama** directly on `127.0.0.1:11434`.

3. **Install the engine inside Ubuntu (once, ~8 GB disk — only needed for local rendering):**
   ```bash
   cd ~/longform-documentary-engine
   bash setup.sh
   ```
   *(Keeping the repo inside Ubuntu's home folder `~/longform-documentary-engine` avoids Windows permission issues and makes audio/video rendering noticeably faster.)*

4. **Set up Ultron's AI brain, optional Cloud Render & YouTube research:**
   - **Gemini API key (recommended on 16 GB RAM — 0 MB laptop RAM):** save it once privately outside Git (never committed):
     ```bash
     read -rs -p "Paste Gemini API key: " K && echo "" && printf 'export GEMINI_API_KEY=%q\n' "$K" > ~/.studio_secrets && chmod 600 ~/.studio_secrets
     ```
     Both `launch-windows.bat` and `studio.sh` load `~/.studio_secrets` automatically, and Ultron now defaults to **Gemini** automatically whenever `GEMINI_API_KEY` is configured (so you can close Ollama and free ~5.5 GB RAM!).
   - **Private & offline AI (optional):** install [Ollama](https://ollama.com) on Windows or inside WSL, then run `ollama pull qwen2.5-coder:7b`. Leave Ollama closed when using Gemini or local rendering on 16 GB RAM.
   - **Cloud Render via GitHub Actions (optional — ~80 MB laptop RAM, free on public repo):**
     ```bash
     sudo apt update && sudo apt install -y gh && gh auth login
     ```
     Then click **Render in Cloud (GitHub Actions)** inside any episode (or tick the checkbox in **+ New Film**). When finished, click **Download Finished Film** to pull `film.mp4`, thumbnails, and metadata into `episodes/<id>/upload/`.
   - **Live YouTube Research & Growth scans (optional):**
     ```bash
     python3 -m pip install --break-system-packages yt-dlp
     ```

## Daily use

Double-click **`launch-windows.bat`** (or run `bash studio.sh` inside Ubuntu/WSL).

It starts the local studio server on `http://127.0.0.1:8765` and opens it in a clean standalone app window (Microsoft Edge or Chrome). Close the minimized server window when you're done.

## What to expect on 16 GB RAM

- **Light browsing, editing & Cloud Render** (~80 MB RAM) keeps your laptop cool and responsive—even while GitHub Actions records Jett and encodes 1080p video in the cloud.
- **Low-RAM local mode (on by default)** runs **1 Chromium renderer worker** (`RENDER_WORKERS=1`) and isolates the ONNX voice scorer (`VOICE_LOW_RAM=1`) in a short-lived subprocess, cutting peak RAM by **~2–3 GB** with **100% identical 1080p / 30 fps / CRF 18 quality**. Close Ollama first to free another ~5.5 GB.
- **One heavy job at a time** is enforced automatically, and clicking **Stop cleanly** keeps every finished voice line and rendered shot.
- **Privacy:** the Studio server listens strictly on `127.0.0.1` (never your phone or local network). When using **Cloud Render** on a public repo, safe script/storyboard text is pushed to the `films` branch, while `performance.json`, secrets, backups, and media stay strictly local.

