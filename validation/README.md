# Issue #25: v1.6.1 Stage evidence — owner acceptance-review corrective pass

This is the primary reader entry point for the Issue #25 v1.6.1 Stage evidence on
`work/v1.6.1-issue-25`. The owner acceptance review of `2d02969` authorized a
focused corrective continuation of the **same** Stage; this record supersedes the
earlier validation presentation. It does not assign Formal, release, tag, merge,
or Current Formal status, and it is not a request for release-closeout.

The corrective pass changed three things and left the scientific contract
unchanged:

1. the independent reference review was corrected where its evidence scoping was
   demonstrably wrong (shared series protocols, downstream-analysis prose, kit
   names, ERCC spike-ins, RNA-exome kits, sibling assay branches);
2. the ownership compiler now assigns owners only from verified root-cause
   groups or directly observed source conditions — never from disagreement
   direction or product disposition alone;
3. contract-preserving product defects were repaired in the v1.6.1 Candidate and
   the final `execution_results.tsv` now shows the 1,000 selected observations
   instead of the superseded retry rows.

## Exact identities

| Object | Identity |
|---|---|
| Exact v1.6.0 Formal source commit | `792ec95625a167db1e30f7c46b415f9c048e1fea` |
| Exact v1.6.0 Formal archive SHA-256 | `906245023b9afa3741b63d68302b3432f517e20502fd667ed7b1a4d15dbdacbf` |
| Exact v1.6.0 Formal release identity | `9a0ed8adc392c1c7dadd76b7e5fa201c7f9ea8c431c6a65f95dcbc3f14ce3b8b` |
| Locked cohort (1,000 GSE, 100/500/400) | `9b180367c7ed6e4ea6eb8d6ceb87597508da8cd337251278996b4b2030c9cee8` |
| Corrected independent reference (30,328 answers) | `a24b7c86edbc1f05f6270eb0be77f30aa074fd3555382508713d986a0bf98ac8` |
| Corrected reference input identity | `b10797595f58621e4678cf74cd7786f8c0660b912365d0daa03abaddf863735c` |
| Corrected adjudication identity | `3c640281b439004e7e55f2139e8fa0a90937ee2845e61b558d4d85d53bc042d1` |
| Comparison input identity | `eecc7cb39044fd2e44c9f3f3ff027858ddb11b38f1a5f1a19ba5b03b7da6c145` |
| Frozen comparison SHA-256 | `4a8fc1b9e3b149416dd19ea5c9fe2e63ddff2e11c8614e6dccd1ca7c84e5cf98` |
| Evidence-based ownership table (12,131 rows) | `7e1976970ed2f849d4c6a32c5792d5217726680348836dff348002a161db2ea6` |
| Selected execution journal (1,000 rows) | `06866111d4b357285108f64fc4f27563fb46798aa9f58afb470d3be8104da036` |
| v1.6.1 Candidate correction commit | `4856c2a` (branch `work/v1.6.1-issue-25`) |
| v1.6.1 Candidate science module (`python/geo_eligibility.py`) | `0d752481d58517ae6e64a1db73f348571de111104802226511178f882955745f` |
| v1.6.1 Candidate bundle SHA-256 | `a161a80be011f4485dfddd8bf8879aab3cc01147a1a19bad832f5d1a5ac7cd27` |
| v1.6.1 Candidate lifecycle release identity | `5489ac99a9bfaa8ebb2920787f77ffb21b4c99cab031a6beb27327aae2fdca08` |

Superseded identities remain reachable: the pre-correction reference
`ade068ceb1aa24f40eec9bc015ec65ca1cd0f9d656b36451c9a290cc66a82b95`, comparison
`9cfb0a6270a1857cf997f990e8947f519cc559eab1a656c8fb7e396496425f55` (input
`ec91ca426dd2755a26c953bde1ebaaf79c2cccd191474dbcd63b611b211b0a13`), and
ownership table `2e056c9eb7899d4363f39fb113eb0ee5b5eeaa80fbf6682bbccd8c5952cb6f3a`
(13,399 rows) are preserved at commit `2d02969`. The first corrective-pass
comparison `177d5e4379d1d179b59344e7416949023d88bcdb79b1526618825cfc9ed0174c`
and ownership table `374c0c60f57affe820d1db1f29b35391b1b68053fe8891ccebcbd1a2f5d48db3`
(12,131 rows) are preserved at commit `1116c5f`; the second pass changed only
owner labels for 174 member relationships, with identical comparison metrics.
The pre-compaction 2,488-invocation journal and the eleven failed/interrupted
retry rows are preserved in Git history and in the owned runner logs under
`GEO002_Issue25_Raw/`.

## Correction of the independent reference review

The reference is reconstructed from retained official GEO/SRA/ENA source facts
only ([reference_inputs.py](reference_inputs.py), [adjudicate_reference.py](adjudicate_reference.py),
[build_reference.py](build_reference.py)). The frozen source inputs are unchanged.
The corrective pass fixed evidence scoping that had mis-assigned whole groups:

- a shared SOFT multi-branch protocol no longer marks a bulk member as
  single-cell/nucleus/spatial, and a member-scoped identity declaration takes
  precedence over protocol-only sibling branches;
- downstream-analysis prose is no longer used to establish a measurement
  selection (DART-seq/circRNA/nascent mentions, RNA-exome analyses, etc.);
- kit and reagent names (`Single Cell/Low Input`, `10x sample buffer`), the drug
  name `gem`, FACS population statements and GEM/Chromium sibling branches no
  longer count as partition evidence;
- ERCC/spike-in mentions no longer make a conventional library synthetic;
  `RNA exome` kits are no longer DNA assays; `RNA-Bisulfite` libraries are now
  chemical/enzymatic RNA measurements;
- sibling assay branches (QuantSeq beside NEBNext poly(A), small RNA beside
  RNA-seq, MeRIP/eCLIP beside RNA-seq) no longer exclude the conventional
  member; the template-switching `5' end of RNA Template` wording is no longer
  an end-tag measurement; `amplicons deep sequencing` and `strand-specific
  cDNA` are no longer restricted measurements.

The corrected answer counts are `TARGET=13,765`, `NON_TARGET=13,230`,
`UNRESOLVED=3,333`, total 30,328 (was `12,135 / 15,074 / 3,119`), matching
[reference_member_answers.tsv](reference_member_answers.tsv),
[cohort_summary.json](cohort_summary.json) and the frozen integrity record.
Every member still has one answer and every `UNRESOLVED` remains a legitimate
abstention outside binary accuracy denominators.

## Product corrections in the v1.6.1 Candidate

The Candidate repairs contract-preserving defects confirmed by member-level
evidence; none changes the frozen contract:

- **end-tag libraries** (`3SEQ`, `QuantSeq FWD/REV`, `3'Seq`,
  `QuantSeq 3'-mRNA-Seq`) are no longer admitted as conventional transcriptomes;
- **strand-specific cDNA** wording no longer triggers a restricted capture;
- **BGI DNA-nanoball/rolling-circle construction** is no longer native circRNA
  enrichment;
- **RiboLace** ribosome profiling and **antibody-based m5C capture** are now
  recognized;
- **member-scoped identity now outranks protocol-only sibling branches** in the
  observation/technology attribution, removing the fail-closed conflicts caused
  by shared protocols that describe a sibling single-cell or long-read workflow.

The Candidate was built with `scripts/build_release_bundle.sh` from the
correction commit and installed through the real lifecycle path into an isolated
task-owned home. The bundle SHA-256, lifecycle release identity and focused-run
results are recorded in [integrity.json](integrity.json) and in the Issue #25
handoff; the bundle's `python/geo_eligibility.py` hash is identical to the
branch source hash above. The exact v1.6.0 Formal installation
in the task raw home was not modified, and no read file was authorized or
transferred.

Focused end-to-end checks through the installed Candidate entry are recorded in
[candidate_focused_execution.tsv](candidate_focused_execution.tsv) (driver:
[verify_candidate.py](verify_candidate.py); it answers only the ordinary `All`
selection and `Quit`, never `Proceed`). The record holds 16 runs from Candidate
source commit `1ac79c9`, bundle `a161a80b…`, release identity `5489ac99…`; the
captured archives are retained under `GEO002_Issue25_Raw/candidate/`. Every run
has `read_file_transfers_authorized = 0` and no capture error. Observed
classifications from the actual entry:

- GSE28866: 93 of 99 member assessments are `end_tag` (excluded 3SEQ); the six
  conventional siblings remain targets; metadata preflight `PASS` with 6
  approved SRRs / 12 expected files.
- GSE333689 (47 members) and GSE235616 (9 members): all `end_tag` (QuantSeq
  FWD/REV, `3'Seq`, `QuantSeq 3'-mRNA-Seq`), no false conventional admission.
- GSE316548: all 36 cell-line members are conventional targets; the sibling
  QuantSeq branch for the patient samples is not attributed to them.
- GSE293833 and GSE341161: all members are conventional targets (the
  strand-specific capture false positive is gone); GSE293833 preflight `PASS`
  (6 approved / 12 expected).
- GSE302255: the five false `circrna_enriched` exclusions are gone; they now
  remain in product review because the retained protocol does not establish the
  population observation, while the four miRNA-seq members stay `small_rna`.
- GSE296858: the 12 RiboLace members are `ribosome_profiling`; 12 conventional
  members are targets (`PASS`, 12 approved / 24 expected) and 6 long-read
  members remain `long_read_outside_scope`.
- GSE308167: all 10 members are `spatial_resolved`.
- GSE279284: 109 bulk members that the former shared-protocol attribution had
  excluded (the old false positives) are now conventional targets; 20 members
  remain in review and 2 are long-read.
- GSE171537: all 60 conventional members are targets.
- GSE345464: 20 genuine 10x members stay `cell_resolved`; the 20 bulk members
  previously misread from the shared 10x protocol no longer produce false
  exclusions (they remain in review), and the ATAC members stay out of scope.
- GSE207643: the four m5C libraries are `rna_modification_ip` and the 24
  conventional members are targets.
- The unfixed sibling-leak defects are demonstrated as still present:
  GSE244473 (41 `rna_immunoprecipitation` exclusions), GSE249616 (58 `small_rna`
  exclusions) and GSE292272 (67 `nascent_rna` exclusions) — these remain
  explicitly recorded product limitations.

## Measured scientific comparison (v1.6.0 installed product vs corrected reference)

The comparison still evaluates the **exact installed v1.6.0 Formal** product
result set; these numbers are **not** v1.6.1 Candidate performance. All 30,328
member relationships are compared; the paired determinate denominator is 23,602
of 26,995 determinate reference members.

| reference | product NON_TARGET | product TARGET | product UNRESOLVED | product UNASSESSED |
|---|---:|---:|---:|---:|
| NON_TARGET | 11,409 | 252 | 1,541 | 28 |
| TARGET | 251 | 11,690 | 1,820 | 4 |
| UNRESOLVED | 778 | 1,470 | 1,085 | 0 |

`TP=11,690`, `FP=252`, `TN=11,409`, `FN=251`; sensitivity/recall 0.9789799849,
specificity 0.9783895035, PPV 0.9788980070, NPV 0.9784734134, accuracy
0.9786882468, paired determinate coverage 0.8743100574, and recognition of all
determinate reference targets 0.8492553578. Product review remains explicit for
3,361 determinate-reference members; product is unassessed for 32. Per-axis
determinate agreement is observation 0.9858, task 0.9353, technology 0.9981;
dataset-level target recognition is 0.9707 on the 752 datasets with complete
determinate comparisons.

## Evidence-based discrepancy ownership

[classify_discrepancy_owners.py](classify_discrepancy_owners.py) now assigns an
owner only from a verified root-cause group bound to evidence-qualified member
relationships (member-level retained source evidence quoted in `owner_evidence`)
or a directly observed source condition. A GSE name alone never assigns an
owner: mixed-library GSEs such as GSE28866, GSE296858 and GSE207643 contain
conventional, special-assay and long-read siblings, and the group predicates
keep each verified root cause on the members that satisfy it. The previous
provisional labels were not carried over: the old 64 `REFERENCE_ORACLE_ERROR`,
1,295 `PRODUCT_IMPLEMENTATION_DEFECT` and 919
`SCIENTIFIC_CONTRACT_COUNTEREXAMPLE_AMBIGUITY` counts were direction-based and
are superseded. All 12,131 material discrepancies are classified:

| Owner | Rows | Meaning |
|---|---:|---|
| `PRODUCT_IMPLEMENTATION_DEFECT` | 1,303 | verified product defects (1,071 repaired in the Candidate, 232 confirmed but unrepaired) |
| `SOURCE_ENVIRONMENT_VARIATION` | 2,057 | supported path retained no observed SRX at Formal time |
| `IDENTITY_SOURCE_INCOMPLETENESS` | 32 | no canonical SRX parent could be established |
| `REFERENCE_ORACLE_ERROR` | 42 | residual verified reference gaps retained with the frozen reference identity |
| `SCIENTIFIC_CONTRACT_COUNTEREXAMPLE_AMBIGUITY` | 0 | the former conflict rows were attribution artifacts |
| `EVIDENCE_INSUFFICIENT_TO_DECIDE` | 8,697 | no verified defect; grouped by relationship of the two states |

Within `EVIDENCE_INSUFFICIENT_TO_DECIDE`: agreeing final state with axis
projection differences 4,800; product abstention with a determinate reference
2,347; reference abstention with a product state 1,473; unclassified root cause
77.

Verified product-defect groups (`owner_rationale` names the group; corner cases
below):

- corrected in the v1.6.1 Candidate (1,071 rows): end-tag recognition 149,
  restricted-capture false positive 13, circRNA artificial construction 5,
  RiboLace 12, m5C capture 4 (only the four members declaring m5C capture),
  observation-conflict sibling branch 888;
- confirmed but **not repaired in this pass** (232 rows): sibling assay task
  leak 154 (GSE249616, GSE244473, GSE292272, GSE184349, GSE239310, GSE271398,
  GSE311343, GSE141083), special assay not recognized 47 (GSE260508,
  GSE265885, GSE211057, GSE211058, plus the eight GSE207643 RNA-bisulfite
  members), technology conflict sibling branch 31 (GSE127890, GSE280788).

The member-level bounding of these groups revised the earlier 380-row figure:
148 rows that had inherited a GSE-level product-defect label do not satisfy the
claimed root cause. Of those, 42 are residual verified reference gaps recorded
under `REFERENCE_ORACLE_ERROR` (18 GSE296342 GLORI-Seq chemistry, 12 GSE181437
10x single-cell libraries, 12 GSE275299 4-thiouridine TL-seq), 71 are agreeing
final-state axis differences, and 35 are product abstentions with a determinate
reference. Their frozen reference identity is deliberately retained and their
reference correction remains a recorded limitation; they are not relabelled as
corrected product behavior.

The old FN/FP priority populations were resolved as follows: 46 of the 64
old false-negative members were oracle defects and disappear with the corrected
reference; 18 were verified product defects (13 strand-specific capture, 5 DNB
library construction) and are repaired in the Candidate. The former 1,295
"product defect" rows were dominated by oracle over-exclusion (shared
protocols, analysis prose, kit names, ERCC, RNA exome) and no longer appear as
discrepancies; the remaining verified product defects are listed above. The
former 919 conflicts were all shared-protocol attribution artifacts (857
GSE275471, 25 GSE305389, 22 GSE127890, 9 GSE280788, 6 GSE306885).

## Execution and pre-transfer record

`execution_results.tsv` now records the **1,000 selected observations** (299
exit `0`, 701 Formal stop/review exit `2`; selected last stages: metadata
preflight 405, identity resolution 593, GEO discovery 2). Every selected archive
exists and matches its recorded SHA-256, and no selected archive contains FASTQ,
read archive, BAM, CRAM, or equivalent read-file members. The chronology/quality
selector in [compile_product_results.py](compile_product_results.py) accepts
either the compacted journal or the pre-compaction 2,488-row journal; running it
against the compacted file reproduces the frozen product ledgers byte-for-byte
(dataset `e2bd49dc…`, member `6bab1927…`, file-reference `a093c446…`).

`read_file_transfers_authorized` is `0` in every journal row, every compiled
dataset, and every focused Candidate run. The supported pre-transfer outcomes
remain 16,227 `SUPPORTED_PRETRANSFER_SET_FROZEN` and 4,137
`APPROVED_RUN_WITHOUT_FROZEN_EXPECTED_OBJECTS` file-reference rows.

## Supported claims, unsupported claims, and limitations

Supported now: the exact v1.6.0 Formal measured comparison above (with its
corrected reference identity and explicit denominators); the evidence-based
ownership groups; the focused installed-Candidate verification recorded in
`candidate_focused_execution.tsv`; and the zero-read boundary.

Not supported / not performed: no full 1,000-GSE rerun of the v1.6.1 Candidate
(the baseline metrics are v1.6.0 only); no fresh macOS qualification or new
platform claim (existing qualifications are unchanged and not re-claimed); no
release, tag, merge, or Current Formal transition; no FASTQ transfer.

Remaining limitations: the 232 confirmed-but-unrepaired product defects above;
42 residual reference gaps retained with the frozen reference identity; 8,697
unresolved-ownership discrepancies (grouped, not individually adjudicated);
reference `UNRESOLVED` 3,333 and product review/abstention with a determinate
reference 3,361; the retained source limitations GSE301966
`GEO_SOFT_NOT_RETAINED` and GSE328870
`NO_EXPLICIT_GEO_SRA_MEMBER_RELATIONSHIP_IN_RETAINED_OFFICIAL_SOURCES`, plus
member-level `LINKED_EXPERIMENT_LIBRARY_XML_NOT_RETAINED` (241),
`NO_EXPLICIT_EXPERIMENT_RELATIONSHIP_IN_RETAINED_SOURCES` (3,360) and
`CONTRADICTORY_EXPLICIT_EXPERIMENT_GEO_PARENT` (8); and the unresolved
source/environment rows retained under `SOURCE_ENVIRONMENT_VARIATION`.

## Reproduce this record

```sh
python3 -m unittest discover -s tests -p 'test_issue25*.py'
python3 -m unittest tests.test_stage_a_science
python3 -m py_compile validation/*.py python/geo_eligibility.py
python3 validation/classify_discrepancy_owners.py
python3 validation/scientific_comparison.py --owners validation/discrepancy_owners.tsv
python3 validation/verify_candidate.py --home <candidate-home> --raw-root <raw-root> \
  --expected-release-identity 5489ac99a9bfaa8ebb2920787f77ffb21b4c99cab031a6beb27327aae2fdca08 \
  --bundle-sha256 a161a80be011f4485dfddd8bf8879aab3cc01147a1a19bad832f5d1a5ac7cd27 \
  --gse GSE28866 --gse GSE333689
```

Scientific comparison compilers consume recorded judgments only; no validation
module classifies source evidence or downloads read files. The scientific
contract, supported acquisition route, Formal scope, and zero-read boundary were
not expanded by this pass.
