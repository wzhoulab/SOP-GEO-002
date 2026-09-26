# GEO metadata discovery

The Formal v1.2.0 release and v1.5.0 development candidate use one GEO
family SOFT acquisition with `GSEMatrix = FALSE` and establish the complete
GSE → GSM roster before identity resolution or selection. The installed
entry command is:

```bash
SOP-GEO-002 GSE148465
```

The raw SOFT, lossless repeated GSM field evidence, and all GSM rows are retained. The locally owned `python/geo_eligibility.py` evaluates the preliminary three scientific axes (bulk observation, conventional broad RNA task, and short-read technology) from retained current-member fields and explicitly linked GPL facts with the existing `ELIGIBLE`, `NOT_ELIGIBLE`, and `REVIEW_REQUIRED` states. Every GSM is assessed; a preliminary review row is not silently removed.

## Complete roster

The raw `!Series_sample_id` route, raw `^SAMPLE` blocks, and GEOquery object are compared only as complete-roster assertions. One qualified complete positive route is sufficient. A missing/empty cross-check is recorded as roster asymmetry; two successful contradictory complete-roster assertions produce `REVIEW_REQUIRED`. The selected roster is never constructed from a partial observed sample block.

Stage A development retains the union of declared members and own Sample
blocks for inspection, including absent blocks and block-only members. A
partial block route is not asserted to be a complete roster; a conflicting
complete assertion still stops selection. Matching original Series identity
is required. A matching original with no own members can establish an explicit
empty roster, including when GEOquery fails to construct its object after
download. The parser error remains recorded separately and external GSM
mentions in study prose do not become members. An empty roster creates no
selectable GSM or acquisition input.

`discovery_summary.tsv` records the three route counts, pairwise projections, `roster_resolution_state`, `roster_source_asymmetry`, validation checks, preliminary GSM counts, and reasons. A valid complete roster proceeds even when some GSMs are preliminary `REVIEW_REQUIRED`; final GSM eligibility waits for scoped re-evaluation with precisely linked official experiment facts before selection. The retained `rnaseq_assessment` and `coverage_assessment` columns are task projections, not two independent scientific authorities.

## Supplementary candidates

The parser also reads authoritative `!Series_supplementary_file` and `!Sample_supplementary_file` fields already present in the SOFT. It recognizes only direct, case-insensitive `.fastq`, `.fq`, `.fastq.gz`, and `.fq.gz` names/URLs. Container filenames are ignored. The canonical sibling record is `supplementary_candidates.tsv`; all rows have `DISCOVERY_ONLY` disposition, preserve original values and field provenance, and use `UNKNOWN` size/checksum unless explicitly supplied.

Numbered variants of those fields are also retained with their original field
name and Series/GSM ownership.

No candidate is opened, downloaded, assigned to a GSM/SRX/SRR by filename, split into mates, used for eligibility, or sent to fetchngs.

## Outputs

`sample_metadata.tsv` contains one row per complete-roster GSM and the original metadata evidence remains in `metadata_evidence.tsv`. SRA/ENA identity and technical facts are added later by `python/resolve_identity.py`; GEO does not define SRX scope or delivery availability.

The selected GSM set remains the sole selection authority. Runtime and
installation responsibilities are described in `installation_and_runtime.md`.
