#!/usr/bin/env python3
"""Exercise the exact installed v1.6.1 Formal entry for the accepted Stage #30 cohort.

Stage C (Issue #31): every one of the 1,000 Owner-accepted TARGET-bearing GSEs
is invoked through the real installed `SOP-GEO-002` command from an isolated
Stage-owned HOME.  The only automated responses are the normal `All` selection
and `Quit` at the later acquisition-authorization prompt, after the complete
pre-transfer candidate has been captured.  This harness never sends Proceed;
it never authorizes or transfers reads.

The historical runner hardcoded v1.6.0 release identity and the first-round
roster.  This Stage C adaptation checks the exact installed v1.6.1 identity
(bundle identity, payload hashes, release identity) and the frozen
execution-only Stage C roster instead; it keeps the historical append-only
journal, retry-selection and capture conventions.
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
FIELDS = ['gse_accession', 'source_stage', 'position', 'started_utc', 'ended_utc',
          'installed_version', 'release_identity', 'entry_exit_code', 'selection_sent',
          'authorization_reached', 'last_record_stage', 'discovery_result', 'discovery_reason',
          'identity_result', 'identity_reason', 'metadata_validation_state', 'approved_srr_count',
          'expected_file_count', 'raw_archive', 'raw_archive_sha256', 'capture_error',
          'read_file_transfers_authorized']


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def hash_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def write_integrity(integrity):
    (HERE / 'integrity.json').write_text(json.dumps(integrity, indent=2, sort_keys=True) + '\n')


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


def archive_candidate(source, raw_root, gse):
    # This Stage never accepts a read-file payload, even if the harness is wrong.
    if any(path.name.lower().endswith(('.fastq', '.fq', '.fastq.gz', '.fq.gz'))
           for path in source.rglob('*') if path.is_file()):
        raise RuntimeError('READ_FILE_PAYLOAD_FORBIDDEN')
    raw_root.mkdir(parents=True, exist_ok=True)
    target = raw_root / f'{gse}-{source.name}.tar.gz'
    with tarfile.open(target, 'w:gz') as archive:
        archive.add(source, arcname=source.name)
    return target, hash_file(target)


def run_one(gse, stratum, position, home, raw_root, command, version, identity, timeout):
    output_root = home / 'Lab_Project' / 'Public_GEO_RNAseq_FASTQ'
    output_root.mkdir(parents=True, exist_ok=True)
    before = set(output_root.glob(f'.{gse}.candidate.*'))
    log_root = raw_root / 'entry_logs'
    log_root.mkdir(parents=True, exist_ok=True)
    log_path = log_root / f'{gse}-{uuid.uuid4().hex[:12]}.log'
    env = dict(os.environ, HOME=str(home), SOP_GEO_002_FORMAL_ROOT=str(output_root),
               PYTHONDONTWRITEBYTECODE='1')
    env.pop('SOP_GEO_002_ROOT', None)  # The installed release must own execution.
    started = utc_now()
    row = dict.fromkeys(FIELDS, '')
    row.update(gse_accession=gse, source_stage=stratum, position=position, started_utc=started,
               installed_version=version, release_identity=identity,
               selection_sent='FALSE', authorization_reached='FALSE',
               read_file_transfers_authorized='0')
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
                    captured = archive_candidate(candidate, raw_root / 'pretransfer', gse)
                    _record_product_rows(candidate, row)
                except Exception as error:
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
            captured = archive_candidate(candidate, raw_root / 'stopped', gse)
        except Exception as error:
            row['capture_error'] = (row['capture_error'] + ';' if row['capture_error'] else '') + f'POSTRUN_CAPTURE_FAILED:{error}'
    if captured is not None:
        archive, digest = captured
        # Journal keeps the archive identity relative to the declared durable raw root.
        row['raw_archive'], row['raw_archive_sha256'] = str(archive.relative_to(raw_root)), digest
        if row['authorization_reached'] == 'FALSE':
            _record_product_rows(current_candidate(output_root, gse, before), row)
    return row


def _record_product_rows(root, row):
    meta = root / '01_metadata'
    discovery = one_tsv(meta / 'discovery_summary.tsv')
    identity = one_tsv(meta / 'identity_summary.tsv')
    preflight = one_tsv(root / 'work' / 'metadata-validation' / 'metadata_validation_summary.tsv')
    row['discovery_result'] = discovery.get('run_result', '')
    row['discovery_reason'] = discovery.get('reason_codes', '')
    row['identity_result'] = identity.get('top_level_result', '')
    row['identity_reason'] = identity.get('reason_codes', '')
    row['metadata_validation_state'] = preflight.get('validation_state', '')
    row['approved_srr_count'] = preflight.get('approved_srr_count', '') or identity.get('approved_srr_count', '')
    row['expected_file_count'] = preflight.get('expected_file_count', '')
    row['last_record_stage'] = ('metadata_preflight' if preflight else
                                'identity_resolution' if identity else
                                'geo_discovery' if discovery else 'entry_without_record')


def _observation_key(row):
    # A later observer can finish an older, failed or stopped capture after a
    # completed retry has already finished. A valid archive alone is therefore
    # insufficient: a completed Formal path (exit 0) is the stronger current
    # observation, while all rows remain in the append-only journal.
    valid = bool(row.get('raw_archive') and row.get('entry_exit_code') and not row.get('capture_error'))
    completed = int(row.get('entry_exit_code') == '0')
    validation_pass = int(row.get('metadata_validation_state') == 'PASS')
    stage_quality = {'metadata_preflight': 3, 'identity_resolution': 2,
                     'geo_discovery': 1}.get(row.get('last_record_stage'), 0)
    return (int(valid), completed, validation_pass, stage_quality,
            row.get('ended_utc') or row.get('started_utc') or '')


def select_todo(targets, completed, attempts, max_attempts):
    """Pending work for an automatic pass.

    A GSE is pending when its latest observation is incomplete (no exit code or
    a capture error) and it has fewer retained attempts than the predeclared
    bound.  Exhausted GSEs stay explicitly accounted for by their retained
    journal rows instead of being silently retried forever.
    """
    todo = []
    for item in targets:
        gse = item['gse_accession']
        row = completed.get(gse)
        incomplete = row is None or not row['entry_exit_code'] or row['capture_error']
        if incomplete and attempts.get(gse, 0) < max_attempts:
            todo.append(item)
        elif incomplete:
            print(f'{gse} attempts exhausted ({attempts.get(gse, 0)}); retained as an explicit bounded failure',
                  flush=True)
    return todo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', required=True, type=pathlib.Path)
    parser.add_argument('--raw-root', required=True, type=pathlib.Path)
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument('--timeout', type=int, default=172800)
    parser.add_argument('--max-attempts', type=int, default=3,
                        help='Bound on retained attempts per GSE for automatic passes (default 3)')
    parser.add_argument('--output', type=pathlib.Path, default=HERE / 'execution_results.tsv')
    parser.add_argument('--gse', action='append', default=[],
                        help='Run only this accepted GSE; repeat for focused rechecks')
    parser.add_argument('--rerun', action='store_true',
                        help='Append a new focused observation even when this output already records the GSE')
    args = parser.parse_args()
    home = args.home.resolve()
    raw_root = args.raw_root.resolve()
    integrity = json.loads((HERE / 'integrity.json').read_text())
    if not (HERE / 'roster.tsv').is_file() or hash_file(HERE / 'roster.tsv') != integrity['roster_sha256']:
        raise RuntimeError('Frozen Stage C roster checksum mismatch')
    if integrity.get('product_frozen_utc') or integrity.get('comparison_frozen_utc'):
        raise RuntimeError('Stage C results are frozen; focused rechecks require a fresh Stage-owned journal')
    recorded_raw_root = integrity.get('raw_root')
    if recorded_raw_root and recorded_raw_root != str(raw_root):
        raise RuntimeError('Raw evidence root differs from the recorded durable root')
    if not recorded_raw_root:
        integrity['raw_root'] = str(raw_root)
        write_integrity(integrity)
    manifest_path = home / '.local/share/SOP-GEO-002/INSTALL_MANIFEST.json'
    manifest = json.loads(manifest_path.read_text())
    command = home / '.local/bin/SOP-GEO-002'
    if (manifest.get('version') != integrity['formal_version'] or
        manifest.get('release_identity') != integrity['formal_release_identity'] or
        not command.is_file() or not (home / manifest['active_release_path']).is_dir()):
        raise RuntimeError('Exact installed v1.6.1 Formal identity is unavailable')
    for item in manifest['files']:
        path = home / item['path']
        if not path.is_file() or hash_file(path) != item['sha256']:
            raise RuntimeError('Installed Formal payload identity mismatch: ' + item['path'])
    with (HERE / 'roster.tsv').open(encoding='utf-8', newline='') as handle:
        scope = list(csv.DictReader(handle, delimiter='\t'))
    targets = scope
    if args.gse:
        requested = set(args.gse)
        if requested - {item['gse_accession'] for item in scope}:
            raise RuntimeError('Focused recheck includes a GSE outside the accepted Stage #30 cohort')
        targets = [item for item in targets if item['gse_accession'] in requested]
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    completed = {}
    attempts = {}
    if output.is_file():
        with output.open(encoding='utf-8', newline='') as handle:
            for item in csv.DictReader(handle, delimiter='\t'):
                attempts[item['gse_accession']] = attempts.get(item['gse_accession'], 0) + 1
                previous = completed.get(item['gse_accession'])
                if previous is None or _observation_key(item) >= _observation_key(previous):
                    completed[item['gse_accession']] = item
    todo = targets if args.rerun else select_todo(targets, completed, attempts, args.max_attempts)
    if args.limit:
        todo = todo[:args.limit]
    for item in todo:
        row = run_one(item['gse_accession'], item['stratum'], item['position'], home, raw_root,
                      command, manifest['version'], manifest['release_identity'], args.timeout)
        if row['read_file_transfers_authorized'] != '0':
            raise RuntimeError('Read transfer authorization boundary changed: ' + row['gse_accession'])
        with output.open('a', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter='\t', lineterminator='\n')
            if handle.tell() == 0:
                writer.writeheader()
            writer.writerow(row)
        print(f"{row['gse_accession']} exit={row['entry_exit_code']} stage={row['last_record_stage']} "
              f"capture={row['raw_archive']}", flush=True)


if __name__ == '__main__':
    main()
