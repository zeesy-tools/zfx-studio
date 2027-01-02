#!/usr/bin/env bash
# Installs ZFX Studio. Nothing system-wide, no administrator rights, no account. Safe to run again.
#   git clone https://github.com/zeesy-tools/zfx-studio && bash zfx-studio/install.sh
# See first what it would do:  bash install.sh --dry-run        All options:  bash install.sh --help
set -euo pipefail

usage() {
  cat <<'TEXT'
bash install.sh [options]
  --dry-run       show what would happen, change nothing
  --prefix DIR    put the program in DIR (default: the folder this file is in)
  --link          add it to Claude Code without asking (a link in ~/.claude/skills)
  --no-link       do not add it to Claude Code
  --yes           answer yes to every question, for scripts and agents
  --uninstall     remove the link and the private Python environment
TEXT
}

say() { printf '%s\n' "$*"; }
stop() { say "STOP: $*"; exit 1; }

# Asks on the terminal, also when this script comes through a pipe. Without a terminal the answer is no.
ask() {
  [ "$YES" = 1 ] && return 0
  local a
  if [ -t 0 ]; then read -r -p "$1 [Y/n] " a || return 1
  elif [ -t 1 ] && { : </dev/tty; } 2>/dev/null; then read -r -p "$1 [Y/n] " a </dev/tty || return 1
  else return 1; fi
  case "$a" in ''|y|Y|yes|Yes|YES) return 0 ;; *) return 1 ;; esac
}

linked() { [ -L "$TO" ] && [ "$(cd "$TO" 2>/dev/null && pwd -P)" = "$HERE" ]; }

uninstall() {
  [ -f "$HERE/zfx/engine.py" ] || stop "ZFX Studio is not in $HERE. Use --prefix with its folder."
  . "$HERE/scripts/where.sh"
  say "This removes:"
  linked && say "  $TO (the link)"
  for d in "$VENV" "$VENV-python"; do [ -d "$d" ] && say "  $d ($(du -sh "$d" | cut -f1 | tr -d ' '))"; done
  say "It keeps your videos, your settings (~/.zfx), the speech model (~/.cache/huggingface) and the program folder."
  [ "$DRY" = 1 ] && { say "Dry run: nothing was changed."; exit 0; }
  ask "Remove them?" || stop "nothing was removed. Without a terminal, add --yes."
  if linked; then rm "$TO"; fi
  if [ -f "$VENV/pyvenv.cfg" ]; then rm -rf "$VENV"; fi
  if [ -f "$VENV-python/.zfx" ]; then rm -rf "$VENV-python"; fi
  say "Removed. To delete the program too: rm -rf \"$HERE\""
}

CREATED=""
undo() {
  local code=$?
  trap - EXIT
  if [ "$code" -ne 0 ] && [ -n "$CREATED" ]; then
    rm -rf "$CREATED"
    say "The install did not finish. $CREATED was removed again; nothing else was changed."
  fi
  exit "$code"
}

main() {
  DRY=0 YES=0 LINK=ask REMOVE=0 PREFIX="${ZFX_DIR:-}"
  while [ $# -gt 0 ]; do
    case "$1" in
      --dry-run) DRY=1 ;;
      --yes|-y) YES=1 ;;
      --link) LINK=yes ;;
      --no-link) LINK=no ;;
      --uninstall) REMOVE=1 ;;
      --prefix) [ $# -gt 1 ] || stop "--prefix needs a folder"; PREFIX=$2; shift ;;
      --prefix=*) PREFIX=${1#*=} ;;
      -h|--help) usage; exit 0 ;;
      *) usage; stop "unknown option $1" ;;
    esac
    shift
  done
  REPO="${ZFX_REPO:-https://github.com/zeesy-tools/zfx-studio}"
  SKILLS="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
  TO="$SKILLS/zfx-studio"

  # Where are the program files: next to this script, or still to be downloaded?
  FROM=""
  case "${BASH_SOURCE[0]:-}" in */*|install.sh) FROM=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P) ;; esac
  [ -n "$FROM" ] && [ -f "$FROM/zfx/engine.py" ] || FROM=""
  HERE="${PREFIX:-${FROM:-$HOME/zfx-studio}}"
  case "$HERE" in "~/"*) HERE="$HOME/${HERE#\~/}" ;; /*) ;; *) HERE="$PWD/$HERE" ;; esac
  if [ -d "$HERE" ]; then HERE=$(cd "$HERE" && pwd -P); fi
  [ "$REMOVE" = 1 ] && { uninstall; exit 0; }

  # Say no before anything is downloaded, not after
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64|Linux-x86_64) ;;
    Darwin-x86_64) [ "$(sysctl -n sysctl.proc_translated 2>/dev/null || echo 0)" = 1 ] && stop "this terminal runs in Intel mode (Rosetta). Open a normal terminal and run it again."
      stop "Intel Macs are not supported: some of the packages no longer exist for them." ;;
    Linux-*) stop "only 64-bit Intel/AMD Linux is supported: the face detection package does not exist for $(uname -m)." ;;
    *) stop "Windows is not supported. Linux inside WSL may work, but nobody has tested it." ;;
  esac
  HAVE=0
  if [ -f "$HERE/zfx/engine.py" ]; then HAVE=1
  elif [ -e "$HERE" ] && [ -n "$(ls -A "$HERE" 2>/dev/null)" ]; then stop "$HERE already exists and is something else. Choose another folder with --prefix. Nothing was changed."; fi
  if [ "$LINK" != no ] && { [ -e "$TO" ] || [ -L "$TO" ]; } && ! linked; then
    stop "$TO already exists and belongs to something else. Move it away, or use --no-link. Nothing was changed."
  fi

  say "ZFX Studio will use:"
  say "  $HERE  the program$([ "$HAVE" = 1 ] && echo " (already there)")"
  say "  $HERE/.venv  private Python packages, about 950 MB, from PyPI; every file is checked against requirements.lock"
  say "  $TO  a link, so that Claude Code finds it$([ "$LINK" = ask ] && echo " (only if you agree)"; [ "$LINK" = no ] && echo " (no: --no-link)")"
  say "  Only if missing: ffmpeg (private copy from PyPI), Python 3.12 (private copy, through uv from GitHub)"
  say "  Later, with the first speech: a speech model, 480 MB, from Hugging Face"
  [ "$DRY" = 1 ] && { say "Dry run: nothing was changed."; exit 0; }

  if [ "$LINK" = ask ]; then
    if linked || ask "Add ZFX Studio to Claude Code (link in $SKILLS)?"; then LINK=yes; else LINK=later; fi
  fi

  trap undo EXIT
  trap 'exit 130' INT TERM
  if [ "$HAVE" = 0 ]; then
    [ -d "$HERE" ] || CREATED="$HERE"
    if [ -n "$FROM" ]; then
      mkdir -p "$HERE"
      tar -C "$FROM" --exclude ./.venv --exclude ./.venv-python -cf - . | tar -C "$HERE" -xf -
    elif command -v git >/dev/null && git --version >/dev/null 2>&1; then
      say "Downloading the program"; git clone -q --depth 1 "$REPO" "$HERE"
    else
      say "Downloading the program"; mkdir -p "$HERE"
      curl -fsSL "$REPO/archive/refs/heads/main.tar.gz" | tar -xz --strip-components 1 -C "$HERE"
    fi
    HERE=$(cd "$HERE" && pwd -P)
  elif [ -z "$FROM" ] && [ -d "$HERE/.git" ]; then
    git -C "$HERE" pull -q --ff-only || say "Could not update the program; using the copy that is there."
  fi

  code=0
  bash "$HERE/scripts/setup.sh" </dev/null || code=$?
  if [ "$code" = 3 ]; then CREATED=""; say "Everything is installed, but something above still needs you. Then run: bash \"$HERE/install.sh\""; fi
  [ "$code" = 0 ] || exit "$code"
  CREATED=""

  if [ "$LINK" = yes ] && ! linked; then mkdir -p "$SKILLS"; ln -s "$HERE" "$TO"; say "Linked $TO"; fi
  if [ "$LINK" = yes ]; then say 'READY. Open a new Claude Code session and say: "edit my video /path/to/video.mp4"'
  else
    say "READY. From a terminal: \"$HERE/zfx.sh\" edit /path/to/video.mp4"
    [ "$LINK" = later ] && say "Claude Code does not know it yet. To add it: bash \"$HERE/install.sh\" --link"
  fi
  say "To remove it: bash \"$HERE/install.sh\" --uninstall"
}
main "$@"  # everything is in a function, so a download that stops half way runs nothing
