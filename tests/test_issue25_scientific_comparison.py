"""Accuracy cannot silently count unknown truth or product abstentions as TN."""
import importlib.util
import json
import pathlib
import tempfile
import unittest
from unittest import mock
import csv
import hashlib
import contextlib
import io

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('scientific_comparison', ROOT / 'validation/scientific_comparison.py')
COMPARISON = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COMPARISON)


class ScientificDenominators(unittest.TestCase):
    def test_confusion_and_abstentions_reconcile(self):
        pairs = [('TARGET', 'TARGET')] * 3 + [('TARGET', 'NON_TARGET')] * 2
        pairs += [('NON_TARGET', 'TARGET')] + [('NON_TARGET', 'NON_TARGET')] * 4
        pairs += [('TARGET', 'UNRESOLVED'), ('NON_TARGET', 'UNASSESSED'), ('UNRESOLVED', 'TARGET')]
        result = COMPARISON.confusion_counts(pairs)
        self.assertEqual([result[k] for k in ('TP', 'FP', 'TN', 'FN')], [3, 1, 4, 2])
        self.assertEqual(result['all_reference_members'], 13)
        self.assertEqual(result['reference_determinate_members'], 12)
        self.assertEqual(result['paired_determinate_denominator'], 10)
        self.assertEqual(result['reference_unresolved_members'], 1)
        self.assertEqual(result['sensitivity_recall']['value'], 3 / 5)
        self.assertEqual(result['specificity']['value'], 4 / 5)
        self.assertEqual(result['precision_ppv']['value'], 3 / 4)
        self.assertEqual(result['npv']['value'], 4 / 6)
        self.assertEqual(result['accuracy']['value'], 7 / 10)
        self.assertEqual(result['all_reference_target_recognition']['value'], 3 / 6)
        self.assertEqual(result['paired_determinate_coverage']['value'], 10 / 12)

    def test_unresolved_only_denominator_is_not_perfect_accuracy(self):
        result = COMPARISON.confusion_counts([('UNRESOLVED', 'TARGET'), ('TARGET', 'UNASSESSED')])
        self.assertEqual(result['paired_determinate_denominator'], 0)
        self.assertIsNone(result['accuracy']['value'])
        self.assertEqual(result['all_reference_target_recognition']['value'], 0)

    def test_unfrozen_state_is_rejected_before_product_files_are_opened(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / 'integrity.json').write_text(json.dumps({'reference_frozen_utc': 'recorded'}))
            with self.assertRaisesRegex(ValueError, 'must both be frozen'):
                COMPARISON.require_frozen_inputs(root)

    def test_unknown_label_cannot_enter_denominator(self):
        with self.assertRaisesRegex(ValueError, 'Invalid recorded scientific'):
            COMPARISON.confusion_counts([('UNKNOWN', 'TARGET')])

    def reference(self, gsm='GSM1', srx='SRX1', state='TARGET'):
        return dict(gse_accession='GSE1', gsm_accession=gsm, srx_accession=srx,
                    reference_target_state=state, observation_judgment='BULK',
                    task_judgment='CONVENTIONAL_TRANSCRIPTOME', technology_judgment='SHORT',
                    reference_reason='independent current-library review', reference_input_sha256='source',
                    source_completeness_limitation='')

    def product(self, gsm='GSM1', srx='SRX1', state='TARGET'):
        return dict(gse_accession='GSE1', gsm_accession=gsm, srx_accession=srx,
                    product_target_state=state, observation_state='bulk', task_state='target_transcriptome',
                    read_class='short', assessment_basis='FINAL_SRX_ASSESSMENT', raw_archive_sha256='archive')

    def test_exact_relationship_join_preserves_missing_and_extra_members(self):
        rows = COMPARISON.compare_members([self.reference()], [self.product(srx='SRX2')])
        self.assertEqual([row['relationship_match'] for row in rows], ['REFERENCE_ONLY', 'PRODUCT_ONLY'])
        self.assertEqual(rows[0]['product_target_state'], 'UNASSESSED')
        self.assertEqual(rows[1]['reference_target_state'], 'UNRESOLVED')
        self.assertTrue(all('RELATIONSHIP_UNMATCHED' in row['discrepancies'] for row in rows))

    def test_duplicate_identity_cannot_silently_overwrite_a_reference(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate reference'):
            COMPARISON.compare_members([self.reference(), self.reference()], [])

    def test_target_boolean_without_final_scope_cannot_be_scored_as_target(self):
        product = self.product(state='UNASSESSED')
        product.update(target='TRUE', assessment_basis='GEO_PRELIMINARY_ONLY',
                       observation_state='', task_state='', read_class='')
        row = COMPARISON.compare_members([self.reference()], [product])[0]
        self.assertEqual(row['product_target_state'], 'UNASSESSED')
        self.assertIn('FINAL_ASSESSMENT_UNAVAILABLE', row['discrepancies'])

    def test_dataset_negative_requires_complete_members_but_positive_is_existential(self):
        self.assertEqual(COMPARISON.dataset_state(['NON_TARGET'], complete=False), 'UNRESOLVED')
        self.assertEqual(COMPARISON.dataset_state(['TARGET', 'UNASSESSED'], complete=False), 'TARGET')
        self.assertEqual(COMPARISON.dataset_state(['NON_TARGET', 'UNRESOLVED']), 'UNRESOLVED')

    def test_technology_conflict_and_nonsequencing_disposition_remain_distinct(self):
        product = self.product(state='UNRESOLVED')
        product.update(technology_state='conflict', read_class='unknown')
        self.assertEqual(COMPARISON.product_axes(product)[2], 'CONFLICT')
        product.update(technology_state='unknown', disposition='nonsequencing_platform')
        self.assertEqual(COMPARISON.product_axes(product)[2], 'NEGATIVE')

    def test_owner_evidence_is_bound_to_exact_comparison_inputs(self):
        rows = COMPARISON.compare_members([self.reference()], [])
        owner = dict(gse_accession='GSE1', gsm_accession='GSM1', srx_accession='SRX1',
                     comparison_inputs_sha256='old', owner_classification='IDENTITY_SOURCE_INCOMPLETENESS',
                     owner_evidence='retained source and invocation identities', owner_rationale='missing exact relationship')
        with self.assertRaisesRegex(ValueError, 'different frozen comparison'):
            COMPARISON.bind_owners(rows, [owner], 'current')
        owner['comparison_inputs_sha256'] = 'current'
        self.assertEqual(COMPARISON.bind_owners(rows, [owner], 'current'), 0)
        self.assertEqual(rows[0]['owner_classification'], 'IDENTITY_SOURCE_INCOMPLETENESS')

    def test_complete_comparison_freeze_reconciles_synthetic_thousand_gse_ledgers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cohort, references, products, datasets, journal, accounting = [], [], [], [], [], []
            for index in range(1000):
                gse = 'GSE' + str(index + 1)
                cohort.append(dict(gse_accession=gse, survey_stage='stage0' if index < 100 else 'stage1' if index < 600 else 'stage2'))
                reference, product = self.reference(), self.product()
                reference['gse_accession'] = product['gse_accession'] = gse
                product['final_assay_eligibility_state'] = 'ELIGIBLE'
                references.append(reference)
                products.append(product)
                datasets.append(dict(gse_accession=gse, compilation_error='', read_file_transfers_authorized='0',
                    entry_exit_code='0', authorization_reached='TRUE', metadata_validation_state='PASS',
                    approved_srr_count='0', expected_file_count='0', member_relationships='1', recorded_gsm_count='1',
                    target_members='1', non_target_members='0', unresolved_members='0', unassessed_members='0',
                    pretransfer_reference_rows='0'))
                journal.append(dict(gse_accession=gse, read_file_transfers_authorized='0'))
                accounting.append(dict(gse_accession=gse, geo_roster_count=1))
            def write(name, rows):
                with (root / name).open('w', newline='') as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter='\t', lineterminator='\n')
                    writer.writeheader()
                    writer.writerows(rows)
            for name, rows in (('cohort_manifest.tsv', cohort), ('reference_member_answers.tsv', references),
                               ('member_results.tsv', products), ('dataset_results.tsv', datasets), ('execution_results.tsv', journal)):
                write(name, rows)
            (root / 'file_references.tsv').write_text('gse_accession\treference_set_state\n')
            (root / 'reference_evidence.jsonl.gz').write_bytes(b'synthetic source fixture')
            (root / 'reference_source_accounting.json').write_text(json.dumps(accounting))
            fields = {'cohort_manifest.tsv':'cohort_manifest_sha256', 'reference_member_answers.tsv':'reference_member_answers_sha256',
                      'member_results.tsv':'product_member_results_sha256', 'dataset_results.tsv':'product_dataset_results_sha256',
                      'execution_results.tsv':'product_execution_results_sha256', 'file_references.tsv':'product_file_references_sha256',
                      'reference_evidence.jsonl.gz':'reference_evidence_archive_sha256', 'reference_source_accounting.json':'reference_source_accounting_sha256'}
            integrity = dict(reference_frozen_utc='source fixture frozen first', product_frozen_utc='product fixture frozen later', read_file_transfers_authorized=0)
            integrity.update({field:hashlib.sha256((root / name).read_bytes()).hexdigest() for name, field in fields.items()})
            (root / 'integrity.json').write_text(json.dumps(integrity))
            frozen_gate = COMPARISON.require_frozen_inputs
            with mock.patch.object(COMPARISON, 'HERE', root), mock.patch.object(COMPARISON, 'require_frozen_inputs', lambda: frozen_gate(root)), mock.patch('sys.argv', ['scientific_comparison.py', '--freeze']), contextlib.redirect_stdout(io.StringIO()):
                COMPARISON.main()
            summary = json.loads((root / 'cohort_summary.json').read_text())
            self.assertEqual(summary['gse_count'], 1000)
            self.assertEqual(summary['scientific_metrics']['TP'], 1000)
            self.assertEqual(summary['scientific_metrics']['accuracy']['denominator'], 1000)
            self.assertEqual(summary['pending_owner_members'], 0)
            self.assertTrue(json.loads((root / 'integrity.json').read_text())['comparison_frozen_utc'])
            datasets[0]['member_relationships'] = '0'
            with self.assertRaisesRegex(ValueError, 'ledger disagreement'):
                COMPARISON.reconcile_product_ledgers(datasets, products, [])


if __name__ == '__main__':
    unittest.main()
