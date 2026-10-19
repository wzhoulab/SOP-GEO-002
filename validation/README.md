# SOP-GEO-002 scientific evidence navigation (v1.5.0–v1.7.0)

This is the primary reading entry for the product’s scientific evidence,
revision history and qualification. It is intentionally short: the detailed
per-run records, original cohorts/references and machine results remain in
their original paths and release tags.

## Start here

| Axis | First reading | What it answers |
|---|---|---|
| **Scientific Benchmark** | [benchmarks.md](benchmarks.md) | Which cohort/reference, which exact installed product was measured, what was observed, and under which conditions |
| **Scientific Revision History** | [revision_history.md](revision_history.md) | Which scientific question changed at each version/Stage and where the accepted evidence lives |
| **Scientific Qualification** | [qualification.md](qualification.md) | What each actual installed version was qualified to do, including platform and zero-read boundaries |
| **v1.7.0 accepted science** | [stage_f/README.md](stage_f/README.md), [stage_f/stage_f_summary.json](stage_f/stage_f_summary.json), [stage_f/r1_33_key_audit.tsv](stage_f/r1_33_key_audit.tsv) | r9 full installed two-round evidence, r11/r12 focused replays and equivalence, paired metrics, 33-key audit |
| **Stage G release preparation** | [stage_g/README.md](stage_g/README.md) | Local v1.7.0 formal-release candidate, packaging/lifecycle qualification and prepublication handoff |
| **Second-round installed v1.6.1 benchmark** | [stage_c_stress/README.md](stage_c_stress/README.md) | Original 1,000-GSE TARGET-positive stress test measured with exact installed v1.6.1 |
| **Second-round reference/cohort** | [stage30_ai_reference/README.md](stage30_ai_reference/README.md) | Accepted 1,000-GSE cohort and 38,463-unit independent reference |
| **First-round detailed historical narrative (v1.6.0-era)** | [v1.6.1_release_closeout.md](v1.6.1_release_closeout.md); [full v1.6.2-era narrative in tag v1.6.2](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.6.2/validation/README.md) | Exact v1.6.0 installed measurement, corrected reference, v1.6.1 corrections and retained limitations |

## v1.7.0 at a glance

| Item | Value |
|---|---|
| Accepted scientific source | r12 commit `e746b9d41b70907f4287a9fcf82aac6737c95b81`; science `python/geo_eligibility.py` SHA-256 `93f88bec2e171ce2ab519b6025e5681d2c0413d368890dd7d1b4504db4652348` |
| Stage F final candidate | archive `e50341f54a5feec234b8ef4a39a03c24241d4cbcd622cf3d56ea571fb6b16a1d`; identity `6517998ec03c799cdbe9a92348cab86fb06751f92d01e30cae64fea612d84787` |
| Stage F Owner acceptance | [Issue #40 comment #6257186346](https://github.com/wzhoulab/SOP-GEO-002/issues/40#issuecomment-6257186346) (Issue #40 closed completed) |
| Round 1 | 1,000 GSE; 30,328 reference units; historical installed v1.6.0; reference-conditioned sensitivity **98.55 %** (11,718/11,891), specificity **99.76 %** (12,560/12,590); GSE **359** vs 355 |
| Round 2 | 1,000 GSE; 38,463 reference units; historical installed v1.6.1; sensitivity **95.31 %** (11,880/12,465), specificity **99.80 %** (16,855/16,888); GSE **585** vs 567 |
| Same-key both-determinate | R1 25,632 keys; R2 28,030 keys; separately conditioned, not substitutes for the reference-conditioned denominators |
| Residual reference-NON_TARGET approvals | R1 **30**, R2 **33**; independently investigated reference/ordinary-Input challenges, not zero FP |
| Fail-closed limits | R1 30 + R2 77 new `UNRESOLVED/ASSAY_REVIEW_REQUIRED`; GSE194172 12; GSE15292 936 unavailable |
| Pretransfer / reads | R1 13,136 relationships / 21,658 supported expected objects; R2 13,015 / 19,462; `read_file_transfers_authorized=0` throughout |

**Provenance:** r9 ran both original 1,000-GSE rosters directly through the
installed development candidate. r11 and r12 were separately installed,
identity-bound candidates; every changed GSE was replayed through the real
entry, and unaffected observations are inherited under the Stage F §9
exact-key equivalence. r12 did not directly rerun all 2,000 GSE. The two rounds
are separate cohorts/references and are never pooled.

## Version index

| Version | Exact installed artifact / identity | Primary evidence |
|---|---|---|
| v1.5.0 | archive `8e6b479f…`; identity `aa3efcb0…` | [tag v1.5.0 navigation](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.5.0/validation/README.md); Issue #15 |
| v1.5.1 | archive `7d71b0a6…`; identity `17c8a902…` | Issue #18; inherits v1.5.0 |
| v1.6.0 | archive `90624502…`; identity `9a0ed8ad…` | [v1.6.0 closeout](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.6.0/validation/v1.6.0_release_closeout.md); Issues #20–#23 |
| v1.6.1 | archive `68973d30…`; identity `3d461d97…` | [v1.6.1_release_closeout.md](v1.6.1_release_closeout.md); Issues #25–#26 |
| v1.6.2 | archive `b82880c5…`; identity `418bcce1…` | [v1.6.2_release_closeout.md](v1.6.2_release_closeout.md); Issue #32; tag `v1.6.2` |
| v1.7.0 r12 | stage archive `e50341f5…`; identity `6517998e…` | [stage_f/README.md](stage_f/README.md); Issues #39–#40 |
| v1.7.0 Stage G candidate | local prepared release candidate; see [stage_g/README.md](stage_g/README.md) | Issue #41; not yet published |

## Frozen evidence and preservation

The original machine tables, cohorts, references, scripts, Stage-C/Stage-F
records and closeout notes stay in their original paths and release tags.
They must not be renamed, moved, rewritten or rehashed to make a navigation
format look uniform. The `validation/stage_g/frozen_inventory.tsv` snapshot
binds the pre-Stage-G files for change control; the Stage G release record
documents the post-change check.

No v1.5.0 full-reference accuracy is asserted because no such accepted full
reference-controlled 1,000-GSE result exists. The v1.5.0 entry reports only the
actual installed survey and its recorded limitations. Reference challenges and
fail-closed UNRESOLVED are part of the current product limits, not errors to
hide.
