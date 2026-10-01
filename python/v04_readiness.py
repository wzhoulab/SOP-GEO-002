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
    "rna_selection_context", "library_prep_text", "strandedness", "instrument_platform", "instrument_model",
    "declared_analysis_layout", "analysis_read_roles", "technical_read_roles",
    "index_read_context", "read_length_context", "sample_index_context",
    "molecular_umi_context", "molecular_umi_status", "molecular_umi_structure", "cell_barcode_context",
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


def _dedupe_pairs(values):
    """Collapse identical text while keeping every real source reference.

    Duplicate wording is one semantic assertion, but it may have been deposited
    in several retained records (for example two GEO occurrences and a linked
    SRA fact).  All origins are retained so a consumer can resolve each one.
    """
    order = []
    refs_by_value = {}
    for value, ref in values:
        key = _clean(value)
        if not key:
            continue
        if key not in refs_by_value:
            refs_by_value[key] = []
            order.append(key)
        for token in str(ref or "").split(";"):
            if token and token not in refs_by_value[key]:
                refs_by_value[key].append(token)
    return [(key, ";".join(sorted(refs_by_value[key]))) for key in order]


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
    """Merge declared strand facts by meaning, keeping use distinct from direction.

    ``FORWARD``/``REVERSE``/``UNSTRANDED`` are explicit orientation declarations.
    A bare stranded/directional/strand-specific declaration establishes strand
    use but not orientation, so it is compatible with exactly one explicit
    orientation instead of manufacturing a conflict.  A genuine conflict is two
    opposing orientations, or an explicit unstranded declaration opposed by
    either a stranded use or a definite orientation.
    """
    normalized = set()
    refs = []
    for value, ref in _dedupe_pairs(values):
        text = _norm_key(value)
        if text in {"forward", "forward_stranded", "fr", "sense"}:
            normalized.add("FORWARD")
        elif text in {"reverse", "reverse_stranded", "rf", "antisense"}:
            normalized.add("REVERSE")
        elif text in {"unstranded", "non_stranded", "non_directional", "not_stranded",
                      "not_directional", "non_strand_specific", "not_strand_specific"}:
            normalized.add("UNSTRANDED")
        elif text in {"stranded", "strand_specific", "directional", "stranded_directional"}:
            normalized.add("STRANDED_USE")
        else:
            normalized.add("UNKNOWN")
        refs.append(ref)
    if not values:
        return "UNKNOWN", refs
    definite = normalized - {"UNKNOWN", "STRANDED_USE"}
    if len(definite) > 1:
        return "CONFLICT", refs
    if definite == {"UNSTRANDED"} and "STRANDED_USE" in normalized:
        return "CONFLICT", refs
    if definite:
        return next(iter(definite)), refs
    return "UNKNOWN", refs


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


_UMI_ABSENCE_TOKENS = {"not_used", "no", "none", "absent", "false", "not_present", "without",
                       "no_umi", "without_umi", "umi_absent", "umi_not_used", "not_applicable_no_umi"}
_UMI_ABSENCE_PATTERN = re.compile(
    r"\b(?:no|without)\s+(?:umis?|unique molecular identifiers?)\b"
    r"|\bumis?\s*[:=]\s*(?:none|no|not used)\b"
    r"|\bumis?\s+(?:were |was )?not (?:used|added|incorporated)\b"
    r"|\b(?:molecular barcode|molecular umi)\s*[:=]?\s*(?:none|no|not used|absent)\b", re.I)
_UMI_ANALYSIS_GUARD = re.compile(
    r"\bno\s+umi[\s-]*(?:based|dedup|extract|trim|collaps|process|analys|filter|remov)", re.I)
_UMI_KEYWORD = re.compile(r"\bumis?\b|unique molecular (?:identifier|barcode)s?|molecular barcode", re.I)
_UMI_UNKNOWN_TOKENS = {"unknown", "not_reported", "unreported", "unspecified", "not_specified",
                       "undetermined", "not_available", "na", "n_a"}
_UMI_UNKNOWN_PRESENCE = re.compile(
    r"\bumis?\b\s*[:=]?\s*(?:unknown|unspecified|undetermined|not (?:reported|specified|available)|unreported)\b", re.I)
_UMI_UNKNOWN_STRUCTURE = re.compile(
    r"\bunknown\s+(?:length|size|position|sequence|structure|sequence context|barcode)\b", re.I)
_UMI_LENGTH = re.compile(r"(?<![\w.+-])(\d+)\s*(?:bp|base|bases|nt|nucleotides|cycles)\b", re.I)
_UMI_NAME_LENGTH = re.compile(r"(?<![\w.+-])(\d+)\s*(?:bp|base|bases|nt|nucleotides|cycles|characters)\b", re.I)
_UMI_READ = re.compile(r"\b(?:r|read\s*)([12])\b", re.I)
_UMI_FIRST_READ = re.compile(r"\bfirst\s+read\b", re.I)
_UMI_FIVE_PRIME_END = re.compile(r"\b5\s*['\u2019]?\s*[- ]?\s*(?:end|terminus|terminal)\b", re.I)
_UMI_THREE_PRIME_END = re.compile(r"\b3\s*['\u2019]?\s*[- ]?\s*(?:end|terminus|terminal)\b", re.I)
_UMI_ALTERNATIVE = re.compile(r"\b(?:either|or)\b", re.I)
_UMI_READ_NAME = re.compile(r"\bread\s*name\b|\bfastq\s*(?:read\s*)?name\b|\bheader\b", re.I)
_UMI_NAME_START = re.compile(r"\b(?:first|start|prefix|beginning)\b", re.I)
_UMI_NAME_END = re.compile(r"\b(?:last|end|suffix|terminal)\b", re.I)
_UMI_INDEX_READ = re.compile(r"\b(?:i[0-9]+|index)\s*reads?\b", re.I)
_UMI_TRANSFER = re.compile(
    r"\b(?:moved|transferred|added|appended|copied|inserted|placed|written|incorporated)\b"
    r".{0,60}?\b(?:read\s*name|header|r[12]\b|read\s*[12]\b|fastq)\b", re.I)
_UMI_DELIVERED_FASTQ = re.compile(
    r"\b(?:submitted|deposited|delivered|uploaded|archived)\s+(?:[\w-]+\s+){0,2}fastq\b"
    r"|\bfastq\s+files?\s+(?:submitted|deposited|delivered|uploaded|archived)\b", re.I)
_UMI_NON_ASSERTION = re.compile(
    r"\b(?:not|never|no|without|if|unless|may|might|could|would|either|or)\b"
    r"|\bduring\s+(?:our\s+)?analysis\b|\bfor\s+(?:our\s+)?analysis\b", re.I)


def _umi_clause(text):
    """Return the clause(s) that actually describe the UMI."""
    text = str(text or "")
    if not _UMI_KEYWORD.search(text):
        # A bare value under a UMI key (``present``/``unknown``/``R1 8bp``).
        return [text]
    return [clause for clause in re.split(r"(?<=[.;])\s+|\n+", text)
            if _UMI_KEYWORD.search(clause)] or [text]


def _umi_read_tokens(clause):
    """The explicit analysis reads a clause binds its UMI structure to."""
    reads = {f"R{match.group(1)}" for match in _UMI_READ.finditer(clause)}
    if _UMI_FIRST_READ.search(clause):
        reads.add("R1")
    return sorted(reads)


def _umi_position(clause):
    """Resolve an explicit inline boundary; 5'/3' ends never infer from ``end``."""
    positions = set()
    if _UMI_FIVE_PRIME_END.search(clause):
        positions.add("start")
    if _UMI_THREE_PRIME_END.search(clause):
        positions.add("end")
    text = re.sub(r"\b[35]\s*['\u2019]?\s*[- ]?\s*(?:end|terminus|terminal)\b", " ", clause, flags=re.I)
    # "first read" names R1, not the UMI boundary. First/last must modify
    # the bounded length expression, not some other operation in the sentence.
    positions.update(match.group(1).lower() for match in re.finditer(r"\b(start|end)\b", text, re.I))
    for match in re.finditer(r"\b(first|last)\s+(\d+\s*(?:bp|bases?|nt|nucleotides|cycles))\b", text, re.I):
        positions.add("start" if match.group(1).lower() == "first" else "end")
    return next(iter(positions)) if len(positions) == 1 else ""


def _umi_name_position(clause):
    """Resolve the stated read-name location, if any."""
    positions = set()
    if _UMI_NAME_START.search(_UMI_FIRST_READ.sub("read 1", clause)):
        positions.add("start")
    if _UMI_NAME_END.search(clause):
        positions.add("end")
    return next(iter(positions)) if len(positions) == 1 else ""


def _umi_inline_spans(clause):
    """Separate only explicit component relations, never clause-wide products."""
    reads = _umi_read_tokens(clause)
    lengths = list(_UMI_LENGTH.finditer(clause))
    if len(reads) <= 1 and len(lengths) <= 1:
        return [clause]
    spans = re.split(r"\band\b|,", clause, flags=re.I)
    if len(spans) > 1 and all(len(_umi_read_tokens(span)) == 1 and len(list(_UMI_LENGTH.finditer(span))) == 1
                              for span in spans):
        return spans
    # The accepted shared-component form must explicitly put both reads in
    # the same relation. Merely seeing two reads elsewhere is insufficient.
    shared_reads = r"(?:r1|read\s*1)\s+and\s+(?:r2|read\s*2)"
    shared = re.search(rf"\b{shared_reads}\b\s+(?:start|end)\s+\d+\s*(?:bp|bases?|nt)\b"
                       rf"|\b(?:first|last)\s+\d+\s*(?:bp|bases?|nt)\s+of\s+{shared_reads}\b", clause, re.I)
    if shared and len(lengths) == 1 and not _umi_read_tokens(clause[:shared.start()] + clause[shared.end():]):
        return [shared.group(0)]
    return []


def _umi_components(clauses):
    """Resolve present UMI clauses into bounded components or contradictions.

    Component identity follows the accepted v1.6.0 contract: inline components
    are identified by read + boundary, read-name components by boundary.  A
    declaration is only resolved when every present clause either contributes a
    fully specified component or restates a compatible one; anything else stays
    unresolved instead of guessing a structure.
    """
    inline = {}
    name_lengths = {}
    name_reads = {}
    unresolved = False
    conflicts = []
    for clause in clauses:
        if _UMI_ALTERNATIVE.search(clause) or _UMI_UNKNOWN_STRUCTURE.search(clause):
            unresolved = True
            continue
        if _UMI_READ_NAME.search(clause):
            # A name relocation in an author's analysis is not evidence about
            # the submitted FASTQs (G3), and negation cannot assert a component.
            if not _UMI_DELIVERED_FASTQ.search(clause) or _UMI_NON_ASSERTION.search(clause):
                unresolved = True
                continue
            lengths = {str(int(match.group(1))) for match in _UMI_NAME_LENGTH.finditer(clause)}
            position = _umi_name_position(clause)
            if len(lengths) != 1 or "0" in lengths or not position:
                unresolved = True
                continue
            name_lengths.setdefault(position, set()).update(lengths)
            for read in _umi_read_tokens(clause):
                name_reads.setdefault(position, set()).add(read)
            continue
        if _UMI_INDEX_READ.search(clause) and not _UMI_TRANSFER.search(clause):
            # An index-read design alone does not state the delivered
            # representation; it cannot resolve the delivered FASTQ UMI.
            unresolved = True
            continue
        spans = _umi_inline_spans(clause)
        if not spans:
            unresolved = True
            continue
        for span in spans:
            read_tokens = _umi_read_tokens(span)
            lengths = {str(int(match.group(1))) for match in _UMI_LENGTH.finditer(span)}
            if not read_tokens or len(lengths) != 1 or "0" in lengths:
                unresolved = True
                continue
            position = _umi_position(span)
            for read in read_tokens:
                state = inline.setdefault(read, {"positions": {}, "lengths": set()})
                state["lengths"].update(lengths)
                if position:
                    state["positions"].setdefault(position, set()).update(lengths)
    components = []
    for position, lengths in sorted(name_lengths.items()):
        if len(lengths) > 1:
            conflicts.append(("READ_NAME", position, sorted(lengths)))
            continue
        reads = sorted(name_reads.get(position, set()))
        component = {"representation": "READ_NAME", "position": position, "length": sorted(lengths)[0]}
        if len(reads) == 1:
            component["read"] = reads[0]
        components.append(component)
    for read, state in sorted(inline.items()):
        explicit = {position: sorted(lengths) for position, lengths in state["positions"].items()}
        for position, lengths in explicit.items():
            if len(lengths) > 1:
                conflicts.append((read, position, lengths))
        if not explicit:
            if len(state["lengths"]) > 1:
                conflicts.append((read, "position-unspecified", sorted(state["lengths"])))
            else:
                unresolved = True
            continue
        written = set().union(*explicit.values()) if explicit else set()
        if state["lengths"] - written:
            conflicts.append((read, "position-unspecified", sorted(state["lengths"])))
            continue
        for position, lengths in sorted(explicit.items()):
            if len(lengths) == 1:
                components.append({"representation": "INLINE", "read": read,
                                   "position": position, "length": lengths[0]})
    return components, unresolved, conflicts


def _umi_structure_text(components):
    """Serialize only fully resolved components under the frozen v1.6.0 grammar."""
    records = []
    for component in sorted(components, key=lambda item: (item["representation"], item.get("read", ""),
                                                          item["position"], int(item["length"]))):
        attributes = [f"representation={component['representation']}"]
        if component.get("read"):
            attributes.append(f"read={component['read']}")
        attributes.append(f"position={component['position']}")
        attributes.append(f"length={component['length']}")
        records.append(";".join(attributes))
    return "|".join(records)


def _umi_declaration(value):
    """Return ``(presence, clauses)`` for one UMI statement, or None.

    ``presence`` is ``absent``, ``present`` or ``unknown``.  Present statements
    carry the clauses that actually describe the UMI so component resolution can
    bind every assertion to its own clause.  An analysis-only statement ("no
    UMI-based deduplication") is not a library declaration.
    """
    text = str(value or "")
    if _UMI_ANALYSIS_GUARD.search(text):
        return None
    if _UMI_ABSENCE_PATTERN.search(text) or _norm_key(text) in _UMI_ABSENCE_TOKENS:
        return "absent", []
    if _norm_key(text) in _UMI_UNKNOWN_TOKENS:
        return "unknown", []
    if _UMI_UNKNOWN_PRESENCE.search(text) and not _UMI_UNKNOWN_STRUCTURE.search(text):
        return "unknown", []
    return "present", _umi_clause(text)


def _umi_status(values):
    """Classify declared UMI facts into presence, structure and status.

    Explicit absence stays separate from a missing statement; different absence
    wordings agree; an explicit ``unknown`` does not manufacture presence; and
    incompatible structure declarations stay conflicting rather than silently
    resolving.  Presence with an incomplete or explicitly unknown structure
    stays ``PRESENT_UNRESOLVED``.  ``PRESENT_RESOLVED`` requires every present
    component to be fully interpretable from the declaration itself.
    """
    if not values:
        return "NOT_REPORTED", "", ""
    context = _join(value for value, _ in values)
    declarations = [declaration for declaration in (_umi_declaration(value) for value, _ in values) if declaration]
    presence = {declaration[0] for declaration in declarations}
    if "absent" in presence and "present" in presence:
        return "CONFLICT", context, ""
    if "absent" in presence:
        # Unknown is not a contrary assertion; an explicit absence stands.
        return "ABSENT", context, ""
    if "present" in presence:
        clauses = [clause for declaration in declarations if declaration[0] == "present"
                   for clause in declaration[1]]
        components, unresolved, conflicts = _umi_components(clauses)
        if conflicts:
            return "CONFLICT", context, ""
        if components and not unresolved:
            return "PRESENT_RESOLVED", context, _umi_structure_text(components)
        return "PRESENT_UNRESOLVED", context, ""
    return "NOT_REPORTED", context, ""


_STRAND_ALTERNATIVE = re.compile(
    r"\beither\b.{0,120}\b(?:directional|stranded)\b.{0,80}\bor\b.{0,120}\b(?:directional|stranded)\b", re.I)
_STRAND_NEGATIVE = re.compile(
    r"\b(?:unstranded|non[- ]?(?:stranded|directional|strand[- ]specific)|not\s+(?:stranded|directional|strand[- ]specific))\b", re.I)
_STRAND_POSITIVE = re.compile(r"\b(?:stranded|strand[- ]specific|directional)\b", re.I)
_PREP_FIELDS = ("extract_protocol_ch1", "library_construction_protocol", "experimental_protocol",
                "growth_protocol_ch1", "treatment_protocol_ch1", "sample_protocol")
_UMI_TEXT_FIELDS = ("extract_protocol_ch1", "library_construction_protocol", "experimental_protocol",
                    "data_processing", "characteristics_ch1", "description", "sample_protocol")
_LABEL_FIELDS = ("title", "description", "source_name_ch1", "characteristics_ch1", "sample_type")
_STRAND_DUTP_PROCESS = re.compile(
    r"\bsecond[- ]strand\b.{0,90}\bdUTP\b|\bdUTP\b.{0,90}\bsecond[- ]strand\b", re.I)
_STRAND_UDG_PROCESS = re.compile(
    r"\b(?:treated\s+with\s+(?:the\s+)?UDG|uracil[- ]DNA\s+glycosylase|UDG\s+(?:treatment|digestion))\b"
    r"|\b(?:dUTP|uracil)[- ](?:marked|containing)\b.{0,100}\b(?:not\s+amplif|degrad|digest|remov)", re.I)
_STRAND_READ1 = r"(?:read[\s-]*1|read1|first\s+read|r1)"
_STRAND_RNA_OBJECT = r"(?:original\s+rna|input\s+rna|messenger\s+rna|transcript(?:ome)?|mrna|rna)"
_STRAND_RELATION = (r"(?:is|are|was|were|corresponds?\s+to|is\s+derived\s+from|are\s+derived\s+from|"
                    r"derives?\s+from|is\s+from|are\s+from|represents?|matches?|comes?\s+from|"
                    r"sequenced\s+from|generated\s+from)")
_STRAND_READ_SUBJECT = re.compile(r"\b(?:read[\s-]*[12]|first\s+read|second\s+read|r[12])\b", re.I)
_STRAND_ORIENTATION = re.compile(
    rf"^\s+{_STRAND_RELATION}\s+(?:the\s+)?(?P<direction>anti-?sense|sense)\s+"
    rf"(?:strand\s+)?(?:to|of|with\s+respect\s+to)\s+(?:the\s+)?{_STRAND_RNA_OBJECT}\b", re.I)
_STRAND_NON_ASSERTION = re.compile(r"\b(?:not|never|either|or|if|unless|may|might|could|would)\b", re.I)


def _declared_strand_direction(values):
    """Expand declared direction text into canonical direction tokens.

    Every assertion in a field is retained independently, so an opposing
    declaration in the same value is not dropped just because another field
    occurrence would have been parsed separately.  ``single/double-stranded``
    describes a synthesis state, not library direction; an unselected
    either/or directional-versus-non-directional workflow is not two asserted
    declarations; and a kit name alone never assigns forward/reverse.  A
    stranded declaration without an explicit forward/reverse convention stays a
    strand use with unresolved orientation, which normalizes to ``UNKNOWN``.
    """
    result = []
    for value, ref in values:
        text = re.sub(r"\b(?:single|double)[ -]+stranded\b", "DNA synthesis state", str(value or ""), flags=re.I)
        if _STRAND_ALTERNATIVE.search(text):
            continue
        negative = _STRAND_NEGATIVE.search(text)
        positive = _STRAND_POSITIVE.search(_STRAND_NEGATIVE.sub(" ", text))
        if negative:
            result.append(("unstranded", ref))
        if positive:
            result.append(("stranded", ref))
        if not negative and not positive and _STRAND_DUTP_PROCESS.search(text) and _STRAND_UDG_PROCESS.search(text):
            result.append(("stranded", ref))
        # Explicit read-to-transcript orientation statements are the only
        # v1.6.0 free-text path that assigns FORWARD/REVERSE.  They must bind
        # one first-read designation to a direction word and an RNA/transcript
        # object inside the same clause; bare FR/RF, kit names or process
        # wording still never assign orientation.
        for clause in re.split(r"(?<=[.;])\s+|\n+", text):
            subjects = list(_STRAND_READ_SUBJECT.finditer(clause))
            for index, subject in enumerate(subjects):
                if not re.fullmatch(_STRAND_READ1, subject.group(0), re.I):
                    continue
                end = subjects[index + 1].start() if index + 1 < len(subjects) else len(clause)
                assertion = clause[subject.end():end]
                match = _STRAND_ORIENTATION.match(assertion)
                prefix = clause[:subjects[0].start()]
                if match and not _STRAND_NON_ASSERTION.search(prefix + assertion):
                    result.append(("sense" if match.group("direction").lower() == "sense" else "antisense", ref))
    return result


_GROUP_HEADER = re.compile(
    r"(?:^|[.;]\s+|\n+)\s*(?:for|in)\s+([^,.:;]{1,80}?)\s*"
    r"(?:samples?|cells?|cell\s*lines?|lines?|tissues?|librar(?:y|ies)|transcriptomes?)\s*[,:]", re.I)
_METHOD_KEYWORD = re.compile(
    r"\b(?:TruSeq\w*|NEBNext|KAPA|SMART(?:er)?[- ]?(?:sm)?RNA[- ]?seq|SMART[- ]?seq\d*|ScriptSeq|QuantSeq|Nextera)\b"
    r"|\b(?:RNA[- ]?seq|mRNA[- ]?seq)\b.{0,85}\b(?:prep\w*|kit|protocol)\b", re.I)
_METHOD_OPERATIONS = re.compile(
    r"\b(?:fragment\w*|reverse\s+transcri\w*|ligat\w*|amplif\w*|end[- ]repair\w*|cDNA\s+synthesi\w*)\b", re.I)
_METHOD_NAMED_CONTEXT = re.compile(
    r"\b(?:Lib)?TruSeq\w*|\b(?:stranded|directional)\s+(?:total\s+)?mRNA\s+prep\b|\blibrary\s+(?:prep\s+)?kit\b"
    r"|\bChromium\s+(?:Next\s+GEM\s+)?Single[- ]Cell\s+[35]['\u2019]|\bGemCode\b.{0,100}\b(?:rtPCR|cDNA|barcoding)\b", re.I)
_LIBRARY_WORD = re.compile(r"\blibrar(?:y|ies|es)\b|\blib(?:rary)?\s+prep\b", re.I)
_CONSTRUCTION = re.compile(
    r"\blibrar(?:y|ies|es)\b.{0,100}\b(?:prep\w*|construct\w*|generat\w*|perform\w*)\b"
    r"|\b(?:prep\w*|construct\w*|generat\w*)\b.{0,100}\blibrar(?:y|ies|es)\b", re.I)
_CONSTRUCTION_MARKER = re.compile(r"\b(?:using|with|by|at|according|through|via)\b", re.I)
_METHOD_NAMED_TAIL = re.compile(r"\b(?:RNA[- ]?seq|mRNA[- ]?seq|SMART|TruSeq|NEBNext|ScriptSeq|QuantSeq)", re.I)
_SELECTION_PATTERN = re.compile(
    r"poly[- ]?\(?a\)?\+?\s*(?:m?rna )?(?:selection|selected|purifi\w*|enrich\w*|captur\w*)"
    r"|poly[- ]?a\+?[- ]selected"
    r"|(?:rrna|ribosomal rna)\s*(?:was |were )?(?:deplet\w*|remov\w*)"
    r"|(?:deplet\w*|remov\w*)\s+(?:of )?(?:rrna|ribosomal rna)"
    r"|\bmrna\b.{0,60}\bpurified\b.{0,70}\bpoly[- ]t\b.{0,50}\b(?:magnetic )?beads\b"
    r"|\bpoly\s*[-( ]?a\)?\s*\+?\s*(?:m?rna\s+)?(?:was\s+|were\s+|is\s+)?(?:enrich\w*|select\w*|purifi\w*|isolat\w*|captur\w*)\b", re.I)


def _stem(word):
    return re.sub(r"ies$", "y", str(word or "").lower()).rstrip("s")


def _group_applicable_values(value, label):
    """Scope an explicitly group-headed protocol to the current library.

    A shared protocol may declare different properties for different sample
    groups (for example tissue versus cell-line).  When two or more distinct
    group headers exist and the current library's own label selects exactly one,
    only that segment (plus shared prefix) applies.  Otherwise the declaration
    is unassigned and must not be borrowed.
    """
    text = str(value or "")
    headers = list(_GROUP_HEADER.finditer(text))
    groups = {header.group(1).strip().lower() for header in headers}
    if len(groups) < 2:
        return [text]
    label_tokens = {_stem(token) for token in re.findall(r"[A-Za-z]+", str(label or "").lower())}
    matched = []
    for index, header in enumerate(headers):
        tokens = {_stem(token) for token in re.findall(r"[A-Za-z]+", header.group(1).lower())}
        if tokens & label_tokens:
            matched.append(index)
    if len(matched) != 1:
        return []
    index = matched[0]
    segments = []
    prefix = text[:headers[0].start()].strip(" ;")
    if prefix:
        segments.append(prefix)
    end = headers[index + 1].start() if index + 1 < len(headers) else len(text)
    segments.append(text[headers[index].start():end])
    return segments


def _library_fields(geo_rows, facts, gsm):
    """Build the merged field map plus a resolvable source ref per occurrence.

    The merged field order mirrors ``geo_eligibility.merge_fields`` exactly
    (GEO values first, then SRA/ENA facts), so the ``field, occurrence`` index
    returned by the scope evaluator maps back to the retained record that
    actually supplied the text.
    """
    from geo_eligibility import norm, scientific_fields
    merged = {}
    refs = {}
    def add(field, value, ref):
        normalized = norm(value)
        if not normalized:
            return
        values = merged.setdefault(field, [])
        if normalized not in values:
            values.append(normalized)
        index = values.index(normalized) + 1
        bucket = refs.setdefault(field, {}).setdefault(index, [])
        if ref and ref not in bucket:
            bucket.append(ref)
    for row in geo_rows:
        name = str(row.get("field_name", ""))
        if name.startswith("!Sample_"):
            add(name[len("!Sample_"):], row.get("value", ""),
                f"metadata_evidence.tsv:{gsm}:{name}:{row.get('occurrence_index','')}")
    for fact in facts:
        source = fact.get("source_system", "UNKNOWN")
        provenance = fact.get("provenance", {})
        record = provenance.get("record_type", "technical")
        record_ref = f"{source}:{record}:{provenance.get('record_index','')}"
        for field, values in scientific_fields(fact).items():
            for value in values:
                add(field, value, record_ref)
    return merged, refs


def _scoped_rows(geo, facts, gsm):
    """Apply the accepted current-library branch resolution with source refs."""
    from geo_eligibility import scoped_task_rows
    fields, refs = _library_fields(geo, facts, gsm)
    return scoped_task_rows(fields), refs


def _scoped_pairs(scoped, field_refs, fields, label):
    pairs = []
    for field, occurrence, value in scoped:
        if field not in fields:
            continue
        origins = field_refs.get(field, {}).get(occurrence) or [""]
        for segment in _group_applicable_values(value, label):
            if _clean(segment):
                for origin in origins:
                    pairs.append((_clean(segment), origin))
    return pairs


def _library_method_context(text):
    """Return (is_context, is_sufficient) for a scoped preparation declaration."""
    text = str(text or "")
    library = bool(_LIBRARY_WORD.search(text))
    named = bool(_METHOD_KEYWORD.search(text))
    named_context = bool(_METHOD_NAMED_CONTEXT.search(text))
    operations = len({match.group(0).lower() for match in _METHOD_OPERATIONS.finditer(text)})
    process_context = operations >= 2 and bool(re.search(r"\b(?:cDNA|RNA)\b", text, re.I))
    is_context = library or named or named_context or process_context
    sufficient = bool(
        named_context or process_context
        or (library and (named or (_CONSTRUCTION.search(text) and _CONSTRUCTION_MARKER.search(text))))
        or (named and _METHOD_NAMED_TAIL.search(text)))
    return is_context, sufficient


def _selection_declaration(value):
    text = str(value or "")
    return bool(_SELECTION_PATTERN.search(text)) or _norm_key(text) in {
        "poly_a", "polya", "oligo_dt", "oligodt", "rrna_depletion", "ribosomal_depletion"}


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

        scoped, scoped_refs = _scoped_rows(geo, all_facts, gsm)
        label_values = [str(sample.get(key, "")) for key in ("title", "source_name", "sample_type", "extracted_molecule")]
        label_values += [value for field, _, value in scoped if field in _LABEL_FIELDS]
        label = " ".join(label_values)

        prep_values = _explicit_values(geo, ("library_prep", "library_preparation", "library_construction"))
        prep_values += _fact_values(sra + ena, ("library_prep", "library_preparation", "library_construction_protocol"))
        prep_text = _scoped_pairs(scoped, scoped_refs, _PREP_FIELDS, label)
        prep_values += [(value, ref) for value, ref in prep_text if _library_method_context(value)[0]]
        rna_selection_values = [(value, ref) for value, ref in prep_text if _selection_declaration(value)]
        rna_selection_values += _explicit_values(geo, ("selection", "rna_selection", "rna_selection_process"))
        rna_selection_values += _fact_values(all_facts, ("library_selection",))
        rna_selection_values = _dedupe_pairs([(value, ref) for value, ref in rna_selection_values if _selection_declaration(value)])
        stranded_values = _explicit_values(geo, ("strandedness", "strand_specificity", "strand"))
        stranded_values += _fact_values(all_facts, ("strandedness", "strand_specificity"))
        strandedness, stranded_refs = _normalize_strandedness(stranded_values + _declared_strand_direction(prep_text))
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
        sample_index += _fact_values(all_facts, ("sample_index", "sample_indices", "index_barcode"))
        sample_index = _dedupe_pairs(sample_index)
        umi_values = _explicit_values(geo, ("umi", "molecular_umi", "molecular_barcode"))
        umi_values += _fact_values(all_facts, ("umi", "molecular_umi", "molecular_barcode"))
        umi_values += [(value, ref) for value, ref in _scoped_pairs(scoped, scoped_refs, _UMI_TEXT_FIELDS, label)
                       if _UMI_KEYWORD.search(value)]
        umi_values = _dedupe_pairs(umi_values)
        cell_barcode = _explicit_values(geo, ("cell_barcode", "cell_barcode_sequence"))
        adapter = _explicit_values(geo, ("adapter", "adapter_context", "adapter_sequence"))
        adapter += _fact_values(all_facts, ("adapter", "adapter_context", "adapter_sequence"))
        adapter = _dedupe_pairs(adapter)
        umi_status, umi_context, umi_structure = _umi_status(umi_values)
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

        raw_refs = [ref for _, ref in prep_values + rna_selection_values + preservation_values + ffpe_values + technical_roles + index_values + read_lengths + sample_index + umi_values + cell_barcode + adapter]
        refs.extend(raw_refs)
        row = {
            "schema_version": SCHEMA, "gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx,
            "organism": organism, "tax_id": tax_id, "reference_context_status": reference_status,
            "reference_text": _join([value for value, _ in reference_values]),
            "assembly_text": _join([value for value, _ in assembly_values]),
            "preservation": _join([value for value, _ in preservation_values]),
            "ffpe_status": _normalize_ffpe(ffpe_values)[0],
            "library_strategy": library_strategy, "library_source": library_source, "library_selection": library_selection,
            "rna_selection_context": _join([value for value, _ in rna_selection_values]),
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
            "molecular_umi_structure": umi_structure,
            "cell_barcode_context": _join([value for value, _ in cell_barcode]),
            "adapter_context": _join([value for value, _ in adapter]),
            "analysis_read_structure_status": read_status,
            "metadata_resolution_status": "CONFLICT" if reference_status == "CONFLICT" or any(reason.endswith("CONFLICT") for reason in reasons) else "UNRESOLVED" if source_failure_blocks or reference_status in {"MISSING", "MIXED_UNRESOLVED", "SOURCE_FAILURE_UNRESOLVED"} else "RESOLVED",
            "reason_codes": ";".join(ordered_reasons(reasons)),
            "evidence_refs": ";".join(sorted({token for ref in refs for token in str(ref or "").split(";") if token})),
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
