# Download and delivery boundary

This document describes the v1.6.2 delivery implementation (the unchanged v1.6.0 delivery contract carried forward). Accepted identity,
expected-set, integrity, completeness, recovery and no-clobber boundaries
remain authoritative. Earlier releases retain their own evidence.

The retired `config/delivery_dependencies.tsv` only explained component
responsibilities. The current runtime reads `config/product_dependencies.tsv`,
`config/r_dependencies.tsv`, the fetchngs provenance/projection declarations,
and the implemented preflight. Nextflow and Java are host capabilities;
GNU wget follows approved direct FTP references; Python performs frozen-set,
reconciliation, checksum, and manifest gates; R provides GEO discovery and
the single controller handoff.
The pinned fetchngs projection escapes deposited quotes in its generated CSV
samplesheet and mapping fields, so a title containing quotes or commas cannot
shift approved run, mate, size, or checksum columns. This local projection
change and its exact file identity are recorded in
`config/fetchngs_provenance.tsv` and its inventory.

## Sources and route

GEO/GEOquery establishes the complete GSM roster and sample semantics. SRA
establishes SRX–SRR identity. ENA supplies direct `fastq_ftp`, MD5, byte, mate,
and layout facts. fetchngs 1.13.0 is only the execution projection and never
defines the approved identity set.

Before execution, GEO-002 requires every approved SRR to have a qualified
`.fastq.gz` direct FTP fact. The metadata command and full command both use the
bundled local fetchngs projection, the GEO-002 override, and
`--download_method ftp`; no Nextflow profile or environment backend is used.
The product records an approved SRR with no observed ENA
run-file facts as `STOPPED_FOR_REVIEW / ENA_APPROVED_RUN_FILE_FACTS_NOT_OBSERVED`
before calling fetchngs. An ENA row whose file or mate facts are ambiguous
also stops for review. Neither case freezes expected artifacts or authorizes a
download; an empty ENA response does not erase the SRA-approved run identity.
The controller compares the resolved SRR set with the frozen approved set
before any download and again after execution. Any extra,
missing, non-FTP, Aspera, SRA-converted, or unsupported object is withheld.

The original fetchngs workflow contains Aspera and sra-tools definitions for
upstream compatibility. GEO-002 never passes those routes, never allows a
user profile or public argument to replace the fixed route, and rejects input
without direct FTP facts. Static route checks and negative tests verify that
the alternate branches are unreachable at the GEO-002 boundary.

The current release does not impose a fixed total
approved-SRR count, expected-FASTQ count, or expected-byte ceiling. The complete
logical approved set remains the execution authority; additive runs submit only
the existing exact delta, and recovery retains the existing checkpoint,
identity, retry, and resource gates.

An additive run remains delta-only at the network boundary, but its formal
delivery is physically self-contained. After each inherited FASTQ passes the
existing requalification against the accepted source snapshot, the controller
copies the qualified object from the prior delivery into the new candidate
`02_fastq/`, re-qualifies the physical target copy against the frozen expected
artifact before publication, and repeats that verification inside the renamed
formal delivery. Copying does not re-download the object and does not change its
archive identity or `INHERITED_SNAPSHOT` provenance. A copy failure, a vanished
source, a damaged target copy, a failed target qualification, or insufficient
space fails closed; the prior accepted delivery is never modified, and a
published handoff never names a FASTQ that is absent from its own delivery.

## Attempts and records

The controller retains its existing bounded three-attempt contract. Nextflow
task retries are set to zero by the GEO-002 override, so a task retry cannot
silently expand the controller attempt budget. Each attempt has isolated work,
logs, and evidence roots. `expected_artifacts.tsv` is frozen before an
authorized full run; it is never rewritten from observed output.
The wget invocation records server response headers in the existing task log
so interrupted transfers can be distinguished from explicit HTTP failures.
This does not change its retry count, timeout, resume behavior or checksum gate.

The existing reconciliation and completeness writers remain the authorities.
Publication is atomic and no-clobber. Formal paths are created only after
expected objects qualify for the frozen direct-FTP route, with one `SINGLE` or
`R1`+`R2` matrix per SRR. The final inventory and README are projections of
those records. No supplementary file, SRA object, or filename inference can
enter the expected or published set.

When a candidate publishes at least one complete short-read unit, the controller
also writes `02_fastq/BRS001_handoff.tsv` from those published facts before the
atomic rename, so its rows, the final inventory and the Run README agree. Only
complete delivered units are rows; an incomplete or withheld mate is excluded
rather than recast, and a failed or partial candidate never publishes a handoff
its own files cannot support. The handoff never changes the approved set,
expected artifacts, reconciliation, completeness or publication gates; see
[the BRS-001 handoff field guide](brs_handoff.md).

The published `README.md` is the seven-section Run report (run summary, Methods
draft, key outputs, next steps, inputs and task scope, processing and
interpretation, checks and limitations). It is generated from the same
canonical records and uses relative links, so the report stays readable when the
whole delivery directory is moved. Detailed logs, manifests and hashes remain
in their existing diagnostic locations.

## Runtime boundaries

R, Python, Java, Nextflow, GNU wget, and an MD5 utility are resolved from the
host and probed before the fetchngs command. The frozen Nextflow task wrapper
also requires a host `date` command whose `date +%s%3N` output is a 13-digit
millisecond value. An explicitly selected cache path may be absent; the host
launcher initializes it. An existing non-directory is rejected. In the final
workflow child environment, inherited `NXF_*` variables are removed and
GEO-002 sets `NXF_SYNTAX_PARSER=v1` for fetchngs 1.13.0. The product-owned
value is recorded and cannot be overridden by the host environment.
Nextflow work, logs, and reports are occurrence-local execution evidence; they
are not bundle contents or formal result paths. The product does not create
Conda environments, install/remove host runtimes, upgrade compatible shared R packages
outside explicitly authorized maintenance, or touch user data.

For a first acquisition, the retained conservative free-space admission
condition is `3 × expected_fastq_bytes + metadata_runtime_footprint`; recovery
uses `3 × expected_fastq_bytes`. An additive delivery adds
`inherited_copy_bytes`, the frozen byte total of the inherited expected
objects, because those qualified FASTQs must be materialized into the new
candidate before publication. The condition is therefore
`3 × expected_fastq_bytes + metadata_runtime_footprint + inherited_copy_bytes`
for a first acquisition and `3 × expected_fastq_bytes + inherited_copy_bytes`
for recovery. Missing or invalid expected bytes fail closed and are not treated
as zero or unlimited capacity.
