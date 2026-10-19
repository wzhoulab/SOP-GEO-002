# SOP-GEO-002 v1.7.0

**Current supported release:** SOP-GEO-002 **v1.7.0** —
[official GitHub Release](https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.7.0).
The previous v1.6.2 release remains immutable historical evidence. See
[CURRENT_FORMAL.md](CURRENT_FORMAL.md) for the exact tag, asset, checksum and
release identity. The packaged README remains version-specific; this currentness
line is a post-release source projection, not part of the v1.7.0 archive.

SOP-GEO-002 accepts one public GEO Series accession (`GSE<number>`), identifies
member libraries that meet its **bulk RNA-seq, conventional broad-transcriptome,
short-read** contract, and delivers supported public direct-archive FASTQ files
with their GEO → GSM → experiment → run → file relationships. It also supplies
library metadata, a result README, and a BRS-001 producer handoff for complete
physical sequencing units. It does not perform sequencing, QC, alignment,
quantification, or downstream BRS intake.

**Version-specific instructions.** This README belongs to SOP-GEO-002 v1.7.0
and the exact `SOP-GEO-002-v1.7.0.tar.gz` release archive. Use it only with the
official v1.7.0 release asset and matching `.sha256` sidecar. A development
build, review branch, locally built archive or another version is not the
supported v1.7.0 release. The repository GitHub Releases page and release
record are the authority for the current supported release; this package does
not declare its own publication status or currentness. For the historical
v1.6.2 release, use its official release record and version-specific closeout.

The v1.7.0 package carries the accepted Stage E/F scientific repairs and the
r12 validation basis. Its [scientific contract](docs/scientific_contract.md)
defines the supported scope; [CHANGELOG](CHANGELOG.md) records the v1.7.0
changes and known limits. The Owner has confirmed v1.7.0 as the aggregate-minor
release target under BENEDICT Issue A §6.4: it combines backward-compatible
current-member/mixed-assay handling and ordinary Input positive workflows with
contract-preserving science and security repairs; the three-axis contract is
unchanged. A build, branch, local install or test pass does not create a Formal
release or change the current-supported designation.

- **Development Source:** a repository tree used to implement and prepare a release.
- **Qualified Candidate:** an exact committed tree and archive identity qualified for a defined release decision, before publication.
- **Formal Release:** a candidate accepted and published under an authorized release record, with an immutable tag and assets.
- **Current Formal:** the published release designated for routine supported use by the repository release record, not by a package self-description.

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

**Platform qualification:** the v1.7.0 changed scientific module is positively
qualified on **WSL2 x86_64**. Native macOS arm64 for v1.7.0 is **not yet tested
or requalified; compatibility is unknown**. This records a pending qualification, not a macOS platform-defect or
withdrawal determination. The historical v1.6.2
native macOS arm64 qualification remains applicable to the exact v1.6.2
release/payload and is not evidence for the changed v1.7.0 science. The
portable archive is a packaging format, not a universal-platform claim. Native
Linux, native Windows and Rosetta-only x86 execution are not claimed.

## Scientific interpretation

Each current member receives three independent axes: `bulk` observation,
conventional broad RNA transcriptome task, and `short` read technology.
`TARGET` requires positive evidence on all three; `NON_TARGET` marks a recorded
exclusion; `UNRESOLVED` is a deliberate fail-closed abstention and is not a
biological negative. Ordinary unenriched Input of an assay series may be TARGET
only when the current member has its own non-captured conventional broad-RNA
preparation. A current member that is itself a targeted amplicon, synthetic
IVT-RNA control, IP-enriched RNA, ChIRP, fractionated polysome RNA, bisulfite
modification library, or another special assay is not a conventional broad
transcriptome.

The v1.7.0 accepted evidence includes **30 Round-1 and 33 Round-2
reference-NON_TARGET candidate-TARGET discrepancies** retained as independently
investigated reference/ordinary-Input challenges, not zero errors. New
`UNRESOLVED` and 12 retained GSE194172 unresolved members are fail-closed
sensitivity limits. GSE154570 polysome-associated RNA is not ribosome-protected
footprint sequencing; GSE52799 gradient fractions and GSE128680 TRAP remain
separate accepted science/reference boundaries. GSE15292's 936 member units
remain unavailable and are not reclassified as NON_TARGET.

## Quick Start

This is the version-specific Quick Start for the exact official v1.7.0 release
archive. Verify the sidecar before extraction:

```bash
sha256sum -c SOP-GEO-002-v1.7.0.tar.gz.sha256
tar -xzf SOP-GEO-002-v1.7.0.tar.gz
cd SOP-GEO-002-v1.7.0
./SOP-GEO-002 --install
cd ~
export PATH="$HOME/.local/bin:$PATH"
SOP-GEO-002 --version     # SOP-GEO-002 1.7.0
SOP-GEO-002 --help
SOP-GEO-002 --doctor
SOP-GEO-002 GSE203518
```

The release record is the authority that the exact v1.7.0 asset is published
and currently supported. If you cannot retrieve the official v1.7.0 asset, use
the latest official release listed there; do not substitute a local build,
review-branch archive or a different version.

The example GSE is a real study, not a promise of a fixed current size. Review
eligible GSMs and select the required subset; `All`/`A` selects all offered
eligible members. The final `Proceed [P] / Quit [Q]` prompt shows the proposed
acquisition scope. Proceed authorizes transfer; Quit cancels and cleans that
invocation's preauthorization work. Blank input or EOF does not authorize
acquisition.

## Development source build (maintainers)

The primary user path is the official archive above. Maintainers may build an
isolated development candidate for review; this is not a supported installation
route and must not be installed over an official release:

```bash
cd <v1.7.0-source-tree>
scripts/build_release_bundle.sh /path/to/dist
sha256sum -c /path/to/dist/SOP-GEO-002-v1.7.0.tar.gz.sha256
export CANDIDATE_HOME=/path/to/candidate-home
mkdir -p "$CANDIDATE_HOME"
tar -xzf /path/to/dist/SOP-GEO-002-v1.7.0.tar.gz -C "$CANDIDATE_HOME"
cd "$CANDIDATE_HOME/SOP-GEO-002-v1.7.0"
HOME="$CANDIDATE_HOME" ./SOP-GEO-002 --install
cd "$CANDIDATE_HOME"
HOME="$CANDIDATE_HOME" .local/bin/SOP-GEO-002 --version
HOME="$CANDIDATE_HOME" .local/bin/SOP-GEO-002 --doctor
```

The v1.7.0 validation basis ran both original 1,000-GSE rosters at zero reads
under r9 and separately installed r11/r12 focused replays; see
[v1.7.0 validation](https://github.com/wzhoulab/SOP-GEO-002/blob/main/validation/v1.7.0/README.md).
A development build does not authorize reads and is not a release.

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
upstream candidate or upgrade the product. An inspected upstream archive is
confined to the maintenance workspace and unsafe absolute, traversal, link or
special members are refused. Read the printed report and actual component
outcomes, including `CHANGED` or unavailable checks.

## Upgrade and uninstall

For an installed v1.6.2, the v1.7.0 upgrade route uses the exact official
v1.7.0 release archive through the installed command:

```bash
cd ~
SOP-GEO-002 --upgrade --from /absolute/path/to/SOP-GEO-002-v1.7.0.tar.gz
SOP-GEO-002 --version
```

Use only the official v1.7.0 asset and matching sidecar. A locally built or
review-branch archive is not a substitute for the published release. Historical
releases follow their already qualified version-specific routes rather than an
untested direct jump. Same-version identical content is already current;
different content at the same version and downgrades are refused.

Installation deploys one stable command and versioned product files under
`~/.local/bin` and `~/.local/share/SOP-GEO-002`. Uninstall requires one Y/N
confirmation. It preserves `~/Lab_Project`, unlisted user content, shared
libraries, runtimes, downloaded archives and extracted bundles. Missing
ordinary payload does not prevent an ownership-valid uninstall retry; altered
files or invalid controls stop removal. There is no user rollback command or
guarantee of recovery after power loss. See the
[installation guide](docs/installation_and_runtime.md) for boundaries.

## Documentation and validation

- [Discovery](docs/geo_discovery.md), [identity resolution](docs/identity_resolution.md),
  [delivery](docs/download_delivery.md) and [architecture](docs/architecture_decisions.md).
- [Validation navigation](https://github.com/wzhoulab/SOP-GEO-002/blob/main/validation/README.md):
  version-organized benchmark, revision history and qualification axes for
  v1.5.0–v1.7.0, with links to original machine records, cohorts, references
  and Issue acceptances. The source-repository `validation/` tree is not part
  of the installed runtime payload.
- [v1.7.0 evidence](https://github.com/wzhoulab/SOP-GEO-002/blob/main/validation/v1.7.0/README.md):
  Stage F two-round regression, r9/r11/r12 provenance, exact paired
  denominators, 33-key audit, pretransfer scope, zero reads and residual
  reference/Input limits.
- [v1.7.0 qualification](https://github.com/wzhoulab/SOP-GEO-002/blob/main/validation/v1.7.0/qualification/README.md):
  Stage G/G7 release preparation, security closure and lifecycle evidence.
- [Issues](https://github.com/wzhoulab/SOP-GEO-002/issues) are the support route.
  Share the concise terminal/Doctor report and relevant small records; do not
  upload FASTQs or unrelated user data.

Maintainers build from the tagged source using
`scripts/build_release_bundle.sh /absolute/output-directory`. Tests and
`validation/` remain in the source repository; they are not installed runtime
requirements or additional scientific authorities.
