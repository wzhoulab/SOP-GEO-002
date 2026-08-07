#!/usr/bin/env python3

import csv
import gzip
import hashlib
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from delivery_core import *


def write_tsv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)


def identity_fixture(root, values=("SRR1", "SRR2")):
    data = ("\n".join(values) + "\n").encode()
    digest = hashlib.sha256(data).hexdigest()
    (root / "approved_srrs.txt").write_bytes(data)
    (root / "approved_srrs.sha256").write_text(f"{digest}  approved_srrs.txt\n")
    write_tsv(root / "identity_summary.tsv", ["schema_version","top_level_result","approved_set_sha256","approved_srr_count"], [{"schema_version":SCHEMA,"top_level_result":"SUCCESS","approved_set_sha256":digest,"approved_srr_count":len(values)}])
    fields = ["srr_accession","approval_state","assay_eligibility","identity_state"]
    write_tsv(root / "accession_manifest.tsv", fields, [{"srr_accession":v,"approval_state":"APPROVED","assay_eligibility":"ELIGIBLE","identity_state":"CONFIRMED"} for v in values])
    return digest


def fetch_outputs(root, sets):
    (root / "samplesheet").mkdir(parents=True); (root / "metadata").mkdir()
    specs = [(root/"samplesheet/samplesheet.csv", ",", sets[0]), (root/"samplesheet/id_mappings.csv", ",", sets[1])]
    specs += [(root/f"metadata/{submitted}.runinfo_ftp.tsv", "\t", sets[2]) for submitted in sorted(set(sets[0]))]
    for path, delimiter, values in specs:
        with path.open("w", newline="") as handle:
            writer=csv.DictWriter(handle,["run_accession"],delimiter=delimiter); writer.writeheader(); writer.writerows({"run_accession":v} for v in values)


with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp); digest=identity_fixture(root)
    approved=validate_approved(root)
    assert approved["sha256"] == digest
    assert write_execution_input(root/"execution.csv", approved) == digest
    assert (root/"execution.csv").read_bytes() == approved["bytes"]

    for index, bad in enumerate((("SRR2","SRR1"),("SRR1","SRR1"),("bad",)), start=1):
        case=root/f"bad-{index}"; case.mkdir(); identity_fixture(case,bad)
        try: validate_approved(case); raise AssertionError("bad approved input accepted")
        except GateError: pass

    checksum=root/"checksum"; checksum.mkdir(); identity_fixture(checksum); (checksum/"approved_srrs.sha256").write_text("0"*64+"  approved_srrs.txt\n")
    called=False
    try: validate_approved(checksum); called=True
    except GateError: pass
    assert not called

    exact=root/"exact"; fetch_outputs(exact, [["SRR1","SRR2"]]*3)
    resolved,_=parse_resolved_sets(exact); assert expansion_gate(approved["srrs"],resolved)[0]=="SUCCESS"
    sup=root/"sup"; fetch_outputs(sup, [["SRR1","SRR2","SRR3"]]*3)
    resolved,_=parse_resolved_sets(sup); assert expansion_gate(approved["srrs"],resolved)==("STOPPED_FOR_REVIEW",["SRR3"],[])
    download_called=False
    if expansion_gate(approved["srrs"],resolved)[0]=="SUCCESS": download_called=True
    assert not download_called
    submitted=(ROOT/"tests/probes/fetchngs/ids_subset_guard.txt").read_text().splitlines()
    fixture_resolved=(ROOT/"tests/fixtures/fetchngs_expansion_guard_resolved.txt").read_text().splitlines()
    fixture_state,fixture_extra,_=expansion_gate(submitted,fixture_resolved)
    assert fixture_state=="STOPPED_FOR_REVIEW" and fixture_extra==["SRR13055518","SRR13055519","SRR13055520"]
    sub=root/"sub"; fetch_outputs(sub, [["SRR1"]]*3)
    assert expansion_gate(approved["srrs"],parse_resolved_sets(sub)[0])[0]=="STOPPED_FOR_REVIEW"
    disagree=root/"disagree"; fetch_outputs(disagree, [["SRR1","SRR2"],["SRR1"],["SRR1","SRR2"]])
    try: parse_resolved_sets(disagree); raise AssertionError("disagreement accepted")
    except GateError: pass

    samples=root/"facts.csv"
    with samples.open("w",newline="") as handle:
        fields=["run_accession","experiment_accession","library_layout","fastq_ftp","fastq_md5","fastq_bytes","fastq_1","fastq_2"]
        w=csv.DictWriter(handle,fields); w.writeheader()
        w.writerow({"run_accession":"SRR1","experiment_accession":"SRX1","library_layout":"PAIRED","fastq_ftp":"x/SRR1_1.fastq.gz;x/SRR1_2.fastq.gz","fastq_md5":"a"*32+";"+"b"*32,"fastq_bytes":"1;2","fastq_1":"SRX1_SRR1_1.fastq.gz","fastq_2":"SRX1_SRR1_2.fastq.gz"})
        w.writerow({"run_accession":"SRR2","experiment_accession":"SRX2","library_layout":"SINGLE","fastq_ftp":"x/SRR2.fastq.gz","fastq_md5":"c"*32,"fastq_bytes":"3","fastq_1":"SRX2_SRR2.fastq.gz","fastq_2":""})
    facts=expected_file_facts(samples); assert [f["basename"] for f in facts]==["SRX1_SRR1_1.fastq.gz","SRX1_SRR1_2.fastq.gz","SRX2_SRR2.fastq.gz"]
    duplicate_facts=root/"duplicate-facts.csv"
    with duplicate_facts.open("w",newline="") as handle:
        fields=["run_accession","experiment_accession","library_layout","fastq_ftp","fastq_md5","fastq_bytes","fastq_1","fastq_2"]
        w=csv.DictWriter(handle,fields); w.writeheader()
        for _ in range(2): w.writerow({"run_accession":"SRR1","experiment_accession":"SRX1","library_layout":"SINGLE","fastq_ftp":"x/shared.fastq.gz","fastq_md5":"a"*32,"fastq_bytes":"1","fastq_1":"shared.fastq.gz","fastq_2":""})
    try: expected_file_facts(duplicate_facts); raise AssertionError("duplicate expected basename accepted")
    except GateError: pass

    fastq=root/"fastq"; fastq.mkdir()
    payload=b"reads\n"
    path=fastq/"SRR1.fastq.gz"
    with path.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as handle: handle.write(payload)
    blob=path.read_bytes(); good=[{"srr":"SRR1","basename":path.name,"remote_md5":hashlib.md5(blob).hexdigest(),"expected_bytes":len(blob),"url":"x","library_layout":"SINGLE","mate":"SINGLE"}]
    rows,delivered,state=reconcile_files(["SRR1"],good,fastq); assert state=="SUCCESS" and delivered==["SRR1"]
    assert rows[0]["gzip"]=="PASS"
    assert reconcile_files(["SRR1","SRR2"],good,fastq)[2]=="STOPPED_FOR_REVIEW"
    bad_md5=[dict(good[0],remote_md5="0"*32)]; assert "MD5_MISMATCH" in reconcile_files(["SRR1"],bad_md5,fastq)[0][0]["reasons"]
    bad_size=[dict(good[0],expected_bytes=999)]; assert "BYTE_SIZE_MISMATCH" in reconcile_files(["SRR1"],bad_size,fastq)[0][0]["reasons"]
    path.write_bytes(b"not gzip"); assert "GZIP_INTEGRITY_FAILURE" in reconcile_files(["SRR1"],good,fastq)[0][0]["reasons"]
    extra=fastq/"SRR9.fastq.gz"; extra.write_bytes(b"x"); assert any(r["state"]=="EXTRA" for r in reconcile_files(["SRR1"],good,fastq)[0])

print("PASS: 19 delivery gate, expansion, reconciliation, and safety contracts")
