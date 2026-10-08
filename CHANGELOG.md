# Changelog

## 1.6.1 — unreleased Candidate corrective pass (Issue #25)

The same authorized v1.6.1 Stage received a focused owner acceptance-review
corrective pass. The frozen scientific contract, supported acquisition route,
1,000-GSE cohort, Formal scope, and zero-read boundary are unchanged.

- **Discrepancy ownership is evidence-based.** `validation/classify_discrepancy_owners.py`
  assigns owners only from verified root-cause groups or directly observed
  source conditions. The earlier direction-based counts (64 reference-oracle
  errors, 1,295 product defects, 919 contract counterexamples) are superseded by
  grouped, evidence-quoted ownership over the corrected comparison.
- **Reference-review corrections.** The independent adjudicator no longer lets a
  shared multi-branch series protocol change a member's partition, no longer
  establishes measurements from downstream-analysis prose, kit/reagent names,
  FACS populations or ERCC spike-ins, treats RNA-exome kits as RNA libraries and
  RNA-bisulfite libraries as chemical/enzymatic measurements, and scopes sibling
  assay branches. New exact reference/comparison identities are frozen; the
  previous identities remain in reachable history.
- **Contract-preserving product corrections in the Candidate.** End-tag
  libraries (`3SEQ`, `QuantSeq FWD/REV`, `3'Seq`, `QuantSeq 3'-mRNA-Seq`) are
  excluded, ordinary strand-specific cDNA is no longer a restricted capture,
  BGI DNA-nanoball/rolling-circle construction is not native circRNA enrichment,
  RiboLace and antibody-based m5C capture are recognized, and member-scoped
  identity now outranks protocol-only sibling branches in observation and
  technology attribution (removing fail-closed sibling conflicts).
- **Compact current validation.** `validation/execution_results.tsv` now records
  the 1,000 selected observations; the pre-compaction 2,488-invocation journal
  and its failed/interrupted retry rows remain reachable in Git history and in
  the owned raw runner logs. The existing product compiler reproduces the frozen
  ledgers from the compacted representation byte-for-byte.
- **Bounded ownership follow-up (owner review 2026-10-08).** The verified defect
  groups are now restricted to evidence-qualified member relationships; a GSE
  name alone no longer assigns an owner. The member-level bounding revised the
  disclosed unrepaired product defects from 380 to 232 and recorded 42 residual
  verified reference gaps with the frozen reference identity retained. The
  corrected reference counts (`TARGET` 13,765, `NON_TARGET` 13,230,
  `UNRESOLVED` 3,333) match the frozen records exactly.

## 1.6.0 — 2026-10-02

First Formal release qualified on **WSL2 x86_64 and native macOS arm64 on the
same candidate bytes**. The accepted Stage A scope was implemented under
[issue #21](https://github.com/wzhoulab/SOP-GEO-002/issues/21), qualified under
[issue #22](https://github.com/wzhoulab/SOP-GEO-002/issues/22), and published
through [issue #23](https://github.com/wzhoulab/SOP-GEO-002/issues/23) from the
accepted [Stage A](https://github.com/wzhoulab/SOP-GEO-002/issues/20) contract.

- **G1:** precisely linked current-library SRA/ENA `adapter` and
  `sample_index` facts now populate the existing `adapter_context` and
  `sample_index_context` columns alongside GEO declarations, keeping every
  source reference. No re-demultiplexing, trimming decision or new schema.
- **G2:** explicit current-library statements that read 1 is sense/antisense to
  the original RNA/transcript now normalize to `FORWARD`/`REVERSE`. Bare
  FR/RF, kit, dUTP/UDG, double-stranded cDNA, either/or, read-2-only,
  plural-read and object-less wording stay `UNKNOWN`; opposing explicit
  declarations stay `CONFLICT`.
- **G3:** `PRESENT_RESOLVED` now requires every present UMI component to be
  interpretable without guessing: inline needs read + boundary + length;
  read-name needs the delivered read-name representation with a stated name
  boundary and length; an index-read design alone stays unresolved. A new
  bounded `molecular_umi_structure` column carries only fully resolved
  components under the frozen `representation`/`read`/`position`/`length`
  grammar; `UMI: R1 8 bp` without a boundary is `PRESENT_UNRESOLVED`.
- **G4:** UMI conflict evaluation is component-aware: simultaneous R1/R2 (or
  differing-position) components are composition, a same-component length
  contradiction is `CONFLICT`, and `R1 or R2` stays `PRESENT_UNRESOLVED`.
- **G5:** no delivered-FASTQ processing-history fields are added; the Stage A
  bounded survey did not justify them for supported RNA-seq.
- **R1:** a successful accepted formal close removes exactly the current
  invocation's promoted `.GSE.work.<invocation_id>` root after records and
  inventory complete. Failed, stopped, review, publication-failed and
  resumable occurrences retain their work state; unsafe or mismatched roots
  are refused rather than deleted.
- **R2:** one in-place FASTQ byte-progress line
  (`FASTQ: … | … MB/s | ETA … | Downloaded: n/N files`) reports real
  materialized bytes against the frozen expected bytes, caps each expected file
  at its expected size, never double counts retry/duplicate work paths, and
  advances the discrete counter only at expected size. It is display-only.
- **R3:** routine `--version` prints exactly `SOP-GEO-002 1.6.0`; internal
  release identity remains in the manifest/lifecycle authorities.
- **U1:** the controlled projection is now fetchngs 1.13.0 at commit
  `955c892d80927cee633765e6e390f9cc6b7235c9`, with the accepted direct
  `.fastq.gz` FTP route, approved/expected sets, reconciliation, completeness
  and additive delta-only acquisition unchanged. The required local
  modifications are re-applied (Python ≥3.13 charset parsing, explicit HTTPS
  `fastq_ftp`, CSV escaping in `subworkflows/local/channel_sra_create_csv`,
  disabled remote nf-core profiles, retained wget `--server-response`
  evidence). Upstream `max_memory` no longer exists; the accepted 12 GB task
  memory ceiling is held by the product-owned `process.resourceLimits`
  override. Upstream 1.13 routes/input classes outside the accepted direct
  route are not adopted.
- **U2:** Formal platform support is now **WSL2 x86_64 + native macOS arm64**.
  The accepted Stage C qualification ran the exact installed v1.6.0 payload on
  real WSL2 x86_64 and real native Apple Silicon, including supported
  acquisition, the installed v1.5.1 → v1.6.0 lifecycle upgrade, accepted-success
  work-root cleanup and real byte-level progress. Native Linux is not a
  separately qualified profile; the portable archive is a packaging format, not
  universal platform support.
- **U3:** the installed v1.5.1 → v1.6.0 upgrade is qualified through the
  installed command on both supported platforms. A transition-only response is
  supplied while the historical v1.5.1 upgrader, its rollback controls and an
  active upgrade transaction coexist; routine `--version` remains exactly
  `SOP-GEO-002 1.6.0` after transaction cleanup.
- The 11-column `BRS001_handoff.tsv` contract, three-axis scientific
  admission, GSM selection, identity, expected-artifact authority,
  reconciliation, completeness, additive-delta acquisition and
  physically-self-contained delivery are unchanged. No migration or
  compatibility machinery is added for hypothetical v1.5.1 datasets.

### Result and compatibility impact

- Existing accepted historical deliveries are not rewritten and are not
  automatically reanalyzed or backfilled; no blanket reanalysis requirement is
  introduced. Previously accepted results retain their original release
  identity.
- New v1.6.0 runs use the tightened v1.6.0 metadata, UMI and strand semantics.
- Downstream SOP-BRS-001 acceptance of the corrected producer handoff is
  producer-interface acceptance, not BRS end-to-end analysis qualification.

### Known limitations

- Unsupported numeric-offset/ordering UMI structures remain unresolved rather
  than guessed.
- Multi-generation additive inheritance remains fail-closed and unsupported.
- Acquisition remains the accepted public direct-archive `.fastq.gz` route only.
- Native Linux is not a separately qualified platform profile.
- Broader short-read coverage expansion and lifecycle tar extraction-filter
  maintenance remain deferred. On Python versions that change the default
  archive-extraction filter, the lifecycle prints an upstream `tarfile`
  deprecation warning; no failure was observed on the qualified hosts.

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
- Retain all 1,000 original joint-survey GSE observations in historical
  [v1.5.0 validation](https://github.com/wzhoulab/SOP-GEO-002/tree/v1.5.0/validation/stage_d),
  with 30,330 member rows and 18,829 metadata-only file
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
