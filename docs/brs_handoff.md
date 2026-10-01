# BRS-001 handoff field guide

SOP-GEO-002 produces `02_fastq/BRS001_handoff.tsv` automatically when a run
publishes at least one complete, integrity-checked short-read unit. It is a
projection of the already published facts in `01_metadata/` and `09_manifest/`;
it is not a second fact source and it never changes the approved set, expected
artifacts, reconciliation, completeness or publication state.

## Unit of a row

One row is exactly one complete physical sequencing unit of the delivery:

- `SE`: one single-end FASTQ.
- `PE`: one explicitly corresponding R1/R2 pair.

A row is **not** automatically one GSM, one biological replicate, one SRX/ERX/DRX
or one SRR/ERR/DRR. When one GSM has several runs, there is one row per actual
complete unit. A run whose mate is missing or whose objects did not qualify is
never written as a row and is never recast as SE or as a usable pair. The same
physical FASTQ never appears in two rows.

## Columns

| Column | Meaning |
| --- | --- |
| `unit_id` | Unique identifier of one complete physical unit within this delivery, tied to exactly this row's files. In a routine one-run/one-unit delivery it is the run accession. |
| `sample_id` | The actual GSM for GEO data. |
| `source_experiment` | The explicitly linked SRX/ERX/DRX experiment, never an assumed physical library id. |
| `source_run` | The actual SRR/ERR/DRR origin(s). If a real merge later contributes several runs to one unit, all origins are preserved here and `unit_id` stays distinct from any single run. |
| `organism` | The declared organism of the unit's library. |
| `organism_context` | `RESOLVED`, `MIXED_UNRESOLVED`, `CONFLICT` or `MISSING`. A known mixed background stays visible instead of being flattened to one organism. |
| `assay` | The declared library strategy, e.g. `RNA-Seq`. |
| `library_selection` | The declared library selection, e.g. `cDNA`. |
| `layout` | `SE` or `PE`. |
| `fastq_1` | Single-end or left FASTQ path **relative to this handoff file's directory**. Empty only if the file is unavailable, which never happens for a written row. |
| `fastq_2` | Right FASTQ path for `PE`; empty for `SE`. |

Paths are relative to `02_fastq/`, so copying or moving the whole isolated
delivery directory keeps them resolvable without rewriting the table. Every
relative FASTQ path in a published handoff resolves inside that same delivery,
including additive deliveries whose inherited units were materialized from a
prior accepted delivery; consuming the new delivery never requires the prior
snapshot.

## Relationship to the other records

`BRS001_handoff.tsv` carries only the direct inputs a routine intake needs.
Longer protocol text, provenance, strand declarations, UMI context and source
observations remain in their existing records:

- `01_metadata/library_metadata.tsv` — scoped library declarations and evidence.
- `09_manifest/expected_artifacts.tsv` — frozen pre-acquisition expectations.
- `09_manifest/artifact_reconciliation.tsv` — delivered object qualification.
- `09_manifest/delivery_completeness.tsv` — selected/approved/expected/completed
  and withheld scope, including units that are not runnable.
- `09_manifest/sample_readiness.tsv` — per-GSM producer readiness and reasons.

## Producer UMI structure

`01_metadata/library_metadata.tsv::molecular_umi_structure` is producer metadata,
not a BRS parameter choice. It is populated only when
`molecular_umi_status=PRESENT_RESOLVED`. An empty structure **does not mean UMI
absence**: interpret it together with `molecular_umi_status` and the deposited
declaration in `molecular_umi_context`.

| Status | Structure | Meaning |
| --- | --- | --- |
| `ABSENT` | empty | Explicit absence. |
| `NOT_REPORTED` | empty | No positive declaration. |
| `PRESENT_UNRESOLVED` | empty | UMI present, but structure evidence is insufficient. |
| `PRESENT_RESOLVED` | non-empty | Bounded normalized structure. |

Components are separated by `|`, attributes by `;`. The fixed keys are
`representation=INLINE|READ_NAME`, `read=R1|R2` when applicable,
`position=start|end`, and `length` (a positive integer). For example:

```text
representation=INLINE;read=R1;position=start;length=8|representation=INLINE;read=R2;position=end;length=8
representation=READ_NAME;position=start;length=8
```

Inline components require an explicit read, UMI boundary and length bound to
the same component. Read-name components require explicit applicability to
submitted/deposited/delivered FASTQs, name boundary and length; analysis-only,
negated and unselected alternatives do not resolve the delivered representation.
BRS still verifies the actual FASTQs and owns final extraction, deduplication
and counting parameter selection. `BRS001_handoff.tsv` remains the existing
11-column physical-unit handoff; no UMI column is added to it.

## Examples

Routine SE delivery (`GSE` short-read single-end run):

```text
unit_id    sample_id   source_experiment   source_run    organism       organism_context   assay     library_selection   layout   fastq_1                     fastq_2
SRR000001  GSM000001   SRX000001           SRR000001     Homo sapiens   RESOLVED           RNA-Seq   cDNA                SE       SRX000001_SRR000001.fastq.gz
```

Routine PE delivery:

```text
unit_id    sample_id   source_experiment   source_run    organism       organism_context   assay     library_selection   layout   fastq_1                       fastq_2
SRR000002  GSM000002   SRX000002           SRR000002     Homo sapiens   RESOLVED           RNA-Seq   cDNA                PE       SRX000002_SRR000002_1.fastq.gz  SRX000002_SRR000002_2.fastq.gz
```

Same GSM, two runs (two complete units, not merged and not called replicates):

```text
unit_id    sample_id   source_experiment   source_run    ...  layout   fastq_1   fastq_2
SRR000003  GSM000003   SRX000003           SRR000003     ...  SE       ...
SRR000004  GSM000003   SRX000004           SRR000004     ...  PE       ...       ...
```

Future lab-made data may follow the same input convention with local
identifiers, but this table does not create a lab-made analysis entry in
GEO-002 and no GEO-002 run exports lab-made data.

## Limits BRS owns

GEO-002 records official archive declarations and delivered-file facts. BRS
checks the actual FASTQs and then chooses the reference, processing and
parameters: pairing, read lengths, ordinary adapters, detected strandedness and
quality are BRS decisions. A declared `UNKNOWN`/`CONFLICT` strandedness, a
present-but-unresolved UMI structure, or a missing UMI statement is carried in
the existing records as a limitation for BRS to verify on the data; it is not a
GEO-002 rejection of the unit and GEO-002 does not guess UMI trimming or
stranding. A `BRS_READY=YES` producer conclusion is not BRS intake acceptance.
