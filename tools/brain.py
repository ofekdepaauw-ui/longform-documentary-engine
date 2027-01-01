"""Questions to a free AI model, answered as JSON. Used by tools/auto.py.
With GEMINI_API_KEY (free, aistudio.google.com) Google's models answer by themselves. Without it, or when they are used up for today, the question goes to
episodes/<id>/ask/<name>.md: paste it into any free chatbot, save the reply as episodes/<id>/answers/<name>.txt and run the same command again.
Every answer is kept in answers/, so a run that stopped goes on where it was. Delete an answer to ask again."""
import hashlib, http.client, json, os, re, sys, time, urllib.error, urllib.request
from episode import WAITING as NEEDS_YOU, note, notes, save   # exit code 3: waiting for a pasted answer, not a failure

# Best first; the list and the free limits were tested in the Shorts repo on 22 Dec 2026 (about 20 questions a day each, the lite ones 500). GEMINI_MODEL puts one in front.
MODELS = ["gemini-helium", "gemini-4-helium", "gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3-flash-preview", "gemini-flash-latest", "gemini-3.5-flash",
          "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
ONLY = None     # ready-made mode allows only questions whose name starts with one of these
OFFLINE = False # --no-ai: every question waits for a pasted answer
_out = set()    # models that can't be used any more in this run
_slow = set()   # models that hung once; a second time puts them in _out
_busy = set()   # models that returned 503 once; a second time puts them in _out

has_key = lambda: bool(os.environ.get("GEMINI_API_KEY")) and not OFFLINE

class Useless(SystemExit): """Every try gave an answer that can't be used."""

class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None   # the key goes to Google's address and nowhere else
web = urllib.request.build_opener(Stay)

def parse(raw):
    """The JSON object in a reply, also when the chatbot wrote something around it."""
    a, b = raw.find("{"), raw.rfind("}")
    if a < 0 or b < a: raise ValueError("the reply holds no { ... } block")
    try:
        out = json.loads(raw[a:b + 1], strict=False)
        if isinstance(out, dict): return out
    except ValueError:
        pass
    for m in re.finditer(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.S | re.I):
        try:
            out = json.loads(m[1], strict=False)
            if isinstance(out, dict): return out
        except ValueError:
            pass
    dec, pos = json.JSONDecoder(strict=False), raw.find("{")
    while pos >= 0:
        try:
            out, _ = dec.raw_decode(raw, pos)
            if isinstance(out, dict): return out
        except ValueError:
            pass
        pos = raw.find("{", pos + 1)
    raise ValueError("the reply is not a JSON object")
assert parse('Sure!\n```json\n{"a": [1, "x\ny"]}\n```\nDone') == {"a": [1, "x\ny"]}

def gemini(prompt, start=0):
    """The text of the first model that answers, or None when all are busy or used up."""
    key = os.environ["GEMINI_API_KEY"].strip()
    if (first := os.environ.get("GEMINI_MODEL")) and not re.fullmatch(r"[a-z0-9][a-z0-9.-]{2,60}", first): sys.exit("GEMINI_MODEL is not a model name")
    models = list(dict.fromkeys(([first] if first else []) + MODELS))
    start %= len(models) - 2   # another grader = another model, but never begin with the lite ones
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 32000}}).encode()
    for wait in (0, 15, 45):
        time.sleep(wait)
        for m in models[start:] + models[:start]:
            if m in _out: continue
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key})
            try:
                with web.open(req, timeout=120) as resp:
                    r = json.loads(resp.read(5_000_000))
                text = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"] if not p.get("thought")); parse(text); print(f"  answered by {m}", flush=True); return text
            except urllib.error.HTTPError as e:
                try: msg = e.read(100_000).decode(errors="replace") if e.fp and not getattr(e.fp, "closed", False) else ""
                finally: e.close()
                why = str(e.code)
                if "API_KEY_INVALID" in msg or "API key not valid" in msg: sys.exit("The GEMINI_API_KEY is not valid. Make a new free one at aistudio.google.com")
                if e.code in (400, 403, 404) or e.code == 429 and re.search("per ?day", msg, re.I): _out.add(m)
                elif e.code == 503: (_out if m in _busy else _busy).add(m)
            except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError) as e:
                why = repr(e).replace(key, "[REDACTED]")[:100] if key else repr(e)[:100]
                if "timed out" in why: (_out if m in _slow else _slow).add(m)   # 11 hanging models would cost 22 minutes a question
            print(f"  {m}: {why}", file=sys.stderr, flush=True)
    return None

def by_hand(ep, name, prompt):
    """Leave the question for the owner and stop."""
    (ep / "ask").mkdir(exist_ok=True); (ep / "answers").mkdir(exist_ok=True); q = ep / "ask" / f"{name}.md"; save(q, prompt)
    rel = f"episodes/{ep.name}/answers/{name}.txt"; repo, page = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_STEP_SUMMARY")
    if page and repo:
        fence = "~" * (max(map(len, re.findall("~+", prompt)), default=0) + 4)   # text from a web page can't close the box
        link = f"https://github.com/{repo}/new/films?filename={rel}"
        with open(page, "a", encoding="utf-8") as f:
            f.write(f"## Your turn: one question for a free chatbot\n\n1. Copy the text in the box below (button in its top right corner) into a **new** ChatGPT chat.\n2. Copy the whole reply.\n3. [Open this page]({link}), paste the reply, press **Commit changes**. The video goes on by itself.\n\n{fence}text\n{prompt}\n{fence}\n")
    print(f"\nYOUR TURN\n1. Open {q}\n2. Paste all of it into a NEW ChatGPT chat (free is fine)\n3. Save the reply as {ep / 'answers' / (name + '.txt')}\n4. Run: python3 tools/auto.py --id {ep.name}"); sys.exit(NEEDS_YOU)

def answers(ep, name): return [f for f in (ep / "answers").glob(f"{name}*.txt") if re.fullmatch(re.escape(name) + r"(-fix\d+)?", f.stem)]

def aside(ep, files):
    """Answers that are no use any more go to answers/unusable/, so the next question is asked anew. Nothing is deleted."""
    old = ep / "answers" / "unusable"; old.mkdir(parents=True, exist_ok=True)
    for f in files: os.replace(f, old / f"{time.time_ns()}-{f.name}")

def ask(ep, name, prompt, check, start=0, tries=3, soft=False, about=""):
    """An answer that passes check(answer) -> [problems]. soft: after the last try give back what there is, the caller repairs it.
    about: the part of the script the question is about; when that was edited, the old answers don't count."""
    if ONLY and not name.startswith(ONLY): raise RuntimeError(f"question {name} is not allowed in ready-made mode")
    if about:
        now, known = hashlib.sha256(about.encode()).hexdigest()[:16], notes(ep).get("asked", {})
        if known.get(name, now) != now: print(f"{name}: the script changed, so this is asked again"); aside(ep, answers(ep, name))
        if known.get(name) != now: note(ep, asked={**known, name: now})
    more, out, bad = "", None, []
    for n in range(tries):
        file = ep / "answers" / (name + (f"-fix{n}" if n else "") + ".txt")
        if not file.exists():
            print(f"asking: {file.stem}", flush=True); full = prompt + more; text = gemini(full, start + n) if has_key() else None
            if text is None: by_hand(ep, file.stem, full)
            save(file, text)
        raw = file.read_text(encoding="utf-8-sig", errors="replace")
        try: out = parse(raw); bad = check(out)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e: out, bad = None, [f"The answer doesn't have the asked form: {e!r}"]
        if not bad: return out
        print(f"  {file.stem}: " + "; ".join(bad)[:600], flush=True)
        more = "\n\n=== YOUR EARLIER ANSWER ===\n" + raw[:60000] + "\n\n=== WHAT IS WRONG WITH IT (fix all of it, keep the rest, send the whole JSON again) ===\n- " + "\n- ".join(bad[:25])
    if soft: return out
    aside(ep, answers(ep, name))
    raise Useless(f"{name}: {tries} answers and none usable (moved to answers/unusable). Run it again to ask anew.\n- " + "\n- ".join(bad[:10]))
