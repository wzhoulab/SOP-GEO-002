# Task: targeted full-text risk re-adjudication — risk_g06 (SOP-GEO-002 Issue #30)

You are an **independent verifier** for a focused evidence-risk pass. You have NOT seen any other reviewer's decisions and must not look for them. Adjudicate the listed units fresh, from the full-text official-source dossier.

1. Read and follow exactly:
   - /home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference/reviewer_brief.md
   - /home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference/method_freeze.md

2. Worklist:
   /home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference/review/risk_audit/batches/risk_g06.worklist.tsv
   Columns: unit_id, gse, gsm, srx, risk_kinds, dossier_path. The dossier at `dossier_path` is the **full-text** dossier for that GSE (long method fields are no longer truncated and exact-SRX instrument lines are present).

3. For each listed unit (and only those), read the member's complete record in its dossier and adjudicate all three axes + unit state with anchors and a short rationale. Pay explicit attention to:
   - any exclusionary method statement anywhere in the member's full method text (end-tag/3'-counting, small RNA, ribosome profiling, nascent RNA, panel/amplicon, receptor, RIP/CLIP/affinity, probe capture, long-read, spatial, single-cell partitioning);
   - the exact-SRX technology facts (X:<SRX>.INSTRUMENT, LAYOUT) as bound to that SRX only.

4. Write exactly:
   - /home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/review/risk_audit/batches/risk_g06.units.tsv
   with the standard unit header:
   unit_id<TAB>gse<TAB>gsm<TAB>srx<TAB>axis_bulk<TAB>axis_rna<TAB>axis_tech<TAB>unit_state<TAB>evidence<TAB>rationale
   Every listed unit exactly once; do not add units outside the worklist; anchors must exist in the dossier.

5. Reply with the compact report: per-GSE `GSE: units=<n> t/n/u=<counts>`; any unit you could not adjudicate and why; any member where the full text revealed a material fact (state it briefly).
