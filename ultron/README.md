# Ultron 0.3 — local, permissioned co-producer & repository agent

Ultron is a single permissioned agent that sits above the Long-form Documentary Engine. It works in the terminal (`python3 -m ultron`) and inside the **Local Documentary Studio App** (`studio/`).

## What it can do

- **Repository oversight:** list, read, and search UTF-8 files, inspect Git status/diff summary, and run `bash tests/check.sh` after approval.
- **Targeted code editing:** `edit_file` and `write_file` show a unified diff and require per-operation approval (they still refuse `episodes/`, `library/`, secrets, and symlinks).
- **Episode oversight & coaching:** `episode_status` lists all films and next steps; `episode_insights` reports story metrics, grade summaries, low voice scores, `say.json` overrides, shot variety, pop count, and retention notes; `check_episode` runs `claims.py`, `check_scenes.py`, and `story.py`.
- **Approval-gated studio editing:** `edit_episode_file` edits only `script.md`, `say.json`, `sound.json`, `scenes.js`, or `loops.md` (creating `say.json` or `loops.md` if missing), validates JSON before asking, shows a diff preview, saves a timestamped backup in `episodes/<id>/.ultron-backups/`, and writes atomically.
- **Approval-gated pipeline steps:** `run_episode_step` runs only `lines`, `voice`, `produce`, `qc`, or `stills` (with validated shot numbers).
- **Provider toggle:** local **Ollama** (default, 100% private & offline) or **Google Gemini** (`GEMINI_API_KEY`, OpenAI-compatible endpoint).
- **Persistent per-episode memory:** saves conversation history under `.ultron_sessions/` (gitignored) with automatic rollback on failed turns and trimming on long sessions.

## What it cannot do

- Run arbitrary shell commands or install packages.
- Read secret files or Git internals.
- Delete episodes, commit, push, open PRs, upload videos to YouTube, publish, spend money, or change repository settings.

## Setup

Python 3.12+; no extra Python dependencies.

```bash
# Default: private local Ollama
ollama pull qwen2.5-coder:7b
python3 -m ultron
python3 -m ultron --episode 001-big-four

# Optional: Gemini free tier (sends what Ultron reads to Google's API)
export GEMINI_API_KEY=...
python3 -m ultron --provider gemini --episode 001-big-four
```

Interactive commands:
- `/episodes` — list all episodes and next steps.
- `/episode <id>` — switch persistent memory to an episode.
- `/insights <id>` — show story, grade, voice, and shot insights.
- `/provider <ollama|gemini>` — switch between local Ollama and Gemini.
- `/history` — show turn/message count in the current session.
- `/reset` — clear and delete the current session file.
- `/help`, `/exit`.

## Safety model

The model has no shell. It can call only twelve fixed tools. Every write, edit, test run, and studio pipeline step requires fresh interactive approval. Backups are saved inside `episodes/<id>/.ultron-backups/` before every episode file edit.
