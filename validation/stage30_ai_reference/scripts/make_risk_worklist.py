#!/usr/bin/env python3
"""Build the consolidated Stage #30 dossier-risk review worklist.

Combines the inventory categories into one bounded worklist used by the
independent risk-review pass:
  CITED_TRUNCATED_METHOD  cited evidence sits on a truncated method field
  UNRESOLVED_TRUNCATED    an axis is UNRESOLVED while member method fields were truncated
  NO_METHOD_TRUNCATED     TARGET unit without method anchor where member fields were truncated
  TECH_UNRESOLVED         technology axis UNRESOLVED (dossier lacked SRA instrument)
  INSTRUMENT_CONFLICT     now-known exact-SRX instrument contradicts the recorded tech axis
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(10**9)

G_ANCHOR = re.compile(r"^  G:(GSM\d+)\.([a-z_]+):(\d+)\|(.*)$")
E_LINE = re.compile(r"^E:(SRX\d+)")
METHOD_FIELDS = {"extract", "desc", "growth", "treat"}
METHOD_ANCHOR = re.compile(r"^(G:GSM\d+\.(extract|desc|growth|treat):|X:\w+\.(CONSTRUCTION|DESIGN))")
LONG_READ_RE = re.compile(r"nanopore|pacbio|sequel|minion|promethion|helicos", re.I)


def load_units(paths):
    out = []
    for p in paths:
        opener = gzip.open if str(p).endswith(".gz") else open
        with opener(p, "rt") as fh:
            out.extend(csv.DictReader(fh, delimiter="\t"))
    return out


def parse_dossier(path: Path):
    truncated = set()
    e_text = defaultdict(list)
    for line in open(path, errors="replace"):
        m = G_ANCHOR.match(line)
        if m:
            key = f"{m.group(1)}.{m.group(2)}:{m.group(3)}"
            if "[TRUNCATED" in line:
                truncated.add(key)
            continue
        m = E_LINE.match(line)
        if m:
            e_text[m.group(1)].append(line)
    return truncated, e_text


def load_srx_instrument(facts_paths, wanted):
    out = {}
    for p in facts_paths:
        if not Path(p).exists():
            continue
        with open(p) as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                srx = row.get("srx_accession", "")
                if srx in wanted and row.get("field_path", "").endswith("/INSTRUMENT_MODEL"):
                    out.setdefault(srx, set()).add(row.get("value", ""))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decisions-units", nargs="+", required=True)
    ap.add_argument("--index", nargs="+", required=True)
    ap.add_argument("--sra-facts", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    units = load_units(args.decisions_units)
    index = {}
    for p in args.index:
        for row in csv.DictReader(open(p), delimiter="\t"):
            index.setdefault(row["gse_accession"], row["dossier_path"])
    wanted = {u["srx"] for u in units if u.get("srx") and u["srx"] != "NO_SRX"}
    srx_instr = load_srx_instrument(args.sra_facts, wanted)
    parsed = {g: parse_dossier(Path(p)) for g, p in index.items() if Path(p).exists()}

    rows = []
    for u in units:
        gse = u["gse"]
        if gse not in parsed:
            continue
        truncated, e_text = parsed[gse]
        gsm = u["gsm"]
        ev = [a for a in u["evidence"].split(";") if a]
        kinds = []

        cited_trunc_method = False
        for a in ev:
            m = re.match(r"^G:(GSM\d+)\.([a-z_]+):(\d+)", a)
            if m and m.group(2) in METHOD_FIELDS and f"{m.group(1)}.{m.group(2)}:{m.group(3)}" in truncated:
                cited_trunc_method = True
        if cited_trunc_method:
            kinds.append("CITED_TRUNCATED_METHOD")

        member_trunc = [a for a in truncated if a.startswith(gsm + ".")]
        if member_trunc and any(u[ax] == "UNRESOLVED" for ax in ("axis_bulk", "axis_rna", "axis_tech")):
            kinds.append("UNRESOLVED_TRUNCATED")
        if member_trunc and u["unit_state"] == "TARGET" and not any(METHOD_ANCHOR.match(a) for a in ev):
            kinds.append("NO_METHOD_TRUNCATED")

        if u["axis_tech"] == "UNRESOLVED":
            kinds.append("TECH_UNRESOLVED")
        xml = sorted(srx_instr.get(u["srx"], []))
        if xml:
            long_read = any(LONG_READ_RE.search(v) for v in xml)
            if u["axis_tech"] == "NON_TARGET" and not long_read:
                kinds.append("INSTRUMENT_CONFLICT")
            elif u["axis_tech"] == "TARGET" and long_read:
                kinds.append("INSTRUMENT_CONFLICT")
            elif u["axis_tech"] == "UNRESOLVED":
                kinds.append("INSTRUMENT_RESOLVES")

        if kinds:
            rows.append({
                "gse": gse, "unit_id": u["unit_id"], "gsm": gsm, "srx": u["srx"],
                "unit_state": u["unit_state"], "axis_bulk": u["axis_bulk"], "axis_rna": u["axis_rna"], "axis_tech": u["axis_tech"],
                "risk_kinds": ";".join(sorted(set(kinds))),
                "xml_instrument": ";".join(xml),
                "evidence": u["evidence"], "rationale": u["rationale"],
            })

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=list(rows[0].keys()) if rows else ["gse"])
        w.writeheader()
        w.writerows(rows)

    kind_counts = defaultdict(int)
    gse_by_kind = defaultdict(set)
    for r in rows:
        for k in r["risk_kinds"].split(";"):
            kind_counts[k] += 1
            gse_by_kind[k].add(r["gse"])
    summary = {
        "worklist_units": len(rows),
        "worklist_gse": len({r["gse"] for r in rows}),
        "kinds": {k: {"units": v, "gse": len(gse_by_kind[k])} for k, v in sorted(kind_counts.items())},
    }
    Path(str(out).replace(".tsv", ".summary.json")).write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
