#!/usr/bin/env bash
set -eu
PRODUCT_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
if [ ! -f "$PRODUCT_ROOT/lifecycle.py" ]; then
  printf '%s\n' 'SOP-GEO-002: already uninstalled'
  exit 0
fi
HOME_DIR="${HOME:?HOME is required}"
MANIFEST="$PRODUCT_ROOT/INSTALL_MANIFEST.json"
json_value() {
  key="$1"
  awk -F'"' -v wanted="$key" '{ for (i = 1; i <= NF; i++) if ($i == wanted) { print $(i + 2); exit } }' "$MANIFEST"
}
toolchain_path="$(json_value toolchain_path)"
case "$toolchain_path" in
  .local/share/SOP-GEO-002/toolchains/*) ;;
  *) echo 'SOP-GEO-002: invalid managed toolchain path' >&2; exit 2 ;;
esac
toolchain_dir="$HOME_DIR/$toolchain_path"
resolved_toolchain="$(readlink -e "$toolchain_dir" 2>/dev/null || true)"
python_runtime="$toolchain_dir/bin/python3"
resolved_python="$(readlink -e "$python_runtime" 2>/dev/null || true)"
case "$resolved_toolchain:$resolved_python" in
  "$PRODUCT_ROOT"/toolchains/*:"$resolved_toolchain"/*) ;;
  *) echo 'SOP-GEO-002: managed Python is missing or escapes the product toolchain' >&2; exit 2 ;;
esac
[ -x "$python_runtime" ] || { echo 'SOP-GEO-002: managed Python is missing or invalid' >&2; exit 2; }
exec "$python_runtime" "$PRODUCT_ROOT/lifecycle.py" --uninstall
