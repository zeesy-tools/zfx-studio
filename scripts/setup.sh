#!/usr/bin/env bash
# One command setup, inside this folder only. Safe to run again. Ends with READY or a clear fix.
set -e
cd "$(dirname "$0")/.."
chmod +x zfx.sh install.sh scripts/setup.sh  # lost when files are uploaded through a browser
NEED="import mediapipe, cv2, PIL, uharfbuzz, freetype, faster_whisper"
if ! { [ -x .venv/bin/python ] && .venv/bin/python -c "$NEED" 2>/dev/null; }; then
  PY=""
  for v in python3.12 python3.11 python3.10 python3.9 python3; do
    command -v $v >/dev/null && $v -c 'import sys; sys.exit(not (3, 9) <= sys.version_info[:2] <= (3, 12))' 2>/dev/null && { PY=$v; break; }
  done
  echo "Installing (about 850 MB in this folder, a few minutes)..."
  if [ -n "$PY" ]; then
    [ -x .venv/bin/python ] || "$PY" -m venv .venv
    .venv/bin/python -m pip --version >/dev/null 2>&1 || .venv/bin/python -m ensurepip -U >/dev/null
    .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
  elif command -v uv >/dev/null; then
    [ -x .venv/bin/python ] || uv venv -q --python 3.12 .venv
    uv pip install -q --python .venv/bin/python -r requirements.txt
  else
    echo "NEED: Python 3.9 to 3.12  (Mac: brew install python@3.12 | or install uv from https://docs.astral.sh/uv and run this again)"; exit 1
  fi
fi
if ! command -v ffmpeg >/dev/null && [ ! -x .venv/bin/ffmpeg ]; then
  echo "ffmpeg not found: adding a copy inside this folder"
  if .venv/bin/python -m pip --version >/dev/null 2>&1; then .venv/bin/python -m pip install -q "imageio-ffmpeg>=0.5,<1"
  else uv pip install -q --python .venv/bin/python "imageio-ffmpeg>=0.5,<1"; fi
  ln -sf "$(.venv/bin/python -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')" .venv/bin/ffmpeg
fi
exec ./zfx.sh doctor
