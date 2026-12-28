"""Questions to a free AI model, answered as JSON. Used by tools/auto.py.
With GEMINI_API_KEY (free, aistudio.google.com) Google's models answer by themselves. Without it, or when they are used up for today, the question goes to
episodes/<id>/ask/<name>.md: paste it into any free chatbot, save the reply as episodes/<id>/answers/<name>.txt and run the same command again.
Every answer is kept in answers/, so a run that stopped goes on where it was. Delete an answer to ask again."""
import json, os, re, sys, time, urllib.error, urllib.request

# Best first; the list and the free limits were tested in the Shorts repo on 22 Dec 2026 (about 20 questions a day each, the lite ones 500). GEMINI_MODEL puts one in front.
MODELS = ["gemini-helium", "gemini-4-helium", "gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3-flash-preview", "gemini-flash-latest", "gemini-3.5-flash",
          "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
NEEDS_YOU = 3   # exit code: waiting for a pasted answer, not a failure
_out = set()    # models that can't be used any more in this run
_slow = set()   # models that hung once; a second time puts them in _out

has_key = lambda: bool(os.environ.get("GEMINI_API_KEY"))

def parse(raw):
    """The JSON object in a reply, also when the chatbot wrote something around it."""
    a, b = raw.find("{"), raw.rfind("}")
    if a < 0 or b < a: raise ValueError("the reply holds no { ... } block")
    out = json.loads(raw[a:b + 1], strict=False)
    if not isinstance(out, dict): raise ValueError("the reply is not a JSON object")
    return out
assert parse('Sure!\n```json\n{"a": [1, "x\ny"]}\n```\nDone') == {"a": [1, "x\ny"]}

def gemini(prompt, start=0):
    """The text of the first model that answers, or None when all are busy or used up."""
    models = ([os.environ["GEMINI_MODEL"]] if os.environ.get("GEMINI_MODEL") else []) + MODELS
    start %= len(models) - 2   # another grader = another model, but never begin with the lite ones
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 32000}}).encode()
    for wait in (0, 30, 90):
        time.sleep(wait)
        for m in models[start:] + models[:start]:
            if m in _out: continue
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", data=body, headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
            try:
                r = json.load(urllib.request.urlopen(req, timeout=240))
                text = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"] if not p.get("thought")); parse(text); print(f"  answered by {m}", flush=True); return text
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="replace"); why = str(e.code)
                if "API_KEY_INVALID" in msg or "API key not valid" in msg: sys.exit("The GEMINI_API_KEY is not valid. Make a new free one at aistudio.google.com")
                if e.code in (400, 403, 404) or e.code == 429 and re.search("per ?day", msg, re.I): _out.add(m)
            except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
                why = repr(e)[:100]
                if "timed out" in why: (_out if m in _slow else _slow).add(m)   # 11 hanging models would cost 44 minutes a question
            print(f"  {m}: {why}", file=sys.stderr, flush=True)
    return None

def by_hand(ep, name, prompt):
    """Leave the question for the owner and stop."""
    (ep / "ask").mkdir(exist_ok=True); (ep / "answers").mkdir(exist_ok=True); q = ep / "ask" / f"{name}.md"; q.write_text(prompt, encoding="utf-8")
    rel = f"episodes/{ep.name}/answers/{name}.txt"; repo, page = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_STEP_SUMMARY")
    if page and repo:
        link = f"https://github.com/{repo}/new/{os.environ.get('GITHUB_REF_NAME', 'main')}?filename={rel}"
        with open(page, "a", encoding="utf-8") as f:
            f.write(f"## Your turn: one question for a free chatbot\n\n1. Copy the text in the box below (button in its top right corner) into a **new** ChatGPT chat.\n2. Copy the whole reply.\n3. [Open this page]({link}), paste the reply, press **Commit changes**. The video goes on by itself.\n\n~~~~text\n{prompt}\n~~~~\n")
    print(f"\nYOUR TURN\n1. Open {q}\n2. Paste all of it into a NEW ChatGPT chat (free is fine)\n3. Save the reply as {ep / 'answers' / (name + '.txt')}\n4. Run the same command again"); sys.exit(NEEDS_YOU)

def ask(ep, name, prompt, check, start=0, tries=3, soft=False):
    """An answer that passes check(answer) -> [problems]. soft: after the last try give back what there is, the caller repairs it."""
    more = ""
    for n in range(tries):
        file = ep / "answers" / (name + (f"-fix{n}" if n else "") + ".txt")
        if not file.exists():
            print(f"asking: {file.stem}", flush=True); full = prompt + more; text = gemini(full, start + n) if has_key() else None
            if text is None: by_hand(ep, file.stem, full)
            file.parent.mkdir(exist_ok=True); file.write_text(text, encoding="utf-8")
        raw = file.read_text(encoding="utf-8")
        try: out = parse(raw); bad = check(out)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e: out, bad = None, [f"The answer doesn't have the asked form: {e!r}"]
        if not bad: return out
        print(f"  {file.stem}: " + "; ".join(bad)[:600], flush=True)
        more = "\n\n=== YOUR EARLIER ANSWER ===\n" + raw[:60000] + "\n\n=== WHAT IS WRONG WITH IT (fix all of it, keep the rest, send the whole JSON again) ===\n- " + "\n- ".join(bad[:25])
    if soft: return out
    sys.exit(f"{name}: {tries} answers and none usable. Delete episodes/{ep.name}/answers/{name}*.txt and run again.\n- " + "\n- ".join(bad[:10]))
