"""GEO-002 member/library scientific authority.

Locally adopted from SOP-GEO-003 20bcbe69fb6e5855935da3d2d74d0012ccc8cb4f;
member-scope repairs are owned by this product. No survey runtime is imported.

The three scientific axes are deliberately independent.  Archive file presence,
file suffixes, and accession-specific exceptions never participate here.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from contextvars import ContextVar
from functools import lru_cache
_BRANCH_CACHE = ContextVar("current_object_branch_cache", default=None)

RULE_VERSION = "geo002-stage-a-development"

# Positive meanings of the non-RNA strategies actually encountered. Unknown
# or RNA-specific strategy values are never made non-RNA by set complement.
NON_RNA_STRATEGIES={'chip-seq','bisulfite-seq','atac-seq','mnase-seq','hi-c','medip-seq','wgs','dnase-hypersensitivity','chia-pet'}


@lru_cache(maxsize=4096)
def _normalized_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def norm(value: object) -> str:
    return _normalized_text(str(value or ""))


def match_text(value: object) -> str:
    """Matching view only; original metadata and source bodies remain intact."""
    return norm(re.sub(r"(?i)\bbulkRNA", "bulk RNA", norm(value).replace("_", " ")))


def low(value: object) -> str:
    return match_text(value).lower()


def field_values(fields: dict[str, list[str]], *names: str) -> list[tuple[str, int, str]]:
    wanted = {name.lower() for name in names}
    rows: list[tuple[str, int, str]] = []
    for key, values in fields.items():
        if key.lower() not in wanted:
            continue
        for index, value in enumerate(values, 1):
            if norm(value):
                rows.append((key, index, match_text(value)))
    return rows


def all_values(fields: dict[str, list[str]]) -> list[tuple[str, int, str]]:
    rows: list[tuple[str, int, str]] = []
    for key, values in fields.items():
        for index, value in enumerate(values, 1):
            if norm(value):
                rows.append((key, index, match_text(value)))
    return rows


def ev(object_id: str, rule: str, rows: list[tuple[str, int, str]], source: str = "GEO_SOFT") -> list[dict]:
    return [
        {
            "source": source,
            "object": object_id,
            "field": field,
            "occurrence": occurrence,
            "rule_id": rule,
            "value": value,
        }
        for field, occurrence, value in rows
    ]


def matching(rows: list[tuple[str, int, str]], patterns: list[str]) -> list[tuple[str, int, str]]:
    compiled = [re.compile(pattern, re.I) for pattern in patterns]
    found = []
    for row in rows:
        text = row[2]
        if any(pattern.search(text) for pattern in compiled):
            found.append(row)
    return found


def clauses_with_positive_context(rows: list[tuple[str, int, str]], patterns: list[str]) -> list[tuple[str, int, str]]:
    """Match clauses while rejecting nearby explicit negation/background comparison."""
    compiled = [re.compile(pattern, re.I) for pattern in patterns]
    found = []
    for field, occurrence, value in rows:
        for clause in re.split(r"(?<=[.;])\s+|\n+", value):
            if re.match(r'\s*(?:supplementary[_ ]files?|genome[_ ]build|assembly)\s*(?:format|and|:|_)',clause,re.I):
                continue
            for pattern in compiled:
                match = pattern.search(clause)
                if not match:
                    continue
                prefix = clause[max(0, match.start() - 45):match.start()].lower()
                if re.search(r"\b(?:not|no|without|unlike|rather than|compared with|in contrast to)\b", prefix):
                    continue
                found.append((field, occurrence, norm(clause)))
                break
    return found


CELL_RESOLVED = [
    r"\bnuclei were isolated\b.{0,100}\bprocessed through Chromium Next GEM Single Cell Multiome\b",

    r"\bpartitioned into single[- ]cell Gel[- ]Bead in Emulsion\b",
    r"\bsingle[- ]cell cDNA and gene expression libraries\b.{0,80}\b(?:generated|prepared|constructed)\b",

    r"\bread ?1\b.{0,55}\bcell barcode\b.{0,90}\bread ?2\b.{0,50}\btranscript\b",
    r"\bsingle (?:cells|nuclei) were encapsulated\b.{0,70}\b(?:GEM|Gel[- ]Beads?[- ]in[- ]Emulsion)",
    r"\bsingle[- ‑]cell (?:cDNA )?librar(?:y|ies) (?:was |were |are )?(?:prepared|constructed|generated|sequenced)\b",
    r"\b(?:cDNAs?|oligonucleotides)\b.{0,100}\bcell barcode\b.{0,90}\bsingle[- ]cell level\b",
    r"\b(?:cells|nuclei|suspensions)\b.{0,100}\b(?:loaded|sorted)\b.{0,110}\b(?:GEM generation|barcoded gel[- ]bead emulsions)\b",
    r"\b(?:sc|sn)RNA[‑–−-]Seq\b",

    r"\bsingle[- ]cell capture was performed\b",
    r"\bcell barcoding and cDNA generation\b",
    r"\bGEM\b.{0,100}\bcell[- ]specific barcode\b",
    r"\bsingle[- ]nucleus gene expression\b.{0,100}\blibraries were prepared\b",

    r"\bsingle[- ]cell [35]['’′ʹ] librar(?:y|ies) (?:was |were )?(?:prepared|constructed|generated)\b",
    r"\bon\b.{0,30}\bChromium Single Cell Controller\b",
    r"\bcell lysate\b.{0,80}\b(?:each|every|single) GEM\b",
    r"\b(?:single[- ]cell|single islet[- ]cell) suspensions? (?:were |was )?barcoded\b",
    r"\bsingle[- ]cell (?:[35]['’′]\s*)?(?:RNA|gene expression) librar(?:y|ies) (?:was |were )?(?:prepared|constructed|generated)\b",
    r'\bsingle[- ]cell long[- ]read (?:RNA )?sequencing\b',
    r'\b(?:GEMs?|Gel Bead[- ]in[- ]Emulsion)\b.{0,180}\b(?:cell lysate|cellular barcode|cell barcode)\b',
    r'\bR1\b.{0,70}\bcell(?:ular)? barcode\b',
    r"\bpseudo[- ]?bulk\b.{0,100}\b(?:from|aggregat)\b.{0,60}\bsingle[- ](?:cell|nucleus)\b",
    r"\bsingle[- ]cell (?:rna(?: sequencing|-?seq)|transcriptom|profil)",
    r"\bsingle[- ]nucle(?:us|i) (?:rna(?: sequencing|-?seq)|transcriptom|profil)",
    r"\b(?:sc|sn)rna[- ]?seq\b",
    r"\bcell[- ]level (?:barcode|transcriptom|expression profil)",
    r"\bindividual cells? (?:were )?(?:barcoded|indexed|sequenced|profiled)",
    r"\bdroplet[- ]based single[- ]cell\b",
    r"\b10x chromium\b.{0,80}\b(?:single[- ]cell|single[- ]nucleus|cell barcode|gene expression)\b",
    r"\bsingle[- ]cell (?:atac|chip|dna|multiome|methyl|chromatin)[- ]?(?:seq|sequencing)\b",
    r"\bsingle[- ]nucle(?:us|i) (?:atac|chip|dna|multiome|methyl|chromatin)[- ]?(?:seq|sequencing)\b",
    # Cell identity can be retained without a commercial single-cell platform.
    # The process verb is required so that a mere single-cell suspension is
    # not treated as a cell-resolved library.
    r"\b(?:single|individual|each) (?:[a-z0-9+_.-]+ ){0,3}(?:cell|oocyte|blastomere)s?\b.{0,100}\b(?:lysed|processed|barcoded|indexed|reverse[- ]transcribed|amplified|sequenced|profiled)\b",
    r"\b(?:cell|oocyte|blastomere)s?\b.{0,55}\b(?:individually|separately)\b.{0,80}\b(?:lysed|processed|barcoded|indexed|reverse[- ]transcribed|amplified|sequenced|profiled)\b",
    r"\b(?:barcoded|indexed)\b.{0,55}\b(?:each|individual|single) (?:[a-z0-9+_.-]+ ){0,2}(?:cell|oocyte|blastomere)\b",
]
SPATIAL_RESOLVED = [
    r'\bspatial transcritpome (?:sequencing )?librar',
    r'\b(?:ROI|region of interest)\b.{0,180}\bsegment\w*\b.{0,100}\b(?:librar|barcode|profil|sequenc)',
    r"\bspatial transcriptom",
    r"\bspatially resolved (?:rna|transcriptom|gene expression)",
    r"\b(?:visium|slide[- ]seq|stereo[- ]seq)\b.{0,80}\b(?:spot|spatial|barcode)",
]
DIRECT_BULK = [
    r"(?<!pseudo-)(?<!pseudo )\bbulk (?:rna(?: sequencing|-?seq)|transcriptom)",
    r"(?<!pseudo-)(?<!pseudo )\bbulk\b.{0,45}\b(?:iso[- ]?seq|rna librar(?:y|ies)|transcriptome librar(?:y|ies))\b",
    r"\bpopulation[- ]level (?:rna(?: sequencing|-?seq)|transcriptom)",
    r"\bpooled[- ]cell (?:rna(?: sequencing|-?seq)|transcriptom)",
    r"\bwhole[- ]tissue transcriptom",
]
RNA_EXTRACTION = [
    r"\bRNA from\b.{0,80}\bcell lines\b.{0,40}\b(?:isolated|extracted)\b",

    r"\bused for RNA extraction\b",
    r"\bextraction to isolate\b.{0,70}\bRNA\b",

    r"\bRNA (?:isolation|extraction) (?:from|was performed|protocol)\b",
    r"\b(?:extraction|isolation) of (?:total |cellular |cell[- ]free )?RNA\b",
    r"\bRNA, including microRNAs, (?:was |were )?(?:isolated|extracted)\b",
    r"\b(?:isolate|extract|purify)(?:d|ed)? cell[- ]free RNA\b",
    r"\b(?:Rneasy|Rnease)\b.{0,45}\bRNA extraction\b",

    r"\bRNA of\b.{0,90}\b(?:cell line|tissue)\b.{0,60}\b(?:extracted|isolated|purified)\b",
    r'\b(?:total )?RNA\s+(?:was |were )?(?:harvested|collected)\b',
    r'\bRNA extraction (?:of|from)\b',
    r"\b(?:total |messenger |poly\(?a\)?\+? )?m?rnas? (?:was |were |is |are )?(?:subsequently |then )?(?:extracted|isolated|purified)\b",
    r"\bm?rnas? (?:was |were |is |are )?prepared (?:using|with|by)\b.{0,100}\b(?:kit|extraction|isolation|purification)\b",
    r"\brna extracts? (?:was |were )?(?:purified|isolated|prepared)\b",
    r"\b(?:extracted|isolated|purified) (?:the )?(?:total |messenger |poly\(?a\)?\+? )?rna\b",
    r"\b(?:trizol|tri reagent|rneasy)\b.{0,90}\b(?:rna|extract|isolat|purif)",
    r"\bmrna (?:was |were |is )?(?:extracted|isolated|purified)\b",
    r"\b(?:rna|mrna)\b.{0,40}\b(?:extraction|isolation) kit\b",
    r"\b(?:sRNAs?|RNAs?)\b.{0,80}\b(?:concentrated|ethanol precipitated|purified)\b",
    r"\b(?:total |messenger |poly\(?a\)?\+? )?m?rnas? from (?:the )?(?:[a-z0-9+_.-]+ ){0,5}(?:cells?|tissue|pellet|organoid)s? (?:was |were )?(?:extracted|isolated|purified)\b",
]
POPULATION_MATERIAL = [
    r"\bcells\b",
    r'\b(?:blood|plasma|serum|bone marrow|PBMCs?|peripheral blood mononuclear cells)\b',
    r"\b(?:tissue|biops(?:y|ies)|organ(?:oid)?s?|tumou?r|cell line|cell culture|cell pellets?|pooled cells?|sorted cells?|facs[- ]sorted cells?)\b",
    r"\b(?:hepatocyte|fibroblast|neuron|podocyte|lymphocyte|macrophage|monocyte|myocyte|stem cell)s?\b",
]
POPULATION_PROCESS = [
    r"\bcells were washed\b.{0,80}\band lysed\b",

    r"\bcell line\b.{0,100}\b(?:was |were )?(?:grown|cultured|collected)\b",

    r'\bcells (?:were |are )?(?:solubili[sz]ed|disrupted)\b',
    r'\b(?:tissues|cells)\s*(?:/\s*(?:tissues|cells))? (?:were |was )?(?:homogeni[sz]ed|ground|pulveri[sz]ed)\b',
    r"\b(?:pellets|cells)\b.{0,180}\b(?:pooled|combined|regrouped) into (?:one|a single) (?:tube|sample)\b",
    r"\bcells (?:were |are )?(?:purified|isolated|separated|enriched) from\b",
    r"\bcells (?:were |are )?(?:grown|cultured|cultivated)\b",
    r"\bRNA samples\b.{0,50}\bpooled from\b.{0,70}\b(?:embryos|animals|plants|organisms|cells)\b",
    r"\b(?:tissue|biopsy|organ|tumou?r) (?:was |were )?(?:homogeni[sz]ed|ground|pulveri[sz]ed|dissected)\b",
    r"\b(?:cells|nuclei) (?:were |was )?(?:harvested|collected|pelleted|pooled|lysed)\b",
    r"\bcell pellets?\b",
    r"\b[0-9][0-9,\.]*\s*(?:x|×)?\s*10\^?[0-9]+\s+cells\b",
    r"\b(?:sorted|facs[- ](?:sorted|purified)) (?:cell population|[a-z0-9+ -]+ cells)\b",
    r"\bpooled (?:cells|nuclei|tissue|biops)",
    r"\bpools? of .{0,80}\brna\b",
]


def population_rna_origin(rows):
    """RNA extraction explicitly from plural cells, independent of species names.

    Individual-cell extraction is not population extraction. Explicit cell or
    spatial identity elsewhere still takes precedence in classify_observation.
    """
    hits = clauses_with_positive_context(rows, [
        r'\bm?rnas? from\b.{0,75}\bcells\b.{0,50}\b(?:extracted|isolated|purified|harvested|collected)\b',
        r"\bm?rnas?\b.{0,55}\b(?:extracted|isolated|purified) from\b.{0,65}\bcells\b",
        r"\b(?:extract|isolate|purify)(?:ed|ing)?\b.{0,30}\bm?rnas? from\b.{0,65}\bcells\b",
    ])
    return [r for r in hits if not re.search(r'\b(?:single|individual|each|per)[- ]cells?\b|\bcells? individually\b',r[2],re.I)]

# A statement tying a library to population material and an RNA input records
# both halves of path B in one object-scoped clause.  Bare tissue/cell-line and
# bare total-RNA fields remain insufficient.
POPULATION_LIBRARY_PROVENANCE = [
    r"\bRNA\b.{0,70}\bfrom\b.{0,80}\btissue\b.{0,100}\bused as templates? for cDNA synthesis\b",
    r'\b(?:purchased|commercial|tissue[- ]derived)\b.{0,80}\b(?:tissue|organ) RNA\b.{0,120}\b(?:template|converted|used)\b.{0,100}\bcDNA\b',
    r'\b(?:tissue|organ) RNA\b.{0,120}\b(?:used as|used for|template for)\b.{0,80}\b(?:cDNA|reverse transcription|library)\b',
    r"\blibrar(?:y|ies)\b.{0,90}\b(?:from|derived from|prepared from)\b.{0,90}\b(?:tissue|biops(?:y|ies)|organoid|cell (?:pellets?|population)|pooled cells?)\b.{0,140}\b(?:total rna|mrna|poly\(?a\)?\+? rna)\b",
    r"\blibrar(?:y|ies)\b.{0,90}\b(?:from|derived from|prepared from)\b.{0,90}\b(?:total rna|mrna|poly\(?a\)?\+? rna)\b.{0,140}\b(?:tissue|biops(?:y|ies)|organoid|cell (?:pellets?|population)|pooled cells?)\b",
    # v1.7.0 Stage E (E3): member-scoped population-to-library provenance where
    # the population material and the RNA-to-library step are stated in the
    # current library's own (branch-scoped) fields. O-S3 already accepts a
    # qualified provenance chain without a literal "extraction" token.
    r"\b(?:total |messenger |poly\(?a\)?\+? )?rna\b.{0,80}\b(?:was |were )?used (?:for|to prepare|to construct|to generate)\b.{0,60}\blibrar(?:y|ies)\b",
    r"\blibrar(?:y|ies)\b.{0,80}\b(?:prepared|constructed|generated)\b.{0,80}\bfrom\b.{0,60}\b(?:cells?|tissue|organoid|embryos?|biops(?:y|ies))\b",
]

SPECIAL_TASKS = {
    "small_rna": [r"\bsmall rna[- ]?seq\b", r"\bmi(?:cro)?rna[- ]?seq\b", r"\bmirnome\b"],
    "ribosome_profiling": [r"\bribo(?:some)?[- ]?seq\b", r"\bribosome profiling\b", r"\bribolace\b", r"\bfootprint(?:ing)?\b.{0,30}\bribosome"],
    "nascent_rna": [r"\b(?:gro|pro|net|tt|4sU|slam)[- ]?seq\b", r"\bnascent (?:rna|transcript)",
                     r"\b4[- ]?(?:thio)?u(?:ridine)?\b.{0,80}\b(?:pull[- ]?down|\bPD\b|label)",
                     r"\b4SU\b.{0,35}\b(?:pull[- ]?down|\bPD\b)"],
    "protein_rna_crosslink_capture": [r"\b(?:iCLIP|eCLIP|sCLIP|CLIP[- ]?seq)\b", r"\bPAR[- ]?CLIP\b", r"\bhiCLIP\b"],
    "interaction_capture": [r"\b(?:chirp|char|ric)[- ]?seq\b", r"\bCLASH\b", r"\bCyCoNP\b.{0,35}\bpull\s*down\b", r"\brna[- ](?:protein|rna|chromatin) interaction"],
    "rna_immunoprecipitation": [r"\bRIP[- ]Seq\b", r"\bRIP[- ]?IP\b"],
    "targeted_rna": [r"\btargeted (?:rna|transcript)", r"\brna amplicon", r"\btranscript(?:ome)? panel\b"],
    "end_tag": [r"\b(?:cage|sage)[- ]?seq\b", r"\bQuantSeq\b.{0,35}\b3['’]?\s*mRNA[- ]?Seq\b", r"\b[35]['’]?[- ](?:end|tag) (?:rna|sequencing|profil)"],
    "immune_repertoire": [r"\b(?:tcr|bcr|vdj|immune repertoire)[- ]?(?:seq|sequencing)?\b"],
}
SPECIAL_TASKS['small_rna'] += [r'\b(?:enriched|enrichment) for small RNAs?\b']
SPECIAL_TASKS['end_tag'] += [r"\bQuantaSeq\b.{0,45}\b3['’′]mRNA\b"]
SPECIAL_TASKS['end_tag'] += [r'\b3SEQ\b', r"\b3['’′]?[- ]?Seq\b", r'\bexperiment type:\s*3SEQ\b']
SPECIAL_TASKS['end_tag'] += [r'\bQuantSeq\s+(?:FWD|REV|forward|reverse)\s+(?:chemistry|library|kit)\b', r"\bQuantSeq\b.{0,40}\b3['’′ʹ]?[- ]?mRNA[- ]?Seq\b"]
SPECIAL_TASKS['ribosome_profiling'] += [r'\bmolecule subtype:\s*ribosome nascent[- ]chain complex\b',r'\bRNC[- ]seq library preparation\b']
SPECIAL_TASKS['targeted_rna'] += [r'\bSTARR[- ]seq\b',r'\bPCR amplified viral transcripts\b',r'\btarget amplification of\b.{0,60}\b(?:cDNA|transcripts)\b']
SPECIAL_TASKS['small_rna'] += [r'\bsrna\b.{0,30}\b(?:sequencing|librar)', r'\bsmall rnas?\b.{0,30}\b(?:isolated|purified|selected|annotated)', r'\b(?:18|20)[–-](?:30|35)\s*(?:nt|nucleotide)']
SPECIAL_TASKS['targeted_rna'] += [r'\bcapTEs\b', r'\bTE-containing RNA\b', r'\blibrary strategy:\s*RACE-seq\b', r'\bRACE-seq librar', r'\blibrar(?:y|ies)\b.{0,80}\bgene-specific primers\b']
SPECIAL_TASKS['targeted_rna'] += [r'\bsequence[- ]specific (?:RNA|cDNA) sequenc']
SPECIAL_TASKS['targeted_rna'] += [r'\btargeted\b.{0,50}\bcDNA librar',
    r'\bgene[- ]specific PCR amplification\b.{0,70}\btranscripts?\b',
    r'\bPCR amplif(?:i|ifi)cation of\b.{0,70}\bcoding region\b.{0,90}\bprimers?\b',
    r"\b3['’] ends were amplified\b.{0,160}\bgene[- ]specific primers\b"]
SPECIAL_TASKS['end_tag'] += [r"\bQuantSeq\b.{0,35}\b3['’′]\s*mRNA[- ]?Seq\b"]
SPECIAL_TASKS['targeted_rna'] += [r'\btargeted (?:long[- ]read |short[- ]read )RNA\b',r'\b(?:gene|transcript|exon)[- ]based cDNA adaptive sampling\b',r'\bMPRA\b.{0,90}\b(?:RNA|transcript|reporter|barcode)\b',r'\bbulk[_ -]MPRA[_ -].*[_ -]RNA[_ -]']
SPECIAL_TASKS['end_tag'] += [r"\bQuantSeq\b.{0,35}\b3['’′ʹ]\s*mRNA[- ](?:Library|kit)\b",r"\bQuantSeq\b.{0,35}\b3['’′ʹ]\s*mRNA kit\b"]
SPECIAL_TASKS['targeted_rna'] += [r"\benrich for sgRNA transcripts\b.{0,120}\bPCR\b"]
SPECIAL_TASKS['circrna_enriched'] = [r'\benriched for circRNAs?\b', r'\b(?:digested|digesting|treated) (?:using |with )?RNase R\b', r'\b(?:rolling[- ](?:circle|chain) amplification|template for RCA)\b']

# v1.7.0 Stage E (E2): recognise the current member's own special-assay process
# families that the frozen vocabulary missed. Every pattern below is matched
# only against branch-scoped current-member rows (E1), so a sibling assay named
# in a shared protocol cannot trigger it. Each family keeps a specific
# non-target reason instead of a generic keyword exclusion.
SPECIAL_TASKS['nascent_rna'] += [r'\bBRIC[- ]?seq\b', r'\bBrU\b.{0,80}\b(?:label|pulse|incubat|incorporat)',
                                 r'\b4sU\b.{0,60}\b(?:label|pulse|incorporat)', r'\bTT[- ]?seq\b',
                                 r'\bPRO[- ]?seq\b', r'\bGRO[- ]?seq\b', r'\bNET[- ]?seq\b']
SPECIAL_TASKS['small_rna'] += [r'\bsmall RNA purification\b', r'\bTruSeq Small RNA\b', r'\bsmall RNA Sample Prep\b']
SPECIAL_TASKS['end_tag'] += [r'\bQuant[- ]?seq\b', r"\b3['\u2019\u2032] mRNA[- ]?Seq Library Prep Kit\b",
                             r'\bTAIL[- ]?seq\b', r'\bPAL[- ]?seq\b', r'\bGMUCT\b', r'\b3P[- ]?seq\b',
                             r"\b5['\u2019\u2032][- ]?RNA[- ]?End\b", r'\bTSS[- ]?seq\b', r'\bCappable[- ]?seq\b',
                             r'\bRAMPAGE\b', r'\bCLAM[- ]?Cap\b']
SPECIAL_TASKS['interaction_capture'] += [r'\bChIRP\b', r'\bantisense oligonucleotide\b.{0,90}\b(?:captur|pull|streptavidin|beads)',
                                         r'\bstreptavidin\b.{0,70}\b(?:captur|pull)']
SPECIAL_TASKS['ribosome_profiling'] += [r'\bRiboTag\b', r'\bRnase I\b.{0,160}\bsucrose (?:gradient|cushion)\b',
                                        r'\bmonosomes?\b.{0,80}\bdisomes?\b']



ASSAY_LABELS = {
    'akron_smrt':[r'\bAkron[- ]SMRT\b'],
    'akron3':[r'\bAkron ?3\b'],
    'akron5':[r'\bAkron ?5\b'],
    'iclip': [r'\b(?:iCLIP|eCLIP|sCLIP|CLIP[- ]?seq)\b', r'\bPAR[- ]?CLIP\b', r'\bhiCLIP\b'],
    'merip': [r'\bMeRIP(?:[- ]?seq)?\b', r'\bm6A[- ]?seq\b'],
    'drs': [r'\bdirect RNA sequencing\b', r'\bnative RNA[- ]?seq\b', r'\bONT[- ]?DRS\b', r'\bR00\d[- ]?DRS\b'],
    'short': [r'\bshort[- ]read RNA[- ]?seq\b'],
    'small_rna': [r'\bsmall[ -]?RNA[- ]?seq\b', r'\bsRNA[- ]?seq\b', r'\bsmall[ -]?RNA\b'],
    'isoseq': [r'\bIso[- ]?seq\b'],
    'bulk_rnaseq':[r'\bbulk RNA[- ]?seq\b'],
    'cage': [r'\bCAGE\b'],
    'clash': [r'\bCLASH\b'],
    'pirna': [r'\bpiRNA[- ]?seq\b'],
    'chipseq': [r'\bChIP[- ]?seq\b'],
    'dnaseq': [r'\b(?:PacBio[- ]?)?DNA[- ]?seq\b'],
    'omega': [r'\bOmega[- ]?seq\b'],
    'flash': [r'\bFLASH[- ]?seq(?:-UMI)?\b'],
    'ripseq': [r'\bRIP[- ]?seq\b'],
    'snrnaseq': [r'\bsnRNA(?:[- ]?seq)?\b', r'\bsingle[- ]nucle(?:us|i) RNA(?:[- ]?seq| sequencing)?\b'],
    'snatacseq': [r'\bsnATAC(?:[- ]?seq)?\b',r'\bsingle[- ]nucle(?:us|i) ATAC(?:[- ]?seq| sequencing)?\b'],
    'scrnaseq': [r'\b(?:scRNA[- ]?seq|single[- ]cell RNA(?:[- ]?seq| sequencing))\b'],
    'nascent': [r'\bnascent RNA(?:/DNA)? (?:capture|sequencing)\b'],
    'lrs': [r'\bLRS\b'],
    'srs': [r'\bSRS\b'],
    'ont_rnaseq': [r'\b(?:Nanopore|ONT) RNA[- ]?seq\b'],
    # v1.7.0 Stage E (E1): branch markers that GEO submitters use for parallel
    # assays in shared protocols. Without these the sibling branch text is not
    # recognised as a named branch and leaks into the current member's task
    # evidence (Stage B T1/T2, Stage C B1_*). Each name is a *branch label*
    # only; it never establishes current-library identity by itself.
    'ribosome_profiling': [r'\bribosom(?:e|al) profil\w*\b', r'\bRibo[- ]?seq\b', r'\bRiboSeq\b',
                           r'\bribosome[- ](?:protected )?footprint\w*\b', r'\bRibosome footprints?\b'],
    'nascent_labeling': [r'\bPRO[- ]?seq\b', r'\bGRO[- ]?seq\b', r'\bNET[- ]?seq\b',
                         r'\b4sU[- ]?seq\b', r'\bTT[- ]?seq\b', r'\bBRIC[- ]?seq\b',
                         r'\bSLAM[- ]?seq\b'],
    'trap': [r'\bTRAP\b', r'\bRiboTag\b', r'\bEC[- ]?TRAP\b'],
    'chirp': [r'\bChIRP\b'],
    'quantseq': [r'\bQuant[- ]?seq\b'],
    'bisulfite': [r'\bbisulfite[- ]?seq\b', r'\bWGBS\b', r'\bEM[- ]?seq\b'],
    'atacseq': [r'\bATAC[- ]?seq\b'],
    'cuttag': [r'\bCUT&Tag\b', r'\bCUT&RUN\b'],
    'tssseq': [r'\bTSS[- ]?seq\b', r'\bCappable[- ]?seq\b', r'\bRAMPAGE\b', r'\bCLAM[- ]?Cap\b'],
    'polya_tail': [r'\bTAIL[- ]?seq\b', r'\bPAL[- ]?seq\b', r'\bGMUCT\b', r'\b3P[- ]?seq\b'],
    'rnaseq': [r'(?<!small )(?<!MeRIP-)(?<!Native )(?<!direct )(?<!short-read )\b(?:mRNA|total RNA|RNA)[- ]?seq\b'],
}


def assay_keys(rows):
    text=' '.join(v for _,_,v in rows).replace('_',' ')
    keys={key for key,patterns in ASSAY_LABELS.items() if any(re.search(p,text,re.I) for p in patterns)}
    if keys-{'rnaseq'}:keys.discard('rnaseq')
    return keys


def marker_assay_key(text):
    for key,patterns in ASSAY_LABELS.items():
        if any(re.search(p,text,re.I) for p in patterns):return key
    return ''


def explicit_condition_branch(row, fields):
    """Use declared current conditions; unlabelled alternatives are not defaults."""
    if row[0] not in {'extract_protocol_ch1','library_construction_protocol','experimental_protocol','data_processing','growth_protocol_ch1','treatment_protocol_ch1'}:
        return None
    value=row[2]
    label=' '.join(v for _,_,v in field_values(fields,'title','description','source_name_ch1','characteristics_ch1'))
    # Repeated preparation clauses explicitly belonging to named cell lines
    # are alternatives, even when they share the same sequencing platform.
    cell_branches=list(re.finditer(r'\bRNA[- ]seq libraries for (.+?) cells\b',value,re.I))
    if len({m[1].lower() for m in cell_branches})>1:
        current_lines=[re.sub(r'[^a-z0-9]','',m[1].lower()) for _,_,v in field_values(fields,'characteristics_ch1')
                       if (m:=re.match(r'cell line:\s*(.+)',v,re.I))]
        selected=[]
        for i,m in enumerate(cell_branches):
            name=re.sub(r'[^a-z0-9]','',m[1].lower())
            if name in current_lines:
                selected.append((row[0],row[1],value[m.start():cell_branches[i+1].start() if i+1<len(cell_branches) else len(value)].strip()))
        prefix=value[:cell_branches[0].start()].strip()
        return ([(row[0],row[1],prefix)] if prefix and selected else [])+selected
    numeric=list(re.finditer(r'\b(?:Experiment|Sample)\s+(\d+)(?:\s*[-–]\s*(\d+))?\s*:',value,re.I))
    if len(numeric)>1:
        current={int(n) for n in re.findall(r'\b(?:experiment|sample)\s*(\d+)(?!\d)',label,re.I)}
        selected=[]
        for index,marker in enumerate(numeric):
            numbers=set(range(int(marker[1]),int(marker[2] or marker[1])+1))
            if not current & numbers:continue
            end=numeric[index+1].start() if index+1<len(numeric) else len(value)
            segment=value[marker.start():end].strip()
            # Multiple orphan numbered modules inside a Sample/Experiment
            # block cannot be assigned safely to that block's library. Retain
            # the raw row for audit, but do not borrow any of those methods.
            if len(re.findall(r'\([0-9]+\)\s',segment))>1:return []
            selected.append((row[0],row[1],segment))
        prefix=value[:numeric[0].start()].strip()
        return ([(row[0],row[1],prefix)] if prefix and selected else [])+selected
    roman=list(re.finditer(r'\((?:i|ii|iii|iv|v)\)\s*',value,re.I))
    if len(roman)<2:return None
    pieces=[value[m.end():roman[i+1].start() if i+1<len(roman) else len(value)].strip() for i,m in enumerate(roman)]
    conditions={'cell_line':r'\bfor\s+cell[- ]line\s+samples?\b','tissue':r'\bfor\s+tissue\s+samples?\b','blood':r'\bfor\s+(?:peripheral )?blood\s+samples?\b'}
    if not any(re.search(pattern,piece,re.I) for piece in pieces for pattern in conditions.values()):return None
    current=set()
    if re.search(r'\bcell[- ]line\s*[:=]\s*(?!N/A\b|NA\b|none\b|not applicable\b|unknown\b)\S',label,re.I):current.add('cell_line')
    if re.search(r'\btissue\s*[:=]\s*(?!N/A\b|NA\b|none\b|not applicable\b|unknown\b)\S',label,re.I) and 'cell_line' not in current:current.add('tissue')
    if re.search(r'\b(?:peripheral )?blood\b',label,re.I):current.add('blood')
    selected=[(row[0],row[1],piece) for piece in pieces if any(key in current and re.search(pattern,piece,re.I) for key,pattern in conditions.items())]
    prefix=value[:roman[0].start()].strip()
    return ([(row[0],row[1],prefix)] if prefix and selected else [])+selected


def current_observation_method(fields):
    label = ' '.join(v for _, _, v in field_values(fields, 'title', 'description', 'source_name_ch1', 'characteristics_ch1'))
    methods = set()
    if re.search(r"(?<!pseudo-)(?<!pseudo )\bbulk\s*RNA(?:[- ]?seq| sequencing)?\b", label, re.I):
        methods.add('bulk')
    if re.search(r"\b(?:snRNA(?:[- ]?seq)?|single[- ]nucle(?:us|i) RNA)\b", label, re.I):
        methods.add('snrna')
    if re.search(r"\b(?:snATAC(?:[- ]?seq)?|single[- ]nucle(?:us|i) ATAC)\b", label, re.I):
        methods.add('snatac')
    if re.search(r"\b(?:scRNA[- ]?seq|single[- ]cell RNA)\b", label, re.I):
        methods.add('cell')
    if re.search(r"\bSmart[- ]?seq2\b", label, re.I) and re.search(r"number of cells sorted:\s*1(?:\.0)?(?:\b|$)", label, re.I):
        methods.add('smartseq2')
    if re.search(r"\b10x\s+(?:RNA[- ]?seq|HTO|GEX|ADT|VDJ)\b", label, re.I):
        methods.add('tenx')
    return methods


def resolved_workflow_branch(row, fields):
    """Assign paired current workflows before interpreting any axis.

    A lone opposing declaration is retained. Branch separation requires actual
    alternative workflows in the protocols, plus an unambiguous current method.
    Generic RNA-Seq archive titles cannot replace a specific current identity.
    """
    if row[0] not in {'extract_protocol_ch1', 'library_construction_protocol', 'experimental_protocol',
                       'growth_protocol_ch1', 'treatment_protocol_ch1', 'data_processing'}:
        return None
    protocols = field_values(fields, 'extract_protocol_ch1', 'library_construction_protocol', 'experimental_protocol')
    all_text = ' '.join(v for _, _, v in protocols)
    current = current_observation_method(fields)
    if not current and re.search(r"Library Preparation for Bulk RNA[- ]?seq", row[2], re.I) and re.search(r"Library Preparation for Single[- ]cell RNA[- ]?seq", row[2], re.I):
        # Explicit alternative library methods without a current method tag
        # are unassigned evidence, not opposing same-library declarations.
        return []
    if len(current) != 1:
        return None
    chosen = next(iter(current))
    paired_bulk = bool(re.search(r"\b(?:For bulk\s*RNA|Library Preparation for Bulk RNA|Bulk RNA\s+(?:was\s+|were\s+)?(?:extracted|isolated|purified|prepared))", all_text, re.I))
    paired_cell = bool(re.search(r"\b(?:For (?:snRNA|snATAC|scRNA)|For single[- ](?:cell|nucleus) RNA|Library Preparation for Single[- ]cell RNA)", all_text, re.I))
    tail = re.search(r"\bFor snRNA[- ]?seq analysis\b", row[2], re.I)
    if chosen == 'bulk' and tail:
        prefix = row[2][:tail.start()].strip()
        return [(row[0], row[1], prefix)] if prefix else []
    if not (paired_bulk and paired_cell):
        return None
    text = row[2]
    # Experiment records may merge a prefix method header and a later kit list.
    # Assign the list's postfix qualifiers before parsing prefix headers: a
    # "for snRNA-seq" after a kit owns that kit, not the preceding bulk process.
    kit_header = re.search(r"\blibraries were prepared using\b", text, re.I)
    if kit_header and re.search(r"\bfor bulk\s*RNA[- ]?seq\b", text[kit_header.end():], re.I):
        kit_end = re.search(r"[.;](?:\s+|$)", text[kit_header.end():])
        end = kit_header.end() + kit_end.end() if kit_end else len(text)
        kit_list = text[kit_header.end():end]
        pieces = re.split(r",\s*|\s+and\s+(?!(?:snRNA|snATAC|scRNA|bulk\s*RNA)[- ]?seq\b)", kit_list, flags=re.I)
        selected = []
        for piece in pieces:
            kinds = set()
            if re.search(r"for bulk\s*RNA[- ]?seq", piece, re.I): kinds.add('bulk')
            if re.search(r"for snRNA[- ]?seq", piece, re.I): kinds.add('snrna')
            if re.search(r"\b(?:snATAC[- ]?seq|Single Cell ATAC platform)\b", piece, re.I): kinds.add('snatac')
            if re.search(r"for scRNA[- ]?seq", piece, re.I): kinds.add('cell')
            if chosen in kinds:
                selected.append((row[0], row[1], piece.strip()))
        scoped = []
        for segment in (text[:kit_header.start()].strip(), text[end:].strip()):
            if segment:
                branch = resolved_workflow_branch((row[0], row[1], segment), fields)
                scoped.extend(branch if branch is not None else [(row[0], row[1], segment)])
        if selected:
            scoped.append((row[0], row[1], kit_header[0]))
            scoped.extend(selected)
        return scoped
    # Prefix headers may jointly own a process: For snRNA-seq and snATAC-seq.
    header = re.compile(r"\bFor\s+(?P<methods>(?:(?:snRNA|snATAC|scRNA)[- ]?seq(?:\s+and\s+(?:snRNA|snATAC|scRNA)[- ]?seq)?|bulk\s*RNA[- ]?seq|single[- ]cell RNA\s*(?:sequencing|[- ]?seq)))\s*(?:analysis[^,]*|:)?,?", re.I)
    preparation = re.compile(r"Library Preparation for (?P<methods>Single[- ]cell RNA[- ]?seq(?:\s*\((?:SmartSeq2|10x Genomics)\))?|Bulk RNA[- ]?seq)\.?", re.I)
    bulk_process = re.compile(r"\b(?P<methods>Bulk RNA)(?=\s+(?:was\s+|were\s+)?(?:extracted|isolated|purified|prepared))", re.I)
    markers = list(preparation.finditer(text)) or sorted(list(header.finditer(text)) + list(bulk_process.finditer(text)), key=lambda marker: marker.start())
    if markers:
        selected = []
        prefix = text[:markers[0].start()].strip()
        if prefix:
            selected.append((row[0], row[1], prefix))
        for i, marker in enumerate(markers):
            methods = marker['methods']
            kinds = set()
            if re.search(r"bulk\s*RNA", methods, re.I): kinds.add('bulk')
            if re.search(r"snRNA", methods, re.I): kinds.add('snrna')
            if re.search(r"snATAC", methods, re.I): kinds.add('snatac')
            if re.search(r"scRNA|single[- ]cell", methods, re.I): kinds.add('cell')
            if re.search(r"SmartSeq2", methods, re.I): kinds.add('smartseq2')
            if re.search(r"10x Genomics", methods, re.I): kinds.add('tenx')
            if chosen in kinds:
                end = markers[i + 1].start() if i + 1 < len(markers) else len(text)
                selected.append((row[0], row[1], text[marker.start():end].strip()))
        return selected
    # Separate repeated extraction occurrences can have a cellular clause even
    # though the paired method headers live in another occurrence.
    if chosen == 'bulk':
        clauses = re.split(r"(?<=[.;])\s+", text)
        relevant = [clause for clause in clauses if not re.search(r"\bSingle nuclei were extracted\b|\bSingle[- ]cell sorting\b", clause, re.I)]
        if relevant != clauses:
            return [(row[0], row[1], clause) for clause in relevant]
    return None


def explicit_parallel_workflow_branch(row,fields):
    value=row[2]
    label=' '.join(v for _,_,v in field_values(fields,'title','description','characteristics_ch1'))
    # Explicit paired assay headers, including a compound population header.
    markers=list(re.finditer(r'\bFor (?P<assay>mRNA[- ]seq and ONT long[- ]read sequencing|scRNA[- ]seq),',value,re.I))
    if len(markers)>=2:
        current_cell=bool(re.search(r'\b(?:scRNA[- ]seq|single[- ]cell RNA)\b',label,re.I))
        current_bulk=bool(re.search(r'\bONT long[- ]read sequencing\b|\bmRNA[- ]seq\b',label,re.I))
        if current_cell!=current_bulk:
            selected=[]
            for i,m in enumerate(markers):
                if m['assay'].lower().startswith('scrna')!=current_cell:continue
                selected.append((row[0],row[1],value[m.start():markers[i+1].start() if i+1<len(markers) else len(value)].strip()))
            return selected
    # A current explicitly named ONT population workflow does not inherit the
    # separate single-cell library construction sentence in this paragraph.
    if re.search(r'\bONT long[- ]read sequencing\b',label,re.I) and not re.search(r'\b(?:single[- ]cell RNA|scRNA[- ]seq)\b',label,re.I):
        split=re.search(r'\bSingle[- ]cell RNA sequencing libraries were generated\b',value,re.I)
        if split and re.search(r'ONT long[- ]read sequencing library construction',value[:split.start()],re.I):
            return [(row[0],row[1],value[:split.start()].strip())]
    molecular=list(re.finditer(r'(?P<rna>\b(?:Nanopore )?direct RNA libraries\b)|(?P<cdna>\b(?:For )?whole transcriptome cDNA sequencing\b|\bNanopore whole transcriptome libraries were prepared\b.{0,80}\bcDNA\b)',value,re.I))
    if any(m['rna'] for m in molecular) and any(m['cdna'] for m in molecular):
        current_rna=bool(re.search(r'\bdirect RNA\b',label,re.I))
        current_cdna=bool(re.search(r'\bcDNA[- ](?:seq|AS)\b|\bwhole transcriptome cDNA\b',label,re.I))
        if current_rna!=current_cdna:
            selected=[]
            prefix=value[:molecular[0].start()].strip()
            if prefix:selected.append((row[0],row[1],prefix))
            for i,m in enumerate(molecular):
                if bool(m['rna'])!=current_rna:continue
                selected.append((row[0],row[1],value[m.start():molecular[i+1].start() if i+1<len(molecular) else len(value)].strip()))
            return selected
    return None


def _named_protocol_branch_impl(row, fields):
    """Select the current assay's explicitly named protocol/processing branch.

    GEO commonly repeats a multi-assay paragraph for every GSM. Branch headers
    occur as ``For X:``, ``X Library:``, ``X:`` or ``for X,`` and may occur in
    data_processing as well as construction fields. A prefix before the first
    header is retained as shared text; a mismatched named branch is not. None
    means no attributable split, while [] records a named but unassigned row.
    """
    if row[0] not in {'extract_protocol_ch1','library_construction_protocol','experimental_protocol','data_processing','growth_protocol_ch1','treatment_protocol_ch1'}:
        return None
    tissue_headers=list(re.finditer(r'\bFor ([A-Za-z]+) transcriptomes,',row[2]))
    if len(tissue_headers)>1:
        tissue=' '.join(v.partition(':')[2] for _,_,v in field_values(fields,'characteristics_ch1') if v.lower().startswith('tissue:'))
        def stem(word):return re.sub(r'ies$','y',word.lower()).rstrip('s')
        current={stem(w) for w in re.findall(r'[A-Za-z]+',tissue)}
        chosen=[i for i,m in enumerate(tissue_headers) if stem(m[1]) in current]
        if len(chosen)==1:
            i=chosen[0];return [(row[0],row[1],row[2][tissue_headers[i].start():tissue_headers[i+1].start() if i+1<len(tissue_headers) else len(row[2])])]
        return []
    inst=' '.join(v for _,_,v in field_values(fields,'instrument_model','platform_title'))
    # v1.7.0 Stage E (E1): a protocol row that enumerates several sample ranges
    # ("Samples 1-42: ... / Samples 43-54: ...") describes different libraries.
    # The current member's ordinal is not part of the classifier input, so the
    # row is kept as a named-but-unassigned row instead of lending one range's
    # assay text to every member (Stage B GSE52799 class).
    if len(re.findall(r'(?i)\bSamples?\s+\d+\s*[-–−]\s*\d+\s*:',row[2]))>1:
        return []
    if re.search(r'PacBio|Sequel|Revio',inst,re.I) and re.search(r'for bulk RNA-seq and PacBio Isoform',row[2],re.I) and re.search(r'for Single-cell RNA-seq',row[2],re.I):
        clauses=re.split(r'(?<=[.;])\s+',row[2])
        return [(row[0],row[1],v) for v in clauses if not re.search(r'for Single-cell RNA-seq',v,re.I)]
    imaging=clauses_with_positive_context(field_values(fields,'platform_title'),[r'\b(?:CosMx|MERFISH)\b'])
    if imaging and not field_values(fields,'instrument_model') and re.search(r'\b(?:snPATHO|Single Nucleus RNA sequencing)\b',row[2],re.I):
        return []
    length_headers=list(re.finditer(r'(?i)\bFor (?:cell line )?(short|long)[- ]read samples,',row[2]))
    if {m[1].lower() for m in length_headers}=={'short','long'}:
        instrument=' '.join(v for _,_,v in field_values(fields,'instrument_model','instrument_platform','platform_title'))
        kind='long' if re.search(r'PacBio|Sequel|Revio|Nanopore|GridION|MinION|PromethION',instrument,re.I) else 'short' if re.search(r'Illumina|NovaSeq|HiSeq|NextSeq|MiSeq',instrument,re.I) else ''
        if kind:
            selected=[]
            if length_headers[0].start():selected.append((row[0],row[1],row[2][:length_headers[0].start()]))
            for i,m in enumerate(length_headers):
                if m[1].lower()==kind:selected.append((row[0],row[1],row[2][m.start():length_headers[i+1].start() if i+1<len(length_headers) else len(row[2])]))
            return selected
    parallel=explicit_parallel_workflow_branch(row,fields)
    if parallel is not None:return parallel
    condition=explicit_condition_branch(row,fields)
    if condition is not None:return condition
    workflow=resolved_workflow_branch(row,fields)
    if workflow is not None:return workflow
    current_label=' '.join(v for _,_,v in field_values(fields,'title','description','characteristics_ch1'))
    all_protocol=' '.join(v for _,_,v in field_values(fields,'extract_protocol_ch1','library_construction_protocol','experimental_protocol'))
    if (re.search(r'\bbulk RNA(?:[- ]?seq| sequencing)\b',current_label,re.I) and
        re.search(r'\bsingle[- ]cell RNA(?:[- ]?seq| sequencing)\b',row[2],re.I) and
        not re.search(r'\bbulk RNA(?:[- ]?seq| sequencing| (?:was |were )?(?:extracted|isolated|prepared))\b',all_protocol,re.I)):
        return None  # Opposing current source declarations have no matched alternate bulk workflow.
    # Fallback for prose that switches between platform branches without assay
    # headers. Neutral sentences inherit the most recent named platform; text
    # before the first platform is shared. This is used only when assay-header
    # parsing below cannot assign the row.
    ont_pattern=(r'\b(?:GridION|MinION|PromethION)\b|\b(?:ONT|Oxford Nanopore|Nanopore|dRNA-ONT)\b.{0,55}'
                 r'\b(?:sequenc\w*|reads?|data|platform|librar\w*|flowcells?|basecall\w*|kit)\b|'
                 r'\b(?:sequenc\w*|reads?|data|platform|librar\w*|basecall\w*)\b.{0,35}\b(?:ONT|Oxford Nanopore|Nanopore)\b')
    pacbio_pattern=(r'\b(?:Sequel(?: IIe?)?|Revio|SMRT(?:bell)?)\b|\b(?:PacBio|Pacific Biosciences)\b.{0,55}'
                    r'\b(?:sequenc\w*|reads?|data|platform|librar\w*|adapters?|SMRT|Sequel|HiFi|CCS)\b|'
                    r'\b(?:sequenc\w*|reads?|data|platform|librar\w*)\b.{0,35}\b(?:PacBio|Pacific Biosciences)\b')
    # A vendor name on a reagent is not a sequencing branch.  Short-read
    # branch evidence must describe reads, sequencing, data, or an instrument.
    short_pattern=(r'\bshort[- ]read\b|\bIllumina\b(?=[),;])|\bIllumina\b.{0,45}\b(?:sequenc\w*|RNA[- ]?seq|reads?|data|platform|HiSeq|NextSeq|NovaSeq|MiSeq)\b|'
                   r'\b(?:HiSeq|NextSeq|NovaSeq|MiSeq|Genome Analyzer)\b')
    platform_patterns=[('ont',ont_pattern),('pacbio',pacbio_pattern),('short',short_pattern)]
    instrument=' '.join(v for _,_,v in field_values(fields,'instrument_model','instrument_platform','platform_title'))
    label=' '.join(v for _,_,v in field_values(fields,'title','description','characteristics_ch1'))
    instrument_patterns=[('ont',r'\b(?:ONT|Oxford Nanopore|Nanopore|GridION|MinION|PromethION)\b'),
                         ('pacbio',r'\b(?:PacBio|Pacific Biosciences|SMRT|Sequel(?: IIe?)?|Revio)\b'),
                         ('short',r'\b(?:Illumina|HiSeq|NextSeq|NovaSeq|MiSeq|Genome Analyzer|short[- ]read)\b')]
    declared={p for p,pattern in instrument_patterns if re.search(pattern,instrument,re.I)}
    labelled={p for p,pattern in platform_patterns if re.search(pattern,label,re.I)}
    current_platform=next(iter(declared)) if len(declared)==1 else (next(iter(labelled)) if len(labelled)==1 else '')
    def platform_scope():
        if not current_platform:return None
        # A statement expressly about this library is not a platform sibling.
        # Retain it even when another occurrence names the declared instrument.
        if re.search(r'\b(?:this|the current) librar(?:y|ies)\b.{0,80}\bsequenc', row[2], re.I):
            return None
        row_platforms={p for p,pattern in platform_patterns if re.search(pattern,row[2],re.I)}
        # An explicitly incompatible platform clause belongs to the parallel
        # library, even when the submitter repeated it as a separate field
        # occurrence rather than placing both alternatives in one paragraph.
        # But a lone mismatch is a real same-object technology conflict (for
        # example ONT construction with a Sequel instrument), not a branch to
        # discard: require another protocol occurrence naming the current
        # platform before treating this occurrence as parallel.
        if len(row_platforms)==1:
            if current_platform in row_platforms:return None
            protocol_rows=field_values(fields,'extract_protocol_ch1','library_construction_protocol','experimental_protocol','data_processing')
            has_current_elsewhere=any(other!=row and any(p==current_platform and re.search(pattern,other[2],re.I)
                                      for p,pattern in platform_patterns) for other in protocol_rows)
            if has_current_elsewhere:
                prefix=[]
                for clause in re.split(r'(?<=[.;])\s+',row[2]):
                    if any(re.search(pattern,clause,re.I) for _,pattern in platform_patterns):break
                    prefix.append((row[0],row[1],clause))
                # Only independently stated upstream RNA/cell preparation is
                # shared. An unrelated neutral sentence is not a branch match.
                if clauses_with_positive_context(prefix,RNA_EXTRACTION+CELL_RESOLVED):return prefix
                return []
            return None
        if len(row_platforms)<2:return None
        # Some SOFT records concatenate procedures as ``analysis.RNA was``.
        # Restore that evident sentence boundary before assigning branches.
        split_value=re.sub(r'(?<=[a-z)])\.(?=[A-Z][a-z]+\s+(?:was|were|is|are))','. ',row[2])
        clauses=[norm(c) for c in re.split(r'(?<=[.;])\s+',split_value) if norm(c)]
        branch='';selected=[]
        for clause in clauses:
            named={p for p,pattern in platform_patterns if re.search(pattern,clause,re.I)}
            # An explicit new RNA extraction/preparation from biological
            # material starts a new library process; it must not inherit a
            # preceding DNA/other-platform branch merely by sentence order.
            process_restart=bool(re.search(
                r'\bRNA (?:was|were|is|are) (?:extracted|isolated|prepared) from\b|'
                r'\b(?:extract|isolate|prepare)(?:ed|ing)? RNA from\b',clause,re.I))
            if process_restart and not named:
                branch=''
            if len(named)==1:branch=next(iter(named))
            if not branch or branch==current_platform:selected.append((row[0],row[1],clause))
        return selected
    # v1.7.0 Stage E (E1): extend the branch-marker vocabulary with the assay
    # names GEO actually uses for parallel branches (ribosome profiling/Ribo-seq,
    # PRO/GRO/NET/4sU/TT/BRIC, TRAP/RiboTag, ChIRP, QuantSeq, bisulfite/WGBS/EM-seq,
    # ATAC, CUT&Tag/CUT&RUN, TSS/Cappable/RAMPAGE, TAIL/PAL/GMUCT/3P). A recognised
    # marker only lets the existing branch machinery attribute or drop a row; it is
    # never by itself current-library evidence.
    # v1.7.0 Stage F (F-P6): GEO prefixes the IP branch with a protein or tag
    # ("Ψ-RIP seq", "CFIm25-RIP seq"). Recognising the prefix lets this same
    # branch machinery drop the IP sentence from the parallel RNA-seq member
    # while the IP member keeps it. It is a branch label, not a task decision.
    known=r'(?:ribosome profil\w*|ribosomal profil\w*|Ribo[- ]?seq|RiboSeq|ribosome[- ](?:protected )?footprint\w*|PRO[- ]?seq|GRO[- ]?seq|NET[- ]?seq|4sU[- ]?seq|TT[- ]?seq|BRIC[- ]?seq|SLAM[- ]?seq|RiboTag|EC[- ]?TRAP|TRAP|ChIRP|Quant[- ]?seq|bisulfite[- ]?seq|WGBS|EM[- ]?seq|ATAC[- ]?seq|CUT&Tag|CUT&RUN|TSS[- ]?seq|Cappable[- ]?seq|RAMPAGE|CLAM[- ]?Cap|TAIL[- ]?seq|PAL[- ]?seq|GMUCT|3P[- ]?seq|snRNA[- ]?seq|snATAC[- ]?seq|Bulk RNA[- ]?seq|PacBio Isoform Sequencing \(Iso[- ]seq\)|Single[- ]cell RNA[- ]?seq|Akron[- ]SMRT|Akron ?3|Akron ?5|Nascent RNA(?:/DNA)? capture|(?:[A-Za-z0-9Ψψ]{1,20}[- ]?)?RIP[- ]?Seq|Nanopore RNA[- ]?Seq|scRNA[- ]?seq|single[- ]cell RNA sequencing|LRS|SRS|iCLIP(?:[- ]?seq)?|eCLIP(?:[- ]?seq)?|sCLIP(?:[- ]?seq)?|PAR[- ]?CLIP|hiCLIP|MeRIP(?:[- ]?seq)?|m6A[- ]?seq|ONT direct RNA sequencing|direct RNA sequencing|Native RNA[- ]?Seq|R00\d[- ]?ONT[- ]?DRS|R00\d[- ]?DRS|small[ -]?RNA[- ]?seq|sRNA[- ]?seq|piRNA[- ]?seq|mRNA[- ]?seq|total RNA[- ]?seq|RNA[- ]?seq|CAGE(?:\s*&\s*Iso[- ]?seq)?|Iso[- ]?seq|CLASH|ChIP[- ]?seq|(?:PacBio[- ]?)?DNA[- ]?seq|Omega[- ]?seq|FLASH[- ]?seq(?:-UMI)?)'
    # v1.7.0 Stage E (E1): allow an optional ' samples' token between the assay
    # name and the separator ('Ribosome profiling samples: ...').
    # v1.7.0 Stage F (F-P5): GEO also labels parallel branches with a bracketed
    # assay tag ("[Cappable-seq] RNA was extracted ...", "[3'-RACE] ...") and
    # with a construction header ("SmallRNA-seq libraries were prepared ...").
    # Both are named branch headers: they let the existing machinery attribute
    # the clause to its own branch instead of lending it to every member.
    pattern=rf'(?:(?<=^)|(?<=[.;])\s*|\s{{2,}})(?:\[(?P<bassay>(?i:{known}))\]|(?i:(?:Similarly,\s*)?for\s+)?(?P<assay>(?i:{known})|[A-Z][A-Z0-9]+(?:-[A-Z0-9]+)+)(?i:\s+librar(?:y|ies))?(?i:\s+samples?)?(?:\s*\([^()]{{0,80}}\))?\s*(?:[:,]|[–—-]\s+|(?<=capture)\s+(?:was|were)(?=\s+performed)|(?:were|was)\s+(?:prepared|generated|constructed|made|produced)\b))'
    markers=list(re.finditer(pattern,row[2]))
    if not markers:
        pattern=rf'(?i)(?:^|;\s*)(?:for\s+)?(?P<assay>{known})(?:\s+librar(?:y|ies))?\s*[:,]'
        markers=list(re.finditer(pattern,row[2]))
    label_rows=field_values(fields,'title','description','characteristics_ch1')
    current=assay_keys(label_rows)
    label=' '.join(v for _,_,v in label_rows)
    if not markers:
        leading_keys=assay_keys([('protocol_prefix',1,row[2].split('.',1)[0])])
        if current and leading_keys and not leading_keys & current and re.match(r'(?i)^nascent RNA(?:/DNA)? capture',row[2]):return []
        lead=re.match(rf'(?i)^(?P<assay>{known})\b',row[2])
        if not lead:return platform_scope()
        key=marker_assay_key(lead['assay'])
        return [row] if key in current else ([] if current else None)
    matched=[]
    for i,m in enumerate(markers):
        assay=m['assay'] or m['bassay'];keys=assay_keys([('protocol_branch',1,assay)]);key=marker_assay_key(assay)
        tokens=re.findall(r'[A-Za-z0-9]+',assay)
        literal=r'(?<![A-Za-z0-9])'+r'[-_ ]*'.join(map(re.escape,tokens))+r'(?![A-Za-z0-9])'
        if (keys and keys & current) or (keys=={'ont_rnaseq'} and current_platform=='ont') or ('isoseq' in keys and current_platform=='pacbio') or (not keys and re.search(literal,label,re.I)):
            value=row[2][m.start():markers[i+1].start() if i+1<len(markers) else len(row[2])].strip()
            if key=='merip' and re.search(r'\binput\b|[_-]input\b',label,re.I):
                value=re.split(r'\bParallel m6A Immunoprecipitation\b',value,flags=re.I)[0].strip()
            platforms={p for p,pattern in platform_patterns if re.search(pattern,value,re.I)}
            if current_platform and len(platforms)==1 and current_platform not in platforms:
                has_current_branch=any(any(p==current_platform and re.search(pattern,row[2][other.start():markers[j+1].start() if j+1<len(markers) else len(row[2])],re.I) for p,pattern in platform_patterns) for j,other in enumerate(markers))
                if has_current_branch:continue
            if value:matched.append((row[0],row[1],value))
    prefix=row[2][:markers[0].start()].strip(' ;')
    prefix_keys=assay_keys([('protocol_prefix',1,prefix)]) if prefix else set()
    shared=[(row[0],row[1],prefix)] if prefix and (not prefix_keys or prefix_keys & current) else []
    if matched:
        common=[]
        for clause in re.split(r'(?<=[.;])\s+',row[2]):
            keys=assay_keys([('shared_process',1,clause)])
            if len(keys)>1 and keys & current and re.search(r'\band\b',clause,re.I) and re.match(r'(?:The native ends of RNAs|In )',clause):
                common.append((row[0],row[1],clause))
        return shared+matched+common
    if current and shared:return shared
    marker_ids={tuple(sorted(assay_keys([('protocol_branch',1,m['assay'] or m['bassay'])]))) or ((m['assay'] or m['bassay']).lower(),) for m in markers}
    # A lone generic ``For H1-ESC,``-style label can name a sample group,
    # not an assay branch. Only known assay headers or two explicit alternatives
    # make an unmatched row unassigned.
    if len(marker_ids)>1:return []
    if len(markers)==1 and assay_keys([('protocol_branch',1,markers[0]['assay'] or markers[0]['bassay'])])=={'rnaseq'}:
        platform=platform_scope()
        return [row] if platform is None else platform
    if current and any(assay_keys([('protocol_branch',1,m['assay'] or m['bassay'])]) for m in markers):return []
    return platform_scope()


def named_protocol_branch(row, fields):
    cache=_BRANCH_CACHE.get()
    if cache is None:
        return _named_protocol_branch_impl(row,fields)
    # The fields are invariant during one classify_object invocation. Nested
    # invocations get their own context; no cross-member/source reuse occurs.
    key=tuple(row)
    if key not in cache:
        cache[key]=_named_protocol_branch_impl(row,fields)
    return cache[key]


def scope_named_rows(rows, fields):
    result=[]
    for row in rows:
        branch=named_protocol_branch(row,fields)
        result.extend([row] if branch is None else branch)
    return result


def scoped_task_rows(fields):
    """Exclude explicitly parallel protocol branches, never whole study members.

    Returned text remains a substring of the original field for attribution.
    A total-RNA-labelled control does not inherit the shared capture branch.
    Processing of pooled parallel libraries is not library-construction evidence.
    """
    rows = field_values(fields, 'title','description','source_name_ch1','characteristics_ch1','extract_protocol_ch1',
                        'data_processing','library_strategy','library_selection','molecule_ch1','library_construction_protocol','experimental_protocol','series_title',
                        # v1.7.0 Stage E (E5): the member's own treatment protocol is
                        # current-member evidence (GSE167341 pulldown vs Input). It is
                        # admitted only through the same branch scoping as every other
                        # row, so a shared or sibling treatment paragraph cannot lend
                        # its assay to this member.
                        'treatment_protocol_ch1')
    label = ' '.join(v for _,_,v in field_values(fields,'title','characteristics_ch1')).lower()
    total_control = bool(re.search(r'total\s*rna[- ]?seq|molecule subtype: total rna', label))
    strategy={low(v) for _,_,v in field_values(fields,'library_strategy')}
    all_text=' '.join(v for _,_,v in rows)
    parallel_small_broad=bool(re.search(r'RNA-seq libraries \(for mRNA\)',all_text,re.I) and re.search(r'Small RNA',all_text,re.I))
    broad_member=bool(strategy=={'rna-seq'} and re.search(r'mRNA|SMRT',label,re.I))
    result=[]
    for row in rows:
        value=row[2]
        branch=named_protocol_branch(row,fields)
        if branch is not None:
            if parallel_small_broad and broad_member and row[0] in {'extract_protocol_ch1','library_construction_protocol','data_processing'}:
                branch=[b for b in branch if not re.search(r'\b(?:small RNAs?|sRNA)\b',b[2],re.I)]
            result.extend(branch)
            continue
        if total_control and re.search(r'Cas9|ddGMP|gRNA complex', value, re.I):
            continue
        if row[0] == 'data_processing' and re.search(r'pooled|libraries and',value,re.I):
            continue
        if parallel_small_broad and broad_member and row[0] in {'extract_protocol_ch1','library_construction_protocol','data_processing'}:
            result.extend((row[0],row[1],c) for c in re.split(r'(?<=[.;])\s+',value) if not re.search(r'\b(?:small RNAs?|sRNA)\b',c,re.I))
            continue
        result.append(row)
    return result


def task_purpose_rows(rows):
    """Remove multi-assay header names before broad-purpose matching.

    A shared clause such as ``CAGE & Iso-seq: Total RNA was extracted`` may
    describe common input preparation, but the other assay name is not
    evidence that the current library performs that assay.  The process text
    remains available; only the compound identity label is removed here.
    """
    result=[]
    for field,occurrence,value in rows:
        if field=='data_processing' and re.search(r'\bTranscriptome Analysis Console\b',value,re.I):continue
        head,separator,tail=value.partition(':')
        if separator and len(assay_keys([('protocol_branch',1,head)]))>1:
            if norm(tail):result.append((field,occurrence,norm(tail)))
        else:
            result.append((field,occurrence,value))
    return result

BROAD_TRANSCRIPTOME = [
    r"\bprepared\b.{0,100}\busing poly\(?A\)? selection\b",
    r"\bTotal RNA,?\s*Ribo[- ]?zero gold\b",
    r"\bdirect RNA librar(?:y|ies)\b.{0,50}\b(?:prepared|constructed)\b",
    r"\b(?:prepared|constructed)\b.{0,50}\bdirect RNA librar(?:y|ies)\b",
    r"\btotal transcriptome\b",
    r"\b(?:poly\s*\(?A\)?[+]?[- ]?selection|polyA[+]RNA purification)\b.{0,100}\b(?:RNA[- ]seq|sequencing|librar)\b",
    r"\b(?:generation|preparation) of RNA libraries\b.{0,60}\bpolyA[+]RNA purification\b",
    r"\bStranded mRNA Lib Kit\b",
    r"\b(?:SMART[- ]Seq)\s+v\d+\b.{0,60}\b(?:kit|protocol)\b",
    r"\bTrueSeq RNA Sample Preparation\b",

    r"\btranscriptome re[- ]sequencing\b",
    r"\b(?:mRNA|messenger RNA)\s+(?:stranded\s+)?librar(?:y|ies)\b",
    r"\bStranded mRNA Prep(?:,| Kit|\b.{0,12}Ligation)",

    r"\bRNA\b.{0,100}\bpoly\(?A\)? enrichment\b",
    r"\bpoly\(?A\)? enrichment\b.{0,100}\bmRNA\b",
    r"\b(?:whole|global|comprehensive) transcriptom",
    r"\btranscriptome (?:sequencing|profiling|analysis)",
    r"\bgene expression (?:profiling|analysis|quantification)",
    r"\b(?:mrna|total rna|poly\(?a\)?\+? rna)[- ]?(?:seq|sequencing)\b",
    r"\bfull[- ]length (?:mrnas?|rna|cdna|transcript|isoform)",
    r"\bisoform (?:sequencing|discovery|profiling|analysis)",
    r"\bdirect rna sequencing\b",
    r"\bnative (?:long[- ]read )?rna[- ]?seq\b",
    r"\b(?:TruSeq|NEBNext|TruRNA|SMARTer)\b.{0,70}\b(?:mRNA|RNA|cDNA|stranded)\b",
    r"\bStranded mRNA Prep Kit\b",
    r"\bcDNA[- ]PCR sequencing kit\b",
    r"\bdirect cDNA sequencing kit\b",
    r"\bpoly[- ]?\(?A\)?\+?(?: RNA)? enrichment\b.{0,70}\blibrar",
    r"\bpolyA[- ]based mRNA enrichment\b",

    r"\brRNA[- ]depleted librar(?:y|ies)\b",
    r"\b(?:mRNA|total RNA|strand[- ]specific RNA) librar(?:y|ies)\b",
    r"\b(?:ribosomal RNA|rRNA)\b.{0,50}\b(?:removed|depleted)\b.{0,180}\blibrar",
    r"\b(?:poly\(?A\)?[- ]selected|oligo[- ]dT|random primers?)\b.{0,180}\b(?:cDNA|librar|sequenc)",
    r"\b(?:cDNA|librar)\b.{0,180}\b(?:random primers?|poly\(?A\)? selection|rRNA depletion)\b",
    r"\b(?:ribosomal RNA|rRNA) depletion\b.{0,120}\blibrar",
    r"\bgene expression (?:levels? (?:were |was )?)?(?:quantified|measured|profiled)\b",
    r"\b(?:counts? per gene|gene[- ]level counts|for all the genes)\b",
    r"\b(?:strand[- ]specific|directional) RNA[- ]seq librar",
    r"\b(?:TruSeq\d*|True[- ]Seq|Ovation SoLo|KAPA Stranded|Illumina Stranded|SMART[- ]Seq\d*|Rapid Directional)\b.{0,80}\b(?:RNA(?:[- ]?seq)?|mRNA|library|sample prep|protocol)\b",
    r"\b(?:total RNA|mRNA)\s*[–-]\s*Seq\b",
    r"\bcDNA\b.{0,70}\b(?:generated|prepared)\b.{0,50}\bRNA[- ]seq kit\b",
    r"\b(?:PCR[- ]cDNA|cDNA[- ]PCR) (?:barcoding|sequencing) kit\b",
    r"\bpolyadenylated (?:messenger )?RNA\b.{0,160}\b(?:librar|sequenc)",
    r"\boligo[- (]?dT\)?\b.{0,120}\b(?:priming|primer|cDNA|synthes)",
    r"\bIso[- ]?Seq\b.{0,80}\b(?:librar\w*|protocol)\b",
    r"\b(?:librar\w*|protocol)\b.{0,80}\bIso[- ]?Seq\b",
    r"\bIso[- ]?Seq\b.{0,100}\b(?:total RNA|transcript|sequenc\w*)\b",
    r"\b(?:PacBio )?SMRT[- ]?seq\b.{0,80}\blibrary construction\b",
    r"\bfull[- ]length,? (?:5['’][- ]capped )?transcripts\b",
    r"\bmRNA RNA[- ]seq\b",
    r"\bmRNA\b.{0,15}\bRNA[- ]?seq\b",
    r"\blibrary preparation and sequencing of\b.{0,50}\bRNA[- ]?seq data\b",
    r"\bIllumina\b.{0,30}\bRNA[- ]?seq\b",
    r"\bRNA librar(?:y|ies)\b.{0,100}\blong[- ]read cDNA sequencing\b",
    r"\blong[- ]read (?:RNA )?sequencing\b.{0,100}\bcDNA librar(?:y|ies)\b",
    r"\bdifferential(?: gene| transcript)? expression (?:analysis|was calculated)\b",
    r"\btranscript quantification\b",
    r"\bFPKM\b.{0,80}\b(?:calculated|quantified)\b",
    r"^(?:PacBio )?Iso[- ]?Seq(?: protocol)?$",
]


def conventional_rna_construction(rows):
    """Combine attributable current-library steps, retaining their source clauses.

    Input has already passed current-member branch scoping. Ambiguous parallel
    workflows and validation procedures cannot contribute pieces to a chain.
    Repeated fields are a serialization detail, not separate experiments.
    """
    protocols=[r for r in rows if r[0] in {
        'extract_protocol_ch1','library_construction_protocol','experimental_protocol'}]
    ambiguous=r'\b(?:validation|parallel|(?:separate|other) librar(?:y|ies)|previous stud(?:y|ies)|whereas)\b'
    # A retained unresolved alternative blocks cross-occurrence combination.
    groups=[[r] for r in protocols] if any(re.search(ambiguous,r[2],re.I) for r in protocols) else [protocols]
    # Unknown but explicit assay headers still identify distinct branches.
    # The general scope parser may retain an unassigned single header; it
    # must not be stitched to a differently named occurrence here.
    labelled=defaultdict(list)
    for row in protocols:
        header=re.match(r'^(?:For )?([A-Z][A-Z0-9]+(?:-[A-Z0-9]+)+)\s*:',row[2])
        labelled[header[1] if header else ''].append(row)
    if len(labelled)>1 and any(labelled):
        groups=list(labelled.values())
    result=[]
    for group in groups:
        group=[r for r in group if not re.search(ambiguous,r[2],re.I)]
        selection=clauses_with_positive_context(group,[
            r'\bpoly[- ]?A primed\b',
            r'\bpoly[- ]A[- ]selected RNA\b',
            r'\boligo\(dT\)(?:25)?\b.{0,40}\bbead extraction\b',
            r'\bpoly\s*\(?\s*A\s*\)?\s*[+–-]?\s*(?:RNA\s+)?(?:enrich|select|captur|prepar|isolat)',
            r'\b(?:selection|enrichment)\b.{0,90}\boligo\s*[-(]?\s*dT\s*\)?',
            r'\b(?:rRNA|ribosomal RNA)\b.{0,55}\b(?:deplet|remov)',
            r'\b(?:mRNA|messenger RNA)\b.{0,40}\b(?:enriched|isolated|purified|selected) from (?:the )?total RNA\b',
            r'\b(?:mRNAs?|messenger RNA)\b.{0,50}\b(?:enrich|captur|isolat)\w*\b.{0,80}\boligo\s*[-(]?dT',
            r'\b(?:poly\(?A\)?[+]?(?:[- ]tailed)? (?:mRNA|RNA|transcripts?))\b.{0,50}\b(?:isolated|purified|selected|selection)\b',
            r'\bprocessed to obtain polyA[- ]tailed transcripts\b',
            r'\bcDNA was synthesized from the polyA[+] tail\b',
            r'\b(?:mRNA isolation|mRNA capture)\b',
            r'\boligo\s*[-(]?dT\)?\b.{0,55}\b(?:isolate|purify|capture) mRNA\b',
            r'\bmRNA\b.{0,50}\bpurified\b.{0,90}\bpoly[- ]T oligo',
            r'\b(?:RNAs? were depleted of ribosomal RNA|rRNA[- ]depleted RNA)\b',
        ])
        synthesis=clauses_with_positive_context(group,[
            r'\bRNA was reverse transcribed\b.{0,100}\bpoly[- ]?A primed\b',
            r'\bcDNAs?\b.{0,90}\brandom\s+(?:hexamers?|primers?)\b',
            r'\brandom\s+(?:hexamers?|primers?)\b.{0,90}\bcDNAs?\b',
            r'\bRNAs?\b.{0,100}\b(?:converted|reverse[- ]transcribed)\b.{0,70}\bcDNAs?\b',
            r'\bcDNA (?:synthesis|generation|(?:was |were |is |are )synthesized)\b',
            r'\b(?:double[- ]stranded )?cDNA libraries were constructed\b',
            r'\breverse transcription into cDNA\b',
            r'\bconverting polyadenylated mRNAs into double[- ]stranded cDNA\b',
        ])
        sequencing=clauses_with_positive_context(group,[
            r'\bsequencing librar(?:y|ies)\b',
            r'\bligation of sequencing adapt(?:er|or)s\b',
            r'\blibrar(?:y|ies)\b.{0,90}\b(?:sequenced|sequencing|flowcell)\b',
            r'\b(?:adaptors?|adapters?)\b.{0,60}\bfor sequencing\b',
        ])
        # Equivalent transcriptome-library wording needs the actual finishing
        # and sequencing process, never the library noun by itself.
        library=clauses_with_positive_context(group,[r'\btranscriptome librar(?:y|ies)\b.{0,45}\b(?:constructed|prepared)\b'])
        ligation=clauses_with_positive_context(group,[r'\b(?:adaptor|adapter) ligation\b'])
        sequenced=clauses_with_positive_context(group,[r'\bsequencing was performed\b',r'\blibrar(?:y|ies) were sequenced\b'])
        if library and ligation and sequenced:sequencing+=library+ligation+sequenced
        # Complete adapter-bearing RNA-derived library assembly can be
        # described before the instrument sentence or structured RNA-Seq tag.
        assembly=clauses_with_positive_context(group,[r'\b(?:adapt(?:er|or)s?\b.{0,80}\bligat|ligat\w*\b.{0,80}\badapt(?:er|or)s?\b)'])
        library_process=clauses_with_positive_context(group,[r'\blibrar\w*\b.{0,65}\b(?:prepar|construct|ready|quality|fragment)',r'\bgeneration of RNA libraries\b'])
        sequencing_context=clauses_with_positive_context(rows,[r'^RNA[-_]Seq$',r'\bsequenc(?:ed|ing)\b'])
        if assembly and library_process and sequencing_context:sequencing+=assembly+library_process+sequencing_context
        explicit_rna_library=clauses_with_positive_context(group,[r'\bRNA libraries for RNA-seq were constructed\b'])
        extraction=clauses_with_positive_context(group,RNA_EXTRACTION)
        if explicit_rna_library and extraction:result.extend(explicit_rna_library+extraction)
        made=clauses_with_positive_context(group,[r'\b(?:cDNA|RNA) librar(?:y|ies)\b.{0,50}\b(?:constructed|prepared|generated)\b',r'\bgeneration of RNA libraries\b'])
        hairpin=clauses_with_positive_context(group,[r'\bsequencing primer was annealed\b'])
        if made and sequencing_context:sequencing+=made+sequencing_context
        if assembly and hairpin:sequencing+=assembly+hairpin
        # Direct-RNA preparation has no obligatory cDNA synthesis step.
        direct=clauses_with_positive_context(group,[r'\bdirect[- ]?RNA\b.{0,70}\b(?:librar|sequencing|protocol)',r'\bdirect RNA library generation\b'])
        # Current poly(A) input is not enough alone: require its same-library
        # RNA-to-cDNA synthesis and actual adapter/library assembly below.
        material=clauses_with_positive_context([r for r in rows if r[0]=='molecule_ch1'],[r'^poly\s*\(?A\)?[+]? RNA$'])
        if material and synthesis and assembly and sequencing and len(groups)==1:
            result.extend(dict.fromkeys(material+synthesis+assembly+sequencing))
        # Selection plus a declared current RNA library is already a complete
        # broad library identity; absence of an adapter sentence is not absence
        # of conventional preparation. Nouns alone cannot supply this path.
        prepared=clauses_with_positive_context(group,[r'\blibrar(?:y|ies)\b.{0,65}\b(?:prepar|construct)',r'\b(?:prepar|construct)\w*\b.{0,65}\blibrar(?:y|ies)\b'])
        strand_library=clauses_with_positive_context(group,[r'\b(?:directional|non[- ]directional) library\b'])
        current_selection=clauses_with_positive_context([r for r in rows if r[0]=='characteristics_ch1'],[r'\bmolecule subtype:\s*total RNA,?\s*remove rRNA\b'])
        if current_selection and prepared and sequencing_context and len(groups)==1:result.extend(current_selection+prepared+sequencing_context)
        if selection and sequencing_context and (prepared or (synthesis and strand_library)):
            result.extend(dict.fromkeys(selection+prepared+synthesis+strand_library+sequencing_context))
        if selection and synthesis and assembly and sequencing_context:
            result.extend(dict.fromkeys(selection+synthesis+assembly+sequencing_context))
        if selection and direct:
            result.extend(dict.fromkeys(selection+direct))
        if selection and synthesis and sequencing:
            result.extend(dict.fromkeys(selection+synthesis+sequencing))
    return list(dict.fromkeys(result))


def restricted_current_measurement(fields, task_rows):
    """Require current selection identity; shared selection prose is not enough."""
    identity=field_values(fields,'title','description','characteristics_ch1')
    adaptive=clauses_with_positive_context(identity,[
        r'\b(?:gene|master(?:[- ]transcript)?|transcript|exon)[- ]based\b[^.;]{0,100}\b(?:adaptive sampling|cDNA[- ]AS)\b',
    ])
    # Method-labelled selection plus an explicit molecular selection action
    # supports other adaptive formulations without treating `adaptive` alone
    # or a downstream on-target analysis as a measurement restriction.
    method=clauses_with_positive_context(identity,[r'\b(?:RNA|cDNA)\b[^.;]{0,70}\badaptive sampling\b'])
    action=clauses_with_positive_context(task_rows,[r'\benrich or deplete sequences\b',r'\bselectively eject\w* (?:non[- ]target )?molecules\b'])
    if method and action:adaptive+=method+action
    # A current named assay explicitly scoped to a finite gene set can use
    # the study's preselection declaration to interpret that same branch.
    restricted=clauses_with_positive_context(identity,[
        r'\b[\w+-]+[- ]seq\b[^.;]{0,100}\bfor (?:\d+ [\w -]{0,60}genes|splicing factors|transcription factors)\b',
    ])
    definition=clauses_with_positive_context(field_values(fields,'series_overall_design'),[
        r'\b(?:preselected|pre-selected|selected panel of) (?:genes|transcripts|exons)\b',
    ])
    return adaptive+(restricted+definition if restricted and definition else [])

SHORT_TECH = [r"\billumina\b", r"\bhiseq\b", r"\bnovaseq\b", r"\bnextseq\b", r"\bmiseq\b", r"\biseq\b", r"\bbgi[- ]?seq\b", r"\bdnbseq\b", r"\bmgiseq\b"]
SHORT_TECH += [r'\bAVITI\b',r'\bGenoLab\s*M\b',r'\bSURFSeq(?:\s*5000)?\b']
SHORT_TECH += [r'\b(?:Solexa|Genome Analyzer|AB SOLiD|ABI SOLiD|Ion Torrent|Ion Proton|Ion (?:GeneStudio )?S5|454 GS|GS FLX|Helicos)\b']
ONT_TECH = [r"\boxford nanopore\b", r"\bnanopore\b", r"\bminion\b", r"\bgridion\b", r"\bpromethion\b", r"\bflongle\b"]
ONT_TECH += [r'\bSQK-(?:RNA|PCS|PCB|DCS)\d+\b']
PACBIO_TECH = [r"\bpacbio\b", r"\bpacific biosciences\b", r"\bsequel(?: ii| 2)?\b", r"\brevio\b", r"\bsmrt(?:bell)?\b", r"\biso[- ]?seq\b"]
# DNase removal of genomic DNA contamination is RNA-library cleanup, not DNA input.
GENOMIC_DNA_LIBRARY_INPUT = (r'\bgenomic DNA\b(?![^.;]{0,55}\b(?:contaminat\w*|remov\w*|'
                             r'deplet\w*|eliminat\w*|digested|DNase)\b).{0,130}'
                             r'\b(?:fragment\w*|librar\w*|adapter\w*|captur\w*|enrich\w*)\b')


def classify_observation(object_id: str, fields: dict[str, list[str]]) -> dict:
    rows = scope_named_rows(field_values(fields,'title','description','source_name_ch1','characteristics_ch1','extract_protocol_ch1','library_construction_protocol','growth_protocol_ch1','treatment_protocol_ch1','experimental_protocol','library_source'),fields)
    imaging=clauses_with_positive_context(field_values(fields,'platform_title'),[r'\b(?:CosMx|MERFISH)\b'])
    imaging_cells=clauses_with_positive_context(field_values(fields,'data_processing'),[r'\bboundaries of segmented cells\b',r'\bcells without detected transcripts were excluded\b'])
    if imaging and imaging_cells:
        return {'state':'cell_resolved','rule_ids':['OBS_IMAGING_CELL_RESOLVED_V2'],'evidence':ev(object_id,'OBS_IMAGING_CELL_RESOLVED_V2',imaging+imaging_cells)}
    spatial = clauses_with_positive_context(rows, SPATIAL_RESOLVED)
    cellular = clauses_with_positive_context(rows, CELL_RESOLVED)
    partition=clauses_with_positive_context(rows,[r'\b(?:cells|nuclei|cell suspensions|nucleus suspensions)\b.{0,140}\bloaded (?:into|on|onto)\b.{0,30}\bChromium\b'])
    single_cell_process=clauses_with_positive_context(rows,[r"\b(?:Chromium (?:Next GEM )?Single Cell|single[- ]cell [35]['’′ʹ])"])
    if partition and single_cell_process:cellular+=partition+single_cell_process
    # Explicit preparation of a single-cell library (including cDNA and
    # GEM-generating forms) is a process, unlike a suspension or low-input kit.
    cell_library=clauses_with_positive_context(rows,[
        r"\b(?:generat|prepar|construct)\w*\b.{0,70}\bsingle[- ]cell (?:cDNA )?libraries\b",
        r"\blibrar(?:y|ies)\b.{0,110}\b(?:single[- ]cell [35]['’′‘]|single[- ]cell multiome\b)",
        r"\bsingle[- ]cell [35]['’′‘].{0,160}\b(?:generate|generation of) (?:Gel Beads?[- ]in[- ]emulsion|GEM)\b",
        r"\bcell suspensions\b.{0,70}\bgel beads\b.{0,90}\b(?:GEM|gel bead[- ]in[- ]emulsion)\b",
    ])
    cell_library+=clauses_with_positive_context(rows,[r"\bprocessed\b.{0,90}\bfor single[- ]cell capture, cDNA synthesis, and library preparation\b"])
    cell_library+=clauses_with_positive_context(rows,[r"\bsingle[- ]cell capture\b.{0,100}\bcDNA barcoding within droplets\b"])
    cell_library+=clauses_with_positive_context(rows,[r"\bSequencing libraries were prepared\b.{0,130}\bSingle Cell Fixed RNA Sample Preparation\b"])
    gemx=clauses_with_positive_context(rows,[r'\bsingle[- ]cell suspensions\b.{0,140}\bprocessed\b.{0,100}\bChromium GEM-X Gel Bead kits\b'])
    cell_library+=gemx
    cellular+=cell_library
    nucleus_loading=clauses_with_positive_context(rows,[r'\bSingle nucleus suspensions\b.{0,100}\bloaded into the Chromium Controller\b'])
    if nucleus_loading and clauses_with_positive_context(rows,[r'\bcDNA synthesis\b']):cellular+=nucleus_loading
    workflow=clauses_with_positive_context(rows,[r'\bnuclei extraction following\b.{0,90}\bSingle Cell Multiome\b'])
    if workflow:cellular+=workflow
    capture=clauses_with_positive_context(rows,[r'\bloaded on\b.{0,55}\bcartridge\b.{0,55}\bcapture of [0-9,]+ cells\b'])
    if capture:cellular+=capture
    mixed_rt=clauses_with_positive_context(rows,[r"\bSingle[- ]cell suspensions\b.{0,80}\bmixed with reverse transcription mix\b.{0,90}\bSingle[- ]cell [35]['’′] reagent kit protocol"])
    if mixed_rt and clauses_with_positive_context(rows,[r'\bLibraries were generated\b']):cellular+=mixed_rt
    # A suspension is population material prior to library construction unless
    # another clause explicitly says that individual cells retained identity.
    cellular = [r for r in cellular if not (
        re.search(r'\bsingle[- ]cell suspension',r[2],re.I) and
        r not in cell_library and r not in mixed_rt and not (r in partition and single_cell_process) and not re.search(r'\bindividual cells? (?:were )?(?:barcoded|indexed|sequenced|profiled)|\b(?:barcoded gel[- ]bead emulsions|GEM generation|single[- ]cell (?:cDNA )?libraries)\b',r[2],re.I))]
    # v1.7.0 Stage E (E3): "cell line(s) individually barcoded" describes sample
    # multiplexing of a bulk pool, not physical cell-level partitioning; keep
    # clauses that also state a real single-cell process.
    cellular = [r for r in cellular if not (
        re.search(r'\bcell lines?\b', r[2], re.I) and
        not re.search(r'\bsingle[- ](?:cell|nucleus)\b|\bcell barcode\b|\bGEM\b|\b10x\b', r[2], re.I))]
    identity_rows=field_values(fields,'title','description','source_name_ch1','characteristics_ch1')
    direct_cell_identity=clauses_with_positive_context(identity_rows,[
        r'(?<!pseudo[- ])\b(?:single|individual) (?:[a-z0-9+_.-]+ ){0,2}(?:cell|oocyte|blastomere)\b'
    ])
    direct_cell_identity=[r for r in direct_cell_identity if not re.search(r'\bsingle[- ]cell suspension',r[2],re.I)]
    # v1.7.0 Stage E (E3): a negative or non-applicable annotation value
    # ("visual annotation for single cell data: NA") is a record-keeping field,
    # not a declaration that this library is cell-resolved.
    direct_cell_identity=[r for r in direct_cell_identity
                          if not re.search(r':\s*(?:n/?a|none|no|not applicable|absent|false)\s*$', r[2], re.I)]
    cellular += direct_cell_identity
    cellular += clauses_with_positive_context(field_values(fields,"library_source"), [r"^transcriptomic single cell$"])
    cellular += clauses_with_positive_context(field_values(fields,"characteristics_ch1"), [r"^number of cells sorted:\s*1(?:\.0)?$"])
    direct_bulk = clauses_with_positive_context(rows, DIRECT_BULK)
    direct_bulk += clauses_with_positive_context(rows,[r'\bfor bulk\b.{0,60}\bseq\b.{0,60}\blibraries were (?:generated|prepared|constructed)\b'])
    extraction_rows = scope_named_rows(field_values(fields, "extract_protocol_ch1", "extract_protocol", "library_construction_protocol", "description", "title"),fields)
    extraction = clauses_with_positive_context(extraction_rows, RNA_EXTRACTION)
    # v1.7.0 Stage E follow-up (E1 own-branch retention): RNA extraction from
    # tissue, cells or a lysate is an upstream material step that parallel
    # libraries in one study share. Branch scoping must still prevent a sibling
    # assay's *identity* from reaching this member, but it must not erase the
    # current member's own material-preparation evidence (GSE128680
    # GSM3682332: the member's own TRAP row carries the extraction sentence).
    # Only extraction/population material evidence is re-read unscoped; assay
    # identity, special-assay and task evidence keep their branch scoping.
    if not extraction:
        extraction = clauses_with_positive_context(
            field_values(fields, "extract_protocol_ch1", "extract_protocol",
                         "library_construction_protocol", "description", "title"),
            RNA_EXTRACTION)
    # A clause that attaches the extraction to a *sibling* assay's material
    # ("Total RNA was harvested from the Ribo-seq samples ...", "For Ribo-seq,
    # RNA was extracted ...") describes another library, not this member. It
    # must not supply this member's extraction evidence, and it must not be
    # combined with a separately collected population identity (Owner review
    # 6169353149 item 2). Applied to both the scoped and the fallback path.
    # Directional: the clause must take its material *from* the sibling assay's
    # samples or libraries ("RNA was harvested from the Ribo-seq samples").
    # A clause that merely mentions a sibling assay elsewhere is not affected.
    sibling_material = re.compile(
        r'\b(?:from|of|in)\s+(?:the\s+)?(?:ribosomal profiling|ribosome profiling|Ribo[- ]?seq|small RNA|'
        r'ChIP[- ]?seq|ATAC[- ]?seq|CUT&Tag|CUT&RUN|single[- ]cell|10x|QuantSeq|MeRIP|m6A|CLIP|ChIRP|'
        r'nascent RNA|PRO[- ]?seq|GRO[- ]?seq|NET[- ]?seq)\b[^.;]{0,30}'
        r'\b(?:samples?|librar(?:y|ies))\b', re.I)
    extraction = [c for c in extraction if not sibling_material.search(c[2])]
    # Purifying RNA after an already separate reaction/lysate is a downstream
    # cleanup step, not evidence that the observational unit was a population.
    tissue_homogenized=clauses_with_positive_context(extraction_rows,[r'\btissue was homogenized\b'])
    rna_cleanup=clauses_with_positive_context(extraction_rows,[r'\bRNA was further cleaned\b'])
    if tissue_homogenized and rna_cleanup:extraction+=tissue_homogenized+rna_cleanup
    extraction = [r for r in extraction if not re.search(
        r'\bRNA from (?:each|every|the|this) (?:reaction|lysate)\b.{0,55}\bpurif', r[2], re.I)]
    genomic_preparation=clauses_with_positive_context(extraction_rows,[GENOMIC_DNA_LIBRARY_INPUT])
    genomic_library=bool(genomic_preparation) or any(low(v)=='genomic' for _,_,v in field_values(fields,'library_source')) and any('genomic dna' in low(v) for _,_,v in field_values(fields,'molecule_ch1'))
    dna_extraction=clauses_with_positive_context(extraction_rows,[r'\bDNA\b.{0,100}\b(?:extracted|isolated|purified)\b',r'\b(?:extracted|isolated|purified)\b.{0,40}\bDNA\b']) if genomic_library else []
    if genomic_library:
        extraction=[]
        direct_bulk=[]
    material_rows = scope_named_rows(field_values(fields, "source_name_ch1", "characteristics_ch1", "extract_protocol_ch1", "growth_protocol_ch1", "description", "title", "sample_attributes", "biosample_attributes", "sample_description"),fields)
    population = clauses_with_positive_context(material_rows, POPULATION_PROCESS)
    population += population_rna_origin(extraction_rows)
    material_identity_rows = field_values(fields, "source_name_ch1", "characteristics_ch1", "sample_attributes", "biosample_attributes", "description")
    population_identity = clauses_with_positive_context(material_identity_rows, POPULATION_MATERIAL)
    strategies = {low(value) for _, _, value in field_values(fields, "library_strategy")}
    explicit_non_rna_strategy = bool(strategies & NON_RNA_STRATEGIES)
    non_rna_population_path = (explicit_non_rna_strategy or genomic_library) and bool(population_identity) and bool(population or dna_extraction)
    provenance_rows = scope_named_rows(field_values(fields, "extract_protocol_ch1", "library_construction_protocol", "description", "title"),fields)
    provenance = clauses_with_positive_context(provenance_rows, POPULATION_LIBRARY_PROVENANCE)
    # v1.7.0 Stage E (E3): an affinity/capture sentence is not ordinary
    # population-to-library provenance.
    provenance=[r for r in provenance if not re.search(r'\b(?:immunoprecipitat\w*|pulldown|pull[- ]down|CLIP)\b', r[2], re.I)]
    # The same sibling-material guard applies to provenance: a chain that names
    # another assay's samples/libraries is not this member's provenance chain.
    provenance=[r for r in provenance if not sibling_material.search(r[2])]
    # Two linked sentences in one current-library field can establish the
    # origin and RNA preparation without an extraction-method catchphrase.
    for row in provenance_rows:
        origin=clauses_with_positive_context([row],[r'\blibrar(?:y|ies)\b.{0,90}\bfrom\b.{0,110}\b(?:tissue|cell population|pooled cells|biopsy)\b'])
        preparation=clauses_with_positive_context([row],[r'\blibrar(?:y|ies)\b.{0,70}\bfrom\b.{0,70}\b(?:rRNA[- ]depleted|poly[- ]?A\+?[- ]selected)\b.{0,50}\bRNA\b'])
        if origin and preparation:provenance+=origin+preparation

    # Population lysate -> library is an observation fact independent of RNA
    # strategy/source enums. Explicit current reference/blank controls cannot
    # inherit a shared cell-lysate process from experimental samples.
    control_identity=' '.join(v for _,_,v in field_values(fields,'title','description','characteristics_ch1'))
    reference_or_blank=bool(re.search(r'\b(?:technical control|reference rna):\s*(?:T|true|yes)\b|\bnegative lysis buffer\b|\bno[- ]lysate\b|\bno cells\b',control_identity,re.I))
    if not reference_or_blank:
        provenance += clauses_with_positive_context(provenance_rows,[
            r'\blibraries were (?:constructed|prepared|built) directly from cell lysates\b',
            r'\bcell lysates were used directly for\b.{0,60}\blibrary (?:building|construction|preparation)\b',
        ])
    # Branch attribution before conflict resolution: a shared series protocol
    # may describe both ordinary bulk and cell/spatial workflows.  Member-scoped
    # identity decides; a protocol-only opposing branch is a sibling workflow and
    # cannot create a fail-closed conflict or erase a member-scoped declaration.
    identity_fields = {'title', 'description', 'source_name_ch1', 'characteristics_ch1',
                       'library_source', 'sample_attributes', 'biosample_attributes', 'sample_description'}
    cellular_identity = [r for r in cellular if r[0] in identity_fields]
    # A bulk declaration in a linked experiment description is an exact
    # opposing assertion, not a shared series protocol; it must still conflict
    # (tests/test_stage_a_science.py::test_exact_opposing_experiment_still_conflicts).
    bulk_identity_fields = identity_fields - {'description', 'sample_description'}
    direct_bulk_identity = [r for r in direct_bulk if r[0] in bulk_identity_fields]
    if cellular and direct_bulk:
        if cellular_identity and not direct_bulk_identity:
            direct_bulk = []
        elif direct_bulk_identity and not cellular_identity:
            cellular = []
    # A per-cell workflow that appears only in shared protocol prose is not the
    # current bulk member's observation when the same study explicitly describes
    # a parallel bulk library branch and the member identity carries no
    # cell/spatial library declaration.
    if cellular and not cellular_identity:
        member_identity_text = ' '.join(r[2] for r in rows if r[0] in identity_fields)
        # Only downstream-analysis prose is consulted here: a precisely linked
        # experiment fact that declares a bulk library remains a member-scoped
        # assertion and must still conflict (see tests/test_stage_a_science.py).
        protocol_bulk_branch = bool(re.search(r'\bbulk RNA(?:[- ]?seq| sequencing)\b|\b(?:whole[- ]transcriptome|total RNA|mRNA)[- ]?(?:seq|sequencing)\b',
                      ' '.join(r[2] for r in field_values(fields, 'data_processing')),
                      re.I))
        member_cell_hint = re.search(r'\b(?:single[- ]?cell|single[- ]?nucle|sn[- ]?rna|snrna|nuclei|nucleus|spatial|chromium|10x|GEMs?|CITE)\b',
                                     member_identity_text, re.I)
        if protocol_bulk_branch and not member_cell_hint:
            cellular = []
    resolved = "spatial_resolved" if spatial else "cell_resolved" if cellular else ""
    bulk_path = (
        "OBS_BULK_DIRECT_V1" if direct_bulk else
        "OBS_BULK_PROCESS_V1" if extraction and (population or population_identity) else
        "OBS_BULK_NON_RNA_POPULATION_PROCESS_V1" if non_rna_population_path else
        "OBS_BULK_LIBRARY_PROVENANCE_V1" if provenance else ""
    )
    evidence = []
    rules = []
    if spatial:
        evidence += ev(object_id, "OBS_SPATIAL_EXPLICIT_V1", spatial)
        rules.append("OBS_SPATIAL_EXPLICIT_V1")
    if cellular:
        evidence += ev(object_id, "OBS_CELL_IDENTITY_EXPLICIT_V1", cellular)
        rules.append("OBS_CELL_IDENTITY_EXPLICIT_V1")
    if direct_bulk:
        evidence += ev(object_id, "OBS_BULK_DIRECT_V1", direct_bulk)
    if extraction and (population or population_identity):
        evidence += ev(object_id, "OBS_BULK_PROCESS_RNA_EXTRACTION_V1", extraction)
        evidence += ev(object_id, "OBS_BULK_PROCESS_POPULATION_V1", population or population_identity)
    if provenance:
        evidence += ev(object_id, "OBS_BULK_LIBRARY_PROVENANCE_V1", provenance)
    if non_rna_population_path:
        evidence += ev(object_id, "OBS_BULK_NON_RNA_MATERIAL_V1", population_identity)
        evidence += ev(object_id, "OBS_BULK_NON_RNA_PROCESS_V1", population or dna_extraction)
        evidence += ev(object_id, "OBS_BULK_NON_RNA_STRATEGY_CONTEXT_V1", field_values(fields, "library_strategy"))
    if resolved and bulk_path and not direct_bulk:
        # Population material/extraction is compatible with subsequently
        # retaining cell identities; it is not a contradictory bulk claim.
        bulk_path=''
        rules.append('OBS_RESOLVED_UNIT_MAKES_PROCESS_NONDIAGNOSTIC_V1')
    if bulk_path:
        rules.append(bulk_path)
    if resolved and bulk_path:
        state = "conflict"
        rules.append("OBS_SAME_OBJECT_CONFLICT_V1")
    elif resolved:
        state = resolved
    elif bulk_path and not direct_bulk and any(
        named_protocol_branch(r,fields)==[] and
        re.search(r'\bFor Bulk RNA[- ]seq\b',r[2],re.I) and
        re.search(r'\bFor Single[- ]cell RNA[- ]seq\b',r[2],re.I)
        for r in field_values(fields,'extract_protocol_ch1','library_construction_protocol')):
        state='unknown'
        rules.append('OBS_SHARED_BULK_CELL_BRANCH_UNASSIGNED_V2')
        evidence+=ev(object_id,'OBS_SHARED_BULK_CELL_BRANCH_UNASSIGNED_V2',field_values(fields,'extract_protocol_ch1','library_construction_protocol'))
    elif bulk_path:
        state = "bulk"
    else:
        state = "unknown"
        rules.append("OBS_EVIDENCE_INSUFFICIENT_V1")
    return {"state": state, "rule_ids": sorted(set(rules)), "evidence": evidence}


def molecular_capture_process(fields, preparation_rows):
    """Attribute molecular recovery to the current role, not a shared kit name.

    Keep probe hybridization distinct from protein/antibody recovery. Input is
    a role, not positive transcriptome evidence. IgG and negative probes still
    undergo selection. All evidence rows are retained official substrings.
    """
    role_rows=field_values(fields,'title','characteristics_ch1')
    role_text=' '.join(r[2] for r in role_rows)
    input_rows=matching(role_rows,[r'(?<![a-z0-9])(?:input(?:RNA)?|INP)(?![a-z0-9])',r'\bpre[- ]IP\b'])
    antibody_rows=matching(role_rows,[r'^(?:rip |ip )?antibody:\s*(?!none\b|no\b|n/a\b).+',r'\bIgG\b',r'\banti[- ][a-z0-9]'])
    antibody_rows=[r for r in antibody_rows if not re.match(r'^(?:rip |ip )?antibody:\s*(?:none|no|n/a)\s*$',r[2],re.I)]
    capture_rows=matching(role_rows,[r'(?<![a-z0-9])(?:IP|PD|pulldown|pull[- ]down|MeRIP|m[156][AC][- ]RIP)(?![a-z0-9])'])
    probe_rows=matching(role_rows,[r'^probe:\s*(?!none\b).+'])
    probe_rows=[r for r in probe_rows if not re.search(r'oligo[- ]?dT|poly\(?A\)?|rRNA|ribosom',r[2],re.I)]
    # A whole-process chain is required: target RNA + probes + actual recovery.
    # Tolerate two spelling variants present in official records without
    # turning arbitrary probe, bead, adapter, or RNA depletion words into hits.
    probe_process=[]
    for row in preparation_rows:
        t=row[2]
        if (re.search(r'\bRNA\b',t,re.I) and
            re.search(r'\b(?:biotinylated|biotynilated) (?:DNA |RNA )?probes?\b',t,re.I) and
            re.search(r'\b(?:streptavidin|streptadivine)\b',t,re.I) and
            re.search(r'\b(?:RNA (?:hybridi[sz]ed|pull[- ]?down)|pull[- ]?down the RNA|(?:captured|bound) RNA)\b',t,re.I)):
            probe_process.append(row)
    protein_process=clauses_with_positive_context(preparation_rows,[
        r'\bbound RNAs?\b.{0,100}\b(?:protein pull[- ]?down|immunoprecipitat|immunoprecipitate)\b',
        r'\bRNA[- :–](?:RBP|protein) complexes\b.{0,100}\bimmunoprecipitat',
        r'\b(?:protein[- :–]RNA|[A-Z0-9]+:RNA) complexes\b.{0,100}\bimmunoprecipitat',
        r'\bimmunoprecipit(?:ation|aiton) of (?:RNA[- ]RBP|[A-Z0-9]+[- ]RNA|[A-Z0-9]+[- ]bound RNA)\b',
        r'\bRNA immunoprecipitations?\b.{0,150}\b(?:performed|antibod)',
        r'\bRIP was (?:processed|performed)\b.{0,160}\bantibody\b',
        r'\bRNA fragmentation followed by m[156]A RIP was performed\b',
        r'\bantibodies\b.{0,160}\bm[156][AC] immunoprecipitation\b',
        r'\b(?:lysates?|supernatants?)\b.{0,100}\bimmunoprecipitated\b.{0,80}\bantibody\b',
    ])
    # Antibody/bead binding followed by RNA recovery can span sentences.
    for row in preparation_rows:
        t=row[2]
        if (re.search(r'\b(?:incubat\w*|coupled|immobilized)\b.{0,100}\b(?:antibod\w*|IgG)\b|\bantibod\w*\b.{0,100}\b(?:coupled|immobilized)\b',t,re.I)
            and re.search(r'\b(?:beads|Dynabeads)\b',t,re.I)
            and re.search(r'\b(?:bound[s]? RNAs?\b.{0,60}\b(?:elut|purif)|RNA was extracted from the (?:remaining )?beads|(?:co-)?immunoprecipitated RNAs?)\b',t,re.I)):
            protein_process.append(row)
    for row in preparation_rows:
        if (re.search(r'\bimmunoprecipitation reactions\b',row[2],re.I) and
            re.search(r'\bm[156][AC] mRNA and input mRNA obtained after elution\b',row[2],re.I)):
            protein_process.append(row)
    tagged_role=matching(role_rows,[r'\bFLAG[- ]tagged\b'])
    if tagged_role and matching(protein_process,[r'\bFLAG Magnetic\b|\banti[- ]FLAG\b']):
        antibody_rows+=tagged_role
    input_preparation=clauses_with_positive_context(preparation_rows,[
        r'\bFor input samples, RNA was directly extracted\b',
        r'\binput sample kept before IP\b',
        r'\bRNA samples without immunoprecipitation\b',
    ])
    hits={};unassigned=[]
    if probe_process:
        if not input_rows and (probe_rows or capture_rows):
            hits['targeted_rna']=probe_process+probe_rows+capture_rows
        elif not (input_rows and input_preparation):
            unassigned=probe_process+input_rows
    if protein_process:
        # Explicit current antibody or recovery role, never an appended RIP-Seq
        # archive label, supplies attribution when preparation is shared.
        if not input_rows and (antibody_rows or capture_rows):
            category='rna_modification_ip' if re.search(r'\banti[- ]m[156][AC]\b|(?<![a-z0-9])(?:MeRIP|m[156][AC][- ]RIP)(?![a-z0-9])',role_text,re.I) else 'rna_immunoprecipitation'
            hits[category]=protein_process+antibody_rows+capture_rows
        elif not (input_rows and input_preparation):
            unassigned+=protein_process+input_rows
    # A separately described current RNA-seq library need not inherit the
    # adjacent, explicitly named MeRIP protocol. Require both current identity
    # and its own continuous preparation, not an RNA-Seq archive label alone.
    ordinary_identity=clauses_with_positive_context(field_values(fields,'description'),[r'^RNA[- ]Seq library preparation\b'])
    ordinary_preparation=clauses_with_positive_context(preparation_rows,[r'^RNA[- ]seq library preparation was performed\b'])
    if ordinary_identity and ordinary_preparation and not (input_rows or capture_rows or antibody_rows):
        unassigned=[]
    return hits,unassigned,input_rows,input_preparation


def classify_task(object_id: str, fields: dict[str, list[str]]) -> dict:
    rows = all_values(fields)
    strategy_rows = field_values(fields, "library_strategy")
    source_rows = field_values(fields, "library_source")
    selection_rows = field_values(fields, "library_selection")
    strategy_values = {low(row[2]) for row in strategy_rows}
    source_values = {low(row[2]) for row in source_rows}

    special_hits: dict[str, list[tuple[str, int, str]]] = {}
    task_rows = scoped_task_rows(fields)
    # v1.7.0 Stage E follow-up r3 (Owner review 6169353149 item 1): a sentence
    # whose *subject* is another assay's samples or libraries describes a
    # sibling branch, even when it appears in this member's own aggregate
    # fields ("Ribosomal profiling samples were made into libraries using the
    # Illumina Truseq small RNA kit"). Such a clause cannot supply this
    # member's special-assay identity.
    sibling_subject = re.compile(
        r'^(?:for\s+)?(?P<assay>ribosomal profiling|ribosome profiling|Ribo[- ]?seq|small RNA|ChIP[- ]?seq|'
        r'ATAC[- ]?seq|CUT&Tag|CUT&RUN|single[- ]cell|10x|QuantSeq|MeRIP|m6A|CLIP|ChIRP|'
        r'nascent RNA|PRO[- ]?seq|GRO[- ]?seq|NET[- ]?seq)\b[^.;]{0,40}\b(?:samples?|librar(?:y|ies))\b', re.I)
    # Owner review 6181994709: the guard is conditional on the current member's
    # own identity. A clause that names the member's own assay ("Small RNA
    # samples were made into libraries using the Illumina TruSeq Small RNA kit"
    # for a small-RNA library) keeps its special-assay meaning; the same clause
    # only describes a sibling branch for a member whose identity is a different
    # assay.
    member_identity = ' '.join(v for _, _, v in field_values(
        fields, 'title', 'description', 'source_name_ch1', 'characteristics_ch1',
        'library_strategy', 'library_selection', 'molecule_ch1'))
    # A protocol cross-reference names another library's method; it is not a
    # current measurement by itself (Owner review 6206904028 item 3).
    protocol_mention = re.compile(
        r'(?:protocols? (?:are|is) (?:also )?available|as (?:described|detailed) (?:in|previously|elsewhere)|'
        r'described (?:in|previously|elsewhere)|see (?:also )?(?:the )?|'
        r'according to (?:the )?(?:published|established|previous)|following (?:the )?(?:published|established|previous)|'
        r'per (?:the )?(?:established|published|standard|previous) protocol)', re.I)
    for category, patterns in SPECIAL_TASKS.items():
        hits = clauses_with_positive_context(task_rows, patterns)
        # Downstream processing can describe several assay branches. Only a
        # current Library strategy declaration or corroborated preparation /
        # member identity establishes a special measurement, not analysis alone.
        attributable = []
        for r in hits:
            if r[0] == 'data_processing' and not re.match(r'Library strategy:', r[2], re.I):
                continue
            sibling = sibling_subject.search(r[2])
            if sibling and sibling.group('assay').lower() not in member_identity.lower():
                continue
            # v1.7.0 Stage F closure (Owner review 6206904028 item 3): a clause
            # that only *refers* to sibling protocols ("Detailed protocols are
            # also available for library construction for PAL-seq V2 and
            # TAIL-seq", "per established protocol") mentions other assays; it
            # does not measure them. An end-tag hit from such a clause is kept
            # only when the member's own identity names the assay; a capture/IP
            # hit from such a clause is kept only when the member declares its
            # own capture role.
            if protocol_mention.search(r[2]):
                if category in {'interaction_capture', 'rna_immunoprecipitation',
                                'rna_modification_ip', 'protein_rna_crosslink_capture'}:
                    if not re.search(r'\b(?:immunoprecipitat\w*|ip|pulldown|pull[- ]down|captur\w*|antibody)\b',
                                     member_identity, re.I):
                        continue
                else:
                    named = assay_keys([('clause', 0, r[2])])
                    if not (named & assay_keys(field_values(
                            fields, 'title', 'description', 'characteristics_ch1'))):
                        continue
            # v1.7.0 Stage F closure second pass (Owner review 6206904028 item
            # 2): a TCP-seq paragraph about the SSU/RS/DS footprints or the
            # translation-complex "tt pool" is a sibling fraction. It is not
            # this member's RNA-seq library when the member's own title says
            # TCL/TP RNA or otherwise does not name the footprint fraction.
            if category == 'ribosome_profiling' and re.search(
                    r'\b(?:SSU|RS|DS)\b.{0,100}\b(?:RNA|de-crosslink)|\btt pool\b', r[2], re.I) and not re.search(
                    r'\b(?:SSU|RS|DS|tt pool|footprint|ribosome profil)', member_identity, re.I):
                continue
            # v1.7.0 Stage F closure second pass (Owner review 6206904028 item
            # 2): an explicit "For Quant-seq (...)" header inside a shared
            # protocol row opens a sibling branch even when the branch marker
            # carries a parenthetical label. Keep the hit only when this
            # member's own identity/strategy names that assay.
            header = re.match(
                r'(?i)^\s*(?:similarly,\s*)?for\s+(.+?)(?=\s*\(|\s*[:,]|\s+(?:RNA|samples?|librar|were|was)\b)',
                r[2])
            if header:
                header_keys = assay_keys([('header', 0, header.group(1))])
                member_keys = assay_keys(field_values(
                    fields, 'title', 'description', 'characteristics_ch1', 'library_strategy'))
                if header_keys and not (header_keys & member_keys) and \
                        header.group(1).strip().lower() not in member_identity.lower():
                    continue
            attributable.append(r)
        if attributable:
            special_hits[category] = attributable
    # A current member can carry a one-assay QuantSeq statement in an
    # otherwise unassigned protocol row. Preserve that direct end-tag fact;
    # do not require a sibling assay header to make an explicit current
    # library method visible.
    direct_quantseq = clauses_with_positive_context(
        field_values(fields, 'extract_protocol_ch1', 'library_construction_protocol', 'experimental_protocol'),
        [r'\bQuantSeq\s+(?:FWD|REV|forward|reverse)\s+(?:chemistry|library|kit)\b'])
    if direct_quantseq:
        special_hits.setdefault('end_tag', []).extend(direct_quantseq)
    identity_rows=field_values(fields,'title','description','source_name_ch1','characteristics_ch1')
    identity_text=' '.join(v for _,_,v in identity_rows)
    # v1.7.0 Stage E r4 (Owner review 6181994709 item 2): a current library can
    # declare an m6A/MeRIP assay in its own strategy statement instead of in the
    # sample title. That declaration is member-scoped strategy evidence, so it
    # joins the identity rows for the existing MeRIP-IP decision below. The
    # decision still needs a member-scoped IP role and still refuses any member
    # whose own identity says "input": the unenriched Input neighbour of the
    # same series remains a conventional library (Stage D E2/E5 semantics).
    merip_strategy=clauses_with_positive_context(
        field_values(fields,'data_processing'),
        [r'^(?:Library strategy|Assay type|Library type):\s*(?:MeRIP(?:[- ]?seq)?|m6A[- ]?seq)\b'])
    if merip_strategy:
        identity_rows=identity_rows+merip_strategy
        identity_text=identity_text+' '+' '.join(v for _,_,v in merip_strategy)
    # CAGE is an established end-tag assay even when the submitter omits the
    # ``-seq`` suffix.  Require a current-object assay identity rather than a
    # study/background mention, then retain its attributable cap-trap process.
    cage_identity=clauses_with_positive_context(identity_rows,[
        r'^\s*CAGE(?:\b|[-_])',
        r'\b(?:assay|library|strategy|sequencing(?: method)?):\s*CAGE\b',
        r'\bCAGE[- ](?:seq|library|assay)\b',
    ])
    if cage_identity:
        cage_process=clauses_with_positive_context(task_rows,[
            r'^\s*CAGE\s*:',
            r'\bcap[- ]trap\b',
            r'\bcapped RNA[-– ]cDNA hybrids?\b.{0,80}\b(?:trap|captur)',
        ])
        special_hits.setdefault('end_tag',[]).extend(cage_identity+cage_process)
    merip_ip=bool(re.search(r'\b(?:MeRIP(?:[- ]?seq)?|m6A[- ]?seq)\b',identity_text,re.I) and
                  re.search(r'(?:\bIP\b|[_-]ip\b|immunoprecipitat)',identity_text,re.I) and
                  not re.search(r'\binput\b|[_-]input\b',identity_text,re.I))
    # m5C RNA immunoprecipitation is an antibody-based modification capture with
    # its own current-library evidence; it is not a conventional transcriptome.
    if re.search(r'\bm5c\b',identity_text,re.I):
        m5c_evidence=clauses_with_positive_context(
            field_values(fields,'extract_protocol_ch1','library_construction_protocol','experimental_protocol','description','title','characteristics_ch1'),
            [r'\bm5c[\s_-]*(?:ip|me?rip|immunoprecipitat)\w*', r'\b(?:ip|immunoprecipitat)\w*[^.;]{0,60}\bm5c\b'])
        if m5c_evidence:
            special_hits.setdefault('rna_modification_ip',[]).extend(m5c_evidence)
    if merip_ip:
        selection_hits=clauses_with_positive_context(task_rows,[r'anti[- ]?m6A antibod',r'm6A immunoprecipitation',r'pooled RNA\b.{0,90}\bantibody[- ]coupled beads',r'bound RNA was eluted'])
        identity_hits=clauses_with_positive_context(identity_rows,[r'\b(?:MeRIP(?:[- ]?seq)?|m6A[- ]?seq)\b.{0,100}(?:\bIP\b|[_-]ip\b|immunoprecipitat)'])
        special_hits['rna_modification_ip']=identity_hits+selection_hits+merip_strategy
    merip_input=bool(re.search(r'\b(?:MeRIP(?:[- ]?seq)?|m6A[- ]?seq)\b',identity_text,re.I) and
                     re.search(r'\binput\b|[_-]input\b',identity_text,re.I))
    input_prep=[]
    explicit_input=clauses_with_positive_context(identity_rows,[r'\b(?:Nuclear|Total) RNA used as reference input\b'])
    no_antibody=clauses_with_positive_context(field_values(fields,'characteristics_ch1'),[r'^antibody:\s*none$'])
    direct_identity=clauses_with_positive_context(field_values(fields,'description'),[r'^direct RNA Oxford Nanopore sequencing$'])
    ordinary_role=bool(no_antibody and (explicit_input or direct_identity))
    if ordinary_role:
        special_hits.pop('rna_immunoprecipitation',None)
        # This cancels only the generic IP strategy; other special processes
        # remain decisive and conventional preparation still must be proved.
        ordinary_library=clauses_with_positive_context(task_rows,[r'\bSequencing libraries were prepared using SMARTer Stranded Total RNA-Seq\b'])
        if ordinary_library:input_prep+=explicit_input+no_antibody+ordinary_library
    if merip_input:
        for row in task_rows:
            if row[0].lower() not in {'extract_protocol_ch1','library_construction_protocol','experimental_protocol'}:continue
            if (re.search(r'\brRNA[- ]depleted RNA\b',row[2],re.I) and
                re.search(r'\b(?:fragmented|end-repair|adapter|barcod)',row[2],re.I) and
                not re.search(r'\b(?:antibody|immunoprecipitat|bound RNA|beads)\b',row[2],re.I)):
                input_prep.append(row)

    # v1.7.0 Stage E (E2/E5): a current member whose own identity declares an
    # IP/pulldown role *and* whose own branch-scoped process text describes
    # crosslinking plus pulldown for the target RNA is an interaction-capture
    # library. Both halves are required: the role must be declared on this
    # member (pulldown: Yes or a standalone IP label) and the process must
    # survive branch scoping. A shared treatment paragraph alone, or an
    # antibody-free Input neighbour carrying the same paragraph, is not
    # excluded by this rule (Stage A D2, Stage D E5).
    ip_role = clauses_with_positive_context(identity_rows, [
        r'\bpulldown:\s*yes\b', r'(?<![A-Za-z])IP(?![A-Za-z])'])
    ip_process = clauses_with_positive_context(task_rows, [
        r'\bcrosslink\w*\b[^.;]{0,140}\bpulldown\b', r'\bpulldown\b[^.;]{0,140}\bcrosslink\w*\b'])
    if ip_role and ip_process:
        special_hits.setdefault('interaction_capture', []).extend(ip_role + ip_process)
    preparation_rows=[row for row in task_rows if row[0] in {'extract_protocol_ch1','library_construction_protocol','experimental_protocol'}]
    # v1.7.0 Stage F final 33-key audit (Owner review 6256883131): member-owned
    # chemical/epitranscriptomic and affinity-capture roles that the generic
    # RNA-seq construction path must not override.
    bisulfite_process = clauses_with_positive_context(preparation_rows, [
        r'\bBisulfite treatment was performed\b', r'\bbisulfite converted genome\b'])
    if bisulfite_process:
        special_hits.setdefault('rna_modification_chemical', []).extend(bisulfite_process)
    fraction_ip = clauses_with_positive_context(
        field_values(fields, 'characteristics_ch1'), [r'^fraction:\s*IP\b'])
    if fraction_ip and not re.search(r'\b(?:input|unenriched)\b', member_identity, re.I):
        special_hits.setdefault('interaction_capture', []).extend(fraction_ip)
    antibody_ip = clauses_with_positive_context(
        field_values(fields, 'characteristics_ch1'),
        [r'^(?:[A-Za-z0-9 _-]+ )?antibody:\s*(?!none\b)\S'])
    immunoprecipitated_rna = clauses_with_positive_context(
        preparation_rows, [r'\bImmunoprecipitated (?:and total )?RNA\b'])
    if (antibody_ip and immunoprecipitated_rna
            and re.search(r'(?<![A-Za-z])IP(?![A-Za-z])', member_identity, re.I)):
        special_hits.setdefault('rna_immunoprecipitation', []).extend(
            antibody_ip + immunoprecipitated_rna)
    clicked_identity = clauses_with_positive_context(identity_rows, [r'\bClicked\b'])
    nascent_capture_process = clauses_with_positive_context(
        field_values(fields, 'extract_protocol_ch1', 'library_construction_protocol',
                     'experimental_protocol'),
        [r'\bNascent RNA/DNA capture\b'])
    if clicked_identity and nascent_capture_process:
        special_hits.setdefault('nascent_rna', []).extend(
            clicked_identity + nascent_capture_process)
    # v1.7.0 Stage F final review (Owner review 6256079654): an Input-role
    # member whose only own preparation statement is "Immunoprecipitated RNA"
    # (no For-RNA-seq / uncaptured-input branch) does not have positive
    # evidence of an ordinary input transcriptome. Keep it fail-closed rather
    # than letting the same IP paragraph supply a conventional construction.
    input_ip_rows = [row for row in preparation_rows
                     if re.search(r'\bimmunoprecipitated RNA\b', row[2], re.I)]
    input_ip_only = bool(
        re.search(r'\b(?:input|unenriched)\b', member_identity, re.I)
        and input_ip_rows
        and not any(re.search(r'\bFor RNA-seq\b|\binput RNA was\b|\binput samples? were\b',
                              row[2], re.I)
                    for row in preparation_rows))
    # v1.7.0 Stage F closure second pass (Owner review 6206904028 item 2): when
    # the member's own protocol states that the input arm was sequenced as
    # RNA-seq, a shared pulldown paragraph belongs to the pull-down siblings
    # ("RNA-seq" vs "Pull-down" member titles). The input arm keeps its ordinary
    # library; a member whose own identity declares pull-down/IP is unaffected.
    input_arm_process = clauses_with_positive_context(preparation_rows, [
        r'\binput (?:is|was) treated as RNA-seq\b',
        r'\binput (?:samples?|RNA)\b.{0,90}\b(?:RNA-seq|librar)'])
    if input_arm_process and not re.search(
            r'\bpull[- ]?down\b|(?<![A-Za-z])IP(?![A-Za-z])', identity_text, re.I):
        for _name in ('interaction_capture', 'rna_immunoprecipitation',
                      'rna_modification_ip', 'protein_rna_crosslink_capture'):
            special_hits.pop(_name, None)
    # v1.7.0 Stage F closure third pass (Owner review 6206904028 item 1):
    # ChIRP is a capture assay even when the member title omits "-seq"; the
    # current member's own CHIRP identity is the role evidence.
    chirp_identity = clauses_with_positive_context(identity_rows, [r'\bCHIRP\b'])
    if chirp_identity:
        special_hits.setdefault('interaction_capture', []).extend(chirp_identity)
    # A polysome-profiling series can deposit its gradient fractions with
    # sample codes instead of assay names. For an OTHER-strategy member whose
    # own protocol carries the polysome-profiling library step and whose
    # identity does not name an ordinary RNA-seq/iCLIP/RIP library, the
    # fraction is the measurement object. RNA-seq siblings in the same series
    # keep their structured RNA-seq strategy and are not affected.
    polysome_series = any(re.search(r'\bpolysome profil\w*', v, re.I)
                          for _, _, v in field_values(fields, 'series_overall_design',
                                                      'series_summary', 'series_title'))
    if polysome_series and strategy_values == {'other'}:
        member_polysome = clauses_with_positive_context(preparation_rows, [r'\bpolysome profil\w*\b'])
        if member_polysome and not re.search(
                r'\b(?:RNA[- ]?seq|RNAseq|iCLIP|RIP|input)\b', member_identity, re.I):
            special_hits.setdefault('ribosome_profiling', []).extend(member_polysome)
    # v1.7.0 Stage F final review (Owner review 6256079654): a current member's
    # own Data processing line can declare the library strategy even when the
    # Extraction protocol is a shared multi-assay paragraph. "Library strategy:
    # Amplicon sequencing" is a member-owned targeted-amplicon declaration and
    # cannot be overridden by a generic mRNA-seq sentence from a sibling branch.
    amplicon_strategy = clauses_with_positive_context(
        field_values(fields, 'data_processing'),
        [r'^Library strategy:\s*Amplicon sequencing\b'])
    if amplicon_strategy:
        special_hits.setdefault('targeted_rna', []).extend(amplicon_strategy)
    # v1.7.0 Stage F closure second pass (Owner review 6206904028 item 1): a
    # member whose own fraction identity is polyribosome/TRAP-selected measures
    # that bound fraction, not the whole transcriptome. Both halves are
    # member-scoped: nuclear/whole-cell members of the same series share the
    # TRAP paragraph but not the polyribosome identity, so they stay ordinary.
    # RNC-seq likewise selects ribosome-nascent-chain complexes (translatome),
    # and a FLAG-tagged RNA-binding-protein IP followed by RNA library
    # construction is an RNA-IP even when the title calls the library "mRNA seq".
    polysome_identity = clauses_with_positive_context(identity_rows, [
        r'\bcellular component:\s*polyribosom\w*',
        r'\bisolation method:\s*\S*polysom\w*',
        r'\b(?:polyribosom\w*|polysome)[- ]associated\b'])
    polysome_process = clauses_with_positive_context(preparation_rows, [
        r'\bpolyribosom\w* isolation\b', r'\bTRAP procedure\b',
        r'\bpolysome isolation\b'])
    if polysome_identity and polysome_process:
        special_hits.setdefault('ribosome_profiling', []).extend(
            polysome_identity + polysome_process)
    rnc_identity = clauses_with_positive_context(identity_rows, [
        r'\bRNC[- ]?seq\b', r'\bribosome[- ]nascent[- ]chain\b'])
    rnc_process = clauses_with_positive_context(preparation_rows, [
        r'\bRNC[- ]?(?:RNA|mRNA)\b', r'\bribosome[- ]nascent[- ]chain complexes?\b'])
    if rnc_identity and rnc_process:
        special_hits.setdefault('ribosome_profiling', []).extend(rnc_identity + rnc_process)
    flag_ip_identity = clauses_with_positive_context(identity_rows, [
        r'\b[A-Za-z0-9]+[- ]FLAG\b'])
    flag_ip_process = clauses_with_positive_context(preparation_rows, [
        r'\banti[- ]FLAG\b.{0,80}\bimmunoprecipitat\w*',
        r'\bimmunoprecipitat\w*\b.{0,80}\banti[- ]FLAG\b'])
    flag_rna_library = clauses_with_positive_context(preparation_rows, [
        r'\bpurified RNA\b.{0,140}\b(?:library|sequenc)',
        r'\bRNA\b.{0,120}\bKAPA RNA hyperPrep\b'])
    if flag_ip_identity and flag_ip_process and flag_rna_library:
        special_hits.setdefault('rna_immunoprecipitation', []).extend(
            flag_ip_identity + flag_ip_process)
    molecular_hits,molecular_unassigned,current_input,molecular_input_prep=molecular_capture_process(fields,preparation_rows)
    if ordinary_role:
        molecular_unassigned=[]
    if current_input:
        special_hits.pop('rna_immunoprecipitation',None)
        if no_antibody:
            molecular_unassigned=[]
    if {'targeted_rna','rna_modification_ip'} & molecular_hits.keys():
        # Specific probe recovery supersedes a generic archive RIP-Seq label.
        special_hits.pop('rna_immunoprecipitation',None)
    for category,hits in molecular_hits.items():
        special_hits.setdefault(category,[]).extend(hits)
    if current_input and molecular_input_prep:
        input_prep.extend(molecular_input_prep)
    if current_input:
        # Removing the shared IP does not establish an ordinary measurement
        # for an IVT or enzyme-treated control. Inspect its own current material.
        ivt_identity=clauses_with_positive_context(field_values(fields,'characteristics_ch1'),[r'^sample type:.*in vitro transcribed'])
        ivt_process=clauses_with_positive_context(field_values(fields,'extract_protocol_ch1','library_construction_protocol'),[r'\bin vitro transcription step was performed\b'])
        if ivt_identity and ivt_process:
            special_hits.setdefault('synthetic_rna_control',[]).extend(ivt_identity+ivt_process)
        treated_input=clauses_with_positive_context(field_values(fields,'characteristics_ch1'),[r'^sample type:.*\bFTO-treated mRNA\b'])
        if treated_input:molecular_unassigned+=treated_input
    # A chemical RNA label followed by affinity recovery is a measurement
    # selection, unlike poly(A) isolation or library-bead cleanup. Resolve the
    # member role independently: shared Input/capture prose is not that role.
    affinity_process=[]
    for row in preparation_rows:
        t=row[2]
        labeled_rna=re.search(r'\b(?:RNAs?\b.{0,100}\b(?:clicked|reacted)\b.{0,80}\bbiotin|(?:labeled|labelled) RNA\b)',t,re.I)
        recovery=re.search(r'\b(?:enriched with streptavidin|(?:labeled|labelled) RNA\b.{0,140}\b(?:beads|Dynabeads)|bead[–-]RNA complexes)\b',t,re.I)
        if labeled_rna and recovery:affinity_process.append(row)
    affinity_unassigned=[]
    if affinity_process:
        prep_text=' '.join(r[2] for r in preparation_rows)
        current_rna=bool(strategy_values & {'rna-seq','rna_seq'} or source_values & {'transcriptomic','transcriptome','rna'})
        input_role=bool(re.search(r'(?<![a-z0-9])Input(?![a-z0-9])',identity_text,re.I))
        capture_role=bool(re.search(r'(?<![a-z0-9])(?:IP|pulldown|pull-down|Enrich|Enriched)(?![a-z0-9])',identity_text,re.I))
        # The parallel cell-sorting branch measures whole-cell RNA, not
        # bead-recovered RNA. Require its explicit material/library linkage.
        cell_lines=[v.split(':',1)[1].strip() for _,_,v in identity_rows if re.match(r'cell line:',v,re.I)]
        sorted_cell_branch=bool(re.search(r'sorted cells were used for pseudo-bulk RNA-sequencing',prep_text,re.I) and any(re.search(r'mRNAs of '+re.escape(c)+r' cells',prep_text,re.I) for c in cell_lines))
        input_before=bool(re.search(r'(?:saved|collected|retained|reserved|taken).{0,50}\binput\b|\binput\b.{0,50}(?:saved|collected|retained|reserved|taken)|Input RNA samples or.{0,30}Enrich RNA samples',prep_text,re.I))
        if not sorted_cell_branch:
            if current_rna and capture_role and not input_role:
                special_hits.setdefault('interaction_capture',[]).extend(affinity_process+identity_rows)
            elif current_rna and input_role and not capture_role and input_before:
                input_prep.extend(affinity_process)
            else:
                affinity_unassigned=affinity_process+identity_rows
    # An explicitly named current chemical RNA-modification library has its
    # own measurement purpose; ordinary RNA kits downstream do not erase it.
    # No assay assignment is made from shared processing prose alone.
    chemical_identity=clauses_with_positive_context(identity_rows,[r'\bGLORI(?:2(?:\.0)?)?(?=[_,\s:;-]|$)'])
    chemical_process=[r for r in preparation_rows if re.search(r'\bglyoxal\b',r[2],re.I) and re.search(r'\bNaNO2\b',r[2],re.I) and re.search(r'\bdeprotection\b',r[2],re.I)]
    chemical_process += [r for r in preparation_rows if re.search(r'\bglyoxal\b',r[2],re.I) and re.search(r'\bdeamination\b',r[2],re.I)]
    chemical_process+=clauses_with_positive_context(preparation_rows,[r'\bnon-methylated adenosines were deaminated\b'])
    chemical_identity+=clauses_with_positive_context(preparation_rows,[r'\bGLORI[- ]Seq was performed\b'])
    if chemical_identity and chemical_process:
        special_hits.setdefault('rna_modification_chemical',[]).extend(chemical_identity+chemical_process)
        affinity_unassigned=[]
    # A current SAC reaction is distinct from IP even when the archive uses
    # RIP-Seq. Its explicit untreated Input bypasses the shared reaction.
    sac_role=clauses_with_positive_context(field_values(fields,'characteristics_ch1'),[r'^(?:treatment|agent):\s*(?:FTO\+|FTO|MjDim1)(?:\b|$)'])
    sac_process=[r for r in preparation_rows if re.search(r'\bMjDim1\b',r[2]) and re.search(r'\ballylic',r[2],re.I) and re.search(r'\bI2\b.{0,40}\bcyclization',r[2],re.I)]
    if sac_role and sac_process and not current_input:
        special_hits.pop('rna_immunoprecipitation',None)
        special_hits.setdefault('rna_modification_chemical',[]).extend(sac_role+sac_process)
    # A declared current measurement branch also outranks a generic RIP label
    # on records whose archive preparation lists several RNA-modification assays.
    sequence_type=field_values(fields,'characteristics_ch1')
    ref_identity=clauses_with_positive_context(sequence_type,[r'^sequence type:\s*m6A-REF-seq$'])
    ref_process=clauses_with_positive_context(preparation_rows,[r'\b(?:mRNA|RNA)\b.{0,90}\bincubated with MazF\b'])
    bs_identity=clauses_with_positive_context(sequence_type,[r'^sequence type:\s*m5C-BS-seq$'])
    bs_process=clauses_with_positive_context(preparation_rows,[r'\bRNA samples were conducted bisulfite treatment\b'])
    if (ref_identity and ref_process) or (bs_identity and bs_process):
        special_hits.pop('rna_immunoprecipitation',None)
        category='rna_modification_enzymatic' if ref_identity else 'rna_modification_chemical'
        special_hits.setdefault(category,[]).extend(ref_identity+ref_process+bs_identity+bs_process)
    ordinary_sequence=clauses_with_positive_context(sequence_type,[r'^sequence type:\s*RNAseq$'])
    if ordinary_sequence:
        special_hits.pop('rna_immunoprecipitation',None)
        molecular_unassigned=[]
    # Restricted molecular capture survives ordinary library construction later.
    capture=[]
    for row in preparation_rows:
        t=row[2]
        if (re.search(r'\b(?:cDNA|transcripts?)\b',t,re.I) and
            re.search(r'\b(?:[A-Z0-9]+[- ]specific (?:cDNAs?|transcripts?|(?:hybridization )?probes)|target sequences|[A-Z0-9]+ baits)\b',t,re.I) and
            not re.search(r'\b(?:strand|first|second|double)[- ]?(?:specific|stranded)\b',t,re.I) and
            re.search(r'\b(?:hybridi[sz]|captur|enrich|PCR[- ]amplif)',t,re.I)):
            capture.append(row)
        if re.search(r'\b(?:18S|28S|5S) rRNA\b.{0,65}\breverse transcription adapter\b',t,re.I):capture.append(row)
        if re.search(r'\bCAR (?:binder )?specific\b.{0,100}\bprimers?\b',t,re.I):capture.append(row)
    if capture:special_hits.setdefault('targeted_rna',[]).extend(capture)
    specific_amplification=clauses_with_positive_context(preparation_rows,[r'\bprimers designed to specifically amplify mRNAs encoded by\b'])
    if specific_amplification:special_hits.setdefault('targeted_rna',[]).extend(specific_amplification)
    exome=clauses_with_positive_context(preparation_rows,[r'\bcDNA[- ]Capture\b'])
    if exome and clauses_with_positive_context(preparation_rows,[r'\bexome capture\b']):special_hits.setdefault('targeted_rna',[]).extend(exome)
    native_ends=clauses_with_positive_context(preparation_rows,[r'\bnative ends of RNAs\b.{0,80}\bmarked by adapter ligation\b'])
    if native_ends and clauses_with_positive_context(preparation_rows,[r'\bRNA was chemically fragmented before the second adapter ligation\b']):special_hits.setdefault('end_tag',[]).extend(native_ends)
    lace=clauses_with_positive_context(preparation_rows,[r'\bLACE[- ]?seq\b'])
    if lace and clauses_with_positive_context(preparation_rows,[r'\bimmunoprecipitated RNAs?\b']):special_hits.setdefault('protein_rna_crosslink_capture',[]).extend(lace)
    trna=clauses_with_positive_context(preparation_rows,[r'\bsmall RNA fraction containing tRNAs\b.{0,60}\bretained\b'])
    if trna:special_hits.setdefault('small_rna',[]).extend(trna)
    rnaser=clauses_with_positive_context(identity_rows,[r'\bRNaseR\b'])
    rnaser_process=clauses_with_positive_context(preparation_rows,[r'\bRNaseR treated RNA\b'])
    if rnaser and rnaser_process:special_hits.setdefault('circrna_enriched',[]).extend(rnaser+rnaser_process)
    synthetic_identity=clauses_with_positive_context(field_values(fields,'source_name_ch1'),[r'^(?:synthetic construct|ERCC)$'])
    synthetic_process=clauses_with_positive_context(preparation_rows,[r'\bin vitro (?:transcribed|constructs)\b'])
    if synthetic_identity and synthetic_process:special_hits.setdefault('synthetic_rna_control',[]).extend(synthetic_identity+synthetic_process)
    structure_identity=clauses_with_positive_context(identity_rows,[r'\bDMS[- ]Seq\b'])
    structure_process=clauses_with_positive_context(preparation_rows,[r'\bin vivo DMS modification\b',r'\bprobed with\b.{0,40}\bdimethyl sulfate\b'])
    if structure_identity and structure_process:special_hits.setdefault('rna_structure_probing',[]).extend(structure_identity+structure_process)
    editing_identity=clauses_with_positive_context(field_values(fields,'characteristics_ch1'),[r'^library type:\s*DART-seq$'])
    editing_process=clauses_with_positive_context(preparation_rows,[r'\bRNA was incubated\b.{0,70}\bAPOBEC1-YTH protein\b'])
    if editing_identity and editing_process:special_hits.setdefault('rna_modification_enzymatic',[]).extend(editing_identity+editing_process)
    if 'immune_repertoire' in special_hits:
        immune=special_hits['immune_repertoire']
        # Isolated receptor acronyms in cell sorting/clinical resource names
        # do not identify a receptor-sequencing library.
        immune=[r for r in immune if not re.search(r'\bBCR(?:::|-|/| )ABL1\b|\bBiospecimen Core Resource\s*\(BCR\)|\b(?:antibodies|lineage[- ]|TCR[- ]?[αβ]|TCR negative T cells)' ,r[2],re.I)]
        # v1.7.0 Stage F closure (Owner review 6206904028 item 3): TCR/BCR
        # *stimulation* or antibody activation of T cells is an experimental
        # treatment, not a receptor-sequencing library. Keep the hit only when
        # the same clause also declares a receptor-sequencing measurement.
        immune=[r for r in immune if not re.search(r'\b(?:stimulat\w*|activation|anti-CD3|anti-CD28)\b', r[2], re.I)
                or re.search(r'\b(?:TCR|BCR)[- ]?(?:seq|sequencing|repertoire)\b', r[2], re.I)]
        current_gex=clauses_with_positive_context(identity_rows,[r'(?<![a-z0-9])GEX(?![a-z0-9])',r'library type:\s*(?:gene expression|mRNA)'])
        current_gex+=clauses_with_positive_context(preparation_rows,[r'\b(?:A |The )?gene expression library was (?:generated|prepared)\b'])
        current_other=clauses_with_positive_context(identity_rows,[r'(?<![a-z0-9])(?:HTO|ADT|Abseq)(?![a-z0-9])'])
        receptor_identity=clauses_with_positive_context(identity_rows,[r'library type:\s*(?:TCR|BCR|VDJ|V\(D\)J)',r'\b(?:TCR|BCR)[- ]Seq\b',r'(?:[, _]|^)(?:TCR|BCR|VDJ)$'])
        if (current_gex or current_other) and not receptor_identity:immune=[]
        if immune:special_hits['immune_repertoire']=immune
        else:del special_hits['immune_repertoire']
    if 'circrna_enriched' in special_hits:
        # Artificial cDNA/library circularization and DNA-nanoball amplification
        # are sequencing construction, not selection of native circular RNAs.
        artificial=clauses_with_positive_context(preparation_rows,[r'\b(?:circulariz\w* (?:cDNA|DNA|librar\w*)|DNA [Nn]anoballs?|circularized to generate single[- ]stranded circular DNA|single[- ]strand(?:ed)? circulariz\w* librar\w*|phi29\b.{0,80}\b(?:nanoball|DNB)\b|rolling[- ]circle amplification\b.{0,60}\b(?:DNA nanoball|DNB)\b)\b'])
        if artificial:
            native=clauses_with_positive_context(task_rows,[r'\benriched for circRNAs?\b',r'\b(?:digested|digesting|treated) (?:using |with )?RNase R\b'])
            if native:special_hits['circrna_enriched']=native
            else:del special_hits['circrna_enriched']
    # Capture of transcript-end fragments is distinct from general poly(A)
    # priming of intact RNA. Keep the full attributable process as evidence.
    end_capture=[]
    for row in preparation_rows:
        t=row[2]
        junction=bool(re.search(r"\b[53]['’′]\s*and\s*[53]['’′]\s*connecting region\b.{0,80}\benriched\b",t,re.I))
        fragmented=re.search(r'\b(?:total RNA\b.{0,35}\bwas fragmented|Fragmented RNA\b)',t,re.I)
        primer=re.search(r'\bbiotinylated dT primer\b',t,re.I)
        capture=re.search(r'\bbiotin labelled cDNA\b.{0,90}\bstreptavidin\b',t,re.I)
        if junction or (fragmented and primer and capture):end_capture.append(row)
    if end_capture:special_hits.setdefault('end_tag',[]).extend(end_capture)
    current_identity=field_values(fields,"title","description","characteristics_ch1")
    selection_identity=restricted_current_measurement(fields,task_rows)
    if selection_identity:special_hits.setdefault("targeted_rna",[]).extend(selection_identity)
    restricted_products=[]
    for row in preparation_rows:
        text=row[2]
        RNA_template=re.search(r'\b(?:RNA|cDNA|transcripts?|RT[- ]PCR|reverse transcription)\b',text,re.I)
        restricted=re.search(r"\b(?:gene[- ]specific|anchor[- ]exon|[35]['’′]?[- ]?RACE|first exons?|coding region|RACE)\b",text,re.I)
        products=re.search(r"\b(?:amplicons?|PCR products?|amplified products?|PCR reactions?|RT[- ]PCR products?|[35]['’′]?[- ]?RACE products?)\b.{0,180}\b(?:pool\w*|combin\w*|sequenc\w*|librar\w*)\b",text,re.I)
        library=re.search(r'\b(?:librar\w*|sequenc\w*|MinION|GridION|Nanopore)\b',text,re.I)
        if RNA_template and restricted and products and library:restricted_products.append(row)
    if restricted_products:special_hits.setdefault('targeted_rna',[]).extend(restricted_products)
    # Finite probe-panel library construction is a restricted measurement,
    # independent of a kit brand or downstream gene-expression analysis.
    probe_panel=[]
    for row in preparation_rows:
        if (re.search(r'\b(?:build|construct|prepar)\w*\b.{0,80}\blibrar|\blibrar\w*\b.{0,80}\b(?:build|construct|prepar)',row[2],re.I)
            and re.search(r'\bpanels?\b.{0,160}\b[\d,]+ (?:probes|genes)\b',row[2],re.I)):
            probe_panel.append(row)
    if probe_panel:special_hits.setdefault('targeted_rna',[]).extend(probe_panel)
    # v1.7.0 Stage E r4 (Owner review 6181994709 item 1): a member whose own
    # branch-scoped preparation rows describe a region-restricted RNA amplicon
    # library ("The library preparation of RNA-AMP-seq was performed ... a first
    # PCR amplifies each region per sample", "Amplicon sequencing") measures
    # selected regions of the current library, not the whole transcriptome. The
    # rows are scoped exactly like every other preparation fact, so a sibling
    # amplicon experiment described elsewhere in the series (for example only in
    # series_overall_design) cannot restrict this member.
    amplicon_library=[]
    for row in preparation_rows:
        text=row[2]
        if (re.search(r'\bRNA[- ]?AMP[- ]?seq\b',text,re.I)
            or re.search(r'\bIMPLICON\b',text,re.I)
            or re.search(r'\bamplicon sequenc\w*\b',text,re.I)) and \
                re.search(r'\b(?:RNA|cDNA|transcripts?|RT[- ]?PCR)\b',text,re.I):
            amplicon_library.append(row)
    if amplicon_library:special_hits.setdefault('targeted_rna',[]).extend(amplicon_library)
    # Require a library-role declaration, or a terminal method label whose
    # meaning is corroborated by the actual barcode workflow. A filename,
    # treatment acronym, or combined RNA-and-ADT object is not a pure tag assay.
    feature_identity=clauses_with_positive_context(field_values(fields,'characteristics_ch1'),[r'library type:\s*(?:Abseq|ADT|HTO|sample tags?|feature barcodes?)\b'])
    feature_label=[r for r in field_values(fields,'title') if re.search(r'(?:^|[, _])(?:Abseq|ADT|HTO)(?:[_ -]\d+)?$',r[2],re.I) and not re.search(r'RNA and|GEX and',r[2],re.I)]
    barcode_process=clauses_with_positive_context(preparation_rows+field_values(fields,'series_overall_design'),[r'\b(?:ADT|HTO|Abseq) librar',r'\bantibody[- ](?:derived|conjugated) (?:tags?|oligo)',r'\bhashtag(?:ging|ged)?\b',r'\bFeature Barcode Library\b'])
    if feature_label and barcode_process:feature_identity+=feature_label+barcode_process
    feature_abbreviation=[r for r in field_values(fields,'title') if re.match(r'^FB\s',r[2],re.I)]
    feature_definition=clauses_with_positive_context(field_values(fields,'series_overall_design'),[r'\bfeature barcode libraries\b'])
    if feature_abbreviation and feature_definition:feature_identity+=feature_abbreviation+feature_definition
    feature_identity+=clauses_with_positive_context(preparation_rows,[r'\bCell surface protein feature libraries were prepared\b'])
    genomic_preparation=clauses_with_positive_context(preparation_rows,[r'\bGenome[- ]wide mapping of R[- ]loops\b.{0,100}\bCUT[&-]Tag\b',GENOMIC_DNA_LIBRARY_INPUT])
    # v1.7.0 Stage F (F-P5) and closure (Owner review 6206904028 items 1/3): a
    # member whose own identity declares the unenriched Input of an assay series
    # ("Ribotag input sample 1", "HSUR 2-positive sample input") carries the
    # series' assay identity but is not itself that special measurement. The
    # exemption needs both halves: the member-scoped Input role and the absence
    # of any capture/IP/pulldown role on that same member. Capture-family hits
    # are dropped for such a member; other categories are dropped only when the
    # hit has no member-attributable row. A genuine special library declares its
    # own role, and a restricted *selection* (targeted_rna) is never exempted.
    input_role_text = ' '.join(v for _, _, v in field_values(fields, 'title', 'characteristics_ch1'))
    if re.search(r'\b(?:input|unenriched)\b', member_identity, re.I) and not re.search(
            r'\b(?:immunoprecipitat\w*|ip|pulldown|pull[- ]down|crosslink\w*|captur\w*|chirp)\b', input_role_text, re.I):
        for _name in list(special_hits):
            if _name in {'interaction_capture', 'rna_immunoprecipitation',
                         'rna_modification_ip', 'protein_rna_crosslink_capture'}:
                del special_hits[_name]
            elif _name != 'targeted_rna' and all(
                    named_protocol_branch((hit[0], hit[1], hit[2]), fields) in (None, [])
                    for hit in special_hits[_name]):
                del special_hits[_name]
    # v1.7.0 Stage F final review (Owner review 6256079654): an Input-role
    # member whose own identity declares in-vitro-transcribed (IVT) RNA is a
    # synthetic control, not an uncaptured cellular input transcriptome. The
    # IVT identity is member-owned and survives the generic Input exemption.
    ivt_input = clauses_with_positive_context(identity_rows, [
        r'\bin vitro transcribed \(IVT\) RNA\b', r'\bIVT RNA\b'])
    if ivt_input and re.search(r'\b(?:input|unenriched)\b', member_identity, re.I):
        special_hits.setdefault('synthetic_rna_control', []).extend(ivt_input)
    structured_rna = bool(strategy_values & {"rna-seq", "rna_seq"})
    structured_other_only = bool(strategy_values) and not structured_rna and strategy_values <= {"other"}
    explicit_non_rna = bool(strategy_values & NON_RNA_STRATEGIES)
    transcriptomic = bool(source_values & {"transcriptomic", "transcriptome", "rna"})
    purpose_rows=task_purpose_rows(task_rows)
    broad = clauses_with_positive_context(purpose_rows, BROAD_TRANSCRIPTOME)
    construction = conventional_rna_construction(purpose_rows)
    gex=clauses_with_positive_context(preparation_rows,[r'\bSingle cell gene expression libraries\b'])
    broad+=gex
    rna_text=clauses_with_positive_context([r for r in task_rows if r[0].lower() in {'title','description','extract_protocol_ch1','library_construction_protocol'}],[r'\b(?:RNA[- ]seq|RNA sequencing|mRNA sequencing|direct RNA sequencing)\b'])
    rna_text+=gex
    if ordinary_role:rna_text+=explicit_input+direct_identity
    genomic_dna = 'genomic'  in source_values and not transcriptomic and any('genomic dna' in low(v) for _,_,v in field_values(fields,'molecule_ch1'))
    # v1.7.0 Stage F closure (Owner review 6206904028 item 1): a member whose own
    # rows declare an rNMP/ribose-seq library of genomic DNA is a DNA object; the
    # shared WGS/WGBS construction wording must not make it a transcriptome target.
    rnmp_dna = any(re.search(r'\b(?:ribose[- ]seq|rNMP (?:capture|map\w*)|ribonucleotide (?:monophosphate|mapping))\b', v, re.I)
                   and re.search(r'\b(?:genomic DNA|WGS|WGBS|whole[- ]genome)\b', v, re.I)
                   for _, _, v in field_values(fields, 'title', 'description', 'extract_protocol_ch1',
                                               'library_construction_protocol', 'experimental_protocol'))
    genomic_dna = genomic_dna or rnmp_dna

    evidence = []
    rules = []
    imaging=clauses_with_positive_context(field_values(fields,'platform_title'),[r'\b(?:CosMx|MERFISH)\b'])
    imaging_panel=clauses_with_positive_context(field_values(fields,'characteristics_ch1'),[r'^panel size:.*\bPanel: ?[0-9]+'])
    if imaging and imaging_panel:special_hits.setdefault('targeted_rna',[]).extend(imaging+imaging_panel)
    if structured_rna and explicit_non_rna:
        state='conflict';category='unresolved'
        evidence+=ev(object_id,'TASK_SAME_OBJECT_ASSAY_CONFLICT_STAGE_A',strategy_rows)
        rules.append('TASK_SAME_OBJECT_ASSAY_CONFLICT_STAGE_A')
    elif feature_identity:
        state='non_rna_task';category='feature_barcode'
        evidence+=ev(object_id,'TASK_CURRENT_FEATURE_BARCODE_V1',feature_identity)
        rules.append('TASK_CURRENT_FEATURE_BARCODE_V1')
    elif genomic_dna and structured_rna and not genomic_preparation:
        state='unknown';category='unresolved'
        evidence+=ev(object_id,'TASK_RNA_DNA_DECLARATION_CONFLICT_V2',strategy_rows+source_rows+field_values(fields,'molecule_ch1'))
        rules.append('TASK_RNA_DNA_DECLARATION_CONFLICT_V2')
    elif genomic_dna or genomic_preparation:
        state='non_rna_task';category='genomic_dna'
        evidence += ev(object_id,'TASK_GENOMIC_DNA_OBJECT_V1',source_rows+field_values(fields,'molecule_ch1') if genomic_dna else genomic_preparation)
        rules.append('TASK_GENOMIC_DNA_OBJECT_V1')
    elif special_hits:
        category = sorted(special_hits)[0]
        for name, hits in sorted(special_hits.items()):
            evidence += ev(object_id, f"TASK_SPECIAL_{name.upper()}_V1", hits)
            rules.append(f"TASK_SPECIAL_{name.upper()}_V1")
        # Full-length/isoform analysis is compatible with a targeted library;
        # it cannot override explicit selection of a restricted RNA population.
        state = "other_bulk_rna_task"
    elif 'ncrna-seq' in strategy_values:
        state='other_bulk_rna_task';category='noncoding_rna_scope'
        evidence += ev(object_id,'TASK_NONCODING_RNA_STRATEGY_V1',strategy_rows)
        rules.append('TASK_NONCODING_RNA_STRATEGY_V1')
    elif explicit_non_rna:
        state = "non_rna_task"
        category = ";".join(sorted(strategy_values & NON_RNA_STRATEGIES))
        evidence += ev(object_id, "TASK_STRUCTURED_NON_RNA_V1", strategy_rows)
        rules.append("TASK_STRUCTURED_NON_RNA_V1")
    elif chemical_identity and not chemical_process:
        state='unknown';category='unresolved'
        evidence+=ev(object_id,'TASK_CHEMICAL_IDENTITY_MISSING_PROCESS_V2',chemical_identity)
        rules.append('TASK_CHEMICAL_IDENTITY_MISSING_PROCESS_V2')
    elif molecular_unassigned:
        state='unknown';category='unresolved'
        evidence+=ev(object_id,'TASK_CAPTURE_ROLE_UNASSIGNED_V2',molecular_unassigned)
        rules.append('TASK_CAPTURE_ROLE_UNASSIGNED_V2')
    elif affinity_unassigned:
        state='unknown';category='unresolved'
        evidence+=ev(object_id,'TASK_AFFINITY_ROLE_UNASSIGNED_V1',affinity_unassigned)
        rules.append('TASK_AFFINITY_ROLE_UNASSIGNED_V1')
    elif input_ip_only:
        state='unknown';category='unresolved'
        evidence+=ev(object_id,'TASK_INPUT_CAPTURE_ROLE_UNASSIGNED_V1',input_ip_rows)
        rules.append('TASK_INPUT_CAPTURE_ROLE_UNASSIGNED_V1')
    elif (broad or construction or input_prep) and (structured_rna or transcriptomic or rna_text):
        state = "target_transcriptome"
        category = "conventional_transcriptome"
        if structured_rna:
            evidence += ev(object_id, "TASK_RNASEQ_STRUCTURED_V1", strategy_rows)
            rules.append('TASK_RNASEQ_STRUCTURED_V1')
        if transcriptomic:
            evidence += ev(object_id, "TASK_TRANSCRIPTOMIC_SOURCE_V1", source_rows)
            rules.append('TASK_TRANSCRIPTOMIC_SOURCE_V1')
        if rna_text and not (structured_rna or transcriptomic):
            evidence += ev(object_id,'TASK_RNA_ASSAY_DESCRIPTION_V1',rna_text)
            rules.append('TASK_RNA_ASSAY_DESCRIPTION_V1')
        if broad:
            evidence += ev(object_id, "TASK_BROAD_PURPOSE_V1", broad)
        if construction:
            evidence += ev(object_id, "TASK_CONVENTIONAL_RNA_CONSTRUCTION_V1", construction)
            rules.append("TASK_CONVENTIONAL_RNA_CONSTRUCTION_V1")
        if input_prep:
            evidence += ev(object_id,'TASK_UNENRICHED_INPUT_PREPARATION_V1',input_prep)
            rules.append('TASK_UNENRICHED_INPUT_PREPARATION_V1')
        rules += ["TASK_BROAD_TARGET_V1"]
    else:
        state = "unknown"
        category = "unresolved"
        if structured_other_only:
            evidence += ev(object_id, "TASK_OTHER_REQUIRES_SUPPLEMENT_V1", strategy_rows)
            rules.append("TASK_OTHER_REQUIRES_SUPPLEMENT_V1")
        else:
            rules.append("TASK_EVIDENCE_INSUFFICIENT_V1")
    unassigned=[r for r in field_values(fields,'extract_protocol_ch1','library_construction_protocol','experimental_protocol','data_processing') if named_protocol_branch(r,fields)==[]]
    ambiguous_numbered=[r for r in unassigned if len(re.findall(r'\b(?:Sample|Experiment)\s+\d+(?:\s*[-–]\s*\d+)?\s*:',r[2],re.I))>1 and len(re.findall(r'\([0-9]+\)\s',r[2]))>1]
    if ambiguous_numbered and not special_hits:
        state='unknown';category='unresolved'
        evidence+=ev(object_id,'TASK_AMBIGUOUS_NUMBERED_PROTOCOL_V1',ambiguous_numbered)
        rules=['TASK_AMBIGUOUS_NUMBERED_PROTOCOL_V1']
    if unassigned:
        evidence += ev(object_id,'TASK_SHARED_NAMED_PROTOCOL_UNASSIGNED_V1',unassigned)
        rules.append('TASK_SHARED_NAMED_PROTOCOL_UNASSIGNED_V1')
    return {"state": state, "category": category, "rule_ids": sorted(set(rules)), "evidence": evidence}


def classify_technology(object_id: str, fields: dict[str, list[str]]) -> dict:
    nonsequencing=clauses_with_positive_context(field_values(fields,'platform_technology','platform_title'),[r'\b(?:oligonucleotide|microarray|BeadChip|HumanHT-12|HumanWG-6|CosMx|MERFISH)\b'])
    if nonsequencing and not field_values(fields,'instrument_model'):
        return {'state':'unknown','read_class':'unknown','family_conflict':False,'rule_ids':['TECH_NONSEQUENCING_PLATFORM_V2'],'evidence':ev(object_id,'TECH_NONSEQUENCING_PLATFORM_V2',nonsequencing),'library_subtype':'unresolved','reported_subtype_candidates':[],'subtype_limit':'nonsequencing platform does not identify a read technology'}
    primary_rows = field_values(fields, "instrument_model", "instrument_platform", "platform_title")
    secondary_rows = scope_named_rows(field_values(fields, "sequencing_method", "title", "library_construction_protocol", "extract_protocol_ch1"), fields)
    primary_hits = {
        "short": clauses_with_positive_context(primary_rows, SHORT_TECH),
        "ont": clauses_with_positive_context(primary_rows, ONT_TECH),
        "pacbio": clauses_with_positive_context(primary_rows, PACBIO_TECH),
    }
    # Instrument/platform is the experiment-specific technical fact.  Protocol
    # narrative supplements a missing fact or retains a specific contradictory
    # current read statement; shared sibling methods are scoped first.
    secondary_short = [p for p in SHORT_TECH if p != r"\billumina\b"] + [
        r"\bIllumina\b.{0,45}\b(?:sequenc|reads?|data|platform|instrument)\b"
    ]
    hits = primary_hits if any(primary_hits.values()) else {
        "short": clauses_with_positive_context(secondary_rows, secondary_short),
        "ont": clauses_with_positive_context(secondary_rows, ONT_TECH),
        "pacbio": clauses_with_positive_context(secondary_rows, PACBIO_TECH),
    }
    # Actual kit + basecalling/processing evidence of this library is not a
    # generic platform mention. Preserve incompatible long-read families.
    protocol = scope_named_rows(field_values(fields,'extract_protocol_ch1','library_construction_protocol','data_processing'),fields)
    ont_kit = clauses_with_positive_context(protocol,[r'\bSQK-[A-Z0-9]+\b'])
    ont_processing = clauses_with_positive_context(protocol,[r'\b(?:Guppy|MinKNOW)\b.{0,100}\b(?:base|fastq)',r'\bbasecall.{0,80}\bGuppy\b'])
    if primary_hits['pacbio'] and ont_kit and ont_processing:
        hits = dict(hits, ont=ont_kit+ont_processing)
    # Specific current read/instrument statements can contradict a primary
    # field. A reagent/vendor mention cannot; sibling methods were scoped out.
    if any(primary_hits.values()):
        explicit_pattern = re.compile(
            r'\b(?:sequenced|sequencing was performed|reads were generated)\b.{0,80}\b(?:on|using|with)\b.{0,60}\b(?:MinION|GridION|PromethION|Sequel|Revio|NovaSeq|HiSeq|NextSeq|MiSeq)\b',
            re.I)
        explicit_reads = []
        for field, occurrence, clause in secondary_rows:
            for statement in explicit_pattern.finditer(clause):
                prefix = clause[max(0, statement.start() - 45):statement.start()].lower()
                if not re.search(r'\b(?:not|no|without|unlike|rather than|compared with|in contrast to)\b', prefix):
                    # A deposited protocol may concatenate separate methods in
                    # one clause. Only the named instrument in this statement
                    # can contradict the experiment's primary instrument fact.
                    explicit_reads.append((field, occurrence, statement.group(0)))
        if explicit_reads:
            hits = dict(hits)
            for family, patterns in [('short', secondary_short), ('ont', ONT_TECH), ('pacbio', PACBIO_TECH)]:
                extra = clauses_with_positive_context(explicit_reads, patterns)
                if extra:
                    hits[family] = list(hits[family]) + extra
    present = [name for name, values in hits.items() if values]
    evidence = []
    for name in present:
        evidence += ev(object_id, f"TECH_{name.upper()}_EXPLICIT_V1", hits[name])
    if len(present) == 1:
        state = present[0]
        rules = [f"TECH_{state.upper()}_EXPLICIT_V1", "TECH_PRIMARY_FIELD_SPECIFICITY_V1"] if any(primary_hits.values()) else [f"TECH_{state.upper()}_EXPLICIT_V1", "TECH_SECONDARY_SUPPLEMENT_V1"]
    elif len(present) > 1:
        state = "long_read_unresolved_family" if set(present) == {'ont','pacbio'} else "conflict"
        rules = ["TECH_SAME_OBJECT_CONFLICT_V1"] + [f"TECH_{name.upper()}_EXPLICIT_V1" for name in present]
    else:
        state = "unknown"
        rules = ["TECH_EVIDENCE_INSUFFICIENT_V1"]
    subtype_rows=scope_named_rows(field_values(fields,'title','extract_protocol_ch1','library_construction_protocol','sequencing_method'),fields)
    definitions={'direct_rna':[r'\bdirect RNA sequenc',r'\bSQK-RNA\d+\b'],
                 'pcr_cdna':[r'\bcDNA[- ]PCR sequenc',r'\bSQK-(?:PCS|PCB)\d+\b'],
                 'direct_cdna':[r'\bdirect cDNA sequenc',r'\bSQK-DCS\d+\b'],
                 'cdna':[r'\bcDNA librar',r'\bfull[- ]length cDNA\b'],
                 'iso_seq':[r'\bIso[- ]Seq\b',r'\bisoform sequencing\b']}
    subtype_hits={name:clauses_with_positive_context(subtype_rows,patterns) for name,patterns in definitions.items()}
    subtypes=sorted(name for name,h in subtype_hits.items() if h)
    if 'cdna' in subtypes and set(subtypes)-{'cdna'}:subtypes.remove('cdna')
    for name in subtypes:
        evidence+=ev(object_id,'TECH_REPORTED_LIBRARY_SUBTYPE_'+name.upper()+'_V1',subtype_hits[name])
    compatible=bool(len(subtypes)==1 and ((state=='ont' and subtypes[0]!='iso_seq') or (state=='pacbio' and subtypes[0] in {'iso_seq','cdna'})))
    return {"state": state, "read_class": 'long' if state in {'ont','pacbio','long_read_unresolved_family'} else state,
            "family_conflict": state == 'long_read_unresolved_family', "rule_ids": rules, "evidence": evidence,
            'library_subtype':subtypes[0] if compatible else 'unresolved',
            'reported_subtype_candidates':subtypes,
            'subtype_limit':'family-compatible explicit library protocol' if compatible else 'missing, multiple or family-incompatible protocol; upper technology retained'}


def merge_fields(*sources: dict[str, list[str]]) -> dict[str, list[str]]:
    merged: dict[str, list[str]] = defaultdict(list)
    for source in sources:
        for key, values in source.items():
            for value in values:
                if norm(value) and norm(value) not in merged[key]:
                    merged[key].append(norm(value))
    return dict(merged)


def distinct_sources(sources):
    """Collapse exact copied library context; keep all run/file records elsewhere."""
    unique=[];seen=set()
    for source,path,fields in sources:
        key=(source,path,tuple(sorted((field,tuple(values)) for field,values in fields.items())))
        if key not in seen:
            seen.add(key);unique.append((source,path,fields))
    return unique


def attribute_evidence_sources(
    classification: dict,
    sources: list[tuple[str, str, dict[str, list[str]]]],
) -> dict:
    """Attach each matched clause to the retained records that contain it.

    A copied value found in multiple archives remains one evidence item with
    multiple origins; it is never expanded into independent votes.
    """
    for axis in ("observation", "task", "technology"):
        for evidence in classification[axis].get("evidence", []):
            field = evidence["field"].lower()
            clause = low(evidence["value"])
            origins = []
            for source_name, evidence_path, fields in sources:
                for source_field, values in fields.items():
                    if source_field.lower() != field:
                        continue
                    if any(clause == low(value) or clause in low(value) for value in values):
                        origin = {"source": source_name, "evidence_path": evidence_path}
                        if field in {"series_title", "series_overall_design"}:
                            origin.update(source_field="Series_"+field.removeprefix("series_"),inherited_series_method_definition=True,current_member_method_tag_matched=True)
                        if origin not in origins:
                            origins.append(origin)
            if origins:
                evidence["source"] = ";".join(sorted({origin["source"] for origin in origins}))
                evidence["evidence_paths"] = sorted({origin["evidence_path"] for origin in origins if origin["evidence_path"]})
                evidence["copied_value_multiple_origins"] = len(origins) > 1
            else:
                evidence["source"] = "UNATTRIBUTED_IMPLEMENTATION_ERROR"
                evidence["evidence_paths"] = []
    return classification


def _classify_object_impl(object_id: str, fields: dict[str, list[str]]) -> dict:
    observation = classify_observation(object_id, fields)
    task = classify_task(object_id, fields)
    technology = classify_technology(object_id, fields)
    target = observation["state"] == "bulk" and task["state"] == "target_transcriptome" and technology["state"] == "short"
    if target:
        disposition = "target_bulk_rnaseq"
    elif observation["state"] in {"cell_resolved", "spatial_resolved"}:
        disposition = observation["state"]
    elif task["state"] == "other_bulk_rna_task":
        disposition = task["category"]
    elif task["state"] == "non_rna_task":
        disposition = "bulk_non_rna_task"
    elif technology["read_class"] == "long":
        disposition = "long_read_outside_scope"
    elif "TECH_NONSEQUENCING_PLATFORM_V2" in technology["rule_ids"]:
        disposition = "nonsequencing_platform"
    elif "conflict" in {observation["state"], task["state"], technology["state"]}:
        disposition = "scientific_conflict"
    else:
        disposition = "evidence_insufficient"
    return {
        "rule_version": RULE_VERSION,
        "object_id": object_id,
        "observation": observation,
        "task": task,
        "technology": technology,
        "target": target,
        "disposition": disposition,
    }


def classify_object(object_id: str, fields: dict[str, list[str]]) -> dict:
    token=_BRANCH_CACHE.set({})
    try:
        return _classify_object_impl(object_id,fields)
    finally:
        _BRANCH_CACHE.reset(token)


FIELD_ALIASES = {
    'source_name': 'source_name_ch1', 'characteristics': 'characteristics_ch1',
    'molecule': 'molecule_ch1', 'extracted_molecule': 'molecule_ch1',
    'protocol': 'extract_protocol_ch1', 'library_prep': 'library_construction_protocol',
    'library_prep_text': 'library_construction_protocol', 'organism': 'organism_ch1',
}
ASSESSMENT_COLUMNS = ['eligibility_state', 'eligibility_reason_code', 'eligibility_explanation',
                      'bulk_assessment', 'rnaseq_assessment', 'coverage_assessment', 'short_read_assessment',
                      'supporting_evidence', 'missing_evidence_fields', 'conflicting_evidence_fields']


def scientific_fields(raw):
    fields = defaultdict(list)
    for key, values in raw.items():
        if key in {'source_system', 'provenance', 'asserted_gsm_parents', 'gsm_relationship_basis', '_evidence_path'}:
            continue
        if key == '_series_title':
            continue
        key = FIELD_ALIASES.get(key, key)
        if not isinstance(values, (list, tuple)):
            values = [values]
        fields[key].extend(str(value) for value in values if value is not None and norm(value))
    label = ' '.join(value for key in ['title', 'description', 'characteristics_ch1'] for value in fields[key])
    titles = raw.get('_series_title', [])
    if isinstance(titles, str):
        titles = [titles]
    for title in titles:
        definition = re.match(r'^\s*([A-Za-z0-9][A-Za-z0-9+_.-]+)\s*:\s*(.+)$', title)
        if not definition or not re.search(r'\btargeted (?:long[- ]read |short[- ]read )?(?:RNA|transcript)', definition[2], re.I):
            continue
        tokens = re.findall(r'[A-Za-z0-9]+', definition[1])
        literal = r'(?<![A-Za-z0-9])' + r'[-_ ]*'.join(map(re.escape, tokens)) + r'(?![A-Za-z0-9])'
        if re.search(literal, label, re.I):
            fields['series_title'].append(title)
    return dict(fields)


def assess_current_library(object_id, sources):
    """Evaluate only the current member and precisely linked library sources."""
    sources = [(system, path, scientific_fields(fields)) for system, path, fields in sources]
    result = classify_object(object_id, merge_fields(*(fields for _, _, fields in sources)))
    attribute_evidence_sources(result, sources)
    observation, task, technology = (result[axis] for axis in ('observation', 'task', 'technology'))
    excluded = (observation['state'] in {'cell_resolved', 'spatial_resolved'} or
                task['state'] in {'other_bulk_rna_task', 'non_rna_task'} or technology['read_class'] == 'long' or
                'TECH_NONSEQUENCING_PLATFORM_V2' in technology['rule_ids'])
    conflict = any(result[axis]['state'] == 'conflict' for axis in ('observation', 'task', 'technology'))
    state = 'ELIGIBLE' if result['target'] else 'NOT_ELIGIBLE' if excluded else 'REVIEW_REQUIRED'
    code = ('TARGET_ASSAY_CONFIRMED' if state == 'ELIGIBLE' else 'OUTSIDE_SUPPORTED_ASSAY_SCOPE' if excluded
            else 'ELIGIBILITY_EVIDENCE_CONFLICT' if conflict else 'ELIGIBILITY_EVIDENCE_INCOMPLETE')
    axes = {'bulk': observation, 'conventional_task': task, 'short_read': technology}
    missing = [axis for axis, value in axes.items() if value['state'] in {'unknown', 'long_read_unresolved_family'}]
    conflicts = [axis for axis, value in axes.items() if value['state'] == 'conflict']
    def projection(value, positive):
        return 'POSITIVE' if value['state'] == positive else 'CONFLICT' if value['state'] == 'conflict' else 'MISSING' if value['state'] == 'unknown' else 'NEGATIVE'
    import json
    assessment = dict(
        eligibility_state=state, eligibility_reason_code=code,
        eligibility_explanation='; '.join(f"{axis}={value['state']}" for axis, value in axes.items()),
        bulk_assessment=projection(observation, 'bulk'),
        rnaseq_assessment=('POSITIVE' if task['state'] in {'target_transcriptome', 'other_bulk_rna_task'} else projection(task, 'target_transcriptome')),
        coverage_assessment=projection(task, 'target_transcriptome'),
        short_read_assessment=projection(technology, 'short'),
        supporting_evidence=json.dumps(result, ensure_ascii=False, sort_keys=True),
        missing_evidence_fields=';'.join(missing), conflicting_evidence_fields=';'.join(conflicts),
    )
    return assessment, result


def main():
    """Internal batched R/Python boundary; no additional scientific authority."""
    import argparse, csv
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    objects = defaultdict(lambda: defaultdict(list))
    with open(args.input, encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle, delimiter='\t'):
            objects[row['object_id']][row['field_name']].append(row['value'])
    with open(args.output, 'w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, ['object_id'] + ASSESSMENT_COLUMNS, delimiter='\t', lineterminator='\n')
        writer.writeheader()
        for object_id, fields in objects.items():
            path = fields.pop('_evidence_path', [''])[0]
            assessment, _ = assess_current_library(object_id, [('GEO', path, fields)])
            writer.writerow(dict(object_id=object_id, **assessment))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
