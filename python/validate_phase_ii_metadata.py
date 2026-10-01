#!/usr/bin/env python3
"""Maintainer-only, provenance-gated Phase II metadata validation."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pathlib
import re
import sys
from datetime import datetime, timezone

from runtime_preflight import require_supported_python

require_supported_python()

from deliver import (FetchngsRuntimeRunner, TechnicalFailure, load_dependency_expectations,
                     validate_execution_trace)
from delivery_core import (GateError, build_expected_artifacts, expected_file_facts, parse_resolved_sets,
                           validate_approved, write_execution_input, write_expected_artifacts)
from phase_ii_provenance import compare_file_facts, parse_ena_source_facts, topology_audit_join
from run_topology import evaluate_delivery_branches, summarize_run_file_facts

SCHEMA = "0.3.0-dev"
PASS, STOPPED, FAILURE = "PASS", "STOPPED_FOR_REVIEW", "FAILURE"
EXIT_CODES = {PASS: 0, STOPPED: 2, FAILURE: 1}
FETCHNGS_PROCESS = "NFCORE_FETCHNGS:FETCHNGS:SRA_IDS_TO_RUNINFO"


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path):
    digest = hashlib.sha256()
    with pathlib.Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def override_config_text(tool_root, process_name=FETCHNGS_PROCESS):
    del tool_root
    return f"""// GEO-002 owns the metadata validation route.
params.download_method = 'ftp'
conda.enabled = false
docker.enabled = false
singularity.enabled = false
podman.enabled = false
apptainer.enabled = false
shifter.enabled = false
charliecloud.enabled = false

process {{
    maxRetries = 0
    // fetchngs 1.13 removed max_memory; keep the accepted 12 GB product ceiling.
    resourceLimits = [ memory: '12.GB' ]
    withName: '{process_name}' {{
        errorStrategy = 'finish'
        maxRetries = 0
    }}
}}

trace {{
    fields = 'task_id,hash,native_id,name,status,exit,submit,duration,realtime,%cpu,peak_rss,peak_vmem,rchar,wchar,attempt'
}}
"""


def write_override_config(root, tool_root, process_name=FETCHNGS_PROCESS):
    path = pathlib.Path(root) / "phase_ii_metadata_override.config"
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(override_config_text(tool_root, process_name), encoding="utf-8")
    temporary.replace(path)
    return path, sha256_file(path)


def validate_no_task_retries(trace_path, approved_srrs, process_name=FETCHNGS_PROCESS):
    rows = validate_execution_trace(
        trace_path,
        row_filter=lambda row: process_name in row.get("name", ""),
        allow_operators=False,
        invalid_reason="FETCHNGS_TASK_TRACE_MISSING_OR_INVALID",
        retry_reason="FETCHNGS_TASK_RETRY_OBSERVED",
        duplicate_reason="FETCHNGS_TASK_RETRY_OBSERVED",
    )
    observed = []
    malformed = False
    for row in rows:
        match = re.search(r"\(([SED]RR[0-9]+)\)$", row.get("name", ""))
        if not match:
            malformed = True
            continue
        attempt = row["attempt"].strip()
        observed.append((match.group(1), int(attempt)))
    if malformed or sorted(srr for srr, _ in observed) != sorted(approved_srrs):
        raise TechnicalFailure(["FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"])
    return observed


def write_tsv(path, fields, rows):
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)
    temporary.replace(path)


def canonical_fetchngs_version():
    version = load_dependency_expectations().get("fetchngs", "")
    if not version:
        raise TechnicalFailure(["PRODUCT_DEPENDENCY_MANIFEST_INCOMPLETE"])
    return version


class NextflowMetadataRunner(FetchngsRuntimeRunner):
    """Production runner: observed runtime gate plus one metadata-only command."""
    def run(self, execution_input, outdir, validation_root):
        if self.prepared is None:
            raise TechnicalFailure(["RUNTIME_PROBE_NOT_COMPLETED"])
        observations, executables, _, provenance = self.prepared
        root = pathlib.Path(validation_root)
        logs = root / "logs"; reports = root / "reports"; work = root / "nextflow-work"
        logs.mkdir(); reports.mkdir()
        override, override_sha256 = write_override_config(root, self.tool_root)
        provenance.update({"override_config":str(override), "override_config_sha256":override_sha256,
                           "retry_policy":"NO_AUTOMATIC_RETRY", "expected_max_retries":"0"})
        canonical_fetchngs_version()
        command = [str(executables["nextflow"]), "-c", str(override), "run", *self.pipeline_arguments(root),
                   "--input", str(execution_input), "--outdir", str(outdir),
                   "--skip_fastq_download", "--download_method", "ftp",
                   "-work-dir", str(work), "-with-trace", str(logs / "preflight.trace.txt"),
                   "-with-report", str(reports / "preflight.report.html"),
                   "-with-timeline", str(reports / "preflight.timeline.html"),
                   "-with-dag", str(reports / "preflight.dag.html")]
        (logs / "preflight.command.json").write_text(json.dumps(command, indent=2) + "\n")
        start, end, code = self.execute_nextflow(command, root, logs / "preflight.stdout.log",
                                                 logs / "preflight.stderr.log")
        return {"exit_code": code, "start_utc": start, "end_utc": end,
                "command": command, "observations": observations, "provenance":provenance}


class MetadataValidationController:
    def __init__(self, preflight_runner, download_runner):
        self.preflight_runner = preflight_runner
        self.download_runner = download_runner
        self.expected_rows = []
        self.expected_hash = ""

    def run(self, identity_dir, validation_root):
        root = pathlib.Path(validation_root)
        try:
            root.mkdir()
        except (FileExistsError, OSError):
            return FAILURE
        state, reasons, approved = FAILURE, [], None
        self.expected_rows, self.expected_hash = [], ""
        summaries, resolution_rows, comparison_rows, audit_rows, branch_rows = [], [], [], [], []
        evidence_rows, observations = [], []
        preflight_exit, start, end, command, input_hash = "NOT_STARTED", "", "", [], ""
        provenance = {}
        try:
            approved = validate_approved(identity_dir)
            source_facts, evidence_rows = parse_ena_source_facts(identity_dir, approved)
            approved_srrs = set(approved["srrs"])
            source_facts = [row for row in source_facts if row.get("srr") in approved_srrs]
            missing_source_srrs = approved_srrs - {row["srr"] for row in source_facts}
            if missing_source_srrs:
                resolution_rows = [{"srr_accession": srr, "approval_state": "APPROVED",
                                    "resolution_state": "MISSING" if srr in missing_source_srrs else "SOURCE_FACTS_OBSERVED",
                                    "reason_code": "ENA_RUN_FILE_FACTS_NOT_OBSERVED" if srr in missing_source_srrs else ""}
                                   for srr in sorted(approved_srrs)]
                return self._persist(root, STOPPED, ["ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED"],
                                     approved, summaries, resolution_rows, comparison_rows, audit_rows,
                                     branch_rows, evidence_rows, observations, preflight_exit, start, end,
                                     command, input_hash, provenance)
            execution_input = root / "execution_input.csv"
            input_hash = write_execution_input(execution_input, approved)
            observations = self.preflight_runner.probe(root)
            preflight = root / "preflight"
            result = self.preflight_runner.run(execution_input, preflight, root)
            preflight_exit = result["exit_code"]; start = result.get("start_utc", ""); end = result.get("end_utc", "")
            command = result.get("command", []); observations = result.get("observations", observations)
            provenance = result.get("provenance", {})
            try:
                validate_no_task_retries(result.get("trace_path", root / "logs/preflight.trace.txt"), approved["srrs"])
            except TechnicalFailure as error:
                reasons = sorted(set(error.reasons + (["FETCHNGS_METADATA_EXIT_NONZERO"] if preflight_exit else [])))
                return self._persist(root, FAILURE, reasons, approved, summaries, resolution_rows,
                                     comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                                     preflight_exit, start, end, command, input_hash, provenance)
            if preflight_exit != 0:
                reasons = ["FETCHNGS_METADATA_EXIT_NONZERO"]
                return self._persist(root, FAILURE, reasons, approved, summaries, resolution_rows,
                                     comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                                     preflight_exit, start, end, command, input_hash, provenance)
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
                                     preflight_exit, start, end, command, input_hash, provenance)
            fetchngs_facts = expected_file_facts(preflight / "samplesheet" / "samplesheet.csv")
            summaries = summarize_run_file_facts(fetchngs_facts)
            comparison_rows = compare_file_facts(source_facts, fetchngs_facts)
            audit_rows = topology_audit_join(approved["manifest"], source_facts, fetchngs_facts, comparison_rows)
            self.expected_rows = build_expected_artifacts(
                approved["summary"].get("gse_accession", ""), approved["manifest"],
                source_facts, fetchngs_facts, comparison_rows, utc_now()
            )
            mismatches = sorted({reason for row in comparison_rows + audit_rows
                                 for reason in row["reason_codes"].split(";") if reason})
            state, delivery_reasons, branch_rows = evaluate_delivery_branches(approved["manifest"], summaries)
            reasons = sorted(set(mismatches + delivery_reasons))
            if mismatches: state = STOPPED
            frozen = state == PASS and not reasons and all(row.get("expectation_disposition") == "EXPECTED" for row in self.expected_rows)
            self.expected_hash = write_expected_artifacts(root, self.expected_rows, freeze=frozen)
            return self._persist(root, state, reasons, approved, summaries, resolution_rows,
                                 comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                                 preflight_exit, start, end, command, input_hash, provenance)
        except TechnicalFailure as error:
            observations = error.observations or observations
            reasons = error.reasons
        except GateError as error:
            # An official ENA row can advertise PAIRED while listing only one
            # combined FASTQ. That is a real source limitation for this direct
            # mate route, not a local execution failure or permission to recast
            # the file as a supported SE unit.
            if str(error) == "ENA response contains ambiguous file facts":
                state, reasons = STOPPED, ["ENA_FILE_FACTS_AMBIGUOUS"]
            elif str(error) == "no ENA raw-response evidence is recorded":
                state, reasons = STOPPED, ["ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED"]
            else:
                reasons = ["SOURCE_OR_IDENTITY_GATE_FAILED", type(error).__name__]
        except Exception as error:
            reasons = ["METADATA_VALIDATION_TECHNICAL_FAILURE", type(error).__name__]
        return self._persist(root, state, reasons, approved, summaries, resolution_rows,
                             comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                             preflight_exit, start, end, command, input_hash, provenance)

    def _persist(self, root, state, reasons, approved, summaries, resolution_rows,
                 comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                 preflight_exit, start, end, command, input_hash, provenance):
        topology_fields = ["schema_version", "srr_accession", "observed_layouts", "expected_mates", "expected_fastq_count",
                           "expected_bytes", "expected_basenames", "remote_md5s", "file_facts_complete"]
        write_tsv(root / "run_topology_validation.tsv", topology_fields,
                  [dict(row, schema_version=SCHEMA) for row in summaries])
        resolution_fields = ["schema_version","srr_accession","approval_state","resolution_state","reason_code"]
        write_tsv(root / "metadata_resolution.tsv", resolution_fields,
                  [dict(row,schema_version=SCHEMA) for row in resolution_rows])
        # expected_artifacts.tsv is the only active pre-acquisition artifact
        # record.  topology_audit.tsv remains a diagnostic projection of the
        # independent source assertions and is not an execution authority.
        if self.expected_rows:
            write_expected_artifacts(root, self.expected_rows,
                                     freeze=bool(self.expected_hash))
        audit_fields = ["schema_version","gse_accession","gsm_accession","srx_accession","srr_accession",
                        "identity_state","approval_state","source_layout","fetchngs_layout",
                        "source_mates","fetchngs_mates",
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
                          "execution_input_sha256":input_hash,"expected_fetchngs_tag":canonical_fetchngs_version(),
                          "observed_fetchngs_tag":observed.get("fetchngs", ""),
                          "observed_fetchngs_commit":observed.get("fetchngs_commit", ""),
                          "start_utc":start,"end_utc":end,"exit_code":preflight_exit,
                          "override_config_relative_path":pathlib.Path(provenance["override_config"]).relative_to(root).as_posix() if provenance.get("override_config") else "",
                          "override_config_sha256":provenance.get("override_config_sha256", ""),
                          "host_runtime_bin_relative_path":pathlib.Path(provenance["host_runtime_bin"]).relative_to(root).as_posix() if provenance.get("host_runtime_bin") else "",
                          "conda_launcher_bin_relative_path":pathlib.Path(provenance["conda_launcher_bin"]).relative_to(root).as_posix() if provenance.get("conda_launcher_bin") else "",
                          "conda_launcher_shim_relative_path":pathlib.Path(provenance["conda_launcher_shim"]).relative_to(root).as_posix() if provenance.get("conda_launcher_shim") else "",
                          "conda_launcher_purpose":provenance.get("conda_launcher_purpose", ""),
                          "conda_launcher_python":provenance.get("conda_launcher_python", ""),
                          "conda_launcher_target_source":provenance.get("conda_launcher_target_source", ""),
                          "conda_launcher_probe_component":provenance.get("conda_launcher_probe_component", ""),
                          "conda_launcher_probe_executable_path":provenance.get("conda_launcher_probe_executable_path", ""),
                          "probe_env_path":provenance.get("probe_path", ""),
                          "workflow_env_path":provenance.get("workflow_path", ""),
                          "workflow_path_sha256":provenance.get("workflow_path_sha256", ""),
                          "host_runtime_links_json":json.dumps(provenance.get("host_runtime_links", {}),sort_keys=True,separators=(",",":")),
                          "inherited_conda_prefix":provenance.get("inherited_conda_prefix", ""),
                          "inherited_conda_state_present":str(provenance.get("inherited_conda_state_present", False)).upper(),
                          "removed_workflow_path_entries_json":json.dumps(provenance.get("removed_workflow_path_entries", []),separators=(",",":")),
                          "removed_active_conda_state_json":json.dumps(provenance.get("removed_active_conda_state", {}),sort_keys=True,separators=(",",":")),
                          "retry_policy":provenance.get("retry_policy", ""),
                          "expected_max_retries":provenance.get("expected_max_retries", ""),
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
                   "expected_artifact_count":len(self.expected_rows),
                   "expected_artifact_hash":self.expected_hash,
                   "expected_artifacts_frozen":str(bool(self.expected_hash)).upper(),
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
