# Handoff for an independent review

You get a ZIP without scripts, research, thumbnails, films and Git history. Paths in it are the real ones. Start with SECURITY_AUDIT.md for findings; this file says what to doubt.

## What was changed and why

| File | Change | Why |
|---|---|---|
| `tools/webfetch.py` (new) | guarded reader of web pages, standard library only | SSRF, redirects, DNS, size and time |
| `tools/episode.py` (new) | film folder check, whole-or-nothing writes, one run per film, `episode.json`, stage log | path tricks, half files, double runs |
| `tools/ready.py` (new) | turns a finished script into the engine's form | ready-made mode |
| `tools/auto.py` | `start()` chooses the mode, `write_automated()` is mode A up to the script, `make()` is everything after it for both; safer page reader; less data in questions; film copied through a `.part` file | the feature, privacy, reliability |
| `tools/brain.py` | no redirects, capped replies, checked model name, whole writes, `ONLY` and `OFFLINE` locks, useless and outdated answers step aside | key safety, mode lock, resuming |
| `tools/run.py` | crash-safe renumbering, "done" is taken back before a step starts, clear errors | data loss |
| `tools/lines.py` | clear errors instead of crashes | reliability |
| `tools/gate.py`, `.githooks/`, `.gitignore` | more key formats, commit check | secrets |
| `engine/voice.py`, `voice_score.py` | models fixed to a commit, one checked by SHA-256 | supply chain |
| `setup.sh`, `requirements/`, `package*.json` | exact, checked installs | supply chain |
| `make-video.yml` | rights per job, pinned actions, mode field | least rights, feature |
| `checks.yml`, `tests/` (new) | 54 tests and five scans | regressions |

Not touched on purpose: `engine/render.js`, `stage.js`, `page.html`, `library/pieces.js` (any change makes every film draw again), all episodes, thumbnails, music, `.claude/settings.json`.

## Decisions

1. **No new runtime dependency.** `http.client` lets the code connect to the address it checked while the certificate is checked for the name. That is the point where `requests` and `urllib` make DNS safety hard.
2. **The mode is a lock, not only a branch.** Ready-made mode switches the fetcher off and lets the AI layer accept only questions named `7-shots*` and `8-package*`. A later mistake in `auto.py` then ends in an error, not in a silent call.
3. **The mode is stored** in `episode.json`. A folder with a script and no mode is refused, not guessed.
4. **AI in ready-made mode:** the shot list and packaging still need a model or a person. `--no-ai` leaves both to a person.
5. **One small state file, no database.** Every stage is safe to run again and skips what is there.
6. **Dense code style** is the house style and was kept.

## Tests

`bash tests/check.sh --install` runs everything. Results on 28 Dec 2026, Linux, Python 3.13, Node 22:

| Check | Result |
|---|---|
| Unit tests (54): fetcher 10, ready-made and automated mode and page reading 25, runs, files and AI answers 13, workflows 6 | pass |
| `tools/gate.py`, its self-test, all tracked files | pass, no keys |
| gitleaks 8.30.1, whole history, all branches | pass, no leaks |
| pip-audit, four lists | pass; torch 2.6.0 is left out of the list and named as an exception |
| npm audit | pass |
| ruff (errors, unused code, security rules), Python and Node syntax, shell syntax | pass |
| The same from a fresh clone with `--install`, as GitHub would do it | pass |
| Real film, ready-made mode, three lines: real voice, drawing, mix, checks, thumbnails | pass, 6.5 minutes; second run 4 seconds, nothing made again |
| Two films made before the change, run again in automated mode with their stored answers | script, shots, voice, picture and mix all "up to date", no file in Git changed; stopped by hand while the final copy was being encoded again |
| Both Python environments installed from nothing with the new lists | pass |

Network, AI, voice, drawing and ffmpeg are stand-ins in the unit tests. The local film test used the real ones, with answers typed in for the AI.

## Not tested

- The changed workflow on GitHub itself. YAML, rights, pins and the script of the first job were tested here. `checks.yml` may fail to start for the billing reason in SECURITY_AUDIT.md.
- `setup.sh` in one go on a clean Ubuntu. Its parts were: Node download with right and wrong fingerprint, both Python installs, `npm ci`. Not: `apt-get`, the browser download, ARM.
- Real Gemini answers after the change. The request is the same; only the opener differs, and the last real run was before it.
- Windows without WSL (there is no file lock there), macOS.
- A 10-minute film from start to end after the change.

## Known limits

- The page reader was rewritten; on odd pages it may choose slightly different text than before.
- Behind a proxy the DNS protection is weaker (see the docstring of `webfetch.py`).
- The lock works on one computer. Two GitHub runs are kept apart by the workflow's `concurrency`, but GitHub and a home computer can work on the same film at once.
- Ready-made mode checks form, not facts.
- The engine makes no subtitle file; YouTube makes its own.

## Please try to break

1. `public()` and `parse()` in `webfetch.py`: is there an address form that `getaddrinfo` and the check read differently?
2. `connect()`: any way to a second DNS lookup without a proxy?
3. `carry()` in `run.py`: a crash or a full disk at any point.
4. `prepare()` in `ready.py`: a normal script it damages, or words it drops without saying so.
5. `made()` in `episode.py`: work done by hand that would still be overwritten.
6. `clean()` and `build()` in `auto.py`: an AI answer that reaches `scenes.js` as code.
7. The write job: a way for text in a commit or the form to become a command.
8. PRIVACY_INVENTORY.md against the code: anything sent that is not listed.
