#!/usr/bin/env python3
"""Render contact-free review briefs from the frozen GEO Family SOFT extracts."""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys


def join_values(fields: dict, names: tuple[str, ...]) -> str:
    values = []
    for name in names:
        values.extend(fields.get(name, []))
    return " | ".join(dict.fromkeys(x.strip() for x in values if x.strip()))


def clip(text: str, limit: int = 1200) -> dict:
    return {"text": text[:limit], "truncated": len(text) > limit}


def brief(record: dict) -> dict:
    series = record["target_series"]
    series_fields = series.get("fields", {})
    samples = record.get("sample_entities", [])
    groups = collections.defaultdict(list)
    for sample in samples:
        fields = sample.get("fields", {})
        signature = tuple(join_values(fields, (name,)) for name in (
            "library_strategy", "library_source", "library_selection", "molecule_ch1"
        ))
        groups[signature].append(sample)
    compact_groups = []
    for signature, members in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        titles = []
        sources = []
        protocols = []
        characteristics = []
        ids = []
        for member in members:
            f = member.get("fields", {})
            ids.append(member["accession"])
            title = join_values(f, ("title",))
            if title and title not in titles:
                titles.append(title)
            source = join_values(f, ("source_name_ch1",))
            if source and source not in sources:
                sources.append(source)
            protocol = join_values(f, ("extract_protocol_ch1", "growth_protocol_ch1", "treatment_protocol_ch1", "label_protocol_ch1"))
            if protocol and protocol not in protocols:
                protocols.append(protocol)
            char = join_values(f, ("characteristics_ch1",))
            if char and char not in characteristics:
                characteristics.append(char)
        compact_groups.append({
            "member_count": len(members),
            "member_gsms": sorted(ids),
            "library_strategy": signature[0],
            "library_source": signature[1],
            "library_selection": signature[2],
            "molecule": signature[3],
            "sample_title_examples": [clip(x, 320) for x in titles[:6]],
            "source_name_examples": [clip(x, 320) for x in sources[:4]],
            "protocol_examples": [clip(x, 900) for x in protocols[:4]],
            "characteristics_examples": [clip(x, 500) for x in characteristics[:4]],
        })
    return {
        "gse_accession": record["requested_gse"],
        "source_sha256": record.get("source", {}).get("source_sha256", ""),
        "membership_status": record.get("membership_status", "NOT_RETAINED"),
        "series_declared_gsm_count": record.get("series_declared_sample_count", 0),
        "sample_entity_count": record.get("sample_entity_count", 0),
        "missing_declared_gsms": record.get("declared_sample_entity_missing", []),
        "undeclared_sample_entities": record.get("sample_entity_not_declared", []),
        "series_title": clip(join_values(series_fields, ("title",)), 500),
        "series_summary": clip(join_values(series_fields, ("summary",)), 1800),
        "series_overall_design": clip(join_values(series_fields, ("overall_design",)), 2400),
        "series_types": series_fields.get("type", []),
        "series_relations": series_fields.get("relation", []),
        "member_groups": compact_groups,
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--extract-dir", type=pathlib.Path, required=True)
    p.add_argument("--accession", action="append", default=[])
    p.add_argument("--accession-list", type=pathlib.Path)
    p.add_argument("--output", type=pathlib.Path)
    args = p.parse_args()
    accessions = list(args.accession)
    if args.accession_list:
        accessions.extend(x.strip().upper() for x in args.accession_list.read_text(encoding="utf-8").splitlines() if x.strip())
    accessions = list(dict.fromkeys(x.upper() for x in accessions))
    if not accessions:
        raise SystemExit("provide --accession or --accession-list")
    lines = []
    for acc in accessions:
        path = args.extract_dir / f"{acc}.json"
        obj = json.loads(path.read_text(encoding="utf-8"))
        lines.append(json.dumps(brief(obj), ensure_ascii=False, separators=(",", ":")))
    payload = "\n".join(lines) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
