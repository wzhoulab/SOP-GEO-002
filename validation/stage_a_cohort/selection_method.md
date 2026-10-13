# Frozen selection method — Issue #28 Stage A

**Status:** frozen before any new candidate Series/GSM screening.  
**Authority:** accepted Stage A boundary in [Issue #28](https://github.com/wzhoulab/SOP-GEO-002/issues/28).  
**Baseline:** Current Formal v1.6.1, tag `v1.6.1` at `5034c368bb4957985bf5916e94ad0b3eadc75c7b`; accepted old roster SHA-256 `9b180367c7ed6e4ea6eb8d6ceb87597508da8cd337251278996b4b2030c9cee8`.

## What the labels mean

The principal denominator is exactly 1,000 distinct GSE accessions: 500 A and 500 B, with one mutually exclusive selection label per GSE. Each remains one independent GEO-002 task. A/B are target-enriched selection/difficulty strata, not reference labels or predictions of future product outcomes. C is recorded separately when direct GEO evidence shows a specific RNA-sequencing candidate with an unresolved or conflicting current assay/member fact; C and OTHER do not fill either quota. Source failure is `UNASSESSABLE`, never C.

- **A:** within this GSE, one or more current GSMs have positive, directly attributable GEO evidence for ordinary conventional broad RNA-seq on bulk/population material. The same GSE's uniformly reviewed Series/GSM field scope contains no evidence of another actual measurement branch. If another actual branch is evidenced in the same GSE alongside bulk RNA-seq, the accession is B, not A.
- **B:** within this same GSE, directly attributable current-member evidence establishes ordinary conventional broad RNA-seq on bulk/population material and at least one distinct actual current assay branch. The branch must be assigned to actual GSMs or explicitly assigned in the current Series experimental design. Sibling GSE evidence is never propagated. Generic keyword co-occurrence, historical-work mentions, GPL count, and SuperSeries status alone are insufficient.
- **C:** a specific positive current RNA-sequencing candidate signal is present, but direct current Series/GSM evidence is genuinely conflicting or insufficient to resolve A versus B. State both the positive evidence and the exact unresolved fact. Missing/unavailable source alone is not C.
- **OTHER:** the returned Series/GSM record gives no qualifying conventional bulk RNA-seq candidate, including a confirmed unrelated, single-cell-only, spatial-only, or special-assay-only record.
- **UNASSESSABLE:** source retrieval/parse failure, target accession mismatch, or incomplete/inconsistent Series-to-GSM membership prevents a decision.

This is a GEO-only cohort-selection screen, not the v1.6.1 eligibility contract. Do not retrieve linked SRA/ENA run-layout evidence, run the GEO-002 eligibility engine, inspect historical product FP/FN or validation outputs for selection, infer eligibility from instrument/read length, or use file availability, downstream reference results, or future product results to select or replace GSEs. The v1.6.1 three-axis eligibility and exact identity hierarchy remain for later separately authorized Stages.

## Frozen source and candidate frames

Use the retained NCBI `db=gds` ESearch/ESummary snapshot `official/20261008T052411Z`, run 2026-10-08 05:24:11–05:27:11 UTC. The complete feasibility directory is hashed in `source_inventory.tsv`; its inventory SHA-256 is `ab37494a577515ed9303bbf9ffab3e54f989205f390577306716dde9d6cf31f0`. Use saved UID-to-accession mappings and actual query translations/warnings, not query text alone. In particular, Q2's `transcriptomics` MeSH expansion and Q3's omitted quoted Title phrase are part of the frozen observed query behavior. The valid Series filter is `GSE[Entry Type]`.

- **A discovery frame:** unique accessions in Q1 ∪ Q2 ∪ Q3 ∪ Q4.
- **B discovery frame:** unique accessions in Q5 ∪ Q6. Q6 is an admitted B discovery source because the pre-Stage random GEO review found true B examples there; Q6 is not treated as C by definition.
- Preserve each query's membership. Deduplicate accession intersections within each frame before ranking; retain cross-frame membership and the separate A/B ranks. Exclude every exact accession in the complete accepted 1,000-GSE v1.6.1 roster before ranking, including historical accessions absent from the current query snapshot. Do not modify or remap the historical roster.
- This cohort is conditional on these frozen GEO query frames, their saved translations and this public-index snapshot. It is not a random sample of all GEO, and no exhaustive family census of the 163k-hit signal universe is claimed.

The reviewed snapshot contains A frame 164,134 accessions, B frame 35,503, and 35,503 cross-frame accessions; after exact old-roster exclusion the frames contain 163,187 and 35,141 accessions, respectively. These are query-frame counts only, not positive A/B counts. Frames are ranked independently by ascending SHA-256 of `seed + NUL + frame_name + NUL + uppercase_GSE_accession`, with accession as tie-breaker. The frozen seed is `SOP-GEO-002-issue28-stage-a-20261009`.

Selection events are interleaved one A rank, then one B rank, starting with A. The stream for each frame therefore retains its frozen hash order. A cross-frame accession is retrieved and adjudicated once, retains both ranks, and can be considered only for the stratum matching its evidence-based exclusive label. Selection conflicts are resolved by the order of the matching A/B event. Continue in that predetermined event order until 500 independent A and 500 independent B remain; never select by title appeal, known product outcome, or convenience. Any unselected screen after one quota is met remains in the ledger.

## Allowed official fields and evidence threshold

The source is the exact requested GEO Series Family SOFT response. Retain the raw response and SHA-256 outside Git; retain a contact-free, field-whitelisted extract and source manifest for selected records in the review branch. Compare the full declared Series `sample_id` roster with parsed GSM entities before classification. Do not silently repair a discrepancy.

The complete frozen whitelist is in `method_freeze.json`: Series `title`, `summary`, `overall_design`, `type`, `relation`, and `sample_id`; GSM `title`, `source_name_ch1`, `characteristics_ch1`, `molecule_ch1`, `extract_protocol_ch1`, `growth_protocol_ch1`, `treatment_protocol_ch1`, `label_ch1`, `label_protocol_ch1`, `hyb_protocol`, `library_strategy`, `library_source`, `library_selection`, `instrument_model`, `platform_id`, and `organism_ch1`. Entity accessions and source/field line numbers are retained for provenance. No contact, submitter, publication, downstream-analysis, or supplementary-file fields are used to establish A/B.

Positive evidence must identify the current GSE/GSM and support both the ordinary conventional broad RNA-seq task and the bulk/population observation. An archive enum alone, generic transcriptome wording alone, an instrument brand, a title detached from current GSM membership, or absence of a special-assay keyword is not enough. Assign each fact to its actual GSM/Series branch before combining it; a shared protocol cannot lend a sibling's method to bulk members. For B, identify the distinct current assay branch and its GSM or explicit current Series design assignment. For A, state which uniformly examined fields support the absence of a second actual branch. Preserve original evidence text and exact field provenance in the selected extract; concise ledger reasons cite that extract by accession and source hash.

## Independence and conflict resolution

1. Exclude exact accession matches to any of all 1,000 v1.6.1 roster entries.
2. For each positive candidate, exclude if its complete parsed GSM membership intersects any available old-cohort GSM membership, or if an official Family SOFT `relation` field at either endpoint directly declares a GEO SuperSeries/SubSeries parent-child link to an old-cohort GSE. Check the old endpoints from the full historical roster and the candidate endpoint; preserve exact edges and source hashes. Retain inaccessible old endpoints and quantify residual risk.
3. Among new selected candidates, exclude a later event if any complete GSM intersects a selected accession or an official relation field at either endpoint directly declares their parent-child link. Preserve the exact pairwise edges. A shared GSM is a direct overlap fact; it is not a license to collapse transitive components.
4. Do not infer a relationship from BioProject/BioSample sharing, similar title, file name, or ordinary research similarity. Record multistep/indirect evidence only for sensitivity review; do not use it as an automatic exclusion.
5. Specifically verify GSE334980: its 62-GSM parent includes 60 GSMs shared with accepted old children GSE334922/GSE334923 and cannot count as independent new B.

The task identity remains one GSE. The random ordering determines which endpoint survives each direct conflict; no transitive family closure is applied.

## Retrieval, replacement, and records

For each accession when first encountered in the interleaved stream, request its official GEO Family SOFT at the accession-specific NCBI FTP URL. Make at most three attempts; 404/410 and other permanent 4xx are terminal, transient HTTP/network failures retry after 2 and 4 seconds, with a 60-second request timeout and at least 0.4 seconds between requests. Log every attempt, URL, status, timestamp, byte count, and response SHA-256. A terminal source failure, nonqualifying class, old overlap, family conflict, or GSM overlap is retained in the ledger and the stream advances to the next preordered candidate. No candidate is manually inserted or replaced out of order. Any necessary change to a discovery query/frame or scientific evidence threshold requires a method amendment before its output can affect selection; a material change to the approved A/B boundary requires Owner decision.

The final review package contains the exact frozen proposed roster, original stratum rank, all screened rows and their reasons, official source hashes/field extracts, old/new overlap edges, attrition counts, source limitations, independent regeneration and spot-audit records, and checksums. The bulky pre-Stage source snapshot and Stage A raw SOFT response bytes remain in the stable WSL evidence directory identified in the README, with a path/size/hash inventory and verification route. The proposed roster is not formally accepted until Owner review in Issue #28.

## Frozen limitations and stop conditions

The existing query snapshot is not exhaustive of GEO; the frame and all reported counts are conditional on it. GEO A/B labels do not establish the v1.6.1 short-read axis, SRA/ENA identity links, downstream eligibility, reference truth, or product outcome. GSE301966 remains an unresolved member of the accepted old roster and is never dropped. If source or family uncertainty prevents proving candidate identity/independence, retain the row as unassessable/excluded and quantify the gap. If 500+500 cannot be achieved under this frozen method, stop and request Owner decision; do not relax thresholds, query new signals after seeing results, or substitute based on later-stage uncertainty.
