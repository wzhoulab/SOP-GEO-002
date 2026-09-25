#!/usr/bin/env python3
"""Project the Stage B BRS-001 handoff over retained real published facts.

This is a proportionate isolated invocation, not a fresh acquisition.  It runs
the same production function that the delivery controller calls at publication
(``deliver._write_published_handoff``) against the retained, already verified
GSE186775 canonical records, so the projection cannot invent facts that the
retained delivery does not carry.  The caller operates on an isolated copy and
records the resulting rows, summary fields and portability check.
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

import deliver  # noqa: E402
from brs_handoff import HANDOFF_FILENAME, handoff_facts  # noqa: E402
from delivery_core import validate_artifact_inventory  # noqa: E402
from run_summary import read_tsv, write_run_summary  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--delivery", required=True)
    parser.add_argument("--gse", required=True)
    parser.add_argument("--project-root", default=str(ROOT))
    args = parser.parse_args(argv)

    delivery = pathlib.Path(args.delivery).resolve()
    metadata = delivery / "01_metadata"
    manifests = delivery / "09_manifest"
    approved_srrs = (manifests / "approved_srrs.txt").read_text(encoding="ascii").splitlines()
    manifest = read_tsv(manifests / "accession_manifest.tsv")

    file_rows = []
    for row in read_tsv(manifests / "artifact_reconciliation.tsv"):
        if row.get("file_qualification") == "QUALIFIED" and row.get("observation") == "PRESENT":
            file_rows.append({
                "object_role": "EXPECTED_OBJECT", "srr": row.get("srr_accession", ""),
                "library_layout": row.get("library_layout", ""), "mate": row.get("artifact_role", ""),
                "basename": row.get("expected_basename", ""), "state": "DELIVERED",
            })

    context = deliver.Context(
        args.gse, metadata, delivery, delivery, delivery,
        pathlib.Path(args.project_root), pathlib.Path(args.project_root), manifests, True,
    )
    context.approved = {"srrs": sorted(approved_srrs), "manifest": manifest, "summary": {}, "sha256": "", "bytes": b""}
    context.stages["reconciliation_state"] = deliver.SUCCESS
    deliver._write_published_handoff(context, file_rows, sorted(approved_srrs), deliver.SUCCESS)
    write_run_summary(delivery, metadata)
    deliver.DeliveryController()._inventory(context, file_rows)
    inventory = validate_artifact_inventory(delivery)
    facts = handoff_facts(delivery)
    summary = read_tsv(manifests / "run_summary.tsv")[0]
    result = {
        "delivery": str(delivery),
        "handoff_relative_path": facts["relative_path"],
        "handoff_units": [
            {key: row.get(key, "") for key in ("unit_id", "sample_id", "source_experiment", "source_run",
                                               "organism", "organism_context", "assay", "library_selection",
                                               "layout", "fastq_1", "fastq_2")}
            for row in facts["rows"]
        ],
        "summary": {
            "brs_handoff_path": summary.get("brs_handoff_path", ""),
            "brs_handoff_unit_count": summary.get("brs_handoff_unit_count", ""),
            "brs_handoff_fastq_count": summary.get("brs_handoff_fastq_count", ""),
            "producer_readiness_umi_limited_count": summary.get("producer_readiness_umi_limited_count", ""),
        },
        "handoff_file_present": (delivery / "02_fastq" / HANDOFF_FILENAME).is_file(),
        "inventory_rows": len(inventory),
        "inventory_includes_handoff": any(row.get("relative_path") == "02_fastq/" + HANDOFF_FILENAME for row in inventory),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
