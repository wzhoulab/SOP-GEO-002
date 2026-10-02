# SOP-GEO-002 validation navigation

Current release: [v1.6.0 release closeout](v1.6.0_release_closeout.md). It
records the Formal v1.6.0 artifact and inherits the accepted
[v1.6.0 Stage C dual-platform qualification](v1.6.0_stage_c_qualification.md)
on WSL2 x86_64 and native macOS arm64. The prior
[v1.5.1 closeout](v1.5.1_release_closeout.md) integrates the accepted
[issue #17](https://github.com/wzhoulab/SOP-GEO-002/issues/17)
additive-delivery repair on the [v1.5.0 release](v1.5.0_release_closeout.md)
baseline. Stage A–D development was accepted at source
`ab0c5806bb8574c47e02449aeb904f179ca8d25e`; #11–#14 are closed. The
[v1.6.0 Stage B candidate](v1.6.0_stage_b_candidate.md) record is the historical
candidate identity superseded by the Stage C final candidate.
Historical stage reports describe their own time and identity, including
then-pending work. The final closeout records explain evidence inheritance;
publication does not rewrite historical runs as new executions.

| Evidence | What to read |
| --- | --- |
| Stage A scientific/identity and acquisition | [Implementation and evidence](stage_a/implementation_and_evidence.md) |
| Stage B producer metadata/handoff | [Implementation and evidence](stage_b/implementation_and_evidence.md) |
| Stage C user interaction/Run README/Doctor/Maintain | [Implementation and evidence](stage_c/implementation_and_evidence.md) |
| Stage D complete joint-survey exercise | [Scope, outcomes, differences and limits](stage_d/README.md) |
| Installed integration and real transfer | [Exact candidate identities and observations](stage_d/integrated_installed_evidence.md) |
| Current v1.6.0 Formal release | [Release closeout record](v1.6.0_release_closeout.md) |
| v1.6.0 dual-platform qualification | [Stage C exact-candidate qualification](v1.6.0_stage_c_qualification.md) |
| Current v1.5.1 patch closeout | [Additive-delivery repair release record](v1.5.1_release_closeout.md) |
| v1.6.0 Stage B candidate (historical) | [Candidate identity, scope and verification](v1.6.0_stage_b_candidate.md) |
| Historical v1.5.0 release | [Release closeout record](v1.5.0_release_closeout.md) |
| Prior Formal v1.2.0 | [Historical identity](v1.2.0_formal_release_identity.md) |

## Original joint-survey cohort and short-read results

The full Stage 0/1/2 population is 100 + 500 + 400 distinct GSEs. All 1,000
were invoked through the installed product, including studies without an old
short-read hint. No GSE was silently omitted because of exclusion, missing
sources, mixed technology, review or a failed request.

- [Complete roster and provenance](stage_d/survey_roster_scope.tsv),
  [source integrity](stage_d/roster_integrity.json).
- [Every dataset outcome](stage_d/dataset_results.tsv) and
  [summary with separate denominators](stage_d/cohort_summary.json).
- [30,330 member records](stage_d/member_results.tsv), with final assessments
  distinguished from preliminary-only rows.
- [18,829 declared file references](stage_d/file_references.tsv): metadata only,
  **not transferred or body-integrity-verified by this cohort exercise**.
- [1,006 recoverable historical member comparisons](stage_d/historical_member_comparison.tsv):
  832 agree and 174 differ; explanations remain in the Stage D README.

The cohort had zero unexecuted GSEs and zero authorized read transfers. Of the
studies, 765 have an observed short-read member; this is not the number of
scientifically eligible studies. 969 lack a complete historical final-member
baseline. 229 retain official identity-source gaps; GSE328870 separately stops
at GEO roster discovery. Review/source-limited outcomes do not prove biological
exclusion or absence of public FASTQs. Large raw archives and original transfer
files remain at the identified retained locations; the essential tables and
small review records are committed here.
