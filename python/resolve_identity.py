#!/usr/bin/env python3
"""Retrieve, reconcile, and freeze metadata-only accession identity."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import pathlib
import platform
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone

from runtime_preflight import require_supported_python

require_supported_python()

from identity_core import (
    GSM_RE,
    SRR_RE,
    SRX_RE,
    SelectionError,
    approved_bytes,
    approved_sha256,
    parse_gsm_selection,
    reconcile_identity,
    selection_record_rows,
)
from v04_readiness import LIBRARY_METADATA_FIELDS, build_library_metadata, write_tsv as write_v04_tsv

SCHEMA = "0.3.0-dev"
NCBI_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
ENA_BASE = "https://www.ebi.ac.uk/ena/portal/api/filereport"
ENA_XML_BASE = "https://www.ebi.ac.uk/ena/browser/api/xml/"


def product_version():
    version_path = pathlib.Path(__file__).resolve().parents[1] / "VERSION"
    return version_path.read_text(encoding="utf-8").strip()


PRODUCT_VERSION = product_version()
ENA_FIELDS = [
    "run_accession", "experiment_accession", "sample_accession", "study_accession",
    "library_strategy", "library_source", "library_selection", "library_layout",
    "instrument_platform", "instrument_model", "scientific_name", "tax_id",
    "fastq_ftp", "fastq_md5",
    "fastq_bytes", "first_public", "last_updated",
]
SUMMARY_FIELDS = [
    "schema_version", "identity_schema_version", "gse_accession", "retrieval_utc", "approved_set_generated_utc",
    "gsm_count", "srx_count", "srr_count", "eligible_count", "excluded_count", "review_count",
    "confirmed_identity_count", "conflict_identity_count", "missing_identity_count",
    "file_facts_present_count", "file_facts_absent_count", "availability_unknown_count", "availability_conflict_count",
    "final_eligible_gsm_count", "selected_gsm_count", "selected_srx_count", "selected_srr_count", "selection_mode", "selection_utc",
    "approved_gsm_count", "approved_srx_count", "approved_srr_count", "approved_population_frozen", "approved_set_sha256",
    "in_scope_srx_count", "out_of_scope_srx_count", "unresolved_srx_count", "source_asymmetry_count", "temporary_source_failure_count",
    "layout_summary", "expected_fastq_count", "all_geo_sra_srx_sets_equal", "all_sra_ena_srr_sets_equal",
    "top_level_result", "reason_codes", "failure_reason", "r_runtime", "python_runtime", "geoquery_version", "biobase_version",
    "http_library", "xml_library", "csv_library",
]


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class MetadataClient:
    def __init__(self, timeout=30, attempts=3, ncbi_interval=0.34):
        self.timeout = timeout
        self.attempts = attempts
        self.ncbi_interval = ncbi_interval
        self.last_ncbi_request = 0.0

    def get(self, url):
        if not url.startswith("https://"):
            raise ValueError("metadata requests must use HTTPS")
        is_ncbi = url.startswith(NCBI_BASE)
        last_error = None
        for attempt in range(1, self.attempts + 1):
            if is_ncbi:
                wait = self.ncbi_interval - (time.monotonic() - self.last_ncbi_request)
                if wait > 0:
                    time.sleep(wait)
            request = urllib.request.Request(url, headers={"User-Agent": f"SOP-GEO-002/{PRODUCT_VERSION} metadata-only"})
            try:
                if is_ncbi:
                    self.last_ncbi_request = time.monotonic()
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = response.read()
                    return data, response.status
            except urllib.error.HTTPError as error:
                last_error = error
                retryable = error.code == 429 or 500 <= error.code <= 599
                if not retryable or attempt == self.attempts:
                    failure = RuntimeError(f"HTTP request failed ({error.code}) for {url}")
                    failure.status_code = error.code
                    failure.retryable = retryable
                    raise failure from error
                retry_after = error.headers.get("Retry-After")
                delay = min(float(retry_after), 8.0) if retry_after and retry_after.isdigit() else min(2 ** (attempt - 1), 8)
                time.sleep(delay)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                last_error = error
                if attempt == self.attempts:
                    raise RuntimeError(f"transient request failure after {self.attempts} attempts for {url}: {error}") from error
                time.sleep(min(2 ** (attempt - 1), 8))
        raise RuntimeError(f"request failed for {url}: {last_error}")


class MetadataRecordError(ValueError):
    def __init__(self, message, observation_kind, response_pages=()):
        super().__init__(message)
        self.observation_kind = observation_kind
        self.response_pages = list(response_pages)


def read_tsv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_tsv(path, fieldnames, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_MINIMAL, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def save_response(outdir, relative_path, data):
    path = outdir / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def request_evidence(source_system, query, url, retrieved, relative_path, data, status, record_type="RESPONSE", record_accession="", field_name="response", occurrence=1, raw_value="", observation_kind="POSITIVE", observation_note=""):
    return {
        "schema_version": SCHEMA,
        "source_system": source_system,
        "query_accession": query,
        "source_url_or_parameters": url,
        "retrieval_utc": retrieved,
        "raw_response_path": str(relative_path),
        "response_sha256": sha256_bytes(data),
        "response_bytes": len(data),
        "http_status": status,
        "record_type": record_type,
        "record_accession": record_accession,
        "field_name": field_name,
        "occurrence_index": occurrence,
        "raw_value": raw_value,
        "observation_kind": observation_kind,
        "observation_note": observation_note,
    }


def experiment_facts(experiment, package, source_system, record_type, record_index, aliases, relationship_basis):
    """Materialize only the matched library and its explicitly packaged sample."""
    technical = {
        "source_system": source_system,
        "asserted_gsm_parents": sorted(set(value for value in aliases if GSM_RE.fullmatch(value))),
        "gsm_relationship_basis": relationship_basis,
        "library_strategy": "".join(node.text or "" for node in package.findall(".//LIBRARY_DESCRIPTOR/LIBRARY_STRATEGY")),
        "library_source": "".join(node.text or "" for node in package.findall(".//LIBRARY_DESCRIPTOR/LIBRARY_SOURCE")),
        "library_selection": "".join(node.text or "" for node in package.findall(".//LIBRARY_DESCRIPTOR/LIBRARY_SELECTION")),
        "library_layout": "".join(node.tag.split("}")[-1] for node in package.findall(".//LIBRARY_DESCRIPTOR/LIBRARY_LAYOUT/*")),
        "library_prep": "".join(node.text or "" for node in package.findall(".//LIBRARY_DESCRIPTOR/LIBRARY_CONSTRUCTION_PROTOCOL")),
        "title": " ".join("".join(node.itertext()) for node in experiment.findall("TITLE")),
        "description": " ".join("".join(node.itertext()) for node in experiment.findall("DESIGN/DESIGN_DESCRIPTION")),
        "instrument_model": "".join(node.text or "" for node in package.findall(".//PLATFORM/*/INSTRUMENT_MODEL")),
        "provenance": {"record_type": record_type, "record_index": record_index},
    }
    platform_nodes = package.findall(".//PLATFORM/*")
    if platform_nodes:
        technical["instrument_platform"] = platform_nodes[0].tag.split("}")[-1]
    sample = package.find(".//SAMPLE")
    if sample is not None:
        technical["sample_title"] = " ".join("".join(node.itertext()) for node in sample.findall("TITLE"))
        technical["sample_description"] = " ".join("".join(node.itertext()) for node in sample.findall("DESCRIPTION"))
        technical["sample_attributes"] = [
            ": ".join("".join(node.itertext()).strip() for node in attribute if node.tag in {"TAG", "VALUE"})
            for attribute in sample.findall(".//SAMPLE_ATTRIBUTES/SAMPLE_ATTRIBUTE")
        ]
        scientific_name = "".join(node.text or "" for node in sample.findall(".//SCIENTIFIC_NAME"))
        tax_id = "".join(node.text or "" for node in sample.findall(".//TAXON_ID"))
        if scientific_name:
            technical["organism"] = scientific_name
        if tax_id:
            technical["tax_id"] = tax_id
        sample_attribute_keys = {
            "reference": "reference_text", "reference genome": "reference_text",
            "assembly": "assembly_text", "genome build": "assembly_text",
            "preservation": "preservation", "ffpe": "ffpe_status",
            "strandedness": "strandedness", "strand specificity": "strandedness",
            "umi": "molecular_umi", "molecular umi": "molecular_umi",
            "molecular barcode": "molecular_umi", "sample index": "sample_index",
            "cell barcode": "cell_barcode", "adapter": "adapter",
        }
        for attribute in sample.findall(".//SAMPLE_ATTRIBUTES/SAMPLE_ATTRIBUTE"):
            tag = "".join(attribute.findall("TAG")[0].itertext()).strip().lower() if attribute.findall("TAG") else ""
            value = "".join(attribute.findall("VALUE")[0].itertext()).strip() if attribute.findall("VALUE") else ""
            target = sample_attribute_keys.get(tag)
            if target and value:
                existing = technical.get(target, "")
                technical[target] = ";".join(value for value in (existing, value) if value)
    spot_lengths = [node.text or "" for node in package.findall(".//RUN_ATTRIBUTES/ATTRIBUTE")
                    if (node.get("attribute_name") or "").lower() in {"spot_length", "read_length"} and node.text]
    spot_lengths += [node.text or "" for node in package.findall(".//SPOT_DESCRIPTOR//READ_LEN") if node.text]
    if spot_lengths:
        technical["read_length"] = ";".join(sorted(set(spot_lengths)))
    index_context = []
    technical_context = []
    for read_index, read_spec in enumerate(package.findall(".//SPOT_DESCRIPTOR//READ_SPEC"), start=1):
        values = {child.tag.split("}")[-1].upper(): "".join(child.itertext()).strip()
                  for child in list(read_spec) if "".join(child.itertext()).strip()}
        read_class = values.get("READ_CLASS", "")
        read_type = values.get("READ_TYPE", "")
        declared_index = values.get("READ_INDEX", "")
        read_len = values.get("READ_LEN", "")
        if read_len:
            technical["read_length"] = ";".join(sorted(set(filter(None, (technical.get("read_length", ""), read_len)))))
        descriptor = ":".join(part for part in (read_class, read_type) if part)
        lowered = f"{read_class} {read_type}".lower()
        if "index" in lowered or "barcode" in lowered:
            index_role = f"I{int(declared_index) + 1}" if declared_index.isdigit() else "INDEX_UNRESOLVED"
            index_context.append(f"{index_role}:{descriptor or 'INDEX'}")
        elif "technical" in lowered:
            technical_context.append(descriptor or f"READ{read_index}")
    if index_context:
        technical["index_read"] = ";".join(sorted(set(index_context)))
    if technical_context:
        technical["technical_read"] = ";".join(sorted(set(technical_context)))
    return technical


def parse_sra_xml(data, gsm, include_technical=False, linked_experiments=(), linked_runs=()):
    """Consume packages with a qualified GSM assertion or an exact GEO link.

    A matching explicit experiment link does not require a mirrored GSM field
    in the archive. A shared BioSample/project is never a library identity rule.
    """
    root = ET.fromstring(data)
    errors = ["".join(node.itertext()).strip() for node in root.iter() if node.tag.lower() == "error"]
    if errors:
        text = "; ".join(errors)
        kind = "NOT_PUBLIC" if re.search(r"\bnot[- ]public\b|\bnot publicly available\b", text, re.I) else "API_ERROR"
        raise MetadataRecordError(text, kind)
    experiments = []
    runs = []
    for package_index, package in enumerate(root.findall(".//EXPERIMENT_PACKAGE"), start=1):
        experiment = package.find("EXPERIMENT")
        if experiment is None:
            continue
        srx = (experiment.get("accession") or "").strip()
        if not SRX_RE.fullmatch(srx):
            continue
        geo_values = [node.text.strip() for node in package.findall(".//EXTERNAL_ID[@namespace='GEO']") if node.text]
        aliases = [experiment.get("alias") or ""] + geo_values
        exact_run_link = any(
            (run.get("accession") or "").strip() in linked_runs and
            ((run.find("EXPERIMENT_REF").get("accession") if run.find("EXPERIMENT_REF") is not None else srx) or srx).strip() == srx
            for run in package.findall("RUN_SET/RUN")
        )
        if gsm not in aliases and srx not in linked_experiments and not exact_run_link:
            continue
        basis = "ARCHIVE_GSM_DECLARATION" if gsm in aliases else "GEO_EXPERIMENT_RELATION" if srx in linked_experiments else "GEO_RUN_RELATION"
        technical = experiment_facts(experiment, package, "NCBI_SRA", "EXPERIMENT_PACKAGE", package_index, aliases, basis)
        experiments.append((srx, package_index, experiment.get("alias") or "", technical) if include_technical else (srx, package_index, experiment.get("alias") or ""))
        run_set = package.find("RUN_SET")
        if run_set is not None:
            for run_index, run in enumerate(run_set.findall("RUN"), start=1):
                srr = (run.get("accession") or "").strip()
                ref = run.find("EXPERIMENT_REF")
                run_srx = (ref.get("accession") if ref is not None else srx) or ""
                runs.append((run_srx.strip(), srr, package_index, run_index))
    return experiments, runs


def parse_ena_experiment_xml(data, requested_experiment):
    """Require the exact requested library; sample/project links cannot assign it."""
    root = ET.fromstring(data)
    all_records = list(root.iter("EXPERIMENT"))
    records = [(index, node) for index, node in enumerate(all_records, start=1)
               if node.get("accession") == requested_experiment]
    if not records:
        errors = ["".join(node.itertext()).strip() for node in root.iter() if node.tag.lower() == "error"]
        if errors:
            raise MetadataRecordError("; ".join(errors), "API_ERROR")
        if all_records:
            raise MetadataRecordError("ENA XML does not contain the requested experiment", "INVALID_RESPONSE")
        if root.tag != "EXPERIMENT_SET":
            raise MetadataRecordError("ENA XML lacks an experiment record set", "INVALID_RESPONSE")
        return []
    facts = []
    for index, experiment in records:
        aliases = [experiment.get("alias") or ""] + [
            node.text.strip() for node in experiment.findall(".//EXTERNAL_ID[@namespace='GEO']") if node.text
        ]
        facts.append(experiment_facts(experiment, experiment, "ENA", "EXPERIMENT", index, aliases,
                                      "EXPLICIT_EXPERIMENT_RELATION"))
    return facts


def parse_esearch_page(data):
    payload = json.loads(data.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("SRA ESearch response is not an object")
    result = payload.get("esearchresult")
    # An OR query may report an unmatched GSM phrase while returning the
    # explicitly linked experiment's UID. That diagnostic is not an API
    # failure or grounds to discard qualified archive evidence.
    errors = result.get("errorlist", {}) if isinstance(result, dict) else {}
    api_error = payload.get("error") or (result.get("error") if isinstance(result, dict) else None)
    invalid_fields = errors.get("fieldsnotfound") if isinstance(errors, dict) else None
    if api_error or invalid_fields:
        raise MetadataRecordError("SRA ESearch API error: " + str(api_error or invalid_fields), "API_ERROR")
    if not isinstance(result, dict):
        raise ValueError("SRA ESearch response lacks esearchresult")
    try:
        count = int(result["count"])
        retstart = int(result["retstart"])
        retmax = int(result["retmax"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("SRA ESearch count/page structure is invalid") from error
    ids = result.get("idlist")
    if count < 0 or retstart < 0 or retmax < 0 or not isinstance(ids, list) or any(not str(uid).isdigit() for uid in ids):
        raise ValueError("SRA ESearch count/page structure is invalid")
    return count, retstart, retmax, [str(uid) for uid in ids]


def retrieve_all_sra_uids(client, gsm, page_size=100, linked_accessions=()):
    """Retrieve every ESearch UID and return deterministic page evidence."""
    query = " OR ".join(f"{accession}[All Fields]" for accession in [gsm] + sorted(set(linked_accessions)))
    pages = []
    expected_count = None
    retstart = 0
    while expected_count is None or retstart < expected_count:
        params = {"db": "sra", "term": query, "retmode": "json", "retstart": str(retstart), "retmax": str(page_size)}
        url = NCBI_BASE + "/esearch.fcgi?" + urllib.parse.urlencode(params)
        retrieved = utc_now()
        try:
            data, status = client.get(url)
        except RuntimeError as error:
            error.response_pages = pages
            raise
        page = {"number": len(pages) + 1, "retstart": retstart, "url": url, "retrieved": retrieved, "data": data, "status": status, "ids": []}
        try:
            count, actual_start, actual_max, ids = parse_esearch_page(data)
        except ValueError as error:
            raise MetadataRecordError(str(error), getattr(error, "observation_kind", "INVALID_RESPONSE"), pages + [page]) from error
        page["ids"] = ids
        pages.append(page)
        if expected_count is None:
            expected_count = count
        if count != expected_count or actual_start != retstart or actual_max != len(ids) or len(ids) > page_size:
            raise MetadataRecordError("SRA ESearch count or page structure changed during pagination", "INVALID_RESPONSE", pages)
        if expected_count == 0:
            break
        if not ids:
            raise MetadataRecordError("SRA ESearch page missing before reported count was retrieved", "INVALID_RESPONSE", pages)
        retstart += len(ids)
    all_ids = [uid for page in pages for uid in page["ids"]]
    if len(all_ids) != expected_count or len(set(all_ids)) != expected_count:
        raise MetadataRecordError("SRA ESearch unique UID count does not match reported count", "INVALID_RESPONSE", pages)
    return query, all_ids, pages


def series_roster_occurrences(source_file):
    opener = gzip.open if source_file.suffix.lower() == ".gz" else open
    with opener(source_file, "rt", encoding="utf-8", errors="replace") as handle:
        values = [line.split("=", 1)[1].strip() for line in handle if line.startswith("!Series_sample_id") and "=" in line]
    return values


def geo_scientific_sources(source_file, evidence, relative_path):
    """Reuse retained member evidence; admit GPL facts by explicit platform ID."""
    fields = defaultdict(lambda: defaultdict(list))
    for row in evidence:
        name = row.get('field_name', '')
        if name.startswith('!Sample_'):
            fields[row['gsm_accession']][name.removeprefix('!Sample_')].append(row.get('value', ''))
    platforms = defaultdict(lambda: defaultdict(list))
    series = defaultdict(list)
    opener = gzip.open if source_file.suffix.lower() == '.gz' else open
    entity, accession = '', ''
    with opener(source_file, 'rt', encoding='utf-8', errors='replace') as handle:
        for raw in handle:
            if raw.startswith('^') and '=' in raw:
                entity, accession = [part.strip() for part in raw[1:].split('=', 1)]
            elif raw.startswith('!') and '=' in raw:
                name, value = [part.strip() for part in raw[1:].split('=', 1)]
                if entity == 'PLATFORM' and name in {'Platform_title', 'Platform_technology'}:
                    platforms[accession][name.removeprefix('Platform_')].append(value)
                elif entity == 'SERIES' and name in {'Series_title', 'Series_overall_design'}:
                    series[name.removeprefix('Series_')].append(value)
    sources = {}
    for gsm, member in fields.items():
        for gpl in member.get('platform_id', []):
            member['platform_title'].extend(platforms[gpl].get('title', []))
            member['platform_technology'].extend(platforms[gpl].get('technology', []))
        member['_series_title'].extend(series.get('title', []))
        member['series_overall_design'].extend(series.get('overall_design', []))
        sources[gsm] = [('GEO', str(relative_path), dict(member))]
    return sources


def parse_ena_tsv(data):
    text = data.decode("utf-8-sig")
    if not text.strip():
        return []
    reader = csv.DictReader(io.StringIO(text), delimiter="\t")
    if reader.fieldnames is None or not {"run_accession", "experiment_accession"}.issubset(reader.fieldnames):
        raise ValueError("ENA response lacks required identity fields")
    return list(reader)


def ena_availability(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row.get("run_accession", "")].append(row)
    states = {}
    for srr, records in grouped.items():
        facts = {(row.get("fastq_ftp", ""), row.get("fastq_md5", ""), row.get("fastq_bytes", "")) for row in records}
        if len(facts) > 1:
            states[srr] = "CONFLICT"
        elif any(all(value.strip() for value in fact) for fact in facts):
            states[srr] = "AVAILABLE"
        else:
            states[srr] = "NOT_AVAILABLE"
    return states


def source_failure_observation(error):
    """Keep permanent archive responses distinct from transient transport errors."""
    if isinstance(error, MetadataRecordError):
        return error.observation_kind, error.observation_kind
    status = getattr(error, "status_code", None)
    if status == 404:
        return "PERMANENT_NOT_FOUND", "ABSENT"
    if status in {401, 403}:
        return "RESTRICTED", "RESTRICTED"
    if status == 410:
        return "WITHDRAWN", "WITHDRAWN"
    return "TEMPORARY_UNAVAILABLE", "TEMPORARY_UNAVAILABLE"


def _observation_row(source_system, query, url, retrieved, record_type, accession, field_name, raw_value, observation_kind, note=""):
    return request_evidence(
        source_system, query, url, retrieved, "", b"", "", record_type,
        accession, field_name, 1, raw_value, observation_kind, note,
    )


def prompt_selection(gse, roster, eligible, input_fn=input, output_fn=print):
    print("[STAGE] GSM selection...", file=sys.stderr)
    output_fn("")
    output_fn("Final ELIGIBLE GSM accessions: " + (" ".join(sorted(eligible)) if eligible else "none"))
    output_fn("Eligibility requires bulk, conventional transcriptome and short-read evidence; public FASTQ availability is evaluated separately.")
    output_fn("All [A]")
    output_fn("Select desired GSMs: enter uppercase GSM accessions separated by spaces")
    output_fn("Quit [Q]")
    output_fn("")
    while True:
        try:
            response = input_fn("Selection: ")
        except EOFError:
            return {"mode": "EOF", "selected_gsms": []}
        try:
            result = parse_gsm_selection(response, roster, eligible)
        except SelectionError as error:
            output_fn("Rejected selection: " + str(error))
            continue
        if result["mode"] == "QUIT":
            output_fn("Selection ended: Quit (no acquisition authorized).")
        elif result["mode"] == "ALL":
            output_fn(f"Selected GSM scope: All eligible GSMs ({len(result['selected_gsms'])}).")
        else:
            output_fn("Selected GSM scope: " + " ".join(result["selected_gsms"]))
        return result


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--gse", required=True)
    parser.add_argument("--outdir", required=True)
    args = parser.parse_args(argv)
    gse = args.gse.strip().upper()
    outdir = pathlib.Path(args.outdir).resolve()
    if not re.fullmatch(r"GSE[0-9]+", gse):
        raise ValueError("invalid GSE accession")
    return resolve(gse, outdir)


def resolve(gse, outdir):
    sample_path = outdir / "sample_metadata.tsv"
    evidence_path = outdir / "metadata_evidence.tsv"
    discovery_path = outdir / "discovery_summary.tsv"
    if not all(path.is_file() for path in (sample_path, evidence_path, discovery_path)):
        raise FileNotFoundError("GEO discovery outputs are required before identity resolution")

    samples_meta = read_tsv(sample_path)
    geo_evidence = read_tsv(evidence_path)
    discovery = read_tsv(discovery_path)
    if len(discovery) != 1 or discovery[0].get("run_result") != "SUCCESS" or discovery[0].get("roster_resolution_state", "CONFIRMED") != "CONFIRMED":
        raise RuntimeError("GEO discovery did not establish a complete, reviewable roster")
    if any(row.get("gse_accession") != gse for row in samples_meta):
        raise RuntimeError("GSE mismatch in sample metadata")

    retrieval_started = utc_now()
    client = MetadataClient()
    identity_evidence = []
    edges = []
    sra_srx_by_gsm = defaultdict(list)
    sra_srr_by_srx = defaultdict(list)
    ena_srr_by_srx = defaultdict(list)
    sra_technical_by_srx = defaultdict(list)
    ena_technical_by_srx = defaultdict(list)
    sra_status_by_gsm = {}
    sra_status_by_srx = defaultdict(lambda: "SUCCESS")
    ena_status_by_srx = {}
    availability_by_srx = defaultdict(dict)
    layouts_by_srx = defaultdict(lambda: defaultdict(set))

    source_relative = discovery[0]["source_file"]
    source_file = outdir / source_relative
    scientific_sources = geo_scientific_sources(source_file, geo_evidence, source_relative)
    source_sha = sha256_file(source_file)
    roster_occurrences = series_roster_occurrences(source_file)
    final_gsms = sorted(row["gsm_accession"] for row in samples_meta)
    if sorted(set(roster_occurrences)) != final_gsms:
        raise RuntimeError("GEO Series roster evidence no longer matches the accepted final GSM roster")
    for occurrence, gsm in enumerate(roster_occurrences, start=1):
        edges.append(edge_row("GSE", gse, "HAS_SAMPLE", "GSM", gsm, "GEO", source_relative, "!Series_sample_id", occurrence, "SUPPORTED"))
        identity_evidence.append({
            "schema_version": SCHEMA, "source_system": "GEO", "query_accession": gse,
            "source_url_or_parameters": discovery[0].get("source_url", ""), "retrieval_utc": discovery[0].get("retrieval_utc", ""),
            "raw_response_path": source_relative, "response_sha256": source_sha, "response_bytes": source_file.stat().st_size,
            "http_status": "200", "record_type": "GSM", "record_accession": gsm, "field_name": "!Series_sample_id",
            "occurrence_index": occurrence, "raw_value": gsm, "observation_kind": "POSITIVE", "observation_note": "complete GEO family SOFT roster",
        })
    geo_srx_by_gsm = defaultdict(list)
    geo_runs_by_gsm = defaultdict(list)
    relation_rows = [row for row in geo_evidence if row.get("field_name") == "!Sample_relation"]
    for row in relation_rows:
        gsm = row["gsm_accession"]
        value = row.get("value", "")
        geo_runs_by_gsm[gsm].extend(re.findall(r"(?<![A-Z0-9])([SED]RR[0-9]+)(?![A-Z0-9])", value.upper()))
        matches = list(re.finditer(r"(?<![A-Z0-9])([SED]RX[0-9]+)(?![A-Z0-9])", value.upper()))
        for match_index, match in enumerate(matches, start=1):
            srx = match.group(1)
            geo_srx_by_gsm[gsm].append(srx)
            edges.append(edge_row("GSM", gsm, "HAS_EXPERIMENT", "SRX", srx, "GEO", source_relative, f"metadata_evidence record {row.get('record_index','')}", row.get("occurrence_index", ""), "SUPPORTED"))
            identity_evidence.append({
                "schema_version": SCHEMA, "source_system": "GEO", "query_accession": gsm,
                "source_url_or_parameters": discovery[0].get("source_url", ""), "retrieval_utc": discovery[0].get("retrieval_utc", ""),
                "raw_response_path": source_relative, "response_sha256": source_sha, "response_bytes": source_file.stat().st_size,
                "http_status": "200", "record_type": "SRX", "record_accession": srx, "field_name": row["field_name"],
                "occurrence_index": row.get("occurrence_index", match_index), "raw_value": value, "observation_kind": "POSITIVE", "observation_note": "GEO sample relation",
            })

    for sample in sorted(samples_meta, key=lambda row: row["gsm_accession"]):
        gsm = sample["gsm_accession"]
        try:
            query, ids, pages = retrieve_all_sra_uids(client, gsm, linked_accessions=geo_srx_by_gsm[gsm] + geo_runs_by_gsm[gsm])
            sra_status_by_gsm[gsm] = "SUCCESS"
        except (RuntimeError, MetadataRecordError) as error:
            failure_state, observation_kind = source_failure_observation(error)
            sra_status_by_gsm[gsm] = failure_state
            for page in getattr(error, "response_pages", []):
                esearch_rel = pathlib.Path("source") / "sra" / f"{gsm}.esearch.page{page['number']:04d}.json"
                save_response(outdir, esearch_rel, page["data"])
                identity_evidence.append(request_evidence("NCBI_SRA", gsm, page["url"], page["retrieved"], esearch_rel,
                                                         page["data"], page["status"], observation_kind=observation_kind,
                                                         observation_note=str(error)))
            note = "invalid or incomplete source response" if isinstance(error, MetadataRecordError) else "bounded retry exhausted"
            identity_evidence.append(_observation_row("NCBI_SRA", gsm, "", utc_now(), "GSM_SRX_RELATIONSHIP", gsm, "SRA query", str(error), observation_kind, note))
            continue
        global_index = 0
        for page in pages:
            esearch_rel = pathlib.Path("source") / "sra" / f"{gsm}.esearch.page{page['number']:04d}.json"
            save_response(outdir, esearch_rel, page["data"])
            identity_evidence.append(request_evidence("NCBI_SRA", gsm, page["url"], page["retrieved"], esearch_rel, page["data"], page["status"], raw_value=query))
            for page_index, uid in enumerate(page["ids"], start=1):
                global_index += 1
                identity_evidence.append(request_evidence("NCBI_SRA", gsm, page["url"], page["retrieved"], esearch_rel, page["data"], page["status"], "SRA_UID", uid, "idlist", f"{page['number']}.{page_index}", uid))
        if not ids:
            continue

        efetch_params = {"db": "sra", "id": ",".join(ids), "rettype": "full", "retmode": "xml"}
        efetch_url = NCBI_BASE + "/efetch.fcgi?" + urllib.parse.urlencode(efetch_params)
        retrieved = utc_now()
        try:
            xml_data, status = client.get(efetch_url)
        except RuntimeError as error:
            failure_state, observation_kind = source_failure_observation(error)
            sra_status_by_gsm[gsm] = failure_state
            identity_evidence.append(_observation_row("NCBI_SRA", gsm, efetch_url, retrieved, "GSM_SRX_RELATIONSHIP", gsm, "EFetch", str(error), observation_kind, "bounded retry exhausted"))
            continue
        xml_rel = pathlib.Path("source") / "sra" / f"{gsm}.efetch.xml"
        save_response(outdir, xml_rel, xml_data)
        identity_evidence.append(request_evidence("NCBI_SRA", gsm, efetch_url, retrieved, xml_rel, xml_data, status))
        try:
            experiments, runs = parse_sra_xml(xml_data, gsm, include_technical=True,
                                             linked_experiments=geo_srx_by_gsm[gsm], linked_runs=geo_runs_by_gsm[gsm])
        except (ValueError, ET.ParseError) as error:
            observation = getattr(error, "observation_kind", "INVALID_RESPONSE")
            sra_status_by_gsm[gsm] = observation
            identity_evidence.append(request_evidence("NCBI_SRA", gsm, efetch_url, retrieved, xml_rel, xml_data, status,
                                                     observation_kind=observation, observation_note=str(error)))
            continue
        for srx, package_index, alias, technical in experiments:
            technical['provenance']['evidence_path'] = str(xml_rel)
            sra_srx_by_gsm[gsm].append(srx)
            identity_evidence.append(request_evidence("NCBI_SRA", gsm, efetch_url, retrieved, xml_rel, xml_data, status, "SRX", srx, "EXPERIMENT@accession", package_index, srx))
            sra_technical_by_srx[srx].append(technical)
            for field_name, raw_value in technical.items():
                if field_name != "source_system":
                    identity_evidence.append(request_evidence("NCBI_SRA", srx, efetch_url, retrieved, xml_rel, xml_data, status, "SRX_TECHNICAL", srx, field_name, package_index, raw_value))
            link_source = "NCBI_SRA" if technical["gsm_relationship_basis"] == "ARCHIVE_GSM_DECLARATION" else "GEO+NCBI_SRA"
            edges.append(edge_row("GSM", gsm, "HAS_EXPERIMENT", "SRX", srx, link_source, xml_rel, f"EXPERIMENT_PACKAGE[{package_index}] alias={alias}; basis={technical['gsm_relationship_basis']}", package_index, "SUPPORTED"))
        for run_srx, srr, package_index, run_index in runs:
            sra_srr_by_srx[run_srx].append(srr)
            occurrence = f"{package_index}.{run_index}"
            identity_evidence.append(request_evidence("NCBI_SRA", run_srx, efetch_url, retrieved, xml_rel, xml_data, status, "SRR", srr, "RUN@accession", occurrence, srr))
            edges.append(edge_row("SRX", run_srx, "HAS_RUN", "SRR", srr, "NCBI_SRA", xml_rel, f"RUN[{run_index}]/EXPERIMENT_REF", occurrence, "SUPPORTED"))

    all_srx = sorted(set(value for values in geo_srx_by_gsm.values() for value in values) | set(value for values in sra_srx_by_gsm.values() for value in values))
    for requested_srx in all_srx:
        ena_params = {"accession": requested_srx, "result": "read_run", "fields": ",".join(ENA_FIELDS), "format": "tsv", "download": "false"}
        ena_url = ENA_BASE + "?" + urllib.parse.urlencode(ena_params)
        retrieved = utc_now()
        try:
            ena_data, status = client.get(ena_url)
            ena_status_by_srx[requested_srx] = "SUCCESS"
        except RuntimeError as error:
            failure_state, observation_kind = source_failure_observation(error)
            ena_status_by_srx[requested_srx] = failure_state
            identity_evidence.append(_observation_row("ENA", requested_srx, ena_url, retrieved, "SRX_SRR_RELATIONSHIP", requested_srx, "read_run", str(error), observation_kind, "bounded retry exhausted"))
            continue
        ena_rel = pathlib.Path("source") / "ena" / f"{requested_srx}.read_run.tsv"
        save_response(outdir, ena_rel, ena_data)
        identity_evidence.append(request_evidence("ENA", requested_srx, ena_url, retrieved, ena_rel, ena_data, status))
        try:
            rows = parse_ena_tsv(ena_data)
        except ValueError as error:
            ena_status_by_srx[requested_srx] = "INVALID_RESPONSE"
            identity_evidence.append(request_evidence("ENA", requested_srx, ena_url, retrieved, ena_rel, ena_data, status,
                                                     observation_kind="INVALID_RESPONSE", observation_note=str(error)))
            continue
        row_states = ena_availability(rows)
        for row_index, row in enumerate(rows, start=1):
            actual_srx = row.get("experiment_accession", "").strip()
            srr = row.get("run_accession", "").strip()
            ena_srr_by_srx[actual_srx].append(srr)
            ena_technical_by_srx[actual_srx].append(dict(row, source_system="ENA", provenance={"record_type": "read_run", "record_index": row_index, "requested_srx": requested_srx, "evidence_path": str(ena_rel)}))
            availability_by_srx[actual_srx][srr] = row_states.get(srr, "UNKNOWN")
            layout = row.get("library_layout", "").strip().upper()
            if layout:
                layouts_by_srx[actual_srx][srr].add(layout)
            edges.append(edge_row("SRX", actual_srx, "HAS_RUN", "SRR", srr, "ENA", ena_rel, f"read_run row {row_index}", row_index, "SUPPORTED"))
            for field_index, field_name in enumerate(ENA_FIELDS, start=1):
                identity_evidence.append(request_evidence("ENA", requested_srx, ena_url, retrieved, ena_rel, ena_data, status, "SRR", srr, field_name, f"{row_index}.{field_index}", row.get(field_name, "")))

    # A missing NCBI detail record is a source observation, not a reason to
    # discard the explicitly linked ENA library. Keep XML detail separate from
    # the portal run/file observation; XML does not manufacture runs or files.
    for srx in all_srx:
        if sra_technical_by_srx[srx]:
            from geo_eligibility import assess_current_library
            owners = [gsm for gsm in final_gsms if srx in geo_srx_by_gsm[gsm] + sra_srx_by_gsm[gsm]]
            sources = list(scientific_sources.get(owners[0], [])) if len(owners) == 1 else []
            sources += [(fact['source_system'], fact['provenance'].get('evidence_path', ''), fact)
                        for fact in sra_technical_by_srx[srx] + ena_technical_by_srx[srx]]
            assessment, _ = assess_current_library(srx, sources)
            if assessment['eligibility_state'] != 'REVIEW_REQUIRED':
                continue
        url = ENA_XML_BASE + srx
        retrieved = utc_now()
        try:
            data, status = client.get(url)
        except RuntimeError as error:
            _, kind = source_failure_observation(error)
            identity_evidence.append(_observation_row("ENA", srx, url, retrieved, "EXPERIMENT_DETAIL", srx,
                                                      "experiment XML", str(error), kind, "bounded retry exhausted"))
            continue
        relative = pathlib.Path("source") / "ena" / f"{srx}.experiment.xml"
        save_response(outdir, relative, data)
        try:
            facts = parse_ena_experiment_xml(data, srx)
        except (ValueError, ET.ParseError) as error:
            kind = getattr(error, "observation_kind", "INVALID_RESPONSE")
            identity_evidence.append(request_evidence("ENA", srx, url, retrieved, relative, data, status,
                                                      "EXPERIMENT_DETAIL", srx, observation_kind=kind,
                                                      observation_note=str(error)))
            continue
        identity_evidence.append(request_evidence("ENA", srx, url, retrieved, relative, data, status,
                                                  "EXPERIMENT_DETAIL", srx,
                                                  observation_kind="POSITIVE" if facts else "ABSENT"))
        ena_technical_by_srx[srx].extend(facts)
        for fact in facts:
            fact['provenance']['evidence_path'] = str(relative)
            index = fact["provenance"]["record_index"]
            for name, value in fact.items():
                if name != "source_system":
                    identity_evidence.append(request_evidence("ENA", srx, url, retrieved, relative, data, status,
                                                              "SRX_TECHNICAL", srx, name, index, value))

    for gsm in final_gsms:
        if not geo_srx_by_gsm[gsm]:
            identity_evidence.append(_observation_row("GEO", gsm, discovery[0].get("source_url", ""), discovery[0].get("retrieval_utc", ""), "GSM_SRX_RELATIONSHIP", gsm, "!Sample_relation", "", "ABSENT", "successful GEO roster contains no SRX relation"))
        if not sra_srx_by_gsm[gsm]:
            kind = sra_status_by_gsm.get(gsm, "SUCCESS")
            kind = "ABSENT" if kind in {"SUCCESS", "EMPTY", "PERMANENT_NOT_FOUND"} else kind
            identity_evidence.append(_observation_row("NCBI_SRA", gsm, "", retrieval_started, "GSM_SRX_RELATIONSHIP", gsm, "SRA experiment", "", kind, "bounded source observation"))
        for srx in set(geo_srx_by_gsm[gsm] + sra_srx_by_gsm[gsm]):
            if sra_status_by_gsm.get(gsm) not in {"SUCCESS", "EMPTY"}:
                sra_status_by_srx[srx] = sra_status_by_gsm[gsm]
    for srx in all_srx:
        if not ena_srr_by_srx[srx]:
            kind = ena_status_by_srx.get(srx, "SUCCESS")
            kind = "ABSENT" if kind in {"SUCCESS", "EMPTY", "PERMANENT_NOT_FOUND"} else kind
            identity_evidence.append(_observation_row("ENA", srx, "", retrieval_started, "SRX_SRR_RELATIONSHIP", srx, "read_run", "", kind, "bounded source observation"))

    samples = []
    for row in samples_meta:
        gsm = row["gsm_accession"]
        samples.append({"gsm": gsm, "eligibility": row["eligibility_state"], "geo_srx": geo_srx_by_gsm[gsm], "sra_srx": sra_srx_by_gsm[gsm], "scientific_sources": scientific_sources.get(gsm, []), "source_status": {"GEO": "SUCCESS", "NCBI_SRA": sra_status_by_gsm.get(gsm, "SUCCESS")}})
    experiments = {}
    for srx in sorted(set(all_srx) | set(sra_srr_by_srx) | set(ena_srr_by_srx)):
        experiments[srx] = {
            "sra_srr": sra_srr_by_srx[srx],
            "ena_srr": ena_srr_by_srx[srx],
            "source_status": {"NCBI_SRA": sra_status_by_srx.get(srx, "SUCCESS"), "ENA": ena_status_by_srx.get(srx, "SUCCESS")},
            "technical_facts": sra_technical_by_srx[srx] + ena_technical_by_srx[srx],
            "asserted_gsm_parents": sorted({parent for fact in sra_technical_by_srx[srx] + ena_technical_by_srx[srx] for parent in fact.get("asserted_gsm_parents", [])}),
            "availability": availability_by_srx[srx],
            "layouts": {srr: ";".join(sorted(values)) for srr, values in layouts_by_srx[srx].items()},
        }

    preliminary_result = reconcile_identity(gse, samples, experiments)
    if preliminary_result["final_eligible_gsms"]:
        choice = prompt_selection(gse, final_gsms, preliminary_result["final_eligible_gsms"])
    else:
        choice = {"mode": "NONE", "selected_gsms": []}
        print("No final ELIGIBLE GSM is selectable; no acquisition state was created.", file=sys.stderr)
    if choice["mode"] == "QUIT":
        return 3
    if choice["mode"] == "EOF":
        return 4
    selection_utc = utc_now() if choice["mode"] in {"ALL", "SUBSET"} else ""
    result = reconcile_identity(gse, samples, experiments, choice["selected_gsms"], choice["mode"], selection_utc)
    write_outputs(outdir, gse, samples_meta, result, edges, identity_evidence, retrieval_started,
                  geo_evidence=geo_evidence,
                  sra_technical_by_srx=sra_technical_by_srx,
                  ena_technical_by_srx=ena_technical_by_srx)
    return 0 if result["top_level_result"] == "SUCCESS" else 2


def edge_row(source_type, source, relation, target_type, target, system, evidence_file, record, occurrence, state):
    return {
        "schema_version": SCHEMA, "source_object_type": source_type, "source_accession": source,
        "relation": relation, "target_object_type": target_type, "target_accession": target,
        "source_system": system, "evidence_file": str(evidence_file), "evidence_record": record,
        "evidence_occurrence": occurrence, "assertion_state": state,
    }


def build_node_rows(gse, result, edges):
    """Build node audit rows from reconciled state and actual edge evidence."""
    source_order = {"GEO": 0, "NCBI_SRA": 1, "ENA": 2}
    node_sources = defaultdict(set)
    for edge in edges:
        node_sources[(edge["source_object_type"], edge["source_accession"])].add(edge["source_system"])
        node_sources[(edge["target_object_type"], edge["target_accession"])].add(edge["source_system"])
    sources_for = lambda object_type, accession: ";".join(sorted(node_sources[(object_type, accession)], key=lambda value: (source_order.get(value, 99), value)))

    node_rows = [{"schema_version": SCHEMA, "object_type": "GSE", "accession": gse, "resolution_state": "CONFIRMED", "eligibility_state": "", "scope_disposition": "", "selection_state": "", "supporting_source": sources_for("GSE", gse), "reason_code": ""}]
    for gsm, record in sorted(result["gsm_results"].items()):
        node_rows.append({"schema_version": SCHEMA, "object_type": "GSM", "accession": gsm, "resolution_state": record["state"], "eligibility_state": record["eligibility"], "scope_disposition": "", "selection_state": "SELECTED" if gsm in result["selected_gsms"] else "UNSELECTED", "supporting_source": sources_for("GSM", gsm), "reason_code": ";".join(sorted(set(record["reasons"] + record.get("final_reasons", []))))})
    for srx, record in sorted(result["srx_results"].items()):
        node_rows.append({"schema_version": SCHEMA, "object_type": "SRX", "accession": srx, "resolution_state": record["state"], "eligibility_state": "", "scope_disposition": record["scope_disposition"], "selection_state": "SELECTED" if any(row["srx_accession"] == srx and row["selection_state"] == "SELECTED" for row in result["manifest"]) else "UNSELECTED", "supporting_source": sources_for("SRX", srx), "reason_code": ";".join(sorted(set(record["reasons"] + record.get("scope_reason_codes", []))))})
    srrs = sorted(result["srr_claims"])
    for srr in srrs:
        parents = result["srr_claims"][srr]
        parent_states = [result["srx_results"][parent]["state"] for parent in parents]
        state = "CONFLICT" if srr in result["conflicting_srrs"] or "CONFLICT" in parent_states else "MISSING" if "MISSING" in parent_states else "CONFIRMED"
        reasons = set()
        for parent in parents:
            reasons.update(result["srx_results"][parent]["reasons"])
        if srr in result["conflicting_srrs"]:
            reasons.add("SRR_MULTIPLE_SRX_PARENTS")
        node_rows.append({"schema_version": SCHEMA, "object_type": "SRR", "accession": srr, "resolution_state": state, "eligibility_state": "", "scope_disposition": "", "selection_state": "SELECTED" if any(row["srr_accession"] == srr and row["selection_state"] == "SELECTED" for row in result["manifest"]) else "UNSELECTED", "supporting_source": sources_for("SRR", srr), "reason_code": ";".join(sorted(reasons)) if state != "CONFIRMED" else ""})
    order = {"GSE": 0, "GSM": 1, "SRX": 2, "SRR": 3}
    return sorted(node_rows, key=lambda row: (order[row["object_type"]], row["accession"]))


def write_outputs(outdir, gse, samples_meta, result, edges, evidence, retrieval_started,
                  geo_evidence=None, sra_technical_by_srx=None, ena_technical_by_srx=None):
    approved_hash = ""
    if result["approved_population_frozen"] and result["approved_srrs"]:
        approved_content = approved_bytes(result["approved_srrs"])
        approved_path = outdir / "approved_srrs.txt"
        approved_path.write_bytes(approved_content)
        approved_hash = approved_sha256(result["approved_srrs"])
        (outdir / "approved_srrs.sha256").write_text(f"{approved_hash}  approved_srrs.txt\n", encoding="ascii")

    manifest_fields = ["schema_version", "gse_accession", "gsm_accession", "srx_accession", "srr_accession", "assay_eligibility", "preliminary_eligibility", "scope_disposition", "gsm_srx_equality", "sra_ena_srr_equality", "identity_state", "availability_state", "availability_reason", "library_layout", "selection_state", "approval_state", "reason_codes"]
    manifest_rows = [dict(row, schema_version=SCHEMA) for row in result["manifest"]]
    write_tsv(outdir / "accession_manifest.tsv", manifest_fields, manifest_rows)

    edge_fields = ["schema_version", "source_object_type", "source_accession", "relation", "target_object_type", "target_accession", "source_system", "evidence_file", "evidence_record", "evidence_occurrence", "assertion_state"]
    edge_rows = sorted(edges, key=lambda row: tuple(str(row.get(field, "")) for field in edge_fields[1:]))
    write_tsv(outdir / "identity_edges.tsv", edge_fields, edge_rows)

    evidence_fields = ["schema_version", "source_system", "query_accession", "source_url_or_parameters", "retrieval_utc", "raw_response_path", "response_sha256", "response_bytes", "http_status", "record_type", "record_accession", "field_name", "occurrence_index", "raw_value", "observation_kind", "observation_note"]
    for srx, record in sorted(result['srx_results'].items()):
        # Derived scientific evidence is explicitly distinguished from raw
        # archive responses and retains the matched clauses and their origins.
        evidence.append(_observation_row('SOP_GEO_002', srx, '', retrieval_started,
                                         'SCIENTIFIC_ASSESSMENT', srx, 'scoped_three_axis_assessment',
                                         json.dumps(record['scientific_classification'], ensure_ascii=False, sort_keys=True),
                                         'DERIVED', 'Product evaluation of retained GEO and exactly linked experiment facts'))
    write_tsv(outdir / "identity_evidence.tsv", evidence_fields, evidence)

    node_rows = build_node_rows(gse, result, edges)
    node_fields = ["schema_version", "object_type", "accession", "resolution_state", "eligibility_state", "scope_disposition", "selection_state", "supporting_source", "reason_code"]
    write_tsv(outdir / "identity_nodes.tsv", node_fields, node_rows)

    if result["selection_mode"] in {"ALL", "SUBSET"}:
        write_tsv(outdir / "gsm_selection.tsv", ["schema_version", "gse_accession", "gsm_accession", "selection_mode", "selection_utc"], selection_record_rows(gse, result["selected_gsms"], result["selection_mode"], result["selection_utc"]))
        library_rows = build_library_metadata(
            gse,
            samples_meta,
            geo_evidence or [],
            sra_technical_by_srx or {},
            ena_technical_by_srx or {},
            evidence,
            result["manifest"],
        )
        write_v04_tsv(outdir / "library_metadata.tsv", LIBRARY_METADATA_FIELDS, library_rows)

    srrs = sorted(result["srr_claims"])

    assay_counts = defaultdict(int)
    for record in result["gsm_results"].values():
        assay_counts[record["eligibility"]] += 1
    identity_counts = defaultdict(int)
    for row in node_rows:
        if row["object_type"] != "GSE":
            identity_counts[row["resolution_state"]] += 1
    availability_counts = defaultdict(int)
    for row in manifest_rows:
        if row["srr_accession"]:
            availability_counts[row["availability_state"]] += 1
    gsm_equal = all(record["equality"] == "EQUAL" for record in result["gsm_results"].values())
    srx_equal = all(record["equality"] == "EQUAL" for record in result["srx_results"].values())
    source_asymmetry_count = sum("SOURCE_ASYMMETRY" in record["reasons"] for record in result["gsm_results"].values()) + sum("SOURCE_ASYMMETRY" in record["reasons"] for record in result["srx_results"].values())
    temporary_source_failure_count = sum(any(reason.startswith("SOURCE_TEMPORARY_UNAVAILABLE") for reason in record["reasons"]) for record in result["gsm_results"].values()) + sum(any(reason.startswith("SOURCE_TEMPORARY_UNAVAILABLE") for reason in record["reasons"]) for record in result["srx_results"].values())
    approved_rows = [row for row in manifest_rows if row["approval_state"] == "APPROVED"]
    approved_gsms = sorted({row["gsm_accession"] for row in approved_rows})
    approved_srxs = sorted({row["srx_accession"] for row in approved_rows})
    layout_counts = defaultdict(int)
    for row in approved_rows:
        layout_counts[row.get("library_layout", "") or "UNKNOWN"] += 1
    layout_summary = ";".join(f"{layout}={layout_counts[layout]}" for layout in ("SINGLE", "PAIRED", "UNKNOWN") if layout_counts[layout])
    known_layouts = [row.get("library_layout", "") for row in approved_rows]
    expected_fastq_count = sum(1 if layout == "SINGLE" else 2 for layout in known_layouts) if all(layout in {"SINGLE", "PAIRED"} for layout in known_layouts) else ""
    summary = [{
        "schema_version": SCHEMA, "identity_schema_version": SCHEMA, "gse_accession": gse,
        "retrieval_utc": retrieval_started, "approved_set_generated_utc": utc_now() if result["approved_population_frozen"] and result["approved_srrs"] else "",
        "gsm_count": len(result["gsm_results"]), "srx_count": len(result["srx_results"]), "srr_count": len(srrs),
        "eligible_count": assay_counts["ELIGIBLE"], "excluded_count": assay_counts["NOT_ELIGIBLE"], "review_count": assay_counts["REVIEW_REQUIRED"],
        "confirmed_identity_count": identity_counts["CONFIRMED"], "conflict_identity_count": identity_counts["CONFLICT"], "missing_identity_count": identity_counts["MISSING"],
        "file_facts_present_count": availability_counts["AVAILABLE"], "file_facts_absent_count": availability_counts["NOT_AVAILABLE"],
        "availability_unknown_count": availability_counts["UNRESOLVED"], "availability_conflict_count": availability_counts["CONFLICT"],
        "final_eligible_gsm_count": len(result["final_eligible_gsms"]), "selected_gsm_count": len(result["selected_gsms"]), "selected_srx_count": len({row["srx_accession"] for row in manifest_rows if row["selection_state"] == "SELECTED" and row["scope_disposition"] == "IN_SCOPE" and row["srx_accession"]}), "selected_srr_count": len({row["srr_accession"] for row in manifest_rows if row["selection_state"] == "SELECTED" and row["scope_disposition"] == "IN_SCOPE" and row["approval_state"] == "APPROVED" and row["srr_accession"]}), "selection_mode": result["selection_mode"], "selection_utc": result["selection_utc"],
        "approved_gsm_count": len(approved_gsms), "approved_srx_count": len(approved_srxs),
        "approved_srr_count": len(result["approved_srrs"]), "approved_population_frozen": str(result["approved_population_frozen"]).upper(), "approved_set_sha256": approved_hash,
        "in_scope_srx_count": sum(record["scope_disposition"] == "IN_SCOPE" for record in result["srx_results"].values()), "out_of_scope_srx_count": sum(record["scope_disposition"] == "OUT_OF_SCOPE" for record in result["srx_results"].values()), "unresolved_srx_count": sum(record["scope_disposition"] == "UNRESOLVED" for record in result["srx_results"].values()), "source_asymmetry_count": source_asymmetry_count, "temporary_source_failure_count": temporary_source_failure_count,
        "layout_summary": layout_summary, "expected_fastq_count": expected_fastq_count,
        "all_geo_sra_srx_sets_equal": str(gsm_equal).upper(), "all_sra_ena_srr_sets_equal": str(srx_equal).upper(),
        "top_level_result": result["top_level_result"], "reason_codes": ";".join(result["reason_codes"]), "failure_reason": "", "r_runtime": os.environ.get("SOP_GEO_002_R_VERSION", "UNKNOWN"),
        "python_runtime": platform.python_version(), "geoquery_version": os.environ.get("SOP_GEO_002_GEOQUERY_VERSION", "UNKNOWN"),
        "biobase_version": os.environ.get("SOP_GEO_002_BIOBASE_VERSION", "UNKNOWN"), "http_library": "Python urllib.request stdlib",
        "xml_library": "Python xml.etree.ElementTree stdlib", "csv_library": "Python csv stdlib",
    }]
    write_tsv(outdir / "identity_summary.tsv", SUMMARY_FIELDS, summary)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        try:
            raw_args = sys.argv[1:]
            gse = raw_args[raw_args.index("--gse") + 1].strip().upper() if "--gse" in raw_args else ""
            outdir = pathlib.Path(raw_args[raw_args.index("--outdir") + 1]).resolve() if "--outdir" in raw_args else None
            if outdir is not None and outdir.is_dir():
                retained_samples = read_tsv(outdir / "sample_metadata.tsv") if (outdir / "sample_metadata.tsv").is_file() else []
                retained_counts = defaultdict(int)
                for row in retained_samples:
                    retained_counts[row.get("eligibility_state", "")] += 1
                write_tsv(
                    outdir / "identity_summary.tsv",
                    SUMMARY_FIELDS,
                    [{
                        "schema_version": SCHEMA, "identity_schema_version": SCHEMA, "gse_accession": gse,
                        "retrieval_utc": utc_now(), "approved_set_generated_utc": "", "gsm_count": len(retained_samples), "srx_count": 0,
                        "srr_count": 0, "eligible_count": retained_counts["ELIGIBLE"], "excluded_count": retained_counts["NOT_ELIGIBLE"], "review_count": retained_counts["REVIEW_REQUIRED"],
                        "confirmed_identity_count": 0, "conflict_identity_count": 0, "missing_identity_count": 0,
                        "file_facts_present_count": 0, "file_facts_absent_count": 0, "availability_unknown_count": 0,
                        "availability_conflict_count": 0, "approved_gsm_count": 0, "approved_srx_count": 0, "approved_srr_count": 0,
                        "approved_population_frozen": "FALSE", "approved_set_sha256": "", "layout_summary": "", "expected_fastq_count": "",
                        "all_geo_sra_srx_sets_equal": "FALSE", "all_sra_ena_srr_sets_equal": "FALSE", "top_level_result": "FAILURE",
                        "reason_codes": "IDENTITY_RESOLUTION_TECHNICAL_FAILURE", "failure_reason": str(error),
                        "r_runtime": os.environ.get("SOP_GEO_002_R_VERSION", "UNKNOWN"), "python_runtime": platform.python_version(),
                        "geoquery_version": os.environ.get("SOP_GEO_002_GEOQUERY_VERSION", "UNKNOWN"),
                        "biobase_version": os.environ.get("SOP_GEO_002_BIOBASE_VERSION", "UNKNOWN"),
                        "http_library": "Python urllib.request stdlib", "xml_library": "Python xml.etree.ElementTree stdlib",
                        "csv_library": "Python csv stdlib",
                    }],
                )
        except Exception:
            pass
        print(f"identity resolution failed: {error}", file=sys.stderr)
        raise SystemExit(1)
