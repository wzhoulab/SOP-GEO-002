#!/usr/bin/env bash
set -eu
PRODUCT_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
if [ ! -f "$PRODUCT_ROOT/lifecycle.py" ]; then
  printf '%s\n' 'SOP-GEO-002: already uninstalled'
  exit 0
fi
python3 "$PRODUCT_ROOT/lifecycle.py" --uninstall
