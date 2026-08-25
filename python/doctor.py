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

from snapshot_lifecycle import discover_resumable_candidates, select_resumable_candidate
from snapshot_lifecycle import read_tsv


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="SOP-GEO-002 read-only recovery doctor")
    parser.add_argument("--formal-root", required=True)
    parser.add_argument("--gse", default="")
    return parser.parse_args(argv)


def recorded_projection(candidate, workflow):
    """Project existing canonical records without recomputing scientific state."""
    root = pathlib.Path(candidate) / "09_manifest"
    result = {"completeness": "", "expected_hash": "", "reconciliation_rows": ""}
    completeness = root / "delivery_completeness.tsv"
    if completeness.is_file():
        try:
            rows = read_tsv(completeness)[1]
            gse_rows = [item for item in rows if item.get("entity_level") == "GSE"]
            if len(gse_rows) == 1:
                result["completeness"] = gse_rows[0].get("completeness", "")
        except (OSError, ValueError):
            result["completeness"] = "MALFORMED_CANONICAL_RECORD"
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
    if not result["completeness"]:
        result["completeness"] = workflow.get("delivery_completeness", "")
    if not result["expected_hash"]:
        result["expected_hash"] = workflow.get("expected_artifacts_sha256", "")
    return result


def main(argv=None):
    args = parse_args(argv)
    root = pathlib.Path(args.formal_root).expanduser().resolve()
    candidates = discover_resumable_candidates(root, args.gse or None)
    selection = select_resumable_candidate(candidates, args.gse or None)
    print(f"formal_root={root}")
    print(f"candidate_count={len(candidates)}")
    for item in candidates:
        row = item.get("record", {}).get("row", {})
        projection = recorded_projection(item.get("path", ""), row) if item.get("classification") == "UNFINISHED" else {"completeness": "", "expected_hash": "", "reconciliation_rows": ""}
        print("candidate=" + item.get("path", "") +
              "\tclassification=" + item.get("classification", "") +
              "\tgse=" + row.get("gse_accession", "") +
              "\tcheckpoint=" + row.get("checkpoint_stage", "") +
              "\tlast_attempt=" + row.get("last_attempt", "") +
              "\tcompleteness=" + projection["completeness"] +
              "\treconciliation_rows=" + projection["reconciliation_rows"] +
              "\texpected_hash=" + projection["expected_hash"] +
              "\treason=" + item.get("reason", ""))
    print("fact_precedence=CANONICAL_RECORDS>WORKFLOW_MANIFEST>COMMAND_RUNTIME_CONFIG>SUMMARY")
    if selection["status"] == "RESUMABLE":
        candidate = selection["candidate"]
        row = candidate["record"]["row"]
        print("next_action=RESUME")
        print(f"resume_gse={row.get('gse_accession', '')}")
        return 0
    print(f"next_action={selection['status']}")
    print(f"next_action_reason={selection.get('reason', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
