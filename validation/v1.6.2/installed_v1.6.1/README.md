# v1.6.2 actual installed v1.6.1 stress test

This is the second-round measurement that belongs to the v1.6.2 release
evidence, but it was executed through the exact installed **v1.6.1** release
archive (`68973d30…`, identity `3d461d97…`), not through v1.6.2.

- Canonical entry and interpretation:
  [`../../stage_c_stress/README.md`](../../stage_c_stress/README.md).
- Machine metrics:
  [`../../stage_c_stress/stage_c_metrics.json`](../../stage_c_stress/stage_c_metrics.json).
- All 38,463 reference-unit comparisons:
  [`../../stage_c_stress/member_comparison.tsv`](../../stage_c_stress/member_comparison.tsv).
- Product observations, file references, execution journal and integrity:
  [`../../stage_c_stress/member_results.tsv`](../../stage_c_stress/member_results.tsv),
  [`../../stage_c_stress/file_references.tsv`](../../stage_c_stress/file_references.tsv),
  [`../../stage_c_stress/execution_results.tsv`](../../stage_c_stress/execution_results.tsv),
  [`../../stage_c_stress/integrity.json`](../../stage_c_stress/integrity.json).

Accepted result: **567/1,000 GSE** correct TARGET recognition; paired
sensitivity **91.1 %** (11,271/12,373), specificity **99.05 %**
(16,577/16,736); **159** reference-NON_TARGET false TARGET units, **129**
file-reaching, **211** expected FASTQ objects across 12 GSEs; zero reads.
Owner acceptance:
[Issue #31 #6135896418](https://github.com/wzhoulab/SOP-GEO-002/issues/31#issuecomment-6135896418).

The canonical stress directory remains in place because its scripts, relative
links and frozen integrity identities are path-bound. v1.6.2 did not modify the
scientific classifier and did not perform a second complete v1.6.2-installed
science run; this page prevents that distinction from being lost.
