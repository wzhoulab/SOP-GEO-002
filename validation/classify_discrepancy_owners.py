#!/usr/bin/env python3
"""Bind every material comparison discrepancy to an evidence owner.

This is a deterministic evidence compiler.  It consumes the already frozen
independent reference answers and installed-Formal product rows; it does not
change either scientific judgment.  The precedence keeps source/identity
limitations and explicit product conflicts visible before assigning a
classification mismatch to either implementation or oracle ownership.
"""
import argparse
import collections
import csv
import hashlib
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
FIELDS = [
    'gse_accession', 'gsm_accession', 'srx_accession',
    'owner_classification', 'owner_evidence', 'owner_rationale',
    'comparison_inputs_sha256',
]
OWNERS = {
    'PRODUCT_IMPLEMENTATION_DEFECT',
    'REFERENCE_ORACLE_ERROR',
    'SOURCE_ENVIRONMENT_VARIATION',
    'IDENTITY_SOURCE_INCOMPLETENESS',
    'SCIENTIFIC_CONTRACT_COUNTEREXAMPLE_AMBIGUITY',
    'EVIDENCE_INSUFFICIENT_TO_DECIDE',
}


def key(row):
    return tuple(row[name] for name in ('gse_accession', 'gsm_accession', 'srx_accession'))


def table(path):
    with path.open(newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle, delimiter='\t'))


def identity(integrity):
    inputs = {
        name: integrity[name]
        for name in sorted(integrity)
        if name.startswith(('cohort_manifest_sha256', 'reference_', 'product_'))
        and name.endswith('sha256')
    }
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def classify(row):
    # Preserve the most specific non-scientific owner first.  A missing SRX
    # is an acquisition/source condition even when the product emitted a
    # fallback state; an ambiguous parent remains an identity limitation.
    if row['assessment_basis'] == 'AMBIGUOUS_SRX_PARENT':
        return (
            'IDENTITY_SOURCE_INCOMPLETENESS',
            'Formal assessment_basis=AMBIGUOUS_SRX_PARENT; product_raw_archive_sha256=%s; '
            'reference_input_sha256=%s' % (row['product_raw_archive_sha256'], row['reference_input_sha256']),
            'The supported product path could not establish one canonical SRX parent for this GSM. '
            'The member remains UNASSESSED and the identity gap is retained without inferring a scientific state.'
        )
    if row['product_disposition'] == 'scientific_conflict':
        return (
            'SCIENTIFIC_CONTRACT_COUNTEREXAMPLE_AMBIGUITY',
            'product_disposition=scientific_conflict; reference_reason=%s; discrepancies=%s; '
            'reference_input_sha256=%s; product_raw_archive_sha256=%s' % (
                row['reference_reason'], row['discrepancies'], row['reference_input_sha256'],
                row['product_raw_archive_sha256']),
            'The installed Formal product recorded a scientific conflict for this member. '
            'The conflicting source axes are preserved as a counterexample for contract-owner review; '
            'no contract rule was changed to force agreement.'
        )
    if row['assessment_basis'] == 'FINAL_GSM_NO_OBSERVED_SRX':
        return (
            'SOURCE_ENVIRONMENT_VARIATION',
            'assessment_basis=FINAL_GSM_NO_OBSERVED_SRX; reference_input_sha256=%s; '
            'product_raw_archive_sha256=%s' % (row['reference_input_sha256'], row['product_raw_archive_sha256']),
            'The supported pre-transfer acquisition path retained no observed SRX for this GSM at Formal '
            'evaluation time.  The discrepancy is therefore owned by source/acquisition variation, with '
            'the retained independent source record and zero-read boundary left unchanged.'
        )
    if row['reference_target_state'] == 'NON_TARGET' and row['product_target_state'] == 'TARGET':
        return (
            'PRODUCT_IMPLEMENTATION_DEFECT',
            'reference_reason=%s; reference_axes=%s/%s/%s; product_disposition=%s; '
            'product_sources_bound_by_archive=%s; reference_input_sha256=%s' % (
                row['reference_reason'], row['reference_observation_admission'],
                row['reference_task_admission'], row['reference_technology_admission'],
                row['product_disposition'], row['product_raw_archive_sha256'],
                row['reference_input_sha256']),
            'The independent GEO/SRA/ENA review provides an explicit exclusion axis, while the installed '
            'v1.6.0 Formal recorded TARGET.  This is assigned to the product implementation/classifier; '
            'the frozen scientific contract and independent reference answer remain unchanged.'
        )
    if row['reference_target_state'] == 'TARGET' and row['product_target_state'] == 'NON_TARGET':
        return (
            'REFERENCE_ORACLE_ERROR',
            'reference_reason=%s; reference_axes=%s/%s/%s; product_disposition=%s; '
            'product_sources_bound_by_archive=%s; reference_input_sha256=%s' % (
                row['reference_reason'], row['reference_observation_admission'],
                row['reference_task_admission'], row['reference_technology_admission'],
                row['product_disposition'], row['product_raw_archive_sha256'],
                row['reference_input_sha256']),
            'The frozen independent answer is TARGET, but the product retained a determinate explicit '
            'exclusion disposition.  The source-review oracle and product evidence disagree; this row is '
            'preserved as a reference-oracle defect for correction review rather than silently changing the contract.'
        )
    return (
        'EVIDENCE_INSUFFICIENT_TO_DECIDE',
        'reference_state=%s; product_state=%s; reference_reason=%s; product_disposition=%s; '
        'discrepancies=%s; reference_input_sha256=%s; product_raw_archive_sha256=%s' % (
            row['reference_target_state'], row['product_target_state'], row['reference_reason'],
            row['product_disposition'], row['discrepancies'], row['reference_input_sha256'],
            row['product_raw_archive_sha256']),
        'The retained records disagree on an axis or contain an unresolved assessment without a unique '
        'evidence-based owner.  It remains explicitly unresolved; no target state or scientific contract '
        'rule is inferred from the disagreement.'
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=pathlib.Path, default=HERE / 'discrepancy_owners.tsv')
    args = parser.parse_args()
    integrity = json.loads((HERE / 'integrity.json').read_text())
    if not integrity.get('reference_frozen_utc') or not integrity.get('product_frozen_utc'):
        raise ValueError('Reference and product inputs must be frozen before ownership classification')
    comparison = table(HERE / 'scientific_comparison.tsv')
    references = {key(row): row for row in table(HERE / 'reference_member_answers.tsv')}
    products = {key(row): row for row in table(HERE / 'member_results.tsv')}
    comparison_identity = identity(integrity)
    material = [row for row in comparison if row['discrepancies']]
    rows = []
    counts = collections.Counter()
    for row in material:
        joined = dict(row)
        joined.update({
            'reference_input_sha256': references.get(key(row), {}).get('reference_input_sha256', row['reference_input_sha256']),
            'product_raw_archive_sha256': products.get(key(row), {}).get('raw_archive_sha256', row['product_raw_archive_sha256']),
        })
        owner, evidence, rationale = classify(joined)
        if owner not in OWNERS or not evidence or not rationale:
            raise ValueError('Invalid ownership result for ' + repr(key(row)))
        rows.append(dict(
            gse_accession=row['gse_accession'], gsm_accession=row['gsm_accession'],
            srx_accession=row['srx_accession'], owner_classification=owner,
            owner_evidence=evidence, owner_rationale=rationale,
            comparison_inputs_sha256=comparison_identity))
        counts[owner] += 1
    if len(rows) != len(material):
        raise ValueError('Ownership rows do not cover every material discrepancy')
    rows.sort(key=key)
    with args.output.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({
        'material_rows': len(rows),
        'owner_counts': dict(sorted(counts.items())),
        'comparison_inputs_sha256': comparison_identity,
        'output': str(args.output),
    }, sort_keys=True))


if __name__ == '__main__':
    main()
