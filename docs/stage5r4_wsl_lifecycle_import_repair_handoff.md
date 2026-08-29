# SOP-GEO-002 v1.1.0 Stage 5R4 WSL lifecycle import repair handoff

## Final status

```
WSL LIFECYCLE IMPORT REPAIR: PASS
HERMETIC DOCUMENTED CLEAN INSTALL: PASS
NEW UNIFIED BUNDLE BUILD: PASS
NEW BUNDLE WSL QUALIFICATION: PASS
DATE PORTABILITY: UNCHANGED AND PASS
FETCHNGS PROJECTION IDENTITY: UNCHANGED
FETCHNGS PATCH DECISION GATE: NOT TRIGGERED
MAC PLATFORM PREPARATION: PREVIOUSLY PASS, NOT RERUN
MAC SILICON QUALIFICATION: PENDING RESTART
SOP-GEO-002 v1.1.0 DUAL-PLATFORM QUALIFICATION: PENDING
REPOSITORY CLEANUP: NOT AUTHORIZED
RELEASE: NOT AUTHORIZED
```

This report closes the authorized WSL Stage 5R3/R4 lifecycle import repair.
It does not authorize Mac qualification, repository cleanup, pull request,
merge, tag, release, or asset upload.

Applicable instructions were `/home/yangeforever/SOP_GEO_Development/AGENTS.md`;
no repository-root or deeper `AGENTS.md` applies.

## Entry identity and Stage 5R3 checkpoint

Stage 5R4 began from the clean Stage 5R3 remote checkpoint:

| Item | Value |
|---|---|
| branch | `dev/v1.1.0` |
| Stage 5R4 entry HEAD | `2a8d3e11c7e969689e5af0c6098342dcddc642c2` |
| Stage 5R4 entry tree | `05f9e3b85ecd6be66229ce8bd6e4e1a5c2ce9ea5` |
| Stage 5R4 entry parent | `6c82af14be05c5f599e08dbde484d1a09d925a96` |
| Stage 5R3 commit | `2a8d3e11c7e969689e5af0c6098342dcddc642c2` |
| Stage 5R3 tree | `05f9e3b85ecd6be66229ce8bd6e4e1a5c2ce9ea5` |
| Stage 5R3 remote checkpoint | PASS; `origin/dev/v1.1.0 == local HEAD` |
| Stage 5R4 entry working tree | clean |

Stage 5R3 implemented the minimal fixed-layout bootstrap and added
`tests/test_r3_lifecycle_import.py`. Its complete evidence is in
`docs/stage5r3_lifecycle_import_repair.md`.

## Mac defect and frozen classification

The superseded Mac clean-install candidate failed before staging in a clean
`env -i` invocation with:

```
ModuleNotFoundError: No module named 'runtime_preflight'
```

The bundle-root `lifecycle.py` imported the module before adding the only
product-owned payload directory to `sys.path`. The source module was present
only at `release/1.1.0/python/runtime_preflight.py`; the documented command
did not and must not require `PYTHONPATH`.

The frozen incident classification is:

```
GEO-002 LIFECYCLE/BUNDLE ENTRY DEFECT
MAC PLATFORM DEFECT: NO
DATE PORTABILITY DEFECT: NO
FETCHNGS COMPATIBILITY DEFECT: NO
PATCH DECISION GATE: NOT TRIGGERED
```

The d68 candidate was independently reproduced in a fresh extraction outside
the repository with no `PYTHONPATH`, repository path, or user site packages:

```
env -i HOME=<test-owned-home> TMPDIR=<test-owned-tmp> \
  PATH=/usr/bin:/bin PYTHONNOUSERSITE=1 \
  ./lifecycle.py --bundle-root "$PWD" --install
```

It returned 1 with the recorded `ModuleNotFoundError` and created no active
installation. The old archive was not modified.

## Documented entry and final bootstrap

The primary clean-install command is authoritative in `README.md` (line 67)
and is preserved verbatim:

```
./lifecycle.py --bundle-root "$PWD" --install
```

`python/product_lifecycle.py` now runs a local, non-generic bootstrap before
the `runtime_preflight` import when the entry filename is `lifecycle.py`. It
resolves the entry's own filesystem location, accepts only the documented
`<bundle-root>/release/1.1.0/python` layout or the existing installed
`<install-root>/releases/1.1.0/python` layout, verifies the directory and the
exact readable `runtime_preflight.py`, inserts that exact directory at
`sys.path[0]`, imports the module, and verifies its resolved `__file__`.
It does not use CWD, an environment variable, repository paths, Conda,
host/user site-packages, or a same-name fallback.

The explicit pre-staging failures are:

```
BUNDLE_LAYOUT_INVALID
RUNTIME_PREFLIGHT_MODULE_MISSING
RUNTIME_PREFLIGHT_MODULE_IDENTITY_MISMATCH
```

Each names the expected product-owned path. No second copy of
`runtime_preflight.py`, new launcher, wrapper, module layout, or documented
command was introduced.

## Hermetic archive gates

The final archive was extracted into fresh test-owned temporary roots outside
the repository and exercised with a clean environment containing only
test-owned `HOME`/`TMPDIR`, a controlled `PATH`, `PYTHONNOUSERSITE=1`, and
`PYTHONDONTWRITEBYTECODE=1`. `PYTHONPATH`, `PYTHONHOME`, Conda variables,
repository paths, and user site-packages were absent. The documented command
was run exactly from the extracted bundle root, followed by version,
maintenance, and uninstall checks in an isolated test installation.

The final archive gates passed:

| Gate | Result |
|---|---|
| documented hermetic direct install | PASS |
| imported module origin | PASS; exact extracted `release/1.1.0/python/runtime_preflight.py` |
| repository and repository payload absent from module path | PASS |
| external same-name `runtime_preflight.py` negative | PASS |
| missing payload module negative | PASS; pre-staging failure and no active state |
| missing fixed layout negative | PASS; `BUNDLE_LAYOUT_INVALID` |
| preloaded external module negative | PASS; `RUNTIME_PREFLIGHT_MODULE_IDENTITY_MISMATCH` |
| active launcher and manifest after install | PASS |
| exact archive CLI install/version/maintain/uninstall | PASS |

The exact archive CLI lifecycle evidence was retained at:

```
/tmp/sop-geo-002-r4-archive-lifecycle.6tQ21V
```

Its maintenance report recorded current installation health and current
projection qualification as `PASS`, upstream candidate check as
`UNAVAILABLE` under the explicit no-network test control, and candidate
qualification as `NOT_RUN`. Uninstall removed only the test-owned product
installation and preserved sentinels for shared R-library and formal-result
paths.

## Changed paths

All changes since the Stage 5R3 entry are within the authorized repair and
evidence scope:

| Path | Change |
|---|---|
| `python/product_lifecycle.py` | Fixed bundle-root/installed-layout pre-import bootstrap and exact module identity checks. |
| `tests/test_r3_lifecycle_import.py` | Hermetic archive, origin, external-module, layout, missing-module, and no-partial-state tests. |
| `docs/stage5r3_lifecycle_import_repair.md` | Stage 5R3 audit, reproduction, implementation, and checkpoint evidence. |
| `docs/stage5r4_wsl_lifecycle_import_repair_handoff.md` | This Stage 5R4 qualification and Mac handoff report. |

No fetchngs source, route, approved set, scientific code, result schema,
expected artifact contract, reconciliation, completeness, publication,
no-clobber behavior, date portability implementation, formal result, or
historical report was modified.

## Deterministic unified bundle

The existing formal build entry was used twice from the Stage 5R3 checkpoint:

```
bash scripts/build_release_bundle.sh /tmp/sop-geo-002-r4-bundle-one.Sfjg7M
bash scripts/build_release_bundle.sh /tmp/sop-geo-002-r4-bundle-two.lClGms
```

Both independent outputs compared byte-for-byte equal and both sidecars
verified their own archive. The final candidate is:

| Asset fact | Final value |
|---|---|
| filename | `SOP-GEO-002-v1.1.0.tar.gz` |
| size | `196354` bytes |
| SHA-256 | `2685d1c1b4ebba64b89564c0e232cc0aae53a2885c6e20470ee44eaed89ba6fb` |
| archive members | `107` |
| manifest members | `104` |
| inventory rows | `105` including header |
| `SHA256SUMS` rows | `105` |
| portable release identity | `85acd7807061efc1ba2dce55ecd3f0c1a7df8f10a38fdbc6202eb4f822208f84` |
| sidecar | `SOP-GEO-002-v1.1.0.tar.gz.sha256`, basename-relative |
| deterministic repeat | PASS; same size, SHA, inventory, and release identity |

The archive was read and listed successfully. It contains zero symlinks,
zero hardlinks, zero unsafe path members, zero `.DS_Store` files, and zero
binary payload members. It contains no bundled R/Python/Java/Nextflow/wget
runtime, Conda installation, container image, Nextflow cache, or fetchngs Git
repository. The product continues to use host-provided runtime capabilities.

## fetchngs invariance

The final archive's 58-file fetchngs projection was compared file-by-file with
the superseded d68 candidate. There were zero added, removed, or changed
files. The frozen identity remains:

| Identity | Value |
|---|---|
| version | `1.12.0` |
| upstream commit | `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5` |
| upstream source | `https://github.com/nf-core/fetchngs.git` |
| upstream archive SHA-256 | `cd7e716715917e525366a51df210300e9c8919419f7f3245ea95ad291518e6ab` |
| license | MIT |
| projection files | `58` |
| projection SHA-256 | `1483fda5b5990bbba7aa38ae4d419ad0e594682850ad24b87bca414a7e36307e` |
| projection inventory SHA-256 | `044ebde29f7a25be57ca69f7a8680ad8acc036a1115c4c1a1cc46d123e93bc80` |
| projection byte comparison | PASS; added 0, removed 0, changed 0 |

The route remained fixed FTP/direct FASTQ. No fetchngs patch decision gate was
triggered.

## Full WSL qualification

The final archive, rather than the superseded candidate's evidence, was used
for the following qualification categories:

| Qualification area | Result |
|---|---|
| archive, manifest, inventory, payload, checksum, ownership, and deterministic repeat | PASS |
| hermetic clean install, active launcher, failed-install rollback | PASS |
| v1.0.0 migration, unfinished-acquisition upgrade block, upgrade rollback, exact owned cleanup, uninstall | PASS in isolated lifecycle qualification and lifecycle regression suite |
| external runtime, shared R library, formal results, sentinels, and user-data protection | PASS |
| platform capability preflight and missing-capability negatives | PASS; Java, Nextflow, and GNU wget remain required |
| portable epoch milliseconds | PASS; strict 13-digit resolved-Python probe and failure/isolation checks |
| R dynamic compatibility and offline R checks | PASS |
| `--maintain` current health/projection and separated candidate states | PASS |
| route/fallback negatives, exact approved set, expected artifacts, reconciliation, completeness, publication, and no-clobber | PASS |
| real FTP/direct FASTQ execution | PASS |

The complete focused regression was:

```
PYTHONPATH=python python3 tests/test_phase_ii_task_runtime_smoke.py
PYTHONPATH=python python3 tests/test_phase_ii_metadata_controller.py
PYTHONPATH=python python3 tests/test_phase_ii_multi_srr_offline.py
PYTHONPATH=python python3 tests/test_delivery_controller.py
PYTHONPATH=python python3 tests/test_delivery_offline.py
PYTHONPATH=python python3 tests/test_identity_resolution_offline.py
PYTHONPATH=python python3 tests/test_r1_scope_summary.py
PYTHONPATH=python python3 tests/test_r2_delivery_assurance.py
PYTHONPATH=python python3 tests/test_snapshot_lifecycle.py
PYTHONPATH=python python3 tests/test_v02_population_offline.py
PYTHONPATH=python python3 tests/test_v03_delivery_contract.py
PYTHONPATH=python python3 tests/test_v04_readiness.py
PYTHONPATH=python python3 tests/test_v06_recovery.py
PYTHONPATH=python python3 tests/test_v07_interaction.py
PYTHONPATH=python python3 tests/test_v08_lifecycle.py
PYTHONPATH=python python3 tests/test_r3_lifecycle_import.py
Rscript --vanilla tests/test_geo_discovery_offline.R
Rscript --vanilla tests/test_v07_launcher.R
python3 -m compileall -q python tests
bash -n SOP-GEO-002
bash -n bin/SOP-GEO-002
```

All commands passed. The final archive's direct WSL run was isolated at
`/tmp/sop-geo-002-r4-real-k16ib96t` and used the final archive's own payload
module. Its preflight recorded Python 3.9.5, R 4.6.1, GEOquery 2.80.0,
Biobase 2.72.0, Java 21.0.10, Nextflow 25.10.7, GNU Wget 1.25.0, and the
host MD5 utility. The Python epoch probe passed with a strict 13-digit value;
`Date` was not a required GEO-002 capability, and GEO-002 source/preflight
did not call `date +%s%3N`. Nextflow's own generated task-wrapper telemetry is
external to the bundle and was kept outside the product time authority; the
WSL fixture supplied the already available host command needed by that
external path.

The real approved route run used exactly `SRR9984183`, the local projection,
explicit `--download_method ftp`, and no user profile. All five relevant
tasks completed on attempt 1 with workflow `retriesCount=0`:

```
SRA_IDS_TO_RUNINFO
SRA_RUNINFO_TO_FTP
SRA_FASTQ_FTP
SRA_TO_SAMPLESHEET
MULTIQC_MAPPINGS_CONFIG
```

The ENA direct FASTQ result was `605358` bytes with MD5
`0b512d2dc31685983456bd56fd836544`; gzip integrity, SINGLE layout,
expected files, reconciliation, completeness, and publication gates passed.
Static and negative route checks passed: sra-tools and Aspera were
unreachable for the approved direct-FTP input, remote `nf-core/configs` was
not dynamically loaded, profiles could not override the route, and the
approved set could not expand.

## Superseded candidates and preservation

The following historical assets were not modified or deleted:

| Candidate | Size | SHA-256 | Status/location |
|---|---:|---|---|
| date-portability candidate | `194757` | `742b0e6c2cc3d7ea8e38e93474cf0429be9a7c20f0da8288ecefec0bcd6ea913` | preserved at `/tmp/SOP-GEO-002-v1.1.0.tar.gz` and `/home/yangeforever/SOP_GEO_Development/Mac_Handoff/SOP-GEO-002-v1.1.0` |
| lifecycle-import candidate | `195476` | `d68cc4375cd69cba4b843edc07137d7e13de8a19e4a874cd19e0fc42b94682d5` | `WSL-qualified but superseded after Mac hermetic clean-install failure`; preserved at `/home/yangeforever/SOP_GEO_Development/Mac_Handoff/SOP-GEO-002-v1.1.0-date-portability-repair` |

The old Stage 5 and Stage 5R2 reports remain unchanged.

## New Mac handoff

After final WSL qualification, the final archive and matching sidecar were
copied, without moving or deleting the source, to this repository-external
directory:

```
/home/yangeforever/SOP_GEO_Development/Mac_Handoff/SOP-GEO-002-v1.1.0-lifecycle-import-repair
```

The directory contains exactly:

```
SOP-GEO-002-v1.1.0.tar.gz
SOP-GEO-002-v1.1.0.tar.gz.sha256
```

The destination archive is a regular file of `196354` bytes with SHA-256
`2685d1c1b4ebba64b89564c0e232cc0aae53a2885c6e20470ee44eaed89ba6fb`.
The sidecar uses the archive basename and verifies `OK` from inside the
handoff directory. Archive listing and source/destination byte comparison
also passed.

The WSL distribution is `Ubuntu`; Windows Explorer can open:

```
\\wsl.localhost\Ubuntu\home\yangeforever\SOP_GEO_Development\Mac_Handoff\SOP-GEO-002-v1.1.0-lifecycle-import-repair
```

Mac platform preparation was previously completed and was not rerun on WSL.
The Mac-side capabilities to retain before qualification restart are
Homebrew 6.0.20, Nextflow 26.04.6, GNU Wget 1.25.0, and OpenJDK 26.0.2.1.
GNU date/coreutils is not required. The next Mac action is to fast-forward
to the final remote branch head, use this new handoff, repeat the exact gate
and hermetic documented clean install, and then resume full Mac
qualification. That action is not performed here.

## Git and release boundary

The report is the final normal Stage 5R4 evidence commit on `dev/v1.1.0`.
The checkpoint readback records its exact commit, tree, parent, clean
working tree, and `origin/dev/v1.1.0 == local HEAD`. The archive and sidecar
are outside the repository and are not Git members. No force push, main push,
rebase, PR, merge, tag, release, asset upload, repository cleanup, Mac
operation, formal-result modification, or shared-runtime/package removal was
performed.

Mac platform preparation was previously completed and was not rerun on WSL.
The final release remains unauthorized pending Mac Silicon qualification.
