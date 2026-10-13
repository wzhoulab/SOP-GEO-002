# SOP-GEO-002 validation evidence — v1.6.2 first-reading navigation

This is the single first-reading entry point for the accepted scientific
validation evidence assembled for the v1.6.2 release. The **principal v1.6.2
deliverable is the second-round, target-positive 1,000-GSE stress test measured
with the exact installed v1.6.1 Formal** and its independently accepted
reference. The first-round whole-cohort evidence (measured with installed
v1.6.0, with v1.6.1 contract-preserving corrections) is retained below as
historical evidence with its original identity. The v1.6.2 release itself is an
evidence/documentation and version/packaging closeout: it contains no scientific
implementation change, and it does not repair the known unfixed defects
disclosed here.

## Where to start — v1.6.2 evidence map

| Evidence object | First reading | Exact identity / status |
|---|---|---|
| Second-round accepted reference and cohort (Stage #30) | [stage30_ai_reference/README.md](stage30_ai_reference/README.md) | Owner-accepted at commit `0a3a544e5e6ade05c7abd333b4bbbb6466f3f8b9`; acceptance comment [#6098392805](https://github.com/wzhoulab/SOP-GEO-002/issues/30#issuecomment-6098392805). The file's “PROPOSED” header reflects its pre-acceptance writing; the Owner acceptance comment is the final authority. |
| Installed-v1.6.1 target-positive stress test (Stage #31, Stage C) | [stage_c_stress/README.md](stage_c_stress/README.md) | Scientifically accepted and closed; final branch `work/v1.6.2-stage-c-installed-stress` at `0dc393a46e32c450fac52f299ab9fa602600b4c8`; final acceptance comment [#6135896418](https://github.com/wzhoulab/SOP-GEO-002/issues/31#issuecomment-6135896418). |
| Stage C frozen metrics and comparison | [stage_c_stress/stage_c_metrics.json](stage_c_stress/stage_c_metrics.json), [stage_c_stress/member_comparison.tsv](stage_c_stress/member_comparison.tsv) | Metrics revision 2 (`1e3a8411c03bcaae6685759162444899fa6d3ed48c71c60e3231ec98e82304be`, preserving prior `2f35f28d…`); member comparison `4054d71d4675081c0c25929f15211e363b846daa34b8f2355b3c621ffa50f536`. |
| Stage C frozen-input and revision integrity | [stage_c_stress/integrity.json](stage_c_stress/integrity.json) | Binds the accepted #30 cohort/reference SHA-256, the exact installed v1.6.1 identity, and the derived-metric revision history. |
| Stage C durable raw evidence | `~/sop-work/SOP-GEO-002/v1.6.2-stage-c-stress/raw` (recorded as `raw_root` in `stage_c_stress/integrity.json`) | 1,000 hash-verified installed observations and entry logs on local WSL storage; **not** a public GitHub release asset. |
| First-round evidence (historical) | This file, sections below; [v1.6.1_release_closeout.md](v1.6.1_release_closeout.md) | Measured with the exact installed **v1.6.0**; v1.6.1 corrections verified through focused installed runs (Issue #25, closeout Issue #26). |
| v1.6.2 release identities and qualification | [v1.6.2_release_closeout.md](v1.6.2_release_closeout.md) (created during this closeout Stage) | Records the final v1.6.2 archive/tag identities, payload-equivalence proof, lifecycle qualification and publication readback. |

## Second round (principal v1.6.2 evidence) — installed v1.6.1 target-positive stress test

**What was measured.** All **1,000** independently reference-confirmed
target-bearing GSEs accepted under Issue #30 were invoked once each through the
**real installed v1.6.1 Formal** (official archive SHA-256
`68973d30b491d869484ba02ad326344544e8377936bc0f2675e102439893a677`, installed
release identity `3d461d976ca42bc3c28bc7ff70b7dc8a75b2a45b3129adaf56ea4ace8c2e4a8c`)
from an isolated Stage-owned HOME. The harness answered only `A`/All at the
eligible-GSM selection and `Q`/Quit after capturing the pre-transfer candidate;
**`read_file_transfers_authorized = 0` in all 1,000 observations and no FASTQ /
SRA / read payload exists in the evidence**. 0 capture errors; exit codes 0:443,
2 (product stop):549, 1 (product FAILURE):8. This evidence was accepted and the
Stage closed under Issue #31; it is **not** a v1.6.2-installed measurement.

**Accepted reference.** Issue #30 accepted 1,000 distinct TARGET-bearing GSEs
(A500/B500) and **38,463 current member/library units = 19,927 TARGET / 18,346
NON_TARGET / 190 UNRESOLVED**; B is a GEO selection stratum with **448**
independently mixed-confirmed and **52** mixed-unconfirmed GSEs. Accepted bytes:
`cohort/new_cohort.tsv` `8b7b61d0…`, `reference/gse_reference.tsv` `c11d0626…`,
`reference/units_cohort.tsv.gz` `a6d6a4d7…`.

**Measured outcomes (fixed reference denominators; paired figures are
conditional on the paired-determinate subset).**

| Metric | Value | Denominator / note |
|---|---|---|
| GSE correct target recognition | **567 / 1,000** (A 295, B 272) | ≥1 exact reference TARGET member correctly recognized |
| Target-member coverage | 11,271 correct / 1,102 incorrectly NON_TARGET / 7,542 product-UNRESOLVED / 12 unavailable | 19,927 TARGET units; paired-determinate sensitivity 91.1% (11,271/12,373) |
| Non-target protection | **159 false product TARGET** / 16,577 correct / 686 unresolved / 924 unavailable | 18,346 NON_TARGET units; paired-determinate specificity 99.05% (16,577/16,736) |
| Reference UNRESOLVED | 47 product NON_TARGET / 143 product UNRESOLVED | 190 units; never treated as true negatives |
| Confirmed mixed-assay cohort | 243 recognized; 152 non-target sibling units falsely TARGET in 16 GSEs | 448 CONFIRMED (the 52 mixed-UNCONFIRMED GSEs must never be described as confirmed mixed studies) |
| Paired-determinate confusion | TP 11,271 / FN 1,102 / TN 16,577 / FP 159 | denominator 29,109; PPV 98.6%, accuracy 95.7% |
| Supported pre-transfer reachability | 433 frozen non-empty / 120 preflight review / 8 FAILURE / 438 identity stop / 1 GEO discovery failure | sums to 1,000 |

**Corrected GSE exclusion subtypes (metric revision 2).** Of the unrecognized
GSEs, **43** had at least one reference TARGET member definitively excluded and
none correctly recognized; **38** of those had **all** reference TARGET members
definitively excluded; the other **5** retained **61** product-UNRESOLVED TARGET
members. The stricter all-excluded statement must not be inferred from the
43-GSE predicate.

**Non-target safety propagation — disclosed, unfixed in v1.6.2.**
**159** confirmed NON_TARGET member units were falsely called TARGET and had
product-approved runs (159 approved SRRs). **129 of those 159 units** entered
supported **frozen expected-artifact sets**, corresponding to **211 expected
FASTQ objects across 12 GSEs** (the remaining 30 approved units did not reach
the frozen set). **Zero reads were transferred.** This is a material unresolved
product risk in the pre-transfer planning scope; the v1.6.2 version/packaging
closeout does not remediate it and no v1.6.2 cohort-wide performance claim is
made.

**Evidence-qualified root causes** (member-level evidence; representative rather
than exhaustive review — see `stage_c_stress/README.md` §6.4 and
[ownership_evidence.tsv](stage_c_stress/ownership_evidence.tsv)):

- missed special/limited-RNA task exclusion (159 units / 18 GSEs; e.g. Rpb3-FLAG
  RNA-IP in GSE138898) — the false-approval and frozen-set risk above;
- sibling / shared-protocol task leakage (723+ units: 411 ribosome-profiling,
  312 shared-named-protocol, plus small-RNA/interaction/end-tag/nascent);
- observation-axis false exclusion on shared or negative series text (410 units
  / 6 GSEs; e.g. a bulk library set to `cell_resolved` in GSE107493);
- fail-closed abstention dominates missed coverage (7,542 TARGET units in 423
  GSEs; 321 also cite temporary ENA source failure);
- source/execution gaps: one GSE (GSE15292) failed GEO roster discovery
  temporarily (936 member units unavailable, **not** biological negatives) and
  8 GSEs recorded fetchngs-metadata preflight FAILURE with no frozen set.

**How this evidence must and must not be read.** It is a **target-positive,
conditional benchmark**: it measures recognition, coverage, wrong-inclusion and
pre-transfer reachability given independently confirmed target-bearing series.
It does **not** estimate GEO-wide target prevalence, unbiased GSE specificity or
a random-survey accuracy. Fixed reference denominators and paired-determinate
denominators are reported separately and must not be conflated. The first-round
cohort, product version and denominators are different; the two rounds must not
be juxtaposed as a version performance improvement. Product UNRESOLVED, missing
rows and source failures are not biological negatives.

## Forward handoff for v1.7.0 (concise; unimplemented and not authorized)

The two accepted rounds jointly define the forward scientific agenda. Any
v1.7.0 work requires separate Owner authorization; nothing below is
implemented, approved or implied by the v1.6.2 evidence/documentation closeout.

1. **Improve confirmed target recognition while retaining sibling exclusion and
   pre-transfer safety.** The second round shows the product abstains on 7,542
   reference TARGET units and determinately excludes 1,102 more, while the 159
   false non-target approvals (129 of them inside frozen expected sets) mark
   the safety edge that must not regress. Recognition changes must be judged on
   both sides.
2. **Distinguish fail-closed abstention from determinate error.** Abstention
   (evidence-insufficient / review-required / unresolved SRX scope) and
   determinate exclusion have different causes, evidence and remedies; reports
   must keep them separate.
3. **Regression-test against both independent reference sets after separately
   authorized development.** The first-round corrected reference (30,328 member
   answers; 232 confirmed unfixed defects, 42 known reference errors) and the
   accepted Stage #30 reference (38,463 units; 448 mixed-confirmed) remain
   different, fallible authorities and must both be used, never merged or
   substituted.
4. **Known unfixed disclosures remain in force**: the 159 false non-target
   approvals / 129 frozen-set units / 211 expected objects (second round) and
   the 232 confirmed first-round defects (154 sibling task leak, 47 special RNA
   assays, 31 sibling technology conflicts), plus 42 known reference errors and
   the retained source/identity gaps listed below.

## Historical first-round evidence (v1.6.0 measured / v1.6.1 corrections, retained)

The following sections are the retained v1.6.1-era first-reading narrative for
the first-round evidence. They are preserved for identity and chronology; the
measurements below are of the **exact installed v1.6.0 Formal**, and the v1.6.1
corrections were verified through focused installed runs, not a new whole-cohort
run.

At the v1.6.1 release this was the single first-reading entry point for that
release's scientific validation evidence; it is retained here as historical
narrative. It is the primary scientific
deliverable of the v1.6.1 patch release: it retains the accepted Issue #25
1,000-GSE stress test, the independently reconstructed reference and its
limits, the evidence-qualified discrepancy ownership, the focused installed
v1.6.1 Candidate verification, and the evidence-to-next-action handoff for
v1.6.2/v1.7.0 planning. The release identities, install/upgrade qualification
and publication readback are recorded in
[v1.6.1_release_closeout.md](v1.6.1_release_closeout.md).

The accepted substantive Stage is Issue #25 at
`d9e5291eb282110091800211be9a20ce12550163` on `work/v1.6.1-issue-25`; the
Release Closeout is Issue #26. The scientific contract, supported acquisition
route and platform scope are unchanged from v1.6.0. The whole-cohort execution
measures the **exact installed v1.6.0 Formal** product; the v1.6.1 Candidate's
scientific corrections were verified through 16 focused installed runs, not a
new full-cohort run.

The corrective pass changed three things and left the scientific contract
unchanged:

1. the independent reference review was corrected where its evidence scoping was
   demonstrably wrong (shared series protocols, downstream-analysis prose, kit
   names, ERCC spike-ins, RNA-exome kits, sibling assay branches);
2. the ownership compiler now assigns owners only from verified root-cause
   groups bound to evidence-qualified member relationships or directly observed
   source conditions — never from disagreement direction or product disposition
   alone;
3. contract-preserving product defects were repaired in the v1.6.1 release and
   the final `execution_results.tsv` shows the 1,000 selected observations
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
| Accepted v1.6.1 substantive Stage (Issue #25) | `d9e5291eb282110091800211be9a20ce12550163` (branch `work/v1.6.1-issue-25`) |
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

## Product corrections in v1.6.1

v1.6.1 repairs contract-preserving defects confirmed by member-level evidence;
none changes the frozen contract:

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

The pre-release Candidate used for the focused runs was built with
`scripts/build_release_bundle.sh` from the correction commit and installed
through the real lifecycle path into an isolated task-owned home; the final
v1.6.1 release archive and install/upgrade qualification are recorded in
[v1.6.1_release_closeout.md](v1.6.1_release_closeout.md). The bundle SHA-256, lifecycle release identity and focused-run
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

### How the measured comparison should be read

- These are **v1.6.0 baseline measurements against this qualified reference**.
  They are not v1.6.1 release performance: no full 1,000-GSE run of the
  corrected product exists, and the release is justified by the member-level
  defect evidence and the 16 focused installed runs, not by an assumed metric
  improvement.
- The reference is an independently reconstructed, **fallible** review derived
  from retained official GEO/SRA/ENA records. It is not an infallible external
  gold standard. Forty-two rows are **known incorrect reference judgments** (18
  GSE296342 GLORI-Seq chemistry, 12 GSE181437 10x single-cell libraries, 12
  GSE275299 4-thiouridine TL-seq; see `discrepancy_owners.tsv` under
  `REFERENCE_ORACLE_ERROR`). Their presence means the whole-cohort metrics are
  conditional measurements against a reference that still contains recognized
  flaws, and a perfect-accuracy claim is not supportable. The maximum plausible
  distortion is bounded by those 42 member rows plus the 3,333 explicit
  `UNRESOLVED` abstentions and 8,697 owner-unresolved discrepancies; the frozen
  reference identity is retained deliberately and the correction is deferred to
  a separately justified reference revision.
- Abstentions are not accuracy: product `UNRESOLVED`/`UNASSESSED` and reference
  `UNRESOLVED` stay outside the binary denominators, and coverage is reported
  separately (paired determinate coverage 0.8743).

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

- corrected in v1.6.1 (1,071 rows), with representative member evidence:
  - end-tag recognition 149 — GSE28866 `GSM715426`/`SRX059633` ("Experiment
    type: 3SEQ"), GSE333689 `GSM9770873`/`SRX33650371` ("Quantseq FWD chemistry
    (Lexogen)"), GSE235616 `GSM7506272`/`SRX20753958` (3'Seq/QuantSeq
    `3'-mRNA-Seq` kit);
  - restricted-capture false positive 13 — GSE293833
    `GSM8891322`/`SRX28255485` and GSE341161 `GSM9901137`/`SRX34461542`
    (ordinary strand-specific cDNA synthesis);
  - circRNA artificial construction 5 — GSE302255 `GSM9100533`/`SRX29617960`
    (BGI DNA-nanoball/rolling-circle construction);
  - RiboLace 12 — GSE296858 `GSM8978662`/`SRX28762994`;
  - m5C capture 4 — GSE207643 `GSM7709760`/`SRX21361963` (the only four members
    declaring m5C capture);
  - observation-conflict sibling branch 888 — GSE275471
    `GSM8477349`/`SRX25800222` (member `transcriptomic single cell` vs shared
    protocol bulk sentence), GSE305389 `GSM9170819`/`SRX30035795` (member bulk
    title vs shared 10x branch);
- confirmed but **not fixed in v1.6.1** (232 rows):
  - sibling assay task leak 154 — GSE249616 `GSM7951737`/`SRX22822203` (bulk
    poly(A) member excluded by a shared small-RNA branch), GSE244473
    `GSM7816646`/`SRX21973141` (RIP), GSE292272 `GSM8855085`/`SRX28042651`
    (SLAM/4sU), GSE184349 `GSM5584858`/`SRX12221267` (psi-RIP), GSE239310
    `GSM8696358`/`SRX27156784` (CLIP), GSE271398 `GSM8376181`/`SRX25195841`
    (CLIP), GSE311343 `GSM9323819`/`SRX31225770` (single-cell), GSE141083
    `GSM4194737`/`SRX7223888` (RIP);
  - special assay not recognized 47 — GSE260508 `GSM8118596`/`SRX23785519`
    (4sU pulse-chase, verified from the retained member protocol), GSE265885
    `GSM8230894`/`SRX24370633` (TT-seq), GSE211057 `GSM6448506`/`SRX17033888`
    and GSE211058 `GSM6448508`/`SRX17033890` (Click-iT nascent-RNA capture),
    plus the eight GSE207643 RNA-bisulfite members such as
    `GSM7709752`/`SRX21361066`;
  - technology conflict sibling branch 31 — GSE127890
    `GSM4279366`/`SRX7619605` (ONT + Illumina sibling statements), GSE280788
    `GSM8605822`/`SRX26564584` (PacBio sibling protocol).
- reference gaps retained with the frozen reference identity (42 rows):
  GSE296342 `GSM8968832`/`SRX28681116` (GLORI-Seq chemistry declared by the
  member protocol), GSE181437 `GSM5502393`/`SRX11646014` (multimodal 10x
  single-cell libraries), GSE275299 `GSM8474456`/`SRX25775973` (4sU TL-seq).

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

The installed final v1.6.1 release archive was additionally focused-run through
the same driver (`release_focused_execution.tsv`, seven runs binding archive
SHA-256 `68973d30b491d869484ba02ad326344544e8377936bc0f2675e102439893a677`,
release identity `3d461d976ca42bc3c28bc7ff70b7dc8a75b2a45b3129adaf56ea4ace8c2e4a8c`
and zero read-file authorization). Six runs are field-identical to the accepted
Candidate rows; GSE207643 completes the same accepted 24-SRR approved set from
the Candidate's transient upstream ENA-observation stop to `PASS` with 44
expected files, confirming the corrected m5C-capture path end-to-end.

## Evidence-to-next-action handoff (v1.6.2 and v1.7.0 planning) — superseded historical planning

> Superseded: this table was written before the second round and is retained for
> chronology. Its “v1.6.2 (future, not authorized)” row — the independently
> locked target-enriched cohort — was subsequently delivered and accepted as
> Stage #30/#31 (see the second-round section above). The current forward
> handoff is the **Forward handoff for v1.7.0** section above; none of this
> authorizes v1.7.0 work.

This compact handoff maps the observed findings to possible next questions. It
is evidence navigation for later owner decisions; none of it authorizes v1.6.2
or v1.7.0 work, and a candidate change is not an approved contract change or
implemented behavior.

| Finding (evidence owner) | Status | Representative evidence | Suggested next action |
|---|---|---|---|
| End-tag, strand-specific-capture, DNB/circRNA, RiboLace, m5C, sibling-branch observation/technology corrections | corrected in v1.6.1 | 1,071 rows; GSE28866, GSE333689, GSE235616, GSE293833, GSE341161, GSE302255, GSE296858, GSE207643, GSE275471, GSE305389 | Reuse as fixed baselines; keep regression coverage |
| Sibling-assay task leakage over-excluding conventional bulk members | unfixed product defect (154 rows) | GSE249616, GSE244473, GSE292272, GSE184349, GSE239310, GSE271398, GSE311343, GSE141083 | v1.7.0 candidate scientific-implementation improvement after contract/scope decision |
| Special RNA measurement under-recognition (4sU, TT, click chemistry, RNA-bisulfite) | unfixed product defect (47 rows) | GSE260508, GSE265885, GSE211057, GSE211058, GSE207643 bisulfite members | v1.7.0 candidate vocabulary/implementation improvement |
| Long/short sibling technology conflict | unfixed product defect (31 rows) | GSE127890, GSE280788 | v1.7.0 candidate attribution improvement |
| Known wrong reference judgments | reference issue, frozen identity retained (42 rows) | GSE296342 GLORI, GSE181437 10x single-cell, GSE275299 TL-seq | Separately justified reference revision with new exact reference/comparison identities |
| Unresolved discrepancy ownership | undetermined (8,697 rows) | grouped in `discrepancy_owners.tsv` (`AGREEING_FINAL_STATE_AXIS_DIFFERENCE`, `PRODUCT_ABSTENTION…`, `REFERENCE_ABSTENTION…`, `UNRESOLVED_ROOT_CAUSE`) | Verification/evidence-quality work; not automatically production defects |
| Official-source and identity gaps | source limited | GSE301966 `GEO_SOFT_NOT_RETAINED`; GSE328870 missing member relationship; 241/3,360/8 member-level limitations | Continue source-coverage work; never infer missing identities |
| Target-enriched coverage and pre-transfer yield | planned only | This cohort is a mixed historical survey; prevalence and selection bias are not measured | **v1.6.2 (future, not authorized):** independently lock a new deliberately target-enriched 1,000-GSE bulk conventional short-read cohort, define inclusion rules, reference method, denominator and bias interpretation before testing; measure reference-confirmed target-bearing GSE recognition and supported pre-transfer yield without assuming selection guarantees target truth |
| Remaining scientific-improvement candidates | planned only | The unfixed rows above plus the documented reference/source findings | **v1.7.0 (future, not authorized):** assess focused corrections only after v1.6.1 and v1.6.2 evidence is accepted |

## Supported claims, unsupported claims, and limitations

Supported now: the exact v1.6.0 Formal measured comparison above (with its
corrected reference identity and explicit denominators); the evidence-based
ownership groups; the focused installed-Candidate verification recorded in
`candidate_focused_execution.tsv`; the v1.6.1 release archive and
install/upgrade qualification recorded in
[v1.6.1_release_closeout.md](v1.6.1_release_closeout.md); and the zero-read
boundary.

Not supported / not performed: no full 1,000-GSE rerun of the corrected
product (the baseline metrics are v1.6.0 only, and a metric improvement from the
v1.6.1 corrections is not claimed); no fresh macOS arm64 execution of the
v1.6.1-specific corrections (unchanged components inherit the accepted v1.6.0
qualification); no FASTQ transfer; no v1.6.2 or v1.7.0 work.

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
python3 -m unittest discover -s tests -p 'test_*.py'   # 89 tests
python3 -m unittest tests.test_stage_a_science
python3 tests/test_stage6r2_python_command.py          # direct-run harness
python3 -m py_compile validation/*.py python/geo_eligibility.py
python3 validation/classify_discrepancy_owners.py
python3 validation/scientific_comparison.py --owners validation/discrepancy_owners.tsv
# Accepted Candidate runs (candidate_focused_execution.tsv):
python3 validation/verify_candidate.py --home <candidate-home> --raw-root <raw-root> \
  --expected-release-identity 5489ac99a9bfaa8ebb2920787f77ffb21b4c99cab031a6beb27327aae2fdca08 \
  --bundle-sha256 a161a80be011f4485dfddd8bf8879aab3cc01147a1a19bad832f5d1a5ac7cd27 \
  --gse GSE28866 --gse GSE333689
# Final release runs (release_focused_execution.tsv):
python3 validation/verify_candidate.py --home <installed-final-home> --raw-root <raw-root> \
  --expected-release-identity 3d461d976ca42bc3c28bc7ff70b7dc8a75b2a45b3129adaf56ea4ace8c2e4a8c \
  --bundle-sha256 68973d30b491d869484ba02ad326344544e8377936bc0f2675e102439893a677 \
  --gse GSE28866 --gse GSE333689
```

Scientific comparison compilers consume recorded judgments only; no validation
module classifies source evidence or downloads read files. The scientific
contract, supported acquisition route, Formal scope, and zero-read boundary were
not expanded by this pass.
