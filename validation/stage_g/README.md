# SOP-GEO-002 v1.7.0 Stage G — release-preparation record

**Status:** local Stage G preparation under [Issue #41](https://github.com/wzhoulab/SOP-GEO-002/issues/41).
**Current Formal remains v1.6.2.** This record is not a publication, tag,
GitHub Release, support claim, or Current Formal transition. The prepared
archive is installed only in isolated Stage G HOMEs.

> **G6 P1 security remediation:** the post-review candidate is archive
> `ac61e781…`, identity `c070b290…`; see
> [`g6_p1_remediation.md`](g6_p1_remediation.md). The earlier `fbb422b8…` /
> `73c3195a…` candidate is retained below as the pre-remediation baseline.

## G0 — accepted starting identity

| Object | Value |
|---|---|
| Stage F scientific source | r12 commit `e746b9d41b70907f4287a9fcf82aac6737c95b81` |
| Stage F final record commits | `db6b479` (33-key audit), `4a09265` (Run README) |
| Stage F candidate archive | `SOP-GEO-002-v1.7.0.tar.gz`, SHA-256 `e50341f54a5feec234b8ef4a39a03c24241d4cbcd622cf3d56ea571fb6b16a1d` |
| Stage F portable identity | `6517998ec03c799cdbe9a92348cab86fb06751f92d01e30cae64fea612d84787` |
| Accepted science module | `python/geo_eligibility.py` SHA-256 `93f88bec2e171ce2ab519b6025e5681d2c0413d368890dd7d1b4504db4652348` |
| Stage F Owner acceptance | [Issue #40 #6257186346](https://github.com/wzhoulab/SOP-GEO-002/issues/40#issuecomment-6257186346) |

Stage G worktree: `work/v1.7.0-stage-g`, based on Stage F final record
`4a09265`. The accepted r12 science was not replaced by the old formal source.

## G1 — scientific qualification

The frozen two-round qualification is recorded in
[`scientific_qualification.md`](scientific_qualification.md). It preserves the
separate Round-1/Round-2 cohorts, references, historical installed baselines,
reference-conditioned denominators and same-key both-determinate subsets. The
r9 full installed two-round run, r11/r12 separately installed focused replays
and exact-key inheritance are identified separately; r12 did not directly rerun
all 2,000 GSE. Residual reference/Input challenges and fail-closed UNRESOLVED
limits remain explicit.

## G2 — validation navigation

`validation/README.md` is now a short version-first index. The three navigation
axes are:

- [Scientific Benchmark](../benchmarks.md)
- [Scientific Revision History](../revision_history.md)
- [Scientific Qualification](../qualification.md)

The original machine tables, cohorts, references, scripts and Stage-C/Stage-F
records remain in their original paths. `frozen_inventory.tsv` binds **347**
pre-Stage-G files; `frozen_inventory_check.txt` records **0 missing / 0 changed**
after the navigation edits. The v1.6.2-era detailed first-round narrative is
retained at the immutable `v1.6.2` tag and linked from `validation/README.md`.
No v1.5.0 full-reference accuracy was invented.

## G3 — product documentation

The root README, CHANGELOG, installation/runtime guide, scientific contract
header and architecture/discovery/identity/delivery documents identify the
v1.7.0 prepared Formal release candidate while keeping Current Formal v1.6.2.
They state the three-axis contract, ordinary-Input and special-assay boundary,
reference challenges, fail-closed UNRESOLVED, source limits and zero-read
evidence. The v1.7.0 changed-science platform qualification is WSL2 x86_64;
native macOS arm64 is not newly claimed for the changed science.

## G4 — prepared formal release candidate (post-G6 P1)

| Object | Value |
|---|---|
| Prepared source | remediation commit `87856e10ff7c8a1c27e2c6c48e9d31af663ef1ec` (final evidence-doc commit is reported in Issue #41) |
| Archive | `SOP-GEO-002-v1.7.0.tar.gz` |
| Archive SHA-256 | `ac61e78136106e240486ae17c4b295b06d46a55e4574cb80ccd5863ecc3f486d` |
| Sidecar | `SOP-GEO-002-v1.7.0.tar.gz.sha256` (92 bytes, matching SHA) |
| Portable release identity | `c070b29046906ad6f5040df4204599e20acbbc568deb0cb51737d6fd2900970a` |
| Manifest | `RELEASE_MANIFEST.json`, schema `sop-geo-002-release-manifest-v2`, version `1.7.0`, 96 members |
| Internal checksums | `SHA256SUMS` 97 entries verified; `BUNDLE_INVENTORY.tsv` 97 entries |
| Determinism | two independent clean builds (`dist-p1-a`, `dist-p1-b`) byte-identical at `ac61e781…` |
| Pre-P1 baseline | archive `fbb422b8…`, identity `73c3195a…` (superseded by the G6 security remediation) |

**Science equivalence with r12:** `release/1.7.0/python/geo_eligibility.py`
remains `93f88bec…`; the R engine content and the identity/delivery/pretransfer
modules are unchanged. The P1 security remediation changes only the controlled
vendor URL/task boundary, `python/maintenance.py`, the projection
inventory/provenance, and related documentation/tests. No Stage F frozen
reference or accepted machine result changed.

### Lifecycle qualification (isolated HOMEs, WSL2 x86_64)

| Step | Observed result |
|---|---|
| Fresh install of prepared archive | `INSTALLED`; `--version` `SOP-GEO-002 1.7.0`; `--help` and `--doctor` pass; manifest identity `c070b290…`; 96 files hash-verified |
| Official v1.6.2 → prepared v1.7.0 upgrade | `UPGRADED`; identity `418bcce1…` → `c070b290…`; only release `1.7.0` retained; `~/Lab_Project/user_sentinel.txt` preserved |
| Identical archive | `NOOP`; identity unchanged |
| Same version, different identity (pre-P1 archive) | `SAME_VERSION_IDENTITY_CONFLICT`; installed product unchanged |
| Corrupted archive with stale sidecar | `ARCHIVE_CHECKSUM_MISMATCH`; installed product unchanged |
| Uninstall cancel (`N`) | `UNINSTALL_CANCELLED`; product still `1.7.0`; user data preserved |
| Uninstall confirm (`Y`) | `UNINSTALLED`; launcher and owned payload removed; `~/Lab_Project/user_sentinel.txt` preserved |
| Active user installation | not modified |

### Focused installed-entry smoke (zero reads)

| GSE | Observed installed result |
|---|---|
| GSE169501 (Round 2, conventional TARGET) | exit 0, preflight `PASS`, `authorization_reached=TRUE`, **24 approved SRRs / 48 expected files**, `read_file_transfers_authorized=0`; compiled 24 member rows / 48 file rows, 0 integrity errors |
| GSE249588 (Round 1, fraction-IP special assay) | exit 0, preflight `PASS`, **6 SRRs / 6 expected objects**, zero reads |
| GSE294794 (Round 2, FUBP1 RIP Input) | exit 0, preflight `PASS`, **16 SRRs / 32 expected objects**, zero reads |
| GSE194172 (Round 2, shared end-tag uncertain) | pre-P1 smoke stopped at `identity_resolution` with exit 2; this is observed source/identity drift, not a scientific NON_TARGET classification |

The first three rows were rerun with the post-P1 candidate identity
`c070b290…`; GSE194172 remains the earlier pre-P1 observation.

GSE169501’s compiled member science was compared to the accepted r9 result:
24/24 members matched on product state, observation/task/technology axes,
task category and approved SRRs. The only differences were source-availability
reason codes (`SOURCE_ASYMMETRY`/`SOURCE_TEMPORARY_UNAVAILABLE:NCBI_SRA` present
in the earlier capture, absent in the current source), which are source drift,
not a classifier change.

## G5 — publication gate

**No remote mutation has been performed.** The intended, separately authorized
publication operations would be: scoped push of the final Stage G commit; PR and
verified merge to `main`; immutable `v1.7.0` tag at the validated merge tree;
GitHub Release publication of the exact `SOP-GEO-002-v1.7.0.tar.gz` and its
`.sha256` sidecar; independent consumer download/hash/install readback; and only
then Current Formal transition. The Owner must issue an explicit GO/NO-GO for
those remote actions.

### Known limits and blockers

- Current Formal remains v1.6.2; v1.7.0 is not published or supported yet.
- The accepted v1.7.0 science retains **R1 30 / R2 33** reference-NON_TARGET
  candidate-TARGET approvals as independently investigated reference/ordinary-
  Input challenges, not zero FP.
- **30 R1 + 77 R2** new fail-closed `UNRESOLVED` and 12 GSE194172 unresolved
  members remain sensitivity limits; GSE15292 936 units remain unavailable.
- **GSE154570** fractionated polysome RNA is not ribosome-footprint sequencing;
  GSE52799 fractions and GSE128680 TRAP remain separate accepted boundaries.
- v1.7.0 changed-science platform qualification is WSL2 x86_64; macOS arm64 is
  not newly claimed for the changed science.
- The local GSE194172 smoke hit source/identity drift; this does not change the
  accepted Stage F machine result and is not a new scientific exclusion.
