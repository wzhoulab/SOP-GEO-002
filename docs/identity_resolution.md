# Metadata-only identity resolution

`python/resolve_identity.py` consumes the complete GEO roster and preliminary GSM records after discovery. It performs bounded metadata-only SRA/ENA requests; it never opens FASTQ URLs and never acquires sequencing data.

This document describes the v1.7.0 scientific and identity path:
the accepted v1.5.1 path with the Stage A frozen v1.6.0 changes accepted under
[issue #21](https://github.com/wzhoulab/SOP-GEO-002/issues/21) and released
through [issue #23](https://github.com/wzhoulab/SOP-GEO-002/issues/23). The
v1.6.2 carried this path forward unchanged; the v1.7.0 candidate applies the
owner-accepted Stage E/F current-member repairs under the same scientific and
identity contract.
Earlier releases retain their own recorded contracts and evidence.

The retired `config/identity_dependencies.tsv` was explanatory, not a runtime
input. Current responsibility is explicit here: Python standard-library
`urllib.request` makes bounded metadata-only HTTPS requests, `xml.etree` parses
SRA experiment packages, `csv` handles ENA/local records, and `hashlib` binds
approved sets. Official NCBI E-utilities and ENA Portal records supply source
facts; `config/product_dependencies.tsv` remains the host requirement list.

## Resolution order

```text
complete GEO roster
→ preliminary current-member assessment
→ exact SRA/ENA experiment/run observations and relevant library detail
→ scoped member/library three-axis evaluation
→ final GSM eligibility
→ GSM-only selection prompt
→ selected GSM and descendant freeze
```

The routine prompt displays final `ELIGIBLE` GSM accessions and accepts `All`/`A`, an uppercase space-separated GSM subset, or `Quit`/`Q`. Invalid input is rejected in memory and reprompted without changing the canonical selection authority. `gsm_selection.tsv` is written only for a valid `ALL` or `SUBSET`; it is the single canonical selection authority. A selected GSM with no SRX or SRR is still represented in `accession_manifest.tsv` and summary counts.

## Technical scope

SRA experiment XML and ENA `read_run` metadata preserve raw technical values and source provenance. `identity_nodes.tsv` and `accession_manifest.tsv` project one scope state per observed SRX:

- `IN_SCOPE`: positive current-library bulk, conventional transcriptome and short-read evidence;
- `OUT_OF_SCOPE`: qualified positive evidence for a different assay or technology;
- `UNRESOLVED`: missing required facts, unresolved technical identity, or contradictory qualified facts.

Layout, read length, instrument model, and supported library-prep differences are not global equality requirements. A GSM with one in-scope and one clearly out-of-scope SRX remains biologically eligible and only the in-scope branch can contribute approved SRRs. An independently unresolved sibling remains withheld and cannot borrow proof from a qualified target library. A qualified target library can keep the GSM selectable; selected identity conflicts still stop freezing. Missing source records do not reverse established scientific eligibility.

## Relationship evidence

SRA is the SRX/SRR identity authority and ENA is a qualified cross-check. One qualified positive relationship assertion is sufficient. Successful empty/absent cross-checks become explicit asymmetry observations; temporary bounded-retry failure is recorded separately. Set inequality is therefore a projection of source observations, not a universal conflict gate.

`identity_edges.tsv` contains positive `GSE → GSM`, `GSM → SRX`, and `SRX → SRR` assertions only. `identity_evidence.tsv` contains source positive, absence/asymmetry, and temporary-unavailable observations plus raw response paths, hashes, statuses, fields, values, and provenance. `identity_nodes.tsv` and `identity_summary.tsv` are derived views. Contradictory positive parentage remains fail-closed (`SRX_MULTIPLE_GSM_PARENTS`, `SRR_MULTIPLE_SRX_PARENTS`).

The resolver accepts the actual experiment families SRX/ERX/DRX and run
families SRR/ERR/DRR in these existing level names and their affected Phase II
consumers. It queries exactly declared GEO experiment/run relations before
selection and retains the archive experiment's method facts even without a
mirrored GSM identifier. A run link establishes its experiment through that
run's official experiment relationship, not a shared BioSample or project.
An opposing archive GSM parent remains a conflict. Not-public API records and
invalid/error responses are recorded separately from successful empty results;
a qualified positive assertion from another source can survive that asymmetry.
When NCBI detail is missing, the resolver now retrieves the explicitly linked
ENA experiment XML, requires the exact experiment accession, and materializes
its title, design, construction, library and instrument fields into the existing
fact/evidence records. Its response hash, HTTP status and field provenance are
retained. XML detail is separate from the portal's run/file observations and
does not create missing runs or file facts. Opposing explicit GEO parent claims
in XML remain identity conflicts.
The accepted scientific integration and subsequent installed-entry cohort
validation are indexed in the [repository validation record](https://github.com/wzhoulab/SOP-GEO-002/blob/main/validation/README.md).

## Approved set and acquisition boundary

`approved_srrs.txt` is sorted, unique, headerless ASCII with an LF after every line. It contains only selected GSM descendants whose relationship identity is confirmed and whose SRX scope is `IN_SCOPE`. Availability/file facts remain orthogonal; absence of public files does not silently remove the selected GSM denominator. If there are no approved SRRs, no execution input is fabricated and the optional acquisition path is not entered.

The existing fetchngs exact-set guard remains unchanged: approved, metadata-resolved, and delivered SRR sets must match exactly. Delivery and publication logic remain outside this metadata resolver.

Phase II file validation consumes saved ENA run responses for the frozen approved
experiments and runs. Experiment XML remains library detail. Ambiguous or missing
files on excluded or unselected siblings do not block approved targets; approved
file hashes, exact sets, declared topology and paired mates remain strict.

## Machine records

The unchanged v0.2/v0.3 identity and delivery cross-reference TSV outputs retain
`schema_version = 0.3.0-dev`. v0.4 additionally writes `library_metadata.tsv`
with the retained v0.4 `schema_version = 0.4.0-dev` for selected GSM + confirmed in-scope SRX
rows; it is a normalized metadata authority, not a replacement for identity
evidence, identity nodes/edges, or the approved SRR record.

- `sample_metadata.tsv`: all GEO preliminary GSM facts and source-attributed three-axis evidence;
- `gsm_selection.tsv`: selected GSMs, mode, and UTC;
- `identity_edges.tsv`: positive relationship assertions;
- `identity_evidence.tsv`: positive, absence/asymmetry, and temporary-failure observations;
- `identity_nodes.tsv`: derived GSE/GSM/SRX/SRR states, final eligibility, scope, and selection projection;
- `accession_manifest.tsv`: full GSM/SRX/SRR paths with eligibility, scope, identity, availability, selection, approval, and reasons;
- `identity_summary.tsv`: final GSM counts, selected denominator, SRX scope counts, source observation counts, approved-set hash, and freeze state.

`run_summary.tsv` and `README.md` are projections. Delivery-completeness conclusions come only from `delivery_completeness.tsv`; producer-side `BRS_READY` conclusions come only from the terminal `sample_readiness.tsv` record and are not SOP-BRS intake decisions.
