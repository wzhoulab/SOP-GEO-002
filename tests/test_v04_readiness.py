#!/usr/bin/env python3
"""Focused offline tests for the v0.4 producer metadata/readiness records."""

from __future__ import annotations

import csv
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'python'))

from v04_readiness import (
    LIBRARY_METADATA_FIELDS,
    READINESS_FIELDS,
    READINESS_PROFILE,
    _umi_status,
    build_library_metadata,
    build_sample_readiness,
    write_sample_readiness,
)


def manifest(rows):
    return [
        {
            "gse_accession": "GSE1", "gsm_accession": gsm, "srx_accession": srx,
            "srr_accession": srr, "selection_state": "SELECTED",
            "scope_disposition": "IN_SCOPE", "library_layout": layout,
        }
        for gsm, srx, srr, layout in rows
    ]


def facts(srr="SRR1", organism="Homo sapiens", tax_id="9606", layout="SINGLE", **extra):
    value = {
        "source_system": "NCBI_SRA", "library_strategy": "RNA-Seq",
        "library_source": "TRANSCRIPTOMIC", "library_selection": "cDNA",
        "instrument_model": "Illumina NovaSeq", "organism": organism,
        "tax_id": tax_id, "library_layout": layout,
        "provenance": {"record_type": "EXPERIMENT_PACKAGE", "record_index": 1},
    }
    value.update(extra)
    return [value]


def build(rows, geo=None, sra=None):
    geo = geo or [{"gsm_accession": rows[0][0], "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"}]
    sra = sra or {rows[0][1]: facts()}
    return build_library_metadata(
        "GSE1",
        [{"gsm_accession": gsm, "organism": "Homo sapiens", "tax_id": "9606"} for gsm, *_ in rows],
        geo,
        sra,
        {},
        [],
        manifest(rows),
    )


def completeness(gsm, state="COMPLETE"):
    return [{
        "entity_level": "GSM", "entity_accession": gsm,
        "parent_gse_accession": "GSE1", "completeness": state,
    }, {
        "entity_level": "GSE", "entity_accession": "GSE1",
        "parent_gse_accession": "", "completeness": state,
    }]


def test_single_complete_and_missing_optional_facts():
    rows = build([("GSM1", "SRX1", "SRR1", "SINGLE")])
    assert len(rows) == 1
    row = rows[0]
    assert set(row) == set(LIBRARY_METADATA_FIELDS)
    assert row["reference_context_status"] == "RESOLVED"
    assert row["declared_analysis_layout"] == "SINGLE"
    assert row["analysis_read_roles"] == "SINGLE"
    assert row["strandedness"] == "UNKNOWN"
    assert row["molecular_umi_status"] == "NOT_REPORTED"
    readiness = build_sample_readiness(["GSM1"], rows, completeness("GSM1"), [{"gsm_accession": "GSM1", "artifact_role": "SINGLE"}])
    assert readiness[0]["brs_ready"] == "YES"
    assert readiness[0]["reason_codes"] == "NONE"
    assert readiness[0]["readiness_profile"] == READINESS_PROFILE
    assert readiness[0]["gse_accession"] == "GSE1"


def test_gse_projection_uses_unique_gse_entity_row_for_all_selected_gsms():
    rows = build([("GSM1", "SRX1", "SRR1", "SINGLE"), ("GSM2", "SRX2", "SRR2", "SINGLE")])
    completeness_rows = [
        {"entity_level": "GSM", "entity_accession": "GSM1", "parent_gse_accession": "GSE1", "completeness": "COMPLETE"},
        {"entity_level": "GSM", "entity_accession": "GSM2", "parent_gse_accession": "GSE1", "completeness": "COMPLETE"},
        {"entity_level": "GSE", "entity_accession": "GSE1", "parent_gse_accession": "", "completeness": "COMPLETE"},
    ]
    expected = [
        {"gsm_accession": "GSM1", "srx_accession": "SRX1", "artifact_role": "SINGLE"},
        {"gsm_accession": "GSM2", "srx_accession": "SRX2", "artifact_role": "SINGLE"},
    ]
    readiness = build_sample_readiness(["GSM1", "GSM2"], rows, completeness_rows, expected)
    assert len(readiness) == 2
    assert {row["gse_accession"] for row in readiness} == {"GSE1"}
    assert all("delivery_completeness.tsv:entity_level=GSM" in row["supporting_record_refs"] for row in readiness)


def test_resolved_umi_and_pe_roles():
    rows = build(
        [("GSM1", "SRX1", "SRR1", "PAIRED")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "molecular UMI: R1 8bp", "occurrence_index": "2"},
        ],
        sra={"SRX1": facts(layout="PAIRED")},
    )
    assert rows[0]["analysis_read_roles"] == "R1;R2"
    assert rows[0]["molecular_umi_status"] == "PRESENT_RESOLVED"
    readiness = build_sample_readiness(["GSM1"], rows, completeness("GSM1"), [
        {"gsm_accession": "GSM1", "artifact_role": "R1"},
        {"gsm_accession": "GSM1", "artifact_role": "R2"},
    ])
    assert readiness[0]["brs_ready"] == "YES"


def test_unresolved_umi_does_not_block_and_organism_conflict_does():
    umi_rows = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "molecular UMI: present", "occurrence_index": "2"},
        ],
    )
    assert umi_rows[0]["molecular_umi_status"] == "PRESENT_UNRESOLVED"
    assert "MOLECULAR_UMI_STRUCTURE_UNRESOLVED" in umi_rows[0]["reason_codes"]
    readiness = build_sample_readiness(["GSM1"], umi_rows, completeness("GSM1"), [{"gsm_accession": "GSM1", "artifact_role": "SINGLE"}])
    # A present-but-structurally-unresolved UMI is a per-unit limitation, not a
    # universal BRS start-up rejection.
    assert readiness[0]["brs_ready"] == "YES"
    assert readiness[0]["molecular_umi_context_status"] == "PRESENT_UNRESOLVED"
    assert "MOLECULAR_UMI_STRUCTURE_UNRESOLVED" not in readiness[0]["reason_codes"]
    assert readiness[0]["reason_codes"] == "NONE"

    conflict = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "organism: Mus musculus", "occurrence_index": "2"},
        ],
    )
    assert conflict[0]["reference_context_status"] == "CONFLICT"
    conflict_readiness = build_sample_readiness(["GSM1"], conflict, completeness("GSM1"), [{"gsm_accession": "GSM1", "artifact_role": "SINGLE"}])
    assert conflict_readiness[0]["brs_ready"] == "NO"
    assert "ORGANISM_CONTEXT_CONFLICT" in conflict_readiness[0]["reason_codes"]


def test_umi_absence_is_distinct_from_not_reported():
    absent = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "molecular UMI: not used", "occurrence_index": "2"},
        ],
    )
    assert absent[0]["molecular_umi_status"] == "ABSENT"
    readiness = build_sample_readiness(["GSM1"], absent, completeness("GSM1"), [{"gsm_accession": "GSM1", "artifact_role": "SINGLE"}])
    assert readiness[0]["brs_ready"] == "YES"
    assert readiness[0]["molecular_umi_context_status"] == "ABSENT"

    # An analysis-only statement is not a library declaration of absence.
    dedup = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "umi: No UMI-based deduplication was performed.", "occurrence_index": "2"},
        ],
    )
    assert dedup[0]["molecular_umi_status"] == "NOT_REPORTED"


def test_declared_strand_direction_keeps_conflicts_and_ignores_synthesis_state():
    def stranded(text, field="!Sample_extract_protocol_ch1"):
        return build(
            [("GSM1", "SRX1", "SRR1", "SINGLE")],
            geo=[
                {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
                {"gsm_accession": "GSM1", "field_name": field, "value": text, "occurrence_index": "2"},
            ],
        )[0]["strandedness"]

    # double-stranded describes a synthesis state, never library direction.
    assert stranded("double-stranded cDNA was purified") == "UNKNOWN"
    assert stranded("single stranded DNA library") == "UNKNOWN"
    # An explicit non-directional declaration in an ordinary enriched protocol.
    assert stranded("Poly(A)+ mRNA was enriched from total RNA and used to generate non-directional Illumina-compatible sequencing libraries.") == "UNSTRANDED"
    # An unselected either/or workflow is not two asserted declarations.
    assert stranded("Second strand cDNA synthesis using either dUTP for directional library or dTTP for non-directional library.") == "UNKNOWN"
    # A stranded kit name opposed by an explicit unstranded declaration keeps both.
    assert stranded("TruSeq stranded mRNA kit", field="!Sample_library_prep") == "UNKNOWN"

    conflict = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1", "value": "TruSeq stranded mRNA kit", "occurrence_index": "2"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "strandedness: unstranded", "occurrence_index": "3"},
        ],
    )[0]
    assert conflict["strandedness"] == "CONFLICT"
    assert conflict["reference_context_status"] == "RESOLVED"
    assert "library_prep" in conflict["evidence_refs"] or "extract_protocol_ch1" in conflict["evidence_refs"]

    # Explicit dUTP/UDG process context keeps a stranded use without inventing
    # a forward/reverse convention.
    assert stranded("Second-strand cDNA synthesis with dUTP incorporation. Double-stranded cDNA was treated with UDG enzyme before PCR amplification.") == "UNKNOWN"
    # An explicit forward declaration is preserved as FORWARD.
    forward = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "strandedness: forward", "occurrence_index": "2"},
        ],
    )[0]
    assert forward["strandedness"] == "FORWARD"


def test_multi_srx_and_unsupported_analysis_roles():
    rows = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE"), ("GSM1", "SRX2", "SRR2", "SINGLE")],
        sra={"SRX1": facts(srr="SRR1"), "SRX2": facts(srr="SRR2", analysis_read_roles="R1;R2;R3")},
    )
    assert [(row["gsm_accession"], row["srx_accession"]) for row in rows] == [("GSM1", "SRX1"), ("GSM1", "SRX2")]
    assert rows[1]["analysis_read_structure_status"] == "UNSUPPORTED"
    readiness = build_sample_readiness(["GSM1"], rows, completeness("GSM1"), [{"gsm_accession": "GSM1", "artifact_role": "SINGLE"}])
    assert readiness[0]["brs_ready"] == "NO"
    assert "UNSUPPORTED_ANALYSIS_READ_STRUCTURE" in readiness[0]["reason_codes"]


def test_delivery_is_orthogonal_and_non_selected_is_excluded():
    rows = build([("GSM1", "SRX1", "SRR1", "SINGLE")])
    partial = build_sample_readiness(["GSM1"], rows, completeness("GSM1", "PARTIAL"), [])
    assert partial[0]["brs_ready"] == "NO"
    assert partial[0]["delivery_completeness"] == "PARTIAL"
    assert "DELIVERY_NOT_COMPLETE" in partial[0]["reason_codes"]
    assert build_sample_readiness(["GSM2"], rows, completeness("GSM2"), [])[0]["gsm_accession"] == "GSM2"
    with tempfile.TemporaryDirectory() as directory:
        path = pathlib.Path(directory) / "sample_readiness.tsv"
        write_sample_readiness(path, partial)
        with path.open(encoding="utf-8", newline="") as handle:
            saved = list(csv.DictReader(handle, delimiter="\t"))
        assert list(saved[0]) == READINESS_FIELDS
        assert saved[0]["brs_ready"] == "NO"


def test_mixed_organism_source_failure_and_barcode_categories():
    geo = [
        {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
        {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "sample index: i7", "occurrence_index": "2"},
        {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "cell barcode: CB", "occurrence_index": "3"},
        {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "adapter: context only", "occurrence_index": "4"},
    ]
    rows = build([("GSM1", "SRX1", "SRR1", "SINGLE")], geo=geo)
    assert rows[0]["sample_index_context"] == "i7"
    assert rows[0]["cell_barcode_context"] == "CB"
    assert rows[0]["adapter_context"] == "context only"
    assert rows[0]["molecular_umi_status"] == "NOT_REPORTED"

    mixed = build_library_metadata(
        "GSE1", [{"gsm_accession": "GSM1", "organism": "", "tax_id": ""}], geo_evidence=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "organism: Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "organism: Mus musculus", "occurrence_index": "2"},
        ], sra_facts_by_srx={"SRX1": facts(organism="", tax_id="")}, ena_facts_by_srx={}, identity_evidence=[],
        manifest_rows=manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
    )
    assert mixed[0]["reference_context_status"] == "MIXED_UNRESOLVED"
    assert "MIXED_ORGANISM_STRATEGY_UNRESOLVED" in mixed[0]["reason_codes"]

    failed = build_library_metadata(
        "GSE1", [{"gsm_accession": "GSM1", "organism": "", "tax_id": ""}], [],
        {}, {},
        [{"record_accession": "SRX1", "observation_kind": "TEMPORARY_UNAVAILABLE"}],
        manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
    )
    readiness = build_sample_readiness(["GSM1"], failed, completeness("GSM1"), [{"gsm_accession": "GSM1", "srx_accession": "SRX1", "artifact_role": "SINGLE"}])
    assert readiness[0]["brs_ready"] == "NO"
    assert "SOURCE_FAILURE_PREVENTS_READINESS_RESOLUTION" in readiness[0]["reason_codes"]

    sufficient = build_library_metadata(
        "GSE1", [{"gsm_accession": "GSM1", "organism": "Homo sapiens", "tax_id": "9606"}], geo,
        {"SRX1": facts()}, {},
        [{"record_accession": "SRX1", "observation_kind": "TEMPORARY_UNAVAILABLE"}],
        manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
    )
    sufficient_readiness = build_sample_readiness(["GSM1"], sufficient, completeness("GSM1"), [{"gsm_accession": "GSM1", "srx_accession": "SRX1", "artifact_role": "SINGLE"}])
    assert sufficient_readiness[0]["brs_ready"] == "YES"


def test_expected_roles_must_match_declared_structure():
    rows = build([("GSM1", "SRX1", "SRR1", "PAIRED")], sra={"SRX1": facts(layout="PAIRED")})
    readiness = build_sample_readiness(["GSM1"], rows, completeness("GSM1"), [
        {"gsm_accession": "GSM1", "srx_accession": "SRX1", "artifact_role": "SINGLE"},
    ])
    assert readiness[0]["brs_ready"] == "NO"
    assert "ANALYSIS_FASTQ_ROLE_INCOMPLETE" in readiness[0]["reason_codes"]


def test_strand_use_and_orientation_merge_by_meaning():
    # A strand-use declaration is compatible with an explicit orientation.
    compatible = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1", "value": "Strand-specific RNA-seq libraries were prepared.", "occurrence_index": "2"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "strandedness: reverse", "occurrence_index": "3"},
        ],
    )[0]
    assert compatible["strandedness"] == "REVERSE"

    # Opposing declarations in the same field are retained, not dropped by
    # whichever assertion happens to be parsed first.
    same_field = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1", "value": "TruSeq stranded mRNA kit; strandedness: unstranded", "occurrence_index": "2"},
        ],
    )[0]
    assert same_field["strandedness"] == "CONFLICT"


def test_umi_declarations_merge_by_meaning():
    # Different absence wordings agree instead of becoming a false conflict.
    assert _umi_status([("no UMI", "a"), ("not used", "b")]) == ("ABSENT", "no UMI;not used")
    # A real presence/absence opposition remains a conflict.
    status, _ = _umi_status([("no UMI", "a"), ("R1 8bp UMI", "b")])
    assert status == "CONFLICT"
    # Unknown is not a contrary assertion: an explicit absence still stands.
    assert _umi_status([("unknown", "a"), ("no UMI", "b")])[0] == "ABSENT"
    assert _umi_status([("UMI: unknown", "a"), ("no UMI", "b")])[0] == "ABSENT"
    # Unknown alone stays unreported; unknown with presence stays present.
    assert _umi_status([("UMI: unknown", "a")])[0] == "NOT_REPORTED"
    assert _umi_status([("UMI: unknown", "a"), ("R1 8bp UMI", "b")])[0] == "PRESENT_RESOLVED"

    # Producer-builder extraction path: an explicit GEO absence plus a distinct
    # unknown GEO declaration must still yield ABSENT.
    absent = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "UMI: unknown", "occurrence_index": "2"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "UMI: not used", "occurrence_index": "3"},
        ],
    )[0]
    assert absent["molecular_umi_status"] == "ABSENT"


def test_stage1_method_selection_and_umi_promotion():
    method = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1",
             "value": "Poly(A)+ mRNA was enriched from total RNA and used to generate non-directional Illumina-compatible sequencing libraries according to Novogene standard protocols.",
             "occurrence_index": "2"},
        ],
    )[0]
    # The archive enum is preserved while the scoped method and RNA selection
    # are exposed as usable producer facts.
    assert method["library_selection"] == "cDNA"
    assert "Poly(A)+ mRNA was enriched" in method["library_prep_text"]
    assert "non-directional" in method["rna_selection_context"]
    assert method["strandedness"] == "UNSTRANDED"

    umi = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1",
             "value": "Libraries contain a 10 nt UMI at the start of read 1.", "occurrence_index": "2"},
        ],
    )[0]
    # A clear non-key/value UMI statement must not disappear.
    assert umi["molecular_umi_status"] == "PRESENT_RESOLVED"
    assert "10 nt UMI" in umi["molecular_umi_context"]


def test_shared_branch_protocol_is_not_borrowed_without_applicability():
    shared = "For tissue samples, directional QuantSeq libraries were prepared. For cell-line samples, non-directional libraries were prepared."

    def evaluate(sample):
        return build_library_metadata(
            "GSE1",
            [{"gsm_accession": "GSM1", "organism": "Homo sapiens", "tax_id": "9606", **sample}],
            [{"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
             {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1", "value": shared, "occurrence_index": "2"}],
            {"SRX1": facts()}, {}, [], manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
        )[0]

    # Without a uniquely established applicable branch, the sibling declaration
    # is not borrowed and no direction is asserted.
    neutral = evaluate({"title": "RNA sample"})
    assert neutral["strandedness"] == "UNKNOWN"
    assert neutral["library_prep_text"] == ""
    # An established current branch selects only its own declaration.
    cell_line = evaluate({"title": "cell line sample"})
    assert cell_line["strandedness"] == "UNSTRANDED"


test_single_complete_and_missing_optional_facts()
test_resolved_umi_and_pe_roles()
test_unresolved_umi_does_not_block_and_organism_conflict_does()
test_umi_absence_is_distinct_from_not_reported()
test_declared_strand_direction_keeps_conflicts_and_ignores_synthesis_state()
test_strand_use_and_orientation_merge_by_meaning()
test_umi_declarations_merge_by_meaning()
test_stage1_method_selection_and_umi_promotion()
test_shared_branch_protocol_is_not_borrowed_without_applicability()
test_multi_srx_and_unsupported_analysis_roles()
test_delivery_is_orthogonal_and_non_selected_is_excluded()
test_mixed_organism_source_failure_and_barcode_categories()
test_expected_roles_must_match_declared_structure()
test_gse_projection_uses_unique_gse_entity_row_for_all_selected_gsms()
def test_umi_structure_conflicts_and_unknown_presence():
    # Presence + length but no read identification is not a resolved structure.
    assert _umi_status([("R1 8bp UMI", "a")])[0] == "PRESENT_RESOLVED"
    assert _umi_status([("8bp UMI", "a")])[0] == "PRESENT_UNRESOLVED"
    assert _umi_status([("UMIs are 8 nt long; their read and position are unknown.", "a")])[0] == "PRESENT_UNRESOLVED"
    # An unrelated sequencing read length does not resolve an unknown UMI length.
    assert _umi_status([("Libraries contain UMIs of unknown length. Read 1 was sequenced for 150 cycles.", "a")])[0] == "PRESENT_UNRESOLVED"
    # Incompatible length assertions conflict in one field as well as across rows.
    assert _umi_status([("R1 8bp UMI. R1 12bp UMI.", "a")])[0] == "CONFLICT"
    assert _umi_status([("R1 8bp UMI", "a"), ("R1 12bp UMI", "b")])[0] == "CONFLICT"
    # An explicit unknown declaration must not manufacture presence.
    assert _umi_status([("UMI: unknown", "a")])[0] == "NOT_REPORTED"
    assert _umi_status([("unknown", "a")])[0] == "NOT_REPORTED"
    # Presence-unknown and compatible partial detail do not conflict with a
    # resolved declaration across fields.
    assert _umi_status([("UMI: unknown", "a"), ("R1 8bp UMI", "b")])[0] == "PRESENT_RESOLVED"
    assert _umi_status([("R1 8bp UMI", "a"), ("8bp UMI", "b")])[0] == "PRESENT_RESOLVED"

    via_protocol = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1",
             "value": "R1 8bp UMI. R1 12bp UMI.",
             "occurrence_index": "2"},
        ],
    )[0]
    assert via_protocol["molecular_umi_status"] == "CONFLICT"


def test_scoped_source_refs_resolve_to_the_real_record():
    rows = build_library_metadata(
        "GSE1",
        [{"gsm_accession": "GSM1", "organism": "Homo sapiens", "tax_id": "9606"}],
        [],
        {"SRX1": facts(library_construction_protocol="Libraries contain a 10 nt UMI at the start of read 1.")},
        {}, [],
        manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
    )
    assert rows[0]["molecular_umi_status"] == "PRESENT_RESOLVED"
    assert "NCBI_SRA:EXPERIMENT_PACKAGE:1" in rows[0]["evidence_refs"]
    assert "metadata_evidence.tsv:GSM1:!Sample_library_construction_protocol" not in rows[0]["evidence_refs"]

    poly = build_library_metadata(
        "GSE1",
        [{"gsm_accession": "GSM1", "organism": "Homo sapiens", "tax_id": "9606"}],
        [],
        {"SRX1": facts(library_construction_protocol="Poly(A)+ mRNA was enriched from total RNA and non-directional libraries were prepared.")},
        {}, [],
        manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
    )
    assert poly[0]["strandedness"] == "UNSTRANDED"
    assert "metadata_evidence.tsv:GSM1:!Sample_" not in poly[0]["evidence_refs"]
    assert "NCBI_SRA:EXPERIMENT_PACKAGE:1" in poly[0]["evidence_refs"]

    # The same text deposited in GEO and in a linked SRA fact keeps both real
    # origins for that evidence; later deduplication must not discard the SRA one.
    mixed = build_library_metadata(
        "GSE1",
        [{"gsm_accession": "GSM1", "organism": "Homo sapiens", "tax_id": "9606"}],
        [{"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
         {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1", "value": "UMIs are present.", "occurrence_index": "4"}],
        {"SRX1": facts(extract_protocol_ch1="UMIs are present.")}, {}, [],
        manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
    )[0]
    assert "metadata_evidence.tsv:GSM1:!Sample_extract_protocol_ch1:4" in mixed["evidence_refs"]
    assert "NCBI_SRA:EXPERIMENT_PACKAGE:1" in mixed["evidence_refs"]

    # Two identical GEO occurrences likewise keep both original occurrence ids.
    duplicated = build_library_metadata(
        "GSE1",
        [{"gsm_accession": "GSM1", "organism": "Homo sapiens", "tax_id": "9606"}],
        [{"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
         {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1", "value": "UMIs are present.", "occurrence_index": "4"},
         {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1", "value": "UMIs are present.", "occurrence_index": "9"}],
        {"SRX1": facts()}, {}, [],
        manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
    )[0]
    assert "metadata_evidence.tsv:GSM1:!Sample_extract_protocol_ch1:4" in duplicated["evidence_refs"]
    assert "metadata_evidence.tsv:GSM1:!Sample_extract_protocol_ch1:9" in duplicated["evidence_refs"]


test_umi_structure_conflicts_and_unknown_presence()
test_scoped_source_refs_resolve_to_the_real_record()
print("PASS: v0.4 producer metadata and readiness contract")
