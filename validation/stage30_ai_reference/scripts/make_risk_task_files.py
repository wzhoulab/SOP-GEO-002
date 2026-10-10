#!/usr/bin/env python3
"""Generate task files + worklists for the Stage #30 targeted full-text risk re-adjudication."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

WT = "/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference"

TEMPLATE = """# Task: targeted full-text risk re-adjudication — {batch} (SOP-GEO-002 Issue #30)

You are an **independent verifier** for a focused evidence-risk pass. You have NOT seen any other reviewer's decisions and must not look for them. Adjudicate the listed units fresh, from the full-text official-source dossier.

1. Read and follow exactly:
   - {wt}/reviewer_brief.md
   - {wt}/method_freeze.md

2. Worklist:
   {worklist}
   Columns: unit_id, gse, gsm, srx, risk_kinds, dossier_path. The dossier at `dossier_path` is the **full-text** dossier for that GSE (long method fields are no longer truncated and exact-SRX instrument lines are present).

3. For each listed unit (and only those), read the member's complete record in its dossier and adjudicate all three axes + unit state with anchors and a short rationale. Pay explicit attention to:
   - any exclusionary method statement anywhere in the member's full method text (end-tag/3'-counting, small RNA, ribosome profiling, nascent RNA, panel/amplicon, receptor, RIP/CLIP/affinity, probe capture, long-read, spatial, single-cell partitioning);
   - the exact-SRX technology facts (X:<SRX>.INSTRUMENT, LAYOUT) as bound to that SRX only.

4. Write exactly:
   - {outdir}/{batch}.units.tsv
   with the standard unit header:
   unit_id<TAB>gse<TAB>gsm<TAB>srx<TAB>axis_bulk<TAB>axis_rna<TAB>axis_tech<TAB>unit_state<TAB>evidence<TAB>rationale
   Every listed unit exactly once; do not add units outside the worklist; anchors must exist in the dossier.

5. Reply with the compact report: per-GSE `GSE: units=<n> t/n/u=<counts>`; any unit you could not adjudicate and why; any member where the full text revealed a material fact (state it briefly).
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--batches-dir", default=f"{WT}/review/risk_audit/batches")
    ap.add_argument("--wsl-outdir", required=True)
    ap.add_argument("--prefix", default="risk")
    ap.add_argument("--count", type=int, default=9)
    args = ap.parse_args()
    bd = Path(args.batches_dir)
    for i in range(1, args.count + 1):
        batch = f"{args.prefix}_g{i:02d}"
        worklist = bd / f"{batch}.worklist.tsv"
        if not worklist.exists():
            continue
        text = TEMPLATE.format(batch=batch, wt=WT, worklist=str(worklist.resolve()),
                               outdir=args.wsl_outdir, )
        (bd / f"{batch}.task.md").write_text(text)
    print(f"task files written under {bd}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
