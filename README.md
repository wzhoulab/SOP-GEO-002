# SOP-GEO-002 v1.2.0

This development branch implements Stage B of issue #12. It is not a new release
or scientific acceptance. Stage A added scoped member/library evidence
for bulk observation, conventional transcriptome measurement and short reads,
including precisely linked official SRA/ENA facts before selection. Stage B adds
the automatic producer BRS-001 handoff beside delivered supported short-read
FASTQs and aligns the producer readiness summary with the conditional UMI and
strand semantics. Eligibility does not guarantee public FASTQs. See the
[scientific contract](docs/scientific_contract.md),
[Stage A evidence](validation/stage_a/implementation_and_evidence.md) and the
[BRS-001 handoff field guide](docs/brs_handoff.md).
The installed Formal v1.2.0 and its historical support claims remain separate.

## 1. What SOP-GEO-002 does

SOP-GEO-002 accepts one GEO Series accession (`GSE<number>`) and produces an
auditable public bulk RNA-seq FASTQ delivery. GEO/GEOquery establishes the
complete GSM roster and sample semantics, SRA establishes SRX-SRR identity,
ENA supplies direct FASTQ facts, and the bundled fetchngs projection executes
only the approved exact SRR set.

The product delivers FASTQ files and their evidence. It does not perform QC,
alignment, quantification, or other downstream analysis.

## 2. Supported scope

The v1.2.0 release preserves the v1.1.0 scientific scope. It is formally
released as one platform-independent archive for WSL x86_64 and native macOS
arm64 (Apple Silicon), on the direct and inherited qualification evidence
recorded in the formal release identity. The final archive received focused
dependency, installation, and package-identity checks; it is not represented
as a second full two-platform FASTQ delivery. The scope is one GSE per run,
with the frozen GEO -> GSM -> SRX -> SRR -> FASTQ identity chain and supported
`SINGLE` or `PAIRED` delivery objects. GSM selection is the selection
authority, and the approved SRR file is an exact sorted set: fetchngs cannot
add, remove, or reinterpret those SRRs.

The only download route is ENA direct `.fastq.gz` over FTP through the bundled
fetchngs 1.12.0 projection. SRA conversion, Aspera, supplementary-file
fallback, and other routes are not available. The host provides R, Python
`>=3.11`, Java, Nextflow, GNU wget, MD5, a `date` command compatible with the
frozen Nextflow task wrapper's `date +%s%3N` output, and the required R
packages; the
bundle does not contain or install those runtimes. Python 3.9 and 3.10 are
outside this revision's support range, and the product does not change the
host's global interpreter.

This release removes the former fixed total limits on
approved SRRs, expected FASTQ objects, and expected download bytes. It retains
the exact approved set, expected-artifact, direct-FTP, checksum, completeness,
no-clobber, and real free-space gates. The prior v1.1.0 assets and historical
records retain their original identity.

The formal release assets are downloaded from the same GitHub Release:

```text
SOP-GEO-002-v1.2.0.tar.gz
SOP-GEO-002-v1.2.0.tar.gz.sha256
```

Release page: <https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.2.0>

Download the archive and its matching sidecar from that release. Do not use
GitHub's automatically generated Source archive as the product bundle. Use
`sha256sum` on WSL and `shasum -a 256` on native macOS.

## 3. Quick Start

For a formal release install, place the two downloaded assets in
`~/Downloads/SOP-GEO-002-v1.2.0/` and run the following from the canonical
home directory. For this private repository, obtain the assets through an
authenticated GitHub download.

```bash
cd ~
cd ~/Downloads/SOP-GEO-002-v1.2.0

# WSL x86_64:
sha256sum -c SOP-GEO-002-v1.2.0.tar.gz.sha256

# native macOS arm64 (Apple Silicon):
shasum -a 256 -c SOP-GEO-002-v1.2.0.tar.gz.sha256

cd ~
tar -xzf ~/Downloads/SOP-GEO-002-v1.2.0/SOP-GEO-002-v1.2.0.tar.gz
cd ~/SOP-GEO-002-v1.2.0
./SOP-GEO-002 --install

export PATH="$HOME/.local/bin:$PATH"
cd ~
SOP-GEO-002 --doctor
SOP-GEO-002 GSE148465
```

Run the checksum command for the current platform. The extracted top-level
`SOP-GEO-002` is the bundle-root installer: it validates and
stages the release. It is not the installed acquisition command.

## 4. Common commands

Run installed commands from `~` unless a command says otherwise.

| Command | Purpose |
| --- | --- |
| `./SOP-GEO-002 --install` | Install the extracted top-level bundle directory. |
| `SOP-GEO-002 GSE<number>` | Discover, resolve, acquire, reconcile, and publish one GSE. |
| `SOP-GEO-002 GSE<number> --resume` | Resume one validated unfinished occurrence. |
| `SOP-GEO-002 --resume` | Resume when the retained occurrence identifies the GSE. |
| `SOP-GEO-002 --doctor` | Show the most recent retained failure/stop and a brief cause, read-only. |
| `SOP-GEO-002 GSE<number> --doctor` | Show the most recent retained failure for one GSE. |
| `SOP-GEO-002 --maintain` | Run installation/runtime checks, R-package maintenance, an upstream candidate check, and a recent-stop summary; prints a readable result and report location. |
| `SOP-GEO-002 --upgrade` | Upgrade from the single newer archive found in the current directory. |
| `SOP-GEO-002 --upgrade --from /absolute/path/to/archive.tar.gz` | Upgrade from one explicitly selected absolute-path archive; it must have a higher version than the active release. |
| `SOP-GEO-002 --version` | Show the installed version and identity when available. |
| `SOP-GEO-002 --help` | Show command usage. |
| `SOP-GEO-002 --uninstall` | Remove only manifest-owned product installation paths. |

The bundle-root and installed launchers have separate responsibilities:

| Launcher | Responsibility |
| --- | --- |
| `./SOP-GEO-002` at the extracted bundle root | Validate and install the bundle with `--install`. |
| `$HOME/.local/bin/SOP-GEO-002` | Run acquisition, resume, Doctor, maintenance, upgrade, version/help, and uninstall operations against the installed release. |

`--help`, `--version` and `--doctor` are accepted only from your home
directory; run `cd ~` first. `--maintain` may install missing declared R
packages in the active host R library (and requests updates only when
`SOP_GEO_002_MAINTAIN_UPGRADE=1` is set); it also performs a network upstream
candidate check. It does not upgrade R, change the Bioconductor release line,
activate a candidate, or run a GSE acquisition.
`--upgrade --from` requires an absolute path and a single higher-version
unified archive; the transaction remains manifest-controlled.

## 5. Where to go after a run

Formal output is rooted at:

```text
~/Lab_Project/Public_GEO_RNAseq_FASTQ/<GSE_ACCESSION>/
```

Each formal result uses these six directories:

| Directory | Contents |
| --- | --- |
| `00_source/` | Retained source and metadata-validation evidence, including machine command records when present. |
| `01_metadata/` | GEO metadata, GSM selection, identity observations, identity projections, and library metadata. |
| `02_fastq/` | Published FASTQ delivery objects and the `BRS001_handoff.tsv` producer handoff. |
| `07_reports/` | Runtime and delivery reports. |
| `08_logs/` | Attempt logs, Nextflow logs, and execution configuration evidence. |
| `09_manifest/` | Approved-set, accession, expected-artifact, reconciliation, completeness, readiness, workflow, configuration, and run-summary records. |

The product publishes formal results only after the applicable expected-
artifact, reconciliation, completeness, publication, and no-clobber gates
pass. User data and shared host libraries remain outside the product-owned
installation lifecycle.

## 6. How to read the output

The identity hierarchy is:

```text
GSE -> GSM -> SRX -> SRR -> FASTQ
```

GEO supplies the complete GSE/GSM roster and GSM semantics. SRA supplies SRX
identity and SRX-SRR relationships. ENA supplies qualified direct FASTQ facts.
`01_metadata/gsm_selection.tsv` records the GSM selection authority;
`09_manifest/approved_srrs.txt` is the exact execution set.

The primary machine records use these relative paths:

- `01_metadata/sample_metadata.tsv`
- `01_metadata/gsm_selection.tsv`
- `01_metadata/identity_nodes.tsv`
- `01_metadata/identity_edges.tsv`
- `01_metadata/identity_evidence.tsv`
- `01_metadata/identity_summary.tsv`
- `01_metadata/library_metadata.tsv`
- `09_manifest/accession_manifest.tsv`
- `09_manifest/approved_srrs.txt`
- `09_manifest/expected_artifacts.tsv`
- `09_manifest/artifact_reconciliation.tsv`
- `09_manifest/delivery_completeness.tsv`
- `09_manifest/sample_readiness.tsv`
- `09_manifest/workflow_manifest.tsv`
- `09_manifest/configuration_snapshot.tsv`
- `09_manifest/run_summary.tsv`
- `02_fastq/BRS001_handoff.tsv`
- `README.md`

`COMPLETE`, `PARTIAL`, `NONE`, and `UNRESOLVED` are delivery conclusions
recorded by the formal completeness and manifest records. `BRS_READY` is a
producer-readiness projection derived from the retained producer metadata and
delivery evidence; it is not BRS intake acceptance and does not alter FASTQ
publication. `02_fastq/BRS001_handoff.tsv` is the producer handoff to SOP-BRS-001:
one row per complete delivered physical unit, with the actual files, linked
GEO/SRA/ENA identities, declared organism/assay, and SE/PE layout. Its columns
and examples are documented in the [field guide](docs/brs_handoff.md). A
published FASTQ is a delivered data object, not a QC, alignment, or
quantification result.

## 7. More help and version identity

The bundled user documents are:

- [Scientific contract](docs/scientific_contract.md)
- [GEO discovery](docs/geo_discovery.md)
- [Identity resolution](docs/identity_resolution.md)
- [Download and delivery](docs/download_delivery.md)
- [BRS-001 handoff](docs/brs_handoff.md)
- [Architecture decisions](docs/architecture_decisions.md)
- [Installation and runtime](docs/installation_and_runtime.md)

Validation records are repository-only evidence and are not included in the
release archive.

`SOP-GEO-002 v1.0.0` is the formal historical release baseline. v1.1.0 is
the prior product baseline. The v1.2.0 release carries the frozen scientific,
identity, artifact, reconciliation, publication, and no-clobber contracts plus
three published revisions: removal of fixed acquisition-total gates, Python
`>=3.11` support with the related compatibility fixes, and the BENEDICT
four-column host dependency checklist. The formal publication identity is
recorded in [validation/v1.2.0_formal_release_identity.md](validation/v1.2.0_formal_release_identity.md).

This repository documentation was corrected after publication. The original
tagged archive and sidecar were not replaced; users who inspect the installed
package may still see the earlier development-stage wording described by that
erratum.
