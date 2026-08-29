# SOP-GEO-002 v1.1.0 Stage 5 WSL handoff

## Final disposition

```text
WSL IMPLEMENTATION AND QUALIFICATION: PASS
MAC SILICON QUALIFICATION: PENDING
RELEASE: NOT AUTHORIZED
```

This is a development-branch implementation and qualification handoff. No
pull request, merge, tag, GitHub Release, or release-asset publication was
performed.

## Source and remote identity

The target branch is `dev/v1.1.0`. The v1.0 development baseline used for this
implementation was commit `06a8b11afbc37a0fdea66cc32b3c0ee79e6c80c9`, tree
`efe1ffd53b516c0b79221e9c8323a40642d28ab6`, parent
`284dcc472d68fba4678ca125cd233dd82855001c`. No formal v1.0.0 tag was present;
the only observed historical tag was v0.1.0. `origin/main` and
`origin/dev/v1.0.0` remained at the v1.0 baseline.

The stage checkpoints were ordinary commits on the target branch:

| Stage | Commit | Tree | Parent | Remote checkpoint |
|---|---|---|---|---|
| 0 | `0c2e964ffaab8e5ff162e51276c27c101de55c37` | `02f453f7a15a119eb1e72719b8f649e74ed2e326` | `06a8b11afbc37a0fdea66cc32b3c0ee79e6c80c9` | PASS |
| 1 | `a8f8185952d91bbc602b7d2c0f0d57d558add804` | `7d94764edd8c51e85f5678386b68ac3f4dc31919` | Stage 0 | PASS |
| 2 | `5e2c8e7c0fd796012d5d294f029321d7c05789fe` | `185bb18382f6455602f388c16fdf03875762e2e1` | Stage 1 | PASS |
| 3 | `b7b8e8b4d4647b46e878e1c2f3ec189e117ecde4` | `ea9ac933083d751349f7eb8748e80303b39e5f55` | Stage 2 | PASS |
| 4 | `b437989fd2e34fd2dd42469b54369703fba8da2a` | `26512a2511ec9e149c62799707a71598b386a6ed` | Stage 3 | PASS |

At the Stage 5 report entry point, local `HEAD` was Stage 4 above and the
working tree was clean. The final report commit and its post-commit tree are
recorded by the final remote readback accompanying this handoff.

## Changed path summary

- Renamed the product engine to `SOP_GEO_002_v1.1.0.R`, updated VERSION and
  launchers, and retained the existing GEO/identity/delivery lifecycle.
- Added host capability preflight, dynamic R compatibility, maintenance code,
  unified lifecycle controls, projection provenance/inventory, route override,
  and Stage 0–5 evidence reports.
- Added the 58-file controlled `vendor/fetchngs-1.12.0` projection and its MIT
  license; the projection excludes upstream Git, CI, docs, tests, and visual
  assets. Its only functional source adjustment removes dynamic remote
  `nf-core/configs` loading and supplies GEO-002's disabled-backend defaults.
- Removed the three active v1.0 Conda explicit lock/spec files and changed
  active dependency metadata from product-owned platform toolchains to host
  capability observations.
- Updated active documentation and focused route/lifecycle tests. Historical
  Stage reports retain their original audit facts and are not active runtime
  authority.

## Frozen-contract acceptance

| Contract area | Result |
|---|---|
| GEO/GEOquery roster and sample semantics | PASS; unchanged authority |
| SRA SRX–SRR identity and exact approved set | PASS; existing offline/controller tests green |
| ENA direct FASTQ facts and expected artifacts | PASS; expected-artifact freeze/reconciliation regression green |
| FTP-only fetchngs route | PASS; controller fixes `ftp`, local projection is used, direct FTP facts gate execution |
| sra-tools, Aspera, supplementary and other fallback routes | PASS; unreachable at GEO-002 boundary and negative checks green |
| retry/reconciliation/completeness/publication/no-clobber | PASS; existing focused regression suite green |
| one platform-independent bundle | PASS; only `SOP-GEO-002-v1.1.0.tar.gz` plus `.sha256` |
| upper runtimes/toolchain ownership | PASS; R, Python, Java, Nextflow, date, wget, MD5 and caches remain host-owned |
| R dynamic compatibility | PASS; missing declared packages can install, compatible packages are reused, incompatible packages stop clearly |
| `--maintain` | PASS; current health/projection/candidate layers are separate; candidate never activates |
| v1.0 migration/rollback/cleanup/uninstall | PASS; isolated lifecycle tests preserve user data/shared packages/host runtimes |
| WSL real qualification | PASS; evidence below |

## Fetchngs identity and final bundle

The bundled upstream is nf-core/fetchngs 1.12.0, commit
`8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`, source
`https://github.com/nf-core/fetchngs.git`, MIT licensed. The upstream tag
archive is `fetchngs-1.12.0.tar.gz` with SHA-256
`cd7e716715917e525366a51df210300e9c8919419f7f3245ea95ad291518e6ab`. The
controlled projection SHA-256 is
`1483fda5b5990bbba7aa38ae4d419ad0e594682850ad24b87bca414a7e36307e`; its
inventory SHA-256 is
`044ebde29f7a25be57ca69f7a8680ad8acc036a1115c4c1a1cc46d123e93bc80`.

The exact WSL handoff asset is:

```text
SOP-GEO-002-v1.1.0.tar.gz
SOP-GEO-002-v1.1.0.tar.gz.sha256
```

The archive is 194757 bytes, has SHA-256
`742b0e6c2cc3d7ea8e38e93474cf0429be9a7c20f0da8288ecefec0bcd6ea913`, has
portable release identity
`1a6a5f2ddf573eb403e6617c80cef20aa1481e2399eb9170e90bd359032ad560`, and
contains 107 archive members. Two deterministic builds compared byte-for-byte
equal. Payload validation confirmed the local override, manifest, inventory,
checksums, license, provenance, and minimal tests are present; no upper
runtime, platform toolchain, Conda environment, container image, Nextflow
cache, fetchngs Git repository, or upstream CI/development payload is present.
The archive was built outside the repository at `/tmp/SOP-GEO-002-v1.1.0.tar.gz`
for handoff; it is not a release asset.

## WSL qualification evidence

The real approved-route run was isolated under
`/tmp/sop-geo-002-wsl-stage4-real-ZjNNEo`. Input was exactly `SRR9984183`.
The host capabilities were Python 3.9.5 (including the original helper's
`cgi` import), R 4.6.1 with GEOquery 2.80.0 and Biobase 2.72.0, Java 21.0.10,
Nextflow 25.10.7, compatible date, GNU Wget 1.25.0, and host MD5. The run
completed `SRA_IDS_TO_RUNINFO`, `SRA_RUNINFO_TO_FTP`, `SRA_FASTQ_FTP`,
`SRA_TO_SAMPLESHEET`, and `MULTIQC_MAPPINGS_CONFIG` with attempt 1 for every
task and workflow `retriesCount=0`. It produced one 605358-byte FASTQ and MD5
sidecar. The task command visibly used ENA FTP, host `wget`, and host
`md5sum -c`; no sra-tools, Aspera, Conda, or container execution occurred.

The isolated clean-install test used a temporary HOME, verified the installed
manifest and launcher, ran `--maintain` with current health/projection PASS and
candidate `UNAVAILABLE`/`NOT_RUN`, then uninstalled. It preserved a user
sentinel and created no product-owned R/Python/Java runtime, Conda environment,
or Nextflow cache. The v1.0-to-v1.1 migration and failed-upgrade rollback
tests used separate temporary homes and exact manifest ownership.

## Verification and patch gate

Python 3.14.4 and the ordinary WSL `date` implementation were recorded as
known incompatible host observations: Python 3.14 lacks `cgi`, and the
ordinary date probe does not produce the required 10–13 digit millisecond
value. Preflight reports these conditions and does not install, upgrade, or
silently switch runtimes. The qualifying host capability paths were explicitly
selected and recorded.

The focused Python/R/shell suites, payload validation, deterministic build,
isolated lifecycle run, capability preflight, negative route checks, and real
FTP run all passed. The original fetchngs functional helper and approved FTP
process ran without an upstream code patch. Therefore the patch decision gate
was **NOT TRIGGERED**; no fetchngs functional patch was added.

## Mac Silicon handoff

Mac qualification must consume the exact archive bytes named above and verify
the sidecar SHA-256 before testing. It should qualify the same bundle through
clean install, v1.0 migration/rollback, `--maintain`, routine route/fallback
negatives, formal-result/no-clobber protection, and uninstall using isolated
test homes. A Mac qualification report may have platform-specific observations
but must cite the same archive SHA. Mac Silicon qualification remains pending;
this branch does not authorize release.
