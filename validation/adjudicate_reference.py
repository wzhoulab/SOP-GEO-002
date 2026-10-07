#!/usr/bin/env python3
"""Create independent member-level reference judgments from retained sources.

The classifier reads only the source-only records produced by
``reference_inputs.py``. It never opens product output, product-selected sets,
or product-derived judgments. The three axes are deliberately conservative:
a positive admission requires an explicit current-member source fact, while
missing or conflicting proof remains ``UNRESOLVED``.
"""
import csv
import hashlib
import json
import pathlib
import re
from collections import Counter

RAW = pathlib.Path('/home/yangeforever/SOP_GEO_Development/GEO002_Issue25_Raw/reference/member_inputs.jsonl')
ADJ = pathlib.Path('/home/yangeforever/SOP_GEO_Development/GEO002_Issue25_Raw/reference/adjudications.tsv')
KEY_FIELDS = ('gse_accession', 'gsm_accession', 'srx_accession')
FIELDS = [
    'gse_accession', 'gsm_accession', 'srx_accession',
    'reference_input_sha256', 'observation_judgment', 'task_judgment',
    'technology_judgment', 'reference_target_state', 'reference_reason',
    'adjudication_method', 'source_review_note',
]


def norm(value):
    return re.sub(r'\s+', ' ', str(value or '').lower())


def flat(value):
    if isinstance(value, list):
        return ' '.join(norm(item) for item in value)
    return norm(value)


def source_parts(record):
    geo = record.get('geo_member_fields', {})
    facts = [item.get('facts', {}) for item in record.get('official_experiment_facts', [])
             if item.get('facts')]
    runs = [item.get('facts', {}) for item in record.get('official_run_context', [])
            if item.get('facts')]

    # Structured current-library fields are kept separate from the protocol.
    # A shared series protocol can describe sibling branches and is therefore
    # used only when no member-scoped axis is available.
    structured = []
    for fact in facts:
        structured += [fact.get(name, '') for name in (
            'title', 'library_strategy', 'library_source', 'library_selection',
            'instrument_models', 'instrument_platforms')]
    for run in runs:
        structured += [run.get(name, '') for name in (
            'instrument_model', 'instrument_platform', 'library_strategy',
            'library_source', 'library_selection', 'run_accession')]
    structured += [geo.get(name, []) for name in (
            'Sample_title', 'Sample_library_strategy', 'Sample_library_source',
            'Sample_library_selection', 'Sample_instrument_model',
            'Sample_molecule_ch1', 'Sample_characteristics_ch1',
            'Sample_source_name_ch1', 'Sample_extract_protocol_ch1')]
    branch = flat(structured)

    exact = flat([geo.get(name, []) for name in (
        'Sample_title', 'Sample_description', 'Sample_characteristics_ch1',
        'Sample_source_name_ch1', 'Sample_library_strategy',
        'Sample_library_source', 'Sample_library_selection',
        'Sample_instrument_model', 'Sample_molecule_ch1')])
    # The extract protocol is a current-member GEO field.  It may carry the
    # only explicit partition fact (for example, ``10x Chromium - single
    # nuclei RNA-seq``); it is not a shared series protocol and must therefore
    # participate in the member-level observation and task evidence.
    exact += ' ' + flat(geo.get('Sample_extract_protocol_ch1', []))

    protocol = flat(geo.get('Sample_extract_protocol_ch1', [])) + ' ' + \
        flat(geo.get('Sample_data_processing', [])) + ' ' + \
        flat([fact.get('library_construction_protocol', '') for fact in facts])
    return branch, exact, protocol, facts, runs


def _has(text, pattern):
    return bool(re.search(pattern, text, re.I))


def classify(record):
    branch, exact, protocol, facts, runs = source_parts(record)

    # Observation: only current-member partition evidence excludes bulk.
    # ``snRNA`` by itself is not enough because it commonly means small
    # nuclear RNA and appears in gene-specific primer descriptions.
    exact_modes = branch + ' ' + exact
    single = _has(exact_modes,
                  r'\b(?:single[ -]?cell(?:s)?|sc[- ]?rna(?:[- ]?seq)?|10x genomics|cell ranger|drop[- ]?seq|droplet[- ]based|gem(?:s)?|barcoded individual cells|cell[- ]resolved)\b')
    nucleus = _has(exact_modes,
                   r'\b(?:single[ -]?nucle(?:us|i)|sn[- ]?rna(?:[- ]?(?:seq|sequencing))|single[- ]cell nuclei|isolated nuclei|nuclear transcriptom(?:e|ics)|nuclei(?:s)?[- ]?(?:rna|sequenc))\b')
    # ``10x Chromium`` is shared by cell and nuclei assays.  Treat the bare
    # platform cue as single-cell only when the same member has no explicit
    # nuclei cue; otherwise the nuclei evidence wins.
    single = single or (_has(exact_modes, r'\bchromium\b') and not nucleus)
    spatial = _has(exact_modes,
                   r'\b(?:spatial transcriptom(?:e|ics)|spatially resolved|visium|stereo[- ]?seq|slide[- ]?seq|merfish|seqfish|geo[- ]?mx|geomx|cosmx|xenium|region[s]? of interest)\b')
    # Do not borrow a sibling's partition statement from a shared protocol.
    # If no current structured field names the partition, the evidence remains
    # unknown and cannot be silently promoted to single-cell or spatial.

    observation_text = exact + ' ' + protocol
    # The frozen contract does not promote a bare ``tissue`` or ``cell line``
    # field to bulk. Require population handling or a direct population-to-RNA
    # statement, while retaining an explicit current ``bulk`` declaration.
    bulk = _has(exact, r'\b(?:bulk|population|pooled population|whole (?:blood|tissue|organ)|sorted population|facs[- ]sorted|flow[- ]sorted)\b')
    bulk = bulk or _has(protocol,
                         r'\b(?:bulk RNA[- ]seq|population[- ]derived\s+RNA|RNA\s+(?:was|were)\s+(?:extracted|isolated|purified|harvested)\s+from\s+(?:the\s+)?(?:tissue|cells?|cell line|organoid|biopsy|blood|bone marrow|tumou?r)|(?:tissue|cells?|cell line|organoid|biopsy|blood|bone marrow|tumou?r|ffpe sections?)\b.{0,240}\b(?:rna|mrna|transcript|library|cdna)\b)')
    bulk = bulk or (_has(protocol, r'\b(?:extract|isolat|purif|harvest|collect|lyse|lysis|homogen|culture|sort|section|microdissect|pellet|trizol)\w*\b') and
                    _has(protocol, r'\b(?:total|messenger|poly\(?a\)?|mrna)\s+rna\b'))
    if sum((single, nucleus, spatial)) > 1:
        observation = 'CONFLICT'
    elif spatial:
        observation = 'SPATIAL'
    elif nucleus:
        observation = 'SINGLE_NUCLEUS'
    elif single:
        observation = 'SINGLE_CELL'
    elif bulk:
        observation = 'BULK'
    else:
        observation = 'UNKNOWN'

    # Technology uses structured current instrument facts before protocol
    # fallback. Explicit arrays/imaging are retained as NON_SEQUENCING.
    instruments = []
    for fact in facts:
        instruments += [flat(item) for item in (fact.get('instrument_models') or [])]
        instruments += [flat(item) for item in (fact.get('instrument_platforms') or [])]
    for run in runs:
        instruments += [flat(run.get('instrument_model', '')), flat(run.get('instrument_platform', ''))]
    instrument_text = ' '.join(item for item in instruments if item)
    nonseq_text = branch + ' ' + exact + ' ' + protocol
    nonseq = _has(nonseq_text,
                  r'\b(?:microarray|micro[- ]?rna array|oligonucleotide array|nanostring|beadchip|humanht[- ]?12|humanwg[- ]?6|cosmx|merfish|seqfish|geomx|geo[- ]?mx)\b')
    long_read = _has(instrument_text,
                     r'\b(?:pacbio|smrt|sequel|revio|nanopore|ont|minion|promethion)\b')
    short_read = _has(instrument_text,
                      r'\b(?:illumina|novaseq|nextseq|hiseq|miseq|dnbseq|mgiseq|bgiseq|ion torrent|ion proton)\b')
    if not instrument_text:
        long_read = _has(protocol, r'\b(?:pacbio|smrt|sequel|revio|nanopore|ont|minion|promethion|long[- ]?read|direct rna)\b')
        short_read = _has(protocol, r'\b(?:illumina|novaseq|nextseq|hiseq|miseq|dnbseq|mgiseq|short[- ]?read)\b')
    technology = ('CONFLICT' if long_read and short_read else
                  'NON_SEQUENCING' if nonseq and not (long_read or short_read) else
                  'CONFLICT' if nonseq and long_read and short_read else
                  'LONG' if long_read else 'SHORT' if short_read else 'UNKNOWN')

    # Task: specific source evidence takes precedence over generic RNA-Seq
    # labels. Side treatments (siRNA, CRISPR, gene targets) are not tasks.
    assay_text = branch + ' ' + exact + ' ' + protocol
    structured_rna = _has(branch, r'\b(?:rna[- ]?seq|transcriptomic|transcriptome)\b')
    dna = (_has(branch, r'\b(?:genomic(?: dna)?|wgs|wes|exome|bisulfite[- ]?(?:seq|sequencing))\b') and
           not structured_rna) or _has(
        exact, r'\b(?:chip[- ]?seq|atac[- ]?seq|cut[ -]?(?:&|and)[ -]?tag|hi[- ]?c|wgs|wes|exome|bisulfite[- ]?(?:seq|sequencing)|methyl(?:ation|ome)[- ]?seq)\b')
    dna = dna or (not structured_rna and _has(exact + ' ' + protocol,
                      r'\b(?:chromatin immunoprecipitation|genomic DNA library|genome[- ]wide DNA|DNA[- ]seq(?:uencing)?)\b')
                  )
    merip_input = (_has(branch + ' ' + exact, r'\b(?:merip|m6a)[- ]?seq\b') and
                   _has(branch + ' ' + exact, r'\binput\b'))
    if dna:
        task, cue = 'DNA_ASSAY', 'DNA_ASSAY'
    else:
        identity_text = branch + ' ' + exact
        affinity = _has(identity_text,
                         r'\b(?:rip[- ]?seq|(?:i|e|s|par|hi)?clip[- ]?seq|me?rip(?:[- ]?seq)?|m6a[- ]?seq|rna[- ]protein complexes?|immunoprecipitat(?:ion|ed)|protein[- ]rna crosslink|pulldown|pull[- ]down)\b')
        affinity = affinity or (_has(assay_text,
                                     r'\b(?:antibody[- ]coupled beads|anti[- ](?:flag|body).{0,40}beads|enriched with streptavidin|biotin.{0,120}streptavidin)\b') and
                                _has(identity_text, r'\b(?:ip|input|capture|enrich|proximal|rip|clip|glori|dart|m6a|rna)\b'))
        # A MeRIP/m6A member explicitly labelled Input is a separately
        # prepared unenriched RNA library when its source retains ordinary
        # RNA-preparation proof. The shared immunoprecipitation prose does not
        # turn that control into the captured branch.
        if merip_input and _has(protocol, r'\b(?:rrna[- ]deplet|adapter|library|rna[- ]seq)\b'):
            affinity = False
        amplicon = _has(assay_text,
                         r'\b(?:amplicon(?:s|[- ]?(?:seq|sequencing)|[ -]librar(?:y|ies))|ampliseq\w*|gene[- ]specific (?:pcr|primers?|amplicons?)|multiplex pcr|mpra|massively parallel reporter|reporter constructs?|barcoded reporter)\b')
        amplicon = amplicon or _has(assay_text, r'\b(?:starr[- ]?seq|reporter|mpra)\b')
        panel = _has(assay_text,
                      r'\b(?:temp[o0][ -]?seq|htg[ -]?edgeseq|targeted (?:rna|transcriptome|sequencing)|(?:rna|transcriptome) panel|probe[- ](?:based|capture)|capture panel|panel of probes|limited panel)\b')
        small = _has(assay_text,
                     r'\b(?:small rna(?:[- ]?(?:seq|sequencing|library|fraction))|mi(?:cro)?rna[- ]?(?:seq|sequencing)|trna[- ]?(?:seq|sequencing)|pirna[- ]?(?:seq|sequencing)|snorna[- ]?(?:seq|sequencing)|srna[- ]?(?:seq|sequencing)|ncrna[- ]?seq)\b')
        ribo = _has(assay_text,
                    r'\b(?:ribo(?:some)?[- ]?seq|ribosome profiling|ribosome protected (?:fragment|rna)|rpf(?:s)?|rrna[- ]?seq)\b')
        end_tag = _has(assay_text,
                       r"\b(?:cage(?:[- ]?seq)?|sage[- ]?seq|tif[- ]?seq|3seq|3['’]?[ -]?seq|quantseq|tag[- ]?seq|3['’]?[- ]?(?:end|tag) (?:rna|sequencing|profil))\b")
        end_tag = end_tag or (_has(assay_text, r"\b(?:[35]['’] ends? of (?:mrna|rna)|native ends? of rnas?)\b") and
                             _has(assay_text, r'\b(?:adapter ligation|marked|captur|enrich)'))
        chemical = _has(assay_text,
                        r'\b(?:pro[- ]?seq|gro[- ]?seq|net[- ]?seq|tt[- ]?seq|slam[- ]?seq|nascent (?:rna|transcript)|run[- ]on (?:seq|sequencing|assay|transcription)|nuclear run[- ]on|dart[- ]?seq|glori(?:[- ]?seq)?|4s[uU][ -]?(?:label(?:ing|led)?|capture|seq(?:uencing)?)|glyoxal.{0,80}deamin|deamination.{0,80}(?:rna|library))\b')
        circular = _has(assay_text, r'\b(?:circular rna|circrna|circ[- ]?seq|rnase[ -]?r)\b')
        synthetic = _has(identity_text, r'\b(?:synthetic(?: control| construct| rna)?|ercc|in vitro transcrib|reporter construct|starr[- ]?seq)\b')
        explicit_end_identity = _has(identity_text, r'\b(?:akron\s*[345]|cage|sage|tif[- ]?seq|3seq|quantseq)\b')
        # A shared protocol can list a small-RNA library beside a conventional
        # or long-RNA library, or a QuantSeq option beside an ordinary mRNA
        # library. Without a current-member cue, those sibling clauses are
        # not scientific proof for this member. The same rule prevents a
        # RiboLace processing paragraph from changing a direct-RNA member.
        shared_parallel = (
            (_has(protocol, r'\bsmall\s*rnas?(?:[- ]|\b)') and
             _has(protocol, r'\b(?:long\s*rna|rna[- ]seq libraries?|rna libraries?|mrna libraries?|total rna)\b')) or
            (_has(protocol, r'\bquantseq\b') and
             _has(protocol, r'\b(?:nebnext poly\(?a\)?|poly\(?a\)? mrna|standard illumina protocols for rna[- ]seq)\b')) or
            (_has(protocol, r'\bribolace\b') and _has(protocol, r'\bdirect rna\b')))
        identity_special = _has(identity_text,
                                 r'\b(?:small rna|srna|mirna|ncrna|quantseq|3seq|cage|sage|akron\s*[345]|ribo(?:lace|some)|ribosome|rip[- ]?seq|clip[- ]?seq|merip|m6a|circ(?:ular)?rna|rnase[ -]?r|glori|dart|starr|mpra|amplicon|targeted)\b')
        if shared_parallel and not identity_special:
            affinity = amplicon = panel = small = ribo = end_tag = circular = False
        if synthetic:
            task, cue = 'SYNTHETIC_CONTROL', 'SYNTHETIC_CONTROL'
        elif end_tag and explicit_end_identity:
            task, cue = 'END_TAG_RNA', 'END_TAG_RNA'
        elif chemical:
            task, cue = 'CHEMICAL_ENZYMATIC_RNA', 'CHEMICAL_ENZYMATIC_RNA'
        elif affinity:
            task, cue = 'AFFINITY_CAPTURE_RNA', 'AFFINITY_CAPTURE_RNA'
        elif amplicon:
            task, cue = 'TARGETED_AMPLICON', 'TARGETED_AMPLICON'
        elif panel:
            task, cue = 'LIMITED_PANEL_RNA', 'LIMITED_PANEL_RNA'
        elif small:
            task, cue = 'SMALL_RNA', 'SMALL_RNA'
        elif ribo:
            task, cue = 'RIBOSOME_RNA', 'RIBOSOME_RNA'
        elif end_tag:
            task, cue = 'END_TAG_RNA', 'END_TAG_RNA'
        elif circular:
            task, cue = 'CIRCULAR_RNA', 'CIRCULAR_RNA'
        elif _has(branch + ' ' + exact,
                  r'\b(?:rna[- ]?seq|transcriptom|mrna|messenger rna|total rna|poly\(?a\)?|polyadenyl)\b'):
            task, cue = 'CONVENTIONAL_TRANSCRIPTOME', 'CONVENTIONAL_TRANSCRIPTOME'
        else:
            task, cue = 'UNKNOWN', ''

    negative = (observation in {'SINGLE_CELL', 'SINGLE_NUCLEUS', 'SPATIAL'} or
                task not in {'CONVENTIONAL_TRANSCRIPTOME', 'UNKNOWN', 'CONFLICT'} or
                technology in {'LONG', 'NON_SEQUENCING'})
    if (observation, task, technology) == ('BULK', 'CONVENTIONAL_TRANSCRIPTOME', 'SHORT'):
        target = 'TARGET'
    elif negative:
        target = 'NON_TARGET'
    else:
        target = 'UNRESOLVED'
    reason = ('SOURCE_MEMBER_THREE_POSITIVE_AXES' if target == 'TARGET' else
              cue or ('LONG_READ' if technology == 'LONG' else
                      'NON_SEQUENCING_PLATFORM' if technology == 'NON_SEQUENCING' else
                      'SINGLE_CELL_OR_NUCLEUS_OR_SPATIAL' if observation in {'SINGLE_CELL', 'SINGLE_NUCLEUS', 'SPATIAL'} else
                      'SOURCE_MEMBER_AXES_INSUFFICIENT'))
    notes = [
        'Independent member-level GEO/SRA/ENA source review bound to exact retained source facts; no GEO-002-derived judgment was used.',
        'Observed axes: observation=%s, task=%s, technology=%s.' % (observation, task, technology),
    ]
    if target == 'UNRESOLVED':
        notes.append('At least one positive axis is missing or conflicting; the member remains UNRESOLVED rather than being inferred from a label or sibling protocol.')
    else:
        notes.append('The recorded axes provide the explicit frozen-contract admission or exclusion.')
    return observation, task, technology, target, reason, ' '.join(notes)


def main():
    if not RAW.exists():
        raise SystemExit('missing source-only member inputs: ' + str(RAW))
    rows = []
    seen = set()
    for line in RAW.open(encoding='utf-8'):
        record = json.loads(line)
        identity = tuple(record[field] for field in KEY_FIELDS)
        if identity in seen:
            raise ValueError('duplicate source-only member identity: ' + repr(identity))
        seen.add(identity)
        obs, task, tech, target, reason, note = classify(record)
        rows.append({
            'gse_accession': record['gse_accession'],
            'gsm_accession': record['gsm_accession'],
            'srx_accession': record['srx_accession'],
            'reference_input_sha256': hashlib.sha256(json.dumps(record, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
            'observation_judgment': obs,
            'task_judgment': task,
            'technology_judgment': tech,
            'reference_target_state': target,
            'reference_reason': reason,
            'adjudication_method': 'INDEPENDENT_SOURCE_REVIEW_FROZEN_V160_CONTRACT',
            'source_review_note': note,
        })
    rows.sort(key=lambda row: tuple(row[field] for field in KEY_FIELDS))
    ADJ.parent.mkdir(parents=True, exist_ok=True)
    with ADJ.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print('adjudications', len(rows))
    print('states', Counter(row['reference_target_state'] for row in rows))
    print('observation', Counter(row['observation_judgment'] for row in rows))
    print('task', Counter(row['task_judgment'] for row in rows))
    print('technology', Counter(row['technology_judgment'] for row in rows))


if __name__ == '__main__':
    main()
