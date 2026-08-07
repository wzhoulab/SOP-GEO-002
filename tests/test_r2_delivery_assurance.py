#!/usr/bin/env python3

import csv
import gzip
import hashlib
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import deliver
from delivery_core import GateError, expected_file_facts, parse_resolved_sets, reconcile_files
from run_topology import evaluate_delivery_branches, summarize_run_file_facts


def write_table(path, fields, rows, delimiter="\t"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter=delimiter, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def expect_failure(function, reason=None):
    try:
        function()
        raise AssertionError("invalid evidence was accepted")
    except (GateError, deliver.TechnicalFailure) as error:
        if reason:
            assert reason in getattr(error, "reasons", [str(error)])


def trace_row(**updates):
    row = {"task_id":"1", "hash":"aa/bb", "native_id":"123", "name":"TASK (SRR1)",
           "status":"COMPLETED", "exit":"0", "attempt":"1"}
    row.update(updates)
    return row


# NB-2: only explicit fresh executable facts pass; the operator exception is
# positively classified by the native_id/exit pair rather than by omission.
with tempfile.TemporaryDirectory() as temporary:
    trace = pathlib.Path(temporary) / "trace.tsv"
    fields = ["task_id", "hash", "native_id", "name", "status", "exit", "attempt"]
    operator = trace_row(task_id="2", hash="cc/dd", native_id="-", name="OPERATOR", exit="-")
    write_table(trace, fields, [trace_row(), operator])
    assert len(deliver.validate_zero_retry_trace(trace)) == 2
    for mutation in (
        {"attempt":""}, {"attempt":"bad"}, {"attempt":"2"}, {"status":"FAILED"},
        {"status":"CACHED"}, {"exit":""}, {"exit":"-"}, {"exit":"NA"}, {"exit":"1"},
        {"native_id":"-", "exit":""},
    ):
        write_table(trace, fields, [trace_row(**mutation)])
        expect_failure(lambda: deliver.validate_zero_retry_trace(trace))
    log = pathlib.Path(temporary) / ".nextflow.log"
    log.write_text("WorkflowStats[retriesCount=0]\n", encoding="utf-8")
    assert deliver.validate_retries_count(log) == 0
    for text in ("WorkflowStats[retriesCount=1]\n", "retriesCount=1 retriesCount=0\n", "retriesCount=NA retriesCount=0\n"):
        log.write_text(text, encoding="utf-8")
        expect_failure(lambda: deliver.validate_retries_count(log), "FETCHNGS_TASK_RETRY_OBSERVED")


def runinfo_root(root, artifact_rows):
    sample_rows = [
        {"run_accession":"SRR1", "experiment_accession":"SRX1"},
        {"run_accession":"SRR2", "experiment_accession":"SRX1"},
    ]
    for relative in ("samplesheet/samplesheet.csv", "samplesheet/id_mappings.csv"):
        write_table(root / relative, list(sample_rows[0]), sample_rows, delimiter=",")
    for name, rows in artifact_rows.items():
        write_table(root / "metadata" / name, list(sample_rows[0]), rows)


# NB-3: a sibling artifact cannot repair another artifact's missing row even
# when their aggregate union equals the approved set. Complete overlap passes.
with tempfile.TemporaryDirectory() as temporary:
    root = pathlib.Path(temporary)
    incomplete = root / "incomplete"
    runinfo_root(incomplete, {
        "SRR1.runinfo_ftp.tsv":[{"run_accession":"SRR1", "experiment_accession":"SRX1"}],
        "SRR2.runinfo_ftp.tsv":[{"run_accession":"SRR2", "experiment_accession":"SRX1"}],
    })
    expect_failure(lambda: parse_resolved_sets(incomplete))
    overlap = root / "overlap"
    complete = [
        {"run_accession":"SRR1", "experiment_accession":"SRX1"},
        {"run_accession":"SRR2", "experiment_accession":"SRX1"},
    ]
    runinfo_root(overlap, {"SRR1.runinfo_ftp.tsv":complete, "SRR2.runinfo_ftp.tsv":list(reversed(complete))})
    resolved, observed = parse_resolved_sets(overlap)
    assert resolved == ["SRR1", "SRR2"]
    assert observed["metadata/*.runinfo_ftp.tsv"] == resolved


def gzip_payload(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as handle:
        handle.write(payload)
    return path.read_bytes()


def make_delivery(root, layouts):
    fastq = root / "fastq"
    sheet_rows = []
    for number, layout in enumerate(layouts, 1):
        srr, srx = f"SRR{number}", "SRX1"
        suffixes = ("",) if layout == "SINGLE" else ("_1", "_2")
        blobs = []
        for index, suffix in enumerate(suffixes, 1):
            local = f"{srx}_{srr}{suffix}.fastq.gz"
            blobs.append((local, gzip_payload(fastq / local, f"{srr}:{index}\n".encode())))
        remote = [f"ftp://host/{srr}{suffix}.fastq.gz" for suffix in suffixes]
        sheet_rows.append({
            "run_accession":srr, "experiment_accession":srx, "library_layout":layout,
            "fastq_ftp":";".join(remote),
            "fastq_md5":";".join(hashlib.md5(blob).hexdigest() for _, blob in blobs),
            "fastq_bytes":";".join(str(len(blob)) for _, blob in blobs),
            "fastq_1":blobs[0][0], "fastq_2":blobs[1][0] if layout == "PAIRED" else "",
        })
    samplesheet = root / "samplesheet.csv"
    write_table(samplesheet, list(sheet_rows[0]), sheet_rows, delimiter=",")
    return fastq, expected_file_facts(samplesheet)


def manifest_for(srrs):
    return [{"gse_accession":"GSE1", "gsm_accession":"GSM1", "srx_accession":"SRX1",
             "srr_accession":srr, "assay_eligibility":"ELIGIBLE",
             "identity_state":"CONFIRMED", "approval_state":"APPROVED"} for srr in srrs]


with tempfile.TemporaryDirectory() as temporary:
    root = pathlib.Path(temporary)

    # PE happy path: explicit R1/R2, independent integrity, and branch counts.
    pe_fastq, pe_facts = make_delivery(root / "paired", ["PAIRED"])
    assert [row["mate"] for row in pe_facts] == ["R1", "R2"]
    pe_rows, pe_delivered, pe_state = reconcile_files(["SRR1"], pe_facts, pe_fastq)
    assert pe_state == "SUCCESS" and pe_delivered == ["SRR1"] and len(pe_rows) == 2
    pe_summary = summarize_run_file_facts(pe_facts)
    assert pe_summary[0]["expected_fastq_count"] == 2 and pe_summary[0]["file_facts_complete"] == "TRUE"
    state, reasons, branches = evaluate_delivery_branches(manifest_for(["SRR1"]), pe_summary)
    assert state == "PASS" and not reasons and branches[0]["expected_fastq_count"] == 2
    delivery_branch = deliver.branch_delivery_rows({"manifest":manifest_for(["SRR1"]), "summary":{"gse_accession":"GSE1"}}, pe_rows)[0]
    assert delivery_branch["branch_delivery_state"] == "PASS"
    assert delivery_branch["delivered_srr_count"] == 1 and delivery_branch["delivered_fastq_count"] == 2

    # Missing mate, duplicate mate, and an unexpected biological FASTQ all fail.
    r2 = pe_fastq / pe_facts[1]["basename"]
    saved_r2 = r2.read_bytes(); r2.unlink()
    missing_rows, missing_delivered, missing_state = reconcile_files(["SRR1"], pe_facts, pe_fastq)
    assert missing_state != "SUCCESS" and missing_delivered == []
    assert any(row.get("mate") == "R2" and row["state"] == "MISSING" for row in missing_rows)
    r2.write_bytes(saved_r2)

    duplicate = root / "duplicate"
    for directory in ("a", "b"):
        target = duplicate / directory / pe_facts[0]["basename"]
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes((pe_fastq / pe_facts[0]["basename"]).read_bytes())
    target = duplicate / pe_facts[1]["basename"]; target.write_bytes(r2.read_bytes())
    duplicate_rows, duplicate_delivered, duplicate_state = reconcile_files(["SRR1"], pe_facts, duplicate)
    assert duplicate_state != "SUCCESS" and duplicate_delivered == []
    assert len([row for row in duplicate_rows if row.get("object_role") == "NEGATIVE_OBJECT"]) == 2

    extra = pe_fastq / "ALT_SRR1_3.fastq.gz"; extra.write_bytes(saved_r2)
    extra_rows, extra_delivered, extra_state = reconcile_files(["SRR1"], pe_facts, pe_fastq)
    assert extra_state != "SUCCESS" and extra_delivered == []
    assert any(row.get("object_role") == "NEGATIVE_OBJECT" for row in extra_rows)
    extra.unlink()

    # Wrong mate association and independent MD5/bytes/gzip faults fail closed.
    r1 = pe_fastq / pe_facts[0]["basename"]
    first, second = r1.read_bytes(), r2.read_bytes(); r1.write_bytes(second); r2.write_bytes(first)
    wrong_rows, wrong_delivered, _ = reconcile_files(["SRR1"], pe_facts, pe_fastq)
    assert wrong_delivered == [] and all("MD5_MISMATCH" in row["reasons"] for row in wrong_rows)
    r1.write_bytes(first); r2.write_bytes(second)
    for mutation, reason in (({"remote_md5":"0" * 32}, "MD5_MISMATCH"), ({"expected_bytes":999}, "BYTE_SIZE_MISMATCH")):
        changed = [dict(row) for row in pe_facts]; changed[0].update(mutation)
        assert reason in reconcile_files(["SRR1"], changed, pe_fastq)[0][0]["reasons"]
    r1.write_bytes(b"not gzip")
    assert "GZIP_INTEGRITY_FAILURE" in reconcile_files(["SRR1"], pe_facts, pe_fastq)[0][0]["reasons"]
    r1.write_bytes(first)

    # Mixed layout and 3+ SRR accounting are cardinality-independent.
    mixed_fastq, mixed_facts = make_delivery(root / "mixed", ["SINGLE", "PAIRED", "PAIRED"])
    approved = ["SRR1", "SRR2", "SRR3"]
    mixed_rows, mixed_delivered, mixed_state = reconcile_files(approved, mixed_facts, mixed_fastq)
    assert mixed_state == "SUCCESS" and mixed_delivered == approved and len(mixed_rows) == 5
    summaries = summarize_run_file_facts(mixed_facts)
    state, reasons, branches = evaluate_delivery_branches(manifest_for(approved), summaries)
    assert state == "PASS" and not reasons and branches[0]["expected_fastq_count"] == 5
    accounting = deliver.branch_delivery_rows({"manifest":manifest_for(approved), "summary":{"gse_accession":"GSE1"}}, mixed_rows)[0]
    assert accounting["approved_srr_count"] == 3 and accounting["delivered_srr_count"] == 3
    assert accounting["expected_fastq_count"] == accounting["delivered_fastq_count"] == 5

    # One incomplete approved SRR prevents complete branch/project success.
    (mixed_fastq / next(row["basename"] for row in mixed_facts if row["srr"] == "SRR3" and row["mate"] == "R2")).unlink()
    partial_rows, partial_delivered, partial_state = reconcile_files(approved, mixed_facts, mixed_fastq)
    assert partial_state != "SUCCESS" and partial_delivered == ["SRR1", "SRR2"]
    partial_branch = deliver.branch_delivery_rows({"manifest":manifest_for(approved), "summary":{"gse_accession":"GSE1"}}, partial_rows)[0]
    assert partial_branch["branch_delivery_state"] == "FAIL" and partial_branch["delivered_srr_count"] == 2

print("PASS: R2 trace, runinfo artifact, PE mate, mixed-layout, and cardinality assurance")
