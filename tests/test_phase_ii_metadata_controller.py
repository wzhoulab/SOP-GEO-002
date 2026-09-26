#!/usr/bin/env python3
"""Focused v1.1 metadata-route controller tests."""

from __future__ import annotations

import csv
import pathlib
import sys
import tempfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import deliver
import validate_phase_ii_metadata as metadata
from delivery_core import GateError


assert metadata.canonical_fetchngs_version() == "1.12.0"
runner = metadata.NextflowMetadataRunner(ROOT)
assert runner.pipeline_arguments(ROOT) == [str(ROOT / "vendor/fetchngs-1.12.0")]

override = metadata.override_config_text(ROOT)
assert "params.download_method = 'ftp'" in override
assert "maxRetries = 0" in override
assert "sra_fastq_ftp" not in override

full_override = deliver.full_override_config_text()
assert "params.download_method = 'ftp'" in full_override
assert "maxRetries = 0" in full_override

with tempfile.TemporaryDirectory(prefix="sop-geo-002-metadata-trace-") as temporary:
    root = pathlib.Path(temporary)
    trace = root / "trace.tsv"
    fields = ["task_id", "hash", "native_id", "name", "status", "exit", "attempt"]
    with trace.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerow({"task_id": "1", "hash": "work/1", "native_id": "123", "name": "NFCORE_FETCHNGS:SRA:SRA_IDS_TO_RUNINFO (SRR1)", "status": "COMPLETED", "exit": "0", "attempt": "1"})
    assert metadata.validate_no_task_retries(trace, ["SRR1"])
    with trace.open("a", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writerow({"task_id": "2", "hash": "work/2", "native_id": "124", "name": "NFCORE_FETCHNGS:SRA:SRA_IDS_TO_RUNINFO (SRR1)", "status": "COMPLETED", "exit": "0", "attempt": "2"})
    try:
        metadata.validate_no_task_retries(trace, ["SRR1"])
    except deliver.TechnicalFailure as error:
        assert "FETCHNGS_TASK_RETRY_OBSERVED" in error.reasons
    else:
        raise AssertionError("metadata retry was accepted")

workflow = (ROOT / "vendor/fetchngs-1.12.0/workflows/sra/main.nf").read_text()
assert "download_method == 'ftp'" in workflow
assert "params.download_method == 'sratools'" in workflow
assert "params.download_method == 'aspera'" in workflow
assert "nf-core/configs" not in (ROOT / "vendor/fetchngs-1.12.0/nextflow.config").read_text()

# A genuine paired-layout/one-file ENA declaration stops as unsupported
# pretransfer evidence; a changed raw-response hash remains an integrity
# failure. Neither path may reach the metadata-only Nextflow runner.
with tempfile.TemporaryDirectory(prefix="sop-geo-002-ena-shape-") as temporary:
    root = pathlib.Path(temporary)
    for message, expected_state, expected_reason in (
        ("ENA response contains ambiguous file facts", metadata.STOPPED, "ENA_FILE_FACTS_AMBIGUOUS"),
        ("no ENA raw-response evidence is recorded", metadata.STOPPED, "ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED"),
        ("ENA raw-response SHA-256 mismatch", metadata.FAILURE, "SOURCE_OR_IDENTITY_GATE_FAILED"),
    ):
        destination = root / expected_reason
        with mock.patch.object(metadata, "validate_approved", return_value={"srrs": ["SRR1"], "sha256": "recorded"}), \
             mock.patch.object(metadata, "parse_ena_source_facts", side_effect=GateError(message)):
            controller = metadata.MetadataValidationController(preflight_runner=None, download_runner=None)
            assert controller.run(root, destination) == expected_state
        with (destination / "metadata_validation_summary.tsv").open(newline="") as handle:
            row = next(csv.DictReader(handle, delimiter="\t"))
        assert row["validation_state"] == expected_state
        assert expected_reason in row["reason_codes"]
        assert row["download_authorized"] == "FALSE"

# A successful official response with no run-file facts cannot be turned into
# a fetchngs execution failure or an invented FASTQ set.
with tempfile.TemporaryDirectory(prefix="sop-geo-002-ena-empty-verified-") as temporary:
    root = pathlib.Path(temporary)
    approved = {"srrs": ["SRR1", "SRR2"], "sha256": "recorded"}
    with mock.patch.object(metadata, "validate_approved", return_value=approved), \
         mock.patch.object(metadata, "parse_ena_source_facts", return_value=([{"srr": "SRR1"}], [])):
        controller = metadata.MetadataValidationController(preflight_runner=None, download_runner=None)
        assert controller.run(root, root / "validation") == metadata.STOPPED
    with (root / "validation/metadata_validation_summary.tsv").open(newline="") as handle:
        summary = next(csv.DictReader(handle, delimiter="\t"))
    with (root / "validation/metadata_resolution.tsv").open(newline="") as handle:
        resolution = {row["srr_accession"]: row for row in csv.DictReader(handle, delimiter="\t")}
    assert summary["reason_codes"] == "ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED"
    assert summary["preflight_exit_code"] == "NOT_STARTED"
    assert summary["download_authorized"] == "FALSE"
    assert resolution["SRR1"]["resolution_state"] == "SOURCE_FACTS_OBSERVED"
    assert resolution["SRR2"]["resolution_state"] == "MISSING"

print("v1.1 metadata controller route tests: PASS")
