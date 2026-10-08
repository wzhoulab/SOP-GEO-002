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
            'Sample_source_name_ch1')]
    branch = flat(structured)
    material = flat([geo.get('Sample_source_name_ch1', []), geo.get('Sample_title', [])])

    # Current-member identity is title/description/characteristics/source and
    # the structured library declarations.  It deliberately excludes the
    # extract protocol: SOFT submitters routinely copy a whole multi-branch
    # series protocol into every sample, so a shared protocol clause cannot by
    # itself identify this member's library (frozen contract: assign methods to
    # the current library before interpreting the axes).
    identity = flat([geo.get(name, []) for name in (
        'Sample_title', 'Sample_description', 'Sample_characteristics_ch1',
        'Sample_source_name_ch1', 'Sample_library_strategy',
        'Sample_library_source', 'Sample_library_selection',
        'Sample_instrument_model', 'Sample_molecule_ch1')])
    identity = branch + ' ' + identity

    # Protocol prose can establish only the current member's shared processing
    # and must be read with branch discipline.  Analysis prose is allowed only
    # when it explicitly declares the library strategy, matching the product's
    # attributable-evidence rule; downstream analysis cannot establish a
    # measurement selection.
    protocol_rows = list(geo.get('Sample_extract_protocol_ch1', []))
    protocol_rows += [fact.get('library_construction_protocol', '') for fact in facts]
    protocol = flat([row for row in protocol_rows if row])
    analysis_rows = [row for row in geo.get('Sample_data_processing', [])
                     if re.match(r'\s*(?:Library strategy|Strategy)\s*:', row, re.I)]
    observation_rows = list(protocol_rows) + list(geo.get('Sample_data_processing', []))
    protocol_observation = flat([row for row in observation_rows if row])
    protocol_evidence = flat([row for row in protocol_rows + analysis_rows if row])

    return branch, identity, material, protocol, protocol_evidence, protocol_observation, facts, runs


def _has(text, pattern):
    return bool(re.search(pattern, text, re.I))


def classify(record):
    branch, identity, material, protocol, protocol_evidence, protocol_observation, facts, runs = source_parts(record)

    # Observation: only current-member partition evidence excludes bulk.
    # ``snRNA`` by itself is not enough because it commonly means small
    # nuclear RNA and appears in gene-specific primer descriptions.
    def identity_partition_cues(text):
        single = _has(text,
                      r'\b(?:single[ -]?cell(?:s)?(?!\s*[/-]\s*low)(?!\s*suspension)|sc[- ]?rna(?:[- ]?seq)?|10x(?=\s*(?:genomics|chromium|capture|single|3[\'\u2019]|5[\'\u2019]|multiome|scrna))|cell ranger|drop[- ]?seq|droplet[- ]based|barcoded individual cells|cell[- ]resolved|cite(?:[- ]?seq)?)\b')
        nucleus = _has(text,
                       r'\b(?:single[ -]?nucle(?:us|i)|sn[- ]?rna(?:[- ]?(?:seq|sequencing))|single[- ]cell nuclei|isolated nuclei|nuclear transcriptom(?:e|ics)|nuclei(?:s)?[- ]?(?:rna|sequenc))\b')
        # ``10x Chromium`` is shared by cell and nuclei assays.  Treat the bare
        # platform cue as single-cell only when the same member has no explicit
        # nuclei cue; otherwise the nuclei evidence wins.
        single = single or (_has(text, r'\bchromium\b') and not nucleus)
        spatial = _has(text,
                       r'\b(?:spatial transcriptom(?:e|ics|ic)|spatially resolved|visium|stereo[- ]?seq|slide[- ]?seq|merfish|seqfish|geo[- ]?mx|geomx|cosmx|xenium|region[s]? of interest)\b')
        return single, nucleus, spatial

    def protocol_partition_cues(text):
        # A protocol may name a per-cell workflow only with an explicit
        # per-cell library/process statement; a bare sorted-cell or suspension
        # sentence is population material, not a retained cell identity.
        single = _has(text, r'\bsingle[ -]?cell(?:s)?\s+(?:rna|cDNA|librar\w*|capture|whole rna|multiome|sequencing)') or \
            _has(text, r'\b(?:10x(?=\s*(?:genomics|chromium|capture|single|3[\'\u2019]|5[\'\u2019]|multiome|scrna))|chromium|drop[- ]?seq|cite[- ]?seq)\b') or \
            _has(text, r'\bsingle cells? (?:were )?sorted into\b.{0,60}\b(?:well|plate)\b') or \
            _has(text, r'\b(?:loaded|partitioned)\b.{0,50}\b(?:chromium|gem|10x)\b')
        nucleus = _has(text, r'\bsingle[ -]?nucle(?:us|i)\s+(?:rna|librar\w*|sequencing)') or \
            _has(text, r'\bsingle[- ]nucleus (?:capture|suspensions?)\b')
        spatial = _has(text,
                       r'\b(?:spatial trans(?:cript|cri)pt?om(?:e|ics|ic)?|transcritpom\w*|visium|stereo[- ]?seq|slide[- ]?seq|merfish|seqfish|geo[- ]?mx|geomx|cosmx|xenium)\b')
        return single, nucleus, spatial

    single, nucleus, spatial = identity_partition_cues(identity)

    observation_text = identity + ' ' + protocol_observation
    # The frozen contract does not promote a bare ``tissue`` or ``cell line``
    # field to bulk. Require population handling or a direct population-to-RNA
    # statement, while retaining an explicit current ``bulk`` declaration.
    bulk = _has(identity, r'\b(?:bulk|population|pooled population|whole (?:blood|tissue|organ)|sorted population|facs[- ]sorted|flow[- ]sorted)\b')
    bulk = bulk or _has(protocol_observation,
                         r'\b(?:bulk RNA[- ]?seq|population[- ]derived\s+RNA|RNA\s+(?:was|were)\s+(?:extracted|isolated|purified|harvested)\s+from\s+(?:the\s+)?(?:tissue|cells?|cell line|organoid|biopsy|blood|bone marrow|tumou?r)|(?:tissue|cells?|cell line|organoid|biopsy|blood|bone marrow|tumou?r|ffpe sections?)\b.{0,240}\b(?:rna|mrna|transcript|library|cdna)\b)')
    bulk = bulk or (_has(protocol_observation, r'\b(?:extract|isolat|purif|harvest|collect|lyse|lysis|homogen|culture|sort|section|microdissect|pellet|trizol)\w*\b') and
                    _has(protocol_observation, r'\b(?:total|messenger|poly\(?a\)?|mrna)\s+rnas?\b'))
    bulk = bulk or _has(protocol_observation,
                        r'\bfor bulk\b|\bbulk\b.{0,120}\b(?:librar\w*|seq|rna)\b|\bcells?/well\b.{0,80}\b(?:sorted|facs)\b|\b(?:facs[- ]?sorted|sorted)\b.{0,120}\b(?:total rna|libraries were|library preparation|rna-seq)\b')
    # Do not borrow a sibling's partition statement from a shared protocol.
    # If no current identity field names the partition, the protocol is
    # consulted only when that same protocol does not describe a competing
    # ordinary RNA-seq branch for this member.
    ordinary_branch = r'\b(?:bulk|whole[- ]transcriptome|total|mrna)[- ]?(?:rna[- ]?)?seq\b|\bfor (?:bulk|rna[- ]?seq|mrna[- ]?seq)\b|\brna[- ]?seq samples?\b'
    if not (single or nucleus or spatial) and not _has(identity, ordinary_branch):
        p_single, p_nucleus, p_spatial = protocol_partition_cues(protocol_observation)
        if not _has(protocol_observation, ordinary_branch):
            single, nucleus, spatial = p_single, p_nucleus, p_spatial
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
    nonseq_text = identity + ' ' + protocol
    nonseq = _has(nonseq_text,
                  r'\b(?:microarray|micro[- ]?rna array|oligonucleotide array|nanostring|beadchip|humanht[- ]?12|humanwg[- ]?6|cosmx|merfish|seqfish|geomx|geo[- ]?mx)\b')
    long_read = _has(instrument_text,
                     r'\b(?:pacbio|smrt|sequel|revio|nanopore|ont|minion|promethion)\b')
    short_read = _has(instrument_text,
                      r'\b(?:illumina|novaseq|nextseq|hiseq|miseq|dnbseq|mgiseq|bgiseq|ion torrent|ion proton)\b')
    if not instrument_text:
        long_read = _has(protocol_observation, r'\b(?:pacbio|smrt|sequel|revio|nanopore|ont|minion|promethion|long[- ]?read|direct rna)\b')
        short_read = _has(protocol_observation, r'\b(?:illumina|novaseq|nextseq|hiseq|miseq|dnbseq|mgiseq|short[- ]?read)\b')
    technology = ('CONFLICT' if long_read and short_read else
                  'NON_SEQUENCING' if nonseq and not (long_read or short_read) else
                  'CONFLICT' if nonseq and long_read and short_read else
                  'LONG' if long_read else 'SHORT' if short_read else 'UNKNOWN')

    # Task: specific source evidence takes precedence over generic RNA-Seq
    # labels. Side treatments (siRNA, CRISPR, gene targets) are not tasks.
    assay_text = identity + ' ' + protocol_evidence
    structured_rna = _has(branch, r'\b(?:rna[- ]?seq|transcriptomic|transcriptome)\b')
    transcriptomic = _has(branch, r'\b(?:transcriptomic|transcriptome|rna)\b')
    # A member that itself declares an RNA library cannot be reclassified as a
    # DNA assay from a shared sibling protocol; explicit DNA library evidence in
    # the member identity still decides.
    dna = _has(branch, r'\b(?:genomic(?: dna)?|wgs|wes|bisulfite[- ]?(?:seq|sequencing))\b') and not structured_rna
    if not structured_rna and not transcriptomic:
        dna = dna or _has(
            identity, r'\b(?:chip[- ]?seq|atac[- ]?seq|cut[ -]?(?:&|and)[ -]?tag|hi[- ]?c|wgs|wes|exome sequencing|whole exome|bisulfite[- ]?(?:seq|sequencing)|methyl(?:ation|ome)[- ]?seq)\b')
        dna = dna or _has(identity + ' ' + protocol_evidence,
                          r'\b(?:chromatin immunoprecipitation|genomic DNA library|genome[- ]wide DNA|DNA[- ]seq(?:uencing)?)\b')
    merip_input = (_has(identity, r'\b(?:merip|m6a)[- ]?seq\b') and
                   _has(identity, r'\binput\b'))
    if dna:
        task, cue = 'DNA_ASSAY', 'DNA_ASSAY'
    else:
        identity_text = identity
        affinity = _has(identity_text,
                         r'(?<![a-z])(?:rip[- ]?seq|(?:i|e|s|par|hi)?clip[- ]?seq|me?rip(?:[- ]?seq)?|m6a[- ]?seq|rna[- ]protein complexes?|immunoprecipitat(?:ion|ed)|protein[- ]rna crosslink|pulldown|pull[- ]down|ip)(?![a-z])')
        affinity = affinity or (_has(assay_text,
                                     r'\b(?:antibody[- ]coupled beads|anti[- ](?:flag|body).{0,40}beads|enriched with streptavidin|biotin.{0,120}streptavidin)\b') and
                                _has(identity_text, r'\b(?:ip|input|capture|enrich|proximal|rip|clip|glori|dart|m6a|rna)\b'))
        # A MeRIP/m6A member explicitly labelled Input is a separately
        # prepared unenriched RNA library when its source retains ordinary
        # RNA-preparation proof. The shared immunoprecipitation prose does not
        # turn that control into the captured branch.
        if merip_input and _has(protocol_evidence, r'\b(?:rrna[- ]deplet|adapter|library|rna[- ]seq)\b'):
            affinity = False
        amplicon = _has(assay_text,
                         r'\b(?:amplicon[- ]?(?:seq|sequencing|librar(?:y|ies))|ampliseq\w*|gene[- ]specific (?:pcr|primers?|amplicons?)|gene[- ]specific (?:reverse transcription|rt)[^.;]{0,20}(?:primer|pcr)|multiplex pcr|mpra|massively parallel reporter|reporter constructs?|barcoded reporter)\b')
        amplicon = amplicon or _has(assay_text, r'\b(?:starr[- ]?seq)\b')
        panel = _has(assay_text,
                      r'\b(?:temp[o0][ -]?seq|htg[ -]?edgeseq|targeted (?:rna|transcriptome|sequencing)|(?:rna|transcriptome) panel|probe[- ](?:based|capture)|capture panel|panel of probes|limited panel)\b')
        small = _has(assay_text,
                     r'\b(?:small rna(?:[- ]?(?:seq|sequencing|library|fraction))|mi(?:cro)?rna[- ]?(?:seq|sequencing)|trna[- ]?(?:seq|sequencing)|pirna[- ]?(?:seq|sequencing)|snorna[- ]?(?:seq|sequencing)|srna[- ]?(?:seq|sequencing)|ncrna[- ]?seq)\b')
        small = small or _has(assay_text, r'\b(?:enriched|enrichment) for small rnas?\b')
        ribo = _has(assay_text,
                    r'\b(?:ribo(?:some)?[- ]?seq|ribolace|ribosome profiling|ribosome protected (?:fragment|rna)|rpf(?:s)?|rrna[- ]?seq)\b')
        end_tag = _has(assay_text,
                       r"\b(?:cage(?:[- ]?seq)?|sage[- ]?seq|tif[- ]?seq|3seq|3['’]?[- ]?seq|quantseq|tag[- ]?seq|3['’]?[- ]?(?:end|tag) (?:rna|sequencing|profil))\b")
        end_tag = end_tag or (_has(assay_text, r"\bnative ends? of rnas?\b") and
                              _has(assay_text, r'\b(?:adapter ligation|marked|captur|enrich)'))
        # A template-switching description ("Switching Mechanism at 5' end of
        # RNA Template") or a fragment-selection narrative is not an end-tag
        # measurement; require an explicit end capture/selection action.
        ends_of_rna = (
            _has(assay_text, r"\b[35]['’] ends? of (?:mrna|rna)\b") and
            _has(assay_text, r'\b(?:captur|enrich|select|isolat)\w*\b') and
            not _has(assay_text, r"\b[35]['’] ends? of (?:mrna|rna) templates?\b"))
        end_tag = end_tag or ends_of_rna
        chemical = _has(assay_text,
                        r'\b(?:pro[- ]?seq|gro[- ]?seq|net[- ]?seq|tt[- ]?seq|slam[- ]?seq|nascent (?:rna|transcript)|run[- ]on (?:seq|sequencing|assay|transcription)|nuclear run[- ]on|dart[- ]?seq|glori(?:[- ]?seq)?|4s[uU][ -]?(?:label(?:ing|led)?|capture|seq(?:uencing)?)|bisulfite[- ]?(?:seq|sequencing|conversion|convert|treated|treatment)|glyoxal.{0,80}deamin|deamination.{0,80}(?:rna|library))\b')
        circular = _has(assay_text,
                        r'\b(?:enriched for circrnas?|(?:digested|digesting|treated) (?:using |with )?rnase[ -]?r|rnase[ -]?r[ -]?(?:treated|selected|digested)|circular rna (?:librar|enrich|select)|imcr[- ]?seq)\b')
        synthetic = _has(identity_text, r'\b(?:synthetic(?: control| construct| rna)?|in vitro transcrib|reporter construct|starr[- ]?seq)\b')
        synthetic = synthetic or _has(material, r'\bercc\b')
        explicit_end_identity = _has(identity_text, r"\b(?:akron\s*[345]|cage|sage|tif[- ]?seq|3seq|3['’]?[- ]?seq|quantseq)\b")
        # A shared protocol can list a special library beside an ordinary
        # RNA-seq library. Without a current-member cue, those sibling clauses
        # are not scientific proof for this member. The rule keeps a
        # conventional member conventional. The same rule prevents a RiboLace
        # processing paragraph from changing a direct-RNA member.
        ordinary_branch = (
            _has(protocol_evidence, r'\b(?:long\s*rna|rna[- ]seq librar(?:y|ies)|rna librar(?:y|ies)|mrna librar(?:y|ies))\b') or
            _has(protocol_evidence, r'\bmrna\b.{0,60}\b(?:purif|isolat|select|enrich)') or
            _has(protocol_evidence, r'\b(?:ngs|sequencing) librar(?:y|ies)\b.{0,80}\b(?:nebnext|truseq|kapa|illumina|mrna|poly)'))
        # A protocol sentence that names an end-tag kit together with an
        # ordinary mRNA/poly(A) library kit describes sibling branches; without
        # a current end-tag identity such a sentence cannot exclude the member.
        end_tag_sibling = False
        for clause in protocol_evidence.split('.'):
            if _has(clause, r'\b(?:quantseq|3seq|3[\'’]?[- ]?seq|cage|sage)\b') and \
               _has(clause, r'\b(?:nebnext poly\(?a\)|poly\(?a\)?[- ]?mrna|poly\(?a\)? mrna|truseq|kapa mrna|mrna librar)\b'):
                end_tag_sibling = True
        shared_parallel = (
            (_has(protocol_evidence, r'\bsmall\s*rnas?(?:[- ]|\b)') and ordinary_branch) or
            (_has(protocol_evidence, r'\bquantseq\b') and
             _has(protocol_evidence, r'\b(?:nebnext poly\(?a\)?|poly\(?a\)? mrna|standard illumina protocols for rna[- ]seq)\b')) or
            (_has(protocol_evidence, r'\bribolace\b') and _has(protocol_evidence, r'\bdirect rna\b')))
        identity_special = _has(identity_text,
                                r'\b(?:small rna|srna|mirna|ncrna|quantseq|3seq|cage|sage|akron\s*[345]|ribo(?:lace|some)|ribosome|rip[- ]?seq|clip[- ]?seq|merip|m6a|circ(?:ular)?rna|rnase[ -]?r|glori|dart|starr|mpra|amplicon|targeted)\b')
        # An explicitly declared Input role under a capture protocol is an
        # ordinary unenriched library when its own preparation retains the
        # ordinary RNA library proof (frozen contract: ordinary Input needs its
        # own RNA retention/preparation and conventional library proof).
        input_role = bool(re.search(r'(?<![a-z0-9])(?:input(?:rna)?)(?![a-z0-9])', identity_text, re.I)) and \
            not re.search(r'(?<![a-z0-9])(?:ip|enriched|pulldown|pull[- ]down|capture)(?![a-z0-9])', identity_text, re.I)
        if shared_parallel and not identity_special:
            affinity = amplicon = panel = small = ribo = end_tag = circular = False
        if end_tag_sibling and not explicit_end_identity:
            end_tag = False
        if input_role and _has(protocol_evidence, r'\b(?:poly\(?a\)?|mrna|total rna|rrna[- ]deplet|librar\w*|adapter|reverse transcription|cdna|fragment)\b'):
            affinity = False
        conventional_member = _has(branch, r'\brna[- ]?seq\b') and not _has(
            branch, r'\b(?:bisulfite|methyl(?:ation|ome)|wgbs|chip|atac|cut[ -]?(?:&|and)[ -]?tag|hi[- ]?c|dnase)\b')
        if chemical and not identity_special and ordinary_branch and conventional_member and \
                not _has(identity_text, r'\b4s[uU]|slam|dart|glori|nascent\b'):
            chemical = False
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
        elif _has(identity,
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
