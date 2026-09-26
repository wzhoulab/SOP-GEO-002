# Changelog

## 1.5.1 — 2026-09-26

Bounded additive-delivery/handoff repair ([issue #17](https://github.com/wzhoulab/SOP-GEO-002/issues/17)), published through [issue #18](https://github.com/wzhoulab/SOP-GEO-002/issues/18).

- Additive acquisition remains delta-only at the network boundary: only the
  newly added run delta is submitted to the controlled fetchngs route.
- Qualified inherited FASTQs are now materialized from the accepted prior
  delivery into the new candidate `02_fastq/`; the new physical copies are
  re-qualified in the candidate and again in the published formal delivery.
- `INHERITED_SNAPSHOT` provenance, source snapshot and source artifact
  references remain truthful; copying does not turn an inherited object into a
  current acquisition.
- The 11-column `BRS001_handoff.tsv` contract is unchanged, and a published
  additive delivery is now physically self-contained: every advertised FASTQ
  path resolves inside that delivery, and moving the delivery does not require
  the prior snapshot.
- Free-space admission includes the bytes required to materialize inherited
  copies, so a delta download cannot be admitted when the complete
  self-contained delivery cannot fit.
- Additive recovery requalifies the accepted source, re-copies or repairs the
  inherited target and re-runs target-side verification; it cannot bypass
  materialization or verification, and an unavailable source fails closed.
- Two adjacent additive-path corrections accepted with the repair: a prior
  FASTQ is located at canonical `02_fastq/<basename>` only when the prior
  artifact inventory confirms it (otherwise fail closed), and a
  pre-acquisition `ACCEPTED_PAYLOAD=NOT_APPLICABLE` observation is record-only
  instead of blocking an otherwise valid additive acquisition.
- No change to three-axis scientific admission, GSM selection, identity or
  expected-artifact authority, partial-delivery semantics, UMI/strand metadata,
  the BRS handoff schema, or BRS-001 itself. fetchngs remains 1.12.0.

**Upgrade and result impact:** install or upgrade to v1.5.1 with the extracted
bundle's documented route. Existing results are preserved; upgrading does not
reclassify, backfill a handoff, or rerun earlier studies. Only additive
deliveries published from v1.5.1 (or a v1.5.0 delivery re-inherited through it)
use the new self-contained materialization behavior. No blanket invalidation or
mandatory reanalysis is declared.

**Limits:** no new scientific-classification behavior, no macOS ARM
qualification or expanded platform claim, no fetchngs upgrade, no new BRS
schema, no BRS end-to-end analysis qualification and no new 1,000-GSE
execution. Formal platform evidence remains the accepted WSL x86_64 record;
multi-generation additive inheritance remains fail-closed as documented by
issue #17.

## 1.5.0 — 2026-09-26

- Evaluate bulk observation, conventional broad-transcriptome task and short-read
  technology independently for the current member/library, using scoped GEO and
  precisely linked official SRA/ENA evidence before GSM selection. Mixed-study
  methods no longer lend qualification or exclusion to unrelated members.
- Preserve complete GEO rosters and explicit experiment/run relationships;
  separate scientific eligibility from missing public sources and file facts.
- Write the 11-column BRS-001 producer handoff for complete delivered SE/PE
  units. Preserve source identity and portable relative paths; improve scoped
  library method, RNA selection, strand and UMI facts and their real origins.
- Provide consistent confirmation and terminal outcomes, observed file progress,
  a seven-section Run README, latest-failure Doctor guidance, and truthful
  maintenance component reports. Reports distinguish new acquisition, reuse,
  unexecuted steps, incomplete scope and valid empty outcomes.
- Consolidate install/upgrade/uninstall in `lifecycle/lifecycle.py`; remove the
  redundant uninstall shell and duplicate runtime/development payload. Enforce
  Home, argument, confirmation, ownership and version-identity boundaries.
  Uninstall works with missing ordinary payload and preserves/restores its
  controls after caught deletion errors or interrupts for a confirmed retry.
- Keep ambiguous paired-file facts and absent approved-run file facts as
  explicit review/source gaps before transfer. Correct ordinary DNase cleanup
  and mixed Iso-Seq/Illumina method interpretation. Escape deposited quotes
  in the controlled fetchngs samplesheet/mapping CSV.
- Retain all 1,000 original joint-survey GSE observations in repository
  `validation/stage_d/`, with 30,330 member rows and 18,829 metadata-only file
  references. This is not a 1,000-study download or independent accuracy claim.

**Upgrade and result impact:** use the extracted v1.5.0 bundle's documented
`--upgrade --from` route from Home for an intact v1.2.0 installation. The old
installed lifecycle cannot consume the shell-free package directly. Existing
results and recovery histories are preserved; upgrading does not reclassify,
backfill a handoff, or rerun them. New runs use the accepted v1.5.0 scientific
rules, so historical classifications may differ. No blanket invalidation or
mandatory reanalysis of earlier results has been declared.

**Limits:** the accepted installed scientific/transfer/lifecycle evidence is
WSL x86_64. No fresh v1.5.0 macOS qualification or separate native Linux support
is claimed. Complete historical final-member comparison is available for only
31 GSEs; 969 lack that baseline. Identity-source gaps remain for 229 datasets,
with a separate GEO roster stop for GSE328870. BRS end-to-end intake is not
included. The controlled fetchngs 1.12.0 projection remains active when
maintenance reports an upstream candidate as `CHANGED`.

See [release evidence](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.5.0/validation/v1.5.0_release_closeout.md)
and the [validation index](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.5.0/validation/README.md).

## 1.2.0 Formal

The previous release preserved the v1.1 scientific scope and removed fixed
count and byte caps while retaining identity, integrity, free-space and
no-clobber gates. Its immutable release and historical platform evidence remain
available in the [v1.2.0 release](https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.2.0)
and [identity record](https://github.com/wzhoulab/SOP-GEO-002/blob/v1.5.0/validation/v1.2.0_formal_release_identity.md).
