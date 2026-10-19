# v1.6.1 — first reference-controlled release evidence

**Release status:** Formal v1.6.1. Archive `SOP-GEO-002-v1.6.1.tar.gz`,
SHA-256 `68973d30b491d869484ba02ad326344544e8377936bc0f2675e102439893a677`,
portable identity `3d461d976ca42bc3c28bc7ff70b7dc8a75b2a45b3129adaf56ea4ace8c2e4a8c`.
The immutable release record is
[`../v1.6.1_release_closeout.md`](../v1.6.1_release_closeout.md) and
[Issue #26](https://github.com/wzhoulab/SOP-GEO-002/issues/26).

## What this version qualified

- **Scientific capability:** first reference-controlled 1,000-GSE heterogeneous
  survey of the bulk, conventional broad-RNA, short-read admission task.
- **Actual installed measurement:** the complete first-round stress run used
  **exact v1.6.0**, not v1.6.1. v1.6.1 then applied accepted scientific
  corrections and qualified the changed Python science module with focused
  installed runs.
- **Frozen cohort/reference:** 1,000 GSE; **30,328 reference member units**
  = 13,765 TARGET / 13,230 NON_TARGET / 3,333 UNRESOLVED.
- **Result:** original installed-v1.6.0 comparison: GSE correct TARGET
  recognition **355**; reference-conditioned paired sensitivity
  **11,690 / 11,941 = 97.90 %**, specificity **11,409 / 11,661 = 97.84 %**.
- **Corrections:** 1,071 evidence-qualified product-defect rows corrected and
  232 confirmed but unfixed; 42 known reference errors and 8,697
  unresolved-ownership rows remain explicitly recorded. The v1.6.1 release
  itself did not rerun the full cohort under installed v1.6.1.
- **Reads:** `read_file_transfers_authorized=0` in the accepted evidence; no
  FASTQ/SRA reads were downloaded.

## Read first

| Evidence | Entry |
|---|---|
| Formal qualification and artifact identity | [`../v1.6.1_release_closeout.md`](../v1.6.1_release_closeout.md), [Issue #26](https://github.com/wzhoulab/SOP-GEO-002/issues/26) |
| Frozen cohort and independent reference | [`cohort_reference/README.md`](cohort_reference/README.md) |
| Actual installed-v1.6.0 machine results | [`installed_v1.6.0/README.md`](installed_v1.6.0/README.md) |
| v1.6.1 corrections and focused release runs | [`corrections/README.md`](corrections/README.md) |
| Frozen inventory before G7 reorganization | [`../stage_g/frozen_inventory.tsv`](../stage_g/frozen_inventory.tsv) (pre-migration snapshot) |

The canonical large tables remain in their original `validation/` paths because
their relative links, frozen checks, comparison scripts and acceptance records
are path-bound. This directory is the version entry; it does not duplicate
those tables.

## Known limits

The benchmark is not a GEO prevalence estimate. The reference includes
UNRESOLVED units and known reference errors; the unfixed product-defect rows
and unresolved ownership are limits, not passes. Platform evidence remains the
v1.6.0/v1.6.1 record: WSL2 x86_64 plus native macOS arm64 for unchanged
components; the v1.6.1-specific science corrections were focused on WSL2
x86_64.
