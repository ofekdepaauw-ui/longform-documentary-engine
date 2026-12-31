"""Hard gates: rules that code enforces, so nobody (person or agent) has to remember them.

    python3 tools/gate.py            every tracked and new file: no keys, no secret files, no huge files (run before every push; .githooks/ does it by itself)
    python3 tools/gate.py staged     only what this commit would add, as it is in the commit (.githooks/pre-commit)
    python3 tools/gate.py hook       Claude Code PreToolUse hook: blocks a git commit/push while a key is in the files
    python3 tools/gate.py selftest

A bug that comes back twice gets a check here, not another line in CLAUDE.md.
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = re.compile(r'AIza[0-9A-Za-z_-]{35}|GOCSPX-[0-9A-Za-z_-]{20,}|\b1//0[0-9A-Za-z_-]{40,}|\bsk_[0-9a-f]{40,}|\bsk-[0-9A-Za-z_-]{32,}|gh[pousr]_[0-9A-Za-z]{36}|github_pat_\w{50,}'
                  r'|-----BEGIN [A-Z ]*PRIVATE KEY-----|"refresh_token"\s*:\s*"[^"]{20,}'   # Google, YouTube OAuth, ElevenLabs, OpenAI-style, GitHub, PEM
                  r'|\bya29\.[0-9A-Za-z_-]{30,}|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bxox[abeoprs]-[0-9A-Za-z-]{20,}|\b[rs]k_live_[0-9A-Za-z]{20,}|\bhf_[A-Za-z]{34}\b|\br8_[0-9A-Za-z]{37}\b|\bglpat-[0-9A-Za-z_-]{20,}|\bnpm_[0-9A-Za-z]{36}\b|\bpypi-[0-9A-Za-z_-]{50,}|\bdop_v1_[0-9a-f]{64}'   # Google login, Amazon, Slack, Stripe, Hugging Face, Replicate, GitLab, npm, PyPI, DigitalOcean
                  r'|\bhooks\.slack\.com/services/T\w+/B\w+/\w{20,}|\bdiscord(?:app)?\.com/api/webhooks/\d+/[\w-]{50,}|\b\d{8,10}:AA[0-9A-Za-z_-]{33}\b|\beyJ[0-9A-Za-z_-]{15,}\.eyJ[0-9A-Za-z_-]{15,}\.[0-9A-Za-z_-]{20,}|\b[a-z][a-z+]{2,12}://[^\s/:@"\'<>{}$]+:[^\s/@"\'<>{}$]{6,}@[\w.-]+'   # webhooks, Telegram, login tokens, addresses with a password
                  r'|(?i:(?:api[_-]?key|secret|token|passw(?:or)?d|authorization)["\']?\s*[:=]\s*["\']?(?:bearer\s+)?)(?=[0-9A-Za-z_\-/+]*\d)(?=[0-9A-Za-z_\-/+]*[A-Za-z])[0-9A-Za-z_\-/+]{32,}')   # anything long and random that is called a key
HUGE = 25_000_000   # bytes: films and models belong in Drive or a release, not in git
SECRET_FILES = re.compile(r'(^|/)(\.env(?!\.example$)([.-][\w.-]+)?|[^/]*\.(key|pem|p12|pfx|jks|keystore|kdbx|ppk)|id_(rsa|dsa|ecdsa|ed25519)(?!\.pub$)[\w.-]*|\.netrc|\.npmrc|\.pypirc|\.git-credentials|[^/]*cookies[^/]*\.(txt|json|sqlite)|credentials[^/]*(\.json)?|client_secret[^/]*\.json|service[-_]?account[^/]*\.json|token[^/]*\.(json|pickle))$', re.I)


def files():
    """Tracked files plus new ones git doesn't ignore, so `git add x && git commit` in one command is still checked."""
    out = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
    return [f for f in out.decode().split('\0') if f]


def staged(): return [f for f in subprocess.run(['git', 'diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z'], cwd=ROOT, capture_output=True, check=True).stdout.decode().split('\0') if f]
def from_disk(f):
    p = os.path.join(ROOT, f)
    if os.path.islink(p): return os.readlink(p).encode()
    if not os.path.isfile(p): return b''
    with open(p, 'rb') as h: return h.read(HUGE + 1)
def from_commit(f): return subprocess.run(['git', 'show', f':{f}'], cwd=ROOT, capture_output=True, check=False).stdout


def problems(paths, content=from_disk):
    """What is wrong, by file and line. The key itself is never shown."""
    bad = []
    for f in paths:
        if SECRET_FILES.search(f): bad.append(f'{f}: secret files never go in git (keys live in .env or GitHub secrets)')
        raw = content(f)
        if len(raw) > HUGE: bad.append(f'{f}: larger than {HUGE // 1_000_000} MB; films and models stay out of git'); continue
        if b'\0' in raw[:8000]: continue   # pictures, sound, fonts
        for n, line in enumerate(raw.decode('utf-8', 'replace').splitlines(), 1):
            if KEYS.search(line): bad.append(f'{f}:{n}: looks like a key or token')
    return bad


def hook():
    """Exit 2 tells Claude Code to block the tool call and shows the reason."""
    try: data = json.load(sys.stdin)
    except (ValueError, TypeError): return 0
    cmd = (data.get('tool_input') or {}).get('command') or '' if isinstance(data, dict) else ''
    if not re.search(r'\bgit\b[^|;&]*\b(commit|push)\b', cmd): return 0
    bad = problems(files())
    if bad: print('Blocked by tools/gate.py, remove these first:\n' + '\n'.join(bad[:20]), file=sys.stderr)
    return 2 if bad else 0


def selftest():
    fake = 'AIza' + 'x' * 35
    assert KEYS.search(f'key = "{fake}"') and KEYS.search('sk_' + 'a1' * 24) and KEYS.search('{"refresh_token": "' + 'y' * 30 + '"}')
    assert not KEYS.search('AIza short') and not KEYS.search('sk_live') and not KEYS.search('YT_REFRESH_TOKEN: ${{ secrets.YT_REFRESH_TOKEN }}')
    for k in ('AKIA' + 'Q' * 16, 'xoxb-' + '1a' * 12, 'hf_' + 'a' * 34, 'sk-ant-api03-' + 'b' * 40, 'ya29.' + 'c' * 40, 'https://me:' + 'hunter2x' + '@host.example/a', 'API_KEY=' + 'a1' * 20, 'ghp_' + 'd' * 36): assert KEYS.search(k), k[:6]
    for k in ('GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}', 'x-goog-api-key: os.environ["GEMINI_API_KEY"]', 'sha256-' + 'a' * 64, 'https://example.org/a:b@c', 'the token of a page'): assert not KEYS.search(k), k
    for f in ('.env.local', 'a/id_rsa', 'a/id_rsa_work', 'x.pem', 'youtube-cookies.txt', 'service-account.json', 'token.pickle', '.netrc'): assert SECRET_FILES.search(f), f
    assert not SECRET_FILES.search('id_rsa.pub') and not SECRET_FILES.search('a/id_ed25519.pub')
    assert not SECRET_FILES.search('package-lock.json') and not SECRET_FILES.search('episodes/001-a/sources.json')
    assert SECRET_FILES.search('.env') and SECRET_FILES.search('a/client_secret_1.json') and not SECRET_FILES.search('.env.example') and not SECRET_FILES.search('tools/voice.py')
    print('gate selftest ok')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['hook']: sys.exit(hook())
    if a == ['selftest']: sys.exit(selftest())
    look = staged() if a == ['staged'] else files(); bad = problems(look, from_commit if a == ['staged'] else from_disk)
    print('\n'.join(bad) or f'gate ok: {len(look)} files, no keys')
    sys.exit(1 if bad else 0)
