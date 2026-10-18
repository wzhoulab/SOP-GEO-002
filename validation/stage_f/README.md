# SOP-GEO-002 v1.7.0 Stage F — final r9 installed-candidate two-round validation

**Read this first.** This record answers one question: how does the **installed v1.7.0
development candidate r9** perform on the **two originally accepted frozen 1,000-GSE
cohorts**, compared with each cohort's **original installed product** and its
**independent reference**?

**Status: executed and reported, NOT Owner-accepted, and NOT a formal release.**
Current Formal remains v1.6.2. The candidate is a development build installed only into
isolated candidate HOMEs. **Zero reads were transferred or authorized** in every attempt.
The r9 full rounds are the qualification run under the Owner-approved validation-cost
amendment (Issue #40 §9); earlier candidate revisions are development history and are not
mixed into these denominators.

## 1. Run summary

| | Round 1 | Round 2 |
|---|---|---|
| Frozen cohort | original heterogeneous 1,000-GSE roster (v1.6.0-era) | original TARGET-positive 1,000-GSE roster (v1.6.1-era) |
| Reference units | 30,328 (13,765 TARGET / 13,230 NON_TARGET / 3,333 UNRESOLVED) | 38,463 (19,927 TARGET / 18,346 NON_TARGET / 190 UNRESOLVED) |
| Original installed observation | v1.6.0 (`9a0ed8adc392…`) | v1.6.1 (`3d461d976ca4…`) |
| Candidate attempts | **1,000 / 1,000** | **1,000 / 1,000** |
| Candidate identity | installed v1.7.0 r9, `release_identity` `14e7b93f…` | same build |
| Compilation | 30,321 member rows / 22,956 file rows, 0 integrity errors | 37,527 member rows / 20,442 file rows, 0 integrity errors |
| Paired-determinate sensitivity | **98.56 %** (11,692 / 11,863) | **95.31 %** (11,880 / 12,465) |
| Paired-determinate specificity | **99.50 %** (11,469 / 11,527) | **99.80 %** (16,855 / 16,888) |
| Original product, same reference-conditioned subset | 98.29 % / 97.81 % | 91.00 % / 99.01 % |
| Same-key historical/candidate both-determinate | 98.56 % / 99.50 % (25,632 keys) | 95.20 % / 99.79 % (28,030 keys) |
| GSE-level correct TARGET recognition | **359** (original 355) | **585** (accepted original 567) |
| Reference-NON_TARGET approvals | 99 | 33 |
| Reference-TARGET exclusions | 173 NON_TARGET + 1,874 UNRESOLVED | 585 NON_TARGET + 7,450 UNRESOLVED |
| Unobserved units | 0 | 936 (GSE15292 — the historical unavailable set) |

Both rounds ran through the **real installed `SOP-GEO-002` command** (isolated per-shard
candidate HOME and raw root, `All` at the member selection prompt, `Quit` at the acquisition
authorization prompt, never `Proceed`). Raw pre-transfer archives, per-shard journals and
entry logs are retained in the Stage-F stage root.

**GSE recognition definition.** A GSE is correctly recognized when at least one exact-key
member with reference TARGET is TARGET in the product. The accepted Round-2 historical
value is **567/1,000**; the compare-script value 561 is a matched-key/stage count, not the
accepted recognition metric. Round-2 candidate recognition is 585 (586 GSEs made any
TARGET call; 1 GSE made a TARGET call only on a reference-NON_TARGET member).

## 2. Methods (what was actually done)

1. The final candidate r9 (`26fd51ebab46988b747d649e1ed9048506599486`) was built from the
   Owner-accepted Stage E commit `52001d3` plus the Stage F repairs r2–r9; the only
   scientific module changed by Stage F is `python/geo_eligibility.py`.
2. The archive `SOP-GEO-002-v1.7.0.tar.gz` (`62254a9c…`) was installed into isolated
   HOMEs; `--version` and `--doctor` pass; the installed payload identity is
   `14e7b93f…`, installed `geo_eligibility.py` is `bef6eeb8…`.
3. Every frozen GSE was executed through the installed entry with the accepted harness
   interaction; both rounds completed 1,000/1,000 with the same candidate identity and
   `read_file_transfers_authorized=0`.
4. Pre-transfer archives were projected with the accepted Stage C compiler logic (member
   rows, three-axis states, approved SRR, candidate/supported expected file records) and
   joined to each round's frozen reference and original installed observation on the
   exact GSE/GSM/SRX unit (GSM-only units by the accepted GSM-level convention).
5. Repairs were validated proportionally: L1 paired unit tests (52/52), L2 real-entry
   focused replays of affected GSEs, L3 frozen-metadata exact-key differentials for broad
   rules, and L4 the two full installed rounds above. No full rerun was triggered by
   reporting or test-only changes.

## 3. Key outputs

- Machine results (stage root): per-round compilation JSON, unit comparison tables,
  summary JSON, paired analysis, controls, file-scope comparison, candidate identity
  records, raw archives.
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
- Stage F repairs were mechanism-scoped: shared multi-branch attribution (bracketed and
  construction headers, prefixed Ψ-RIP/CFIm25-RIP branches, parenthesised Quant-seq
  headers), unenriched Input handling, DNA rNMP/ribose-seq, RIP-IP identity, sibling
  protocol mentions, TCR/BCR stimulation language, polyribosome/TRAP and RNC-seq
  fractions, FLAG-tagged RBP RNA-IP, TCP-seq footprint siblings, input-arm RNA-seq,
  CHIRP identity, and polysome-fraction series attribution. Each repair has paired
  positive/negative regressions in `tests/test_stage_f_closure.py`.
- **GSE154570 (18 members).** The r9 exclusion is based on the series' polysome-profiling
  gradients: `library_strategy=OTHER`, sample-coded titles, and the member's own protocol
  carry the polysome-profiling library step. The measurement object is
  **polysome-associated/fractionated RNA, not ribosome-protected footprints**. The
  product's internal task family is named `ribosome_profiling`; this record does not claim
  footprint sequencing. The case is kept consistent with the deferred GSE52799 fraction
  question and does not broaden the frozen contract.
- **GSE138677 (2 members).** `E3 CHIRP` / `E5 CHIRP` are current-member CHIRP capture
  identities; the ordinary RNA-seq members of the same series remain TARGET and an
  unenriched Input is not exempted into a capture call.
- **Input-of-IP reference challenges.** The remaining Round-2 approvals are unenriched
  Input controls of RIP/MeRIP series (29 historical + 4 GSE294794 new). Their own member
  fields describe ordinary input RNA, while the frozen reference labels them as part of the
  special assay. They are recorded as **independent reference challenges**, not silently
  relabelled and not treated as confirmed product errors.
- **Round-1 residual approvals.** GSE279284/GSE279285 (40) are reference
  `TARGETED_AMPLICON` but the members' own protocol carries a conventional mRNA-seq
  construction branch; GSE211058 (1 new + 3 historical) and GSE151028 (10 new + 12
  historical) are Input-of-IP controls. The remaining 33 Round-1 baseline approvals are
  GSE207643 8, GSE292673 10, GSE249588 6, GSE40969 4, GSE211057 3 and GSE307458 2; they
  were already present in the original r1 observation and are not newly admitted. These
  are proposed independent reference challenges; no frozen reference byte was changed.
- **Fail-closed residuals.** GSE194172's 12 members remain `UNRESOLVED` exactly as
  historically (shared PAL-seq/TAIL-seq sibling text; no forced TARGET); GSE336707's 2
  TT-seq members remain NON_TARGET as a reference challenge. No historical-TARGET member
  became NON_TARGET in either round; the new state changes are 30 Round-1 and 77 Round-2
  historical-TARGET → `UNRESOLVED` `ASSAY_REVIEW_REQUIRED` abstentions (Round 1: GSE294979
  24, GSE172421 6; Round 2: GSE279855 50, GSE167871 15, GSE345593 12).

## 6. Checks and limitations

- **Pre-transfer safety (Round 2, 13,015 exact relationships):** historical wrong
  approvals 159 → **29 still approved**; **906 newly approved relationships, 4 of them on
  reference NON_TARGET** (the four GSE294794 Input controls); supported expected objects
  19,462; `read_file_transfers_authorized = 0`.
- **Pre-transfer safety (Round 1, 13,187 exact relationships):** historical wrong
  approvals 267 → **48 still approved**; **140 newly approved relationships, 51 of them on
  reference NON_TARGET** (GSE279284/285 40, GSE151028 10, GSE211058 1); supported expected
  objects 21,788; `read_file_transfers_authorized = 0`.
- **Focused controls:** 24 generic false-admission keys **0 changed / 0 new approvals**;
  117 Series-adverse keys **0 changed / 0 new approvals / 0 new exclusions**; 16 Stage E
  repaired keys **0 re-approvals**; the 752 key-GSE units show **0 new approvals**; 217
  reference-TARGET keys remain NON_TARGET exactly as historically (GSE128680 TRAP/nuclear,
  GSE52799 gradient fractions, GSE228926 ncRNA) and 158 remain UNRESOLVED exactly as
  historically — these are reference-challenge units, not newly created exclusions.
- **Source condition:** ENA/SRA availability varied during the runs; where file facts were
  not observed the product stopped safely at `STOPPED_FOR_REVIEW` or reported a preflight
  FAILURE instead of reaching authorization. This is a source observation, not a
  classifier change and not a scientific protection claim.
- **Residual, explicitly not accepted:** 99 Round-1 and 33 Round-2 reference-NON_TARGET
  approvals remain (the groups above); 585 Round-2 reference-TARGET members remain
  NON_TARGET and 7,450 remain UNRESOLVED (historical false-exclusion/abstention baseline,
  not newly created); 30 Round-1 and 77 Round-2 historical-TARGET units are UNRESOLVED;
  GSE194172 12 UNRESOLVED; GSE336707 2 TT-seq reference challenge; GSE15292 936 unobserved.
- **Scope of the repair verification:** all Round-1 and Round-2 figures in this record
  belong to the single installed r9 candidate. Earlier r1–r8 observations are retained
  only as development history and are not mixed into these denominators.
- **Acceptance status:** Stage F is **NOT Owner-accepted**. The remaining file-reaching
  reference-NON_TARGET approvals are independently supported Input/reference challenges,
  not confirmed unsafe product errors; the Owner must decide whether they are acceptable
  for this candidate. No reads were transferred; no frozen reference, cohort or historical
  journal was modified.
- Support claim: none. This candidate is not qualified, published or supported.
