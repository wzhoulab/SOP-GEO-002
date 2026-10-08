"""Exercise the transfer boundary and independent historical roster binding."""
import csv
import hashlib
import importlib.util
import json
import pathlib
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('run_cohort', ROOT / 'validation/run_cohort.py')
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)
FREEZE_SPEC = importlib.util.spec_from_file_location('freeze_cohort', ROOT / 'validation/freeze_cohort.py')
FREEZER = importlib.util.module_from_spec(FREEZE_SPEC)
FREEZE_SPEC.loader.exec_module(FREEZER)

class CohortBoundary(unittest.TestCase):
    def test_repeated_cohort_freeze_cannot_reset_later_evidence_identities(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            frozen = json.dumps(dict(cohort_frozen_utc='retained cohort freeze',
                                     reference_frozen_utc='retained reference freeze', product_frozen_utc='retained product freeze'))
            (root / 'integrity.json').write_text(frozen)
            (root / 'cohort_manifest.tsv').write_text('retained cohort bytes')
            with mock.patch.object(FREEZER, 'HERE', root), mock.patch.object(FREEZER, 'git') as git, mock.patch('sys.argv', ['freeze_cohort.py', '--geo003', tmp]):
                with self.assertRaisesRegex(ValueError, 'Cohort already frozen'):
                    FREEZER.main()
                git.assert_not_called()
            self.assertEqual((root / 'integrity.json').read_text(), frozen)
            self.assertEqual((root / 'cohort_manifest.tsv').read_text(), 'retained cohort bytes')

    def test_frozen_roster_has_exact_expected_membership_and_order(self):
        import subprocess
        integrity = json.loads((ROOT / 'validation/integrity.json').read_text())
        data = (ROOT / 'validation/cohort_manifest.tsv').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), integrity['cohort_manifest_sha256'])
        with (ROOT / 'validation/cohort_manifest.tsv').open() as handle:
            rows = list(csv.DictReader(handle, delimiter='\t'))
        original = subprocess.check_output(['git', '-C', str(ROOT), 'show', integrity['formal_source_commit'] + ':validation/stage_d/survey_roster_scope.tsv']).decode().splitlines()
        historical = list(csv.DictReader(original, delimiter='\t'))
        self.assertEqual([(r['survey_stage'], r['gse_accession']) for r in rows], [(r['survey_stage'], r['gse_accession']) for r in historical])
        self.assertEqual(len({r['gse_accession'] for r in rows}), 1000)
        for stage, count in integrity['stage_counts'].items():
            positions = [int(r['source_record_index']) for r in rows if r['survey_stage'] == stage]
            self.assertEqual(sorted(positions), list(range(1, count + 1)))

    def test_all_then_quit_captures_candidate_before_product_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            task_home, raw = base / 'home', base / 'raw'
            task_home.mkdir()
            command = base / 'product'
            # A subprocess models the observable prompts and cleanup, not the science.
            command.write_text('#!/usr/bin/env python3\n'
                'import os,pathlib,shutil\n'
                'p=pathlib.Path(os.environ["SOP_GEO_002_FORMAL_ROOT"])/".GSE1.candidate.test"\n'
                'p.mkdir()\n'
                '(p/"record.txt").write_text("metadata only")\n'
                'print("Selection: ",end="",flush=True)\n'
                'assert input()=="A"\n'
                'print("Authorization: ",end="",flush=True)\n'
                'assert input()=="Q"\n'
                'shutil.rmtree(p)\n')
            command.chmod(0o755)
            row = RUNNER.run_one('GSE1', 'stage0', task_home, raw, command, '1.6.0', 'test', 20)
            self.assertEqual(row['entry_exit_code'], '0')
            self.assertEqual(row['authorization_reached'], 'TRUE')
            self.assertEqual(row['read_file_transfers_authorized'], '0')
            self.assertEqual(row['capture_error'], '')
            self.assertTrue((ROOT.parent / row['raw_archive']).is_file())

    def test_read_payload_is_rejected_as_cohort_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            source = root / 'candidate'
            source.mkdir()
            (source / 'SRR1.fastq.gz').write_bytes(b'forbidden')
            with self.assertRaisesRegex(RuntimeError, 'READ_FILE_PAYLOAD_FORBIDDEN'):
                RUNNER.archive_candidate(source, root / 'raw', 'GSE1')

if __name__ == '__main__':
    unittest.main()
