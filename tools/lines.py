"""python tools/lines.py episodes/<id>: approved script.md -> script.json, the directed lines Jett reads.
One line = up to 24 words; mood carries over from the last *(mood)* tag. Numbers, years, money and initials are written out in `say`; names he gets wrong go in episodes/<id>/say.json.
Run it again after a script change: a line whose words and mood are the same keeps its hand-tuned speed, loudness, pause and pick."""
import json, re, sys

#          rate gain pause pick
MOOD = {"hushed": (12, -3, .4, "flat"), "tense": (13, -1, .35, "flat"), "dramatic": (12, 0, .6, "wide"), "cold": (12, -1, .4, "flat"),
        "excited": (15, 1, .35, "wide"), "curious": (14, 0, .35, "wide"), "shock": (14, 0, .45, "wide"), "sad": (11, -3, .55, "flat"),
        "grim": (13, -1, .5, "flat"), "fear": (13, -1, .4, "wide"), "sly": (13, 0, .45, "wide"), "warm": (14, 0, .35, "wide"),
        "calm": (14, -1, .35, "flat"), "hopeful": (14, 0, .35, "wide"), "nervous": (14, -1, .35, "wide"), "amused": (14, 0, .35, "wide")}
NAMES = {"PwC": "P W C"}   # said letter by letter; capitals like EY or KPMG are found by themselves. More per episode: say.json {"written": "spoken"}
WORDS = {"NASA", "NATO", "UNICEF", "FIFA", "OPEC"}   # capitals that are read as a word
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
ORDINAL = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"

def number(n):
    if n < 0 or n >= 10 ** 15: raise AssertionError(n)
    if n < 20: return ONES[n]
    if n < 100: return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    if n < 1000: return ONES[n // 100] + " hundred" + (" and " + number(n % 100) if n % 100 else "")
    for size, name in ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= size: r = n % size; return number(n // size) + " " + name + ((" and " if r < 100 else " ") + number(r) if r else "")

def year(n):
    a, b = divmod(n, 100)
    if 2000 <= n < 2010 or b == 0 and a % 10 == 0: return number(n)
    return number(a) + " " + ("hundred" if not b else "oh " + ONES[b] if b < 10 else number(b).replace("-", " ") if a == 20 else number(b))

def ordinal(n):
    head, last = re.match(r"(.*?)(\w+)$", number(n)).groups()
    return head + ORDINAL.get(last, last[:-1] + "ieth" if last.endswith("y") else last + "th")

def amount(s):
    whole, _, part = s.replace(",", "").partition(".")
    return number(int(whole)) + (" point " + " ".join(ONES[int(d)] for d in part) if part else "")

_DIGIT = re.compile(r"\d")
_CAPS = re.compile(r"\b[A-Z]{2,5}\b")
_SCALE = {"K": " thousand", "M": " million", "B": " billion", "T": " trillion"}

def spoken(t, names=None):
    mapping = {**NAMES, **names} if names else NAMES
    for a, b in mapping.items():
        if a in t: t = re.sub(rf"(?<!\w){re.escape(a)}(?!\w)", b, t)
    if _DIGIT.search(t):
        N = r"(\d+(?:,\d{3})*(?:\.\d+)?)"
        for sign, unit in (("$", "dollars"), ("€", "euros"), ("£", "pounds")):
            if sign in t:
                t = re.sub(re.escape(sign) + N + r"([KMBT])?(?!\w| (?:\w*illion|thousand))", lambda m: m[1] + (_SCALE[m[2]] if m[2] else "") + (" " + unit[:-1] if m[1] == "1" and not m[2] else " " + unit), t)
                t = re.sub(re.escape(sign) + N + r"( (?:thousand|million|billion|trillion))", lambda m: m[1] + m[2] + " " + unit, t)
        if "%" in t: t = re.sub(N + "%", r"\1 percent", t)
        t = re.sub(rf"({MONTH} )((?:[1-9]|[12]\d|3[01]))\b(?!,\d| \w*illion)", lambda m: m[1] + ordinal(int(m[2])), t)
        t = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", lambda m: ordinal(int(m[1])), t)
        t = re.sub(r"\b(1[1-9]|20)(\d\d)s\b", lambda m: (lambda y: y[:-1] + "ies" if y.endswith("y") else y + "s")(year(int(m[1] + m[2]))), t)
        t = re.sub(r"(?<![\d,.])(1[1-9]\d\d|20\d\d)(?![\d%]|[,.]\d| (?:million|billion))", lambda m: year(int(m[1])), t)
        t = re.sub(N, lambda m: amount(m[1]), t)
        if _DIGIT.search(t): raise AssertionError(t)   # not an assert statement, which python -O would skip
    if not t.islower(): t = _CAPS.sub(lambda m: m[0] if m[0] in WORDS else " ".join(m[0]), t)
    t = t[:1].upper() + t[1:]
    return t
for a, b in {"In 2020, 2018 and 2026": "In twenty twenty, twenty eighteen and twenty twenty six", "October 31st, 2001": "October thirty-first, two thousand and one", "May 4, 1999, 85,000 people": "May fourth, nineteen ninety-nine, eighty-five thousand people",
             "$60 billion, 1.9%, £1 in 1907": "Sixty billion dollars, one point nine percent, one pound in nineteen oh seven", "EY paid 1,250 on the 20th": "E Y paid one thousand two hundred and fifty on the twentieth", "The 1990s, NASA, 2,000": "The nineteen nineties, NASA, two thousand",
             "350 of 780": "Three hundred and fifty of seven hundred and eighty"}.items(): assert spoken(a) == b, spoken(a)

def split(p):
    out = [""]
    for s in re.split(r"(?:(?<=[.!?:])|(?<=[.!?][\"”]))\s+(?=[A-Z\"“])", p):
        if out[-1] and len((out[-1] + " " + s).split()) > 24: out.append("")
        out[-1] = (out[-1] + " " + s).strip()
    return out

assert split('He said, "That is great." Then he left the room, and nobody at all in the whole building ever saw him or his papers again. Never.')[0].count('"') == 2

def main(path):
    from episode import folder_of, save
    ep = folder_of(path); mood, lines, sect = "calm", [], 0; old, names = ep / "script.json", ep / "say.json"
    was = {(L["text"], L["mood"]): L for L in json.loads(old.read_text(encoding="utf-8"))} if old.exists() else {}; names = json.loads(names.read_text(encoding="utf-8")) if names.exists() else {}
    md = (ep / "script.md").read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    if not re.search(r"\n## \d+", md): sys.exit("script.md has no part like `## 1. Name`, so there is nothing to read aloud. SCRIPT_MODE.md shows the form.")
    for p in ("## " + md.split("\n## ", 1)[1]).split("\n\n"):
        p = p.strip()
        if not p: continue
        if p.startswith("## "): sect = int(q[1]) if (q := re.match(r"## (\d+)", p)) else sys.exit(f"a part without a number: {p[:60]}"); first = True; continue
        if m := re.match(r"\*\((\w+)\)\* ", p): mood = m[1]; p = p[m.end():]
        claims = re.findall(r"\[(c\d+)\]", p); p = re.sub(r" ?\[c\d+\]", "", p).strip()
        if not p: continue
        if mood not in MOOD: sys.exit(f"unknown mood ({mood}); choose from {', '.join(MOOD)}")
        for t in split(p):
            r, g, pause, pick = MOOD[mood]; L = {"text": t, "mood": mood, "rate": r, "gain": g, "pause": pause, "pick": pick, "section": sect, "source": claims}
            if first and lines: lines[-1]["pause"] = 1.1
            first = False
            try: say = spoken(t, names)
            except AssertionError: sys.exit(f"a number or sign that can't be read aloud; write it in words: {t}")
            if say != t: L["say"] = say
            lines.append(L)
    if not lines: sys.exit("script.md has headings but no text to read aloud")
    lines[-1]["pause"] = 1.6
    tuned = lambda L: {k: v for k, v in was.get((L["text"], L["mood"]), {}).items() if k in ("rate", "gain", "pause", "pick")}
    lines = [{**L, **tuned(L)} for L in lines]
    save(ep / "script.json", json.dumps(lines, ensure_ascii=False, indent=1))
    n = sum(len(L["text"].split()) for L in lines); print(len(lines), "lines,", n, "words, longest", max(len(L["text"].split()) for L in lines))

if __name__ == "__main__":
    main(sys.argv[1])
