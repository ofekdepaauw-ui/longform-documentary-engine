#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || {
  echo "Documentary Studio needs Python 3.12 or newer; found $(python3 -V 2>&1)." >&2
  exit 1
}
if [ -r "$HOME/.studio_secrets" ]; then
  # shellcheck disable=SC1091
  . "$HOME/.studio_secrets"
fi
export ULTRON_BASE_URL="${ULTRON_BASE_URL:-http://127.0.0.1:11434/v1}"
exec python3 -m studio "$@"
