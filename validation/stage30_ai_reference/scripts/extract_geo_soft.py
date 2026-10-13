#!/usr/bin/env python3
"""Extract GEO Family SOFT facts for Stage #30 supplement candidates.

Produces the same intermediate formats used for the original cohort:
  geo_fields.jsonl.gz
  gsm_membership_observations.tsv
  qualified_srx_relations.tsv
plus a source manifest and an extraction summary. Field whitelist and line
numbering match the original-cohort extraction.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
import sys
import time
from pathlib import Path

csv.field_size_limit(10**9)

SERIES_FIELDS = {
    "Series_title": "Series_title",
    "Series_type": "Series_type",
    "Series_summary": "Series_summary",
    "Series_overall_design": "Series_overall_design",
    "Series_relation": "Series_relation",
}
SAMPLE_FIELDS = {
    "Sample_title": "Sample_title",
    "Sample_source_name_ch1": "Sample_source_name_ch1",
    "Sample_organism_ch1": "Sample_organism_ch1",
    "Sample_molecule_ch1": "Sample_molecule_ch1",
    "Sample_characteristics_ch1": "Sample_characteristics_ch1",
    "Sample_extract_protocol_ch1": "Sample_extract_protocol_ch1",
    "Sample_description": "Sample_description",
    "Sample_growth_protocol_ch1": "Sample_growth_protocol_ch1",
    "Sample_treatment_protocol_ch1": "Sample_treatment_protocol_ch1",
    "Sample_instrument_model": "Sample_instrument_model",
    "Sample_library_strategy": "Sample_library_strategy",
    "Sample_library_source": "Sample_library_source",
    "Sample_library_selection": "Sample_library_selection",
    "Sample_platform_id": "Sample_platform_id",
    "Sample_relation": "Sample_relation",
    "Sample_geo_accession": "Sample_geo_accession",
}
SRA_REL_RE = re.compile(r"^\s*(SRA):\s*(\S+?term=(SRX\d+|ERX\d+|DRX\d+))\s*$", re.I)
SRX_IN_TEXT = re.compile(r"(SRX\d+|ERX\d+|DRX\d+)")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def evidence_id(*parts: str) -> str:
    return hashlib.sha256("\0".join(str(p) for p in parts).encode()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", required=True, help="TSV with columns gse_accession and raw_path")
    ap.add_argument("--out", required=True)
    ap.add_argument("--snapshot", default="STAGE30_SUPP")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    cand = []
    with open(args.candidates) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            cand.append(row)

    summary = {"snapshot": args.snapshot, "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "candidates": [], "failures": []}
    manifest_rows = []
    seen_fields: dict = {}
    membership_rows = []
    relation_rows = []

    for c in cand:
        gse = c["gse_accession"]
        raw = Path(c["raw_path"])
        if not raw.exists():
            summary["failures"].append({"gse_accession": gse, "reason": "raw missing", "raw_path": str(raw)})
            continue
        source_sha = sha256_file(raw)
        if c.get("source_sha256") and c["source_sha256"] and c["source_sha256"] != source_sha:
            summary["failures"].append({"gse_accession": gse, "reason": "sha mismatch", "expected": c["source_sha256"], "actual": source_sha})
            continue
        retrieved = c.get("retrieved_utc") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        # single pass with occurrence counters
        occ = {}
        declared = []
        gsm = None
        parsed_samples = []
        fields_rows = []
        with gzip.open(raw, "rt", encoding="utf-8", errors="replace") as fh:
            for line_number, line in enumerate(fh, 1):
                line = line.rstrip("\n")
                if line.startswith("^SAMPLE"):
                    m = re.match(r"^\^SAMPLE\s*=\s*(GSM\d+)", line)
                    if m:
                        gsm = m.group(1)
                        parsed_samples.append(gsm)
                elif line.startswith("!"):
                    if "=" not in line:
                        continue
                    key, value = line[1:].split("=", 1)
                    key = key.strip()
                    value = value.strip()
                    if key == "Series_sample_id":
                        declared.append(value)
                        continue
                    if not gsm and key in SERIES_FIELDS:
                        occ_idx = occ.setdefault((gse, "SERIES", key), 0) + 1
                        occ[(gse, "SERIES", key)] = occ_idx
                        fields_rows.append({"entity_type": "SERIES", "entity_accession": gse, "field": key, "field_occurrence": occ_idx, "value": value, "line_number": line_number})
                    elif gsm and key in SAMPLE_FIELDS:
                        occ_idx = occ.setdefault((gsm, "SAMPLE", key), 0) + 1
                        occ[(gsm, "SAMPLE", key)] = occ_idx
                        fields_rows.append({"entity_type": "SAMPLE", "entity_accession": gsm, "field": key, "field_occurrence": occ_idx, "value": value, "line_number": line_number})
                        if key == "Sample_relation":
                            m = SRA_REL_RE.match(value)
                            if m:
                                srx = m.group(3).upper()
                                relation_rows.append({
                                    "gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx,
                                    "field": "Sample_relation", "field_occurrence": occ_idx,
                                    "line_number": line_number, "value": value,
                                    "source_sha256": source_sha, "source_path": str(raw), "source_retrieved_utc": retrieved,
                                })
        parsed_set = set(parsed_samples)
        declared_set = set(declared)
        for g in sorted(parsed_set | declared_set):
            if g in parsed_set and g in declared_set:
                state = "DECLARED_AND_PARSED"
            elif g in declared_set:
                state = "DECLARED_ONLY"
            else:
                state = "PARSED_ONLY"
            membership_rows.append({
                "gse_accession": gse, "gsm_accession": g, "snapshot_id": args.snapshot,
                "membership_state": state,
                "declared_occurrence_count": sum(1 for x in declared if x == g),
                "parsed_sample_entity_count": sum(1 for x in parsed_samples if x == g),
                "source_sha256": source_sha, "source_retrieved_utc": retrieved, "source_path": str(raw),
            })
        for row in fields_rows:
            key = (row["entity_accession"], row["entity_type"], row["field"], row["field_occurrence"], row["line_number"])
            seen_fields[key] = {
                "entity_accession": row["entity_accession"], "entity_order": 0, "entity_type": row["entity_type"],
                "evidence_id": evidence_id(gse, row["entity_accession"], row["field"], row["field_occurrence"], row["line_number"]),
                "field": row["field"], "field_occurrence": row["field_occurrence"], "gse_accession": gse,
                "line_number": row["line_number"], "snapshot_id": args.snapshot, "source_path": str(raw),
                "source_retrieved_utc": retrieved, "source_sha256": source_sha, "value": row["value"],
            }
        n_srx = len({r["srx_accession"] for r in relation_rows if r["gse_accession"] == gse})
        manifest_rows.append({"gse_accession": gse, "status": "OK", "raw_path": str(raw), "source_sha256": source_sha,
                              "retrieved_utc": retrieved, "declared_gsm_count": len(declared_set), "parsed_gsm_count": len(parsed_set),
                              "membership_state": "EXACT" if declared_set == parsed_set else "MISMATCH", "qualified_srx_count": n_srx})
        summary["candidates"].append({"gse_accession": gse, "gsm": len(parsed_set | declared_set), "srx": n_srx})

    with gzip.open(out / "geo_fields.jsonl.gz", "wt") as fh:
        for key in sorted(seen_fields):
            fh.write(json.dumps(seen_fields[key]) + "\n")
    with open(out / "gsm_membership_observations.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=["gse_accession", "gsm_accession", "snapshot_id", "membership_state", "declared_occurrence_count", "parsed_sample_entity_count", "source_sha256", "source_retrieved_utc", "source_path"])
        w.writeheader()
        w.writerows(sorted(membership_rows, key=lambda r: (r["gse_accession"], r["gsm_accession"])))
    with open(out / "qualified_srx_relations.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=["evidence_id", "gse_accession", "gsm_accession", "srx_accession", "field", "field_occurrence", "line_number", "value", "source_sha256", "source_path", "source_retrieved_utc"])
        w.writeheader()
        for row in sorted(relation_rows, key=lambda r: (r["gse_accession"], r["gsm_accession"], r["srx_accession"], r["line_number"])):
            row = dict(row)
            row["evidence_id"] = evidence_id(row["gse_accession"], row["gsm_accession"], row["srx_accession"], row["line_number"])
            w.writerow(row)
    with open(out / "family_soft_source_manifest.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=["gse_accession", "status", "raw_path", "source_sha256", "retrieved_utc", "declared_gsm_count", "parsed_gsm_count", "membership_state", "qualified_srx_count"])
        w.writeheader()
        w.writerows(manifest_rows)
    (out / "extract_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"candidates": len(summary["candidates"]), "failures": len(summary["failures"]), "gsm": sum(c["gsm"] for c in summary["candidates"]), "srx": len({(r["gse_accession"], r["srx_accession"]) for r in relation_rows})}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
