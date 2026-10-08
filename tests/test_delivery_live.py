#!/usr/bin/env python3

import csv, gzip, hashlib, pathlib, sys


if __name__ == "__main__":
    if len(sys.argv) not in (3,4):
        raise SystemExit("Usage: test_delivery_live.py <formal-root> <work-root> [metadata-validation-root]")
    formal=pathlib.Path(sys.argv[1]).resolve(); work=pathlib.Path(sys.argv[2]).resolve()
    metadata=pathlib.Path(sys.argv[3]).resolve() if len(sys.argv)==4 else None
    sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"python"))
    from delivery_core import expected_file_facts, parse_resolved_sets, validate_artifact_inventory

    pre,_=parse_resolved_sets(formal/"00_source/fetchngs_preflight"); full,_=parse_resolved_sets(formal/"00_source/fetchngs_full")
    retained_pre,_=parse_resolved_sets(metadata/"preflight" if metadata else work/"preflight-out"); retained_full,_=parse_resolved_sets(work/"full-out")
    with (formal/"09_manifest/accession_manifest.tsv").open(newline="") as f: access=list(csv.DictReader(f,delimiter="\t"))
    delivered=sorted(row["srr_accession"] for row in access if row["delivery_state"]=="DELIVERED")
    approved=(formal/"09_manifest/approved_srrs.txt").read_text().splitlines()
    assert approved==sorted(set(approved))==pre==full==retained_pre==retained_full==delivered
    with (formal/"09_manifest/artifact_inventory.tsv").open(newline="") as f: artifacts=list(csv.DictReader(f,delimiter="\t"))
    assert validate_artifact_inventory(formal)==artifacts
    assert all(row["schema_version"]=="0.3.0-dev" for row in artifacts)
    assert "09_manifest/artifact_inventory.tsv" not in {row["relative_path"] for row in artifacts}
    assert [row["relative_path"] for row in artifacts]==sorted(row["relative_path"] for row in artifacts)
    fastq=[row for row in artifacts if row["artifact_type"]=="FASTQ"]
    assert len(fastq)==4
    facts=expected_file_facts(formal/"00_source/fetchngs_full/samplesheet/samplesheet.csv")
    facts_by_srr={row["srr"]:row for row in facts}; access_by_srr={row["srr_accession"]:row for row in access}
    for row in fastq:
        path=formal/row["relative_path"]
        fact=facts_by_srr[row["srr_accession"]]; accession=access_by_srr[row["srr_accession"]]
        assert path.name==fact["basename"]
        assert path.stat().st_size==fact["expected_bytes"]==int(row["file_size"])==int(accession["expected_bytes"])==int(accession["delivered_bytes"])
        digest=hashlib.sha256(); md5=hashlib.md5()
        with path.open("rb") as handle:
            for block in iter(lambda:handle.read(1024*1024),b""): digest.update(block); md5.update(block)
        assert digest.hexdigest()==row["sha256"]
        assert md5.hexdigest()==fact["remote_md5"]==row["remote_source_md5"]==row["local_md5"] and row["checksum_result"]=="PASS"
        with gzip.open(path,"rb") as handle:
            for _ in iter(lambda:handle.read(1024*1024),b""): pass
        assert row["gzip_integrity_result"]=="PASS"
    for path in formal.rglob("*"):
        lowered=path.name.lower()
        assert not lowered.endswith((".sra",".bam",".cram"))
        if lowered != "supplementary_candidates.tsv":
            assert "series_matrix" not in lowered and "supplementary" not in lowered
    assert not (formal/"work").exists() and not (formal/".nextflow").exists() and not (formal/"conda-cache").exists()
    with (formal/"09_manifest/workflow_manifest.tsv").open(newline="") as handle: workflow=list(csv.DictReader(handle,delimiter="\t"))[0]
    with (formal/"09_manifest/branch_delivery.tsv").open(newline="") as handle: branches=list(csv.DictReader(handle,delimiter="\t"))
    assert workflow["publication_state"]=="SUCCESS" and workflow["top_level_result"]=="SUCCESS" and formal.is_dir()
    assert workflow["download_authorized"]=="TRUE" and int(workflow["delivered_srr_count"])==len(approved)==len(fastq)
    assert branches and all(row["branch_delivery_state"]=="PASS" and not row["reason_codes"] for row in branches)
    assert sorted({srr for row in branches for srr in row["delivered_srrs"].split(";")})==approved
    print("PASS: published delivery exact sets, manifests, hashes, gzip integrity, and boundaries")
