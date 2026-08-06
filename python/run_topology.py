"""Policy-neutral run/file facts plus the bounded Issue #5 selector."""

from __future__ import annotations

from collections import defaultdict


def summarize_run_file_facts(facts):
    """Summarize observed file facts per SRR without imposing slice policy."""
    grouped = defaultdict(list)
    for fact in facts:
        grouped[fact.get("srr", "")].append(fact)
    summaries = []
    for srr in sorted(grouped):
        rows = sorted(grouped[srr], key=lambda row: row.get("basename", ""))
        layouts = sorted({row.get("library_layout", "").strip().upper() for row in rows if row.get("library_layout", "").strip()})
        complete = bool(srr) and all(
            row.get("basename") and row.get("remote_md5") and
            isinstance(row.get("expected_bytes"), int) and row["expected_bytes"] >= 0
            for row in rows
        )
        summaries.append({
            "srr_accession": srr,
            "observed_layouts": ";".join(layouts),
            "expected_fastq_count": len(rows),
            "expected_bytes": sum(row.get("expected_bytes", 0) for row in rows),
            "expected_basenames": ";".join(row.get("basename", "") for row in rows),
            "remote_md5s": ";".join(row.get("remote_md5", "") for row in rows),
            "file_facts_complete": str(complete).upper(),
        })
    return summaries


def evaluate_phase_ii_slice(accession_manifest, summaries):
    """Evaluate the bounded one-GSM/one-SRX/2–4-SRR validation slice."""
    approved_rows = [row for row in accession_manifest if row.get("approval_state") == "APPROVED"]
    approved_srrs = sorted(row.get("srr_accession", "") for row in approved_rows)
    reasons = []
    if len(approved_srrs) != len(set(approved_srrs)):
        reasons.append("DUPLICATE_CANONICAL_APPROVED_SRR")
    if len({row.get("gsm_accession", "") for row in approved_rows}) != 1:
        reasons.append("OUTSIDE_SLICE_GSM_CARDINALITY")
    if len({row.get("srx_accession", "") for row in approved_rows}) != 1:
        reasons.append("OUTSIDE_SLICE_SRX_CARDINALITY")
    if not 2 <= len(set(approved_srrs)) <= 4:
        reasons.append("OUTSIDE_SLICE_SRR_CARDINALITY")
    by_srr = {row["srr_accession"]: row for row in summaries}
    if sorted(by_srr) != sorted(set(approved_srrs)):
        reasons.append("RUN_FILE_FACT_SET_MISMATCH")
    layouts = {row.get("observed_layouts", "") for row in summaries}
    if len(layouts) != 1 or not layouts or next(iter(layouts), "") not in {"SINGLE", "PAIRED"}:
        reasons.append("MIXED_OR_UNSUPPORTED_LAYOUT_FOR_SLICE")
    else:
        layout = next(iter(layouts))
        expected_count = 1 if layout == "SINGLE" else 2
        if any(row.get("expected_fastq_count") != expected_count for row in summaries):
            reasons.append("SLICE_FASTQ_CARDINALITY_MISMATCH")
    if any(row.get("file_facts_complete") != "TRUE" for row in summaries):
        reasons.append("INCOMPLETE_RUN_FILE_FACTS")
    return ("PASS" if not reasons else "STOPPED_FOR_REVIEW"), sorted(set(reasons))
