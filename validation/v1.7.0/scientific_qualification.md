# SOP-GEO-002 v1.7.0 scientific qualification (Stage G frozen basis)

**Status:** accepted Stage F scientific basis, recorded for Stage G release
preparation. This note does not create a new benchmark, rerun a cohort, or
change the accepted scientific contract. The authoritative detailed record is
[`../stage_f/README.md`](../stage_f/README.md); the machine summary is
[`../stage_f/stage_f_summary.json`](../stage_f/stage_f_summary.json); the 33-key
audit ledger is [`../stage_f/r1_33_key_audit.tsv`](../stage_f/r1_33_key_audit.tsv).

## Accepted candidate identity

| Object | Accepted value |
|---|---|
| Scientific source commit | `e746b9d41b70907f4287a9fcf82aac6737c95b81` (r12) |
| Stage F final record commits | `db6b479` (33-key audit), `4a09265` (Run README) |
| Development candidate archive | `SOP-GEO-002-v1.7.0.tar.gz`, SHA-256 `e50341f54a5feec234b8ef4a39a03c24241d4cbcd622cf3d56ea571fb6b16a1d` |
| Portable release identity | `6517998ec03c799cdbe9a92348cab86fb06751f92d01e30cae64fea612d84787` |
| Installed `python/geo_eligibility.py` | SHA-256 `93f88bec2e171ce2ab519b6025e5681d2c0413d368890dd7d1b4504db4652348` |
| Stage F Owner acceptance | [Issue #40 comment #6257186346](https://github.com/wzhoulab/SOP-GEO-002/issues/40#issuecomment-6257186346) |

The accepted science is the r12 module. Stage G release metadata, documentation
and packaging may change; the scientific module must remain byte-identical to
`93f88bec…`.

## Two independent benchmarks

### Round 1 — original heterogeneous 1,000 GSE (installed historical v1.6.0)

- Frozen reference: **30,328 member units** = 13,765 TARGET / 13,230 NON_TARGET /
  3,333 UNRESOLVED.
- Original installed measurement: exact v1.6.0 archive
  `906245023b9afa3741b63d68302b3432f517e20502fd667ed7b1a4d15dbdacbf`,
  identity `9a0ed8adc392c1c7dadd76b7e5fa201c7f9ea8c431c6a65f95dcbc3f14ce3b8b`.
- Accepted r12 result: reference-conditioned paired sensitivity
  **11,718/11,891 = 98.55 %**, specificity **12,560/12,590 = 99.76 %**;
  GSE correct TARGET recognition **359** versus historical **355**.
- Same-key historical/candidate both-determinate subset: **25,632 keys**,
  candidate 98.56 % / 99.74 %, historical 98.29 % / 97.81 %.
- Observed candidate rows **30,321**; 30,328 reference units comprise 30,315
  exact-SRX plus 13 GSM-level mapping-drift matches; the arithmetic is
  30,328 + 6 candidate-only exact keys − 13 reference-only GSM-mapped keys =
  30,321. `unavailable_candidate_units = 0`.

### Round 2 — original TARGET-positive 1,000 GSE (installed historical v1.6.1)

- Frozen reference: **38,463 member units** = 19,927 TARGET / 18,346 NON_TARGET /
  190 UNRESOLVED.
- Original installed measurement: exact v1.6.1 archive
  `68973d30b491d869484ba02ad326344544e8377936bc0f2675e102439893a677`,
  identity `3d461d976ca42bc3c28bc7ff70b7dc8a75b2a45b3129adaf56ea4ace8c`.
- Accepted r12 result: reference-conditioned paired sensitivity
  **11,880/12,465 = 95.31 %**, specificity **16,855/16,888 = 99.80 %**;
  GSE correct TARGET recognition **585** versus accepted historical **567**
  (not the compare-script 561 stage/matched-key count).
- Same-key both-determinate subset: **28,030 keys**, candidate 95.20 % / 99.79 %,
  historical 91.49 % / 99.03 %.
- **936** GSE15292 member units remain unavailable as historically recorded;
  they are not reclassified as NON_TARGET.

The two rounds have different cohorts, references, historical installed
baselines and conditioning. They are never pooled into a single “accuracy”
number.

## Installed execution provenance

- **r9** ran both original 1,000-GSE rosters directly through the real installed
  development candidate: 1,000/1,000 each, zero reads, same r9 identity
  `14e7b93f…`, 0 capture errors, 0 integrity errors.
- **r11 and r12** were separately installed, identity-bound candidates. Each
  changed GSE was replayed through the real installed entry; all other GSEs
  inherit r9 observations under exhaustive retained-metadata exact-key
  equivalence. **r12 did not directly rerun all 2,000 GSE.**
- Stage F r9/r11/r12 raw journals, pre-transfer archives, entry logs and
  comparison tables remain in the Stage F stage root and `validation/stage_f/`;
  they are not replaced by Stage G.

## Pre-transfer safety (zero reads)

| | Round 1 | Round 2 |
|---|---:|---:|
| Exact relationships | 13,136 | 13,015 |
| Historical wrong approvals still approved | 30 / 267 | 29 / 159 |
| Newly approved relationships | 89 | 906 |
| Newly approved on reference NON_TARGET | **0** | **4** (GSE294794 Input) |
| Candidate supported expected objects | 21,658 | 19,462 |
| `read_file_transfers_authorized` | **0** | **0** |

No FASTQ/SRA/read payload was downloaded in Stage F. ENA/SRA source gaps and
`STOPPED_FOR_REVIEW` / preflight `FAILURE` remain explicit source observations,
not biological classifications or proof of safety.

## Residual science and limitations

- **R1 30 reference-NON_TARGET approvals:** 12 GSE151028 cellular-mRNA Inputs,
  2 GSE211058 ordinary RNA-seq members (the same two libraries also appear in
  GSE211057), plus the 16 independently supported reference challenges from the
  33-key audit: GSE292673 10, GSE307458 2, GSE40969 Input 2, GSE211057 ordinary 2.
- **R2 33 reference-NON_TARGET approvals:** 29 previously Stage-A-reviewed Input
  cases (GSE290391 18, GSE106423 4, GSE163310 4, GSE98016 2, GSE208746 1) plus
  4 GSE294794 FUBP1 RIP Input cases. The four have exact GSM/SRX/SRR, current
  `For RNA-seq` + SMARTer construction, and independent pre-immunoprecipitation
  Input/SMARTer/rMATS evidence (Gao et al., *Science Advances* 2025,
  doi:10.1126/sciadv.ady3894). They are accepted reference challenges, not
  confirmed product errors.
- The 33-key audit corrected **17 unique confirmed product errors / 18 GSE-member
  relationships**: GSE207643 8 RNA-bisulfite, GSE249588 6 `fraction: IP`,
  GSE40969 2 antibody-IP, GSE211057 1 Clicked-nascent, and the duplicate Clicked
  library in GSE211058.
- **GSE154570 18:** NON_TARGET polysome-associated/fractionated RNA, not
  ribosome-protected footprints; the internal `ribosome_profiling` family name
  is not a footprint claim. GSE52799 gradient fractions and GSE128680 TRAP
  remain separate accepted science/reference boundaries.
- **GSE138677 2:** true CHIRP interaction-capture; ordinary RNA-seq siblings
  protected.
- **GSE194172 12:** reference TARGET, historical UNRESOLVED, current UNRESOLVED;
  fail-closed shared end-tag text.
- **GSE336707 2:** TT-seq NON_TARGET reference challenge.
- **New fail-closed abstentions:** 30 R1 (GSE294979 24, GSE172421 6) and 77 R2
  (GSE279855 50, GSE167871 15, GSE345593 12) historical-TARGET →
  `UNRESOLVED / ASSAY_REVIEW_REQUIRED`; these are sensitivity limits, not new
  NON_TARGET exclusions.
- The historical false-exclusion baseline remains 171 R1 / 575 R2
  reference-TARGET members called NON_TARGET; no historical-TARGET →
  candidate-NON_TARGET transition was created in Stage F.

## Scientific qualification boundary

The accepted v1.7.0 scientific qualification is based on the real installed r9
full rounds (WSL2 x86_64) plus the r11/r12 focused installed replays and
exact-key equivalence. No fresh v1.7.0 scientific run on native macOS arm64 was
performed; changed scientific modules must not be advertised as macOS-qualified
merely because the portable archive or unchanged packaging components inherit an
earlier platform qualification. The accepted scientific limitations above are
part of the v1.7.0 product description.
