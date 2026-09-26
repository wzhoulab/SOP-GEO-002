#!/usr/bin/env python3
"""Project Stage B producer library records over retained real GEO evidence.

Proportionate isolated invocation, not a fresh acquisition.  Uses the retained,
already verified GEO `metadata_evidence.tsv`/`sample_metadata.tsv` from an
accepted Stage A delivery and runs the Stage B producer builder so the method,
RNA-selection, strand and UMI fields BRS consumes can be inspected with their
source links.
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from v04_readiness import build_library_metadata  # noqa: E402


def read_tsv(path):
    path = pathlib.Path(path)
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--metadata-root", required=True, help="retained 01_metadata directory")
    parser.add_argument("--gse", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    root = pathlib.Path(args.metadata_root).resolve()
    samples = read_tsv(root / "sample_metadata.tsv")
    evidence = read_tsv(root / "metadata_evidence.tsv")
    manifest = read_tsv(root / "accession_manifest.tsv")
    rows = build_library_metadata(args.gse, samples, evidence, {}, {}, [], manifest)
    output = pathlib.Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = ["gse_accession", "gsm_accession", "srx_accession", "organism", "reference_context_status",
              "library_strategy", "library_source", "library_selection", "rna_selection_context",
              "library_prep_text", "strandedness", "analysis_read_roles",
              "molecular_umi_context", "molecular_umi_status", "evidence_refs"]
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({
        "gse": args.gse,
        "row_count": len(rows),
        "output": str(output),
        "strandedness": sorted({row.get("strandedness", "") for row in rows}),
        "umi_status": sorted({row.get("molecular_umi_status", "") for row in rows}),
        "method_context_present": sum(bool(row.get("library_prep_text")) for row in rows),
        "rna_selection_present": sum(bool(row.get("rna_selection_context")) for row in rows),
        "selected_unit": next(({k: row.get(k, "") for k in ("gsm_accession", "srx_accession", "library_selection",
                                                            "rna_selection_context", "strandedness",
                                                            "molecular_umi_status")}
                               for row in rows if row.get("srx_accession") == "SRX12813867"), None),
    }, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
