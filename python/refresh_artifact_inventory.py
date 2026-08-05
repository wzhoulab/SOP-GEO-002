#!/usr/bin/env python3
"""Regenerate the non-self-referential formal artifact inventory for audit recovery."""

import argparse, csv, hashlib, pathlib
from datetime import datetime, timezone
from delivery_core import SCHEMA


def file_sha256(path):
    digest=hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda:handle.read(1024*1024),b""): digest.update(block)
    return digest.hexdigest()


def main():
    parser=argparse.ArgumentParser(); parser.add_argument("formal_root"); args=parser.parse_args()
    root=pathlib.Path(args.formal_root).resolve(); inventory=root/"09_manifest/artifact_inventory.tsv"
    configuration=root/"09_manifest/configuration_snapshot.tsv"
    with configuration.open(encoding="utf-8",newline="") as handle:
        config_rows=list(csv.DictReader(handle,delimiter="\t"))
    existing={row["key"] for row in config_rows}
    additions={"conda_version":"conda 26.5.3","r_version":"4.6.1","geoquery_version":"2.80.0","biobase_version":"2.72.0","gnu_coreutils_version":"date (GNU coreutils) 9.5"}
    config_rows.extend({"schema_version":SCHEMA,"key":key,"value":value} for key,value in additions.items() if key not in existing)
    with configuration.open("w",encoding="utf-8",newline="") as handle:
        writer=csv.DictWriter(handle,["schema_version","key","value"],delimiter="\t",lineterminator="\n"); writer.writeheader(); writer.writerows(config_rows)
    workflow=root/"09_manifest/workflow_manifest.tsv"
    with workflow.open(encoding="utf-8",newline="") as handle:
        workflow_rows=list(csv.DictReader(handle,delimiter="\t")); workflow_fields=list(workflow_rows[0])
    trace=root/"08_logs/preflight.trace.txt"
    with trace.open(encoding="utf-8",newline="") as handle:
        trace_rows=list(csv.DictReader(handle,delimiter="\t"))
    starts=[datetime.strptime(row["submit"],"%Y-%m-%d %H:%M:%S.%f").astimezone().astimezone(timezone.utc) for row in trace_rows]
    end=datetime.fromtimestamp((root/"08_logs/download.stdout.log").stat().st_mtime,timezone.utc)
    workflow_rows[0]["start_utc"]=min(starts).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    workflow_rows[0]["end_utc"]=end.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    with workflow.open("w",encoding="utf-8",newline="") as handle:
        writer=csv.DictWriter(handle,workflow_fields,delimiter="\t",lineterminator="\n"); writer.writeheader(); writer.writerows(workflow_rows)
    with inventory.open(encoding="utf-8",newline="") as handle:
        previous={row["relative_path"]:row for row in csv.DictReader(handle,delimiter="\t")}
    fields=["schema_version","relative_path","artifact_type","gse_accession","gsm_accession","srx_accession","srr_accession","file_size","sha256","remote_source_md5","local_md5","checksum_result","gzip_integrity_result","provenance_source","creation_retrieval_utc"]
    now=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"); rows=[]
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path==inventory: continue
        relative=str(path.relative_to(root)); old=previous.get(relative,{})
        rows.append({"schema_version":SCHEMA,"relative_path":relative,"artifact_type":old.get("artifact_type","EVIDENCE"),"gse_accession":old.get("gse_accession",root.name),"gsm_accession":old.get("gsm_accession",""),"srx_accession":old.get("srx_accession",""),"srr_accession":old.get("srr_accession",""),"file_size":path.stat().st_size,"sha256":file_sha256(path),"remote_source_md5":old.get("remote_source_md5",""),"local_md5":old.get("local_md5",""),"checksum_result":old.get("checksum_result","NOT_APPLICABLE"),"gzip_integrity_result":old.get("gzip_integrity_result","NOT_APPLICABLE"),"provenance_source":old.get("provenance_source","delivery control layer"),"creation_retrieval_utc":old.get("creation_retrieval_utc",now)})
    with inventory.open("w",encoding="utf-8",newline="") as handle:
        writer=csv.DictWriter(handle,fields,delimiter="\t",lineterminator="\n"); writer.writeheader(); writer.writerows(rows)
    print(f"refreshed {len(rows)} non-self artifacts")

if __name__=="__main__": main()
