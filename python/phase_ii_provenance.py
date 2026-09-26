"""Independent ENA/fetchngs run-file facts and Phase II audit joins."""

from __future__ import annotations

import csv
import hashlib
import pathlib
import re
from collections import defaultdict
from urllib.parse import urlsplit

from delivery_core import GateError

SRR_RE = re.compile(r"^[SED]RR[0-9]+$")
SRX_RE = re.compile(r"^[SED]RX[0-9]+$")


def sha256_file(path):
    digest = hashlib.sha256()
    with pathlib.Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_remote_path(value):
    """Normalize transport spelling while retaining host and physical path."""
    raw = value.strip()
    if not raw:
        return ""
    parsed = urlsplit(raw if "://" in raw else "//" + raw)
    host = parsed.netloc.lower()
    path = "/" + "/".join(part for part in parsed.path.split("/") if part)
    return host + path if host else path


def _split_fact_values(record, field):
    value = record.get(field, "").strip()
    return value.split(";") if value else []


def parse_ena_source_facts(identity_dir, approved=None):
    """Hash-check saved run responses and validate the frozen approved scope.

    Experiment XML supplies library detail, not file facts. Unapproved sibling
    files cannot block acquisition of the approved runs; those runs retain the
    same strict topology, mate, checksum and independent-source checks.
    """
    root = pathlib.Path(identity_dir).resolve(strict=True)
    approved_runs = set(approved['srrs']) if approved is not None else None
    approved_experiments = {row['srx_accession'] for row in approved['manifest']
                            if row.get('srr_accession') in approved_runs} if approved is not None else None
    selected = []
    for evidence_name in ("metadata_evidence.tsv", "identity_evidence.tsv"):
        evidence_path = root / evidence_name
        if not evidence_path.is_file():
            continue
        with evidence_path.open(encoding="utf-8", newline="") as handle:
            evidence = list(csv.DictReader(handle, delimiter="\t"))
        selected.extend(row for row in evidence
                        if row.get("source_system", "").upper() == "ENA" and row.get("raw_response_path")
                        and row.get('record_type') not in {'EXPERIMENT_DETAIL', 'SRX_TECHNICAL'}
                        and (approved_experiments is None or not SRX_RE.fullmatch(row.get('query_accession', ''))
                             or row['query_accession'] in approved_experiments))
    if not selected:
        raise GateError("no ENA raw-response evidence is recorded")
    sources = {}
    for row in selected:
        relative = pathlib.PurePosixPath(row["raw_response_path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise GateError("ENA evidence path is outside the identity root")
        try:
            path = (root / relative).resolve(strict=True)
        except (FileNotFoundError, RuntimeError) as error:
            raise GateError("ENA evidence file cannot be resolved") from error
        if not path.is_relative_to(root):
            raise GateError("ENA evidence resolved path is outside the identity root")
        expected_hash = row.get("response_sha256", "").lower()
        if not path.is_file() or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
            raise GateError("ENA evidence file or SHA-256 is invalid")
        actual_hash = sha256_file(path)
        if actual_hash != expected_hash:
            raise GateError("ENA raw-response SHA-256 mismatch")
        prior = sources.setdefault(path, expected_hash)
        if prior != expected_hash:
            raise GateError("ENA evidence records disagree on response SHA-256")
    facts = []
    for path in sorted(sources, key=lambda item: item.relative_to(root).as_posix()):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter="\t")
            required = {"run_accession", "experiment_accession", "library_layout", "fastq_ftp", "fastq_md5", "fastq_bytes"}
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise GateError("ENA response lacks required run/file-fact fields")
            for record_index, record in enumerate(reader, 1):
                srr = record["run_accession"].strip()
                if approved_runs is not None and srr not in approved_runs:
                    continue
                srx = record["experiment_accession"].strip()
                layout = record["library_layout"].strip().upper()
                urls = _split_fact_values(record, "fastq_ftp")
                md5s = _split_fact_values(record, "fastq_md5")
                sizes = _split_fact_values(record, "fastq_bytes")
                if not SRR_RE.fullmatch(srr) or not SRX_RE.fullmatch(srx):
                    raise GateError("ENA response contains invalid run topology")
                if not urls and not md5s and not sizes:
                    # Preserve the official successful-empty response; the
                    # controller reports this approved run as a source gap.
                    continue
                expected_count = 1 if layout == "SINGLE" else 2 if layout == "PAIRED" else 0
                if not expected_count or len(urls) != expected_count or not (len(urls) == len(md5s) == len(sizes)):
                    raise GateError("ENA response contains ambiguous file facts")
                for occurrence, (url, md5, size) in enumerate(zip(urls, md5s, sizes), 1):
                    canonical = canonical_remote_path(url)
                    basename = pathlib.PurePosixPath(urlsplit(canonical).path).name
                    mate = "SINGLE" if layout == "SINGLE" else f"R{occurrence}"
                    if not basename or not re.fullmatch(r"[0-9a-fA-F]{32}", md5) or not size.isdigit():
                        raise GateError("ENA response contains invalid physical file facts")
                    if layout == "PAIRED" and not basename.endswith(f"_{occurrence}.fastq.gz"):
                        raise GateError("ENA response contains inconsistent paired mate naming")
                    facts.append({"source_system": "ENA", "srr": srr, "srx": srx,
                                  "library_layout": layout, "mate": mate, "url": url,
                                  "source_remote_path": canonical,
                                  "source_remote_basename": basename,
                                  "canonical_path": canonical, "basename": basename,
                                  "remote_md5": md5.lower(), "expected_bytes": int(size),
                                  "evidence_path": path.relative_to(root).as_posix(),
                                  "record_index": record_index, "occurrence": occurrence})
    keys = [(row["srr"], row["canonical_path"]) for row in facts]
    if len(keys) != len(set(keys)):
        raise GateError("ENA response contains duplicate physical file metadata")
    return sorted(facts, key=lambda row: (row["srr"], row["canonical_path"])), [
        {"raw_response_path": path.relative_to(root).as_posix(), "response_sha256": digest}
        for path, digest in sorted(sources.items(), key=lambda item: item[0].relative_to(root).as_posix())
    ]


def compare_file_facts(source_facts, fetchngs_facts):
    """Compare independent physical facts without changing identity authority."""
    def normalize(row, source):
        remote_value = (row.get("source_remote_path") if source == "ENA" else row.get("remote_path")) or row.get("canonical_path") or row.get("url", "")
        canonical = canonical_remote_path(remote_value)
        remote_basename = (row.get("source_remote_basename") if source == "ENA" else row.get("remote_basename")) or pathlib.PurePosixPath(canonical).name
        return {"side": source, "srr": row.get("srr", ""),
                "layout": row.get("library_layout", "").upper(),
                "mate": row.get("mate", "").upper(),
                "remote_path": canonical, "remote_basename": remote_basename,
                "local_basename": row.get("local_basename", "") if source == "FETCHNGS" else "",
                "md5": row.get("remote_md5", "").lower(), "bytes": row.get("expected_bytes")}
    source = [normalize(row, "ENA") for row in source_facts]
    fetched = [normalize(row, "FETCHNGS") for row in fetchngs_facts]
    source_by = defaultdict(list); fetched_by = defaultdict(list)
    for row in source: source_by[(row["srr"], row["remote_path"])].append(row)
    for row in fetched: fetched_by[(row["srr"], row["remote_path"])].append(row)
    source_counts = defaultdict(int); fetched_counts = defaultdict(int)
    for row in source: source_counts[row["srr"]] += 1
    for row in fetched: fetched_counts[row["srr"]] += 1
    local_names = [row["local_basename"] for row in fetched if row["local_basename"]]
    duplicate_local_names = {name for name in local_names if local_names.count(name) > 1}
    rows = []
    for key in sorted(set(source_by) | set(fetched_by)):
        left, right = source_by[key], fetched_by[key]
        reasons = []
        if source_counts[key[0]] != fetched_counts[key[0]]: reasons.append("FILE_FACT_CARDINALITY_MISMATCH")
        if len(left) > 1 or len(right) > 1: reasons.append("FILE_FACT_CARDINALITY_MISMATCH")
        if not left: reasons.append("SOURCE_FILE_FACT_MISSING")
        if not right: reasons.append("FETCHNGS_FILE_FACT_MISSING")
        lrow = left[0] if left else {}; rrow = right[0] if right else {}
        if left and right:
            if lrow["layout"] != rrow["layout"]: reasons.append("FILE_FACT_LAYOUT_MISMATCH")
            if lrow["mate"] != rrow["mate"]: reasons.append("FILE_FACT_MATE_MISMATCH")
            if lrow["remote_basename"] != rrow["remote_basename"]: reasons.append("REMOTE_FILE_BASENAME_MISMATCH")
            if lrow["md5"] != rrow["md5"]: reasons.append("FILE_FACT_MD5_MISMATCH")
            if lrow["bytes"] != rrow["bytes"]: reasons.append("FILE_FACT_BYTE_MISMATCH")
        local_basename = rrow.get("local_basename", "")
        if right and not local_basename: reasons.append("FETCHNGS_LOCAL_BASENAME_MISSING")
        if local_basename in duplicate_local_names: reasons.append("FETCHNGS_LOCAL_BASENAME_DUPLICATE")
        rows.append({"srr_accession": key[0],
                     "source_remote_path": lrow.get("remote_path", ""),
                     "source_remote_basename": lrow.get("remote_basename", ""),
                     "fetchngs_remote_path": rrow.get("remote_path", ""),
                     "fetchngs_remote_basename": rrow.get("remote_basename", ""),
                     "fetchngs_local_basename": local_basename,
                     "source_layout": lrow.get("layout", ""), "fetchngs_layout": rrow.get("layout", ""),
                     "source_mate": lrow.get("mate", ""), "fetchngs_mate": rrow.get("mate", ""),
                     "source_md5": lrow.get("md5", ""), "fetchngs_md5": rrow.get("md5", ""),
                     "source_bytes": lrow.get("bytes", ""), "fetchngs_bytes": rrow.get("bytes", ""),
                     "comparison_state": "MATCH" if not reasons else "MISMATCH",
                     "reason_codes": ";".join(sorted(reasons))})
    return rows


def topology_audit_join(identity_manifest, source_facts, fetchngs_facts, comparisons):
    source_by = defaultdict(list); fetched_by = defaultdict(list); compare_by = defaultdict(list)
    for row in source_facts: source_by[row["srr"]].append(row)
    for row in fetchngs_facts: fetched_by[row["srr"]].append(row)
    for row in comparisons: compare_by[row["srr_accession"]].append(row)
    result = []
    canonical = {row.get("srr_accession", ""): row for row in identity_manifest if row.get("approval_state") == "APPROVED"}
    for srr in sorted(set(canonical) | set(source_by) | set(fetched_by)):
        identity = canonical.get(srr, {})
        source_rows, fetched_rows, compared = source_by[srr], fetched_by[srr], compare_by[srr]
        reasons = sorted({reason for row in compared for reason in row["reason_codes"].split(";") if reason})
        source_srxs = {row["srx"] for row in source_rows}
        if identity and source_srxs != {identity.get("srx_accession", "")}:
            reasons.append("SOURCE_EXPERIMENT_IDENTITY_MISMATCH")
        if not identity:
            reasons.append("NO_CANONICAL_APPROVED_IDENTITY_ROW")
        reasons = sorted(set(reasons))
        result.append({"gse_accession": identity.get("gse_accession", ""),
                       "gsm_accession": identity.get("gsm_accession", ""),
                       "srx_accession": identity.get("srx_accession", ""), "srr_accession": srr,
                       "identity_state": identity.get("identity_state", ""),
                       "approval_state": identity.get("approval_state", ""),
                       "source_layout": ";".join(sorted({row["library_layout"] for row in source_rows})),
                       "fetchngs_layout": ";".join(sorted({row.get("library_layout", "") for row in fetched_rows})),
                       "source_mates": ";".join(row.get("mate", "") for row in source_rows),
                       "fetchngs_mates": ";".join(row.get("mate", "") for row in fetched_rows),
                       "source_fastq_count": len(source_rows), "fetchngs_fastq_count": len(fetched_rows),
                       "source_expected_bytes": sum(row["expected_bytes"] for row in source_rows),
                       "fetchngs_expected_bytes": sum(row["expected_bytes"] for row in fetched_rows),
                       "source_remote_paths": ";".join(row["source_remote_path"] for row in source_rows),
                       "fetchngs_remote_paths": ";".join(canonical_remote_path(row.get("remote_path", "")) for row in fetched_rows),
                       "source_remote_basenames": ";".join(row["source_remote_basename"] for row in source_rows),
                       "fetchngs_remote_basenames": ";".join(row.get("remote_basename", "") for row in fetched_rows),
                       "fetchngs_local_basenames": ";".join(row.get("local_basename", "") for row in fetched_rows),
                       "file_fact_comparison_state": "MATCH" if compared and not reasons else "MISMATCH",
                       "reason_codes": ";".join(reasons)})
    return result
