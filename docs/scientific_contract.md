# SOP-GEO-002 v1.2.0 Scientific Contract

This document carries forward the frozen scientific and data-product contract
from the historical v1.1.0 product into v1.2.0. Formal v1.0.0 is the
historical release baseline. The v0.2 population/identity, v0.3
acquisition/completeness, v0.4 producer-readiness, v0.5 snapshot, v0.6
recovery, v0.7 routine interaction, and v1.0 product contracts remain frozen.
The v1.2.0 scale, runtime, and dependency-declaration changes do not redefine
eligibility, identity, expected artifacts, completeness, or publication
semantics.

## Population and eligibility

1. Input is exactly one GSE accession. GEO family SOFT establishes the complete GSM roster before any selection. Every roster GSM receives retained preliminary biological evidence and one of `ELIGIBLE`, `NOT_ELIGIBLE`, or `REVIEW_REQUIRED`.
2. GEO remains authoritative for GSM biological/sample semantics: bulk context, RNA-seq context, conventional transcript coverage, and source sample metadata. SRA/ENA metadata cannot override unresolved GSM biology.
3. Final GSM eligibility combines the preliminary GSM assessment with every observed relevant SRX:
   - biological `NOT_ELIGIBLE` remains not selectable;
   - at least one `IN_SCOPE` SRX with all other SRXs clearly `OUT_OF_SCOPE` leaves the GSM `ELIGIBLE`;
   - any relevant `UNRESOLVED` SRX makes the GSM `REVIEW_REQUIRED`;
   - all observed SRXs `OUT_OF_SCOPE` makes the GSM `NOT_ELIGIBLE`;
   - no observed SRX does not itself make an otherwise biologically eligible GSM ineligible.
4. Selection authority is GSM only. The final eligible GSM set is shown after identity/scope resolution. `All`/`A` means exactly that set; a subset must contain only uppercase final eligible GSM accessions separated by ASCII spaces; `Quit`/`Q` does not enter acquisition. Invalid input is rejected without a partial `gsm_selection.tsv`.
5. `gsm_selection.tsv` is the single canonical selection record. It contains GSE, selected GSM, `ALL`/`SUBSET`, and UTC time only. Selected GSMs remain the v0.2 denominator even when they have no SRX, no SRR, no public file facts, or later acquisition failure.

## Identity and technical scope

The hierarchy is always:

```text
GSE → GSM → SRX → SRR → FASTQ
```

GSM is biological, SRX is experiment/library identity, SRR is run identity, and FASTQ is a delivered physical object. No lane, replicate, rerun, mate, or other identity is inferred. One GSM → multiple SRX and one SRX → multiple SRR are valid.

Every observed relevant SRX has exactly one technical scope disposition: `IN_SCOPE`, `OUT_OF_SCOPE`, or `UNRESOLVED`. SRA/ENA technical evidence preserves raw values and provenance. Qualified positive conventional short-read bulk RNA-seq facts support `IN_SCOPE`; explicit different assay/technology facts support `OUT_OF_SCOPE`; missing, ambiguous, or contradictory facts are `UNRESOLVED`. SE/PE, instrument, read length, and supported library-prep heterogeneity do not require equality.

GEO supplies the complete roster and GSM semantics. SRA supplies SRX identity and SRX → SRR relationships. ENA supplies qualified accession cross-checks, technical/file facts, and availability facts. fetchngs resolves execution metadata only and cannot expand the expected set.

## Source proof, asymmetry, and conflict

Identity resolution is relationship-level. One qualified positive proof confirms a relationship. A missing or successful-empty cross-check source is an absence/asymmetry observation, not a conflict. A bounded retry failure is recorded as `TEMPORARY_UNAVAILABLE`; permanent not-found, restricted, and withdrawn responses retain their distinct evidence. Other sufficient positive proof may allow continuation; without sufficient proof the relationship remains unresolved.

True conflict is fail-closed and requires contradictory qualified positive assertions, such as one SRR with incompatible SRX parents, one SRX with incompatible GSM parents, or incompatible qualified values for the same technical fact. A source asserting an additional edge that another source does not report is not automatically conflict.

`identity_edges.tsv` stores positive relationship assertions only. `identity_evidence.tsv` stores positive, absent/asymmetric, and temporary-unavailable observations. `identity_nodes.tsv`, the manifest, and summaries are derived projections.

## Supplementary candidate awareness

GEO SOFT series/sample supplementary-file fields are scanned case-insensitively for direct `.fastq`, `.fq`, `.fastq.gz`, and `.fq.gz` candidates. Container names such as `.tar` or `.zip` do not imply FASTQ contents. `supplementary_candidates.tsv` retains original field/value, optional GSM association, recognized kind, directly observable compression, `UNKNOWN` size/checksum when not stated by the source, UTC observation, and `DISCOVERY_ONLY` disposition.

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
