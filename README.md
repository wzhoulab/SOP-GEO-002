# SOP-GEO-002 v1.7.0 development candidate

SOP-GEO-002 accepts one public GEO Series accession (`GSE<number>`), identifies
member libraries that meet its **bulk RNA-seq, conventional broad-transcriptome,
short-read** contract, and delivers supported public direct-archive FASTQ files
with their GEO → GSM → experiment → run → file relationships. It also supplies
library metadata, a result README, and a BRS-001 producer handoff for complete
physical sequencing units. It does not perform sequencing, QC, alignment,
quantification, or downstream BRS intake.

**Current Formal:** SOP-GEO-002 v1.6.2, published as
[SOP-GEO-002 v1.6.2](https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.6.2).
The official bundle and checksum are `SOP-GEO-002-v1.6.2.tar.gz` and its
matching `.sha256` sidecar. v1.6.1 and earlier remain immutable historical
releases. The [scientific contract](docs/scientific_contract.md) defines the
exact scope; [CHANGELOG](CHANGELOG.md) explains the v1.6.2 changes. Updating
software does not alter existing results or automatically rerun earlier studies.

**This tree is an unreleased v1.7.0 development candidate (Stage F).** It
carries the accepted Stage E scientific repairs and exists only for the
installed-candidate validation recorded in
[issue #40](https://github.com/wzhoulab/SOP-GEO-002/issues/40). It is **not**
published, **not** tagged, **not** an upgrade route, and **not** supported
product: no formal release, support or platform claim applies to it, and
Current Formal stays v1.6.2 until a separately authorized release Stage
qualifies and publishes a v1.7.0 archive. Install it only into an isolated
candidate HOME, never over an active user installation.

v1.6.2 is an evidence, documentation and version/packaging closeout over
v1.6.1: it makes the second-round, independently accepted target-positive
1,000-GSE reference and the full stress test measured with the exact installed
v1.6.1 Formal the principal validation evidence, and reconciles the validation
navigation, version identity and user documentation. It changes **no**
scientific behavior, contract, supported acquisition route or platform scope,
and it does not repair the known unfixed defects disclosed in the validation
evidence.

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

**Platform evidence:** Formal support is qualified for **WSL2 x86_64** and
**native macOS arm64**. The accepted v1.6.0 qualification ran the exact
installed v1.6.0 payload on both platforms, including real supported
acquisition, the installed v1.5.1 → v1.6.0 lifecycle upgrade, accepted-success
work-root cleanup and real byte-level progress. The v1.6.1 release inherits that
qualification for the unchanged runtime, packaging and acquisition components.
Its changed scientific module was verified through the focused installed
v1.6.1 Candidate runs recorded in `validation/candidate_focused_execution.tsv`
and the release-closeout install/upgrade checks; no fresh macOS arm64
re-execution of the v1.6.1-specific corrections is claimed. The v1.6.2 release
changes only validation evidence, documentation, version and packaging
metadata, so the unchanged runtime, science and acquisition components inherit
that same qualification; the v1.6.1 → v1.6.2 install/upgrade route is
focused-verified on WSL2 x86_64 as recorded in the v1.6.2 release closeout.
The portable
archive is a packaging format, not evidence of universal platform support.
Native Linux is not established as a separate supported profile, and native
Windows, Rosetta-only x86 execution and universal portable-host support are not
claimed. See the exact identities and limits in the
[v1.6.2 release closeout record](validation/v1.6.2_release_closeout.md),
the historical
[v1.6.1 release closeout record](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.6.1/validation/v1.6.1_release_closeout.md),
the
[v1.6.0 release closeout record](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.6.0/validation/v1.6.0_release_closeout.md)
and the
[v1.6.0 Stage C qualification record](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.6.0/validation/v1.6.0_stage_c_qualification.md).

## Quick Start

This candidate is not downloaded from a release. Build and install the exact
candidate bundle from the Stage F source tree, into an isolated candidate HOME:

```bash
cd <stage-f-source-tree>
scripts/build_release_bundle.sh /path/to/dist
sha256sum -c /path/to/dist/SOP-GEO-002-v1.7.0.tar.gz.sha256
export CANDIDATE_HOME=/path/to/candidate-home          # never your active HOME
mkdir -p "$CANDIDATE_HOME"
tar -xzf /path/to/dist/SOP-GEO-002-v1.7.0.tar.gz -C "$CANDIDATE_HOME"
cd "$CANDIDATE_HOME/SOP-GEO-002-v1.7.0"
HOME="$CANDIDATE_HOME" ./SOP-GEO-002 --install
cd "$CANDIDATE_HOME"
export PATH="$CANDIDATE_HOME/.local/bin:$PATH"
HOME="$CANDIDATE_HOME" SOP-GEO-002 --version
SOP-GEO-002 --doctor
SOP-GEO-002 GSE203518
```

`SOP-GEO-002 --version` prints exactly `SOP-GEO-002 1.7.0` for this candidate
(the installed v1.6.2 Formal prints `SOP-GEO-002 1.6.2`). This install path
is for a new installation. If an earlier release is already installed, use the
upgrade instructions below. The example GSE is a real study, not a promise of a
fixed current size. Review eligible GSMs and select the required subset;
`All`/`A` selects all offered eligible members. The final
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

## Upgrade from an earlier release, and uninstall

The directly qualified current route is an installed v1.6.1 → exact v1.6.2
archive, exercised through the installed command for this release:

```bash
cd ~
SOP-GEO-002 --upgrade --from "$HOME/Downloads/SOP-GEO-002-v1.6.2/SOP-GEO-002-v1.6.2.tar.gz"
SOP-GEO-002 --version
```

The historical v1.6.0 → v1.6.1 route is recorded in the v1.6.1 release
closeout, and the v1.5.1 → v1.6.0 route remains the documented step for older
installations (see the v1.6.0 release record for its platform evidence). Older
releases follow their already qualified historical steps rather than an
untested direct jump. From v1.5.0, first upgrade to v1.5.1 with the installed
command, then apply the v1.6.0 upgrade, then the installed v1.6.1 upgrade, then
the v1.6.2 upgrade above. From
v1.2.0, first download, verify and extract the v1.5.1 archive **without running
`--install` over the old installation**, and invoke the extracted v1.5.1 entry
by absolute path while in Home:

```bash
cd ~
"$HOME/Downloads/SOP-GEO-002-v1.5.1/SOP-GEO-002-v1.5.1/SOP-GEO-002" \
  --upgrade --from "$HOME/Downloads/SOP-GEO-002-v1.5.1/SOP-GEO-002-v1.5.1.tar.gz"
SOP-GEO-002 --version
```

That extracted-bundle migration route is necessary for the retired v1.2.0
layout because the old installed lifecycle cannot consume the newer package
without its retired uninstall shell; the v1.5.0 → v1.5.1 and v1.5.1 → v1.6.0
archive upgrades through the installed command are historical release-closeout
evidence. After migration, use the installed command for future upgrades.
Same-version identical content returns already current; different content at
the same version and downgrades are refused. Direct migration from other old
versions to v1.6.2 is not newly qualified here.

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
- [Validation navigation](validation/README.md): the second-round, accepted
  target-positive 1,000-GSE reference and the full stress test measured with
  the exact installed v1.6.1 Formal (fixed-denominator metrics, the corrected
  43/38/5 exclusion subtypes, and the disclosed non-target false-approval and
  frozen-set risk with zero read transfers), together with the first-round
  v1.6.0-measured evidence, its v1.6.1 corrections, the v1.6.1 release
  closeout, and the historical v1.6.0 and earlier release records.
- The second-round evidence covers 1,000/1,000 installed observations and
  performed no read-file transfer; 159 confirmed non-target member units were
  nevertheless approved (129 of them entering frozen expected sets, 211
  expected FASTQ objects in 12 GSEs), and this known risk is **not repaired**
  by this release. The first-round 1,000-GSE cohort contains member decisions,
  declared file references and
  the measured comparison. It performed no read-file transfers. 232
  evidence-qualified product-defect rows remain unfixed, 42 known reference
  labels are incorrect inside the intentionally retained frozen reference,
  and 8,697 discrepancy rows retain unresolved ownership; these are recorded
  per member in `validation/` rather than hidden. The reference is not an
  infallible external gold standard.
- [Issues](https://github.com/wzhoulab/SOP-GEO-002/issues) are the support route.
  Share the concise terminal/Doctor report and relevant small records; do not
  upload FASTQs or unrelated user data. Version-specific historical evidence
  remains attached to its original identity.

Maintainers build from the tagged source using
`scripts/build_release_bundle.sh /absolute/output-directory`. Tests and
`validation/` remain in the source repository; they are not installed runtime
requirements or additional scientific authorities.
