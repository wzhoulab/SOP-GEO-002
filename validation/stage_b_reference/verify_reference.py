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


COHORT_SHA256 = "0735b73ce01b3ace85f5fd78ba63dc665e37692cefdcd449277fed91e6857b36"
STAGE_A_MANIFEST_SHA256 = "f929ab8398b16f9564ff8aa2be4ecc3f12620b37e28c66ffcbb508ebda75c5d6"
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
                        r"\bscRNA(?:[\s-]?seq)?\b|\bsnRNA(?:[\s-]?seq)?\b|\bpseudobulk\b|\bpseudo[\s-]?bulk\b|"
                        r"\bDrop[\s-]?seq\b|\bGEM(?:s)?\b.{0,45}\b(?:cell|partition|encapsulat)|"
                        r"\b(?:cell|partition|encapsulat).{0,45}\bGEM(?:s)?\b|\b(?:cell[\s-]+barcodes?|barcoded[\s-]+cells?|cell[\s-]+identit\w*)\b|"
                        r"\b(?:Visium|Stereo[\s-]?seq|MERFISH|seqFISH|Slide[\s-]?seq|CosMx|Xenium|GeoMx)\b|"
                        r"\bspatial(?:ly)?[\s-]+(?:resolved|transcriptom\w*|gene[\s-]+expression)\b|"
                        r"\bin[\s-]+situ\s+(?:RNA|transcriptom\w*|sequenc\w*)\b", re.I)
AUDIT_BULK = re.compile(r"\bbulk[\s-]*(?:RNA(?:[\s-]?seq)?|transcriptom\w*|sequenc\w*|population|tissue|sample|library|assay)\b|"
                        r"\bwhole[\s-]+(?:tissue|organ|blood|cell[\s-]+population|population)\b|"
                        r"\bpopulation[\s-]+(?:level|based)[\s-]+(?:RNA|transcriptom\w*|sequenc\w*)\b", re.I)
AUDIT_EXTRACTION = re.compile(r"\b(?:total\s+|poly[\s-]?A\s+|mRNA\s+)?RNA\b.{0,100}\b(?:extract\w*|isolat\w*|purif\w*)\b|"
                             r"\b(?:extract\w*|isolat\w*|purif\w*)\b.{0,60}\b(?:total\s+|poly[\s-]?A\s+|mRNA\s+)?RNA\b", re.I)
AUDIT_MATERIAL = re.compile(r"\b(?:whole\s+)?(?:frozen\s+|fresh\s+|cultured\s+|primary\s+|bulk\s+)?"
                           r"(?:tissues?|organs?|blood|biops(?:y|ies)|tumou?r(?:s)?|cell\s+lines?|cell\s+cultures?|"
                           r"cultured\s+cells?|cells?\s+from\s+(?:a\s+)?(?:culture|line)|cell\s+populations?)\b", re.I)
AUDIT_RNA_TASK = re.compile(r"\bRNA[\s-]?seq(?:uencing)?\b|\btranscriptom\w*[\s-]+sequenc\w*\b|\bwhole[\s-]+transcriptom\w*\b", re.I)
AUDIT_NON_RNA = re.compile(r"\b(?:ChIP[\s-]?Seq|ATAC[\s-]?seq|Bisulfite[\s-]?Seq|WGS|WES|Hi[\s-]?C|MeDIP[\s-]?Seq|"
                          r"MBD[\s-]?Seq|DNase[\s-]?Hypersensitivity|MNase[\s-]?Seq|ChIA[\s-]?PET|FAIRE[\s-]?seq)\b", re.I)
AUDIT_SPECIAL = re.compile(r"\b(?:small[\s-]?RNA|miRNA|microRNA|ribosome[\s-]+profil\w*|ribosome[\s-]+footprint\w*|Ribo[\s-]?seq|"
                           r"nascent\s+RNA|4sU[\s-]?(?:label\w*|nascent)?|EU[\s-]?label\w*|CAGE[\s-]?seq|cap\s+analysis\s+gene\s+expression|"
                           r"3['′’]?\s*(?:end[\s-]?tag|tag[\s-]?seq|gene[\s-]+expression)|5['′’]?\s*(?:end[\s-]?tag|tag[\s-]?seq)|SAGE[\s-]?seq|"
                           r"amplicon(?:[\s-]?seq)?|targeted[\s-]+(?:RNA|transcript|gene|capture|panel)|gene[\s-]+panel|custom[\s-]+panel|"
                           r"hybrid[\s-]+capture|RACE[\s-]?seq|RT[\s-]?PCR|VDJ|V[\s-]?D[\s-]?J|TCR|BCR|CAR[\s-]?T|ADT|HTO|"
                           r"antibody[\s-]+derived[\s-]+tag|CITE[\s-]?seq|HLA[\s-]+typing|RIP[\s-]?seq|CLIP[\s-]?seq|eCLIP|"
                           r"affinity[\s-]+capture|proximity[\s-]+label\w*|protein[\s-]+binding|antibody[\s-]+capture|RBP[\s-]+binding|"
                           r"circRNA|circular\s+RNA|chemical[\s-]+label\w*|structure[\s-]+specific|enzymatic[\s-]+selection|"
                           r"synthetic[\s-]+RNA|reporter[\s-]+RNA|ChIP[\s-]?seq|ATAC[\s-]?seq|WGS|WES|whole[\s-]+(?:genome|exome)[\s-]+sequenc\w*|"
                           r"Hi[\s-]?C|Bisulfite[\s-]?Seq|MeDIP[\s-]?Seq|MBD[\s-]?Seq|DNase[\s-]+(?:hypersensitivity|seq)|MNase[\s-]?Seq|ChIA[\s-]?PET|FAIRE[\s-]?seq)\b", re.I)
AUDIT_SHORT_MODEL = re.compile(r"\b(?:Illumina\s+(?:Genome\s+Analyzer(?:\s+IIx?)?|HiScanSQ|HiSeq\s+\w+|MiSeq|MiniSeq|NextSeq\s+\w+|NovaSeq\s+\w+|iSeq\s+100)|"
                               r"BGISEQ[\s-]?500|DNBSEQ[\s-]?\w+|MGISEQ[\s-]?\w+|Ion\s+Torrent\s+(?:PGM|Proton|S5(?:\s+XL)?|Genexus))\b", re.I)
AUDIT_LONG_MODEL = re.compile(r"\b(?:Oxford\s+Nanopore|ONT\s+(?:MinION|GridION|PromethION)|MinION|GridION|PromethION|PacBio|Pacific\s+Biosciences|Sequel(?:\s+II)?|SMRT)\b", re.I)
AUDIT_ARRAY_MODEL = re.compile(r"\b(?:Affymetrix|GeneChip|microarray|Illumina\s+BeadChip|Infinium\s+(?:Human)?\s*Methylation|Agilent\s+SurePrint\s+G3)\b", re.I)
AUDIT_SHORT_TEXT = re.compile(r"\b(?:short[\s-]+read(?:s| sequencing)?|\d{1,3}\s*(?:bp|base)[\s-]+(?:single|paired)|PE\s*\d{2,3}|SE\s*\d{2,3})\b", re.I)
AUDIT_LONG_TEXT = re.compile(r"\b(?:long[\s-]+read(?:s| sequencing)?|ultra[\s-]+long|single[\s-]+molecule\s+long)\b", re.I)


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
        require(int(projected["distinct_srr_count"]) == len(runs), f"SRR projection differs for {srx}")
        require(int(projected["target_unit_count"]) == counts["TARGET"] and int(projected["non_target_unit_count"]) == counts["NON_TARGET"] and
                int(projected["unresolved_unit_count"]) == counts["UNRESOLVED"], f"SRX unit projections differ for {srx}")
    return {"gse_rows": len(gse_rows), "gsm_rows": len(gsm_rows), "srx_rows": len(srx_rows), "unit_rows": len(units),
            "unit_states": dict(collections.Counter(r["unit_state"] for r in units)),
            "gsm_states": dict(collections.Counter(r["gsm_state"] for r in gsm_rows)),
            "gse_states": dict(collections.Counter(r["gse_state"] for r in gse_rows)),
            "axis_states": {axis: dict(collections.Counter(r[axis + "_state"] for r in units)) for axis in ("observation", "transcriptome", "technology")}}


def verify_evidence_references(ref: pathlib.Path, current: dict, geo_source_root: pathlib.Path,
                               archive_source_root: pathlib.Path, ena_by_srx: dict) -> dict:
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
    units = {r["unit_id"]: r for r in tsv(ref / "unit_reference.tsv")}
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
        if system in {"GEO_SAMPLE", "GEO_SERIES_ATTRIBUTED"}:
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
            require(hashlib.sha256(evidence_key.encode("utf-8")).hexdigest() == row["source_record_id"],
                    f"GEO evidence record identity differs for {row['unit_id']}")
            raw_value = re.sub(r"\s+", " ", raw_record["value"]).strip()
            quoted = re.sub(r"\s+", " ", row["excerpt"]).strip()
            require(quoted and quoted in raw_value, f"GEO excerpt not found on cited raw source line for {row['unit_id']}")
        elif system == "ENA_READ_RUN":
            raw_record_pair = ena_by_line.get((row["source_path"], row["source_line_or_row"]))
            require(raw_record_pair is not None, f"ENA evidence source row missing for {row['unit_id']}")
            srx, raw_record = raw_record_pair
            require(srx == unit["unit_kind"] and row["source_field"] in ENA_FIELDS,
                    f"ENA evidence is not scoped to exact SRX/field for {row['unit_id']}")
            require(row["source_sha256"] == raw_record["_sha256"], f"ENA evidence hash differs for {row['unit_id']}")
            source_id = f"ENA:{row['source_sha256']}:{row['source_line_or_row']}:{raw_record['run_accession']}"
            require(row["source_record_id"] == source_id, f"ENA row identity differs for {row['unit_id']}")
            raw_value = re.sub(r"\s+", " ", raw_record[row["source_field"]]).strip()
            quoted = re.sub(r"\s+", " ", row["excerpt"]).strip()
            require(quoted and quoted in raw_value, f"ENA excerpt not found on cited response row for {row['unit_id']}")
        elif system == "DERIVED_REVIEW":
            paths = [p for p in row["source_path"].split(";") if p]
            hashes = [h for h in row["source_sha256"].split(";") if h]
            expected_hashes = set()
            for source_path in paths:
                if source_path.startswith("raw_family_soft/"):
                    gse = re.search(r"(GSE\d+)_family\.soft\.gz$", source_path).group(1)
                    expected_hashes.add(geo_manifest[gse]["source_sha256"])
                    require(source_path == geo_manifest[gse]["raw_path"], f"Derived GEO absence path differs for {row['unit_id']}")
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
            "scoped_absence_records_checked": sum(r["source_system"] == "DERIVED_REVIEW" for r in evidence)}


def normalized(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def audit_hit(pattern: re.Pattern, text: str) -> bool:
    """Second implementation of the frozen quote, negation, and history screen."""
    for match in pattern.finditer(text):
        start, end = match.span()
        left = max(text.rfind(mark, 0, start) for mark in (".", ";", "!", "?", "\n")) + 1
        candidates = [text.find(mark, end) for mark in (".", ";", "!", "?", "\n") if text.find(mark, end) >= 0]
        right = min(candidates) if candidates else len(text)
        sentence = text[left:right]
        if re.search(r"\b(?:previous(?:ly)?|prior|former(?:ly)?|historical(?:ly)?|earlier|previous study|prior work|as previously reported)\b", sentence, re.I):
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


def independent_axis_review(unit: dict, raw_gse: dict, ena_by_srx: dict,
                            srx_count: int) -> tuple[dict, list[str]]:
    """Reassess all three frozen axes from independently parsed raw values."""
    gse, gsm = unit["gse_accession"], unit["gsm_accession"]
    srx = unit["unit_kind"] if unit["unit_kind"] != "GSM_ONLY" else ""
    sample = raw_gse["samples"].get(gsm, {"fields": []})
    sample_rows = [{**row, "source": "SAMPLE"} for row in sample["fields"]]
    series_rows = attributed_series(raw_gse, gsm, srx, srx_count) if raw_gse else []
    ena_rows = ena_by_srx.get(srx, []) if srx else []

    observation_rows = [r for r in sample_rows if r["field"] in {
        "Sample_title", "Sample_source_name_ch1", "Sample_characteristics_ch1", "Sample_description",
        "Sample_molecule_ch1", "Sample_extract_protocol_ch1", "Sample_growth_protocol_ch1", "Sample_treatment_protocol_ch1",
        "Sample_organism_ch1"}] + series_rows
    bulk = any(r["field"] in {"Sample_source_name_ch1", "Sample_characteristics_ch1", "Sample_title", "Sample_description",
                               "Series_title", "Series_summary", "Series_overall_design"} and audit_hit(AUDIT_BULK, r["value"])
               for r in observation_rows)
    if not bulk:
        for r in observation_rows:
            if r["field"] not in {"Sample_extract_protocol_ch1", "Series_overall_design"}:
                continue
            if audit_hit(AUDIT_EXTRACTION, r["value"]) and audit_hit(AUDIT_MATERIAL, r["value"]) and not audit_hit(AUDIT_CELL, r["value"]):
                bulk = True
                break
    cell_resolved = any(audit_hit(AUDIT_CELL, r["value"]) for r in observation_rows)
    observation = "UNRESOLVED" if bulk and cell_resolved else "NON_TARGET" if cell_resolved else "TARGET" if bulk else "UNRESOLVED"

    task_geo_fields = {"Sample_title", "Sample_description", "Sample_molecule_ch1", "Sample_extract_protocol_ch1",
                       "Sample_growth_protocol_ch1", "Sample_treatment_protocol_ch1", "Sample_organism_ch1",
                       "Sample_library_strategy", "Sample_library_source", "Sample_library_selection"}
    tech_task_branch_fields = {"Sample_library_strategy", "Sample_library_source", "Sample_library_selection",
                               "Sample_molecule_ch1", "Sample_extract_protocol_ch1", "Sample_instrument_model",
                               "Sample_title", "Sample_description"}
    task_rows = []
    tech_geo_rows = []
    for row in sample_rows:
        field = row["field"]
        if field in task_geo_fields and not (srx_count > 1 and field in tech_task_branch_fields and
                                               not re.search(rf"(?<![A-Z0-9]){re.escape(srx)}(?!\d)", row["value"], re.I)):
            task_rows.append(row)
        if field in {"Sample_title", "Sample_description", "Sample_extract_protocol_ch1", "Sample_instrument_model"} and not (
                srx_count > 1 and field in tech_task_branch_fields and
                not re.search(rf"(?<![A-Z0-9]){re.escape(srx)}(?!\d)", row["value"], re.I)):
            tech_geo_rows.append(row)
    task_rows += series_rows
    ena_task_fields = {"experiment_title", "description", "library_strategy", "library_source", "library_selection",
                       "library_name", "library_construction_protocol"}
    for row in ena_rows:
        for field in ena_task_fields:
            if row.get(field):
                task_rows.append({"field": field, "value": row[field], "source": "ENA", "line": row["_line"]})
    strategy_positive = any(r["field"] in {"Sample_library_strategy", "library_strategy"} and
                            re.fullmatch(r"\s*RNA[\s-]?Seq(?:uencing)?\s*", r["value"], re.I) for r in task_rows)
    strategy_negative = any(r["field"] in {"Sample_library_strategy", "library_strategy"} and
                            audit_hit(AUDIT_NON_RNA, r["value"]) for r in task_rows)
    task_text_fields = {"Sample_title", "Sample_description", "experiment_title", "description", "Series_overall_design"}
    explicit_task = strategy_positive or any(r["field"] in task_text_fields and audit_hit(AUDIT_RNA_TASK, r["value"]) for r in task_rows)
    broad_prep = False
    special = False
    for r in task_rows:
        field, value = r["field"], r["value"]
        if field in {"Sample_library_selection", "library_selection"} and re.fullmatch(r"\s*(?:polyA|poly[\s-]?A|oligo[\s-]?dT|cDNA_oligo_dT)\s*", value, re.I):
            broad_prep = True
        if field == "Sample_molecule_ch1" and re.fullmatch(r"\s*(?:poly[\s-]?A\s+RNA|mRNA)\s*", value, re.I):
            broad_prep = True
        if field == "Sample_molecule_ch1" and re.fullmatch(r"\s*(?:genomic\s+DNA|DNA|protein|chromatin)\s*", value, re.I):
            strategy_negative = True
        prep_text_fields = {"library_construction_protocol", "Sample_extract_protocol_ch1", "Sample_description", "Sample_title",
                            "experiment_title", "description", "Series_overall_design", "library_strategy",
                            "Sample_library_strategy", "library_selection", "Sample_library_selection"}
        if field in prep_text_fields:
            if audit_hit(re.compile(r"\b(?:poly[\s-]?A(?:[\s-]+selection|[\s-]+enrich\w*)?|oligo[\s-]?dT(?:[\s-]+selection|[\s-]+capture)?|cDNA_oligo_dT)\b", re.I), value):
                broad_prep = True
            if audit_hit(re.compile(r"\b(?:rRNA|ribosomal\s+RNA)[\s-]+deplet\w*\b|\bRNase[\s-]?H\b|\bRibo[\s-]?Minus\b", re.I), value):
                broad_prep = True
            if audit_hit(re.compile(r"\bwhole[\s-]+transcriptom\w*[\s-]+(?:library|sequenc\w*)\b", re.I), value):
                broad_prep = True
            if audit_hit(AUDIT_SPECIAL, value):
                if not (re.search(r"RNase\s+R", value, re.I) and not re.search(r"circRNA|circular\s+RNA", value, re.I)):
                    special = True
            if field in {"library_selection", "Sample_library_selection"} and audit_hit(re.compile(r"\b(?:ChIP|antibody|MBD2|5-methylcytidine|CAGE|RACE|targeted-capture)\b", re.I), value):
                special = True
    if strategy_positive and strategy_negative or broad_prep and special:
        transcriptome = "UNRESOLVED"
    elif special or strategy_negative:
        transcriptome = "NON_TARGET"
    elif explicit_task and broad_prep:
        transcriptome = "TARGET"
    else:
        transcriptome = "UNRESOLVED"

    tech_geo_rows += series_rows
    tech_rows = list(tech_geo_rows)
    for row in ena_rows:
        for field in {"experiment_title", "description", "instrument_platform", "instrument_model", "library_construction_protocol"}:
            if row.get(field):
                tech_rows.append({"field": field, "value": row[field], "source": "ENA", "line": row["_line"]})
    models = []
    short_text = False
    long_text = False
    for row in tech_rows:
        if row["field"] in {"instrument_model", "Sample_instrument_model"} and row["value"].strip():
            short = bool(AUDIT_SHORT_MODEL.search(row["value"]))
            long = bool(AUDIT_LONG_MODEL.search(row["value"]))
            array = bool(AUDIT_ARRAY_MODEL.search(row["value"]))
            models.append("AMBIGUOUS" if short and long else "SHORT" if short else "LONG" if long else "ARRAY" if array else "UNKNOWN")
        if row["field"] in {"library_construction_protocol", "Sample_extract_protocol_ch1", "experiment_title", "description",
                             "Sample_title", "Sample_description"}:
            short_text |= audit_hit(AUDIT_SHORT_TEXT, row["value"])
            long_text |= audit_hit(AUDIT_LONG_TEXT, row["value"])
    short_models = any(x == "SHORT" for x in models)
    long_models = any(x == "LONG" for x in models)
    array_models = any(x == "ARRAY" for x in models)
    ambiguous_models = any(x in {"UNKNOWN", "AMBIGUOUS"} for x in models)
    if ((short_models and long_models) or (short_text and long_text) or (short_models and long_text) or
            (long_models and short_text) or (array_models and (short_models or long_models or short_text or long_text))):
        technology = "UNRESOLVED"
    elif array_models:
        technology = "NON_TARGET"
    elif long_models or long_text:
        technology = "NON_TARGET"
    elif short_models and not ambiguous_models:
        technology = "TARGET"
    elif short_text and not ambiguous_models:
        technology = "TARGET"
    else:
        technology = "UNRESOLVED"
    line_refs = []
    for row in sample_rows + series_rows:
        line_refs.append(f"GEO:{row['line']}")
    for row in ena_rows:
        line_refs.append(f"ENA:{row['_raw_path']}:{row['_line']}")
    source_hashes = sorted({raw_gse["samples"].get(gsm, {}).get("fields", [{}])[0].get("source_sha256", "")})
    source_hashes = [h for h in source_hashes if h]
    source_hashes.extend(sorted({r["_sha256"] for r in ena_rows}))
    return {"observation": observation, "transcriptome": transcriptome, "technology": technology}, sorted(set(line_refs))


def stable_unit_hash(unit: dict) -> str:
    srx = unit["unit_kind"]
    key = "\0".join((AUDIT_SEED, "UNIT", unit["gse_accession"], unit["gsm_accession"], srx))
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def stable_gsm_hash(gse: str, gsm: str) -> str:
    return hashlib.sha256("\0".join((AUDIT_SEED, "GSM", gse, gsm)).encode("utf-8")).hexdigest()


def add_review_item(selected: dict, unit_ids: list[str], category: str) -> None:
    for unit_id in unit_ids:
        selected.setdefault(unit_id, set()).add(category)


def run_sampled_science_audit(ref: pathlib.Path, current: dict, ena_by_srx: dict, output: pathlib.Path) -> dict:
    units = tsv(ref / "unit_reference.tsv")
    gsm_rows = tsv(ref / "gsm_reference.tsv")
    gse_rows = tsv(ref / "gse_reference.tsv")
    evidence = tsv(reference_evidence_path(ref))
    units_by_id = {r["unit_id"]: r for r in units}
    units_by_member: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    units_by_gse: dict[str, list[dict]] = collections.defaultdict(list)
    for unit in units:
        units_by_member[(unit["gse_accession"], unit["gsm_accession"])].append(unit)
        units_by_gse[unit["gse_accession"]].append(unit)
    gsm_by_key = {(r["gse_accession"], r["gsm_accession"]): r for r in gsm_rows}
    gse_by_id = {r["gse_accession"]: r for r in gse_rows}
    evidence_by_unit: dict[str, list[dict]] = collections.defaultdict(list)
    for row in evidence:
        evidence_by_unit[row["unit_id"]].append(row)

    unit_hashes = {u["unit_id"]: stable_unit_hash(u) for u in units}
    selected_units: dict[str, set[str]] = {}
    for label in ("A", "B"):
        for state in ("TARGET", "NON_TARGET", "UNRESOLVED"):
            candidates = [u for u in units if u["selection_label"] == label and u["unit_state"] == state]
            candidates.sort(key=lambda u: (unit_hashes[u["unit_id"]], u["gse_accession"], u["gsm_accession"], u["unit_kind"]))
            for unit in candidates[:30]:
                selected_units.setdefault(unit["unit_id"], set()).add(f"RANDOM_UNIT:{label}:{state}")

    category_candidate_counts = {}
    category_selected_counts = {}
    category_unit_counts = {}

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
        independent, raw_lines = independent_axis_review(unit, raw_gse, ena_by_srx, n_srx)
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
                           "reference_observation": unit["observation_state"], "independent_observation": independent["observation"],
                           "reference_transcriptome": unit["transcriptome_state"], "independent_transcriptome": independent["transcriptome"],
                           "reference_technology": unit["technology_state"], "independent_technology": independent["technology"],
                           "finding": finding, "disagreeing_axes": ";".join(axis_differences),
                           "raw_geo_source_sha256s": ";".join(geo_sha), "raw_ena_response_sha256s": ";".join(ena_sha),
                           "raw_source_lines": ";".join(raw_lines)})
    write_tsv(output / "unit_science_audit.tsv", audit_rows,
              ["unit_id", "gse_accession", "selection_label", "gsm_accession", "srx_accession", "unit_state",
               "review_categories", "reference_observation", "independent_observation", "reference_transcriptome",
               "independent_transcriptome", "reference_technology", "independent_technology", "finding",
               "disagreeing_axes", "raw_geo_source_sha256s", "raw_ena_response_sha256s", "raw_source_lines"])
    category_rows = [{"category": cat, "candidate_objects": category_candidate_counts[cat],
                      "objects_selected": category_selected_counts[cat], "unit_rows_reviewed": category_unit_counts[cat]}
                     for cat in sorted(category_candidate_counts)]
    write_tsv(output / "targeted_category_audit.tsv", category_rows,
              ["category", "candidate_objects", "objects_selected", "unit_rows_reviewed"])
    return {"random_gse_rows": len(gse_sample_rows), "random_and_targeted_unit_rows": len(audit_rows),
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
    parser.add_argument("--reference", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    package_identity = verify_reference_package(args.reference)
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
    projections = reconstruct_projections(args.reference, raw, tsv(args.reference / "relationship_evidence.tsv"), ena_by_srx)
    evidence_counts = verify_evidence_references(args.reference, raw, args.geo_source_root, args.archive_source_root, ena_by_srx)
    require(not args.output.exists() or not any(args.output.iterdir()), "Verification output must be new or empty")
    args.output.mkdir(parents=True, exist_ok=True)
    science_audit = run_sampled_science_audit(args.reference, raw, ena_by_srx, args.output)
    summary = {"result": science_audit["independent_science_review_result"], **package_identity,
               "cohort_sha256": COHORT_SHA256, "stage_a_manifest_sha256": STAGE_A_MANIFEST_SHA256,
               "stage_a_selected_raw_sources_reverified": 1000, "current_geo_accessions_reparsed": len(raw),
               "current_geo_roster_rows_rebuilt": len(roster), "source_counts": source_counts,
               "projection_counts": projections, "evidence_counts": evidence_counts,
               "scientific_audit": science_audit,
               "archive_request_manifest_sha256": sha(args.archive_source_root / "request_manifest.tsv"),
               "archive_request_journal_sha256": sha(args.archive_source_root / "request_journal.jsonl"),
               "current_geo_source_manifest_sha256": sha(args.geo_source_root / "source_manifest.tsv"),
               "current_geo_request_journal_sha256": sha(args.geo_source_root / "request_journal.jsonl")}
    (args.output / "verification_summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
