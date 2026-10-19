# v1.6.1 release evidence — actual installed v1.6.0 run

The complete first-round 1,000-GSE measurement was executed through the exact
installed **v1.6.0** product. Its canonical machine results remain at:

- [`../../execution_results.tsv`](../../execution_results.tsv) — 1,000 installed
  observations (`installed_version=1.6.0`, zero read authorization).
- [`../../member_results.tsv`](../../member_results.tsv) — product member
  observations.
- [`../../dataset_results.tsv`](../../dataset_results.tsv) — per-GSE results.
- [`../../file_references.tsv`](../../file_references.tsv) — pre-transfer file
  references.
- [`../../scientific_comparison.tsv`](../../scientific_comparison.tsv) — exact
  reference comparison.
- [`../../discrepancy_owners.tsv`](../../discrepancy_owners.tsv) — attribution
  of material discrepancies.
- [`../../cohort_summary.json`](../../cohort_summary.json) and
  [`../../integrity.json`](../../integrity.json) — frozen counts and hashes.

The accepted result is GSE recognition 355, paired sensitivity 97.90 %
(11,690/11,941) and specificity 97.84 % (11,409/11,661), with zero reads.
This is **not** a v1.6.1-installed full-cohort run. The v1.6.1 release applied
the accepted corrections and ran focused installed checks; see
[`../corrections/README.md`](../corrections/README.md).
