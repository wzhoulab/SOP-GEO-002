#!/usr/bin/env python3
"""Deterministic GEO-002 user summary projected from controller TSV facts."""

from __future__ import annotations

import argparse
import csv
import pathlib
from collections import Counter

from brs_handoff import handoff_facts

SCHEMA = "0.5.0-dev"


def product_version():
    """Read the product version from the repository's single VERSION source."""
    return (pathlib.Path(__file__).resolve().parents[1] / "VERSION").read_text(encoding="utf-8").strip()


PRODUCT_VERSION = product_version()
ELIGIBILITY_STATES = ("ELIGIBLE", "NOT_ELIGIBLE", "REVIEW_REQUIRED")
# Compact field guide for the delivery README; the full guide and examples live
# in docs/brs_handoff.md.  Keep names aligned with brs_handoff.HANDOFF_FIELDS.
HANDOFF_COLUMNS = (
    ("unit_id", "unique complete physical unit in this delivery"),
    ("sample_id", "the actual GSM for GEO data"),
    ("source_experiment", "the explicitly linked SRX/ERX/DRX"),
    ("source_run", "the actual SRR/ERR/DRR origin(s)"),
    ("organism", "declared organism of the unit's library"),
    ("organism_context", "RESOLVED/CONFLICT/MIXED_UNRESOLVED/MISSING"),
    ("assay", "declared library strategy, e.g. RNA-Seq"),
    ("library_selection", "declared library selection"),
    ("layout", "SE or PE"),
    ("fastq_1", "single/left FASTQ path relative to the handoff file"),
    ("fastq_2", "right FASTQ path for PE; empty for SE"),
)
SUMMARY_FIELDS = [
    "schema_version", "gse_accession", "sop_version", "run_identifier", "run_mode",
    "total_gsm_count", "eligible_gsm_count", "not_eligible_gsm_count", "review_required_gsm_count",
    "excluded_or_unresolved_objects", "final_eligible_gsm_count", "selected_gsm_count", "selected_srx_count", "selected_srr_count", "selection_mode", "selection_utc", "approved_gsm_count", "approved_srx_count", "approved_srr_count",
    "layout_summary", "expected_fastq_count", "delivered_srr_count", "delivered_fastq_count",
    "identity_reconciliation_state", "authorization_state", "download_authorized", "file_integrity_state", "delivery_reconciliation_state", "publication_state",
    "top_level_result", "primary_reason_code", "reason_codes", "affected_objects", "partial_delivery_state",
    "delivery_completeness", "expected_artifact_hash", "complete_selected_gsm_count",
    "partial_selected_gsm_count", "none_selected_gsm_count", "unresolved_selected_gsm_count",
    "published_complete_srr_count", "withheld_srr_count", "analysis_fastq_ready",
    "producer_readiness_profile", "selected_brs_ready_count", "selected_brs_not_ready_count",
    "producer_readiness_reason_codes", "producer_readiness_umi_limited_count",
    "final_data_ready", "formal_project_published", "formal_project_location",
    "archive_change_class", "acquisition_action", "previous_snapshot_id", "snapshot_id", "snapshot_comparison_id",
    "brs_handoff_path", "brs_handoff_unit_count", "brs_handoff_fastq_count",
]


def read_tsv(path):
    path = pathlib.Path(path)
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def one_row(path):
    rows = read_tsv(path)
    if len(rows) != 1:
        raise ValueError(f"expected exactly one row: {path}")
    return rows[0]


def integer(value, field):
    try:
        return int(value or 0)
    except (TypeError, ValueError) as error:
        raise ValueError(f"invalid integer controller fact {field}={value!r}") from error


def split_codes(value):
    return [item for item in str(value or "").split(";") if item]


def sample_facts(identity_root, declared):
    rows = read_tsv(pathlib.Path(identity_root) / "sample_metadata.tsv")
    if not rows:
        return [], declared
    states = {state: 0 for state in ELIGIBILITY_STATES}
    seen = set()
    for row in rows:
        gsm = row.get("gsm_accession", "")
        state = row.get("eligibility_state", "")
        if not gsm or gsm in seen or state not in states:
            raise ValueError("sample metadata has invalid or duplicate GSM eligibility facts")
        seen.add(gsm)
        states[state] += 1
    observed = {
        "total": len(rows), "eligible": states["ELIGIBLE"],
        "excluded": states["NOT_ELIGIBLE"], "review": states["REVIEW_REQUIRED"],
    }
    nodes = read_tsv(pathlib.Path(identity_root) / "identity_nodes.tsv")
    final_by_gsm = {row.get("accession", ""): row for row in nodes if row.get("object_type") == "GSM"}
    for row in rows:
        final = final_by_gsm.get(row.get("gsm_accession", ""))
        if final and final.get("eligibility_state"):
            row["eligibility_state"] = final["eligibility_state"]
            row["eligibility_reason_code"] = (final.get("reason_code", "").split(";", 1)[0])
            row["eligibility_explanation"] = final.get("reason_code", "")
    observed = {"total": len(rows), "eligible": sum(row.get("eligibility_state") == "ELIGIBLE" for row in rows), "excluded": sum(row.get("eligibility_state") == "NOT_ELIGIBLE" for row in rows), "review": sum(row.get("eligibility_state") == "REVIEW_REQUIRED" for row in rows)}
    for key, value in declared.items():
        if key == "total" and value is not None and observed[key] != value:
            raise ValueError(f"sample eligibility count disagrees with controller fact: {key}")
    return rows, observed


def eligibility_objects(rows):
    objects = []
    for row in rows:
        state = row.get("eligibility_state", "")
        if state == "ELIGIBLE":
            continue
        code = row.get("eligibility_reason_code", "")
        if not code:
            raise ValueError(f"excluded or unresolved GSM lacks machine-readable reason: {row.get('gsm_accession', '')}")
        explanation = row.get("eligibility_explanation", "")
        objects.append({"gsm": row.get("gsm_accession", ""), "state": state, "code": code, "explanation": explanation})
    return sorted(objects, key=lambda item: item["gsm"])


def approved_population(rows):
    approved = [row for row in rows if row.get("approval_state") == "APPROVED"]
    return (
        sorted({row.get("gsm_accession", "") for row in approved if row.get("gsm_accession")}),
        sorted({row.get("srx_accession", "") for row in approved if row.get("srx_accession")}),
        sorted({row.get("srr_accession", "") for row in approved if row.get("srr_accession")}),
        approved,
    )


def layout_facts(approved_rows):
    counts = {"SINGLE": 0, "PAIRED": 0, "UNKNOWN": 0}
    for row in approved_rows:
        layout = row.get("library_layout", "").strip().upper()
        counts[layout if layout in {"SINGLE", "PAIRED"} else "UNKNOWN"] += 1
    summary = ";".join(f"{layout}={counts[layout]}" for layout in ("SINGLE", "PAIRED", "UNKNOWN") if counts[layout])
    expected = "" if counts["UNKNOWN"] else counts["SINGLE"] + 2 * counts["PAIRED"]
    return summary, expected


def readiness_facts(root):
    """Read the canonical sample readiness projection without recomputing it."""
    path = pathlib.Path(root) / "09_manifest" / "sample_readiness.tsv"
    if not path.is_file():
        return {"profile": "", "yes": 0, "no": 0, "reasons": "", "umi_limited": 0}
    rows = read_tsv(path)
    if len({row.get("gsm_accession", "") for row in rows}) != len(rows):
        raise ValueError("sample readiness contains duplicate GSM rows")
    if any(row.get("brs_ready") not in {"YES", "NO"} for row in rows):
        raise ValueError("sample readiness contains an invalid BRS_READY value")
    profiles = {row.get("readiness_profile", "") for row in rows}
    if len(profiles) > 1:
        raise ValueError("sample readiness contains multiple profiles")
    counts = Counter(code for row in rows for code in row.get("reason_codes", "").split(";") if code and code != "NONE")
    umi_limited = sum(row.get("molecular_umi_context_status", "") in {"PRESENT_UNRESOLVED", "CONFLICT"} for row in rows)
    return {
        "profile": next(iter(profiles), ""),
        "yes": sum(row.get("brs_ready") == "YES" for row in rows),
        "no": sum(row.get("brs_ready") == "NO" for row in rows),
        "reasons": ";".join(f"{code}={counts[code]}" for code in sorted(counts)),
        "umi_limited": umi_limited,
    }


def render_readme(summary, objects):
    lines = [
        f"# {summary['gse_accession']} SOP-GEO-002 Run Summary", "",
        "## Run identity", "",
        f"- SOP version: {summary['sop_version']}",
        f"- Run identity: {summary['run_identifier']}",
        f"- Run mode: {summary['run_mode']}", "",
        f"- Routine command: `SOP-GEO-002 {summary['gse_accession']}`", "",
        "## Methods", "",
        f"SOP-GEO-002 evaluated {summary['gse_accession']} with {summary['selected_gsm_count']} selected GSM(s) under the recorded GSM selection authority.",
        f"Source identity reconciliation froze {summary['approved_srr_count']} approved SRR(s) for the supported public direct FASTQ route.",
        f"Expected-artifact and delivery records report {summary['expected_fastq_count'] or 'an unknown number of'} expected FASTQ object(s) and delivery completeness {summary['delivery_completeness']}.", "",
        "## Archive lifecycle", "",
        f"- Change class: {summary['archive_change_class'] or 'not evaluated'}",
        f"- Acquisition action: {summary['acquisition_action'] or 'not evaluated'}",
        f"- Previous snapshot: {summary['previous_snapshot_id'] or 'none'}",
        f"- Snapshot identity: {summary['snapshot_id'] or 'none'}",
        f"- Comparison: {summary['snapshot_comparison_id'] or 'none'}", "",
        "## Sample eligibility", "",
        f"- Total GSM: {summary['total_gsm_count']}",
        f"- ELIGIBLE: {summary['eligible_gsm_count']}",
        f"- NOT_ELIGIBLE: {summary['not_eligible_gsm_count']}",
        f"- REVIEW_REQUIRED: {summary['review_required_gsm_count']}",
    ]
    if objects:
        lines.extend(["", "Excluded or unresolved GSMs:", ""])
        for item in objects:
            explanation = f" — {item['explanation']}" if item["explanation"] else ""
            lines.append(f"- {item['gsm']}: {item['state']} ({item['code']}){explanation}")
    lines.extend([
        "", "A `NOT_ELIGIBLE` GSM is excluded before approval and is not a partial delivery.", "",
        "## Expected scientific and delivery population", "",
        f"- Final ELIGIBLE GSM: {summary['final_eligible_gsm_count']}",
        f"- Selected GSM: {summary['selected_gsm_count']} ({summary['selection_mode'] or 'none'})",
        f"- Selected SRX: {summary['selected_srx_count']}",
        f"- Selected SRR: {summary['selected_srr_count']}",
        f"- Approved GSM: {summary['approved_gsm_count']}",
        f"- Approved SRX: {summary['approved_srx_count']}",
        f"- Approved SRR: {summary['approved_srr_count']}",
        f"- Layout summary: {summary['layout_summary'] or 'not yet resolved'}",
        f"- Expected FASTQ: {summary['expected_fastq_count'] or 'not yet known'}", "",
        "## Actual delivery", "",
        f"- Delivered SRR / expected SRR: {summary['delivered_srr_count']} / {summary['approved_srr_count']}",
        f"- Delivered FASTQ / expected FASTQ: {summary['delivered_fastq_count']} / {summary['expected_fastq_count'] or 'not yet known'}", "",
        f"- Delivery completeness: {summary['delivery_completeness']}",
        f"- Analysis FASTQ ready: {summary['analysis_fastq_ready']}", "",
        "## Producer-side downstream readiness", "",
        f"- Readiness profile: {summary['producer_readiness_profile'] or 'not evaluated'}",
        f"- BRS_READY YES: {summary['selected_brs_ready_count']}",
        f"- BRS_READY NO: {summary['selected_brs_not_ready_count']}",
        f"- Readiness reasons: {summary['producer_readiness_reason_codes'] or 'none'}",
        "- BRS_READY is a GEO-002 producer-side conclusion, not formal SOP-BRS intake acceptance.",
        f"- Molecular UMI limitations (presence without a resolved structure or conflicting sources): {summary['producer_readiness_umi_limited_count']}. These do not block start-up and BRS verifies them on the actual FASTQs.",
        "",
        "## BRS-001 handoff", "",
    ])
    handoff_path = summary["brs_handoff_path"]
    if handoff_path:
        lines.extend([
            f"- Handoff table: {handoff_path} (paths are relative to that file's directory)",
            f"- Runnable units: {summary['brs_handoff_unit_count']}",
            f"- Delivered FASTQ objects referenced: {summary['brs_handoff_fastq_count']}",
            "- Each row is one complete physical sequencing unit (SE: one FASTQ; PE: one corresponding R1/R2 pair), not automatically one GSM or one SRR.",
            "- Columns: " + "; ".join(f"{name} ({meaning})" for name, meaning in HANDOFF_COLUMNS),
            "- What BRS can do next: read the handoff table, then choose the analysis reference, processing and parameters, checking pairing, read lengths, adapters, strandedness and quality on the delivered FASTQs.",
        ])
    else:
        lines.append("- No runnable handoff was published because this delivery has no complete delivered short-read unit.")
    lines.extend([
        "- Withheld or incomplete selected scope, and its reasons, remain in 09_manifest/delivery_completeness.tsv, 09_manifest/sample_readiness.tsv and the sections above; a missing or partial unit is never a runnable row.",
        "",
        "## Control states", "",
        f"- Identity reconciliation: {summary['identity_reconciliation_state']}",
        f"- Read authorization: {summary['authorization_state']} (download authorized: {summary['download_authorized']})",
        f"- File integrity: {summary['file_integrity_state']}",
        f"- Delivery reconciliation: {summary['delivery_reconciliation_state']}",
        f"- Publication: {summary['publication_state']}", "",
        "## Final conclusion", "",
        f"- Final data ready: {summary['final_data_ready']}",
        f"- Top-level result: {summary['top_level_result']}",
        f"- Primary reason: {summary['primary_reason_code'] or 'none'}",
        f"- Formal project published: {summary['formal_project_published']}",
    ])
    if summary["formal_project_location"]:
        lines.append(f"- Formal project location: {summary['formal_project_location']}")
    lines.extend(["", "Metadata PASS alone is not delivery SUCCESS. Technical integrity checks are not biological or downstream-analysis QC.", ""])
    return "\n".join(lines)


def build_summary(root, identity_root=None):
    root = pathlib.Path(root).resolve()
    workflow_path = root / "09_manifest" / "workflow_manifest.tsv"
    identity_root = pathlib.Path(identity_root).resolve() if identity_root else (root / "01_metadata" if workflow_path.is_file() else root)

    if workflow_path.is_file():
        controller = one_row(workflow_path)
        mode = controller.get("run_mode", "AUTHORIZED_DELIVERY")
        identity_summary = one_row(identity_root / "identity_summary.tsv")
        manifest = read_tsv(root / "09_manifest" / "accession_manifest.tsv")
        declared = {
            "total": integer(identity_summary.get("gsm_count"), "gsm_count"),
            "eligible": integer(identity_summary.get("eligible_count"), "eligible_count"),
            "excluded": integer(identity_summary.get("excluded_count"), "excluded_count"),
            "review": integer(identity_summary.get("review_count"), "review_count"),
        }
        selected_counts = {key: integer(identity_summary.get(key), key) for key in ("final_eligible_gsm_count", "selected_gsm_count", "selected_srx_count", "selected_srr_count")}
        selection_mode = identity_summary.get("selection_mode", "")
        selection_utc = identity_summary.get("selection_utc", "")
        top = controller.get("top_level_result", "FAILURE")
        reasons = split_codes(controller.get("reason_codes"))
        run_identifier = controller.get("run_identifier", root.name)
        identity_state = "PASS" if controller.get("identity_state") == "SUCCESS" else controller.get("identity_state", "NOT_RUN")
        authorization_state = controller.get("authorization_state", "NOT_STARTED")
        download_authorized = controller.get("download_authorized", "FALSE")
        delivery_state = controller.get("reconciliation_state", "NOT_RUN")
        publication_state = controller.get("publication_state", "NOT_RUN")
        expected_fastq = integer(controller.get("expected_file_count"), "expected_file_count")
        delivered_srr = integer(controller.get("delivered_srr_count"), "delivered_srr_count")
        delivered_fastq = integer(controller.get("delivered_file_count"), "delivered_file_count")
        checksum_states = {row.get("checksum_verification_state", "") for row in manifest if row.get("approval_state") == "APPROVED"}
        if "FAIL" in checksum_states:
            integrity_state = "FAILURE"
        elif expected_fastq and delivered_fastq == expected_fastq and checksum_states == {"PASS"}:
            integrity_state = "PASS"
        else:
            integrity_state = "NOT_RUN"
    elif (root / "identity_summary.tsv").is_file():
        mode = "METADATA_ONLY"
        controller = one_row(root / "identity_summary.tsv")
        manifest = read_tsv(root / "accession_manifest.tsv")
        declared = {
            "total": integer(controller.get("gsm_count"), "gsm_count"),
            "eligible": integer(controller.get("eligible_count"), "eligible_count"),
            "excluded": integer(controller.get("excluded_count"), "excluded_count"),
            "review": integer(controller.get("review_count"), "review_count"),
        }
        selected_counts = {key: integer(controller.get(key), key) for key in ("final_eligible_gsm_count", "selected_gsm_count", "selected_srx_count", "selected_srr_count")}
        selection_mode = controller.get("selection_mode", "")
        selection_utc = controller.get("selection_utc", "")
        top = controller.get("top_level_result", "FAILURE")
        reasons = split_codes(controller.get("reason_codes"))
        run_identifier = f"{controller.get('gse_accession', '')}|{controller.get('retrieval_utc', '')}"
        identity_state = "PASS" if top == "SUCCESS" else top
        authorization_state, download_authorized = "NOT_AUTHORIZED", "FALSE"
        delivery_state = "NOT_RUN"
        publication_state = "NOT_RUN"
        expected_fastq = controller.get("expected_fastq_count", "")
        delivered_srr = delivered_fastq = 0
        integrity_state = "NOT_RUN"
    else:
        mode = "DISCOVERY_ONLY"
        controller = one_row(root / "discovery_summary.tsv")
        manifest = []
        declared = {
            "total": integer(controller.get("final_roster_count"), "final_roster_count"),
            "eligible": integer(controller.get("eligible_count"), "eligible_count"),
            "excluded": integer(controller.get("not_eligible_count"), "not_eligible_count"),
            "review": integer(controller.get("review_required_count"), "review_required_count"),
        }
        top = controller.get("run_result", "FAILURE")
        reasons = split_codes(controller.get("reason_codes"))
        run_identifier = f"{controller.get('gse_accession', '')}|{controller.get('retrieval_utc', '')}"
        identity_state = delivery_state = publication_state = integrity_state = "NOT_RUN"
        authorization_state, download_authorized = "NOT_AUTHORIZED", "FALSE"
        expected_fastq = ""
        delivered_srr = delivered_fastq = 0
        selected_counts = {"final_eligible_gsm_count": 0, "selected_gsm_count": 0, "selected_srx_count": 0, "selected_srr_count": 0}
        selection_mode = selection_utc = ""

    sample_rows, counts = sample_facts(identity_root, declared)
    objects = eligibility_objects(sample_rows)
    approved_gsms, approved_srxs, approved_srrs, approved_rows = approved_population(manifest)
    layout_summary, layout_expected = layout_facts(approved_rows)
    if mode == "METADATA_ONLY" and expected_fastq == "":
        expected_fastq = layout_expected
    if mode == "AUTHORIZED_DELIVERY" and integer(controller.get("approved_srr_count"), "approved_srr_count") != len(approved_srrs):
        raise ValueError("delivery approved SRR count disagrees with accession manifest")
    if mode == "METADATA_ONLY" and integer(controller.get("approved_srr_count"), "approved_srr_count") != len(approved_srrs):
        raise ValueError("identity approved SRR count disagrees with accession manifest")
    delivery_mode = mode in {"AUTHORIZED_DELIVERY", "RESUME"}
    population_controller = identity_summary if mode in {"AUTHORIZED_DELIVERY", "RESUME", "OBSERVATION_ONLY"} else controller
    for field, observed in (("approved_gsm_count", len(approved_gsms)), ("approved_srx_count", len(approved_srxs))):
        if population_controller.get(field, "") != "" and integer(population_controller[field], field) != observed:
            raise ValueError(f"{field} disagrees with accession manifest")
    if mode == "AUTHORIZED_DELIVERY" and integer(identity_summary.get("approved_srr_count"), "identity approved_srr_count") != len(approved_srrs):
        raise ValueError("delivery identity and accession approved SRR counts disagree")
    declared_layout = population_controller.get("layout_summary", "")
    if declared_layout and layout_summary and declared_layout != layout_summary:
        raise ValueError("layout summary disagrees with accession manifest")

    completeness = controller.get("delivery_completeness", "NOT_EVALUATED") if mode == "OBSERVATION_ONLY" else "NOT_EVALUATED"
    expected_hash = ""
    complete_gsms = partial_gsms = none_gsms = unresolved_gsms = published_srrs = withheld_srrs = 0
    completeness_path = root / "09_manifest" / "delivery_completeness.tsv"
    if completeness_path.is_file():
        completeness_rows = read_tsv(completeness_path)
        gse_row = next((item for item in completeness_rows if item.get("entity_level") == "GSE"), {})
        completeness = gse_row.get("completeness", "UNRESOLVED")
        expected_hash = gse_row.get("expected_artifact_hash", "")
        gsm_rows = [item for item in completeness_rows if item.get("entity_level") == "GSM"]
        complete_gsms = sum(item.get("completeness") == "COMPLETE" for item in gsm_rows)
        partial_gsms = sum(item.get("completeness") == "PARTIAL" for item in gsm_rows)
        none_gsms = sum(item.get("completeness") == "NONE" for item in gsm_rows)
        unresolved_gsms = sum(item.get("completeness") == "UNRESOLVED" for item in gsm_rows)
        published_srrs = sum(item.get("entity_level") == "SRR" and item.get("publication_disposition") == "PUBLISH" for item in completeness_rows)
        withheld_srrs = sum(item.get("entity_level") == "SRR" and item.get("publication_disposition") == "WITHHOLD" for item in completeness_rows)
    elif mode == "AUTHORIZED_DELIVERY" and top == "SUCCESS" and controller.get("download_state") == "SUCCESS":
        # Compatibility for hand-built v0.2 evidence; the v0.3 controller
        # always writes delivery_completeness.tsv before publication.
        completeness = "COMPLETE"

    delivery_chain_complete = delivery_mode and all((
        controller.get("identity_state") == "SUCCESS",
        authorization_state == "SUCCESS",
        download_authorized == "TRUE",
        controller.get("download_state") == "SUCCESS",
        delivery_state == "SUCCESS",
        publication_state == "SUCCESS",
    ))
    final_ready = top == "SUCCESS" and delivery_chain_complete
    if top == "SUCCESS" and delivery_mode:
        if not final_ready or completeness not in {"COMPLETE", "PARTIAL", "NONE"}:
            raise ValueError("delivery SUCCESS disagrees with delivery, completeness, or publication facts")
        if completeness == "COMPLETE" and (delivered_srr != len(approved_srrs) or delivered_fastq != integer(expected_fastq, "expected_fastq_count") or integrity_state != "PASS"):
            raise ValueError("delivery SUCCESS disagrees with complete approved/file facts")
    partial_state = completeness if mode in {"AUTHORIZED_DELIVERY", "RESUME", "OBSERVATION_ONLY"} else "NOT_APPLICABLE"
    analysis_ready = ("NOT_EVALUATED" if mode == "DISCOVERY_ONLY" else
                      "COMPLETE" if mode == "OBSERVATION_ONLY" and completeness == "COMPLETE" else
                      "NOT_EVALUATED" if mode == "OBSERVATION_ONLY" else
                      "COMPLETE" if completeness == "COMPLETE" else
                      "PARTIAL" if completeness == "PARTIAL" else
                      "NO" if completeness == "NONE" else "UNRESOLVED")
    readiness = readiness_facts(root) if delivery_mode else {"profile": "", "yes": 0, "no": 0, "reasons": "", "umi_limited": 0}
    handoff = handoff_facts(root) if delivery_mode else {"relative_path": "", "rows": []}
    handoff_fastq_count = sum(1 for row in handoff["rows"] for value in (row.get("fastq_1", ""), row.get("fastq_2", "")) if value)

    affected = [item["gsm"] for item in objects]
    if delivery_mode:
        affected.extend(row.get("srr_accession", "") for row in manifest if row.get("delivery_reason_codes") and row.get("srr_accession"))
    affected = sorted(set(value for value in affected if value))
    gse = controller.get("gse_accession", "")
    row = {
        "schema_version": SCHEMA, "gse_accession": gse, "sop_version": PRODUCT_VERSION,
        "run_identifier": run_identifier, "run_mode": mode,
        "total_gsm_count": counts["total"], "eligible_gsm_count": counts["eligible"],
        "not_eligible_gsm_count": counts["excluded"], "review_required_gsm_count": counts["review"],
        "excluded_or_unresolved_objects": ";".join(f"{item['gsm']}|{item['state']}|{item['code']}" for item in objects),
        "final_eligible_gsm_count": selected_counts["final_eligible_gsm_count"], "selected_gsm_count": selected_counts["selected_gsm_count"], "selected_srx_count": selected_counts["selected_srx_count"], "selected_srr_count": selected_counts["selected_srr_count"], "selection_mode": selection_mode, "selection_utc": selection_utc,
        "approved_gsm_count": len(approved_gsms), "approved_srx_count": len(approved_srxs), "approved_srr_count": len(approved_srrs),
        "layout_summary": layout_summary or controller.get("layout_summary", ""), "expected_fastq_count": expected_fastq,
        "delivered_srr_count": delivered_srr, "delivered_fastq_count": delivered_fastq,
        "identity_reconciliation_state": identity_state, "authorization_state": authorization_state, "download_authorized": download_authorized,
        "file_integrity_state": integrity_state,
        "delivery_reconciliation_state": delivery_state, "publication_state": publication_state,
        "top_level_result": top, "primary_reason_code": reasons[0] if reasons else "", "reason_codes": ";".join(reasons),
        "affected_objects": ";".join(affected), "partial_delivery_state": partial_state,
        "delivery_completeness": completeness, "expected_artifact_hash": expected_hash,
        "complete_selected_gsm_count": complete_gsms, "partial_selected_gsm_count": partial_gsms,
        "none_selected_gsm_count": none_gsms, "unresolved_selected_gsm_count": unresolved_gsms,
        "published_complete_srr_count": published_srrs, "withheld_srr_count": withheld_srrs,
        "analysis_fastq_ready": analysis_ready,
        "producer_readiness_profile": readiness["profile"],
        "selected_brs_ready_count": readiness["yes"],
        "selected_brs_not_ready_count": readiness["no"],
        "producer_readiness_reason_codes": readiness["reasons"],
        "producer_readiness_umi_limited_count": readiness["umi_limited"],
        "final_data_ready": "YES" if final_ready else "NO", "formal_project_published": "YES" if final_ready else "NO",
        "formal_project_location": str(root) if final_ready else "",
        "archive_change_class": controller.get("archive_change_class", ""),
        "acquisition_action": controller.get("acquisition_action", ""),
        "previous_snapshot_id": controller.get("previous_snapshot_id", ""),
        "snapshot_id": controller.get("snapshot_id", ""),
        "snapshot_comparison_id": controller.get("snapshot_comparison_id", ""),
        "brs_handoff_path": handoff["relative_path"],
        "brs_handoff_unit_count": len(handoff["rows"]),
        "brs_handoff_fastq_count": handoff_fastq_count,
    }
    return row, objects


def write_run_summary(root, identity_root=None):
    root = pathlib.Path(root).resolve()
    summary, objects = build_summary(root, identity_root)
    target = root / "09_manifest" / "run_summary.tsv" if (root / "09_manifest" / "workflow_manifest.tsv").is_file() else root / "run_summary.tsv"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, SUMMARY_FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerow(summary)
    temporary.replace(target)
    readme = root / "README.md"
    temporary_readme = readme.with_name(readme.name + ".tmp")
    temporary_readme.write_text(render_readme(summary, objects), encoding="utf-8")
    temporary_readme.replace(readme)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--identity-root")
    args = parser.parse_args(argv)
    write_run_summary(args.root, args.identity_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
