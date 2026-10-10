# Stage #30 — AI case-by-case reference and replenished target-positive 1,000-GSE cohort

**State: PROPOSED — pending explicit Owner scientific acceptance in [Issue #30](https://github.com/wzhoulab/SOP-GEO-002/issues/30).** Current Formal remains **v1.6.1** (tag `5034c368bb4957985bf5916e94ad0b3eadc75c7b`), unchanged. Nothing in this package is an accepted product result, a release, or a Stage C authorization.

Branch: `work/v1.6.2-ai-reference-cohort-stage-b`, based exactly on the accepted Stage A commit `c378bde599c0ecdd441f83ff8aa2c6c38b62bbe0`. The accepted Stage A roster (`validation/stage_a_cohort/candidate_cohort.tsv`, SHA-256 `0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`) and the rejected Issue #29 candidate references (`82d06410…`, `5f9628ce…`) are untouched historical objects.

## 1. What this package is

1. **New proposed cohort** (`cohort/new_cohort.tsv`, 1,000 unique GSE): 500 GEO-stratum A + 500 GEO-stratum B, where **every member has at least one exact current GSM/SRX library independently confirmed by AI case review as conventional bulk/population + broad RNA transcriptome + short-read** under the unchanged v1.6.1 science contract. A/B remain the original GEO **selection/difficulty strata**, not eligibility categories.
2. **Independent AI reference** (`reference/`): the member-scoped decision trail — every reviewed GSM/SRX unit with its three-axis findings, unit state, evidence anchors and rationale, plus per-GSE projections; supplements and rejected candidates retained.
3. **Lineage and attrition** (`cohort/`): replacement ledger, full supplement screening ledger, diagnostic pool of removed originals, and the frozen precommitted recruitment order.

## 2. How it was produced (frozen before outcomes)

- **Protocol** (`method_freeze.md`, SHA-256 in `method_freeze.json`; `reviewer_brief.md`): unit = one (GSE, GSM, SRX) relation, or a GSM-only unit; three unchanged axes (`bulk`, `broad RNA`, `short-read`); per-unit TARGET / NON_TARGET / UNRESOLVED with source anchors; no scripted classifier, no GEO-002 product outputs, no Issue #29 labels; B stratum additionally requires an actually different current assay branch coexisting with the target member (supplement admission: `mixed_branch_state=CONFIRMED`).
- **Sources**: current GEO Family SOFT (original cohort: 2026-10-09 13:52–14:00 UTC snapshot; supplements: the retained 2026-10-09 02:52–02:53 UTC candidate sources), exact-qualified SRA experiment XML, ENA read_run metadata. Raw bytes and hashes retained under the stable WSL root `/home/yangeforever/sop-work/SOP-GEO-002/`.
- **Calibration**: predeclared 10-GSE pilot (1,271 units; 43/43 unit agreement with the orchestrator's independent manual read) plus amendment 01 (custom/unpublished construction statements stay UNRESOLVED; enum-vs-statement conflicts recorded, ordinary chemistry statements may carry the RNA call).
- **Review**: 55 deterministic batches for the original 1,000; supplement batches in precommitted pool order. Every batch passed automated schema/coverage/anchor/projection validation (final original aggregation: 0 issues; supplements: 0 issues).
- **Normalization**: 2,639 evidence citations were translated from dossier-file line numbers to canonical anchor line numbers (report recorded); zero citations remained unresolvable.

## 3. Headline results

### Original 1,000 (all re-reviewed)

| Stratum | TARGET | NON_TARGET | UNRESOLVED | Retained in stratum |
|---|---:|---:|---:|---:|
| A | 451 | 30 | 19 | 451 |
| B | 465 | 15 | 20 | 465 |
| Total | 916 | 45 | 39 | 916 |

Removed: **84** studies → separate diagnostic pool with full member evidence (never counted as positives, never re-labelled).

### Supplements (frozen order, reviewed only as needed)

| Stratum | Reviewed | Admitted | Rejected | Qualified, quota already filled |
|---|---:|---:|---:|---:|
| A | 87 | **49** | 23 | 15 |
| B | 48 | **35** | 8 | 5 |

### Final cohort

- `cohort/new_cohort.tsv`: 1,000 unique GSE, **A 500 = 451 retained + 49 supplements**, **B 500 = 465 retained + 35 supplements**, stable positions, lineage and source hashes per row. SHA-256 `aee6ba6380372e8ccf6245868f0f9c68ffded229794e80f1888b0acc81fb3f1b` (independently rebuilt from frozen inputs — byte-identical).
- `reference/gse_reference.tsv`: all 1,000 GSE level TARGET by construction; B stratum mixed-branch state: 448 CONFIRMED, 52 UNCONFIRMED (originals retained under their original B selection label; not swapped across strata).
- `reference/units_cohort.tsv.gz`: 38,520 cohort review units — 19,944 TARGET / 18,369 NON_TARGET / 207 UNRESOLVED sibling units. Sibling uncertainty is retained and separately counted; it never contributes a positive.
- `cohort/replacement_ledger.tsv`: each of the 84 removed originals mapped to its admitted replacement in stratum order. `cohort/diagnostic_pool.tsv`: the 84 removed originals with states and member counts. `reference/units_diagnostic_pool.tsv.gz`: their 3,391 units.

## 4. Identity and integrity

- `reference/manifest.sha256` / `manifest.sha256.json`: hashes of the cohort, reference tables, supplementary ledgers, frozen protocol and order files.
- Deterministic rebuild: `scripts/build_new_cohort.py` reproduced `new_cohort.tsv` byte-identically from the frozen decisions, orders and indexes.
- Automated validation: `scripts/aggregate_reviews.py` (schema, full unit coverage, anchor resolvability, axis/state algebra, GSE projection) — 0 issues across the original 1,000 and the supplements.
- **Independent audit** (separate reviewer instances, blind to the earlier decisions; 53 GSE = 16 stratified random + 25 targeted + 12 boundary-targeted): GSE projections agreed **53/53**, unit states agreed **1,857/1,863 (99.68%)**. One material correction applied (GSE240863, 3 m6A RIP-input units → TARGET after raw-source review); six stricter readings (GSE166972 inputs) resolved in favour of the member-level evidence; remaining axis-only differences (single-cell RNA-axis convention, arrays) have no unit-state impact. Full record: `review/audit_report.md`, `review/audit_comparison.json`, `review/audit_correction_01.json`.

## 5. Selection bias and limits (read before using)

1. **Conditional, target-positive design.** Every GSE here is guaranteed ≥1 confirmed target library. This cohort measures recognition and pre-transfer reachability *conditional on* independently confirmed target-bearing studies; it **cannot** estimate target prevalence in GEO, GSE-level specificity, or unbiased random-survey accuracy.
2. **Recruitment is not a random draw of GEO.** Supplements come first from the Stage A screened backlog (category-A/B candidates) then unscreened A/B frames, in frozen hash order; acceptance/attrition is reported above. Outcome-conditioned selection is limited by the precommitted order and by reviewing candidates in order, but the enrichment itself is intentional.
3. **Historical independence is conditional.** The complete 1,000-accession v1.6.1 roster is excluded by accession, GSM overlap and documented direct family edges; exact old-GSM membership remains unavailable for `GSE301966` (source 404) and `GSE328870` (no GSM entities), so exhaustive old/new independence is not claimed.
4. **Source limits do not become negatives.** Exact experiments that are not public or absent (e.g. all 133 SRX of GSE140841, 55 of GSE242239, 49 of GSE175569) were adjudicated from GEO member declarations; a not-public record is absence of evidence. Some long deposited fields were truncated in the review dossiers for readability with the marker `[TRUNCATED …]` and the full bytes retained in the sources.
5. **UNRESOLVED sibling units remain.** 207 within the cohort, mostly RNA-axis method gaps; B-stratum mixed verification is UNCONFIRMED for 52 retained originals (recorded, not hidden).
6. **A/B are selection labels.** They are not truth, difficulty guarantees, or product-performance predictions.
7. Rejected supplement candidates and removed originals are preserved in the ledgers; no score, availability or product outcome influenced any decision.

## 6. Reproduce / verify

```bash
# re-aggregate the original review and validate (0 issues expected)
python3 scripts/aggregate_reviews.py --decisions-glob "$WSL/review/batches/*.units.tsv" --label original

# rebuild the cohort deterministically from frozen inputs
python3 scripts/build_new_cohort.py \
  --original-cohort <SOP-GEO-002-v1.6.1>/validation/stage_a_cohort/candidate_cohort.tsv \
  --original-decisions "$WSL/review/batches/*.gse.tsv" \
  --original-index "$WSL/dossiers/original/dossier_index.tsv" \
  --supplement-decisions "$WSL/review/supp_batches/A,$WSL/review/supp_batches/B" \
  --supplement-index <A_index>,<B_index> \
  --supplement-orders cohort/supplement_order_A.tsv,cohort/supplement_order_B.tsv \
  --out /tmp/rebuild_check
sha256sum cohort/new_cohort.tsv /tmp/rebuild_check/new_cohort.tsv   # must match

# re-package reference tables and manifests
python3 scripts/package_reference.py --wsl "$WSL"
```

`$WSL = /home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference` (stable evidence root; raw sources and per-batch decision files, plus fetch journals and source manifests, remain there).

## 7. Owner acceptance boundary

The Owner reviews **(a)** the exact 1,000-GSE A500/B500 roster with its selection bias/provenance and **(b)** the independently source-supported AI case-reviewed reference. Both must be explicitly accepted before any later Stage is separately authorized. Reporting `PASS` for hash/row integrity alone is not scientific acceptance.

Not authorized by this Stage (and not performed): installed-product 1,000-GSE pressure test, pre-transfer or FASTQ/read retrieval, v1.7.0 fixes, PR merge, tag/release/Formal change, Stage C of any kind.
