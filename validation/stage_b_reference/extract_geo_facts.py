#!/usr/bin/env python3
"""Reparse official GEO Family SOFT bytes into source-scoped Stage B facts."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import re
from collections import Counter, defaultdict


EXPECTED_COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
GSE_RE = re.compile(r"^GSE\d+$")
GSM_RE = re.compile(r"^GSM\d+$")
ARCHIVE_RE = re.compile(r"\b(SRX|ERX|DRX|SRR|ERR|DRR)\d+\b", re.I)
SERIES_FIELDS = {"Series_geo_accession", "Series_title", "Series_summary", "Series_overall_design",
                 "Series_type", "Series_relation", "Series_sample_id"}
SAMPLE_FIELDS = {"Sample_geo_accession", "Sample_title", "Sample_source_name_ch1",
                 "Sample_characteristics_ch1", "Sample_description", "Sample_molecule_ch1",
                 "Sample_extract_protocol_ch1", "Sample_growth_protocol_ch1",
                 "Sample_treatment_protocol_ch1", "Sample_library_strategy",
                 "Sample_library_source", "Sample_library_selection", "Sample_instrument_model",
                 "Sample_organism_ch1", "Sample_relation"}
MEMBER_FIELDS = ["gse_accession", "gsm_accession", "snapshot_id", "membership_state",
                 "declared_occurrence_count", "parsed_sample_entity_count", "source_sha256",
                 "source_retrieved_utc", "source_path"]
SOURCE_FIELDS = ["gse_accession", "selection_label", "stage_a_status", "stage_a_source_sha256",
                 "stage_a_retrieved_utc", "stage_a_declared_gsm_count", "stage_a_parsed_gsm_count",
                 "stage_a_declared_parse_state", "stage_a_raw_sha256_verified", "current_status",
                 "current_source_sha256", "current_retrieved_utc", "current_declared_gsm_count",
                 "current_parsed_gsm_count", "current_declared_parse_state", "current_gse_identity_state",
                 "declared_gsm_sets_equal", "parsed_gsm_sets_equal", "declared_added_since_stage_a",
                 "declared_removed_since_stage_a", "parsed_added_since_stage_a",
                 "parsed_removed_since_stage_a", "current_limitation"]


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_tsv(path: pathlib.Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_soft(path: pathlib.Path, snapshot_id: str, gse: str, source_sha: str, retrieved_utc: str) -> dict:
    series_fields: list[dict] = []
    sample_entities: list[dict] = []
    entity_type = None
    entity = None
    parse_flags = []
    sample_order = 0

    def finish_entity() -> None:
        nonlocal entity
        if entity_type == "SAMPLE" and entity is not None:
            sample_entities.append(entity)
        entity = None

    with gzip.open(path, "rt", encoding="utf-8", errors="replace", newline="") as handle:
        for line_number, raw_line in enumerate(handle, 1):
            line = raw_line.rstrip("\r\n")
            if line.startswith("!Sample_table_begin") or line.startswith("!Platform_table_begin"):
                break
            if line.startswith("^SERIES = "):
                finish_entity()
                entity_type = "SERIES"
                entity = {"entity_accession": line.split("=", 1)[1].strip(), "entity_order": 1}
                if entity["entity_accession"] != gse:
                    parse_flags.append("SERIES_ENTITY_ACCESSION_MISMATCH")
                continue
            if line.startswith("^SAMPLE = "):
                finish_entity()
                entity_type = "SAMPLE"
                sample_order += 1
                entity = {"entity_accession": line.split("=", 1)[1].strip(), "entity_order": sample_order, "fields": []}
                continue
            if line.startswith("^PLATFORM = "):
                finish_entity()
                entity_type = "PLATFORM"
                entity = None
                continue
            if not line.startswith("!") or " = " not in line:
                continue
            label, value = line[1:].split(" = ", 1)
            if entity_type == "SERIES" and label in SERIES_FIELDS:
                row = {"entity_type": "SERIES", "entity_accession": gse, "entity_order": 1,
                       "field": label, "field_occurrence": 1 + sum(r["field"] == label for r in series_fields),
                       "line_number": line_number, "value": value}
                series_fields.append(row)
            elif entity_type == "SAMPLE" and entity is not None and label in SAMPLE_FIELDS:
                entity["fields"].append({"entity_type": "SAMPLE", "entity_accession": entity["entity_accession"],
                                         "entity_order": entity["entity_order"], "field": label,
                                         "field_occurrence": 1 + sum(r["field"] == label for r in entity["fields"]),
                                         "line_number": line_number, "value": value})
    finish_entity()

    def values(rows: list[dict], field: str) -> list[str]:
        return [r["value"] for r in rows if r["field"] == field]

    declared_values = values(series_fields, "Series_sample_id")
    declared_tokens = []
    for value in declared_values:
        declared_tokens.extend(re.findall(r"\bGSM\d+\b", value, re.I))
        if not re.fullmatch(r"\s*GSM\d+\s*", value, re.I) and not re.search(r"\bGSM\d+\b", value, re.I):
            parse_flags.append("NON_ACCESSION_SERIES_SAMPLE_ID")
    declared = [x.upper() for x in declared_tokens]
    parsed = [x["entity_accession"].upper() for x in sample_entities if GSM_RE.fullmatch(x["entity_accession"].upper())]
    invalid_entities = [x["entity_accession"] for x in sample_entities if not GSM_RE.fullmatch(x["entity_accession"].upper())]
    if invalid_entities:
        parse_flags.append("NON_GSM_SAMPLE_ENTITY")
    gse_ids = values(series_fields, "Series_geo_accession")
    if gse_ids and any(x != gse for x in gse_ids):
        parse_flags.append("SERIES_GEO_ACCESSION_MISMATCH")
    if not any(GSE_RE.fullmatch(x) for x in gse_ids):
        parse_flags.append("SERIES_GEO_ACCESSION_MISSING")
    parsed_unique = set(parsed)
    declared_unique = set(declared)
    if declared_unique == parsed_unique and not parse_flags:
        membership_status = "EXACT"
    elif not declared and not parsed and not parse_flags:
        membership_status = "EXPLICIT_EMPTY"
    else:
        membership_status = "MISMATCH_OR_PARSE_LIMITATION"

    rel_rows = []
    for field_row in series_fields:
        if field_row["field"] == "Series_relation":
            for match in ARCHIVE_RE.finditer(field_row["value"]):
                relation = {**field_row, "snapshot_id": snapshot_id, "gse_accession": gse,
                                 "gsm_accession": "", "archive_accession": match.group(0).upper(),
                                 "relationship_scope": "SERIES_LEVEL_NOT_A_GSM_EDGE",
                                 "source_sha256": source_sha, "source_retrieved_utc": retrieved_utc,
                                 "source_path": str(path)}
                key = "\0".join((source_sha, relation["entity_type"], relation["entity_accession"],
                                  relation["field"], str(relation["field_occurrence"]), str(relation["line_number"])))
                relation["evidence_id"] = hashlib.sha256(key.encode("utf-8")).hexdigest()
                rel_rows.append(relation)
    for sample in sample_entities:
        gsm = sample["entity_accession"].upper()
        for field_row in sample["fields"]:
            if field_row["field"] == "Sample_relation":
                for match in ARCHIVE_RE.finditer(field_row["value"]):
                    relation = {**field_row, "snapshot_id": snapshot_id, "gse_accession": gse,
                                     "gsm_accession": gsm, "archive_accession": match.group(0).upper(),
                                     "relationship_scope": "SAMPLE_RELATION_CANDIDATE",
                                     "source_sha256": source_sha, "source_retrieved_utc": retrieved_utc,
                                     "source_path": str(path)}
                    key = "\0".join((source_sha, relation["entity_type"], relation["entity_accession"],
                                      relation["field"], str(relation["field_occurrence"]), str(relation["line_number"])))
                    relation["evidence_id"] = hashlib.sha256(key.encode("utf-8")).hexdigest()
                    rel_rows.append(relation)
    all_field_rows = [{**r, "snapshot_id": snapshot_id, "gse_accession": gse,
                       "source_sha256": source_sha, "source_retrieved_utc": retrieved_utc,
                       "source_path": str(path)} for r in series_fields]
    for sample in sample_entities:
        for row in sample["fields"]:
            all_field_rows.append({**row, "snapshot_id": snapshot_id, "gse_accession": gse,
                                   "gsm_accession": sample["entity_accession"].upper(),
                                   "source_sha256": source_sha, "source_retrieved_utc": retrieved_utc,
                                   "source_path": str(path)})
    for row in all_field_rows:
        key = "\0".join((row["source_sha256"], row["entity_type"], row["entity_accession"],
                          row["field"], str(row["field_occurrence"]), str(row["line_number"])))
        row["evidence_id"] = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return {"gse_accession": gse, "snapshot_id": snapshot_id, "declared": declared,
            "parsed": parsed, "declared_unique": declared_unique, "parsed_unique": parsed_unique,
            "sample_entities": sample_entities, "field_rows": all_field_rows,
            "relation_rows": rel_rows, "membership_status": membership_status,
            "parse_flags": sorted(set(parse_flags)), "invalid_sample_entities": invalid_entities,
            "gse_ids": gse_ids}


def members_for(source: dict, snapshot_id: str, source_sha: str, retrieved_utc: str, source_path: str) -> dict[str, int]:
    declared_counts = Counter(source["declared"])
    parsed_counts = Counter(source["parsed"])
    all_gsms = sorted(set(declared_counts) | set(parsed_counts))
    rows = []
    for gsm in all_gsms:
        if declared_counts[gsm] and parsed_counts[gsm]:
            state = "DECLARED_AND_PARSED"
        elif declared_counts[gsm]:
            state = "DECLARED_NO_SAMPLE_ENTITY"
        else:
            state = "SAMPLE_ENTITY_NOT_DECLARED"
        rows.append({"gse_accession": source["gse_accession"], "gsm_accession": gsm,
                     "snapshot_id": snapshot_id, "membership_state": state,
                     "declared_occurrence_count": declared_counts[gsm],
                     "parsed_sample_entity_count": parsed_counts[gsm], "source_sha256": source_sha,
                     "source_retrieved_utc": retrieved_utc, "source_path": source_path})
    return {"rows": rows, "declared_unique": set(declared_counts), "parsed_unique": set(parsed_counts),
            "declared_count": len(declared_counts), "parsed_count": len(parsed_counts)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cohort", type=pathlib.Path, required=True)
    parser.add_argument("--stage-a-root", type=pathlib.Path, required=True)
    parser.add_argument("--current-geo-root", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    if digest_file(args.cohort) != EXPECTED_COHORT_SHA256:
        raise ValueError("Frozen Stage A cohort SHA-256 mismatch")
    args.output.mkdir(parents=True, exist_ok=True)
    cohort = read_tsv(args.cohort)
    stage_a_rows = {r["gse_accession"]: r for r in read_tsv(args.stage_a_root / "family_soft_source_manifest.tsv")}
    current_rows = {r["gse_accession"]: r for r in read_tsv(args.current_geo_root / "source_manifest.tsv")}
    field_path = args.output / "geo_fields.jsonl.gz"
    relation_rows = []
    member_rows = []
    gse_rows = []
    current_parse_failures = []
    stage_a_parse_failures = []
    temp_field = args.output / "geo_fields.jsonl.gz.part"
    with temp_field.open("wb") as out:
        with gzip.GzipFile(fileobj=out, mode="wb", mtime=0) as gz:
            for cohort_row in cohort:
                gse = cohort_row["gse_accession"]
                old_manifest = stage_a_rows.get(gse)
                new_manifest = current_rows.get(gse)
                old_parsed = None
                new_parsed = None
                if old_manifest and old_manifest.get("status") == "OK":
                    old_path = args.stage_a_root / old_manifest["raw_path"]
                    if old_path.is_file() and digest_file(old_path) == cohort_row["source_sha256"]:
                        old_parsed = parse_soft(old_path, "STAGE_A_20261009", gse,
                                                cohort_row["source_sha256"], old_manifest.get("retrieved_utc", ""))
                        if old_parsed["membership_status"] not in ("EXACT", "EXPLICIT_EMPTY"):
                            stage_a_parse_failures.append(gse)
                if new_manifest and new_manifest.get("status") == "OK":
                    new_path = args.current_geo_root / new_manifest["raw_path"]
                    if new_path.is_file() and digest_file(new_path) == new_manifest.get("source_sha256"):
                        new_parsed = parse_soft(new_path, "STAGE_B_CURRENT", gse,
                                                new_manifest["source_sha256"], new_manifest.get("retrieved_utc", ""))
                        if new_parsed["membership_status"] not in ("EXACT", "EXPLICIT_EMPTY"):
                            current_parse_failures.append(gse)
                for parsed, source_info in ((old_parsed, old_manifest), (new_parsed, new_manifest)):
                    if parsed is None:
                        continue
                    for field_row in parsed["field_rows"]:
                        gz.write((json.dumps(field_row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8"))
                    relation_rows.extend(parsed["relation_rows"])
                    source_sha = source_info.get("source_sha256", "")
                    retrieved = source_info.get("retrieved_utc", "")
                    src_path = source_info.get("raw_path", "")
                    member_rows.extend(members_for(parsed, parsed["snapshot_id"], source_sha, retrieved, src_path)["rows"])
                old_m = members_for(old_parsed, "STAGE_A_20261009", old_manifest.get("source_sha256", ""),
                                    old_manifest.get("retrieved_utc", ""), old_manifest.get("raw_path", "")) if old_parsed else None
                new_m = members_for(new_parsed, "STAGE_B_CURRENT", new_manifest.get("source_sha256", ""),
                                    new_manifest.get("retrieved_utc", ""), new_manifest.get("raw_path", "")) if new_parsed else None
                old_decl = old_m["declared_unique"] if old_m else set()
                old_parsed_set = old_m["parsed_unique"] if old_m else set()
                new_decl = new_m["declared_unique"] if new_m else set()
                new_parsed_set = new_m["parsed_unique"] if new_m else set()
                if not new_parsed:
                    current_identity = "CURRENT_SOURCE_UNAVAILABLE_OR_UNPARSEABLE"
                    limitation = (new_manifest or {}).get("error", "current source row missing")
                elif new_parsed["membership_status"] == "EXPLICIT_EMPTY":
                    current_identity = "CURRENT_SOURCE_EXPLICIT_EMPTY"
                    limitation = "Current official Series source declares and parses zero GSM members"
                elif new_parsed["membership_status"] == "EXACT":
                    current_identity = "CURRENT_ROSTER_EXACT"
                    limitation = ""
                else:
                    current_identity = "CURRENT_ROSTER_INCONSISTENT"
                    limitation = ";".join(new_parsed["parse_flags"] or [new_parsed["membership_status"]])
                if old_parsed and new_parsed and (old_decl != new_decl or old_parsed_set != new_parsed_set):
                    current_identity = "CURRENT_ROSTER_CHANGED_SINCE_STAGE_A" if new_parsed["membership_status"] == "EXACT" else current_identity
                gse_rows.append({
                    "gse_accession": gse, "selection_label": cohort_row["stratum"],
                    "stage_a_status": old_manifest.get("status", "MISSING") if old_manifest else "MISSING",
                    "stage_a_source_sha256": old_manifest.get("source_sha256", "") if old_manifest else "",
                    "stage_a_retrieved_utc": old_manifest.get("retrieved_utc", "") if old_manifest else "",
                    "stage_a_declared_gsm_count": len(old_decl), "stage_a_parsed_gsm_count": len(old_parsed_set),
                    "stage_a_declared_parse_state": old_parsed["membership_status"] if old_parsed else "UNAVAILABLE",
                    "stage_a_raw_sha256_verified": bool(old_parsed),
                    "current_status": new_manifest.get("status", "MISSING") if new_manifest else "MISSING",
                    "current_source_sha256": new_manifest.get("source_sha256", "") if new_manifest else "",
                    "current_retrieved_utc": new_manifest.get("retrieved_utc", "") if new_manifest else "",
                    "current_declared_gsm_count": len(new_decl), "current_parsed_gsm_count": len(new_parsed_set),
                    "current_declared_parse_state": new_parsed["membership_status"] if new_parsed else "UNAVAILABLE",
                    "current_gse_identity_state": current_identity,
                    "declared_gsm_sets_equal": old_decl == new_decl if old_parsed and new_parsed else "",
                    "parsed_gsm_sets_equal": old_parsed_set == new_parsed_set if old_parsed and new_parsed else "",
                    "declared_added_since_stage_a": ";".join(sorted(new_decl - old_decl)),
                    "declared_removed_since_stage_a": ";".join(sorted(old_decl - new_decl)),
                    "parsed_added_since_stage_a": ";".join(sorted(new_parsed_set - old_parsed_set)),
                    "parsed_removed_since_stage_a": ";".join(sorted(old_parsed_set - new_parsed_set)),
                    "current_limitation": limitation,
                })
    temp_field.replace(field_path)
    relation_fields = ["snapshot_id", "gse_accession", "gsm_accession", "entity_type", "entity_accession",
                       "entity_order", "field", "field_occurrence", "line_number", "value",
                       "archive_accession", "relationship_scope", "source_sha256", "source_retrieved_utc",
                       "source_path", "evidence_id"]
    relation_out = args.output / "geo_relation_observations.tsv"
    write_tsv(relation_out, relation_rows, relation_fields)
    member_out = args.output / "gsm_membership_observations.tsv"
    write_tsv(member_out, member_rows, MEMBER_FIELDS)
    gse_out = args.output / "gse_source_reconciliation.tsv"
    write_tsv(gse_out, gse_rows, SOURCE_FIELDS)
    summary = {
        "generated_utc": utc_now(), "cohort_sha256": EXPECTED_COHORT_SHA256,
        "stage_a_gse_expected": 1000, "stage_a_complete_rosters_parsed": 1000 - len(stage_a_parse_failures),
        "current_gse_complete_rosters_parsed": 1000 - len(current_parse_failures),
        "stage_a_parse_failures": stage_a_parse_failures, "current_parse_failures": current_parse_failures,
        "stage_a_membership_row_count": sum(1 for r in member_rows if r["snapshot_id"] == "STAGE_A_20261009"),
        "current_membership_row_count": sum(1 for r in member_rows if r["snapshot_id"] == "STAGE_B_CURRENT"),
        "current_changed_roster_gse_count": sum(r["current_gse_identity_state"] == "CURRENT_ROSTER_CHANGED_SINCE_STAGE_A" for r in gse_rows),
        "current_inconsistent_roster_gse_count": sum(r["current_gse_identity_state"] == "CURRENT_ROSTER_INCONSISTENT" for r in gse_rows),
        "current_unavailable_roster_gse_count": sum(r["current_gse_identity_state"] == "CURRENT_SOURCE_UNAVAILABLE_OR_UNPARSEABLE" for r in gse_rows),
        "geo_fields_sha256": digest_file(field_path), "geo_relation_observations_sha256": digest_file(relation_out),
        "gsm_membership_observations_sha256": digest_file(member_out),
        "gse_source_reconciliation_sha256": digest_file(gse_out),
    }
    (args.output / "extract_summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True, indent=2))
    return 0 if not stage_a_parse_failures and not current_parse_failures and summary["current_unavailable_roster_gse_count"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
