# SOP-GEO-002 v1.1.0 Stage 5R-0 date portability audit

## Scope and disposition

This is a focused audit for the authorized macOS portability repair. The
frozen scientific, identity, route, expected-artifact, reconciliation,
publication, no-clobber, and lifecycle contracts remain in scope and are not
reopened. The audit found one active GNU-specific epoch-millisecond
assumption: the host preflight probes `date +%s%3N` and requires a capability
named `Date`. macOS BSD `date` cannot satisfy that probe because `%N` is not a
supported millisecond conversion there.

The repair can be completed without changing fetchngs, its projection, the
approved SRR set, the FTP/direct-FASTQ route, or the bundle/runtime ownership
boundary. The authorized implementation is one Python-standard-library epoch
millisecond probe using the already resolved Python capability. Java,
Nextflow, GNU Wget, MD5, R, and the existing R-package rules remain host
capabilities.

## Repository and evidence baseline

At audit start:

| Item | Value |
|---|---|
| Branch | `dev/v1.1.0` |
| HEAD | `68140603e7129d6d8e1e71e00e303463fd59f445` |
| HEAD tree | `cb9be5657ffe0272d896ae46de9792d63123e7af` |
| Parent | `b437989fd2e34fd2dd42469b54369703fba8da2a` |
| Working tree | clean |
| `origin/dev/v1.1.0` | equal to local HEAD on remote readback |
| Previous WSL candidate | `742b0e6c2cc3d7ea8e38e93474cf0429be9a7c20f0da8288ecefec0bcd6ea913` |
| Previous Mac blocker | `HOST_CAPABILITY_MISSING:Date,GNU-wget,Java,Nextflow` |

The previous Stage 5 report remains unchanged. Its WSL-qualified candidate is
historical evidence and will be retained as a superseded candidate after the
repair.

## Call-site and capability inventory

| Path | Function or role | Formal runtime? | Millisecond requirement | GNU-specific? | Repair and test impact |
|---|---|---:|---:|---:|---|
| `python/runtime_preflight.py:23-31` | Declares `Date` as a required host capability and probes `date +%s%3N` | yes | yes, probe contract | yes | Remove `Date`; add a probe using the resolved Python executable and standard-library epoch milliseconds. Test success, malformed/failing Python, and capability error reporting. |
| `python/runtime_preflight.py:62-72` | Parses the `Date` probe as a 10–13 digit version | yes | yes | yes | Remove the Date parser; validate the Python epoch probe as a strict decimal millisecond value. |
| `python/runtime_preflight.py:101-137` | Resolves host capabilities and Python stdlib capability | yes | yes, capability validation | indirectly | Run the epoch probe after Python resolution; report Python failure when Python is absent or cannot execute. Preserve the existing Python stdlib/API probe. |
| `python/runtime_preflight.py:176-214` | Builds controlled PATH and records resolved executables | yes | no direct field | no after repair | Remove Date from PATH ordering and retained capability metadata. Java, Nextflow, GNU Wget, MD5, Rscript, and Python ordering remains. |
| `config/product_dependencies.tsv:6` | Active platform capability declaration | yes | yes | yes | Replace the Date row with the Python epoch-millisecond capability description. |
| `config/delivery_dependencies.tsv:5` | Active dependency responsibility summary | yes | yes | yes | State that Python supplies the epoch-millisecond probe; retain Java/Nextflow/GNU Wget responsibilities. |
| `tests/test_phase_ii_task_runtime_smoke.py:21-24` | Controlled-environment capability fixture | test | no direct field | only by fixture | Remove the obsolete Date fixture and add focused portable-probe assertions. |
| `SOP-GEO-002:28-30` | User-facing host prerequisite text | yes | no direct field | yes | Stop listing `date`; explicitly state that epoch milliseconds use resolved Python. |
| `README.md:31-39` | User-facing capability documentation | yes | no direct field | yes | Stop requiring compatible GNU/BSD date; retain Java, Nextflow, GNU Wget and MD5 requirements. |
| `docs/toolchain_probe.md:16` | Capability probe documentation | evidence/guide | yes | yes | Document the Python epoch probe and no GNU date/coreutils requirement. |

## Other time and identity observations

The audit also inspected shell, R, Python, Nextflow, installer/lifecycle,
maintenance, manifest, log, transaction, and run-identifier paths.

* `python/product_lifecycle.py` already uses Python `time.time_ns() //
  1_000_000` for transaction allocation. This is Python standard-library
  code, not a GNU date call; it remains portable and is not a platform
  capability requirement.
* `SOP_GEO_002_v1.1.0.R` uses R `Sys.time()` only to form its existing UTC
  invocation identifier. It does not call an external date command and its
  identifier format, fields, and ordering are unchanged.
* `python/deliver.py`, `python/run_topology.py`, and `python/resolve_identity.py`
  use Python datetime formatting for existing UTC evidence fields. These are
  not GNU-specific and do not change public schema or file naming.
* The bundled fetchngs projection uses its existing Java/Nextflow timestamped
  report names. No shell `date`, `%N`, or `%s%3N` call was found in the
  projection or approved FTP/direct-FASTQ process.
* No active `%N` call exists outside the identified `date +%s%3N` documentation,
  dependency declaration, fixture, and preflight implementation. Historical
  Stage 5 evidence may continue to describe the old qualification host and is
  not active runtime authority.
* The audit found no bootstrap need for epoch milliseconds before Python
  capability resolution. Existing temporary-directory allocation remains the
  bootstrap mechanism; no new time authority is needed.

## Frozen-contract impact assessment

| Contract | Assessment |
|---|---|
| Science and GEO/SRA/ENA authority | unchanged |
| Approved SRR exact set | unchanged |
| fetchngs 1.12.0 projection and upstream identity | unchanged |
| FTP/direct FASTQ route and fallback closure | unchanged |
| Java, Nextflow, GNU Wget and MD5 host boundaries | unchanged, except Date is no longer a requirement |
| R package dynamic compatibility and `--maintain` | unchanged |
| Output schemas, artifacts, reconciliation, completeness, publication and no-clobber | unchanged |
| Install/upgrade/rollback/uninstall ownership | unchanged |
| Bundle identity | will change only because the repaired source and evidence are rebuilt; no platform-specific bundle is introduced |

## Stage 5R-0 conclusion

`STAGE 5R-0 DATE PORTABILITY AUDIT: PASS`

The next stage is authorized within the frozen repair contract: implement one
resolved-Python epoch-millisecond capability probe, remove the obsolete Date
requirement, add focused negative/positive tests, and update only directly
affected documentation. The fetchngs patch decision gate remains
`NOT TRIGGERED`.
