# Ultron 0.4 — local, permissioned co-producer & repository agent

Ultron is a single permissioned agent that sits above the Long-form Documentary Engine. It works in the terminal (`python3 -m ultron`) and inside the **Local Documentary Studio App** (`studio/`).

## What it can do

- **Repository & playbook oversight:** list, read, and search UTF-8 files (including `docs/PRODUCTION_CHECKLIST.md`, `docs/KEYWORDS.md`, `docs/MONETIZATION.md`, and `docs/RETENTION_NOTES.md`), inspect Git status/diff summary, and run `bash tests/check.sh` after approval.
- **Targeted code & playbook editing:** `edit_file` and `write_file` show a unified diff and require per-operation approval (they still refuse `episodes/`, `library/`, secrets, and symlinks).
- **Episode oversight & coaching:** `episode_status` lists all films, next steps, SEO/feedback flags, and local-only `performance.json` metrics; `episode_insights` reports story metrics, grades, low voice scores, `say.json` overrides, shot variety, pop count, `seo.json`, `feedback.md`, `performance.json`, production checklist readiness, playbooks, and retention notes; `check_episode` runs `claims.py`, `check_scenes.py`, and `story.py`.
- **Approval-gated studio editing:** `edit_episode_file` edits only `script.md`, `say.json`, `sound.json`, `scenes.js`, `loops.md`, `feedback.md`, or `seo.json` (creating `say.json`, `loops.md`, `feedback.md`, or `seo.json` if missing), validates JSON schemas before asking, shows a diff preview, saves a timestamped backup in `episodes/<id>/.ultron-backups/`, and writes atomically.
- **Approval-gated pipeline steps:** `run_episode_step` runs only `plan` (storyboard & upload packaging via `tools/auto.py --until shots`), `lines`, `voice`, `produce`, `qc`, or `stills` (with validated shot numbers).
- **Provider toggle:** local **Ollama** (default `http://127.0.0.1:11434/v1` — works smoothly with Windows 11 WSL2 mirrored networking) or **Google Gemini** (`GEMINI_API_KEY`, OpenAI-compatible endpoint).
- **Persistent per-episode memory:** saves conversation history under `.ultron_sessions/` (gitignored) with automatic rollback on failed turns and trimming on long sessions.

## File conventions Ultron enforces

- `say.json` — Jett narrator pronunciation overrides only (`{"written": "spoken"}`). Never SEO metadata.
- `seo.json` — YouTube metadata (`title`, `description`, `tags`, `target_keywords`, `pinned_comment`, `thumbnail_idea`).
- `feedback.md` — Audience comments, viewer questions, and sequel ideas.
- `performance.json` — Local-only, gitignored YouTube metrics (`published_date`, `youtube_url`, `views`, `ctr_pct`, `avg_view_pct`, `subs_gained`, `revenue_usd`, `notes`).

## What it cannot do

- Run arbitrary shell commands or install packages.
- Read secret files or Git internals.
- Delete episodes, commit, push, open PRs, upload videos to YouTube, publish, spend money, or change repository settings.

## Setup

Python 3.12+; no extra Python dependencies.

```bash
# Default: private local Ollama (127.0.0.1:11434/v1)
ollama pull qwen2.5-coder:7b
python3 -m ultron
python3 -m ultron --episode 001-big-four

# Optional: Gemini free tier (sends what Ultron reads to Google's API)
export GEMINI_API_KEY=...
python3 -m ultron --provider gemini --episode 001-big-four
```
