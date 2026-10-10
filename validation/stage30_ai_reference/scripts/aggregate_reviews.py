#!/usr/bin/env python3
"""Aggregate and validate Stage #30 AI review decisions.

Checks: exact schema, full unit coverage against the dossier, anchor
resolvability, axis/state consistency, duplicate or conflicting decisions.
Outputs merged decisions, GSE projections, and a machine validation report.
"""
from __future__ import annotations

import argparse
import csv
import glob
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

UNIT_COLS = ["unit_id", "gse", "gsm", "srx", "axis_bulk", "axis_rna", "axis_tech", "unit_state", "evidence", "rationale"]
GSE_COLS = ["gse", "stratum", "gse_state", "n_gsm", "n_units", "n_target_units", "n_nontarget_units", "n_unresolved_units", "target_unit_ids", "mixed_branch_state", "mixed_branch_evidence", "gse_rationale"]
AXES = ("axis_bulk", "axis_rna", "axis_tech")
STATES = {"TARGET", "NON_TARGET", "UNRESOLVED"}

REL_RE = re.compile(r"^  G:(GSM\d+)\.rel_sra:(\d+)\| SRA -> (SR[XP]\d+|ERX\d+|DRX\d+)", )
NOSRX_RE = re.compile(r"^  G:(GSM\d+)\.rel\| NO_SRX_RELATION")
SERIES_ANCHOR_RE = re.compile(r"^S:([a-z_]+):(\d+)\|")
GSM_ANCHOR_RE = re.compile(r"^  G:(GSM\d+)\.([a-z_]+):(\d+)\|")
X_ANCHOR_RE = re.compile(r"^X:(SRX\d+|ERX\d+|DRX\d+)\.([A-Z_]+)\|")
E_ANCHOR_RE = re.compile(r"^E:(SRX\d+|ERX\d+|DRX\d+)")


def parse_dossier(path: Path):
    units = []
    anchors = set()
    gsm_set = set()
    with open(path) as fh:
        for line in fh:
            m = REL_RE.match(line)
            if m:
                units.append((m.group(1), m.group(3)))
                anchors.add(f"G:{m.group(1)}.rel_sra:{m.group(2)}")
                continue
            if NOSRX_RE.match(line):
                gsm_id = NOSRX_RE.match(line).group(1)
                units.append((gsm_id, "NO_SRX"))
                anchors.add(f"G:{gsm_id}.rel")
                continue
            m = SERIES_ANCHOR_RE.match(line)
            if m:
                anchors.add(f"S:{m.group(1)}:{m.group(2)}")
                continue
            m = GSM_ANCHOR_RE.match(line)
            if m:
                gsm_set.add(m.group(1))
                anchors.add(f"G:{m.group(1)}.{m.group(2)}:{m.group(3)}")
                continue
            m = X_ANCHOR_RE.match(line)
            if m:
                anchors.add(f"X:{m.group(1)}.{m.group(2)}")
                if m.group(2) in ("STATUS", "SRC"):
                    anchors.add(f"X:{m.group(1)}")
                continue
            m = E_ANCHOR_RE.match(line)
            if m:
                anchors.add(f"E:{m.group(1)}")
                continue
    return units, anchors, gsm_set


def anchor_resolvable(anchor: str, anchors: set) -> bool:
    if anchor in anchors:
        return True
    # E:SRX.run.fields / E:SRX.SRRxxxx / X:SRX  -> prefix forms
    for base in {anchor, anchor.split(".fields")[0]}:
        if base in anchors:
            return True
        if base.startswith("E:") and base.split(".")[0] in anchors:
            return True
        if base.startswith("X:") and base.split(".")[0] in anchors:
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decisions-glob", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/review/**/*.units.tsv")
    ap.add_argument("--gse-glob", default=None, help="defaults to sibling .gse.tsv of each units file")
    ap.add_argument("--index", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference/dossiers/original/dossier_index.tsv")
    ap.add_argument("--out", default="/home/yangeforever/SOP_GEO_Development/SOP-GEO-002-stage30-wt/validation/stage30_ai_reference/review")
    ap.add_argument("--label", default="original")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    index = {r["gse_accession"]: r for r in csv.DictReader(open(args.index), delimiter="\t")}
    dossier_units = {}
    dossier_anchors = {}
    dossier_gsm = {}
    for gse, r in index.items():
        units, anchors, gsm_set = parse_dossier(Path(r["dossier_path"]))
        dossier_units[gse] = units
        dossier_anchors[gse] = anchors
        dossier_gsm[gse] = gsm_set

    files = sorted(glob.glob(args.decisions_glob, recursive=True))
    unit_rows = []
    gse_rows = []
    issues = defaultdict(list)
    seen_units = {}
    seen_gse = {}
    reviewed_gse = set()
    for path in files:
        with open(path) as fh:
            rd = csv.DictReader(fh, delimiter="\t")
            if rd.fieldnames != UNIT_COLS:
                issues["schema"].append(f"{path}: unexpected header {rd.fieldnames}")
                continue
            batch_id = Path(path).name.split(".")[0]
            for row in rd:
                row["_batch"] = batch_id
                row["_file"] = path
                unit_rows.append(row)
                uid = row["unit_id"]
                if uid in seen_units:
                    if seen_units[uid] != {k: row[k] for k in ["axis_bulk", "axis_rna", "axis_tech", "unit_state"]}:
                        issues["duplicate_conflict"].append(f"{uid}: differing decisions in {seen_units[uid]['_file']} and {path}")
                    continue
                seen_units[uid] = row
                reviewed_gse.add(row["gse"])
                parts = uid.split(":")
                if len(parts) != 3 or parts[0] != row["gse"] or parts[1] != row["gsm"] or parts[2] != (row["srx"] or "NO_SRX"):
                    issues["unit_id_mismatch"].append(f"{path}:{uid}")
                for ax in AXES:
                    if row[ax] not in STATES:
                        issues["bad_axis"].append(f"{path}:{uid}:{ax}={row[ax]}")
                if row["unit_state"] not in STATES:
                    issues["bad_state"].append(f"{path}:{uid}:{row['unit_state']}")
                elif all(row[ax] == "TARGET" for ax in AXES) != (row["unit_state"] == "TARGET"):
                    issues["state_axis_inconsistent"].append(f"{path}:{uid}")
                elif row["unit_state"] == "NON_TARGET" and not any(row[ax] == "NON_TARGET" for ax in AXES):
                    issues["state_axis_inconsistent"].append(f"{path}:{uid}:nontarget_without_negative_axis")
                if not row["rationale"].strip():
                    issues["empty_rationale"].append(f"{path}:{uid}")
                if len(row["rationale"]) > 420:
                    issues["long_rationale"].append(f"{path}:{uid}")
                ev = [e for e in row["evidence"].split(";") if e]
                if not ev:
                    issues["empty_evidence"].append(f"{path}:{uid}")
                gse = row["gse"]
                if gse in dossier_anchors:
                    for a in ev:
                        if not anchor_resolvable(a, dossier_anchors[gse]):
                            issues["unresolvable_anchor"].append(f"{path}:{uid}:{a}")
        gpath = path.rsplit(".units.tsv", 1)[0] + ".gse.tsv"
        if Path(gpath).exists():
            with open(gpath) as fh2:
                rd2 = csv.DictReader(fh2, delimiter="\t")
                if rd2.fieldnames != GSE_COLS:
                    issues["schema"].append(f"{gpath}: unexpected header {rd2.fieldnames}")
                else:
                    for row in rd2:
                        seen_gse.setdefault(row["gse"], row)

    expected_units = {g: set(dossier_units[g]) for g in dossier_units}
    have_units = defaultdict(set)
    for row in unit_rows:
        have_units[row["gse"]].add((row["gsm"], row["srx"] or "NO_SRX"))
    for g in sorted(expected_units):
        if g not in have_units and g not in reviewed_gse:
            continue
        missing = expected_units[g] - have_units.get(g, set())
        extra = have_units.get(g, set()) - expected_units[g]
        if missing:
            issues["missing_units"].append(f"{g}: {len(missing)} missing")
        if extra:
            issues["extra_units"].append(f"{g}: {len(extra)} extra")

    # projections per GSE from unit decisions (cross-check reviewer gse rows)
    proj = {}
    for row in unit_rows:
        p = proj.setdefault(row["gse"], {"TARGET": 0, "NON_TARGET": 0, "UNRESOLVED": 0, "targets": []})
        p[row["unit_state"]] += 1
        if row["unit_state"] == "TARGET":
            p["targets"].append(row["unit_id"])
    proj_issues = []
    for g, row in seen_gse.items():
        p = proj.get(g)
        if not p:
            continue
        state = "TARGET" if p["TARGET"] else ("NON_TARGET" if p["NON_TARGET"] and not p["UNRESOLVED"] else "UNRESOLVED")
        if row["gse_state"] != state:
            proj_issues.append(f"{g}: reviewer={row['gse_state']} derived={state} (t={p['TARGET']} nt={p['NON_TARGET']} u={p['UNRESOLVED']})")
        if int(row.get("n_target_units", -1)) != p["TARGET"]:
            proj_issues.append(f"{g}: n_target_units {row.get('n_target_units')} != {p['TARGET']}")
    if proj_issues:
        issues["projection_mismatch"] = proj_issues

    units_path = out / f"units_{args.label}.tsv.gz"
    with gzip.open(units_path, "wt", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=UNIT_COLS + ["batch_id"], delimiter="\t", extrasaction="ignore")
        w.writeheader()
        for row in unit_rows:
            row["batch_id"] = row["_batch"]
            w.writerow(row)

    gse_path = out / f"gse_{args.label}.tsv"
    with open(gse_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=GSE_COLS + ["batch_id"], delimiter="\t", extrasaction="ignore")
        w.writeheader()
        for g, row in sorted(seen_gse.items()):
            row["batch_id"] = row.get("_batch", "")
            w.writerow(row)

    summary = {
        "decision_files": len(files),
        "gse_reviewed": len(seen_gse),
        "units_decided": len(seen_units),
        "expected_gse": len(index),
        "expected_units": sum(len(v) for v in dossier_units.values()),
        "state_counts": {s: sum(1 for r in seen_units.values() if r["unit_state"] == s) for s in STATES},
        "issues": {k: {"count": len(v), "examples": v[:8]} for k, v in sorted(issues.items())},
        "outputs": {"units": str(units_path), "gse": str(gse_path)},
    }
    (out / f"validation_report_{args.label}.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "issues"}, indent=1))
    print("issues:", json.dumps({k: v["count"] for k, v in summary["issues"].items()}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
