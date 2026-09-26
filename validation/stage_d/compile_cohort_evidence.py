#!/usr/bin/env python3
"""Project retained installed-entry records into compact Stage D review tables."""

import collections
import csv
import hashlib
import io
import json
import os
import pathlib
import tarfile
import urllib.parse
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REVIEW = ROOT / 'GEO002_GEO003_Stage2_Focused_Repair_Review_20260917.zip'
EXECUTIONS = ('cohort_execution.tsv', 'cohort_execution_remaining.tsv',
              'focused_rechecks.tsv', 'focused_large_rechecks.tsv',
              'focused_huge_rechecks.tsv')
MEMBER_FIELDS = ('gse_accession', 'gsm_accession', 'srx_accession', 'assessment_basis',
                 'preliminary_eligibility_state', 'preliminary_technology_state',
                 'final_assay_eligibility_state', 'scope_disposition', 'identity_state',
                 'availability_state', 'selection_state', 'approval_states', 'reason_codes',
                 'linked_srr_accessions', 'approved_srr_accessions',
                 'observation_state', 'task_state', 'task_category', 'technology_state',
                 'read_class', 'disposition', 'target', 'cited_official_source_files', 'source_evidence_state',
                 'cited_official_source_paths',
                 'geo_retrieval_utc', 'release_identity', 'raw_archive_sha256')
FILE_FIELDS = ('gse_accession', 'gsm_accession', 'srx_accession', 'srr_accession', 'layout',
               'mate_role', 'file_url', 'access_method', 'declared_bytes', 'declared_md5',
               'reference_state', 'release_identity', 'raw_archive_sha256')
COMPARISON_FIELDS = ('gse_accession', 'gsm_accession', 'srx_accession', 'historical_context_line', 'historical_observation',
                     'historical_task', 'historical_task_category', 'historical_technology',
                     'historical_read_class', 'historical_disposition', 'historical_target',
                     'current_observation', 'current_task', 'current_task_category',
                     'current_technology', 'current_read_class', 'current_disposition', 'current_target',
                     'relationship_state', 'comparison_state', 'release_identity',
                     'raw_archive_sha256')


def read_tsv(path):
    if not path.is_file():
        return []
    with path.open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle, delimiter='\t'))


def write_tsv(path, fields, rows):
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter='\t', lineterminator='\n',
                                extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def sha_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def archive_path(reference):
    path = pathlib.Path(reference)
    return path if path.is_absolute() else HERE.parents[1] / path


def portable_archive_reference(reference):
    return os.path.relpath(archive_path(reference), HERE.parents[1])


def product_records(archive):
    with tarfile.open(archive, 'r:gz') as handle:
        members = {path.name.split('/', 1)[1]: path for path in handle.getmembers()
                   if path.isfile() and '/' in path.name}
        read_suffixes = ('.fastq', '.fastq.gz', '.fq', '.fq.gz', '.sra')
        if any(name.startswith('02_fastq/') or name.lower().endswith(read_suffixes)
               for name in members):
            raise RuntimeError(str(archive) + ': cohort archive contains read-file content')
        def table(relative, delimiter='\t'):
            member = members.get(relative)
            if member is None:
                return []
            data = handle.extractfile(member).read().decode('utf-8-sig')
            return list(csv.DictReader(io.StringIO(data), delimiter=delimiter))
        records = {name: table(name, ',' if name.endswith('.csv') else '\t') for name in (
            '01_metadata/discovery_summary.tsv',
            '01_metadata/sample_metadata.tsv',
            '01_metadata/identity_summary.tsv',
            '01_metadata/identity_evidence.tsv',
            '01_metadata/accession_manifest.tsv',
            'work/metadata-validation/metadata_validation_summary.tsv',
            'work/metadata-validation/preflight/samplesheet/samplesheet.csv')}
        records['_source_files'] = {name for name in members if name.startswith('01_metadata/source/')}
        return records


def one(records, name):
    rows = records[name]
    return rows[0] if len(rows) == 1 else {}


def historical_contexts():
    with zipfile.ZipFile(REVIEW) as package:
        data = package.read('stage2/validation/web_repair/review_contexts.jsonl')
        summary = {row['gse_accession']: row for row in
                   csv.DictReader(io.StringIO(package.read('stage2/data/gse_review_summary.tsv').decode()),
                                  delimiter='\t')}
    by_gse = collections.defaultdict(list)
    for line_number, line in enumerate(data.splitlines(), start=1):
        context = json.loads(line)
        classification = context['classification']
        if not isinstance(classification.get('target'), bool):
            raise RuntimeError('Historical final member target is not a Boolean')
        by_gse[context['gse']].append({
            'gse_accession': context['gse'], 'gsm_accession': context['gsm'],
            'srx_accession': context['object_id'],
            'historical_context_line': line_number,
            'historical_observation': classification['observation']['state'],
            'historical_task': classification['task']['state'],
            'historical_task_category': classification['task'].get('category', ''),
            'historical_technology': classification['technology']['state'],
            'historical_read_class': classification['technology'].get('read_class', ''),
            'historical_disposition': classification.get('disposition', ''),
            'historical_target': str(bool(classification['target'])).upper()})
    return by_gse, summary


def classification(raw_value, expected_id, source_files):
    try:
        value = json.loads(raw_value)
        if value['object_id'] != expected_id:
            raise ValueError('supporting evidence has a different member identity')
        if not isinstance(value.get('target'), bool):
            raise ValueError('supporting evidence target is not a Boolean')
        cited = set()
        for axis in ('observation', 'task', 'technology'):
            for item in value[axis].get('evidence', []):
                if not item.get('source') or item['source'] == 'UNATTRIBUTED_IMPLEMENTATION_ERROR':
                    raise ValueError('supporting evidence has no attributed source')
                paths = item.get('evidence_paths', [])
                if not paths:
                    raise ValueError('supporting evidence has no retained source path')
                for path in paths:
                    if '01_metadata/' + path not in source_files:
                        raise ValueError('supporting evidence source file is absent: ' + path)
                    cited.add(path)
        return {'observation_state': value['observation']['state'],
                'task_state': value['task']['state'],
                'task_category': value['task'].get('category', ''),
                'technology_state': value['technology']['state'],
                'read_class': value['technology'].get('read_class', ''),
                'disposition': value.get('disposition', ''),
                'target': str(bool(value['target'])).upper(),
                'cited_official_source_files': len(cited),
                'cited_official_source_paths': ';'.join(sorted(cited)),
                'source_evidence_state': 'CITED_SOURCE_RETAINED' if cited else 'NO_CITED_SOURCE'}
    except (KeyError, ValueError, TypeError) as error:
        raise RuntimeError(expected_id + ': supporting evidence is not traceable') from error


def current_members(gse, records, execution):
    discovery = one(records, '01_metadata/discovery_summary.tsv')
    samples = {row['gsm_accession']: row for row in records['01_metadata/sample_metadata.tsv']}
    if len(samples) != len(records['01_metadata/sample_metadata.tsv']):
        raise RuntimeError(gse + ': duplicate preliminary GSM')
    assessments = {}
    for item in records['01_metadata/identity_evidence.tsv']:
        if item.get('record_type') != 'SCIENTIFIC_ASSESSMENT':
            continue
        srx = item['record_accession']
        if (srx in assessments or item.get('source_system') != 'SOP_GEO_002' or
            item.get('observation_kind') != 'DERIVED' or
            item.get('field_name') != 'scoped_three_axis_assessment' or
            item.get('query_accession') != srx):
            raise RuntimeError(gse + ': duplicate or invalid final SRX assessment')
        assessments[srx] = classification(item['raw_value'], srx, records['_source_files'])
    by_pair = collections.defaultdict(list)
    parents = collections.defaultdict(set)
    for item in records['01_metadata/accession_manifest.tsv']:
        pair = (item['gsm_accession'], item['srx_accession'])
        by_pair[pair].append(item)
        if item['srx_accession']:
            parents[item['srx_accession']].add(item['gsm_accession'])
    for gsm in samples:
        if not any(pair[0] == gsm for pair in by_pair):
            by_pair[(gsm, '')] = []
    rows = []
    for (gsm, srx), projected in sorted(by_pair.items()):
        sample = samples.get(gsm, {})
        preliminary = (classification(sample['supporting_evidence'], gsm, records['_source_files'])
                       if sample.get('supporting_evidence') else {})
        unique_parent = bool(gsm and srx and parents[srx] == {gsm})
        final = assessments.get(srx, {}) if unique_parent else {}
        basis = ('FINAL_SRX_ASSESSMENT' if final else
                 'AMBIGUOUS_SRX_PARENT' if srx and not unique_parent else
                 'FINAL_SRX_ASSESSMENT_MISSING' if srx else 'GEO_PRELIMINARY_ONLY')
        def joined(field):
            values = sorted({item[field] for item in projected if item.get(field)})
            if len(values) > 1 and field in {'assay_eligibility', 'scope_disposition', 'identity_state', 'selection_state'}:
                raise RuntimeError(gse + ': conflicting final member fact for ' + gsm + '/' + srx + ': ' + field)
            return ';'.join(values)
        rows.append({'gse_accession': gse, 'gsm_accession': gsm, 'srx_accession': srx,
                     'assessment_basis': basis,
                     'preliminary_eligibility_state': sample.get('eligibility_state', ''),
                     'preliminary_technology_state': preliminary.get('technology_state', ''),
                     'final_assay_eligibility_state': joined('assay_eligibility'),
                     'scope_disposition': joined('scope_disposition'),
                     'identity_state': joined('identity_state'),
                     'availability_state': joined('availability_state'),
                     'selection_state': joined('selection_state'),
                     'approval_states': joined('approval_state'),
                     'reason_codes': joined('reason_codes'),
                     'linked_srr_accessions': ';'.join(sorted({item['srr_accession'] for item in projected
                                                               if item.get('srr_accession')})),
                     'approved_srr_accessions': ';'.join(sorted({item['srr_accession'] for item in projected
                                                                 if item.get('srr_accession') and
                                                                 item.get('approval_state') == 'APPROVED'})),
                     **final, 'geo_retrieval_utc': discovery.get('retrieval_utc', ''),
                     'release_identity': execution['release_identity'],
                     'raw_archive_sha256': execution['raw_archive_sha256']})
    if set(assessments) - set(parents):
        raise RuntimeError(gse + ': final SRX assessment lacks an accession-manifest relationship')
    for row in rows:
        if row['assessment_basis'] != 'FINAL_SRX_ASSESSMENT':
            continue
        target = row['target'] == 'TRUE'
        if target != (row['observation_state'] == 'bulk' and
                      row['task_state'] == 'target_transcriptome' and
                      row['read_class'] == 'short'):
            raise RuntimeError(gse + ': final target conflicts with its three scientific axes')
        if target != (row['scope_disposition'] == 'IN_SCOPE'):
            raise RuntimeError(gse + ': final target conflicts with SRX scientific scope')
        # Scientific scope belongs to the SRX; eligibility and selection belong
        # to its GSM. A target SRX with conflicting GSM parentage can be withheld,
        # and a selected GSM can also carry an excluded sibling experiment.
        if row['approved_srr_accessions'] and (
            not target or row['final_assay_eligibility_state'] != 'ELIGIBLE' or
            row['selection_state'] != 'SELECTED' or row['identity_state'] != 'CONFIRMED'
        ):
            raise RuntimeError(gse + ': approved run conflicts with target, GSM selection, or identity')
    return rows


def reference_rows(gse, records, execution):
    preflight = one(records, 'work/metadata-validation/metadata_validation_summary.tsv')
    if preflight.get('validation_state') != 'PASS' or preflight.get('expected_artifacts_frozen') != 'TRUE':
        return []
    by_srr = collections.defaultdict(set)
    for row in records['01_metadata/accession_manifest.tsv']:
        if row.get('approval_state') == 'APPROVED' and row.get('srr_accession'):
            by_srr[row['srr_accession']].add((row['gsm_accession'], row['srx_accession']))
    rows = []
    for run in records['work/metadata-validation/preflight/samplesheet/samplesheet.csv']:
        srr = run['run_accession']
        parents = by_srr.get(srr, set())
        if len(parents) != 1 or run['experiment_accession'] != next(iter(parents))[1]:
            raise RuntimeError(gse + ': approved SRR/GSM/SRX relationship is not unique')
        gsm, srx = next(iter(parents))
        urls = [run['fastq_1']] + ([run['fastq_2']] if run['fastq_2'] else [])
        sizes = run['fastq_bytes'].split(';')
        md5s = run['fastq_md5'].split(';')
        if len(urls) != len(sizes) or len(urls) != len(md5s):
            raise RuntimeError(gse + ': file fact lengths differ')
        if (run['library_layout'] == 'PAIRED') != (len(urls) == 2):
            raise RuntimeError(gse + ': mate count differs from declared layout')
        for index, url in enumerate(urls):
            method = urllib.parse.urlsplit(url).scheme.upper()
            if not method:
                raise RuntimeError(gse + ': declared file reference has no access method')
            rows.append({'gse_accession': gse, 'gsm_accession': gsm, 'srx_accession': srx,
                         'srr_accession': srr, 'layout': run['library_layout'],
                         'mate_role': ('SINGLE' if len(urls) == 1 else 'R1' if index == 0 else 'R2'),
                         'file_url': url, 'access_method': method,
                         'declared_bytes': sizes[index], 'declared_md5': md5s[index],
                         'reference_state': 'DECLARED_METADATA_ONLY',
                         'release_identity': execution['release_identity'],
                         'raw_archive_sha256': execution['raw_archive_sha256']})
    if len(rows) != int(preflight['expected_file_count']):
        raise RuntimeError(gse + ': file reference count differs from frozen preflight')
    if sum(int(row['declared_bytes']) for row in rows) != int(preflight['expected_bytes']):
        raise RuntimeError(gse + ': declared file bytes differ from frozen preflight')
    return rows


def compare_contexts(contexts, members, records, execution):
    by_pair = {(row['gsm_accession'], row['srx_accession']): row for row in members}
    if len(by_pair) != len(members):
        raise RuntimeError('Current member results contain duplicate GSM/SRX identities')
    historical_pairs = {(row['gsm_accession'], row['srx_accession']) for row in contexts}
    if len(historical_pairs) != len(contexts):
        raise RuntimeError('Historical final member contexts contain duplicate GSM/SRX identities')
    relations = {(row['gsm_accession'], row['srx_accession']) for row in
                 records.get('01_metadata/accession_manifest.tsv', []) if row.get('srx_accession')}
    decisions = (('observation', 'observation_state'), ('task', 'task_state'),
                 ('task_category', 'task_category'), ('technology', 'technology_state'),
                 ('read_class', 'read_class'), ('disposition', 'disposition'), ('target', 'target'))
    rows = []
    for old in contexts:
        now = by_pair.get((old['gsm_accession'], old['srx_accession']), {})
        linked = (old['gsm_accession'], old['srx_accession']) in relations
        current = {'current_' + name: now.get(key, '') for name, key in decisions}
        if not execution:
            state = 'NOT_EXECUTED'
        elif not now:
            state = 'NO_CURRENT_MEMBER_RECORD'
        elif not linked:
            state = 'EXPERIMENT_RELATIONSHIP_NOT_OBSERVED'
        elif now.get('assessment_basis') != 'FINAL_SRX_ASSESSMENT':
            state = 'CURRENT_FINAL_ASSESSMENT_NOT_OBSERVED'
        elif all(old['historical_' + name] == current['current_' + name] for name, _ in decisions):
            state = 'DECISION_FIELDS_AGREE'
        else:
            state = 'DECISION_FIELDS_DIFFER'
        rows.append({**old, **current,
                     'relationship_state': 'OBSERVED' if linked else 'NOT_OBSERVED',
                     'comparison_state': state,
                     'release_identity': execution.get('release_identity', ''),
                     'raw_archive_sha256': execution.get('raw_archive_sha256', '')})
    for pair in sorted(set(by_pair) - historical_pairs):
        now = by_pair[pair]
        current = {'current_' + name: now.get(key, '') for name, key in decisions}
        rows.append({'gse_accession': now['gse_accession'],
                     'gsm_accession': pair[0], 'srx_accession': pair[1],
                     **current,
                     'relationship_state': 'OBSERVED' if pair in relations else 'NOT_OBSERVED',
                     'comparison_state': ('CURRENT_EXPERIMENT_OUTSIDE_HISTORICAL_SET' if pair[1] else
                                          'CURRENT_PRELIMINARY_ONLY_MEMBER'),
                     'release_identity': execution.get('release_identity', ''),
                     'raw_archive_sha256': execution.get('raw_archive_sha256', '')})
    return rows


def main():
    roster = read_tsv(HERE / 'survey_roster_scope.tsv')
    if len(roster) != 1000 or len({row['gse_accession'] for row in roster}) != 1000:
        raise RuntimeError('A unique complete survey roster is required')
    execution = {}
    for name in EXECUTIONS:
        for row in read_tsv(HERE / name):
            gse = row['gse_accession']
            if gse in execution and name in ('cohort_execution.tsv', 'cohort_execution_remaining.tsv'):
                raise RuntimeError('Duplicate cohort invocation for ' + gse)
            execution[gse] = row
    history, stage2_summary = historical_contexts()
    datasets, members, files, comparisons = [], [], [], []
    for scope in roster:
        gse = scope['gse_accession']
        run = execution.get(gse, {})
        records = {}
        evidence_state = 'NOT_EXECUTED'
        if run:
            archive = archive_path(run['raw_archive'])
            if not archive.is_file() or sha_file(archive) != run['raw_archive_sha256']:
                evidence_state = 'RAW_ARCHIVE_MISSING_OR_MISMATCH'
            else:
                try:
                    records = product_records(archive)
                    evidence_state = 'PRODUCT_RECORDS_READ'
                except (OSError, ValueError, tarfile.TarError, UnicodeError):
                    evidence_state = 'RAW_ARCHIVE_UNREADABLE'
        member_rows = current_members(gse, records, run) if records else []
        file_rows = reference_rows(gse, records, run) if records else []
        by_pair = {(row['gsm_accession'], row['srx_accession']): row for row in member_rows}
        if any(by_pair.get((row['gsm_accession'], row['srx_accession']), {}).get('target') != 'TRUE'
               for row in file_rows):
            raise RuntimeError(gse + ': declared file reference belongs to a non-target member')
        members.extend(member_rows)
        files.extend(file_rows)
        identity = one(records, '01_metadata/identity_summary.tsv') if records else {}
        temporary_source_gap = int(identity.get('temporary_source_failure_count') or 0) > 0
        official_identity_gap = (int(identity.get('missing_identity_count') or 0) > 0 or
                                 int(identity.get('source_asymmetry_count') or 0) > 0)
        source_gap = temporary_source_gap or official_identity_gap
        comparison_rows = compare_contexts(history[gse], member_rows, records, run) if gse in history else []
        comparisons.extend(comparison_rows)
        comparison_states = {row['comparison_state'] for row in comparison_rows}
        if not run:
            history_state = 'NOT_EXECUTED'
        elif not comparison_rows:
            history_state = 'FINAL_MEMBER_BASELINE_MISSING'
        elif comparison_states == {'DECISION_FIELDS_AGREE'}:
            history_state = ('RECOVERABLE_OBSERVED_FIELDS_AGREE_SOURCE_GAP' if source_gap else
                             'RECOVERABLE_DECISION_FIELDS_AGREE')
        elif 'DECISION_FIELDS_DIFFER' in comparison_states:
            history_state = 'RECOVERABLE_DECISION_FIELDS_DIFFER'
        elif 'CURRENT_EXPERIMENT_OUTSIDE_HISTORICAL_SET' in comparison_states or 'NO_CURRENT_MEMBER_RECORD' in comparison_states:
            history_state = 'RECOVERABLE_MEMBER_SET_DIFFERENCE_OR_SOURCE_GAP'
        else:
            history_state = 'RECOVERABLE_COMPARISON_INCOMPLETE'
        final_members = [row for row in member_rows if row['assessment_basis'] == 'FINAL_SRX_ASSESSMENT']
        target_without_approved_run = sum(
            row['target'] == 'TRUE' and not row['approved_srr_accessions'] for row in final_members)
        target_linked_srr_not_approved = sum(
            len(set(filter(None, row['linked_srr_accessions'].split(';'))) -
                set(filter(None, row['approved_srr_accessions'].split(';'))))
            for row in final_members if row['target'] == 'TRUE')
        technology = collections.Counter(row['technology_state'] for row in final_members)
        read_classes = collections.Counter(row['read_class'] for row in final_members)
        eligibility = collections.Counter(row['final_assay_eligibility_state'] for row in member_rows)
        preliminary = collections.Counter(row['preliminary_technology_state'] for row in member_rows)
        if not run:
            science_state = 'NOT_EXECUTED'
        elif not member_rows:
            science_state = 'NO_CURRENT_MEMBER_RECORD'
        elif technology['short']:
            science_state = 'SHORT_MEMBER_OBSERVED'
        elif (source_gap or technology['unknown'] or technology['conflict'] or
              any(row['assessment_basis'] != 'FINAL_SRX_ASSESSMENT' and
                  row['preliminary_technology_state'] in {'short', 'unknown', 'conflict', ''}
                  for row in member_rows)):
            science_state = 'SHORT_MEMBERSHIP_UNRESOLVED'
        else:
            science_state = 'NO_SHORT_MEMBER_OBSERVED'
        target_members = sum(row.get('target') == 'TRUE' for row in final_members)
        if not run:
            in_scope_state = 'NOT_EXECUTED'
        elif target_members:
            in_scope_state = 'IN_SCOPE_MEMBER_OBSERVED'
        elif (source_gap or
              any(row['final_assay_eligibility_state'] == 'REVIEW_REQUIRED' for row in member_rows) or
              any(row['assessment_basis'] != 'FINAL_SRX_ASSESSMENT' and
                  row['preliminary_eligibility_state'] in {'ELIGIBLE', 'REVIEW_REQUIRED'}
                  for row in member_rows)):
            in_scope_state = 'IN_SCOPE_MEMBERSHIP_UNRESOLVED'
        elif member_rows:
            in_scope_state = 'NO_IN_SCOPE_MEMBER_OBSERVED'
        else:
            in_scope_state = 'NO_CURRENT_MEMBER_RECORD'
        preflight = one(records, 'work/metadata-validation/metadata_validation_summary.tsv') if records else {}
        historical_n002 = stage2_summary.get(gse, {}).get('N002', '')
        final_eligible = identity.get('final_eligible_gsm_count', '')
        if final_eligible and len({row['gsm_accession'] for row in member_rows
                                   if row['final_assay_eligibility_state'] == 'ELIGIBLE'}) != int(final_eligible):
            raise RuntimeError(gse + ': final member projection differs from the product GSM eligibility count')
        if identity.get('top_level_result') == 'SUCCESS':
            projected_approved = {srr for row in member_rows for srr in
                                  row['approved_srr_accessions'].split(';') if srr}
            if (identity.get('selection_mode') != 'ALL' or
                identity.get('selected_gsm_count') != final_eligible or
                identity.get('approved_population_frozen') != 'TRUE' or
                len(projected_approved) != int(identity.get('approved_srr_count') or 0)):
                raise RuntimeError(gse + ': successful identity selection or approved run count is inconsistent')
        if not historical_n002:
            aggregate_state = 'NO_HISTORICAL_AGGREGATE'
        elif not run or not final_eligible:
            aggregate_state = 'CURRENT_FINAL_ELIGIBILITY_NOT_OBSERVED'
        elif source_gap:
            aggregate_state = 'CURRENT_FINAL_ELIGIBILITY_SOURCE_INCOMPLETE'
        elif (int(final_eligible) > 0) == (historical_n002 == 'True'):
            aggregate_state = 'AGGREGATE_SIGNAL_AGREES_ONLY'
        else:
            aggregate_state = 'AGGREGATE_DIFFERENCE_REQUIRES_REVIEW'
        if preflight.get('download_authorized') == 'TRUE':
            raise RuntimeError(gse + ': cohort invocation unexpectedly authorized download')
        if not run:
            file_state = 'NOT_EXECUTED'
        elif file_rows:
            file_state = ('REFERENCES_DECLARED_WITH_IDENTITY_SOURCE_GAP' if source_gap else
                          'REFERENCES_DECLARED_FOR_APPROVED_SUBSET' if
                          target_without_approved_run or target_linked_srr_not_approved else
                          'FINAL_REFERENCES_DECLARED')
        elif preflight:
            file_state = 'PREFLIGHT_' + preflight.get('validation_state', 'UNKNOWN')
        elif run.get('capture_error') == 'ENTRY_TIMEOUT':
            file_state = 'ENTRY_TIMEOUT_BEFORE_FILE_DISCOVERY'
        elif (identity.get('top_level_result') == 'SUCCESS' and
              identity.get('approved_population_frozen') == 'TRUE' and
              identity.get('approved_srr_count') == '0' and
              run.get('authorization_reached') == 'TRUE'):
            file_state = ('NO_APPROVED_RUNS_WITH_IDENTITY_SOURCE_GAP' if source_gap else
                          'NO_APPROVED_RUNS_VALID_EMPTY_APPROVED_SET')
        elif run.get('last_record_stage') == 'identity_resolution':
            file_state = 'IDENTITY_OR_SELECTION_STOP'
        elif run.get('last_record_stage') == 'geo_discovery':
            file_state = 'DISCOVERY_STOP'
        else:
            file_state = 'FILE_DISCOVERY_NOT_REACHED'
        datasets.append({**scope,
                         'execution_state': 'RECORDED' if run else 'NOT_EXECUTED',
                         'evidence_state': evidence_state,
                         'started_utc': run.get('started_utc', ''),
                         'ended_utc': run.get('ended_utc', ''),
                         'release_identity': run.get('release_identity', ''),
                         'entry_exit_code': run.get('entry_exit_code', ''),
                         'authorization_reached': run.get('authorization_reached', ''),
                         'discovery_result': run.get('discovery_result', ''),
                         'discovery_reason': run.get('discovery_reason', ''),
                         'identity_result': run.get('identity_result', ''),
                         'identity_reason': run.get('identity_reason', ''),
                         'identity_approved_srr_count': identity.get('approved_srr_count', ''),
                         'identity_approved_set_sha256': identity.get('approved_set_sha256', ''),
                         'identity_selection_mode': identity.get('selection_mode', ''),
                         'identity_selected_gsm_count': identity.get('selected_gsm_count', ''),
                         'identity_selected_srx_count': identity.get('selected_srx_count', ''),
                         'identity_selected_srr_count': identity.get('selected_srr_count', ''),
                         'identity_approved_population_frozen': identity.get('approved_population_frozen', ''),
                         'identity_temporary_source_failure_count': identity.get('temporary_source_failure_count', ''),
                         'identity_missing_identity_count': identity.get('missing_identity_count', ''),
                         'identity_source_asymmetry_count': identity.get('source_asymmetry_count', ''),
                         'identity_source_completeness_state': ('NO_IDENTITY_RECORD' if not identity else
                                                               'TEMPORARY_SOURCE_GAP' if temporary_source_gap else
                                                               'OFFICIAL_IDENTITY_GAP_OR_SOURCE_ASYMMETRY' if official_identity_gap else
                                                               'NO_RECORDED_IDENTITY_SOURCE_GAP'),
                         'preflight_state': preflight.get('validation_state', ''),
                         'preflight_reason': preflight.get('reason_codes', ''),
                         'last_record_stage': run.get('last_record_stage', ''),
                         'scientific_recognition_state': science_state,
                         'in_scope_recognition_state': in_scope_state,
                         'historical_comparison_state': history_state,
                         'historical_stage2_n002': historical_n002,
                         'current_final_eligible_gsm_count': final_eligible,
                         'historical_aggregate_signal': aggregate_state,
                         'file_discovery_state': file_state,
                         'current_member_count': len(member_rows),
                         'current_final_assessment_count': len(final_members),
                         'current_preliminary_only_member_count': len(member_rows) - len(final_members),
                         'current_short_member_count': technology['short'],
                         'current_long_member_count': read_classes['long'],
                         'current_conflicting_read_class_member_count': read_classes['conflict'],
                         'observed_short_and_long_member_mix': str(bool(read_classes['short'] and
                                                                      read_classes['long'])).upper(),
                         'current_target_member_count': target_members,
                         'current_target_member_without_approved_run_count': target_without_approved_run,
                         'current_target_linked_srr_not_approved_count': target_linked_srr_not_approved,
                         'current_eligible_member_count': eligibility['ELIGIBLE'],
                         'current_excluded_member_count': eligibility['EXCLUDED'],
                         'current_review_member_count': eligibility['REVIEW_REQUIRED'],
                         'preliminary_short_member_count': preliminary['short'],
                         'declared_file_count': len(file_rows),
                         'download_authorized': preflight.get('download_authorized', 'FALSE'),
                         'raw_archive': portable_archive_reference(run['raw_archive']) if run.get('raw_archive') else '',
                         'raw_archive_sha256': run.get('raw_archive_sha256', ''),
                         'capture_error': run.get('capture_error', '')})
    if len(datasets) != 1000:
        raise RuntimeError('Dataset result table is incomplete')
    write_tsv(HERE / 'dataset_results.tsv', list(datasets[0]), datasets)
    write_tsv(HERE / 'member_results.tsv', MEMBER_FIELDS, members)
    write_tsv(HERE / 'file_references.tsv', FILE_FIELDS, files)
    write_tsv(HERE / 'historical_member_comparison.tsv', COMPARISON_FIELDS, comparisons)
    summary = {
        'original_locked_gse': len(datasets),
        'installed_entry_executed_gse': sum(row['execution_state'] == 'RECORDED' for row in datasets),
        'unexecuted_gse': sum(row['execution_state'] == 'NOT_EXECUTED' for row in datasets),
        'current_member_rows': len(members),
        'final_srx_assessment_rows': sum(row['assessment_basis'] == 'FINAL_SRX_ASSESSMENT' for row in members),
        'preliminary_only_member_rows': sum(row['assessment_basis'] != 'FINAL_SRX_ASSESSMENT' for row in members),
        'member_source_evidence_states': dict(collections.Counter(row.get('source_evidence_state', 'NO_FINAL_ASSESSMENT') for row in members)),
        'declared_file_reference_rows': len(files),
        'observed_short_and_long_mixed_gse': sum(
            row['observed_short_and_long_member_mix'] == 'TRUE' for row in datasets),
        'datasets_with_target_members_without_approved_run': sum(
            row['current_target_member_without_approved_run_count'] > 0 for row in datasets),
        'read_file_transfers_authorized': 0,
        'historical_complete_member_context_gse': len(history),
        'historical_complete_member_context_rows': sum(map(len, history.values())),
        'historical_comparison_rows': len(comparisons),
        'historical_member_comparison_states': dict(collections.Counter(
            row['comparison_state'] for row in comparisons)),
        'scientific_recognition_states': dict(collections.Counter(row['scientific_recognition_state'] for row in datasets)),
        'in_scope_recognition_states': dict(collections.Counter(row['in_scope_recognition_state'] for row in datasets)),
        'file_discovery_states': dict(collections.Counter(row['file_discovery_state'] for row in datasets)),
        'historical_comparison_states': dict(collections.Counter(row['historical_comparison_state'] for row in datasets)),
        'historical_aggregate_signals': dict(collections.Counter(row['historical_aggregate_signal'] for row in datasets)),
        'datasets_with_temporary_identity_source_failure': sum(
            int(row['identity_temporary_source_failure_count'] or 0) > 0 for row in datasets),
        'datasets_with_missing_identity_or_source_asymmetry': sum(
            int(row['identity_missing_identity_count'] or 0) > 0 or
            int(row['identity_source_asymmetry_count'] or 0) > 0 for row in datasets),
        'identity_source_completeness_states': dict(collections.Counter(
            row['identity_source_completeness_state'] for row in datasets)),
        'evidence_states': dict(collections.Counter(row['evidence_state'] for row in datasets)),
        'capture_errors': dict(collections.Counter(row['capture_error'] for row in datasets
                                                  if row['capture_error'])),
    }
    (HERE / 'cohort_summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
    print(summary)


if __name__ == '__main__':
    main()
