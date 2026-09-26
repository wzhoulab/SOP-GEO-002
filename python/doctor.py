#!/usr/bin/env python3
"""Read-only v0.7 recovery doctor.

The doctor reports the most recent retained failure or review stop and a brief
plain-language explanation of its cause, using only existing records.  A
scientifically valid empty result, a successful formal delivery and an arbitrary
unfinished directory are not failures.  It does not probe the network,
filesystem capacity, executables or scientific sources, and it never resumes,
repairs, reruns, cleans up or rewrites anything.
"""

from __future__ import annotations

import argparse
import csv
import pathlib
import re
import sys

from runtime_preflight import require_supported_python

require_supported_python()

from snapshot_lifecycle import classify_candidate, discover_resumable_candidates, select_resumable_candidate


CAUSE_TEXT = {
    "ACQUISITION_RETRY_EXHAUSTED": "the bounded acquisition retries were exhausted before the expected files arrived",
    "FETCHNGS_EXIT_NONZERO": "the acquisition workflow exited before completing the expected files",
    "DOWNLOAD_NOT_AUTHORIZED": "the run stopped before download authorization",
    "ACQUISITION_ATTEMPT_FAILED": "an acquisition attempt failed before all expected files arrived",
    "PUBLICATION_FAILED_CANDIDATE_RETAINED": "publication did not complete; the candidate was retained",
    "POST_PUBLICATION_VERIFICATION_FAILED": "post-publication verification did not pass",
    "NO_SELECTED_GSM": "no GSM was selectable after scientific eligibility",
    "SELECTED_GSM_NOT_ELIGIBLE": "the selected GSM was not final ELIGIBLE",
    "ELIGIBILITY_REVIEW_REQUIRED": "scientific eligibility needed review before a decision",
    "ELIGIBILITY_EVIDENCE_CONFLICT": "scientific evidence conflicted for a member",
    "ELIGIBILITY_EVIDENCE_INCOMPLETE": "scientific evidence was incomplete for a member",
    "SOURCE_TEMPORARY_UNAVAILABLE": "an official source was temporarily unavailable",
    "SOURCE_ASYMMETRY": "an official source did not report the same relationship",
    "SRX_SCOPE_UNRESOLVED": "an experiment's technical scope could not be resolved",
    "PREFLIGHT_FAILED": "the acquisition preflight did not pass",
    "PREFLIGHT_REVIEW": "the acquisition preflight stopped for review",
    "ENA_FILE_FACTS_AMBIGUOUS": "ENA metadata does not establish the required read-file and mate identities",
    "ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED": "no ENA read-file facts were observed for one or more approved runs",
    "UNREADABLE_WORKFLOW_RECORD": "the retained workflow record could not be read",
    "UNREADABLE_EARLY_RECORD": "a retained early record could not be read",
    "UNREADABLE_FAILURE_RECORD": "the retained failure record could not be read",
    "UNKNOWN": "no specific cause was recorded",
}

CANDIDATE_NAME = re.compile(r"\.(?P<gse>GSE[0-9]+)\.candidate\.(?P<stamp>[0-9]{8}T[0-9]{6}Z)")
TIME_FIELDS = ("end_utc", "checkpoint_utc", "start_utc")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="SOP-GEO-002 read-only recovery doctor")
    parser.add_argument("--formal-root", required=True)
    parser.add_argument("--gse", default="")
    return parser.parse_args(argv)


def _read_tsv(path):
    path = pathlib.Path(path)
    if not path.is_file():
        return []
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle, delimiter="\t"))
    except (OSError, csv.Error, UnicodeError):
        return []


def _one(path):
    rows = _read_tsv(path)
    return rows[0] if len(rows) == 1 else {}


def _candidate_gse(path):
    match = CANDIDATE_NAME.search(pathlib.Path(path).name)
    return match.group("gse") if match else ""


def _name_time(path):
    match = CANDIDATE_NAME.search(pathlib.Path(path).name)
    if not match:
        return ""
    stamp = match.group("stamp")
    return f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[9:11]}:{stamp[11:13]}:{stamp[13:15]}Z"


def _recorded_time(path, workflow):
    """Prefer the latest recorded event time over the initial start time."""
    recorded = [str(workflow.get(field, "") or "").strip() for field in TIME_FIELDS]
    recorded = [value for value in recorded if value]
    if recorded:
        return max(recorded)
    named = _name_time(path)
    if named:
        return named
    try:
        return pathlib.Path(path).stat().st_mtime
    except OSError:
        return 0


def _first_code(value, fallback):
    codes = [code for code in str(value or "").split(";") if code]
    return codes[0] if codes else fallback


def _early_failure(records, candidate, fallback):
    for path, stage, code in records:
        if not path.is_file():
            continue
        row = _one(path)
        if not row:
            return {"stage": stage, "reason": "UNREADABLE_EARLY_RECORD", "evidence": str(path),
                    "unreadable": True, "workflow": {}, "workflow_present": False}
    for path, stage, code in records:
        if path.is_file():
            return {"stage": stage, "reason": _first_code(_one(path).get("reason_codes", ""), code),
                    "evidence": str(candidate), "unreadable": False, "workflow": {}, "workflow_present": False}
    return {"stage": "early_stop", "reason": fallback, "evidence": str(candidate),
            "unreadable": False, "workflow": {}, "workflow_present": False}


def _failure_record(candidate):
    """Return a failure/stop record, or None for success/valid-empty/unknown dirs."""
    candidate = pathlib.Path(candidate)
    workflow_path = candidate / "09_manifest" / "workflow_manifest.tsv"
    if workflow_path.is_file():
        workflow = _one(workflow_path)
        if not workflow:
            return {"stage": "recorded_stage", "reason": "UNREADABLE_WORKFLOW_RECORD",
                    "evidence": str(workflow_path), "unreadable": True, "workflow": {}, "workflow_present": True}
        if workflow.get("top_level_result") == "SUCCESS":
            return None
        stage = workflow.get("failure_stage") or workflow.get("checkpoint_stage") or "recorded_stage"
        reason = workflow.get("last_failure_code") or ""
        if not reason:
            reason = _one(candidate / "09_manifest" / "run_summary.tsv").get("primary_reason_code", "")
        return {"stage": stage, "reason": reason or "UNKNOWN",
                "evidence": workflow.get("last_failure_evidence_ref") or str(candidate),
                "unreadable": False, "workflow": workflow, "workflow_present": True}
    discovery = candidate / "01_metadata" / "discovery_summary.tsv"
    identity = candidate / "01_metadata" / "identity_summary.tsv"
    preflight = candidate / "work" / "metadata-validation" / "metadata_validation_summary.tsv"
    if not any(path.is_file() for path in (discovery, identity, preflight)):
        return None  # arbitrary unfinished directory without a retained cause
    discovery_row = _one(discovery)
    identity_row = _one(identity)
    preflight_row = _one(preflight)
    for path, row in ((discovery, discovery_row), (identity, identity_row), (preflight, preflight_row)):
        if path.is_file() and not row:
            return {"stage": "early_stop", "reason": "UNREADABLE_EARLY_RECORD", "evidence": str(path),
                    "unreadable": True, "workflow": {}, "workflow_present": False}
    if discovery_row.get("run_result") and discovery_row["run_result"] != "SUCCESS":
        return _early_failure([(discovery, "geo_discovery", "ELIGIBILITY_REVIEW_REQUIRED")], candidate,
                              "ELIGIBILITY_REVIEW_REQUIRED")
    if identity_row.get("top_level_result") and identity_row["top_level_result"] != "SUCCESS":
        return _early_failure([(identity, "identity_resolution", "NO_SELECTED_GSM")], candidate, "NO_SELECTED_GSM")
    if identity_row.get("top_level_result") == "SUCCESS" and identity_row.get("selection_mode") == "NONE":
        return None  # valid no-selectable-GSM result, not a failure
    if preflight_row.get("validation_state") not in {None, "", "PASS"}:
        return _early_failure([(preflight, "acquisition_preflight", "PREFLIGHT_FAILED")], candidate, "PREFLIGHT_FAILED")
    return None


def _advice(record, classification, resume_selected, discovery_limited=False):
    if discovery_limited:
        return "No reliable automatic recovery could be established: the retained recovery records could not all be read. Inspect the evidence location above."
    if record.get("unreadable"):
        return "No reliable automatic recovery: the retained failure record cannot be read. Inspect the evidence location above."
    if classification != "UNFINISHED":
        state = classification or "unavailable"
        return f"No reliable automatic recovery is established: the retained record is {state}. Inspect the evidence location above."
    if not resume_selected:
        return "No reliable automatic recovery is established: the recovery selector did not uniquely accept this occurrence. Inspect the evidence location above."
    workflow = record.get("workflow", {})
    completeness = workflow.get("delivery_completeness", "")
    publication = workflow.get("publication_state", "")
    try:
        delivered = int(workflow.get("delivered_srr_count", "0") or 0)
        approved = int(workflow.get("approved_srr_count", "0") or 0)
        last = int(workflow.get("last_attempt", "0") or 0)
        maximum = int(workflow.get("max_acquisition_attempts", "3") or 3)
    except (TypeError, ValueError):
        return "Inspect the evidence above; recorded attempt or count fields are unreadable."
    gse = workflow.get("gse_accession", "")
    if completeness in {"COMPLETE", "PARTIAL"} and publication != "SUCCESS":
        return f"Resume can complete validation/publication of the already delivered files: cd ~; SOP-GEO-002 {gse} --resume"
    if approved and delivered >= approved:
        return f"The approved units are already complete; resume can finish validation/publication: cd ~; SOP-GEO-002 {gse} --resume"
    if last and maximum and last >= maximum:
        return "No usable further acquisition: the retained retry budget is exhausted. The evidence above is the recorded outcome; no new run is implied."
    return f"Resume the retained occurrence: cd ~; SOP-GEO-002 {gse} --resume"


def _latest_failure(candidates, gse, require_readable=False):
    selected = None
    for item in candidates:
        path = item.get("path", "")
        if gse and _candidate_gse(path) != gse:
            continue
        record = _failure_record(path)
        if record is None or (require_readable and record.get("unreadable")):
            continue
        time = _recorded_time(path, record.get("workflow", {}))
        if selected is None or str(time) > str(selected[0]):
            selected = (time, path, record, item.get("classification", ""))
    return selected


def _enumerate_tolerant(root, gse):
    """Enumerate retained candidates, tolerating one unreadable record."""
    try:
        return discover_resumable_candidates(root, gse or None), False
    except Exception:
        paths = sorted((path for path in root.glob(".GSE*.candidate.*") if path.is_dir()),
                       key=lambda path: path.name)
        if gse:
            paths = [path for path in paths if _candidate_gse(str(path)) == gse]
        items = []
        for path in paths:
            try:
                classification = classify_candidate(path, gse or _candidate_gse(str(path))).get("classification", "")
            except Exception:
                classification = ""
            items.append({"path": str(path), "classification": classification})
        return items, True


def main(argv=None):
    args = parse_args(argv)
    root = pathlib.Path(args.formal_root).expanduser().resolve()
    gse = args.gse.upper() if args.gse else ""
    print("SOP-GEO-002 Doctor")
    print(f"Formal root: {root}")
    candidates, discovery_limited = _enumerate_tolerant(root, gse)
    selected = _latest_failure(candidates, gse)
    if selected is None:
        if discovery_limited:
            print("No reliably readable retained failure record was found; some retained diagnostic evidence could not be read.")
        else:
            print("No retained failure record found.")
        print("Next action: none")
        return 0
    time, path, record, classification = selected
    resume_selected = False
    if not discovery_limited:
        # Recovery advice uses only the original recovery validation/selection
        # authority; a listing rebuilt after recovery discovery failed must not
        # become a validated recovery candidate list.
        try:
            selection = select_resumable_candidate(candidates, gse or None)
            resume_selected = (selection.get("status") == "RESUMABLE"
                               and selection.get("candidate", {}).get("path") == path)
        except Exception:
            resume_selected = False
    else:
        classification = ""
    print(f"Dataset: {gse or _candidate_gse(path) or 'unknown'}")
    print(f"Retained record: {path}")
    print(f"Recorded: {_recorded_time(path, record.get('workflow', {}))}")
    print(f"Classification: {classification}")
    print(f"Stage: {record.get('stage', '')}")
    reason = record.get("reason", "UNKNOWN")
    print(f"Cause: {reason} — {CAUSE_TEXT.get(reason, CAUSE_TEXT['UNKNOWN'])}")
    if record.get("workflow_present") and not record.get("workflow"):
        print("Note: a final workflow manifest exists but could not be read.")
    elif not record.get("workflow_present"):
        print("Note: no final workflow manifest was recorded; the cause is read from the retained early evidence.")
    if discovery_limited:
        print("Note: the recovery discovery reader could not read all records; unreadable/incomplete diagnostic evidence is present.")
    if record.get("unreadable"):
        alternate = _latest_failure(candidates, gse, require_readable=True)
        if alternate is not None and alternate[1] != path:
            print(f"Also noted: a readable retained failure exists at {alternate[1]} "
                  f"(recorded {alternate[0]}; cause {alternate[2].get('reason', 'UNKNOWN')}).")
    print(f"Evidence: {record.get('evidence', path)}")
    print(f"Next action: {_advice(record, classification, resume_selected, discovery_limited)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
