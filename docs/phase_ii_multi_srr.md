# Phase II One-SRX-to-Multiple-SRR Validation

## Status and boundary

This document retains the Phase II-A offline contract and metadata-only validation matrix for Issue #5. v0.3 evolves its physical-file comparison into the canonical `expected_artifacts.tsv/.sha256` record; this document remains a metadata/preflight evidence description, not a second expected-artifact authority.

The validation slice is:

```text
one GSE
→ complete GSM roster
→ one or more approved GSM branches
→ exactly one confirmed SRX per approved GSM
→ 2–4 confirmed SRRs per approved SRX
→ one independent approved and file-fact record per SRR
```

This is a bounded validation-case selection rule, not a global identity or assay rule. Branch cardinality is evaluated per approved GSM/SRX rather than across the complete approved set. A GSM with multiple SRXs, an SRX with more than four SRRs, or another otherwise valid topology remains valid production identity. Such a topology is merely outside this Issue's acceptance slice and must not be rewritten as an identity conflict.

## Responsibility boundaries

- Identity facts establish GSE–GSM–SRX–SRR parentage, source-set equality, eligibility, and approval. One SRX to multiple SRRs is valid, every SRR remains independent, and no first run is selected.
- Run/file facts independently summarize library layout, expected physical FASTQ count, expected compressed bytes, basenames, MD5 values, and availability for each SRR. They do not redefine identity or assay eligibility.
- The Phase II selector evaluates whether confirmed identity facts and run/file facts fit this bounded matrix. Out-of-slice facts produce `STOPPED_FOR_REVIEW`, not an identity conflict.
- fetchngs metadata is execution-time resolution evidence. It must be exact-set equal to the frozen approved SRR set and cannot add, remove, merge, or define approved runs.

## Generic topology facts

The run/file summarizer is policy-neutral. For each SRR it reports observed layout values, physical-file fact count, total expected bytes, basenames, MD5 values, and whether the source facts are complete. It does not impose a 2–4 SRR limit, reject multi-SRX identities, or globally require one file for SE and two for PE.

Physical FASTQs remain identified by normalized paths relative to a controlled root. Basename is only an expected matching key. No SRR files are merged or renamed.

## Phase II-A acceptance matrix

An accepted offline or metadata-only case has one or more complete approved GSM branches. Each approved GSM has exactly one confirmed SRX, and each such SRX has 2–4 unique approved SRRs. One SRX cannot be shared by multiple GSMs. The complete approved set contains every branch, has at most eight globally unique SRRs, is exact-set equal to the run/file summaries, and uses one uniform observed layout.

- Uniform SE fixture: one expected FASTQ fact per approved SRR.
- Uniform PE fixture: two expected mate facts per approved SRR.
- The workflow SRR count, expected physical-file count, expected bytes, delivered-file count, and delivered bytes retain separate meanings.
- Differing source order must normalize to identical approved bytes and SHA-256.
- Missing sibling, unexpected expansion, duplicate run metadata, missing PE mate, mixed layout, ambiguous basename, extra physical file, checksum mismatch, byte mismatch, or gzip failure cannot produce validation PASS.
- Mixed-assay validation, non-approved GSE branches, generalized partial delivery, and hand omission of a legitimate branch are outside this bounded Issue #5 validation slice. Under the later R1 global scientific contract, explicitly `NOT_ELIGIBLE` GSMs may coexist with eligible GSMs and remain auditable without becoming approved or partial delivery; that does not broaden this historical slice.

SE=1 and PE=2 are acceptance conditions for this validation matrix only. A different valid public-data representation is outside this slice and is not globally declared unsupported.

## State semantics

Phase II metadata validation uses only:

```text
PASS
STOPPED_FOR_REVIEW
FAILURE
```

- `PASS` means the frozen approved set, all fetchngs metadata identity sources, and the bounded topology/file-fact matrix agree.
- `STOPPED_FOR_REVIEW` means the metadata are validly obtained but the set or validation-slice contract is not satisfied.
- `FAILURE` means a technical command, parsing, schema, checksum, or write failure.

These are validation states, not delivery top-level results. Metadata-only records must contain `download_authorized=FALSE`; they must not write `top_level_result=SUCCESS`, delivery SUCCESS, or a formal project.

## Maintainer-only metadata boundary

The maintainer-only driver accepts frozen identity outputs and invokes only a pinned fetchngs preflight containing `--skip_fastq_download`. The validation root must not exist and is atomically created before any probe or command; an existing root is a technical failure and stale outputs are never reused. The download runner is structurally separate and must remain at zero calls for every PASS, review-stop, and failure path.

Before preflight, the driver uses saved evidence records to locate every ENA raw response and verifies the recorded response SHA-256. Both the identity root and each raw-response candidate are resolved with strict filesystem semantics; the resolved candidate must remain below the resolved identity root. Absolute paths, lexical `..` traversal, missing targets, and in-root symlinks that resolve outside are technical failures. The driver reads compatible records from `metadata_evidence.tsv` and the existing identity-retrieval ledger `identity_evidence.tsv`; the latter is necessary because the accepted GEO `metadata_evidence.tsv` schema remains a lossless GSM field ledger and must not be rewritten. It parses `run_accession`, `experiment_accession`, `library_layout`, `fastq_ftp`, `fastq_md5`, and `fastq_bytes` into an independent source-fact collection. These fields are not written back into identity summaries and do not become identity authority.

After preflight, each ENA physical fact is compared with the corresponding fetchngs fact by SRR, layout, canonical remote path, remote basename, MD5, bytes, and per-SRR cardinality. URL schemes are ignored for comparison, the host is lower-cased, and repeated path separators are normalized; the host and complete path remain significant. `source_remote_path`, `source_remote_basename`, `fetchngs_remote_path`, and `fetchngs_remote_basename` describe remote identity. `fetchngs_local_basename` separately preserves the deterministic name used by later delivery reconciliation. A legitimate local name such as `SRX1_SRR1.fastq.gz` need not equal remote `SRR1.fastq.gz`; it must instead be non-empty and globally unique. Extra, missing, cardinality, remote identity, layout, MD5, byte, or invalid local-name evidence stops validation.

In metadata-only mode, fetchngs intentionally leaves the remote FTP values in the samplesheet `fastq_1`/`fastq_2` columns because the download branch is skipped. The validator recovers the separate future local basename from the pinned fetchngs `meta.id` rule (`<experiment_accession>_<run_accession>`, with layout-specific mate suffixes), but only when the row supplies a valid experiment/run identity and a complete matching remote source list. It never substitutes the remote basename for that local-name fact.

For aggregate runinfo identity, every individual fetchngs artifact must be non-empty, well-formed, free of duplicate run rows, accession-named for its submitted context, and exact-set equal to the complete SRX branch established by the samplesheet. Only after each artifact passes independently is a deterministic union formed. When multiple submitted SRRs belong to one SRX, valid artifacts may contain the same complete sibling-run set; overlap is not a conflict. The samplesheet, `id_mappings`, and aggregate union must still be exact-set equal, so sibling artifacts cannot repair one another's omissions.

`metadata_validation_summary.tsv` stores the validation state, authorization boundary, and validated GSM/SRX/branch counts; `metadata_resolution.tsv` retains one explicit MATCHED/MISSING/EXTRA run row; `source_file_fact_evidence.tsv` records checked ENA response paths and hashes; `expected_artifacts.tsv/.sha256` retains the reconciled physical expectations and the frozen execution facts; `run_topology_validation.tsv` stores independent per-SRR summaries; `phase_ii_branch_validation.tsv` records each approved GSM/SRX branch, its sorted SRRs, layout, file count, bytes, state, and reasons; and `topology_audit.tsv` joins canonical identity references to both fact sources. These are validation and audit views, not identity summaries or delivery manifests.

Production probing reuses the accepted Issue #4 observed-versus-expected runtime contract, including exact executable paths, the R stack supplied by the unified entry, fetchngs tag `1.12.0`, and asset commit `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`. The command manifest preserves the byte-identical input hash, validation-root identity, timestamps, exit code, and explicit isolated work, trace, report, timeline, and DAG paths.

The probe environment and workflow environment are deliberately different. Runtime probing retains the complete pinned `java-env/bin` first on `PATH` so that Nextflow, Java, Conda, Python, GNU date, and the R-stack handoff are exact-matched. One production runner helper prepares the workflow environment used by both the metadata command and the synthetic smoke. It creates `host-runtime-bin/` inside the fresh validation root with only verified symlinks for `java`, `conda`, and `date`; the complete tool-root bin directory is removed from workflow `PATH`. Because the pinned Conda entrypoint itself uses `#!/usr/bin/env python`, a separate validation-root `conda-launcher-bin/` exposes only the Python executable returned by the successful runtime probe. This Conda launcher interpreter shim is not a wrapper or task Python and remains behind `host-runtime-bin/`. The workflow boundary also removes the inherited active-environment identity and stack (`CONDA_PREFIX`, its exact `bin` and `condabin` PATH entries, `CONDA_DEFAULT_ENV`, `CONDA_PROMPT_MODIFIER`, `CONDA_SHLVL`, and numbered `CONDA_PREFIX_n` entries) while retaining launcher and cache configuration such as `CONDA_EXE`, `CONDARC`, and `NXF_CONDA_CACHEDIR`. Native process activation must prepend the target environment ahead of the shim before the task body runs, and task acceptance compares interpreter paths rather than versions alone. Probe PASS alone is not task-runtime PASS.

Each metadata validation root also contains a deterministic `phase_ii_metadata_override.config`. For the fully qualified `NFCORE_FETCHNGS:SRA:SRA_IDS_TO_RUNINFO` process it sets `errorStrategy = 'finish'` and `maxRetries = 0`, and it requests the trace `attempt` field. The config is passed as a Nextflow top-level `-c` option before `run`; it does not change the upstream Conda directive or cached asset. B1.1b established that Nextflow places `beforeScript` before its generated process Conda activation, so that hook is not a valid observation point for active task-Python assertions. B1.1c therefore places `PATH`, Conda-state, interpreter-path, Python 3.9.5, and `cgi` observations in the synthetic task body after native activation. The mandatory synthetic smoke passed with the target environment first on `PATH` and explicitly rejects the launcher shim as a task fallback. Production and smoke use the same runner preparation, override-generation, and sanitized execution helper. This proves production-path mechanism parity, not a real fetchngs metadata-task or GSE validation PASS.

The post-run trace is a required execution fact. Every approved SRR must have exactly one `SRA_IDS_TO_RUNINFO` row with explicit `attempt=1`, `status=COMPLETED`, a positive executable classification, and explicit exit zero. Missing, blank, malformed, cached, non-completed, nonzero, duplicate, or retry evidence cannot produce metadata-validation PASS. In the full trace, an operator row is accepted only through the positive `native_id=-` and `exit=-` signature and still requires attempt one and COMPLETED. Every recorded `retriesCount` must be zero. The failed B1 root `20260806T183317Z` and its forensic root `20260806T184516Z` remain frozen evidence of the earlier host-Python PATH leak and upstream retry behavior.

The boundary ends after exact-set reconciliation and run/file-fact validation. It cannot publish, copy FASTQs, invoke the full-run controller, or create a formal delivery tree.

## Live-download gate

Live download is not authorized by Phase II-A. A later request must identify the selected GSE, complete approved SRR set and hash, expected FASTQ count and bytes, explicit candidate/work/formal paths, and the one unresolved read-level question. Limits remain eight SRRs, sixteen expected FASTQs, and 10 GiB expected compressed reads. Fresh metadata validation must immediately precede any separately authorized execution.

Phase II-B2 exercised that later, explicitly authorized boundary for the bounded `GSE18156` slice. The production delivery controller required the fresh metadata summary to remain `PASS` with `download_authorized=FALSE`, exact approved/execution/resolved equality, complete MATCH file facts, passing branches, four FASTQs, `1,314,923,485` expected bytes, the 10 GiB limit, the disk gate, and an absent formal target before applying the single-run authorization. The full run used native process activation through the shared sanitized runtime, no `-resume`, and zero task retry. Each SRR remained an independent FASTQ and both GSM/SRX branches reconciled before atomic publication. This bounded success does not change the default authorization state or establish generalized mixed/partial delivery.

## Stop conditions

For the bounded Issue #5 validation selector, stop without download when the candidate does not fit the uniform eligible-assay slice, has an unisolatable multi-SRX sample, has mixed layout, GEO/SRA/ENA disagreement, incomplete file facts, an unfrozen approved set, unexpected fetchngs expansion/subset, a missing required mate for this matrix, generalized partial-delivery requirements, or size/cardinality beyond the Issue gate. These slice stops are not global declarations that explicit scope exclusions or mixed layouts are assay conflicts. Any risk of touching the accepted `GSE148465` formal project or retained work also stops the task.
