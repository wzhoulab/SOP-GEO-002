# Issue #25: v1.6.1 1,000-GSE validation

This Stage is in progress and is **not ready for acceptance or release
closeout**. [Issue #25](https://github.com/wzhoulab/SOP-GEO-002/issues/25)
and its latest owner scope revision are the Stage Contract and handoff record.

The baseline being executed is the actual installed **v1.6.0 Current Formal**:
source `792ec95625a167db1e30f7c46b415f9c048e1fea`, archive SHA-256
`906245023b9afa3741b63d68302b3432f517e20502fd667ed7b1a4d15dbdacbf`, portable
release identity `9a0ed8adc392c1c7dadd76b7e5fa201c7f9ea8c431c6a65f95dcbc3f14ce3b8b`.
The archive was retrieved through the official GitHub release route, checked
against its published sidecar, and installed in a task-owned Home on WSL2
x86_64. The user's active installation and earlier accepted results are outside
this exercise.

[cohort_manifest.tsv](cohort_manifest.tsv) freezes exactly 1,000 unique GSEs:
Stage 0 = 100, Stage 1 = 500, Stage 2 = 400; cross-stage overlap = 0. SHA-256:
`9b180367c7ed6e4ea6eb8d6ceb87597508da8cd337251278996b4b2030c9cee8`.
Execution order is the exact immutable v1.6.0 execution-roster order. The
original GEO-003 stage record position is retained separately. The accepted
original Git rosters and durable GEO-003 roster reconcile; [integrity.json](integrity.json)
records their exact identities and the current BENEDICT v1.0 review commit.

[execution_results.tsv](execution_results.tsv) is the append-only invocation
record. An interrupted invocation retains its own archive identity and is
retried; it is never represented as a completed observation. Every successful
capture excludes FASTQ payloads. The installed product performs discovery,
identity resolution, normal All selection when offered, and its supported
metadata/pre-transfer path; the runner sends Quit at authorization. No read
transfer is authorized: **`read_file_transfers_authorized = 0`**.

Independent reference inputs are extracted by [reference_inputs.py](reference_inputs.py)
from retained raw GEO SOFT, SRA XML and ENA responses. Only official response
provenance columns are read from the mixed identity evidence record; derived
scientific assessments are ignored. Product classifications, selected GSMs,
approved SRRs, and file-discovery results are not reference inputs. Exact GEO
and explicit SRA/ENA assertions establish member relationships; shared BioSample
identity and query filenames do not. Reference adjudication, freeze and comparison
remain unfinished. No accuracy, sensitivity, specificity, precision or NPV
claim has yet been established; no implementation defect or scientific-contract
counterexample disposition is claimed at this point.

[reference_member_answers.tsv](reference_member_answers.tsv) contains the
independently reviewed **provisional** answers. Each review is bound to the
SHA-256 of its exact source-only input record. [build_reference.py](build_reference.py)
refuses missing reviews, changed source identities, invalid positive/negative
axis combinations and an incomplete cohort freeze. Unreviewed work does not
become `UNRESOLVED` merely to fill the table. The freeze is immutable once made.
The compact [reference_evidence.jsonl.gz](reference_evidence.jsonl.gz) retains
those exact input facts and provenance; [reference_source_accounting.json](reference_source_accounting.json)
reconciles their complete GEO roster and relationship counts. These records
currently cover the reviewed source snapshots, and do not imply full-cohort
completion.

The product-evidence compiler [compile_product_results.py](compile_product_results.py)
reuses the immutable v1.6.0 installed-output parsing responsibilities. Its entry
point requires the complete reference freeze before opening product scientific
outputs. It retains preliminary observations separately from final experiment
scope and final GSM scope with no observed SRX. Pre-transfer file expectations
and available source facts survive a failed complete-set freeze; they do not
become a supported complete set or a delivered FASTQ result.

[scientific_comparison.py](scientific_comparison.py) checks both reference and
product freezes before comparison. Binary metrics use paired determinate
`TARGET`/`NON_TARGET` states, with every reference-`UNRESOLVED` and product-review
or unassessed case counted separately. The report also retains the full
determinate-reference denominator, paired coverage, and target recognition
across every determinate reference target. These checks have been exercised
with synthetic observations; actual cohort comparison remains pending.
Axis agreement compares the recorded admission meaning (positive, negative,
unresolved or conflict); finer biological/library categories remain in the
reference and product records. Exact GSE/GSM/SRX joins preserve reference-only
and product-only relationships. Product-only relationships are counted outside
the independent-reference denominator. A dataset negative requires the complete
member set; an observed target establishes the positive existential claim.
Every material discrepancy needs an evidence-based owner classification bound
to the exact frozen comparison inputs before the comparison can be frozen.

Raw task-owned invocation archives remain outside the source repository, named
and checksummed by the execution record. Source-only reference inputs retain
the response checksum, retrieval provenance and invocation observation interval.
The final compact reference and scientific comparison evidence will replace
this provisional navigation when the complete exercise reconciles.

The superseded current validation tree was removed from this branch. Its exact
historical evidence remains available under [immutable v1.6.0](https://github.com/wzhoulab/SOP-GEO-002/tree/v1.6.0/validation)
and earlier Formal tags/releases. Removing it from the Stage branch does not
invalidate or reanalyze earlier Formal results. The approved [scientific contract](../docs/scientific_contract.md)
is unchanged. Merge, tag, Release publication and Current Formal transition
remain separately authorized future actions.

Direct validation commands (task-owned paths are explicit arguments):

```sh
python3 validation/freeze_cohort.py --geo003 /path/to/exact-GEO-003-checkout
python3 tests/test_issue25_cohort.py
python3 validation/run_cohort.py --home /path/to/task-home --raw-root /path/to/raw/baseline
python3 validation/reference_inputs.py --storage-root /path/to/workspace --output /path/to/raw/reference/member_inputs.jsonl --source-accounting /path/to/raw/reference/source_accounting.json
python3 validation/build_reference.py --inputs /path/to/raw/reference/member_inputs.jsonl --adjudications /path/to/raw/reference/adjudications.tsv --source-accounting /path/to/raw/reference/source_accounting.json
python3 -m unittest discover -s tests -p 'test_issue25*.py'
```

`freeze_cohort.py` establishes the freeze before execution; do not rerun it to
change an in-use freeze record. `run_cohort.py` verifies the installed Formal
payload and frozen cohort, preserves invocation evidence, and continues missing
or interrupted entries. It orchestrates the formal product and provides no
alternate scientific classifier or downloader.
The reference-build command above writes a provisional snapshot. Add `--freeze`
only after all 1,000 GSE source states and every assessable member have been
independently reviewed and reconciled. Product comparison follows that freeze.
After the complete reference freeze, compile and freeze the stable full product
journal with `python3 validation/compile_product_results.py --storage-root
/path/to/workspace --freeze`.
Then run `python3 validation/scientific_comparison.py` to compile the comparison
and identify pending owner reviews. An explicit `--owners /path/to/reviews.tsv`
binds the reviewed GSE/GSM/SRX, owner classification, evidence and rationale to
the reported `comparison_inputs_sha256`; add `--freeze` only after all material
discrepancies have an evidenced owner. These comparison commands have not yet
been run on the actual cohort.
