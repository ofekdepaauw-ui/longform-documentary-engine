---
name: yt-stats
description: Weekly report of our YouTube channel, read from YouTube Studio through Chrome - views, watch time, click rate, subscribers, best and worst video, what to repeat and stop. Use for "how is my channel doing", "weekly report", "my stats".
---
# This week on the channel

From [pedrambuilds/youtube-agent-skill](https://github.com/pedrambuilds/youtube-agent-skill) (MIT, commit 81ff0e0), adapted to this channel.

Needs Claude in Chrome on the owner's laptop, signed in to the channel. Not connected: say so and stop. Only read.

1. studio.youtube.com, Analytics, last 7 days and the 7 before: views, watch time, subscribers gained, impressions, click-through rate, average view duration.
2. The same per video for videos from the last four weeks, with average percentage viewed.
3. Give the owner: the numbers and how they moved, the best and the worst video with the one clear difference between them, one thing to repeat, one thing to stop. Few impressions means YouTube hasn't tested the video yet: say that, don't blame the title.
4. Save the report in the project files, `stats/<date>.md`, **never in this repository** (it is public). Put each video's click rate where `docs/STORY_RULES.md` asks for it only if the owner agrees that it becomes public.
5. A video that loses people early: run `yt-retention` on it.

Only numbers read from Studio. One that isn't there: say so.
