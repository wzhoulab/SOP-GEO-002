#!/usr/bin/env python3
"""Maintainer-only, no-download Phase II metadata validation boundary."""

from __future__ import annotations

import argparse
import csv
import pathlib
import subprocess

from delivery_core import expected_file_facts, parse_resolved_sets, validate_approved, write_execution_input
from run_topology import evaluate_phase_ii_slice, summarize_run_file_facts

SCHEMA = "0.1.0-dev"
PASS, STOPPED, FAILURE = "PASS", "STOPPED_FOR_REVIEW", "FAILURE"
EXIT_CODES = {PASS: 0, STOPPED: 2, FAILURE: 1}


def write_tsv(path, fields, rows):
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)
    temporary.replace(path)


class NextflowMetadataRunner:
    def __init__(self, executable): self.executable = pathlib.Path(executable).resolve()
    def run(self, execution_input, outdir):
        command = [str(self.executable), "run", "nf-core/fetchngs", "-r", "1.12.0",
                   "-profile", "conda", "--input", str(execution_input), "--outdir", str(outdir),
                   "--skip_fastq_download", "--download_method", "ftp", "--max_memory", "12.GB"]
        return subprocess.run(command, check=False).returncode


class MetadataValidationController:
    def __init__(self, preflight_runner, download_runner):
        self.preflight_runner = preflight_runner
        self.download_runner = download_runner

    def run(self, identity_dir, validation_root):
        root = pathlib.Path(validation_root); root.mkdir(parents=True, exist_ok=True)
        state, reasons, approved, summaries, resolution_rows, preflight_exit = FAILURE, [], None, [], [], "NOT_STARTED"
        try:
            approved = validate_approved(identity_dir)
            resolution_rows = [{"srr_accession":srr,"approval_state":"APPROVED","resolution_state":"NOT_STARTED","reason_code":""} for srr in approved["srrs"]]
            execution_input = root / "execution_input.csv"
            write_execution_input(execution_input, approved)
            preflight = root / "preflight"
            preflight_exit = self.preflight_runner.run(execution_input, preflight)
            if preflight_exit != 0:
                reasons = ["FETCHNGS_METADATA_EXIT_NONZERO"]
                return self._persist(root, FAILURE, reasons, approved, summaries, resolution_rows, preflight_exit)
            resolved, _ = parse_resolved_sets(preflight)
            extra = sorted(set(resolved) - set(approved["srrs"]))
            missing = sorted(set(approved["srrs"]) - set(resolved))
            resolution_rows = []
            for srr in sorted(set(approved["srrs"]) | set(resolved)):
                if srr in extra: resolution_rows.append({"srr_accession":srr,"approval_state":"WITHHELD","resolution_state":"EXTRA","reason_code":"METADATA_EXTRA_SRR"})
                elif srr in missing: resolution_rows.append({"srr_accession":srr,"approval_state":"APPROVED","resolution_state":"MISSING","reason_code":"METADATA_MISSING_SRR"})
                else: resolution_rows.append({"srr_accession":srr,"approval_state":"APPROVED","resolution_state":"MATCHED","reason_code":""})
            if extra or missing:
                reasons = (["METADATA_EXTRA_SRR"] if extra else []) + (["METADATA_MISSING_SRR"] if missing else [])
                return self._persist(root, STOPPED, reasons, approved, summaries, resolution_rows, preflight_exit)
            facts = expected_file_facts(preflight / "samplesheet" / "samplesheet.csv")
            summaries = summarize_run_file_facts(facts)
            state, reasons = evaluate_phase_ii_slice(approved["manifest"], summaries)
            return self._persist(root, state, reasons, approved, summaries, resolution_rows, preflight_exit)
        except Exception as error:
            reasons = ["METADATA_VALIDATION_TECHNICAL_FAILURE", type(error).__name__]
            return self._persist(root, FAILURE, reasons, approved, summaries, resolution_rows, preflight_exit)

    def _persist(self, root, state, reasons, approved, summaries, resolution_rows, preflight_exit):
        topology_fields = ["schema_version", "srr_accession", "observed_layouts", "expected_fastq_count",
                           "expected_bytes", "expected_basenames", "remote_md5s", "file_facts_complete"]
        topology_rows = [dict(row, schema_version=SCHEMA) for row in summaries]
        write_tsv(root / "run_topology_validation.tsv", topology_fields, topology_rows)
        resolution_fields = ["schema_version","srr_accession","approval_state","resolution_state","reason_code"]
        write_tsv(root / "metadata_resolution.tsv", resolution_fields, [dict(row,schema_version=SCHEMA) for row in resolution_rows])
        summary = {"schema_version":SCHEMA, "validation_state":state, "download_authorized":"FALSE",
                   "preflight_exit_code":preflight_exit, "approved_srr_count":len(approved["srrs"]) if approved else 0,
                   "approved_set_sha256":approved["sha256"] if approved else "", "validated_srr_count":len(summaries),
                   "expected_file_count":sum(row["expected_fastq_count"] for row in summaries),
                   "expected_bytes":sum(row["expected_bytes"] for row in summaries),
                   "reason_codes":";".join(sorted(set(reasons)))}
        write_tsv(root / "metadata_validation_summary.tsv", list(summary), [summary])
        return state


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--maintainer-metadata-only", action="store_true", required=True)
    parser.add_argument("--identity-dir", required=True)
    parser.add_argument("--validation-root", required=True)
    parser.add_argument("--nextflow", required=True)
    args = parser.parse_args(argv)
    controller = MetadataValidationController(NextflowMetadataRunner(args.nextflow), download_runner=None)
    state = controller.run(args.identity_dir, args.validation_root)
    return EXIT_CODES[state]


if __name__ == "__main__": raise SystemExit(main())
