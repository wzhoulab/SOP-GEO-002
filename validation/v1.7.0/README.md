# v1.7.0 — revised classifier and final release candidate

**Release status:** v1.7.0 is the approved aggregate release target; a final
G7 release candidate is being prepared on `review/v1.7.0-stage-g`. It is
**not yet published** and Current Formal remains v1.6.2 until authorized
publication, consumer readback and Current Formal transition.

The scientific engine is Stage F r12, SHA-256
`93f88bec2e171ce2ab519b6025e5681d2c0413d368890dd7d1b4504db4652348`.
Stage E was accepted at
[#6183391912](https://github.com/wzhoulab/SOP-GEO-002/issues/39#issuecomment-6183391912);
Stage F was accepted at
[#6257186346](https://github.com/wzhoulab/SOP-GEO-002/issues/40#issuecomment-6257186346).
The historical [`../stage_f/README.md`](../stage_f/README.md) still contains
its original **NOT Owner-accepted** wording; that wording describes the time
of writing and is not rewritten. The current status is the acceptance above.

## What v1.7.0 qualified

- **Same two original frozen cohorts**, never pooled:
  - Round 1: 1,000 heterogeneous GSE; **30,328 reference units**
    (13,765 TARGET / 13,230 NON_TARGET / 3,333 UNRESOLVED). Historical
    installed v1.6.0 result was 355 correct GSE; r12 reference-conditioned
    sensitivity **98.55 %** (11,718/11,891), specificity **99.76 %**
    (12,560/12,590), GSE **359**.
  - Round 2: 1,000 target-positive GSE; **38,463 reference units**
    (19,927 TARGET / 18,346 NON_TARGET / 190 UNRESOLVED). Historical
    installed v1.6.1 result was 567 correct GSE; r12 sensitivity **95.31 %**
    (11,880/12,465), specificity **99.80 %** (16,855/16,888), GSE **585**.
- **Actual installation provenance:** r9 ran both full 1,000-GSE rosters
  directly through the installed development candidate. r11 and r12 were
  separately installed, identity-bound focused candidates; affected GSEs were
  replayed through the real entry and unaffected observations were inherited
  by Stage F §9 exact-key equivalence. **r12 did not rerun all 2,000 GSE.**
- **File safety/pretransfer:** R1 13,136 exact relationships / 21,658 supported
  expected objects; R2 13,015 / 19,462; `read_file_transfers_authorized=0`
  throughout. R1 residual reference-NON_TARGET approvals **30**, R2 **33**,
  documented as reference/ordinary-Input challenges, not zero FP.
- **Fail-closed limits:** 30 R1 + 77 R2 new `UNRESOLVED`, 12 GSE194172
  unresolved, GSE15292 936 unavailable units; no historical TARGET→NON_TARGET
  transition was introduced.
- **Stage G security:** shell-safe ENA URL boundary, maintenance archive
  extraction hardening, FTP-only route invariant and full FASTQ cardinality
  are in the controlled vendor/G7 source. The final G6 security review is
  [`6258544055`](https://github.com/wzhoulab/SOP-GEO-002/issues/41#issuecomment-6258544055).

## Read first

| Entry | Contents |
|---|---|
| [`scientific_revision/README.md`](scientific_revision/README.md) | Stage A–E accepted decisions and revision chronology |
| [`two_round_regression/README.md`](two_round_regression/README.md) | Stage F r9 full / r11+r12 focused evidence, equivalence ledger and acceptance |
| [`qualification/README.md`](qualification/README.md) | Stage G/G7 release qualification and security closure (moved from `validation/stage_g/`; original bytes retained) |
| [`g6_p1_remediation.md`](g6_p1_remediation.md), [`g6_final_security_closure.md`](g6_final_security_closure.md) | G6 security closure records (original bytes retained) |
| [`stage_g_release_record.md`](stage_g_release_record.md), [`scientific_qualification.md`](scientific_qualification.md) | Stage G release record and accepted r12 qualification (original Stage G bytes) |
| [`../stage_f/README.md`](../stage_f/README.md) | Frozen accepted Stage F machine record (original path) |
| [`../stage_f/stage_f_summary.json`](../stage_f/stage_f_summary.json) | Machine summary and exact denominators |
| [`../stage_f/r1_33_key_audit.tsv`](../stage_f/r1_33_key_audit.tsv) | Round-1 33-key historical audit ledger |
| [`../benchmarks.md`](../benchmarks.md), [`../revision_history.md`](../revision_history.md), [`../qualification.md`](../qualification.md) | Cross-version benchmark, revision and qualification views |

## Candidate identities (not interchangeable)

| Object | Identity |
|---|---|
| Stage F scientific candidate | r12 source `e746b9d…`; archive `e50341f5…`; identity `6517998e…` |
| G6 P1 security candidate | archive `ac61e781…`; identity `c070b290…` (superseded by G6 final closure) |
| G6 final security candidate | archive `b2a875f1…`; identity `9032af31…` (superseded by G7 documentation/validation changes) |
| G7 final candidate | archive `da43aa67f51dd1d6fdaf1c645d284185b740f455b9fbc4d958e24e3f86489847`; identity `ba12fccf3e6d88fb0b024c88e14bd22dacc4f557ddb053848c9af045679ead9d`; README/CHANGELOG/docs identity changes only |

Only the G7 candidate is the current publication target. The earlier archives
remain historical candidate identities and are not aliases for the G7
artifact. The exact v1.7.0 release candidate archive is not a direct 2,000-GSE
r12 rerun.

## Known limits

The R1/R2 30/33 reference challenges, fail-closed UNRESOLVED, GSE15292
unavailability, GSE154570 polysome-associated RNA boundary, GSE52799/GSE128680
boundaries and zero-read measurement scope remain as disclosed in Stage F.
Changed-science platform qualification is **WSL2 x86_64**; no fresh native
macOS arm64 v1.7.0 science qualification is claimed; it is not yet tested/requalified and compatibility is unknown. Current Formal remains
v1.6.2 before publication.
