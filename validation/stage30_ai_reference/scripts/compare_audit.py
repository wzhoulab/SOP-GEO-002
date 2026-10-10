#!/usr/bin/env python3
"""Compare independent audit re-adjudications with the main Stage #30 decisions."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

csv.field_size_limit(10**9)
AXES = ("axis_bulk", "axis_rna", "axis_tech")


def load_units(paths):
    out = {}
    for p in paths:
        opener = gzip.open if str(p).endswith(".gz") else open
        with opener(p, "rt") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                out[row["unit_id"]] = row
    return out


def load_gse(paths):
    out = {}
    for p in paths:
        with open(p) as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                out[row.get("gse") or row["gse_accession"]] = row
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--main-units", nargs="+", required=True)
    ap.add_argument("--main-gse", nargs="+", required=True)
    ap.add_argument("--audit-glob", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    import glob
    main_units = load_units(args.main_units)
    main_gse = load_gse(args.main_gse)
    audit_units = load_units(sorted(glob.glob(args.audit_glob + "/*.units.tsv")))
    audit_gse = load_gse(sorted(glob.glob(args.audit_glob + "/*.gse.tsv")))

    unit_cmp = Counter()
    axis_diff = Counter()
    disagreements = []
    for uid, a in audit_units.items():
        m = main_units.get(uid)
        if not m:
            unit_cmp["AUDIT_ONLY"] += 1
            continue
        if a["unit_state"] == m["unit_state"]:
            unit_cmp["AGREE"] += 1
        else:
            unit_cmp["DISAGREE"] += 1
        for ax in AXES:
            if a[ax] != m[ax]:
                axis_diff[ax] += 1
                disagreements.append({
                    "unit_id": uid, "axis": ax, "main": m[ax], "audit": a[ax],
                    "main_rationale": m["rationale"], "audit_rationale": a["rationale"],
                    "main_evidence": m["evidence"], "audit_evidence": a["evidence"],
                })
    gse_cmp = Counter()
    for g, a in audit_gse.items():
        m = main_gse.get(g)
        if not m:
            gse_cmp["AUDIT_ONLY"] += 1
            continue
        gse_cmp["AGREE" if a["gse_state"] == m["gse_state"] else "DISAGREE"] += 1
        if a["gse_state"] != m["gse_state"]:
            disagreements.append({
                "unit_id": f"GSE:{g}", "axis": "gse_state", "main": m["gse_state"], "audit": a["gse_state"],
                "main_rationale": m.get("gse_rationale", ""), "audit_rationale": a.get("gse_rationale", ""),
                "main_evidence": "", "audit_evidence": "",
            })

    report = {
        "audit_gse": len(audit_gse),
        "audit_units": len(audit_units),
        "unit_states": dict(unit_cmp),
        "gse_states": dict(gse_cmp),
        "axis_disagreements": dict(axis_diff),
        "disagreement_rows": len(disagreements),
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n")
    with open(Path(args.out).with_suffix(".disagreements.tsv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=["unit_id", "axis", "main", "audit", "main_rationale", "audit_rationale", "main_evidence", "audit_evidence"])
        w.writeheader()
        w.writerows(disagreements)
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
