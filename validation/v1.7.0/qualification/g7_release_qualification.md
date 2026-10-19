# G7 final release qualification

**Status:** G7 source qualification and independent review complete; Owner
Release-GO granted at
[#6259813983](https://github.com/wzhoulab/SOP-GEO-002/issues/42#issuecomment-6259813983).
v1.7.0 publication and consumer readback are pending. Source-side Current
Formal is **v1.6.2** until that readback and promotion are complete.

## Scope completed

- Corrected `AGENTS.md` to the current `SOP_GEO_002_v1.7.0.R` and recorded the
  Issue #42/G7 boundary.
- Reworked the root README into a durable v1.7.0 Quick Start while retaining
  the Development Source / Qualified Candidate / Formal Release / Current
  Formal distinction and the prepublication v1.6.2 current designation.
- Aligned `CHANGELOG.md`, `docs/installation_and_runtime.md`, the scientific
  contract and release metadata; recorded the BENEDICT Issue A §6.4 minor
  version rationale.
- Reorganized validation into version entries:

```text
validation/
  README.md
  v1.5.0/ v1.5.1/ v1.6.0/       # legacy tag-linked entries
  v1.6.1/                        # R1 evidence; actual run v1.6.0
  v1.6.2/                        # R2 evidence; actual run v1.6.1
  v1.7.0/                        # Stage E/F and G6/G7 qualification
  stage_a_cohort/                # retained canonical Stage A data
  stage30_ai_reference/          # retained canonical Issue #30 data
  stage_c_stress/                # retained canonical installed v1.6.1 data
  stage_f/                       # retained accepted Stage F machine record
  stage_g/frozen_inventory.tsv   # original pre-G7 inventory snapshot
```

The large frozen references, machine tables, scripts and Stage F evidence
remain at canonical paths because tests, scripts, integrity manifests and
historical relative links depend on them. The four Stage-G non-frozen records
were moved by `git mv` with byte-identical content; the old→new ledger and
pre/post inventories are in this directory.

## Scientific and historical invariants

- `python/geo_eligibility.py` remains
  `93f88bec2e171ce2ab519b6025e5681d2c0413d368890dd7d1b4504db4652348`.
- **Version policy:** `VERSION=1.7.0` is the Owner-confirmed **aggregate-minor**
  target under BENEDICT Issue A §6.4
  ([Owner Release-GO #6259813983](https://github.com/wzhoulab/SOP-GEO-002/issues/42#issuecomment-6259813983)):
  the aggregate combines materially expanded backward-compatible current-
  member/mixed-assay and ordinary-Input handling with contract-preserving
  repairs, without changing the three-axis contract. Individual defect repairs
  remain patch-like; this is an explicit aggregate governance decision. G7
  does not renumber.
- R1 reference: 30,328 units; actual original installed v1.6.0; GSE 355;
  v1.7.0 r12 98.55 % / 99.76 %, GSE 359.
- R2 reference: 38,463 units; actual original installed v1.6.1; GSE 567;
  v1.7.0 r12 95.31 % / 99.80 %, GSE 585.
- r9 full two-round installed evidence; r11/r12 separately installed focused
  replays and exact-key inheritance; r12 did not rerun 2,000 GSE.
- Stage F later Owner acceptance:
  [#6257186346](https://github.com/wzhoulab/SOP-GEO-002/issues/40#issuecomment-6257186346).
  The historical Stage F README’s original NOT-accepted wording is retained.
- Stage A/B/C historical proposed/pending READMEs are retained; later
  conditional/final acceptances are explained in the v1.6.2 entry:
  Stage A [#6081927803](https://github.com/wzhoulab/SOP-GEO-002/issues/28#issuecomment-6081927803),
  Issue #30 [#6098392805](https://github.com/wzhoulab/SOP-GEO-002/issues/30#issuecomment-6098392805),
  Stage C [#6135896418](https://github.com/wzhoulab/SOP-GEO-002/issues/31#issuecomment-6135896418).
- Zero reads throughout; no 2,000-GSE rerun for this documentation/evidence
  organization.

## G7 candidate identity

| Item | Value |
|---|---|
| Source commit | `2994eb2092f770d0cd4a3a5ed2224a00de5928a7` (G7 code/documentation commit; final evidence-doc commit reported in Issue #42) |
| Archive | `SOP-GEO-002-v1.7.0.tar.gz` |
| Size / sidecar | 285,115 bytes / 92-byte matching `.sha256` |
| Archive SHA-256 | `dfa00464060ea0939be6b106f74bdc26d7f16158b04be57312d86557f0c1f837` |
| Release identity | `f792c304f2d5818100707fc6312ff008a3b88692305d4d1dad136754110d8d93` |
| Manifest | schema v2, 1.7.0, **96 members**; `SHA256SUMS` 97 entries verified |
| Determinism | `dist-release-a` and `dist-release-b` byte-identical at `dfa00464…` |

The earlier G6 candidates (`b2a875f1…` / `9032af31…`, `ac61e781…` /
`c070b290…`) remain historical candidate identities, not aliases for G7.

## Verification actually run

- Two clean builds (`dist-g7-a`, `dist-g7-b`) byte-identical at
  `dfa00464…`; archive 285,115 bytes; sidecar 92 bytes; 96 manifest members;
  97 `SHA256SUMS` entries verified.
- Fresh install: `INSTALLED`, `SOP-GEO-002 1.7.0`, `--help`/`--doctor` pass,
  manifest identity `f792c304…`, 96 installed files verified.
- Isolated official v1.6.2 → v1.7.0 upgrade: `UPGRADED`, identity
  `418bcce1…` → `f792c304…`, only 1.7.0 retained, user sentinel preserved.
- Identical archive: `NOOP`; same-version previous G6 identity:
  `SAME_VERSION_IDENTITY_CONFLICT`; corrupted archive:
  `ARCHIVE_CHECKSUM_MISMATCH`; installed product unchanged in each refusal.
- Maintain offline: exit 0, projection PASS, upstream `UNAVAILABLE`/`NOT_RUN`,
  no activation.
- Uninstall cancel/confirm: `UNINSTALL_CANCELLED` / `UNINSTALLED`; user data
  preserved.
- GSE169501 installed zero-read entry: 24 approved SRRs / 48 expected objects,
  `read_file_transfers_authorized=0`, exit 0, metadata preflight.
- Full Python suite: **196 tests OK**, including the new G7 navigation/
  migration checks; R offline tests: **4/4 exit 0**.
- Relative-link checker: 0 broken links across README, CHANGELOG, docs and
  validation Markdown.
- Frozen check: original 347-row snapshot 0 missing / 0 changed; moved Stage-G
  records 4 with identical SHA-256 and Git blob identity.

The G7 archive differs from the G6 `b2a875f1…` candidate only in bundled
README/CHANGELOG and two documentation files (`docs/identity_resolution.md`,
`docs/installation_and_runtime.md`) plus generated manifest/checksums. The
scientific engine, R engine, vendor projection, maintenance security code and
Stage F frozen evidence are unchanged.

## Remaining P0/P1/P2 and limits

- No new P0/P1 was introduced by G7; prior G6 security fixes remain intact.
  Independent G7 source review is PASS and Owner Release-GO is granted; the
  remaining gate is actual publication and consumer readback.
- P2 remains unchanged: stale internal `RULE_VERSION` label in accepted r12
  science, frozen Stage-F `candidate_new_false_exclusion` terminology, and the
  large `classify_task()` implementation.
- R1 30 / R2 33 reference-NON_TARGET challenges, fail-closed UNRESOLVED,
  GSE15292 936 unavailable units, GSE154570/GSE52799/GSE128680 boundaries and
  WSL2-only changed-science qualification remain disclosed.
- No 2,000-GSE rerun and no reads transfer for G7.

## Release-GO checklist (for the next authority)

1. Authorized merge/tag/asset publication; publish archive + `.sha256` sidecar.
2. Independent consumer download, SHA-256/manifest/identity comparison.
3. Isolated fresh install and v1.6.2 → v1.7.0 upgrade readback from published
   assets.
4. Only then update Current Formal projections and close Issue #41/#42.

Current source HEAD and final remote identity are recorded in the G7 closeout.

## Release gate

This is not a publication or Current Formal transition. A subsequent
independently reviewed G7 candidate and explicit Owner Release-GO are required
before main push/merge, tag, Release publication or Current Formal promotion.
