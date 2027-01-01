#!/usr/bin/env bash
# Installs everything the film machine needs on Ubuntu / Debian / WSL (about 8 GB; 16 GB of memory for the narrator). Used by .github/workflows/make-video.yml too.
# `bash setup.sh voice` = only what records the narrator, `bash setup.sh film` = only what draws and mixes, nothing = both. Running it again is safe.
# Every version is exact (requirements/, package-lock.json), and nothing from the internet is run before its fingerprint is checked.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
what=${1:-all}; root=$([ "$(id -u)" = 0 ] || echo sudo)
case $what in all|voice|fast-voice|film) ;; *) echo "Usage: bash setup.sh [voice|fast-voice|film]" >&2; exit 2 ;; esac
python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || { echo "This needs Python 3.12 or newer; you have $(python3 -V)." >&2; exit 1; }
$root apt-get update -q && $root apt-get install -yq ffmpeg python3-venv curl xz-utils libegl1 libegl-mesa0 libgl1-mesa-dri

if [ "$what" = fast-voice ]; then
  python3 -m venv ~/fast-voice
  "$HOME/fast-voice/bin/pip" install -q kokoro-onnx==0.7.0 soundfile==0.14.0 scipy==1.18.1 faster-whisper==1.2.1
  "$HOME/fast-voice/bin/pip" check
  echo "Ready."
  exit 0
fi

pips() {   # pips <folder> <requirements> <torch packages...>: torch from its own index and the rest from PyPI, so neither index can slip in a package of the other
  python3 -m venv ~/"$1"; "$HOME/$1/bin/pip" install -q --no-deps --index-url https://download.pytorch.org/whl/cpu "${@:3}"
  "$HOME/$1/bin/pip" install -q --no-deps -r "requirements/$2.txt"; "$HOME/$1/bin/pip" check
}
if [ "$what" != film ]; then
  pips jett voice torch==2.16.0 torchaudio==2.11.1
fi

node_from_nodejs_org() {   # the official download, checked against the fingerprint written here
  local v=v22.24.0 cpu sum tmp
  case $(uname -m) in
    x86_64) cpu=x64; sum=d97f6cf3dcda8aac8401ffc168b0e6b6debb387a10816752e40e4bc88de33fa2 ;;
    aarch64) cpu=arm64; sum=2c80687029b236cb3db838be270e061391b6cee0bf32ac9aa303a3f15c405152 ;;
    *) echo "Install Node 22 yourself, then run this again." >&2; exit 1 ;;
  esac
  tmp=$(mktemp -d); trap 'rm -rf "$tmp"' RETURN; curl -fsSL --proto '=https' -o "$tmp/node.tar.xz" "https://nodejs.org/dist/$v/node-$v-linux-$cpu.tar.xz"
  echo "$sum  $tmp/node.tar.xz" | sha256sum -c --quiet || { echo "The Node download is not the file it should be; nothing was installed." >&2; exit 1; }
  $root tar -xJf "$tmp/node.tar.xz" -C /usr/local --strip-components=1 --no-same-owner --exclude='*/README.md' --exclude='*/LICENSE' --exclude='*/CHANGELOG.md'
}
if [ "$what" != voice ]; then
  python3 -c 'import numpy' 2>/dev/null || python3 -m pip install -q -r requirements/film.txt || python3 -m pip install -q --break-system-packages -r requirements/film.txt
  (command -v node >/dev/null && node -e 'process.exit(parseInt(process.versions.node) < 20)') || node_from_nodejs_org
  npm ci --no-audit --no-fund --ignore-scripts
  export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}"
  $root env "PATH=$PATH" npx --no-install playwright install-deps chromium; npx --no-install playwright install chromium
fi
echo "Ready."
