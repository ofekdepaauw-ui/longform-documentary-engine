# Architecture proposal (Phase 3), for approval

**In one line:** a folder per episode, one resumable script, and Claude for the judgement. Not 12 agents. Nothing here is built yet.

## 1. What we found

| | Finding |
|---|---|
| Shorts repo | A Roblox-style Shorts engine: 1080×1920, three.js, captions word by word. About 2 GB on GitHub, with workflows that upload to the Shorts channel |
| Reusable | Parallel frame rendering (`renderer/render.js`), music and SFX mixing (`audio.py`), voice timing and pauses (`tools/voice*.py`), resumable runs (`pipeline/run.py`), private/scheduled upload (`youtube_upload.py`), analytics (`google_sync.py`) |
| Not reusable | The blocky look, worlds, cast, shot planner, story rules, Shorts QC |
| Render speed | 41 frames/s at 1080p on this 4-core machine for a simple 5-layer test scene, so about 13 minutes for an 18-minute video. Real scenes will be slower |
| Voice accounts | ElevenLabs: free plan, 36 of 10,000 characters left, no commercial licence. Fish Audio: the key is refused (401) from this machine |
| Image/video accounts | OpenArt 6 credits, vidIQ 8 credits: nothing usable |
| Blocked | sec.gov refuses requests from here (403). It asks automated clients for a contact address, so we need one from you, or we use company and court copies |

The Shorts repo stays untouched. We copy a file from it only when this project needs it.

## 2. Look

**2.5D layered illustration, moved by code.** Backgrounds drawn as layers, cut-out characters on simple rigs, all as vector art written in code (free), plus public-domain photos and documents; camera and light in code, charts and documents drawn as real vector graphics from real numbers.

- Text and figures are always exact, which AI video can't promise.
- The investigator is one drawn rig with fixed poses and expressions, so they can't drift.
- A weak shot is fixed by editing one entry, not by regenerating and hoping.
- Risk: it can look like a slideshow. That's why a 60-second style test comes before the full film.

No AI images or video for now: they cost money. The trade-off is that code-drawn art takes more care to look rich, so the sample decides whether it's good enough.

## 3. Episode flow

```
episodes/001-big-four/
  dossier.md     timeline, people, disputed points
  claims.json    every fact: id, text, status, source, url, date, quote
  script.md      narration; each factual sentence carries [c12]
  grade.json     score, weaknesses, fixes, second pass
  shots.json     the storyboard
  assets/        only what this episode adds
  voice/  words.json  master.mp4  thumbnail.png  captions.srt
  qa.json  costs.csv  metadata.json
```

| Stage | Who | Can't pass until |
|---|---|---|
| 1 Topic | Claude + `research/` scripts | **You approve** |
| 2 Research | Claude | Key claims have a primary source or two independent ones; allegations marked as such |
| 3 Script | Claude | Every number, quote and date in the script points to a claim |
| 4 Grade | A fresh Claude session that didn't write it and sees only the script and the claims | 80/100 with no category under 7/10. Passing is approval (owner, 28 Dec 2026) |
| 5 Voice | Script | Transcript matches the script; names checked against a pronunciation list |
| 6 Storyboard | Claude | Every sentence has a shot; no composition twice within 60 seconds |
| 7 Assets | Code-drawn + library | Matches the character sheet; reuse before making new |
| 8 Render | Script | All frames present |
| 9 QA | Script, then Claude on contact sheets | See section 5. **You approve** |
| 10 Publish | Script | **You approve.** Uploads as private only |
| 11 Learn | Script, then Claude | Day 2, 7 and 28 results saved |

"Agents" are these stages with a written instruction each. A stage gets its own program only when doing it by hand has hurt twice.

**Shot fields:** id, narration words, duration, location, characters and actions, layers, camera (from, to, easing), light, on-screen text or chart data with claim ids, sound, transition, assets, and the brief's "reconstruction" label where a scene is dramatized.

## 4. Data

Text files in git are the truth: versioned, readable, safe if this machine disappears. `library/` holds characters, places, props and rigs with an index. `lessons.json` holds each lesson with its evidence and how sure we are. Add a SQLite database, built from these files, once there are enough videos to query (about 10). Large videos go to Drive, not git.

## 5. Quality checks

- **By code:** missing shots, wrong length, black or frozen frames, silence, loudness, voice clear above music, captions against transcript, repeated compositions, any number on screen that isn't in `claims.json`.
- **By eye (contact sheets):** character consistency, broken art, unclear diagrams, does the picture show what the words say.
- **By a cold reader:** a fresh session gets only the script and tries to find a claim the sources don't support.
- Each failure names the shot and the stage to redo. Only that shot re-renders.

## 6. Tools: free only

| Need | Free tool | Limit |
|---|---|---|
| Narrator | Jett: ZONOS3-Mini preset (Apache 2.0), runs locally (owner's choice, 27 Dec) | Less natural than the best paid voices |
| Pictures | Code-drawn vector art; public-domain photos and documents | More design work |
| Render, edit | Chromium + ffmpeg | About 13 minutes at best for an 18-minute video |
| Music, SFX | Kevin MacLeod (CC BY, credited), CC0 effects | Music heard on other channels |
| Research | Public pages, court and company documents | sec.gov needs a contact address |

**Cost per video: $0**, apart from the Claude plan. Nothing paid is used until the owner says so.

### AI labels and monetization are two separate rules

- **Label:** YouTube requires disclosure of AI content "that seems realistic". Non-realistic content, including animation, doesn't need it, nor does AI help with a script or outline. The page never mentions code-made graphics or a generic AI narrator. It also says disclosing "alone won't limit a video's audience or impact its eligibility to earn money" ([YouTube](https://support.google.com/youtube/answer/14328491?hl=en)).
  **We disclose the AI voice anyway:** it costs nothing, and hiding things repeatedly can cost the channel.
- **Monetization:** drawing by code is not a free pass. The rule is against templated, repetitive videos, however they are made. Original research and a different story each time are the protection.

## 7. Learning loop

Measured per video: views, watch time, retention curve matched to the exact shot and sentence, subscribers gained, traffic source, country, revenue, cost. Click-through rate is typed in from YouTube Studio if the API doesn't give it (to check).

A lesson only changes the rules when it shows up in 3 or more videos; before that it's a guess and is marked so. The first real goals are retention at 30 seconds and at the halfway point, not revenue.

## 8. The smallest version, in order

1. Decisions below.
2. Dossier and claims for video 1. **You review.**
3. Script, graded and rewritten. **Review.**
4. Investigator design plus a **60-second finished sample** with real voice, one chart, one character scene. **Stop here if it doesn't look like something you'd watch.**
5. Full storyboard, render, QA. **Review.**
6. Thumbnail and three titles (`docs/STORY_RULES.md`, "Writing the title"). Private upload.

**Left out until video 1 exists:** automatic topic discovery, database, dashboards, automatic publishing, 4K, AI video, 3D.

## 9. Where I disagree with the brief

- **"Generate frequently, 1–2 a week":** not at first. One every two weeks or slower, until retention is good. YouTube penalizes templated output and the evidence favours few, strong videos.
- **"Minimal human intervention":** the policy asks for the creator's "original, authentic insights or perspective". Your judgement in each case is protection, not a bottleneck.
- **Synthetic voice:** we expect it to make us sound like the crowd (not measured). Your own voice is also free, and would help us stand out if you're willing. Compare both in the 60-second sample.

## 10. Decisions

Decided on 27 December 2026: separate repo, free tools only, no ChatGPT review.
Open: the direction and video 1, the narrator, the channel name.
