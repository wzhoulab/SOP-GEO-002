# SOP-GEO-002 v1.1.0 Stage 5R-3 lifecycle import repair

## Result

```
WSL LIFECYCLE IMPORT REPAIR: PASS
PATCH DECISION GATE: NOT TRIGGERED
```

This stage repairs only the bundle-root lifecycle import bootstrap. It does
not change the documented clean-install command, bundle layout, scientific or
data-product contract, route, fetchngs projection, runtime ownership, or date
portability implementation.

Applicable instructions were `/home/yangeforever/SOP_GEO_Development/AGENTS.md`;
no deeper `AGENTS.md` applies.

## Entry identity

| Item | Value |
|---|---|
| branch | `dev/v1.1.0` |
| entry HEAD | `6c82af14be05c5f599e08dbde484d1a09d925a96` |
| entry tree | `e95261fed2c0a29a55e5d87f3144632580dbf9f7` |
| entry parent | `0090164f1dc9ed615e69553c77cc6b720f47711b` |
| `origin/dev/v1.1.0` | equal to entry HEAD |
| working tree | clean |
| formal v1.0.0 tag | not present; historical Stage 5 report records the same absence |

The d68 candidate was retained unchanged:

```
SOP-GEO-002-v1.1.0.tar.gz
size: 195476 bytes
sha256: d68cc4375cd69cba4b843edc07137d7e13de8a19e4a874cd19e0fc42b94682d5
portable release identity: 34735c80e8dc3772b8c86dce0a8cfaeaecb6e42222548e8c0fbff8df219e9f36
status: WSL-qualified but superseded after Mac hermetic clean-install failure
```

Its preserved handoff is
`/home/yangeforever/SOP_GEO_Development/Mac_Handoff/SOP-GEO-002-v1.1.0-date-portability-repair`.
The earlier 194757-byte date-portability candidate remains preserved at
`/tmp/SOP-GEO-002-v1.1.0.tar.gz` and in its historical handoff.

## Hermetic failure reproduction

The primary clean-install command is documented by `README.md` and is also
the command shown in the bundle lifecycle instructions:

```
./lifecycle.py --bundle-root "$PWD" --install
```

The d68 archive was independently verified, extracted into
`/tmp/sop-geo-002-r3-d68-hermetic.Ge3sWj`, and run from its extracted root
with:

```
env -i HOME=<test-owned-home> TMPDIR=<test-owned-tmp> \
  PATH=/usr/bin:/bin PYTHONNOUSERSITE=1 \
  ./lifecycle.py --bundle-root "$PWD" --install
```

The result was `DIRECT_INSTALL_RC=1` with:

```
ModuleNotFoundError: No module named 'runtime_preflight'
```

No `PYTHONPATH`, repository path, Conda state, user site package, or active
installation was present. The old archive's root `lifecycle.py` imported
`runtime_preflight` before adding its only bundled location,
`release/1.1.0/python`, to the module search path.

The build authority was confirmed in `python/product_lifecycle.py`:
`_copy_payload` copies the single source
`python/product_lifecycle.py` to archive-root `lifecycle.py`, while
`_payload_files` places the single `runtime_preflight.py` under
`release/1.1.0/python`. No second module source or bundle-root copy exists.

## Minimal repair

Before the existing `from runtime_preflight import portable_epoch_millis`,
`python/product_lifecycle.py` now performs a local bootstrap only when the
entry file is the archive/installed `lifecycle.py`. It resolves `__file__`,
selects the fixed v1.1.0 payload directory for either the documented archive
layout (`release/1.1.0/python`) or the existing installed layout
(`releases/1.1.0/python`), verifies the directory and exact
`runtime_preflight.py`, inserts that exact directory at `sys.path[0]`, imports
the module, and verifies its resolved `__file__` is the exact expected file.

Source-tree imports of `python/product_lifecycle.py` retain their existing
test entry behavior; they do not weaken the archive or installed lifecycle
entry. The bootstrap never searches the current directory, repository,
Conda, host site-packages, or another same-name module.

The explicit early failures are:

```
BUNDLE_LAYOUT_INVALID
RUNTIME_PREFLIGHT_MODULE_MISSING
RUNTIME_PREFLIGHT_MODULE_IDENTITY_MISMATCH
```

They include the expected product-owned path and occur before lifecycle
staging or active-state mutation.

## R3 tests

`tests/test_r3_lifecycle_import.py` builds and validates an archive, then
executes the documented command in fresh test-owned homes outside the
repository. It passed all of these gates:

| Gate | Result |
|---|---|
| archive direct install with `env -i` and no `PYTHONPATH` | PASS |
| runtime module origin equals extracted `release/1.1.0/python/runtime_preflight.py` | PASS |
| repository and repository `python/` absent from module path | PASS |
| external same-name module in the working directory cannot take over | PASS |
| missing payload module fails before staging | PASS; `RUNTIME_PREFLIGHT_MODULE_MISSING` |
| missing fixed layout fails before staging | PASS; `BUNDLE_LAYOUT_INVALID` |
| preloaded external same-name module is rejected | PASS; `RUNTIME_PREFLIGHT_MODULE_IDENTITY_MISMATCH` |
| no active installation after negative cases | PASS |

The directly related source checks also passed:

```
PYTHONPATH=python python3 tests/test_r3_lifecycle_import.py
PYTHONPATH=python python3 tests/test_phase_ii_task_runtime_smoke.py
PYTHONPATH=python python3 tests/test_v08_lifecycle.py
python3 -m compileall -q python tests
bash -n SOP-GEO-002
bash -n bin/SOP-GEO-002
```

The date-portability smoke still passes, including strict Python epoch
milliseconds, no active Date capability, no `date +%s%3N` source probe, and
retained Java/Nextflow/GNU-wget blocking. The complete source regression and R
offline suite remain unchanged and were run again in Stage 5R-4.

## Frozen identities and contracts

The repair adds no fetchngs files or function changes. The required identity
remains:

```
fetchngs version: 1.12.0
upstream commit: 8ec2d934f9301c818d961b1e4fdf7fc79610bdc5
projection SHA: 1483fda5b5990bbba7aa38ae4d419ad0e594682850ad24b87bca414a7e36307e
projection inventory SHA: 044ebde29f7a25be57ca69f7a8680ad8acc036a1115c4c1a1cc46d123e93bc80
```

The date helper, Python capability contract, scientific/identity/readiness/
snapshot behavior, expected artifacts, reconciliation, completeness,
publication, no-clobber, route, R maintenance, and lifecycle ownership are
unchanged. The new archive and full WSL qualification are intentionally
deferred to Stage 5R-4 and must use one final exact bundle.

## Changed paths

| Path | Change |
|---|---|
| `python/product_lifecycle.py` | Added the fixed bundle-root/installed-layout pre-import bootstrap and exact module-origin checks. |
| `tests/test_r3_lifecycle_import.py` | Added hermetic archive, origin, external-module, layout, missing-module, and no-partial-state tests. |
| `docs/stage5r3_lifecycle_import_repair.md` | This Stage 5R-3 report. |

No archive, sidecar, Mac handoff, formal result, or historical report was
modified.

## Stage 5R-3 conclusion

The lifecycle entry defect is corrected within the frozen v1.1.0 bundle
layout. The repaired source is ready for the required normal commit/push
checkpoint and then a new deterministic bundle plus full WSL qualification.
