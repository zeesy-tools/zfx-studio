#!/usr/bin/env bash
# One command setup, nothing system-wide. Safe to run again. Ends with READY or a clear fix.
set -e
cd "$(dirname "$0")/.."
HERE=$(pwd -P)
. scripts/where.sh
chmod +x zfx.sh install.sh scripts/setup.sh  # lost when files are uploaded through a browser
NEED="import mediapipe, cv2, PIL, uharfbuzz, freetype, faster_whisper"
if ! { [ -x "$VENV"/bin/python ] && "$VENV"/bin/python -c "$NEED" 2>/dev/null; }; then
  PY=""
  for v in python3.12 python3.11 python3.10 python3.9 python3; do
    command -v $v >/dev/null && $v -c 'import sys; sys.exit(not (3, 9) <= sys.version_info[:2] <= (3, 12))' 2>/dev/null && { PY=$v; break; }
  done
  mkdir -p "$(dirname "$VENV")"
  echo "Installing (about 850 MB in $VENV, a few minutes)..."
  if [ -n "$PY" ]; then
    [ -x "$VENV"/bin/python ] || "$PY" -m venv "$VENV"
    "$VENV"/bin/python -m pip --version >/dev/null 2>&1 || "$VENV"/bin/python -m ensurepip -U >/dev/null
    "$VENV"/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
  elif command -v uv >/dev/null; then
    [ -x "$VENV"/bin/python ] || uv venv -q --python 3.12 "$VENV"
    uv pip install -q --python "$VENV"/bin/python -r requirements.txt
  else
    echo "NEED: Python 3.9 to 3.12  (Mac: brew install python@3.12 | or install uv from https://docs.astral.sh/uv and run this again)"; exit 1
  fi
fi
if ! command -v ffmpeg >/dev/null && [ ! -x "$VENV"/bin/ffmpeg ]; then
  echo "ffmpeg not found: adding a private copy"
  if "$VENV"/bin/python -m pip --version >/dev/null 2>&1; then "$VENV"/bin/python -m pip install -q "imageio-ffmpeg>=0.5,<1"
  else uv pip install -q --python "$VENV"/bin/python "imageio-ffmpeg>=0.5,<1"; fi
  ln -sf "$("$VENV"/bin/python -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')" "$VENV"/bin/ffmpeg
fi
exec ./zfx.sh doctor
