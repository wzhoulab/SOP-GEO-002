# Stage-one scale and Python revision validation

Status: **incomplete acceptance**. The source and offline contracts are
implemented on the local development branch, but the required real Python
3.11.x run is not available in this environment.

## Identity and boundary

- Product source version: 1.1.0 (unchanged).
- Baseline commit/tag: f2da474d68a80d6035e33c39fec380f4c0c12f8e (v1.1.0).
- Working branch: work/scale-python311.
- Remote: https://github.com/wzhoulab/SOP-GEO-002.git; no remote write was
  performed.
- The stage-one changes remain unreleased and uncommitted in this worktree.

## Implemented scope

- Removed the former fixed total gates for approved SRRs, expected FASTQ
  objects, and expected bytes. Exact approved-set, route, expected-artifact,
  checksum, completeness, no-clobber, and conservative free-space gates
  remain.
- Retained per-branch topology/cardinality and identity rules.
- Added a numeric Python minimum of >=3.11 with no upper-version whitelist.
  Product Python entry points check the same resolved host interpreter before
  importing product modules.
- Replaced the removed cgi.parse_header() dependency in the bounded
  sra_ids_to_runinfo.py projection with email.message parameter parsing,
  preserving explicit encoding, declared charset, UTF-8 default, and strict
  decode failures.
- Updated projection provenance and inventory. Upstream release, commit,
  archive checksum, license, and projected route remain unchanged.
- Added scale, Python-version, and vendor decoding coverage.

## Verification

Actual interpreter run:

- Python 3.14.4 at /home/yangeforever/miniconda3/bin/python3: PASS.
- Selected offline Python tests, including delivery controller, delivery
  gates, metadata routes, multi-SRR scale, runtime smoke, identity, lifecycle,
  recovery, and existing v0.x/R-series contracts: PASS.
- Module-style tests requiring the repository import path also passed with
  PYTHONPATH=python: tests/test_snapshot_lifecycle.py and
  tests/test_v04_readiness.py.
- python3 -m compileall -q python tests
  vendor/fetchngs-1.12.0/bin/sra_ids_to_runinfo.py: PASS.
- git diff --check: PASS.
- Projection inventory/provenance validation through the runtime smoke test:
  PASS. Current projection hash:
  537ac1ffe9c692cb28d079e1a0835b7cbf2dbc9e20b8515c70f93f3a59332bed.

Python 3.11.x:

- NOT_RUN. No python3.11 executable was available in PATH or the local
  interpreter search paths. An isolated package attempt could not resolve the
  Python 3.11 package because network/DNS access was unavailable.
- The contract-required real 3.11.x smoke and entry-point checks must be
  rerun when that interpreter is supplied.

## Explicitly not performed

No real FASTQ download, real GEO acquisition, macOS qualification, full
historical-data rerun, release/tag/push, or other external publication was
performed. These remain outside this stage's execution boundary.
