#!/usr/bin/env python3
"""Bind independent source reviews to exact inputs and freeze before comparison.

This validates and records adjudications; it does not import or invoke the
product classifier. Unreviewed records never become scientific UNRESOLVED
answers merely to complete the roster.
"""
import argparse
import csv
import collections
import gzip
import hashlib
import json
import pathlib
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
FIELDS = ['gse_accession', 'gsm_accession', 'srx_accession',
          'observation_judgment', 'task_judgment', 'technology_judgment',
          'reference_target_state', 'reference_reason', 'adjudication_method',
          'source_review_note', 'source_completeness_limitation',
          'reference_input_sha256', 'source_evidence_refs']
OBSERVATION_STATES = {'BULK', 'SINGLE_CELL', 'SINGLE_NUCLEUS', 'SPATIAL', 'UNKNOWN', 'CONFLICT'}
TASK_STATES = {'CONVENTIONAL_TRANSCRIPTOME', 'AFFINITY_CAPTURE_RNA', 'SMALL_RNA', 'RIBOSOME_RNA', 'END_TAG_RNA', 'DNA_ASSAY', 'LIMITED_PANEL_RNA',
               'TARGETED_AMPLICON', 'SYNTHETIC_CONTROL', 'CIRCULAR_RNA', 'CHEMICAL_ENZYMATIC_RNA', 'UNKNOWN', 'CONFLICT'}
TECHNOLOGY_STATES = {'SHORT', 'LONG', 'NON_SEQUENCING', 'UNKNOWN', 'CONFLICT'}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def input_sha(record):
    return sha(json.dumps(record, ensure_ascii=False, sort_keys=True).encode())

def key(record):
    return tuple(record[field] for field in FIELDS[:3])

def check_answer(answer):
    axes = (answer['observation_judgment'], answer['task_judgment'], answer['technology_judgment'])
    if any(value not in allowed for value, allowed in zip(axes, (OBSERVATION_STATES, TASK_STATES, TECHNOLOGY_STATES))):
        raise ValueError('Invalid independent axis label: ' + str(key(answer)))
    target = answer['reference_target_state']
    if target not in ('TARGET', 'NON_TARGET', 'UNRESOLVED'):
        raise ValueError('Invalid reference state: ' + str(key(answer)))
    if target == 'TARGET' and axes != ('BULK', 'CONVENTIONAL_TRANSCRIPTOME', 'SHORT'):
        raise ValueError('TARGET lacks three independent positive axes: ' + str(key(answer)))
    negative = (axes[0] in ('SINGLE_CELL', 'SINGLE_NUCLEUS', 'SPATIAL') or
                axes[1] not in ('CONVENTIONAL_TRANSCRIPTOME', 'UNKNOWN', 'CONFLICT') or
                axes[2] in ('LONG', 'NON_SEQUENCING'))
    if target == 'NON_TARGET' and not negative:
        raise ValueError('NON_TARGET lacks explicit exclusion evidence: ' + str(key(answer)))
    if not answer['source_review_note'] or not answer['reference_reason']:
        raise ValueError('Missing source adjudication rationale: ' + str(key(answer)))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', required=True, type=pathlib.Path)
    parser.add_argument('--adjudications', required=True, type=pathlib.Path)
    parser.add_argument('--source-accounting', required=True, type=pathlib.Path)
    parser.add_argument('--freeze', action='store_true')
    args = parser.parse_args()
    integrity_path = HERE / 'integrity.json'
    integrity = json.loads(integrity_path.read_text())
    output = HERE / 'reference_member_answers.tsv'
    if integrity.get('reference_frozen_utc'):
        raise ValueError('Reference already frozen; do not overwrite its identity')
    records = [json.loads(line) for line in args.inputs.read_text().splitlines()]
    with args.adjudications.open(newline='') as handle:
        answers = list(csv.DictReader(handle, delimiter='\t'))
    inputs_by_key = {key(record): record for record in records}
    answers_by_key = {key(answer): answer for answer in answers}
    if len(inputs_by_key) != len(records) or len(answers_by_key) != len(answers):
        raise ValueError('Duplicate independent reference member identity')
    missing = set(inputs_by_key) - set(answers_by_key)
    extra = set(answers_by_key) - set(inputs_by_key)
    if missing or extra:
        raise ValueError(f'Incomplete independent review: {len(missing)} missing, {len(extra)} unmatched; first missing={sorted(missing)[:3]}')
    accounting = json.loads(args.source_accounting.read_text())
    if len({row['gse_accession'] for row in accounting}) != len(accounting):
        raise ValueError('Duplicate source-accounting GSE')
    with (HERE / 'cohort_manifest.tsv').open(newline='') as handle:
        cohort = list(csv.DictReader(handle, delimiter='\t'))
    if sha((HERE / 'cohort_manifest.tsv').read_bytes()) != integrity['cohort_manifest_sha256']:
        raise ValueError('Frozen cohort checksum mismatch')
    expected_gses = {row['gse_accession'] for row in cohort}
    accounted = {row['gse_accession'] for row in accounting}
    if accounted - expected_gses or {record['gse_accession'] for record in records} - accounted:
        raise ValueError('Independent source inputs contain an unmatched GSE')
    if args.freeze and accounted != expected_gses:
        raise ValueError('Cannot freeze reference before all 1,000 GSE source states are accounted for')
    relationship_counts = collections.Counter(record['gse_accession'] for record in records)
    gsm_sets = collections.defaultdict(set)
    for record in records:
        gsm_sets[record['gse_accession']].add(record['gsm_accession'])
    for source in accounting:
        gse = source['gse_accession']
        if relationship_counts[gse] != source.get('reference_member_relationships', 0):
            raise ValueError('Reference relationship count differs from source accounting: ' + gse)
        if source.get('geo_roster_count') is not None and len(gsm_sets[gse]) != source['geo_roster_count']:
            raise ValueError('Reference GSM set differs from complete GEO roster count: ' + gse)
        if not relationship_counts[gse] and not source.get('limitation'):
            raise ValueError('Empty reference source state requires an explicit limitation: ' + gse)
    rows = []
    for record in records:
        answer = answers_by_key[key(record)]
        if answer['reference_input_sha256'] != input_sha(record):
            raise ValueError('Source review input identity changed: ' + str(key(record)))
        check_answer(answer)
        source_records = [record['geo_source']] + record['official_experiment_facts'] + record['official_run_context']
        refs = sorted({source['source_path'] + '#' + source['response_sha256'] for source in source_records})
        limitations = sorted({source['limitation'] for source in record['source_limitations']})
        if not record['srx_accession']:
            limitations.append('NO_EXPLICIT_EXPERIMENT_RELATIONSHIP_IN_RETAINED_SOURCES')
        elif not record['official_experiment_facts']:
            limitations.append('LINKED_EXPERIMENT_LIBRARY_XML_NOT_RETAINED')
        rows.append(dict(answer, source_evidence_refs=';'.join(refs), source_completeness_limitation=';'.join(limitations)))
    with output.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    # Retain the exact sanitized source facts used by each review, including
    # response identities and retrieval context, rather than only local paths.
    # Deterministic compression keeps the complete current evidence compact.
    evidence = HERE / 'reference_evidence.jsonl.gz'
    evidence.write_bytes(gzip.compress(args.inputs.read_bytes(), mtime=0))
    source_accounting = HERE / 'reference_source_accounting.json'
    source_accounting.write_bytes(args.source_accounting.read_bytes())
    if args.freeze:
        integrity.update(reference_frozen_utc=datetime.now(timezone.utc).isoformat(),
                         reference_member_answers_sha256=sha(output.read_bytes()),
                         reference_inputs_sha256=sha(args.inputs.read_bytes()),
                         reference_adjudications_sha256=sha(args.adjudications.read_bytes()),
                         reference_source_accounting_sha256=sha(args.source_accounting.read_bytes()),
                         reference_evidence_archive_sha256=sha(evidence.read_bytes()),
                         reference_member_rows=len(rows), reference_gse_accounted=len(accounting))
        integrity_path.write_text(json.dumps(integrity, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'reference_rows': len(rows), 'gse_accounted': len(accounting),
                      'frozen': args.freeze, 'reference_sha256': sha(output.read_bytes())}))

if __name__ == '__main__':
    main()
