#!/usr/bin/env python3
"""Fetch ENA read_run metadata for exact SRX experiments (Stage #30 supplements).

Queries the ENA portal in batches of up to 100 exact experiment accessions,
retains raw TSV responses and emits run rows in the same column shape as the
original-cohort ENA file.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import http.client
import json
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

csv.field_size_limit(10**9)

ENA = "https://www.ebi.ac.uk/ena/portal/api/search"
BATCH_SIZE = 50
MIN_DELAY_SECONDS = 0.5
MAX_ATTEMPTS = 4
FIELDS = [
    "experiment_accession", "run_accession", "experiment_title", "description",
    "library_strategy", "library_source", "library_selection", "library_name",
    "library_layout", "library_construction_protocol", "instrument_platform",
    "instrument_model", "scientific_name", "tax_id",
]
OUT_COLUMNS = ["batch_id", "source_row_number", "source_response_sha256", "source_raw_path",
               "exact_experiment_in_batch", "experiment_accession", "run_accession",
               "experiment_title", "description", "library_strategy", "library_source",
               "library_selection", "library_name", "library_layout",
               "library_construction_protocol", "instrument_platform", "instrument_model",
               "scientific_name", "tax_id"]


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch(url: str) -> tuple[int | None, bytes, str]:
    request = urllib.request.Request(url, headers={
        "User-Agent": "SOP-GEO-002-Stage-30-AI-reference/1.0",
        "Accept": "text/plain, */*",
    })
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.status, response.read(), ""
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), str(exc)
    except (urllib.error.URLError, TimeoutError, http.client.HTTPException, OSError) as exc:
        return None, b"", str(exc)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--relations", required=True, help="TSV with srx_accession column (or any TSV containing SRX tokens)")
    ap.add_argument("--output-root", required=True)
    ap.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    args = ap.parse_args()

    out = pathlib.Path(args.output_root)
    out.mkdir(parents=True, exist_ok=True)
    raw_dir = out / "ena_query"
    raw_dir.mkdir(exist_ok=True)

    accessions = []
    with open(args.relations) as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        for row in rd:
            acc = row.get("srx_accession") or row.get("archive_accession") or ""
            if acc:
                accessions.append(acc.upper())
    accessions = sorted(set(a for a in accessions if a.startswith("SRX") or a.startswith("ERX") or a.startswith("DRX")))
    if not accessions:
        raise SystemExit("no experiment accessions found")

    journal = open(out / "ena_request_journal.jsonl", "a")
    rows = []
    manifest = []
    for i in range(0, len(accessions), args.batch_size):
        batch = accessions[i:i + args.batch_size]
        query = " OR ".join(f'experiment_accession="{a}"' for a in batch)
        url = ENA + "?" + urllib.parse.urlencode({"result": "read_run", "query": query, "fields": ",".join(FIELDS), "format": "tsv", "limit": "0"})
        batch_id = f"ENA_B{i // args.batch_size + 1:05d}"
        status, body, error = None, b"", ""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            status, body, error = fetch(url)
            if status is not None and 200 <= status < 300 and body:
                break
            time.sleep(MIN_DELAY_SECONDS * attempt * 2)
        raw_path = raw_dir / f"{batch_id}_attempt_01.tsv"
        raw_path.write_bytes(body)
        journal.write(json.dumps({"batch_id": batch_id, "request_url": url, "http_status": status,
                                  "response_sha256": sha256(body), "response_bytes": len(body),
                                  "raw_path": str(raw_path), "error": error, "ended_utc": utc_now()}) + "\n")
        journal.flush()
        manifest.append({"batch_id": batch_id, "request_url": url, "http_status": status,
                         "response_sha256": sha256(body), "response_bytes": len(body), "raw_path": str(raw_path),
                         "error": error, "retrieved_utc": utc_now()})
        if status is None or not (200 <= status < 300):
            continue
        text = body.decode("utf-8", "replace")
        lines = [ln for ln in text.splitlines() if ln.strip()]
        if not lines:
            continue
        header = lines[0].split("\t")
        idx = {name: k for k, name in enumerate(header)}
        wanted = set(batch)
        for source_row, line in enumerate(lines[1:], 1):
            parts = line.split("\t")
            acc = parts[idx["experiment_accession"]] if "experiment_accession" in idx else ""
            if acc.upper() not in wanted:
                continue
            row = {c: "" for c in OUT_COLUMNS}
            row.update({
                "batch_id": batch_id, "source_row_number": source_row,
                "source_response_sha256": sha256(body), "source_raw_path": str(raw_path),
                "exact_experiment_in_batch": "YES",
            })
            for col in FIELDS:
                if col in idx and idx[col] < len(parts):
                    row[col] = parts[idx[col]]
            rows.append(row)
        time.sleep(MIN_DELAY_SECONDS)
    journal.close()

    with open(out / "ena_run_metadata.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=OUT_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    with open(out / "ena_query_manifest.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=["batch_id", "request_url", "http_status", "response_sha256", "response_bytes", "raw_path", "error", "retrieved_utc"])
        w.writeheader()
        w.writerows(manifest)
    summary = {"generated_utc": utc_now(), "experiments": len(accessions), "batches": len(manifest),
               "run_rows": len(rows), "rows_sha256": hashlib.sha256(open(out / "ena_run_metadata.tsv", "rb").read()).hexdigest()}
    (out / "ena_capture_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
