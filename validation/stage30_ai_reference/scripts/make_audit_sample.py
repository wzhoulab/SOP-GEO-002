#!/usr/bin/env python3
"""Deterministic Stage #30 audit sample plan (independent verification).

Draws a seeded, risk-proportionate sample of GSEs from the merged review for
independent re-adjudication, plus targeted categories (GSE NON_TARGET or
UNRESOLVED, B mixed-branch claims, conflict-bearing rationales, not-public
source cases). Output is a worklist for a different reviewer instance.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(10**9)
SEED = "SOP-GEO-002-issue30-audit-20261010"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", required=True, help="units_<label>.tsv.gz")
    ap.add_argument("--gse", required=True, help="gse_<label>.tsv")
    ap.add_argument("--index", required=True, help="dossier_index.tsv of reviewed GSEs")
    ap.add_argument("--strata", default="all")
    ap.add_argument("--out", required=True)
    ap.add_argument("--random-per-stratum", type=int, default=8)
    ap.add_argument("--targeted-max", type=int, default=25)
    ap.add_argument("--extra-tsv", default=None, help="extra worklist rows: gse_accession, kind, reasons")
    args = ap.parse_args()

    idx = {r["gse_accession"]: r for r in csv.DictReader(open(args.index), delimiter="\t")}
    gse_rows = list(csv.DictReader(open(args.gse), delimiter="\t"))
    units = defaultdict(list)
    with gzip.open(args.units, "rt") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            units[row["gse"]].append(row)

    rng = random.Random(int(hashlib.sha256(SEED.encode()).hexdigest()[:16], 16))
    plan = {"seed": SEED, "random": [], "targeted": []}

    # random sample within stratum (A/B) x gse_state
    buckets = defaultdict(list)
    for row in gse_rows:
        buckets[(row.get("stratum", "?"), row["gse_state"])].append(row.get("gse") or row["gse_accession"])
    for key in sorted(buckets):
        sample = rng.sample(sorted(buckets[key]), min(args.random_per_stratum, len(buckets[key])))
        for g in sample:
            plan["random"].append({"gse_accession": g, "stratum": key[0], "gse_state": key[1]})

    # targeted: GSE-level non-target/unresolved, mixed-branch claims, conflicts, not-public
    targeted = {}
    for row in gse_rows:
        g = row.get("gse") or row["gse_accession"]
        if row["gse_state"] != "TARGET":
            targeted.setdefault(g, []).append(f"GSE_{row['gse_state']}")
        if row.get("mixed_branch_state") == "CONFIRMED":
            targeted.setdefault(g, []).append("MIXED_CONFIRMED")
        for u in units.get(g, []):
            if "conflict" in u["rationale"].lower() or "noted" in u["rationale"].lower():
                targeted.setdefault(g, []).append("CONFLICT_NOTE")
                break
            if "NOT_PUBLIC" in u["evidence"] or "NOT_PUBLIC" in u["rationale"]:
                targeted.setdefault(g, []).append("NOT_PUBLIC")
                break
    keys = sorted(targeted)
    rng.shuffle(keys)
    for g in keys[: args.targeted_max]:
        plan["targeted"].append({"gse_accession": g, "reasons": sorted(set(targeted[g]))})

    extra_rows = []
    if args.extra_tsv:
        extra_rows = list(csv.DictReader(open(args.extra_tsv), delimiter="\t"))
    plan["counts"] = {"random": len(plan["random"]), "targeted": len(plan["targeted"]), "extra": len(extra_rows), "gse_total": len(gse_rows)}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, indent=2) + "\n")
    with open(out.with_suffix(".tsv"), "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["gse_accession", "kind", "stratum", "gse_state", "dossier_path", "reasons"])
        for row in plan["random"]:
            g = row["gse_accession"]
            w.writerow([g, "RANDOM", row.get("stratum", ""), row.get("gse_state", ""), idx.get(g, {}).get("dossier_path", ""), ""])
        for row in plan["targeted"]:
            g = row["gse_accession"]
            w.writerow([g, "TARGETED", "", "", idx.get(g, {}).get("dossier_path", ""), ",".join(row["reasons"])])
        for row in extra_rows:
            g = row["gse_accession"]
            w.writerow([g, row.get("kind", "EXTRA"), "", "", idx.get(g, {}).get("dossier_path", ""), row.get("reasons", "")])
    print(json.dumps(plan["counts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
