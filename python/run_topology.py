"""Policy-neutral run/file facts plus the bounded Issue #5 selector."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from delivery_core import SCHEMA


COMPLETENESS_FIELDS = [
    "schema_version", "entity_level", "entity_accession", "parent_gse_accession", "parent_gsm_accession",
    "parent_srx_accession", "selected_denominator", "expected_artifact_count", "qualified_artifact_count",
    "complete_srr_count", "total_approved_srr_count", "availability_state", "availability_reason",
    "acquisition_result", "completeness", "publication_disposition", "reason_codes",
    "expected_artifact_hash", "calculation_utc",
]


def _utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _aggregate(states, not_evaluated=False):
    if not_evaluated:
        return "NOT_EVALUATED"
    states = list(states)
    if not states:
        return "NONE"
    if "UNRESOLVED" in states:
        return "UNRESOLVED"
    if all(state == "COMPLETE" for state in states):
        return "COMPLETE"
    if any(state in {"COMPLETE", "PARTIAL"} for state in states):
        return "PARTIAL"
    return "NONE"


def delivery_completeness_rows(gse_accession, manifest, expected_rows, file_rows, selected_gsms,
                               expected_hash="", acquisition_requested=True, publication_srrs=None,
                               calculation_utc=None):
    """Calculate one auditable GSM→SRX→SRR completeness hierarchy."""
    calculation_utc = calculation_utc or _utc()
    publication_srrs = set(publication_srrs or [])
    selected_gsms = sorted(set(selected_gsms))
    approved = [row for row in manifest if row.get("approval_state") == "APPROVED"]
    approved_by_srr = {row.get("srr_accession", ""): row for row in approved}
    expected_by_srr = defaultdict(list)
    for row in expected_rows:
        expected_by_srr[row.get("srr_accession", "")].append(row)
    files_by_srr = defaultdict(list)
    for row in file_rows:
        files_by_srr[row.get("srr", "")].append(row)
    rows = []
    srr_state = {}
    for srr in sorted(approved_by_srr):
        expected = expected_by_srr.get(srr, [])
        observed = [row for row in files_by_srr.get(srr, []) if row.get("object_role") == "EXPECTED_OBJECT"]
        qualified = [row for row in observed if row.get("state") == "DELIVERED"]
        layout = {row.get("library_layout", "") for row in expected}
        roles = sorted(row.get("mate", "") for row in expected)
        shape_ok = ((layout == {"SINGLE"} and roles == ["SINGLE"])
                    or (layout == {"PAIRED"} and roles == ["R1", "R2"]))
        if not acquisition_requested:
            state = "NOT_EVALUATED"
        elif not expected_hash or not expected:
            state = "UNRESOLVED"
        elif shape_ok and len(qualified) == len(expected) and all(row.get("state") == "DELIVERED" for row in expected):
            state = "COMPLETE"
        elif qualified:
            state = "PARTIAL"
        else:
            state = "NONE"
        srr_state[srr] = state
        identity = approved_by_srr[srr]
        reasons = sorted({reason for row in observed for reason in row.get("reasons", "").split(";") if reason})
        rows.append({"schema_version": SCHEMA, "entity_level": "SRR", "entity_accession": srr,
                     "parent_gse_accession": gse_accession, "parent_gsm_accession": identity.get("gsm_accession", ""),
                     "parent_srx_accession": identity.get("srx_accession", ""), "selected_denominator": "TRUE",
                     "expected_artifact_count": len(expected), "qualified_artifact_count": len(qualified),
                     "complete_srr_count": 1 if state == "COMPLETE" else 0, "total_approved_srr_count": 1,
                     "availability_state": identity.get("availability_state", ""), "availability_reason": identity.get("availability_reason", ""),
                     "acquisition_result": "NOT_REQUESTED" if not acquisition_requested else "OBSERVED",
                     "completeness": state, "publication_disposition": "PUBLISH" if srr in publication_srrs and state == "COMPLETE" else "WITHHOLD",
                     "reason_codes": ";".join(reasons), "expected_artifact_hash": expected_hash, "calculation_utc": calculation_utc})

    srx_keys = sorted({(row.get("gsm_accession", ""), row.get("srx_accession", "")) for row in approved})
    for gsm, srx in srx_keys:
        own = [srr for srr, row in approved_by_srr.items() if row.get("gsm_accession") == gsm and row.get("srx_accession") == srx]
        state = _aggregate([srr_state.get(srr, "UNRESOLVED") for srr in own], not_evaluated=not acquisition_requested)
        rows.append({"schema_version": SCHEMA, "entity_level": "SRX", "entity_accession": srx,
                     "parent_gse_accession": gse_accession, "parent_gsm_accession": gsm, "parent_srx_accession": "",
                     "selected_denominator": "TRUE", "expected_artifact_count": sum(len(expected_by_srr.get(srr, [])) for srr in own),
                     "qualified_artifact_count": sum(sum(row.get("state") == "DELIVERED" for row in files_by_srr.get(srr, [])) for srr in own),
                     "complete_srr_count": sum(srr_state.get(srr) == "COMPLETE" for srr in own),
                     "total_approved_srr_count": len(own), "availability_state": "", "availability_reason": "",
                     "acquisition_result": "NOT_REQUESTED" if not acquisition_requested else "OBSERVED",
                     "completeness": state, "publication_disposition": "PUBLISH" if any(srr in publication_srrs for srr in own) else "WITHHOLD",
                     "reason_codes": "", "expected_artifact_hash": expected_hash, "calculation_utc": calculation_utc})

    gsm_states = {}
    for gsm in selected_gsms:
        own_srrs = [srr for srr, row in approved_by_srr.items() if row.get("gsm_accession") == gsm]
        identity_rows = [row for row in manifest if row.get("gsm_accession") == gsm]
        if not acquisition_requested:
            state = "NOT_EVALUATED"
        elif not own_srrs:
            availability = {row.get("availability_state", "") for row in identity_rows}
            state = "NONE" if "NOT_AVAILABLE" in availability or "NO_PUBLIC_SRR_OBSERVED" in availability else "UNRESOLVED"
        else:
            state = _aggregate([srr_state.get(srr, "UNRESOLVED") for srr in own_srrs])
        gsm_states[gsm] = state
        rows.append({"schema_version": SCHEMA, "entity_level": "GSM", "entity_accession": gsm,
                     "parent_gse_accession": gse_accession, "parent_gsm_accession": "", "parent_srx_accession": "",
                     "selected_denominator": "TRUE", "expected_artifact_count": sum(len(expected_by_srr.get(srr, [])) for srr in own_srrs),
                     "qualified_artifact_count": sum(sum(row.get("state") == "DELIVERED" for row in files_by_srr.get(srr, [])) for srr in own_srrs),
                     "complete_srr_count": sum(srr_state.get(srr) == "COMPLETE" for srr in own_srrs),
                     "total_approved_srr_count": len(own_srrs), "availability_state": "", "availability_reason": "",
                     "acquisition_result": "NOT_REQUESTED" if not acquisition_requested else "OBSERVED",
                     "completeness": state, "publication_disposition": "PUBLISH" if any(srr in publication_srrs for srr in own_srrs) else "WITHHOLD",
                     "reason_codes": "", "expected_artifact_hash": expected_hash, "calculation_utc": calculation_utc})

    gse_state = _aggregate([gsm_states[gsm] for gsm in selected_gsms], not_evaluated=not acquisition_requested)
    rows.append({"schema_version": SCHEMA, "entity_level": "GSE", "entity_accession": gse_accession,
                 "parent_gse_accession": "", "parent_gsm_accession": "", "parent_srx_accession": "",
                 "selected_denominator": "TRUE", "expected_artifact_count": len(expected_rows),
                 "qualified_artifact_count": sum(row.get("state") == "DELIVERED" for row in file_rows if row.get("object_role") == "EXPECTED_OBJECT"),
                 "complete_srr_count": sum(value == "COMPLETE" for value in srr_state.values()),
                 "total_approved_srr_count": len(approved), "availability_state": "", "availability_reason": "",
                 "acquisition_result": "NOT_REQUESTED" if not acquisition_requested else "OBSERVED",
                 "completeness": gse_state, "publication_disposition": "PUBLISH" if publication_srrs else "WITHHOLD",
                 "reason_codes": "", "expected_artifact_hash": expected_hash, "calculation_utc": calculation_utc})
    order = {"GSE": 0, "GSM": 1, "SRX": 2, "SRR": 3}
    return sorted(rows, key=lambda row: (order[row["entity_level"]], row["entity_accession"], row["parent_gsm_accession"], row["parent_srx_accession"]))


def write_delivery_completeness(path, rows):
    import csv
    import pathlib
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, COMPLETENESS_FIELDS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)
    temporary.replace(path)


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
    """Evaluate cardinality-independent delivery branches."""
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
