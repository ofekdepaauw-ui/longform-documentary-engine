# What leaves this computer

State: 28 Dec 2026, checked in the code. "Your script" means the text of a film nobody has seen yet.

## In short

| Service | Your script | Research | Pictures, voice, film | Key or name | Off switch |
|---|---|---|---|---|---|
| **Google Gemini** (free) | **yes, this film's** | yes, automated mode | no | API key, in a header | `--no-ai`, or no `GEMINI_API_KEY` |
| **A chatbot you paste into** | yes, what you paste | yes, automated mode | no | your own account | don't paste |
| **Wikipedia and linked pages** | no | they see what we look up | no | none | ready-made mode |
| **GitHub** | yes, stored | yes, stored | the finished film, if you use the button | your account, secrets | run on your computer; the repository itself stays there |
| **Hugging Face** | no | no | no | none | `HF_HUB_OFFLINE=1` after the first download |
| **PyPI, PyTorch, npm, nodejs.org, Playwright, Ubuntu** | no | no | no | none | only setup.sh uses them |
| **YouTube, public pages** (`research/*.py`) | no | channel names and search words | no | none | don't run them |
| **YouTube Studio**, through Claude in Chrome (skills yt-retention, yt-stats, yt-reply) | no | no | no; Claude sees your channel's numbers and comments, and replies are posted only after your yes | your own signed-in Chrome, no password asked | disconnect Claude in Chrome |
| **Claude** | yes, what you work on | yes | what it looks at | your account | the no-Claude way |
| **Google Drive** | no code here uses it | no | only if you or Claude put them there | your account | don't |
| **Ultron (`ultron/`)** | only what it reads if using Gemini or a remote endpoint | only what it reads if using Gemini or a remote endpoint | no | `GEMINI_API_KEY` (auto-default when set) or `ULTRON_API_KEY` | switch to Local Ollama or unset `GEMINI_API_KEY` |
| **Studio App (`studio/`)** | stays on this laptop unless you click **Render in Cloud** (`studio/cloud.py` runs `tools/gate.py` first and pushes safe text files only via HTTPS or `gh` — never `performance.json`, `.ultron-backups`, secrets, or media) | triggers `research/topics.py` & `research/audit.py` (public YouTube pages) only when you click scan | stays on this laptop unless rendered via GitHub Actions Release; HTTPS asset downloads follow redirects only to `.githubusercontent.com`, `.github.com`, or `.amazonaws.com` and strip `Authorization`, `Cookie`, and `Proxy-Authorization` headers | per-run CSRF token; optional Gemini API key & fine-grained GitHub token saved privately outside Git in `%APPDATA%\DocumentaryStudio\settings.json` (or `~/.config/documentary-studio/settings.json` on POSIX, `0600`) via `studio/settings.py` (never returned to the UI), or `gh` login | loopback-only (`127.0.0.1`); Cloud Render only runs when you click it; clear saved keys anytime in **System & Setup** |
| **Optional Fast Voice (`engine/voice_fast.py`)** | no | no | no; downloads pinned Kokoro-82M ONNX model (`kokoro-v1.0.onnx` `7d5df8ec…`) and `voices-v1.0.bin` (`bca610b8…`) from `thewh1teagle/kokoro-onnx` over HTTPS with exact SHA-256 checks and header-stripping redirects | none | choose **Jett** (default) instead of **Fast Voice** |

Made on this computer, sent nowhere: Jett's voice, the check of the recordings (Whisper, UTMOS), pictures, thumbnails, music and mix, quality checks. There is no paid provider, no picture, video or voice service, and no analytics in this repository.

## Google Gemini (`tools/brain.py`)

**The one to know about.** On the free tier Google may use what you send to improve its products, and people may read it; its [terms](https://ai.google.dev/gemini-api/terms) say not to send sensitive or confidential information to it (read 28 Dec 2026). So a script made or packaged with the free key is not a secret from Google. The paid tier has other terms; we don't use it.

1. **Sent.** Automated: the topic, the text of the sources, facts, plan, the drafts and grades, then the finished script in parts, plus our writing rules. Ready-made: your script (once whole for the packaging, once in parts for the shot list) and the facts in `claims.json` if you gave one.
2. **Why.** To write and grade (automated only), to choose the pictures, to write the description and thumbnail ideas.
3. **Unpublished scripts:** yes, of the film being made. Never of another film.
4. **Research:** the sources of this film, automated mode only.
5. **Your files:** no picture, sound or film. Only text that the code puts in the question; no folder is ever sent.
6. **Key and names:** the key goes in a header to `generativelanguage.googleapis.com` only; redirects are refused. No name, email or repository name. Google sees the address of the computer (GitHub's, when run there).
7. **Logged:** the model's name and errors. Not the key, not the question.
8. **Kept:** answers in `episodes/<name>/answers/`. At Google: their terms.
9. **Off:** `--no-ai`, or take the key away.
10. **When it is down:** other Gemini models are tried, with pauses; then the question waits in `ask/` for you. Nothing is lost.

## A chatbot you paste into

The same questions as above, but you see each one first and you choose the service. Its own terms count; most have a setting against training on your chats. On GitHub the question is also shown on the run's page, to people who can see the repository. If none is available the film waits.

## Web pages (`tools/webfetch.py`)

1. **Sent:** names of articles to Wikipedia, then ordinary page requests to Wikipedia, the official and press pages it links to, and your `--links`.
2. **Why:** sources. 3 to 5. **No scripts, no research documents, no files.** But the names of the articles show what the film is about.
6. **Identifiers:** `documentary-research/1.0` as the program name and the computer's address. No cookies, no login, no contact address.
7. and 8. Addresses are shown in the log, without anything after a `?` when a page is refused; the text is kept in `sources.json`.
9. **Off:** ready-made mode can't do this at all. 10. **Down:** the page is skipped; with no source at all it stops and says so.

## GitHub

1. **Stored there:** all code, scripts, research, answers. With the **Make a video** button also: recordings in the cache (GitHub removes them after 7 days unused), the finished film as a release. 2. **Why:** storage, and a computer to run on. 3. to 5. **Yes** to all three.
6. **Keys:** `GEMINI_API_KEY` as a repository secret, given to one step. The run's own token is given to the two steps that save.
7. **Logged:** the topic, titles of sources, the score, and file names. Job logs and summaries are visible to everybody who can see the repository, and are kept 90 days unless you change it.
9. **Off:** run on your own computer. 10. **Down or out of minutes:** the same command works on your computer.
- **When this repository is public** (the owner's choice, 29 Dec 2026), everybody can read every script, also earlier versions and films not yet on YouTube, plus run logs, question pages and finished films under Releases. Secrets stay hidden.
- Commits carry the author's email address; eight carry a personal one (see SECURITY_AUDIT.md, "Git history").

## Downloads

Hugging Face (`engine/voice.py`, `voice_score.py`), PyPI, download.pytorch.org, github.com (one library), registry.npmjs.org, nodejs.org, Playwright's browser server and Ubuntu's package server only learn the computer's address and which file is wanted. Hugging Face's usage statistics are switched off for the narrator. If they are down, setup stops; an installed narrator keeps working with `HF_HUB_OFFLINE=1`. `tests/check.sh` sends the names and versions of packages to PyPI and npm. Secret scanning is done here; nothing is uploaded for it.

## YouTube

`research/audit.py` and `topics.py` read public pages with yt-dlp, without a login. YouTube sees the channels and search words. **No code here can upload.** You do that by hand.

## Claude and its plugins

When you work with Claude, it reads the files the work needs; your Claude privacy settings apply. `.claude/settings.json` names five outside plugin packs. Skills with paid services (Atlas Cloud, Higgsfield, GPT Image) are not to be used, see CLAUDE.md. claude-video-vision uses Gemini to watch films only if its key is set; otherwise it works locally.

## What was reduced on 28 Dec 2026

- The question for a new script used to carry a long piece of `episodes/002-fake-billion/script.md`, an unpublished film. It now carries `docs/STYLE_SAMPLE.md`, a test text.
- The question for a topic used to list the titles of all our films. That check now happens on this computer.
- The owner's thumbnail choices and film titles are taken out of the rules before they are sent.
- Ready-made mode sends no research and has no way to.
- Redirects can no longer carry the Gemini key to another address.
- Hugging Face statistics are off.

Not provable: what a service does with data after it receives it.
