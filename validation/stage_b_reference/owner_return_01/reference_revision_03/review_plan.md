# Reference revision 02 review plan

This review evaluates the corrected reference for the immutable Stage A cohort. It does not use GEO-002 product output, product eligibility logic, read acquisition, or downstream availability as scientific truth.

## Frozen identities and unit

- Accepted Stage A source commit: `c378bde599c0ecdd441f83ff8aa2c6c38b62bbe0`.
- Cohort: `validation/stage_a_cohort/candidate_cohort.tsv`, SHA-256 `0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`.
- Returned reference baseline: `validation/stage_b_reference/reference/manifest.sha256`, SHA-256 `82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158`.
- Scientific authority: v1.6.1 Current Formal `docs/scientific_contract.md`; evidence and branch interpretation follow the frozen Stage B method plus amendments 02, 03, 04, 05, and 06.
- Primary judgment unit: a current GEO Family SOFT `GSE→GSM` membership and each exact `GSM→SRX` edge. Where no qualified experiment edge exists, preserve a GSM-only unit. The direct official GSM relation is the sole SRX linkage used to attach SRA EXPERIMENT facts.

## Source and decision review

The builder evaluates all frozen cohort members from current official GEO Family SOFT, exact GEO relation observations, saved exact-query NCBI/ENA metadata, and the exact-accession SRA EXPERIMENT XML facts. The independent verifier separately reparses raw GEO, validates each exact SRX relation and SRA response/fact against its captured bytes, checks exact source-status coverage, reconstructs all GSE/GSM/SRX/unit projections, and re-evaluates sampled scientific axes from raw GEO, ENA, and SRA fields.

The scientific review includes:

- deterministic random samples of 30 units per A/B stratum and each revised `TARGET`, `NON_TARGET`, and `UNRESOLVED` state;
- deterministic samples from the existing targeted categories for multi-SRX GSMs, mixed-assay GSEs, special methods, long-read, cell/nucleus/spatial, GSM-only, relationship/source asymmetry, and roster integrity;
- up to 20 records per axis that remain `UNRESOLVED`, up to 20 records per axis newly resolved from the returned baseline, and up to 20 prior binary-label changes per axis;
- a mandatory, separately labeled exact regression review of `GSE193945` `GSM5823979` (Ribo-Seq) and `GSM5823994` (total RNA), whose shared protocol text must remain scoped to its experiment branch.
- review of all 1,923 candidate Series clauses found in the 1,000 current GEO records; `series_attribution_review.md` records the eligibility criteria, assigned full-roster case, and mixed-branch cases kept unassigned. The exact case scope and its member/relation/SRA/ENA anchors are carried in the packaged `common_series_scope.tsv`.
- independent audit of every unit receiving the common Series assignment, in addition to the frozen random and targeted samples.

Amendment 05 resolves an exact platform-context defect: an unqualified GEO instrument model that is literally identical to a platform-qualified exact-SRX SRA/ENA model inherits that context on the same exact unit only. The builder and independent reviewer use separate implementations, and targeted fixtures retain UNRESOLVED for a different model and for a conflicting long-read model.

Amendment 06 records the explicit `bulk <organ/tissue> transcriptomics` wording used for the GSE225266 full-roster observation assignment. It adds the bulk declaration only; the exact current member material, extraction, complete roster, unique SRX edges, and concordant exact archive evidence remain independently required.

Random selection uses the frozen audit seed `SOP-GEO-002-issue29-stage-b-audit-v1` and the unit identity hash in `verify_reference.py`; ties use accession identity. Targeted samples are independently labeled and do not replace the frozen random sample. Each reviewed unit records the prior and revised axis states, independent raw-source judgment, disagreement result, source hashes, and source-row anchors.

## Integrity and closure rules

The revision comparator must confirm exact identity equality of all unit, GSM, and GSE keys against the returned baseline, and record each axis, unit, GSM, and GSE projection change with prior/revised states and supporting evidence-clause identities. The verifier must bind the revised package to its manifest and the old package to its immutable SHA-256. All 1,000 GSEs remain in the reference regardless of missing sources or unresolved judgments.

The Owner's current acceptance gate remains 1,000/1,000 definitive GSE-level answers. If any GSE remains `UNRESOLVED`, the report must state that the original-cohort Stage B hard gate failed, quantify the gap by A/B and root cause, preserve the exact candidate identity, and stop without Stage C or an acceptance claim.
