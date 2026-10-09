# Stage B audit hash encoding

**Frozen:** 2026-10-09T14:55:35Z, before audit sample selection or sampled label review.

This record makes the byte serialization of the precommitted method in
`method_freeze.md` executable. It does not change the population, criteria,
strata, category list, sample limits, or scientific adjudication rules.

- GSE random ranks use UTF-8 bytes of
  `SOP-GEO-002-issue29-stage-b-audit-v1\0GSE\0<GSE>`.
- Unit random ranks use UTF-8 bytes of
  `SOP-GEO-002-issue29-stage-b-audit-v1\0UNIT\0<GSE>\0<GSM>\0<SRX-or-GSM_ONLY>`.
- Sort by the SHA-256 hex digest, then by the canonical accession key. Apply the
  frozen limits of 20 GSEs or 30 units per `A/B × state` random cell.
- Targeted unit cases use the same unit digest for rank. For a multi-SRX GSM,
  rank the GSM by its lowest sibling-unit digest and review all its sibling
  units. For a mixed-assay GSE, rank by the GSE digest and review the lowest
  unit digest in one explicit broad-task and one explicit non-target-task
  branch. For a target-with-sibling GSM, rank by the lowest digest among one
  target unit and one non-target/unresolved sibling; review that pair. Other
  categories are unit cases and are ranked by the unit digest.
- Every selected category case is kept separate in the audit record. Overlap
  between categories is reviewed once and carries all applicable category
  names. Targeted checks do not replace the independent random samples.

The full unit list was not sampled to choose these encodings. The reference
builder had produced candidate labels before this byte-level clarification,
but no random or targeted audit accession had been selected or examined.
