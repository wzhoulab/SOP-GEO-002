# Scientific Contract

The following contract is frozen for SOP-GEO-002.

1. User input is exactly one GSE accession. The system is responsible for complete discovery, object-level admission, identity resolution, download orchestration, recording, and delivery.
2. Admission is evaluated for each GSM/SRX against four dimensions: bulk, RNA-seq, conventional mRNA or whole-transcriptome coverage, and short-read sequencing. The allowed eligibility states are `ELIGIBLE`, `NOT_ELIGIBLE`, and `REVIEW_REQUIRED`.
3. GEO supplies the complete GSM roster and sample semantics. SRA supplies SRX identity and SRX–SRR relationships. ENA supplies accession cross-checks and file facts. fetchngs performs execution-time resolution and download; it does not define the expected identity set.
4. Assay eligibility and public download availability are recorded separately. SRR is the minimum availability and delivery unit. Localized unavailability is isolated and may result in a formal partial delivery.
5. A mixed-assay GSE is not rejected as a whole. Eligible objects proceed, ineligible objects are excluded, and objects requiring review are isolated. The task stops only when a trustworthy set cannot be established.
6. The download engine is a pinned nf-core/fetchngs plus Nextflow combination. GEO-002 does not build a second ENA/SRA download route and does not rewrite fetchngs internal fallback behavior.
7. GEO-002 verifies download execution and delivery facts. It does not reclassify technical or scientific completeness from read content and does not provide downstream fitness-for-analysis quality control.
8. The independent output root is `~/Lab_Project/Public_GEO_RNAseq_FASTQ/<GSE_ID>/`. Directory responsibilities include `00_source/`, `01_metadata/`, `02_fastq/`, `07_reports/`, `08_logs/`, `09_manifest/`, and `README.md`. Machine-readable tables include `workflow_manifest.tsv`, `sample_metadata.tsv`, `accession_manifest.tsv`, `artifact_inventory.tsv`, and `configuration_snapshot.tsv`; every table has a `schema_version`.
9. Multiple SRRs are delivered separately at SRR granularity. The SOP does not automatically merge, rename, decompress and recompress, trim, filter, correct, index, align, or quantify files.
10. The only top-level run states are `SUCCESS`, `STOPPED_FOR_REVIEW`, and `FAILURE`. Eligibility, delivery, and review are separate dimensions and must not create additional top-level states.
11. All objects satisfying the scientific contract are supported in principle; not yet validated does not mean unsupported. Initial validation will use approximately six to eight small real GSEs together with offline fixtures and fault injection.
12. Specific interfaces to future BRS, differential-expression, enrichment, or plotting SOPs are deferred. Current delivery is limited to unmodified raw files, identity, provenance, parameters, versions, status, limitations, and machine-readable records.

## Boundary conditions

- `strandedness = UNKNOWN` is not an exclusion reason and must not be represented as unstranded.
- FFPE material may be admitted when its assay identity satisfies the contract.
- Multiple SRXs or multiple SRRs are not conflicts by themselves.
- Missing evidence is not negative evidence.
- Explicit exclusions include sc/snRNA-seq, spatial assays, long-read sequencing, small RNA, nascent RNA, repertoire assays, targeted RNA-seq, 3′/5′ tag-counting, and other assays that do not satisfy the four-dimensional contract.
- The complete reason-code dictionary, exact manifest fields, and pinned version values remain implementation-stage decisions.
