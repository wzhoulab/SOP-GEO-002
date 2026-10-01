# SOP-GEO-002 v1.6.0 candidate

SOP-GEO-002 accepts one public GEO Series accession (`GSE<number>`), identifies
member libraries that meet its **bulk RNA-seq, conventional broad-transcriptome,
short-read** contract, and delivers supported public direct-archive FASTQ files
with their GEO → GSM → experiment → run → file relationships. It also supplies
library metadata, a result README, and a BRS-001 producer handoff for complete
physical sequencing units. It does not perform sequencing, QC, alignment,
quantification, or downstream BRS intake.

This source tree is the **v1.6.0 candidate** prepared under
[issue #21](https://github.com/wzhoulab/SOP-GEO-002/issues/21). Current Formal
remains SOP-GEO-002 v1.5.1 until a separately authorized release; the
downloadable formal bundle and checksum are still those of the
[v1.5.1 release](https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.5.1).
The [scientific contract](docs/scientific_contract.md) defines the exact scope;
[CHANGELOG](CHANGELOG.md) explains the v1.6.0 changes. Updating software does
not alter existing results or automatically rerun earlier studies.

## Scope and host requirements

GEO defines the GSM roster. Precisely linked official SRA/ENA records supply
experiment, run and file facts. Selection is at GSM scope; mixed studies retain
member-level decisions. A scientifically eligible library may still have no
supported public FASTQ route. A review stop is not a biological exclusion.
Acquisition supports direct archive `.fastq.gz` files through the controlled
fetchngs FTP route (including its normalized HTTPS file URLs); supplementary
GEO files, Aspera and SRA-to-FASTQ conversion are not acquisition routes.

The bundle owns the product code and controlled fetchngs 1.13.0 projection.
The host provides Python >=3.11, R/Rscript and declared R packages, Java,
Nextflow, GNU wget, MD5 and the required millisecond `date` capability. See the
[runtime checklist](config/product_dependencies.tsv) and
[installation guide](docs/installation_and_runtime.md). Python is checked
numerically; other declared floors are not all numerically enforced. The
implemented presence/API/capability probes still apply. Missing declared R
packages may be installed in the selected host library; compatible installed
packages are reused. The product does not install shared runtimes.

**Platform evidence:** the accepted installed-entry scientific, transfer and
lifecycle validation remains the v1.5.0 WSL x86_64 record, inherited by
v1.5.1. The v1.6.0 target support scope is WSL2 x86_64 and native macOS arm64;
a fresh native macOS arm64 qualification of the exact v1.6.0 candidate is
required before any v1.6.0 Formal platform claim and is not established by
this source tree or by WSL execution. Native Linux is not established as a
separate supported profile by the release build host. See the
[v1.5.1 release validation record](validation/v1.5.1_release_closeout.md) and
the inherited
[v1.5.0 record](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.5.0/validation/v1.5.0_release_closeout.md)
for exact evidence and limits.

## Quick Start

Until the separately authorized v1.6.0 release exists, these acquisition steps
install Current Formal v1.5.1, not the v1.6.0 candidate in this tree.

Download `SOP-GEO-002-v1.5.1.tar.gz` and its matching `.sha256` sidecar from
the same official release. Use these product assets, not GitHub's automatically
generated source archive. With both files in `~/Downloads/SOP-GEO-002-v1.5.1/`:

```bash
cd ~/Downloads/SOP-GEO-002-v1.5.1
sha256sum -c SOP-GEO-002-v1.5.1.tar.gz.sha256
tar -xzf SOP-GEO-002-v1.5.1.tar.gz
cd SOP-GEO-002-v1.5.1
./SOP-GEO-002 --install
cd ~
export PATH="$HOME/.local/bin:$PATH"
SOP-GEO-002 --version
SOP-GEO-002 --doctor
SOP-GEO-002 GSE203518
```

This install path is for a new installation. If v1.5.0 or v1.2.0 is already
installed, use the upgrade instructions below. The example GSE is a real study,
not a promise of a fixed current size. Review eligible GSMs and select the
required subset; `All`/`A` selects all offered eligible members. The final
`Proceed [P] / Quit [Q]` prompt shows the proposed acquisition scope.
Proceed authorizes transfer; Quit cancels and cleans that invocation's
preauthorization work. Blank input or EOF does not authorize acquisition.

## Routine use and results

Run installed commands from Home itself (`cd ~`), not a subdirectory. Progress
identifies the current stage and downloaded file count. That count is not an
integrity or publication decision.

Open `~/Lab_Project/Public_GEO_RNAseq_FASTQ/<GSE>/README.md` first after a
published run. It explains the outcome, Methods draft, actual usable files,
selected-scope coverage, limitations and next steps. Relative links remain
valid when the complete delivery directory is moved.

- `SUCCESS` is accompanied by the actual result location or a statement that
  no usable FASTQ was published; it does not always mean a download occurred.
- `PARTIAL` exposes only complete usable units and identifies withheld scope.
  `NONE` means no usable unit. A valid empty result is not a transfer failure.
- A failure or review stop retains its reason. Run `SOP-GEO-002 --doctor` to
  inspect the most recent retained failure/stop; it does not repair or resume.
  Do not reset an exhausted acquisition attempt.

Only complete, delivered and checked physical SE/PE units appear in the
11-column `02_fastq/BRS001_handoff.tsv`. GEO-002 readiness and handoff records
are producer conclusions, not BRS acceptance. See the
[handoff field guide](docs/brs_handoff.md).

## Commands

| Command | Purpose | Working directory |
| --- | --- | --- |
| `./SOP-GEO-002 --install` | Install a verified new product | Extracted bundle root |
| `SOP-GEO-002 --help` / `--version` | Usage / installed identity | Home |
| `SOP-GEO-002 GSE<number>` | Discover, select and optionally acquire | Home |
| `SOP-GEO-002 [GSE<number>] --resume` | Resume an eligible retained occurrence after confirmation | Home |
| `SOP-GEO-002 [GSE<number>] --doctor` | Read the latest retained failure/stop | Home |
| `SOP-GEO-002 --maintain` | Check runtime, packages and upstream candidate | Home |
| `SOP-GEO-002 --upgrade [--from ARCHIVE]` | Upgrade to an exact newer release | Home |
| `SOP-GEO-002 --uninstall` | Confirm removal of verified product-owned files | Home |

`--maintain` may install missing declared R packages. It requests package
updates only with `SOP_GEO_002_MAINTAIN_UPGRADE=1`; it does not activate an
upstream candidate or upgrade the product. Read the printed report and actual
component outcomes, including `CHANGED` or unavailable checks.

## Upgrade from v1.5.0 or v1.2.0 and uninstall

From an installed v1.5.0, download and verify the v1.5.1 archive, then upgrade
with the installed command:

```bash
cd ~
SOP-GEO-002 --upgrade --from "$HOME/Downloads/SOP-GEO-002-v1.5.1/SOP-GEO-002-v1.5.1.tar.gz"
SOP-GEO-002 --version
```

From a v1.2.0 installation, first download, verify and extract the v1.5.1
archive as above, **without running `--install` over the old installation**.
Then invoke the extracted v1.5.1 entry by absolute path while in Home:

```bash
cd ~
"$HOME/Downloads/SOP-GEO-002-v1.5.1/SOP-GEO-002-v1.5.1/SOP-GEO-002" \
  --upgrade --from "$HOME/Downloads/SOP-GEO-002-v1.5.1/SOP-GEO-002-v1.5.1.tar.gz"
SOP-GEO-002 --version
```

The extracted-bundle migration route is necessary for the retired v1.2.0
layout because the old installed lifecycle cannot consume the new package
without its retired uninstall shell; that exact route was exercised in Stage D,
and the v1.5.0 → v1.5.1 archive upgrade through the installed command is
exercised in the v1.5.1 closeout. After migration, use the installed command
for future upgrades. Same-version identical content returns already current;
different content at the same version and downgrades are refused. Direct
migration from other old versions is not newly qualified here.

Installation deploys one stable command and versioned product files under
`~/.local/bin` and `~/.local/share/SOP-GEO-002`. Uninstall requires one Y/N
confirmation. It preserves `~/Lab_Project`, unlisted user content, shared
libraries, runtimes, downloaded archives and extracted bundles. Missing
ordinary payload does not prevent an ownership-valid uninstall retry;
altered files or invalid controls stop removal. There is no user rollback
command or guarantee of recovery after power loss. See the
[installation guide](docs/installation_and_runtime.md) for boundaries.

## Documentation and validation

- [Discovery](docs/geo_discovery.md), [identity resolution](docs/identity_resolution.md),
  [delivery](docs/download_delivery.md) and [architecture](docs/architecture_decisions.md).
- [Validation navigation](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.5.1/validation/README.md):
  accepted A–D evidence, the complete 1,000-GSE joint-survey cohort, the v1.5.1
  additive-delivery closeout and the inherited v1.5.0 release record.
- The cohort contains member decisions, declared file references and historical
  comparisons. It performed no read-file transfers; 969 studies lack complete
  historical final-member baselines and 229 retain identity-source gaps.
  GSE328870 separately lacks a usable GEO member roster.
- [Issues](https://github.com/wzhoulab/SOP-GEO-002/issues) are the support route.
  Share the concise terminal/Doctor report and relevant small records; do not
  upload FASTQs or unrelated user data. Version-specific historical evidence
  remains attached to its original identity.

Maintainers build from the tagged source using
`scripts/build_release_bundle.sh /absolute/output-directory`. Tests and
`validation/` remain in the source repository; they are not installed runtime
requirements or additional scientific authorities.
