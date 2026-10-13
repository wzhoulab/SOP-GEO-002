#!/usr/bin/env python3
"""Generate per-batch task files for Stage #30 dossier review launches.

Usage examples:
  python make_task_files.py --batches-index .../review/batches/batches_index.tsv --out-dir .../review/batches --wsl-subdir batches
  python make_task_files.py --batches-index .../review/supp_batches/A/batches_index.tsv --out-dir .../review/supp_batches/A --wsl-subdir supp_batches/A
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

WT = "/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference"
WSL = "/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference"

TEMPLATE = """# Task: scientific dossier review — batch {batch} (SOP-GEO-002 Issue #30)

You are the scientific reviewer for this batch. Work only from the dossier files.

1. Read and follow exactly:
   - {wt}/reviewer_brief.md
   - {wt}/method_freeze.md

2. Batch manifest (lists the GSEs and their dossier paths):
   {manifest}

3. Read every dossier listed in the manifest **in full** (use the Read tool with offset/limit pagination as needed).

4. Write exactly these two files (UTF-8, tab-separated, exact headers from the brief):
   - {wsl_out}/{batch}.units.tsv
   - {wsl_out}/{batch}.gse.tsv

5. Coverage and format:
   - One row per unique review unit: one row per (GSM, exact SRX) pair; a GSM with `NO_SRX_RELATION` is its own unit. Duplicate relation lines in a dossier are the same unit.
   - Every unit in every dossier appears exactly once; no invented rows.
   - Every evidence anchor must exist in the dossier text; rationale <= 240 characters, factual only.
   - Unit state must follow the axes exactly (TARGET iff all three axes TARGET; NON_TARGET iff >=1 axis NON_TARGET; else UNRESOLVED).
   - For stratum B GSEs record `mixed_branch_state` per the brief.

6. Reply with the compact report only: batch id; one line per GSE `GSE: state t/n/u=<counts>`; any unreadable dossier or anomaly. Do not paste the tables.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--batches-index", default=f"{WT}/review/batches/batches_index.tsv")
    ap.add_argument("--out-dir", default=f"{WT}/review/batches")
    ap.add_argument("--wsl-subdir", default="batches")
    ap.add_argument("--manifest-dir", default=None, help="defaults to out-dir")
    ap.add_argument("--wsl-root", default=WSL)
    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    manifest_dir = Path(args.manifest_dir) if args.manifest_dir else out_dir
    wsl_out = f"{args.wsl_root}/review/{args.wsl_subdir}"
    rows = list(csv.DictReader(open(args.batches_index), delimiter="\t"))
    for row in rows:
        batch = row["batch_id"]
        manifest = (manifest_dir / f"{batch}.manifest.tsv").resolve()
        text = TEMPLATE.format(batch=batch, wt=WT, wsl_out=wsl_out, manifest=str(manifest))
        (out_dir / f"{batch}.task.md").write_text(text)
    print(f"task files: {len(rows)} -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
