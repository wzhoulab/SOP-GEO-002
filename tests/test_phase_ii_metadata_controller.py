#!/usr/bin/env python3

import csv, hashlib, pathlib, sys, tempfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from deliver import TechnicalFailure
from delivery_core import SCHEMA, expected_file_facts
from phase_ii_provenance import compare_file_facts
from validate_phase_ii_metadata import MetadataValidationController, NextflowMetadataRunner, EXIT_CODES


def write_tsv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)


def identity(root, branches=None):
    root.mkdir(); source = root / "source"; source.mkdir()
    branches = branches or [(1,"GSM1","SRX1"),(2,"GSM1","SRX1")]
    ena = source / "ena.tsv"
    records = []
    for number,gsm,srx in branches:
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
        sheet.append({"run_accession":f"SRR{number}","library_layout":"SINGLE",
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
    write_tsv(root / "metadata/runs.runinfo.tsv", ["run_accession"], [{"run_accession":f"SRR{x}"} for x in runs])


class DownloadRunner:
    def __init__(self): self.calls = 0
    def run(self, *args): self.calls += 1; raise AssertionError("download runner called")


class PreflightRunner:
    def __init__(self, runs=(1,2), mutation=None, failure=None, expected_runs=(1,2)):
        self.runs=runs; self.expected_runs=expected_runs; self.mutation=mutation; self.failure=failure; self.probes=0; self.calls=0
    def probe(self, root):
        self.probes += 1
        if self.failure: raise TechnicalFailure([self.failure], [{"schema_version":SCHEMA,"component":"probe","expected":"x","observed":"y","executable_path":"/exact","probe_exit_code":0,"sanitized_raw_evidence":"y"}])
        return []
    def run(self, execution, outdir, root):
        self.calls += 1
        assert execution.read_bytes() == "".join(f"SRR{x}\n" for x in sorted(self.expected_runs)).encode() and not outdir.exists()
        fetchngs_outputs(outdir, self.runs, self.mutation)
        return {"exit_code":0,"start_utc":"s","end_utc":"e","command":["nextflow","--skip_fastq_download"],"observations":[]}


def run_case(runs=(1,2), mutation=None, failure=None, corrupt_source=False, existing_root=False, branches=None):
    holder=tempfile.TemporaryDirectory(); base=pathlib.Path(holder.name); ident=base/"identity"; ena=identity(ident,branches)
    if corrupt_source: ena.write_text(ena.read_text()+"corrupt")
    validation=base/"validation"
    if existing_root:
        validation.mkdir()
        for relative in ("samplesheet/samplesheet.csv","samplesheet/id_mappings.csv","metadata/stale.runinfo.tsv"):
            path=validation/relative; path.parent.mkdir(parents=True,exist_ok=True); path.write_text("stale")
    expected_runs=tuple(number for number,_,_ in (branches or [(1,"GSM1","SRX1"),(2,"GSM1","SRX1")]))
    preflight=PreflightRunner(runs,mutation,failure,expected_runs); download=DownloadRunner()
    state=MetadataValidationController(preflight,download).run(ident,validation)
    return holder,validation,state,preflight,download


def read_one(path): return list(csv.DictReader(path.open(),delimiter="\t"))[0]


# Exact independent ENA/fetchngs physical facts pass despite ftp:// spelling variance.
h,root,state,pre,download=run_case(); assert state=="PASS" and EXIT_CODES[state]==0 and pre.calls==1 and download.calls==0
summary=read_one(root/"metadata_validation_summary.tsv"); assert summary["download_authorized"]=="FALSE" and "top_level_result" not in summary and "delivery_state" not in summary
assert summary["validated_gsm_count"]==summary["validated_srx_count"]==summary["validated_branch_count"]=="1"
branch=read_one(root/"phase_ii_branch_validation.tsv")
assert branch["gsm_accession"]=="GSM1" and branch["srx_accession"]=="SRX1"
assert branch["approved_srrs"]=="SRR1;SRR2" and branch["branch_validation_state"]=="PASS"
comparisons=list(csv.DictReader((root/"file_fact_comparison.tsv").open(),delimiter="\t")); assert len(comparisons)==2 and all(row["comparison_state"]=="MATCH" for row in comparisons)
assert comparisons[0]["source_remote_basename"]==comparisons[0]["fetchngs_remote_basename"]=="SRR1.fastq.gz"
assert comparisons[0]["fetchngs_local_basename"]=="SRX1_SRR1.fastq.gz"
audit=list(csv.DictReader((root/"topology_audit.tsv").open(),delimiter="\t")); assert len(audit)==2 and all(row["file_fact_comparison_state"]=="MATCH" for row in audit)
assert audit[0]["source_remote_basenames"]==audit[0]["fetchngs_remote_basenames"]=="SRR1.fastq.gz"
assert audit[0]["fetchngs_local_basenames"]=="SRX1_SRR1.fastq.gz"
assert not (root/"formal").exists(); h.cleanup()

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
    if label=="local_duplicate": assert state=="FAILURE",label
    else:
        assert state=="STOPPED_FOR_REVIEW",label
        assert any(row["comparison_state"]=="MISMATCH" for row in csv.DictReader((root/"file_fact_comparison.tsv").open(),delimiter="\t"))
    assert download.calls==0; h.cleanup()

# A true remote-basename disagreement stops, while PE local mate names remain independent facts.
source=[{"srr":"SRR1","library_layout":"SINGLE","source_remote_path":"ftp.sra.ebi.ac.uk/vol1/SRR1.fastq.gz","source_remote_basename":"wrong.fastq.gz","remote_md5":"a"*32,"expected_bytes":1}]
fetched=[{"srr":"SRR1","library_layout":"SINGLE","remote_path":"ftp://ftp.sra.ebi.ac.uk/vol1/SRR1.fastq.gz","remote_basename":"SRR1.fastq.gz","local_basename":"SRX1_SRR1.fastq.gz","remote_md5":"a"*32,"expected_bytes":1}]
row=compare_file_facts(source,fetched)[0]; assert row["comparison_state"]=="MISMATCH" and "REMOTE_FILE_BASENAME_MISMATCH" in row["reason_codes"]
with tempfile.TemporaryDirectory() as tmp:
    sheet=pathlib.Path(tmp)/"paired.csv"
    fields=["run_accession","library_layout","fastq_ftp","fastq_md5","fastq_bytes","fastq_1","fastq_2"]
    with sheet.open("w",newline="") as handle:
        writer=csv.DictWriter(handle,fields); writer.writeheader(); writer.writerow({"run_accession":"SRR1","library_layout":"PAIRED","fastq_ftp":"ftp://host/SRR1_1.fastq.gz;ftp://host/SRR1_2.fastq.gz","fastq_md5":"".join(["a"*32,";","b"*32]),"fastq_bytes":"10;20","fastq_1":"SRX1_SRR1_1.fastq.gz","fastq_2":"SRX1_SRR1_2.fastq.gz"})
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

# The production runner constructs the exact metadata-only command and explicit isolated artifacts.
class FakeCommandRunner:
    def __init__(self): self.commands=[]
    def probe(self, command, env, cwd):
        text=" ".join(map(str,command)); executable=pathlib.Path(command[0]).name; self.commands.append(list(map(str,command)))
        if "rev-parse" in text: return 0,"8ec2d934f9301c818d961b1e4fdf7fc79610bdc5"
        if "--version" in text and executable=="date": return 0,"date (GNU coreutils) 9.5"
        if "+%s%3N" in text: return 0,"1234567890123"
        if "fetchngs" in text: return 0,"nf-core/fetchngs v1.12.0"
        if executable=="nextflow": return 0,"nextflow version 25.10.7"
        if executable=="java": return 0,'openjdk version "21.0.10"'
        if executable=="conda": return 0,"conda 26.5.3"
        if executable.startswith("python"): return 0,"Python 3.14.4"
        return 1,"unknown"
    def run(self, command, env, cwd, stdout_path, stderr_path):
        self.commands.append(list(map(str,command))); return "start","end",0
with tempfile.TemporaryDirectory() as tmp:
    base=pathlib.Path(tmp); tool=base/"tools"; runtime=tool/"java-env/bin"; runtime.mkdir(parents=True)
    for path in (tool/"nextflow",runtime/"java",runtime/"date",runtime/"conda"):
        path.write_text(""); path.chmod(0o755)
    root=base/"validation"; root.mkdir(); fake=FakeCommandRunner(); runner=NextflowMetadataRunner(tool,fake)
    with mock.patch.dict("os.environ",{"SOP_GEO_002_R_VERSION":"4.6.1","SOP_GEO_002_GEOQUERY_VERSION":"2.80.0","SOP_GEO_002_BIOBASE_VERSION":"2.72.0"},clear=False):
        runner.probe(root); execution=root/"execution_input.csv"; execution.write_text("SRR1\n"); result=runner.run(execution,root/"preflight",root)
    command=result["command"]
    assert "--skip_fastq_download" in command and command[command.index("-r")+1]=="1.12.0"
    assert pathlib.Path(command[command.index("--input")+1]).is_relative_to(root)
    assert pathlib.Path(command[command.index("--outdir")+1]).is_relative_to(root)
    for flag in ("-work-dir","-with-trace","-with-report","-with-timeline","-with-dag"):
        assert pathlib.Path(command[command.index(flag)+1]).is_relative_to(root)

print("PASS: Phase II metadata provenance, independent file facts, runtime, and zero-download boundary")
