"""Bounded v0.5 archive-observation and v0.6 occurrence-recovery helpers.

This module deliberately operates on the existing v0.2-v0.4 records.  It does
not maintain a registry, a mutable current pointer, or a second identity graph.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import pathlib
import re
import uuid
from collections import defaultdict
from datetime import datetime, timezone

from delivery_core import GateError, validate_artifact_inventory


SCHEMA = "0.5.0-dev"
SNAPSHOT_IDENTITY_FIELDS = [
    "schema_version", "snapshot_id", "snapshot_kind", "gse_accession",
    "observation_started_utc", "observation_completed_utc",
    "selected_gsm_set_sha256", "identity_scope_sha256", "approved_srrs_sha256",
    "expected_artifacts_sha256", "material_scope_sha256", "accepted_payload_sha256",
    "parent_snapshot_id", "relation_to_parent", "relation_reason", "provenance_status",
    "top_level_status", "delivery_completeness", "formal_location",
    "software_version", "toolchain_provenance_refs", "supporting_record_refs",
]
SNAPSHOT_COMPARISON_FIELDS = [
    "schema_version", "comparison_id", "gse_accession", "observation_utc",
    "previous_snapshot_id", "previous_snapshot_provenance", "current_observation_id",
    "dimension", "entity_level", "entity_key", "previous_value_or_digest",
    "current_value_or_digest", "change_class", "materiality", "review_disposition",
    "acquisition_action", "reason_code", "source_status", "evidence_refs",
]
REQUIRED_DIMENSIONS = (
    "PRIOR_SNAPSHOT", "POPULATION", "IDENTITY_SCOPE", "APPROVED_SRR_SCOPE",
    "EXPECTED_ARTIFACT_SCOPE", "ACCEPTED_PAYLOAD", "PRODUCER_METADATA",
    "READINESS_CONTEXT", "ARCHIVE_STATUS", "SOURCE_AVAILABILITY",
)
CHANGE_CLASSES = {
    "NO_PRIOR", "UNCHANGED", "ADDITIVE", "SUBTRACTIVE", "MUTATIVE", "NEW_GSM",
    "RECORD_ONLY_CHANGE", "UNRESOLVED",
}
MATERIALITIES = {
    "MATERIAL_NEW_SNAPSHOT", "REVIEW_BEFORE_DECISION", "RECORD_ONLY",
    "IGNORE_FORMAT_ONLY", "UNRESOLVED", "NOT_APPLICABLE",
}
REVIEW_DISPOSITIONS = {"FIRST_SNAPSHOT", "PROCEED", "REUSE_EXISTING", "STOP_FOR_REVIEW", "RECORD_ONLY"}
ACQUISITION_ACTIONS = {"FULL_ACQUISITION", "ADDITIVE_ACQUISITION", "REUSED_EXISTING", "NO_ACQUISITION", "BLOCKED"}
SOURCE_STATUSES = {"RESOLVED", "ABSENT", "ASYMMETRIC", "TEMPORARY_UNAVAILABLE", "POSITIVE_CONFLICT", "LEGACY_LIMITED"}
CLASSIFICATIONS = {"ACCEPTED_FORMAL", "OBSERVATION_ONLY", "UNFINISHED", "FAILED_OR_STOPPED", "VALIDATION_ONLY", "AMBIGUOUS", "NOT_A_PROJECT"}

# v0.6 recovery is deliberately a bounded extension of the existing workflow
# manifest.  These values are operational checkpoints, not a second scientific
# state model and not a replacement for delivery_completeness.tsv.
RECOVERY_CHECKPOINTS = {
    "SCOPE_AUTH_FROZEN", "ACQUISITION_PREFLIGHT_PASSED", "ACQUISITION_ATTEMPT_STARTED",
    "ACQUISITION_ATTEMPT_FAILED", "ACQUISITION_OUTPUT_AVAILABLE", "QUALIFICATION_IN_PROGRESS",
    "QUALIFICATION_COMPLETE", "TERMINAL_RECORDS_COMPLETE", "PUBLICATION_READY",
    "PUBLICATION_FAILED_CANDIDATE_RETAINED", "ACCEPTED_FORMAL_CLOSE", "TERMINAL_NON_RESUMABLE",
}
RECOVERABLE_CHECKPOINTS = RECOVERY_CHECKPOINTS - {"ACCEPTED_FORMAL_CLOSE", "TERMINAL_NON_RESUMABLE"}
RECOVERY_REQUIRED_FIELDS = {
    "schema_version", "operation_occurrence_id", "gse_accession", "observation_id", "comparison_id",
    "checkpoint_stage", "checkpoint_utc", "original_acquisition_authorization", "selected_gsm_set_sha256",
    "identity_scope_sha256", "approved_srrs_sha256", "expected_artifacts_sha256",
    "full_execution_input_sha256", "physical_execution_input_file", "physical_execution_input_sha256",
    "physical_execution_mode", "physical_input_sha256",
    "max_acquisition_attempts", "attempt_history_json", "active_attempt", "last_attempt",
    "candidate_relative_path", "work_relative_path", "formal_relative_path", "owned_work_root_relative_path",
    "owned_runtime_root_relative_path", "owned_cache_root_relative_path", "terminal_record_state",
    "formal_publication_state", "toolchain_parameter_sha256", "last_failure_code", "last_failure_evidence_ref",
}
RECOVERY_EXECUTION_INPUT_MODES = {"FULL_APPROVED", "ADDITIVE_DELTA"}
HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")


class LifecycleError(ValueError):
    """Raised when a canonical lifecycle record is unsafe to consume."""


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_occurrence_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex}"


def read_tsv(path, required_fields=None):
    path = pathlib.Path(path)
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fields = list(reader.fieldnames or [])
        if required_fields and any(field not in fields for field in required_fields):
            missing = sorted(set(required_fields) - set(fields))
            raise LifecycleError(f"missing required columns in {path}: {','.join(missing)}")
        return fields, list(reader)


def _safe_recovery_path(root, relative, label, required=False):
    """Resolve a manifest path without allowing recovery to escape its root."""
    if not relative:
        if required:
            raise LifecycleError(f"missing recovery path: {label}")
        return None
    value = pathlib.Path(relative)
    if value.is_absolute() or ".." in value.parts:
        raise LifecycleError(f"unsafe recovery path: {label}")
    resolved = (pathlib.Path(root).resolve() / value).resolve()
    try:
        resolved.relative_to(pathlib.Path(root).resolve())
    except ValueError as error:
        raise LifecycleError(f"recovery path escapes root: {label}") from error
    if required and not resolved.exists():
        raise LifecycleError(f"missing recovery path target: {label}")
    return resolved


def _sha256_file(path):
    digest = hashlib.sha256()
    with pathlib.Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _validate_recovery_execution_inputs(candidate, row):
    """Validate the frozen logical and physical execution inputs together."""
    manifest_root = pathlib.Path(candidate) / "09_manifest"
    approved_input = _safe_recovery_path(manifest_root, "approved_srrs.txt", "approved_execution_input", required=True)
    approved_hash = row.get("approved_srrs_sha256", "")
    if not HEX64.fullmatch(approved_hash) or _sha256_file(approved_input) != approved_hash:
        raise LifecycleError("stale recovery approved execution input hash")
    full_input = _safe_recovery_path(manifest_root, "execution_input.csv", "full_execution_input", required=True)
    full_hash = row.get("full_execution_input_sha256", "")
    if not HEX64.fullmatch(full_hash):
        raise LifecycleError("invalid recovery hash: full_execution_input_sha256")
    if _sha256_file(full_input) != full_hash:
        raise LifecycleError("stale recovery full execution input hash")
    if full_input.read_bytes() != approved_input.read_bytes():
        raise LifecycleError("full recovery input does not match approved input")

    mode = row.get("physical_execution_mode", "")
    if mode not in RECOVERY_EXECUTION_INPUT_MODES:
        raise LifecycleError("unknown recovery physical execution mode")
    physical_name = row.get("physical_execution_input_file", "")
    physical_input = _safe_recovery_path(manifest_root, physical_name, "physical_execution_input", required=True)
    physical_hash = row.get("physical_execution_input_sha256", "")
    legacy_physical_hash = row.get("physical_input_sha256", "")
    if not HEX64.fullmatch(physical_hash) or not HEX64.fullmatch(legacy_physical_hash):
        raise LifecycleError("invalid recovery physical execution input hash")
    if physical_hash != legacy_physical_hash:
        raise LifecycleError("recovery physical execution input hash fields disagree")
    if _sha256_file(physical_input) != physical_hash:
        raise LifecycleError("stale recovery physical execution input hash")

    if mode == "FULL_APPROVED":
        if physical_input != full_input or physical_hash != full_hash:
            raise LifecycleError("FULL recovery input identity is inconsistent")
    else:
        if physical_input.name != "additive_execution_input.csv" or physical_input == full_input:
            raise LifecycleError("DELTA recovery input identity is inconsistent")
        checksum_path = _safe_recovery_path(manifest_root, "additive_execution_input.sha256", "additive_execution_checksum", required=True)
        try:
            checksum_tokens = checksum_path.read_text(encoding="ascii").strip().split()
        except (OSError, UnicodeError) as error:
            raise LifecycleError("invalid DELTA recovery checksum evidence") from error
        if checksum_tokens != [physical_hash, physical_input.name]:
            raise LifecycleError("DELTA recovery checksum evidence disagrees")
        try:
            additive_srrs = physical_input.read_text(encoding="ascii").splitlines()
            approved_srrs = (manifest_root / "approved_srrs.txt").read_text(encoding="ascii").splitlines()
        except (OSError, UnicodeError) as error:
            raise LifecycleError("missing DELTA recovery additive input evidence") from error
        if not additive_srrs or additive_srrs != sorted(set(additive_srrs)):
            raise LifecycleError("invalid DELTA recovery additive input")
        if approved_srrs != sorted(set(approved_srrs)) or not set(additive_srrs).issubset(set(approved_srrs)):
            raise LifecycleError("DELTA recovery input is not a valid approved subset")

    return {
        "mode": mode,
        "full_input": full_input,
        "full_hash": full_hash,
        "physical_input": physical_input,
        "physical_hash": physical_hash,
    }


def validate_recovery_manifest(candidate, formal_root, requested_gse=None):
    """Validate one unfinished occurrence using only its recorded facts.

    The returned object is intentionally plain data so the launcher, doctor and
    controller consume the same validation without creating another authority.
    """
    candidate = pathlib.Path(candidate).resolve()
    root = pathlib.Path(formal_root).expanduser().resolve()
    if not candidate.is_dir():
        raise LifecycleError("recovery candidate is not a directory")
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise LifecycleError("recovery candidate is outside formal root") from error
    manifest = candidate / "09_manifest" / "workflow_manifest.tsv"
    fields, rows = read_tsv(manifest, RECOVERY_REQUIRED_FIELDS)
    if len(rows) != 1:
        raise LifecycleError("recovery manifest must contain exactly one occurrence row")
    row = rows[0]
    if requested_gse and row.get("gse_accession", "").upper() != requested_gse.upper():
        raise LifecycleError("recovery GSE does not match requested GSE")
    if not re.fullmatch(r"GSE[0-9]+", row.get("gse_accession", ""), re.I):
        raise LifecycleError("invalid recovery GSE")
    if not row.get("operation_occurrence_id") or not row.get("observation_id") or not row.get("comparison_id"):
        raise LifecycleError("recovery occurrence identity is incomplete")
    if row.get("checkpoint_stage") not in RECOVERY_CHECKPOINTS:
        raise LifecycleError("unknown recovery checkpoint stage")
    if row.get("checkpoint_stage") not in RECOVERABLE_CHECKPOINTS:
        raise LifecycleError("recovery manifest is terminal and not resumable")
    if row.get("original_acquisition_authorization", "").upper() != "TRUE":
        raise LifecycleError("recovery authorization is not confirmed")
    if row.get("max_acquisition_attempts") != "3":
        raise LifecycleError("invalid recovery attempt budget")
    for key in ("selected_gsm_set_sha256", "identity_scope_sha256", "approved_srrs_sha256", "expected_artifacts_sha256", "physical_input_sha256", "physical_execution_input_sha256", "full_execution_input_sha256"):
        if not HEX64.fullmatch(row.get(key, "")):
            raise LifecycleError(f"invalid recovery hash: {key}")
    if not HEX64.fullmatch(row.get("toolchain_parameter_sha256", "")):
        raise LifecycleError("invalid recovery toolchain/parameter hash")
    try:
        history = json.loads(row.get("attempt_history_json", ""))
    except json.JSONDecodeError as error:
        raise LifecycleError("invalid recovery attempt history") from error
    if not isinstance(history, list) or len(history) > 3:
        raise LifecycleError("invalid recovery attempt history cardinality")
    attempts = []
    for item in history:
        if not isinstance(item, dict) or not isinstance(item.get("attempt"), int) or item["attempt"] < 1 or item["attempt"] > 3:
            raise LifecycleError("invalid recovery attempt entry")
        attempts.append(item["attempt"])
    if len(set(attempts)) != len(attempts) or attempts != sorted(attempts) or attempts != list(range(1, len(attempts) + 1)):
        raise LifecycleError("recovery attempt history is not contiguous")
    active = row.get("active_attempt", "")
    last = row.get("last_attempt", "")
    if active and (not active.isdigit() or int(active) not in attempts and int(active) != len(attempts) + 1):
        raise LifecycleError("invalid active recovery attempt")
    if last and (not last.isdigit() or int(last) not in attempts):
        raise LifecycleError("invalid last recovery attempt")
    paths = {
        "candidate": _safe_recovery_path(root, row.get("candidate_relative_path", ""), "candidate", required=True),
        "work": _safe_recovery_path(root, row.get("work_relative_path", ""), "work", required=True),
        "formal": _safe_recovery_path(root, row.get("formal_relative_path", ""), "formal"),
        "owned_work_root": _safe_recovery_path(root, row.get("owned_work_root_relative_path", ""), "owned_work_root"),
        "owned_runtime_root": _safe_recovery_path(root, row.get("owned_runtime_root_relative_path", ""), "owned_runtime_root"),
        "owned_cache_root": _safe_recovery_path(root, row.get("owned_cache_root_relative_path", ""), "owned_cache_root"),
    }
    if paths["candidate"] != candidate:
        raise LifecycleError("candidate path does not match recovery manifest")
    if paths["formal"] is None:
        raise LifecycleError("missing formal target path")
    if paths["formal"].exists():
        raise LifecycleError("formal target already exists")
    if paths["work"] is None:
        raise LifecycleError("missing owned work path")
    execution_inputs = _validate_recovery_execution_inputs(candidate, row)
    return {"fields": fields, "row": row, "attempts": history, "paths": paths, "root": root,
            "candidate": candidate, "execution_inputs": execution_inputs}


def classify_resumable_candidate(candidate, formal_root, requested_gse=None):
    candidate = pathlib.Path(candidate)
    try:
        record = validate_recovery_manifest(candidate, formal_root, requested_gse=requested_gse)
    except (OSError, LifecycleError) as error:
        return {"path": str(candidate), "classification": "AMBIGUOUS", "reason": str(error)}
    return {"path": str(candidate), "classification": "UNFINISHED", "reason": "RESUMABLE_CHECKPOINT", "record": record}


def discover_resumable_candidates(formal_root, requested_gse=None):
    root = pathlib.Path(formal_root).expanduser().resolve()
    if not root.is_dir():
        return []
    candidates = []
    for child in sorted(root.iterdir(), key=lambda item: item.name):
        if not child.is_dir() or not any(token in child.name for token in (".candidate.", ".recovery.")):
            continue
        item = classify_resumable_candidate(child, root)
        if requested_gse and item.get("classification") == "UNFINISHED":
            recorded_gse = item.get("record", {}).get("row", {}).get("gse_accession", "")
            if recorded_gse.upper() != requested_gse.upper():
                continue
        candidates.append(item)
    return candidates


def select_resumable_candidate(candidates, requested_gse=None):
    valid = [item for item in candidates if item.get("classification") == "UNFINISHED"]
    invalid = [item for item in candidates if item.get("classification") != "UNFINISHED"]
    if invalid:
        return {"status": "AMBIGUOUS", "reason": "INVALID_OR_UNPROVEN_UNFINISHED_OCCURRENCE", "candidates": candidates}
    if len(valid) == 1:
        return {"status": "RESUMABLE", "candidate": valid[0], "candidates": candidates}
    if not valid:
        return {"status": "NONE", "reason": "NO_RESUMABLE_OCCURRENCE", "candidates": candidates}
    return {"status": "AMBIGUOUS", "reason": "MULTIPLE_RESUMABLE_OCCURRENCES", "candidates": candidates}


def write_tsv_atomic(path, fields, rows):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields), delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def _canonical_lines(lines):
    return ("\n".join(str(line) for line in lines) + "\n").encode("utf-8")


def _sha256_lines(lines):
    return hashlib.sha256(_canonical_lines(lines)).hexdigest()


def _record_digest(rows, ignored=()):
    """Digest normalized record values without timestamps or source paths."""
    ignored = set(ignored)
    tuples = []
    for row in rows:
        tuples.append("|".join(f"{key}={row.get(key, '')}" for key in sorted(row) if key not in ignored))
    return _sha256_lines(sorted(tuples)) if tuples else "NOT_APPLICABLE"


def _read_optional(path):
    path = pathlib.Path(path)
    return read_tsv(path)[1] if path.is_file() else []


def _source_status(rows):
    kinds = {str(row.get("observation_kind", "")).upper() for row in rows}
    if any("CONFLICT" in value for value in kinds):
        return "POSITIVE_CONFLICT"
    if any("TEMPORARY" in value or "UNAVAILABLE" in value or "FAILURE" in value for value in kinds):
        return "TEMPORARY_UNAVAILABLE"
    if any("ASYMMETRY" in value or "ASYMMETRIC" in value for value in kinds):
        return "ASYMMETRIC"
    if any(value in {"ABSENT", "NOT_AVAILABLE", "MISSING"} for value in kinds):
        return "ABSENT"
    return "RESOLVED"


def _context_materiality(rows, readiness=False):
    values = " ".join(f"{row.get('reason_codes', '')};{row.get('metadata_resolution_status', '')};{row.get('reference_context_status', '')};{row.get('analysis_read_structure_status', '')};{row.get('molecular_umi_status', '')}" for row in rows).upper()
    review_tokens = ("CONFLICT", "UNRESOLVED", "UNSUPPORTED", "SOURCE_FAILURE", "MISSING")
    return "REVIEW" if any(token in values for token in review_tokens) else "RECORD_ONLY"


def selected_gsm_set_digest(gse_accession, selected_gsms):
    values = sorted(set(str(value).strip() for value in selected_gsms if str(value).strip()))
    return _sha256_lines([f"gse_accession={gse_accession}", *[f"gsm_accession={value}" for value in values]])


def read_hash_file(path, missing="NOT_APPLICABLE"):
    path = pathlib.Path(path)
    if not path.is_file():
        return missing
    tokens = path.read_text(encoding="ascii").strip().split()
    if len(tokens) != 2 or len(tokens[0]) != 64:
        raise LifecycleError(f"invalid hash record: {path}")
    return tokens[0]


def _assert_single_gse(rows, gse_accession, field="gse_accession"):
    observed = {row.get(field, "") for row in rows if row.get(field, "")}
    if observed and observed != {gse_accession}:
        raise LifecycleError(f"inconsistent GSE values: {sorted(observed)}")


def _selected_edges(edges, selected, selected_srx=None):
    selected = set(selected)
    selected_srx = None if selected_srx is None else set(selected_srx)
    supported = {"SUPPORTED", "POSITIVE", "CONFIRMED", "TRUE"}
    result = []
    for row in edges:
        if row.get("assertion_state", "SUPPORTED").upper() not in supported:
            continue
        source_type = row.get("source_object_type", "")
        target_type = row.get("target_object_type", "")
        source = row.get("source_accession", "")
        target = row.get("target_accession", "")
        if source_type == "GSE" and target_type == "GSM" and target in selected:
            result.append(("GSE_GSM", source, row.get("relation", ""), target))
        elif (source_type == "GSM" and target_type == "SRX" and source in selected
              and (selected_srx is None or target in selected_srx)):
            result.append(("GSM_SRX", source, row.get("relation", ""), target))
        elif (source_type == "SRX" and target_type == "SRR"
              and (selected_srx is None or source in selected_srx)):
            result.append(("SRX_SRR", source, row.get("relation", ""), target))
    return result


def identity_scope_tuples(gse_accession, selected_gsms, nodes, edges, manifest):
    selected = sorted(set(selected_gsms))
    _assert_single_gse(manifest, gse_accession)
    manifest_scope = {
        (row.get("gsm_accession", ""), row.get("srx_accession", ""), row.get("srr_accession", "")):
        (row.get("scope_disposition", ""), row.get("approval_state", ""), row.get("identity_state", ""))
        for row in manifest
        if row.get("gsm_accession", "") in selected
    }
    node_scope = {
        (row.get("object_type", ""), row.get("accession", "")): row.get("scope_disposition", "")
        for row in nodes
        if row.get("accession", "")
    }
    manifest_srx_scope = defaultdict(set)
    for (gsm, srx, _), values in manifest_scope.items():
        if srx:
            manifest_srx_scope[srx].add(values[0])
    selected_srx_candidates = set(manifest_srx_scope)
    selected_srx_candidates.update(
        row.get("target_accession", "")
        for row in edges
        if row.get("assertion_state", "SUPPORTED").upper() in {"SUPPORTED", "POSITIVE", "CONFIRMED", "TRUE"}
        and row.get("source_object_type") == "GSM"
        and row.get("target_object_type") == "SRX"
        and row.get("source_accession") in selected
    )
    selected_srx = {
        srx for srx in selected_srx_candidates
        if "OUT_OF_SCOPE" not in manifest_srx_scope.get(srx, set())
        and ("IN_SCOPE" in manifest_srx_scope.get(srx, set())
             or node_scope.get(("SRX", srx), "") == "IN_SCOPE")
    }
    tuples = [f"GSM|{gsm}" for gsm in selected]
    for kind, source, relation, target in _selected_edges(edges, selected, selected_srx):
        if kind == "GSM_SRX":
            tuples.append(f"{kind}|{source}|{relation}|{target}|{node_scope.get(('SRX', target), '')}")
        elif kind == "SRX_SRR":
            parent_rows = [key for key in manifest_scope if key[1] == source and key[2] == target]
            if parent_rows:
                for key in parent_rows:
                    tuples.append(f"{kind}|{source}|{relation}|{target}|{manifest_scope[key][0]}|{manifest_scope[key][1]}")
            else:
                tuples.append(f"{kind}|{source}|{relation}|{target}")
        else:
            tuples.append(f"{kind}|{source}|{relation}|{target}")
    return sorted(set(tuples))


def identity_scope_digest(gse_accession, selected_gsms, nodes, edges, manifest):
    return _sha256_lines([f"gse_accession={gse_accession}", *identity_scope_tuples(gse_accession, selected_gsms, nodes, edges, manifest)])


def expected_scope_tuples(expected_rows):
    return sorted(set(
        "|".join(str(row.get(field, "")) for field in (
            "srr_accession", "library_layout", "artifact_role", "source_md5", "expected_bytes",
        )) for row in expected_rows
    ))


def accepted_payload_digest(file_rows):
    tuples = []
    for row in file_rows:
        object_role = row.get("object_role", "EXPECTED_OBJECT")
        state = row.get("state", row.get("file_qualification", ""))
        qualification = row.get("file_qualification", "QUALIFIED" if state == "DELIVERED" else state)
        if object_role != "EXPECTED_OBJECT" or state not in {"DELIVERED", "QUALIFIED"} and qualification != "QUALIFIED":
            continue
        tuples.append("|".join(str(row.get(field, "")) for field in (
            "artifact_id", "srr", "srr_accession", "artifact_role", "mate",
            "expected_bytes", "actual_bytes", "observed_bytes", "remote_md5",
            "local_md5", "local_sha256",
        )))
    return _sha256_lines(sorted(set(tuples))) if tuples else "NOT_APPLICABLE"


def material_scope_digest(selected_digest, identity_digest, approved_digest, expected_digest):
    values = {
        "selected_gsm_set_sha256": selected_digest or "NOT_APPLICABLE",
        "identity_scope_sha256": identity_digest or "NOT_APPLICABLE",
        "approved_srrs_sha256": approved_digest or "NOT_APPLICABLE",
        "expected_artifacts_sha256": expected_digest or "NOT_APPLICABLE",
    }
    return _sha256_lines([f"{name}={values[name]}" for name in sorted(values)])


def current_scope(gse_accession, identity_root, metadata_root=None, reconciliation_rows=None):
    identity_root = pathlib.Path(identity_root)
    metadata_root = pathlib.Path(metadata_root) if metadata_root else None
    selection_path = identity_root / "gsm_selection.tsv"
    if selection_path.is_file():
        _, selection = read_tsv(selection_path, ["gse_accession", "gsm_accession", "selection_mode"])
        _assert_single_gse(selection, gse_accession)
        selected = sorted({row.get("gsm_accession", "") for row in selection if row.get("gsm_accession", "")})
    else:
        selected = []
    manifest_path = identity_root / "accession_manifest.tsv"
    if not manifest_path.is_file() and (identity_root.parent / "09_manifest" / "accession_manifest.tsv").is_file():
        manifest_path = identity_root.parent / "09_manifest" / "accession_manifest.tsv"
    _, manifest = read_tsv(manifest_path) if manifest_path.is_file() else ([], [])
    nodes_path = identity_root / "identity_nodes.tsv"
    _, nodes = read_tsv(nodes_path) if nodes_path.is_file() else ([], [])
    edges_path = identity_root / "identity_edges.tsv"
    _, edges = read_tsv(edges_path) if edges_path.is_file() else ([], [])
    sample_rows = _read_optional(identity_root / "sample_metadata.tsv")
    library_rows = _read_optional(identity_root / "library_metadata.tsv")
    readiness_root = metadata_root or (identity_root.parent / "09_manifest")
    readiness_rows = _read_optional(readiness_root / "sample_readiness.tsv")
    evidence_rows = _read_optional(identity_root / "identity_evidence.tsv")
    if not selected:
        selected = sorted({row.get("gsm_accession", "") for row in manifest if row.get("selection_state") == "SELECTED" and row.get("gsm_accession", "")})
    approved_path = identity_root / "approved_srrs.sha256"
    if not approved_path.is_file() and (identity_root.parent / "09_manifest" / "approved_srrs.sha256").is_file():
        approved_path = identity_root.parent / "09_manifest" / "approved_srrs.sha256"
    approved_digest = read_hash_file(approved_path, missing="NOT_APPLICABLE")
    expected_rows = []
    expected_hash = "NOT_APPLICABLE"
    if metadata_root and (metadata_root / "expected_artifacts.tsv").is_file():
        _, expected_rows = read_tsv(metadata_root / "expected_artifacts.tsv")
        expected_hash = read_hash_file(metadata_root / "expected_artifacts.sha256", missing="UNRESOLVED")
    elif (identity_root / "expected_artifacts.tsv").is_file():
        _, expected_rows = read_tsv(identity_root / "expected_artifacts.tsv")
        expected_hash = read_hash_file(identity_root / "expected_artifacts.sha256", missing="UNRESOLVED")
    selected_digest = selected_gsm_set_digest(gse_accession, selected)
    identity_digest = identity_scope_digest(gse_accession, selected, nodes, edges, manifest)
    payload_digest = accepted_payload_digest(reconciliation_rows or [])
    roster_gsms = sorted({row.get("gsm_accession", "") for row in sample_rows if row.get("gsm_accession", "")})
    producer_digest = _record_digest(library_rows, ignored=("schema_version", "evidence_refs"))
    readiness_digest = _record_digest(readiness_rows, ignored=("schema_version", "evaluated_utc", "supporting_record_refs"))
    archive_rows = [row for row in manifest if row.get("gsm_accession", "") in set(selected)]
    archive_digest = _record_digest(archive_rows, ignored=("schema_version", "reason_codes"))
    source_digest = _record_digest(evidence_rows, ignored=("schema_version", "retrieval_utc", "raw_response_path", "response_sha256", "response_bytes"))
    return {
        "gse_accession": gse_accession, "selected_gsms": selected, "manifest": manifest,
        "nodes": nodes, "edges": edges, "expected_rows": expected_rows,
        "roster_gsms": roster_gsms, "producer_metadata_rows": library_rows, "readiness_rows": readiness_rows,
        "selected_gsm_set_sha256": selected_digest, "identity_scope_sha256": identity_digest,
        "approved_srrs_sha256": approved_digest, "expected_artifacts_sha256": expected_hash,
        "material_scope_sha256": material_scope_digest(selected_digest, identity_digest, approved_digest, expected_hash),
        "accepted_payload_sha256": payload_digest,
        "producer_metadata_sha256": producer_digest, "readiness_context_sha256": readiness_digest,
        "archive_status_sha256": archive_digest, "source_availability_sha256": source_digest,
        "producer_metadata_materiality": _context_materiality(library_rows),
        "readiness_materiality": _context_materiality(readiness_rows, readiness=True),
        "source_status": _source_status(evidence_rows),
        "archive_status": "REVIEW" if any(any(token in str(row).upper() for token in ("WITHDRAW", "SUPPRESS", "DEPRECATED")) for row in archive_rows) else "RESOLVED",
        "approved_srrs": sorted({row.get("srr_accession", "") for row in manifest if row.get("approval_state") == "APPROVED" and row.get("srr_accession", "")}),
        "identity_scope_tuples": identity_scope_tuples(gse_accession, selected, nodes, edges, manifest),
        "expected_scope_tuples": expected_scope_tuples(expected_rows),
    }


def _workflow_row(path):
    _, rows = read_tsv(path)
    return rows[0] if len(rows) == 1 else None


def _legacy_payload(root, manifest, inventory):
    rows = []
    for item in inventory:
        if item.get("artifact_type") == "FASTQ" or item.get("relative_path", "").startswith("02_fastq/"):
            rows.append({
                "artifact_id": item.get("relative_path", ""), "srr": item.get("srr_accession", ""),
                "artifact_role": item.get("mate", ""), "expected_bytes": item.get("file_size", ""),
                "actual_bytes": item.get("file_size", ""), "remote_md5": item.get("remote_source_md5", ""),
                "local_md5": item.get("local_md5", ""), "local_sha256": item.get("sha256", ""),
                "object_role": "EXPECTED_OBJECT", "state": "DELIVERED",
            })
    return accepted_payload_digest(rows), rows


def _legacy_candidate(path, gse_accession):
    root = pathlib.Path(path)
    workflow_path = root / "09_manifest" / "workflow_manifest.tsv"
    manifest_path = root / "09_manifest" / "accession_manifest.tsv"
    inventory_path = root / "09_manifest" / "artifact_inventory.tsv"
    identity_summary_path = root / "01_metadata" / "identity_summary.tsv"
    if not (workflow_path.is_file() and manifest_path.is_file() and inventory_path.is_file()):
        return None
    workflow = _workflow_row(workflow_path)
    _, manifest = read_tsv(manifest_path)
    _, inventory = read_tsv(inventory_path)
    observed_gse = workflow.get("gse_accession", "") if workflow else ""
    if not observed_gse and manifest:
        observed_gse = manifest[0].get("gse_accession", "")
    if observed_gse != gse_accession:
        return None
    success = workflow and workflow.get("top_level_result") == "SUCCESS" and workflow.get("publication_state") == "SUCCESS"
    approved = [row for row in manifest if row.get("approval_state") == "APPROVED"]
    counts_ok = success and int(workflow.get("approved_srr_count", "0") or 0) == int(workflow.get("delivered_srr_count", "-1") or -1)
    files_ok = success and workflow.get("expected_file_count") == workflow.get("delivered_file_count") and workflow.get("expected_bytes") == workflow.get("delivered_bytes")
    if not (success and approved and counts_ok and files_ok):
        return {"path": root, "classification": "FAILED_OR_STOPPED", "gse_accession": gse_accession, "evidence_refs": ["09_manifest/workflow_manifest.tsv"]}
    selected = sorted({row.get("gsm_accession", "") for row in approved if row.get("gsm_accession", "")})
    approved_hash = read_hash_file(root / "09_manifest/approved_srrs.sha256", missing="LEGACY_MISSING")
    identity_rows = []
    if identity_summary_path.is_file():
        _, identity_rows = read_tsv(identity_summary_path)
    identity_digest = _sha256_lines([
        f"gse_accession={gse_accession}",
        *["|".join(str(row.get(field, "")) for field in ("gsm_accession", "srx_accession", "srr_accession", "identity_state", "assay_eligibility", "scope_disposition")) for row in sorted(approved, key=lambda row: (row.get("gsm_accession", ""), row.get("srx_accession", ""), row.get("srr_accession", "")))],
    ])
    expected_digest = _sha256_lines([
        f"legacy_expected_scope={gse_accession}",
        *["|".join(str(row.get(field, "")) for field in ("gsm_accession", "srx_accession", "srr_accession", "library_layout", "expected_file_count", "expected_mates", "expected_bytes")) for row in sorted(approved, key=lambda row: (row.get("srr_accession", ""), row.get("gsm_accession", "")))],
    ])
    payload_digest, _ = _legacy_payload(root, manifest, inventory)
    material = material_scope_digest(selected_gsm_set_digest(gse_accession, selected), identity_digest, approved_hash, f"LEGACY_DERIVED:{expected_digest}")
    snapshot_id = f"LEGACY:{gse_accession}:{_sha256_lines([approved_hash, expected_digest, payload_digest])[:24]}"
    return {
        "path": root, "classification": "ACCEPTED_FORMAL", "gse_accession": gse_accession,
        "snapshot_id": snapshot_id, "snapshot_kind": "ACCEPTED_DELIVERY", "provenance_status": "LEGACY_DERIVED",
        "selected_gsms": selected, "approved_srrs": sorted({row.get("srr_accession", "") for row in approved}),
        "selected_gsm_set_sha256": selected_gsm_set_digest(gse_accession, selected),
        "identity_scope_sha256": identity_digest, "approved_srrs_sha256": approved_hash,
        "expected_artifacts_sha256": f"LEGACY_DERIVED:{expected_digest}", "material_scope_sha256": material,
        "accepted_payload_sha256": payload_digest, "delivery_completeness": "COMPLETE",
        "parent_snapshot_id": "", "relation_to_parent": "ROOT", "relation_reason": "LEGACY_FORMAL_EVIDENCE",
        "evidence_refs": ["09_manifest/workflow_manifest.tsv", "09_manifest/accession_manifest.tsv", "09_manifest/artifact_inventory.tsv"],
        "identity_rows": identity_rows, "manifest": manifest, "expected_scope_digest": expected_digest,
        "identity_scope_tuples": [
            "|".join(str(row.get(field, "")) for field in ("gsm_accession", "srx_accession", "srr_accession", "assay_eligibility", "scope_disposition"))
            for row in sorted(approved, key=lambda row: (row.get("gsm_accession", ""), row.get("srx_accession", ""), row.get("srr_accession", "")))
        ],
        "expected_scope_tuples": [],
    }


def classify_candidate(path, gse_accession):
    root = pathlib.Path(path).resolve()
    if not root.is_dir():
        return {"path": root, "classification": "NOT_A_PROJECT", "gse_accession": gse_accession, "evidence_refs": []}
    snapshot_path = root / "09_manifest" / "snapshot_identity.tsv"
    if not snapshot_path.is_file():
        snapshot_path = root / "snapshot_identity.tsv"
    comparison_path = root / "09_manifest" / "snapshot_comparison.tsv"
    if not comparison_path.is_file():
        comparison_path = root / "snapshot_comparison.tsv"
    comparison_rows = None
    if comparison_path.is_file():
        try:
            comparison_rows = validate_snapshot_comparison_file(comparison_path)
        except (OSError, LifecycleError, csv.Error) as error:
            return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession,
                    "evidence_refs": ["snapshot_comparison.tsv"], "reason_code": type(error).__name__}
    if snapshot_path.is_file():
        try:
            row = validate_snapshot_identity_file(snapshot_path, gse_accession)
            if comparison_rows is None:
                return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession,
                        "evidence_refs": ["snapshot_identity.tsv"], "reason_code": "INCOMPLETE_NATIVE_SNAPSHOT_EVIDENCE"}
            previous_ids = {item.get("previous_snapshot_id", "") for item in comparison_rows}
            if row.get("relation_to_parent") == "ROOT" and previous_ids != {""}:
                return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession,
                        "evidence_refs": ["snapshot_identity.tsv", "snapshot_comparison.tsv"], "reason_code": "INCOHERENT_SNAPSHOT_PARENT"}
            if row.get("relation_to_parent") in {"ADDITIVE", "SUPERSEDES"} and previous_ids != {row.get("parent_snapshot_id", "")}:
                return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession,
                        "evidence_refs": ["snapshot_identity.tsv", "snapshot_comparison.tsv"], "reason_code": "INCOHERENT_SNAPSHOT_PARENT"}
            workflow_path = root / "09_manifest" / "workflow_manifest.tsv"
            completeness_path = root / "09_manifest" / "delivery_completeness.tsv"
            if not (comparison_path.is_file() and workflow_path.is_file() and completeness_path.is_file()):
                return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession, "evidence_refs": ["snapshot_identity.tsv", "snapshot_comparison.tsv"], "reason_code": "INCOMPLETE_NATIVE_SNAPSHOT_EVIDENCE"}
            workflow = _workflow_row(workflow_path)
            completeness = read_tsv(completeness_path)[1]
            gse_rows = [item for item in completeness if item.get("entity_level") == "GSE"]
            gse_row = gse_rows[0] if len(gse_rows) == 1 else {}
            if (not workflow or workflow.get("top_level_result") != "SUCCESS"
                    or workflow.get("publication_state") != "SUCCESS"
                    or len(gse_rows) != 1 or gse_row.get("entity_accession") != gse_accession
                    or gse_row.get("completeness") != row.get("delivery_completeness")):
                return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession, "evidence_refs": ["snapshot_identity.tsv", "workflow_manifest.tsv", "delivery_completeness.tsv"], "reason_code": "INCOHERENT_NATIVE_PUBLICATION"}
            if row.get("formal_location") and pathlib.Path(row["formal_location"]).resolve() != root:
                return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession, "evidence_refs": ["snapshot_identity.tsv"], "reason_code": "NATIVE_FORMAL_LOCATION_MISMATCH"}
            try:
                validate_artifact_inventory(root)
            except (OSError, GateError, csv.Error):
                return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession,
                        "evidence_refs": ["09_manifest/artifact_inventory.tsv"],
                        "reason_code": "CANONICAL_ARTIFACT_INVENTORY_INVALID"}
            result = {"path": root, "classification": "ACCEPTED_FORMAL", "gse_accession": gse_accession, **row, "evidence_refs": ["snapshot_identity.tsv"]}
            try:
                reconciliation_path = root / "09_manifest" / "artifact_reconciliation.tsv"
                reconciliation = read_tsv(reconciliation_path)[1] if reconciliation_path.is_file() else []
                result.update(current_scope(gse_accession, root / "01_metadata", root / "09_manifest", reconciliation))
                result["accepted_payload_sha256"] = row.get("accepted_payload_sha256") or accepted_payload_digest(reconciliation)
            except (OSError, LifecycleError, csv.Error):
                return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession,
                        "evidence_refs": ["snapshot_identity.tsv", "snapshot_comparison.tsv", "delivery_completeness.tsv"],
                        "reason_code": "INCOHERENT_NATIVE_CANONICAL_RECORDS"}
            return result
        except (OSError, LifecycleError, csv.Error) as error:
            return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession, "evidence_refs": ["snapshot_identity.tsv"], "reason_code": type(error).__name__}
    try:
        legacy = _legacy_candidate(root, gse_accession)
        if legacy and legacy.get("classification") == "ACCEPTED_FORMAL":
            validate_artifact_inventory(root)
    except (OSError, GateError, csv.Error):
        return {"path": root, "classification": "AMBIGUOUS", "gse_accession": gse_accession,
                "evidence_refs": ["09_manifest/artifact_inventory.tsv"],
                "reason_code": "CANONICAL_ARTIFACT_INVENTORY_INVALID"}
    if legacy:
        return legacy
    if comparison_path.is_file():
        return {"path": root, "classification": "OBSERVATION_ONLY", "gse_accession": gse_accession, "evidence_refs": ["snapshot_comparison.tsv"]}
    if (root / "09_manifest" / "workflow_manifest.tsv").is_file():
        workflow = _workflow_row(root / "09_manifest" / "workflow_manifest.tsv")
        if workflow and workflow.get("top_level_result") in {"FAILURE", "STOPPED_FOR_REVIEW"}:
            return {"path": root, "classification": "FAILED_OR_STOPPED", "gse_accession": gse_accession, "evidence_refs": ["09_manifest/workflow_manifest.tsv"]}
    if ((".candidate." in root.name or ".work." in root.name or ".recovery." in root.name)
            and any((root / marker).exists() for marker in ("00_source", "01_metadata", "08_logs", "09_manifest", "full-out"))):
        return {"path": root, "classification": "UNFINISHED", "gse_accession": gse_accession, "evidence_refs": ["candidate/work/recovery markers"]}
    if (root / "00_source" / "phase_ii_metadata_validation").is_dir() or (root / "metadata_validation_summary.tsv").is_file():
        return {"path": root, "classification": "VALIDATION_ONLY", "gse_accession": gse_accession, "evidence_refs": ["metadata_validation_summary.tsv"]}
    if (root / "identity_summary.tsv").is_file() or (root / "01_metadata" / "identity_summary.tsv").is_file():
        return {"path": root, "classification": "OBSERVATION_ONLY", "gse_accession": gse_accession, "evidence_refs": ["identity_summary.tsv"]}
    return {"path": root, "classification": "NOT_A_PROJECT", "gse_accession": gse_accession, "evidence_refs": []}


def discover_prior_candidates(formal_root, gse_accession):
    root = pathlib.Path(formal_root).resolve()
    if not root.is_dir():
        return []
    candidates = []
    for child in sorted(root.iterdir(), key=lambda item: item.name):
        if not child.is_dir():
            continue
        result = classify_candidate(child, gse_accession)
        if result.get("classification") != "NOT_A_PROJECT":
            candidates.append(result)
    return candidates


def _lineage_check(accepted):
    ids = [row.get("snapshot_id", "") for row in accepted]
    if len(ids) != len(set(ids)):
        return None, "DUPLICATE_SNAPSHOT_ID"
    by_id = {row["snapshot_id"]: row for row in accepted}
    children = defaultdict(list)
    for row in accepted:
        relation = row.get("relation_to_parent", "ROOT")
        parent = row.get("parent_snapshot_id", "")
        if relation == "ROOT":
            if parent:
                return None, "ROOT_WITH_PARENT"
        elif relation in {"ADDITIVE", "SUPERSEDES"}:
            if not parent or parent not in by_id or parent == row.get("snapshot_id"):
                return None, "BROKEN_SNAPSHOT_PARENT"
            children[parent].append(row.get("snapshot_id"))
        else:
            return None, "UNKNOWN_SNAPSHOT_RELATION"
    visiting, visited = set(), set()
    def visit(node):
        if node in visiting:
            return False
        if node in visited:
            return True
        visiting.add(node)
        parent = by_id[node].get("parent_snapshot_id", "")
        if parent and not visit(parent):
            return False
        visiting.remove(node); visited.add(node); return True
    if any(not visit(node) for node in by_id):
        return None, "SNAPSHOT_LINEAGE_CYCLE"
    roots = [snapshot_id for snapshot_id, row in by_id.items() if not row.get("parent_snapshot_id", "")]
    if len(roots) != 1:
        return None, "PRIOR_SNAPSHOT_AMBIGUOUS"
    heads = sorted(snapshot_id for snapshot_id in by_id if not children.get(snapshot_id))
    if len(heads) != 1:
        return None, "PRIOR_SNAPSHOT_AMBIGUOUS"
    return by_id[heads[0]], ""


def select_prior_head(candidates, gse_accession):
    accepted = [row for row in candidates if row.get("classification") == "ACCEPTED_FORMAL" and row.get("gse_accession") == gse_accession]
    ambiguous = [row for row in candidates if row.get("classification") == "AMBIGUOUS"]
    if ambiguous:
        return None, "PRIOR_SNAPSHOT_AMBIGUOUS"
    if not accepted:
        return None, "NO_PRIOR_ACCEPTED_SNAPSHOT"
    return _lineage_check(accepted)


def _set_change(previous, current):
    previous, current = set(previous), set(current)
    if previous == current:
        return "UNCHANGED", ""
    if previous < current:
        return "ADDITIVE", "ADDITIVE_SCOPE_NOT_PURE_SUPERSET" if not current else ""
    if current < previous:
        return "SUBTRACTIVE", "IDENTITY_DESCENDANT_REMOVED"
    return "MUTATIVE", "IDENTITY_RELATIONSHIP_MUTATED"


def compare_scope(current, prior, comparison_id=None, observation_id=None, observation_utc=None):
    comparison_id = comparison_id or new_occurrence_id("comparison")
    observation_id = observation_id or comparison_id
    observation_utc = observation_utc or utc_now()
    rows = []
    if prior is None:
        for dimension in REQUIRED_DIMENSIONS:
            rows.append({
                "schema_version": SCHEMA, "comparison_id": comparison_id, "gse_accession": current["gse_accession"],
                "observation_utc": observation_utc, "previous_snapshot_id": "", "previous_snapshot_provenance": "",
                "current_observation_id": observation_id, "dimension": dimension, "entity_level": "GSE",
                "entity_key": current["gse_accession"], "previous_value_or_digest": "",
                "current_value_or_digest": current.get(_dimension_field(dimension), ""), "change_class": "NO_PRIOR",
                "materiality": "NOT_APPLICABLE", "review_disposition": "FIRST_SNAPSHOT",
                "acquisition_action": "FULL_ACQUISITION", "reason_code": "NO_PRIOR_ACCEPTED_SNAPSHOT",
                "source_status": "RESOLVED", "evidence_refs": "current canonical records",
            })
        return sorted(rows, key=_comparison_key), {"comparison_id": comparison_id, "observation_id": observation_id, "change_class": "NO_PRIOR", "action": "FULL_ACQUISITION", "review": "FIRST_SNAPSHOT", "reason": "NO_PRIOR_ACCEPTED_SNAPSHOT"}

    prior_id = prior.get("snapshot_id", "")
    prior_provenance = prior.get("provenance_status", "V05_NATIVE")
    if prior_provenance == "LEGACY_DERIVED" and str(prior.get("expected_artifacts_sha256", "")).startswith("LEGACY_DERIVED:"):
        legacy_limited = True
    else:
        legacy_limited = False
    fields = {
        "POPULATION": "selected_gsm_set_sha256", "IDENTITY_SCOPE": "identity_scope_sha256",
        "APPROVED_SRR_SCOPE": "approved_srrs_sha256", "EXPECTED_ARTIFACT_SCOPE": "expected_artifacts_sha256",
        "ACCEPTED_PAYLOAD": "accepted_payload_sha256", "PRODUCER_METADATA": "producer_metadata_sha256",
        "READINESS_CONTEXT": "readiness_context_sha256", "ARCHIVE_STATUS": "archive_status_sha256",
        "SOURCE_AVAILABILITY": "source_availability_sha256",
    }
    current_approved = set(current.get("approved_srrs", [])); previous_approved = set(prior.get("approved_srrs", []))
    current_expected = set(current.get("expected_scope_tuples", [])); previous_expected = set(prior.get("expected_scope_tuples", []))
    identity_current = set(current.get("identity_scope_tuples", [])); identity_previous = set(prior.get("identity_scope_tuples", []))
    additive_dimensions = {
        "IDENTITY_SCOPE": bool(identity_previous and identity_previous < identity_current),
        "APPROVED_SRR_SCOPE": bool(previous_approved and previous_approved < current_approved),
        "EXPECTED_ARTIFACT_SCOPE": bool(previous_expected and previous_expected < current_expected),
    }
    decisions = []
    for dimension in REQUIRED_DIMENSIONS:
        field = fields.get(dimension)
        previous = prior.get(field, "") if field else ""
        current_value = current.get(field, "") if field else ""
        if dimension == "PRIOR_SNAPSHOT":
            change, materiality, review, action, reason = "UNCHANGED", "NOT_APPLICABLE", "PROCEED", "NO_ACQUISITION", "MATERIAL_SCOPE_UNCHANGED"
        elif dimension in {"PRODUCER_METADATA", "READINESS_CONTEXT"}:
            context_changed = previous != current_value
            context_materiality = current.get("producer_metadata_materiality", "RECORD_ONLY") if dimension == "PRODUCER_METADATA" else current.get("readiness_materiality", "RECORD_ONLY")
            if context_changed and context_materiality == "REVIEW":
                change, materiality, review, action, reason = "MUTATIVE", "REVIEW_BEFORE_DECISION", "STOP_FOR_REVIEW", "BLOCKED", "PRODUCER_CONTEXT_CHANGED" if dimension == "PRODUCER_METADATA" else "READINESS_CONTEXT_CHANGED"
            elif context_changed:
                change, materiality, review, action, reason = "RECORD_ONLY_CHANGE", "RECORD_ONLY", "RECORD_ONLY", "NO_ACQUISITION", "PRODUCER_CONTEXT_CHANGED" if dimension == "PRODUCER_METADATA" else "READINESS_CONTEXT_CHANGED"
            else:
                change, materiality, review, action, reason = "UNCHANGED", "RECORD_ONLY", "RECORD_ONLY", "NO_ACQUISITION", ""
        elif dimension in {"ARCHIVE_STATUS", "SOURCE_AVAILABILITY"}:
            current_status = current.get("archive_status" if dimension == "ARCHIVE_STATUS" else "source_status", "RESOLVED")
            if current_status == "TEMPORARY_UNAVAILABLE":
                change, materiality, review, action, reason = "UNRESOLVED", "UNRESOLVED", "STOP_FOR_REVIEW", "BLOCKED", "SOURCE_TEMPORARILY_UNAVAILABLE"
            elif current_status == "POSITIVE_CONFLICT":
                change, materiality, review, action, reason = "MUTATIVE", "REVIEW_BEFORE_DECISION", "STOP_FOR_REVIEW", "BLOCKED", "ARCHIVE_STATUS_REVIEW_REQUIRED"
            elif current_status == "REVIEW":
                change, materiality, review, action, reason = "MUTATIVE", "REVIEW_BEFORE_DECISION", "STOP_FOR_REVIEW", "BLOCKED", "ARCHIVE_STATUS_REVIEW_REQUIRED"
            elif previous != current_value:
                change, materiality, review, action, reason = "RECORD_ONLY_CHANGE", "RECORD_ONLY", "RECORD_ONLY", "NO_ACQUISITION", "ARCHIVE_STATUS_REVIEW_REQUIRED" if dimension == "ARCHIVE_STATUS" else "SOURCE_AVAILABILITY_CHANGED"
            else:
                change, materiality, review, action, reason = "UNCHANGED", "RECORD_ONLY", "RECORD_ONLY", "NO_ACQUISITION", ""
        elif legacy_limited and dimension == "EXPECTED_ARTIFACT_SCOPE":
            change, materiality, review, action, reason = "UNRESOLVED", "UNRESOLVED", "STOP_FOR_REVIEW", "BLOCKED", "LEGACY_EVIDENCE_INSUFFICIENT"
        elif previous == current_value:
            change, materiality, review, action, reason = "UNCHANGED", "NOT_APPLICABLE", "PROCEED", "NO_ACQUISITION", "MATERIAL_SCOPE_UNCHANGED"
        elif dimension == "ACCEPTED_PAYLOAD" and current_value == "NOT_APPLICABLE":
            # A pre-acquisition observation has no delivered payload to
            # compare; the new accepted payload is recorded only after
            # qualification.  An unobservable value cannot block a pure
            # additive superset at decision time.
            change, materiality, review, action, reason = "RECORD_ONLY_CHANGE", "RECORD_ONLY", "RECORD_ONLY", "NO_ACQUISITION", "ACCEPTED_PAYLOAD_NOT_OBSERVED"
        elif dimension == "EXPECTED_ARTIFACT_SCOPE" and current_expected == previous_expected:
            change, materiality, review, action, reason = "RECORD_ONLY_CHANGE", "RECORD_ONLY", "RECORD_ONLY", "NO_ACQUISITION", "EXPECTED_ARTIFACT_PRESENTATION_CHANGED"
        elif additive_dimensions.get(dimension):
            change, materiality, review, action = "ADDITIVE", "MATERIAL_NEW_SNAPSHOT", "PROCEED", "ADDITIVE_ACQUISITION"
            reason = {
                "IDENTITY_SCOPE": "IN_SCOPE_SRX_ADDED" if identity_previous < identity_current else "IN_SCOPE_SRR_ADDED",
                "APPROVED_SRR_SCOPE": "IN_SCOPE_SRR_ADDED",
                "EXPECTED_ARTIFACT_SCOPE": "EXPECTED_ARTIFACT_SCOPE_CHANGED",
            }[dimension]
        else:
            change, materiality, review, action, reason = "MUTATIVE", "REVIEW_BEFORE_DECISION", "STOP_FOR_REVIEW", "BLOCKED", "APPROVED_SRR_SCOPE_CHANGED" if dimension == "APPROVED_SRR_SCOPE" else "EXPECTED_ARTIFACT_SCOPE_CHANGED" if dimension == "EXPECTED_ARTIFACT_SCOPE" else "IDENTITY_RELATIONSHIP_MUTATED" if dimension == "IDENTITY_SCOPE" else "SELECTED_GSM_SET_CHANGED" if dimension == "POPULATION" else "REMOTE_CONTENT_FACT_CHANGED"
        source_status = "LEGACY_LIMITED" if legacy_limited and dimension in {"PRIOR_SNAPSHOT", "EXPECTED_ARTIFACT_SCOPE", "ACCEPTED_PAYLOAD"} else "RESOLVED"
        rows.append({
            "schema_version": SCHEMA, "comparison_id": comparison_id, "gse_accession": current["gse_accession"],
            "observation_utc": observation_utc, "previous_snapshot_id": prior_id, "previous_snapshot_provenance": prior_provenance,
            "current_observation_id": observation_id, "dimension": dimension, "entity_level": "GSE", "entity_key": current["gse_accession"],
            "previous_value_or_digest": previous, "current_value_or_digest": current_value, "change_class": change,
            "materiality": materiality, "review_disposition": review, "acquisition_action": action,
            "reason_code": reason, "source_status": source_status, "evidence_refs": ";".join(prior.get("evidence_refs", [])),
        })
        decisions.append((dimension, change, materiality, action, reason))

    pure_additive = bool(previous_approved and previous_approved < current_approved and previous_expected <= current_expected and identity_previous <= identity_current)
    same_material = (
        all(item[1] == "UNCHANGED" or (item[0] == "EXPECTED_ARTIFACT_SCOPE" and item[1] == "RECORD_ONLY_CHANGE")
            for item in decisions if item[0] in {"POPULATION", "IDENTITY_SCOPE", "APPROVED_SRR_SCOPE", "EXPECTED_ARTIFACT_SCOPE"})
        and all(item[3] != "BLOCKED" and item[2] not in {"REVIEW_BEFORE_DECISION", "UNRESOLVED"} for item in decisions)
        and not legacy_limited
    )
    if same_material:
        action, overall, review, reason = "REUSED_EXISTING", "UNCHANGED", "REUSE_EXISTING", "MATERIAL_SCOPE_UNCHANGED"
    elif pure_additive and all(item[1] not in {"SUBTRACTIVE", "MUTATIVE", "UNRESOLVED"} for item in decisions):
        action, overall, review, reason = "ADDITIVE_ACQUISITION", "ADDITIVE", "PROCEED", "IN_SCOPE_SRR_ADDED"
    elif any(item[1] in {"SUBTRACTIVE", "MUTATIVE", "UNRESOLVED"} for item in decisions) or legacy_limited:
        action, overall, review, reason = "BLOCKED", "UNRESOLVED", "STOP_FOR_REVIEW", "LEGACY_EVIDENCE_INSUFFICIENT" if legacy_limited else "IDENTITY_RELATIONSHIP_MUTATED"
    else:
        action, overall, review, reason = "FULL_ACQUISITION", "MUTATIVE", "STOP_FOR_REVIEW", "SELECTED_GSM_SET_CHANGED"
    entity_rows = []
    previous_roster = set(prior.get("roster_gsms", [])); current_roster = set(current.get("roster_gsms", []))
    previous_selected = set(prior.get("selected_gsms", [])); current_selected = set(current.get("selected_gsms", []))
    for gsm in sorted(current_roster - previous_roster):
        if gsm not in current_selected:
            entity_rows.append(("POPULATION", "GSM", gsm, "", "ROSTER_PRESENT", "NEW_GSM", "RECORD_ONLY", "RECORD_ONLY", "NO_ACQUISITION", "NEW_GSM_NOT_AUTO_SELECTED"))
    for gsm in sorted((previous_selected ^ current_selected)):
        added = gsm in current_selected
        entity_rows.append(("POPULATION", "GSM", gsm, "SELECTED" if not added else "", "SELECTED" if added else "", "MUTATIVE", "MATERIAL_NEW_SNAPSHOT", "STOP_FOR_REVIEW", "BLOCKED", "SELECTED_GSM_SET_CHANGED"))
    for srr in sorted(current_approved - previous_approved):
        entity_rows.append(("APPROVED_SRR_SCOPE", "SRR", srr, "", "APPROVED", "ADDITIVE", "MATERIAL_NEW_SNAPSHOT", "PROCEED", "ADDITIVE_ACQUISITION", "IN_SCOPE_SRR_ADDED"))
    for srr in sorted(previous_approved - current_approved):
        entity_rows.append(("APPROVED_SRR_SCOPE", "SRR", srr, "APPROVED", "", "SUBTRACTIVE", "REVIEW_BEFORE_DECISION", "STOP_FOR_REVIEW", "BLOCKED", "APPROVED_SRR_SCOPE_CHANGED"))
    for dimension, level, key, previous_value, current_value, change, materiality, review, entity_action, reason in entity_rows:
        rows.append({
            "schema_version": SCHEMA, "comparison_id": comparison_id, "gse_accession": current["gse_accession"],
            "observation_utc": observation_utc, "previous_snapshot_id": prior_id, "previous_snapshot_provenance": prior_provenance,
            "current_observation_id": observation_id, "dimension": dimension, "entity_level": level, "entity_key": key,
            "previous_value_or_digest": previous_value, "current_value_or_digest": current_value, "change_class": change,
            "materiality": materiality, "review_disposition": review, "acquisition_action": entity_action,
            "reason_code": reason, "source_status": "RESOLVED", "evidence_refs": ";".join(prior.get("evidence_refs", [])),
        })
    return sorted(rows, key=_comparison_key), {"comparison_id": comparison_id, "observation_id": observation_id, "change_class": overall, "action": action, "review": review, "reason": reason, "pure_additive": pure_additive}


def _dimension_field(dimension):
    return {
        "POPULATION": "selected_gsm_set_sha256", "IDENTITY_SCOPE": "identity_scope_sha256",
        "APPROVED_SRR_SCOPE": "approved_srrs_sha256", "EXPECTED_ARTIFACT_SCOPE": "expected_artifacts_sha256",
        "ACCEPTED_PAYLOAD": "accepted_payload_sha256",
    }.get(dimension, "")


def _comparison_key(row):
    return (row.get("dimension", ""), row.get("entity_level", ""), row.get("entity_key", ""), row.get("reason_code", ""))


_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def _validate_exact_fields(fields, expected, label):
    if list(fields) != list(expected):
        raise LifecycleError(f"{label} has an invalid header")


def _validate_snapshot_identity_row(row):
    required = set(SNAPSHOT_IDENTITY_FIELDS)
    if set(row) != required:
        raise LifecycleError("snapshot identity has an invalid field set")
    if not row.get("snapshot_id") or not row.get("gse_accession"):
        raise LifecycleError("snapshot identity requires snapshot_id and GSE")
    if row.get("top_level_status") != "SUCCESS":
        raise LifecycleError("only accepted SUCCESS snapshots may receive snapshot_identity.tsv")
    if row.get("provenance_status") != "V05_NATIVE":
        raise LifecycleError("legacy-derived provenance cannot be written as a native snapshot")
    kind = row.get("snapshot_kind")
    completeness = row.get("delivery_completeness")
    if kind == "ACCEPTED_DELIVERY" and completeness != "COMPLETE":
        raise LifecycleError("accepted delivery snapshot must be COMPLETE")
    if kind == "ACCEPTED_METADATA_ONLY" and completeness != "NONE":
        raise LifecycleError("accepted metadata-only snapshot must be NONE")
    if kind not in {"ACCEPTED_DELIVERY", "ACCEPTED_METADATA_ONLY"}:
        raise LifecycleError("snapshot identity has an unsupported snapshot kind")
    if completeness not in {"COMPLETE", "NONE"}:
        raise LifecycleError("snapshot identity has an unsupported delivery completeness")
    for field in ("selected_gsm_set_sha256", "identity_scope_sha256", "approved_srrs_sha256",
                  "expected_artifacts_sha256", "material_scope_sha256", "accepted_payload_sha256"):
        value = row.get(field, "")
        if value != "NOT_APPLICABLE" and not _SHA256_RE.fullmatch(value or ""):
            raise LifecycleError(f"snapshot identity has an invalid digest: {field}")
    relation = row.get("relation_to_parent")
    parent = row.get("parent_snapshot_id", "")
    if relation == "ROOT":
        if parent:
            raise LifecycleError("ROOT snapshot identity cannot have a parent")
    elif relation in {"ADDITIVE", "SUPERSEDES"}:
        if not parent or parent == row.get("snapshot_id") or not row.get("relation_reason"):
            raise LifecycleError("snapshot identity has invalid parent semantics")
    else:
        raise LifecycleError("snapshot identity has an unsupported parent relation")


def _validate_snapshot_comparison_rows(fields, rows):
    _validate_exact_fields(fields, SNAPSHOT_COMPARISON_FIELDS, "snapshot comparison")
    if not rows:
        raise LifecycleError("snapshot comparison cannot be empty")
    comparison_ids = {row.get("comparison_id", "") for row in rows}
    gs = {row.get("gse_accession", "") for row in rows}
    observations = {row.get("current_observation_id", "") for row in rows}
    previous_ids = {row.get("previous_snapshot_id", "") for row in rows}
    previous_provenance = {row.get("previous_snapshot_provenance", "") for row in rows}
    if len(comparison_ids) != 1 or not next(iter(comparison_ids)):
        raise LifecycleError("snapshot comparison has missing or mixed comparison_id")
    if len(gs) != 1 or not next(iter(gs)):
        raise LifecycleError("snapshot comparison has missing or mixed GSE")
    if len(observations) != 1 or not next(iter(observations)):
        raise LifecycleError("snapshot comparison has missing or mixed observation identity")
    if len(previous_ids) != 1 or len(previous_provenance) != 1:
        raise LifecycleError("snapshot comparison has inconsistent prior provenance")
    previous_id = next(iter(previous_ids))
    provenance = next(iter(previous_provenance))
    if bool(previous_id) != bool(provenance):
        raise LifecycleError("snapshot comparison has mismatched prior identity/provenance")
    keys = []
    dimensions = set()
    for row in rows:
        dimension = row.get("dimension", "")
        key = (row.get("comparison_id", ""), dimension, row.get("entity_level", ""), row.get("entity_key", ""))
        if not dimension or dimension not in REQUIRED_DIMENSIONS or not row.get("entity_level") or not row.get("entity_key"):
            raise LifecycleError("snapshot comparison has an unknown or incomplete dimension")
        keys.append(key)
        dimensions.add(dimension)
        if (row.get("change_class") not in CHANGE_CLASSES
                or row.get("materiality") not in MATERIALITIES
                or row.get("review_disposition") not in REVIEW_DISPOSITIONS
                or row.get("acquisition_action") not in ACQUISITION_ACTIONS
                or row.get("source_status") not in SOURCE_STATUSES):
            raise LifecycleError("snapshot comparison contains an unknown bounded state")
        change = row.get("change_class")
        action = row.get("acquisition_action")
        review = row.get("review_disposition")
        if change == "NO_PRIOR" and (row.get("materiality") != "NOT_APPLICABLE" or review != "FIRST_SNAPSHOT" or action != "FULL_ACQUISITION"):
            raise LifecycleError("NO_PRIOR comparison row has incompatible decision fields")
        if change == "ADDITIVE" and action != "ADDITIVE_ACQUISITION":
            raise LifecycleError("ADDITIVE comparison row has incompatible acquisition action")
        if change in {"SUBTRACTIVE", "MUTATIVE", "UNRESOLVED"} and (review != "STOP_FOR_REVIEW" or action != "BLOCKED"):
            raise LifecycleError("review-required comparison row is not fail-closed")
        if change == "RECORD_ONLY_CHANGE" and (row.get("materiality") != "RECORD_ONLY" or action != "NO_ACQUISITION"):
            raise LifecycleError("record-only comparison row has incompatible decision fields")
    if len(keys) != len(set(keys)):
        raise LifecycleError("snapshot comparison contains duplicate row keys")
    if dimensions != set(REQUIRED_DIMENSIONS):
        raise LifecycleError("snapshot comparison is missing required lifecycle dimensions")


def validate_snapshot_identity_file(path, gse_accession=None):
    fields, rows = read_tsv(path)
    _validate_exact_fields(fields, SNAPSHOT_IDENTITY_FIELDS, "snapshot identity")
    if len(rows) != 1:
        raise LifecycleError("snapshot identity must contain exactly one row")
    _validate_snapshot_identity_row(rows[0])
    if gse_accession and rows[0].get("gse_accession") != gse_accession:
        raise LifecycleError("snapshot identity GSE does not match requested GSE")
    return rows[0]


def validate_snapshot_comparison_file(path):
    fields, rows = read_tsv(path)
    _validate_snapshot_comparison_rows(fields, rows)
    return rows


def write_snapshot_comparison(path, rows):
    _validate_snapshot_comparison_rows(SNAPSHOT_COMPARISON_FIELDS, rows)
    write_tsv_atomic(path, SNAPSHOT_COMPARISON_FIELDS, sorted(rows, key=_comparison_key))


def snapshot_identity_row(current, snapshot_id, started, completed, parent=None, relation="ROOT", relation_reason="", top_level_status="SUCCESS", delivery_completeness="COMPLETE", formal_location="", software_version="0.5.0", toolchain_refs="", supporting_refs=""):
    parent = parent or {}
    return {
        "schema_version": SCHEMA, "snapshot_id": snapshot_id, "snapshot_kind": "ACCEPTED_METADATA_ONLY" if delivery_completeness == "NONE" and not current.get("expected_rows") else "ACCEPTED_DELIVERY",
        "gse_accession": current["gse_accession"], "observation_started_utc": started, "observation_completed_utc": completed,
        "selected_gsm_set_sha256": current.get("selected_gsm_set_sha256", ""), "identity_scope_sha256": current.get("identity_scope_sha256", ""),
        "approved_srrs_sha256": current.get("approved_srrs_sha256", "NOT_APPLICABLE"), "expected_artifacts_sha256": current.get("expected_artifacts_sha256", "NOT_APPLICABLE"),
        "material_scope_sha256": current.get("material_scope_sha256", ""), "accepted_payload_sha256": current.get("accepted_payload_sha256", "NOT_APPLICABLE"),
        "parent_snapshot_id": parent.get("snapshot_id", ""), "relation_to_parent": relation, "relation_reason": relation_reason,
        "provenance_status": "V05_NATIVE", "top_level_status": top_level_status, "delivery_completeness": delivery_completeness,
        "formal_location": formal_location, "software_version": software_version, "toolchain_provenance_refs": toolchain_refs,
        "supporting_record_refs": supporting_refs,
    }


def write_snapshot_identity(path, row):
    _validate_snapshot_identity_row(row)
    write_tsv_atomic(path, SNAPSHOT_IDENTITY_FIELDS, [row])


def requalify_inherited_artifacts(current_expected_rows, prior, current_gse, delta_srrs):
    """Requalify inherited files without re-downloading or mutating the source.

    The qualified artifacts remain owned by the accepted prior snapshot.  The
    delivery controller copies the qualified bytes into the new candidate so a
    published additive delivery is physically self-contained; this function
    only re-verifies the accepted source and records its provenance.
    """
    prior_root = pathlib.Path(prior["path"]).resolve()
    prior_rows = []
    recon_path = prior_root / "09_manifest" / "artifact_reconciliation.tsv"
    if recon_path.is_file():
        _, prior_rows = read_tsv(recon_path)
    inventory_path = prior_root / "09_manifest" / "artifact_inventory.tsv"
    inventory_rows = read_tsv(inventory_path)[1] if inventory_path.is_file() else []
    # Canonical delivery-local membership of the prior FASTQ objects.  The
    # published reconciliation records where an object was observed, which for
    # v1.5.0 deliveries is only the FASTQ basename, while the delivery-local
    # object itself lives under 02_fastq/.  The inventory is the only fallback
    # that may locate a source object; it is never an open directory search.
    inventory_paths = defaultdict(list)
    for row in inventory_rows:
        relative = row.get("relative_path", "")
        if row.get("artifact_type") == "FASTQ" or relative.startswith("02_fastq/"):
            inventory_paths[pathlib.PurePosixPath(relative).name].append(relative)
    if not prior_rows and inventory_rows:
        for row in inventory_rows:
            if row.get("artifact_type") == "FASTQ" or row.get("relative_path", "").startswith("02_fastq/"):
                prior_rows.append({
                    "artifact_id": row.get("relative_path", ""),
                    "srr_accession": row.get("srr_accession", ""),
                    "artifact_role": row.get("mate", ""),
                    "expected_basename": row.get("local_basename", ""),
                    "observed_relative_path": row.get("relative_path", ""),
                    "expected_bytes": row.get("file_size", ""),
                    "observed_bytes": row.get("file_size", ""),
                    "remote_md5": row.get("remote_source_md5", ""),
                    "local_md5": row.get("local_md5", ""),
                    "local_sha256": row.get("sha256", ""),
                    "file_qualification": "QUALIFIED",
                    "mapping": "CONFIRMED",
                    "srr_completeness": "COMPLETE",
                    "observation": "PRESENT",
                    "source_snapshot_id": prior.get("snapshot_id", ""),
                    "source_artifact_ref": f"{prior.get('snapshot_id', '')}#artifact_id={row.get('relative_path', '')}",
                })
    delta = set(delta_srrs)
    expected_ids = [row.get("artifact_id", "") for row in current_expected_rows]
    if any(not value for value in expected_ids) or len(expected_ids) != len(set(expected_ids)):
        raise LifecycleError("INHERITED_ARTIFACT_EXPECTED_SCOPE_INVALID")
    expected_gses = {row.get("gse_accession", "") for row in current_expected_rows if row.get("gse_accession", "")}
    if expected_gses and expected_gses != {current_gse}:
        raise LifecycleError("INHERITED_ARTIFACT_GSE_MISMATCH")
    by_srr = defaultdict(list)
    for row in current_expected_rows:
        by_srr[row.get("srr_accession", "")].append(row)
    for srr, rows in by_srr.items():
        layouts = {row.get("library_layout", "") for row in rows}
        roles = sorted(row.get("artifact_role", "") for row in rows)
        if not ((layouts == {"SINGLE"} and roles == ["SINGLE"])
                or (layouts == {"PAIRED"} and roles == ["R1", "R2"])):
            raise LifecycleError("INHERITED_ARTIFACT_EXPECTED_CARDINALITY_INVALID")
    prior_by_id = defaultdict(list)
    prior_by_path = defaultdict(list)
    prior_by_basename = defaultdict(list)
    for row in prior_rows:
        artifact_id = row.get("artifact_id", "")
        if artifact_id:
            prior_by_id[artifact_id].append(row)
        relative = row.get("observed_relative_path", "")
        if relative:
            prior_by_path[relative].append(row)
            prior_by_basename[pathlib.Path(relative).name].append(row)
    if set(prior_by_id) - set(expected_ids):
        raise LifecycleError("INHERITED_ARTIFACT_UNEXPECTED_PRIOR")
    inherited = []
    errors = []
    for expected in current_expected_rows:
        srr = expected.get("srr_accession", "")
        if srr in delta:
            continue
        artifact_id = expected.get("artifact_id", "")
        matches = prior_by_id.get(artifact_id, [])
        if len(matches) != 1:
            errors.append("INHERITED_ARTIFACT_MAPPING_AMBIGUOUS")
            continue
        prior_row = matches[0]
        prior_srr = prior_row.get("srr_accession", "") or prior_row.get("srr", "")
        prior_role = prior_row.get("artifact_role", "") or prior_row.get("mate", "")
        if prior_srr != srr or prior_role != expected.get("artifact_role", ""):
            errors.append("INHERITED_ARTIFACT_MAPPING_MISMATCH")
            continue
        if prior_row.get("gse_accession") and prior_row.get("gse_accession") != current_gse:
            errors.append("INHERITED_ARTIFACT_GSE_MISMATCH")
            continue
        prior_snapshot = prior.get("snapshot_id", "")
        if prior_row.get("source_snapshot_id") and prior_row.get("source_snapshot_id") != prior_snapshot:
            errors.append("INHERITED_ARTIFACT_SOURCE_MISMATCH")
            continue
        expected_ref = f"{prior_snapshot}#artifact_id={artifact_id}"
        if prior_row.get("source_artifact_ref") and prior_row.get("source_artifact_ref") != expected_ref:
            errors.append("INHERITED_ARTIFACT_SOURCE_MISMATCH")
            continue
        if ((prior_row.get("observation") and prior_row.get("observation") != "PRESENT")
                or (prior_row.get("mapping") and prior_row.get("mapping") != "CONFIRMED")
                or (prior_row.get("file_qualification") and prior_row.get("file_qualification") != "QUALIFIED")
                or (prior_row.get("srr_completeness") and prior_row.get("srr_completeness") != "COMPLETE")):
            errors.append("INHERITED_ARTIFACT_PRIOR_QUALIFICATION_INVALID")
            continue
        relative = prior_row.get("observed_relative_path", "") or ("02_fastq/" + prior_row.get("expected_basename", ""))
        raw_path = prior_root / relative
        source_path = raw_path.resolve()
        if not relative or pathlib.Path(relative).is_absolute() or ".." in pathlib.PurePosixPath(relative).parts or raw_path.is_symlink():
            errors.append("INHERITED_ARTIFACT_PATH_UNSAFE")
            continue
        try:
            source_path.relative_to(prior_root)
        except ValueError:
            errors.append("INHERITED_ARTIFACT_PATH_UNSAFE")
            continue
        if not source_path.is_file() or not source_path.stat().st_mode & 0o100000:
            # v1.5.0 reconciliation records the observed FASTQ basename while
            # the delivery-local object lives under 02_fastq/.  Accept that
            # canonical location only when the prior inventory confirms one
            # exact delivery-local path with the recorded basename.
            recorded_basename = prior_row.get("expected_basename", "") or prior_row.get("basename", "") or prior_row.get("local_basename", "")
            canonical = "02_fastq/" + recorded_basename
            if (recorded_basename and pathlib.PurePosixPath(relative).name == recorded_basename
                    and inventory_paths.get(recorded_basename) == [canonical]):
                candidate = prior_root / canonical
                if candidate.is_symlink():
                    errors.append("INHERITED_ARTIFACT_PATH_UNSAFE")
                    continue
                try:
                    candidate.resolve().relative_to(prior_root)
                except ValueError:
                    errors.append("INHERITED_ARTIFACT_PATH_UNSAFE")
                    continue
                source_path = candidate.resolve()
            if not source_path.is_file() or not source_path.stat().st_mode & 0o100000:
                errors.append("INHERITED_ARTIFACT_MISSING")
                continue
        actual_basename = source_path.name
        prior_basename = prior_row.get("expected_basename", "") or prior_row.get("basename", "") or prior_row.get("local_basename", "")
        if prior_basename and prior_basename != actual_basename:
            errors.append("INHERITED_ARTIFACT_PATH_MAPPING_AMBIGUOUS")
            continue
        if len(prior_by_path.get(relative, [])) != 1:
            errors.append("INHERITED_ARTIFACT_PATH_MAPPING_AMBIGUOUS")
            continue
        if len(prior_by_basename.get(actual_basename, [])) != 1:
            errors.append("INHERITED_ARTIFACT_BASENAME_MAPPING_AMBIGUOUS")
            continue
        data = source_path.read_bytes()
        observed_bytes = len(data)
        local_md5 = hashlib.md5(data).hexdigest()
        local_sha = hashlib.sha256(data).hexdigest()
        gzip_state = "PASS"
        try:
            with gzip.open(source_path, "rb") as handle:
                while handle.read(1024 * 1024):
                    pass
        except (OSError, EOFError):
            gzip_state = "FAIL"
        expected_bytes = str(expected.get("expected_bytes", ""))
        remote_md5 = expected.get("source_md5", "")
        ok = bool(expected_bytes) and str(observed_bytes) == expected_bytes and gzip_state == "PASS"
        if prior_row.get("expected_bytes") and str(prior_row.get("expected_bytes")) != str(observed_bytes):
            ok = False
        if prior_row.get("observed_bytes") and str(prior_row.get("observed_bytes")) != str(observed_bytes):
            ok = False
        if prior_row.get("remote_md5") and remote_md5 and prior_row.get("remote_md5").lower() != remote_md5.lower():
            ok = False
        if prior_row.get("local_md5") and prior_row.get("local_md5").lower() != local_md5.lower():
            ok = False
        if remote_md5:
            ok = ok and local_md5.lower() == remote_md5.lower()
        if prior_row.get("local_sha256") and prior_row.get("local_sha256") != local_sha:
            ok = False
        if not ok:
            errors.append("INHERITED_ARTIFACT_INTEGRITY_FAILED")
        expected_bytes_value = int(expected_bytes) if expected_bytes.isdigit() else expected_bytes
        inherited.append({
            "srr": srr, "srr_accession": srr, "basename": expected.get("expected_local_basename", ""),
            "relative_path": relative, "path": str(source_path), "actual_bytes": observed_bytes,
            "expected_bytes": expected_bytes_value, "remote_md5": remote_md5, "local_md5": local_md5,
            "sha256": local_sha, "gzip": gzip_state, "state": "DELIVERED" if ok else "FAILED",
            "reasons": "" if ok else "INHERITED_ARTIFACT_REQUALIFICATION_FAILED",
            "object_role": "EXPECTED_OBJECT", "library_layout": expected.get("library_layout", ""),
            "mate": expected.get("artifact_role", ""), "artifact_id": artifact_id,
            "remote_path": expected.get("source_url", ""), "remote_basename": expected.get("source_basename", ""),
            "artifact_origin": "INHERITED_SNAPSHOT", "source_snapshot_id": prior.get("snapshot_id", ""),
            "source_artifact_ref": f"{prior.get('snapshot_id','')}#artifact_id={artifact_id}",
        })
    if errors:
        raise LifecycleError(";".join(sorted(set(errors))))
    return inherited
