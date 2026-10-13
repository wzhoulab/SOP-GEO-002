#!/usr/bin/env python3
"""Project exact installed v1.6.1 product evidence after the Stage C execution freeze.

Stage C (Issue #31) reuses the accepted v1.6.1 compiler responsibility: the
compilation opens each retained pre-transfer candidate archive, projects the
final member/library judgments and supported pre-transfer expectations without
re-classifying source evidence, and reconciles the 1,000-GSE journal against
the frozen execution-only roster.

The historical compiler hardcoded v1.6.0 release identity and the first-round
roster.  This Stage C adaptation verifies the accepted Stage #30 reference
inputs, the frozen Stage C roster and the exact installed v1.6.1 identity, and
compiles into new Stage-owned outputs.  No source scientific classifier or read
downloader is invoked.
"""

import argparse
import collections
import csv
import hashlib
import io
import json
import pathlib
import tarfile
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
MEMBER_FIELDS = ('gse_accession', 'gsm_accession', 'srx_accession', 'assessment_basis',
                 'product_target_state', 'preliminary_eligibility_state', 'preliminary_technology_state',
                 'final_assay_eligibility_state', 'scope_disposition', 'identity_state',
                 'availability_state', 'selection_state', 'approval_states', 'reason_codes',
                 'linked_srr_accessions', 'approved_srr_accessions',
                 'observation_state', 'task_state', 'task_category', 'technology_state',
                 'read_class', 'disposition', 'target', 'cited_official_source_files', 'source_evidence_state',
                 'cited_official_source_paths', 'geo_retrieval_utc', 'release_identity', 'raw_archive_sha256')
FILE_FIELDS = ('gse_accession', 'gsm_accession', 'srx_accession', 'srr_accession',
               'library_layout', 'artifact_role', 'acquisition_route', 'source_url', 'source_basename',
               'source_md5', 'expected_bytes', 'expectation_disposition', 'source_comparison_state',
               'reference_set_state', 'unfrozen_source_file_facts', 'pretransfer_state',
               'release_identity', 'raw_archive_sha256')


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


def product_records(archive):
    with tarfile.open(archive, 'r:gz') as handle:
        members = {path.name.split('/', 1)[1]: path for path in handle.getmembers()
                   if path.isfile() and '/' in path.name}
        if len(members) != sum(path.isfile() and '/' in path.name for path in handle.getmembers()):
            raise ValueError('Duplicate product archive file identity')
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
            '01_metadata/identity_nodes.tsv',
            'work/metadata-validation/expected_artifacts.tsv',
            '01_metadata/identity_evidence.tsv',
            '01_metadata/accession_manifest.tsv',
            'work/metadata-validation/metadata_validation_summary.tsv',
            'work/metadata-validation/preflight/samplesheet/samplesheet.csv')}
        records['_ena_file_facts'] = []
        for name, member in members.items():
            if name.startswith('01_metadata/source/') and name.endswith('.read_run.tsv'):
                data = handle.extractfile(member).read()
                response_hash = hashlib.sha256(data).hexdigest()
                for row in csv.DictReader(io.StringIO(data.decode('utf-8-sig')), delimiter='\t'):
                    records['_ena_file_facts'].append(dict(row, source_path=name, source_response_sha256=response_hash))
        records['_source_files'] = {name for name in members if name.startswith('01_metadata/source/')}
        return records


def one(records, name):
    rows = records[name]
    if len(rows) > 1:
        raise ValueError('Non-unique product summary: ' + name)
    return rows[0] if len(rows) == 1 else {}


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
    nodes = {row['accession']: row for row in records['01_metadata/identity_nodes.tsv'] if row['object_type'] == 'GSM'}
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
        if not srx and gsm in nodes:
            final = preliminary
        basis = ('FINAL_GSM_NO_OBSERVED_SRX' if not srx and gsm in nodes else
                 'FINAL_SRX_ASSESSMENT' if final else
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
                     'final_assay_eligibility_state': joined('assay_eligibility') or nodes.get(gsm, {}).get('eligibility_state', ''),
                     'scope_disposition': joined('scope_disposition'),
                     'identity_state': joined('identity_state') or nodes.get(gsm, {}).get('resolution_state', ''),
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
                      row['technology_state'] == 'short'):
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
    for row in rows:
        if row['assessment_basis'] == 'FINAL_SRX_ASSESSMENT':
            row['product_target_state'] = {'IN_SCOPE': 'TARGET', 'OUT_OF_SCOPE': 'NON_TARGET', 'UNRESOLVED': 'UNRESOLVED'}[row['scope_disposition']]
        elif row['assessment_basis'] == 'FINAL_GSM_NO_OBSERVED_SRX':
            row['product_target_state'] = {'ELIGIBLE': 'TARGET', 'NOT_ELIGIBLE': 'NON_TARGET', 'REVIEW_REQUIRED': 'UNRESOLVED'}[row['final_assay_eligibility_state']]
        else:
            row['product_target_state'] = 'UNASSESSED'
    return rows


def pretransfer_files(gse, records, execution):
    summary = one(records, 'work/metadata-validation/metadata_validation_summary.tsv')
    expected = records['work/metadata-validation/expected_artifacts.tsv']
    approved = collections.defaultdict(set)
    for row in records['01_metadata/accession_manifest.tsv']:
        if row.get('approval_state') == 'APPROVED' and row.get('srr_accession'):
            approved[row['srr_accession']].add((row['gsm_accession'], row['srx_accession']))
    if any(len(parents) != 1 for parents in approved.values()):
        raise ValueError('Approved SRR has non-unique published parents')
    frozen = summary.get('validation_state') == 'PASS' and summary.get('expected_artifacts_frozen') == 'TRUE'
    expected_runs = {row['srr_accession'] for row in expected}
    if frozen and expected_runs != set(approved):
        raise ValueError('Frozen pre-transfer expected SRR set differs from approved set')
    output = []
    for row in expected:
        srr = row['srr_accession']
        if (row['gsm_accession'], row['srx_accession']) not in approved.get(srr, set()):
            raise ValueError('Expected artifact differs from exact approved relationship')
        output.append(dict(row, reference_set_state='SUPPORTED_PRETRANSFER_SET_FROZEN' if frozen else 'EXPECTED_SUBSET_NOT_FROZEN',
                           unfrozen_source_file_facts='', pretransfer_state=summary.get('validation_state', ''),
                           release_identity=execution['release_identity'], raw_archive_sha256=execution['raw_archive_sha256']))
    for srr in sorted(set(approved) - expected_runs):
        gsm, srx = next(iter(approved[srr]))  # Unique qualified relationship checked above.
        observations = [{field: row.get(field, '') for field in ('source_path', 'source_response_sha256',
                        'experiment_accession', 'run_accession', 'library_layout', 'fastq_ftp', 'fastq_bytes', 'fastq_md5')}
                        for row in records['_ena_file_facts'] if row.get('run_accession') == srr]
        output.append(dict(gse_accession=gse, gsm_accession=gsm, srx_accession=srx, srr_accession=srr,
                           reference_set_state='APPROVED_RUN_WITHOUT_FROZEN_EXPECTED_OBJECTS',
                           unfrozen_source_file_facts=json.dumps(observations, ensure_ascii=False, sort_keys=True),
                           pretransfer_state=summary.get('validation_state', 'NOT_REACHED'),
                           release_identity=execution['release_identity'], raw_archive_sha256=execution['raw_archive_sha256']))
    if frozen:
        if len(expected) != int(summary['expected_file_count']):
            raise ValueError('Frozen pre-transfer expected file count differs from summary')
        if sum(int(row['expected_bytes']) for row in expected) != int(summary['expected_bytes']):
            raise ValueError('Frozen pre-transfer expected bytes differ from summary')
    return output


def require_inputs(root=HERE, repo=REPO):
    """Verify the accepted #30 reference identity, the frozen roster and the product freeze state."""
    integrity = json.loads((root / 'integrity.json').read_text())
    for key, path_key in (('cohort_sha256', 'cohort_path'),
                          ('gse_reference_sha256', 'gse_reference_path'),
                          ('units_cohort_sha256', 'units_cohort_path')):
        relative = integrity[path_key]
        if not (repo / relative).is_file() or sha_file(repo / relative) != integrity[key]:
            raise ValueError('Accepted Stage #30 input checksum mismatch: ' + relative)
    if sha_file(root / 'roster.tsv') != integrity['roster_sha256']:
        raise ValueError('Frozen Stage C roster checksum mismatch')
    return integrity


def classify_compilation_failure(run, failure):
    """Distinguish an honest capture gap from an integrity/content failure.

    Stage C must be able to report capture-unavailable GSEs explicitly (Issue
    #31 lists capture error among the valid states), while a retained archive
    that fails its checksum or a product record that fails schema/identity
    assertions still blocks the freeze until the responsible object is resolved.
    """
    if not run['entry_exit_code'] or run['capture_error'] or not run['raw_archive']:
        return 'CAPTURE_UNAVAILABLE', 'Execution capture unresolved: ' + run['capture_error']
    return 'INTEGRITY_FAILURE', type(failure).__name__ + ':' + str(failure)


def latest_invocations(invocations):
    """Select the latest retained observation by recorded completion time.

    Retries may finish out of file order when an older observer is draining at
    the same time as a resumed observer. Chronology is the journal fact used
    for the product ledger; append order is not.
    """
    latest = {}
    def key(row):
        valid = bool(row.get('raw_archive') and row.get('entry_exit_code') and not row.get('capture_error'))
        completed = int(row.get('entry_exit_code') == '0')
        validation_pass = int(row.get('metadata_validation_state') == 'PASS')
        stage_quality = {'metadata_preflight': 3, 'identity_resolution': 2,
                         'geo_discovery': 1}.get(row.get('last_record_stage'), 0)
        return (int(valid), completed, validation_pass, stage_quality,
                row.get('ended_utc') or row.get('started_utc') or '')
    for row in invocations:
        previous = latest.get(row['gse_accession'])
        if previous is None or key(row) >= key(previous):
            latest[row['gse_accession']] = row
    return latest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-root', type=pathlib.Path, default=None)
    parser.add_argument('--freeze', action='store_true')
    args = parser.parse_args()
    integrity = require_inputs()
    if integrity.get('product_frozen_utc'):
        raise ValueError('Product result set already frozen; do not overwrite its identity')
    raw_root = pathlib.Path(args.raw_root).resolve() if args.raw_root else pathlib.Path(integrity['raw_root'])
    if str(raw_root) != integrity['raw_root']:
        raise ValueError('Raw evidence root differs from the recorded durable root')
    cohort = read_tsv(HERE / 'roster.tsv')
    if len(cohort) != 1000 or len({row['gse_accession'] for row in cohort}) != 1000:
        raise ValueError('Complete accepted 1,000-GSE roster is required')
    journal = HERE / 'execution_results.tsv'
    journal_hash = sha_file(journal)
    invocations = read_tsv(journal)
    if any(row['read_file_transfers_authorized'] != '0' or row['installed_version'] != integrity['formal_version'] or
           row['release_identity'] != integrity['formal_release_identity'] for row in invocations):
        raise ValueError('Execution identity or zero-transfer authorization boundary changed')
    latest = latest_invocations(invocations)
    expected_gses = {row['gse_accession'] for row in cohort}
    if set(latest) != expected_gses:
        raise ValueError('Installed-product journal does not account for exactly all 1,000 GSEs')
    datasets, members, files, errors, unavailable = [], [], [], [], []
    for scope in cohort:
        gse = scope['gse_accession']
        run = latest[gse]
        member_rows, file_rows = [], []
        error = ''
        try:
            if not run['entry_exit_code'] or run['capture_error'] or not run['raw_archive']:
                raise ValueError('Execution capture unresolved: ' + run['capture_error'])
            archive = raw_root / run['raw_archive']
            if sha_file(archive) != run['raw_archive_sha256']:
                raise ValueError('Retained invocation archive checksum mismatch')
            records = product_records(archive)
            for name in ('01_metadata/discovery_summary.tsv', '01_metadata/identity_summary.tsv'):
                observed = one(records, name).get('gse_accession')
                if observed and observed != gse:
                    raise ValueError('Product summary GSE differs from invocation identity')
            member_rows = current_members(gse, records, run)
            file_rows = pretransfer_files(gse, records, run)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError, tarfile.TarError, UnicodeError) as failure:
            kind, message = classify_compilation_failure(run, failure)
            error = kind + ':' + message
            (unavailable if kind == 'CAPTURE_UNAVAILABLE' else errors).append((gse, error))
        members.extend(member_rows)
        files.extend(file_rows)
        counts = collections.Counter(row['product_target_state'] for row in member_rows)
        datasets.append(dict(scope, entry_exit_code=run['entry_exit_code'], last_record_stage=run['last_record_stage'],
            discovery_result=run['discovery_result'], discovery_reason=run['discovery_reason'],
            identity_result=run['identity_result'], identity_reason=run['identity_reason'],
            selection_sent=run['selection_sent'], authorization_reached=run['authorization_reached'],
            metadata_validation_state=run['metadata_validation_state'], approved_srr_count=run['approved_srr_count'],
            expected_file_count=run['expected_file_count'], member_relationships=len(member_rows),
            recorded_gsm_count=len({row['gsm_accession'] for row in member_rows}),
            target_members=counts['TARGET'], non_target_members=counts['NON_TARGET'],
            unresolved_members=counts['UNRESOLVED'], unassessed_members=counts['UNASSESSED'],
            pretransfer_reference_rows=len(file_rows), compilation_error=error,
            raw_archive_sha256=run['raw_archive_sha256'], release_identity=run['release_identity'],
            read_file_transfers_authorized=0))
    if sha_file(journal) != journal_hash:
        raise ValueError('Execution journal changed during product compilation; repeat on a stable object')
    dataset_fields = list(datasets[0])
    write_tsv(HERE / 'dataset_results.tsv', dataset_fields, datasets)
    write_tsv(HERE / 'member_results.tsv', MEMBER_FIELDS, members)
    write_tsv(HERE / 'file_references.tsv', FILE_FIELDS, files)
    if args.freeze:
        if errors:
            raise ValueError('Resolve affected evidence compilation before product freeze: ' + repr(errors[:5]))
        integrity.update(product_frozen_utc=datetime.now(timezone.utc).isoformat(),
            product_dataset_results_sha256=sha_file(HERE / 'dataset_results.tsv'),
            product_member_results_sha256=sha_file(HERE / 'member_results.tsv'),
            product_file_references_sha256=sha_file(HERE / 'file_references.tsv'),
            product_execution_results_sha256=journal_hash,
            product_gse_count=len(datasets), product_member_count=len(members),
            product_file_reference_rows=len(files), product_invocation_rows=len(invocations),
            product_capture_unavailable_gse=len(unavailable),
            product_capture_unavailable=';'.join(gse for gse, _ in unavailable))
        (HERE / 'integrity.json').write_text(json.dumps(integrity, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'gse': len(datasets), 'member_relationships': len(members), 'file_reference_rows': len(files),
                      'compilation_errors': errors, 'capture_unavailable_gse': [gse for gse, _ in unavailable],
                      'frozen': args.freeze}))


if __name__ == '__main__':
    main()
