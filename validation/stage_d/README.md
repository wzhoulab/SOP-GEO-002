# Stage D evidence navigation

This directory records observations for the v1.5.0 development candidate under
[issue #14](https://github.com/wzhoulab/SOP-GEO-002/issues/14). All 1,000
locked survey GSEs have an installed-product observation. This is not
scientific acceptance, a new platform qualification, or a Formal release.

## Survey roster and comparison basis

The user's [#14 revision](https://github.com/wzhoulab/SOP-GEO-002/issues/14#issuecomment-5827356023)
sets all 1,000 original locked GSEs as installed-product inputs. The two
supplied ZIP packages were checked for path safety, CRC, internal manifest
membership, sizes and SHA-256 values, then extracted separately under the
task-owned `GEO002_StageD_Raw/survey_inputs/` directory while preserving the
original files. The review ZIP also matches its supplied SHA-256 sidecar.
`reconcile_rosters.py` checks their 100 + 500 + 400 GSE identities against
the exact accepted SOP-GEO-003 Git objects; `roster_integrity.json` binds
the ZIP and Git identities. `survey_roster_scope.tsv` accounts for all 1,000
distinct GSEs with zero cross-stage overlap. The historical 60 Stage 0
locked-short and 288 Stage 2 short-index flags only guide the two bounded
execution queues; they do not define admission or final scientific truth.
The subsequently published GEO-003 durable roster at commit
`c67e950ec299fa626acc23181ebde58a4bb7aec4` was fetched at its exact
Git blob identity and checked against the two packages by stage, original
record position, and GSE. All 1,000 records match. Its task-owned source
copy and SHA-256 are identified in `roster_integrity.json`; it supplies an
independent navigation route, not an additional scientific classification.

The Stage 2 review package contains complete final member contexts for 31
GSEs (1,006 records, confirmed against the per-GSE classification counts).
The other 369 Stage 2 studies have only aggregate summaries here; the 600
Stage 0/1 studies lack a complete final member baseline. Historical final
member-by-member agreement can be claimed only for the recoverable cases
after actual comparison. For every other study, current product results are
checked against the approved scientific rules and available official evidence
with the missing historical final baseline named explicitly. The historical
55/239/127 N002 values count GSEs with an eligible member and are neither
this denominator nor an accuracy measure.
All 31 recoverable-context GSEs have now been exercised: the 1,006 retained
historical GSM/SRX relationships were observed, with 832 current final
judgments agreeing field by field and 174 differing. Every difference includes
the specific disposition; four shared ONT member judgments in GSE219146 and
GSE219213 also differ in `target`. Eleven recoverable-context GSEs agree on
all recorded decision fields without a currently recorded identity-source
gap; five with otherwise matching fields retain official-source gaps. The
other 15 GSEs contain recorded decision differences. These counts do not
assert agreement for the other 969 GSEs without a complete historical final
member baseline.

The first installed queue covers the 348 historical short hints and uses
release identity `4f165d8c9f83b12fab301679b8e17ce388bbdc5f61bd91ce5a8847df7c001f99`.
The second covers the remaining 652 roster GSEs using the later repaired
candidate, release identity `a408f4b51ef2765ac12100697e3f7d672fbe323f4baff84fcb6dca55ee7becba`.
These two artifacts differ in lifecycle packaging and in the classification
of ambiguous ENA file facts as review rather than technical failure.
The affected GSE147792 and GSE164036 were rerun on the repaired installed
artifact and stopped with `ENA_FILE_FACTS_AMBIGUOUS`, with no file transfer
or frozen file set. GSE125834 likewise has eight approved SRR; its earlier
candidate labeled the ENA paired-file ambiguity a technical `FAILURE`, while
the repaired installed entry returned `STOPPED_FOR_REVIEW` with no frozen
file list. Later affected cases are tracked in
`focused_rechecks.tsv`.
GSE180879 had the same old-candidate failure. The repaired installed entry
returned `STOPPED_FOR_REVIEW / ENA_FILE_FACTS_AMBIGUOUS`; both invocations
approved the same 75-SRR population with SHA-256
`2e95aa2a7ad3a4388081772e431bdbbd4434e83bc8a0aa377544d5ef9effd642`
and reported no temporary identity-source failures. No final file list was
frozen.
GSE208837 also changed from old-candidate `FAILURE` to repaired-candidate
`STOPPED_FOR_REVIEW / ENA_FILE_FACTS_AMBIGUOUS`. Both calls approved the same
40-SRR set, SHA-256
`55a969a741247cd1e068bbd396d23a40e9b6e9310c3c7e191ac926fe71d85f39`;
temporary identity-source failures decreased from four to two but remain
unresolved. No final file list was frozen.
GSE239310 changed from old-candidate `FAILURE` to repaired-candidate
`STOPPED_FOR_REVIEW / ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED`. Both calls
approved the same 64-SRR set, SHA-256
`e43b1aca49e8e031d4397c80070554654c35d19f84ac0db3d0a5a6943ba272e3`;
the repaired call also recorded two temporary identity-source failures. No
final file list was frozen.

`cohort_execution.tsv` and `cohort_execution_remaining.tsv` are the two
resumable entry logs; `focused_rechecks.tsv`, `focused_large_rechecks.tsv`,
and `focused_huge_rechecks.tsv` supersede an earlier row only for the named
GSE and retain both source identities. Running
`compile_cohort_evidence.py` projects the current execution logs and
checksummed raw product archives into the 1,000-row
`dataset_results.tsv`, `member_results.tsv`,
`file_references.tsv`, `historical_member_comparison.tsv`, and separate
science/file/comparison counts in `cohort_summary.json`. Both queues are
closed with zero unexecuted GSEs. Every listed file reference is
metadata-only; its access method is derived from the declared URL scheme.
No cohort FASTQ content was requested or transferred.
For example, GSE279284's retained preflight command sets
`--skip_fastq_download`, and its trace contains only run-info, FTP metadata,
samplesheet, and mapping-config tasks for 109 approved SRR, with no downloader
task. The controlled fetchngs workflow guards its download modules behind
the inverse of that flag.
The projection rejects any read-file payload in a cohort archive and verifies
that each cited member-evidence source exists in that exact archive.
For successful identity resolutions, it also checks that the product froze
normal `ALL` selection across every final eligible GSM before comparing or
listing files; selected and approved counts and the approved-set hash remain
visible per GSE.
`member_results.tsv` uses the product's `SCIENTIFIC_ASSESSMENT` records from
`identity_evidence.tsv` for each linked GSM/SRX member, then reconciles them
with `accession_manifest.tsv`. GEO-only `sample_metadata.tsv` judgments are
marked preliminary where no final experiment assessment exists; they never
serve as the historical final-member comparison. Recoverable comparisons check
both directions of the GSM/SRX member set and record any newly observed
experiment or preliminary-only member separately from matching decision fields.
The member rows retain linked and approved SRR identities even when no final
file list can be frozen; the compiler checks their distinct approved count
against the product's frozen approved population.
Each final member row lists its cited official-source paths inside the
checksummed raw product archive; each recoverable historical row points to its
line in the review ZIP's `review_contexts.jsonl`.
The dataset result separately
counts final experiment members and preliminary-only rows. Its
`scientific_recognition_state` describes observed read technology, while
`in_scope_recognition_state` describes final three-axis target membership or
unresolved scope. Temporary official-source failure, missing identities, or
source asymmetry make an otherwise negative scope finding unresolved; the
separate `identity_source_completeness_state` and source counts record these
gaps even when other target members were positively observed.
The dataset table also exposes final assessed short, long, and conflicting
read-class member counts and an observed short/long mix flag, so a GSE with
both branches is not reduced to one technology label.
Eligible, excluded, and review-required member counts remain separate from
the dataset's science, file-discovery, and historical-comparison states.
When metadata preflight lists files despite an identity-source gap, the
references remain listed but the file-discovery state explicitly retains the
gap; it does not assert a complete GSE-wide file set.
The dataset table also counts target SRX members with no approved run and
target-linked SRR relationships that were not approved. A passing preflight
can freeze references for the approved subset while other scientifically
in-scope members remain withheld; that case is labeled
`REFERENCES_DECLARED_FOR_APPROVED_SUBSET`. For GSE314677, the installed product
observed 24 target short-read SRX, but eight GSMs require review because their
SRXs have conflicting GSM parentage in the official records. Normal All selection
approved 16 GSMs and 32 SRRs, with 64 paired file references; the 16 linked
SRR relationships of the eight review-required members were withheld. The
scientific SRX judgments and the narrower file set are both retained. This
Stage 1 GSE has no recoverable historical final member baseline.
A successful selected scope with no approved SRR is labeled
`NO_APPROVED_RUNS_VALID_EMPTY_APPROVED_SET` at this pretransfer boundary,
without claiming a published FASTQ result or that every member is scientifically
excluded. If the same invocation also has an identity-source gap, it is labeled
`NO_APPROVED_RUNS_WITH_IDENTITY_SOURCE_GAP` instead of a fully established
empty result.

The focused GSE90720 exercise tests a nontrivial recoverable final baseline:
22 current GSM records map to 41 historical GSM/experiment member judgments,
including 19 GSMs with two experiments each. All 41 experiment relationships
were observed and all recorded decision fields agreed. The installed product
identified seven eligible GSMs and declared 14 paired FASTQ references at a
`PASS` preflight, then received `Q` before download authorization. This is
one observed historical comparison case, not a 1,000-study agreement claim.
The early focused call recorded three temporary identity-source failures.
Both the later main-queue call and the repaired-candidate focused recheck
recorded zero, while preserving the same seven-SRR approved-set hash and a
passing 14-reference preflight. Nineteen missing identity relationships and
38 source asymmetries remain in the latest call, so the comparison still
retains a source-gap flag despite the matching observed decision fields.

GSE147897 has 20 recoverable historical experiment judgments. Eighteen
observed current judgments agree field by field; two PacBio experiments
(`GSM4448422/SRX8042049` and `GSM4448423/SRX8042050`) differ only in the
disposition field: historical `evidence_insufficient` versus current
`long_read_outside_scope`. Both retain unknown observation, PacBio technology,
and `target=FALSE`. The approved scientific contract treats an explicit
non-target technology as an exclusion even when another axis is unknown, so
the current disposition is consistent with that rule; this does not erase
the historical difference. A focused installed-candidate recheck preserved
all 20 member relationships, the ten target members, the exact ten-SRR
approved-set SHA-256
`eec85c5247ec68136894934841bbfe5b0a9c29464496038295fea4c1b7fa21f8`,
and all 18 declared URL, size, MD5, and mate facts. It quit before download.
Temporary official identity-source failures and source asymmetries increased
from four to sixteen; the current result remains source-limited and both
archive identities are retained.

GSE162340 and GSE162356 have 29 and 22 recoverable final experiment
judgments. The current product preserves the same member relationships and
target results; 20 and 17 members, respectively, differ in disposition only:
historical `evidence_insufficient` versus current
`rna_modification_chemical`. Their official current task evidence identifies
an explicitly modified-RNA measurement, which the approved contract excludes
even when another axis is unknown. A focused installed-candidate recheck of
GSE162340 retained all 29 member relationships, the decision differences,
zero approved runs, and two temporary identity-source failures with two source
asymmetries; the source gap remains. GSE162356 has no recorded source failure.
Both differences remain visible in `historical_member_comparison.tsv`.

GSE195631 adds a recoverable 77-experiment comparison: 60 observed judgments
agree and 17 differ only in disposition. Thirteen are current
`bulk_non_rna_task` and four are `circrna_enriched`, where the historical
disposition was `evidence_insufficient`; no target value differs. Explicit
non-RNA or circRNA-enriched measurement remains outside the approved target
even when another axis is unknown. A focused installed-candidate recheck
preserved the 77 relationships and decision differences, with zero approved
runs. Temporary official-source failures and source asymmetries fell from four
to two but remain unresolved; the two archive identities are retained.

GSE207643 has 38 recoverable final experiment judgments: 28 observed fields
agree and ten differ only in disposition (`evidence_insufficient` historically,
`protein_rna_crosslink_capture` currently). The source-supported protein/RNA
capture task is outside the approved conventional transcriptome target; all
target values remain unchanged. A focused installed-candidate recheck retained
the exact 28-SRR approved-set SHA-256
`a892f9008acf29b67b52304a683fad4af0ff22c70d3fe0427621a2790bcea3ac`
and the same 48 declared URL, size, MD5, and mate facts. It still quit before
download. Temporary official identity-source failures and source asymmetries
increased from two to six, so its file references remain source-limited; both
archive identities and the historical disposition differences are retained.
GSE237261 has 36 recoverable final experiment judgments: 24 agree and 12
differ only in disposition (`evidence_insufficient` historically,
`bulk_non_rna_task` currently). Target values remain unchanged and this
invocation records no temporary identity-source failure. The explicit
non-RNA task evidence supports the current exclusion under the approved
scientific contract.
GSE239310 has 126 recoverable judgments (118 agree, eight current
`protein_rna_crosslink_capture` dispositions versus historical
`evidence_insufficient`), and GSE240521 has two recoverable judgments (both
with that same disposition difference). All target values remain unchanged.
The original GSE239310 call recorded no temporary identity-source failure,
but its repaired focused call recorded two; GSE240521 recorded none. The
explicit protein/RNA capture task supports the current non-target disposition.
GSE246224 has eight recoverable judgments, six with historical
`evidence_insufficient` versus current `targeted_rna` disposition; GSE249094
has two, one with historical `evidence_insufficient` versus current
`rna_immunoprecipitation`. All target values remain unchanged and neither
invocation recorded a temporary identity-source failure. The task categories
already agree with the historical records; the differences are the specific
non-target dispositions.
GSE272182 adds six recoverable judgments. Every historical record has
`evidence_insufficient` where the current installed entry records
`rna_immunoprecipitation`; observation, task category, short-read technology,
and `target=FALSE` agree. The retained GEO, SRA, and ENA evidence supports the
specific RNA immunoprecipitation task exclusion. No temporary identity-source
failure is recorded for this comparison.
GSE301429 adds two more final judgments with the same specific disposition
change from `evidence_insufficient` to `rna_immunoprecipitation`. Both retain
the historical non-target category and `target=FALSE`; the current official
sources support the specific exclusion and no identity-source gap was recorded.
GSE292272 adds 82 recoverable judgments: 15 agree field by field and 67
retain `target=FALSE` but change the historical `evidence_insufficient`
disposition to `nascent_rna`. Those 67 already have the historical
`nascent_rna` task category. The current retained GEO, SRA, and ENA sources
support that specific non-target task; no temporary identity-source failure
was recorded. The disposition difference remains explicit.
GSE282841 supplies 160 recoverable final member judgments. The current
installed entry observed all 160 GSM/SRX relationships and all decision fields
agree, including 40 target short-read SRX. Its preflight declared file
references for the approved scope but recorded two temporary official-source
failures, so the comparison remains explicitly qualified by a source gap.
GSE309246 supplies 12 more recoverable judgments, all observed and agreeing
field by field. The first installed entry declared 24 paired file references
for those 12 target members but recorded two temporary source failures and
two source asymmetries. A repaired-candidate focused invocation again declared
the same 24 paired references and recorded zero temporary failures, missing
identities, or source asymmetries. Its comparison can therefore state agreement
for the recoverable member set without that earlier source-gap flag.

GSE219146 and GSE219213 share two recoverable members,
`GSM6774547/SRX18443822` and `GSM6774548/SRX18443823`, with a material
target-scope difference across four GSE/member relationships. The joint
survey permits long-read targets, so its `ONT`, `read_class=long`,
`target=TRUE`, and `target_bulk_rnaseq` values are compatible with that
survey's scope. Current GEO, SRA, and ENA instrument facts identify
GridION/ONT, and the installed product consistently records
`long_read_outside_scope`, `target=FALSE`, `UNSELECTED`, and `EXCLUDED`.
Neither study's declared final file references include those SRX. The
four target differences are the expected mapping from the joint-survey
scope to GEO-002's approved short-read scope, not evidence of an internal
historical contradiction or a product scientific defect. The four original
comparison rows, both GSEs, and both shared GSM/SRX identities are unchanged.

GSE329224 and GSE329332 initially failed inside fetchngs because current
approved SRR IDs had no ENA run-file rows. On the repaired installed candidate
they stopped before fetchngs with
`ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED`; neither run froze a file list.
GSE329224 also had an independent NCBI SRA HTTP 429 during each live
invocation, affecting a different GSM/SRX relationship each time. The two
15-SRR approved sets are therefore materially different despite equal counts:
the first includes `GSM9699628/SRX33118217/SRR38282150`, while the second
includes `GSM9699631/SRX33118220/SRR38282147`. Both source records and
archive identities remain separate; this is unresolved live-source variation,
not a product-level exact-set agreement.
GSE333689 and GSE338690 are later Stage 1 main-queue cases where the older
candidate's fetchngs run-info step returned no match for an approved SRR and
reported a technical preflight `FAILURE`. Focused invocations of the repaired
installed candidate stopped before fetchngs with
`ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED`, preserving the official file-fact
gap and freezing no final file list. GSE338690 retained the exact 18-SRR
approved-set SHA-256
`9b812c59ea5cb6d479d90ff09c927674098b5474fa05c3522dc326253188aeb6`;
its 36 source asymmetries also persisted. GSE333689's approved set changed
from 46 to 45 SRR under live source variation: the older call alone approved
`SRR38886144` and `SRR38886145`, while the recheck alone approved
`SRR38886185`. Temporary source failures rose from two to four, and 47 source
asymmetries persisted. The distinct approved-set and archive identities are
retained; equal scientific or file-population results are not inferred.
Six further Stage 1 old-candidate fetchngs run-info failures were checked
through the same repaired installed entry: GSE342320, GSE342458, GSE342699,
GSE343509, GSE343510, and GSE346671. Each now stops before fetchngs with
`ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED` and no frozen final file list. The
last five retain their exact original approved-SRR sets of 26, 9, 30, 48, and
24 runs, respectively; their recorded source asymmetries persist. GSE342320
changes from ten to nine approved SRR because only the older invocation
approved `SRR40003607`; its recheck also records two temporary official-source
failures and ten source asymmetries. The two observations and exact archive
identities remain separate for every GSE, and this source variation is not
treated as file-set agreement.

GSE305426 exposed a scientific implementation error: the old candidate read
an SRA protocol's removal of genomic-DNA contamination before stranded mRNA
library preparation as a genomic-DNA assay and excluded all 36 SRX members.
The repaired installed candidate's final experiment assessments identify all
36 as eligible short-read transcriptome members. Its latest focused run has
36 approved SRR but no observed ENA run-file facts, so it stops for source
review with zero frozen file references. GSE337069 and GSE341393 likewise
retain four and three eligible/approved SRR, respectively, and stop on the
same ENA file-fact gap. These are scientific-recognition and source-availability
facts, not completed file downloads or historical final-member agreement.

GSE108140 exposed a second scientific implementation error. A deposited SRA
protocol concatenates an Illumina sequencing statement and an Iso-Seq method;
the former had been matched to the whole paragraph, making 14 Illumina SRX
appear to have contradictory PacBio read evidence. The repaired technology
rule attributes a read statement to its named instrument. The installed
candidate with release identity
`6152ab11e0f46134360a83ec6bc78bb3ef754d0e80f950f3be77010b81a8fa33`
identified 14 eligible Illumina GSM/SRX and two excluded PacBio experiments,
with no temporary identity-source failures. It completed a metadata-only
preflight for 52 direct FASTQ references and quit before transfer. The Stage 2
package has only this GSE's aggregate eligible signal, which agrees; no final
historical member table is recoverable for a member-by-member claim.
The three other observed old-candidate technology-conflict studies were
rechecked through the repaired installed entry. GSE127890 retained 22
experiment-level technology conflicts, GSE280788 retained nine, and
GSE219205 retained ten conflicts alongside ten ONT judgments. None gained a
target member in these focused invocations. Their retained source statements
therefore remain review or exclusion evidence rather than being silently
reclassified by the GSE108140 protocol-statement repair.

GSE275471 has 857 GEO roster GSMs. Its first installed-entry invocation
reached a successful GEO roster, then hit the validation runner's 30-minute
limit during official identity supplementation. The killed invocation and
checksummed stopped candidate are retained with `ENTRY_TIMEOUT`; it establishes
neither a final SRX judgment nor an absence of downloadable files. A focused
installed-entry invocation with a two-hour limit subsequently completed
identity resolution for all 857 GSM, 857 SRX, and 2,531 linked SRR. Every GSM
remains review-required and no GSM was selectable; 36 temporary official-source
failures and 36 source asymmetries were recorded, including requests spanning
the observed development-environment DNS interruptions. The current result is
unresolved scientific scope and no frozen file list, not a valid empty result
or proof that no eligible member exists. A further installed recheck with the
repaired candidate during a reachable GEO interval again observed all 857 GSM,
857 SRX, and 2,531 linked SRR, with all 857 GSM review-required and no
approved run or frozen file list. Temporary official-source failures and
source asymmetries fell from 36 to 18 but remain unresolved. All three
invocations retain distinct candidate/archive identities; the latest result
still has a material official-source limit.
GSE300414 first reached a successful GEO roster but timed out at the
validation runner's 30-minute bound during identity supplementation. Its
focused installed-entry rerun with a two-hour bound completed identity
resolution for 293 GSM, 293 SRX, and 1,172 linked SRR. All 293 GSM remained
review-required, with no selectable eligible GSM or frozen file list. The
recheck recorded 38 temporary official-source failures and 38 source
asymmetries, so it is a source-limited review outcome, not a scientific
exclusion or proof of absent FASTQ. The old timeout and new result remain
separately identified. A further repaired-candidate invocation during a
reachable GEO interval again observed 293 GSM, 293 SRX, and 1,172 linked SRR,
with every GSM review-required and no approved run or frozen file list. Its
temporary source failures and asymmetries fell from 38 to 12 but remain a
material source limit. All three observations have separate archive identities.
GSE319130 first reached a successful 804-GSM GEO roster but timed out at the
same 30-minute runner bound during official identity supplementation. A
separate installed-entry recheck using release identity
`5790ed75148618935440d08d5818bbad6dd6611a94f30fa24ff1ada8e3a0def2`
completed 804 final target GSM/SRX assessments, selected all 804 eligible GSMs,
and froze 804 approved SRRs. Its metadata-only preflight passed with 1,608
paired FASTQ references and stopped at the authorization prompt with
`download_authorized=FALSE`; no read file was transferred. Fourteen temporary
official identity-source failures and fourteen source asymmetries remain, so
the declared references are identified as source-limited rather than a
complete GSE-wide file-set claim. The recheck's retained raw archive has
SHA-256 `dad95ad0491e4331164f9a07f0a8e91881caf54231c6af2fdd30668c7abefe4f`.
This Stage 1 GSE has no recoverable final historical member baseline.
GSE325526's first installed-entry invocation reached a successful GEO roster
of 2,227 GSMs but timed out at the validation runner's 30-minute bound during
official identity supplementation. A separate long installed-entry recheck
using release identity
`5790ed75148618935440d08d5818bbad6dd6611a94f30fa24ff1ada8e3a0def2`
completed final target assessments for all 2,227 GSM/SRX members and froze
2,227 approved SRRs. Its metadata-only preflight passed and declared 4,368
file references (86 single-end and 2,141 paired runs), with URL, size, MD5,
and mate facts in `file_references.tsv`. It quit at the authorization prompt;
`download_authorized=FALSE` and no read content was transferred. Sixteen
temporary official identity-source failures and sixteen source asymmetries
remain, so these declared references are labeled source-limited rather than
a complete GSE-wide file-set claim. The checksummed raw archive for this
recheck has SHA-256
`d1558eda2516a50426732083f38aa33e32b98e15e3b8a08fbbe9dae2398b1313`.
The initial timeout and completed recheck keep separate archive identities;
this Stage 1 GSE has no recoverable final historical member baseline.
GSE328870 is another Stage 1 GSE without a recoverable final member baseline.
Both its main-queue invocation and a separate installed-candidate recheck
retrieved the same 1,861-byte official GEO SOFT response (SHA-256
`b6952271ec3f139ab6b3d4ecb5bec2b621b391c79f21f2172e9b273e1bd427b7`).
It declared no Series GSM members, and GEOquery reported a parser failure
(`NA/NaN argument`) for that retained source. The product correctly stopped
with `COMPLETE_ROSTER_EMPTY;GEO_ROSTER_SOURCE_ASYMMETRY`; neither a scientific
empty result nor a file list can be established from this source. Both
checksummed stopped candidates remain separate in the execution logs.
GSE331197's installed entry completed official experiment/run association for
all 300 GEO GSMs before its runner limit. The final product assessed 300 SRX
outside scope, selected no GSM, and approved no SRR; no file list was frozen.
Fourteen temporary official-source failures and fourteen source asymmetries
remain, so the otherwise negative scope finding keeps its source-completeness
qualification in the dataset table. This Stage 1 GSE has no recoverable final
historical member baseline.
GSE281431's earlier installed candidate approved 15 SRR but failed the
fetchngs metadata preflight when `SRR31291432` returned no run-info match.
Its retained ENA experiment response for `SRX26670391` has only a header,
while the linked SRA record supports that SRR identity. The repaired installed
candidate again approved 15 SRR and stopped before fetchngs with
`ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED`. GSE272729 similarly stopped with
that source-gap reason for 12 approved SRR; GSE287297 stopped with
`ENA_FILE_FACTS_AMBIGUOUS` for 70 approved SRR. No final file list was frozen
for any of the three focused rechecks. Their earlier technical failures and
the repaired source-limited observations remain separate in the execution
logs and raw archives.
GSE292673 exposed a separate controlled fetchngs projection error. ENA's
approved `SRR32816650` row declares an ordinary paired FASTQ pair with sizes
and MD5 values, but its deposited title contains embedded quote characters.
The vendored samplesheet writer quoted values without escaping those quotes;
the resulting CSV shifted file-fact columns and the product refused to freeze
the set with `ambiguous file facts`. The projection now escapes CSV quotes in
both samplesheet and mapping outputs. A local Nextflow invocation with an
embedded-quote/comma title produced one correctly parsed row. The repaired
installed candidate (`release_identity=5790ed75148618935440d08d5818bbad6dd6611a94f30fa24ff1ada8e3a0def2`)
then reran this actual GSE. Its exact 37-SRR approved set retained SHA-256
`9c4b4f77a94a0f905814f735f5b24dcc1307143bdac0656d5705a758a2a3b8df`;
metadata preflight passed and froze 74 paired R1/R2 file references, with no
temporary identity-source failure and no download authorization. Both the
old failure and repaired observation remain in their own execution logs and
archive identities.
GSE292397's old-candidate `GateError` occurred after approving nine SRR whose
ENA rows declare no direct FASTQ file facts. The repaired installed entry
preserved the exact approved-set SHA-256
`05b4d82a1fd980b824c5608c9b27cee9ed56fae156138a0a6177eda2a118e9ce`
and stopped with `ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED`, without freezing
files. GSE295365's old fetchngs run-info failure was instead caused by the
observed DNS interruption. Its repaired focused invocation preserved the exact
ten-SRR approved set SHA-256
`53889f28d76cae99cfe0c396598ace65608c623564fd3bdf68ee6cbc12c98a81`,
passed metadata preflight, declared 20 paired file references, and quit before
transfer. GSE298398's old invocation approved 75 SRR with four temporary
identity-source failures; the repaired invocation observed 79 approved SRR
with no temporary failures and stopped for missing ENA approved-run file facts.
The two approved-set hashes differ (`a54860c9be742b796816a7c0cfa2cb6e139ab4f47f88fb0eafca76cc8ad0b4f2`
and `ec2d6104efe865b666ba46e6bb29b4a9babf8098c3f05b52c25755553ec6ab0e`).
This is a live-source set difference, not an exact-set replay agreement.
GSE305926 and GSE308371 were later old-candidate preflight failures with
48 and six approved SRR, respectively. The repaired installed entry retained
each prior exact approved-set SHA-256
(`529e2ff4c458fd526417b3b986bc5c83c5ddcbe9637f16bd116372ce8717b9f4`
and `441fd6d7c75f9509b6f343627d2c1c6437926ef5292d239c368e10ce6ca4e82b`)
and stopped both with `ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED`, without a
frozen file set. The GSE305926 recheck also recorded eight temporary
identity-source failures that were absent in its earlier call, so its
source-completeness limit remains separately visible.
GSE307458's old fetchngs run-info step failed on an approved SRR with no ENA
run row after a 149-SRR identity result. The repaired installed entry stopped
before fetchngs with `ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED` and zero frozen
files. The old and new approved sets differ: 149 SRR with SHA-256
`17566394301ac929eff7af4e6b68167d3e6b38701bb9c0b8ea8afd031a8272b8`
versus 146 SRR with SHA-256
`31cfea97c0f17febff9568ea40db5fc9c1bd10aff84f97d68656f51b723f98ad`.
Four old approved SRR (`SRR40578573`, `SRR40578596`, `SRR40578597`,
`SRR40578598`) were not in the new set, while `SRR35321833` was newly
approved. Temporary identity-source failures fell from 25 to 12 but remain,
with six missing identities in the new call. The separate archives preserve
the live-source difference; neither set is silently treated as a complete
current GSE-wide file list.
Ten further old-candidate metadata preflight `FAILURE` cases were rerun through
the repaired installed entry: GSE308030, GSE308066, GSE324139, GSE330759,
GSE331378, GSE335060, GSE336416, GSE337019, GSE346389, and GSE346902.
Each now stops for review with
`ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED`, without a frozen file set. Nine
retain the exact prior approved-SRR set hash. GSE346389 does not: its old
27-SRR set had five runs absent from the first repaired 23-SRR set, and that
set had one run absent from the old. The old-only runs are `SRR40560777`,
`SRR40560778`, `SRR40560780`, `SRR40560782`, and `SRR40560783`; the new-only
run is `SRR40560798`. A further repaired-candidate call again approved 27
SRR, but replaced the original `SRR40560795` with `SRR40560798`. Temporary
source failures were two, ten, and two; missing identities were one, five,
and one across the three calls, with 28 source asymmetries each time. Their
approved-set SHA-256 values in time order are
`1a00867682ec7956563bd59d31918857a8b707709fc81c8c5cfebcfa00190d8a`
`27a681e2774d35c1dcf6ad0f6f4f5548f59916f1a4ee762ae56ce223da922847`,
and `eccb852233022de8265b188322b54cc61140d457ea60714281ead73464b8e8a8`.
The separate archives preserve this live-source variability; none is an
exact-set replay or a complete GSE-wide file list.

Two source-limited boundary studies illustrate why a zero approved-run set
must not be called a scientific exclusion. GSE256047 has 83 GEO preliminary
eligible GSMs but no observed SRX; its final short-read/target scope remains
unresolved. GSE212247 has 18 final target short-read SRX assessments but no
observed approved SRR. Both installed calls froze an empty approved-run set
and stopped before transfer, with their missing official relationships and
zero file references explicit in the dataset and member tables.
GSE305227 is another large source-limited empty approved set: the repaired
installed entry confirmed 149 final target GSM/SRX, observed no linked SRR,
and recorded two temporary official-source failures. It produced no file
references or download authorization. Its absent run links and remaining
source gap are reported separately from scientific target recognition.

## Installed candidate observation: GSE186775

The actual installed command under task-owned Home ran the production R
entry, GEO discovery, Python identity resolution, normal `All` eligible-GSM
selection, and metadata-only Nextflow preflight. At the `Proceed [P] / Quit
[Q]` boundary, the product-generated candidate was copied for validation;
then `Q` returned exit 0 and the ordinary preauthorization directory was
removed. No FASTQ body, range request, or format probe was made. This is
**pretransfer metadata resolution**, not file delivery or integrity checking.

| Fact | Observed value |
| --- | --- |
| Source baseline | Stage C `e9d85357d5853f9b50b18d9c3c3a48db81d3ed6a`; Stage D uncommitted source at this observation |
| Built archive | `SOP-GEO-002-v1.5.0.tar.gz`, SHA-256 `4e02f992989d36c16ade9e84877b0eed581d3080fc9bccd537f6f3abbffc2b7a` |
| Installed release identity | `4f165d8c9f83b12fab301679b8e17ce388bbdc5f61bd91ce5a8847df7c001f99` |
| Source timing | live official GEO retrieval 2026-09-25 05:06:29 UTC; identity 05:06:30 UTC; file expectation frozen 05:08:28 UTC |
| GEO roster | 34 GSM; GEO Series, GEOquery and final rosters equal |
| Science and historical comparison | 34 current eligible GSM and 34 distinct SRX; exact SRX set equals the accepted Stage 2 GEO-002 case index for this GSE, whose review summary has 34 `target_bulk_rnaseq` members |
| Identity/file resolution | 34 GSM → 34 SRX → 34 SRR; 68 R1/R2 direct FTP references; 68 sizes and MD5 values declared; expected bytes 180,075,978,729 |
| Preflight | `PASS`, approved 34 SRR, expected 68 FASTQ objects, download authorization `FALSE` |
| Last stage | preauthorization prompt; user response `Q`; temporary invocation cleaned |
| Actual transfer/delivery | 0 read files transferred or delivered; no handoff/BRS claim |

The compact [product records](evidence/gse186775_pretransfer/) include all
34 member identities and all 68 URL, mate, size, and checksum declarations.
Raw official responses and full logs are retained outside Git at
`../GEO002_StageD_Raw/gse186775/pretransfer_candidate.tar.gz` relative to the
repository root, SHA-256
`355f11c5586ffb22bd63e715570fe5aa0e210d4eb28a550eeb2aa08be6d44d46`.
They are task-owned validation evidence, not an existing user result.

A first attempt from the network-restricted development sandbox stopped at GEO
discovery with `GEO_ROSTER_TEMPORARY_UNAVAILABLE` because
`ftp.ncbi.nlm.nih.gov` could not be resolved. It did not establish a scientific
exclusion or a product defect. The subsequent observation above used the same
installed candidate with official metadata network access; the initial failed
candidate remains in the task-owned output for diagnosis.

## Stage D validation outcome and limits

The independent [installed integration evidence](integrated_installed_evidence.md)
records a fresh install, exact published Formal v1.2.0 upgrade, maintain,
Home enforcement, one bounded real-file delivery with integrity and moved
relative-link checks, and ownership-safe uninstall. The separately authorized
real-file case is outside the no-download cohort exercise.

The final `cohort_summary.json` and its row-level tables account for all
1,000 distinct locked GSEs: 348 historical short-index hints and the other
652 roster members were each run through an installed v1.5.0 product entry.
All 1,000 selected observations have checksummed raw product archives and no
compiler capture error. The projected 30,330 member rows include 26,939 final
SRX assessments and 3,391 clearly marked preliminary-only rows. Current
official evidence shows a short-read member in 765 GSEs, no observed short
member in 163, unresolved short membership in 71, and one GEO roster source
stop with no member record. These are observation states, not a claim that
every source-limited negative case is scientifically excluded.

The product declared 18,829 URL, size, MD5, and mate file references in
metadata-only preflight. Of the 1,000 GSEs, 247 have a `FINAL_REFERENCES_DECLARED`
state with no recorded identity-source gap; 51 retain a source-gap qualifier,
and one declares references for only the approved subset while other target
members are withheld. Another 106 preflights stopped for review, 18 approved
empty sets retain an identity-source gap, 576 stopped at identity or selection,
and GSE328870 stopped at GEO discovery. These states are mutually exclusive
at the dataset level. A declared reference is neither a transferred file nor
a verified file body: this 1,000-GSE exercise authorized zero read transfers.

For the 31 recoverable historical final-context GSEs, 832 of 1,006 retained
member decision fields agree and 174 differ; the exact member relationships
were observed and all differences remain in `historical_member_comparison.tsv`.
Eleven datasets have matching recorded decisions without a current source-gap
flag, five have matching observed decisions but retain source gaps, and 15
have recorded differences. The other 969 GSEs lack a complete historical
final member baseline. Their current results were evaluated against approved
scientific rules and applicable official evidence; the older short-index and
aggregate values were never substituted for a final member oracle. **There is
no claim of member-by-member agreement with all historical final decisions.**

Official-source limitations remain explicit: 129 selected observations have
temporary identity-source failures, 100 have missing identity relationships
or source asymmetry without a recorded temporary failure, and GSE328870 lacks
a usable GEO member roster. Thus 229 datasets have a recorded identity-source
gap, and one has no identity record. The listed source-limited file references
are not claimed as complete GSE-wide inventories. Prior main-queue timeouts,
old-candidate metadata failures, live-source membership changes, and their
focused latest-candidate reruns keep separate archive and release identities.
The product-source bundle submitted for the original cohort review at
`3d44647d0d2cad03771208288e8cd653f19f7b4b` is SHA-256
`3cd10e5527e7bc929e86a5f41e5a7057dc60215b96f73b05b3a63c1bae6cce73`
with installed release identity
`5790ed75148618935440d08d5818bbad6dd6611a94f30fa24ff1ada8e3a0def2`;
earlier observations remain bound to their own exact identities. The R1–R3
review repair produces archive SHA-256
`0e6a5006f7a19d2773849764bca4f30066706d4f28472754a7cb9d93537d0c24`
and installed release identity
`3890d6d0ee07a9c19fc101850bc03e97a1f51c084215be4a574e9404c6dfa7f9`.
Its [installed lifecycle observations and retained raw delivery records](integrated_installed_evidence.md)
are separate from the inherited cohort and real-transfer evidence. No
scientific/file-discovery payload or original comparison table changed, and
the 1,000-GSE cohort was not rerun. Candidate
acceptance, v1.5.0 platform qualification, and any Formal designation remain
decisions of their designated authorities.
