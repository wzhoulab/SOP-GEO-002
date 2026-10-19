# SOP-GEO-002 v1.7.0 installation and runtime

This document describes the v1.7.0 package lifecycle. At the time of release
preparation, **Current Formal remains v1.6.2**; the v1.7.0 archive is a
Qualified Candidate until an authorized publication and consumer readback. The
repository GitHub Releases page is the authority for current designation.

- **After v1.7.0 publication:** use the official
  `SOP-GEO-002-v1.7.0.tar.gz` and matching `.sha256` sidecar from the v1.7.0
  release. Verify with `sha256sum -c SOP-GEO-002-v1.7.0.tar.gz.sha256`.
- **Before v1.7.0 publication:** install the official v1.6.2 archive; do not
  install a local candidate as the supported Current Formal.

The [root README](../README.md#quick-start) is the primary Quick Start. The
GitHub source archive is not the installable product.

## Platform and evidence boundary

The v1.7.0 changed scientific module is qualified from the accepted installed
evidence on **WSL2 x86_64**. No fresh native macOS arm64 v1.7.0 scientific run
was performed, so macOS arm64 is not claimed as a new v1.7.0 science-qualified
platform. The portable archive is a packaging format, not a universal-platform
claim. Native Linux, native Windows and Rosetta-only x86 execution are not
claimed.

Formal v1.6.2 retains its historical WSL2 x86_64 and native macOS arm64
qualification for its unchanged payload. Exact historical identities are in
the source-repository
[v1.6.2 entry](https://github.com/wzhoulab/SOP-GEO-002/blob/main/validation/v1.6.2/README.md)
and
[v1.6.1 entry](https://github.com/wzhoulab/SOP-GEO-002/blob/main/validation/v1.6.1/README.md).
The v1.7.0 two-round evidence and security closure are indexed at
[v1.7.0 validation](https://github.com/wzhoulab/SOP-GEO-002/blob/main/validation/v1.7.0/README.md).

## Host responsibilities

The host provides the operating system, Python >=3.11, R/Rscript, Java,
Nextflow, GNU wget, `md5sum -c`, and a `date +%s%3N` implementation returning
13-digit milliseconds. Requirements are declared in
[`product_dependencies.tsv`](../config/product_dependencies.tsv); declared
R packages and API probes are in [`r_dependencies.tsv`](../config/r_dependencies.tsv).
The product owns its code, controlled fetchngs projection and fixed route
configuration. It ships no runtime binary, Conda environment, Nextflow cache
or GNU coreutils and does not install or remove shared runtimes or caches.

Python's >=3.11 minimum is numerically checked. R >=4.1, Java >=17, Nextflow
>=25.10.7 and GNU wget >=1.20.1 remain declared product support floors; their
presence and implemented functional probes do not constitute numeric checking
of every floor. MD5 has no numeric minimum but its capability remains required.
The Python standard library supplies product epoch milliseconds; Nextflow's
frozen wrapper separately requires the host `date` behavior above.

The host Nextflow cache path may initially be absent; the resolved host runtime
may initialize it. A file at that path is refused. GEO-002 neither precreates
the cache nor supplies a runtime fallback. In the workflow child environment,
route-changing inherited `NXF_*` values are removed and the product sets
`NXF_SYNTAX_PARSER=v1` for its controlled fetchngs 1.13.0 projection.

Routine execution can install missing declared R packages and their required
dependencies in the selected host R library, with updates disabled. Compatible
installed packages are reused; incompatible installed APIs stop with a
maintenance recommendation. This package behavior does not install R or change
the Bioconductor release line.

## Install and ownership

Run `./SOP-GEO-002 --install` from the extracted bundle root. The launcher
validates the manifest, member hashes and ownership, stages the versioned
release under `~/.local/share/SOP-GEO-002`, and publishes the stable
`~/.local/bin/SOP-GEO-002` command. Put `~/.local/bin` on PATH yourself;
shell profiles are not edited. Installed commands require Home itself.

An identical intact installation is a no-op. An older installation requires
explicit upgrade; newer versions, changed owned content and the same version
with a different identity are refused. Installation verifies program identity,
not the full scientific environment or dataset availability.

## Upgrade

After authorized v1.7.0 publication and consumer readback, the supported route
is an installed v1.6.2 → exact v1.7.0 archive through the installed command:

```bash
cd ~
SOP-GEO-002 --upgrade --from /absolute/path/to/SOP-GEO-002-v1.7.0.tar.gz
SOP-GEO-002 --version
```

`--version` then reports exactly `SOP-GEO-002 1.7.0`. The v1.6.2 → v1.7.0
candidate route was locally exercised only in isolated preparation HOMEs; that
local result is not a publication or a Current Formal transition. Before
publication, do not use a local candidate archive for a supported upgrade.

Older releases follow their already qualified historical steps; direct jumps
from other old versions to v1.7.0 are not newly qualified here.

For an intact v1.5.0 installation, download and verify v1.5.1 and upgrade with
the installed command, then follow the recorded v1.6.0/v1.6.1/v1.6.2 routes.
From v1.2.0, first download, verify and extract the v1.5.1 archive **without
running `--install` over the old installation**, and invoke the extracted
v1.5.1 entry by absolute path while in Home:

```bash
cd ~
"$HOME/Downloads/SOP-GEO-002-v1.5.1/SOP-GEO-002-v1.5.1/SOP-GEO-002" \
  --upgrade --from "$HOME/Downloads/SOP-GEO-002-v1.5.1/SOP-GEO-002-v1.5.1.tar.gz"
SOP-GEO-002 --version
```

The extracted-bundle migration route is necessary for the retired v1.2.0
layout. Same-version identical content returns already current; different
content at the same version and downgrades are refused.

## Uninstall

```bash
cd ~
SOP-GEO-002 --uninstall
```

The command validates ownership and prompts `Continue uninstall? [Y/N]`.
Y/Yes proceeds; N/No, blank input, EOF or Ctrl-C at the prompt cancels. Ordinary
payload may already be missing, but modified files, redirected paths, or invalid
or missing required ownership controls stop removal. Uninstall does not import
the ordinary runtime-preflight payload or require a scientific environment.

Verified owned files are removed individually and only empty owned directories
are removed. Results under `~/Lab_Project`, unlisted content, other SOPs,
shared libraries/runtimes, archives, sidecars and extracted bundles remain.
Caught deletion failures/interrupts retain or restore controls so the same
command can be retried after the cause is resolved. This is not a power-loss or
uncatchable-kill guarantee.

## Diagnosis and maintenance

`SOP-GEO-002 --doctor` reads the latest retained real failure or review stop;
it does not recover, repair, install or modify results. `--resume` separately
uses the existing recovery eligibility and confirmation; exhausted transfer
attempts cannot be reset by Doctor advice.

`SOP-GEO-002 --maintain` checks installation, runtime, declared R packages,
current projection and upstream candidate state. Missing declared packages may
be installed. Only `SOP_GEO_002_MAINTAIN_UPGRADE=1` requests package updates.
An inspected upstream archive is extracted only inside the maintenance
workspace and must contain one root of ordinary files/directories; absolute,
traversal, link and special members are refused.
The report records actual component results and unavailable/failed checks,
even after an early failure. An upstream workflow candidate reported `CHANGED`
is not activated and does not replace the bundled projection or product.

## Development checks

Build using `scripts/build_release_bundle.sh /absolute/output-directory`.
Source diagnosis through the R engine's existing `SOP_GEO_002_ROOT` and absolute
`SOP_GEO_002_FORMAL_ROOT` settings is distinct from installed-entry verification.
Use isolated task-owned output roots and homes. Neither source diagnosis nor a
cancelled metadata-only run establishes a complete read-file acquisition.
The four-column dependency checklist is static product configuration; observed
versions and probe results belong in run/maintenance records, not that table.
