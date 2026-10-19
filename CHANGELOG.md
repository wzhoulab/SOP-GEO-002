# Changelog

## 1.7.0 — release notes

**Release identity:** these notes describe the v1.7.0 product source and
archive. Publication and current-supported designation are recorded by the
official release record; this changelog does not independently declare
publication or a Current Formal status.

**Owner version decision:** 1.7.0 is confirmed as the **aggregate-minor**
release under BENEDICT Issue A §6.4
([Owner Release-GO #6259813983](https://github.com/wzhoulab/SOP-GEO-002/issues/42#issuecomment-6259813983)).
The Owner determined that the aggregate combines backward-compatible materially
expanded current-member/mixed-assay handling and ordinary Input positive
workflows with contract-preserving scientific and security repairs; the
three-axis contract is unchanged. Individual defect corrections remain
patch-like; this is an explicit aggregate version-governance decision, not a
claim of a new top-level assay contract. The scientific implementation is the
Owner-accepted Stage F **r12** module
(`python/geo_eligibility.py` SHA-256 `93f88bec…`).

### Scientific changes

The v1.7.0 package carries the accepted Stage E current-member
branch/special-assay repairs and the Stage F r2–r12 closure repairs. They remain
within the frozen three-axis contract and current-member evidence boundaries:

- shared multi-branch attribution for bracketed and construction headers,
  prefixed Ψ-RIP/CFIm25-RIP branches, parenthesised Quant-seq headers, TCP-seq
  footprint siblings, and input-arm RNA-seq;
- current-member ordinary Input handling; DNA rNMP/ribose-seq; RIP-IP identity;
  sibling protocol mentions; TCR/BCR stimulation language;
- polyribosome/TRAP and RNC-seq fractions; FLAG-tagged RBP RNA-IP; CHIRP
  identity; polysome-fraction series attribution;
- member-owned XBP1 `Library strategy: Amplicon sequencing`; IVT-RNA Input as
  synthetic control; IP-only Input fail-closed; RNA bisulfite,
  `fraction: IP`, non-none antibody + `Immunoprecipitated RNA`; `Clicked` +
  `Nascent RNA/DNA capture`.

These corrections removed confirmed unsafe approvals in the two original
frozen cohorts: XBP1 targeted amplicon 20 unique SRRs (40 GSE-member
relationships), 10 GSE151028 IVT controls, 1 GSE211058 IP-only Input, and the
17 unique/18-relationship Round-1 historical-approval audit (RNA bisulfite,
APEX IP fraction, antibody-IP and Clicked nascent capture). The 16 remaining
Round-1 historical approvals are independently supported conventional/Input
reference challenges.

### Validation

- **Round 1:** 1,000 GSE; 30,328 reference units; historical installed v1.6.0;
  reference-conditioned paired sensitivity **98.55 %** (11,718/11,891),
  specificity **99.76 %** (12,560/12,590); GSE correct TARGET recognition
  **359** (historical 355); 30 remaining reference-NON_TARGET approvals.
- **Round 2:** 1,000 GSE; 38,463 reference units; historical installed v1.6.1;
  sensitivity **95.31 %** (11,880/12,465), specificity **99.80 %**
  (16,855/16,888); GSE **585** (historical 567); 33 remaining
  reference-NON_TARGET approvals, including four independently supported
  GSE294794 pre-IP Inputs.
- r9 ran both complete rosters through the real installed development
  candidate; r11 and r12 were separately installed and replayed every changed
  GSE, inheriting unaffected r9 observations under exact-key equivalence. No
  claim is made that r12 directly reran all 2,000 GSE.
- The two rounds have separate cohorts, references and historical installed
  baselines; they are not pooled. Same-key both-determinate populations
  (25,632 / 28,030) are separately conditioned.
- **Zero reads:** `read_file_transfers_authorized=0` throughout; R1 13,136 and
  R2 13,015 exact pretransfer relationships were examined. ENA/SRA source gaps
  and review stops remain source observations, not biological classifications.
- 30 R1 + 77 R2 new fail-closed `UNRESOLVED/ASSAY_REVIEW_REQUIRED` and 12
  GSE194172 unresolved members are disclosed sensitivity limits. GSE15292’s
  936 units remain unavailable.

### Security hardening (G6 P1 remediation)

- The controlled ENA FASTQ transport now validates the full-execution URL at
  both metadata transformation and the real Nextflow shell task. External
  locations must use the fixed `ftp.sra.ebi.ac.uk` HTTPS host and `/vol1/`
  `.fastq.gz` path grammar; shell metacharacters, unexpected hosts, unsafe
  paths, invalid run identifiers and invalid MD5 values are rejected.
- Download arguments, run identifiers, MD5 values and output names are shell
  single-quoted, and `wget` receives the URL after `--`. SINGLE/PAIRED naming,
  mate relationships, MD5 verification and the existing HTTPS conversion are
  preserved.
- The optional `--maintain` upstream-source extractor now accepts only a
  single archive root containing ordinary files and directories, with explicit
  rejection of absolute paths, traversal, symlinks, hardlinks and special
  members. It remains non-activating and does not replace the Formal installer
  extractor.
- The controlled fetchngs projection inventory and provenance hash were
  updated for the local security patch. The accepted r12 scientific module is
  unchanged.

### G6 final security closure

- The controlled workflow now enforces a **FTP-only route invariant** when the
  product calls it with `--download_method ftp`. If full-execution metadata
  refetch lacks a supported direct FASTQ URL (or a required paired mate), the
  run fails with `GEO-002_FTP_ONLY_ROUTE` before any download task is submitted.
  It cannot silently select SRA-tools/prefetch/fasterq-dump, Aspera, fastq-dl
  or another acquisition route for that product call. Normal direct SINGLE and
  PAIRED FASTQ, approved SRR/expected-artifact scope, MD5/size checks, retry and
  user authorization are preserved.
- The ENA runinfo translator now parses the complete source FASTQ URL and MD5
  lists before cardinality checks. Three-or-more files, URL/MD5 count
  disagreement, empty fields, and layout/mate inconsistency fail closed instead
  of being narrowed by a trailing `[-2:]` slice.

### Documentation and release preparation

- G7 establishes a version-first validation library:
  `validation/v1.6.1/`, `validation/v1.6.2/`, `validation/v1.7.0/`, with
  retained legacy entries for v1.5.0/v1.5.1/v1.6.0. The large frozen machine
  and reference tables remain at their canonical paths where path-bound;
  version pages link to them without duplicating data.
- The original G7 pre-migration inventory is preserved at
  `validation/stage_g/frozen_inventory.tsv`; the relocation ledger and post-
  migration inventory are under `validation/v1.7.0/qualification/`.
- Main README, installation/runtime guide, CHANGELOG and release metadata are
  updated for the v1.7.0 package. The r12 scientific module remains
  byte-identical.
- Release-candidate packaging and isolated lifecycle qualification are recorded
  in `validation/v1.7.0/qualification/README.md`.

### Support and upgrade boundary

The v1.7.0 scientific module was qualified from the r9/r11/r12 installed
evidence on **WSL2 x86_64**. Native macOS arm64 for v1.7.0 is **not yet tested or requalified;
compatibility is unknown**. This records a pending qualification, not a macOS platform-defect or
withdrawal determination. The historical v1.6.2 native macOS
arm64 qualification remains applicable to that exact v1.6.2 payload only and
is not evidence for changed v1.7.0 science. The recorded v1.6.2 → v1.7.0
upgrade route is described in the release qualification record; current-
supported designation is defined by the official release record.

## 1.6.2 — 2026-10-13

Validation evidence, documentation and version/packaging closeout over v1.6.1;
closed out under
[issue #32](https://github.com/wzhoulab/SOP-GEO-002/issues/32) from the
accepted second-round Stage [issue #30](https://github.com/wzhoulab/SOP-GEO-002/issues/30)
(reference/cohort) and [issue #31](https://github.com/wzhoulab/SOP-GEO-002/issues/31)
(installed-product stress test). **No scientific behavior, contract, supported
acquisition route or platform scope changes**: the runtime, science, config and
controlled vendor payloads are byte-identical to the exact v1.6.1 release.

- **Principal new validation evidence:** the second independently accepted,
  target-positive 1,000-GSE cohort and member reference (38,463 units =
  19,927 TARGET / 18,346 NON_TARGET / 190 UNRESOLVED; A500/B500; 448
  mixed-confirmed / 52 mixed-unconfirmed) plus the full zero-reads stress test
  measured with the **exact installed v1.6.1 Formal** — 1,000/1,000
  observations, GSE correct target recognition 567/1,000, all-target coverage
  11,271/19,927 (paired-determinate sensitivity 91.1%), non-target false
  approvals 159/18,346 (paired-determinate specificity 99.05%), and the
  disclosed pre-transfer risk that 129 of those units entered frozen expected
  sets (211 expected FASTQ objects in 12 GSEs) with zero reads transferred.
- **Validation navigation:** `validation/README.md` is now the single
  first-reading entry for the v1.6.2 evidence; the first-round v1.6.0-measured /
  v1.6.1-corrected evidence is retained with its original identity under a
  clearly marked historical section.
- **Known unfixed problems are disclosed, not repaired:** the 159 false
  non-target approvals above and the first-round 232 confirmed product-defect
  relationships (154 sibling task leak, 47 special RNA assays, 31 sibling
  technology conflicts) remain recorded. This release makes **no** cohort-wide
  v1.6.2 installed-product performance claim.
- **Version/packaging reconciliation:** `VERSION`, the versioned R engine
  filename, the launcher/build/installed manifest version projection,
  Quick Start, this changelog, the installation/runtime guide and the
  maintainer instruction file now read v1.6.2; the archive
  `SOP-GEO-002-v1.6.2.tar.gz` and its `.sha256` sidecar are published from the
  verified release tree. Existing runs and historical results keep their
  original product identities and are not rerun or relabelled.

## 1.6.1 — 2026-10-08

Contract-preserving patch release over v1.6.0, closed out under
[issue #26](https://github.com/wzhoulab/SOP-GEO-002/issues/26) from the accepted
Stage [issue #25](https://github.com/wzhoulab/SOP-GEO-002/issues/25). The frozen
scientific contract, supported acquisition route, platform scope, and zero-read
boundary are unchanged; existing user runs and historical results are not
rerun or relabelled.

**Scientific corrections (implementation defects only)**

- **End-tag libraries** (`3SEQ`, `QuantSeq FWD/REV`, `3'Seq`,
  `QuantSeq 3'-mRNA-Seq`) are no longer admitted as conventional
  transcriptomes.
- **Ordinary strand-specific cDNA** wording no longer triggers a restricted
  target capture.
- **BGI DNA-nanoball/rolling-circle library construction** is no longer native
  circRNA enrichment.
- **RiboLace** ribosome profiling and **antibody-based m5C capture** are now
  recognized.
- **Member-scoped identity now outranks protocol-only sibling branches** in
  observation and technology attribution, removing fail-closed conflicts
  produced by shared series protocols that describe a sibling single-cell or
  long-read workflow.

**Validation evidence**

- The accepted Stage evidence set is the complete 1,000-GSE stress test
  measured with the exact installed v1.6.0 Formal product against an
  independently reconstructed reference, with explicit denominators,
  abstentions, supported pre-transfer outcomes and zero read-file transfer.
- The corrected reference counts are `TARGET=13,765`, `NON_TARGET=13,230`,
  `UNRESOLVED=3,333` (30,328 members; 26,995 determinate). The reference is a
  qualified reconstruction, not an infallible external gold standard: 42
  verified residual reference errors are recorded as known incorrect labels.
- Discrepancy ownership is evidence-qualified per member: 1,303 verified
  product-defect rows (1,071 corrected in this release, 232 confirmed but
  unfixed), 2,057 source/environment rows, 32 identity gaps, 42 reference
  errors, 8,697 unresolved-ownership rows, and no confirmed scientific-contract
  counterexample. `validation/README.md` is the first-reading entry and
  includes an evidence-to-next-action handoff for v1.6.2/v1.7.0 planning.
- Sixteen focused installed-v1.6.1-Candidate runs verify the corrected entry
  paths, including deliberately still-failing controls; no full 1,000-GSE
  v1.6.1 Candidate rerun or fresh macOS arm64 requalification is claimed.

**Lifecycle, packaging and documentation**

- `VERSION`, the installed `SOP-GEO-002 --version` output, the R engine
  filename, the archive name `SOP-GEO-002-v1.6.1.tar.gz`, the release manifest
  and all user-facing version references identify v1.6.1.
- The directly qualified upgrade route is installed v1.6.0 → exact v1.6.1
  archive through the installed command; older releases keep their historical
  qualified steps.
- Unchanged runtime, packaging and acquisition components inherit the accepted
  v1.6.0 WSL2 x86_64 and native macOS arm64 qualification; the v1.6.1-specific
  scientific corrections were focused-verified on WSL2 x86_64. See
  `validation/v1.6.1_release_closeout.md` for exact identities and limits.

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
