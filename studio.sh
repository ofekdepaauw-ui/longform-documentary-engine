#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || {
  echo "Documentary Studio needs Python 3.12 or newer; found $(python3 -V 2>&1)." >&2
  exit 1
}
exec python3 -m studio "$@"
