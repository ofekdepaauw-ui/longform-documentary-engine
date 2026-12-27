"""Every [cN] in script.md exists in claims.json, and every paragraph with a digit has one. Usage: claims.py episodes/<id>"""
import json, re, sys
from pathlib import Path

ep = Path(sys.argv[1])
known = {c["id"] for c in json.loads((ep / "claims.json").read_text())}
body = (ep / "script.md").read_text().split("\n## ", 1)[1]
used = set(re.findall(r"\[(c\d+)\]", body))
spoken = re.sub(r"\[c\d+\]|\*\([^)]*\)\*|^(## )?\d+\. .*$", "", body, flags=re.M)
bad = [f"unknown claim {c}" for c in sorted(used - known)] + [f"unused claim {c}" for c in sorted(known - used)]
bad += ["no source: " + p[:90] for p in body.split("\n\n")
        if re.search(r"\d", re.sub(r"^(## )?\d+\. .*$", "", p, flags=re.M)) and not re.search(r"\[c\d+\]", p)]
words = len(spoken.split())
print(f"{words} words, about {words / 150:.0f} min, {len(used)} claims used")
sys.exit("\n".join(bad) if bad else 0)
