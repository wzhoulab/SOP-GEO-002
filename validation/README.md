# SOP-GEO-002 validation — version-first evidence library

This is the first reading entry for the product's actual scientific evidence.
It is version-organized; the large accepted tables remain at their canonical
paths where frozen checks, scripts, relative links or historical identities
are path-bound. The version directories are indexes, not duplicate data
stores.

**Current Formal: v1.7.0.** It was published as the immutable
[v1.7.0 GitHub Release](https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.7.0)
and verified through the consumer route. v1.6.2 remains an immutable historical
release; its evidence and native macOS arm64 qualification remain specific to
that exact historical payload. Native macOS arm64 for v1.7.0 is not yet tested
or requalified; compatibility is unknown.

## Version entries

| Release / role | Actual measured installed product | Primary entry |
|---|---|---|
| **v1.5.0** | v1.5.0 | [v1.5.0 legacy entry](v1.5.0/README.md) — installed joint survey, no full-reference accuracy |
| **v1.5.1** | v1.5.1 | [v1.5.1 legacy entry](v1.5.1/README.md) — additive-delivery repair |
| **v1.6.0** | v1.6.0 | [v1.6.0 actual first-round measurement](v1.6.0/README.md) |
| **v1.6.1** | **first-round run used v1.6.0**; v1.6.1 corrections focused | [v1.6.1 evidence](v1.6.1/README.md) — R1 30,328 units, GSE 355, 97.90/97.84 |
| **v1.6.2** | **second-round run used v1.6.1**; v1.6.2 changed no science | [v1.6.2 evidence](v1.6.2/README.md) — R2 38,463 units, GSE 567, 91.1/99.05 |
| **v1.7.0** | r9 full both rounds; r11/r12 focused/equivalence; r12 science | [v1.7.0 evidence](v1.7.0/README.md) — R1 98.55/99.76, R2 95.31/99.80 |

For the non-version-specific reading axes, see
[benchmarks.md](benchmarks.md), [revision_history.md](revision_history.md) and
[qualification.md](qualification.md). The historical v1.6.2-era detailed
first-round narrative remains at the immutable
[v1.6.2 tag](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.6.2/validation/README.md).

## Frozen and canonical evidence

The first-round and second-round machine tables, cohorts, independent
references, stage reports and scripts remain in their original paths. They are
referenced by reproduction scripts and frozen integrity records; moving them
would break canonical access. The v1.7.0 evidence directory links to the
canonical Stage F record rather than copying it. See
[`v1.7.0/README.md`](v1.7.0/README.md) for the explicit identities and limits.

The pre-G7 snapshot is
[`stage_g/frozen_inventory.tsv`](stage_g/frozen_inventory.tsv), with its
original check [`stage_g/frozen_inventory_check.txt`](stage_g/frozen_inventory_check.txt).
It is the pre-migration record and is not rewritten to imply that moved Stage-G
records never moved. The G7 inventory and relocation ledger are under
[`v1.7.0/qualification/`](v1.7.0/qualification/).

No v1.5.0 full-reference accuracy is asserted. The two reference-controlled
rounds are never pooled. The first round is not a v1.6.1-installed full run;
the second round is not a v1.6.2-installed science run. Reference challenges,
UNRESOLVED units, source gaps and zero-read limits are part of the current
product scope, not errors to hide.
