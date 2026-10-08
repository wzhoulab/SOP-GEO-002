"""Missing adjudication is work pending, not a fabricated negative truth set."""
import importlib.util
import csv
import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('build_reference', ROOT / 'validation/build_reference.py')
REFERENCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REFERENCE)

class ReferenceMeaning(unittest.TestCase):
    def answer(self, **changes):
        row = dict(gse_accession='GSE1', gsm_accession='GSM1', srx_accession='SRX1',
                   observation_judgment='BULK', task_judgment='CONVENTIONAL_TRANSCRIPTOME',
                   technology_judgment='SHORT', reference_target_state='TARGET',
                   reference_reason='CURRENT_LIBRARY_THREE_AXES', source_review_note='Explicit current library evidence')
        row.update(changes)
        return row

    def test_missing_positive_axis_cannot_be_target(self):
        with self.assertRaisesRegex(ValueError, 'lacks three'):
            REFERENCE.check_answer(self.answer(technology_judgment='UNKNOWN'))

    def test_missing_fact_is_not_an_exclusion(self):
        with self.assertRaisesRegex(ValueError, 'lacks explicit exclusion'):
            REFERENCE.check_answer(self.answer(technology_judgment='UNKNOWN', reference_target_state='NON_TARGET'))

    def test_explicit_negative_survives_unknown_independent_axis(self):
        REFERENCE.check_answer(self.answer(task_judgment='UNKNOWN', technology_judgment='LONG', reference_target_state='NON_TARGET'))

    def test_unresolved_state_requires_an_explicit_rationale(self):
        with self.assertRaisesRegex(ValueError, 'Missing source adjudication'):
            REFERENCE.check_answer(self.answer(reference_target_state='UNRESOLVED', reference_reason=''))

    def test_typo_cannot_manufacture_negative_truth(self):
        with self.assertRaisesRegex(ValueError, 'Invalid independent axis'):
            REFERENCE.check_answer(self.answer(task_judgment='CONVENTIONAL_TRANSCRIPTOME_TYPO', reference_target_state='NON_TARGET'))


class ReferenceFreeze(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.cohort = self.root / 'cohort_manifest.tsv'
        self.cohort.write_text('gse_accession\n' + ''.join(f'GSE{i}\n' for i in range(1, 1001)))
        self.integrity = self.root / 'integrity.json'
        self.integrity.write_text(json.dumps({'cohort_manifest_sha256': REFERENCE.sha(self.cohort.read_bytes())}))
        record = dict(gse_accession='GSE1', gsm_accession='GSM1', srx_accession='SRX1',
                      geo_source={'source_path': 'source/geo', 'response_sha256': 'sourcehash'},
                      official_experiment_facts=[], official_run_context=[], source_limitations=[])
        self.inputs = self.root / 'inputs.jsonl'
        self.inputs.write_text(json.dumps(record) + '\n')
        answer = ReferenceMeaning().answer()
        answer.update(reference_input_sha256=REFERENCE.input_sha(record), adjudication_method='INDEPENDENT_TEST_SOURCE_REVIEW')
        self.answers = self.root / 'answers.tsv'
        with self.answers.open('w') as handle:
            writer = csv.DictWriter(handle, fieldnames=REFERENCE.FIELDS, delimiter='\t')
            writer.writeheader()
            writer.writerow(answer)
        self.accounting = self.root / 'accounting.json'
        self.source = {'gse_accession': 'GSE1', 'reference_member_relationships': 1, 'geo_roster_count': 1, 'limitation': ''}

    def run_freeze(self):
        argv = ['build_reference.py', '--inputs', str(self.inputs), '--adjudications', str(self.answers),
                '--source-accounting', str(self.accounting), '--freeze']
        with patch.object(REFERENCE, 'HERE', self.root), patch.object(sys, 'argv', argv), contextlib.redirect_stdout(io.StringIO()):
            REFERENCE.main()

    def test_partial_cohort_cannot_freeze(self):
        self.accounting.write_text(json.dumps([self.source]))
        with self.assertRaisesRegex(ValueError, 'all 1,000'):
            self.run_freeze()
        self.assertFalse((self.root / 'reference_member_answers.tsv').exists())
        self.assertNotIn('reference_frozen_utc', json.loads(self.integrity.read_text()))

    def test_complete_accounting_freezes_exact_inputs_and_cannot_be_overwritten(self):
        accounting = [self.source] + [dict(gse_accession=f'GSE{i}', limitation='TEST_SOURCE_UNAVAILABLE') for i in range(2, 1001)]
        self.accounting.write_text(json.dumps(accounting))
        self.run_freeze()
        identity = json.loads(self.integrity.read_text())
        self.assertEqual(identity['reference_gse_accounted'], 1000)
        self.assertEqual(identity['reference_member_rows'], 1)
        self.assertEqual(identity['reference_inputs_sha256'], REFERENCE.sha(self.inputs.read_bytes()))
        self.assertEqual(identity['reference_evidence_archive_sha256'], REFERENCE.sha((self.root / 'reference_evidence.jsonl.gz').read_bytes()))
        original = (self.root / 'reference_member_answers.tsv').read_bytes()
        self.inputs.write_text('changed')
        with self.assertRaisesRegex(ValueError, 'already frozen'):
            self.run_freeze()
        self.assertEqual((self.root / 'reference_member_answers.tsv').read_bytes(), original)

    def test_source_roster_omission_cannot_freeze(self):
        accounting = [dict(self.source, geo_roster_count=2)] + [dict(gse_accession=f'GSE{i}', limitation='TEST_SOURCE_UNAVAILABLE') for i in range(2, 1001)]
        self.accounting.write_text(json.dumps(accounting))
        with self.assertRaisesRegex(ValueError, 'complete GEO roster'):
            self.run_freeze()

    def test_cohort_identity_change_cannot_freeze(self):
        self.accounting.write_text(json.dumps([self.source]))
        self.cohort.write_text('gse_accession\nGSE1\n')
        with self.assertRaisesRegex(ValueError, 'Frozen cohort checksum'):
            self.run_freeze()

if __name__ == '__main__':
    unittest.main()
