#!/usr/bin/env python3
"""Package the Stage #30 new cohort reference tables and identity manifest."""
from __future__ import annotations

import argparse
import csv
import glob
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(10**9)
WT = "/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference"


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
    ap.add_argument("--wsl", required=True, help="WSL stage30 root")
    ap.add_argument("--out", default=f"{WT}/reference")
    args = ap.parse_args()
    wsl = Path(args.wsl)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    cohort = read_tsv(f"{WT}/cohort/new_cohort.tsv")
    cohort_gse = {r["gse_accession"] for r in cohort}

    # merged gse decisions
    gse_dec = {}
    for p in glob.glob(str(wsl / "review/batches/*.gse.tsv")) + glob.glob(str(wsl / "review/supp_batches/*/*.gse.tsv")):
        for row in read_tsv(p):
            gse_dec[row["gse"]] = row

    # merged dossier index (original + supplements)
    dossier_index = {}
    for p in glob.glob(str(wsl / "dossiers/original/dossier_index.tsv")):
        for row in read_tsv(p):
            dossier_index[row["gse_accession"]] = row
    for p in glob.glob(str(wsl / "dossiers/supplement/*/dossier_index.tsv")):
        for row in read_tsv(p):
            if row["gse_accession"] not in dossier_index:
                dossier_index[row["gse_accession"]] = row

    # reference gse table
    ref_rows = []
    for r in cohort:
        gse = r["gse_accession"]
        d = gse_dec.get(gse, {})
        idx = dossier_index.get(gse, {})
        ref_rows.append({
            "position": r["position"], "stratum": r["stratum"], "gse_accession": gse, "lineage": r["lineage"],
            "original_selection_event_order": r["original_selection_event_order"],
            "original_selection_position": r["original_selection_position"],
            "supplement_phase": r["supplement_phase"], "supplement_pool_order": r["supplement_pool_order"],
            "gse_state": d.get("gse_state", ""),
            "n_gsm": d.get("n_gsm", ""), "n_units": d.get("n_units", ""),
            "n_target_units": d.get("n_target_units", ""), "n_nontarget_units": d.get("n_nontarget_units", ""),
            "n_unresolved_units": d.get("n_unresolved_units", ""),
            "target_unit_ids": d.get("target_unit_ids", ""),
            "mixed_branch_state": d.get("mixed_branch_state", ""),
            "batch_id": d.get("batch_id", ""),
            "dossier_sha256": idx.get("dossier_sha256", ""),
            "geo_source_sha256": idx.get("geo_source_sha256", ""),
            "gse_rationale": d.get("gse_rationale", ""),
        })
    fields = ["position", "stratum", "gse_accession", "lineage", "original_selection_event_order", "original_selection_position",
              "supplement_phase", "supplement_pool_order", "gse_state", "n_gsm", "n_units", "n_target_units",
              "n_nontarget_units", "n_unresolved_units", "target_unit_ids", "mixed_branch_state", "batch_id",
              "dossier_sha256", "geo_source_sha256", "gse_rationale"]
    with open(out / "gse_reference.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, delimiter="\t")
        w.writeheader()
        w.writerows(ref_rows)

    # units reference: cohort units
    units_by_gse = defaultdict(list)
    for p in glob.glob(str(Path(WT) / "review/units_original.tsv.gz")):
        with gzip.open(p, "rt") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                units_by_gse[row["gse"]].append(row)
    for p in glob.glob(str(wsl / "review/supp_batches/*/*.units.tsv")):
        with open(p) as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                units_by_gse[row["gse"]].append(row)
    ufields = ["unit_id", "gse", "gsm", "srx", "axis_bulk", "axis_rna", "axis_tech", "unit_state", "evidence", "rationale"]
    cohort_units = 0
    with gzip.open(out / "units_cohort.tsv.gz", "wt") as fh:
        w = csv.DictWriter(fh, fieldnames=ufields, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        for gse in sorted(cohort_gse):
            for row in units_by_gse.get(gse, []):
                w.writerow(row)
                cohort_units += 1
    supp_units = 0
    with gzip.open(out / "units_supplement_reviewed.tsv.gz", "wt") as fh:
        w = csv.DictWriter(fh, fieldnames=ufields, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        for p in glob.glob(str(wsl / "review/supp_batches/*/*.units.tsv")):
            with open(p) as fh2:
                for row in csv.DictReader(fh2, delimiter="\t"):
                    w.writerow(row)
                    supp_units += 1
    original_set = set()
    import csv as _csv
    with open("/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-v1.6.1/validation/stage_a_cohort/candidate_cohort.tsv") as _fh:
        for _row in _csv.DictReader(_fh, delimiter="\t"):
            original_set.add(_row["gse_accession"])
    # diagnostic units (original non-retained)
    retained = {r["gse_accession"] for r in cohort if r["lineage"] == "ORIGINAL_RETAINED"}
    diag_units = 0
    with gzip.open(out / "units_diagnostic_pool.tsv.gz", "wt") as fh:
        w = csv.DictWriter(fh, fieldnames=ufields, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        for gse, rows in units_by_gse.items():
            if gse not in original_set or gse in cohort_gse:
                continue
            for row in rows:
                w.writerow(row)
                diag_units += 1

    # combined dossier index for cohort
    with open(out / "dossier_index_cohort.tsv", "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["gse_accession", "dossier_path", "dossier_sha256", "gsm_count", "srx_count", "geo_source_sha256", "review_unit_count"])
        for r in cohort:
            idx = dossier_index.get(r["gse_accession"], {})
            w.writerow([r["gse_accession"], idx.get("dossier_path", ""), idx.get("dossier_sha256", ""), idx.get("gsm_count", ""), idx.get("srx_count", ""), idx.get("geo_source_sha256", ""), idx.get("review_unit_count", "")])

    # B-stratum scientific denominators (selection stratum vs confirmed mixed assay)
    import gzip as _gzip
    b_rows = [r for r in ref_rows if r["stratum"] == "B"]
    b_mixed = {}
    for r in b_rows:
        b_mixed[r["mixed_branch_state"] or "UNSET"] = b_mixed.get(r["mixed_branch_state"] or "UNSET", 0) + 1
    b_gse_set = {r["gse_accession"] for r in b_rows}
    cohort_states = {"TARGET": 0, "NON_TARGET": 0, "UNRESOLVED": 0}
    sib_units = 0
    sib_unit_states = {"TARGET": 0, "NON_TARGET": 0, "UNRESOLVED": 0}
    with _gzip.open(out / "units_cohort.tsv.gz", "rt") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            cohort_states[row["unit_state"]] = cohort_states.get(row["unit_state"], 0) + 1
            if row["gse"] in b_gse_set:
                sib_units += 1
                sib_unit_states[row["unit_state"]] = sib_unit_states.get(row["unit_state"], 0) + 1
    denominators = {
        "b_selection_stratum_gse": len(b_rows),
        "b_mixed_state_counts": b_mixed,
        "b_independently_confirmed_mixed_assay_denominator": b_mixed.get("CONFIRMED", 0),
        "b_mixed_unconfirmed_gse": b_mixed.get("UNCONFIRMED", 0),
        "cohort_unit_states": cohort_states,
        "b_stratum_member_units": sib_units,
        "b_stratum_unit_states": sib_unit_states,
        "note": "B is a GEO selection stratum. The independently confirmed mixed-assay denominator is the CONFIRMED count; member-level mixed/other-assay specificity uses the evidenced non-target sibling units above, not the full B stratum by assumption.",
    }
    (out / "b_stratum_denominators.json").write_text(json.dumps(denominators, indent=2) + "\n")

    manifest = {
        "stage": "SOP-GEO-002 Issue #30 AI reference and replenished cohort",
        "cohort_rows": len(cohort),
        "cohort_units": cohort_units,
        "supplement_reviewed_units": supp_units,
        "diagnostic_pool_units": diag_units,
        "sha256": {
            "cohort/new_cohort.tsv": sha256_file(Path(f"{WT}/cohort/new_cohort.tsv")),
            "cohort/replacement_ledger.tsv": sha256_file(Path(f"{WT}/cohort/replacement_ledger.tsv")),
            "cohort/diagnostic_pool.tsv": sha256_file(Path(f"{WT}/cohort/diagnostic_pool.tsv")),
            "cohort/supplement_screening_ledger.tsv": sha256_file(Path(f"{WT}/cohort/supplement_screening_ledger.tsv")),
            "reference/gse_reference.tsv": sha256_file(out / "gse_reference.tsv"),
            "reference/units_cohort.tsv.gz": sha256_file(out / "units_cohort.tsv.gz"),
            "reference/units_supplement_reviewed.tsv.gz": sha256_file(out / "units_supplement_reviewed.tsv.gz"),
            "reference/units_diagnostic_pool.tsv.gz": sha256_file(out / "units_diagnostic_pool.tsv.gz"),
            "reference/dossier_index_cohort.tsv": sha256_file(out / "dossier_index_cohort.tsv"),
            "reference/b_stratum_denominators.json": sha256_file(out / "b_stratum_denominators.json"),
            "method_freeze/method_freeze.md": sha256_file(Path(f"{WT}/method_freeze.md")),
            "method_freeze/method_freeze.json": sha256_file(Path(f"{WT}/method_freeze.json")),
            "method_freeze/reviewer_brief.md": sha256_file(Path(f"{WT}/reviewer_brief.md")),
            "cohort/supplement_order_A.tsv": sha256_file(Path(f"{WT}/cohort/supplement_order_A.tsv")),
            "cohort/supplement_order_B.tsv": sha256_file(Path(f"{WT}/cohort/supplement_order_B.tsv")),
            "cohort/supplement_exclusions.tsv": sha256_file(Path(f"{WT}/cohort/supplement_exclusions.tsv")),
        },
    }
    (out / "manifest.sha256.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with open(out / "manifest.sha256", "w") as fh:
        for name, digest in manifest["sha256"].items():
            fh.write(f"{digest}  {name}\n")
    print(json.dumps({k: v for k, v in manifest.items() if k != "sha256"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
