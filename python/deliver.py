#!/usr/bin/env python3
"""Auditable pinned fetchngs controller for SOP-GEO-002 v0.1."""

from __future__ import annotations

import argparse, csv, ctypes, errno, hashlib, json, os, pathlib, platform, re, shutil, subprocess, sys
from dataclasses import dataclass, field
from datetime import datetime, timezone

from delivery_core import SCHEMA, GateError, expected_file_facts, expansion_gate, parse_resolved_sets, reconcile_files, validate_approved, write_execution_input

SUCCESS, STOPPED, FAILURE = "SUCCESS", "STOPPED_FOR_REVIEW", "FAILURE"
EXIT_CODES = {SUCCESS: 0, STOPPED: 2, FAILURE: 1}
EXPECTED = {"nextflow":"25.10.7","java":"21.0.10","conda":"26.5.3","python":"3.14.4","r":"4.6.1","geoquery":"2.80.0","biobase":"2.72.0","coreutils":"9.5","fetchngs":"1.12.0","fetchngs_commit":"8ec2d934f9301c818d961b1e4fdf7fc79610bdc5"}


class ReviewStop(Exception):
    def __init__(self, reasons, negative=None, file_rows=None): super().__init__(";".join(reasons)); self.reasons=reasons; self.negative=negative or []; self.file_rows=file_rows or []


class TechnicalFailure(Exception):
    def __init__(self, reasons, observations=None, file_rows=None): super().__init__(";".join(reasons)); self.reasons=reasons; self.observations=observations or []; self.file_rows=file_rows or []


class AtomicRenameError(OSError):
    def __init__(self, reason, source, target, error_number):
        super().__init__(error_number, f"{reason}: {source} -> {target}")
        self.reason=reason


def atomic_rename_noreplace(source, target):
    """Atomically move source to an absent target using Linux renameat2(2)."""
    source=pathlib.Path(source); target=pathlib.Path(target)
    try:
        libc=ctypes.CDLL(None,use_errno=True); renameat2=libc.renameat2
    except (AttributeError, OSError) as error:
        raise AtomicRenameError("ATOMIC_NOREPLACE_UNAVAILABLE",source,target,errno.ENOSYS) from error
    renameat2.argtypes=(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint)
    renameat2.restype=ctypes.c_int
    if renameat2(-100,os.fsencode(source),-100,os.fsencode(target),1)==0: return
    error_number=ctypes.get_errno()
    reason={errno.EEXIST:"PUBLICATION_TARGET_EXISTS",errno.EXDEV:"PUBLICATION_CROSS_FILESYSTEM",errno.ENOSYS:"ATOMIC_NOREPLACE_UNAVAILABLE",errno.EINVAL:"ATOMIC_NOREPLACE_UNAVAILABLE"}.get(error_number,"PUBLICATION_RENAME_FAILED")
    raise AtomicRenameError(reason,source,target,error_number)


@dataclass
class Context:
    gse: str; identity: pathlib.Path; candidate: pathlib.Path; work: pathlib.Path; formal: pathlib.Path; project: pathlib.Path; tool_root: pathlib.Path
    stages: dict = field(default_factory=lambda:{"identity_state":SUCCESS,"preflight_state":"NOT_STARTED","download_state":"NOT_STARTED","reconciliation_state":"NOT_STARTED","publication_state":"NOT_STARTED"})
    start: str = ""; preflight_exit: str = ""; download_exit: str = ""; approved: dict | None = None; observations: list = field(default_factory=list); input_hash: str = ""


def utc(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def file_hash(path, algorithm="sha256"):
    digest=hashlib.new(algorithm)
    with pathlib.Path(path).open("rb") as handle:
        for block in iter(lambda:handle.read(1024*1024),b""): digest.update(block)
    return digest.hexdigest()
def write_tsv(path, fields, rows):
    path=pathlib.Path(path); path.parent.mkdir(parents=True,exist_ok=True); temporary=path.with_name(path.name+".tmp")
    with temporary.open("w",encoding="utf-8",newline="") as handle:
        writer=csv.DictWriter(handle,fields,delimiter="\t",lineterminator="\n",extrasaction="ignore"); writer.writeheader(); writer.writerows(rows)
    temporary.replace(path)
def read_tsv(path):
        with pathlib.Path(path).open(encoding="utf-8",newline="") as handle: return list(csv.DictReader(handle,delimiter="\t"))
def copytree_contents(source,destination):
    destination.mkdir(parents=True,exist_ok=True)
    for child in pathlib.Path(source).iterdir():
        target=destination/child.name
        if child.is_dir(): shutil.copytree(child,target,dirs_exist_ok=True)
        else: shutil.copy2(child,target)


class CommandRunner:
    def run(self, command, env, cwd, stdout_path, stderr_path):
        stdout_path.parent.mkdir(parents=True,exist_ok=True); start=utc()
        with stdout_path.open("wb") as out, stderr_path.open("wb") as err: code=subprocess.run(command,cwd=cwd,env=env,stdout=out,stderr=err,check=False).returncode
        return start,utc(),code
    def probe(self, command, env, cwd):
        result=subprocess.run(command,cwd=cwd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=False)
        return result.returncode,result.stdout.strip()


def observed_version(label, expected, executable, command, pattern, runner, env, cwd):
    code,raw=runner.probe(command,env,cwd); match=re.search(pattern,raw)
    observed=match.group(1) if match else "UNPARSED"
    row={"schema_version":SCHEMA,"component":label,"expected":expected,"observed":observed,"executable_path":str(pathlib.Path(executable).resolve()),"probe_exit_code":code,"sanitized_raw_evidence":raw[:500].replace("\t"," ").replace("\n"," | ")}
    return row


def probe_runtime(ctx, runner, env):
    runtime_bin=ctx.tool_root/"java-env/bin"; nextflow=ctx.tool_root/"nextflow"; conda=pathlib.Path(shutil.which("conda",path=env.get("PATH")) or "")
    executables={"nextflow":nextflow,"java":runtime_bin/"java","date":runtime_bin/"date","conda":conda,"python":pathlib.Path(sys.executable)}
    if any(not path.is_file() for path in executables.values()): raise TechnicalFailure(["RUNTIME_VERSION_MISMATCH"])
    if "NXF_SYNTAX_PARSER" in env: raise TechnicalFailure(["RUNTIME_VERSION_MISMATCH"])
    rows=[]; mismatch=False
    rows.append(observed_version("nextflow",EXPECTED["nextflow"],nextflow,[nextflow,"-version"],r"version\s+([0-9.]+)",runner,env,ctx.work))
    rows.append(observed_version("java",EXPECTED["java"],executables["java"],[executables["java"],"-version"],r'version "([0-9.]+)',runner,env,ctx.work))
    rows.append(observed_version("conda",EXPECTED["conda"],conda,[conda,"--version"],r"conda\s+([0-9.]+)",runner,env,ctx.work))
    rows.append(observed_version("python",EXPECTED["python"],executables["python"],[executables["python"],"--version"],r"Python\s+([0-9.]+)",runner,env,ctx.work))
    rows.append(observed_version("coreutils",EXPECTED["coreutils"],executables["date"],[executables["date"],"--version"],r"coreutils\)\s+([0-9.]+)",runner,env,ctx.work))
    mismatch=any(row["probe_exit_code"] or row["observed"]!=row["expected"] for row in rows)
    code,millis=runner.probe([executables["date"],"+%s%3N"],env,ctx.work)
    rows.append({"schema_version":SCHEMA,"component":"date_milliseconds","expected":"13_DIGITS","observed":millis,"executable_path":str(executables["date"].resolve()),"probe_exit_code":code,"sanitized_raw_evidence":millis})
    mismatch=mismatch or bool(code) or not bool(re.fullmatch(r"[0-9]{13}",millis))
    passed={"r":os.environ.get("SOP_GEO_002_R_VERSION",""),"geoquery":os.environ.get("SOP_GEO_002_GEOQUERY_VERSION",""),"biobase":os.environ.get("SOP_GEO_002_BIOBASE_VERSION","")}
    for name,value in passed.items():
        rows.append({"schema_version":SCHEMA,"component":name,"expected":EXPECTED[name],"observed":value,"executable_path":"R_UNIFIED_ENTRY","probe_exit_code":0,"sanitized_raw_evidence":value})
        mismatch=mismatch or value != EXPECTED[name]
    if mismatch: raise TechnicalFailure(["RUNTIME_VERSION_MISMATCH"],rows)
    version_command=[str(nextflow),"run","nf-core/fetchngs","-r","1.12.0","-profile","conda","--version"]
    code,raw=runner.probe(version_command,env,ctx.work)
    asset=pathlib.Path(env["NXF_HOME"])/"assets/nf-core/fetchngs"
    commit_code,commit=runner.probe(["git","-C",str(asset),"rev-parse","HEAD"],env,ctx.work)
    version_match=re.search(r"fetchngs\s+v([0-9]+(?:\.[0-9]+)+)",raw,re.I)
    observed=version_match.group(1) if version_match else "UNPARSED"
    rows.append({"schema_version":SCHEMA,"component":"fetchngs","expected":EXPECTED["fetchngs"],"observed":observed,"executable_path":str(asset),"probe_exit_code":code,"sanitized_raw_evidence":raw[:500].replace("\n"," | ")})
    rows.append({"schema_version":SCHEMA,"component":"fetchngs_commit","expected":EXPECTED["fetchngs_commit"],"observed":commit,"executable_path":str(asset/".git"),"probe_exit_code":commit_code,"sanitized_raw_evidence":commit})
    if code or commit_code or observed != EXPECTED["fetchngs"] or commit != EXPECTED["fetchngs_commit"]: raise TechnicalFailure(["FETCHNGS_REVISION_MISMATCH"],rows)
    return rows,executables


def set_mismatch(stage, approved, resolved):
    extra=sorted(set(resolved)-set(approved)); missing=sorted(set(approved)-set(resolved)); reasons=[]; negative=[]
    if extra: reasons.append(f"{stage}_EXTRA_SRR"); negative += [{"srr_accession":srr,"object_kind":"EXTRA","object_role":"IDENTITY_NEGATIVE"} for srr in extra]
    if missing: reasons.append(f"{stage}_MISSING_SRR"); negative += [{"srr_accession":srr,"object_kind":"MISSING","object_role":"IDENTITY_NEGATIVE"} for srr in missing]
    if reasons: raise ReviewStop(reasons,negative)


def accession_rows(approved, stages, negative=None, file_rows=None):
    negative=negative or []; file_rows=file_rows or []; rows=[]
    for source in approved["manifest"]:
        row=dict(source); srr=row.get("srr_accession","")
        own=[item for item in file_rows if item.get("srr")==srr and item.get("object_role","EXPECTED_OBJECT" if item.get("state")!="EXTRA" else "NEGATIVE_OBJECT")=="EXPECTED_OBJECT"]
        approved_srr=srr in approved["srrs"]
        failed=any(item.get("state") in {"FAILED","MISSING"} for item in own)
        row.update(schema_version=SCHEMA,submitted_for_execution=str(approved_srr).upper(),preflight_resolution_state=stages.get("preflight_state","NOT_STARTED"),full_run_resolution_state=stages.get("download_state","NOT_STARTED"),expected_file_count=len(own),expected_bytes=sum(item.get("expected_bytes",0) for item in own),delivered_file_count=sum(item.get("state")=="DELIVERED" for item in own),delivered_bytes=sum(item.get("actual_bytes",0) for item in own if item.get("state")=="DELIVERED"),delivery_state="FAILED" if failed else "DELIVERED" if own and all(item.get("state")=="DELIVERED" for item in own) else "NOT_STARTED",checksum_verification_state="FAIL" if failed else "PASS" if own and all(item.get("state")=="DELIVERED" for item in own) else "NOT_RUN",delivery_reason_codes=";".join(sorted({reason for item in own for reason in item.get("reasons","").split(";") if reason})),negative_object_basename="",negative_object_relative_path="")
        identity_negative=[item for item in negative if item.get("srr_accession")==srr and item.get("object_role")=="IDENTITY_NEGATIVE"]
        if identity_negative and not own:
            states=sorted({item["object_kind"] for item in identity_negative}); row["delivery_state"]=";".join(states); row["delivery_reason_codes"]=";".join(states)
        rows.append(row)
    for item in negative:
        if item.get("object_role")=="IDENTITY_NEGATIVE" and item.get("srr_accession") in approved["srrs"]: continue
        rows.append({"schema_version":SCHEMA,"gse_accession":approved["summary"].get("gse_accession",""),"gsm_accession":"","srx_accession":"","srr_accession":item.get("srr_accession",""),"assay_eligibility":"","gsm_srx_equality":"","sra_ena_srr_equality":"","identity_state":"","availability_state":"UNKNOWN","approval_state":"WITHHELD","reason_codes":item.get("reason_codes",item["object_kind"]),"submitted_for_execution":"FALSE","preflight_resolution_state":stages.get("preflight_state","NOT_STARTED"),"full_run_resolution_state":stages.get("download_state","NOT_STARTED"),"expected_file_count":0,"expected_bytes":0,"delivered_file_count":0,"delivered_bytes":0,"delivery_state":item["object_kind"],"checksum_verification_state":"NOT_RUN","delivery_reason_codes":item.get("reason_codes",item["object_kind"]),"negative_object_basename":item.get("negative_object_basename",""),"negative_object_relative_path":item.get("negative_object_relative_path","")})
    fields=sorted({key for row in rows for key in row})
    for row in rows:
        for key in fields: row.setdefault(key,"")
    return sorted(rows,key=lambda row:(row.get("srr_accession",""),row.get("approval_state","")!="APPROVED",row.get("negative_object_relative_path",""),row.get("gsm_accession","")))


def persist_status(ctx, top, reasons, negative=None, file_rows=None):
    manifests=ctx.candidate/"09_manifest"; manifests.mkdir(parents=True,exist_ok=True)
    expected_rows=[item for item in (file_rows or []) if item.get("object_role","EXPECTED_OBJECT" if item.get("state")!="EXTRA" else "NEGATIVE_OBJECT")=="EXPECTED_OBJECT"]
    workflow={"schema_version":SCHEMA,"gse_accession":ctx.gse,"run_identifier":ctx.candidate.name,"start_utc":ctx.start,"end_utc":utc(),**ctx.stages,"approved_srr_count":len(ctx.approved["srrs"]),"preflight_resolved_srr_count":"","full_resolved_srr_count":"","delivered_srr_count":len({item.get("srr") for item in expected_rows if item.get("state")=="DELIVERED"}),"expected_file_count":len(expected_rows),"delivered_file_count":sum(item.get("state")=="DELIVERED" for item in expected_rows),"expected_bytes":sum(item.get("expected_bytes",0) for item in expected_rows),"delivered_bytes":sum(item.get("actual_bytes",0) for item in expected_rows if item.get("state")=="DELIVERED"),"preflight_exit_code":ctx.preflight_exit,"download_exit_code":ctx.download_exit,"top_level_result":top,"failure_stage":next((name for name,value in ctx.stages.items() if value in {FAILURE,STOPPED}),""),"reason_codes":";".join(sorted(set(reasons))),"candidate_relative_path":ctx.candidate.name,"work_relative_path":ctx.work.name,"formal_relative_path":ctx.formal.name}
    write_tsv(manifests/"workflow_manifest.tsv",list(workflow),[workflow])
    rows=accession_rows(ctx.approved,ctx.stages,negative,file_rows); write_tsv(manifests/"accession_manifest.tsv",list(rows[0]),rows)
    observations=ctx.observations or [{"schema_version":SCHEMA,"component":"runtime_probe","expected":"COMPLETE","observed":"NOT_COMPLETED","executable_path":"","probe_exit_code":"","sanitized_raw_evidence":""}]
    write_tsv(manifests/"configuration_snapshot.tsv",list(observations[0]),observations)


def verify_boundary(root):
    root=pathlib.Path(root)
    if not root.is_dir() or (root/"work").exists() or (root/"conda-cache").exists() or (root/".nextflow").exists(): raise TechnicalFailure(["POST_PUBLICATION_VERIFICATION_FAILED"])


class DeliveryController:
    def __init__(self, runner=None, copier=shutil.copy2, renamer=None, boundary=verify_boundary): self.runner=runner or CommandRunner(); self.copier=copier; self.renamer=renamer or atomic_rename_noreplace; self.boundary=boundary
    def run(self, ctx):
        ctx.start=utc(); ctx.candidate.mkdir(parents=True,exist_ok=True); ctx.work.mkdir(parents=True,exist_ok=True)
        try:
            if ctx.formal.exists(): raise TechnicalFailure(["PUBLICATION_TARGET_EXISTS"])
            ctx.approved=validate_approved(ctx.identity); input_path=ctx.work/"execution_input.csv"; ctx.input_hash=write_execution_input(input_path,ctx.approved)
            runtime_bin=ctx.tool_root/"java-env/bin"; env=os.environ.copy(); env["PATH"]=str(runtime_bin)+os.pathsep+env["PATH"]; env["NXF_HOME"]=str(ctx.work/"nxf-home"); env["NXF_CONDA_CACHEDIR"]=str(ctx.work/"conda-cache"); env["NXF_VER"]="25.10.7"; env.pop("NXF_SYNTAX_PARSER",None)
            condarc=ctx.work/"condarc"; condarc.write_text("channels:\n  - conda-forge\n  - bioconda\n  - defaults\nchannel_priority: flexible\n"); env["CONDARC"]=str(condarc)
            ctx.observations,executables=probe_runtime(ctx,self.runner,env)
            for component,expected,observed in (("profile","conda","conda"),("download_method","ftp","ftp"),("max_memory","12.GB","12.GB"),("approved_sha256",ctx.approved["sha256"],ctx.approved["sha256"]),("execution_input_sha256",ctx.approved["sha256"],ctx.input_hash),("NXF_HOME",str(ctx.work/"nxf-home"),env["NXF_HOME"]),("NXF_CONDA_CACHEDIR",str(ctx.work/"conda-cache"),env["NXF_CONDA_CACHEDIR"]),("NXF_SYNTAX_PARSER","UNSET","UNSET")):
                ctx.observations.append({"schema_version":SCHEMA,"component":component,"expected":expected,"observed":observed,"executable_path":"","probe_exit_code":0,"sanitized_raw_evidence":observed})
            logs=ctx.candidate/"08_logs"; reports=ctx.candidate/"07_reports"; reports.mkdir(parents=True,exist_ok=True); pre=ctx.work/"preflight-out"; full=ctx.work/"full-out"; nfwork=ctx.work/"nextflow-work"
            base=[str(executables["nextflow"]),"run","nf-core/fetchngs","-r","1.12.0","-profile","conda","--input",str(input_path),"--download_method","ftp","--max_memory","12.GB","-work-dir",str(nfwork)]
            pre_cmd=base+["--outdir",str(pre),"--skip_fastq_download","-with-trace",str(logs/"preflight.trace.txt"),"-with-report",str(reports/"preflight.report.html"),"-with-timeline",str(reports/"preflight.timeline.html"),"-with-dag",str(reports/"preflight.dag.html")]
            logs.mkdir(parents=True,exist_ok=True); (logs/"preflight.command.json").write_text(json.dumps(pre_cmd,indent=2)+"\n")
            _,_,code=self.runner.run(pre_cmd,env,ctx.work,logs/"preflight.stdout.log",logs/"preflight.stderr.log"); ctx.preflight_exit=str(code)
            if code: ctx.stages["preflight_state"]=FAILURE; raise TechnicalFailure(["FETCHNGS_EXIT_NONZERO"])
            resolved,_=parse_resolved_sets(pre); set_mismatch("PREFLIGHT",ctx.approved["srrs"],resolved); ctx.stages["preflight_state"]=SUCCESS
            facts=expected_file_facts(pre/"samplesheet/samplesheet.csv"); expected_bytes=sum(item["expected_bytes"] for item in facts); free=shutil.disk_usage(ctx.work).free
            for component,value in (("safety_limit_bytes",100*1024**3),("expected_fastq_bytes",expected_bytes),("preflight_free_bytes",free)):
                ctx.observations.append({"schema_version":SCHEMA,"component":component,"expected":str(value),"observed":str(value),"executable_path":"","probe_exit_code":0,"sanitized_raw_evidence":str(value)})
            if expected_bytes>100*1024**3 or free<3*expected_bytes+20*1024**3: raise TechnicalFailure(["DISK_GATE_FAILED"])
            full_cmd=base+["--outdir",str(full),"-resume","-with-trace",str(logs/"download.trace.txt"),"-with-report",str(reports/"download.report.html"),"-with-timeline",str(reports/"download.timeline.html"),"-with-dag",str(reports/"download.dag.html")]; (logs/"download.command.json").write_text(json.dumps(full_cmd,indent=2)+"\n")
            _,_,code=self.runner.run(full_cmd,env,ctx.work,logs/"download.stdout.log",logs/"download.stderr.log"); ctx.download_exit=str(code)
            if code: ctx.stages["download_state"]=FAILURE; raise TechnicalFailure(["FETCHNGS_EXIT_NONZERO"])
            full_resolved,_=parse_resolved_sets(full); set_mismatch("FULL_RUN",ctx.approved["srrs"],full_resolved); ctx.stages["download_state"]=SUCCESS
            full_facts=expected_file_facts(full/"samplesheet/samplesheet.csv"); source_rows,source_delivered,source_state=reconcile_files(ctx.approved["srrs"],full_facts,full)
            if source_state!=SUCCESS: self._delivery_failure(source_rows)
            for name in ("00_source","01_metadata","02_fastq","07_reports","08_logs","09_manifest"): (ctx.candidate/name).mkdir(parents=True,exist_ok=True)
            copytree_contents(ctx.identity/"source",ctx.candidate/"00_source/identity")
            copytree_contents(pre,ctx.candidate/"00_source/fetchngs_preflight")
            for sub in ("metadata","samplesheet","pipeline_info"):
                if (full/sub).exists(): copytree_contents(full/sub,ctx.candidate/"00_source/fetchngs_full"/sub)
            for srr in ctx.approved["srrs"]:
                base_runinfo=sorted(nfwork.rglob(f"{srr}.runinfo.tsv"))
                if len(base_runinfo)==1:
                    for stage in ("fetchngs_preflight","fetchngs_full"):
                        target=ctx.candidate/"00_source"/stage/"metadata"/base_runinfo[0].name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(base_runinfo[0],target)
            for name in ("sample_metadata.tsv","metadata_evidence.tsv","identity_nodes.tsv","identity_edges.tsv","identity_evidence.tsv","identity_summary.tsv"):
                if (ctx.identity/name).is_file(): shutil.copy2(ctx.identity/name,ctx.candidate/"01_metadata"/name)
            for name in ("approved_srrs.txt","approved_srrs.sha256"): shutil.copy2(ctx.identity/name,ctx.candidate/"09_manifest"/name)
            shutil.copy2(input_path,ctx.candidate/"09_manifest/execution_input.csv")
            fastq=ctx.candidate/"02_fastq"; fastq.mkdir(parents=True,exist_ok=True)
            for row in source_rows: self.copier(pathlib.Path(row["path"]),fastq/row["basename"])
            candidate_rows,candidate_delivered,candidate_state=reconcile_files(ctx.approved["srrs"],full_facts,fastq)
            if candidate_state!=SUCCESS: self._delivery_failure(candidate_rows)
            ctx.stages["reconciliation_state"]=SUCCESS
            persist_status(ctx,STOPPED,["PUBLICATION_NOT_COMPLETED"],file_rows=candidate_rows)
            try: self.renamer(ctx.candidate,ctx.formal)
            except Exception as error:
                reason=getattr(error,"reason","PUBLICATION_RENAME_FAILED"); ctx.stages["publication_state"]=FAILURE
                persist_status(ctx,FAILURE,[reason],file_rows=candidate_rows); raise TechnicalFailure([reason],file_rows=candidate_rows) from error
            try:
                self.boundary(ctx.formal)
                formal_rows,formal_delivered,formal_state=reconcile_files(ctx.approved["srrs"],full_facts,ctx.formal/"02_fastq")
                if formal_state!=SUCCESS or formal_delivered!=ctx.approved["srrs"]: raise TechnicalFailure(["POST_PUBLICATION_VERIFICATION_FAILED"])
                ctx.candidate=ctx.formal; ctx.stages["publication_state"]=SUCCESS
                persist_status(ctx,SUCCESS,[],file_rows=formal_rows)
                (ctx.formal/"README.md").write_text(f"# {ctx.gse} raw sequencing delivery\n\nValidated {SCHEMA} delivery. Checks are technical integrity checks, not scientific QC.\n")
                self._inventory(ctx,formal_rows)
            except Exception as error:
                reasons=["POST_PUBLICATION_VERIFICATION_FAILED"]
                if ctx.formal.exists():
                    recovered=False
                    for attempt in range(3):
                        recovery=ctx.work.parent/("."+ctx.gse+".recovery."+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+f".{attempt}")
                        try: self.renamer(ctx.formal,recovery); ctx.candidate=recovery; recovered=True; break
                        except AtomicRenameError as recovery_error:
                            if recovery_error.errno!=errno.EEXIST: break
                    if not recovered: reasons.append("RECOVERY_RENAME_FAILED")
                ctx.stages["publication_state"]=FAILURE
                if ctx.candidate.exists(): persist_status(ctx,FAILURE,reasons,file_rows=formal_rows if "formal_rows" in locals() else [])
                raise TechnicalFailure(reasons,file_rows=formal_rows if "formal_rows" in locals() else []) from error
            return SUCCESS
        except ReviewStop as error:
            stage="preflight_state" if any(code.startswith("PREFLIGHT") for code in error.reasons) else "download_state" if any(code.startswith("FULL_RUN") for code in error.reasons) else "reconciliation_state"; ctx.stages[stage]=STOPPED; persist_status(ctx,STOPPED,error.reasons,error.negative,error.file_rows); return STOPPED
        except TechnicalFailure as error:
            if error.observations: ctx.observations=error.observations
            if ctx.approved: persist_status(ctx,FAILURE,error.reasons,file_rows=error.file_rows); return FAILURE
            return FAILURE
        except Exception:
            if ctx.approved: persist_status(ctx,FAILURE,["UNEXPECTED_TECHNICAL_FAILURE"])
            return FAILURE
    def _delivery_failure(self, rows):
        reasons=sorted({reason for row in rows for reason in row.get("reasons","").split(";") if reason})
        extras=[{"srr_accession":row.get("srr",""),"object_kind":"DELIVERED_EXTRA_SRR","object_role":"NEGATIVE_OBJECT","reason_codes":row.get("reasons","") or "UNAPPROVED_FASTQ","negative_object_basename":row.get("basename",""),"negative_object_relative_path":row.get("relative_path",row.get("path",""))} for row in rows if row.get("object_role")=="NEGATIVE_OBJECT" or row.get("state")=="EXTRA"]
        missing=[{"srr_accession":row.get("srr","") or "","object_kind":"DELIVERED_MISSING_SRR","object_role":"IDENTITY_NEGATIVE","reason_codes":row.get("reasons","") or "FASTQ_MISSING"} for row in rows if row.get("object_role")!="NEGATIVE_OBJECT" and row.get("state")=="MISSING"]
        if extras or missing:
            review_reasons=(["DELIVERED_EXTRA_SRR"] if extras else [])+(["DELIVERED_MISSING_SRR"] if missing else [])+reasons
            raise ReviewStop(sorted(set(review_reasons)),extras+missing,rows)
        raise TechnicalFailure(reasons or ["DELIVERY_TECHNICAL_FAILURE"],file_rows=rows)
    def _inventory(self,ctx,fastq_rows):
        inventory=ctx.formal/"09_manifest/artifact_inventory.tsv"; known={"02_fastq/"+row["basename"]:row for row in fastq_rows}; rows=[]
        for path in sorted(ctx.formal.rglob("*")):
            if not path.is_file() or path==inventory: continue
            relative=str(path.relative_to(ctx.formal)); item=known.get(relative)
            rows.append({"schema_version":SCHEMA,"relative_path":relative,"artifact_type":"FASTQ" if item else "EVIDENCE","gse_accession":ctx.gse,"gsm_accession":"","srx_accession":"","srr_accession":item.get("srr","") if item else "","file_size":path.stat().st_size,"sha256":file_hash(path),"remote_source_md5":item.get("remote_md5","") if item else "","local_md5":item.get("local_md5","") if item else "","checksum_result":"PASS" if item else "NOT_APPLICABLE","gzip_integrity_result":item.get("gzip","") if item else "NOT_APPLICABLE","provenance_source":"formal post-rename reconciliation" if item else "delivery control layer","creation_retrieval_utc":utc()})
        write_tsv(inventory,list(rows[0]),rows)


def parse_args(argv=None):
    parser=argparse.ArgumentParser()
    for name in ("gse","identity-dir","candidate","work","formal","project-root"): parser.add_argument("--"+name,required=True)
    return parser.parse_args(argv)
def main(argv=None):
    args=parse_args(argv); tool=os.environ.get("SOP_GEO_002_TOOL_ROOT","")
    ctx=Context(args.gse,pathlib.Path(args.identity_dir).resolve(),pathlib.Path(args.candidate).resolve(),pathlib.Path(args.work).resolve(),pathlib.Path(args.formal).resolve(),pathlib.Path(args.project_root).resolve(),pathlib.Path(tool))
    state=DeliveryController().run(ctx); print(f"delivery status: {state}; candidate={ctx.candidate}; work={ctx.work}",file=sys.stderr if state!=SUCCESS else sys.stdout); return EXIT_CODES[state]
if __name__=="__main__": raise SystemExit(main())
