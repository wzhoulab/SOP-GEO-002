# SOP-GEO-002 v1.6.2 installation and runtime

This document describes SOP-GEO-002 v1.6.2, the Current Formal product. Use the
official product archive and its matching checksum from the
[v1.6.2 release](https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.6.2):

```text
SOP-GEO-002-v1.6.2.tar.gz
SOP-GEO-002-v1.6.2.tar.gz.sha256
```

The [root README](../README.md#quick-start) is the primary Quick Start. The
GitHub source archive is not the installable product. Verify the sidecar with
`sha256sum -c SOP-GEO-002-v1.6.2.tar.gz.sha256` before extracting.

## Platform and evidence boundary

The accepted installed-entry scientific, transfer and lifecycle observations
cover WSL x86_64, including scientific discovery, metadata-only file discovery,
a bounded actual transfer, installation, the exact published v1.2.0 upgrade and
uninstall. They retain their original v1.5.0 identity. The v1.5.1 closeout
inherits that unchanged functional payload evidence and separately qualifies
the exact v1.5.1 release artifact, its version identity and the v1.5.0 → v1.5.1
upgrade. The v1.6.0 Stage C qualification then ran the exact v1.6.0 payload on
real WSL2 x86_64 and native macOS arm64 and qualifies the exact v1.6.0 release
artifact, its version identity and the v1.5.1 → v1.6.0 upgrade. The v1.6.1
release inherits that v1.6.0 platform evidence for unchanged components and
focused-verifies its changed scientific module and install/upgrade route; exact
identities and conditions are in the
[v1.6.0 release closeout record](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.6.0/validation/v1.6.0_release_closeout.md),
the [Stage C qualification record](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.6.0/validation/v1.6.0_stage_c_qualification.md),
and the inherited
[v1.5.1 closeout record](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.5.1/validation/v1.5.1_release_closeout.md)
with the
[v1.5.0 release record](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.5.0/validation/v1.5.0_release_closeout.md).

The portable archive is a packaging format, not evidence of universal platform
support. Formal v1.6.2 support inherits the accepted v1.6.0 qualification for
**WSL2 x86_64** and **native macOS arm64**: the Stage C qualification ran the
exact installed v1.6.0 payload on real hardware of both platforms, including
supported acquisition, the installed v1.5.1 → v1.6.0 lifecycle upgrade,
accepted-success work-root cleanup and real byte-level progress. The v1.6.1
release changes version/lifecycle metadata and the Python science module; the
unchanged R runtime, acquisition and packaging components inherit that
qualification, while the changed module and the v1.6.0 → v1.6.1 install/upgrade
route are focused-verified on WSL2 x86_64 as recorded in
`validation/v1.6.1_release_closeout.md`. The v1.6.2 release changes only
validation evidence, documentation and version/packaging metadata, so its
runtime, science and acquisition payloads are byte-identical to v1.6.1 and
inherit the same qualification, with the v1.6.1 → v1.6.2 install/upgrade route
focused-verified on WSL2 x86_64 as recorded in
`validation/v1.6.2_release_closeout.md`. Release-host Linux checks do
not establish native Linux as another scientific support profile. The
installer's platform recognition alone does not establish qualification.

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

The directly qualified current route is an installed v1.6.1 → exact v1.6.2
archive, exercised through the installed command on WSL2 x86_64; the unchanged
lifecycle and packaging components inherit the accepted v1.6.0 native macOS
arm64 qualification:

```bash
cd ~
SOP-GEO-002 --upgrade --from /absolute/path/to/SOP-GEO-002-v1.6.2.tar.gz
SOP-GEO-002 --version
```

`--version` then reports exactly `SOP-GEO-002 1.6.2`. Older releases follow
their already qualified historical steps rather than an untested direct jump.

For an intact v1.5.0 installation, download and verify the v1.5.1 archive and
upgrade with the installed command:

```bash
cd ~
SOP-GEO-002 --upgrade --from /absolute/path/to/SOP-GEO-002-v1.5.1.tar.gz
SOP-GEO-002 --version
```

For an intact v1.2.0 installation, download, verify and extract the v1.5.1
archive, then run its extracted launcher by absolute path from Home:

```bash
cd ~
/absolute/path/to/SOP-GEO-002-v1.5.1/SOP-GEO-002 \
  --upgrade --from /absolute/path/to/SOP-GEO-002-v1.5.1.tar.gz
SOP-GEO-002 --version
```

The exact published v1.2.0 to v1.5.0 route was exercised during Stage D; the
v1.5.0 to v1.5.1 upgrade through the installed command is exercised in the
v1.5.1 closeout, the v1.5.1 to v1.6.0 upgrade is exercised in the v1.6.0
Stage C qualification and release closeout, and the v1.6.0 to v1.6.1 upgrade
is exercised in the v1.6.1 release closeout. The old installed lifecycle expects
the retired uninstall shell and cannot consume the new layout directly. The new
bundle's single lifecycle validates the old ownership record and removes the
old registered shell during upgrade. Direct upgrade from other historical
versions to v1.6.2 is not newly qualified here.

After migration, use the installed command for a later, separately released
version: `SOP-GEO-002 --upgrade --from /absolute/or/Home-relative/archive.tar.gz`.
The matching `.sha256` sidecar must be beside the archive. Without `--from`,
search is limited to Home itself; zero/multiple matches require an explicit
choice. Downgrades and same-version different-content replacement are refused.
An identical same-version archive is already current.

Upgrade protects user results, shared dependencies and unrelated content. An
unfinished resumable acquisition blocks the switch. Failure before activation
verification restores the replaced controls; cleanup failures after activation
are reported without pretending the new version was reverted. There is no
public rollback command, persistent predecessor store or crash-recovery journal.
Do not run concurrent lifecycle operations.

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
uncatchable-kill guarantee. Exact retained paths and incomplete cleanup are
reported; missing controls are not called a successful uninstall.

## Diagnosis and maintenance

`SOP-GEO-002 --doctor` reads the latest retained real failure or review stop;
it does not recover, repair, install or modify results. `--resume` separately
uses the existing recovery eligibility and confirmation; exhausted transfer
attempts cannot be reset by Doctor advice.

`SOP-GEO-002 --maintain` checks installation, runtime, declared R packages,
current projection and upstream candidate state. Missing declared packages may
be installed. Only `SOP_GEO_002_MAINTAIN_UPGRADE=1` requests package updates.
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
