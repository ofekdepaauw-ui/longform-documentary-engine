# Make a video without Claude

Use this when your Claude tokens are out. It writes, grades and fixes the script, draws the film, records Jett, adds sound, and makes three thumbnails, a title and a description. It never uploads to YouTube.

You already have a script? Then use ready-made mode: [SCRIPT_MODE.md](../SCRIPT_MODE.md). What the AI model gets to see: [PRIVACY_INVENTORY.md](../PRIVACY_INVENTORY.md).

## Once: give it a free AI (2 minutes)

1. Open https://aistudio.google.com/apikey, sign in with Google, press **Create API key** and copy it. It is free and needs no card.
2. Open https://github.com/ofekdepaauw-ui/longform-documentary-engine/settings/secrets/actions/new
3. Name: `GEMINI_API_KEY`. Secret: the key. Press **Add secret**. (The Shorts repo has its own copy; this one can't see it.)

You can skip this. Then you paste every question into ChatGPT yourself: about 12 to 20 of them for a 10-minute film.

## Every video

1. Open https://github.com/ofekdepaauw-ui/longform-documentary-engine/actions/workflows/make-video.yml and press **Run workflow**.
2. Leave the mode on *automated*. Type a topic, or leave it empty. (For a script you already have: mode *ready-made* and its folder name under "film".) Press the green button.
3. Come back in a few hours. A 10-minute film takes roughly 4 to 6 hours, most of it Jett's voice.
4. Open the run. At the bottom is a link to your film, the thumbnails, the title and the description.
5. Watch the film and read `check-the-facts.md`. Then upload it yourself.

## When it asks for you

- **"Your turn: one question for a free chatbot"**: Gemini is missing or used up for today. Copy the box into a new ChatGPT chat, copy the reply, open the link, paste, press **Commit changes**. It goes on by itself. Or wait a day and run it again with the film's name under "film".
- **"The script did not pass yet"**: it stayed under 80 out of 100, or one part was too weak or not proven. Run it again with the film's name under "film". Give it more rounds, or tick "Use the best script even if it did not pass".
- **A job is red for another reason** (a server was busy, the time ran out): open the run and press **Re-run failed jobs**. Lines Jett already recorded are kept.

## To change something

Everything a run writes is on the branch [films](https://github.com/ofekdepaauw-ui/longform-documentary-engine/tree/films), in `episodes/<name>/` (main only takes changes through a pull request). Edit `script.md` there and run the workflow again with that name under "film": the pictures and the packaging are asked again, and only changed lines are recorded again. To get another answer to one question, delete that file in `answers/`.

## What it can't do

- It is a first version, not our best work. A free AI writes flatter than Claude, and nobody looks at the finished pictures. Ask Claude to improve the script and the main scenes when you have tokens.
- It checks that every quote and number is really in the source. It can't judge if the source is right or if a sentence is fair to a real person. That check is yours.
- Most of its sources are Wikipedia articles, plus official pages they link to. For a better film, give it good pages under "links".
- GitHub's free plan has 2,000 minutes a month for private repos, shared with the Shorts. One long film takes roughly 250 to 400. When they are used up, or a payment failed, GitHub refuses to start: look at https://github.com/settings/billing, or use your own computer.

## On your own computer

Linux, or Windows with WSL (Ubuntu 24.04), 16 GB of memory: `bash setup.sh`, then

    export GEMINI_API_KEY=...            # or leave it out and paste into ChatGPT
    python3 tools/auto.py "your topic"

The film lands in `episodes/<name>/upload/`. Run the same thing with `--id <name>` to continue.
