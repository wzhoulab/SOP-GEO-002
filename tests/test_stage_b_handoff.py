#!/usr/bin/env python3
"""Stage B producer handoff projection and portability tests."""

from __future__ import annotations

import csv
import pathlib
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from brs_handoff import (HANDOFF_FIELDS, HandoffError, build_handoff_rows, complete_unit_srrs,
                         handoff_facts, validate_handoff_rows, write_handoff)


def approved(rows):
    return [
        {"gse_accession": "GSE1", "gsm_accession": gsm, "srx_accession": srx,
         "srr_accession": srr, "approval_state": "APPROVED"}
        for gsm, srx, srr in rows
    ]


def delivered(srr, layout, basename, mate):
    return {"object_role": "EXPECTED_OBJECT", "srr": srr, "library_layout": layout,
            "basename": basename, "mate": mate, "state": "DELIVERED"}


def library(gsm, srx, organism="Homo sapiens", status="RESOLVED"):
    return {"gsm_accession": gsm, "srx_accession": srx, "organism": organism,
            "reference_context_status": status, "library_strategy": "RNA-Seq",
            "library_selection": "cDNA"}


# One SE unit and one PE unit on the same GSM produce two distinct runnable rows.
manifest = approved([("GSM1", "SRX1", "SRR1"), ("GSM1", "SRX2", "SRR2")])
files = [
    delivered("SRR1", "SINGLE", "SRX1_SRR1.fastq.gz", "SINGLE"),
    delivered("SRR2", "PAIRED", "SRX2_SRR2_1.fastq.gz", "R1"),
    delivered("SRR2", "PAIRED", "SRX2_SRR2_2.fastq.gz", "R2"),
]
libs = [library("GSM1", "SRX1"), library("GSM1", "SRX2")]
rows = build_handoff_rows("GSE1", manifest, files, libs, ["SRR1", "SRR2"])
assert [row["unit_id"] for row in rows] == ["SRR1", "SRR2"]
assert set(rows[0]) == set(HANDOFF_FIELDS)
assert rows[0]["layout"] == "SE" and rows[0]["fastq_2"] == "" and rows[0]["fastq_1"] == "SRX1_SRR1.fastq.gz"
assert rows[1]["layout"] == "PE" and rows[1]["fastq_1"] == "SRX2_SRR2_1.fastq.gz" and rows[1]["fastq_2"] == "SRX2_SRR2_2.fastq.gz"
assert rows[0]["sample_id"] == "GSM1" and rows[0]["source_experiment"] == "SRX1" and rows[0]["source_run"] == "SRR1"
assert rows[0]["organism"] == "Homo sapiens" and rows[0]["organism_context"] == "RESOLVED"
assert rows[0]["assay"] == "RNA-Seq" and rows[0]["library_selection"] == "cDNA"
# No physical FASTQ appears twice.
physical = [value for row in rows for value in (row["fastq_1"], row["fastq_2"]) if value]
assert len(physical) == len(set(physical))

# An incomplete PE mate is neither a runnable row nor recast as SE.
partial = [delivered("SRR2", "PAIRED", "SRX2_SRR2_1.fastq.gz", "R1")]
assert complete_unit_srrs(["SRR2"], partial) == []
assert build_handoff_rows("GSE1", manifest, partial, libs, ["SRR2"]) == []
# A missing mate row and a structural R2 are still not runnable.
absent = [delivered("SRR2", "PAIRED", "SRX2_SRR2_1.fastq.gz", "R1"),
          {"object_role": "EXPECTED_OBJECT", "srr": "SRR2", "library_layout": "PAIRED",
           "basename": "SRX2_SRR2_2.fastq.gz", "mate": "R2", "state": "MISSING"}]
assert complete_unit_srrs(["SRR2"], absent) == []

# Extra/negative objects attached to a run exclude it from the runnable set.
negatives = files + [{"object_role": "NEGATIVE_OBJECT", "srr": "SRR1", "basename": "unexpected.fastq.gz",
                      "relative_path": "unexpected.fastq.gz", "state": "EXTRA", "reasons": "UNAPPROVED_FASTQ"}]
assert complete_unit_srrs(["SRR1"], negatives) == []

# ARX/ERX-style families retain their exact archive identities.
ark_manifest = approved([("GSM9", "ERX9", "ERR9")])
ark_rows = build_handoff_rows("GSE1", ark_manifest, [delivered("ERR9", "SINGLE", "ERX9_ERR9.fastq.gz", "SINGLE")],
                              [library("GSM9", "ERX9")], ["ERR9"])
assert ark_rows[0]["source_experiment"] == "ERX9" and ark_rows[0]["source_run"] == "ERR9"

# No complete unit yields no rows, and duplicate files fail closed.
assert build_handoff_rows("GSE1", manifest, [], libs, []) == []
try:
    validate_handoff_rows([dict(rows[0], unit_id="A"), dict(rows[0], unit_id="B")])
    raise AssertionError("duplicate physical FASTQ was accepted")
except HandoffError:
    pass

# The TSV is written beside the FASTQs and stays portable when the whole
# isolated delivery directory is moved.
with tempfile.TemporaryDirectory() as temporary:
    base = pathlib.Path(temporary)
    fastq_dir = base / "delivery" / "02_fastq"
    fastq_dir.mkdir(parents=True)
    for row in rows:
        for value in (row["fastq_1"], row["fastq_2"]):
            if value:
                (fastq_dir / value).write_bytes(b"fastq\n")
    written = write_handoff(fastq_dir, rows)
    facts = handoff_facts(base / "delivery")
    assert facts["relative_path"] == "02_fastq/BRS001_handoff.tsv"
    assert len(facts["rows"]) == 2
    moved = base / "moved"
    shutil.copytree(base / "delivery", moved)
    handoff = moved / "02_fastq" / "BRS001_handoff.tsv"
    with handoff.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            for value in (row["fastq_1"], row["fastq_2"]):
                if value:
                    assert (handoff.parent / value).is_file(), value
    assert written.exists()

print("PASS: Stage B BRS-001 handoff projection, completeness, and portability")
