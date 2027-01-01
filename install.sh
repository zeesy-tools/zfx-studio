#!/usr/bin/env bash
# Installs ZFX Studio as a Claude Code skill: bash install.sh
# Links this folder into ~/.claude/skills and sets it up. Nothing else on the computer is changed.
set -e
HERE=$(cd "$(dirname "$0")" && pwd -P)
SKILLS="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
TO="$SKILLS/zfx-studio"
mkdir -p "$SKILLS"
if [ "$(cd "$TO" 2>/dev/null && pwd -P)" = "$HERE" ]; then
  echo "Already linked: $TO"
elif [ -e "$TO" ] || [ -L "$TO" ]; then
  echo "STOP: $TO already exists and is something else. Move it away, then run this again. Nothing was changed."; exit 1
else
  ln -s "$HERE" "$TO"
  echo "Linked $TO -> $HERE  (keep this folder; to uninstall, delete the link and this folder)"
fi
bash "$HERE/scripts/setup.sh"
echo 'Open a new Claude Code session and say: "edit my video /path/to/video.mp4"'
