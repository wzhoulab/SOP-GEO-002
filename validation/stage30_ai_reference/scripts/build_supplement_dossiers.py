#!/usr/bin/env python3
"""Build Stage #30 supplement dossiers for the next N candidates in the frozen order.

Pipeline per batch:
  1. resolve each candidate's current Family SOFT (local retained source or NCBI FTP fetch),
  2. extract GEO facts/relations,
  3. fetch exact SRA experiment XML and ENA read_run metadata for the relations,
  4. build anchored review dossiers with the shared builder.

All retrieved bytes are retained under a new timestamped snapshot directory with a
source manifest; no sequence data is requested.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

csv.field_size_limit(10**9)

SCRIPTS = pathlib.Path(__file__).parent
FTP = "https://ftp.ncbi.nlm.nih.gov/geo/series/{bucket}/{gse}/soft/{gse}_family.soft.gz"


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url: str, dest: pathlib.Path, attempts: int = 4) -> dict:
    error = ""
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "SOP-GEO-002-Stage-30-AI-reference/1.0"})
            with urllib.request.urlopen(request, timeout=300) as response:
                body = response.read()
                if response.status == 200 and body:
                    dest.write_bytes(body)
                    return {"status": response.status, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(), "error": "", "attempts": attempt}
                error = f"HTTP {response.status} empty={len(body)}"
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, http.client.HTTPException, OSError) as exc:
            error = str(exc)
        time.sleep(2 * attempt)
    return {"status": None, "bytes": 0, "sha256": "", "error": error, "attempts": attempts}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--order", required=True, help="supplement_order_[AB].tsv")
    ap.add_argument("--count", type=int, required=True, help="number of candidates to prepare")
    ap.add_argument("--stratum", required=True, choices=["A", "B"])
    ap.add_argument("--start-pool-order", type=int, default=1, help="1-based pool_order of the first candidate to prepare")
    ap.add_argument("--local-source-root", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-cohort-feasibility/stage_a_20261008/candidate_family_sources_20261009T025256Z")
    ap.add_argument("--workroot", default="/home/yangeforever/sop-work/SOP-GEO-002/v1.6.2-ai-reference")
    ap.add_argument("--snapshot-tag", default=None, help="snapshot dir name; default current UTC stamp")
    args = ap.parse_args()

    work = pathlib.Path(args.workroot)
    stamp = args.snapshot_tag or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    snap = work / "supplement" / f"snapshot_{args.stratum}_{stamp}"
    raw_dir = snap / "raw_family_soft"
    raw_dir.mkdir(parents=True, exist_ok=True)

    candidates = []
    with open(args.order) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["stratum"] != args.stratum:
                continue
            if int(row["pool_order"]) < args.start_pool_order:
                continue
            candidates.append(row)
            if len(candidates) >= args.count:
                break

    local_manifest = {}
    lm_path = pathlib.Path(args.local_source_root) / "family_soft_source_manifest.tsv"
    if lm_path.exists():
        for row in csv.DictReader(open(lm_path), delimiter="\t"):
            local_manifest[row["gse_accession"]] = row

    fetch_log = []
    cand_tsv = snap / "candidates.tsv"
    with open(cand_tsv, "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["gse_accession", "raw_path", "source_sha256", "retrieved_utc", "pool_order", "screening_state"])
        for c in candidates:
            gse = c["gse_accession"]
            local_raw = pathlib.Path(args.local_source_root) / "raw_family_soft" / f"{gse}_family.soft.gz"
            if c["screening_state"] == "SCREENED" and local_raw.exists():
                lm = local_manifest.get(gse, {})
                w.writerow([gse, str(local_raw), lm.get("source_sha256", ""), lm.get("retrieved_utc", ""), c["pool_order"], "LOCAL_RETAINED"])
                fetch_log.append({"gse_accession": gse, "origin": "LOCAL_RETAINED", "path": str(local_raw), "sha256": lm.get("source_sha256", "UNVERIFIED"), "retrieved_utc": lm.get("retrieved_utc", "")})
                continue
            bucket = f"GSE{int(gse[3:]) // 1000}nnn"
            url = FTP.format(bucket=bucket, gse=gse)
            dest = raw_dir / f"{gse}_family.soft.gz"
            info = fetch(url, dest)
            ok = info["bytes"] > 0 and not info["error"]
            w.writerow([gse, str(dest) if ok else "", info.get("sha256", ""), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), c["pool_order"], "FTP_FETCHED" if ok else "FETCH_FAILED"])
            fetch_log.append({"gse_accession": gse, "origin": "FTP_FETCHED", "url": url, "path": str(dest), "sha256": info.get("sha256", ""), "bytes": info["bytes"], "error": info["error"], "retrieved_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            time.sleep(0.3)
    with open(snap / "family_soft_fetch_log.jsonl", "w") as fh:
        for row in fetch_log:
            fh.write(json.dumps(row) + "\n")

    # 2. extract
    subprocess.run([sys.executable, str(SCRIPTS / "extract_geo_soft.py"), "--candidates", str(cand_tsv), "--out", str(snap / "geo_parsed"), "--snapshot", "STAGE30_SUPP"], check=True)
    relations = snap / "geo_parsed" / "qualified_srx_relations.tsv"
    # 3a. split SRX (NCBI) from ERX/DRX (ENA-only) accessions
    srx_rows = []
    all_accessions = set()
    with open(relations) as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        header = rd.fieldnames
        for row in rd:
            acc = row["srx_accession"].upper()
            all_accessions.add(acc)
            if acc.startswith("SRX"):
                srx_rows.append(row)
    srx_relations = snap / "geo_parsed" / "qualified_srx_relations_srx_only.tsv"
    with open(srx_relations, "w", newline="") as fh:
        w = csv.DictWriter(fh, delimiter="\t", fieldnames=header)
        w.writeheader()
        w.writerows(srx_rows)
    # 3b. exact SRA XML for SRX; ENA for all accessions
    if srx_rows:
        subprocess.run([sys.executable, str(SCRIPTS / "fetch_sra_experiment_xml.py"), "--relations", str(srx_relations), "--output-root", str(snap / "sra_experiment_xml")], check=True)
    else:
        (snap / "sra_experiment_xml").mkdir(exist_ok=True)
        (snap / "sra_experiment_xml" / "experiment_facts.tsv").write_text("srx_accession\tfield_path\tvalue\tresponse_sha256\tresponse_path\tretrieved_utc\tbatch_id\n")
    subprocess.run([sys.executable, str(SCRIPTS / "fetch_ena_read_run.py"), "--relations", str(relations), "--output-root", str(snap / "ena")], check=True)
    # 3c. status file: XML present / unresolved (SRX) or ENA-only accession
    facts_present = set()
    facts_path = snap / "sra_experiment_xml" / "experiment_facts.tsv"
    if facts_path.exists():
        with open(facts_path) as fh:
            rd = csv.DictReader(fh, delimiter="\t")
            for row in rd:
                facts_present.add(row["srx_accession"].upper())
    with open(snap / "sra_accession_status.tsv", "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["srx_accession", "experiment_xml_state"])
        for acc in sorted(all_accessions):
            if acc in facts_present:
                w.writerow([acc, "EXACT_EXPERIMENT_XML_PRESENT"])
            elif acc.startswith("SRX"):
                w.writerow([acc, "EXACT_XML_UNAVAILABLE"])
            else:
                w.writerow([acc, "NON_NCBI_ACCESSION_ENA_ONLY"])
    # 4. dossiers
    cohort = snap / "cohort.tsv"
    with open(cohort, "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["gse_accession", "stratum", "selection_position", "selection_event_order"])
        for c in candidates:
            if (raw_dir / f"{c['gse_accession']}_family.soft.gz").exists() or (pathlib.Path(args.local_source_root) / "raw_family_soft" / f"{c['gse_accession']}_family.soft.gz").exists():
                w.writerow([c["gse_accession"], args.stratum, c["pool_order"], c["pool_order"]])
    out_dossiers = work / "dossiers" / "supplement" / f"{args.stratum}_{stamp}"
    subprocess.run([
        sys.executable, str(SCRIPTS / "build_dossiers.py"),
        "--geo-fields", str(snap / "geo_parsed" / "geo_fields.jsonl.gz"),
        "--membership", str(snap / "geo_parsed" / "gsm_membership_observations.tsv"),
        "--relations", str(relations),
        "--status", str(snap / "sra_accession_status.tsv"),
        "--sra-facts", str(snap / "sra_experiment_xml" / "experiment_facts.tsv"),
        "--ena", str(snap / "ena" / "ena_run_metadata.tsv"),
        "--snapshot", "STAGE30_SUPP",
        "--cohort", str(cohort),
        "--out", str(out_dossiers),
    ], check=True)
    print(json.dumps({"snapshot": str(snap), "dossiers": str(out_dossiers), "candidates": len(candidates)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
