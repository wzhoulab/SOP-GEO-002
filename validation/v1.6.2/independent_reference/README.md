# v1.6.2 independent reference (Issue #30)

The accepted independent reference is the Issue #30 revised package at commit
`0a3a544e5e6ade05c7abd333b4bbbb6466f3f8b9`, accepted at
[#6098392805](https://github.com/wzhoulab/SOP-GEO-002/issues/30#issuecomment-6098392805).

| Object | Accepted identity |
|---|---|
| Target-positive cohort | `stage30_ai_reference/cohort/new_cohort.tsv`, 1,000 GSE, SHA-256 `8b7b61d0ca1976e8a8f5bb7763cb5838dedd62bda5ffecfd82cf53dedb6fee4b` |
| GSE reference | `stage30_ai_reference/reference/gse_reference.tsv`, SHA-256 `c11d06264d416d596df0e1e81b44873c82d48788c2f2ee04e39ce5fb3b6978d1` |
| Member reference | `stage30_ai_reference/reference/units_cohort.tsv.gz`, 38,463 units, SHA-256 `a6d6a4d79eb1ffcadbfe152a2200ec236f9923eefe2509135e11048da5102667` |

Read the full history at
[`../../stage30_ai_reference/README.md`](../../stage30_ai_reference/README.md).
The returned candidate `51e1849…` and the earlier Issue #29/rejected cohort
remain historical, unaccepted objects; they are not aliases for this reference.
The B selection stratum is 500 GSE, while independently confirmed mixed-assay
GSEs are 448 and mixed-UNCONFIRMED are 52. The 190 reference UNRESOLVED units
are retained separately.

The large tables remain at their canonical paths; no duplicate copy is kept in
this version directory.
