# Long-form documentary engine

Turns a topic or your own finished script into a narrated cut-paper documentary: voice, pictures, music and effects, checks, three thumbnails, a title and a description. It never uploads anything to YouTube.

**Everything here can be read by everybody once this repository is public** (the owner's choice, 29 Dec 2026): scripts, research, the logs of runs, and films waiting under Releases. Keep keys in GitHub secrets, never in a file.

## Two ways to make a film

| | Automated | Ready-made |
|---|---|---|
| You give | a topic, or nothing | your finished script |
| It researches, writes and grades | yes | no, that part is locked |
| Command | `python3 tools/auto.py "your topic"` | `python3 tools/auto.py --script my-script.md` |
| On GitHub | Actions, **Make a video**, mode *automated* | the same button, mode *ready-made* |

After the script both go the same way: shot list, thumbnails, description, voice, pictures, sound, checks, `episodes/<name>/upload/`. Continue any film with `python3 tools/auto.py --id <name>`; finished work is kept. Everything about the two modes: [SCRIPT_MODE.md](SCRIPT_MODE.md).

## Setup

- **On GitHub:** add the secret `GEMINI_API_KEY` ([how](docs/RUN_WITHOUT_CLAUDE.md)). Free, no card.
- **Local laptop app (Windows 11 / Linux, zero GitHub Actions minutes):** run `bash studio.sh` (or double-click `launch-windows.bat` on Windows 11 with WSL2) — see [docs/LAPTOP_STUDIO.md](docs/LAPTOP_STUDIO.md).
- **On your own computer:** Ubuntu 24.04, Debian 13 or Windows with WSL, Python 3.12 or newer, 16 GB of memory. Then:

      bash setup.sh
      git config core.hooksPath .githooks      # refuses a commit that holds a key
      export GEMINI_API_KEY=...                # optional: without it you paste the questions into a free chatbot

Versions are exact: `requirements/*.txt`, `package-lock.json`, the Node download by its fingerprint, the voice models by their commit.

## Checks

`bash tests/check.sh --install` runs the tests, looks for keys in the files and the whole history, checks the dependencies for known holes and analyses the code. GitHub does the same on every pull request (`.github/workflows/checks.yml`). No key and no paid service is needed.

## Map

| Where | What |
|---|---|
| `studio/` | Local Documentary Studio web app (`127.0.0.1` only), with `studio.sh` and `launch-windows.bat` |
| `tools/auto.py` | the whole way for both modes; `tools/ready.py` reads your script, `tools/brain.py` asks the AI model, `tools/webfetch.py` is the only reader of web pages, `tools/episode.py` guards a film's folder |
| `tools/run.py` | from `script.md` to a checked film; also used without `auto.py` |
| `engine/` | voice, drawing, sound mix |
| `library/` | pieces to draw with, music, effects, Tally |
| `ultron/` | Ultron v0.3 permissioned co-producer & repository agent (Ollama by default, optional Gemini toggle) |
| `episodes/<name>/` | one film each |
| `docs/STORY_RULES.md` | how we choose topics, titles and thumbnails, and write scripts |

More: [security](SECURITY_AUDIT.md), [what leaves this computer](PRIVACY_INVENTORY.md), [handoff for an outside reviewer](CHATGPT_REVIEW.md), [notes for Claude](CLAUDE.md).
