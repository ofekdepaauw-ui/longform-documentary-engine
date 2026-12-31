# Cut-Paper Documentary Production Checklist

Pre-publish quality checklist tailored for this studio's **animated cut-paper narrated documentaries** (no live-action cameras or lighting). Maintain it from **Research & Growth → Strategy Playbooks** or via Ultron (`edit_file`).

## 1. Story & Hook
- [ ] Opens with a concrete curiosity hook and states the **big question within the first 20 seconds**.
- [ ] Viewer sits inside the situation (`"Could you..."`, `"How did..."`, `"Why didn't anyone stop..."`).
- [ ] Structure climbs a clear ladder — each chapter answers the prior question and opens the next.
- [ ] Contains a genuine **perspective flip between 50% and 65%** of runtime.
- [ ] Plants one **small returning object** in the opening scene and brings it back in the final beat.
- [ ] Checked `docs/RETENTION_NOTES.md` for lessons from earlier videos before locking the script.
- [ ] `tools/story.py` metrics look balanced (no bloated filler paragraphs or flat pacing).

## 2. Fact & Fairness Verification
- [ ] Every real-world claim about a living person or existing company rests on **court findings, regulator decisions, filings, or explicitly attributed allegations** (`"prosecutors say"`).
- [ ] `claims.json` quotes verified word-for-word against sources (`tools/claims.py` passes, or manually fact-checked in ready-made mode).
- [ ] No invented quotes, motives, or private feelings for real people.
- [ ] No financial advice and no actionable how-to for illegal activity.
- [ ] Reviewed `upload/check-the-facts.md` before publishing.

## 3. Voice & Pronunciation (Jett)
- [ ] `tools/lines.py` ran cleanly after the final `script.md` edit.
- [ ] Audited `voice/report.txt` for lines scoring **below `4.0` naturalness** (UTMOS ONNX) or ending abruptly.
- [ ] Added phonetic fixes for any mispronounced acronyms, foreign names, or brands in **`say.json`** (`{"written": "spoken"}` — pronunciation only, never SEO metadata).
- [ ] Re-recorded any patched lines and verified smooth pacing.

## 4. Cut-Paper Visuals & Pacing
- [ ] `tools/check_scenes.py` reports **0 pops** and zero out-of-range cue indices.
- [ ] Shot types show healthy variety (no repetitive streak of identical templates).
- [ ] Spot-checked key scenes using **Render Stills** (`engine/render.js --stills`) or `review/sheet-*.jpg` contact sheets.
- [ ] Visual transitions match narration mood changes and keep screen text crisp at 1080p and mobile sizes.

## 5. Audio Mix & Quality Control
- [ ] `sound.json` uses curated SFX from `library/sfx/manifest.json` on key turns (not over-cluttered).
- [ ] Music bed sits comfortably underneath Jett's voice and ducks cleanly during dramatic pauses.
- [ ] `tools/qc.py` passes loudness, clipping, duration, and stream checks on `sample.mp4`.
- [ ] Watched the opening **60 seconds** and final **30 seconds** of `upload/film.mp4` with headphones.

## 6. SEO, Packaging & Upload
- [ ] **`seo.json`** filled out: title (**<= 60 characters**, hook in the first 50), keyword-rich first two description lines, chapters, tags, target keywords, and pinned comment.
- [ ] Generated and compared **3 thumbnail concepts** (`upload/thumbnail-*.jpg`) — readable at phone size, max 2–4 punchy words, complements rather than repeats the title.
- [ ] Honest **AI voice & not-financial-advice disclosure** included in the description.
- [ ] Music attribution copied from `library/music/CREDITS.md` (included automatically by `publish_kit`).
- [ ] **YouTube Studio**: add a pinned discussion comment to spark replies and link a relevant end-screen video.
