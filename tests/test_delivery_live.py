#!/usr/bin/env python3

import csv, gzip, hashlib, pathlib, sys

if len(sys.argv) != 3:
    raise SystemExit("Usage: test_delivery_live.py <formal-root> <work-root>")
formal=pathlib.Path(sys.argv[1]).resolve(); work=pathlib.Path(sys.argv[2]).resolve()
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"python"))
from delivery_core import parse_resolved_sets

expected=["SRR11523530","SRR11523531","SRR11523532","SRR11523533"]
pre,_=parse_resolved_sets(work/"preflight-out"); full,_=parse_resolved_sets(work/"full-out")
with (formal/"09_manifest/accession_manifest.tsv").open(newline="") as f: access=list(csv.DictReader(f,delimiter="\t"))
delivered=sorted(row["srr_accession"] for row in access if row["delivery_state"]=="DELIVERED")
assert pre==full==delivered==expected
with (formal/"09_manifest/artifact_inventory.tsv").open(newline="") as f: artifacts=list(csv.DictReader(f,delimiter="\t"))
assert all(row["schema_version"]=="0.1.0-dev" for row in artifacts)
assert "09_manifest/artifact_inventory.tsv" not in {row["relative_path"] for row in artifacts}
assert [row["relative_path"] for row in artifacts]==sorted(row["relative_path"] for row in artifacts)
actual_artifacts=sorted(str(path.relative_to(formal)) for path in formal.rglob("*") if path.is_file() and path != formal/"09_manifest/artifact_inventory.tsv")
assert [row["relative_path"] for row in artifacts]==actual_artifacts
fastq=[row for row in artifacts if row["artifact_type"]=="FASTQ"]
assert len(fastq)==4
for row in fastq:
    path=formal/row["relative_path"]
    assert path.stat().st_size==int(row["file_size"])
    digest=hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda:handle.read(1024*1024),b""): digest.update(block)
    assert digest.hexdigest()==row["sha256"]
    assert row["local_md5"]==row["remote_source_md5"] and row["checksum_result"]=="PASS"
    with gzip.open(path,"rb") as handle:
        for _ in iter(lambda:handle.read(1024*1024),b""): pass
    assert row["gzip_integrity_result"]=="PASS"
for path in formal.rglob("*"):
    lowered=path.name.lower()
    assert not lowered.endswith((".sra",".bam",".cram"))
    assert "series_matrix" not in lowered and "supplementary" not in lowered
assert not (formal/"work").exists() and not (formal/".nextflow").exists() and not (formal/"conda-cache").exists()
print("PASS: published delivery exact sets, manifests, hashes, gzip integrity, and boundaries")
