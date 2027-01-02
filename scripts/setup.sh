#!/usr/bin/env bash
# The private Python environment for ZFX Studio, then a check and a small test video. Safe to run again.
# Ends with READY (0), an install that failed and was undone (1), or installed but something is missing (3).
set -euo pipefail
cd "$(dirname "$0")/.."
HERE=$(pwd -P)
. scripts/where.sh
if [ -d .git ]; then git config core.fileMode false 2>/dev/null || true; fi  # so that the next line does not block "git pull"
chmod +x zfx.sh install.sh scripts/setup.sh 2>/dev/null || true  # lost when files are uploaded through a browser

UV_VERSION=0.13.16
uv_sum() {
  case "$1" in
    aarch64-apple-darwin) echo 6705a3fdf9d789910aeb02bcd0b5aa865c62e7a524c5ef997599f263d98ec94c ;;
    x86_64-unknown-linux-gnu) echo 26978cb79bfc8ce241cbe9d991003bd83a261c4e585d54c8a02901ee4783f806 ;;
  esac
}
sha() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

export ORT_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_TELEMETRY=1
TMP="" NEW="" NEWPY=""
undo() {
  local code=$?
  trap - EXIT
  if [ -n "$TMP" ]; then rm -rf "$TMP"; fi
  if [ "$code" -ne 0 ] && [ "$code" -ne 3 ]; then
    if [ -n "$NEW" ]; then rm -rf "$NEW"; fi
    if [ -n "$NEWPY" ]; then rm -rf "$NEWPY"; fi
    echo "FAILED: the Python packages were not installed$([ -n "$NEW" ] && echo ", and the half-made folder was removed"). Check the internet connection and run it again."
  fi
  exit "$code"
}
trap undo EXIT
trap 'exit 130' INT TERM

# A small program that brings its own Python, for computers without a suitable one. Checked before it runs.
get_uv() {
  local sys
  case "$(uname -s)-$(uname -m)" in Darwin-arm64) sys=aarch64-apple-darwin ;; Linux-x86_64) sys=x86_64-unknown-linux-gnu ;; *)
    echo "NEED: Python 3.9 to 3.12"; return 1 ;; esac
  TMP=$(mktemp -d)
  echo "No Python 3.9 to 3.12 here: getting a private one with uv $UV_VERSION"
  curl -fsSL --proto '=https' -o "$TMP/uv.tgz" "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-$sys.tar.gz"
  [ "$(sha "$TMP/uv.tgz")" = "$(uv_sum "$sys")" ] || { echo "STOP: the downloaded uv does not have the expected SHA-256. It was not run."; return 1; }
  tar -xzf "$TMP/uv.tgz" -C "$TMP" --strip-components 1
  UV="$TMP/uv"
  [ -d "$VENV-python" ] || NEWPY="$VENV-python"
  mkdir -p "$VENV-python"; touch "$VENV-python/.zfx"
  export UV_PYTHON_INSTALL_DIR="$VENV-python" UV_CACHE_DIR="$TMP/cache" UV_NO_CONFIG=1
}

# Only ready-made packages with the SHA-256 in the lock file; nothing is built, so no package code runs while installing
add() {
  if [ -z "${UV:-}" ] && "$VENV"/bin/python -m pip --version >/dev/null 2>&1; then
    "$VENV"/bin/python -m pip install -q --disable-pip-version-check --require-hashes --only-binary :all: -r "$1"
  else
    "${UV:-uv}" pip install -q --python "$VENV"/bin/python --require-hashes --only-binary :all: -r "$1"
  fi
}

LOCK=$(sha requirements.lock)
if ! { [ -x "$VENV"/bin/python ] && "$VENV"/bin/python -c pass 2>/dev/null && [ "$(cat "$VENV/zfx-lock" 2>/dev/null)" = "$LOCK" ]; }; then
  mkdir -p "$(dirname "$VENV")"
  free=$(df -Pk "$(dirname "$VENV")" | awk 'NR==2 {print int($4 / 1024)}')
  if [ ! -d "$VENV" ] && [ "$free" -lt 2500 ]; then echo "STOP: only $free MB free. ZFX Studio needs 2500 MB while installing."; exit 1; fi
  if ! { [ -x "$VENV"/bin/python ] && "$VENV"/bin/python -c pass 2>/dev/null; }; then
    [ -e "$VENV" ] || NEW="$VENV"
    PY=""
    for v in python3.12 python3.11 python3.10 python3.9 python3; do
      command -v $v >/dev/null && $v -c 'import sys, venv, ensurepip; sys.exit(not (3, 9) <= sys.version_info[:2] <= (3, 12))' 2>/dev/null && { PY=$v; break; }
    done
    if [ -n "$PY" ]; then "$PY" -m venv --clear "$VENV"
    else
      if command -v uv >/dev/null; then UV=uv; else get_uv; fi
      "$UV" venv -q --clear --python 3.12 "$VENV"
    fi
  fi
  if [ -z "${UV:-}" ] && ! "$VENV"/bin/python -m pip --version >/dev/null 2>&1 && ! command -v uv >/dev/null; then get_uv; fi
  echo "Installing the packages (about 950 MB, a few minutes)..."
  add requirements.lock
  echo "$LOCK" > "$VENV/zfx-lock"
fi
if ! command -v ffmpeg >/dev/null && [ ! -x "$VENV"/bin/ffmpeg ]; then
  echo "ffmpeg not found: adding a private copy"
  if [ -z "${UV:-}" ] && ! "$VENV"/bin/python -m pip --version >/dev/null 2>&1 && ! command -v uv >/dev/null; then get_uv; fi
  add requirements-ffmpeg.lock
  ln -sf "$("$VENV"/bin/python -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')" "$VENV"/bin/ffmpeg
fi
./zfx.sh doctor || exit 3
./zfx.sh selftest || exit 3
