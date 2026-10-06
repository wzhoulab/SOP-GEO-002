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
