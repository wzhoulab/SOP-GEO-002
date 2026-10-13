#!/usr/bin/env python3
"""Stage #30 predeclared supplement order builder.

Derives the deterministic, precommitted supplemental candidate order within the
accepted Stage A A/B GEO search frames, before any supplement outcome is
inspected. Exclusion rules are the Issue #28 approved old/new rules.

Pools (per strata):
  A1: previously screened candidates with screening category A (by first_screen_event)
  A2: unscreened A-frame candidates by frozen A_order_rank
  B1: previously screened candidates with screening category B (by first_screen_event)
  B2: unscreened B-frame candidates by frozen B_order_rank

Exclusions:
  EXCLUDED_ORIGINAL_ROSTER, EXCLUDED_OLD_ACCESSION,
  EXCLUDED_OLD_GSM_OVERLAP, EXCLUDED_OLD_FAMILY,
  EXCLUDED_PAIR_CONFLICT, EXCLUDED_CATEGORY (screened, non-A/B)
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path

csv.field_size_limit(10**9)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage-a", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-v1.6.1/validation/stage_a_cohort")
    ap.add_argument("--out", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference/cohort")
    args = ap.parse_args()
    root = Path(args.stage_a)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # frames
    frames = {}
    with gzip.open(root / "candidate_frames.tsv.gz", "rt") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            frames[row["gse_accession"]] = row

    # roster
    roster = {}
    with open(root / "candidate_cohort.tsv") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            roster[row["gse_accession"]] = row

    # screening decisions
    decisions = {}
    with open(root / "screening_decisions.tsv") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            decisions[row["gse_accession"]] = row

    # exclusion evidence
    old_overlap = set()
    with open(root / "candidate_old_gsm_overlap_edges.tsv") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            old_overlap.add(row["candidate_gse"])
    old_family = set()
    with open(root / "candidate_old_family_relation_edges.tsv") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            old_family.add(row["candidate_gse"])
    pair_losers = set()
    pair_rows = []
    with open(root / "candidate_pair_conflicts.tsv") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            pair_rows.append(row)
            if row["priority_loser"] in roster or row["priority_winner"] in roster:
                pair_losers.add(row["priority_loser"])

    def exclusion_reason(gse: str):
        f = frames[gse]
        if gse in roster:
            return "EXCLUDED_ORIGINAL_ROSTER"
        if f["historical_exact_exclusion"] == "YES":
            return "EXCLUDED_OLD_ACCESSION"
        if gse in old_overlap or gse in old_family or gse in pair_losers:
            return "EXCLUDED_OLD_OVERLAP_OR_FAMILY" if (gse in old_overlap or gse in old_family) else "EXCLUDED_PAIR_CONFLICT"
        d = decisions.get(gse)
        if d:
            try:
                if int(d.get("old_shared_gsm_count") or 0) > 0:
                    return "EXCLUDED_OLD_GSM_OVERLAP"
            except ValueError:
                pass
            oe = d.get("old_direct_family_edges_json") or "[]"
            try:
                oe_obj = json.loads(oe)
            except json.JSONDecodeError:
                oe_obj = None
            if isinstance(oe_obj, dict):
                if oe_obj.get("candidate_to_old") or oe_obj.get("old_to_candidate"):
                    return "EXCLUDED_OLD_FAMILY"
            elif isinstance(oe_obj, list) and oe_obj:
                return "EXCLUDED_OLD_FAMILY"
            if d.get("source_status") != "OK":
                return "EXCLUDED_SOURCE_" + d.get("source_status", "UNKNOWN")
            if d.get("membership_status") != "EXACT":
                return "EXCLUDED_MEMBERSHIP_" + d.get("membership_status", "UNKNOWN")
        return None

    def emit(pool):
        rows = []
        exclusions = []
        order = 0
        for entry in pool:
            gse = entry["gse"]
            reason = exclusion_reason(gse)
            if reason:
                exclusions.append({
                    "gse_accession": gse,
                    "stratum": entry["stratum"],
                    "phase": entry["phase"],
                    "screening_state": entry["screening_state"],
                    "screening_category": entry.get("category", ""),
                    "first_screen_event": entry.get("event", ""),
                    "frame_rank": entry.get("rank", ""),
                    "exclusion_state": reason,
                })
                continue
            order += 1
            rows.append({
                "stratum": entry["stratum"],
                "phase": entry["phase"],
                "pool_order": order,
                "gse_accession": gse,
                "screening_state": entry["screening_state"],
                "screening_category": entry.get("category", ""),
                "first_screen_event": entry.get("event", ""),
                "frame_rank": entry.get("rank", ""),
                "source_sha256": entry.get("source_sha256", ""),
                "frame_in_A": frames[gse]["in_A_frame"],
                "frame_in_B": frames[gse]["in_B_frame"],
            })
        return rows, exclusions

    a_screened = []
    b_screened = []
    for gse, d in decisions.items():
        cat = d["category"]
        if cat not in ("A", "B"):
            continue
        entry = {
            "gse": gse, "phase": "", "screening_state": "SCREENED", "category": cat,
            "event": int(d["first_screen_event"]), "rank": d["stratum_rank"],
            "source_sha256": d["source_sha256"],
        }
        if cat == "A":
            entry["stratum"] = "A"; entry["phase"] = "A1"
            a_screened.append(entry)
        else:
            entry["stratum"] = "B"; entry["phase"] = "B1"
            b_screened.append(entry)
    a_screened.sort(key=lambda e: e["event"])
    b_screened.sort(key=lambda e: e["event"])

    a_unscreened = []
    b_unscreened = []
    for gse, f in frames.items():
        if gse in decisions:
            continue
        if f["historical_exact_exclusion"] == "YES":
            continue
        if f["in_A_frame"] == "YES" and f.get("A_order_rank"):
            a_unscreened.append({"gse": gse, "stratum": "A", "phase": "A2", "screening_state": "UNSCREENED", "rank": int(f["A_order_rank"]), "event": ""})
        if f["in_B_frame"] == "YES" and f.get("B_order_rank"):
            b_unscreened.append({"gse": gse, "stratum": "B", "phase": "B2", "screening_state": "UNSCREENED", "rank": int(f["B_order_rank"]), "event": ""})
    a_unscreened.sort(key=lambda e: e["rank"])
    b_unscreened.sort(key=lambda e: e["rank"])

    a_rows, a_excl = emit(a_screened + a_unscreened)
    b_rows, b_excl = emit(b_screened + b_unscreened)

    def write_tsv(path, rows, fields):
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, delimiter="\t", extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        return sha256(path)

    order_fields = ["stratum", "phase", "pool_order", "gse_accession", "screening_state", "screening_category", "first_screen_event", "frame_rank", "source_sha256", "frame_in_A", "frame_in_B"]
    excl_fields = ["gse_accession", "stratum", "phase", "screening_state", "screening_category", "first_screen_event", "frame_rank", "exclusion_state"]
    ha = write_tsv(out / "supplement_order_A.tsv", a_rows, order_fields)
    hb = write_tsv(out / "supplement_order_B.tsv", b_rows, order_fields)
    hx = write_tsv(out / "supplement_exclusions.tsv", a_excl + b_excl, excl_fields)

    summary = {
        "generated_utc": __import__("time").strftime("%Y-%m-%dT%H:%M:%SZ", __import__("time").gmtime()),
        "inputs": {
            "candidate_frames.tsv.gz": sha256(root / "candidate_frames.tsv.gz"),
            "screening_decisions.tsv": sha256(root / "screening_decisions.tsv"),
            "candidate_cohort.tsv": sha256(root / "candidate_cohort.tsv"),
            "candidate_pair_conflicts.tsv": sha256(root / "candidate_pair_conflicts.tsv"),
            "candidate_old_gsm_overlap_edges.tsv": sha256(root / "candidate_old_gsm_overlap_edges.tsv"),
            "candidate_old_family_relation_edges.tsv": sha256(root / "candidate_old_family_relation_edges.tsv"),
        },
        "counts": {
            "A_pool_total_ordered": len(a_rows),
            "B_pool_total_ordered": len(b_rows),
            "A_exclusions": len(a_excl),
            "B_exclusions": len(b_excl),
            "A1_backlog": sum(1 for r in a_rows if r["phase"] == "A1"),
            "A2_unscreened": sum(1 for r in a_rows if r["phase"] == "A2"),
            "B1_backlog": sum(1 for r in b_rows if r["phase"] == "B1"),
            "B2_unscreened": sum(1 for r in b_rows if r["phase"] == "B2"),
        },
        "outputs_sha256": {
            "supplement_order_A.tsv": ha,
            "supplement_order_B.tsv": hb,
            "supplement_exclusions.tsv": hx,
        },
    }
    (out / "supplement_order_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary["counts"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
