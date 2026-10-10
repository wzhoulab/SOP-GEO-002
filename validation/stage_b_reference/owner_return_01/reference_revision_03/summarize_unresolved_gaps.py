#!/usr/bin/env python3
"""Summarize unresolved Stage B GSEs without changing scientific states."""

from __future__ import annotations

import argparse
import collections
import csv
import json
import pathlib


def read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def write_tsv(path: pathlib.Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError("refusing to write an empty gap table")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"output directory must be new: {args.output}")
    gses = read_tsv(args.reference / "gse_reference.tsv")
    units = read_tsv(args.reference / "unit_reference.tsv")
    gsms = read_tsv(args.reference / "gsm_reference.tsv")
    srxs = read_tsv(args.reference / "srx_reference.tsv")
    relationship_rows = read_tsv(args.reference / "relationship_evidence.tsv")
    summary_path = args.reference / "build_summary.json"
    build_summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if len(gses) != 1000 or len({row["gse_accession"] for row in gses}) != 1000:
        raise ValueError("GSE projection does not contain exactly 1,000 unique frozen identities")

    units_by_gse: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    gsms_by_gse: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    for row in units:
        units_by_gse[row["gse_accession"]].append(row)
    for row in gsms:
        gsms_by_gse[row["gse_accession"]].append(row)
    gaps: list[dict[str, object]] = []
    axis_incidence = collections.Counter()
    source_incidence = collections.Counter()
    reason_units = collections.Counter()
    for gse in gses:
        if gse["gse_state"] != "UNRESOLVED":
            continue
        accession = gse["gse_accession"]
        member_units = units_by_gse.get(accession, [])
        member_gsms = gsms_by_gse.get(accession, [])
        member_srxs = {row["srx_accession"]: row for row in member_units if row["srx_accession"]}
        axes = {
            "observation": sum(row["observation_state"] == "UNRESOLVED" for row in member_units),
            "transcriptome": sum(row["transcriptome_state"] == "UNRESOLVED" for row in member_units),
            "technology": sum(row["technology_state"] == "UNRESOLVED" for row in member_units),
        }
        for axis, count in axes.items():
            if count:
                axis_incidence[axis] += 1
        reasons = collections.Counter()
        for unit in member_units:
            for reason in filter(None, unit["reason_codes"].split(";")):
                reasons[reason] += 1
                reason_units[reason] += 1
        missing_source = {
            "gsm_only_memberships": sum(row["unit_kind"] == "GSM_ONLY" for row in member_units),
            "sra_xml_not_public_or_not_found": sum(
                row["sra_experiment_xml_state"] in {"EXACT_EXPERIMENT_NOT_PUBLIC", "EXACT_ACCESSION_NOT_FOUND"}
                for row in member_units
            ),
            "ena_exact_query_no_run": sum(row["ena_run_state"] == "QUERY_OK_NO_EXACT_RUN_ROWS" for row in member_units),
            "ncbi_exact_accession_absent": sum(row["ncbi_accession_state"] == "QUERY_OK_EXACT_ACCESSION_ABSENT" for row in member_units),
        }
        for source, count in missing_source.items():
            if count:
                source_incidence[source] += 1
        gaps.append({
            "gse_accession": accession,
            "selection_label": gse["selection_label"],
            "gse_state": gse["gse_state"],
            "roster_state": gse["roster_state"],
            "gsm_memberships": int(gse["membership_count"]),
            "target_gsms": int(gse["target_gsm_count"]),
            "non_target_gsms": int(gse["non_target_gsm_count"]),
            "unresolved_gsms": int(gse["unresolved_gsm_count"]),
            "units": len(member_units),
            "target_units": int(gse["target_unit_count"]),
            "non_target_units": int(gse["non_target_unit_count"]),
            "unresolved_units": int(gse["unresolved_unit_count"]),
            "observation_unresolved_units": axes["observation"],
            "transcriptome_unresolved_units": axes["transcriptome"],
            "technology_unresolved_units": axes["technology"],
            "observation_unresolved_any": axes["observation"] > 0,
            "transcriptome_unresolved_any": axes["transcriptome"] > 0,
            "technology_unresolved_any": axes["technology"] > 0,
            "gsm_only_memberships": missing_source["gsm_only_memberships"],
            "sra_xml_not_public_or_not_found_units": missing_source["sra_xml_not_public_or_not_found"],
            "ena_exact_query_no_run_units": missing_source["ena_exact_query_no_run"],
            "ncbi_exact_accession_absent_units": missing_source["ncbi_exact_accession_absent"],
            "sra_xml_available_srx": sum(row["sra_experiment_xml_state"] == "EXACT_EXPERIMENT_XML_PRESENT" for row in member_srxs.values()),
            "ena_run_rows_srx": sum(row["ena_run_state"] == "EXACT_EXPERIMENT_RUN_ROWS_PRESENT" for row in member_srxs.values()),
            "axis_and_source_reason_units": ";".join(f"{key}={reasons[key]}" for key in sorted(reasons)),
        })

    strata = {}
    for label in ("A", "B"):
        selected = [row for row in gses if row["selection_label"] == label]
        strata[label] = {
            "gse_denominator": len(selected),
            "TARGET": sum(row["gse_state"] == "TARGET" for row in selected),
            "NON_TARGET": sum(row["gse_state"] == "NON_TARGET" for row in selected),
            "UNRESOLVED": sum(row["gse_state"] == "UNRESOLVED" for row in selected),
            "definitive": sum(row["gse_state"] in {"TARGET", "NON_TARGET"} for row in selected),
        }
    summary = {
        "result": "PASS_SUMMARY_ONLY_NO_LABEL_CHANGES",
        "gse_denominator": len(gses),
        "gsm_membership_denominator": len(gsms),
        "distinct_gsm_denominator": len({row["gsm_accession"] for row in gsms}),
        "geo_relation_observation_rows": len(relationship_rows),
        "unit_denominator": len(units),
        "srx_denominator": len(srxs),
        "srr_edge_denominator_from_build_summary": build_summary["source_denominators"]["qualified_ena_run_edges"],
        "gse_states": dict(collections.Counter(row["gse_state"] for row in gses)),
        "gsm_states": dict(collections.Counter(row["gsm_state"] for row in gsms)),
        "unit_states": dict(collections.Counter(row["unit_state"] for row in units)),
        "srx_technical_scope_states": dict(collections.Counter(row["technical_scope"] for row in srxs)),
        "selection_strata": strata,
        "unresolved_gse_count": len(gaps),
        "unresolved_gse_axis_incidence": dict(axis_incidence),
        "unresolved_gse_source_limitation_incidence": dict(source_incidence),
        "reason_code_occurrences_among_unresolved_gse_member_units": dict(reason_units),
        "scope_note": "Axis and source incidences overlap. Source availability states describe evidence gaps and are not scientific exclusions or stand-alone causes of a state.",
    }
    args.output.mkdir(parents=True)
    write_tsv(args.output / "unresolved_gse_gap_ledger.tsv", gaps)
    (args.output / "unresolved_gse_gap_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
