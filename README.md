# SOP-GEO-002

SOP-GEO-002 accepts one GSE accession and builds an auditable biological GSM population, per-SRX technical scope, and frozen GSE → GSM → SRX → SRR identity set. Its optional acquisition path consumes only the selected GSMs' confirmed, in-scope SRR descendants.

## Development status

The current development version is `0.2.0` on `dev/v0.2.0`. This stage adds complete-roster-first population selection, final GSM aggregation from per-SRX scope, multi-SRX identity preservation, relationship-level source asymmetry, true-positive conflict handling, and discovery-only supplementary FASTQ candidate records. It does not authorize a formal release.

The accepted reference platform and v0.1 delivery controls remain in force: pinned nf-core/fetchngs and Nextflow, exact approved/execution-resolved/delivered SRR protection, checksum and mate reconciliation, atomic no-clobber publication, and complete-delivery-only `SUCCESS` for an authorized delivery.

## Scientific workflow

```text
single GSE
→ complete GEO GSM roster
→ preliminary GSM biological assessment for every GSM
→ metadata-only SRX/SRR identity and technical-scope resolution
→ final GSM eligibility
→ explicit ALL / GSM subset / Q selection
→ frozen selected GSM denominator
→ complete confirmed in-scope descendants for selected GSMs
→ optional existing acquisition path
```

Biological selection authority is always GSM. SRX, SRR, FASTQ, titles, rows, filenames, and inferred lanes or replicates cannot be selected. One GSM may have multiple SRXs and one SRX may have multiple SRRs; supported technical heterogeneity does not require attribute equality.

`REVIEW_REQUIRED` GSMs remain in the complete population records. They prevent selecting that GSM, but do not block an explicit subset of final `ELIGIBLE` GSMs. A selected GSM with no observed SRX or no approved SRR remains in the selected denominator; v0.3 delivery completeness is not reported here.

## User entry

```bash
Rscript SOP_GEO_002_v0.2.0.R \
  --gse GSE148465 \
  --outdir <explicit-empty-output-directory>
```

After final eligibility, the entry displays the final `ELIGIBLE` GSM accessions and accepts `ALL`, a whitespace- or comma-separated GSM subset, or `Q`/`QUIT`. Invalid accessions and non-GSM identifiers are rejected without writing a partial selection record.

## Canonical records

The output retains the complete roster, all GSM biological evidence, final eligibility, identity edges, source observations, technical scope, and selected denominator. The single selection authority is `gsm_selection.tsv`; `identity_edges.tsv` contains positive assertions only, while `identity_evidence.tsv` records positive, absent/asymmetric, and temporary-unavailable source observations.

`approved_srrs.txt` is limited to selected, confirmed, in-scope SRR descendants. `supplementary_candidates.tsv` records directly recognized `.fastq`, `.fq`, and directly compressed variants from GEO SOFT fields with `DISCOVERY_ONLY` disposition. Candidates are never downloaded, inferred into identity, used as fallback, or added to any approved/expected set.

## Boundaries

This stage does not acquire FASTQ during metadata validation, implement v0.3 delivery completeness, create partial/BRS/snapshot semantics, build an installer, add CI, or implement downstream analysis. Formal release, push, merge, tag, and release publication remain outside this development contract.

See [the scientific contract](docs/scientific_contract.md), [architecture decisions](docs/architecture_decisions.md), [GEO discovery](docs/geo_discovery.md), [identity resolution](docs/identity_resolution.md), and [download/delivery](docs/download_delivery.md).
