#!/usr/bin/env python3
"""Reverify every exact GEO GSM→SRX observation for the frozen Stage A cohort."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path


COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
RETURNED_REFERENCE_SHA256 = "82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158"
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


def write_tsv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--geo-source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if sha256(args.cohort) != COHORT_SHA256:
        raise SystemExit("accepted Stage A cohort hash mismatch")
    if sha256(args.reference_dir / "manifest.sha256") != RETURNED_REFERENCE_SHA256:
        raise SystemExit("returned reference baseline identity mismatch")

    cohort_rows = read_tsv(args.cohort)
    cohort = {row["gse_accession"] for row in cohort_rows}
    if len(cohort_rows) != 1000 or len(cohort) != 1000:
        raise SystemExit("frozen cohort does not contain exactly 1,000 unique GSEs")
    geo_manifest = {row["gse_accession"]: row for row in read_tsv(args.geo_source_root / "source_manifest.tsv")}
    if set(geo_manifest) != cohort:
        raise SystemExit("current GEO source manifest identities differ from frozen cohort")

    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in read_tsv(args.reference_dir / "relationship_evidence.tsv"):
        if row["gse_accession"] not in cohort:
            raise SystemExit(f"relationship outside frozen cohort: {row['evidence_id']}")
        if row["relationship_scope"] != "SAMPLE_RELATION_CANDIDATE" or row["field"] != "Sample_relation":
            raise SystemExit(f"unexpected relation scope: {row['evidence_id']}")
        accession = row["archive_accession"].upper()
        if SRX_RE.fullmatch(accession):
            grouped[row["gse_accession"]].append(row)

    output: list[dict[str, str]] = []
    verified_sources = set()
    for gse in sorted(cohort):
        manifest = geo_manifest[gse]
        source_path = args.geo_source_root / manifest["raw_path"]
        source_hash = sha256(source_path)
        if source_hash != manifest["source_sha256"]:
            raise SystemExit(f"raw GEO bytes differ from current official manifest: {gse}")
        verified_sources.add(gse)

        expected = defaultdict(list)
        expected_observations = Counter()
        for row in grouped[gse]:
            if row["source_sha256"] != source_hash or row["source_path"] != manifest["raw_path"]:
                raise SystemExit(f"relation has mismatched source identity: {row['evidence_id']}")
            line_number = int(row["line_number"])
            expected[line_number].append(row)
            expected_observations[(row["gsm_accession"], row["archive_accession"].upper(), row["field_occurrence"],
                                   row["line_number"], row["value"])] += 1

        current_gse = ""
        current_gsm = ""
        sample_relation_occurrence = 0
        observed_observations = Counter()
        with gzip.open(source_path, "rt", encoding="utf-8", errors="replace") as handle:
            for line_number, raw in enumerate(handle, 1):
                line = raw.rstrip("\r\n")
                if line.startswith("^SERIES = "):
                    current_gse, current_gsm = line.split("=", 1)[1].strip(), ""
                elif line.startswith("^SAMPLE = "):
                    current_gsm = line.split("=", 1)[1].strip().upper()
                    sample_relation_occurrence = 0
                elif line.startswith("!Sample_relation = "):
                    sample_relation_occurrence += 1
                    if current_gse == gse and current_gsm:
                        value = line.split(" = ", 1)[1]
                        for accession in (a.upper() for a in SRX_RE.findall(value)):
                            observed_observations[(current_gsm, accession, str(sample_relation_occurrence),
                                                   str(line_number), value)] += 1
                for row in expected.get(line_number, []):
                    accession = row["archive_accession"].upper()
                    if current_gse != gse or current_gsm != row["gsm_accession"]:
                        raise SystemExit(f"relation line is outside exact current GSM entity: {row['evidence_id']}")
                    if not line.startswith("!Sample_relation = "):
                        raise SystemExit(f"source line is not Sample_relation: {row['evidence_id']}")
                    value = line.split(" = ", 1)[1]
                    if value != row["value"] or accession not in {a.upper() for a in SRX_RE.findall(value)}:
                        raise SystemExit(f"raw relation value/accession mismatch: {row['evidence_id']}")
                    output.append({
                        "evidence_id": row["evidence_id"], "gse_accession": gse,
                        "gsm_accession": row["gsm_accession"], "srx_accession": accession,
                        "field": row["field"], "field_occurrence": row["field_occurrence"],
                        "line_number": row["line_number"], "value": row["value"],
                        "source_sha256": row["source_sha256"], "source_path": row["source_path"],
                        "source_retrieved_utc": row["source_retrieved_utc"],
                    })
        if observed_observations != expected_observations:
            missing = expected_observations - observed_observations
            extra = observed_observations - expected_observations
            raise SystemExit(f"GEO Sample_relation SRX set is incomplete or inconsistent for {gse}: "
                             f"missing={sum(missing.values())} extra={sum(extra.values())}")

    if len(verified_sources) != 1000:
        raise SystemExit("not all frozen GSE source files were verified")
    output.sort(key=lambda row: (row["gse_accession"], row["gsm_accession"],
                                 int(row["line_number"]), row["srx_accession"], row["evidence_id"]))
    write_tsv(args.output, output)
    print(f"frozen_gses={len(cohort)} verified_current_geo_sources={len(verified_sources)} "
          f"exact_srx_relation_observations={len(output)} unique_srx={len({r['srx_accession'] for r in output})}")


if __name__ == "__main__":
    main()
