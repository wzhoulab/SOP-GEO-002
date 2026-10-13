# Stage #30 dossier-evidence risk audit and Owner-return fixes

**Purpose:** Answer the Owner review comments [#6097766095](https://github.com/wzhoulab/SOP-GEO-002/issues/30#issuecomment-6097766095) and [#6098047717](https://github.com/wzhoulab/SOP-GEO-002/issues/30#issuecomment-6098047717): verify the returned candidate at commit `51e1849` (never overwritten; identity preserved in `returned_candidate_51e1849.json` and git history), fix the proven defects, and close the focused evidence-risk review.

## 1. Proven defects and fixes

| Defect | Evidence | Fix |
|---|---|---|
| GSE84458 (A supplement) shared all 15 GSM/SRX with GSE84460 (B retained) and was its directly recorded SubSeries/SuperSeries partner; cross-stratum independence was never checked, membership parsing used only `.rel_sra` rows, and the family check was one-directional | Reproduced with `verify_cohort_independence.py` on the returned cohort: exactly one shared-GSM pair (15) and one bidirectional family pair | `build_new_cohort.py` rewritten: complete `### GSM` membership (incl. GSM-only), one global check across both strata, bidirectional direct family check, retained-original precedence |
| 84 `SUPPLEMENT_ADMITTED` rows had empty `geo_source_sha256` in `cohort/new_cohort.tsv` | Counted 84 empty rows in the returned file; `gse_reference.tsv` had values | The builder now reads the authoritative dossier index and fails closed on any invalid/missing hash |
| `build_dossiers.py` never mapped `PLATFORM/<type>/INSTRUMENT_MODEL` facts to `X:<SRX>.INSTRUMENT` | Raw XML → facts path verified; regenerated GSE84460 showed 21 instrument lines vs 0 before | Dynamic mapping added; end-to-end verification below |
| Long method fields truncated in the review dossiers (`[TRUNCATED …]`) | 249 cohort dossiers, 20,149 truncated field lines | Risk-inventory + full-text re-adjudication (below); builder gained `--truncate-scale` |

## 2. Instrument verification (real call path)

- Raw XML check: `efetch_batch_00112` contains `<EXPERIMENT alias="GSM2236623" accession="SRX1951437">` with its own `<PLATFORM><ILLUMINA><INSTRUMENT_MODEL>NextSeq 500</INSTRUMENT_MODEL></ILLUMINA></PLATFORM>`; the fixed builder writes `X:SRX1951437.INSTRUMENT| NextSeq 500` for exactly that SRX.
- Seeded sample of 25 exact SRX with instrument facts: **25/25 values match their own experiment block** in the retained raw XML (`instrument_binding_check.json`); no sibling propagation.
- Inventory: 1,300 units (56 GSEs) where the dossier previously lacked instrument evidence although the exact SRX XML declares it; 1,280 now have it. Potential-conflict subset (long-read vs short-read mismatch or tech-axis UNRESOLVED): 28 units in 4 GSEs — all re-adjudicated (see §4).

## 3. Truncation risk review scope and method

- Worklist (seeded, no outcome filtering): units whose cited evidence sat on a truncated method line (4,028), any-axis-UNRESOLVED units with truncated member fields (324), TARGET units without method anchors on truncated fields (22), technology-axis UNRESOLVED (24), instrument conflicts (15). Union: **4,365 flagged units in 94 GSEs**.
- Full-text dossiers (truncate-scale 20, instrument fix applied) were generated for all 94 GSEs; **10 independent verifier instances** (blind to the earlier decisions) re-adjudicated only the flagged units from the full member records.
- Comparison vs the recorded decisions: 4,365 units; 4,274 state-agree; differences in 8 GSEs (237 rows). Each difference was adjudicated by the orchestrator against the raw full-text evidence.

## 4. Changes applied (all with before/after records)

| GSE | Units | Change | Basis |
|---|---:|---|---|
| GSE166327 (A) | 6 | `axis_rna` UNRESOLVED → TARGET | Full construction text: samples 11–16 used NEBNext rRNA Depletion + NEB Next Ultra RNA Library Prep (paragraph truncated in the reviewed dossier) |
| GSE57700 (B) | 11 | `axis_rna` UNRESOLVED → TARGET | Full extract ends: "…mRNA with a poly (A) tail was purified and subjected to sequencing library construction" |
| GSE131809 (B) | 8 | `axis_rna` UNRESOLVED → TARGET; **GSE UNRESOLVED → TARGET → retained in B** | Full extract: "*‑RNA members: Total RNA was poly-A selected using the NEBNext Poly(A) mRNA Magnetic Isolation Module*" |
| GSE335778 (B) | 8 | axes corrected: `axis_bulk` TARGET → NON_TARGET, `axis_rna` NON_TARGET → UNRESOLVED (unit state unchanged NON_TARGET) | Single-nucleus partitioning belongs on the bulk axis; the snRNA method is not stated (UNRESOLVED) |

**Cascade:** retaining GSE131809 in B reduced the B supplement need from 35 to 34; the last admitted B supplement **GSE151758** moved to `QUALIFIED_NOT_NEEDED`. GSE84458 moved to `REJECTED:SHARED_GSM` and **GSE241015** was admitted in frozen order with an independent science review (TARGET, 12/0/0). The diagnostic pool is now 83 removed originals.

## 5. Reviewed differences NOT adopted (with reasons)

| GSE | Units | Proposed by risk review | Decision |
|---|---:|---|---|
| GSE304956 (A, diagnostic) | 71 | UNRESOLVED → TARGET | **Not adopted.** The full text adds only "1 µg of total RNA was used for sequencing (AGRF, 100 bp SE)"; no library-construction chemistry is stated anywhere, consistent with the frozen sufficiency rule and the cohort-wide treatment of GSE236299, GSE162294, GSE124197, GSE161307 |
| GSE85252 (rejected supplement) | 4 | NON_TARGET → TARGET | **Not adopted.** dRNA-seq / +TEX 5'-end (TSS) libraries remain a specialised 5'-end assay; no cohort effect either way |
| GSE342477 (B, diagnostic) | 9 | UNRESOLVED → NON_TARGET | **Not adopted.** The GEO bulk VAHTS preparation and the exact-SRX `TRANSCRIPTOMIC SINGLE CELL` facts remain contradictory; the contract keeps the conflict unresolved |
| GSE182381 (B) | 4 | `axis_rna` TARGET → NON_TARGET | **Not adopted.** Single-cell RNA-axis convention retained (exclusion on the bulk axis); unit state identical either way |
| GSE225809 (B) | 2 | axis changes | **Not adopted.** Perturb-seq convention and barcode-amplicon bulk reading; unit states identical either way |

## 6. Final verification of the repaired package

- `new_cohort.tsv` `8b7b61d0ca1976e8a8f5bb7763cb5838dedd62bda5ffecfd82cf53dedb6fee4b`: 1,000 unique GSE, A 451+49, B 466+34, zero shortfall, non-empty valid source hashes equal to the indexes.
- **Independence (whole 1,000):** complete current membership 38,447 GSMs (1,911 GSM-only members included); **0 shared-GSM pairs and 0 bidirectional direct-family pairs** across A/B and within strata.
- `verify_deliverable.py`: **16/16 checks pass** (rows, strata, hashes, targets, unit counts, ledgers, manifest, independence).
- Deterministic rebuild from frozen inputs: **byte-identical**.
- B denominators (`b_stratum_denominators.json`): B selection stratum **500**; independently confirmed mixed-assay **448**; mixed UNCONFIRMED **52**; B member units 27,397 (9,095 T / 18,112 NT / 190 U).

## 7. Remaining uncertainty (unchanged science)

- Truncation may still hide non-cited qualifiers in dossiers outside the flagged set; the flagged set targeted decisions that actually depended on truncated text plus all unresolved/technology-conflict cases.
- GSE285484 keeps a genuine member-vs-archive technology conflict (Nanopore PromethION protocol text vs Ion Torrent Genexus declarations) → tech axis UNRESOLVED.
- Custom/unpublished construction statements and not-public archive records retain UNRESOLVED as before (absence of evidence is never negative).
- Historical independence limits for GSE301966/GSE328870 are preserved.
