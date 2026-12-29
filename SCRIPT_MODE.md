# The two script modes

**Automated:** it picks or takes a topic, reads sources, collects facts, plans, writes, grades and fixes the script.
**Ready-made:** you bring the script. Topic choice, research, facts, outline, writing and grading are skipped, and locked: in this mode the code that reads web pages is switched off, and the AI model may only be asked for the shot list and the packaging.

After the script the way is the same for both.

| Step | Automated | Ready-made |
|---|---|---|
| Topic, sources, facts, plan | yes | skipped |
| Script written, graded, fixed | yes | skipped; yours is checked for form |
| Lines for the narrator | yes | yes |
| Thumbnails and description, shot list (AI model) | yes | yes |
| Voice, sound list, pictures, mix, checks | yes | yes |
| `upload/` | yes | yes, without sources unless you give them |

## Ready-made, on your computer

    python3 tools/auto.py --script my-script.md                      # a file
    python3 tools/auto.py --script my-script.txt --title "My title"  # when the file has no `# title` line
    python3 tools/auto.py --script -                                 # paste it, then Ctrl+D
    python3 tools/auto.py --script-text "$(cat my-script.md)"        # the text itself
    python3 tools/auto.py --id 010-my-film --mode ready              # episodes/010-my-film/script.md is already there

Useful extras: `--id 010-my-film` chooses the folder, `--until script` only checks the script, `--until shots` stops before the recording, `--no-ai` sends nothing to Gemini and leaves the questions for you to paste. Running the same command again continues the same film.

## Ready-made, on GitHub

1. Open **Add file, Create new file** on the branch `films`, name it `episodes/010-my-film/script.md`, paste your script, press **Commit changes**. (The branch appears after the first run. A script that is on main works too, and wins if both exist.)
2. **Actions, Make a video, Run workflow**: mode *ready-made*, film `010-my-film`.

The script is not typed into the form on purpose: the form has one line and GitHub shows it in the run.

## Automated

    python3 tools/auto.py "how one man sold the Eiffel Tower twice"
    python3 tools/auto.py                    # it picks a story
    python3 tools/auto.py --id 003-name      # continue

Options: `--minutes 11`, `--links "url url"`, `--rounds 5`, `--accept`, `--until script|shots|voice`, `--no-ai`.

## What a script looks like

Only a title and some text are needed. This is enough:

    # My title

    First paragraph.

    Second paragraph.

With everything:

    # My title

    ## 1. The first part

    *(curious)* A paragraph with a mood. Marks point to sources. [c1]

    ## 2. The second part

    *(calm)* And so on.

- **Moods** direct the voice: hushed, tense, dramatic, cold, excited, curious, shock, sad, grim, fear, sly, warm, calm, hopeful, nervous, amused. A mood holds until the next one. Without any, he reads calmly.
- **Parts** become chapters on YouTube. Without headings a long script is cut into parts of about 260 words.
- **Marks** like `[c1]` are never read aloud. They need `claims.json` beside the script: `[{"id": "c1", "claim": "...", "url": "https://...", "title": "..."}]`. If that file is there, every mark must be in it, every source in it must be used, and every paragraph with digits needs a mark. Without it nothing is asked.

**Changed for you, and said each time:** markdown signs, emoji, links, speaker names like `NARRATOR:`, notes like `[SCENE: ...]` or `(pause)`, and unknown moods are left out, because he would read them aloud. Your words stay as they are. Your original is kept as `script.original.md`.

**Refused, with the reason:** an empty or missing file, a file that is not UTF-8 text (Word and PDF: save as .txt first), more than 200 KB, no title anywhere, a number that can't be said.

**Only a warning:** very short or very long scripts, very long sentences, no moods, a title over 100 letters.

## Never by accident

- A different `script.md` in a folder is never replaced; use another `--id`.
- The mode is written in `episodes/<name>/episode.json` and shown in every log line, like `[010-my-film | ready-made] voice: done in 812s`. A film can't change its mode halfway.
- A folder with a script and no mode is refused until you say `--mode ready`.
- `scenes.js` or `sound.json` that you or Claude changed by hand are kept.
- After you edit `script.md`, the shot list and packaging are asked again, and only changed lines are recorded again.

## Your responsibility

In ready-made mode nobody checks your facts. `upload/check-the-facts.md` says so, and the description names no sources unless `claims.json` has them.
