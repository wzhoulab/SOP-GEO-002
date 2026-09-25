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
