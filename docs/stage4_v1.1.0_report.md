# SOP-GEO-002 v1.1.0 Stage 4 report

Status: PASS — WSL integration and qualification.

## Unified bundle

The deterministic build produced exactly one product archive and sidecar:

```text
SOP-GEO-002-v1.1.0.tar.gz
SOP-GEO-002-v1.1.0.tar.gz.sha256
```

The qualification archive was 194757 bytes with SHA-256
`742b0e6c2cc3d7ea8e38e93474cf0429be9a7c20f0da8288ecefec0bcd6ea913`.
Two independent builds compared byte-for-byte equal. The payload manifest
declared platform `portable`, release identity
`1a6a5f2ddf573eb403e6617c80cef20aa1481e2399eb9170e90bd359032ad560`, and 107
archive members. Payload inspection confirmed the local override config and
vendored projection are present; no platform archive, runtime binary, Conda
environment, container image, Nextflow cache, fetchngs Git repository, or
upstream CI/development payload is present.

## Lifecycle integration

Using a temporary HOME and the archive itself, the following passed:

- clean install and installed launcher version/manifest validation;
- installed `--maintain` with R package/API inventory and all four maintenance
  report layers;
- current projection validation at fetchngs 1.12.0 commit
  `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`;
- candidate state `UNAVAILABLE`/`NOT_RUN` under explicit offline control while
  current health remained PASS;
- uninstall with preservation of a user sentinel under `Lab_Project`.

The existing isolated lifecycle test suite also passed v1.0-to-v1.1 migration,
exact manifest-owned legacy release/toolchain cleanup, failed-upgrade rollback,
foreign-content rejection, and host/user-data preservation. No real user HOME,
formal result, shared R library, host runtime, or host cache was used as a
lifecycle test target.

## WSL real approved-route qualification

The real host-mode projection run used the existing host capabilities Python
3.9.5, R 4.6.1 with GEOquery 2.80.0/Biobase 2.72.0, Java 21.0.10, Nextflow
25.10.7, compatible date, GNU Wget 1.25.0, and host MD5. The input contained
exactly `SRR9984183`. The command used the local
`vendor/fetchngs-1.12.0` projection, `--download_method ftp`, GEO-002's local
override, no Nextflow profile, and `maxRetries=0`.

Evidence under `/tmp/sop-geo-002-wsl-stage4-real-ZjNNEo` recorded five completed
tasks, each at attempt 1, workflow `retriesCount=0`, and the route processes
`SRA_IDS_TO_RUNINFO`, `SRA_RUNINFO_TO_FTP`, `SRA_FASTQ_FTP`,
`SRA_TO_SAMPLESHEET`, and `MULTIQC_MAPPINGS_CONFIG`. The output contained one
605358-byte FASTQ and its MD5 sidecar. The actual FASTQ task command used ENA
FTP with host `wget` followed by host `md5sum -c`; no sra-tools, Aspera, Conda,
or container route was invoked. The existing host `NXF_HOME` was supplied
explicitly; the occurrence did not create a cache.

## Focused verification

The following passed after the final active-code changes:

```text
python3 -m py_compile python/*.py
Python 3.9.5 -m py_compile python/*.py
bash -n SOP-GEO-002 bin/SOP-GEO-002 uninstall.sh scripts/build_release_bundle.sh
tests/test_phase_ii_task_runtime_smoke.py
tests/test_phase_ii_metadata_controller.py
tests/test_phase_ii_multi_srr_offline.py
tests/test_identity_resolution_offline.py
tests/test_delivery_offline.py
tests/test_delivery_controller.py
tests/test_v03_delivery_contract.py
tests/test_v04_readiness.py
tests/test_v06_recovery.py
tests/test_v07_interaction.py
tests/test_v08_lifecycle.py
tests/test_r1_scope_summary.py
tests/test_r2_delivery_assurance.py
tests/test_snapshot_lifecycle.py
tests/test_v02_population_offline.py
tests/test_geo_discovery_offline.R
tests/test_v07_launcher.R
```

The static and negative route checks passed: fixed FTP, exact-set gates,
disabled environment backends, no remote `nf-core/configs`, no controller
`-profile conda`, and zero workflow task retries. Existing scientific,
identity, expected-artifact, reconciliation, completeness, publication, and
no-clobber tests remained green.

Stage 5 final read-only verification and Mac Silicon handoff remain open.
