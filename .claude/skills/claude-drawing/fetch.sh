#!/bin/sh
# Gets cloveric/claude-drawing-skill (MIT) at the reviewed commit, code and docs only (no 150 MB of sample pictures).
set -eu
sha=6af36dc717b63d6ddafb54d2eaa120cacd99ab4d
dir="${1:-$HOME/.cache/claude-drawing}"
if [ "$(git -C "$dir" rev-parse HEAD 2>/dev/null)" != "$sha" ]; then
  git init -q "$dir"
  git -C "$dir" sparse-checkout set --no-cone '/lib/' '/docs/*.md' '/examples/*.py' '/SKILL.md' '/LICENSE' '/requirements.txt'
  git -C "$dir" fetch -q --depth 1 --filter=blob:none https://github.com/cloveric/claude-drawing-skill "$sha"
  git -C "$dir" checkout -q "$sha"
fi
python3 -c 'import numpy, PIL' 2>/dev/null || python3 -m pip install -q -r "$dir/requirements.txt"
echo "$dir"
