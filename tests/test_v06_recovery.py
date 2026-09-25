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


def test_doctor_never_falls_back_from_canonical_completeness_conflict():
    from run_topology import COMPLETENESS_FIELDS

    def invoke(root):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            assert doctor.main(["--formal-root", str(root), "--gse", "GSE1"]) == 0
        return output.getvalue()

    scenarios = ("absent_before_stage", "absent_when_required", "zero_gse", "duplicate_gse", "mixed_gse",
                 "malformed_value", "canonical_workflow_disagreement", "coherent")
    for scenario in scenarios:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary); candidate, _, _ = retained_candidate(base)
            completeness_path = candidate / "09_manifest/delivery_completeness.tsv"
            rows = list(csv.DictReader(completeness_path.open(), delimiter="\t"))
            row = workflow_row(candidate)
            if scenario == "absent_before_stage":
                completeness_path.unlink(); row["checkpoint_stage"] = "SCOPE_AUTH_FROZEN"; row["delivery_completeness"] = "COMPLETE"
            elif scenario == "absent_when_required":
                completeness_path.unlink(); row["checkpoint_stage"] = "PUBLICATION_READY"; row["delivery_completeness"] = "COMPLETE"
            elif scenario == "zero_gse":
                rows = [item for item in rows if item["entity_level"] != "GSE"]
            elif scenario == "duplicate_gse":
                rows.append(dict(next(item for item in rows if item["entity_level"] == "GSE")))
            elif scenario == "mixed_gse":
                mixed = dict(next(item for item in rows if item["entity_level"] == "GSE")); mixed["entity_accession"] = "GSE2"; rows.append(mixed)
            elif scenario == "malformed_value":
                next(item for item in rows if item["entity_level"] == "GSE")["completeness"] = "BROKEN"
            elif scenario == "canonical_workflow_disagreement":
                next(item for item in rows if item["entity_level"] == "GSE")["completeness"] = "PARTIAL"; row["delivery_completeness"] = "COMPLETE"
            if completeness_path.exists():
                write_tsv(completeness_path, COMPLETENESS_FIELDS, rows)
            rewrite_workflow(candidate, row)
            before = {str(path.relative_to(base)): path.read_bytes() for path in base.rglob("*") if path.is_file()}
            output = invoke(base)
            after = {str(path.relative_to(base)): path.read_bytes() for path in base.rglob("*") if path.is_file()}
            assert before == after, scenario
            if scenario == "absent_before_stage":
                assert "completeness=NOT_RECORDED" in output and "next_action=RESUME" in output, output
            elif scenario == "coherent":
                assert "completeness=COMPLETE" in output and "next_action=RESUME" in output, output
            elif scenario == "canonical_workflow_disagreement":
                assert "completeness=PARTIAL" in output and "next_action=NO_SAFE_ACTION" in output, output
            else:
                assert "completeness=CANONICAL_RECORD_CONFLICT" in output and "next_action=NO_SAFE_ACTION" in output, output


def test_doctor_formal_success_precedence_and_read_only_behavior():
    def invoke(root, candidates, formal=None):
        output = io.StringIO()
        patches = [
            mock.patch.object(doctor, "discover_resumable_candidates", return_value=candidates),
        ]
        if formal is not None:
            patches.append(mock.patch.object(doctor, "classify_candidate", return_value=formal))
        with patches[0]:
            context = patches[1] if len(patches) == 2 else contextlib.nullcontext()
            with context, contextlib.redirect_stdout(output):
                assert doctor.main(["--formal-root", str(root), "--gse", "GSE1"]) == 0
        return output.getvalue()

    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        formal_path = root / "GSE1"
        formal_path.mkdir()
        (formal_path / "sentinel").write_text("formal immutable\n")
        candidates = []
        for index in range(6):
            path = root / f".GSE1.candidate.{index}"
            path.mkdir()
            (path / "sentinel").write_text(f"candidate {index}\n")
            candidates.append({"path": str(path), "classification": "AMBIGUOUS", "reason": "historical failure"})
        before = {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}
        accepted = {"path": formal_path, "classification": "ACCEPTED_FORMAL", "gse_accession": "GSE1"}
        output = invoke(root, candidates, accepted)
        after = {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}
        assert before == after
        assert output.count("\tclassification=AMBIGUOUS\t") == 6
        assert "formal_status=SUCCESS" in output
        assert "next_action=NONE" in output
        assert "next_action_reason=FORMAL_SUCCESS_AUTHORITATIVE" in output
        assert "classification=AMBIGUOUgse=" not in output

        output = invoke(root, [], accepted)
        assert "candidate_count=0" in output and "next_action=NONE" in output

        corrupt = {"path": formal_path, "classification": "AMBIGUOUS", "gse_accession": "GSE1", "reason_code": "INCOHERENT_NATIVE_PUBLICATION"}
        output = invoke(root, candidates, corrupt)
        assert "formal_status=SUCCESS" not in output
        assert "next_action=AMBIGUOUS" in output
        assert "INVALID_OR_UNPROVEN_UNFINISHED_OCCURRENCE" in output

        shutil.rmtree(formal_path)
        output = invoke(root, candidates)
        assert "formal_target=ABSENT" in output and "next_action=AMBIGUOUS" in output

        resumable = [{
            "path": str(root / ".GSE1.candidate.resumable"), "classification": "UNFINISHED",
            "record": {"row": {"gse_accession": "GSE1"}},
        }]
        with mock.patch.object(doctor, "recorded_projection", return_value={
            "completeness": "NOT_RECORDED", "expected_hash": "", "reconciliation_rows": "",
            "next_action": "RESUME", "reason": "",
        }):
            output = invoke(root, resumable)
        assert "next_action=RESUME" in output and "resume_gse=GSE1" in output


if __name__ == "__main__":
    test_manifest_and_publication_recovery(); test_invalid_occurrence_fails_closed(); test_retry_budget_and_stable_occurrence_roots()
    test_malformed_execution_input_evidence_is_not_resumable_or_runnable()
    test_doctor_never_falls_back_from_canonical_completeness_conflict()
    test_doctor_formal_success_precedence_and_read_only_behavior()
    print("PASS: v0.6 checkpoint manifest, fail-closed execution evidence, Doctor precedence, bounded retry, and publication recovery")
