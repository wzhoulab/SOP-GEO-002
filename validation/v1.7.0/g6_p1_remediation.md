# G6 P1 security remediation — Stage G

**Status:** local remediation complete; remote review branch updated; waiting for
independent ChatGPT re-review and Owner Release-GO. **Current Formal remains
v1.6.2.** This is not a publication, tag, release, merge or Current Formal
transition.

## Review basis

The independent G6 review is Issue #41 comment
[#6257555592](https://github.com/wzhoulab/SOP-GEO-002/issues/41#issuecomment-6257555592).
It reviewed `review/v1.7.0-stage-g` at commit
`035f3ef8436179cd7862efa21e48be640b23d9fe`, tree
`3924d9c44c22f9144ccd660cbc7f2ccc547ac7d3` and reported two P1 conditional
security boundaries. Both were independently reproduced and fixed in this
remediation.

## P1-1 — external ENA URL at the real download command

**Risk confirmed.** ENA `fastq_ftp` flowed through
`sra_runinfo_to_ftp.py` into `meta.fastq_1/fastq_2` and then into the Nextflow
FTP task. The upstream task interpolated the value unquoted into the Bash
`wget` command. Because full execution refetches metadata, a preflight
comparison alone could not sanitize the later value.

**Fix:**

- `vendor/fetchngs-1.13.0/bin/sra_runinfo_to_ftp.py` now validates and
  normalizes every full-execution URL against the fixed
  `ftp.sra.ebi.ac.uk` HTTPS host and `/vol1/` `.fastq.gz` grammar. It rejects
  control/whitespace characters, unexpected hosts, ports/userinfo, query or
  fragment, unsafe path components, inconsistent mate suffixes, invalid run or
  experiment accessions and invalid MD5 values. Validation replaces `assert`,
  and validated fields are assigned after metadata, so a metadata column named
  `fastq_1`/`fastq_2` cannot override them.
- `vendor/fetchngs-1.13.0/modules/local/sra_fastq_ftp/main.nf` single-quotes
  every external value used by the task, validates the final URL host/path,
  run identifier and MD5 in Bash, passes the URL after `--`, and preserves
  SINGLE/PAIRED filenames, mate relationships and `md5sum -c`.
- `config/fetchngs_projection_inventory.tsv` and
  `config/fetchngs_provenance.tsv` were updated for the local security patch.
  Current controlled projection hash:
  `ec92e1ddef50b0699d7ee5cb80b3990945d7e99730392723012a96e2aa3d4bc6`
  (58 files). This is explicitly a local patch, not unchanged upstream code.

**Before:** external URL text was an unquoted shell argument; a value such as
`.../x.fastq.gz$(touch ...)` could reach shell command substitution.
**After:** the value is a literal single-quoted argument, must satisfy the
fixed ENA grammar, and is rejected before `wget` if it does not.

## P1-2 — optional maintenance archive extraction

**Risk confirmed.** `python/maintenance.py::_safe_extract()` rejected traversal,
symlinks and hardlinks but did not reject absolute member names or special
types before `extractall`. Python 3.11+ is supported and can retain older
`extractall` defaults, so the code now does not rely on interpreter defaults.

**Fix:** the maintenance extractor now:

- requires exactly one archive root;
- rejects absolute paths, `..`, `.`, backslashes, control characters and
  duplicate member names;
- accepts only regular files and directories;
- rejects symlinks, hardlinks, character/block devices and FIFOs;
- verifies each resolved destination stays beneath the maintenance workspace;
- creates only parent directories and regular files manually, preserving safe
  permission bits, rather than calling `extractall`.

The Formal lifecycle extractor was not changed; it already has its own
independent archive safety checks. The maintenance path remains non-activating
and cannot replace the installed product.

## Tests and qualification actually run

| Area | Result |
|---|---|
| Python full suite (`python3 -m unittest discover -s tests -p 'test_*.py'`) | **187 tests OK** |
| New security unit tests (`tests/test_stage_g_security.py`) | **11/11 OK**: valid SE/PE, unsafe shell metacharacters, command substitution, unexpected hosts/paths, metadata override, refetch drift, malicious tar types and valid archive |
| L2 real Nextflow boundary (`tests/test_stage_g_nextflow_security.py`) | **1/1 OK**: actual `.command.sh` generation for valid SE/PE and malicious `$(...)` URL; fake `wget`; no reads; malicious URL rejected before wget; no sentinel created |
| R offline tests | 4/4 exit 0 (`test_geo_discovery_offline.R`, `test_stage_a_roster.R`, `test_stage_c_r_dispatch.R`, `test_v07_launcher.R`) |
| Installed focused entry | GSE169501 exit 0, preflight PASS, **24 approved SRRs / 48 expected objects**, `read_file_transfers_authorized=0`; compiled 24/24 member science fields matched accepted r9 (only source-availability reason-code drift). GSE249588 exit 0, **6 SRRs / 6 objects**, zero reads. GSE294794 exit 0, **16 SRRs / 32 objects**, zero reads. These three were rerun with the post-P1 candidate. GSE194172 remains the earlier pre-P1 identity/source stop. |
| Fresh install | `INSTALLED`; `--version` `1.7.0`; `--help` and `--doctor` pass; manifest 96 members |
| v1.6.2 → v1.7.0 | `UPGRADED`; identity `418bcce1…` → `c070b290…`; only 1.7.0 release retained; user sentinel preserved |
| Identical archive | `NOOP` |
| Same version, pre-P1 identity | `SAME_VERSION_IDENTITY_CONFLICT` |
| Corrupted archive | `ARCHIVE_CHECKSUM_MISMATCH` |
| Maintenance offline | `--maintain` exit 0; current projection PASS; upstream `UNAVAILABLE` / `NOT_RUN`; no activation |
| Uninstall | cancel `N` → `UNINSTALL_CANCELLED`; confirm `Y` → `UNINSTALLED`; user data preserved |

The tests do not download FASTQ or other reads. Python 3.13 was the execution
interpreter; the extractor uses only Python 3.11-supported APIs and explicit
member checks, not version-dependent `extractall` filters.

## Final prepared candidate

| Item | Value |
|---|---|
| Source branch | `review/v1.7.0-stage-g` |
| Remediation source commit | `87856e10ff7c8a1c27e2c6c48e9d31af663ef1ec` (candidate archive builds from this committed tree; the later evidence-doc commit does not change bundled bytes) |
| Archive | `SOP-GEO-002-v1.7.0.tar.gz` |
| Archive SHA-256 | `ac61e78136106e240486ae17c4b295b06d46a55e4574cb80ccd5863ecc3f486d` |
| Size / sidecar | 283,507 bytes / 92-byte matching `.sha256` |
| Portable release identity | `c070b29046906ad6f5040df4204599e20acbbc568deb0cb51737d6fd2900970a` |
| Manifest | schema v2, version 1.7.0, **96 members** |
| Internal ledgers | `SHA256SUMS` 97 entries verified; `BUNDLE_INVENTORY.tsv` 97 entries |
| Determinism | two clean builds (`dist-p1-a`, `dist-p1-b`) byte-identical |

The accepted scientific module remains byte-identical to Stage F r12:

```text
python/geo_eligibility.py
93f88bec2e171ce2ab519b6025e5681d2c0413d368890dd7d1b4504db4652348
```

No Stage F JSON/TSV, frozen reference/cohort or released v1.6.2 asset was
modified. The changed bundle members relative to the pre-P1 Stage G candidate
(`fbb422b8…`) are user documentation, the two vendor security files, the
projection inventory/provenance, and `python/maintenance.py`; the r12 science,
R engine, identity/delivery/pretransfer modules and all other runtime members
are unchanged.

## Next independent-review focus

The re-review should inspect the actual remote diff in
`vendor/fetchngs-1.13.0/bin/sra_runinfo_to_ftp.py`,
`vendor/fetchngs-1.13.0/modules/local/sra_fastq_ftp/main.nf`,
`config/fetchngs_projection_inventory.tsv`,
`config/fetchngs_provenance.tsv`, `python/maintenance.py` and the two new
security test files, then confirm `python/geo_eligibility.py` remains
`93f88bec…` and no Stage F frozen evidence changed.

## P2 technical debt (not changed)

- `python/geo_eligibility.py` retains the stale internal label
  `geo002-stage-a-development`; it is not changed because the accepted r12
  scientific module must remain byte-identical.
- `validation/stage_f/stage_f_summary.json` retains the accepted key
  `candidate_new_false_exclusion=217`; it is a frozen machine field and is
  clarified only in Stage-G navigation, not rewritten.
- `classify_task()` remains large; optional future refactoring is not a release
  gate and is not performed here.

## Remaining release gate

No new P0 was identified in this remediation. The two P1 findings are fixed
with offline tests and focused installed evidence. The final candidate still
requires independent ChatGPT re-review of the actual remote diff and the
Owner’s explicit Release-GO. Issue #41 stays OPEN; Current Formal stays v1.6.2.
