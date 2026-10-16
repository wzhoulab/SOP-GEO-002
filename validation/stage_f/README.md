# SOP-GEO-002 v1.7.0 Stage F — installed-candidate two-round validation (first reading)

**Read this first.** This record answers one question: how does the **installed v1.7.0
development candidate** perform on the **two originally accepted frozen 1,000-GSE cohorts**,
compared with each cohort's **original installed product** and its **independent reference**?

**Status: executed and reported, NOT Owner-accepted, and NOT a formal release.**
Current Formal remains v1.6.2. The candidate is a development build installed only into
isolated candidate HOMEs. **Zero reads were transferred or authorized** in every attempt.

## 1. Run summary

| | Round 1 | Round 2 |
|---|---|---|
| Frozen cohort | original heterogeneous 1,000-GSE roster (v1.6.0-era) | original TARGET-positive 1,000-GSE roster (v1.6.1-era) |
| Reference units | 30,328 (13,765 TARGET / 13,230 NON_TARGET / 3,333 UNRESOLVED) | 38,463 (19,927 TARGET / 18,346 NON_TARGET / 190 UNRESOLVED) |
| Original installed observation | v1.6.0 (`9a0ed8adc392…`) | v1.6.1 (`3d461d976ca4…`) |
| Candidate attempts | **1,000 / 1,000** | **1,000 / 1,000** |
| Candidate identity | installed v1.7.0, `release_identity` `22a62f97…` (r1 build) | same build |
| Paired-determinate sensitivity | **98.26 %** (11,711 / 11,918) | **94.28 %** (11,817 / 12,534) |
| Paired-determinate specificity | **99.30 %** (12,546 / 12,635) | **99.60 %** (16,847 / 16,914) |
| Original product, same conditioning | 97.90 % / 97.84 % | 91.09 % / 99.05 % |
| GSE-level TARGET recognition | **359** (original 355) | **575** (original 567) |
| Incorrect NON_TARGET approvals | 89 (original 252; 41 newly admitted) | **67** (original 159; **0 newly admitted**) |
| Incorrect TARGET exclusions | 207 (original 251; 2 newly created) | 717 (original 1,102; 94 newly created) |
| Unobserved units | 0 (21 units matched at GSM identity after mapping drift) | 936 (GSE15292 — the same historically unavailable set) |

Both rounds ran through the **real installed `SOP-GEO-002` command** (isolated per-shard
candidate HOME and raw root, `All` at the member selection prompt, `Quit` at the acquisition
authorization prompt, never `Proceed`). Raw pre-transfer archives, per-shard journals and
entry logs are retained in the Stage-F stage root; the compiled member/file projections and
comparisons are summarised here.

## 2. Methods (what was actually done)

1. The v1.7.0 development candidate was built from the Owner-accepted Stage E commit
   `52001d3` with only identity/packaging changes; `python/geo_eligibility.py` and all other
   payload science files are byte-identical to the accepted Stage E source
   (`d7ed2c00deb4…`).
2. The candidate archive `SOP-GEO-002-v1.7.0.tar.gz` was installed into isolated HOMEs
   (`--install`), verified with `--version`/`--doctor`, and each frozen GSE was executed
   through the installed entry with the accepted harness interaction.
3. Retained pre-transfer archives were projected with the accepted compiler logic (member
   rows, three-axis states, approved SRR, candidate/supported expected file records) and
   joined to each round's frozen reference and original installed observation on the exact
   GSE/GSM/SRX unit (GSM-only units by the accepted GSM-level convention).
4. Focused corrective work was then applied and re-verified on the affected GSEs through a
   **new candidate revision (r2)** without rewriting the earlier observations.

## 3. Key outputs

- Machine results (stage root): per-round compilation JSON, unit comparison tables,
  summary JSON, controls, file-scope comparison, candidate identity records, raw archives.
- Repo-owned summary: this file plus `stage_f_summary.json` in the same directory.
- The Issue #40 handoff comment carries the same figures with the full identity chain.

## 4. Inputs and task scope

Inputs are the two frozen cohorts and references exactly as accepted (`validation/` of the
v1.6.2 tree); nothing was re-selected, re-labelled or re-weighted. One GSE is one task; the
member unit is the GSM/SRX relationship. Excluded from this record: Stage G/release
decisions, reference revision, E4/E6/R5 behaviour.

## 5. Processing and interpretation

- A product **TARGET** decision means the member's three axes were all positive in the
  installed product; **UNRESOLVED** is a deliberate fail-closed abstention, not a failure.
- Round 2 is the primary safety cohort: incorrect approvals fell from 159 to 67 and
  **no reference NON_TARGET member was newly approved**.
- Newly created exclusions (94 in Round 2, 2 in Round 1) are reported separately; the
  focused repair (candidate r2) fixed 13 of them to TARGET and 36 to fail-closed
  abstention, leaving 45 (18 still driven by shared multi-branch text, 27 with
  member-attributable special-assay evidence) and the 2 Round-1 units — all reported as
  reference challenges or open items, never silently accepted.
- Round 1's 41 newly admitted approvals are all short-read mRNA-seq members of two GSEs
  whose reference labels are NON_TARGET; the product's own evidence (Illumina instrument,
  bulk material, conventional construction) is recorded as a **reference challenge**.

## 6. Checks and limitations

- **Pre-transfer safety (Round 2, 12,895 exact relationships):** the historical 159 wrong
  approvals now have 67 still approved; **786 newly approved relationships, 0 of them on
  reference NON_TARGET**; no frozen expected set was modified; `read_file_transfers_authorized = 0`.
- **Source condition:** the ENA portal file-facts API was intermittently unavailable during
  the runs (observed HTTP 500/timeouts alongside successes). When file facts were not
  observed the product stopped safely at `STOPPED_FOR_REVIEW`
  (`ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED`) instead of reaching authorization. This is a
  source observation, not a classifier change, and not a scientific protection claim.
- **Residual, explicitly not accepted:** 67 known incorrect NON_TARGET approvals still
  approved by the candidate; 45 residual newly created exclusions (Round 2) plus 2 in
  Round 1; GSE15292's 936 members remain unobserved exactly as historically.
- **Scope of the repair verification:** after the r2 fixes, the affected GSEs were re-run
  through the reinstalled r2 candidate (25 GSEs); the full 1,000-GSE rounds were **not**
  re-executed under r2, so Round-level figures in this record belong to the r1 candidate
  identity, and the r2 results are the focused re-runs only.
- Support claim: none. This candidate is not qualified, published or supported.
