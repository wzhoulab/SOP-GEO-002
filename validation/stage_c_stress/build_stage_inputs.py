#!/usr/bin/env python3
"""Freeze the Stage C execution roster and identity from the accepted Issue #30 inputs.

Stage C (Issue #31) runs the exact installed v1.6.1 Formal against the 1,000
GSEs that Issue #30 independently accepted.  This builder opens the accepted
cohort only to extract GSE membership, accepted order and the A/B GEO selection
stratum; the roster intentionally carries **no** reference scientific label,
target ID, or other output steering.  The accepted cohort/reference bytes are
verified against the Owner-accepted SHA-256 identities and are never rewritten.

The runner and compiler verify this roster and identity before touching any
product invocation; the scientific comparator opens the accepted reference
evidence only after the product observations are frozen.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pathlib
import platform
import subprocess
import sys
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]

ACCEPTED_STAGE30_COMMIT = '0a3a544e5e6ade05c7abd333b4bbbb6466f3f8b9'
ACCEPTED_COHORT = ('validation/stage30_ai_reference/cohort/new_cohort.tsv',
                   '8b7b61d0ca1976e8a8f5bb7763cb5838dedd62bda5ffecfd82cf53dedb6fee4b')
ACCEPTED_GSE_REFERENCE = ('validation/stage30_ai_reference/reference/gse_reference.tsv',
                          'c11d06264d416d596df0e1e81b44873c82d48788c2f2ee04e39ce5fb3b6978d1')
ACCEPTED_UNITS = ('validation/stage30_ai_reference/reference/units_cohort.tsv.gz',
                  'a6d6a4d79eb1ffcadbfe152a2200ec236f9923eefe2509135e11048da5102667')

FORMAL_VERSION = '1.6.1'
FORMAL_RELEASE_IDENTITY = '3d461d976ca42bc3c28bc7ff70b7dc8a75b2a45b3129adaf56ea4ace8c2e4a8c'
FORMAL_ARCHIVE_SHA256 = '68973d30b491d869484ba02ad326344544e8377936bc0f2675e102439893a677'
FORMAL_TAG = 'v1.6.1'
FORMAL_TAG_COMMIT = '5034c368bb4957985bf5916e94ad0b3eadc75c7b'

ROSTER_FIELDS = ('position', 'stratum', 'gse_accession')


def sha_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def locate_repo_root(explicit):
    """The accepted inputs live inside the Stage C worktree checkout."""
    root = pathlib.Path(explicit).resolve() if explicit else REPO
    for relative, _ in (ACCEPTED_COHORT, ACCEPTED_GSE_REFERENCE, ACCEPTED_UNITS):
        if not (root / relative).is_file():
            raise SystemExit(f'accepted Stage #30 input is missing under {root}: {relative}')
    return root


def verify_accepted_inputs(repo):
    identities = {}
    for relative, digest in (ACCEPTED_COHORT, ACCEPTED_GSE_REFERENCE, ACCEPTED_UNITS):
        actual = sha_file(repo / relative)
        if actual != digest:
            raise SystemExit(f'accepted identity mismatch: {relative}\n  expected {digest}\n  actual   {actual}')
        identities[digest_key(relative)] = {'path': relative, 'sha256': actual}
    return identities


def digest_key(relative):
    name = pathlib.Path(relative).name
    return {'new_cohort.tsv': 'cohort_sha256',
            'gse_reference.tsv': 'gse_reference_sha256',
            'units_cohort.tsv.gz': 'units_cohort_sha256'}[name]


def build_roster(repo):
    rows = []
    with (repo / ACCEPTED_COHORT[0]).open(encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle, delimiter='\t'):
            rows.append({'position': row['position'], 'stratum': row['stratum'],
                         'gse_accession': row['gse_accession']})
    if len(rows) != 1000 or len({row['gse_accession'] for row in rows}) != 1000:
        raise SystemExit('accepted cohort is not exactly 1,000 distinct GSE')
    strata = {stratum: sum(1 for row in rows if row['stratum'] == stratum) for stratum in ('A', 'B')}
    if strata != {'A': 500, 'B': 500}:
        raise SystemExit(f'accepted cohort strata are not A500/B500: {strata}')
    if [row['position'] for row in rows] != [str(index) for index in range(1, 1001)]:
        raise SystemExit('accepted cohort position column is not the frozen 1..1000 order')
    return rows, strata


def host_facts():
    def run(command):
        try:
            return subprocess.run(command, capture_output=True, text=True, timeout=30,
                                  check=False).stdout.strip().splitlines()
        except (OSError, subprocess.SubprocessError):
            return []
    facts = {'platform': platform.platform(), 'uname': run(['uname', '-srm']),
             'python': run([sys.executable, '--version']),
             'Rscript': run(['Rscript', '--version']),
             'java': run(['java', '-version']),
             'nextflow': run(['nextflow', '-version']),
             'wget': run(['wget', '--version'])}
    return {key: value[0] if value else '' for key, value in facts.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=pathlib.Path, default=None)
    parser.add_argument('--check', action='store_true',
                        help='verify existing roster/integrity without rewriting them')
    args = parser.parse_args()
    repo = locate_repo_root(args.repo_root)
    identities = verify_accepted_inputs(repo)
    rows, strata = build_roster(repo)
    roster_path = HERE / 'roster.tsv'
    integrity_path = HERE / 'integrity.json'
    if args.check:
        if not roster_path.is_file():
            raise SystemExit('roster.tsv is missing; run without --check first')
        integrity = json.loads(integrity_path.read_text())
        if sha_file(roster_path) != integrity['roster_sha256']:
            raise SystemExit('roster.tsv does not match the frozen roster identity')
        for key, item in identities.items():
            if integrity.get(key) != item['sha256']:
                raise SystemExit('integrity.json accepted-input identity mismatch: ' + key)
        print(json.dumps({'roster_rows': len(rows), 'strata': strata, 'verified': True}))
        return
    body = []
    with roster_path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=ROSTER_FIELDS, delimiter='\t', lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
            body.append('\t'.join(row[field] for field in ROSTER_FIELDS))
    roster_sha = sha_file(roster_path)
    if integrity_path.is_file():
        previous = json.loads(integrity_path.read_text())
        if previous.get('roster_sha256') not in (None, roster_sha):
            raise SystemExit('existing integrity.json binds a different roster; refuse to overwrite frozen identity')
        if previous.get('product_frozen_utc') or previous.get('comparison_frozen_utc'):
            raise SystemExit('existing Stage C run is frozen; refuse to reset its inputs')
        if previous.get('accepted_stage30_commit') != ACCEPTED_STAGE30_COMMIT:
            raise SystemExit('existing integrity.json binds a different accepted commit')
    integrity = {
        'stage': 'SOP-GEO-002 v1.6.2 Stage C installed v1.6.1 target-positive 1,000-GSE zero-reads stress test',
        'stage_contract': 'https://github.com/wzhoulab/SOP-GEO-002/issues/31',
        'accepted_stage30_commit': ACCEPTED_STAGE30_COMMIT,
        'cohort_rows': 1000,
        'cohort_strata': strata,
        'roster_rows': len(rows),
        'roster_sha256': roster_sha,
        'formal_version': FORMAL_VERSION,
        'formal_release_identity': FORMAL_RELEASE_IDENTITY,
        'formal_archive_sha256': FORMAL_ARCHIVE_SHA256,
        'formal_tag': FORMAL_TAG,
        'formal_tag_commit': FORMAL_TAG_COMMIT,
        'read_file_transfers_authorized': 0,
        'created_utc': utc_now(),
        'host': host_facts(),
    }
    for key, item in identities.items():
        integrity[key] = item['sha256']
        integrity[key.replace('_sha256', '_path')] = item['path']
    integrity_path.write_text(json.dumps(integrity, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'roster_rows': len(rows), 'strata': strata, 'roster_sha256': roster_sha,
                      'integrity': str(integrity_path.relative_to(repo)) if integrity_path.is_relative_to(repo)
                      else str(integrity_path)}, indent=1))


if __name__ == '__main__':
    main()
