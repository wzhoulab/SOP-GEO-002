#!/usr/bin/env python3
"""Normalize Stage #30 decision evidence anchors to the dossier's canonical anchors.

Reviewers sometimes cited the dossier file line number instead of the anchor's
embedded SOFT line number. This script maps such citations to the canonical
anchor of the exact dossier line they point at (same GSM/field/line), or - when
only the field is unambiguous - to the field's canonical anchor. Every change is
recorded in a normalization report with before/after file hashes. No scientific
content (axes, states, rationale) is modified.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(10**9)

SERIES_ANCHOR_RE = re.compile(r"^S:([a-z_]+):(\d+)\|")
GSM_ANCHOR_RE = re.compile(r"^  G:(GSM\d+)\.([a-z_]+):(\d+)\|")
REL_RE = re.compile(r"^  G:(GSM\d+)\.rel_sra:(\d+)\|")
NOSRX_RE = re.compile(r"^  G:(GSM\d+)\.rel\|")
UNIT_ANCHOR_RE = re.compile(r"(G:GSM\d+\.[a-z_]+:\d+|S:[a-z_]+:\d+)")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_maps(dossier: Path):
    anchors = set()
    file_line_map = {}
    field_anchors = defaultdict(list)
    with open(dossier) as fh:
        for file_line, line in enumerate(fh, 1):
            m = SERIES_ANCHOR_RE.match(line)
            if m:
                a = f"S:{m.group(1)}:{m.group(2)}"
                anchors.add(a)
                file_line_map.setdefault(file_line, []).append(a)
                field_anchors[f"S:{m.group(1)}"].append(a)
                continue
            m = REL_RE.match(line)
            if m:
                a = f"G:{m.group(1)}.rel_sra:{m.group(2)}"
                anchors.add(a)
                file_line_map.setdefault(file_line, []).append(a)
                field_anchors[f"G:{m.group(1)}.rel_sra"].append(a)
                continue
            m = NOSRX_RE.match(line)
            if m:
                a = f"G:{m.group(1)}.rel"
                anchors.add(a)
                file_line_map.setdefault(file_line, []).append(a)
                field_anchors[f"G:{m.group(1)}.rel"].append(a)
                continue
            m = GSM_ANCHOR_RE.match(line)
            if m:
                a = f"G:{m.group(1)}.{m.group(2)}:{m.group(3)}"
                anchors.add(a)
                file_line_map.setdefault(file_line, []).append(a)
                field_anchors[f"G:{m.group(1)}.{m.group(2)}"].append(a)
                continue
    return anchors, file_line_map, field_anchors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", required=True)
    ap.add_argument("--decisions-glob", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()

    index = {r["gse_accession"]: r["dossier_path"] for r in csv.DictReader(open(args.index), delimiter="\t")}
    maps = {}
    import glob as g
    report = {"files": [], "total_rewritten": 0, "unresolved": []}
    for path in sorted(g.glob(args.decisions_glob)):
        before = sha256_file(Path(path))
        rows = list(csv.DictReader(open(path), delimiter="\t"))
        if not rows:
            continue
        fieldnames = list(rows[0].keys())
        changed = 0
        for row in rows:
            gse = row["gse"]
            if gse not in maps:
                maps[gse] = build_maps(Path(index[gse]))
            anchors, file_line_map, field_anchors = maps[gse]
            parts = [p for p in row["evidence"].split(";") if p]
            new_parts = []
            for p in parts:
                if p in anchors:
                    new_parts.append(p)
                    continue
                if p.endswith(":None"):
                    gsm_part = p.split(".")[0][2:] if p.startswith("G:") else ""
                    rel_anchor = f"G:{gsm_part}.rel"
                    if rel_anchor in anchors:
                        new_parts.append(rel_anchor)
                        changed += 1
                        continue
                m = UNIT_ANCHOR_RE.fullmatch(p)
                if not m:
                    new_parts.append(p)
                    if p and not p.startswith(("X:", "E:")):
                        report["unresolved"].append(f"{path}:{row['unit_id']}:{p}")
                    continue
                prefix, num = p.rsplit(":", 1)
                try:
                    file_line = int(num)
                except ValueError:
                    new_parts.append(p)
                    report["unresolved"].append(f"{path}:{row['unit_id']}:{p}")
                    continue
                candidates = file_line_map.get(file_line, [])
                match = [a for a in candidates if a.startswith(prefix + ":")]
                if match:
                    new_parts.append(match[0])
                    changed += 1
                elif prefix in field_anchors:
                    new_parts.append(field_anchors[prefix][0])
                    changed += 1
                else:
                    new_parts.append(p)
                    report["unresolved"].append(f"{path}:{row['unit_id']}:{p}")
            row["evidence"] = ";".join(new_parts)
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fieldnames, delimiter="\t")
            w.writeheader()
            w.writerows(rows)
        after = sha256_file(Path(path))
        report["total_rewritten"] += changed
        report["files"].append({"file": path, "rewritten": changed, "sha256_before": before, "sha256_after": after})
    report["unresolved_count"] = len(report["unresolved"])
    Path(args.report).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"files": len(report["files"]), "rewritten": report["total_rewritten"], "unresolved": report["unresolved_count"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
