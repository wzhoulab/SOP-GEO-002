"""Oracle inputs must use explicit source identity, never product judgments."""
import hashlib
import importlib.util
import io
import pathlib
import tarfile
import tempfile
import unittest
import gzip

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('reference_inputs', ROOT / 'validation/reference_inputs.py')
ORACLE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ORACLE)

class IndependentSourceInputs(unittest.TestCase):
    def test_explicit_relationships_and_poisoned_product_judgments(self):
        soft = gzip.compress(b'^SERIES = GSE1\n!Series_sample_id = GSM1\n^SAMPLE = GSM1\n!Sample_title = source title\n!Sample_contact_email = private@example.invalid\n!Sample_relation = SRA: https://www.ncbi.nlm.nih.gov/sra?term=SRX1\n')
        unrelated = b'<EXPERIMENT_PACKAGE_SET><EXPERIMENT_PACKAGE><EXPERIMENT accession="SRX2"><DESIGN><SAMPLE_DESCRIPTOR><IDENTIFIERS><EXTERNAL_ID namespace="GEO">GSM2</EXTERNAL_ID></IDENTIFIERS></SAMPLE_DESCRIPTOR></DESIGN></EXPERIMENT></EXPERIMENT_PACKAGE></EXPERIMENT_PACKAGE_SET>'
        linked = b'<EXPERIMENT_PACKAGE_SET><EXPERIMENT_PACKAGE><EXPERIMENT accession="SRX3"><DESIGN><SAMPLE_DESCRIPTOR><IDENTIFIERS><EXTERNAL_ID namespace="GEO">GSM1</EXTERNAL_ID></IDENTIFIERS></SAMPLE_DESCRIPTOR><LIBRARY_DESCRIPTOR><LIBRARY_CONSTRUCTION_PROTOCOL>Source protocol only</LIBRARY_CONSTRUCTION_PROTOCOL></LIBRARY_DESCRIPTOR></DESIGN></EXPERIMENT></EXPERIMENT_PACKAGE></EXPERIMENT_PACKAGE_SET>'
        shared_biosample = b'<EXPERIMENT accession="SRX4"><DESIGN><SAMPLE_DESCRIPTOR><IDENTIFIERS><EXTERNAL_ID namespace="BioSample">GSM1</EXTERNAL_ID></IDENTIFIERS></SAMPLE_DESCRIPTOR></DESIGN></EXPERIMENT>'
        provenance = ('source_system\traw_response_path\traw_value\tsource_url_or_parameters\tretrieval_utc\tresponse_sha256\thttp_status\n'
                      'SOP_GEO_002\t01_metadata/source/sra/POISON.xml\tPOISON\t\t\t\t\n'
                      'GEO\tsource/GSE1.soft.gz\tGSM1\thttps://ftp.ncbi.nlm.nih.gov/geo/series/GSEnnn/GSE1/soft/GSE1_family.soft.gz\t2026-10-06T00:00:00Z\t' + hashlib.sha256(soft).hexdigest() + '\t200\n').encode()
        files = {'01_metadata/source/GSE1.soft.gz': soft,
                 '01_metadata/source/sra/GSM1.efetch.xml': unrelated,
                 '01_metadata/source/sra/unrelated-query.efetch.xml': linked,
                 '01_metadata/source/ena/SRX4.experiment.xml': shared_biosample,
                 '01_metadata/sample_metadata.tsv': b'gsm_accession\ttarget\tdisposition\nGSM1\tPOISON\tPOISON\n',
                 '01_metadata/approved_srrs.txt': b'POISON\n',
                 '01_metadata/identity_evidence.tsv': provenance}
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            archive = root / 'invocation.tar.gz'
            with tarfile.open(archive, 'w:gz') as handle:
                for path, data in files.items():
                    member = tarfile.TarInfo('candidate/' + path)
                    member.size = len(data)
                    handle.addfile(member, io.BytesIO(data))
            execution = {'raw_archive': archive.name, 'raw_archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                         'started_utc': 'start', 'ended_utc': 'end'}
            members, accounting = ORACLE.extract('GSE1', execution, root)
        self.assertEqual({row['srx_accession'] for row in members}, {'SRX1', 'SRX3'})
        self.assertEqual(accounting['geo_roster_count'], 1)
        self.assertNotIn('POISON', str(members))
        self.assertNotIn('private@example.invalid', str(members))
        self.assertEqual(members[1]['official_experiment_facts'][0]['facts']['library_construction_protocol'], 'Source protocol only')
        self.assertEqual(members[0]['geo_source']['official_retrieval_provenance'][0]['retrieval_utc'], '2026-10-06T00:00:00Z')
        self.assertEqual(members[0]['geo_source']['official_retrieval_provenance'][0]['response_sha256'], hashlib.sha256(soft).hexdigest())

    def test_conflicting_explicit_geo_parent_is_preserved(self):
        soft = gzip.compress(b'^SERIES = GSE1\n!Series_sample_id = GSM1\n^SAMPLE = GSM1\n!Sample_relation = SRA: https://www.ncbi.nlm.nih.gov/sra?term=SRX1\n')
        xml = b'<EXPERIMENT accession="SRX1"><IDENTIFIERS><EXTERNAL_ID namespace="GEO">GSM2</EXTERNAL_ID></IDENTIFIERS></EXPERIMENT>'
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            archive = root / 'invocation.tar.gz'
            with tarfile.open(archive, 'w:gz') as handle:
                for path, data in {'GSE1.soft.gz': soft, 'sra/SRX1.xml': xml}.items():
                    member = tarfile.TarInfo('candidate/01_metadata/source/' + path)
                    member.size = len(data)
                    handle.addfile(member, io.BytesIO(data))
            execution = {'raw_archive': archive.name, 'raw_archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                         'started_utc': 'start', 'ended_utc': 'end'}
            members, _ = ORACLE.extract('GSE1', execution, root)
        self.assertEqual(members[0]['srx_accession'], 'SRX1')
        self.assertEqual(members[0]['source_limitations'][0]['limitation'], 'CONTRADICTORY_EXPLICIT_EXPERIMENT_GEO_PARENT')
        self.assertEqual(members[0]['source_limitations'][0]['asserted_geo_ids'], ['GSM2'])

    def test_complete_geo_roster_is_not_silently_narrowed(self):
        soft = gzip.compress(b'^SERIES = GSE1\n!Series_sample_id = GSM1\n!Series_sample_id = GSM2\n^SAMPLE = GSM1\n!Sample_title = present\n')
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            archive = root / 'invocation.tar.gz'
            with tarfile.open(archive, 'w:gz') as handle:
                member = tarfile.TarInfo('candidate/01_metadata/source/GSE1.soft.gz')
                member.size = len(soft)
                handle.addfile(member, io.BytesIO(soft))
            execution = {'raw_archive': archive.name, 'raw_archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                         'started_utc': 'start', 'ended_utc': 'end'}
            with self.assertRaisesRegex(ValueError, 'complete roster differs'):
                ORACLE.extract('GSE1', execution, root)

    def test_package_sample_position_cannot_override_explicit_descriptor(self):
        soft = gzip.compress(b'^SERIES = GSE1\n!Series_sample_id = GSM1\n^SAMPLE = GSM1\n')
        xml = b'<EXPERIMENT_PACKAGE_SET><EXPERIMENT_PACKAGE><EXPERIMENT accession="SRX1"><DESIGN><SAMPLE_DESCRIPTOR accession="SRS1"/></DESIGN></EXPERIMENT><SAMPLE accession="SRS2"><IDENTIFIERS><EXTERNAL_ID namespace="GEO">GSM1</EXTERNAL_ID></IDENTIFIERS></SAMPLE></EXPERIMENT_PACKAGE></EXPERIMENT_PACKAGE_SET>'
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            archive = root / 'invocation.tar.gz'
            with tarfile.open(archive, 'w:gz') as handle:
                for path, data in {'GSE1.soft.gz': soft, 'sra/query.xml': xml}.items():
                    member = tarfile.TarInfo('candidate/01_metadata/source/' + path)
                    member.size = len(data)
                    handle.addfile(member, io.BytesIO(data))
            execution = {'raw_archive': archive.name, 'raw_archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                         'started_utc': 'start', 'ended_utc': 'end'}
            members, _ = ORACLE.extract('GSE1', execution, root)
        self.assertEqual([row['srx_accession'] for row in members], [''])

    def test_exactly_bound_sample_scientific_declaration_is_available_to_review(self):
        soft = gzip.compress(b'^SERIES = GSE1\n!Series_sample_id = GSM1\n^SAMPLE = GSM1\n!Sample_organism_ch1 = Mus musculus\n')
        xml = b'<EXPERIMENT_PACKAGE_SET><EXPERIMENT_PACKAGE><EXPERIMENT accession="SRX1"><DESIGN><SAMPLE_DESCRIPTOR accession="SRS1"/></DESIGN></EXPERIMENT><SAMPLE accession="SRS1"><IDENTIFIERS><EXTERNAL_ID namespace="GEO">GSM1</EXTERNAL_ID></IDENTIFIERS><SAMPLE_ATTRIBUTES><SAMPLE_ATTRIBUTE><TAG>cell_count</TAG><VALUE>1</VALUE></SAMPLE_ATTRIBUTE><SAMPLE_ATTRIBUTE><TAG>genotype</TAG><VALUE>YTH-APOBEC</VALUE></SAMPLE_ATTRIBUTE><SAMPLE_ATTRIBUTE><TAG>fraction</TAG><VALUE>heavy polysome</VALUE></SAMPLE_ATTRIBUTE><SAMPLE_ATTRIBUTE><TAG>contact_email</TAG><VALUE>private@example.invalid</VALUE></SAMPLE_ATTRIBUTE></SAMPLE_ATTRIBUTES></SAMPLE></EXPERIMENT_PACKAGE></EXPERIMENT_PACKAGE_SET>'
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            archive = root / 'invocation.tar.gz'
            with tarfile.open(archive, 'w:gz') as handle:
                for path, data in {'GSE1.soft.gz': soft, 'sra/query.xml': xml}.items():
                    member = tarfile.TarInfo('candidate/01_metadata/source/' + path)
                    member.size = len(data)
                    handle.addfile(member, io.BytesIO(data))
            execution = {'raw_archive': archive.name, 'raw_archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                         'started_utc': 'start', 'ended_utc': 'end'}
            members, _ = ORACLE.extract('GSE1', execution, root)
        self.assertEqual(members[0]['srx_accession'], 'SRX1')
        self.assertEqual(members[0]['geo_member_fields']['Sample_organism_ch1'], ['Mus musculus'])
        sample = members[0]['official_experiment_facts'][0]['facts']['explicitly_linked_sample']
        self.assertEqual(sample['sample_accession'], 'SRS1')
        self.assertEqual(sample['scientific_attributes'], [{'tag': 'cell_count', 'value': '1'},
                                                        {'tag': 'genotype', 'value': 'YTH-APOBEC'},
                                                        {'tag': 'fraction', 'value': 'heavy polysome'}])
        self.assertNotIn('private@example.invalid', str(members))

if __name__ == '__main__':
    unittest.main()
