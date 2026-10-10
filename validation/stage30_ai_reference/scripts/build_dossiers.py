#!/usr/bin/env python3
"""Stage #30 AI review dossier builder.

Builds compact, anchor-stable review dossiers for one GSE per file from the
retained official sources. Evidence anchors:

  S:<series_field>:<line>          GEO Series field occurrence
  G:<GSM>.<field>:<line>           GEO GSM field occurrence
  X:<SRX>.<FIELD>                  SRA experiment XML field
  X:<SRX>.STATUS                   SRA exact-accession resolution state
  E:<SRX>                          ENA experiment/run summary
  E:<SRX>.<run>.<field>            ENA per-run field

This script only reads captured official sources; it never fetches.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import sys
import time
from pathlib import Path

csv.field_size_limit(10**9)

SERIES_FIELDS = {
    "Series_title": "title",
    "Series_type": "type",
    "Series_summary": "summary",
    "Series_overall_design": "overall_design",
    "Series_relation": "relation",
}
GSM_FIELDS = {
    "Sample_title": "title",
    "Sample_source_name_ch1": "source",
    "Sample_organism_ch1": "organism",
    "Sample_molecule_ch1": "molecule",
    "Sample_characteristics_ch1": "char",
    "Sample_extract_protocol_ch1": "extract",
    "Sample_description": "desc",
    "Sample_growth_protocol_ch1": "growth",
    "Sample_treatment_protocol_ch1": "treat",
    "Sample_instrument_model": "instrument",
    "Sample_library_strategy": "libstrat",
    "Sample_library_source": "libsrc",
    "Sample_library_selection": "libsel",
    "Sample_platform_id": "platform",
    "Sample_relation": "relation",
}
XML_FIELDS = {
    "TITLE": "TITLE",
    "DESIGN/DESIGN_DESCRIPTION": "DESIGN",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_STRATEGY": "STRATEGY",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SOURCE": "SOURCE",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SELECTION": "SELECTION",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_LAYOUT": "LAYOUT",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_CONSTRUCTION_PROTOCOL": "CONSTRUCTION",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_NAME": "NAME",
}
CAPS = {
    "summary": 2000,
    "overall_design": 2000,
    "extract": 1200,
    "desc": 800,
    "growth": 800,
    "treat": 800,
    "CONSTRUCTION": 1200,
    "DESIGN": 1200,
}


def short(value: str, cap: int) -> str:
    value = " ".join(value.split())
    if len(value) > cap:
        return value[:cap] + f" ...[TRUNCATED {len(value)} chars; full value in source]"
    return value


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_geo_fields(path: Path, snapshot: str, wanted_gse: set[str] | None):
    """Return {gse: {'series': {field: [(occ,line,value)]}, 'gsm': {gsm: {'fields': {field: [(occ,line,value)]}, 'sha': str, 'retrieved': str}}, 'sha': str, 'retrieved': str}}"""
    data: dict = {}
    with gzip.open(path, "rt") as fh:
        for line in fh:
            obj = json.loads(line)
            if obj["snapshot_id"] != snapshot:
                continue
            gse = obj["gse_accession"]
            if wanted_gse is not None and gse not in wanted_gse:
                continue
            rec = data.setdefault(
                gse,
                {"series": {}, "gsm": {}, "sha": obj["source_sha256"], "retrieved": obj["source_retrieved_utc"], "source_path": obj["source_path"]},
            )
            field = obj["field"]
            if obj["entity_type"] == "SERIES":
                key = SERIES_FIELDS.get(field)
                if key:
                    rec["series"].setdefault(key, []).append((obj["field_occurrence"], obj["line_number"], obj["value"]))
            else:
                gsm = obj["entity_accession"]
                grec = rec["gsm"].setdefault(gsm, {"fields": {}, "sha": obj["source_sha256"], "retrieved": obj["source_retrieved_utc"]})
                key = GSM_FIELDS.get(field)
                if key:
                    grec["fields"].setdefault(key, []).append((obj["field_occurrence"], obj["line_number"], obj["value"]))
    return data


def load_membership(path: Path, snapshot: str, wanted_gse: set[str] | None):
    out: dict = {}
    with open(path) as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        for row in rd:
            if row["snapshot_id"] != snapshot:
                continue
            gse = row["gse_accession"]
            if wanted_gse is not None and gse not in wanted_gse:
                continue
            out.setdefault(gse, []).append((row["gsm_accession"], row["membership_state"], row["declared_occurrence_count"], row["parsed_sample_entity_count"]))
    return out


def load_relations(path: Path, wanted_gse: set[str] | None):
    out: dict = {}
    with open(path) as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        for row in rd:
            gse = row["gse_accession"]
            if wanted_gse is not None and gse not in wanted_gse:
                continue
            out.setdefault((gse, row["gsm_accession"]), []).append((row["srx_accession"], row["line_number"], row["source_sha256"], row["field"]))
    return out


def load_sra_facts(path: Path, wanted_srx: set[str]):
    facts: dict = {}
    with open(path) as fh:
        rd = csv.reader(fh, delimiter="\t")
        header = next(rd)
        idx = {name: i for i, name in enumerate(header)}
        for row in rd:
            srx = row[idx["srx_accession"]]
            if srx not in wanted_srx:
                continue
            field_path = row[idx["field_path"]]
            key = XML_FIELDS.get(field_path)
            if not key and field_path.endswith("/INSTRUMENT_MODEL") and field_path.startswith("PLATFORM/"):
                # The SRA extractor records the platform-specific dynamic path
                # PLATFORM/<PLATFORM_TYPE>/INSTRUMENT_MODEL; map it to the same
                # INSTRUMENT anchor used for the dossier (exact-SRX scoped).
                key = "INSTRUMENT"
            if not key:
                continue
            facts.setdefault(srx, {}).setdefault(key, []).append((row[idx["value"]], row[idx["response_sha256"]]))
    return facts


def load_sra_status(path: Path, wanted_srx: set[str]):
    out = {}
    with open(path) as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        for row in rd:
            if row["srx_accession"] in wanted_srx:
                out[row["srx_accession"]] = row
    return out


def load_ena(path: Path, wanted_srx: set[str]):
    out: dict = {}
    with open(path) as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        for row in rd:
            srx = row["experiment_accession"]
            if srx not in wanted_srx:
                continue
            out.setdefault(srx, []).append(row)
    return out


def write_dossier(gse, rec, members, rels, facts, status, ena, cohort_row, out_path: Path, generated: str, snapshot: str = "STAGE_B_CURRENT"):
    lines = []
    add = lines.append
    gsha = rec["sha"]
    add(f"DOSSIER {gse}")
    add(f"snapshot: {snapshot}")
    add(f"geo_source_path: {rec['source_path']}")
    add(f"geo_source_sha256: {gsha}")
    add(f"geo_retrieved_utc: {rec['retrieved']}")
    if cohort_row:
        add(f"stage_a_stratum: {cohort_row.get('stratum','')}  selection_position: {cohort_row.get('selection_position','')}  selection_event_order: {cohort_row.get('selection_event_order','')}")
    n_gsm = len(members)
    srx_set = set()
    for (g, gsm), lst in rels.items():
        if g != gse:
            continue
        for srx, _, _, _ in lst:
            srx_set.add(srx)
    n_srx = len(srx_set)
    add(f"roster_gsm_count: {n_gsm}  qualified_srx_count: {n_srx}  gsm_only: {sum(1 for gsm, *_ in members if not rels.get((gse, gsm)))}")
    add("")
    add("## SERIES")
    series = rec["series"]
    for key in ("title", "type", "summary", "overall_design", "relation"):
        for occ, line, value in series.get(key, []):
            add(f"S:{key}:{line}| {short(value, CAPS.get(key, 3000))}")
    add("")
    add("## MEMBERS")
    for gsm, mstate, dcount, pcount in members:
        add(f"### {gsm} | membership_state={mstate} declared={dcount} parsed={pcount} | gsm_source_sha256={rec['gsm'].get(gsm, {}).get('sha', gsha)}")
        grec = rec["gsm"].get(gsm)
        if not grec:
            add(f"  (no parsed sample fields retained for this GSM)")
        else:
            fields = grec["fields"]
            for key in ("title", "source", "organism", "molecule"):
                for occ, line, value in fields.get(key, []):
                    add(f"  G:{gsm}.{key}:{line}| {short(value, 300)}")
            for key in ("char",):
                for occ, line, value in fields.get(key, []):
                    add(f"  G:{gsm}.{key}:{line}| {short(value, 300)}")
            for key in ("extract", "desc", "growth", "treat"):
                for occ, line, value in fields.get(key, []):
                    add(f"  G:{gsm}.{key}:{line}| {short(value, CAPS.get(key, 800))}")
            lib = []
            for key in ("libstrat", "libsrc", "libsel", "instrument", "platform"):
                vals = fields.get(key, [])
                if vals:
                    lib.append(f"{key}={vals[0][2]}")
            if lib:
                line0 = fields.get("libstrat", fields.get("instrument", [(None, None, None)]))[0][1]
                add(f"  G:{gsm}.geo_lib:{line0}| " + "; ".join(lib))
            rel_list = rels.get((gse, gsm), [])
            if not rel_list:
                add(f"  G:{gsm}.rel| NO_SRX_RELATION")
            for srx, rline, rsha, rfield in sorted(set(rel_list)):
                add(f"  G:{gsm}.rel_sra:{rline}| SRA -> {srx} | {rfield} | geo_sha={rsha[:12]}")
        add("")
    add("## SRX UNITS")
    for srx in sorted(srx_set):
        st = status.get(srx)
        if st:
            sha = st.get("exact_experiment_response_sha256") or ""
            add(f"X:{srx}.STATUS| {st.get('experiment_xml_state','UNKNOWN')} | esearch={st.get('exact_esearch_state','')} | efetch_sha={sha[:12]}")
        f = facts.get(srx)
        if f:
            for key in ("TITLE", "STRATEGY", "SOURCE", "SELECTION", "LAYOUT", "NAME", "INSTRUMENT"):
                for value, rsha in f.get(key, []):
                    add(f"X:{srx}.{key}| {short(value, 400)}")
            for key in ("CONSTRUCTION", "DESIGN"):
                for value, rsha in f.get(key, []):
                    add(f"X:{srx}.{key}| {short(value, CAPS.get(key, 1200))}")
        eruns = ena.get(srx, [])
        if eruns:
            seen = {}
            for row in eruns:
                key = (row["library_strategy"], row["library_source"], row["library_selection"], row["instrument_platform"], row["instrument_model"], row["library_layout"])
                seen.setdefault(key, []).append(row["run_accession"])
            for (strat, src, sel, plat, inst, layout), runs in sorted(seen.items()):
                runlist = ",".join(runs[:4]) + ("..." if len(runs) > 4 else "")
                add(f"E:{srx}| runs={len(runs)} {runlist} | strategy={strat}; source={src}; selection={sel}; platform={plat}; instrument={inst}; layout={layout}")
                for row in eruns:
                    if (row["library_strategy"], row["library_source"], row["library_selection"], row["instrument_platform"], row["instrument_model"], row["library_layout"]) == (strat, src, sel, plat, inst, layout) and len(runs) <= 4:
                        r = row["run_accession"]
                        add(f"E:{srx}.{r}.fields| strategy={row['library_strategy']}; source={row['library_source']}; selection={row['library_selection']}; layout={row['library_layout']}")
        elif st and st["experiment_xml_state"] == "EXACT_EXPERIMENT_NOT_PUBLIC":
            add(f"E:{srx}| NO_ENA_RUN_ROWS")
        else:
            add(f"E:{srx}| NO_ENA_RUN_ROWS")
        add("")
    add(f"generated_utc: {generated}")
    body = "\n".join(lines) + "\n"
    out_path.write_text(body)
    return body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workroot", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference")
    ap.add_argument("--reference-official", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-reference/official")
    ap.add_argument("--stage-b-wt", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage-b-wt")
    ap.add_argument("--cohort", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-v1.6.1/validation/stage_a_cohort/candidate_cohort.tsv")
    ap.add_argument("--geo-fields", default=None, help="override geo_fields.jsonl.gz path")
    ap.add_argument("--membership", default=None, help="override gsm_membership_observations.tsv path")
    ap.add_argument("--relations", default=None, help="override qualified_srx_relations.tsv path")
    ap.add_argument("--status", default=None, help="override sra_accession_status.tsv path (optional)")
    ap.add_argument("--sra-facts", default=None, help="override experiment_facts.tsv path")
    ap.add_argument("--ena", default=None, help="override ena_run_metadata.tsv path")
    ap.add_argument("--cohort-stratum-column", default="stratum", help="column name carrying the stratum in --cohort")
    ap.add_argument("--snapshot", default="STAGE_B_CURRENT")
    ap.add_argument("--out", default=None, help="output dir; default <workroot>/dossiers/original")
    ap.add_argument("--gse", default=None, help="comma-separated subset")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--truncate-scale", type=int, default=1, help="multiplier for field caps; >1 keeps more original text")
    args = ap.parse_args()

    work = Path(args.workroot)
    ref = Path(args.reference_official)
    sbwt = Path(args.stage_b_wt)
    out_root = Path(args.out) if args.out else work / "dossiers" / "original"
    out_root.mkdir(parents=True, exist_ok=True)

    geo_snapshot_dir = ref / "20261009T135259Z"
    geo_fields = Path(args.geo_fields) if args.geo_fields else geo_snapshot_dir / "geo_parsed" / "geo_fields.jsonl.gz"
    membership = Path(args.membership) if args.membership else geo_snapshot_dir / "geo_parsed" / "gsm_membership_observations.tsv"
    relations = Path(args.relations) if args.relations else sbwt / "validation/stage_b_reference/owner_return_01/full_cohort/qualified_srx_relations.tsv"
    status_tsv = Path(args.status) if args.status else sbwt / "validation/stage_b_reference/owner_return_01/full_cohort/sra_accession_status.tsv"
    sra_facts = Path(args.sra_facts) if args.sra_facts else ref / "20261010T024431Z/sra_experiment_xml/full_cohort/experiment_facts.tsv"
    ena_tsv = Path(args.ena) if args.ena else ref / "20261009T141000Z/archive_metadata_reconciled/ena_run_metadata.tsv"
    status_optional = args.status is not None

    wanted = None
    if args.gse:
        wanted = set(args.gse.split(","))
    if args.limit:
        if wanted is None:
            wanted = set()
            with open(args.cohort) as fh:
                rd = csv.DictReader(fh, delimiter="\t")
                for i, row in enumerate(rd):
                    if i >= args.limit:
                        break
                    wanted.add(row["gse_accession"])

    cohort = {}
    with open(args.cohort) as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        for row in rd:
            cohort[row["gse_accession"]] = row

    t0 = time.time()
    print("[1/6] geo_fields...", flush=True)
    geodata = load_geo_fields(geo_fields, args.snapshot, wanted)
    print(f"  gse with fields: {len(geodata)} ({time.time()-t0:.0f}s)", flush=True)
    if wanted:
        missing = sorted(x for x in wanted if x not in geodata)
        if missing:
            print(f"  WARNING gse without fields: {missing[:10]}", flush=True)

    print("[2/6] membership...", flush=True)
    members = load_membership(membership, args.snapshot, wanted)

    print("[3/6] relations...", flush=True)
    rels = load_relations(relations, wanted)
    wanted_srx = {srx for lst in rels.values() for (srx, *_rest) in lst}

    print(f"[4/6] sra facts ({len(wanted_srx)} srx)...", flush=True)
    facts = load_sra_facts(sra_facts, wanted_srx)
    status = load_sra_status(status_tsv, wanted_srx) if status_tsv.exists() else {}

    print("[5/6] ena...", flush=True)
    ena = load_ena(ena_tsv, wanted_srx)

    print("[6/6] writing dossiers...", flush=True)
    generated = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    global CAPS
    if args.truncate_scale != 1:
        CAPS = {k: v * args.truncate_scale for k, v in CAPS.items()}
    index_rows = []
    total_units = 0
    for gse in sorted(members.keys()):
        out_path = out_root / f"{gse}.txt"
        if args.skip_existing and out_path.exists():
            continue
        rec = geodata.get(gse)
        if rec is None:
            print(f"  SKIP {gse}: no geo fields", flush=True)
            continue
        body = write_dossier(gse, rec, members[gse], rels, facts, status, ena, cohort.get(gse), out_path, generated, args.snapshot)
        h = hashlib.sha256(body.encode()).hexdigest()
        n_units = sum(len(rels.get((gse, gsm), [])) or 1 for gsm, *_ in members[gse])
        total_units += n_units
        index_rows.append((gse, str(out_path), h, len(members[gse]), len(set(s for gsm, *_ in members[gse] for (s, *_r) in rels.get((gse, gsm), []))), rec["sha"], n_units))
    idx_path = out_root / "dossier_index.tsv"
    existing = []
    if args.skip_existing and idx_path.exists():
        with open(idx_path) as fh:
            existing = list(csv.DictReader(fh, delimiter="\t"))
    mode = "w"
    with open(idx_path, mode) as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["gse_accession", "dossier_path", "dossier_sha256", "gsm_count", "srx_count", "geo_source_sha256", "review_unit_count"])
        for row in existing:
            if row["gse_accession"] not in {r[0] for r in index_rows} or not args.skip_existing:
                w.writerow([row[k] for k in ["gse_accession", "dossier_path", "dossier_sha256", "gsm_count", "srx_count", "geo_source_sha256", "review_unit_count"]])
        for row in index_rows:
            w.writerow(row)
    print(f"done: {len(index_rows)} dossiers, {total_units} review units, {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
