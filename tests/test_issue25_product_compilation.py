"""Installed evidence projections retain final scope, missing descendants and partial preflight."""
import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('compile_product_results', ROOT / 'validation/compile_product_results.py')
PRODUCT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PRODUCT)


class ProductEvidenceProjection(unittest.TestCase):
    def records(self):
        return {name: [] for name in ('01_metadata/discovery_summary.tsv', '01_metadata/sample_metadata.tsv',
            '01_metadata/identity_evidence.tsv', '01_metadata/accession_manifest.tsv', '01_metadata/identity_nodes.tsv',
            'work/metadata-validation/metadata_validation_summary.tsv', 'work/metadata-validation/expected_artifacts.tsv')} | {
                '_source_files': {'01_metadata/source/GSE1.soft.gz'}, '_ena_file_facts': []}

    def classification(self, object_id):
        evidence = [{'source': 'GEO_SOFT', 'evidence_paths': ['source/GSE1.soft.gz']}]
        return dict(object_id=object_id, target=True, disposition='target_bulk_rnaseq',
                    observation=dict(state='bulk', evidence=evidence),
                    task=dict(state='target_transcriptome', category='', evidence=evidence),
                    technology=dict(state='short', read_class='short', evidence=evidence))

    def execution(self):
        return dict(release_identity='formal', raw_archive_sha256='archive')

    def test_no_observed_srx_does_not_erase_final_eligible_gsm(self):
        records = self.records()
        records['01_metadata/sample_metadata.tsv'] = [dict(gsm_accession='GSM1', eligibility_state='ELIGIBLE',
            supporting_evidence=json.dumps(self.classification('GSM1')))]
        records['01_metadata/identity_nodes.tsv'] = [dict(object_type='GSM', accession='GSM1',
            eligibility_state='ELIGIBLE', resolution_state='MISSING')]
        rows = PRODUCT.current_members('GSE1', records, self.execution())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['assessment_basis'], 'FINAL_GSM_NO_OBSERVED_SRX')
        self.assertEqual(rows[0]['product_target_state'], 'TARGET')
        self.assertEqual(rows[0]['approved_srr_accessions'], '')

    def test_preliminary_positive_is_separate_from_final_scientific_judgment(self):
        records = self.records()
        records['01_metadata/sample_metadata.tsv'] = [dict(gsm_accession='GSM1', eligibility_state='ELIGIBLE',
            supporting_evidence=json.dumps(self.classification('GSM1')))]
        rows = PRODUCT.current_members('GSE1', records, self.execution())
        self.assertEqual(rows[0]['assessment_basis'], 'GEO_PRELIMINARY_ONLY')
        self.assertEqual(rows[0]['product_target_state'], 'UNASSESSED')
        self.assertNotIn('target', rows[0])

    def test_approved_subset_file_facts_are_retained_when_complete_freeze_fails(self):
        records = self.records()
        records['01_metadata/accession_manifest.tsv'] = [dict(gsm_accession='GSM1', srx_accession='SRX1',
            srr_accession=srr, approval_state='APPROVED') for srr in ('SRR1', 'SRR2')]
        records['work/metadata-validation/metadata_validation_summary.tsv'] = [dict(validation_state='STOPPED_REVIEW', expected_artifacts_frozen='FALSE')]
        records['work/metadata-validation/expected_artifacts.tsv'] = [dict(gse_accession='GSE1', gsm_accession='GSM1',
            srx_accession='SRX1', srr_accession='SRR1', artifact_role='SINGLE', source_url='ftp://archive/SRR1.fastq.gz')]
        records['_ena_file_facts'] = [dict(run_accession='SRR2', experiment_accession='SRX1', fastq_ftp='archive/combined.fastq.gz',
            fastq_bytes='123', fastq_md5='0123456789abcdef0123456789abcdef', library_layout='PAIRED', source_path='source/ena.tsv', source_response_sha256='sourcehash')]
        rows = PRODUCT.pretransfer_files('GSE1', records, self.execution())
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['reference_set_state'], 'EXPECTED_SUBSET_NOT_FROZEN')
        self.assertEqual(rows[1]['reference_set_state'], 'APPROVED_RUN_WITHOUT_FROZEN_EXPECTED_OBJECTS')
        facts = json.loads(rows[1]['unfrozen_source_file_facts'])
        self.assertEqual(facts[0]['fastq_bytes'], '123')
        self.assertNotIn('artifact_role', rows[1])

    def test_complete_frozen_set_requires_exact_approved_run_set(self):
        records = self.records()
        records['01_metadata/accession_manifest.tsv'] = [dict(gsm_accession='GSM1', srx_accession='SRX1', srr_accession='SRR1', approval_state='APPROVED')]
        records['work/metadata-validation/metadata_validation_summary.tsv'] = [dict(validation_state='PASS', expected_artifacts_frozen='TRUE', expected_file_count='2', expected_bytes='200')]
        records['work/metadata-validation/expected_artifacts.tsv'] = [dict(gsm_accession='GSM1', srx_accession='SRX1',
            srr_accession='SRR1', artifact_role=role, expected_bytes='100') for role in ('R1', 'R2')]
        self.assertEqual(len(PRODUCT.pretransfer_files('GSE1', records, self.execution())), 2)
        records['01_metadata/accession_manifest.tsv'].append(dict(gsm_accession='GSM1', srx_accession='SRX1', srr_accession='SRR2', approval_state='APPROVED'))
        with self.assertRaisesRegex(ValueError, 'differs from approved set'):
            PRODUCT.pretransfer_files('GSE1', records, self.execution())

    def test_product_compilation_waits_for_reference_freeze(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / 'integrity.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'must be frozen'):
                PRODUCT.require_reference_freeze(root)


if __name__ == '__main__':
    unittest.main()
