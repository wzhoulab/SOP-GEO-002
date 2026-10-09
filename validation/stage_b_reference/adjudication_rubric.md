# Frozen Stage B three-axis adjudication rubric

**State:** frozen before generation of any Stage B scientific labels.  
**Frozen:** 2026-10-09T14:26:27Z.  
**Authority:** `docs/scientific_contract.md` at v1.6.1 and the two method freezes in this directory.  
**Population identity:** the Stage A accepted 1,000 GSE cohort at SHA-256 `0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36`.

## Adjudication unit and evidence scope

- The unit key is `(GSE,GSM,SRX)` for each unique current GEO Sample-relation edge. Repeated occurrences of the same exact edge remain in the evidence table and are linked to one adjudication unit. A current roster member with no qualified experiment edge receives one `(GSE,GSM,GSM_ONLY)` unit. No member or GSE is removed because an archive record is absent.
- A unit may use current GEO GSM fields attached to that exact GSM and ENA read-run rows whose `experiment_accession` exactly equals the unit SRX. NCBI accession-field search confirms exact accession presence/absence only. Batch UID order, ENA sample identifiers, BioSample/BioProject, and shared titles never establish a GSM edge.
- GEO series prose is admissible only when it names the current GSM and describes its current branch. For a GSM with multiple distinct SRXs, series prose must name the exact SRX as well. Unassigned Series text is retained as context but does not decide an axis.
- GSM-level biological material and extraction facts may be used for its explicitly linked SRX units when they describe the material actually entering those experiments. GSM-level library or technology methods are used for a one-SRX GSM, or when the source explicitly attributes that method to the exact SRX. When multiple SRX branches share a GSM and the method does not identify its branch, do not transfer it across siblings.
- Repeated ENA run rows for one SRX are one experiment-level method observation plus separate run identities. A/GEO and ENA disagreement about one exact experiment is recorded as a same-object contradiction where both assertions are qualified; absent cross-checks are source asymmetry.

## Axis rules

Each axis has exactly one of `TARGET`, `NON_TARGET`, or `UNRESOLVED`. A positive label needs its own positive evidence. `RNA-Seq`, `TRANSCRIPTOMIC`, tissue/cell-line words, a platform brand, paired/single layout, and absence of an exclusion word are never sufficient by themselves.

| Axis | `TARGET` requires | `NON_TARGET` requires | Otherwise |
| --- | --- | --- | --- |
| Observation | Explicit population-level preparation, such as a current GSM statement that the measured RNA was extracted from the whole/bulk tissue or a cultured cell population; or an explicit `bulk RNA`/`bulk population` assay declaration tied to this GSM/branch. The extraction/provenance text and material must belong to the same GSM and be compatible with the exact SRX. | Explicit cell-resolved or spatial measurement tied to the current GSM/branch: single-cell, single-nucleus, single-oocyte, cell partitioning/GEM, explicit cell barcodes/identities used for cell-resolved measurement, pseudobulk retaining single-cell origin, or a named spatial-transcriptomic/in-situ assay. | `UNRESOLVED`; generic tissue, cell line, suspension, low input, ordinary sample barcode, or UMI alone do not resolve observation. |
| Transcriptome task | A current exact RNA-sequencing task plus evidence of an ordinary broad RNA library: poly(A)/mRNA selection; explicitly prepared poly(A) RNA; or total RNA with explicit rRNA depletion/RNase H or an explicitly broad whole-transcriptome RNA library. The exact library branch must be attributable. | A scoped explicit unrelated task/material (for example genomic DNA/protein, ChIP-seq, ATAC-seq, WGS); or a contract-defined limited/special RNA assay such as small/miRNA, ribosome profiling, nascent RNA, CAGE/end-tag, amplicon/panel/targeted capture, receptor/VDJ, ADT/HTO, native circRNA/RNase-R, affinity/proximity, protein/RBP, chemical/enzymatic/structure-specific, synthetic, or reporter measurement. | `UNRESOLVED`; a kit name, cDNA selection, RNA-Seq/TRANSCRIPTOMIC enum, total RNA without its library preparation, or an unassigned special branch is insufficient. |
| Technology | Exact ENA `instrument_model` or explicit read statement identifies a short-read platform/mode. The positive model catalog is: Illumina Genome Analyzer/HiScan/HiSeq/MiSeq/MiniSeq/NextSeq/NovaSeq families; BGISEQ-500, DNBSEQ-*, MGISEQ-*; and Ion Torrent PGM/Proton/S5/Genexus. For GEO-only GSM_ONLY units, a direct current GSM instrument declaration may support the same catalog when no linked SRX is present. | Exact current instrument/read evidence identifies long-read (Oxford Nanopore/GridION/MinION, PacBio/Sequel/SMRT) or explicitly identifies non-sequencing imaging/array technology. | `UNRESOLVED`; Element AVITI, FASTASeq 300, AB SOLiD, unknown/blank models, generic sequencing, supplier names, and read layout alone are insufficient without exact read-mode evidence. If short- and long-read assertions apply to the same unit, record a conflict and leave the axis unresolved. |

The instrument catalog is intentionally conservative: ambiguous or hybrid systems are not assigned from a platform family alone. Known short-read vendor capabilities are interpretation aids; the decisive identity remains the current accession-specific ENA/GEO model and protocol. Explicit evidence that the current branch used a different mode overrides a generic model family only when it is scoped to that same branch; opposing qualified same-object declarations make the axis `UNRESOLVED`.

Official technical references used to define the conservative model catalog are [Illumina sequencing methods](https://www.illumina.com/techniques/sequencing.html), [MGI DNBSEQ platform specifications](https://mgi-tech.eu/sequencing-products), [BGI BGISEQ transcriptome overview](https://www.bgi.com/wp-content/uploads/sites/3/2018/05/Global-BGISEQ-Transcriptome-Service-Overview-2018-V1.0-2M.pdf), [Thermo Fisher Ion PGM supported read lengths](https://www.thermofisher.com/order/catalog/product/4480974/faqs), and [NCBI SRA format/platform notes](https://www.ncbi.nlm.nih.gov/sra/docs/submitformats/). The long-read instrument names follow the same NCBI platform documentation. Element AVITI, FASTASeq 300, and AB SOLiD are left unresolved because the accession-scoped records available here do not provide sufficient exact read-mode evidence under this rubric.

## Combining the axes and projecting answers

- Unit `TARGET` requires all three axes `TARGET` and a qualified identity edge (or complete direct GSM-only evidence for a `GSM_ONLY` unit).
- Unit `NON_TARGET` requires at least one explicit `NON_TARGET` axis and no unresolved same-object conflict affecting that exclusion. Missing evidence on other axes does not reverse a definitive scoped exclusion.
- Unit `UNRESOLVED` applies when a required positive axis is missing, the edge/scope is not qualified, or same-object evidence is materially contradictory.
- SRX technical scope is `IN_SCOPE` for three positive axes, `OUT_OF_SCOPE` for a qualified explicit exclusion, and `UNRESOLVED` otherwise.
- GSM membership state is `TARGET` if any unit is confirmed target; `NON_TARGET` only when it has units and every unit is non-target; otherwise `UNRESOLVED`. Retain all three unit counts.
- GSE state is `TARGET` if any GSM membership is confirmed target, retaining unresolved/incomplete flags; `NON_TARGET` only when its current declared/parsed roster is exact and all GSM memberships are adjudicated non-target; otherwise `UNRESOLVED`.
- A/B labels appear only as frozen descriptive cohort metadata and audit-sampling cells. They are never rule inputs, evidence, or predictions.

## Reproducible review rules

The builder records each decisive source clause with source system, accession scope, field, exact source row/line, byte SHA-256, and a rule code. A bare pattern hit is a review candidate, not a scientific fact: negated, quoted, historical, output-file-name, vendor-only, sibling, or unassigned mentions are not decisive. Where the text cannot be scoped without inference, keep the axis unresolved and retain the clue for audit.

The precommitted GSE/unit random selection and targeted categories in `method_freeze.md` are unchanged. The independent verifier is a separate implementation that reads raw official source bytes, checks source-row correspondence, reassesses sampled scientific clauses, and reconstructs all projections from units. Any human correction must record the former state, replacement state, exact cited evidence, rule reason, and regenerated reference identity.
