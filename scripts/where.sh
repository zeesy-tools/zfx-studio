# Where the private Python environment lives. A plugin folder is replaced on every update, so there it is kept outside.
case "$HERE" in
  */plugins/cache/*) VENV="${ZFX_VENV:-$HOME/.cache/zfx-studio/venv}" ;;
  *) VENV="${ZFX_VENV:-$HERE/.venv}" ;;
esac
