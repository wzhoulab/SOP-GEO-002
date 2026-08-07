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
        mates = [row.get("mate", "").strip().upper() for row in rows]
        layout_complete = ((layouts == ["SINGLE"] and mates == ["SINGLE"])
                           or (layouts == ["PAIRED"] and sorted(mates) == ["R1", "R2"]
                               and len(mates) == len(set(mates))))
        complete = bool(srr) and layout_complete and all(
            row.get("basename") and row.get("remote_md5") and
            isinstance(row.get("expected_bytes"), int) and row["expected_bytes"] >= 0
            for row in rows
        )
        summaries.append({
            "srr_accession": srr,
            "observed_layouts": ";".join(layouts),
            "expected_mates": ";".join(mates),
            "expected_fastq_count": len(rows),
            "expected_bytes": sum(row.get("expected_bytes", 0) for row in rows),
            "expected_basenames": ";".join(row.get("basename", "") for row in rows),
            "remote_md5s": ";".join(row.get("remote_md5", "") for row in rows),
            "file_facts_complete": str(complete).upper(),
        })
    return summaries


def evaluate_delivery_branches(accession_manifest, summaries):
    """Evaluate cardinality-independent v0.1 delivery branches."""
    approved_rows = [row for row in accession_manifest if row.get("approval_state") == "APPROVED"]
    approved_srrs = [row.get("srr_accession", "") for row in approved_rows]
    global_reasons = []
    if not approved_rows:
        global_reasons.append("APPROVED_SET_EMPTY")
    if len(approved_srrs) != len(set(approved_srrs)):
        global_reasons.append("DUPLICATE_CANONICAL_APPROVED_SRR")
    if len({row.get("gse_accession", "") for row in approved_rows}) > 1:
        global_reasons.append("MULTIPLE_APPROVED_GSE_ACCESSIONS")
    if len(summaries) != len({row.get("srr_accession", "") for row in summaries}):
        global_reasons.append("DUPLICATE_RUN_FILE_SUMMARY")
    by_srr = {row.get("srr_accession", ""): row for row in summaries}
    if sorted(by_srr) != sorted(set(approved_srrs)):
        global_reasons.append("RUN_FILE_FACT_SET_MISMATCH")
    if any(row.get("file_facts_complete") != "TRUE" for row in summaries):
        global_reasons.append("INCOMPLETE_RUN_FILE_FACTS")

    grouped = defaultdict(list)
    for row in approved_rows:
        grouped[(row.get("gsm_accession", ""), row.get("srx_accession", ""))].append(row)
    branches = []
    for (gsm, srx), rows in sorted(grouped.items()):
        branch_reasons = []
        srrs = sorted(row.get("srr_accession", "") for row in rows)
        if any(row.get("identity_state", "CONFIRMED") != "CONFIRMED" for row in rows):
            branch_reasons.append("APPROVED_BRANCH_IDENTITY_NOT_CONFIRMED")
        if any(row.get("assay_eligibility", "ELIGIBLE") != "ELIGIBLE" for row in rows):
            branch_reasons.append("APPROVED_BRANCH_ASSAY_NOT_ELIGIBLE")
        branch_summaries = [by_srr[srr] for srr in sorted(set(srrs)) if srr in by_srr]
        all_reasons = sorted(set(global_reasons + branch_reasons))
        branches.append({
            "gse_accession": next((row.get("gse_accession", "") for row in rows), ""),
            "gsm_accession": gsm, "srx_accession": srx,
            "approved_srr_count": len(set(srrs)), "approved_srrs": ";".join(sorted(set(srrs))),
            "observed_layout": ";".join(sorted({row.get("observed_layouts", "") for row in branch_summaries})),
            "expected_fastq_count": sum(row.get("expected_fastq_count", 0) for row in branch_summaries),
            "expected_bytes": sum(row.get("expected_bytes", 0) for row in branch_summaries),
            "branch_validation_state": "PASS" if not all_reasons else "STOPPED_FOR_REVIEW",
            "reason_codes": ";".join(all_reasons),
        })
    reasons = sorted(set(global_reasons + [reason for branch in branches
                                          for reason in branch["reason_codes"].split(";") if reason]))
    return ("PASS" if not reasons else "STOPPED_FOR_REVIEW"), reasons, branches


def evaluate_phase_ii_branches(accession_manifest, summaries):
    """Evaluate every approved GSM→SRX branch plus bounded global policy."""
    approved_rows = [row for row in accession_manifest if row.get("approval_state") == "APPROVED"]
    approved_srrs = sorted(row.get("srr_accession", "") for row in approved_rows)
    global_reasons = []
    if not approved_rows:
        global_reasons.append("APPROVED_SET_EMPTY")
    if len(approved_srrs) != len(set(approved_srrs)):
        global_reasons.append("DUPLICATE_CANONICAL_APPROVED_SRR")
    if len(set(approved_srrs)) > 8:
        global_reasons.append("TOTAL_APPROVED_SRR_LIMIT_EXCEEDED")
    if len({row.get("gse_accession", "") for row in approved_rows}) > 1:
        global_reasons.append("MULTIPLE_APPROVED_GSE_ACCESSIONS")
    if len(summaries) != len({row.get("srr_accession", "") for row in summaries}):
        global_reasons.append("DUPLICATE_RUN_FILE_SUMMARY")
    by_srr = {row.get("srr_accession", ""): row for row in summaries}
    if sorted(by_srr) != sorted(set(approved_srrs)):
        global_reasons.append("RUN_FILE_FACT_SET_MISMATCH")
    layouts = {row.get("observed_layouts", "") for row in summaries}
    if len(layouts) != 1 or not layouts or next(iter(layouts), "") not in {"SINGLE", "PAIRED"}:
        global_reasons.append("MIXED_OR_UNSUPPORTED_LAYOUT_FOR_SLICE")
    else:
        layout = next(iter(layouts))
        expected_count = 1 if layout == "SINGLE" else 2
        if any(row.get("expected_fastq_count") != expected_count for row in summaries):
            global_reasons.append("SLICE_FASTQ_CARDINALITY_MISMATCH")
    if any(row.get("file_facts_complete") != "TRUE" for row in summaries):
        global_reasons.append("INCOMPLETE_RUN_FILE_FACTS")

    gsm_to_srx = defaultdict(set)
    srx_to_gsm = defaultdict(set)
    grouped = defaultdict(list)
    for row in approved_rows:
        gsm, srx = row.get("gsm_accession", ""), row.get("srx_accession", "")
        gsm_to_srx[gsm].add(srx); srx_to_gsm[srx].add(gsm); grouped[(gsm, srx)].append(row)
    if any(len(values) != 1 for values in gsm_to_srx.values()):
        global_reasons.append("APPROVED_GSM_MULTIPLE_SRX")
    if any(len(values) != 1 for values in srx_to_gsm.values()):
        global_reasons.append("APPROVED_SRX_MULTIPLE_GSM")
    if any(row.get("approval_state") != "APPROVED" and row.get("gsm_accession") for row in accession_manifest):
        global_reasons.append("NON_APPROVED_GSE_BRANCH_PRESENT")

    branches = []
    for (gsm, srx), rows in sorted(grouped.items()):
        branch_reasons = []
        srrs = sorted(row.get("srr_accession", "") for row in rows)
        if not 2 <= len(set(srrs)) <= 4:
            branch_reasons.append("BRANCH_SRR_CARDINALITY_OUT_OF_RANGE")
        if any(row.get("identity_state", "CONFIRMED") != "CONFIRMED" for row in rows):
            branch_reasons.append("APPROVED_BRANCH_IDENTITY_NOT_CONFIRMED")
        if any(row.get("assay_eligibility", "ELIGIBLE") != "ELIGIBLE" for row in rows):
            branch_reasons.append("APPROVED_BRANCH_ASSAY_NOT_ELIGIBLE")
        branch_summaries = [by_srr[srr] for srr in sorted(set(srrs)) if srr in by_srr]
        all_reasons = sorted(set(global_reasons + branch_reasons))
        branches.append({
            "gse_accession": next((row.get("gse_accession", "") for row in rows), ""),
            "gsm_accession": gsm, "srx_accession": srx,
            "approved_srr_count": len(set(srrs)), "approved_srrs": ";".join(sorted(set(srrs))),
            "observed_layout": ";".join(sorted({row.get("observed_layouts", "") for row in branch_summaries})),
            "expected_fastq_count": sum(row.get("expected_fastq_count", 0) for row in branch_summaries),
            "expected_bytes": sum(row.get("expected_bytes", 0) for row in branch_summaries),
            "branch_validation_state": "PASS" if not all_reasons else "STOPPED_FOR_REVIEW",
            "reason_codes": ";".join(all_reasons),
        })
    reasons = sorted(set(global_reasons + [reason for branch in branches
                                          for reason in branch["reason_codes"].split(";") if reason]))
    return ("PASS" if not reasons else "STOPPED_FOR_REVIEW"), reasons, branches


def evaluate_phase_ii_slice(accession_manifest, summaries):
    """Compatibility wrapper returning the branch-wise aggregate state."""
    state, reasons, _ = evaluate_phase_ii_branches(accession_manifest, summaries)
    return state, reasons
