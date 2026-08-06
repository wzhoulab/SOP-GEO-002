# SOP-GEO-002

SOP-GEO-002 accepts one GSE accession, identifies in-scope conventional short-read bulk RNA-seq objects, freezes a trustworthy GSE–GSM–SRX–SRR identity set, and uses a pinned nf-core/fetchngs and Nextflow workflow to download and deliver raw sequencing files.

## Status

The first vertical implementation is complete and validated with `GSE148465`: GEO discovery, eligibility, identity resolution, approved-set integrity, fetchngs expansion guarding, pinned download, SRR-level reconciliation, and minimal delivery manifests. Four unmodified FASTQ files were published after byte, MD5, SHA-256, and gzip checks. This is one bounded v0.1 validation, not a claim that the complete production environment or final schemas are frozen. The current version is `0.1.0-dev`.

The accepted Issue #4 controller enforces observed runtime/revision gates, typed `SUCCESS`/`STOPPED_FOR_REVIEW`/`FAILURE` exits, candidate and post-rename formal byte reconciliation, Linux atomic no-clobber publication/recovery, lossless root-relative physical-object evidence, and non-reusable stale outputs.

Phase II-A now has a branch-wise one-SRX-to-multiple-SRR topology contract, policy-neutral run/file-fact summaries, independent hash-verified ENA/fetchngs file-fact reconciliation, SE/PE acceptance fixtures, and a provenance-gated maintainer-only metadata validation boundary. Multiple complete approved GSM branches may coexist in one GSE; live download remains separately authorized.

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
- [Download and delivery](docs/download_delivery.md)
- [Phase II one-SRX-to-multiple-SRR validation](docs/phase_ii_multi_srr.md)
