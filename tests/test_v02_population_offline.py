#!/usr/bin/env python3

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from identity_core import (  # noqa: E402
    SelectionError,
    assess_srx_scope,
    parse_gsm_selection,
    reconcile_identity,
    resolve_relationship,
    selection_record_rows,
)


def technical(source="ENA", strategy="RNA-Seq", source_value="TRANSCRIPTOMIC", selection="cDNA", instrument="Illumina HiSeq 2000", layout="SINGLE"):
    return {"source_system": source, "library_strategy": strategy, "library_source": source_value,
            "library_selection": selection, "instrument_model": instrument, "library_layout": layout,
            **({"title": "bulk RNA-seq", "library_prep": "Cells were harvested and total RNA was extracted. Poly(A) RNA was purified and cDNA libraries were constructed."}
               if strategy == "RNA-Seq" else {})}


def experiment(srrs, facts=None, **extra):
    return {"sra_srr": list(srrs), "ena_srr": list(srrs),
            "technical_facts": facts or [technical()], **extra}


assert parse_gsm_selection("All", ["GSM1", "GSM2"], ["GSM1"]) == {"mode": "ALL", "selected_gsms": ["GSM1"]}
assert parse_gsm_selection("A", ["GSM1", "GSM2"], ["GSM1"]) == {"mode": "ALL", "selected_gsms": ["GSM1"]}
assert parse_gsm_selection("GSM2 GSM1", ["GSM1", "GSM2"], ["GSM1", "GSM2"])["selected_gsms"] == ["GSM1", "GSM2"]
assert parse_gsm_selection("Q", ["GSM1"], ["GSM1"])["mode"] == "QUIT"
# Control words are case-insensitive; accession grammar is unchanged.
assert parse_gsm_selection("all", ["GSM1", "GSM2"], ["GSM1"])["mode"] == "ALL"
assert parse_gsm_selection("quit", ["GSM1"], ["GSM1"])["mode"] == "QUIT"
for value in ("SRX1", "SRR1", "1", "sample title", "GSM9", "GSM1,GSM2", "GSM1\tGSM2", "A GSM1"):
    try:
        parse_gsm_selection(value, ["GSM1"], ["GSM1"])
        raise AssertionError(f"invalid selection accepted: {value}")
    except SelectionError:
        pass
try:
    parse_gsm_selection("GSM1", ["GSM1"], [])
    raise AssertionError("zero selectable GSM was not handled")
except SelectionError as error:
    assert str(error) == "NO_SELECTABLE_ELIGIBLE_GSM"

assert resolve_relationship({"GEO": ["SRX1"], "NCBI_SRA": []})["state"] == "CONFIRMED"
assert "SOURCE_ASYMMETRY" in resolve_relationship({"GEO": ["SRX1"], "NCBI_SRA": []})["reasons"]
continued = resolve_relationship({"NCBI_SRA": ["SRR1"], "ENA": []}, {"ENA": "TEMPORARY_UNAVAILABLE"})
assert continued["state"] == "CONFIRMED" and any(item.startswith("SOURCE_TEMPORARY_UNAVAILABLE") for item in continued["reasons"])
stopped = resolve_relationship({"NCBI_SRA": [], "ENA": []}, {"ENA": "TEMPORARY_UNAVAILABLE"})
assert stopped["state"] == "MISSING" and "RELATIONSHIP_TEMPORARILY_UNAVAILABLE" in stopped["reasons"]

assert assess_srx_scope(technical(instrument="Illumina NovaSeq"))["disposition"] == "IN_SCOPE"
assert assess_srx_scope(technical(instrument="Oxford Nanopore MinION"))["disposition"] == "OUT_OF_SCOPE"
assert assess_srx_scope({"library_strategy": "RNA-Seq", "library_source": "TRANSCRIPTOMIC"})["disposition"] == "UNRESOLVED"
conflicting_facts = [technical("NCBI_SRA"), technical("ENA", strategy="ChIP-Seq")]
assert assess_srx_scope({"technical_facts": conflicting_facts})["disposition"] == "UNRESOLVED"

multi = reconcile_identity(
    "GSE1",
    [{"gsm": "GSM1", "eligibility": "ELIGIBLE", "geo_srx": ["SRX1", "SRX2"], "sra_srx": ["SRX1", "SRX2"]}],
    {"SRX1": experiment(["SRR1", "SRR2"], [technical("NCBI_SRA", instrument="Illumina HiSeq 2000")]),
     "SRX2": experiment(["SRR3"], [technical("ENA", instrument="Illumina NovaSeq", layout="PAIRED")])},
    selected_gsms=["GSM1"], selection_mode="SUBSET", selection_utc="2026-08-25 12:00:00 UTC",
)
assert multi["top_level_result"] == "SUCCESS"
assert multi["approved_srrs"] == ["SRR1", "SRR2", "SRR3"]
assert {row["srx_accession"] for row in multi["manifest"] if row["approval_state"] == "APPROVED"} == {"SRX1", "SRX2"}
assert all(row["scope_disposition"] == "IN_SCOPE" for row in multi["manifest"] if row["approval_state"] == "APPROVED")

out_of_scope = reconcile_identity(
    "GSE1", [{"gsm": "GSM1", "eligibility": "ELIGIBLE", "geo_srx": ["SRX1", "SRX2"], "sra_srx": ["SRX1", "SRX2"]}],
    {"SRX1": experiment(["SRR1"]), "SRX2": experiment(["SRR2"], [technical(strategy="ChIP-Seq")])},
    selected_gsms=["GSM1"], selection_mode="ALL",
)
assert out_of_scope["gsm_results"]["GSM1"]["eligibility"] == "ELIGIBLE"
assert out_of_scope["approved_srrs"] == ["SRR1"]
assert any(row["scope_disposition"] == "OUT_OF_SCOPE" and row["approval_state"] == "EXCLUDED" for row in out_of_scope["manifest"])

unresolved = reconcile_identity(
    "GSE1", [{"gsm": "GSM1", "eligibility": "ELIGIBLE", "geo_srx": ["SRX1", "SRX2"], "sra_srx": ["SRX1", "SRX2"]}],
    {"SRX1": experiment(["SRR1"]), "SRX2": experiment(["SRR2"], [{"library_strategy": "RNA-Seq", "library_source": "TRANSCRIPTOMIC"}])},
    selected_gsms=[], selection_mode="NONE",
)
assert unresolved["gsm_results"]["GSM1"]["eligibility"] == "ELIGIBLE"
assert unresolved["srx_results"]["SRX2"]["scope_disposition"] == "UNRESOLVED"
assert unresolved["approved_srrs"] == []

zero_srr = reconcile_identity("GSE1", [{"gsm": "GSM1", "eligibility": "ELIGIBLE", "geo_srx": [], "sra_srx": []}], {}, selected_gsms=["GSM1"], selection_mode="ALL")
assert zero_srr["top_level_result"] == "SUCCESS" and zero_srr["selected_gsms"] == ["GSM1"] and zero_srr["approved_srrs"] == []
assert zero_srr["manifest"][0]["approval_state"] == "SELECTED_NO_SRR"

review_sibling = reconcile_identity(
    "GSE1",
    [{"gsm": "GSM1", "eligibility": "ELIGIBLE", "geo_srx": ["SRX1"], "sra_srx": ["SRX1"]},
     {"gsm": "GSM2", "eligibility": "ELIGIBLE", "geo_srx": ["SRX2"], "sra_srx": ["SRX2"]}],
    {"SRX1": experiment(["SRR1"]), "SRX2": experiment(["SRR2"], [{"library_strategy": "RNA-Seq", "library_source": "TRANSCRIPTOMIC"}])},
    selected_gsms=["GSM1"], selection_mode="SUBSET",
)
assert review_sibling["top_level_result"] == "SUCCESS" and review_sibling["approved_srrs"] == ["SRR1"]

conflict = reconcile_identity(
    "GSE1", [{"gsm": "GSM1", "eligibility": "ELIGIBLE", "geo_srx": ["SRX1"], "sra_srx": ["SRX1"]},
              {"gsm": "GSM2", "eligibility": "ELIGIBLE", "geo_srx": ["SRX1"], "sra_srx": ["SRX1"]}],
    {"SRX1": experiment(["SRR1"])}, selected_gsms=[], selection_mode="NONE")
assert conflict["top_level_result"] == "STOPPED_FOR_REVIEW" and conflict["approved_srrs"] == []

rows = selection_record_rows("GSE1", ["GSM2", "GSM1"], "SUBSET", "2026-08-25 12:00:00 UTC")
assert [row["gsm_accession"] for row in rows] == ["GSM1", "GSM2"]
assert all(set(row) == {"schema_version", "gse_accession", "gsm_accession", "selection_mode", "selection_utc"} for row in rows)

print("PASS: v0.2 population, selection, per-SRX scope, asymmetry, and conflict contracts")
