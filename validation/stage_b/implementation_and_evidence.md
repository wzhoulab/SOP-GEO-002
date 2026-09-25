# Stage B implementation and evidence

**Status: Stage B implemented, then repaired in response to review comment
[#issuecomment-5825390421](https://github.com/wzhoulab/SOP-GEO-002/issues/12#issuecomment-5825390421);
submitted for re-review (issue
[#12](https://github.com/wzhoulab/SOP-GEO-002/issues/12)).** The original
submission was not accepted (`b226e5a`); sections 1–7 record the initial
implementation and review fixes R1–R3 are recorded in section 8. This implements
the producer archive-metadata handoff and the verified GEO-002 → BRS-001 handoff
for actually delivered short-read FASTQs, and aligns the producer metadata and
`BRS_READY` summary with the settled conditional UMI/strand/method semantics. No
Stage C (result-surface redesign, `--doctor`/`--maintain`/BENEDICT alignment) or
Stage D (overall v1.5.0 revalidation/version closeout) work was started. No
merge, tag, release, Formal installation/identity change, or independent handoff
release was performed.

## 1. Object and boundary

- Task authority: issue #12. Stages B only; Stage C/D out of scope.
- Accepted Stage A base: `dev/v1.5.0-stage-a` at
  `4f2afe17590141454a5e70282a79ec2ec76168f9` (clean before Stage B work).
- Development branch: `dev/v1.5.0-stage-b`, created from the accepted Stage A
  branch. The installed Formal v1.2.0 product and all prior Stage A evidence are
  preserved and untouched.
- Effective instructions: parent `/home/yangeforever/SOP_GEO_Development/AGENTS.md`
  (BENEDICT, effective 2026-08-25, adoption update 2026-09-08). No more specific
  product `AGENTS.md` or override was found in the project.
- Pinned inheritance survey: `wzhoulab/SOP-GEO-003` at
  `20bcbe69fb6e5855935da3d2d74d0012ccc8cb4f`, materials under
  `stage1/reports/metadata/` and `stage1/tests/test_metadata_semantics.py`.

## 2. Pre-implementation inspection (retained actual outputs)

Inspection used the already accepted Stage A evidence, not a new acquisition.
Distinguish code inspection and offline projection from a fresh end-to-end run.

| Retained object | Identity / path | What it establishes |
| --- | --- | --- |
| GSE186775 complete PE delivery | `GEO002_StageA_Verification_759e2b0_20260918/paired/GSE186775/` (delivery accepted in Stage A; source `c186fdbd…`) | Actual published `SINGLE`/`PAIRED` facts, canonical headers, publication layout. |
| GSE148465 negative whole-command run | `GEO002_StageA_Verification_c186fdb_20260918/single/.GSE148465.candidate.…/` | `completed=[]`, `missing=[SRR11523531]`, empty `02_fastq/`, publication withheld. |

Confirmed existing headers (representative, exact) for the projection inputs:

- `01_metadata/accession_manifest.tsv`: `… srx_accession srr_accession …
  library_layout selection_state approval_state reason_codes`.
- `01_metadata/library_metadata.tsv`: `… organism … library_strategy
  library_selection library_prep_text strandedness … molecular_umi_context
  molecular_umi_status …`.
- `09_manifest/artifact_reconciliation.tsv`: `… library_layout artifact_role
  expected_basename observed_relative_path observation … file_qualification
  srr_completeness publication_disposition …`.
- `09_manifest/delivery_completeness.tsv`: `… entity_level entity_accession …
  complete_srr_count total_approved_srr_count … completeness
  publication_disposition …`.
- `09_manifest/sample_readiness.tsv`: `… brs_ready delivery_completeness
  reference_context_status analysis_read_structure_status
  molecular_umi_context_status reason_codes …`.

Observations that shaped the implementation:

1. The controller publishes a candidate by atomically renaming it to the formal
   path, then re-verifies reconciliation, then writes the inventory. A handoff
   written into the candidate before the rename is published atomically with the
   FASTQs and is enumerated by the existing inventory scan.
2. Publication supports a *partial* delivery: complete units publish and
   incomplete siblings are withheld (`test_v03_delivery_contract.py`,
   GSE3 case). The handoff therefore writes only the complete delivered units,
   never the withheld scope.
3. Publication is never reached for the GSE148465 negative shape (no delivered
   unit), so no handoff can appear beside missing files.
4. `BRS_READY` was per-GSM and treated a present-but-unresolved UMI as a global
   `NO`; `_umi_status` collapsed explicit "no UMI" phrases into `NOT_REPORTED`.

## 3. Implemented changes

| File | Responsibility |
| --- | --- |
| `python/brs_handoff.py` (new) | `build_handoff_rows`, `complete_unit_srrs`, `validate_handoff_rows`, `write_handoff`, `handoff_facts`. One row per complete physical unit; fixed `unit_id`/`sample_id`/`source_experiment`/`source_run`; organism+mixed context; assay/selection; SE/PE; `fastq_1`/`fastq_2` relative to the handoff directory. |
| `python/deliver.py` | Calls `_write_published_handoff` from `persist_status` during the existing atomic publication, only when all published units are complete/delivered and no negative object exists. |
| `python/run_summary.py` | Adds `brs_handoff_path`, `brs_handoff_unit_count`, `brs_handoff_fastq_count`, `producer_readiness_umi_limited_count` and a delivery README "BRS-001 handoff" section with a compact column guide and next-step note. |
| `python/v04_readiness.py` | Distinct `ABSENT` UMI state merged by meaning; declared strand direction with synthesis-state/either-or guards and strand-use/orientation separation; scoped method and RNA-selection promotion (`library_prep_text`, `rna_selection_context`); UMI structure no longer globally blocks `BRS_READY`. |
| `docs/brs_handoff.md` (new) | Field guide, unit-of-row definition, SE/PE/same-GSM examples, limits BRS owns. |
| `docs/scientific_contract.md`, `docs/download_delivery.md`, `docs/architecture_decisions.md`, `README.md` | Document the handoff and the revised conditional readiness/strand semantics. |
| Tests | `tests/test_stage_b_handoff.py` (new); updated `tests/test_v04_readiness.py`, `tests/test_v03_delivery_contract.py`, `tests/test_delivery_controller.py`; repaired stale Stage A fixtures in `tests/test_r1_scope_summary.py`. |

No second fact source, status framework, readiness framework, schema registry,
wrapper, fallback or alternate acquisition path was added.

## 4. Producer semantic alignment

- **Explicit UMI absence vs not reported.** `UMI: not used`, `no UMI`,
  `without UMI`, `absent` etc. now yield `ABSENT`; a missing statement stays
  `NOT_REPORTED`; `No UMI-based deduplication` (analysis-only) stays
  `NOT_REPORTED`. Aggregated per-GSM values include `ABSENT` and
  `MIXED_ABSENT_AND_NOT_REPORTED`.
- **Conditional readiness.** A present-but-unresolved or conflicting UMI is a
  per-unit limitation shown in `molecular_umi_context_status`; it no longer
  forces `BRS_READY=NO`. Missing/conflicting organism context, unsupported
  analysis-read structure and non-complete delivery still block readiness.
- **Strand direction.** Explicit direction declarations are read from scoped
  protocol text. `single/double-stranded` is a synthesis state, not direction;
  an unselected `either … or …` directional/non-directional workflow stays
  unresolved, not two asserted declarations; a dUTP+UDG process inference keeps
  a stranded use without inventing forward/reverse; opposing current-library
  stranded and unstranded declarations retain both sources as `CONFLICT`.
- **Handoff unit contract.** One row is one complete physical unit; withheld or
  incomplete mates are never rows and never recast as SE; no physical FASTQ is
  duplicated across rows; multi-origin `source_run` is preserved if a real merge
  ever occurs; relative paths keep an isolated delivery portable.

## 5. Verification

Repeatable offline checks (26 files, all exit 0; exact list and exits in
`evidence/offline_test_results.txt`). Live network/`Rscript` cases are skipped
and were not required for the changed responsibility:

- `tests/test_stage_b_handoff.py` — new: SE/PE rows, same-GSM multiple runs,
  incomplete PE not recast, negative/extra exclusion, ERX/ERR families,
  duplicate-file fail-closed, and portability after copying the delivery.
- `tests/test_v03_delivery_contract.py` — production controller publication of a
  partial delivery writes a handoff with only the complete unit and consistent
  run-summary fields and README section.
- `tests/test_delivery_controller.py` — happy-path publication writes the
  expected handoff; fault-injection scenarios keep it out of any SUCCESS root.
- `tests/test_v04_readiness.py` — UMI absence/distinctness, non-blocking
  unresolved UMI, strand conflict/synthesis-state/either-or semantics.
- Existing delivery, recovery, snapshot, readiness, science, identity and
  command tests continue to pass. `tests/test_r1_scope_summary.py` was failing
  before Stage B on the accepted Stage A branch because its fixtures predated the
  Stage A scoped scientific authority; its fixtures and two expectations were
  repaired to the current accepted semantics (the R1 aggregation and summary
  contract is unchanged).

Real published facts (proportionate isolated invocation, not a fresh
acquisition): `validation/stage_b/project_retained_handoff.py` runs the same
production function the controller calls at publication against the retained,
already verified GSE186775 canonical records. Result
(`evidence/retained_gse186775_handoff_projection.json`,
`evidence/retained_gse186775_BRS001_handoff.tsv`):

- One runnable PE unit: `unit_id=SRR16612849`, `sample_id=GSM5660823`,
  `source_experiment=SRX12813867`, `organism=Homo sapiens`,
  `organism_context=RESOLVED`, `assay=RNA-Seq`, `library_selection=cDNA`,
  `layout=PE`, `fastq_1/fastq_2` = the two delivered basenames.
- `brs_handoff_path=02_fastq/BRS001_handoff.tsv`,
  `brs_handoff_unit_count=1`, `brs_handoff_fastq_count=2`; the regenerated
  inventory includes the handoff and passes exact-set validation.
- After moving the whole isolated delivery directory, both FASTQ paths resolve
  from the handoff and their byte sizes match the delivered reconciliation.

Negative protection: the retained GSE148465 candidate has empty `02_fastq/`,
`completeness=NONE`, `publication_disposition=WITHHOLD`, and
`handoff_facts(...) == {relative_path: "", rows: []}`. No runnable row and no
handoff file exist for the negative occurrence. The original retained Stage A
delivery was not modified (no `BRS001_handoff.tsv` in the source directory).

## 6. Limitations and deferred issues

- No fresh network end-to-end GSE186775/GSE148465 acquisition was rerun; the
  handoff generation is attached to the ordinary publication path and verified
  by controller integration plus the retained real-facts projection. A future
  authorized acquisition will reproduce the same behavior through `persist_status`.
- A delivery published before Stage B cannot retroactively gain a handoff; a new
  delivery or a separately authorized maintenance action would be required.
- Multi-run merges and multiple complete file groups per run are not supported
  by the current acquisition contract; the handoff preserves the settled unit
  contract without inventing those shapes.
- BRS intake is not yet exercised end-to-end: `BRS_READY` remains a GEO-002
  producer conclusion, not SOP-BRS acceptance. Strandedness/UMI structure are
  carried for BRS to verify on the actual FASTQs.
- Stage C (full Run README/`--doctor`/`--maintain`/BENEDICT alignment) and Stage
  D (v1.5.0 revalidation/version closeout) are unstarted.

## 7. Repository actions

Authorized by issue #12 for Stage B: commit and push exactly `dev/v1.5.0-stage-b`
and read back the remote SHA, then comment on the issue. No PR, merge, tag,
release or Formal change is performed, and the issue is left open for review.
The local/remote SHA read-back and the issue comment are recorded in issue #12.

## 8. Review fixes R1–R3

Review comment
[#issuecomment-5825390421](https://github.com/wzhoulab/SOP-GEO-002/issues/12#issuecomment-5825390421)
found three issues in the initial submission. All three are repaired on the same
branch; the prior section records the initial implementation and is superseded by
this one where they differ.

### R1 — failed/recovered publication retained a misleading handoff

`deliver._write_published_handoff` now writes the handoff only while the
candidate is on a valid publication path (reconciliation `SUCCESS`, no
negative/extra object, every published unit complete and delivered,
`publication_state != FAILURE`, terminal state `STOPPED`/`SUCCESS`). On any
other state it removes a previously written `02_fastq/BRS001_handoff.tsv`, so a
candidate that fails rename, boundary or post-publication verification cannot
advertise runnable units, and the run summary (which reads the handoff) reflects
that. Atomic publication and valid partial deliveries are unchanged.

Regression: `tests/test_delivery_controller.py` reproduces the review's
`corrupt_boundary` injection (`state=FAILURE`, corrupt 9-byte FASTQ); it now
asserts the handoff is absent, `brs_handoff_unit_count=0`,
`brs_handoff_path=""`, and the README reports no runnable handoff.
`tests/test_v06_recovery.py` asserts the retained failed-rename candidate has no
handoff and successful supported resume publishes it.

### R2 — strand/UMI merging

`v04_readiness._normalize_strandedness` now keeps strand use distinct from
orientation: a bare stranded/directional/strand-specific declaration is
compatible with exactly one explicit orientation, and only opposing definite
orientations or an explicit unstranded declaration opposed by a stranded use are
`CONFLICT`. `_declared_strand_direction` retains both assertions in the same
field value (negative scan plus positive scan on the negative-cleaned text), so
`"TruSeq stranded mRNA kit; strandedness: unstranded"` is `CONFLICT` regardless
of field boundaries. `_umi_status` merges presence by meaning: different
explicit-absence wordings agree (`ABSENT`), and only a present/absence
opposition is `CONFLICT`. Regressions:
`test_strand_use_and_orientation_merge_by_meaning`,
`test_umi_declarations_merge_by_meaning`.

### R3 — Stage 1 method/selection/UMI inheritance and applicability

`build_library_metadata` now scopes deposited protocol text through the accepted
current-library branch resolution (`geo_eligibility.scoped_task_rows` over a
merged GEO/SRA/ENA field map) plus an explicit group-header guard
(`For tissue samples,` / `For cell-line samples,`): a declaration is used only
when the current library's own label uniquely selects its branch, otherwise it
is unassigned and not borrowed. The independently supported method and RNA
selection are promoted into `library_prep_text` and the new
`rna_selection_context` field while the archive `library_selection` enum is
preserved. UMI text statements without a leading key (for example "Libraries
contain a 10 nt UMI at the start of read 1.") are now read, giving
`PRESENT_RESOLVED` with the original sentence. Regressions:
`test_stage1_method_selection_and_umi_promotion`,
`test_shared_branch_protocol_is_not_borrowed_without_applicability`.

Retained-original verification for the named survey cases (GSE330098,
GSE309133, GSE325526, GSE316548, GSE313261) is not available in this WSL copy:
the large survey source archives are absent, as already recorded in Stage A, and
no fresh acquisition was authorized. The accepted survey semantics remain
unchanged and were re-run from the pinned tree
(`SOP-GEO-003` `20bcbe6`, `stage1/tests/test_metadata_semantics.py`, 15 tests
OK). The real retained GSE186775 GEO evidence was run through the Stage B
producer builder
(`validation/stage_b/project_retained_library_metadata.py`), which now promotes
the rRNA-removal RNA selection and the library-construction method for the
selected unit with their source refs.

### R1–R3 verification

- Full offline suite: 26 test files, all exit 0 (`evidence/offline_test_results.txt`
  bound to the pre-fix source; re-run at the review-fix source below).
- Retained real-facts handoff projection re-verified after the fixes
  (`evidence/retained_gse186775_handoff_projection.json`).
- Retained real-evidence library-metadata projection:
  `evidence/retained_gse186775_library_metadata.stage_b.tsv` and
  `..._library_metadata_projection.json`.
- Survey semantics re-run from the pinned tree: 15 tests OK.

## 9. Second review round M1–M2

Re-review at `7314ee5` accepted R1 and found two local metadata correctness
issues in the changed path (comment
[#issuecomment-5825538382](https://github.com/wzhoulab/SOP-GEO-002/issues/12#issuecomment-5825538382)).

### M1 — UMI presence merging hid structure conflicts and overstated resolution

`v04_readiness._umi_declaration`/`_umi_status` now separate presence from
structure. Each declaration yields `absent`, `present` or `unknown` presence plus
an optional structure bound only to the clause that actually describes the UMI:

- `R1 8bp UMI` + `R1 12bp UMI` -> `CONFLICT` (incompatible lengths), not
  `PRESENT_RESOLVED`.
- `Libraries contain UMIs of unknown length. Read 1 was sequenced for 150
  cycles.` -> `PRESENT_UNRESOLVED`; the 150 cycles bind to the sequencing read,
  not the UMI.
- `UMI: unknown` / `unknown` -> `NOT_REPORTED`; an explicit presence-unknown no
  longer manufactures presence, and it does not conflict with a real presence
  declaration.
- Synonymous absence still merges to `ABSENT`; a genuine present/absence
  opposition stays `CONFLICT`. Regressions:
  `test_umi_structure_conflicts_and_unknown_presence`.

### M2 — scoped merged text was attributed to nonexistent GEO records

`v04_readiness._library_fields` now builds the merged field map together with a
per-occurrence source ref that mirrors `merge_fields` order exactly (GEO values
first, then SRA/ENA facts), and `_scoped_pairs` uses that map instead of
synthesizing a GEO locator. GEO fragments reference their real
`metadata_evidence.tsv` row; SRA/ENA fragments reference the actual
`{source}:{record_type}:{record_index}`. GEO-only, SRA/ENA-only and mixed-source
assertions resolve to the retained source, and compatible duplicate statements
keep both. Regression: `test_scoped_source_refs_resolve_to_the_real_record`.

### M1–M2 verification

- Full offline suite: 26 files, all exit 0 at the fix source
  (`evidence/offline_test_results_m1_m2.txt`).
- Retained real-evidence library-metadata projection re-run after the fixes
  (`evidence/retained_gse186775_library_metadata.stage_b.tsv` and
  `evidence/retained_gse186775_library_metadata_projection.json`).
- R1 is retained and not reopened: its focused regression and the accepted
  `tests/test_v06_recovery.py` behavior are unchanged and still pass.

## 10. Third review round: M1 sufficiency and M2 duplicate origins

Focused re-review at `7af1f02` found the previous M1/M2 repairs incomplete
(comment
[#issuecomment-5825638898](https://github.com/wzhoulab/SOP-GEO-002/issues/12#issuecomment-5825638898)).
The same responsibilities were closed with minimal local changes; no general
UMI parser or new provenance system was added.

### M1 — conservative structure sufficiency

`_umi_declaration` now returns the individual read/length/offset assertions per
UMI clause plus the dimensions the statement explicitly leaves unknown, and
`_umi_status` merges them:

- `R1 8bp UMI` -> `PRESENT_RESOLVED`; `8bp UMI` -> `PRESENT_UNRESOLVED`
  (presence/length known, read identification missing).
- `UMIs are 8 nt long; their read and position are unknown.` ->
  `PRESENT_UNRESOLVED` (explicitly incomplete).
- `R1 8bp UMI. R1 12bp UMI.` in one field -> `CONFLICT`; earlier per-clause
  scanning overwrote the first assertion and missed this.
- `Libraries contain UMIs of unknown length. Read 1 was sequenced for 150
  cycles.` -> `PRESENT_UNRESOLVED`; the 150 cycles are not bound to the UMI.
- `UMI: unknown` / `unknown` -> `NOT_REPORTED`; combined with a resolved
  declaration it stays resolved, and compatible partial detail across fields
  stays compatible.
- A structure is `PRESENT_RESOLVED` only with a consistent read and length that
  are not explicitly unknown; otherwise it remains `PRESENT_UNRESOLVED`.
  Regressions: `test_umi_structure_conflicts_and_unknown_presence`.

### M2 — duplicate wording keeps every real origin

`_library_fields.add` now keeps a list of origins per merged occurrence, and
`_dedupe_pairs` merges origins for identical text instead of dropping all but
the first. `evidence_refs` is flattened and de-duplicated as tokens.

- Mixed GEO occurrence `4` + linked SRA fact for `UMIs are present.` keeps both
  `metadata_evidence.tsv:GSM1:!Sample_extract_protocol_ch1:4` and
  `NCBI_SRA:EXPERIMENT_PACKAGE:7`.
- Two identical GEO occurrences `4` and `9` keep both.
  Regressions extend `test_scoped_source_refs_resolve_to_the_real_record` with
  the mixed-source and duplicate-GEO cases.

### Verification

- Full offline suite: 26 files, all exit 0 at the fix source
  (`evidence/offline_test_results_m1_m2_round3.txt`).
- Retained real-evidence library-metadata projection re-run after the fixes
  (`evidence/retained_gse186775_library_metadata.stage_b.tsv` and
  `evidence/retained_gse186775_library_metadata_projection.json`).
- R1 and all earlier accepted evidence are retained and not reopened.

### Final localized M1 correction (unknown + explicit absence)

A focused re-review at `8024a68` accepted M2 and the structure fixes but found
one merge branch: `unknown` combined with an explicit absence fell through to
`NOT_REPORTED`. `_umi_status` now returns `ABSENT` whenever an absence assertion
is present and no presence assertion opposes it, so `unknown` (+ `no UMI`) and
`UMI: unknown` (+ `no UMI`) are `ABSENT`; unknown alone stays `NOT_REPORTED`,
unknown + present stays `PRESENT_RESOLVED`, and present/absence stays
`CONFLICT`. Raw context and references are unchanged. Direct
`_umi_status` and producer-builder regressions were added to
`test_umi_declarations_merge_by_meaning`; only the affected test
(`tests/test_v04_readiness.py`) was rerun per the review's proportionate-check
instruction.
