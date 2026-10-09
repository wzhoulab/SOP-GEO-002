#!/usr/bin/env python3
"""Create or verify a stable inventory of captured official Stage B source files."""

from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import sys


FIELDS = ["relative_path", "bytes", "sha256"]


def digest(path: pathlib.Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def inventory(root: pathlib.Path) -> list[dict[str, str]]:
    if not root.is_dir():
        raise ValueError(f"source root is not a directory: {root}")
    rows = []
    for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
        if path.is_symlink():
            raise ValueError(f"symlink is not permitted in the frozen source corpus: {path}")
        if path.is_file():
            rows.append({
                "relative_path": path.relative_to(root).as_posix(),
                "bytes": str(path.stat().st_size),
                "sha256": digest(path),
            })
    return rows


def write(path: pathlib.Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != FIELDS:
            raise ValueError(f"unexpected inventory columns: {reader.fieldnames}")
        return list(reader)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=pathlib.Path,
                        help="stable local root containing captured official source files")
    parser.add_argument("--inventory", required=True, type=pathlib.Path,
                        help="TSV inventory to create or verify")
    parser.add_argument("--verify", action="store_true",
                        help="compare the current root byte-for-byte with an existing inventory")
    args = parser.parse_args()
    try:
        actual = inventory(args.root)
        if args.verify:
            expected = read(args.inventory)
            if actual != expected:
                expected_map = {row["relative_path"]: row for row in expected}
                actual_map = {row["relative_path"]: row for row in actual}
                missing = sorted(expected_map.keys() - actual_map.keys())
                added = sorted(actual_map.keys() - expected_map.keys())
                changed = sorted(key for key in expected_map.keys() & actual_map.keys()
                                 if expected_map[key] != actual_map[key])
                print(f"FAIL missing={len(missing)} added={len(added)} changed={len(changed)}", file=sys.stderr)
                for label, values in (("missing", missing), ("added", added), ("changed", changed)):
                    for value in values[:10]:
                        print(f"{label}: {value}", file=sys.stderr)
                return 1
            print(f"PASS files={len(actual)} inventory={args.inventory}")
        else:
            write(args.inventory, actual)
            print(f"WROTE files={len(actual)} inventory={args.inventory}")
    except (OSError, ValueError, csv.Error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
