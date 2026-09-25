# Stage B implementation and evidence

**Status: Stage B complete for the authorized scope** (issue
[#12](https://github.com/wzhoulab/SOP-GEO-002/issues/12)). This implements the
producer archive-metadata handoff and the verified GEO-002 → BRS-001 handoff for
actually delivered short-read FASTQs, and aligns the producer `BRS_READY`
summary with the settled conditional UMI/strand semantics. No Stage C
(result-surface redesign, `--doctor`/`--maintain`/BENEDICT alignment) or Stage D
(overall v1.5.0 revalidation/version closeout) work was started. No merge, tag,
release, Formal installation/identity change, or independent handoff release was
performed.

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
| `python/v04_readiness.py` | Distinct `ABSENT` UMI state (guarded against analysis-only statements); declared strand-direction extraction with synthesis-state and either/or guards; UMI structure no longer globally blocks `BRS_READY`. |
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
