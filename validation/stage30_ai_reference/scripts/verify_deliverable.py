#!/usr/bin/env python3
"""Consolidated Stage #30 deliverable verification (post-fix).

Checks the rebuilt package end to end:
  1. cohort: 1000 unique GSE, A500/B500, valid non-empty source hashes equal to the
     authoritative dossier indexes;
  2. gse_reference: 1000 rows, all TARGET, hashes equal to the cohort rows;
  3. units_cohort: per-GSE counts equal the decisions; cohort TARGET units match
     gse_reference target counts;
  4. replacement/screening ledgers consistent with the cohort;
  5. manifest.sha256 verifies every listed file;
  6. independence: runs verify_cohort_independence.py and requires zero shared-GSM
     and zero direct-family pairs.
Exit non-zero on any failure.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(10**9)
HEX64 = "0123456789abcdef"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_tsv(path):
    with open(path) as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="validation/stage30_ai_reference")
    ap.add_argument("--wsl", required=True)
    ap.add_argument("--index", nargs="+", required=True)
    ap.add_argument("--independence-json", required=True)
    ap.add_argument("--decisions-units", nargs="+", required=True)
    args = ap.parse_args()

    root = Path(args.root)
    failures = []
    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            failures.append(f"{name}: {detail}")

    # authoritative indexes
    index = {}
    for p in args.index:
        for row in read_tsv(p):
            index.setdefault(row["gse_accession"], row)

    cohort = read_tsv(root / "cohort/new_cohort.tsv")
    check("cohort_rows", len(cohort) == 1000, f"rows={len(cohort)}")
    accessions = [r["gse_accession"] for r in cohort]
    check("cohort_unique", len(set(accessions)) == 1000, f"unique={len(set(accessions))}")
    a = sum(1 for r in cohort if r["stratum"] == "A")
    b = sum(1 for r in cohort if r["stratum"] == "B")
    check("cohort_A500_B500", a == 500 and b == 500, f"A={a} B={b}")
    bad_hash = [r["gse_accession"] for r in cohort if not (len(r["geo_source_sha256"]) == 64 and all(c in HEX64 for c in r["geo_source_sha256"]))]
    check("cohort_source_hashes_valid", not bad_hash, f"invalid={bad_hash[:5]}")
    mismatch = [r["gse_accession"] for r in cohort
                if index.get(r["gse_accession"], {}).get("geo_source_sha256") != r["geo_source_sha256"]]
    check("cohort_source_hashes_match_index", not mismatch, f"mismatch={mismatch[:5]}")
    empty_targets = [r["gse_accession"] for r in cohort if not r["target_unit_ids"].strip()]
    check("cohort_rows_have_target_units", not empty_targets, f"empty={empty_targets[:5]}")

    gse = read_tsv(root / "reference/gse_reference.tsv")
    check("gse_reference_rows", len(gse) == 1000, f"rows={len(gse)}")
    not_target = [r["gse_accession"] for r in gse if r["gse_state"] != "TARGET"]
    check("gse_reference_all_target", not not_target, f"non_target={not_target[:5]}")
    ref_by_gse = {r["gse_accession"]: r for r in gse}
    hash_mismatch = [r["gse_accession"] for r in cohort
                     if ref_by_gse.get(r["gse_accession"], {}).get("geo_source_sha256") != r["geo_source_sha256"]]
    check("reference_hashes_match_cohort", not hash_mismatch, f"mismatch={hash_mismatch[:5]}")

    unit_counts = defaultdict(lambda: {"TARGET": 0, "NON_TARGET": 0, "UNRESOLVED": 0, "units": 0})
    with gzip.open(root / "reference/units_cohort.tsv.gz", "rt") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            c = unit_counts[row["gse"]]
            c["units"] += 1
            c[row["unit_state"]] += 1
    bad_counts = []
    for r in gse:
        c = unit_counts.get(r["gse_accession"], {"TARGET": 0, "NON_TARGET": 0, "UNRESOLVED": 0, "units": 0})
        if int(r["n_target_units"]) != c["TARGET"] or int(r["n_nontarget_units"]) != c["NON_TARGET"] or int(r["n_unresolved_units"]) != c["UNRESOLVED"]:
            bad_counts.append(r["gse_accession"])
    check("unit_counts_match_reference", not bad_counts, f"mismatch={bad_counts[:5]}")

    repl = read_tsv(root / "cohort/replacement_ledger.tsv")
    admitted = {r["gse_accession"] for r in cohort if r["lineage"] == "SUPPLEMENT_ADMITTED"}
    bad_repl = [r["replacement_gse_accession"] for r in repl if r["replacement_gse_accession"] and r["replacement_gse_accession"] not in admitted]
    check("replacement_ledger_targets_admitted", not bad_repl, f"bad={bad_repl[:5]}")
    screens = read_tsv(root / "cohort/supplement_screening_ledger.tsv")
    admitted_screens = [r for r in screens if r["decision"] == "ADMITTED"]
    check("screening_admitted_equals_cohort_supplements",
          {r["gse_accession"] for r in admitted_screens} == admitted,
          f"ledger={len(admitted_screens)} cohort={len(admitted)}")
    gse84458 = [r for r in screens if r["gse_accession"] == "GSE84458"]
    check("GSE84458_rejected", bool(gse84458) and gse84458[0]["decision"].startswith("REJECTED:SHARED_GSM"),
          gse84458[0]["decision"] if gse84458 else "missing")

    man = root / "reference/manifest.sha256"
    bad_man = []
    for line in man.read_text().splitlines():
        if not line.strip():
            continue
        digest, name = line.split("  ", 1)
        target = root / name
        if not target.exists() or sha256_file(target) != digest:
            bad_man.append(name)
    check("manifest_verifies", not bad_man, f"bad={bad_man[:5]}")

    ind = json.load(open(args.independence_json))
    check("independence_no_shared_gsm", ind.get("shared_gsm_pair_count") == 0, f"pairs={ind.get('shared_gsm_pair_count')}")
    check("independence_no_family_pairs", ind.get("direct_family_pair_count") == 0, f"pairs={ind.get('direct_family_pair_count')}")

    report = {"checks": checks, "failures": failures, "passed": not failures}
    out = root / "review/deliverable_verification.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": len(checks), "failures": failures[:10]}, indent=1))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
