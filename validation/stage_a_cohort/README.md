# v1.6.2 Stage A cohort — Owner review package

**State:** candidate roster under Stage A construction; not yet Owner accepted.  
**Boundary:** Issue #28, cohort construction and freeze only. Current Formal remains v1.6.1.

This directory will contain the frozen selection method, the complete candidate screening ledger, evidence-linked A/B selection decisions, the exact proposed 500+500 roster, and an independent integrity report. A and B are GEO-level selection/difficulty labels. They are not GEO-002 `TARGET`/`NON_TARGET` reference answers and do not establish v1.6.1 short-read eligibility.

## Read first

1. [Selection method](selection_method.md) and its machine-readable identity in `method_freeze.json`.
2. `screening_ledger.tsv.gz` for every screened accession, event order, evidence source, disposition, and exclusion/rejection reason.
3. `candidate_cohort.tsv` for the proposed exact roster and selection position.
4. `independent_integrity.json` and the checksum file for independently regenerated counts, identities, and family constraints.
5. `source_inventory.tsv` for the retained pre-Stage feasibility source snapshot.
6. `old_roster_relation_source_manifest.tsv`, `old_roster_direct_relation_edges.tsv`, and `old_roster_relation_raw_inventory.tsv` for the old-cohort GEO family evidence. The exact old GSM membership input is `old_cohort_gsm_membership.tsv.gz`.

## Source evidence location

The exact old GSM membership input has SHA-256 `9e99ef75e6a481c42522f36439ce54c3516e1c93224735d939dc2524aecfcb59`. The 1,000 old-roster Family SOFT requests ran in roster order from 2026-10-09 02:41:33Z through 02:52:04Z. The contact-free manifest records 999 parsed responses, zero parse errors, and one unavailable source, GSE301966; that accepted historical identity remains in the roster and is not dropped. The 340 direct relation rows are derived only from each requested old Series `relation` field.

All retrieved raw responses remain outside Git at `/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/old_roster_family_sources_20261009T024127Z/raw_family_soft/`. `old_roster_relation_raw_inventory.tsv` maps every response filename to its byte count and SHA-256. The external directory also contains the response-level attempt log and extraction inputs; the branch contains their contact-free manifests and the exact inventory. Candidate Family SOFT response bytes and their final inventory will be retained under the Stage A evidence root recorded above.

## Identity and acceptance

The historical comparison roster is the accepted v1.6.1 `validation/cohort_manifest.tsv` at tag `v1.6.1`, SHA-256 `9b180367c7ed6e4ea6eb8d6ceb87597508da8cd337251278996b4b2030c9cee8`. It is not modified. The proposed v1.6.2 roster becomes an accepted frozen cohort only after Owner review in Issue #28. The candidate bytes and hash will not change after this Stage's final verification; any later authorized change must produce a new candidate identity and evidence.

Stage A does not build the independent reference, run GEO-002 classification or the installed product on these GSEs, resolve linked SRA/ENA eligibility, run pre-transfer, transfer FASTQ/read files, change the product contract, merge, tag, or release.
