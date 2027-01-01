#!/bin/sh
# Run from anywhere: ~/.claude/skills/zfx-studio/zfx.sh doctor
HERE=$(cd "$(dirname "$0")" && pwd -P)
[ -x "$HERE/.venv/bin/python" ] || { echo "Not set up yet. Run: bash \"$HERE/scripts/setup.sh\""; exit 1; }
PATH="$PATH:$HERE/.venv/bin" PYTHONPATH="$HERE" exec "$HERE/.venv/bin/python" -m zfx "$@"
