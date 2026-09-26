#!/usr/bin/env python3
"""Stage C terminal/report/maintain presentation regressions."""

from __future__ import annotations

import collections
import contextlib
import io
import pathlib
import sys
import tempfile
from types import SimpleNamespace
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "lifecycle"))

import lifecycle as product_lifecycle  # noqa: E402
from run_summary import render_readme  # noqa: E402


def base_summary(**overrides):
    summary = collections.defaultdict(str, {
        "gse_accession": "GSE1", "sop_version": "1.2.0", "run_identifier": "run-1",
        "run_mode": "AUTHORIZED_DELIVERY", "selected_gsm_count": "2", "approved_srr_count": "2",
        "expected_fastq_count": "2", "delivery_completeness": "COMPLETE", "selection_mode": "SUBSET",
        "delivered_fastq_count": "2", "delivered_srr_count": "2", "brs_handoff_unit_count": "2",
        "brs_handoff_path": "02_fastq/BRS001_handoff.tsv", "formal_project_location": "/tmp/GSE1",
        "top_level_result": "SUCCESS", "final_eligible_gsm_count": "3",
        "identity_reconciliation_state": "PASS", "file_integrity_state": "PASS",
        "publication_state": "SUCCESS", "selected_brs_ready_count": "2", "selected_brs_not_ready_count": "0",
        "producer_readiness_umi_limited_count": "0",
    })
    summary.update(overrides)
    return summary


def test_readme_seven_sections_and_links():
    handoff = [{"unit_id": "SRR1", "layout": "PE", "sample_id": "GSM1", "source_run": "SRR1",
                "fastq_1": "SRX1_SRR1_1.fastq.gz", "fastq_2": "SRX1_SRR1_2.fastq.gz"}]
    readme = render_readme(base_summary(), [], handoff)
    for section in ("## 1. Run summary", "## 2. Methods draft", "## 3. Key outputs", "## 4. Next steps",
                    "## 5. Inputs and task scope", "## 6. Processing and interpretation",
                    "## 7. Checks and limitations"):
        assert section in readme, section
    assert "**Start here:**" in readme and "(02_fastq/BRS001_handoff.tsv)" in readme
    assert "[SRX1_SRR1_1.fastq.gz](02_fastq/SRX1_SRR1_1.fastq.gz)" in readme
    methods = readme.split("## 2. Methods draft\n\n", 1)[1].split("\n\n", 1)[1].split("\n\n", 1)[0].strip()
    assert methods.count(".") == 2 and "governance" not in methods.lower()


def test_readme_no_usable_result():
    summary = base_summary(top_level_result="SUCCESS", delivery_completeness="NONE",
                           delivered_fastq_count="0", delivered_srr_count="0",
                           brs_handoff_unit_count="0", brs_handoff_path="", formal_project_location="",
                           publication_state="SUCCESS")
    readme = render_readme(summary, [])
    assert "no usable fastq" in readme.lower()
    assert "No Methods draft is provided" in readme
    assert "No runnable FASTQ deliverable was published" in readme


def test_maintain_reports_failure_path_readably():
    with tempfile.TemporaryDirectory() as temporary:
        home = pathlib.Path(temporary)
        release = home / ".local/share/SOP-GEO-002/releases/1.5.0"
        release.mkdir(parents=True)
        (release / "SOP_GEO_002_v1.5.0.R").write_text("# engine\n", encoding="utf-8")
        (home / "manifest.json").write_text('{"active_release_path": ".local/share/SOP-GEO-002/releases/1.5.0", "version": "1.5.0"}\n', encoding="utf-8")
        formal_root = home / "formal"
        formal_root.mkdir()

        def fake_run(command, **kwargs):
            if str(command[0]).endswith("Rscript"):
                return SimpleNamespace(returncode=1, stdout="R package maintenance failed: boom\n")
            return SimpleNamespace(returncode=0, stdout="ok\n")

        output = io.StringIO()
        with mock.patch.object(product_lifecycle, "_manifest_path", return_value=home / "manifest.json"), \
             mock.patch.object(product_lifecycle, "_validate_installed_manifest", return_value=None), \
             mock.patch.object(product_lifecycle, "_reject_foreign_installed_files", return_value=None), \
             mock.patch.object(product_lifecycle, "_home_path", return_value=release), \
             mock.patch.object(product_lifecycle.shutil, "which",
                               side_effect=lambda name: f"/usr/bin/{name}" if name in {"Rscript", "python3"} else None), \
             mock.patch.object(product_lifecycle.subprocess, "run", side_effect=fake_run), \
             mock.patch.dict("os.environ", {"SOP_GEO_002_FORMAL_ROOT": str(formal_root)}), \
             contextlib.redirect_stdout(output):
            status = product_lifecycle._maintain(home)
        text = output.getvalue()
        assert status == 1 and "r_package_maintenance: FAIL" in text and "Report:" in text
        report_root = pathlib.Path(text.split("Report: ", 1)[1].splitlines()[0])
        rows = (report_root / "maintenance_report.tsv").read_text(encoding="utf-8")
        assert "r_package_maintenance\tFAIL" in rows


def test_readme_projects_execution_and_reason():
    # Authorization succeeded but no acquisition attempt ran: the operation must
    # not be reported as performed, and the direct reason must appear.
    not_run = base_summary(top_level_result="FAILURE", delivery_completeness="NOT_EVALUATED",
                           authorization_state="SUCCESS", download_authorized="TRUE",
                           acquisition_attempt_count="0", download_state="NOT_STARTED",
                           delivery_reconciliation_state="NOT_STARTED", publication_state="NOT_STARTED",
                           primary_reason_code="RUNTIME_VERSION_MISMATCH", brs_handoff_unit_count="0",
                           brs_handoff_path="", formal_project_location="")
    readme = render_readme(not_run, [])
    assert "| Acquisition |" not in readme
    assert "FASTQ acquisition was authorized but did not start" in readme
    assert "RUNTIME_VERSION_MISMATCH" in readme

    # An executed acquisition and publication are listed, with no Not-executed line.
    executed = base_summary(acquisition_attempt_count="1", download_state="SUCCESS",
                            delivery_reconciliation_state="SUCCESS", publication_state="SUCCESS",
                            authorization_state="SUCCESS", download_authorized="TRUE")
    done = render_readme(executed, [])
    assert "| Acquisition |" in done and "Not executed in this run" not in done

    # An attempted-but-failed acquisition is not reported as a completed download.
    failed = base_summary(top_level_result="FAILURE", acquisition_attempt_count="1", download_state="FAILURE",
                          delivered_fastq_count="0", expected_fastq_count="1",
                          delivery_reconciliation_state="NOT_STARTED", publication_state="NOT_STARTED",
                          primary_reason_code="FETCHNGS_EXIT_NONZERO")
    failed_readme = render_readme(failed, [])
    assert "| Acquisition |" in failed_readme and "did not complete" in failed_readme
    assert "Downloaded the expected FASTQ objects" not in failed_readme


def test_readme_methods_describe_additive_delivery():
    """An additive run must not imply the inherited units were re-downloaded."""
    readme = render_readme(base_summary(acquisition_action="ADDITIVE_ACQUISITION"), [])
    methods = readme.split("## 2. Methods draft\n\n", 1)[1].split("\n\n", 1)[1].split("\n\n", 1)[0].strip()
    assert methods.count(".") == 2
    assert "without re-downloading" in methods and "inherited" in methods
    assert "governance" not in methods.lower()


def test_maintain_uses_preserved_task_identity_and_tolerates_unreadable():
    with tempfile.TemporaryDirectory() as temporary:
        home = pathlib.Path(temporary)
        formal_root = home / "formal"
        candidate = formal_root / ".GSE1.candidate.20260101T000000Z-1-sop-geo-invocation-old"
        (candidate / "09_manifest").mkdir(parents=True)
        (candidate / "09_manifest/workflow_manifest.tsv").write_text(
            "gse_accession\ttop_level_result\tfailure_stage\tlast_failure_code\tstart_utc\n"
            "GSE1\tFAILURE\tdownload_state\tFETCHNGS_EXIT_NONZERO\t2026-01-01T00:00:00Z\n", encoding="utf-8")
        (candidate / "09_manifest/run_summary.tsv").write_text(
            "gse_accession\tsop_version\tprimary_reason_code\nGSE1\t1.2.0\tFETCHNGS_EXIT_NONZERO\n", encoding="utf-8")
        with mock.patch.dict("os.environ", {"SOP_GEO_002_FORMAL_ROOT": str(formal_root)}):
            rows = product_lifecycle._recent_task_rows(home)
        assert rows and "1.2.0" in rows[0]["detail"] and "1.5.0" not in rows[0]["detail"], rows
        # An unreadable retained record is isolated, not raised, and retained as a limitation.
        broken = formal_root / ".GSE2.candidate.20260202T000000Z-2-sop-geo-invocation-bad"
        (broken / "01_metadata").mkdir(parents=True)
        (broken / "01_metadata/discovery_summary.tsv").write_bytes(b"run_result\xff\n")
        with mock.patch.dict("os.environ", {"SOP_GEO_002_FORMAL_ROOT": str(formal_root)}):
            rows = product_lifecycle._recent_task_rows(home)
        assert any(row["status"] == "UNREADABLE" for row in rows), rows


test_readme_seven_sections_and_links()
test_readme_no_usable_result()
test_maintain_reports_failure_path_readably()
test_readme_projects_execution_and_reason()
test_readme_methods_describe_additive_delivery()
test_maintain_uses_preserved_task_identity_and_tolerates_unreadable()
print("PASS: Stage C terminal/report/maintain presentation")
