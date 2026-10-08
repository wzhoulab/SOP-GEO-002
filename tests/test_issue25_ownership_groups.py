"""Ownership groups must stay bounded to evidence-qualified member relationships.

The first corrective pass registered several verified defect groups by GSE name
alone.  Mixed-library GSEs (for example GSE28866, GSE296858 and GSE207643)
contain conventional, special-assay and long-read siblings, so a GSE name is not
member-level evidence.  These regressions pin the row-level predicates for the
mixed-library counterexamples and verify the committed ownership table against
the frozen comparison records.
"""
import csv
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('owners', ROOT / 'validation/classify_discrepancy_owners.py')
OWNERS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OWNERS)
V = ROOT / 'validation'


def row(gse, gsm='GSM0', srx='SRX0', ref='NON_TARGET', prod='NON_TARGET', reason='', disposition=''):
    return {
        'gse_accession': gse, 'gsm_accession': gsm, 'srx_accession': srx,
        'reference_target_state': ref, 'product_target_state': prod,
        'reference_reason': reason, 'product_disposition': disposition,
        'product_raw_archive_sha256': 'archive', 'reference_input_sha256': 'input',
        'assessment_basis': 'FINAL_SRX_ASSESSMENT', 'discrepancies': 'TASK_AXIS',
    }


def table(name):
    with (V / name).open(newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle, delimiter='\t'))


class MixedLibraryGroupBounds(unittest.TestCase):
    def test_end_tag_group_requires_end_tag_reference(self):
        # Conventional sibling inside GSE28866 must not inherit the 3SEQ defect.
        conventional = row('GSE28866', ref='TARGET', prod='TARGET', reason='SOURCE_MEMBER_THREE_POSITIVE_AXES',
                           disposition='target_bulk_rnaseq')
        self.assertIsNone(OWNERS.group_owner(conventional))
        end_tag = row('GSE28866', ref='NON_TARGET', prod='TARGET', reason='END_TAG_RNA',
                      disposition='target_bulk_rnaseq')
        self.assertEqual(OWNERS.group_owner(end_tag)[1], 'END_TAG_LIBRARY_RECOGNITION')

    def test_ribosome_group_excludes_long_read_sibling(self):
        long_read = row('GSE296858', ref='NON_TARGET', prod='NON_TARGET',
                        reason='CONVENTIONAL_TRANSCRIPTOME', disposition='long_read_outside_scope')
        self.assertIsNone(OWNERS.group_owner(long_read))
        ribolace = row('GSE296858', ref='NON_TARGET', prod='TARGET', reason='RIBOSOME_RNA',
                       disposition='target_bulk_rnaseq')
        self.assertEqual(OWNERS.group_owner(ribolace)[1], 'RIBOSOME_PROFILING_RECOGNITION')

    def test_m5c_group_is_member_qualified(self):
        par_clip = row('GSE207643', gsm='GSM6304265', srx='SRX16058058', ref='NON_TARGET',
                       prod='NON_TARGET', reason='AFFINITY_CAPTURE_RNA',
                       disposition='protein_rna_crosslink_capture')
        self.assertIsNone(OWNERS.group_owner(par_clip))
        m5c = row('GSE207643', gsm='GSM7709760', srx='SRX21361963', ref='NON_TARGET', prod='TARGET',
                  reason='AFFINITY_CAPTURE_RNA', disposition='target_bulk_rnaseq')
        self.assertEqual(OWNERS.group_owner(m5c)[1], 'M5C_IMMUNOPRECIPITATION_RECOGNITION')
        bisulfite = row('GSE207643', gsm='GSM7709752', srx='SRX21361066', ref='NON_TARGET', prod='TARGET',
                        reason='CHEMICAL_ENZYMATIC_RNA', disposition='target_bulk_rnaseq')
        owner, group, _ = OWNERS.group_owner(bisulfite)
        self.assertEqual((owner, group), ('PRODUCT_IMPLEMENTATION_DEFECT', 'SPECIAL_ASSAY_NOT_RECOGNIZED'))

    def test_sibling_leak_requires_product_over_exclusion(self):
        same_state = row('GSE292272', ref='NON_TARGET', prod='NON_TARGET',
                         reason='CHEMICAL_ENZYMATIC_RNA', disposition='nascent_rna')
        self.assertIsNone(OWNERS.group_owner(same_state))
        abstention = row('GSE275299', ref='TARGET', prod='UNRESOLVED',
                        reason='SOURCE_MEMBER_THREE_POSITIVE_AXES', disposition='evidence_insufficient')
        self.assertIsNone(OWNERS.group_owner(abstention))
        leak = row('GSE249616', ref='TARGET', prod='NON_TARGET',
                   reason='SOURCE_MEMBER_THREE_POSITIVE_AXES', disposition='small_rna')
        self.assertEqual(OWNERS.group_owner(leak)[1], 'SIBLING_ASSAY_TASK_LEAK')

    def test_reference_gap_groups_are_explicit(self):
        glor = row('GSE296342', ref='TARGET', prod='NON_TARGET',
                   reason='SOURCE_MEMBER_THREE_POSITIVE_AXES', disposition='rna_modification_chemical')
        owner, group, _ = OWNERS.group_owner(glor)
        self.assertEqual((owner, group), ('REFERENCE_ORACLE_ERROR', 'REFERENCE_MISSED_GLORI_CHEMISTRY'))
        single_cell = row('GSE181437', ref='TARGET', prod='NON_TARGET',
                          reason='SOURCE_MEMBER_THREE_POSITIVE_AXES', disposition='cell_resolved')
        self.assertEqual(OWNERS.group_owner(single_cell)[1], 'REFERENCE_MISSED_SINGLE_CELL_LIBRARY')
        tlseq = row('GSE275299', ref='TARGET', prod='NON_TARGET',
                    reason='SOURCE_MEMBER_THREE_POSITIVE_AXES', disposition='protein_rna_crosslink_capture')
        self.assertEqual(OWNERS.group_owner(tlseq)[1], 'REFERENCE_MISSED_NASCENT_TLSEQ')

    def test_missed_special_requires_product_target(self):
        same_state = row('GSE211057', ref='NON_TARGET', prod='NON_TARGET',
                         reason='AFFINITY_CAPTURE_RNA', disposition='long_read_outside_scope')
        self.assertIsNone(OWNERS.group_owner(same_state))
        admitted = row('GSE211057', ref='NON_TARGET', prod='TARGET',
                       reason='AFFINITY_CAPTURE_RNA', disposition='target_bulk_rnaseq')
        self.assertEqual(OWNERS.group_owner(admitted)[1], 'SPECIAL_ASSAY_NOT_RECOGNIZED')


class CommittedOwnershipReconciles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.comparison = {tuple(r[k] for k in ('gse_accession', 'gsm_accession', 'srx_accession')): r
                          for r in table('scientific_comparison.tsv')}
        cls.owners = {tuple(r[k] for k in ('gse_accession', 'gsm_accession', 'srx_accession')): r
                      for r in table('discrepancy_owners.tsv')}

    def test_ownership_covers_every_material_discrepancy(self):
        material = {k for k, r in self.comparison.items() if r['discrepancies']}
        self.assertEqual(set(self.owners), material)
        self.assertFalse(any(r['owner_classification'] == 'PENDING' for r in self.comparison.values()))

    def test_group_labels_satisfy_member_conditions(self):
        for key, owner in self.owners.items():
            comparison = self.comparison[key]
            group = owner['owner_rationale'].split(';')[0].replace('group=', '')
            with self.subTest(key=key, group=group):
                if group == 'END_TAG_LIBRARY_RECOGNITION':
                    self.assertEqual(comparison['reference_reason'], 'END_TAG_RNA')
                    self.assertEqual(comparison['product_target_state'], 'TARGET')
                elif group == 'RIBOSOME_PROFILING_RECOGNITION':
                    self.assertEqual(comparison['reference_reason'], 'RIBOSOME_RNA')
                    self.assertEqual(comparison['product_target_state'], 'TARGET')
                elif group == 'M5C_IMMUNOPRECIPITATION_RECOGNITION':
                    self.assertIn(key, OWNERS.M5C_MEMBERS)
                elif group == 'SIBLING_ASSAY_TASK_LEAK':
                    self.assertIn(comparison['gse_accession'], OWNERS.UNFIXED_SIBLING_TASK_LEAK_GSE)
                    self.assertEqual(comparison['reference_target_state'], 'TARGET')
                    self.assertEqual(comparison['product_target_state'], 'NON_TARGET')
                elif group == 'SPECIAL_ASSAY_NOT_RECOGNIZED':
                    self.assertEqual(comparison['reference_target_state'], 'NON_TARGET')
                    self.assertEqual(comparison['product_target_state'], 'TARGET')
                elif group == 'TECHNOLOGY_CONFLICT_SIBLING_BRANCH':
                    self.assertIn(comparison['gse_accession'], OWNERS.UNFIXED_TECH_CONFLICT_GSE)
                    self.assertEqual(comparison['product_disposition'], 'scientific_conflict')
                elif group in ('REFERENCE_MISSED_GLORI_CHEMISTRY', 'REFERENCE_MISSED_SINGLE_CELL_LIBRARY',
                               'REFERENCE_MISSED_NASCENT_TLSEQ'):
                    self.assertEqual(owner['owner_classification'], 'REFERENCE_ORACLE_ERROR')
                    self.assertEqual(comparison['reference_target_state'], 'TARGET')
                elif group == 'OBSERVATION_CONFLICT_SIBLING_BRANCH':
                    self.assertIn(comparison['gse_accession'], OWNERS.CANDIDATE_CORRECTED_CONFLICT_GSE)
                    self.assertEqual(comparison['product_disposition'], 'scientific_conflict')


if __name__ == '__main__':
    unittest.main()
