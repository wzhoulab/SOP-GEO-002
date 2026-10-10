# Stage B method amendment 04: common Series scope

**Status:** Frozen before the revision 02 common-Series adjudication.

**Boundary:** This amendment applies the Owner's Issue #29 direction for a common GEO Series clause to the already frozen v1.6.1 scientific axes. It does not change the definitions of bulk observation, conventional broad RNA transcriptome, short-read technology, TARGET, NON_TARGET, UNRESOLVED, the primary unit, or any cohort identity.

## Permitted source and unit

The only evidence source is the exact current GEO Family SOFT record for a frozen-cohort GSE. A common statement must be a current experimental or library-method statement in `Series_title` or `Series_overall_design`. Abstract-like `Series_summary` prose, background, results, file names, prior studies, and tool or product output are not assigned to members by this amendment.

The decision unit remains the exact current `GSE→GSM` membership and, when present, its exact official GEO `GSM→SRX` edge. An SRA or ENA fact can confirm the method of its precisely linked experiment; it cannot create or repair a GEO edge.

## Scope requirements

A statement without a literal GSM/SRX identifier may be assigned only when the review record establishes all of the following for the exact unit and axis:

1. The current GEO `Series_sample_id` roster exactly equals the unique parsed current Sample entities. No missing, duplicate, undeclared, or conflicting member is hidden by the assignment.
2. The statement's scope is exhaustive and deterministic. It either describes the full current roster, or a subset whose membership is explicitly and uniquely recoverable from direct current GSM declarations. Every assigned GSM and exact SRX is named in the scope record; index order, majority, filename, or inferred similarity cannot define the subset.
3. Direct GSM facts identify the relevant current specimen, library, or group for that member. The exact SRA EXPERIMENT package and available ENA run facts are reviewed for the same SRX. A multi-SRX GSM is not assigned a common clause without exact branch-level scope; sibling evidence does not cross branches.
4. The member and experiment facts are concordant with the statement for the axis being evaluated, and no competing current branch or same-unit method fact contradicts that scope. A GSE with mixed assays can use a clause only for a subset whose direct member and exact-experiment facts isolate that subset without ambiguity.
5. The statement contains a cue governed by the frozen rubric and adds evidence needed for that axis. It does not replace missing source facts outside its stated scope or override a more specific contradictory declaration.

If any requirement is absent, ambiguous, or contradicted, the statement remains unassigned and the affected judgment remains UNRESOLVED when the remaining exact evidence is insufficient. A direct same-unit positive/negative conflict remains UNRESOLVED under the frozen contract.

## Reproducibility and review

Every permitted assignment is recorded in the case-specific `common_series_scope.tsv` with the exact source field, line, source hash, clause identity, GSM/SRX identity, axis, membership basis, relevant member/experiment anchors, and review rationale. The builder validates each row against the raw current GEO text, exact roster, and exact relation set, then retains the common Series clause as source-linked evidence on that exact unit. The independent verifier reparses those same raw records and independently checks the assignment's scope and axis judgment.

The scope table is limited to decisions needed by this Issue #29 candidate. It is not a general Series-to-sample mapping rule or an alternative authority for GEO membership, SRA facts, or the scientific contract.

## Source-field interpretation notes

- For an exact SRA XML `PLATFORM/ILLUMINA/INSTRUMENT_MODEL` value, the `ILLUMINA` XML parent supplies the platform family when classifying a named model such as `NextSeq 550` or `HiSeq X Ten`. An exact ENA run row may supply the same context through its `instrument_platform=ILLUMINA` field. The retained source model value remains unchanged; a model alone does not acquire an Illumina parent when the same official record does not provide it.
- `poly-T oligo-attached magnetic beads` is ordinary poly(A)/mRNA selection. The match is limited to the explicit oligo-attached bead method; generic poly-T wording is not enough.
- A current extract-protocol statement that cells were sorted/isolated and RNA was extracted from a stated count greater than one is population-to-RNA evidence for that exact member/library. A count of one, an unstated count, or a count disconnected from the current extract remains insufficient for bulk observation.
- A named current GSM material and its RNA-extraction protocol may be combined only within that same GSM and exact unit. With multiple SRXs, the extraction method must be scoped to the exact SRX before it can be paired; an unassigned sibling protocol remains unused. Any cell-resolved or spatial evidence on the same unit retains the existing conflict behavior.
