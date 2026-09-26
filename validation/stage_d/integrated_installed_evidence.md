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
Rebuilding the current product source on 2026-09-25 produced an archive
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
exact bytes and digests. The FASTQ and moved copy remain outside Git under
`GEO002_StageD_Raw/integrated/`; this producer result is not a BRS intake
or acceptance claim.

## Verification and limits

All 25 offline Python test scripts (excluding the argument-driven live
delivery checker) and four offline R scripts passed on the Stage D source
after the focused code fixes. A separate real published asset upgrade,
fresh candidate install, maintain, Home enforcement, real delivery, and
uninstall checks establish the affected WSL execution path observed here.
They do not establish macOS v1.5.0 qualification or replace the exact
artifact/platform acceptance authority. Full survey results and remaining
limitations are tracked in this directory's roster and cohort records.
