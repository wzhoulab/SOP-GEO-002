# v1.6.2 Stage A cohort — Owner review package

**State:** proposed candidate roster; pending designated Owner review in Issue #28. The candidate proceeds conditionally on the available historical family evidence, with the limitation below stated explicitly.

**Boundary:** Issue #28, cohort construction and freeze only. Current Formal remains v1.6.1.

This package records the frozen selection method, complete candidate screening decisions, source and membership identities, the proposed exact 500+500 roster, conflict and historical-cohort reconciliation, deterministic spot-audit outcomes, and a separate integrity recomputation. A and B are GEO-level selection/difficulty labels. They are not GEO-002 `TARGET`/`NON_TARGET` reference answers and do not establish v1.6.1 short-read eligibility.

## Read first

1. [Selection method](selection_method.md) and its machine-readable identity in [method_freeze.json](method_freeze.json).
2. [screening_decisions.tsv](screening_decisions.tsv) for all 6,160 interleaved screening events, source and exact Series/GSM membership status, evidence-linked A/B/C/OTHER decisions, and exclusions or rejection reasons.
3. [candidate_cohort.tsv](candidate_cohort.tsv) for the proposed exact roster and selection positions; verify it against [candidate_cohort.sha256](candidate_cohort.sha256).
4. [candidate_roster_build.json](candidate_roster_build.json) and [independent_integrity.json](independent_integrity.json) for build and independent-recomputation results, including the explicit conditional limitation.
5. [spot_audit_plan.md](spot_audit_plan.md), [spot_audit_plan.json](spot_audit_plan.json), and [spot_audit.tsv](spot_audit.tsv) for the frozen sample plan and actual random and targeted audit outcomes.
6. [source_inventory.tsv](source_inventory.tsv) for the retained pre-Stage feasibility snapshot.
7. [old_roster_relation_source_manifest.tsv](old_roster_relation_source_manifest.tsv), [old_roster_direct_relation_edges.tsv](old_roster_direct_relation_edges.tsv), [old_roster_relation_raw_inventory.tsv](old_roster_relation_raw_inventory.tsv), and [candidate_old_family_relation_edges.tsv](candidate_old_family_relation_edges.tsv) for historical and candidate-to-old GEO family evidence. The frozen old GSM membership input is [old_cohort_gsm_membership.tsv.gz](old_cohort_gsm_membership.tsv.gz); its two identity gaps are described below. Candidate-to-old shared GSM intersections are in [candidate_old_gsm_overlap_edges.tsv](candidate_old_gsm_overlap_edges.tsv).

## Candidate result

The screening traversed 3,080 A-frame and 3,080 B-frame events, yielding 6,109 unique official GEO Family SOFT sources. All 6,109 retrieved sources parsed successfully and each declared Series GSM roster exactly matched the parsed sample entities. After applying the frozen A/B evidence rules, old-cohort exclusions, and selected-candidate conflict priority, 1,425 independent A candidates and 503 independent B candidates remained.

The proposed roster contains 500 A and 500 B Series. Its SHA-256 is `0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`. The quota crossings are A: GSE260775 at frame rank 1,178/event 2,355; B: GSE260458 at frame rank 3,057/event 6,114. Five later candidates lose direct shared-GSM and reciprocal family conflicts under frozen matching-event order. The independent verifier recomputed membership, source identities, old-cohort exclusions, pair losers, quota crossings, and the final roster hash; it found no selected cross-roster shared-GSM or direct-family conflict.

The deterministic random audit reviewed 25 accessions in each of four frozen strata (selected A, selected B, not-selected A frame, and not-selected B frame). All 100 sampled Series were confirmed against exact Series/GSM evidence. Targeted checks and pre-roster label corrections are reported separately in [spot_audit.tsv](spot_audit.tsv); they are not added to the random-audit denominator. The audit record SHA-256 is `3e78ee88cc869c7e7dad6c49688abccecc28f35313e8125c32f39071035783a4`.

## Historical comparison and limitation

The historical comparison roster is the accepted v1.6.1 [cohort_manifest.tsv](../cohort_manifest.tsv) at tag `v1.6.1`, SHA-256 `9b180367c7ed6e4ea6eb8d6ceb87597508da8cd337251278996b4b2030c9cee8`. Its membership is unchanged. Five otherwise-positive candidates were excluded by exact old GSM overlap or direct family relation. Across available old evidence, 189 shared-GSM edges and 18 directional candidate/old family edges were recorded.

The frozen old GSM membership input contains records for 998 distinct accessions in the accepted 1,000-row old roster; it has no member rows for GSE301966 or GSE328870. The GSE301966 Family SOFT request returned HTTP 404. GSE328870's retrieved Family SOFT parsed, but contains no GSM sample entities and no relation entries. Across all 1,000 old Family SOFT requests, 999 parsed, none had a parse error, and 340 direct relation rows were extracted from available sources. User direction is to proceed with a conditional roster and state this limitation explicitly. Exact historical GSM independence is not established for those two roster identities, and no complete historical family/GSM independence census is claimed.

The targeted GSE334980 regression check found 60 of its 62 GSMs overlap accepted old-cohort children GSE334922 and GSE334923 (12 and 48, respectively), and its Family SOFT directly links it to both. The remaining two GSMs are shared with GSE334924, which is not in the accepted old roster. GSE334980 is therefore not independent of the accepted historical cohort; the evidence does not support saying that all 62 GSMs overlap the accepted old roster.

## Source evidence location

The exact old GSM membership input has SHA-256 `9e99ef75e6a481c42522f36439ce54c3516e1c93224735d939dc2524aecfcb59`. The 1,000 old-roster Family SOFT requests ran in roster order from 2026-10-09 02:41:33Z through 02:52:04Z. `old_roster_relation_raw_inventory.tsv` maps each available response to its byte count and SHA-256. All retrieved raw old responses remain outside Git at `/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/old_roster_family_sources_20261009T024127Z/raw_family_soft/`.

Candidate raw Family SOFT responses, field extracts, and the candidate source manifest remain outside Git at `/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/candidate_family_sources_20261009T025256Z/`. Per-accession source hashes and field-line provenance are recorded in `screening_decisions.tsv`; the spot audit references the exact extracts and source hashes used for each sampled or targeted outcome.

## Acceptance boundary

The roster remains proposed pending Owner review. Stage A does not build the independent reference, run GEO-002 classification or the installed product on these GSEs, resolve linked SRA/ENA eligibility, run pre-transfer, transfer FASTQ/read files, change the product contract, merge, tag, or release.
