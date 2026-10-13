#!/usr/bin/env python3
"""Reconcile the screened Stage A ledger and emit the proposed 500+500 roster."""
import argparse
import collections
import csv
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import re
import sys

csv.field_size_limit(sys.maxsize)
HERE = pathlib.Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
DEFAULT_SOURCE_ROOT = pathlib.Path(
    "/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/"
    "stage_a_20261008/candidate_family_sources_20261009T025256Z"
)
RELATION_RE = re.compile(r"\b(SuperSeries|SubSeries) of:\s*(GSE\d+)\b", re.I)


def sha256(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_tsv(path, compressed=False):
    opener = gzip.open if compressed else open
    with opener(path, "rt", encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def relation_edges(extract, accession, source_sha):
    fields = extract.get("target_series", {}).get("fields", {})
    lines = extract.get("target_series", {}).get("field_lines", {})
    out = []
    values = fields.get("relation", [])
    line_values = lines.get("relation", [])
    for i, value in enumerate(values):
        match = RELATION_RE.search(value)
        if match:
            out.append({
                "source_gse": accession,
                "relation_type": match.group(1).upper(),
                "related_gse": match.group(2).upper(),
                "relation_text": value,
                "source_line": line_values[i] if i < len(line_values) else "",
                "source_sha256": source_sha,
            })
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=pathlib.Path, default=DEFAULT_SOURCE_ROOT)
    parser.add_argument("--output-dir", type=pathlib.Path, default=HERE)
    parser.add_argument("--as-of-event", type=int, default=6160)
    parser.add_argument("--quota", type=int, default=500)
    args = parser.parse_args()

    source_root = args.source_root.resolve()
    out_dir = args.output_dir.resolve()
    ledger = read_tsv(HERE / "screening_decisions.tsv")
    frames = {r["gse_accession"]: r for r in read_tsv(HERE / "candidate_frames.tsv.gz", True)}
    events = [r for r in read_tsv(source_root / "screening_events.tsv")
              if int(r["event_order"]) <= args.as_of_event]
    assert events and int(events[-1]["event_order"]) == args.as_of_event
    a_done = int(events[-1]["A_rank_after"])
    b_done = int(events[-1]["B_rank_after"])
    source_manifest = {r["gse_accession"]: r for r in read_tsv(source_root / "family_soft_source_manifest.tsv")}
    old_roster = {r["gse_accession"] for r in read_tsv(REPO / "validation/cohort_manifest.tsv")}
    old_members = collections.defaultdict(set)
    for row in read_tsv(HERE / "old_cohort_gsm_membership.tsv.gz", True):
        old_members[row["gse_accession"]].add(row["gsm_accession"])
    old_gsms = set().union(*old_members.values()) if old_members else set()
    old_gsm_membership_missing = sorted(old_roster - set(old_members))
    assert old_gsm_membership_missing == ["GSE301966", "GSE328870"]
    old_relation_manifest = {
        r["gse_accession"]: r for r in read_tsv(HERE / "old_roster_relation_source_manifest.tsv")
    }
    assert len(old_relation_manifest) == len(old_roster) == 1000
    assert old_relation_manifest["GSE301966"]["status"] == "SOURCE_UNAVAILABLE"
    assert old_relation_manifest["GSE328870"]["status"] == "OK"
    assert old_relation_manifest["GSE328870"]["target_series_relation_count"] == "0"
    old_edges = read_tsv(HERE / "old_roster_direct_relation_edges.tsv")

    assert len(ledger) == len({r["gse_accession"] for r in ledger})
    assert set(source_manifest) == {r["gse_accession"] for r in ledger}
    assert set(frames).issuperset(source_manifest)
    old_hash = sha256(HERE / "old_cohort_gsm_membership.tsv.gz")
    observed_candidate_old_edges = 0
    for row in ledger:
        edge = json.loads(row["old_direct_family_edges_json"])
        if isinstance(edge, dict):
            observed_candidate_old_edges += len(edge.get("candidate_to_old", []))
            observed_candidate_old_edges += len(edge.get("old_to_candidate", []))
    cached = {}
    candidate_rows = []
    old_excluded = []
    pair_conflicts = []
    kept = []

    for row in ledger:
        accession = row["gse_accession"]
        manifest = source_manifest[accession]
        assert manifest["status"] == row["source_status"] == "OK", accession
        assert manifest["membership_status"] == row["membership_status"] == "EXACT", accession
        assert manifest["source_sha256"] == row["source_sha256"], accession
        extract_path = source_root / manifest["extract_path"]
        assert sha256(source_root / manifest["raw_path"]) == manifest["source_sha256"], accession
        extract = json.loads(extract_path.read_text(encoding="utf-8"))
        members = {s["accession"] for s in extract["sample_entities"]}
        assert len(members) == int(manifest["sample_entity_count"])
        assert len(members) == int(manifest["declared_gsm_count"])
        edges = relation_edges(extract, accession, manifest["source_sha256"])
        cached[accession] = {
            "members": members,
            "edges": edges,
            "source_sha256": manifest["source_sha256"],
        }
        if row["category"] not in ("A", "B"):
            continue
        rank_value = frames[accession].get(f"{row['category']}_order_rank", "")
        if not rank_value:
            continue
        rank = int(rank_value)
        rank_done = a_done if row["category"] == "A" else b_done
        if rank > rank_done:
            continue
        event = 2 * rank - (1 if row["category"] == "A" else 0)
        # This ledger evidence is exact even when a cross-frame hit was first
        # retrieved in the other stream. Only the evidence-matching rank counts.
        primary = json.loads(row["primary_bulk_gsm_ids_json"])
        if not primary:
            raise ValueError(f"positive {accession} has no exact primary GSM")
        related_to_old = [
            edge for edge in edges if edge["related_gse"] in old_roster
        ]
        old_to_candidate = [
            edge for edge in old_edges if edge["related_gse"] == accession
        ]
        shared_old = members & old_gsms
        is_old = (
            accession in old_roster or bool(shared_old) or
            bool(related_to_old) or bool(old_to_candidate)
        )
        item = {
            "gse_accession": accession,
            "category": row["category"],
            "stratum_rank": rank,
            "matching_event": event,
            "source_sha256": manifest["source_sha256"],
            "primary_gsm_count": len(primary),
            "secondary_gsm_count": len(json.loads(row["secondary_assay_gsm_ids_json"])),
            "old_shared_gsm_count": len(shared_old),
            "old_direct_relation_edges": len(related_to_old) + len(old_to_candidate),
        }
        if is_old:
            old_excluded.append(item)
            continue

        conflicts = []
        for earlier in kept:
            prior = cached[earlier["gse_accession"]]
            shared = sorted(members & prior["members"])
            rels = [e for e in edges if e["related_gse"] == earlier["gse_accession"]]
            rels += [e for e in prior["edges"] if e["related_gse"] == accession]
            if shared or rels:
                conflicts.append((earlier, shared, rels))
        if conflicts:
            for earlier, shared, rels in conflicts:
                pair_conflicts.append({
                    "candidate_left_gse": earlier["gse_accession"],
                    "candidate_right_gse": accession,
                    "left_event": earlier["matching_event"],
                    "right_event": event,
                    "priority_winner": earlier["gse_accession"],
                    "priority_loser": accession,
                    "shared_gsm_ids": shared,
                    "relation_edges": rels,
                })
            continue
        kept.append(item)

    expected_old = {
        r["gse_accession"] for r in ledger
        if r["gse_accession"] in {"GSE245651", "GSE118252", "GSE296212", "GSE246226", "GSE304911"}
    }
    assert {x["gse_accession"] for x in old_excluded} == expected_old
    prior_pair_losers = {r["priority_loser"] for r in read_tsv(HERE / "candidate_pair_conflicts.tsv")}
    assert {x["priority_loser"] for x in pair_conflicts} == prior_pair_losers

    selected = []
    quota_crossings = {}
    available = {}
    for category, done in (("A", a_done), ("B", b_done)):
        group = sorted((x for x in kept if x["category"] == category),
                       key=lambda x: (x["matching_event"], x["gse_accession"]))
        assert len(group) >= args.quota, (category, len(group))
        available[category] = len(group)
        cutoff = group[args.quota - 1]
        quota_crossings[category] = {
            "accession": cutoff["gse_accession"],
            "rank": cutoff["stratum_rank"],
            "matching_event": cutoff["matching_event"],
        }
        for i, item in enumerate(group[:args.quota], 1):
            selected.append({**item, "selection_position": i})
    selected.sort(key=lambda x: (x["matching_event"], x["category"], x["gse_accession"]))
    assert len(selected) == 2 * args.quota
    assert len({x["gse_accession"] for x in selected}) == len(selected)
    cutoff_event = max(x["matching_event"] for x in quota_crossings.values())

    cohort_fields = [
        "selection_event_order", "selection_position", "stratum", "stratum_rank",
        "gse_accession", "source_sha256", "primary_gsm_count",
        "secondary_gsm_count", "old_shared_gsm_count", "old_direct_relation_edges",
    ]
    roster_path = out_dir / "candidate_cohort.tsv"
    with roster_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=cohort_fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for item in selected:
            writer.writerow({
                "selection_event_order": item["matching_event"],
                "selection_position": item["selection_position"],
                "stratum": item["category"],
                "stratum_rank": item["stratum_rank"],
                "gse_accession": item["gse_accession"],
                "source_sha256": item["source_sha256"],
                "primary_gsm_count": item["primary_gsm_count"],
                "secondary_gsm_count": item["secondary_gsm_count"],
                "old_shared_gsm_count": item["old_shared_gsm_count"],
                "old_direct_relation_edges": item["old_direct_relation_edges"],
            })

    category_counts = collections.Counter(r["category"] for r in ledger)
    manifest_sha = sha256(source_root / "family_soft_source_manifest.tsv")
    integrity = {
        "record": "Issue #28 Stage A independent roster reconciliation",
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "candidate_roster_status": "PROPOSED_PENDING_OWNER_REVIEW",
        "method_freeze_sha256": sha256(HERE / "method_freeze.json"),
        "candidate_frame_sha256": sha256(HERE / "candidate_frames.tsv.gz"),
        "accepted_v1_6_1_roster_sha256": sha256(REPO / "validation/cohort_manifest.tsv"),
        "old_gsm_membership_sha256": old_hash,
        "old_gsm_membership_accession_count": len(old_members),
        "old_gsm_membership_missing_accessions": old_gsm_membership_missing,
        "old_roster_relation_source_manifest_sha256": sha256(HERE / "old_roster_relation_source_manifest.tsv"),
        "screening_decisions_sha256": sha256(HERE / "screening_decisions.tsv"),
        "roster_builder_code_sha256": sha256(pathlib.Path(__file__).resolve()),
        "candidate_source_manifest_sha256": manifest_sha,
        "candidate_source_root": str(source_root),
        "screened_event_cutoff": args.as_of_event,
        "screened_a_rank": a_done,
        "screened_b_rank": b_done,
        "screened_unique_sources": len(ledger),
        "source_status_counts": dict(collections.Counter(r["source_status"] for r in ledger)),
        "membership_status_counts": dict(collections.Counter(r["membership_status"] for r in ledger)),
        "decision_category_counts": dict(category_counts),
        "independent_positive_counts_after_old_and_pair_reconciliation": {
            "A": available["A"], "B": available["B"]
        },
        "quota": {"A": args.quota, "B": args.quota, "selected_total": len(selected)},
        "quota_crossing_by_matching_event": quota_crossings,
        "candidate_roster_sha256": sha256(roster_path),
        "candidate_roster_rows": len(selected),
        "selected_by_stratum": dict(collections.Counter(x["category"] for x in selected)),
        "old_roster_excluded_positive_candidates": old_excluded,
        "old_roster_excluded_candidate_count": len(old_excluded),
        "old_overlap_candidate_accessions": sorted({
            r["gse_accession"] for r in ledger if int(r["old_shared_gsm_count"]) > 0
        }),
        "old_direct_relation_edge_count": observed_candidate_old_edges,
        "new_pairwise_loser_accessions": sorted({x["priority_loser"] for x in pair_conflicts}),
        "new_pairwise_conflict_edge_count": len(pair_conflicts),
        "candidate_old_gsm_overlap_edges_sha256": sha256(HERE / "candidate_old_gsm_overlap_edges.tsv"),
        "candidate_old_family_relation_edges_sha256": sha256(HERE / "candidate_old_family_relation_edges.tsv"),
        "candidate_pair_conflicts_sha256": sha256(HERE / "candidate_pair_conflicts.tsv"),
        "screened_after_b_quota_crossing": [
            {"gse_accession": x["gse_accession"], "rank": x["stratum_rank"], "event": x["matching_event"]}
            for x in sorted(kept, key=lambda x: x["matching_event"])
            if x["category"] == "B" and x["matching_event"] > cutoff_event
        ],
        "conditional_old_family_limit": {
            "owner_direction": "Proceed with a conditional roster and state the limitation explicitly.",
            "old_gsm_membership_missing_accessions": old_gsm_membership_missing,
            "family_soft_unavailable_accessions": [
                accession for accession, row in sorted(old_relation_manifest.items())
                if row["status"] == "SOURCE_UNAVAILABLE"
            ],
            "family_soft_available_without_gsm_membership": ["GSE328870"],
            "old_roster_size": 1000,
            "old_gsm_membership_accession_count": len(old_members),
            "old_family_soft_successful_sources": 999,
            "old_family_soft_direct_relation_edges_from_available_sources": 340,
            "effect": "GSE301966 remains in the accepted v1.6.1 roster but its Family SOFT request returned 404 and the frozen old GSM membership input has no rows for it. GSE328870 also remains in the accepted roster; its retrieved Family SOFT record contains no GSM sample entities and no relation entries, and the frozen old GSM input has no rows for it. Therefore exact old-GSM overlap independence is unresolved for these two historical identities. Proceed only with the explicit conditional limitation; do not claim a complete historical family/GSM independence census.",
        },
        "acceptance_boundary": "This is a proposed Stage A roster. Owner review in Issue #28 is still required; no Stage B, reference construction, product evaluation, merge, tag, or release is implied.",
    }
    integrity_path = out_dir / "candidate_roster_build.json"
    integrity_path.write_text(json.dumps(integrity, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    checksum_path = out_dir / "candidate_cohort.sha256"
    checksum_path.write_text(
        f"{integrity['candidate_roster_sha256']}  candidate_cohort.tsv\n"
        f"{sha256(integrity_path)}  candidate_roster_build.json\n",
        encoding="ascii",
    )
    print(json.dumps({
        "roster": str(roster_path),
        "integrity": str(integrity_path),
        "candidate_roster_sha256": integrity["candidate_roster_sha256"],
        "selected": integrity["selected_by_stratum"],
        "independent_positive": integrity["independent_positive_counts_after_old_and_pair_reconciliation"],
        "crossings": quota_crossings,
        "old_exclusions": len(old_excluded),
        "pair_losers": sorted({x["priority_loser"] for x in pair_conflicts}),
    }, indent=2))


if __name__ == "__main__":
    main()
