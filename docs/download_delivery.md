# Download, Delivery, and Archive Lifecycle

## Scope and status

The v0.6 unified R entry requires the explicit `--execute-download` switch for a new acquisition. It consumes a fresh metadata-only fetchngs preflight before entering the full-run controller. Before acquisition, the controller discovers only configured formal-root immediate child projects, classifies accepted/observation/unfinished/failed/validation/ambiguous evidence, and writes `snapshot_comparison.tsv`. The supported route is public direct FTP FASTQ only; SRA conversion, orphan/technical reads, and arbitrary multi-file structures are unsupported.

An unchanged accepted snapshot is reused as an observation-only success: no fetchngs invocation, no new `snapshot_identity.tsv`, and no replacement of the existing project. A pure supported superset uses additive acquisition for only the delta SRRs. The current full approved SRR and expected-artifact records remain complete authorities; inherited artifacts are requalified in place by reference and are not copied, linked, or re-downloaded. v0.6 adds bounded recovery of one uniquely validated unfinished occurrence, without a mutable latest/current pointer or migration system.

The formal delivery contains four approved SRRs and four unmodified single-end FASTQ files. This is technical delivery validation, not read-content, scientific-suitability, or downstream-analysis QC. In an additive lifecycle run, the complete logical `execution_input.csv` remains retained alongside the byte-identical physical `additive_execution_input.csv` and `additive_execution_input.sha256`; the workflow projection identifies the physical file and hash actually submitted to fetchngs.

## Gates

Before fetchngs, the controller validates the canonical LF-delimited approved file, its checksum file, the identity summary count/hash/result, all approved accession-manifest states, and exact set equality. The headerless `.csv` execution input is byte-identical to the approved file and independently hashed.

Pinned fetchngs `1.12.0` first runs with `--skip_fastq_download`. `samplesheet.csv`, `id_mappings.csv`, and the aggregate of all runinfo files must contain the same unique, valid SRR set and must be exactly equal to the frozen approved set. Supersets, subsets, malformed accessions, duplicates, missing fields, or source disagreement stop before download.

The live expansion regression submitted `SRR13055517` and resolved `SRR13055517` through `SRR13055520`; the guard returned `STOPPED_FOR_REVIEW` and no download command was called.

File facts require aligned FTP, MD5, and byte entries. Expected compressed reads have a hard 10 GiB bound, and required free space remains three times expected compressed bytes plus 20 GiB. These are operational safety and validation bounds, not scientific exclusions.

## Pinned execution

Both stages explicitly use Nextflow `25.10.7`, fetchngs `1.12.0` at `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`, Java `21.0.10`, `-profile conda`, `--download_method ftp`, `--max_memory 12.GB`, and an unset `NXF_SYNTAX_PARSER`. GNU coreutils `9.5` is first on `PATH`; `date +%s%3N` must return 13 digits. `NXF_HOME`, Conda cache, and Nextflow work remain in the retained external work root. A new full run uses the same sanitized runtime preparation as metadata validation, a fresh work directory, the byte-identical approved input, and no `-resume`; a validated v0.6 occurrence resume may use `-resume` only with the recorded stable occurrence roots and unchanged hashes/parameters. The override forces the upstream `error_retry` label to `maxRetries = 0` with attempt-bearing trace evidence.

## Reconciliation and publication

The controller rechecks full-run SRRs, maps each run through fetchngs `run_accession` and explicit `fastq_1`/`fastq_2` fields, and preserves fetchngs basenames. It independently reconciles the source `full-out`, copied candidate files, and post-rename formal files. Every boundary recomputes bytes, MD5, SHA-256, and gzip integrity against frozen full-run facts; PASS values are never inherited across copying.

Candidate manifests cannot claim publication or top-level success. After candidate validation, the WSL/Linux controller calls `renameat2(2)` with `RENAME_NOREPLACE`; this is an atomic no-clobber operation on one filesystem, not a check-then-rename convention. `EEXIST`, `EXDEV`, an unavailable syscall, and other rename failures become explicit technical failures, with no fallback to ordinary rename. The same primitive protects recovery moves, with bounded selection of a new recovery name after a collision. After publication it verifies the formal boundary, reconciles formal FASTQ bytes again, atomically writes final manifests, and finally builds the non-self-referential artifact inventory.

## State and provenance

Top-level states remain `SUCCESS`, `STOPPED_FOR_REVIEW`, and `FAILURE`, with process exits 0, 2, and 1 respectively. Set expansion/subset and delivered-set extra/missing are review stops. Runtime, command, parsing, disk, MD5, byte, gzip, and publication failures are technical failures. Before any non-success exit, the controller writes workflow, accession, and configuration evidence when possible. MD5, byte-size, and gzip failures remain attached to the approved SRR row as `delivery_state=FAILED`, `checksum_verification_state=FAIL`, and an exact reason code; a physically observed failed file is not counted as successfully delivered.

Scope exclusions are not delivery deficits: a `NOT_ELIGIBLE` GSM is retained in the complete roster but cannot be selected or approved. Delivery completeness is independent of top-level status and is recorded hierarchically in `delivery_completeness.tsv` as `NOT_EVALUATED`, `COMPLETE`, `PARTIAL`, `NONE`, or `UNRESOLVED`. Formal `PARTIAL` publishes only complete SRR units; formal `NONE` is metadata-only and requires conclusive absence rather than technical download failure.

Every physical FASTQ is enumerated in deterministic root-relative path order. The root-relative path is its audit identity; basename is used only to match an expected file fact. Expected basenames must be globally unique. If one expected basename matches multiple physical paths, reconciliation records `AMBIGUOUS_FASTQ_BASENAME`, retains every candidate path as a separate negative object, and stops for review without selecting a delivery.

Layout is an explicit SRR fact. SINGLE requires exactly one biological FASTQ with mate state `SINGLE`; PAIRED requires exactly one `R1` and one `R2`, using the pinned fetchngs `<meta.id>_1.fastq.gz` / `<meta.id>_2.fastq.gz` local model. Remote path/basename and local basename remain separate fields. Each mate independently retains remote MD5/bytes, local MD5/bytes/SHA-256, and gzip state. Missing, duplicate, extra, wrong-association, checksum, byte, or gzip faults prevent that SRR from entering the complete-delivered SRR set and therefore prevent formal complete SUCCESS.

Extra objects receive one explicit WITHHELD row per physical path with blank GSM/SRX/eligibility fields rather than fabricated identity. This remains true when the parsed SRR is approved or when several extras parse to the same SRR: the canonical approved row counts only `EXPECTED_OBJECT` records, while every `NEGATIVE_OBJECT` retains its own `negative_object_basename` and `negative_object_relative_path`. A basename contributes `srr_accession` only when exactly one uppercase `SRR[0-9]+` token is present and neither side touches any ASCII letter or digit; underscore, hyphen, and dot are valid separators. Zero, repeated, or multiple tokens keep a blank SRR identity. Approved missing objects retain their accepted identity row.

Before preflight, the controller probes the absolute Nextflow, Java, Conda, Python, GNU date, and R-entry provenance used for execution. Expected and observed versions, executable paths, exit codes, and sanitized evidence are exact-matched and saved. The loaded fetchngs asset must report tag `1.12.0` and full commit `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`. A samplesheet or FASTQ is never sufficient reuse evidence: each new run executes the real preflight and full commands. Incomplete or stale output cannot synthesize exit 0.

## Minimal schemas

The unchanged v0.3 delivery records use `schema_version = 0.3.0-dev`; v0.4 `library_metadata.tsv` and `sample_readiness.tsv` retain their `0.4.0-dev` schema and readiness profile. v0.5 adds only `snapshot_identity.tsv` and `snapshot_comparison.tsv`, both using `0.5.0-dev`. v0.6 extends `workflow_manifest.tsv` with operational occurrence/checkpoint facts. `expected_artifacts.tsv/.sha256` remains the only pre-acquisition expected-object authority; `artifact_reconciliation.tsv` records every expected and observed object; `delivery_completeness.tsv` remains the only completeness authority; and `sample_readiness.tsv` remains the only `BRS_READY` authority. `branch_delivery.tsv`, `accession_manifest.tsv`, `artifact_inventory.tsv`, `run_summary.tsv`, README, configuration probes, and lifecycle projections do not create competing authorities. The existing approved/preflight/full-run exact-set and no-clobber gates are unchanged.

The v0.6 recovery manifest is created before the first full acquisition attempt and atomically rewritten at material checkpoints. Its occurrence identity, frozen selected/identity/approved/expected/physical hashes, attempt history, owned runtime/cache/work roots, terminal/publication facts, and last failure evidence are operational projections. It is mutable only while unfinished; an accepted formal project is not resumed. Resume may use Nextflow `-resume` only after validating the recorded occurrence, hashes, parameters, toolchain and owned roots; metadata-only validation remains without `-resume`.

`configuration_snapshot.tsv` remains a bounded runtime probe record, not an archive snapshot. `snapshot_identity.tsv` contains deterministic scope digests, accepted payload digest, parent relation, formal location, and supporting record references for one accepted v0.5 formal project. `snapshot_comparison.tsv` contains stable required dimension rows plus changed-scope decisions. Retrieval timestamps, path names, and formatting do not change material equivalence; accepted payload identity is based on qualified logical artifact identity, roles, bytes, and content hashes rather than paths or mtimes.

`09_manifest/run_summary.tsv` and the top-level `README.md` are generated from the workflow, accession, identity-summary, sample-metadata, and terminal sample-readiness facts. They report eligibility counts and affected GSMs, approved GSM/SRX/SRR and layout/FASTQ expectations, authorization, actual delivery, integrity/reconciliation/publication states, and separate delivery versus producer-readiness projections. The summary rejects inconsistent machine `SUCCESS`; it does not independently classify eligibility, recalculate an alternative approved set, or recalculate `BRS_READY`.

## First live delivery

The approved, preflight-resolved, full-resolved, and delivered sets were the four runs `SRR11523530` through `SRR11523533`. Four FASTQ files totaling `5,450,566,925` bytes passed remote-size, MD5, local SHA-256, and gzip checks. No fetchngs fallback was observed. No SRA, BAM, CRAM, processed-expression, or supplementary file was delivered, and no downstream analysis ran.

The existing formal `GSE148465` project was subsequently re-audited read-only from its saved full-run samplesheet/runinfo. Actual formal bytes and MD5 were recomputed and compared with source facts and manifests; SHA-256 and gzip integrity were also recomputed. Formal FASTQ size, mtime, and hashes were unchanged during the correction.

The bounded Phase II-B2 delivery used fresh `GSE18156` identity and metadata evidence. Four approved SRRs across two legal two-SRR branches produced four independent SINGLE-end FASTQ files totaling `1,314,923,485` bytes. Approved, execution, metadata, full-run, delivered, artifact-inventory, and branch sets were equal; every remote MD5, local MD5, byte count, SHA-256, and gzip check passed; all trace attempts were one and `retriesCount` was zero. Atomic no-clobber publication completed as `GSE18156`. This is a bounded Issue #5 capability result, not Issue closure or a general partial/mixed-assay delivery claim.

Phase II-A adds a separate maintainer-only metadata validation boundary and policy-neutral run/file-fact summaries; see [Phase II validation](phase_ii_multi_srr.md). That boundary never enters this full download/publication controller and cannot record delivery success.

Both target layouts are scientifically in scope, and mixed SINGLE/PAIRED identity facts are representable. v0.3 publishes complete SRR units and never publishes one PE mate alone. Product version identity does not establish release readiness or cross-host support. Doctor, Methods generation, installer/product-lifecycle work, downstream analysis, and polished final UX remain deferred.
