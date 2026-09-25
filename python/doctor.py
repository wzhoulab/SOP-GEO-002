#!/usr/bin/env python3
"""Read-only v0.7 recovery doctor.

The doctor reports the most recent retained failure/stop record and a brief
plain-language explanation of its cause, using only existing records.  It does
not probe the network, filesystem capacity, executables or scientific sources,
and it never resumes, repairs, reruns, cleans up or rewrites anything.
"""

from __future__ import annotations

import argparse
import csv
import pathlib
import re
import sys

from runtime_preflight import require_supported_python

require_supported_python()

from snapshot_lifecycle import classify_candidate, discover_resumable_candidates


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
    "CANONICAL_COMPLETENESS_MISSING": "a required completeness record is missing for the recorded stage",
    "CANONICAL_COMPLETENESS_INVALID": "the recorded completeness cannot be reconciled",
    "UNKNOWN": "no specific cause was recorded",
}

CANDIDATE_NAME = re.compile(r"\.(?P<gse>GSE[0-9]+)\.candidate\.(?P<stamp>[0-9]{8}T[0-9]{6}Z)")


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
    except (OSError, csv.Error):
        return []


def _one(path):
    rows = _read_tsv(path)
    return rows[0] if len(rows) == 1 else {}


def _candidate_gse(path):
    match = CANDIDATE_NAME.search(pathlib.Path(path).name)
    return match.group("gse") if match else ""


def _recorded_time(path, workflow):
    for field in ("start_utc", "checkpoint_utc", "end_utc"):
        value = str(workflow.get(field, "") or "").strip()
        if value:
            return value
    match = CANDIDATE_NAME.search(pathlib.Path(path).name)
    if match:
        stamp = match.group("stamp")
        return f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[9:11]}:{stamp[11:13]}:{stamp[13:15]}Z"
    try:
        return pathlib.Path(path).stat().st_mtime
    except OSError:
        return 0


def _workflow_of(candidate):
    return _one(pathlib.Path(candidate) / "09_manifest" / "workflow_manifest.tsv")


def _early_cause(candidate):
    """Recover a preserved earlier cause when no workflow manifest exists."""
    candidate = pathlib.Path(candidate)
    discovery = _one(candidate / "01_metadata" / "discovery_summary.tsv")
    if discovery.get("run_result") and discovery["run_result"] != "SUCCESS":
        codes = [code for code in str(discovery.get("reason_codes", "")).split(";") if code]
        return "discovery", (codes[0] if codes else "ELIGIBILITY_REVIEW_REQUIRED")
    identity = _one(candidate / "01_metadata" / "identity_summary.tsv")
    if identity.get("top_level_result") and identity["top_level_result"] != "SUCCESS":
        codes = [code for code in str(identity.get("reason_codes", "")).split(";") if code]
        return "identity_resolution", (codes[0] if codes else "NO_SELECTED_GSM")
    preflight = _one(candidate / "work" / "metadata-validation" / "metadata_validation_summary.tsv")
    if preflight and preflight.get("validation_state") not in {None, "", "PASS"}:
        codes = [code for code in str(preflight.get("reason_codes", "")).split(";") if code]
        return "acquisition_preflight", (codes[0] if codes else "PREFLIGHT_FAILED")
    return "early_stop", "UNKNOWN"


def _describe(candidate):
    candidate = pathlib.Path(candidate)
    workflow = _workflow_of(candidate)
    if workflow:
        stage = workflow.get("failure_stage") or workflow.get("checkpoint_stage") or "recorded_stage"
        reason = workflow.get("last_failure_code") or ""
        if not reason:
            summary = _one(candidate / "09_manifest" / "run_summary.tsv")
            reason = summary.get("primary_reason_code", "")
        evidence = workflow.get("last_failure_evidence_ref") or str(candidate)
        return workflow, stage, reason or "UNKNOWN", evidence
    stage, reason = _early_cause(candidate)
    return {}, stage, reason, str(candidate)


def _advice(candidate, workflow, classification):
    if not workflow:
        if classification in {"UNFINISHED", "FAILED_OR_STOPPED"}:
            return "No recovery manifest was recorded; the run stopped before a durable checkpoint. Inspect the retained early evidence above."
        return "No reliable next action: the retained record is incomplete or ambiguous. Inspect the evidence location above."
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


def _select_latest_failure(candidates, gse):
    selected = None
    for item in candidates:
        path = item.get("path", "")
        if gse and _candidate_gse(path) != gse:
            continue
        time = _recorded_time(path, _workflow_of(path))
        if selected is None or str(time) > str(selected[0]):
            selected = (time, item)
    return selected[1] if selected else None


def main(argv=None):
    args = parse_args(argv)
    root = pathlib.Path(args.formal_root).expanduser().resolve()
    gse = args.gse.upper() if args.gse else ""
    print("SOP-GEO-002 Doctor")
    print(f"Formal root: {root}")
    try:
        candidates = discover_resumable_candidates(root, gse or None)
    except Exception:
        candidates = []
    formal = None
    if gse:
        formal_path = root / gse
        if formal_path.is_dir():
            try:
                formal = classify_candidate(formal_path, gse)
            except Exception:
                formal = {"path": formal_path, "classification": "AMBIGUOUS", "gse_accession": gse}
    if formal is not None and formal.get("classification") == "ACCEPTED_FORMAL":
        print(f"Dataset: {gse}")
        print(f"Accepted formal delivery: {formal.get('path', root / gse)}")
        print("Status: SUCCESS")
        print("Next action: none — the accepted formal result is authoritative.")
        return 0
    selected = _select_latest_failure(candidates, gse)
    if selected is None:
        if formal is not None:
            print(f"Dataset: {gse}")
            print("No retained failure record found; the formal target is not an accepted success.")
        else:
            print("No retained failure record found.")
        print("Next action: none")
        return 0
    candidate = selected.get("path", "")
    classification = selected.get("classification", "")
    workflow, stage, reason, evidence = _describe(candidate)
    print(f"Dataset: {gse or _candidate_gse(candidate) or 'unknown'}")
    print(f"Retained record: {candidate}")
    print(f"Recorded: {_recorded_time(candidate, workflow)}")
    print(f"Classification: {classification}")
    print(f"Stage: {stage}")
    print(f"Cause: {reason} — {CAUSE_TEXT.get(reason, CAUSE_TEXT['UNKNOWN'])}")
    if not workflow:
        print("Note: no final workflow manifest was recorded; the cause is read from the retained early evidence.")
    print(f"Evidence: {evidence}")
    print(f"Next action: {_advice(candidate, workflow, classification)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
