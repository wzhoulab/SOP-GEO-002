# v1.6.2 Stage A cohort — Owner review package

**State:** candidate roster under Stage A construction; not yet Owner accepted.  
**Boundary:** Issue #28, cohort construction and freeze only. Current Formal remains v1.6.1.

This directory will contain the frozen selection method, the complete candidate screening ledger, evidence-linked A/B selection decisions, the exact proposed 500+500 roster, and an independent integrity report. A and B are GEO-level selection/difficulty labels. They are not GEO-002 `TARGET`/`NON_TARGET` reference answers and do not establish v1.6.1 short-read eligibility.

## Read first

1. [Selection method](selection_method.md) and its machine-readable identity in `method_freeze.json`.
2. `screening_ledger.tsv.gz` for every screened accession, event order, evidence source, disposition, and exclusion/rejection reason.
3. `candidate_cohort.tsv` for the proposed exact roster and selection position.
4. `independent_integrity.json` and the checksum file for independently regenerated counts, identities, and family constraints.
5. `source_inventory.tsv` for the retained pre-Stage feasibility source snapshot. Stage A raw Family SOFT response bytes and the full working inventory are retained under `/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/`, outside Git; its final inventory and restore instructions will be recorded here.

## Identity and acceptance

The historical comparison roster is the accepted v1.6.1 `validation/cohort_manifest.tsv` at tag `v1.6.1`, SHA-256 `9b180367c7ed6e4ea6eb8d6ceb87597508da8cd337251278996b4b2030c9cee8`. It is not modified. The proposed v1.6.2 roster becomes an accepted frozen cohort only after Owner review in Issue #28. The candidate bytes and hash will not change after this Stage's final verification; any later authorized change must produce a new candidate identity and evidence.

Stage A does not build the independent reference, run GEO-002 classification or the installed product on these GSEs, resolve linked SRA/ENA eligibility, run pre-transfer, transfer FASTQ/read files, change the product contract, merge, tag, or release.
