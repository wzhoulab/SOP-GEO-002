# Stage #30 — AI case-by-case reference and replenished target-positive 1,000-GSE cohort (repaired revision)

**State: PROPOSED — pending explicit Owner scientific acceptance in [Issue #30](https://github.com/wzhoulab/SOP-GEO-002/issues/30).** Current Formal remains **v1.6.1** (tag `5034c368bb4957985bf5916e94ad0b3eadc75c7b`), unchanged. Nothing in this package is a release, a Stage C authorization, or an accepted product result.

Branch: `work/v1.6.2-ai-reference-cohort-stage-b`, based on the accepted Stage A commit `c378bde599c0ecdd441f83ff8aa2c6c38b62bbe0`. The accepted Stage A roster (`0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`) and the rejected Issue #29 candidates (`82d06410…`, `5f9628ce…`) are untouched.

**Returned candidate (preserved, unaccepted):** commit `51e184923ed3705e9b6ab669807c9a6f3b55d338`; `cohort/new_cohort.tsv` `aee6ba63…`, `reference/gse_reference.tsv` `87617fad…`, `reference/units_cohort.tsv.gz` `68975d31…`. Identity and defects are recorded in `review/returned_candidate_51e1849.json`; its bytes remain in git history.

## 1. Owner-return fixes in this revision

1. **Whole-cohort independence (blocking defect).** GSE84458 (A supplement) shared all 15 GSM/SRX with GSE84460 (B retained) and was its directly recorded SubSeries. The cohort builder was repaired: complete current membership from all `### GSM` member headers (including GSM-only members), one global shared-GSM check across both strata, bidirectional direct SuperSeries/SubSeries checks, retained-original precedence. GSE84460 stays; GSE84458 is `REJECTED:SHARED_GSM`; **GSE241015** is admitted at its frozen-order position (independent review: TARGET, 12 target / 0 unresolved units). Final whole-cohort check: **38,447 member GSMs (1,911 GSM-only), 0 shared-GSM pairs, 0 direct-family pairs**.
2. **Missing supplement source hashes.** All 84 supplement rows previously had an empty `geo_source_sha256` in `new_cohort.tsv`. The builder now populates it from the authoritative dossier/source index and fails closed on any invalid hash; a focused check verifies all 1,000 rows and equality with `reference/gse_reference.tsv`.
3. **SRA instrument mapping.** `build_dossiers.py` now maps `PLATFORM/<type>/INSTRUMENT_MODEL` to `X:<SRX>.INSTRUMENT`. Verified end-to-end against retained raw XML (the GSE84460 example: `SRX1951437` → `NextSeq 500` inside its own experiment block) and with a 25/25 seeded raw-XML comparison; no sibling propagation.
4. **Dossier evidence risk review.** 4,365 flagged units in 94 GSEs (decisions citing truncated method text; UNRESOLVED units with truncated fields; technology-axis UNRESOLVED; instrument conflicts) were re-adjudicated by independent verifiers from full-text dossiers. Four accepted corrections and five reviewed-but-not-adopted differences are detailed in `review/risk_audit/risk_audit_report.md`.
5. **B-stratum denominators.** B remains the GEO selection stratum (500). The independently confirmed mixed-assay denominator and its member-level decomposition are now explicit in `reference/b_stratum_denominators.json` (see §5).

## 2. Judgments that changed (and why)

| GSE | Units | Change | Basis |
|---|---:|---|---|
| GSE166327 (A) | 6 | `axis_rna` UNRESOLVED → TARGET | Full construction text: samples 11–16 used NEBNext rRNA Depletion + NEB Next Ultra RNA Library Prep (was truncated) |
| GSE57700 (B) | 11 | `axis_rna` UNRESOLVED → TARGET | Full extract tail: "…mRNA with a poly (A) tail was purified and subjected to sequencing library construction" |
| GSE131809 (B) | 8 | `axis_rna` UNRESOLVED → TARGET → **GSE retained in B** | Full extract: the `*-RNA` members state NEBNext Poly(A) mRNA magnetic isolation |
| GSE335778 (B) | 8 | axes corrected (bulk → NON_TARGET, rna → UNRESOLVED); state unchanged | Single-nucleus partitioning belongs to the bulk axis; the snRNA method is not stated |
| GSE84458 (A) | 15 | `SUPPLEMENT_ADMITTED` → `REJECTED:SHARED_GSM` | Shared all 15 GSM/SRX with retained GSE84460 + direct SubSeries link |
| GSE241015 (A) | 12 | `QUALIFIED_NOT_NEEDED` → `SUPPLEMENT_ADMITTED` | Next eligible A candidate in frozen order; independent review TARGET |
| GSE151758 (B) | — | `SUPPLEMENT_ADMITTED` → `QUALIFIED_NOT_NEEDED` | B quota closed at 34 after GSE131809 retention |

All other member/GSE judgments (the 916-retained-core results, the diagnostic pool, the rejected/qualified supplement ledger) are unchanged; the full before/after trail is in `review/risk_audit/risk_audit_report.md`, `audit_correction_02.json`, `audit_correction_03.json` and the review batch files.

## 3. Headline results (repaired)

### Original 1,000 (all re-reviewed; unchanged review protocol)

| Stratum | TARGET | NON_TARGET | UNRESOLVED | Retained in stratum |
|---|---:|---:|---:|---:|
| A | 451 | 30 | 19 | 451 |
| B | **466** | 15 | **19** | 466 |
| Total | **917** | 45 | 38 | 917 |

Removed: **83** studies in the separate diagnostic pool (never counted as positives, never re-labelled).

### Supplements (frozen order)

| Stratum | Reviewed | Admitted | Rejected | Qualified, quota already filled |
|---|---:|---:|---:|---:|
| A | 87 | **49** | 24 | 14 |
| B | 48 | **34** | 8 | 6 |

### Final cohort

- `cohort/new_cohort.tsv` SHA-256 **`8b7b61d0ca1976e8a8f5bb7763cb5838dedd62bda5ffecfd82cf53dedb6fee4b`** — 1,000 unique GSE, **A 500 = 451 retained + 49 supplements**, **B 500 = 466 retained + 34 supplements**; deterministic rebuild byte-identical; every row carries a valid non-empty `geo_source_sha256`.
- `reference/gse_reference.tsv` SHA-256 **`c11d06264d416d596df0e1e81b44873c82d48788c2f2ee04e39ce5fb3b6978d1`** — all 1,000 GSE TARGET with member evidence and anchors.
- `reference/units_cohort.tsv.gz` SHA-256 **`a6d6a4d79eb1ffcadbfe152a2200ec236f9923eefe2509135e11048da5102667`** — 38,463 cohort units: **19,927 TARGET / 18,346 NON_TARGET / 190 UNRESOLVED** sibling units (sibling uncertainty retained and separately counted).
- `cohort/replacement_ledger.tsv` (83 replacements), `cohort/diagnostic_pool.tsv` (83 removed originals), `cohort/supplement_screening_ledger.tsv` (135 reviewed candidates), `reference/units_diagnostic_pool.tsv.gz` (3,375 units), `reference/manifest.sha256`.

## 4. Whole-cohort independence and source limits

- Complete current GEO membership for all 1,000 selected GSEs: **38,447 GSMs** including **1,911 GSM-only members**; **0 confirmed shared-GSM pairs** across A/B and within strata; **0 directly documented bidirectional SuperSeries/SubSeries pairs** (`review/independence_final.json`, `shared_gsm_pairs.tsv`, `direct_family_pairs.tsv`).
- Membership is taken from the official GEO current rosters (member blocks), only from exact qualified relation lines; no BioProject/BioSample/title/filename inference was used.
- Historical limits preserved: exact old-cohort GSM membership remains unavailable for **GSE301966** (source 404) and **GSE328870** (no GSM entities), so exhaustive old/new independence is not claimed; the accepted Stage A exclusion rules are otherwise carried forward.
- Not-public/absent archive records remain evidence gaps, never negatives (e.g. all 133 SRX of GSE140841; 55 of GSE242239; 49 of GSE175569).

## 5. B-stratum scientific denominators (do not conflate)

From `reference/b_stratum_denominators.json`:

- **B GEO selection stratum: 500 GSE** (A 500 / B 500 remains the design).
- **Independently confirmed mixed-assay denominator: 448** (`mixed_branch_state=CONFIRMED`).
- **Mixed UNCONFIRMED: 52** — retained in B under the original Issue #30 retention rule; they must never be described as "500 reference-confirmed mixed-assay GSEs".
- Member-level mixed/other-assay specificity must use the **evidenced non-target sibling units** (B-stratum member units: 27,397 = 9,095 TARGET / 18,112 NON_TARGET / 190 UNRESOLVED), not the full B stratum by assumption.

## 6. Verification performed

- Automated aggregation of all 55 original batches and the supplement batches: **0 issues** (schema, full unit coverage, anchor resolvability, axis/state algebra, projections).
- `verify_deliverable.py`: **16/16 checks pass** (1,000 unique A500/B500; valid hashes = indexes; targets; unit counts = decisions; ledgers; manifest; independence).
- Deterministic rebuild of `new_cohort.tsv` from frozen inputs: **byte-identical**.
- Risk-audit verification: 10 independent blind verifier runs (4,365 units), instrument binding 25/25 raw-XML matches, before/after records for every adopted change.
- Independent re-review of the replacement candidate GSE241015 (TARGET 12/0/0).

## 7. Reproduce / verify

```bash
WT=validation/stage30_ai_reference
WSL=/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference

# reaggregate and validate the original review (0 issues expected)
python3 $WT/scripts/aggregate_reviews.py --decisions-glob "$WSL/review/batches/*.units.tsv" --label original

# rebuild the cohort deterministically
python3 $WT/scripts/build_new_cohort.py --original-cohort <v1.6.1>/validation/stage_a_cohort/candidate_cohort.tsv \
  --original-decisions "$WSL/review/batches/*.gse.tsv" --original-index "$WSL/dossiers/original/dossier_index.tsv" \
  --supplement-decisions "$WSL/review/supp_batches/A,$WSL/review/supp_batches/B" \
  --supplement-index <A_index>,<B_index> \
  --supplement-orders $WT/cohort/supplement_order_A.tsv,$WT/cohort/supplement_order_B.tsv \
  --out /tmp/rebuild_check && cmp $WT/cohort/new_cohort.tsv /tmp/rebuild_check/new_cohort.tsv

# independence + deliverable checks
python3 $WT/scripts/verify_cohort_independence.py --cohort $WT/cohort/new_cohort.tsv \
  --index <original>,<A>,<B> --out /tmp/independence.json
python3 $WT/scripts/verify_deliverable.py --root $WT --wsl "$WSL" --index <original>,<A>,<B> \
  --independence-json /tmp/independence.json --decisions-units $WT/review/units_original.tsv.gz
```

## 8. What Stage C may inherit (after separate authorization and acceptance)

- The exact repaired cohort identity above and its 1,000 GSE-level TARGET states.
- Member-scoped reference evidence: per-unit three-axis decisions with anchors, sibling states (including 190 UNRESOLVED and all NON_TARGET siblings), mixed-branch states, and the correction trail.
- Explicit denominators: A/B selection strata, 448 confirmed mixed-assay GSEs, evidenced non-target sibling units, diagnostic pool (83 removed originals) as a separate abstention/boundary dataset.
- The independence verification (zero shared GSM/direct family pairs) and the historical-limitation notes.

Not inherited / not authorized: installed-product pressure test, pre-transfer, FASTQ retrieval, merge, release, Formal change.

## 9. Owner acceptance boundary

Owner reviews **(a)** the exact repaired roster with its provenance/selection-bias statement and **(b)** the independently source-supported AI reference. Hash/row integrity alone is not scientific acceptance. No Stage C, merge, release, or FASTQ action is authorized by this Stage.
