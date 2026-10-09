#!/usr/bin/env python3
"""Independently rebuild and verify the proposed Issue #28 500+500 roster."""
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
REL_RE = re.compile(r"\b(?:SuperSeries|SubSeries) of:\s*(GSE\d+)\b", re.I)


def digest(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def table(path, compressed=False):
    opener = gzip.open if compressed else open
    with opener(path, "rt", encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-root", type=pathlib.Path, default=DEFAULT_SOURCE_ROOT)
    p.add_argument("--quota", type=int, default=500)
    p.add_argument("--output-dir", type=pathlib.Path, default=HERE)
    args = p.parse_args()
    root = args.source_root.resolve()
    out = args.output_dir.resolve()

    method = json.loads((HERE / "method_freeze.json").read_text(encoding="utf-8"))
    frame_rows = table(HERE / "candidate_frames.tsv.gz", True)
    frames = {r["gse_accession"]: r for r in frame_rows}
    ledger = table(HERE / "screening_decisions.tsv")
    event_rows = table(root / "screening_events.tsv")
    events = [r for r in event_rows if int(r["event_order"]) <= max(int(x["first_screen_event"]) for x in ledger)]
    event_by_gse = {r["gse_accession"]: r for r in events if r["first_screen_event"] == r["event_order"]}
    # The event file includes cross-frame duplicates; the last event fixes the
    # exact frame ranks consumed even when that row is not a first screen.
    final_event = next(r for r in event_rows if int(r["event_order"]) == max(int(x["event_order"]) for x in event_rows if int(x["event_order"]) <= 6160))
    a_done = int(final_event["A_rank_after"])
    b_done = int(final_event["B_rank_after"])
    manifest_rows = table(root / "family_soft_source_manifest.tsv")
    manifest = {r["gse_accession"]: r for r in manifest_rows}
    assert len(ledger) == len({r["gse_accession"] for r in ledger}) == len(manifest)
    assert set(manifest) == set(r["gse_accession"] for r in ledger)
    assert len(event_by_gse) == len(ledger)
    assert json.loads((root / "run_identity.json").read_text()) == {
        "method_freeze_sha256": digest(HERE / "method_freeze.json"),
        "candidate_frames_sha256": digest(HERE / "candidate_frames.tsv.gz"),
    }

    old_gses = {r["gse_accession"] for r in table(REPO / "validation/cohort_manifest.tsv")}
    old_gsm = collections.defaultdict(set)
    for r in table(HERE / "old_cohort_gsm_membership.tsv.gz", True):
        old_gsm[r["gse_accession"]].add(r["gsm_accession"])
    old_gsm_set = set().union(*old_gsm.values()) if old_gsm else set()
    old_edges = table(HERE / "old_roster_direct_relation_edges.tsv")
    old_gsm_membership_missing = sorted(old_gses - set(old_gsm))
    assert old_gsm_membership_missing == ["GSE301966", "GSE328870"]
    old_relation_manifest = {
        r["gse_accession"]: r for r in table(HERE / "old_roster_relation_source_manifest.tsv")
    }
    assert len(old_relation_manifest) == len(old_gses) == 1000
    assert old_relation_manifest["GSE301966"]["status"] == "SOURCE_UNAVAILABLE"
    assert old_relation_manifest["GSE328870"]["status"] == "OK"
    assert old_relation_manifest["GSE328870"]["target_series_relation_count"] == "0"
    old_relation_summary = json.loads((HERE / "old_roster_relation_summary.json").read_text(encoding="utf-8"))
    old_raw_root = pathlib.Path(old_relation_summary["raw_source_directory"])
    gse328870_raw = old_raw_root / "raw_family_soft" / "GSE328870_family.soft.gz"
    assert digest(gse328870_raw) == old_relation_manifest["GSE328870"]["source_sha256"]
    with gzip.open(gse328870_raw, "rt", encoding="utf-8", errors="replace") as stream:
        gse328870_soft = stream.read()
    assert not re.search(r"(?m)^!Series_sample_id\s*=", gse328870_soft)
    assert not re.search(r"(?m)^\^SAMPLE\s*=", gse328870_soft)
    assert not re.search(r"(?m)^!Series_relation\s*=", gse328870_soft)
    old_relation_summary = json.loads((HERE / "old_roster_relation_summary.json").read_text(encoding="utf-8"))
    old_raw_root = pathlib.Path(old_relation_summary["raw_source_directory"])
    gse328870_raw = old_raw_root / "raw_family_soft" / "GSE328870_family.soft.gz"
    assert digest(gse328870_raw) == old_relation_manifest["GSE328870"]["source_sha256"]
    with gzip.open(gse328870_raw, "rt", encoding="utf-8", errors="replace") as stream:
        gse328870_soft = stream.read()
    assert not re.search(r"(?m)^!Series_sample_id\s*=", gse328870_soft)
    assert not re.search(r"(?m)^\^SAMPLE\s*=", gse328870_soft)

    positive = []
    old_excluded = []
    pair_losers = []
    accepted = []
    source_statuses = collections.Counter()
    membership_statuses = collections.Counter()
    decision_counts = collections.Counter()
    old_overlap_rows = []
    candidate_old_relation_count = 0

    # This verifier uses a fresh source read and recomputes identity and
    # dependence; it does not consume the builder's intermediate report.
    extracted = {}
    for row in ledger:
        acc = row["gse_accession"]
        m = manifest[acc]
        source_statuses[m["status"]] += 1
        membership_statuses[m["membership_status"]] += 1
        decision_counts[row["category"]] += 1
        assert m["status"] == row["source_status"] == "OK"
        assert m["membership_status"] == row["membership_status"] == "EXACT"
        assert m["source_sha256"] == row["source_sha256"]
        raw = root / m["raw_path"]
        assert raw.stat().st_size == int(m["compressed_bytes"])
        assert digest(raw) == m["source_sha256"]
        obj = json.loads((root / m["extract_path"]).read_text(encoding="utf-8"))
        members = {s["accession"] for s in obj["sample_entities"]}
        assert len(members) == int(m["series_declared_sample_count"] if "series_declared_sample_count" in m else m["declared_gsm_count"])
        assert len(members) == int(m["sample_entity_count"])
        relation_old = []
        relation_current = []
        for relation in obj.get("target_series", {}).get("fields", {}).get("relation", []):
            match = REL_RE.search(relation)
            if not match:
                continue
            related = match.group(1).upper()
            edge = {"source": acc, "related": related, "text": relation}
            relation_current.append(edge)
            if related in old_gses:
                relation_old.append(edge)
        candidate_old_relation_count += len(relation_old)
        reverse_old = [x for x in old_edges if x["related_gse"] == acc]
        shared = members & old_gsm_set
        for old_acc in old_gsm:
            for gsm in sorted(members & old_gsm[old_acc]):
                old_overlap_rows.append((acc, old_acc, gsm))
        extracted[acc] = {
            "members": members,
            "relations": relation_current,
            "source_sha": m["source_sha256"],
        }
        if row["category"] not in ("A", "B"):
            continue
        rank_txt = frames[acc].get(row["category"] + "_order_rank", "")
        if not rank_txt:
            continue
        rank = int(rank_txt)
        if rank > (a_done if row["category"] == "A" else b_done):
            continue
        assert json.loads(row["primary_bulk_gsm_ids_json"]), f"empty primary GSM roster: {acc}"
        assert set(json.loads(row["primary_bulk_gsm_ids_json"])).issubset(members), acc
        item = {
            "gse_accession": acc,
            "category": row["category"],
            "rank": rank,
            "event": 2 * rank - (1 if row["category"] == "A" else 0),
            "source_sha256": m["source_sha256"],
            "primary_count": len(json.loads(row["primary_bulk_gsm_ids_json"])),
            "secondary_count": len(json.loads(row["secondary_assay_gsm_ids_json"])),
        }
        if acc in old_gses or shared or relation_old or reverse_old:
            old_excluded.append(item)
            continue
        collisions = []
        for prior in accepted:
            prior_extract = extracted[prior["gse_accession"]]
            common = members & prior_extract["members"]
            rel = [x for x in relation_current if x["related"] == prior["gse_accession"]]
            rel += [x for x in prior_extract["relations"] if x["related"] == acc]
            if common or rel:
                collisions.append(prior)
        if collisions:
            pair_losers.append((item, collisions))
            continue
        accepted.append(item)
        positive.append(item)

    independent = {}
    crossings = {}
    expected = []
    for label in ("A", "B"):
        group = sorted((x for x in positive if x["category"] == label), key=lambda x: (x["event"], x["gse_accession"]))
        assert len(group) >= args.quota
        independent[label] = len(group)
        edge = group[args.quota - 1]
        crossings[label] = {"gse_accession": edge["gse_accession"], "rank": edge["rank"], "matching_event": edge["event"]}
        expected.extend((label, i, item) for i, item in enumerate(group[:args.quota], 1))
    expected.sort(key=lambda x: (x[2]["event"], x[0], x[2]["gse_accession"]))
    observed = table(out / "candidate_cohort.tsv")
    observed_keys = [(r["stratum"], int(r["selection_position"]), r["gse_accession"], int(r["stratum_rank"]), int(r["selection_event_order"]), r["source_sha256"]) for r in observed]
    expected_keys = [(label, pos, item["gse_accession"], item["rank"], item["event"], item["source_sha256"]) for label, pos, item in expected]
    assert observed_keys == expected_keys
    assert len(observed) == 2 * args.quota
    assert len({r["gse_accession"] for r in observed}) == 2 * args.quota
    selected_accessions = {r["gse_accession"] for r in observed}
    assert not (selected_accessions & {r["gse_accession"] for r in old_excluded})
    assert not (selected_accessions & {x[0]["gse_accession"] for x in pair_losers})

    integrity = {
        "record": "Issue #28 Stage A independent integrity verification",
        "verified_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "candidate_roster_status": "PROPOSED_PENDING_OWNER_REVIEW",
        "method_freeze_sha256": digest(HERE / "method_freeze.json"),
        "candidate_frames_sha256": digest(HERE / "candidate_frames.tsv.gz"),
        "old_roster_sha256": digest(REPO / "validation/cohort_manifest.tsv"),
        "old_gsm_membership_sha256": digest(HERE / "old_cohort_gsm_membership.tsv.gz"),
        "old_gsm_membership_accession_count": len(old_gsm),
        "old_gsm_membership_missing_accessions": old_gsm_membership_missing,
        "old_roster_relation_source_manifest_sha256": digest(HERE / "old_roster_relation_source_manifest.tsv"),
        "screening_decisions_sha256": digest(HERE / "screening_decisions.tsv"),
        "roster_verifier_code_sha256": digest(pathlib.Path(__file__).resolve()),
        "old_direct_relation_edges_sha256": digest(HERE / "old_roster_direct_relation_edges.tsv"),
        "candidate_old_gsm_overlap_edges_sha256": digest(HERE / "candidate_old_gsm_overlap_edges.tsv"),
        "candidate_old_family_relation_edges_sha256": digest(HERE / "candidate_old_family_relation_edges.tsv"),
        "candidate_pair_conflicts_sha256": digest(HERE / "candidate_pair_conflicts.tsv"),
        "candidate_source_root": str(root),
        "candidate_source_manifest_sha256": digest(root / "family_soft_source_manifest.tsv"),
        "screening_events_sha256": digest(root / "screening_events.tsv"),
        "screened_unique_sources": len(ledger),
        "screened_events": int(final_event["event_order"]),
        "screened_frame_ranks": {"A": a_done, "B": b_done},
        "source_status_counts": dict(source_statuses),
        "membership_status_counts": dict(membership_statuses),
        "decision_category_counts": dict(decision_counts),
        "independent_positive_counts_after_recomputed_old_and_pair_exclusions": independent,
        "old_positive_exclusion_count": len(old_excluded),
        "old_overlap_candidate_accession_count": len({x[0] for x in old_overlap_rows}),
        "old_shared_gsm_edge_count": len(old_overlap_rows),
        "candidate_to_old_direct_relation_edge_count": candidate_old_relation_count,
        "old_to_candidate_direct_relation_edge_count": sum(1 for x in old_edges if x["related_gse"] in {r["gse_accession"] for r in ledger}),
        "new_pairwise_loser_count": len(pair_losers),
        "new_pairwise_loser_accessions": sorted(x[0]["gse_accession"] for x in pair_losers),
        "quota": {"A": args.quota, "B": args.quota, "total": 2 * args.quota},
        "quota_crossings": crossings,
        "candidate_roster_sha256": digest(out / "candidate_cohort.tsv"),
        "candidate_roster_rows": len(observed),
        "selected_counts": dict(collections.Counter(r["stratum"] for r in observed)),
        "selected_membership_and_source_identity_verified": True,
        "selected_cross_roster_gsm_or_direct_relation_conflicts": 0,
        "conditional_old_family_limit": {
            "owner_direction": "Conditional roster with explicit limitation.",
            "old_gsm_membership_missing_accessions": old_gsm_membership_missing,
            "family_soft_unavailable_accessions": sorted(
                accession for accession, row in old_relation_manifest.items()
                if row["status"] == "SOURCE_UNAVAILABLE"
            ),
            "family_soft_available_without_gsm_membership": sorted(
                accession for accession in old_gsm_membership_missing
                if old_relation_manifest[accession]["status"] == "OK"
            ),
            "old_roster_size": 1000,
            "old_gsm_membership_accession_count": len(old_gsm),
            "available_old_family_sources": 999,
            "unavailable_old_family_sources": 1,
            "effect": "GSE301966 remains in the accepted v1.6.1 roster but its Family SOFT request returned 404 and the frozen old GSM membership input has no rows for it. GSE328870 also remains in the accepted roster; its retrieved Family SOFT contains no GSM sample entities and the frozen old GSM input has no rows for it, although its available relation field was reviewed. Exact old-GSM overlap independence is unresolved for these two historical identities. Proceed only with the explicit conditional limitation; do not claim a complete historical family/GSM independence census.",
        },
        "acceptance_boundary": "Proposed Stage A roster only; Owner review in Issue #28 remains outstanding. No Stage B, reference construction, product evaluation, merge, tag, or release is implied.",
    }
    path = out / "independent_integrity.json"
    path.write_text(json.dumps(integrity, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    checksum = out / "candidate_cohort.sha256"
    checksum.write_text(
        f"{integrity['candidate_roster_sha256']}  candidate_cohort.tsv\n"
        f"{digest(path)}  independent_integrity.json\n"
        f"{digest(out / 'candidate_roster_build.json')}  candidate_roster_build.json\n",
        encoding="ascii",
    )
    print(json.dumps({
        "verified_roster_sha256": integrity["candidate_roster_sha256"],
        "rows": integrity["candidate_roster_rows"],
        "selected_counts": integrity["selected_counts"],
        "independent_counts": independent,
        "quota_crossings": crossings,
        "old_exclusions": len(old_excluded),
        "new_pair_losers": integrity["new_pairwise_loser_accessions"],
        "old_family_edges": [integrity["candidate_to_old_direct_relation_edge_count"], integrity["old_to_candidate_direct_relation_edge_count"]],
    }, indent=2))


if __name__ == "__main__":
    main()
