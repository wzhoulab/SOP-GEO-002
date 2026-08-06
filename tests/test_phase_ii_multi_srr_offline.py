#!/usr/bin/env python3

import csv, gzip, hashlib, json, pathlib, sys, tempfile

ROOT=pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/"python"))
from identity_core import approved_bytes, approved_sha256, reconcile_identity
from delivery_core import GateError, expected_file_facts, parse_resolved_sets, reconcile_files
from run_topology import evaluate_phase_ii_slice, summarize_run_file_facts

cases=json.loads((ROOT/"tests/fixtures/phase_ii_multi_srr.json").read_text())

def facts_for(srrs,layout):
    rows=[]
    for srr in reversed(srrs):
        suffixes=("_1","_2") if layout=="PAIRED" else ("",)
        for index,suffix in enumerate(suffixes,1):
            rows.append({"srr":srr,"basename":f"{srr}{suffix}.fastq.gz","remote_md5":f"{index}"*32,
                         "expected_bytes":100+index,"url":f"ftp/{srr}{suffix}.fastq.gz","library_layout":layout})
    return rows

for name in ("uniform_se","uniform_pe"):
    case=cases[name]; result=reconcile_identity("GSE1",case["samples"],case["experiments"])
    assert result["approved_srrs"]==case["approved"] and result["top_level_result"]=="SUCCESS"
    approved_rows=[row for row in result["manifest"] if row["approval_state"]=="APPROVED"]
    assert len(approved_rows)==len(case["approved"])==len({row["srr_accession"] for row in approved_rows})
    assert all(row["gsm_accession"]=="GSM1" and row["srx_accession"]=="SRX1" for row in approved_rows)
    summaries=summarize_run_file_facts(facts_for(case["approved"],case["layout"]))
    assert evaluate_phase_ii_slice(approved_rows,summaries)==("PASS",[])
    expected_count=1 if case["layout"]=="SINGLE" else 2
    assert all(row["expected_fastq_count"]==expected_count for row in summaries)
    assert sum(row["expected_fastq_count"] for row in summaries)==len(case["approved"])*expected_count
    assert approved_bytes(result["approved_srrs"])==approved_bytes(reversed(result["approved_srrs"]))
    assert approved_sha256(result["approved_srrs"])==approved_sha256(reversed(result["approved_srrs"]))

# Out-of-slice but valid identities remain confirmed and approved; only the selector stops.
for name in ("out_of_slice_many_runs","out_of_slice_multi_srx"):
    case=cases[name]; result=reconcile_identity("GSE1",case["samples"],case["experiments"])
    assert result["approved_srrs"]==case["approved"] and result["top_level_result"]=="SUCCESS"
    assert all(row["identity_state"]=="CONFIRMED" for row in result["manifest"])
    summaries=summarize_run_file_facts(facts_for(case["approved"],"SINGLE"))
    state,reasons=evaluate_phase_ii_slice(result["manifest"],summaries)
    assert state=="STOPPED_FOR_REVIEW" and any(reason.startswith("OUTSIDE_SLICE_") for reason in reasons)

with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)
    # Duplicate metadata, sibling subset, and sibling expansion are rejected or non-equal.
    for directory,sets in (("duplicate",[["SRR1","SRR1"],["SRR1"],["SRR1"]]),
                           ("subset",[["SRR1"],["SRR1"],["SRR1"]]),
                           ("expansion",[["SRR1","SRR2","SRR3"],["SRR1","SRR2","SRR3"],["SRR1","SRR2","SRR3"]])):
        out=root/directory; (out/"samplesheet").mkdir(parents=True); (out/"metadata").mkdir()
        for path,delimiter,values in ((out/"samplesheet/samplesheet.csv",",",sets[0]),(out/"samplesheet/id_mappings.csv",",",sets[1]),(out/"metadata/r.runinfo.tsv","\t",sets[2])):
            with path.open("w",newline="") as handle:
                writer=csv.DictWriter(handle,["run_accession"],delimiter=delimiter); writer.writeheader(); writer.writerows({"run_accession":value} for value in values)
    try: parse_resolved_sets(root/"duplicate"); raise AssertionError("duplicate metadata accepted")
    except GateError: pass
    assert parse_resolved_sets(root/"subset")[0]==["SRR1"]
    assert parse_resolved_sets(root/"expansion")[0]==["SRR1","SRR2","SRR3"]

    # Missing PE mate and mixed layout are slice review stops.
    manifest=[{"gsm_accession":"GSM1","srx_accession":"SRX1","srr_accession":srr,"approval_state":"APPROVED"} for srr in ("SRR1","SRR2")]
    missing=summarize_run_file_facts(facts_for(["SRR1"],"PAIRED")+facts_for(["SRR2"],"PAIRED")[:-1])
    assert "SLICE_FASTQ_CARDINALITY_MISMATCH" in evaluate_phase_ii_slice(manifest,missing)[1]
    mixed=summarize_run_file_facts(facts_for(["SRR1"],"SINGLE")+facts_for(["SRR2"],"PAIRED"))
    assert "MIXED_OR_UNSUPPORTED_LAYOUT_FOR_SLICE" in evaluate_phase_ii_slice(manifest,mixed)[1]

    # Production physical reconciliation preserves SRR-level files and never merges them.
    fastq=root/"fastq"; facts=facts_for(["SRR1","SRR2"],"PAIRED")
    for fact in facts:
        path=fastq/fact["basename"]; path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("wb") as raw,gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as handle: handle.write(fact["srr"].encode())
        fact["expected_bytes"]=path.stat().st_size; fact["remote_md5"]=hashlib.md5(path.read_bytes()).hexdigest()
    rows,delivered,state=reconcile_files(["SRR1","SRR2"],facts,fastq)
    assert state=="SUCCESS" and delivered==["SRR1","SRR2"] and len(rows)==4
    assert {row["basename"] for row in rows}=={fact["basename"] for fact in facts}
    extra=fastq/"extra_SRR1.fastq.gz"; extra.write_bytes(next(fastq.iterdir()).read_bytes())
    extra_rows,_,extra_state=reconcile_files(["SRR1","SRR2"],facts,fastq)
    assert extra_state!="SUCCESS" and any(row["object_role"]=="NEGATIVE_OBJECT" and row["srr"]=="SRR1" for row in extra_rows)

    # Duplicate expected and physical basenames remain explicit non-success cases.
    duplicate_expected=root/"duplicate_expected.csv"
    with duplicate_expected.open("w",newline="") as handle:
        writer=csv.DictWriter(handle,["run_accession","library_layout","fastq_ftp","fastq_md5","fastq_bytes"]); writer.writeheader()
        for srr in ("SRR1","SRR2"): writer.writerow({"run_accession":srr,"library_layout":"SINGLE","fastq_ftp":"ftp/shared.fastq.gz","fastq_md5":"a"*32,"fastq_bytes":"1"})
    try: expected_file_facts(duplicate_expected); raise AssertionError("duplicate expected basename accepted")
    except GateError: pass
    extra.unlink()
    duplicated=root/"duplicate_physical"; duplicate_fact=next(fact for fact in facts if fact["srr"]=="SRR1" and fact["basename"].endswith("_1.fastq.gz")); blob=(fastq/duplicate_fact["basename"]).read_bytes()
    for directory in ("a","b"):
        path=duplicated/directory/"SRR1_1.fastq.gz"; path.parent.mkdir(parents=True); path.write_bytes(blob)
    duplicate_rows,_,duplicate_state=reconcile_files(["SRR1"],[duplicate_fact],duplicated)
    assert duplicate_state!="SUCCESS" and len([row for row in duplicate_rows if row.get("object_role")=="NEGATIVE_OBJECT"])==2
    assert {row["relative_path"] for row in duplicate_rows if row.get("object_role")=="NEGATIVE_OBJECT"}=={"a/SRR1_1.fastq.gz","b/SRR1_1.fastq.gz"}

    # Technical failures stay attached to the affected SRR expected object.
    for mutation,reason in (({"remote_md5":"0"*32},"MD5_MISMATCH"),({"expected_bytes":999},"BYTE_SIZE_MISMATCH")):
        changed=[dict(fact) for fact in facts]; changed[0].update(mutation)
        assert reason in next(row for row in reconcile_files(["SRR1","SRR2"],changed,fastq)[0] if row.get("basename")==changed[0]["basename"])["reasons"]
    broken=fastq/facts[0]["basename"]; original=broken.read_bytes(); broken.write_bytes(b"not gzip")
    assert "GZIP_INTEGRITY_FAILURE" in next(row for row in reconcile_files(["SRR1","SRR2"],facts,fastq)[0] if row.get("basename")==facts[0]["basename"])["reasons"]
    broken.write_bytes(original)

print("PASS: Phase II multi-SRR identity, topology, layout, and physical-file matrix")
