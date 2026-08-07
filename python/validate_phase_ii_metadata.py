#!/usr/bin/env python3
"""Maintainer-only, provenance-gated Phase II metadata validation."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import pathlib
import re
import sys
from types import SimpleNamespace

from deliver import CommandRunner, EXPECTED, TechnicalFailure, probe_runtime
from delivery_core import expected_file_facts, parse_resolved_sets, validate_approved, write_execution_input
from phase_ii_provenance import compare_file_facts, parse_ena_source_facts, topology_audit_join
from run_topology import evaluate_phase_ii_branches, summarize_run_file_facts

SCHEMA = "0.1.0-dev"
PASS, STOPPED, FAILURE = "PASS", "STOPPED_FOR_REVIEW", "FAILURE"
EXIT_CODES = {PASS: 0, STOPPED: 2, FAILURE: 1}
FETCHNGS_PROCESS = "NFCORE_FETCHNGS:SRA:SRA_IDS_TO_RUNINFO"


def sha256_file(path):
    digest = hashlib.sha256()
    with pathlib.Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def override_config_text(tool_root, process_name=FETCHNGS_PROCESS):
    del tool_root
    return f"""process {{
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
    temporary.write_text(override_config_text(tool_root, process_name), encoding="utf-8", newline="\n")
    temporary.replace(path)
    return path, sha256_file(path)


def validate_no_task_retries(trace_path, approved_srrs, process_name=FETCHNGS_PROCESS):
    path = pathlib.Path(trace_path)
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
    except (OSError, csv.Error):
        raise TechnicalFailure(["FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"])
    if not rows or not {"name", "status"}.issubset(rows[0]):
        raise TechnicalFailure(["FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"])
    observed = []
    malformed = False
    for row in rows:
        if process_name not in row.get("name", ""):
            continue
        match = re.search(r"\((SRR[0-9]+)\)$", row.get("name", ""))
        if not match:
            malformed = True
            continue
        attempt = row.get("attempt", "1") or "1"
        if not attempt.isdigit():
            malformed = True
            continue
        observed.append((match.group(1), int(attempt)))
    if len(observed) != len(set(srr for srr, _ in observed)) or any(attempt > 1 for _, attempt in observed):
        raise TechnicalFailure(["FETCHNGS_TASK_RETRY_OBSERVED"])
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


class NextflowMetadataRunner:
    """Production runner: observed runtime gate plus one metadata-only command."""
    def __init__(self, tool_root, command_runner=None):
        self.tool_root = pathlib.Path(tool_root).resolve()
        self.command_runner = command_runner or CommandRunner()
        self.prepared = None

    def _prepare_workflow_environment(self, root, probe_env, executables):
        runtime_bin = (self.tool_root / "java-env/bin").resolve()
        host_bin = pathlib.Path(root) / "host-runtime-bin"
        host_bin.mkdir()
        links = {}
        for name in ("java", "conda", "date"):
            target = pathlib.Path(executables[name]).resolve(strict=True)
            temporary = host_bin / (name + ".tmp")
            temporary.symlink_to(target)
            temporary.replace(host_bin / name)
            links[name] = {"resolved_target":target.as_posix(), "target_sha256":sha256_file(target)}
        if sorted(path.name for path in host_bin.iterdir()) != ["conda", "date", "java"]:
            raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
        if any((host_bin / name).exists() for name in ("python", "python3", "pip")):
            raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
        conda_launcher_bin = pathlib.Path(root) / "conda-launcher-bin"
        conda_launcher_bin.mkdir()
        conda_launcher_python = conda_launcher_bin / "python"
        conda_launcher_python.symlink_to(pathlib.Path(executables["python"]))
        if sorted(path.name for path in conda_launcher_bin.iterdir()) != ["python"]:
            raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
        inherited_prefix = probe_env.get("CONDA_PREFIX", "")
        inherited_path_entries = set()
        if inherited_prefix:
            inherited_path_entries = {
                os.path.join(inherited_prefix, "bin"),
                os.path.join(inherited_prefix, "condabin"),
            }
        removed_path_entries = []
        retained = []
        for entry in probe_env.get("PATH", "").split(os.pathsep):
            if entry == str(runtime_bin) or entry in inherited_path_entries:
                removed_path_entries.append(entry)
                continue
            retained.append(entry)
        workflow_env = probe_env.copy()
        active_conda_keys = {
            "CONDA_PREFIX", "CONDA_DEFAULT_ENV", "CONDA_PROMPT_MODIFIER", "CONDA_SHLVL"
        }
        active_conda_keys.update(key for key in workflow_env if re.fullmatch(r"CONDA_PREFIX_[0-9]+", key))
        removed_active_conda_state = {key: workflow_env.pop(key) for key in sorted(active_conda_keys)
                                      if key in workflow_env}
        workflow_env["PATH"] = os.pathsep.join([str(host_bin), str(conda_launcher_bin)] + retained)
        provenance = {"probe_path":probe_env["PATH"], "workflow_path":workflow_env["PATH"],
                      "workflow_path_sha256":hashlib.sha256(workflow_env["PATH"].encode()).hexdigest(),
                      "validation_root":str(pathlib.Path(root).resolve()),
                      "host_runtime_bin":str(host_bin), "host_runtime_links":links,
                      "conda_launcher_bin":str(conda_launcher_bin),
                      "conda_launcher_shim":str(conda_launcher_python),
                      "conda_launcher_purpose":"PINNED_CONDA_CLI_INTERPRETER",
                      "conda_launcher_python":str(pathlib.Path(executables["python"])),
                      "conda_launcher_target_source":"probe_runtime.executables.python",
                      "inherited_conda_prefix":inherited_prefix,
                      "inherited_conda_state_present":bool(removed_active_conda_state),
                      "removed_workflow_path_entries":removed_path_entries,
                      "removed_active_conda_state":removed_active_conda_state}
        return workflow_env, provenance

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
        workflow_env, provenance = self._prepare_workflow_environment(root, env, executables)
        python_rows = [row for row in observations if row.get("component") == "python"]
        if len(python_rows) != 1 or pathlib.Path(python_rows[0]["executable_path"]).resolve() != pathlib.Path(executables["python"]).resolve():
            raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
        provenance.update({"conda_launcher_probe_component":"python",
                           "conda_launcher_probe_executable_path":python_rows[0]["executable_path"]})
        self.prepared = (observations, executables, workflow_env, provenance)
        return observations

    def execute_nextflow(self, command, validation_root, stdout_path, stderr_path):
        if self.prepared is None:
            raise TechnicalFailure(["RUNTIME_PROBE_NOT_COMPLETED"])
        _, _, workflow_env, _ = self.prepared
        return self.command_runner.run(command, workflow_env, pathlib.Path(validation_root), stdout_path, stderr_path)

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
        command = [str(executables["nextflow"]), "-c", str(override), "run", "nf-core/fetchngs", "-r", "1.12.0",
                   "-profile", "conda", "--input", str(execution_input), "--outdir", str(outdir),
                   "--skip_fastq_download", "--download_method", "ftp", "--max_memory", "12.GB",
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
        provenance = {}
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
            mismatches = sorted({reason for row in comparison_rows + audit_rows
                                 for reason in row["reason_codes"].split(";") if reason})
            state, slice_reasons, branch_rows = evaluate_phase_ii_branches(approved["manifest"], summaries)
            reasons = sorted(set(mismatches + slice_reasons))
            if mismatches: state = STOPPED
            return self._persist(root, state, reasons, approved, summaries, resolution_rows,
                                 comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                                 preflight_exit, start, end, command, input_hash, provenance)
        except TechnicalFailure as error:
            observations = error.observations or observations
            reasons = error.reasons
        except Exception as error:
            reasons = ["METADATA_VALIDATION_TECHNICAL_FAILURE", type(error).__name__]
        return self._persist(root, FAILURE, reasons, approved, summaries, resolution_rows,
                             comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                             preflight_exit, start, end, command, input_hash, provenance)

    def _persist(self, root, state, reasons, approved, summaries, resolution_rows,
                 comparison_rows, audit_rows, branch_rows, evidence_rows, observations,
                 preflight_exit, start, end, command, input_hash, provenance):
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
