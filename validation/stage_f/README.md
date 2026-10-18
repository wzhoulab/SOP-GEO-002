# SOP-GEO-002 v1.7.0 Stage F — final r11 installed-candidate two-round validation

**Read this first.** This record answers one question: how does the **installed v1.7.0
development candidate r11** perform on the **two originally accepted frozen 1,000-GSE
cohorts**, compared with each cohort's **original installed product** and its
**independent reference**?

**Status: executed and reported, NOT Owner-accepted, and NOT a formal release.**
Current Formal remains v1.6.2. The candidate is a development build installed only into
isolated candidate HOMEs. **Zero reads were transferred or authorized** in every attempt.

r11 is a narrow correction over r9/r10. The XBP1 targeted-amplicon series, the IVT-RNA
Input controls and the IP-only Input are now resolved with the members' own evidence.
The r9 two-round journals, raw archives, installed identity and Run README remain
preserved. The r11 result uses the r11 focused installed re-observation of the four
changed GSEs plus the r9 observations for every unaffected GSE under the documented
equivalence evidence below.

## 1. Run summary

| | Round 1 | Round 2 |
|---|---|---|
| Frozen cohort | original heterogeneous 1,000-GSE roster (v1.6.0-era) | original TARGET-positive 1,000-GSE roster (v1.6.1-era) |
| Reference units | 30,328 (13,765 TARGET / 13,230 NON_TARGET / 3,333 UNRESOLVED) | 38,463 (19,927 TARGET / 18,346 NON_TARGET / 190 UNRESOLVED) |
| Original installed observation | v1.6.0 (`9a0ed8adc392…`) | v1.6.1 (`3d461d976ca4…`) |
| Candidate identity | installed v1.7.0 r11, `release_identity` `166f7f5c…` | same build |
| Candidate observation | r11 focused re-run of the four changed GSEs + r9 observations for 996 unaffected GSEs | r9 observations inherited under equivalence (no R2 member is affected by the r11 rules) |
| Compilation | 30,321 member rows / 22,854 file rows, 0 integrity errors | 37,527 member rows / 20,442 file rows, 0 integrity errors |
| Paired-determinate sensitivity (reference-conditioned) | **98.55 %** (11,718 / 11,891) | **95.31 %** (11,880 / 12,465) |
| Paired-determinate specificity (reference-conditioned) | **99.62 %** (12,542 / 12,590) | **99.80 %** (16,855 / 16,888) |
| Original product, same reference-conditioned subset | 97.90 % / 97.84 % | 91.00 % / 99.01 % |
| Same-key historical/candidate both-determinate | 98.56 % / 99.58 % (25,632 keys) | 95.20 % / 99.79 % (28,030 keys) |
| GSE-level correct TARGET recognition | **359** (original 355) | **585** (accepted original 567) |
| Reference-NON_TARGET approvals | 48 | 33 |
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

## 2. Methods (what was actually done)

1. r11 was built from the r10 candidate source with three member-owned corrections:
   - a member's own `Data processing` line `Library strategy: Amplicon sequencing` is a
     targeted-amplicon declaration and cannot be overridden by a shared generic mRNA-seq
     paragraph;
   - an Input-role member whose identity declares in-vitro-transcribed (IVT) RNA is a
     synthetic control, not an uncaptured cellular input transcriptome;
   - an Input-role member whose only own preparation statement is `Immunoprecipitated RNA`
     (no For-RNA-seq / uncaptured-input branch) is fail-closed `UNRESOLVED`.
   The installed release payload differs from r9/r10 only in `python/geo_eligibility.py`
   (the gated rules) and the release manifest.
2. The 40 GSE-member approvals in GSE279284/GSE279285 were joined to **20 unique
   GSM/SRX libraries** (the same XBP1 libraries appear in both Series). Every one of the 20
   members carries the own-record `Library strategy: Amplicon sequencing` line; the
   associated Sun et al., *Nature Communications* 2025 (doi:10.1038/s41467-025-64848-3)
   methods describe XBP1 cDNA amplicon amplification and Illumina paired-end sequencing of
   the amplicons, not a conventional broad transcriptome.
3. A focused real-entry r11 run re-observed GSE279284, GSE279285, GSE151028 and GSE211058
   through the installed command. GSE279284/GSE279285 each moved from 129 to 109 approved
   SRRs and 258 to 218 expected objects; GSE151028 moved from 30 to 20 SRRs and 60 to 40
   objects; GSE211058 moved from 4 to 3 SRRs and 8 to 6 objects. No SRR was added.
4. All other GSEs are unaffected: exhaustive scans of the retained r9 pre-transfer metadata
   for the three member-owned patterns found the amplicon line only in GSE279284/GSE279285,
   the IVT Input pattern only in GSE151028 (GSE210563 contains the string but no member
   changes), and the IP-only Input pattern only in GSE211058. Offline exact-key
   reclassification of every member in those GSEs changed exactly the intended members and
   no other member. The rest of the installed payload is byte-identical to r9/r10. Round 2
   contains none of these GSEs, so its r9 observations are inherited under this equivalence
   evidence.
5. Repairs were validated proportionally: L1 paired unit tests (58/58), L2 real-entry
   focused replays of the four changed Series, L3 exhaustive retained-metadata exact-key
   differentials, and the inherited r9 L4 two-round installed evidence for unaffected keys.
   No new full 2,000-GSE run was triggered by these narrow corrections.

## 3. Key outputs

- Machine results (stage root): r11 focused compilation, merged Round-1 member/file
  projection, per-round comparison/paired/control/file-scope tables, r9 raw journals and
  archives, r11 focused raw archives and candidate identity.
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
- **XBP1 targeted amplicon (resolved).** GSE279284/GSE279285 contribute 40 GSE-member
  approvals but only 20 unique GSM/SRX libraries. Each member's own Data processing declares
  `Library strategy: Amplicon sequencing`; the publication describes XBP1 cDNA amplicon
  sequencing. These members are now `other_bulk_rna_task / targeted_rna` and are excluded
  from approval and expected-file candidacy. The 111 conventional members in each Series
  remain TARGET, so the Series-level true broad RNA-seq is protected.
- **IVT-RNA Input controls (resolved).** The 10 new GSE151028 approvals are IVT-RNA
  negative controls (`sample type: in vitro transcribed (IVT) RNA`), not uncaptured
  cellular input. They are now `other_bulk_rna_task / synthetic_rna_control`; the 12
  cellular-mRNA Input members remain TARGET as reference challenges.
- **IP-only Input (fail-closed).** GSE211058's input member is now `UNRESOLVED`: its only
  own preparation statement is `Immunoprecipitated RNA`, with no For-RNA-seq or
  uncaptured-input branch. The three RNA-seq members of the Series remain historical
  reference-challenge approvals.
- **GSE154570 (18 members).** The exclusion is based on the Series' polysome-profiling
  gradients: `library_strategy=OTHER`, sample-coded titles, and the member's own protocol
  carry the polysome-profiling library step. The measurement object is
  **polysome-associated/fractionated RNA, not ribosome-protected footprints**. The internal
  task family is named `ribosome_profiling`; this record does not claim footprint
  sequencing. The case is kept consistent with the deferred GSE52799 fraction question.
- **GSE138677 (2 members).** `E3 CHIRP` / `E5 CHIRP` are current-member CHIRP capture
  identities; ordinary RNA-seq siblings remain TARGET and an unenriched Input is not
  exempted into a capture call.
- **Input-of-IP reference challenges.** The remaining file-reaching new approvals are the
  four GSE294794 FUBP1 RIP Input controls. They have a current-member `For RNA-seq` branch
  and SMARTer library construction, so they are recorded as an independent Input reference
  challenge, not a confirmed product error. The 29 historical Round-2 Input cases remain
  separately identified.
- **Round-1 residual approvals.** 48 remain: GSE151028 12 cellular-mRNA Inputs, GSE211058
  3 RNA-seq members, and 33 historical baseline approvals (GSE207643 8, GSE292673 10,
  GSE249588 6, GSE40969 4, GSE211057 3, GSE307458 2). The 40 XBP1 targeted-amplicon
  relationships and the 10 IVT controls are no longer approvals.
- **Fail-closed residuals.** GSE194172's 12 members remain `UNRESOLVED` exactly as
  historically; GSE336707's 2 TT-seq members remain NON_TARGET as a reference challenge.
  No historical-TARGET member became NON_TARGET in either round. The new state changes are
  30 Round-1 and 77 Round-2 historical-TARGET → `UNRESOLVED` `ASSAY_REVIEW_REQUIRED`
  abstentions (Round 1: GSE294979 24, GSE172421 6; Round 2: GSE279855 50, GSE167871 15,
  GSE345593 12).

## 6. Checks and limitations

- **Pre-transfer safety (Round 2, 13,015 exact relationships):** historical wrong
  approvals 159 → **29 still approved**; **906 newly approved relationships, 4 of them on
  reference NON_TARGET** (the four GSE294794 Input controls); supported expected objects
  19,462; `read_file_transfers_authorized = 0`.
- **Pre-transfer safety (Round 1, 13,136 exact relationships):** historical wrong
  approvals 267 → **48 still approved**; **89 newly approved relationships, 0 of them on
  reference NON_TARGET**; supported expected objects 21,686;
  `read_file_transfers_authorized = 0`.
- **Corrections:** 40 XBP1 GSE-member approvals (20 unique GSM/SRX, 20 unique SRRs) removed;
  GSE279284 and GSE279285 each moved from 129 to 109 approved SRRs and 258 to 218 expected
  objects. 10 IVT Input SRRs removed from GSE151028 (30→20 SRRs, 60→40 objects). One
  IP-only Input SRR removed from GSE211058 (4→3 SRRs, 8→6 objects). No SRR was added.
- **Focused controls:** 24 generic false-admission keys **0 changed / 0 new approvals**;
  117 Series-adverse keys **0 changed / 0 new approvals / 0 new exclusions**; 16 Stage E
  repaired keys **0 re-approvals**; the 752 key-GSE units show **0 new approvals**. The 217
  reference-TARGET keys still NON_TARGET and 158 still UNRESOLVED in the key-GSE controls are
  historical reference-challenge units, unchanged from the historical observation.
- **Source condition:** ENA/SRA availability varied during the runs; where file facts were
  not observed the product stopped safely at `STOPPED_FOR_REVIEW` or reported a preflight
  FAILURE instead of reaching authorization. This is a source observation, not a classifier
  change and not a scientific protection claim.
- **Residual, explicitly not accepted:** 48 Round-1 and 33 Round-2 reference-NON_TARGET
  approvals remain (the groups above); 585 Round-2 reference-TARGET members remain
  NON_TARGET and 7,450 remain UNRESOLVED (historical false-exclusion/abstention baseline,
  not newly created); 30 Round-1 and 77 Round-2 historical-TARGET units are UNRESOLVED;
  GSE194172 12 UNRESOLVED; GSE336707 2 TT-seq reference challenge; GSE15292 936 unobserved.
- **Acceptance status:** Stage F is **NOT Owner-accepted**. Round 1 has **no new
  file-reaching reference-NON_TARGET approval**. Round 2 has four, all GSE294794 Input
  controls with a current-member For-RNA-seq branch and conventional construction; they are
  an independent reference challenge, not a confirmed unsafe product error. The Owner must
  decide whether those four are acceptable. No reads were transferred; no frozen reference,
  cohort or historical journal was modified.
- Support claim: none. This candidate is not qualified, published or supported.
