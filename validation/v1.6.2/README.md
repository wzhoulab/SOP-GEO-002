# v1.6.2 — second-round target-positive evidence and Formal closeout

**Release status:** Formal v1.6.2, archive `SOP-GEO-002-v1.6.2.tar.gz`,
SHA-256 `b82880c5d0017459b79d731d0e2a872144ae1fd15ecd65c5b35944c0c07d1f02`,
portable identity `418bcce188ac7e9131067781a8f219feed4b105c14a8063bafb38813915ad6d8`.
The release was an evidence/documentation/version closeout over v1.6.1 and
changed no scientific behavior. The immutable record is
[`../v1.6.2_release_closeout.md`](../v1.6.2_release_closeout.md) and
[Issue #32](https://github.com/wzhoulab/SOP-GEO-002/issues/32).

## What this release's scientific evidence measured

- **Cohort:** 1,000 independently selected TARGET-bearing GSE, A500/B500
  selection strata. The final cohort/reference was accepted under
  [Issue #30](https://github.com/wzhoulab/SOP-GEO-002/issues/30),
  [acceptance #6098392805](https://github.com/wzhoulab/SOP-GEO-002/issues/30#issuecomment-6098392805).
  The earlier Stage A candidate remains the historical
  [Issue #28](https://github.com/wzhoulab/SOP-GEO-002/issues/28) record,
  conditionally accepted at
  [#6081927803](https://github.com/wzhoulab/SOP-GEO-002/issues/28#issuecomment-6081927803);
  its original README is retained as a proposed/pending historical record.
- **Reference:** 38,463 member/library units = 19,927 TARGET / 18,346
  NON_TARGET / 190 UNRESOLVED.
- **Actual installed product:** the complete second-round stress test used
  exact installed **v1.6.1**, not v1.6.2. It is v1.6.2 release evidence, but
  not a full v1.6.2-installed science run.
- **Result:** GSE correct TARGET recognition **567/1,000**; paired-determinate
  sensitivity **11,271/12,373 = 91.1 %**, specificity
  **16,577/16,736 = 99.05 %**; 159 reference-NON_TARGET units falsely called
  TARGET, of which 129 entered supported frozen expected-artifact sets
  (211 expected FASTQ objects across 12 GSEs).
- **Reads:** zero. `read_file_transfers_authorized=0` in all 1,000 journal
  rows; no FASTQ/SRA payload is part of the evidence.
- **Stage C acceptance:** [Issue #31](https://github.com/wzhoulab/SOP-GEO-002/issues/31),
  [acceptance #6135896418](https://github.com/wzhoulab/SOP-GEO-002/issues/31#issuecomment-6135896418).

## Read first

| Evidence | Entry |
|---|---|
| Formal v1.6.2 release record | [`../v1.6.2_release_closeout.md`](../v1.6.2_release_closeout.md), [Issue #32](https://github.com/wzhoulab/SOP-GEO-002/issues/32) |
| Stage A cohort construction and acceptance history | [`cohort/README.md`](cohort/README.md), [`../stage_a_cohort/README.md`](../stage_a_cohort/README.md) |
| Independent reference / Issue #30 | [`independent_reference/README.md`](independent_reference/README.md), [`../stage30_ai_reference/README.md`](../stage30_ai_reference/README.md) |
| Actual installed-v1.6.1 stress test | [`installed_v1.6.1/README.md`](installed_v1.6.1/README.md), [`../stage_c_stress/README.md`](../stage_c_stress/README.md) |
| Focused v1.6.2 installed-entry evidence | [`../v1.6.2_focused_execution.tsv`](../v1.6.2_focused_execution.tsv) |
| Pre-G7 frozen inventory snapshot | [`../stage_g/frozen_inventory.tsv`](../stage_g/frozen_inventory.tsv) |

The large cohort/reference/stress tables remain at their canonical paths.
Their `integrity.json` hashes, reproduction scripts, relative links and
accepted identities are path-bound; this directory does not duplicate them.

## Known limits

The benchmark is target-positive and conditional; it is not a GEO prevalence
or full-denominator accuracy estimate. 7,542 reference TARGET units were
product abstentions; 936 GSE15292 units are unavailable from a temporary GEO
roster failure and are not negatives. 190 reference UNRESOLVED units are not
false negatives or true negatives. B selection stratum 500 is not the same as
the 448 independently confirmed mixed-assay subset or the 52 mixed-UNCONFIRMED
GSEs. The platform and zero-read boundaries are those recorded in Stage C and
the v1.6.2 closeout.
