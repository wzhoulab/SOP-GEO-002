#!/usr/bin/env python3
"""Pinned fetchngs execution and minimal v0.1 delivery publication."""

from __future__ import annotations

import argparse, csv, hashlib, json, os, pathlib, platform, shutil, subprocess, sys
from datetime import datetime, timezone

from delivery_core import SCHEMA, GateError, expected_file_facts, expansion_gate, parse_resolved_sets, reconcile_files, validate_approved, write_execution_input


def utc(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()
def write_tsv(path, fields, rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fields,delimiter="\t",lineterminator="\n",extrasaction="ignore"); w.writeheader(); w.writerows(rows)
def run_command(command, env, cwd, stdout_path, stderr_path):
    start=utc()
    stdout_path.parent.mkdir(parents=True,exist_ok=True)
    with stdout_path.open("wb") as out, stderr_path.open("wb") as err:
        code=subprocess.run(command,cwd=cwd,env=env,stdout=out,stderr=err,check=False).returncode
    return start,utc(),code
def copytree_contents(source,dest):
    dest.mkdir(parents=True,exist_ok=True)
    for child in source.iterdir():
        target=dest/child.name
        if child.is_dir(): shutil.copytree(child,target,dirs_exist_ok=True)
        else: shutil.copy2(child,target)


def main():
    p=argparse.ArgumentParser(); p.add_argument("--gse",required=True); p.add_argument("--identity-dir",required=True); p.add_argument("--candidate",required=True); p.add_argument("--work",required=True); p.add_argument("--formal",required=True); p.add_argument("--project-root",required=True)
    a=p.parse_args(); gse=a.gse; identity=pathlib.Path(a.identity_dir).resolve(); candidate=pathlib.Path(a.candidate).resolve(); work=pathlib.Path(a.work).resolve(); formal=pathlib.Path(a.formal).resolve(); project=pathlib.Path(a.project_root).resolve()
    if formal.exists(): raise GateError("formal target already exists")
    candidate.mkdir(parents=True,exist_ok=True); work.mkdir(parents=True,exist_ok=True)
    approved=validate_approved(identity)
    input_path=work/"execution_input.csv"; input_hash=write_execution_input(input_path,approved)

    tool_root=pathlib.Path(os.environ.get("SOP_GEO_002_TOOL_ROOT", ""))
    nextflow=tool_root/"nextflow"; runtime_bin=tool_root/"java-env/bin"
    if not nextflow.is_file() or not (runtime_bin/"java").is_file() or not (runtime_bin/"date").is_file(): raise GateError("validated isolated tool root is unavailable")
    version_env=os.environ.copy(); version_env["PATH"]=str(runtime_bin)+os.pathsep+version_env["PATH"]
    version_env["NXF_HOME"]=str(work/"nxf-home"); version_env["NXF_CONDA_CACHEDIR"]=str(work/"conda-cache"); version_env.pop("NXF_SYNTAX_PARSER",None)
    version_env["NXF_VER"]="25.10.7"
    condarc=work/"condarc"; condarc.write_text("channels:\n  - conda-forge\n  - bioconda\n  - defaults\nchannel_priority: flexible\n")
    version_env["CONDARC"]=str(condarc)
    if len(subprocess.check_output([runtime_bin/"date","+%s%3N"],env=version_env,text=True).strip()) != 13: raise GateError("GNU date millisecond contract failed")

    logs=candidate/"08_logs"; reports=candidate/"07_reports"; manifests=candidate/"09_manifest"
    logs.mkdir(parents=True,exist_ok=True); reports.mkdir(parents=True,exist_ok=True); manifests.mkdir(parents=True,exist_ok=True)
    preflight=work/"preflight-out"; full=work/"full-out"; nfwork=work/"nextflow-work"
    base=[str(nextflow),"run","nf-core/fetchngs","-r","1.12.0","-profile","conda","--input",str(input_path),"--download_method","ftp","--max_memory","12.GB","-work-dir",str(nfwork)]
    pre_cmd=base+["--outdir",str(preflight),"--skip_fastq_download","-with-trace",str(logs/"preflight.trace.txt"),"-with-report",str(reports/"preflight.report.html"),"-with-timeline",str(reports/"preflight.timeline.html"),"-with-dag",str(reports/"preflight.dag.html")]
    (logs/"preflight.command.json").parent.mkdir(parents=True,exist_ok=True); (logs/"preflight.command.json").write_text(json.dumps(pre_cmd,indent=2)+"\n")
    if (preflight/"samplesheet/samplesheet.csv").is_file():
        pre_start=pre_end=utc(); pre_code=0
    else:
        pre_start,pre_end,pre_code=run_command(pre_cmd,version_env,work,logs/"preflight.stdout.log",logs/"preflight.stderr.log")
        if pre_code: raise GateError(f"fetchngs metadata-only preflight failed with exit {pre_code}")
    pre_resolved,_=parse_resolved_sets(preflight); guard,extra,missing=expansion_gate(approved["srrs"],pre_resolved)
    if guard != "SUCCESS": raise GateError(f"STOPPED_FOR_REVIEW fetchngs expansion/subset extra={extra} missing={missing}")
    facts=expected_file_facts(preflight/"samplesheet/samplesheet.csv")
    expected_bytes=sum(x["expected_bytes"] for x in facts); free=shutil.disk_usage(work).free
    if expected_bytes > 100*1024**3 or free < 3*expected_bytes+20*1024**3: raise GateError("download size/disk gate failed")

    full_cmd=base+["--outdir",str(full),"-resume","-with-trace",str(logs/"download.trace.txt"),"-with-report",str(reports/"download.report.html"),"-with-timeline",str(reports/"download.timeline.html"),"-with-dag",str(reports/"download.dag.html")]
    (logs/"download.command.json").write_text(json.dumps(full_cmd,indent=2)+"\n")
    if (full/"samplesheet/samplesheet.csv").is_file() and list(full.rglob("*.fastq.gz")):
        down_start=down_end=utc(); down_code=0
    else:
        down_start,down_end,down_code=run_command(full_cmd,version_env,work,logs/"download.stdout.log",logs/"download.stderr.log")
        if down_code: raise GateError(f"fetchngs download failed with exit {down_code}")
    full_resolved,_=parse_resolved_sets(full); guard2,extra2,missing2=expansion_gate(approved["srrs"],full_resolved)
    if guard2 != "SUCCESS": raise GateError(f"STOPPED_FOR_REVIEW full-run identity mismatch extra={extra2} missing={missing2}")
    full_facts=expected_file_facts(full/"samplesheet/samplesheet.csv")
    rows,delivered,state=reconcile_files(approved["srrs"],full_facts,full)
    if state != "SUCCESS": raise GateError("STOPPED_FOR_REVIEW delivered-file reconciliation failed")

    for name in ("00_source","01_metadata","02_fastq","07_reports","08_logs","09_manifest"): (candidate/name).mkdir(exist_ok=True)
    copytree_contents(identity/"source",candidate/"00_source"/"identity")
    copytree_contents(preflight,candidate/"00_source"/"fetchngs_preflight")
    for sub in ("metadata","samplesheet","pipeline_info"):
        if (full/sub).exists(): copytree_contents(full/sub,candidate/"00_source"/"fetchngs_full"/sub)
    for srr in approved["srrs"]:
        base_runinfo=sorted(nfwork.rglob(f"{srr}.runinfo.tsv"))
        if len(base_runinfo)!=1: raise GateError(f"expected one cached base runinfo for {srr}")
        for stage in ("fetchngs_preflight","fetchngs_full"):
            target=candidate/"00_source"/stage/"metadata"/base_runinfo[0].name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(base_runinfo[0],target)
    for name in ("sample_metadata.tsv","metadata_evidence.tsv","identity_nodes.tsv","identity_edges.tsv","identity_evidence.tsv","identity_summary.tsv"):
        shutil.copy2(identity/name,candidate/"01_metadata"/name)
    for row in rows:
        source=pathlib.Path(row["path"]); target=candidate/"02_fastq"/row["basename"]; shutil.copy2(source,target); row["path"]=str(target)
    shutil.copy2(identity/"approved_srrs.txt",manifests/"approved_srrs.txt"); shutil.copy2(identity/"approved_srrs.sha256",manifests/"approved_srrs.sha256"); shutil.copy2(input_path,manifests/"execution_input.csv")

    identity_manifest={r["srr_accession"]:r for r in approved["manifest"] if r.get("srr_accession")}
    accession_rows=[]
    for identity_row in approved["manifest"]:
        srr=identity_row.get("srr_accession",""); base_row=dict(identity_row); own=[r for r in rows if r.get("srr")==srr]
        is_approved=srr in approved["srrs"]
        base_row.update(schema_version=SCHEMA,submitted_for_execution=str(is_approved).upper(),preflight_resolution_state="CONFIRMED" if is_approved else "NOT_SUBMITTED",full_run_resolution_state="CONFIRMED" if is_approved else "NOT_SUBMITTED",expected_file_count=len(own),expected_bytes=sum(r.get("expected_bytes",0) for r in own),delivered_file_count=sum(r.get("state")=="DELIVERED" for r in own),delivered_bytes=sum(r.get("actual_bytes",0) for r in own if r.get("state")=="DELIVERED"),delivery_state="DELIVERED" if is_approved else "NOT_SUBMITTED",checksum_verification_state="PASS" if is_approved else "NOT_RUN",delivery_reason_codes="")
        accession_rows.append(base_row)
    accession_fields=list(accession_rows[0]); write_tsv(manifests/"accession_manifest.tsv",accession_fields,accession_rows)
    artifact=[]
    for row in rows:
        target=pathlib.Path(row["path"]); artifact.append({"schema_version":SCHEMA,"relative_path":str(target.relative_to(candidate)),"artifact_type":"FASTQ","gse_accession":gse,"gsm_accession":identity_manifest[row["srr"]].get("gsm_accession",""),"srx_accession":identity_manifest[row["srr"]].get("srx_accession",""),"srr_accession":row["srr"],"file_size":row["actual_bytes"],"sha256":row["sha256"],"remote_source_md5":row["remote_md5"],"local_md5":row["local_md5"],"checksum_result":"PASS","gzip_integrity_result":row["gzip"],"provenance_source":"fetchngs 1.12.0 / ENA file facts","creation_retrieval_utc":down_end})
    config=[("nextflow_version","25.10.7"),("fetchngs_version","1.12.0"),("fetchngs_commit","8ec2d934f9301c818d961b1e4fdf7fc79610bdc5"),("java_version","21.0.10"),("conda_version",subprocess.check_output(["conda","--version"],text=True).strip()),("python_version",platform.python_version()),("r_version",os.environ.get("SOP_GEO_002_R_VERSION","UNKNOWN")),("geoquery_version",os.environ.get("SOP_GEO_002_GEOQUERY_VERSION","UNKNOWN")),("biobase_version",os.environ.get("SOP_GEO_002_BIOBASE_VERSION","UNKNOWN")),("gnu_coreutils_version",subprocess.check_output([runtime_bin/"date","--version"],text=True).splitlines()[0]),("profile","conda"),("download_method","ftp"),("max_memory","12.GB"),("approved_sha256",approved["sha256"]),("execution_input_sha256",input_hash),("safety_limit_bytes",100*1024**3),("expected_fastq_bytes",expected_bytes),("preflight_free_bytes",free),("NXF_HOME_role",str(work/"nxf-home")),("NXF_CONDA_CACHEDIR_role",str(work/"conda-cache")),("work_directory_role",str(nfwork)),("NXF_SYNTAX_PARSER","UNSET")]
    write_tsv(manifests/"configuration_snapshot.tsv",["schema_version","key","value"],[{"schema_version":SCHEMA,"key":k,"value":v} for k,v in config])
    workflow={"schema_version":SCHEMA,"gse_accession":gse,"run_identifier":candidate.name,"start_utc":pre_start,"end_utc":down_end,"identity_state":"SUCCESS","preflight_state":"SUCCESS","download_state":"SUCCESS","reconciliation_state":"SUCCESS","publication_state":"SUCCESS","approved_srr_count":len(approved["srrs"]),"preflight_resolved_srr_count":len(pre_resolved),"full_resolved_srr_count":len(full_resolved),"delivered_srr_count":len(delivered),"expected_file_count":len(facts),"delivered_file_count":len(rows),"expected_bytes":expected_bytes,"delivered_bytes":sum(r["actual_bytes"] for r in rows),"preflight_exit_code":pre_code,"download_exit_code":down_code,"top_level_result":"SUCCESS","reason_codes":"","candidate_relative_path":candidate.name,"work_relative_path":work.name,"formal_relative_path":formal.name}
    write_tsv(manifests/"workflow_manifest.tsv",list(workflow),[workflow])
    (candidate/"README.md").write_text(f"# {gse} raw sequencing delivery\n\nValidated v0.1.0-dev delivery of {len(delivered)} approved SRRs and {len(rows)} unmodified FASTQ files. Read `09_manifest/workflow_manifest.tsv`, `09_manifest/accession_manifest.tsv`, and `09_manifest/artifact_inventory.tsv` first. `artifact_inventory.tsv` intentionally excludes itself to avoid a self-hash contract. Checks are technical integrity checks, not scientific or downstream QC. Nextflow work and Conda caches remain outside this directory.\n")
    fastq_inventory={row["relative_path"]:row for row in artifact}
    artifact=[]
    for path in sorted(candidate.rglob("*")):
        if not path.is_file() or path == manifests/"artifact_inventory.tsv": continue
        relative=str(path.relative_to(candidate)); known=fastq_inventory.get(relative,{})
        artifact.append({"schema_version":SCHEMA,"relative_path":relative,"artifact_type":known.get("artifact_type","EVIDENCE"),"gse_accession":gse,"gsm_accession":known.get("gsm_accession",""),"srx_accession":known.get("srx_accession",""),"srr_accession":known.get("srr_accession",""),"file_size":path.stat().st_size,"sha256":sha(path),"remote_source_md5":known.get("remote_source_md5",""),"local_md5":known.get("local_md5",""),"checksum_result":known.get("checksum_result","NOT_APPLICABLE"),"gzip_integrity_result":known.get("gzip_integrity_result","NOT_APPLICABLE"),"provenance_source":known.get("provenance_source","delivery control layer"),"creation_retrieval_utc":known.get("creation_retrieval_utc",down_end)})
    af=list(artifact[0]); write_tsv(manifests/"artifact_inventory.tsv",af,artifact)
    candidate.rename(formal)
    print(json.dumps({"formal":str(formal),"work":str(work),"expected_bytes":expected_bytes,"files":len(rows),"approved":approved["srrs"],"sha256":approved["sha256"],"preflight_start":pre_start,"preflight_end":pre_end,"download_start":down_start,"download_end":down_end},indent=2))

if __name__=="__main__":
    try: main()
    except Exception as error:
        print(f"delivery failed: {error}",file=sys.stderr); raise SystemExit(1)
