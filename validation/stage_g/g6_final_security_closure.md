# G6 final security closure — FTP-only route and source cardinality

**Status:** local final security closure complete; remote review branch updated;
waiting for independent ChatGPT source re-review and Owner Release-GO.
**Current Formal remains v1.6.2.** This is not a publication, tag, release,
merge or Current Formal transition.

## Review basis

Independent re-review:
[Issue #41 comment #6257996941](https://github.com/wzhoulab/SOP-GEO-002/issues/41#issuecomment-6257996941).
It accepted the earlier P1-1/P1-2 fixes at source level and found one new P0
FTP-route bypass and one new P1 source-cardinality gap. Both are addressed here
without changing the accepted scientific module or frozen Stage F evidence.

## P0 — non-authorized SRA-tools fallback

### Root cause

The product controller starts full execution with `--download_method ftp`, but
the controlled fetchngs workflow still contained the upstream fallback:

```groovy
if ((!meta.fastq_aspera && !meta.fastq_1) || download_method == 'sratools') {
    final_download_method = 'sratools'
}
```

A full-execution metadata refetch that dropped both `fastq_ftp` and
`fastq_aspera` could therefore select SRA-tools/prefetch/fasterq-dump even
though the product authorization was direct-archive FTP only. The post-run
file-fact comparison was too late to prevent the route selection.

### Fix

`vendor/fetchngs-1.13.0/workflows/fetchngs.nf` now establishes the route
invariant in the actual branch selector, before any download process is
submitted:

- when `download_method == 'ftp'`, require `meta.fastq_1` and, for a paired
  library, `meta.fastq_2`;
- if either required direct FASTQ fact is missing, throw
  `GEO-002_FTP_ONLY_ROUTE` and stop the run;
- never evaluate the SRA-tools/Aspera/fastq-dl fallback under that mode;
- preserve the upstream non-FTP behavior only for other callers in an
  `else` branch.

No change was made to approved SRR scope, expected artifacts, the user Proceed
authorization, direct-FTP file naming/mates, MD5/size checks or retry policy.

### Offline proof

The route test extracts the actual branch block from the production workflow
at test time, includes the actual local/NFCore task modules, and executes real
Nextflow with a fake `wget`. It does not use a simplified copy of the guard.

- Valid FTP SINGLE and PAIRED: only `SRA_FASTQ_FTP` executes; fake `wget`
  receives the expected one or two direct URLs.
- Missing FTP and missing FTP + Aspera-only: the run fails with
  `GEO-002_FTP_ONLY_ROUTE`; **no `.command.sh` is created**, no fake `wget`
  log exists, and no SRA-tools, Aspera or fastq-dl task is submitted.

The test also asserts that no generated task script contains `prefetch`,
`fasterq-dump`, `ascp` or `fastq-dl` for the FTP cases.

## P1 — source-file cardinality truncation

### Root cause

The translator used:

```python
raw_urls = row["fastq_ftp"].split(";")[-2:]
...
row["fastq_md5"].split(";")[-2:]
```

The slice discarded entries before the cardinality check. A three-or-more
FASTQ source record could be silently narrowed to its last two entries,
manufacturing a false preflight/full-execution agreement.

### Fix

`vendor/fetchngs-1.13.0/bin/sra_runinfo_to_ftp.py` now:

- parses the complete unsliced URL list and complete unsliced MD5 list;
- accepts only 1 (SINGLE) or 2 (PAIRED) entries;
- rejects three-or-more entries before any truncation;
- rejects URL/MD5 count disagreement;
- rejects empty fields;
- rejects a file count inconsistent with `library_layout`;
- retains the existing ENA host/path grammar, run/experiment/MD5 validation,
  SINGLE/PAIRED naming, mate suffixes and valid SE/PE identities.

## Candidate and provenance

| Item | Value |
|---|---|
| Branch | `review/v1.7.0-stage-g` |
| Security closure commit | `98985510af02ec723c2fe3bc9f9ca8306a42cb8a` |
| Archive | `SOP-GEO-002-v1.7.0.tar.gz` |
| Archive SHA-256 | `b2a875f1452ec6eed3fff4070e7856bee1c4e6c8d0b94b00b3293f095ccdaf1d` |
| Size / sidecar | 284,423 bytes / 92-byte matching `.sha256` |
| Release identity | `9032af310c69d0a644a5835ed4b3fa04edb791f8e3a476fdbca9348146fa4141` |
| Manifest | schema v2, 1.7.0, **96 members** |
| Internal checksums | `SHA256SUMS` 97 entries verified; `BUNDLE_INVENTORY.tsv` 97 entries |
| Determinism | two clean builds (`dist-g6-a`, `dist-g6-b`) byte-identical; a clean rebuild from the final evidence-document tree also produced `b2a875f1…` |

The vendor projection now records the route guard and complete-cardinality
patch:

```text
58 files
SHA-256 f3943d559cec39ef58b7cd3b2d20f895c46d1cce76afee81b6d55f76e72009b5
```

`runtime_preflight.validate_projection()` returns PASS. This is explicitly a
local controlled patch, not unchanged upstream source.

## Tests actually run

| Area | Result |
|---|---|
| Full Python suite | **190 tests OK** |
| `tests/test_stage_g_security.py` | **12/12 OK**, including cardinality cases |
| `tests/test_stage_g_route_security.py` | **2/2 OK** real Nextflow route block; valid FTP SE/PE; missing and Aspera-only fail before tasks |
| `tests/test_stage_g_nextflow_security.py` | **1/1 OK** shell boundary |
| R offline tests | **4/4 exit 0** |
| Installed zero-read entry | GSE169501 **24 SRRs / 48 objects**, GSE249588 **6/6**, GSE294794 **16/32**; `read_file_transfers_authorized=0`; GSE169501 24/24 science fields equal accepted r9 |

## Science and history invariance

```text
python/geo_eligibility.py
93f88bec2e171ce2ab519b6025e5681d2c0413d368890dd7d1b4504db4652348
```

- `git diff <G6-baseline>..HEAD -- python/geo_eligibility.py validation/stage_f` is empty;
- no frozen reference/cohort or Stage F machine evidence changed;
- no 2,000-GSE rerun and no reads transfer;
- Current Formal remains v1.6.2.

## Lifecycle

- Fresh install from final candidate: `INSTALLED`; `--version` 1.7.0;
  `--help`/`--doctor` pass; 96 members.
- Official v1.6.2 → v1.7.0: `UPGRADED`; identity `418bcce1…` → `9032af31…`;
  only 1.7.0 retained; user sentinel preserved.
- Identical archive: `NOOP`.
- Same-version pre-closure identity: `SAME_VERSION_IDENTITY_CONFLICT`.
- Corrupted archive: `ARCHIVE_CHECKSUM_MISMATCH`.
- `--maintain` offline: exit 0, projection PASS, upstream `UNAVAILABLE` /
  `NOT_RUN`, no activation.
- Uninstall cancel/confirm: `UNINSTALL_CANCELLED` / `UNINSTALLED`; user data
  preserved.
- Active user installation was not modified.

## Remaining status

- The previous P1-1/P1-2 fixes remain in place and passed re-review.
- The new P0 route bypass and P1 cardinality gap are fixed with source and
  offline Nextflow evidence.
- No new scientific classification change was made.
- No known open release-blocking P0/P1 remains in the corrected boundaries;
  independent ChatGPT re-review must confirm this against the actual remote
  diff before any Owner Release-GO.
- P2 technical debt remains deliberately unchanged: stale internal
  `RULE_VERSION` label in accepted r12 science, frozen Stage-F terminology, and
  the large `classify_task()` implementation.
