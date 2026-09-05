# SOP-GEO-002 v1.2.0 Stage 2 revision-scale report

## Status

**Stage 2 COMPLETE; ready for Stage 3.** WSL/Python 3.11 and native macOS
arm64 evidence are recorded for the same runtime code and prior candidate.
The current BENEDICT candidate below contains only the directly related
runtime-checklist schema, declaration-reader, and documentation correction and
was installed and checked in WSL; the Mac real-delivery evidence was not
mechanically rerun for this contract-level delta. This is not a v1.2.0 formal
release. No Stage 3 publication, push,
tag, release, or PR was performed.

This report preserves `validation/revision_scale_python_stage1.md` and does
not rewrite its historical evidence.

## Source and Git identity

- Branch: `work/scale-python311`
- v1.1.0 baseline: `f2da474` (`v1.1.0`)
- Stage 2 implementation commit: `77eb215423e6a1dc12bbeaef2896b9bc32249d54`
- Candidate-layout correction commit: `99548bd0c831d134706ac50d95654a1b31ad9f62`
- Historical candidate source commit: `99548bd0c831d134706ac50d95654a1b31ad9f62`
- Runtime/date-wrapper fix commit: `4fc2492` (controlled PATH puts the
  product-resolved toolchain `date` ahead of `/usr/bin` for Nextflow's frozen
  millisecond trace wrapper)
- Final ENA FTP route-gate fix commit: `af1b262`
- Checklist/date documentation closure commit:
  `880ccd940d362a5664dc2de0cb18d523285a602b`
- BENEDICT checklist schema integration commit:
  `3fd797c656f1303c34c2fd89d1ff65dc75d13263`
- Final candidate source commit:
  `3fd797c656f1303c34c2fd89d1ff65dc75d13263`
- The final report/evidence merge is repository-only and follows that
  candidate source commit; the final Git HEAD is recorded at handoff.
- Working tree after the report commit: expected clean; no remote, tag,
  release, or Stage 3 publication was performed.

The Stage 1 direct worktree changes were carried forward and committed locally
as part of the Stage 2 source history. No reset, clean, stash, or source-tree
rebuild was used.

## Continuation evidence (2026-09-05)

- Task-exclusive runtime: Python 3.11.16, R 4.6.1, GEOquery 2.80.0,
  Biobase 2.72.0, Java 21.0.10, Nextflow 25.10.7, GNU Wget 1.25.0, and
  actual `md5sum`; source preflight returned `PASS`. The preflight evidence is
  `/tmp/sop-geo-002-stage2-preflight-datefix.nXSTlF/runtime_preflight.tsv`.
- The Nextflow task-wrapper failure was diagnosed as `/usr/bin/date +%s%3N`
  emitting an 18-digit nanosecond value. The final controlled PATH resolves
  the task-exclusive toolchain `date` before the system bin. Temporary
  `NXF_DEBUG` trial settings were removed from the net source.
- The final candidate is
  `dist/stage2-candidate-continuation/SOP-GEO-002-v1.2.0.tar.gz`, 199,206
  bytes, SHA-256
  `ae68b21c55c6921a7e561d652cd5fa7f8ead04f2c43f6b9f04b936799acf15ae`;
  its sidecar matched and the archive has 100 members. Installed release
  identity is
  `8a544e3431c550738e89b20cf85942b291ef06cbab4a1163d49cb511bc9455e1`.
- Clean final installation with caller `PYTHONDONTWRITEBYTECODE`,
  `PYTHONPATH`, and `PYTHONHOME` unset returned `INSTALLED` and created zero
  `__pycache__` directories and zero `.pyc` files. Installed `--version`,
  `--doctor`, and `--maintain` passed; maintain's
  `runtime_preflight_status.txt` was `PASS`. The installed command is under
  the isolated evidence root
  `/home/yangeforever/SOP_GEO_Development/_validation/SOP-GEO-002/stage2-continuation-candidate-install-final5.5tigjQ`.
- The formal v1.1.0 archive was verified from the downloaded release asset:
  196,916 bytes, SHA-256
  `ade5bfb7d13ac45296ad170fcfb8729067134fd42e5fbf8a85ecf84ae8b1bb91`.
  In a fresh isolated root, old install returned `INSTALLED` and upgrade from
  the final candidate returned `UPGRADED`; the formal-result and shared-R
  library sentinels were preserved. The final upgrade identity matched the
  final candidate identity above.
- The normal installed command completed real WSL GSE221623 delivery with
  GSM6891913--GSM6891921: 9 eligible GSMs, 9 approved SINGLE SRRs, approved
  set SHA-256
  `0014137746d280520be0909e45fbe5b83812323abb0b05441906a55c55cbb802`,
  9 expected/delivered FASTQ objects, and expected/delivered bytes
  `4949458084`. The formal target is
  `/home/yangeforever/SOP_GEO_Development/_validation/SOP-GEO-002/stage2-continuation-candidate-install-final5.5tigjQ/home/Lab_Project/Public_GEO_RNAseq_FASTQ/GSE221623`.
  Run summary and workflow manifest are `SUCCESS`, delivery completeness is
  `COMPLETE`, all 9 artifact rows are `PUBLISH`, and exact `md5sum -c`
  returned 9 `OK` results. Nextflow recorded 37 succeeded, 0 failed, and 0
  retries.
- Earlier candidates GSE303785 and GSE307723 were retained fail-closed during
  screening when their real metadata/acquisition prerequisites did not pass;
  they were not used as delivery evidence. No candidate/result was patched.

## Mac handback and WSL closure (2026-09-05)

The native Mac handback was received as
`validation/macos_stage2_execution_report.md`, copied byte-identically from
`/home/yangeforever/SOP_GEO_Development/macos_stage2_execution_report.md`.
The separately named `macos-validation-evidence/` directory described by that
report was not present in the WSL workspace at closure; no raw record or FASTQ
was reconstructed from expected values. The following Mac facts are therefore
the report-level handback record, with that evidence-location limitation kept
explicit.

- The Mac-tested archive was the prior candidate
  `ae68b21c55c6921a7e561d652cd5fa7f8ead04f2c43f6b9f04b936799acf15ae`,
  199,206 bytes, portable identity
  `8a544e3431c550738e89b20cf85942b291ef06cbab4a1163d49cb511bc9455e1`,
  source `af1b262`.
- Native host evidence: macOS 15.7.7, Darwin 24.6.0, arm64, Python 3.14.7,
  R 4.6.1, GEOquery 2.80.0, Biobase 2.72.0, Java 26.0.2.1, Nextflow
  26.04.6, GNU Wget 1.25.0, functional `md5sum -c`, and GNU coreutils
  `date` 9.11. Preflight, clean install, local maintenance health and
  projection checks passed; the optional upstream maintenance lookup remained
  `UNAVAILABLE`.
- The normal installed command delivered the selected scope
  `GSM6891915 -> SRX18828946 -> SRR22870355`: one `SINGLE` FASTQ,
  435,383,080 expected/delivered bytes, matching MD5, gzip and reconciliation
  checks, `SUCCESS`/`COMPLETE`, and five Nextflow tasks with attempt 1.
  This is limited to that selected GSM and does not claim a nine-SRR or
  >10 GiB Mac delivery.
- The Mac route negatives stopped both HTTPS and fasp facts with
  `APPROVED_ROUTE_NOT_DIRECT_FTP`; the positive bare `ftp.sra.ebi.ac.uk/...`
  fact passed `DIRECT_FASTQ_FTP`. No Aspera, SRA conversion, supplementary
  fallback or extra SRR was used.

The WSL 3.11 evidence remains the direct nine-SRR GSE221623 result recorded in
the continuation section above: nine approved SINGLE SRRs, nine FASTQs,
4,949,458,084 bytes, all MD5 checks `OK`, `SUCCESS`/`COMPLETE`, and zero
Nextflow retries.

### Source checks

- `4fc24928a6b94a0dad8811a3f55dc42facc542b8` changes only the controlled PATH
  order and removes temporary `NXF_DEBUG` settings. It does not edit a task
  wrapper, trace, or post-run evidence; the actual date is selected from a
  real host/toolchain directory rather than a hard-coded WSL path or shim.
- `af1b262808820fee2fe37ceb773eb93d7a11dd41` changes the metadata route gate
  from only `ftp://` to the canonical `ftp://` or bare `ftp.` prefixes while
  retaining `DIRECT_FASTQ_FTP`. The surrounding approved exact-set,
  expected-artifact, source bytes/checksum, layout and completeness gates are
  unchanged; no alternate acquisition route was introduced.
- `git diff af1b262..3fd797c656f1303c34c2fd89d1ff65dc75d13263 -- python/runtime_preflight.py vendor`
  is empty. The only runtime-code change in the BENEDICT integration is the
  existing `python/deliver.py` loader/expectation adaptation; its consumer
  keys and fixed `host`/`ftp` values are unchanged. The `date +%s%3N`
  requirement moved from a separate row into the Nextflow notes and does not
  claim GNU coreutils as the only possible implementation or invent a numeric
  floor.

The prior closure archive was rebuilt because the checklist/documentation
payload changed. Its direct WSL checks were: sidecar `OK`, 100 tar members and
97 release-manifest members, clean isolated `./SOP-GEO-002 --install`,
installed `--version` identity match, checklist/documentation presence, and
zero extracted/installed `.pyc` or `.pyo` files. The current BENEDICT schema
candidate adds the four-column loader and fixed-expectation adaptation; its
direct checks are recorded below. Neither post-closure candidate is claimed to
have undergone a second Mac delivery; the Mac runtime and FTP results remain
explicitly tied to the prior archive.

## BENEDICT runtime checklist integration (2026-09-05)

The current `config/product_dependencies.tsv` now follows the supplied
BENEDICT README: four columns (`component`, `command`, `min_version`,
`notes`), six required host capabilities, and no bundle identity or fixed
route rows. The existing numeric policies are unchanged: R `4.1`, Python
`3.11`, Java `17`, Nextflow `25.10.7`, and GNU Wget `1.20.1`; MD5 remains
required with an empty numeric minimum. Python epoch milliseconds are retained
in the Python notes, and the confirmed Nextflow task-wrapper
`date +%s%3N` requirement is retained in the Nextflow notes without inventing
a numeric date floor.

`python/deliver.py:load_dependency_records()` now requires exactly the four
columns, rejects missing required cells/commands and duplicate components, and
does not provide an old-format compatibility layer. `load_dependency_expectations()`
still validates the table and returns the same consumer-facing keys; `profile`
remains `host` and `download_method` remains `ftp` as fixed product values.
fetchngs release, commit and projection identity continue to come from
`config/fetchngs_provenance.tsv` and existing projection validation. The
runtime preflight's functional Python epoch, R package, MD5, route and
projection observations remain unchanged, including the historical
`Python-epoch-milliseconds` observation key.

The related delivery dependency map now points epoch-millisecond responsibility
to `Python` and GEO discovery to `R`; no R dependency or fetchngs provenance
file was merged or rewritten.

## Implemented Stage 2 changes

- Product-facing version identity is `1.2.0`, including the R entry point,
  launcher, lifecycle constants, build path, and current tests/docs. Historical
  scientific/result schema versions were not globally replaced.
- `config/product_dependencies.tsv` now uses the four-column BENEDICT
  structure. Numeric lower bounds are recorded for Python, R, Java, Nextflow,
  and GNU Wget; MD5 has an intentionally empty numeric bound because it is
  required but has no numeric version floor in this contract. The frozen
  Nextflow task wrapper's `date +%s%3N` capability is recorded in `notes` with
  no numeric lower bound. R package requirements remain in
  `config/r_dependencies.tsv`.
- `docs/installation_and_runtime.md` documents the checklist and the short
  BENEDICT template: the checklist is a per-SOP runtime input, with host versus
  bundle ownership and no second schema or framework.
- The bundle now exposes the documented top-level `SOP-GEO-002 --install`
  entry point while retaining the installed `bin/SOP-GEO-002` entry point.

### Runtime-minimum rationale

- Python `>=3.11` follows the Stage 1 product gate and the required epoch-
  milliseconds capability.
- R `>=4.1` is the conservative lower bound recorded for the GEOquery route;
  the current host has GEOquery 2.80.0 and its installed DESCRIPTION declares
  `R (>= 4.1.0)`.
- Java `>=17` and Nextflow `>=25.10.7` retain the existing workflow/tool
  decisions. GNU Wget `>=1.20.1` is the recorded conservative host-tool floor.
- The Nextflow task wrapper additionally requires a host `date` command whose
  `date +%s%3N` output is a 13-digit millisecond value. No numeric minimum is
  claimed; GNU coreutils 9.11 is only the implementation observed in the WSL
  and native Mac evidence.

## Interpreter and platform evidence

| Check | Evidence | Result |
|---|---|---|
| Python 3.14 | `/home/yangeforever/miniconda3/bin/python3`, 3.14.4 | PASS |
| Python 3.11.x | `/home/yangeforever/SOP_GEO_Development/_toolchains/SOP-GEO-002/python311/bin/python3.11`, 3.11.16 | PASS |
| R | `/home/yangeforever/miniconda3/bin/Rscript`, R 4.6.1; GEOquery 2.80.0; Biobase 2.72.0 | PASS |
| Java | task-exclusive Java 21.0.10 | PASS |
| Nextflow | task-exclusive Nextflow 25.10.7 | PASS |
| GNU Wget | 1.25.0 | PASS |
| MD5 | `/usr/bin/md5sum`, functional `md5sum -c` probe | PASS |
| Platform | Linux 6.18.33.2-microsoft-standard-WSL2, x86_64 | WSL DETECTED |
| Native Mac arm64 | macOS 15.7.7, arm64, Python 3.14.7; report-level handback | PASS (limited selected-GSM scope) |

The continuation uses the task-exclusive Python 3.11.16 interpreter and does
not infer it from the Python 3.14 host evidence.

The fetchngs vendor projection remains unchanged and passes the existing
validator: release `1.12.0`, commit
`8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`, 58 files, projection SHA-256
`537ac1ffe9c692cb28d079e1a0835b7cbf2dbc9e20b8515c70f93f3a59332bed`.

## Candidate package

The prior continuation candidate remains the direct WSL/Mac runtime-tested
archive and is retained for evidence continuity:

- Runtime-tested archive: `dist/stage2-candidate-continuation/SOP-GEO-002-v1.2.0.tar.gz`
- Runtime-tested size/SHA-256: 199,206 bytes /
  `ae68b21c55c6921a7e561d652cd5fa7f8ead04f2c43f6b9f04b936799acf15ae`
- Runtime-tested portable release identity:
  `8a544e3431c550738e89b20cf85942b291ef06cbab4a1163d49cb511bc9455e1`

The prior closure candidate was rebuilt from local tracked commit
`880ccd940d362a5664dc2de0cb18d523285a602b` because the runtime checklist and
documentation changed:

- Final archive: `dist/stage2-candidate-wsl-closure/SOP-GEO-002-v1.2.0.tar.gz`
- Final size: 199,451 bytes
- Final archive SHA-256: `6e796c4fdf01684ceef62a901df87d63c2fae8c856cdb738b42cbe5af6f12217`
- Final sidecar: `dist/stage2-candidate-wsl-closure/SOP-GEO-002-v1.2.0.tar.gz.sha256`
- Final portable release identity: `469832b8cc7edd4c00601e1966ecba2c3db8f1afd1c19e826388ece09541a140`
- Final tar member count: 100; release-manifest member count: 97

The current BENEDICT-schema candidate was rebuilt from tracked commit
`3fd797c656f1303c34c2fd89d1ff65dc75d13263`:

- Current archive: `dist/stage2-candidate-benedict/SOP-GEO-002-v1.2.0.tar.gz`
- Current size: 199,736 bytes
- Current archive SHA-256: `6fdfb5a1ff0ebdae3596ee9631f48b111da7e1060317380a2d5aaa7b42f93046`
- Current sidecar: `dist/stage2-candidate-benedict/SOP-GEO-002-v1.2.0.tar.gz.sha256`
- Current portable release identity: `d0419410368d04cc6335ff447a8eb0e1b3fd5c95b97ebd3cc141e2a302b67311`
- Current tar member count: 100; release-manifest member count: 97

The archive has a single top-level bundle root, a top-level installer, and no
tests, validation reports, Python bytecode/cache, toolchain, or Conda runtime.
The checklist and installation/runtime documentation are present in
`release/1.2.0/`.

## Installation and lifecycle evidence

Using the runtime-tested continuation candidate extracted to an isolated temporary directory and an
isolated `HOME`:

- `./SOP-GEO-002 --install`: `INSTALLED`
- Installed `--version`: `SOP-GEO-002 1.2.0`, release identity and active
  release both matched the candidate
- Installed `--help`: PASS
- Installed `--doctor`: PASS; no resumable occurrence was present
- Installed `--maintain`: `PASS`, with the task-exclusive existing Nextflow
  cache and runtime preflight status `PASS`.

For the prior closure candidate, a fresh extraction with caller bytecode/Python
path variables unset returned `INSTALLED`; installed `--version` matched
version `1.2.0`, active release and portable identity. The current BENEDICT
candidate received the same clean-install check, then bytecode-disabled direct
loader reads returned six four-column rows and the unchanged `host`/`ftp`
expectations. Its extraction and installed release had zero `.pyc`/`.pyo`
files.

## Verification run

The following closure checks passed after commit `3fd797c`:

- runtime checklist/capability smoke
- product-owned Nextflow parser authority/isolation test
- delivery controller fault-injection and publication-order tests
- v0.3 expected-artifact/reconciliation contract tests
- prior closure candidate sidecar, manifest/member-count, install, version and
  checklist/documentation assertions
- BENEDICT four-column checklist parsing, fixed expectations, current package
  sidecar/manifest, clean installation, and bytecode-disabled declaration reads

The broader continuation suite had already passed on the unchanged runtime
code: portable lifecycle and bundle-root installer tests (7 tests), R3
lifecycle import/layout/no-fallback gates, Stage 6R2 Python launcher tests,
offline delivery contracts (19 cases), Phase II multi-SRR identity/topology/
layout matrix, v0.6 recovery/publication-recovery tests, v0.7 launcher and
interaction tests, and GEO discovery offline tests. The source comparison above
shows no `python/runtime_preflight.py` or `vendor/` change between the
runtime-tested candidate and the current BENEDICT candidate; `python/deliver.py`
contains only the declaration-reader adaptation described above.

Expected warnings from the v0.7 fault-injection cases were observed; the test
process exited successfully.

## Historical pre-continuation gaps (superseded)

The following paragraphs describe the state before the continuation evidence
above and are retained only as an audit trail; they are no longer the current
status.

### WSL real delivery

WSL2 was detected, but the required normal product route cannot be executed in
this host because Java and Nextflow are absent and `/home/yangeforever/.nextflow`
does not exist. Therefore no concrete >8-SRR GSE accession, live GEO/SRA/ENA
metadata set, real-range download, or delivery result is claimed. No fake
artifact or direct helper-only substitute was used.

### v1.1.0 isolated upgrade

No formal `SOP-GEO-002-v1.1.0.tar.gz` archive and sidecar were found in the
workspace or task temporary locations. The source tree was not substituted for
the required old formal bundle, so the isolated old-to-new upgrade is
`NOT_RUN`.

### Native Mac arm64

Not run because the current session is Linux WSL2 x86_64. No Mac result is
inferred from the WSL result.

## Stage 2 closure status

Stage 2 is complete and ready for the separately authorized Stage 3 release
decision. The current BENEDICT candidate is a local v1.2.0 artifact, not a
formal release. Its post-Mac changes are limited to the checklist schema,
declaration-reader/expectation adaptation, documentation, and direct
assertions; the Mac report-level evidence remains explicitly tied to the prior
archive above.
The missing `macos-validation-evidence/` directory is recorded as an evidence
delivery limitation, not silently treated as received raw evidence. No push,
PR, merge, tag, GitHub Release, or v1.1.0 asset modification was performed.
