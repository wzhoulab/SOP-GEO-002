# v1.7.0 Stage F — two-round installed regression

The accepted Stage F evidence remains at its original canonical path,
[`../../stage_f/README.md`](../../stage_f/README.md), with
[`stage_f_summary.json`](../../stage_f/stage_f_summary.json) and
[`r1_33_key_audit.tsv`](../../stage_f/r1_33_key_audit.tsv). The original README
contains its historical **NOT Owner-accepted** wording; the current version
status is the later acceptance at
[Issue #40 #6257186346](https://github.com/wzhoulab/SOP-GEO-002/issues/40#issuecomment-6257186346).
The frozen bytes are not rewritten by this index.

## Provenance and denominators

- **r9** ran both original 1,000-GSE rosters directly through the real
  installed development candidate (WSL2 x86_64), zero reads.
- **r11 and r12** were separately installed candidates. Each affected GSE was
  replayed through the real entry; unaffected observations were inherited
  under the Stage F §9 exact-key equivalence. **r12 did not directly rerun
  2,000 GSE.**
- R1: 30,328 reference units; historical installed v1.6.0, GSE 355;
  r12 reference-conditioned sensitivity **98.55 %** (11,718/11,891),
  specificity **99.76 %** (12,560/12,590), GSE **359**.
- R2: 38,463 reference units; historical installed v1.6.1, GSE 567;
  r12 sensitivity **95.31 %** (11,880/12,465), specificity **99.80 %**
  (16,855/16,888), GSE **585**.
- The two cohorts/references and their conditioning are separate and are never
  pooled into one accuracy number. Same-key both-determinate subsets: R1
  25,632 keys; R2 28,030 keys.
- Residual reference-NON_TARGET approvals: R1 **30**, R2 **33**. Fail-closed
  UNRESOLVED, source-unavailable units and the zero-read scope remain in the
  canonical Stage F record.

The Stage F machine record includes exact pretransfer scope: R1 13,136
relationships / 21,658 supported expected objects; R2 13,015 / 19,462; no
reads were downloaded. See the canonical README for the full 33-key audit,
member-level differences, reference challenges and limitations.
