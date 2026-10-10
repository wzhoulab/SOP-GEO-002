#!/usr/bin/env python3
"""Create a source-linked scientific diff from the returned to revised reference."""

from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
import json
import pathlib


PRIOR_REFERENCE_SHA256 = "82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158"
COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
UNIT_KEY = ("gse_accession", "gsm_accession", "unit_kind")
AXES = ("observation", "transcriptome", "technology")


def sha(path: pathlib.Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def rows(path: pathlib.Path) -> list[dict[str, str]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def write(path: pathlib.Path, values: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(values)


def count_by(data: list[dict[str, str]], field: str, group: str | None = None) -> dict:
    if group is None:
        return dict(sorted(collections.Counter(r[field] for r in data).items()))
    output = {}
    for value in sorted({r[group] for r in data}):
        output[value] = dict(sorted(collections.Counter(r[field] for r in data if r[group] == value).items()))
    return output


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--prior", type=pathlib.Path, required=True)
    ap.add_argument("--revised", type=pathlib.Path, required=True)
    ap.add_argument("--output", type=pathlib.Path, required=True)
    args = ap.parse_args()
    prior_manifest = args.prior / "manifest.sha256"
    if sha(prior_manifest) != PRIOR_REFERENCE_SHA256:
        raise SystemExit("returned baseline manifest SHA-256 differs from the immutable Issue #29 identity")
    if args.output.exists() and any(args.output.iterdir()):
        raise SystemExit(f"output directory must be new or empty: {args.output}")
    args.output.mkdir(parents=True, exist_ok=True)

    old_units, new_units = rows(args.prior / "unit_reference.tsv"), rows(args.revised / "unit_reference.tsv")
    key = lambda row: tuple(row[name] for name in UNIT_KEY)
    old_by_key, new_by_key = {key(r): r for r in old_units}, {key(r): r for r in new_units}
    if len(old_by_key) != len(old_units) or len(new_by_key) != len(new_units) or set(old_by_key) != set(new_by_key):
        raise SystemExit("prior and revised reference unit identities or denominators differ")
    old_evidence, new_evidence = rows(args.prior / "evidence_clauses.tsv.gz"), rows(args.revised / "evidence_clauses.tsv.gz")
    def evidence_index(evidence: list[dict[str, str]]) -> dict[tuple[str, str], list[dict[str, str]]]:
        out: dict[tuple[str, str], list[dict[str, str]]] = collections.defaultdict(list)
        for row in evidence:
            out[(row["unit_id"], row["axis"])].append(row)
        return out
    old_ev, new_ev = evidence_index(old_evidence), evidence_index(new_evidence)
    unit_changes = []
    changed_axis_counts = collections.Counter()
    changed_unit_ids = set()
    for unit_key in sorted(old_by_key):
        before, after = old_by_key[unit_key], new_by_key[unit_key]
        for axis in AXES:
            before_state, after_state = before[f"{axis}_state"], after[f"{axis}_state"]
            if before_state == after_state:
                continue
            changed_axis_counts[f"{axis}:{before_state}->{after_state}"] += 1
            changed_unit_ids.add(before["unit_id"])
            old_rows = old_ev.get((before["unit_id"], axis), [])
            new_rows = new_ev.get((after["unit_id"], axis), [])
            unit_changes.append({
                **{name: after[name] for name in ("unit_id", "gse_accession", "selection_label", "gsm_accession", "srx_accession", "unit_kind")},
                "change_level": axis, "prior_state": before_state, "revised_state": after_state,
                "prior_unit_state": before["unit_state"], "revised_unit_state": after["unit_state"],
                "prior_reason_codes": before["reason_codes"], "revised_reason_codes": after["reason_codes"],
                "prior_evidence_clause_ids": ";".join(r["evidence_clause_id"] for r in old_rows),
                "revised_evidence_clause_ids": ";".join(r["evidence_clause_id"] for r in new_rows),
                "prior_source_sha256s": ";".join(sorted({r["source_sha256"] for r in old_rows if r["source_sha256"]})),
                "revised_source_sha256s": ";".join(sorted({r["source_sha256"] for r in new_rows if r["source_sha256"]})),
            })
        if before["unit_state"] != after["unit_state"]:
            changed_unit_ids.add(before["unit_id"])
            unit_changes.append({
                **{name: after[name] for name in ("unit_id", "gse_accession", "selection_label", "gsm_accession", "srx_accession", "unit_kind")},
                "change_level": "unit_state", "prior_state": before["unit_state"], "revised_state": after["unit_state"],
                "prior_unit_state": before["unit_state"], "revised_unit_state": after["unit_state"],
                "prior_reason_codes": before["reason_codes"], "revised_reason_codes": after["reason_codes"],
                "prior_evidence_clause_ids": "", "revised_evidence_clause_ids": "",
                "prior_source_sha256s": "", "revised_source_sha256s": "",
            })
    unit_fields = ["unit_id", "gse_accession", "selection_label", "gsm_accession", "srx_accession", "unit_kind",
                   "change_level", "prior_state", "revised_state", "prior_unit_state", "revised_unit_state",
                   "prior_reason_codes", "revised_reason_codes", "prior_evidence_clause_ids", "revised_evidence_clause_ids",
                   "prior_source_sha256s", "revised_source_sha256s"]
    write(args.output / "unit_decision_changes.tsv", unit_changes, unit_fields)

    projection_changes = {}
    for level, filename, fields in (
        ("gse", "gse_reference.tsv", ("gse_state", "target_gsm_count", "non_target_gsm_count", "unresolved_gsm_count",
                                         "target_unit_count", "non_target_unit_count", "unresolved_unit_count", "membership_count")),
        ("gsm", "gsm_reference.tsv", ("gsm_state", "target_unit_count", "non_target_unit_count", "unresolved_unit_count", "gsm_completeness")),
    ):
        before_rows, after_rows = rows(args.prior / filename), rows(args.revised / filename)
        make_key = (lambda r: r["gse_accession"]) if level == "gse" else (lambda r: (r["gse_accession"], r["gsm_accession"]))
        before_map, after_map = {make_key(r): r for r in before_rows}, {make_key(r): r for r in after_rows}
        if set(before_map) != set(after_map):
            raise SystemExit(f"{level.upper()} projection identity denominator changed")
        diffs = []
        for identity in sorted(before_map):
            before, after = before_map[identity], after_map[identity]
            changed = [field for field in fields if before.get(field, "") != after.get(field, "")]
            if changed:
                diffs.append({"gse_accession": after["gse_accession"],
                              "gsm_accession": after.get("gsm_accession", ""),
                              "changed_fields": ";".join(changed),
                              **{f"prior_{field}": before.get(field, "") for field in fields},
                              **{f"revised_{field}": after.get(field, "") for field in fields}})
        diff_fields = ["gse_accession", "gsm_accession", "changed_fields"] + [f"prior_{f}" for f in fields] + [f"revised_{f}" for f in fields]
        write(args.output / f"{level}_projection_changes.tsv", diffs, diff_fields)
        projection_changes[level] = len(diffs)

    old_gse, new_gse = rows(args.prior / "gse_reference.tsv"), rows(args.revised / "gse_reference.tsv")
    if len(old_gse) != 1000 or len(new_gse) != 1000 or {r["gse_accession"] for r in old_gse} != {r["gse_accession"] for r in new_gse}:
        raise SystemExit("GSE projection is not the same exact 1,000-member population")
    summary = {
        "prior_reference_manifest_sha256": PRIOR_REFERENCE_SHA256,
        "revised_reference_manifest_sha256": sha(args.revised / "manifest.sha256"),
        "cohort_sha256": COHORT_SHA256,
        "prior_and_revised_unit_count": len(old_units),
        "prior_and_revised_gse_count": len(old_gse),
        "changed_unit_count": len(changed_unit_ids),
        "unit_axis_changes": dict(sorted(changed_axis_counts.items())),
        "unit_or_axis_change_rows": len(unit_changes),
        "gse_projection_changed_rows": projection_changes["gse"],
        "gsm_projection_changed_rows": projection_changes["gsm"],
        "prior_gse_states": count_by(old_gse, "gse_state"),
        "revised_gse_states": count_by(new_gse, "gse_state"),
        "revised_gse_states_by_selection": count_by(new_gse, "gse_state", "selection_label"),
        "revised_sra_source_states": count_by(rows(args.revised / "sra_experiment_source_evidence.tsv"), "experiment_xml_state"),
        "all_unit_and_projection_identities_preserved": True,
    }
    (args.output / "revision_diff_summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
