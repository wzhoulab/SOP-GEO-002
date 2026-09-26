#!/usr/bin/env python3
"""Bind all 1,000 survey inputs to the supplied packages and accepted locks."""

import collections
import csv
import hashlib
import io
import json
import pathlib
import stat
import subprocess
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SURVEY = ROOT / 'SOP-GEO-003'
TRANSFER = ROOT / 'GEO002_Short_Read_Survey_Transfer_20260917.zip'
REVIEW = ROOT / 'GEO002_GEO003_Stage2_Focused_Repair_Review_20260917.zip'
DURABLE_ROSTER = ROOT / 'GEO002_StageD_Raw/survey_inputs/GEO003_joint_survey_datasets_c67e950.tsv'
DURABLE_COMMIT = 'c67e950ec299fa626acc23181ebde58a4bb7aec4'
DURABLE_SHA256 = 'efb03378c822169bfcd089bc0c919657661734e91227175049b20d1a39283678'
DURABLE_GIT_BLOB = '1a35da4d1115919c164a7c27cb2b32b74027023c'
STAGE1 = 'ef3353556b6396f62b7a233ed726c1ce2602d7b1'
STAGE2 = '20bcbe69fb6e5855935da3d2d74d0012ccc8cb4f'
SOURCES = (
    ('stage0', STAGE2, 'validation/stage1_startup/stage0-rules-1.2.1/data/locked_gse.tsv'),
    ('stage1', STAGE1, 'stage1/data/locked_gse.tsv'),
    ('stage2', STAGE2, 'stage2/data/locked_gse.tsv'),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def committed(commit, path):
    return subprocess.check_output(['git', '-C', str(SURVEY), 'show', f'{commit}:{path}'])


def table(data):
    return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig')), delimiter='\t'))


def verify_zip_paths(package):
    for info in package.infolist():
        path = pathlib.PurePosixPath(info.filename)
        mode = stat.S_IFMT(info.external_attr >> 16)
        if (not path.parts or path.is_absolute() or '..' in path.parts or
            '\\' in info.filename or ':' in path.parts[0] or mode == stat.S_IFLNK):
            raise RuntimeError('Unsafe supplied ZIP member: ' + info.filename)


def main():
    transfer_bytes, review_bytes = TRANSFER.read_bytes(), REVIEW.read_bytes()
    sidecar = (ROOT / (REVIEW.name + '.sha256')).read_text().split()
    if sidecar != [sha(review_bytes), REVIEW.name]:
        raise RuntimeError('Stage 2 review archive sidecar does not match')
    with zipfile.ZipFile(TRANSFER) as package:
        verify_zip_paths(package)
        if package.testzip() is not None:
            raise RuntimeError('Transfer ZIP CRC failure')
        transferred = {stage: json.loads(package.read(f'Stage{stage[-1]}_Lock_Identity.json'))
                       for stage in ('stage0', 'stage1')}
        transfer_manifest = json.loads(package.read('MANIFEST.json'))
        for item in transfer_manifest['files']:
            data = package.read(item['path'])
            if len(data) != item['bytes'] or sha(data) != item['sha256']:
                raise RuntimeError('Transfer member mismatch: ' + item['path'])
        index_bytes = package.read('Stage2_GEO002_Case_Index.json')
        old_product_bytes = package.read('GEO002_Five_Actual_Runs_and_v120_Function_Comparison.json')
        boundary_bytes = package.read('Stage2_Additional_Boundary_Locations.json')
    with zipfile.ZipFile(REVIEW) as package:
        verify_zip_paths(package)
        if package.testzip() is not None:
            raise RuntimeError('Stage 2 review ZIP CRC failure')
        stage2_bytes = package.read('stage2/data/locked_gse.tsv')
        review_manifest = json.loads(package.read('REVIEW_MANIFEST.json'))
        for item in review_manifest:
            data = package.read(item['path'])
            if len(data) != item['bytes'] or sha(data) != item['sha256']:
                raise RuntimeError('Stage 2 review member mismatch: ' + item['path'])
        summary_bytes = package.read('stage2/data/gse_review_summary.tsv')
        contexts_bytes = package.read('stage2/validation/web_repair/review_contexts.jsonl')
    index = json.loads(index_bytes)
    short_index = {item['gse'] for item in index['cases']}
    old_product_context = {item['gse_accession'] for item in
                           json.loads(old_product_bytes)['historical_run_records']}
    boundary_context = {item['gse'] for item in json.loads(boundary_bytes)['cases']}
    if len(short_index) != 288:
        raise RuntimeError('Transfer short index count differs from its manifest')
    historical_context_count = collections.Counter(json.loads(line)['gse']
                                                   for line in contexts_bytes.splitlines())
    historical_summary = {row['gse_accession']: row for row in table(summary_bytes)}
    if len(historical_summary) != 400:
        raise RuntimeError('Review summary must account for all Stage 2 GSEs')
    for gse, count in historical_context_count.items():
        if count != int(historical_summary[gse]['classification_memberships']):
            raise RuntimeError('Historical final member context is incomplete for ' + gse)
    outputs, source_records, seen = [], [], set()
    for stage, commit, path in SOURCES:
        accepted_bytes = committed(commit, path)
        accepted_rows = table(accepted_bytes)
        package_rows = (transferred[stage]['records'] if stage in transferred else table(stage2_bytes))
        accepted_gses = {row['gse_accession'] for row in accepted_rows}
        package_gses = {row['gse_accession'] for row in package_rows}
        expected = {'stage0': 100, 'stage1': 500, 'stage2': 400}[stage]
        if len(package_rows) != expected or len(package_gses) != expected or accepted_gses != package_gses:
            raise RuntimeError(stage + ': package and accepted locked identities differ')
        accepted_by_gse = {row['gse_accession']: row for row in accepted_rows}
        for row in package_rows:
            if any(accepted_by_gse[row['gse_accession']].get(key) != value
                   for key, value in row.items()):
                raise RuntimeError(stage + ': packaged lock fact differs from accepted Git: ' +
                                   row['gse_accession'])
        if stage == 'stage2' and accepted_bytes != stage2_bytes:
            raise RuntimeError('Stage 2 packaged roster bytes differ from accepted Git object')
        source_records.append({'stage': stage, 'accepted_commit': commit, 'accepted_path': path,
                               'accepted_sha256': sha(accepted_bytes), 'package_gse': len(package_gses),
                               'package_member': (f'Stage{stage[-1]}_Lock_Identity.json' if stage != 'stage2'
                                                  else 'stage2/data/locked_gse.tsv')})
        for row in package_rows:
            gse = row['gse_accession']
            if gse in seen:
                raise RuntimeError('Duplicate GSE across accepted survey stages: ' + gse)
            seen.add(gse)
            baseline = ('FINAL_MEMBER_CONTEXT_COMPLETE' if gse in historical_context_count else
                        'STAGE2_AGGREGATE_ONLY' if stage == 'stage2' else
                        'HISTORICAL_FINAL_MEMBER_BASELINE_MISSING')
            hint = ('STAGE2_SHORT_INDEX' if gse in short_index else
                    'STAGE0_LOCKED_SHORT_TARGET' if stage == 'stage0' and
                    'short' in json.loads(row['locked_target_technologies']) else 'NO_SHORT_INDEX_HINT')
            outputs.append({'survey_stage': stage, 'gse_accession': gse,
                            'survey_input_state': 'REIDENTIFY_WITH_INSTALLED_PRODUCT',
                            'historical_scope_hint': hint, 'historical_comparison_basis': baseline,
                            'historical_old_product_context': 'TRUE' if gse in old_product_context else 'FALSE',
                            'historical_boundary_context': 'TRUE' if gse in boundary_context else 'FALSE',
                            'accepted_source_commit': commit, 'accepted_roster_path': path})
    if len(seen) != 1000 or (short_index | old_product_context | boundary_context) - seen:
        raise RuntimeError('Survey union or short index contains unmatched identities')
    durable_bytes = DURABLE_ROSTER.read_bytes()
    if sha(durable_bytes) != DURABLE_SHA256:
        raise RuntimeError('Pinned GEO-003 durable roster bytes differ')
    if subprocess.check_output(['git', 'hash-object', str(DURABLE_ROSTER)]).decode().strip() != DURABLE_GIT_BLOB:
        raise RuntimeError('Pinned GEO-003 durable roster Git blob differs')
    durable_rows = table(durable_bytes)
    durable_pairs = [(row['stage'], row['source_record_index'], row['gse_accession'])
                     for row in durable_rows]
    expected_pairs = [(stage[-1], str(index), row['gse_accession'])
                      for stage, _commit, _path in SOURCES
                      for index, row in enumerate(
                          transferred[stage]['records'] if stage in transferred else table(stage2_bytes),
                          start=1)]
    if len(durable_pairs) != 1000 or durable_pairs != expected_pairs:
        raise RuntimeError('Pinned GEO-003 durable roster differs from original stage records')
    outputs.sort(key=lambda row: (int(row['survey_stage'][-1]), row['gse_accession']))
    with (HERE / 'survey_roster_scope.tsv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(outputs[0]), delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(outputs)
    summary = {'survey_input_gse': 1000, 'unique_across_stages': True,
               'roster_sources': source_records,
               'durable_joint_roster': {
                   'source_repository': 'wzhoulab/SOP-GEO-003',
                   'source_commit': DURABLE_COMMIT,
                   'source_path': 'validation/joint_survey_datasets.tsv',
                   'source_git_blob': DURABLE_GIT_BLOB,
                   'sha256': sha(durable_bytes),
                   'gse': len(durable_pairs),
                   'comparison': 'stage, original source record index, and GSE match both supplied archives'},
               'supplied_packages': [
                   {'path': TRANSFER.name, 'sha256': sha(transfer_bytes), 'manifest_members': len(transfer_manifest['files'])},
                   {'path': REVIEW.name, 'sha256': sha(review_bytes), 'sidecar_verified': True,
                    'manifest_members': len(review_manifest)}],
               'zip_member_paths_safe': True,
               'historical_short_index': {'path': 'Stage2_GEO002_Case_Index.json',
                                          'sha256': sha(index_bytes), 'gse': len(short_index),
                                          'role': 'historical hint only; not final scope'},
               'historical_old_product_context': {'path': 'GEO002_Five_Actual_Runs_and_v120_Function_Comparison.json',
                                                  'sha256': sha(old_product_bytes),
                                                  'gse': len(old_product_context),
                                                  'role': 'old actual-run/function context, not final scientific baseline'},
               'historical_boundary_context': {'path': 'Stage2_Additional_Boundary_Locations.json',
                                               'sha256': sha(boundary_bytes), 'gse': len(boundary_context),
                                               'role': 'discussion pointers, not final classification'},
               'historical_final_member_context': {'path': 'stage2/validation/web_repair/review_contexts.jsonl',
                                                   'sha256': sha(contexts_bytes),
                                                   'gse_with_complete_final_member_context': len(historical_context_count),
                                                   'member_rows': sum(historical_context_count.values())},
               'historical_stage2_aggregate': {'path': 'stage2/data/gse_review_summary.tsv',
                                                'sha256': sha(summary_bytes), 'gse': len(historical_summary)},
               'comparison_basis_counts': dict(collections.Counter(x['historical_comparison_basis'] for x in outputs)),
               'scope_rule': 'All 1,000 locked GSEs are live product inputs. Historical gaps limit comparison, not execution.'}
    (HERE / 'roster_integrity.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
    print(summary['comparison_basis_counts'])


if __name__ == '__main__':
    main()
