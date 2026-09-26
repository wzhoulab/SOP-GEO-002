# Installed v1.5.0 candidate integration evidence

This is development validation under [issue #14](https://github.com/wzhoulab/SOP-GEO-002/issues/14),
not Candidate acceptance, Formal publication, new platform support, or BRS
consumption. All homes and output roots below were task-owned. The user's
installed Formal v1.2.0, historical accepted deliveries, and retry histories
were not changed.

## Exact observed objects

| Object | Identity |
| --- | --- |
| Starting Stage C source | `e9d85357d5853f9b50b18d9c3c3a48db81d3ed6a` |
| Published Formal v1.2.0 asset used for upgrade test | `SOP-GEO-002-v1.2.0.tar.gz`, SHA-256 `6fdfb5a1ff0ebdae3596ee9631f48b111da7e1060317380a2d5aaa7b42f93046`; published sidecar checked |
| Installed exact Formal v1.2.0 identity before upgrade | `d0419410368d04cc6335ff447a8eb0e1b3fd5c95b97ebd3cc141e2a302b67311` |
| Integrated Stage D candidate archive | `SOP-GEO-002-v1.5.0.tar.gz`, SHA-256 `59c195d2fd73cb11aa9c296cbabbbc5648babc40dbffdbb2d2dad0932356728e` |
| Installed Stage D release identity | `511fa9b6de7ff409ad8e26763cffe1bb788894743eb521f50f7d35c344359c24` |

The candidate archive was built from the Stage D working tree after the
scientific preflight, lifecycle, Doctor, and maintenance fixes, and before a
later CHANGELOG wording adjustment. Its exact archive and installed release
identities bind the observations below; they are not relabeled as a later
source build.

A later controlled fetchngs CSV-escaping repair was built as archive SHA-256
`3cd10e5527e7bc929e86a5f41e5a7057dc60215b96f73b05b3a63c1bae6cce73`
and installed in a separate task-owned Home with release identity
`5790ed75148618935440d08d5818bbad6dd6611a94f30fa24ff1ada8e3a0def2`.
Its focused GSE292673 installed-entry run preserved the prior 37-SRR approved
set SHA-256 `9c4b4f77a94a0f905814f735f5b24dcc1307143bdac0656d5705a758a2a3b8df`,
completed metadata preflight for 74 direct paired references, and quit before
download. The earlier real-file delivery remains bound to its original
candidate archive; this later metadata-only test does not relabel that transfer.
Rebuilding the source submitted as `3d44647d0d2cad03771208288e8cd653f19f7b4b`
on 2026-09-25 produced an archive
byte-for-byte identical to this later candidate (`cmp` and SHA-256 both
matched). Stage D validation scripts, tables, and notes are outside that
product bundle and remain separately identified below.

## Lifecycle and installed command

The candidate installed from its extracted bundle into a new isolated Home;
`--version` reported 1.5.0 and the release identity above. Installed
`--help` described the Home, lifecycle, result, and maintenance paths.
`--version` from outside Home rejected the invocation with exit 2. The
ordinary R entry was exercised by the real-file run below.

The exact published v1.2.0 archive (checked against its release sidecar and
the accepted Formal archive SHA-256) was separately installed in a new Home.
Invoking the extracted v1.5.0 bundle's `--upgrade --from` from that Home
returned `UPGRADED`. The installed v1.5.0 identity matched the candidate,
the old managed `uninstall.sh` and v1.2.0 release directory were gone, the
transaction directory was empty, and a task-owned `Lab_Project/keep.txt`
sentinel was unchanged. This verifies the actual published v1.2.0 upgrade
path, not just a rebuild of Stage C source.
The upgraded exact-Formal test installation then uninstalled with one
confirmation: the launcher and product root were absent while that user-data
sentinel remained.

After the lifecycle ownership repair, a rebuilt candidate archive (SHA-256
`3bd9bff313bce4a45fc9aff99c90d4a975c26de57f5a55223d5c0492baf6633e`,
installed release identity
`eed3572a3b5960d357f5bdf6468e5ef38bd14329a0aabc87e5e3076c3cb80f01`)
repeated this exact published Formal install → extracted-candidate upgrade →
one-confirmation uninstall path in a fresh isolated Home. Each command
returned success and the `Lab_Project/keep.txt` sentinel was preserved.
This focused replay checks that the stricter unlisted-directory rule still
admits the actual v1.2.0 Formal layout; its archive identity is distinct from
the earlier integrated candidate.

A separate v1.2.0 installation reconstructed from accepted Stage C source
was also upgraded and then uninstalled. Before uninstall, one ordinary
managed documentation file was removed and one unlisted file was placed in
the product root. The single confirmation returned `UNINSTALLED` and named
the retained unlisted file. The launcher, lifecycle, manifest, and managed
release were removed; the unlisted file and `Lab_Project/keep.txt` remained.
This reconstructed source archive is diagnostic only and is not described as
the published Formal asset.

## Maintenance and Doctor

Installed `--maintain` actually checked the declared host R packages:
GEOquery 2.74.0 and Biobase 2.62.0 were loadable with their required API
probes. With `SOP_GEO_002_MAINTAIN_UPGRADE=0` and no missing declared package,
the R maintenance path did not invoke package installation. Runtime and
current fetchngs 1.12.0 projection probes passed. The actual upstream
check found stable fetchngs 1.13.0 at commit
`955c892d80927cee633765e6e390f9cc6b7235c9` and reported its
workflow-layout/projection difference as `candidate_qualification: CHANGED`.
The current projection remained 1.12.0. The earlier observed `UNAVAILABLE`
report for a missing old workflow path was an implementation defect; the
repaired installed report distinguishes an obtained but changed candidate.

The original product-generated [maintenance component records](evidence/integrated_maintain_original/)
are retained unchanged: R package output/table, runtime-preflight output/status,
candidate-check output, and the combined maintenance table. They were copied
from the original integration Home's `.cache/sop-geo-002-maintain-8yqnnkko/`
before that temporary Home became unavailable. The combined table's SHA-256
is `16f00ebb28685b503280e62a05e563394ff7b6d7a7815ea62784d54bb6fb56a8`.
They belong to release identity `511fa9b6de7ff409ad8e26763cffe1bb788894743eb521f50f7d35c344359c24`,
not the review-repair artifact below. A durable original top-level
lifecycle/maintain command-and-exit transcript was not found. The new local
command observations below fill that evidence gap for the repaired lifecycle;
no retrospective terminal log was reconstructed.

Doctor on the accepted GSE203518 delivery reported no retained failure.
The same installed candidate also ran GSE147792 through live GEO/ENA metadata,
then stopped before file transfer with four approved SRR, zero frozen files,
and `STOPPED_FOR_REVIEW / ENA_FILE_FACTS_AMBIGUOUS`. Doctor read that
retained early record, reported `AMBIGUOUS` at acquisition preflight,
explained that ENA had not established read-file and mate identities, and
offered no automatic recovery claim. This is a genuine scientific/source
review stop; the earlier candidate's technical-failure label was repaired.

## One bounded real-file delivery, separate from the no-download cohort

The installed candidate's ordinary `GSE203518` command used live official
metadata, selected only `GSM6175517` through the normal GSM prompt, and
resolved one approved `SRR19346937` / `SRX15405987` SE FASTQ. Before
`Proceed`, the frozen expectation declared exactly one 244,466,086-byte
file, source MD5 `f0cb184fb84811f5f71fd699cd15bd03`, and no missing mate.
The separate real transfer then downloaded and published exactly this file.
Terminal, workflow manifest, run summary, GSE completeness, and the
seven-section Run README all reported SUCCESS/COMPLETE for the selected
scope; the run summary's product version was 1.5.0.

Independent validation recomputed the downloaded file's MD5 and SHA-256,
read the entire gzip stream, checked the exact artifact inventory, and
confirmed one 11-column BRS-001 handoff row referring to the complete SE
unit. The delivery was copied to a new task-owned location; four local Run
README links and the handoff FASTQ link resolved within that moved copy.
The compact [delivery check](evidence/gse203518_delivery.json) records the
exact bytes and digests. The [unchanged product-record copy](evidence/gse203518_product_records/)
now includes the actual Run README, run summary, selected/approved/expected
scope, completeness, reconciliation, inventory, readiness, workflow and
configuration records, library metadata, and the 11-column handoff. The first
16 files were byte-compared with both the original delivery and its full moved
copy during R2 collection; the configuration snapshot was then copied from
the retained full moved delivery. All 17 review files match that retained
delivery, with per-file SHA-256 values in the existing delivery-check JSON.

The original run was produced in
`/tmp/geo002-stage-d-candidate/integration-home/Lab_Project/Public_GEO_RNAseq_FASTQ/GSE203518`
by archive `59c195d2fd73cb11aa9c296cbabbbc5648babc40dbffdbb2d2dad0932356728e`
and release identity `511fa9b6de7ff409ad8e26763cffe1bb788894743eb521f50f7d35c344359c24`.
That temporary installation/delivery is no longer present at the final review
check. The recoverable complete delivery, including the FASTQ and bulky logs,
remains at `../GEO002_StageD_Raw/integrated/moved_GSE203518/` relative to the
repository root. The committed copy is metadata-only: its unchanged Run README
retains the original run location and FASTQ link, and the linked FASTQ is
deliberately absent from Git. The earlier body/integrity and moved-link checks
apply to the actual complete local delivery, not this review copy. No new
transfer was performed for R2; this producer result is not BRS intake acceptance.

## Verification and limits

All 25 offline Python test scripts (excluding the argument-driven live
delivery checker) and four offline R scripts passed on the Stage D source
after the focused code fixes. A separate real published asset upgrade,
fresh candidate install, maintain, Home enforcement, real delivery, and
uninstall checks establish the affected WSL execution path observed here.
They do not establish macOS v1.5.0 qualification or replace the exact
artifact/platform acceptance authority. Full survey results and remaining
limitations are tracked in this directory's roster and cohort records.

## R1–R3 review repair observations

The [review](https://github.com/wzhoulab/SOP-GEO-002/issues/14#issuecomment-5841881695)
identified that uninstall imported ordinary `runtime_preflight.py` before it
could validate the installation and ask for confirmation. The lifecycle now
loads that exact module only for runtime-dependent actions. Uninstall uses its
retained controls and standard-library ownership validation; absent ordinary
payload remains permitted, while altered files, symlinks and invalid controls
still stop removal. A caught `KeyboardInterrupt` during deletion now follows
the same control-restoration path as a deletion error.

| Repaired object | Identity |
| --- | --- |
| Source reviewed before repair | `3d44647d0d2cad03771208288e8cd653f19f7b4b` |
| New candidate archive SHA-256 | `0e6a5006f7a19d2773849764bca4f30066706d4f28472754a7cb9d93537d0c24` |
| New installed release identity | `3890d6d0ee07a9c19fc101850bc03e97a1f51c084215be4a574e9404c6dfa7f9` |
| Recoverable new candidate and task-owned observations | `../GEO002_StageD_Raw/review_r1_r3/` relative to the repository root |

The [actual command transcript](evidence/lifecycle_review_commands.log) records
UTC, exact argv, caller directory, environment, confirmation input, output,
and exit status for the new artifact. Fresh install, installed help/version,
maintain, an isolated exact-published-v1.2.0 upgrade, and confirmed uninstall
returned 0. Home enforcement returned 2. Blank, N, and EOF cancellations
returned 0 and retained the installation. Missing ordinary preflight and README
files did not prevent confirmation or removal. Controlled failures were
injected after deleting the ordinary preflight module (`OSError`) and after
deleting the lifecycle control (`KeyboardInterrupt`); both returned 2 with
`UNINSTALL_INCOMPLETE`, restored the four control files byte-for-byte with
their original modes, and then accepted cancellation and a successful retry
from fresh unmodified installed-command processes. User-data/shared-library
sentinels and unlisted content survived. Fault injection was confined to the
test process through a task-owned `sitecustomize.py`; the installed product
and its ownership records were not patched to bypass a gate.

The new [raw maintain records](evidence/lifecycle_review_maintain/) retain the
same observed prerequisite versions: R 4.3.1, Python 3.13.5, Java 21.0.6,
Nextflow 26.04.6, GNU wget 1.25.0, GNU coreutils MD5 8.25, GEOquery 2.74.0,
and Biobase 2.62.0. Exact executable/library paths and probe exits are in
`runtime_preflight.tsv` and `r_packages.tsv`. With
`SOP_GEO_002_MAINTAIN_UPGRADE=0`, both declared R packages were already
loadable; no package installation or upgrade occurred. The current controlled
fetchngs 1.12.0 projection passed, while the obtained 1.13.0 candidate was
reported `CHANGED` and was not activated. The original temporary Formal asset
copy was unavailable, so the published 1.2.0 archive and sidecar were retrieved
again into the new task-owned directory; its SHA-256 matched the accepted
`6fdfb5a1ff0ebdae3596ee9631f48b111da7e1060317380a2d5aaa7b42f93046`.

The [focused regression transcript](evidence/lifecycle_review_tests.log)
records all 14 lifecycle tests, the hermetic import/layout/no-fallback script,
and the Stage C terminal/report/maintain presentation script passing. The new
tests first reproduced the missing-payload and failed-retry defects, then
passed on this repair; they also verify rejection of changed/symlinked payload
through the actual installed command. Caught deletion errors and interrupts
were tested; no power-loss or uncatchable-kill recovery claim is made.

Package-member comparison against the reviewed `3cd10e...` archive found
changes only in `lifecycle.py`, `CHANGELOG.md`, and
`docs/installation_and_runtime.md`. Scientific recognition, file discovery,
acquisition, report generation and handoff payload are unchanged. The 1,000-GSE
tables and the original real transfer therefore retain their original
candidate identities and remain applicable; neither was rerun or relabeled as
an execution of this new artifact. R3 changes only the Stage D README's
interpretation of the four shared ONT relationships: joint-survey long-read
targets map to GEO-002 exclusions. All original comparison values and the
two-GSE/two-member identities remain unchanged.
