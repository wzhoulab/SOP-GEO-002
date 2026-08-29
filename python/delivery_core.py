"""Pure gates and reconciliation helpers for the v0.3 delivery integration."""

from __future__ import annotations

import csv
import gzip
import hashlib
import pathlib
import re
import urllib.parse

SCHEMA = "0.3.0-dev"
SRR_RE = re.compile(r"^SRR[0-9]+$")
EXPERIMENT_RE = re.compile(r"^[SED]RX[0-9]+$")
SRR_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])SRR[0-9]+(?![A-Za-z0-9])")
MACOS_NONCANONICAL_HOST_METADATA = frozenset({".DS_Store"})


class GateError(RuntimeError):
    pass


def is_noncanonical_host_metadata(path):
    """Return true only for the observed Finder metadata filename."""
    return pathlib.Path(path).name in MACOS_NONCANONICAL_HOST_METADATA


def canonical_project_files(root):
    """Enumerate physical project files, excluding only frozen host metadata."""
    root = pathlib.Path(root)
    return sorted(
        (path for path in root.rglob("*")
         if path.is_file() and not is_noncanonical_host_metadata(path)),
        key=lambda path: path.relative_to(root).as_posix(),
    )


def _sha256_file(path):
    digest = hashlib.sha256()
    with pathlib.Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_artifact_inventory(root):
    """Validate canonical physical membership and bytes against the inventory."""
    root = pathlib.Path(root)
    inventory_path = root / "09_manifest" / "artifact_inventory.tsv"
    if not inventory_path.is_file() or inventory_path.is_symlink():
        raise GateError("canonical artifact inventory is missing or unsafe")
    rows = read_tsv(inventory_path)
    relative_paths = [row.get("relative_path", "") for row in rows]
    if (not rows or relative_paths != sorted(relative_paths)
            or len(relative_paths) != len(set(relative_paths))):
        raise GateError("canonical artifact inventory membership is invalid")
    actual = [path for path in canonical_project_files(root) if path != inventory_path]
    actual_relative = [path.relative_to(root).as_posix() for path in actual]
    if relative_paths != actual_relative:
        raise GateError("canonical artifact inventory is not exact-set equal to physical files")
    for row, path in zip(rows, actual):
        relative = pathlib.PurePosixPath(row["relative_path"])
        if (relative.is_absolute() or not relative.parts or ".." in relative.parts
                or path.is_symlink() or is_noncanonical_host_metadata(relative)):
            raise GateError("canonical artifact inventory contains an unsafe path")
        try:
            expected_size = int(row.get("file_size", ""))
        except ValueError as error:
            raise GateError("canonical artifact inventory contains an invalid byte count") from error
        expected_sha256 = row.get("sha256", "")
        if (expected_size != path.stat().st_size
                or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
                or expected_sha256 != _sha256_file(path)):
            raise GateError("canonical artifact inventory content identity is invalid")
    return rows


EXPECTED_ARTIFACT_FIELDS = [
    "schema_version", "gse_accession", "gsm_accession", "srx_accession", "srr_accession",
    "artifact_id", "library_layout", "artifact_role", "acquisition_route",
    "source_url", "source_basename", "expected_local_basename", "source_md5", "expected_bytes",
    "fetchngs_remote_path", "fetchngs_remote_basename", "fetchngs_local_basename",
    "source_comparison_state", "expectation_disposition", "reason_codes",
    "evidence_reference", "freeze_utc",
]

RECONCILIATION_FIELDS = [
    "schema_version", "expected_artifact_hash", "artifact_id", "gse_accession", "gsm_accession",
    "srx_accession", "srr_accession", "library_layout", "artifact_role", "expected_basename",
    "observed_relative_path", "observation", "expected_bytes", "observed_bytes", "remote_md5",
    "local_md5", "local_sha256", "gzip_integrity", "mapping", "file_qualification",
    "srr_completeness", "publication_disposition", "attempt", "reason_codes", "validation_utc",
    "artifact_origin", "source_snapshot_id", "source_artifact_ref",
]


def _canonical_tsv_bytes(fields, rows, volatile=()):
    """Serialize records deterministically for a per-run fact hash."""
    import io
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=[field for field in fields if field not in volatile],
                            delimiter="\t", lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for row in sorted(rows, key=lambda item: tuple(str(item.get(field, "")) for field in fields if field not in volatile)):
        writer.writerow({field: row.get(field, "") for field in fields if field not in volatile})
    return buffer.getvalue().encode("utf-8")


def expected_artifact_hash(rows):
    """Hash stable expected facts, excluding only the observation timestamp."""
    return sha256_bytes(_canonical_tsv_bytes(EXPECTED_ARTIFACT_FIELDS, rows, volatile=("freeze_utc",)))


def write_expected_artifacts(root, rows, freeze=True):
    """Write the sole pre-acquisition expected-artifact record and its hash."""
    root = pathlib.Path(root)
    root.mkdir(parents=True, exist_ok=True)
    rows = sorted((dict(row, schema_version=row.get("schema_version", SCHEMA)) for row in rows),
                  key=lambda item: item.get("artifact_id", ""))
    digest = expected_artifact_hash(rows)
    temporary = root / "expected_artifacts.tsv.tmp"
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, EXPECTED_ARTIFACT_FIELDS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)
    temporary.replace(root / "expected_artifacts.tsv")
    hash_path = root / "expected_artifacts.sha256"
    if freeze:
        hash_tmp = root / "expected_artifacts.sha256.tmp"
        hash_tmp.write_text(f"{digest}  expected_artifacts.tsv\n", encoding="ascii", newline="\n")
        hash_tmp.replace(hash_path)
    elif hash_path.exists():
        hash_path.unlink()
    return digest


def read_expected_artifacts(root, approved_srrs=None):
    """Read and validate the frozen expected-artifact record."""
    root = pathlib.Path(root)
    path = root / "expected_artifacts.tsv"
    rows = read_tsv(path)
    if not rows:
        raise GateError("expected artifact record is empty")
    if any(row.get("schema_version") != SCHEMA for row in rows):
        raise GateError("expected artifact schema is not accepted")
    checksum = (root / "expected_artifacts.sha256").read_text(encoding="ascii").strip().split()
    if len(checksum) != 2 or checksum[1] != "expected_artifacts.tsv" or checksum[0] != expected_artifact_hash(rows):
        raise GateError("expected artifact checksum does not match canonical bytes")
    ids = [row.get("artifact_id", "") for row in rows]
    basenames = [row.get("expected_local_basename", "") for row in rows]
    if not ids or any(not value for value in ids) or len(ids) != len(set(ids)):
        raise GateError("expected artifact identifiers are missing or duplicated")
    if any(not value for value in basenames) or len(basenames) != len(set(basenames)):
        raise GateError("expected local basenames are missing or duplicated")
    if any(row.get("expectation_disposition") != "EXPECTED" for row in rows):
        raise GateError("expected artifact record contains unresolved or unsupported facts")
    if approved_srrs is not None:
        approved = sorted(approved_srrs)
        observed = sorted({row.get("srr_accession", "") for row in rows})
        if observed != approved:
            raise GateError("expected artifact record does not cover the approved SRR set")
        for srr in approved:
            own = [row for row in rows if row.get("srr_accession") == srr]
            layout = {row.get("library_layout") for row in own}
            roles = sorted(row.get("artifact_role") for row in own)
            if layout == {"SINGLE"} and roles == ["SINGLE"]:
                continue
            if layout == {"PAIRED"} and roles == ["R1", "R2"]:
                continue
            raise GateError(f"expected artifact cardinality is unsupported for {srr}")
    return rows, checksum[0]


def build_expected_artifacts(gse_accession, manifest, source_facts, fetchngs_facts, comparisons, freeze_utc):
    """Combine independent source assertions into canonical expected objects."""
    approved = {row.get("srr_accession"): row for row in manifest if row.get("approval_state") == "APPROVED"}
    source_by = {(row.get("srr", ""), row.get("mate", "")): row for row in source_facts}
    fetch_by = {(row.get("srr", ""), row.get("mate", "")): row for row in fetchngs_facts}
    comparison_by = {}
    for row in comparisons:
        key = (row.get("srr_accession", ""), row.get("source_mate", "") or row.get("fetchngs_mate", ""))
        comparison_by.setdefault(key, []).append(row)
    rows = []
    for key in sorted(set(source_by) | set(fetch_by)):
        srr, role = key
        source = source_by.get(key, {})
        fetched = fetch_by.get(key, {})
        identity = approved.get(srr, {})
        comparisons_for_key = comparison_by.get(key, [])
        comparison = next((item for item in comparisons_for_key
                           if item.get("source_remote_basename", "") == source.get("source_remote_basename", "")
                           or item.get("fetchngs_remote_basename", "") == fetched.get("remote_basename", "")),
                          comparisons_for_key[0] if comparisons_for_key else {})
        reasons = [reason for reason in comparison.get("reason_codes", "").split(";") if reason]
        if not identity:
            reasons.append("NO_CANONICAL_APPROVED_IDENTITY_ROW")
        if not source or not fetched:
            reasons.append("SOURCE_OR_FETCHNGS_FILE_FACT_MISSING")
        if source and fetched and source.get("library_layout") != fetched.get("library_layout"):
            reasons.append("FILE_FACT_LAYOUT_MISMATCH")
        if source and fetched and source.get("mate") != fetched.get("mate"):
            reasons.append("FILE_FACT_MATE_MISMATCH")
        source_url = source.get("url", "")
        source_basename = source.get("source_remote_basename", "")
        route = "DIRECT_FASTQ_FTP" if source_url.lower().startswith(("ftp://", "ftp.")) else ""
        if not source_url:
            reasons.append("SOURCE_URL_MISSING")
        elif not route:
            reasons.append("UNSUPPORTED_ACQUISITION_ROUTE")
        local_basename = fetched.get("local_basename", "")
        if not local_basename or not local_basename.endswith(".fastq.gz") or not source_basename.endswith(".fastq.gz"):
            reasons.append("UNSUPPORTED_ARTIFACT_EXTENSION")
        if not source.get("remote_md5") or not fetched.get("remote_md5"):
            reasons.append("REMOTE_CHECKSUM_MISSING")
        if source and fetched and (source.get("remote_md5") != fetched.get("remote_md5")
                                   or source.get("expected_bytes") != fetched.get("expected_bytes")):
            reasons.append("FILE_FACT_VALUE_MISMATCH")
        reasons = sorted(set(reasons))
        if not reasons:
            disposition = "EXPECTED"
        elif any(code in reasons for code in ("FILE_FACT_VALUE_MISMATCH", "FILE_FACT_LAYOUT_MISMATCH",
                                               "FILE_FACT_MATE_MISMATCH", "REMOTE_FILE_BASENAME_MISMATCH")):
            disposition = "CONFLICT"
        elif any(code.startswith("UNSUPPORTED_") or code == "REMOTE_CHECKSUM_MISSING" for code in reasons):
            disposition = "UNSUPPORTED"
        else:
            disposition = "UNRESOLVED"
        artifact_id = f"{srr}|{role}|{source_basename or fetched.get('remote_basename', '')}"
        rows.append({
            "schema_version": SCHEMA, "gse_accession": gse_accession,
            "gsm_accession": identity.get("gsm_accession", ""), "srx_accession": identity.get("srx_accession", ""),
            "srr_accession": srr, "artifact_id": artifact_id,
            "library_layout": source.get("library_layout", fetched.get("library_layout", "")),
            "artifact_role": role, "acquisition_route": route,
            "source_url": source_url, "source_basename": source_basename,
            "expected_local_basename": local_basename, "source_md5": source.get("remote_md5", ""),
            "expected_bytes": source.get("expected_bytes", ""),
            "fetchngs_remote_path": fetched.get("remote_path", ""),
            "fetchngs_remote_basename": fetched.get("remote_basename", ""),
            "fetchngs_local_basename": local_basename,
            "source_comparison_state": comparison.get("comparison_state", "MISMATCH"),
            "expectation_disposition": disposition, "reason_codes": ";".join(reasons),
            "evidence_reference": source.get("evidence_path", ""), "freeze_utc": freeze_utc,
        })
    return sorted(rows, key=lambda row: row["artifact_id"])


def artifact_reconciliation_rows(gse_accession, identity_manifest, expected_rows, file_rows,
                                 expected_hash, attempt=1, validation_utc="", publication_srrs=None):
    """Project every expected and observed object into the canonical reconciliation record."""
    # expected_rows are the frozen pre-acquisition authority; file_rows are
    # post-acquisition observations and qualification facts, never a rewrite
    # of expected_artifacts.tsv.
    identities = {row.get("srr_accession", ""): row for row in identity_manifest}
    expected_by = {row.get("basename", row.get("expected_local_basename", "")): row for row in expected_rows}
    publication_srrs = set(publication_srrs or [])
    completeness_by_srr = {}
    for srr in {row.get("srr_accession", "") for row in expected_rows}:
        own = [row for row in file_rows if row.get("srr") == srr and row.get("object_role") == "EXPECTED_OBJECT"]
        layouts = {row.get("library_layout", "") for row in own}
        roles = sorted(row.get("mate", "") for row in own)
        complete = ((layouts == {"SINGLE"} and roles == ["SINGLE"])
                    or (layouts == {"PAIRED"} and roles == ["R1", "R2"])) and own and all(row.get("state") == "DELIVERED" for row in own)
        completeness_by_srr[srr] = "COMPLETE" if complete else "PARTIAL" if any(row.get("state") == "DELIVERED" for row in own) else "NONE"
    result = []
    for item in file_rows:
        expected = expected_by.get(item.get("basename", ""), {})
        identity = identities.get(item.get("srr", ""), {})
        expected_object = item.get("object_role") == "EXPECTED_OBJECT"
        srr = expected.get("srr_accession", item.get("srr", ""))
        srr_state = completeness_by_srr.get(srr, "UNRESOLVED")
        result.append({
            "schema_version": SCHEMA, "expected_artifact_hash": expected_hash,
            "artifact_id": expected.get("artifact_id", f"OBSERVED|{item.get('relative_path', item.get('basename', ''))}"),
            "gse_accession": gse_accession, "gsm_accession": identity.get("gsm_accession", ""),
            "srx_accession": identity.get("srx_accession", ""), "srr_accession": srr,
            "library_layout": expected.get("library_layout", item.get("library_layout", "")),
            "artifact_role": expected.get("artifact_role", item.get("mate", "")),
            "expected_basename": expected.get("expected_local_basename", expected.get("basename", "")),
            "observed_relative_path": item.get("relative_path", item.get("path", "")),
            "observation": ("MISSING" if item.get("state") == "MISSING" else "EXTRA" if item.get("state") == "EXTRA"
                            else "AMBIGUOUS" if "AMBIGUOUS" in item.get("reasons", "") else "PRESENT"),
            "expected_bytes": expected.get("expected_bytes", item.get("expected_bytes", "")),
            "observed_bytes": item.get("actual_bytes", ""), "remote_md5": expected.get("source_md5", expected.get("remote_md5", "")),
            "local_md5": item.get("local_md5", ""), "local_sha256": item.get("sha256", ""),
            "gzip_integrity": item.get("gzip", "NOT_EVALUATED"),
            "mapping": "CONFIRMED" if expected_object and srr in identities and srr else "UNAPPROVED" if item.get("state") == "EXTRA" else "UNRESOLVED",
            "file_qualification": "QUALIFIED" if item.get("state") == "DELIVERED" else "FAILED" if expected_object else "WITHHELD",
            "srr_completeness": srr_state,
            "publication_disposition": "PUBLISH" if srr_state == "COMPLETE" and srr in publication_srrs and item.get("state") == "DELIVERED" else "WITHHOLD" if expected_object else "NOT_APPLICABLE",
            "attempt": attempt, "reason_codes": item.get("reasons", ""), "validation_utc": validation_utc,
            "artifact_origin": item.get("artifact_origin", "CURRENT_ACQUISITION"),
            "source_snapshot_id": item.get("source_snapshot_id", ""),
            "source_artifact_ref": item.get("source_artifact_ref", ""),
        })
    return sorted(result, key=lambda row: (row["observation"], row["artifact_id"], row["observed_relative_path"]))


def extract_unique_srr_token(basename):
    """Return the sole canonical SRR token in a basename, or blank if ambiguous."""
    tokens = SRR_TOKEN_RE.findall(pathlib.Path(basename).name)
    return tokens[0] if len(tokens) == 1 else ""


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def read_tsv(path):
    with pathlib.Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def validate_approved(identity_dir):
    root = pathlib.Path(identity_dir)
    data = (root / "approved_srrs.txt").read_bytes()
    if b"\r" in data or not data or not data.endswith(b"\n"):
        raise GateError("approved file must be non-empty LF text with a final newline")
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as error:
        raise GateError("approved file must be ASCII") from error
    lines = text.splitlines()
    if any(not SRR_RE.fullmatch(line) for line in lines):
        raise GateError("approved file contains malformed, blank, or decorated accessions")
    if lines != sorted(set(lines)):
        raise GateError("approved file must be sorted and unique")
    actual = sha256_bytes(data)
    checksum_parts = (root / "approved_srrs.sha256").read_text(encoding="ascii").strip().split()
    if len(checksum_parts) != 2 or checksum_parts[1] != "approved_srrs.txt" or checksum_parts[0] != actual:
        raise GateError("approved checksum file does not match approved bytes")
    summaries = read_tsv(root / "identity_summary.tsv")
    if len(summaries) != 1:
        raise GateError("identity summary must contain exactly one row")
    summary = summaries[0]
    if summary.get("schema_version") != SCHEMA or summary.get("top_level_result") != "SUCCESS":
        raise GateError("identity summary schema or result is not accepted")
    if summary.get("approved_set_sha256") != actual or int(summary.get("approved_srr_count", "-1")) != len(lines):
        raise GateError("identity summary approved count/hash mismatch")
    manifest = read_tsv(root / "accession_manifest.tsv")
    approved_rows = [row for row in manifest if row.get("approval_state") == "APPROVED"]
    manifest_set = sorted({row.get("srr_accession", "") for row in approved_rows})
    if manifest_set != lines or len(approved_rows) != len(lines):
        raise GateError("approved manifest rows are not exact-set equal to approved file")
    if any(row.get("assay_eligibility") != "ELIGIBLE" or row.get("identity_state") != "CONFIRMED" for row in approved_rows):
        raise GateError("approved manifest row lacks eligible/confirmed state")
    return {"srrs": lines, "sha256": actual, "bytes": data, "manifest": manifest, "summary": summary}


def write_execution_input(path, approved):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(approved["bytes"])
    if path.suffix != ".csv" or path.read_bytes() != approved["bytes"]:
        raise GateError("execution input is not a byte-identical .csv copy")
    return sha256_bytes(path.read_bytes())


def parse_resolved_sets(outdir):
    root = pathlib.Path(outdir)
    samplesheet = root / "samplesheet" / "samplesheet.csv"
    id_mappings = root / "samplesheet" / "id_mappings.csv"
    runinfo_files = sorted((root / "metadata").glob("*.runinfo*.tsv"))
    if not samplesheet.is_file() or not id_mappings.is_file() or not runinfo_files:
        raise GateError("required fetchngs identity outputs are missing")

    def read_artifact(path, delimiter):
        try:
            with path.open(encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle, delimiter=delimiter)
                if not reader.fieldnames or "run_accession" not in reader.fieldnames:
                    raise GateError(f"run_accession missing from {path.name}")
                rows = list(reader)
        except (OSError, csv.Error) as error:
            raise GateError(f"malformed metadata artifact: {path.name}") from error
        values = [row.get("run_accession", "").strip() for row in rows]
        if not values or any(not SRR_RE.fullmatch(value) for value in values) or len(values) != len(set(values)):
            raise GateError(f"malformed, empty, or duplicate run identities in {path.name}")
        experiments = [row.get("experiment_accession", "").strip() for row in rows]
        if any(experiments) and (any(not value for value in experiments)
                                 or any(not EXPERIMENT_RE.fullmatch(value) for value in experiments)):
            raise GateError(f"malformed experiment identities in {path.name}")
        return rows, values

    sample_rows, sample_values = read_artifact(samplesheet, ",")
    mapping_rows, mapping_values = read_artifact(id_mappings, ",")
    sample_experiments = {}
    for row in sample_rows:
        srr = row["run_accession"].strip()
        experiment = row.get("experiment_accession", "").strip()
        if experiment:
            sample_experiments[srr] = experiment
    if sample_experiments and len(sample_experiments) != len(sample_values):
        raise GateError("samplesheet experiment identities are incomplete")
    for row in mapping_rows:
        srr = row["run_accession"].strip()
        experiment = row.get("experiment_accession", "").strip()
        if experiment and sample_experiments.get(srr) != experiment:
            raise GateError("id_mappings experiment identity disagrees with samplesheet")

    observed = {
        str(samplesheet.relative_to(root)): sorted(sample_values),
        str(id_mappings.relative_to(root)): sorted(mapping_values),
    }
    runinfo_groups = {"metadata/*.runinfo.tsv": [], "metadata/*.runinfo_ftp.tsv": []}
    submitted_by_group = {name: set() for name in runinfo_groups}
    for path in runinfo_files:
        rows, values = read_artifact(path, "\t")
        group = "metadata/*.runinfo_ftp.tsv" if path.name.endswith(".runinfo_ftp.tsv") else "metadata/*.runinfo.tsv"
        match = re.fullmatch(r"(SRR[0-9]+)\.runinfo(?:_ftp)?\.tsv", path.name)
        if not match:
            raise GateError(f"runinfo artifact lacks submitted-accession context: {path.name}")
        submitted = match.group(1)
        if submitted not in sample_values:
            raise GateError(f"runinfo artifact has unexpected submitted accession: {path.name}")
        submitted_by_group[group].add(submitted)
        experiment = sample_experiments.get(submitted, "")
        expected = ({srr for srr, value in sample_experiments.items() if value == experiment}
                    if experiment else set(sample_values))
        for row in rows:
            srr = row["run_accession"].strip()
            experiment = row.get("experiment_accession", "").strip()
            if srr not in sample_values or (experiment and sample_experiments.get(srr) != experiment):
                raise GateError(f"runinfo artifact contains unexpected identity: {path.name}")
        if set(values) != expected:
            raise GateError(f"runinfo artifact is incomplete or expanded for its context: {path.name}")
        observed[str(path.relative_to(root))] = sorted(values)
        runinfo_groups[group].extend(values)

    for group, runinfo_values in runinfo_groups.items():
        if not runinfo_values:
            continue
        # fetchngs writes one runinfo artifact per submitted accession.  When
        # multiple submitted SRRs belong to the same SRX, each artifact can
        # legitimately contain the same complete sibling-run set.  Preserve
        # the per-file duplicate rejection above, but compare the aggregate
        # runinfo evidence as the union of those independently valid sets.
        if submitted_by_group[group] and submitted_by_group[group] != set(sample_values):
            raise GateError(f"runinfo artifacts are missing submitted contexts: {group}")
        observed[group] = sorted(set(runinfo_values))
    aggregate_names = {"samplesheet/samplesheet.csv", "samplesheet/id_mappings.csv"} | set(runinfo_groups)
    unique = {tuple(values) for name, values in observed.items() if name in aggregate_names}
    if len(unique) != 1:
        raise GateError("fetchngs metadata identity files disagree")
    return list(next(iter(unique))), observed


def expansion_gate(approved, resolved):
    if resolved != approved:
        return "STOPPED_FOR_REVIEW", sorted(set(resolved) - set(approved)), sorted(set(approved) - set(resolved))
    return "SUCCESS", [], []


def expected_file_facts(samplesheet):
    rows = []
    owners = {}
    observed_srrs = set()
    with pathlib.Path(samplesheet).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"run_accession", "experiment_accession", "library_layout", "fastq_ftp",
                    "fastq_md5", "fastq_bytes", "fastq_1", "fastq_2"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise GateError("samplesheet lacks required file-fact fields")
        for record in reader:
            srr = record["run_accession"].strip()
            experiment = record["experiment_accession"].strip()
            layout = record.get("library_layout", "").strip().upper()
            if (not SRR_RE.fullmatch(srr) or not EXPERIMENT_RE.fullmatch(experiment)
                    or layout not in {"SINGLE", "PAIRED"} or srr in observed_srrs):
                raise GateError(f"invalid or duplicate run/layout identity for {srr}")
            observed_srrs.add(srr)
            urls = [value.strip() for value in record["fastq_ftp"].split(";")] if record["fastq_ftp"].strip() else []
            md5s = [value.strip() for value in record["fastq_md5"].split(";")] if record["fastq_md5"].strip() else []
            sizes = [value.strip() for value in record["fastq_bytes"].split(";")] if record["fastq_bytes"].strip() else []
            expected_count = 1 if layout == "SINGLE" else 2
            if (len(urls) != expected_count or not all(urls)
                    or not (len(urls) == len(md5s) == len(sizes))):
                raise GateError(f"ambiguous file facts for {srr}")
            fastq_1, fastq_2 = record["fastq_1"].strip(), record["fastq_2"].strip()
            if not fastq_1 or (layout == "SINGLE" and fastq_2) or (layout == "PAIRED" and not fastq_2):
                raise GateError(f"local mate facts are incomplete for {srr}")
            local_values = [fastq_1] if layout == "SINGLE" else [fastq_1, fastq_2]
            remote_prefixes = ("ftp.", "ftp://", "http://", "https://", "fasp.")
            remote_local_values = [value.startswith(remote_prefixes) for value in local_values]
            if any(remote_local_values) and not all(remote_local_values):
                raise GateError(f"mixed remote/local mate facts for {srr}")
            local_names = [pathlib.Path(value).name for value in local_values] if not any(remote_local_values) else []
            # With --skip_fastq_download, fetchngs leaves the remote URLs in
            # fastq_1/fastq_2.  Its pinned FTP module would name downloaded
            # files from meta.id, which sra_runinfo_to_ftp.py defines as
            # <experiment_accession>_<run_accession>.  Recover that separate,
            # deterministic local-name fact only when the metadata-only row
            # contains the complete remote source list and a valid experiment.
            if not local_names and all(remote_local_values):
                remote_paths = [urllib.parse.urlsplit(value if "://" in value else "//" + value).path for value in local_values]
                source_paths = [urllib.parse.urlsplit(value if "://" in value else "//" + value).path for value in urls]
                if remote_paths != source_paths:
                    raise GateError(f"metadata local-source facts disagree for {srr}")
                identifier = f"{experiment}_{srr}"
                if layout == "SINGLE":
                    local_names = [identifier + ".fastq.gz"]
                else:
                    local_names = [identifier + "_1.fastq.gz", identifier + "_2.fastq.gz"]
            for index, (url, md5, size_text) in enumerate(zip(urls, md5s, sizes)):
                remote_basename = pathlib.PurePosixPath(urllib.parse.urlsplit(url).path).name
                local_basename = local_names[index] if local_names else ""
                basename = local_basename or remote_basename
                mate = "SINGLE" if layout == "SINGLE" else f"R{index + 1}"
                if not basename or not re.fullmatch(r"[0-9a-fA-F]{32}", md5) or not size_text.isdigit():
                    raise GateError(f"invalid file facts for {srr}")
                if layout == "PAIRED":
                    suffix = f"_{index + 1}.fastq.gz"
                    if not remote_basename.endswith(suffix) or not local_basename.endswith(suffix):
                        raise GateError(f"paired mate naming is inconsistent for {srr}")
                if basename in owners:
                    raise GateError("FASTQ basename is not globally unique in expected file facts")
                owners[basename] = srr
                rows.append({"srr": srr, "basename": basename, "remote_md5": md5.lower(),
                             "expected_bytes": int(size_text), "url": url,
                             "remote_path": url, "remote_basename": remote_basename,
                             "local_basename": local_basename,
                             "library_layout": layout, "mate": mate})
    return sorted(rows, key=lambda row: (row["srr"], row["mate"]))


def complete_delivered_srrs(approved, rows):
    """Return SRRs whose complete layout-specific expected object set passed."""
    expected_by = {}
    negative_by = {}
    for row in rows:
        target = negative_by if row.get("object_role") == "NEGATIVE_OBJECT" else expected_by
        target.setdefault(row.get("srr", ""), []).append(row)
    complete = []
    for srr in approved:
        expected = expected_by.get(srr, [])
        layouts = {row.get("library_layout", "") for row in expected}
        mates = [row.get("mate", "") for row in expected]
        structurally_complete = ((layouts == {"SINGLE"} and mates == ["SINGLE"])
                                 or (layouts == {"PAIRED"} and sorted(mates) == ["R1", "R2"]
                                     and len(mates) == len(set(mates))))
        if (structurally_complete and all(row.get("state") == "DELIVERED" for row in expected)
                and not negative_by.get(srr)):
            complete.append(srr)
    return sorted(complete)


def reconcile_files(approved, facts, fastq_root):
    root = pathlib.Path(fastq_root).resolve()
    physical_files = []
    for path in sorted(root.rglob("*.fastq.gz"), key=lambda item: item.relative_to(root).as_posix()):
        if path.is_file():
            physical_files.append({"basename": path.name,
                                   "relative_path": path.relative_to(root).as_posix(),
                                   "path": path})
    files_by_basename = {}
    for item in physical_files:
        files_by_basename.setdefault(item["basename"], []).append(item)
    rows = []
    for fact in facts:
        matches = files_by_basename.pop(fact["basename"], [])
        reason = []
        if not matches:
            rows.append(dict(fact, object_role="EXPECTED_OBJECT", path="", relative_path="",
                             actual_bytes=0, local_md5="", sha256="", gzip="NOT_RUN",
                             state="MISSING", reasons="FASTQ_MISSING"))
            continue
        if len(matches) > 1:
            rows.append(dict(fact, object_role="EXPECTED_OBJECT", path="", relative_path="",
                             actual_bytes=0, local_md5="", sha256="", gzip="NOT_RUN",
                             state="MISSING", reasons="AMBIGUOUS_FASTQ_BASENAME"))
            for item in matches:
                rows.append({"object_role":"NEGATIVE_OBJECT",
                             "srr":extract_unique_srr_token(item["basename"]),
                             "basename":item["basename"], "path":item["relative_path"],
                             "relative_path":item["relative_path"],
                             "actual_bytes":item["path"].stat().st_size, "state":"EXTRA",
                             "reasons":"AMBIGUOUS_FASTQ_BASENAME"})
            continue
        item = matches[0]; path = item["path"]
        resolved = path.resolve()
        if root not in resolved.parents:
            raise GateError("FASTQ is outside controlled root")
        data_size = path.stat().st_size
        md5 = hashlib.md5()
        sha = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                md5.update(chunk); sha.update(chunk)
        try:
            with gzip.open(path, "rb") as handle:
                for _ in iter(lambda: handle.read(1024 * 1024), b""): pass
            gzip_state = "PASS"
        except (OSError, EOFError):
            gzip_state = "FAIL"; reason.append("GZIP_INTEGRITY_FAILURE")
        if data_size == 0: reason.append("ZERO_BYTE_FILE")
        if data_size != fact["expected_bytes"]: reason.append("BYTE_SIZE_MISMATCH")
        if md5.hexdigest() != fact["remote_md5"]: reason.append("MD5_MISMATCH")
        state = "DELIVERED" if not reason else "FAILED"
        rows.append(dict(fact, object_role="EXPECTED_OBJECT", path=str(path),
                         relative_path=item["relative_path"], actual_bytes=data_size,
                         local_md5=md5.hexdigest(), sha256=sha.hexdigest(), gzip=gzip_state,
                         state=state, reasons=";".join(reason)))
    for items in files_by_basename.values():
        for item in items:
            rows.append({"object_role":"NEGATIVE_OBJECT",
                         "srr":extract_unique_srr_token(item["basename"]),
                         "basename":item["basename"], "path":item["relative_path"],
                         "relative_path":item["relative_path"],
                         "actual_bytes":item["path"].stat().st_size, "state":"EXTRA",
                         "reasons":"UNAPPROVED_FASTQ"})
    rows.sort(key=lambda row:(row.get("object_role",""),row.get("relative_path",""),row.get("srr",""),row.get("basename","")))
    expected_rows=[row for row in rows if row.get("object_role")=="EXPECTED_OBJECT"]
    negative_rows=[row for row in rows if row.get("object_role")=="NEGATIVE_OBJECT"]
    delivered = complete_delivered_srrs(approved, rows)
    success = (len(physical_files)==len(facts)==len(expected_rows) and not negative_rows and
               all(row["state"]=="DELIVERED" for row in expected_rows) and
               sorted(delivered)==approved)
    return rows, delivered, "SUCCESS" if success else "STOPPED_FOR_REVIEW"
