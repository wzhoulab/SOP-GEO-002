"""v1.7.0 Stage F closure regressions (Issue #40, Owner review 6206904028).

Paired positive/negative cases for the five scoped repairs, each with its
true-special-assay counterpart so the repairs cannot over-exclude:

* DNA rNMP/ribose-seq library vs a conventional RNA library
* RIP-IP member vs its unenriched Input neighbour
* sibling-protocol *mention* vs the current member's own assay clause
* TCR stimulation prose vs a genuine receptor-sequencing library
* unenriched Input of a capture series vs the capture member itself
* prefixed RIP branch headers vs the RNA-seq branch of the same protocol
* polyribosome/TRAP and RNC-seq fractions vs their ordinary siblings
* FLAG-tagged RBP RNA-IP vs the wild-type sibling under the same protocol

Field dictionaries mirror the retained GEO/SRA member fields; they are test
inputs, not a second evidence source.
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'python'))
from geo_eligibility import assess_current_library  # noqa: E402


def member(**fields):
    return [('GEO', 'source/member.soft.gz', {k: (v if isinstance(v, list) else [v])
                                              for k, v in fields.items()})]


class StageFClosureRepairs(unittest.TestCase):

    def test_rnmp_dna_library_is_not_a_transcriptome_target(self):
        """GSE297046: ribose-seq of genomic DNA is a DNA object, not RNA-seq."""
        sources = member(
            title='ribose-seq of CD4T genomic DNA with dsF fragmentation',
            source_name_ch1='blood',
            characteristics_ch1=['tissue: blood', 'cell line: CD4T'],
            library_strategy='OTHER', library_selection='other', molecule_ch1='other',
            extract_protocol_ch1=('ribose-seq for rNMP capture, WGS with KAPA Hyper Prep library preparation, '
                                  'WGBS with Kapa HiFi Uracil Hotstart polymerase.'),
            instrument_model='Illumina NextSeq 500')
        _, classification = assess_current_library('SRX28674616', sources)
        self.assertEqual('non_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])

    def test_conventional_rna_library_stays_target(self):
        """Paired negative: a normal bulk RNA library is unaffected."""
        sources = member(
            title='Wt_Naive_1',
            source_name_ch1='DRG',
            characteristics_ch1=['tissue: dorsal root ganglion'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=('L4/5 DRGs were removed and total RNA was harvested using Trizol reagent. '
                                  'Poly(A) mRNA was isolated with oligo(dT) magnetic beads and libraries were '
                                  'prepared with the Illumina TruSeq RNA Sample Prep Kit.'),
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX3352417', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertTrue(classification['target'])

    def test_rip_ip_member_is_not_conventional(self):
        """GSE252752: a YTHDF1 RIP-IP library is an IP measurement."""
        sources = member(
            title='YTHDF1-RIP-IP',
            source_name_ch1='liver cancer',
            characteristics_ch1=['tissue: Liver cancer'],
            library_strategy='OTHER', library_selection='other', molecule_ch1='total RNA',
            extract_protocol_ch1=('The enriched mRNAs and ncRNAs were fragmented and reverse transcribed into cDNA '
                                  'with random primers.'),
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX23138189', sources)
        self.assertNotEqual('target_transcriptome', classification['task']['state'])
        self.assertFalse(classification['target'])

    def test_protocol_mention_of_sibling_assays_is_not_a_hit(self):
        """GSE194172: 'protocols are also available for PAL-seq V2 and TAIL-seq'."""
        sources = member(
            title='cntrb_RNA: BDNF and glugly stim control RNA',
            source_name_ch1='cortical neurons',
            characteristics_ch1=['cell type: cortical neurons'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=('Detailed protocols are also available for library construction for PAL-seq V2 '
                                  'and TAIL-seq (Eisen et al., 2020). RNA-seq libraries were prepared with the '
                                  'Illumina TruSeq kit.'),
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX13857969', sources)
        self.assertNotIn('TASK_SPECIAL_END_TAG_V1', classification['task']['rule_ids'])

    def test_true_end_tag_member_keeps_its_exclusion(self):
        """Paired positive: a genuine 3'-end library is still excluded."""
        sources = member(
            title='TAIL-seq rep1',
            source_name_ch1='HEK293',
            characteristics_ch1=['library type: TAIL-seq'],
            library_strategy='OTHER', library_selection='other', molecule_ch1='polyA RNA',
            extract_protocol_ch1=('TAIL-seq libraries were constructed: poly(A) tails were tagged and the '
                                  '3-prime ends were captured for sequencing.'),
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX2000002', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])

    def test_tcr_stimulation_is_not_receptor_sequencing(self):
        """GSE174750: TCR stimulation of CD8+ T cells is a treatment."""
        sources = member(
            title='CD8+ T DMSO-1',
            source_name_ch1='CD8+ T cells',
            characteristics_ch1=['cell type: CD8+ T cell'],
            treatment_protocol_ch1=('CD8+ T cells were given TCR stimulation with anti-CD3 and anti-CD28 mAbs and '
                                    'treated with DMSO.'),
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=('Total RNA was extracted with Trizol and libraries were prepared with the '
                                  'Illumina TruSeq kit.'),
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX10947849', sources)
        self.assertNotIn('TASK_SPECIAL_IMMUNE_REPERTOIRE_V1', classification['task']['rule_ids'])

    def test_true_tcr_library_keeps_its_exclusion(self):
        """Paired positive: a genuine TCR-seq library is still excluded."""
        sources = member(
            title='TCR-seq sample 1',
            source_name_ch1='PBMC',
            characteristics_ch1=['library type: TCR'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=('TCR-seq libraries were prepared and sequenced on the Illumina platform.'),
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX2000003', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])

    def test_prefixed_rip_branch_does_not_convert_an_rna_member(self):
        """GSE184349: 'For Ψ-RIP seq, ...' is a sibling branch, not this library."""
        protocol = ('For RNA-seq, total RNA was extracted with TRNzol reagent (DP424, Tiangen). '
                    'For Ψ-RIP seq, total RNA was extracted with TRNzol reagent (DP424, Tiangen). '
                    'mRNA was isolated and fragmented, incubated with anti-Pseudouridine mAb '
                    '(D347-3, MBL), subjected to Dynabeads protein G binding and eluted with '
                    'Pseudouridine.')
        libraries = ('RNA-seq libraries were generated using NEBNext Ultra II RNA Library Prep Kit '
                     '(E7770, NEB). RIP-seq libraries were generated using SMARTer Stranded Total '
                     'RNA-Seq Kit v2.')
        sources = member(
            title='293T-shNC1-0h',
            source_name_ch1='HEK293T',
            characteristics_ch1=['cell line: HEK293T', 'treatment: shNC', 'protocol: RNA-seq'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=[protocol, libraries],
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX12221267', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertTrue(classification['target'])

    def test_prefixed_rip_member_keeps_its_exclusion(self):
        """Paired positive: the Ψ-RIP member of the same series stays an IP assay."""
        protocol = ('For RNA-seq, total RNA was extracted with TRNzol reagent (DP424, Tiangen). '
                    'For Ψ-RIP seq, total RNA was extracted with TRNzol reagent (DP424, Tiangen). '
                    'mRNA was isolated and fragmented, incubated with anti-Pseudouridine mAb '
                    '(D347-3, MBL), subjected to Dynabeads protein G binding and eluted with '
                    'Pseudouridine.')
        libraries = ('RNA-seq libraries were generated using NEBNext Ultra II RNA Library Prep Kit '
                     '(E7770, NEB). RIP-seq libraries were generated using SMARTer Stranded Total '
                     'RNA-Seq Kit v2.')
        sources = member(
            title='293T-WT-IP1',
            source_name_ch1='HEK293T',
            characteristics_ch1=['cell line: HEK293T', 'treatment: untreated', 'protocol: RIP',
                                 'rip reagent: anti-Pseudouridine mAb (D347-3, MBL)'],
            library_strategy='RIP-Seq', library_selection='other', molecule_ch1='polyA RNA',
            extract_protocol_ch1=[protocol, libraries],
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX12221239', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])
        self.assertIn('TASK_SPECIAL_RNA_IMMUNOPRECIPITATION_V1', classification['task']['rule_ids'])

    def test_polyribosome_fraction_is_not_the_whole_transcriptome(self):
        """GSE89670: TRAP-selected polyribosome RNA measures the bound fraction."""
        protocol = [
            'Polyribosome isolation using biotin-tagged Rpl10 protein, adapted from TRAP procedure.',
            ('RNA pools were extracted and poly(A)-selected. RNA-seq libraries were prepared using the '
             'NEBNext Ultra RNA Library Prep Kit.')]
        sources = member(
            title='Sox10 RNASeq Ribo 16ss 1',
            source_name_ch1='zebrafish embryo',
            characteristics_ch1=['tissue: neural crest and otic', 'assay: RNA-seq stranded',
                                 'cellular component: polyribosome-associated',
                                 'isolation method: InVivoBiotinylatedPolysomes'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX2337858', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])
        self.assertIn('TASK_SPECIAL_RIBOSOME_PROFILING_V1',
                      classification['task']['rule_ids'])

    def test_nuclear_member_with_shared_trap_protocol_stays_target(self):
        """Paired negative: the nuclear member shares the protocol but not the fraction."""
        protocol = [
            'Polyribosome isolation using biotin-tagged Rpl10 protein, adapted from TRAP procedure.',
            ('RNA pools were extracted and poly(A)-selected. RNA-seq libraries were prepared using the '
             'NEBNext Ultra RNA Library Prep Kit.')]
        sources = member(
            title='Sox10 RNASeq Nuclear 16ss 1',
            source_name_ch1='zebrafish embryo',
            characteristics_ch1=['tissue: neural crest and otic', 'assay: RNA-seq stranded',
                                 'cellular component: nuclear',
                                 'isolation method: InVivoBiotinylatedNuclei'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX2337853', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertNotIn('TASK_SPECIAL_RIBOSOME_PROFILING_V1',
                         classification['task']['rule_ids'])

    def test_rnc_seq_is_a_translatome_fraction(self):
        """GSE121013: RNC-seq selects ribosome-nascent-chain complexes."""
        protocol = ('Total RNA was extracted. Cell lysates were layered on a sucrose cushion to pellet '
                    'ribosome-nascent-chain complexes; RNC-RNA was purified. PolyA+ mRNA was extracted '
                    'from the total RNA and RNC-RNA; libraries were built with Vazyme mRNA-seq v2.')
        sources = member(
            title='MHCCLM6 RNC-seq',
            source_name_ch1='MHCCLM6',
            characteristics_ch1=['cell line: MHCCLM6'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq X Ten')
        _, classification = assess_current_library('SRX4818268', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])

    def test_rna_seq_sibling_of_rnc_series_stays_target(self):
        """Paired negative: the ordinary RNA-seq member shares the RNC protocol text."""
        protocol = ('Total RNA was extracted. Cell lysates were layered on a sucrose cushion to pellet '
                    'ribosome-nascent-chain complexes; RNC-RNA was purified. PolyA+ mRNA was extracted '
                    'from the total RNA and RNC-RNA; libraries were built with Vazyme mRNA-seq v2.')
        sources = member(
            title='MHCCLM6 RNA-seq',
            source_name_ch1='MHCCLM6',
            characteristics_ch1=['cell line: MHCCLM6'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq X Ten')
        _, classification = assess_current_library('SRX4818267', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertTrue(classification['target'])

    def test_flag_tagged_rbp_rna_ip_is_not_mrna_seq(self):
        """GSE138898: anti-FLAG Rpb3 immunoprecipitated RNA is an RNA-IP."""
        protocol = ('Lysate was clarified. Anti-Flag immunoprecipitation was performed using anti-FLAG '
                    'M2 agarose beads. At least 500 ng of purified RNA was treated with DNAse and '
                    'purified on column. At least 100 ng of purified total RNA was used as the input '
                    'for the KAPA RNA hyperPrep kit. Libraries were sequenced.')
        sources = member(
            title='Rpb3-FLAG haploid MATa mRNA seq SPO 4h replicate 1',
            source_name_ch1='Saccharomyces cerevisiae',
            characteristics_ch1=['strain/background: MATa, Rpb3-FLAG::KanMX'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='polyA RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 4000')
        _, classification = assess_current_library('SRX6996182', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])
        self.assertIn('TASK_SPECIAL_RNA_IMMUNOPRECIPITATION_V1',
                      classification['task']['rule_ids'])

    def test_wild_type_sibling_with_shared_flag_protocol_stays_target(self):
        """Paired negative: the wild-type member shares the FLAG protocol paragraph."""
        protocol = ('Lysate was clarified. Anti-Flag immunoprecipitation was performed using anti-FLAG '
                    'M2 agarose beads. At least 500 ng of purified RNA was treated with DNAse and '
                    'purified on column. At least 100 ng of purified total RNA was used as the input '
                    'for the KAPA RNA hyperPrep kit. Libraries were sequenced.')
        sources = member(
            title='Wild-type haploid MATa mRNA seq SPO 4h replicate 1',
            source_name_ch1='Saccharomyces cerevisiae',
            characteristics_ch1=['strain/background: MATa'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='polyA RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 4000')
        _, classification = assess_current_library('SRX6996182', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertNotIn('TASK_SPECIAL_RNA_IMMUNOPRECIPITATION_V1',
                         classification['task']['rule_ids'])

    def test_input_with_crosslinked_molecule_annotation_stays_conventional(self):
        """GSE79082: crosslinked/IP words in molecule text are not a member role."""
        protocol = ('Total RNA was extracted with TRIzol. Poly A+ RNA was selected with oligo-dT beads. '
                    'Ten percent of each sample was saved as input and stored in TRIzol. Crosslinked-HSUR '
                    '2-mRNA complexes were captured with HSUR 2 antisense oligonucleotide and magnetic '
                    'streptavidin beads.')
        sources = member(
            title='HSUR 2-positive sample input 1',
            source_name_ch1='Cj319 T',
            characteristics_ch1=['cell line: Cj319 T', 'sample type: input'],
            library_strategy='RNA-Seq', library_selection='cDNA',
            molecule_ch1=['polyA RNA', 'polyA RNA crosslinked to viral HSUR 2 ncRNA',
                          'HSUR2 IP vs HSUR2 input.txt'],
            extract_protocol_ch1=[protocol, "Illumina's TruSeq Stranded mRNA LT kit"],
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX1625700', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertNotIn('TASK_SPECIAL_INTERACTION_CAPTURE_V1',
                         classification['task']['rule_ids'])

    def test_capture_member_with_ip_role_keeps_its_exclusion(self):
        """Paired positive: the IP member of the same HSUR series is captured RNA."""
        protocol = ('Total RNA was extracted with TRIzol. Poly A+ RNA was selected with oligo-dT beads. '
                    'Ten percent of each sample was saved as input and stored in TRIzol. Crosslinked-HSUR '
                    '2-mRNA complexes were captured with HSUR 2 antisense oligonucleotide and magnetic '
                    'streptavidin beads.')
        sources = member(
            title='HSUR 2-positive sample IP 1',
            source_name_ch1='Cj319 T',
            characteristics_ch1=['cell line: Cj319 T', 'sample type: IP'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='polyA RNA',
            extract_protocol_ch1=[protocol, "Illumina's TruSeq Stranded mRNA LT kit"],
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX1625701', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_INTERACTION_CAPTURE_V1',
                      classification['task']['rule_ids'])

    def test_rna_seq_input_arm_of_pulldown_series_stays_conventional(self):
        """GSE282870: the protocol says the input arm is sequenced as RNA-seq."""
        protocol = ('All steps involved in the biotin-miRNA streptavidin pulldown affinity purification '
                    'were performed per established protocol 24. In parallel, transcripts altered by miRNA '
                    'mimics were isolated (i.e. input). For high-throughput RNA-sequencing (RNA-seq), '
                    'libraries were constructed with Poly(A) selection for both the 12h (pulldown and '
                    'input) products. In the manuscript pulldown is referred to as bound targets, and '
                    'input is treated as RNA-seq to find differentially expressed genes. RNA-seq libraries '
                    'were prepared using the Illumina TruSeq Stranded mRNA kit.')
        sources = member(
            title='RNA-seq at 12 hours with Control miRNA, Rep 1',
            source_name_ch1='H2052',
            characteristics_ch1=['cell line: H2052', 'method: RNA-seq'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='polyA RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 4000')
        _, classification = assess_current_library('SRX26884227', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertNotIn('TASK_SPECIAL_INTERACTION_CAPTURE_V1',
                         classification['task']['rule_ids'])

    def test_pulldown_sibling_of_the_same_series_keeps_its_exclusion(self):
        """Paired positive: the Pull-down member owns the capture paragraph."""
        protocol = ('All steps involved in the biotin-miRNA streptavidin pulldown affinity purification '
                    'were performed per established protocol 24. In parallel, transcripts altered by miRNA '
                    'mimics were isolated (i.e. input). For high-throughput RNA-sequencing (RNA-seq), '
                    'libraries were constructed with Poly(A) selection for both the 12h (pulldown and '
                    'input) products. In the manuscript pulldown is referred to as bound targets, and '
                    'input is treated as RNA-seq to find differentially expressed genes. RNA-seq libraries '
                    'were prepared using the Illumina TruSeq Stranded mRNA kit.')
        sources = member(
            title='Pull-down at 12 hours with Control miRNA, Rep 1',
            source_name_ch1='H2052',
            characteristics_ch1=['cell line: H2052', 'method: RNA-seq'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='polyA RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 4000')
        _, classification = assess_current_library('SRX26884228', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_INTERACTION_CAPTURE_V1',
                      classification['task']['rule_ids'])

    def test_tcp_seq_tcl_rna_is_not_a_footprint_library(self):
        """GSE200091: TCL/TP RNA-seq members do not inherit the SSU/RS/DS footprints."""
        protocol = [
            ('The tt pool was subsequently subjected to a limited RNase I digestion followed by '
             'sedimentation through a 10-40% sucrose gradient.'),
            ('Approximately 1 ug of the SSU, RS and DS de-crosslinked RNA was used to construct TCP-seq '
             'libraries. RNA-seq libraries were prepared with RNA-stage rRNA depletion using the '
             'Illumina TruSeq kit.')]
        sources = member(
            title='CTR TCL RNA Rep1',
            source_name_ch1='BY4741',
            characteristics_ch1=['strain: BY4741'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX14720806', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertNotIn('TASK_SPECIAL_RIBOSOME_PROFILING_V1',
                         classification['task']['rule_ids'])

    def test_tcp_seq_footprint_member_keeps_its_exclusion(self):
        """Paired positive: the SSU footprint member is still a profiling library."""
        protocol = [
            ('The tt pool was subsequently subjected to a limited RNase I digestion followed by '
             'sedimentation through a 10-40% sucrose gradient.'),
            ('Approximately 1 ug of the SSU, RS and DS de-crosslinked RNA was used to construct TCP-seq '
             'libraries. RNA-seq libraries were prepared with RNA-stage rRNA depletion using the '
             'Illumina TruSeq kit.')]
        sources = member(
            title='CTR SSU Rep1',
            source_name_ch1='BY4741',
            characteristics_ch1=['strain: BY4741'],
            library_strategy='OTHER', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX14720803', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_RIBOSOME_PROFILING_V1',
                      classification['task']['rule_ids'])

    def test_full_length_mrna_member_does_not_inherit_quant_seq(self):
        """GSE298834: a parenthesised 'For Quant-seq' sibling header is not this library."""
        protocol = ('For Full length strand-specific mRNA-seq, RNA-seq libraries were prepared using '
                    'NEBNext Ultra II Directional RNA Library Prep Kit. For Quant-seq (T1-345, LT1-3), '
                    'RNA samples were used for library construction using the 3-prime mRNA-Seq Library '
                    'Prep Kit FWD for Illumina.')
        sources = member(
            title='RNA 1 WT1 Treg melanoma Foxp3YFPcre',
            source_name_ch1='tumor melanoma',
            characteristics_ch1=['tissue: tumor melanoma', 'cell type: Treg'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='polyA RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina NextSeq 2000')
        _, classification = assess_current_library('SRX29028853', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertNotIn('TASK_SPECIAL_END_TAG_V1', classification['task']['rule_ids'])

    def test_quant_seq_member_keeps_its_end_tag_exclusion(self):
        """Paired positive: the Quant-seq member itself remains an end-tag library."""
        protocol = ('For Full length strand-specific mRNA-seq, RNA-seq libraries were prepared using '
                    'NEBNext Ultra II Directional RNA Library Prep Kit. For Quant-seq (T1-345, LT1-3), '
                    'RNA samples were used for library construction using the 3-prime mRNA-Seq Library '
                    'Prep Kit FWD for Illumina.')
        sources = member(
            title='Quant-seq T1 Treg melanoma',
            source_name_ch1='tumor melanoma',
            characteristics_ch1=['tissue: tumor melanoma', 'cell type: Treg'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='polyA RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina NextSeq 2000')
        _, classification = assess_current_library('SRX29028859', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_END_TAG_V1', classification['task']['rule_ids'])

    def test_input_with_only_immunoprecipitated_rna_is_fail_closed(self):
        """GSE211058: an Input whose own process is only IP RNA is not conventional."""
        protocol = ('RIP-Seq - Immunoprecipitated RNA were processed for sequencing. '
                    'RNAs were depleted of ribosomal RNA with Ribo-Zero and converted '
                    'to cDNA with ScriptSeq v2.')
        sources = member(
            title='HL-60 RIP-Seq input',
            characteristics_ch1=['cell line: HL-60', 'rip antibody: none (input)'],
            library_strategy='RIP-Seq', library_selection='other', molecule_ch1='nuclear RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX17033851', sources)
        self.assertEqual('unknown', classification['task']['state'])
        self.assertIn('TASK_INPUT_CAPTURE_ROLE_UNASSIGNED_V1',
                      classification['task']['rule_ids'])

    def test_input_with_its_own_rna_seq_branch_is_not_forced_unknown(self):
        """Paired negative: an Input with a For-RNA-seq branch keeps its evidence path."""
        protocol = ['For RNA-seq, HepG2 cell RNA was harvested by TRIzol reagent.',
                    ('For RIP-seq, samples were lysed and immunoprecipitated. The purified RNA '
                     'was constructed for library with SMARTer Stranded Total RNA-Seq Kit v2.')]
        sources = member(
            title='HepG2, siCtrl, input, rep1',
            characteristics_ch1=['cell line: HepG2', 'treatment: siCtrl input'],
            library_strategy='RIP-Seq', library_selection='other', molecule_ch1='other',
            extract_protocol_ch1=protocol, instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX28419910', sources)
        self.assertNotIn('TASK_INPUT_CAPTURE_ROLE_UNASSIGNED_V1',
                         classification['task']['rule_ids'])

    def test_ivt_rna_input_is_a_synthetic_control(self):
        """GSE151028: an IVT-RNA Input is a synthetic control, not cellular input."""
        protocol = [
            'Total RNA was extracted using TRIzol. Poly(A) mRNA was isolated with oligo(dT) beads.',
            'RNA-seq libraries were prepared using the Illumina TruSeq kit.']
        sources = member(
            title='h293 MeRIP Abcam IVT input rep1',
            characteristics_ch1=['cell line: HEK293T',
                                 'sample type: in vitro transcribed (IVT) RNA',
                                 'sequence type: MeRIP-seq'],
            library_strategy='RIP-Seq', library_selection='other', molecule_ch1='polyA RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX11099033', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])
        self.assertIn('TASK_SPECIAL_SYNTHETIC_RNA_CONTROL_V1',
                      classification['task']['rule_ids'])

    def test_cellular_mrna_input_is_not_a_synthetic_control(self):
        """Paired negative: a cellular mRNA Input keeps its own evidence path."""
        protocol = [
            'Total RNA was extracted using TRIzol. Poly(A) mRNA was isolated with oligo(dT) beads.',
            'RNA-seq libraries were prepared using the Illumina TruSeq kit.']
        sources = member(
            title='h293 MeRIP Abcam mRNA input rep1',
            characteristics_ch1=['cell line: HEK293T', 'sample type: cellular mRNA',
                                 'sequence type: MeRIP-seq'],
            library_strategy='RIP-Seq', library_selection='other', molecule_ch1='polyA RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX11099035', sources)
        self.assertNotIn('TASK_SPECIAL_SYNTHETIC_RNA_CONTROL_V1',
                         classification['task']['rule_ids'])

    def test_rna_bisulfite_member_is_chemical_modification(self):
        """GSE207643: member-owned bisulfite treatment is not a broad transcriptome."""
        sources = member(
            title='Biopsy 1954', characteristics_ch1=['tissue: CD14+ monocytes'],
            library_strategy='OTHER', library_selection='other', molecule_ch1='total RNA',
            extract_protocol_ch1=('Total RNA was extracted. Bisulfite treatment was performed '
                                 'using the EZ RNA methylation Kit.'),
            data_processing=['Clean reads were mapped to the hg19 bisulfite converted genome '
                             'using meRanGh; m5C sites were called using meRanCall.'],
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX21361066', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_RNA_MODIFICATION_CHEMICAL_V1',
                      classification['task']['rule_ids'])

    def test_ordinary_rna_sibling_without_bisulfite_stays_target(self):
        """Paired negative: a normal RNA-seq member has no bisulfite process."""
        sources = member(
            title='Bulk RNA-seq 1', characteristics_ch1=['tissue: CD14+ monocytes'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=('Total RNA was extracted. Poly(A) mRNA was isolated and '
                                 'RNA-seq libraries were prepared with the Illumina TruSeq kit.'),
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX21361000', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])

    def test_fraction_ip_member_is_affinity_capture(self):
        """GSE249588: the member's own fraction: IP characteristic is capture evidence."""
        sources = member(
            title='ip pbs1', characteristics_ch1=['cell line: SKMEL28', 'fraction: IP'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=('RNA was extracted using TRIzol. Samples were prepared for '
                                 'sequencing using the TruSeq Stranded Total RNA kit.'),
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX22811841', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_INTERACTION_CAPTURE_V1',
                      classification['task']['rule_ids'])

    def test_fraction_input_member_is_not_affinity_capture(self):
        """Paired negative: the unbound fraction: Input is not capture-selected."""
        sources = member(
            title='input pbs1', characteristics_ch1=['cell line: SKMEL28', 'fraction: Input'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=('RNA was extracted using TRIzol. Samples were prepared for '
                                 'sequencing using the TruSeq Stranded Total RNA kit.'),
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX22811840', sources)
        self.assertNotIn('TASK_SPECIAL_INTERACTION_CAPTURE_V1',
                         classification['task']['rule_ids'])

    def test_antibody_ip_member_is_rna_immunoprecipitation(self):
        """GSE40969: the IP member has an antibody and an immunoprecipitated-RNA process."""
        sources = member(
            title='Vehicle IP', characteristics_ch1=['tissue: Hypothalamus',
                                                      'ps6 antibody: Cell Signaling #2215'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=('Immunoprecipitated and total RNA was purified using the '
                                 'RNAeasy Micro kit. Clontech SMARTER + Illumina TruSeq RNA-seq.'),
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX188583', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_RNA_IMMUNOPRECIPITATION_V1',
                      classification['task']['rule_ids'])

    def test_antibody_free_input_is_not_rna_immunoprecipitation(self):
        """Paired negative: the antibody-none Input of the same series is not IP."""
        sources = member(
            title='Vehicle Input', characteristics_ch1=['tissue: Hypothalamus',
                                                         'ps6 antibody: none'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=('Immunoprecipitated and total RNA was purified using the '
                                 'RNAeasy Micro kit. Clontech SMARTER + Illumina TruSeq RNA-seq.'),
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX188582', sources)
        self.assertNotIn('TASK_SPECIAL_RNA_IMMUNOPRECIPITATION_V1',
                         classification['task']['rule_ids'])

    def test_clicked_nascent_member_is_nascent_rna(self):
        """GSE211057: the Clicked member is the nascent-capture branch."""
        sources = member(
            title='Hl-60 Nuclear Extract S-Phase 1hr Clicked RNA-Seq',
            characteristics_ch1=['cell line: HL-60'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='nuclear RNA',
            extract_protocol_ch1=['Nanopore RNA-Seq - total nuclear RNA was isolated.',
                                 ('Nascent RNA/DNA capture was performed using the Click-iT '
                                  'Nascent RNA Capture Kit.')],
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX17033890', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_NASCENT_RNA_V1', classification['task']['rule_ids'])

    def test_unclicked_nuclear_rna_sibling_stays_target(self):
        """Paired negative: the unclicked nuclear RNA-seq sibling is not nascent capture."""
        sources = member(
            title='Hl-60 Nuclear Extract RNA-Seq', characteristics_ch1=['cell line: HL-60'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='nuclear RNA',
            extract_protocol_ch1=('Total nuclear RNA was isolated. Poly(A) RNA was enriched '
                                 'and RNA-seq libraries were prepared with the Illumina TruSeq kit.'),
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX17033888', sources)
        self.assertNotIn('TASK_SPECIAL_NASCENT_RNA_V1', classification['task']['rule_ids'])

    def test_member_data_processing_amplicon_strategy_is_targeted(self):
        """GSE279284: the XBP1 member's own Data processing declares amplicon sequencing."""
        protocol = ('For mRNA-seq and ONT long-read sequencing, total RNAs were extracted using '
                    'TRIzol. 500 ng total RNA was used as input for the mRNA-seq library construction '
                    '(YEASEN) following the manufacturer protocol.')
        sources = member(
            title='XBP1-Rapa0min-Tg0min-Rep1',
            characteristics_ch1=['cell line: HEK293T'],
            library_strategy='OTHER', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol,
            data_processing=['Data processing for short-read RNA-seq: mRNA-seq libraries were sequenced.',
                             'Library strategy: Amplicon sequencing'],
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX26378940', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])
        self.assertIn('TASK_SPECIAL_TARGETED_RNA_V1', classification['task']['rule_ids'])

    def test_conventional_sibling_without_amplicon_declaration_stays_target(self):
        """Paired negative: the ordinary mRNA-seq sibling has no amplicon declaration."""
        protocol = ('For mRNA-seq and ONT long-read sequencing, total RNAs were extracted using '
                    'Trizol. 500 ng total RNA was used as input for the mRNA-seq library construction '
                    '(YEASEN) following the manufacturer protocol.')
        sources = member(
            title='HCT116 WT total-1',
            characteristics_ch1=['cell line: HCT116'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol,
            data_processing=['Data processing for short-read RNA-seq: mRNA-seq libraries were sequenced.'],
            instrument_model='Illumina NovaSeq 6000')
        _, classification = assess_current_library('SRX26354186', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertTrue(classification['target'])

    def test_chirp_member_is_a_capture_library(self):
        """GSE138677: a CHIRP title is a capture role even without '-seq'."""
        protocol = [
            'Total RNA was isolated with TriZol. RNA libraries were prepared using the ScriptSeq '
            'Complete Kit.',
            'For RNA-seq differential expression analysis, reads were aligned with HISAT2.']
        sources = member(
            title='E3 CHIRP', description='9 D input',
            source_name_ch1='SHSY5Y', characteristics_ch1=['cell line: SHSY5Y'],
            library_strategy='OTHER', library_selection='other', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX6973638', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_INTERACTION_CAPTURE_V1',
                      classification['task']['rule_ids'])

    def test_ordinary_sibling_of_chirp_series_stays_target(self):
        """Paired negative: the RNA-seq member of the same series is unaffected."""
        protocol = [
            'Total RNA was isolated with TriZol. RNA libraries were prepared using the ScriptSeq '
            'Complete Kit.',
            'For RNA-seq differential expression analysis, reads were aligned with HISAT2.']
        sources = member(
            title='A5', description='RNA-seq input',
            source_name_ch1='SHSY5Y', characteristics_ch1=['cell line: SHSY5Y'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol, instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX6973640', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertTrue(classification['target'])

    def test_polysome_fraction_with_sample_code_is_not_a_transcriptome(self):
        """GSE154570: sample-coded OTHER libraries are the polysome fractions."""
        protocol = [
            'Polysome profiling was performed as described. RNA was isolated using Trizol reagent.',
            'Polysome profiling libraries were prepared using the TruSeq RNA library prep kit.']
        sources = member(
            title='AML', source_name_ch1='HeLa',
            characteristics_ch1=['cell type: HeLa'],
            library_strategy='OTHER', library_selection='other', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol,
            series_overall_design='Polysome profiling of HeLa cells (sucrose-gradient fractions).',
            instrument_model='Illumina NextSeq 500')
        _, classification = assess_current_library('SRX9415949', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertIn('TASK_SPECIAL_RIBOSOME_PROFILING_V1',
                      classification['task']['rule_ids'])

    def test_rna_seq_sibling_of_polysome_series_stays_target(self):
        """Paired negative: the RNA-seq controls of the same series stay target."""
        protocol = [
            'Polysome profiling was performed as described. RNA was isolated using Trizol reagent.',
            'Polysome profiling libraries were prepared using the TruSeq RNA library prep kit.']
        sources = member(
            title='RNAseq DHX36 WT1', source_name_ch1='HeLa',
            characteristics_ch1=['cell type: HeLa'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='total RNA',
            extract_protocol_ch1=protocol,
            series_overall_design='Polysome profiling of HeLa cells (sucrose-gradient fractions).',
            instrument_model='Illumina NextSeq 500')
        _, classification = assess_current_library('SRX9415965', sources)
        self.assertEqual('target_transcriptome', classification['task']['state'])
        self.assertNotIn('TASK_SPECIAL_RIBOSOME_PROFILING_V1',
                         classification['task']['rule_ids'])

    def test_capture_series_input_is_conventional(self):
        """GSE79082: the unenriched Input of an antisense-capture series."""
        sources = member(
            title='HSUR 2-positive sample input 1',
            source_name_ch1='Jurkat cells',
            characteristics_ch1=['cell line: Jurkat'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='polyA RNA',
            extract_protocol_ch1=('Crosslinked-HSUR 2-mRNA complexes were captured with HSUR 2 antisense '
                                  'oligonucleotide and magnetic streptavidin beads, then libraries were prepared.'),
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX1625700', sources)
        self.assertNotIn('TASK_SPECIAL_INTERACTION_CAPTURE_V1', classification['task']['rule_ids'])

    def test_capture_member_itself_keeps_its_exclusion(self):
        """Paired positive: the capture sample of the same series is excluded."""
        sources = member(
            title='HSUR 2 capture sample 1',
            source_name_ch1='Jurkat cells',
            characteristics_ch1=['cell line: Jurkat', 'pulldown: Yes'],
            library_strategy='RNA-Seq', library_selection='cDNA', molecule_ch1='polyA RNA',
            extract_protocol_ch1=('Crosslinked-HSUR 2-mRNA complexes were captured with HSUR 2 antisense '
                                  'oligonucleotide and magnetic streptavidin beads, then libraries were prepared.'),
            instrument_model='Illumina HiSeq 2500')
        _, classification = assess_current_library('SRX1625701', sources)
        self.assertEqual('other_bulk_rna_task', classification['task']['state'])
        self.assertFalse(classification['target'])


if __name__ == '__main__':
    unittest.main()
