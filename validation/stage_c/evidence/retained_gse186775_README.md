# GSE186775 — Run report

**SOP:** SOP-GEO-002 1.2.0  
**Run:** GSE186775 · **Mode:** RESUME

## 1. Run summary

**Outcome: SUCCESS — the selected short-read FASTQ delivery is complete and published.**

SOP-GEO-002 processed GSE186775: it selected 1 GSM(s), approved 1 SRR(s) and expected 2 FASTQ object(s).

- **Delivered:** 2 of 2 expected FASTQ object(s) (1 of 1 approved SRR(s)); 1 runnable handoff unit(s).
- **Coverage:** delivery completeness COMPLETE for the selected scope (selection mode SUBSET).
- **Main limitation:** No additional run-specific limitation was recorded.
- **Start here:** [02_fastq/BRS001_handoff.tsv](02_fastq/BRS001_handoff.tsv) — the per-unit handoff table.
- **Result location:** `/home/yangeforever/SOP_GEO_Development/GEO002_StageC_Readme_Probe_20260925/GSE186775`

## 2. Methods draft

*Suggested wording for researcher review and adaptation.*

SOP-GEO-002 retrieved the public short-read FASTQ objects for the selected GSM(s) of GSE186775 from the NCBI GEO/SRA/ENA archives through the supported direct-FTP route. It verified the linked GEO/SRA/ENA identities and delivered-file integrity, organized the approved sequencing runs into complete SE/PE units, and published them with relative per-unit metadata and a BRS-001 handoff table.

## 3. Key outputs

Open the handoff table first; the FASTQ files are the delivered sequencing reads.

| Output | File or location | Contents | Intended use |
| --- | --- | --- | --- |
| BRS-001 handoff | [02_fastq/BRS001_handoff.tsv](02_fastq/BRS001_handoff.tsv) | One complete physical SE/PE unit per row with GEO/SRA/ENA identities. | Primary file for routine SOP-BRS intake. |
| FASTQ unit SRR16612849 | [SRX12813867_SRR16612849_1.fastq.gz](02_fastq/SRX12813867_SRR16612849_1.fastq.gz) [SRX12813867_SRR16612849_2.fastq.gz](02_fastq/SRX12813867_SRR16612849_2.fastq.gz) | PE unit; sample GSM5660823; run SRR16612849. | Sequencing reads to hand to BRS-001; R1/R2 are one paired unit. |
| Library metadata | [01_metadata/library_metadata.tsv](01_metadata/library_metadata.tsv) | Scoped library/strand/UMI declarations with evidence references. | Downstream library context; not a delivered read object. |

## 4. Next steps

1. Open `02_fastq/BRS001_handoff.tsv` and hand the FASTQ units to SOP-BRS-001 for its reference/processing decisions.
2. Check the sample/run/read-role relationship in section 6 before analysis.
3. Resolve the current limitation: No additional run-specific limitation was recorded.

## 5. Inputs and task scope

- **Data source and input:** one NCBI GEO Series, GSE186775.
- **Selected task:** GSM-level selection (SUBSET); the delivery unit is a complete physical sequencing unit (one SE FASTQ or one R1/R2 pair).

| Scope | Count and unit | Meaning |
| --- | --- | --- |
| Selected for this task | 1 GSM | Final ELIGIBLE GSMs selected by the user or All. |
| Expected delivery | 1 SRR / 2 FASTQ object | Approved public runs and their expected files. |
| Accepted or delivered | 1 SRR / 2 FASTQ object | Complete, integrity-checked delivered objects. |
| Excluded before selection | 0 GSM | Scientific exclusions; not incomplete delivery. |
| Not completed | 0 GSM | Selected scope with no completed unit, when recorded. |
| Unresolved scope | 0 GSM | Scope not established; affects interpretation. |

- **Final ELIGIBLE population:** 34 GSM; REVIEW_REQUIRED: 0 GSM.

## 6. Processing and interpretation

SOP-GEO-002 performed archive retrieval and delivery organization; it did not perform sequencing, alignment, quantification or other downstream analysis.

| Operation performed in this run | Actual method or choice | Effect on the delivered result |
| --- | --- | --- |
| GEO discovery and eligibility | GEO Series SOFT roster with scoped member/library evidence | Defines the ELIGIBLE GSM population |
| Identity resolution | Linked GEO/SRA/ENA experiment/run/file facts | Freezes the approved SRR set |
| Directed selection | GSM-level user selection | Fixes the selected denominator |
| Acquisition | Pinned direct-FTP fetchngs projection | Downloads the expected FASTQ objects |
| Qualification and publication | Checksum, gzip, mate and completeness gates | Publishes only complete, qualified units |

- **Reference used:** none — GEO-002 does not align or quantify; downstream reference choice belongs to SOP-BRS-001.
- **Data organization:** one complete SE/PE unit per handoff row; FASTQ names combine the experiment and run accessions.
- **Archive lifecycle:** change class NO_PRIOR; acquisition action FULL_ACQUISITION.
- **Outside this run's scope:** QC/alignment/quantification and BRS acceptance; producer readiness is not BRS intake acceptance.

## 7. Checks and limitations

| Check relevant to using this result | Observed outcome | Meaning for the researcher |
| --- | --- | --- |
| Identity reconciliation | PASS | Archive identity relationship state. |
| File integrity (checksum/gzip/mate) | PASS | Delivered-object integrity, not biological quality. |
| Delivery completeness | COMPLETE | Selected-scope completeness; distinguishes partial and no-result. |
| Publication | SUCCESS | Whether an accepted formal project was published. |
| Producer BRS readiness | 1 ready / 0 not ready | Producer-side conclusion, not BRS acceptance. |
| Biological / downstream QC | NOT_EVALUATED | No QC, alignment or quantification was performed. |

**Limitations affecting use**

- No additional run-specific limitation was recorded.
- UNKNOWN/CONFLICT strandedness is not a resolved direction and must be tested by BRS on the reads.

Metadata PASS alone is not delivery SUCCESS. Technical integrity checks are not biological or downstream-analysis QC.
