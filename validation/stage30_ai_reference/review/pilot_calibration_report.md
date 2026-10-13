# Stage #30 pilot calibration report (pilot_01)

**Pilot plan:** `pilot_plan.json` (predeclared 10-GSE diverse set; created before review).
**Reviewer output:** `pilot_01.units.tsv` (1,271 units, SHA-256 `59c12663…`), `pilot_01.gse.tsv` (10 GSE, SHA-256 `986e0520…`).
**Orchestrator manual reference:** `orchestrator_check_57488_193945.manual.tsv` (43 units for GSE57488 + GSE193945, written from the raw dossiers before comparing).

## Results

- Aggregator validation: exact schema, complete coverage (every unit once), all evidence anchors resolvable, no projection mismatches, no duplicate conflicts — **0 issues**.
- Manual-overlap agreement: **43/43 units identical** on all three axes and unit state (GSE57488: 12 × TARGET; GSE193945: 15 × Ribo-seq NON_TARGET(rna) + 16 × total-RNA TARGET).
- Spot checks (orchestrator, from raw dossiers):
  - GSE196052: single-cell 10x members NON_TARGET(bulk), TCR/BCR receptor libraries NON_TARGET(rna), bulk cell-line libraries TARGET; mixed branch CONFIRMED — consistent with the contract.
  - GSE140841: KAPA Stranded RNA-Seq + RiboErase member declarations support TARGET despite all exact SRX being not-public — source limit correctly not treated as negative.
  - GSE17312: **14 units were too lenient.** The mRNA libraries declare "Library construction protocol: Direct RNA-seq method based on RNA 3' linker ligation, unpublished" (same in SRA DESIGN). An unpublished custom protocol whose measurement endpoint is not established is not positive evidence of an ordinary broad RNA transcriptome construction; these units are corrected to `axis_rna=UNRESOLVED`. The two dUTP strand-specific libraries (GSM916093/GSM916094, GSM-only) remain TARGET; GSE17312 stays TARGET via those units.
  - GSE74465 riboZ boundary: the 9 "riboZ RNA-Seq" units are accepted as TARGET (member title + Series listing riboZero-seq as a branch distinct from the separately labeled small-RNA branch), with the deposited `ncRNA-Seq`/`size fractionation` enum conflict recorded in the rationale. Accepted as a documented boundary call.
- Conventions verified: single-cell poly-A libraries TARGET on `axis_rna` with exclusion carried by `axis_bulk`; small-RNA (miRNA-Seq/size fractionation) NON_TARGET on `axis_rna`; long-read (Nanopore) NON_TARGET on `axis_tech` (GSE241772 all 54 units).

## Consequent protocol adjustments (applied before mass review; no scientific axis or state semantics changed)

1. Reviewer brief: unpublished/custom library-construction statements with an unclear measurement endpoint (e.g. "direct RNA-seq by RNA 3' linker ligation") do not establish `axis_rna`; the unit stays UNRESOLVED unless an ordinary broad RNA-seq construction is evident.
2. Reviewer brief: enum-vs-statement conflicts are recorded in the rationale; a member-level method statement naming an ordinary chemistry (e.g. Ribo-Zero) with a Series design that separates branches may support TARGET.
3. These are recorded as amendment 01 in `method_freeze.md`; the final reference is built from the mass batch review, not from the pilot files.

## Pilot disposition

Procedure, source sufficiency, schema, anchor discipline and output quality confirmed. Mass review proceeds with the updated brief (55 batches).
