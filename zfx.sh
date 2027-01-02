#!/bin/sh
# Run from anywhere: ~/.claude/skills/zfx-studio/zfx.sh doctor
HERE=$(cd "$(dirname "$0")" && pwd -P)
. "$HERE/scripts/where.sh"
[ -x "$VENV/bin/python" ] || { echo "Not set up yet. Run: bash \"$HERE/install.sh\""; exit 1; }
PATH="$PATH:$VENV/bin" MPLCONFIGDIR="${MPLCONFIGDIR:-$VENV/matplotlib}" PYTHONPATH="$HERE" exec "$VENV/bin/python" -m zfx "$@"
