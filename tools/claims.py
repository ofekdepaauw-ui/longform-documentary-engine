"""Every [cN] in script.md exists in claims.json, and every paragraph with a digit has one. Usage: claims.py episodes/<id>"""
import json, re, sys
from pathlib import Path

def main(ep):
    ep = Path(ep)
    try:
        raw = json.loads((ep / "claims.json").read_text(encoding="utf-8-sig"))
        known = {c["id"] for c in raw if isinstance(c, dict) and "id" in c}
        if not isinstance(raw, list) or len(known) != len(raw): raise ValueError("claims must be a list of objects with unique 'id'")
    except (OSError, ValueError, TypeError) as e:
        sys.exit(f"claims.json is not valid: {e}")
    md = (ep / "script.md").read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    if "\n## " not in md: sys.exit("script.md has no part like `## 1. Name`")
    body = md.split("\n## ", 1)[1]
    used = set(re.findall(r"\[(c\d+)\]", body))
    spoken = re.sub(r"\[c\d+\]|\*\([^)]*\)\*|^(## )?\d+\. .*$", "", body, flags=re.M)
    bad = [f"unknown claim {c}" for c in sorted(used - known)] + [f"unused claim {c}" for c in sorted(known - used)]
    bad += ["no source: " + p[:90] for p in body.split("\n\n")
            if re.search(r"\d", re.sub(r"^(## )?\d+\. .*$", "", p, flags=re.M)) and not re.search(r"\[c\d+\]", p)]
    words = len(spoken.split())
    print(f"{words} words, about {words / 150:.0f} min, {len(used)} claims used")
    sys.exit("\n".join(bad) if bad else 0)

if __name__ == "__main__": main(sys.argv[1])
