# Long-form documentary engine: working notes for Claude

`PROJECT_MASTER_BRIEF.md` is the source of truth. The owner's later decisions win over it:
- 27 Dec 2026: no ChatGPT review any more. A fresh Claude session that didn't write the script grades it.
- 27 Dec 2026: free tools only. Nothing that costs money or credits without a new yes from the owner.
- 27 Dec 2026: the Shorts repo is separate. Don't change it for this project; copying ideas or files from it is fine.
- 27 Dec 2026: niche = fraud and collapse stories plus the powerful companies people already pay. Video 1: "Four firms check the world's books. Who checks them?"
- 27 Dec 2026: narrator = "Jett" (ZONOS3-Mini preset, from the Shorts repo), acting every line: excited, afraid, dramatic, sad.
- 27 Dec 2026: cut-paper look with light effects, **bright and saturated** (LIFT / GRADE / EDGE in `engine/stage.js`), and one lead character, Tally, in every video.
- 27 Dec 2026: sample version 2 approved (look and Jett's voice). Next gate: the full script of `episodes/001-big-four`.

Evidence and ratings: `NICHE_VALIDATION.md`. Design and order of work: `ARCHITECTURE.md`. Build only the step we're on.

## Always
- The owner approves the topic, the script, the 60-second sample, the final video and every upload.
- Every fact in a script points to a source. Living companies: court findings, regulator decisions, filings or attributed claims only.
- The investigator is a cartoon who tells stories and never gives financial advice.
- `python3 tools/claims.py episodes/<id>` checks that every number in `script.md` has a source in `claims.json`.
- Run `python3 tools/gate.py` before a push (it looks for keys).
- Keep verified facts, estimates and guesses apart.

## Making the picture and sound
1. `episodes/<id>/script.json`: one line = text, mood, speed (`rate`), loudness (`gain`), pause, which take to prefer (`pick`: wide = lively, flat = restrained), source. `say` = how to read it aloud when that differs.
2. `python engine/voice.py episodes/<id>` records what is missing (add line numbers to redo those). It rejects takes that are cut off or misheard and keeps the most natural ones; scores are in `voice/report.txt`. No pitch effects (owner heard them as unnatural, 27 Dec). Rates above 15 often cut the last word.
   - One recording process at a time: two run out of memory. About 40 s per line on 4 cores.
   - Main Python: torch 2.16.0, torchaudio 2.11.1 (`--no-deps`), transformers at commit 4e8ef13, accelerate 1.16.0, zyphra-textnorm 0.4.3, faster-whisper 1.2.1, praat-parselmouth 0.4.7, librosa, soundfile.
   - `SCORER_PY` = a second Python with torch 2.6.0, librosa, soundfile (for `engine/voice_score.py`).
3. `episodes/<id>/scenes.js`: shots hang on the spoken words (`T(line)`, `said(line, 'word')`), so a new voice take never breaks the timing.
4. `node engine/render.js episodes/<id> --stills 3,12,40` (needs `NODE_PATH=$(npm root -g)`), tile the stills into ONE sheet, look, fix, then render without `--stills`.
5. `python3 engine/mix.py episodes/<id>`: music and effects from `sound.json`, -14 LUFS, writes `credits.txt` for the description.

Tally's moods: `library/tally/scenes.js`. Don't restyle Tally between videos.
