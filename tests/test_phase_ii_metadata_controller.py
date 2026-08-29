#!/usr/bin/env python3

import csv, hashlib, json, os, pathlib, shutil, sys, tempfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from deliver import TechnicalFailure, load_dependency_expectations, _product_platform
from delivery_core import SCHEMA, expected_file_facts
from phase_ii_provenance import compare_file_facts
from validate_phase_ii_metadata import (MetadataValidationController, NextflowMetadataRunner, EXIT_CODES,
                                        override_config_text, validate_no_task_retries)
import validate_phase_ii_metadata as metadata_validation


TEST_PLATFORM = _product_platform()
TEST_WGET_VERSION = "1.20.3" if TEST_PLATFORM == "darwin-arm64" else "1.20.1"
TEST_WGET_SUBDIR = "osx-arm64" if TEST_PLATFORM == "darwin-arm64" else "linux-64"
TEST_WGET_LOCK_NAME = ("conda_explicit_spec_osx_arm64_wget_1.20.3.txt"
                       if TEST_PLATFORM == "darwin-arm64"
                       else "conda_explicit_spec_linux_x86_64_wget_1.20.1.txt")
TEST_WGET_PACKAGE = ("wget-1.20.3-h470526e_1.tar.bz2"
                     if TEST_PLATFORM == "darwin-arm64"
                     else "wget-1.20.1-h22169c7_0.tar.bz2")
TEST_WGET_BUILD = "h470526e_1" if TEST_PLATFORM == "darwin-arm64" else "h22169c7_0"


def write_tsv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)


def identity(root, branches=None, source_branches=None):
    root.mkdir(); source = root / "source"; source.mkdir()
    branches = branches or [(1,"GSM1","SRX1"),(2,"GSM1","SRX1")]
    source_branches = source_branches or branches
    ena = source / "ena.tsv"
    records = []
    for number,gsm,srx in source_branches:
        records.append({"run_accession":f"SRR{number}","experiment_accession":srx,"library_layout":"SINGLE",
                        "fastq_ftp":f"ftp.sra.ebi.ac.uk/vol1/SRR{number}.fastq.gz","fastq_md5":str(number)*32,
                        "fastq_bytes":str(number*100)})
    write_tsv(ena, list(records[0]), records)
    digest = hashlib.sha256(ena.read_bytes()).hexdigest()
    write_tsv(root / "metadata_evidence.tsv",
              ["source_system","raw_response_path","response_sha256"],
              [{"source_system":"ENA","raw_response_path":"source/ena.tsv","response_sha256":digest}])
    approved = ("".join(f"SRR{number}\n" for number,_,_ in sorted(branches))).encode(); approved_hash = hashlib.sha256(approved).hexdigest()
    (root / "approved_srrs.txt").write_bytes(approved)
    (root / "approved_srrs.sha256").write_text(f"{approved_hash}  approved_srrs.txt\n")
    write_tsv(root / "identity_summary.tsv",
              ["schema_version","gse_accession","top_level_result","approved_set_sha256","approved_srr_count"],
              [{"schema_version":SCHEMA,"gse_accession":"GSE1","top_level_result":"SUCCESS",
                "approved_set_sha256":approved_hash,"approved_srr_count":len(branches)}])
    fields = ["gse_accession","gsm_accession","srx_accession","srr_accession","assay_eligibility","identity_state","approval_state"]
    write_tsv(root / "accession_manifest.tsv", fields,
              [{"gse_accession":"GSE1","gsm_accession":gsm,"srx_accession":srx,"srr_accession":f"SRR{number}",
                "assay_eligibility":"ELIGIBLE","identity_state":"CONFIRMED","approval_state":"APPROVED"} for number,gsm,srx in branches])
    return ena


def fetchngs_outputs(root, runs=(1,2), mutation=None):
    sheet = []
    for number in runs:
        sheet.append({"run_accession":f"SRR{number}","experiment_accession":"SRX1","library_layout":"SINGLE",
                      "fastq_ftp":f"ftp://ftp.sra.ebi.ac.uk/vol1/SRR{number}.fastq.gz",
                      "fastq_md5":str(number)*32,"fastq_bytes":str(number*100),
                      "fastq_1":f"SRX1_SRR{number}.fastq.gz","fastq_2":""})
    if mutation: mutation(sheet)
    write_tsv(root / "samplesheet/samplesheet.csv", list(sheet[0]), sheet)
    # Rewrite comma-delimited files required by fetchngs parsers.
    for path, fields, rows in ((root / "samplesheet/samplesheet.csv", list(sheet[0]), sheet),
                               (root / "samplesheet/id_mappings.csv", ["run_accession"], [{"run_accession":f"SRR{x}"} for x in runs])):
        with path.open("w", newline="") as handle:
            writer=csv.DictWriter(handle, fields, lineterminator="\n"); writer.writeheader(); writer.writerows(rows)
    runinfo_rows=[{"run_accession":f"SRR{x}"} for x in runs]
    for number in runs:
        write_tsv(root / f"metadata/SRR{number}.runinfo.tsv", ["run_accession"], runinfo_rows)


class DownloadRunner:
    def __init__(self): self.calls = 0
    def run(self, *args): self.calls += 1; raise AssertionError("download runner called")


class PreflightRunner:
    def __init__(self, runs=(1,2), mutation=None, failure=None, expected_runs=(1,2), trace_mode="single"):
        self.runs=runs; self.expected_runs=expected_runs; self.mutation=mutation; self.failure=failure; self.trace_mode=trace_mode; self.probes=0; self.calls=0
    def probe(self, root):
        self.probes += 1
        if self.failure: raise TechnicalFailure([self.failure], [{"schema_version":SCHEMA,"component":"probe","expected":"x","observed":"y","executable_path":"/exact","probe_exit_code":0,"sanitized_raw_evidence":"y"}])
        return []
    def run(self, execution, outdir, root):
        self.calls += 1
        assert execution.read_bytes() == "".join(f"SRR{x}\n" for x in sorted(self.expected_runs)).encode() and not outdir.exists()
        fetchngs_outputs(outdir, self.runs, self.mutation)
        trace=root/"logs/preflight.trace.txt"
        if self.trace_mode != "missing":
            trace_rows=[{"task_id":str(index),"hash":f"aa/{index}","native_id":str(100+index),"name":f"NFCORE_FETCHNGS:SRA:SRA_IDS_TO_RUNINFO (SRR{x})","status":"COMPLETED","exit":"0","attempt":"1"} for index,x in enumerate(self.expected_runs,1)]
            if self.trace_mode=="duplicate": trace_rows.append(dict(trace_rows[0]))
            if self.trace_mode=="attempt": trace_rows[0]["attempt"]="2"
            if self.trace_mode=="missing_attempt": trace_rows[0]["attempt"]=""
            if self.trace_mode=="bad_attempt": trace_rows[0]["attempt"]="bad"
            if self.trace_mode=="status": trace_rows[0]["status"]="FAILED"
            if self.trace_mode=="missing_exit": trace_rows[0]["exit"]=""
            if self.trace_mode=="bad_exit": trace_rows[0]["exit"]="NA"
            if self.trace_mode=="nonzero_exit": trace_rows[0]["exit"]="1"
            if self.trace_mode=="malformed": trace_rows[0]["name"]="NFCORE_FETCHNGS:SRA:SRA_IDS_TO_RUNINFO (bad)"
            write_tsv(trace,["task_id","hash","native_id","name","status","exit","attempt"],trace_rows)
        return {"exit_code":0,"start_utc":"s","end_utc":"e","command":["nextflow","--skip_fastq_download"],"observations":[],"trace_path":trace}


def run_case(runs=(1,2), mutation=None, failure=None, corrupt_source=False, existing_root=False, branches=None, source_branches=None, trace_mode="single"):
    holder=tempfile.TemporaryDirectory(); base=pathlib.Path(holder.name); ident=base/"identity"; ena=identity(ident,branches,source_branches)
    if corrupt_source: ena.write_text(ena.read_text()+"corrupt")
    validation=base/"validation"
    if existing_root:
        validation.mkdir()
        for relative in ("samplesheet/samplesheet.csv","samplesheet/id_mappings.csv","metadata/stale.runinfo.tsv"):
            path=validation/relative; path.parent.mkdir(parents=True,exist_ok=True); path.write_text("stale")
    expected_runs=tuple(number for number,_,_ in (branches or [(1,"GSM1","SRX1"),(2,"GSM1","SRX1")]))
    preflight=PreflightRunner(runs,mutation,failure,expected_runs,trace_mode); download=DownloadRunner()
    state=MetadataValidationController(preflight,download).run(ident,validation)
    return holder,validation,state,preflight,download


def read_one(path): return list(csv.DictReader(path.open(),delimiter="\t"))[0]


# Exact independent ENA/fetchngs physical facts pass despite ftp:// spelling variance.
h,root,state,pre,download=run_case(); assert state=="PASS" and EXIT_CODES[state]==0 and pre.calls==1 and download.calls==0
summary=read_one(root/"metadata_validation_summary.tsv"); assert summary["download_authorized"]=="FALSE" and "top_level_result" not in summary and "delivery_state" not in summary
command_manifest=read_one(root/"command_manifest.tsv")
assert command_manifest["expected_fetchngs_tag"] == "1.12.0"
assert summary["validated_gsm_count"]==summary["validated_srx_count"]==summary["validated_branch_count"]=="1"
branch=read_one(root/"phase_ii_branch_validation.tsv")
assert branch["gsm_accession"]=="GSM1" and branch["srx_accession"]=="SRX1"
assert branch["approved_srrs"]=="SRR1;SRR2" and branch["branch_validation_state"]=="PASS"
expected=list(csv.DictReader((root/"expected_artifacts.tsv").open(),delimiter="\t")); assert len(expected)==2 and all(row["expectation_disposition"]=="EXPECTED" for row in expected)
assert expected[0]["source_basename"]==expected[0]["fetchngs_remote_basename"]=="SRR1.fastq.gz"
assert expected[0]["expected_local_basename"]=="SRX1_SRR1.fastq.gz"
assert len((root/"expected_artifacts.sha256").read_text().split())==2
audit=list(csv.DictReader((root/"topology_audit.tsv").open(),delimiter="\t")); assert len(audit)==2 and all(row["file_fact_comparison_state"]=="MATCH" for row in audit)
assert audit[0]["source_remote_basenames"]==audit[0]["fetchngs_remote_basenames"]=="SRR1.fastq.gz"
assert audit[0]["fetchngs_local_basenames"]=="SRX1_SRR1.fastq.gz"
assert not (root/"formal").exists(); h.cleanup()

# Independent GSE-level source evidence may include unselected sibling GSMs.
# Only the already-approved SRR authority participates in the selected-scope
# physical-fact comparison.
h,root,state,pre,download=run_case(
    branches=[(1,"GSM1","SRX1"),(2,"GSM1","SRX1")],
    source_branches=[(1,"GSM1","SRX1"),(2,"GSM1","SRX1"),(3,"GSM2","SRX2"),(4,"GSM2","SRX2")],
)
assert state=="PASS" and pre.calls==1 and download.calls==0
assert {row["srr_accession"] for row in csv.DictReader((root/"topology_audit.tsv").open(),delimiter="\t")}=={"SRR1","SRR2"}
h.cleanup()

# Metadata-only fetchngs rows retain remote URLs in fastq_1/fastq_2.  Recover
# the independent local basename from the pinned meta.id rule without treating
# the remote basename as the delivery name.
with tempfile.TemporaryDirectory() as tmp:
    sheet=pathlib.Path(tmp)/"metadata-only.csv"
    fields=["run_accession","experiment_accession","library_layout","fastq_ftp","fastq_md5","fastq_bytes","fastq_1","fastq_2"]
    remote="ftp.sra.ebi.ac.uk/vol1/SRR1.fastq.gz"
    with sheet.open("w",newline="") as handle:
        writer=csv.DictWriter(handle,fields); writer.writeheader()
        writer.writerow({"run_accession":"SRR1","experiment_accession":"SRX1","library_layout":"SINGLE",
                         "fastq_ftp":remote,"fastq_md5":"a"*32,"fastq_bytes":"100",
                         "fastq_1":remote,"fastq_2":""})
    metadata_only_facts=expected_file_facts(sheet)
    assert len(metadata_only_facts)==1
    assert metadata_only_facts[0]["remote_basename"]=="SRR1.fastq.gz"
    assert metadata_only_facts[0]["local_basename"]=="SRX1_SRR1.fastq.gz"

# The controller persists two complete approved branches without crossing the download boundary.
gse18156_shape=[(1,"GSM453868","SRX013340"),(2,"GSM453868","SRX013340"),
                (3,"GSM453869","SRX013341"),(4,"GSM453869","SRX013341")]
h,root,state,pre,download=run_case(runs=(1,2,3,4),branches=gse18156_shape)
assert state=="PASS" and download.calls==0 and not (root/"formal").exists()
branch_rows=list(csv.DictReader((root/"phase_ii_branch_validation.tsv").open(),delimiter="\t"))
assert [(row["gsm_accession"],row["srx_accession"],row["approved_srr_count"]) for row in branch_rows]==[("GSM453868","SRX013340","2"),("GSM453869","SRX013341","2")]
summary=read_one(root/"metadata_validation_summary.tsv")
assert summary["validated_gsm_count"]==summary["validated_srx_count"]==summary["validated_branch_count"]=="2"
h.cleanup()

# Existing identity retrieval outputs use identity_evidence.tsv; the GEO field ledger is not rewritten.
with tempfile.TemporaryDirectory() as tmp:
    base=pathlib.Path(tmp); ident=base/"identity"; identity(ident)
    (ident/"metadata_evidence.tsv").rename(ident/"identity_evidence.tsv")
    pre=PreflightRunner(); download=DownloadRunner()
    state=MetadataValidationController(pre,download).run(ident,base/"validation")
    assert state=="PASS" and pre.calls==1 and download.calls==0

# Exact-set subset/superset are review stops, never downloads.
for runs in ((1,), (1,2,3)):
    h,root,state,pre,download=run_case(runs=runs); assert state=="STOPPED_FOR_REVIEW" and EXIT_CODES[state]==2 and download.calls==0 and not (root/"formal").exists(),(runs,state); h.cleanup()

# Independent file-fact disagreements are explicit review stops.
mutations = {
 "layout": lambda rows: rows[0].update(library_layout="PAIRED"),
 "missing": lambda rows: rows[0].update(fastq_ftp="ftp://ftp.sra.ebi.ac.uk/vol1/other.fastq.gz"),
 "extra": lambda rows: rows[0].update(fastq_ftp=rows[0]["fastq_ftp"]+";ftp://ftp.sra.ebi.ac.uk/vol1/extra.fastq.gz",fastq_md5=rows[0]["fastq_md5"]+";"+"a"*32,fastq_bytes=rows[0]["fastq_bytes"]+";12"),
 "md5": lambda rows: rows[0].update(fastq_md5="f"*32),
 "bytes": lambda rows: rows[0].update(fastq_bytes="999"),
 "local_missing": lambda rows: rows[0].update(fastq_1=""),
 "local_duplicate": lambda rows: rows[1].update(fastq_1="SRX1_SRR1.fastq.gz"),
 "count": lambda rows: rows[0].update(fastq_ftp=rows[0]["fastq_ftp"]+";ftp://ftp.sra.ebi.ac.uk/vol1/SRR1_2.fastq.gz",fastq_md5=rows[0]["fastq_md5"]+";"+"a"*32,fastq_bytes=rows[0]["fastq_bytes"]+";12")}
for label,mutation in mutations.items():
    h,root,state,pre,download=run_case(mutation=mutation)
    if label in {"layout","extra","local_missing","local_duplicate","count"}: assert state=="FAILURE",label
    else:
        assert state=="STOPPED_FOR_REVIEW",label
        assert any(row["expectation_disposition"] != "EXPECTED" for row in csv.DictReader((root/"expected_artifacts.tsv").open(),delimiter="\t"))
    assert download.calls==0; h.cleanup()

# A true remote-basename disagreement stops, while PE local mate names remain independent facts.
source=[{"srr":"SRR1","library_layout":"SINGLE","source_remote_path":"ftp.sra.ebi.ac.uk/vol1/SRR1.fastq.gz","source_remote_basename":"wrong.fastq.gz","remote_md5":"a"*32,"expected_bytes":1}]
fetched=[{"srr":"SRR1","library_layout":"SINGLE","remote_path":"ftp://ftp.sra.ebi.ac.uk/vol1/SRR1.fastq.gz","remote_basename":"SRR1.fastq.gz","local_basename":"SRX1_SRR1.fastq.gz","remote_md5":"a"*32,"expected_bytes":1}]
row=compare_file_facts(source,fetched)[0]; assert row["comparison_state"]=="MISMATCH" and "REMOTE_FILE_BASENAME_MISMATCH" in row["reason_codes"]
with tempfile.TemporaryDirectory() as tmp:
    sheet=pathlib.Path(tmp)/"paired.csv"
    fields=["run_accession","experiment_accession","library_layout","fastq_ftp","fastq_md5","fastq_bytes","fastq_1","fastq_2"]
    with sheet.open("w",newline="") as handle:
        writer=csv.DictWriter(handle,fields); writer.writeheader(); writer.writerow({"run_accession":"SRR1","experiment_accession":"SRX1","library_layout":"PAIRED","fastq_ftp":"ftp://host/SRR1_1.fastq.gz;ftp://host/SRR1_2.fastq.gz","fastq_md5":"".join(["a"*32,";","b"*32]),"fastq_bytes":"10;20","fastq_1":"SRX1_SRR1_1.fastq.gz","fastq_2":"SRX1_SRR1_2.fastq.gz"})
    paired=expected_file_facts(sheet)
    assert [row["remote_basename"] for row in paired]==["SRR1_1.fastq.gz","SRR1_2.fastq.gz"]
    assert [row["local_basename"] for row in paired]==["SRX1_SRR1_1.fastq.gz","SRX1_SRR1_2.fastq.gz"]

# Source hash, runtime, and asset commit mismatches are technical failures before command execution.
h,root,state,pre,download=run_case(corrupt_source=True); assert state=="FAILURE" and pre.probes==pre.calls==download.calls==0; h.cleanup()

# Evidence candidates are resolved strictly and cannot escape through symlinks or lexical paths.
with tempfile.TemporaryDirectory() as tmp:
    base=pathlib.Path(tmp); ident=base/"identity"; ena=identity(ident); outside=base/"outside.tsv"; outside.write_bytes(ena.read_bytes())
    ena.unlink(); ena.symlink_to(outside)
    pre=PreflightRunner(); download=DownloadRunner(); state=MetadataValidationController(pre,download).run(ident,base/"validation")
    assert state=="FAILURE" and pre.probes==pre.calls==download.calls==0
for invalid_path in ("../outside.tsv","/tmp/outside.tsv"):
    with tempfile.TemporaryDirectory() as tmp:
        base=pathlib.Path(tmp); ident=base/"identity"; ena=identity(ident)
        digest=hashlib.sha256(ena.read_bytes()).hexdigest()
        write_tsv(ident/"metadata_evidence.tsv",["source_system","raw_response_path","response_sha256"],[{"source_system":"ENA","raw_response_path":invalid_path,"response_sha256":digest}])
        pre=PreflightRunner(); download=DownloadRunner(); state=MetadataValidationController(pre,download).run(ident,base/"validation")
        assert state=="FAILURE" and pre.probes==pre.calls==download.calls==0
for reason in ("RUNTIME_VERSION_MISMATCH","FETCHNGS_REVISION_MISMATCH"):
    h,root,state,pre,download=run_case(failure=reason); assert state=="FAILURE" and pre.probes==1 and pre.calls==download.calls==0
    assert reason in read_one(root/"metadata_validation_summary.tsv")["reason_codes"]; h.cleanup()

# Existing roots, including stale metadata markers, fail atomically before probes or commands.
h,root,state,pre,download=run_case(existing_root=True); assert state=="FAILURE" and pre.probes==pre.calls==download.calls==0
assert all((root/path).read_text()=="stale" for path in ("samplesheet/samplesheet.csv","samplesheet/id_mappings.csv","metadata/stale.runinfo.tsv")); h.cleanup()

# Trace cardinality is mandatory and any retry evidence is a technical failure.
with tempfile.TemporaryDirectory() as tmp:
    trace=pathlib.Path(tmp)/"trace.tsv"
    fields=["task_id","hash","native_id","name","status","exit","attempt"]
    write_tsv(trace,fields,[
        {"task_id":"1","hash":"aa/1","native_id":"101","name":"NFCORE_FETCHNGS:SRA:SRA_IDS_TO_RUNINFO (SRR1)","status":"COMPLETED","exit":"0","attempt":"1"},
        {"task_id":"2","hash":"aa/2","native_id":"102","name":"NFCORE_FETCHNGS:SRA:SRA_IDS_TO_RUNINFO (SRR2)","status":"COMPLETED","exit":"0","attempt":"1"}])
    assert validate_no_task_retries(trace,["SRR1","SRR2"])==[("SRR1",1),("SRR2",1)]
    for mode,reason in (("duplicate","FETCHNGS_TASK_RETRY_OBSERVED"),("attempt","FETCHNGS_TASK_RETRY_OBSERVED"),
                        ("missing_attempt","FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"),("bad_attempt","FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"),
                        ("status","FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"),("missing_exit","FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"),
                        ("bad_exit","FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"),("nonzero_exit","FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"),
                        ("malformed","FETCHNGS_TASK_TRACE_MISSING_OR_INVALID"),("missing","FETCHNGS_TASK_TRACE_MISSING_OR_INVALID")):
        h,root,state,pre,download=run_case(trace_mode=mode)
        actual_reasons=read_one(root/"metadata_validation_summary.tsv")["reason_codes"]
        assert state=="FAILURE" and reason in actual_reasons,(mode,state,actual_reasons)
        assert download.calls==0 and not (root/"formal").exists()
        h.cleanup()

# The production runner constructs the exact metadata-only command and explicit isolated artifacts.
class FakeCommandRunner:
    def __init__(self): self.commands=[]; self.run_calls=[]
    def probe(self, command, env, cwd):
        text=" ".join(map(str,command)); executable=pathlib.Path(command[0]).name; self.commands.append(list(map(str,command)))
        if "rev-parse" in text: return 0,"8ec2d934f9301c818d961b1e4fdf7fc79610bdc5"
        if "--version" in text and executable=="date": return 0,"date (GNU coreutils) 9.5"
        if "+%s%3N" in text: return 0,"1234567890123"
        if "fetchngs" in text: return 0,"nf-core/fetchngs v1.12.0"
        if executable=="nextflow": return 0,"nextflow version 25.10.7"
        if executable=="java": return 0,'openjdk version "21.0.10"'
        if executable=="conda": return 0,"conda 26.5.3"
        if executable=="wget": return 0,f"GNU Wget {TEST_WGET_VERSION} built on {TEST_PLATFORM}."
        if executable.startswith("python"): return 0,"Python 3.14.4"
        return 1,"unknown"
    def run(self, command, env, cwd, stdout_path, stderr_path):
        self.commands.append(list(map(str,command)))
        self.run_calls.append({"command":list(map(str,command)),"env":env.copy(),"cwd":pathlib.Path(cwd),
                               "stdout_path":pathlib.Path(stdout_path),"stderr_path":pathlib.Path(stderr_path)})
        return "start","end",0
with tempfile.TemporaryDirectory() as tmp:
    base=pathlib.Path(tmp); tool=base/"tools"; runtime=tool/"java-env/bin"; runtime.mkdir(parents=True)
    for path in (tool/"nextflow",runtime/"java",runtime/"date",runtime/"conda"):
        path.write_text(""); path.chmod(0o755)
    framework=tool/"nxf-home/framework/25.10.7/nextflow-25.10.7-one.jar"
    framework.parent.mkdir(parents=True); framework.write_text("framework fixture\n")
    bundled_pipeline=tool/"nxf-home/assets/nf-core/fetchngs"
    bundled_pipeline.mkdir(parents=True); (bundled_pipeline/"main.nf").write_text("workflow fixture\n")
    wget_lock_name=TEST_WGET_LOCK_NAME
    wget_lock=tool/"task-locks"/wget_lock_name
    wget_lock.parent.mkdir(parents=True)
    shutil.copy2(ROOT/"config"/wget_lock_name,wget_lock)
    wget_runtime=tool/"task-runtimes/wget"
    (wget_runtime/"bin").mkdir(parents=True)
    (wget_runtime/"bin/wget").write_text(f"#!/bin/sh\necho 'GNU Wget {TEST_WGET_VERSION} built on {TEST_PLATFORM}.'\n")
    (wget_runtime/"bin/wget").chmod(0o755)
    (wget_runtime/"conda-meta").mkdir()
    package_lines=[line for line in wget_lock.read_text().splitlines()
                   if line.startswith("https://")]
    for index,line in enumerate(package_lines):
        url,sha=line.rsplit("#",1)
        record={"name":f"dependency-{index}","url":url,"sha256":sha,"subdir":TEST_WGET_SUBDIR}
        if f"/{TEST_WGET_PACKAGE}" in url:
            record.update({"name":"wget","version":TEST_WGET_VERSION,"build":TEST_WGET_BUILD})
        (wget_runtime/"conda-meta"/f"record-{index}.json").write_text(json.dumps(record)+"\n")
    projected_module=bundled_pipeline/"modules/local/sra_fastq_ftp/main.nf"
    projected_module.parent.mkdir(parents=True)
    module_line = ('    conda "${projectDir}/../../../../task-runtimes/wget"'
                   if TEST_PLATFORM == "darwin-arm64"
                   else '    conda "conda-forge::wget=1.20.1"')
    projected_module.write_text(
        f'process SRA_FASTQ_FTP {{\n{module_line}\n}}\n'
    )
    (bundled_pipeline/".sop_geo_002_fetchngs_commit").write_text("8ec2d934f9301c818d961b1e4fdf7fc79610bdc5\n")
    root=base/"validation"; root.mkdir(); fake=FakeCommandRunner(); runner=NextflowMetadataRunner(tool,fake)
    canonical_manifest = base / "config" / "product_dependencies.tsv"
    canonical_manifest.parent.mkdir()
    canonical_manifest.write_text((ROOT / "config" / "product_dependencies.tsv").read_text(encoding="utf-8"), encoding="utf-8")
    projection = base / "config" / "delivery_dependencies.tsv"
    projection.write_text("component\tauthority\tresponsibility\nNextflow\tprojection\t9.99.9\n", encoding="utf-8")
    inherited_prefix="/synthetic/inherited/conda-env"
    unrelated_bin="/synthetic/unrelated/bin"
    contaminated_path=os.pathsep.join([inherited_prefix+"/bin",unrelated_bin,os.environ["PATH"]])
    inherited_state={"CONDA_PREFIX":inherited_prefix,"CONDA_DEFAULT_ENV":"synthetic-inherited",
                     "CONDA_PROMPT_MODIFIER":"(synthetic-inherited) ","CONDA_SHLVL":"2",
                     "CONDA_PREFIX_1":"/synthetic/parent/conda-env","CONDA_EXE":"/launcher/conda",
                     "CONDA_PYTHON_EXE":"/launcher/python","_CE_CONDA":"conda","_CE_M":"module",
                     "PATH":contaminated_path,"SOP_GEO_002_R_VERSION":"4.6.1",
                     "SOP_GEO_002_GEOQUERY_VERSION":"2.80.0","SOP_GEO_002_BIOBASE_VERSION":"2.72.0"}
    with mock.patch.dict("os.environ",inherited_state,clear=False):
        runner.probe(root); execution=root/"execution_input.csv"; execution.write_text("SRR1\n")
        with mock.patch.object(metadata_validation, "load_dependency_expectations", lambda: load_dependency_expectations(base)):
            result=runner.run(execution,root/"preflight",root)
    observations,executables,workflow_env,provenance=runner.prepared
    lock_observation=[row for row in observations if row["component"]=="wget_task_lock"]
    assert len(lock_observation)==1
    runtime_observation=[row for row in observations if row["component"]=="wget_task_runtime"]
    assert len(runtime_observation)==1 and runtime_observation[0]["observed"]==TEST_WGET_VERSION
    occurrence_runtime=root/"task-runtimes/wget"
    assert occurrence_runtime.is_symlink() and occurrence_runtime.resolve()==wget_runtime.resolve()
    assert hashlib.sha256(wget_lock.read_bytes()).hexdigest()==lock_observation[0]["expected"]==lock_observation[0]["observed"]
    assert pathlib.Path(provenance["probe_path"].split(os.pathsep)[0]).resolve()==runtime.resolve()
    workflow_path=workflow_env["PATH"].split(os.pathsep)
    assert all(pathlib.Path(entry).resolve()!=runtime.resolve() for entry in workflow_path[1:] if entry)
    assert inherited_prefix+"/bin" not in workflow_path and inherited_prefix+"/condabin" not in workflow_path
    assert unrelated_bin in workflow_path
    assert provenance["inherited_conda_prefix"]==inherited_prefix
    assert provenance["validation_root"]==str(root.resolve())
    assert provenance["removed_active_conda_state"]=={
        "CONDA_DEFAULT_ENV":"synthetic-inherited","CONDA_PREFIX":inherited_prefix,
        "CONDA_PREFIX_1":"/synthetic/parent/conda-env","CONDA_PROMPT_MODIFIER":"(synthetic-inherited) ",
        "CONDA_SHLVL":"2"}
    assert not any(key in workflow_env for key in ("CONDA_PREFIX","CONDA_DEFAULT_ENV","CONDA_PROMPT_MODIFIER",
                                                   "CONDA_SHLVL","CONDA_PREFIX_1"))
    for key in ("CONDA_EXE","CONDA_PYTHON_EXE","_CE_CONDA","_CE_M","CONDARC","NXF_CONDA_CACHEDIR","CONDA_PKGS_DIRS"):
        assert workflow_env[key]
    assert workflow_env["CONDA_PKGS_DIRS"]==str(root/"conda-pkgs")
    assert not pathlib.Path(workflow_env["CONDA_PKGS_DIRS"]).is_relative_to(tool)
    host=root/"host-runtime-bin"
    assert workflow_path[0]==str(host)
    assert sorted(path.name for path in host.iterdir())==["conda","date","java"]
    assert not any((host/name).exists() for name in ("python","python3","pip"))
    for name in ("java","conda","date"):
        assert (host/name).is_file() and not (host/name).is_symlink()
        assert hashlib.sha256((host/name).read_bytes()).hexdigest()==hashlib.sha256((runtime/name).read_bytes()).hexdigest()
        assert provenance["host_runtime_links"][name]["target_sha256"]==hashlib.sha256((runtime/name).read_bytes()).hexdigest()
    launcher_bin=root/"conda-launcher-bin"
    assert workflow_path[1]==str(launcher_bin)
    assert sorted(path.name for path in launcher_bin.iterdir())==["python"]
    assert (launcher_bin/"python").is_file() and not (launcher_bin/"python").is_symlink()
    assert hashlib.sha256((launcher_bin/"python").read_bytes()).hexdigest()==hashlib.sha256(pathlib.Path(sys.executable).read_bytes()).hexdigest()
    python_observation=[row for row in observations if row["component"]=="python"][0]
    assert provenance["conda_launcher_shim"]==str(launcher_bin/"python")
    assert provenance["conda_launcher_purpose"]=="PINNED_CONDA_CLI_INTERPRETER"
    assert pathlib.Path(provenance["conda_launcher_python"]).resolve()==pathlib.Path(sys.executable).resolve()
    assert provenance["conda_launcher_target_source"]=="probe_runtime.executables.python"
    assert provenance["conda_launcher_probe_component"]=="python"
    assert pathlib.Path(provenance["conda_launcher_probe_executable_path"]).resolve()==pathlib.Path(python_observation["executable_path"]).resolve()==pathlib.Path(sys.executable).resolve()
    task_env=base/"task-env/bin"; task_env.mkdir(parents=True); task_python=task_env/"python"
    task_python.write_text("#!/bin/sh\nexit 0\n"); task_python.chmod(0o755)
    simulated_path=str(task_env)+os.pathsep+workflow_env["PATH"]
    assert pathlib.Path(shutil.which("python",path=simulated_path)).resolve()==task_python.resolve()
    command=result["command"]
    assert command[1]=="-c" and command[3]=="run"
    local_pipeline=root/"nxf-home/assets/nf-core/fetchngs"
    assert "--skip_fastq_download" in command and command[4]==str(local_pipeline)
    assert "-r" not in command and command.count(str(local_pipeline))==1
    assert runner.pipeline_arguments(root)==[str(local_pipeline)]
    marker=local_pipeline/".sop_geo_002_fetchngs_commit"; marker.unlink()
    canonical_fetchngs = load_dependency_expectations(base)["fetchngs"]
    assert runner.pipeline_arguments(root)==["nf-core/fetchngs","-r",canonical_fetchngs]
    marker.write_text("wrong-commit\n")
    try:
        runner.pipeline_arguments(root)
        raise AssertionError("mismatched fetchngs marker was accepted")
    except TechnicalFailure as error:
        assert error.reasons==["FETCHNGS_REVISION_MISMATCH"]
    assert metadata_validation.canonical_fetchngs_version.__name__ == "canonical_fetchngs_version"
    assert "1.12.0" not in (ROOT / "python" / "validate_phase_ii_metadata.py").read_text(encoding="utf-8")
    assert projection.read_text(encoding="utf-8").splitlines()[-1].endswith("9.99.9")
    assert "-resume" not in command and "--execute-download" not in command
    assert pathlib.Path(command[command.index("--input")+1]).is_relative_to(root)
    assert pathlib.Path(command[command.index("--outdir")+1]).is_relative_to(root)
    for flag in ("-work-dir","-with-trace","-with-report","-with-timeline","-with-dag"):
        assert pathlib.Path(command[command.index(flag)+1]).is_relative_to(root)
    config=pathlib.Path(command[2]); text=config.read_text()
    assert text==override_config_text(tool) and hashlib.sha256(config.read_bytes()).hexdigest()==result["provenance"]["override_config_sha256"]
    assert "errorStrategy = 'finish'" in text and "maxRetries = 0" in text
    assert "withName: 'NFCORE_FETCHNGS:SRA:SRA_IDS_TO_RUNINFO'" in text
    assert "beforeScript" not in text and "command -v python" not in text and "import cgi" not in text
    assert "fields = " in text and "attempt" in text
    assert result["provenance"]["retry_policy"]=="NO_AUTOMATIC_RETRY" and result["provenance"]["expected_max_retries"]=="0"
    assert len(fake.run_calls)==1 and fake.run_calls[0]["env"]==workflow_env and fake.run_calls[0]["cwd"]==root
    assert fake.run_calls[0]["command"]==list(map(str,command))
    assert not any(key in fake.run_calls[0]["env"] for key in ("CONDA_PREFIX","CONDA_DEFAULT_ENV",
                                                                "CONDA_PROMPT_MODIFIER","CONDA_SHLVL","CONDA_PREFIX_1"))
    synthetic_command=[str(executables["nextflow"]),"run","synthetic-runtime-fixture"]
    runner.execute_nextflow(synthetic_command,root,root/"synthetic.stdout",root/"synthetic.stderr")
    assert len(fake.run_calls)==2 and fake.run_calls[1]["env"]==workflow_env
    assert fake.run_calls[1]["cwd"]==root and fake.run_calls[1]["command"]==synthetic_command

    # The full-download production path inherits the same preparation helper,
    # but omits metadata-only and resume flags and overrides upstream retries.
    full_root=base/"full-validation"; full_root.mkdir(); full_attempt=base/"full-attempt"; full_attempt.mkdir(); full_runner=NextflowMetadataRunner(tool,fake)
    with mock.patch.dict("os.environ",inherited_state,clear=False):
        full_runner.probe(full_root); full_result=full_runner.run_full(execution,base/"full-out",full_attempt)
    full_command=full_result["command"]
    assert full_command[1]=="-c" and full_command[3]=="run"
    assert "--skip_fastq_download" not in full_command and "-resume" not in full_command
    full_local_pipeline=full_root/"nxf-home/assets/nf-core/fetchngs"
    assert full_command[4]==str(full_local_pipeline.resolve()) and "-r" not in full_command
    assert (full_root/"task-runtimes/wget").is_symlink()
    assert (full_root/"task-runtimes/wget").resolve()==wget_runtime.resolve()
    full_config=pathlib.Path(full_command[2]).read_text()
    assert full_config == (full_attempt / "full_download_override.config").read_text()
    assert "withLabel: 'error_retry'" in full_config and "maxRetries = 0" in full_config
    assert "attempt" in full_config and len(fake.run_calls)==3
    assert fake.run_calls[2]["env"]==full_runner.prepared[2]

    # The installed exact runtime is authoritative; a host executable, a
    # wrong-version runtime record, or a changed lock fails before Nextflow.
    assert pathlib.Path(runtime_observation[0]["executable_path"]).resolve().is_relative_to(wget_runtime.resolve())
    wget_record=next(path for path in (wget_runtime/"conda-meta").glob("*.json")
                     if json.loads(path.read_text())["name"]=="wget")
    original_record=wget_record.read_text()
    for field,value in (("version","1.21.4"),("sha256","0"*64)):
        record=json.loads(original_record); record[field]=value; wget_record.write_text(json.dumps(record)+"\n")
        invalid_root=base/f"invalid-wget-{field}"; invalid_root.mkdir()
        try:
            with mock.patch.dict("os.environ",inherited_state,clear=False):
                NextflowMetadataRunner(tool,FakeCommandRunner()).probe(invalid_root)
            raise AssertionError(f"wrong Wget {field} was accepted")
        except TechnicalFailure as error:
            assert error.reasons==["WGET_TASK_LOCK_INVALID"], (error.reasons, error.observations)
        finally:
            wget_record.write_text(original_record)
    original_lock=wget_lock.read_bytes(); wget_lock.write_bytes(original_lock+b"\n")
    invalid_root=base/"invalid-wget-lock"; invalid_root.mkdir()
    try:
        with mock.patch.dict("os.environ",inherited_state,clear=False):
            NextflowMetadataRunner(tool,FakeCommandRunner()).probe(invalid_root)
        raise AssertionError("changed Wget lock was accepted")
    except TechnicalFailure as error:
        assert error.reasons==["WGET_TASK_LOCK_INVALID"]
    finally:
        wget_lock.write_bytes(original_lock)
    unavailable_runtime=wget_runtime.with_name("wget-unavailable")
    wget_runtime.rename(unavailable_runtime)
    invalid_root=base/"missing-wget-runtime"; invalid_root.mkdir()
    try:
        with mock.patch.dict("os.environ",inherited_state,clear=False):
            NextflowMetadataRunner(tool,FakeCommandRunner()).probe(invalid_root)
        raise AssertionError("missing product-owned Wget runtime was accepted")
    except TechnicalFailure as error:
        assert error.reasons==["WGET_TASK_LOCK_INVALID"]
    finally:
        unavailable_runtime.rename(wget_runtime)

smoke_source=(ROOT/"tests/test_phase_ii_task_runtime_smoke.py").read_text()
assert "runner.probe(root)" in smoke_source and "runner.execute_nextflow(" in smoke_source
assert "CommandRunner" not in smoke_source and "_prepare_workflow_environment" not in smoke_source

print("PASS: Phase II metadata provenance, independent file facts, runtime, and zero-download boundary")
