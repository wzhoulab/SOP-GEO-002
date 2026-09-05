#!/usr/bin/env python3
"""Read-only v0.6 recovery doctor.

The doctor consumes recorded lifecycle/workflow facts only.  It intentionally
does not probe the network, filesystem capacity, executables, subprocesses or
any scientific source.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

from runtime_preflight import require_supported_python

require_supported_python()

from snapshot_lifecycle import classify_candidate, discover_resumable_candidates, select_resumable_candidate
from snapshot_lifecycle import read_tsv
from run_topology import COMPLETENESS_FIELDS


COMPLETENESS_REQUIRED_CHECKPOINTS = {
    "QUALIFICATION_COMPLETE", "TERMINAL_RECORDS_COMPLETE", "PUBLICATION_READY",
    "PUBLICATION_FAILED_CANDIDATE_RETAINED", "ACCEPTED_FORMAL_CLOSE", "TERMINAL_NON_RESUMABLE",
}
VALID_COMPLETENESS = {"NOT_EVALUATED", "COMPLETE", "PARTIAL", "NONE", "UNRESOLVED"}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="SOP-GEO-002 read-only recovery doctor")
    parser.add_argument("--formal-root", required=True)
    parser.add_argument("--gse", default="")
    return parser.parse_args(argv)


def recorded_projection(candidate, workflow):
    """Project existing canonical records without recomputing scientific state."""
    root = pathlib.Path(candidate) / "09_manifest"
    result = {"completeness": "", "expected_hash": "", "reconciliation_rows": "",
              "canonical_status": "ABSENT", "next_action": "RESUME", "reason": ""}
    completeness = root / "delivery_completeness.tsv"
    if completeness.is_file():
        try:
            _, rows = read_tsv(completeness, COMPLETENESS_FIELDS)
            gse_rows = [item for item in rows if item.get("entity_level") == "GSE"]
            if len(gse_rows) != 1:
                raise ValueError("canonical completeness must contain exactly one GSE row")
            gse_row = gse_rows[0]
            if gse_row.get("entity_accession", "").upper() != workflow.get("gse_accession", "").upper():
                raise ValueError("canonical completeness GSE does not match workflow GSE")
            if any(gse_row.get(field, "") for field in ("parent_gse_accession", "parent_gsm_accession", "parent_srx_accession")):
                raise ValueError("canonical completeness GSE row has inconsistent parent identity")
            if gse_row.get("completeness") not in VALID_COMPLETENESS:
                raise ValueError("canonical completeness has an invalid value")
            result["completeness"] = gse_row["completeness"]
            result["canonical_status"] = "COHERENT"
            workflow_value = workflow.get("delivery_completeness", "")
            if workflow_value and workflow_value != result["completeness"]:
                result["next_action"] = "NO_SAFE_ACTION"
                result["reason"] = "CANONICAL_WORKFLOW_DISAGREEMENT"
        except (OSError, ValueError):
            result["completeness"] = "CANONICAL_RECORD_CONFLICT"
            result["canonical_status"] = "CONFLICT"
            result["next_action"] = "NO_SAFE_ACTION"
            result["reason"] = "CANONICAL_COMPLETENESS_INVALID"
    if not completeness.is_file():
        if workflow.get("checkpoint_stage") in COMPLETENESS_REQUIRED_CHECKPOINTS:
            result["completeness"] = "CANONICAL_RECORD_CONFLICT"
            result["canonical_status"] = "MISSING_REQUIRED"
            result["next_action"] = "NO_SAFE_ACTION"
            result["reason"] = "CANONICAL_COMPLETENESS_MISSING"
        else:
            result["completeness"] = "NOT_RECORDED"
    expected_hash = root / "expected_artifacts.sha256"
    if expected_hash.is_file():
        try:
            result["expected_hash"] = expected_hash.read_text(encoding="ascii").strip().split()[0]
        except (OSError, UnicodeError, IndexError):
            result["expected_hash"] = "MALFORMED_CANONICAL_RECORD"
    reconciliation = root / "artifact_reconciliation.tsv"
    if reconciliation.is_file():
        try:
            result["reconciliation_rows"] = str(max(0, len(read_tsv(reconciliation)[1])))
        except (OSError, ValueError):
            result["reconciliation_rows"] = "MALFORMED_CANONICAL_RECORD"
    if not result["expected_hash"]:
        result["expected_hash"] = workflow.get("expected_artifacts_sha256", "")
    return result


def main(argv=None):
    args = parse_args(argv)
    root = pathlib.Path(args.formal_root).expanduser().resolve()
    candidates = discover_resumable_candidates(root, args.gse or None)
    selection = select_resumable_candidate(candidates, args.gse or None)
    formal = None
    if args.gse:
        formal_path = root / args.gse.upper()
        if formal_path.is_dir():
            formal = classify_candidate(formal_path, args.gse.upper())
    print(f"formal_root={root}")
    if formal is not None:
        print("formal_target=" + str(formal.get("path", formal_path)) +
              "\tclassification=" + formal.get("classification", "") +
              "\tgse=" + formal.get("gse_accession", "") +
              "\treason=" + formal.get("reason_code", ""))
    else:
        print("formal_target=ABSENT")
    print(f"candidate_count={len(candidates)}")
    for item in candidates:
        row = item.get("record", {}).get("row", {})
        projection = recorded_projection(item.get("path", ""), row) if item.get("classification") == "UNFINISHED" else {"completeness": "", "expected_hash": "", "reconciliation_rows": "", "next_action": "", "reason": ""}
        print("candidate=" + item.get("path", "") +
              "\tclassification=" + item.get("classification", "") +
              "\tgse=" + row.get("gse_accession", "") +
              "\tcheckpoint=" + row.get("checkpoint_stage", "") +
              "\tlast_attempt=" + row.get("last_attempt", "") +
              "\tcompleteness=" + projection["completeness"] +
              "\treconciliation_rows=" + projection["reconciliation_rows"] +
              "\texpected_hash=" + projection["expected_hash"] +
              "\treason=" + (projection.get("reason") or item.get("reason", "")))
    print("fact_precedence=CANONICAL_RECORDS>WORKFLOW_MANIFEST>COMMAND_RUNTIME_CONFIG>SUMMARY")
    if formal is not None and formal.get("classification") == "ACCEPTED_FORMAL":
        print("formal_status=SUCCESS")
        print("next_action=NONE")
        print("next_action_reason=FORMAL_SUCCESS_AUTHORITATIVE")
        return 0
    if selection["status"] == "RESUMABLE":
        candidate = selection["candidate"]
        row = candidate["record"]["row"]
        projection = recorded_projection(candidate["path"], row)
        print("next_action=" + projection.get("next_action", "RESUME"))
        print("next_action_reason=" + projection.get("reason", ""))
        if projection.get("next_action") == "RESUME":
            print(f"resume_gse={row.get('gse_accession', '')}")
        return 0
    print(f"next_action={selection['status']}")
    print(f"next_action_reason={selection.get('reason', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
