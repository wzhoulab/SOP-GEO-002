# v0.8 implementation and validation record

The v0.3 path is deliberately an in-place extension of the closed v0.2 control layer:

1. R/GEOquery obtains the complete SOFT roster and retains every GSM's biological evidence.
2. Existing metadata-only SRA/ENA clients resolve SRX/SRR relationships and preserve raw technical facts.
3. `identity_core.py` classifies each observed SRX, aggregates final GSM eligibility, parses the one GSM-only selection, and freezes the selected denominator.
4. Existing approved-set generation and delivery gates consume only selected, confirmed, in-scope SRR descendants.
5. `expected_artifacts.tsv` freezes direct FASTQ object facts before acquisition; `artifact_reconciliation.tsv` and `delivery_completeness.tsv` project observed qualification and hierarchical delivery conclusions.

The implementation does not add a generalized graph/rule/state engine, a second identity authority, an alternate acquisition route, or a temporary public selector interface.

The v0.5 extension adds only the two lifecycle canonical records `snapshot_identity.tsv` and `snapshot_comparison.tsv`. v0.6 adds no new scientific authority: it extends `workflow_manifest.tsv` with bounded occurrence recovery facts while retaining `library_metadata.tsv` and `sample_readiness.tsv` as the producer metadata/readiness authorities. v0.7 adds no new scientific authority: it exposes one positional routine interaction and projections from existing records. v0.8 adds product lifecycle controls only; no lifecycle, recovery, routine, or installation record replaces identity, expected-artifact, reconciliation, completeness, or readiness authority.

## Offline evidence

Focused tests cover complete-roster ordering, every-GSM assessment, `ALL`/subset/Quit and rejection rules, zero-selectable handling, selected zero-SRR GSMs, multi-SRX/multi-SRR identity, supported technical heterogeneity, in-scope/out-of-scope/unresolved aggregation, relationship-level asymmetry, temporary source failure, true parent conflict, supplementary candidate recognition, approved-set exactness, fetchngs expansion guarding, delivery integrity, and existing Phase-II metadata/controller behavior.

The live tests remain metadata-only and bounded. They are not the sole regression evidence and do not download FASTQ.

## Deferred

The stage remains limited to direct FTP `.fastq.gz`, supported SE/PE, complete SRR publication units, bounded retry, bounded resume of a validated unfinished occurrence, read-only doctor reporting, and the v0.7 routine positional entry with bounded authorization and final result projection. v0.8 adds only the product-owned release bundle, pinned runtime provisioning, transactional lifecycle operations, and static wrapper. SRA conversion, orphan/technical FASTQ acquisition, read-content inspection, migration, generalized history/state frameworks, formal SOP-BRS handoff, CI, downstream analysis, formal Mac ARM support, and formal release operations remain outside this stage.

The lifecycle boundary is deliberately narrow: bounded immediate-child prior discovery, deterministic scope/payload digests, unchanged observation-only reuse, pure additive delta acquisition with inherited requalification, explicit materiality/review decisions, atomic no-replace publication, and occurrence-owned checkpoint recovery. It has no active/latest pointer, registry, migration, or generalized state engine.
