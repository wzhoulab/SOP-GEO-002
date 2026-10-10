# Revision 03 scientific review record

## Review disposition

The independent raw-source review and deterministic reconstruction pass for the exact candidate package identified by `candidate/manifest.sha256`. The Issue #29 acceptance gate remains failed because 663 GSEs are legitimately `UNRESOLVED`. This is a review record, not Owner acceptance.

## Authority and scope

- The source cohort is unchanged from accepted Stage A commit `c378bde599c0ecdd441f83ff8aa2c6c38b62bbe0`; its SHA-256 is `0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`.
- Scientific interpretation follows SOP-GEO-002 v1.6.1 Current Formal, commit `5034c368bb4957985bf5916e94ad0b3eadc75c7b`, contract SHA-256 `49d58573d97ecc4455197e6bd604778a136ad43fcdb8e87dd309c836d9d76677`.
- Each GSM roster and exact GEO GSM→SRX edge is verified against current GEO Family SOFT. Exact SRA XML and ENA experiment/run facts are attached only to their accession relationships. The three scientific axes are reviewed independently: bulk observation, conventional broad RNA transcriptome task, and short-read technology.
- Missing/non-public exact archive facts, source disagreements, ambiguous branch attribution, and insufficient positive evidence remain visible and may yield `UNRESOLVED`. No GSE or member is removed to increase completion.

## Raw-source audit and projection checks

The verifier reparsed all 1,000 current GEO Family SOFT records and independently reconstructed all 39,560 GSE→GSM rows and 37,678 GEO relation observations. It verified 37,666 distinct GEO-linked SRX, 46,486 ENA SRR rows, all 1,884 captured archive response records, all 1,641 SRA request/response entries, and 348,938 normalized exact-SRX facts. It checked 503,001 decision-evidence clauses, 30,728 scoped-absence records, and all 39,576 adjudication units. The resulting GSE, GSM, SRX, and unit denominators and states exactly match the candidate.

The deterministic scientific audit reviewed 338 distinct random/targeted units, 104 GSE projections, and all 10 scoped common-Series assignments. It found zero disagreements after the verifier correction below. Targeted categories include mixed-assay GSEs, GSMs with multiple SRX, cell/nucleus/spatial methods, long reads, special/limited RNA assays, GSM-only records, unresolved axes, prior binary changes, source availability differences, and the mandatory ribosome/total-RNA sibling control GSE193945. No SRX has multiple GSM parents; no SRR has multiple SRX parents; current GEO roster discrepancies are zero.

The report [revision diff](revision_diff/revision_diff_summary.json) confirms the exact 1,000 GSE identities and 39,576 unit identities are preserved relative to the returned baseline. It records the changed unit and projection states with prior/revised evidence clause IDs and source hashes.

## Resolved review disagreements

The first full verifier run identified two observation-axis disagreements; both reference rows were `NON_TARGET`, while the independent verifier returned `UNRESOLVED`:

- `GSE283768 / GSM8697084 / SRX27158364`: the GEO Sample and exact SRA experiment identify the linked library as single-nucleus RNA-seq, and the member has one exact SRX edge. Other GEO protocol clauses describe separate cerebrum and cell-line branches. The verifier had retained those sibling branches as bulk-positive evidence.
- `GSE230647 / GSM7230462 / SRX20108953`: the exact GEO member and SRA experiment identify a 10x single-cell RNA-seq library, and the member has one exact SRX edge. Its shared methods text also describes a separate bulk RNA-seq branch. The verifier had treated that bulk clause as evidence for the single-cell experiment.

The raw evidence supports the candidate's `NON_TARGET` observation outcomes. The erroneous object was the verifier's branch filter: it did not allow direct GSM description/source cues to scope mixed protocol text for a unique linked SRX. The verifier now uses those cues only when the GSM has at most one linked SRX; with multiple sibling SRXs, member-level descriptions/source do not choose an exact experiment branch. The candidate labels and source evidence were unchanged. Eleven focused tests pass, including the single-SRX branch correction and a multi-SRX guard.

## Deterministic rebuild

The builder was executed twice from the frozen cohort, contract, Stage A source manifest, parsed GEO, reconciled ENA metadata, exact-SRX SRA facts/status, and frozen common-Series scope. All 13 uncompressed output SHA-256 values, input identities, source denominators, state counts, and build-summary SHA-256 values match exactly. The comparison is recorded in `reproducibility_summary.json`. The independent verifier separately rebuilds the source relationships and projections from raw GEO, archive, and SRA records. The candidate's 16 files pass its checksum manifest.

## Material unresolved conditions

Of 1,000 GSEs, 313 are `TARGET`, 24 are `NON_TARGET`, and 663 are `UNRESOLVED`. Unresolved-axis incidences among those GSEs are 365 observation, 563 transcriptome, and 24 technology; they overlap. Source-limit incidences are 14 GSEs with an exact SRA XML state of not-public/not-found, 16 with an ENA exact-query no-run response, and 22 with GSM-only members; these also overlap and are not standalone scientific reasons.

The main remaining limit is insufficient or conflicting member/library evidence for the frozen observation and transcriptome axes. Across all exact-SRX records, SRA returned 37,304 XML packages, 359 explicit not-public results, and 3 exact-accession absences; ENA returned no run rows for 395 exact experiment queries. These records remain in the denominators. The full unresolved GSE ledger records each retained label and reason without inferring labels from missing metadata or sibling similarity.

The reference therefore does not meet Issue #29's requirement for zero unresolved GSE projections. Owner disposition is required before any acceptance claim or separately scoped next work.
