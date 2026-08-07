# Core Implementation Plan

The first vertical implementation is limited to:

```text
single GSE
→ complete GSM roster
→ minimal object-level eligibility
→ GSE–GSM–SRX–SRR identity graph
→ frozen approved accession set
→ fetchngs execution
→ delivered files
→ minimal manifests
```

Implementation order:

1. Pin and empirically probe exact Nextflow and nf-core/fetchngs versions. Completed for the initial toolchain; see [the toolchain probe](toolchain_probe.md). The observed SRR-set expansion is now guarded by exact-set control-layer reconciliation.
2. Select one small positive GSE with a clear identity structure.
3. Perform metadata-only discovery. Completed and validated for `GSE148465`.
4. Establish the complete GSM roster. Completed with exact-set equality across raw Series IDs, GEOquery GSMs, and raw sample blocks for `GSE148465`.
5. Implement per-GSM three-state eligibility and complete-roster aggregation. Completed for all-eligible, explicit mixed-assay exclusion, unresolved, and zero-eligible cases; explicit exclusion is not partial delivery.
6. Resolve and freeze the identity graph. Completed and validated for `GSE148465` with GEO/SRA and SRA/ENA exact-set equality plus a deterministic approved-SRR file and SHA-256.
7. Pass the approved accession set to fetchngs. Completed for `GSE148465` after checksum, manifest, execution-input, and metadata-only expansion gates.
8. Reconcile expected, resolved, and delivered identities and files. Completed for four approved SRRs and four single-end FASTQ files, including bytes, MD5, SHA-256, and gzip integrity.
9. Generate minimal manifests and a machine-derived user Run Summary/README. Completed as the v0.1.0 product surface; only complete formal delivery can report final data ready. The frozen `0.1.0-dev` schema identifier is distinct from product version identity.
10. Consolidate mixed-assay aggregation and multiple-SRR behavior while deferring generalized partial delivery. R1 completes the scientific/product consolidation; Issue #5 completed the bounded multiple-SRR slice.

This document is an implementation route. Steps not marked completed remain unimplemented.

Issue #4 audit corrections add candidate/formal byte verification, observed runtime provenance, typed non-success results, and explicit negative-object records without changing the scientific or identity contracts.

Phase II-A froze and tested the offline one-SRX-to-multiple-SRR slice and maintainer-only metadata boundary. Phase II-B1.3 and B2 subsequently established bounded real GSE18156 metadata and SINGLE-end delivery evidence. The slice's 2–4-run and uniform-layout criteria are not global assay eligibility rules.

R1 does not establish release readiness. R2 supplies strict trace assurance, per-artifact runinfo completeness, mate-level paired-end reconciliation, mixed-layout accounting, and 3+ SRR synthetic evidence without real reads. Release acceptance additionally requires real PE qualification on the exact candidate tree, independent whole-release review, and governance acceptance. Generalized partial delivery and cross-host support are deferred; Doctor and Methods generation are not part of v0.1; polished installation/interaction UX is deferred to a later pre-v1.0 minor.
