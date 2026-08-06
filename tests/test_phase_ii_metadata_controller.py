#!/usr/bin/env python3

import csv, hashlib, pathlib, sys, tempfile

ROOT=pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/"python"))
from delivery_core import SCHEMA
from validate_phase_ii_metadata import EXIT_CODES, FAILURE, PASS, STOPPED, MetadataValidationController

def write_tsv(path,fields,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",newline="") as handle:
        writer=csv.DictWriter(handle,fields,delimiter="\t",lineterminator="\n"); writer.writeheader(); writer.writerows(rows)

def identity(root):
    root.mkdir(); values=["SRR1","SRR2","SRR3"]; data=("\n".join(values)+"\n").encode(); digest=hashlib.sha256(data).hexdigest()
    (root/"approved_srrs.txt").write_bytes(data); (root/"approved_srrs.sha256").write_text(f"{digest}  approved_srrs.txt\n")
    write_tsv(root/"identity_summary.tsv",["schema_version","gse_accession","top_level_result","approved_set_sha256","approved_srr_count"],[{"schema_version":SCHEMA,"gse_accession":"GSE1","top_level_result":"SUCCESS","approved_set_sha256":digest,"approved_srr_count":3}])
    fields=["gse_accession","gsm_accession","srx_accession","srr_accession","assay_eligibility","identity_state","approval_state"]
    write_tsv(root/"accession_manifest.tsv",fields,[{"gse_accession":"GSE1","gsm_accession":"GSM1","srx_accession":"SRX1","srr_accession":srr,"assay_eligibility":"ELIGIBLE","identity_state":"CONFIRMED","approval_state":"APPROVED"} for srr in values])

class PreflightRunner:
    def __init__(self,values,layout="SINGLE",exit_code=0): self.values=values; self.layout=layout; self.exit_code=exit_code; self.calls=0
    def run(self,execution_input,outdir):
        self.calls+=1
        if self.exit_code: return self.exit_code
        (outdir/"samplesheet").mkdir(parents=True); (outdir/"metadata").mkdir()
        fields=["run_accession","library_layout","fastq_ftp","fastq_md5","fastq_bytes"]
        with (outdir/"samplesheet/samplesheet.csv").open("w",newline="") as handle:
            writer=csv.DictWriter(handle,fields); writer.writeheader()
            for srr in self.values:
                if self.layout=="PAIRED": suffixes=("_1","_2")
                else: suffixes=("",)
                writer.writerow({"run_accession":srr,"library_layout":self.layout,
                                 "fastq_ftp":";".join(f"ftp/{srr}{suffix}.fastq.gz" for suffix in suffixes),
                                 "fastq_md5":";".join("a"*32 for _ in suffixes),
                                 "fastq_bytes":";".join("100" for _ in suffixes)})
        for path,delimiter in ((outdir/"samplesheet/id_mappings.csv",","),(outdir/"metadata/r.runinfo.tsv","\t")):
            with path.open("w",newline="") as handle:
                writer=csv.DictWriter(handle,["run_accession"],delimiter=delimiter); writer.writeheader(); writer.writerows({"run_accession":srr} for srr in self.values)
        return 0

class DownloadRunner:
    def __init__(self): self.calls=0
    def run(self,*args,**kwargs): self.calls+=1; raise AssertionError("download runner crossed metadata-only boundary")

def summary(root):
    with (root/"metadata_validation_summary.tsv").open(newline="") as handle: return list(csv.DictReader(handle,delimiter="\t"))[0]
def resolutions(root):
    with (root/"metadata_resolution.tsv").open(newline="") as handle: return list(csv.DictReader(handle,delimiter="\t"))

for values,expected,exit_code in ((["SRR3","SRR1","SRR2"],PASS,0),(["SRR1","SRR2"],STOPPED,2),(["SRR1","SRR2","SRR3","SRR4"],STOPPED,2)):
    with tempfile.TemporaryDirectory() as tmp:
        base=pathlib.Path(tmp); ident=base/"identity"; identity(ident); validation=base/"validation"; pre=PreflightRunner(values); download=DownloadRunner()
        state=MetadataValidationController(pre,download).run(ident,validation); record=summary(validation)
        assert state==expected and EXIT_CODES[state]==exit_code and pre.calls==1 and download.calls==0
        assert record["validation_state"]==expected and record["download_authorized"]=="FALSE"
        assert "top_level_result" not in record and "delivery_state" not in record
        assert not (base/"formal").exists()
        rows=resolutions(validation)
        if len(values)<3: assert any(row["resolution_state"]=="MISSING" and row["srr_accession"]=="SRR3" for row in rows)
        elif len(values)>3: assert any(row["resolution_state"]=="EXTRA" and row["srr_accession"]=="SRR4" and row["approval_state"]=="WITHHELD" for row in rows)
        else: assert all(row["resolution_state"]=="MATCHED" for row in rows)

with tempfile.TemporaryDirectory() as tmp:
    base=pathlib.Path(tmp); ident=base/"identity"; identity(ident); validation=base/"validation"; pre=PreflightRunner([],exit_code=1); download=DownloadRunner()
    state=MetadataValidationController(pre,download).run(ident,validation); record=summary(validation)
    assert state==FAILURE and EXIT_CODES[state]==1 and pre.calls==1 and download.calls==0
    assert record["validation_state"]==FAILURE and record["download_authorized"]=="FALSE" and not (base/"formal").exists()

with tempfile.TemporaryDirectory() as tmp:
    base=pathlib.Path(tmp); ident=base/"identity"; identity(ident); validation=base/"validation"; pre=PreflightRunner(["SRR1","SRR2","SRR3"],layout="PAIRED"); download=DownloadRunner()
    state=MetadataValidationController(pre,download).run(ident,validation); record=summary(validation)
    assert state==PASS and record["approved_srr_count"]=="3" and record["expected_file_count"]=="6" and record["expected_bytes"]=="600" and download.calls==0

print("PASS: Phase II maintainer metadata-only typed states and zero-download boundary")
