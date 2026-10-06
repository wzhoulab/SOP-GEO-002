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
        files = {'01_metadata/source/GSE1.soft.gz': soft,
                 '01_metadata/source/sra/GSM1.efetch.xml': unrelated,
                 '01_metadata/source/sra/unrelated-query.efetch.xml': linked,
                 '01_metadata/source/ena/SRX4.experiment.xml': shared_biosample,
                 '01_metadata/sample_metadata.tsv': b'gsm_accession\ttarget\tdisposition\nGSM1\tPOISON\tPOISON\n',
                 '01_metadata/approved_srrs.txt': b'POISON\n',
                 '01_metadata/identity_evidence.tsv': b'source_system\traw_response_path\traw_value\nSOP_GEO_002\t01_metadata/source/sra/POISON.xml\tPOISON\n'}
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

    def test_complete_geo_roster_is_not_silently_narrowed(self):
        entities = ORACLE.soft_entities(gzip.compress(b'^SERIES = GSE1\n!Series_sample_id = GSM1\n!Series_sample_id = GSM2\n^SAMPLE = GSM1\n!Sample_title = present\n'))
        self.assertNotEqual(set(entities['SERIES']['GSE1']['Series_sample_id']), set(entities['SAMPLE']))

if __name__ == '__main__':
    unittest.main()
