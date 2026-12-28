#!/usr/bin/env bash
# Installs everything the film machine needs on Ubuntu / Debian / WSL (about 8 GB; 16 GB of memory for the narrator). Used by .github/workflows/make-video.yml too.
# `bash setup.sh voice` = only what records the narrator, `bash setup.sh film` = only what draws and mixes, nothing = both.
set -euo pipefail
what=${1:-all}; root=$([ "$(id -u)" = 0 ] || echo sudo)
$root apt-get update -q && $root apt-get install -yq ffmpeg python3-venv libegl1 libegl-mesa0 libgl1-mesa-dri
if [ "$what" != film ]; then
  python3 -m venv ~/jett
  ~/jett/bin/pip install -q --index-url https://download.pytorch.org/whl/cpu torch==2.16.0 torchaudio==2.11.1
  ~/jett/bin/pip install -q "transformers @ https://github.com/huggingface/transformers/archive/4e8ef1340c02b58cb706b748da08c19b20f3d08b.zip" \
    accelerate==1.16.0 zyphra-textnorm==0.4.3 safetensors==0.8.0 faster-whisper==1.2.1 ctranslate2==4.9.4 librosa==1.0.1 praat-parselmouth==0.4.7 soundfile==0.14.0
  python3 -m venv ~/scorer
  ~/scorer/bin/pip install -q --index-url https://download.pytorch.org/whl/cpu torch==2.6.0
  ~/scorer/bin/pip install -q librosa==1.1.0 soundfile==0.14.0 huggingface_hub
fi
if [ "$what" != voice ]; then
  python3 -c 'import numpy' 2>/dev/null || pip install -q numpy || pip install -q --break-system-packages numpy
  command -v node >/dev/null || { curl -fsSL https://deb.nodesource.com/setup_22.x | $root -E bash - && $root apt-get install -yq nodejs; }
  NODE_PATH=$(npm root -g) node -e 'require("playwright")' 2>/dev/null || { $root npm install -g playwright@1.63.0 && $root env PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}" npx --yes playwright@1.63.0 install --with-deps chromium; }
fi
echo "Ready."
