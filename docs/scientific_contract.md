# SOP-GEO-002 scientific contract: Stage A development

The installed Formal v1.2.0 contract and historical evidence remain identified
by their accepted source/release identities. This development contract implements
issue #11 and the 2026-09-18 conversation PDF and inheritance addendum; it is not
release or acceptance evidence. Stage A replaces the old GEO-only biological
judgment and preliminary-result lock-in. Acquisition formats, exact approved
sets, artifact integrity, completeness and recovery responsibilities remain in
force. Stages B–D, version assignment and Formal modification are not authorized
by this Stage.

## Population and eligibility

1. Input is exactly one GSE accession. GEO family SOFT establishes the complete GSM roster before any selection. Every roster GSM receives retained preliminary biological evidence and one of `ELIGIBLE`, `NOT_ELIGIBLE`, or `REVIEW_REQUIRED`.
2. Scientific eligibility requires independent positive evidence for the current
   member/library on all three axes: `bulk` observation, conventional broad RNA
   transcriptome task, and `short` read technology. Tissue, cell-line, total RNA,
   FACS, RNA-Seq/TRANSCRIPTOMIC enums, brands, generic cDNA or absence of exclusion
   words cannot fill missing proof. Explicit non-target evidence remains an
   exclusion when another axis is unknown; genuine same-object conflict and
   specific missing evidence remain traceable.
3. Assign methods to the current library before interpreting the axes. Current
   title, source, characteristics, method/role and exact official experiment
   declarations distinguish common preparation, current branches, siblings and
   unassigned methods. Conditional/numeric/name/platform branches, joint headers
   and postfix qualifiers cannot spread sibling positive or exclusion evidence.
   Normalized matching retains original source text and provenance. Cross-field
   construction requires the same library; generic titles and copied mirrors
   cannot erase relevant methods or create independent votes.
   - Population handling/extraction or population-to-RNA/library provenance can
     establish bulk. Actual single-cell/nucleus/oocyte partitioning, GEM, cell
     identities, current sorting count of one or spatial measurement remains
     cell/spatial; suspension, low input, ordinary sample barcodes and UMI alone
     do not establish that exclusion. Pseudobulk retains its cell origin.
   - Ordinary poly(A)/mRNA, rRNA depletion/RNase H, adapters, cleanup beads,
     artificial cDNA circularization/nanoballs and library qPCR are compatible
     processes. Extraction-kit miRNA wording is not small-RNA measurement.
   - Actual end tags, small/ribosome/nascent RNA, limited panels/amplification,
     receptor/CAR/HLA libraries, native circRNA/RNase R, protein/antibody/RBP,
     nucleic-acid probe, affinity/proximity, chemical/enzymatic/structure and
     synthetic/reporter measurements retain their specific non-target reasons.
     Ordinary downstream preparation cannot cancel upstream selection. IgG and
     negative probes may still undergo capture. Ordinary Input needs its own RNA
     retention/preparation and conventional library proof; its name or absence
     of antibody cannot confer eligibility. GEX/VDJ/ADT/HTO and combined objects
     keep current task and cell identity separately.
   - Current instrument/read context identifies short/long; arrays/imaging and
     reagent suppliers cannot substitute for sequencing. Recognition never
     expands acquisition support.
   - Precisely linked SRA/ENA experiment facts enter this same evaluation before
     final selection, including when the preliminary label is determinate.
     GEO-only missing or erroneous labels are re-evaluated from permitted
     official facts. Papers/external protocols remain leads, not runtime judges.
   - A qualified target library can remain selectable with an independently
     unresolved or non-target sibling; only qualified in-scope descendants can
     enter approval. A conflict affecting selected identity remains withheld.
     No observed experiment/run does not erase established scientific eligibility.
4. Selection authority is GSM only. The final eligible GSM set is shown after identity/scope resolution. `All`/`A` means exactly that set; a subset must contain only uppercase final eligible GSM accessions separated by ASCII spaces; `Quit`/`Q` does not enter acquisition. Invalid input is rejected without a partial `gsm_selection.tsv`.
5. `gsm_selection.tsv` is the single canonical selection record. It contains GSE, selected GSM, `ALL`/`SUBSET`, and UTC time only. Selected GSMs remain the v0.2 denominator even when they have no SRX, no SRR, no public file facts, or later acquisition failure.

## Identity and technical scope

The hierarchy is always:

```text
GSE → GSM → SRX → SRR → FASTQ
```

The retained level names SRX/SRR cover SRX/ERX/DRX experiments and SRR/ERR/DRR runs. GSM is the member identity; an experiment is not automatically a physical library or biological replicate, and FASTQ is a delivered physical object. No lane, replicate, rerun, mate, or other identity is inferred. One GSM → multiple SRX and one SRX → multiple SRR are valid.

Every observed relevant SRX has exactly one technical scope disposition: `IN_SCOPE`, `OUT_OF_SCOPE`, or `UNRESOLVED`. SRA/ENA technical evidence preserves raw values and provenance. Qualified positive conventional short-read bulk RNA-seq facts support `IN_SCOPE`; explicit different assay/technology facts support `OUT_OF_SCOPE`; missing, ambiguous, or contradictory facts are `UNRESOLVED`. SE/PE, instrument, read length, and supported library-prep heterogeneity do not require equality.

GEO supplies the original complete roster and current member declarations. SRA/ENA supply precisely linked experiment/library facts and experiment/run assertions. ENA portal file facts and XML library detail retain their distinct observations. BioSample provides material background and BioProject project context; neither shared identity nor similar names assign a GSM to a library. fetchngs resolves execution metadata only and cannot expand the expected set.

## Source proof, asymmetry, and conflict

Identity resolution is relationship-level. One qualified positive proof confirms a relationship. A missing or successful-empty cross-check source is an absence/asymmetry observation, not a conflict. A bounded retry failure is recorded as `TEMPORARY_UNAVAILABLE`; permanent not-found, restricted, and withdrawn responses retain their distinct evidence. Other sufficient positive proof may allow continuation; without sufficient proof the relationship remains unresolved.

True identity conflict is fail-closed and requires contradictory qualified positive assertions, such as one SRR with incompatible SRX parents or one SRX with incompatible GSM parents. Same-object scientific/technical contradictions remain scientific review reasons independently of relationship identity. A source asserting an additional edge that another source does not report is not automatically conflict.

`identity_edges.tsv` stores positive relationship assertions only. `identity_evidence.tsv` stores raw positive, absent/asymmetric, not-public, restricted/withdrawn, invalid/API-error and temporary-unavailable observations, plus explicitly `DERIVED` scoped scientific assessments and their source-attributed clauses. `identity_nodes.tsv`, the manifest, and summaries are derived projections.

## Supplementary candidate awareness

GEO SOFT series/sample `supplementary_file` and `supplementary_file_N` fields are scanned case-insensitively for direct `.fastq`, `.fq`, `.fastq.gz`, and `.fq.gz` candidates. Container names such as `.tar` or `.zip` do not imply FASTQ contents. `supplementary_candidates.tsv` retains original field/value, optional GSM association, recognized kind, directly observable compression, `UNKNOWN` size/checksum when not stated by the source, UTC observation, and `DISCOVERY_ONLY` disposition.

Candidates are never downloaded, used as fallback, used for eligibility, added to selected or approved sets, used to infer GSM/SRX/SRR or R1/R2, or used to patch missing descendants.

## Acquisition and completeness boundary

The optional acquisition path supports only public direct archive `.fastq.gz` through the pinned fetchngs FTP route. `expected_artifacts.tsv/.sha256` freezes one `SINGLE` object or `R1`+`R2` per approved SRR before acquisition. `artifact_reconciliation.tsv` retains every expected, missing, extra, and ambiguous object; `delivery_completeness.tsv` independently aggregates SRR, GSM, and GSE conclusions. Approved, fetchngs execution-resolved, preflight, and full-run SRR sets remain exact. A selected GSM with zero approved SRR remains recorded and can publish metadata-only `NONE` only with conclusive absence; it never fabricates execution input.

SRA conversion, orphan/technical reads, >2 files per SRR, supplementary fallback, filename identity inference, lane/replicate inference, multi-SRR merging, sequence/content QC, BRS, registries, generalized state/snapshot frameworks, batch orchestration, downstream analysis, and CI remain outside this product contract. v1.1 introduced the platform-independent product bundle, archive-driven upgrade, transactional rollback, manifest-controlled uninstall, host capability preflight, dynamic R package compatibility, maintenance checks, and static wrapper behavior; those historical changes did not alter the scientific or data-product contract.

## Bounded occurrence recovery

v0.6 adds `--resume` and the read-only `--doctor` product modes. Recovery consumes one validated unfinished occurrence from the existing formal-root candidates and its `workflow_manifest.tsv`; it does not rerun discovery, selection, identity resolution, or expected-artifact freezing. The occurrence manifest records the operation identity, frozen hashes, checkpoint stage, bounded three-attempt history, stable owned roots, and publication evidence. A malformed, mixed, ambiguous, accepted, or formally closed occurrence fails closed. Recovery is available only from the canonical home directory and remains a local operational facility, not a mutable history registry or generalized state engine.

## Producer metadata and readiness

v0.4 preserves explicit deposited organism/taxon, reference context, library, instrument, read-structure, preservation, barcode, adapter, and UMI facts without sequence inspection or scientific inference from filenames, kit names, platform conventions, or FASTQ content. Missing, unreported, source-failure, and positive-conflict observations remain distinct. Strandedness uses `FORWARD`, `REVERSE`, `UNSTRANDED`, `UNKNOWN`, or `CONFLICT`; `UNKNOWN` is not `UNSTRANDED`.

`library_metadata.tsv` contains one normalized row per selected GSM and confirmed in-scope SRX. `sample_readiness.tsv` contains one row per selected GSM and is the sole canonical authority for `BRS_READY`. Its fixed profile is `SOP_GEO_002_PRODUCER_READINESS_V0.4`; `BRS_READY` is only `YES` or `NO` with deterministic reasons. A selected GSM is `YES` only when its delivery completeness is `COMPLETE`, its organism/reference context is resolved, every in-scope SRX has supported analysis-read structure, all required analysis FASTQ roles are qualified, and any explicitly present molecular UMI is structurally resolved.

Exact assembly, strandedness, library-prep details, instrument, FFPE/preservation, read length, adapter context, and unreported UMI do not independently block readiness. Explicit unresolved molecular UMI, missing/conflicting organism context, unsupported analysis-read structure, and non-complete delivery do block readiness. `BRS_READY=NO` never changes eligibility, identity, delivery completeness, top-level acquisition status, or formal FASTQ publication. I1/I2 and technical/demultiplexing-only reads are recorded as context only and never enter `expected_artifacts.tsv`. v0.4 does not create `read_structure.tsv`, a BRS schema, or a formal BRS handoff.

## Archive snapshot lifecycle

v0.5 adds exactly two canonical records: `snapshot_identity.tsv`, one row for one newly accepted formal v0.5 snapshot, and `snapshot_comparison.tsv`, one deterministic current-observation-to-prior comparison. The selected GSM, identity, approved SRR, expected artifact, reconciliation, completeness, and readiness authorities remain the v0.2-v0.4 records named above. `configuration_snapshot.tsv` remains a runtime probe, not archive history.

The lifecycle compares current complete logical scope before acquisition. An unchanged accepted prior produces `SUCCESS` + `UNCHANGED` + `REUSED_EXISTING`, performs no acquisition, and publishes an observation-only result without a new snapshot identity. A pure supported superset may acquire only the new SRR delta; the full current approved and expected records remain complete, inherited artifacts are requalified without being copied or re-downloaded, and `artifact_reconciliation.tsv` records origin and source snapshot references. Removal, relationship mutation, changed remote content facts, positive withdrawal/suppression, ambiguous lineage, unresolved source facts, and unsupported additive scope stop for review. Legacy formal projects are read compatibly as `LEGACY_DERIVED` evidence and are never modified or backfilled.
For additive execution, `execution_input.csv` remains the complete logical input authority while `additive_execution_input.csv` and its `.sha256` retain the exact physical delta submitted to fetchngs. This operational evidence is referenced by the workflow projection and does not replace any approved, expected, reconciliation, completeness, or snapshot authority.
