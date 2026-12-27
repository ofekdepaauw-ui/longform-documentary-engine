"""Hard gates: rules that code enforces, so nobody (person or agent) has to remember them.

    python3 tools/gate.py            every tracked and new file: no keys, no secret files (run before every push)
    python3 tools/gate.py hook       Claude Code PreToolUse hook: blocks a git commit/push while a key is in the files
    python3 tools/gate.py selftest

A bug that comes back twice gets a check here, not another line in CLAUDE.md.
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = re.compile(r'AIza[0-9A-Za-z_-]{35}|GOCSPX-[0-9A-Za-z_-]{20,}|\b1//0[0-9A-Za-z_-]{40,}|\bsk_[0-9a-f]{40,}|\bsk-[0-9A-Za-z_-]{32,}|gh[pousr]_[0-9A-Za-z]{36}|github_pat_\w{50,}'
                  r'|-----BEGIN [A-Z ]*PRIVATE KEY-----|"refresh_token"\s*:\s*"[^"]{20,}')   # Google, YouTube OAuth, ElevenLabs, OpenAI-style, GitHub, PEM
SECRET_FILES = re.compile(r'(^|/)(\.env(?!\.example$)(\.\w+)?|[^/]*\.key|credentials[^/]*\.json|client_secret[^/]*\.json|token[^/]*\.json)$')


def files():
    """Tracked files plus new ones git doesn't ignore, so `git add x && git commit` in one command is still checked."""
    out = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
    return [f for f in out.decode().split('\0') if f]


def problems(paths):
    bad = []
    for f in paths:
        if SECRET_FILES.search(f): bad.append(f'{f}: secret files never go in git (keys live in .env or GitHub secrets)')
        p = os.path.join(ROOT, f)
        if not os.path.isfile(p) or os.path.getsize(p) > 2_000_000: continue
        try: text = open(p, encoding='utf-8').read()
        except (UnicodeDecodeError, OSError): continue   # binary media
        for n, line in enumerate(text.split('\n'), 1):
            if KEYS.search(line): bad.append(f'{f}:{n}: looks like a key or token')
    return bad


def hook():
    """Exit 2 tells Claude Code to block the tool call and shows the reason."""
    cmd = (json.load(sys.stdin).get('tool_input') or {}).get('command') or ''
    if not re.search(r'\bgit\b[^|;&]*\b(commit|push)\b', cmd): return 0
    bad = problems(files())
    if bad: print('Blocked by tools/gate.py, remove these first:\n' + '\n'.join(bad[:20]), file=sys.stderr)
    return 2 if bad else 0


def selftest():
    fake = 'AIza' + 'x' * 35
    assert KEYS.search(f'key = "{fake}"') and KEYS.search('sk_' + 'a1' * 24) and KEYS.search('{"refresh_token": "' + 'y' * 30 + '"}')
    assert not KEYS.search('AIza short') and not KEYS.search('sk_live') and not KEYS.search('YT_REFRESH_TOKEN: ${{ secrets.YT_REFRESH_TOKEN }}')
    assert SECRET_FILES.search('.env') and SECRET_FILES.search('a/client_secret_1.json') and not SECRET_FILES.search('.env.example') and not SECRET_FILES.search('tools/voice.py')
    print('gate selftest ok')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['hook']: sys.exit(hook())
    if a == ['selftest']: sys.exit(selftest())
    bad = problems(files())
    print('\n'.join(bad) or f'gate ok: {len(files())} files, no keys')
    sys.exit(1 if bad else 0)
