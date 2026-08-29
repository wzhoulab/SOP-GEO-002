# SOP-GEO-002 v1.1.0 Stage 5R5 Nextflow parser compatibility

## Final status

```text
NEXTFLOW 26.04 PARSER COMPATIBILITY REPAIR: PASS
PRODUCT-OWNED LEGACY PARSER SELECTION: PASS
EXTERNAL NXF ENVIRONMENT AUTHORITY: REJECTED
FETCHNGS PROJECTION IDENTITY: UNCHANGED
FETCHNGS PATCH DECISION GATE: NOT TRIGGERED
NEW UNIFIED BUNDLE BUILD: PASS
HERMETIC DOCUMENTED CLEAN INSTALL: PASS
FOCUSED WSL QUALIFICATION: PASS
REAL FTP/DIRECT FASTQ ON WSL: PASS
MAC SILICON QUALIFICATION: PENDING FOCUSED RESTART
REPOSITORY CLEANUP: NOT AUTHORIZED
RELEASE: NOT AUTHORIZED
```

This report closes the authorized Stage 5R5 WSL repair. It does not authorize
Mac qualification, repository cleanup, pull request, merge, tag, release, or
asset upload.

The applicable instruction file was
`/home/yangeforever/SOP_GEO_Development/AGENTS.md`. No repository-root or
deeper `AGENTS.md` applies.

## Entry identity and repair commit

Stage 5R5 started from the required clean remote checkpoint:

| Item | Value |
|---|---|
| branch | `dev/v1.1.0` |
| entry HEAD | `92cab6a0ad7f04b8e8442c7f5d458f01d23bc362` |
| entry tree | `de88e65db0e7a65400e12b842c9a280baa05ef59` |
| entry parent | `2a8d3e11c7e969689e5af0c6098342dcddc642c2` |
| entry remote | `origin/dev/v1.1.0 == entry HEAD` |
| entry working tree | clean |

The implementation and focused tests are in ordinary commit
`7771220442cdc75776720e9f67e69f9b5d2cf842`, whose parent is the entry HEAD.
The final report commit and its remote checkpoint are recorded by the final
repository handoff. No reset, rebase, force push, main push, tag, release, or
PR operation was performed.

## Mac failure and frozen decision

The prior Mac environment was native arm64 macOS 15.7.7 (build 24G720), with
Nextflow 26.04.6 and OpenJDK 26.0.2.1. With the default strict parser v2, the
frozen local fetchngs 1.12.0 configuration failed at `nextflow.config:228`.
The same configuration parsed successfully with `NXF_SYNTAX_PARSER=v1`.
The failure happened before workflow tasks and before FTP acquisition.

The frozen decision was:

```text
NEXTFLOW PLATFORM VERSION DOWNGRADE: NOT AUTHORIZED
FETCHNGS PROJECTION PATCH: NOT AUTHORIZED
PRODUCT-OWNED LEGACY PARSER SELECTION: AUTHORIZED
PATCH DECISION GATE: NOT TRIGGERED
```

## Implementation authority

All actual Nextflow subprocesses continue to use the existing
`python/runtime_preflight.py::controlled_environment()` authority. After the
existing inherited-environment cleanup, it removes inherited `NXF_*` values,
restores only the existing allowed host cache/version values, and then sets:

```text
NXF_SYNTAX_PARSER=v1
```

The product records:

```text
nextflow_syntax_parser: v1
nextflow_syntax_parser_authority: product
nextflow_syntax_parser_reason: fetchngs 1.12.0 compatibility
```

The setting is applied in the final child environment used by both the local
`nextflow config` compatibility probe and the real fetchngs runner. Host/user
values `v2`, `v1`, and `invalid` were each rejected as authority; the final
child value was `v1` in all cases. Other inherited test `NXF_*` values were
removed, while the existing product-allowed `NXF_HOME` remained. No complete
environment was printed and no shell profile was modified.

The new probe executes the exact resolved Nextflow executable against the
local bundled projection. It does not download a workflow, load remote
`nf-core/configs`, install another Nextflow, or modify the projection. A
future absence of legacy-parser support will therefore fail as an explicit
config-probe incompatibility; there is no downgrade or fallback.

## Changed paths

The implementation commit changed only the parser compatibility surface and
its documentation/tests:

| Path | Change |
|---|---|
| `python/runtime_preflight.py` | Product-owned parser selection, final child-environment metadata, and local fetchngs config probe. |
| `python/deliver.py` | Reused the authoritative child environment/probe for host preflight and runner provenance. |
| `tests/test_r5_nextflow_parser.py` | External `NXF_*` rejection, inherited-variable isolation, actual spawn, and probe-failure tests. |
| `tests/test_phase_ii_task_runtime_smoke.py` | Parser value and authority assertions. |
| `README.md` | Product parser requirement and host capability documentation. |
| `docs/toolchain_probe.md` | Preflight/config-probe documentation. |
| `docs/architecture_decisions.md` | Frozen parser compatibility decision. |
| `docs/download_delivery.md` | Parser authority in the existing delivery path. |
| `docs/stage5r5_nextflow_parser_compatibility.md` | This Stage 5R5 evidence report. |

No lifecycle, date implementation, R maintenance implementation, scientific
code, schema, identity authority, approved set, route, retry, reconciliation,
publication, no-clobber, formal result, or fetchngs source file was changed.

## Focused verification

The direct parser tests passed:

```text
PASS: R5 product-owned Nextflow parser authority, isolation, and spawn probe
v1.1 capability and route smoke: PASS
v1.1 metadata controller route tests: PASS
```

The relevant delivery and contract checks also passed:

```text
tests/test_delivery_offline.py                         PASS
tests/test_delivery_controller.py                      PASS
tests/test_r2_delivery_assurance.py                    PASS
tests/test_v03_delivery_contract.py                    PASS
tests/test_v04_readiness.py                             PASS
tests/test_v06_recovery.py                              PASS
tests/test_v07_interaction.py                           PASS
tests/test_phase_ii_multi_srr_offline.py                PASS
tests/test_identity_resolution_offline.py               PASS
tests/test_r1_scope_summary.py                          PASS
tests/test_snapshot_lifecycle.py                        PASS
tests/test_v02_population_offline.py                    PASS
tests/test_v08_lifecycle.py                             PASS
tests/test_geo_discovery_offline.R                      PASS
tests/test_v07_launcher.R                               PASS
python compileall, SOP-GEO-002 shell syntax, launcher syntax PASS
```

These checks cover the parser authority, actual subprocess environment,
preflight, Doctor/maintenance-facing runtime path, route and fallback
negatives, exact-set enforcement, retry evidence, reconciliation,
completeness, publication, and no-clobber contracts. `sra-tools`, Aspera,
remote configuration loading, route override, approved-set expansion, and
download-failure route switching remained closed by the existing static and
negative checks.

The final WSL preflight/config evidence is at
`/tmp/sop-geo-002-r5-real-ftp-pass.XqCi3W/validation/runtime_preflight.tsv`.
It records the resolved WSL capabilities and:

```text
Nextflow-fetchngs-config: PASS
parser=v1; authority=product; reason=fetchngs 1.12.0 compatibility
```

The installed-product exact-archive maintenance evidence was retained at
`/tmp/sop-geo-002-r5-hermetic-install.EuBdbE`. Its current installation health
and current projection qualification were `PASS`; the upstream candidate
check was `UNAVAILABLE` under explicit no-network maintenance control and
candidate qualification was `NOT_RUN`. Doctor, active launcher smoke, and
uninstall passed in test-owned roots. No formal result, user library, shared
cache, or host runtime was changed.

The WSL host fixture required its already-resolved Python 3.9.5 capability's
existing OpenSSL 1.1/libffi library paths and host CA file for the original
fetchngs HTTPS metadata helper. Those are host execution settings only; no
runtime was added to the bundle and no fetchngs code was patched.

## Deterministic unified bundle

The formal build entry was run twice from the implementation source:

```text
bash scripts/build_release_bundle.sh /tmp/sop-geo-002-r5-bundle-one.qvxHFI
bash scripts/build_release_bundle.sh /tmp/sop-geo-002-r5-bundle-two.squ9fe
```

The two archives and sidecars compared byte-for-byte equal. The final exact
bundle gate is:

| Asset fact | Value |
|---|---|
| filename | `SOP-GEO-002-v1.1.0.tar.gz` |
| size | `197382` bytes |
| SHA-256 | `ec01d5b8d6e4389635cdfc0329d51ef451fb778c5e1d26b47000c66ad70561e3` |
| archive members | `107` |
| manifest members | `104` |
| inventory entries | `104` |
| `SHA256SUMS` rows | `105` |
| bundle inventory SHA-256 | `9d5014eae60b7f770dfac4d974383e6f73178dc21a7b6708a9e8f11d7f09553b` |
| portable release identity | `355bfeefc62f8d8bd7ac62a373984c802c4db61f530b2b7d9095d7643ab794a4` |
| unsafe members | `0` |
| symlinks / hardlinks | `0 / 0` |
| `.DS_Store` members | `0` |
| payload hash gate | PASS |
| repeated build byte comparison | PASS |

The sidecar is basename-relative and matches the new archive. Manifest paths
and hashes match the inventory exactly. The archive contains no runtime
binary, Conda environment, coreutils, platform toolchain, Nextflow cache, or
fetchngs Git repository.

## Fetchngs and carried-forward invariance

The new bundle was compared file-by-file with the prior R4 candidate
(`2685d1c1b4ebba64b89564c0e232cc0aae53a2885c6e20470ee44eaed89ba6fb`). Both
archives contain 107 members. The only changed payload members were the
parser-related `runtime_preflight.py`, `deliver.py`, three directly affected
platform documentation files, and derived manifest/checksum records.

The following were byte-identical between the two bundles:

```text
release/1.1.0/python/product_lifecycle.py
release/1.1.0/python/maintenance.py
release/1.1.0/python/validate_phase_ii_metadata.py
release/1.1.0/config/nextflow_override.config
```

The `portable_epoch_millis` function source in the changed preflight member
was identical. The fetchngs projection comparison was:

```text
files: 58 -> 58
added: 0
removed: 0
changed: 0
```

Its frozen identity remains:

| Identity | Value |
|---|---|
| version | `1.12.0` |
| upstream commit | `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5` |
| upstream source | `https://github.com/nf-core/fetchngs.git` |
| license | MIT |
| projection SHA-256 | `1483fda5b5990bbba7aa38ae4d419ad0e594682850ad24b87bca414a7e36307e` |
| projection inventory SHA-256 | `044ebde29f7a25be57ca69f7a8680ad8acc036a1115c4c1a1cc46d123e93bc80` |

The fetchngs patch decision gate was not triggered.

The following prior qualification areas are carried forward explicitly, not
claimed as full new executions:

```text
CARRIED FORWARD BY UNCHANGED SOURCE/MEMBER IDENTITY
```

This applies to the full lifecycle mutation matrix, full date-portability
dynamic matrix, full R missing/compatible/incompatible package matrix, and
unrelated offline/interaction suites. Direct parser, preflight, route,
delivery, reconciliation, publication, no-clobber, lifecycle smoke, and the
listed offline checks were rerun above. The carried-forward conclusion is
based on the byte-identity comparisons and the prior R4 qualification record;
it is not a claim that every prior matrix was rerun in R5.

## Hermetic documented install and WSL FTP

The documented command was run verbatim from a fresh extraction outside the
repository and with a test-owned HOME, installation prefix, active launcher,
controlled PATH, no `PYTHONPATH`, no `PYTHONHOME`, no Conda variables, no user
site packages, and no repository CWD:

```bash
./lifecycle.py --bundle-root "$PWD" --install
```

The final hermetic evidence root was
`/tmp/sop-geo-002-r5-hermetic-final-pass.h8PxW2`:

```text
documented clean install: PASS
installed launcher --version: PASS
installed launcher --help: PASS
runtime_preflight origin: <test-root>/home/.local/share/SOP-GEO-002/releases/1.1.0/python/runtime_preflight.py
uninstall: PASS
```

The installed module was the exact product-owned payload path. The initial
external origin diagnostic created one test-only `__pycache__`; it was removed
only after resolving and validating that exact path inside the same test root,
then uninstall passed. No broad cleanup was performed.

The new bundle's real approved-route WSL run used the existing runner, local
projection, explicit `--download_method ftp`, and exact input `SRR9984183`.
Evidence is isolated at
`/tmp/sop-geo-002-r5-real-ftp-pass.XqCi3W`:

| Result | Value |
|---|---|
| workflow | completed successfully |
| completed tasks | `5` |
| retries | `0` |
| FASTQ | `SRX6725035_SRR9984183.fastq.gz` |
| FASTQ size | `605358` bytes |
| FASTQ MD5 | `0b512d2dc31685983456bd56fd836544` |
| gzip integrity | PASS |
| layout | SINGLE |
| expected files, reconciliation, completeness, publication, no-clobber | PASS |
| route | ENA direct FASTQ FTP only |

The run's capability record contains WSL Python 3.9.5, R 4.6.1,
GEOquery 2.80.0, Biobase 2.72.0, Java 21.0.10, Nextflow 25.10.7, GNU Wget
1.25.0, and host MD5, with parser `v1` recorded as product authority.

## New Mac handoff

The new archive and matching sidecar were copied without moving or deleting
the source to:

```text
/home/yangeforever/SOP_GEO_Development/Mac_Handoff/SOP-GEO-002-v1.1.0-nextflow-parser-compatibility
```

The directory contains exactly:

```text
SOP-GEO-002-v1.1.0.tar.gz
SOP-GEO-002-v1.1.0.tar.gz.sha256
```

The destination archive is a regular file of `197382` bytes with SHA-256
`ec01d5b8d6e4389635cdfc0329d51ef451fb778c5e1d26b47000c66ad70561e3`.
The sidecar verifies `OK` from inside the handoff directory; archive listing
and source/destination byte comparison passed. The old R4 handoff and its
archive remain preserved and were not overwritten.

The WSL distribution is `Ubuntu`; Windows Explorer can open:

```text
\\wsl.localhost\Ubuntu\home\yangeforever\SOP_GEO_Development\Mac_Handoff\SOP-GEO-002-v1.1.0-nextflow-parser-compatibility
```

Mac qualification recovery is pending and must start from this new exact
handoff. The Mac host must provide its previously prepared Java, Nextflow,
and GNU Wget capabilities. WSL did not rerun or alter Mac platform
preparation.

## Not executed and remaining boundary

The following were intentionally not executed in WSL:

```text
Mac repository fast-forward or qualification
Mac platform preparation or tool installation
repository cleanup
PR, merge, tag, GitHub Release, or release asset upload
```

Nextflow 26.04.6 must be requalified on Mac with this exact new archive,
including clean install, parser override negatives, config parse, preflight,
Doctor, `--maintain`, route-focused checks, real FTP, reconciliation,
publication, no-clobber, and the Mac Stage 6 checkpoint. This WSL report does
not substitute for that work.
