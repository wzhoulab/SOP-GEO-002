# GEO Series attribution review

This is a bounded attribution review for the frozen A500/B500 cohort. It applies the complete current GEO Family SOFT records, the exact current Series roster, direct current GSM declarations, and official SRA/ENA records attached only through each exact GEO `Sample_relation` edge. Series text never creates a member or SRX relationship.

## Complete scan and scope rule

The full 1,000-GSE current source scan produced 1,923 candidate clauses in 795 GSEs. The scan inventory is `../review/full_cohort_series_scan/series_candidate_clauses.tsv` (SHA-256 `e279e2a21e2c01b039cf16457d510a7a2ee2c694c18d1332347c615e71e59867`); its summary confirms all 1,000 current GEO sources were present. None of the candidate clauses literally named a GSM or SRX. The scan is a candidate inventory, not an authority to propagate text.

Under method amendment 04, only a current `Series_title` or `Series_overall_design` clause may be considered for common assignment. The roster must be exact, the clause must cover the whole roster or a directly declared subset, every assigned GSM must have its own exact SRX edge, the exact member and experiment evidence must agree, and the statement must add a rule-qualified fact without a competing branch. Abstract-like `Series_summary` clauses are excluded from assignment. Every assignment records raw line, occurrence, clause, hash, member evidence IDs, exact GEO relation IDs, every fact row from the exact SRA EXPERIMENT package, every exact ENA run row, and its case-specific rationale.

## Assigned case

Only `GSE225266` received a common Series assignment. Its exact current roster has ten GSMs; every current member declares source `Liver`, RNA-Seq strategy, and RNA extraction/library preparation, and each has one exact current GEO `GSM→SRX` edge. All ten exact SRA EXPERIMENT packages and their ENA run rows were reviewed for the same SRX; they agree on transcriptomic RNA-Seq and do not reveal a competing special, cell-resolved, or long-read branch. The current Series title, “Bulk liver transcriptomics from control and TPN-fed neonatal pigs,” describes that complete roster and contributes the bulk observation fact to each exact unit.

The exact ten member assignments and their complete source anchors are in the packaged `common_series_scope.tsv`, grouped under `GSE225266_BULK_LIVER_ALL_ROSTER_OBSERVATION`. The builder revalidates each row against the raw current Series line, complete roster, exact edge, and cited anchor IDs. The independent verifier reparses raw Family SOFT and independently evaluates all ten assigned units.

## Reviewed but not assigned

- `GSE163116` is a mixed-method Series: its overall design names ChRD-PET, ssDRIP-seq, whole-transcriptome RNA-seq, and ATAC-seq. Its two exact current GSM/SRX units are judged from their own sample and exact experiment facts; a general Series clause is not propagated across those assay branches.
- `GSE193945` explicitly combines ribosome profiling with total RNA sequencing. The exact sibling regression keeps `GSM5823979` Ribo-Seq evidence separate from `GSM5823994` total RNA evidence; shared protocol text does not cross their SRX branches.
- `GSE100245` describes both in-planta and in-vitro mycelia. Those are distinct current specimen groups, so a full-roster clause cannot establish an unrecorded group boundary. Each member retains its own GSM and exact SRX evidence.
- `GSE110469` describes sorted fetal/adult T-cell populations. Current GSM extraction records and exact experiment relations give member-level population evidence, including the stated 250,000-cell extractions; Series prose is not needed to manufacture that relationship.
- `GSE81484` has a uniform six-member RNA-seq design, but each exact GSM and SRX directly supplies the mRNA selection, RNA-Seq, and platform evidence. No common Series assignment was needed to resolve those facts.

The other candidate clauses remain unassigned unless a deterministic full-roster or direct-member scope and concordant exact-source anchors are recorded. This preserves those clauses for review without treating their presence, a majority pattern, or cohort-level similarity as sample-level evidence. Unassigned text never overrides direct same-unit conflicts or converts an insufficient axis to a binary state.
