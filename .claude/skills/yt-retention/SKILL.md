---
name: yt-retention
description: Finds the exact second people stop watching our YouTube videos (YouTube Studio through Chrome), why they left, and saves the fix for the next script. Use for "where do people stop watching", "why did this video flop", "retention", "fix my next script".
---
# Where people stop watching

From [pedrambuilds/youtube-agent-skill](https://github.com/pedrambuilds/youtube-agent-skill) (MIT, commit 81ff0e0), adapted to this channel.

Needs Claude in Chrome on the owner's laptop, signed in to the channel. Not connected: say so and stop. Never ask for a password. Only read: change nothing in Studio.

For each long video, newest first (the owner may name fewer):
1. studio.youtube.com, Content, the video, Analytics, Engagement: the audience retention graph. If Studio has no graph yet, the video has too few views: say so and go on. Never guess a curve.
2. Hover along it and write the points to a scratch file `curve.txt`, one per line (`0:42 61%`): every few seconds near a drop, every 15 to 30 seconds elsewhere.
3. Studio, Subtitles, download the .srt (or copy "Show transcript" from the video page).
4. `python3 .claude/skills/yt-retention/retention.py drops curve.txt --srt transcript.srt`
5. Read what was said **and shown** (`scenes.js`) at each drop. Name the reason plainly: long intro, tangent, nothing left unanswered, the title's promise too late, a repeat, an ending signal too early. It is our reading, not a fact.
6. Save one lesson per real drop: `python3 .claude/skills/yt-retention/retention.py note "Video title" 0:42 "why they left" "the fix"`. This repository is public: no view counts, percentages or income in it.

Then show the owner a short table: video, second, what was said, why, fix. Point out what repeats across videos. With few views, say the pattern is weak. A lesson that comes back in two videos becomes a rule in `docs/STORY_RULES.md`.
