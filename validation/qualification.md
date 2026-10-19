# SOP-GEO-002 scientific qualification

This is the **Scientific Qualification** axis: what each actual installed
version was qualified to do under recorded conditions. A version’s evidence is
attributed to the installed artifact actually measured, not merely to the later
release that adopted it.

| Version | Actual installed artifact / tested scope | Qualified capability and boundary |
|---|---|---|
| **v1.5.0** | Exact v1.5.0 release `8e6b479f…` / identity `aa3efcb0…` | Stage A–D installed joint survey on 1,000 GSE with zero read transfers; installed product path, delivery/recovery/handoff. No independent full-reference accuracy claim. Platform evidence remains as recorded in the v1.5.0 tag. |
| **v1.5.1** | Exact v1.5.1 release `7d71b0a6…` / identity `17c8a902…` | Additive-delivery repair; exact artifact and upgrade route focused; inherits unchanged v1.5.0 evidence. |
| **v1.6.0** | Exact v1.6.0 release `90624502…` / identity `9a0ed8ad…` | Stage C installed scientific/identity/transfer qualification on **WSL2 x86_64 and native macOS arm64**; first-round reference-controlled benchmark (30,328 units); zero reads. |
| **v1.6.1** | Exact v1.6.1 release `68973d30…` / identity `3d461d97…` | Changed Python science module focused-qualified on WSL2 x86_64; unchanged runtime/config/vendor inherit v1.6.0; first-round benchmark was measured on installed v1.6.0; zero reads. |
| **v1.6.2** | Exact v1.6.2 release `b82880c5…` / identity `418bcce1…` | Evidence/documentation/version closeout with no scientific module change; second-round target-positive benchmark was measured on exact installed v1.6.1 (38,463 units, GSE 567); v1.6.1 → v1.6.2 install/upgrade focused on WSL2 x86_64; zero-read evidence retained. |
| **v1.7.0 r12** | r12 science `93f88bec…`; r9 full installed development candidate 2×1,000 GSE; r11/r12 separately installed focused replays; final r12 archive `e50341f5…` / identity `6517998e…` | Two distinct frozen rounds measured on **WSL2 x86_64** with zero reads; reference-conditioned and same-key paired metrics; pretransfer approved-SRR → expected-FASTQ scope; documented reference/Input challenges and fail-closed UNRESOLVED limits. **No fresh v1.7.0 scientific run on native macOS arm64 was performed**; changed science is not claimed as macOS-qualified. |
| **v1.7.0 Formal** | Published v1.7.0 release (`dfa00464…` archive / `f792c304…` identity); science `93f88bec…`; see [v1.7.0 qualification](v1.7.0/qualification/README.md) | Current Formal v1.7.0 after authenticated GitHub Release download, manifest/identity verification, fresh install and v1.6.2→v1.7.0 upgrade. WSL2 x86_64 positively qualified; native macOS arm64 v1.7.0 not yet tested/requalified, compatibility unknown. |

## Zero-read and support boundary

Stage F and the v1.7.0 qualification recorded `read_file_transfers_authorized=0`
throughout; no FASTQ/SRA reads were downloaded. ENA/SRA source gaps and
`STOPPED_FOR_REVIEW`/`FAILURE` are source observations, not biological
classifications and not proof that a false approval is harmless.

The portable archive is a packaging format, not a universal platform claim.
v1.7.0’s changed scientific module is qualified from the recorded WSL2 x86_64
installed evidence; macOS arm64 is not claimed for the changed science without
new native evidence.
