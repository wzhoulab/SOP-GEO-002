# Issue #25: v1.6.1 1,000-GSE Stage evidence

The substantive Issue #25 Stage is complete on this branch and is ready for a
separately authorized v1.6.1 release-closeout Stage. This record is the compact
current validation set; it does not assign Formal, release, tag, merge, or
Current Formal status.

The comparison baseline is the actual installed **v1.6.0 Current Formal**:

- source commit `792ec95625a167db1e30f7c46b415f9c048e1fea`;
- archive SHA-256 `906245023b9afa3741b63d68302b3432f517e20502fd667ed7b1a4d15dbdacbf`;
- portable release identity `9a0ed8adc392c1c7dadd76b7e5fa201c7f9ea8c431c6a65f95dcbc3f14ce3b8b`.

The archive was checked against its published sidecar and installed in the
task-owned WSL2 x86_64 Home. The current product comparison therefore remains
an exact v1.6.0 Formal result; the contract-preserving source correction below
is a v1.6.1 Candidate change and has not been released.

## Locked cohort and execution

[cohort_manifest.tsv](cohort_manifest.tsv) freezes exactly 1,000 unique GSEs:
Stage 0 = 100, Stage 1 = 500, and Stage 2 = 400, with zero cross-stage overlap.
Its SHA-256 is
`9b180367c7ed6e4ea6eb8d6ceb87597508da8cd337251278996b4b2030c9cee8`.
The exact v1.6.0 execution-roster order and the independent original GEO-003
record position are retained. [integrity.json](integrity.json) records the
accepted roster identities, the durable GEO-003 roster, the BENEDICT v1.0
review commit `bdc993d624fc052fb144f04f9a4b08cbd2f03c2b`, and all frozen hashes.

[execution_results.tsv](execution_results.tsv) contains 2,488 append-only
invocations for all 1,000 GSEs. The chronology and quality selector used by the
compiler retains exactly one valid archive per GSE: 299 selected invocations
exit `0` and 701 retain the Formal stop/review exit `2`; selected last stages
are metadata preflight 405, identity resolution 593, and GEO discovery 2.
All 1,000 selected archives exist, match their recorded SHA-256, and contain no
FASTQ, read archive, BAM, CRAM, or equivalent read-file member. Eleven failed or
interrupted capture attempts remain as historical retry rows; none is the
selected observation and none has a selected capture error. Every invocation
and every compiled dataset has `read_file_transfers_authorized = 0`.

The product ledgers reconcile to 1,000 dataset rows, 30,328 member
relationships, and 20,364 pre-transfer file-reference rows with zero compiler
errors. Of the file-reference rows, 16,227 are
`SUPPORTED_PRETRANSFER_SET_FROZEN` and 4,137 are
`APPROVED_RUN_WITHOUT_FROZEN_EXPECTED_OBJECTS`; these are metadata/pre-transfer
outcomes only. No FASTQ read was authorized or transferred.

## Independent reference set

[reference_inputs.py](reference_inputs.py) extracted only retained official GEO,
NCBI SRA, and ENA response facts and their provenance. It did not read product
judgments, selected GSMs, approved SRRs, or product file results. The frozen
source-input SHA-256 is
`b10797595f58621e4678cf74cd7786f8c0660b912365d0daa03abaddf863735c`;
the source accounting covers all 1,000 GSEs and all 30,328 retained member
relationships.

[adjudicate_reference.py](adjudicate_reference.py) and
[build_reference.py](build_reference.py) produced and froze 30,328 independent
member answers before product comparison. The final answer counts are
`TARGET=12,135`, `NON_TARGET=15,074`, and `UNRESOLVED=3,119`; every member has
one answer, including an explicit `UNRESOLVED` state where the source axes do
not support a decision. The frozen answer SHA-256 is
`ade068ceb1aa24f40eec9bc015ec65ca1cd0f9d656b36451c9a290cc66a82b95`, and the
reference freeze is `2026-10-07T16:51:02.421053+00:00`.

The independent adjudicator was corrected before this final freeze to include
the current-member GEO `Sample_extract_protocol_ch1` field in observation and
task evidence. This fixed an oracle implementation omission for explicit
single-nucleus members; it did not change the frozen scientific contract. The
source evidence archive SHA-256 is
`b9e15639bbade4871db44628486bda8cbf70fb3bdd8b6516282a15a01b4564c8`.
GSE301966 has the retained-source limitation `GEO_SOFT_NOT_RETAINED`, and
GSE328870 has
`NO_EXPLICIT_GEO_SRA_MEMBER_RELATIONSHIP_IN_RETAINED_OFFICIAL_SOURCES`.
Other member-level limitations remain explicit in the reference rows; no
unreconciled package-sample assertion was promoted to a relationship.

## Scientific comparison and ownership

[scientific_comparison.py](scientific_comparison.py) opened the product outputs
only after the cohort, reference, and product freeze checks passed. The frozen
comparison input identity is
`ec91ca426dd2755a26c953bde1ebaaf79c2cccd191474dbcd63b611b211b0a13`, and the
comparison SHA-256 is
`9cfb0a6270a1857cf997f990e8947f519cc559eab1a656c8fb7e396496425f55`.
The comparison freeze is `2026-10-07T16:51:56.503303+00:00`.

The paired determinate denominator is 23,765 of 27,209 determinate reference
members. The state cells are:

| reference | product NON_TARGET | product TARGET | product UNRESOLVED | product UNASSESSED |
|---|---:|---:|---:|---:|
| NON_TARGET | 11,508 | 1,662 | 1,876 | 28 |
| TARGET | 64 | 10,531 | 1,536 | 4 |
| UNRESOLVED | 866 | 1,219 | 1,034 | 0 |

The paired scientific counts are `TP=10,531`, `FP=1,662`, `TN=11,508`, and
`FN=64`. The reproducible metrics are sensitivity/recall 0.9939594148,
specificity 0.8738041002, PPV 0.8636922825, NPV 0.9944694089, accuracy
0.92737218599, paired determinate coverage 0.8734242346, and recognition of
all determinate reference targets 0.8678203543. Product review remains explicit
for 3,412 determinate-reference members and product is unassessed for 32.

[classify_discrepancy_owners.py](classify_discrepancy_owners.py) generated
[discrepancy_owners.tsv](discrepancy_owners.tsv), which covers all 13,399
material discrepancy members with the same frozen comparison identity. Its
SHA-256 is
`2e056c9eb7899d4363f39fb113eb0ee5b5eeaa80fbf6682bbccd8c5952cb6f3a`.
The owner counts are:

- `PRODUCT_IMPLEMENTATION_DEFECT`: 1,295;
- `REFERENCE_ORACLE_ERROR`: 64;
- `SOURCE_ENVIRONMENT_VARIATION`: 2,424;
- `IDENTITY_SOURCE_INCOMPLETENESS`: 32;
- `SCIENTIFIC_CONTRACT_COUNTEREXAMPLE_AMBIGUITY`: 919;
- `EVIDENCE_INSUFFICIENT_TO_DECIDE`: 8,665.

The product conflict rows remain scientific-contract counterexamples. Rows
whose supported path had no observed SRX remain source/acquisition variation;
ambiguous SRX parents remain identity incompleteness. No unresolved or
conflicting row was relabeled to improve a metric.

## Candidate correction and verification

The v1.6.1 Candidate source adds explicit `3SEQ` and direct `QuantSeq FWD/REV`
end-tag recognition in [python/geo_eligibility.py](../python/geo_eligibility.py).
The retained-source Candidate smoke checks classify GSE28866 (3SEQ) and
GSE333689 (QuantSeq FWD) as `NOT_ELIGIBLE`/`end_tag`; the focused regression
tests are `test_3seq_is_an_end_tag_task` and
`test_quantseq_fwd_is_an_end_tag_task`. The complete `test_stage_a_science`
suite passes (16 tests), as does the Issue #25 suite (34 tests). The installed
v1.6.0 Formal output and comparison remain unchanged as the baseline; the
Candidate has not been installed, tagged, merged, or released.

The current validation directory contains only this v1.6.1 evidence set and
the scripts needed to reproduce its freeze, compilation, comparison, and owner
binding. The superseded validation tree remains reachable from immutable
v1.6.0 and earlier Formal tags/releases. The scientific contract, supported
acquisition route, Formal scope, and zero-read boundary were not expanded.

Useful checks on this committed state are:

```sh
python3 -m unittest discover -s tests -p 'test_issue25*.py'
python3 -m unittest tests.test_stage_a_science
python3 -m py_compile validation/*.py python/geo_eligibility.py
python3 validation/classify_discrepancy_owners.py
```

This branch has no merge, tag, Release publication, Current Formal transition,
or FASTQ read transfer. It is ready only for the separately authorized release-
closeout Stage.
