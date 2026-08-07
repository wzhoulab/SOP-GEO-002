"""Pure identity reconciliation for SOP-GEO-002 v0.1."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict

GSM_RE = re.compile(r"^GSM[0-9]+$")
SRX_RE = re.compile(r"^SRX[0-9]+$")
SRR_RE = re.compile(r"^SRR[0-9]+$")

IDENTITY_STATES = {"CONFIRMED", "CONFLICT", "MISSING"}
AVAILABILITY_STATES = {"FILE_FACTS_PRESENT", "FILE_FACTS_ABSENT", "UNKNOWN", "CONFLICT"}
ASSAY_STATES = {"ELIGIBLE", "NOT_ELIGIBLE", "REVIEW_REQUIRED"}


def normalized(values):
    return sorted(set(value for value in values if value))


def compare_sets(left, right, pattern, missing_reason, mismatch_reason, invalid_reason):
    left_set = normalized(left)
    right_set = normalized(right)
    invalid = sorted(value for value in set(left_set + right_set) if not pattern.fullmatch(value))
    if invalid:
        return "NOT_EQUAL", "CONFLICT", [invalid_reason], left_set, right_set
    if not left_set or not right_set:
        return "MISSING", "MISSING", [missing_reason], left_set, right_set
    if left_set != right_set:
        return "NOT_EQUAL", "CONFLICT", [mismatch_reason], left_set, right_set
    return "EQUAL", "CONFIRMED", [], left_set, right_set


def reconcile_identity(gse, samples, experiments):
    """Reconcile structured GEO/SRA/ENA sets without network or file I/O."""
    if not re.fullmatch(r"GSE[0-9]+", gse):
        raise ValueError("invalid GSE accession")

    gsm_results = {}
    srx_claims = defaultdict(set)
    for sample in samples:
        gsm = sample["gsm"]
        if not GSM_RE.fullmatch(gsm):
            raise ValueError(f"invalid GSM accession: {gsm}")
        assay = sample["eligibility"]
        if assay not in ASSAY_STATES:
            raise ValueError(f"invalid eligibility state: {assay}")
        equality, state, reasons, geo_set, sra_set = compare_sets(
            sample.get("geo_srx", []),
            sample.get("sra_srx", []),
            SRX_RE,
            "GSM_SRX_EVIDENCE_MISSING",
            "GEO_SRA_SRX_SET_MISMATCH",
            "INVALID_SRX_ACCESSION",
        )
        for srx in set(geo_set + sra_set):
            srx_claims[srx].add(gsm)
        gsm_results[gsm] = {
            "state": state,
            "equality": equality,
            "reasons": reasons,
            "geo_srx": geo_set,
            "sra_srx": sra_set,
            "eligibility": assay,
        }

    srx_results = {}
    srr_claims = defaultdict(set)
    all_srx = sorted(set(srx_claims) | set(experiments))
    for srx in all_srx:
        record = experiments.get(srx, {})
        equality, state, reasons, sra_set, ena_set = compare_sets(
            record.get("sra_srr", []),
            record.get("ena_srr", []),
            SRR_RE,
            "SRX_SRR_EVIDENCE_MISSING",
            "SRA_ENA_SRR_SET_MISMATCH",
            "INVALID_SRR_ACCESSION",
        )
        for srr in set(sra_set + ena_set):
            srr_claims[srr].add(srx)
        if len(srx_claims.get(srx, set())) > 1:
            state = "CONFLICT"
            reasons.append("SRX_MULTIPLE_GSM_PARENTS")
        srx_results[srx] = {
            "state": state,
            "equality": equality,
            "reasons": sorted(set(reasons)),
            "sra_srr": sra_set,
            "ena_srr": ena_set,
            "availability": dict(record.get("availability", {})),
            "layouts": dict(record.get("layouts", {})),
        }

    conflicting_srrs = {srr for srr, parents in srr_claims.items() if len(parents) > 1}
    for srr in conflicting_srrs:
        for srx in srr_claims[srr]:
            srx_results[srx]["state"] = "CONFLICT"
            srx_results[srx]["reasons"] = sorted(set(srx_results[srx]["reasons"] + ["SRR_MULTIPLE_SRX_PARENTS"]))

    eligibility_counts = {state: 0 for state in ASSAY_STATES}
    for sample in samples:
        eligibility_counts[sample["eligibility"]] += 1
    if eligibility_counts["REVIEW_REQUIRED"]:
        eligibility_reasons = ["ELIGIBILITY_REVIEW_REQUIRED"]
    elif not eligibility_counts["ELIGIBLE"]:
        eligibility_reasons = ["NO_ELIGIBLE_GSM", "OUTSIDE_SUPPORTED_ASSAY_SCOPE"]
    else:
        eligibility_reasons = []
    freeze_allowed = not eligibility_reasons

    manifest = []
    approved = set()
    for sample in sorted(samples, key=lambda item: item["gsm"]):
        gsm = sample["gsm"]
        gsm_result = gsm_results[gsm]
        srx_values = sorted(set(gsm_result["geo_srx"] + gsm_result["sra_srx"]))
        if not srx_values:
            manifest.append(_manifest_row(gse, gsm, "", "", gsm_result, None, "UNKNOWN", "", "WITHHELD", gsm_result["reasons"] + eligibility_reasons))
            continue
        for srx in srx_values:
            srx_result = srx_results.get(srx)
            srr_values = sorted(set((srx_result or {}).get("sra_srr", []) + (srx_result or {}).get("ena_srr", [])))
            if not srr_values:
                reasons = gsm_result["reasons"] + ((srx_result or {}).get("reasons", ["SRX_SRR_EVIDENCE_MISSING"]))
                manifest.append(_manifest_row(gse, gsm, srx, "", gsm_result, srx_result, "UNKNOWN", "", "WITHHELD", reasons + eligibility_reasons))
                continue
            for srr in srr_values:
                availability = (srx_result or {}).get("availability", {}).get(srr, "UNKNOWN")
                layout = (srx_result or {}).get("layouts", {}).get(srr, "").strip().upper()
                if availability not in AVAILABILITY_STATES:
                    raise ValueError(f"invalid availability state: {availability}")
                reasons = list(gsm_result["reasons"]) + list((srx_result or {}).get("reasons", []))
                if srr in conflicting_srrs:
                    reasons.append("SRR_MULTIPLE_SRX_PARENTS")
                identity_confirmed = (
                    gsm_result["state"] == "CONFIRMED"
                    and srx_result is not None
                    and srx_result["state"] == "CONFIRMED"
                    and srr not in conflicting_srrs
                    and SRR_RE.fullmatch(srr)
                )
                if gsm_result["eligibility"] == "NOT_ELIGIBLE":
                    approval = "EXCLUDED"
                    reasons.append("ASSAY_NOT_ELIGIBLE")
                elif gsm_result["eligibility"] == "REVIEW_REQUIRED":
                    approval = "WITHHELD"
                    reasons.append("ASSAY_REVIEW_REQUIRED")
                elif identity_confirmed and freeze_allowed:
                    approval = "APPROVED"
                    approved.add(srr)
                else:
                    approval = "WITHHELD"
                    if identity_confirmed and not freeze_allowed:
                        reasons.extend(eligibility_reasons)
                manifest.append(_manifest_row(gse, gsm, srx, srr, gsm_result, srx_result, availability, layout, approval, reasons))

    approved_list = sorted(approved)
    top_level_result = "SUCCESS" if freeze_allowed and approved_list else "STOPPED_FOR_REVIEW"
    top_level_reasons = list(eligibility_reasons)
    if freeze_allowed and not approved_list:
        top_level_reasons.append("APPROVED_SET_EMPTY")
    return {
        "gse": gse,
        "gsm_results": gsm_results,
        "srx_results": srx_results,
        "srr_claims": {key: sorted(value) for key, value in srr_claims.items()},
        "conflicting_srrs": sorted(conflicting_srrs),
        "manifest": manifest,
        "approved_srrs": approved_list,
        "approved_population_frozen": freeze_allowed and bool(approved_list),
        "top_level_result": top_level_result,
        "reason_codes": sorted(set(top_level_reasons)),
    }


def _manifest_row(gse, gsm, srx, srr, gsm_result, srx_result, availability, layout, approval, reasons):
    srx_state = (srx_result or {}).get("state", "MISSING")
    if gsm_result["state"] == "CONFLICT" or srx_state == "CONFLICT":
        identity_state = "CONFLICT"
    elif gsm_result["state"] == "MISSING" or srx_state == "MISSING":
        identity_state = "MISSING"
    else:
        identity_state = "CONFIRMED"
    return {
        "gse_accession": gse,
        "gsm_accession": gsm,
        "srx_accession": srx,
        "srr_accession": srr,
        "assay_eligibility": gsm_result["eligibility"],
        "scope_disposition": "SCOPE_EXCLUDED" if gsm_result["eligibility"] == "NOT_ELIGIBLE" else "UNRESOLVED" if gsm_result["eligibility"] == "REVIEW_REQUIRED" else "IN_SCOPE",
        "gsm_srx_equality": gsm_result["equality"],
        "sra_ena_srr_equality": (srx_result or {}).get("equality", "MISSING"),
        "identity_state": identity_state,
        "availability_state": availability,
        "library_layout": layout,
        "approval_state": approval,
        "reason_codes": ";".join(sorted(set(reason for reason in reasons if reason))),
    }


def approved_bytes(accessions):
    if not accessions:
        return b""
    return ("\n".join(sorted(set(accessions))) + "\n").encode("ascii")


def approved_sha256(accessions):
    return hashlib.sha256(approved_bytes(accessions)).hexdigest()
