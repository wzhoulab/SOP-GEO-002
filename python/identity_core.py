"""Pure population, scope, and identity reconciliation for SOP-GEO-002 v0.3."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict

GSM_RE = re.compile(r"^GSM[0-9]+$")
SRX_RE = re.compile(r"^[SED]RX[0-9]+$")
SRR_RE = re.compile(r"^[SED]RR[0-9]+$")

IDENTITY_STATES = {"CONFIRMED", "CONFLICT", "MISSING"}
AVAILABILITY_STATES = {"AVAILABLE", "NOT_AVAILABLE", "UNRESOLVED", "CONFLICT"}
ASSAY_STATES = {"ELIGIBLE", "NOT_ELIGIBLE", "REVIEW_REQUIRED"}
SCOPE_STATES = {"IN_SCOPE", "OUT_OF_SCOPE", "UNRESOLVED"}
SOURCE_SUCCESS = "SUCCESS"
SOURCE_EMPTY = "EMPTY"
SOURCE_TEMPORARY_FAILURE = "TEMPORARY_UNAVAILABLE"


class SelectionError(ValueError):
    """A user selection is invalid without changing any persistent record."""


def normalized(values):
    return sorted(set(str(value).strip() for value in values if str(value).strip()))


def _source_status(statuses, source):
    value = statuses.get(source, SOURCE_SUCCESS)
    return str(value or SOURCE_SUCCESS).strip().upper()


def _relationship_observation(source_values, source_statuses=None):
    """Resolve positive relationship edges without treating set mismatch as conflict."""
    source_values = {str(source): normalized(values) for source, values in source_values.items()}
    statuses = source_statuses or {}
    positive = {source: values for source, values in source_values.items() if values}
    all_values = sorted({value for values in positive.values() for value in values})
    reasons = []
    temporary_sources = sorted(source for source in source_values if _source_status(statuses, source) == SOURCE_TEMPORARY_FAILURE)
    unresolved_sources = sorted(source for source in source_values if _source_status(statuses, source) in {"INVALID_RESPONSE", "API_ERROR", "UNKNOWN", "RESTRICTED", "WITHDRAWN"})
    if unresolved_sources:
        reasons.append("SOURCE_UNRESOLVED:" + ",".join(unresolved_sources))
    for kind in ("RESTRICTED", "WITHDRAWN"):
        affected = sorted(source for source in source_values if _source_status(statuses, source) == kind)
        if affected:
            reasons.append("SOURCE_" + kind + ":" + ",".join(affected))
    nonpublic_sources = sorted(source for source in source_values if _source_status(statuses, source) == "NOT_PUBLIC")
    if nonpublic_sources:
        reasons.append("SOURCE_NOT_PUBLIC:" + ",".join(nonpublic_sources))
    if temporary_sources:
        reasons.append("SOURCE_TEMPORARY_UNAVAILABLE:" + ",".join(temporary_sources))
    empty_sources = sorted(source for source in source_values if not source_values[source] and _source_status(statuses, source) in {SOURCE_SUCCESS, SOURCE_EMPTY, "PERMANENT_NOT_FOUND"})
    if positive and (empty_sources or len(positive) > 1 and len({tuple(values) for values in positive.values()}) > 1):
        reasons.append("SOURCE_ASYMMETRY")
    if positive and (temporary_sources or unresolved_sources or nonpublic_sources):
        reasons.append("SOURCE_ASYMMETRY")
    if not positive:
        if temporary_sources:
            reasons.append("RELATIONSHIP_TEMPORARILY_UNAVAILABLE")
        elif unresolved_sources:
            reasons.append("RELATIONSHIP_SOURCE_UNRESOLVED")
        elif nonpublic_sources:
            reasons.append("RELATIONSHIP_NOT_PUBLIC")
        else:
            reasons.append("RELATIONSHIP_ABSENT")
        return {
            "values": [],
            "state": "MISSING",
            "comparison": "TEMPORARY_UNAVAILABLE" if temporary_sources else "UNRESOLVED_SOURCE" if unresolved_sources else "MISSING",
            "reasons": sorted(set(reasons)),
            "sources": {},
            "temporary_sources": temporary_sources,
        }
    return {
        "values": all_values,
        "state": "CONFIRMED",
        "comparison": "EQUAL" if not reasons else "ASYMMETRIC",
        "reasons": sorted(set(reasons)),
        "sources": {source: values for source, values in positive.items()},
        "temporary_sources": temporary_sources,
    }


def resolve_relationship(source_values, source_statuses=None):
    """Public deterministic relationship resolver used by focused tests."""
    return _relationship_observation(source_values, source_statuses)


def _fact_values(fact, *names):
    for name in names:
        value = fact.get(name)
        if isinstance(value, (list, tuple, set)):
            values = normalized(value)
        else:
            values = normalized([value]) if value is not None else []
        if values:
            return values
    return []


def _fact_source(fact):
    return str(fact.get("source_system", fact.get("source", "UNKNOWN")) or "UNKNOWN")


def _fact_map(record):
    facts = record.get("technical_facts", [])
    if isinstance(facts, dict):
        facts = [facts]
    facts = list(facts or [])
    if not facts:
        for source_key, source_name in (("sra_facts", "NCBI_SRA"), ("ena_facts", "ENA")):
            values = record.get(source_key, [])
            if isinstance(values, dict):
                values = [values]
            for value in values or []:
                fact = dict(value)
                fact.setdefault("source_system", source_name)
                facts.append(fact)
    if not facts and any(key in record for key in ("library_strategy", "library_source", "library_selection", "instrument_platform", "instrument_model", "platform")):
        fact = dict(record)
        fact.setdefault("source_system", "UNKNOWN")
        facts.append(fact)
    result = []
    for raw in facts:
        if not isinstance(raw, dict):
            continue
        fact = dict(raw)
        fact["source_system"] = _fact_source(fact)
        result.append(fact)
    return result


def assess_srx_scope(record):
    """Use the same scoped three-axis authority as GEO discovery."""
    from geo_eligibility import assess_current_library
    record = record or {}
    facts = _fact_map(record)
    sources = list(record.get('scientific_sources', []))
    for fact in facts:
        sources.append((_fact_source(fact), fact.get('provenance', {}).get('evidence_path', ''), fact))
    assessment, classification = assess_current_library(record.get('accession', 'CURRENT_LIBRARY'), sources)
    state = assessment['eligibility_state']
    disposition = {'ELIGIBLE': 'IN_SCOPE', 'NOT_ELIGIBLE': 'OUT_OF_SCOPE', 'REVIEW_REQUIRED': 'UNRESOLVED'}[state]
    reasons = [assessment['eligibility_reason_code']] + [rule for axis in ('observation', 'task', 'technology') for rule in classification[axis]['rule_ids']]
    conflict = any(classification[axis]['state'] == 'conflict' for axis in ('observation', 'task', 'technology'))
    return {'disposition': disposition, 'reason_codes': sorted(set(reasons)), 'facts': facts,
            'source_conflict': conflict, 'assessment': assessment, 'classification': classification}


classify_srx_scope = assess_srx_scope


def parse_gsm_selection(response, roster, eligible):
    """Parse only GSM accessions for the single user selection point."""
    roster_set = set(normalized(roster))
    eligible_set = set(normalized(eligible))
    if not eligible_set:
        raise SelectionError("NO_SELECTABLE_ELIGIBLE_GSM")
    raw_text = str(response or "")
    if any(character in raw_text for character in "\t\r\n"):
        raise SelectionError("SELECTION_ACCEPTS_ASCII_SPACES_ONLY")
    text = raw_text.strip()
    # Advertised control words are accepted case-insensitively; accession
    # grammar below stays uppercase GSM and ASCII-space separated.
    control = text.lower()
    if control in {"quit", "q"}:
        return {"mode": "QUIT", "selected_gsms": []}
    if control in {"all", "a"}:
        return {"mode": "ALL", "selected_gsms": sorted(eligible_set)}
    if not text or "," in text or not re.fullmatch(r"GSM[0-9]+(?: +GSM[0-9]+)*", text):
        raise SelectionError("SELECTION_ACCEPTS_GSM_ACCESSIONS_ONLY")
    # The frozen grammar permits one or more ASCII spaces as separators, but
    # deliberately does not normalize tabs, commas, or other whitespace.
    tokens = re.split(r" +", text)
    if len(tokens) != len(set(tokens)):
        raise SelectionError("DUPLICATE_GSM_SELECTION")
    unknown = sorted(set(tokens) - roster_set)
    if unknown:
        raise SelectionError("GSM_NOT_IN_ROSTER:" + ",".join(unknown))
    ineligible = sorted(set(tokens) - eligible_set)
    if ineligible:
        raise SelectionError("GSM_NOT_FINAL_ELIGIBLE:" + ",".join(ineligible))
    return {"mode": "SUBSET", "selected_gsms": sorted(tokens)}


def selection_record_rows(gse, selected_gsms, mode, selection_utc):
    if mode not in {"ALL", "SUBSET"}:
        raise ValueError("selection record requires ALL or SUBSET")
    if not selected_gsms:
        raise ValueError("selection record cannot be empty")
    return [{
        "schema_version": "0.3.0-dev",
        "gse_accession": gse,
        "gsm_accession": gsm,
        "selection_mode": mode,
        "selection_utc": selection_utc,
    } for gsm in sorted(set(selected_gsms))]


def _final_gsm_state(preliminary, srx_values, srx_results):
    observed = [srx_results[srx] for srx in srx_values if srx in srx_results]
    # Qualified libraries remain independently selectable. Another unresolved
    # sibling cannot borrow their proof and does not silently enter approval.
    if any(item.get('scope_disposition') == 'IN_SCOPE' and item['state'] != 'CONFLICT' for item in observed):
        return 'ELIGIBLE', ['TARGET_ASSAY_CONFIRMED']
    if any(item.get('scope_disposition') == 'IN_SCOPE' and item['state'] == 'CONFLICT' for item in observed):
        return 'REVIEW_REQUIRED', ['LIBRARY_IDENTITY_CONFLICT']
    if any(item.get('scope_disposition') == 'UNRESOLVED' for item in observed):
        return 'REVIEW_REQUIRED', ['SRX_SCOPE_UNRESOLVED']
    if observed:
        return 'NOT_ELIGIBLE', ['ALL_OBSERVED_SRX_OUT_OF_SCOPE']
    return preliminary, ['NO_OBSERVED_SRX_RELATIONSHIP']


def reconcile_identity(gse, samples, experiments, selected_gsms=None, selection_mode=None, selection_utc=""):
    """Reconcile complete GSM facts and per-SRX identity without network I/O."""
    if not re.fullmatch(r"GSE[0-9]+", gse):
        raise ValueError("invalid GSE accession")

    scientific_by_gsm = {sample["gsm"]: sample.get("scientific_sources", []) for sample in samples}
    gsm_results = {}
    srx_claims = defaultdict(set)
    for sample in samples:
        gsm = sample["gsm"]
        if not GSM_RE.fullmatch(gsm):
            raise ValueError(f"invalid GSM accession: {gsm}")
        if gsm in gsm_results:
            raise ValueError(f"duplicate GSM accession: {gsm}")
        preliminary = sample.get("eligibility", sample.get("preliminary_eligibility", ""))
        if preliminary not in ASSAY_STATES:
            raise ValueError(f"invalid eligibility state: {preliminary}")
        relation = _relationship_observation(
            {"GEO": sample.get("geo_srx", []), "NCBI_SRA": sample.get("sra_srx", [])},
            sample.get("source_status", {}),
        )
        invalid_srx = [value for value in relation["values"] if not SRX_RE.fullmatch(value)]
        if invalid_srx:
            relation["state"] = "CONFLICT"
            relation["comparison"] = "CONFLICT"
            relation["reasons"] = sorted(set(relation["reasons"] + ["INVALID_SRX_ACCESSION"]))
        for srx in relation["values"]:
            if SRX_RE.fullmatch(srx):
                srx_claims[srx].add(gsm)
        gsm_results[gsm] = {
            "state": "MISSING" if not relation["values"] else relation["state"],
            "equality": relation["comparison"],
            "reasons": relation["reasons"],
            "geo_srx": normalized(sample.get("geo_srx", [])),
            "sra_srx": normalized(sample.get("sra_srx", [])),
            "observed_srx": relation["values"],
            "source_status": dict(sample.get("source_status", {})),
            "eligibility": preliminary,
            "preliminary_eligibility": preliminary,
            "source_observations": relation,
        }

    srx_results = {}
    srr_claims = defaultdict(set)
    all_srx = sorted(set(srx_claims) | set(experiments))
    for srx in all_srx:
        record = experiments.get(srx, {}) or {}
        # Preserve qualified opposing archive parent assertions even when
        # that GSM is outside this GSE's roster. An exact GEO link does not
        # erase a positive relationship conflict.
        for parent in record.get("asserted_gsm_parents", []):
            if GSM_RE.fullmatch(parent):
                srx_claims[srx].add(parent)
        run_relation = _relationship_observation(
            {"NCBI_SRA": record.get("sra_srr", []), "ENA": record.get("ena_srr", [])},
            record.get("source_status", {}),
        )
        invalid_srr = [value for value in run_relation["values"] if not SRR_RE.fullmatch(value)]
        if invalid_srr:
            run_relation["state"] = "CONFLICT"
            run_relation["comparison"] = "CONFLICT"
            run_relation["reasons"] = sorted(set(run_relation["reasons"] + ["INVALID_SRR_ACCESSION"]))
        for srr in run_relation["values"]:
            if SRR_RE.fullmatch(srr):
                srr_claims[srr].add(srx)
        scoped_record = dict(record, accession=srx)
        owners = [owner for owner in srx_claims[srx] if owner in scientific_by_gsm]
        if len(owners) == 1:
            scoped_record["scientific_sources"] = scientific_by_gsm[owners[0]]
        scope = assess_srx_scope(scoped_record)
        identity_state = "MISSING" if not run_relation["values"] else run_relation["state"]
        reasons = list(run_relation["reasons"]) + list(scope["reason_codes"])
        srx_results[srx] = {
            "state": identity_state,
            "equality": run_relation["comparison"],
            "reasons": sorted(set(reasons)),
            "sra_srr": normalized(record.get("sra_srr", [])),
            "ena_srr": normalized(record.get("ena_srr", [])),
            "run_observations": run_relation,
            "source_status": dict(record.get("source_status", {})),
            "availability": dict(record.get("availability", {})),
            "layouts": dict(record.get("layouts", {})),
            "scope_disposition": scope["disposition"],
            "scope": scope["disposition"],
            "scope_reason_codes": scope["reason_codes"],
            "technical_facts": scope["facts"],
            "source_conflict": scope["source_conflict"],
            "scientific_assessment": scope["assessment"],
            "scientific_classification": scope["classification"],
        }

    for srx, parents in srx_claims.items():
        if len(parents) > 1:
            srx_results[srx]["state"] = "CONFLICT"
            srx_results[srx]["reasons"] = sorted(set(srx_results[srx]["reasons"] + ["SRX_MULTIPLE_GSM_PARENTS"]))

    conflicting_srrs = {srr for srr, parents in srr_claims.items() if len(parents) > 1}
    for srr in conflicting_srrs:
        for srx in srr_claims[srr]:
            srx_results[srx]["state"] = "CONFLICT"
            srx_results[srx]["reasons"] = sorted(set(srx_results[srx]["reasons"] + ["SRR_MULTIPLE_SRX_PARENTS"]))

    for gsm, result in gsm_results.items():
        if result["state"] == "CONFLICT":
            final_state, final_reasons = "REVIEW_REQUIRED", ["GSM_IDENTITY_CONFLICT"]
        else:
            final_state, final_reasons = _final_gsm_state(result["eligibility"], result["observed_srx"], srx_results)
        result["eligibility"] = final_state
        result["final_eligibility"] = final_state
        result["final_reasons"] = final_reasons
        if final_state != 'ELIGIBLE' and any(srx_results[srx]['state'] == 'CONFLICT' for srx in result['observed_srx']):
            result['state'] = 'CONFLICT'

    final_eligible = sorted(gsm for gsm, result in gsm_results.items() if result["eligibility"] == "ELIGIBLE")
    roster = sorted(gsm_results)
    if selected_gsms is None:
        selected = final_eligible
        explicit_selection = False
        selection_mode = ""
    else:
        selected = normalized(selected_gsms)
        explicit_selection = True
        if selection_mode == "QUIT":
            selected = []
        elif selection_mode not in {"ALL", "SUBSET", "NONE"}:
            selection_mode = "ALL" if selected == final_eligible else "SUBSET"
        if any(gsm not in roster for gsm in selected):
            raise SelectionError("selected GSM is not in complete roster")
        if any(gsm not in final_eligible for gsm in selected):
            raise SelectionError("selected GSM is not final ELIGIBLE")
    selected_set = set(selected)

    manifest = []
    approved = set()
    for sample in sorted(samples, key=lambda item: item["gsm"]):
        gsm = sample["gsm"]
        gsm_result = gsm_results[gsm]
        srx_values = gsm_result["observed_srx"]
        if not srx_values:
            approval = "SELECTED_NO_SRR" if gsm in selected_set else "NOT_SELECTED"
            availability = "NOT_AVAILABLE" if gsm_result.get("source_status") and all(value == SOURCE_SUCCESS for value in gsm_result["source_status"].values()) else "UNRESOLVED"
            manifest.append(_manifest_row(gse, gsm, "", "", gsm_result, None, availability, "", approval, gsm in selected_set, gsm_result["final_reasons"]))
            continue
        for srx in srx_values:
            srx_result = srx_results.get(srx)
            srr_values = sorted(set((srx_result or {}).get("sra_srr", []) + (srx_result or {}).get("ena_srr", [])))
            scope = (srx_result or {}).get("scope_disposition", "UNRESOLVED")
            if not srr_values:
                if gsm_result["eligibility"] == "NOT_ELIGIBLE":
                    approval = "EXCLUDED"
                elif gsm in selected_set and scope == "IN_SCOPE":
                    approval = "SELECTED_NO_SRR"
                elif gsm not in selected_set:
                    approval = "NOT_SELECTED"
                else:
                    approval = "WITHHELD"
                reasons = gsm_result["final_reasons"] + list((srx_result or {}).get("reasons", []))
                source_status = (srx_result or {}).get("source_status", {})
                availability = "NOT_AVAILABLE" if source_status and all(value == SOURCE_SUCCESS for value in source_status.values()) else "UNRESOLVED"
                manifest.append(_manifest_row(gse, gsm, srx, "", gsm_result, srx_result, availability, "", approval, gsm in selected_set, reasons))
                continue
            for srr in srr_values:
                availability = (srx_result or {}).get("availability", {}).get(srr, "UNRESOLVED")
                availability = {"FILE_FACTS_PRESENT": "AVAILABLE", "FILE_FACTS_ABSENT": "NOT_AVAILABLE", "UNKNOWN": "UNRESOLVED"}.get(availability, availability)
                layout = (srx_result or {}).get("layouts", {}).get(srr, "").strip().upper()
                if availability not in AVAILABILITY_STATES:
                    raise ValueError(f"invalid availability state: {availability}")
                reasons = list(gsm_result["final_reasons"]) + list((srx_result or {}).get("reasons", []))
                identity_confirmed = gsm_result["state"] == "CONFIRMED" and srx_result["state"] == "CONFIRMED" and srr not in conflicting_srrs
                if gsm_result["eligibility"] == "NOT_ELIGIBLE":
                    approval = "EXCLUDED"
                    reasons.append("ASSAY_NOT_ELIGIBLE")
                elif gsm_result["eligibility"] == "REVIEW_REQUIRED":
                    approval = "WITHHELD"
                    reasons.append("ASSAY_REVIEW_REQUIRED")
                elif gsm not in selected_set:
                    approval = "NOT_SELECTED"
                    reasons.append("GSM_NOT_SELECTED")
                elif scope == "OUT_OF_SCOPE":
                    approval = "EXCLUDED"
                    reasons.append("SRX_OUT_OF_SCOPE")
                elif scope == "UNRESOLVED":
                    approval = "WITHHELD"
                    reasons.append("SRX_SCOPE_UNRESOLVED")
                elif identity_confirmed:
                    approval = "APPROVED"
                    approved.add(srr)
                else:
                    approval = "WITHHELD"
                manifest.append(_manifest_row(gse, gsm, srx, srr, gsm_result, srx_result, availability, layout, approval, gsm in selected_set, reasons))

    approved_list = sorted(approved)
    selected_identity_conflict = any(row["selection_state"] == "SELECTED" and row["identity_state"] == "CONFLICT"
                                     and row['scope_disposition'] != 'OUT_OF_SCOPE' for row in manifest)
    freeze_allowed = bool(selected_set) and all(gsm_results[gsm]["eligibility"] == "ELIGIBLE" for gsm in selected_set) and not selected_identity_conflict
    top_level_result = "SUCCESS" if freeze_allowed else "STOPPED_FOR_REVIEW"
    top_level_reasons = [] if freeze_allowed else (["NO_SELECTED_GSM"] if not selected_set else ["SELECTED_GSM_NOT_ELIGIBLE"])
    if not selected and final_eligible:
        top_level_reasons.append("SELECTION_REQUIRED")
    return {
        "gse": gse,
        "gsm_results": gsm_results,
        "srx_results": srx_results,
        "srr_claims": {key: sorted(value) for key, value in srr_claims.items()},
        "conflicting_srrs": sorted(conflicting_srrs),
        "manifest": manifest,
        "approved_srrs": approved_list,
        "approved_population_frozen": freeze_allowed,
        "selected_population_frozen": freeze_allowed,
        "selected_gsms": sorted(selected),
        "final_eligible_gsms": final_eligible,
        "selection_mode": selection_mode or "",
        "selection_utc": selection_utc,
        "explicit_selection": explicit_selection,
        "top_level_result": top_level_result,
        "reason_codes": sorted(set(top_level_reasons)),
    }


def _manifest_row(gse, gsm, srx, srr, gsm_result, srx_result, availability, layout, approval, selected, reasons):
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
        "preliminary_eligibility": gsm_result["preliminary_eligibility"],
        "scope_disposition": (srx_result or {}).get("scope_disposition", "NOT_OBSERVED"),
        "gsm_srx_equality": gsm_result["equality"],
        "sra_ena_srr_equality": (srx_result or {}).get("equality", "MISSING"),
        "identity_state": identity_state,
        "availability_state": availability,
        "availability_reason": {
            "AVAILABLE": "PUBLIC_DIRECT_FASTQ",
            "NOT_AVAILABLE": "NO_PUBLIC_FASTQ_OBSERVED",
            "UNRESOLVED": "SOURCE_FACTS_INCOMPLETE",
            "CONFLICT": "SOURCE_FACT_CONFLICT",
        }.get(availability, "SOURCE_FACTS_INCOMPLETE"),
        "library_layout": layout,
        "selection_state": "SELECTED" if selected else "UNSELECTED",
        "approval_state": approval,
        "reason_codes": ";".join(sorted(set(reason for reason in reasons if reason))),
    }


def approved_bytes(accessions):
    if not accessions:
        return b""
    return ("\n".join(sorted(set(accessions))) + "\n").encode("ascii")


def approved_sha256(accessions):
    return hashlib.sha256(approved_bytes(accessions)).hexdigest()
