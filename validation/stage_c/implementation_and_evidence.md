# Stage C implementation and evidence

**Status: Stage C implemented for the authorized scope** on branch
`dev/v1.5.0-stage-c`, from accepted Stage B `a586c57756712e69fe2ad500504ccaf58d2c7032`.

This implements the Issue #13 implementation contract
([comment](https://github.com/wzhoulab/SOP-GEO-002/issues/13#issuecomment-5826047971))
and the P1–P9 work list, with the web-review corrections
([comment](https://github.com/wzhoulab/SOP-GEO-002/issues/13#issuecomment-5825971027))
and the user's doctor decision
([comment](https://github.com/wzhoulab/SOP-GEO-002/issues/13#issuecomment-5826004147)).

## P1–P3 - terminal interaction

- `SOP_GEO_002_v1.2.0.R`: the ordinary/recovery confirmation is exactly
  `Proceed [P] / Quit [Q]` on one line, compared case-insensitively; empty/EOF
  does not authorize. A separately invoked `--resume` now shows the target and
  proposed work then uses the same confirmation, staying inside the existing
  recovery plan. Cancellation is a concise message with exit 0; EOF keeps 130.
- `identity_core.parse_gsm_selection`: advertised control words (`All/A`,
  `Quit/Q`) are accepted case-insensitively; the uppercase GSM accession grammar
  is unchanged. `resolve_identity.prompt_selection` echoes the accepted scope.
- Every `emit_stage` description ends with `...` (R entry, resolver,
  `deliver.py`), emitted when the step starts.
- `emit_final_result` ends with a truthful `[SUCCESS]`/`[FAIL]` summary. Success
  shows the result location (or states that no usable FASTQ was published);
  failure shows `[FAIL] ... stopped during <stage>` with `Stage/Reason/Evidence`
  and the Doctor command. `STOPPED_FOR_REVIEW`, `PARTIAL` and `NONE` stay visible.

## P4 - real file progress

`deliver.py` runs the acquisition attempt with a small poller that reports
`Downloaded: {k}/{N} files` while work proceeds and a final observed count. A
file counts only when its size matches the frozen expected size, so an
in-progress partial is not reported complete. The count is files (not
SRRs/GSMs/published units), retries are not double counted, and the existing
reconciliation/publication authority is unchanged.

## P5 - Home-only and help

`bin/SOP-GEO-002` and the bundle `SOP-GEO-002` check the caller's resolved
working directory before any automatic directory change. `--help`, `--version`
and `--doctor` (and ordinary/resume) refuse a non-Home caller with exit 2; the
installed launcher's previous unconditional `cd "$HOME_DIR"` no longer defeats
the check. Help now labels bundle-install versus installed commands, lists
`--help`/`--version`/routine/doctor/maintain usage, and describes the `--maintain`
side effects. `product_lifecycle._post_activation_probe` runs its own
`--version`/`--help` validation from Home, consistent with the rule.

## P6 - Doctor (latest failure only)

`python/doctor.py` shows **only the most recent retained failure/stop** and a
brief plain-language cause, with dataset/run, recorded time, stopping stage,
evidence and a truthful next action. It reads preserved discovery/identity/
preflight evidence when the final workflow manifest was never written, so a
missing manifest does not hide the earlier cause. It never dumps candidate lists
or raw key=value records, and it is read-only. For an exhausted acquisition
(`last_attempt >= max` with incomplete units) it does **not** offer further
acquisition; already-complete delivery validation/publication recovery remains a
distinct path. Accepted formal → `Status: SUCCESS`; a missing/unreadable record
is explained, not guessed.

## P7 - Seven-section Run README

`run_summary.render_readme` now emits `README.md` at the result root in the
agreed order: Run summary, Methods draft, Key outputs, Next steps, Inputs and
task scope, Processing and interpretation, Checks and limitations. It states the
outcome, accepted counts with units, selected-scope coverage, the principal
limitation and the first usable output; key outputs use working relative links
(handoff, per-unit FASTQ files, library metadata). Methods is two sentences of
actual retrieval/organization. No-usable-result runs say so and omit false
links; partial runs identify usable units without claiming full completion. No
Supporting-records section and no duplicated inventory were added.

## P8 - Maintain summary and failure handoff

`product_lifecycle._maintain` now collects each component's actual result
(R-package maintenance, runtime preflight, projection qualification, upstream
candidate check) and prints a readable summary plus the report location, even
when R or preflight fails before later components run. `maintenance.py` no longer
hardcodes an installation-health/R-maintenance PASS. Retained stopped/failed
tasks are summarized from existing records in the same report. The R-package
install/optional-upgrade side effect is documented.

## P9 - Dependency/help agreement

`docs/installation_and_runtime.md` now states which declared floors are actually
checked (Python ≥3.11 numerically; other capabilities by presence/functional
probe), distinguishes declared support floors from observed versions, and
describes `--maintain` side effects. `README.md` and help agree with the
implemented commands and the Home-only rule. No support floor was changed to
match the development host, and no universal version engine was added.

## Verification

- Full offline suite: 27 test files, all exit 0
  (`evidence/offline_test_results.txt`), including the new
  `tests/test_stage_c_presentation.py`, the rewritten Doctor tests, and updated
  interaction/publication assertions.
- Real launcher route (development source launcher over the installed manifest):
  `--version`/`--help`/`--doctor` succeed from Home and refuse from `/tmp` with a
  clear message and exit 2; the bundle entrypoint behaves the same for
  `--help`/`--version`.
- Doctor against retained real roots: acknowledged accepted GSE186775 formal →
  `Status: SUCCESS`; the installed legacy root → most recent retained failure
  with a readable preserved cause; the exhausted GSE148465 occurrence → no
  usable further acquisition.
- Seven-section README regenerated from the retained GSE186775 projection
  (`evidence/retained_gse186775_README.md`); original Stage A delivery untouched.
- Maintain failure path covered by a focused dispatcher test (R failure →
  readable summary, partial report, exit 1).
- Survey semantics and Stage A/B handoff tests remain green; no scientific or
  delivery-contract gate was changed.

## Limitations

- No fresh full acquisition was run, so live per-file progress is verified by
  the focused poller logic and existing tests, not by a new large download.
- The full mutating `--maintain` (R-package install/upgrade and network
  candidate download) was not executed; its failure path and reporting are
  covered by a focused dispatcher test.
- The installed Formal v1.2.0 remains unchanged and does not include these
  Stage C changes; `BRS_READY` remains a producer conclusion and BRS
  end-to-end integration is still outstanding.

## Review fixes R1–R5

Web review at `88a4343` requested five presentation/diagnostic corrections
([comment](https://github.com/wzhoulab/SOP-GEO-002/issues/13#issuecomment-5826312226)).

### R1 — Doctor selects a real failure
`doctor.py` now classifies each retained candidate from existing outcome facts
and selects the most recent **real failure or review stop**. A scientifically
valid empty result (`identity_summary.tsv` `top_level_result=SUCCESS`,
`selection_mode=NONE`), a successful workflow row, an accepted formal delivery,
and an arbitrary unfinished directory without a retained cause are not failures
and cannot mask an older failure. A successful formal result no longer
short-circuits selection (removed, with the incorrect
`test_doctor_validation_recovery_and_formal_precedence` expectation replaced).
`_recorded_time` prefers the latest recorded event (`end_utc`/`checkpoint_utc`)
over the initial `start_utc`, so a long-running or resumed older occurrence is
ordered by when it actually stopped. An unreadable failure record is reported as
a limitation, not invented.

### R2 — Recovery advice follows the existing selector
`_advice` reuses `select_resumable_candidate` before offering resume. An
ambiguous/invalid record (or one the selector does not uniquely accept) explains
that no reliable automatic recovery is established. For a valid uniquely
resumable occurrence it keeps the distinction between exhausted acquisition and
already-complete validation/publication recovery. No recovery gate changed.

### R3 — README reflects actual work and cause
Section 6 lists only the steps actually executed (projected from authoritative
facts) with a **Not executed in this run** line for skipped acquisition/
publication/completeness, and states the run did not perform sequencing,
alignment or quantification. The recorded `primary_reason_code` is surfaced in
the limitation and in section 6. A reuse-only occurrence
(`REUSED_EXISTING`/`UNCHANGED`) is described as reusing the accepted delivery,
not as a fresh retrieval. A valid no-result run gets a scientific next step
instead of the Doctor command; a failure points to its recorded cause and
Doctor.

### R4 — R entry early stops and resume
The actual R entry now renders a concise `[FAIL]`/stage/reason/evidence/Doctor
summary for discovery review stops, identity/selection review stops and
preflight failures (previously they returned with only the old message). Failed
resume renders the final result from the resolved occurrence root even without
an explicit GSE, a success without an explicit GSE is also rendered from the
resolved occurrence, and successful output points to the existing Run
`README.md`. "No resumable occurrence" is reported as a stop, not a failure.
Cancellation wording and exit codes (0 for Quit, 130 for EOF) are unchanged.

### R5 — Maintain keeps early failure context
`_recent_task_rows` reads the same retained early discovery/identity/preflight
records when no workflow manifest exists, so an early cause such as
`ELIGIBILITY_EVIDENCE_CONFLICT` is preserved. Each task row carries recorded
time, dataset, product version, stage, reason and evidence location, marking
unavailable fields honestly. Scientifically valid empty results, successful runs
and directories without a retained cause are not listed as failures.

### R1–R5 verification
- Full offline suite (28 files including the new `tests/test_stage_c_r_dispatch.R`)
  all exit 0 at the fix source (`evidence/offline_test_results_r1_r5.txt`).
- Focused production-reader/renderer regressions: Doctor latest-failure and
  selector-based advice (`tests/test_v06_recovery.py`); Run README executed/
  not-executed and reason projection (`tests/test_stage_c_presentation.py`);
  R entry early-stop and final-result renderers from the actual source
  (`tests/test_stage_c_r_dispatch.R`).
- Real R entry observations in isolated task-owned roots: failed `--resume`
  without explicit GSE rendered `[FAIL] ... GSE148465 ... ACQUISITION_RETRY_EXHAUSTED`
  from a hardlinked copy of the exhausted occurrence (no download, no retry
  reset); `--resume` with no resumable occurrence reported a stop and exit 2.
- Seven-section README regenerated from the retained GSE186775 projection
  (`evidence/retained_gse186775_README.md`). Original Stage A/B evidence and the
  installed Formal were untouched.

## Second review round: R1/R3/R4/R5 follow-up

Focused re-review at `ae90d7e` accepted R2 and found bounded remaining errors in
R1/R3/R4/R5
([comment](https://github.com/wzhoulab/SOP-GEO-002/issues/13#issuecomment-5826487651)).

### R1 — unreadable records no longer erase the diagnostic
`doctor._read_tsv`/`_read_one` now catch decoding errors, `_enumerate_tolerant`
falls back to direct candidate discovery when the recovery discovery reader
raises, and an unreadable record is reported as `UNREADABLE_*` instead of
collapsing to "No retained failure record found." When the newest record is
unreadable, the most recent readable failure is noted as context. Maintenance
`_read_one` catches decoding errors and `_recent_task_rows` isolates a bad record
with an `UNREADABLE` row so a partial report is still produced.

### R3 — operations reflect actual execution
`build_summary` now carries `download_state` and `acquisition_attempt_count`.
`_operations_rows` lists Acquisition only when an attempt ran or the download
state is SUCCESS/FAILURE, and lists qualification/publication only when
reconciliation or publication actually ran, not merely because authorization
succeeded or a completeness report exists. `_not_executed` distinguishes
"authorized but did not start" and names skipped qualification/publication. A
controller-generated README regression (runtime-probe failure with zero
attempts) asserts the false acquisition row is absent.

### R4 — resume rendering follows the current invocation
`run_resume_or_doctor` selects the formal result only when the current resume
succeeded; on failure/stop it renders only the current occurrence's retained
result, so an unrelated existing formal summary can no longer be shown as this
invocation's `[SUCCESS]`.

### R5 — historical task identity
`_candidate_task_context` reads each task's own preserved `sop_version` from its
`run_summary.tsv` (or marks it unavailable); the current installation version is
no longer stamped onto historical tasks.

### Verification
- Full offline suite, all exit 0 at the fix source
  (`evidence/offline_test_results_r1_r5_round2.txt`).
- Focused regressions: Doctor unreadable-record selection
  (`tests/test_v06_recovery.py`); controller-generated README execution
  projection (`tests/test_delivery_controller.py`); README execution/reason
  projection and maintain preserved-version/unreadable isolation
  (`tests/test_stage_c_presentation.py`).
- Real R entry observations in isolated task-owned roots from Home with
  `SOP_GEO_002_ROOT` at this Stage C source: explicit-GSE `--resume` with an
  accepted formal and no recoverable occurrence reported the stop (exit 2), not
  the old formal success; failed `--resume` of the exhausted occurrence still
  rendered `[FAIL] ... ACQUISITION_RETRY_EXHAUSTED` from the current occurrence.

Correction to the previous handback: the earlier claim that
`tests/test_stage_c_presentation.py` contained executed/not-executed
regressions was inaccurate at that revision (it had layout/links, no-usable and
maintenance-failure checks). Those assertions now exist, together with the
controller-generated README regression. Test-count-independent behavior is the
basis for the claim.

## Third review round: A (doctor tolerant discovery) and B (attempted vs downloaded)

Re-review at `a3acdd8` accepted R4/R5 and found two localized defects
([comment](https://github.com/wzhoulab/SOP-GEO-002/issues/13#issuecomment-5826596281)).

### A — tolerant discovery must not manufacture recovery eligibility
When the recovery discovery reader cannot read all records, `doctor` still
enumerates and reads candidates for diagnosis, but recovery advice is no longer
derived from that rebuilt listing: `select_resumable_candidate` is consulted
only when the original recovery discovery succeeded, and the limited path states
that no reliable automatic recovery could be established. The generic
`classify_candidate` UNFINISHED meaning is not substituted for validated
recovery eligibility. The output also distinguishes "a final workflow manifest
exists but could not be read" from "no final workflow manifest was recorded".
Regressions: the GSE-filtered doctor path over a readable discovery failure plus
an unreadable workflow record must not offer resume
(`tests/test_v06_recovery.py`).

### B — attempted acquisition is not a completed download
`_operations_rows` now derives the acquisition effect from the recorded
download state and delivered/expected counts: a failed attempt is reported as
"the acquisition attempt did not complete; N of M expected FASTQ object(s)
delivered", and the completed-download wording is used only when the download
state is SUCCESS and all expected objects were delivered. The
controller-generated README regression adds the `codes=(1,)` failed-attempt case
(`tests/test_delivery_controller.py`), and the summary-based projection test
covers the failed wording (`tests/test_stage_c_presentation.py`).

### Verification
- Full offline suite, all exit 0 at the fix source
  (`evidence/offline_test_results_ab_round3.txt`).
- Direct `doctor.main` on the review fixture: the default path shows the
  unreadable record with the distinguishing note and no resume advice, and the
  `--gse GSE1` path shows the readable discovery failure with no resume advice.
- Controller fixture `run_scenario(codes=(1,))` produces a README whose
  Acquisition row describes the incomplete attempt (0 of 1 expected objects)
  rather than a completed download.
- R4/R5 and the previously accepted R2 behavior are unchanged.
