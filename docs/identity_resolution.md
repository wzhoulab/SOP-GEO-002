# Identity Resolution

## Status and scope

The v0.1 identity graph and frozen approved-SRR set are implemented and validated for `GSE148465`. The unified R entry first runs the accepted GEO discovery module and its exact-set gate, then invokes a Python standard-library resolver for NCBI SRA and ENA metadata.

This stage does not run Nextflow or fetchngs, download sequencing files, reconcile delivered files, or implement the final manifest contract.

Issue #4 consumes this module's frozen file and checksum without changing its identity responsibilities; see [Download and delivery](download_delivery.md).

Issue #5 validates one confirmed SRX with multiple independent SRRs without changing global identity semantics. Its bounded selector and run/file facts remain separate from identity; see [Phase II validation](phase_ii_multi_srr.md).

## Components and versions

- R `4.6.1`: unified entry, GEO discovery, GSM semantics, and assay eligibility.
- GEOquery `2.80.0` / Biobase `2.72.0`: GEO family SOFT retrieval and parsing.
- Python `3.14.4`: metadata HTTP orchestration, XML/TSV parsing, reconciliation, evidence hashing, and approved-set generation.
- Python standard libraries: `urllib.request`, `xml.etree.ElementTree`, `csv`, and `hashlib`.

No component installs dependencies automatically. The component boundary is schema-based rather than language-based: `sample_metadata.tsv` and `metadata_evidence.tsv` connect accepted GEO discovery to identity resolution. R remains the single user-facing entry.

## Official metadata interfaces

### NCBI SRA

For every GSM, the resolver uses NCBI E-utilities over HTTPS:

```text
ESearch db=sra term=<GSM>[All Fields] retmode=json retstart=<offset> retmax=100
EFetch  db=sra id=<UIDs> rettype=full retmode=xml
```

Official endpoint: <https://eutils.ncbi.nlm.nih.gov/entrez/eutils/>

The resolver validates the ESearch `count`, retrieves all pages with deterministic offsets and filenames, and requires the final unique UID count to equal the reported count. Missing pages, changing counts, duplicate UIDs, or incomplete retrieval are technical failures. Each raw ESearch page and EFetch XML response is saved independently.

### ENA

For every observed SRX, the resolver uses the ENA Portal API File Report over HTTPS:

```text
accession=<SRX>
result=read_run
format=tsv
download=false
```

Official endpoint: <https://www.ebi.ac.uk/ena/portal/api/filereport>

Requested fields include run, experiment, sample and study accessions; library strategy/source/selection/layout; instrument platform/model; FASTQ FTP, MD5 and bytes; and public/update dates. The response is metadata only. FASTQ URLs are recorded as file facts and are never opened by this stage.

## Network boundary

- HTTPS is mandatory.
- Each request has a 30-second timeout.
- At most three attempts are made.
- Retries are limited to HTTP 429, HTTP 5xx, timeouts, and connection/URL errors.
- Backoff is bounded to 1, 2, and at most 8 seconds, honoring a numeric `Retry-After` up to 8 seconds.
- NCBI requests are spaced by at least 0.34 seconds without an API key.
- A successful empty response becomes identity `MISSING`; a request, HTTP, XML, or TSV failure becomes top-level `FAILURE` and retains evidence already acquired.

## Evidence and schemas

Every TSV has the frozen machine-contract identifier `schema_version = 0.1.0-dev`. It is distinct from the `0.1.0` product version and does not report release status.

- `source/sra/*.esearch.pageNNNN.json` and `source/sra/*.efetch.xml`: raw NCBI responses, including every deterministic ESearch page.
- `source/ena/*.read_run.tsv`: raw ENA responses.
- `identity_evidence.tsv`: query/URL, retrieval UTC, raw path, HTTP status, response bytes, SHA-256, parsed record/field occurrence, and raw value.
- `identity_edges.tsv`: includes evidence-backed `GSE -> GSM` `HAS_SAMPLE`, `GSM -> SRX`, and `SRX -> SRR` assertions. Each GEO, SRA, or ENA assertion remains a separate row; duplicate evidence is retained even when logical nodes are unique.
- `identity_nodes.tsv`: unique GSE/GSM/SRX/SRR nodes with `CONFIRMED`, `CONFLICT`, or `MISSING` resolution. Supporting sources are derived only from actual evidence-bearing edges, and every conflict/missing node carries a reason code.
- `accession_manifest.tsv`: every resolved, excluded, or withheld path with separate assay, scope disposition, identity, availability, SRR layout, approval, and reason-code dimensions.
- `identity_summary.tsv`: eligibility/identity counts, approved GSM/SRX/SRR counts, layout summary, expected FASTQ count when known, equality gates, runtime versions, approved-set hash, freeze state, top-level result, and reason codes.
- `run_summary.tsv` and `README.md`: deterministic user views of the sample, identity-summary, and accession-manifest facts. Metadata `SUCCESS` still reports `Final data ready: NO`.

Implemented reason codes include the bounded eligibility codes `TARGET_ASSAY_CONFIRMED`, `OUTSIDE_SUPPORTED_ASSAY_SCOPE`, `ELIGIBILITY_EVIDENCE_INCOMPLETE`, `ELIGIBILITY_EVIDENCE_CONFLICT`, `ELIGIBILITY_REVIEW_REQUIRED`, and `NO_ELIGIBLE_GSM`, plus existing identity codes such as `GSM_SRX_EVIDENCE_MISSING`, `GEO_SRA_SRX_SET_MISMATCH`, `SRA_ENA_SRR_SET_MISMATCH`, `ASSAY_NOT_ELIGIBLE`, and `ASSAY_REVIEW_REQUIRED`. This deliberately small set is not an exhaustive assay taxonomy or final reason dictionary.

## Reconciliation

1. The Issue #2 raw-Series/GEOquery/final-GSM exact-set gate remains mandatory.
2. For each GSM, GEO relation SRXs and GSM-query SRA SRXs are independently normalized and compared by exact-set equality.
3. For each SRX, SRA run SRRs and ENA read_run SRRs are independently normalized and compared by exact-set equality.
4. Multiple SRXs per GSM and multiple SRRs per SRX are valid.
5. A mismatched GSM or SRX branch is isolated without union/intersection guessing.
6. SRRs with multiple SRX parents, or SRXs with unexplained multiple GSM parents, are conflicts.
7. The approved population can freeze only after the complete roster contains at least one `ELIGIBLE` GSM and no `REVIEW_REQUIRED` GSM. Within that population, an SRR is approved only when its GSM assay is `ELIGIBLE`, GSM–SRX is confirmed, SRA–ENA SRR sets are confirmed, and no parent/accession conflict exists. Explicitly `NOT_ELIGIBLE` branches remain `SCOPE_EXCLUDED` and auditable.

Source-set comparison (`EQUAL`, `NOT_EQUAL`, or `MISSING`) is stored separately from overall identity resolution. Parent conflicts change identity, approval, and reason codes but do not rewrite an independently established GEO/SRA or SRA/ENA equality fact. Invalid accessions can never produce `EQUAL`.

Availability remains independent. `FILE_FACTS_PRESENT`, `FILE_FACTS_ABSENT`, `UNKNOWN`, or `CONFLICT` never rewrites assay eligibility. Delivery remains an Issue #4 concern.

ENA `library_layout` is propagated as a per-SRR fact. `SINGLE`, `PAIRED`, or a mixed layout roster does not alter GSM assay eligibility; physical FASTQ expectations remain separate from SRR count. Paired-end delivery/accounting hardening is implemented and covered by offline/synthetic R2 evidence; real formal PE qualification remains an exact-candidate release gate.

## Frozen approved set

`approved_srrs.txt` is ASCII, sorted, unique, headerless, one SRR per line, with an LF after every line. `approved_srrs.sha256` records the SHA-256 of those exact bytes. `identity_summary.tsv` records the same hash, count, GSE, schema version, and generation UTC.

If eligibility aggregation stops for unresolved or zero-eligible scope, no approved population is frozen and no approved-set files are emitted. This state cannot authorize reads.

This is a deterministic evidence-backed freeze, not operating-system immutability. Issue #4 must revalidate both checksum and exact set before fetchngs execution.

## GSE148465 live validation

Two complete unified-entry runs produced the same stable identity outputs:

```text
GSM4472051 → SRX8094592 → SRR11523530
GSM4472052 → SRX8094593 → SRR11523531
GSM4472053 → SRX8094594 → SRR11523532
GSM4472054 → SRX8094595 → SRR11523533
```

Every GEO/SRA SRX set and SRA/ENA SRR set was equal. All four SRRs were `CONFIRMED`, had `FILE_FACTS_PRESENT`, and were `APPROVED`. The approved file hash was:

```text
7c64a170b76d7a47c10401c57070999c04655f306d004ae3b37d9bec3a48e2f8
```

The top-level result was `SUCCESS`. No fetchngs/Nextflow process ran, no sequencing or alignment file was created, no processed expression matrix or supplementary file was retrieved, and no FASTQ URL content was accessed.

## Validation and limits

Offline tests cover one-to-one, multi-run, multi-experiment, duplicate evidence, both set-mismatch levels, localized isolation, assay exclusion/review, successful empty query versus network failure, independent availability, empty approved set, both parent-conflict directions, source-derived node provenance, mandatory conflict/missing reason codes, equality/identity separation, complete ESearch pagination, and deterministic approved bytes/hash. Live validation also requires all four evidence-backed GSE–GSM edges.

The identity live test covers one small all-eligible GSE; the R1 mixed-assay aggregation evidence is deterministic/offline rather than broad real-world validation. Delivery and bounded multiple-SRR evidence are documented separately. Broad real-world paired-end validation is not claimed; exact-candidate real PE qualification, independent review, and governance acceptance remain release gates.
