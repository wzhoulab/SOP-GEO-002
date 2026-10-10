#!/usr/bin/env python3
"""Build reproducible review batches for the Stage #30 original-cohort review.

Batches follow the accepted Stage A selection order (candidate_cohort.tsv) and
are packed to a target unit count. Output: review/batches/<batch_id>.manifest.tsv
plus a batches_index.tsv. Pure deterministic packing; no review outcomes involved.
"""
from __future__ import annotations

import argparse
import csv
import gzip
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/dossiers/original/dossier_index.tsv")
    ap.add_argument("--cohort", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-v1.6.1/validation/stage_a_cohort/candidate_cohort.tsv")
    ap.add_argument("--out", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference/review/batches")
    ap.add_argument("--target-units", type=int, default=800)
    ap.add_argument("--prefix", default="orig")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    cohort = {}
    with open(args.cohort) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            cohort[row["gse_accession"]] = row

    rows = list(csv.DictReader(open(args.index), delimiter="\t"))
    rows.sort(key=lambda r: int(cohort[r["gse_accession"]]["selection_event_order"]))

    batches = []
    cur = []
    cur_units = 0
    for r in rows:
        u = int(r["review_unit_count"])
        gse = r["gse_accession"]
        if cur and cur_units + u > args.target_units:
            batches.append((cur, cur_units))
            cur, cur_units = [], 0
        cur.append(r)
        cur_units += u
    if cur:
        batches.append((cur, cur_units))

    index_rows = []
    for i, (members, units) in enumerate(batches, 1):
        batch_id = f"{args.prefix}_b{i:03d}"
        path = out / f"{batch_id}.manifest.tsv"
        with open(path, "w", newline="") as fh:
            w = csv.writer(fh, delimiter="\t")
            w.writerow(["gse_accession", "stratum", "selection_event_order", "review_unit_count", "dossier_path", "dossier_sha256", "geo_source_sha256"])
            for r in members:
                gse = r["gse_accession"]
                w.writerow([gse, cohort[gse]["stratum"], cohort[gse]["selection_event_order"], r["review_unit_count"], r["dossier_path"], r["dossier_sha256"], r["geo_source_sha256"]])
        index_rows.append((batch_id, str(path), len(members), units))

    with open(out / "batches_index.tsv", "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["batch_id", "manifest_path", "gse_count", "review_unit_count"])
        for row in index_rows:
            w.writerow(row)
    print(f"batches: {len(index_rows)}, total gse: {sum(r[2] for r in index_rows)}, total units: {sum(r[3] for r in index_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
