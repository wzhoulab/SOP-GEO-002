#!/usr/bin/env python3
"""Fetch exact NCBI SRA experiment XML packages for prequalified SRX edges.

No sequence/read payload is requested. Full XML responses are retained as source
bytes; only exact EXPERIMENT library and platform fields are emitted as facts.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import http.client
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter


EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
SRX_RE = re.compile(r"^SRX\d+$", re.I)
BATCH_SIZE = 100
MIN_DELAY_SECONDS = 0.4
MAX_ATTEMPTS = 4
FACT_FIELDS = ["srx_accession", "field_path", "value", "response_sha256", "response_path",
               "retrieved_utc", "batch_id"]


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def post_form(endpoint: str, params: dict[str, str], timeout: int = 120) -> tuple[int | None, bytes, str, str]:
    body = urllib.parse.urlencode(params).encode("ascii")
    request = urllib.request.Request(endpoint, data=body, headers={
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": "SOP-GEO-002-Stage-30-AI-reference/1.0",
        "Accept": "application/xml, application/json, */*",
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            try:
                return response.status, response.read(), body.decode("ascii"), ""
            except http.client.IncompleteRead as exc:
                return None, bytes(exc.partial), body.decode("ascii"), f"IncompleteRead: {exc}"
    except urllib.error.HTTPError as exc:
        try:
            response_body = exc.read()
            detail = ""
        except http.client.IncompleteRead as incomplete:
            response_body = bytes(incomplete.partial)
            detail = f"IncompleteRead on HTTP {exc.code}: {incomplete}"
        return exc.code, response_body, body.decode("ascii"), detail
    except (urllib.error.URLError, TimeoutError, http.client.HTTPException, OSError) as exc:
        partial = bytes(getattr(exc, "partial", b""))
        return None, partial, body.decode("ascii"), f"{type(exc).__name__}: {exc}"


def save_gzip(path: pathlib.Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0, compresslevel=9) as gz:
            gz.write(data)


def experiment_packages(xml_bytes: bytes) -> tuple[dict[str, list[ET.Element]], str]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return {}, "XML_PARSE_ERROR"
    packages: dict[str, list[ET.Element]] = {}
    for experiment in root.findall(".//EXPERIMENT"):
        accession = experiment.get("accession", "").upper()
        if accession:
            packages.setdefault(accession, []).append(experiment)
    return packages, "XML_OK"


def _text(parent: ET.Element | None, path: str) -> list[tuple[str, str]]:
    if parent is None:
        return []
    nodes = parent.findall(path)
    return [(path, "".join(node.itertext()).strip()) for node in nodes]


def exact_experiment_facts(experiment: ET.Element) -> list[tuple[str, str]]:
    facts: list[tuple[str, str]] = []
    facts.append(("EXPERIMENT/@accession", experiment.get("accession", "")))
    facts.extend(_text(experiment, "TITLE"))
    design = experiment.find("DESIGN")
    facts.extend(("DESIGN/DESIGN_DESCRIPTION", "".join(node.itertext()).strip())
                 for node in (design.findall("DESIGN_DESCRIPTION") if design is not None else []))
    descriptor = design.find("LIBRARY_DESCRIPTOR") if design is not None else None
    for field in ("LIBRARY_NAME", "LIBRARY_STRATEGY", "LIBRARY_SOURCE", "LIBRARY_SELECTION",
                  "LIBRARY_CONSTRUCTION_PROTOCOL"):
        facts.extend((f"DESIGN/LIBRARY_DESCRIPTOR/{field}", "".join(node.itertext()).strip())
                     for node in (descriptor.findall(field) if descriptor is not None else []))
    if descriptor is not None:
        for node in descriptor.findall("LIBRARY_LAYOUT"):
            children = [child.tag for child in list(node)]
            facts.append(("DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_LAYOUT", ";".join(children)))
    platform = experiment.find("PLATFORM")
    if platform is not None:
        children = list(platform)
        if children:
            instrument_element = children[0]
            facts.append((f"PLATFORM/{instrument_element.tag}/INSTRUMENT_MODEL", ""))
            model_nodes = instrument_element.findall("INSTRUMENT_MODEL")
            if model_nodes:
                facts[-1] = (f"PLATFORM/{instrument_element.tag}/INSTRUMENT_MODEL",
                             "".join(model_nodes[0].itertext()).strip())
    return facts


class Journal:
    def __init__(self, root: pathlib.Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.requests_path = root / "request_journal.jsonl"
        self.facts_path = root / "experiment_facts.tsv"
        self.fact_seen: set[str] = set()
        self.attempt_counts: Counter[str] = Counter()
        if self.facts_path.exists():
            for row in read_tsv(self.facts_path):
                self.fact_seen.add(row["srx_accession"].upper())
        if self.requests_path.exists():
            with self.requests_path.open(encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        self.attempt_counts[json.loads(line)["request_id"]] += 1
        self.fact_handle = self.facts_path.open("a", newline="", encoding="utf-8")
        self.fact_writer = csv.DictWriter(self.fact_handle, fieldnames=FACT_FIELDS, delimiter="\t", lineterminator="\n")
        if self.facts_path.stat().st_size == 0:
            self.fact_writer.writeheader()
            self.fact_handle.flush()

    def record_request(self, row: dict) -> None:
        with self.requests_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
            handle.flush()

    def next_attempt_number(self, request_id: str) -> int:
        self.attempt_counts[request_id] += 1
        return self.attempt_counts[request_id]

    def record_facts(self, accession: str, experiment: ET.Element, response_sha: str,
                     response_path: str, retrieved_utc: str, batch_id: str) -> None:
        for field_path, value in exact_experiment_facts(experiment):
            self.fact_writer.writerow({"srx_accession": accession, "field_path": field_path,
                "value": value, "response_sha256": response_sha, "response_path": response_path,
                "retrieved_utc": retrieved_utc, "batch_id": batch_id})
        self.fact_handle.flush()
        self.fact_seen.add(accession)

    def close(self) -> None:
        self.fact_handle.close()


def fetch_and_log(endpoint: str, params: dict[str, str], out_dir: pathlib.Path,
                  journal: Journal, request_id: str, requested: list[str], source_kind: str,
                  batch_id: str) -> tuple[int | None, bytes, str, str, str]:
    body_bytes = urllib.parse.urlencode(params).encode("ascii")
    final = (None, b"", "", "", "")
    for attempt in range(1, MAX_ATTEMPTS + 1):
        if request_id != "first":
            time.sleep(MIN_DELAY_SECONDS * attempt)
        started = utc_now()
        status, body, _, error_detail = post_form(endpoint, params)
        completed = utc_now()
        response_sha = sha256(body)
        parsed_state = "NOT_XML"
        packages: dict[str, list[ET.Element]] = {}
        if source_kind == "efetch":
            packages, parsed_state = experiment_packages(body)
        suffix = "xml" if source_kind == "efetch" else "json"
        attempt_number = journal.next_attempt_number(request_id)
        relative = pathlib.Path(source_kind) / f"{request_id}_attempt_{attempt_number:02d}.{suffix}.gz"
        save_gzip(out_dir / relative, body)
        journal.record_request({
            "request_id": request_id,
            "request_attempt_number": attempt_number,
            "retry_index": attempt,
            "request_kind": source_kind,
            "endpoint": endpoint,
            "retrieved_started_utc": started,
            "retrieved_completed_utc": completed,
            "requested_accessions": requested,
            "request_parameters": params,
            "request_body_sha256": sha256(body_bytes),
            "http_status": status,
            "response_status": "HTTP_OK" if status is not None and 200 <= status < 300 else "HTTP_ERROR_OR_TRANSPORT_ERROR",
            "response_sha256": response_sha,
            "response_bytes": len(body),
            "response_path": relative.as_posix(),
            "parse_state": parsed_state,
            "transport_error": error_detail,
            "experiment_accessions": {k: len(v) for k, v in sorted(packages.items())},
        })
        final = (status, body, response_sha, relative.as_posix(), parsed_state)
        if status is not None and 200 <= status < 300 and (source_kind != "efetch" or parsed_state == "XML_OK"):
            return final
        # Retry only transient HTTP/transport/parse failures; each exact request is logged.
        if status is not None and status not in {408, 425, 429, 500, 502, 503, 504}:
            break
    return final


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--relations", type=pathlib.Path, required=True)
    parser.add_argument("--output-root", type=pathlib.Path, required=True)
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    args = parser.parse_args()
    if not 1 <= args.batch_size <= BATCH_SIZE:
        raise SystemExit("batch size must be between 1 and 100")

    relations = read_tsv(args.relations)
    accessions = sorted({r["srx_accession"].upper() for r in relations})
    if any(not SRX_RE.fullmatch(a) for a in accessions):
        raise SystemExit("non-SRX accession present in query edge list")
    args.output_root.mkdir(parents=True, exist_ok=True)
    journal = Journal(args.output_root)
    successful = set(journal.fact_seen)
    batches = [accessions[i:i + args.batch_size] for i in range(0, len(accessions), args.batch_size)]
    counters = Counter()

    try:
        for batch_number, batch in enumerate(batches, 1):
            outstanding = [a for a in batch if a not in successful]
            if not outstanding:
                counters["resumed_batch_skipped"] += 1
                continue
            batch_id = f"efetch_batch_{batch_number:05d}"
            params = {"db": "sra", "id": ",".join(outstanding), "rettype": "full", "retmode": "xml"}
            status, body, response_sha, response_path, parse_state = fetch_and_log(
                EFETCH, params, args.output_root, journal, batch_id, outstanding, "efetch", batch_id)
            packages, parse_state = experiment_packages(body)
            unexpected = sorted(set(packages) - set(outstanding))
            exact = {a: packages.get(a, []) for a in outstanding}
            exact_ok = (status is not None and 200 <= status < 300 and parse_state == "XML_OK"
                        and not unexpected and all(len(v) == 1 for v in exact.values()))
            if exact_ok:
                for accession, records in exact.items():
                    journal.record_facts(accession, records[0], response_sha, response_path, utc_now(), batch_id)
                    successful.add(accession)
                    counters["exact_batch_experiments"] += 1
            else:
                counters["batch_identity_or_fetch_mismatch"] += 1
                # A batch mismatch is not repaired by response order. Perform one exact
                # accession request for each missing/ambiguous member to isolate status.
                for accession, records in exact.items():
                    if len(records) == 1:
                        journal.record_facts(accession, records[0], response_sha, response_path, utc_now(), batch_id)
                        successful.add(accession)
                        counters["exact_from_mixed_batch"] += 1
                        continue
                    one_id = f"efetch_exact_{accession}"
                    one_params = {"db": "sra", "id": accession, "rettype": "full", "retmode": "xml"}
                    one_status, one_body, one_sha, one_path, one_state = fetch_and_log(
                        EFETCH, one_params, args.output_root, journal, one_id, [accession], "efetch", one_id)
                    one_packages, _ = experiment_packages(one_body)
                    one_records = one_packages.get(accession, [])
                    if one_status is not None and 200 <= one_status < 300 and len(one_records) == 1:
                        journal.record_facts(accession, one_records[0], one_sha, one_path, utc_now(), one_id)
                        successful.add(accession)
                        counters["exact_single_accession_experiments"] += 1
                        continue
                    # Frozen exact-query fallback: one accession field term, one UID,
                    # then an EFetch whose XML must repeat the exact SRX accession.
                    term = f"{accession}[Accession]"
                    esearch_id = f"esearch_exact_{accession}"
                    es_status, es_body, _, _, _ = fetch_and_log(
                        ESEARCH, {"db": "sra", "term": term, "retmode": "json"},
                        args.output_root, journal, esearch_id, [accession], "esearch", esearch_id)
                    uid = ""
                    es_state = "ESEARCH_INVALID"
                    if es_status is not None and 200 <= es_status < 300:
                        try:
                            result = json.loads(es_body).get("esearchresult", {})
                            translation = re.sub(r"\s+", " ", result.get("querytranslation", "")).strip()
                            uid_list = result.get("idlist", [])
                            if (result.get("count") == "1" and len(uid_list) == 1
                                    and accession.casefold() in translation.casefold()
                                    and "accession" in translation.casefold()):
                                uid, es_state = uid_list[0], "EXACT_ONE_UID"
                        except (json.JSONDecodeError, AttributeError, TypeError):
                            pass
                    counters[es_state] += 1
                    if uid:
                        uid_id = f"efetch_uid_{accession}"
                        uid_status, uid_body, uid_sha, uid_path, _ = fetch_and_log(
                            EFETCH, {"db": "sra", "id": uid, "rettype": "full", "retmode": "xml"},
                            args.output_root, journal, uid_id, [accession], "efetch", uid_id)
                        uid_packages, _ = experiment_packages(uid_body)
                        uid_records = uid_packages.get(accession, [])
                        if uid_status is not None and 200 <= uid_status < 300 and len(uid_records) == 1:
                            journal.record_facts(accession, uid_records[0], uid_sha, uid_path, utc_now(), uid_id)
                            successful.add(accession)
                            counters["exact_uid_fallback_experiments"] += 1
                        else:
                            counters["unresolved_uid_fallback"] += 1
                    else:
                        counters["unresolved_exact_query"] += 1
            counters["requested_accessions"] += len(outstanding)
    finally:
        journal.close()

    summary = {
        "generated_utc": utc_now(),
        "relations_file": str(args.relations),
        "relations_file_sha256": sha256_file(args.relations),
        "relation_observation_count": len(relations),
        "unique_srx_accessions": len(accessions),
        "batch_size": args.batch_size,
        "minimum_inter_request_delay_seconds": MIN_DELAY_SECONDS,
        "max_attempts_per_exact_request": MAX_ATTEMPTS,
        "sra_xml_experiments_with_facts": len(successful),
        "sra_xml_experiments_unresolved": len(set(accessions) - successful),
        "counters": dict(sorted(counters.items())),
        "request_journal_sha256": sha256_file(args.output_root / "request_journal.jsonl"),
        "experiment_facts_sha256": sha256_file(args.output_root / "experiment_facts.tsv"),
    }
    (args.output_root / "capture_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
