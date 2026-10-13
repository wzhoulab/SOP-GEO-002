#!/usr/bin/env python3
"""Stage #30 full-cohort independence verification.

Checks, across the WHOLE selected roster (both strata, all pairs):
  1. shared GSM membership (complete current GEO roster incl. GSM-only members),
  2. directly documented bidirectional SuperSeries/SubSeries relationships.

Membership comes from the review dossiers' complete member headers
(`### GSMxxxx`), which include GSM-only members; family edges come from the
Series relation lines (`SuperSeries of:` / `SubSeries of:`) and are treated as
undirected pairs. No BioProject/BioSample/title inference.

Outputs a compact report JSON and (optionally) edge TSVs.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import re
import time
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(10**9)

GSM_HEADER_RE = re.compile(r"^### (GSM\d+)")
GSM_ONLY_RE = re.compile(r"^  G:(GSM\d+)\.rel\| NO_SRX_RELATION")
FAMILY_RE = re.compile(r"^S:relation:\d+\| (SuperSeries of|SubSeries of):\s*(GSE\d+)", re.I)
FAMILY_MULTI_RE = re.compile(r"^S:relation:\d+\| (SuperSeries of|SubSeries of):\s*(.*)$", re.I)
GSE_RE = re.compile(r"(GSE\d+)")


def load_dossier_index(paths):
    out = {}
    for p in paths:
        for row in csv.DictReader(open(p), delimiter="\t"):
            out.setdefault(row["gse_accession"], row["dossier_path"])
    return out


def parse_dossier(path: Path):
    gsms = set()
    family = set()
    gsm_only = set()
    for line in open(path, errors="replace"):
        m = GSM_HEADER_RE.match(line)
        if m:
            gsms.add(m.group(1))
            continue
        m = GSM_ONLY_RE.match(line)
        if m:
            gsm_only.add(m.group(1))
            continue
        m = FAMILY_MULTI_RE.match(line)
        if m:
            for g in GSE_RE.findall(m.group(2)):
                family.add(g)
    return gsms, family, gsm_only


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cohort", required=True)
    ap.add_argument("--index", nargs="+", required=True, help="dossier_index files (original + supplement)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--edges-dir", default=None)
    ap.add_argument("--max-shared-list", type=int, default=20)
    args = ap.parse_args()

    cohort_rows = list(csv.DictReader(open(args.cohort), delimiter="\t"))
    index = load_dossier_index(args.index)

    members = {}
    families = {}
    gsm_only_members = {}
    missing = []
    for row in cohort_rows:
        gse = row["gse_accession"]
        path = index.get(gse)
        if not path or not Path(path).exists():
            missing.append(gse)
            members[gse] = set()
            families[gse] = set()
            gsm_only_members[gse] = set()
            continue
        gsms, fam, gsm_only = parse_dossier(Path(path))
        members[gse] = gsms
        families[gse] = {f for f in fam if f != gse}
        gsm_only_members[gse] = gsm_only

    # shared GSM pairs via inverted index
    gsm_to_gses = defaultdict(list)
    for gse, gsms in members.items():
        for g in gsms:
            gsm_to_gses[g].append(gse)
    pair_shared = defaultdict(set)
    for gsm, gses in gsm_to_gses.items():
        if len(gses) > 1:
            for i in range(len(gses)):
                for j in range(i + 1, len(gses)):
                    pair_shared[tuple(sorted((gses[i], gses[j])))].add(gsm)

    # family pairs: direct edge between two selected GSEs, either recorded direction
    selected = set(members)
    family_pairs = {}
    for gse, fam in families.items():
        for other in fam:
            if other in selected:
                family_pairs[tuple(sorted((gse, other)))] = family_pairs.get(tuple(sorted((gse, other))), True)

    rows = []
    for (a, b), gsms in sorted(pair_shared.items()):
        stratum = {x: next(r["stratum"] for r in cohort_rows if r["gse_accession"] == x) for x in (a, b)}
        rows.append({
            "gse_a": a, "stratum_a": stratum[a], "lineage_a": next(r["lineage"] for r in cohort_rows if r["gse_accession"] == a),
            "gse_b": b, "stratum_b": stratum[b], "lineage_b": next(r["lineage"] for r in cohort_rows if r["gse_accession"] == b),
            "shared_gsm_count": len(gsms), "shared_gsm_sample": ";".join(sorted(gsms)[: args.max_shared_list]),
            "direct_family_edge": "YES" if (a, b) in family_pairs else "NO",
        })
    family_rows = []
    for (a, b) in sorted(family_pairs):
        in_shared = (a, b) in pair_shared
        family_rows.append({
            "gse_a": a, "gse_b": b,
            "relation_recorded_a_to_b": "YES" if b in families.get(a, set()) else "NO",
            "relation_recorded_b_to_a": "YES" if a in families.get(b, set()) else "NO",
            "shared_gsm_count": len(pair_shared.get((a, b), [])),
            "in_shared_pair_list": "YES" if in_shared else "NO",
        })

    report = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cohort_rows": len(cohort_rows),
        "roster_gse": len(members),
        "dossier_missing": missing,
        "total_membership_gsm": sum(len(v) for v in members.values()),
        "gsm_only_members": sum(len(v) for v in gsm_only_members.values()),
        "gsm_only_gse": len({g for g, v in gsm_only_members.items() if v}),
        "shared_gsm_pair_count": len(rows),
        "shared_gsm_pairs": rows,
        "direct_family_pair_count": len(family_rows),
        "direct_family_pairs": family_rows,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n")
    if args.edges_dir:
        ed = Path(args.edges_dir)
        ed.mkdir(parents=True, exist_ok=True)
        with open(ed / "shared_gsm_pairs.tsv", "w", newline="") as fh:
            w = csv.DictWriter(fh, delimiter="\t", fieldnames=["gse_a", "stratum_a", "lineage_a", "gse_b", "stratum_b", "lineage_b", "shared_gsm_count", "shared_gsm_sample", "direct_family_edge"])
            w.writeheader()
            w.writerows(rows)
        with open(ed / "direct_family_pairs.tsv", "w", newline="") as fh:
            w = csv.DictWriter(fh, delimiter="\t", fieldnames=["gse_a", "gse_b", "relation_recorded_a_to_b", "relation_recorded_b_to_a", "shared_gsm_count", "in_shared_pair_list"])
            w.writeheader()
            w.writerows(family_rows)
    print(json.dumps({"shared_gsm_pair_count": len(rows), "direct_family_pair_count": len(family_rows), "roster_gse": len(members), "dossier_missing": len(missing)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
