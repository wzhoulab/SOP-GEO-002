# v0.2 implementation and validation record

The v0.2 path is deliberately an in-place extension of the v0.1 control layer:

1. R/GEOquery obtains the complete SOFT roster and retains every GSM's biological evidence.
2. Existing metadata-only SRA/ENA clients resolve SRX/SRR relationships and preserve raw technical facts.
3. `identity_core.py` classifies each observed SRX, aggregates final GSM eligibility, parses the one GSM-only selection, and freezes the selected denominator.
4. Existing approved-set generation and delivery gates consume only selected, confirmed, in-scope SRR descendants.
5. `run_summary.py` projects selected population and identity-freeze facts without asserting v0.3 delivery completeness.

The implementation does not add a generalized graph/rule/state engine, a second identity authority, an alternate acquisition route, or a temporary public selector interface.

## Offline evidence

Focused tests cover complete-roster ordering, every-GSM assessment, `ALL`/subset/Quit and rejection rules, zero-selectable handling, selected zero-SRR GSMs, multi-SRX/multi-SRR identity, supported technical heterogeneity, in-scope/out-of-scope/unresolved aggregation, relationship-level asymmetry, temporary source failure, true parent conflict, supplementary candidate recognition, approved-set exactness, fetchngs expansion guarding, delivery integrity, and existing Phase-II metadata/controller behavior.

The live tests remain metadata-only and bounded. They are not the sole regression evidence and do not download FASTQ.

## Deferred

v0.3+ owns delivery-completeness denominators and conclusions, generalized partial/BRS/snapshot/read semantics, and future workflow capabilities. Installer, CI, downstream analysis, and formal release operations remain outside this stage.
