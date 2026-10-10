#!/usr/bin/env python3
"""Assemble the Stage #30 proposed new cohort and replacement ledger.

Deterministic inputs: original Stage A roster, original-cohort AI decisions,
supplement decisions and the frozen supplement order. Admission depends only on
the AI GSE states (TARGET; B also needs CONFIRMED mixed branch), the frozen
order, and the independence rules applied across the WHOLE cohort (both strata):
no shared current GSM membership (including GSM-only members) and no directly
documented bidirectional SuperSeries/SubSeries edge between selected GSEs.

Fixed defects (Owner review 2026-10-10):
  * membership now comes from the complete `### GSM` member headers, not only
    from SRX relation lines;
  * the shared-GSM / direct-family checks run globally across A and B with
    original-retained precedence, not per stratum;
  * family checks are bidirectional (candidate listed by an admitted member, or
    candidate listing an admitted member);
  * every selected row carries a non-empty geo_source_sha256 taken from the
    authoritative dossier/source index (fail-closed if missing).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import re
from pathlib import Path

csv.field_size_limit(10**9)

MEMBER_RE = re.compile(r"^### (GSM\d+)")
FAMILY_MULTI_RE = re.compile(r"^S:relation:\d+\| (SuperSeries of|SubSeries of):\s*(.*)$", re.I)
GSE_ANY_RE = re.compile(r"(GSE\d+)")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def read_tsv_rows(path):
    with open(path) as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def parse_dossier_gse(path: Path):
    """Complete current roster membership (all member headers) + direct family partners."""
    gsms = set()
    family = set()
    with open(path, errors="replace") as fh:
        for line in fh:
            m = MEMBER_RE.match(line)
            if m:
                gsms.add(m.group(1))
                continue
            m = FAMILY_MULTI_RE.match(line)
            if m:
                for g in GSE_ANY_RE.findall(m.group(2)):
                    if g != path.name.replace(".txt", ""):
                        family.add(g)
    return gsms, family


def parse_dossier_index(path):
    out = {}
    with open(path) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            out[row["gse_accession"]] = row
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--original-cohort", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-v1.6.1/validation/stage_a_cohort/candidate_cohort.tsv")
    ap.add_argument("--original-decisions", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/review/batches/*/*.gse.tsv")
    ap.add_argument("--original-index", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/dossiers/original/dossier_index.tsv")
    ap.add_argument("--supplement-decisions", default=None, help="comma-separated dirs with supplement *.gse.tsv")
    ap.add_argument("--supplement-index", default=None, help="comma-separated supplement dossier_index.tsv files")
    ap.add_argument("--supplement-orders", default=None, help="comma-separated order files (A,B)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    original = read_tsv_rows(args.original_cohort)
    orig_index = parse_dossier_index(args.original_index)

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

    # retained originals (both strata)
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

    # ---- global independence state (seeded with retained originals, both strata)
    admitted_gsm = set()
    admitted_ids = set()
    admitted_related = set()
    dossier_cache = {}

    def dossier_view(gse, index):
        if gse not in dossier_cache:
            path = index.get(gse, {}).get("dossier_path")
            if path and Path(path).exists():
                dossier_cache[gse] = parse_dossier_gse(Path(path))
            else:
                dossier_cache[gse] = (set(), set())
        return dossier_cache[gse]

    for s in ("A", "B"):
        for row in retained[s]:
            gse = row["gse_accession"]
            gsms, fam = dossier_view(gse, orig_index)
            admitted_gsm |= gsms
            admitted_ids.add(gse)
            admitted_related |= fam

    def independence_conflict(gse, gsms, fam, exclude_self=None):
        shared = gsms & admitted_gsm
        if shared:
            return "SHARED_GSM:" + ",".join(sorted(shared)[:3])
        if gse in admitted_related:
            return "DIRECT_FAMILY:listed_by_admitted"
        inter = fam & admitted_ids
        if inter:
            return "DIRECT_FAMILY:" + ",".join(sorted(inter))
        return ""

    # ---- admission in frozen order
    admitted = {"A": [], "B": []}
    supp_ledger = []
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
            d = supp_dec.get(gse)
            qualified = bool(d) and d["gse_state"] == "TARGET" and (s == "A" or d.get("mixed_branch_state") == "CONFIRMED")
            if len(admitted[s]) >= needed[s]:
                if qualified:
                    supp_ledger.append({**row, "decision": "QUALIFIED_NOT_NEEDED"})
                elif d:
                    supp_ledger.append({**row, "decision": f"REJECTED:GSE_{d['gse_state']}" + (f":MIXED_{d.get('mixed_branch_state','')}" if s == "B" and d['gse_state'] == "TARGET" else "")})
                else:
                    supp_ledger.append({**row, "decision": "NOT_REVIEWED"})
                continue
            if not d:
                supp_ledger.append({**row, "decision": "NOT_REVIEWED"})
                continue
            if not qualified:
                if d["gse_state"] != "TARGET":
                    reason = f"GSE_{d['gse_state']}"
                else:
                    reason = f"MIXED_{d.get('mixed_branch_state','MISSING')}"
                supp_ledger.append({**row, "decision": f"REJECTED:{reason}"})
                continue
            gsms, fam = dossier_view(gse, supp_index)
            reason = independence_conflict(gse, gsms, fam)
            if reason:
                supp_ledger.append({**row, "decision": f"REJECTED:{reason}"})
                continue
            admitted[s].append({"gse_accession": gse, **row, "gse_row": d,
                                "dossier_path": supp_index.get(gse, {}).get("dossier_path", ""),
                                "dossier_sha256": supp_index.get(gse, {}).get("dossier_sha256", ""),
                                "geo_source_sha256": supp_index.get(gse, {}).get("geo_source_sha256", "")})
            admitted_gsm |= gsms
            admitted_ids.add(gse)
            admitted_related |= fam
            supp_ledger.append({**row, "decision": "ADMITTED"})

    # ---- write outputs (fail-closed on empty/invalid source hashes)
    rows_out = []
    combined = [("A", r, None) for r in retained["A"]] + [("A", a, "SUPP") for a in admitted["A"]] + \
               [("B", r, None) for r in retained["B"]] + [("B", a, "SUPP") for a in admitted["B"]]
    if len(combined) != 1000:
        raise SystemExit(f"cohort size {len(combined)} != 1000")
    seen = set()
    for pos, (s, row, kind) in enumerate(combined, 1):
        if kind is None:
            gse = row["gse_accession"]
            sha = orig_index.get(gse, {}).get("geo_source_sha256", "")
            if not HEX64_RE.match(sha or ""):
                raise SystemExit(f"missing/invalid geo_source_sha256 for original {gse}")
            rows_out.append([pos, s, gse, "ORIGINAL_RETAINED", row["selection_event_order"], row["selection_position"], "", "",
                             sha, orig_dec.get(gse, {}).get("target_unit_ids", ""), orig_index.get(gse, {}).get("dossier_sha256", "")])
        else:
            gse = row["gse_accession"]
            sha = row.get("geo_source_sha256", "")
            if not HEX64_RE.match(sha or ""):
                raise SystemExit(f"missing/invalid geo_source_sha256 for supplement {gse}")
            rows_out.append([pos, s, gse, "SUPPLEMENT_ADMITTED", "", "", row["phase"], row["pool_order"],
                             sha, row["gse_row"].get("target_unit_ids", ""), row.get("dossier_sha256", "")])
        if gse in seen:
            raise SystemExit(f"duplicate accession in cohort: {gse}")
        seen.add(gse)

    with open(out / "new_cohort.tsv", "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["position", "stratum", "gse_accession", "lineage", "original_selection_event_order", "original_selection_position",
                    "supplement_phase", "supplement_pool_order", "geo_source_sha256", "target_unit_ids", "dossier_sha256"])
        w.writerows(rows_out)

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
        "admitted_gsm_total": len(admitted_gsm),
    }
    (out / "cohort_build_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
