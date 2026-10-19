# SOP-GEO-002 scientific revision history

This is the **Scientific Revision History** axis. It records the scientific
question, the accepted change and the evidence identity; it does not replace
the original per-run records or Issue adjudications.

| Version | Scientific question / change | Acceptance and evidence |
|---|---|---|
| **v1.5.0** | Stage A–D joint survey: one-GSE task, GSM selection, identity, discovery, delivery, recovery, handoff and Run README. No independent full-reference accuracy claim. | Issues #11–#14 accepted at `ab0c5806bb8574c47e02449aeb904f179ca8d25e`; closeout Issue #15; archive `8e6b479f…`, identity `aa3efcb0…`. Evidence remains in tag `v1.5.0`. |
| **v1.5.1** | Additive-delivery repair over v1.5.0; no scientific contract change. | Issue #17; closeout Issue #18; archive `7d71b0a6…`, identity `17c8a902…`. |
| **v1.6.0** | G1–G5 metadata/UMI/strand contract, R1–R3 runtime corrections, controlled fetchngs 1.13.0 projection; first-round reference-controlled benchmark. | Stage A #20, Stage B #21, Stage C #22; release #23; archive `90624502…`, identity `9a0ed8ad…`; WSL2 x86_64 + native macOS arm64 Stage C qualification. |
| **v1.6.1** | Contract-preserving scientific corrections: 1,071 evidence-qualified rows corrected (232 confirmed but unfixed), including end-tag, strand-specific cDNA, DNB/circRNA, RiboLace, m5C and sibling-branch scopes. The **first-round benchmark** was measured with installed v1.6.0; v1.6.1 applied the corrections and focused installed checks. | Issue #25 accepted at `d9e5291e…`; release #26; archive `68973d30…`, identity `3d461d97…`; v1.6.0 → v1.6.1 lifecycle focused on WSL2. |
| **v1.6.2** | Evidence/documentation/version closeout; no scientific behavior change. The **second-round target-positive benchmark** was measured with installed v1.6.1 and belongs to v1.6.2 release evidence; it is not a full v1.6.2-installed science run. | Issue #32; tag `v1.6.2` at `a16ec78…`; archive `b82880c5…`, identity `418bcce1…`; v1.6.1 → v1.6.2 lifecycle focused on WSL2. |
| **v1.7.0 Stage E** | Accepted current-member branch attribution and special-assay repairs (E1–E6 scope): shared multi-branch/sibling text, Input semantics, current-member process fields. | Issue #39; accepted Stage E head `52001d3be5771c8842d2ca41a40a731ce360cbe5`. |
| **v1.7.0 Stage F r1–r12** | Installed-candidate two-round validation and proportional closure: r9 full rounds; r2–r12 focused mechanism repairs (branch/Input/RIP/polyribosome/RNC/FLAG/Quant-seq/CHIRP/amplicon/IVT/IP-only/bisulfite/fraction-IP/Clicked); r12 33-key historical audit. | Issue #40; final r12 commit `e746b9d…`, archive `e50341f5…`, identity `6517998e…`, science `93f88bec…`; Owner acceptance #6257186346; r9 full 2×1,000, r11/r12 focused/equivalence. |
| **v1.7.0 Stage G/G7** | Version-first validation organization, release-facing documentation, final G6 security closures and G7 release qualification; no science change. | Issue #42 (parent #41); [v1.7.0 qualification](v1.7.0/qualification/README.md); [GitHub Release](https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.7.0); Current Formal v1.7.0. |

## Preservation rules

- The original v1.5.0–v1.6.2 records remain in their release tags and original
  paths. The v1.6.2-era detailed first-round narrative is retained at
  [tag v1.6.2 validation/README.md](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.6.2/validation/README.md).
- Stage F `validation/stage_f/` is accepted evidence; Stage G does not recompute
  or replace its machine outcomes.
- Any future reference revision or scientific reanalysis is a separate
  versioned process, not a retrospective edit of these records.
