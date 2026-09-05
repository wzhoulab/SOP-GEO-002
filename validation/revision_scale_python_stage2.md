# SOP-GEO-002 v1.2.0 Stage 2 revision-scale report

## Status

**Stage 2 is incomplete and is not a v1.2.0 release.** The local candidate,
its installation path, and the offline regression surface are validated. The
remaining real-interpreter, live-delivery, upgrade, and native-Mac evidence is
recorded as not run where this WSL session cannot provide the required
prerequisite.

This report preserves `validation/revision_scale_python_stage1.md` and does
not rewrite its historical evidence.

## Source and Git identity

- Branch: `work/scale-python311`
- v1.1.0 baseline: `f2da474` (`v1.1.0`)
- Stage 2 implementation commit: `77eb215423e6a1dc12bbeaef2896b9bc32249d54`
- Candidate-layout correction commit: `99548bd0c831d134706ac50d95654a1b31ad9f62`
- Candidate source commit: `99548bd0c831d134706ac50d95654a1b31ad9f62`
- Working tree after the report commit: expected clean; no remote, tag,
  release, or Stage 3 publication was performed.

The Stage 1 direct worktree changes were carried forward and committed locally
as part of the Stage 2 source history. No reset, clean, stash, or source-tree
rebuild was used.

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
| Python 3.11.x | `python3.11` not found in this session | NOT_RUN |
| R | `/home/yangeforever/miniconda3/bin/Rscript`, R 4.6.1; GEOquery 2.80.0; Biobase 2.72.0 | PASS |
| Java | `java` not found | NOT_RUN |
| Nextflow | `nextflow` not found | NOT_RUN |
| GNU Wget | 1.25.0 | PASS |
| MD5 | `md5sum` available, uutils coreutils 0.8.0 | PASS |
| Platform | Linux 6.18.33.2-microsoft-standard-WSL2, x86_64 | WSL DETECTED |
| Native Mac arm64 | Not available in this session | NOT_RUN |

The Python 3.11 requirement was not claimed from Python 3.14 evidence. A real
Python 3.11.x interpreter check remains required.

The fetchngs vendor projection remains unchanged and passes the existing
validator: release `1.12.0`, commit
`8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`, 58 files, projection SHA-256
`537ac1ffe9c692cb28d079e1a0835b7cbf2dbc9e20b8515c70f93f3a59332bed`.

## Candidate package

Built from the candidate source commit with the existing builder:

- Archive: `dist/stage2-candidate/SOP-GEO-002-v1.2.0.tar.gz`
- Size: 198,329 bytes
- Archive SHA-256: `fbd6e82924b70728810449b948125719ec4df6a96580bb3254c3cad9cf5409a3`
- Sidecar: `dist/stage2-candidate/SOP-GEO-002-v1.2.0.tar.gz.sha256`
- Portable release identity: `375022be18e643f77b7fcfa21dbd5ace9d237ffe30d44c948d36681040877014`
- Manifest member count: 97

The archive has a single top-level bundle root, a top-level installer, and no
tests, validation reports, Python bytecode/cache, toolchain, or Conda runtime.
The checklist and installation/runtime documentation are present in
`release/1.2.0/`.

## Installation and lifecycle evidence

Using the actual archive extracted to an isolated temporary directory and an
isolated `HOME`:

- `./SOP-GEO-002 --install`: `INSTALLED`
- Installed `--version`: `SOP-GEO-002 1.2.0`, release identity and active
  release both matched the candidate
- Installed `--help`: PASS
- Installed `--doctor`: PASS; no resumable occurrence was present
- Installed `--maintain`: fail-closed with
  `NXF_HOME_HOST_CACHE_MISSING` because the isolated HOME contained no
  existing approved Nextflow cache. No cache was created.

## Verification run

The following focused checks passed after the final source change:

- runtime checklist/capability smoke
- portable lifecycle and bundle-root installer tests (6 tests)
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

## Required evidence not run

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

## Remaining Stage 2 blockers

To complete Stage 2, rerun the candidate with a real Python 3.11.x interpreter,
an approved Java/Nextflow host and existing Nextflow cache, a concrete real
GSE with more than eight SRRs through the normal installed command, a formal
v1.1.0 archive for isolated upgrade evidence, and a native Mac arm64 session.
Until those records exist, this candidate remains a local Stage 2 artifact and
must not be treated as a formal release.
