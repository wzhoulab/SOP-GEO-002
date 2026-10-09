# v1.6.2 Stage B scientific reference — Owner review package

**State:** Candidate reference, pending designated Owner acceptance in [Issue #29](https://github.com/wzhoulab/SOP-GEO-002/issues/29). This package is not a Formal reference.

**Boundary:** Build, independently review, and prepare the source-cited reference for the Stage A accepted 1,000-GSE cohort. Current Formal remains v1.6.1. No GEO-002 product eligibility engine, installed-product stress test, pre-transfer workflow, or read/FASTQ acquisition was used.

## Read first

1. [Frozen source and judgment method](method_freeze.md), [query amendment](method_amendment_01.md), [three-axis rubric](adjudication_rubric.md), and [audit sampling encoding](audit_sampling_encoding.md).
2. [Reference identity and source manifest](reference/source_identity.json), [reference checksum manifest](reference/manifest.sha256), and [denominator report](reference/denominator_report.tsv).
3. [GSE projection](reference/gse_reference.tsv), [GSM projection](reference/gsm_reference.tsv), [SRX technical scope](reference/srx_reference.tsv), and [unit judgments](reference/unit_reference.tsv).
4. [Evidence clauses](reference/evidence_clauses.tsv.gz), [GEO roster evidence](reference/roster_evidence.tsv), [GEO-to-SRX relationship evidence](reference/relationship_evidence.tsv), and [archive source observations](reference/archive_source_evidence.tsv).
5. [Independent verification summary](verification/verification_summary.json), its [GSE audit sample](verification/gse_audit_sample.tsv), [unit science audit](verification/unit_science_audit.tsv), [targeted category audit](verification/targeted_category_audit.tsv), and [correction review](review/correction_summary.md) with its row-level [correction ledger](review/correction_log.tsv).

The immutable **Reference SHA-256 is `82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158`**, defined as the SHA-256 of `reference/manifest.sha256`. That manifest covers the 13 listed reference files; check their exact bytes from the repository root with `cd validation/stage_b_reference/reference && sha256sum -c manifest.sha256`. The packaged evidence file SHA-256 is `feaad24eadda2eb7e6fd782109bd7995b61c179589b6e3f4f5d7077c1adcddd5`; its uncompressed deterministic builder payload SHA-256 is `4cc9e68c7791772a8bcdc33f01deda017348ce27627eab095cb033fe2058cac1`.

## Frozen population and decision rules

The cohort is `validation/stage_a_cohort/candidate_cohort.tsv`, exactly 1,000 distinct GSEs (A=500, B=500), SHA-256 `0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`. The accepted Stage A source manifest is bound by SHA-256 `f929ab8398b16f9564ff8aa2be4ecc3f12620b37e28c66ffcbb508ebda75c5d6`. The v1.6.1 Current Formal scientific contract is bound by SHA-256 `49d58573d97ecc4455197e6bd604778a136ad43fcdb8e87dd309c836d9d76677`.

The three judgments are (1) bulk versus cell-resolved/spatial observation, (2) conventional broad RNA transcriptome task, and (3) exact short-read technology. `TARGET` requires positive evidence on all three axes and a qualified exact GEO Sample-to-SRX relationship, or complete direct GSM-only evidence when no SRX relation exists. A scoped explicit exclusion supports `NON_TARGET`; missing or unscoped evidence remains `UNRESOLVED`. RNA-Seq strategy, tissue/cell-line names, kit names, platform brands, and library layout alone do not establish a positive answer. GSM/SRX siblings are not used to transfer unscoped methods. A/B are retained only as selection metadata.

GEO Family SOFT is the sole current GSE-to-GSM roster and GSM-to-SRX relationship authority. Exact NCBI accession-field searches establish accession presence only; exact ENA `experiment_accession` and `run_accession` rows establish SRX-to-SRR metadata relationships. Missing archive records never remove a roster member. GSE is `TARGET` if any member is confirmed target, `NON_TARGET` only when the roster is complete and every member is non-target, and otherwise `UNRESOLVED`; all member counts and completeness flags remain in the projection.

## Reference denominators and outcomes

| Level | Denominator | TARGET / IN_SCOPE | NON_TARGET / OUT_OF_SCOPE | UNRESOLVED |
|---|---:|---:|---:|---:|
| GSE | 1,000 | 39 | 98 | 863 |
| GSE→GSM membership | 39,560 | 1,698 | 19,961 | 17,901 |
| GSM→SRX adjudication units, including GSM-only | 39,576 | 1,698 | 19,961 | 17,917 |
| SRX `technical_scope` | 37,666 | 1,698 | 3,002 | 32,966 |

SRX `technical_scope` uses `IN_SCOPE`, `OUT_OF_SCOPE`, and `UNRESOLVED`; those map to the three columns above. This scope field is not the same as unit `NON_TARGET`: a unit can have one explicit exclusion while another axis remains unresolved.

The GSE projection by frozen selection label is A `21/16/463` and B `18/82/400` (`TARGET/NON_TARGET/UNRESOLVED`). These are descriptive cohort strata only.

The complete official GEO roster parsed for all 1,000 GSEs and exactly matched the Stage A cohort identities. It contains 39,560 membership rows and 39,560 distinct GSM accessions, with zero declared-versus-parsed roster discrepancies. GEO supplied 37,678 relation observations representing 37,666 unique exact `(GSE,GSM,SRX)` edges; 12 repeated edge observations were retained as provenance. There are 1,910 GSM-only memberships and 16 GSMs with multiple SRX branches. No SRX has multiple GSM parents.

For archive metadata, 37,663 exact NCBI accession-field searches returned a match and 3 returned none. ENA returned 46,486 exact SRX-to-SRR metadata rows for 37,271 experiments; 395 exact experiment queries returned no exact run rows. These are source-availability observations, not scientific exclusions. No SRR has multiple SRX parents. Only metadata was captured; the source inventory contains 3,915 files (3,153,858,781 bytes) under the stable external evidence root and has SHA-256 `430d9342afe3837f133797644a2fa0b6eaaa178a51dcbd3692f86bfdb3c252b8`. No reads or sequence files were acquired.

The high `UNRESOLVED` counts reflect conservative positive-evidence requirements. In particular, an unqualified `mRNA` description does not prove library preparation. The correction review records 1,627 transcriptome `TARGET→UNRESOLVED` changes for that scope rule, one `UNRESOLVED→NON_TARGET` RIP-Seq correction, and two `UNRESOLVED→NON_TARGET` ChIP-seq corrections. No GSE was removed or forced into a binary label.

## Independent review and verification

The separate verifier rechecked all 1,000 Stage A selected raw sources, independently reparsed all 1,000 current GEO Family SOFT files, rebuilt all 39,560 roster rows and 37,678 relation observations, checked 1,884 saved NCBI/ENA response batches, reconstructed the GSE/GSM/SRX/unit projections, and validated 308,363 evidence clauses against exact raw source hashes and rows. Result: **PASS**.

The frozen random and targeted science audit reviewed 114 GSE rows and 294 unit rows, with zero axis disagreements. It covered multi-SRX GSMs, mixed-assay GSEs, long-read, cell/nucleus/spatial, special/limited assays, source asymmetry, and GSM-only memberships. No qualified relationship conflict, target-with-sibling category, or roster discrepancy case existed in this cohort. This is an independent implementation and sampled evidence review; it is not designated Owner acceptance or a claim about product performance.

## Reproduce and check

The raw official evidence remains at `~/sop-work/SOP-GEO-002/v1.6.2-reference/official/`; the selected Stage A raw sources remain at `~/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/candidate_family_sources_20261009T025256Z/`. The source inventory is persisted both beside the external corpus and in this package. Verify its byte identities with:

```sh
python validation/stage_b_reference/check_source_inventory.py \
  --root ~/sop-work/SOP-GEO-002/v1.6.2-reference/official \
  --inventory validation/stage_b_reference/reference/source_inventory.tsv \
  --verify
```

The builder reproduced its 10 reference tables plus `build_summary.json` byte-for-byte in a second run. The packager then compressed only the 165 MB evidence table using deterministic gzip (level 9, mtime 0, no filename header); the verifier checks the uncompressed SHA against the builder summary. Rebuild using the frozen cohort, contract, Stage A source manifest, parsed GEO evidence, and reconciled archive metadata:

```sh
python validation/stage_b_reference/build_reference.py \
  --repo-root . \
  --cohort validation/stage_a_cohort/candidate_cohort.tsv \
  --contract docs/scientific_contract.md \
  --stage-a-source-manifest ~/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/candidate_family_sources_20261009T025256Z/family_soft_source_manifest.tsv \
  --geo-parse-root ~/sop-work/SOP-GEO-002/v1.6.2-reference/official/20261009T135259Z/geo_parsed \
  --archive-reconciled-root ~/sop-work/SOP-GEO-002/v1.6.2-reference/official/20261009T141000Z/archive_metadata_reconciled \
  --archive-source-root ~/sop-work/SOP-GEO-002/v1.6.2-reference/official/20261009T141000Z/archive_metadata \
  --output validation/stage_b_reference/build_repro
```

Package those builder outputs with the source identity and inventory:

```sh
python validation/stage_b_reference/package_reference.py \
  --build-output validation/stage_b_reference/build_repro \
  --support-dir validation/stage_b_reference/reference \
  --output validation/stage_b_reference/package_repro
```

The package manifest should have the Reference SHA-256 above. Run the independent verifier against `reference/` with the accepted cohort and the raw Stage A, GEO, and archive source roots:

```sh
python validation/stage_b_reference/verify_reference.py \
  --cohort validation/stage_a_cohort/candidate_cohort.tsv \
  --stage-a-source-root ~/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/candidate_family_sources_20261009T025256Z \
  --geo-source-root ~/sop-work/SOP-GEO-002/v1.6.2-reference/official/20261009T135259Z/geo_family_soft \
  --archive-source-root ~/sop-work/SOP-GEO-002/v1.6.2-reference/official/20261009T141000Z/archive_metadata \
  --reference validation/stage_b_reference/reference \
  --output validation/stage_b_reference/verification
```

The saved verification outputs identify their exact source hashes.

## Acceptance boundary and remaining limitations

The reference remains a candidate until the designated Owner accepts this exact Reference SHA-256. Missing accession/run records and sparse method descriptions remain visibly unresolved. This work does not run or evaluate GEO-002 product eligibility, establish product performance, change v1.6.1, or authorize Stage C. The next action is Owner review of the candidate reference identity and its unresolved evidence cases.
