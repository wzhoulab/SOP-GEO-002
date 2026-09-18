"""Labeled synthetic diagnostics of the production resolver's exact-link path."""
import csv
import json
import pathlib
import sys
import tempfile
import unittest
import urllib.parse
import xml.etree.ElementTree as ET
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import resolve_identity as resolver
from identity_core import reconcile_identity, resolve_relationship
from delivery_core import validate_approved


def package(experiment="ERX1", run="ERR1", gsm=""):
    return f"""<EXPERIMENT_PACKAGE_SET><EXPERIMENT_PACKAGE>
      <EXPERIMENT accession="{experiment}" alias="{gsm}">
        <TITLE>bulk RNA-seq</TITLE><DESIGN>
          <DESIGN_DESCRIPTION>Current population RNA library</DESIGN_DESCRIPTION>
          <LIBRARY_DESCRIPTOR><LIBRARY_STRATEGY>RNA-Seq</LIBRARY_STRATEGY>
            <LIBRARY_SOURCE>TRANSCRIPTOMIC</LIBRARY_SOURCE>
            <LIBRARY_SELECTION>cDNA</LIBRARY_SELECTION>
            <LIBRARY_LAYOUT><SINGLE/></LIBRARY_LAYOUT>
            <LIBRARY_CONSTRUCTION_PROTOCOL>Cells were harvested and total RNA was extracted.
              Poly(A) RNA was purified; cDNA libraries were constructed and sequenced.</LIBRARY_CONSTRUCTION_PROTOCOL>
          </LIBRARY_DESCRIPTOR></DESIGN>
        <PLATFORM><ILLUMINA><INSTRUMENT_MODEL>Illumina HiSeq 2000</INSTRUMENT_MODEL></ILLUMINA></PLATFORM>
      </EXPERIMENT><SAMPLE accession="SAMEA1"><TITLE>material only</TITLE></SAMPLE>
      <RUN_SET><RUN accession="{run}"><EXPERIMENT_REF accession="{experiment}"/></RUN></RUN_SET>
    </EXPERIMENT_PACKAGE></EXPERIMENT_PACKAGE_SET>""".encode()


class ExactLinkTests(unittest.TestCase):
    def test_library_link_does_not_require_mirrored_gsm(self):
        data = package()
        self.assertEqual(resolver.parse_sra_xml(data, "GSM1"), ([], []))
        experiments, runs = resolver.parse_sra_xml(data, "GSM1", True, linked_experiments=["ERX1"])
        self.assertEqual(experiments[0][0], "ERX1")
        facts = experiments[0][3]
        self.assertEqual(facts["gsm_relationship_basis"], "GEO_EXPERIMENT_RELATION")
        self.assertEqual(facts["title"], "bulk RNA-seq")
        self.assertIn("Current population", facts["description"])
        self.assertIn("Poly(A)", facts["library_prep"])
        self.assertEqual(runs[0][:2], ("ERX1", "ERR1"))
        self.assertEqual(resolver.parse_sra_xml(data, "GSM1", linked_experiments=["ERX2"]), ([], []))

    def test_exact_run_link_can_establish_experiment(self):
        experiments, runs = resolver.parse_sra_xml(package("DRX1", "DRR1"), "GSM1", True, linked_runs=["DRR1"])
        self.assertEqual(experiments[0][3]["gsm_relationship_basis"], "GEO_RUN_RELATION")
        self.assertEqual(runs[0][:2], ("DRX1", "DRR1"))
        self.assertEqual(resolver.parse_sra_xml(package("DRX1", "DRR1"), "GSM1", linked_runs=["DRR2"]), ([], []))

    def test_opposing_parent_is_preserved(self):
        experiments, _ = resolver.parse_sra_xml(package(gsm="GSM2"), "GSM1", True, linked_experiments=["ERX1"])
        facts = experiments[0][3]
        self.assertEqual(facts["asserted_gsm_parents"], ["GSM2"])
        result = reconcile_identity("GSE1", [{"gsm": "GSM1", "eligibility": "ELIGIBLE", "geo_srx": ["ERX1"]}],
                                    {"ERX1": {"sra_srr": ["ERR1"], "technical_facts": [facts],
                                              "asserted_gsm_parents": facts["asserted_gsm_parents"]}})
        self.assertEqual(result["srx_results"]["ERX1"]["state"], "CONFLICT")
        self.assertEqual(result["approved_srrs"], [])

    def test_api_error_is_not_empty_source_proof(self):
        with self.assertRaises(resolver.MetadataRecordError) as caught:
            resolver.parse_sra_xml(b"<EXPERIMENT_PACKAGE_SET><ERROR>not public</ERROR></EXPERIMENT_PACKAGE_SET>", "GSM1")
        self.assertEqual(caught.exception.observation_kind, "NOT_PUBLIC")
        invalid = resolve_relationship({"NCBI_SRA": [], "ENA": []}, {"NCBI_SRA": "INVALID_RESPONSE", "ENA": "SUCCESS"})
        self.assertNotIn("RELATIONSHIP_ABSENT", invalid["reasons"])
        self.assertEqual(invalid["comparison"], "UNRESOLVED_SOURCE")
        positive = resolve_relationship({"NCBI_SRA": [], "ENA": ["ERR1"]}, {"NCBI_SRA": "NOT_PUBLIC", "ENA": "SUCCESS"})
        self.assertEqual(positive["state"], "CONFIRMED")
        self.assertIn("SOURCE_NOT_PUBLIC:NCBI_SRA", positive["reasons"])
        for kind in ('RESTRICTED', 'WITHDRAWN'):
            missing = resolve_relationship({'NCBI_SRA': [], 'ENA': []}, {'NCBI_SRA': kind})
            self.assertNotIn('RELATIONSHIP_ABSENT', missing['reasons'])
            self.assertIn('SOURCE_' + kind + ':NCBI_SRA', missing['reasons'])
            present = resolve_relationship({'NCBI_SRA': [], 'ENA': ['ERR1']}, {'NCBI_SRA': kind})
            self.assertEqual(present['state'], 'CONFIRMED')
            self.assertIn('SOURCE_ASYMMETRY', present['reasons'])
        not_found = resolve_relationship({'NCBI_SRA': [], 'ENA': ['ERR1']}, {'NCBI_SRA': 'PERMANENT_NOT_FOUND'})
        self.assertEqual(not_found['state'], 'CONFIRMED')
        self.assertEqual(not_found['comparison'], 'ASYMMETRIC')

    def test_production_resolver_queries_explicit_link_before_selection(self):
        requested = []

        def get(_client, url):
            requested.append(url)
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if "esearch.fcgi" in url:
                self.assertIn("ERX1[All Fields]", query["term"][0])
                return json.dumps({"esearchresult": {"count": "1", "retstart": "0", "retmax": "1", "idlist": ["11"]}}).encode(), 200
            if "efetch.fcgi" in url:
                return package(), 200
            return b"run_accession\texperiment_accession\tlibrary_strategy\tlibrary_source\tinstrument_model\tlibrary_layout\nERR1\tERX1\tRNA-Seq\tTRANSCRIPTOMIC\tIllumina HiSeq 2000\tSINGLE\n", 200

        with tempfile.TemporaryDirectory() as temporary:
            outdir = pathlib.Path(temporary)
            source = outdir / "source.soft"
            source.write_text("^SERIES = GSE1\n!Series_sample_id = GSM1\n^SAMPLE = GSM1\n!Sample_relation = SRA: ERX1\n")
            resolver.write_tsv(outdir / "sample_metadata.tsv", ["gse_accession", "gsm_accession", "eligibility_state"],
                               [{"gse_accession": "GSE1", "gsm_accession": "GSM1", "eligibility_state": "ELIGIBLE"}])
            resolver.write_tsv(outdir / "metadata_evidence.tsv", ["gsm_accession", "field_name", "value"],
                               [{"gsm_accession": "GSM1", "field_name": "!Sample_relation", "value": "SRA: ERX1"}])
            resolver.write_tsv(outdir / "discovery_summary.tsv", ["run_result", "roster_resolution_state", "source_file"],
                               [{"run_result": "SUCCESS", "roster_resolution_state": "CONFIRMED", "source_file": "source.soft"}])
            with mock.patch.object(resolver.MetadataClient, "get", get), mock.patch.object(resolver, "prompt_selection", return_value={"mode": "ALL", "selected_gsms": ["GSM1"]}):
                self.assertEqual(resolver.resolve("GSE1", outdir), 0)
            self.assertEqual(validate_approved(outdir)["srrs"], ["ERR1"])
            edges = resolver.read_tsv(outdir / "identity_edges.tsv")
            self.assertTrue(any(row["source_system"] == "GEO+NCBI_SRA" and row["target_accession"] == "ERX1" for row in edges))
            evidence = resolver.read_tsv(outdir / "identity_evidence.tsv")
            self.assertTrue(any(row["field_name"] == "library_prep" and "Poly(A)" in row["raw_value"] for row in evidence))
            self.assertEqual(len(requested), 3)

    def test_invalid_search_is_local_and_raw_evidence_survives(self):
        invalid = b'<html>diagnostic invalid ESearch response</html>'

        def get(_client, url):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if 'esearch.fcgi' in url:
                if 'GSM1[All Fields]' in query['term'][0]:
                    return invalid, 200
                return json.dumps({'esearchresult': {'count': '1', 'retstart': '0', 'retmax': '1', 'idlist': ['22']}}).encode(), 200
            if 'efetch.fcgi' in url:
                return package('ERX2', 'ERR2', 'GSM2'), 200
            if url.startswith(resolver.ENA_XML_BASE):
                experiment = ET.fromstring(package()).find('.//EXPERIMENT')
                return b'<EXPERIMENT_SET>' + ET.tostring(experiment) + b'</EXPERIMENT_SET>', 200
            experiment = query['accession'][0]
            run = 'ERR1' if experiment == 'ERX1' else 'ERR2'
            return ('run_accession\texperiment_accession\tlibrary_strategy\tlibrary_source\tinstrument_model\tlibrary_layout\n'
                    f'{run}\t{experiment}\tRNA-Seq\tTRANSCRIPTOMIC\tIllumina HiSeq 2000\tSINGLE\n').encode(), 200

        with tempfile.TemporaryDirectory() as temporary:
            out = pathlib.Path(temporary)
            source = out / 'source.soft'
            source.write_text('^SERIES = GSE1\n!Series_sample_id = GSM1\n!Series_sample_id = GSM2\n'
                              '^SAMPLE = GSM1\n!Sample_relation = SRA: ERX1\n'
                              '^SAMPLE = GSM2\n!Sample_relation = SRA: ERX2\n')
            resolver.write_tsv(out / 'sample_metadata.tsv', ['gse_accession', 'gsm_accession', 'eligibility_state'],
                               [{'gse_accession': 'GSE1', 'gsm_accession': gsm, 'eligibility_state': 'ELIGIBLE'}
                                for gsm in ['GSM1', 'GSM2']])
            rows = []
            for gsm, experiment in [('GSM1', 'ERX1'), ('GSM2', 'ERX2')]:
                for field, value in [('relation', f'SRA: {experiment}'), ('title', 'bulk RNA-seq'),
                                     ('library_source', 'TRANSCRIPTOMIC'), ('library_strategy', 'RNA-Seq'),
                                     ('instrument_model', 'Illumina HiSeq 2000'),
                                     ('extract_protocol_ch1', 'Cells were harvested and total RNA was extracted. '
                                      'Poly(A) RNA was purified; cDNA libraries were constructed and sequenced.')]:
                    rows.append({'gsm_accession': gsm, 'field_name': '!Sample_' + field, 'value': value})
            resolver.write_tsv(out / 'metadata_evidence.tsv', ['gsm_accession', 'field_name', 'value'], rows)
            resolver.write_tsv(out / 'discovery_summary.tsv', ['run_result', 'roster_resolution_state', 'source_file'],
                               [{'run_result': 'SUCCESS', 'roster_resolution_state': 'CONFIRMED', 'source_file': 'source.soft'}])
            with mock.patch.object(resolver.MetadataClient, 'get', get), mock.patch.object(resolver, 'prompt_selection', return_value={'mode': 'ALL', 'selected_gsms': ['GSM1', 'GSM2']}):
                self.assertEqual(resolver.resolve('GSE1', out), 0)
            self.assertEqual(validate_approved(out)['srrs'], ['ERR1', 'ERR2'])
            raw = out / 'source/sra/GSM1.esearch.page0001.json'
            self.assertEqual(raw.read_bytes(), invalid)
            evidence = resolver.read_tsv(out / 'identity_evidence.tsv')
            self.assertTrue(any(row['raw_response_path'] == raw.relative_to(out).as_posix()
                                and row['response_sha256'] == resolver.sha256_bytes(invalid)
                                and row['http_status'] == '200' and row['observation_kind'] == 'INVALID_RESPONSE'
                                for row in evidence))
            self.assertFalse(any(row['source_system'] == 'NCBI_SRA' and row['query_accession'] == 'GSM1'
                                 and row['observation_kind'] == 'ABSENT' for row in evidence))
            self.assertTrue(any(row['source_system'] == 'ENA' and row['field_name'] == 'library_prep'
                                and row['raw_response_path'] == 'source/ena/ERX1.experiment.xml'
                                and 'Poly(A)' in row['raw_value'] for row in evidence))

    def test_search_api_error_is_not_a_zero_count(self):
        data = json.dumps({'error': 'diagnostic upstream error'}).encode()
        with self.assertRaises(resolver.MetadataRecordError) as caught:
            resolver.retrieve_all_sra_uids(mock.Mock(get=mock.Mock(return_value=(data, 200))), 'GSM1')
        self.assertEqual(caught.exception.observation_kind, 'API_ERROR')
        self.assertEqual(caught.exception.response_pages[0]['data'], data)

    def test_official_explicit_experiment_survives_unmatched_gsm_search_phrase(self):
        # Current original bodies, retained separately from synthetic package
        # diagnostics. This checks materialization, not product eligibility.
        fixture = ROOT / 'tests/fixtures/stage_a'
        search = (fixture / 'SRX24646573.esearch.page0001.json').read_bytes()
        xml = (fixture / 'SRX24646573.efetch.xml').read_bytes()
        self.assertEqual(resolver.sha256_bytes(search), 'a1245fe0d0fddad50d18cf37fd871d38671432f17cb69d0970da3d939b3da00a')
        self.assertEqual(resolver.sha256_bytes(xml), '944b8f2310aa44acb493c3efb0ee5de43d54ad59a797bc8b49b5689f3eef4f14')
        query, ids, pages = resolver.retrieve_all_sra_uids(mock.Mock(get=mock.Mock(return_value=(search, 200))),
                                                         'GSM8288773', linked_accessions=['SRX24646573'])
        self.assertIn('SRX24646573[All Fields]', query)
        self.assertEqual(ids, ['32965453'])
        self.assertEqual(pages[0]['data'], search)
        self.assertTrue(json.loads(search)['esearchresult']['errorlist']['phrasesnotfound'])
        experiments, runs = resolver.parse_sra_xml(xml, 'GSM8288773', True, linked_experiments=['SRX24646573'])
        self.assertEqual([row[0] for row in experiments], ['SRX24646573'])
        facts = experiments[0][3]
        self.assertEqual(facts['gsm_relationship_basis'], 'GEO_EXPERIMENT_RELATION')
        self.assertEqual(facts['asserted_gsm_parents'], [])
        self.assertEqual(facts['library_source'], 'TRANSCRIPTOMIC SINGLE CELL')
        self.assertIn('single cell', facts['title'])
        self.assertEqual(facts['description'], 'Single cell RNA-seq (10X Genomics)')
        self.assertEqual([row[:2] for row in runs], [('SRX24646573', 'SRR29122718')])

    def test_official_ena_detail_is_matched_and_materialized(self):
        data = (ROOT / 'tests/fixtures/stage_a/SRX24646573.ena.experiment.xml').read_bytes()
        self.assertEqual(resolver.sha256_bytes(data), '6502399992d7e2d307dd91fac957fbd49eb60151a1cd38b24c1120f53a15d1cf')
        facts = resolver.parse_ena_experiment_xml(data, 'SRX24646573')
        self.assertEqual(len(facts), 1)
        self.assertEqual(facts[0]['library_source'], 'TRANSCRIPTOMIC SINGLE CELL')
        self.assertEqual(facts[0]['description'], 'Single cell RNA-seq (10X Genomics)')
        self.assertEqual(facts[0]['instrument_model'], 'Illumina NovaSeq 6000')
        self.assertEqual(facts[0]['asserted_gsm_parents'], [])
        with self.assertRaises(resolver.MetadataRecordError):
            resolver.parse_ena_experiment_xml(data, 'SRX1')
        with self.assertRaises(resolver.MetadataRecordError):
            resolver.parse_ena_experiment_xml(b'<html>diagnostic bad response</html>', 'SRX1')
        self.assertEqual(resolver.parse_ena_experiment_xml(b'<EXPERIMENT_SET/>', 'SRX1'), [])

    def test_ena_detail_records_keep_their_original_position_and_parent_claim(self):
        data = b'<EXPERIMENT_SET><EXPERIMENT accession="ERX2"/><EXPERIMENT accession="ERX1" alias="GSM2"/></EXPERIMENT_SET>'
        fact = resolver.parse_ena_experiment_xml(data, 'ERX1')[0]
        self.assertEqual(fact['provenance']['record_index'], 2)
        self.assertEqual(fact['asserted_gsm_parents'], ['GSM2'])


if __name__ == "__main__":
    unittest.main()
