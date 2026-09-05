# SOP-GEO-002 v1.2.0 Stage 2 native macOS arm64 handback

## Status

The received candidate archive completed native macOS arm64 installation,
preflight, maintenance health checks, and one authorized real GSE delivery on
Python 3.14.7. The Mac run ended `SUCCESS` / `COMPLETE` and published one
qualified FASTQ for the selected GSM.

Stage 2 is not marked complete in this handback because the authoritative Git
source history and the existing repository report
`validation/revision_scale_python_stage2.md` were not transferred to this Mac.
The source-only checks for `4fc2492`, `af1b262`, and the range from candidate
source to current HEAD therefore remain pending. This file is a handback record
to merge into that existing report after the source handoff; it is not a new
evidence schema or a substitute for the repository report.

## Received candidate identity

- Archive: `stage2-candidate-continuation/SOP-GEO-002-v1.2.0.tar.gz`
- Size: 199206 bytes
- SHA-256: `ae68b21c55c6921a7e561d652cd5fa7f8ead04f2c43f6b9f04b936799acf15ae`
- Original sidecar: matching; `shasum -a 256 -c` returned `OK`
- Tar members: 100
- Release-manifest members: 97
- Every entry in the package `SHA256SUMS` file: `OK`
- Installed portable release identity:
  `8a544e3431c550738e89b20cf85942b291ef06cbab4a1163d49cb511bc9455e1`
- fetchngs: 1.12.0 at
  `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`
- Local projection SHA-256:
  `537ac1ffe9c692cb28d079e1a0835b7cbf2dbc9e20b8515c70f93f3a59332bed`

The archive and sidecar were not modified or regenerated.

## Native host and isolated runtime

- Host: macOS 15.7.7, Darwin 24.6.0, native `arm64`
- Rosetta translation probe: not active
- Python: 3.14.7, task-exclusive Conda prefix
- R / Rscript: 4.6.1
- GEOquery: 2.80.0, loadable, API probe PASS
- Biobase: 2.72.0, loadable, API probe PASS
- Java: OpenJDK 26.0.2.1, native arm64
- Nextflow: 26.04.6
- GNU Wget: 1.25.0
- `md5sum -c`: GNU coreutils 9.11, functional probe PASS
- `date`: GNU coreutils 9.11 from the task-exclusive runtime

Python 3.14 and coreutils were installed only under the task-specific temporary
prefix. System Python, the shared Conda base, shell initialization, proxy/DNS,
and shared R packages were not modified. The isolated HOME was linked to the
existing host R user library so that already-compatible GEOquery and Biobase
could be reused without installing or upgrading them.

## Clean installation and entry checks

The archive was freshly extracted outside the received-package directory and
installed into a task-exclusive HOME with the documented top-level command:

```text
./SOP-GEO-002 --install
```

Result: `INSTALLED`. The installed manifest reports schema
`sop-geo-002-install-manifest-v2`, version and active release `1.2.0`, 97
controlled installed files, 97 bundle members, and the portable identity above.
No caller-provided `PYTHONDONTWRITEBYTECODE`, `PYTHONPATH`, or `PYTHONHOME` was
used for installation. Neither extracted nor installed payload contains
`__pycache__`, `.pyc`, or `.pyo` after installation and execution. A focused
post-run Python import test briefly created `__pycache__` in the installed
Python directory; that precisely identified test cache was removed, and the
final extracted/installed/formal-output scan was clean.

Installed entry results:

- `--version`: PASS; version, active release, and release identity matched.
- `--help`: PASS; normal task and lifecycle surfaces present.
- `--doctor`: PASS; no prior formal occurrence existed in the isolated HOME.
- Post-delivery `GSE221623 --doctor`: PASS; classified the target as
  `ACCEPTED_FORMAL`, reported authoritative `formal_status=SUCCESS`, and gave
  no recovery action.
- `--maintain`: PASS after exposing the existing compatible host R library to
  the isolated HOME. The first attempt correctly stopped when that library was
  not visible; no package was installed or upgraded.
- Runtime preflight: PASS for host capabilities, R packages, projection
  identity, parser selection, and the fixed route boundary.
- The optional upstream candidate lookup performed by maintenance was
  `UNAVAILABLE` under the restricted maintenance process; current installation
  health and current projection qualification were both PASS.

## date/PATH focused evidence

The product-recorded controlled PATH resolves `date` to:

```text
/private/tmp/sop-geo-002-stage2.9JRz1N/runtime-py314/bin/date
date (GNU coreutils) 9.11
```

This is a real task-local host tool, not a test shim and not a copied WSL
runtime. The generated native Nextflow wrappers call their own `nxf_date`, and
the completed `.command.trace` records contain valid millisecond durations:
1669, 60, 140075, and 96 ms for the shell-executed tasks. The published
Nextflow trace contains coherent submit times and durations. No task wrapper,
trace, or post-run record was edited.

The actual qualifying run used this GNU `date`. Whether the product should add
a declared compatible-date host capability or clarify the current broad
"GNU date is not required" documentation must be decided against the missing
authoritative source diff. No dependency declaration was invented in the
received bundle.

## ENA direct-FTP focused evidence

The received payload's gate accepts only `ftp://` or bare `ftp.` source facts
and requires `acquisition_route=DIRECT_FASTQ_FTP`. The real run supplied this
qualified source fact:

```text
ftp.sra.ebi.ac.uk/vol1/fastq/SRR228/055/SRR22870355/SRR22870355.fastq.gz
```

It passed metadata authorization and the fixed fetchngs FTP route. Focused
negative calls against the same accepted metadata context replaced only the
candidate route fact in memory: both `https://...` and `fasp...` stopped with
`APPROVED_ROUTE_NOT_DIRECT_FTP`. The actual Nextflow command used `wget` and
`md5sum -c`; it did not invoke Aspera, SRA conversion, supplementary-file
fallback, or an extra SRR. The source-level explanation of commit `af1b262`
remains pending because the commit was not transferred.

## Real GSE delivery

Command surface: installed `SOP-GEO-002 GSE221623` from the canonical isolated
HOME. GEO discovery found 9 roster GSMs and 9 final eligible GSMs. A current
ENA size query identified `GSM6891915` as the smallest eligible member, and it
was selected through the normal GSM prompt. One explicit Proceed authorization
was then provided.

- Selected GSM: `GSM6891915`
- Confirmed SRX: `SRX18828946`
- Approved exact set: `SRR22870355`
- Layout: SINGLE
- Expected/delivered FASTQ: 1 / 1
- Expected/delivered bytes: 435383080 / 435383080
- Source/local MD5: `909188b043d4c8e03aba4ea2efb526d3` / same
- Local FASTQ SHA-256:
  `f507aab6e172f87e223942d76c6deb064c667110808511db78797519c6813ee9`
- Expected-artifact canonical fact hash:
  `a1ac58fad168962234ee45ece4e89d42153ebcf825eca3e1d5c6ab4990429433`
  (validated with the product reader; this intentionally excludes
  `freeze_utc` and is not the raw TSV file hash)
- Independent gzip integrity check: PASS
- Artifact mapping and file qualification: CONFIRMED / QUALIFIED
- SRR, GSM, SRX, and GSE completeness: COMPLETE
- Publication: SUCCESS
- Top-level result: SUCCESS
- BRS-ready producer projection: YES for the selected GSM
- Formal runtime location:
  `/private/tmp/sop-geo-002-stage2.9JRz1N/home/Lab_Project/Public_GEO_RNAseq_FASTQ/GSE221623`

The formal Nextflow trace records five completed tasks, all with `attempt=1`;
the task whose exit field is applicable records exit 0. The FTP task took 2m
20s. No retry occurred. This result qualifies only the selected one-GSM scope;
it does not restate the inherited WSL 9-SRR result or claim a >10 GiB Mac run.

## Durable evidence copied for handoff

Raw records were copied without content changes under
`stage2-candidate-continuation/macos-validation-evidence/`:

- `INSTALL_MANIFEST.json`
- successful maintenance preflight, R-package, and maintenance records
- formal `README.md` and the complete formal `09_manifest/` directory
- metadata-validation records
- download command, stdout/stderr, trace, FTP task wrapper, and task trace

The 435383080-byte FASTQ remains at the formal runtime location and was not
duplicated into the handoff directory. Its identity and qualification are
retained in `artifact_reconciliation.tsv`, `artifact_inventory.tsv`, and this
report.

## Remaining source handoff

The received workspace was not a Git repository. A read-only remote-ref query
showed only public v1.1.0-era `main`, `dev/v1.1.0`, and older refs. GitHub API
lookups for `4fc2492`, `af1b262`, and `2e24b47` returned 404, so those objects
cannot be treated as publicly retrievable source. Complete Stage 2 closure
still requires the existing source repository or a Git bundle containing the
reported branch/history plus the existing
`validation/revision_scale_python_stage2.md`. After receipt, the remaining work
is limited to:

1. verify the actual object identities and the candidate-source-to-HEAD range;
2. review the date/PATH and ENA FTP gate commits against the frozen contract;
3. merge this Mac evidence into the existing validation report;
4. rebuild only if an authoritative source or bundled-content correction is
   actually required, then perform the proportionate cross-platform retest.

No push, PR, merge, tag, release, deployment, Formal designation, version
assignment, or modification of v1.1.0 assets was performed.
