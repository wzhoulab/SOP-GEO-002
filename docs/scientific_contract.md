# SOP-GEO-002 v1.7.0 scientific contract

This is the v1.7.0 contract: the accepted v1.6.0 contract
(v1.5.1 with the Stage A frozen G1–G5, R1–R3 and fetchngs 1.13 changes, accepted
under [issue #21](https://github.com/wzhoulab/SOP-GEO-002/issues/21), qualified
by Stage C, and released through
[issue #23](https://github.com/wzhoulab/SOP-GEO-002/issues/23)) carried forward
unchanged. v1.6.1, closed out under
[issue #26](https://github.com/wzhoulab/SOP-GEO-002/issues/26) from the accepted
[issue #25](https://github.com/wzhoulab/SOP-GEO-002/issues/25) Stage, was a
contract-preserving patch: implementation-defect corrections and the accepted
1,000-GSE validation evidence only. v1.6.2, closed out under
[issue #32](https://github.com/wzhoulab/SOP-GEO-002/issues/32) from the accepted
second-round [issue #30](https://github.com/wzhoulab/SOP-GEO-002/issues/30)
reference/cohort and [issue #31](https://github.com/wzhoulab/SOP-GEO-002/issues/31)
installed-product stress test, was an evidence, documentation and
version/packaging closeout with **no scientific change**. v1.7.0 carries the
owner-accepted Stage E [issue #39](https://github.com/wzhoulab/SOP-GEO-002/issues/39)
and Stage F [issue #40](https://github.com/wzhoulab/SOP-GEO-002/issues/40)
current-member implementation repairs under this same contract; no scientific
rule, admission axis, population, identity authority, expected-artifact
semantics or supported acquisition route is altered by Stage G.
It replaces GEO-only preliminary-result lock-in with scoped member/library
judgments and precisely linked official supplementation before selection, and
adds the producer BRS-001 handoff with conditional UMI/strand interpretation.
Acquisition formats, exact approved sets, artifact integrity, completeness and
recovery responsibilities remain in force. Historical releases and results
retain their original contracts and identities; upgrading does not reanalyze
them. The v1.5.0 release authorization and evidence are recorded in
[issue #15](https://github.com/wzhoulab/SOP-GEO-002/issues/15); the v1.5.1 patch
release is recorded in
[issue #18](https://github.com/wzhoulab/SOP-GEO-002/issues/18).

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

The product includes `--resume` and the read-only `--doctor` modes, introduced in v0.6. Recovery consumes one validated unfinished occurrence from the existing formal-root candidates and its `workflow_manifest.tsv`; it does not rerun discovery, selection, identity resolution, or expected-artifact freezing. The occurrence manifest records the operation identity, frozen hashes, checkpoint stage, bounded three-attempt history, stable owned roots, and publication evidence. A malformed, mixed, ambiguous, accepted, or formally closed occurrence fails closed. Recovery is available only from the canonical home directory and remains a local operational facility, not a mutable history registry or generalized state engine.

## v1.6.0 execution projection (carried into v1.6.1)

The controlled fetchngs projection is 1.13.0 at commit `955c892d80927cee633765e6e390f9cc6b7235c9`. The accepted direct `.fastq.gz` FTP route, approved/expected sets, reconciliation, completeness, fail-closed recovery and additive delta-only acquisition are unchanged; upstream 1.13 capabilities outside that route (for example `fastq-dl` or alternate input classes) are not adopted. The upstream `max_memory` parameter no longer exists, so the accepted 12 GB task memory ceiling is held by the product-owned Nextflow `process.resourceLimits` configuration. A successful accepted formal close removes exactly the current invocation's promoted `.GSE.work.<invocation_id>` root after formal records and inventory complete, while failed, stopped, review, publication-failed and resumable occurrences retain their work state. Routine acquisition shows one in-place FASTQ byte-progress line; its byte numerator and `Downloaded: n/N` counter are display facts only and never replace qualification, reconciliation or acceptance.

## Producer metadata and readiness

The metadata layer, introduced in v0.4, preserves explicit deposited organism/taxon, reference context, library, instrument, read-structure, preservation, barcode, adapter, and UMI facts without sequence inspection or scientific inference from filenames, kit names, platform conventions, or FASTQ content. Missing, unreported, source-failure, and positive-conflict observations remain distinct. Precisely linked current-library SRA/ENA adapter and sample-index facts populate the same `adapter_context` and `sample_index_context` as GEO declarations, keeping every real source reference; v1.6.0 adds no delivered-FASTQ processing-history schema because the bounded real-source evidence did not justify one, and author-analysis tool mentions do not declare archive processing. Declared extraction, method, strand and UMI statements are read from text scoped to the current GSM/experiment/library through the same branch resolution used for eligibility, so a shared protocol does not lend a sibling branch's declaration; the archive `library_selection` enum is preserved while the independently supported method and RNA selection are promoted into `library_prep_text` and `rna_selection_context`. Strandedness uses `FORWARD`, `REVERSE`, `UNSTRANDED`, `UNKNOWN`, or `CONFLICT`; `UNKNOWN` is not `UNSTRANDED`. A single/double-stranded synthesis state is not library direction; an unselected either/or directional-versus-non-directional workflow stays unresolved rather than two asserted declarations; a stranded-use declaration without an explicit forward/reverse convention stays `UNKNOWN` and is compatible with one explicit orientation; an explicit current-library declaration that read 1 (the analysis read) is sense or antisense to the original RNA/transcript assigns `FORWARD`/`REVERSE`, while bare FR/RF, generic kit/directional wording, dUTP/UDG process alone, single/double-stranded cDNA wording, unselected either/or protocols, read-2-only direction, plural-read statements and direction wording without an RNA/transcript object stay `UNKNOWN`; and opposing current-library declarations retain both sources as `CONFLICT`. Molecular UMI uses `NOT_REPORTED`, `ABSENT`, `PRESENT_RESOLVED`, `PRESENT_UNRESOLVED`, or `CONFLICT`; presence and structure are kept distinct and merged by meaning so differing explicit-absence wordings agree, only a present/absent opposition is `CONFLICT`, structure assertions are bound to the clause that actually describes the UMI, incompatible structure assertions stay `CONFLICT` whether they appear in one field or several, a structure is `PRESENT_RESOLVED` only when every present component is fully interpretable from the declaration itself — an inline component needs read, boundary (`start`/`end`) and length, a read-name component needs the delivered read-name representation with a stated name boundary and length, and an index-read design alone never resolves the delivered data — and otherwise stays `PRESENT_UNRESOLVED`; resolved components are reported in the bounded `molecular_umi_structure` field, simultaneous R1/R2 components are composition rather than conflict, and only same-component contradictions stay `CONFLICT`. An explicitly unknown length still asserts presence, an explicit presence-unknown does not manufacture presence, an unknown declaration does not erase an explicit absence, explicit absence such as `UMI: not used` is not `NOT_REPORTED`, and an analysis-only statement such as `no UMI-based deduplication` does not declare library absence. A clear deposited UMI statement without a leading key (for example a read/length protocol sentence) is retained with its source. Evidence references name the actual retained source record (GEO `metadata_evidence.tsv` or the SRA/ENA record), including for GEO-only, SRA/ENA-only and mixed-source assertions, and identical wording deposited in several records keeps every real origin.

`library_metadata.tsv` contains one normalized row per selected GSM and confirmed in-scope SRX. `sample_readiness.tsv` contains one row per selected GSM and is the sole canonical authority for `BRS_READY`. Its fixed profile is `SOP_GEO_002_PRODUCER_READINESS_V0.4`; `BRS_READY` is only `YES` or `NO` with deterministic reasons. A selected GSM is `YES` only when its delivery completeness is `COMPLETE`, its organism/reference context is resolved, every in-scope SRX has supported analysis-read structure, and all required analysis FASTQ roles are qualified.

Exact assembly, strandedness, library-prep details, instrument, FFPE/preservation, read length, adapter context, unreported UMI, and a present-but-structurally-unresolved UMI do not independently block readiness. A `BRS_READY=NO` remains a producer conclusion: missing/conflicting organism context, unsupported analysis-read structure, and non-complete delivery do block readiness; a present-but-unresolved or conflicting UMI is carried in `molecular_umi_context_status` as a per-unit limitation that BRS verifies on the actual FASTQs and is not a universal start-up rejection; a resolved UMI structure is carried in `molecular_umi_structure`. `BRS_READY=NO` never changes eligibility, identity, delivery completeness, top-level acquisition status, or formal FASTQ publication. I1/I2 and technical/demultiplexing-only reads are recorded as context only and never enter `expected_artifacts.tsv`.

## BRS-001 handoff

At publication, GEO-002 automatically writes `02_fastq/BRS001_handoff.tsv` alongside the delivered, integrity-checked short-read FASTQs of a run that has at least one complete physical unit. One row is one complete physical sequencing unit: one FASTQ for SE, one explicitly corresponding R1/R2 pair for PE. A row is not automatically one GSM, one biological replicate, one SRX or one SRR. The four frozen identifiers are `unit_id` (unique in the delivery), `sample_id` (the actual GSM for GEO data), `source_experiment` (the explicitly linked SRX/ERX/DRX) and `source_run` (the actual SRR/ERR/DRR origin(s), preserving all origins of a real merge). The table also carries organism and known mixed-background context, the declared assay/library selection, the actual SE/PE layout, and `fastq_1`/`fastq_2` relative to the handoff file's own directory. Only complete, delivered, checked units become rows; a withheld or incomplete mate is never recast as SE or as a usable pair and no physical FASTQ is duplicated across rows. The handoff is projected from the published facts, so its rows, the artifact inventory and the run report agree; a failed or partial candidate never carries a handoff its own files cannot support. Withheld and incomplete selected scope remains in `delivery_completeness.tsv`, `sample_readiness.tsv` and the Run README. The field guide and examples are in `docs/brs_handoff.md`.

## Archive snapshot lifecycle

v0.5 adds exactly two canonical records: `snapshot_identity.tsv`, one row for one newly accepted formal v0.5 snapshot, and `snapshot_comparison.tsv`, one deterministic current-observation-to-prior comparison. The selected GSM, identity, approved SRR, expected artifact, reconciliation, completeness, and readiness authorities remain the v0.2-v0.4 records named above. `configuration_snapshot.tsv` remains a runtime probe, not archive history.

The lifecycle compares current complete logical scope before acquisition. An unchanged accepted prior produces `SUCCESS` + `UNCHANGED` + `REUSED_EXISTING`, performs no acquisition, and publishes an observation-only result without a new snapshot identity. A pure supported superset may acquire only the new SRR delta; the full current approved and expected records remain complete. Inherited artifacts are not re-downloaded: they are requalified against the accepted source snapshot, the qualified FASTQs are copied into the new candidate so every newly accepted delivery physically contains every unit its handoff names, and the new copies are re-qualified in their new physical location before publication. `artifact_reconciliation.tsv` records the `INHERITED_SNAPSHOT` origin with the original source snapshot and source artifact references, distinct from the current acquisition. Removal, relationship mutation, changed remote content facts, positive withdrawal/suppression, ambiguous lineage, unresolved source facts, and unsupported additive scope stop for review. Legacy formal projects are read compatibly as `LEGACY_DERIVED` evidence and are never modified or backfilled.
For additive execution, `execution_input.csv` remains the complete logical input authority while `additive_execution_input.csv` and its `.sha256` retain the exact physical delta submitted to fetchngs. This operational evidence is referenced by the workflow projection and does not replace any approved, expected, reconciliation, completeness, or snapshot authority.
