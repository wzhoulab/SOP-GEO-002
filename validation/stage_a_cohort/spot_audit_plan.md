# Independent spot-audit plan

This plan was recorded before any new Issue #28 candidate Series/GSM screening. It audits the frozen GEO-only A/B screening decisions and identity/family constraints; it does not change the sample order or permit replacement after the proposed roster is frozen.

Use seed `SOP-GEO-002-issue28-stage-a-audit-20261009`. For each of four groups—selected A, selected B, not-selected A-frame candidates, and not-selected B-frame candidates—sort accessions by SHA-256 of `seed + NUL + group + NUL + uppercase GSE`, accession as tie-breaker, and inspect the first 25 (or all if fewer than 25). Review the exact source extract, Series/GSM roster reconciliation, field provenance, evidence cited for the label/rejection, family/GSM edges, and resulting disposition.

Also inspect the GSE334980 regression case, every direct family/GSM conflict edge involving a selected candidate, and any source/membership or C-boundary issue that could change selected identity or quota. Keep the targeted results distinct from random audit counts. Record actual sampled accession sets and per-case outcomes in `spot_audit.tsv`.

The independent audit must use official GEO evidence and candidate ordering records. It must not use GEO-002 product classifications, historical FP/FN outcomes, future reference answers, linked SRA/ENA eligibility, or downstream performance.
