#!/usr/bin/env python3
"""Derive accession-level SRA XML availability from the saved request journal."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


FIELDS = ["srx_accession", "relation_observation_count", "gse_accession_count", "gsm_accession_count",
          "experiment_xml_state", "exact_esearch_state", "exact_esearch_response_sha256",
          "exact_esearch_response_path", "exact_experiment_response_sha256", "exact_experiment_response_path"]


def digest_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def body_bytes(root: Path, row: dict) -> bytes:
    rel = row.get("response_path", "")
    return gzip.open(root / rel, "rb").read() if rel and (root / rel).exists() else b""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--relations", type=Path, required=True)
    ap.add_argument("--evidence-root", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    relations = read_tsv(args.relations)
    rels: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in relations:
        rels[row["srx_accession"]].append(row)
    facts = read_tsv(args.evidence_root / "experiment_facts.tsv")
    fact_accessions: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in facts:
        fact_accessions[row["srx_accession"]].append(row)
    requests = [json.loads(line) for line in (args.evidence_root / "request_journal.jsonl").open(encoding="utf-8")]
    request_by_accession: dict[str, list[dict]] = defaultdict(list)
    for row in requests:
        for accession in row.get("requested_accessions", []):
            request_by_accession[accession.upper()].append(row)

    output_rows = []
    counts = Counter()
    for accession in sorted(rels):
        accession_requests = request_by_accession[accession]
        esearch_rows = [r for r in accession_requests if r.get("request_kind") == "esearch"]
        esearch_state = "NOT_QUERIED"
        esearch_evidence = None
        for row in reversed(esearch_rows):
            body = body_bytes(args.evidence_root, row)
            try:
                result = json.loads(body).get("esearchresult", {})
                if row.get("request_parameters", {}).get("term", "") == f"{accession}[Accession]":
                    esearch_evidence = row
                    esearch_state = "EXACT_ACCESSION_PRESENT" if result.get("count") == "1" else (
                        "EXACT_ACCESSION_ABSENT" if result.get("count") == "0" else "ESEARCH_UNRESOLVED")
                    break
            except (json.JSONDecodeError, AttributeError, TypeError):
                continue

        exact_xml_evidence = None
        not_public = False
        for row in reversed([r for r in accession_requests if r.get("request_kind") == "efetch"]):
            params = row.get("request_parameters", {})
            if params.get("id", "").upper() != accession and not row.get("request_id", "").startswith(f"efetch_uid_{accession}"):
                continue
            exact_xml_evidence = row
            body = body_bytes(args.evidence_root, row).decode("utf-8", errors="replace")
            if f"SRA Experiment {accession} is not public" in body:
                not_public = True
                break

        if fact_accessions.get(accession):
            xml_state = "EXACT_EXPERIMENT_XML_PRESENT"
            fact = fact_accessions[accession][0]
            exact_xml_evidence = {"response_sha256": fact["response_sha256"],
                                  "response_path": fact["response_path"], "request_id": fact["batch_id"]}
        elif not_public:
            xml_state = "EXACT_EXPERIMENT_NOT_PUBLIC"
        elif esearch_state == "EXACT_ACCESSION_ABSENT":
            xml_state = "EXACT_ACCESSION_NOT_FOUND"
        else:
            xml_state = "EXACT_EXPERIMENT_QUERY_UNRESOLVED"
        edge_rows = rels[accession]
        output_rows.append({
            "srx_accession": accession,
            "relation_observation_count": len(edge_rows),
            "gse_accession_count": len({r["gse_accession"] for r in edge_rows}),
            "gsm_accession_count": len({r["gsm_accession"] for r in edge_rows}),
            "experiment_xml_state": xml_state,
            "exact_esearch_state": esearch_state,
            "exact_experiment_response_sha256": (exact_xml_evidence or {}).get("response_sha256", "NO_RESPONSE_CAPTURED"),
            "exact_experiment_response_path": (exact_xml_evidence or {}).get("response_path", "NO_RESPONSE_FILE"),
            "exact_esearch_response_sha256": (esearch_evidence or {}).get("response_sha256", "NO_RESPONSE_CAPTURED"),
            "exact_esearch_response_path": (esearch_evidence or {}).get("response_path", "NO_RESPONSE_FILE"),
        })
        counts[xml_state] += 1
        counts[f"ESearch:{esearch_state}"] += 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(output_rows)
    summary = {
        "relations_sha256": digest_file(args.relations),
        "request_journal_sha256": digest_file(args.evidence_root / "request_journal.jsonl"),
        "experiment_facts_sha256": digest_file(args.evidence_root / "experiment_facts.tsv"),
        "accession_status_sha256": digest_file(args.output),
        "relation_observation_count": len(relations),
        "unique_srx_count": len(rels),
        "status_counts": dict(sorted(counts.items())),
    }
    args.output.with_suffix(".summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
