# SOP-GEO-002 v1.5.0 development candidate

SOP-GEO-002 takes one public GEO Series accession (`GSE<number>`), identifies
member libraries that meet its bulk RNA-seq, conventional transcriptome, and
short-read contract, and can deliver supported direct-archive FASTQ files with
an auditable GEO → GSM → experiment → run → file relationship. It does not
sequence, perform QC, align, quantify, or accept a downstream BRS result.
Scientific meaning and exclusions are defined in the [scientific contract](docs/scientific_contract.md).

**Release status:** This v1.5.0 source and any bundle built from it are a
Stage D development/qualification candidate. The currently installed Formal
product is v1.2.0. Candidate verification does not expand Formal support or
replace previously accepted results. Stage D progress and limitations are
recorded in [issue #14](https://github.com/wzhoulab/SOP-GEO-002/issues/14)
and [repository validation](https://github.com/wzhoulab/SOP-GEO-002/tree/dev/v1.5.0-stage-d/validation/stage_d).

## Supported task and requirements

The input is one uppercase GSE accession. GEO establishes the GSM roster;
linked official SRA and ENA records provide experiment, run, and supported
file facts. Selection is at GSM scope. A scientifically eligible library can
still lack a public supported FASTQ route. Mixed studies retain separate member
judgments, and a review stop is not treated as an exclusion or a delivery.
See [identity resolution](docs/identity_resolution.md) and
[delivery](docs/download_delivery.md) for the exact records and gates.

The bundle includes the product code and controlled fetchngs 1.12.0 projection.
The host supplies R and the declared R packages, Python >=3.11, Java,
Nextflow, GNU wget, MD5, and the required `date` behavior. The product checks
Python numerically and probes other declared capabilities by their implemented
presence/function checks; it does not install shared runtimes. See
[installation and runtime](docs/installation_and_runtime.md) and
[`product_dependencies.tsv`](config/product_dependencies.tsv). Existing Formal
platform claims remain bound to the v1.2.0 artifact and its accepted evidence;
Stage D does not yet establish v1.5.0 WSL or macOS qualification.

## Quick Start: current Formal v1.2.0

Obtain `SOP-GEO-002-v1.2.0.tar.gz` and its matching `.sha256` sidecar from the
[Formal v1.2.0 release](https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.2.0).
Use the release assets, not GitHub's automatically generated source archive.
The following commands assume both files are in `~/Downloads/SOP-GEO-002-v1.2.0/`:

```bash
cd ~/Downloads/SOP-GEO-002-v1.2.0
sha256sum -c SOP-GEO-002-v1.2.0.tar.gz.sha256  # macOS: shasum -a 256 -c ...
cd ~
tar -xzf ~/Downloads/SOP-GEO-002-v1.2.0/SOP-GEO-002-v1.2.0.tar.gz
cd ~/SOP-GEO-002-v1.2.0
./SOP-GEO-002 --install
cd ~
export PATH="$HOME/.local/bin:$PATH"
SOP-GEO-002 --version
SOP-GEO-002 GSE<number>
```

Replace `GSE<number>` with the accession for the task. Review the discovered
member evidence and proposed GSM selection before authorizing acquisition.
The existing Formal installation and its exact command behavior are described
by that release's own README; the v1.5.0 commands below are candidate behavior.

## v1.5.0 candidate build and use

For development qualification, build from this source revision and use an
isolated task-owned Home. `scripts/build_release_bundle.sh` writes the candidate
archive, checksum, and inventory to the specified output directory. The
archive has not been published as a Formal asset.

```bash
./scripts/build_release_bundle.sh /absolute/task-owned/dist
export HOME=/absolute/task-owned/home
cd /absolute/task-owned/dist
sha256sum -c SOP-GEO-002-v1.5.0.tar.gz.sha256
cd /absolute/task-owned/home
mkdir -p bundle
cd bundle
tar -xzf /absolute/task-owned/dist/SOP-GEO-002-v1.5.0.tar.gz
cd SOP-GEO-002-v1.5.0
./SOP-GEO-002 --install
cd /absolute/task-owned/home
.local/bin/SOP-GEO-002 --version
.local/bin/SOP-GEO-002 --help
.local/bin/SOP-GEO-002 GSE<number>
```

Set `HOME` to that task-owned Home before invoking the candidate. The bundled
installer runs from the extracted bundle root; installed commands run from Home.
Its routine invocation first discovers GEO and official linked metadata,
then displays the selected scope and expected file count. `Proceed [P]`
authorizes acquisition; `Quit [Q]` cancels and removes only that invocation's
preauthorization work. Do not use a candidate to overwrite an existing Formal
result.

To qualify an upgrade from an intact v1.2.0 installation in an **isolated
task-owned Home**, invoke the extracted candidate command by absolute path
while the caller is in that Home:

```bash
cd /absolute/task-owned/home
/absolute/task-owned/bundle/SOP-GEO-002-v1.5.0/SOP-GEO-002 \
  --upgrade --from /absolute/task-owned/dist/SOP-GEO-002-v1.5.0.tar.gz
```

The installed v1.2.0 lifecycle cannot consume the candidate's shell-free
bundle layout. This one-time route dispatches the new bundle's single lifecycle
component and validates the old owned installation; it is not a Formal upgrade
instruction. After migration, the installed command handles later upgrades.

## Result and safe next action

For a published candidate delivery, open
`~/Lab_Project/Public_GEO_RNAseq_FASTQ/<GSE>/README.md` first. It explains the
recorded outcome, Methods draft, usable files, selected-scope coverage, and
limitations. The canonical machine records remain alongside the delivery. A
complete physical FASTQ unit can appear in `02_fastq/BRS001_handoff.tsv`; the
11-column handoff is producer evidence, not BRS acceptance. Incomplete or
withheld units are not runnable rows.

`SUCCESS` does not by itself assert that a FASTQ was published: a valid empty
result is possible. `PARTIAL` means only recorded complete units are usable;
`NONE` means no usable file unit. A review stop or failed transfer requires the
recorded reason and evidence, not an inferred biological exclusion. Use
`SOP-GEO-002 --doctor` from Home to inspect the latest retained stop; do not
reset an exhausted acquisition attempt. The result README and
[BRS handoff guide](docs/brs_handoff.md) give the next scientific action.

## Candidate commands and maintenance

```text
SOP-GEO-002 --help
SOP-GEO-002 --version
SOP-GEO-002 GSE<number>
SOP-GEO-002 GSE<number> --resume
SOP-GEO-002 [GSE<number>] --doctor
SOP-GEO-002 --maintain
SOP-GEO-002 --upgrade [--from /absolute/or/Home-relative/archive.tar.gz]
SOP-GEO-002 --uninstall
```

Run installed commands from Home. `--maintain` may install missing declared R
packages in the selected host library and checks actual runtime/projection and
upstream candidate state; inspect its report and side effects before treating a
component as healthy. Upgrade requires an intact managed installation and an
exact newer candidate archive. Uninstall asks for one Y/N confirmation and
preserves results under `~/Lab_Project` and shared host dependencies. These
operations do not designate a Formal release.

## Documentation and development evidence

- [GEO discovery](docs/geo_discovery.md), [identity resolution](docs/identity_resolution.md),
  [delivery](docs/download_delivery.md), and [BRS producer handoff](docs/brs_handoff.md)
  describe current scientific and file responsibilities.
- [Architecture decisions](docs/architecture_decisions.md) and
  [installation and runtime](docs/installation_and_runtime.md) distinguish
  retained Formal history from candidate implementation.
- [Stage A](https://github.com/wzhoulab/SOP-GEO-002/blob/dev/v1.5.0-stage-d/validation/stage_a/implementation_and_evidence.md),
  [Stage B](https://github.com/wzhoulab/SOP-GEO-002/blob/dev/v1.5.0-stage-d/validation/stage_b/implementation_and_evidence.md),
  and [Stage C](https://github.com/wzhoulab/SOP-GEO-002/blob/dev/v1.5.0-stage-d/validation/stage_c/implementation_and_evidence.md)
  identify accepted development evidence. The
  [Formal v1.2.0 identity](https://github.com/wzhoulab/SOP-GEO-002/blob/dev/v1.5.0-stage-d/validation/v1.2.0_formal_release_identity.md)
  remains historical evidence, not a candidate claim.
