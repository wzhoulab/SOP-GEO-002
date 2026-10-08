"""Original-metadata scientific regressions; altered inputs are diagnostics.

Source bodies come from the verified audit and recorded current GEO retrievals.
Tests exercise the
product R parser and the product Python scientific/source functions; they do
not import survey code or claim command/acquisition acceptance.
"""
import csv
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from copy import deepcopy

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'python'))
from geo_eligibility import assess_current_library, classify_object, match_text
from resolve_identity import geo_scientific_sources, parse_ena_experiment_xml, parse_sra_xml, read_tsv
from identity_core import reconcile_identity

FIXTURES = ROOT / 'tests/fixtures/stage_a/member_scope'


class OriginalMemberScience(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.out = pathlib.Path(cls.temporary.name)
        # Use the actual GEO-002 parser for all member input fields.
        code = '''source('R/eligibility.R'); source('R/geo_discovery.R')
args <- commandArgs(trailingOnly=TRUE)
for (path in list.files(args[1], pattern='_family.soft.gz$', full.names=TRUE)) {
 gse <- sub('_family.soft.gz$', '', basename(path))
 parsed <- parse_soft(read_soft_lines(path),gse)
 write_tsv(parsed$evidence,file.path(args[2],paste0(gse,'.evidence.tsv')))
 if (gse == 'GSE268256') {
   parsed$evidence_path <- path
   write_tsv(make_sample_metadata(parsed$evidence,gse,parsed$roster,'',parsed),file.path(args[2],'GSE268256.metadata.tsv'))
 }
}
'''
        subprocess.run(['Rscript', '-e', code, str(FIXTURES), str(cls.out)], cwd=ROOT, check=True, capture_output=True, text=True)
        cls.sources = {}
        for path in FIXTURES.glob('*_family.soft.gz'):
            gse = path.name.split('_')[0]
            cls.sources[gse] = geo_scientific_sources(path, read_tsv(cls.out / (gse + '.evidence.tsv')), str(path))

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def evaluate(self, gse, gsm):
        return assess_current_library(gsm, self.sources[gse][gsm])

    def test_mixed_methods_keep_bulk_and_exclude_cell(self):
        for gse, expected in [('GSE174367', (191, 39)), ('GSE244849', (4, 3)),
                              ('GSE199157', (12, 2)), ('GSE268256', (16, 1)), ('GSE304998', (24, 47))]:
            with self.subTest(gse=gse):
                counts = Counter(self.evaluate(gse, gsm)[0]['eligibility_state'] for gsm in self.sources[gse])
                self.assertEqual((counts['ELIGIBLE'], counts['NOT_ELIGIBLE']), expected)
                self.assertEqual(counts['REVIEW_REQUIRED'], 0)
        r_metadata = read_tsv(self.out / 'GSE268256.metadata.tsv')
        self.assertEqual(Counter(row['eligibility_state'] for row in r_metadata), {'ELIGIBLE': 16, 'NOT_ELIGIBLE': 1})
        # GEO's snRNA identity is definite, but its generic current kit does
        # not borrow conventional-task proof from the sibling bulk SMARTer kit.
        # ATAC retains its own non-RNA task independently of cell identity.
        axes = Counter(tuple(self.evaluate('GSE174367', gsm)[1][axis]['state']
                             for axis in ['observation', 'task', 'technology'])
                       for gsm in self.sources['GSE174367'])
        self.assertEqual(axes, {('bulk', 'target_transcriptome', 'short'): 191,
                                ('cell_resolved', 'unknown', 'short'): 19,
                                ('cell_resolved', 'non_rna_task', 'short'): 20})

    def test_snrna_task_does_not_borrow_bulk_kit(self):
        gsm = next(g for g, sources in self.sources['GSE174367'].items()
                   if any('snrna' in value.lower() for value in sources[0][2]['title']))
        original = self.sources['GSE174367'][gsm]
        removed = deepcopy(original)
        # Explicit diagnostic deletion of the sibling preparation only.
        for field, values in removed[0][2].items():
            removed[0][2][field] = [re.sub(r'(?:and )?SMARTer[^,.;]*for bulk RNA-seq', '', value, flags=re.I)
                                      for value in values]
        for sources in [original, removed]:
            assessment, classification = assess_current_library(gsm, sources)
            self.assertEqual(assessment['eligibility_state'], 'NOT_ELIGIBLE')
            self.assertEqual(classification['observation']['state'], 'cell_resolved')
            self.assertEqual(classification['task']['state'], 'unknown')
            self.assertFalse(any('SMARTer' in evidence['value'] and evidence['rule_id'] == 'TASK_BROAD_PURPOSE_V1'
                                 for evidence in classification['task']['evidence']))
        added = deepcopy(original)
        # Positive diagnostic: an explicitly current conventional preparation
        # can qualify the task while the actual nucleus unit stays excluded.
        added[0][2]['extract_protocol_ch1'].append(
            'For snRNA-seq, sequencing libraries were prepared using SMARTer Stranded Total RNA-Seq following manufacturer protocols.')
        _, classification = assess_current_library(gsm, added)
        self.assertEqual(classification['task']['state'], 'target_transcriptome')
        self.assertEqual(classification['observation']['state'], 'cell_resolved')

    def test_sorting_one_cell_does_not_borrow_bulk(self):
        current = self.sources['GSE281286']
        singles = [(gsm, sources) for gsm, sources in current.items()
                   if 'number of_cells_sorted: 1' in sources[0][2].get('characteristics_ch1', [])]
        self.assertEqual(len(singles), 761)
        for gsm, sources in singles:
            assessment, classification = assess_current_library(gsm, sources)
            self.assertEqual(assessment['eligibility_state'], 'NOT_ELIGIBLE')
            self.assertEqual(classification['observation']['state'], 'cell_resolved')
            self.assertFalse(any('bulk' in evidence['value'].lower() for evidence in classification['observation']['evidence']))
        populations = [(gsm, sources) for gsm, sources in current.items()
                       if any(value.startswith('number of_cells_sorted: ') and float(value.split(':')[1]) > 1
                              for value in sources[0][2].get('characteristics_ch1', []))]
        self.assertEqual(len(populations), 24)
        for gsm, sources in populations:
            # Their own counts prove a different input; the shared methods do
            # not independently assign a current conventional workflow.
            assessment, classification = assess_current_library(gsm, sources)
            self.assertEqual(assessment['eligibility_state'], 'REVIEW_REQUIRED')
            self.assertEqual(classification['task']['state'], 'unknown')
            self.assertEqual(classification['observation']['state'], 'unknown')
        for gsm in ['GSM8617779', 'GSM8617780']:
            self.assertEqual(self.evaluate('GSE281286', gsm)[1]['observation']['state'], 'cell_resolved')
            self.assertEqual(self.evaluate('GSE281286', gsm)[0]['eligibility_state'], 'NOT_ELIGIBLE')
        # Other roles require their own process; this test does not promote them.
        self.assertEqual(self.evaluate('GSE224704', next(iter(self.sources['GSE224704'])))[0]['eligibility_state'], 'ELIGIBLE')

    def test_generic_title_and_mirror_do_not_delete_bulk_method(self):
        sources = deepcopy(self.sources['GSE199157']['GSM5965476'])
        _, baseline = assess_current_library('GSM5965476', sources)
        sources[0][2]['title'].append('GSM5965476: iko-c-m1; Mus musculus; RNA-Seq')
        _, changed = assess_current_library('GSM5965476', sources + sources)
        self.assertEqual(changed['observation']['state'], 'bulk')
        original_clauses = {e['value'] for e in baseline['observation']['evidence'] if e['field'] == 'extract_protocol_ch1'}
        self.assertTrue(original_clauses)
        self.assertTrue(original_clauses.issubset({e['value'] for e in changed['observation']['evidence']}))
        self.assertFalse(any(e['source'] == 'UNATTRIBUTED_IMPLEMENTATION_ERROR'
                             for axis in ['observation', 'task', 'technology'] for e in changed[axis]['evidence']))

    def test_name_matching_and_clause_attribution_share_normalization(self):
        for gsm, sources in self.sources['GSE244849'].items():
            assessment, classification = assess_current_library(gsm, sources)
            for raw in sources[0][2]['title']:
                self.assertEqual(match_text(raw), match_text(match_text(raw)))
            for axis in ['observation', 'task', 'technology']:
                for evidence in classification[axis]['evidence']:
                    self.assertNotEqual(evidence['source'], 'UNATTRIBUTED_IMPLEMENTATION_ERROR')
                    self.assertTrue(evidence['evidence_paths'])

    def test_merged_prefix_and_postfix_methods_keep_current_kit(self):
        path = FIXTURES / 'SRX10859655.efetch.xml'
        experiments, _ = parse_sra_xml(path.read_bytes(), 'GSM5292877', include_technical=True,
                                      linked_experiments=['SRX10859655'])
        original = next(row[3] for row in experiments if row[0] == 'SRX10859655')
        original['provenance']['evidence_path'] = str(path)
        variants = [original]
        # Diagnostic equivalent wording of the explicitly sibling kits must
        # not make them current bulk evidence merely because fields merged.
        diagnostic = deepcopy(original)
        diagnostic['library_prep'] = diagnostic['library_prep'].replace(
            '10x genomics Chromium Single Cell ATAC platform (V1)',
            'single-cell ATAC sequencing libraries for snATAC-seq').replace(
            '10x genomics chromium V3 for snRNA-seq',
            'single-nucleus RNA sequencing libraries for snRNA-seq')
        variants.append(diagnostic)
        split = deepcopy(diagnostic)
        prefix, kits = split['library_prep'].split('Libraries were prepared using', 1)
        split['library_prep'] = [prefix, 'Libraries were prepared using' + kits]
        variants.append(split)
        for variant in variants:
            assessment, classification = assess_current_library('SRX10859655', [('NCBI_SRA', str(path), variant)])
            self.assertEqual(assessment['eligibility_state'], 'ELIGIBLE')
            self.assertEqual(classification['observation']['state'], 'bulk')
            for axis in ['observation', 'task', 'technology']:
                for evidence in classification[axis]['evidence']:
                    self.assertNotEqual(evidence['source'], 'UNATTRIBUTED_IMPLEMENTATION_ERROR')
            fragments = [e['value'] for e in classification['observation']['evidence']
                         if e['field'] == 'library_construction_protocol']
            self.assertTrue(any('SMARTer' in value and 'for bulk RNA-seq' in value for value in fragments))
            self.assertFalse(any('10x' in value or 'snATAC' in value or 'single-cell ATAC' in value
                                 or 'single-nucleus RNA' in value for value in fragments))

    def test_exact_opposing_experiment_still_conflicts(self):
        data = (FIXTURES / 'ena_representatives.xml').read_bytes()
        fact = parse_ena_experiment_xml(data, 'SRX30239947')[0]
        sources = self.sources['GSE306885']['GSM9211286'] + [('ENA', 'ena_representatives.xml', fact)]
        assessment, classification = assess_current_library('GSM9211286', sources)
        self.assertEqual(classification['observation']['state'], 'conflict')
        self.assertEqual(assessment['eligibility_state'], 'REVIEW_REQUIRED')

    def test_capture_input_cell_and_unassigned_neighbors(self):
        counts = Counter(self.evaluate('GSE279471', gsm)[0]['eligibility_state'] for gsm in self.sources['GSE279471'])
        self.assertEqual(counts, {'ELIGIBLE': 6, 'NOT_ELIGIBLE': 12})
        self.assertTrue(any(self.evaluate('GSE239892', gsm)[0]['eligibility_state'] == 'REVIEW_REQUIRED' for gsm in self.sources['GSE239892']))
        for gse in ['GSE181437','GSE190646','GSE250483']:
            self.assertFalse(any(self.evaluate(gse, gsm)[0]['eligibility_state'] == 'ELIGIBLE' for gsm in self.sources[gse]))

    def test_original_capture_process_and_ordinary_input_roles(self):
        for gsm in ['GSM6219624', 'GSM6219626']:
            assessment, classification = self.evaluate('GSE205710', gsm)
            self.assertEqual(classification['task']['category'], 'rna_immunoprecipitation')
            self.assertEqual(assessment['eligibility_state'], 'NOT_ELIGIBLE')
            self.assertTrue(any('protein pulldown' in e['value'] for e in classification['task']['evidence']))
        for gsm in ['GSM6219623', 'GSM6219625']:
            self.assertEqual(self.evaluate('GSE205710', gsm)[1]['task']['state'], 'unknown')
        for gsm in ['GSM7707570', 'GSM7707571']:
            sources = deepcopy(self.sources['GSE219213'][gsm])
            # Controlled label removal; actual probe process remains decisive.
            for field in ['library_strategy', 'title', 'data_processing']:
                sources[0][2][field] = [re.sub(r'\bRIP[- ]?Seq\b', '', v, flags=re.I)
                                         for v in sources[0][2].get(field, [])]
            sources[0][2].setdefault('characteristics_ch1', []).append('antibody: none')
            assessment, classification = assess_current_library(gsm, sources)
            self.assertEqual(classification['task']['category'], 'targeted_rna')
            self.assertEqual(assessment['eligibility_state'], 'NOT_ELIGIBLE')
            self.assertTrue(any('hybridized' in e['value'] for e in classification['task']['evidence']))
        for n in range(7865225, 7865231):
            self.assertEqual(self.evaluate('GSE246224', 'GSM'+str(n))[1]['task']['category'], 'targeted_rna')
        for gsm in ['GSM7865223', 'GSM7865224']:
            self.assertEqual(self.evaluate('GSE246224', gsm)[1]['task']['state'], 'unknown')
        counts = Counter(self.evaluate('GSE244473', gsm)[0]['eligibility_state'] for gsm in self.sources['GSE244473'])
        self.assertEqual(counts, {'ELIGIBLE': 13, 'NOT_ELIGIBLE': 42})
        self.assertEqual(self.evaluate('GSE244473', 'GSM7836918')[1]['task']['state'], 'non_rna_task')

    def test_original_modification_controls_and_ordinary_construction(self):
        for gsm, category in [('GSM5365385', 'synthetic_rna_control'), ('GSM5365386', 'rna_modification_ip'),
                              ('GSM5365409', 'rna_modification_enzymatic'), ('GSM5365413', 'rna_modification_chemical')]:
            self.assertEqual(self.evaluate('GSE151028', gsm)[1]['task']['category'], category)
        self.assertEqual(self.evaluate('GSE151028', 'GSM5365450')[1]['task']['state'], 'unknown')
        for gsm in ['GSM5365389', 'GSM5365381']:
            self.assertEqual(self.evaluate('GSE151028', gsm)[0]['eligibility_state'], 'ELIGIBLE')
        for gse in ['GSE309246', 'GSE335924']:
            for gsm in self.sources[gse]:
                self.assertEqual(self.evaluate(gse, gsm)[0]['eligibility_state'], 'ELIGIBLE')
        for phrase in ['Poly(A) RNA was enriched with oligo-dT probes and magnetic beads.',
                       'rRNA was depleted by probe hybridization and RNase H digestion.',
                       'Barcoded adapters were ligated and the library was purified with AMPure beads.']:
            sources = deepcopy(self.sources['GSE169283']['GSM6738012'])
            sources[0][2]['extract_protocol_ch1'].append(phrase)
            self.assertEqual(assess_current_library('GSM6738012', sources)[0]['eligibility_state'], 'ELIGIBLE')

    def test_genomic_dna_cleanup_does_not_turn_rna_library_into_dna_assay(self):
        rna = {'title': ['Bulk RNA-seq'], 'source_name_ch1': ['cultured cells'],
               'library_strategy': ['RNA-Seq'], 'library_source': ['TRANSCRIPTOMIC'],
               'instrument_model': ['Illumina NovaSeq X Plus'],
               'extract_protocol_ch1': [
                   'Total RNA was extracted from cell pellets. RNA was extracted with the RNeasy '
                   'mini purification kit and TURBO DNase was added to remove genomic DNA '
                   'contamination Libraries were prepped using the TruSeq Stranded mRNA kit and sequenced.']}
        assessment, classification = assess_current_library('SRX_RNA_DIAGNOSTIC',
            [('NCBI_SRA', 'retained SRA protocol diagnostic', rna)])
        self.assertEqual(assessment['eligibility_state'], 'ELIGIBLE')
        self.assertEqual(classification['task']['state'], 'target_transcriptome')
        dna = {'title': ['Whole-genome sequencing'], 'source_name_ch1': ['cultured cells'],
               'library_strategy': ['WGS'], 'library_source': ['GENOMIC'],
               'molecule_ch1': ['genomic DNA'], 'instrument_model': ['Illumina NovaSeq'],
               'extract_protocol_ch1': [
                   'Genomic DNA was extracted, fragmented, and adapter-ligated libraries '
                   'were prepared for genome sequencing.']}
        assessment, classification = assess_current_library('SRX_DNA_DIAGNOSTIC',
            [('NCBI_SRA', 'genomic DNA library diagnostic', dna)])
        self.assertEqual(assessment['eligibility_state'], 'NOT_ELIGIBLE')
        self.assertEqual(classification['task']['category'], 'genomic_dna')

    def test_3seq_is_an_end_tag_task(self):
        fields = {'title': ['FFPE breast RNA-Seq'],
                  'source_name_ch1': ['breast tissue'],
                  'characteristics_ch1': ['experiment type: 3SEQ'],
                  'library_strategy': ['RNA-Seq'],
                  'library_source': ['TRANSCRIPTOMIC'],
                  'instrument_model': ['Illumina Genome Analyzer IIx'],
                  'extract_protocol_ch1': [
                      "3SEQ: isolation of the 3' ends of mRNA was achieved with oligo(dT) selection."]}
        assessment, classification = assess_current_library(
            'GSM_3SEQ_DIAGNOSTIC', [('GEO', '3seq diagnostic', fields)])
        self.assertEqual(classification['task']['state'], 'other_bulk_rna_task')
        self.assertEqual(classification['task']['category'], 'end_tag')
        self.assertEqual(assessment['eligibility_state'], 'NOT_ELIGIBLE')

    def test_quantseq_fwd_is_an_end_tag_task(self):
        fields = {'title': ['Kidney RNA-Seq'], 'source_name_ch1': ['kidney'],
                  'library_strategy': ['RNA-Seq'], 'library_source': ['TRANSCRIPTOMIC'],
                  'instrument_model': ['Illumina NextSeq 2000'],
                  'extract_protocol_ch1': [
                      'Bulk RNA-seq was performed using QuantSeq FWD chemistry (Lexogen).']}
        assessment, classification = assess_current_library(
            'GSM_QUANTSEQ_DIAGNOSTIC', [('GEO', 'QuantSeq diagnostic', fields)])
        self.assertEqual(classification['task']['state'], 'other_bulk_rna_task')
        self.assertEqual(classification['task']['category'], 'end_tag')
        self.assertEqual(assessment['eligibility_state'], 'NOT_ELIGIBLE')

    def test_precise_cell_facts_correct_a_determinate_preliminary_result(self):
        gsm='GSM8288773'
        fact=parse_ena_experiment_xml((ROOT/'tests/fixtures/stage_a/SRX24646573.ena.experiment.xml').read_bytes(),'SRX24646573')[0]
        # Deliberately wrong preliminary label is a diagnostic of call order.
        result=reconcile_identity('GSE268256',[{'gsm':gsm,'eligibility':'ELIGIBLE','geo_srx':['SRX24646573'],
                                   'scientific_sources':self.sources['GSE268256'][gsm]}],
                                  {'SRX24646573':{'ena_srr':['SRR29122718'],'technical_facts':[fact]}}, [],'NONE')
        self.assertEqual(result['gsm_results'][gsm]['eligibility'],'NOT_ELIGIBLE')
        self.assertEqual(result['approved_srrs'],[])
        self.assertEqual(result['srx_results']['SRX24646573']['scientific_classification']['observation']['state'],'cell_resolved')

    def test_specific_current_read_conflict_and_sibling_scope(self):
        # Synthetic method variations test ownership, not an official dataset.
        fields = {'title': ['Bulk RNA-seq'], 'source_name_ch1': ['cultured cells'],
                  'extract_protocol_ch1': ['Total RNA was extracted from cell pellets. '
                      'Poly(A) RNA was selected and reverse transcribed into cDNA libraries. '
                      'Libraries were sequenced on NovaSeq.'],
                  'library_strategy': ['RNA-Seq'], 'instrument_model': ['Illumina NovaSeq 6000']}
        def evaluate(extra):
            varied = deepcopy(fields)
            varied['extract_protocol_ch1'].append(extra)
            return assess_current_library('DIAGNOSTIC', [('GEO', 'synthetic diagnostic', varied)])
        self.assertEqual(evaluate('Illumina cleanup reagents were used.')[0]['eligibility_state'], 'ELIGIBLE')
        assessment, classification = evaluate('This library was sequenced on MinION.')
        self.assertEqual(classification['technology']['state'], 'conflict')
        self.assertEqual(assessment['eligibility_state'], 'REVIEW_REQUIRED')
        assessment, classification = evaluate('For scRNA-seq, libraries were sequenced on MinION. '
                                             'For bulk RNA-seq, libraries were sequenced on NovaSeq.')
        self.assertEqual(classification['technology']['state'], 'short')
        self.assertEqual(assessment['eligibility_state'], 'ELIGIBLE')
        # An SRA protocol can concatenate short-read and Iso-Seq methods. The
        # Illumina sequencing statement does not assert PacBio for this SRX.
        assessment, classification = evaluate(
            'Sequencing was performed on an Illumina HiSeq 2500 using paired-end cDNA '
            'RNA isolated for full-length SMRT Iso-Seq sequencing.')
        self.assertEqual(classification['technology']['state'], 'short')
        self.assertEqual(assessment['eligibility_state'], 'ELIGIBLE')

    def test_r_python_transport_retains_quoted_original_fields(self):
        raw = 'RNA was extracted from cell pellets using the "total RNA" kit.'
        code = '''source('R/eligibility.R'); source('R/geo_discovery.R')
args <- commandArgs(trailingOnly=TRUE)
write_tsv(data.frame(field_name='extract_protocol_ch1',value=args[2]),args[1])
'''
        path = self.out / 'quoted-diagnostic.tsv'
        subprocess.run(['Rscript', '-e', code, str(path), raw], cwd=ROOT, check=True, capture_output=True)
        self.assertEqual(read_tsv(path)[0]['value'], raw)
        # Scientific JSON is a current consumer of the same TSV transport.
        for row in read_tsv(self.out / 'GSE268256.metadata.tsv'):
            self.assertEqual(json.loads(row['supporting_evidence'])['object_id'], row['gsm_accession'])


if __name__ == '__main__':
    unittest.main()
