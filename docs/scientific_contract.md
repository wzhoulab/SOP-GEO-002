# Scientific Contract

The following contract is frozen for SOP-GEO-002.

1. User input is exactly one GSE accession. The system is responsible for complete discovery, object-level admission, identity resolution, download orchestration, recording, and delivery.
2. Admission is evaluated per GSM against four dimensions: RNA assay, bulk, conventional fragmented transcriptome coverage, and short-read sequencing. The allowed eligibility states are exactly `ELIGIBLE`, `NOT_ELIGIBLE`, and `REVIEW_REQUIRED`; absence of exclusion evidence is not positive evidence.
3. GEO supplies the complete GSM roster and sample semantics. SRA supplies SRX identity and SRX–SRR relationships. ENA supplies accession cross-checks and file facts. fetchngs performs execution-time resolution and download; it does not define the expected identity set.
4. Assay eligibility, sequencing layout, identity, and public download availability are separate facts. `SINGLE` and `PAIRED` are valid target layouts and may coexist in one eligible GSE. SRR remains the minimum availability and delivery unit, while physical FASTQ count is tracked separately.
5. The complete relevant GSE/GSM roster is established before approval. A roster with at least one `ELIGIBLE` GSM and no `REVIEW_REQUIRED` GSM may proceed; explicitly `NOT_ELIGIBLE` GSMs remain visible but are excluded before the scientific population freezes. Any `REVIEW_REQUIRED` GSM stops before freeze. A roster with no eligible or unresolved GSM stops as `NO_ELIGIBLE_GSM` / `OUTSIDE_SUPPORTED_ASSAY_SCOPE`, not as a runtime failure.
6. The download engine is a pinned nf-core/fetchngs plus Nextflow combination. GEO-002 does not build a second ENA/SRA download route and does not rewrite fetchngs internal fallback behavior.
7. GEO-002 verifies download execution and delivery facts. It does not reclassify technical or scientific completeness from read content and does not provide downstream fitness-for-analysis quality control.
8. The independent output root is `~/Lab_Project/Public_GEO_RNAseq_FASTQ/<GSE_ID>/`. Directory responsibilities include `00_source/`, `01_metadata/`, `02_fastq/`, `07_reports/`, `08_logs/`, `09_manifest/`, and `README.md`. Machine-readable tables include `workflow_manifest.tsv`, `sample_metadata.tsv`, `accession_manifest.tsv`, `artifact_inventory.tsv`, and `configuration_snapshot.tsv`; every table has a `schema_version`.
9. Multiple SRRs are delivered separately at SRR granularity. The SOP does not automatically merge, rename, decompress and recompress, trim, filter, correct, index, align, or quantify files.
10. The only top-level run states are `SUCCESS`, `STOPPED_FOR_REVIEW`, and `FAILURE`. Eligibility, delivery, and review are separate dimensions and must not create additional top-level states.
11. Scope exclusion is not partial delivery: a `NOT_ELIGIBLE` GSM was never approved or expected. Partial delivery means an eligible, approved, expected GSM/SRX/SRR was not delivered completely. Generalized formal partial delivery is deferred beyond v0.1 and cannot produce `SUCCESS`.
12. Specific interfaces to future BRS, differential-expression, enrichment, or plotting SOPs are deferred. Current delivery is limited to unmodified raw files, identity, provenance, parameters, versions, status, limitations, and machine-readable records.

## Boundary conditions

- `strandedness = UNKNOWN` is not an exclusion reason and must not be represented as unstranded.
- FFPE material may be admitted when its assay identity satisfies the contract.
- Multiple SRXs or multiple SRRs are not conflicts by themselves.
- Missing evidence is not negative evidence.
- `REVIEW_REQUIRED` is a scientific/product review stop, not `FAILURE`; `NOT_ELIGIBLE` is an exclusion, not `FAILURE`.
- Metadata `PASS` is not delivery `SUCCESS`, and partial delivery is never `SUCCESS` in v0.1.
- Explicit exclusions include sc/snRNA-seq, spatial assays, long-read sequencing, small RNA, nascent RNA, repertoire assays, targeted RNA-seq, 3′/5′ tag-counting, and other assays that do not satisfy the four-dimensional contract.
- The R1 reason surface is intentionally small and actionable; the complete future reason-code dictionary and final schema freeze remain deferred.

## Current support and release boundary

The accepted reference environment is WSL2/Linux x86_64 with the pinned Conda, Nextflow, and nf-core/fetchngs toolchain. Cross-host, macOS, and native-Windows support are not established. R2 completes paired-end delivery/accounting implementation with offline/synthetic evidence; release acceptance additionally requires real PE formal qualification on the exact candidate tree. A standalone Doctor and Methods generator are not part of v0.1, and polished installation/interaction UX is deferred to a later pre-v1.0 minor. Exact-tree regression, independent whole-release review, and governance acceptance remain required before any release-readiness decision.
