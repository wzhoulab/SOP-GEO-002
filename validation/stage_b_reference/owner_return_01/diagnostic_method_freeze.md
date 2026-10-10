# Issue #29 owner-return diagnostic sample method

**State:** frozen before selection output generation and before review of the selected current GEO/SRA/ENA case records.  
**Frozen:** 2026-10-10T02:04:04Z.  
**Issue boundary:** Issue #29 Owner return comment `6087017179`; correct the original accepted 1,000-GSE cohort first. This diagnostic is for the returned reference only. It does not recruit a supplemental cohort or start Stage C.  
**Candidate baseline:** commit `2bb261a73d5fa93afab85790f08a38db1966c631`; Reference SHA-256 `82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158`. This is a rejected diagnostic baseline, not accepted truth.  
**Population:** Stage A accepted `validation/stage_a_cohort/candidate_cohort.tsv`, 1,000 identities, unchanged; SHA-256 `0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`.

## Source-exposure record

During parser-schema inspection before this method was written, the first three JSONL records of the saved GEO field index were displayed. They were three Series fields from `GSE196052`, `snapshot_id=STAGE_A_20261009`; their text was visible. This was an accidental pre-sample source exposure. It was not selected as a scientific case and no Stage B judgment was made from it. The sampling program adds `GSE196052` as a separately marked mandatory exposure case if it is in the frozen cohort. This makes the exposure visible and prevents silently treating that case as blind. No other source text from a selected case has been reviewed for this diagnostic.

The script reads the returned reference tables and scans only `field`, `entity_type`, `entity_accession`, `gse_accession`, `snapshot_id`, and whether `value` is non-empty from the parsed GEO index. It uses only the `STAGE_B_CURRENT` snapshot for field-presence indicators. It does not print, emit, pattern-match, or adjudicate source text. The selection frame records status/count/risk indicators for all 1,000 GSEs and each deterministic selection rank. Source review begins after the script and method are committed and after the generated sample frame is committed.

## Fixed sample design

The deterministic seed is `SOP-GEO-002-issue29-owner-return-diagnostic-v1`. For GSE `g` and category `c`, rank is `SHA256(seed + NUL + c + NUL + g)` in lowercase hexadecimal; ties sort by GSE accession. No row order, filename order, previous random audit selection, or source text changes the rank.

The complete sample frame includes every one of the 1,000 GSEs, its stratum and source-presence flags, whether it was selected, all categories for which it qualified, and its per-category rank. Categories are additive and selections are unioned:

1. **Core unresolved cells:** for every nonempty cell of `A/B × GSE state × unresolved GSM count bin (0, 1, 2–5, 6+) × unresolved-axis signature (O, R, T, and their observed combinations)`, select the first two GSEs by category hash. Axis signature is the union of `UNRESOLVED` axes over units in that GSE. This puts GSE state, unresolved member burden, and candidate root-cause axis into the main sample frame.
2. **Definitive controls:** select up to five GSEs in each `A/B × TARGET/NON_TARGET` cell. Also select up to eight per A/B among TARGET GSEs that have at least one UNRESOLVED GSM sibling.
3. **Predeclared cause proxies, unresolved GSEs only:** select up to eight per A/B for each observed category: (a) unresolved GSM-only memberships; (b) unresolved GSMs with multiple exact SRX links; (c) unresolved units whose exact NCBI accession-field query returned no match; (d) unresolved units with no exact ENA experiment run rows; (e) unresolved GSEs with at least one unresolved GSM and nonempty Series summary/overall-design field; and (f) unresolved GSEs with at least one unresolved GSM having a nonempty GSM description, molecule, extract, or library method field. The GEO text indicators record presence only; wording is not inspected at sample selection.
4. **Known exposure:** include `GSE196052` if present in the frozen cohort and mark `PRE_FREEZE_SCHEMA_PROBE_EXPOSED_CASE`.

The cause proxies are risk-stratum selectors, not claims that a source defect exists. Overlap is expected. A case is manually adjudicated against official source bytes only after the sampling method and sample membership are committed. Source-examination results do not expand this sample. Any later sample expansion requires a separately frozen, dated amendment before examining the added cases.

## Corrective questions and evidence boundary

For each selected case, independently inspect current GEO Family SOFT roster, exact GSM fields and their Series context, the exact GEO GSM-to-SRX relation rows, exact accession-level SRA experiment package facts, and exact ENA experiment-to-run records. Specifically test whether the old `attributed_series_records` rule's demand for the literal GSM accession missed an otherwise clear, member-scoped statement; assess ordinary bulk preparation and broad RNA transcriptome evidence; and determine whether current GEO text and exact SRX-level library facts can resolve axes without propagating across siblings. Record each observation, its exact field/record/line and source hash, the applicable v1.6.1 contract rule, whether it changes a label, and any remaining scope ambiguity.

SRA XML facts may supplement only an exact SRX already connected to the GSM by an admissible current GEO Sample relation. ENA facts must retain the exact `experiment_accession` and exact child `run_accession`. BioSample/BioProject co-membership, series-level archive relations, titles, or other shared identifiers cannot create or repair a member/library edge. Missing source evidence leaves the member in the denominator and may remain UNRESOLVED. No result from the product eligibility engine, product stress test, pre-transfer route, or read/FASTQ acquisition is admissible.

## Frozen source identities and outputs

The script is `validation/stage_b_reference/owner_return_01/diagnostic_sample.py`. It requires the returned candidate's `reference/manifest.sha256` identity to match the reference SHA above and requires exactly 1,000 distinct GSE rows. Its generated `diagnostic_sample_identity.json` binds the ranks and outputs to hashes of `gse_reference.tsv`, `gsm_reference.tsv`, `unit_reference.tsv`, and the saved `geo_fields.jsonl.gz`. Outputs are:

- `diagnostic_sample_frame.tsv`: every cohort GSE and every sampling stratum/rank.
- `selected_cases.tsv`: the union of selected cases.
- `diagnostic_sample_identity.json`: input, selection, and output identities.

The sample script and this frozen method must be committed before generating or examining the selected-case output. The generated frame and selected-case list must be committed before source review.
