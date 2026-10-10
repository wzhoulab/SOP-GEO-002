#!/usr/bin/env python3
"""Independent raw-source, identity, projection, and sampled science verifier."""

from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
import json
import pathlib
import re
import urllib.parse
import xml.etree.ElementTree as ET


COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
STAGE_A_MANIFEST_SHA256 = "f929ab8398b16f9564ff8aa2be4ecc3f12620b37e28c66ffcbb508ebda75c5d6"
PRIOR_REFERENCE_SHA256 = "82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158"
AUDIT_SEED = "SOP-GEO-002-issue29-stage-b-audit-v1"
ARCHIVE_EXPERIMENT = re.compile(r"\b((?:SRX|ERX|DRX)\d+)\b", re.I)
ARCHIVE_ANY = re.compile(r"\b((?:SRX|ERX|DRX|SRR|ERR|DRR)\d+)\b", re.I)
GSM = re.compile(r"\b(GSM\d+)\b", re.I)
SAMPLE_FIELDS = {
    "Sample_geo_accession", "Sample_title", "Sample_source_name_ch1", "Sample_characteristics_ch1",
    "Sample_description", "Sample_molecule_ch1", "Sample_extract_protocol_ch1", "Sample_growth_protocol_ch1",
    "Sample_treatment_protocol_ch1", "Sample_library_strategy", "Sample_library_source",
    "Sample_library_selection", "Sample_instrument_model", "Sample_organism_ch1", "Sample_relation",
}
SERIES_FIELDS = {"Series_geo_accession", "Series_title", "Series_summary", "Series_overall_design", "Series_sample_id"}
ENA_FIELDS = ["experiment_accession", "run_accession", "experiment_title", "description", "library_strategy",
              "library_source", "library_selection", "library_name", "library_layout",
              "library_construction_protocol", "instrument_platform", "instrument_model", "scientific_name", "tax_id"]
AUDIT_CELL = re.compile(r"\bsingle[\s-]+cell(?:s)?\b|\bsingle[\s-]+nucle(?:us|i)\b|\bsingle[\s-]+oocyte\b|"
                        r"\bscRNA(?:[\s-]?seq)?\b|\bsnRNA(?:[\s-]?seq)?\b|\bscATAC(?:[\s-]?seq)?\b|"
                        r"\bsnATAC(?:[\s-]?seq)?\b|\bpseudobulk\b|\bpseudo[\s-]?bulk\b|"
                        r"\bDrop[\s-]?seq\b|\bGEM(?:s)?\b.{0,45}\b(?:cell|partition|encapsulat)|"
                        r"\b(?:cell|partition|encapsulat).{0,45}\bGEM(?:s)?\b|\b(?:cell[\s-]+barcodes?|barcoded[\s-]+cells?|cell[\s-]+identit\w*)\b|"
                        r"\b(?:Visium|Stereo[\s-]?seq|MERFISH|seqFISH|Slide[\s-]?seq|CosMx|Xenium|GeoMx)\b|"
                        r"\bspatial(?:ly)?[\s-]+(?:resolved|transcriptom\w*|gene[\s-]+expression)\b|"
                        r"\bin[\s-]+situ\s+(?:RNA|transcriptom\w*|sequenc\w*)\b", re.I)
AUDIT_BULK = re.compile(r"\bbulk[\s-]*(?:RNA(?:[\s-]?seq)?|transcriptom\w*|sequenc\w*|population|tissue|sample|library|assay)\b|"
                        r"\bbulk\s+(?:liver|kidney|lung|heart|brain|spleen|muscle|placenta|intestin\w*|tissue|organ)\s+"
                        r"(?:RNA|transcriptom\w*|sequenc\w*)\b|"
                        r"\bwhole[\s-]+(?:tissue|organ|blood|cell[\s-]+population|population)\b|"
                        r"\bpopulation[\s-]+(?:level|based)[\s-]+(?:RNA|transcriptom\w*|sequenc\w*)\b", re.I)
AUDIT_EXTRACTION = re.compile(r"\b(?:total\s+|poly[\s-]?A\s+|mRNA\s+)?RNA\b.{0,100}\b(?:extract\w*|isolat\w*|purif\w*)\b|"
                             r"\b(?:extract\w*|isolat\w*|purif\w*)\b.{0,60}\b(?:total\s+|poly[\s-]?A\s+|mRNA\s+)?RNA\b|"
                             r"\b(?:total\s+|poly[\s-]?A\s+|mRNA\s+)?RNA\b.{0,60}\bharvest\w*\b.{0,80}\b(?:Trizol|phenol|lysis)\b", re.I)
AUDIT_MATERIAL = re.compile(r"\b(?:whole\s+)?(?:frozen\s+|fresh\s+|cultured\s+|primary\s+|bulk\s+)?"
                           r"(?:tissues?|organs?|seedlings?|myceli\w*|blood|biops(?:y|ies)|tumou?r(?:s)?|"
                           r"xenograft\s+cells?|mononuclear\s+cells?|cell\s+lines?|cell\s+cultures?|"
                           r"cultured\s+cells?|cells?\s+from\s+(?:a\s+)?(?:culture|line)|cell\s+populations?)\b", re.I)
AUDIT_RNA_TASK = re.compile(r"\bRNA[\s-]?seq(?:uencing)?\b|\btranscriptom\w*[\s-]+sequenc\w*\b|\bwhole[\s-]+transcriptom\w*\b", re.I)
AUDIT_NON_RNA = re.compile(r"\b(?:ChIP[\s-]?Seq|ATAC[\s-]?seq|Bisulfite[\s-]?Seq|WGS|WES|Hi[\s-]?C|MeDIP[\s-]?Seq|"
                          r"MBD[\s-]?Seq|DNase[\s-]?Hypersensitivity|MNase[\s-]?Seq|ChIA[\s-]?PET|FAIRE[\s-]?seq)\b", re.I)
AUDIT_SPECIAL = re.compile(r"\b(?:small[\s-]?RNA|miRNA|microRNA|ribosome[\s-]+profil\w*|ribosome[\s-]+footprint\w*|Ribo[\s-]?seq|"
                           r"ribosomal[\s-]+footprints?|ribosome[\s-]+protected|TCP[\s-]?seq|"
                           r"nascent\s+RNA|4sU[\s-]?(?:label\w*|nascent)?|EU[\s-]?label\w*|CAGE[\s-]?seq|cap\s+analysis\s+gene\s+expression|"
                           r"3['′’]?\s*(?:end[\s-]?tag|tag[\s-]?seq|gene[\s-]+expression)|5['′’]?\s*(?:end[\s-]?tag|tag[\s-]?seq)|SAGE[\s-]?seq|"
                           r"amplicon(?:[\s-]?seq)?|targeted[\s-]+(?:RNA|transcript|gene|capture|panel)|gene[\s-]+panel|custom[\s-]+panel|"
                           r"hybrid[\s-]+capture|RACE[\s-]?seq|RT[\s-]?PCR|VDJ|V[\s-]?D[\s-]?J|TCR|BCR|CAR[\s-]?T|ADT|HTO|"
                           r"antibody[\s-]+derived[\s-]+tag|CITE[\s-]?seq|HLA[\s-]+typing|RIP[\s-]?seq|CLIP[\s-]?seq|eCLIP|"
                           r"affinity[\s-]+capture|proximity[\s-]+label\w*|protein[\s-]+binding|antibody[\s-]+capture|RBP[\s-]+binding|"
                           r"circRNA|circular\s+RNA|TRAP.{0,260}(?:polysom\w*|ribosom\w*|RPL18|anti[\s-]?FLAG|affinit\w*|immunoprecip\w*)|"
                           r"(?:polysom\w*|ribosom\w*|RPL18|anti[\s-]?FLAG|affinit\w*|immunoprecip\w*).{0,260}TRAP|"
                           r"chemical[\s-]+label\w*|structure[\s-]+specific|enzymatic[\s-]+selection|"
                           r"synthetic[\s-]+RNA|reporter[\s-]+RNA|ChIP[\s-]?seq|ATAC[\s-]?seq|WGS|WES|whole[\s-]+(?:genome|exome)[\s-]+sequenc\w*|"
                           r"Hi[\s-]?C|Bisulfite[\s-]?Seq|MeDIP[\s-]?Seq|MBD[\s-]?Seq|DNase[\s-]+(?:hypersensitivity|seq)|MNase[\s-]?Seq|ChIA[\s-]?PET|FAIRE[\s-]?seq)\b", re.I)
AUDIT_SPECIAL_BRANCHES = {
    "SMALL_RNA": re.compile(r"\b(?:small[\s-]?RNA|miRNA|microRNA)\b", re.I),
    "RIBOSOME": re.compile(r"\b(?:ribosome[\s-]+(?:profil\w*|footprint\w*|protected)|ribosomal[\s-]+footprints?|"
                            r"Ribo[\s-]?seq|TCP[\s-]?seq)\b", re.I),
    "TRAP_AFFINITY": re.compile(r"TRAP.{0,260}(?:polysom\w*|ribosom\w*|RPL18|anti[\s-]?FLAG|affinit\w*|immunoprecip\w*)|"
                                 r"(?:polysom\w*|ribosom\w*|RPL18|anti[\s-]?FLAG|affinit\w*|immunoprecip\w*).{0,260}TRAP|"
                                 r"\btranslating[\s-]+ribosome[\s-]+affinity[\s-]+purification\b", re.I),
    "NASCENT": re.compile(r"\b(?:nascent\s+RNA|4sU[\s-]?(?:label\w*|nascent)?|EU[\s-]?label\w*)\b", re.I),
    "END_TAG": re.compile(r"\b(?:CAGE[\s-]?seq|cap\s+analysis\s+gene\s+expression|SAGE[\s-]?seq|"
                           r"3['′’]?\s*(?:end[\s-]?tag|tag[\s-]?seq)|5['′’]?\s*(?:end[\s-]?tag|tag[\s-]?seq))\b", re.I),
    "TARGETED": re.compile(r"\b(?:amplicon(?:[\s-]?seq)?|targeted[\s-]+(?:RNA|transcript|gene|capture|panel)|"
                           r"gene[\s-]+panel|custom[\s-]+panel|hybrid[\s-]+capture|RACE[\s-]?seq|RT[\s-]?PCR)\b", re.I),
    "RECEPTOR_TAG": re.compile(r"\b(?:VDJ|V[\s-]?D[\s-]?J|TCR|BCR|CAR[\s-]?T|ADT|HTO|CITE[\s-]?seq|HLA[\s-]+typing)\b", re.I),
    "AFFINITY": re.compile(r"\b(?:RIP[\s-]?seq|CLIP[\s-]?seq|eCLIP|ChIP[\s-]?seq|affinity[\s-]+capture|proximity[\s-]+label\w*|"
                           r"protein[\s-]+binding|antibody[\s-]+capture|RBP[\s-]+binding)\b", re.I),
    "CIRCULAR": re.compile(r"\b(?:circRNA|circular\s+RNA|RNase\s+R)\b", re.I),
    "CHEMICAL_SPECIAL": re.compile(r"\b(?:chemical[\s-]+label\w*|structure[\s-]+specific|enzymatic[\s-]+selection|"
                                   r"synthetic[\s-]+RNA|reporter[\s-]+RNA)\b", re.I),
    "NON_RNA_ASSAY": re.compile(r"\b(?:ATAC[\s-]?seq|WGS|WES|whole[\s-]+(?:genome|exome)[\s-]+sequenc\w*|"
                                  r"Hi[\s-]?C|Bisulfite[\s-]?Seq|MeDIP[\s-]?Seq|MBD[\s-]?Seq|"
                                  r"DNase[\s-]+(?:hypersensitivity|seq)|MNase[\s-]?Seq|ChIA[\s-]?PET|FAIRE[\s-]?seq)\b", re.I),
}
AUDIT_BROAD_BRANCH = re.compile(r"\b(?:total\s+RNA|mRNA|poly[\s-]?A|poly[\s-]?T|whole[\s-]+transcriptom\w*|RNA[\s-]?seq)\b", re.I)
AUDIT_MRNA_SELECTION = re.compile(r"\bmRNA[\s-]+(?:selection|enrich\w*)\b", re.I)
AUDIT_MRNA_LIBRARY_PREP = re.compile(r"\bTruSeq(?:®)?\s+Stranded\s+mRNA(?:\s+\w+){0,2}\s+(?:sample\s+)?prep(?:aration)?(?:\s+kit)?\b|"
                                    r"\bmRNA(?:\s+\w+){0,2}\s+(?:sample\s+)?prep(?:aration)?(?:\s+kit)?\b", re.I)
AUDIT_CIRCULAR_WETLAB = re.compile(r"\b(?:circRNA|circular\s+RNA)\b.{0,35}\b(?:library|libraries|sequenc\w*|enrich\w*|capture\w*|"
                                   r"isolat\w*|purif\w*|deplet\w*|amplif\w*)\b|"
                                   r"\b(?:library|libraries|sequenc\w*|enrich\w*|capture\w*|isolat\w*|purif\w*|deplet\w*|amplif\w*|RNase\s+R)\b"
                                   r".{0,35}\b(?:circRNA|circular\s+RNA)\b|\bRNase\s+R\b.{0,40}\b(?:circRNA|circular\s+RNA)\b", re.I)
AUDIT_BRANCH_START = re.compile(r"\b(?:small[\s-]?RNA|miRNA|microRNA|Ribo[\s-]?seq|ribosome[\s-]+(?:profil\w*|footprint\w*)|"
                                r"ribosomal[\s-]+footprints?|TCP[\s-]?seq|TRAP|nascent\s+RNA|CAGE[\s-]?seq|"
                                r"circRNA|circular\s+RNA|total\s+RNA|whole[\s-]+transcriptom\w*|"
                                r"poly[\s-]?[AT]|mRNA|RNA[\s-]?seq|long[\s-]+read\w*|short[\s-]+read\w*)\b", re.I)
AUDIT_HISTORICAL = re.compile(
    r"\b(?:previous|prior|earlier|historical)\s+(?:data|samples?|specimens?|stud(?:y|ies)|experiments?|results?|work|cohorts?|libraries?)\b|"
    r"\b(?:data|samples?|specimens?|stud(?:y|ies)|experiments?|results?|work|cohorts?)\b.{0,50}\b(?:previous|prior|earlier|historical)\b|"
    r"\b(?:previously|formerly)\s+(?:performed|conducted|collected|sequenced|generated|used|observed|measured)\b", re.I)
AUDIT_CONTROLLED_FIELDS = {"Sample_library_strategy", "Sample_library_source", "Sample_library_selection",
                           "Sample_molecule_ch1", "library_strategy", "library_source", "library_selection", "library_layout"}
AUDIT_FILENAME_ONLY = re.compile(r"^\s*(?:[\w./\\-]+\.(?:csv|tsv|txt|xls[x]?|fastq|fq|bam|sra|gz|pdf))\s*$", re.I)
AUDIT_CULTURE = re.compile(r"\b(?:cultured\s+cells?|cell\s+cultures?|cell\s+lines?)\b|"
                           r"\bcells?\b.{0,100}\bmainten\w*\b.{0,80}\b(?:media|medium|culture)\b|"
                           r"\bcells?\b.{0,100}\b(?:grown|cultivated)\b.{0,80}\b(?:media|medium|culture)\b", re.I)
AUDIT_CELL_HARVEST = re.compile(r"\bcells?\b.{0,140}\b(?:harvest\w*|collect\w*|scrap\w*|pool\w*)\b.{0,140}"
                               r"\b(?:together|pooled|pool|lysis|extraction|buffer)\b|"
                               r"\b(?:harvest\w*|collect\w*|scrap\w*|pool\w*)\b.{0,120}\b"
                               r"(?:cells?|cell\s+population|culture).{0,100}\b(?:together|pooled|lysis|extraction|buffer)\b", re.I)
AUDIT_SORTED_CELL_BATCH_EXTRACTION = re.compile(
    r"\bcells?\b.{0,100}\b(?:sorted|isolated|collected)\b.{0,140}\b(?:total\s+)?RNA\b"
    r".{0,80}\b(?:extract\w*|isolat\w*|purif\w*)\b.{0,60}\bfrom\s+"
    r"(?:[2-9]|[1-9]\d+|[1-9]\d{0,2}(?:,\d{3})+)\s+cells?\b|"
    r"\b(?:total\s+)?RNA\b.{0,80}\b(?:extract\w*|isolat\w*|purif\w*)\b.{0,60}\bfrom\s+"
    r"(?:[2-9]|[1-9]\d+|[1-9]\d{0,2}(?:,\d{3})+)\s+cells?\b.{0,100}\b(?:sorted|isolated)\b", re.I)
AUDIT_SRA_FIELD_MAP = {
    "TITLE": "experiment_title", "DESIGN/DESIGN_DESCRIPTION": "description",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_NAME": "library_name",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_STRATEGY": "library_strategy",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SOURCE": "library_source",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SELECTION": "library_selection",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_LAYOUT": "library_layout",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_CONSTRUCTION_PROTOCOL": "library_construction_protocol",
}
AUDIT_SHORT_MODEL = re.compile(r"\b(?:Illumina\s+(?:Genome\s+Analyzer(?:\s+IIx?)?|HiScanSQ|HiSeq\s+\w+|MiSeq|MiniSeq|NextSeq\s+\w+|NovaSeq\s+\w+|iSeq\s+100)|"
                               r"BGISEQ[\s-]?500|DNBSEQ[\s-]?\w+|MGISEQ[\s-]?\w+|Ion\s+Torrent\s+(?:PGM|Proton|S5(?:\s+XL)?|Genexus))\b", re.I)
AUDIT_LONG_MODEL = re.compile(r"\b(?:Oxford\s+Nanopore|ONT\s+(?:MinION|GridION|PromethION)|MinION|GridION|PromethION|PacBio|Pacific\s+Biosciences|Sequel(?:\s+II)?|SMRT)\b", re.I)
AUDIT_ARRAY_MODEL = re.compile(r"\b(?:Affymetrix|GeneChip|microarray|Illumina\s+BeadChip|Infinium\s+(?:Human)?\s*Methylation|Agilent\s+SurePrint\s+G3)\b", re.I)
AUDIT_SHORT_TEXT = re.compile(r"\b(?:short[\s-]+read(?:s| sequencing)?|\d{1,3}\s*(?:bp|base)[\s-]+(?:single|paired)|PE\s*\d{2,3}|SE\s*\d{2,3})\b", re.I)
AUDIT_LONG_TEXT = re.compile(r"\b(?:long[\s-]+read(?:s| sequencing)?|ultra[\s-]+long|single[\s-]+molecule\s+long)\b", re.I)


def audit_model_identity(value: str) -> str:
    value = re.sub(r"^\s*Illumina\s+", "", str(value), flags=re.I)
    return re.sub(r"\s+", " ", value).strip().casefold()


def sha(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def tsv(path: pathlib.Path) -> list[dict[str, str]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def reference_evidence_path(ref: pathlib.Path) -> pathlib.Path:
    plain = ref / "evidence_clauses.tsv"
    compressed = ref / "evidence_clauses.tsv.gz"
    require(plain.is_file() != compressed.is_file(),
            "Reference must contain exactly one evidence_clauses.tsv representation")
    return compressed if compressed.is_file() else plain


def verify_reference_package(ref: pathlib.Path) -> dict:
    """Check the exact package manifest and the transparent evidence compression."""
    manifest = ref / "manifest.sha256"
    require(manifest.is_file(), "Reference checksum manifest is missing")
    expected_files: dict[str, str] = {}
    for line in manifest.read_text(encoding="ascii").splitlines():
        parts = line.split("  ", 1)
        require(len(parts) == 2 and re.fullmatch(r"[0-9a-f]{64}", parts[0]) is not None,
                "Malformed Reference checksum manifest")
        name = parts[1]
        require(pathlib.PurePosixPath(name).name == name and name != "manifest.sha256",
                "Reference checksum manifest contains an unsafe path")
        require(name not in expected_files, f"Duplicate path in Reference checksum manifest: {name}")
        expected_files[name] = parts[0]
    actual_files = {path.name for path in ref.iterdir() if path.is_file() and path.name != "manifest.sha256"}
    require(actual_files == set(expected_files), "Reference files do not exactly match manifest membership")
    for name, expected_sha in expected_files.items():
        require(sha(ref / name) == expected_sha, f"Reference checksum mismatch: {name}")

    build_summary = json.loads((ref / "build_summary.json").read_text(encoding="utf-8"))
    evidence_path = reference_evidence_path(ref)
    evidence_hash = hashlib.sha256()
    opener = gzip.open if evidence_path.suffix == ".gz" else open
    with opener(evidence_path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            evidence_hash.update(block)
    expected_evidence_sha = build_summary["output_sha256"]["evidence_clauses.tsv"]
    require(evidence_hash.hexdigest() == expected_evidence_sha,
            "Packaged evidence bytes do not match the deterministic builder output")
    if "sra_experiment_facts.tsv" in build_summary.get("output_sha256", {}):
        sra_path = ref / "sra_experiment_facts.tsv.gz"
        require(sra_path.is_file(), "Packaged exact SRA fact table is missing")
        sra_hash = hashlib.sha256()
        with gzip.open(sra_path, "rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                sra_hash.update(block)
        require(sra_hash.hexdigest() == build_summary["output_sha256"]["sra_experiment_facts.tsv"],
                "Packaged SRA facts differ from deterministic builder output")
    return {"reference_manifest_sha256": sha(manifest), "reference_evidence_file": evidence_path.name,
            "reference_evidence_uncompressed_sha256": evidence_hash.hexdigest()}


def write_tsv(path: pathlib.Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def parse_family_soft(path: pathlib.Path, expected_gse: str, source_sha: str) -> dict:
    """Independent parser for Series roster, Sample entities, fields and SRX edges."""
    series: list[dict] = []
    samples: dict[str, dict] = {}
    relations: list[dict] = []
    entity_type = ""
    entity_accession = ""
    with gzip.open(path, "rt", encoding="utf-8", errors="replace", newline="") as f:
        for line_number, raw in enumerate(f, 1):
            line = raw.rstrip("\r\n")
            if line.startswith("!Sample_table_begin") or line.startswith("!Platform_table_begin"):
                break
            if line.startswith("^SERIES = "):
                entity_type = "SERIES"
                entity_accession = line.partition("=")[2].strip()
                require(entity_accession.upper() == expected_gse.upper(), f"GEO Series accession mismatch in {path}")
                continue
            if line.startswith("^SAMPLE = "):
                entity_type = "SAMPLE"
                entity_accession = line.partition("=")[2].strip().upper()
                samples.setdefault(entity_accession, {"fields": [], "entity_line": line_number})
                continue
            if line.startswith("^PLATFORM = "):
                entity_type = "PLATFORM"
                entity_accession = ""
                continue
            if not line.startswith("!") or " = " not in line:
                continue
            name, value = line[1:].split(" = ", 1)
            if entity_type == "SERIES" and name in SERIES_FIELDS:
                occurrence = 1 + sum(r["field"] == name for r in series)
                series.append({"field": name, "value": value, "line": line_number, "source_sha256": source_sha,
                               "occurrence": occurrence, "entity_type": "SERIES", "entity_accession": expected_gse})
            elif entity_type == "SAMPLE" and name in SAMPLE_FIELDS:
                occurrence = 1 + sum(r["field"] == name for r in samples[entity_accession]["fields"])
                record = {"field": name, "value": value, "line": line_number, "source_sha256": source_sha, "gsm": entity_accession,
                          "occurrence": occurrence, "entity_type": "SAMPLE", "entity_accession": entity_accession}
                samples[entity_accession]["fields"].append(record)
                if name == "Sample_relation":
                    prefix = re.match(r"^\s*(?:SRA|ENA)\s*:\s*(.*)$", value, re.I)
                    if prefix:
                        for match in ARCHIVE_ANY.finditer(prefix.group(1)):
                            relations.append({"gse": expected_gse, "gsm": entity_accession,
                                              "accession": match.group(1).upper(), "field": name,
                                              "line": line_number, "occurrence": occurrence, "value": value,
                                              "evidence_id": hashlib.sha256("\0".join((
                                                  source_sha, "SAMPLE", entity_accession, name, str(occurrence), str(line_number)
                                              )).encode("utf-8")).hexdigest()})
    declared: list[str] = []
    for row in series:
        if row["field"] == "Series_sample_id":
            declared.extend(x.upper() for x in GSM.findall(row["value"]))
    parsed = sorted(x for x in samples if re.fullmatch(r"GSM\d+", x))
    return {"series": series, "samples": samples, "declared": declared, "parsed": parsed,
            "relations": relations, "declared_unique": set(declared), "parsed_unique": set(parsed)}


def request_accessions(manifest_row: dict[str, str]) -> list[str]:
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(manifest_row["request_url"]).query)
    text = query.get("term", query.get("query", [""]))[0]
    if manifest_row["source_system"] == "NCBI_SRA_ESEARCH":
        return sorted({m.group(1).upper() for m in re.finditer(r"\b((?:SRX|ERX|DRX)\d+)\[Accession\]", text, re.I)})
    return sorted({m.upper() for m in re.findall(r'experiment_accession="((?:SRX|ERX|DRX)\d+)"', text, re.I)})


def verify_raw_sources(args, cohort: list[dict[str, str]], ref: pathlib.Path) -> tuple[dict, dict, dict, dict]:
    source_manifest = {r["gse_accession"]: r for r in tsv(args.geo_source_root / "source_manifest.tsv")}
    require(len(source_manifest) == 1000, "Current GEO Family SOFT manifest must contain 1,000 rows")
    current = {}
    relation_rows = []
    roster_expected = {}
    raw_hashes = {}
    for cohort_row in cohort:
        gse = cohort_row["gse_accession"]
        manifest = source_manifest[gse]
        require(manifest["status"] == "OK", f"Current GEO source unavailable for {gse}")
        raw_path = args.geo_source_root / manifest["raw_path"]
        require(raw_path.is_file() and sha(raw_path) == manifest["source_sha256"], f"Current GEO source hash mismatch: {gse}")
        parsed = parse_family_soft(raw_path, gse, manifest["source_sha256"])
        current[gse] = parsed
        raw_hashes[manifest["raw_path"]] = manifest["source_sha256"]
        require(parsed["declared_unique"] == parsed["parsed_unique"], f"Current GEO roster mismatch for {gse}")
        require(parsed["declared_unique"], f"Unexpected empty current GEO roster for {gse}")
        for gsm in sorted(parsed["declared_unique"] | parsed["parsed_unique"]):
            sample_entity = parsed["samples"].get(gsm, {})
            sample_lines = [str(x["line"]) for x in sample_entity.get("fields", []) if x["field"] == "Sample_geo_accession"]
            declared_lines = [str(x["line"]) for x in parsed["series"] if x["field"] == "Series_sample_id" and gsm in {x.upper() for x in GSM.findall(x["value"])}]
            roster_expected[(gse, gsm)] = {"declared": len(declared_lines), "parsed": len(sample_lines),
                                           "declared_lines": ";".join(declared_lines), "parsed_lines": ";".join(sample_lines),
                                           "hash": manifest["source_sha256"], "raw_path": manifest["raw_path"]}
        relation_rows.extend(parsed["relations"])

    roster_actual = {(r["gse_accession"], r["gsm_accession"]): r for r in tsv(ref / "roster_evidence.tsv")}
    require(set(roster_actual) == set(roster_expected), "Roster evidence identities differ from raw GEO Series and Sample records")
    for key, expected in roster_expected.items():
        row = roster_actual[key]
        require(row["membership_state"] == "DECLARED_AND_PARSED", f"Unexpected non-exact membership for {key}")
        require(int(row["declared_occurrence_count"]) == expected["declared"], f"Declared GSM count differs for {key}")
        require(int(row["parsed_sample_entity_count"]) == expected["parsed"], f"Parsed GSM count differs for {key}")
        require(row["series_sample_id_line_numbers"] == expected["declared_lines"], f"Series roster source lines differ for {key}")
        require(row["sample_geo_accession_line_numbers"] == expected["parsed_lines"], f"Sample source lines differ for {key}")
        require(row["source_sha256"] == expected["hash"] and row["source_path"] == expected["raw_path"], f"Roster source identity differs for {key}")

    actual_rel = tsv(ref / "relationship_evidence.tsv")
    raw_rel_keys = collections.Counter((r["gse"], r["gsm"], r["accession"], str(r["line"]), str(r["occurrence"]), r["value"], r["evidence_id"])
                                       for r in relation_rows)
    actual_rel_keys = collections.Counter((r["gse_accession"], r["gsm_accession"], r["archive_accession"], r["line_number"],
                                           r["field_occurrence"], r["value"], r["evidence_id"]) for r in actual_rel)
    require(raw_rel_keys == actual_rel_keys, "Committed GEO relation observations differ from independently reparsed raw Family SOFT")
    for row in actual_rel:
        manifest = source_manifest[row["gse_accession"]]
        require(row["source_sha256"] == manifest["source_sha256"] and row["source_path"] == manifest["raw_path"],
                f"Qualified GEO relation source identity differs for {(row['gse_accession'], row['gsm_accession'], row['archive_accession'])}")
    require(all(r["relationship_scope"] == "SAMPLE_RELATION_CANDIDATE" for r in actual_rel), "A non-Sample relationship entered the qualified evidence table")
    srx_accessions = {r["archive_accession"] for r in actual_rel}
    require(all(re.fullmatch(r"(?:SRX|ERX|DRX)\d+", x) for x in srx_accessions), "An unsupported run/project relation requires separate adjudication")

    source_observations = {r["accession"]: r for r in tsv(ref / "archive_source_evidence.tsv")}
    require(set(source_observations) == srx_accessions, "Archive source evidence does not exactly cover current GEO SRX relations")
    request_rows = tsv(args.archive_source_root / "request_manifest.tsv")
    req_by_key = {(r["batch_id"], r["source_system"]): r for r in request_rows}
    require(len(req_by_key) == 1884, "Expected 942 exact NCBI and ENA query batches")
    grouped_accessions: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    for acc, row in source_observations.items():
        grouped_accessions[(row["ncbi_batch_id"], "NCBI_SRA_ESEARCH")].append(acc)
        grouped_accessions[(row["ena_batch_id"], "ENA_READ_RUN")].append(acc)
    ena_by_srx: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    run_parent: dict[str, set[str]] = collections.defaultdict(set)
    ncbi_present = ncbi_absent = 0
    no_ena = 0
    checked_responses = 0
    for key, members in sorted(grouped_accessions.items()):
        batch_id, source_system = key
        req = req_by_key[key]
        expected = sorted(members)
        queried = request_accessions(req)
        require(queried == expected and len(expected) <= 40, f"{source_system} query accessions differ in {batch_id}")
        require(req["source_status"] == "QUERY_OK" and req["http_status"] == "200", f"Source query failed in {batch_id}/{source_system}")
        raw_path = args.archive_source_root / req["raw_path"]
        require(raw_path.is_file() and sha(raw_path) == req["response_sha256"], f"Archive raw response hash mismatch: {batch_id}/{source_system}")
        checked_responses += 1
        if source_system == "NCBI_SRA_ESEARCH":
            payload = json.loads(raw_path.read_text(encoding="utf-8"))
            result = payload["esearchresult"]
            uid_count = len(result["idlist"])
            total = int(result["count"])
            counts = collections.defaultdict(list)
            for node in result.get("translationstack", []):
                if not isinstance(node, dict) or str(node.get("field", "")).casefold() != "accession":
                    continue
                found = re.fullmatch(r"\(?\s*((?:SRX|ERX|DRX)\d+)\s*\[Accession\]\s*\)?", str(node.get("term", "")), re.I)
                if found and found.group(1).upper() in expected:
                    counts[found.group(1).upper()].append(int(node["count"]))
            require(total == uid_count == sum(v[0] for v in counts.values() if len(v) == 1), f"NCBI count/UID/term mismatch in {batch_id}")
            for acc in expected:
                row = source_observations[acc]
                values = counts.get(acc, [])
                require(len(values) <= 1, f"Duplicate NCBI exact terms for {acc}")
                n = values[0] if values else 0
                status = "QUERY_OK_EXACT_ACCESSION_PRESENT" if n == 1 else "QUERY_OK_EXACT_ACCESSION_ABSENT" if n == 0 else "MULTIPLE_ACCESSION_UIDS"
                require(row["ncbi_status"] == status, f"NCBI status differs from raw response for {acc}")
                require(row["ncbi_response_sha256"] == req["response_sha256"], f"NCBI source hash link differs for {acc}")
                require(int(row["ncbi_result_count"]) == total and int(row["ncbi_uid_count"]) == uid_count, f"NCBI count provenance differs for {acc}")
                ncbi_present += status.endswith("PRESENT")
                ncbi_absent += status.endswith("ABSENT")
        else:
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(req["request_url"]).query)
            require(query.get("result") == ["read_run"], f"Unexpected ENA query result type in {batch_id}")
            requested_fields = query.get("fields", [""])[0].split(",")
            require(requested_fields == ENA_FIELDS, f"ENA field whitelist differs in {batch_id}")
            with raw_path.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f, delimiter="\t")
                require(set(reader.fieldnames or []) == set(ENA_FIELDS) and len(reader.fieldnames or []) == len(ENA_FIELDS),
                        f"ENA raw header differs from frozen field whitelist in {batch_id}")
                batch_rows = []
                for line_no, row in enumerate(reader, 2):
                    experiment = row["experiment_accession"].strip().upper()
                    run = row["run_accession"].strip().upper()
                    require(experiment in expected, f"Unexpected ENA experiment in exact query {batch_id}: {experiment}")
                    require(re.fullmatch(r"(?:SRR|ERR|DRR)\d+", run), f"Malformed ENA run accession in {batch_id}: {run}")
                    normalized = {k: (v or "").strip() for k, v in row.items()}
                    normalized["_line"] = str(line_no)
                    normalized["_raw_path"] = req["raw_path"]
                    normalized["_sha256"] = req["response_sha256"]
                    batch_rows.append(normalized)
                    ena_by_srx[experiment].append(normalized)
                    run_parent[run].add(experiment)
            for acc in expected:
                row = source_observations[acc]
                runs = {r["run_accession"] for r in ena_by_srx[acc]}
                status = "EXACT_EXPERIMENT_RUN_ROWS_PRESENT" if runs else "QUERY_OK_NO_EXACT_RUN_ROWS"
                require(row["ena_status"] == status, f"ENA status differs from raw response for {acc}")
                require(int(row["ena_run_count"]) == len(runs), f"ENA run count differs from raw response for {acc}")
                require(row["ena_response_sha256"] == req["response_sha256"], f"ENA source hash link differs for {acc}")
                no_ena += status == "QUERY_OK_NO_EXACT_RUN_ROWS"
    require(len(srx_accessions) == 37666 and len(actual_rel) == 37678, "GEO relation denominator changed")
    require(len({run for rows in ena_by_srx.values() for run in {x['run_accession'] for x in rows}}) == 46486,
            "ENA distinct run denominator differs from raw responses")
    require(not [run for run, parents in run_parent.items() if len(parents) > 1], "One ENA SRR has multiple SRX parents")
    require(sum(1 for r in source_observations.values() if r["ncbi_status"] == "QUERY_OK_EXACT_ACCESSION_ABSENT") == 3,
            "NCBI exact accession absence count changed")
    require(sum(1 for r in source_observations.values() if r["ena_status"] == "QUERY_OK_NO_EXACT_RUN_ROWS") == 395,
            "ENA no-run result count changed")
    return current, roster_expected, ena_by_srx, {"archive_responses_checked": checked_responses,
        "ncbi_accession_present": ncbi_present, "ncbi_accession_absent": ncbi_absent,
        "ena_no_exact_run_rows": no_ena, "geo_relations": len(actual_rel), "geo_srx": len(srx_accessions),
        "ena_run_rows": sum(len({r['run_accession'] for r in rows}) for rows in ena_by_srx.values()),
        "srr_multiple_srx_parents": 0}


def geo_evidence_id(source_sha: str, entity_type: str, accession: str, field: str, occurrence: int, line: int) -> str:
    value = "\0".join((source_sha, entity_type, accession, field, str(occurrence), str(line)))
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def verify_common_series_scope(ref: pathlib.Path, current: dict, ena_by_srx: dict,
                               sra_facts_by_srx: dict) -> list[dict[str, str]]:
    """Independently validate every common Series assignment against raw members and exact archive facts."""
    path = ref / "common_series_scope.tsv"
    require(path.is_file(), "Packaged common Series scope table is missing")
    scope_rows = tsv(path)
    expected_fields = ["scope_id", "gse_accession", "selection_label", "gsm_accession", "srx_accession", "axis",
        "source_field", "source_line_or_row", "source_occurrence", "source_sha256", "clause_number", "clause_text",
        "scope_basis", "member_anchor_evidence_ids", "relation_evidence_ids", "sra_experiment_anchor_ids",
        "ena_run_anchor_ids", "review_rationale"]
    with path.open(encoding="utf-8") as handle:
        require(handle.readline().rstrip("\r\n").split("\t") == expected_fields,
                "Common Series scope table columns differ from the frozen review record")
    summary = json.loads((ref / "build_summary.json").read_text(encoding="utf-8"))
    require(sha(path) == summary["input_identities"].get("common_series_scope_sha256"),
            "Packaged common Series scope differs from the exact reviewed build input")
    groups: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    for row in scope_rows:
        groups[row["scope_id"]].append(row)
    for scope_id, rows in groups.items():
        first = rows[0]
        gse = first["gse_accession"]
        require(gse in current and first["axis"] in {"observation", "transcriptome", "technology"},
                f"Common Series assignment has an unknown GSE or axis: {scope_id}")
        require(first["source_field"] in {"Series_title", "Series_overall_design"} and
                first["scope_basis"] == "ALL_ROSTER_UNIFORM_ONE_SRX_PER_MEMBER",
                f"Common Series assignment uses an unsupported field or scope basis: {scope_id}")
        invariant = ("gse_accession", "selection_label", "axis", "source_field", "source_line_or_row",
                     "source_occurrence", "source_sha256", "clause_number", "clause_text", "scope_basis")
        require(all(all(row[key] == first[key] for key in invariant) for row in rows),
                f"Common Series rows disagree on clause identity: {scope_id}")
        raw = current[gse]
        require(raw["declared_unique"] == raw["parsed_unique"] and
                {row["gsm_accession"] for row in rows} == raw["declared_unique"] and
                len(rows) == len(raw["declared_unique"]),
                f"Common Series assignment does not exactly cover the current roster: {scope_id}")
        record = next((r for r in raw["series"] if r["field"] == first["source_field"] and
                       str(r["line"]) == first["source_line_or_row"] and
                       str(r["occurrence"]) == first["source_occurrence"] and
                       r["source_sha256"] == first["source_sha256"]), None)
        require(record is not None, f"Common Series source row is absent from independently parsed raw GEO: {scope_id}")
        parts = [p.strip() for p in re.split(r"(?<=[.;!?])\s+|[\r\n]+", record["value"]) if p.strip()]
        clause_number = int(first["clause_number"])
        require(1 <= clause_number <= len(parts) and parts[clause_number - 1] == first["clause_text"],
                f"Common Series clause differs from its exact raw occurrence: {scope_id}")
        require(not re.search(r"\b(?:GSM|SRX)\d+\b", first["clause_text"], re.I),
                f"Common Series clause is not common text: {scope_id}")
        for row in rows:
            gsm, srx = row["gsm_accession"], row["srx_accession"]
            sample = raw["samples"].get(gsm, {"fields": []})
            edges = [r for r in raw["relations"] if r["gse"] == gse and r["gsm"] == gsm and
                     r["accession"].upper() == srx.upper()]
            all_member_srx = {r["accession"].upper() for r in raw["relations"] if r["gse"] == gse and r["gsm"] == gsm and
                              re.fullmatch(r"(?:SRX|ERX|DRX)\d+", r["accession"], re.I)}
            require(len(all_member_srx) == 1 and all_member_srx == {srx.upper()} and edges,
                    f"Common Series member has no unique exact GEO→SRX edge: {scope_id}/{gsm}")
            edge_ids = {r["evidence_id"] for r in edges}
            require({v for v in row["relation_evidence_ids"].split(";") if v} == edge_ids,
                    f"Common Series relation evidence does not exactly match raw GEO: {scope_id}/{gsm}")
            member_ids = set()
            member_fields = set()
            for item in sample["fields"]:
                eid = geo_evidence_id(item["source_sha256"], "SAMPLE", gsm, item["field"], item["occurrence"], item["line"])
                if eid in {v for v in row["member_anchor_evidence_ids"].split(";") if v}:
                    member_ids.add(eid)
                    member_fields.add(item["field"])
            supplied_member_ids = {v for v in row["member_anchor_evidence_ids"].split(";") if v}
            require(member_ids == supplied_member_ids and
                    {"Sample_source_name_ch1", "Sample_extract_protocol_ch1", "Sample_library_strategy"} <= member_fields,
                    f"Common Series member anchors do not resolve to direct current GSM facts: {scope_id}/{gsm}")
            facts = sra_facts_by_srx.get(srx.upper(), [])
            expected_sra_ids = {f"SRA:{fact['response_sha256']}:{srx.upper()}:{fact['source_row_number']}" for fact in facts}
            supplied_sra_ids = {v for v in row["sra_experiment_anchor_ids"].split(";") if v}
            require(expected_sra_ids and supplied_sra_ids == expected_sra_ids,
                    f"Common Series scope does not cite the exact SRA EXPERIMENT facts: {scope_id}/{gsm}")
            runs = ena_by_srx.get(srx.upper(), [])
            expected_ena_ids = {f"ENA:{run['_sha256']}:{run['_line']}:{run['run_accession']}" for run in runs}
            supplied_ena_ids = {v for v in row["ena_run_anchor_ids"].split(";") if v}
            require(expected_ena_ids and supplied_ena_ids == expected_ena_ids,
                    f"Common Series scope does not cite exact ENA run rows: {scope_id}/{gsm}")
            require(row["review_rationale"].strip(), f"Common Series scope lacks a review rationale: {scope_id}/{gsm}")
    return scope_rows


SRA_ALLOWED_FACTS = {
    "EXPERIMENT/@accession", "TITLE", "DESIGN/DESIGN_DESCRIPTION",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_NAME", "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_STRATEGY",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SOURCE", "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SELECTION",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_LAYOUT",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_CONSTRUCTION_PROTOCOL",
}
SRA_FACT_COLUMN_MAP = {
    "TITLE": "experiment_title", "DESIGN/DESIGN_DESCRIPTION": "description",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_NAME": "library_name",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_STRATEGY": "library_strategy",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SOURCE": "library_source",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_SELECTION": "library_selection",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_LAYOUT": "library_layout",
    "DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_CONSTRUCTION_PROTOCOL": "library_construction_protocol",
}


def exact_experiment_facts_independent(experiment: ET.Element) -> list[tuple[str, str]]:
    """Extract only Issue 29 amendment 02's whitelisted exact EXPERIMENT facts."""
    facts = [("EXPERIMENT/@accession", experiment.get("accession", ""))]
    facts.extend(("TITLE", "".join(node.itertext()).strip()) for node in experiment.findall("TITLE"))
    design = experiment.find("DESIGN")
    if design is not None:
        facts.extend(("DESIGN/DESIGN_DESCRIPTION", "".join(node.itertext()).strip())
                     for node in design.findall("DESIGN_DESCRIPTION"))
    descriptor = design.find("LIBRARY_DESCRIPTOR") if design is not None else None
    if descriptor is not None:
        for name in ("LIBRARY_NAME", "LIBRARY_STRATEGY", "LIBRARY_SOURCE", "LIBRARY_SELECTION",
                     "LIBRARY_CONSTRUCTION_PROTOCOL"):
            facts.extend((f"DESIGN/LIBRARY_DESCRIPTOR/{name}", "".join(node.itertext()).strip())
                         for node in descriptor.findall(name))
        for layout in descriptor.findall("LIBRARY_LAYOUT"):
            facts.append(("DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_LAYOUT", ";".join(child.tag for child in list(layout))))
    platform = experiment.find("PLATFORM")
    if platform is not None and list(platform):
        instrument = list(platform)[0]
        instrument_path = f"PLATFORM/{instrument.tag}/INSTRUMENT_MODEL"
        facts.append((instrument_path, ""))
        models = instrument.findall("INSTRUMENT_MODEL")
        if models:
            facts[-1] = (instrument_path, "".join(models[0].itertext()).strip())
    return facts


def verify_sra_sources(ref: pathlib.Path, current: dict, relation_rows: list[dict[str, str]],
                       official_root: pathlib.Path, source_prefix: str) -> tuple[dict, dict]:
    """Independently verify every exact SRX response, extracted fact and GEO scope."""
    prefix_path = pathlib.PurePosixPath(source_prefix)
    require(not prefix_path.is_absolute() and ".." not in prefix_path.parts, "Unsafe SRA source prefix")
    sra_root = official_root.joinpath(*prefix_path.parts)
    journal_path = sra_root / "request_journal.jsonl"
    require(journal_path.is_file(), "SRA request journal is missing")

    raw_relations = []
    for gse, parsed in current.items():
        raw_relations.extend(r for r in parsed["relations"] if re.fullmatch(r"SRX\d+", r["accession"], re.I))
    raw_srx = {r["accession"] for r in raw_relations}
    relation_by_srx: dict[str, list[dict]] = collections.defaultdict(list)
    for row in relation_rows:
        if re.fullmatch(r"SRX\d+", row["archive_accession"], re.I):
            relation_by_srx[row["archive_accession"]].append(row)
    require(set(relation_by_srx) == raw_srx and len(raw_relations) == sum(map(len, relation_by_srx.values())),
            "Exact SRX query set differs from independently reparsed current GEO Sample_relation rows")

    requests = [json.loads(line) for line in journal_path.open(encoding="utf-8") if line.strip()]
    require(requests, "SRA request journal is empty")
    path_rows: dict[str, dict] = {}
    exact_packages: dict[tuple[str, str, str], list[tuple[str, str]]] = {}
    exact_esearch: dict[str, list[dict]] = collections.defaultdict(list)
    exact_efetch: dict[str, list[dict]] = collections.defaultdict(list)
    request_by_accession: dict[str, list[dict]] = collections.defaultdict(list)
    not_public_by_path: dict[str, bool] = {}
    for request in requests:
        require(request.get("request_kind") in {"efetch", "esearch"}, "Unexpected SRA request kind")
        params = request.get("request_parameters", {})
        # The acquisition journal is serialized with sort_keys=True, so JSON
        # object order does not preserve the order used by urllib to encode the
        # POST form body. Reconstruct the only two frozen request schemas in
        # their acquisition order before checking the recorded body digest.
        parameter_order = {
            "efetch": ("db", "id", "rettype", "retmode"),
            "esearch": ("db", "term", "retmode"),
        }[request["request_kind"]]
        require(set(params) == set(parameter_order), "Unexpected SRA request parameter set")
        ordered_params = {name: params[name] for name in parameter_order}
        expected_body_hash = hashlib.sha256(urllib.parse.urlencode(ordered_params).encode("ascii")).hexdigest()
        require(request.get("request_body_sha256") == expected_body_hash, "SRA request parameter hash mismatch")
        requested = [str(a).upper() for a in request.get("requested_accessions", [])]
        require(requested and set(requested) <= raw_srx, "SRA request contains an accession outside the exact GEO-linked SRX set")
        for accession in requested:
            request_by_accession[accession].append(request)
        response_path = request.get("response_path", "")
        safe_rel = pathlib.PurePosixPath(response_path)
        require(response_path and not safe_rel.is_absolute() and ".." not in safe_rel.parts,
                "Unsafe SRA response path")
        require(response_path not in path_rows, f"SRA response path was reused and may have overwritten evidence: {response_path}")
        raw_path = sra_root.joinpath(*safe_rel.parts)
        require(raw_path.is_file(), f"SRA raw response is missing: {response_path}")
        with gzip.open(raw_path, "rb") as stream:
            body = stream.read()
        require(hashlib.sha256(body).hexdigest() == request.get("response_sha256"),
                f"SRA raw response digest differs: {response_path}")
        require(len(body) == request.get("response_bytes"), f"SRA response byte count differs: {response_path}")
        path_rows[response_path] = request
        not_public_by_path[response_path] = (request["request_kind"] == "efetch" and any(
            f"SRA Experiment {accession} is not public" in body.decode("utf-8", errors="replace")
            for accession in requested))

        if request["request_kind"] == "esearch":
            require(params.get("db") == "sra" and params.get("retmode") == "json", "Unexpected SRA ESearch parameters")
            require(len(requested) == 1 and params.get("term") == f"{requested[0]}[Accession]",
                    "SRA ESearch was not an exact accession-field query")
            try:
                parsed_json = json.loads(body)
                result = parsed_json.get("esearchresult", {})
                valid_json = True
            except (json.JSONDecodeError, AttributeError, TypeError):
                result = {}
                valid_json = False
            row = {"request": request, "result": result, "valid_json": valid_json}
            exact_esearch[requested[0]].append(row)
            continue

        require(params.get("db") == "sra" and params.get("rettype") == "full" and params.get("retmode") == "xml",
                "SRA EFetch requested fields outside the frozen full EXPERIMENT XML path")
        requested_id = params.get("id", "").upper()
        if all(re.fullmatch(r"SRX\d+", token) for token in requested_id.split(",")):
            require(set(requested_id.split(",")) == set(requested), "Batched/direct EFetch accession set differs from request identity")
        elif request.get("request_id", "").startswith("efetch_uid_"):
            require(len(requested) == 1 and requested[0] in request.get("request_id", ""),
                    "UID EFetch is not bound to one exact requested SRX")
            matches = [x for x in exact_esearch.get(requested[0], [])
                       if x["result"].get("count") == "1" and len(x["result"].get("idlist", [])) == 1]
            require(matches and params.get("id") == matches[-1]["result"]["idlist"][0],
                    "UID EFetch is not bound to the exact accession-field ESearch result")
            translation = re.sub(r"\s+", " ", matches[-1]["result"].get("querytranslation", "")).strip()
            require(requested[0].casefold() in translation.casefold() and "accession" in translation.casefold(),
                    "SRA ESearch query translation does not prove exact accession scope")
        else:
            require(len(requested) == 1 and requested_id == requested[0], "SRA EFetch identity is not exact")
        try:
            root = ET.fromstring(body)
        except ET.ParseError:
            for accession in requested:
                exact_efetch[accession].append({"request": request, "not_public": False, "package_present": False})
            continue
        experiments = root.findall(".//EXPERIMENT")
        response_accessions = [node.get("accession", "").upper() for node in experiments if node.get("accession")]
        require(len(response_accessions) == len(experiments), "SRA XML contains an EXPERIMENT without an accession")
        require(set(response_accessions) <= set(requested) and len(response_accessions) == len(set(response_accessions)),
                "SRA response contains an unexpected or duplicate EXPERIMENT package")
        for accession in requested:
            exact_efetch[accession].append({"request": request, "not_public":
                f"SRA Experiment {accession} is not public" in body.decode("utf-8", errors="replace"),
                "package_present": accession in response_accessions})
        for experiment, accession in zip(experiments, response_accessions):
            exact_packages[(accession, request["response_sha256"], response_path)] = exact_experiment_facts_independent(experiment)

    require(path_rows, "No SRA response files were checked")
    fact_path = ref / "sra_experiment_facts.tsv.gz"
    require(fact_path.is_file(), "Packaged exact SRA experiment fact table is missing")
    summary = json.loads((ref / "build_summary.json").read_text(encoding="utf-8"))
    fact_hash = hashlib.sha256()
    with gzip.open(fact_path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            fact_hash.update(block)
    require(fact_hash.hexdigest() == summary["output_sha256"]["sra_experiment_facts.tsv"],
            "Compressed SRA fact table differs from deterministic builder output")
    facts = tsv(fact_path)
    facts_by_srx: dict[str, list[dict]] = collections.defaultdict(list)
    for expected_line, fact in enumerate(facts, 2):
        require(fact["field_path"] in SRA_ALLOWED_FACTS or fact["field_path"].endswith("/INSTRUMENT_MODEL"),
                "Packaged SRA fact exceeds the frozen exact EXPERIMENT whitelist")
        require(fact["source_row_number"] == str(expected_line), "SRA fact row number is not exact")
        accession = fact["srx_accession"].upper()
        require(accession in raw_srx, "SRA fact is outside the exact GEO-linked SRX set")
        package = exact_packages.get((accession, fact["response_sha256"], fact["response_path"]))
        require(package is not None, f"SRA fact response does not contain exact EXPERIMENT {accession}")
        require((fact["field_path"], fact["value"]) in package,
                f"SRA extracted value differs from exact raw XML for {accession}/{fact['field_path']}")
        facts_by_srx[accession].append(fact)
    for accession, accession_facts in facts_by_srx.items():
        source_rows = {(r["field_path"], r["value"]) for r in accession_facts}
        expected_rows = set(exact_packages[(accession, accession_facts[0]["response_sha256"],
                                            accession_facts[0]["response_path"])])
        require(source_rows == expected_rows, f"SRA fact table is incomplete for exact EXPERIMENT {accession}")
        require([r["value"] for r in accession_facts if r["field_path"] == "EXPERIMENT/@accession"] == [accession],
                f"SRA fact table does not repeat exact accession {accession}")

    status_rows = tsv(ref / "sra_experiment_source_evidence.tsv")
    status_by_srx = {row["srx_accession"]: row for row in status_rows}
    require(len(status_rows) == len(status_by_srx) and set(status_by_srx) == raw_srx,
            "SRA source-status table does not exactly cover current GEO-linked SRX")
    state_counts = collections.Counter()
    for accession in sorted(raw_srx):
        row = status_by_srx[accession]
        related = relation_by_srx[accession]
        ids = sorted({r["evidence_id"] for r in related})
        require(int(row["relation_observation_count"]) == len(related), f"SRA relation observation count differs for {accession}")
        require(int(row["gse_accession_count"]) == len({r["gse_accession"] for r in related}), f"SRA GSE parent count differs for {accession}")
        require(int(row["gsm_accession_count"]) == len({r["gsm_accession"] for r in related}), f"SRA GSM parent count differs for {accession}")
        require((row["relation_evidence_ids"].split(";") if row["relation_evidence_ids"] else []) == ids,
                f"SRA status relation-evidence linkage differs for {accession}")

        accession_requests = request_by_accession[accession]
        esearch_rows = [r for r in accession_requests if r["request_kind"] == "esearch" and
                        r.get("request_parameters", {}).get("term") == f"{accession}[Accession]"]
        esearch_state = "NOT_QUERIED"
        esearch_sha = "NO_RESPONSE_CAPTURED"
        esearch_path = "NO_RESPONSE_FILE"
        valid_esearch_rows = [x for x in exact_esearch[accession] if x["valid_json"]]
        if valid_esearch_rows:
            selected_esearch = valid_esearch_rows[-1]
            last = selected_esearch["request"]
            result = selected_esearch["result"]
            count = result.get("count")
            esearch_state = "EXACT_ACCESSION_PRESENT" if count == "1" else "EXACT_ACCESSION_ABSENT" if count == "0" else "ESEARCH_UNRESOLVED"
            esearch_sha = last["response_sha256"]
            esearch_path = last["response_path"]

        exact_response = None
        not_public = False
        for request in reversed([r for r in accession_requests if r["request_kind"] == "efetch"]):
            params = request.get("request_parameters", {})
            if params.get("id", "").upper() != accession and not request.get("request_id", "").startswith(f"efetch_uid_{accession}"):
                continue
            exact_response = request
            if not_public_by_path.get(request["response_path"], False):
                not_public = True
                break

        if facts_by_srx.get(accession):
            state = "EXACT_EXPERIMENT_XML_PRESENT"
            fact = facts_by_srx[accession][0]
            exact_sha, exact_path = fact["response_sha256"], fact["response_path"]
        elif not_public:
            state = "EXACT_EXPERIMENT_NOT_PUBLIC"
            exact_sha, exact_path = exact_response["response_sha256"], exact_response["response_path"]
        elif esearch_state == "EXACT_ACCESSION_ABSENT":
            state = "EXACT_ACCESSION_NOT_FOUND"
            exact_sha = exact_response["response_sha256"] if exact_response else "NO_RESPONSE_CAPTURED"
            exact_path = exact_response["response_path"] if exact_response else "NO_RESPONSE_FILE"
        else:
            state = "EXACT_EXPERIMENT_QUERY_UNRESOLVED"
            exact_sha = exact_response["response_sha256"] if exact_response else "NO_RESPONSE_CAPTURED"
            exact_path = exact_response["response_path"] if exact_response else "NO_RESPONSE_FILE"
        require(row["experiment_xml_state"] == state, f"SRA exact XML state differs from raw request journal for {accession}")
        require(row["exact_esearch_state"] == esearch_state and row["exact_esearch_response_sha256"] == esearch_sha,
                f"SRA exact ESearch observation differs for {accession}")
        require(row["exact_esearch_response_path"] == (f"{source_prefix}/{esearch_path}" if esearch_path != "NO_RESPONSE_FILE" else esearch_path),
                f"SRA exact ESearch response path differs for {accession}")
        require(row["exact_experiment_response_sha256"] == exact_sha,
                f"SRA exact experiment response hash differs for {accession}")
        require(row["exact_experiment_response_path"] == (f"{source_prefix}/{exact_path}" if exact_path != "NO_RESPONSE_FILE" else exact_path),
                f"SRA exact experiment response path differs for {accession}")
        state_counts[state] += 1

    return facts_by_srx, {"sra_responses_checked": len(path_rows), "sra_experiment_facts_checked": len(facts),
                          "exact_geo_linked_srx": len(raw_srx), "sra_xml_states": dict(sorted(state_counts.items()))}


def relation_hashes_by_unit(relation_rows: list[dict[str, str]]) -> dict[tuple[str, str, str], list[str]]:
    out: dict[tuple[str, str, str], list[str]] = collections.defaultdict(list)
    for r in relation_rows:
        out[(r["gse_accession"], r["gsm_accession"], r["archive_accession"])].append(r["evidence_id"])
    return out


def reconstruct_projections(ref: pathlib.Path, current: dict, relation_rows: list[dict[str, str]], ena_by_srx: dict) -> dict:
    units = tsv(ref / "unit_reference.tsv")
    gsm_rows = tsv(ref / "gsm_reference.tsv")
    gse_rows = tsv(ref / "gse_reference.tsv")
    srx_rows = tsv(ref / "srx_reference.tsv")
    sra_source_by_srx = {r["srx_accession"]: r for r in tsv(ref / "sra_experiment_source_evidence.tsv")}
    unit_by_key = {(r["gse_accession"], r["gsm_accession"], r["unit_kind"]): r for r in units}
    require(len(unit_by_key) == len(units) == 39576, "Adjudication unit identities are duplicate or count changed")
    edge_ids = relation_hashes_by_unit(relation_rows)
    expected_units = set(edge_ids)
    relation_by_member: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for gse, gsm, srx in edge_ids:
        relation_by_member[(gse, gsm)].add(srx)
    for gse, record in current.items():
        for gsm in record["declared_unique"]:
            linked = relation_by_member[(gse, gsm)]
            if not linked:
                expected_units.add((gse, gsm, "GSM_ONLY"))
    require(set(unit_by_key) == expected_units, "Unit keys do not equal raw exact relationships plus GSM-only memberships")
    for key, unit in unit_by_key.items():
        gse, gsm, unit_kind = key
        expected_relation_ids = sorted(edge_ids.get(key, []))
        actual_ids = sorted(x for x in unit["relation_evidence_ids"].split(";") if x)
        require(actual_ids == expected_relation_ids, f"Unit relation evidence linkage differs for {key}")
        state_axes = [unit["observation_state"], unit["transcriptome_state"], unit["technology_state"]]
        require(all(x in {"TARGET", "NON_TARGET", "UNRESOLVED"} for x in state_axes), f"Invalid axis state for {key}")
        if unit["identity_state"] == "CONFLICT_MULTIPLE_PARENT_ASSERTIONS":
            expected_state = "UNRESOLVED"
        elif all(x == "TARGET" for x in state_axes):
            expected_state = "TARGET"
        elif "NON_TARGET" in state_axes:
            expected_state = "NON_TARGET"
        else:
            expected_state = "UNRESOLVED"
        require(unit["unit_state"] == expected_state, f"Unit state projection differs for {key}")
        if unit_kind == "GSM_ONLY":
            expected_sra_state = "NOT_QUERIED_NO_GEO_SRX_EDGE"
        elif re.fullmatch(r"SRX\d+", unit_kind, re.I):
            sra_source = sra_source_by_srx.get(unit_kind)
            require(sra_source is not None, f"Missing exact SRA source state for {unit_kind}")
            expected_sra_state = sra_source["experiment_xml_state"]
        else:
            expected_sra_state = "NOT_QUERIED_NON_SRX_ACCESSION"
        require(unit["sra_experiment_xml_state"] == expected_sra_state,
                f"Unit exact SRA source state differs for {key}")
        expected_scope = "NOT_APPLICABLE_GSM_ONLY" if unit_kind == "GSM_ONLY" else (
            "UNRESOLVED" if unit["identity_state"] == "CONFLICT_MULTIPLE_PARENT_ASSERTIONS" or "UNRESOLVED" in state_axes else
            "OUT_OF_SCOPE" if "NON_TARGET" in state_axes else "IN_SCOPE")
        require(unit["technical_scope"] == expected_scope, f"Technical scope projection differs for {key}")
    units_by_member: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    units_by_gse: dict[str, list[dict]] = collections.defaultdict(list)
    for unit in units:
        units_by_member[(unit["gse_accession"], unit["gsm_accession"])].append(unit)
        units_by_gse[unit["gse_accession"]].append(unit)
    gsm_map = {(r["gse_accession"], r["gsm_accession"]): r for r in gsm_rows}
    expected_members = {(gse, gsm) for gse, rec in current.items() for gsm in rec["declared_unique"] | rec["parsed_unique"]}
    require(set(gsm_map) == expected_members and len(gsm_map) == 39560, "GSM projection denominator differs from raw GEO roster")
    for key, projected in gsm_map.items():
        children = units_by_member.get(key, [])
        counts = collections.Counter(x["unit_state"] for x in children)
        state = "TARGET" if counts["TARGET"] else "NON_TARGET" if children and counts["NON_TARGET"] == len(children) else "UNRESOLVED"
        require(projected["gsm_state"] == state, f"GSM projection differs for {key}")
        require((int(projected["target_unit_count"]), int(projected["non_target_unit_count"]), int(projected["unresolved_unit_count"])) ==
                (counts["TARGET"], counts["NON_TARGET"], counts["UNRESOLVED"]), f"GSM child counts differ for {key}")
        completeness = "COMPLETE" if children and counts["UNRESOLVED"] == 0 else "INCOMPLETE_SOURCE_OR_UNRESOLVED_UNITS"
        require(projected["gsm_completeness"] == completeness, f"GSM completeness differs for {key}")
    gse_map = {r["gse_accession"]: r for r in gse_rows}
    require(set(gse_map) == set(current) and len(gse_map) == 1000, "GSE projection does not cover the frozen population")
    for gse, raw in current.items():
        members = [gsm_map[(gse, gsm)] for gsm in sorted(raw["declared_unique"] | raw["parsed_unique"])]
        target = sum(x["gsm_state"] == "TARGET" for x in members)
        non = sum(x["gsm_state"] == "NON_TARGET" for x in members)
        unresolved = sum(x["gsm_state"] == "UNRESOLVED" for x in members)
        state = "TARGET" if target else "NON_TARGET" if members and non == len(members) and raw["declared_unique"] == raw["parsed_unique"] else "UNRESOLVED"
        row = gse_map[gse]
        require(row["gse_state"] == state, f"GSE projection differs for {gse}")
        require((int(row["target_gsm_count"]), int(row["non_target_gsm_count"]), int(row["unresolved_gsm_count"])) == (target, non, unresolved), f"GSE GSM counts differ for {gse}")
        require(int(row["membership_count"]) == len(members) and int(row["declared_gsm_count"]) == len(raw["declared_unique"]) and
                int(row["parsed_gsm_count"]) == len(raw["parsed_unique"]), f"GSE roster counts differ for {gse}")
    srx_map = {r["srx_accession"]: r for r in srx_rows}
    expected_srx = {key[2] for key in edge_ids}
    require(set(srx_map) == expected_srx and len(srx_map) == 37666, "SRX projection denominator differs from exact GEO edges")
    units_by_srx: dict[str, list[dict]] = collections.defaultdict(list)
    for unit in units:
        if unit["srx_accession"]:
            units_by_srx[unit["srx_accession"]].append(unit)
    for srx, projected in srx_map.items():
        children = units_by_srx.get(srx, [])
        counts = collections.Counter(u["unit_state"] for u in children)
        runs = {r["run_accession"] for r in ena_by_srx.get(srx, [])}
        expected_sra_state = sra_source_by_srx[srx]["experiment_xml_state"] if srx in sra_source_by_srx else "NOT_QUERIED_NON_SRX_ACCESSION"
        require(projected["sra_experiment_xml_state"] == expected_sra_state,
                f"SRX projection SRA source state differs for {srx}")
        require(int(projected["distinct_srr_count"]) == len(runs), f"SRR projection differs for {srx}")
        require(int(projected["target_unit_count"]) == counts["TARGET"] and int(projected["non_target_unit_count"]) == counts["NON_TARGET"] and
                int(projected["unresolved_unit_count"]) == counts["UNRESOLVED"], f"SRX unit projections differ for {srx}")
    return {"gse_rows": len(gse_rows), "gsm_rows": len(gsm_rows), "srx_rows": len(srx_rows), "unit_rows": len(units),
            "unit_states": dict(collections.Counter(r["unit_state"] for r in units)),
            "gsm_states": dict(collections.Counter(r["gsm_state"] for r in gsm_rows)),
            "gse_states": dict(collections.Counter(r["gse_state"] for r in gse_rows)),
            "axis_states": {axis: dict(collections.Counter(r[axis + "_state"] for r in units)) for axis in ("observation", "transcriptome", "technology")}}


def verify_evidence_references(ref: pathlib.Path, current: dict, geo_source_root: pathlib.Path,
                               archive_source_root: pathlib.Path, ena_by_srx: dict,
                               sra_facts_by_srx: dict, sra_source_prefix: str) -> dict:
    """Verify every cited clause against its raw GEO or ENA response row."""
    geo_manifest = {r["gse_accession"]: r for r in tsv(geo_source_root / "source_manifest.tsv")}
    archive_manifest = tsv(archive_source_root / "request_manifest.tsv")
    archive_hash_by_path = {r["raw_path"]: r["response_sha256"] for r in archive_manifest if r["raw_path"]}
    sample_by_line = {}
    series_by_line = {}
    for gse, parsed in current.items():
        for gsm, sample in parsed["samples"].items():
            for row in sample["fields"]:
                sample_by_line[(gse, gsm, str(row["line"]))] = row
        for row in parsed["series"]:
            series_by_line[(gse, str(row["line"]))] = row
    ena_by_line = {}
    for srx, rows in ena_by_srx.items():
        for row in rows:
            ena_by_line[(row["_raw_path"], row["_line"])] = (srx, row)
    sra_fact_table = tsv(ref / "sra_experiment_facts.tsv.gz")
    sra_facts_by_line = {(r["response_path"], r["response_sha256"], r["srx_accession"], r["source_row_number"]): r
                         for r in sra_fact_table}
    sra_status = tsv(ref / "sra_experiment_source_evidence.tsv")
    sra_hash_by_path = {}
    for source in sra_status:
        for path_field, hash_field in (("exact_esearch_response_path", "exact_esearch_response_sha256"),
                                       ("exact_experiment_response_path", "exact_experiment_response_sha256")):
            path, response_hash = source[path_field], source[hash_field]
            if path != "NO_RESPONSE_FILE" and response_hash != "NO_RESPONSE_CAPTURED":
                sra_hash_by_path[path] = response_hash
    units = {r["unit_id"]: r for r in tsv(ref / "unit_reference.tsv")}
    common_scope_rows = tsv(ref / "common_series_scope.tsv")
    evidence = tsv(reference_evidence_path(ref))
    clause_counts: dict[tuple[str, str], int] = collections.Counter()
    for row in evidence:
        unit = units.get(row["unit_id"])
        require(unit is not None, f"Evidence clause references unknown unit {row['unit_id']}")
        require((row["gse_accession"], row["gsm_accession"]) == (unit["gse_accession"], unit["gsm_accession"]),
                f"Evidence clause identity differs from unit {row['unit_id']}")
        expected_srx = "" if unit["unit_kind"] == "GSM_ONLY" else unit["unit_kind"]
        require(row["srx_accession"] == expected_srx, f"Evidence SRX scope differs from unit {row['unit_id']}")
        clause_counts[(row["unit_id"], row["axis"])] += 1
        system = row["source_system"]
        if system in {"GEO_SAMPLE", "GEO_SERIES_ATTRIBUTED", "GEO_SERIES_SCOPED_REVIEW"}:
            gse = row["gse_accession"]
            source = geo_manifest[gse]
            require(row["source_path"] == source["raw_path"] and row["source_sha256"] == source["source_sha256"],
                    f"GEO evidence source identity differs for {row['unit_id']}")
            if system == "GEO_SAMPLE":
                raw_record = sample_by_line.get((gse, row["gsm_accession"], row["source_line_or_row"]))
                entity_type, entity_accession = "SAMPLE", row["gsm_accession"]
            else:
                raw_record = series_by_line.get((gse, row["source_line_or_row"]))
                entity_type, entity_accession = "SERIES", gse
            require(raw_record is not None and raw_record["field"] == row["source_field"],
                    f"GEO evidence field/line not found in raw source for {row['unit_id']}")
            evidence_key = "\0".join((row["source_sha256"], entity_type, entity_accession,
                                        row["source_field"], str(raw_record["occurrence"]), row["source_line_or_row"]))
            expected_record_id = hashlib.sha256(evidence_key.encode("utf-8")).hexdigest()
            require(source_record_base(row["source_record_id"], expected_record_id),
                    f"GEO evidence record identity differs for {row['unit_id']}")
            raw_value = re.sub(r"\s+", " ", raw_record["value"]).strip()
            quoted = re.sub(r"\s+", " ", row["excerpt"]).strip()
            require(quoted and quoted in raw_value, f"GEO excerpt not found on cited raw source line for {row['unit_id']}")
            if system == "GEO_SERIES_SCOPED_REVIEW":
                matches = [assignment for assignment in common_scope_rows
                           if assignment["gse_accession"] == gse and assignment["gsm_accession"] == row["gsm_accession"] and
                           assignment["srx_accession"] == expected_srx and assignment["axis"] == row["axis"] and
                           assignment["source_field"] == row["source_field"] and
                           assignment["source_line_or_row"] == row["source_line_or_row"] and
                           assignment["source_sha256"] == row["source_sha256"] and
                           re.sub(r"\s+", " ", assignment["clause_text"]).strip() in raw_value and
                           quoted in re.sub(r"\s+", " ", assignment["clause_text"]).strip() and
                           assignment["scope_basis"] == row["source_scope"]]
                require(len(matches) == 1, f"Scoped Series evidence has no unique common-scope assignment for {row['unit_id']}")
        elif system == "ENA_READ_RUN":
            raw_record_pair = ena_by_line.get((row["source_path"], row["source_line_or_row"]))
            require(raw_record_pair is not None, f"ENA evidence source row missing for {row['unit_id']}")
            srx, raw_record = raw_record_pair
            require(srx == unit["unit_kind"] and row["source_field"] in ENA_FIELDS,
                    f"ENA evidence is not scoped to exact SRX/field for {row['unit_id']}")
            require(row["source_sha256"] == raw_record["_sha256"], f"ENA evidence hash differs for {row['unit_id']}")
            source_id = f"ENA:{row['source_sha256']}:{row['source_line_or_row']}:{raw_record['run_accession']}"
            require(source_record_base(row["source_record_id"], source_id),
                    f"ENA row identity differs for {row['unit_id']}")
            raw_value = re.sub(r"\s+", " ", raw_record[row["source_field"]]).strip()
            quoted = re.sub(r"\s+", " ", row["excerpt"]).strip()
            require(quoted and quoted in raw_value, f"ENA excerpt not found on cited response row for {row['unit_id']}")
        elif system == "SRA_EXPERIMENT_XML":
            match = re.fullmatch(r"SRA:([0-9a-f]{64}):(SRX\d+):(\d+)(?::CLAUSE:\d{2})?", row["source_record_id"], re.I)
            require(match is not None, f"SRA source record identity is malformed for {row['unit_id']}")
            response_sha, srx, source_row_number = match.group(1), match.group(2).upper(), match.group(3)
            require(srx == unit["unit_kind"], f"SRA package is not scoped to exact unit SRX {row['unit_id']}")
            response_path = row["source_path"]
            require(response_path.startswith(sra_source_prefix.rstrip("/") + "/"),
                    f"SRA evidence path is outside the frozen capture prefix for {row['unit_id']}")
            relative_response_path = response_path[len(sra_source_prefix.rstrip("/")) + 1:]
            fact = sra_facts_by_line.get((relative_response_path, response_sha, srx, source_row_number))
            require(fact is not None, f"SRA evidence row is absent from exact source fact table for {row['unit_id']}")
            require(row["source_scope"] == "EXACT_SRX_EXPERIMENT" and row["source_field"] == fact["field_path"],
                    f"SRA evidence field/scope differs for {row['unit_id']}")
            require(response_sha == fact["response_sha256"] and fact["response_path"] == relative_response_path,
                    f"SRA evidence response identity differs for {row['unit_id']}")
            raw_value = re.sub(r"\s+", " ", fact["value"]).strip()
            quoted = re.sub(r"\s+", " ", row["excerpt"]).strip()
            require(quoted and quoted in raw_value, f"SRA excerpt is not present in exact EXPERIMENT field for {row['unit_id']}")
        elif system == "DERIVED_REVIEW":
            paths = [p for p in row["source_path"].split(";") if p]
            hashes = [h for h in row["source_sha256"].split(";") if h]
            expected_hashes = set()
            for source_path in paths:
                if source_path.startswith("raw_family_soft/"):
                    gse = re.search(r"(GSE\d+)_family\.soft\.gz$", source_path).group(1)
                    expected_hashes.add(geo_manifest[gse]["source_sha256"])
                    require(source_path == geo_manifest[gse]["raw_path"], f"Derived GEO absence path differs for {row['unit_id']}")
                elif source_path.startswith(sra_source_prefix.rstrip("/") + "/"):
                    expected_hashes.add(sra_hash_by_path.get(source_path, ""))
                    require(source_path in sra_hash_by_path, f"Derived SRA absence path is unmanifested for {row['unit_id']}")
                else:
                    expected_hashes.add(archive_hash_by_path.get(source_path, ""))
                    require(source_path in archive_hash_by_path, f"Derived archive absence path is unmanifested for {row['unit_id']}")
            require(set(hashes) == expected_hashes and "" not in expected_hashes,
                    f"Derived absence does not bind all exact raw source hashes for {row['unit_id']}")
        else:
            raise ValueError(f"Unexpected evidence source system: {system}")
    require(all(clause_counts.get((unit_id, axis), 0) > 0 for unit_id in units for axis in ("observation", "transcriptome", "technology")),
            "Every unit must have source evidence or an explicit scoped absence on all three axes")
    return {"evidence_clauses_checked": len(evidence), "units_with_three_axis_evidence": len(units),
            "raw_geo_clauses_checked": sum(r["source_system"].startswith("GEO_") for r in evidence),
            "raw_ena_clauses_checked": sum(r["source_system"] == "ENA_READ_RUN" for r in evidence),
            "raw_sra_clauses_checked": sum(r["source_system"] == "SRA_EXPERIMENT_XML" for r in evidence),
            "scoped_absence_records_checked": sum(r["source_system"] == "DERIVED_REVIEW" for r in evidence)}


def normalized(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def source_record_base(source_record_id: str, expected_base: str) -> bool:
    """Check a source identity after separating the builder's clause ordinal."""
    match = re.fullmatch(r"(.+):CLAUSE:(\d{2})", source_record_id)
    base = match.group(1) if match else source_record_id
    return base == expected_base and (match is None or int(match.group(2)) > 0)


def audit_analysis_text(value: str, field: str = "") -> str:
    return value if field in AUDIT_CONTROLLED_FIELDS else value.replace("_", " ")


def audit_hit(pattern: re.Pattern, text: str, field: str = "") -> bool:
    """Second implementation of the frozen quote, negation, and history screen."""
    if AUDIT_FILENAME_ONLY.fullmatch(text.strip()):
        return False
    text = audit_analysis_text(text, field)
    for match in pattern.finditer(text):
        start, end = match.span()
        left = max(text.rfind(mark, 0, start) for mark in (".", ";", "!", "?", "\n")) + 1
        candidates = [text.find(mark, end) for mark in (".", ";", "!", "?", "\n") if text.find(mark, end) >= 0]
        right = min(candidates) if candidates else len(text)
        sentence = text[left:right]
        if AUDIT_HISTORICAL.search(sentence):
            continue
        if pattern is AUDIT_SPECIAL and re.search(r"\b(?:mirVana|miRNeasy|PAXgene\s+Blood\s+miRNA\s+Kit|miRNA\s+isolation\s+kit)\b", sentence, re.I) and \
                not re.search(r"\b(?:small[\s-]?RNA|miRNA|microRNA)\b.{0,70}\b(?:library|sequenc\w*|assay|measurement|enrich\w*)\b|"
                              r"\b(?:library|sequenc\w*|assay|measurement|enrich\w*)\b.{0,70}\b(?:small[\s-]?RNA|miRNA|microRNA)\b", sentence, re.I):
            continue
        if pattern is AUDIT_SPECIAL and re.search(r"\b(?:analy[sz]\w*|characteri[sz]\w*|quantif\w*|identif\w*|annotat\w*|predict\w*)\b.{0,100}\b(?:circRNA|circular\s+RNA)\b|"
                                                  r"\b(?:circRNA|circular\s+RNA)\b.{0,100}\b(?:analysis|analy[sz]\w*|characteri[sz]\w*|quantif\w*|identif\w*|annotat\w*|predict\w*)\b", sentence, re.I) and \
                not AUDIT_CIRCULAR_WETLAB.search(sentence):
            continue
        if any(q in text[max(left, start - 1):min(right, end + 1)] for q in ('"', "'", "‘", "’", "“", "”")):
            continue
        before = text[max(left, start - 90):start]
        after = text[end:min(right, end + 90)]
        if re.search(r"\b(?:not|no|without|neither|absence\s+of|excluding|exclude)\b", before, re.I):
            continue
        if re.search(r"\b(?:not\s+(?:detected|observed|used|performed|present|identified|found)|wasn['’]?t\s+(?:detected|observed|used|performed|present)|no\s+(?:evidence|signal|detection)\s+of|did\s+not\s+(?:use|perform|detect|observe))\b", after, re.I):
            continue
        return True
    return False


def audit_protocol_clauses(value: str, field: str = "") -> list[str]:
    clauses = []
    for sentence in re.split(r"(?<=[.;!?])\s+|[\r\n]+", audit_analysis_text(value, field)):
        sentence = sentence.strip()
        if not sentence:
            continue
        starts = set()
        for match in AUDIT_BRANCH_START.finditer(sentence):
            if match.start() == 0:
                continue
            if re.fullmatch(r"mRNA", match.group(0), re.I) and re.search(
                    r"\bribosome[\s-]+protected\s*$", sentence[max(0, match.start() - 45):match.start()], re.I):
                continue
            starts.add(match.start())
        starts = sorted(starts)
        boundaries = [0] + starts + [len(sentence)]
        clauses.extend(sentence[left:right].strip(" ;,") for left, right in zip(boundaries, boundaries[1:])
                       if sentence[left:right].strip(" ;,"))
    return clauses


def audit_special_codes(rows: list[dict]) -> set[str]:
    found = set()
    for row in rows:
        searchable = audit_analysis_text(row["value"], row["field"])
        for code, pattern in AUDIT_SPECIAL_BRANCHES.items():
            if pattern.search(searchable):
                found.add(code)
        if row["field"] in {"Sample_title", "experiment_title", "library_name"}:
            if re.search(r"(?<![A-Z0-9])TRAP(?![A-Z0-9])", row["value"], re.I):
                found.add("TRAP_AFFINITY")
            if re.search(r"(?<![A-Z0-9])RIBO[-_]\d+(?!\d)", row["value"], re.I):
                found.add("RIBOSOME")
    return found


def audit_direct_branch_alignment(gsm_direct: list[dict], sra_direct: list[dict]) -> tuple[set[str], bool]:
    aligned_special = audit_special_codes(gsm_direct) & audit_special_codes(sra_direct)
    sra_broad = any((row["field"] in {"library_strategy", "Sample_library_strategy"} and
                     re.fullmatch(r"\s*RNA[\s-]?Seq(?:uencing)?\s*", row["value"], re.I)) or
                    AUDIT_RNA_TASK.search(audit_analysis_text(row["value"], row["field"])) or
                    re.search(r"\b(?:total\s+RNA|poly[\s-]?A\s+RNA|mRNA)\b",
                              audit_analysis_text(row["value"], row["field"]), re.I)
                    for row in sra_direct)
    gsm_broad = any((row["field"] in {"library_strategy", "Sample_library_strategy"} and
                     re.fullmatch(r"\s*RNA[\s-]?Seq(?:uencing)?\s*", row["value"], re.I)) or
                    (row["field"] in {"Sample_title", "Sample_library_strategy"} and
                     AUDIT_RNA_TASK.search(audit_analysis_text(row["value"], row["field"]))) or
                    (row["field"] == "Sample_molecule_ch1" and
                     re.search(r"\b(?:total\s+RNA|poly[\s-]?A\s+RNA|mRNA)\b", row["value"], re.I))
                    for row in gsm_direct)
    gsm_named_rna = {number for row in gsm_direct if row["field"] == "Sample_title"
                     for number in re.findall(r"(?<![A-Z0-9])RNA[-_](\d+)(?!\d)", row["value"], re.I)}
    sra_named_rna = {number for row in sra_direct if row["field"] in {"experiment_title", "library_name"}
                     for number in re.findall(r"(?<![A-Z0-9])RNA[-_](\d+)(?!\d)", row["value"], re.I)}
    molecule_support = any(row["field"] == "Sample_molecule_ch1" and
                           re.fullmatch(r"\s*(?:poly[\s-]?A\s+RNA|mRNA)\s*", row["value"], re.I)
                           for row in gsm_direct)
    named_rna_branch = bool(gsm_named_rna & sra_named_rna and molecule_support)
    return aligned_special, bool((sra_broad and gsm_broad) or named_rna_branch)


def audit_scope_protocol(gsm_direct: list[dict], protocol_rows: list[dict], sra_direct: list[dict],
                         all_sra_rows: list[dict], axis: str, linked_count: int) -> list[dict]:
    def mixed() -> bool:
        task_signatures, tech_signatures = set(), set()
        for row in protocol_rows + all_sra_rows:
            if row["field"] not in {"description", "library_construction_protocol", "Sample_extract_protocol_ch1"}:
                continue
            value = audit_analysis_text(row["value"], row["field"])
            if AUDIT_BROAD_BRANCH.search(value):
                task_signatures.add("BROAD_RNA")
            for code, pattern in AUDIT_SPECIAL_BRANCHES.items():
                if pattern.search(value):
                    task_signatures.add(code)
            if AUDIT_CELL.search(value):
                task_signatures.add("CELL_RESOLVED")
            if AUDIT_SHORT_TEXT.search(value):
                tech_signatures.add("SHORT_READ")
            if AUDIT_LONG_TEXT.search(value):
                tech_signatures.add("LONG_READ")
        return len(task_signatures) > 1 or len(tech_signatures) > 1

    gsm_cell_fields = {"Sample_title", "Sample_library_strategy"}
    if linked_count <= 1:
        # A GSM description/source can scope a unique linked SRX. With sibling
        # SRXs, those same fields describe the member and cannot choose a branch.
        gsm_cell_fields.update({"Sample_description", "Sample_library_source", "Sample_library_selection",
                                "Sample_molecule_ch1"})
    gsm_cell_direct = any(AUDIT_CELL.search(audit_analysis_text(r["value"], r["field"]))
                          for r in gsm_direct if r["field"] in gsm_cell_fields)
    sra_cell_direct = any(AUDIT_CELL.search(audit_analysis_text(r["value"], r["field"]))
                          for r in sra_direct)
    force_cell_branch = axis == "observation" and gsm_cell_direct and (not all_sra_rows or sra_cell_direct)
    if not protocol_rows or (not mixed() and not force_cell_branch):
        return protocol_rows
    aligned_special, aligned_broad = audit_direct_branch_alignment(gsm_direct, sra_direct)
    if linked_count <= 1:
        aligned_special |= audit_special_codes(gsm_direct)
        aligned_broad |= any((r["field"] in {"Sample_library_strategy", "library_strategy"} and
                              re.fullmatch(r"\s*RNA[\s-]?Seq(?:uencing)?\s*", r["value"], re.I)) or
                             (r["field"] in {"Sample_title", "Sample_library_strategy"} and
                              AUDIT_RNA_TASK.search(audit_analysis_text(r["value"], r["field"])))
                             for r in gsm_direct)
    gsm_cell = any(AUDIT_CELL.search(audit_analysis_text(r["value"], r["field"])) for r in gsm_direct)
    sra_cell = any(AUDIT_CELL.search(audit_analysis_text(r["value"], r["field"])) for r in sra_direct)
    if not all_sra_rows:
        # An unavailable exact archive record cannot veto explicit current GEO evidence.
        sra_cell = gsm_cell
    out = []
    for row in protocol_rows:
        value = row["value"]
        field = row["field"]
        if field not in {"description", "library_construction_protocol", "Sample_extract_protocol_ch1"}:
            out.append(row)
            continue
        for clause in audit_protocol_clauses(value, field):
            searchable = audit_analysis_text(clause, field)
            clause_special = {code for code, pattern in AUDIT_SPECIAL_BRANCHES.items() if pattern.search(searchable)}
            broad = bool(AUDIT_BROAD_BRANCH.search(searchable))
            if axis == "transcriptome":
                if clause_special and not clause_special.intersection(aligned_special):
                    continue
                if broad and not aligned_broad:
                    continue
                if not clause_special and not broad and not (aligned_special or aligned_broad):
                    continue
            elif axis == "observation" and AUDIT_CELL.search(searchable) and not (gsm_cell and sra_cell):
                continue
            elif axis == "observation" and force_cell_branch and not AUDIT_CELL.search(searchable):
                continue
            elif axis == "technology":
                models = [r for r in all_sra_rows if r["field"] == "instrument_model"]
                model = models[0]["value"] if models else ""
                if models and models[0].get("platform_class") == "ILLUMINA":
                    model = "Illumina " + model
                if AUDIT_LONG_TEXT.search(searchable) and bool(AUDIT_SHORT_MODEL.search(model)) and not AUDIT_LONG_MODEL.search(model):
                    continue
                if AUDIT_SHORT_TEXT.search(searchable) and AUDIT_LONG_MODEL.search(model) and not AUDIT_SHORT_MODEL.search(model):
                    continue
            out.append({**row, "value": clause})
    return out


def attributed_series(raw: dict, gsm: str, srx: str, srx_count: int) -> list[dict]:
    selected = []
    for record in raw["series"]:
        if record["field"] not in {"Series_title", "Series_summary", "Series_overall_design"}:
            continue
        parts = [p.strip() for p in re.split(r"(?<=[.;!?])\s+|[\r\n]+", record["value"]) if p.strip()]
        for part in parts:
            if not re.search(rf"(?<![A-Z0-9]){re.escape(gsm)}(?!\d)", part, re.I):
                continue
            if srx_count > 1 and not re.search(rf"(?<![A-Z0-9]){re.escape(srx)}(?!\d)", part, re.I):
                continue
            selected.append({**record, "value": part, "source": "SERIES"})
    return selected


def independent_axis_review_exact(unit: dict, raw_gse: dict, ena_by_srx: dict,
                                 sra_facts_by_srx: dict, srx_count: int,
                                 common_scope_rows: list[dict[str, str]]) -> tuple[dict, list[str], list[str]]:
    """Second, raw-source implementation of the three scientific axis decisions."""
    gsm = unit["gsm_accession"]
    srx = unit["unit_kind"] if unit["unit_kind"] != "GSM_ONLY" else ""
    sample = raw_gse["samples"].get(gsm, {"fields": []})
    geo = [{**r, "source": "GEO"} for r in sample["fields"]]
    series = attributed_series(raw_gse, gsm, srx, srx_count)
    scoped_series: dict[str, list[dict]] = {axis: [] for axis in ("observation", "transcriptome", "technology")}
    for assignment in common_scope_rows:
        if (assignment["gse_accession"], assignment["gsm_accession"], assignment["srx_accession"]) != \
                (unit["gse_accession"], gsm, srx):
            continue
        raw_record = next((r for r in raw_gse["series"] if r["field"] == assignment["source_field"] and
                           str(r["line"]) == assignment["source_line_or_row"] and
                           str(r["occurrence"]) == assignment["source_occurrence"] and
                           r["source_sha256"] == assignment["source_sha256"]), None)
        require(raw_record is not None, f"Common Series row disappeared during independent axis review: {assignment['scope_id']}")
        scoped_series[assignment["axis"]].append({**raw_record, "value": assignment["clause_text"], "source": "SERIES"})
    sra_raw = sra_facts_by_srx.get(srx, []) if srx else []
    sra = [{"field": AUDIT_SRA_FIELD_MAP.get(f["field_path"], "instrument_model" if f["field_path"].endswith("/INSTRUMENT_MODEL") else f["field_path"]),
            "value": f["value"], "source": "SRA",
            "platform_class": f["field_path"].split("/")[1] if f["field_path"].startswith("PLATFORM/") else ""}
           for f in sra_raw]
    ena = ena_by_srx.get(srx, []) if srx else []
    branch_fields = {"Sample_library_strategy", "Sample_library_source", "Sample_library_selection", "Sample_molecule_ch1",
                     "Sample_extract_protocol_ch1", "Sample_instrument_model", "Sample_title", "Sample_description"}
    def belongs_to_branch(r: dict) -> bool:
        return not (srx_count > 1 and r["field"] in branch_fields and
                    not re.search(rf"(?<![A-Z0-9]){re.escape(srx)}(?!\d)", r["value"], re.I))
    gsm_direct = [r for r in geo if r["field"] in {"Sample_title", "Sample_description", "Sample_molecule_ch1",
                                                      "Sample_library_strategy", "Sample_library_source",
                                                      "Sample_library_selection"} and belongs_to_branch(r)]
    sra_direct = [r for r in sra if r["field"] in {"experiment_title", "library_name", "library_strategy", "library_source", "library_selection"}]
    aligned_special, aligned_broad = audit_direct_branch_alignment(gsm_direct, sra_direct)
    if srx_count <= 1:
        aligned_special |= audit_special_codes(gsm_direct)
        aligned_broad |= any((r["field"] in {"Sample_library_strategy", "library_strategy"} and
                              re.fullmatch(r"\s*RNA[\s-]?Seq(?:uencing)?\s*", r["value"], re.I)) or
                             (r["field"] in {"Sample_title", "Sample_library_strategy"} and
                              AUDIT_RNA_TASK.search(audit_analysis_text(r["value"], r["field"]))) for r in gsm_direct)

    # A mixed protocol is split into its named method branches, then retained only
    # where this GSM/SRX edge has a matching direct experiment cue.
    protocol_rows = [r for r in geo if r["field"] == "Sample_extract_protocol_ch1" and belongs_to_branch(r)] + \
        [r for r in sra if r["field"] in {"description", "library_construction_protocol"}]
    protocol_rows += [{"field": "library_construction_protocol", "value": r["library_construction_protocol"], "source": "ENA"}
                      for r in ena if r.get("library_construction_protocol")]
    protocol_signatures = set()
    for r in protocol_rows:
        value = audit_analysis_text(r["value"], r["field"])
        if AUDIT_BROAD_BRANCH.search(value):
            protocol_signatures.add("BROAD")
        protocol_signatures.update(code for code, pattern in AUDIT_SPECIAL_BRANCHES.items() if pattern.search(value))
        if AUDIT_CELL.search(value):
            protocol_signatures.add("CELL")
        if AUDIT_SHORT_TEXT.search(value):
            protocol_signatures.add("SHORT")
        if AUDIT_LONG_TEXT.search(value):
            protocol_signatures.add("LONG")
    mixed_protocol = len(protocol_signatures - {"SHORT", "LONG"}) > 1 or {"SHORT", "LONG"}.issubset(protocol_signatures)
    task_base = [r for r in geo if r["field"] in {"Sample_title", "Sample_description", "Sample_molecule_ch1",
        "Sample_extract_protocol_ch1", "Sample_growth_protocol_ch1", "Sample_treatment_protocol_ch1", "Sample_organism_ch1",
        "Sample_library_strategy", "Sample_library_source", "Sample_library_selection"} and belongs_to_branch(r)] + \
        series + scoped_series["transcriptome"]
    task_base += [r for r in sra if r["field"] not in {"EXPERIMENT/@accession", "library_layout"}]
    for r in ena:
        for field in {"experiment_title", "description", "library_strategy", "library_source", "library_selection", "library_name",
                      "library_construction_protocol"}:
            if r.get(field):
                task_base.append({"field": field, "value": r[field], "source": "ENA"})
    def scoped_task_rows() -> list[dict]:
        out = []
        for row in task_base:
            if row["field"] not in {"Sample_extract_protocol_ch1", "description", "library_construction_protocol"} or not mixed_protocol:
                out.append(row)
                continue
            for clause in audit_protocol_clauses(row["value"], row["field"]):
                text = audit_analysis_text(clause, row["field"])
                specials = {code for code, pattern in AUDIT_SPECIAL_BRANCHES.items() if pattern.search(text)}
                broad = bool(AUDIT_BROAD_BRANCH.search(text))
                if specials and not specials.intersection(aligned_special):
                    continue
                if broad and not aligned_broad:
                    continue
                if not specials and not broad and not (aligned_special or aligned_broad):
                    continue
                out.append({**row, "value": clause})
        return out
    task_rows = scoped_task_rows()
    strategy_positive = any(r["field"] in {"Sample_library_strategy", "library_strategy"} and
        re.fullmatch(r"\s*RNA[\s-]?Seq(?:uencing)?\s*", r["value"], re.I) for r in task_rows)
    strategy_negative = any(r["field"] in {"Sample_library_strategy", "library_strategy"} and
        audit_hit(AUDIT_NON_RNA, r["value"], r["field"]) for r in task_rows)
    strategy_negative |= any(r["field"] == "Sample_molecule_ch1" and
        re.fullmatch(r"\s*(?:genomic\s+DNA|DNA|protein|chromatin)\s*", r["value"], re.I) for r in task_rows)
    explicit_task = strategy_positive or any(r["field"] in {"Sample_title", "Sample_description", "experiment_title", "description",
        "Sample_extract_protocol_ch1", "library_construction_protocol", "Series_overall_design"} and
        audit_hit(AUDIT_RNA_TASK, r["value"], r["field"]) for r in task_rows)
    broad_prep = False
    special = False
    prep_fields = {"library_construction_protocol", "Sample_extract_protocol_ch1", "Sample_description", "Sample_title",
        "experiment_title", "description", "Series_overall_design", "library_strategy", "Sample_library_strategy",
        "library_selection", "Sample_library_selection"}
    for r in task_rows:
        field, value = r["field"], r["value"]
        if field in {"Sample_library_selection", "library_selection"} and re.fullmatch(
                r"\s*(?:polyA|poly[\s-]?A|oligo[\s-]?dT|cDNA_oligo_dT)\s*", value, re.I):
            broad_prep = True
        if field == "Sample_molecule_ch1" and re.fullmatch(r"\s*(?:poly[\s-]?A\s+RNA|mRNA)\s*", value, re.I):
            broad_prep = True
        if field not in prep_fields:
            continue
        broad_prep |= audit_hit(re.compile(r"\b(?:poly[\s-]?A(?:[\s-]+selection|[\s-]+enrich\w*)?|oligo[\s-]?dT(?:[\s-]+selection|[\s-]+capture)?|poly[\s-]?T[\s-]+oligo[\s-]+attached[\s-]+(?:magnetic[\s-]+)?beads?|cDNA_oligo_dT)\b", re.I), value, field)
        broad_prep |= audit_hit(AUDIT_MRNA_SELECTION, value, field)
        broad_prep |= audit_hit(AUDIT_MRNA_LIBRARY_PREP, value, field)
        broad_prep |= audit_hit(re.compile(r"\b(?:rRNA|ribosomal\s+RNA)[\s-]+(?:deplet\w*|remov\w*)\b|"
                                           r"\b(?:deplet\w*|remov\w*)\b.{0,35}\b(?:rRNA|ribosomal\s+RNA)\b|"
                                           r"\bRNase[\s-]?H\b|\bRibo[\s-]?Minus\b", re.I), value, field)
        broad_prep |= audit_hit(re.compile(r"\bwhole[\s-]+transcriptom\w*[\s-]+(?:library|sequenc\w*)\b", re.I), value, field)
        circ = re.search(r"circRNA|circular\s+RNA", audit_analysis_text(value, field), re.I)
        if audit_hit(AUDIT_SPECIAL, value, field) and not (re.search(r"RNase\s+R", value, re.I) and not circ):
            special = True
        if field in {"library_selection", "Sample_library_selection"} and audit_hit(
                re.compile(r"\b(?:ChIP|antibody|MBD2|5-methylcytidine|CAGE|RACE|targeted-capture)\b", re.I), value, field):
            special = True
    task_positive = explicit_task and broad_prep
    if strategy_positive and strategy_negative:
        transcriptome = "UNRESOLVED"
    elif special or strategy_negative:
        transcriptome = "NON_TARGET"
    elif task_positive:
        transcriptome = "TARGET"
    else:
        transcriptome = "UNRESOLVED"

    observation_geo_protocol = audit_scope_protocol(gsm_direct,
        [r for r in geo if r["field"] == "Sample_extract_protocol_ch1" and belongs_to_branch(r)],
        sra_direct, sra, "observation", srx_count)
    observation_sra_protocol = audit_scope_protocol(gsm_direct,
        [r for r in sra if r["field"] in {"description", "library_construction_protocol"}],
        sra_direct, sra, "observation", srx_count)
    observation_rows = [r for r in geo if r["field"] in {"Sample_title", "Sample_source_name_ch1", "Sample_characteristics_ch1",
        "Sample_description", "Sample_molecule_ch1", "Sample_growth_protocol_ch1", "Sample_treatment_protocol_ch1",
        "Sample_organism_ch1"}] + series + scoped_series["observation"] + observation_geo_protocol + observation_sra_protocol
    positives, negatives = [], []
    for r in observation_rows:
        field, value = r["field"], r["value"]
        if field in {"Sample_source_name_ch1", "Sample_characteristics_ch1", "Sample_title", "Sample_description",
                     "Series_title", "Series_summary", "Series_overall_design"} and audit_hit(AUDIT_BULK, value, field):
            positives.append(r)
        if audit_hit(AUDIT_CELL, value, field):
            negatives.append(r)
        if field in {"Sample_extract_protocol_ch1", "Series_overall_design"} and audit_hit(AUDIT_EXTRACTION, value, field) and \
                audit_hit(AUDIT_MATERIAL, value, field) and not audit_hit(AUDIT_CELL, value, field):
            positives.append(r)
        if field in {"Sample_extract_protocol_ch1", "description", "library_construction_protocol"} and \
                audit_hit(AUDIT_SORTED_CELL_BATCH_EXTRACTION, value, field):
            positives.append(r)
        if r["source"] == "SRA" and field in {"description", "library_construction_protocol"} and audit_hit(AUDIT_CELL_HARVEST, value, field):
            positives.append(r)
    population_rows = [r for r in geo if r["field"] in {"Sample_source_name_ch1", "Sample_characteristics_ch1",
        "Sample_title", "Sample_description"} and belongs_to_branch(r) and audit_hit(AUDIT_MATERIAL, r["value"], r["field"])]
    extraction_rows = [r for r in observation_geo_protocol if r["field"] == "Sample_extract_protocol_ch1" and
                       audit_hit(AUDIT_EXTRACTION, r["value"], r["field"])]
    if population_rows and extraction_rows:
        positives.extend((population_rows[0], extraction_rows[0]))
    growth = [r for r in geo if r["field"] == "Sample_growth_protocol_ch1" and belongs_to_branch(r) and audit_hit(AUDIT_CULTURE, r["value"], r["field"])]
    harvest = [r for r in observation_geo_protocol if r["field"] == "Sample_extract_protocol_ch1" and
               audit_hit(AUDIT_CELL_HARVEST, r["value"], r["field"])]
    if growth and harvest:
        positives.extend((growth[0], harvest[0]))
    observation = "UNRESOLVED" if positives and negatives else "NON_TARGET" if negatives else "TARGET" if positives else "UNRESOLVED"

    tech_geo_protocol = audit_scope_protocol(gsm_direct,
        [r for r in geo if r["field"] == "Sample_extract_protocol_ch1" and belongs_to_branch(r)],
        sra_direct, sra, "technology", srx_count)
    tech_sra = audit_scope_protocol(gsm_direct, sra, sra_direct, sra, "technology", srx_count)
    tech_rows = [r for r in geo if r["field"] in {"Sample_title", "Sample_description", "Sample_instrument_model"} and belongs_to_branch(r)]
    tech_rows += series + scoped_series["technology"] + tech_geo_protocol + tech_sra
    for r in ena:
        for field in {"experiment_title", "description", "instrument_platform", "instrument_model", "library_construction_protocol"}:
            if r.get(field):
                tech_rows.append({"field": field, "value": r[field], "source": "ENA",
                                  "platform_class": r.get("instrument_platform", "").upper()})
    models, short_text, long_text = [], False, False
    for r in tech_rows:
        if r["field"] in {"instrument_model", "Sample_instrument_model"} and r["value"].strip():
            model_value = r["value"]
            if r.get("source") in {"SRA", "ENA"} and r.get("platform_class") == "ILLUMINA":
                model_value = "Illumina " + model_value
            short, long, array = bool(AUDIT_SHORT_MODEL.search(model_value)), bool(AUDIT_LONG_MODEL.search(model_value)), bool(AUDIT_ARRAY_MODEL.search(model_value))
            kind = "AMBIGUOUS" if short and long else "SHORT" if short else "LONG" if long else "ARRAY" if array else "UNKNOWN"
            models.append((kind, r))
        if r["field"] in {"library_construction_protocol", "Sample_extract_protocol_ch1", "experiment_title", "description", "Sample_title", "Sample_description"}:
            short_text |= audit_hit(AUDIT_SHORT_TEXT, r["value"], r["field"])
            long_text |= audit_hit(AUDIT_LONG_TEXT, r["value"], r["field"])
    short_model = any(kind == "SHORT" for kind, _ in models)
    long_model = any(kind == "LONG" for kind, _ in models)
    array_model = any(kind == "ARRAY" for kind, _ in models)
    qualified_short_model_ids = {audit_model_identity(row["value"])
                                 for kind, row in models if kind == "SHORT" and row.get("source") in {"SRA", "ENA"}}
    unknown_model = any(kind == "AMBIGUOUS" or (kind == "UNKNOWN" and not (
        row.get("source") == "GEO" and
        audit_model_identity(row["value"]) in qualified_short_model_ids))
        for kind, row in models)
    if ((short_model and long_model) or (short_text and long_text) or (short_model and long_text) or (long_model and short_text) or
            (array_model and (short_model or long_model or short_text or long_text))):
        technology = "UNRESOLVED"
    elif array_model or long_model or long_text:
        technology = "NON_TARGET"
    elif (short_model or short_text) and not unknown_model:
        technology = "TARGET"
    else:
        technology = "UNRESOLVED"
    lines = [f"GEO:{r['line']}" for r in geo + series + sum(scoped_series.values(), [])]
    lines += [f"ENA:{r['_raw_path']}:{r['_line']}" for r in ena]
    lines += [f"SRA:{r['response_path']}:{r['source_row_number']}:{r['response_sha256']}" for r in sra_raw]
    return {"observation": observation, "transcriptome": transcriptome, "technology": technology}, sorted(set(lines)), \
        sorted({r["response_sha256"] for r in sra_raw})


def stable_unit_hash(unit: dict) -> str:
    srx = unit["unit_kind"]
    key = "\0".join((AUDIT_SEED, "UNIT", unit["gse_accession"], unit["gsm_accession"], srx))
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def stable_gsm_hash(gse: str, gsm: str) -> str:
    return hashlib.sha256("\0".join((AUDIT_SEED, "GSM", gse, gsm)).encode("utf-8")).hexdigest()


def add_review_item(selected: dict, unit_ids: list[str], category: str) -> None:
    for unit_id in unit_ids:
        selected.setdefault(unit_id, set()).add(category)


def run_sampled_science_audit(ref: pathlib.Path, prior_reference: pathlib.Path, current: dict, ena_by_srx: dict,
                              sra_facts_by_srx: dict, common_scope_rows: list[dict[str, str]],
                              output: pathlib.Path) -> dict:
    units = tsv(ref / "unit_reference.tsv")
    gsm_rows = tsv(ref / "gsm_reference.tsv")
    gse_rows = tsv(ref / "gse_reference.tsv")
    evidence = tsv(reference_evidence_path(ref))
    units_by_id = {r["unit_id"]: r for r in units}
    units_by_member: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    units_by_gse: dict[str, list[dict]] = collections.defaultdict(list)
    common_scope_unit_ids = set()
    for unit in units:
        units_by_member[(unit["gse_accession"], unit["gsm_accession"])].append(unit)
        units_by_gse[unit["gse_accession"]].append(unit)
    gsm_by_key = {(r["gse_accession"], r["gsm_accession"]): r for r in gsm_rows}
    prior_units = tsv(prior_reference / "unit_reference.tsv")
    key_fields = ("gse_accession", "gsm_accession", "unit_kind")
    unit_key = lambda r: tuple(r[k] for k in key_fields)
    prior_by_key = {unit_key(r): r for r in prior_units}
    require(len(prior_by_key) == len(prior_units) and set(prior_by_key) == {unit_key(r) for r in units},
            "Prior and revised scientific unit identities differ")
    evidence_by_unit: dict[str, list[dict]] = collections.defaultdict(list)
    for row in evidence:
        evidence_by_unit[row["unit_id"]].append(row)

    unit_hashes = {u["unit_id"]: stable_unit_hash(u) for u in units}
    selected_units: dict[str, set[str]] = {}
    for assignment in common_scope_rows:
        children = [u for u in units_by_member[(assignment["gse_accession"], assignment["gsm_accession"])]
                    if u["unit_kind"] == assignment["srx_accession"]]
        require(len(children) == 1 and children[0]["selection_label"] == assignment["selection_label"],
                f"Common Series scope does not resolve to one matching reference unit: {assignment['scope_id']}")
        common_scope_unit_ids.add(children[0]["unit_id"])
        selected_units.setdefault(children[0]["unit_id"], set()).add(f"COMMON_SERIES_SCOPE:{assignment['scope_id']}")
    for label in ("A", "B"):
        for state in ("TARGET", "NON_TARGET", "UNRESOLVED"):
            candidates = [u for u in units if u["selection_label"] == label and u["unit_state"] == state]
            candidates.sort(key=lambda u: (unit_hashes[u["unit_id"]], u["gse_accession"], u["gsm_accession"], u["unit_kind"]))
            for unit in candidates[:30]:
                selected_units.setdefault(unit["unit_id"], set()).add(f"RANDOM_UNIT:{label}:{state}")

    regression_members = [("GSE193945", "GSM5823979"), ("GSE193945", "GSM5823994")]
    for gse, gsm in regression_members:
        require((gse, gsm) in units_by_member, f"Mandatory regression member is missing: {gse}/{gsm}")
        for unit in units_by_member[(gse, gsm)]:
            selected_units.setdefault(unit["unit_id"], set()).add("MANDATORY_REGRESSION:GSE193945_RiboSeq_totalRNA_sibling")

    category_candidate_counts = {}
    category_selected_counts = {}
    category_unit_counts = {}
    regression_units = [u for gse, gsm in regression_members for u in units_by_member[(gse, gsm)]]
    category_candidate_counts["mandatory_gse193945_ribo_total_rna_siblings"] = len(regression_members)
    category_selected_counts["mandatory_gse193945_ribo_total_rna_siblings"] = len(regression_members)
    category_unit_counts["mandatory_gse193945_ribo_total_rna_siblings"] = len(regression_units)

    for axis in ("observation", "transcriptome", "technology"):
        state_field = axis + "_state"
        persistent = [u for u in units if u[state_field] == "UNRESOLVED"]
        persistent.sort(key=lambda u: (unit_hashes[u["unit_id"]], u["gse_accession"], u["gsm_accession"], u["unit_kind"]))
        category = f"persistent_unresolved_{axis}"
        category_candidate_counts[category] = len(persistent)
        category_selected_counts[category] = min(20, len(persistent))
        for unit in persistent[:20]:
            selected_units.setdefault(unit["unit_id"], set()).add(f"TARGETED:{category}")
        category_unit_counts[category] = min(20, len(persistent))

        newly_resolved = [u for u in units if prior_by_key[unit_key(u)][state_field] == "UNRESOLVED" and
                          u[state_field] != "UNRESOLVED"]
        newly_resolved.sort(key=lambda u: (unit_hashes[u["unit_id"]], u["gse_accession"], u["gsm_accession"], u["unit_kind"]))
        category = f"newly_resolved_{axis}"
        category_candidate_counts[category] = len(newly_resolved)
        category_selected_counts[category] = min(20, len(newly_resolved))
        for unit in newly_resolved[:20]:
            selected_units.setdefault(unit["unit_id"], set()).add(f"TARGETED:{category}")
        category_unit_counts[category] = min(20, len(newly_resolved))

        binary_changed = [u for u in units if prior_by_key[unit_key(u)][state_field] in {"TARGET", "NON_TARGET"} and
                          prior_by_key[unit_key(u)][state_field] != u[state_field]]
        binary_changed.sort(key=lambda u: (unit_hashes[u["unit_id"]], u["gse_accession"], u["gsm_accession"], u["unit_kind"]))
        category = f"prior_binary_changed_{axis}"
        category_candidate_counts[category] = len(binary_changed)
        category_selected_counts[category] = min(20, len(binary_changed))
        for unit in binary_changed[:20]:
            selected_units.setdefault(unit["unit_id"], set()).add(f"TARGETED:{category}")
        category_unit_counts[category] = min(20, len(binary_changed))

    def select_grouped(category: str, items: list[tuple[str, list[str]]], limit: int = 20) -> None:
        items = sorted(items, key=lambda item: (item[0], item[1]))
        category_candidate_counts[category] = len(items)
        chosen = items[:limit]
        category_selected_counts[category] = len(chosen)
        selected_ids = set()
        for _key, unit_ids in chosen:
            selected_ids.update(unit_ids)
            add_review_item(selected_units, unit_ids, f"TARGETED:{category}")
        category_unit_counts[category] = len(selected_ids)

    # Multi-SRX GSMs are selected as member objects; all their sibling units are reviewed.
    multi_items = []
    for member, children in units_by_member.items():
        if sum(u["unit_kind"] != "GSM_ONLY" for u in children) > 1:
            multi_items.append((min(unit_hashes[u["unit_id"]] for u in children), [u["unit_id"] for u in children]))
    select_grouped("multi_srx_gsm", multi_items)

    # For a mixed-assay GSE, inspect a deterministically chosen explicit broad/special pair.
    mixed_items = []
    for gse, children in units_by_gse.items():
        task_states = {u["transcriptome_state"] for u in children}
        if "TARGET" in task_states and "NON_TARGET" in task_states:
            target = min((u for u in children if u["transcriptome_state"] == "TARGET"), key=lambda u: unit_hashes[u["unit_id"]])
            other = min((u for u in children if u["transcriptome_state"] == "NON_TARGET"), key=lambda u: unit_hashes[u["unit_id"]])
            mixed_items.append((hashlib.sha256((AUDIT_SEED + "\0GSE\0" + gse).encode()).hexdigest(),
                                [target["unit_id"], other["unit_id"]]))
    select_grouped("mixed_assay_gse", mixed_items)

    sibling_items = []
    for member, children in units_by_member.items():
        states = {u["unit_state"] for u in children}
        if "TARGET" in states and ("NON_TARGET" in states or "UNRESOLVED" in states):
            target = min((u for u in children if u["unit_state"] == "TARGET"), key=lambda u: unit_hashes[u["unit_id"]])
            other = min((u for u in children if u["unit_state"] in {"NON_TARGET", "UNRESOLVED"}), key=lambda u: unit_hashes[u["unit_id"]])
            sibling_items.append((min(unit_hashes[target["unit_id"]], unit_hashes[other["unit_id"]]),
                                  [target["unit_id"], other["unit_id"]]))
    select_grouped("target_with_non_target_or_unresolved_sibling", sibling_items)

    for category, predicate in [
        ("long_read", lambda u: any(e["axis"] == "technology" and e["rule_code"] in {"TECH_EXPLICIT_LONG_READ_MODEL", "TECH_EXPLICIT_LONG_READ_CONTEXT"} for e in evidence_by_unit[u["unit_id"]])),
        ("cell_nucleus_or_spatial", lambda u: any(e["axis"] == "observation" and e["rule_code"] in {"OBS_CELL_RESOLVED_OR_SPATIAL", "OBS_BULK_CELL_RESOLVED_CONFLICT"} for e in evidence_by_unit[u["unit_id"]])),
        ("special_or_limited_assay", lambda u: any(e["axis"] == "transcriptome" and e["direction"] in {"EXCLUDE", "CONFLICT"} and e["rule_code"].startswith("TASK_") for e in evidence_by_unit[u["unit_id"]])),
        ("gsm_without_linked_experiment", lambda u: u["unit_kind"] == "GSM_ONLY"),
        ("official_relationship_conflict", lambda u: u["identity_state"] == "CONFLICT_MULTIPLE_PARENT_ASSERTIONS"),
        ("source_asymmetry_or_unavailable", lambda u: u["ncbi_accession_state"] == "QUERY_OK_EXACT_ACCESSION_ABSENT" or u["ena_run_state"] == "QUERY_OK_NO_EXACT_RUN_ROWS"),
        ("geo_roster_discrepancy", lambda u: gsm_by_key[(u["gse_accession"], u["gsm_accession"])]["membership_state"] != "DECLARED_AND_PARSED"),
    ]:
        candidates = [u for u in units if predicate(u)]
        candidates.sort(key=lambda u: (unit_hashes[u["unit_id"]], u["gse_accession"], u["gsm_accession"], u["unit_kind"]))
        category_candidate_counts[category] = len(candidates)
        chosen = candidates[:20]
        category_selected_counts[category] = len(chosen)
        for unit in chosen:
            selected_units.setdefault(unit["unit_id"], set()).add(f"TARGETED:{category}")
        category_unit_counts[category] = len(chosen)

    # GSE projection random sample uses the separately frozen GSE hash form.
    gse_sample_rows = []
    for label in ("A", "B"):
        for state in ("TARGET", "NON_TARGET", "UNRESOLVED"):
            candidates = [r for r in gse_rows if r["selection_label"] == label and r["gse_state"] == state]
            candidates.sort(key=lambda r: (hashlib.sha256((AUDIT_SEED + "\0GSE\0" + r["gse_accession"]).encode()).hexdigest(),
                                          r["gse_accession"]))
            for row in candidates[:20]:
                gse_sample_rows.append({"selection_label": label, "gse_state": state, "gse_accession": row["gse_accession"],
                                        "deterministic_rank_sha256": hashlib.sha256((AUDIT_SEED + "\0GSE\0" + row["gse_accession"]).encode()).hexdigest(),
                                        "raw_roster_members": len(current[row["gse_accession"]]["declared_unique"]),
                                        "reference_members": int(row["membership_count"]),
                                        "raw_roster_exact": str(current[row["gse_accession"]]["declared_unique"] == current[row["gse_accession"]]["parsed_unique"]).lower(),
                                        "projection_state": row["gse_state"], "current_geo_sha256": row["current_geo_source_sha256"]})
    write_tsv(output / "gse_audit_sample.tsv", gse_sample_rows,
              ["selection_label", "gse_state", "gse_accession", "deterministic_rank_sha256", "raw_roster_members",
               "reference_members", "raw_roster_exact", "projection_state", "current_geo_sha256"])

    relation_count_by_member: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for gse, parsed in current.items():
        for rel in parsed["relations"]:
            if re.fullmatch(r"(?:SRX|ERX|DRX)\d+", rel["accession"]):
                relation_count_by_member[(gse, rel["gsm"])].add(rel["accession"])
    audit_rows = []
    disagreements = []
    for unit_id in sorted(selected_units, key=lambda x: unit_hashes[x]):
        unit = units_by_id[unit_id]
        raw_gse = current[unit["gse_accession"]]
        n_srx = len(relation_count_by_member[(unit["gse_accession"], unit["gsm_accession"])])
        independent, raw_lines, sra_hashes = independent_axis_review_exact(unit, raw_gse, ena_by_srx,
                                                                            sra_facts_by_srx, n_srx,
                                                                            common_scope_rows)
        prior = prior_by_key[unit_key(unit)]
        axis_differences = [axis for axis in ("observation", "transcriptome", "technology")
                            if independent[axis] != unit[axis + "_state"]]
        finding = "AGREES" if not axis_differences else "DISAGREEMENT_REQUIRES_REVIEW"
        if axis_differences:
            disagreements.append({"unit_id": unit_id, "axes": axis_differences, "reference": unit,
                                  "independent": independent, "raw_lines": raw_lines})
        geo_sha = sorted({r["source_sha256"] for r in raw_gse["samples"].get(unit["gsm_accession"], {}).get("fields", [])})
        ena_sha = sorted({r["_sha256"] for r in ena_by_srx.get(unit["unit_kind"], [])}) if unit["unit_kind"] != "GSM_ONLY" else []
        audit_rows.append({"unit_id": unit_id, "gse_accession": unit["gse_accession"], "selection_label": unit["selection_label"],
                           "gsm_accession": unit["gsm_accession"], "srx_accession": unit["srx_accession"],
                           "unit_state": unit["unit_state"], "review_categories": ";".join(sorted(selected_units[unit_id])),
                           "prior_unit_state": prior["unit_state"], "prior_observation": prior["observation_state"],
                           "prior_transcriptome": prior["transcriptome_state"], "prior_technology": prior["technology_state"],
                           "reference_observation": unit["observation_state"], "independent_observation": independent["observation"],
                           "reference_transcriptome": unit["transcriptome_state"], "independent_transcriptome": independent["transcriptome"],
                           "reference_technology": unit["technology_state"], "independent_technology": independent["technology"],
                           "finding": finding, "disagreeing_axes": ";".join(axis_differences),
                           "raw_geo_source_sha256s": ";".join(geo_sha), "raw_ena_response_sha256s": ";".join(ena_sha),
                           "raw_sra_response_sha256s": ";".join(sra_hashes),
                           "raw_source_lines": ";".join(raw_lines)})
    write_tsv(output / "unit_science_audit.tsv", audit_rows,
              ["unit_id", "gse_accession", "selection_label", "gsm_accession", "srx_accession", "unit_state",
               "review_categories", "prior_unit_state", "prior_observation", "prior_transcriptome", "prior_technology",
               "reference_observation", "independent_observation", "reference_transcriptome",
               "independent_transcriptome", "reference_technology", "independent_technology", "finding",
               "disagreeing_axes", "raw_geo_source_sha256s", "raw_ena_response_sha256s", "raw_sra_response_sha256s", "raw_source_lines"])
    category_rows = [{"category": cat, "candidate_objects": category_candidate_counts[cat],
                      "objects_selected": category_selected_counts[cat], "unit_rows_reviewed": category_unit_counts[cat]}
                     for cat in sorted(category_candidate_counts)]
    write_tsv(output / "targeted_category_audit.tsv", category_rows,
              ["category", "candidate_objects", "objects_selected", "unit_rows_reviewed"])
    return {"random_gse_rows": len(gse_sample_rows), "random_and_targeted_unit_rows": len(audit_rows),
            "common_series_scope_rows": len(common_scope_rows),
            "common_series_scope_units_reviewed": len(common_scope_unit_ids),
            "targeted_categories": {r["category"]: {"candidate_objects": r["candidate_objects"],
                "objects_selected": r["objects_selected"], "unit_rows_reviewed": r["unit_rows_reviewed"]} for r in category_rows},
            "scientific_axis_disagreements": len(disagreements), "disagreements": disagreements[:50],
            "independent_science_review_result": "PASS" if not disagreements else "REVIEW_REQUIRED"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cohort", type=pathlib.Path, required=True)
    parser.add_argument("--stage-a-source-root", type=pathlib.Path, required=True)
    parser.add_argument("--geo-source-root", type=pathlib.Path, required=True)
    parser.add_argument("--archive-source-root", type=pathlib.Path, required=True)
    parser.add_argument("--sra-source-root", type=pathlib.Path, required=True,
                        help="stable official-source root that contains the SRA capture prefix")
    parser.add_argument("--sra-source-prefix", required=True,
                        help="source-root-relative path to the exact-SRX experiment XML capture")
    parser.add_argument("--reference", type=pathlib.Path, required=True)
    parser.add_argument("--prior-reference", type=pathlib.Path,
                        default=pathlib.Path(__file__).resolve().parent / "reference",
                        help="immutable returned reference used only to stratify correction review")
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    package_identity = verify_reference_package(args.reference)
    prior_identity = verify_reference_package(args.prior_reference)
    require(prior_identity["reference_manifest_sha256"] == PRIOR_REFERENCE_SHA256,
            "Returned diagnostic reference identity has changed")
    require(sha(args.cohort) == COHORT_SHA256, "Frozen Stage A cohort SHA-256 mismatch")
    cohort = tsv(args.cohort)
    require(len(cohort) == 1000 and len({r["gse_accession"] for r in cohort}) == 1000, "Frozen cohort identity/count mismatch")
    require(collections.Counter(r["stratum"] for r in cohort) == {"A": 500, "B": 500}, "Frozen A/B population mismatch")
    stage_a_manifest_path = args.stage_a_source_root / "family_soft_source_manifest.tsv"
    require(sha(stage_a_manifest_path) == STAGE_A_MANIFEST_SHA256, "Accepted Stage A source manifest identity mismatch")
    old_manifest = {r["gse_accession"]: r for r in tsv(stage_a_manifest_path)}
    for member in cohort:
        gse = member["gse_accession"]
        row = old_manifest[gse]
        raw = args.stage_a_source_root / row["raw_path"]
        require(row["source_sha256"] == member["source_sha256"] and raw.is_file() and sha(raw) == member["source_sha256"],
                f"Accepted Stage A source bytes differ for {gse}")
    raw, roster, ena_by_srx, source_counts = verify_raw_sources(args, cohort, args.reference)
    relations = tsv(args.reference / "relationship_evidence.tsv")
    sra_facts_by_srx, sra_counts = verify_sra_sources(args.reference, raw, relations,
                                                     args.sra_source_root, args.sra_source_prefix)
    common_scope_rows = verify_common_series_scope(args.reference, raw, ena_by_srx, sra_facts_by_srx)
    projections = reconstruct_projections(args.reference, raw, tsv(args.reference / "relationship_evidence.tsv"), ena_by_srx)
    evidence_counts = verify_evidence_references(args.reference, raw, args.geo_source_root, args.archive_source_root,
                                                ena_by_srx, sra_facts_by_srx, args.sra_source_prefix)
    require(not args.output.exists() or not any(args.output.iterdir()), "Verification output must be new or empty")
    args.output.mkdir(parents=True, exist_ok=True)
    science_audit = run_sampled_science_audit(args.reference, args.prior_reference, raw, ena_by_srx,
                                              sra_facts_by_srx, common_scope_rows, args.output)
    summary = {"result": science_audit["independent_science_review_result"], **package_identity,
               "cohort_sha256": COHORT_SHA256, "stage_a_manifest_sha256": STAGE_A_MANIFEST_SHA256,
               "stage_a_selected_raw_sources_reverified": 1000, "current_geo_accessions_reparsed": len(raw),
               "current_geo_roster_rows_rebuilt": len(roster), "source_counts": source_counts,
               "sra_source_counts": sra_counts, "projection_counts": projections, "evidence_counts": evidence_counts,
               "scientific_audit": science_audit, "prior_reference_manifest_sha256": PRIOR_REFERENCE_SHA256,
               "archive_request_manifest_sha256": sha(args.archive_source_root / "request_manifest.tsv"),
               "archive_request_journal_sha256": sha(args.archive_source_root / "request_journal.jsonl"),
               "current_geo_source_manifest_sha256": sha(args.geo_source_root / "source_manifest.tsv"),
               "current_geo_request_journal_sha256": sha(args.geo_source_root / "request_journal.jsonl")}
    (args.output / "verification_summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
