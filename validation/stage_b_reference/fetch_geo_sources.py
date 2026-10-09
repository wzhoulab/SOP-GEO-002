#!/usr/bin/env python3
"""Capture current official GEO Family SOFT metadata for the frozen cohort."""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


EXPECTED_COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
EXPECTED_STAGE_A_MANIFEST_SHA256 = "f929ab8398b16f9564ff8aa2be4ecc3f12620b37e28c66ffcbb508ebda75c5d6"
FIELDS = [
    "selection_event_order", "selection_position", "stratum", "stratum_rank",
    "gse_accession", "stage_a_source_sha256", "stage_a_requested_url",
    "status", "requested_url", "final_url", "retrieved_utc", "compressed_bytes",
    "source_sha256", "raw_path", "attempt_count", "membership_parse_status", "error",
]


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class StartLimiter:
    def __init__(self, interval: float) -> None:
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
    def __init__(self, path: pathlib.Path) -> None:
        self.path = path
        self.lock = threading.Lock()

    def write(self, record: dict) -> None:
        with self.lock, self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
            handle.flush()


def load_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_tsv(path: pathlib.Path, rows: list[dict], fields: list[str]) -> None:
    temp = path.with_suffix(path.suffix + ".part")
    with temp.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        handle.flush()
    temp.replace(path)


def validate_external_output(path: pathlib.Path, repo_root: pathlib.Path) -> None:
    resolved = path.resolve()
    if resolved == repo_root or repo_root in resolved.parents:
        raise ValueError("Raw official source output must be outside the Git repository")
    if "/tmp/" in (str(resolved) + "/"):
        raise ValueError("/tmp is not a durable source-evidence location")


def validate_stage_a_inputs(cohort_path: pathlib.Path, stage_a_root: pathlib.Path) -> tuple[list[dict], dict[str, dict]]:
    if sha256(cohort_path) != EXPECTED_COHORT_SHA256:
        raise ValueError("Frozen Stage A cohort SHA-256 does not match Issue #29")
    manifest_path = stage_a_root / "family_soft_source_manifest.tsv"
    if sha256(manifest_path) != EXPECTED_STAGE_A_MANIFEST_SHA256:
        raise ValueError("Stage A Family SOFT source manifest identity changed")
    cohort = load_tsv(cohort_path)
    source_manifest = {row["gse_accession"]: row for row in load_tsv(manifest_path)}
    if len(cohort) != 1000 or len({row["gse_accession"] for row in cohort}) != 1000:
        raise ValueError("Frozen input must contain exactly 1,000 distinct GSE rows")
    if len(source_manifest) != 6109:
        raise ValueError("Unexpected Stage A source-manifest row count")
    for row in cohort:
        gse = row["gse_accession"]
        source = source_manifest.get(gse)
        if not source or source["status"] != "OK" or source["membership_status"] != "EXACT":
            raise ValueError("Stage A source is not a complete successful observation: " + gse)
        raw_path = stage_a_root / source["raw_path"]
        if not raw_path.is_file() or sha256(raw_path) != row["source_sha256"] or row["source_sha256"] != source["source_sha256"]:
            raise ValueError("Stage A source bytes do not match the accepted cohort row: " + gse)
        url = urllib.parse.urlsplit(source["requested_url"])
        if url.scheme != "https" or url.hostname != "ftp.ncbi.nlm.nih.gov" or gse not in url.path or not url.path.endswith("_family.soft.gz"):
            raise ValueError("Unexpected GEO source URL for " + gse)
    return cohort, source_manifest


def fetch_one(gse_row: dict, stage_a_source: dict, output: pathlib.Path, limiter: StartLimiter,
              journal: Journal, timeout: int) -> dict:
    gse = gse_row["gse_accession"]
    url = stage_a_source["requested_url"]
    raw_rel = pathlib.Path("raw_family_soft") / (gse + "_family.soft.gz")
    raw_path = output / raw_rel
    state_path = output / "record_state" / (gse + ".json")
    if raw_path.is_file() and state_path.is_file():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if state.get("status") == "OK" and state.get("source_sha256") == sha256(raw_path):
            return {**gse_row, "stage_a_source_sha256": stage_a_source["source_sha256"],
                    "stage_a_requested_url": url, **state, "raw_path": str(raw_rel),
                    "membership_parse_status": "PENDING", "error": ""}

    result = {
        "status": "SOURCE_UNAVAILABLE", "requested_url": url, "final_url": "", "retrieved_utc": "",
        "compressed_bytes": "", "source_sha256": "", "raw_path": str(raw_rel),
        "attempt_count": 0, "membership_parse_status": "PENDING", "error": "",
    }
    for attempt in range(1, 4):
        if attempt > 1:
            time.sleep(2 if attempt == 2 else 4)
        start = utc_now()
        limiter.wait()
        temp_path = raw_path.with_suffix(raw_path.suffix + ".part")
        request = urllib.request.Request(url, headers={"User-Agent": "SOP-GEO-002-Stage-B-reference/1.0"})
        status = None
        final_url = url
        error = ""
        digest = hashlib.sha256()
        byte_count = 0
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response, temp_path.open("wb") as out:
                status = response.status
                final_url = response.geturl()
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    out.write(block)
                    digest.update(block)
                    byte_count += len(block)
                out.flush()
            if status != 200:
                raise OSError("Unexpected HTTP status " + str(status))
            # Reading the gzip stream to EOF validates its CRC and detects truncation.
            with gzip.open(temp_path, "rb") as source:
                for _ in iter(lambda: source.read(1024 * 1024), b""):
                    pass
            temp_path.replace(raw_path)
            result.update(status="OK", final_url=final_url, retrieved_utc=utc_now(),
                          compressed_bytes=byte_count, source_sha256=digest.hexdigest(), attempt_count=attempt)
            error = ""
        except urllib.error.HTTPError as exc:
            status = exc.code
            final_url = exc.geturl() or url
            error = "HTTPError: " + str(exc.code)
        except Exception as exc:  # network, filesystem, or gzip-integrity fault
            error = type(exc).__name__ + ": " + str(exc)
        finally:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
        end = utc_now()
        event = {"gse_accession": gse, "attempt": attempt, "started_utc": start, "ended_utc": end,
                 "requested_url": url, "final_url": final_url, "http_status": status,
                 "compressed_bytes": byte_count, "response_sha256": digest.hexdigest() if byte_count else "",
                 "error": error}
        journal.write(event)
        if result["status"] == "OK":
            break
        terminal_http = status is not None and 400 <= status < 500 and status not in (408, 429)
        result.update(attempt_count=attempt, error=error, retrieved_utc=end, final_url=final_url)
        if terminal_http:
            result["status"] = "NOT_FOUND" if status in (404, 410) else "SOURCE_REJECTED"
            break

    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return {**gse_row, "stage_a_source_sha256": stage_a_source["source_sha256"],
            "stage_a_requested_url": url, **result, "raw_path": str(raw_rel)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cohort", type=pathlib.Path, required=True)
    parser.add_argument("--stage-a-root", type=pathlib.Path, required=True,
                        help="Stage A candidate_family_sources_... directory containing raw_family_soft/")
    parser.add_argument("--output", type=pathlib.Path, required=True,
                        help="New timestamped output directory under the durable Stage B evidence root")
    parser.add_argument("--repo-root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[2])
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--minimum-request-gap", type=float, default=0.4)
    parser.add_argument("--timeout-seconds", type=int, default=180)
    args = parser.parse_args()
    validate_external_output(args.output, args.repo_root.resolve())
    if not 1 <= args.workers <= 4:
        raise ValueError("workers must be between 1 and 4")
    cohort, source_manifest = validate_stage_a_inputs(args.cohort, args.stage_a_root)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "raw_family_soft").mkdir(exist_ok=True)
    (args.output / "record_state").mkdir(exist_ok=True)
    limiter = StartLimiter(args.minimum_request_gap)
    journal = Journal(args.output / "request_journal.jsonl")
    output_rows: dict[str, dict] = {}
    errors: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(fetch_one, row, source_manifest[row["gse_accession"]], args.output,
                               limiter, journal, args.timeout_seconds): row for row in cohort}
        for index, future in enumerate(concurrent.futures.as_completed(pending), 1):
            row = pending[future]
            try:
                result = future.result()
            except Exception as exc:
                result = {**row, "stage_a_source_sha256": row["source_sha256"],
                          "stage_a_requested_url": source_manifest[row["gse_accession"]]["requested_url"],
                          "status": "CAPTURE_ERROR", "error": type(exc).__name__ + ": " + str(exc)}
            output_rows[row["gse_accession"]] = result
            if result.get("status") != "OK":
                errors.append(row["gse_accession"] + ":" + str(result.get("status")))
            if index % 25 == 0 or index == len(cohort):
                ordered = [output_rows[gse["gse_accession"]] for gse in cohort if gse["gse_accession"] in output_rows]
                write_tsv(args.output / "source_manifest.tsv", ordered, FIELDS)
                print(json.dumps({"completed": index, "expected": len(cohort), "errors": len(errors)}, sort_keys=True), flush=True)
    ordered = [output_rows[row["gse_accession"]] for row in cohort]
    write_tsv(args.output / "source_manifest.tsv", ordered, FIELDS)
    summary = {"cohort_sha256": sha256(args.cohort), "stage_a_source_manifest_sha256": EXPECTED_STAGE_A_MANIFEST_SHA256,
               "gse_expected": len(cohort), "gse_status_counts": {}, "finished_utc": utc_now(),
               "source_manifest_sha256": sha256(args.output / "source_manifest.tsv"),
               "request_journal_sha256": sha256(args.output / "request_journal.jsonl")}
    for row in ordered:
        summary["gse_status_counts"][row.get("status", "MISSING")] = summary["gse_status_counts"].get(row.get("status", "MISSING"), 0) + 1
    (args.output / "capture_summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True), flush=True)
    return 0 if not errors and summary["gse_status_counts"].get("OK") == len(cohort) else 2


if __name__ == "__main__":
    raise SystemExit(main())
