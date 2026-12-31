# Running Documentary Studio Locally on Windows 11 (16 GB RAM)

**Documentary Studio** turns this repository into a calm, desktop-style app that runs **only on your laptop** (`127.0.0.1`). It uses **zero GitHub Actions minutes** and sends nothing to the internet unless you deliberately switch Ultron to Gemini or run automated web research.

## One-time setup

1. **Install WSL2 with Ubuntu 24.04** (open PowerShell as Administrator):
   ```powershell
   wsl --install -d Ubuntu-24.04
   ```
   Restart your laptop when asked.

2. **Give WSL2 the right memory budget for a 16 GB laptop.**
   Create `C:\Users\<YourName>\.wslconfig` with:
   ```ini
   [wsl2]
   memory=12GB
   swap=8GB
   processors=4
   networkingMode=mirrored
   ```
   Then run `wsl --shutdown` once in PowerShell. This leaves ~4 GB for Windows while giving Jett enough room to load smoothly, and lets Ubuntu reach Windows **Ollama** directly on `127.0.0.1:11434`.

3. **Install the engine inside Ubuntu (once, ~8 GB disk):**
   ```bash
   cd ~/longform-documentary-engine
   bash setup.sh
   ```
   *(Keeping the repo inside Ubuntu's home folder `~/longform-documentary-engine` avoids Windows permission issues and makes audio/video rendering noticeably faster.)*

4. **Optional — set up Ultron's AI brain & live YouTube research:**
   - **Private & offline (default):** install [Ollama](https://ollama.com) on Windows or inside WSL, then run:
     ```bash
     ollama pull qwen2.5-coder:7b
     ```
   - **Gemini API key (recommended for storyboarding/packaging on 16 GB RAM):** save it once privately outside Git (never committed):
     ```bash
     read -rs -p "Paste Gemini API key: " K && echo "" && printf 'export GEMINI_API_KEY=%q\n' "$K" > ~/.studio_secrets && chmod 600 ~/.studio_secrets
     ```
     Both `launch-windows.bat` and `studio.sh` load `~/.studio_secrets` automatically. Inside the Studio sidebar, you can switch between **Local Ollama** and **Gemini** anytime.
   - **Live YouTube Research & Growth scans (optional):**
     ```bash
     python3 -m pip install --break-system-packages yt-dlp
     ```

## Daily use

Double-click **`launch-windows.bat`** (or run `bash studio.sh` inside Ubuntu/WSL).

It starts the local studio server on `http://127.0.0.1:8765` and opens it in a clean standalone app window (Microsoft Edge or Chrome). Close the minimized server window when you're done.

## What to expect on 16 GB RAM

- **Light browsing & editing** (library, scripts, pronunciation fixes, sound previews, Ultron chats via Gemini) feels instant.
- **Voice recording (Jett)** peaks near **11 GB RAM** while loading—close heavy browser tabs first, and expect your laptop to feel busy while recording.
- **Rendering** keeps CPU cores busy; the app enforces **one heavy job at a time** so it never crashes your laptop.
- You can click **Stop cleanly** at any time—finished voice lines and rendered shots are saved and skipped on the next run.
- **Privacy:** the server listens strictly on `127.0.0.1` (your laptop only, never your phone or local network).
