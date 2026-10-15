#!/usr/bin/env python3

import csv, errno, gzip, hashlib, os, pathlib, re, shutil, sys, tempfile, types
from unittest import mock

ROOT=pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/"python"))
import deliver
from delivery_core import RECONCILIATION_FIELDS, SCHEMA, extract_unique_srr_token, reconcile_files, validate_artifact_inventory, write_expected_artifacts
from snapshot_lifecycle import classify_candidate


def write_tsv(path,fields,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",newline="") as handle:
        writer=csv.DictWriter(handle,fields,delimiter="\t",lineterminator="\n"); writer.writeheader(); writer.writerows(rows)
def identity(root):
    root.mkdir(); (root/"source").mkdir(); (root/"source/evidence.txt").write_text("fixture\n"); data=b"SRR1\n"; digest=hashlib.sha256(data).hexdigest(); (root/"approved_srrs.txt").write_bytes(data); (root/"approved_srrs.sha256").write_text(f"{digest}  approved_srrs.txt\n")
    write_tsv(root/"sample_metadata.tsv",["schema_version","gse_accession","gsm_accession","eligibility_state","eligibility_reason_code","eligibility_explanation"],[{"schema_version":SCHEMA,"gse_accession":"GSE1","gsm_accession":"GSM1","eligibility_state":"ELIGIBLE","eligibility_reason_code":"TARGET_ASSAY_CONFIRMED","eligibility_explanation":"All target dimensions are supported."}])
    write_tsv(root/"identity_summary.tsv",["schema_version","gse_accession","gsm_count","eligible_count","excluded_count","review_count","top_level_result","approved_set_sha256","approved_srr_count","expected_fastq_count","reason_codes"],[{"schema_version":SCHEMA,"gse_accession":"GSE1","gsm_count":1,"eligible_count":1,"excluded_count":0,"review_count":0,"top_level_result":"SUCCESS","approved_set_sha256":digest,"approved_srr_count":1,"expected_fastq_count":1,"reason_codes":""}])
    write_tsv(root/"accession_manifest.tsv",["gse_accession","gsm_accession","srx_accession","srr_accession","assay_eligibility","scope_disposition","identity_state","library_layout","approval_state"],[{"gse_accession":"GSE1","gsm_accession":"GSM1","srx_accession":"SRX1","srr_accession":"SRR1","assay_eligibility":"ELIGIBLE","scope_disposition":"IN_SCOPE","identity_state":"CONFIRMED","library_layout":"SINGLE","approval_state":"APPROVED"}])
def gzip_file(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("wb") as raw,gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as handle: handle.write(b"@r\nAC\n+\n!!\n")
    return {"srr":"SRR1","basename":path.name,"remote_md5":hashlib.md5(path.read_bytes()).hexdigest(),"expected_bytes":path.stat().st_size,"url":"ftp://host/x","remote_path":"ftp://host/x","remote_basename":path.name,"local_basename":path.name,"library_layout":"SINGLE","mate":"SINGLE"}
def observations(): return [{"schema_version":SCHEMA,"component":"runtime","expected":"ok","observed":"ok","executable_path":"/x","probe_exit_code":0,"sanitized_raw_evidence":"ok"}]
class Runner:
    def __init__(self,source,codes=(0,),probe=observations): self.source=source; self.codes=list(codes); self.calls=[]; self.probe_result=probe; self.after_full=None
    def probe(self,root):
        assert pathlib.Path(root).is_dir()
        result=self.probe_result()
        if isinstance(result,Exception): raise result
        return result
    def run_full(self,execution_input,outdir,root):
        self.calls.append(["nextflow","-c","full_download_override.config","run","nf-core/fetchngs","--input",str(execution_input),"--outdir",str(outdir)])
        root=pathlib.Path(root); outdir=pathlib.Path(outdir); (root/"logs").mkdir(); (root/"reports").mkdir()
        (root/"full_download_override.config").write_text(deliver.full_override_config_text())
        (root/".nextflow.log").write_text("WorkflowStats[succeededCount=1; failedCount=0; retriesCount=0]\n")
        write_tsv(root/"logs/download.trace.txt",["task_id","hash","native_id","name","status","exit","attempt"],[{"task_id":"1","hash":"aa/bb","native_id":"123","name":"TASK (SRR1)","status":"COMPLETED","exit":"0","attempt":"1"}])
        (root/"logs/download.command.json").write_text("[]\n"); (root/"reports/download.report.html").write_text("report\n")
        if self.codes[0]==0:
            target=outdir/"fastq"/self.source.name; target.parent.mkdir(parents=True); shutil.copy2(self.source,target)
            if self.after_full: self.after_full()
        return {"exit_code":self.codes.pop(0),"trace_path":root/"logs/download.trace.txt","nextflow_log":root/".nextflow.log",
                "provenance":{"override_config_sha256":"x","workflow_path_sha256":"y","conda_launcher_shim":"shim","conda_launcher_python":"python"}}

def case_setup(tmp, formal=None, candidate=None, work=None):
    base=pathlib.Path(tmp); ident=base/"identity"; identity(ident); work=work or base/"work"; candidate=candidate or base/"candidate"; formal=formal or base/"formal"; work.mkdir(parents=True)
    source=base/"source/SRR1.fastq.gz"; fact=gzip_file(source)
    metadata=base/"metadata"; pre=metadata/"preflight"; pre.mkdir(parents=True)
    approved=(ident/"approved_srrs.txt").read_bytes(); (metadata/"execution_input.csv").write_bytes(approved)
    expected_hash = write_expected_artifacts(metadata, [{"gse_accession":"GSE1","gsm_accession":"GSM1","srx_accession":"SRX1","srr_accession":"SRR1","artifact_id":"SRR1|SINGLE|SRR1.fastq.gz","library_layout":"SINGLE","artifact_role":"SINGLE","acquisition_route":"DIRECT_FASTQ_FTP","source_url":"ftp://host/SRR1.fastq.gz","source_basename":"SRR1.fastq.gz","expected_local_basename":fact["basename"],"source_md5":fact["remote_md5"],"expected_bytes":fact["expected_bytes"],"fetchngs_remote_path":"ftp://host/SRR1.fastq.gz","fetchngs_remote_basename":"SRR1.fastq.gz","fetchngs_local_basename":fact["basename"],"source_comparison_state":"MATCH","expectation_disposition":"EXPECTED","reason_codes":"","evidence_reference":"fixture","freeze_utc":"2026-01-01T00:00:00Z"}])
    write_tsv(metadata/"metadata_validation_summary.tsv",["validation_state","download_authorized","preflight_exit_code","approved_srr_count","approved_set_sha256","validated_srr_count","expected_artifact_hash","expected_artifacts_frozen","reason_codes"],[{"validation_state":"PASS","download_authorized":"FALSE","preflight_exit_code":"0","approved_srr_count":"1","approved_set_sha256":hashlib.sha256(approved).hexdigest(),"validated_srr_count":"1","expected_artifact_hash":expected_hash,"expected_artifacts_frozen":"TRUE","reason_codes":""}])
    write_tsv(metadata/"phase_ii_branch_validation.tsv",["branch_validation_state","reason_codes"],[{"branch_validation_state":"PASS","reason_codes":""}])
    ctx=deliver.Context("GSE1",ident,candidate,work,formal,ROOT,base/"tools",metadata,True)
    return ctx,fact,source
def manifests(candidate):
    workflow=list(csv.DictReader((candidate/"09_manifest/workflow_manifest.tsv").open(),delimiter="\t"))[0]
    accession=list(csv.DictReader((candidate/"09_manifest/accession_manifest.tsv").open(),delimiter="\t"))
    return workflow,accession

def run_scenario(resolved=(['SRR1'],['SRR1']),codes=(0,0),reconcile=None,renamer=None,boundary=None,copier=shutil.copy2,probe=observations,inventory_fail=False,manifest_fail=False,precreate_stale=False,setup=None,authorized=True,identity_in_candidate=False):
    holder=tempfile.TemporaryDirectory(); ctx,fact,source=case_setup(holder.name); runner=Runner(source,codes,probe); controller=deliver.DeliveryController(runner,copier,renamer,boundary or (lambda root:None))
    if identity_in_candidate:
        ctx.candidate.mkdir()
        shutil.move(ctx.identity, ctx.candidate/"01_metadata")
        ctx.identity = ctx.candidate/"01_metadata"
    ctx.authorized=authorized
    if setup: runner.after_full=lambda:setup(ctx,fact)
    if precreate_stale:
        gzip_file(ctx.work/"full-out/fastq/stale.fastq.gz")
    if inventory_fail: controller._inventory=lambda *args: (_ for _ in ()).throw(OSError("inventory"))
    parse_values=iter(resolved)
    with mock.patch.object(deliver,"parse_resolved_sets",side_effect=lambda path:(next(parse_values),{})), mock.patch.object(deliver,"expected_file_facts",return_value=[fact]), mock.patch.object(deliver.shutil,"disk_usage",return_value=types.SimpleNamespace(free=100*1024**3)):
        original_persist=deliver.persist_status
        def injected_persist(context,top,*args,**kwargs):
            if manifest_fail and top==deliver.SUCCESS: raise OSError("manifest finalization")
            return original_persist(context,top,*args,**kwargs)
        with mock.patch.object(deliver,"persist_status",side_effect=injected_persist):
            if reconcile is None: state=controller.run(ctx)
            else:
                with mock.patch.object(deliver,"reconcile_files",side_effect=reconcile): state=controller.run(ctx)
    return holder,ctx,state,runner

# Happy path reaches SUCCESS only after rename and formal reconciliation.
h,ctx,state,runner=run_scenario(codes=(0,)); assert state==deliver.SUCCESS and ctx.formal.exists() and len(runner.calls)==1
workflow,_=manifests(ctx.formal); assert workflow["publication_state"]==workflow["top_level_result"]=="SUCCESS" and workflow["download_authorized"]=="TRUE"
branch=list(csv.DictReader((ctx.formal/"09_manifest/branch_delivery.tsv").open(),delimiter="\t"))[0]
assert branch["branch_delivery_state"]=="PASS" and branch["approved_srrs"]==branch["delivered_srrs"]=="SRR1"
run_summary=list(csv.DictReader((ctx.formal/"09_manifest/run_summary.tsv").open(),delimiter="\t"))[0]
assert run_summary["final_data_ready"]==run_summary["formal_project_published"]=="YES"
assert run_summary["approved_srr_count"]==run_summary["delivered_srr_count"]=="1"
assert run_summary["delivery_completeness"]=="COMPLETE" and run_summary["delivered_fastq_count"]=="1"
assert run_summary["brs_handoff_path"]=="02_fastq/BRS001_handoff.tsv" and run_summary["brs_handoff_unit_count"]=="1"
handoff=list(csv.DictReader((ctx.formal/"02_fastq/BRS001_handoff.tsv").open(),delimiter="\t"))
assert len(handoff)==1 and handoff[0]["unit_id"]=="SRR1" and handoff[0]["layout"]=="SE" and handoff[0]["fastq_1"]=="SRR1.fastq.gz"
readme_text=(ctx.formal/"README.md").read_text()
assert "## 1. Run summary" in readme_text and "SUCCESS" in readme_text and "(02_fastq/BRS001_handoff.tsv)" in readme_text
h.cleanup()

# A failed post-publication verification must not leave an apparently runnable
# handoff beside invalid files, and the summary must not advertise units.
def corrupt_boundary(root):
    (pathlib.Path(root)/"02_fastq/SRR1.fastq.gz").write_bytes(b"corrupted")
    raise OSError("post-publication corruption")
h,ctx,state,_=run_scenario(codes=(0,),boundary=corrupt_boundary)
assert state==deliver.FAILURE
retained=ctx.candidate if ctx.candidate.exists() else pathlib.Path(h.name)/".GSE1.recovery"
assert not (retained/"02_fastq/BRS001_handoff.tsv").exists()
assert (retained/"09_manifest/run_summary.tsv").is_file()
run_summary=list(csv.DictReader((retained/"09_manifest/run_summary.tsv").open(),delimiter="\t"))[0]
assert run_summary["brs_handoff_unit_count"]=="0" and run_summary["brs_handoff_path"]==""
assert "No runnable FASTQ deliverable was published" in (retained/"README.md").read_text()
h.cleanup()

# Authorization alone is not performed acquisition: a runtime-probe failure with
# zero acquisition attempts must not be reported as an executed acquisition.
def failing_probe(path):
    raise deliver.TechnicalFailure(["RUNTIME_VERSION_MISMATCH"])
h,ctx,state,_=run_scenario(codes=(0,), probe=failing_probe)
assert state==deliver.FAILURE and not ctx.formal.exists()
probe_readme=(ctx.candidate/"README.md").read_text()
assert "| Acquisition |" not in probe_readme, probe_readme
assert "FASTQ acquisition was authorized but did not start" in probe_readme, probe_readme
probe_summary=list(csv.DictReader((ctx.candidate/"09_manifest/run_summary.tsv").open(),delimiter="\t"))[0]
assert probe_summary["acquisition_attempt_count"]=="0" and probe_summary["download_state"]=="NOT_STARTED"
h.cleanup()

# An attempted-but-failed acquisition must be reported as an incomplete attempt,
# not as a successful download.
h,ctx,state,_=run_scenario(codes=(1,))
assert state==deliver.FAILURE
failed_readme=(ctx.candidate/"README.md").read_text()
assert "| Acquisition |" in failed_readme
assert "did not complete" in failed_readme and "Downloaded the expected FASTQ objects" not in failed_readme, failed_readme
failed_summary=list(csv.DictReader((ctx.candidate/"09_manifest/run_summary.tsv").open(),delimiter="\t"))[0]
assert failed_summary["acquisition_attempt_count"]=="1" and failed_summary["download_state"]=="FAILURE"
h.cleanup()

# Finder metadata can appear after publication rename.  It remains on disk but
# is not promoted into the canonical artifact inventory.
finder_bytes = b"finder metadata\x00"
def finder_boundary(root):
    (pathlib.Path(root) / ".DS_Store").write_bytes(finder_bytes)
h,ctx,state,_=run_scenario(codes=(0,),boundary=finder_boundary)
assert state==deliver.SUCCESS and (ctx.formal/".DS_Store").read_bytes()==finder_bytes
finder_inventory=list(csv.DictReader((ctx.formal/"09_manifest/artifact_inventory.tsv").open(),delimiter="\t"))
assert ".DS_Store" not in {row["relative_path"] for row in finder_inventory}
h.cleanup()

# The production launcher writes identity evidence directly into the candidate.
# Re-projecting those records after qualification must not copy a file onto itself.
h,ctx,state,runner=run_scenario(codes=(0,),identity_in_candidate=True)
assert state==deliver.SUCCESS and ctx.formal.exists() and len(runner.calls)==1
h.cleanup()

# Delivery remains fail-closed without the explicit, single-run authorization.
h,ctx,state,runner=run_scenario(authorized=False); assert state==deliver.FAILURE and not runner.calls and not ctx.formal.exists()
workflow,_=manifests(ctx.candidate); assert "DOWNLOAD_NOT_AUTHORIZED" in workflow["reason_codes"] and workflow["download_authorized"]=="FALSE"
run_summary=list(csv.DictReader((ctx.candidate/"09_manifest/run_summary.tsv").open(),delimiter="\t"))[0]
assert run_summary["final_data_ready"]=="NO" and run_summary["primary_reason_code"]=="DOWNLOAD_NOT_AUTHORIZED"
candidate_readme=(ctx.candidate/"README.md").read_text()
assert "FAILURE" in candidate_readme and "No runnable FASTQ deliverable was published" in candidate_readme
h.cleanup()

# The production Linux primitive moves only to an absent target and never clobbers.
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp); source=root/"source"; source.mkdir(); (source/"payload").write_text("source")
    target=root/"target"; deliver.atomic_rename_noreplace(source,target)
    assert not source.exists() and (target/"payload").read_text()=="source"
for target_kind in ("empty_dir","nonempty_dir","file"):
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp); source=root/"source"; source.mkdir(); (source/"payload").write_text("source")
        target=root/"target"
        if target_kind=="file": target.write_text("external")
        else:
            target.mkdir()
            if target_kind=="nonempty_dir": (target/"external").write_text("external")
        before_inode=target.lstat().st_ino; before={str(p.relative_to(target)):p.read_bytes() for p in target.rglob("*") if p.is_file()} if target.is_dir() else target.read_bytes()
        try: deliver.atomic_rename_noreplace(source,target); raise AssertionError("no-replace accepted existing target")
        except deliver.AtomicRenameError as error: assert error.reason=="PUBLICATION_TARGET_EXISTS" and error.errno==errno.EEXIST
        after={str(p.relative_to(target)):p.read_bytes() for p in target.rglob("*") if p.is_file()} if target.is_dir() else target.read_bytes()
        assert target.lstat().st_ino==before_inode and after==before and (source/"payload").read_text()=="source"

# Candidate same-size gzip-valid header tampering changes MD5 and blocks publication.
def tamper(source,target):
    shutil.copy2(source,target); original_size=target.stat().st_size; data=bytearray(target.read_bytes()); data[4]^=1; target.write_bytes(data); assert target.stat().st_size==original_size
    with gzip.open(target,"rb") as handle: handle.read()
h,ctx,state,_=run_scenario(copier=tamper); assert state==deliver.FAILURE and not ctx.formal.exists(); workflow,_=manifests(ctx.candidate); assert workflow["top_level_result"]=="FAILURE"; h.cleanup()

# Rename failure, actual-primitive target race, boundary failure, and inventory failure never retain SUCCESS.
for mode in ("rename","race","boundary","manifest","inventory"):
    def rename(source,target,m=mode):
        if m=="race":
            target.mkdir(); (target/"external").write_text("external")
            return deliver.atomic_rename_noreplace(source,target)
        raise OSError(m)
    kwargs={"renamer":rename} if mode in {"rename","race"} else {"boundary":lambda root:(_ for _ in ()).throw(OSError("boundary"))} if mode=="boundary" else {"manifest_fail":True} if mode=="manifest" else {"inventory_fail":True}
    h,ctx,state,_=run_scenario(**kwargs); assert state==deliver.FAILURE
    if mode=="race":
        assert (ctx.candidate/"02_fastq/SRR1.fastq.gz").exists() and (ctx.formal/"external").read_text()=="external"
        candidate_workflow,_=manifests(ctx.candidate); assert candidate_workflow["top_level_result"]=="FAILURE"
        assert not (ctx.formal/"09_manifest/workflow_manifest.tsv").exists()
    retained=ctx.candidate if ctx.candidate.exists() else pathlib.Path(h.name)/".GSE1.recovery"
    workflow,_=manifests(retained); assert workflow["top_level_result"]!="SUCCESS" and workflow["publication_state"]!="SUCCESS"; h.cleanup()

# Full-run extra and missing are typed review stops with negative rows and exit 2.
for resolved,reason,object_value in (((['SRR1'],['SRR1','SRR9']),"FULL_RUN_EXTRA_SRR","SRR9"),((['SRR1'],[]),"FULL_RUN_MISSING_SRR","SRR1")):
    h,ctx,state,_=run_scenario(resolved=resolved); assert state==deliver.STOPPED and deliver.EXIT_CODES[state]==2 and not ctx.formal.exists(); workflow,rows=manifests(ctx.candidate); assert reason in workflow["reason_codes"] and any(row["srr_accession"]==object_value and (row["approval_state"]=="WITHHELD" if "EXTRA" in reason else row["gsm_accession"]=="GSM1") for row in rows); h.cleanup()

# Delivered extra/missing are review stops; checksum/bytes/gzip are technical failures.
delivered_cases=[
    (([{"srr":"SRR9","basename":"SRR9.fastq.gz","state":"EXTRA","reasons":"UNAPPROVED_FASTQ"}],[],"STOPPED_FOR_REVIEW"),deliver.STOPPED,"DELIVERED_EXTRA_SRR"),
    (([{"srr":"SRR1","basename":"SRR1.fastq.gz","state":"MISSING","reasons":"FASTQ_MISSING"}],[],"STOPPED_FOR_REVIEW"),deliver.STOPPED,"DELIVERED_MISSING_SRR"),
]
for result,state_expected,reason in delivered_cases:
    h,ctx,state,_=run_scenario(reconcile=[result]); assert state==state_expected and not ctx.formal.exists(); workflow,rows=manifests(ctx.candidate); assert reason in workflow["reason_codes"]
    if reason=="DELIVERED_MISSING_SRR": assert any(row["delivery_state"]=="FAILED" and "FASTQ_MISSING" in row["delivery_reason_codes"] for row in rows)
    else: assert any(row["delivery_state"]==reason for row in rows)
    h.cleanup()
for reason in ("MD5_MISMATCH","BYTE_SIZE_MISMATCH","GZIP_INTEGRITY_FAILURE"):
    result=([{"srr":"SRR1","basename":"SRR1.fastq.gz","expected_bytes":40,"actual_bytes":40,"state":"FAILED","reasons":reason}],[],"STOPPED_FOR_REVIEW")
    h,ctx,state,_=run_scenario(reconcile=[result]); assert state==deliver.FAILURE and not ctx.formal.exists(); workflow,rows=manifests(ctx.candidate); assert reason in workflow["reason_codes"]
    row=next(row for row in rows if row["srr_accession"]=="SRR1"); assert row["delivery_state"]=="FAILED" and row["checksum_verification_state"]=="FAIL" and reason in row["delivery_reason_codes"]; h.cleanup()

# Unique SRR token parsing and negative-object provenance use independent fields.
assert extract_unique_srr_token("SRX9999999_SRR9999999.fastq.gz")=="SRR9999999"
assert extract_unique_srr_token("SRR9999999.fastq.gz")=="SRR9999999"
assert extract_unique_srr_token("no_run.fastq.gz")==""
assert extract_unique_srr_token("SRR1_and_SRR2.fastq.gz")==""
for basename in ("xSRR123y.fastq.gz","xSRR123.fastq.gz","SRR123y.fastq.gz","srr123.fastq.gz","SRR123_SRR123.fastq.gz","SRR123_SRR456.fastq.gz"):
    assert extract_unique_srr_token(basename)==""
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)
    for basename in ("SRX9999999_SRR9999999.fastq.gz","no_run.fastq.gz","SRR1_and_SRR2.fastq.gz"): gzip_file(root/basename)
    actual_rows,_,actual_state=reconcile_files([],[],root)
    actual={row["basename"]:row for row in actual_rows}; assert actual_state=="STOPPED_FOR_REVIEW"
    assert actual["SRX9999999_SRR9999999.fastq.gz"]["srr"]=="SRR9999999"
    assert actual["no_run.fastq.gz"]["srr"]==actual["SRR1_and_SRR2.fastq.gz"]["srr"]==""
    assert all(not pathlib.Path(row["path"]).is_absolute() for row in actual_rows)
for basename,expected in (("SRX9999999_SRR9999999.fastq.gz","SRR9999999"),("no_run.fastq.gz",""),("SRR1_and_SRR2.fastq.gz","")):
    result=([{"srr":expected,"basename":basename,"path":"extras/"+basename,"actual_bytes":10,"state":"EXTRA","reasons":"UNAPPROVED_FASTQ"}],[],"STOPPED_FOR_REVIEW")
    h,ctx,state,_=run_scenario(reconcile=[result]); assert state==deliver.STOPPED
    _,rows=manifests(ctx.candidate); row=next(row for row in rows if row["negative_object_basename"]==basename)
    assert row["srr_accession"]==expected and row["negative_object_relative_path"]=="extras/"+basename and row["approval_state"]=="WITHHELD"; h.cleanup()

# Production reconciliation preserves every physical path and controller manifests one negative row per object.
def duplicate_basename(ctx,fact):
    original=ctx.work/"full-out/fastq/SRR1.fastq.gz"; blob=original.read_bytes(); original.unlink()
    fact["basename"]="SRX1_SRR1.fastq.gz"
    for directory in ("fastq_a","fastq_b"):
        path=ctx.work/"full-out"/directory/fact["basename"]; path.parent.mkdir(); path.write_bytes(blob)
h,ctx,state,_=run_scenario(setup=duplicate_basename); assert state==deliver.STOPPED and not ctx.formal.exists()
workflow,rows=manifests(ctx.candidate); negatives=[row for row in rows if row["approval_state"]=="WITHHELD" and row["negative_object_basename"]=="SRX1_SRR1.fastq.gz"]
assert workflow["top_level_result"]==deliver.STOPPED and "AMBIGUOUS_FASTQ_BASENAME" in workflow["reason_codes"]
assert {row["negative_object_relative_path"] for row in negatives}=={"fastq_a/SRX1_SRR1.fastq.gz","fastq_b/SRX1_SRR1.fastq.gz"}
assert all("AMBIGUOUS_FASTQ_BASENAME" in row["delivery_reason_codes"] for row in negatives)
canonical=next(row for row in rows if row["approval_state"]=="APPROVED"); assert canonical["delivery_state"]=="FAILED" and canonical["delivered_file_count"]=="0"; h.cleanup()

def approved_extras(ctx,fact):
    for relative in ("extras/SRX999_SRR1.fastq.gz","other/ALT_SRR1.fastq.gz"):
        path=ctx.work/"full-out"/relative; path.parent.mkdir(parents=True,exist_ok=True); gzip_file(path)
h,ctx,state,_=run_scenario(setup=approved_extras); assert state==deliver.STOPPED and not ctx.formal.exists()
workflow,rows=manifests(ctx.candidate); canonical=next(row for row in rows if row["approval_state"]=="APPROVED")
negatives=[row for row in rows if row["approval_state"]=="WITHHELD" and row["srr_accession"]=="SRR1"]
assert canonical["expected_file_count"]==canonical["delivered_file_count"]=="1" and canonical["delivery_state"]=="FAILED" and canonical["checksum_verification_state"]=="PASS"
assert "UNAPPROVED_FASTQ" in canonical["delivery_reason_codes"]
assert len(negatives)==2 and {row["negative_object_relative_path"] for row in negatives}=={"extras/SRX999_SRR1.fastq.gz","other/ALT_SRR1.fastq.gz"}
assert workflow["top_level_result"]==deliver.STOPPED; h.cleanup()

def unparseable_extras(ctx,fact):
    for index,basename in enumerate(("no_run.fastq.gz","xSRR123y.fastq.gz","SRR123_SRR456.fastq.gz")):
        path=ctx.work/"full-out"/f"extra_{index}"/basename; path.parent.mkdir(parents=True); gzip_file(path)
h,ctx,state,_=run_scenario(setup=unparseable_extras); assert state==deliver.STOPPED
_,rows=manifests(ctx.candidate); negatives=[row for row in rows if row["approval_state"]=="WITHHELD"]
assert len(negatives)==3 and all(row["srr_accession"]=="" and row["negative_object_basename"] and row["negative_object_relative_path"] for row in negatives); h.cleanup()

# Recovery collisions are no-clobber: the first target survives and a later unique target is used.
with tempfile.TemporaryDirectory() as tmp:
    calls=[]; preserved=[]
    def recovery_race(source,target):
        calls.append((source,target))
        if len(calls)==2:
            target.mkdir(); (target/"external").write_text("external"); preserved.append(target)
        return deliver.atomic_rename_noreplace(source,target)
    h,ctx,state,_=run_scenario(renamer=recovery_race,boundary=lambda root:(_ for _ in ()).throw(OSError("boundary")))
    assert state==deliver.FAILURE and (preserved[0]/"external").read_text()=="external" and ctx.candidate!=preserved[0]
    workflow,_=manifests(ctx.candidate); assert workflow["top_level_result"]=="FAILURE" and not ctx.formal.exists(); h.cleanup()

# Technical command exit, runtime mismatch, and revision mismatch fail before publication.
h,ctx,state,runner=run_scenario(codes=(1,)); assert state==deliver.FAILURE and len(runner.calls)==1 and not ctx.formal.exists(); h.cleanup()
for reason in ("RUNTIME_VERSION_MISMATCH","FETCHNGS_REVISION_MISMATCH"):
    mismatch=[{"schema_version":SCHEMA,"component":"probe","expected":"1","observed":"2","executable_path":"/exact/tool","probe_exit_code":0,"sanitized_raw_evidence":"2"}]
    def bad_probe(reason=reason): raise deliver.TechnicalFailure([reason],mismatch)
    h,ctx,state,runner=run_scenario(probe=bad_probe); assert state==deliver.FAILURE and not runner.calls and not ctx.formal.exists(); config=list(csv.DictReader((ctx.candidate/"09_manifest/configuration_snapshot.tsv").open(),delimiter="\t")); assert config[0]["expected"]=="1" and config[0]["observed"]=="2"; h.cleanup()

# A stale full-run root is rejected before execution and can never synthesize success.
h,ctx,state,runner=run_scenario(codes=(1,),precreate_stale=True); assert len(runner.calls)==0 and state==deliver.FAILURE; h.cleanup()

# Full-run trace acceptance is attempt-one only and rejects duplicate submissions.
with tempfile.TemporaryDirectory() as tmp:
    trace=pathlib.Path(tmp)/"trace.tsv"; fields=["task_id","hash","native_id","name","status","exit","attempt"]
    valid={"task_id":"1","hash":"aa/bb","native_id":"123","name":"TASK (SRR1)","status":"COMPLETED","exit":"0","attempt":"1"}
    operator={"task_id":"2","hash":"cc/dd","native_id":"-","name":"OPERATOR (SRR1)","status":"COMPLETED","exit":"-","attempt":"1"}
    write_tsv(trace,fields,[valid,operator]); assert len(deliver.validate_zero_retry_trace(trace))==2
    for rows in ([dict(valid,attempt="2")],[valid,dict(valid,task_id="2",hash="cc/dd")]):
        write_tsv(trace,fields,rows)
        try: deliver.validate_zero_retry_trace(trace); raise AssertionError("retry evidence accepted")
        except deliver.TechnicalFailure: pass

# The unified production entry obtains fresh metadata PASS before invoking the
# explicitly authorized delivery controller with that exact validation root.
entry=(ROOT/"SOP_GEO_002_v1.7.0.R").read_text()
assert entry.index('validator <- file.path(project_root, "python", "validate_phase_ii_metadata.py")') < entry.index("metadata_status <-") < entry.rindex("delivery_status <-")
for token in ("--maintainer-metadata-only","--metadata-validation-dir","--proceed-handoff"):
    assert token in entry
assert "--authorized-download" not in entry

# Additive production path retains the exact physical delta input while the
# full logical approved/expected authorities remain unchanged.  Only the delta
# run is submitted to fetchngs; the prior accepted FASTQ is requalified from the
# real published delivery and copied into the new one so the handoff is
# physically self-contained.
class AdditiveRunner:
    """fetchngs substitute that delivers exactly the delta run."""
    def __init__(self, new_source):
        self.new_source = new_source; self.calls = []; self.captured = []
    def probe(self, root): return observations()
    def run_full(self, execution_input, outdir, root):
        execution_input = pathlib.Path(execution_input); outdir = pathlib.Path(outdir); root = pathlib.Path(root)
        self.calls.append(execution_input); self.captured.append(execution_input.read_bytes())
        (root / "logs").mkdir(parents=True); (root / "reports").mkdir(parents=True)
        (root / "full_download_override.config").write_text(deliver.full_override_config_text()); (root / ".nextflow.log").write_text("WorkflowStats[succeededCount=1; failedCount=0; retriesCount=0]\n")
        write_tsv(root / "logs/download.trace.txt", ["task_id", "hash", "native_id", "name", "status", "exit", "attempt"], [{"task_id": "1", "hash": "aa/bb", "native_id": "123", "name": "TASK (SRR2)", "status": "COMPLETED", "exit": "0", "attempt": "1"}])
        (root / "logs/download.command.json").write_text("[]\n"); (root / "reports/download.report.html").write_text("report\n")
        target = outdir / "fastq" / self.new_source.name; target.parent.mkdir(parents=True); shutil.copy2(self.new_source, target)
        return {"exit_code": 0, "trace_path": root / "logs/download.trace.txt", "nextflow_log": root / ".nextflow.log", "provenance": {"override_config_sha256": "x", "workflow_path_sha256": "y", "conda_launcher_shim": "shim", "conda_launcher_python": "python"}}


def publish_prior(build_base, prior_root):
    """Publish the inherited prior through the real full-delivery controller.

    The prior is therefore a genuine published delivery with its own
    reconciliation, inventory and snapshot records; the additive run later
    consumes exactly those records.
    """
    build_base = pathlib.Path(build_base); prior_root = pathlib.Path(prior_root)
    build_base.mkdir(parents=True, exist_ok=True); prior_root.parent.mkdir(parents=True, exist_ok=True)
    ctx, fact, source = case_setup(build_base, formal=prior_root)
    runner = Runner(source, codes=(0,))
    with mock.patch.object(deliver, "parse_resolved_sets", return_value=(["SRR1"], {})), \
         mock.patch.object(deliver, "expected_file_facts", return_value=[fact]), \
         mock.patch.object(deliver.shutil, "disk_usage", return_value=types.SimpleNamespace(free=100 * 1024**3)):
        state = deliver.DeliveryController(runner, boundary=lambda root: None).run(ctx)
    assert state == deliver.SUCCESS and prior_root.is_dir(), "prior fixture did not publish"
    classification = classify_candidate(prior_root, "GSE1")
    assert classification["classification"] == "ACCEPTED_FORMAL", classification
    return types.SimpleNamespace(root=prior_root, fact=fact, fastq=prior_root / "02_fastq" / fact["basename"],
                                 expected=deliver.read_tsv(prior_root / "09_manifest/expected_artifacts.tsv"),
                                 classification=classification)


class AdditiveCase:
    """SRR1-inherited + SRR2-delta fixture over a real published prior."""
    def __init__(self, base, candidate_name="candidate", work_name="work"):
        self.base = pathlib.Path(base)
        self.formal_root = self.base / "formal"
        self.prior = publish_prior(self.base / "prior-build", self.formal_root / "GSE1-prior")
        current_identity = self.base / "current-identity"; identity(current_identity)
        approved = b"SRR1\nSRR2\n"; approved_hash = hashlib.sha256(approved).hexdigest()
        (current_identity / "approved_srrs.txt").write_bytes(approved)
        (current_identity / "approved_srrs.sha256").write_text(f"{approved_hash}  approved_srrs.txt\n")
        manifest_fields = ["gse_accession", "gsm_accession", "srx_accession", "srr_accession", "assay_eligibility", "scope_disposition", "identity_state", "library_layout", "approval_state"]
        current_manifest = [
            {"gse_accession": "GSE1", "gsm_accession": "GSM1", "srx_accession": "SRX1", "srr_accession": "SRR1", "assay_eligibility": "ELIGIBLE", "scope_disposition": "IN_SCOPE", "identity_state": "CONFIRMED", "library_layout": "SINGLE", "approval_state": "APPROVED"},
            {"gse_accession": "GSE1", "gsm_accession": "GSM1", "srx_accession": "SRX1", "srr_accession": "SRR2", "assay_eligibility": "ELIGIBLE", "scope_disposition": "IN_SCOPE", "identity_state": "CONFIRMED", "library_layout": "SINGLE", "approval_state": "APPROVED"},
        ]
        write_tsv(current_identity / "accession_manifest.tsv", manifest_fields, current_manifest)
        current_summary = list(csv.DictReader((current_identity / "identity_summary.tsv").open(), delimiter="\t"))[0]
        current_summary.update(approved_set_sha256=approved_hash, approved_srr_count="2", expected_fastq_count="2")
        write_tsv(current_identity / "identity_summary.tsv", list(current_summary), [current_summary])
        self.new_source = self.base / "new-source" / "SRX1_SRR2.fastq.gz"; self.new_fact = gzip_file(self.new_source); self.new_fact.update(srr="SRR2")
        self.current_expected = [dict(self.prior.expected[0])]
        delta = dict(self.prior.expected[0]); delta.update(
            srr_accession="SRR2", artifact_id="SRR2|SINGLE|SRX1_SRR2.fastq.gz",
            source_url="ftp://host/SRX1_SRR2.fastq.gz", source_basename="SRX1_SRR2.fastq.gz",
            expected_local_basename="SRX1_SRR2.fastq.gz", source_md5=self.new_fact["remote_md5"],
            expected_bytes=str(self.new_fact["expected_bytes"]),
            fetchngs_remote_path="ftp://host/SRX1_SRR2.fastq.gz", fetchngs_remote_basename="SRX1_SRR2.fastq.gz",
            fetchngs_local_basename="SRX1_SRR2.fastq.gz")
        self.current_expected.append(delta)
        self.metadata = self.base / "metadata"; self.expected_hash = write_expected_artifacts(self.metadata, self.current_expected)
        (self.metadata / "preflight").mkdir(parents=True)
        (self.metadata / "metadata_validation_summary.tsv").write_text("validation_state\tdownload_authorized\tpreflight_exit_code\nPASS\tFALSE\t0\n")
        (self.metadata / "phase_ii_branch_validation.tsv").write_text("branch_validation_state\treason_codes\nPASS\t\n")
        self.candidate = self.base / candidate_name; self.work = self.base / work_name
        self.formal = self.formal_root / "GSE1-additive"
        self.work.mkdir(parents=True, exist_ok=True)
        self.context = deliver.Context("GSE1", current_identity, self.candidate, self.work, self.formal, self.base, self.base / "tools", self.metadata, True)
        self.context.formal_root = self.formal_root
        self.runner = AdditiveRunner(self.new_source)
        self.summary = {"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0"}

    def run(self, copier=None, renamer=None, free=None):
        kwargs = {}
        if copier is not None: kwargs["copier"] = copier
        if renamer is not None: kwargs["renamer"] = renamer
        free_bytes = 100 * 1024**3 if free is None else free
        with mock.patch.object(deliver, "validate_metadata_authorization", return_value=(self.summary, self.metadata / "preflight", ["SRR1", "SRR2"], [self.prior.fact, self.new_fact], {})), \
             mock.patch.object(deliver, "read_expected_artifacts", return_value=(self.current_expected, self.expected_hash)), \
             mock.patch.object(deliver, "parse_resolved_sets", return_value=(["SRR2"], {})), \
             mock.patch.object(deliver, "expected_file_facts", return_value=[self.new_fact]), \
             mock.patch.object(deliver.shutil, "disk_usage", return_value=types.SimpleNamespace(free=free_bytes)):
            return deliver.DeliveryController(self.runner, **kwargs).run(self.context)

    def resume(self):
        delta_fact = {"srr": "SRR2", "basename": self.new_fact["basename"], "remote_md5": self.new_fact["remote_md5"],
                      "expected_bytes": self.new_fact["expected_bytes"], "url": "ftp://host/SRX1_SRR2.fastq.gz",
                      "remote_path": "ftp://host/SRX1_SRR2.fastq.gz", "remote_basename": "SRX1_SRR2.fastq.gz",
                      "local_basename": "SRX1_SRR2.fastq.gz", "library_layout": "SINGLE", "mate": "SINGLE"}
        with mock.patch.object(deliver, "parse_resolved_sets", return_value=(["SRR2"], {})), \
             mock.patch.object(deliver, "expected_file_facts", return_value=[delta_fact]):
            return deliver.DeliveryController(workflow_runner=self.runner).resume(self.formal_root, ROOT, "GSE1", self.base / "tools")

    def handoff_rows(self, root=None):
        root = root or self.formal
        return list(csv.DictReader((root / "02_fastq/BRS001_handoff.tsv").open(), delimiter="\t"))

    def assert_handoff_resolves(self, root):
        rows = self.handoff_rows(root)
        assert len(rows) == 2 and [row["unit_id"] for row in rows] == ["SRR1", "SRR2"]
        for row in rows:
            for value in (row["fastq_1"], row["fastq_2"]):
                if value: assert (root / "02_fastq" / value).is_file(), value
        return rows

    def workflow_row(self, root=None):
        root = root or self.formal
        return list(csv.DictReader((root / "09_manifest/workflow_manifest.tsv").open(), delimiter="\t"))[0]

    def run_summary_row(self, root):
        return list(csv.DictReader((root / "09_manifest/run_summary.tsv").open(), delimiter="\t"))[0]


with tempfile.TemporaryDirectory() as tmp:
    case = AdditiveCase(pathlib.Path(tmp)); prior_bytes = case.prior.fastq.read_bytes(); inherited_name = case.prior.fact["basename"]
    state = case.run()
    assert state == deliver.SUCCESS and case.formal.is_dir() and case.runner.captured == [b"SRR2\n"]
    # Delta-only network acquisition: exactly SRR2 was submitted, while the
    # complete logical input remains the full approved authority.
    assert (case.formal / "09_manifest/additive_execution_input.csv").read_bytes() == case.runner.captured[0]
    assert (case.formal / "09_manifest/additive_execution_input.sha256").read_text().split()[0] == hashlib.sha256(case.runner.captured[0]).hexdigest()
    assert (case.formal / "09_manifest/execution_input.csv").read_bytes() != case.runner.captured[0]
    workflow = case.workflow_row()
    assert workflow["physical_execution_mode"] == "ADDITIVE_DELTA" and workflow["physical_execution_input_file"] == "additive_execution_input.csv"
    assert workflow["physical_execution_input_sha256"] == hashlib.sha256(case.runner.captured[0]).hexdigest()
    assert workflow["approved_srr_count"] == "2" and workflow["expected_file_count"] == "2" and workflow["delivery_completeness"] == "COMPLETE"
    assert (case.formal / "09_manifest/expected_artifacts.tsv").read_bytes() == (case.metadata / "expected_artifacts.tsv").read_bytes()
    # The prior accepted delivery is unchanged.
    assert case.prior.fastq.read_bytes() == prior_bytes
    assert sorted(path.name for path in (case.prior.root / "02_fastq").glob("*.fastq.gz")) == [inherited_name]
    # The new formal delivery physically contains both FASTQ objects; the
    # inherited target copy matches the qualified prior source exactly.
    assert sorted(path.name for path in (case.formal / "02_fastq").glob("*.fastq.gz")) == sorted([inherited_name, case.new_fact["basename"]])
    assert (case.formal / "02_fastq" / inherited_name).read_bytes() == prior_bytes
    # Reconciliation distinguishes inherited provenance from current acquisition.
    reconciliation = {row["artifact_id"]: row for row in csv.DictReader((case.formal / "09_manifest/artifact_reconciliation.tsv").open(), delimiter="\t")}
    inherited = reconciliation[case.prior.expected[0]["artifact_id"]]; current = reconciliation[case.current_expected[1]["artifact_id"]]
    snapshot_id = case.prior.classification["snapshot_id"]
    assert inherited["artifact_origin"] == "INHERITED_SNAPSHOT" and inherited["source_snapshot_id"] == snapshot_id
    assert inherited["source_artifact_ref"] == f"{snapshot_id}#artifact_id={case.prior.expected[0]['artifact_id']}"
    assert inherited["local_md5"] == hashlib.md5(prior_bytes).hexdigest() and inherited["local_sha256"] == hashlib.sha256(prior_bytes).hexdigest()
    assert inherited["observed_relative_path"] == inherited_name
    assert current["artifact_origin"] == "CURRENT_ACQUISITION" and current["source_snapshot_id"] == "" and current["source_artifact_ref"] == ""
    # Handoff, inventory and completeness describe the same physical delivery.
    case.assert_handoff_resolves(case.formal)
    assert validate_artifact_inventory(case.formal)  # canonical membership of the published delivery
    inventory = {row["relative_path"] for row in csv.DictReader((case.formal / "09_manifest/artifact_inventory.tsv").open(), delimiter="\t")}
    assert {"02_fastq/" + inherited_name, "02_fastq/" + case.new_fact["basename"]} <= inventory
    run_summary = case.run_summary_row(case.formal)
    assert run_summary["final_data_ready"] == "YES" and run_summary["delivery_completeness"] == "COMPLETE" and run_summary["brs_handoff_unit_count"] == "2"
    # The additive snapshot records the prior as parent and a payload that
    # includes the newly acquired unit.
    snapshot_identity = list(csv.DictReader((case.formal / "09_manifest/snapshot_identity.tsv").open(), delimiter="\t"))[0]
    prior_identity = list(csv.DictReader((case.prior.root / "09_manifest/snapshot_identity.tsv").open(), delimiter="\t"))[0]
    assert snapshot_identity["relation_to_parent"] == "ADDITIVE" and snapshot_identity["parent_snapshot_id"] == snapshot_id
    assert snapshot_identity["accepted_payload_sha256"] not in {"", prior_identity["accepted_payload_sha256"]}
    # Portability: move the whole delivery away, remove the prior snapshot, and
    # resolve the handoff and portable README links without it.
    moved = case.base / "moved-delivery"; shutil.move(str(case.formal), str(moved)); shutil.rmtree(case.prior.root)
    case.assert_handoff_resolves(moved)
    readme_text = (moved / "README.md").read_text()
    assert "(02_fastq/BRS001_handoff.tsv)" in readme_text
    assert "without re-downloading them" in readme_text  # Methods reports the additive acquisition truthfully
    for link in re.findall(r"\]\((02_fastq/[^)]+)\)", readme_text):
        assert (moved / link).is_file(), link

# Inherited source copy failure, target corruption and insufficient space must
# all fail closed and never leave a complete-looking self-contained delivery.
def additive_copier(predicate, action):
    def copier(source, target):
        return action(source, target) if predicate(pathlib.Path(source)) else shutil.copy2(source, target)
    return copier

def inherited_only(case):
    # macOS exposes TemporaryDirectory paths through /var while resolved
    # artifact paths use the canonical /private/var spelling.  Compare the
    # canonical paths so the inherited-copy fault injection reaches the same
    # source object on both supported platforms.
    return lambda source: source.resolve().is_relative_to(case.prior.root.resolve())

for label, action, expected_reason in (
        ("copy_failure", lambda source, target: (_ for _ in ()).throw(OSError("inherited source vanished")), "INHERITED_ARTIFACT_COPY_FAILED"),
        ("target_corruption", None, "MD5_MISMATCH"),
):
    with tempfile.TemporaryDirectory() as tmp:
        case = AdditiveCase(pathlib.Path(tmp)); prior_bytes = case.prior.fastq.read_bytes()
        if label == "target_corruption":
            def corrupt(source, target):
                shutil.copy2(source, target); data = bytearray(target.read_bytes()); data[4] ^= 1; target.write_bytes(data)
                with gzip.open(target, "rb") as handle: handle.read()
            action = corrupt
        state = case.run(copier=additive_copier(inherited_only(case), action))
        assert state == deliver.FAILURE and not case.formal.exists(), label
        assert len(case.runner.calls) == 1
        workflow = case.workflow_row(case.candidate)
        assert workflow["top_level_result"] == "FAILURE" and expected_reason in workflow["reason_codes"], (label, workflow["reason_codes"])
        assert not (case.candidate / "02_fastq/BRS001_handoff.tsv").exists(), label
        summary = case.run_summary_row(case.candidate)
        assert summary["final_data_ready"] == "NO" and summary["brs_handoff_unit_count"] == "0", label
        assert summary["primary_reason_code"] == expected_reason or expected_reason in workflow["reason_codes"], label
        reconciliation = {row["artifact_id"]: row for row in csv.DictReader((case.candidate / "09_manifest/artifact_reconciliation.tsv").open(), delimiter="\t")}
        assert reconciliation[case.prior.expected[0]["artifact_id"]]["artifact_origin"] == "INHERITED_SNAPSHOT", label
        assert case.prior.fastq.read_bytes() == prior_bytes, label

with tempfile.TemporaryDirectory() as tmp:
    case = AdditiveCase(pathlib.Path(tmp))
    total = case.prior.fact["expected_bytes"] + case.new_fact["expected_bytes"]
    inherited_bytes = case.prior.fact["expected_bytes"]
    required = 3 * total + deliver.tree_file_bytes(case.metadata) + inherited_bytes
    state = case.run(free=required - 1)
    assert state == deliver.FAILURE and not case.runner.captured and not case.formal.exists()
    assert "DISK_GATE_FAILED" in case.workflow_row(case.candidate)["reason_codes"]
with tempfile.TemporaryDirectory() as tmp:
    case = AdditiveCase(pathlib.Path(tmp))
    total = case.prior.fact["expected_bytes"] + case.new_fact["expected_bytes"]
    required = 3 * total + deliver.tree_file_bytes(case.metadata) + case.prior.fact["expected_bytes"]
    assert case.run(free=required) == deliver.SUCCESS and case.runner.captured == [b"SRR2\n"]

# Recovery completes an unfinished additive occurrence by requalifying and
# copying the inherited artifact from the accepted source snapshot; it never
# bypasses the inherited-copy or target-side verification requirements.
def blocked_rename(source_path, target_path):
    raise deliver.AtomicRenameError("PUBLICATION_TARGET_EXISTS", source_path, target_path, 17)

with tempfile.TemporaryDirectory() as tmp:
    case = AdditiveCase(pathlib.Path(tmp), candidate_name="formal/.GSE1.candidate.additive", work_name="formal/.GSE1.work.additive")
    prior_bytes = case.prior.fastq.read_bytes(); inherited_name = case.prior.fact["basename"]
    assert case.run(renamer=blocked_rename) == deliver.FAILURE and not case.formal.exists()
    (case.candidate / "02_fastq" / inherited_name).unlink()  # occurrence interrupted before materialization
    assert case.resume() == deliver.SUCCESS
    assert (case.formal / "02_fastq" / inherited_name).read_bytes() == prior_bytes
    assert (case.formal / "02_fastq" / case.new_fact["basename"]).is_file()
    case.assert_handoff_resolves(case.formal)
    reconciliation = {row["artifact_id"]: row for row in csv.DictReader((case.formal / "09_manifest/artifact_reconciliation.tsv").open(), delimiter="\t")}
    inherited = reconciliation[case.prior.expected[0]["artifact_id"]]
    assert inherited["artifact_origin"] == "INHERITED_SNAPSHOT" and inherited["source_snapshot_id"] == case.prior.classification["snapshot_id"]
    assert case.run_summary_row(case.formal)["final_data_ready"] == "YES"

with tempfile.TemporaryDirectory() as tmp:
    case = AdditiveCase(pathlib.Path(tmp), candidate_name="formal/.GSE1.candidate.additive", work_name="formal/.GSE1.work.additive")
    assert case.run(renamer=blocked_rename) == deliver.FAILURE and not case.formal.exists()
    # Even when the retained copies are already present and intact, recovery
    # requalifies the accepted source and re-binds provenance before publishing.
    assert case.resume() == deliver.SUCCESS
    reconciliation = {row["artifact_id"]: row for row in csv.DictReader((case.formal / "09_manifest/artifact_reconciliation.tsv").open(), delimiter="\t")}
    inherited = reconciliation[case.prior.expected[0]["artifact_id"]]
    assert inherited["artifact_origin"] == "INHERITED_SNAPSHOT" and inherited["source_snapshot_id"] == case.prior.classification["snapshot_id"]
    case.assert_handoff_resolves(case.formal)

with tempfile.TemporaryDirectory() as tmp:
    case = AdditiveCase(pathlib.Path(tmp), candidate_name="formal/.GSE1.candidate.additive", work_name="formal/.GSE1.work.additive")
    prior_bytes = case.prior.fastq.read_bytes(); inherited_name = case.prior.fact["basename"]
    assert case.run(renamer=blocked_rename) == deliver.FAILURE and not case.formal.exists()
    # A target copy corrupted in the retained occurrence must be re-copied from
    # the accepted source and re-verified; recovery never trusts it in place.
    damaged = case.candidate / "02_fastq" / inherited_name
    corrupted = bytearray(damaged.read_bytes()); corrupted[4] ^= 1; damaged.write_bytes(corrupted)
    assert damaged.read_bytes() != prior_bytes
    assert case.resume() == deliver.SUCCESS
    repaired_bytes = (case.formal / "02_fastq" / inherited_name).read_bytes()
    assert repaired_bytes == prior_bytes
    reconciliation = {row["artifact_id"]: row for row in csv.DictReader((case.formal / "09_manifest/artifact_reconciliation.tsv").open(), delimiter="\t")}
    inherited = reconciliation[case.prior.expected[0]["artifact_id"]]
    assert inherited["artifact_origin"] == "INHERITED_SNAPSHOT" and inherited["local_sha256"] == hashlib.sha256(prior_bytes).hexdigest()

with tempfile.TemporaryDirectory() as tmp:
    case = AdditiveCase(pathlib.Path(tmp), candidate_name="formal/.GSE1.candidate.additive", work_name="formal/.GSE1.work.additive")
    assert case.run(renamer=blocked_rename) == deliver.FAILURE and not case.formal.exists()
    (case.candidate / "02_fastq" / case.prior.fact["basename"]).unlink()
    case.prior.fastq.unlink()  # accepted source disappears before recovery
    assert case.resume() == deliver.FAILURE
    assert not case.formal.exists()
    workflow = case.workflow_row(case.candidate)
    assert workflow["top_level_result"] == "FAILURE" and not (case.candidate / "02_fastq/BRS001_handoff.tsv").exists()
    assert case.run_summary_row(case.candidate)["final_data_ready"] == "NO"

# Metadata authorization accepts a complete controlled set beyond the former
# 8-SRR/16-FASTQ/10-GiB policy; the exact set and direct-FTP facts remain
# required.  No large files are created.
with tempfile.TemporaryDirectory() as temporary:
    base = pathlib.Path(temporary)
    approved_srrs = [f"SRR{index}" for index in range(1, 10)]
    approved_bytes = ("".join(srr + "\n" for srr in approved_srrs)).encode()
    approved_hash = hashlib.sha256(approved_bytes).hexdigest()
    metadata = base / "metadata"; (metadata / "preflight").mkdir(parents=True)
    (metadata / "execution_input.csv").write_bytes(approved_bytes)
    write_tsv(metadata / "metadata_validation_summary.tsv",
              ["validation_state", "download_authorized", "preflight_exit_code",
               "approved_srr_count", "approved_set_sha256", "validated_srr_count",
               "expected_artifact_hash", "expected_artifacts_frozen", "reason_codes"],
              [{"validation_state": "PASS", "download_authorized": "FALSE",
                "preflight_exit_code": "0", "approved_srr_count": "9",
                "approved_set_sha256": approved_hash, "validated_srr_count": "9",
                "expected_artifact_hash": "expected-hash",
                "expected_artifacts_frozen": "TRUE", "reason_codes": ""}])
    write_tsv(metadata / "phase_ii_branch_validation.tsv",
              ["branch_validation_state", "reason_codes"],
              [{"branch_validation_state": "PASS", "reason_codes": ""}])
    context = types.SimpleNamespace(
        authorized=True, authorization_requested=False, metadata=metadata,
        approved={"srrs": approved_srrs, "sha256": approved_hash, "bytes": approved_bytes},
    )
    facts = [
        {"srr": srr, "basename": f"{srr}.fastq.gz", "remote_path": f"ftp.sra.ebi.ac.uk/vol1/{srr}.fastq.gz",
         "url": f"ftp.sra.ebi.ac.uk/vol1/{srr}.fastq.gz", "acquisition_route": "DIRECT_FASTQ_FTP",
         "expected_bytes": 1, "library_layout": "SINGLE", "mate": "SINGLE"}
        for srr in approved_srrs
    ] + [
        {"srr": srr, "basename": f"{srr}_2.fastq.gz", "remote_path": f"ftp.sra.ebi.ac.uk/vol1/{srr}_2.fastq.gz",
         "url": f"ftp.sra.ebi.ac.uk/vol1/{srr}_2.fastq.gz", "acquisition_route": "DIRECT_FASTQ_FTP",
         "expected_bytes": 1, "library_layout": "SINGLE", "mate": "SINGLE"}
        for srr in approved_srrs
    ]
    expected_rows = [{"expectation_disposition": "EXPECTED", "reason_codes": ""}
                     for _ in facts]
    with mock.patch.object(deliver, "parse_resolved_sets", return_value=(approved_srrs, {})), \
         mock.patch.object(deliver, "expected_file_facts", return_value=facts), \
         mock.patch.object(deliver, "read_expected_artifacts", return_value=(expected_rows, "expected-hash")):
        summary, _, resolved, returned_facts, _ = deliver.validate_metadata_authorization(context)
    assert summary["approved_srr_count"] == "9"
    assert resolved == approved_srrs and len(returned_facts) == 18

# The old byte threshold is absent from the controller gate.  A controlled
# >10-GiB estimate reaches the runner when simulated free space is sufficient.
with tempfile.TemporaryDirectory() as temporary:
    base = pathlib.Path(temporary); context, fact, source = case_setup(base)
    fact["expected_bytes"] = 11 * 1024**3
    runner = Runner(source, codes=(1,))
    context.authorized = True
    with mock.patch.object(deliver, "parse_resolved_sets", return_value=(["SRR1"], {})), \
         mock.patch.object(deliver, "expected_file_facts", return_value=[fact]), \
         mock.patch.object(deliver.shutil, "disk_usage", return_value=types.SimpleNamespace(free=100 * 1024**3)):
        state = deliver.DeliveryController(workflow_runner=runner).run(context)
    assert state == deliver.FAILURE and len(runner.calls) == 1
    observations = list(csv.DictReader((context.candidate / "09_manifest/configuration_snapshot.tsv").open(), delimiter="\t"))
    assert "safety_limit_bytes" not in {row["component"] for row in observations}

def proceed_context(base):
    existing_context, fact, source = case_setup(base)
    identity_root = existing_context.identity
    metadata_root = existing_context.metadata
    candidate = pathlib.Path(base) / ".GSE1.candidate.proceed"
    work = candidate / "work"
    formal = pathlib.Path(base) / "GSE1"
    candidate.mkdir(); work.mkdir()
    handoff = candidate / deliver.PROCEED_HANDOFF_NAME
    handoff.write_text("\n".join((
        "schema=SOP_GEO_002_PROCEED_HANDOFF_V0.7",
        "gse_accession=GSE1",
        f"candidate={candidate}",
        "run_identifier=proceed",
        "token=test-token",
    )) + "\n")
    context = deliver.Context("GSE1", identity_root, candidate, work, formal, ROOT, pathlib.Path(base) / "tools", metadata_root, False)
    context.formal_root = pathlib.Path(base)
    context.authorization_handoff = handoff
    return context, fact, source, metadata_root


# The production-shaped Proceed path writes and validates the existing v0.6
# checkpoint before the first runner call.  Expected and approved facts remain
# in their existing records; the handoff is only a transient control.
with tempfile.TemporaryDirectory() as temporary:
    base = pathlib.Path(temporary); context, fact, source, metadata_root = proceed_context(base)
    observed = {}

    class CheckpointRunner(Runner):
        def run_full(self, execution_input, outdir, root):
            workflow = list(csv.DictReader((context.candidate / "09_manifest/workflow_manifest.tsv").open(), delimiter="\t"))[0]
            observed.update(workflow)
            # The controller validates SCOPE_AUTH_FROZEN before advancing the
            # existing workflow checkpoint to the attempt boundary.  The
            # runner therefore observes the validated, current checkpoint.
            assert deliver.validate_recovery_manifest(context.candidate, base, "GSE1")["row"]["checkpoint_stage"] == "ACQUISITION_ATTEMPT_STARTED"
            return super().run_full(execution_input, outdir, root)

    runner = CheckpointRunner(source)
    summary = {"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0"}
    with mock.patch.object(deliver, "validate_metadata_authorization", return_value=(summary, metadata_root / "preflight", ["SRR1"], [fact], {})), mock.patch.object(deliver, "parse_resolved_sets", return_value=(['SRR1'], {})), mock.patch.object(deliver, "expected_file_facts", return_value=[fact]), mock.patch.object(deliver.shutil, "disk_usage", return_value=types.SimpleNamespace(free=100 * 1024**3)):
        state = deliver.DeliveryController(workflow_runner=runner).run(context)
    assert state == deliver.SUCCESS and len(runner.calls) == 1 and context.formal.exists()
    assert observed["original_acquisition_authorization"] == "TRUE" and observed["checkpoint_stage"] == "ACQUISITION_ATTEMPT_STARTED"
    assert observed["approved_srrs_sha256"] == context.approved["sha256"] and observed["expected_artifacts_sha256"] == context.expected_hash
    assert not (context.formal / deliver.PROCEED_HANDOFF_NAME).exists()

# A failure immediately after the valid attempt checkpoint, before the runner
# is entered, retains that already durable occurrence and invokes no runner.
with tempfile.TemporaryDirectory() as temporary:
    base = pathlib.Path(temporary); context, fact, source, metadata_root = proceed_context(base)
    runner = Runner(source)
    original_checkpoint = deliver.write_workflow_checkpoint
    def fail_after_attempt_checkpoint(ctx, stage, top=deliver.FAILURE, reasons=()):
        result = original_checkpoint(ctx, stage, top, reasons)
        if stage == "ACQUISITION_ATTEMPT_STARTED":
            raise RuntimeError("injected post-checkpoint pre-runner failure")
        return result
    summary = {"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0"}
    with mock.patch.object(deliver, "validate_metadata_authorization", return_value=(summary, metadata_root / "preflight", ["SRR1"], [fact], {})), mock.patch.object(deliver, "parse_resolved_sets", return_value=(['SRR1'], {})), mock.patch.object(deliver, "expected_file_facts", return_value=[fact]), mock.patch.object(deliver, "write_workflow_checkpoint", side_effect=fail_after_attempt_checkpoint), mock.patch.object(deliver.shutil, "disk_usage", return_value=types.SimpleNamespace(free=100 * 1024**3)):
        state = deliver.DeliveryController(workflow_runner=runner).run(context)
    assert state == deliver.FAILURE and not runner.calls
    recovery = deliver.validate_recovery_manifest(context.candidate, base, "GSE1")
    assert recovery["row"]["checkpoint_stage"] == "ACQUISITION_ATTEMPT_STARTED"
    assert recovery["row"]["original_acquisition_authorization"] == "TRUE"

# A checkpoint write failure leaves no valid resumable occurrence and no runner
# call; the launcher cleanup seam owns removal of the exact preauthorization root.
with tempfile.TemporaryDirectory() as temporary:
    base = pathlib.Path(temporary); context, fact, source, metadata_root = proceed_context(base)
    runner = Runner(source)
    summary = {"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0"}
    original_checkpoint = deliver.write_workflow_checkpoint
    def fail_initial_checkpoint(ctx, stage, top=deliver.FAILURE, reasons=()):
        if stage == "SCOPE_AUTH_FROZEN":
            raise OSError("injected checkpoint failure")
        return original_checkpoint(ctx, stage, top, reasons)
    with mock.patch.object(deliver, "validate_metadata_authorization", return_value=(summary, metadata_root / "preflight", ["SRR1"], [fact], {})), mock.patch.object(deliver, "parse_resolved_sets", return_value=(['SRR1'], {})), mock.patch.object(deliver, "expected_file_facts", return_value=[fact]), mock.patch.object(deliver, "write_workflow_checkpoint", side_effect=fail_initial_checkpoint), mock.patch.object(deliver.shutil, "disk_usage", return_value=types.SimpleNamespace(free=100 * 1024**3)):
        state = deliver.DeliveryController(workflow_runner=runner).run(context)
    assert state == deliver.FAILURE and not runner.calls
    # The existing failure projection may write a terminal diagnostic record,
    # but the injected failure must not leave a valid resumable checkpoint.
    recovery_manifest = context.candidate / "09_manifest/workflow_manifest.tsv"
    assert recovery_manifest.exists()
    try:
        deliver.validate_recovery_manifest(context.candidate, base, "GSE1")
    except deliver.LifecycleError:
        pass
    else:
        raise AssertionError("injected checkpoint failure left a valid recovery checkpoint")

# A first-run technical failure occurs after the validated checkpoint and is
# therefore retained for the existing recovery path.
with tempfile.TemporaryDirectory() as temporary:
    base = pathlib.Path(temporary); context, fact, source, metadata_root = proceed_context(base)
    runner = Runner(source, codes=(1,))
    summary = {"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0"}
    with mock.patch.object(deliver, "validate_metadata_authorization", return_value=(summary, metadata_root / "preflight", ["SRR1"], [fact], {})), mock.patch.object(deliver, "parse_resolved_sets", return_value=(['SRR1'], {})), mock.patch.object(deliver, "expected_file_facts", return_value=[fact]), mock.patch.object(deliver.shutil, "disk_usage", return_value=types.SimpleNamespace(free=100 * 1024**3)):
        state = deliver.DeliveryController(workflow_runner=runner).run(context)
    assert state == deliver.FAILURE and len(runner.calls) == 1
    assert deliver.validate_recovery_manifest(context.candidate, base, "GSE1")["row"]["original_acquisition_authorization"] == "TRUE"

print("PASS: delivery controller fault injection, typed states, provenance, and publication ordering")
# Disk estimation is derived from the actual preflight footprint rather than a
# fixed platform-wide reserve.
with tempfile.TemporaryDirectory() as temporary:
    footprint=pathlib.Path(temporary); (footprint/"nested").mkdir()
    (footprint/"a").write_bytes(b"123"); (footprint/"nested/b").write_bytes(b"4567")
    assert deliver.tree_file_bytes(footprint)==7
assert "20*1024**3" not in (ROOT/"python/deliver.py").read_text().replace(" ","")
