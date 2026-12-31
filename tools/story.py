"""How a script reads next to the breakout videos in docs/STORY_RULES.md: python3 tools/story.py episodes/<id>
Numbers for the writer and the grader, never a pass or fail: a script can score well here and still be dull."""
import re, sys
from pathlib import Path

REF = {"minutes": "8-16", "words before the first 'you'": "0-10", "you per 100 words": "5.3-6.9", "longest stretch without you": "122-209",
       "% sentences opening on but/so/because...": "37-39"}   # @endsanimations, 27 Dec 2026: minutes from 3 videos, the rest from 2 transcripts
LINK = r"\W*(so|but|then|because|unfortunately|well|and|okay|or|meanwhile)\b"

def spoken(md):
    body = md.split("\n## ", 1)[-1]
    return re.sub(r"\[c\d+\]|\*\([^)]*\)\*|^(## )?\d+\. .*$|^## .*$", "", body, flags=re.M)

def measure(text):
    words = text.split(); you = [i for i, w in enumerate(words) if re.match(r"\W*you", w, re.I)]
    said = [s for s in re.split(r"(?<=[.?!])\s+", text.strip()) if s]; marks = [-1, *you, len(words)]
    return {"minutes": round(len(words) / 150, 1), "words before the first 'you'": you[0] if you else len(words), "you per 100 words": round(100 * len(you) / max(1, len(words)), 1),
            "longest stretch without you": max(b - a - 1 for a, b in zip(marks, marks[1:])), "% sentences opening on but/so/because...": round(100 * sum(bool(re.match(LINK, s, re.I)) for s in said) / max(1, len(said)))}

m = measure(spoken("# T\nnotes\n## 1. Room\n*(sly)* You pay. [c1] But they win.\n## 2. End\nSo who?"))
assert list(m.values()) == [0.0, 0, 14.3, 6, 67], m

if __name__ == "__main__":
    for k, v in measure(spoken((Path(sys.argv[1]) / "script.md").read_text(encoding="utf-8-sig"))).items(): print(f"{k:42} {v:>6}   breakout videos {REF[k]}")
