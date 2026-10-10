"""Regression checks for Stage B's independent scientific reference adjudication."""
import importlib.util
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name, relative_path):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BUILDER = load("stage_b_builder", "validation/stage_b_reference/build_reference.py")
VERIFIER = load("stage_b_independent_verifier", "validation/stage_b_reference/verify_reference.py")


def record(system, field, value):
    return {
        "source_system": system,
        "source_scope": "GSM/SRX",
        "source_record_id": f"{system}:{field}:{value[:16]}",
        "source_field": field,
        "source_line_or_row": "1",
        "source_sha256": "a" * 64,
        "source_path": "fixture",
        "value": value,
    }


def transcriptome_state(title, molecule, strategy, experiment_title, experiment_strategy, protocol):
    gsm_rows = [
        {"field": "Sample_title", "value": title},
        {"field": "Sample_molecule_ch1", "value": molecule},
        {"field": "Sample_library_strategy", "value": strategy},
    ]
    geo_direct = [record("GEO_SAMPLE", row["field"], row["value"]) for row in gsm_rows]
    sra_direct = [record("SRA_EXPERIMENT_XML", "experiment_title", experiment_title),
                  record("SRA_EXPERIMENT_XML", "library_strategy", experiment_strategy)]
    ena_protocol = record("ENA_READ_RUN", "library_construction_protocol", protocol)
    scoped_ena = BUILDER.scope_protocol_records(gsm_rows, [ena_protocol], sra_direct,
                                                "transcriptome", 1, "SRX1")
    state, cues = BUILDER.decide_transcriptome(geo_direct + sra_direct + scoped_ena)
    return state, scoped_ena, cues


class StageBReferenceScienceRules(unittest.TestCase):
    def test_mrna_sibling_is_scoped_away_from_ribosome_footprint_methods(self):
        state, scoped, _ = transcriptome_state(
            "EV4 mRNA-Seq puf3D replicate 1", "polyA RNA", "RNA-Seq",
            "GSM: EV4 mRNA-Seq puf3D replicate 1; RNA-Seq", "RNA-Seq",
            "Total RNA was isolated then polyA RNA purified from total RNA. "
            "Ribosome protected mRNA was isolated and Ribo-seq libraries were prepared. "
            "Libraries for mRNA abundance examination were prepared with NEBNext Ultra II DNA Library Prep Kit.")
        self.assertEqual(state, "TARGET")
        protocol_clauses = [row["value"] for row in scoped if row["source_field"] == "library_construction_protocol"]
        self.assertFalse(any("Ribo-seq" in clause or "Ribosome protected" in clause for clause in protocol_clauses))
        self.assertTrue(any("polyA RNA" in clause for clause in protocol_clauses))

    def test_exact_ribosome_branch_remains_non_target(self):
        state, scoped, cues = transcriptome_state(
            "RIBO-504", "polyA RNA", "OTHER", "GSM8005862: RIBO-504; OTHER", "OTHER",
            "RNA-seq libraries were prepared in parallel from the same lysate used to prepare RIBO-seq libraries. "
            "RIBO-seq and RNA-seq libraries were pooled and sequenced.")
        self.assertEqual(state, "NON_TARGET")
        self.assertTrue(any(cue["rule_code"] == "TASK_RIBOSOME" for cue in cues))
        self.assertFalse(any("RNA-seq libraries were prepared" in row["value"] for row in scoped))

    def test_named_rna_sibling_can_use_exact_poly_a_member_evidence(self):
        state, scoped, _ = transcriptome_state(
            "RNA-505", "polyA RNA", "OTHER", "GSM8005876: RNA-505; OTHER", "OTHER",
            "RNA-seq libraries were prepared in parallel from the same lysate used to prepare RIBO-seq libraries. "
            "RIBO-seq and RNA-seq libraries were pooled and sequenced.")
        self.assertEqual(state, "TARGET")
        self.assertTrue(any("RNA-seq libraries were prepared" in row["value"] for row in scoped))
        self.assertFalse(any("RIBO-seq libraries" in row["value"] for row in scoped))

    def test_scoped_trap_affinity_is_a_special_assay_exclusion(self):
        state, _, cues = transcriptome_state(
            "Mt_TRAP_S3_R", "total RNA", "RNA-Seq", "GSM: Mt_TRAP_S3_R; RNA-Seq", "RNA-Seq",
            "TRAP was performed using anti-FLAG beads to isolate polysomes. "
            "Polyadenylated TRAP RNA libraries were prepared using random primers.")
        self.assertEqual(state, "NON_TARGET")
        self.assertTrue(any(cue["rule_code"] == "TASK_TRAP_AFFINITY" for cue in cues))

    def test_extraction_kit_and_downstream_circrna_analysis_are_not_special_assays(self):
        state, _, cues = transcriptome_state(
            "Facial nerve tissue ctrl", "total RNA", "RNA-Seq", "GSM: Facial nerve tissue ctrl; RNA-Seq", "RNA-Seq",
            "Total RNA was extracted using mirVana miRNA Isolation Kit. "
            "Libraries were made using TruSeq Stranded mRNA LT Sample Prep Kit.")
        self.assertEqual(state, "TARGET")
        self.assertFalse(any(cue["rule_code"] == "TASK_SMALL_RNA" for cue in cues))

        state, _, cues = transcriptome_state(
            "Thrombus control", "total RNA", "RNA-Seq", "GSM: Thrombus control; RNA-Seq", "RNA-Seq",
            "Use GenSeq rRNA Removal Kit to remove ribosomal RNA from samples; then prepare low input RNA libraries. "
            "Cloud Sequencing Bio used different methods to respectively analyze circRNA, LncRNA and mRNA.")
        self.assertEqual(state, "TARGET")
        self.assertFalse(any(cue["rule_code"] == "TASK_CIRCULAR" for cue in cues))

    def test_kit_without_broad_library_proof_stays_unresolved(self):
        state, _, _ = transcriptome_state(
            "Np", "total RNA", "RNA-Seq", "GSM: Np; RNA-Seq", "RNA-Seq",
            "Total RNA was extracted using PAXgene Blood miRNA Kit. "
            "Libraries were made using VAHTS Universal V6 RNA-seq Library Prep Kit.")
        self.assertEqual(state, "UNRESOLVED")

    def test_sc_atac_does_not_borrow_a_shared_rna_extraction_method(self):
        gsm_rows = [
            {"field": "Sample_title", "value": "MCF-7 - scATAC-seq - KO - Rep1"},
            {"field": "Sample_library_strategy", "value": "ATAC-seq"},
            {"field": "Sample_molecule_ch1", "value": "genomic DNA"},
            {"field": "Sample_characteristics_ch1", "value": "cell line: MCF-7"},
        ]
        protocol = record("GEO_SAMPLE", "Sample_extract_protocol_ch1",
                          "Approximately 500,000 viable cells were used for RNA extraction with RNeasy. "
                          "Approximately 100,000 cells were subjected to single cell partitioning into gel beads in emulsion and barcoding following 10X protocols.")
        scoped = BUILDER.scope_protocol_records(gsm_rows, [protocol], [], "observation", 1, "SRX1")
        direct = [record("GEO_SAMPLE", row["field"], row["value"]) for row in gsm_rows]
        state, _ = BUILDER.decide_observation(direct + scoped)
        self.assertEqual(state, "NON_TARGET")
        self.assertTrue(all(BUILDER.CELL_RESOLVED.search(row["value"]) for row in scoped))

    def test_named_xenograft_cell_population_with_rna_extraction_supports_bulk(self):
        records = [record("GEO_SAMPLE", "Sample_source_name_ch1", "ALL xenograft cells"),
                   record("GEO_SAMPLE", "Sample_extract_protocol_ch1", "RNA was harvested using Trizol reagent.")]
        state, _ = BUILDER.decide_observation(records)
        self.assertEqual(state, "TARGET")

    def test_independent_verifier_uses_independent_branch_and_assay_checks(self):
        rna_gsm = [{"field": "Sample_title", "value": "RNA-505"},
                   {"field": "Sample_molecule_ch1", "value": "polyA RNA"},
                   {"field": "Sample_library_strategy", "value": "OTHER"}]
        rna_sra = [{"field": "experiment_title", "value": "GSM8005876: RNA-505; OTHER"},
                   {"field": "library_strategy", "value": "OTHER"}]
        special, broad = VERIFIER.audit_direct_branch_alignment(rna_gsm, rna_sra)
        self.assertTrue(broad)
        self.assertFalse(special)

        ribo_gsm = [{"field": "Sample_title", "value": "RIBO-504"},
                    {"field": "Sample_molecule_ch1", "value": "polyA RNA"},
                    {"field": "Sample_library_strategy", "value": "OTHER"}]
        ribo_sra = [{"field": "experiment_title", "value": "GSM8005862: RIBO-504; OTHER"},
                    {"field": "library_strategy", "value": "OTHER"}]
        special, _ = VERIFIER.audit_direct_branch_alignment(ribo_gsm, ribo_sra)
        self.assertIn("RIBOSOME", special)

        self.assertFalse(VERIFIER.audit_hit(VERIFIER.AUDIT_SPECIAL,
                                           "Total RNA was extracted using PAXgene Blood miRNA Kit."))
        self.assertFalse(VERIFIER.audit_hit(VERIFIER.AUDIT_SPECIAL,
                                           "Cloud Sequencing Bio used different methods to analyze circRNA and mRNA."))
        self.assertTrue(VERIFIER.audit_hit(VERIFIER.AUDIT_SPECIAL,
                                          "TCP-seq libraries were constructed from selected ribosomal footprints."))

    def test_independent_verifier_scopes_shared_protocol_to_explicit_sc_atac_branch(self):
        direct = [{"field": "Sample_title", "value": "MCF-7 scATAC-seq"},
                  {"field": "Sample_library_strategy", "value": "ATAC-seq"},
                  {"field": "Sample_molecule_ch1", "value": "genomic DNA"}]
        protocol = [{"field": "Sample_extract_protocol_ch1", "value":
                     "Approximately 500,000 cells were used for RNA extraction with RNeasy. "
                     "Approximately 100,000 cells were subjected to single cell partitioning into gel beads in emulsion and barcoding following 10X protocols."}]
        scoped = VERIFIER.audit_scope_protocol(direct, protocol, [], [], "observation", 1)
        self.assertTrue(scoped)
        self.assertTrue(all(VERIFIER.AUDIT_CELL.search(row["value"]) for row in scoped))

    def test_unique_srx_cell_metadata_scopes_away_bulk_protocol_siblings(self):
        direct = [{"field": "Sample_description", "value": "single-cell RNA-seq"},
                  {"field": "Sample_library_source", "value": "transcriptomic single cell"},
                  {"field": "Sample_library_strategy", "value": "RNA-Seq"}]
        sra_direct = [{"field": "experiment_title", "value": "GSM123: single-cell RNA-seq"},
                      {"field": "library_source", "value": "transcriptomic single cell"},
                      {"field": "library_strategy", "value": "RNA-Seq"}]
        protocol = [{"field": "Sample_extract_protocol_ch1", "value":
                     "For the single-cell RNA-seq data, samples were loaded into the 10X Chromium controller. "
                     "For the bulk RNA-seq data, polyA enrichment was performed.", "source": "GEO"},
                    {"field": "library_construction_protocol", "value":
                     "Single-cell libraries were prepared using Chromium Single Cell 3-prime reagents.", "source": "SRA"}]

        unique_srx = VERIFIER.audit_scope_protocol(direct, protocol, sra_direct, sra_direct,
                                                   "observation", linked_count=1)
        self.assertTrue(unique_srx)
        self.assertTrue(any(VERIFIER.AUDIT_CELL.search(row["value"]) for row in unique_srx))
        self.assertFalse(any("bulk" in row["value"] or "polyA enrichment" in row["value"]
                             for row in unique_srx))

        sibling_srx = VERIFIER.audit_scope_protocol(direct, protocol, sra_direct, sra_direct,
                                                    "observation", linked_count=2)
        self.assertTrue(any("For the bulk" in row["value"] for row in sibling_srx))
        self.assertTrue(any("polyA enrichment" in row["value"] for row in sibling_srx))


if __name__ == "__main__":
    unittest.main()
