# SOP-GEO-002

SOP-GEO-002 accepts one GSE accession, identifies in-scope conventional short-read bulk RNA-seq objects, freezes a trustworthy GSE–GSM–SRX–SRR identity set, and uses a pinned nf-core/fetchngs and Nextflow workflow to download and deliver raw sequencing files.

## Status

The first vertical implementation is complete and validated with `GSE148465`: GEO discovery, eligibility, identity resolution, approved-set integrity, fetchngs expansion guarding, pinned download, SRR-level reconciliation, and minimal delivery manifests. Four unmodified FASTQ files were published after byte, MD5, SHA-256, and gzip checks. This is one bounded v0.1 validation, not a claim that every supported topology has broad real-world validation. The product version is `0.1.0`; the frozen `schema_version = 0.1.0-dev` identifiers are machine-output schema identities, not product release status.

The accepted Issue #4 controller enforces observed runtime/revision gates, typed `SUCCESS`/`STOPPED_FOR_REVIEW`/`FAILURE` exits, candidate and post-rename formal byte reconciliation, Linux atomic no-clobber publication/recovery, lossless root-relative physical-object evidence, and non-reusable stale outputs.

Phase II-A now has a branch-wise one-SRX-to-multiple-SRR topology contract, policy-neutral run/file-fact summaries, independent hash-verified ENA/fetchngs file-fact reconciliation, SE/PE acceptance fixtures, and a provenance-gated maintainer-only metadata validation boundary. Multiple complete approved GSM branches may coexist in one GSE; live download remains separately authorized.

Stage R1 consolidates the active v0.1 scientific/product contract. Eligibility is decided per GSM for conventional, fragmented, short-read bulk RNA-seq. A complete roster containing `ELIGIBLE` and explicitly `NOT_ELIGIBLE` GSMs may proceed with only eligible objects in the approved population; excluded GSMs remain auditable and are not partial delivery. Any `REVIEW_REQUIRED` GSM stops before approved-set freeze, and a roster with no eligible GSM stops as outside the supported assay scope. `SINGLE` and `PAIRED` are layout facts, not assay eligibility states, and may coexist without creating an assay conflict.

Every discovery, identity, stopped, failed, or delivery result has a machine-derived `run_summary.tsv` and concise `README.md`. Only a complete reconciled delivery with successful publication says `Final data ready: YES`; metadata success never does. Generalized formal partial delivery is deferred beyond v0.1.

Stage R2 hardens release-critical execution evidence and delivery accounting. Relevant trace rows require explicit attempt one and `COMPLETED`; executable tasks require explicit exit zero, while only positively identified `native_id=-`/`exit=-` operator rows may omit a process exit. Every runinfo artifact must independently cover its submitted SRX context before aggregate union. Delivery facts are explicit per SRR and mate: SINGLE requires one FASTQ, PAIRED requires exactly R1 and R2, and incomplete, duplicate, extra, mismatched, or corrupt artifacts fail closed. These contracts are supported offline/synthetically; release acceptance additionally requires real paired-end formal qualification on the exact candidate tree.

## Input and intended output

The only user input is a single GSE accession. The intended output is the in-scope raw short-read bulk RNA-seq files together with identity, provenance, parameters, versions, status, limitations, and machine-readable records.

This SOP does not perform trimming, quality control, alignment, quantification, differential analysis, splicing analysis, enrichment, plotting, or other downstream analysis. It is an independent SOP, not a mode of SOP-GEO-001.

## Core vertical path

```text
single GSE
→ complete GSM roster
→ per-GSM eligibility and complete-roster aggregation
→ GSE–GSM–SRX–SRR identity graph
→ frozen approved accession set
→ fetchngs execution
→ delivered files
→ minimal manifests
```

## v0.1 boundary

The current validated/reference platform is the accepted WSL2/Linux x86_64 Conda environment. macOS, native Windows, and broad cross-host support are not established. A standalone Doctor, Methods generator, and polished installation/interaction UX are not part of v0.1; polished UX is deferred to a later pre-v1.0 minor. Product version identity alone does not establish release readiness: exact-tree regression, real paired-end qualification, independent whole-release review, and governance acceptance remain required.

## Documentation

- [Scientific contract](docs/scientific_contract.md)
- [Architecture decisions](docs/architecture_decisions.md)
- [Core implementation plan](docs/core_implementation_plan.md)
- [Toolchain probe](docs/toolchain_probe.md)
- [GEO metadata discovery](docs/geo_discovery.md)
- [Identity resolution](docs/identity_resolution.md)
- [Download and delivery](docs/download_delivery.md)
- [Phase II one-SRX-to-multiple-SRR validation](docs/phase_ii_multi_srr.md)
