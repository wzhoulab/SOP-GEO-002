#!/usr/bin/env python3
"""Compare frozen scientific states, retaining abstention denominators.

The confusion matrix covers paired determinate TARGET/NON_TARGET judgments.
Reference UNRESOLVED and product UNRESOLVED/UNASSESSED remain explicit cells
outside binary accuracy. Target recognition across every determinate reference
target is also reported, so abstention cannot improve apparent cohort coverage.
This module consumes recorded judgments; it never classifies source evidence.
"""
import collections
import hashlib
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
REFERENCE_STATES = {'TARGET', 'NON_TARGET', 'UNRESOLVED'}
PRODUCT_STATES = REFERENCE_STATES | {'UNASSESSED'}


def ratio(numerator, denominator):
    return {'numerator': numerator, 'denominator': denominator,
            'value': numerator / denominator if denominator else None}


def confusion_counts(pairs):
    cells = collections.Counter()
    for reference, product in pairs:
        if reference not in REFERENCE_STATES or product not in PRODUCT_STATES:
            raise ValueError('Invalid recorded scientific comparison state')
        cells[(reference, product)] += 1
    tp = cells['TARGET', 'TARGET']
    fp = cells['NON_TARGET', 'TARGET']
    tn = cells['NON_TARGET', 'NON_TARGET']
    fn = cells['TARGET', 'NON_TARGET']
    reference_targets = sum(cells['TARGET', state] for state in PRODUCT_STATES)
    determinate_reference = reference_targets + sum(cells['NON_TARGET', state] for state in PRODUCT_STATES)
    paired = tp + fp + tn + fn
    return {
        'state_cells': {reference: {product: cells[reference, product] for product in sorted(PRODUCT_STATES)}
                        for reference in sorted(REFERENCE_STATES)},
        'all_reference_members': sum(cells.values()),
        'reference_determinate_members': determinate_reference,
        'reference_unresolved_members': sum(cells['UNRESOLVED', state] for state in PRODUCT_STATES),
        'paired_determinate_denominator': paired,
        'product_unresolved_with_determinate_reference': sum(cells[state, 'UNRESOLVED'] for state in ('TARGET', 'NON_TARGET')),
        'product_unassessed_with_determinate_reference': sum(cells[state, 'UNASSESSED'] for state in ('TARGET', 'NON_TARGET')),
        'TP': tp, 'FP': fp, 'TN': tn, 'FN': fn,
        'sensitivity_recall': ratio(tp, tp + fn),
        'specificity': ratio(tn, tn + fp),
        'precision_ppv': ratio(tp, tp + fp),
        'npv': ratio(tn, tn + fn),
        'accuracy': ratio(tp + tn, paired),
        'paired_determinate_coverage': ratio(paired, determinate_reference),
        'all_reference_target_recognition': ratio(tp, reference_targets),
    }


def require_frozen_inputs(root=HERE):
    """Run before opening any product scientific output for comparison."""
    integrity = json.loads((root / 'integrity.json').read_text())
    if not integrity.get('reference_frozen_utc') or not integrity.get('product_frozen_utc'):
        raise ValueError('Reference and product result sets must both be frozen before comparison')
    files = {'cohort_manifest.tsv': 'cohort_manifest_sha256',
             'reference_member_answers.tsv': 'reference_member_answers_sha256',
             'reference_evidence.jsonl.gz': 'reference_evidence_archive_sha256',
             'reference_source_accounting.json': 'reference_source_accounting_sha256',
             'dataset_results.tsv': 'product_dataset_results_sha256',
             'member_results.tsv': 'product_member_results_sha256',
             'file_references.tsv': 'product_file_references_sha256',
             'execution_results.tsv': 'product_execution_results_sha256'}
    for name, field in files.items():
        if not integrity.get(field) or hashlib.sha256((root / name).read_bytes()).hexdigest() != integrity[field]:
            raise ValueError('Frozen comparison input checksum mismatch: ' + name)
    if integrity.get('read_file_transfers_authorized') != 0:
        raise ValueError('Read transfer authorization differs from frozen zero boundary')
    return integrity


def member_key(row):
    return tuple(row[name] for name in ('gse_accession', 'gsm_accession', 'srx_accession'))


def unique_members(rows, label):
    result = {member_key(row): row for row in rows}
    if len(result) != len(rows):
        raise ValueError('Duplicate ' + label + ' member relationship')
    return result


def reference_axes(row):
    def admission(value, positive):
        return 'CONFLICT' if value == 'CONFLICT' else 'UNRESOLVED' if value == 'UNKNOWN' else 'POSITIVE' if value == positive else 'NEGATIVE'
    return tuple(admission(row[field], positive) for field, positive in (
        ('observation_judgment', 'BULK'), ('task_judgment', 'CONVENTIONAL_TRANSCRIPTOME'),
        ('technology_judgment', 'SHORT')))


def product_axes(row):
    # These are projections of recorded states, not fresh scientific judgments.
    # Finer cell/nucleus and task categories stay in their original input rows.
    def admission(value, positive, negative):
        return 'POSITIVE' if value == positive else 'NEGATIVE' if value in negative else 'CONFLICT' if value == 'conflict' else 'UNRESOLVED'
    technology = ('CONFLICT' if row.get('technology_state') == 'conflict' else
                  'NEGATIVE' if row.get('disposition') == 'nonsequencing_platform' else
                  admission(row.get('read_class', ''), 'short', {'long'}))
    return (admission(row.get('observation_state', ''), 'bulk', {'cell_resolved', 'spatial_resolved'}),
            admission(row.get('task_state', ''), 'target_transcriptome', {'other_bulk_rna_task', 'non_rna_task'}),
            technology)


def compare_members(references, products):
    reference = unique_members(references, 'reference')
    product = unique_members(products, 'product')
    rows = []
    for identity in sorted(set(reference) | set(product)):
        ref, observed = reference.get(identity), product.get(identity)
        ref_state = ref['reference_target_state'] if ref else 'UNRESOLVED'
        product_state = observed['product_target_state'] if observed else 'UNASSESSED'
        ref_axes = reference_axes(ref) if ref else ('UNRESOLVED',) * 3
        observed_axes = product_axes(observed) if observed else ('UNRESOLVED',) * 3
        differences = []
        if ref is None or observed is None:
            differences.append('RELATIONSHIP_UNMATCHED')
        if product_state == 'UNASSESSED':
            differences.append('FINAL_ASSESSMENT_UNAVAILABLE')
        if ref_state in ('TARGET', 'NON_TARGET') and product_state in ('TARGET', 'NON_TARGET') and ref_state != product_state:
            differences.append('TARGET_CLASSIFICATION')
        for name, expected, actual in zip(('OBSERVATION', 'TASK', 'TECHNOLOGY'), ref_axes, observed_axes):
            if expected != actual:
                differences.append(name + '_AXIS')
        if ref_state in ('TARGET', 'NON_TARGET') and product_state == 'UNRESOLVED':
            differences.append('PRODUCT_REVIEW_WITH_DETERMINATE_REFERENCE')
        # Reference reasons are scientific rationales, not product disposition
        # enums. Compare the common target admission meaning and retain both
        # original reason/disposition strings without equating unlike labels.
        rows.append(dict(zip(('gse_accession', 'gsm_accession', 'srx_accession'), identity),
            relationship_match='PAIRED' if ref and observed else 'REFERENCE_ONLY' if ref else 'PRODUCT_ONLY',
            reference_target_state=ref_state, product_target_state=product_state,
            reference_observation_admission=ref_axes[0], product_observation_admission=observed_axes[0],
            reference_task_admission=ref_axes[1], product_task_admission=observed_axes[1],
            reference_technology_admission=ref_axes[2], product_technology_admission=observed_axes[2],
            reference_reason=ref['reference_reason'] if ref else 'NO_INDEPENDENT_RELATIONSHIP_ANSWER',
            product_disposition=observed.get('disposition', '') if observed else '',
            product_final_gsm_disposition=observed.get('final_assay_eligibility_state', '') if observed else '',
            assessment_basis=observed.get('assessment_basis', '') if observed else '',
            discrepancies=';'.join(differences),
            reference_input_sha256=ref['reference_input_sha256'] if ref else '',
            product_raw_archive_sha256=observed.get('raw_archive_sha256', '') if observed else ''))
    return rows


def dataset_state(states, complete=True):
    if 'TARGET' in states:
        return 'TARGET'
    if not complete or any(state in ('UNRESOLVED', 'UNASSESSED') for state in states):
        return 'UNRESOLVED'
    return 'NON_TARGET' if states else 'UNASSESSED'


def reconcile_product_ledgers(datasets, products, files):
    by_gse = collections.defaultdict(list)
    file_counts = collections.Counter(row['gse_accession'] for row in files)
    for row in products:
        by_gse[row['gse_accession']].append(row)
    for dataset in datasets:
        gse = dataset['gse_accession']
        rows = by_gse[gse]
        states = collections.Counter(row['product_target_state'] for row in rows)
        approved = {srr for row in rows for srr in row.get('approved_srr_accessions', '').split(';') if srr}
        observed = dict(member_relationships=len(rows), recorded_gsm_count=len({row['gsm_accession'] for row in rows}),
                        target_members=states['TARGET'], non_target_members=states['NON_TARGET'],
                        unresolved_members=states['UNRESOLVED'], unassessed_members=states['UNASSESSED'],
                        pretransfer_reference_rows=file_counts[gse], approved_srr_count=len(approved))
        for name, count in observed.items():
            if int(dataset[name] or 0) != count:
                raise ValueError('Product dataset/member/file ledger disagreement: ' + gse + '/' + name)


OWNERS = {'PRODUCT_IMPLEMENTATION_DEFECT', 'REFERENCE_ORACLE_ERROR', 'SOURCE_ENVIRONMENT_VARIATION',
          'IDENTITY_SOURCE_INCOMPLETENESS', 'SCIENTIFIC_CONTRACT_COUNTEREXAMPLE_AMBIGUITY',
          'EVIDENCE_INSUFFICIENT_TO_DECIDE'}


def bind_owners(rows, owner_rows, input_identity):
    owners = unique_members(owner_rows, 'discrepancy ownership')
    material = {member_key(row) for row in rows if row['discrepancies']}
    if set(owners) - material:
        raise ValueError('Ownership adjudication lacks a current material discrepancy')
    pending = 0
    for row in rows:
        owner = owners.get(member_key(row))
        if owner:
            if owner['comparison_inputs_sha256'] != input_identity:
                raise ValueError('Ownership adjudication belongs to different frozen comparison inputs')
            if owner['owner_classification'] not in OWNERS or not owner.get('owner_evidence') or not owner.get('owner_rationale'):
                raise ValueError('Material discrepancy requires a valid evidence-based owner classification')
        elif row['discrepancies']:
            pending += 1
        row.update(owner_classification=owner['owner_classification'] if owner else 'PENDING' if row['discrepancies'] else 'NO_MATERIAL_DISCREPANCY',
                   owner_evidence=owner['owner_evidence'] if owner else '',
                   owner_rationale=owner['owner_rationale'] if owner else '',
                   comparison_inputs_sha256=input_identity)
    return pending


def main():
    import argparse
    import csv
    from datetime import datetime, timezone
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--owners', type=pathlib.Path)
    parser.add_argument('--freeze', action='store_true')
    args = parser.parse_args()
    integrity = require_frozen_inputs()
    if integrity.get('comparison_frozen_utc'):
        raise ValueError('Scientific comparison already frozen; preserve its immutable identity')
    def table(path):
        with path.open(newline='', encoding='utf-8') as handle:
            return list(csv.DictReader(handle, delimiter='\t'))
    references = table(HERE / 'reference_member_answers.tsv')
    products = table(HERE / 'member_results.tsv')
    datasets = table(HERE / 'dataset_results.tsv')
    files = table(HERE / 'file_references.tsv')
    invocations = table(HERE / 'execution_results.tsv')
    cohort = table(HERE / 'cohort_manifest.tsv')
    accounting = json.loads((HERE / 'reference_source_accounting.json').read_text())
    expected = {row['gse_accession'] for row in cohort}
    for label, records in (('product datasets', datasets), ('reference source states', accounting)):
        if len(records) != 1000 or {row['gse_accession'] for row in records} != expected:
            raise ValueError('Exactly all 1,000 GSEs must reconcile in ' + label)
    if any(row['gse_accession'] not in expected for row in references + products + files + invocations):
        raise ValueError('Comparison evidence contains a GSE outside the locked cohort')
    if any(row.get('compilation_error') for row in datasets):
        raise ValueError('Unresolved product-evidence compilation error')
    if any(row['read_file_transfers_authorized'] != '0' for row in datasets + invocations):
        raise ValueError('Read transfer authorization exceeds the frozen zero boundary')
    reconcile_product_ledgers(datasets, products, files)
    rows = compare_members(references, products)
    inputs = {name: integrity[name] for name in sorted(integrity)
              if name.startswith(('cohort_manifest_sha256', 'reference_', 'product_')) and name.endswith('sha256')}
    input_identity = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    pending = bind_owners(rows, table(args.owners) if args.owners else [], input_identity)
    # Product-only relationships do not masquerade as independently unresolved
    # reference answers. They are counted separately and require ownership.
    assessed_rows = [row for row in rows if row['relationship_match'] != 'PRODUCT_ONLY']
    metrics = confusion_counts((row['reference_target_state'], row['product_target_state']) for row in assessed_rows)
    by_gse = collections.defaultdict(list)
    for row in rows:
        by_gse[row['gse_accession']].append(row)
    source = {row['gse_accession']: row for row in accounting}
    dataset_pairs = []
    dataset_observations = []
    for scope in cohort:
        gse = scope['gse_accession']
        related = by_gse[gse]
        ref_gsms = {row['gsm_accession'] for row in related if row['relationship_match'] != 'PRODUCT_ONLY'}
        complete_ref = source[gse].get('geo_roster_count') == len(ref_gsms) and source[gse].get('geo_roster_count') is not None
        ref_state = dataset_state([row['reference_target_state'] for row in related if row['relationship_match'] != 'PRODUCT_ONLY'], complete_ref)
        complete_product = bool(related) and all(row['relationship_match'] == 'PAIRED' for row in related) and complete_ref
        product_state = dataset_state([row['product_target_state'] for row in related if row['relationship_match'] != 'REFERENCE_ONLY'], complete_product)
        if ref_state == 'UNASSESSED':
            ref_state = 'UNRESOLVED'
        dataset_pairs.append((ref_state, product_state))
        dataset_observations.append(dict(gse_accession=gse, reference_contains_target=ref_state, product_contains_target=product_state))
    axis_counts = {}
    for axis in ('observation', 'task', 'technology'):
        cells = collections.Counter((row['reference_' + axis + '_admission'], row['product_' + axis + '_admission']) for row in assessed_rows)
        determinate = {pair: count for pair, count in cells.items() if set(pair) <= {'POSITIVE', 'NEGATIVE'}}
        matched = sum(count for pair, count in determinate.items() if pair[0] == pair[1])
        axis_counts[axis] = dict(cells={a + '/' + b: n for (a, b), n in sorted(cells.items())},
                                 paired_determinate_agreement=ratio(matched, sum(determinate.values())))
    summary = dict(stage='ISSUE_25_V1.6.1', completion_state='OWNER_CLASSIFICATION_PENDING' if pending else 'COMPILED_PENDING_STAGE_HANDOFF',
        comparison_inputs_sha256=input_identity, frozen_input_checksums=inputs,
        gse_count=len(cohort), cohort_stage_counts=dict(collections.Counter(row['survey_stage'] for row in cohort)),
        execution_invocations=len(invocations), execution_unique_gse=len({row['gse_accession'] for row in invocations}),
        execution_exit_counts=dict(collections.Counter(row['entry_exit_code'] for row in datasets)),
        reference_member_relationships=len(references), product_member_relationships=len(products),
        relationship_match_counts=dict(collections.Counter(row['relationship_match'] for row in rows)),
        scientific_metrics=metrics, scientific_axis_admission=axis_counts,
        dataset_contains_target_metrics=confusion_counts(dataset_pairs), dataset_contains_target=dataset_observations,
        disposition_pairs=dict(collections.Counter(row['reference_target_state'] + '/' + row['product_final_gsm_disposition'] for row in assessed_rows)),
        reference_source_limitations=dict(collections.Counter(row['source_completeness_limitation'] for row in references if row['source_completeness_limitation'])),
        source_limited_gse=sum(bool(row.get('limitation')) for row in accounting),
        pretransfer_authorization_reached=sum(row['authorization_reached'] == 'TRUE' for row in datasets),
        pretransfer_states=dict(collections.Counter(row['metadata_validation_state'] for row in datasets)),
        pretransfer_reference_set_states=dict(collections.Counter(row['reference_set_state'] for row in files)),
        approved_srr_count=sum(int(row['approved_srr_count'] or 0) for row in datasets),
        expected_file_count=sum(int(row['expected_file_count'] or 0) for row in datasets),
        discrepancy_members=sum(bool(row['discrepancies']) for row in rows), pending_owner_members=pending,
        owner_classification_counts=dict(collections.Counter(row['owner_classification'] for row in rows if row['discrepancies'])),
        read_file_transfers_authorized=0)
    with (HERE / 'scientific_comparison.tsv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    (HERE / 'cohort_summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
    if args.freeze:
        if pending:
            raise ValueError('Cannot freeze scientific comparison with unclassified material discrepancies')
        integrity.update(comparison_frozen_utc=datetime.now(timezone.utc).isoformat(),
            scientific_comparison_sha256=hashlib.sha256((HERE / 'scientific_comparison.tsv').read_bytes()).hexdigest(),
            cohort_summary_sha256=hashlib.sha256((HERE / 'cohort_summary.json').read_bytes()).hexdigest())
        (HERE / 'integrity.json').write_text(json.dumps(integrity, indent=2, sort_keys=True) + '\n')
    print(json.dumps(dict(comparison_rows=len(rows), pending_owner_members=pending,
                         scientific_metrics=metrics, comparison_inputs_sha256=input_identity, frozen=args.freeze)))


if __name__ == '__main__':
    main()
