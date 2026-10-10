# Stage B owner-return source amendment 02: exact SRA experiment XML

**State:** frozen before querying SRA experiment XML for any selected case.  
**Frozen:** 2026-10-10T02:07:44Z.  
**Amends:** `../method_amendment_01.md` only where that amendment excluded full SRA XML. All cohort, GEO roster/edge, scientific-axis, and answer rules remain unchanged.  
**Authority:** Issue #29 Owner return comment `6087017179`; exact-experiment review requested in the corrective work.  
**Selection method:** `diagnostic_method_freeze.md`, committed before generating the diagnostic sample; the 142-case list is committed at `diagnostic_sample/selected_cases.tsv`.

## Permitted SRA source and exact relationship scope

The prior exclusion of full SRA XML is superseded narrowly: current official NCBI SRA full XML may now be retrieved to inspect the exact linked experiment's experiment title/description, library descriptor, and platform/instrument declaration. This does not permit run/file metadata to decide a library method and does not change the GEO relationship rule.

The only allowed experiment query set is exact `SRX` accessions present on a qualified `(GSE,GSM,SRX)` edge from that GSE's current official GEO Family SOFT `Sample_relation`. `ERX`/`DRX` edges continue to use existing exact ENA `experiment_accession` rows; they are not renamed or remapped to SRX. Series-level archive relations, nearby records, batch response order, BioSample/BioProject co-membership, and shared names do not create an edge.

For each requested SRX, retrieval must prove identity in the returned XML: exactly one `<EXPERIMENT accession="...">` with the same exact accession is required before any fact is attached. An unrelated or ambiguous package is retained as a source response with an unresolved query/identity status; it is never attached by order. Query and response identities, response bytes/hash, retrieval time, endpoint, and status are recorded. If accession-direct retrieval does not return a verifiable exact experiment, a bounded exact NCBI ESearch `[Accession]` query followed by EFetch may be used only when the query expression contains the one requested accession and resolves once; the returned XML must still contain exactly that experiment accession. There is no UID-to-accession inference from a batched search result order.

NCBI documents SRA EXPERIMENT records as the source of sequencing-library and platform/instrument information, distinguishes EXPERIMENT from its RUN manifest, and documents EFetch accession inputs for SRA ([SRA metadata structure](https://www.ncbi.nlm.nih.gov/sra/docs/submitmeta/), [E-utilities EFetch parameters](https://www.ncbi.nlm.nih.gov/books/NBK25499/), [EFetch formats for SRA](https://www.ncbi.nlm.nih.gov/books/NBK25499/table/chapter4.T._valid_values_of__retmode_and/)). These establish the query path, not the truth of an individual experiment record.

## Allowed fields and use

Retain the exact official response bytes in the durable evidence store. Extract only the exact experiment package's:

- `EXPERIMENT/@accession`, `TITLE`, and `DESIGN/DESIGN_DESCRIPTION`;
- `DESIGN/LIBRARY_DESCRIPTOR/LIBRARY_NAME`, `LIBRARY_STRATEGY`, `LIBRARY_SOURCE`, `LIBRARY_SELECTION`, `LIBRARY_LAYOUT`, and `LIBRARY_CONSTRUCTION_PROTOCOL`;
- exact `PLATFORM` instrument element and `INSTRUMENT_MODEL`.

Keep each original XML element/path and unmodified value so a reviewer can inspect context. These fields may supplement conventional RNA library-task and exact instrument decisions. A controlled strategy enum, a library name, `LIBRARY_LAYOUT`, or a model/vendor brand alone does not prove an axis. Experiment title/description is usable only for a statement that clearly describes this exact experiment; it does not assign an ambiguous multi-branch GEO statement to an SRX. Observation remains grounded in current GSM/Series evidence scoped by the GEO edge, unless exact experiment text unambiguously states the actual material and preparation for that library. Sample/BioSample attributes outside the exact experiment descriptor are not used to create or repair the member relation.

Do not use `RUN` accession lists, run-level read layout/length/count, spot/base totals, file names or URLs, file sizes, run status, sequence data, or read content from the response for scientific decisions. Existing exact ENA `read_run` rows continue to establish the exact experiment-to-run metadata relation and may provide their already frozen exact library/instrument whitelist. No FASTQ, SRA sequence, BAM, or other read/file payload is queried or downloaded.

## Retrieval procedure and evidence

Use NCBI's official EFetch SRA XML response for exact SRX accessions only, in bounded POST batches of at most 100 requested accessions. Validate every returned experiment accession against the requested set and preserve each exact package association. Respect NCBI service guidance; issue requests sequentially with a delay of at least 0.4 seconds between batches. On transient HTTP or parse errors, retry the exact same request at most four times with increasing delay and log every attempt. Permanent missing/ambiguous/invalid responses remain source states and do not remove GSMs or GSEs. Do not use the result of a query on a different accession to repair an absent exact record.

Store original response files and request/response manifests under the existing stable source evidence root, in a new dated `sra_experiment_xml` subdirectory beside the official GEO and archive metadata evidence. Do not use `/tmp` as the evidence location. Store extracted XML element records, their source-response hash/path, and exact GEO relationship evidence identifiers in the repository's revision-specific outputs. Do not silently replace the returned baseline.

This amendment permits sample diagnosis only at first. If the diagnostic checkpoint finds a credible correction or method coverage defect, proceed to the exact linked SRX set for all 1,000 original GSEs under this same field and relationship boundary before producing a revised complete reference. The sample cannot be used as a final partial reference, and no supplemental cohort is in scope here.
