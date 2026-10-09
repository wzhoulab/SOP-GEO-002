#!/usr/bin/env python3
"""Capture exact NCBI SRA accession lookups and ENA metadata for GEO-linked SRXs."""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import datetime as dt
import hashlib
import io
import json
import pathlib
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


EXPECTED_COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
NCBI = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
ENA = "https://www.ebi.ac.uk/ena/portal/api/search"
EXPERIMENT_RE = re.compile(r"^(SRX|ERX|DRX)\d+$", re.I)
RUN_RE = re.compile(r"^(SRR|ERR|DRR)\d+$", re.I)
ARCHIVE_RE = re.compile(r"\b(SRX|ERX|DRX|SRR|ERR|DRR)\d+\b", re.I)
ENA_FIELDS = ["experiment_accession", "run_accession", "experiment_title", "description",
              "library_strategy", "library_source", "library_selection", "library_name",
              "library_layout", "library_construction_protocol", "instrument_platform",
              "instrument_model", "scientific_name", "tax_id"]
ACCESSION_FIELDS = ["accession", "ncbi_batch_id", "ncbi_status", "ncbi_term_count",
                    "ncbi_result_count", "ncbi_uid_count", "ncbi_response_sha256",
                    "ncbi_raw_path", "ena_batch_id", "ena_status", "ena_run_count",
                    "ena_response_sha256", "ena_raw_path"]
ENA_ROW_FIELDS = ["batch_id", "source_row_number", "source_response_sha256",
                  "exact_experiment_in_batch", *ENA_FIELDS]
REQUEST_FIELDS = ["batch_id", "source_system", "request_url", "retrieved_utc", "http_status",
                  "source_status", "response_bytes", "response_sha256", "raw_path", "error"]


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_tsv(path: pathlib.Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def check_output(path: pathlib.Path, repo_root: pathlib.Path) -> None:
    resolved = path.resolve()
    if resolved == repo_root or repo_root in resolved.parents:
        raise ValueError("Large official-source evidence must be outside the Git repository")
    if "/tmp/" in (str(resolved) + "/"):
        raise ValueError("/tmp is not a durable evidence location")
    if resolved.exists() and any(resolved.iterdir()):
        raise ValueError("Output must be a new timestamped evidence directory; prior bytes are never overwritten")


class StartLimiter:
    def __init__(self, interval: float):
        self.interval = interval
        self.lock = threading.Lock()
        self.next_start = 0.0

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            delay = max(0.0, self.next_start - now)
            self.next_start = max(now, self.next_start) + self.interval
        if delay:
            time.sleep(delay)


class Journal:
    def __init__(self, path: pathlib.Path):
        self.path = path
        self.lock = threading.Lock()

    def add(self, row: dict) -> None:
        with self.lock, self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
            handle.flush()


def request(url: str, system: str, batch_id: str, limiter: StartLimiter,
            journal: Journal, timeout: int) -> tuple[bytes | None, dict]:
    latest = {"batch_id": batch_id, "source_system": system, "request_url": url,
              "retrieved_utc": "", "http_status": "", "response_bytes": "",
              "response_sha256": "", "raw_path": "", "source_status": "TEMPORARY_UNAVAILABLE", "error": ""}
    for attempt in range(1, 4):
        if attempt > 1:
            time.sleep(2 if attempt == 2 else 4)
        started = utc_now()
        limiter.wait()
        status = None
        body = None
        error = ""
        req = urllib.request.Request(url, headers={"User-Agent": "SOP-GEO-002-Stage-B-reference/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                status = response.status
                body = response.read()
                if status != 200:
                    error = "Unexpected HTTP status " + str(status)
        except urllib.error.HTTPError as exc:
            status = exc.code
            error = "HTTPError: " + str(exc.code)
        except Exception as exc:
            error = type(exc).__name__ + ": " + str(exc)
        ended = utc_now()
        digest = sha_bytes(body) if body is not None else ""
        journal.add({"batch_id": batch_id, "source_system": system, "attempt": attempt,
                     "started_utc": started, "ended_utc": ended, "request_url": url,
                     "http_status": status if status is not None else "",
                     "response_bytes": len(body) if body is not None else "",
                     "response_sha256": digest, "error": error})
        latest.update(retrieved_utc=ended, http_status=status if status is not None else "",
                      response_bytes=len(body) if body is not None else "", response_sha256=digest, error=error)
        if body is not None and status == 200:
            latest["source_status"] = "HTTP_OK"
            return body, latest
        terminal = status is not None and 400 <= status < 500 and status not in (408, 429)
        if terminal:
            latest["source_status"] = "SOURCE_REJECTED"
            break
    return None, latest


def exact_accessions_from_geo(rows: list[dict[str, str]]) -> tuple[list[str], list[dict], list[dict]]:
    accessions: set[str] = set()
    admitted: list[dict] = []
    not_queried: list[dict] = []
    for row in rows:
        if row.get("snapshot_id") != "STAGE_B_CURRENT" or row.get("relationship_scope") != "SAMPLE_RELATION_CANDIDATE":
            continue
        value = row.get("value", "")
        prefix = re.match(r"^\s*(SRA|ENA)\s*:\s*(.*)$", value, re.I)
        accession = row.get("archive_accession", "").upper()
        if not prefix or not accession or accession not in prefix.group(2).upper():
            continue
        out = {"gse_accession": row.get("gse_accession", ""), "gsm_accession": row.get("gsm_accession", ""),
               "archive_accession": accession, "geo_relation_source": prefix.group(1).upper(),
               "geo_relation_value": value, "geo_source_sha256": row.get("source_sha256", ""),
               "geo_source_path": row.get("source_path", ""), "geo_source_line": row.get("line_number", ""),
               "geo_evidence_id": row.get("evidence_id", ""), "geo_snapshot_id": row.get("snapshot_id", "")}
        if EXPERIMENT_RE.fullmatch(accession):
            admitted.append(out)
            accessions.add(accession)
        elif RUN_RE.fullmatch(accession):
            not_queried.append({**out, "not_queried_reason": "DIRECT_RUN_RELATION_NOT_PRESENT_IN_FROZEN_COHORT; retained without inferred experiment parent"})
        else:
            not_queried.append({**out, "not_queried_reason": "ACCESSION_FAMILY_OUTSIDE_FROZEN_SRX_EXPERIMENT_QUERY"})
    admitted.sort(key=lambda r: (r["gse_accession"], r["gsm_accession"], r["archive_accession"], r["geo_source_line"], r["geo_evidence_id"]))
    not_queried.sort(key=lambda r: (r["gse_accession"], r["gsm_accession"], r["archive_accession"], r["geo_source_line"]))
    return sorted(accessions), admitted, not_queried


def chunks(values: list[str], size: int) -> list[list[str]]:
    return [values[i:i + size] for i in range(0, len(values), size)]


def sra_query_url(accessions: list[str]) -> str:
    term = " OR ".join(f"({accession}[Accession])" for accession in accessions)
    params = {"db": "sra", "term": term, "retmode": "json", "retmax": "1000"}
    return NCBI + "?" + urllib.parse.urlencode(params)


def ena_query_url(accessions: list[str]) -> str:
    query = " OR ".join(f'experiment_accession="{accession}"' for accession in accessions)
    params = {"result": "read_run", "query": query, "fields": ",".join(ENA_FIELDS),
              "format": "tsv", "limit": "0"}
    return ENA + "?" + urllib.parse.urlencode(params)


def parse_sra_search(data: bytes, accessions: list[str]) -> tuple[dict, list[str]]:
    payload = json.loads(data.decode("utf-8"))
    result = payload.get("esearchresult")
    if not isinstance(result, dict) or payload.get("error") or result.get("error"):
        raise ValueError("NCBI SRA ESearch response is invalid or reports an API error")
    count = int(result.get("count", -1))
    ids = result.get("idlist")
    if count < 0 or not isinstance(ids, list) or any(not str(x).isdigit() for x in ids):
        raise ValueError("NCBI ESearch count or UID list is invalid")
    stack = result.get("translationstack")
    if not isinstance(stack, list):
        raise ValueError("NCBI ESearch lacks translationstack for exact accession review")
    term_counts: dict[str, list[int]] = {acc: [] for acc in accessions}
    for item in stack:
        if not isinstance(item, dict) or str(item.get("field", "")).casefold() != "accession":
            continue
        term = str(item.get("term", ""))
        match = re.fullmatch(r"\(?\s*((?:SRX|ERX|DRX)\d+)\s*\[Accession\]\s*\)?", term, re.I)
        if match and match.group(1).upper() in term_counts:
            term_counts[match.group(1).upper()].append(int(item.get("count", -1)))
    states = {}
    total_term_count = 0
    for accession in accessions:
        counts = term_counts[accession]
        if len(counts) != 1 or counts[0] < 0:
            states[accession] = {"status": "INCOMPLETE_QUERY_TRANSLATION", "term_count": ""}
        else:
            total_term_count += counts[0]
            states[accession] = {"status": "QUERY_OK_EXACT_ACCESSION_PRESENT" if counts[0] == 1 else
                                 "QUERY_OK_EXACT_ACCESSION_ABSENT" if counts[0] == 0 else "MULTIPLE_ACCESSION_UIDS",
                                 "term_count": counts[0]}
    batch_consistent = count == len(ids) == total_term_count
    if not batch_consistent:
        for accession in accessions:
            states[accession] = {"status": "BATCH_COUNT_UID_OR_TERM_MISMATCH", "term_count": states[accession]["term_count"]}
    return {"count": count, "uid_count": len(ids), "query_translation": result.get("querytranslation", ""),
            "states": states, "batch_consistent": batch_consistent}, [str(x) for x in ids]


def parse_ena(data: bytes, accessions: list[str], batch_id: str, response_sha: str) -> tuple[list[dict], dict[str, dict]]:
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text), delimiter="\t")
    if reader.fieldnames is None:
        raise ValueError("ENA response lacks a TSV header")
    missing = set(ENA_FIELDS) - set(reader.fieldnames)
    if missing:
        raise ValueError("ENA response lacks requested fields: " + ",".join(sorted(missing)))
    forbidden = [name for name in reader.fieldnames if re.search(r"fastq|ftp|file|bytes|size|spots|bases|submitted", name, re.I)]
    if forbidden:
        raise ValueError("ENA response includes out-of-scope file/data-volume fields: " + ",".join(forbidden))
    requested = set(accessions)
    per_accession: dict[str, dict] = {acc: {"rows": [], "bad_rows": []} for acc in accessions}
    output_rows = []
    for line_number, row in enumerate(reader, 2):
        experiment = (row.get("experiment_accession") or "").strip().upper()
        run = (row.get("run_accession") or "").strip().upper()
        exact = experiment in requested
        rec = {"batch_id": batch_id, "source_row_number": line_number,
               "source_response_sha256": response_sha, "exact_experiment_in_batch": str(exact).lower()}
        rec.update({field: (row.get(field) or "").strip() for field in ENA_FIELDS})
        output_rows.append(rec)
        if exact:
            if RUN_RE.fullmatch(run):
                per_accession[experiment]["rows"].append(rec)
            else:
                per_accession[experiment]["bad_rows"].append(rec)
    per_status = {}
    for accession, value in per_accession.items():
        rows = value["rows"]
        bad = value["bad_rows"]
        if bad:
            status = "EXACT_EXPERIMENT_INVALID_RUN_ACCESSION"
        elif rows:
            status = "EXACT_EXPERIMENT_RUN_ROWS_PRESENT"
        else:
            status = "QUERY_OK_NO_EXACT_RUN_ROWS"
        per_status[accession] = {"status": status, "run_count": len({r["run_accession"] for r in rows})}
    return output_rows, per_status


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cohort", type=pathlib.Path, required=True)
    parser.add_argument("--geo-relations", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    parser.add_argument("--repo-root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[2])
    parser.add_argument("--batch-size", type=int, default=40)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--minimum-request-gap", type=float, default=0.4)
    parser.add_argument("--timeout-seconds", type=int, default=180)
    args = parser.parse_args()
    if sha_file(args.cohort) != EXPECTED_COHORT_SHA256:
        raise ValueError("Frozen Stage A cohort identity mismatch")
    check_output(args.output, args.repo_root.resolve())
    if not 1 <= args.batch_size <= 40:
        raise ValueError("batch-size must be between 1 and 40 under the frozen query plan")
    if not 1 <= args.workers <= 4:
        raise ValueError("workers must be between 1 and 4 under the frozen query plan")
    relations = read_tsv(args.geo_relations)
    accessions, admitted_edges, not_queried = exact_accessions_from_geo(relations)
    if not accessions:
        raise ValueError("No exact GEO Sample SRX/ERX/DRX relation accessions were found")
    args.output.mkdir(parents=True, exist_ok=False)
    for folder in ("ncbi_sra_esearch", "ena_read_run"):
        (args.output / folder).mkdir()
    journal = Journal(args.output / "request_journal.jsonl")
    ncbi_limit = StartLimiter(args.minimum_request_gap)
    ena_limit = StartLimiter(args.minimum_request_gap)
    accession_batches = chunks(accessions, args.batch_size)
    tasks = []
    for i, batch in enumerate(accession_batches, 1):
        batch_id = f"B{i:05d}"
        tasks.append(("NCBI_SRA_ESEARCH", batch_id, batch))
        tasks.append(("ENA_READ_RUN", batch_id, batch))
    request_rows = []
    accession_source: dict[str, dict] = {acc: {"accession": acc} for acc in accessions}
    ena_rows: list[dict] = []
    failures = []

    def execute(task):
        source, batch_id, batch = task
        if source == "NCBI_SRA_ESEARCH":
            url = sra_query_url(batch)
            body, observation = request(url, source, batch_id, ncbi_limit, journal, args.timeout_seconds)
            if body is None:
                return source, batch_id, batch, observation, None, None
            path = args.output / "ncbi_sra_esearch" / (batch_id + ".json")
            path.write_bytes(body)
            observation["raw_path"] = str(path.relative_to(args.output))
            try:
                parsed, uids = parse_sra_search(body, batch)
                return source, batch_id, batch, observation, parsed, {"uids": uids}
            except Exception as exc:
                observation["source_status"] = "INVALID_RESPONSE"
                observation["error"] = type(exc).__name__ + ": " + str(exc)
                return source, batch_id, batch, observation, None, None
        url = ena_query_url(batch)
        body, observation = request(url, source, batch_id, ena_limit, journal, args.timeout_seconds)
        if body is None:
            return source, batch_id, batch, observation, None, None
        path = args.output / "ena_read_run" / (batch_id + ".tsv")
        path.write_bytes(body)
        observation["raw_path"] = str(path.relative_to(args.output))
        try:
            parsed_rows, statuses = parse_ena(body, batch, batch_id, observation["response_sha256"])
            return source, batch_id, batch, observation, statuses, parsed_rows
        except Exception as exc:
            observation["source_status"] = "INVALID_RESPONSE"
            observation["error"] = type(exc).__name__ + ": " + str(exc)
            return source, batch_id, batch, observation, None, None

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(execute, task) for task in tasks]
        for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
            source, batch_id, batch, observation, parsed, extra = future.result()
            if source == "NCBI_SRA_ESEARCH":
                if parsed is None:
                    for acc in batch:
                        accession_source[acc].update(ncbi_batch_id=batch_id, ncbi_status=observation["source_status"],
                                                     ncbi_response_sha256=observation.get("response_sha256", ""),
                                                     ncbi_raw_path=observation.get("raw_path", ""), ncbi_term_count="",
                                                     ncbi_result_count="", ncbi_uid_count="")
                    failures.append(source + ":" + batch_id)
                else:
                    for acc in batch:
                        state = parsed["states"][acc]
                        if state["status"] not in {"QUERY_OK_EXACT_ACCESSION_PRESENT", "QUERY_OK_EXACT_ACCESSION_ABSENT"}:
                            failures.append(source + ":" + batch_id + ":" + acc)
                        accession_source[acc].update(ncbi_batch_id=batch_id, ncbi_status=state["status"],
                                                     ncbi_term_count=state["term_count"], ncbi_result_count=parsed["count"],
                                                     ncbi_uid_count=parsed["uid_count"],
                                                     ncbi_response_sha256=observation.get("response_sha256", ""),
                                                     ncbi_raw_path=observation.get("raw_path", ""))
                observation["source_status"] = observation["source_status"] if parsed is None else "QUERY_OK"
            else:
                if parsed is None:
                    for acc in batch:
                        accession_source[acc].update(ena_batch_id=batch_id, ena_status=observation["source_status"],
                                                     ena_run_count="", ena_response_sha256=observation.get("response_sha256", ""),
                                                     ena_raw_path=observation.get("raw_path", ""))
                    failures.append(source + ":" + batch_id)
                else:
                    ena_rows.extend(extra)
                    for acc in batch:
                        state = parsed[acc]
                        accession_source[acc].update(ena_batch_id=batch_id, ena_status=state["status"],
                                                     ena_run_count=state["run_count"],
                                                     ena_response_sha256=observation.get("response_sha256", ""),
                                                     ena_raw_path=observation.get("raw_path", ""))
                        if state["status"] == "EXACT_EXPERIMENT_INVALID_RUN_ACCESSION":
                            failures.append(source + ":" + batch_id + ":" + acc)
                observation["source_status"] = observation["source_status"] if parsed is None else "QUERY_OK"
            request_rows.append(observation)
            if index % 50 == 0 or index == len(tasks):
                write_tsv(args.output / "request_manifest.tsv", request_rows, REQUEST_FIELDS)
                print(json.dumps({"query_batches_completed": index, "expected": len(tasks),
                                  "accession_count": len(accessions), "failures": len(failures)}, sort_keys=True), flush=True)

    request_rows.sort(key=lambda r: (r.get("batch_id", ""), r.get("source_system", "")))
    write_tsv(args.output / "request_manifest.tsv", request_rows, REQUEST_FIELDS)
    source_rows = [accession_source[a] for a in accessions]
    write_tsv(args.output / "accession_source_observations.tsv", source_rows, ACCESSION_FIELDS)
    ena_rows.sort(key=lambda r: (r.get("experiment_accession", ""), r.get("run_accession", ""), r.get("batch_id", ""), int(r.get("source_row_number", 0))))
    write_tsv(args.output / "ena_run_metadata.tsv", ena_rows, ENA_ROW_FIELDS)
    geo_fields = list(admitted_edges[0]) if admitted_edges else []
    write_tsv(args.output / "geo_qualified_relation_observations.tsv", admitted_edges, geo_fields)
    not_queried_fields = list(not_queried[0]) if not_queried else ["gse_accession", "gsm_accession", "archive_accession", "not_queried_reason"]
    write_tsv(args.output / "geo_relation_candidates_not_queried.tsv", not_queried, not_queried_fields)
    status_counts = {}
    for row in source_rows:
        for col in ("ncbi_status", "ena_status"):
            key = col + ":" + str(row.get(col, "MISSING"))
            status_counts[key] = status_counts.get(key, 0) + 1
    summary = {"generated_utc": utc_now(), "cohort_sha256": EXPECTED_COHORT_SHA256,
               "geo_relation_observations_sha256": sha_file(args.geo_relations),
               "exact_gsm_srx_relation_observations": len(admitted_edges),
               "distinct_geo_linked_experiment_accessions": len(accessions),
               "distinct_ena_run_rows": len({(r["experiment_accession"], r["run_accession"]) for r in ena_rows}),
               "ena_run_response_rows": len(ena_rows), "not_queried_archive_relation_observations": len(not_queried),
               "source_status_counts": status_counts, "failed_or_invalid_batch_items": failures,
               "request_manifest_sha256": sha_file(args.output / "request_manifest.tsv"),
               "request_journal_sha256": sha_file(args.output / "request_journal.jsonl"),
               "accession_source_observations_sha256": sha_file(args.output / "accession_source_observations.tsv"),
               "ena_run_metadata_sha256": sha_file(args.output / "ena_run_metadata.tsv"),
               "geo_qualified_relation_observations_sha256": sha_file(args.output / "geo_qualified_relation_observations.tsv"),
               "geo_relation_candidates_not_queried_sha256": sha_file(args.output / "geo_relation_candidates_not_queried.tsv")}
    (args.output / "capture_summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True, indent=2), flush=True)
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
