#!/usr/bin/env python3
"""Assemble the Stage #30 proposed new cohort and replacement ledger.

Deterministic inputs: original Stage A roster, original-cohort AI decisions,
supplement decisions and the frozen supplement order. Admission depends only on
the AI GSE states (TARGET; B also needs CONFIRMED mixed branch), the frozen
order, and the independence rules (no shared GSM / no direct documented family
edge within the new cohort).
"""
from __future__ import annotations

import argparse
import csv
import glob
import gzip
import json
import re
from pathlib import Path

csv.field_size_limit(10**9)

REL_RE = re.compile(r"^  G:(GSM\d+)\.rel_sra:\d+\| SRA -> (SR[XP]\d+|ERX\d+|DRX\d+)")
FAMILY_RE = re.compile(r"^S:relation:\d+\| (SuperSeries of|SubSeries of):\s*(GSE\d+)", re.I)


def read_tsv_rows(path):
    with open(path) as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def parse_dossier_gse(path: Path):
    gsms = set()
    family = set()
    title = ""
    with open(path) as fh:
        for line in fh:
            m = REL_RE.match(line)
            if m:
                gsms.add(m.group(1))
                continue
            m = FAMILY_RE.match(line)
            if m:
                family.add(m.group(2))
    return gsms, family


def parse_dossier_index(path):
    out = {}
    with open(path) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            out[row["gse_accession"]] = row
    return out


def find_decisions(index, decisions_dirs):
    """Map gse -> (gse_row, dossier_path, dossier_sha)."""
    out = {}
    for d in decisions_dirs:
        for gpath in glob.glob(str(Path(d) / "*.gse.tsv")):
            for row in read_tsv_rows(gpath):
                gse = row["gse"]
                if gse in index:
                    out[gse] = (row, index[gse]["dossier_path"], index[gse]["dossier_sha256"])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--original-cohort", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-v1.6.1/validation/stage_a_cohort/candidate_cohort.tsv")
    ap.add_argument("--original-decisions", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/review/batches/*/*.gse.tsv")
    ap.add_argument("--original-index", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/dossiers/original/dossier_index.tsv")
    ap.add_argument("--supplement-decisions", default=None, help="dir with supplement *.gse.tsv")
    ap.add_argument("--supplement-index", default=None)
    ap.add_argument("--supplement-orders", default=None, help="comma-separated order files (A,B)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    original = read_tsv_rows(args.original_cohort)
    orig_index = parse_dossier_index(args.original_index)
    # original decisions: one file per batch
    orig_dec = {}
    for gpath in glob.glob(args.original_decisions):
        for row in read_tsv_rows(gpath):
            orig_dec[row["gse"]] = row

    supp_dec = {}
    if args.supplement_decisions:
        for d in args.supplement_decisions.split(","):
            for gpath in glob.glob(str(Path(d) / "*.gse.tsv")):
                for row in read_tsv_rows(gpath):
                    supp_dec[row["gse"]] = row
    supp_index = {}
    if args.supplement_index:
        for ipath in args.supplement_index.split(","):
            supp_index.update(parse_dossier_index(ipath))

    order_files = (args.supplement_orders or "").split(",") if args.supplement_orders else []
    supplement_order = {"A": [], "B": []}
    for of in order_files:
        for row in read_tsv_rows(of):
            supplement_order[row["stratum"]].append(row)
    for s in supplement_order:
        supplement_order[s].sort(key=lambda r: int(r["pool_order"]))

    # retained originals
    retained = {"A": [], "B": []}
    diagnostic = []
    for row in original:
        gse = row["gse_accession"]
        d = orig_dec.get(gse)
        state = d["gse_state"] if d else "UNREVIEWED"
        if d and state == "TARGET":
            retained[row["stratum"]].append(row)
        else:
            diagnostic.append({"gse_accession": gse, "stratum": row["stratum"], "selection_event_order": row["selection_event_order"],
                               "selection_position": row["selection_position"], "gse_state": state,
                               "n_target_units": d.get("n_target_units", "") if d else "",
                               "n_unresolved_units": d.get("n_unresolved_units", "") if d else "",
                               "target_unit_ids": d.get("target_unit_ids", "") if d else "",
                               "dossier_path": orig_index.get(gse, {}).get("dossier_path", "")})

    # admission
    admitted = {"A": [], "B": []}
    supp_ledger = []
    admitted_gsm = {"A": set(), "B": set()}
    admitted_family = {"A": set(), "B": set()}
    # seed with retained originals' GSMs/family from their dossiers
    for s in ("A", "B"):
        for row in retained[s]:
            gse = row["gse_accession"]
            ipath = orig_index.get(gse, {}).get("dossier_path")
            if ipath and Path(ipath).exists():
                gs, fam = parse_dossier_gse(Path(ipath))
                admitted_gsm[s] |= gs
                admitted_family[s] |= fam

    needed = {"A": 500 - len(retained["A"]), "B": 500 - len(retained["B"])}
    reviewed_pool_orders = {}
    for s in ("A", "B"):
        orders = [int(r["pool_order"]) for r in supplement_order[s] if r["gse_accession"] in supp_dec]
        reviewed_pool_orders[s] = max(orders) if orders else 0
    for s in ("A", "B"):
        if needed[s] <= 0:
            continue
        for row in supplement_order[s]:
            if int(row["pool_order"]) > reviewed_pool_orders[s]:
                break
            gse = row["gse_accession"]
            if len(admitted[s]) >= needed[s]:
                d = supp_dec.get(gse)
                if d and d["gse_state"] == "TARGET" and (s == "A" or d.get("mixed_branch_state") == "CONFIRMED"):
                    supp_ledger.append({**row, "decision": "QUALIFIED_NOT_NEEDED"})
                elif d:
                    supp_ledger.append({**row, "decision": f"REJECTED:GSE_{d['gse_state']}" + (f":MIXED_{d.get('mixed_branch_state','')}" if s == "B" and d["gse_state"] == "TARGET" else "")})
                else:
                    supp_ledger.append({**row, "decision": "NOT_REVIEWED"})
                continue
            d = supp_dec.get(gse)
            if not d:
                supp_ledger.append({**row, "decision": "NOT_REVIEWED"})
                continue
            state = d["gse_state"]
            mixed = d.get("mixed_branch_state", "")
            reason = ""
            if state != "TARGET":
                reason = f"GSE_{state}"
            elif s == "B" and mixed != "CONFIRMED":
                reason = f"MIXED_{mixed or 'MISSING'}"
            else:
                idx = supp_index.get(gse, {})
                path = idx.get("dossier_path")
                gsms, fam = parse_dossier_gse(Path(path)) if path and Path(path).exists() else (set(), set())
                shared = gsms & admitted_gsm[s]
                if shared:
                    reason = "SHARED_GSM:" + ",".join(sorted(shared)[:3])
                elif fam & admitted_family[s]:
                    reason = "DIRECT_FAMILY:" + ",".join(sorted(fam & admitted_family[s]))
            if reason:
                supp_ledger.append({**row, "decision": f"REJECTED:{reason}"})
                continue
            admitted[s].append({"gse_accession": gse, **row, "gse_row": d, "dossier_path": supp_index.get(gse, {}).get("dossier_path", ""), "dossier_sha256": supp_index.get(gse, {}).get("dossier_sha256", "")})
            admitted_gsm[s] |= gsms
            admitted_family[s] |= fam
            supp_ledger.append({**row, "decision": "ADMITTED"})

    # write outputs
    with open(out / "new_cohort.tsv", "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["position", "stratum", "gse_accession", "lineage", "original_selection_event_order", "original_selection_position",
                    "supplement_phase", "supplement_pool_order", "geo_source_sha256", "target_unit_ids", "dossier_sha256"])
        pos = 0
        combined = []
        for row in retained["A"]:
            combined.append(("A", row, None))
        for row in admitted["A"]:
            combined.append(("A", row, "SUPP"))
        for row in retained["B"]:
            combined.append(("B", row, None))
        for row in admitted["B"]:
            combined.append(("B", row, "SUPP"))
        for s, row, kind in combined:
            pos += 1
            if kind is None:
                gse = row["gse_accession"]
                d = orig_dec.get(gse, {})
                ipath = orig_index.get(gse, {})
                w.writerow([pos, s, gse, "ORIGINAL_RETAINED", row["selection_event_order"], row["selection_position"], "", "", ipath.get("geo_source_sha256", ""), d.get("target_unit_ids", ""), ipath.get("dossier_sha256", "")])
            else:
                d = row["gse_row"]
                w.writerow([pos, s, row["gse_accession"], "SUPPLEMENT_ADMITTED", "", "", row["phase"], row["pool_order"], "", d.get("target_unit_ids", ""), row.get("dossier_sha256", "")])
    with open(out / "replacement_ledger.tsv", "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["original_gse_accession", "stratum", "original_selection_event_order", "gse_state", "replacement_gse_accession"])
        for s in ("A", "B"):
            queue = [a["gse_accession"] for a in admitted[s]]
            qi = 0
            for diag in [d for d in diagnostic if d["stratum"] == s]:
                repl = queue[qi] if qi < len(queue) else ""
                qi += 1
                w.writerow([diag["gse_accession"], s, diag["selection_event_order"], diag["gse_state"], repl])
    with open(out / "diagnostic_pool.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=list(diagnostic[0].keys()) if diagnostic else ["gse_accession"])
        w.writeheader()
        w.writerows(diagnostic)
    with open(out / "supplement_screening_ledger.tsv", "w", newline="") as fh:
        cols = ["stratum", "phase", "pool_order", "gse_accession", "screening_state", "decision"]
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(supp_ledger)
    summary = {
        "retained": {s: len(retained[s]) for s in ("A", "B")},
        "admitted": {s: len(admitted[s]) for s in ("A", "B")},
        "diagnostic": len(diagnostic),
        "reviewed_supplements": sum(1 for r in supp_ledger if r["decision"] != "NOT_REVIEWED"),
        "needed": needed,
        "shortfall": {s: max(0, needed[s] - len(admitted[s])) for s in ("A", "B")},
    }
    (out / "cohort_build_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
