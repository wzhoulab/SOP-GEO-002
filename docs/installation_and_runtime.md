# Installation and runtime

SOP-GEO-002 v1.1.0 is distributed as one platform-independent archive and
sidecar:

```text
SOP-GEO-002-v1.1.0.tar.gz
SOP-GEO-002-v1.1.0.tar.gz.sha256
```

The two files must come from the same official GitHub Release. Do not use
GitHub's automatically generated Source archive. Verify the archive from its
containing directory with `sha256sum` on WSL and
`shasum -a 256` on native macOS. The supported and technically qualified
platforms are `WSL x86_64` and `native macOS arm64 (Apple Silicon)`.

## Host responsibilities

The host provides and owns the operating system, Python 3, R/Rscript, Java,
Nextflow, GNU wget, an MD5 utility, host R libraries, and any existing host
caches. GEO-002 does not install, upgrade, or remove host runtimes, host
package managers, caches, or shared R libraries. It does not ship a runtime
binary, Conda environment, Nextflow cache, or GNU coreutils.

Preflight resolves the actual executable or R library path, runs a minimal
capability probe, records the observed version, and gives an actionable error
when a required capability is missing. Python's standard library supplies UTC
epoch milliseconds; GNU `date` and coreutils are not required.

The declared R packages are managed in the active host R library under the
existing compatibility policy. Formal execution may install missing declared
packages and resolver-required dependencies without upgrading an already
compatible package. An incompatible installed package stops with a clear
`SOP-GEO-002 --maintain` recommendation. `--maintain` may install missing
declared packages and may update declared packages only under its explicit
maintenance authorization; it never upgrades R or changes the Bioconductor
release line.

The frozen fetchngs 1.12.0 projection runs through the product-owned local
route configuration. GEO-002 removes inherited route-changing `NXF_*` state
and sets `NXF_SYNTAX_PARSER=v1` in the child environment for that projection.
Users do not need to export this variable.

## Install

Download both canonical assets manually from the same official release. From
the extracted `release/1.1.0` directory, run:

```bash
./SOP-GEO-002 --install
```

The bundle-root launcher validates the archive manifest, payload checksums,
and ownership before staging the versioned release under
`$HOME/.local/share/SOP-GEO-002`. After installation, put
`$HOME/.local/bin` on `PATH` and run installed commands from `~`.

## Runtime and maintenance

```bash
SOP-GEO-002 GSE<number>
SOP-GEO-002 GSE<number> --resume
SOP-GEO-002 --doctor
SOP-GEO-002 --maintain
```

`--doctor` is read-only. `--maintain` checks the current installation,
capabilities, declared R packages, and bundled fetchngs projection without a
GSE acquisition. It may install missing declared R packages and may perform
declared-package updates only when explicitly authorized for maintenance. A
compatible installed package is reused without automatic upgrade.

Upgrade requires one unified archive with a version higher than the active
release:

```bash
SOP-GEO-002 --upgrade --from /absolute/path/to/archive.tar.gz
```

The `--from` path must be absolute. Without `--from`, upgrade searches the
current directory according to the existing lifecycle contract. Upgrade and
uninstall remain manifest-controlled operations: they do not remove formal
results under `~/Lab_Project`, shared R libraries, host runtimes, or host
caches.
