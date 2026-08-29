# SOP-GEO-002 v1.1.0 Stage 5R-1 date portability implementation

## Implementation result

`STAGE 5R-1 DATE PORTABILITY IMPLEMENTATION: PASS`

GEO-002 now uses one portable epoch-millisecond implementation in
`python/runtime_preflight.py`. It executes the already resolved Python 3
capability with the standard-library expression `time.time_ns() // 1_000_000`,
using `-E -S` and a sanitized environment that removes `PYTHONPATH`,
`PYTHONHOME`, and `PYTHONUSERBASE` and disables user site packages. The helper
accepts only one output line containing exactly 13 decimal digits and reports
Python execution, output, and capability failures explicitly.

The lifecycle transaction timestamp uses this same helper through the resolved
`sys.executable`. No hardcoded Python path, external date command, GNU date,
coreutils, third-party Python package, wrapper, fallback, or second time
authority was added. Existing UTC ISO and R timestamp fields are unchanged.

## Capability contract

The obsolete `Date` capability and its `date +%s%3N` probe were removed from
the active capability table, required set, controlled PATH ordering, and
dependency declarations. A `Python-epoch-milliseconds` probe is recorded
after Python resolution. If Python is unavailable, the probe is `BLOCKED` and
the existing `HOST_CAPABILITY_MISSING:Python,...` error is retained. If the
resolved Python executable cannot run or returns an invalid value, preflight
reports `PYTHON_EPOCH_MILLISECONDS_PROBE_FAILED` after recording the Python
failure. Java, Nextflow, GNU Wget, MD5, Rscript, R-package, route, and
fetchngs projection checks remain required and unchanged.

## Changed paths

| Path | Change |
|---|---|
| `python/runtime_preflight.py` | Added the isolated resolved-Python epoch-millisecond helper and probe; removed Date capability. |
| `python/product_lifecycle.py` | Reused the helper for lifecycle transaction timestamps. |
| `config/product_dependencies.tsv` | Declared Python epoch milliseconds instead of host Date. |
| `config/delivery_dependencies.tsv` | Updated active capability responsibility. |
| `tests/test_phase_ii_task_runtime_smoke.py` | Added strict value, monotonicity, user-environment isolation, missing/failing Python, no-Date, and retained-host-capability checks. |
| `README.md` | Documented Python epoch milliseconds and no GNU date/coreutils requirement. |
| `SOP-GEO-002` | Updated launcher prerequisite text. |
| `docs/toolchain_probe.md` | Updated capability probe and Mac/WSL guidance. |
| `docs/stage5r1_date_portability_implementation.md` | This implementation and test evidence. |

No fetchngs projection, source identity, approved SRR set, route override,
artifact schema, reconciliation, publication, no-clobber, result, or
lifecycle ownership contract was changed.

## Focused and regression tests

The following passed from the clean Stage 5R-0 source plus this implementation:

| Command or test | Result |
|---|---|
| `python3 tests/test_phase_ii_task_runtime_smoke.py` | PASS; 13-digit output, non-decreasing calls, PYTHONPATH/user-site isolation, missing/failing Python, no Date, Java/Nextflow/GNU Wget blocking, FTP route and fallback closure |
| `PYTHONPATH=python python3 tests/test_v08_lifecycle.py` | PASS; deterministic bundle, install, failed-upgrade rollback, migration cleanup, and uninstall protection |
| `PYTHONPATH=python python3 tests/test_snapshot_lifecycle.py` | PASS |
| `PYTHONPATH=python python3 tests/test_v04_readiness.py` | PASS |
| Python v0.2/v0.3/v0.6/v0.7, delivery, identity, Phase II, R1, R2 and snapshot regression scripts with the existing `PYTHONPATH=python` test entry | PASS |
| `Rscript --vanilla tests/test_geo_discovery_offline.R` | PASS |
| `PYTHONPATH=python python3 tests/test_identity_resolution_offline.py` | PASS |
| `Rscript --vanilla tests/test_v07_launcher.R` | PASS |
| `python3 -m compileall -q python tests` | PASS |
| `bash -n SOP-GEO-002` and `bash -n bin/SOP-GEO-002` | PASS |
| `git diff --check` | PASS |

The ordinary host preflight was also checked: it now stops on the actual
missing `Java,Nextflow` capabilities on this host and no longer reports Date.
The host's Python 3.14 `cgi` incompatibility remains an explicit preflight
condition from the unchanged fetchngs helper audit; it was not hidden or
resolved by selecting another runtime.

## Repair checkpoint

The Stage 5R-1 source is ready for the required new unified-bundle build and
full WSL requalification in Stage 5R-2. The fetchngs patch decision gate is
`NOT TRIGGERED`.
