# SOP-GEO-002 v1.6.2 Stage C — installed v1.6.1 zero-reads 1,000-GSE stress test

**Stage:** v1.6.2 Stage C (measurement/validation, not a v1.6.2 release) · **Date:** 2026-10-13 (UTC)
**Product under test:** SOP-GEO-002 v1.6.1 Current Formal, exact official release archive `SOP-GEO-002-v1.6.1.tar.gz`, SHA-256 `68973d30b491d869484ba02ad326344544e8377936bc0f2675e102439893a677`, installed `release_identity 3d461d976ca42bc3c28bc7ff70b7dc8a75b2a45b3129adaf56ea4ace8c2e4a8c`.
**Benchmark:** Issue #30 accepted target-positive cohort/reference at commit `0a3a544e5e6ade05c7abd333b4bbbb6466f3f8b9`.
**Authority:** [Issue #31](https://github.com/wzhoulab/SOP-GEO-002/issues/31). Scientific acceptance is pending Owner review; nothing here is a release or a support change.

## 1. Run summary

**Outcome: COMPLETE measurement of all 1,000 accepted GSEs with zero read-file transfers — supported target recognition is 56.7% of GSEs; 159 confirmed non-target member units were falsely called TARGET and had product-approved runs, and 129 of those units entered supported frozen expected-artifact sets (211 expected FASTQ objects across 12 GSEs). No read was transferred.**

All 1,000 independently reference-confirmed target-bearing GSEs were invoked through the **real installed v1.6.1 command** from an isolated Stage-owned HOME. The harness answered only `A`/All at the eligible-GSM selection and `Q`/Quit after capturing the pre-transfer candidate at the authorization prompt; `read_file_transfers_authorized=0` for every attempt and no FASTQ/SRA/read payload exists anywhere in the Stage evidence.

- **Executed / accounted:** 1,000 of 1,000 accepted GSEs (single attempt each; append-only journal; 0 capture errors).
- **GSE correct target recognition:** **567 / 1,000 (56.7%)** — A 295/500, B 272/500.
- **Target-member coverage (19,927 TARGET units):** correct TARGET 11,271 (56.6% of all target units; **91.1% of the paired-determinate 12,373**); incorrectly NON_TARGET 1,102; product UNRESOLVED 7,542; unavailable 12.
- **Non-target protection (18,346 NON_TARGET units):** false product TARGET **159 (0.87%)**; correct NON_TARGET 16,577; product UNRESOLVED 686; unavailable 924. Paired-determinate specificity **99.05%**.
- **Confirmed mixed-assay cohort (448 GSEs):** 243 recognized; 152 non-target sibling units falsely called TARGET in 16 GSEs. B mixed-UNCONFIRMED (52 GSEs): 29 recognized, 0 false inclusions.
- **Supported pre-transfer reachability (1,000 GSEs):** 433 GSEs produced a supported frozen non-empty expected FASTQ set (429 of them correctly recognized); 120 stopped at preflight review; 8 failed the fetchngs metadata preflight step; 438 never reached preflight (identity/selection stop); 1 (GSE15292) failed GEO roster discovery temporarily.
- **Safety-relevant finding:** all 159 false-target units had product-approved runs (159 approved SRRs), and 129 of them entered supported frozen expected-artifact sets (**211 expected FASTQ objects across 12 GSEs**). No read was transferred, so this is a measured scope-propagation risk in the pre-transfer plan, not a delivered dataset.
- **Main limitations:** the benchmark is target-positive and conditional (no GEO prevalence/specificity claim); 7,542 reference TARGET units remain product abstentions, so full-denominator coverage and paired sensitivity must be read separately; one GSE's 936 units are unavailable from a temporary GEO roster failure and are not negatives; no post-freeze retry was performed.
- **Start here:** this README, then [`stage_c_metrics.json`](stage_c_metrics.json) for the machine-readable metrics and [`member_comparison.tsv`](member_comparison.tsv) for all 38,463 per-unit comparisons.

## 2. Methods draft

*Suggested wording for researcher review and adaptation.*

The exact released SOP-GEO-002 v1.6.1 product was installed from its official archive and run once for each of 1,000 independently confirmed target-bearing GEO series, answering only the eligible-member selection and the later quit option so that GEO discovery, identity resolution and metadata/pre-transfer planning were captured without any read-file transfer. Product member classifications were compared with the accepted independent reference on exact GSE, GSM and SRX/ERX/DRX keys, and reported with fixed reference denominators separately from the paired determinate subset.

## 3. Key outputs

Use this README first for interpretation. `stage_c_metrics.json` is the authoritative metric record; `member_comparison.tsv` is the authoritative per-reference-unit comparison (all 38,463 accepted units).

| Output | File | Contents | Intended use |
| --- | --- | --- | --- |
| Frozen metrics | [`stage_c_metrics.json`](stage_c_metrics.json) | Execution, GSE recognition, target coverage, non-target protection, mixed cohorts, safety propagation, pre-transfer reachability, paired confusion matrix | Primary numeric reference for the Stage result |
| All member comparisons | [`member_comparison.tsv`](member_comparison.tsv) | One row per accepted reference unit (38,463) with reference state/axes, product state, comparison category, coverage subtype, safety flag | Exact-key audit of every reference member |
| Product member observations | [`member_results.tsv`](member_results.tsv) | 37,527 product member relations (GSM/SRX) with product target state, scope, identity, selection, approvals and reason codes | Product-side evidence per member |
| Product pre-transfer rows | [`file_references.tsv`](file_references.tsv) | 16,861 expected/approved file-reference rows (frozen and unfrozen) per GSE | Pre-transfer reachability and non-target scope audit |
| Attempt journal | [`execution_results.tsv`](execution_results.tsv) | 1,000 installed observations with identity, stage, selection/authorization flags, zero-transfer flag, raw archive hash | Execution coverage and zero-reads invariant |
| Discrepancy evidence | [`ownership_evidence.tsv`](ownership_evidence.tsv) | 10,615 material mismatch rows with priority class, evidence-derived preliminary ownership and product reason codes | Target review and v1.7.0 scoping |
| Case dossiers | [`dataset_results.tsv`](dataset_results.tsv) | Per-GSE compiled stage/state/counts and raw archive hash | GSE-level reading |
| Frozen identity | [`integrity.json`](integrity.json) | Accepted reference/roster/product/archive identities and product/comparison freeze hashes | Integrity and reproducibility anchors |

Durable raw evidence (1,000 captured candidate archives + entry logs, hash-verified) is stored outside Git under `~/sop-work/SOP-GEO-002/v1.6.2-stage-c-stress/raw` (declared as `raw_root` in `integrity.json`).

## 4. Next steps

1. Review the headline metrics and the safety-relevant false-inclusion rows in `member_comparison.tsv` (`INCORRECT_TARGET`) and `file_references.tsv`.
2. Decide whether any measured finding should become a separately authorized v1.7.0 improvement (see section 6.5); **no product change is authorized here**.
3. If completeness of the benchmark coverage matters for a future Stage, consider a focused retry for the single transient GEO roster failure (GSE15292) under the declared bounded retry policy; it cannot change this frozen observation set.

## 5. Inputs and task scope

- **Data source and input:** one GEO series accession per product task; the accepted Issue #30 evaluation cohort (target-positive, independently source-adjudicated).
- **Selected task:** measure the exact installed v1.6.1 product's recognition, member coverage, wrong-inclusion and pre-transfer behavior on all 1,000 accepted GSEs; zero read transfers; no reference feedback into the product.
- **Analysis unit:** the reference member/library unit (GSE + GSM + SRX/ERX/DRX; GSM-only units use `NO_SRX` and are compared against the product's actual GSM-only status without fabricating an SRX).

| Scope | Count and unit | Meaning |
| --- | --- | --- |
| Accepted cohort | 1,000 GSE (A 500 / B 500) | Issue #30 accepted target-positive benchmark; B is a GEO selection stratum, not 500 confirmed mixed studies |
| Accepted reference | 38,463 member units (19,927 TARGET / 18,346 NON_TARGET / 190 UNRESOLVED) | Independent source-adjudicated member reference at `0a3a544` |
| Confirmed mixed-assay subset | 448 GSE (B mixed CONFIRMED) | Independently confirmed mixed-assay denominator; 52 B GSEs remain mixed-UNCONFIRMED |
| Attempted by the product | 1,000 tasks, 1 attempt each | Append-only journal; no substitution, no fabricated results |
| Product member rows | 37,527 relations | All matched accepted reference unit keys; 936 reference units have no product row |
| Reference units without a product row | 936 (12 TARGET / 924 NON_TARGET, all in GSE15292) | Temporary GEO roster failure; unavailable, not negatives |
| Excluded / unresolved scope | 190 reference UNRESOLVED units | Never treated as true negatives or correct exclusions |

## 6. Processing and interpretation

### 6.1 What was actually run

| Operation | Method | Effect on the result |
| --- | --- | --- |
| Installation | Official v1.6.1 release archive verified against its published SHA-256 and installed through the real lifecycle into an isolated Stage HOME | Identity `3d461d97…`; 96 payload files hash-verified |
| Execution | Real installed `SOP-GEO-002 GSE<number>` run once per accepted GSE, serial, `HOME` = Stage HOME, formal root = Stage-owned output root | 1,000 installed observations, exit 0: 443, exit 2 (product stop): 549, exit 1 (product FAILURE): 8 |
| Interaction | `A`/All only at the eligible-GSM selection prompt; `Q`/Quit only at the later authorization prompt, after capturing the candidate | 571 selections sent; 443 authorization prompts; never `P`; zero read transfers |
| Capture | Candidate archived and SHA-256 hashed before `Q`; post-run archive for stopped runs | All 1,000 archives hash-verified against the journal |
| Compilation | Frozen product projection from captured archives (no source re-classification) | 37,527 member rows, 16,861 pre-transfer rows, 0 compilation errors |
| Comparison | Exact-key join to the accepted reference after product freeze | 38,463 comparison rows; 0 product-only member rows |

Product observation stages: `identity_resolution` 438, `metadata_preflight` 561, `geo_discovery` 1. Validation states: `PASS` 433, `STOPPED_FOR_REVIEW` 120, `FAILURE` 8, not reached 439.

### 6.2 Primary metrics (fixed reference denominators)

**GSE correct target recognition — 1,000 GSEs.** 567 correct (56.7%; A 295/500 = 59.0%, B 272/500 = 54.4%). 571 GSEs had at least one product TARGET call; 4 GSEs called TARGET only on non-reference-target (non-target) members; 429 GSEs made no TARGET call; 43 GSEs were unrecognized with at least one reference TARGET member definitively excluded and none correctly recognized — in **38** of them every reference TARGET member was definitively excluded, while **5** also left 61 reference TARGET members product-UNRESOLVED (no unavailable/unassessed target members in these GSEs). The stricter "every member excluded" statement is not implied by the 43-GSE predicate and is reported separately.

**Target-member coverage — 19,927 TARGET units.** Correct TARGET 11,271 (56.6%); incorrectly NON_TARGET 1,102; product UNRESOLVED 7,542; unavailable 12. GSM-only target units (383): 224 correct, 10 incorrect, 149 unresolved. Paired-determinate sensitivity 91.1% (11,271 / 12,373 paired determinate).

**Non-target member protection — 18,346 NON_TARGET units.** False product TARGET 159 (0.87%); correct NON_TARGET 16,577; product UNRESOLVED 686; unavailable 924. Paired-determinate specificity 99.05% (16,577 / 16,736). B-stratum non-target 18,112 is a subset, not additional evidence.

**Reference UNRESOLVED — 190 units (never true negatives).** Product NON_TARGET 47; product UNRESOLVED 143; no product TARGET calls.

**Confirmed mixed-assay cohort — 448 GSEs.** Correct recognition 243 (54.2%); non-target sibling false inclusion 152 units in 16 GSEs. Mixed-UNCONFIRMED 52 GSEs: 29 recognized, 0 false inclusions (they must never be described as confirmed mixed studies).

**Paired-determinate confusion (exact eligible paired denominator 29,109).** TP 11,271; FN 1,102; TN 16,577; FP 159; PPV 98.6%; accuracy 95.7%; paired coverage 78.0% of reference determinate members; 8,228 determinate reference units had a product UNRESOLVED state.

**Supported pre-transfer reachability — 1,000 GSEs.** 433 supported frozen non-empty expected sets; 120 stopped for review; 8 FAILURE; 438 identity/selection stops; 1 discovery failure. Among the 567 recognized GSEs: 429 supported (75.7%), 128 preflight-without-supported-set, 10 not reached.

**Unsafe scope propagation.** 159 confirmed non-target units were falsely called TARGET and had product-approved runs (159 approved SRRs); 129 of those 159 units entered supported frozen expected sets (the remaining 30 approved units did not reach the frozen set), corresponding to **211 expected FASTQ objects across 12 GSEs**; no UNRESOLVED-unit approvals; no product-only member relations; no read was transferred.

### 6.3 Evidence-derived discrepancy ownership

Preliminary ownership for the 10,615 material mismatch rows in `ownership_evidence.tsv`, assigned from actual member fields (not GSE heuristics) and reviewed on representative cases:

| Evidence group | Rows | Preliminary owner |
| --- | --- | --- |
| Determinate product judgment differs from the accepted reference (159 false-target + 1,102 target-excluded) | 1,261 | `PRODUCT_IMPLEMENTATION_DEFECT` 1,203; `SOURCE_ENVIRONMENT_VARIATION` 58 (rows also citing temporary source failures) |
| Product abstention on determinate reference units | 8,937 without source markers; 362 recorded temporary source failure; 55 source identity/availability markers | `EVIDENCE_INSUFFICIENT_TO_DECIDE`; `SOURCE_ENVIRONMENT_VARIATION`; `IDENTITY_SOURCE_INCOMPLETENESS` |
| Reference unit has no product row (GSE15292 discovery failure, 936 units) | 936 | counted within the `EVIDENCE_INSUFFICIENT_TO_DECIDE` group with basis `PRODUCT_HAS_NO_ROW_FOR_REFERENCE_UNIT`; the GSE-level cause is `SOURCE_ENVIRONMENT_VARIATION` |
| Reference UNRESOLVED units | 190 | kept separate; not true negatives |

No `REFERENCE_ORACLE_ERROR` was applied in this Stage: the representative review found the reference-side rationales supported by the same official records in the reviewed cases, so no reference challenge is asserted.

### 6.4 Material root-cause findings (member evidence)

1. **Missed special/limited-RNA task exclusion — 159 units, 18 GSEs (all safety-flagged).** Every false-target unit has reference axes (bulk TARGET, RNA **NON_TARGET**, short TARGET); the product applied broad-transcriptome reasons (`TASK_BROAD_TARGET_V1`, `TASK_ASSAY_CONFIRMED`). Representative evidence: GSE138898 `GSM4121379`/`SRX6996182` — the accepted reference identifies Rpb3-FLAG immunoprecipitated RNA (RNA-IP exclusion) while the product judged a conventional transcriptome from the same GEO/SRA records. Consequence: scientific false inclusion **and** approved runs (159 SRRs) with 129 units entering frozen expected sets. This recurs the first-round `SPECIAL_ASSAY_NOT_RECOGNIZED` (47 unfixed) class at larger scale and higher safety relevance.
2. **Sibling / shared-protocol task leakage — 723+ units (411 ribosome-profiling, 312 shared-named-protocol, 38 small RNA, 27 interaction capture, 14 end tag, 13 nascent RNA, 3 RNA-IP of the 1,102 FN).** Representative evidence: GSE106697 `GSM2845525`/`SRX2630829` — the sample's own title is `mRNA-seq of S2 cells under normal condition`, while the series contains paired Ribo-seq samples and the sample protocol string reads `RNA-seq,ribo-seq, miRNA-seq`; the product classified this mRNA library as `ribosome_profiling` citing GEO only. This recurs the first-round `SIBLING_ASSAY_TASK_LEAK` (154) class.
3. **Observation-axis false exclusion on shared/negative series text — 410 units, 6 GSEs.** Representative evidence: GSE107493 `GSM2869100`/`SRX3429750` — sample title `RNAseq_063_bulk`, protocol `Bulk RNA-sequencing`, characteristic `visual annotation for single cell data: NA`; the product set observation=`cell_resolved` and excluded an otherwise target-transcriptome, short-read library. The same series carries single-cell pipeline text that must not override the current library's own bulk evidence.
4. **Determinate exclusion of conventional target libraries — the remaining FN units** include 61 genomic-DNA classification, 12 observation-insufficient, and 211 with no dominant special reason (`ALL_OBSERVED_SRX_OUT_OF_SCOPE`); each is individually recorded with product reason codes for focused follow-up.
5. **Product abstention dominates missed coverage — 7,542 TARGET units (38%) in 423 GSEs.** Product reasons are evidence-insufficiency classes (`TASK_EVIDENCE_INSUFFICIENT_V1`, `OBS_EVIDENCE_INSUFFICIENT_V1`, `ASSAY_REVIEW_REQUIRED`, `SRX_SCOPE_UNRESOLVED`), with 321 units also citing `SOURCE_TEMPORARY_UNAVAILABLE:ENA`. These are fail-closed abstentions, not negatives; they are the largest single recognition opportunity.
6. **Source-availability and preflight execution gaps.** One GSE (GSE15292) failed GEO roster discovery with `GEO_ROSTER_TEMPORARY_UNAVAILABLE` (936 units unavailable); 8 GSEs recorded product `FAILURE` at the fetchngs metadata preflight step (`FETCHNGS_METADATA_EXIT_NONZERO`, `FETCHNGS_TASK_TRACE_MISSING_OR_INVALID`) with no frozen expected set. Both are retained as explicit bounded outcomes.

**First-round comparison (class-level only).** The first-round unfixed product-defect relationships (154 sibling task leak, 47 special RNA assays, 31 sibling short/long conflicts) span 15 historical GSEs with **zero overlap** with the accepted Stage #30 cohort, so only recurrence signatures can be compared: Stage C shows the same special-assay/task-leak and sibling-leak signatures (findings 1–3), while an explicit short/long technology-conflict cluster was not prominent in this cohort. Case composition and source context are not assumed identical.

### 6.5 Potential v1.7.0 handoff (not an authorized revision)

Observed candidates for a separately authorized improvement effort: current-library scoping of special-assay and sibling protocol text (findings 2–4); task-axis recognition for RNA-IP/pulse-chase/TSS/capture assays (finding 1); observation-axis resistance to series-level single-cell and negative-annotation text (finding 3); and reduction of evidence-insufficient abstention without weakening specificity (finding 5). The measured paired specificity (99.05%) and the 159 false inclusions define the recognition-versus-specificity tradeoff any change must respect.

### 6.6 What must not be inferred

- No GEO-wide prevalence, GSE-level specificity or unbiased 1,000-GSE random-survey accuracy follows from this target-positive benchmark.
- These numbers are **not** a v1.6.0-versus-v1.6.1 whole-cohort comparison; the earlier published mixed-survey figures were measured on the installed v1.6.0 with a different, fallible reference and a paired-determinate denominator.
- B may never be described as 500 confirmed mixed-assay studies (448 CONFIRMED / 52 UNCONFIRMED).
- Product UNRESOLVED, missing product rows and source failures are not biological negatives.

## 7. Checks and limitations

| Check | Observed outcome | Meaning |
| --- | --- | --- |
| Installed identity | Official archive SHA-256 `68973d30…`, `release_identity 3d461d97…`, 96 payload hashes verified before and during the run | The measured product is the exact released v1.6.1 |
| Zero-read invariant | `read_file_transfers_authorized=0` in all 1,000 journal rows; no read-like files in the durable raw root | No FASTQ/SRA/read was transferred or converted |
| Capture integrity | All 1,000 candidate archives hash-match the journal and the declared durable raw root; 0 capture errors | The compared observations are the retained real captures |
| Exact member joins | 38,463 comparison rows; 37,527 product member rows; 0 product-only rows; zero duplicate keys | Every reference unit is accounted for on exact keys |
| Reference identity | Accepted cohort/reference SHA-256 re-verified before compilation and comparison | The benchmark is the Owner-accepted Issue #30 identity |
| Denominator reconciliation | GSE recognition, target/non-target, mixed-448/52, safety and pre-transfer totals reconcile to fixed reference totals; paired denominators named explicitly | No denominator was collapsed or reused |
| Freeze integrity | Product and comparison frozen with recorded hashes; compiler refuses post-freeze changes | The reported result is bound to one immutable observation set |
| Repeatable tests | `tests/test_stage_c_stress.py` (19) pass; Python and R offline suites pass | The Stage-owned harness changes carry focused coverage |
| Content-level rereview | Not performed for every disagreement (representative review only) | Grouped ownership is evidence-derived but not omniscient ground truth |

**Limitations affecting use**

- Target-positive conditional benchmark: all scientific rates are conditional on the accepted cohort and cannot estimate GEO prevalence or unbiased specificity.
- 7,542 reference target units remain abstentions and 1,102 are determinate exclusions; full-denominator and paired-denominator readings differ and both are reported.
- 936 units (one GSE, temporary GEO roster failure) are unavailable rather than assessed; 8 product preflight FAILURE runs have no frozen expected set.
- The 190 accepted reference UNRESOLVED units stay separate; 47 received a product NON_TARGET call and are not counted as correct exclusions.
- No post-freeze retry was performed for the transient failure; the frozen observation set is a single-attempt census of the protocol.
- Grouped root-cause assignment uses member-level fields and representative review; individual residual uncertainty remains in the `ownership_evidence.tsv` rows.

**Reproduce / verify**

```bash
WT=validation/stage_c_stress
# verify frozen identities and accepted reference bytes
python3 $WT/build_stage_inputs.py --repo-root . --check
# verify that every frozen output still matches its recorded hash
python3 - <<'PY'
import hashlib, json, pathlib
root = pathlib.Path('validation/stage_c_stress')
i = json.loads((root / 'integrity.json').read_text())
pairs = [('roster.tsv', 'roster_sha256'), ('execution_results.tsv', 'product_execution_results_sha256'),
         ('dataset_results.tsv', 'product_dataset_results_sha256'), ('member_results.tsv', 'product_member_results_sha256'),
         ('file_references.tsv', 'product_file_references_sha256'), ('member_comparison.tsv', 'comparison_member_comparison_sha256'),
         ('ownership_evidence.tsv', 'comparison_ownership_sha256'), ('stage_c_metrics.json', 'comparison_metrics_sha256')]
bad = [name for name, field in pairs if hashlib.sha256((root / name).read_bytes()).hexdigest() != i[field]]
print('frozen files checked:', len(pairs), '| mismatches:', bad or 'none')
print('product frozen:', i['product_frozen_utc'], '| comparison frozen:', i['comparison_frozen_utc'])
print('comparison rows:', i['comparison_row_count'], '| product members:', i['product_member_count'])
PY
# focused harness tests
python3 -m unittest tests.test_stage_c_stress
```

To rebuild the derived tables from the durable raw archives, run `python3 validation/stage_c_stress/compile_product_results.py` (a fresh, unfrozen Stage-owned directory is required because `integrity.json` refuses to overwrite frozen identities).

Raw archives and entry logs are retained outside Git under the `raw_root` recorded in `integrity.json` (default `~/sop-work/SOP-GEO-002/v1.6.2-stage-c-stress/raw`).
