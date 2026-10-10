# Stage #30 independent verification report

**Scope:** independent re-adjudication of a risk-proportionate sample of the AI case review, plus deterministic and integrity checks, before Owner acceptance handoff.

## 1. Audit sample (predeclared seed `SOP-GEO-002-issue30-audit-20261010`)

53 GSEs were re-adjudicated by three independent reviewer instances that did not see the main decisions:

- **16 stratified random** (4 per stratum × GSE-state bucket, drawn from the final reference),
- **25 targeted** from the cohort (B `mixed_branch_state=CONFIRMED` claims, conflict-bearing rationales, not-public-source cases),
- **12 boundary-targeted**: 5 diagnostic NON_TARGET and 3 diagnostic UNRESOLVED originals + 4 rejected supplement candidates.

All verifiers read the same frozen protocol (`method_freeze.md` + `reviewer_brief.md`) and worked from the same official-source dossiers. Their outputs: `$WSL/review/audit/audit_g{1,2,3}.units.tsv` / `.gse.tsv`.

## 2. Results

| Level | Agreement |
|---|---|
| GSE projection | **53 / 53 (100%)** |
| Review units (state) | **1,857 / 1,863 (99.68%)** |
| Axis cells | differences in 27 unit rows, all on `axis_rna` (21 with no unit-state impact) |

## 3. Reviewed disagreements and resolutions

1. **GSE240863 (3 units, GSM7710931/33/35) — main decision corrected to follow the audit.** The m6A RIP-input controls carry no antibody (`treatment: m6A RIP input control`) and the m6-RIP branch protocol is SMARTer Stranded Total RNA-Seq Kit v2 — an ordinary total-RNA library. Corrected to `axis_rna=TARGET`, unit state TARGET. Recorded in `review/audit_correction_01.json`; the batch file, GSE projection, reference package and manifests were rebuilt from the corrected decisions.
2. **GSE166972 (6 units) — audit concern considered and rejected; main decision retained.** MeRIP-seq input controls (no antibody) declare "Seq-Star™ poly(A) mRNA Isolation Kit … complete mRNA" plus "RNA libraries were prepared for sequencing using standard Illumina protocols" — positive member-level evidence of an ordinary poly(A) library, consistent with amendment 01 and with the cohort-wide treatment of non-IP input controls. The stricter reading (generic statement → UNRESOLVED) was not adopted.
3. **Single-cell 10x/Rhapsody units (17 unit rows in this sample) — convention disagreement, no state impact.** The audit instance excluded them on `axis_rna` as 3′-counted libraries; the frozen convention (recorded in the pilot and method freeze) excludes cell-partitioned libraries on `axis_bulk` while keeping the ordinary poly(A) chemistry on `axis_rna`. Unit states are NON_TARGET either way; the frozen convention is retained for cross-batch consistency.
4. **Array/format rows (4 unit rows)** — array members were given UNRESOLVED on `axis_rna` by one audit instance; unit state is NON_TARGET via `axis_tech` regardless. No correction.

## 4. Deterministic and integrity checks

- `scripts/build_new_cohort.py` rebuilt `cohort/new_cohort.tsv` byte-identically from the frozen decisions, orders and indexes (SHA-256 `aee6ba6380372e8ccf6245868f0f9c68ffded229794e80f1888b0acc81fb3f1b`; verified again after the correction — membership unchanged).
- `scripts/aggregate_reviews.py`: 0 issues across the 55 original batches and the supplement batches (schema, full unit coverage, anchor resolvability, axis/state algebra, GSE projection).
- Citation normalization: 2,639 dossier-line citations translated to canonical anchors (reports `normalization_report*.json`); 0 citations remain unresolved.
- All source hashes and file identities are in `reference/manifest.sha256` / `manifest.sha256.json`.

## 5. Conclusion

The independent verification found one material correction (applied, 3 units) and 6 non-adopted stricter readings (resolved from raw facts, documented above). GSE-level projections agreed in every audited case. The cohort membership, strata and retention/replacement outcomes were unaffected by any resolution.
