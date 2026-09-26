"""Stage D historical comparison must preserve exact member-set differences."""

import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'compile_cohort_evidence', ROOT / 'validation/stage_d/compile_cohort_evidence.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class HistoricalMemberSetComparison(unittest.TestCase):
    def test_additional_current_experiment_prevents_exact_set_agreement(self):
        old = {'gse_accession': 'GSE1', 'gsm_accession': 'GSM1', 'srx_accession': 'SRX1',
               'historical_observation': 'bulk', 'historical_task': 'target_transcriptome',
               'historical_task_category': 'conventional_transcriptome',
               'historical_technology': 'short', 'historical_read_class': 'short',
               'historical_disposition': 'target_bulk_rnaseq', 'historical_target': 'TRUE'}
        current = {'gse_accession': 'GSE1', 'assessment_basis': 'FINAL_SRX_ASSESSMENT',
                   'observation_state': 'bulk', 'task_state': 'target_transcriptome',
                   'task_category': 'conventional_transcriptome', 'technology_state': 'short',
                   'read_class': 'short', 'disposition': 'target_bulk_rnaseq', 'target': 'TRUE'}
        members = [dict(current, gsm_accession='GSM1', srx_accession='SRX1'),
                   dict(current, gsm_accession='GSM2', srx_accession='SRX2')]
        manifest = [{'gsm_accession': row['gsm_accession'], 'srx_accession': row['srx_accession']}
                    for row in members]
        rows = MODULE.compare_contexts([old], members,
                                       {'01_metadata/accession_manifest.tsv': manifest},
                                       {'release_identity': 'candidate', 'raw_archive_sha256': 'raw'})
        self.assertEqual({row['comparison_state'] for row in rows},
                         {'DECISION_FIELDS_AGREE', 'CURRENT_EXPERIMENT_OUTSIDE_HISTORICAL_SET'})
        self.assertEqual({(row['gsm_accession'], row['srx_accession']) for row in rows},
                         {('GSM1', 'SRX1'), ('GSM2', 'SRX2')})

    def test_scientific_target_can_be_withheld_for_conflicting_parent_identity(self):
        classification = {
            'object_id': 'SRX1', 'target': True, 'disposition': 'target_bulk_rnaseq',
            'observation': {'state': 'bulk', 'evidence': []},
            'task': {'state': 'target_transcriptome', 'category': 'conventional_transcriptome',
                     'evidence': []},
            'technology': {'state': 'short', 'read_class': 'short', 'evidence': []},
        }
        records = {
            '01_metadata/discovery_summary.tsv': [],
            '01_metadata/sample_metadata.tsv': [{'gsm_accession': 'GSM1'}],
            '01_metadata/identity_evidence.tsv': [{
                'record_type': 'SCIENTIFIC_ASSESSMENT', 'record_accession': 'SRX1',
                'source_system': 'SOP_GEO_002', 'observation_kind': 'DERIVED',
                'field_name': 'scoped_three_axis_assessment', 'query_accession': 'SRX1',
                'raw_value': json.dumps(classification)}],
            '01_metadata/accession_manifest.tsv': [{
                'gsm_accession': 'GSM1', 'srx_accession': 'SRX1', 'srr_accession': 'SRR1',
                'assay_eligibility': 'REVIEW_REQUIRED', 'scope_disposition': 'IN_SCOPE',
                'identity_state': 'CONFLICT', 'selection_state': 'UNSELECTED',
                'approval_state': 'WITHHELD'}],
            '_source_files': set(),
        }
        rows = MODULE.current_members('GSE1', records,
                                      {'release_identity': 'candidate', 'raw_archive_sha256': 'raw'})
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['target'], rows[0]['final_assay_eligibility_state'],
                          rows[0]['selection_state'], rows[0]['approved_srr_accessions']),
                         ('TRUE', 'REVIEW_REQUIRED', 'UNSELECTED', ''))


if __name__ == '__main__':
    unittest.main()
