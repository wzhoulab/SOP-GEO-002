# SOP-GEO-002 v1.7.0 — release notes (draft)

**Formal release target:** v1.7.0, Owner-confirmed aggregate-minor under
BENEDICT Issue A §6.4
([Owner Release-GO #6259813983](https://github.com/wzhoulab/SOP-GEO-002/issues/42#issuecomment-6259813983)).
The three-axis scientific contract is unchanged.

## What changed

v1.7.0 is the aggregate release of the accepted Stage E/F current-member and
special-assay repairs and the G6 security closures. The accepted scientific
module is Stage F r12
(`python/geo_eligibility.py` SHA-256
`93f88bec2e171ce2ab519b6025e5681d2c0413d368890dd7d1b4504db4652348`).

- Current-member branch attribution and ordinary Input handling; special-assay
  boundaries including bisulfite, fraction-IP, antibody-IP, Clicked nascent
  capture, CHIRP, RiboLace/RNC, polyribosome/TRAP and related accepted scopes.
- G6 security: shell-safe ENA URL boundary, safe maintenance archive
  extraction, FTP-only route invariant and complete FASTQ URL/MD5 cardinality.

## Validation basis

- **Round 1:** original heterogeneous 1,000 GSE; 30,328 frozen reference
  units; complete original run installed **v1.6.0**, GSE 355. v1.7.0 r12
  reference-conditioned sensitivity **98.55 %** (11,718/11,891), specificity
  **99.76 %** (12,560/12,590), GSE **359**.
- **Round 2:** original target-positive 1,000 GSE; 38,463 units; complete
  original run installed **v1.6.1**, GSE 567. v1.7.0 r12 sensitivity
  **95.31 %** (11,880/12,465), specificity **99.80 %** (16,855/16,888),
  GSE **585**.
- **r9** directly ran both full 1,000-GSE rosters through the installed
  development candidate. **r11/r12** were separately installed focused
  candidates; affected GSEs were replayed and unaffected observations inherited
  by exact-key equivalence. r12 did **not** rerun all 2,000 GSE.
- The two rounds are separate and are not pooled. Residual reference-NON_TARGET
  challenges remain R1 **30** / R2 **33**. Fail-closed `UNRESOLVED`,
  GSE194172 unresolved members and GSE15292 unavailable units remain disclosed.
- **Zero reads** throughout the validation and release qualification.

## Platform qualification

- **WSL2 x86_64:** positively qualified for v1.7.0 changed science.
- **Native macOS arm64 for v1.7.0:** **not yet tested or requalified;
  compatibility is unknown**. This is a pending qualification, not a
  platform-defect or withdrawal determination. The historical v1.6.2 native
  macOS arm64 qualification remains specific to that exact v1.6.2 payload and
  is not evidence for v1.7.0 changed science.

## Validation organization and BENEDICT

`validation/` is version-organized at `v1.5.0/`, `v1.5.1/`, `v1.6.0/`,
`v1.6.1/`, `v1.6.2/` and `v1.7.0/`; large frozen reference/machine files remain
at canonical paths. The G7 BENEDICT audit records PASS/GAP/N/A against the
twelve composition responsibilities and the applicable Issue A/B/C sections;
publication/currentness and consumer readback are the remaining release gates.

## Release identity

```text
Archive:          SOP-GEO-002-v1.7.0.tar.gz
Archive SHA-256:  dfa00464060ea0939be6b106f74bdc26d7f16158b04be57312d86557f0c1f837
Release identity: f792c304f2d5818100707fc6312ff008a3b88692305d4d1dad136754110d8d93
Payload members:  96
```

The archive and sidecar on the official GitHub Release are the installable
assets; the auto-generated source archive is not the formal installation
package.

## Known limits

The benchmark is conditional and zero-read; it is not a GEO prevalence claim.
Residual reference disagreements, UNRESOLVED units, source-unavailable units,
the GSE154570/GSE52799/GSE128680 boundaries and the WSL2-only changed-science
qualification remain explicit. P2 debt (internal `RULE_VERSION` label, frozen
Stage-F terminology, large `classify_task()` implementation) remains deferred.
