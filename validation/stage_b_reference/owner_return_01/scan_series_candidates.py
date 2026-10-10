#!/usr/bin/env python3
"""Find review candidates in selected current GEO Series prose without deciding them."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
CUE_PATTERNS = {
    "OBS_BULK": r"\bbulk\b|\bwhole[- ]tissue\b|\bpopulation[- ]level\b|\bcultured[- ]cell[- ]population\b",
    "OBS_CELL_RESOLVED": r"single[- ]cell|single[- ]nucleus|single[- ]oocyte|spatial|pseudobulk|GEMs?|cell[- ]barcod|in[- ]situ",
    "TASK_RNA": r"RNA[- ]?seq|RNA sequencing|mRNA|poly[- ]?A|oligo[- ]dT|rRNA depletion|ribosomal RNA depletion|whole transcriptome",
    "TASK_SPECIAL": r"small RNA|miRNA|circRNA|RNase R|CAGE|RIP[- ]?seq|CLIP[- ]?seq|targeted|amplicon|panel|capture|reporter|nascent RNA|ribosome profiling|ATAC[- ]?seq|WGS",
    "TECH_SHORT": r"Illumina|BGISEQ|DNBSEQ|MGISEQ|Ion Torrent",
    "TECH_LONG": r"Oxford Nanopore|MinION|GridION|PromethION|PacBio|Pacific Biosciences|Sequel|SMRT",
}
CUES = {name: re.compile(pattern, re.I) for name, pattern in CUE_PATTERNS.items()}
ACCESSION = re.compile(r"(?<![A-Z0-9])(?:GSM\d+|SRX\d+)(?!\d)", re.I)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cohort", type=Path, required=True)
    ap.add_argument("--selected-cases", type=Path, required=True)
    ap.add_argument("--relations", type=Path, required=True)
    ap.add_argument("--geo-source-root", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()
    if digest(args.cohort) != COHORT_SHA256:
        raise SystemExit("Stage A cohort hash mismatch")
    selected = read_tsv(args.selected_cases)
    labels = {r["gse_accession"]: r for r in selected}
    relation_map: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in read_tsv(args.relations):
        relation_map[(row["gse_accession"], row["gsm_accession"])].add(row["srx_accession"])
    series_relations: dict[str, set[str]] = defaultdict(set)
    for (gse, _gsm), srxs in relation_map.items():
        series_relations[gse].update(srxs)
    manifest = {r["gse_accession"]: r for r in read_tsv(args.geo_source_root / "source_manifest.tsv")}

    rows = []
    scanned = Counter()
    sources_checked = 0
    for gse in sorted(labels):
        case = labels[gse]
        source = args.geo_source_root / "raw_family_soft" / f"{gse}_family.soft.gz"
        source_hash = digest(source)
        if source_hash != manifest[gse]["source_sha256"]:
            raise SystemExit(f"current GEO source hash mismatch: {gse}")
        sources_checked += 1
        entity = ""
        series_field_order = defaultdict(int)
        with gzip.open(source, "rt", encoding="utf-8", errors="replace") as handle:
            for line_number, raw in enumerate(handle, 1):
                line = raw.rstrip("\r\n")
                if line.startswith("^SERIES = "):
                    entity = "SERIES"
                elif line.startswith("^SAMPLE = "):
                    entity = "SAMPLE"
                if entity != "SERIES" or not line.startswith(("!Series_title = ", "!Series_summary = ", "!Series_overall_design = ")):
                    continue
                field, value = line[1:].split(" = ", 1)
                series_field_order[field] += 1
                clauses = [p.strip() for p in re.split(r"(?<=[.;!?])\s+|[\r\n]+", value) if p.strip()]
                for clause_number, clause in enumerate(clauses, 1):
                    cues = [name for name, pattern in CUES.items() if pattern.search(clause)]
                    if not cues:
                        continue
                    accessions = [x.upper() for x in ACCESSION.findall(clause)]
                    gsm_ids = sorted({x for x in accessions if x.startswith("GSM")})
                    srx_ids = sorted({x for x in accessions if x.startswith("SRX")})
                    linked_srx_ids = sorted(set(srx_ids) & series_relations[gse])
                    category = "EXACT_SRX_WITHOUT_GSM" if linked_srx_ids and not gsm_ids else (
                        "UNASSIGNED_NO_GSM_OR_LINKED_SRX" if not gsm_ids and not linked_srx_ids else
                        "MEMBER_OR_BRANCH_ACCESSION_PRESENT")
                    key = "\0".join((gse, field, str(line_number), str(clause_number), clause))
                    rows.append({
                        "candidate_id": hashlib.sha256(key.encode()).hexdigest(),
                        "gse_accession": gse,
                        "selection_label": case["selection_label"],
                        "returned_gse_state": case["gse_state"],
                        "unresolved_gsm_count": case["unresolved_gsm_count"],
                        "field": field,
                        "field_occurrence": series_field_order[field],
                        "source_line_number": line_number,
                        "clause_number": clause_number,
                        "source_sha256": source_hash,
                        "cue_categories": ";".join(cues),
                        "literal_gsm_mentions": ";".join(gsm_ids),
                        "exact_linked_srx_mentions": ";".join(linked_srx_ids),
                        "candidate_scope": category,
                        "clause_text": clause,
                    })
                    scanned[category] += 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    out_path = args.output_dir / "series_candidate_clauses.tsv"
    fields = list(rows[0]) if rows else ["candidate_id", "gse_accession", "selection_label", "returned_gse_state",
        "unresolved_gsm_count", "field", "field_occurrence", "source_line_number", "clause_number",
        "source_sha256", "cue_categories", "literal_gsm_mentions", "exact_linked_srx_mentions", "candidate_scope", "clause_text"]
    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "selected_gse_count": len(selected),
        "verified_current_geo_source_count": sources_checked,
        "candidate_clause_count": len(rows),
        "candidate_gse_count": len({r["gse_accession"] for r in rows}),
        "candidate_categories": dict(sorted(scanned.items())),
        "series_candidate_clauses_sha256": digest(out_path),
        "selection_frame_sha256": digest(args.selected_cases.parent / "diagnostic_sample_frame.tsv"),
    }
    (args.output_dir / "series_candidate_scan_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
