#!/usr/bin/env python3
"""Fetch the v1.6.1 roster's GEO Family SOFT relation fields before screening."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone


URL = "https://ftp.ncbi.nlm.nih.gov/geo/series/{group}/{acc}/soft/{acc}_family.soft.gz"
UA = "SOP-GEO-002-v1.6.2-issue28-stage-a/1.0 (public GEO Family SOFT provenance review)"
DIRECT = re.compile(r"\b(SuperSeries|SubSeries)\s+of\s*:\s*(GSE\d+)\b", re.IGNORECASE)


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def group(acc: str) -> str:
    digits = acc[3:]
    return "GSEnnn" if len(digits) <= 3 else f"GSE{digits[:-3]}nnn"


def read_roster(path: pathlib.Path) -> list[str]:
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    accessions = [r["gse_accession"].upper() for r in rows]
    if len(accessions) != 1000 or len(set(accessions)) != 1000:
        raise ValueError("historical roster must contain 1,000 distinct GSE accessions")
    return accessions


def parse_target(raw: bytes, requested: str):
    text = gzip.decompress(raw).decode("utf-8", "replace")
    target = None
    current_type = None
    current_accession = None
    relations = []
    line_no = 0
    for line_no, line in enumerate(text.splitlines(), 1):
        if line.startswith("^") and " = " in line:
            current_type, current_accession = line[1:].split(" = ", 1)
            current_type = current_type.strip().upper()
            current_accession = current_accession.strip().upper()
            if current_type == "SERIES" and current_accession == requested:
                target = {"accession": current_accession, "line": line_no, "relations": []}
            continue
        if target and current_type == "SERIES" and current_accession == requested and line.startswith("!Series_relation = "):
            value = line.split(" = ", 1)[1]
            target["relations"].append({"line": line_no, "text": value})
            relations.append(value)
    if target is None:
        raise ValueError(f"requested SERIES entity {requested} not present in Family SOFT")
    edges = []
    for item in target["relations"]:
        match = DIRECT.search(item["text"])
        if match:
            edges.append({
                "source_gse": requested,
                "relation_type": match.group(1).upper(),
                "related_gse": match.group(2).upper(),
                "relation_text": item["text"],
                "source_line": item["line"],
            })
    return target, edges


def append_tsv(path: pathlib.Path, fields: list[str], row: dict, *, header: bool = False):
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        if new or header:
            writer.writeheader()
        writer.writerow(row)
        stream.flush()


def fetch_one(acc: str):
    url = URL.format(group=group(acc), acc=acc)
    attempts = []
    for attempt in range(1, 4):
        started = now()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/gzip, application/octet-stream"})
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                raw = response.read()
                status = response.status
                final_url = response.geturl()
                content_type = response.headers.get("Content-Type", "")
            attempts.append({"attempt": attempt, "start_utc": started, "end_utc": now(), "http_status": status,
                             "error": "", "compressed_bytes": len(raw), "source_sha256": sha(raw)})
            return raw, {"requested_url": url, "final_url": final_url, "content_type": content_type,
                         "attempt_count": attempt, "attempts": attempts}
        except urllib.error.HTTPError as exc:
            attempts.append({"attempt": attempt, "start_utc": started, "end_utc": now(), "http_status": exc.code,
                             "error": f"HTTP {exc.code} {exc.reason}", "compressed_bytes": 0, "source_sha256": ""})
            if exc.code in (404, 410) or 400 <= exc.code < 500 and exc.code != 429:
                break
        except Exception as exc:
            attempts.append({"attempt": attempt, "start_utc": started, "end_utc": now(), "http_status": "",
                             "error": f"{type(exc).__name__}: {exc}", "compressed_bytes": 0, "source_sha256": ""})
        if attempt < 3:
            time.sleep((2, 4)[attempt - 1])
    return None, {"requested_url": url, "final_url": "", "content_type": "", "attempt_count": len(attempts), "attempts": attempts}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--roster", type=pathlib.Path, required=True)
    p.add_argument("--out", type=pathlib.Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    raw_dir = args.out / "raw_family_soft"
    raw_dir.mkdir()
    accessions = read_roster(args.roster)
    manifest_path = args.out / "source_manifest.tsv"
    attempt_path = args.out / "attempt_log.tsv"
    edge_path = args.out / "direct_relation_edges.tsv"
    manifest_fields = ["roster_order", "gse_accession", "status", "requested_url", "final_url", "content_type",
                       "attempt_count", "retrieved_utc", "compressed_bytes", "source_sha256", "raw_path",
                       "target_series_relation_count", "target_series_relations_json", "parse_error"]
    attempt_fields = ["gse_accession", "attempt", "start_utc", "end_utc", "requested_url", "http_status",
                      "error", "compressed_bytes", "source_sha256"]
    edge_fields = ["source_gse", "relation_type", "related_gse", "relation_text", "source_line", "source_sha256"]

    for i, acc in enumerate(accessions, 1):
        raw, fetch_meta = fetch_one(acc)
        status = "SOURCE_UNAVAILABLE"
        source_hash = ""
        raw_rel = ""
        relation_items = []
        parse_error = ""
        saved_rel = ""
        if raw is not None:
            source_hash = sha(raw)
            raw_path = raw_dir / f"{acc}_family.soft.gz"
            fd = raw_path.open("xb")
            try:
                fd.write(raw)
            finally:
                fd.close()
            try:
                target, edges = parse_target(raw, acc)
                status = "OK"
                relation_items = target["relations"]
                saved_rel = str(raw_path.relative_to(args.out))
                for edge in edges:
                    append_tsv(edge_path, edge_fields, {**edge, "source_sha256": source_hash})
            except Exception as exc:
                status = "PARSE_ERROR"
                parse_error = f"{type(exc).__name__}: {exc}"
                saved_rel = str(raw_path.relative_to(args.out))
        for attempt in fetch_meta["attempts"]:
            append_tsv(attempt_path, attempt_fields, {
                "gse_accession": acc,
                "attempt": attempt["attempt"],
                "start_utc": attempt["start_utc"],
                "end_utc": attempt["end_utc"],
                "requested_url": fetch_meta["requested_url"],
                "http_status": attempt["http_status"],
                "error": attempt["error"],
                "compressed_bytes": attempt["compressed_bytes"],
                "source_sha256": attempt["source_sha256"],
            })
        append_tsv(manifest_path, manifest_fields, {
            "roster_order": i,
            "gse_accession": acc,
            "status": status,
            "requested_url": fetch_meta["requested_url"],
            "final_url": fetch_meta["final_url"],
            "content_type": fetch_meta["content_type"],
            "attempt_count": fetch_meta["attempt_count"],
            "retrieved_utc": fetch_meta["attempts"][-1]["end_utc"] if fetch_meta["attempts"] else now(),
            "compressed_bytes": len(raw) if raw is not None else 0,
            "source_sha256": source_hash,
            "raw_path": saved_rel,
            "target_series_relation_count": len(relation_items),
            "target_series_relations_json": json.dumps([x["text"] for x in relation_items], ensure_ascii=False),
            "parse_error": parse_error,
        })
        print(f"[{i}/1000] {acc} {status} attempts={fetch_meta['attempt_count']}", flush=True)
        time.sleep(0.4)

    manifest_rows = list(csv.DictReader(manifest_path.open(encoding="utf-8", newline=""), delimiter="\t"))
    summary = {
        "roster_sha256": hashlib.sha256(args.roster.read_bytes()).hexdigest(),
        "roster_rows": len(accessions),
        "retrieval_started_utc": manifest_rows[0]["retrieved_utc"] if manifest_rows else "",
        "retrieval_finished_utc": manifest_rows[-1]["retrieved_utc"] if manifest_rows else "",
        "ok": sum(r["status"] == "OK" for r in manifest_rows),
        "source_unavailable": sum(r["status"] == "SOURCE_UNAVAILABLE" for r in manifest_rows),
        "parse_error": sum(r["status"] == "PARSE_ERROR" for r in manifest_rows),
        "direct_relation_edge_rows": sum(1 for _ in edge_path.open(encoding="utf-8")) - 1 if edge_path.exists() else 0,
        "attempt_log_sha256": sha(attempt_path.read_bytes()),
        "source_manifest_sha256": sha(manifest_path.read_bytes()),
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if summary["parse_error"] == 0 else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError, csv.Error) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
