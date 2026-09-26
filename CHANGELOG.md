# Changelog

## 1.5.0 candidate — Stage D qualification in progress

- Stage A adds member-scoped bulk, conventional transcriptome, and short-read
  judgments with linked official source evidence before selection.
- Stage B writes the 11-column BRS-001 producer handoff for complete delivered
  units and refines library metadata and readiness interpretation.
- Stage C adds concise terminal outcomes, a seven-section Run README, Doctor,
  and explicit maintenance reporting.
- Stage D aligns the single maintained lifecycle source and candidate packaging
  with BENEDICT, removes the redundant uninstall shell, and validates the
  installed command and survey cohort. An ENA response that does not establish
  paired mate identities now stops for review before transfer, and an empty
  approved-run file response is kept as an explicit source gap. A protocol
  describing DNase removal of genomic-DNA contamination no longer turns an
  mRNA library into a genomic-DNA assay. A concatenated protocol no longer
  attributes an Iso-Seq method to the instrument named in a separate
  Illumina sequencing statement. The controlled fetchngs samplesheet and
  mapping projection now escapes deposited quote characters in CSV fields,
  preserving run/file columns for titles containing quotes and commas.
  Uninstall remains callable when ordinary runtime payload is missing and
  restores its ownership controls after a caught deletion error or interrupt,
  so the installed command can retry without reconstructing payload files.
  Maintenance reports an observed upstream
  workflow-layout change as `CHANGED` while
  retaining the active fetchngs projection. Outcomes and limitations are
  recorded in `validation/stage_d/` as they are established.

This source version is not a Formal release. The installed Formal v1.2.0 and
its accepted results are unchanged. Do not treat a candidate bundle or
producer handoff as downstream BRS acceptance.

## 1.2.0 Formal

The previous Formal release preserved the v1.1 scientific scope and removed
fixed count and byte caps while retaining identity, integrity, free-space,
and no-clobber gates. Its release identity is recorded in
[the repository evidence](https://github.com/wzhoulab/SOP-GEO-002/blob/dev/v1.5.0-stage-d/validation/v1.2.0_formal_release_identity.md).
