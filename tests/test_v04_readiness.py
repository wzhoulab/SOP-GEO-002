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
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "molecular UMI: R1 start 8bp", "occurrence_index": "2"},
        ],
        sra={"SRX1": facts(layout="PAIRED")},
    )
    assert rows[0]["analysis_read_roles"] == "R1;R2"
    assert rows[0]["molecular_umi_status"] == "PRESENT_RESOLVED"
    assert rows[0]["molecular_umi_structure"] == "representation=INLINE;read=R1;position=start;length=8"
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
    assert _umi_status([("no UMI", "a"), ("not used", "b")]) == ("ABSENT", "no UMI;not used", "")
    # A real presence/absence opposition remains a conflict.
    status, _, structure = _umi_status([("no UMI", "a"), ("R1 8bp UMI", "b")])
    assert status == "CONFLICT"
    assert structure == ""
    # Unknown is not a contrary assertion: an explicit absence still stands.
    assert _umi_status([("unknown", "a"), ("no UMI", "b")])[0] == "ABSENT"
    assert _umi_status([("UMI: unknown", "a"), ("no UMI", "b")])[0] == "ABSENT"
    # Unknown alone stays unreported; unknown with presence stays present.
    assert _umi_status([("UMI: unknown", "a")])[0] == "NOT_REPORTED"
    # A length without a boundary stays unresolved under the v1.6.0 contract.
    assert _umi_status([("UMI: unknown", "a"), ("R1 8bp UMI", "b")])[0] == "PRESENT_UNRESOLVED"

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
    assert _umi_status([("R1 start 8bp UMI", "a")])[0] == "PRESENT_RESOLVED"
    assert _umi_status([("UMI: R1 8 bp", "a")])[0] == "PRESENT_UNRESOLVED"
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
    # Presence-unknown and compatible partial detail do not conflict, but the
    # v1.6.0 contract still requires a boundary before the structure resolves.
    assert _umi_status([("UMI: unknown", "a"), ("R1 start 8bp UMI", "b")])[0] == "PRESENT_RESOLVED"
    assert _umi_status([("R1 8bp UMI", "a"), ("8bp UMI", "b")])[0] == "PRESENT_UNRESOLVED"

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


def test_v160_umi_component_contract():
    """G3/G4: bounded component grammar and composition-aware conflicts."""
    # A single inline component requires read + boundary + length.
    assert _umi_status([("R1 start 8bp UMI", "a")]) == (
        "PRESENT_RESOLVED", "R1 start 8bp UMI",
        "representation=INLINE;read=R1;position=start;length=8")
    assert _umi_status([("UMI: R1 8 bp", "a")]) == ("PRESENT_UNRESOLVED", "UMI: R1 8 bp", "")
    # Simultaneous components are composition, not conflict.
    dual = _umi_status([("R1 start 8bp UMI", "a"), ("R2 start 8bp UMI", "b")])
    assert dual[0] == "PRESENT_RESOLVED"
    assert dual[2] == ("representation=INLINE;read=R1;position=start;length=8|"
                       "representation=INLINE;read=R2;position=start;length=8")
    assert _umi_status([("R1 start 8bp UMI", "a"), ("R2 start 10bp UMI", "b")])[0] == "PRESENT_RESOLVED"
    assert _umi_status([("R1 start 8bp UMI", "a"), ("R1 start 12bp UMI", "b")])[0] == "CONFLICT"
    # Either/or alternatives never become two components or a conflict.
    assert _umi_status([("UMI in R1 or R2", "a")]) == ("PRESENT_UNRESOLVED", "UMI in R1 or R2", "")
    # Read-name representation requires a stated name location and length.
    assert _umi_status([("The UMI is the first 8 bases of the deposited FASTQ read name.", "a")]) == (
        "PRESENT_RESOLVED", "The UMI is the first 8 bases of the deposited FASTQ read name.",
        "representation=READ_NAME;position=start;length=8")
    assert _umi_status([("UMIs are contained in the FASTQ read name.", "a")])[0] == "PRESENT_UNRESOLVED"
    # An index-read design alone does not resolve the delivered representation.
    assert _umi_status([("UMI is located in the i7 index read.", "a")])[0] == "PRESENT_UNRESOLVED"
    assert _umi_status([("The i7 index UMI was moved into the deposited FASTQ read name as the first 8 bases.", "a")]) == (
        "PRESENT_RESOLVED", "The i7 index UMI was moved into the deposited FASTQ read name as the first 8 bases.",
        "representation=READ_NAME;position=start;length=8")
    # An explicit 5' boundary is usable; it must never be read as the read end.
    assert _umi_status([("A 4 bp UMI is located at the 5' end of read 1.", "a")])[2] == (
        "representation=INLINE;read=R1;position=start;length=4")
    # A shared structure naming both reads yields two components.
    assert _umi_status([("UMIs consist of the first 8 bp of R1 and the first 8 bp of R2.", "a")])[2] == (
        "representation=INLINE;read=R1;position=start;length=8|"
        "representation=INLINE;read=R2;position=start;length=8")
    # The structure field is written only for resolved declarations.
    unresolved = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "UMI: R1 8 bp", "occurrence_index": "2"},
        ],
    )[0]
    assert unresolved["molecular_umi_status"] == "PRESENT_UNRESOLVED"
    assert unresolved["molecular_umi_structure"] == ""
    # Sample indexes cannot be promoted to UMI components without UMI wording.
    index_only = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "sample index: AACGTGAT", "occurrence_index": "2"},
        ],
    )[0]
    assert index_only["molecular_umi_status"] == "NOT_REPORTED"
    assert index_only["molecular_umi_structure"] == ""
    assert index_only["sample_index_context"] == "AACGTGAT"


def test_v160_strand_direction_phrase_classes():
    """G2: only explicit read-to-transcript declarations assign orientation."""
    def stranded(text):
        return build(
            [("GSM1", "SRX1", "SRR1", "SINGLE")],
            geo=[
                {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
                {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1", "value": text, "occurrence_index": "2"},
            ],
        )[0]["strandedness"]

    assert stranded("Read 1 is antisense to the original RNA.") == "REVERSE"
    assert stranded("Read 1 is sense to the transcript.") == "FORWARD"
    assert stranded("The first read is derived from the antisense strand of the original RNA.") == "REVERSE"
    assert stranded("R1 corresponds to the antisense strand of the transcript.") == "REVERSE"
    # Frozen conservative counterexamples remain orientation-unknown.
    assert stranded("FR") == "UNKNOWN"
    assert stranded("RF") == "UNKNOWN"
    assert stranded("Read 2 is sense to the transcript.") == "UNKNOWN"
    assert stranded("Reads are antisense to the original RNA.") == "UNKNOWN"
    assert stranded("Read 1 is antisense.") == "UNKNOWN"
    assert stranded("Read 1 is derived from the antisense strand.") == "UNKNOWN"
    assert stranded("The library is reverse-stranded.") == "UNKNOWN"
    assert stranded("Read 1 is sense to the transcript. Read 1 is antisense to the original RNA.") == "CONFLICT"
    # An explicit direction stays compatible with a strand-use declaration.
    combined = build(
        [("GSM1", "SRX1", "SRR1", "SINGLE")],
        geo=[
            {"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
            {"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1",
             "value": "Strand-specific libraries were prepared. Read 1 is antisense to the original RNA.",
             "occurrence_index": "2"},
        ],
    )[0]
    assert combined["strandedness"] == "REVERSE"


def test_v160_sra_ena_adapter_and_sample_index_propagation():
    """G1: precisely linked SRA/ENA facts reach the existing contexts."""
    rows = build_library_metadata(
        "GSE1",
        [{"gsm_accession": "GSM1", "organism": "Homo sapiens", "tax_id": "9606"}],
        [{"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
         {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "adapter: context only", "occurrence_index": "2"}],
        {"SRX1": facts(adapter="AGATCGGAAGAGC", sample_index="i7: AACGTGAT")},
        {}, [],
        manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
    )
    assert rows[0]["adapter_context"] == "AGATCGGAAGAGC;context only"
    assert rows[0]["sample_index_context"] == "i7: AACGTGAT"
    assert "NCBI_SRA:EXPERIMENT_PACKAGE:1" in rows[0]["evidence_refs"]
    # Identical GEO and SRA wording keeps every real origin.
    mixed = build_library_metadata(
        "GSE1",
        [{"gsm_accession": "GSM1", "organism": "Homo sapiens", "tax_id": "9606"}],
        [{"gsm_accession": "GSM1", "field_name": "!Sample_organism_ch1", "value": "Homo sapiens", "occurrence_index": "1"},
         {"gsm_accession": "GSM1", "field_name": "!Sample_characteristics_ch1", "value": "adapter: AGATCGGAAGAGC", "occurrence_index": "2"}],
        {"SRX1": facts(adapter="AGATCGGAAGAGC")},
        {}, [],
        manifest([("GSM1", "SRX1", "SRR1", "SINGLE")]),
    )[0]
    assert mixed["adapter_context"] == "AGATCGGAAGAGC"
    assert "metadata_evidence.tsv:GSM1:!Sample_characteristics_ch1:2" in mixed["evidence_refs"]
    assert "NCBI_SRA:EXPERIMENT_PACKAGE:1" in mixed["evidence_refs"]


test_v160_umi_component_contract()
test_v160_strand_direction_phrase_classes()
test_v160_sra_ena_adapter_and_sample_index_propagation()


def corrective_metadata(text):
    """Use the real producer builder, retaining the deposited text and origin."""
    return build(
        [("GSM1", "SRX1", "SRR1", "PAIRED")],
        geo=[{"gsm_accession": "GSM1", "field_name": "!Sample_extract_protocol_ch1",
              "value": text, "occurrence_index": "7"}],
        sra={"SRX1": facts(layout="PAIRED")},
    )[0]


def test_v160_corrective_umi_production_binding():
    cases = [
        ("The first read contains an 8 bp UMI.", "PRESENT_UNRESOLVED", ""),
        ("The first read contains an 8 bp UMI at the end.", "PRESENT_RESOLVED",
         "representation=INLINE;read=R1;position=end;length=8"),
        ("UMIs consist of the first 8 bp of R1 and the last 8 bp of R2.", "PRESENT_RESOLVED",
         "representation=INLINE;read=R1;position=start;length=8|representation=INLINE;read=R2;position=end;length=8"),
        ("UMIs consist of the first 8 bp of R1 and the first 10 bp of R2.", "PRESENT_RESOLVED",
         "representation=INLINE;read=R1;position=start;length=8|representation=INLINE;read=R2;position=start;length=10"),
        ("During our analysis, the 8 bp UMI was appended to the end of the read name.", "PRESENT_UNRESOLVED", ""),
        ("The 8 bp UMI was not appended to the end of the deposited FASTQ read name.", "PRESENT_UNRESOLVED", ""),
        ("The deposited FASTQ read name contains the UMI as the first 8 bases.", "PRESENT_RESOLVED",
         "representation=READ_NAME;position=start;length=8"),
        ("UMI: R1 start 0 bp", "PRESENT_UNRESOLVED", ""),
        ("The first 8 characters of the deposited FASTQ read name contain the UMI.", "PRESENT_RESOLVED",
         "representation=READ_NAME;position=start;length=8"),
    ]
    for text, status, structure in cases:
        row = corrective_metadata(text)
        assert row["molecular_umi_status"] == status, (text, row)
        assert row["molecular_umi_structure"] == structure, (text, row)
        assert text in row["molecular_umi_context"]
        assert "metadata_evidence.tsv:GSM1:!Sample_extract_protocol_ch1:7" in row["evidence_refs"]


def test_v160_corrective_strand_production_binding():
    for text in [
        "Read 1 is not antisense to the original RNA.",
        "Read 1 is sequenced first and read 2 is antisense to the original RNA.",
        "Read 1 is either sense or antisense to the original RNA.",
        "Read 1 may be sense to the transcript.",
        "If read 1 is sense to the transcript, a different counting mode is used.",
    ]:
        assert corrective_metadata(text)["strandedness"] == "UNKNOWN", text
    for text, expected in [
        ("Read 1 is antisense to the original RNA.", "REVERSE"),
        ("Read 1 is sense to the transcript.", "FORWARD"),
        ("Read 1 is sense to the transcript. Read 1 is antisense to the original RNA.", "CONFLICT"),
        ("Read 1 is not sense to the transcript and read 1 is antisense to the original RNA.", "REVERSE"),
    ]:
        row = corrective_metadata(text)
        assert row["strandedness"] == expected, (text, row)
        assert "metadata_evidence.tsv:GSM1:!Sample_extract_protocol_ch1:7" in row["evidence_refs"]


def test_v160_corrective_umi_conservative_and_preserved_cases():
    for text in [
        "The UMI is the first 8 bases of the FASTQ read name.",
        "The i7 index UMI was moved into the read name as the first 8 bases.",
        "If submitted FASTQ read names contain the first 8 bases of the UMI, extract them.",
        "The deposited FASTQ read name may contain the UMI as the first 8 bases.",
        "The deposited FASTQ read name contains either the first 8 bases of the UMI or a sample index.",
        "During our analysis, the UMI was appended to the end of the deposited FASTQ read name as 8 bases.",
        "The first read contains an 8 characters UMI at the end.",
        "UMI: R1 start -8 bp",
        "UMI: R1 start 0.8 bp",
        "A 4 bp UMI is located at the 5' end and 3' end of read 1.",
        "UMIs consist of the first 8 bp of R1 and an unspecified region of R2.",
        "The first read and R2 contain an 8 bp UMI at the end.",
        "UMI in R1 or R2",
        "UMI is located in the i7 index read.",
        "UMI: R1 16 bp barcode then 10 bp UMI",
    ]:
        row = corrective_metadata(text)
        assert row["molecular_umi_status"] == "PRESENT_UNRESOLVED", (text, row)
        assert row["molecular_umi_structure"] == "", (text, row)
    for text, structure in [
        ("R1 start 8bp UMI", "representation=INLINE;read=R1;position=start;length=8"),
        ("R1 start 8bp UMI and R2 start 10bp UMI",
         "representation=INLINE;read=R1;position=start;length=8|representation=INLINE;read=R2;position=start;length=10"),
        ("UMI: R1 and R2 start 8 bp",
         "representation=INLINE;read=R1;position=start;length=8|representation=INLINE;read=R2;position=start;length=8"),
        ("A 4 bp UMI is located at the 5' end of read 1.", "representation=INLINE;read=R1;position=start;length=4"),
        ("A 4 bp UMI is located at the 3' end of read 1.", "representation=INLINE;read=R1;position=end;length=4"),
        ("The delivered FASTQ read name contains the UMI as the last 8 bases.",
         "representation=READ_NAME;position=end;length=8"),
        ("The first 8 characters of the submitted FASTQ read name contain the UMI.",
         "representation=READ_NAME;position=start;length=8"),
    ]:
        row = corrective_metadata(text)
        assert row["molecular_umi_status"] == "PRESENT_RESOLVED", (text, row)
        assert row["molecular_umi_structure"] == structure, (text, row)
    assert corrective_metadata("R1 start 8bp UMI and R1 start 12bp UMI")["molecular_umi_status"] == "CONFLICT"


test_v160_corrective_umi_production_binding()
test_v160_corrective_strand_production_binding()
test_v160_corrective_umi_conservative_and_preserved_cases()
print("PASS: v0.4 producer metadata and readiness contract")
