# Task: scientific dossier review — batch suppB_b009 (SOP-GEO-002 Issue #30)

You are the scientific reviewer for this batch. Work only from the dossier files.

1. Read and follow exactly:
   - /home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference/reviewer_brief.md
   - /home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference/method_freeze.md

2. Batch manifest (lists the GSEs and their dossier paths):
   /home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference/review/supp_batches/B/suppB_b009.manifest.tsv

3. Read every dossier listed in the manifest in full (Read tool with offset/limit as needed).

4. Write exactly these two files (UTF-8, tab-separated, exact headers from the brief):
   - /home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/review/supp_batches/B/suppB_b009.units.tsv
   - /home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/review/supp_batches/B/suppB_b009.gse.tsv

5. Coverage and format:
   - One row per unique review unit: one row per (GSM, exact SRX) pair; a GSM with NO_SRX_RELATION is its own unit. Duplicate relation lines in a dossier are the same unit.
   - Every unit in every dossier appears exactly once; no invented rows.
   - Every evidence anchor must exist in the dossier text; rationale <= 240 characters, factual only.
   - Unit state must follow the axes exactly (TARGET iff all three axes TARGET; NON_TARGET iff >=1 axis NON_TARGET; else UNRESOLVED).
   - For stratum B GSEs record mixed_branch_state per the brief; these candidates must additionally be assessed for a coexisting non-target current branch.

6. Reply with the compact report only: batch id; one line per GSE `GSE: state t/n/u=<counts>`; any unreadable dossier or anomaly. Do not paste the tables.
