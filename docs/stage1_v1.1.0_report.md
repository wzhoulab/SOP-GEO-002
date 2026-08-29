# Stage 1 v1.1.0 report

Status: PASS

The lifecycle implementation now builds exactly one deterministic portable
archive, `SOP-GEO-002-v1.1.0.tar.gz`, with one SHA-256 sidecar. Its release
manifest and inventory use a portable product identity and contain no host
runtime, platform lock, Conda environment, cache, or fetchngs Git repository.
The installed product retains versioned releases, one active manifest, an
atomic no-replace launcher publication, and transactional rollback.

Migration accepts a validated v1.0 install manifest, blocks unfinished
resumable acquisitions, and removes only the exact old release/toolchain paths
after post-switch validation. Uninstall removes only manifest-owned product
files and empty release directories; shared libraries, host capabilities,
formal data, and user data are outside its deletion targets.

## Verification

* Two independent builds produced the same archive bytes and SHA-256:
  `c63a775cdbd428fe4eb47213bc62bc51b7946d7e27080381f9b15b4176fa5cd4`.
* `PYTHONPATH=python python3 tests/test_v08_lifecycle.py`: 5 tests passed.
* `PYTHONPATH=python python3 -m py_compile python/*.py`, shell syntax checks,
  R parse checks, and `git diff --check`: passed.
* Existing offline scientific, identity, artifact, reconciliation, recovery,
  and interaction tests passed after v1.1 test migration.

Stage 2 route/preflight qualification and Stage 3 maintenance qualification
remain open at this checkpoint.
