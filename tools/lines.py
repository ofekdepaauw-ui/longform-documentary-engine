"""python tools/lines.py episodes/<id>: approved script.md -> script.json, the directed lines Jett reads.
One line = up to 24 words; mood carries over from the last *(mood)* tag. Numbers and names he needs help with go in SAY."""
import json, re, sys
from pathlib import Path

#          rate gain pause pick
MOOD = {"hushed": (12, -3, .4, "flat"), "tense": (13, -1, .35, "flat"), "dramatic": (12, 0, .6, "wide"), "cold": (12, -1, .4, "flat"),
        "excited": (15, 1, .35, "wide"), "curious": (14, 0, .35, "wide"), "shock": (14, 0, .45, "wide"), "sad": (11, -3, .55, "flat"),
        "grim": (13, -1, .5, "flat"), "fear": (13, -1, .4, "wide"), "sly": (13, 0, .45, "wide"), "warm": (14, 0, .35, "wide"),
        "calm": (14, -1, .35, "flat"), "hopeful": (14, 0, .35, "wide"), "nervous": (14, -1, .35, "wide"), "amused": (14, 0, .35, "wide")}
SAY = [(r"October 31st, 2001", "October thirty-first, two thousand and one"), (r"October 16th", "October sixteenth"), (r"October 23rd", "October twenty-third"),
       (r"November 9th", "November ninth"), (r"In 2013", "In twenty thirteen"), (r"\b(20)(1\d|2\d)\b", None), (r"\b2000\b", "two thousand"), (r"\b2001\b", "two thousand and one"),
       (r"\b2002\b", "two thousand and two"), (r"\b2005\b", "two thousand and five"), (r"February 1999", "February nineteen ninety-nine"), (r"85,000", "eighty-five thousand"),
       (r"1\.9 billion", "one point nine billion"), (r"\b52\b", "fifty-two"), (r"\b25\b", "twenty-five"), (r"\b27\b", "twenty-seven"), (r"\b78\b", "seventy-eight"),
       (r"\b62\b", "sixty-two"), (r"\b24\b", "twenty-four"), (r"\b110\b", "one hundred and ten"), (r"\b350\b", "three hundred and fifty"), (r"\b29\b", "twenty-nine"),
       (r"\b780\b", "seven hundred and eighty"), (r"\bPwC\b", "P W C"), (r"\bEY\b", "E Y"), (r"\bKPMG\b", "K P M G"), (r"\bSEC\b", "S E C")]
TEENS = "ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
ONES = " one two three four five six seven eight nine".split(" ")

def year(m):
    n = int(m[2])
    return "twenty " + (TEENS[n - 10] if n < 20 else ("twenty " + ONES[n - 20]).strip())

def spoken(t):
    for a, b in SAY: t = re.sub(a, b or year, t)
    t = t[:1].upper() + t[1:]
    assert not re.search(r"\d", t), t
    return t
assert spoken("In 2020, 2018 and 2026") == "In twenty twenty, twenty eighteen and twenty twenty six"

def split(p):
    out = [""]
    for s in re.split(r"(?:(?<=[.!?:])|(?<=[.!?]\"))\s+(?=[A-Z\"“])", p):
        if out[-1] and len((out[-1] + " " + s).split()) > 24: out.append("")
        out[-1] = (out[-1] + " " + s).strip()
    return out

assert split('He said, "That is great." Then he left the room, and nobody at all in the whole building ever saw him or his papers again. Never.')[0].count('"') == 2

if __name__ == "__main__":
    ep = Path(sys.argv[1]); mood, lines, sect = "calm", [], 0
    for p in ("## " + (ep / "script.md").read_text().split("\n## ", 1)[1]).split("\n\n"):
        p = p.strip()
        if p.startswith("## "): sect = int(re.match(r"## (\d+)", p)[1]); first = True; continue
        if m := re.match(r"\*\((\w+)\)\* ", p): mood = m[1]; p = p[m.end():]
        claims = re.findall(r"\[(c\d+)\]", p); p = re.sub(r" ?\[c\d+\]", "", p)
        for t in split(p):
            r, g, pause, pick = MOOD[mood]; L = {"text": t, "mood": mood, "rate": r, "gain": g, "pause": pause, "pick": pick, "section": sect, "source": claims}
            if first and lines: lines[-1]["pause"] = 1.1
            first = False
            if spoken(t) != t: L["say"] = spoken(t)
            lines.append(L)
    lines[-1]["pause"] = 1.6
    (ep / "script.json").write_text(json.dumps(lines, ensure_ascii=False, indent=1))
    n = sum(len(L["text"].split()) for L in lines); print(len(lines), "lines,", n, "words, longest", max(len(L["text"].split()) for L in lines))
