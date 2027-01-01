#!/usr/bin/env bash
# Installs ZFX Studio as a Claude Code skill. Two ways, same result:
#   curl -fsSL https://raw.githubusercontent.com/zeesy-tools/zfx-studio/main/install.sh | bash
#   bash install.sh          (from a folder you downloaded)
# The first way puts the program in ~/zfx-studio (or $ZFX_DIR). It is linked into ~/.claude/skills; nothing else is changed.
set -e
main() {
  REPO="${ZFX_REPO:-https://github.com/zeesy-tools/zfx-studio}"
  HERE=""
  case "${BASH_SOURCE[0]:-}" in */*|install.sh) HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P) ;; esac
  if [ -z "$HERE" ] || [ ! -f "$HERE/zfx/engine.py" ]; then
    HERE="${ZFX_DIR:-$HOME/zfx-studio}"
    if [ -f "$HERE/zfx/engine.py" ]; then
      echo "Already downloaded: $HERE"
      if [ -d "$HERE/.git" ]; then git -C "$HERE" pull -q --ff-only || echo "Could not update it; using the copy that is there."; fi
    elif [ -e "$HERE" ] && [ -n "$(ls -A "$HERE" 2>/dev/null)" ]; then
      echo "STOP: $HERE already exists and is something else. Set ZFX_DIR to another folder. Nothing was changed."; exit 1
    elif command -v git >/dev/null && git --version >/dev/null 2>&1; then
      echo "Downloading to $HERE"; git clone -q --depth 1 "$REPO" "$HERE"
    else
      echo "Downloading to $HERE"; mkdir -p "$HERE"
      curl -fsSL "$REPO/archive/refs/heads/main.tar.gz" | tar -xz --strip-components 1 -C "$HERE"
    fi
    HERE=$(cd "$HERE" && pwd -P)
  fi
  SKILLS="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
  TO="$SKILLS/zfx-studio"
  mkdir -p "$SKILLS"
  if [ "$(cd "$TO" 2>/dev/null && pwd -P)" = "$HERE" ]; then
    echo "Already linked: $TO"
  elif [ -e "$TO" ] || [ -L "$TO" ]; then
    echo "STOP: $TO already exists and is something else. Move it away, then run this again."; exit 1
  else
    ln -s "$HERE" "$TO"
    echo "Linked $TO -> $HERE  (keep this folder; to uninstall, delete the link and this folder)"
  fi
  bash "$HERE/scripts/setup.sh" </dev/null
  echo 'Open a new Claude Code session and say: "edit my video /path/to/video.mp4"'
}
main "$@"  # everything is in a function, so a download that stops half way runs nothing
