"""Stage C harness checks: roster freeze, observation selection, projections, comparison joins."""
import csv
import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
STAGE = ROOT / 'validation' / 'stage_c_stress'


def load(name):
    spec = importlib.util.spec_from_file_location(name, STAGE / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BUILD = load('build_stage_inputs')
RUNNER = load('run_cohort')
COMPILE = load('compile_product_results')
COMPARE = load('compare_reference')


class RosterFreeze(unittest.TestCase):
    def cohort_rows(self, count=1000):
        return [dict(position=str(index), stratum='A' if index <= 500 else 'B',
                     gse_accession=f'GSE{index:06d}') for index in range(1, count + 1)]

    def write_cohort(self, root, rows):
        relative = pathlib.Path(BUILD.ACCEPTED_COHORT[0])
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=['position', 'stratum', 'gse_accession'],
                                    delimiter='\t', lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)

    def test_roster_keeps_accepted_order_and_strata(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            self.write_cohort(root, self.cohort_rows())
            rows, strata = BUILD.build_roster(root)
        self.assertEqual(len(rows), 1000)
        self.assertEqual(strata, {'A': 500, 'B': 500})
        self.assertEqual(rows[0], {'position': '1', 'stratum': 'A', 'gse_accession': 'GSE000001'})
        self.assertEqual(rows[-1]['gse_accession'], 'GSE001000')

    def test_roster_refuses_non_accepted_shape(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            self.write_cohort(root, self.cohort_rows(999))
            with self.assertRaisesRegex(SystemExit, '1,000'):
                BUILD.build_roster(root)

    def test_digest_keys_bind_the_three_accepted_inputs(self):
        keys = {BUILD.digest_key(relative) for relative, _ in
                (BUILD.ACCEPTED_COHORT, BUILD.ACCEPTED_GSE_REFERENCE, BUILD.ACCEPTED_UNITS)}
        self.assertEqual(keys, {'cohort_sha256', 'gse_reference_sha256', 'units_cohort_sha256'})


class RunnerSafety(unittest.TestCase):
    def test_observation_key_prefers_valid_completed_capture(self):
        failed = dict(raw_archive='', entry_exit_code='2', metadata_validation_state='',
                      last_record_stage='identity_resolution', capture_error='ENTRY_TIMEOUT',
                      ended_utc='2026-10-10T10:00:00Z', started_utc='2026-10-10T09:00:00Z')
        valid = dict(raw_archive='pretransfer/x.tar.gz', entry_exit_code='0',
                     metadata_validation_state='PASS', last_record_stage='metadata_preflight',
                     capture_error='', ended_utc='2026-10-10T09:30:00Z', started_utc='2026-10-10T09:00:00Z')
        self.assertGreater(RUNNER._observation_key(valid), RUNNER._observation_key(failed))

    def test_select_todo_bounds_retained_attempts(self):
        targets = [{'gse_accession': 'GSE1'}, {'gse_accession': 'GSE2'}, {'gse_accession': 'GSE3'}]
        completed = {'GSE1': {'entry_exit_code': '2', 'capture_error': ''},
                     'GSE2': {'entry_exit_code': '', 'capture_error': 'ENTRY_TIMEOUT'},
                     'GSE3': {'entry_exit_code': '0', 'capture_error': ''}}
        attempts = {'GSE2': 3}
        todo = RUNNER.select_todo(targets, completed, attempts, max_attempts=3)
        self.assertEqual([item['gse_accession'] for item in todo], [])
        attempts = {'GSE2': 1}
        todo = RUNNER.select_todo(targets, completed, attempts, max_attempts=3)
        self.assertEqual([item['gse_accession'] for item in todo], ['GSE2'])

    def test_capture_refuses_read_payloads(self):
        with tempfile.TemporaryDirectory() as folder:
            candidate = pathlib.Path(folder) / '.GSE1.candidate.x'
            candidate.mkdir()
            (candidate / 'sample.fastq.gz').write_bytes(b'read payload')
            with self.assertRaisesRegex(RuntimeError, 'READ_FILE_PAYLOAD_FORBIDDEN'):
                RUNNER.archive_candidate(candidate, pathlib.Path(folder) / 'raw', 'GSE1')

    def test_capture_archives_and_hashes_candidate(self):
        with tempfile.TemporaryDirectory() as folder:
            candidate = pathlib.Path(folder) / '.GSE1.candidate.x'
            (candidate / '01_metadata').mkdir(parents=True)
            (candidate / '01_metadata' / 'discovery_summary.tsv').write_text('gse_accession\nGSE1\n')
            archive, digest = RUNNER.archive_candidate(candidate, pathlib.Path(folder) / 'raw', 'GSE1')
            self.assertTrue(archive.is_file())
            self.assertEqual(digest, RUNNER.hash_file(archive))
            self.assertTrue(str(archive).endswith('.GSE1.candidate.x.tar.gz'))


class ProductProjection(unittest.TestCase):
    """The Stage C compiler must keep the accepted v1.6.1 projection responsibilities."""

    def records(self):
        return {name: [] for name in ('01_metadata/discovery_summary.tsv', '01_metadata/sample_metadata.tsv',
            '01_metadata/identity_evidence.tsv', '01_metadata/accession_manifest.tsv', '01_metadata/identity_nodes.tsv',
            'work/metadata-validation/metadata_validation_summary.tsv', 'work/metadata-validation/expected_artifacts.tsv')} | {
                '_source_files': {'01_metadata/source/GSE1.soft.gz'}, '_ena_file_facts': []}

    def classification(self, object_id, target=True):
        evidence = [{'source': 'GEO_SOFT', 'evidence_paths': ['source/GSE1.soft.gz']}]
        return dict(object_id=object_id, target=target, disposition='target_bulk_rnaseq',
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
        rows = COMPILE.current_members('GSE1', records, self.execution())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['assessment_basis'], 'FINAL_GSM_NO_OBSERVED_SRX')
        self.assertEqual(rows[0]['product_target_state'], 'TARGET')

    def test_frozen_expected_set_requires_exact_approved_run_set(self):
        records = self.records()
        records['01_metadata/accession_manifest.tsv'] = [dict(gsm_accession='GSM1', srx_accession='SRX1', srr_accession='SRR1', approval_state='APPROVED')]
        records['work/metadata-validation/metadata_validation_summary.tsv'] = [dict(validation_state='PASS', expected_artifacts_frozen='TRUE', expected_file_count='2', expected_bytes='200')]
        records['work/metadata-validation/expected_artifacts.tsv'] = [dict(gsm_accession='GSM1', srx_accession='SRX1',
            srr_accession='SRR1', artifact_role=role, expected_bytes='100') for role in ('R1', 'R2')]
        self.assertEqual(len(COMPILE.pretransfer_files('GSE1', records, self.execution())), 2)
        records['01_metadata/accession_manifest.tsv'].append(dict(gsm_accession='GSM1', srx_accession='SRX1', srr_accession='SRR2', approval_state='APPROVED'))
        with self.assertRaisesRegex(ValueError, 'differs from approved set'):
            COMPILE.pretransfer_files('GSE1', records, self.execution())

    def test_compilation_failure_classification_distinguishes_capture_gap(self):
        captured = dict(entry_exit_code='2', capture_error='', raw_archive='stopped/x.tar.gz')
        kind, _ = COMPILE.classify_compilation_failure(captured, ValueError('retained archive checksum mismatch'))
        self.assertEqual(kind, 'INTEGRITY_FAILURE')
        timed_out = dict(entry_exit_code='', capture_error='ENTRY_TIMEOUT', raw_archive='')
        kind, message = COMPILE.classify_compilation_failure(timed_out, ValueError('Execution capture unresolved'))
        self.assertEqual(kind, 'CAPTURE_UNAVAILABLE')
        self.assertIn('ENTRY_TIMEOUT', message)

    def test_compiler_refuses_a_tampered_roster(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            integrity = json.loads((STAGE / 'integrity.json').read_text())
            (root / 'integrity.json').write_text(json.dumps(integrity))
            (root / 'roster.tsv').write_text('position\tstratum\tgse_accession\n1\tA\tGSE1\n')
            with self.assertRaisesRegex(ValueError, 'roster checksum mismatch'):
                COMPILE.require_inputs(root=root, repo=ROOT)


class ReferenceJoin(unittest.TestCase):
    """Exact member-key semantics for the accepted reference units."""

    def unit(self, srx='SRX1'):
        return {'unit_id': f'GSE1:GSM1:{srx}', 'gse': 'GSE1', 'gsm': 'GSM1', 'srx': srx}

    def product_row(self, srx, state, approved=''):
        return {'gse_accession': 'GSE1', 'gsm_accession': 'GSM1', 'srx_accession': srx,
                'product_target_state': state, 'assessment_basis': 'FINAL_SRX_ASSESSMENT' if srx else 'FINAL_GSM_NO_OBSERVED_SRX',
                'scope_disposition': 'IN_SCOPE' if state == 'TARGET' else '',
                'identity_state': 'CONFIRMED', 'availability_state': '', 'selection_state': 'SELECTED',
                'approval_states': 'APPROVED' if approved else '', 'reason_codes': '',
                'approved_srr_accessions': approved, 'raw_archive_sha256': 'archive'}

    def test_exact_srx_lookup(self):
        by_key = {('GSE1', 'GSM1', 'SRX1'): self.product_row('SRX1', 'TARGET')}
        rows, basis = COMPARE.unit_product_rows(self.unit(), by_key, {})
        self.assertEqual(basis, 'EXACT_MEMBER')
        self.assertEqual(COMPARE.resolve_rows_state(rows, basis), ('TARGET', 'EXACT_MEMBER'))

    def test_no_srx_reference_uses_actual_gsm_only_status(self):
        row = self.product_row('', 'TARGET')
        by_gsm = {('GSE1', 'GSM1'): [row]}
        rows, basis = COMPARE.unit_product_rows(self.unit('NO_SRX'), {}, by_gsm)
        self.assertEqual(basis, 'GSM_ONLY_STATUS')
        self.assertEqual(COMPARE.resolve_rows_state(rows, basis), ('TARGET', 'GSM_ONLY_STATUS'))

    def test_no_srx_reference_keeps_current_product_srx_recognition_visible(self):
        rows = [self.product_row('SRX9', 'TARGET')]
        by_gsm = {('GSE1', 'GSM1'): rows}
        found, basis = COMPARE.unit_product_rows(self.unit('NO_SRX'), {}, by_gsm)
        self.assertEqual(basis, 'GSM_ONLY_REFERENCE_WITH_PRODUCT_SRX')
        self.assertEqual(COMPARE.resolve_rows_state(found, basis), ('TARGET', basis))

    def test_missing_gsm_reports_no_product_row(self):
        rows, basis = COMPARE.unit_product_rows(self.unit(), {}, {})
        self.assertEqual(rows, [])
        self.assertEqual(basis, 'NO_PRODUCT_ROW')
        self.assertEqual(COMPARE.resolve_rows_state(rows, basis), ('', 'NO_PRODUCT_ROW'))

    def test_categories_distinguish_false_positive_and_safety(self):
        self.assertEqual(COMPARE.unit_category('NON_TARGET', 'TARGET', True), 'INCORRECT_TARGET')
        self.assertEqual(COMPARE.unit_category('TARGET', 'NON_TARGET', True), 'INCORRECT_NON_TARGET')
        self.assertEqual(COMPARE.unit_category('TARGET', '', False), 'PRODUCT_UNAVAILABLE')
        self.assertEqual(COMPARE.unit_category('UNRESOLVED', 'TARGET', True), 'PRODUCT_TARGET_ON_UNRESOLVED_REFERENCE')
        self.assertEqual(COMPARE.unit_category('UNRESOLVED', 'NON_TARGET', True), 'PRODUCT_NON_TARGET_ON_UNRESOLVED_REFERENCE')

    def test_preliminary_owner_marks_determinate_disagreement(self):
        evidence = dict(product_reason_codes='ALL_OBSERVED_SRX_OUT_OF_SCOPE', product_approved_srr_count='0')
        owner, basis = COMPARE.preliminary_owner('INCORRECT_NON_TARGET', 'NON_TARGET', evidence, '', {})
        self.assertEqual(owner, 'PRODUCT_IMPLEMENTATION_DEFECT')
        self.assertIn('DETERMINATE', basis)

    def test_preliminary_owner_marks_temporary_source_failure(self):
        evidence = dict(product_reason_codes='TEMPORARY_UNAVAILABLE', product_approved_srr_count='0')
        owner, _ = COMPARE.preliminary_owner('PRODUCT_UNRESOLVED', 'UNRESOLVED', evidence, '', {})
        self.assertEqual(owner, 'SOURCE_ENVIRONMENT_VARIATION')

    def test_confusion_counts_keep_unresolved_outside_binary_pair(self):
        counts = COMPARE.confusion_counts([('TARGET', 'TARGET'), ('TARGET', 'UNRESOLVED'),
                                           ('NON_TARGET', 'NON_TARGET'), ('NON_TARGET', 'TARGET'),
                                           ('UNRESOLVED', 'TARGET')])
        self.assertEqual(counts['TP'], 1)
        self.assertEqual(counts['FP'], 1)
        self.assertEqual(counts['TN'], 1)
        self.assertEqual(counts['FN'], 0)
        self.assertEqual(counts['paired_determinate_denominator'], 3)
        self.assertEqual(counts['reference_unresolved_members'], 1)

    def test_target_exclusion_breakdown_keeps_predicates_distinct(self):
        # Owner review 6135698430: "at least one excluded" must not imply "all excluded".
        per_gse = {
            'GSE_full': {'correct_target_units': 0, 'excluded_target_units': 5,
                         'unavailable_target_units': 0, 'unresolved_target_units': 0, 'unassessed_target_units': 0},
            'GSE_partial': {'correct_target_units': 0, 'excluded_target_units': 3,
                            'unavailable_target_units': 0, 'unresolved_target_units': 2, 'unassessed_target_units': 0},
            'GSE_recognized': {'correct_target_units': 1, 'excluded_target_units': 2,
                               'unavailable_target_units': 0, 'unresolved_target_units': 0, 'unassessed_target_units': 0},
        }
        with_excluded, fully_excluded, open_units = COMPARE.target_exclusion_breakdown(per_gse)
        self.assertEqual(with_excluded, {'GSE_full', 'GSE_partial'})
        self.assertEqual(fully_excluded, {'GSE_full'})
        self.assertEqual(open_units, 2)


if __name__ == '__main__':
    unittest.main()
