# Stage #30 AI reference and replenished cohort — frozen method

**Stage:** SOP-GEO-002 Issue #30 — *v1.6.2 AI case-by-case reference and replenished A500/B500 target-positive 1000-GSE cohort*.
**Effective:** 2026-10-10 (UTC). This protocol is recorded **before** any new supplement screening outcome is inspected, and before the AI review of the original 1,000 produces any aggregate result.
**Authority:** Issue #30; v1.6.1 `docs/scientific_contract.md` and `docs/identity_resolution.md` (tag `v1.6.1`, commit `5034c368bb4957985bf5916e94ad0b3eadc75c7b`); accepted Stage A cohort (commit `c378bde599c0ecdd441f83ff8aa2c6c38b62bbe0`, roster SHA-256 `0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`).
**Non-authority:** the rejected Issue #29 rule-based references (`82d06410…`, `5f9628ce…`), GEO-002 product outputs, and any prior automated classifier are **not** evidence and are never shown to the reviewer as anchors.

## A. Review units and official sources

- **Task identity:** one GEO-002 task = exactly one GSE. The current GEO Family SOFT for the GSE defines its complete current GSM roster; every roster GSM is reviewed.
- **Review unit:** one row per (GSE, GSM, SRX) for every exact qualified current GSM→SRX relation, plus one (GSE, GSM, NO_SRX) row for each current GSM with no qualified relation. A GSM with several SRX has one review row per SRX.
- **Source hierarchy (all official):**
  1. **GEO Family SOFT (current snapshot).** Series fields and every current GSM block: title, source_name_ch1, organism_ch1, molecule_ch1, characteristics_ch1, description, extract_protocol_ch1, growth_protocol_ch1, treatment_protocol_ch1, library_strategy, library_source, library_selection, instrument_model, platform_id, and the exact `Sample_relation` lines that link the GSM to archive accessions.
  2. **Exact-qualified GSM→SRX links.** Only `SRA: …term=<SRX|ERX|DRX>` / equivalent explicit current relation text inside that current GSM block establishes the edge. BioSample, BioProject, filenames, or downstream data never assign a GSM to an experiment.
  3. **SRA experiment XML (exact SRX).** TITLE, DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_STRATEGY, LIBRARY_SOURCE, LIBRARY_SELECTION, LIBRARY_LAYOUT, LIBRARY_CONSTRUCTION_PROTOCOL, DESIGN_DESCRIPTION, PLATFORM/*/INSTRUMENT_MODEL.
  4. **ENA experiment/run metadata (corroboration).** Run-level library_strategy / library_source / library_selection / instrument_platform / instrument_model / library_construction_protocol for the exact experiment.
- The dossier keeps every field **with a stable anchor** and every source hash and retrieval time. Cross-source conflicts stay visible; they are never averaged away.
- Reused captured source bytes are admissible when identity and completeness are verified (current snapshot equality or explicit reconciliation record). Newly fetched records are logged with URL, UTC time, and SHA-256.

## B. Three-axis scientific adjudication (per unit)

Each unit receives exactly one state per axis: `TARGET`, `NON_TARGET`, or `UNRESOLVED`, with anchors for evidence. The axes and their contract scope:

1. **Bulk/population observation (`axis_bulk`).** Positive: current member evidence shows population-level material handling (tissue, whole organism, culture harvest, population extraction, population-to-RNA provenance). Negative: actual single-cell/nucleus/oocyte partitioning, GEM/10x-style cell barcoding as the measurement object, sorted single cells, or spatial measurement. Suspension, low input, ordinary sample barcodes, and UMI wording alone are not exclusion.
2. **Conventional broad RNA transcriptome task (`axis_rna`).** Positive: ordinary poly(A)/mRNA or rRNA-depletion whole-transcriptome library preparation for the current library. Compatible ordinary processes include adapters, cleanup beads, cDNA circularization, library qPCR. Negative (specific non-target reasons): end-tag/3'-tag counting assays, small-RNA, ribosome profiling/Ribo-seq, nascent RNA, limited panels, receptor/CAR/HLA libraries, native circRNA/RNase R, protein/antibody/RBP assays (RIP/CLIP), nucleic-acid probe capture, affinity/proximity, chemical/enzymatic/structure probing, synthetic reporter measurements. An ordinary downstream step does not cancel an upstream selection.
3. **Short-read sequencing technology (`axis_tech`).** Positive: current instrument/read context establishes short-read sequencing (e.g. Illumina, BGISEQ/DNBSEQ, Ion Torrent, MGI). Negative: long-read platforms (Oxford Nanopore, PacBio), arrays or imaging, or no sequencing at all. Instrument statements must come from the current library's own declarations, not ambient Series prose.

**Source discipline.**
- GEO member declarations and exact SRA/ENA experiment facts are evaluated together for the **same current library**. A Series-level statement is not evidence for a member unless it is attributable to that current member/branch (uniform current design with explicit membership may qualify; mixed designs never propagate to specific members).
- Missing evidence is not negative evidence. A conflicting qualified assertion, or an unassigned method, stays `UNRESOLVED` on the affected axis.
- A GSM-only unit (no current qualified SRX) can still reach TARGET on all three axes when its own current GEO declarations suffice; otherwise the affected axis is UNRESOLVED.

**Unit state.** `TARGET` = all three axes TARGET. `NON_TARGET` = at least one axis NON_TARGET with sufficient evidence. `UNRESOLVED` = otherwise.

**Evidence sufficiency guidance (frozen interpretation, applied uniformly).** For `axis_rna`, a positive needs a positive ordinary-library statement for the current library (e.g. "RNA libraries were prepared for sequencing using standard Illumina protocols", a named ordinary RNA-seq kit, poly(A)/mRNA selection, or rRNA depletion for a sequencing library). Enums such as `library_strategy=RNA-Seq`, `library_source=transcriptomic`, `library_selection=cDNA` corroborate but cannot alone constitute the positive method proof; a unit whose only signal is the bare enum list, with no library-construction statement anywhere in GEO/XML/ENA, stays UNRESOLVED on that axis. Explicit non-target methods always override generic statements. Shared protocol paragraphs bind to a member only through that member's own branch facts (title, characteristics, molecule, enums, XML construction, ENA) or through a genuinely uniform current design. For `axis_tech`, the library's own instrument/platform declaration is required; non-public or absent archive records are never negative evidence.

## C. GSE projection

- `GSE TARGET`: at least one unit TARGET. Sibling units keep their own states; a positive GSE does not resolve its siblings.
- `GSE NON_TARGET`: complete current roster; every unit NON_TARGET, each with an explicitly evidenced exclusion; no potentially target unit remains.
- `GSE UNRESOLVED`: otherwise. The GSE stays in the diagnostic pool; it is never counted as positive and never fills a quota.

## D. B-stratum mixed-branch verification

For B GSEs the review additionally records whether an actually different current assay/technology branch coexists with the target member under the same GSE task, attributed to concrete current GSMs (not background citation or keyword co-occurrence). `mixed_branch_state ∈ {CONFIRMED, UNCONFIRMED, AMBIGUOUS}` with anchors and the branch description (e.g. single-cell sibling, ATAC sibling, Ribo-seq sibling, long-read sibling).

## E. Decision records and citation format

Written by the reviewer, compact, one line per unit (TSV):

```
unit_id  gse  gsm  srx  axis_bulk  axis_rna  axis_tech  unit_state  evidence  rationale
```

- `unit_id` = `GSE:GSM:SRX` or `GSE:GSM:NO_SRX`.
- `evidence` = `;`-joined anchors of the actual facts used, e.g. `G:GSM123.extract#1|X:SRX456/STRATEGY|E:SRX456/ERR789/library_strategy`.
- `rationale` = short factual reason (≤ 240 chars), only the load-bearing facts; no generic keywords, no model-confidence language.

Per GSE:

```
gse  stratum  gse_state  n_gsm  n_units  n_target_units  n_nontarget_units  n_unresolved_units  target_unit_ids  mixed_branch_state  mixed_branch_evidence  gse_rationale
```

The reviewer output is parsed and checked (schema, unit coverage, anchor resolvability, contradictory state combinations, duplicate units) before aggregation. Any parse or coverage failure is repaired or re-reviewed; a GSE is not accepted on an incomplete decision set.

## F. Review workflow, calibration, and audit

1. Dossiers are generated deterministically from the retained official sources (script committed, output hash recorded).
2. The reviewer (local AI instances operating under this protocol) reads each dossier and writes decision records with anchors. Batches are recorded with reviewer identity, time, and dossier hash.
3. **Calibration pilot (before mass review):** a predeclared small diverse set including well-known conventional positive GSEs and special-assay boundary examples (single-cell, Ribo-seq, ATAC, long-read, end-tag) checks source sufficiency and output quality. Pilot review confirms procedure only and does not set answers for others.
4. **QA:** schema/coverage/identity checks are automated; spot-checks re-adjudicate a risk-proportionate random sample of accepted and rejected decisions from the original sources (different reviewer instance than the original), plus targeted checks of (a) all units carrying NON_TARGET decisions on an axis, sampling, (b) B mixed-branch claims, (c) source-conflict cases. Disagreements are resolved by examining raw official bytes; the record shows both versions and the resolution.
5. **Reproducibility:** aggregation and cohort assembly are scripted; the exact cohort and reference are re-derived from frozen decisions and manifests.

## G. Supplement order, retention, and replacement (frozen before supplement outcomes)

- **Retention (original 1,000):** GSE retained in its original stratum iff AI confirms ≥1 TARGET unit. Others are recorded `NON_TARGET` / `UNRESOLVED` / source-limited with their member evidence in the separate diagnostic pool; they never fill another stratum.
- **Supplement pools and order** (candidates are drawn from the accepted Stage A A/B GEO search frames; label ≠ truth):
  - **A pool, in order:** (A1) candidates already screened by Stage A whose screening category is `A`, not in the original 1,000 roster, not excluded by old-cohort rules or recorded pairwise conflicts, ordered by Stage A `first_screen_event`; then (A2) unscreened A-frame candidates in frozen `A_order_rank` order (starting after the last screened A rank), screened now.
  - **B pool, in order:** (B1) previously screened candidates with screening category `B`, same exclusions, ordered by `first_screen_event`; then (B2) unscreened B-frame candidates in frozen `B_order_rank` order.
- **Old-cohort and conflict exclusions (Issue #28 rules), applied to every supplement before admission:**
  1. Not in the complete accepted v1.6.1 1,000-accession historical roster.
  2. No directly confirmed GSM overlap with the historical roster (checked against the 998-available memberships; residual limits for GSE301966/GSE328870 preserved).
  3. No directly documented GEO SuperSeries/SubSeries parent-child relationship with a historical-cohort GSE or with an already-admitted new-cohort member.
  4. No confirmed shared GSM with any already-admitted new-cohort member (pairwise, deterministic admission order).
  - Shared BioProject/BioSample, similar title, or filename similarity are not edges.
- **Admission:** a supplement candidate is admitted to its slot only when the AI review confirms ≥1 TARGET unit. For **B slots** the candidate must also have `mixed_branch_state=CONFIRMED`. A candidate without confirmation is recorded as rejected/held with reasons and the next candidate in the predeclared order is reviewed.
- **Quotas and stopping:** A slots are filled from the A pool, B slots from the B pool; no cross-stratum substitution, no label swapping, no re-rolling to chase favorable TARGET ratios. Screening stops per stratum when 500 retained-or-admitted members exist; review continues only as needed to close the last open slots. If a stratum cannot be filled from its pool under these rules, that is a feasibility failure to report, with exact shortfall — quotas are never weakened and UNRESOLVED units never count as positives.
- **Screened-but-rejected candidates** (including UNRESOLVED and NON_TARGET) remain in the full screening ledger with their evidence and reasons.

## H. Outputs, identities, and provenance

- **New cohort roster** (`cohort/new_cohort.tsv`): 1,000 unique GSE, `stratum ∈ {A,B}`, 500/500, stable position/order, source provenance (current GEO source SHA-256 per selected GSE), and lineage (`ORIGINAL_RETAINED` with original selection event/position, or `SUPPLEMENT_ADMITTED` with pool and order).
- **Replacement ledger**: for every original GSE not retained — original index/stratum, AI state, rationale, and the admitted replacement (or `NONE`), plus the shortfall accounting.
- **Independent reference**: the complete unit-level decision records, GSE projections, diagnostic pool, and evidence anchors, bound to source hashes.
- **Identity files**: SHA-256 manifests for the roster, reference tables, decisions, screening ledger, sources inventory, and the frozen protocol files.
- **Storage:** bulky raw sources and dossiers remain under the stable WSL root `/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/` with a reproducible inventory (path, bytes, SHA-256, retrieval time); the reviewable compact tables, scripts, decisions and manifests are committed on the dedicated branch. No oversized (>10 MB) file is committed where a compact or gzipped form suffices.
- The historical Stage A roster/reference bytes and the Issue #29 candidate bytes are never modified.

## I. Prohibited

No GEO-002 product outputs or classifier conclusions as evidence; no Stage B generated labels as anchors; no FASTQ/read download or pre-transfer; no change to the v1.6.1 contract; no quota weakening; no fabricated or UNRESOLVED-as-positive admissions; no Stage C, merge, release, or Formal change.

## J. Amendment 01 (2026-10-10, recorded before mass review)

Pilot calibration (`review/pilot_calibration_report.md`) confirmed the procedure and tightened two evidence-interpretation points without changing axes, states or the GSE projection:

1. **Custom/unpublished methods.** A library-construction statement whose measurement endpoint is not established (e.g. "direct RNA-seq method based on RNA 3' linker ligation, unpublished") does not establish `axis_rna`; the unit stays UNRESOLVED unless ordinary broad RNA-seq construction is evident from the unit's own facts.
2. **Enum-vs-statement conflicts.** When deposited enum fields (library_strategy/library_selection) conflict with a member-level method statement, the conflict is recorded in the rationale. A member-level statement naming an ordinary chemistry (poly(A), rRNA depletion, a standard named kit) may support TARGET when the Series design separates the branches (e.g. a "riboZ RNA-Seq" member alongside a separately labeled small-RNA branch).
