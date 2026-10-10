#!/usr/bin/env python3
"""Freeze a deterministic, risk-stratified sample from the returned Stage B candidate.

The sampling frame reads only structured candidate projections and the field names,
entity accessions, and non-empty status of the saved GEO parser output. It never
prints or saves source text. Human source review begins only after this script and
its generated 1,000-row sampling frame are committed.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path


SEED = "SOP-GEO-002-issue29-owner-return-diagnostic-v1"
SCHEMA_PROBE_GSE = "GSE196052"
UNRESOLVED_AXIS_ORDER = (("observation_state", "O"),
                         ("transcriptome_state", "R"),
                         ("technology_state", "T"))
METHOD_FIELDS = {
    "Sample_description", "Sample_molecule_ch1", "Sample_extract_protocol_ch1",
    "Sample_library_strategy", "Sample_library_source", "Sample_library_selection",
}
SERIES_TEXT_FIELDS = {"Series_summary", "Series_overall_design"}
CURRENT_GEO_SNAPSHOT = "STAGE_B_CURRENT"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_tsv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def digest_rank(category: str, gse: str) -> str:
    return hashlib.sha256(f"{SEED}\0{category}\0{gse}".encode()).hexdigest()


def count_bin(value: int) -> str:
    if value == 0:
        return "0"
    if value == 1:
        return "1"
    if value <= 5:
        return "2-5"
    return "6+"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--geo-fields", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-reference-manifest-sha256",
                        default="82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158")
    args = parser.parse_args()

    ref_dir = args.reference_dir
    gse_rows = read_tsv(ref_dir / "gse_reference.tsv")
    gsm_rows = read_tsv(ref_dir / "gsm_reference.tsv")
    unit_rows = read_tsv(ref_dir / "unit_reference.tsv")
    manifest_sha = sha256(ref_dir / "manifest.sha256")
    if manifest_sha != args.expected_reference_manifest_sha256:
        raise SystemExit(f"candidate reference manifest identity mismatch: {manifest_sha}")
    if len(gse_rows) != 1000 or len({r["gse_accession"] for r in gse_rows}) != 1000:
        raise SystemExit("sampling frame is not exactly 1,000 distinct GSE rows")

    unresolved_gsms: dict[str, set[str]] = defaultdict(set)
    gsm_only_unresolved: dict[str, int] = defaultdict(int)
    multisrx_unresolved: dict[str, set[str]] = defaultdict(set)
    for row in gsm_rows:
        if row["gsm_state"] == "UNRESOLVED":
            unresolved_gsms[row["gse_accession"]].add(row["gsm_accession"])
        if row["gsm_state"] == "UNRESOLVED" and row["distinct_srx_count"] == "0":
            gsm_only_unresolved[row["gse_accession"]] += 1
        if row["gsm_state"] == "UNRESOLVED" and int(row["distinct_srx_count"]) > 1:
            multisrx_unresolved[row["gse_accession"]].add(row["gsm_accession"])

    axes_by_gse: dict[str, set[str]] = defaultdict(set)
    ncbi_absent: dict[str, int] = defaultdict(int)
    ena_no_run: dict[str, int] = defaultdict(int)
    for row in unit_rows:
        if row["unit_state"] != "UNRESOLVED":
            continue
        for field, code in UNRESOLVED_AXIS_ORDER:
            if row[field] == "UNRESOLVED":
                axes_by_gse[row["gse_accession"]].add(code)
        if row["ncbi_accession_state"] == "QUERY_OK_EXACT_ACCESSION_ABSENT":
            ncbi_absent[row["gse_accession"]] += 1
        if row["ena_run_state"] == "QUERY_OK_NO_EXACT_RUN_ROWS":
            ena_no_run[row["gse_accession"]] += 1

    # Build only field-presence indicators. The source values are deliberately
    # neither evaluated nor emitted during this pre-review sampling step.
    series_text_present: set[str] = set()
    method_fields_by_member: dict[tuple[str, str], set[str]] = defaultdict(set)
    with gzip.open(args.geo_fields, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("snapshot_id") != CURRENT_GEO_SNAPSHOT:
                continue
            field = row.get("field", "")
            if field in SERIES_TEXT_FIELDS and row.get("value", "").strip():
                series_text_present.add(row["gse_accession"])
            if row.get("entity_type") == "SAMPLE" and field in METHOD_FIELDS and row.get("value", "").strip():
                method_fields_by_member[(row["gse_accession"], row["entity_accession"])].add(field)

    gse_by_id = {row["gse_accession"]: row for row in gse_rows}
    candidates: dict[str, dict] = {}
    for row in gse_rows:
        gse = row["gse_accession"]
        label = row["selection_label"]
        state = row["gse_state"]
        ucount = int(row["unresolved_gsm_count"])
        members = unresolved_gsms[gse]
        method_member_count = sum(bool(method_fields_by_member.get((gse, gsm))) for gsm in members)
        candidates[gse] = {
            "gse_accession": gse,
            "selection_label": label,
            "gse_state": state,
            "unresolved_gsm_count": ucount,
            "unresolved_gsm_bin": count_bin(ucount),
            "unresolved_axis_signature": "+".join(c for _, c in UNRESOLVED_AXIS_ORDER if c in axes_by_gse[gse]) or "NONE",
            "gsm_only_unresolved_count": gsm_only_unresolved[gse],
            "multi_srx_unresolved_gsm_count": len(multisrx_unresolved[gse]),
            "ncbi_absent_unresolved_unit_count": ncbi_absent[gse],
            "ena_no_exact_run_unresolved_unit_count": ena_no_run[gse],
            "series_summary_or_design_present": str(gse in series_text_present).lower(),
            "unresolved_gsm_with_method_field_count": method_member_count,
            "pre_freeze_schema_probe_exposed": str(gse == SCHEMA_PROBE_GSE).lower(),
        }

    selections: dict[str, dict[str, str]] = defaultdict(dict)

    def select(category: str, members: list[str], limit: int) -> None:
        ranked = sorted(members, key=lambda g: (digest_rank(category, g), g))
        for gse in ranked[:limit]:
            selections[gse][category] = digest_rank(category, gse)

    # Core risk frame: A/B × GSE state × unresolved-member-count bin ×
    # unresolved-axis bottleneck. Select the first two accession hashes per cell.
    core_cells: dict[tuple[str, str, str, str], list[str]] = defaultdict(list)
    for gse, row in candidates.items():
        if row["gse_state"] == "UNRESOLVED":
            key = (row["selection_label"], row["gse_state"], row["unresolved_gsm_bin"],
                   row["unresolved_axis_signature"])
            core_cells[key].append(gse)
    for key, members in sorted(core_cells.items()):
        category = "CORE_" + "_".join(key)
        select(category, members, 2)

    # Matched status controls from both frozen selection strata.
    for label in ("A", "B"):
        for state in ("TARGET", "NON_TARGET"):
            category = f"CONTROL_{label}_{state}"
            select(category, [g for g, r in candidates.items()
                              if r["selection_label"] == label and r["gse_state"] == state], 5)
        # Confirmed target GSEs can contain unresolved siblings; sample these
        # separately so they are not hidden by their positive GSE projection.
        select(f"TARGET_WITH_UNRESOLVED_SIBLING_{label}",
               [g for g, r in candidates.items() if r["selection_label"] == label
                and r["gse_state"] == "TARGET" and r["unresolved_gsm_count"] > 0], 8)

    # Predeclared root-cause proxies. These are source-presence/status indicators,
    # not findings about what the source text says.
    risk_categories = {
        "GSM_ONLY_UNRESOLVED": lambda g, r: r["gsm_only_unresolved_count"] > 0,
        "MULTI_SRX_UNRESOLVED": lambda g, r: r["multi_srx_unresolved_gsm_count"] > 0,
        "NCBI_ABSENT_UNRESOLVED": lambda g, r: r["ncbi_absent_unresolved_unit_count"] > 0,
        "ENA_NO_RUN_UNRESOLVED": lambda g, r: r["ena_no_exact_run_unresolved_unit_count"] > 0,
        "SERIES_PROSE_ATTRIBUTION_PROXY": lambda g, r: r["gse_state"] == "UNRESOLVED"
            and r["unresolved_gsm_count"] > 0 and r["series_summary_or_design_present"] == "true",
        "GSM_METHOD_FIELD_PROXY": lambda g, r: r["gse_state"] == "UNRESOLVED"
            and r["unresolved_gsm_with_method_field_count"] > 0,
    }
    for label in ("A", "B"):
        for root_cause, predicate in risk_categories.items():
            category = f"RISK_{label}_{root_cause}"
            members = [g for g, r in candidates.items() if r["selection_label"] == label and predicate(g, r)]
            select(category, members, 8)

    if SCHEMA_PROBE_GSE in candidates:
        selections[SCHEMA_PROBE_GSE]["PRE_FREEZE_SCHEMA_PROBE_EXPOSED_CASE"] = digest_rank(
            "PRE_FREEZE_SCHEMA_PROBE_EXPOSED_CASE", SCHEMA_PROBE_GSE)

    out_rows = []
    for gse in sorted(candidates):
        row = dict(candidates[gse])
        picked = selections.get(gse, {})
        row["selected"] = str(bool(picked)).lower()
        row["selected_categories"] = ";".join(sorted(picked))
        row["category_rank_sha256"] = ";".join(f"{k}:{picked[k]}" for k in sorted(picked))
        out_rows.append(row)

    fields = list(out_rows[0])
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_tsv(args.output_dir / "diagnostic_sample_frame.tsv", out_rows, fields)
    selected = [r for r in out_rows if r["selected"] == "true"]
    write_tsv(args.output_dir / "selected_cases.tsv", selected, fields)
    identity = {
        "selection_seed": SEED,
        "schema_probe_exposure": SCHEMA_PROBE_GSE,
        "schema_probe_handling": "include as separately marked mandatory case if present in the frozen 1,000-GSE cohort",
        "reference_manifest_sha256": manifest_sha,
        "input_sha256": {
            "gse_reference.tsv": sha256(ref_dir / "gse_reference.tsv"),
            "gsm_reference.tsv": sha256(ref_dir / "gsm_reference.tsv"),
            "unit_reference.tsv": sha256(ref_dir / "unit_reference.tsv"),
            "geo_fields.jsonl.gz": sha256(args.geo_fields),
        },
        "cohort_count": len(gse_rows),
        "selected_gse_count": len(selected),
        "selected_by_category": {k: sum(k in selections[g] for g in selections)
                                  for k in sorted({k for value in selections.values() for k in value})},
        "selection_frame_sha256": sha256(args.output_dir / "diagnostic_sample_frame.tsv"),
        "selected_cases_sha256": sha256(args.output_dir / "selected_cases.tsv"),
    }
    (args.output_dir / "diagnostic_sample_identity.json").write_text(
        json.dumps(identity, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"selected_gse_count": len(selected), "selected_by_category": identity["selected_by_category"],
                      "selection_frame_sha256": identity["selection_frame_sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
