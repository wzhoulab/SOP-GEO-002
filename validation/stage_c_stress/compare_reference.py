#!/usr/bin/env python3
"""Align frozen Stage C product observations with the accepted Issue #30 reference.

This comparator opens the accepted independent reference only after the product
observation set is frozen (``compile_product_results.py --freeze``).  It joins
on exact GSE + GSM + SRX/ERX/DRX keys; a reference GSM without an observed SRX
uses ``NO_SRX`` and is compared against the product's actual GSM-only status
without fabricating an SRX or borrowing a sibling library.

It produces:

* ``member_comparison.tsv`` — one row for every accepted reference unit
  (38,463), whatever its assessment state;
* ``product_only_members.tsv`` — product member relations that are not accepted
  reference units (current-source additions), kept separate;
* ``stage_c_metrics.json`` — fixed-denominator metrics with explicitly named
  conditional denominators;
* ``ownership_evidence.tsv`` — evidence-derived preliminary ownership for
  material mismatches, for targeted review.

It does not classify source evidence and does not amend the reference.
"""

from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
import json
import pathlib
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
REFERENCE_STATES = ('TARGET', 'NON_TARGET', 'UNRESOLVED')
PRODUCT_STATES = REFERENCE_STATES + ('UNASSESSED',)

COMPARISON_FIELDS = (
    'gse_accession', 'stratum', 'reference_unit_id', 'reference_gsm', 'reference_srx',
    'reference_unit_state', 'reference_axis_bulk', 'reference_axis_rna', 'reference_axis_tech',
    'product_match_basis', 'product_gsm_present', 'product_assessment_basis',
    'product_target_state', 'product_scope_disposition', 'product_identity_state',
    'product_availability_state', 'product_selection_state', 'product_approval_states',
    'product_approved_srr_count', 'product_reason_codes', 'comparison_category',
    'coverage_subtype', 'safety_flag', 'raw_archive_sha256')

PRODUCT_ONLY_FIELDS = (
    'gse_accession', 'stratum', 'gsm_accession', 'srx_accession', 'product_assessment_basis',
    'product_target_state', 'final_assay_eligibility_state', 'scope_disposition', 'identity_state',
    'selection_state', 'approved_srr_accessions', 'reason_codes', 'approved_run_present',
    'expected_set_present', 'raw_archive_sha256')

OWNERSHIP_FIELDS = (
    'gse_accession', 'stratum', 'gsm_accession', 'srx_accession', 'reference_unit_state',
    'product_target_state', 'priority_class', 'preliminary_owner', 'owner_basis',
    'product_identity_state', 'product_availability_state', 'product_reason_codes',
    'safety_flag', 'raw_archive_sha256')


def sha_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def read_tsv(path):
    with path.open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle, delimiter='\t'))


def write_tsv(path, fields, rows):
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter='\t', lineterminator='\n',
                                extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def require_frozen(root=HERE, repo=REPO):
    integrity = json.loads((root / 'integrity.json').read_text())
    for key, path_key in (('cohort_sha256', 'cohort_path'),
                          ('gse_reference_sha256', 'gse_reference_path'),
                          ('units_cohort_sha256', 'units_cohort_path')):
        if sha_file(repo / integrity[path_key]) != integrity[key]:
            raise ValueError('Accepted Stage #30 input checksum mismatch: ' + integrity[path_key])
    if sha_file(root / 'roster.tsv') != integrity['roster_sha256']:
        raise ValueError('Frozen Stage C roster checksum mismatch')
    if not integrity.get('product_frozen_utc'):
        raise ValueError('Product observations must be frozen before reference comparison')
    for name, field in (('dataset_results.tsv', 'product_dataset_results_sha256'),
                        ('member_results.tsv', 'product_member_results_sha256'),
                        ('file_references.tsv', 'product_file_references_sha256'),
                        ('execution_results.tsv', 'product_execution_results_sha256')):
        if sha_file(root / name) != integrity.get(field, ''):
            raise ValueError('Frozen product output checksum mismatch: ' + name)
    if integrity.get('read_file_transfers_authorized') != 0:
        raise ValueError('Read transfer authorization differs from the frozen zero boundary')
    return integrity


def reference_units(repo, integrity):
    units = []
    with gzip.open(repo / integrity['units_cohort_path'], 'rt', encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle, delimiter='\t'):
            units.append(row)
    if len(units) != 38463:
        raise ValueError('Accepted reference unit count changed: ' + str(len(units)))
    if len({row['unit_id'] for row in units}) != len(units):
        raise ValueError('Duplicate reference unit identity')
    return units


def gse_facts(repo, integrity):
    facts = {}
    with (repo / integrity['gse_reference_path']).open(encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle, delimiter='\t'):
            facts[row['gse_accession']] = row
    if len(facts) != 1000:
        raise ValueError('Accepted GSE reference does not contain exactly 1,000 GSEs')
    return facts


def index_product(root):
    members = read_tsv(root / 'member_results.tsv')
    by_key, by_gsm = {}, collections.defaultdict(list)
    for row in members:
        key = (row['gse_accession'], row['gsm_accession'], row['srx_accession'])
        if key in by_key:
            raise ValueError('Duplicate product member key: ' + '/'.join(key))
        by_key[key] = row
        by_gsm[(row['gse_accession'], row['gsm_accession'])].append(row)
    return members, by_key, by_gsm


def expected_links(root):
    """(gse, gsm, srx) relation keys that entered approved runs / expected sets."""
    approved, frozen = set(), set()
    for row in read_tsv(root / 'file_references.tsv'):
        key = (row['gse_accession'], row['gsm_accession'], row['srx_accession'])
        if row.get('reference_set_state') == 'SUPPORTED_PRETRANSFER_SET_FROZEN':
            frozen.add(key)
        if row.get('srr_accession'):
            approved.add(key)
    return approved, frozen


def unit_product_rows(unit, by_key, by_gsm):
    """Return (rows, basis) for one accepted reference unit.

    ``NO_SRX`` reference GSMs compare against the product's actual GSM-only
    status; if the current product also observes exact SRX links for that GSM,
    those product observations are used as the member's actual status and the
    basis records that deliberately.
    """
    gse, gsm, srx = unit['gse'], unit['gsm'], unit['srx']
    if srx != 'NO_SRX':
        row = by_key.get((gse, gsm, srx))
        return ([row] if row else []), ('EXACT_MEMBER' if row else 'NO_PRODUCT_ROW')
    rows = by_gsm.get((gse, gsm), [])
    gsm_only = [row for row in rows if not row['srx_accession']]
    srx_rows = [row for row in rows if row['srx_accession']]
    if gsm_only:
        return gsm_only, 'GSM_ONLY_STATUS'
    if srx_rows:
        return srx_rows, 'GSM_ONLY_REFERENCE_WITH_PRODUCT_SRX'
    return [], 'NO_PRODUCT_ROW'


def resolve_rows_state(rows, basis):
    """Reduce the product rows actually attached to one reference unit."""
    states = [row['product_target_state'] for row in rows]
    if not states:
        return '', basis
    for state in ('TARGET', 'NON_TARGET', 'UNRESOLVED', 'UNASSESSED'):
        if state in states:
            return state, basis
    return states[0], basis


def unit_category(reference_state, product_state, has_row):
    if not has_row:
        return 'PRODUCT_UNAVAILABLE'
    if reference_state == 'TARGET':
        return {'TARGET': 'CORRECT_TARGET', 'NON_TARGET': 'INCORRECT_NON_TARGET',
                'UNRESOLVED': 'PRODUCT_UNRESOLVED', 'UNASSESSED': 'PRODUCT_UNASSESSED'}[product_state]
    if reference_state == 'NON_TARGET':
        return {'TARGET': 'INCORRECT_TARGET', 'NON_TARGET': 'CORRECT_NON_TARGET',
                'UNRESOLVED': 'PRODUCT_UNRESOLVED', 'UNASSESSED': 'PRODUCT_UNASSESSED'}[product_state]
    return {'TARGET': 'PRODUCT_TARGET_ON_UNRESOLVED_REFERENCE',
            'NON_TARGET': 'PRODUCT_NON_TARGET_ON_UNRESOLVED_REFERENCE',
            'UNRESOLVED': 'PRODUCT_UNRESOLVED', 'UNASSESSED': 'PRODUCT_UNASSESSED'}[product_state]


def product_evidence(rows, base=None):
    chosen = rows[0] if rows else (base or {})
    approved = sorted({srr for row in rows for srr in row.get('approved_srr_accessions', '').split(';') if srr})
    return {
        'product_assessment_basis': ';'.join(sorted({row.get('assessment_basis', '') for row in rows if row.get('assessment_basis')})),
        'product_target_state': chosen.get('product_target_state', ''),
        'product_scope_disposition': ';'.join(sorted({row.get('scope_disposition', '') for row in rows if row.get('scope_disposition')})),
        'product_identity_state': ';'.join(sorted({row.get('identity_state', '') for row in rows if row.get('identity_state')})),
        'product_availability_state': ';'.join(sorted({row.get('availability_state', '') for row in rows if row.get('availability_state')})),
        'product_selection_state': ';'.join(sorted({row.get('selection_state', '') for row in rows if row.get('selection_state')})),
        'product_approval_states': ';'.join(sorted({row.get('approval_states', '') for row in rows if row.get('approval_states')})),
        'product_approved_srr_count': str(len(approved)),
        'product_reason_codes': ';'.join(sorted({code for row in rows for code in row.get('reason_codes', '').split(';') if code})),
        'raw_archive_sha256': chosen.get('raw_archive_sha256', ''),
    }


def preliminary_owner(category, product_state, evidence, safety_flag, dataset):
    """Evidence-derived preliminary ownership; targeted review refines priority cases."""
    if dataset.get('compilation_error'):
        return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'PRODUCT_CAPTURE_OR_COMPILATION_UNAVAILABLE')
    reasons = evidence['product_reason_codes']
    if category in ('CORRECT_TARGET', 'CORRECT_NON_TARGET'):
        return ('', '')
    if category in ('PRODUCT_UNAVAILABLE',):
        if product_state == '':
            if 'SOURCE_ASYMMETRY' in reasons or 'NOT_AVAILABLE' in reasons or 'NOT_PUBLIC' in reasons:
                return ('IDENTITY_SOURCE_INCOMPLETENESS', 'REFERENCE_UNIT_NOT_OBSERVED_OR_LINKED_BY_PRODUCT')
            return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'PRODUCT_HAS_NO_ROW_FOR_REFERENCE_UNIT')
        return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'UNRESOLVED_CAPTURE')
    if 'TEMPORARY_UNAVAILABLE' in reasons or 'TEMP_UNAVAILABLE' in reasons:
        return ('SOURCE_ENVIRONMENT_VARIATION', 'PRODUCT_RECORDED_TEMPORARY_SOURCE_FAILURE')
    if product_state == 'UNRESOLVED':
        if any(marker in reasons for marker in ('NOT_PUBLIC', 'RESTRICTED', 'WITHDRAWN', 'NOT_FOUND', 'MISSING')):
            return ('IDENTITY_SOURCE_INCOMPLETENESS', 'PRODUCT_ABSTAINED_ON_SOURCE_IDENTITY_OR_AVAILABILITY')
        return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'PRODUCT_RECORDED_UNRESOLVED_WITHOUT_SOURCE_MARKER')
    if category in ('INCORRECT_NON_TARGET', 'INCORRECT_TARGET'):
        if 'SOURCE_ASYMMETRY' in reasons or 'NOT_AVAILABLE' in reasons:
            return ('IDENTITY_SOURCE_INCOMPLETENESS', 'DETERMINATE_CONFLICT_WITH_SOURCE_ASYMMETRY_MARKER')
        return ('PRODUCT_IMPLEMENTATION_DEFECT', 'DETERMINATE_PRODUCT_JUDGMENT_DIFFERS_FROM_ACCEPTED_REFERENCE')
    if category in ('PRODUCT_TARGET_ON_UNRESOLVED_REFERENCE', 'PRODUCT_NON_TARGET_ON_UNRESOLVED_REFERENCE'):
        return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'REFERENCE_UNIT_UNRESOLVED')
    if product_state == 'UNASSESSED':
        return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'PRODUCT_DID_NOT_REACH_A_FINAL_MEMBER_ASSESSMENT')
    return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'UNCLASSIFIED_MISMATCH')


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


TARGET_TOTAL_FIELDS = ('correct_target_units', 'excluded_target_units', 'unavailable_target_units',
                       'unresolved_target_units', 'unassessed_target_units')


def target_exclusion_breakdown(per_gse):
    """Keep the two GSE-level exclusion predicates distinct (Owner review 6135698430).

    Returns ``(with_excluded, fully_excluded, open_target_units)`` where
    ``with_excluded`` counts GSEs with at least one reference TARGET member
    definitively excluded and none correctly recognized, ``fully_excluded`` is
    the strict subset where every reference TARGET member of that GSE was
    definitively excluded, and ``open_target_units`` counts the remaining
    UNRESOLVED/UNAVAILABLE/UNASSESSED target members across those GSEs.  The
    strict "every member excluded" claim must never be inferred from the
    "at least one excluded" predicate alone.
    """
    totals = {gse: sum(counts[field] for field in TARGET_TOTAL_FIELDS) for gse, counts in per_gse.items()}
    with_excluded = {gse for gse, counts in per_gse.items()
                     if counts['excluded_target_units'] > 0 and counts['correct_target_units'] == 0}
    fully_excluded = {gse for gse in with_excluded if per_gse[gse]['excluded_target_units'] == totals[gse]}
    open_target_units = sum(per_gse[gse]['unresolved_target_units'] + per_gse[gse]['unavailable_target_units']
                            + per_gse[gse]['unassessed_target_units'] for gse in with_excluded)
    return with_excluded, fully_excluded, open_target_units


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--freeze', action='store_true')
    parser.add_argument('--revise', action='store_true',
                        help='Rewrite the derived comparison outputs and record explicit revision provenance '
                             '(requires an existing frozen comparison identity)')
    parser.add_argument('--revision-reason', default='', help='Reason recorded in comparison_revision_history')
    args = parser.parse_args()
    integrity = require_frozen()
    prior_identity = None
    if integrity.get('comparison_frozen_utc'):
        if not args.revise:
            raise ValueError('Comparison already frozen; pass --revise with --revision-reason for a documented revision')
        if not args.revision_reason:
            raise ValueError('A documented --revision-reason is required to revise a frozen comparison')
        prior_identity = {key: integrity.get(key) for key in (
            'comparison_frozen_utc', 'comparison_member_comparison_sha256', 'comparison_product_only_sha256',
            'comparison_ownership_sha256', 'comparison_metrics_sha256', 'comparison_row_count',
            'comparison_metrics_revision')}
    roster = read_tsv(HERE / 'roster.tsv')
    stratum = {row['gse_accession']: row['stratum'] for row in roster}
    units = reference_units(REPO, integrity)
    facts = gse_facts(REPO, integrity)
    datasets = {row['gse_accession']: row for row in read_tsv(HERE / 'dataset_results.tsv')}
    if set(datasets) != set(stratum):
        raise ValueError('Product dataset results do not cover exactly the accepted roster')
    members, by_key, by_gsm = index_product(HERE)
    approved_links, frozen_links = expected_links(HERE)

    # Consistency: accepted GSE-level projections must equal unit-level counts.
    projected = collections.Counter()
    for unit in units:
        projected[(unit['gse'], unit['unit_state'])] += 1
    for gse, fact in facts.items():
        for state, field in (('TARGET', 'n_target_units'), ('NON_TARGET', 'n_nontarget_units'),
                             ('UNRESOLVED', 'n_unresolved_units')):
            if int(fact[field]) != projected[(gse, state)]:
                raise ValueError(f'accepted reference projection mismatch for {gse}: {field}')

    comparison_rows, ownership_rows, product_only_rows = [], [], []
    comparison_by_key = {}
    consumed = set()
    for unit in units:
        gse, gsm, srx = unit['gse'], unit['gsm'], unit['srx']
        rows, basis = unit_product_rows(unit, by_key, by_gsm)
        product_state, basis = resolve_rows_state(rows, basis)
        has_row = bool(rows)
        category = unit_category(unit['unit_state'], product_state, has_row)
        evidence = product_evidence(rows)
        key = (gse, gsm, srx if srx != 'NO_SRX' else '')
        for row in rows:
            consumed.add((gse, row['gsm_accession'], row['srx_accession']))
        safety = ''
        if unit['unit_state'] == 'NON_TARGET' and evidence['product_approved_srr_count'] not in ('', '0'):
            safety = 'NON_TARGET_UNIT_WITH_APPROVED_RUNS'
        elif unit['unit_state'] == 'UNRESOLVED' and evidence['product_approved_srr_count'] not in ('', '0'):
            safety = 'UNRESOLVED_UNIT_WITH_APPROVED_RUNS'
        elif unit['unit_state'] == 'NON_TARGET' and key in frozen_links:
            safety = 'NON_TARGET_UNIT_IN_FROZEN_EXPECTED_SET'
        elif unit['unit_state'] == 'UNRESOLVED' and key in frozen_links:
            safety = 'UNRESOLVED_UNIT_IN_FROZEN_EXPECTED_SET'
        elif unit['unit_state'] == 'NON_TARGET' and key in approved_links:
            safety = 'NON_TARGET_UNIT_IN_APPROVED_LINK'
        subtype = 'GSM_ONLY' if srx == 'NO_SRX' else 'SRX_LINKED'
        if basis == 'GSM_ONLY_REFERENCE_WITH_PRODUCT_SRX' and product_state == 'TARGET':
            subtype = 'GSM_ONLY_RECOGNIZED_VIA_PRODUCT_SRX'
        row = {'gse_accession': gse, 'stratum': stratum[gse], 'reference_unit_id': unit['unit_id'],
               'reference_gsm': gsm, 'reference_srx': srx, 'reference_unit_state': unit['unit_state'],
               'reference_axis_bulk': unit['axis_bulk'], 'reference_axis_rna': unit['axis_rna'],
               'reference_axis_tech': unit['axis_tech'], 'product_match_basis': basis,
               'product_gsm_present': str(bool(by_gsm.get((gse, gsm)))).upper(),
               'comparison_category': category, 'coverage_subtype': subtype, 'safety_flag': safety,
               **evidence}
        comparison_rows.append(row)
        comparison_by_key[(gse, gsm, srx if srx != 'NO_SRX' else '')] = row
        owner, basis_note = preliminary_owner(category, product_state, evidence, safety, datasets[gse])
        priority = ('P1_NON_TARGET_SAFETY' if safety or category == 'INCORRECT_TARGET' else
                    'P1_TARGET_RECOGNITION_GAP' if category in ('INCORRECT_NON_TARGET', 'PRODUCT_UNAVAILABLE') and unit['unit_state'] == 'TARGET' else
                    'P2_PRODUCT_ABSTENTION' if category in ('PRODUCT_UNRESOLVED', 'PRODUCT_UNASSESSED') and unit['unit_state'] != 'UNRESOLVED' else
                    'P3_UNRESOLVED_REFERENCE' if unit['unit_state'] == 'UNRESOLVED' else '')
        if owner or safety:
            ownership_rows.append({'gse_accession': gse, 'stratum': stratum[gse], 'gsm_accession': gsm,
                                   'srx_accession': srx, 'reference_unit_state': unit['unit_state'],
                                   'product_target_state': product_state, 'priority_class': priority,
                                   'preliminary_owner': owner, 'owner_basis': basis_note,
                                   'product_identity_state': evidence['product_identity_state'],
                                   'product_availability_state': evidence['product_availability_state'],
                                   'product_reason_codes': evidence['product_reason_codes'],
                                   'safety_flag': safety, 'raw_archive_sha256': evidence['raw_archive_sha256']})
    for row in members:
        key = (row['gse_accession'], row['gsm_accession'], row['srx_accession'])
        if key in consumed:
            continue
        product_only_rows.append({
            'gse_accession': row['gse_accession'], 'stratum': stratum[row['gse_accession']],
            'gsm_accession': row['gsm_accession'], 'srx_accession': row['srx_accession'],
            'product_assessment_basis': row['assessment_basis'],
            'product_target_state': row['product_target_state'],
            'final_assay_eligibility_state': row['final_assay_eligibility_state'],
            'scope_disposition': row['scope_disposition'], 'identity_state': row['identity_state'],
            'selection_state': row['selection_state'],
            'approved_srr_accessions': row['approved_srr_accessions'],
            'reason_codes': row['reason_codes'],
            'approved_run_present': str(bool(row['approved_srr_accessions'])).upper(),
            'expected_set_present': str(key in frozen_links or key in approved_links).upper(),
            'raw_archive_sha256': row['raw_archive_sha256']})

    # GSE-level recognition.
    per_gse = collections.defaultdict(lambda: collections.Counter())
    for row in comparison_rows:
        gse = row['gse_accession']
        if row['reference_unit_state'] == 'TARGET':
            if row['comparison_category'] == 'CORRECT_TARGET':
                per_gse[gse]['correct_target_units'] += 1
            elif row['comparison_category'] == 'INCORRECT_NON_TARGET':
                per_gse[gse]['excluded_target_units'] += 1
            elif row['comparison_category'] == 'PRODUCT_UNAVAILABLE':
                per_gse[gse]['unavailable_target_units'] += 1
            elif row['comparison_category'] == 'PRODUCT_UNRESOLVED':
                per_gse[gse]['unresolved_target_units'] += 1
            elif row['comparison_category'] == 'PRODUCT_UNASSESSED':
                per_gse[gse]['unassessed_target_units'] += 1
    for gse, dataset in datasets.items():
        per_gse[gse]['product_any_target'] = int(dataset['target_members'])
    recognized = {gse for gse, counts in per_gse.items() if counts['correct_target_units'] > 0}
    any_target = {gse for gse, counts in per_gse.items() if counts['product_any_target'] > 0}
    false_positive_only = {gse for gse in any_target - recognized}
    fp_units_by_gse = collections.Counter(row['gse_accession'] for row in comparison_rows
                                          if row['comparison_category'] == 'INCORRECT_TARGET')

    with_excluded, fully_excluded, open_target_units = target_exclusion_breakdown(per_gse)
    gse_block = {
        'denominator': len(roster),
        'correct_target_recognition': len(recognized),
        'correct_target_recognition_rate': ratio(len(recognized), len(roster)),
        'product_any_target': len(any_target),
        'false_positive_only_calls': len(false_positive_only),
        'no_target_call_gse': len(set(stratum) - any_target),
        # Owner review 6135698430: report the two exclusion predicates separately.
        'unrecognized_with_excluded_target_gse': len(with_excluded),
        'fully_excluded_target_gse': len(fully_excluded),
        'unrecognized_with_open_target_gse': len(with_excluded - fully_excluded),
        'unrecognized_with_open_target_units': open_target_units,
        'unrecognized_without_correct_evaluated_target': sum(1 for gse in set(stratum) - recognized
                                                             if per_gse[gse]['excluded_target_units'] == 0),
        'unrecognized_with_unavailable_targets': sum(1 for gse in set(stratum) - recognized
                                                     for counts in [per_gse[gse]]
                                                     if counts['unavailable_target_units'] > 0
                                                     and counts['excluded_target_units'] == 0),
        'by_stratum': {s: {'denominator': sum(1 for row in roster if row['stratum'] == s),
                           'correct_target_recognition': sum(1 for gse in recognized if stratum[gse] == s)}
                       for s in ('A', 'B')},
    }

    # Target coverage.
    def bucket_rows(state, subtype=None):
        selected = [row for row in comparison_rows
                    if row['reference_unit_state'] == state and (subtype is None or row['coverage_subtype'].startswith(subtype))]
        return collections.Counter(row['comparison_category'] for row in selected)

    target_counts = bucket_rows('TARGET')
    target_gsm_only = bucket_rows('TARGET', 'GSM_ONLY')
    target_srx = bucket_rows('TARGET', 'SRX_LINKED')
    target_block = {
        'denominator': sum(target_counts.values()),
        'counts': dict(target_counts),
        'gsm_only_denominator': sum(target_gsm_only.values()), 'gsm_only_counts': dict(target_gsm_only),
        'srx_linked_denominator': sum(target_srx.values()), 'srx_linked_counts': dict(target_srx),
        'paired_determinate_sensitivity': ratio(target_counts['CORRECT_TARGET'],
                                                target_counts['CORRECT_TARGET'] + target_counts['INCORRECT_NON_TARGET']),
    }

    nontarget_counts = bucket_rows('NON_TARGET')
    nontarget_block = {
        'denominator': sum(nontarget_counts.values()),
        'counts': dict(nontarget_counts),
        'incorrect_target_rate': ratio(nontarget_counts['INCORRECT_TARGET'], sum(nontarget_counts.values())),
        'paired_determinate_specificity': ratio(nontarget_counts['CORRECT_NON_TARGET'],
                                                nontarget_counts['CORRECT_NON_TARGET'] + nontarget_counts['INCORRECT_TARGET']),
    }
    unresolved_counts = bucket_rows('UNRESOLVED')
    unresolved_block = {'denominator': sum(unresolved_counts.values()), 'counts': dict(unresolved_counts)}

    # Confirmed mixed-assay cohort and the 52 B mixed-unconfirmed GSEs.
    mixed_confirmed = {gse for gse, fact in facts.items() if fact.get('mixed_branch_state') == 'CONFIRMED'}
    mixed_unconfirmed = {gse for gse, fact in facts.items() if fact.get('mixed_branch_state') == 'UNCONFIRMED'}
    if len(mixed_confirmed) != 448 or len(mixed_unconfirmed) != 52:
        raise ValueError('Accepted mixed-assay denominators changed')

    def cohort_block(gses):
        correct = len({gse for gse in gses if gse in recognized})
        fp_units = sum(1 for row in comparison_rows if row['gse_accession'] in gses
                       and row['comparison_category'] == 'INCORRECT_TARGET')
        fp_gse = len({row['gse_accession'] for row in comparison_rows if row['gse_accession'] in gses
                      and row['comparison_category'] == 'INCORRECT_TARGET'})
        return {'denominator': len(gses), 'correct_target_recognition': correct,
                'non_target_sibling_false_inclusion_units': fp_units,
                'non_target_sibling_false_inclusion_gse': fp_gse}

    mixed_block = {'confirmed_mixed_assay_gse': cohort_block(mixed_confirmed),
                   'mixed_unconfirmed_gse': cohort_block(mixed_unconfirmed)}

    # Unsafe scope propagation.
    safety = {'non_target_units_with_approved_runs': 0, 'unresolved_units_with_approved_runs': 0,
              'non_target_units_in_frozen_expected_set': 0, 'unresolved_units_in_frozen_expected_set': 0,
              'non_target_units_in_approved_links': 0, 'non_target_approved_srr_count': 0,
              'product_only_member_rows': len(product_only_rows),
              'product_only_member_rows_with_approved_runs': sum(1 for row in product_only_rows if row['approved_run_present'] == 'TRUE'),
              'product_only_member_rows_in_expected_set': sum(1 for row in product_only_rows if row['expected_set_present'] == 'TRUE')}
    for row in comparison_rows:
        key = (row['gse_accession'], row['reference_gsm'],
               row['reference_srx'] if row['reference_srx'] != 'NO_SRX' else '')
        if row['reference_unit_state'] == 'NON_TARGET':
            if row['product_approved_srr_count'] not in ('', '0'):
                safety['non_target_units_with_approved_runs'] += 1
                safety['non_target_approved_srr_count'] += int(row['product_approved_srr_count'])
            if key in frozen_links:
                safety['non_target_units_in_frozen_expected_set'] += 1
            if key in approved_links:
                safety['non_target_units_in_approved_links'] += 1
        elif row['reference_unit_state'] == 'UNRESOLVED':
            if row['product_approved_srr_count'] not in ('', '0'):
                safety['unresolved_units_with_approved_runs'] += 1
            if key in frozen_links:
                safety['unresolved_units_in_frozen_expected_set'] += 1

    # Pre-transfer reachability, fixed 1,000-GSE denominator.
    reachability = collections.Counter()
    for gse, dataset in datasets.items():
        if 'Unavailable' in dataset.get('compilation_error', '') or dataset.get('compilation_error'):
            reachability['CAPTURE_OR_COMPILATION_UNAVAILABLE'] += 1
        elif dataset['last_record_stage'] == 'metadata_preflight':
            if dataset['metadata_validation_state'] == 'PASS' and int(dataset['pretransfer_reference_rows']) > 0:
                reachability['SUPPORTED_FROZEN_NONEMPTY_EXPECTED_SET'] += 1
            elif dataset['metadata_validation_state'] == 'PASS':
                reachability['PREFLIGHT_PASS_METADATA_ONLY_OR_EMPTY'] += 1
            elif dataset['metadata_validation_state'] == 'STOPPED_FOR_REVIEW':
                reachability['PREFLIGHT_STOPPED_FOR_REVIEW'] += 1
            else:
                reachability['PREFLIGHT_OTHER_STATE'] += 1
        elif dataset['last_record_stage'] == 'identity_resolution':
            reachability['NOT_REACHED_PREFLIGHT_IDENTITY'] += 1
        elif dataset['last_record_stage'] == 'geo_discovery':
            reachability['NOT_REACHED_PREFLIGHT_DISCOVERY'] += 1
        else:
            reachability['NOT_REACHED_PREFLIGHT_OTHER'] += 1
    recognized_reach = collections.Counter()
    for gse in recognized:
        if 'Unavailable' in datasets[gse].get('compilation_error', '') or datasets[gse].get('compilation_error'):
            recognized_reach['CAPTURE_OR_COMPILATION_UNAVAILABLE'] += 1
        elif datasets[gse]['metadata_validation_state'] == 'PASS' and int(datasets[gse]['pretransfer_reference_rows']) > 0:
            recognized_reach['SUPPORTED_FROZEN_NONEMPTY_EXPECTED_SET'] += 1
        elif datasets[gse]['last_record_stage'] != 'metadata_preflight':
            recognized_reach['NOT_REACHED_PREFLIGHT'] += 1
        else:
            recognized_reach['PREFLIGHT_WITHOUT_SUPPORTED_NONEMPTY_SET'] += 1
    reachability_block = {'denominator': len(datasets), 'counts': dict(reachability),
                          'correctly_recognized_gse_denominator': len(recognized),
                          'correctly_recognized_gse_counts': dict(recognized_reach)}

    # Secondary paired-determinate confusion matrix, exact keys only.
    pairs = [(row['reference_unit_state'], row['product_target_state']) for row in comparison_rows
             if row['reference_unit_state'] in ('TARGET', 'NON_TARGET') and row['product_target_state']]
    secondary = confusion_counts(pairs)
    secondary['excluded_reference_target_without_product_state'] = sum(
        1 for row in comparison_rows if row['reference_unit_state'] == 'TARGET' and not row['product_target_state'])

    execution = collections.Counter()
    journal = read_tsv(HERE / 'execution_results.tsv')

    def observation_key(row):
        valid = int(bool(row.get('raw_archive') and row.get('entry_exit_code') and not row.get('capture_error')))
        completed = int(row.get('entry_exit_code') == '0')
        validation_pass = int(row.get('metadata_validation_state') == 'PASS')
        stage_quality = {'metadata_preflight': 3, 'identity_resolution': 2,
                         'geo_discovery': 1}.get(row.get('last_record_stage'), 0)
        return (valid, completed, validation_pass, stage_quality,
                row.get('ended_utc') or row.get('started_utc') or '')

    latest = {}
    for row in journal:
        previous = latest.get(row['gse_accession'])
        if previous is None or observation_key(row) >= observation_key(previous):
            latest[row['gse_accession']] = row
    for row in latest.values():
        execution['accounted_gse'] += 1
        execution['stage_' + (row['last_record_stage'] or 'none')] += 1
        execution['exit_' + (row['entry_exit_code'] or 'none')] += 1
        execution['auth_' + str(row['authorization_reached']).lower()] += 1
        if row['capture_error']:
            execution['capture_error_gse'] += 1
    execution['journal_attempt_rows'] = len(journal)
    execution['attempts_over_1_per_gse'] = len(journal) - len(latest)
    execution['read_file_transfers_authorized'] = sum(int(row['read_file_transfers_authorized']) for row in journal)
    # Issue #31 requires both the first-attempt and the selected-final outcome.
    first_attempt = {}
    for row in journal:
        first_attempt.setdefault(row['gse_accession'], row)
    for label, source in (('first_attempt', first_attempt), ('selected_final', latest)):
        for row in source.values():
            execution[f'{label}_stage_' + (row['last_record_stage'] or 'none')] += 1
            execution[f'{label}_validation_' + (row['metadata_validation_state'] or 'none')] += 1

    metrics = {'stage': integrity['stage'], 'stage_contract': integrity['stage_contract'],
               'product': {'version': integrity['formal_version'], 'release_identity': integrity['formal_release_identity'],
                           'archive_sha256': integrity['formal_archive_sha256'], 'tag': integrity['formal_tag']},
               'accepted_reference': {'commit': integrity['accepted_stage30_commit'],
                                      'cohort_sha256': integrity['cohort_sha256'],
                                      'gse_reference_sha256': integrity['gse_reference_sha256'],
                                      'units_cohort_sha256': integrity['units_cohort_sha256']},
               'execution': dict(execution),
               'gse_recognition': gse_block,
               'target_member_coverage': target_block,
               'non_target_protection': nontarget_block,
               'reference_unresolved_units': unresolved_block,
               'mixed_assay_cohorts': mixed_block,
               'unsafe_scope_propagation': safety,
               'pretransfer_reachability': reachability_block,
               'paired_determinate_confusion': secondary,
               'comparison_rows': len(comparison_rows), 'product_only_member_rows': len(product_only_rows),
               'reference_unit_state_totals': {'TARGET': sum(target_counts.values()),
                                               'NON_TARGET': sum(nontarget_counts.values()),
                                               'UNRESOLVED': sum(unresolved_counts.values())}}

    write_tsv(HERE / 'member_comparison.tsv', COMPARISON_FIELDS, comparison_rows)
    write_tsv(HERE / 'product_only_members.tsv', PRODUCT_ONLY_FIELDS, product_only_rows)
    write_tsv(HERE / 'ownership_evidence.tsv', OWNERSHIP_FIELDS, ownership_rows)
    (HERE / 'stage_c_metrics.json').write_text(json.dumps(metrics, indent=2, sort_keys=True) + '\n')
    if args.freeze or args.revise:
        new_hashes = {
            'comparison_member_comparison_sha256': sha_file(HERE / 'member_comparison.tsv'),
            'comparison_product_only_sha256': sha_file(HERE / 'product_only_members.tsv'),
            'comparison_ownership_sha256': sha_file(HERE / 'ownership_evidence.tsv'),
            'comparison_metrics_sha256': sha_file(HERE / 'stage_c_metrics.json'),
        }
        if args.revise:
            revision = int(prior_identity.get('comparison_metrics_revision') or 1) + 1
            integrity.setdefault('comparison_revision_history', []).append({
                'revision': revision,
                'revised_utc': datetime.now(timezone.utc).isoformat(),
                'reason': args.revision_reason,
                'prior': prior_identity,
                'current_raw_observations_untouched': True,
                'prior_baseline_commit': 'e479c2af4498bc1d45eea2cba676a915aeda697f',
                'files_rewritten': {name: value for name, value in new_hashes.items()},
            })
            integrity['comparison_metrics_revision'] = revision
            integrity['unrecognized_with_excluded_target_gse'] = gse_block['unrecognized_with_excluded_target_gse']
            integrity['fully_excluded_target_gse'] = gse_block['fully_excluded_target_gse']
            integrity['unrecognized_with_open_target_gse'] = gse_block['unrecognized_with_open_target_gse']
        else:
            integrity['comparison_frozen_utc'] = datetime.now(timezone.utc).isoformat()
            integrity['comparison_metrics_revision'] = 1
        integrity.update(new_hashes, comparison_row_count=len(comparison_rows))
        (HERE / 'integrity.json').write_text(json.dumps(integrity, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'comparison_rows': len(comparison_rows), 'product_only_rows': len(product_only_rows),
                      'ownership_rows': len(ownership_rows),
                      'gse_recognition': gse_block['correct_target_recognition'],
                      'unrecognized_with_excluded_target_gse': gse_block['unrecognized_with_excluded_target_gse'],
                      'fully_excluded_target_gse': gse_block['fully_excluded_target_gse'],
                      'unrecognized_with_open_target_gse': gse_block['unrecognized_with_open_target_gse'],
                      'target_correct': target_counts['CORRECT_TARGET'],
                      'nontarget_false_target': nontarget_counts['INCORRECT_TARGET'],
                      'frozen': args.freeze, 'revised': args.revise}, indent=1))


if __name__ == '__main__':
    main()
