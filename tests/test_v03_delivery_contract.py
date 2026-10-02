#!/usr/bin/env python3

import gzip
import hashlib
import pathlib
import shutil
import sys
import tempfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from delivery_core import (SCHEMA, EXPECTED_ARTIFACT_FIELDS, artifact_reconciliation_rows, build_expected_artifacts,
                           expected_artifact_hash, read_expected_artifacts, reconcile_files,
                           write_expected_artifacts)
from phase_ii_provenance import compare_file_facts
from run_topology import delivery_completeness_rows
import deliver


def gz(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as handle:
        handle.write(data)
    return path.read_bytes()


def fact(srr, srx, role, blob):
    suffix = "" if role == "SINGLE" else f"_{role[-1]}"
    basename = f"{srr}{suffix}.fastq.gz"
    url = f"ftp.sra.ebi.ac.uk/vol1/{basename}"
    return {"source_system": "ENA", "srr": srr, "srx": srx,
            "library_layout": "SINGLE" if role == "SINGLE" else "PAIRED", "mate": role,
            "url": url, "source_remote_path": url, "source_remote_basename": basename,
            "canonical_path": url, "basename": basename, "remote_md5": hashlib.md5(blob).hexdigest(),
            "expected_bytes": len(blob), "evidence_path": "source/ena.tsv"}


with tempfile.TemporaryDirectory() as temporary:
    root = pathlib.Path(temporary)
    blob1 = gzip.compress(b"single\n", mtime=0)
    blob2 = gzip.compress(b"r1\n", mtime=0)
    blob3 = gzip.compress(b"r2\n", mtime=0)
    source = [fact("SRR1", "SRX1", "SINGLE", blob1), fact("SRR2", "SRX2", "R1", blob2), fact("SRR2", "SRX2", "R2", blob3)]
    fetch = [dict(row, remote_path=row["url"], remote_basename=row["source_remote_basename"],
                  local_basename=row["source_remote_basename"].replace(".fastq.gz", "_local.fastq.gz")) for row in source]
    # The pinned metadata rule names the local object from experiment/run and
    # preserves the paired role suffix.
    fetch[0]["local_basename"] = "SRX1_SRR1.fastq.gz"
    fetch[1]["local_basename"] = "SRX2_SRR2_1.fastq.gz"
    fetch[2]["local_basename"] = "SRX2_SRR2_2.fastq.gz"
    for index, row in enumerate(fetch):
        row["library_layout"] = source[index]["library_layout"]
    comparisons = compare_file_facts(source, fetch)
    manifest = [
        {"gse_accession": "GSE1", "gsm_accession": "GSM1", "srx_accession": "SRX1", "srr_accession": "SRR1", "approval_state": "APPROVED", "identity_state": "CONFIRMED", "assay_eligibility": "ELIGIBLE", "availability_state": "AVAILABLE"},
        {"gse_accession": "GSE1", "gsm_accession": "GSM1", "srx_accession": "SRX2", "srr_accession": "SRR2", "approval_state": "APPROVED", "identity_state": "CONFIRMED", "assay_eligibility": "ELIGIBLE", "availability_state": "AVAILABLE"},
        {"gse_accession": "GSE1", "gsm_accession": "GSM2", "srx_accession": "", "srr_accession": "", "approval_state": "SELECTED_NO_SRR", "identity_state": "CONFIRMED", "assay_eligibility": "ELIGIBLE", "availability_state": "NOT_AVAILABLE"},
    ]
    expected_a = build_expected_artifacts("GSE1", manifest, source, fetch, comparisons, "2026-01-01T00:00:00Z")
    expected_b = build_expected_artifacts("GSE1", manifest, source, fetch, comparisons, "2026-02-01T00:00:00Z")
    assert all(row["expectation_disposition"] == "EXPECTED" for row in expected_a)
    assert expected_artifact_hash(expected_a) == expected_artifact_hash(expected_b)
    digest = write_expected_artifacts(root, expected_a)
    loaded, loaded_digest = read_expected_artifacts(root, ["SRR1", "SRR2"])
    assert loaded_digest == digest and len(loaded) == len(expected_a)
    assert [row["artifact_id"] for row in loaded] == [row["artifact_id"] for row in expected_a]
    assert [row["artifact_role"] for row in loaded] == ["SINGLE", "R1", "R2"]
    assert set(loaded[0]) == set(EXPECTED_ARTIFACT_FIELDS) and "state" not in loaded[0]

    # A missing remote checksum is retained as an unsupported expectation and
    # cannot produce an execution hash.
    unsupported = [dict(row) for row in expected_a]
    unsupported[0]["expectation_disposition"] = "UNSUPPORTED"
    unsupported[0]["reason_codes"] = "REMOTE_CHECKSUM_MISSING"
    blocked = root / "blocked"
    write_expected_artifacts(blocked, unsupported, freeze=False)
    assert not (blocked / "expected_artifacts.sha256").exists()

    fastq = root / "fastq"
    gz(fastq / "SRX1_SRR1.fastq.gz", b"single\n")
    gz(fastq / "SRX2_SRR2_1.fastq.gz", b"r1\n")
    extra = fastq / "unexpected.fastq.gz"
    extra.write_bytes(blob1)
    file_facts = [{"srr": "SRR1", "basename": "SRX1_SRR1.fastq.gz", "remote_md5": hashlib.md5((fastq / "SRX1_SRR1.fastq.gz").read_bytes()).hexdigest(), "expected_bytes": (fastq / "SRX1_SRR1.fastq.gz").stat().st_size, "remote_path": "ftp://host/SRX1_SRR1.fastq.gz", "remote_basename": "SRX1_SRR1.fastq.gz", "local_basename": "SRX1_SRR1.fastq.gz", "library_layout": "SINGLE", "mate": "SINGLE"},
                  {"srr": "SRR2", "basename": "SRX2_SRR2_1.fastq.gz", "remote_md5": hashlib.md5((fastq / "SRX2_SRR2_1.fastq.gz").read_bytes()).hexdigest(), "expected_bytes": (fastq / "SRX2_SRR2_1.fastq.gz").stat().st_size, "remote_path": "ftp://host/SRX2_SRR2_1.fastq.gz", "remote_basename": "SRX2_SRR2_1.fastq.gz", "local_basename": "SRX2_SRR2_1.fastq.gz", "library_layout": "PAIRED", "mate": "R1"},
                  {"srr": "SRR2", "basename": "SRX2_SRR2_2.fastq.gz", "remote_md5": hashlib.md5(blob3).hexdigest(), "expected_bytes": len(blob3), "remote_path": "ftp://host/SRX2_SRR2_2.fastq.gz", "remote_basename": "SRX2_SRR2_2.fastq.gz", "local_basename": "SRX2_SRR2_2.fastq.gz", "library_layout": "PAIRED", "mate": "R2"}]

    # Production-shaped complete path: canonical expected rows have no
    # post-acquisition state; reconciliation rows carry qualification state.
    complete_fastq = root / "complete-fastq"
    gz(complete_fastq / "SRX1_SRR1.fastq.gz", b"single\n")
    gz(complete_fastq / "SRX2_SRR2_1.fastq.gz", b"r1\n")
    gz(complete_fastq / "SRX2_SRR2_2.fastq.gz", b"r2\n")
    complete_facts = [dict(row) for row in file_facts]
    for row in complete_facts:
        path = complete_fastq / row["basename"]
        row["remote_md5"] = hashlib.md5(path.read_bytes()).hexdigest()
        row["expected_bytes"] = path.stat().st_size
    complete_observed, complete_srrs, complete_state = reconcile_files(["SRR1", "SRR2"], complete_facts, complete_fastq)
    assert complete_srrs == ["SRR1", "SRR2"] and complete_state == "SUCCESS"
    complete_rows = delivery_completeness_rows("GSE1", manifest, loaded, complete_observed,
                                                ["GSM1"], expected_hash=digest,
                                                acquisition_requested=True, publication_srrs=["SRR1", "SRR2"])
    complete_gsm = next(row for row in complete_rows if row["entity_level"] == "GSM")
    complete_gse = next(row for row in complete_rows if row["entity_level"] == "GSE")
    assert complete_gsm["completeness"] == complete_gse["completeness"] == "COMPLETE"

    observed, complete, state = reconcile_files(["SRR1", "SRR2"], file_facts, fastq)
    assert complete == ["SRR1"] and state != "SUCCESS"
    assert any(row.get("state") == "MISSING" and row.get("mate") == "R2" for row in observed)
    assert any(row.get("state") == "EXTRA" for row in observed)
    reconciliation = artifact_reconciliation_rows("GSE1", manifest, expected_a, observed, digest,
                                                   publication_srrs=["SRR1"], validation_utc="2026-01-01T00:00:00Z")
    assert len(reconciliation) == len(expected_a) + 1
    assert any(row["observation"] == "MISSING" for row in reconciliation)
    assert any(row["observation"] == "EXTRA" and row["mapping"] == "UNAPPROVED" for row in reconciliation)
    assert sum(row["publication_disposition"] == "PUBLISH" for row in reconciliation) == 1

    completeness = delivery_completeness_rows("GSE1", manifest, expected_a, observed,
                                               ["GSM1", "GSM2"], expected_hash=digest,
                                               acquisition_requested=True, publication_srrs=["SRR1"])
    gsm = {row["entity_accession"]: row for row in completeness if row["entity_level"] == "GSM"}
    gse = next(row for row in completeness if row["entity_level"] == "GSE")
    assert gsm["GSM1"]["completeness"] == "PARTIAL"
    assert gsm["GSM2"]["completeness"] == "NONE"
    assert gse["completeness"] == "PARTIAL"
    assert gsm["GSM2"]["selected_denominator"] == "TRUE"

    # A selected GSM with conclusive no-public-SRR facts is publishable as a
    # metadata-only NONE project; no execution input or synthetic FASTQ is made.
    identity = root / "none-identity"
    identity.mkdir()
    (identity / "source").mkdir()
    (identity / "source/evidence.txt").write_text("successful archive absence\n")
    def table(path, fields, rows):
        import csv
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
            writer.writeheader(); writer.writerows(rows)
    table(identity / "identity_summary.tsv",
          ["schema_version", "gse_accession", "top_level_result", "gsm_count", "eligible_count", "excluded_count", "review_count", "final_eligible_gsm_count", "selected_gsm_count", "selected_srx_count", "selected_srr_count", "approved_gsm_count", "approved_srx_count", "approved_srr_count", "selection_mode", "selection_utc"],
          [{"schema_version": SCHEMA, "gse_accession": "GSE2", "top_level_result": "SUCCESS", "gsm_count": "1", "eligible_count": "1", "excluded_count": "0", "review_count": "0", "final_eligible_gsm_count": "1", "selected_gsm_count": "1", "selected_srx_count": "0", "selected_srr_count": "0", "approved_gsm_count": "0", "approved_srx_count": "0", "approved_srr_count": "0", "selection_mode": "SUBSET", "selection_utc": "2026-01-01T00:00:00Z"}])
    table(identity / "sample_metadata.tsv", ["gsm_accession", "eligibility_state", "eligibility_reason_code", "eligibility_explanation"], [{"gsm_accession": "GSM9", "eligibility_state": "ELIGIBLE", "eligibility_reason_code": "TARGET_ASSAY_CONFIRMED", "eligibility_explanation": "fixture"}])
    table(identity / "accession_manifest.tsv", ["gse_accession", "gsm_accession", "srx_accession", "srr_accession", "assay_eligibility", "identity_state", "availability_state", "availability_reason", "selection_state", "approval_state"], [{"gse_accession": "GSE2", "gsm_accession": "GSM9", "srx_accession": "", "srr_accession": "", "assay_eligibility": "ELIGIBLE", "identity_state": "CONFIRMED", "availability_state": "NOT_AVAILABLE", "availability_reason": "NO_PUBLIC_SRR_OBSERVED", "selection_state": "SELECTED", "approval_state": "SELECTED_NO_SRR"}])
    table(identity / "gsm_selection.tsv", ["schema_version", "gse_accession", "gsm_accession", "selection_mode", "selection_utc"], [{"schema_version": SCHEMA, "gse_accession": "GSE2", "gsm_accession": "GSM9", "selection_mode": "SUBSET", "selection_utc": "2026-01-01T00:00:00Z"}])
    work = root / "none-work"; candidate = root / "none-candidate"; formal = root / "none-formal"
    controller = deliver.DeliveryController(boundary=lambda path: None)
    context = deliver.Context("GSE2", identity, candidate, work, formal, ROOT, root / "tools", None, True)
    assert controller.run(context) == deliver.SUCCESS
    assert formal.exists() and not list((formal / "02_fastq").glob("*.fastq.gz"))
    complete = next(row for row in __import__("csv").DictReader((formal / "09_manifest/delivery_completeness.tsv").open(), delimiter="\t") if row["entity_level"] == "GSE")
    summary = next(row for row in __import__("csv").DictReader((formal / "09_manifest/run_summary.tsv").open(), delimiter="\t"))
    assert complete["completeness"] == "NONE" and summary["analysis_fastq_ready"] == "NO"

    # Controller integration: one complete SRR is published while an
    # incomplete PE sibling remains fully represented and withheld.
    partial_identity = root / "partial-identity"
    partial_identity.mkdir(); (partial_identity / "source").mkdir()
    (partial_identity / "source/evidence.txt").write_text("fixture\n")
    approved_bytes = b"SRR1\nSRR2\n"; approved_hash = hashlib.sha256(approved_bytes).hexdigest()
    (partial_identity / "approved_srrs.txt").write_bytes(approved_bytes)
    (partial_identity / "approved_srrs.sha256").write_text(f"{approved_hash}  approved_srrs.txt\n")
    table(partial_identity / "sample_metadata.tsv", ["gsm_accession", "eligibility_state", "eligibility_reason_code", "eligibility_explanation"], [{"gsm_accession": "GSM1", "eligibility_state": "ELIGIBLE", "eligibility_reason_code": "TARGET_ASSAY_CONFIRMED", "eligibility_explanation": "fixture"}])
    partial_manifest = [
        {"gse_accession": "GSE3", "gsm_accession": "GSM1", "srx_accession": "SRX1", "srr_accession": "SRR1", "assay_eligibility": "ELIGIBLE", "scope_disposition": "IN_SCOPE", "identity_state": "CONFIRMED", "library_layout": "SINGLE", "approval_state": "APPROVED", "selection_state": "SELECTED", "availability_state": "AVAILABLE"},
        {"gse_accession": "GSE3", "gsm_accession": "GSM1", "srx_accession": "SRX2", "srr_accession": "SRR2", "assay_eligibility": "ELIGIBLE", "scope_disposition": "IN_SCOPE", "identity_state": "CONFIRMED", "library_layout": "PAIRED", "approval_state": "APPROVED", "selection_state": "SELECTED", "availability_state": "AVAILABLE"},
    ]
    table(partial_identity / "accession_manifest.tsv", list(partial_manifest[0]), partial_manifest)
    table(partial_identity / "identity_summary.tsv", ["schema_version", "gse_accession", "top_level_result", "gsm_count", "eligible_count", "excluded_count", "review_count", "approved_set_sha256", "approved_srr_count", "selected_gsm_count", "selected_srx_count", "selected_srr_count", "approved_gsm_count", "approved_srx_count", "selection_mode", "selection_utc"], [{"schema_version": SCHEMA, "gse_accession": "GSE3", "top_level_result": "SUCCESS", "gsm_count": "1", "eligible_count": "1", "excluded_count": "0", "review_count": "0", "approved_set_sha256": approved_hash, "approved_srr_count": "2", "selected_gsm_count": "1", "selected_srx_count": "2", "selected_srr_count": "2", "approved_gsm_count": "1", "approved_srx_count": "2", "selection_mode": "ALL", "selection_utc": "2026-01-01T00:00:00Z"}])
    table(partial_identity / "gsm_selection.tsv", ["schema_version", "gse_accession", "gsm_accession", "selection_mode", "selection_utc"], [{"schema_version": SCHEMA, "gse_accession": "GSE3", "gsm_accession": "GSM1", "selection_mode": "ALL", "selection_utc": "2026-01-01T00:00:00Z"}])
    payloads = {}
    for name, data in (("SRX1_SRR1.fastq.gz", b"single\n"), ("SRX2_SRR2_1.fastq.gz", b"r1\n"), ("SRX2_SRR2_2.fastq.gz", b"r2\n")):
        payloads[name] = gzip.compress(data, mtime=0)
    partial_facts = [
        {"srr": "SRR1", "basename": "SRX1_SRR1.fastq.gz", "remote_md5": hashlib.md5(payloads["SRX1_SRR1.fastq.gz"]).hexdigest(), "expected_bytes": len(payloads["SRX1_SRR1.fastq.gz"]), "remote_path": "ftp://host/SRR1.fastq.gz", "remote_basename": "SRR1.fastq.gz", "local_basename": "SRX1_SRR1.fastq.gz", "library_layout": "SINGLE", "mate": "SINGLE"},
        {"srr": "SRR2", "basename": "SRX2_SRR2_1.fastq.gz", "remote_md5": hashlib.md5(payloads["SRX2_SRR2_1.fastq.gz"]).hexdigest(), "expected_bytes": len(payloads["SRX2_SRR2_1.fastq.gz"]), "remote_path": "ftp://host/SRR2_1.fastq.gz", "remote_basename": "SRR2_1.fastq.gz", "local_basename": "SRX2_SRR2_1.fastq.gz", "library_layout": "PAIRED", "mate": "R1"},
        {"srr": "SRR2", "basename": "SRX2_SRR2_2.fastq.gz", "remote_md5": hashlib.md5(payloads["SRX2_SRR2_2.fastq.gz"]).hexdigest(), "expected_bytes": len(payloads["SRX2_SRR2_2.fastq.gz"]), "remote_path": "ftp://host/SRR2_2.fastq.gz", "remote_basename": "SRR2_2.fastq.gz", "local_basename": "SRX2_SRR2_2.fastq.gz", "library_layout": "PAIRED", "mate": "R2"},
    ]
    metadata = root / "partial-metadata"; metadata.mkdir(); (metadata / "execution_input.csv").write_bytes(approved_bytes); (metadata / "preflight").mkdir()
    expected_rows = []
    for fact_row in partial_facts:
        ident = partial_manifest[0] if fact_row["srr"] == "SRR1" else partial_manifest[1]
        expected_rows.append({"gse_accession": "GSE3", "gsm_accession": ident["gsm_accession"], "srx_accession": ident["srx_accession"], "srr_accession": fact_row["srr"], "artifact_id": f"{fact_row['srr']}|{fact_row['mate']}|{fact_row['remote_basename']}", "library_layout": fact_row["library_layout"], "artifact_role": fact_row["mate"], "acquisition_route": "DIRECT_FASTQ_FTP", "source_url": fact_row["remote_path"], "source_basename": fact_row["remote_basename"], "expected_local_basename": fact_row["basename"], "source_md5": fact_row["remote_md5"], "expected_bytes": fact_row["expected_bytes"], "fetchngs_remote_path": fact_row["remote_path"], "fetchngs_remote_basename": fact_row["remote_basename"], "fetchngs_local_basename": fact_row["basename"], "source_comparison_state": "MATCH", "expectation_disposition": "EXPECTED", "reason_codes": "", "evidence_reference": "fixture", "freeze_utc": "2026-01-01T00:00:00Z"})
    partial_hash = write_expected_artifacts(metadata, expected_rows)
    table(metadata / "metadata_validation_summary.tsv", ["validation_state", "download_authorized", "preflight_exit_code", "approved_srr_count", "approved_set_sha256", "validated_srr_count", "expected_artifact_hash", "expected_artifacts_frozen", "reason_codes"], [{"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0", "approved_srr_count": "2", "approved_set_sha256": approved_hash, "validated_srr_count": "2", "expected_artifact_hash": partial_hash, "expected_artifacts_frozen": "TRUE", "reason_codes": ""}])
    table(metadata / "phase_ii_branch_validation.tsv", ["branch_validation_state", "reason_codes"], [{"branch_validation_state": "PASS", "reason_codes": ""}])

    class PartialRunner:
        def probe(self, path): return []
        def run_full(self, execution_input, outdir, runtime_root):
            runtime_root = pathlib.Path(runtime_root); outdir = pathlib.Path(outdir)
            (runtime_root / "logs").mkdir(parents=True); (runtime_root / "reports").mkdir()
            (runtime_root / "full_download_override.config").write_text("process { maxRetries = 0 }\n")
            (runtime_root / ".nextflow.log").write_text("WorkflowStats[retriesCount=0]\n")
            table(runtime_root / "logs/download.trace.txt", ["task_id", "hash", "native_id", "name", "status", "exit", "attempt"], [{"task_id": "1", "hash": "a", "native_id": "1", "name": "TASK (SRR1)", "status": "COMPLETED", "exit": "0", "attempt": "1"}, {"task_id": "2", "hash": "b", "native_id": "2", "name": "TASK (SRR2)", "status": "COMPLETED", "exit": "0", "attempt": "1"}])
            (runtime_root / "logs/download.command.json").write_text("[]\n"); (runtime_root / "reports/download.report.html").write_text("report\n")
            versions = outdir / "pipeline_info/nf_core_fetchngs_software_mqc_versions.yml"
            for fact_row in partial_facts[:2]:
                target = outdir / "fastq" / fact_row["basename"]; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(payloads[fact_row["basename"]])
            return {"exit_code": 0, "trace_path": runtime_root / "logs/download.trace.txt", "nextflow_log": runtime_root / ".nextflow.log", "provenance": {"override_config_sha256": "x", "workflow_path_sha256": "y"}}

    partial_work = root / "partial-work"; partial_candidate = root / "partial-candidate"; partial_formal = root / "partial-formal"; partial_work.mkdir()
    isolated_formal_root = root / "formal-root"
    isolated_formal_root.mkdir()
    context = deliver.Context("GSE3", partial_identity, partial_candidate, partial_work, partial_formal, ROOT, root / "tools", metadata, True)
    context.formal_root = isolated_formal_root
    with mock.patch.object(deliver, "parse_resolved_sets", return_value=(["SRR1", "SRR2"], {})), mock.patch.object(deliver, "expected_file_facts", return_value=partial_facts), mock.patch.object(deliver.shutil, "disk_usage", return_value=type("Usage", (), {"free": 100 * 1024**3})()):
        assert deliver.DeliveryController(PartialRunner(), boundary=lambda path: None).run(context) == deliver.SUCCESS
    published = sorted(path.name for path in (partial_formal / "02_fastq").glob("*.fastq.gz"))
    assert published == ["SRX1_SRR1.fastq.gz"]
    final_rows = list(__import__("csv").DictReader((partial_formal / "09_manifest/delivery_completeness.tsv").open(), delimiter="\t"))
    assert next(row for row in final_rows if row["entity_level"] == "GSE")["completeness"] == "PARTIAL"
    assert next(row for row in final_rows if row["entity_level"] == "SRR" and row["entity_accession"] == "SRR2")["publication_disposition"] == "WITHHOLD"
    # The Stage B handoff carries only the complete published unit; the
    # incomplete PE sibling is not recast as SE or as a usable pair.
    handoff_path = partial_formal / "02_fastq" / "BRS001_handoff.tsv"
    handoff = list(__import__("csv").DictReader(handoff_path.open(), delimiter="\t"))
    assert len(handoff) == 1 and handoff[0]["unit_id"] == "SRR1"
    assert handoff[0]["sample_id"] == "GSM1" and handoff[0]["source_experiment"] == "SRX1"
    assert handoff[0]["layout"] == "SE" and handoff[0]["fastq_1"] == "SRX1_SRR1.fastq.gz" and handoff[0]["fastq_2"] == ""
    partial_summary = next(row for row in __import__("csv").DictReader((partial_formal / "09_manifest/run_summary.tsv").open(), delimiter="\t"))
    assert partial_summary["brs_handoff_path"] == "02_fastq/BRS001_handoff.tsv"
    assert partial_summary["brs_handoff_unit_count"] == "1" and partial_summary["brs_handoff_fastq_count"] == "1"
    assert "(02_fastq/BRS001_handoff.tsv)" in (partial_formal / "README.md").read_text()

    class RetryRunner(PartialRunner):
        def __init__(self): self.count = 0
        def run_full(self, execution_input, outdir, runtime_root):
            self.count += 1
            if self.count == 1:
                runtime_root = pathlib.Path(runtime_root); (runtime_root / "logs").mkdir(parents=True); (runtime_root / "reports").mkdir()
                (runtime_root / "logs/download.stderr.log").write_text("connection timeout\n")
                (runtime_root / "logs/download.stdout.log").write_text("")
                (runtime_root / ".nextflow.log").write_text("WorkflowStats[retriesCount=0]\n")
                return {"exit_code": 1, "stderr_path": runtime_root / "logs/download.stderr.log", "stdout_path": runtime_root / "logs/download.stdout.log", "nextflow_log": runtime_root / ".nextflow.log", "start_utc": "a", "end_utc": "b"}
            return super().run_full(execution_input, outdir, runtime_root)

    retry_work = root / "retry-work"; retry_candidate = root / "retry-candidate"; retry_formal = root / "retry-formal"; retry_work.mkdir()
    retry_runner = RetryRunner()
    retry_context = deliver.Context("GSE3", partial_identity, retry_candidate, retry_work, retry_formal, ROOT, root / "tools", metadata, True)
    retry_context.formal_root = isolated_formal_root
    with mock.patch.object(deliver, "parse_resolved_sets", return_value=(["SRR1", "SRR2"], {})), mock.patch.object(deliver, "expected_file_facts", return_value=partial_facts), mock.patch.object(deliver.shutil, "disk_usage", return_value=type("Usage", (), {"free": 100 * 1024**3})()):
        assert deliver.DeliveryController(retry_runner, boundary=lambda path: None).run(retry_context) == deliver.SUCCESS
    assert retry_runner.count == 2 and len(retry_context.attempts) == 2
    assert {row["approved_set_sha256"] for row in retry_context.attempts} == {approved_hash}
    assert {row["expected_artifact_hash"] for row in retry_context.attempts} == {partial_hash}

    trace = root / "wget-network-failure.trace"
    trace.write_text("NFCORE_FETCHNGS:FETCHNGS:SRA_FASTQ_FTP (SRR1)\nCommand exit status:\n  4\n")
    retryable, reason = deliver.classify_acquisition_failure({"nextflow_log": trace})
    assert retryable is True and reason == "TRANSIENT_ACQUISITION_FAILURE"

    network = trace.read_text()
    trace.write_text("Sep-18 06:32:48.403 DEBUG executor\nSep-18 06:32:48.404 DEBUG executor\n" + network)
    assert deliver.classify_acquisition_failure({"nextflow_log": trace}) == (True, "TRANSIENT_ACQUISITION_FAILURE")
    headers = "  HTTP/1.1 206 Partial Content\n  Content-Type: application/x-gzip\n"
    trace.write_text(network + headers)
    assert deliver.classify_acquisition_failure({"nextflow_log": trace}) == (True, "TRANSIENT_ACQUISITION_FAILURE")
    for evidence in ("ERROR 403: Forbidden", "HTTP/1.1 404 Not Found", "HTTP status code: 403", "checksum mismatch", "gzip: invalid compressed data--crc error"):
        trace.write_text(network + headers + evidence)
        assert deliver.classify_acquisition_failure({"nextflow_log": trace}) == (False, "NON_RETRYABLE_ACQUISITION_FAILURE")

print("PASS: v0.3 expected freeze, reconciliation, PE withholding, and hierarchical completeness")
