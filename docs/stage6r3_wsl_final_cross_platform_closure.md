# SOP-GEO-002 v1.1.0 Stage 6R3 WSL final cross-platform closure

## Final disposition

```text
STAGE 6R1 PASS CLAIM: WITHDRAWN AND PRESERVED AS HISTORY
MAC-LOCAL PYTHON COMMAND COMPATIBILITY REPAIR: PASS
WSL INDEPENDENT BYTE-IDENTICAL REBUILD: PASS
MAC/WSL CANONICAL ARCHIVE IDENTITY: PASS
PLATFORM PYTHON3 AUTHORITY ON BOTH PLATFORMS: PASS
PRODUCT-OWNED PYTHON COMMAND AUTHORITY: PASS
HOST/TEST-OWNED PYTHON AUTHORITY: REJECTED
NEXTFLOW PARSER COMPATIBILITY: PASS
FETCHNGS PROJECTION IDENTITY: UNCHANGED
FETCHNGS PATCH DECISION GATE: NOT TRIGGERED
HERMETIC DOCUMENTED INSTALL ON BOTH PLATFORMS: PASS
REAL FTP WITHOUT QUALIFICATION SHIM ON BOTH PLATFORMS: PASS
MAC SILICON QUALIFICATION: PASS
WSL QUALIFICATION: PASS
SOP-GEO-002 v1.1.0 DUAL-PLATFORM QUALIFICATION: PASS
REPOSITORY CLEANUP: PENDING
RELEASE: NOT AUTHORIZED
```

This is the WSL closure of the already completed Mac Stage 6R2 focused
qualification. No bundle was sent back to Mac and no Mac qualification was
rerun on WSL.

## Instructions and entry identity

The applicable instruction file was:

```text
/home/yangeforever/SOP_GEO_Development/AGENTS.md
```

No repository-root or deeper `AGENTS.md` exists. The WSL repository was
entered clean at the Mac Stage 6R2 checkpoint:

| Item | Value |
|---|---|
| repository | `/home/yangeforever/SOP_GEO_Development/SOP-GEO-002` |
| branch | `dev/v1.1.0` |
| entry HEAD | `6eb46c086d6a62e98c5e2c0ffb86d769d51f70e8` |
| entry tree | `9e710a698f7683044564bf751b0e43a8acf9bbed` |
| entry parent | `7fc10a22406eccccc91b4bc655928bdf1057e71d` |
| `origin/dev/v1.1.0` at entry | equal to entry HEAD |
| working tree at entry | clean |

No formal `v1.0.0` tag exists locally or on the observed remote. The
historical annotated tag is `v0.1.0`, object
`f5daf04dba064ae727b17089f0adb79997494021`. The v1.0 development source
identity remains the one recorded by `docs/stage0_v1.1.0_audit.md`; no tag was
created.

## Preserved Mac repair history

The Stage 6R1 withdrawal is preserved by commit
`cb0f1243eb8c1426e9bec0ef77da0db730781de3`. It records that the original
Mac claim used a qualification-owned Python shim and was invalid.

The Mac Stage 6R2 repair and evidence history is:

| Commit | Role |
|---|---|
| `91d0223de3515002f30aa7d3f94433d3620a29c6` | product-owned Python command compatibility repair |
| `17266cea2e7fb4a888adc419425bfb318885df0d` | Stage 6R2 Mac qualification evidence |
| `3ec8d5f8743aa0c9c45ea3fc3cbf6e859458aabb` | final Stage 6R2 bundle identity |
| `2e88c616b7fd0a1a1b8b50fa35ac06ad2450f139` | Stage 6R2 remote checkpoint |
| `7fc10a22406eccccc91b4bc655928bdf1057e71d` | successful maintenance retry |
| `6eb46c086d6a62e98c5e2c0ffb86d769d51f70e8` | stale checkpoint detail removal |

The complete Mac repair range contains only the expected paths:

```text
docs/stage6_mac_silicon_qualification.md
python/deliver.py
python/runtime_preflight.py
tests/test_stage6r2_python_command.py
```

No fetchngs projection, route configuration, scientific source, schema, or
approved-set authority changed in Stage 6R2.

## Independent WSL deterministic builds

The formal entry was run from two independent fresh sources created with
`git archive HEAD`; the repository worktree was not changed. Each source was
built with:

```bash
bash scripts/build_release_bundle.sh <isolated-output-directory>
```

| Build | Output root | Size | SHA-256 |
|---|---|---:|---|
| WSL-1 | `/tmp/sop-geo-002-stage6r3-canonical-build-one.jRDckH` | `198614` | `85b353f59592ffddd66fc5d9d4134ac661bf22acf053752e1edb7d0f1224bd5a` |
| WSL-2 | `/tmp/sop-geo-002-stage6r3-canonical-build-two.BG9SBl` | `198614` | `85b353f59592ffddd66fc5d9d4134ac661bf22acf053752e1edb7d0f1224bd5a` |

`cmp` of the two archives and sidecars passed. Both match the Mac Stage 6R2
canonical identity:

```text
MAC/WSL INDEPENDENT ARCHIVE BYTE IDENTITY: PASS
filename: SOP-GEO-002-v1.1.0.tar.gz
size: 198614 bytes
sha256: 85b353f59592ffddd66fc5d9d4134ac661bf22acf053752e1edb7d0f1224bd5a
portable release identity: eeea45ed649d5c51b04f54e179145ef4633cada64ae8ca9203cbabef803189ae
archive members: 107
manifest members: 104
```

An initial diagnostic build from the physical WSL worktree was reproducible
but had size `198633` and SHA
`6b060364ac279a0173589a9f4753c9d9bbc50a199c0bb906a7f665667069694a`.
Read-only comparison showed that the two tracked projection metadata files
had WSL filesystem mode `0600` while their Git tree mode is `100644`. The
formal builds therefore used exact tracked bytes and modes from `git archive
HEAD`; no worktree file, source content, or Git identity was changed. This
diagnostic did not produce a candidate asset.

## Exact bundle gate

The WSL gate was run after fresh extraction of the first canonical build at
`/tmp/sop-geo-002-stage6r3-gate.1788057552638264344`.

| Check | Result |
|---|---|
| regular archive and basename-relative sidecar | PASS |
| archive size and SHA-256 | PASS |
| archive member count | `107` |
| manifest/inventory member count | `104` / `104` |
| `SHA256SUMS` rows | `105` |
| manifest, inventory, and payload hashes | PASS |
| portable release identity | `eeea45ed649d5c51b04f54e179145ef4633cada64ae8ca9203cbabef803189ae` |
| unsafe/path-traversal members | `0` |
| symlinks / hardlinks | `0 / 0` |
| `.DS_Store`, Git directories, caches | `0 / 0 / 0` |
| runtime-generated `bin/python` in bundle | `FALSE` |
| fetchngs projection validator | PASS; 58 files |

The bundle contains no Git checkout, cache, Conda, runtime binary, platform
toolchain, or runtime-generated Python launcher. The sidecar is:

```text
85b353f59592ffddd66fc5d9d4134ac661bf22acf053752e1edb7d0f1224bd5a  SOP-GEO-002-v1.1.0.tar.gz
```

## Hermetic install and installed smoke

The exact archive was freshly extracted outside the repository and installed
in `/tmp/sop-geo-002-stage6r3-hermetic.B02sls` using a test-owned HOME and
installation prefix. The documented command was executed verbatim:

```bash
./lifecycle.py --bundle-root "$PWD" --install
```

The environment used `env -i`, controlled `PATH`, test-owned `TMPDIR` and
Nextflow cache, no `PYTHONPATH`, no `PYTHONHOME`, no Conda variables, and no
repository CWD. Install, manifest validation, active launcher creation,
`--version`, `--help`, and zero partial transactions passed. The installed
module path was:

```text
/tmp/sop-geo-002-stage6r3-hermetic.B02sls/home/.local/share/SOP-GEO-002/releases/1.1.0/python/runtime_preflight.py
```

The installed launcher reported release identity `eeea45ed...` and version
`1.1.0`. The installed `--doctor` run was read-only, returned 0, found no
formal target and no resumable occurrence. The installed `--maintain` run
reported:

```text
current_installation_health: PASS
current_projection_qualification: PASS
upstream_candidate_check: PASS (no newer stable release)
candidate_qualification: NOT_NEEDED
```

All maintenance output remained below the test-owned HOME; the active bundle
was not changed.

## Python command authority

The WSL preflight resolved Python 3.9.5 at:

```text
/home/yangeforever/SOP_GEO_Development/_toolchains/SOP-GEO-002/nextflow-25.10.7_fetchngs-1.12.0_java-21.0.10_conda-26.5.3/java-env/pkgs/python-3.9.5-h49503c6_0_cpython/bin/python3.9
```

The real FTP occurrence created this product-owned launcher:

```text
path: /tmp/sop-geo-002-stage6r3-real-ftp.S3Mlk0/validation/bin/python
target: /home/yangeforever/SOP_GEO_Development/_toolchains/SOP-GEO-002/nextflow-25.10.7_fetchngs-1.12.0_java-21.0.10_conda-26.5.3/java-env/pkgs/python-3.9.5-h49503c6_0_cpython/bin/python3.9
mode: 755
sha256: b3de611843470861bf5f5b48dc39b0ce3d65fc2b49f90e35b2e132dd537e18ca
```

`tests/test_stage6r2_python_command.py` passed the no-host, hostile-host,
forwarding, non-zero propagation, missing-target, and foreign-launcher
negative cases. The actual workflow child PATH resolved `python` to the
occurrence launcher and `python3` to the preflight capability. No
qualification-owned Python shim supplied the real workflow.

## Parser, preflight, route, and projection

The installed preflight report was
`/tmp/sop-geo-002-stage6r3-hermetic.B02sls/preflight-report/runtime_preflight.tsv`.
It recorded WSL Linux x86_64, R 4.6.1, Python 3.9.5, Java 21.0.10,
Nextflow 25.10.7, GNU Wget 1.25.0, host MD5, and:

```text
nextflow_syntax_parser: v1
nextflow_syntax_parser_authority: product
nextflow_syntax_parser_reason: fetchngs 1.12.0 compatibility
Nextflow-fetchngs-config: PASS
```

`tests/test_r5_nextflow_parser.py`, `tests/test_phase_ii_task_runtime_smoke.py`,
and `tests/test_phase_ii_metadata_controller.py` passed external `NXF_*`
rejection, final child-environment authority, actual spawn, config parsing,
route isolation, and fallback negatives. The frozen projection identity is:

```text
fetchngs version: 1.12.0
upstream commit: 8ec2d934f9301c818d961b1e4fdf7fc79610bdc5
projection SHA: 1483fda5b5990bbba7aa38ae4d419ad0e594682850ad24b87bca414a7e36307e
projection inventory SHA: 044ebde29f7a25be57ca69f7a8680ad8acc036a1115c4c1a1cc46d123e93bc80
```

The route remained ENA direct FASTQ FTP only. `sra-tools`, `prefetch`,
`fasterq-dump`, and `ascp` were absent from the controlled route PATH;
remote `nf-core/configs` was not loaded, and the override retained FTP and
disabled Conda/container execution. No parser choice altered the approved
SRR set or route.

## WSL real FTP/direct FASTQ

The exact installed release ran with input `SRR9984183` in the isolated root
`/tmp/sop-geo-002-stage6r3-real-ftp.S3Mlk0`.

| Observation | Result |
|---|---|
| workflow tasks | `5/5` completed |
| retries | `0` |
| route | ENA direct FASTQ FTP |
| FASTQ | `SRX6725035_SRR9984183.fastq.gz` |
| size | `605358` bytes |
| MD5 | `0b512d2dc31685983456bd56fd836544` |
| gzip integrity | PASS |
| layout | SINGLE |
| product Python authority | PASS; occurrence launcher |
| parser | `v1`, product authority |
| approved set | exactly `SRR9984183` |

The trace, command, samplesheet, runinfo, and pipeline parameter records were
retained in that isolated root. The focused offline delivery suites rerun on
the final source passed retry, expected-artifact, reconciliation,
completeness, publication ordering, no-clobber, and formal-data-protection
contracts. The real route output was not published into a formal GSE result.

## Focused verification and carry-forward

The following directly affected or necessary regression commands passed:

```text
tests/test_stage6r2_python_command.py
tests/test_r5_nextflow_parser.py
tests/test_phase_ii_task_runtime_smoke.py
tests/test_phase_ii_metadata_controller.py
tests/test_phase_ii_multi_srr_offline.py
tests/test_delivery_controller.py
tests/test_delivery_offline.py
tests/test_r2_delivery_assurance.py
tests/test_v03_delivery_contract.py
tests/test_v04_readiness.py
tests/test_v06_recovery.py
tests/test_v07_interaction.py
tests/test_v08_lifecycle.py
tests/test_v02_population_offline.py
tests/test_identity_resolution_offline.py
tests/test_snapshot_lifecycle.py
tests/test_geo_discovery_offline.R
tests/test_v07_launcher.R
python -m compileall -q python tests
bash -n SOP-GEO-002 bin/SOP-GEO-002 uninstall.sh scripts/build_release_bundle.sh
```

`Rscript` offline tests and Python tests all exited 0. The following were not
rerun because their source and bundle-member identities are unchanged from
the last qualifying evidence:

```text
CARRIED FORWARD BY UNCHANGED SOURCE/MEMBER IDENTITY
```

This applies to the full lifecycle migration/rollback/uninstall/data
protection matrix, date portability matrix, R dynamic compatibility matrix,
and unrelated offline suites. This is not a claim that those full matrices
were rerun in Stage 6R3.

## Cross-platform conclusion and boundaries

Mac Stage 6R2 recorded native arm64 macOS 15.7.7, Nextflow 26.04.6 with the
product-owned legacy parser selection, the same exact archive SHA and
portable release identity, the same fetchngs projection identity, and the
same real FTP artifact bytes and MD5. WSL independently reproduced the
canonical archive bytes and the WSL real FTP artifact.

The Stage 6R2 Python compatibility repair remains the only platform-local
source repair. The WSL build and qualification did not modify source,
projection, route, schema, or product runtime ownership. The patch decision
gate was not triggered.

Not executed in this WSL closure:

```text
Mac platform preparation (previously PASS; not rerun on WSL)
repository cleanup
PR, merge, force push, main push, rebase, tag, release, or asset upload
formal GSE result creation
```

The final evidence commit and its post-commit rebuild are recorded by the
remote checkpoint accompanying this report. Repository cleanup remains
pending and release remains unauthorized.
