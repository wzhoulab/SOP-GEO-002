# Download and Delivery

## Scope and status

The v0.1 delivery controller is implemented and validated for `GSE148465`. The unified R entry requires the explicit development safety switch `--execute-download`; without it, the accepted identity-only behavior remains unchanged and cannot start fetchngs.

The formal delivery contains four approved SRRs and four unmodified single-end FASTQ files. This is technical delivery validation, not read-content, scientific-suitability, or downstream-analysis QC.

## Gates

Before fetchngs, the controller validates the canonical LF-delimited approved file, its checksum file, the identity summary count/hash/result, all approved accession-manifest states, and exact set equality. The headerless `.csv` execution input is byte-identical to the approved file and independently hashed.

Pinned fetchngs `1.12.0` first runs with `--skip_fastq_download`. `samplesheet.csv`, `id_mappings.csv`, and the aggregate of all runinfo files must contain the same unique, valid SRR set and must be exactly equal to the frozen approved set. Supersets, subsets, malformed accessions, duplicates, missing fields, or source disagreement stop before download.

The live expansion regression submitted `SRR13055517` and resolved `SRR13055517` through `SRR13055520`; the guard returned `STOPPED_FOR_REVIEW` and no download command was called.

File facts require aligned FTP, MD5, and byte entries. The development limit is 100 GiB and required free space is three times expected compressed bytes plus 20 GiB. These are operational protections, not scientific exclusions.

## Pinned execution

Both stages explicitly use Nextflow `25.10.7`, fetchngs `1.12.0` at `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`, Java `21.0.10`, `-profile conda`, `--download_method ftp`, `--max_memory 12.GB`, and an unset `NXF_SYNTAX_PARSER`. GNU coreutils `9.5` is first on `PATH`; `date +%s%3N` must return 13 digits. `NXF_HOME`, Conda cache, and Nextflow work remain in the retained external work root. The full run uses the identical input and `-resume`.

## Reconciliation and publication

The controller rechecks full-run SRRs, maps each run through fetchngs `run_accession` and explicit `fastq_1`/`fastq_2` fields, preserves fetchngs basenames, and checks existence, containment, non-empty size, ENA bytes, MD5, SHA-256, and gzip integrity. Publication requires approved = preflight-resolved = full-resolved = delivered.

The formal tree separates source evidence, parsed metadata, FASTQ, reports, logs, and manifests. Candidate publication is a same-filesystem rename and refuses an existing formal target. Work and Conda caches are retained outside the formal tree. General partial-delivery publication, generalized locks, installers, and packaging remain deferred.

## Minimal schemas

All TSV outputs use `schema_version = 0.1.0-dev`. `workflow_manifest.tsv` records stage states and totals; `accession_manifest.tsv` keeps identity and delivery dimensions separate; `configuration_snapshot.tsv` is allowlisted; and `artifact_inventory.tsv` records formal artifacts in deterministic path order. The inventory intentionally excludes itself to avoid a self-referential hash contract.

## First live delivery

The approved, preflight-resolved, full-resolved, and delivered sets were the four runs `SRR11523530` through `SRR11523533`. Four FASTQ files totaling `5,450,566,925` bytes passed remote-size, MD5, local SHA-256, and gzip checks. No fetchngs fallback was observed. No SRA, BAM, CRAM, processed-expression, or supplementary file was delivered, and no downstream analysis ran.
