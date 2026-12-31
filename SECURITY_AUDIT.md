# Security audit, 28 December 2026

**In short:** no key or password was found in the files or in any commit, so nothing needs to be rotated. The web fetcher was really open to abuse and is replaced. GitHub jobs had more rights than they need, and setup ran an unchecked script as administrator; both are fixed. Nothing suggests that any of it was ever abused.

## Scope and method

All of this repository at commit `ee4d066` and its whole history (all branches and pull requests, 56 commits). Read by hand: `tools/`, `engine/`, `research/`, `setup.sh`, the workflow, `.gitignore`, `.claude/settings.json`. Tools, all run on the working computer: gitleaks 8.30.1, pip-audit 2.10.1, npm audit, ruff 0.17.8 and bandit 1.9.4, plus our own tests. Nothing was uploaded to a scanner. No attack was run against a real service.

Not looked at: the separate Shorts repository, the settings behind the GitHub login (collaborators, deploy keys, webhooks, Actions settings: this session has no access), the insides of the model files.

**How bad** is judged for the repository as it was on that day: private, one owner, no server. The owner chose on 29 Dec to make it public. Then scripts and logs can be read by everybody, but only people with write access can start the film workflow, and a stranger's pull request gets read rights and no secrets.

## Confirmed and fixed

| # | Finding | Severity | Where |
|---|---|---|---|
| 1 | Web fetcher opened any address: `file://`, this computer, private networks, cloud metadata, and followed redirects anywhere | **High** as code, **medium** here | `tools/auto.py` `fetch()` |
| 2 | Setup ran a downloaded NodeSource script as administrator, unchecked | **High** if that server is taken over | `setup.sh` |
| 3 | Every GitHub job could write to the repository, and the token stayed in the job's git settings | Medium | `make-video.yml` |
| 4 | Actions by tag (`@v4`), which their owner can move | Medium | `make-video.yml` |
| 5 | A piece of an unpublished script and the titles of all films were sent to Gemini with unrelated films | Medium (privacy) | `tools/auto.py` |
| 6 | Voice models by name only; one of them (`utmos.jit`) can run code when opened | Medium | `engine/voice*.py` |
| 7 | A redirect from Google's address would have carried the Gemini key along | Low | `tools/brain.py` |
| 8 | A crash during renumbering could mix up the narrator's recordings; half-written files were taken as finished | Medium (data loss) | `tools/run.py` |
| 9 | Two runs on one film could overwrite each other; `scenes.js` and `sound.json` changed by hand were overwritten | Medium (data loss) | `tools/auto.py`, `run.py` |
| 10 | A link in `episodes/` could lead reads and writes elsewhere; `run.py` accepted any folder | Low | `tools/run.py`, `lines.py` |
| 11 | A web page built for it could keep the page reader busy for hours | Low | `tools/auto.py` `page_text()` |
| 12 | setuptools 78.1.0 with published holes in both voice installs | Low | installs |
| 13 | Installs were not repeatable, and one could not work: librosa 1.1.0 has no build for Python 3.12, which GitHub used | Medium (reliability) | `setup.sh`, `make-video.yml` |
| 14 | The key check knew few kinds of keys and skipped files over 2 MB | Low | `tools/gate.py` |

### 1. Web fetcher
**Could it be used?** By somebody who may start the workflow or edit a page our sources link to. Wikipedia pages can be edited by anybody, but their links were filtered to known official and press sites, so in practice through an open redirect on such a site or through `--links`. On GitHub's machines a hit would have put the answer in `sources.json` and sent it to Gemini. **Impact:** reading local files or internal pages.
**Now** (`tools/webfetch.py`, no new dependency): only http and https on ports 80 and 443; no name and password in an address; the name is looked up once, every address must be public, also inside IPv6 forms, and the connection goes to that checked address with the certificate checked for the name, so a changed DNS answer has no effect; every redirect is checked the same way, at most 5, never from https to http; 15 seconds of silence, 45 seconds and 3 MB in all; text pages only; log lines without passwords or what follows `?`.
**Checked:** `tests/test_webfetch.py`: odd number forms, IPv6 forms, tricks with `@` and `\`, redirects to this computer, to metadata and to files, a DNS answer that changes, a server that drips. Real pages still load.
**Limit:** behind a proxy (`HTTPS_PROXY`) the proxy looks the name up again, so there the DNS protection is only a first filter. GitHub's machines and an ordinary home connection have no proxy.

### 2, 6, 12, 13. Installs
Node now comes from nodejs.org and is refused unless its SHA-256 is the one in `setup.sh`. Python packages are exact, all of them, with `--no-deps`, and torch comes from its own index alone, so no index can slip in a package of the other. Playwright comes through `package-lock.json` with fingerprints, without install scripts. Models are fixed to a commit; `utmos.jit` is also checked by SHA-256 before it is opened.
**Checked:** wrong fingerprint refused, right one installs; both Pythons installed from scratch with the new lists; the narrator model and Whisper load at the fixed versions; the same recording gets the same score (4.39) as before; pip-audit clean apart from the exception below.

### 3, 4. GitHub
All jobs may only read. Two may write because they must: `write` commits the script, `film` makes the release. The voice job, which runs the most outside code, can't. Checkout leaves no token behind; the two steps that save get it, and `GEMINI_API_KEY` goes to one step. Every action is GitHub's own, pinned to the commit of its release (checked against the tags in the `actions/*` repositories):

| Action | Version | Commit |
|---|---|---|
| checkout | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| setup-python | v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| setup-node | v7.2.0 | `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce` |
| cache | v6.1.0 | `55cc8345863c7cc4c66a329aec7e433d2d1c52a9` |

What is typed in the form reached the shell only as variables; that was already right, and is now tested with hostile text. No `pull_request_target`. Artifacts are not used; recordings sit in the cache.
**Checked:** `tests/test_workflows.py`. **Not checked:** a full run on GitHub, because GitHub refused the voice job over a failed payment or spending limit.

### 5, 7. Gemini
See PRIVACY_INVENTORY.md. **Checked:** tests that no title, script or thumbnail words of our own films are in the questions, that redirects are refused and that the key never shows in an error.

### 8 to 11. Files, runs, text
Files are written whole or not at all. Renumbering writes its plan first; a test stops it at every single file operation and the next run always ends right. One run per film at a time. Film names allow only small letters, digits and hyphens; links are refused. Files changed by hand are kept. Page and script reading go over the text once.
**Checked:** `tests/test_run.py`, `tests/test_ready.py`.

### 14. Keys
`tools/gate.py` now knows Google, OpenAI, Anthropic, ElevenLabs, GitHub, GitLab, AWS, Slack, Stripe, Hugging Face, Replicate, npm, PyPI, DigitalOcean, Telegram, Discord, login tokens, private keys, addresses with a password, and anything long and random that is called key, secret, token or password (that last rule covers Runway and others without a fixed form). It never prints the key. `.githooks/pre-commit` runs it before a commit, `.github/workflows/checks.yml` runs it and gitleaks on every pull request.

## Found in my own changes (second review)

| Attack | Result |
|---|---|
| 13 ways round the address check: number forms, IPv6 forms, redirects, DNS, `@`, `\` | refused |
| Names like `../..`, `$(id)`, `a;ls`, a line break, links | refused |
| Hostile text in every field of the GitHub form | never run as a command |
| Script of 150,000 stars, brackets or open comments | **took 90 seconds and more; fixed**, now under 5 |
| Web page of 3 MB of open tags | **same weakness in the old reader; fixed** |
| Ready-made mode asked to research or write | refused in two places |
| Three useless AI answers | **blocked the film for good until deleted by hand (old behaviour); fixed** |
| Better wording of a question made finished answers count as old | **my own mistake, found on an older test film; fixed** |
| Script edited after the shot list was made | **old shot list was used (old behaviour); fixed** |

## Theoretical, or accepted

- **torch 2.6.0** in `~/scorer` has published holes. Newer versions can't open the UTMOS model. It opens only that one checked file and our own recordings, in its own folder. Accepted; replace the scorer when there is a better one. **Resolved 31 Dec 2026:** `~/scorer` and `requirements/scorer.txt` were removed; `engine/voice_score.py` now runs the MIT-licensed `utmos22_strong.onnx` (pinned revision, SHA-256 verified) on `onnxruntime` inside `~/jett`.
- **Text in sources that gives the AI orders** (prompt injection): the model has no tools, and code checks its answers: quotes must be word for word in the source, shots only of known kinds with plain values. A source can still make a script worse or unfair. Reading the film before upload is the defence.
- **`transformers`** is one commit of its own repository, checked by SHA-256; pip-audit can't look it up.
- **Python packages** are exact but without fingerprints; PyPI does not let a version be replaced.
- **The drawing server** listens on this computer only, while drawing, on a random port, and can serve files of this folder to other programs here.
- **ffmpeg, Chromium's libraries** come from Ubuntu and follow its updates.
- **SHA-1** marks changed files in `run.py`; it protects nothing.

## Git history

- **No key or password in any commit** (gitleaks and our own patterns). No `.env` or login file was ever committed.
- **Deleted but still in history:** only `thumbs/001-big-four/scenes.js` and `thumbs/001-big-four/voice/lines.json`, not sensitive. Every older version of every script is there as well, which is normal and one more reason to stay private.
- **Email:** 8 commits carry the owner's personal Gmail address. Harmless while private. Removing it means rewriting history: not done, not advised.
- 61 commit texts link to Claude sessions; those links open only for their owner.
- **Size:** 14 MB, mostly music and effects the films need. Nothing to clean. No ignored file is tracked.
- Finished films, recordings and previews are ignored; `.gitignore` now also covers `.env` variants, key files, cookies, virtual environments and editor files.

## For the owner

1. **Rotate:** nothing.
2. **GitHub billing:** https://github.com/settings/billing says why the voice job was refused.
3. **Look once** at who has access: https://github.com/ofekdepaauw-ui/longform-documentary-engine/settings/access
4. **Two-step login** on GitHub and Google, if it isn't on.
5. **Actions settings** (https://github.com/ofekdepaauw-ui/longform-documentary-engine/settings/actions): choose "Read repository contents" as the default. The workflows name their own rights, so nothing breaks.
6. **Branch protection** is free once the repository is public. On since 29 Dec 2026: main takes changes through a pull request only, so the film workflow saves its work on the branch `films`.
7. **Claude plugins:** `.claude/settings.json` loads five outside plugin packs. **Updated 31 Dec 2026:** all five GitHub marketplaces are now pinned to exact 40-character commit SHAs (`ref`; requires Claude Code v2.1.324+). Remove any pack you don't use; re-pin intentionally to update.
