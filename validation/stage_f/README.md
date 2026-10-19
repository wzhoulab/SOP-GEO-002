# SOP-GEO-002 v1.7.0 Stage F — final r12 installed-candidate two-round validation

**Read this first.** This record answers one question: how does the **installed v1.7.0
development candidate r12** perform on the **two originally accepted frozen 1,000-GSE
cohorts**, compared with each cohort's **original installed product** and its
**independent reference**?

**Status: executed and reported, NOT Owner-accepted, and NOT a formal release.**
Current Formal remains v1.6.2. The candidate is a development build installed only into
isolated candidate HOMEs. **Zero reads were transferred or authorized** in every attempt.

r12 is the final narrow correction over r9/r11. It resolves the XBP1 targeted-amplicon
series, IVT Input controls, IP-only Input, and the 33-key historical Round-1 audit. The r9
two-round journals, raw archives, installed identity and earlier Run README remain
preserved. The r12 result uses the r12 focused installed re-observation of the changed GSEs
plus the r11/r9 observations for every unaffected GSE under the documented equivalence
evidence below.

## 1. Run summary

| | Round 1 | Round 2 |
|---|---|---|
| Frozen cohort | original heterogeneous 1,000-GSE roster (v1.6.0-era) | original TARGET-positive 1,000-GSE roster (v1.6.1-era) |
| Reference units | 30,328 (13,765 TARGET / 13,230 NON_TARGET / 3,333 UNRESOLVED) | 38,463 (19,927 TARGET / 18,346 NON_TARGET / 190 UNRESOLVED) |
| Original installed observation | v1.6.0 (`9a0ed8adc392…`) | v1.6.1 (`3d461d976ca4…`) |
| Candidate identity | installed v1.7.0 r12, `release_identity` `6517998e…` | same build |
| Candidate observation | r12 focused re-run of the changed GSEs + r11/r9 observations for 995 unaffected GSEs | r11/r9 observations inherited under equivalence (no R2 member is affected by the r12 rules) |
| Compilation | 30,321 member rows / 22,826 file rows, 0 integrity errors | 37,527 member rows / 20,442 file rows, 0 integrity errors |
| Paired-determinate sensitivity (reference-conditioned) | **98.55 %** (11,718 / 11,891) | **95.31 %** (11,880 / 12,465) |
| Paired-determinate specificity (reference-conditioned) | **99.76 %** (12,560 / 12,590) | **99.80 %** (16,855 / 16,888) |
| Original product, same reference-conditioned subset | 97.90 % / 97.84 % | 91.00 % / 99.01 % |
| Same-key historical/candidate both-determinate | 98.56 % / 99.74 % (25,632 keys) | 95.20 % / 99.79 % (28,030 keys) |
| GSE-level correct TARGET recognition | **359** (original 355) | **585** (accepted original 567) |
| Reference-NON_TARGET approvals | 30 | 33 |
| Reference-TARGET exclusions | 173 NON_TARGET + 1,874 UNRESOLVED | 585 NON_TARGET + 7,450 UNRESOLVED |
| Unobserved units | 0 | 936 (GSE15292 — the historical unavailable set) |

**Conditioning is explicit.** The reference-conditioned paired rows use all reference units
with a determinate candidate state; the same-key both-determinate rows are a different
conditioning (identical exact keys where both the original product and the candidate are
determinate). They are not interchangeable and are not subtracted from one another.

**GSE recognition definition.** A GSE is correctly recognized when at least one exact-key
member with reference TARGET is TARGET in the product. The accepted Round-2 historical
value is **567/1,000**; the compare-script value 561 is a matched-key/stage count, not the
accepted recognition metric. Round-2 candidate recognition is 585.

**30,321 observed rows vs 30,328 reference units.** The 30,328 reference units comprise
30,315 exact-SRX matches plus 13 GSM-level mapping-drift matches; every reference unit has
a candidate state (`unavailable_candidate_units=0`). The candidate member table has 30,321
rows because 6 candidate-only exact keys are outside the reference and 13 reference-only
keys are represented by the GSM-level candidate row: 30,328 + 6 − 13 = 30,321. The 7-row
difference is projection/identity representation, not seven unobserved members.

## 2. Methods (what was actually done)

1. r12 adds four member-owned corrections on top of r11:
   - current-member RNA-bisulfite treatment is a chemical modification assay;
   - `fraction: IP` is an affinity-capture role;
   - a non-none antibody plus `Immunoprecipitated RNA` is an RNA-IP role;
   - a `Clicked` member with `Nascent RNA/DNA capture` is a nascent-RNA assay.
   Together with r11's XBP1/IVT/IP-only rules, the installed release payload differs from
   r9 only in `python/geo_eligibility.py` and the release manifest.
2. The 40 XBP1 GSE-member approvals were joined to 20 unique GSM/SRX/SRR; each member owns
   `Library strategy: Amplicon sequencing`, and Sun et al., *Nature Communications* 2025
   (doi:10.1038/s41467-025-64848-3) describes XBP1 cDNA amplicon sequencing.
3. A focused real-entry r12 run re-observed GSE207643, GSE249588, GSE40969, GSE211057 and
   GSE211058; the earlier r11 focused runs covered GSE279284, GSE279285, GSE151028 and
   GSE211058. The resulting SRR/expected-object reductions are listed in §6.
4. The historical 33-key Round-1 audit was performed at exact GSM/SRX/SRR with member-owned
   titles, characteristics, preparation and data-processing fields. It found 17 unique
   product misclassifications (18 GSE-member relationships because one library appears in
   both GSE211057 and GSE211058) and 16 independently supported reference challenges.
5. Validation was proportionate: L1 paired tests **66/66** (including eight new paired
   cases for bisulfite, fraction-IP, antibody-IP and Clicked-nascent roles); L2 real-entry
   replays of GSE207643, GSE249588, GSE40969, GSE211057 and GSE211058; L3 exhaustive
   retained-metadata scans across both rounds. The four r12 patterns were found only in the
   audited GSEs; offline exact-key reclassification changed exactly the intended members
   and no reference-TARGET member. All other installed science files are byte-identical to
   r9/r11, so the unaffected observations are inherited under the documented equivalence.
   No new 2,000-GSE run was triggered.

## 3. Key outputs

- Machine results (stage root): r12 focused compilation, merged Round-1 member/file
  projection, per-round comparison/paired/control/file-scope tables, the 33-key audit
  table, r9 raw journals and archives, r12 focused raw archives and candidate identity.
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
- **XBP1 targeted amplicon (resolved):** 40 GSE-member approvals, 20 unique GSM/SRX
  libraries, 20 unique SRRs; all now `targeted_rna` NON_TARGET; the 111 conventional
  members of each Series remain TARGET.
- **IVT and IP-only Inputs (resolved):** GSE151028's 10 IVT-RNA controls are synthetic
  controls; GSE211058's IP-only Input is fail-closed UNRESOLVED. The ordinary cellular
  Inputs of those Series remain TARGET as reference challenges.
- **33-key historical Round-1 audit (resolved):**
  - 17 unique confirmed product errors (18 GSE-member relationships) fixed:
    GSE207643 8 RNA-bisulfite, GSE249588 6 `fraction: IP`, GSE40969 2 antibody-IP,
    GSE211057 1 Clicked-nascent, and the duplicate Clicked library in GSE211058 (1);
  - 16 independent reference challenges remain: GSE292673 10, GSE307458 2, GSE40969
    Input 2, GSE211057 ordinary nuclear RNA-seq 2. These have current-member ordinary
    RNA-seq evidence; they are not forced to NON_TARGET.
- **GSE294794 four Inputs (reference challenge):** the exact members are
  GSM8919844/SRX28419910/SRR33158799, GSM8919845/SRX28419911/SRR33158798,
  GSM8919846/SRX28419912/SRR33158797 and GSM8919847/SRX28419913/SRR33158796. Their own
  protocol has a `For RNA-seq` branch and SMARTer Stranded Total RNA-Seq construction.
  Gao et al., *Science Advances* 2025 (doi:10.1126/sciadv.ady3894) explicitly states that
  Input samples were harvested before immunoprecipitation, RNA was recovered, and the
  purified RNA was used for SMARTer Stranded Total RNA-Seq and rMATS analysis. The four
  are retained as an independently supported Input reference challenge.
- **Round-1 residual 30:** 12 GSE151028 cellular-mRNA Inputs, 2 GSE211058 ordinary RNA-seq
  members (the same two libraries also appear in GSE211057), and the 16 historical
  reference challenges above. No new file-reaching reference-NON_TARGET approval remains.
- **Round-2 residual 33:** 29 historical Input challenges (GSE290391 18, GSE106423 4,
  GSE163310 4, GSE98016 2, GSE208746 1) and the 4 GSE294794 Inputs above.
- **GSE154570 18:** NON_TARGET, polysome-associated/fractionated RNA, not ribosome
  footprints; internal family label `ribosome_profiling` is not a footprint claim; GSE52799
  remains deferred.
- **GSE138677 2:** NON_TARGET `interaction_capture`; ordinary RNA-seq siblings protected.
- **GSE194172 12:** UNRESOLVED exactly as historically; fail-closed shared end-tag text.
- **GSE336707 2:** TT-seq NON_TARGET reference challenge.
- **New UNRESOLVED:** 30 R1 (GSE294979 24, GSE172421 6) + 77 R2 (GSE279855 50, GSE167871
  15, GSE345593 12) historical-TARGET → `ASSAY_REVIEW_REQUIRED`; no historical-TARGET →
  NON_TARGET transition in either round.

## 6. Checks and limitations

- **Pre-transfer safety (Round 2, 13,015 exact relationships):** historical wrong
  approvals 159 → **29 still approved**; **906 newly approved relationships, 4 of them on
  reference NON_TARGET** (the four GSE294794 Input controls); supported expected objects
  19,462; `read_file_transfers_authorized = 0`.
- **Pre-transfer safety (Round 1, 13,136 exact relationships):** historical wrong
  approvals 267 → **30 still approved**; **89 newly approved relationships, 0 of them on
  reference NON_TARGET**; supported expected objects 21,658;
  `read_file_transfers_authorized = 0`.
- **Historical audit corrections:** GSE207643 24→16 approved SRRs / 44→28 objects;
  GSE249588 12→6 / 12→6; GSE40969 4→2 / 4→2; GSE211057 3→2 / 6→4; GSE211058 4→2 / 8→4.
  GSE279284/GSE279285 129→109 / 258→218; GSE151028 30→20 / 60→40. No SRR was added.
- **Focused controls:** 24 generic false-admission keys **0 changed / 0 new approvals**;
  117 Series-adverse keys **0 changed / 0 new approvals / 0 new exclusions**; 16 Stage E
  repaired keys **0 re-approvals**; the 752 key-GSE units show **0 new approvals**. The 217
  reference-TARGET keys still NON_TARGET and 158 still UNRESOLVED in the key-GSE controls are
  historical reference-challenge units, unchanged from the historical observation.
- **Source condition:** ENA/SRA availability varied during the runs; where file facts were
  not observed the product stopped safely at `STOPPED_FOR_REVIEW` or reported a preflight
  FAILURE instead of reaching authorization. This is a source observation, not a classifier
  change and not a scientific protection claim.
- **Residual, explicitly not accepted:** 30 Round-1 and 33 Round-2 reference-NON_TARGET
  approvals remain (the groups above); 585 Round-2 reference-TARGET members remain
  NON_TARGET and 7,450 remain UNRESOLVED (historical false-exclusion/abstention baseline,
  not newly created); 30 Round-1 and 77 Round-2 historical-TARGET units are UNRESOLVED;
  GSE194172 12 UNRESOLVED; GSE336707 2 TT-seq reference challenge; GSE15292 936 unobserved.
- **Acceptance status:** Stage F is **NOT Owner-accepted**. The 33-key audit found no
  remaining **confirmed** product-unsafe approval: 17 confirmed errors were corrected;
  the remaining 30 R1 and 33 R2 reference-NON_TARGET approvals are independently supported
  Input/reference challenges or historical reference disputes. The Owner must decide
  whether those are acceptable. No reads were transferred; no frozen reference, cohort or
  historical journal was modified.
- Support claim: none. This candidate is not qualified, published or supported.
