#!/usr/bin/env python3
"""Build the frozen, source-cited Stage B scientific reference from GEO and ENA metadata."""

from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
import json
import pathlib
import re
import sys
from typing import Iterable


EXPECTED_COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
EXPECTED_CONTRACT_SHA256 = "49d58573d97ecc4455197e6bd604778a136ad43fcdb8e87dd309c836d9d76677"
EXPECTED_STAGE_A_MANIFEST_SHA256 = "f929ab8398b16f9564ff8aa2be4ecc3f12620b37e28c66ffcbb508ebda75c5d6"
STATE_ORDER = {"TARGET": 0, "NON_TARGET": 1, "UNRESOLVED": 2}

GEO_MATERIAL_FIELDS = {"Sample_title", "Sample_source_name_ch1", "Sample_characteristics_ch1",
                       "Sample_description", "Sample_molecule_ch1", "Sample_extract_protocol_ch1",
                       "Sample_growth_protocol_ch1", "Sample_treatment_protocol_ch1",
                       "Sample_organism_ch1"}
GEO_TASK_FIELDS = GEO_MATERIAL_FIELDS | {"Sample_library_strategy", "Sample_library_source",
                                         "Sample_library_selection"}
GEO_TECH_FIELDS = {"Sample_title", "Sample_description", "Sample_extract_protocol_ch1",
                   "Sample_instrument_model"}
SERIES_FIELDS = {"Series_title", "Series_summary", "Series_overall_design"}
ENA_TASK_FIELDS = {"experiment_title", "description", "library_strategy", "library_source",
                   "library_selection", "library_name", "library_construction_protocol"}
ENA_TECH_FIELDS = {"experiment_title", "description", "instrument_platform", "instrument_model",
                   "library_construction_protocol"}
CONTROLLED_TEXT_FIELDS = {"Sample_library_strategy", "Sample_library_source", "Sample_library_selection",
                          "Sample_molecule_ch1", "library_strategy", "library_source", "library_selection",
                          "library_layout"}

CELL_RESOLVED = re.compile(
    r"\bsingle[\s-]+cell(?:s)?\b|\bsingle[\s-]+nucle(?:us|i)\b|\bsingle[\s-]+oocyte\b|"
    r"\bscRNA(?:[\s-]?seq)?\b|\bsnRNA(?:[\s-]?seq)?\b|\bscATAC(?:[\s-]?seq)?\b|"
    r"\bsnATAC(?:[\s-]?seq)?\b|\bpseudobulk\b|\bpseudo[\s-]?bulk\b|"
    r"\bDrop[\s-]?seq\b|\bGEM(?:s)?\b.{0,45}\b(?:cell|partition|encapsulat)|"
    r"\b(?:cell|partition|encapsulat).{0,45}\bGEM(?:s)?\b|\b10x\s+Genomics.{0,60}\bsingle[\s-]+cell\b|"
    r"\b(?:cell[\s-]+barcodes?|barcoded[\s-]+cells?|cell[\s-]+identit\w*)\b|"
    r"\b(?:Visium|Stereo[\s-]?seq|MERFISH|seqFISH|Slide[\s-]?seq|CosMx|Xenium|GeoMx)\b|"
    r"\bspatial(?:ly)?[\s-]+(?:resolved|transcriptom\w*|gene[\s-]+expression)\b|"
    r"\bin[\s-]+situ\s+(?:RNA|transcriptom\w*|sequenc\w*)\b", re.I)
BULK_DECLARATION = re.compile(
    r"\bbulk[\s-]*(?:RNA(?:[\s-]?seq)?|transcriptom\w*|sequenc\w*|population|tissue|sample|library|assay)\b|"
    r"\bbulk\s+(?:liver|kidney|lung|heart|brain|spleen|muscle|placenta|intestin\w*|tissue|organ)\s+"
    r"(?:RNA|transcriptom\w*|sequenc\w*)\b|"
    r"\bwhole[\s-]+(?:tissue|organ|blood|cell[\s-]+population|population)\b|"
    r"\bpopulation[\s-]+(?:level|based)[\s-]+(?:RNA|transcriptom\w*|sequenc\w*)\b", re.I)
RNA_EXTRACTION = re.compile(r"\b(?:total\s+|poly[\s-]?A\s+|mRNA\s+)?RNA\b.{0,100}\b(?:extract\w*|isolat\w*|purif\w*)\b|"
                            r"\b(?:extract\w*|isolat\w*|purif\w*)\b.{0,60}\b(?:total\s+|poly[\s-]?A\s+|mRNA\s+)?RNA\b|"
                            r"\b(?:total\s+|poly[\s-]?A\s+|mRNA\s+)?RNA\b.{0,60}\bharvest\w*\b.{0,80}\b(?:Trizol|TRIzol|phenol|lysis)\b", re.I)
POPULATION_MATERIAL = re.compile(
    r"\b(?:whole\s+)?(?:frozen\s+|fresh\s+|cultured\s+|primary\s+|bulk\s+)?"
    r"(?:tissues?|organs?|seedlings?|myceli\w*|blood|biops(?:y|ies)|tumou?r(?:s)?|"
    r"xenograft\s+cells?|mononuclear\s+cells?|cell\s+lines?|cell\s+cultures?|"
    r"cultured\s+cells?|cells?\s+from\s+(?:a\s+)?(?:culture|line)|cell\s+populations?)\b", re.I)
CULTURE_CONTEXT = re.compile(
    r"\b(?:cultured\s+cells?|cell\s+cultures?|cell\s+lines?)\b|"
    r"\bcells?\b.{0,100}\b(?:maintained|grown|cultivated)\b.{0,80}\b(?:media|medium|culture)\b", re.I)
CELL_BATCH_HARVEST = re.compile(
    r"\bcells?\b.{0,140}\b(?:harvest\w*|collect\w*|scrap\w*|pool\w*)\b.{0,140}"
    r"\b(?:together|pooled|pool|lysis|extraction|buffer)\b|"
    r"\b(?:harvest\w*|collect\w*|scrap\w*|pool\w*)\b.{0,120}\b"
    r"(?:cells?|cell\s+population|culture).{0,100}\b(?:together|pooled|lysis|extraction|buffer)\b", re.I)
CELL_BATCH_RNA_EXTRACTION = re.compile(
    r"\bcells?\b.{0,100}\b(?:sorted|isolated|collected)\b.{0,140}\b(?:total\s+)?RNA\b"
    r".{0,80}\b(?:extract\w*|isolat\w*|purif\w*)\b.{0,60}\bfrom\s+"
    r"(?:[2-9]|[1-9]\d+|[1-9]\d{0,2}(?:,\d{3})+)\s+cells?\b|"
    r"\b(?:total\s+)?RNA\b.{0,80}\b(?:extract\w*|isolat\w*|purif\w*)\b.{0,60}\bfrom\s+"
    r"(?:[2-9]|[1-9]\d+|[1-9]\d{0,2}(?:,\d{3})+)\s+cells?\b.{0,100}\b(?:sorted|isolated)\b", re.I)
RNA_TASK = re.compile(r"\bRNA[\s-]?seq(?:uencing)?\b|\btranscriptom\w*[\s-]+sequenc\w*\b|"
                      r"\bwhole[\s-]+transcriptom\w*\b", re.I)
RNA_STRATEGY = re.compile(r"^\s*RNA[\s-]?Seq(?:uencing)?\s*$", re.I)
NON_RNA_STRATEGY = re.compile(r"\b(?:ChIP[\s-]?Seq|ATAC[\s-]?seq|Bisulfite[\s-]?Seq|WGS|WES|"
                              r"Hi[\s-]?C|MeDIP[\s-]?Seq|MBD[\s-]?Seq|DNase[\s-]?Hypersensitivity|"
                              r"MNase[\s-]?Seq|ChIA[\s-]?PET|FAIRE[\s-]?seq)\b", re.I)
NON_RNA_MOLECULE = re.compile(r"^\s*(?:genomic\s+DNA|DNA|protein|chromatin)\s*$", re.I)
SPECIAL_TASK = {
    "TASK_SMALL_RNA": re.compile(r"\b(?:small[\s-]?RNA|miRNA|microRNA)\b", re.I),
    "TASK_RIBOSOME": re.compile(r"\b(?:ribosome[\s-]+(?:profil\w*|footprint\w*|protected)|"
                                 r"ribosomal[\s-]+footprints?|Ribo[\s-]?seq|TCP[\s-]?seq)\b", re.I),
    "TASK_TRAP_AFFINITY": re.compile(
        r"(?<![A-Z0-9])TRAP(?![A-Z0-9]).{0,260}\b(?:polysom\w*|ribosom\w*|RPL18|"
        r"anti[\s-]?FLAG|affinit\w*|immunoprecip\w*)\b|"
        r"\b(?:polysom\w*|ribosom\w*|RPL18|anti[\s-]?FLAG|affinit\w*|immunoprecip\w*)\b"
        r".{0,260}(?<![A-Z0-9])TRAP(?![A-Z0-9])|"
        r"\btranslating[\s-]+ribosome[\s-]+affinity[\s-]+purification\b", re.I),
    "TASK_NASCENT": re.compile(r"\b(?:nascent\s+RNA|4sU[\s-]?(?:label\w*|nascent)?|EU[\s-]?label\w*)\b", re.I),
    "TASK_CAGE_END_TAG": re.compile(r"\b(?:CAGE[\s-]?seq|cap\s+analysis\s+gene\s+expression|"
                                      r"3['′’]?\s*(?:end[\s-]?tag|tag[\s-]?seq|gene[\s-]+expression)|"
                                      r"5['′’]?\s*(?:end[\s-]?tag|tag[\s-]?seq)|SAGE[\s-]?seq)\b", re.I),
    "TASK_TARGETED": re.compile(r"\b(?:amplicon(?:[\s-]?seq)?|targeted[\s-]+(?:RNA|transcript|gene|capture|panel)|"
                                r"gene[\s-]+panel|custom[\s-]+panel|targeted[\s-]+capture|"
                                r"hybrid[\s-]+capture|RACE[\s-]?seq|RT[\s-]?PCR)\b", re.I),
    "TASK_RECEPTOR_TAG": re.compile(r"\b(?:VDJ|V[\s-]?D[\s-]?J|TCR|BCR|CAR[\s-]?T|ADT|HTO|"
                                    r"antibody[\s-]+derived[\s-]+tag|CITE[\s-]?seq|HLA[\s-]+typing)\b", re.I),
    "TASK_AFFINITY": re.compile(r"\b(?:RIP[\s-]?seq|CLIP[\s-]?seq|eCLIP|ChIP[\s-]?seq|"
                                r"affinity[\s-]+capture|proximity[\s-]+label\w*|protein[\s-]+binding|"
                                r"antibody[\s-]+capture|RBP[\s-]+binding)\b", re.I),
    "TASK_CIRCULAR": re.compile(r"\b(?:circRNA|circular\s+RNA|RNase\s+R)\b", re.I),
    "TASK_CHEMICAL_SPECIAL": re.compile(r"\b(?:chemical[\s-]+label\w*|structure[\s-]+specific|"
                                         r"enzymatic[\s-]+selection|synthetic[\s-]+RNA|reporter[\s-]+RNA)\b", re.I),
    "TASK_EXPLICIT_NON_RNA_ASSAY": re.compile(r"\b(?:ATAC[\s-]?seq|WGS|WES|whole[\s-]+(?:genome|exome)[\s-]+sequenc\w*|"
                                               r"Hi[\s-]?C|Bisulfite[\s-]?Seq|MeDIP[\s-]?Seq|MBD[\s-]?Seq|"
                                               r"DNase[\s-]+(?:hypersensitivity|seq)|MNase[\s-]?Seq|ChIA[\s-]?PET|FAIRE[\s-]?seq)\b", re.I),
}
BROAD_PREP_PATTERNS = {
    "TASK_POLYA_SELECTION": re.compile(r"\b(?:poly[\s-]?A(?:[\s-]+selection|[\s-]+enrich\w*)?|"
                                        r"mRNA[\s-]+(?:selection|enrich\w*)|"
                                        r"oligo[\s-]?dT(?:[\s-]+selection|[\s-]+capture)?|"
                                        r"poly[\s-]?T[\s-]+oligo[\s-]+attached[\s-]+(?:magnetic[\s-]+)?beads?|"
                                        r"cDNA_oligo_dT)\b", re.I),
    "TASK_POLYA_MOLECULE": re.compile(r"^\s*poly[\s-]?A\s+RNA\s*$|^\s*mRNA\s*$", re.I),
    "TASK_MRNA_LIBRARY_PREPARATION": re.compile(
        r"\bTruSeq(?:®)?\s+Stranded\s+mRNA(?:\s+\w+){0,2}\s+(?:sample\s+)?prep(?:aration)?(?:\s+kit)?\b|"
        r"\bmRNA(?:\s+\w+){0,2}\s+(?:sample\s+)?prep(?:aration)?(?:\s+kit)?\b", re.I),
    "TASK_RRNA_DEPLETION": re.compile(r"\b(?:rRNA|ribosomal\s+RNA)[\s-]+(?:deplet\w*|remov\w*)\b|"
                                       r"\b(?:deplet\w*|remov\w*)\b.{0,35}\b(?:rRNA|ribosomal\s+RNA)\b|"
                                       r"\bRNase[\s-]?H\b|\bRibo[\s-]?Minus\b", re.I),
    "TASK_WHOLE_TRANSCRIPTOME": re.compile(r"\bwhole[\s-]+transcriptom\w*[\s-]+(?:library|sequenc\w*)\b", re.I),
}
SHORT_MODEL = re.compile(r"\b(?:Illumina\s+(?:Genome\s+Analyzer(?:\s+IIx?)?|HiScanSQ|HiSeq\s+\w+|"
                         r"MiSeq|MiniSeq|NextSeq\s+\w+|NovaSeq\s+\w+|iSeq\s+100)|"
                         r"BGISEQ[\s-]?500|DNBSEQ[\s-]?\w+|MGISEQ[\s-]?\w+|"
                         r"Ion\s+Torrent\s+(?:PGM|Proton|S5(?:\s+XL)?|Genexus))\b", re.I)
LONG_MODEL = re.compile(r"\b(?:Oxford\s+Nanopore|ONT\s+(?:MinION|GridION|PromethION)|"
                        r"(?:MinION|GridION|PromethION)|PacBio|Pacific\s+Biosciences|Sequel(?:\s+II)?|SMRT)\b", re.I)
NONSEQUENCING_MODEL = re.compile(r"\b(?:Affymetrix|GeneChip|microarray|Illumina\s+BeadChip|"
                                 r"Infinium\s+(?:Human)?\s*Methylation|Agilent\s+SurePrint\s+G3)\b", re.I)
NEGATION = re.compile(r"\b(?:not|no|without|neither|absence\s+of|excluding|exclude)\b", re.I)
FILENAME_ONLY = re.compile(r"^\s*(?:[\w./\\-]+\.(?:csv|tsv|txt|xls[x]?|fastq|fq|bam|sra|gz|pdf))\s*$", re.I)
MI_RNA_KIT_ONLY = re.compile(r"\b(?:mirVana|miRNeasy|PAXgene\s+Blood\s+miRNA\s+Kit|miRNA\s+isolation\s+kit)\b", re.I)
SMALL_RNA_ASSAY_CONTEXT = re.compile(
    r"\b(?:small[\s-]?RNA|miRNA|microRNA)\b.{0,70}\b(?:library|sequenc\w*|assay|measurement|enrich\w*)\b|"
    r"\b(?:library|sequenc\w*|assay|measurement|enrich\w*)\b.{0,70}\b(?:small[\s-]?RNA|miRNA|microRNA)\b", re.I)
CIRCULAR_ANALYSIS_CONTEXT = re.compile(
    r"\b(?:analy[sz]\w*|characteri[sz]\w*|quantif\w*|identif\w*|annotat\w*|predict\w*)\b.{0,100}\b(?:circRNA|circular\s+RNA)\b|"
    r"\b(?:circRNA|circular\s+RNA)\b.{0,100}\b(?:analysis|analy[sz]\w*|characteri[sz]\w*|quantif\w*|"
    r"identif\w*|annotat\w*|predict\w*)\b", re.I)
CIRCULAR_WETLAB_CONTEXT = re.compile(
    r"\b(?:circRNA|circular\s+RNA)\b.{0,35}\b(?:library|libraries|sequenc\w*|enrich\w*|capture\w*|"
    r"isolat\w*|purif\w*|deplet\w*|amplif\w*)\b|"
    r"\b(?:library|libraries|sequenc\w*|enrich\w*|capture\w*|isolat\w*|purif\w*|deplet\w*|amplif\w*|RNase\s+R)\b"
    r".{0,35}\b(?:circRNA|circular\s+RNA)\b|\bRNase\s+R\b.{0,40}\b(?:circRNA|circular\s+RNA)\b", re.I)
HISTORICAL_CONTEXT = re.compile(
    r"\b(?:previous|prior|earlier|historical)\s+(?:data|samples?|specimens?|stud(?:y|ies)|"
    r"experiments?|results?|work|cohorts?|libraries?)\b|"
    r"\b(?:data|samples?|specimens?|stud(?:y|ies)|experiments?|results?|work|cohorts?)\b"
    r".{0,50}\b(?:previous|prior|earlier|historical)\b|"
    r"\b(?:previously|formerly)\s+(?:performed|conducted|collected|sequenced|generated|used|"
    r"observed|measured)\b", re.I)


UNIT_FIELDS = ["unit_id", "gse_accession", "selection_label", "gsm_accession", "srx_accession",
               "unit_kind", "identity_state", "ncbi_accession_state", "ena_run_state", "ena_run_count",
               "sra_experiment_xml_state", "sra_experiment_response_sha256", "sra_experiment_raw_path",
               "ncbi_response_sha256", "ena_query_response_sha256", "ncbi_raw_path", "ena_raw_path",
               "ena_run_accessions", "observation_state", "transcriptome_state", "technology_state",
               "unit_state", "technical_scope", "reason_codes", "relation_evidence_ids",
               "geo_sample_source_sha256s", "ena_response_sha256s"]
GSM_FIELDS = ["gse_accession", "selection_label", "gsm_accession", "membership_state", "roster_state",
              "unit_count", "target_unit_count", "non_target_unit_count", "unresolved_unit_count",
              "gsm_state", "gsm_completeness", "relation_observation_count", "distinct_srx_count",
              "geo_source_sha256"]
GSE_FIELDS = ["gse_accession", "selection_label", "roster_state", "declared_gsm_count", "parsed_gsm_count",
              "membership_count", "target_gsm_count", "non_target_gsm_count", "unresolved_gsm_count",
              "target_unit_count", "non_target_unit_count", "unresolved_unit_count", "gse_state",
              "all_members_adjudicated", "incomplete_roster", "current_geo_source_sha256"]
SRX_FIELDS = ["srx_accession", "ncbi_accession_state", "ena_run_state", "ena_run_count",
              "sra_experiment_xml_state", "sra_experiment_response_sha256",
              "distinct_srr_count", "geo_gsm_parent_count", "geo_relation_observation_count",
              "distinct_gsm_srx_edge_count", "identity_state", "unit_count", "target_unit_count",
              "non_target_unit_count", "unresolved_unit_count", "technical_scope"]
EVIDENCE_FIELDS = ["evidence_clause_id", "unit_id", "gse_accession", "gsm_accession", "srx_accession",
                   "axis", "direction", "rule_code", "source_system", "source_scope", "source_record_id",
                   "source_field", "source_line_or_row", "source_sha256", "source_path", "excerpt"]
DENOM_FIELDS = ["level", "denominator", "count", "description"]
RELATION_FIELDS = ["evidence_id", "gse_accession", "gsm_accession", "archive_accession", "relationship_scope",
                   "field", "field_occurrence", "line_number", "value", "source_sha256", "source_path",
                   "source_retrieved_utc"]
ROSTER_EVIDENCE_FIELDS = ["gse_accession", "gsm_accession", "selection_label", "membership_state",
                          "declared_occurrence_count", "parsed_sample_entity_count", "series_sample_id_line_numbers",
                          "sample_geo_accession_line_numbers", "source_sha256", "source_path"]
COMMON_SERIES_SCOPE_FIELDS = ["scope_id", "gse_accession", "selection_label", "gsm_accession", "srx_accession",
                              "axis", "source_field", "source_line_or_row", "source_occurrence", "source_sha256",
                              "clause_number", "clause_text", "scope_basis", "member_anchor_evidence_ids",
                              "relation_evidence_ids", "sra_experiment_anchor_ids", "ena_run_anchor_ids",
                              "review_rationale"]
ARCHIVE_SOURCE_FIELDS = ["accession", "ncbi_batch_id", "ncbi_status", "ncbi_term_count", "ncbi_result_count",
                         "ncbi_uid_count", "ncbi_response_sha256", "ncbi_raw_path", "ena_batch_id", "ena_status",
                         "ena_run_count", "ena_response_sha256", "ena_raw_path"]
SRA_FACT_FIELDS = ["srx_accession", "field_path", "value", "response_sha256", "response_path",
                   "retrieved_utc", "batch_id", "source_row_number"]
SRA_SOURCE_FIELDS = ["srx_accession", "relation_observation_count", "gse_accession_count", "gsm_accession_count",
                     "experiment_xml_state", "exact_esearch_state", "exact_esearch_response_sha256",
                     "exact_esearch_response_path", "exact_experiment_response_sha256",
                     "exact_experiment_response_path", "relation_evidence_ids"]


def digest_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def digest_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def write_tsv(path: pathlib.Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def identity(*values: str, prefix: str = "") -> str:
    key = "\0".join(values)
    return prefix + hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def chunks_text(value: str) -> list[str]:
    # Series design evidence must be explicitly assigned in a sentence-like clause.
    return [part.strip() for part in re.split(r"(?<=[.;!?])\s+|[\r\n]+", value) if part.strip()]


def analysis_text(value: str, field: str = "") -> str:
    """Normalize free-text separators without changing the source or controlled fields."""
    return value if field in CONTROLLED_TEXT_FIELDS else value.replace("_", " ")


def is_negated(value: str, start: int, end: int) -> bool:
    value = value.replace("_", " ")
    floor = max(value.rfind(".", 0, start), value.rfind(";", 0, start),
                value.rfind("!", 0, start), value.rfind("?", 0, start), value.rfind("\n", 0, start)) + 1
    before = value[max(floor, start - 90):start]
    right_candidates = [pos for mark in (".", ";", "!", "?", "\n")
                        if (pos := value.find(mark, end)) >= 0]
    right = min(right_candidates) if right_candidates else len(value)
    after = value[end:min(right, end + 90)]
    post_hit_negation = re.search(r"\b(?:not\s+(?:detected|observed|used|performed|present|identified|found)|"
                                  r"wasn['’]?t\s+(?:detected|observed|used|performed|present)|"
                                  r"no\s+(?:evidence|signal|detection)\s+of|"
                                  r"did\s+not\s+(?:use|perform|detect|observe))\b", after, re.I)
    return bool(NEGATION.search(before) or post_hit_negation)


def hit_is_scoped_current_unquoted(value: str, start: int, end: int) -> bool:
    """Quoted or explicitly historical mentions are audit clues, not decisive facts."""
    value = value.replace("_", " ")
    if any(mark in value[start:end] for mark in ("\"", "'", "‘", "’", "“", "”")):
        return False
    left = max(value.rfind(".", 0, start), value.rfind(";", 0, start),
               value.rfind("!", 0, start), value.rfind("?", 0, start), value.rfind("\n", 0, start)) + 1
    right_candidates = [pos for mark in (".", ";", "!", "?", "\n")
                        if (pos := value.find(mark, end)) >= 0]
    right = min(right_candidates) if right_candidates else len(value)
    clause = value[left:right]
    if HISTORICAL_CONTEXT.search(clause):
        return False
    if any(mark in value[max(left, start - 1):min(right, end + 1)] for mark in ("\"", "'", "‘", "’", "“", "”")):
        return False
    return True


def excerpt(value: str, start: int, end: int, width: int = 150) -> str:
    left = max(0, start - width)
    right = min(len(value), end + width)
    text = value[left:right].replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return text.strip()


def source_record_for_geo(row: dict, gsm: str, gse: str, srx: str) -> dict:
    return {"source_system": "GEO_SAMPLE", "source_scope": "GSM", "source_record_id": row.get("evidence_id", ""),
            "source_field": row.get("field", ""), "source_line_or_row": row.get("line_number", ""),
            "source_sha256": row.get("source_sha256", ""),
            "source_path": row.get("source_relative_path", row.get("source_path", "")),
            "value": row.get("value", ""), "gse_accession": gse, "gsm_accession": gsm,
            "srx_accession": srx}


def source_record_for_ena(row: dict, gse: str, gsm: str, srx: str) -> dict:
    rec_id = f"ENA:{row.get('source_response_sha256','')}:{row.get('source_row_number','')}:{row.get('run_accession','')}"
    return {"source_system": "ENA_READ_RUN", "source_scope": "SRX/SRR", "source_record_id": rec_id,
            "source_field": "", "source_line_or_row": row.get("source_row_number", ""),
            "source_sha256": row.get("source_response_sha256", ""),
            "source_path": row.get("source_relative_path", row.get("source_raw_path", "")),
            "value": "", "gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx,
            "ena_row": row}


SRA_FIELD_MAP = {
    "TITLE": "experiment_title",
    "DESIGN/DESIGN_DESCRIPTION": "description",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_NAME": "library_name",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_STRATEGY": "library_strategy",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SOURCE": "library_source",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SELECTION": "library_selection",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_LAYOUT": "library_layout",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_CONSTRUCTION_PROTOCOL": "library_construction_protocol",
}


def source_record_for_sra(row: dict, gse: str, gsm: str, srx: str, source_prefix: str) -> dict:
    row_number = str(row["source_row_number"])
    response_path = str(row["response_path"])
    field_path = str(row["field_path"])
    normalized_field = SRA_FIELD_MAP.get(field_path)
    if field_path.endswith("/INSTRUMENT_MODEL"):
        normalized_field = "instrument_model"
    return {"source_system": "SRA_EXPERIMENT_XML", "source_scope": "EXACT_SRX_EXPERIMENT",
            "source_record_id": f"SRA:{row['response_sha256']}:{row['srx_accession']}:{row_number}",
            "source_field": normalized_field or field_path, "source_field_path": field_path,
            "source_line_or_row": row_number, "source_sha256": row["response_sha256"],
            "source_path": f"{source_prefix.rstrip('/')}/{response_path}", "value": row["value"],
            "gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx,
            "sra_row": row}


BRANCH_START = re.compile(
    r"\b(?:small[\s-]?RNA|miRNA|microRNA|Ribo[\s-]?seq|ribosome[\s-]+(?:profil\w*|footprint\w*)|"
    r"ribosomal[\s-]+footprints?|TCP[\s-]?seq|TRAP|nascent\s+RNA|CAGE[\s-]?seq|"
    r"circRNA|circular\s+RNA|total\s+RNA|whole[\s-]+transcriptom\w*|"
    r"poly[\s-]?A|mRNA|RNA[\s-]?seq|long[\s-]+read\w*|short[\s-]+read\w*)\b", re.I)
BROAD_BRANCH_MARKER = re.compile(r"\b(?:total\s+RNA|mRNA|poly[\s-]?A|poly[\s-]?T|whole[\s-]+transcriptom\w*|RNA[\s-]?seq)\b", re.I)
TECH_SHORT_TEXT = re.compile(r"\b(?:short[\s-]+read(?:s| sequencing)?|\d{1,3}\s*(?:bp|base)[\s-]+(?:single|paired)|PE\s*\d{2,3}|SE\s*\d{2,3})\b", re.I)
TECH_LONG_TEXT = re.compile(r"\b(?:long[\s-]+read(?:s| sequencing)?|ultra[\s-]+long|single[\s-]+molecule\s+long)\b", re.I)


def protocol_clauses(value: str) -> list[str]:
    clauses = []
    for sentence in chunks_text(value):
        searchable = analysis_text(sentence)
        starts = []
        for match in BRANCH_START.finditer(searchable):
            if re.fullmatch(r"mRNA", match.group(0), re.I) and re.search(
                    r"\bribosome[\s-]+protected\s*$", searchable[max(0, match.start() - 45):match.start()], re.I):
                continue
            starts.append(match.start())
        starts = sorted(set(starts))
        boundaries = [0] + [position for position in starts if position > 0] + [len(sentence)]
        clauses.extend(sentence[left:right].strip(" ;,") for left, right in zip(boundaries, boundaries[1:])
                       if sentence[left:right].strip(" ;,"))
    return clauses


def special_branch_codes(values: list[tuple[str, str]]) -> set[str]:
    codes = set()
    for field, value in values:
        searchable = analysis_text(value, field)
        for code, pattern in SPECIAL_TASK.items():
            if pattern.search(searchable):
                codes.add(code)
        if field in {"Sample_title", "experiment_title", "library_name"}:
            if re.search(r"(?<![A-Z0-9])TRAP(?![A-Z0-9])", value, re.I):
                codes.add("TASK_TRAP_AFFINITY")
            if re.search(r"(?<![A-Z0-9])RIBO[-_]\d+(?!\d)", value, re.I):
                codes.add("TASK_RIBOSOME")
    return codes


def sra_member_branch_alignment(gsm_rows: list[dict], sra_records: list[dict]) -> tuple[set[str], bool]:
    gsm_direct = [(row.get("field", ""), str(row.get("value", ""))) for row in gsm_rows
                  if row.get("field") in {"Sample_title", "Sample_molecule_ch1", "Sample_library_strategy",
                                           "Sample_library_source", "Sample_library_selection"}]
    sra_direct = [(r.get("source_field", ""), str(r.get("value", ""))) for r in sra_records
                  if r.get("source_field") in {"experiment_title", "library_name", "library_strategy",
                                                "library_source", "library_selection"}]
    gsm_special = special_branch_codes(gsm_direct)
    sra_special = special_branch_codes(sra_direct)
    aligned_special = gsm_special & sra_special
    sra_broad = any(RNA_STRATEGY.fullmatch(value.strip()) or
                    RNA_TASK.search(analysis_text(value, field)) or
                    re.search(r"\b(?:total\s+RNA|poly[\s-]?A\s+RNA|mRNA)\b", analysis_text(value, field), re.I)
                    for field, value in sra_direct)
    gsm_broad_task = any(RNA_STRATEGY.fullmatch(value.strip()) or
                         (field in {"Sample_title", "Sample_library_strategy"} and
                          RNA_TASK.search(analysis_text(value, field)))
                         for field, value in gsm_direct)
    gsm_broad_molecule = any(field == "Sample_molecule_ch1" and
                             re.search(r"\b(?:total\s+RNA|poly[\s-]?A\s+RNA|mRNA)\b", value, re.I)
                             for field, value in gsm_direct)
    gsm_named_rna = {number for field, value in gsm_direct if field == "Sample_title"
                      for number in re.findall(r"(?<![A-Z0-9])RNA[-_](\d+)(?!\d)", value, re.I)}
    sra_named_rna = {number for field, value in sra_direct if field in {"experiment_title", "library_name"}
                     for number in re.findall(r"(?<![A-Z0-9])RNA[-_](\d+)(?!\d)", value, re.I)}
    named_rna_branch = bool(gsm_named_rna & sra_named_rna and gsm_broad_molecule)
    return aligned_special, bool((sra_broad and (gsm_broad_task or gsm_broad_molecule)) or named_rna_branch)


def sra_protocol_is_mixed(sra_records: list[dict]) -> bool:
    task_signatures: set[str] = set()
    tech_signatures: set[str] = set()
    for record in sra_records:
        if record.get("source_field") not in {"description", "library_construction_protocol", "Sample_extract_protocol_ch1"}:
            continue
        value = analysis_text(str(record.get("value", "")), str(record.get("source_field", "")))
        if BROAD_BRANCH_MARKER.search(value):
            task_signatures.add("BROAD_RNA")
        for code, pattern in SPECIAL_TASK.items():
            if pattern.search(value):
                task_signatures.add(code)
        if CELL_RESOLVED.search(value):
            task_signatures.add("CELL_RESOLVED")
        if TECH_SHORT_TEXT.search(value):
            tech_signatures.add("SHORT_READ")
        if TECH_LONG_TEXT.search(value):
            tech_signatures.add("LONG_READ")
    return len(task_signatures) > 1 or len(tech_signatures) > 1


def scope_protocol_records(gsm_rows: list[dict], protocol_records: list[dict], sra_records: list[dict],
                           axis: str, linked_srx_count: int, current_srx: str = "") -> list[dict]:
    if not protocol_records:
        return []
    mixed = sra_protocol_is_mixed(protocol_records + sra_records)
    branch_fields = {"Sample_library_strategy", "Sample_library_source", "Sample_library_selection",
                     "Sample_molecule_ch1", "Sample_extract_protocol_ch1", "Sample_instrument_model",
                     "Sample_title", "Sample_description"}
    scoped_gsm_rows = [row for row in gsm_rows if not (linked_srx_count > 1 and
                        row.get("field") in branch_fields and current_srx and
                        not re.search(rf"(?<![A-Z0-9]){re.escape(current_srx)}(?!\d)", str(row.get("value", "")), re.I))]
    gsm_direct = [(row.get("field", ""), str(row.get("value", ""))) for row in scoped_gsm_rows
                  if row.get("field") in {"Sample_title", "Sample_molecule_ch1", "Sample_library_strategy",
                                           "Sample_library_source", "Sample_library_selection"}]
    sra_direct = [(r.get("source_field", ""), str(r.get("value", ""))) for r in sra_records
                  if r.get("source_field") in {"experiment_title", "library_name", "library_strategy",
                                                "library_source", "library_selection"}]
    gsm_cell = any(CELL_RESOLVED.search(analysis_text(value, field)) for field, value in gsm_direct)
    sra_cell = any(CELL_RESOLVED.search(analysis_text(value, field)) for field, value in sra_direct)
    force_cell_branch = axis == "observation" and gsm_cell and (not sra_records or sra_cell)
    if not mixed and not force_cell_branch:
        return protocol_records
    aligned_special, aligned_broad = sra_member_branch_alignment(scoped_gsm_rows, sra_records)
    if linked_srx_count <= 1:
        aligned_special |= special_branch_codes(gsm_direct)
        aligned_broad |= any(RNA_STRATEGY.fullmatch(value.strip()) or
                             (field in {"Sample_title", "Sample_library_strategy"} and
                              RNA_TASK.search(analysis_text(value, field)))
                             for field, value in gsm_direct)
        if not sra_records:
            sra_cell = gsm_cell
    out = []
    for record in protocol_records:
        field = record.get("source_field", "")
        if field not in {"description", "library_construction_protocol", "Sample_extract_protocol_ch1"}:
            out.append(record)
            continue
        for index, clause in enumerate(protocol_clauses(str(record.get("value", ""))), 1):
            searchable = analysis_text(clause, field)
            clause_special = {code for code, pattern in SPECIAL_TASK.items() if pattern.search(searchable)}
            has_broad = bool(BROAD_BRANCH_MARKER.search(searchable))
            if axis == "transcriptome":
                if clause_special and not (clause_special & aligned_special):
                    continue
                if has_broad and not aligned_broad:
                    continue
                if not clause_special and not has_broad and not (aligned_special or aligned_broad):
                    continue
                # A broad RNA preparation statement does not describe a special
                # branch merely because it appears in the same shared protocol.
            elif axis == "observation":
                if force_cell_branch and not CELL_RESOLVED.search(searchable):
                    continue
                if CELL_RESOLVED.search(searchable) and not (gsm_cell and sra_cell):
                    continue
            elif axis == "technology":
                if TECH_LONG_TEXT.search(searchable):
                    model = next((r for r in sra_records if r.get("source_field") == "instrument_model"), None)
                    if model is not None and model_kind_for_record(model) == "SHORT":
                        continue
                if TECH_SHORT_TEXT.search(searchable):
                    model = next((r for r in sra_records if r.get("source_field") == "instrument_model"), None)
                    if model is not None and model_kind_for_record(model) == "LONG":
                        continue
            clause_record = dict(record)
            clause_record["value"] = clause
            clause_record["source_record_id"] = record["source_record_id"] + f":CLAUSE:{index:02d}"
            out.append(clause_record)
    return out


def scoped_sra_records(gsm_rows: list[dict], sra_records: list[dict], axis: str,
                       linked_srx_count: int, current_srx: str = "") -> list[dict]:
    if not sra_records:
        return []
    if axis == "observation":
        eligible = [record for record in sra_records if record.get("source_field") in {"description", "library_construction_protocol"}]
    else:
        eligible = sra_records
    protocol_records = [record for record in eligible if record.get("source_field") in {"description", "library_construction_protocol"}]
    direct_records = [record for record in eligible if record not in protocol_records]
    return direct_records + scope_protocol_records(gsm_rows, protocol_records, sra_records, axis,
                                                    linked_srx_count, current_srx)


def scoped_geo_records(gsm_rows: list[dict], geo_records: list[dict], sra_records: list[dict], axis: str,
                       linked_srx_count: int, current_srx: str = "") -> list[dict]:
    protocol_records = [record for record in geo_records if record.get("source_field") == "Sample_extract_protocol_ch1"]
    direct_records = [record for record in geo_records if record not in protocol_records]
    return direct_records + scope_protocol_records(gsm_rows, protocol_records, sra_records, axis,
                                                    linked_srx_count, current_srx)


def scoped_ena_task_records(gsm_rows: list[dict], ena_records: list[dict], sra_records: list[dict],
                            linked_srx_count: int, current_srx: str) -> list[dict]:
    """Apply the frozen GSM/SRX branch rule to exact ENA method text as well as GEO/SRA text."""
    task_records = []
    for rec in ena_records:
        enarow = rec["ena_row"]
        for field in sorted(ENA_TASK_FIELDS):
            value = enarow.get(field, "")
            if value:
                rec_copy = dict(rec)
                rec_copy["source_field"] = field
                rec_copy["value"] = value
                task_records.append(rec_copy)
    protocol_records = [r for r in task_records if r.get("source_field") in {"description", "library_construction_protocol"}]
    direct_records = [r for r in task_records if r not in protocol_records]
    scoped_protocol = scope_protocol_records(gsm_rows, protocol_records, sra_records + direct_records,
                                             "transcriptome", linked_srx_count, current_srx)
    return direct_records + scoped_protocol


def matched(record: dict, pattern: re.Pattern, rule_code: str, direction: str, axis: str,
            field_override: str | None = None) -> dict | None:
    value = str(record.get("value", ""))
    if not value or FILENAME_ONLY.fullmatch(value.strip()):
        return None
    searchable = analysis_text(value, str(record.get("source_field", "")))
    for hit in pattern.finditer(searchable):
        if not hit_is_scoped_current_unquoted(searchable, hit.start(), hit.end()):
            continue
        if is_negated(searchable, hit.start(), hit.end()):
            continue
        left = max(searchable.rfind(mark, 0, hit.start()) for mark in (".", ";", "!", "?", "\n")) + 1
        right_candidates = [searchable.find(mark, hit.end()) for mark in (".", ";", "!", "?", "\n")
                            if searchable.find(mark, hit.end()) >= 0]
        right = min(right_candidates) if right_candidates else len(searchable)
        clause = searchable[left:right]
        if rule_code == "TASK_SMALL_RNA" and MI_RNA_KIT_ONLY.search(clause):
            if not SMALL_RNA_ASSAY_CONTEXT.search(clause):
                continue
        if rule_code == "TASK_CIRCULAR" and CIRCULAR_ANALYSIS_CONTEXT.search(clause) and \
                not CIRCULAR_WETLAB_CONTEXT.search(clause):
            # A downstream circRNA analysis label is not a native circRNA library method.
            continue
        return {"axis": axis, "direction": direction, "rule_code": rule_code,
                "record": record, "field": field_override or record.get("source_field", ""),
                "excerpt": excerpt(value, hit.start(), hit.end())}
    return None


def as_evidence(cue: dict, unit_id: str, gse: str, gsm: str, srx: str) -> dict:
    r = cue["record"]
    row = {"unit_id": unit_id, "gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx,
           "axis": cue["axis"], "direction": cue["direction"], "rule_code": cue["rule_code"],
           "source_system": r.get("source_system", ""), "source_scope": r.get("source_scope", ""),
           "source_record_id": r.get("source_record_id", ""),
           "source_field": r.get("source_field_path", cue.get("field", "")),
           "source_line_or_row": r.get("source_line_or_row", ""), "source_sha256": r.get("source_sha256", ""),
           "source_path": r.get("source_path", ""), "excerpt": cue.get("excerpt", "")}
    row["evidence_clause_id"] = digest_text("\0".join(str(row[x]) for x in (
        "unit_id", "axis", "direction", "rule_code", "source_system", "source_record_id", "source_field",
        "source_line_or_row", "source_sha256", "excerpt")))
    return row


def make_review_absence(unit_id: str, gse: str, gsm: str, srx: str, axis: str,
                        geo_hashes: list[str], ena_hashes: list[str], ncbi_hashes: list[str],
                        sra_hashes: list[str], geo_path: str, ena_paths: list[str], ncbi_paths: list[str],
                        sra_paths: list[str], examined: str) -> dict:
    source_hashes = ";".join(sorted(set(geo_hashes + ena_hashes + ncbi_hashes + sra_hashes)))
    path = ";".join(sorted(set([geo_path] + ena_paths + ncbi_paths + sra_paths)))
    rec = {"source_system": "DERIVED_REVIEW", "source_scope": "UNIT", "source_record_id": unit_id,
           "source_field": examined, "source_line_or_row": "", "source_sha256": source_hashes,
           "source_path": path, "value": "", "gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx}
    return {"axis": axis, "direction": "ABSENCE_OF_RULE_QUALIFIED_FACT", "rule_code": axis + "_NO_DECISIVE_EVIDENCE",
            "record": rec, "field": examined,
            "excerpt": "Reviewed the frozen field scope for this exact unit; no rule-qualified positive or explicit exclusion fact was established."}


def make_conflict_cue(axis: str, rule: str, left: dict, right: dict) -> list[dict]:
    cues = []
    for item in (left, right):
        # Axis decision helpers may pass an evidence cue (with an embedded
        # source record) or a raw source record. Keep the official source object
        # in the conflict clause so every assertion remains traceable.
        cue = item if isinstance(item.get("record"), dict) else None
        rec = cue["record"] if cue else item
        value = str(rec.get("value", ""))
        cues.append({"axis": axis, "direction": "CONFLICT", "rule_code": rule, "record": rec,
                     "field": cue.get("field", rec.get("source_field", "")) if cue else rec.get("source_field", ""),
                     "excerpt": cue.get("excerpt", "") if cue else excerpt(value, 0, min(len(value), 120))})
    return cues


def collect_geo_records(gsm_rows: list[dict], axis: str, linked_srx_count: int, srx: str) -> list[dict]:
    if axis == "observation":
        allowed = GEO_MATERIAL_FIELDS
    elif axis == "transcriptome":
        allowed = GEO_TASK_FIELDS
    else:
        allowed = GEO_TECH_FIELDS
    out = []
    for row in gsm_rows:
        field = row.get("field", "")
        if field not in allowed:
            continue
        value = row.get("value", "")
        # Library and instrument facts attached to a multi-SRX GSM cannot cross to
        # an experiment unless the exact SRX is explicitly named in that value.
        branch_fields = {"Sample_library_strategy", "Sample_library_source", "Sample_library_selection",
                         "Sample_molecule_ch1", "Sample_extract_protocol_ch1", "Sample_instrument_model",
                         "Sample_title", "Sample_description"}
        if axis in {"transcriptome", "technology"} and linked_srx_count > 1 and field in branch_fields:
            if not re.search(rf"(?<![A-Z0-9]){re.escape(srx)}(?!\d)", value, re.I):
                continue
        out.append(row)
    return [source_record_for_geo(r, r.get("gsm_accession", ""), r.get("gse_accession", ""), srx) for r in out]


def attributed_series_records(series_rows: list[dict], gse: str, gsm: str, srx: str,
                              linked_srx_count: int, axis: str) -> list[dict]:
    if axis not in {"observation", "transcriptome", "technology"}:
        return []
    out = []
    for row in series_rows:
        if row.get("field") not in SERIES_FIELDS:
            continue
        for part in chunks_text(row.get("value", "")):
            if not re.search(rf"(?<![A-Z0-9]){re.escape(gsm)}(?!\d)", part, re.I):
                continue
            if linked_srx_count > 1 and not re.search(rf"(?<![A-Z0-9]){re.escape(srx)}(?!\d)", part, re.I):
                continue
            copy = dict(row)
            copy["value"] = part
            copy["source_field"] = row.get("field", "")
            copy["entity_type"] = "SERIES"
            copy["source_system"] = "GEO_SERIES_ATTRIBUTED"
            copy["source_scope"] = "GSM/SRX_ATTRIBUTED"
            copy["source_record_id"] = row.get("evidence_id", "")
            copy["source_line_or_row"] = row.get("line_number", "")
            copy["source_sha256"] = row.get("source_sha256", "")
            copy["source_path"] = row.get("source_path", "")
            out.append(copy)
    return out


def common_series_record(scope: dict, series_rows: list[dict], gse: str, gsm: str, srx: str,
                         axis: str) -> list[dict]:
    out = []
    for row in scope:
        if (row["gse_accession"], row["gsm_accession"], row["srx_accession"], row["axis"]) != (gse, gsm, srx, axis):
            continue
        source = next((item for item in series_rows
                       if str(item.get("line_number", "")) == row["source_line_or_row"] and
                       item.get("field") == row["source_field"] and
                       item.get("source_sha256") == row["source_sha256"]), None)
        if source is None:
            raise ValueError(f"Common Series scope no longer identifies a raw Series source row: {row['scope_id']}")
        record = dict(source)
        record.update({"value": row["clause_text"], "source_field": row["source_field"],
                       "source_system": "GEO_SERIES_SCOPED_REVIEW", "source_scope": row["scope_basis"],
                       "source_record_id": source.get("evidence_id", ""),
                       "source_line_or_row": row["source_line_or_row"],
                       "source_path": source.get("source_relative_path", source.get("source_path", "")),
                       "gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx})
        out.append(record)
    return out


def normalize_strategy(rec: dict) -> str:
    return str(rec.get("value", "")).strip()


def decide_observation(records: list[dict]) -> tuple[str, list[dict]]:
    positive, negative = [], []
    member_material = []
    member_extraction = []
    growth_rows = []
    harvest_rows = []
    for rec in records:
        field = rec.get("source_field", "")
        if rec.get("source_system") == "ENA_READ_RUN":
            continue
        if field in {"Sample_source_name_ch1", "Sample_characteristics_ch1", "Sample_title",
                     "Sample_description", "Series_title", "Series_summary", "Series_overall_design"}:
            cue = matched(rec, BULK_DECLARATION, "OBS_EXPLICIT_BULK_DECLARATION", "SUPPORT", "observation")
            if cue:
                positive.append(cue)
        cue = matched(rec, CELL_RESOLVED, "OBS_CELL_RESOLVED_OR_SPATIAL", "EXCLUDE", "observation")
        if cue:
            negative.append(cue)
        if rec.get("source_system") == "GEO_SAMPLE" and field in {
                "Sample_source_name_ch1", "Sample_characteristics_ch1", "Sample_title", "Sample_description"}:
            searchable = analysis_text(str(rec.get("value", "")), field)
            material = POPULATION_MATERIAL.search(searchable)
            if material and hit_is_scoped_current_unquoted(searchable, material.start(), material.end()) and \
                    not is_negated(searchable, material.start(), material.end()):
                member_material.append((rec, material))
        if rec.get("source_system") == "GEO_SAMPLE" and field == "Sample_extract_protocol_ch1":
            searchable = analysis_text(str(rec.get("value", "")), field)
            extraction = RNA_EXTRACTION.search(searchable)
            if extraction and hit_is_scoped_current_unquoted(searchable, extraction.start(), extraction.end()) and \
                    not is_negated(searchable, extraction.start(), extraction.end()):
                member_extraction.append((rec, extraction))
        # RNA extracted from a named tissue or cultured-cell population is a direct
        # population-to-library preparation fact. Material names alone are not.
        if field in {"Sample_extract_protocol_ch1", "Series_overall_design"}:
            val = rec.get("value", "")
            searchable = analysis_text(val, field)
            extraction = RNA_EXTRACTION.search(searchable)
            material = POPULATION_MATERIAL.search(searchable)
            if (extraction and material and
                    hit_is_scoped_current_unquoted(searchable, extraction.start(), extraction.end()) and
                    hit_is_scoped_current_unquoted(searchable, material.start(), material.end()) and
                    matched(rec, CELL_RESOLVED, "OBS_CELL_RESOLVED_OR_SPATIAL", "EXCLUDE", "observation") is None):
                positive.append({"axis": "observation", "direction": "SUPPORT",
                                 "rule_code": "OBS_RNA_EXTRACTION_FROM_POPULATION_MATERIAL", "record": rec,
                                 "field": field, "excerpt": excerpt(val, min(extraction.start(), material.start()),
                                                                       max(extraction.end(), material.end()))})
        if rec.get("source_system") == "GEO_SAMPLE" and field == "Sample_growth_protocol_ch1":
            value = str(rec.get("value", ""))
            searchable = analysis_text(value, field)
            for hit in CULTURE_CONTEXT.finditer(searchable):
                if hit_is_scoped_current_unquoted(searchable, hit.start(), hit.end()) and not is_negated(searchable, hit.start(), hit.end()):
                    growth_rows.append((rec, hit))
                    break
        if rec.get("source_system") == "GEO_SAMPLE" and field == "Sample_extract_protocol_ch1":
            value = str(rec.get("value", ""))
            searchable = analysis_text(value, field)
            for hit in CELL_BATCH_HARVEST.finditer(searchable):
                if hit_is_scoped_current_unquoted(searchable, hit.start(), hit.end()) and not is_negated(searchable, hit.start(), hit.end()):
                    harvest_rows.append((rec, hit))
                    break
        if field in {"Sample_extract_protocol_ch1", "description", "library_construction_protocol"}:
            cue = matched(rec, CELL_BATCH_RNA_EXTRACTION, "OBS_SORTED_MULTI_CELL_BATCH_TO_RNA", "SUPPORT", "observation")
            if cue:
                positive.append(cue)
        # Issue 29 amendment 02 allows exact experiment text to establish the
        # material and preparation for its own SRX when the population harvest is explicit.
        if rec.get("source_system") == "SRA_EXPERIMENT_XML" and field in {"description", "library_construction_protocol"}:
            value = str(rec.get("value", ""))
            searchable = analysis_text(value, field)
            for hit in CELL_BATCH_HARVEST.finditer(searchable):
                if hit_is_scoped_current_unquoted(searchable, hit.start(), hit.end()) and not is_negated(searchable, hit.start(), hit.end()):
                    positive.append({"axis": "observation", "direction": "SUPPORT",
                                     "rule_code": "OBS_EXACT_EXPERIMENT_CELL_BATCH_HARVEST", "record": rec,
                                     "field": field, "excerpt": excerpt(value, hit.start(), hit.end())})
                    break
    # Join explicit material and extraction statements only inside the same
    # current GEO GSM/SRX decision unit. Branch-scoped protocol filtering above
    # removes unassigned sibling-library methods before this pair is considered.
    for material_rec, material_hit in member_material:
        for extraction_rec, extraction_hit in member_extraction:
            if (material_rec.get("gse_accession"), material_rec.get("gsm_accession")) != \
                    (extraction_rec.get("gse_accession"), extraction_rec.get("gsm_accession")):
                continue
            positive.extend([
                {"axis": "observation", "direction": "SUPPORT", "rule_code": "OBS_MEMBER_MATERIAL_TO_RNA_EXTRACTION",
                 "record": material_rec, "field": material_rec.get("source_field", ""),
                 "excerpt": excerpt(str(material_rec.get("value", "")), material_hit.start(), material_hit.end())},
                {"axis": "observation", "direction": "SUPPORT", "rule_code": "OBS_MEMBER_MATERIAL_TO_RNA_EXTRACTION",
                 "record": extraction_rec, "field": extraction_rec.get("source_field", ""),
                 "excerpt": excerpt(str(extraction_rec.get("value", "")), extraction_hit.start(), extraction_hit.end())},
            ])
            break
        if any(c.get("rule_code") == "OBS_MEMBER_MATERIAL_TO_RNA_EXTRACTION" and
               c.get("record") is material_rec for c in positive):
            break
    for growth, growth_hit in growth_rows:
        for harvest, harvest_hit in harvest_rows:
            if (growth.get("gse_accession"), growth.get("gsm_accession")) != (harvest.get("gse_accession"), harvest.get("gsm_accession")):
                continue
            positive.append({"axis": "observation", "direction": "SUPPORT",
                             "rule_code": "OBS_CULTURED_CELL_POPULATION_MAINTAINED", "record": growth,
                             "field": growth.get("source_field", ""),
                             "excerpt": excerpt(str(growth.get("value", "")), growth_hit.start(), growth_hit.end())})
            positive.append({"axis": "observation", "direction": "SUPPORT",
                             "rule_code": "OBS_CULTURED_CELL_BATCH_HARVEST", "record": harvest,
                             "field": harvest.get("source_field", ""),
                             "excerpt": excerpt(str(harvest.get("value", "")), harvest_hit.start(), harvest_hit.end())})
            break
    if positive and negative:
        return "UNRESOLVED", make_conflict_cue("observation", "OBS_BULK_CELL_RESOLVED_CONFLICT", positive[0]["record"], negative[0]["record"])
    if negative:
        return "NON_TARGET", negative
    if positive:
        return "TARGET", positive
    return "UNRESOLVED", []


def strategy_cues(records: list[dict]) -> tuple[list[dict], list[dict]]:
    positive, negative = [], []
    for rec in records:
        field = rec.get("source_field", "")
        if field not in {"Sample_library_strategy", "library_strategy"}:
            continue
        value = normalize_strategy(rec)
        if RNA_STRATEGY.fullmatch(value):
            positive.append({"axis": "transcriptome", "direction": "SUPPORT", "rule_code": "TASK_RNA_SEQ_STRATEGY",
                             "record": rec, "field": field, "excerpt": value})
        elif value and value.upper() not in {"OTHER", "UNKNOWN", "NONE"} and NON_RNA_STRATEGY.search(value):
            negative.append({"axis": "transcriptome", "direction": "EXCLUDE", "rule_code": "TASK_EXPLICIT_NON_RNA_STRATEGY",
                             "record": rec, "field": field, "excerpt": value})
    return positive, negative


def decide_transcriptome(records: list[dict]) -> tuple[str, list[dict]]:
    strategy_pos, strategy_neg = strategy_cues(records)
    prep = []
    for rec in records:
        field = rec.get("source_field", "")
        value = str(rec.get("value", ""))
        # Enum categories are interpreted only in their proper fields.
        if field in {"Sample_library_selection", "library_selection"}:
            if re.fullmatch(r"\s*(?:polyA|poly[\s-]?A|oligo[\s-]?dT|cDNA_oligo_dT)\s*", value, re.I):
                prep.append({"axis": "transcriptome", "direction": "SUPPORT", "rule_code": "TASK_ORDINARY_POLYA_SELECTION",
                             "record": rec, "field": field, "excerpt": value.strip()})
        if field == "Sample_molecule_ch1":
            if BROAD_PREP_PATTERNS["TASK_POLYA_MOLECULE"].fullmatch(value.strip()):
                prep.append({"axis": "transcriptome", "direction": "SUPPORT", "rule_code": "TASK_POLYA_MRNA_MOLECULE",
                             "record": rec, "field": field, "excerpt": value.strip()})
            if NON_RNA_MOLECULE.fullmatch(value):
                strategy_neg.append({"axis": "transcriptome", "direction": "EXCLUDE", "rule_code": "TASK_NON_RNA_MOLECULE",
                                     "record": rec, "field": field, "excerpt": value.strip()})
        if field in {"library_construction_protocol", "Sample_extract_protocol_ch1", "Sample_description",
                     "Sample_title", "experiment_title", "description", "Series_overall_design",
                     "library_strategy", "Sample_library_strategy", "library_selection", "Sample_library_selection"}:
            for code, pattern in BROAD_PREP_PATTERNS.items():
                # An exact mRNA/poly(A) molecule declaration is decisive only
                # in Sample_molecule_ch1. A free-text description containing
                # only "mRNA" does not establish library preparation.
                if code == "TASK_POLYA_MOLECULE":
                    continue
                cue = matched(rec, pattern, code, "SUPPORT", "transcriptome")
                if cue:
                    prep.append(cue)
            for code, pattern in SPECIAL_TASK.items():
                cue = matched(rec, pattern, code, "EXCLUDE", "transcriptome")
                if cue:
                    # RNase R is only a decisive circRNA signal in an explicit
                    # circular-RNA context; kit names alone remain non-decisive.
                    if code == "TASK_CIRCULAR" and "RNase" in cue["excerpt"] and not re.search(r"circRNA|circular\s+RNA", value, re.I):
                        continue
                    prep.append(cue)
        if field in {"library_selection", "Sample_library_selection"}:
            cue = matched(rec, re.compile(r"\b(?:ChIP|antibody|MBD2|5-methylcytidine|CAGE|RACE|targeted-capture)\b", re.I),
                          "TASK_SPECIAL_LIBRARY_SELECTION", "EXCLUDE", "transcriptome")
            if cue:
                prep.append(cue)
    # Broad ordinary preparation counts only when paired with a current RNA-Seq
    # declaration or an explicit current whole-transcriptome task statement.
    explicit_task = strategy_pos[:]
    for rec in records:
        if rec.get("source_field") in {"Sample_title", "Sample_description", "experiment_title", "description",
                                       "Sample_extract_protocol_ch1", "library_construction_protocol",
                                       "Series_overall_design"}:
            cue = matched(rec, RNA_TASK, "TASK_EXPLICIT_RNA_SEQUENCING", "SUPPORT", "transcriptome")
            if cue:
                explicit_task.append(cue)
    special = [c for c in prep if c["direction"] == "EXCLUDE"]
    # If a source explicitly describes both a broad prep and a special assay for
    # this same branch, preserve the conflict instead of choosing a convenient term.
    broad = [c for c in prep if c["direction"] == "SUPPORT"]
    task_positive = bool(explicit_task and broad)
    if strategy_pos and strategy_neg:
        left = (strategy_pos or broad)[0]
        right = (strategy_neg or special)[0]
        return "UNRESOLVED", make_conflict_cue("transcriptome", "TASK_SAME_OBJECT_METHOD_CONFLICT", left["record"], right["record"])
    # The frozen contract treats a scoped special assay as an explicit exclusion;
    # ordinary downstream library preparation does not cancel that task.
    if special or strategy_neg:
        return "NON_TARGET", special + strategy_neg
    if task_positive:
        return "TARGET", explicit_task + broad
    return "UNRESOLVED", []


def model_kind(value: str) -> str:
    value = value.strip()
    if not value:
        return "MISSING"
    is_long = bool(LONG_MODEL.search(value))
    is_short = bool(SHORT_MODEL.search(value))
    if is_long and is_short:
        return "AMBIGUOUS"
    if is_long:
        return "LONG"
    if is_short:
        if re.search(r"\b(?:Complete\s+Long|synthetic\s+long|long[\s-]+read)\b", value, re.I):
            return "AMBIGUOUS"
        return "SHORT"
    if NONSEQUENCING_MODEL.search(value):
        return "NONSEQUENCING"
    return "UNKNOWN"


def model_kind_for_record(record: dict) -> str:
    value = str(record.get("value", ""))
    field_path = str(record.get("source_field_path", ""))
    sra_illumina = record.get("source_system") == "SRA_EXPERIMENT_XML" and field_path.startswith("PLATFORM/ILLUMINA/")
    ena_illumina = (record.get("source_system") == "ENA_READ_RUN" and
                    str(record.get("ena_row", {}).get("instrument_platform", "")).upper() == "ILLUMINA")
    if sra_illumina or ena_illumina:
        value = "Illumina " + value
    return model_kind(value)


def model_identity(value: str) -> str:
    """Keep model matching literal apart from its official platform prefix."""
    value = re.sub(r"^\s*Illumina\s+", "", str(value), flags=re.I)
    return re.sub(r"\s+", " ", value).strip().casefold()


def decide_technology(records: list[dict]) -> tuple[str, list[dict]]:
    models = []
    explicit_short, explicit_long = [], []
    for rec in records:
        field = rec.get("source_field", "")
        value = str(rec.get("value", ""))
        if field in {"instrument_model", "Sample_instrument_model"}:
            kind = model_kind_for_record(rec)
            if kind in {"SHORT", "LONG", "NONSEQUENCING", "AMBIGUOUS", "UNKNOWN"} and value.strip():
                models.append((kind, rec))
        if field in {"library_construction_protocol", "Sample_extract_protocol_ch1", "experiment_title",
                     "description", "Sample_title", "Sample_description"}:
            short = matched(rec, re.compile(r"\b(?:short[\s-]+read(?:s| sequencing)?|\d{1,3}\s*(?:bp|base)[\s-]+(?:single|paired)|PE\s*\d{2,3}|SE\s*\d{2,3})\b", re.I),
                            "TECH_EXPLICIT_SHORT_READ_CONTEXT", "SUPPORT", "technology")
            long = matched(rec, re.compile(r"\b(?:long[\s-]+read(?:s| sequencing)?|ultra[\s-]+long|single[\s-]+molecule\s+long)\b", re.I),
                           "TECH_EXPLICIT_LONG_READ_CONTEXT", "EXCLUDE", "technology")
            if short:
                explicit_short.append(short)
            if long:
                explicit_long.append(long)
    short_models = [rec for kind, rec in models if kind == "SHORT"]
    long_models = [rec for kind, rec in models if kind == "LONG"]
    nonseq_models = [rec for kind, rec in models if kind == "NONSEQUENCING"]
    qualified_short_model_ids = {model_identity(rec.get("value", "")) for rec in short_models
                                 if rec.get("source_system") in {"SRA_EXPERIMENT_XML", "ENA_READ_RUN"}}
    ambiguous_models = [rec for kind, rec in models if kind == "AMBIGUOUS"]
    for kind, rec in models:
        if kind != "UNKNOWN":
            continue
        # A platform-qualified exact SRX/ENA model supplies context to an
        # identical GEO model on this same decision unit. Similar or different
        # model names remain unresolved; this only reconciles literal equality.
        if not (rec.get("source_system") == "GEO_SAMPLE" and
                model_identity(rec.get("value", "")) in qualified_short_model_ids):
            ambiguous_models.append(rec)
    has_conflict = (short_models and long_models) or (explicit_short and explicit_long) or \
                   (short_models and explicit_long) or (long_models and explicit_short) or \
                   (nonseq_models and (short_models or long_models or explicit_short or explicit_long))
    if has_conflict:
        left = (short_models or explicit_short or nonseq_models)[0]
        right = (long_models or explicit_long or short_models)[0]
        return "UNRESOLVED", make_conflict_cue("technology", "TECH_SAME_OBJECT_MODE_CONFLICT", left, right)
    if nonseq_models:
        return "NON_TARGET", [{"axis": "technology", "direction": "EXCLUDE", "rule_code": "TECH_EXPLICIT_NON_SEQUENCING_PLATFORM",
                               "record": r, "field": r.get("source_field", ""), "excerpt": r.get("value", "")} for r in nonseq_models]
    if long_models or explicit_long:
        cues = [{"axis": "technology", "direction": "EXCLUDE", "rule_code": "TECH_EXPLICIT_LONG_READ_MODEL",
                 "record": r, "field": r.get("source_field", ""), "excerpt": r.get("value", "")} for r in long_models]
        return "NON_TARGET", cues + explicit_long
    if short_models and not ambiguous_models:
        return "TARGET", [{"axis": "technology", "direction": "SUPPORT", "rule_code": "TECH_QUALIFIED_SHORT_READ_MODEL",
                            "record": r, "field": r.get("source_field", ""), "excerpt": r.get("value", "")} for r in short_models]
    if explicit_short and not ambiguous_models:
        return "TARGET", explicit_short
    return "UNRESOLVED", []


def gse_unit_state(axis_states: list[str], identity_conflict: bool) -> str:
    if identity_conflict:
        return "UNRESOLVED"
    if all(x == "TARGET" for x in axis_states):
        return "TARGET"
    if "NON_TARGET" in axis_states:
        return "NON_TARGET"
    return "UNRESOLVED"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[2])
    parser.add_argument("--cohort", type=pathlib.Path, required=True)
    parser.add_argument("--contract", type=pathlib.Path, required=True)
    parser.add_argument("--stage-a-source-manifest", type=pathlib.Path, required=True)
    parser.add_argument("--geo-parse-root", type=pathlib.Path, required=True)
    parser.add_argument("--archive-reconciled-root", type=pathlib.Path, required=True)
    parser.add_argument("--archive-source-root", type=pathlib.Path, required=True)
    parser.add_argument("--sra-facts", type=pathlib.Path, required=True)
    parser.add_argument("--sra-status", type=pathlib.Path, required=True)
    parser.add_argument("--sra-evidence-root", type=pathlib.Path, required=True)
    parser.add_argument("--sra-source-prefix", required=True)
    parser.add_argument("--common-series-scope", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    if digest_file(args.cohort) != EXPECTED_COHORT_SHA256:
        raise ValueError("Frozen cohort SHA-256 mismatch")
    if digest_file(args.contract) != EXPECTED_CONTRACT_SHA256:
        raise ValueError("Accepted v1.6.1 Scientific Contract SHA-256 mismatch")
    if digest_file(args.stage_a_source_manifest) != EXPECTED_STAGE_A_MANIFEST_SHA256:
        raise ValueError("Accepted Stage A selected-source manifest SHA-256 mismatch")
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("Reference output must be new or empty")
    args.output.mkdir(parents=True, exist_ok=True)

    cohort = read_tsv(args.cohort)
    gse_recon = {r["gse_accession"]: r for r in read_tsv(args.geo_parse_root / "gse_source_reconciliation.tsv")}
    member_obs = [r for r in read_tsv(args.geo_parse_root / "gsm_membership_observations.tsv") if r["snapshot_id"] == "STAGE_B_CURRENT"]
    relation_obs = [r for r in read_tsv(args.geo_parse_root / "geo_relation_observations.tsv") if r["snapshot_id"] == "STAGE_B_CURRENT"]
    archive_source = {r["accession"]: r for r in read_tsv(args.archive_reconciled_root / "accession_source_observations.tsv")}
    ena_rows = read_tsv(args.archive_reconciled_root / "ena_run_metadata.tsv")
    for row in ena_rows:
        row["source_relative_path"] = row["source_raw_path"]
    current_manifest = read_tsv(args.geo_parse_root.parent / "geo_family_soft" / "source_manifest.tsv")
    current_manifest_by_gse = {r["gse_accession"]: r for r in current_manifest}
    geo_raw_root = args.geo_parse_root.parent / "geo_family_soft"

    cohort_ids = [r["gse_accession"] for r in cohort]
    if len(cohort_ids) != 1000 or len(set(cohort_ids)) != 1000 or set(cohort_ids) != set(gse_recon):
        raise ValueError("Cohort and 1,000 current GEO reconciliation identities differ")
    selection_label_by_gse = {r["gse_accession"]: r["stratum"] for r in cohort}
    if any(gse_recon[gse]["selection_label"] != selection_label_by_gse[gse] for gse in cohort_ids):
        raise ValueError("Current GEO reconciliation labels differ from the frozen A/B cohort labels")
    member_keys = {(r["gse_accession"], r["gsm_accession"]) for r in member_obs}
    member_by_key = {(r["gse_accession"], r["gsm_accession"]): r for r in member_obs}
    fields_by_gsm: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    series_by_gse: dict[str, list[dict]] = collections.defaultdict(list)
    with gzip.open(args.geo_parse_root / "geo_fields.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("snapshot_id") != "STAGE_B_CURRENT":
                continue
            if row.get("source_path"):
                row["source_relative_path"] = str(pathlib.Path(row["source_path"]).relative_to(geo_raw_root))
            if row.get("entity_type") == "SAMPLE" and row.get("gsm_accession"):
                fields_by_gsm[(row["gse_accession"], row["gsm_accession"])].append(row)
            elif row.get("entity_type") == "SERIES":
                series_by_gse[row["gse_accession"]].append(row)

    rels_by_membership: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    rels_by_accession: dict[str, list[dict]] = collections.defaultdict(list)
    unique_edges: dict[tuple[str, str, str], list[dict]] = collections.defaultdict(list)
    for row in relation_obs:
        key = (row["gse_accession"], row["gsm_accession"], row["archive_accession"])
        unique_edges[key].append(row)
        rels_by_membership[key[:2]].append(row)
        rels_by_accession[row["archive_accession"]].append(row)
    expected_sra_accessions = {accession for accession in rels_by_accession if re.fullmatch(r"SRX\d+", accession, re.I)}
    sra_status_rows = read_tsv(args.sra_status)
    sra_status_by_accession = {row["srx_accession"].upper(): row for row in sra_status_rows}
    if len(sra_status_by_accession) != len(sra_status_rows) or set(sra_status_by_accession) != expected_sra_accessions:
        raise ValueError("Exact SRA status rows do not exactly cover the current GEO-linked SRX set")
    sra_fact_rows = read_tsv(args.sra_facts)
    if digest_file(args.sra_evidence_root / "experiment_facts.tsv") != digest_file(args.sra_facts):
        raise ValueError("Repository SRA fact table differs from the exact official capture output")
    sra_facts_by_accession: dict[str, list[dict]] = collections.defaultdict(list)
    for source_row_number, row in enumerate(sra_fact_rows, 2):
        row["source_row_number"] = str(source_row_number)
        accession = row["srx_accession"].upper()
        status = sra_status_by_accession.get(accession)
        if status is None or status["experiment_xml_state"] != "EXACT_EXPERIMENT_XML_PRESENT":
            raise ValueError(f"SRA experiment fact lacks an exact-present source status: {accession}")
        if (row["response_sha256"] != status["exact_experiment_response_sha256"] or
                row["response_path"] != status["exact_experiment_response_path"]):
            raise ValueError(f"SRA fact response identity differs from exact source status: {accession}")
        if row["field_path"] not in set(SRA_FIELD_MAP) | {"EXPERIMENT/@accession"} and not row["field_path"].endswith("/INSTRUMENT_MODEL"):
            raise ValueError(f"SRA fact is outside the frozen exact EXPERIMENT field whitelist: {row['field_path']}")
        sra_facts_by_accession[accession].append(row)
    for accession in expected_sra_accessions:
        has_exact_fact = bool(sra_facts_by_accession.get(accession))
        status_present = sra_status_by_accession[accession]["experiment_xml_state"] == "EXACT_EXPERIMENT_XML_PRESENT"
        if has_exact_fact != status_present:
            raise ValueError(f"SRA facts/status completeness differs for {accession}")
        if status_present and [r["value"] for r in sra_facts_by_accession[accession]
                               if r["field_path"] == "EXPERIMENT/@accession"] != [accession]:
            raise ValueError(f"SRA exact package does not repeat its requested accession: {accession}")
    ena_by_srx: dict[str, list[dict]] = collections.defaultdict(list)
    for row in ena_rows:
        ena_by_srx[row["experiment_accession"]].append(row)
    for edge in unique_edges:
        if (edge[0], edge[1]) not in member_keys:
            raise ValueError("GEO relation edge does not resolve to a current membership row: " + repr(edge))
    for accession in rels_by_accession:
        if accession not in archive_source:
            raise ValueError("No archive source observation row for GEO-linked SRX: " + accession)
    for accession, rows in ena_by_srx.items():
        if accession not in rels_by_accession:
            raise ValueError("ENA run row has no exact current GEO-linked SRX: " + accession)

    # A repeated GEO line for the same exact edge remains evidence but does not
    # create another denominator unit. Distinct parent accessions remain explicit.
    srx_parents: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
    for (gse, gsm, srx) in unique_edges:
        srx_parents[srx].add((gse, gsm))
    srr_parents: dict[str, set[str]] = collections.defaultdict(set)
    for row in ena_rows:
        srr_parents[row["run_accession"]].add(row["experiment_accession"])
    conflicted_srx = {srx for srx, parents in srx_parents.items() if len(parents) > 1}
    conflicted_runs = {srr for srr, parents in srr_parents.items() if len(parents) > 1}
    conflicted_srx.update(parent for srr in conflicted_runs for parent in srr_parents[srr])

    units = []
    evidence = []
    edge_accessions_by_membership: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for gse, gsm, srx in unique_edges:
        edge_accessions_by_membership[(gse, gsm)].add(srx)
    edges_by_membership = {key: sorted(edge_accessions_by_membership.get(key, set())) for key in member_keys}
    relation_obs_count = collections.Counter((r["gse_accession"], r["gsm_accession"]) for r in relation_obs)

    common_scope_rows = read_tsv(args.common_series_scope)
    if common_scope_rows and list(common_scope_rows[0]) != COMMON_SERIES_SCOPE_FIELDS:
        raise ValueError("Common Series scope table columns differ from the frozen case-specific record")
    if not common_scope_rows:
        with args.common_series_scope.open(encoding="utf-8") as handle:
            if handle.readline().rstrip("\r\n").split("\t") != COMMON_SERIES_SCOPE_FIELDS:
                raise ValueError("Empty Common Series scope table has an unexpected header")
    common_scope_by_id: dict[str, list[dict]] = collections.defaultdict(list)
    for row in common_scope_rows:
        common_scope_by_id[row["scope_id"]].append(row)
    common_scope_by_unit_axis: dict[tuple[str, str, str, str], list[dict]] = collections.defaultdict(list)
    fields_by_evidence_id = {r.get("evidence_id", ""): r for rows in fields_by_gsm.values() for r in rows}
    sra_anchor_ids_by_srx = {
        srx: {f"SRA:{r['response_sha256']}:{srx}:{r['source_row_number']}" for r in rows}
        for srx, rows in sra_facts_by_accession.items()
    }
    ena_anchor_ids_by_srx = {
        srx: {f"ENA:{r.get('source_response_sha256','')}:{r.get('source_row_number','')}:{r.get('run_accession','')}"
              for r in rows}
        for srx, rows in ena_by_srx.items()
    }
    for scope_id, rows in common_scope_by_id.items():
        first = rows[0]
        gse = first["gse_accession"]
        if (gse not in selection_label_by_gse or first["selection_label"] != selection_label_by_gse[gse] or
                first["axis"] not in {"observation", "transcriptome", "technology"} or
                first["scope_basis"] != "ALL_ROSTER_UNIFORM_ONE_SRX_PER_MEMBER" or
                first["source_field"] not in {"Series_title", "Series_overall_design"}):
            raise ValueError(f"Common Series scope has an unsupported identity, axis, field, or basis: {scope_id}")
        invariant = ("gse_accession", "selection_label", "axis", "source_field", "source_line_or_row",
                     "source_occurrence", "source_sha256", "clause_number", "clause_text", "scope_basis")
        if any(any(row[key] != first[key] for key in invariant) for row in rows):
            raise ValueError(f"Common Series scope group has inconsistent shared clause identity: {scope_id}")
        current_members = {gsm for g, gsm in member_keys if g == gse}
        if (gse_recon[gse]["current_gse_identity_state"] != "CURRENT_ROSTER_EXACT" or
                {r["gsm_accession"] for r in rows} != current_members or
                len({r["gsm_accession"] for r in rows}) != len(rows)):
            raise ValueError(f"Common Series scope does not cover the exact complete current roster: {scope_id}")
        source_row = next((r for r in series_by_gse[gse]
                           if r.get("field") == first["source_field"] and
                           str(r.get("line_number", "")) == first["source_line_or_row"] and
                           str(r.get("field_occurrence", "")) == first["source_occurrence"] and
                           r.get("source_sha256") == first["source_sha256"]), None)
        if source_row is None:
            raise ValueError(f"Common Series source row is not present in exact current GEO fields: {scope_id}")
        clause_number = int(first["clause_number"])
        parts = chunks_text(source_row.get("value", ""))
        if clause_number < 1 or clause_number > len(parts) or parts[clause_number - 1] != first["clause_text"]:
            raise ValueError(f"Common Series clause does not exactly match its recorded source occurrence: {scope_id}")
        if re.search(r"\b(?:GSM|SRX)\d+\b", first["clause_text"], re.I):
            raise ValueError(f"Common Series clause contains a literal member/experiment identity: {scope_id}")
        for row in rows:
            gsm, srx = row["gsm_accession"], row["srx_accession"]
            linked = edges_by_membership.get((gse, gsm), [])
            if len(linked) != 1 or linked[0] != srx:
                raise ValueError(f"Common Series scope lacks one exact current GSM→SRX edge: {scope_id}/{gsm}")
            sample_rows = fields_by_gsm.get((gse, gsm), [])
            sample_ids = {r.get("evidence_id", "") for r in sample_rows}
            member_anchor_ids = {v for v in row["member_anchor_evidence_ids"].split(";") if v}
            relation_ids = {v for v in row["relation_evidence_ids"].split(";") if v}
            exact_relation_ids = {r.get("evidence_id", "") for r in unique_edges[(gse, gsm, srx)] if r.get("evidence_id")}
            if not member_anchor_ids or not member_anchor_ids <= sample_ids or not relation_ids or relation_ids != exact_relation_ids:
                raise ValueError(f"Common Series member/relation anchors do not resolve exactly: {scope_id}/{gsm}")
            member_fields = {fields_by_evidence_id[eid].get("field", "") for eid in member_anchor_ids}
            if not {"Sample_source_name_ch1", "Sample_extract_protocol_ch1", "Sample_library_strategy"} <= member_fields:
                raise ValueError(f"Common Series member anchors omit source, extraction, or task facts: {scope_id}/{gsm}")
            expected_sra_ids = sra_anchor_ids_by_srx.get(srx, set())
            supplied_sra_ids = {v for v in row["sra_experiment_anchor_ids"].split(";") if v}
            if (sra_status_by_accession.get(srx, {}).get("experiment_xml_state") != "EXACT_EXPERIMENT_XML_PRESENT" or
                    not expected_sra_ids or supplied_sra_ids != expected_sra_ids):
                raise ValueError(f"Common Series scope does not cite the complete exact-SRX EXPERIMENT package: {scope_id}/{gsm}")
            expected_ena_ids = ena_anchor_ids_by_srx.get(srx, set())
            supplied_ena_ids = {v for v in row["ena_run_anchor_ids"].split(";") if v}
            if not expected_ena_ids or supplied_ena_ids != expected_ena_ids:
                raise ValueError(f"Common Series scope does not cite all exact-SRX ENA run rows: {scope_id}/{gsm}")
            if not row["review_rationale"].strip():
                raise ValueError(f"Common Series scope lacks a case-specific review rationale: {scope_id}/{gsm}")
            common_scope_by_unit_axis[(gse, gsm, srx, row["axis"])].append({
                "gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx,
                "axis": row["axis"], "scope_id": scope_id, "source_field": row["source_field"],
                "source_line_or_row": row["source_line_or_row"], "source_sha256": row["source_sha256"],
                "clause_text": row["clause_text"], "scope_basis": row["scope_basis"], "source_row": source_row,
            })
        cue = first["clause_text"]
        eligible = (first["axis"] == "observation" and bool(BULK_DECLARATION.search(cue) or CELL_RESOLVED.search(cue)))
        eligible |= (first["axis"] == "transcriptome" and bool(RNA_TASK.search(cue) or any(p.search(cue) for p in SPECIAL_TASK.values()) or
                                                                      NON_RNA_STRATEGY.search(cue) or any(p.search(cue) for p in BROAD_PREP_PATTERNS.values())))
        eligible |= (first["axis"] == "technology" and bool(SHORT_MODEL.search(cue) or LONG_MODEL.search(cue) or
                                                               NONSEQUENCING_MODEL.search(cue) or TECH_SHORT_TEXT.search(cue) or TECH_LONG_TEXT.search(cue)))
        if not eligible:
            raise ValueError(f"Common Series clause has no frozen-rubric cue for its recorded axis: {scope_id}")

    for member in sorted(member_obs, key=lambda r: (r["gse_accession"], r["gsm_accession"])):
        gse, gsm = member["gse_accession"], member["gsm_accession"]
        linked_srxs = edges_by_membership.get((gse, gsm), [])
        membership_qualified = member["membership_state"] == "DECLARED_AND_PARSED"
        unit_sr_xs = (linked_srxs or ["GSM_ONLY"]) if membership_qualified else []
        gsm_geo_rows = fields_by_gsm.get((gse, gsm), [])
        geo_hashes = sorted({r.get("source_sha256", "") for r in gsm_geo_rows if r.get("source_sha256")})
        gse_source = current_manifest_by_gse[gse]
        gse_hash = gse_source.get("source_sha256", "")
        for srx in unit_sr_xs:
            unit_id = identity(gse, gsm, srx, prefix="U")
            srx_rows = ena_by_srx.get(srx, []) if srx != "GSM_ONLY" else []
            archive_row = archive_source.get(srx, {}) if srx != "GSM_ONLY" else {}
            sra_status = sra_status_by_accession.get(srx, {}) if srx != "GSM_ONLY" else {}
            sra_fact_rows_for_unit = sra_facts_by_accession.get(srx, []) if srx != "GSM_ONLY" else []
            sra_records = [source_record_for_sra(row, gse, gsm, srx, args.sra_source_prefix)
                           for row in sra_fact_rows_for_unit]
            sra_hashes = sorted({r.get("response_sha256", "") for r in sra_fact_rows_for_unit if r.get("response_sha256")})
            sra_hashes.extend(sorted({sra_status.get("exact_experiment_response_sha256", ""),
                                      sra_status.get("exact_esearch_response_sha256", "")} - {"", "NO_RESPONSE_CAPTURED"}))
            sra_paths = sorted({f"{args.sra_source_prefix.rstrip('/')}/{p}" for p in (
                sra_status.get("exact_experiment_response_path", ""),
                sra_status.get("exact_esearch_response_path", "")) if p and p != "NO_RESPONSE_FILE"})
            sra_response_sha = sra_status.get("exact_experiment_response_sha256", "")
            if sra_response_sha == "NO_RESPONSE_CAPTURED":
                sra_response_sha = sra_status.get("exact_esearch_response_sha256", "")
            if sra_response_sha == "NO_RESPONSE_CAPTURED":
                sra_response_sha = ""
            sra_response_path = sra_paths[0] if len(sra_paths) == 1 else ";".join(sra_paths)
            ena_hashes = sorted({r.get("source_response_sha256", "") for r in srx_rows if r.get("source_response_sha256")} |
                                ({archive_row.get("ena_response_sha256", "")} if archive_row.get("ena_response_sha256") else set()))
            ncbi_hashes = [archive_row["ncbi_response_sha256"]] if archive_row.get("ncbi_response_sha256") else []
            ena_query_path = archive_row.get("ena_raw_path", "")
            ncbi_query_path = archive_row.get("ncbi_raw_path", "")
            geo_path = gse_source["raw_path"]
            relation_rows_for_unit = unique_edges.get((gse, gsm, srx), []) if srx != "GSM_ONLY" else []
            rel_ids = sorted({r.get("evidence_id", "") for r in relation_rows_for_unit if r.get("evidence_id")})
            identity_state = "GSM_ONLY_NO_EXPERIMENT_EDGE" if srx == "GSM_ONLY" else "QUALIFIED_GEO_SAMPLE_RELATION"
            identity_conflict = srx in conflicted_srx if srx != "GSM_ONLY" else False
            if identity_conflict:
                identity_state = "CONFLICT_MULTIPLE_PARENT_ASSERTIONS"

            unit_cues: dict[str, list[dict]] = {"observation": [], "transcriptome": [], "technology": []}
            states = {}
            for axis in ("observation", "transcriptome", "technology"):
                # Material evidence is at the current GSM scope. Library/task and
                # instrument evidence from ENA is attached only to exact SRX rows.
                geo_records = collect_geo_records(gsm_geo_rows, axis, len(linked_srxs), srx)
                geo_records = scoped_geo_records(gsm_geo_rows, geo_records, sra_records, axis,
                                                 len(linked_srxs), srx)
                series_records = attributed_series_records(series_by_gse[gse], gse, gsm, srx, len(linked_srxs), axis)
                series_records.extend(common_series_record(common_scope_by_unit_axis[(gse, gsm, srx, axis)],
                                                           series_by_gse[gse], gse, gsm, srx, axis))
                ena_records = [source_record_for_ena(r, gse, gsm, srx) for r in srx_rows]
                scoped_sra = scoped_sra_records(gsm_geo_rows, sra_records, axis, len(linked_srxs), srx)
                if axis == "observation":
                    records = geo_records + series_records + scoped_sra
                    state, cues = decide_observation(records)
                elif axis == "transcriptome":
                    scoped_ena = scoped_ena_task_records(gsm_geo_rows, ena_records, sra_records,
                                                         len(linked_srxs), srx)
                    records = geo_records + series_records + scoped_sra + scoped_ena
                    state, cues = decide_transcriptome(records)
                else:
                    records = geo_records + series_records + scoped_sra
                    for rec in ena_records:
                        enarow = rec["ena_row"]
                        for field in sorted(ENA_TECH_FIELDS):
                            value = enarow.get(field, "")
                            if value:
                                rec_copy = dict(rec)
                                rec_copy["source_field"] = field
                                rec_copy["value"] = value
                                records.append(rec_copy)
                    state, cues = decide_technology(records)
                if not cues:
                    examined = (";".join(sorted(GEO_MATERIAL_FIELDS)) if axis == "observation" else
                                ";".join(sorted(GEO_TASK_FIELDS | ENA_TASK_FIELDS)) if axis == "transcriptome" else
                                ";".join(sorted(GEO_TECH_FIELDS | ENA_TECH_FIELDS)))
                    cues = [make_review_absence(unit_id, gse, gsm, srx if srx != "GSM_ONLY" else "",
                                                axis, geo_hashes, ena_hashes, ncbi_hashes, sra_hashes, geo_path,
                                                [ena_query_path] if ena_query_path else [],
                                                [ncbi_query_path] if ncbi_query_path else [], sra_paths, examined)]
                unit_cues[axis] = cues
                states[axis] = state
                evidence.extend(as_evidence(c, unit_id, gse, gsm, srx if srx != "GSM_ONLY" else "") for c in cues)

            unit_state = gse_unit_state(list(states.values()), identity_conflict)
            technical_scope = ("NOT_APPLICABLE_GSM_ONLY" if srx == "GSM_ONLY" else
                               "UNRESOLVED" if identity_conflict or "UNRESOLVED" in states.values() else
                               "OUT_OF_SCOPE" if "NON_TARGET" in states.values() else "IN_SCOPE")
            unit_reason = []
            if identity_conflict:
                unit_reason.append("IDENTITY_CONFLICT_MULTIPLE_PARENT_ASSERTIONS")
            for axis, state in states.items():
                if state == "UNRESOLVED":
                    unit_reason.append(axis.upper() + "_INSUFFICIENT_OR_CONFLICTING_EVIDENCE")
                elif state == "NON_TARGET":
                    unit_reason.append(axis.upper() + "_EXPLICIT_NON_TARGET_EVIDENCE")
            if srx == "GSM_ONLY":
                ncbi_state, ena_state, ena_count, srrs = "NOT_QUERIED_NO_GEO_EXPERIMENT_EDGE", "NOT_QUERIED_NO_GEO_EXPERIMENT_EDGE", "0", []
                ncbi_response_sha = ena_query_response_sha = ncbi_raw_path = ena_raw_path = ""
            else:
                ncbi_state = archive_row.get("ncbi_status", "MISSING_ARCHIVE_SOURCE_ROW")
                ena_state = archive_row.get("ena_status", "MISSING_ARCHIVE_SOURCE_ROW")
                ena_count = archive_row.get("ena_run_count", "")
                srrs = sorted({r["run_accession"] for r in srx_rows})
                ncbi_response_sha = archive_row.get("ncbi_response_sha256", "")
                ena_query_response_sha = archive_row.get("ena_response_sha256", "")
                ncbi_raw_path = ncbi_query_path
                ena_raw_path = ena_query_path
            if srx != "GSM_ONLY" and ncbi_state == "QUERY_OK_EXACT_ACCESSION_ABSENT":
                unit_reason.append("NCBI_EXACT_ACCESSION_ABSENT_SOURCE_LIMITATION")
            if srx != "GSM_ONLY" and ena_state == "QUERY_OK_NO_EXACT_RUN_ROWS":
                unit_reason.append("ENA_NO_EXACT_RUN_ROWS_SOURCE_LIMITATION")
            if srx == "GSM_ONLY":
                sra_state = "NOT_QUERIED_NO_GEO_SRX_EDGE"
            elif re.fullmatch(r"SRX\d+", srx, re.I):
                sra_state = sra_status.get("experiment_xml_state", "MISSING_SRA_SOURCE_STATUS")
            else:
                sra_state = "NOT_QUERIED_NON_SRX_ACCESSION"
            if sra_state == "EXACT_EXPERIMENT_NOT_PUBLIC":
                unit_reason.append("SRA_EXPERIMENT_NOT_PUBLIC_SOURCE_LIMITATION")
            elif sra_state == "EXACT_ACCESSION_NOT_FOUND":
                unit_reason.append("SRA_EXACT_ACCESSION_NOT_FOUND_SOURCE_LIMITATION")
            elif sra_state == "EXACT_EXPERIMENT_QUERY_UNRESOLVED":
                unit_reason.append("SRA_EXPERIMENT_QUERY_UNRESOLVED_SOURCE_LIMITATION")
            units.append({"unit_id": unit_id, "gse_accession": gse, "selection_label": selection_label_by_gse[gse],
                          "gsm_accession": gsm, "srx_accession": "" if srx == "GSM_ONLY" else srx,
                          "unit_kind": srx, "identity_state": identity_state,
                          "ncbi_accession_state": ncbi_state, "ena_run_state": ena_state,
                          "ena_run_count": ena_count, "sra_experiment_xml_state": sra_state,
                          "sra_experiment_response_sha256": sra_response_sha, "sra_experiment_raw_path": sra_response_path,
                          "ncbi_response_sha256": ncbi_response_sha,
                          "ena_query_response_sha256": ena_query_response_sha, "ncbi_raw_path": ncbi_raw_path,
                          "ena_raw_path": ena_raw_path, "ena_run_accessions": ";".join(srrs),
                          "observation_state": states["observation"], "transcriptome_state": states["transcriptome"],
                          "technology_state": states["technology"], "unit_state": unit_state,
                          "technical_scope": technical_scope, "reason_codes": ";".join(unit_reason),
                          "relation_evidence_ids": ";".join(rel_ids),
                          "geo_sample_source_sha256s": ";".join(geo_hashes),
                          "ena_response_sha256s": ";".join(ena_hashes)})

    for scope_row in common_scope_rows:
        scoped_evidence = [row for row in evidence if row["source_system"] == "GEO_SERIES_SCOPED_REVIEW" and
                           row["gse_accession"] == scope_row["gse_accession"] and
                           row["gsm_accession"] == scope_row["gsm_accession"] and
                           row["srx_accession"] == scope_row["srx_accession"] and
                           row["axis"] == scope_row["axis"] and
                           row["source_field"] == scope_row["source_field"] and
                           row["source_line_or_row"] == scope_row["source_line_or_row"] and
                           row["source_sha256"] == scope_row["source_sha256"] and
                           re.sub(r"\s+", " ", row["excerpt"]).strip() in
                           re.sub(r"\s+", " ", scope_row["clause_text"]).strip()]
        if not scoped_evidence:
            raise ValueError(f"Common Series assignment generated no axis evidence: {scope_row['scope_id']}/{scope_row['gsm_accession']}")

    units.sort(key=lambda r: (r["gse_accession"], r["gsm_accession"], r["unit_kind"]))
    unit_by_member: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    for unit in units:
        unit_by_member[(unit["gse_accession"], unit["gsm_accession"])].append(unit)
    gsm_rows = []
    for member in sorted(member_obs, key=lambda r: (r["gse_accession"], r["gsm_accession"])):
        gse, gsm = member["gse_accession"], member["gsm_accession"]
        children = unit_by_member[(gse, gsm)]
        counts = collections.Counter(u["unit_state"] for u in children)
        if counts["TARGET"]:
            state = "TARGET"
        elif children and counts["NON_TARGET"] == len(children):
            state = "NON_TARGET"
        else:
            state = "UNRESOLVED"
        completeness = ("COMPLETE" if member["membership_state"] == "DECLARED_AND_PARSED" and children and counts["UNRESOLVED"] == 0
                       else "INCOMPLETE_SOURCE_OR_UNRESOLVED_UNITS")
        source = gse_recon[gse]
        gsm_rows.append({"gse_accession": gse, "selection_label": selection_label_by_gse[gse], "gsm_accession": gsm,
                         "membership_state": member["membership_state"],
                         "roster_state": source["current_gse_identity_state"], "unit_count": len(children),
                         "target_unit_count": counts["TARGET"], "non_target_unit_count": counts["NON_TARGET"],
                         "unresolved_unit_count": counts["UNRESOLVED"], "gsm_state": state,
                         "gsm_completeness": completeness, "relation_observation_count": relation_obs_count[(gse, gsm)],
                         "distinct_srx_count": len(edges_by_membership.get((gse, gsm), [])),
                         "geo_source_sha256": source["current_source_sha256"]})

    gse_rows = []
    gsm_by_gse: dict[str, list[dict]] = collections.defaultdict(list)
    for row in gsm_rows:
        gsm_by_gse[row["gse_accession"]].append(row)
    units_by_gse: dict[str, list[dict]] = collections.defaultdict(list)
    for row in units:
        units_by_gse[row["gse_accession"]].append(row)
    for gse in sorted(cohort_ids):
        source = gse_recon[gse]
        members = gsm_by_gse[gse]
        children = units_by_gse[gse]
        counts = collections.Counter(m["gsm_state"] for m in members)
        unit_counts = collections.Counter(u["unit_state"] for u in children)
        roster_exact = source["current_gse_identity_state"] == "CURRENT_ROSTER_EXACT"
        if any(m["gsm_state"] == "TARGET" for m in members):
            state = "TARGET"
        elif roster_exact and members and all(m["gsm_state"] == "NON_TARGET" for m in members):
            state = "NON_TARGET"
        else:
            state = "UNRESOLVED"
        unresolved = counts["UNRESOLVED"]
        all_adjudicated = roster_exact and bool(members) and all(m["membership_state"] == "DECLARED_AND_PARSED" for m in members) and unresolved == 0 and unit_counts["UNRESOLVED"] == 0
        gse_rows.append({"gse_accession": gse, "selection_label": source["selection_label"],
                         "roster_state": source["current_gse_identity_state"],
                         "declared_gsm_count": source["current_declared_gsm_count"],
                         "parsed_gsm_count": source["current_parsed_gsm_count"], "membership_count": len(members),
                         "target_gsm_count": counts["TARGET"], "non_target_gsm_count": counts["NON_TARGET"],
                         "unresolved_gsm_count": unresolved, "target_unit_count": unit_counts["TARGET"],
                         "non_target_unit_count": unit_counts["NON_TARGET"], "unresolved_unit_count": unit_counts["UNRESOLVED"],
                         "gse_state": state, "all_members_adjudicated": str(all_adjudicated).lower(),
                         "incomplete_roster": str(not roster_exact).lower(),
                         "current_geo_source_sha256": source["current_source_sha256"]})

    srx_rows = []
    units_by_srx: dict[str, list[dict]] = collections.defaultdict(list)
    for unit in units:
        if unit["srx_accession"]:
            units_by_srx[unit["srx_accession"]].append(unit)
    for srx in sorted(rels_by_accession):
        src = archive_source[srx]
        sra_src = sra_status_by_accession.get(srx, {})
        related = units_by_srx.get(srx, [])
        c = collections.Counter(u["unit_state"] for u in related)
        gsm_parents = {(r["gse_accession"], r["gsm_accession"]) for r in rels_by_accession[srx]}
        run_ids = sorted({r["run_accession"] for r in ena_by_srx.get(srx, [])})
        states = {u["technical_scope"] for u in related}
        technical_scope = ("UNRESOLVED" if srx in conflicted_srx or "UNRESOLVED" in states else
                           "OUT_OF_SCOPE" if "OUT_OF_SCOPE" in states else
                           "IN_SCOPE" if states == {"IN_SCOPE"} else "UNRESOLVED")
        srx_rows.append({"srx_accession": srx, "ncbi_accession_state": src["ncbi_status"],
                         "ena_run_state": src["ena_status"], "ena_run_count": src["ena_run_count"],
                         "sra_experiment_xml_state": sra_src.get("experiment_xml_state", "NOT_QUERIED_NON_SRX_ACCESSION"),
                         "sra_experiment_response_sha256": (sra_src.get("exact_experiment_response_sha256", "")
                                                            if sra_src.get("exact_experiment_response_sha256") != "NO_RESPONSE_CAPTURED"
                                                            else sra_src.get("exact_esearch_response_sha256", "")),
                         "distinct_srr_count": len(run_ids), "geo_gsm_parent_count": len(gsm_parents),
                         "geo_relation_observation_count": len(rels_by_accession[srx]),
                         "distinct_gsm_srx_edge_count": len({(r["gse_accession"], r["gsm_accession"], r["archive_accession"]) for r in rels_by_accession[srx]}),
                         "identity_state": "CONFLICT_MULTIPLE_PARENT_ASSERTIONS" if srx in conflicted_srx else "QUALIFIED_GEO_SAMPLE_RELATION",
                         "unit_count": len(related), "target_unit_count": c["TARGET"],
                         "non_target_unit_count": c["NON_TARGET"], "unresolved_unit_count": c["UNRESOLVED"],
                         "technical_scope": technical_scope})

    # The machine counts are all derived from these canonical projections, with
    # current A/B carried only as a descriptive selection label.
    unit_states = collections.Counter(r["unit_state"] for r in units)
    gsm_states = collections.Counter(r["gsm_state"] for r in gsm_rows)
    gse_states = collections.Counter(r["gse_state"] for r in gse_rows)
    axis_counts = {axis: collections.Counter(r[axis + "_state"] for r in units)
                   for axis in ("observation", "transcriptome", "technology")}
    current_source = {r["gse_accession"]: r for r in current_manifest}
    relation_triples = {(r["gse_accession"], r["gsm_accession"], r["archive_accession"]) for r in relation_obs}
    srr_edges = {(r["experiment_accession"], r["run_accession"]) for r in ena_rows}
    unique_srrs = {r["run_accession"] for r in ena_rows}
    no_experiment = sum(not edges_by_membership[(g, s)] for g, s in member_keys)
    mismatch_declared = sum(r["membership_state"] == "DECLARED_NO_SAMPLE_ENTITY" for r in member_obs)
    mismatch_parsed = sum(r["membership_state"] == "SAMPLE_ENTITY_NOT_DECLARED" for r in member_obs)
    duplicate_rel_observations = len(relation_obs) - len(relation_triples)
    denom = [
        {"level": "GSE", "denominator": "frozen_gse", "count": len(cohort_ids), "description": "Exact accepted Stage A cohort identities; unchanged."},
        {"level": "GSE→GSM", "denominator": "current_membership_rows", "count": len(member_obs), "description": "Unique current GEO Series/GSM membership rows."},
        {"level": "GSM", "denominator": "distinct_gsm_accessions", "count": len({r['gsm_accession'] for r in member_obs}), "description": "Distinct GSM accessions in the current roster."},
        {"level": "GSE→GSM", "denominator": "declared_but_unparsed_gsm_rows", "count": mismatch_declared, "description": "GEO-declared GSM without a parsed current SAMPLE entity."},
        {"level": "GSE→GSM", "denominator": "parsed_but_undeclared_gsm_rows", "count": mismatch_parsed, "description": "Parsed current SAMPLE GSM absent from Series_sample_id."},
        {"level": "GSE→GSM", "denominator": "gsm_only_memberships", "count": no_experiment, "description": "Current GSM membership with no qualified exact Sample→SRX edge; retained as GSM_ONLY unit."},
        {"level": "GSM→SRX", "denominator": "geo_relation_observations", "count": len(relation_obs), "description": "Current Sample_relation SRX observations, including repeated exact edge occurrences."},
        {"level": "GSM→SRX", "denominator": "distinct_qualified_edges", "count": len(relation_triples), "description": "Unique (GSE,GSM,SRX) edges, each with exact GEO evidence."},
        {"level": "SRX", "denominator": "distinct_geo_linked_srx", "count": len(rels_by_accession), "description": "Distinct exact SRX/ERX/DRX values linked by current GEO Sample relations."},
        {"level": "SRX→SRR", "denominator": "qualified_ena_run_edges", "count": len(srr_edges), "description": "Distinct exact ENA (experiment_accession,run_accession) rows; metadata only."},
        {"level": "SRR", "denominator": "distinct_ena_srr", "count": len(unique_srrs), "description": "Distinct exact ENA run accessions; no read files queried."},
        {"level": "unit", "denominator": "adjudication_units", "count": len(units), "description": "Unique GSE/GSM/SRX units plus one GSM_ONLY unit for each unlinked membership."},
        {"level": "GSE", "denominator": "explicit_empty_or_inconsistent_roster", "count": sum(r["roster_state"] != "CURRENT_ROSTER_EXACT" for r in gse_rows), "description": "Source/membership-limited GSE rows retained in the reference."},
        {"level": "source", "denominator": "ncbi_exact_accession_absent", "count": sum(r["ncbi_status"] == "QUERY_OK_EXACT_ACCESSION_ABSENT" for r in archive_source.values()), "description": "Exact NCBI accession-field query returned zero matches; not a scientific exclusion."},
        {"level": "source", "denominator": "ena_no_exact_run_rows", "count": sum(r["ena_status"] == "QUERY_OK_NO_EXACT_RUN_ROWS" for r in archive_source.values()), "description": "Exact ENA read_run query returned no run rows; not proof that experiment is invalid or non-target."},
        {"level": "source", "denominator": "sra_exact_experiment_xml_present", "count": sum(r["experiment_xml_state"] == "EXACT_EXPERIMENT_XML_PRESENT" for r in sra_status_by_accession.values()), "description": "Exact accession-verified NCBI SRA EXPERIMENT XML packages available; metadata only."},
        {"level": "source", "denominator": "sra_exact_experiment_not_public", "count": sum(r["experiment_xml_state"] == "EXACT_EXPERIMENT_NOT_PUBLIC" for r in sra_status_by_accession.values()), "description": "Exact SRA experiment response explicitly states not public; source limitation, not a scientific exclusion."},
        {"level": "source", "denominator": "sra_exact_accession_not_found", "count": sum(r["experiment_xml_state"] == "EXACT_ACCESSION_NOT_FOUND" for r in sra_status_by_accession.values()), "description": "Exact SRA accession-field query returned zero; source limitation, not a scientific exclusion."},
        {"level": "source", "denominator": "sra_exact_experiment_query_unresolved", "count": sum(r["experiment_xml_state"] == "EXACT_EXPERIMENT_QUERY_UNRESOLVED" for r in sra_status_by_accession.values()), "description": "Exact SRA experiment package could not be verified after bounded retrieval; source limitation."},
        {"level": "identity", "denominator": "srx_multiple_gsm_parents", "count": len({x for x, p in srx_parents.items() if len(p) > 1}), "description": "Contradictory positive GSM parentage for one SRX; unresolved at affected relationships."},
        {"level": "identity", "denominator": "srr_multiple_srx_parents", "count": len(conflicted_runs), "description": "Contradictory ENA SRX parentage for one run; unresolved at affected relationships."},
        {"level": "GSM→SRX", "denominator": "repeated_relation_observations", "count": duplicate_rel_observations, "description": "Repeated observations of an existing exact triple; retained as evidence, not duplicate units."},
    ]
    for state in ("TARGET", "NON_TARGET", "UNRESOLVED"):
        denom.extend([
            {"level": "unit", "denominator": "unit_state_" + state.lower(), "count": unit_states[state], "description": "Adjudication units."},
            {"level": "GSM", "denominator": "gsm_state_" + state.lower(), "count": gsm_states[state], "description": "Per-GSE GSM membership projections."},
            {"level": "GSE", "denominator": "gse_state_" + state.lower(), "count": gse_states[state], "description": "GSE-level reference projections."},
        ])
    for axis, counts in axis_counts.items():
        for state in ("TARGET", "NON_TARGET", "UNRESOLVED"):
            denom.append({"level": "unit", "denominator": axis + "_" + state.lower(), "count": counts[state],
                          "description": "Independent " + axis + " axis judgments across adjudication units."})

    # Write deterministic projections and their source-cited clause table.
    unit_out = args.output / "unit_reference.tsv"
    gsm_out = args.output / "gsm_reference.tsv"
    gse_out = args.output / "gse_reference.tsv"
    srx_out = args.output / "srx_reference.tsv"
    evidence_out = args.output / "evidence_clauses.tsv"
    denom_out = args.output / "denominator_report.tsv"
    write_tsv(unit_out, units, UNIT_FIELDS)
    write_tsv(gsm_out, gsm_rows, GSM_FIELDS)
    write_tsv(gse_out, gse_rows, GSE_FIELDS)
    write_tsv(srx_out, srx_rows, SRX_FIELDS)
    evidence.sort(key=lambda r: (r["gse_accession"], r["gsm_accession"], r["srx_accession"], r["axis"],
                                r["direction"], r["rule_code"], r["source_record_id"], r["source_line_or_row"]))
    write_tsv(evidence_out, evidence, EVIDENCE_FIELDS)
    write_tsv(denom_out, denom, DENOM_FIELDS)
    relation_out = args.output / "relationship_evidence.tsv"
    relation_rows_out = [{k: r.get(k, "") for k in RELATION_FIELDS} for r in relation_obs]
    for row in relation_rows_out:
        if row["source_path"]:
            row["source_path"] = str(pathlib.Path(row["source_path"]).relative_to(geo_raw_root))
    relation_rows_out.sort(key=lambda r: (r["gse_accession"], r["gsm_accession"], r["line_number"], r["evidence_id"]))
    write_tsv(relation_out, relation_rows_out, RELATION_FIELDS)
    roster_out = args.output / "roster_evidence.tsv"
    declared_lines: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    for gse, rows in series_by_gse.items():
        for row in rows:
            if row.get("field") != "Series_sample_id":
                continue
            for accession in re.findall(r"\bGSM\d+\b", row.get("value", ""), re.I):
                declared_lines[(gse, accession.upper())].append(str(row.get("line_number", "")))
    roster_evidence = []
    for member in member_obs:
        key = (member["gse_accession"], member["gsm_accession"])
        sample_lines = [str(r.get("line_number", "")) for r in fields_by_gsm.get(key, [])
                        if r.get("field") == "Sample_geo_accession"]
        roster_evidence.append({"gse_accession": key[0], "gsm_accession": key[1],
                                "selection_label": selection_label_by_gse[key[0]],
                                "membership_state": member["membership_state"],
                                "declared_occurrence_count": member["declared_occurrence_count"],
                                "parsed_sample_entity_count": member["parsed_sample_entity_count"],
                                "series_sample_id_line_numbers": ";".join(sorted(declared_lines.get(key, []), key=lambda x: int(x) if x.isdigit() else -1)),
                                "sample_geo_accession_line_numbers": ";".join(sorted(sample_lines, key=lambda x: int(x) if x.isdigit() else -1)),
                                "source_sha256": member["source_sha256"], "source_path": member["source_path"]})
    roster_evidence.sort(key=lambda r: (r["gse_accession"], r["gsm_accession"]))
    write_tsv(roster_out, roster_evidence, ROSTER_EVIDENCE_FIELDS)
    archive_out = args.output / "archive_source_evidence.tsv"
    archive_evidence = []
    for row in sorted(archive_source.values(), key=lambda r: r["accession"]):
        item = {k: row.get(k, "") for k in ARCHIVE_SOURCE_FIELDS}
        item["ncbi_raw_path"] = row.get("ncbi_raw_path", "")
        item["ena_raw_path"] = row.get("ena_raw_path", "")
        archive_evidence.append(item)
    write_tsv(archive_out, archive_evidence, ARCHIVE_SOURCE_FIELDS)
    sra_fact_out = args.output / "sra_experiment_facts.tsv"
    write_tsv(sra_fact_out, sra_fact_rows, SRA_FACT_FIELDS)
    sra_source_out = args.output / "sra_experiment_source_evidence.tsv"
    sra_source_evidence = []
    for accession in sorted(sra_status_by_accession):
        row = dict(sra_status_by_accession[accession])
        for path_field in ("exact_esearch_response_path", "exact_experiment_response_path"):
            path = row.get(path_field, "")
            row[path_field] = (f"{args.sra_source_prefix.rstrip('/')}/{path}"
                               if path and path != "NO_RESPONSE_FILE" else path)
        row["relation_evidence_ids"] = ";".join(sorted({r.get("evidence_id", "") for r in rels_by_accession[accession]
                                                          if r.get("evidence_id")}))
        sra_source_evidence.append({key: row.get(key, "") for key in SRA_SOURCE_FIELDS})
    write_tsv(sra_source_out, sra_source_evidence, SRA_SOURCE_FIELDS)
    current_manifest_out = args.output / "current_geo_source_manifest.tsv"
    write_tsv(current_manifest_out, current_manifest, list(current_manifest[0].keys()))
    common_scope_out = args.output / "common_series_scope.tsv"
    write_tsv(common_scope_out, common_scope_rows, COMMON_SERIES_SCOPE_FIELDS)
    inputs = {
        "cohort_sha256": digest_file(args.cohort), "scientific_contract_sha256": digest_file(args.contract),
        "stage_a_selected_source_manifest_sha256": digest_file(args.stage_a_source_manifest),
        "current_geo_source_manifest_sha256": digest_file(args.geo_parse_root.parent / "geo_family_soft" / "source_manifest.tsv"),
        "current_geo_capture_summary_sha256": digest_file(args.geo_parse_root.parent / "geo_family_soft" / "capture_summary.json"),
        "current_geo_request_journal_sha256": digest_file(args.geo_parse_root.parent / "geo_family_soft" / "request_journal.jsonl"),
        "geo_fields_sha256": digest_file(args.geo_parse_root / "geo_fields.jsonl.gz"),
        "geo_relations_sha256": digest_file(args.geo_parse_root / "geo_relation_observations.tsv"),
        "geo_membership_sha256": digest_file(args.geo_parse_root / "gsm_membership_observations.tsv"),
        "geo_reconciliation_sha256": digest_file(args.geo_parse_root / "gse_source_reconciliation.tsv"),
        "archive_reconciliation_summary_sha256": digest_file(args.archive_reconciled_root / "reconciliation_summary.json"),
        "archive_request_manifest_sha256": digest_file(args.archive_source_root / "request_manifest.tsv"),
        "archive_request_journal_sha256": digest_file(args.archive_source_root / "request_journal.jsonl"),
        "external_source_roots": {
            "current_geo": str(geo_raw_root).replace(str(pathlib.Path.home()), "~", 1),
            "archive_metadata": str(args.archive_source_root).replace(str(pathlib.Path.home()), "~", 1),
            "sra_experiment_xml": str(args.sra_evidence_root).replace(str(pathlib.Path.home()), "~", 1),
        },
        "archive_source_observations_sha256": digest_file(args.archive_reconciled_root / "accession_source_observations.tsv"),
        "ena_run_metadata_sha256": digest_file(args.archive_reconciled_root / "ena_run_metadata.tsv"),
        "sra_experiment_facts_sha256": digest_file(args.sra_facts),
        "sra_experiment_status_sha256": digest_file(args.sra_status),
        "sra_experiment_capture_summary_sha256": digest_file(args.sra_evidence_root / "capture_summary.json"),
        "sra_experiment_request_journal_sha256": digest_file(args.sra_evidence_root / "request_journal.jsonl"),
        "common_series_scope_sha256": digest_file(args.common_series_scope),
    }
    summary = {"reference_schema_version": "1.0.0-stage-b", "frozen_population_gse": len(cohort_ids),
               "adjudication_unit_count": len(units), "gse_state_counts": dict(gse_states),
               "gsm_state_counts": dict(gsm_states), "unit_state_counts": dict(unit_states),
               "axis_state_counts": {axis: dict(counts) for axis, counts in axis_counts.items()},
               "source_denominators": {r["denominator"]: r["count"] for r in denom},
               "input_identities": inputs,
               "output_sha256": {p.name: digest_file(p) for p in (unit_out, gsm_out, gse_out, srx_out, evidence_out,
                                                                       denom_out, relation_out, roster_out, archive_out,
                                                                       sra_fact_out, sra_source_out, current_manifest_out,
                                                                       common_scope_out)}}
    (args.output / "build_summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
