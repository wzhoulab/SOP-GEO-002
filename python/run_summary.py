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
    "download_state", "acquisition_attempt_count",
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


def _outcome_line(summary):
    top = summary["top_level_result"] or "NOT_EVALUATED"
    completeness = summary["delivery_completeness"] or "NOT_EVALUATED"
    if top == "SUCCESS" and completeness == "COMPLETE":
        return "SUCCESS — the selected short-read FASTQ delivery is complete and published."
    if top == "SUCCESS" and completeness == "PARTIAL":
        return "SUCCESS (PARTIAL delivery) — some selected scope was delivered; remaining selected scope was withheld."
    if top == "SUCCESS" and completeness == "NONE":
        return "SUCCESS (no usable FASTQ) — the run completed but published no usable FASTQ deliverable."
    if top == "SUCCESS":
        return "SUCCESS — the run completed without a published FASTQ delivery."
    if top == "STOPPED_FOR_REVIEW":
        return "STOPPED_FOR_REVIEW — the run stopped for scientific/product review before an accepted delivery."
    return "FAILURE — the run did not produce an accepted delivery."


def _main_limitation(summary):
    completeness = summary["delivery_completeness"] or ""
    if completeness == "PARTIAL":
        return "Some selected scope was withheld. See 09_manifest/delivery_completeness.tsv for the withheld SRRs and reasons."
    if completeness == "NONE":
        return "No usable FASTQ deliverable was published for the selected scope."
    if completeness == "UNRESOLVED":
        return "Delivery completeness is unresolved; see 09_manifest/delivery_completeness.tsv."
    umi = summary["producer_readiness_umi_limited_count"]
    if str(umi) not in {"", "0"}:
        return f"Present UMI structure was not resolved for {umi} selected GSM(s); BRS verifies it on the actual FASTQs."
    if (summary["top_level_result"] or "") != "SUCCESS":
        reason = summary["primary_reason_code"] or ""
        return (f"The run stopped before an accepted delivery ({reason})." if reason
                else "The run did not complete; inspect the retained evidence with the Doctor command.")
    return "No additional run-specific limitation was recorded."


def _methods_text(summary):
    top = summary["top_level_result"] or ""
    completeness = summary["delivery_completeness"] or ""
    if not (top == "SUCCESS" and completeness in {"COMPLETE", "PARTIAL"}):
        return "No Methods draft is provided because this run produced no accepted scientific result."
    gse = summary["gse_accession"]
    if summary["acquisition_action"] == "REUSED_EXISTING" or (summary["archive_change_class"] or "") == "UNCHANGED":
        return (f"SOP-GEO-002 reused the previously accepted short-read delivery for the selected GSM(s) of {gse}; "
                "no new archive retrieval or publication was performed in this run. The delivered FASTQ units and their "
                "BRS-001 handoff table remain those of the accepted delivery.")
    if summary["acquisition_action"] == "ADDITIVE_ACQUISITION":
        return (f"SOP-GEO-002 retrieved the newly added public short-read FASTQ objects for the selected GSM(s) of {gse} from "
                "the NCBI GEO/SRA/ENA archives through the supported direct-FTP route and materialized the previously accepted "
                "inherited units from the prior delivery without re-downloading them. It verified the linked GEO/SRA/ENA "
                "identities and delivered-file integrity in their new location and published the complete SE/PE units with "
                "relative per-unit metadata and a BRS-001 handoff table.")
    return (f"SOP-GEO-002 retrieved the public short-read FASTQ objects for the selected GSM(s) of {gse} from the "
            "NCBI GEO/SRA/ENA archives through the supported direct-FTP route. It verified the linked GEO/SRA/ENA "
            "identities and delivered-file integrity, organized the approved sequencing runs into complete SE/PE "
            "units, and published them with relative per-unit metadata and a BRS-001 handoff table.")


def _key_output_rows(summary, handoff_rows):
    rows = []
    handoff_path = summary["brs_handoff_path"]
    if handoff_path:
        rows.append(("BRS-001 handoff", f"[{handoff_path}]({handoff_path})",
                     "One complete physical SE/PE unit per row with GEO/SRA/ENA identities.",
                     "Primary file for routine SOP-BRS intake."))
    for index, row in enumerate(sorted(handoff_rows or [], key=lambda item: item.get("unit_id", "")), start=1):
        unit = row.get("unit_id", "")
        files = []
        for mate in ("fastq_1", "fastq_2"):
            name = row.get(mate, "")
            if name:
                files.append(f"[{name}](02_fastq/{name})")
        rows.append((f"FASTQ unit {unit}", " ".join(files) if files else "(no file)",
                     f"{row.get('layout', '')} unit; sample {row.get('sample_id', '')}; run {row.get('source_run', '')}.",
                     "Sequencing reads to hand to BRS-001; R1/R2 are one paired unit."))
    metadata = "01_metadata/library_metadata.tsv"
    rows.append(("Library metadata", f"[{metadata}]({metadata})",
                 "Scoped library/strand/UMI declarations with evidence references.",
                 "Downstream library context; not a delivered read object."))
    return rows


def _attempts(summary):
    try:
        return int(summary["acquisition_attempt_count"] or 0)
    except (TypeError, ValueError):
        return 0


def _operations_rows(summary):
    """Project only the steps actually executed, from authoritative facts."""
    rows = []
    mode = summary["run_mode"] or ""
    if mode in {"AUTHORIZED_DELIVERY", "RESUME", "OBSERVATION_ONLY"} or summary["identity_reconciliation_state"]:
        rows.append(("GEO discovery and eligibility", "GEO Series SOFT roster with scoped member/library evidence",
                     "Defines the ELIGIBLE GSM population"))
        rows.append(("Identity resolution", "Linked GEO/SRA/ENA experiment/run/file facts", "Freezes the approved SRR set"))
        rows.append(("Directed selection", "GSM-level user selection", "Fixes the selected denominator"))
    elif mode == "DISCOVERY_ONLY":
        rows.append(("GEO discovery and eligibility", "GEO Series SOFT roster", "Defines the preliminary roster"))
    reuse = summary["acquisition_action"] == "REUSED_EXISTING" or (summary["archive_change_class"] or "") == "UNCHANGED"
    download_state = summary["download_state"] or ""
    acquisition_performed = _attempts(summary) > 0 or download_state in {"SUCCESS", "FAILURE"}
    if acquisition_performed:
        if reuse:
            effect = "No new FASTQ objects were downloaded"
        elif download_state == "SUCCESS" and str(summary["expected_fastq_count"]) not in {"", "0"} \
                and str(summary["delivered_fastq_count"]) == str(summary["expected_fastq_count"]):
            effect = "Downloaded the expected FASTQ objects"
        elif download_state == "FAILURE":
            effect = (f"The acquisition attempt did not complete; "
                      f"{summary['delivered_fastq_count'] or '0'} of {summary['expected_fastq_count'] or 'unknown'} "
                      "expected FASTQ object(s) delivered")
        else:
            effect = "The acquisition attempt ran; see the checks and limitations"
        rows.append(("Acquisition",
                     "Reused the previously accepted delivery" if reuse else "Pinned direct-FTP fetchngs projection",
                     effect))
    reconciliation = summary["delivery_reconciliation_state"] or ""
    qualification_done = summary["publication_state"] in {"SUCCESS", "FAILURE"} or reconciliation in {"SUCCESS", "FAILURE"}
    if qualification_done:
        rows.append(("Qualification and publication", "Checksum, gzip, mate and completeness gates",
                     "Published only complete, qualified units" if summary["publication_state"] == "SUCCESS"
                     else "Qualification/publication was attempted; see the checks and limitations"))
    return rows


def _not_executed(summary):
    steps = []
    download_state = summary["download_state"] or ""
    if _attempts(summary) == 0 and download_state not in {"SUCCESS", "FAILURE"}:
        if summary["download_authorized"] == "TRUE" and summary["authorization_state"] == "SUCCESS":
            steps.append("FASTQ acquisition was authorized but did not start")
        else:
            steps.append("FASTQ acquisition was not authorized or not started")
    reconciliation = summary["delivery_reconciliation_state"] or ""
    if summary["publication_state"] not in {"SUCCESS", "FAILURE"} and reconciliation not in {"SUCCESS", "FAILURE"}:
        steps.append("qualification and formal publication did not run")
    return steps


def render_readme(summary, objects, handoff_rows=None):
    gse = summary["gse_accession"]
    top = summary["top_level_result"] or "NOT_EVALUATED"
    completeness = summary["delivery_completeness"] or "NOT_EVALUATED"
    mode = summary["run_mode"] or "NOT_EVALUATED"
    unit_count = summary["brs_handoff_unit_count"]
    handoff_path = summary["brs_handoff_path"]
    location = summary["formal_project_location"]
    accepted = top == "SUCCESS" and completeness in {"COMPLETE", "PARTIAL"}
    usable_units = str(unit_count) not in {"", "0"}
    lines = [
        f"# {gse} — Run report",
        "",
        f"**SOP:** SOP-GEO-002 {summary['sop_version']}  ",
        f"**Run:** {summary['run_identifier']} · **Mode:** {mode}",
        "",
        "## 1. Run summary",
        "",
        f"**Outcome: {_outcome_line(summary)}**",
        "",
        (f"SOP-GEO-002 processed {gse}: it selected {summary['selected_gsm_count'] or '0'} GSM(s), approved "
         f"{summary['approved_srr_count'] or '0'} SRR(s) and expected {summary['expected_fastq_count'] or '0'} FASTQ object(s)."),
        "",
        f"- **Delivered:** {summary['delivered_fastq_count']} of {summary['expected_fastq_count'] or 'unknown'} expected FASTQ object(s) "
        f"({summary['delivered_srr_count']} of {summary['approved_srr_count']} approved SRR(s)); {unit_count or '0'} runnable handoff unit(s).",
        f"- **Coverage:** delivery completeness {completeness} for the selected scope (selection mode {summary['selection_mode'] or 'none'}).",
        f"- **Main limitation:** {_main_limitation(summary)}",
    ]
    if usable_units:
        lines.append(f"- **Start here:** [{handoff_path}]({handoff_path}) — the per-unit handoff table.")
    elif accepted:
        lines.append("- **Start here:** none — no runnable FASTQ unit was published; see section 3.")
    else:
        lines.append("- **Start here:** none — this run produced no usable accepted deliverable.")
    if location:
        lines.append(f"- **Result location:** `{location}`")
    lines.extend([
        "",
        "## 2. Methods draft",
        "",
        "*Suggested wording for researcher review and adaptation.*",
        "",
        _methods_text(summary),
        "",
        "## 3. Key outputs",
        "",
    ])
    if usable_units:
        lines.append("Open the handoff table first; the FASTQ files are the delivered sequencing reads.")
        lines.extend(["", "| Output | File or location | Contents | Intended use |", "| --- | --- | --- | --- |"])
        for label, target, contents, use in _key_output_rows(summary, handoff_rows):
            lines.append(f"| {label} | {target} | {contents} | {use} |")
    else:
        lines.append("No runnable FASTQ deliverable was published for this run. The retained records below explain the outcome:")
        lines.append("")
        lines.append("- `09_manifest/delivery_completeness.tsv` — selected/expected/completed/withheld scope and reasons.")
        lines.append("- `09_manifest/workflow_manifest.tsv` — recorded stage, attempts and failure reason, when present.")
        lines.append("- `01_metadata/` — discovery, eligibility and identity records when they were retained.")
    lines.extend([
        "",
        "## 4. Next steps",
        "",
    ])
    if usable_units:
        lines.extend([
            f"1. Open `{handoff_path}` and hand the FASTQ units to SOP-BRS-001 for its reference/processing decisions.",
            "2. Check the sample/run/read-role relationship in section 6 before analysis.",
            f"3. Resolve the current limitation: {_main_limitation(summary)}",
        ])
    elif top == "SUCCESS":
        # Valid no-result: the run completed but published no usable FASTQ.
        lines.extend([
            "1. The selected scope produced no public FASTQ deliverable in this run; no failure is recorded.",
            "2. Review `09_manifest/delivery_completeness.tsv` for the recorded selected/expected scope.",
            "3. Consider a different GSE or a different GSM selection if FASTQ delivery is required.",
        ])
    else:
        reason = summary["primary_reason_code"] or "not recorded"
        lines.extend([
            f"1. Inspect the retained cause ({reason}) with `SOP-GEO-002 {gse} --doctor` from Home.",
            "2. Read `09_manifest/workflow_manifest.tsv` when present for the recorded stopping stage and reason.",
            "3. No recovery is implied by this report; do not treat a candidate directory as an accepted delivery.",
        ])
    lines.extend([
        "",
        "## 5. Inputs and task scope",
        "",
        f"- **Data source and input:** one NCBI GEO Series, {gse}.",
        f"- **Selected task:** GSM-level selection ({summary['selection_mode'] or 'none'}); the delivery unit is a complete physical sequencing unit (one SE FASTQ or one R1/R2 pair).",
        "",
        "| Scope | Count and unit | Meaning |",
        "| --- | --- | --- |",
        f"| Selected for this task | {summary['selected_gsm_count'] or '0'} GSM | Final ELIGIBLE GSMs selected by the user or All. |",
        f"| Expected delivery | {summary['approved_srr_count'] or '0'} SRR / {summary['expected_fastq_count'] or '0'} FASTQ object | Approved public runs and their expected files. |",
        f"| Accepted or delivered | {summary['delivered_srr_count']} SRR / {summary['delivered_fastq_count']} FASTQ object | Complete, integrity-checked delivered objects. |",
        f"| Excluded before selection | {summary['not_eligible_gsm_count']} GSM | Scientific exclusions; not incomplete delivery. |",
        f"| Not completed | {summary['none_selected_gsm_count']} GSM | Selected scope with no completed unit, when recorded. |",
        f"| Unresolved scope | {summary['unresolved_selected_gsm_count']} GSM | Scope not established; affects interpretation. |",
        "",
        f"- **Final ELIGIBLE population:** {summary['final_eligible_gsm_count']} GSM; REVIEW_REQUIRED: {summary['review_required_gsm_count']} GSM.",
    ])
    if objects:
        lines.append("- Excluded or review-required GSMs: " + "; ".join(f"{item['gsm']} ({item['state']}: {item['code']})" for item in objects))
    lines.extend([
        "",
        "## 6. Processing and interpretation",
        "",
        "SOP-GEO-002 performed only the steps listed below; it did not perform sequencing, alignment, quantification or other downstream analysis.",
        "",
        "| Operation performed in this run | Actual method or choice | Effect on the delivered result |",
        "| --- | --- | --- |",
    ])
    for name, method, effect in _operations_rows(summary):
        lines.append(f"| {name} | {method} | {effect} |")
    lines.append("")
    skipped = _not_executed(summary)
    if skipped:
        lines.append("- **Not executed in this run:** " + "; ".join(skipped) + ".")
    reason = summary["primary_reason_code"] or ""
    if reason:
        lines.append(f"- **Recorded reason:** {reason}.")
    lines.extend([
        f"- **Data organization:** one complete SE/PE unit per handoff row; FASTQ names combine the experiment and run accessions.",
        f"- **Archive lifecycle:** change class {summary['archive_change_class'] or 'not evaluated'}; acquisition action {summary['acquisition_action'] or 'not evaluated'}.",
        f"- **Outside this run's scope:** QC/alignment/quantification and BRS acceptance; producer readiness is not BRS intake acceptance.",
        "",
        "## 7. Checks and limitations",
        "",
        "| Check relevant to using this result | Observed outcome | Meaning for the researcher |",
        "| --- | --- | --- |",
        f"| Identity reconciliation | {summary['identity_reconciliation_state']} | Archive identity relationship state. |",
        f"| File integrity (checksum/gzip/mate) | {summary['file_integrity_state']} | Delivered-object integrity, not biological quality. |",
        f"| Delivery completeness | {completeness} | Selected-scope completeness; distinguishes partial and no-result. |",
        f"| Publication | {summary['publication_state']} | Whether an accepted formal project was published. |",
        f"| Producer BRS readiness | {summary['selected_brs_ready_count']} ready / {summary['selected_brs_not_ready_count']} not ready | Producer-side conclusion, not BRS acceptance. |",
        "| Biological / downstream QC | NOT_EVALUATED | No QC, alignment or quantification was performed. |",
        "",
    ])
    lines.extend([f"**Limitations affecting use**", "", f"- {_main_limitation(summary)}"])
    umi = summary["producer_readiness_umi_limited_count"]
    if str(umi) not in {"", "0"}:
        lines.append(f"- Present UMI structure unresolved for {umi} selected GSM(s); BRS must verify it on the actual FASTQs.")
    lines.append("- UNKNOWN/CONFLICT strandedness is not a resolved direction and must be tested by BRS on the reads.")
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
        download_state = controller.get("download_state", "")
        try:
            attempt_count = int(controller.get("acquisition_attempt_count") or 0)
        except (TypeError, ValueError):
            attempt_count = 0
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
        download_state = ""
        attempt_count = 0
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
        download_state = ""
        attempt_count = 0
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
        "download_state": download_state, "acquisition_attempt_count": attempt_count,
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
    temporary_readme.write_text(render_readme(summary, objects, handoff_facts(root)["rows"]), encoding="utf-8")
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
