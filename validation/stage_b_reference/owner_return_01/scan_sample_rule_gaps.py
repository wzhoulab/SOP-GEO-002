#!/usr/bin/env python3
"""Surface selected current GEO method cues hidden by existing text matching."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

_RULE_PATH = Path(__file__).resolve().parents[1] / "build_reference.py"
_RULE_SPEC = importlib.util.spec_from_file_location("stage_b_reference_rules", _RULE_PATH)
rules = importlib.util.module_from_spec(_RULE_SPEC)
sys.modules[_RULE_SPEC.name] = rules
_RULE_SPEC.loader.exec_module(rules)
EXPECTED_BUILDER_SHA256 = "3ce8282c7b57597c36fd3450dbd37c56b7f2a3c2e990bca248ca6f6331908862"


RULE_PATTERNS: dict[str, re.Pattern] = {
    "OBS_EXPLICIT_BULK_DECLARATION": rules.BULK_DECLARATION,
    "OBS_CELL_RESOLVED_OR_SPATIAL": rules.CELL_RESOLVED,
    "TASK_EXPLICIT_RNA_SEQUENCING": rules.RNA_TASK,
    "TECH_EXPLICIT_SHORT_READ_CONTEXT": re.compile(
        r"\b(?:short[\s-]+read(?:s| sequencing)?|\d{1,3}\s*(?:bp|base)[\s-]+(?:single|paired)|PE\s*\d{2,3}|SE\s*\d{2,3})\b", re.I),
    "TECH_EXPLICIT_LONG_READ_CONTEXT": re.compile(
        r"\b(?:long[\s-]+read(?:s| sequencing)?|ultra[\s-]+long|single[\s-]+molecule\s+long)\b", re.I),
}
RULE_PATTERNS.update(rules.SPECIAL_TASK)
RULE_PATTERNS.update({k: v for k, v in rules.BROAD_PREP_PATTERNS.items() if k != "TASK_POLYA_MOLECULE"})
TEXT_FIELDS = (rules.GEO_MATERIAL_FIELDS | {"Sample_library_strategy", "Sample_library_source",
               "Sample_library_selection"})
FIELDS = ["candidate_id", "gse_accession", "gsm_accession", "linked_srx_accessions", "field",
          "line_number", "source_sha256", "rule_code", "candidate_reason", "old_raw_regex_matched",
          "old_scope_check_passed", "normalized_regex_matched", "cue_excerpt", "source_value"]


def digest_file(path: Path) -> str:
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
    ap.add_argument("--selected-cases", type=Path, required=True)
    ap.add_argument("--geo-fields", type=Path, required=True)
    ap.add_argument("--geo-relations", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()
    if digest_file(_RULE_PATH) != EXPECTED_BUILDER_SHA256:
        raise SystemExit("returned-candidate builder identity mismatch; use the diagnostic baseline source")
    selected = {r["gse_accession"] for r in read_tsv(args.selected_cases)}
    links: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in read_tsv(args.geo_relations):
        if row["snapshot_id"] == "STAGE_B_CURRENT" and row["relationship_scope"] == "SAMPLE_RELATION_CANDIDATE":
            if row["archive_accession"].upper().startswith("SRX"):
                links[(row["gse_accession"], row["gsm_accession"])].add(row["archive_accession"].upper())

    candidates = []
    counts = Counter()
    with gzip.open(args.geo_fields, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            gse = row.get("gse_accession", "")
            if gse not in selected or row.get("snapshot_id") != "STAGE_B_CURRENT":
                continue
            if row.get("entity_type") != "SAMPLE" or row.get("field") not in TEXT_FIELDS:
                continue
            original = row.get("value", "")
            normalized = original.replace("_", " ")
            for code, pattern in RULE_PATTERNS.items():
                old_hits = list(pattern.finditer(original))
                new_hits = list(pattern.finditer(normalized))
                old_scoped = [h for h in old_hits if rules.hit_is_scoped_current_unquoted(original, h.start(), h.end())
                              and not rules.is_negated(original, h.start(), h.end())]
                if old_scoped:
                    continue
                reason = "UNDERSCORE_SEPARATOR" if new_hits and not old_hits else "CURRENTNESS_FILTER"
                if reason == "CURRENTNESS_FILTER" and not old_hits:
                    continue
                hit = (new_hits or old_hits)[0]
                if rules.is_negated(original, min(hit.start(), len(original)-1), min(hit.end(), len(original))):
                    continue
                excerpt = original[max(0, hit.start()-90):min(len(original), hit.end()+90)]
                gse_key = row.get("entity_accession", "")
                gsm = gse_key if gse_key.startswith("GSM") else ""
                key = "\0".join((gse, gsm, row.get("field", ""), str(row.get("line_number", "")), code, reason))
                candidates.append({
                    "candidate_id": hashlib.sha256(key.encode()).hexdigest(),
                    "gse_accession": gse,
                    "gsm_accession": gsm,
                    "linked_srx_accessions": ";".join(sorted(links[(gse, gsm)])),
                    "field": row.get("field", ""),
                    "line_number": row.get("line_number", ""),
                    "source_sha256": row.get("source_sha256", ""),
                    "rule_code": code,
                    "candidate_reason": reason,
                    "old_raw_regex_matched": str(bool(old_hits)).lower(),
                    "old_scope_check_passed": str(bool(old_scoped)).lower(),
                    "normalized_regex_matched": str(bool(new_hits)).lower(),
                    "cue_excerpt": excerpt.replace("\t", " ").replace("\n", " "),
                    "source_value": original.replace("\t", " ").replace("\n", " "),
                })
                counts[(reason, code)] += 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / "sample_rule_gap_candidates.tsv"
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(candidates)
    summary = {
        "selected_gse_count": len(selected),
        "candidate_count": len(candidates),
        "candidate_gse_count": len({r["gse_accession"] for r in candidates}),
        "candidate_reason_rule_counts": {f"{reason}:{code}": n for (reason, code), n in sorted(counts.items())},
        "candidate_tsv_sha256": digest_file(output),
        "selected_cases_sha256": digest_file(args.selected_cases),
    }
    (args.output_dir / "sample_rule_gap_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
