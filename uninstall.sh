#!/usr/bin/env bash
set -eu
PRODUCT_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
if [ ! -f "$PRODUCT_ROOT/lifecycle.py" ]; then
  printf '%s\n' 'SOP-GEO-002: already uninstalled'
  exit 0
fi
HOME_DIR="${HOME:?HOME is required}"
MANIFEST="$PRODUCT_ROOT/INSTALL_MANIFEST.json"
python3_path="$(command -v python3 || true)"
[ -n "$python3_path" ] && [ -x "$python3_path" ] || { echo 'SOP-GEO-002: host python3 is required' >&2; exit 2; }
exec "$python3_path" "$PRODUCT_ROOT/lifecycle.py" --uninstall
