# SOP-GEO-002

SOP-GEO-002 accepts one GSE accession and builds an auditable biological GSM population, per-SRX technical scope, and frozen GSE → GSM → SRX → SRR identity set. Its optional acquisition path consumes only the selected GSMs' confirmed, in-scope SRR descendants.

## Development status

The current development version is `0.9.0` on `dev/v0.9.0`. This consolidation preserves the v0.2 population/identity, v0.3 acquisition/completeness, v0.4 producer-readiness, v0.5 snapshot authority, v0.6 bounded recovery/Doctor, v0.7 routine interaction, and v0.8 product lifecycle. It does not add scientific scope, change machine-record schemas, authorize SOP-BRS, create a formal release, or provide formal Mac ARM support.

The accepted reference platform and v0.2 scientific controls remain in force: pinned nf-core/fetchngs and Nextflow, exact approved/preflight/full-run SRR protection, remote MD5/byte/gzip reconciliation, atomic no-clobber publication, and a GSM denominator independent of delivery availability.

## Scientific workflow

```text
single GSE
→ complete GEO GSM roster
→ preliminary GSM biological assessment for every GSM
→ metadata-only SRX/SRR identity and technical-scope resolution
→ final GSM eligibility
→ explicit All / A / GSM subset / Q selection
→ frozen selected GSM denominator
→ complete confirmed in-scope descendants for selected GSMs
→ optional existing acquisition path
```

Biological selection authority is always GSM. SRX, SRR, FASTQ, titles, rows, filenames, and inferred lanes or replicates cannot be selected. One GSM may have multiple SRXs and one SRX may have multiple SRRs; supported technical heterogeneity does not require attribute equality.

`REVIEW_REQUIRED` GSMs remain in the complete population records. They prevent selecting that GSM, but do not block an explicit subset of final `ELIGIBLE` GSMs. A selected GSM with no observed SRX or no approved SRR remains in the selected denominator; delivery completeness is calculated separately from `delivery_completeness.tsv`.

## User entry

```bash
SOP-GEO-002 GSE148465
```

Install from the root of a validated v0.9 bundle with `./SOP-GEO-002 --install`. Installation explicitly provisions the pinned product-owned runtime. Routine use starts from the installed command from any working directory, derives the established `$HOME/Lab_Project/Public_GEO_RNAseq_FASTQ` project parent, and preserves the v0.7 selection and authorization interaction. `SOP-GEO-002 --help` and `--version` are static wrapper operations.

Lifecycle commands are `SOP-GEO-002 --upgrade`, `SOP-GEO-002 --upgrade --from /absolute/path/to/archive.tar.gz`, and `SOP-GEO-002 --uninstall`. Default upgrade discovery reads only the current directory; same-identity upgrades are no-ops and downgrades are rejected. A successful upgrade removes the old manifest-owned release after post-activation validation. Uninstall preserves `~/Lab_Project`, shared caches and host tools. There is no `--repair` or `--maintain` command. Mac ARM has candidate groundwork only and is not formally supported.

Every new FASTQ acquisition displays `Proceed [P]` or `Quit [Q]` after identity and metadata-only preflight facts are frozen. Quitting before `Proceed/P` removes the exact current invocation roots; after `Proceed/P`, the v0.6 occurrence checkpoint and bounded recovery evidence are retained. `--execute-download` is not a supported public routine argument; the installed wrapper supplies the existing routine path without changing its scientific or delivery authority.

## Canonical records

The output retains the complete roster, all GSM biological evidence, final eligibility, identity edges, source observations, technical scope, and selected denominator. The single selection authority is `gsm_selection.tsv`; `identity_edges.tsv` contains positive assertions only, while `identity_evidence.tsv` records positive, absent/asymmetric, and temporary-unavailable source observations.

`approved_srrs.txt` is limited to selected, confirmed, in-scope SRR descendants. `supplementary_candidates.tsv` records directly recognized `.fastq`, `.fq`, and directly compressed variants from GEO SOFT fields with `DISCOVERY_ONLY` disposition. Candidates are never downloaded, inferred into identity, used as fallback, or added to any approved/expected set.

For an authorized run, `expected_artifacts.tsv/.sha256` is the frozen pre-acquisition physical-object authority, `artifact_reconciliation.tsv` retains every expected and observed object with qualification dimensions, and `delivery_completeness.tsv` is the single hierarchical delivery-conclusion authority. `run_summary.tsv`, `artifact_inventory.tsv`, and README are projections of those records.

For selected GSMs, `library_metadata.tsv` is the canonical normalized SRX library/technical metadata record and `sample_readiness.tsv` is the only canonical producer-side `BRS_READY` record. `BRS_READY` remains limited to `YES`/`NO` with the fixed `SOP_GEO_002_PRODUCER_READINESS_V0.4` profile and deterministic reasons. It is independent of eligibility, identity, acquisition status, and delivery completeness; it is not SOP-BRS intake acceptance.

For v0.5, `snapshot_identity.tsv` is one row for one newly accepted formal snapshot and `snapshot_comparison.tsv` is the one current-observation-to-prior comparison record. Their schema is `0.5.0-dev`. The v0.6 `workflow_manifest.tsv` is an operational occurrence checkpoint projection only: it records frozen hashes, bounded attempts, owned roots, recoverable stages, and publication evidence; it does not replace any scientific, artifact, completeness, or snapshot authority. `--resume` is bounded to a uniquely validated unfinished occurrence, and `--doctor` reads recorded facts without network, subprocess, or writer activity. Legacy v0.1-v0.4 formal projects are read through a bounded compatibility reader and are never modified or given v0.6 records.

## Boundaries

The supported acquisition route is public direct archive `.fastq.gz` through fetchngs FTP. v0.3-v0.7 supports exactly one `SINGLE` object or exactly `R1`+`R2` for `PAIRED` per SRR. SRA conversion, orphan/technical reads, >2 objects, supplementary fallback, filename-based identity, sequence QC, multi-SRR merging, migration, registries, and generalized history/state frameworks remain out of scope. Formal release, push, merge, tag, and release publication remain outside this development contract.

Operational recovery remains available as `GSE<number> --resume`, `--resume`, `GSE<number> --doctor`, or `--doctor`, from the canonical Home directory. Resume reuses the frozen occurrence input and expected-artifact facts; it does not rediscover, reselect GSMs, or repeat `Proceed`. `--doctor` is read-only. Progress uses concise unnumbered `[STAGE]` messages, and the final result projects status, completeness, selected/complete/BRS-ready GSM counts, formal location, and bounded next-action information from canonical records.

See [the scientific contract](docs/scientific_contract.md), [architecture decisions](docs/architecture_decisions.md), [GEO discovery](docs/geo_discovery.md), [identity resolution](docs/identity_resolution.md), and [download/delivery](docs/download_delivery.md).
