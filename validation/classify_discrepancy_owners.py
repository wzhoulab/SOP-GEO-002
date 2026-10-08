#!/usr/bin/env python3
"""Bind every material comparison discrepancy to an evidence-based owner.

An owner is assigned only from a verified root-cause group or from a directly
observed source/identity condition.  Disagreement direction and product
disposition alone never decide ownership.

The groups below were established by inspecting the retained authoritative
official-source records (GEO SOFT, NCBI SRA, ENA) for the group's members, the
frozen independent reference rows for those members, and the installed v1.6.0
Formal product rows.  Each group's evidence basis is carried into the
owner_evidence column.  Groups whose contract-preserving repair was completed
in the v1.6.1 Candidate are marked `corrected`; groups whose confirmed repair is
not completed in this pass remain explicit product-defect ownership so the
remaining limitation is visible rather than relabelled.  Cases without
sufficient group evidence remain EVIDENCE_INSUFFICIENT_TO_DECIDE.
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

# --- verified group registries -------------------------------------------------
# Product implementation defects whose contract-preserving repair is included in
# the v1.6.1 Candidate on this branch (see validation/README.md for identities).
CANDIDATE_CORRECTED_GROUPS = {
    'GSE28866': ('END_TAG_LIBRARY_RECOGNITION',
                 "installed v1.6.0 included genuine 3SEQ end-tag libraries: member description "
                 "'Experiment type: 3SEQ' and the 3' mRNA-end isolation protocol; the v1.6.1 "
                 "Candidate adds explicit end-tag recognition"),
    'GSE333689': ('END_TAG_LIBRARY_RECOGNITION',
                  "installed v1.6.0 included genuine QuantSeq FWD libraries: member protocol "
                  "'Quantseq FWD chemistry (Lexogen)'; the v1.6.1 Candidate recognizes QuantSeq FWD/REV"),
    'GSE235616': ('END_TAG_LIBRARY_RECOGNITION',
                  "installed v1.6.0 included genuine QuantSeq 3'-mRNA libraries: member protocol "
                  "'3'Seq libraries ... QuantSeq 3'-mRNA-Seq Library Prep Kit FWD'; the v1.6.1 "
                  "Candidate recognizes 3'Seq and QuantSeq 3'-mRNA variants"),
    'GSE293833': ('RESTRICTED_CAPTURE_FALSE_POSITIVE',
                  "installed v1.6.0 matched ordinary 'strand-specific cDNA synthesis' as a restricted "
                  "capture in an OVCA433 poly(A) mRNA library; the v1.6.1 Candidate excludes "
                  "strand/first/second-strand wording"),
    'GSE341161': ('RESTRICTED_CAPTURE_FALSE_POSITIVE',
                  "installed v1.6.0 matched ordinary 'strand-specific cDNA libraries' (KAPA Stranded "
                  "RNA-Seq) as a restricted capture; the v1.6.1 Candidate excludes strand wording"),
    'GSE302255': ('CIRCRNA_ARTIFICIAL_CONSTRUCTION',
                  "installed v1.6.0 treated BGI DNA-nanoball/rolling-circle library construction as "
                  "native circRNA enrichment; the v1.6.1 Candidate classifies it as artificial construction"),
    'GSE296858': ('RIBOSOME_PROFILING_RECOGNITION',
                  "installed v1.6.0 included RiboLace ribosome-profiling libraries; member titles and "
                  "protocol carry explicit RiboLace/ribosome-protected-fragment evidence; the v1.6.1 "
                  "Candidate recognizes RiboLace"),
    'GSE207643': ('M5C_IMMUNOPRECIPITATION_RECOGNITION',
                  "installed v1.6.0 included m5C RNA-immunoprecipitation libraries: member identity "
                  "and protocol declare m5C immunoprecipitation; the v1.6.1 Candidate recognizes "
                  "antibody-based m5C capture"),
}

# Conflict rows caused by a shared series protocol that describes a sibling
# single-cell workflow while the member identity resolves the member.  Corrected
# in the Candidate by member-scoped identity precedence over protocol-only
# opposing branches.
CANDIDATE_CORRECTED_CONFLICT_GSE = {
    'GSE275471': "member identity declares 'transcriptomic single cell'; the shared protocol's "
                 "'Libraries for bulk RNA-seq' sentence is a sibling branch; the v1.6.1 Candidate "
                 "resolves member-scoped cell identity instead of failing closed",
    'GSE305389': "member SRA title declares 'Bulk RNA sequencing (bulkRNA-seq) was performed on "
                 "FACS-isolated BM MSC'; the shared 10x branch is a sibling workflow; the v1.6.1 "
                 "Candidate resolves member-scoped bulk identity instead of failing closed",
    'GSE306885': "member libraries are Smart-seq preparations of FACS-sorted cell pools; the "
                 "shared ATAC-seq/single-cell wording is a sibling branch; the v1.6.1 Candidate "
                 "resolves the member-scoped declaration instead of failing closed",
}

# Verified member relationships for groups whose GSEs contain mixed libraries.
# The m5C repair applies only to the four members whose identity and protocol
# declare m5C capture; GSE207643 also carries PAR-CLIP and RNA-bisulfite
# members that must not inherit that owner.
M5C_MEMBERS = {
    ('GSE207643', 'GSM7709760', 'SRX21361963'),
    ('GSE207643', 'GSM7709761', 'SRX21361964'),
    ('GSE207643', 'GSM7709762', 'SRX21361965'),
    ('GSE207643', 'GSM7709763', 'SRX21361966'),
}
# GSE207643 RNA-bisulfite members: the member protocol performs bisulfite
# conversion ('Bisulfite treatment was performed using the EZ RNA methylation
# Kit'), a chemical RNA-modification measurement; the installed v1.6.0 product
# admitted them as conventional targets.  Repair not completed in this pass.
GSE207643_BISULFITE_MEMBERS = {
    ('GSE207643', 'GSM7709752', 'SRX21361066'),
    ('GSE207643', 'GSM7709753', 'SRX21361067'),
    ('GSE207643', 'GSM7709754', 'SRX21361068'),
    ('GSE207643', 'GSM7709755', 'SRX21361069'),
    ('GSE207643', 'GSM7709756', 'SRX21361070'),
    ('GSE207643', 'GSM7709757', 'SRX21361071'),
    ('GSE207643', 'GSM7709758', 'SRX21361072'),
    ('GSE207643', 'GSM7709759', 'SRX21361073'),
}

# Confirmed product over-exclusions whose repair is NOT completed in this pass.
# Evidence: the member's own protocol carries a labelled sibling assay (small
# RNA / RIP / CLIP / nascent / chemical) while member identity and library
# declarations are a conventional bulk short-read library.  The owner is
# asserted only for a determinate conventional reference that the product
# excluded (reference TARGET -> product NON_TARGET).
UNFIXED_SIBLING_TASK_LEAK_GSE = {
    'GSE249616': 'small RNA',
    'GSE244473': 'RNA immunoprecipitation',
    'GSE292272': 'SLAM-seq/4sU nascent RNA',
    'GSE184349': 'psi-RIP',
    'GSE239310': 'CLIP',
    'GSE271398': 'CLIP',
    'GSE311343': 'single-cell workflow',
    'GSE141083': 'RIP',
}

# Confirmed product under-recognition of a special assay that the member's own
# evidence declares; repair NOT completed in this pass.  The owner is asserted
# only where the product admitted the member as a conventional target.
UNFIXED_MISSED_SPECIAL_GSE = {
    'GSE260508': '4-thiouridine pulse-chase (4sU) labelling of the sequenced RNA',
    'GSE265885': 'TT-seq / 4-thiouracil nascent-RNA chemistry',
    'GSE211057': 'click-chemistry nasency labelling',
    'GSE211058': 'click-chemistry nasency labelling',
}

# Residual verified reference gaps found while bounding the groups above.  The
# member-level retained evidence supports the product's exclusion while the
# frozen reference records a determinate TARGET; the reference identity is
# deliberately retained and its correction remains a recorded limitation.
REFERENCE_GAP_GROUPS = {
    'GSE296342': (
        'REFERENCE_MISSED_GLORI_CHEMISTRY',
        'member protocol performs GLORI-Seq chemistry (GLORI-Seq was performed ... non-methylated '
        'adenosines were deaminated), which the frozen contract retains as a chemical/enzymatic RNA '
        'measurement; the product chemical exclusion is contract-supported while the frozen reference '
        'records TARGET; reference correction deferred, frozen reference identity retained',
        lambda row: row['reference_target_state'] == 'TARGET' and row['product_disposition'] == 'rna_modification_chemical'),
    'GSE181437': (
        'REFERENCE_MISSED_SINGLE_CELL_LIBRARY',
        'member libraries belong to a multimodal 10x single-cell assay (TotalSeq-C surface-protein and '
        'gene-expression libraries); the product cell-resolved exclusion is member-supported while the '
        'frozen reference records TARGET; reference correction deferred, frozen reference identity retained',
        lambda row: row['reference_target_state'] == 'TARGET' and row['product_disposition'] == 'cell_resolved'),
    'GSE275299': (
        'REFERENCE_MISSED_NASCENT_TLSEQ',
        'member protocol declares TL-seq with 4-thiouridine labelling (TLseq ... dox24h s4U 2h), a '
        'nascent-RNA measurement the frozen contract retains as non-target; the product exclusion is '
        'contract-supported while the frozen reference records TARGET; reference correction deferred, '
        'frozen reference identity retained',
        lambda row: row['reference_target_state'] == 'TARGET' and row['product_disposition'] == 'protein_rna_crosslink_capture'),
}

# Confirmed product technology-conflict artifact from a shared protocol that
# describes both long-read and short-read sibling branches; repair NOT
# completed in this pass.
UNFIXED_TECH_CONFLICT_GSE = {'GSE127890', 'GSE280788'}


RATIONALE = {
    'END_TAG_LIBRARY_RECOGNITION':
        'The installed v1.6.0 product admitted a genuine end-tag library as a conventional transcriptome. '
        'The contract-preserving repair is included in the v1.6.1 Candidate on this branch and no scientific '
        'contract rule was changed.',
    'RESTRICTED_CAPTURE_FALSE_POSITIVE':
        'Ordinary strand-specific cDNA synthesis was read as a restricted target capture. The repair is '
        'included in the v1.6.1 Candidate; the frozen contract was unchanged.',
    'CIRCRNA_ARTIFICIAL_CONSTRUCTION':
        'Artificial DNB/rolling-circle library construction was read as native circRNA enrichment. The '
        'repair is included in the v1.6.1 Candidate; the frozen contract was unchanged.',
    'RIBOSOME_PROFILING_RECOGNITION':
        'Explicit ribosome-profiling library evidence was not recognized. The recognition repair is included '
        'in the v1.6.1 Candidate.',
    'M5C_IMMUNOPRECIPITATION_RECOGNITION':
        'Antibody-based m5C capture evidence was not recognized. The recognition repair is included in the '
        'v1.6.1 Candidate.',
    'OBSERVATION_CONFLICT_SIBLING_BRANCH':
        'A shared series protocol described a sibling single-cell workflow; the fail-closed observation '
        'conflict is an attribution artifact. Member-scoped identity now takes precedence in the v1.6.1 Candidate.',
    'SIBLING_ASSAY_TASK_LEAK':
        'A labelled sibling assay in a shared protocol was attributed to a conventional member. This is a '
        'confirmed product over-exclusion; the repair is not completed in this pass and remains an explicit '
        'product limitation.',
    'SPECIAL_ASSAY_NOT_RECOGNIZED':
        'The member protocol declares a special measurement that the installed product did not recognize. '
        'This is a confirmed product limitation; the repair is not completed in this pass.',
    'TECHNOLOGY_CONFLICT_SIBLING_BRANCH':
        'A sibling read-technology branch in a shared protocol produced a fail-closed conflict. This is a '
        'confirmed product attribution limitation; the repair is not completed in this pass.',
    'AMBIGUOUS_SRX_PARENT':
        'The supported product path could not establish one canonical SRX parent. The identity gap is retained '
        'without inferring a scientific state.',
    'FINAL_GSM_NO_OBSERVED_SRX':
        'The supported pre-transfer path retained no observed SRX at Formal evaluation time. The discrepancy '
        'is owned by source/acquisition variation, with the zero-read boundary unchanged.',
    'AGREEING_FINAL_STATE_AXIS_DIFFERENCE':
        'Both evidence systems agree on the final target state; only axis projections or per-axis '
        'admissions differ. No defect is established and the difference does not change the target '
        'classification.',
    'PRODUCT_ABSTENTION_WITH_DETERMINATE_REFERENCE':
        'The independent review is determinate while the product withheld a determinate result. The '
        'product review or insufficiency reason is retained; no defect is asserted in this pass.',
    'REFERENCE_ABSTENTION_WITH_PRODUCT_STATE':
        'The independent review abstained while the product recorded a determinate state. The abstention '
        'preserves uncertainty; no defect is asserted in this pass.',
    'REFERENCE_MISSED_GLORI_CHEMISTRY':
        'The member protocol declares GLORI-Seq chemical m6A measurement and the product chemical exclusion is '
        'contract-supported, while the frozen reference records TARGET. The frozen reference identity is '
        'deliberately retained; its correction remains a recorded limitation of this pass.',
    'REFERENCE_MISSED_SINGLE_CELL_LIBRARY':
        'The member libraries belong to a multimodal 10x single-cell assay and the product cell-resolved '
        'exclusion is member-supported, while the frozen reference records TARGET. The frozen reference '
        'identity is deliberately retained; its correction remains a recorded limitation of this pass.',
    'REFERENCE_MISSED_NASCENT_TLSEQ':
        'The member protocol declares TL-seq with 4-thiouridine labelling and the product exclusion is '
        'contract-supported, while the frozen reference records TARGET. The frozen reference identity is '
        'deliberately retained; its correction remains a recorded limitation of this pass.',
    'UNRESOLVED_ROOT_CAUSE':
        'No verified root-cause group or direct source condition applies. Ownership remains explicitly '
        'unresolved; no defect is asserted from disagreement direction or product disposition alone.',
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


def member_key(row):
    return (row['gse_accession'], row['gsm_accession'], row['srx_accession'])


CANDIDATE_GROUP_PREDICATES = {
    'GSE28866': lambda row: row['reference_reason'] == 'END_TAG_RNA' and row['product_target_state'] == 'TARGET',
    'GSE333689': lambda row: row['reference_reason'] == 'END_TAG_RNA' and row['product_target_state'] == 'TARGET',
    'GSE235616': lambda row: row['reference_reason'] == 'END_TAG_RNA' and row['product_target_state'] == 'TARGET',
    'GSE293833': lambda row: row['reference_target_state'] == 'TARGET' and row['product_disposition'] == 'targeted_rna',
    'GSE341161': lambda row: row['reference_target_state'] == 'TARGET' and row['product_disposition'] == 'targeted_rna',
    'GSE302255': lambda row: row['reference_target_state'] == 'TARGET' and row['product_disposition'] == 'circrna_enriched',
    'GSE296858': lambda row: row['reference_reason'] == 'RIBOSOME_RNA' and row['product_target_state'] == 'TARGET',
    'GSE207643': lambda row: member_key(row) in M5C_MEMBERS,
}


def group_owner(row):
    """Return (owner, group_id, evidence) for a verified group, else None.

    Every group is bounded to the member relationships that actually satisfy
    its verified root cause; a GSE name alone never assigns an owner.
    """
    gse = row['gse_accession']
    if gse in CANDIDATE_CORRECTED_GROUPS and CANDIDATE_GROUP_PREDICATES.get(gse, lambda row: False)(row):
        group, evidence = CANDIDATE_CORRECTED_GROUPS[gse]
        return ('PRODUCT_IMPLEMENTATION_DEFECT', group,
                'group=%s; %s; reference=%s; product=%s; product_archive_sha256=%s; '
                'reference_input_sha256=%s' % (
                    group, evidence, row['reference_target_state'], row['product_target_state'],
                    row['product_raw_archive_sha256'], row['reference_input_sha256']))
    if row['product_disposition'] == 'scientific_conflict' and gse in CANDIDATE_CORRECTED_CONFLICT_GSE:
        return ('PRODUCT_IMPLEMENTATION_DEFECT', 'OBSERVATION_CONFLICT_SIBLING_BRANCH',
                'group=OBSERVATION_CONFLICT_SIBLING_BRANCH; %s; product_archive_sha256=%s; '
                'reference_input_sha256=%s' % (
                    CANDIDATE_CORRECTED_CONFLICT_GSE[gse], row['product_raw_archive_sha256'],
                    row['reference_input_sha256']))
    if (gse in UNFIXED_SIBLING_TASK_LEAK_GSE and row['reference_target_state'] == 'TARGET'
            and row['product_target_state'] == 'NON_TARGET'):
        return ('PRODUCT_IMPLEMENTATION_DEFECT', 'SIBLING_ASSAY_TASK_LEAK',
                'group=SIBLING_ASSAY_TASK_LEAK; member-level %s branch is a labelled sibling assay in a '
                'shared series protocol while member identity and library declarations describe a '
                'conventional bulk short-read library; reference=TARGET; product_disposition=%s; '
                'product_archive_sha256=%s; confirmed but not repaired in this pass' % (
                    UNFIXED_SIBLING_TASK_LEAK_GSE[gse], row['product_disposition'],
                    row['product_raw_archive_sha256']))
    bisulfite_member = gse == 'GSE207643' and member_key(row) in GSE207643_BISULFITE_MEMBERS
    if ((gse in UNFIXED_MISSED_SPECIAL_GSE or bisulfite_member)
            and row['reference_target_state'] == 'NON_TARGET' and row['product_target_state'] == 'TARGET'):
        cue = UNFIXED_MISSED_SPECIAL_GSE.get(gse, 'RNA-bisulfite conversion (chemical RNA-modification measurement)')
        return ('PRODUCT_IMPLEMENTATION_DEFECT', 'SPECIAL_ASSAY_NOT_RECOGNIZED',
                'group=SPECIAL_ASSAY_NOT_RECOGNIZED; member protocol declares %s; the installed v1.6.0 '
                'product retained TARGET; product_archive_sha256=%s; confirmed but not repaired in this '
                'pass' % (cue, row['product_raw_archive_sha256']))
    if row['product_disposition'] == 'scientific_conflict' and gse in UNFIXED_TECH_CONFLICT_GSE:
        return ('PRODUCT_IMPLEMENTATION_DEFECT', 'TECHNOLOGY_CONFLICT_SIBLING_BRANCH',
                'group=TECHNOLOGY_CONFLICT_SIBLING_BRANCH; the shared protocol describes a sibling '
                'read-technology branch, so the fail-closed conflict is an attribution artifact rather '
                'than a same-object contradiction; product_archive_sha256=%s; confirmed but not repaired '
                'in this pass' % row['product_raw_archive_sha256'])
    if gse in REFERENCE_GAP_GROUPS:
        group, evidence, predicate = REFERENCE_GAP_GROUPS[gse]
        if predicate(row):
            return ('REFERENCE_ORACLE_ERROR', group,
                    'group=%s; %s; reference=%s; product=%s; product_archive_sha256=%s; '
                    'reference_input_sha256=%s' % (
                        group, evidence, row['reference_target_state'], row['product_target_state'],
                        row['product_raw_archive_sha256'], row['reference_input_sha256']))
    return None


def classify(row):
    grouped = group_owner(row)
    if grouped:
        return grouped
    if row['assessment_basis'] == 'AMBIGUOUS_SRX_PARENT':
        return ('IDENTITY_SOURCE_INCOMPLETENESS', 'AMBIGUOUS_SRX_PARENT',
                'Formal assessment_basis=AMBIGUOUS_SRX_PARENT; the supported product path could not '
                'establish one canonical SRX parent for this GSM; product_raw_archive_sha256=%s; '
                'reference_input_sha256=%s' % (
                    row['product_raw_archive_sha256'], row['reference_input_sha256']))
    if row['assessment_basis'] == 'FINAL_GSM_NO_OBSERVED_SRX':
        return ('SOURCE_ENVIRONMENT_VARIATION', 'FINAL_GSM_NO_OBSERVED_SRX',
                'Formal assessment_basis=FINAL_GSM_NO_OBSERVED_SRX; the supported pre-transfer path '
                'retained no observed SRX for this GSM at Formal evaluation time; '
                'product_raw_archive_sha256=%s; reference_input_sha256=%s' % (
                    row['product_raw_archive_sha256'], row['reference_input_sha256']))
    # No verified defect group or direct source condition applies.  These
    # remaining groups are distinguished by the relationship of the two final
    # states; none asserts a defect.
    ref_state, product_state = row['reference_target_state'], row['product_target_state']
    if ref_state == product_state:
        return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'AGREEING_FINAL_STATE_AXIS_DIFFERENCE',
                'Both evidence systems record the same final target state (%s); the material '
                'discrepancy is an axis projection or per-axis admission difference and no defect is '
                'established. reference_reason=%s; product_disposition=%s; discrepancies=%s' % (
                    ref_state, row['reference_reason'], row['product_disposition'], row['discrepancies']))
    if ref_state in ('TARGET', 'NON_TARGET') and product_state == 'UNRESOLVED':
        return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'PRODUCT_ABSTENTION_WITH_DETERMINATE_REFERENCE',
                'The independent review records a determinate reference state (%s) while the product '
                'withheld a determinate result (product_disposition=%s); the product review/insufficiency '
                'reason is retained without asserting a product defect in this pass. discrepancies=%s' % (
                    ref_state, row['product_disposition'], row['discrepancies']))
    if ref_state == 'UNRESOLVED' and product_state in ('TARGET', 'NON_TARGET'):
        return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'REFERENCE_ABSTENTION_WITH_PRODUCT_STATE',
                'The independent review abstained (UNRESOLVED) while the product recorded a determinate '
                'state (%s); the reference abstention preserves uncertainty and no defect is established. '
                'product_disposition=%s; discrepancies=%s' % (
                    product_state, row['product_disposition'], row['discrepancies']))
    return ('EVIDENCE_INSUFFICIENT_TO_DECIDE', 'UNRESOLVED_ROOT_CAUSE',
            'No verified root-cause group applies to this member. reference_target_state=%s; '
            'product_target_state=%s; reference_reason=%s; product_disposition=%s; discrepancies=%s; '
            'reference_input_sha256=%s; product_raw_archive_sha256=%s' % (
                row['reference_target_state'], row['product_target_state'], row['reference_reason'],
                row['product_disposition'], row['discrepancies'], row['reference_input_sha256'],
                row['product_raw_archive_sha256']))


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
    groups = collections.Counter()
    for row in material:
        joined = dict(row)
        joined.update({
            'reference_input_sha256': references.get(key(row), {}).get('reference_input_sha256', row['reference_input_sha256']),
            'product_raw_archive_sha256': products.get(key(row), {}).get('raw_archive_sha256', row['product_raw_archive_sha256']),
        })
        owner, group, evidence = classify(joined)
        if owner not in OWNERS or not evidence:
            raise ValueError('Invalid ownership result for ' + repr(key(row)))
        rows.append(dict(
            gse_accession=row['gse_accession'], gsm_accession=row['gsm_accession'],
            srx_accession=row['srx_accession'], owner_classification=owner,
            owner_evidence=evidence, owner_rationale='group=%s; %s' % (group, RATIONALE[group]),
            comparison_inputs_sha256=comparison_identity))
        counts[owner] += 1
        groups[group] += 1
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
        'group_counts': dict(sorted(groups.items())),
        'comparison_inputs_sha256': comparison_identity,
        'output': str(args.output),
    }, sort_keys=True))


if __name__ == '__main__':
    main()
