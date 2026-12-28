#!/usr/bin/env bash
# Every check in one go: `bash tests/check.sh`. With --install it first gets the free tools it needs (pip-audit, ruff, gitleaks) in .venv/.
# Each check runs even when an earlier one failed; the end says which failed. Nothing about this repository is sent out except the names and versions of the packages it uses (to PyPI and npm).
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."; bad=()
export PATH="$PWD/.venv/bin:$PATH"
if [ "${1:-}" = --install ]; then
  python3 -m venv .venv && .venv/bin/pip install -q -r requirements/dev.txt -r requirements/film.txt || exit 1
  command -v gitleaks >/dev/null || GOBIN="$PWD/.venv/bin" go install github.com/zricethezav/gitleaks/v8@v8.30.1 || exit 1   # Go checks the code against its public checksum log
fi
run() { echo "== $1"; shift; "$@" || bad+=("$*"); }
run "Tests" python3 -m unittest discover -s tests
run "Keys in files" python3 tools/gate.py
run "The key check itself" python3 tools/gate.py selftest
run "Python compiles" python3 -m compileall -q tools engine research tests
for f in engine/*.js tools/*.js library/*.js thumbs/*.js brand/*.js; do node --check "$f" || bad+=("$f"); done
for f in setup.sh tests/check.sh .githooks/pre-commit; do bash -n "$f" || bad+=("$f"); done
run "Code analysis" ruff check .
run "Keys in the whole history" gitleaks git . --log-opts=--all --redact --no-banner
audit() { pip-audit --progress-spinner off --disable-pip --no-deps "$@" 2>&1 | grep -v ^WARNING; return "${PIPESTATUS[0]}"; }
for r in voice scorer film dev; do grep -v ' @ ' "requirements/$r.txt" > ".audit-$r.part"; done   # transformers is a pinned commit, which pip-audit can't look up
printf 'torch==2.16.0\ntorchaudio==2.11.1\n' >> .audit-voice.part
for r in voice scorer film dev; do run "Known holes: requirements/$r.txt" audit -r ".audit-$r.part"; rm -f ".audit-$r.part"; done
echo "== Known exception: torch 2.6.0 in ~/scorer has published holes and stays, see SECURITY_AUDIT.md"
run "Known holes: Playwright" npm audit --package-lock-only --audit-level=moderate
[ ${#bad[@]} = 0 ] && echo "ALL CHECKS PASSED" || { echo "FAILED:"; printf '  %s\n' "${bad[@]}"; exit 1; }
