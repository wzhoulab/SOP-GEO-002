#!/usr/bin/env python3
"""Freeze Issue #25's execution order and original GEO-003 record positions."""
import collections
import csv
import hashlib
import io
import json
import pathlib
import subprocess
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
BASELINE = '792ec95625a167db1e30f7c46b415f9c048e1fea'
DURABLE_COMMIT = 'c67e950ec299fa626acc23181ebde58a4bb7aec4'
DURABLE_SHA = 'efb03378c822169bfcd089bc0c919657661734e91227175049b20d1a39283678'
DURABLE_BLOB = '1a35da4d1115919c164a7c27cb2b32b74027023c'

def git(repository, *args):
    return subprocess.check_output(['git', '-C', str(repository), *args])

def table(data):
    return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig')), delimiter='\t'))

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--geo003', required=True, type=pathlib.Path)
    args = parser.parse_args()
    existing = HERE / 'integrity.json'
    if existing.exists() and json.loads(existing.read_text()).get('cohort_frozen_utc'):
        raise ValueError('Cohort already frozen; reuse its identity without resetting subsequent evidence freezes')
    repository = HERE.parent
    original = git(repository, 'show', BASELINE + ':validation/stage_d/survey_roster_scope.tsv')
    historical = json.loads(git(repository, 'show', BASELINE + ':validation/stage_d/roster_integrity.json'))
    durable = git(args.geo003, 'show', DURABLE_COMMIT + ':validation/joint_survey_datasets.tsv')
    assert digest(durable) == DURABLE_SHA
    assert git(args.geo003, 'rev-parse', DURABLE_COMMIT + ':validation/joint_survey_datasets.tsv').decode().strip() == DURABLE_BLOB
    durable_rows = table(durable)
    positions = {('stage' + row['stage'], row['gse_accession']): row['source_record_index'] for row in durable_rows}
    assert len(positions) == len(durable_rows) == 1000
    accepted = []
    source_records = []
    for source in historical['roster_sources']:
        data = git(args.geo003, 'show', source['accepted_commit'] + ':' + source['accepted_path'])
        assert digest(data) == source['accepted_sha256']
        rows = table(data)
        assert len(rows) == source['package_gse']
        accepted.extend((source['stage'], str(i), row['gse_accession']) for i, row in enumerate(rows, 1))
        source_records.append({key: source[key] for key in ('stage', 'accepted_commit', 'accepted_path', 'accepted_sha256')})
    assert accepted == [('stage' + row['stage'], row['source_record_index'], row['gse_accession']) for row in durable_rows]
    roster = table(original)
    assert len(roster) == len({row['gse_accession'] for row in roster}) == 1000
    assert {(row['survey_stage'], row['gse_accession']) for row in roster} == set(positions)
    assert collections.Counter(row['survey_stage'] for row in roster) == {'stage0': 100, 'stage1': 500, 'stage2': 400}
    output = HERE / 'cohort_manifest.tsv'
    with output.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['execution_index', 'survey_stage', 'source_record_index', 'gse_accession'], delimiter='\t', lineterminator='\n')
        writer.writeheader()
        for index, row in enumerate(roster, 1):
            writer.writerow(dict(execution_index=index, survey_stage=row['survey_stage'], source_record_index=positions[(row['survey_stage'], row['gse_accession'])], gse_accession=row['gse_accession']))
    integrity = {
        'stage_contract': 'https://github.com/wzhoulab/SOP-GEO-002/issues/25#issuecomment-6007666897',
        'formal_source_commit': BASELINE,
        'formal_archive_sha256': '906245023b9afa3741b63d68302b3432f517e20502fd667ed7b1a4d15dbdacbf',
        'formal_release_identity': '9a0ed8adc392c1c7dadd76b7e5fa201c7f9ea8c431c6a65f95dcbc3f14ce3b8b',
        'benedict_review_commit': 'bdc993d624fc052fb144f04f9a4b08cbd2f03c2b',
        'specification_version': '1.0',
        'cohort_frozen_utc': datetime.now(timezone.utc).isoformat(),
        'cohort_manifest_sha256': digest(output.read_bytes()),
        'cohort_rows': 1000, 'unique_gse': 1000, 'cross_stage_overlap': 0,
        'stage_counts': {'stage0': 100, 'stage1': 500, 'stage2': 400},
        'execution_order': 'exact v1.6.0 survey_roster_scope.tsv row order; original GEO-003 record position retained independently',
        'historical_execution_roster_sha256': digest(original),
        'historical_integrity_record_sha256': digest(git(repository, 'show', BASELINE + ':validation/stage_d/roster_integrity.json')),
        'durable_roster': dict(historical['durable_joint_roster']),
        'accepted_roster_sources': source_records,
        'read_file_transfers_authorized': 0,
    }
    (HERE / 'integrity.json').write_text(json.dumps(integrity, indent=2, sort_keys=True) + '\n')
    print(json.dumps({key: integrity[key] for key in ('cohort_manifest_sha256', 'cohort_rows', 'stage_counts', 'cross_stage_overlap')}))

if __name__ == '__main__':
    main()
