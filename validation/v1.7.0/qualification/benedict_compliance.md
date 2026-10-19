# v1.7.0 G7 BENEDICT compliance record

**Status:** v1.7.0 Formal publication and authenticated consumer readback
completed; Current Formal is v1.7.0. Owner Release-GO
[#6259813983](https://github.com/wzhoulab/SOP-GEO-002/issues/42#issuecomment-6259813983);
independent G7 source review PASS
[#6259677059](https://github.com/wzhoulab/SOP-GEO-002/issues/42#issuecomment-6259677059).
BENEDICT specification v1.0; adopted suite
commit `3081ead99eb349053aca5753caf92fc9a294c239`; current inspected BENEDICT
tree `bdc993d624fc052fb144f04f9a4b08cbd2f03c2b`.

## SemVer basis and Owner decision (Issue A §6.4)

`VERSION=1.7.0` is the **Owner-confirmed aggregate-minor** target
([Owner Release-GO #6259813983](https://github.com/wzhoulab/SOP-GEO-002/issues/42#issuecomment-6259813983)).
The Owner took responsibility for the aggregate version-governance decision:

- the accepted package combines contract-preserving scientific defect repairs,
  which individually are patch-like, with materially expanded backward-
  compatible current-member/mixed-assay handling and ordinary Input positive
  workflows, which the Owner determined to be aggregate user-facing capability
  within the unchanged three-axis contract; and
- the version is not renumbered, and no new top-level assay contract is claimed
  solely from improved benchmark metrics.

This closes the earlier `GAP / Owner decision`. The exact version remains
1.7.0 and no tag/asset existed at the decision time.

## Support-version relationship

v1.6.2 native macOS arm64 is a **historical qualification for the exact
unchanged v1.6.2 payload**. The v1.7.0 changed scientific module is positively
qualified only on **WSL2 x86_64**. Native macOS arm64 for v1.7.0 is **not yet
tested or requalified; compatibility is unknown**. This records a pending qualification, not a macOS platform-defect or
withdrawal determination. The v1.6.2
macOS support record remains available for that historical release and its
unchanged scope; it is not forward compatibility evidence for v1.7.0 changed
science.

## Applicable specification checks

| Section / topic | Result | Evidence / limitation |
|---|---|---|
| Issue A §§3.3–3.5 authority, identity, status, evidence | **PASS** | Version association, measured installed program, correction candidate and release edition are separated in `validation/README.md` and version entries; Stage F acceptance is overlaid without rewriting. |
| Issue A §6.3 Current / Candidate / Formal | **PASS** | README uses time-stable version-specific instructions and delegates currentness to the release record; source-only G7 record retains the prepublication Current Formal fact. |
| Issue A §6.4 SemVer | **PASS — Owner decision** | Owner confirmed 1.7.0 aggregate-minor at #6259813983: backward-compatible expanded current-member/mixed-assay and ordinary-Input handling plus contract-preserving repairs, unchanged three-axis contract; no renumbering. |
| Issue A §6.5–6.6 version/support/evidence boundaries | **PASS** | Historical identities and support line preserved; new evidence is associated with actual installed version. |
| Issue A §7.6 Formal release / stable use | **PASS (local preparation)** | Release sequence, candidate freeze, immutable tag/asset rules and postpublication readback are documented; publication itself is N/A and still gated. |
| Issue B §§7.2–7.9 verification, evidence, acceptance handoff | **PASS** | Impact-proportional tests, frozen hash checks, explicit local vs independent review limits, acceptance references; no 2,000-GSE rerun for documentation-only G7. |
| Issue B §§8.2–8.3 pre-release audit/candidate freeze | **PASS** | Candidate built from committed tree; two clean builds, archive SHA/identity/manifest; earlier candidates retained as history. |
| Issue B §§8.4–8.5 source/tag/asset/Current designation | **PASS** | Immutable `v1.7.0` tag (tag object `ea6ad14…`) targets release source `1074094…`/tree `30da612…`; GitHub Release assets were published and read back; the post-release currentness commit `3ecfc83…` does not change tag or asset bytes; Current Formal is v1.7.0. |
| Issue B §§8.6–8.7 history, availability, consumer path | **PASS** | Authenticated GitHub Release download of both assets, SHA-256/manifest/identity, fresh install and v1.6.2→v1.7.0 upgrade were verified; v1.6.2 history remains immutable. |
| Issue B §§8.8–8.9 stable use, correction, withdrawal | **PASS** | G6 P0/P1 corrections are a distinct candidate lineage; no in-place mutation of published assets; limitations retained. |
| Issue B §§9.2–9.3 consumer documentation / Quick Start | **PASS** | Version-specific Quick Start, install, upgrade, `--help`/`--version`, result interpretation and help route. |
| Issue B §9.4 scientific description / Methods | **PASS** | README scientific boundary; generated Run README remains separate; no new Methods claims in G7. |
| Issue B §§9.5–9.6 views/comments | **PASS** | Human version entries, machine records and diagnostic/raw references separated; existing teaching comments retained. |
| Issue B §§9.7–9.9 CHANGELOG, package, consistency | **PASS** | CHANGELOG/release status/identity/support reconciled; docs links checked; validation/ is not bundled runtime payload. |
| Issue C optional evidence/release records | **PASS / N/A** | Existing Stage/Issue/machine records and version entries are reused; no universal schema or duplicate record system created. |
| Guarantee of independent remote archive byte verification | **N/A at G7 handoff** | The GitHub-only reviewer cannot fetch/verify the local archive; G7 reports local deterministic build identity and defers independent readback to the authorized release procedure. |

## Remaining gaps before Release-GO

No open G7 publication gap remains. Future maintenance or capability work
requires a new authorized boundary and must preserve the v1.7.0 tag/assets,
consumer evidence and accepted science. Issue #41/#42 are the Stage closeout
records.

This record is a compliance **audit**, not a universal conformity claim and
not an approval to publish.
