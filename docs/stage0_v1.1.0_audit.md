# SOP-GEO-002 v1.1.0 Stage 0 audit

Status: PASS — audit only; no product implementation was changed in Stage 0.

Audit date: 2026-08-29 (America/New_York)

## Repository and identity baseline

| Fact | Observed value |
| --- | --- |
| Repository | `/home/yangeforever/SOP_GEO_Development/SOP-GEO-002` |
| Branch at audit close | `dev/v1.1.0` |
| HEAD | `06a8b11afbc37a0fdea66cc32b3c0ee79e6c80c9` |
| HEAD tree | `efe1ffd53b516c0b79221e9c8323a40642d28ab6` |
| HEAD parent | `284dcc472d68fba4678ca125cd233dd82855001c` |
| Working tree | clean after the Stage 0 report change |
| `origin/main` | same HEAD and tree as above |
| `origin/dev/v1.0.0` | same HEAD and tree as above |
| `origin/dev/v1.1.0` before work | absent; remote query returned no ref |
| formal `v1.0.0` tag | absent locally and on the observed remote refs |
| available formal historical tag | annotated `v0.1.0`, object `f5daf04dba064ae727b17089f0adb79997494021` |

The repository has no competing v1.0.0 source identity: `origin/main`,
`origin/dev/v1.0.0`, and the starting local branch all resolved to the same
commit and tree. The active `VERSION` and README identify that commit as the
v1.0.0 development baseline. No tag was created because tags and releases are
outside this contract.

## v1.0 ownership and lifecycle inventory

The v1.0 implementation has a platform-specific product-owned runtime model:

* `scripts/build_release_bundle.sh` delegates to `python/product_lifecycle.py`.
* Bundle names are `SOP-GEO-002-v1.0.0-linux-x86_64.tar.gz` or
  `SOP-GEO-002-v1.0.0-darwin-arm64.tar.gz`, with a platform in the release
  manifest and archive name.
* `python/product_lifecycle.py` requires platform-specific Conda locks and
  copies R, Python, Java, Conda, GNU coreutils, Nextflow, a Nextflow framework
  JAR, GNU wget task runtime, and fetchngs into the bundle or installed
  product-owned toolchain.
* The installed layout is `$HOME/.local/bin/SOP-GEO-002` plus
  `$HOME/.local/share/SOP-GEO-002/{releases,toolchains,transactions}` and
  `INSTALL_MANIFEST.json`. The active wrapper exports product-owned R/Python/
  Java/Nextflow/Conda paths and `R_LIBS`.
* `uninstall.sh` and the lifecycle module remove manifest-owned release and
  toolchain paths only. The actual user installation path was absent during
  this audit; the existing `$HOME/Lab_Project` was inspected read-only and
  was not changed.

This is the direct Stage 1 migration surface. The existing scientific result
directories and unfinished acquisition roots remain outside the bundle and
must not be touched by the v1.1 lifecycle.

## Fetchngs source and route audit

The previously captured upstream source is at the external evidence path:

`_toolchains/SOP-GEO-002/nextflow-25.10.7_fetchngs-1.12.0_java-21.0.10_conda-26.5.3/evidence/runtime_probe_20260806T182619Z/nxf-home/assets/nf-core/fetchngs`

Its detached source identity is:

* release: `1.12.0`;
* exact commit: `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`;
* source URL: `https://github.com/nf-core/fetchngs.git`;
* tag commit parent: `89a92f9854f880c91bb33a35b457169069d7ae52`;
* license: MIT (`LICENSE`); and
* the existing product dependency record currently carries platform-specific
  full-tree hashes rather than a v1.1 projection hash.

Static review of the original source found:

* `nextflow.config` defaults `download_method = 'ftp'`;
* `workflows/sra/main.nf` can select FTP, Aspera, or sra-tools based on
  metadata and the parameter;
* `modules/local/sra_fastq_ftp` invokes the FTP downloader;
* `modules/local/aspera_cli` and the sra-tools prefetch/fasterq-dump modules
  are present; and
* `bin/sra_ids_to_runinfo.py` uses Python standard-library HTTP/XML APIs for
  metadata and file-fact resolution.

The current GEO-002 runner passes `--download_method ftp`, `-profile conda`,
and a GEO-002 override that disables Nextflow task retries. It currently
copies a cached full fetchngs tree into a runtime root and has no committed
v1.1 projection or GEO-002-owned override that makes the alternate branches
statically unreachable. Stage 2 must close that boundary without changing
the original upstream source unless the contract's patch decision gate is
triggered by a real approved-route execution failure.

## Runtime and R call-chain audit

The current product call chain is:

`SOP-GEO-002` → product lifecycle or installed `bin/SOP-GEO-002` →
`SOP_GEO_002_v1.0.0.R` → `python/resolve_identity.py` and
`python/deliver.py` → `FetchngsRuntimeRunner` → Nextflow/fetchngs.

The v1.0 delivery runner also probes/exports product-owned Java, Conda,
Python, GNU coreutils, Nextflow, and R package versions. It detects GEOquery
and Biobase through environment-provided values rather than implementing the
v1.1 dynamic package install/compatibility policy. The WSL host currently has
Python 3.14.4, R 4.6.1, GNU Wget 1.25.0, and uutils `md5sum`; host Java and
Nextflow are absent from the ordinary PATH. GEOquery 2.80.0 and Biobase 2.72.0
are currently loadable from the host R libraries. These values are evidence of
this host, not v1.1 exact runtime pins.

## Test baseline and responsibility

The corrected baseline probes passed:

* `PYTHONPATH=python python3 tests/test_snapshot_lifecycle.py`;
* `PYTHONPATH=python python3 tests/test_v04_readiness.py`;
* `PYTHONPATH=python python3 tests/test_phase_ii_task_runtime_smoke.py --self-test`;
* the v0.2, v0.3, v0.6, v0.7, delivery, identity, Phase II metadata, R1/R2,
  and GEO offline tests; and
* the GEO offline R tests.

The unqualified direct `for f in tests/test_*.py; python3 "$f"` sweep also
exposed three harness/environment issues, not product regressions: two tests
need `PYTHONPATH=python`, the task-runtime test requires `--self-test` or a
real tool root, and `test_v08_lifecycle.py` simulates Darwin without changing
the host machine value. Stage 1 will replace the v1.0 lifecycle assertions;
Stage 4 will run the v1.1 focused suite using the project fixtures and record
any remaining harness correction with its cause.

## Stage 0 decision

Stage 0 is closed PASS. The v1.1 implementation mapping is:

1. remove platform-specific and product-owned upper-runtime payloads from the
   active bundle and retain manifest-based transactional lifecycle ownership;
2. vendor a small, source-controlled fetchngs 1.12.0 projection plus identity,
   MIT license, policy, inventory, and checksums;
3. add a GEO-002 Nextflow override, exact-set and route gates, and capability
   preflight around host-provided R/Python/Java/Nextflow/wget/MD5 capabilities;
4. implement dynamic declared R package compatibility and `--maintain`; and
5. qualify the exact one archive on WSL, leaving Mac Silicon qualification
   pending.

No scientific, identity, output-schema, route authority, reconciliation,
publication, or no-clobber decision was reopened.
