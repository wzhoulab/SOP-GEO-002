#!/usr/bin/env python3

import csv, gzip, hashlib, json, pathlib, sys, tempfile

ROOT=pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/"python"))
from identity_core import approved_bytes, approved_sha256, reconcile_identity
from delivery_core import GateError, expected_file_facts, parse_resolved_sets, reconcile_files
from run_topology import evaluate_phase_ii_branches, evaluate_phase_ii_slice, summarize_run_file_facts

cases=json.loads((ROOT/"tests/fixtures/phase_ii_multi_srr.json").read_text())

for case in cases.values():
    for experiment in case["experiments"].values():
        experiment["technical_facts"] = [{"source_system": "ENA", "library_strategy": "RNA-Seq", "library_source": "TRANSCRIPTOMIC", "library_selection": "cDNA", "instrument_model": "Illumina HiSeq 2000", "title": "bulk RNA-seq", "library_prep": "Cells were harvested and total RNA was extracted. Poly(A) RNA was purified and cDNA libraries were constructed."}]

def facts_for(srrs,layout):
    rows=[]
    for srr in reversed(srrs):
        suffixes=("_1","_2") if layout=="PAIRED" else ("",)
        for index,suffix in enumerate(suffixes,1):
            rows.append({"srr":srr,"basename":f"{srr}{suffix}.fastq.gz","remote_md5":f"{index}"*32,
                         "expected_bytes":100+index,"url":f"ftp/{srr}{suffix}.fastq.gz","library_layout":layout,
                         "mate":"SINGLE" if layout=="SINGLE" else f"R{index}"})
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
    assert state=="STOPPED_FOR_REVIEW"
    assert ("BRANCH_SRR_CARDINALITY_OUT_OF_RANGE" in reasons if name=="out_of_slice_many_runs" else "APPROVED_GSM_MULTIPLE_SRX" in reasons)

def branch_manifest(specification):
    rows=[]
    for gsm,srx,srrs in specification:
        rows += [{"gse_accession":"GSE1","gsm_accession":gsm,"srx_accession":srx,
                  "srr_accession":srr,"assay_eligibility":"ELIGIBLE",
                  "identity_state":"CONFIRMED","approval_state":"APPROVED"} for srr in srrs]
    return rows

def policy_case(specification,layout="SINGLE",summary_srrs=None):
    manifest=branch_manifest(specification); approved=[row["srr_accession"] for row in manifest]
    summaries=summarize_run_file_facts(facts_for(summary_srrs if summary_srrs is not None else approved,layout))
    return evaluate_phase_ii_branches(manifest,summaries)

# Branch-wise cardinality matrix, including the GSE18156-shaped two-branch case.
for specification in (
    [("GSM1","SRX1",["SRR1","SRR2"])],
    [("GSM1","SRX1",["SRR1","SRR2","SRR3","SRR4"])],
    [("GSM1","SRX1",["SRR1","SRR2"]),("GSM2","SRX2",["SRR3","SRR4"])],
    [("GSM1","SRX1",["SRR1","SRR2","SRR3","SRR4"]),("GSM2","SRX2",["SRR5","SRR6","SRR7","SRR8"])],
    [("GSM453868","SRX013340",["SRR030769","SRR030770"]),("GSM453869","SRX013341",["SRR030771","SRR030772"])],
):
    state,reasons,branches=policy_case(specification)
    assert state=="PASS" and reasons==[] and len(branches)==len(specification)
    assert all(row["branch_validation_state"]=="PASS" for row in branches)

negative_policy_cases=[
    ([("GSM1","SRX1",["SRR1","SRR2"]),("GSM1","SRX2",["SRR3","SRR4"])],"APPROVED_GSM_MULTIPLE_SRX"),
    ([("GSM1","SRX1",["SRR1"])],"BRANCH_SRR_CARDINALITY_OUT_OF_RANGE"),
    ([("GSM1","SRX1",["SRR1","SRR2","SRR3","SRR4","SRR5"])],"BRANCH_SRR_CARDINALITY_OUT_OF_RANGE"),
    ([("GSM1","SRX1",["SRR1","SRR2"]),("GSM2","SRX1",["SRR3","SRR4"])],"APPROVED_SRX_MULTIPLE_GSM"),
]
for specification,reason in negative_policy_cases:
    state,reasons,branches=policy_case(specification)
    assert state=="STOPPED_FOR_REVIEW" and reason in reasons
    assert all(row["branch_validation_state"]=="STOPPED_FOR_REVIEW" for row in branches)

# Stage-one scale policy: three valid branches may contain nine approved SRRs
# and eighteen paired FASTQ objects without a fixed total-size rejection.
state,reasons,branches=policy_case([
    ("GSM1","SRX1",["SRR1","SRR2","SRR3"]),
    ("GSM2","SRX2",["SRR4","SRR5","SRR6"]),
    ("GSM3","SRX3",["SRR7","SRR8","SRR9"]),
], layout="PAIRED")
assert state=="PASS" and reasons==[] and len(branches)==3
assert sum(row["expected_fastq_count"] for row in branches)==18

# Cross-branch layouts must be uniform and every approved SRR must have one summary.
manifest=branch_manifest([("GSM1","SRX1",["SRR1","SRR2"]),("GSM2","SRX2",["SRR3","SRR4"])])
mixed=summarize_run_file_facts(facts_for(["SRR1","SRR2"],"SINGLE")+facts_for(["SRR3","SRR4"],"PAIRED"))
assert "MIXED_OR_UNSUPPORTED_LAYOUT_FOR_SLICE" in evaluate_phase_ii_branches(manifest,mixed)[1]
assert "RUN_FILE_FACT_SET_MISMATCH" in policy_case([("GSM1","SRX1",["SRR1","SRR2"])],summary_srrs=["SRR1"])[1]

# Duplicate canonical rows are never hidden by set normalization.
duplicate=branch_manifest([("GSM1","SRX1",["SRR1","SRR2"])])
duplicate.append(dict(duplicate[0]))
duplicate_summaries=summarize_run_file_facts(facts_for(["SRR1","SRR2"],"SINGLE"))
assert "DUPLICATE_CANONICAL_APPROVED_SRR" in evaluate_phase_ii_branches(duplicate,duplicate_summaries)[1]

with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)
    # Duplicate metadata, sibling subset, and sibling expansion are rejected or non-equal.
    for directory,sets in (("duplicate",[["SRR1","SRR1"],["SRR1"],["SRR1"]]),
                           ("subset",[["SRR1"],["SRR1"],["SRR1"]]),
                           ("expansion",[["SRR1","SRR2","SRR3"],["SRR1","SRR2","SRR3"],["SRR1","SRR2","SRR3"]])):
        out=root/directory; (out/"samplesheet").mkdir(parents=True); (out/"metadata").mkdir()
        for path,delimiter,values in ((out/"samplesheet/samplesheet.csv",",",sets[0]),(out/"samplesheet/id_mappings.csv",",",sets[1])):
            with path.open("w",newline="") as handle:
                writer=csv.DictWriter(handle,["run_accession"],delimiter=delimiter); writer.writeheader(); writer.writerows({"run_accession":value} for value in values)
        for submitted in sorted(set(sets[0])):
            with (out/f"metadata/{submitted}.runinfo.tsv").open("w",newline="") as handle:
                writer=csv.DictWriter(handle,["run_accession"],delimiter="\t"); writer.writeheader()
                writer.writerows({"run_accession":value} for value in sets[2])
    try: parse_resolved_sets(root/"duplicate"); raise AssertionError("duplicate metadata accepted")
    except GateError: pass
    assert parse_resolved_sets(root/"subset")[0]==["SRR1"]
    assert parse_resolved_sets(root/"expansion")[0]==["SRR1","SRR2","SRR3"]

    # Input-specific runinfo files may overlap when two submitted SRRs expand
    # to the same SRX sibling set.  Their aggregate identity is the exact
    # union, while a duplicate row inside any one artifact remains invalid.
    overlap=root/"overlap"; (overlap/"samplesheet").mkdir(parents=True); (overlap/"metadata").mkdir()
    for path,delimiter in ((overlap/"samplesheet/samplesheet.csv",","),(overlap/"samplesheet/id_mappings.csv",",")):
        with path.open("w",newline="") as handle:
            writer=csv.DictWriter(handle,["run_accession"],delimiter=delimiter); writer.writeheader()
            writer.writerows({"run_accession":value} for value in ("SRR1","SRR2"))
    for name in ("SRR1.runinfo_ftp.tsv","SRR2.runinfo_ftp.tsv"):
        with (overlap/"metadata"/name).open("w",newline="") as handle:
            writer=csv.DictWriter(handle,["run_accession"],delimiter="\t"); writer.writeheader()
            writer.writerows({"run_accession":value} for value in ("SRR1","SRR2"))
    resolved,observed=parse_resolved_sets(overlap)
    assert resolved==["SRR1","SRR2"] and observed["metadata/*.runinfo_ftp.tsv"]==resolved

    internal_duplicate=root/"internal-duplicate"; (internal_duplicate/"samplesheet").mkdir(parents=True); (internal_duplicate/"metadata").mkdir()
    for path,delimiter in ((internal_duplicate/"samplesheet/samplesheet.csv",","),(internal_duplicate/"samplesheet/id_mappings.csv",",")):
        with path.open("w",newline="") as handle:
            writer=csv.DictWriter(handle,["run_accession"],delimiter=delimiter); writer.writeheader()
            writer.writerow({"run_accession":"SRR1"})
    with (internal_duplicate/"metadata/SRR1.runinfo_ftp.tsv").open("w",newline="") as handle:
        writer=csv.DictWriter(handle,["run_accession"],delimiter="\t"); writer.writeheader()
        writer.writerows({"run_accession":"SRR1"} for _ in range(2))
    try: parse_resolved_sets(internal_duplicate); raise AssertionError("single-artifact duplicate accepted")
    except GateError: pass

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
        fields=["run_accession","experiment_accession","library_layout","fastq_ftp","fastq_md5","fastq_bytes","fastq_1","fastq_2"]
        writer=csv.DictWriter(handle,fields); writer.writeheader()
        for srr in ("SRR1","SRR2"): writer.writerow({"run_accession":srr,"experiment_accession":"SRX1","library_layout":"SINGLE","fastq_ftp":"ftp/shared.fastq.gz","fastq_md5":"a"*32,"fastq_bytes":"1","fastq_1":"shared.fastq.gz","fastq_2":""})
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
