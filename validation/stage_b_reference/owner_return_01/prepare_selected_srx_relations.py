#!/usr/bin/env python3
"""Verify and freeze exact GEO GSM-to-SRX relations for the locked sample."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import re
from pathlib import Path


COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
REFERENCE_MANIFEST_SHA256 = "82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158"
SRX_RE = re.compile(r"(?<![A-Z0-9])SRX\d+(?!\d)", re.I)
FIELDS = ["evidence_id", "gse_accession", "gsm_accession", "srx_accession", "field",
          "field_occurrence", "line_number", "value", "source_sha256", "source_path",
          "source_retrieved_utc"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--selected-cases", type=Path, required=True)
    parser.add_argument("--geo-source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if sha256(args.cohort) != COHORT_SHA256:
        raise SystemExit("accepted Stage A cohort hash mismatch")
    if sha256(args.reference_dir / "manifest.sha256") != REFERENCE_MANIFEST_SHA256:
        raise SystemExit("returned candidate reference identity mismatch")

    selected = {r["gse_accession"] for r in read_tsv(args.selected_cases)}
    manifests = {r["gse_accession"]: r for r in read_tsv(args.geo_source_root / "source_manifest.tsv")}
    relations = read_tsv(args.reference_dir / "relationship_evidence.tsv")
    out = []
    verified_raw_hashes = {}
    line_cache: dict[str, list[str]] = {}
    for row in relations:
        gse = row["gse_accession"]
        if gse not in selected:
            continue
        accession = row["archive_accession"].upper()
        if not SRX_RE.fullmatch(accession):
            continue
        if row["relationship_scope"] != "SAMPLE_RELATION_CANDIDATE" or row["field"] != "Sample_relation":
            raise SystemExit(f"unexpected relation scope: {row['evidence_id']}")
        manifest = manifests.get(gse)
        if not manifest or row["source_sha256"] != manifest["source_sha256"]:
            raise SystemExit(f"relation does not match current GEO source identity: {row['evidence_id']}")
        source_path = args.geo_source_root / row["source_path"]
        if gse not in verified_raw_hashes:
            raw_hash = sha256(source_path)
            if raw_hash != row["source_sha256"]:
                raise SystemExit(f"raw GEO bytes mismatch: {gse}")
            verified_raw_hashes[gse] = raw_hash
            with gzip.open(source_path, "rt", encoding="utf-8", errors="replace") as handle:
                line_cache[gse] = [line.rstrip("\r\n") for line in handle]
        line_number = int(row["line_number"])
        if line_number < 1 or line_number > len(line_cache[gse]):
            raise SystemExit(f"relation line outside raw source: {row['evidence_id']}")
        current_gsm = ""
        current_gse = ""
        for raw in line_cache[gse][:line_number]:
            if raw.startswith("^SERIES = "):
                current_gse, current_gsm = raw.split("=", 1)[1].strip(), ""
            elif raw.startswith("^SAMPLE = "):
                current_gsm = raw.split("=", 1)[1].strip().upper()
        raw_relation = line_cache[gse][line_number - 1]
        if current_gse != gse or current_gsm != row["gsm_accession"]:
            raise SystemExit(f"line does not sit inside exact current GSM entity: {row['evidence_id']}")
        if not raw_relation.startswith("!Sample_relation = "):
            raise SystemExit(f"source line is not Sample_relation: {row['evidence_id']}")
        raw_value = raw_relation.split(" = ", 1)[1]
        if raw_value != row["value"] or accession not in {m.upper() for m in SRX_RE.findall(raw_value)}:
            raise SystemExit(f"source relation value/accession mismatch: {row['evidence_id']}")
        out.append({
            "evidence_id": row["evidence_id"],
            "gse_accession": gse,
            "gsm_accession": row["gsm_accession"],
            "srx_accession": accession,
            "field": row["field"],
            "field_occurrence": row["field_occurrence"],
            "line_number": row["line_number"],
            "value": row["value"],
            "source_sha256": row["source_sha256"],
            "source_path": row["source_path"],
            "source_retrieved_utc": row["source_retrieved_utc"],
        })

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(out)
    print(f"selected_gses={len(selected)} relation_observations={len(out)} unique_srx={len({r['srx_accession'] for r in out})} verified_geo_sources={len(verified_raw_hashes)}")


if __name__ == "__main__":
    main()
