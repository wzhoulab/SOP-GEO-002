"""Pure gates and reconciliation helpers for the v0.1 delivery stage."""

from __future__ import annotations

import csv
import gzip
import hashlib
import pathlib
import re
import urllib.parse

SCHEMA = "0.1.0-dev"
SRR_RE = re.compile(r"^SRR[0-9]+$")
SRR_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])SRR[0-9]+(?![A-Za-z0-9])")


class GateError(RuntimeError):
    pass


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
    files = [root / "samplesheet" / "samplesheet.csv", root / "samplesheet" / "id_mappings.csv"]
    files += sorted((root / "metadata").glob("*.runinfo*.tsv"))
    if len(files) < 3 or any(not path.is_file() for path in files[:2]):
        raise GateError("required fetchngs identity outputs are missing")
    observed = {}
    runinfo_groups = {"metadata/*.runinfo.tsv": [], "metadata/*.runinfo_ftp.tsv": []}
    for path in files:
        delimiter = "\t" if path.suffix == ".tsv" else ","
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            if not reader.fieldnames or "run_accession" not in reader.fieldnames:
                raise GateError(f"run_accession missing from {path.name}")
            values = [row.get("run_accession", "").strip() for row in reader]
        if not values or any(not SRR_RE.fullmatch(value) for value in values) or len(values) != len(set(values)):
            raise GateError(f"malformed, empty, or duplicate run identities in {path.name}")
        if path.suffix == ".tsv":
            group = "metadata/*.runinfo_ftp.tsv" if path.name.endswith(".runinfo_ftp.tsv") else "metadata/*.runinfo.tsv"
            runinfo_groups[group].extend(values)
        else:
            observed[str(path.relative_to(root))] = sorted(values)
    for group, runinfo_values in runinfo_groups.items():
        if not runinfo_values:
            continue
        # fetchngs writes one runinfo artifact per submitted accession.  When
        # multiple submitted SRRs belong to the same SRX, each artifact can
        # legitimately contain the same complete sibling-run set.  Preserve
        # the per-file duplicate rejection above, but compare the aggregate
        # runinfo evidence as the union of those independently valid sets.
        observed[group] = sorted(set(runinfo_values))
    unique = {tuple(values) for values in observed.values()}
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
    with pathlib.Path(samplesheet).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"run_accession", "fastq_ftp", "fastq_md5", "fastq_bytes"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise GateError("samplesheet lacks required file-fact fields")
        for record in reader:
            srr = record["run_accession"].strip()
            layout = record.get("library_layout", "").strip().upper()
            urls = record["fastq_ftp"].split(";") if record["fastq_ftp"].strip() else []
            md5s = record["fastq_md5"].split(";") if record["fastq_md5"].strip() else []
            sizes = record["fastq_bytes"].split(";") if record["fastq_bytes"].strip() else []
            if not urls or not (len(urls) == len(md5s) == len(sizes)):
                raise GateError(f"ambiguous file facts for {srr}")
            local_values = [record.get(name, "").strip() for name in ("fastq_1", "fastq_2") if record.get(name, "").strip()]
            remote_prefixes = ("ftp.", "ftp://", "http://", "https://", "fasp.")
            local_names = ([pathlib.Path(value).name for value in local_values]
                           if len(local_values) == len(urls)
                           and all(not value.startswith(remote_prefixes) for value in local_values) else [])
            # With --skip_fastq_download, fetchngs leaves the remote URLs in
            # fastq_1/fastq_2.  Its pinned FTP module would name downloaded
            # files from meta.id, which sra_runinfo_to_ftp.py defines as
            # <experiment_accession>_<run_accession>.  Recover that separate,
            # deterministic local-name fact only when the metadata-only row
            # contains the complete remote source list and a valid experiment.
            experiment = record.get("experiment_accession", "").strip()
            if (not local_names and len(local_values) == len(urls)
                    and all(value.startswith(remote_prefixes) for value in local_values)
                    and re.fullmatch(r"[SED]RX[0-9]+", experiment) and SRR_RE.fullmatch(srr)):
                identifier = f"{experiment}_{srr}"
                if layout == "SINGLE" and len(urls) == 1:
                    local_names = [identifier + ".fastq.gz"]
                elif layout == "PAIRED" and len(urls) == 2:
                    local_names = [identifier + "_1.fastq.gz", identifier + "_2.fastq.gz"]
            for index, (url, md5, size_text) in enumerate(zip(urls, md5s, sizes)):
                remote_basename = pathlib.PurePosixPath(urllib.parse.urlsplit(url).path).name
                local_basename = local_names[index] if local_names else ""
                basename = local_basename or remote_basename
                if not basename or not re.fullmatch(r"[0-9a-fA-F]{32}", md5) or not size_text.isdigit():
                    raise GateError(f"invalid file facts for {srr}")
                if basename in owners:
                    raise GateError("FASTQ basename is not globally unique in expected file facts")
                owners[basename] = srr
                rows.append({"srr": srr, "basename": basename, "remote_md5": md5.lower(),
                             "expected_bytes": int(size_text), "url": url,
                             "remote_path": url, "remote_basename": remote_basename,
                             "local_basename": local_basename,
                             "library_layout": layout})
    return sorted(rows, key=lambda row: (row["srr"], row["basename"]))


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
    rows, delivered = [], set()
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
        if root not in resolved.parents or path.stat().st_size == 0:
            raise GateError("FASTQ is outside controlled root or empty")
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
        if data_size != fact["expected_bytes"]: reason.append("BYTE_SIZE_MISMATCH")
        if md5.hexdigest() != fact["remote_md5"]: reason.append("MD5_MISMATCH")
        state = "DELIVERED" if not reason else "FAILED"
        if state == "DELIVERED": delivered.add(fact["srr"])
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
    success = (len(physical_files)==len(facts)==len(expected_rows) and not negative_rows and
               all(row["state"]=="DELIVERED" for row in expected_rows) and
               sorted(delivered)==approved)
    return rows, sorted(delivered), "SUCCESS" if success else "STOPPED_FOR_REVIEW"
