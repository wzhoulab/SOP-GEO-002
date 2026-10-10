#!/usr/bin/env python3
"""Rebuild normalized exact-SRX facts from immutable captured EXPERIMENT XML."""

from __future__ import annotations

import collections
import csv
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import sys
import tempfile

from fetch_sra_experiment_xml import FACT_FIELDS, exact_experiment_facts, experiment_packages, read_tsv, sha256_file


LEGACY_PATHS = {
    "DESIGN_DESCRIPTION": "DESIGN/DESIGN_DESCRIPTION",
    "LIBRARY_NAME": "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_NAME",
    "LIBRARY_STRATEGY": "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_STRATEGY",
    "LIBRARY_SOURCE": "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SOURCE",
    "LIBRARY_SELECTION": "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SELECTION",
    "LIBRARY_CONSTRUCTION_PROTOCOL": "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_CONSTRUCTION_PROTOCOL",
}


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def normalize_legacy_path(path: str) -> str:
    return LEGACY_PATHS.get(path, path)


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: rebuild_sra_experiment_facts.py CAPTURE_ROOT")
    root = pathlib.Path(sys.argv[1]).resolve()
    facts_path = root / "experiment_facts.tsv"
    journal_path = root / "request_journal.jsonl"
    summary_path = root / "capture_summary.json"
    if not (facts_path.is_file() and journal_path.is_file() and summary_path.is_file()):
        raise SystemExit("capture root must contain experiment_facts.tsv, request_journal.jsonl, and capture_summary.json")

    old_hash = sha256_file(facts_path)
    old_rows = read_tsv(facts_path)
    grouped: dict[str, list[dict[str, str]]] = collections.OrderedDict()
    for row in old_rows:
        grouped.setdefault(row["srx_accession"].upper(), []).append(row)
    if not grouped:
        raise SystemExit("captured fact table is empty")

    by_response: dict[str, dict[str, list[dict[str, str]]]] = collections.OrderedDict()
    for accession, accession_rows in grouped.items():
        response_hashes = {row["response_sha256"] for row in accession_rows}
        response_paths = {row["response_path"] for row in accession_rows}
        batches = {row["batch_id"] for row in accession_rows}
        retrieved = {row["retrieved_utc"] for row in accession_rows}
        if any(len(values) != 1 for values in (response_hashes, response_paths, batches, retrieved)):
            raise SystemExit(f"inconsistent captured response identity within {accession}")
        response_path = next(iter(response_paths))
        relative = pathlib.PurePosixPath(response_path)
        if relative.is_absolute() or ".." in relative.parts:
            raise SystemExit(f"unsafe captured response path for {accession}: {response_path}")
        response_group = by_response.setdefault(response_path, {})
        response_group[accession] = accession_rows
        response_group.setdefault("__sha256__", []).append({"response_sha256": next(iter(response_hashes))})

    rebuilt_by_accession: dict[str, list[dict[str, str]]] = {}
    for response_path, response_group in by_response.items():
        relative = pathlib.PurePosixPath(response_path)
        expected_hashes = {row["response_sha256"] for row in response_group.pop("__sha256__")}
        if len(expected_hashes) != 1:
            raise SystemExit(f"captured response identity differs across accessions: {response_path}")
        with gzip.open(root.joinpath(*relative.parts), "rb") as handle:
            body = handle.read()
        if hashlib.sha256(body).hexdigest() != next(iter(expected_hashes)):
            raise SystemExit(f"captured response hash mismatch: {response_path}")
        packages, state = experiment_packages(body)
        if state != "XML_OK":
            raise SystemExit(f"captured response is not valid EXPERIMENT XML: {response_path}")
        for accession, accession_rows in response_group.items():
            records = packages.get(accession, [])
            if len(records) != 1:
                raise SystemExit(f"captured response does not contain one exact EXPERIMENT package for {accession}")
            expected = collections.Counter(exact_experiment_facts(records[0]))
            response_hashes = {row["response_sha256"] for row in accession_rows}
            if len(response_hashes) != 1:
                raise SystemExit(f"inconsistent response hash within {accession}")
            legacy = collections.Counter((normalize_legacy_path(row["field_path"]), row["value"])
                                         for row in accession_rows)
            if legacy != expected:
                raise SystemExit(f"captured fact values differ from exact XML for {accession}")
            response_hash = next(iter(response_hashes))
            response_time = {row["retrieved_utc"] for row in accession_rows}
            batch_ids = {row["batch_id"] for row in accession_rows}
            if len(response_time) != 1 or len(batch_ids) != 1:
                raise SystemExit(f"inconsistent retrieval metadata within {accession}")
            rebuilt_by_accession[accession] = [{
                "srx_accession": accession,
                "field_path": field_path,
                "value": value,
                "response_sha256": response_hash,
                "response_path": response_path,
                "retrieved_utc": next(iter(response_time)),
                "batch_id": next(iter(batch_ids)),
            } for field_path, value in exact_experiment_facts(records[0])]

    rebuilt: list[dict[str, str]] = []
    for accession in grouped:
        if accession not in rebuilt_by_accession:
            raise SystemExit(f"no rebuilt exact facts for {accession}")
        rebuilt.extend(rebuilt_by_accession[accession])

    for accession, accession_rows in grouped.items():
        expected = collections.Counter((row["field_path"], row["value"]) for row in rebuilt_by_accession[accession])
        legacy = collections.Counter((normalize_legacy_path(row["field_path"]), row["value"])
                                     for row in accession_rows)
        if legacy != expected:
            raise SystemExit(f"captured fact values differ from exact XML for {accession}")

    with tempfile.NamedTemporaryFile("w", newline="", encoding="utf-8", dir=root, delete=False) as handle:
        temp_path = pathlib.Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=FACT_FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rebuilt)
    temp_path.replace(facts_path)
    new_hash = sha256_file(facts_path)

    rebuild_path = root / "fact_path_rebuild.json"
    if rebuild_path.exists():
        original_record = json.loads(rebuild_path.read_text(encoding="utf-8"))
        initial_hash = original_record["original_fact_table_sha256"]
        first_time = original_record["performed_utc"]
    else:
        initial_hash = old_hash
        first_time = now_utc()
    record = {
        "correction": "Restore the full SRA XML hierarchy in normalized field_path values; raw captured response bytes and accession selection are unchanged.",
        "experiment_count": len(grouped),
        "fact_extraction_code_sha256": sha256_file(pathlib.Path(__file__).with_name("fetch_sra_experiment_xml.py")),
        "fact_row_count": len(rebuilt),
        "method": "For each previously selected exact SRX, reparse its exact response_path, verify the response SHA-256 and complete field/value multiset, then emit the frozen XML paths.",
        "original_fact_table_sha256": initial_hash,
        "performed_utc": first_time,
        "rebuilt_fact_table_sha256": new_hash,
        "rebuild_script_sha256": sha256_file(pathlib.Path(__file__)),
        "request_journal_sha256": sha256_file(journal_path),
        "response_bytes_requeried": 0,
        "source_capture_root_relative": str(root.name),
    }
    rebuild_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["previous_experiment_facts_sha256"] = summary.get("previous_experiment_facts_sha256", summary.get("experiment_facts_sha256", old_hash))
    summary["experiment_facts_sha256"] = new_hash
    summary["fact_path_rebuild_record"] = rebuild_path.name
    summary["fact_path_rebuild_record_sha256"] = sha256_file(rebuild_path)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"experiment_count": len(grouped), "fact_row_count": len(rebuilt),
                      "original_fact_table_sha256": initial_hash, "rebuilt_fact_table_sha256": new_hash,
                      "rebuild_record_sha256": sha256_file(rebuild_path)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
