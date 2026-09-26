#!/usr/bin/env python3
"""Focused v0.6 occurrence, checkpoint and resume tests."""

import csv
import contextlib
import gzip
import hashlib
import io
import pathlib
import shutil
import sys
import tempfile
from types import SimpleNamespace
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import deliver
import doctor
from delivery_core import SCHEMA, write_expected_artifacts
from snapshot_lifecycle import validate_recovery_manifest, discover_resumable_candidates, select_resumable_candidate


def write_tsv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)


def fixture(base):
    identity = base / "identity"; identity.mkdir(); (identity / "source").mkdir()
    approved = b"SRR1\n"; approved_hash = hashlib.sha256(approved).hexdigest()
    (identity / "approved_srrs.txt").write_bytes(approved)
    (identity / "approved_srrs.sha256").write_text(f"{approved_hash}  approved_srrs.txt\n")
    write_tsv(identity / "identity_summary.tsv", ["schema_version", "gse_accession", "top_level_result", "approved_set_sha256", "approved_srr_count"], [{"schema_version": SCHEMA, "gse_accession": "GSE1", "top_level_result": "SUCCESS", "approved_set_sha256": approved_hash, "approved_srr_count": "1"}])
    write_tsv(identity / "accession_manifest.tsv", ["gse_accession", "gsm_accession", "srx_accession", "srr_accession", "assay_eligibility", "scope_disposition", "identity_state", "library_layout", "approval_state"], [{"gse_accession": "GSE1", "gsm_accession": "GSM1", "srx_accession": "SRX1", "srr_accession": "SRR1", "assay_eligibility": "ELIGIBLE", "scope_disposition": "IN_SCOPE", "identity_state": "CONFIRMED", "library_layout": "SINGLE", "approval_state": "APPROVED"}])
    source = base / "source.fastq.gz"; blob = b"@r\nAC\n+\n!!\n"
    with source.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as out: out.write(blob)
    fact = {"srr": "SRR1", "basename": "SRR1.fastq.gz", "remote_md5": hashlib.md5(source.read_bytes()).hexdigest(), "expected_bytes": source.stat().st_size, "url": "ftp://example/SRR1.fastq.gz", "remote_path": "ftp://example/SRR1.fastq.gz", "remote_basename": "SRR1.fastq.gz", "local_basename": "SRR1.fastq.gz", "library_layout": "SINGLE", "mate": "SINGLE"}
    metadata = base / "metadata"; metadata.mkdir(); (metadata / "preflight").mkdir()
    expected = dict(gse_accession="GSE1", gsm_accession="GSM1", srx_accession="SRX1", srr_accession="SRR1", artifact_id="SRR1|SINGLE|SRR1.fastq.gz", library_layout="SINGLE", artifact_role="SINGLE", acquisition_route="DIRECT_FASTQ_FTP", source_url=fact["url"], source_basename=fact["basename"], expected_local_basename=fact["basename"], source_md5=fact["remote_md5"], expected_bytes=fact["expected_bytes"], fetchngs_remote_path=fact["remote_path"], fetchngs_remote_basename=fact["remote_basename"], fetchngs_local_basename=fact["local_basename"], source_comparison_state="MATCH", expectation_disposition="EXPECTED", reason_codes="", evidence_reference="fixture", freeze_utc="2026-01-01T00:00:00Z")
    expected_hash = write_expected_artifacts(metadata, [expected])
    (metadata / "execution_input.csv").write_bytes(approved)
    write_tsv(metadata / "metadata_validation_summary.tsv", ["validation_state", "download_authorized", "preflight_exit_code", "approved_srr_count", "approved_set_sha256", "validated_srr_count", "expected_artifact_hash", "expected_artifacts_frozen", "reason_codes"], [{"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0", "approved_srr_count": "1", "approved_set_sha256": approved_hash, "validated_srr_count": "1", "expected_artifact_hash": expected_hash, "expected_artifacts_frozen": "TRUE", "reason_codes": ""}])
    write_tsv(metadata / "phase_ii_branch_validation.tsv", ["branch_validation_state", "reason_codes"], [{"branch_validation_state": "PASS", "reason_codes": ""}])
    return identity, metadata, source, fact, expected_hash


class FakeRunner:
    def __init__(self, source): self.source = source; self.probe_roots = []; self.run_roots = []
    def probe(self, root):
        self.probe_roots.append(pathlib.Path(root)); return [{"schema_version": SCHEMA, "component": "runtime", "expected": "ok", "observed": "ok", "executable_path": "", "probe_exit_code": 0, "sanitized_raw_evidence": "ok"}]
    def run_full(self, execution_input, outdir, root):
        self.run_roots.append(pathlib.Path(root)); root = pathlib.Path(root); outdir = pathlib.Path(outdir)
        (root / "logs").mkdir(parents=True, exist_ok=True); (root / "reports").mkdir(parents=True, exist_ok=True)
        (root / "full_download_override.config").write_text(deliver.full_override_config_text()); (root / ".nextflow.log").write_text("WorkflowStats[succeededCount=1; failedCount=0; retriesCount=0]\n")
        write_tsv(root / "logs/download.trace.txt", ["task_id", "hash", "native_id", "name", "status", "exit", "attempt"], [{"task_id": "1", "hash": "a/b", "native_id": "1", "name": "TASK (SRR1)", "status": "COMPLETED", "exit": "0", "attempt": "1"}])
        (root / "logs/download.command.json").write_text("[]\n"); (root / "reports/download.report.html").write_text("report\n")
        versions = outdir / "pipeline_info/nf_core_fetchngs_software_mqc_versions.yml"
        target = outdir / "fastq" / "SRR1.fastq.gz"; target.parent.mkdir(parents=True); shutil.copy2(self.source, target)
        for path, fields, rows, delimiter in ((outdir / "samplesheet/samplesheet.csv", ["run_accession", "experiment_accession", "fastq_ftp", "fastq_md5", "fastq_bytes", "layout"], [{"run_accession": "SRR1", "experiment_accession": "SRX1", "fastq_ftp": "ftp://example/SRR1.fastq.gz", "fastq_md5": "", "fastq_bytes": "", "layout": "SINGLE"}], ","), (outdir / "samplesheet/id_mappings.csv", ["run_accession", "experiment_accession"], [{"run_accession": "SRR1", "experiment_accession": "SRX1"}], ","), (outdir / "metadata/SRR1.runinfo_ftp.tsv", ["run_accession", "experiment_accession"], [{"run_accession": "SRR1", "experiment_accession": "SRX1"}], "\t")):
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fields, delimiter=delimiter); writer.writeheader(); writer.writerows(rows)
        return {"exit_code": 0, "trace_path": root / "logs/download.trace.txt", "nextflow_log": root / ".nextflow.log", "start_utc": "2026-01-01T00:00:00Z", "end_utc": "2026-01-01T00:01:00Z", "provenance": {"override_config_sha256": "x", "workflow_path_sha256": "y", "conda_launcher_shim": "shim", "conda_launcher_python": "python"}}


class TransientRunner(FakeRunner):
    def __init__(self, source): super().__init__(source); self.attempt = 0
    def run_full(self, execution_input, outdir, root):
        self.attempt += 1
        if self.attempt > 1: return super().run_full(execution_input, outdir, root)
        self.run_roots.append(pathlib.Path(root))
        root = pathlib.Path(root); (root / "logs").mkdir(parents=True, exist_ok=True); (root / "reports").mkdir(parents=True, exist_ok=True)
        (root / "logs/download.stderr.log").write_text("connection reset timeout\n"); (root / ".nextflow.log").write_text("WorkflowStats[succeededCount=0; failedCount=1; retriesCount=0]\n")
        return {"exit_code": 1, "trace_path": root / "logs/download.trace.txt", "nextflow_log": root / ".nextflow.log", "stderr_path": root / "logs/download.stderr.log", "stdout_path": root / "logs/download.stdout.log", "start_utc": "2026-01-01T00:00:00Z", "end_utc": "2026-01-01T00:00:30Z", "provenance": {}}


def retained_candidate(base):
    identity, metadata, source, fact, expected_hash = fixture(base)
    candidate = base / ".GSE1.candidate.audit"; work = base / ".GSE1.work.audit"; formal = base / "GSE1"
    context = deliver.Context("GSE1", identity, candidate, work, formal, ROOT, base / "tools", metadata, True)
    runner = FakeRunner(source)

    def blocked_rename(source_path, target_path):
        raise deliver.AtomicRenameError("PUBLICATION_TARGET_EXISTS", source_path, target_path, 17)

    summary = {"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0",
               "approved_srr_count": "1", "approved_set_sha256": (identity / "approved_srrs.sha256").read_text().split()[0],
               "validated_srr_count": "1", "expected_artifact_hash": expected_hash,
               "expected_artifacts_frozen": "TRUE", "reason_codes": ""}
    with mock.patch.object(deliver, "validate_metadata_authorization", return_value=(summary, metadata / "preflight", ["SRR1"], [fact], {})), \
         mock.patch.object(deliver, "expected_file_facts", return_value=[fact]), \
         mock.patch.object(deliver.shutil, "disk_usage", return_value=SimpleNamespace(free=100 * 1024**3)):
        assert deliver.DeliveryController(workflow_runner=runner, renamer=blocked_rename).run(context) == deliver.FAILURE
    return candidate, formal, runner


def workflow_row(candidate):
    return list(csv.DictReader((candidate / "09_manifest/workflow_manifest.tsv").open(), delimiter="\t"))[0]


def rewrite_workflow(candidate, row):
    write_tsv(candidate / "09_manifest/workflow_manifest.tsv", list(row), [row])


def test_manifest_and_publication_recovery():
    with tempfile.TemporaryDirectory() as temporary:
        base = pathlib.Path(temporary); identity, metadata, source, fact, expected_hash = fixture(base)
        candidate = base / ".GSE1.candidate.first"; work = base / ".GSE1.work.first"; formal = base / "GSE1"
        context = deliver.Context("GSE1", identity, candidate, work, formal, ROOT, base / "tools", metadata, True)
        runner = FakeRunner(source)
        def blocked_rename(source_path, target_path): raise deliver.AtomicRenameError("PUBLICATION_TARGET_EXISTS", source_path, target_path, 17)
        with mock.patch.object(deliver, "validate_metadata_authorization", return_value=({"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0", "approved_srr_count": "1", "approved_set_sha256": (identity / "approved_srrs.sha256").read_text().split()[0], "validated_srr_count": "1", "expected_artifact_hash": expected_hash, "expected_artifacts_frozen": "TRUE", "reason_codes": ""}, metadata / "preflight", ["SRR1"], [fact], {})), mock.patch.object(deliver, "expected_file_facts", return_value=[fact]), mock.patch.object(deliver.shutil, "disk_usage", return_value=SimpleNamespace(free=100 * 1024**3)):
            assert deliver.DeliveryController(workflow_runner=runner, renamer=blocked_rename).run(context) == deliver.FAILURE
        record = validate_recovery_manifest(candidate, base); row = record["row"]
        assert row["checkpoint_stage"] == "PUBLICATION_FAILED_CANDIDATE_RETAINED" and row["expected_artifacts_sha256"] == expected_hash
        assert "state" not in (candidate / "09_manifest/expected_artifacts.tsv").read_text().splitlines()[0].split("\t")
        # A retained failed candidate must not advertise a runnable handoff.
        assert not (candidate / "02_fastq/BRS001_handoff.tsv").exists()
        assert len(runner.probe_roots) == 1 and runner.run_roots == [work]
        assert discover_resumable_candidates(base)[0]["classification"] == "UNFINISHED"
        assert select_resumable_candidate(discover_resumable_candidates(base))["status"] == "RESUMABLE"
        assert deliver.DeliveryController(workflow_runner=runner).resume(base, ROOT, "GSE1", base / "tools") == deliver.SUCCESS
        assert formal.is_dir() and not candidate.exists()
        # Successful supported recovery publishes the handoff beside the files.
        assert (formal / "02_fastq/BRS001_handoff.tsv").is_file()
        workflow = list(csv.DictReader((formal / "09_manifest/workflow_manifest.tsv").open(), delimiter="\t"))[0]
        assert workflow["schema_version"] == "0.6.0-dev" and workflow["checkpoint_stage"] == "ACCEPTED_FORMAL_CLOSE" and workflow["run_mode"] == "RESUME"


def test_invalid_occurrence_fails_closed():
    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary); candidate = root / ".GSE1.candidate.bad"; (candidate / "09_manifest").mkdir(parents=True)
        write_tsv(candidate / "09_manifest/workflow_manifest.tsv", ["schema_version", "gse_accession"], [{"schema_version": "0.6.0-dev", "gse_accession": "GSE1"}])
        result = discover_resumable_candidates(root); assert result and result[0]["classification"] == "AMBIGUOUS"
        assert select_resumable_candidate(result)["status"] == "AMBIGUOUS"


def test_retry_budget_and_stable_occurrence_roots():
    with tempfile.TemporaryDirectory() as temporary:
        base = pathlib.Path(temporary); identity, metadata, source, fact, expected_hash = fixture(base)
        context = deliver.Context("GSE1", identity, base / ".GSE1.candidate.retry", base / ".GSE1.work.retry", base / "GSE1", ROOT, base / "tools", metadata, True)
        runner = TransientRunner(source); approved_hash = (identity / "approved_srrs.sha256").read_text().split()[0]
        summary = {"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0", "approved_srr_count": "1", "approved_set_sha256": approved_hash, "validated_srr_count": "1", "expected_artifact_hash": expected_hash, "expected_artifacts_frozen": "TRUE", "reason_codes": ""}
        with mock.patch.object(deliver, "validate_metadata_authorization", return_value=(summary, metadata / "preflight", ["SRR1"], [fact], {})), mock.patch.object(deliver, "expected_file_facts", return_value=[fact]), mock.patch.object(deliver.shutil, "disk_usage", return_value=SimpleNamespace(free=100 * 1024**3)):
            assert deliver.DeliveryController(workflow_runner=runner).run(context) == deliver.SUCCESS
        assert len(runner.probe_roots) == 1 and runner.run_roots == [context.work, context.work / "attempt-2"]
        workflow = list(csv.DictReader((context.formal / "09_manifest/workflow_manifest.tsv").open(), delimiter="\t"))[0]
        history = deliver.json.loads(workflow["attempt_history_json"])
        assert len(history) == 2 and history[0]["retryable"] == "YES" and history[1]["outcome"] == "SUCCESS"
        assert history[0]["approved_set_sha256"] == history[1]["approved_set_sha256"] == approved_hash
        assert history[0]["expected_artifact_hash"] == history[1]["expected_artifact_hash"] == expected_hash


def test_malformed_execution_input_evidence_is_not_resumable_or_runnable():
    cases = ("missing_full_hash", "missing_physical_file_field", "missing_physical_hash", "malformed_hash",
             "missing_full_file", "missing_physical_file", "stale_hash", "path_escape", "full_delta_mismatch",
             "delta_without_checksum")
    for case in cases:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary); candidate, formal, runner = retained_candidate(base)
            manifest_path = candidate / "09_manifest/workflow_manifest.tsv"
            row = workflow_row(candidate)
            fields = list(row)
            if case == "missing_full_hash":
                fields.remove("full_execution_input_sha256")
                write_tsv(manifest_path, fields, [{key: value for key, value in row.items() if key in fields}])
            elif case == "missing_physical_file_field":
                row["physical_execution_input_file"] = ""
                rewrite_workflow(candidate, row)
            elif case == "missing_physical_hash":
                row["physical_execution_input_sha256"] = ""
                rewrite_workflow(candidate, row)
            elif case == "malformed_hash":
                row["full_execution_input_sha256"] = "not-a-sha256"
                rewrite_workflow(candidate, row)
            elif case == "missing_full_file":
                (candidate / "09_manifest/execution_input.csv").unlink()
            elif case == "missing_physical_file":
                (candidate / "09_manifest/execution_input.csv").unlink()
            elif case == "stale_hash":
                (candidate / "09_manifest/execution_input.csv").write_bytes(b"SRR-CHANGED\n")
            elif case == "path_escape":
                outside = base / "outside.csv"; outside.write_bytes((candidate / "09_manifest/execution_input.csv").read_bytes())
                row["physical_execution_input_file"] = "../outside.csv"
                rewrite_workflow(candidate, row)
            elif case == "full_delta_mismatch":
                additive = candidate / "09_manifest/additive_execution_input.csv"
                additive.write_bytes(b"SRR1\n")
                row["physical_execution_input_file"] = additive.name
                row["physical_execution_input_sha256"] = hashlib.sha256(additive.read_bytes()).hexdigest()
                row["physical_input_sha256"] = row["physical_execution_input_sha256"]
                rewrite_workflow(candidate, row)
            elif case == "delta_without_checksum":
                additive = candidate / "09_manifest/additive_execution_input.csv"
                additive.write_bytes(b"SRR1\n")
                row["physical_execution_mode"] = "ADDITIVE_DELTA"
                row["physical_execution_input_file"] = additive.name
                row["physical_execution_input_sha256"] = hashlib.sha256(additive.read_bytes()).hexdigest()
                row["physical_input_sha256"] = row["physical_execution_input_sha256"]
                rewrite_workflow(candidate, row)
            discovered = discover_resumable_candidates(base)
            assert discovered and discovered[0]["classification"] == "AMBIGUOUS", case
            assert select_resumable_candidate(discovered)["status"] == "AMBIGUOUS", case
            assert deliver.DeliveryController(workflow_runner=runner).resume(base, ROOT, "GSE1", base / "tools") == deliver.FAILURE
            assert len(runner.run_roots) == 1 and not formal.exists(), case


def _doctor_output(root, gse=None):
    output = io.StringIO()
    args = ["--formal-root", str(root)] + (["--gse", gse] if gse else [])
    with contextlib.redirect_stdout(output):
        assert doctor.main(args) == 0
    return output.getvalue()


def test_doctor_selects_real_failure_never_valid_empty_or_success():
    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        older = root / ".GSE1.candidate.20260101T000000Z-1-sop-geo-invocation-old"
        newer = root / ".GSE2.candidate.20260202T000000Z-2-sop-geo-invocation-new"
        (older / "01_metadata").mkdir(parents=True)
        (newer / "01_metadata").mkdir(parents=True)
        write_tsv(older / "01_metadata/discovery_summary.tsv",
                  ["gse_accession", "run_result", "reason_codes"],
                  [{"gse_accession": "GSE1", "run_result": "STOPPED_FOR_REVIEW", "reason_codes": "ELIGIBILITY_EVIDENCE_CONFLICT"}])
        # A newer, scientifically valid empty result must not mask the real failure.
        write_tsv(newer / "01_metadata/identity_summary.tsv",
                  ["gse_accession", "top_level_result", "selection_mode", "selected_gsm_count", "reason_codes"],
                  [{"gse_accession": "GSE2", "top_level_result": "SUCCESS", "selection_mode": "NONE",
                    "selected_gsm_count": "0", "reason_codes": ""}])
        before = {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}
        output = _doctor_output(root)
        after = {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}
        assert before == after, "doctor must not modify retained records"
        assert "Dataset: GSE1" in output and "ELIGIBILITY_EVIDENCE_CONFLICT" in output, output
        assert "GSE2" not in output, output
        assert "classification=" not in output and "[Errno" not in output

        # A later retained failure is chosen over an older accepted formal result;
        # a successful delivery never short-circuits failure selection.
        formal = root / "GSE1"
        formal.mkdir()
        (formal / "sentinel").write_text("formal\n")
        latest = root / ".GSE1.candidate.20260303T000000Z-3-sop-geo-invocation-late"
        (latest / "09_manifest").mkdir(parents=True)
        write_tsv(latest / "09_manifest/workflow_manifest.tsv",
                  ["gse_accession", "top_level_result", "failure_stage", "last_failure_code", "start_utc"],
                  [{"gse_accession": "GSE1", "top_level_result": "FAILURE", "failure_stage": "download_state",
                    "last_failure_code": "FETCHNGS_EXIT_NONZERO", "start_utc": "2026-03-03T00:00:00Z"}])
        filtered = _doctor_output(root, "GSE1")
        assert str(latest) in filtered and "FETCHNGS_EXIT_NONZERO" in filtered, filtered
        assert "Status: SUCCESS" not in filtered


def test_doctor_recovery_advice_uses_existing_selection():
    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        candidate = root / ".GSE1.candidate.20260404T000000Z-4-sop-geo-invocation-rec"
        (candidate / "09_manifest").mkdir(parents=True)
        write_tsv(candidate / "09_manifest/workflow_manifest.tsv",
                  ["gse_accession", "top_level_result", "start_utc", "checkpoint_stage", "delivery_completeness",
                   "publication_state", "approved_srr_count", "delivered_srr_count", "last_attempt", "max_acquisition_attempts"],
                  [{"gse_accession": "GSE1", "top_level_result": "FAILURE", "start_utc": "2026-04-04T00:00:00Z",
                    "checkpoint_stage": "PUBLICATION_FAILED_CANDIDATE_RETAINED", "delivery_completeness": "COMPLETE",
                    "publication_state": "FAILURE", "approved_srr_count": "1", "delivered_srr_count": "1",
                    "last_attempt": "1", "max_acquisition_attempts": "3"}])
        item = {"path": str(candidate), "classification": "AMBIGUOUS"}
        with mock.patch.object(doctor, "discover_resumable_candidates", return_value=[item]), \
             mock.patch.object(doctor, "select_resumable_candidate",
                               return_value={"status": "AMBIGUOUS", "candidate": {"path": str(candidate)}, "reason": "x"}):
            ambiguous = _doctor_output(root)
        # The recovery selector rejects the record, so no usable resume is offered.
        assert "No reliable automatic recovery is established" in ambiguous, ambiguous
        assert "Resume can complete" not in ambiguous

        item["classification"] = "UNFINISHED"
        with mock.patch.object(doctor, "discover_resumable_candidates", return_value=[item]), \
             mock.patch.object(doctor, "select_resumable_candidate",
                               return_value={"status": "RESUMABLE", "candidate": {"path": str(candidate)}}):
            recoverable = _doctor_output(root)
        assert "Resume can complete validation/publication" in recoverable, recoverable

        write_tsv(candidate / "09_manifest/workflow_manifest.tsv",
                  ["gse_accession", "top_level_result", "start_utc", "checkpoint_stage", "delivery_completeness",
                   "publication_state", "approved_srr_count", "delivered_srr_count", "last_attempt", "max_acquisition_attempts"],
                  [{"gse_accession": "GSE1", "top_level_result": "FAILURE", "start_utc": "2026-04-04T00:00:00Z",
                    "checkpoint_stage": "ACQUISITION_ATTEMPT_FAILED", "delivery_completeness": "NONE",
                    "publication_state": "NOT_STARTED", "approved_srr_count": "1", "delivered_srr_count": "0",
                    "last_attempt": "3", "max_acquisition_attempts": "3"}])
        with mock.patch.object(doctor, "discover_resumable_candidates", return_value=[item]), \
             mock.patch.object(doctor, "select_resumable_candidate",
                               return_value={"status": "RESUMABLE", "candidate": {"path": str(candidate)}}):
            exhausted = _doctor_output(root)
        assert "retry budget is exhausted" in exhausted, exhausted


def test_doctor_reports_unreadable_record_without_erasing_failure():
    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        readable = root / ".GSE1.candidate.20260101T000000Z-1-sop-geo-invocation-old"
        (readable / "01_metadata").mkdir(parents=True)
        write_tsv(readable / "01_metadata/discovery_summary.tsv",
                  ["gse_accession", "run_result", "reason_codes"],
                  [{"gse_accession": "GSE1", "run_result": "STOPPED_FOR_REVIEW",
                    "reason_codes": "ELIGIBILITY_EVIDENCE_CONFLICT"}])
        broken = root / ".GSE2.candidate.20260202T000000Z-2-sop-geo-invocation-bad"
        (broken / "09_manifest").mkdir(parents=True)
        (broken / "09_manifest/workflow_manifest.tsv").write_bytes(b"field\n\xff\n")
        output = _doctor_output(root)
        # An unreadable record must not collapse into a false "no failure" claim.
        assert "No retained failure record found." not in output, output
        assert "UNREADABLE_WORKFLOW_RECORD" in output, output
        assert "ELIGIBILITY_EVIDENCE_CONFLICT" in output, output
        assert "[Errno" not in output
        # A listing rebuilt after recovery discovery failed must not offer resume.
        filtered = _doctor_output(root, "GSE1")
        assert "Resume the retained occurrence" not in filtered, filtered
        assert "No reliable automatic recovery" in filtered, filtered


if __name__ == "__main__":
    test_manifest_and_publication_recovery(); test_invalid_occurrence_fails_closed(); test_retry_budget_and_stable_occurrence_roots()
    test_malformed_execution_input_evidence_is_not_resumable_or_runnable()
    test_doctor_selects_real_failure_never_valid_empty_or_success()
    test_doctor_recovery_advice_uses_existing_selection()
    test_doctor_reports_unreadable_record_without_erasing_failure()
    print("PASS: v0.6 checkpoint manifest, fail-closed execution evidence, Doctor precedence, bounded retry, and publication recovery")
