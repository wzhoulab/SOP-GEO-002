# SOP-GEO-002

SOP-GEO-002 accepts one GSE accession, identifies in-scope conventional short-read bulk RNA-seq objects, freezes a trustworthy GSE–GSM–SRX–SRR identity set, and uses a pinned nf-core/fetchngs and Nextflow workflow to download and deliver raw sequencing files.

## Status

Project initiation, the scientific contract, toolchain validation, GEO metadata discovery, and the GSE–GSM–SRX–SRR identity graph are complete. The deterministic approved-SRR set has been validated with `GSE148465`; download and delivered-file reconciliation have not started. The current version is `0.1.0-dev`.

## Input and intended output

The only user input is a single GSE accession. The intended output is the in-scope raw short-read bulk RNA-seq files together with identity, provenance, parameters, versions, status, limitations, and machine-readable records.

This SOP does not perform trimming, quality control, alignment, quantification, differential analysis, splicing analysis, enrichment, plotting, or other downstream analysis. It is an independent SOP, not a mode of SOP-GEO-001.

## Core vertical path

```text
single GSE
→ complete GSM roster
→ minimal object-level eligibility
→ GSE–GSM–SRX–SRR identity graph
→ frozen approved accession set
→ fetchngs execution
→ delivered files
→ minimal manifests
```

## Documentation

- [Scientific contract](docs/scientific_contract.md)
- [Architecture decisions](docs/architecture_decisions.md)
- [Core implementation plan](docs/core_implementation_plan.md)
- [Toolchain probe](docs/toolchain_probe.md)
- [GEO metadata discovery](docs/geo_discovery.md)
- [Identity resolution](docs/identity_resolution.md)
