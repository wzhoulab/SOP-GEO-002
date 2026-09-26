# Installation and runtime

**Current source note (v1.5.0 Stage D candidate):** The following v1.2.0
asset and qualification instructions describe the existing Formal product.
The current source builds a v1.5.0 candidate with one lifecycle source at
`lifecycle/lifecycle.py`, installed through the extracted bundle command.
Candidate commands and status are in the root README; Stage D evidence is in
`validation/stage_d/`. No v1.5.0 Formal asset or platform qualification is
asserted here.
The Stage D candidate supplies a one-time extracted-bundle `--upgrade --from`
route from Home for an isolated intact v1.2.0 installation: the old installed
lifecycle requires its historical uninstall shell and cannot consume the
new shell-free bundle. The candidate lifecycle validates and removes that
old manifest-owned shell in its upgrade transaction.
Candidate uninstall uses its retained lifecycle and ownership controls without
importing ordinary runtime payload. Missing ordinary files are permitted;
changed files, redirected paths, and missing or invalid controls still stop
removal. A caught deletion failure or interruption restores the controls for
a subsequent confirmed `SOP-GEO-002 --uninstall` retry. User results and
unlisted content remain preserved. Other lifecycle actions still load the
exact product preflight module; the declared host support boundary is unchanged.

SOP-GEO-002 v1.2.0 is formally released as one platform-independent archive
and matching sidecar:

```text
SOP-GEO-002-v1.2.0.tar.gz
SOP-GEO-002-v1.2.0.tar.gz.sha256
```

The two files must come from the same formal GitHub Release:
<https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.2.0>. Do not use
GitHub's automatically generated Source archive. Verify the archive from its
containing directory with
`sha256sum` on WSL and
`shasum -a 256` on native macOS. WSL x86_64 and native macOS arm64 (Apple
Silicon) are the supported platforms. Qualification uses the recorded direct
and inherited evidence in the validation report: the prior candidate supplied
the WSL nine-SRR and native macOS selected-GSM deliveries, while the formally
published archive received focused dependency, installation, and package-
identity checks. The final archive is not represented as a second full
two-platform FASTQ delivery merely because it is platform-independent.

## Host responsibilities

The host provides and owns the operating system, Python `>=3.11`, R/Rscript,
Java, Nextflow, GNU wget, a `md5sum` executable supporting `md5sum -c`, a
`date` command compatible with the frozen Nextflow task wrapper's
`date +%s%3N` millisecond output, host R libraries, and any existing host
caches. GEO-002 does not install, upgrade, or remove host runtimes, host
package managers, caches, or shared R libraries. It does not ship a runtime
binary, Conda environment, Nextflow cache, or GNU coreutils.

Stage A development removes the requirement that the host Nextflow cache
directory already exist. Preflight passes the ordinary host cache location
(or `SOP_GEO_002_NXF_HOME`) to the resolved host runtime, which may initialize
its own cache. An existing file at that location is rejected. GEO-002 does
not precreate a cache, install a framework fallback, or upgrade Nextflow.

Preflight resolves the actual executable or R library path, runs a minimal
capability probe, records the observed version, and gives an actionable error
when a required capability is missing. Python's standard library supplies
GEO-002's UTC epoch milliseconds. The frozen Nextflow task wrapper separately
requires a host `date` implementation whose `date +%s%3N` result is a
13-digit millisecond value. GNU coreutils 9.11 is the implementation observed
on the WSL and native macOS qualification hosts; this does not claim that
other compatible implementations have been qualified, and GEO-002 does not
install `date` or coreutils.
The supported Python policy is a numeric minimum of `3.11` with no maximum
version gate or tested-minor whitelist. Python 3.9 and 3.10 users must choose a
supported host interpreter themselves; GEO-002 does not install or switch one.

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

For a formal release installation, use the matching archive and sidecar. From
the extracted top-level bundle directory, run:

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

For the v1.2.0 Formal command, the `--from` path must be absolute. The v1.5.0
candidate also accepts a path relative to Home. Without `--from`, upgrade
searches the current directory according to the installed lifecycle contract.
Upgrade and
uninstall remain manifest-controlled operations: they do not remove formal
results under `~/Lab_Project`, shared R libraries, host runtimes, or host
caches.

The v1.2.0 release removes fixed total-count and 10 GiB acquisition gates.
It still admits a run only when its exact metadata,
direct-FTP expected artifacts, checksums, no-clobber rules, and conservative
free-space estimate pass. The estimate is a conservative admission condition,
not a peak-use or full-run capacity guarantee.

## Runtime checklist and BENEDICT template

The release carries the authoritative runtime checklist in
`config/product_dependencies.tsv`. The reusable BENEDICT structure has four
columns: `component`, `command`, `min_version`, and `notes`. `component` is a
unique stable dependency key; `command` is the bare command entry point,
without arguments or shell expressions; `min_version` is the SOP's numeric
minimum support policy; and `notes` records additional functional requirements
or usage context for people and future tooling. Notes are not executable rule
language.

All rows in this table are required host-provided capabilities. An empty
`min_version` means that the capability remains required but no numeric lower
bound is declared; it does not mean that the dependency is optional. Values do
not express a maximum, version range, or tested-version whitelist. The table
does not record bundle identities or fixed workflow parameters. Those remain in
`config/fetchngs_provenance.tsv`, the existing route override, and the current
controller expectations; the fixed `host` profile and `ftp` download method
remain unchanged. SOPHIA may later extract this format for checking or
installation; this release does not create or modify SOPHIA. SOPHIA may later
use these records, but no runtime package-management interface or automatic
runtime upgrade is implemented here.

The Python lower bound is `3.11`. Its notes retain the required standard-
library epoch-millisecond probe; the Nextflow notes also record the frozen
task wrapper's host `date +%s%3N` requirement, whose output must be a 13-digit
millisecond value. The current recorded support lines are R `>=4.1` for the
direct GEOquery dependency, Java `>=17`, Nextflow `>=25.10.7`, and GNU Wget
`>=1.20.1`. The Nextflow product line is a conservative GEO-002 support
policy; the vendor configuration declares an upstream syntax floor of
`>=23.04.0`, which is not a promise that every intermediate release is
qualified. Python `3.11` is the product policy and is not claimed as a floor
introduced by the epoch API. The current test versions are recorded in the
Stage 2 validation report. MD5 has no numeric lower bound, but the actual
`md5sum -c` capability is required. R package requirements remain in
`config/r_dependencies.tsv`; they are not duplicated in the top-level
checklist.

### What the product actually checks

The declared floors are the approved support policy, not a claim that every
minimum is numerically probed at run time. Current behavior:

- **Python** — a numeric `>= 3.11` check is enforced before scientific work.
- **Rscript, Java, Nextflow, GNU-wget, MD5** — the executable capability is
  required by preflight and is probed for presence/functional use; a missing
  capability fails closed. GNU wget compatibility is validated against the
  frozen transfer constraint at acquisition.
- **R packages** — loaded through the API probes in `config/r_dependencies.tsv`;
  missing declared packages may be installed by `--maintain`.
- The R, Java and Nextflow numeric floors above are documented support floors.
  They are not independently re-verified as exact minimum versions merely
  because they are declared. Do not present a declared but unchecked floor as
  verified, and do not change a support floor to match a development host.

`--maintain` may install missing declared R packages in the active host R
library and, only when `SOP_GEO_002_MAINTAIN_UPGRADE=1` is set, request updates;
it also performs an upstream candidate check that needs network access. It does
not activate a candidate or change the installed release. Its terminal summary
and the `maintenance_report.tsv` under the printed report root record the actual
component results, including failures or unavailable checks.

## Isolated candidate source diagnosis

The existing R engine source route honors `SOP_GEO_002_ROOT` for modules. It now
also honors the existing Python `SOP_GEO_002_FORMAL_ROOT` output setting, so the
R invocation and downstream delivery consumers use the same absolute output
root. A relative path or existing file is rejected. Source diagnosis from an
isolated output root does not prove the installed payload. Stage D uses a
task-owned candidate Home, bundle and output root for installed-entry evidence
while preserving the active Formal installation.

```bash
cd ~
SOP_GEO_002_ROOT=/absolute/path/to/SOP-GEO-002 \
SOP_GEO_002_FORMAL_ROOT=/absolute/path/to/isolated-validation-output \
Rscript /absolute/path/to/SOP-GEO-002/SOP_GEO_002_v1.5.0.R GSE268256
```

The engine filename identifies this candidate source, not a Formal release.
Source diagnosis still follows the ordinary discovery, identity,
selection, acquisition authorization and integrity path. Component or cancelled
runs do not establish complete acquisition.
