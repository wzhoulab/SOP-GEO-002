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


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="SOP-GEO-002 read-only recovery doctor")
    parser.add_argument("--formal-root", required=True)
    parser.add_argument("--gse", default="")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    root = pathlib.Path(args.formal_root).expanduser().resolve()
    candidates = discover_resumable_candidates(root, args.gse or None)
    selection = select_resumable_candidate(candidates, args.gse or None)
    print(f"formal_root={root}")
    print(f"candidate_count={len(candidates)}")
    for item in candidates:
        row = item.get("record", {}).get("row", {})
        print("candidate=" + item.get("path", "") +
              "\tclassification=" + item.get("classification", "") +
              "\tgse=" + row.get("gse_accession", "") +
              "\tcheckpoint=" + row.get("checkpoint_stage", "") +
              "\tlast_attempt=" + row.get("last_attempt", "") +
              "\treason=" + item.get("reason", ""))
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
