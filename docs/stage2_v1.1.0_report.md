# Stage 2 v1.1.0 report

Status: PASS

The bundled fetchngs projection is nf-core/fetchngs 1.12.0 at commit
`8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`. The official source is
`https://github.com/nf-core/fetchngs.git`; the upstream release archive is
`https://github.com/nf-core/fetchngs/archive/refs/tags/1.12.0.tar.gz` with
SHA-256
`cd7e716715917e525366a51df210300e9c8919419f7f3245ea95ad291518e6ab`.
The upstream license is MIT. The 58-file controlled projection has SHA-256
`1483fda5b5990bbba7aa38ae4d419ad0e594682850ad24b87bca414a7e36307e` under
the declared include/exclude policy. The original workflow and Python helper
code are unchanged; the projection's local `nextflow.config` only disables
remote institution configuration loading and supplies local defaults.

## Route and runtime boundary

GEO-002 passes the local projection, fixes `--download_method ftp`, requires
direct ENA FTP facts before execution, disables all Nextflow environment and
container backends, and sets `maxRetries = 0`. The formal command does not
accept a user profile and does not run the upstream sra-tools or Aspera
branches. Host Python, GNU wget, MD5, Java, Nextflow, and the date capability
are resolved and probed; inherited `CONDA_*`, `NXF_*`, Java-home, and R-library
route-changing variables are isolated. Conda is not needed by the formal
host-capability command and is not created.

The WSL qualification host resolved Python 3.9.5, R 4.6.1, Java 21.0.10,
Nextflow 25.10.7, GNU Wget 1.25.0, a 13-digit host `date` implementation,
and host MD5. GEOquery 2.80.0 and Biobase 2.72.0 loaded from the observed
host R libraries. The Python probe includes the `cgi` import required by the
unmodified upstream helper.

## Real WSL approved-route run

The isolated run used SRR9984183 and passed through the product runner:

* validation root: `/tmp/sop-geo-002-wsl-host-runtime-pass2-AdArbf`;
* output: one ENA FTP FASTQ, one MD5 sidecar, and the expected metadata and
  samplesheet projections;
* task trace: 5 tasks, all `COMPLETED`, every executable task at
  `attempt=1`, workflow `retriesCount=0`;
* observed transfer: `ftp.sra.ebi.ac.uk/.../SRR9984183.fastq.gz` via host
  `wget`, followed by host `md5sum -c`, exit 0;
* command: local `vendor/fetchngs-1.12.0`, no `-profile conda`, no container,
  and no sra-tools/Aspera fallback.

The earlier failure using inherited active Conda state was retained as
diagnostic evidence. A clean controlled metadata run and the full approved
FTP run passed; the failure was not in the approved fetchngs function path.
No fetchngs upstream patch was needed, so the PATCH DECISION GATE was not
triggered.

## Verification

* capability/route smoke and metadata controller tests: PASS;
* deterministic portable lifecycle tests: 5 passed;
* delivery controller and expected/reconciliation regression tests: PASS;
* Python compilation, shell syntax checks, and projection inventory checks:
  PASS;
* real host-capability WSL FTP run: PASS.

Stage 3 maintenance and Stage 4/5 integration qualification remain open.
