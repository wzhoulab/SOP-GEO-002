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

import product_lifecycle  # noqa: E402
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
        release = home / ".local/share/SOP-GEO-002/releases/1.2.0"
        release.mkdir(parents=True)
        (release / "SOP_GEO_002_v1.2.0.R").write_text("# engine\n", encoding="utf-8")
        (home / "manifest.json").write_text('{"active_release_path": ".local/share/SOP-GEO-002/releases/1.2.0", "version": "1.2.0"}\n', encoding="utf-8")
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


test_readme_seven_sections_and_links()
test_readme_no_usable_result()
test_maintain_reports_failure_path_readably()
print("PASS: Stage C terminal/report/maintain presentation")
