#!/usr/bin/env python3
"""Reconstruct Issue #28 A/B discovery frames and deterministic frame order."""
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
from collections import defaultdict


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_tsv(path: pathlib.Path):
    with path.open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream, delimiter="\t")


def digest(seed: str, frame: str, accession: str) -> str:
    payload = f"{seed}\0{frame}\0{accession}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def write_gzip_tsv(path: pathlib.Path, fieldnames: list[str], rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped:
            with io.TextIOWrapper(zipped, encoding="utf-8", newline="") as text:
                writer = csv.DictWriter(
                    text,
                    fieldnames=fieldnames,
                    delimiter="\t",
                    lineterminator="\n",
                    extrasaction="ignore",
                )
                writer.writeheader()
                writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=pathlib.Path, required=True)
    parser.add_argument("--old-roster", type=pathlib.Path, required=True)
    parser.add_argument("--method", type=pathlib.Path, default=pathlib.Path(__file__).parents[1] / "method_freeze.json")
    parser.add_argument("--out", type=pathlib.Path, default=pathlib.Path(__file__).parents[1])
    args = parser.parse_args()

    method = json.loads(args.method.read_text(encoding="utf-8"))
    expected_inventory = method["source_snapshot"]["snapshot_inventory_sha256"]
    actual_inventory = sha256(args.out / "source_inventory.tsv")
    if actual_inventory != expected_inventory:
        raise SystemExit(f"source_inventory.tsv hash mismatch: {actual_inventory}")

    for relative, expected in method["source_snapshot"]["input_sha256"].items():
        actual = sha256(args.source_root / relative)
        if actual != expected:
            raise SystemExit(f"source input hash mismatch for {relative}: {actual}")

    old_rows = list(read_tsv(args.old_roster))
    old = [r["gse_accession"].upper() for r in old_rows]
    if len(old) != 1000 or len(set(old)) != 1000:
        raise SystemExit("accepted v1.6.1 roster is not 1,000 distinct accessions")
    if sha256(args.old_roster) != method["baseline"]["historical_cohort_sha256"]:
        raise SystemExit("accepted v1.6.1 roster bytes do not match the frozen identity")
    old_set = set(old)
    if "GSE301966" not in old_set:
        raise SystemExit("unmapped historical GSE301966 was dropped from the old roster")

    uid_to_gse = {}
    gse_to_uid = {}
    for row in read_tsv(args.source_root / "metadata/uid_to_gse_crosswalk.tsv"):
        uid, acc = row["uid"], row["gse_accession"].upper()
        if uid in uid_to_gse and uid_to_gse[uid] != acc:
            raise SystemExit(f"conflicting UID mapping: {uid}")
        if acc in gse_to_uid and gse_to_uid[acc] != uid:
            raise SystemExit(f"multiple UID mappings for one accession in frozen crosswalk: {acc}")
        uid_to_gse[uid] = acc
        gse_to_uid[acc] = uid

    queries: dict[str, dict[str, str]] = defaultdict(dict)
    with gzip.open(args.source_root / "metadata/query_uid_accession_membership.tsv.gz", "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            qid, uid, acc = row["query_id"], row["uid"], row["gse_accession"].upper()
            if qid not in {f"Q{i}" for i in range(1, 7)}:
                raise SystemExit(f"unexpected query id: {qid}")
            if not re.fullmatch(r"GSE\d+", acc):
                raise SystemExit(f"noncanonical GSE accession: {acc}")
            if uid_to_gse.get(uid) != acc:
                raise SystemExit(f"UID/accession mismatch in {qid}: {uid} -> {acc}")
            if acc in queries[qid] and queries[qid][acc] != uid:
                raise SystemExit(f"multiple UIDs for {qid}/{acc}")
            queries[qid][acc] = uid

    a_queries = set(method["frames"]["A"]["query_ids"])
    b_queries = set(method["frames"]["B"]["query_ids"])
    all_accessions = set().union(*(set(v) for v in queries.values()))
    frame_a = set().union(*(set(queries[q]) for q in a_queries))
    frame_b = set().union(*(set(queries[q]) for q in b_queries))
    if len(frame_a) != method["frames"]["A"]["accession_union_before_old_exclusion"]:
        raise SystemExit("A discovery frame count differs from frozen method")
    if len(frame_b) != method["frames"]["B"]["accession_union_before_old_exclusion"]:
        raise SystemExit("B discovery frame count differs from frozen method")
    if len(frame_a & frame_b) != method["frames"]["cross_frame_accessions_before_old_exclusion"]:
        raise SystemExit("cross-frame overlap differs from frozen method")
    if len(all_accessions - old_set) != method["frames"]["union_after_old_exclusion"]:
        raise SystemExit("post-historical-roster union differs from frozen method")

    seed = method["ordering"]["seed"]
    order_a = sorted(frame_a - old_set, key=lambda a: (digest(seed, "A", a), a))
    order_b = sorted(frame_b - old_set, key=lambda a: (digest(seed, "B", a), a))
    rank_a = {acc: i for i, acc in enumerate(order_a, 1)}
    rank_b = {acc: i for i, acc in enumerate(order_b, 1)}
    acc_to_queries: dict[str, set[str]] = defaultdict(set)
    acc_to_uids: dict[str, set[str]] = defaultdict(set)
    for qid, mappings in queries.items():
        for acc, uid in mappings.items():
            acc_to_queries[acc].add(qid)
            acc_to_uids[acc].add(uid)

    fields = [
        "gse_accession", "uid", "query_ids", "in_A_frame", "in_B_frame",
        "historical_exact_exclusion", "A_order_hash", "A_order_rank",
        "B_order_hash", "B_order_rank",
    ]
    rows = []
    for acc in sorted(all_accessions):
        in_a, in_b = acc in frame_a, acc in frame_b
        rows.append({
            "gse_accession": acc,
            "uid": next(iter(acc_to_uids[acc])) if len(acc_to_uids[acc]) == 1 else "UID_CONFLICT",
            "query_ids": ";".join(sorted(acc_to_queries[acc])),
            "in_A_frame": "YES" if in_a else "NO",
            "in_B_frame": "YES" if in_b else "NO",
            "historical_exact_exclusion": "YES" if acc in old_set else "NO",
            "A_order_hash": digest(seed, "A", acc) if in_a and acc not in old_set else "",
            "A_order_rank": rank_a.get(acc, ""),
            "B_order_hash": digest(seed, "B", acc) if in_b and acc not in old_set else "",
            "B_order_rank": rank_b.get(acc, ""),
        })

    frame_path = args.out / "candidate_frames.tsv.gz"
    write_gzip_tsv(frame_path, fields, rows)
    summary = {
        "method_freeze_sha256": sha256(args.method),
        "source_inventory_sha256": actual_inventory,
        "input_sha256": {p: sha256(args.source_root / p) for p in method["source_snapshot"]["input_sha256"]},
        "candidate_union_rows": len(all_accessions),
        "old_exact_rows_retained_and_excluded": len(all_accessions & old_set),
        "post_old_exclusion_union": len(all_accessions - old_set),
        "A_frame_before_old_exclusion": len(frame_a),
        "A_frame_after_old_exclusion": len(order_a),
        "B_frame_before_old_exclusion": len(frame_b),
        "B_frame_after_old_exclusion": len(order_b),
        "cross_frame_before_old_exclusion": len(frame_a & frame_b),
        "cross_frame_after_old_exclusion": len((frame_a & frame_b) - old_set),
        "frame_file_sha256": sha256(frame_path),
        "frame_file": frame_path.name,
        "ordered_by": method["ordering"],
        "screening_outcomes_included": False,
    }
    summary_path = args.out / "candidate_frame_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError, csv.Error) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
