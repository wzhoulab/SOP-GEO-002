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

1. Pin and empirically probe exact Nextflow and nf-core/fetchngs versions. Completed for the initial toolchain; see [the toolchain probe](toolchain_probe.md). The observed SRR-set expansion must be guarded by the future control layer.
2. Select one small positive GSE with a clear identity structure.
3. Perform metadata-only discovery. Completed and validated for `GSE148465`.
4. Establish the complete GSM roster. Completed with exact-set equality across raw Series IDs, GEOquery GSMs, and raw sample blocks for `GSE148465`.
5. Implement minimal object-level eligibility. Completed and validated with `GSE148465` and offline fixtures.
6. Resolve and freeze the identity graph. Completed and validated for `GSE148465` with GEO/SRA and SRA/ENA exact-set equality plus a deterministic approved-SRR file and SHA-256.
7. Pass the approved accession set to fetchngs. Completed for `GSE148465` after checksum, manifest, execution-input, and metadata-only expansion gates.
8. Reconcile expected, resolved, and delivered identities and files. Completed for four approved SRRs and four single-end FASTQ files, including bytes, MD5, SHA-256, and gzip integrity.
9. Generate minimal manifests. Completed as the v0.1.0-dev delivery schema and published with the first formal project.
10. Only then expand to mixed assays, multiple SRRs, conflicts, partial delivery, and engineering protection mechanisms.

This document is an implementation route. Steps not marked completed remain unimplemented.

Issue #4 audit corrections add candidate/formal byte verification, observed runtime provenance, typed non-success results, and explicit negative-object records without changing the scientific or identity contracts.

Phase II-A freezes and tests the offline one-SRX-to-multiple-SRR validation slice and a maintainer-only metadata boundary. This does not make the slice's 2–4-run or uniform SE/PE criteria global production eligibility rules. Real-GSE selection and metadata-only live validation remain pending; read download remains unauthorized.
