# Architecture Decisions

## Established decisions

- SOP-GEO-002 is an independent repository and an independent SOP. It is not an operating mode of SOP-GEO-001.
- The architecture is a thin control layer around mature tools.
- GEOquery and GEO provide the complete GSM roster and sample semantics; SRA provides SRX identity and SRX–SRR relationships; ENA cross-checks accessions and file facts; fetchngs performs execution-time resolution and download.
- The expected identity set must be frozen before download.
- fetchngs must not add to or rewrite the approved accession set.
- Toolchain probes demonstrated that fetchngs 1.12.0 can expand one submitted SRR to other runs under the same SRX. The implemented two-stage control first runs metadata-only resolution and requires exact equality with the frozen approved set; only then can the pinned download run. Full-run resolution is checked again before delivery.
- Local conflicts are isolated at the smallest affected scope.
- Scientific implementation code from SOP-GEO-001 will not be copied.
- When a demonstrated need arises, GEO-002 may inherit validated locking, staging, failure-retention, archive, and atomic-publication mechanisms from GEO-001. These mechanisms are not part of the first core vertical implementation.
- R is the v0.1 scientific control-layer language. GEOquery retrieves and parses GEO family SOFT metadata; a local SOFT evidence parser preserves raw repeated GSM fields and order for auditability. This decision covers current GEO discovery responsibilities and does not freeze the complete future SOP environment.
- GEO discovery uses family SOFT with `GSEMatrix = FALSE`; processed series matrices and supplementary expression files are outside the discovery path.
- Implementation is language-neutral behind one R user entry. Components communicate through explicit versioned TSV schemas; R/GEOquery retains GEO discovery and eligibility responsibility, while a Python standard-library component performs metadata HTTP requests, SRA XML/ENA TSV parsing, and identity reconciliation.
- NCBI SRA ESearch/EFetch is the authority for SRX experiment identity and SRX–SRR relationships. ENA Portal API `read_run` File Reports independently cross-check those relationships and record public file facts without overriding SRA identity.
- The approved SRR set is frozen as a deterministic sorted file plus SHA-256 and source evidence. This is not operating-system immutability, and future fetchngs execution must revalidate its checksum and exact content.
- The validated download method is explicitly `ftp`; any fallback remains fetchngs-internal and is not reimplemented by GEO-002. The first live delivery did not show fallback use.
- Candidate, Nextflow work, `NXF_HOME`, and Conda cache roots remain outside the formal project. On the WSL/Linux reference platform, publication and recovery use Linux `renameat2(2)` with `RENAME_NOREPLACE` on one filesystem. Existing targets are never overwritten; an unavailable primitive or cross-filesystem move fails safely without falling back to clobbering rename semantics.
- Source-side, copied-candidate, and post-rename formal FASTQ bytes are separate reconciliation stages. No checksum or delivery PASS is inherited across a copy or rename boundary.
- Publication success is persisted only after atomic no-replace rename, formal boundary verification, and formal-file reconciliation. A post-rename failure uses the same no-clobber primitive to select a unique recovery candidate and is recorded as `FAILURE`.
- Controller exits are `0 = SUCCESS`, `2 = STOPPED_FOR_REVIEW`, and `1 = FAILURE`. Review stops preserve extra/missing objects without inventing upstream scientific identity; technical failures use stable reason codes.
- Runtime facts are observed from the exact executables used for execution and exact-matched before preflight. fetchngs tag/commit are parsed from the loaded Nextflow asset. Existing samplesheets or FASTQs are never command-success markers.
- A physical FASTQ is identified by its normalized path relative to the controlled reconciliation root. Basenames are matching keys only, never physical-object identifiers; duplicate expected basenames or multiple physical matches stop for review without selecting a file.
- Expected delivery objects and negative physical objects remain separate. An approved SRR may therefore have one canonical approved row and multiple independently retained WITHHELD physical-object rows.
- Phase II metadata validation independently verifies saved ENA response hashes and reconciles ENA run/file facts with fetchngs metadata-only facts. Its topology audit joins identity references to those facts without changing identity authority. The maintainer boundary reuses the Issue #4 observed runtime and fetchngs-asset gate, requires a newly created validation root, and never authorizes download or publication.
- Phase II treats normalized remote path/basename as remote file identity and fetchngs local basename as a separate delivery-matching fact. Local renaming therefore does not create a remote identity conflict. Saved ENA response paths are strictly resolved and must remain within the resolved identity evidence root, including across symlinks.
- Phase II topology cardinality is evaluated per complete approved GSM→SRX branch. Multiple valid branches in one complete GSE are accepted when each GSM has one SRX, each SRX has 2–4 approved SRRs, the total is at most eight SRRs, layouts are uniform, and no valid branch is omitted. This validation policy does not alter identity authority.
- Phase II separates controller probing from process execution. The probe PATH retains the complete pinned host environment; one production runner helper builds the sanitized workflow environment consumed by both the metadata command and the synthetic smoke. It exposes validation-root symlinks for Java, Conda, and GNU date, removes the exact full host-runtime entry, and sanitizes inherited active-Conda identity, stack, and exact prefix PATH entries without removing launcher/cache configuration. A separate validation-root Conda launcher interpreter shim exposes only the Python executable returned by the successful probe so the pinned Conda CLI can start; it is not a wrapper or task Python. Native process activation must put the target environment ahead of it, and synthetic task acceptance compares interpreter paths, rejecting the shim even if its version matched. Nextflow places `beforeScript` before process Conda activation, so task-runtime assertions belong in the post-activation task body. The synthetic runtime smoke passed and shares the production runner's preparation, override generation, and execution helper, but real metadata-task runtime PASS remains unproven. The deterministic override retains the fully qualified selector, disables automatic retries for `SRA_IDS_TO_RUNINFO`, requests trace attempt evidence, and makes one trace row per approved SRR a prerequisite for metadata-validation PASS.

## Validated toolchain

Nextflow `25.10.7` and nf-core/fetchngs `1.12.0` at commit `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5` are fixed for the first implementation. The validated environment used Java `21.0.10` and the `conda` profile. Details and host-specific runtime conditions are recorded in [the toolchain probe](toolchain_probe.md).

## Deferred decisions

The complete cross-host runtime environment, complete schemas, generalized partial-delivery behavior, and full reason-code dictionary have not been frozen.
