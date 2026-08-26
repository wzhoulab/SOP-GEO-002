#!/usr/bin/env bash
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)"
OUTPUT="${1:-$ROOT/dist}"
if [ "$#" -gt 0 ]; then shift; fi
exec python3 "$ROOT/python/product_lifecycle.py" --build-bundle --source-root "$ROOT" --output "$OUTPUT" "$@"
