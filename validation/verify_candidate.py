#!/usr/bin/env python3
"""Drive the installed corrected Candidate entry through focused GSE checks.

This is a validation driver, not a product capability: it starts the actual
installed `SOP-GEO-002` user command from the Candidate home, answers only the
ordinary `All` selection and `Quit` at the later authorization prompt, and
retains the produced candidate archive.  It never sends `Proceed`, so no read
file can be transferred.  The installed identity must match the declared
Candidate release identity; the exact v1.6.0 Formal installation is never used.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import pathlib
import select
import signal
import subprocess
import tarfile
import time
import uuid
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
FIELDS = ['gse_accession', 'source_stage', 'started_utc', 'ended_utc', 'candidate_source_commit',
          'bundle_sha256', 'release_identity', 'entry_exit_code', 'selection_sent',
          'authorization_reached', 'last_record_stage', 'discovery_result', 'identity_result',
          'metadata_validation_state', 'approved_srr_count', 'expected_file_count',
          'raw_archive', 'raw_archive_sha256', 'capture_error', 'read_file_transfers_authorized']


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def hash_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def one_tsv(path):
    if not path.is_file():
        return {}
    try:
        with path.open(encoding='utf-8', newline='') as handle:
            rows = list(csv.DictReader(handle, delimiter='\t'))
        return rows[0] if len(rows) == 1 else {}
    except (OSError, UnicodeError, csv.Error):
        return {}


def current_candidate(root, gse, before):
    found = set(root.glob(f'.{gse}.candidate.*')) - before
    found = [path for path in found if path.is_dir() and not path.is_symlink()]
    if len(found) != 1:
        raise RuntimeError(f'{gse}: expected one new candidate, found {len(found)}')
    return found[0]


def archive_candidate(source, raw_root, gse, bucket):
    if any(path.name.lower().endswith(('.fastq', '.fq', '.fastq.gz', '.fq.gz'))
           for path in source.rglob('*') if path.is_file()):
        raise RuntimeError('READ_FILE_PAYLOAD_FORBIDDEN')
    target_dir = raw_root / bucket
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f'{gse}-{source.name}.tar.gz'
    with tarfile.open(target, 'w:gz') as archive:
        archive.add(source, arcname=source.name)
    return target, hash_file(target)


def record_product_rows(root, row):
    meta = root / '01_metadata'
    discovery = one_tsv(meta / 'discovery_summary.tsv')
    identity = one_tsv(meta / 'identity_summary.tsv')
    preflight = one_tsv(root / 'work' / 'metadata-validation' / 'metadata_validation_summary.tsv')
    row['discovery_result'] = discovery.get('run_result', '')
    row['identity_result'] = identity.get('top_level_result', '')
    row['metadata_validation_state'] = preflight.get('validation_state', '')
    row['approved_srr_count'] = preflight.get('approved_srr_count', '') or identity.get('approved_srr_count', '')
    row['expected_file_count'] = preflight.get('expected_file_count', '')
    row['last_record_stage'] = ('metadata_preflight' if preflight else
                                'identity_resolution' if identity else
                                'geo_discovery' if discovery else 'entry_without_record')


def run_one(gse, stage, home, raw_root, command, identity, commit, bundle_sha, timeout):
    output_root = home / 'Lab_Project' / 'Public_GEO_RNAseq_FASTQ'
    output_root.mkdir(parents=True, exist_ok=True)
    before = set(output_root.glob(f'.{gse}.candidate.*'))
    log_root = raw_root / 'entry_logs'
    log_root.mkdir(parents=True, exist_ok=True)
    log_path = log_root / f'{gse}-candidate-{uuid.uuid4().hex[:12]}.log'
    env = dict(os.environ, HOME=str(home), SOP_GEO_002_FORMAL_ROOT=str(output_root),
               PYTHONDONTWRITEBYTECODE='1')
    env.pop('SOP_GEO_002_ROOT', None)
    row = dict.fromkeys(FIELDS, '')
    row.update(gse_accession=gse, source_stage=stage, started_utc=utc_now(),
               candidate_source_commit=commit, bundle_sha256=bundle_sha, release_identity=identity,
               selection_sent='FALSE', authorization_reached='FALSE', read_file_transfers_authorized='0')
    process = subprocess.Popen([str(command), gse], cwd=home, env=env,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, start_new_session=True, bufsize=0)
    seen = ''
    deadline = time.monotonic() + timeout
    captured = None
    with log_path.open('wb') as log:
        while process.poll() is None:
            if time.monotonic() >= deadline:
                os.killpg(process.pid, signal.SIGTERM)
                row['capture_error'] = 'ENTRY_TIMEOUT'
                break
            ready, _, _ = select.select([process.stdout], [], [], 1)
            if not ready:
                continue
            data = os.read(process.stdout.fileno(), 4096)
            if not data:
                break
            log.write(data)
            log.flush()
            seen = (seen + data.decode('utf-8', errors='replace'))[-8000:]
            if 'Selection: ' in seen and row['selection_sent'] == 'FALSE':
                process.stdin.write(b'A\n')
                process.stdin.flush()
                row['selection_sent'] = 'TRUE'
                seen = ''
            if 'Authorization: ' in seen and row['authorization_reached'] == 'FALSE':
                row['authorization_reached'] = 'TRUE'
                try:
                    candidate = current_candidate(output_root, gse, before)
                    captured = archive_candidate(candidate, raw_root, gse, 'pretransfer')
                    record_product_rows(candidate, row)
                except Exception as error:  # noqa: BLE001 - retained as evidence
                    row['capture_error'] = f'PRETRANSFER_CAPTURE_FAILED:{error}'
                process.stdin.write(b'Q\n')
                process.stdin.flush()
                seen = ''
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        tail = process.stdout.read() or b''
        log.write(tail)
    process.stdin.close()
    process.stdout.close()
    row['entry_exit_code'] = str(process.returncode)
    row['ended_utc'] = utc_now()
    if captured is None:
        try:
            candidate = current_candidate(output_root, gse, before)
            captured = archive_candidate(candidate, raw_root, gse, 'stopped')
        except Exception as error:  # noqa: BLE001
            row['capture_error'] = (row['capture_error'] + ';' if row['capture_error'] else '') + \
                f'POSTRUN_CAPTURE_FAILED:{error}'
    if captured is not None:
        archive, digest = captured
        row['raw_archive'], row['raw_archive_sha256'] = str(archive), digest
        if row['authorization_reached'] == 'FALSE':
            record_product_rows(current_candidate(output_root, gse, before), row)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', required=True, type=pathlib.Path)
    parser.add_argument('--raw-root', required=True, type=pathlib.Path)
    parser.add_argument('--expected-release-identity', required=True)
    parser.add_argument('--bundle-sha256', required=True)
    parser.add_argument('--gse', action='append', required=True)
    parser.add_argument('--timeout', type=int, default=3600)
    parser.add_argument('--output', type=pathlib.Path, default=HERE / 'candidate_focused_execution.tsv')
    args = parser.parse_args()
    home = args.home.resolve()
    manifest = json.loads((home / '.local/share/SOP-GEO-002/INSTALL_MANIFEST.json').read_text())
    command = home / '.local/bin/SOP-GEO-002'
    if manifest.get('release_identity') != args.expected_release_identity:
        raise RuntimeError('Installed candidate identity differs from the declared Candidate identity')
    if manifest.get('version') == '1.6.0' and manifest['release_identity'] == '9a0ed8adc392c1c7dadd76b7e5fa201c7f9ea8c431c6a65f95dcbc3f14ce3b8b':
        raise RuntimeError('Refusing to drive the exact v1.6.0 Formal installation')
    if not command.is_file():
        raise RuntimeError('Candidate launcher is unavailable')
    for item in manifest['files']:
        path = home / item['path']
        if not path.is_file() or hash_file(path) != item['sha256']:
            raise RuntimeError('Installed candidate payload identity mismatch: ' + item['path'])
    commit = subprocess.run(['git', '-C', str(HERE.parent), 'rev-parse', 'HEAD'],
                            capture_output=True, text=True, check=True).stdout.strip()
    with (HERE / 'cohort_manifest.tsv').open(encoding='utf-8', newline='') as handle:
        scope = {row['gse_accession']: row for row in csv.DictReader(handle, delimiter='\t')}
    requested = list(dict.fromkeys(args.gse))
    if set(requested) - set(scope):
        raise RuntimeError('Focused verification includes a GSE outside the locked cohort roster')
    output = args.output.resolve()
    with output.open('w', encoding='utf-8', newline='') as handle:
        csv.DictWriter(handle, fieldnames=FIELDS, delimiter='\t', lineterminator='\n').writeheader()
    for gse in requested:
        row = run_one(gse, scope[gse]['survey_stage'], home, args.raw_root.resolve(), command,
                      args.expected_release_identity, commit, args.bundle_sha256, args.timeout)
        if row['read_file_transfers_authorized'] != '0':
            raise RuntimeError('Read transfer authorization boundary changed: ' + gse)
        with output.open('a', encoding='utf-8', newline='') as handle:
            csv.DictWriter(handle, fieldnames=FIELDS, delimiter='\t', lineterminator='\n').writerow(row)
        print(f"{row['gse_accession']} exit={row['entry_exit_code']} stage={row['last_record_stage']} "
              f"capture={row['raw_archive']}", flush=True)


if __name__ == '__main__':
    main()
