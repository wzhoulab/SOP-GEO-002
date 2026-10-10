#!/usr/bin/env python3
"""Compare the targeted risk re-adjudications with the original Stage #30 decisions."""
from __future__ import annotations

import argparse
import csv
import glob
import gzip
import json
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--main-units", nargs="+", required=True)
    ap.add_argument("--audit-glob", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    main = load_units(args.main_units)
    risk = {}
    for p in sorted(glob.glob(args.audit_glob)):
        with open(p) as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                risk[row["unit_id"]] = row

    changes = []
    agree = 0
    for uid, a in risk.items():
        m = main.get(uid)
        if not m:
            changes.append({"unit_id": uid, "kind": "AUDIT_ONLY", "axis": "", "main": "", "audit": "", "main_rationale": "", "audit_rationale": a.get("rationale", ""), "main_evidence": "", "audit_evidence": a.get("evidence", "")})
            continue
        if a["unit_state"] != m["unit_state"]:
            changes.append({"unit_id": uid, "kind": "STATE", "axis": "unit_state", "main": m["unit_state"], "audit": a["unit_state"], "main_rationale": m["rationale"], "audit_rationale": a["rationale"], "main_evidence": m["evidence"], "audit_evidence": a["evidence"]})
        else:
            agree += 1
        for ax in AXES:
            if a[ax] != m[ax]:
                changes.append({"unit_id": uid, "kind": "AXIS", "axis": ax, "main": m[ax], "audit": a[ax], "main_rationale": m["rationale"], "audit_rationale": a["rationale"], "main_evidence": m["evidence"], "audit_evidence": a["evidence"]})

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=["unit_id", "kind", "axis", "main", "audit", "main_rationale", "audit_rationale", "main_evidence", "audit_evidence"])
        w.writeheader()
        w.writerows(changes)
    report = {"risk_units": len(risk), "state_agreement": agree, "change_rows": len(changes),
              "state_changes": sum(1 for c in changes if c["kind"] == "STATE"),
              "axis_only_changes": sum(1 for c in changes if c["kind"] == "AXIS")}
    Path(str(out).replace(".tsv", ".json")).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
