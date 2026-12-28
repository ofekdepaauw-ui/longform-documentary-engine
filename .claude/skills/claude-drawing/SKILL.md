---
name: claude-drawing
description: Paint a still picture with code in one of 83 styles (ink, watercolour, oil, newspaper collage, paper cut, woodblock, chalk...), no image model, free. Use when the owner asks for a drawn or painted picture, backdrop, prop or thumbnail art in a named style.
---
# Claude Drawing

Python (numpy + Pillow) by cloveric, MIT, https://github.com/cloveric/claude-drawing-skill, pinned to a reviewed commit.

1. `D=$(sh .claude/skills/claude-drawing/fetch.sh)` gets the code (about a second, kept in `~/.cache/claude-drawing`).
2. Pick a style: `cut -c1-160 $D/docs/STYLES.md | grep '^| \*\*'` lists them with their `lib/<style>.py` and class.
3. Read only that style: `grep -n '<style>\|<Class>' $D/SKILL.md | cut -c1-200`, then the few lines you need, and its `examples/<style>_*.py`. **Never read `$D/SKILL.md` or `docs/STYLES.md` whole**: together they are over 800 KB and would fill the session.
4. Write the picture as a script next to the episode, `sys.path.insert(0, f"{D}/lib")`, starting from the example. `--stages <dir>` on the examples also saves the steps of the drawing, for a picture that draws itself.
5. Look at the result, fix, then use the PNG. One 1920x1080 picture takes about a minute.

In our films it makes backdrops and props only. The film stays bright cut paper, and Tally is never redrawn with it. Best fits: `papercut`, `newscollage`.
