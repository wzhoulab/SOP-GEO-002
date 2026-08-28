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
canonical_existing_path() {
  candidate="$1"
  hops=0
  while [ -L "$candidate" ]; do
    hops=$((hops + 1))
    [ "$hops" -le 40 ] || return 1
    link_target="$(readlink "$candidate" 2>/dev/null)" || return 1
    case "$link_target" in
      /*) candidate="$link_target" ;;
      *) candidate="$(dirname -- "$candidate")/$link_target" ;;
    esac
  done
  canonical_parent="$(CDPATH= cd -- "$(dirname -- "$candidate")" 2>/dev/null && pwd -P)" || return 1
  canonical_path="$canonical_parent/$(basename -- "$candidate")"
  [ -e "$canonical_path" ] || return 1
  printf '%s\n' "$canonical_path"
}
toolchain_path="$(json_value toolchain_path)"
case "$toolchain_path" in
  .local/share/SOP-GEO-002/toolchains/*) ;;
  *) echo 'SOP-GEO-002: invalid managed toolchain path' >&2; exit 2 ;;
esac
toolchain_dir="$HOME_DIR/$toolchain_path"
resolved_toolchain="$(canonical_existing_path "$toolchain_dir" || true)"
python_runtime="$toolchain_dir/bin/python3"
resolved_python="$(canonical_existing_path "$python_runtime" || true)"
case "$resolved_toolchain:$resolved_python" in
  "$PRODUCT_ROOT"/toolchains/*:"$resolved_toolchain"/*) ;;
  *) echo 'SOP-GEO-002: managed Python is missing or escapes the product toolchain' >&2; exit 2 ;;
esac
[ -x "$python_runtime" ] || { echo 'SOP-GEO-002: managed Python is missing or invalid' >&2; exit 2; }
exec "$python_runtime" "$PRODUCT_ROOT/lifecycle.py" --uninstall
