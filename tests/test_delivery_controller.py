#!/usr/bin/env python3

import csv, errno, gzip, hashlib, os, pathlib, shutil, sys, tempfile, types
from unittest import mock

ROOT=pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/"python"))
import deliver
from delivery_core import RECONCILIATION_FIELDS, SCHEMA, extract_unique_srr_token, reconcile_files, write_expected_artifacts
from snapshot_lifecycle import current_scope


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

def case_setup(tmp):
    base=pathlib.Path(tmp); ident=base/"identity"; identity(ident); work=base/"work"; candidate=base/"candidate"; formal=base/"formal"; work.mkdir()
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
entry=(ROOT/"SOP_GEO_002_v1.5.0.R").read_text()
assert entry.index('validator <- file.path(project_root, "python", "validate_phase_ii_metadata.py")') < entry.index("metadata_status <-") < entry.rindex("delivery_status <-")
for token in ("--maintainer-metadata-only","--metadata-validation-dir","--proceed-handoff"):
    assert token in entry
assert "--authorized-download" not in entry

# Additive production path retains the exact physical delta input while the
# full logical approved/expected authorities remain unchanged.
with tempfile.TemporaryDirectory() as tmp:
    base = pathlib.Path(tmp); prior_identity = base / "prior-identity"; identity(prior_identity)
    current_identity = base / "current-identity"; identity(current_identity)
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
    prior_root = base / "formal" / "GSE1-prior"; prior_root.mkdir(parents=True)
    prior_fastq = prior_root / "02_fastq" / "SRX1_SRR1.fastq.gz"; prior_fact = gzip_file(prior_fastq); prior_fact.update(srr="SRR1")
    prior_expected = {"gse_accession": "GSE1", "gsm_accession": "GSM1", "srx_accession": "SRX1", "srr_accession": "SRR1", "artifact_id": "SRR1|SINGLE|SRX1_SRR1.fastq.gz", "library_layout": "SINGLE", "artifact_role": "SINGLE", "acquisition_route": "DIRECT_FASTQ_FTP", "source_url": "ftp://host/SRX1_SRR1.fastq.gz", "source_basename": "SRX1_SRR1.fastq.gz", "expected_local_basename": "SRX1_SRR1.fastq.gz", "source_md5": prior_fact["remote_md5"], "expected_bytes": str(prior_fact["expected_bytes"]), "fetchngs_remote_path": "ftp://host/SRX1_SRR1.fastq.gz", "fetchngs_remote_basename": "SRX1_SRR1.fastq.gz", "fetchngs_local_basename": "SRX1_SRR1.fastq.gz", "source_comparison_state": "MATCH", "expectation_disposition": "EXPECTED", "reason_codes": "", "evidence_reference": "fixture", "freeze_utc": "2026-01-01T00:00:00Z"}
    prior_manifest_dir = prior_root / "09_manifest"; prior_manifest_dir.mkdir()
    write_expected_artifacts(prior_manifest_dir, [prior_expected])
    prior_scope = current_scope("GSE1", prior_identity, prior_manifest_dir)
    prior_recon = {"artifact_id": prior_expected["artifact_id"], "gse_accession": "GSE1", "gsm_accession": "GSM1", "srx_accession": "SRX1", "srr_accession": "SRR1", "artifact_role": "SINGLE", "expected_basename": prior_expected["expected_local_basename"], "observed_relative_path": "02_fastq/SRX1_SRR1.fastq.gz", "expected_bytes": prior_expected["expected_bytes"], "observed_bytes": prior_expected["expected_bytes"], "remote_md5": prior_expected["source_md5"], "local_md5": prior_fact["remote_md5"], "local_sha256": hashlib.sha256(prior_fastq.read_bytes()).hexdigest(), "gzip_integrity": "PASS", "mapping": "CONFIRMED", "file_qualification": "QUALIFIED", "srr_completeness": "COMPLETE", "observation": "PRESENT", "source_snapshot_id": "snapshot-prior", "source_artifact_ref": f"snapshot-prior#artifact_id={prior_expected['artifact_id']}"}
    write_tsv(prior_manifest_dir / "artifact_reconciliation.tsv", RECONCILIATION_FIELDS, [prior_recon])
    prior = {"path": str(prior_root), "classification": "ACCEPTED_FORMAL", "gse_accession": "GSE1", "snapshot_id": "snapshot-prior", "snapshot_kind": "ACCEPTED_DELIVERY", "provenance_status": "V05_NATIVE", "delivery_completeness": "COMPLETE", "relation_to_parent": "ROOT", "parent_snapshot_id": ""}
    prior.update(prior_scope)
    new_source = base / "new-source" / "SRX1_SRR2.fastq.gz"; new_fact = gzip_file(new_source); new_fact.update(srr="SRR2")
    current_expected = [prior_expected, dict(prior_expected, srr_accession="SRR2", artifact_id="SRR2|SINGLE|SRX1_SRR2.fastq.gz", source_url="ftp://host/SRX1_SRR2.fastq.gz", source_basename="SRX1_SRR2.fastq.gz", expected_local_basename="SRX1_SRR2.fastq.gz", fetchngs_remote_path="ftp://host/SRX1_SRR2.fastq.gz", fetchngs_remote_basename="SRX1_SRR2.fastq.gz", fetchngs_local_basename="SRX1_SRR2.fastq.gz", source_md5=new_fact["remote_md5"], expected_bytes=str(new_fact["expected_bytes"]))]
    metadata = base / "metadata"; expected_hash = write_expected_artifacts(metadata, current_expected); (metadata / "preflight").mkdir(parents=True); (metadata / "metadata_validation_summary.tsv").write_text("validation_state\tdownload_authorized\tpreflight_exit_code\nPASS\tFALSE\t0\n"); (metadata / "phase_ii_branch_validation.tsv").write_text("branch_validation_state\treason_codes\nPASS\t\n")
    candidate = base / "candidate"; work = base / "work"; formal = base / "formal" / "GSE1-additive"; work.mkdir()

    class AdditiveRunner:
        def __init__(self): self.calls = []; self.captured = []
        def probe(self, root): return observations()
        def run_full(self, execution_input, outdir, root):
            execution_input = pathlib.Path(execution_input); outdir = pathlib.Path(outdir); root = pathlib.Path(root)
            self.calls.append(execution_input); self.captured.append(execution_input.read_bytes())
            (root / "logs").mkdir(parents=True); (root / "reports").mkdir(parents=True)
            (root / "full_download_override.config").write_text(deliver.full_override_config_text()); (root / ".nextflow.log").write_text("WorkflowStats[succeededCount=1; failedCount=0; retriesCount=0]\n")
            write_tsv(root / "logs/download.trace.txt", ["task_id", "hash", "native_id", "name", "status", "exit", "attempt"], [{"task_id": "1", "hash": "aa/bb", "native_id": "123", "name": "TASK (SRR2)", "status": "COMPLETED", "exit": "0", "attempt": "1"}])
            (root / "logs/download.command.json").write_text("[]\n"); (root / "reports/download.report.html").write_text("report\n")
            target = outdir / "fastq" / new_source.name; target.parent.mkdir(parents=True); shutil.copy2(new_source, target)
            return {"exit_code": 0, "trace_path": root / "logs/download.trace.txt", "nextflow_log": root / ".nextflow.log", "provenance": {"override_config_sha256": "x", "workflow_path_sha256": "y", "conda_launcher_shim": "shim", "conda_launcher_python": "python"}}

    context = deliver.Context("GSE1", current_identity, candidate, work, formal, base, base / "tools", metadata, True); context.formal_root = base / "formal"
    runner = AdditiveRunner(); summary = {"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0"}
    with mock.patch.object(deliver, "discover_prior_candidates", return_value=[prior]), mock.patch.object(deliver, "validate_metadata_authorization", return_value=(summary, metadata / "preflight", ["SRR1", "SRR2"], [prior_fact, new_fact], {})), mock.patch.object(deliver, "read_expected_artifacts", return_value=(current_expected, expected_hash)), mock.patch.object(deliver, "parse_resolved_sets", return_value=(["SRR2"], {})), mock.patch.object(deliver, "expected_file_facts", return_value=[new_fact]), mock.patch.object(deliver.shutil, "disk_usage", return_value=types.SimpleNamespace(free=100 * 1024**3)):
        state = deliver.DeliveryController(workflow_runner=runner).run(context)
    assert state == deliver.SUCCESS and formal.is_dir() and runner.captured == [b"SRR2\n"]
    assert (formal / "09_manifest/additive_execution_input.csv").read_bytes() == runner.captured[0]
    assert (formal / "09_manifest/additive_execution_input.sha256").read_text().split()[0] == hashlib.sha256(runner.captured[0]).hexdigest()
    workflow = list(csv.DictReader((formal / "09_manifest/workflow_manifest.tsv").open(), delimiter="\t"))[0]
    assert workflow["physical_execution_mode"] == "ADDITIVE_DELTA" and workflow["physical_execution_input_file"] == "additive_execution_input.csv"
    assert workflow["physical_execution_input_sha256"] == hashlib.sha256(runner.captured[0]).hexdigest()
    assert workflow["approved_srr_count"] == "2" and workflow["expected_file_count"] == "2" and workflow["delivery_completeness"] == "COMPLETE"
    assert (formal / "09_manifest/expected_artifacts.tsv").read_bytes() == (metadata / "expected_artifacts.tsv").read_bytes()
    reconciliation = list(csv.DictReader((formal / "09_manifest/artifact_reconciliation.tsv").open(), delimiter="\t"))
    assert {row["artifact_id"] for row in reconciliation} == {item["artifact_id"] for item in current_expected}
    assert {row["artifact_origin"] for row in reconciliation} == {"INHERITED_SNAPSHOT", "CURRENT_ACQUISITION"}
    assert prior_fastq.exists() and (formal / "09_manifest/execution_input.csv").read_bytes() != runner.captured[0]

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
