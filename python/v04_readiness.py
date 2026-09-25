"""Conservative v0.4 producer metadata and GSM readiness records.

This module deliberately owns only the two v0.4 records.  Identity,
expected-artifact, and delivery-completeness facts remain owned by their
existing modules and are supplied as inputs here.
"""

from __future__ import annotations

import csv
import pathlib
import re
from collections import defaultdict
from datetime import datetime, timezone


SCHEMA = "0.4.0-dev"
READINESS_PROFILE = "SOP_GEO_002_PRODUCER_READINESS_V0.4"

LIBRARY_METADATA_FIELDS = [
    "schema_version", "gse_accession", "gsm_accession", "srx_accession",
    "organism", "tax_id", "reference_context_status", "reference_text", "assembly_text",
    "preservation", "ffpe_status", "library_strategy", "library_source", "library_selection",
    "library_prep_text", "strandedness", "instrument_platform", "instrument_model",
    "declared_analysis_layout", "analysis_read_roles", "technical_read_roles",
    "index_read_context", "read_length_context", "sample_index_context",
    "molecular_umi_context", "molecular_umi_status", "cell_barcode_context",
    "adapter_context", "analysis_read_structure_status", "metadata_resolution_status",
    "reason_codes", "evidence_refs",
]

READINESS_FIELDS = [
    "schema_version", "gse_accession", "gsm_accession", "readiness_profile", "brs_ready",
    "delivery_completeness", "reference_context_status", "analysis_read_structure_status",
    "molecular_umi_context_status", "reason_codes", "supporting_record_refs", "evaluated_utc",
]

REASON_ORDER = [
    "DELIVERY_NOT_COMPLETE",
    "ORGANISM_CONTEXT_MISSING",
    "ORGANISM_CONTEXT_CONFLICT",
    "MIXED_ORGANISM_STRATEGY_UNRESOLVED",
    "ANALYSIS_READ_STRUCTURE_MISSING",
    "ANALYSIS_READ_STRUCTURE_CONFLICT",
    "UNSUPPORTED_ANALYSIS_READ_STRUCTURE",
    "ANALYSIS_FASTQ_ROLE_INCOMPLETE",
    "MOLECULAR_UMI_STRUCTURE_UNRESOLVED",
    "SOURCE_FAILURE_PREVENTS_READINESS_RESOLUTION",
]
_REASON_INDEX = {value: index for index, value in enumerate(REASON_ORDER)}

_KEY_VALUE = re.compile(r"^\s*([^:=：]+?)\s*[:=：]\s*(.*?)\s*$")
_WS = re.compile(r"\s+")


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ordered_reasons(values):
    unique = {value for value in values if value}
    return sorted(unique, key=lambda value: (_REASON_INDEX.get(value, len(REASON_ORDER)), value))


def _clean(value):
    return _WS.sub(" ", str(value or "").strip())


def _join(values):
    values = sorted({_clean(value) for value in values if _clean(value)})
    return ";".join(values)


def _norm_key(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value or "").lower()).strip("_")


def _field_key(field_name):
    name = str(field_name or "").lower()
    return _norm_key(name.replace("!sample_", "").replace("!series_", ""))


def _explicit_values(geo_rows, aliases):
    aliases = {_norm_key(alias) for alias in aliases}
    result = []
    for row in geo_rows:
        field = _field_key(row.get("field_name", ""))
        raw = _clean(row.get("value", ""))
        if field in aliases and raw:
            result.append((raw, f"metadata_evidence.tsv:{row.get('gsm_accession','')}:{row.get('field_name','')}:{row.get('occurrence_index','')}"))
            continue
        if field not in {"characteristics_ch1", "description", "extract_protocol_ch1", "treatment_protocol_ch1", "growth_protocol_ch1", "sample_protocol"}:
            continue
        match = _KEY_VALUE.match(raw)
        if match and _norm_key(match.group(1)) in aliases and match.group(2):
            result.append((match.group(2), f"metadata_evidence.tsv:{row.get('gsm_accession','')}:{row.get('field_name','')}:{row.get('occurrence_index','')}"))
    return result


def _structured_values(geo_rows, aliases):
    """Read only explicit key:value assertions from deposited text fields."""
    aliases = {_norm_key(alias) for alias in aliases}
    fields = {"characteristics_ch1", "description", "extract_protocol_ch1",
              "treatment_protocol_ch1", "growth_protocol_ch1", "sample_protocol"}
    result = []
    for row in geo_rows:
        if _field_key(row.get("field_name", "")) not in fields:
            continue
        raw = _clean(row.get("value", ""))
        match = _KEY_VALUE.match(raw)
        if match and _norm_key(match.group(1)) in aliases and match.group(2):
            result.append((match.group(2), f"metadata_evidence.tsv:{row.get('gsm_accession','')}:{row.get('field_name','')}:{row.get('occurrence_index','')}"))
    return result


def _fact_values(facts, names):
    names = {_norm_key(name) for name in names}
    result = []
    for fact in facts:
        for key, value in fact.items():
            if _norm_key(key) in names and _clean(value):
                provenance = fact.get("provenance", {})
                source = fact.get("source_system", "UNKNOWN")
                record = provenance.get("record_type", "technical")
                result.append((_clean(value), f"{source}:{record}:{provenance.get('record_index','')}"))
    return result


def _text_values(geo_rows, facts, fields):
    """Read raw deposited text for explicit-declaration scanning.

    Unlike ``_explicit_values`` this keeps the whole sentence, so a direction
    declaration embedded in a preparation protocol is visible without treating
    a bare kit name as knowledge.
    """
    aliases = {_norm_key(field) for field in fields}
    result = []
    for row in geo_rows:
        if _field_key(row.get("field_name", "")) in aliases:
            raw = _clean(row.get("value", ""))
            if raw:
                result.append((raw, f"metadata_evidence.tsv:{row.get('gsm_accession','')}:{row.get('field_name','')}:{row.get('occurrence_index','')}"))
    for fact in facts:
        provenance = fact.get("provenance", {})
        source = fact.get("source_system", "UNKNOWN")
        record = provenance.get("record_type", "technical")
        for key, value in fact.items():
            if _norm_key(key) in aliases and _clean(value):
                result.append((_clean(value), f"{source}:{record}:{provenance.get('record_index','')}"))
    return result


def _dedupe_pairs(values):
    seen = set()
    result = []
    for value, ref in values:
        key = _clean(value)
        if key and key not in seen:
            result.append((key, ref))
            seen.add(key)
    return result


def _resolve_source_field(primary, supplementary):
    primary = _dedupe_pairs(primary)
    supplementary = _dedupe_pairs(supplementary)
    primary_values = {_norm_key(value) for value, _ in primary}
    supplementary_values = {_norm_key(value) for value, _ in supplementary}
    conflict = len(primary_values) > 1 or (primary_values and supplementary_values - primary_values)
    if conflict:
        return "", True, primary + supplementary
    chosen = primary or supplementary
    return (chosen[0][0] if chosen else ""), False, chosen


def _resolve_organism_context(sample, geo, sra, ena):
    """Resolve GEO-primary organism context without hiding positive conflicts."""
    direct_geo_pairs = []
    if sample.get("organism"):
        direct_geo_pairs.append((sample["organism"], f"sample_metadata.tsv:{sample.get('gsm_accession','')}:organism"))
    direct_geo_pairs += [pair for row in geo for pair in _explicit_values([row], ("organism_ch1", "organism", "scientific_name"))
                         if _field_key(row.get("field_name", "")) not in {"characteristics_ch1", "description", "extract_protocol_ch1", "treatment_protocol_ch1", "growth_protocol_ch1", "sample_protocol"}]
    structured_geo_pairs = _structured_values(geo, ("organism", "scientific_name"))
    geo_pairs = direct_geo_pairs + structured_geo_pairs
    supplementary_pairs = _fact_values(sra + ena, ("organism", "scientific_name"))

    tax_pairs = []
    if sample.get("tax_id"):
        tax_pairs.append((sample["tax_id"], f"sample_metadata.tsv:{sample.get('gsm_accession','')}:tax_id"))
    tax_pairs += _explicit_values(geo, ("taxid_ch1", "tax_id", "taxid"))
    tax_pairs += _fact_values(sra + ena, ("tax_id", "taxid"))

    geo_pairs = _dedupe_pairs(geo_pairs)
    supplementary_pairs = _dedupe_pairs(supplementary_pairs)
    tax_pairs = _dedupe_pairs(tax_pairs)
    refs = [ref for _, ref in geo_pairs + supplementary_pairs + tax_pairs]
    direct_geo_pairs = _dedupe_pairs(direct_geo_pairs)
    structured_geo_pairs = _dedupe_pairs(structured_geo_pairs)
    geo_values = {_norm_key(value) for value, _ in geo_pairs}
    direct_values = {_norm_key(value) for value, _ in direct_geo_pairs}
    structured_values = {_norm_key(value) for value, _ in structured_geo_pairs}
    supplementary_values = {_norm_key(value) for value, _ in supplementary_pairs}
    tax_values = {_norm_key(value) for value, _ in tax_pairs}
    organism = geo_pairs[0][0] if geo_pairs else (supplementary_pairs[0][0] if supplementary_pairs else "")
    tax_id = tax_pairs[0][0] if tax_pairs else ""

    if len(tax_values) > 1:
        return organism, "", "CONFLICT", ["ORGANISM_CONTEXT_CONFLICT"], refs
    if len(direct_values) > 1:
        return organism, tax_id, "CONFLICT", ["ORGANISM_CONTEXT_CONFLICT"], refs
    if direct_values and structured_values - direct_values:
        return organism, tax_id, "CONFLICT", ["ORGANISM_CONTEXT_CONFLICT"], refs
    if not direct_values and len(structured_values) > 1 and len(tax_values) != 1:
        return organism, tax_id, "MIXED_UNRESOLVED", ["MIXED_ORGANISM_STRATEGY_UNRESOLVED"], refs
    if geo_values and supplementary_values - geo_values and len(tax_values) != 1:
        return organism, tax_id, "CONFLICT", ["ORGANISM_CONTEXT_CONFLICT"], refs
    if not geo_values and len(supplementary_values) > 1 and len(tax_values) != 1:
        return organism, tax_id, "MIXED_UNRESOLVED", ["MIXED_ORGANISM_STRATEGY_UNRESOLVED"], refs
    if not organism and not tax_id:
        return "", "", "MISSING", ["ORGANISM_CONTEXT_MISSING"], refs
    return organism, tax_id, "RESOLVED", [], refs


def _normalize_strandedness(values):
    normalized = set()
    refs = []
    for value, ref in _dedupe_pairs(values):
        text = _norm_key(value)
        if text in {"forward", "forward_stranded", "fr", "sense"}:
            normalized.add("FORWARD")
        elif text in {"reverse", "reverse_stranded", "rf", "antisense"}:
            normalized.add("REVERSE")
        elif text in {"unstranded", "non_stranded", "non_directional", "not_stranded"}:
            normalized.add("UNSTRANDED")
        else:
            normalized.add("UNKNOWN")
        refs.append(ref)
    if not values:
        return "UNKNOWN", refs
    if len(normalized - {"UNKNOWN"}) > 1 or ("UNKNOWN" in normalized and len(normalized) > 1):
        return "CONFLICT", refs
    return next(iter(normalized)), refs


def _normalize_ffpe(values):
    states = set()
    raw = []
    for value, _ in values:
        text = _norm_key(value)
        raw.append(value)
        if text in {"yes", "true", "present", "ffpe", "formalin_fixed_paraffin_embedded"} or "ffpe" in text:
            states.add("PRESENT")
        elif text in {"no", "false", "absent", "not_ffpe"}:
            states.add("ABSENT")
        else:
            states.add("UNKNOWN")
    if not states:
        return "UNKNOWN", ""
    if len(states - {"UNKNOWN"}) > 1:
        return "CONFLICT", _join(raw)
    return next(iter(states)), _join(raw)


def _umi_status(values):
    """Classify declared UMI facts into distinct presence states.

    Returned states keep explicit absence (``ABSENT``) separate from a missing
    statement (``NOT_REPORTED``) and from a genuine conflicting declaration, as
    required by the settled producer semantics.  An analysis-only statement
    ("no UMI-based deduplication") describes processing, not the physical
    library, so it must not collapse to explicit absence.
    """
    if not values:
        return "NOT_REPORTED", ""
    normalized = {_norm_key(value) for value, _ in values}
    if len(normalized) > 1:
        return "CONFLICT", _join(value for value, _ in values)
    text = " ".join(value.lower() for value, _ in values)
    if re.search(r"\bno\s+umi[\s-]*(?:based|dedup|extract|trim|collaps|process|analys|filter|remov)", text):
        return "NOT_REPORTED", _join(value for value, _ in values)
    absence = (
        _norm_key(text) in {"not_used", "no", "none", "absent", "false", "not_present", "without", "no_umi", "without_umi", "umi_absent", "umi_not_used"}
        or re.search(r"\b(?:no|without|absent|none)\b[^.;:]{0,24}\b(?:umi|molecular\s*barcode|molecular\s*umi)\b", text)
        or re.search(r"\b(?:umi|molecular\s*barcode|molecular\s*umi)\b[^.;:]{0,24}\b(?:absent|none|no|not\s+used|not\s+present|without|false)\b", text)
    )
    if absence:
        return "ABSENT", _join(value for value, _ in values)
    resolved = bool(re.search(r"\b(r1|r2|read\s*[12])\b", text) and re.search(r"\b\d+\s*(bp|base|bases|nt|cycle|cycles)\b", text))
    return ("PRESENT_RESOLVED" if resolved else "PRESENT_UNRESOLVED", _join(value for value, _ in values))


_STRAND_ALTERNATIVE = re.compile(
    r"\beither\b.{0,120}\b(?:directional|stranded)\b.{0,80}\bor\b.{0,120}\b(?:directional|stranded)\b", re.I)
_STRAND_NEGATIVE = re.compile(
    r"\b(?:unstranded|non[- ]?(?:stranded|directional|strand[- ]specific)|not\s+(?:stranded|directional|strand[- ]specific))\b", re.I)
_STRAND_POSITIVE = re.compile(r"\b(?:stranded|strand[- ]specific|directional)\b", re.I)
_STRAND_TEXT_FIELDS = ("extract_protocol_ch1", "sample_protocol", "treatment_protocol_ch1",
                       "growth_protocol_ch1", "description", "library_prep",
                       "library_construction_protocol", "design_description", "title")
_STRAND_DUTP_PROCESS = re.compile(
    r"\bsecond[- ]strand\b.{0,90}\bdUTP\b|\bdUTP\b.{0,90}\bsecond[- ]strand\b", re.I)
_STRAND_UDG_PROCESS = re.compile(
    r"\b(?:treated\s+with\s+(?:the\s+)?UDG|uracil[- ]DNA\s+glycosylase|UDG\s+(?:treatment|digestion))\b"
    r"|\b(?:dUTP|uracil)[- ](?:marked|containing)\b.{0,100}\b(?:not\s+amplif|degrad|digest|remov)", re.I)


def _declared_strand_direction(values):
    """Expand declared direction text into canonical direction tokens.

    Only explicit direction declarations count.  ``single/double-stranded``
    describes a synthesis state, not library direction; an unselected
    either/or directional-versus-non-directional workflow is not two asserted
    declarations; and a kit name alone never assigns forward/reverse.  A
    stranded declaration without an explicit forward/reverse convention stays
    an unresolved orientation, which normalizes to ``UNKNOWN`` downstream.
    """
    result = []
    for value, ref in values:
        text = re.sub(r"\b(?:single|double)[ -]+stranded\b", "DNA synthesis state", str(value or ""), flags=re.I)
        if _STRAND_ALTERNATIVE.search(text):
            continue
        if _STRAND_NEGATIVE.search(text):
            result.append(("unstranded", ref))
        elif _STRAND_POSITIVE.search(text):
            result.append(("stranded", ref))
        elif _STRAND_DUTP_PROCESS.search(text) and _STRAND_UDG_PROCESS.search(text):
            result.append(("stranded", ref))
    return result


def _layout_facts(manifest_rows, srx, facts):
    values = {str(row.get("library_layout", "")).strip().upper() for row in manifest_rows if row.get("srx_accession") == srx and row.get("library_layout")}
    values.update(str(value).strip().upper() for value, _ in _fact_values(facts, ("library_layout",)))
    values.discard("")
    if values == {"SINGLE"}:
        return "SINGLE", "SINGLE", "RESOLVED"
    if values == {"PAIRED"}:
        return "PAIRED", "R1;R2", "RESOLVED"
    if not values:
        return "", "", "UNRESOLVED"
    return ";".join(sorted(values)), "", "CONFLICT"


def build_library_metadata(gse, samples_meta, geo_evidence, sra_facts_by_srx, ena_facts_by_srx,
                           identity_evidence, manifest_rows):
    """Build one normalized row per selected GSM and in-scope SRX."""
    samples = {row.get("gsm_accession", ""): row for row in samples_meta}
    geo_by_gsm = defaultdict(list)
    for row in geo_evidence:
        geo_by_gsm[row.get("gsm_accession", "")].append(row)
    selected = {}
    for row in manifest_rows:
        if row.get("selection_state") == "SELECTED" and row.get("scope_disposition") == "IN_SCOPE" and row.get("srx_accession"):
            selected[(row.get("gsm_accession", ""), row.get("srx_accession", ""))] = row
    rows = []
    for (gsm, srx), manifest in sorted(selected.items()):
        sample = samples.get(gsm, {})
        geo = geo_by_gsm[gsm]
        sra = list(sra_facts_by_srx.get(srx, []))
        ena = list(ena_facts_by_srx.get(srx, []))
        all_facts = sra + ena
        refs = []
        reasons = []

        organism, tax_id, reference_status, organism_reasons, organism_refs = _resolve_organism_context(
            sample, geo, sra, ena)
        reasons.extend(organism_reasons)
        refs.extend(organism_refs)

        reference_values = []
        reference_values += [(sample.get("reference_text", ""), f"sample_metadata.tsv:{gsm}:reference_text")]
        reference_values += _explicit_values(geo, ("reference", "reference_genome", "genome_reference"))
        assembly_values = []
        assembly_values += [(sample.get("assembly_text", ""), f"sample_metadata.tsv:{gsm}:assembly_text")]
        assembly_values += _explicit_values(geo, ("assembly", "genome_build", "genome_assembly"))

        preservation_values = []
        preservation_values += [(sample.get("preservation", ""), f"sample_metadata.tsv:{gsm}:preservation")]
        preservation_values += _explicit_values(geo, ("preservation", "storage", "tissue_preservation"))
        ffpe_values = []
        ffpe_values += [(sample.get("ffpe_status", ""), f"sample_metadata.tsv:{gsm}:ffpe_status")]
        ffpe_values += _explicit_values(geo, ("ffpe", "ffpe_status", "formalin_fixed_paraffin_embedded"))

        library_strategy, strategy_conflict, strategy_evidence = _resolve_source_field(
            _fact_values(sra, ("library_strategy",)), _fact_values(ena, ("library_strategy",)))
        library_source, source_conflict, source_evidence = _resolve_source_field(
            _fact_values(sra, ("library_source",)), _fact_values(ena, ("library_source",)))
        library_selection, selection_conflict, selection_evidence = _resolve_source_field(
            _fact_values(sra, ("library_selection",)), _fact_values(ena, ("library_selection",)))
        if strategy_conflict or source_conflict or selection_conflict:
            reasons.append("ANALYSIS_READ_STRUCTURE_CONFLICT")
        refs.extend(ref for _, ref in strategy_evidence + source_evidence + selection_evidence)

        prep_values = _explicit_values(geo, ("library_prep", "library_preparation", "library_construction"))
        prep_values += _fact_values(sra + ena, ("library_prep", "library_preparation", "library_construction_protocol"))
        stranded_values = _explicit_values(geo, ("strandedness", "strand_specificity", "strand"))
        stranded_values += _fact_values(all_facts, ("strandedness", "strand_specificity"))
        stranded_text = _text_values(geo, all_facts, _STRAND_TEXT_FIELDS)
        strandedness, stranded_refs = _normalize_strandedness(stranded_values + _declared_strand_direction(stranded_text))
        refs.extend(stranded_refs)

        layout, roles, read_status = _layout_facts(manifest_rows, srx, all_facts)
        explicit_roles = _explicit_values(geo, ("analysis_read_role", "analysis_read_roles", "read_role", "read_roles"))
        explicit_roles += _fact_values(all_facts, ("analysis_read_role", "analysis_read_roles", "read_role", "read_roles"))
        role_tokens = sorted({token.upper() for value, _ in explicit_roles for token in re.split(r"[;,|/ ]+", value) if token})
        analysis_tokens = [token for token in role_tokens if token in {"SINGLE", "R1", "R2", "R3", "R4", "R5"}]
        if len(set(analysis_tokens)) > 2 or any(token not in {"SINGLE", "R1", "R2"} for token in analysis_tokens):
            roles = ";".join(analysis_tokens)
            read_status = "UNSUPPORTED"
        if read_status != "RESOLVED":
            reasons.append("ANALYSIS_READ_STRUCTURE_MISSING" if read_status == "UNRESOLVED" else "ANALYSIS_READ_STRUCTURE_CONFLICT")
        technical_roles = _explicit_values(geo, ("technical_read", "technical_reads", "read_class", "read_type"))
        technical_roles += _fact_values(all_facts, ("technical_read", "technical_reads", "read_class", "read_type"))
        index_values = _explicit_values(geo, ("i1", "i2", "index_read", "index_reads", "demultiplexing_read"))
        index_values += _fact_values(all_facts, ("i1", "i2", "index_read", "index_reads"))
        read_lengths = _explicit_values(geo, ("read_length", "read_lengths", "read_size"))
        read_lengths += _fact_values(all_facts, ("read_length", "read_lengths", "spot_length"))
        sample_index = _explicit_values(geo, ("sample_index", "sample_indices", "index_barcode"))
        umi_values = _explicit_values(geo, ("umi", "molecular_umi", "molecular_barcode"))
        umi_values += _fact_values(all_facts, ("umi", "molecular_umi", "molecular_barcode"))
        cell_barcode = _explicit_values(geo, ("cell_barcode", "cell_barcode_sequence"))
        adapter = _explicit_values(geo, ("adapter", "adapter_context", "adapter_sequence"))
        umi_status, umi_context = _umi_status(umi_values)
        if umi_status in {"PRESENT_UNRESOLVED", "CONFLICT"}:
            reasons.append("MOLECULAR_UMI_STRUCTURE_UNRESOLVED")

        failure_refs = [
            f"identity_evidence.tsv:record_accession={row.get('record_accession','')}:observation_kind={row.get('observation_kind','')}"
            for row in identity_evidence
            if row.get("observation_kind") in {"TEMPORARY_UNAVAILABLE", "RESTRICTED", "WITHDRAWN"}
            and row.get("record_accession") in {gsm, srx}
        ]
        refs.extend(failure_refs)
        source_failure = bool(failure_refs)
        source_failure_blocks = source_failure and (reference_status in {"MISSING", "MIXED_UNRESOLVED", "SOURCE_FAILURE_UNRESOLVED"}
                                                     or read_status != "RESOLVED")
        if source_failure_blocks:
            reasons.append("SOURCE_FAILURE_PREVENTS_READINESS_RESOLUTION")
            if reference_status == "MISSING":
                reference_status = "SOURCE_FAILURE_UNRESOLVED"

        raw_refs = [ref for _, ref in prep_values + preservation_values + ffpe_values + technical_roles + index_values + read_lengths + sample_index + umi_values + cell_barcode + adapter]
        refs.extend(raw_refs)
        row = {
            "schema_version": SCHEMA, "gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx,
            "organism": organism, "tax_id": tax_id, "reference_context_status": reference_status,
            "reference_text": _join([value for value, _ in reference_values]),
            "assembly_text": _join([value for value, _ in assembly_values]),
            "preservation": _join([value for value, _ in preservation_values]),
            "ffpe_status": _normalize_ffpe(ffpe_values)[0],
            "library_strategy": library_strategy, "library_source": library_source, "library_selection": library_selection,
            "library_prep_text": _join([value for value, _ in prep_values]),
            "strandedness": strandedness,
            "instrument_platform": _join([value for value, _ in _fact_values(all_facts, ("instrument_platform", "platform"))]),
            "instrument_model": _join([value for value, _ in _fact_values(all_facts, ("instrument_model", "instrument"))]),
            "declared_analysis_layout": layout, "analysis_read_roles": roles,
            "technical_read_roles": _join([value for value, _ in technical_roles]),
            "index_read_context": _join([value for value, _ in index_values]),
            "read_length_context": _join([value for value, _ in read_lengths]),
            "sample_index_context": _join([value for value, _ in sample_index]),
            "molecular_umi_context": umi_context, "molecular_umi_status": umi_status,
            "cell_barcode_context": _join([value for value, _ in cell_barcode]),
            "adapter_context": _join([value for value, _ in adapter]),
            "analysis_read_structure_status": read_status,
            "metadata_resolution_status": "CONFLICT" if reference_status == "CONFLICT" or any(reason.endswith("CONFLICT") for reason in reasons) else "UNRESOLVED" if source_failure_blocks or reference_status in {"MISSING", "MIXED_UNRESOLVED", "SOURCE_FAILURE_UNRESOLVED"} else "RESOLVED",
            "reason_codes": ";".join(ordered_reasons(reasons)),
            "evidence_refs": ";".join(sorted(set(refs))),
        }
        rows.append(row)
    return rows


def write_tsv(path, fields, rows):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})
    temporary.replace(path)


def _readiness_reason(status, fallback):
    if status == "CONFLICT":
        return fallback + "_CONFLICT"
    if status in {"MISSING", "SOURCE_FAILURE_UNRESOLVED"}:
        return fallback + "_MISSING" if status == "MISSING" else "SOURCE_FAILURE_PREVENTS_READINESS_RESOLUTION"
    if status == "MIXED_UNRESOLVED":
        return "MIXED_ORGANISM_STRATEGY_UNRESOLVED"
    return ""


def _role_set(value):
    return {token.strip().upper() for token in re.split(r"[;,|/ ]+", str(value or "")) if token.strip()}


def build_sample_readiness(selected_gsms, library_rows, completeness_rows, expected_rows, evaluated_utc=None):
    """Compute selected-GSM producer readiness from terminal canonical records."""
    evaluated_utc = evaluated_utc or utc_now()
    selected_gsms = sorted(set(selected_gsms))
    gse_rows = [row for row in completeness_rows if row.get("entity_level") == "GSE"]
    if len(gse_rows) != 1 or not gse_rows[0].get("entity_accession"):
        raise ValueError("delivery completeness must contain exactly one non-empty GSE entity row")
    gse_accession = gse_rows[0]["entity_accession"]
    gsm_completeness = {row.get("entity_accession", ""): row for row in completeness_rows if row.get("entity_level") == "GSM"}
    by_gsm = defaultdict(list)
    for row in library_rows:
        by_gsm[row.get("gsm_accession", "")].append(row)
    expected_by_gsm = defaultdict(list)
    for row in expected_rows:
        expected_by_gsm[row.get("gsm_accession", "")].append(row)
    result = []
    for gsm in selected_gsms:
        completeness = gsm_completeness.get(gsm, {}).get("completeness", "UNRESOLVED")
        rows = sorted(by_gsm.get(gsm, []), key=lambda row: row.get("srx_accession", ""))
        reasons = []
        if completeness != "COMPLETE":
            reasons.append("DELIVERY_NOT_COMPLETE")
        reference_statuses = {row.get("reference_context_status", "MISSING") for row in rows}
        if not rows:
            reference_status = "MISSING"
            reasons.append("ORGANISM_CONTEXT_MISSING")
            read_status = "UNRESOLVED"
            reasons.append("ANALYSIS_READ_STRUCTURE_MISSING")
            umi_status = "NOT_REPORTED"
        else:
            if "CONFLICT" in reference_statuses:
                reference_status = "CONFLICT"
            elif "MIXED_UNRESOLVED" in reference_statuses:
                reference_status = "MIXED_UNRESOLVED"
            elif "SOURCE_FAILURE_UNRESOLVED" in reference_statuses:
                reference_status = "SOURCE_FAILURE_UNRESOLVED"
            elif reference_statuses == {"RESOLVED"}:
                reference_status = "RESOLVED"
            else:
                reference_status = "MISSING"
            reason = _readiness_reason(reference_status, "ORGANISM_CONTEXT")
            if reason:
                reasons.append(reason)
            if any(row.get("metadata_resolution_status") == "UNRESOLVED" or
                   "SOURCE_FAILURE_PREVENTS_READINESS_RESOLUTION" in row.get("reason_codes", "").split(";")
                   for row in rows):
                reasons.append("SOURCE_FAILURE_PREVENTS_READINESS_RESOLUTION")
            read_statuses = {row.get("analysis_read_structure_status", "UNRESOLVED") for row in rows}
            if "CONFLICT" in read_statuses:
                read_status = "CONFLICT"
            elif "UNSUPPORTED" in read_statuses:
                read_status = "UNSUPPORTED"
            elif "UNRESOLVED" in read_statuses:
                read_status = "UNRESOLVED"
            else:
                read_status = "RESOLVED"
            if read_status == "CONFLICT":
                reasons.append("ANALYSIS_READ_STRUCTURE_CONFLICT")
            elif read_status == "UNSUPPORTED":
                reasons.append("UNSUPPORTED_ANALYSIS_READ_STRUCTURE")
            elif read_status != "RESOLVED":
                reasons.append("ANALYSIS_READ_STRUCTURE_MISSING")
            umi_statuses = {row.get("molecular_umi_status", "NOT_REPORTED") for row in rows}
            if "CONFLICT" in umi_statuses:
                umi_status = "CONFLICT"
            elif "PRESENT_UNRESOLVED" in umi_statuses:
                umi_status = "PRESENT_UNRESOLVED"
            elif "PRESENT_RESOLVED" in umi_statuses:
                umi_status = "PRESENT_RESOLVED"
            elif umi_statuses == {"ABSENT"}:
                umi_status = "ABSENT"
            elif umi_statuses == {"NOT_REPORTED"}:
                umi_status = "NOT_REPORTED"
            elif umi_statuses <= {"ABSENT", "NOT_REPORTED"}:
                umi_status = "MIXED_ABSENT_AND_NOT_REPORTED"
            else:
                umi_status = "NOT_REPORTED"
            # A present-but-unresolved UMI structure is a per-unit limitation
            # reported in molecular_umi_context_status, not a universal BRS
            # start-up rejection: unrelated complete units stay READY and BRS
            # verifies the structure on the actual FASTQs.
        if completeness == "COMPLETE" and expected_by_gsm.get(gsm):
            expected_roles_by_srx = defaultdict(set)
            for expected in expected_by_gsm[gsm]:
                expected_roles_by_srx[expected.get("srx_accession", "")].add(expected.get("artifact_role", "").upper())
            for library in rows:
                expected_roles = expected_roles_by_srx.get(library.get("srx_accession", ""), set())
                if not expected_roles and "" in expected_roles_by_srx:
                    expected_roles = expected_roles_by_srx[""]
                declared_roles = _role_set(library.get("analysis_read_roles", ""))
                if not expected_roles or not declared_roles or expected_roles != declared_roles:
                    reasons.append("ANALYSIS_FASTQ_ROLE_INCOMPLETE")
                    break
        reasons = ordered_reasons(reasons)
        refs = [f"gsm_selection.tsv:gsm_accession={gsm}", f"delivery_completeness.tsv:entity_level=GSM,entity_accession={gsm}"]
        refs.extend(f"library_metadata.tsv:gsm_accession={gsm},srx_accession={row.get('srx_accession','')}" for row in rows)
        refs.append(f"expected_artifacts.tsv:gsm_accession={gsm}" if expected_by_gsm.get(gsm) else "expected_artifacts.tsv:none")
        result.append({
            "schema_version": SCHEMA, "gse_accession": gse_accession,
            "gsm_accession": gsm, "readiness_profile": READINESS_PROFILE,
            "brs_ready": "YES" if not reasons else "NO", "delivery_completeness": completeness,
            "reference_context_status": reference_status, "analysis_read_structure_status": read_status,
            "molecular_umi_context_status": umi_status, "reason_codes": ";".join(reasons) if reasons else "NONE",
            "supporting_record_refs": ";".join(refs), "evaluated_utc": evaluated_utc,
        })
    return result


def write_sample_readiness(path, rows):
    write_tsv(path, READINESS_FIELDS, sorted(rows, key=lambda row: row.get("gsm_accession", "")))
