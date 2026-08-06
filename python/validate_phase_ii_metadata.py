#!/usr/bin/env python3
"""Maintainer-only, provenance-gated Phase II metadata validation."""

from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import sys
from types import SimpleNamespace

from deliver import CommandRunner, EXPECTED, TechnicalFailure, probe_runtime
from delivery_core import expected_file_facts, parse_resolved_sets, validate_approved, write_execution_input
from phase_ii_provenance import compare_file_facts, parse_ena_source_facts, topology_audit_join
from run_topology import evaluate_phase_ii_branches, summarize_run_file_facts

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
    """Production runner: observed runtime gate plus one metadata-only command."""
    def __init__(self, tool_root, command_runner=None):
        self.tool_root = pathlib.Path(tool_root).resolve()
        self.command_runner = command_runner or CommandRunner()
        self.prepared = None

    def probe(self, validation_root):
        root = pathlib.Path(validation_root)
        runtime_bin = self.tool_root / "java-env/bin"
        env = os.environ.copy()
        env["PATH"] = str(runtime_bin) + os.pathsep + env["PATH"]
        env["NXF_HOME"] = str(root / "nxf-home")
        env["NXF_CONDA_CACHEDIR"] = str(root / "conda-cache")
        env["NXF_VER"] = EXPECTED["nextflow"]
        env.pop("NXF_SYNTAX_PARSER", None)
        condarc = root / "condarc"
        condarc.write_text("channels:\n  - conda-forge\n  - bioconda\n  - defaults\nchannel_priority: flexible\n")
        env["CONDARC"] = str(condarc)
        context = SimpleNamespace(tool_root=self.tool_root, work=root)
        observations, executables = probe_runtime(context, self.command_runner, env)
        self.prepared = (observations, executables, env)
        return observations

    def run(self, execution_input, outdir, validation_root):
        if self.prepared is None:
            raise TechnicalFailure(["RUNTIME_PROBE_NOT_COMPLETED"])
        observations, executables, env = self.prepared
        root = pathlib.Path(validation_root)
        logs = root / "logs"; reports = root / "reports"; work = root / "nextflow-work"
        logs.mkdir(); reports.mkdir()
        command = [str(executables["nextflow"]), "run", "nf-core/fetchngs", "-r", "1.12.0",
                   "-profile", "conda", "--input", str(execution_input), "--outdir", str(outdir),
                   "--skip_fastq_download", "--download_method", "ftp", "--max_memory", "12.GB",
                   "-work-dir", str(work), "-with-trace", str(logs / "preflight.trace.txt"),
                   "-with-report", str(reports / "preflight.report.html"),
                   "-with-timeline", str(reports / "preflight.timeline.html"),
                   "-with-dag", str(reports / "preflight.dag.html")]
        (logs / "preflight.command.json").write_text(json.dumps(command, indent=2) + "\n")
        start, end, code = self.command_runner.run(command, env, root,
                                                   logs / "preflight.stdout.log",
                                                   logs / "preflight.stderr.log")
        return {"exit_code": code, "start_utc": start, "end_utc": end,
                "command": command, "observations": observations}


class MetadataValidationController:
    def __init__(self, preflight_runner, download_runner):
        self.preflight_runner = preflight_runner
        self.download_runner = download_runner

    def run(self, identity_dir, validation_root):
        root = pathlib.Path(validation_root)
        try:
            root.mkdir()
        except (FileExistsError, OSError):
            return FAILURE
        state, reasons, approved = FAILURE, [], None
        summaries, resolution_rows, comparison_rows, audit_rows, branch_rows = [], [], [], [], []
        evidence_rows, observations = [], []
        preflight_exit, start, end, command, input_hash = "NOT_STARTED", "", "", [], ""
        try:
            approved = validate_approved(identity_dir)
            source_facts, evidence_rows = parse_ena_source_facts(identity_dir)
            execution_input = root / "execution_input.csv"
            input_hash = write_execution_input(execution_input, approved)
            observations = self.preflight_runner.probe(root)
            preflight = root / "preflight"
            result = self.preflight_runner.run(execution_input, preflight, root)
            preflight_exit = result["exit_code"]; start = result.get("start_utc", ""); end = result.get("end_utc", "")
            command = result.get("command", []); observations = result.get("observations", observations)
            if preflight_exit != 0:
                reasons = ["FETCHNGS_METADATA_EXIT_NONZERO"]
                return self._persist(root, FAILURE, reasons, approved, summaries, resolution_rows,
                                     comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                                     preflight_exit, start, end, command, input_hash)
            resolved, _ = parse_resolved_sets(preflight)
            extra = sorted(set(resolved) - set(approved["srrs"]))
            missing = sorted(set(approved["srrs"]) - set(resolved))
            for srr in sorted(set(approved["srrs"]) | set(resolved)):
                if srr in extra: resolution_rows.append({"srr_accession":srr,"approval_state":"WITHHELD","resolution_state":"EXTRA","reason_code":"METADATA_EXTRA_SRR"})
                elif srr in missing: resolution_rows.append({"srr_accession":srr,"approval_state":"APPROVED","resolution_state":"MISSING","reason_code":"METADATA_MISSING_SRR"})
                else: resolution_rows.append({"srr_accession":srr,"approval_state":"APPROVED","resolution_state":"MATCHED","reason_code":""})
            if extra or missing:
                reasons = (["METADATA_EXTRA_SRR"] if extra else []) + (["METADATA_MISSING_SRR"] if missing else [])
                return self._persist(root, STOPPED, reasons, approved, summaries, resolution_rows,
                                     comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                                     preflight_exit, start, end, command, input_hash)
            fetchngs_facts = expected_file_facts(preflight / "samplesheet" / "samplesheet.csv")
            summaries = summarize_run_file_facts(fetchngs_facts)
            comparison_rows = compare_file_facts(source_facts, fetchngs_facts)
            audit_rows = topology_audit_join(approved["manifest"], source_facts, fetchngs_facts, comparison_rows)
            mismatches = sorted({reason for row in comparison_rows + audit_rows
                                 for reason in row["reason_codes"].split(";") if reason})
            state, slice_reasons, branch_rows = evaluate_phase_ii_branches(approved["manifest"], summaries)
            reasons = sorted(set(mismatches + slice_reasons))
            if mismatches: state = STOPPED
            return self._persist(root, state, reasons, approved, summaries, resolution_rows,
                                 comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                                 preflight_exit, start, end, command, input_hash)
        except TechnicalFailure as error:
            observations = error.observations or observations
            reasons = error.reasons
        except Exception as error:
            reasons = ["METADATA_VALIDATION_TECHNICAL_FAILURE", type(error).__name__]
        return self._persist(root, FAILURE, reasons, approved, summaries, resolution_rows,
                             comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                             preflight_exit, start, end, command, input_hash)

    def _persist(self, root, state, reasons, approved, summaries, resolution_rows,
                 comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                 preflight_exit, start, end, command, input_hash):
        topology_fields = ["schema_version", "srr_accession", "observed_layouts", "expected_fastq_count",
                           "expected_bytes", "expected_basenames", "remote_md5s", "file_facts_complete"]
        write_tsv(root / "run_topology_validation.tsv", topology_fields,
                  [dict(row, schema_version=SCHEMA) for row in summaries])
        resolution_fields = ["schema_version","srr_accession","approval_state","resolution_state","reason_code"]
        write_tsv(root / "metadata_resolution.tsv", resolution_fields,
                  [dict(row,schema_version=SCHEMA) for row in resolution_rows])
        comparison_fields = ["schema_version","srr_accession","source_remote_path","source_remote_basename",
                             "fetchngs_remote_path","fetchngs_remote_basename","fetchngs_local_basename","source_layout",
                             "fetchngs_layout","source_md5","fetchngs_md5","source_bytes","fetchngs_bytes",
                             "comparison_state","reason_codes"]
        write_tsv(root / "file_fact_comparison.tsv", comparison_fields,
                  [dict(row, schema_version=SCHEMA) for row in comparison_rows])
        audit_fields = ["schema_version","gse_accession","gsm_accession","srx_accession","srr_accession",
                        "identity_state","approval_state","source_layout","fetchngs_layout",
                        "source_fastq_count","fetchngs_fastq_count","source_expected_bytes",
                        "fetchngs_expected_bytes","source_remote_paths","fetchngs_remote_paths",
                        "source_remote_basenames","fetchngs_remote_basenames",
                        "fetchngs_local_basenames","file_fact_comparison_state","reason_codes"]
        write_tsv(root / "topology_audit.tsv", audit_fields,
                  [dict(row, schema_version=SCHEMA) for row in audit_rows])
        branch_fields = ["schema_version","gse_accession","gsm_accession","srx_accession",
                         "approved_srr_count","approved_srrs","observed_layout","expected_fastq_count",
                         "expected_bytes","branch_validation_state","reason_codes"]
        write_tsv(root / "phase_ii_branch_validation.tsv", branch_fields,
                  [dict(row, schema_version=SCHEMA) for row in branch_rows])
        evidence_fields = ["schema_version","raw_response_path","response_sha256"]
        write_tsv(root / "source_file_fact_evidence.tsv", evidence_fields,
                  [dict(row, schema_version=SCHEMA) for row in evidence_rows])
        runtime_fields = ["schema_version","component","expected","observed","executable_path",
                          "probe_exit_code","sanitized_raw_evidence"]
        write_tsv(root / "runtime_observations.tsv", runtime_fields, observations)
        observed = {row.get("component", ""): row.get("observed", "") for row in observations}
        command_record = {"schema_version":SCHEMA,"validation_root":root.resolve().as_posix(),
                          "validation_root_device":root.stat().st_dev,"validation_root_inode":root.stat().st_ino,
                          "execution_input_sha256":input_hash,"expected_fetchngs_tag":"1.12.0",
                          "observed_fetchngs_tag":observed.get("fetchngs", ""),
                          "observed_fetchngs_commit":observed.get("fetchngs_commit", ""),
                          "start_utc":start,"end_utc":end,"exit_code":preflight_exit,
                          "command_json":json.dumps(command, separators=(",",":"))}
        write_tsv(root / "command_manifest.tsv", list(command_record), [command_record])
        summary = {"schema_version":SCHEMA, "validation_state":state, "download_authorized":"FALSE",
                   "preflight_exit_code":preflight_exit, "approved_srr_count":len(approved["srrs"]) if approved else 0,
                   "approved_set_sha256":approved["sha256"] if approved else "", "validated_srr_count":len(summaries),
                   "validated_gsm_count":len({row["gsm_accession"] for row in branch_rows}),
                   "validated_srx_count":len({row["srx_accession"] for row in branch_rows}),
                   "validated_branch_count":len(branch_rows),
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
    parser.add_argument("--tool-root", required=True)
    args = parser.parse_args(argv)
    controller = MetadataValidationController(NextflowMetadataRunner(args.tool_root), download_runner=None)
    state = controller.run(args.identity_dir, args.validation_root)
    print(f"metadata validation state: {state}; root={args.validation_root}", file=sys.stderr if state != PASS else sys.stdout)
    return EXIT_CODES[state]


if __name__ == "__main__": raise SystemExit(main())
