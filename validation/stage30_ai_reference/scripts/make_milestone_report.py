#!/usr/bin/env python3
"""Compact Stage #30 milestone report from the merged review tables."""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import json
from pathlib import Path

csv.field_size_limit(10**9)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", required=True)
    ap.add_argument("--gse", required=True)
    ap.add_argument("--cohort", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-v1.6.1/validation/stage_a_cohort/candidate_cohort.tsv")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    stratum = {}
    with open(args.cohort) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            stratum[row["gse_accession"]] = row["stratum"]

    gse_rows = list(csv.DictReader(open(args.gse), delimiter="\t"))
    states = collections.Counter((r["stratum"], r["gse_state"]) for r in gse_rows)
    units = collections.Counter()
    axis_unres = collections.Counter()
    axis_nontarget = collections.Counter()
    notpublic = 0
    nosrx = 0
    with gzip.open(args.units, "rt") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            units[row["unit_state"]] += 1
            for ax in ("axis_bulk", "axis_rna", "axis_tech"):
                if row[ax] == "UNRESOLVED":
                    axis_unres[ax] += 1
                if row[ax] == "NON_TARGET":
                    axis_nontarget[ax] += 1
            if "NOT_PUBLIC" in row["evidence"] or "UNAVAILABLE" in row["evidence"]:
                notpublic += 1
            if row["srx"] == "NO_SRX":
                nosrx += 1

    report = {
        "reviewed_gse": len(gse_rows),
        "expected_gse": 1000,
        "gse_states": {f"{k[0]}_{k[1]}": v for k, v in sorted(states.items())},
        "unit_states": dict(units),
        "axis_unresolved_units": dict(axis_unres),
        "axis_nontarget_units": dict(axis_nontarget),
        "not_public_source_units": notpublic,
        "gsm_only_units": nosrx,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
