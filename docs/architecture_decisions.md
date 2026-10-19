# SOP-GEO-002 v1.7.0 architecture decisions

The current implementation retains the established scientific, identity,
expected-artifact, integrity, recovery and publication responsibilities, with
the accepted A–D changes, the bounded v1.5.1 additive-delivery repair, and the
Stage A frozen v1.6.0 changes and the accepted Stage E/F current-member scientific repairs recorded in `validation/stage_f/`. Its single maintained software
lifecycle is `lifecycle/lifecycle.py`; bundle and installed copies are generated
from it. The adopted BENEDICT specification is v1.0 at
`3081ead99eb349053aca5753caf92fc9a294c239`, not a runtime dependency.
The [scientific contract](scientific_contract.md) is authoritative for current
admission and output meaning. Historical release decisions remain in Git and
identified validation records.

## Product identity

There is one platform-independent release archive, named
`SOP-GEO-002-v1.7.0.tar.gz` (version-specific release archive; the official release record is the authority for current supported designation), with its `.sha256` sidecar. Its manifest uses a
portable bundle platform and a deterministic content identity. Build metadata
does not contain wall-clock timestamps. One set of archive bytes is published;
platform qualification remains separate from this portable package identity.

## Ownership

The bundle owns GEO-002 source, launchers, lifecycle code, declared
configuration, the controlled fetchngs projection, MIT license, provenance,
inventory, checksums, and release documents. Source-repository fixtures remain
outside the release payload. The host owns operating-system
tools, R, Python, Java, Nextflow, GNU wget, MD5, a `date` command compatible
with the frozen Nextflow task wrapper's `date +%s%3N` output, R libraries, and
any existing host cache. A host package manager such as Conda is not a GEO-002 dependency:
the formal workflow never invokes it or creates an environment. GEO-002 does
not install, upgrade, or remove host capabilities or caches.

The installed product keeps versioned releases and one manifest under
`$HOME/.local/share/SOP-GEO-002`, with the canonical wrapper at
`$HOME/.local/bin/SOP-GEO-002`. A release switch uses bounded staging and control backups. Legacy readers
remain for identified historical ownership; the newly qualified migration is
the exact published v1.2.0 route documented in the installation guide.
User data and shared libraries are never lifecycle targets.

## Fetchngs projection

The runtime projection is based on upstream nf-core/fetchngs 1.13.0 at commit
`955c892d80927cee633765e6e390f9cc6b7235c9`, with the upstream MIT license and
source/archive checksum recorded in `config/fetchngs_provenance.tsv`. The
controlled local projection includes only files required to load the workflow
and excludes the upstream Git repository, CI, development tests, documentation,
and visual assets. Its local modifications use `email.message` header parameters
instead of the removed `cgi` parser for response charset selection, explicit
HTTPS for scheme-less ENA `fastq_ftp` locations, CSV escaping in the new
`subworkflows/local/channel_sra_create_csv` samplesheet path, disabled remote
nf-core institution profiles, and retained wget `--server-response` transfer
evidence. Upstream 1.13 removed `max_memory`; the accepted 12 GB task memory
ceiling is held by the product-owned `process.resourceLimits` override. Stage A also makes
`bin/sra_runinfo_to_ftp.py` use explicit HTTPS for scheme-less
`ftp.sra.ebi.ac.uk/` locations after an actual HTTP 403 failure. Raw ENA
`fastq_ftp` facts, file paths, mate identities, and MD5 checks are preserved.
The Stage D CSV repair additionally escapes deposited quotes in generated
samplesheet/mapping columns. The current exact local projection identity is
maintained in `config/fetchngs_provenance.tsv` and its inventory; no second
projection hash is maintained in this document.
The upstream release identity and license remain recorded, while the fixed
workflow graph, direct-FTP route boundary, and validated behavior remain
unchanged; this is not a claim that every local projection byte equals the
upstream archive.

GEO-002 supplies its own `config/nextflow_override.config` and fixed command
arguments. Formal acquisition passes `--download_method ftp`, uses the local
projection, and uses a zero Nextflow task-retry budget; controller retries
remain the existing bounded contract. Every approved SRR must have ENA direct
FTP FASTQ facts before the fetchngs call. Resolution is exact-set checked both
before and after execution. Missing FTP facts are withheld before execution;
they are never sent to sra-tools.

The upstream graph still contains alternate Aspera and sra-tools definitions
because the controlled projection retains the upstream graph, including these
alternate definitions. They are unreachable
from the GEO-002 formal command boundary: no user route/profile is accepted,
the route is fixed to FTP, the input gate requires direct FTP facts, and the
output gate rejects any non-FTP or unexpected object. This reachability is
tested statically, negatively, and with a real approved-route probe.

## Runtime compatibility

Preflight is capability-based. It resolves the actual executable or R library
path, runs the smallest version/import/API probe for that capability, records
the observation, and reports a specific remediation when unavailable. The
qualification host versions are evidence only; they are not permanent product
pins. User `CONDA_*`, route-changing `NXF_*`, and library-selection state are
removed before execution. An explicitly supplied existing host `NXF_HOME` may
be retained. A host launcher may receive an explicit
`SOP_GEO_002_NEXTFLOW_VERSION_HINT` to select an already cached host version;
GEO-002 does not download a framework or precreate the cache; the resolved
host launcher may initialize an absent cache. After cleanup,
the product-owned child environment sets `NXF_SYNTAX_PARSER=v1` for the
frozen fetchngs 1.13.0 projection, and the same environment performs a local
projection config parse probe. User-provided `NXF_SYNTAX_PARSER` values have
no authority. Python uses the same host python3 selected by preflight and
requires numeric version >=3.11 without an upper-version whitelist.

## R packages and maintenance

GEOquery and Biobase are the declared R packages. Formal execution installs
only missing declared packages using the active host R library and
BiocManager with updates disabled. Installed packages that pass namespace and
API probes are reused without upgrade. A loaded but incompatible package
stops with an explicit `SOP-GEO-002 --maintain` recommendation.

`--maintain` validates the current installation, current projection and local
runtime/package health, then checks the current stable upstream release in an
isolated maintenance workspace. It installs missing declared packages during
health checking and only requests updates when the operator explicitly sets
`SOP_GEO_002_MAINTAIN_UPGRADE=1`. It may test a candidate projection, but
never activates a candidate or modifies the active release, scientific code,
formal results, Git metadata, or release identity.

## Migration safety

Upgrade verifies the old manifest and blocks an unfinished resumable
acquisition. It stages and validates the newer release, switches the active
controls, runs a post-switch smoke probe, and only then removes exact old
manifest-owned release/toolchain paths. Failures before activation verification restore the old controls. A failure
in old-file cleanup after successful activation keeps the new release active
and reports the remaining paths. Uninstall uses the active manifest and empty
directory removal only; ambiguous ownership leaves residuals reported rather
than deleting them.

## Stage A transfer failure classification

The actual GSE186775 HTTPS transfer at ca944e97 ended with wget network exit 4.
Nextflow timestamps ending in `.403` and `.404` incorrectly matched bare HTTP
status substrings and suppressed the existing bounded retry. HTTP 403/404 now
requires an explicit error, HTTP response, or status-code context. Real permanent
HTTP failures and checksum failures retain precedence over network retry.
The actual retained log classifies as transient with this repair; delivery
contract, controller fault-injection, and recovery tests pass. No retry count,
scientific scope, file identity, checksum gate, or resume policy is changed.

## Stage B producer handoff and readiness alignment

Stage B projects the already published delivery facts into
`02_fastq/BRS001_handoff.tsv` at publication time. The projection lives in a
small dedicated module and is invoked from the existing controller
`persist_status` path, so it runs inside the same atomic candidate build and
no-clobber publication as the FASTQs, the inventory and the Run README. It never
re-derives eligibility, identity, expected artifacts, qualification or
completeness; it consumes the canonical records and refuses to write a handoff
whose units are not all complete and delivered. The inventory enumerates the
handoff as an ordinary project file, and the run summary records its path and
unit/FASTQ counts. This adds no second fact source, status framework, schema
registry, or alternate acquisition path.

The same Stage B work aligns the producer `BRS_READY` summary with the settled
conditional semantics: explicit UMI absence is distinguished from
unreported, and a present-but-structurally-unresolved UMI is a per-unit
limitation carried in `molecular_umi_context_status` rather than a universal
readiness rejection. Explicit strand direction declarations are read from
scoped protocol text with guards for synthesis state and unselected either/or
workflows, and opposing declarations stay `CONFLICT` with both sources. No BRS
algorithm, reference choice, or intake acceptance is introduced.

Stage B review fixes tighten three areas without changing the contract. The
handoff is written only while the candidate is on a valid publication path and
is removed on failed, invalidated or recovered candidates, so a run that loses
post-publication verification cannot advertise runnable units. Strand merge
keeps strand use distinct from orientation (a strand-use declaration is
compatible with one explicit orientation, and opposing assertions in the same
field are both retained); UMI presence merges by meaning, so different absence
wordings agree and only a present/absent opposition is a conflict. Scoped GEO
protocol text is read through the accepted current-library branch resolution
plus an explicit group-header guard, and the independently supported method and
RNA selection are promoted into `library_prep_text` and `rna_selection_context`
while the archive `library_selection` enum is preserved.

A second review round (M1–M2) tightens the same path: UMI structure assertions
are bound to the clauses that actually describe the UMI (so an unrelated read
length cannot resolve it), each read/length/offset assertion is kept
individually and incompatible assertions stay conflicting whether they appear in
one field or several, a structure resolves only with a consistent read and
length (explicitly unknown components stay unresolved), and an explicit
presence-unknown does not manufacture presence or erase an explicit absence;
and each scoped fragment maps back to the retained GEO `metadata_evidence.tsv`
row or the SRA/ENA record that supplied it, with identical wording keeping every
real origin so no locator is fabricated or dropped.
