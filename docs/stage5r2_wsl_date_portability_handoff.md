# SOP-GEO-002 v1.1.0 Stage 5R-2 WSL date-portability handoff

## Final status

```
WSL DATE PORTABILITY REPAIR: PASS
NEW UNIFIED BUNDLE BUILD: PASS
NEW BUNDLE WSL QUALIFICATION: PASS
FETCHNGS PROJECTION IDENTITY: UNCHANGED
FETCHNGS PATCH DECISION GATE: NOT TRIGGERED
MAC PLATFORM PREPARATION REQUIRED: Java, Nextflow, GNU wget
GNU DATE/COREUTILS REQUIRED ON MAC: NO
MAC SILICON QUALIFICATION: PENDING RESTART
SOP-GEO-002 v1.1.0 DUAL-PLATFORM QUALIFICATION: PENDING
RELEASE: NOT AUTHORIZED
```

This report closes the authorized WSL date-portability repair only. The old
Stage 5 report and old candidate remain unchanged. No pull request, merge,
tag, GitHub Release, or release-asset publication was performed.

## Repository and repair checkpoints

The repair started from the required clean identity:

| Item | Value |
|---|---|
| pre-repair branch | `dev/v1.1.0` |
| pre-repair HEAD | `68140603e7129d6d8e1e71e00e303463fd59f445` |
| pre-repair tree | `cb9be5657ffe0272d896ae46de9792d63123e7af` |
| pre-repair remote | `origin/dev/v1.1.0` equal to local HEAD |
| pre-repair working tree | clean |

Each checkpoint was a normal commit on `dev/v1.1.0`, followed by a real
`git ls-remote` readback proving `origin/dev/v1.1.0 == local HEAD`:

| Repair checkpoint | Commit | Tree | Parent | Remote checkpoint |
|---|---|---|---|---|
| Stage 5R-0 audit | `83261308ad47af78f0c7510fe48e34f8f5386148` | `38c25ba0ab494b11d5702cf09bdda35e39a77b3c` | `68140603e7129d6d8e1e71e00e303463fd59f445` | PASS |
| Stage 5R-1 implementation | `e006c7be5b383e2752d3063ee64202ee9255fc45` | `129dc91494ff98f9ef199392efd7bbd66acda199` | `83261308ad47af78f0c7510fe48e34f8f5386148` | PASS |
| Stage 5R-1 controller follow-up | `0090164f1dc9ed615e69553c77cc6b720f47711b` | `ac4c44c484e03a52845344cf023960cea01eef18` | `e006c7be5b383e2752d3063ee64202ee9255fc45` | PASS |

The final report commit is the next normal commit on the same branch. The
final branch, HEAD, tree, remote equality, and clean working tree are recorded
after that commit below.

## Date audit and implementation

The R0 audit covered shell, R, Python, Nextflow-facing configuration,
installer/lifecycle, maintenance, logs, manifests, tests, and bundle build
inputs. The active GNU-specific GEO-002 assumption was the `date +%s%3N`
preflight/dependency probe. Formal Python and lifecycle millisecond paths now
use one resolved host Python executable and the standard-library expression:

```
import time; print(time.time_ns() // 1_000_000)
```

The helper runs with `-E -S`, removes `PYTHONPATH`, `PYTHONHOME`, and
`PYTHONUSERBASE`, disables user site packages, requires one line of exactly 13
decimal digits, and propagates execution or output failures. Lifecycle
transaction timestamps call the same helper through `sys.executable`. The
duplicated formal controller preflight enforces the same
`Python-epoch-milliseconds` capability and error code.

`Date` and `date +%s%3N` were removed from the active GEO-002 capability table,
required capability set, controlled PATH ordering, and dependency declarations.
No GEO-002 source or bundle payload calls the GNU-specific date form. Java,
Nextflow, GNU Wget, MD5, Rscript, R packages, route, and projection checks
remain active. The date call generated internally by Nextflow's task wrapper is
not part of the bundle and was not modified; the WSL real-run fixture supplied
the pre-existing external compatible host command for that Nextflow telemetry
path. No date binary, wrapper, or coreutils payload is in the new bundle, and
Mac does not require GNU date/coreutils.

## Changed paths

| Path | Repair change |
|---|---|
| `python/runtime_preflight.py` | Resolved-Python epoch-millisecond helper/probe; Date capability removed. |
| `python/product_lifecycle.py` | Lifecycle transaction time reuses the portable helper. |
| `python/deliver.py` | Formal controller requires the portable epoch capability. |
| `config/product_dependencies.tsv` | Python epoch capability replaces the Date probe. |
| `config/delivery_dependencies.tsv` | Active capability responsibility updated. |
| `tests/test_phase_ii_task_runtime_smoke.py` | Strict value, failure, isolation, no-Date, and retained-capability checks. |
| `README.md`, `SOP-GEO-002`, `docs/toolchain_probe.md` | Platform/preflight documentation updated. |
| `docs/stage5r0_date_portability_audit.md` | R0 audit evidence. |
| `docs/stage5r1_date_portability_implementation.md` | R1 implementation evidence. |
| `docs/stage5r1_date_portability_followup.md` | Controller consistency evidence. |
| `docs/stage5r2_wsl_date_portability_handoff.md` | This R2 handoff and qualification evidence. |

No fetchngs source, scientific code, approved set, route authority, expected
artifact, reconciliation, completeness, publication, no-clobber, formal
result, or lifecycle ownership contract changed.

## Bundle identity

The final bundle was built outside the repository from the exact R1-final
source using the existing entry point:

```
bash scripts/build_release_bundle.sh /tmp/sop-geo-002-r2-final-bundle.zIsgk5
```

| Asset fact | Final value |
|---|---|
| filename | `SOP-GEO-002-v1.1.0.tar.gz` |
| size | `195476` bytes |
| SHA-256 | `d68cc4375cd69cba4b843edc07137d7e13de8a19e4a874cd19e0fc42b94682d5` |
| archive members | `107` |
| manifest members | `104` |
| portable release identity | `34735c80e8dc3772b8c86dce0a8cfaeaecb6e42222548e8c0fbff8df219e9f36` |
| sidecar | `SOP-GEO-002-v1.1.0.tar.gz.sha256`, basename-relative |

The source build sidecar and the handoff sidecar both independently verify the
archive. A repeat build from the same source compared byte-for-byte equal and
produced the same size and SHA. Archive listing, manifest, inventory, exact
SHA256SUMS set, license, payload, and ownership checks passed. The archive has
no R/Python/Java/Nextflow/Wget/coreutils runtime, Conda environment, container
image, Nextflow cache, or fetchngs Git repository.

The superseded candidate is retained and was not overwritten:

| Old candidate fact | Value |
|---|---|
| status | WSL-qualified but superseded before release due to Mac portability defect |
| size | `194757` bytes |
| SHA-256 | `742b0e6c2cc3d7ea8e38e93474cf0429be9a7c20f0da8288ecefec0bcd6ea913` |
| portable release identity | `1a6a5f2ddf573eb403e6617c80cef20aa1481e2399eb9170e90bd359032ad560` |
| old handoff | `/home/yangeforever/SOP_GEO_Development/Mac_Handoff/SOP-GEO-002-v1.1.0` |

## fetchngs invariance

The new payload was compared with the old candidate and retained the exact
projection bytes and inventory:

| Identity | Value |
|---|---|
| upstream project | `nf-core/fetchngs` |
| version | `1.12.0` |
| upstream commit | `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5` |
| upstream archive SHA-256 | `cd7e716715917e525366a51df210300e9c8919419f7f3245ea95ad291518e6ab` |
| license | MIT |
| projection files | `58` |
| projection SHA-256 | `1483fda5b5990bbba7aa38ae4d419ad0e594682850ad24b87bca414a7e36307e` |
| projection inventory SHA-256 | `044ebde29f7a25be57ca69f7a8680ad8acc036a1115c4c1a1cc46d123e93bc80` |

Static and real-run route checks confirmed local projection use, fixed
`--download_method ftp`, exact input preservation, direct ENA FASTQ facts,
zero workflow retries, and no sra-tools or Aspera execution. The fetchngs
patch decision gate was not triggered.

## WSL requalification

The new archive was extracted into isolated temporary roots and requalified;
the old WSL PASS was not reused merely because the payload changed.

| Qualification area | Result |
|---|---|
| archive, manifest, payload, deterministic repeat, ownership | PASS |
| clean install and exact archive identity | PASS |
| failed-install/upgrade rollback, v1.0 migration, exact owned cleanup, uninstall | PASS in isolated lifecycle qualification and lifecycle regression suite |
| platform capability preflight and missing-capability negatives | PASS; Java, Nextflow, and GNU Wget remain required; Date is not reported |
| portable epoch milliseconds | PASS; strict 13 digits, monotonic test, resolved Python, user environment isolation, explicit failures |
| R dynamic compatibility and R offline checks | PASS |
| `--maintain` | PASS; current health/projection PASS; upstream candidate `UNAVAILABLE` and candidate qualification `NOT_RUN` under no-network control |
| route/fallback negatives and exact approved set | PASS |
| expected artifacts, reconciliation, completeness, publication, no-clobber, formal data protection | PASS in focused regression suite |
| real FTP/direct FASTQ run | PASS |

The final real approved-route evidence is isolated at
`/tmp/sop-geo-002-wsl-r2-real-lo3u9igg`. Its input was exactly `SRR9984183`.
The five completed tasks were `SRA_IDS_TO_RUNINFO`, `SRA_RUNINFO_TO_FTP`,
`SRA_FASTQ_FTP`, `SRA_TO_SAMPLESHEET`, and `MULTIQC_MAPPINGS_CONFIG`; each ran
at attempt 1 and the workflow recorded `retriesCount=0`. The command used the
local projection and explicit FTP route. It produced one FASTQ of `605358`
bytes with MD5 `0b512d2dc31685983456bd56fd836544`, and the samplesheet retained
the ENA `ftp.sra.ebi.ac.uk` fact.

The focused regression command ran all repository offline/controller,
identity, Phase II, delivery, R1/R2, snapshot, recovery, interaction, and
lifecycle scripts listed in the repair evidence, plus:

```
Rscript --vanilla tests/test_geo_discovery_offline.R
Rscript --vanilla tests/test_v07_launcher.R
python3 -m compileall -q python tests
bash -n SOP-GEO-002
bash -n bin/SOP-GEO-002
```

All passed. The exact archive CLI also passed isolated install, `--version`,
`--maintain`, and uninstall while using only the existing host capabilities;
its maintenance report recorded current installation health and current
projection qualification as PASS, with remote candidate checking explicitly
UNAVAILABLE/NOT_RUN.

## New Mac handoff

The new archive and sidecar are outside the repository at:

```
/home/yangeforever/SOP_GEO_Development/Mac_Handoff/SOP-GEO-002-v1.1.0-date-portability-repair
```

Files in that directory are exactly:

```
SOP-GEO-002-v1.1.0.tar.gz
SOP-GEO-002-v1.1.0.tar.gz.sha256
```

The destination archive is a regular file of `195476` bytes with SHA-256
`d68cc4375cd69cba4b843edc07137d7e13de8a19e4a874cd19e0fc42b94682d5`.
Sidecar verification passed from the handoff directory; archive listing and
source/destination byte comparison also passed.

The current WSL distribution name is `Ubuntu`, so Windows Explorer can open:

```
\\wsl.localhost\Ubuntu\home\yangeforever\SOP_GEO_Development\Mac_Handoff\SOP-GEO-002-v1.1.0-date-portability-repair
```

Mac qualification must restart from this new archive and verify this exact
SHA. Before restart, Mac must provide Java, Nextflow, and GNU Wget as host
capabilities. The repaired product does not require GNU date/coreutils on
Mac. Mac Silicon qualification remains pending and no release is authorized.

## Final repository state

After adding this report, the final checkpoint records:

```
branch: dev/v1.1.0
working tree: clean
origin/dev/v1.1.0 == local HEAD: PASS
```

The final HEAD and tree are recorded in the remote checkpoint commit and in
the completion response accompanying this report.
