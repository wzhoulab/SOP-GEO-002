#!/usr/bin/env python3
"""Stage #30 focused risk inventory for the Owner dossier-evidence review.

From the committed decisions and the retained official sources, builds:
  * instrument_gap_units.tsv        units whose technology-axis judgment may be
    affected by the previously missing SRA XML instrument mapping (dossier v1
    showed no X:<SRX>.INSTRUMENT while the exact SRX XML instrument is known).
  * truncation_cited_units.tsv      units whose cited evidence anchors sit on
    truncated dossier lines (decisive text possibly hidden).
  * truncation_unresolved_units.tsv axis_rna UNRESOLVED units on member fields
    that were truncated (possible hidden positive evidence).
  * summary.json                    scope counts for the focused review.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
from pathlib import Path

csv.field_size_limit(10**9)

G_ANCHOR = re.compile(r"^  G:(GSM\d+)\.([a-z_]+):(\d+)\|(.*)$")
X_LINE = re.compile(r"^X:(SRX\d+)\.([A-Z_]+)\|(.*)$")
E_LINE = re.compile(r"^E:(SRX\d+)(?:\|[^\n]*)$")


def load_units(paths):
    out = []
    for p in paths:
        opener = gzip.open if str(p).endswith(".gz") else open
        with opener(p, "rt") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                out.append(row)
    return out


def parse_dossier(path: Path):
    truncated = set()
    g_text = {}
    e_text = {}
    for line in open(path, errors="replace"):
        m = G_ANCHOR.match(line)
        if m:
            key = f"{m.group(1)}.{m.group(2)}:{m.group(3)}"
            g_text[key] = m.group(4)
            if "[TRUNCATED" in line:
                truncated.add(key)
            continue
        m = E_LINE.match(line)
        if m:
            e_text.setdefault(m.group(1), []).append(line)
    return truncated, g_text, e_text


def load_srx_instrument(facts_paths, wanted_srx):
    out = {}
    for p in facts_paths:
        if not Path(p).exists():
            continue
        with open(p) as fh:
            rd = csv.DictReader(fh, delimiter="\t")
            for row in rd:
                srx = row.get("srx_accession", "")
                if srx in wanted_srx and row.get("field_path", "").endswith("/INSTRUMENT_MODEL"):
                    out.setdefault(srx, set()).add(row.get("value", ""))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decisions-units", nargs="+", required=True)
    ap.add_argument("--index", nargs="+", required=True)
    ap.add_argument("--sra-facts", nargs="+", required=True)
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args()

    units = load_units(args.decisions_units)
    index = {}
    for p in args.index:
        for row in csv.DictReader(open(p), delimiter="\t"):
            index.setdefault(row["gse_accession"], row["dossier_path"])

    wanted_srx = {u["srx"] for u in units if u.get("srx") and u["srx"] != "NO_SRX"}
    srx_instr = load_srx_instrument(args.sra_facts, wanted_srx)

    parsed = {}
    for gse, path in index.items():
        if Path(path).exists():
            parsed[gse] = parse_dossier(Path(path))

    inst_rows = []
    trunc_rows = []
    unres_rows = []
    for u in units:
        gse = u["gse"]
        if gse not in parsed:
            continue
        truncated, g_text, e_text = parsed[gse]
        cited = [a for a in u["evidence"].split(";") if a]
        srx = u.get("srx", "")

        has_geo_inst = False
        for a in cited:
            m = re.match(r"G:(GSM\d+)\.geo_lib:(\d+)", a)
            if m and "instrument=" in g_text.get(f"{m.group(1)}.geo_lib:{m.group(2)}", ""):
                has_geo_inst = True
        has_ena_inst = False
        for a in cited:
            base = a.split(".")[0]
            if base in e_text and any("instrument=" in ln for ln in e_text[base]):
                has_ena_inst = True
        cites_x_instr = any(a.startswith("X:") and a.endswith(".INSTRUMENT") for a in cited)
        xml_inst = sorted(srx_instr.get(srx, []))

        if u["axis_tech"] == "UNRESOLVED" or (not has_geo_inst and not has_ena_inst and not cites_x_instr and xml_inst):
            inst_rows.append({
                "unit_id": u["unit_id"], "gse": gse, "gsm": u["gsm"], "srx": srx,
                "axis_tech": u["axis_tech"], "unit_state": u["unit_state"],
                "geo_instrument_in_cited_evidence": "YES" if has_geo_inst else "NO",
                "ena_instrument_in_cited_evidence": "YES" if has_ena_inst else "NO",
                "cited_dossier_x_instrument": "YES" if cites_x_instr else "NO",
                "xml_instrument_now_available": ";".join(xml_inst),
                "evidence": u["evidence"], "rationale": u["rationale"],
            })

        cited_trunc = []
        for a in cited:
            m = re.match(r"G:(GSM\d+)\.([a-z_]+):(\d+)", a)
            if m and f"{m.group(1)}.{m.group(2)}:{m.group(3)}" in truncated:
                cited_trunc.append(a)
        if cited_trunc:
            trunc_rows.append({
                "unit_id": u["unit_id"], "gse": gse, "gsm": u["gsm"], "srx": srx,
                "unit_state": u["unit_state"], "axis_bulk": u["axis_bulk"], "axis_rna": u["axis_rna"], "axis_tech": u["axis_tech"],
                "truncated_cited_anchors": ";".join(cited_trunc), "rationale": u["rationale"],
            })

        if u["axis_rna"] == "UNRESOLVED":
            member_trunc = [a for a in truncated if a.startswith(u["gsm"] + ".")]
            if member_trunc:
                unres_rows.append({
                    "unit_id": u["unit_id"], "gse": gse, "gsm": u["gsm"], "srx": srx,
                    "truncated_member_fields": ";".join(sorted(member_trunc)[:10]),
                    "evidence": u["evidence"], "rationale": u["rationale"],
                })

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    def write(name, rows):
        path = outdir / name
        if not rows:
            path.write_text("")
            return
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, delimiter="\t", fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write("instrument_gap_units.tsv", inst_rows)
    write("truncation_cited_units.tsv", trunc_rows)
    write("truncation_unresolved_units.tsv", unres_rows)

    summary = {
        "units_total": len(units),
        "instrument_gap_units": len(inst_rows),
        "instrument_gap_gse": len({r["gse"] for r in inst_rows}),
        "instrument_gap_with_xml_available": sum(1 for r in inst_rows if r["xml_instrument_now_available"]),
        "instrument_gap_tech_unresolved": sum(1 for r in inst_rows if r["axis_tech"] == "UNRESOLVED"),
        "truncation_cited_units": len(trunc_rows),
        "truncation_cited_gse": len({r["gse"] for r in trunc_rows}),
        "truncation_unresolved_units": len(unres_rows),
        "truncation_unresolved_gse": len({r["gse"] for r in unres_rows}),
    }
    (outdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
