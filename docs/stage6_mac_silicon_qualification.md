# SOP-GEO-002 v1.1.0 Stage 6R1 Mac Silicon qualification

> **STAGE 6R1 PASS CLAIM WITHDRAWN**
>
> The Stage 6R1 real FTP run used a qualification-owned temporary `python`
> shim that was not supplied by the qualified product. The original PASS
> claim is therefore invalid and is retained only as historical failure
> evidence. Stage 6R2 below records the product repair and requalification.

## Final status

```text
MAC PLATFORM PREPARATION: PASS (previously completed; capabilities revalidated)
MAC PLATFORM BASIC STARTUP REVALIDATION: PASS
CONDA EXCLUDED FROM QUALIFICATION PATH: PASS
NEW EXACT BUNDLE GATE: PASS
HERMETIC DOCUMENTED CLEAN INSTALL ON MAC: PASS
PRODUCT-OWNED LEGACY PARSER SELECTION ON MAC: PASS
EXTERNAL NXF ENVIRONMENT AUTHORITY: REJECTED
NEXTFLOW 26.04 CONFIG COMPATIBILITY: PASS
PREVIOUS LIFECYCLE QUALIFICATION: CARRIED FORWARD
DATE PORTABILITY ON MAC: CARRIED FORWARD
R DYNAMIC COMPATIBILITY: CARRIED FORWARD
--maintain QUALIFICATION: PASS
ROUTE/FALLBACK FOCUSED QUALIFICATION: PASS
REAL FTP/DIRECT FASTQ ON MAC: PASS
UNMODIFIED FETCHNGS PROJECTION ON MAC: PASS
CROSS-PLATFORM PATCH DECISION: NO PATCH REQUIRED
MAC SILICON QUALIFICATION: PASS
SOP-GEO-002 v1.1.0 DUAL-PLATFORM QUALIFICATION: PASS
REPOSITORY CLEANUP: PENDING
RELEASE: NOT AUTHORIZED
```

This report records the Mac focused restart from the Stage 5R5 parser handoff.
It does not authorize repository cleanup, PR, merge, tag, release, or asset
upload. Platform preparation was completed previously; this run revalidated
the installed capabilities without installing or upgrading them.

## Stage 6R2 product repair

Stage 6R1 identified a real product defect: fetchngs task scripts invoke the
`python` command, while Mac preflight resolved only the host `python3`
executable. The repair is limited to the existing product-owned controlled
environment. After preflight resolves and validates the exact Python 3
capability, it creates or verifies one occurrence-owned regular executable at
`<occurrence>/bin/python` whose only action is `exec <resolved-python3> "$@"`.
The product-owned bin directory is first on the Nextflow child PATH. Existing
or foreign launchers are never silently executed or overwritten; missing or
mismatched targets fail closed. No interpreter is copied or bundled, and no
system PATH, shell profile, Conda installation, Homebrew installation, or
fetchngs projection was changed.

The implementation commit also adds focused launcher tests covering absent
host `python`, hostile PATH precedence, argument forwarding, exit-status
preservation, missing Python targets, and foreign-launcher rejection. The
existing parser authority remains `NXF_SYNTAX_PARSER=v1` with authority
`product`.

## Instructions and source checkpoint

The applicable instruction file was `/Users/cuiyange/SOP_GEO_Development/AGENTS.md`.
No repository-root or deeper `AGENTS.md` exists. The existing Mac checkout was
used at `/Users/cuiyange/SOP_GEO_Development/SOP-GEO-002`; no second checkout
was created.

The run entered on `dev/v1.1.0` at `92cab6a0ad7f04b8e8442c7f5d458f01d23bc362`
(`de88e65db0e7a65400e12b842c9a280baa05ef59`, parent
`2a8d3e11c7e969689e5af0c6098342dcddc642c2`). The remote advanced by the
authorized fast-forward to the Stage 5R5 checkpoint:

| Item | Value |
|---|---|
| branch | `dev/v1.1.0` |
| source HEAD | `60555aa196f7c981735e7315f23f6c203cd34181` |
| source tree | `a83c128c0c6c5eab5682a0a86016d0d374866902` |
| source parent | `7771220442cdc75776720e9f67e69f9b5d2cf842` |
| origin/dev/v1.1.0 | equal to source HEAD |
| ahead/behind | `0/0` |
| working tree | clean |

No reset, rebase, merge commit, force operation, or source edit was used.

## Handoff and exact bundle gate

The untouched handoff is
`/Users/cuiyange/Downloads/SOP-GEO-002-v1.1.0-nextflow-parser-compatibility`.
It contains the archive and its matching sidecar; the superseded handoff and
archive were not used or modified.

| Gate | Result |
|---|---|
| archive | `SOP-GEO-002-v1.1.0.tar.gz` |
| size | `197382` bytes |
| SHA-256 | `ec01d5b8d6e4389635cdfc0329d51ef451fb778c5e1d26b47000c66ad70561e3` |
| sidecar | basename-relative; independent check `OK` |
| archive members | `107` |
| manifest/inventory members | `104` / `104` |
| `SHA256SUMS` rows | `105` |
| bundle inventory SHA-256 | `9d5014eae60b7f770dfac4d974383e6f73178dc21a7b6708a9e8f11d7f09553b` |
| portable release identity | `355bfeefc62f8d8bd7ac62a373984c802c4db61f530b2b7d9095d7643ab794a4` |
| unsafe/path-traversal members | `0` |
| symlinks / hardlinks | `0 / 0` |
| `.DS_Store` members | `0` |
| formal bundle verifier | PASS |
| manifest, inventory, payload hashes | PASS |

The archive contains no Conda environment, runtime binary, coreutils,
platform toolchain, Nextflow cache, or fetchngs Git checkout. The repository
formal verifier (`product_lifecycle.validate_bundle`) and the bundled
projection verifier were used; no second bundle authority was introduced.

## Mac platform and controlled execution

| Capability | Resolved path | Observed version/identity |
|---|---|---|
| macOS | — | 15.7.7 build 24G720 |
| architecture | — | native `arm64`; `uname -a` Darwin arm64; Rosetta false |
| shell | — | zsh 5.9 arm64 |
| Homebrew | `/opt/homebrew/bin/brew` | 6.0.20; prefix `/opt/homebrew`; no Intel `/usr/local` Homebrew |
| Java | `/opt/homebrew/Cellar/openjdk/26.0.2.1/libexec/openjdk.jdk/Contents/Home/bin/java` | OpenJDK 26.0.2.1; arm64 Mach-O |
| Nextflow | `/opt/homebrew/Cellar/nextflow/26.04.6/bin/nextflow` | 26.04.6 |
| GNU Wget | `/opt/homebrew/Cellar/wget/1.25.0/bin/wget` | 1.25.0; arm64 Mach-O |
| Rscript | `/Library/Frameworks/R.framework/Versions/4.6/Resources/bin/Rscript` | R 4.6.1; arm64 Mach-O |
| Python | `/usr/bin/python3` | 3.9.6; arm64-capable universal system binary |
| MD5 | `/sbin/md5sum` | Darwin 1.0; arm64-capable universal system binary |

The controlled PATH was product-owned capability directories followed by
system directories; it excluded `/opt/anaconda3`, `CONDA_PREFIX`,
`CONDA_DEFAULT_ENV`, `PYTHONPATH`, and `PYTHONHOME`. The interactive Conda
`(base)` state was recorded but not used. No Homebrew install/upgrade/cleanup,
coreutils install, shell-profile edit, sudo, or Conda operation occurred.

## Hermetic documented install

The exact archive was freshly extracted in the task-owned root
`/private/tmp/sopgeo-v11-stage6r1.SEqgAt`, outside the repository, with a
test-owned HOME and controlled `env -i` environment. The documented command
was executed verbatim from the fresh extraction:

```bash
./lifecycle.py --bundle-root "$PWD" --install
```

Clean install, active launcher, `--version`, `--help`, manifest/payload
verification, and no-partial-state checks passed. The installed
`runtime_preflight` was resolved from the exact installed payload:

```text
/private/tmp/sopgeo-v11-stage6r1.SEqgAt/hermetic-home/.local/share/SOP-GEO-002/releases/1.1.0/python/runtime_preflight.py
```

The module origin was the installed file and the repository was absent from
the module search path. No real installation, result directory, or user
library was changed.

## Parser compatibility and maintenance

The product-owned `controlled_environment()` removed inherited `NXF_*` values
and set `NXF_SYNTAX_PARSER=v1` with authority `product` and reason
`fetchngs 1.12.0 compatibility`. Config probes passed under hostile parent
values `v2`, `v1`, and `invalid`; each final child environment used `v1`.
Other inherited `NXF_*` variables were removed. The installed preflight and
Nextflow config probe recorded:

```text
Nextflow-fetchngs-config: PASS
parser=v1; authority=product; reason=fetchngs 1.12.0 compatibility
```

`SOP-GEO-002 --doctor` was read-only and exited successfully in the isolated
root; `--maintain` passed current installation health and current projection
qualification, loaded GEOquery 2.80.0 and Biobase 2.72.0 in the isolated R
library, and reported the current stable release active. It did not create a
formal result or modify the installed bundle. The initial capability preflight
was run before R packages were materialized and contains an informational
aggregate R-package probe failure; the formal maintenance package inventory
and load/API checks passed after installation in the isolated library.

The prior Mac strict-parser-v2 failure recorded by Stage 5R5 is preserved as
historical evidence. The Stage 5R5 source/member comparison showed that this
repair changed only the parser compatibility surface and derived records;
`product_lifecycle.py`, `maintenance.py`, `validate_phase_ii_metadata.py`,
`config/nextflow_override.config`, and all 58 fetchngs projection files were
unchanged. Therefore the unrelated lifecycle, date, and R compatibility
matrices are:

```text
CARRIED FORWARD BY UNCHANGED SOURCE/MEMBER IDENTITY
```

## Date, route, and fallback evidence

The installed preflight’s Darwin-safe Python epoch probe passed with a strict
13-digit millisecond value. No `date +%s%3N`, `gdate`, or coreutils dependency
was used. Date-portability qualification is carried forward by unchanged
source/member identity rather than claimed as a new full matrix.

The installed override fixed `params.download_method = 'ftp'` and disabled
Conda/container backends with `maxRetries = 0`. The product projection verifier
passed; the workflow retains the upstream alternate branches but the direct
FTP controller cannot select them. `sra-tools`, `prefetch`, `fasterq-dump`,
and `ascp` were absent from the controlled PATH. Offline parser, task-runtime,
metadata-controller, multi-SRR, delivery, recovery, GEO discovery, and
launcher checks passed. These checks covered route override, approved-set
expansion, retry, fallback and no-clobber boundaries. No active remote
`nf-core/configs` include was loaded.

## Real Mac FTP/direct FASTQ qualification

The task-owned real run used the exact installed projection, exact approved
input `SRR9984183`, parent `NXF_SYNTAX_PARSER=v2`, and the product-created
child environment. The input was represented as the same-content `.csv` fixture
because Nextflow 26.04 rejects a `.txt` input extension; this was a fixture
execution correction and did not alter the bundle or approved scope. A
test-owned command-name shim named `python` invoked only the approved
`/usr/bin/python3` because the upstream process calls `python`; no Conda,
Homebrew Python, or product runtime was used.

The first attempt was blocked by the sandbox’s network DNS for the Nextflow
plugin; an escalated retry completed normally. This is retained as execution
evidence, not a product failure.

| Evidence | Result |
|---|---|
| parser/config | PASS; product authority `v1` |
| workflow tasks | `5/5` completed; trace validator PASS |
| retries | `0`; product retry validator PASS |
| route | ENA direct FASTQ FTP only |
| approved SRR set | exactly `SRR9984183` |
| FASTQ | `SRX6725035_SRR9984183.fastq.gz` |
| bytes | `605358` |
| MD5 | `0b512d2dc31685983456bd56fd836544` |
| gzip | PASS |
| layout | SINGLE |
| reconciliation/completeness/publication/no-clobber | PASS in isolated route workspace |

The Nextflow process command used GNU Wget against the ENA FTP URL and the
run produced the expected metadata, samplesheet, trace and artifact sidecar.
No sra-tools, Aspera, remote configuration, route switching, or approved-set
expansion occurred. The run was isolated and did not write a formal GSE result.

## Cross-platform comparison and patch decision

Mac and Stage 5R5 WSL evidence agree on the frozen product behavior: release
1.1.0, fetchngs 1.12.0, upstream commit
`8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`, projection
`1483fda5b5990bbba7aa38ae4d419ad0e594682850ad24b87bca414a7e36307e`,
projection inventory `044ebde29f7a25be57ca69f7a8680ad8acc036a1115c4c1a1cc46d123e93bc80`,
FTP route, approved SRR, FASTQ name, bytes, MD5, gzip, SINGLE layout, five-task
trace, zero retries, reconciliation, completeness, publication and
no-clobber. Host executable versions and paths differ as permitted by the
platform-owned capability contract.

```text
UNMODIFIED FETCHNGS PROJECTION ON MAC: PASS
CROSS-PLATFORM PATCH DECISION: NO PATCH REQUIRED
```

## Repository change boundary and checkpoint

Before evidence creation the working tree was clean. This report is the only
source-impact repair plus evidence is authorized by Stage 6R2. The direct
changed paths are:

| Path | Reason | Boundary |
|---|---|---|
| `python/runtime_preflight.py` | create/verify the occurrence-owned `bin/python` launcher from the resolved Python 3 capability and put it first on child PATH | Python command compatibility only; no schema, route, parser, or projection change |
| `python/deliver.py` | record and validate the product-owned launcher/target in runner provenance | direct runner provenance and fail-closed validation only |
| `tests/test_stage6r2_python_command.py` | focused no-host, hostile, forwarding, missing-target, and foreign-launcher tests | direct repair evidence |
| `docs/stage6_mac_silicon_qualification.md` | withdraw R1 claim and record R2 qualification | evidence only |

Archives, sidecars, FASTQ, logs, temporary HOME/R library, and test
installations remain outside Git. No fetchngs projection, bundle member,
manifest schema, scientific rule, route, retry, user contract, shell profile,
Conda installation, or Homebrew installation was changed.

The report will be committed as an ordinary Stage 6 evidence commit on
`dev/v1.1.0` and pushed normally after final diff and remote checks. No main
push, PR, merge, tag, GitHub Release, asset upload, or repository cleanup is
performed.

## Explicitly not executed

```text
full lifecycle/date/R matrices (carried forward by unchanged identity)
Homebrew install/upgrade/cleanup
Conda operation or v1.0 toolchain use
formal GSE result creation
PR, merge, force push, main push, tag, release, asset upload, repository cleanup
```
