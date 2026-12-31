"""A finished script in any reasonable form -> the form the engine reads (# title, ## 1. Part, *(mood)* paragraphs).
Wrong input stops with a reason; everything else is a warning, never a no. The words are not changed, except that signs nobody can say are taken out, and each time that is said."""
import re, sys, unicodedata
from pathlib import Path
import lines

MOST, PART, LONG = 200_000, 260, 2500   # bytes in a script; words in a part when the script has no headings; letters in a paragraph
HEAD = re.compile(r"^#{2,6}\s+(.*?)\s*#*\s*$")
ENGINE = re.compile(r"\A# [^\n]+\n(?:(?!#).*\n)*?\n?## 1\. ")


class Bad(Exception): pass


def read(path):
    """The text of a script file, or from the keyboard / a pipe when path is "-"."""
    if str(path) == "-": raw = sys.stdin.buffer.read(MOST + 1)
    else:
        p = Path(path).expanduser()
        if not p.exists(): raise Bad(f"there is no file {path}")
        if not p.is_file(): raise Bad(f"{path} is not a normal file")
        try:
            with open(p, "rb") as f: raw = f.read(MOST + 1)
        except OSError as e: raise Bad(f"{path} can't be read ({e.strerror})") from None
    return decode(raw)

def decode(raw):
    if len(raw) > MOST: raise Bad(f"the script is larger than {MOST // 1000} KB; that is hours of film. Is this the right file?")
    try: text = raw.decode("utf-8-sig")
    except UnicodeDecodeError: raise Bad("the file is not plain UTF-8 text. A Word or PDF file must first be saved as .txt or .md (UTF-8)") from None
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if re.search(r"[\x00-\x08\x0e-\x1f\x7f]", text): raise Bad("the file holds control characters, so it is not a text file")
    if not text.strip(): raise Bad("the script is empty")
    return text


def say(p, warn):
    """One paragraph, ready to be read aloud. Moods and [c1] marks stay."""
    mood = re.match(r"\*\((\w+)\)\*\s*", p); tag = ""
    if mood:
        p = p[mood.end():]
        if mood[1].lower() in lines.MOOD: tag = f"*({mood[1].lower()})* "
        else: warn(f"unknown mood ({mood[1]}) left out. Moods: {', '.join(lines.MOOD)}")
    p = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", p); p = re.sub(r"^\s*(?:[-*+]|\d{1,2}[.)])\s+(.*?)([.!?:;,]?)\s*$", lambda m: m[1] + (m[2] or "."), p, flags=re.M); p = re.sub(r"^\s*>\s?", "", p, flags=re.M)   # links, bullets, quotes
    if m := re.match(r"\**(narrator|voice ?over|v\.?o\.?|tally|jett)\**\s*(\([^)]*\))?\s*:\**\s*", p, re.I): p = p[m.end():]; warn(f'speaker name not read aloud: "{m[0].strip()}"')
    def drop(m): warn(f'note not read aloud: "{m[0][:50]}"'); return " "
    p = re.sub(r"\[(?!c\d+\])[^\]\n]{0,300}\]", drop, p)
    p = re.sub(r"\((?:pause|beat|music|sfx|sound|cut|scene|visual|on screen)\b[^)]{0,200}\)", drop, p, flags=re.I)
    p = re.sub(r"(\*\*|__|\*|`|~~)(?=\S)(.+?)(?<=\S)\1", r"\2", p); p = re.sub(r"[*#`|~<>{}\\]|(?<!\w)_|_(?!\w)", "", p)
    odd = {c for c in p if unicodedata.category(c) in ("So", "Sk", "Cf", "Co", "Cs", "Cn")}
    if odd: p = "".join(c for c in p if c not in odd); warn("emoji and special signs left out")
    p = re.sub(r"\s+([.,!?;:])", r"\1", re.sub(r"\s+", " ", p)).strip()
    if not re.search(r"[A-Za-z0-9]", re.sub(r"\[c\d+\]", "", p)):
        if tag: warn(f'mood tag "{tag.strip()}" had no words after it')
        return ""
    return tag + p


body = lambda md: [" ".join(p.split()) for p in md.split("\n## ", 1)[1].split("\n\n") if p.strip()]

def blocks(text):
    """Headings and paragraphs. A paragraph without end is cut at a sentence, so no later step has to chew on one of many pages."""
    out = [[]]
    for l in text.split("\n"):
        if not l.strip(): out.append([])
        elif re.match(r"#{1,6}\s", l): out += [[l], []]
        else: out[-1].append(l)
    for b in filter(None, out):
        b = "\n".join(b).strip()
        while len(b) > LONG:
            cut = max(b.rfind(s, 0, LONG) for s in (". ", "! ", "? ", ".\n", "!\n", "?\n")) + 1
            if not cut: raise Bad(f'more than {LONG} letters without the end of a sentence: "{b[:60]}..."')
            yield b[:cut]; b = b[cut:].strip()
        yield b

def prepare(text, title=""):
    """(script.md, [warnings]). A script that already has the engine's form comes back exactly as it was."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    seen = []; warn = lambda s: s in seen or seen.append(s)
    whole, head = text, ENGINE.match(text)
    start, *notes = text.split("<!--"); text = start + "".join(n.partition("-->")[2] if "-->" in n else n for n in notes); text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    first = re.match(r"\s*#\s+(.+)", text)
    if first: text = text[first.end():]
    if head and "\n## 1. " in text and (note := text.split("\n## 1. ", 1)[0]).strip():
        text = text[len(note):]
        if "never read aloud" not in note: warn(f'the text above `## 1.` is a note and is not read aloud: "{" ".join(note.split())[:60]}"')
    title = re.sub(r"\s+", " ", title or (first[1] if first else "")).strip(" *#")
    if not title: raise Bad("the film has no title. Start the script with a line like `# My title`, or give --title")
    parts, part = [], ["", []]
    if not re.search(r"\S[ \t]*\n[ \t]*\n[ \t]*[^#\s]", text): text = text.replace("\n", "\n\n")   # no empty lines at all: every line is a paragraph
    for block in blocks(text):
        if not block or re.fullmatch(r"[-*_=\s]+", block): continue
        if h := HEAD.match(block) or re.match(r"^#\s+(.*)", block): parts.append(part); part = [re.sub(r"^\d+[.):]\s*", "", h[1]).strip(" *#"), []]; continue
        if p := say(block, warn): part[1].append(p)
    parts = [q for q in [*parts, part] if q[1]]
    if len(parts) == 1 and not parts[0][0]:   # no headings: cut into parts, the way chapters and the shot list need it
        cut, n = [["", []]], 0
        for p in parts[0][1]:
            if n >= PART: cut.append(["", []]); n = 0
            cut[-1][1].append(p); n += len(p.split())
        parts = cut
        if len(parts) > 1: warn(f"no headings, so it is cut into {len(parts)} parts. Write `## Name` lines to choose your own chapters")
    md = f"# {title}\n" + "".join(f"\n## {i + 1}. {n or f'Part {i + 1}'}\n" + "".join(f"\n{p}\n" for p in ps) for i, (n, ps) in enumerate(parts))
    if head and parts and body(whole) == body(md) and re.match("# (.*)", whole)[1].strip() == title: md = whole   # already in the engine's form
    check(md, warn); return md, seen


def check(md, warn):
    """What the later steps need. Raises Bad with the sentence that is the problem."""
    if "\n## " not in md: raise Bad("there is nothing to read aloud in it")
    title = re.search(r"^# (.*)", md)[1]; body = "## " + md.split("\n## ", 1)[1]; words = 0
    for p in body.split("\n\n"):
        p = p.strip()
        if not p or p.startswith("## "): continue
        if m := re.match(r"\*\((\w+)\)\* ", p):
            if m[1] not in lines.MOOD: raise Bad(f"unknown mood ({m[1]}). Moods: {', '.join(lines.MOOD)}")
            p = p[m.end():]
        for t in lines.split(re.sub(r" ?\[c\d+\]", "", p)):
            words += len(t.split())
            try: lines.spoken(t)
            except (AssertionError, ValueError, IndexError, TypeError, RecursionError): raise Bad(f'the narrator can\'t read a number or sign in this sentence, so write it in words: "{t[:100]}"') from None
            if len(t.split()) > 45: warn(f'very long sentence ({len(t.split())} words), Jett may run out of breath: "{t[:60]}..."')
    if not words: raise Bad("there is nothing to read aloud in it")
    if words < 150: warn(f"only {words} words: a film of about {max(1, words * 60 // 150)} seconds")
    if words > 3500: warn(f"{words} words: a film of about {words // 150} minutes, many hours of recording and drawing")
    if len(title) > 100: warn("YouTube cuts titles off after 100 letters")
    if "*(" not in body: warn("no moods, so Jett reads everything calmly. Put *(excited)* in front of a paragraph to direct him")
