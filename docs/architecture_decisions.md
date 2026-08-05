# Architecture Decisions

## Established decisions

- SOP-GEO-002 is an independent repository and an independent SOP. It is not an operating mode of SOP-GEO-001.
- The architecture is a thin control layer around mature tools.
- GEOquery and GEO provide the complete GSM roster and sample semantics; SRA provides SRX identity and SRX–SRR relationships; ENA cross-checks accessions and file facts; fetchngs performs execution-time resolution and download.
- The expected identity set must be frozen before download.
- fetchngs must not add to or rewrite the approved accession set.
- Local conflicts are isolated at the smallest affected scope.
- Scientific implementation code from SOP-GEO-001 will not be copied.
- When a demonstrated need arises, GEO-002 may inherit validated locking, staging, failure-retention, archive, and atomic-publication mechanisms from GEO-001. These mechanisms are not part of the first core vertical implementation.

## Deferred decisions

The control-layer language, exact tool versions, complete schemas, and full reason-code dictionary have not been selected. They remain implementation-stage decisions and are not treated as frozen facts here.
