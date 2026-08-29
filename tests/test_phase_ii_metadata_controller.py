#!/usr/bin/env python3
"""Focused v1.1 metadata-route controller tests."""

from __future__ import annotations

import csv
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import deliver
import validate_phase_ii_metadata as metadata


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

print("v1.1 metadata controller route tests: PASS")
