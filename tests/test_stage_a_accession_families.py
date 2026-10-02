"""Labeled synthetic run/file records through the affected Phase II consumers."""
import csv
import hashlib
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'python'))
from delivery_core import GateError, expected_file_facts, parse_resolved_sets
from phase_ii_provenance import parse_ena_source_facts, compare_file_facts, topology_audit_join
from validate_phase_ii_metadata import validate_no_task_retries, TechnicalFailure


def write_table(path, fields, rows, delimiter='\t'):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fields, delimiter=delimiter, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


class ArchiveFamilyConsumers(unittest.TestCase):
    def test_file_consumer_separates_approved_runs_siblings_and_xml(self):
        # Labeled synthetic diagnostics reproduce the actual mixed-study gate.
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            target = {'run_accession': 'ERR1', 'experiment_accession': 'ERX1', 'library_layout': 'PAIRED',
                      'fastq_ftp': 'ftp.example.invalid/ERR1_1.fastq.gz;ftp.example.invalid/ERR1_2.fastq.gz',
                      'fastq_md5': 'a' * 32 + ';' + 'b' * 32, 'fastq_bytes': '101;102'}
            sibling = dict(target, run_accession='ERR2', fastq_bytes='101;102;103')
            source = root / 'source/ena/ERX1.read_run.tsv'
            write_table(source, list(target), [target, sibling])
            xml = root / 'source/ena/ERX1.experiment.xml'
            xml.write_text('<EXPERIMENT_SET><EXPERIMENT accession="ERX1"/></EXPERIMENT_SET>')
            unrelated = root / 'source/ena/ERX2.read_run.tsv'
            unrelated.write_text('diagnostic invalid response')
            evidence = root / 'identity_evidence.tsv'
            def save_evidence():
                rows = [{'source_system': 'ENA', 'query_accession': query, 'record_type': kind,
                         'raw_response_path': path.relative_to(root).as_posix(),
                         'response_sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
                        for path, query, kind in [(source, 'ERX1', 'RESPONSE'), (xml, 'ERX1', 'EXPERIMENT_DETAIL'),
                                                  (unrelated, 'ERX2', 'RESPONSE')]]
                write_table(evidence, list(rows[0]), rows)
            save_evidence()
            approved = {'srrs': ['ERR1'], 'manifest': [{'srx_accession': 'ERX1', 'srr_accession': 'ERR1'}]}
            facts, provenance = parse_ena_source_facts(root, approved)
            self.assertEqual({row['srr'] for row in facts}, {'ERR1'})
            self.assertEqual(len(facts), 2)
            self.assertEqual([row['raw_response_path'] for row in provenance], ['source/ena/ERX1.read_run.tsv'])
            expanded = {'srrs': ['ERR1', 'ERR2'], 'manifest': approved['manifest'] +
                        [{'srx_accession': 'ERX1', 'srr_accession': 'ERR2'}]}
            with self.assertRaisesRegex(GateError, 'ambiguous file facts'):
                parse_ena_source_facts(root, expanded)
            source.write_text(source.read_text() + '\n')
            with self.assertRaisesRegex(GateError, 'SHA-256 mismatch'):
                parse_ena_source_facts(root, approved)
            deficient = dict(target, fastq_ftp=target['fastq_ftp'].split(';')[0], fastq_md5='a' * 32, fastq_bytes='101')
            write_table(source, list(target), [deficient, sibling]);save_evidence()
            with self.assertRaisesRegex(GateError, 'ambiguous file facts'):
                parse_ena_source_facts(root, approved)
            empty = dict(target, fastq_ftp='', fastq_md5='', fastq_bytes='')
            write_table(source, list(target), [empty, sibling]);save_evidence()
            facts, provenance = parse_ena_source_facts(root, approved)
            self.assertEqual(facts, [])
            self.assertEqual(len(provenance), 1)

    def test_exact_run_and_file_chain_across_archive_families(self):
        for experiment, runs in [('ERX1', ['ERR1', 'ERR2']), ('DRX1', ['DRR1', 'DRR2']),
                                 ('SRX1', ['ERR1', 'ERR2'])]:
            with self.subTest(experiment=experiment, runs=runs), tempfile.TemporaryDirectory() as temporary:
                root = pathlib.Path(temporary)
                records = []
                for run in runs:
                    records.append({'run_accession': run, 'experiment_accession': experiment,
                                    'library_layout': 'PAIRED',
                                    'fastq_ftp': ';'.join(f'ftp.example.invalid/{run}_{mate}.fastq.gz' for mate in (1, 2)),
                                    'fastq_md5': 'a' * 32 + ';' + 'b' * 32,
                                    'fastq_bytes': '101;102'})
                source = root / 'source/ena/read_run.tsv'
                write_table(source, list(records[0]), records)
                evidence = root / 'identity_evidence.tsv'
                write_table(evidence, ['source_system', 'raw_response_path', 'response_sha256'],
                            [{'source_system': 'ENA', 'raw_response_path': source.relative_to(root).as_posix(),
                              'response_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}])
                source_facts, provenance = parse_ena_source_facts(root)
                self.assertEqual({row['srx'] for row in source_facts}, {experiment})
                self.assertEqual(len(source_facts), 4)
                self.assertEqual(provenance[0]['response_sha256'], hashlib.sha256(source.read_bytes()).hexdigest())

                fetched = root / 'fetchngs'
                fetch_records = [dict(record, fastq_1=f'{experiment}_{record["run_accession"]}_1.fastq.gz',
                                      fastq_2=f'{experiment}_{record["run_accession"]}_2.fastq.gz') for record in records]
                sheet = fetched / 'samplesheet/samplesheet.csv'
                write_table(sheet, list(fetch_records[0]), fetch_records, ',')
                write_table(fetched / 'samplesheet/id_mappings.csv', ['run_accession'],
                            [{'run_accession': run} for run in runs], ',')
                for run in runs:
                    # Actual runinfo records contain the experiment's sibling
                    # runs for each submitted run. Preserve that exact set.
                    write_table(fetched / f'metadata/{run}.runinfo_ftp.tsv',
                                ['run_accession', 'experiment_accession'],
                                [{'run_accession': sibling, 'experiment_accession': experiment} for sibling in runs])
                self.assertEqual(parse_resolved_sets(fetched)[0], runs)
                fetched_facts = expected_file_facts(sheet)
                comparisons = compare_file_facts(source_facts, fetched_facts)
                self.assertTrue(all(row['comparison_state'] == 'MATCH' for row in comparisons))
                manifest = [{'gse_accession': 'GSE1', 'gsm_accession': 'GSM1', 'srx_accession': experiment,
                             'srr_accession': run, 'identity_state': 'CONFIRMED', 'approval_state': 'APPROVED'}
                            for run in runs]
                audit = topology_audit_join(manifest, source_facts, fetched_facts, comparisons)
                self.assertTrue(all(row['file_fact_comparison_state'] == 'MATCH' for row in audit))
                wrong = [dict(row, srx_accession='ERX999') for row in manifest]
                self.assertTrue(all('SOURCE_EXPERIMENT_IDENTITY_MISMATCH' in row['reason_codes']
                                    for row in topology_audit_join(wrong, source_facts, fetched_facts, comparisons)))

                trace = root / 'trace.tsv'
                trace_fields = ['task_id', 'hash', 'native_id', 'name', 'status', 'exit', 'attempt']
                trace_rows = [{'task_id': str(i), 'hash': f'work/{i}', 'native_id': str(100 + i),
                               'name': f'NFCORE_FETCHNGS:FETCHNGS:SRA_IDS_TO_RUNINFO ({run})',
                               'status': 'COMPLETED', 'exit': '0', 'attempt': '1'}
                              for i, run in enumerate(runs, 1)]
                write_table(trace, trace_fields, trace_rows)
                self.assertEqual(validate_no_task_retries(trace, runs), [(run, 1) for run in runs])
                with self.assertRaises(TechnicalFailure):
                    validate_no_task_retries(trace, runs[:1])

                # A declared paired source with one remaining physical mate is
                # still incomplete, even if the three arrays agree in length.
                deficient = dict(records[0], fastq_ftp=records[0]['fastq_ftp'].split(';')[0],
                                 fastq_md5='a' * 32, fastq_bytes='101')
                write_table(source, list(deficient), [deficient])
                write_table(evidence, ['source_system', 'raw_response_path', 'response_sha256'],
                            [{'source_system': 'ENA', 'raw_response_path': source.relative_to(root).as_posix(),
                              'response_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}])
                with self.assertRaisesRegex(GateError, 'ambiguous file facts'):
                    parse_ena_source_facts(root)


if __name__ == '__main__':
    unittest.main()
