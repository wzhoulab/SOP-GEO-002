#!/usr/bin/env python3
"""Extract independent adjudication inputs from retained official responses only.

No product sample table, assessment, selection, approval, or file-discovery
result is an oracle input. Exact GEO relationships and explicit XML assertions
establish membership; query filenames and shared BioSample identifiers do not.
"""
import argparse
import collections
import csv
import gzip
import hashlib
import io
import json
import pathlib
import re
import tarfile
import xml.etree.ElementTree as ET

HERE = pathlib.Path(__file__).resolve().parent
SCIENTIFIC_FIELDS = {
    'Sample_title', 'Sample_source_name_ch1', 'Sample_characteristics_ch1',
    'Sample_extract_protocol_ch1', 'Sample_treatment_protocol_ch1',
    'Sample_growth_protocol_ch1', 'Sample_molecule_ch1', 'Sample_description',
    'Sample_data_processing', 'Sample_library_strategy', 'Sample_library_source',
    'Sample_library_selection', 'Sample_instrument_model', 'Sample_platform_id',
    'Sample_relation', 'Sample_series_id', 'Sample_organism_ch1',
}
ENA_FIELDS = {
    'experiment_accession', 'experiment_title', 'library_strategy', 'library_source',
    'library_selection', 'library_layout', 'instrument_platform', 'instrument_model',
    'sample_accession', 'sample_alias', 'run_accession',
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def soft_entities(data):
    entities = collections.defaultdict(dict)
    current = None
    for line in gzip.decompress(data).decode('utf-8-sig').splitlines():
        if line.startswith('^') and '=' in line:
            kind, accession = (part.strip() for part in line[1:].split('=', 1))
            current = (kind, accession)
            if accession in entities[kind]:
                raise ValueError('Duplicate SOFT entity: ' + accession)
            entities[kind][accession] = collections.defaultdict(list)
        elif current and line.startswith('!') and '=' in line:
            field, value = (part.strip() for part in line[1:].split('=', 1))
            entities[current[0]][current[1]][field].append(value)
    return entities

def explicit_geo_ids(experiment, sample=None):
    ids = set()
    for element in [experiment, sample]:
        if element is None:
            continue
        for external in element.findall('.//EXTERNAL_ID'):
            if external.get('namespace', '').upper() == 'GEO' and re.fullmatch(r'GSM\d+', external.text or ''):
                ids.add(external.text)
        for link in element.findall('.//XREF_LINK'):
            if (link.findtext('DB', '').lower() in ('geo', 'gds') and
                re.fullmatch(r'GSM\d+', link.findtext('LABEL', ''))):
                ids.add(link.findtext('LABEL'))
        for attr in element.findall('.//EXPERIMENT_ATTRIBUTE'):
            if attr.findtext('TAG', '').lower() == 'geo accession' and re.fullmatch(r'GSM\d+', attr.findtext('VALUE', '')):
                ids.add(attr.findtext('VALUE'))
    return ids

def experiment_facts(experiment, sample=None):
    library = experiment.find('.//LIBRARY_DESCRIPTOR')
    facts = {'title': experiment.findtext('TITLE', '')}
    if library is not None:
        for name in ('LIBRARY_STRATEGY', 'LIBRARY_SOURCE', 'LIBRARY_SELECTION', 'LIBRARY_CONSTRUCTION_PROTOCOL'):
            facts[name.lower()] = library.findtext(name, '')
        layout = library.find('LIBRARY_LAYOUT')
        facts['library_layout'] = [child.tag for child in layout] if layout is not None else []
    facts['instrument_models'] = [node.text or '' for node in experiment.findall('.//INSTRUMENT_MODEL')]
    platform = experiment.find('PLATFORM')
    facts['instrument_platforms'] = [child.tag for child in platform] if platform is not None else []
    if sample is not None:
        attributes = []
        for attribute in sample.findall('.//SAMPLE_ATTRIBUTE'):
            tag = attribute.findtext('TAG', '')
            normalized = tag.lower().replace('_', ' ').replace('-', ' ')
            # Retain declarations needed for the scientific axes. Contact and
            # personal identifiers are outside this reference review consumer.
            # Genotype, expression and fraction/agent context can assign a
            # shared protocol's branch to the current library. Role context
            # cannot by itself supply a missing positive scientific axis.
            if (re.search(r'protocol|antibody|library|rna|cell|tissue|source|growth|treatment|organism|sample type|assay|sequenc|material|molecule|purif|isolation|genotype|strain|condition|differentiation|fraction|express|agent|background', normalized) and
                    not re.search(r'contact|email|address|phone|donor|patient|subject', normalized)):
                attributes.append({'tag': tag, 'value': attribute.findtext('VALUE', '')})
        facts['explicitly_linked_sample'] = {
            'sample_accession': sample.get('accession', ''),
            'scientific_name': sample.findtext('.//SCIENTIFIC_NAME', ''),
            'taxon_id': sample.findtext('.//TAXON_ID', ''),
            'sample_description': sample.findtext('DESCRIPTION', ''),
            'scientific_attributes': attributes,
        }
    return facts


def latest_invocations(rows):
    """Select the latest retained observation by completion chronology.

    Resumed observers can append an older invocation after a newer retry has
    already finished. File order cannot safely select the archive identity.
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
    for row in rows:
        previous = latest.get(row['gse_accession'])
        if previous is None or key(row) >= key(previous):
            latest[row['gse_accession']] = row
    return latest

def extract(gse, execution, storage_root):
    archive_path = storage_root / execution['raw_archive']
    archive_bytes = archive_path.read_bytes()
    if sha(archive_bytes) != execution['raw_archive_sha256']:
        raise ValueError('Execution archive checksum mismatch: ' + gse)
    responses = {}
    provenance = collections.defaultdict(list)
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode='r:gz') as archive:
        for member in archive.getmembers():
            # Read only official response provenance columns. Derived assessment
            # payloads in this mixed record are never decoded or consumed.
            if member.isfile() and member.name.endswith('/01_metadata/identity_evidence.tsv'):
                for row in csv.DictReader(io.StringIO(archive.extractfile(member).read().decode('utf-8-sig')), delimiter='\t'):
                    if row.get('source_system') not in ('GEO', 'NCBI_SRA', 'ENA'):
                        continue
                    path = row.get('raw_response_path', '')
                    # Product response paths are relative to 01_metadata, whereas
                    # archive member names include that directory. This is a
                    # path representation normalization, never an identity rule.
                    if path.startswith('source/'):
                        path = '01_metadata/' + path
                    if path.startswith('01_metadata/source/'):
                        record = {key: row.get(key, '') for key in ('source_system', 'source_url_or_parameters', 'retrieval_utc', 'response_sha256', 'http_status')}
                        if record not in provenance[path]:
                            provenance[path].append(record)
            if not member.isfile() or '/01_metadata/source/' not in member.name:
                continue
            relative = '01_metadata/source/' + member.name.split('/01_metadata/source/', 1)[1]
            if relative in responses:
                raise ValueError('Duplicate official source record: ' + relative)
            responses[relative] = archive.extractfile(member).read()
    soft_path = '01_metadata/source/' + gse + '.soft.gz'
    if soft_path not in responses:
        return [], {'gse_accession': gse, 'limitation': 'GEO_SOFT_NOT_RETAINED', 'execution_archive_sha256': sha(archive_bytes)}
    entities = soft_entities(responses[soft_path])
    if set(entities['SERIES']) != {gse}:
        raise ValueError('SOFT Series identity mismatch: ' + gse)
    roster = entities['SERIES'][gse].get('Series_sample_id', [])
    if len(roster) != len(set(roster)) or set(roster) != set(entities['SAMPLE']):
        raise ValueError('SOFT complete roster differs from retained SAMPLE entities: ' + gse)
    links = collections.defaultdict(set)
    relationships = collections.defaultdict(list)
    experiments = collections.defaultdict(list)
    experiment_limits = collections.defaultdict(list)
    source_errors = []
    def evidence(path):
        for record in provenance[path]:
            if record['response_sha256'] and record['response_sha256'] != sha(responses[path]):
                raise ValueError('Official response/provenance checksum mismatch: ' + path)
        return {'source_path': path, 'response_sha256': sha(responses[path]),
                'execution_archive_sha256': sha(archive_bytes),
                'official_retrieval_provenance': provenance[path],
                'observation_interval_utc': [execution['started_utc'], execution['ended_utc']]}
    for gsm in roster:
        for declaration in entities['SAMPLE'][gsm].get('Sample_relation', []):
            if declaration.lower().startswith('sra:'):
                for accession in re.findall(r'\b[SED]RX\d+\b', declaration):
                    links[gsm].add(accession)
                    relationships[(gsm, accession)].append(dict(evidence(soft_path), assertion=declaration))
    for path, data in responses.items():
        if not path.endswith('.xml'):
            continue
        try:
            document = ET.fromstring(data)
        except ET.ParseError:
            source_errors.append(dict(evidence(path), limitation='OFFICIAL_XML_NOT_PARSEABLE'))
            continue
        packages = document.findall('.//EXPERIMENT_PACKAGE')
        if document.tag == 'EXPERIMENT_PACKAGE':
            packages.insert(0, document)
        handled = set()
        for package in packages:
            experiment = package.find('EXPERIMENT')
            if experiment is None:
                continue
            accession = experiment.get('accession', '')
            if not re.fullmatch(r'[SED]RX\d+', accession):
                continue
            handled.add(id(experiment))
            sample = package.find('SAMPLE')
            descriptor = experiment.find('.//SAMPLE_DESCRIPTOR')
            # A package's position cannot bind another SAMPLE to the current
            # experiment. Require its explicit accession relationship before
            # using that SAMPLE's GEO identifier as positive parent evidence.
            if sample is not None and (descriptor is None or not sample.get('accession') or
                    descriptor.get('accession') != sample.get('accession')):
                experiment_limits[accession].append(dict(evidence(path),
                    limitation='SRA_PACKAGE_SAMPLE_DESCRIPTOR_NOT_RECONCILED',
                    experiment_sample_accession=descriptor.get('accession', '') if descriptor is not None else '',
                    package_sample_accession=sample.get('accession', '')))
                sample = None
            ids = explicit_geo_ids(experiment, sample)
            for gsm in ids.intersection(roster):
                links[gsm].add(accession)
                relationships[(gsm, accession)].append(dict(evidence(path), assertion='Explicit GEO identifier in SRA experiment/sample package', asserted_geo_ids=sorted(ids)))
            experiments[accession].append(dict(evidence(path), facts=experiment_facts(experiment, sample), asserted_geo_ids=sorted(ids)))
        for experiment in document.iter('EXPERIMENT'):
            if id(experiment) in handled:
                continue
            accession = experiment.get('accession', '')
            if not re.fullmatch(r'[SED]RX\d+', accession):
                continue
            ids = explicit_geo_ids(experiment)
            for gsm in ids.intersection(roster):
                links[gsm].add(accession)
                relationships[(gsm, accession)].append(dict(evidence(path), assertion='Explicit GEO identifier in experiment XML', asserted_geo_ids=sorted(ids)))
            experiments[accession].append(dict(evidence(path), facts=experiment_facts(experiment), asserted_geo_ids=sorted(ids)))
    ena_runs = collections.defaultdict(list)
    for path, data in responses.items():
        if not path.endswith('.read_run.tsv'):
            continue
        try:
            for row in csv.DictReader(io.StringIO(data.decode('utf-8-sig')), delimiter='\t'):
                accession = row.get('experiment_accession', '')
                if re.fullmatch(r'[SED]RX\d+', accession):
                    ena_runs[accession].append(dict(evidence(path), facts={key: row[key] for key in ENA_FIELDS if key in row}))
        except (UnicodeError, csv.Error):
            source_errors.append(dict(evidence(path), limitation='OFFICIAL_ENA_TABLE_NOT_PARSEABLE'))
    members = []
    for gsm in roster:
        sample = entities['SAMPLE'][gsm]
        fields = {key: sample[key] for key in SCIENTIFIC_FIELDS if key in sample}
        platforms = {accession: {key: value for key, value in entities['PLATFORM'].get(accession, {}).items()
                     if key in ('Platform_title', 'Platform_technology')}
                     for accession in sample.get('Sample_platform_id', [])}
        for accession in sorted(links[gsm]) or ['']:
            member_limitations = list(source_errors) + experiment_limits[accession]
            for observation in experiments[accession]:
                asserted = set(observation['asserted_geo_ids'])
                if asserted and asserted != {gsm}:
                    member_limitations.append({key: observation[key] for key in
                        ('source_path', 'response_sha256', 'execution_archive_sha256', 'observation_interval_utc')}
                        | {'limitation': 'CONTRADICTORY_EXPLICIT_EXPERIMENT_GEO_PARENT', 'asserted_geo_ids': sorted(asserted)})
            record = {'gse_accession': gse, 'gsm_accession': gsm, 'srx_accession': accession,
                      'geo_member_fields': fields, 'geo_platform_context': platforms,
                      'geo_source': evidence(soft_path),
                      'explicit_relationship_assertions': relationships[(gsm, accession)],
                      'official_experiment_facts': experiments[accession],
                      'official_run_context': ena_runs[accession],
                      'source_limitations': member_limitations,
                      'series_context_only': {key: value for key, value in entities['SERIES'][gse].items()
                                              if key in ('Series_title', 'Series_summary', 'Series_overall_design')}}
            members.append(record)
    limitations = {row['limitation'] for row in source_errors}
    if not members and not limitations:
        # A retained GEO roster with no explicit SRA/ENA member relationship
        # is a source state that must remain visible to the independent review;
        # it cannot be represented by an empty, apparently complete record.
        limitations.add('NO_EXPLICIT_GEO_SRA_MEMBER_RELATIONSHIP_IN_RETAINED_OFFICIAL_SOURCES')
    accounting = {'gse_accession': gse, 'geo_roster_count': len(roster),
                     'reference_member_relationships': len(members),
                     'retained_official_response_count': len(responses),
                     'execution_archive_sha256': sha(archive_bytes),
                     'geo_response_sha256': sha(responses[soft_path]),
                     'limitation': ';'.join(sorted(limitations))}
    if experiment_limits:
        accounting['unreconciled_package_sample_assertions'] = [dict(item, srx_accession=accession)
            for accession, limits in sorted(experiment_limits.items()) for item in limits]
    return members, accounting

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--storage-root', type=pathlib.Path, default=HERE.parent.parent)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--source-accounting', type=pathlib.Path, required=True)
    args = parser.parse_args()
    with (HERE / 'execution_results.tsv').open(newline='') as handle:
        retained = latest_invocations(list(csv.DictReader(handle, delimiter='\t')))
        executions = {gse: row for gse, row in retained.items()
                      if row['raw_archive'] and row['entry_exit_code'] and not row['capture_error']}
    with (HERE / 'cohort_manifest.tsv').open(newline='') as handle:
        cohort = list(csv.DictReader(handle, delimiter='\t'))
    accounting = []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8') as output:
        for item in cohort:
            gse = item['gse_accession']
            if gse not in executions:
                continue
            members, scope = extract(gse, executions[gse], args.storage_root)
            for member in members:
                output.write(json.dumps(member, ensure_ascii=False, sort_keys=True) + '\n')
            accounting.append(scope)
    args.source_accounting.write_text(json.dumps(accounting, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'gse': len(accounting), 'member_relationships': sum(row.get('reference_member_relationships', 0) for row in accounting), 'reference_inputs_sha256': sha(args.output.read_bytes())}))

if __name__ == '__main__':
    main()
