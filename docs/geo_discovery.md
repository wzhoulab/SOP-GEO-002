# GEO Metadata Discovery

## Status and scope

The v0.1 GEO metadata discovery path is implemented and validated for `GSE148465`. It accepts one GSE, downloads its GEO family SOFT metadata, establishes a complete GSM roster, preserves GSM evidence, and performs a minimum four-dimensional eligibility assessment.

This module remains GEO-metadata-only: it does not query SRA or ENA, resolve SRX–SRR relationships, reconcile an approved set, or download sequencing data. The unified task now passes its accepted outputs to the separate [identity resolution module](identity_resolution.md). The GEO output tables remain a minimum v0.1 discovery schema, not the final manifest contract.

## Runtime and dependencies

The current scientific control-layer language is R. GEOquery retrieves and parses the GEO family SOFT object, while a small local parser preserves raw SOFT sample fields in their original order. The validated versions are:

```text
R        4.6.1
GEOquery 2.80.0
Biobase  2.72.0
```

The script reports missing packages and stops. It never installs R packages automatically. These versions describe the validated discovery environment; they do not freeze the complete future SOP environment.

## Input contract

```bash
Rscript SOP_GEO_002_v0.1.0.R \
  --gse GSE148465 \
  --outdir <explicit-empty-output-directory>
```

- `--gse` is required exactly once.
- Leading and trailing whitespace is removed and case is normalized to uppercase.
- Only one value matching `GSE[0-9]+` is accepted. Missing, multiple, or non-GSE accessions are rejected.
- `--outdir` is required and must be empty or absent.
- The Issue #2 entry point refuses the formal `~/Lab_Project/Public_GEO_RNAseq_FASTQ/` output root.

## Source and completeness contract

Discovery calls `GEOquery::getGEO(..., GSEMatrix = FALSE, AnnotGPL = FALSE)` and therefore uses GEO family SOFT rather than a processed, platform-split series matrix. For GSE148465 the source is:

<https://ftp.ncbi.nlm.nih.gov/geo/series/GSE148nnn/GSE148465/soft/GSE148465_family.soft.gz>

The source file is retained under `source/` in the explicit run directory. Supplementary files and processed expression matrices are not requested.

Three independently derived, deterministically sorted sets must be exactly equal:

1. `!Series_sample_id` values in the raw SOFT;
2. names in the GEOquery `GSMList`;
3. raw SOFT `^SAMPLE` block accessions used for the final roster.

The implementation also rejects malformed GSM accessions or duplicates in any source representation. A mismatch produces `STOPPED_FOR_REVIEW` rather than a false `SUCCESS`; incomplete sample metadata never silently removes a GSM.

## Output

`sample_metadata.tsv` contains one row per GSM with `schema_version`, GSE/GSM identity, title, source, organism, sample type, extracted molecule, library fields, instrument, GPL, the unparsed GEO SRA relation, assessment scope, dimension results, eligibility, stable eligibility reason code, concise explanation, supporting evidence, missing evidence, and conflicting evidence.

`metadata_evidence.tsv` is the lossless long-form sample evidence table. Each raw `!Sample_*` line is a separate row with its GSM, exact field name, within-field occurrence, global record order, and original value. Repeated characteristics and relations are not collapsed in this table.

`discovery_summary.tsv` records retrieval UTC, source URL/file, all three roster counts and pairwise equality checks, duplicate/format checks, eligibility counts, top-level result, reason codes, and actual R/GEOquery/Biobase versions. `run_summary.tsv` and `README.md` project those machine facts for a routine user and never reclassify a GSM.

## Minimum eligibility rules

Each dimension is assessed as `POSITIVE`, `NEGATIVE`, `MISSING`, or `CONFLICT` internally:

1. **Bulk:** positive GSM-level population, cell-line, tissue, cell-count, or cellular-RNA evidence; explicit single-cell, single-nucleus, or spatial evidence is negative.
2. **RNA-seq:** `library_strategy = RNA-Seq` is positive; a different explicit strategy is negative.
3. **Conventional coverage:** transcriptomic source plus cDNA selection plus total RNA/mRNA molecule is positive. Explicit small-RNA, nascent-RNA, targeted, repertoire, or 3′/5′ tag protocols are negative.
4. **Short-read:** a recognized short-read instrument family such as Illumina is positive; PacBio or Oxford Nanopore is negative. An unknown or missing instrument is missing evidence, not negative evidence.

Overall results are limited to:

- `ELIGIBLE`: all four dimensions positive and no conflict;
- `NOT_ELIGIBLE`: explicit object-level negative evidence with no conflict;
- `REVIEW_REQUIRED`: any missing or conflicting necessary evidence.

Conflicts take precedence over a negative classification. `strandedness = UNKNOWN` and FFPE status are not exclusion rules. Series text is stored as context but is never used by the eligibility function; consequently incidental Series discussion of single-cell work cannot override GSM assay facts. Public download availability is not assessed.

## Complete-roster aggregation

- One or more `ELIGIBLE` GSMs with zero `REVIEW_REQUIRED` GSMs may proceed. Any explicit `NOT_ELIGIBLE` GSM remains in metadata and audit output but does not enter the approved population.
- Any `REVIEW_REQUIRED` GSM produces `STOPPED_FOR_REVIEW` before identity resolution or approved-set freeze. It is never silently skipped or converted to another state.
- Zero eligible and zero unresolved GSMs produces `STOPPED_FOR_REVIEW` with `NO_ELIGIBLE_GSM` and `OUTSIDE_SUPPORTED_ASSAY_SCOPE`; this is a scientific/product stop, not technical `FAILURE`.

An explicit scope exclusion occurs before approval and therefore is not partial delivery. Layout is resolved later as an SRR fact and does not participate in this assay classifier.

## Validation evidence

Offline tests cover:

1. conventional bulk RNA-seq → `ELIGIBLE`;
2. explicit sc/snRNA-seq → `NOT_ELIGIBLE`;
3. missing short-read evidence → `REVIEW_REQUIRED`;
4. conflicting bulk and single-cell evidence → `REVIEW_REQUIRED`;
5. unknown strandedness with all four dimensions supported → `ELIGIBLE`;
6. incidental Series single-cell text with GSM-level bulk evidence → `ELIGIBLE`.

The bounded live test retrieved `GSE148465` twice into `/tmp`. Every roster source produced exactly:

```text
GSM4472051
GSM4472052
GSM4472053
GSM4472054
```

All four samples were `ELIGIBLE` with positive bulk, RNA-seq, conventional-coverage, and short-read evidence. The two runs produced identical `sample_metadata.tsv`; only run fields such as retrieval UTC differed. No FASTQ, FQ, SRA, processed series matrix, weighted-count file, or supplementary file was created.

The Series summary says the study results will be integrated with single-cell RNA-seq. This text did not affect the four GSM assessments because their own metadata describes PC9 cell populations, total cellular RNA, TruSeq Stranded Total RNA Ribo-Zero, RNA-Seq, transcriptomic/cDNA libraries, and Illumina HiSeq 2000.

## Limitations

- Eligibility is deliberately minimal and conservative; unfamiliar evidence yields `REVIEW_REQUIRED`.
- R/GEOquery are selected for the current GEO discovery responsibility only.
- GEO SRA relation strings are preserved but not parsed.
- The GEO discovery module does not parse SRX–SRR identity; the separate identity resolver consumes its evidence only after the GSM exact-set gate succeeds.
- No sequencing availability or delivery claim is made.
- Current runtime validation is limited to the accepted WSL2/Linux reference environment. Product version identity alone is not release readiness; exact-candidate qualification, independent review, and governance acceptance remain required.
