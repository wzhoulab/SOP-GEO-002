#!/usr/bin/env python3
"""Fetch contact-free, field-whitelisted GEO Family SOFT extracts in frozen order."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import pathlib
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone


URL = "https://ftp.ncbi.nlm.nih.gov/geo/series/{group}/{acc}/soft/{acc}_family.soft.gz"
UA = "SOP-GEO-002-v1.6.2-issue28-stage-a/1.0 (public GEO cohort screen)"
GSE_RE = re.compile(r"GSE\d+", re.IGNORECASE)
GSM_RE = re.compile(r"GSM\d+", re.IGNORECASE)


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def geo_group(acc: str) -> str:
    digits = acc[3:]
    return "GSEnnn" if len(digits) <= 3 else f"GSE{digits[:-3]}nnn"


def read_tsv(path: pathlib.Path):
    with path.open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f, delimiter="\t")


def append_tsv(path: pathlib.Path, fields: list[str], row: dict) -> None:
    first = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        if first:
            writer.writeheader()
        writer.writerow(row)
        f.flush()


def fetch_to_file(acc: str, raw_path: pathlib.Path):
    url = URL.format(group=geo_group(acc), acc=acc)
    attempts = []
    for attempt_no in range(1, 4):
        start = now()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/gzip, application/octet-stream"})
        temp_path = None
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                digest = hashlib.sha256()
                byte_count = 0
                with tempfile.NamedTemporaryFile("wb", dir=raw_path.parent, prefix=f".{raw_path.name}.", suffix=".partial", delete=False) as out:
                    temp_path = pathlib.Path(out.name)
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        out.write(chunk)
                        digest.update(chunk)
                        byte_count += len(chunk)
                record = {
                    "attempt": attempt_no, "start_utc": start, "end_utc": now(), "http_status": response.status,
                    "error": "", "compressed_bytes": byte_count, "source_sha256": digest.hexdigest(),
                }
                attempts.append(record)
                temp_path.replace(raw_path)
                return {"requested_url": url, "final_url": response.geturl(), "content_type": response.headers.get("Content-Type", ""), "attempts": attempts}
        except urllib.error.HTTPError as exc:
            attempts.append({"attempt": attempt_no, "start_utc": start, "end_utc": now(), "http_status": exc.code,
                             "error": f"HTTP {exc.code} {exc.reason}", "compressed_bytes": 0, "source_sha256": ""})
            if exc.code in (404, 410) or (400 <= exc.code < 500 and exc.code != 429):
                break
        except Exception as exc:
            attempts.append({"attempt": attempt_no, "start_utc": start, "end_utc": now(), "http_status": "",
                             "error": f"{type(exc).__name__}: {exc}", "compressed_bytes": 0, "source_sha256": ""})
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
        if attempt_no < 3:
            time.sleep((2, 4)[attempt_no - 1])
    return {"requested_url": url, "final_url": "", "content_type": "", "attempts": attempts}


def parse_soft(raw_path: pathlib.Path, requested: str, keep_series: set[str], keep_gsm: set[str]):
    all_series_accessions = []
    target = None
    sample_by_id = {}
    current = None
    with gzip.open(raw_path, "rt", encoding="utf-8", errors="replace", newline="") as source:
        for line_no, line in enumerate(source, 1):
            line = line.rstrip("\r\n")
            if line.startswith("^") and " = " in line:
                kind, accession = line[1:].split(" = ", 1)
                kind = kind.strip().upper()
                accession = accession.strip()
                if kind == "SERIES":
                    accession = accession.upper()
                    all_series_accessions.append(accession)
                    current = {"entity_type": "SERIES", "accession": accession, "fields": {}, "field_lines": {}}
                    if accession == requested:
                        if target is not None:
                            raise ValueError(f"duplicate target Series entity for {requested}")
                        target = current
                elif kind == "SAMPLE":
                    if target is None:
                        raise ValueError("sample entity appeared before the requested Series entity")
                    accession = accession.upper()
                    current = {"entity_type": "SAMPLE", "accession": accession, "fields": {}, "field_lines": {}}
                    if not re.fullmatch(r"GSM\d+", accession):
                        current = None
                    elif accession in sample_by_id:
                        raise ValueError(f"duplicate sample entity {accession}")
                    else:
                        sample_by_id[accession] = current
                else:
                    current = None
                continue
            if not current or not line.startswith("!") or " = " not in line:
                continue
            if current["entity_type"] == "SERIES" and current is not target:
                continue
            field, value = line[1:].split(" = ", 1)
            field = field.strip()
            value = value.strip()
            prefix = "Series_" if current["entity_type"] == "SERIES" else "Sample_"
            if not field.startswith(prefix):
                continue
            name = field[len(prefix):].lower()
            allowed = keep_series if current["entity_type"] == "SERIES" else keep_gsm
            if name in allowed:
                current["fields"].setdefault(name, []).append(value)
                current["field_lines"].setdefault(name, []).append(line_no)

    if target is None:
        raise ValueError(f"target Series entity count for {requested} is 0")
    declared = []
    for value in target["fields"].get("sample_id", []):
        declared.extend(g.upper() for g in GSM_RE.findall(value))
    declared_set = sorted(set(declared))
    sample_ids = sorted(sample_by_id)
    rels = target["fields"].get("relation", [])
    related = []
    for text in rels:
        for accession in GSE_RE.findall(text):
            related.append({"relation_text": text, "related_gse": accession.upper()})
    return {
        "requested_gse": requested,
        "target_series": target,
        "all_series_accessions": sorted(all_series_accessions),
        "series_declared_sample_ids": declared_set,
        "sample_entities": [sample_by_id[x] for x in sample_ids],
        "sample_entity_ids": sample_ids,
        "declared_sample_entity_missing": sorted(set(declared_set) - set(sample_ids)),
        "sample_entity_not_declared": sorted(set(sample_ids) - set(declared_set)),
        "sample_entity_count": len(sample_ids),
        "series_declared_sample_count": len(declared_set),
        "related_gse_mentions": sorted({x["related_gse"] for x in related}),
    }


def read_manifest(path: pathlib.Path):
    if not path.exists():
        return {}
    return {r["gse_accession"]: r for r in read_tsv(path)}


def read_event_tail(path: pathlib.Path):
    if not path.exists():
        return 0, "", 0, 0
    rows = list(read_tsv(path))
    if not rows:
        return 0, "", 0, 0
    last = rows[-1]
    return int(last["event_order"]), last["stratum"], int(last["A_rank_after"]), int(last["B_rank_after"])


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--frames", type=pathlib.Path, required=True)
    p.add_argument("--method", type=pathlib.Path, default=pathlib.Path(__file__).parents[1] / "method_freeze.json")
    p.add_argument("--out", type=pathlib.Path, required=True)
    p.add_argument("--events", type=int, default=50, help="maximum deterministic frame events to screen in this batch")
    p.add_argument("--closed-stratum", action="append", choices=["A", "B"], default=[], help="quota already met; preserve the remaining frame's order")
    args = p.parse_args()
    if args.events < 1:
        raise SystemExit("--events must be positive")
    args.out.mkdir(parents=True, exist_ok=True)

    method = json.loads(args.method.read_text(encoding="utf-8"))
    method_hash = sha_file(args.method)
    frame_hash = sha_file(args.frames)
    source_fields = method["allowed_fields"]
    keep_series = set(source_fields["series"])
    keep_gsm = set(source_fields["gsm"])
    state_path = args.out / "run_identity.json"
    expected_state = {"method_freeze_sha256": method_hash, "candidate_frames_sha256": frame_hash}
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if any(state.get(k) != v for k, v in expected_state.items()):
            raise SystemExit("output directory is already bound to a different method or frame file")
    else:
        state_path.write_text(json.dumps(expected_state, indent=2) + "\n", encoding="utf-8")

    frame_rows = list(csv.DictReader(gzip.open(args.frames, "rt", encoding="utf-8", newline=""), delimiter="\t"))
    a_stream = [r for r in frame_rows if r["in_A_frame"] == "YES" and r["historical_exact_exclusion"] == "NO"]
    b_stream = [r for r in frame_rows if r["in_B_frame"] == "YES" and r["historical_exact_exclusion"] == "NO"]
    a_stream.sort(key=lambda r: int(r["A_order_rank"]))
    b_stream.sort(key=lambda r: int(r["B_order_rank"]))
    last_event, last_stratum, a_done, b_done = read_event_tail(args.out / "screening_events.tsv")
    a_idx, b_idx = a_done, b_done
    closed = set(args.closed_stratum)
    if "A" in closed:
        a_idx = len(a_stream)
    if "B" in closed:
        b_idx = len(b_stream)
    next_stratum = "A" if not last_stratum else ("B" if last_stratum == "A" else "A")
    source_manifest_path = args.out / "family_soft_source_manifest.tsv"
    source_manifest = read_manifest(source_manifest_path)
    raw_dir = args.out / "raw_family_soft"
    extract_dir = args.out / "field_extracts"
    raw_dir.mkdir(exist_ok=True)
    extract_dir.mkdir(exist_ok=True)

    event_fields = ["event_order", "stratum", "stratum_rank", "gse_accession", "first_screen_event",
                    "source_status", "source_sha256", "A_rank_after", "B_rank_after", "event_utc"]
    source_fields_out = ["gse_accession", "status", "requested_url", "final_url", "content_type", "attempt_count",
                         "retrieved_utc", "compressed_bytes", "source_sha256", "raw_path", "extract_path",
                         "declared_gsm_count", "sample_entity_count", "membership_status", "parse_error"]
    attempts_path = args.out / "attempt_log.tsv"
    attempts_fields = ["gse_accession", "attempt", "start_utc", "end_utc", "requested_url", "http_status", "error", "compressed_bytes", "source_sha256"]
    event_path = args.out / "screening_events.tsv"
    next_event = last_event + 1
    attempts_this_batch = 0
    logged_attempts = list(read_tsv(attempts_path)) if attempts_path.exists() else []

    for _ in range(args.events):
        if a_idx >= len(a_stream) and b_idx >= len(b_stream):
            break
        if a_idx >= len(a_stream):
            stratum = "B"
        elif b_idx >= len(b_stream):
            stratum = "A"
        elif "A" in closed:
            stratum = "B"
        elif "B" in closed:
            stratum = "A"
        else:
            stratum = next_stratum

        if stratum == "A":
            row = a_stream[a_idx]
            a_idx += 1
            if "B" not in closed and b_idx < len(b_stream):
                next_stratum = "B"
        else:
            row = b_stream[b_idx]
            b_idx += 1
            if "A" not in closed and a_idx < len(a_stream):
                next_stratum = "A"

        acc = row["gse_accession"]
        existing = source_manifest.get(acc)
        if existing:
            src_status = existing["status"]
            src_hash = existing["source_sha256"]
            first_event = existing.get("first_screen_event", "")
        else:
            raw_path = raw_dir / f"{acc}_family.soft.gz"
            expected_url = URL.format(group=geo_group(acc), acc=acc)
            recovered = False
            if raw_path.exists():
                observed_size = raw_path.stat().st_size
                observed_hash = sha_file(raw_path)
                matches = [a for a in logged_attempts if a["gse_accession"] == acc
                           and a["requested_url"] == expected_url and a["http_status"] == "200"
                           and int(a["compressed_bytes"]) == observed_size and a["source_sha256"] == observed_hash]
                if len(matches) != 1:
                    raise ValueError(f"pre-existing raw response for {acc} does not match exactly one successful attempt record")
                recovered = True
                meta = {"requested_url": expected_url, "final_url": "", "content_type": "", "attempts": []}
                successful_attempt = matches[0]
                src_hash = observed_hash
            else:
                meta = fetch_to_file(acc, raw_path)
                attempts_this_batch += len(meta["attempts"])
                for attempt in meta["attempts"]:
                    row_attempt = {
                        "gse_accession": acc, "attempt": attempt["attempt"], "start_utc": attempt["start_utc"],
                        "end_utc": attempt["end_utc"], "requested_url": meta["requested_url"], "http_status": attempt["http_status"],
                        "error": attempt["error"], "compressed_bytes": attempt["compressed_bytes"], "source_sha256": attempt["source_sha256"],
                    }
                    append_tsv(attempts_path, attempts_fields, row_attempt)
                    logged_attempts.append(row_attempt)
                successful_attempt = next((a for a in reversed(meta["attempts"]) if a["http_status"] == 200), None)
                src_hash = successful_attempt["source_sha256"] if successful_attempt else ""
            src_status = "SOURCE_UNAVAILABLE"
            raw_rel = ""
            extract_rel = ""
            declared_count = ""
            member_count = ""
            membership_status = "NOT_EVALUATED"
            parse_error = ""
            raw_available = successful_attempt is not None and raw_path.exists()
            if raw_available:
                raw_rel = str(raw_path.relative_to(args.out))
                src_status = "PARSE_ERROR"
                try:
                    extract = parse_soft(raw_path, acc, keep_series, keep_gsm)
                    extract["source"] = {
                        "requested_url": meta["requested_url"], "final_url": meta["final_url"],
                        "content_type": meta["content_type"], "retrieved_utc": successful_attempt["end_utc"],
                        "attempt_count": len(meta["attempts"]) if not recovered else sum(1 for a in logged_attempts if a["gse_accession"] == acc),
                        "compressed_bytes": raw_path.stat().st_size, "source_sha256": src_hash,
                        "raw_recovery": "REUSED_AFTER_PRIOR_PARSE_FAILURE; response matched existing HTTP 200 attempt record" if recovered else "",
                    }
                    declared_count = extract["series_declared_sample_count"]
                    member_count = extract["sample_entity_count"]
                    if extract["declared_sample_entity_missing"] or extract["sample_entity_not_declared"]:
                        membership_status = "MISMATCH"
                        src_status = "MEMBERSHIP_INCONSISTENT"
                    else:
                        membership_status = "EXACT"
                        src_status = "OK"
                    extract["membership_status"] = membership_status
                    extract_path = extract_dir / f"{acc}.json"
                    extract_path.write_text(json.dumps(extract, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    extract_rel = str(extract_path.relative_to(args.out))
                except Exception as exc:
                    parse_error = f"{type(exc).__name__}: {exc}"
                first_event = next_event
            retrieved = successful_attempt["end_utc"] if successful_attempt else now()
            manifest_row = {
                "gse_accession": acc, "status": src_status, "requested_url": meta["requested_url"],
                "final_url": meta["final_url"], "content_type": meta["content_type"],
                "attempt_count": len(meta["attempts"]) if not recovered else sum(1 for a in logged_attempts if a["gse_accession"] == acc), "retrieved_utc": retrieved,
                "compressed_bytes": raw_path.stat().st_size if raw_available else 0, "source_sha256": src_hash,
                "raw_path": raw_rel, "extract_path": extract_rel, "declared_gsm_count": declared_count,
                "sample_entity_count": member_count, "membership_status": membership_status, "parse_error": parse_error,
                "first_screen_event": first_event,
            }
            append_tsv(source_manifest_path, source_fields_out + ["first_screen_event"], manifest_row)
            source_manifest[acc] = manifest_row
            time.sleep(float(method["retrieval"]["minimum_interrequest_seconds"]))

        append_tsv(event_path, event_fields, {
            "event_order": next_event, "stratum": stratum, "stratum_rank": row[f"{stratum}_order_rank"],
            "gse_accession": acc, "first_screen_event": first_event,
            "source_status": src_status, "source_sha256": src_hash,
            "A_rank_after": a_idx, "B_rank_after": b_idx, "event_utc": now(),
        })
        print(f"[{next_event}] {stratum}{row[f'{stratum}_order_rank']} {acc} {src_status} {src_hash[:12]}", flush=True)
        next_event += 1

    report = {
        "batch_events": next_event - last_event - 1,
        "total_events": next_event - 1,
        "unique_sources": len(source_manifest),
        "new_http_attempts": attempts_this_batch,
        "A_rank_consumed": a_idx,
        "B_rank_consumed": b_idx,
        "method_freeze_sha256": method_hash,
        "candidate_frames_sha256": frame_hash,
        "screening_outcomes_included": False,
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError, csv.Error, gzip.BadGzipFile) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
