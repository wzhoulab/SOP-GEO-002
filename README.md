# SOP-GEO-002 v1.1.0

SOP-GEO-002 accepts one GSE accession and builds the same auditable GSM
population, SRX/SRR identity set, expected FASTQ artifacts, reconciliation,
completeness, publication, and no-clobber records established by v1.0.
Selection authority remains GSM; GEO/GEOquery supplies roster and sample
semantics, SRA supplies SRX–SRR identity, ENA supplies direct FASTQ facts, and
fetchngs executes only the approved exact SRR set.

## One portable bundle

The only v1.1 product archive is:

```text
SOP-GEO-002-v1.1.0.tar.gz
SOP-GEO-002-v1.1.0.tar.gz.sha256
```

The same archive bytes and SHA-256 are used on Linux/WSL x86_64 and native Mac
Silicon. The bundle contains GEO-002 code, lifecycle code, the pinned
fetchngs 1.12.0 projection, configuration, provenance, inventory, checksums,
and minimal fixtures. It does not contain R, Python, Java, Nextflow, Conda,
GNU wget, checksum binaries, Conda environments, a container image, a
Nextflow cache, or a fetchngs Git repository.

The fetchngs projection is `vendor/fetchngs-1.12.0`, sourced from upstream
commit `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5` under the MIT license. Its
source, archive, projection policy, inventory, and SHA-256 are recorded in
`config/fetchngs_provenance.tsv` and `config/fetchngs_projection_inventory.tsv`.

## Host capabilities

Before acquisition, GEO-002 probes the actual `Rscript`, Python 3, Java,
Nextflow, GNU wget, and MD5 capability paths required by the observed call
chain. Python's standard library supplies the portable UTC epoch-millisecond
probe; GNU date/coreutils is not required. GEO-002 records versions,
executable paths/library paths, Python imports/API probes, and controlled
PATH/environment facts. For the frozen fetchngs 1.12.0 projection, GEO-002
removes inherited `NXF_*` variables and product-owned workflow subprocesses
set `NXF_SYNTAX_PARSER=v1`; this is recorded as a product authority and is not
a user prerequisite. Missing or incompatible capabilities fail with an
actionable message. GEO-002 never installs or upgrades these host runtimes and
never creates a Conda or Nextflow environment/cache.

GEOquery and Biobase are declared in `config/r_dependencies.tsv`. Formal use
installs only missing declared packages plus resolver-required dependencies,
does not automatically upgrade a compatible package, and stops with a
`--maintain` recommendation for an incompatible package. `--maintain` is the
explicit package-maintenance authorization and does not run a GSE acquisition.

## Usage

From the canonical home directory:

```bash
SOP-GEO-002 GSE148465
SOP-GEO-002 GSE148465 --resume
SOP-GEO-002 --doctor
SOP-GEO-002 --maintain
```

The acquisition route is fixed to ENA direct `.fastq.gz` through fetchngs FTP.
SRA conversion, Aspera, supplementary-file fallback, and other download
routes are unavailable. Approved SRR, fetchngs-resolved SRR, expected-artifact,
retry, reconciliation, completeness, publication, and no-clobber gates remain
unchanged.

## Lifecycle

Install the extracted bundle with `./lifecycle.py --bundle-root "$PWD" --install`.
Upgrade with
`SOP-GEO-002 --upgrade` from a directory containing exactly one newer unified
archive, or use `--upgrade --from /absolute/path/to/SOP-GEO-002-v1.1.0.tar.gz`.
The transactional lifecycle validates the current manifest and unfinished
acquisition state, stages the new release, validates the payload and launcher,
switches the active release, and then removes only manifest-proven product-
owned paths. It migrates v1.0 platform-specific installations and preserves
formal GSE results, unfinished data, shared R libraries, host runtimes, and
host caches.

Uninstall is `SOP-GEO-002 --uninstall`. It uses the active v1.1 manifest and
removes only its exact product-owned files. It never removes `~/Lab_Project`,
external R packages, or host runtimes.

## Development status

This branch is `dev/v1.1.0`. WSL implementation and qualification are the
current scope. Mac Silicon qualification is pending, and release is not
authorized by this development task.
