# Stage B scientific reference, revision 03

**Disposition: independent scientific review and deterministic rebuild pass; the Issue #29 Stage B acceptance gate fails.** The candidate keeps evidence-supported `UNRESOLVED` states rather than forcing labels. It is not accepted truth and is not a 1,000-GSE definitive performance denominator.

## Read first

1. [Scientific review and verifier corrections](review/scientific_review.md).
2. [Candidate source identity](candidate/source_identity.json), [checksum manifest](candidate/manifest.sha256), and [denominator report](candidate/denominator_report.tsv).
3. [GSE projection](candidate/gse_reference.tsv), [GSM projection](candidate/gsm_reference.tsv), [SRX technical-scope projection](candidate/srx_reference.tsv), and [GSM/SRX adjudication units](candidate/unit_reference.tsv).
4. [GEO roster evidence](candidate/roster_evidence.tsv), [exact GSM→SRX relation evidence](candidate/relationship_evidence.tsv), [archive evidence](candidate/archive_source_evidence.tsv), [exact SRA facts](candidate/sra_experiment_facts.tsv.gz), and [decision evidence](candidate/evidence_clauses.tsv.gz).
5. [Unresolved-GSE ledger and summary](review/gap_analysis/), [source-linked comparison with the returned baseline](review/revision_diff/), [independent verification](verification/), and [deterministic rebuild comparison](review/reproducibility_summary.json).

**Reference SHA-256: `5f9628ce6c84cb3d781ea2a1219ee7319f22096a9f809c0e30212219cec53dcd`.** This is the SHA-256 of `candidate/manifest.sha256`; all 16 package entries verify. The returned baseline is unchanged at `validation/stage_b_reference/reference/`, Reference SHA-256 `82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158`.

## Frozen identity and decision rules

- Accepted Stage A source commit: `c378bde599c0ecdd441f83ff8aa2c6c38b62bbe0`.
- Frozen cohort: `validation/stage_a_cohort/candidate_cohort.tsv`, SHA-256 `0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`; 1,000 GSEs, A=500 and B=500. The identities and labels are unchanged.
- Scientific authority: SOP-GEO-002 v1.6.1 Current Formal, commit `5034c368bb4957985bf5916e94ad0b3eadc75c7b`; contract SHA-256 `49d58573d97ecc4455197e6bd604778a136ad43fcdb8e87dd309c836d9d76677`.
- Frozen source set: current NCBI GEO Family SOFT, exact NCBI SRA experiment XML, and exact ENA experiment/run metadata. All source roots, capture IDs, request journals, input hashes, and the 6,592-file inventory are recorded in `candidate/source_identity.json` and `candidate/source_inventory.tsv`.
- Frozen adjudication: `method_freeze.md`, amendments 01–06, and the [review plan](review_plan.md). Labels derive from separate bulk-observation, conventional broad RNA-transcriptome task, and short-read technology axes, at exact GSM/SRX scope. Sibling libraries remain separate; no-label is `UNRESOLVED`.
- Issue #29's acceptance gate remains 1,000/1,000 definitive GSE-level outcomes with zero GSE-level `UNRESOLVED`.

## Reference denominators and states

| Level | Denominator | TARGET / in scope | NON_TARGET / out of scope | UNRESOLVED |
|---|---:|---:|---:|---:|
| GSE projection | 1,000 | 313 | 24 | 663 |
| GSEs selected as A | 500 | 141 | 10 | 349 |
| GSEs selected as B | 500 | 172 | 14 | 314 |
| Current GSE→GSM membership / GSM projection | 39,560 | 7,009 | 18,611 | 13,940 |
| GSM/SRX adjudication units, including GSM-only | 39,576 | 7,009 | 18,611 | 13,956 |
| Exact GEO-linked SRX technical scope | 37,666 | 6,875 IN_SCOPE | 6,813 OUT_OF_SCOPE | 23,978 |

SRX counts describe the technology axis only. They are not GSE-level labels. The A/B values are frozen sampling strata, not scientific truth.

### Source and relationship denominators

- All 1,000 current GEO Family SOFT records were present and reparsed. They yield 39,560 distinct current GSE→GSM memberships with no declared/parsed roster discrepancy.
- GEO supplied 37,678 GSM→SRX relation observations: 37,666 distinct exact qualified edges and 12 repeated observations, retained as provenance. The reference has 1,910 GSM-only member units. No SRX has multiple GSM parents.
- Exact SRA XML was queried for all 37,666 linked SRX: 37,304 exact XML packages, 359 explicit not-public responses, 3 exact accession absences, and zero unresolved queries after bounded retrieval/retry.
- ENA supplied 46,486 exact SRX→SRR metadata rows; 395 exact experiment queries returned no run rows. No SRR has multiple SRX parents.
- These availability states are evidence limitations, not scientific exclusions. No GSE was deleted because an experiment or run record was missing.
- The official source inventory has 6,592 files / 3,306,983,068 bytes, SHA-256 `a2cbe73274539f6cb78a255cdf482ca0bc2ab886729ab07c505907db2767de08`. Raw source bytes remain at `~/sop-work/SOP-GEO-002/v1.6.2-reference/official/`; the repository contains the inventory and derived reference evidence, not the multi-gigabyte raw captures.

## Scientific outcomes and remaining limits

Across 39,576 adjudication units, the observation axis has 16,741 `TARGET`, 7,379 `NON_TARGET`, and 15,456 `UNRESOLVED`; the transcriptome axis has 13,550 / 11,484 / 14,542; the technology axis has 38,061 / 102 / 1,413. A unit is `TARGET` only when all three axes support the conventional bulk short-read task. Explicit special, cell-resolved, or non-short-read evidence is retained at its exact member/library scope.

Among the 663 unresolved GSEs, unresolved-axis incidences are observation 365, transcriptome 563, and technology 24; these groups overlap. Source-limit incidences are 14 GSEs with a not-public or absent exact SRA record, 16 with an ENA exact-query no-run response, and 22 with a GSM-only member; these groups also overlap and do not independently explain any scientific label. The main remaining gap is insufficient or conflicting member/library evidence for the observation and transcriptome axes. The full ledger retains every unresolved GSE, its stratum, members/units, axis incidences, and reason codes.

Reviewed distinctions include: mixed total-RNA and ribosome-footprint siblings (including GSE193945); exact single-cell/single-nucleus and scATAC branches; explicit mRNA selection or rRNA depletion versus generic RNA-seq preparation kits; downstream circRNA analysis versus native circRNA preparation; long-read platforms; and missing exact archive records. Unscoped Series prose is not propagated to members. Only the ten narrowly scoped common-Series assignments in `common_series_scope.tsv` are applied.

## Independent review and reproducibility

The independent verifier reparsed all 1,000 GEO records, rebuilt all 39,560 roster rows and exact relations, rechecked 1,884 archive responses and 1,641 SRA requests, checked 348,938 normalized exact-SRX facts, and verified 503,001 evidence clauses and 30,728 scoped-absence records. It independently rebuilt all projections. Its sampled scientific review covers 338 distinct random/targeted GSM/SRX units, 104 GSE projections, and all 10 common-Series assignments. It reports `PASS`, zero axis disagreements, and unchanged identities and denominators. The exact output and source anchors are in `verification/`.

An initial verifier run disagreed on two single-cell/single-nucleus units because its mixed-protocol review allowed sibling bulk clauses to supply positive evidence. Raw GEO and exact SRA records show one exact SRX for each member and explicitly identify the cell-resolved branch. The verifier was corrected to use GSM description/source cues only for a unique linked SRX; member-level cues cannot resolve a multi-SRX branch. The candidate labels for these two units remain `NON_TARGET`. Eleven focused science-rule tests pass, including unique-SRX and multi-SRX protocol-scope cases.

The full builder was run twice from the frozen cohort, v1.6.1 contract, Stage A manifest, current GEO parses, reconciled ENA/SRA metadata, exact SRA facts, and frozen Series scope. All 13 output-file hashes, all input identities, denominators, states, and build-summary hashes match byte-for-byte. `review/reproducibility_summary.json` records the comparison. The 16 candidate package entries also pass `sha256sum -c candidate/manifest.sha256`.

Verify the preserved official-source inventory against the stable external evidence directory with:

```sh
python3 validation/stage_b_reference/check_source_inventory.py \
  --root "$HOME/sop-work/SOP-GEO-002/v1.6.2-reference/official" \
  --inventory validation/stage_b_reference/owner_return_01/reference_revision_03/support/source_inventory.tsv \
  --verify
```

Rebuild the uncompressed reference tables from the fixed cohort, v1.6.1 contract, accepted Stage A manifest, parsed GEO, reconciled archive metadata, exact-SRX SRA facts, and frozen Series scope:

```sh
export GEO002_OFFICIAL_ROOT="$HOME/sop-work/SOP-GEO-002/v1.6.2-reference/official"
export GEO002_SRA_ROOT="$GEO002_OFFICIAL_ROOT/20261010T024431Z/sra_experiment_xml/full_cohort"
python3 validation/stage_b_reference/build_reference.py \
  --repo-root . \
  --cohort validation/stage_a_cohort/candidate_cohort.tsv \
  --contract docs/scientific_contract.md \
  --stage-a-source-manifest "$HOME/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/candidate_family_sources_20261009T025256Z/family_soft_source_manifest.tsv" \
  --geo-parse-root "$GEO002_OFFICIAL_ROOT/20261009T135259Z/geo_parsed" \
  --archive-reconciled-root "$GEO002_OFFICIAL_ROOT/20261009T141000Z/archive_metadata_reconciled" \
  --archive-source-root "$GEO002_OFFICIAL_ROOT/20261009T141000Z/archive_metadata" \
  --sra-facts "$GEO002_SRA_ROOT/experiment_facts.tsv" \
  --sra-status validation/stage_b_reference/owner_return_01/full_cohort/sra_accession_status.tsv \
  --sra-evidence-root "$GEO002_SRA_ROOT" \
  --sra-source-prefix 20261010T024431Z/sra_experiment_xml/full_cohort \
  --common-series-scope validation/stage_b_reference/owner_return_01/reference_revision_03/common_series_scope.tsv \
  --output validation/stage_b_reference/owner_return_01/reference_revision_03/rebuild_check
```

Package the exact output tables with the frozen identity and official-source inventory:

```sh
python3 validation/stage_b_reference/package_reference.py \
  --build-output validation/stage_b_reference/owner_return_01/reference_revision_03/rebuild_check \
  --support-dir validation/stage_b_reference/owner_return_01/reference_revision_03/support \
  --output validation/stage_b_reference/owner_return_01/reference_revision_03/rebuild_package
```

Independently reparse official GEO, archive, and SRA evidence and audit the packaged reference:

```sh
python3 validation/stage_b_reference/verify_reference.py \
  --cohort validation/stage_a_cohort/candidate_cohort.tsv \
  --stage-a-source-root "$HOME/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/candidate_family_sources_20261009T025256Z" \
  --geo-source-root "$GEO002_OFFICIAL_ROOT/20261009T135259Z/geo_family_soft" \
  --archive-source-root "$GEO002_OFFICIAL_ROOT/20261009T141000Z/archive_metadata" \
  --sra-source-root "$GEO002_OFFICIAL_ROOT" \
  --sra-source-prefix 20261010T024431Z/sra_experiment_xml/full_cohort \
  --reference validation/stage_b_reference/owner_return_01/reference_revision_03/rebuild_package \
  --prior-reference validation/stage_b_reference/reference \
  --output validation/stage_b_reference/owner_return_01/reference_revision_03/verification_replay
```

The command above uses the stable roots and exact source identities recorded in `candidate/source_identity.json`. The official source capture and derived-fact preparation scripts are preserved under `validation/stage_b_reference/owner_return_01/`.

## Owner handoff

Scientific review and reproducibility are complete for this exact candidate. The Stage B acceptance gate is **not met**: 663/1,000 GSEs remain `UNRESOLVED`. This report does not claim acceptance or ask the Owner to accept it as a gate-passing 1,000-GSE reference.

The Owner is asked to review and formally disposition the exact Reference SHA-256 above, and decide whether the original-cohort Stage B attempt closes as failed or whether the Issue's supplemental-cohort contingency should be specified in a separate successor work item with its candidate frame, selection/adjudication rules, stratum quotas, replacement rule, and stopping rule frozen before any supplemental outcomes are inspected. No supplemental sampling has begun. Stage C, formal-product pressure testing, pre-transfer acquisition, PR, merge, versioning, and release remain unperformed.
