# SOP-GEO-002 v1.2.0 Stage 2 revision-scale report

## Status

**The WSL/Python 3.11 continuation evidence for Stage 2 is complete, but this
is not a v1.2.0 formal release.** The final local candidate was installed and
maintained in an isolated HOME, upgraded from the formal v1.1.0 archive, and
used through the normal installed command for a real 9-SRR GSE221623 delivery.
Native macOS arm64 was not available, so no dual-platform qualification is
claimed. No Stage 3 publication, push, tag, release, or PR was performed.

This report preserves `validation/revision_scale_python_stage1.md` and does
not rewrite its historical evidence.

## Source and Git identity

- Branch: `work/scale-python311`
- v1.1.0 baseline: `f2da474` (`v1.1.0`)
- Stage 2 implementation commit: `77eb215423e6a1dc12bbeaef2896b9bc32249d54`
- Candidate-layout correction commit: `99548bd0c831d134706ac50d95654a1b31ad9f62`
- Candidate source commit: `99548bd0c831d134706ac50d95654a1b31ad9f62`
- Runtime/date-wrapper fix commit: `4fc2492` (controlled PATH puts the
  product-resolved toolchain `date` ahead of `/usr/bin` for Nextflow's frozen
  millisecond trace wrapper)
- Final ENA FTP route-gate fix commit: `af1b262`
- Final candidate source HEAD: `af1b262`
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

## Implemented Stage 2 changes

- Product-facing version identity is `1.2.0`, including the R entry point,
  launcher, lifecycle constants, build path, and current tests/docs. Historical
  scientific/result schema versions were not globally replaced.
- `config/product_dependencies.tsv` retains its original five columns and
  appends the sixth `min_version` column. Numeric lower bounds are recorded for
  Python, R, Java, Nextflow, and GNU Wget; MD5 has an intentionally empty
  numeric bound because it is required but has no numeric version floor in this
  contract. R package requirements remain in `config/r_dependencies.tsv`.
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
| Native Mac arm64 | Not available in this session | NOT_RUN |

The continuation uses the task-exclusive Python 3.11.16 interpreter and does
not infer it from the Python 3.14 host evidence.

The fetchngs vendor projection remains unchanged and passes the existing
validator: release `1.12.0`, commit
`8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`, 58 files, projection SHA-256
`537ac1ffe9c692cb28d079e1a0835b7cbf2dbc9e20b8515c70f93f3a59332bed`.

## Candidate package

The historical checkpoint below is retained for continuity; it is superseded
by the final continuation candidate recorded above. The final candidate was
built from local tracked commit `af1b262` with the existing builder:

- Final archive: `dist/stage2-candidate-continuation/SOP-GEO-002-v1.2.0.tar.gz`
- Final size: 199,206 bytes
- Final archive SHA-256: `ae68b21c55c6921a7e561d652cd5fa7f8ead04f2c43f6b9f04b936799acf15ae`
- Final sidecar: `dist/stage2-candidate-continuation/SOP-GEO-002-v1.2.0.tar.gz.sha256`
- Final portable release identity: `8a544e3431c550738e89b20cf85942b291ef06cbab4a1163d49cb511bc9455e1`
- Final manifest member count: 100

The archive has a single top-level bundle root, a top-level installer, and no
tests, validation reports, Python bytecode/cache, toolchain, or Conda runtime.
The checklist and installation/runtime documentation are present in
`release/1.2.0/`.

## Installation and lifecycle evidence

Using the final archive extracted to an isolated temporary directory and an
isolated `HOME`:

- `./SOP-GEO-002 --install`: `INSTALLED`
- Installed `--version`: `SOP-GEO-002 1.2.0`, release identity and active
  release both matched the candidate
- Installed `--help`: PASS
- Installed `--doctor`: PASS; no resumable occurrence was present
- Installed `--maintain`: `PASS`, with the task-exclusive existing Nextflow
  cache and runtime preflight status `PASS`.

## Verification run

The following focused checks passed after the final source change:

- runtime checklist/capability smoke
- portable lifecycle and bundle-root installer tests (7 tests)
- R3 lifecycle import/layout/no-fallback gates
- delivery controller fault-injection and publication-order tests
- Stage 6R2 product-owned Python launcher tests
- offline delivery contracts (19 cases)
- Phase II multi-SRR offline identity/topology/layout matrix
- v0.6 recovery and publication-recovery tests
- v0.7 launcher and interaction tests
- GEO discovery offline tests
- v0.3 delivery contract tests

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

## Remaining Stage 2 limitation

Native macOS arm64 was not available in this session, so the continuation
provides WSL/Python3.11 evidence only. The candidate remains a local Stage 2
artifact and must not be treated as a formal release until the separately
authorized release decision is made.
