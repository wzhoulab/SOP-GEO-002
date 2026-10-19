# SOP-GEO-002 Current Formal

**Current Formal: SOP-GEO-002 v1.7.0**

This file is the source-repository currentness record. It is a post-release
closeout record and is **not** part of the immutable v1.7.0 tag/package. The
release source/tag does not include this post-release currentness commit; the
published asset bytes are unchanged by it. Subsequent documentation-only
currentness commits may advance main without changing the immutable tag or
published asset bytes.

| Item | Value |
|---|---|
| Formal release | SOP-GEO-002 v1.7.0 |
| GitHub Release | https://github.com/wzhoulab/SOP-GEO-002/releases/tag/v1.7.0 |
| Release tag | `v1.7.0` (annotated tag object `ea6ad14a44768d6b6b771467d19b496bd5bb25ce`) |
| Tag / release source commit | `107409493eb99c2e44347cfce44057e587df100a` |
| Release source tree | `30da612b7f8c42b952264856147b91488fe660cb` |
| Post-release currentness began at | `3ecfc8300ae091f4ba52e73a47fce404d6d1cd31` |
| Post-release currentness base tree | `7afbd870afe7b6640a65fe9fc0458b09234f4dfc` |
| Archive asset | `SOP-GEO-002-v1.7.0.tar.gz` |
| Archive SHA-256 | `dfa00464060ea0939be6b106f74bdc26d7f16158b04be57312d86557f0c1f837` |
| Sidecar | `SOP-GEO-002-v1.7.0.tar.gz.sha256` (92 bytes) |
| Release identity | `f792c304f2d5818100707fc6312ff008a3b88692305d4d1dad136754110d8d93` |
| Scientific engine | `python/geo_eligibility.py` SHA-256 `93f88bec2e171ce2ab519b6025e5681d2c0413d368890dd7d1b4504db4652348` (Stage F r12) |
| Platform qualification | WSL2 x86_64 positively qualified for v1.7.0 changed science |
| Native macOS arm64 v1.7.0 | Not yet tested or requalified; compatibility unknown; pending qualification, not a platform-defect or withdrawal determination |
| Historical release | v1.6.2 remains an immutable historical release; its native macOS arm64 qualification applies only to that exact historical payload |

## Consumer readback

The published Release assets were downloaded through the authenticated GitHub
Release route (the repository is private), checked against the downloaded
sidecar and internal `SHA256SUMS`, and verified for the v2 manifest (96
members), release identity and Stage F r12 science hash. Fresh install,
`--version`/`--help`/`--doctor`, v1.6.2→v1.7.0 upgrade, NOOP/conflict/corruption
refusal, uninstall/data preservation and a zero-read installed-entry smoke were
performed in isolated HOMEs. See the G7 qualification record and Issue #42
closeout for exact observations.

## Authority

The GitHub Release record and this source closeout are the currentness
authority. The packaged README remains version-specific and time-stable; it
does not declare its own current status. Historical tags, assets and validation
evidence remain immutable.
