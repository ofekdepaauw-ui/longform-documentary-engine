# Long-form documentary engine: working notes for Claude

`PROJECT_MASTER_BRIEF.md` is the source of truth. The owner's later decisions win over it:
- 27 Dec 2026: no ChatGPT review any more. A fresh Claude session that didn't write the script grades it.
- 27 Dec 2026: free tools only. Nothing that costs money or credits without a new yes from the owner.
- 27 Dec 2026: the Shorts repo is separate. Don't change it for this project; copying ideas or files from it is fine.
- 27 Dec 2026: niche = fraud and collapse stories plus the powerful companies people already pay. Video 1: "Four firms check the world's books. Who checks them?"
- 27 Dec 2026: narrator = "Jett" (ZONOS3-Mini preset, from the Shorts repo), acting every line: excited, afraid, dramatic, sad.
- 27 Dec 2026: cut-paper look with light effects, **bright and saturated** (LIFT / GRADE / EDGE in `engine/stage.js`), and one lead character, Tally, in every video.
- 27 Dec 2026: sample version 2 approved (look and Jett's voice). Script draft 3 of `episodes/001-big-four` approved. Finished film approved 28 Dec. Next gate: the upload.
- 28 Dec 2026: video 2 = "Could you fake a billion-dollar company?", 9 to 14 minutes, made with `docs/STORY_RULES.md`. Script and finished film approved 28 Dec. Next gate: the upload.
- 29 Dec 2026: the owner chose to make this repository public (replaces "stays private" of 28 Dec), knowing that scripts, research and logs can then be read. Never put private details of the owner or keys in it. Ask first before rewriting history, force-pushing, deleting production data, changing visibility, rotating keys, publishing, paying, or sending private data to a new service.
- 28 Dec 2026: video 4 = "How long could you hide a billion-dollar mistake?" (`episodes/004-hidden-mistake`). Finished film approved 29 Dec. Next gate: the upload. Video 3 (`episodes/003-fake-airport`): on 29 Dec the owner asked for it through the "Make a video" workflow, in ready-made mode, as a test.

**Before choosing a topic or a title, or writing or grading a script: read `docs/STORY_RULES.md`** (what made the owner's target channel, @endsanimations, break out, the hook method, and the story loop: write `loops.md` before the draft, do a skip check after it). `python3 tools/story.py episodes/<id>` measures a script against it.

**Before writing a script, also read `docs/RETENTION_NOTES.md` if it exists**: the seconds where viewers left our earlier videos, and the fix. Say in `loops.md` which ones this script avoids.

Evidence and ratings: `NICHE_VALIDATION.md`. Design and order of work: `ARCHITECTURE.md`. Build only the step we're on.

## Always
- The owner approves the topic, the 60-second sample, the final video and every upload. Scripts: an independent grade of 80+ (no category under 7) counts as approved (owner, 28 Dec 2026).
- Every fact in a script points to a source. Living companies: court findings, regulator decisions, filings or attributed claims only.
- The investigator is a cartoon who tells stories and never gives financial advice.
- `python3 tools/claims.py episodes/<id>` checks that every number in `script.md` has a source in `claims.json`.
- Run `bash tests/check.sh` before a push (tests, keys, dependencies); `python3 tools/gate.py` is the quick key check. A new workflow step: pinned action, `contents: read`, no `${{ }}` inside `run`.
- Web pages only through `tools/webfetch.py`; files of a film through `save()` and `folder()` in `tools/episode.py`. A new outside service goes in `PRIVACY_INVENTORY.md`.
- Before choosing a topic: "Choosing the format" in `docs/STORY_RULES.md`. Before writing `scenes.js`: "Signs of AI editing" there (most things are simply there; a pop is for the one thing that matters).
- Before making a thumbnail: read "Title and thumbnail" in `docs/STORY_RULES.md` (four tests, the tricks chart and the colour table). Before preparing an upload: read "Ad breaks" there, name the end screen's film and give the owner three thumbnails for YouTube's own test ("Writing the title").
- Keep verified facts, estimates and guesses apart.

## Making the picture and sound
**One command: `python3 tools/run.py episodes/<id>`** (`VOICE_PY` = the Python with the voice model). It goes from script.md to a checked film, only redoes what is out of date, and stops when Claude has to write `scenes.js` or `sound.json`. Run it in the background and read only its last lines; logs (`voice.log`, `picture.log`, `mix.log`) only when a step fails. Look at `review/sheet-N.jpg`, not at single frames. The steps, for debugging:

0. `python3 tools/lines.py episodes/<id>`: script.md -> script.json, numbers and initials spelled out. Names Jett gets wrong: `episodes/<id>/say.json`, `{"written": "spoken"}`.
1. `episodes/<id>/script.json`: one line = text, mood, speed (`rate`), loudness (`gain`), pause, which take to prefer (`pick`: wide = lively, flat = restrained), source. `say` = how to read it aloud when that differs.
2. `python engine/voice.py episodes/<id>` records what is missing (add line numbers to redo those). It rejects takes that are cut off or misheard and keeps the most natural ones; scores are in `voice/report.txt`. No pitch effects (owner heard them as unnatural, 27 Dec). Rates above 15 often cut the last word.
   - Two recorders fit in 16 GB only if the second starts after the first prints `take 0` (loading peaks at 11 GB); don't open a browser while one loads. Set `HF_HUB_OFFLINE=1` once the model is downloaded, or repeated starts get rate limited. About 40 s per line on 4 cores.
   - Main Python: torch 2.16.0, torchaudio 2.11.1 (`--no-deps`), transformers at commit 4e8ef13, accelerate 1.16.0, zyphra-textnorm 0.4.3, faster-whisper 1.2.1, praat-parselmouth 0.4.7, librosa, soundfile.
   - Naturalness scoring (`engine/voice_score.py`) runs MIT-licensed `utmos22_strong.onnx` (SHA-256 verified) on `onnxruntime` inside `~/jett`; set `SCORER_PY` only to override the Python interpreter.
3. `episodes/<id>/scenes.js`: shots hang on the spoken words (`T(line)`, `said(line, 'word')`), so a new voice take never breaks the timing.
4. `node engine/render.js episodes/<id> --stills 3,12,40` (needs `NODE_PATH=$(npm root -g)`), tile the stills into ONE sheet, look, fix, then render with `--shots`: it redraws only the shots whose code changed. That works when every shot starts at the left margin with `shot(` and its own lines are indented; helpers shared by shots start at the left margin too. Changing a helper, `library/pieces.js` or the voice redraws everything. The sample took about 4 minutes per minute of film on 4 cores.
   - Build shots from `library/pieces.js` (list its names with `grep -nE '^(const|function)' library/pieces.js | cut -c1-120`) and add a piece there once two shots need it. Don't repeat the same place and framing within 60 seconds.
   - `python3 tools/check_scenes.py episodes/<id>`: every cue word in `scenes.js` is really in the script, and not too many things pop up.
   - `node tools/cues.js episodes/<id>` lists when things land on screen; `"auto"` in `sound.json` puts sounds on those moments. Run it again after changing scenes or voice.
5. `python3 engine/mix.py episodes/<id>`: music and effects from `sound.json`, -14 LUFS, writes `credits.txt` for the description.
6. `python3 tools/qc.py episodes/<id>`: size, length, black or frozen picture, silence, loudness, contact sheets. It can't judge whether the film is good or the facts are right.

Tally's moods: `library/tally/scenes.js`. Don't restyle Tally between videos.

## Without Claude
`tools/auto.py` (28 Dec 2026, asked for by the owner) makes a whole film with a free AI model or pasted ChatGPT answers, from a topic (automated) or from a finished script (ready-made, `SCRIPT_MODE.md`; research and writing are locked there); `.github/workflows/make-video.yml` runs it, `docs/RUN_WITHOUT_CLAUDE.md` is the owner's manual. A backup for when tokens are out, not a replacement for the steps above; in this mode the script is passed by its grader, and only the upload waits for the owner.
- Shots come from `library/kit.js`, copied on top of the generated `scenes.js`; `MENU` in `tools/auto.py` is what the model may choose. A new kind of shot needs both.
- To improve a film it made: edit its `script.md` and the `shot(...K({...}))` lines, or replace a line by a hand-written shot, then `python3 tools/run.py episodes/<id>`.

## Installed skills (`.claude/settings.json`, asked for by the owner 28 Dec 2026)
- claude-video-vision: watch our own film or a reference video. Local Whisper unless a free Gemini key is set (`GEMINI_API_KEY`); never a paid backend.
- gsap-skills, motion-skills, kinetic-typography, map-animation, data-animation, youtube-video: ideas for easing, charts, maps and titles. Our engine is Canvas, so port the idea to `library/pieces.js`; don't add GSAP or Remotion to it.
- impeccable: web pages and thumbnails' layout, not the film's own look (that is fixed above).
- vox-explainer (`.claude/skills/`): Vox story arc and collage look. Its picture, voice and music steps are paid (Atlas Cloud): don't use them, use our engine.
- yt-retention, yt-stats, yt-reply (`.claude/skills/`, from a reel the owner sent 29 Dec 2026): read YouTube Studio through Claude in Chrome on the owner's laptop. Run yt-retention once a video has a retention graph. The pack's other nine (script, hook, title, thumbnail, Shorts, SEO, ideas, plan, humanizer) are left out: `docs/STORY_RULES.md` already covers most of that and would clash with them.
- claude-drawing (`.claude/skills/`): paints backdrops, props and thumbnail art with code in 83 styles, free. Not for Tally.
- bang-motion: openers, camera moves and explainer styles as a web page (GSAP; text in Indonesian). Port ideas to `library/pieces.js`. Its Higgsfield and GPT Image parts are paid: don't use them.
- More packs: `claude plugin install <pack>@motion-skills --scope project`. Each one adds text to every session, so only when a film needs it.
