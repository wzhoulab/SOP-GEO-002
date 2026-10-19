# v1.7.0 G7 BENEDICT compliance record

**Status:** local G7 release-preparation audit; not a Formal release or Current
Formal transition. Current Formal remains **v1.6.2** until authorized
publication and consumer readback. BENEDICT specification v1.0; adopted suite
commit `3081ead99eb349053aca5753caf92fc9a294c239`; current inspected BENEDICT
tree `bdc993d624fc052fb144f04f9a4b08cbd2f03c2b`.

## SemVer basis and Owner decision (Issue A §6.4)

`VERSION=1.7.0` is the **Owner-selected aggregate target** and G7 does not
renumber or change it. The accepted content contains two different kinds of
change:

- contract-preserving scientific defect repairs (end-tag, strand, special-assay
  boundaries, Input handling and the other accepted Stage E/F corrections),
  which Issue A §6.4 ordinarily treats as a **patch**-level correction; and
- expanded current-member recognition and special-assay handling, which may be
  a backward-compatible **user-facing capability** and could support a minor
  release.

The aggregate **minor** interpretation is therefore a release-governance
decision that requires explicit Owner confirmation before tagging. This audit
does **not** claim that the defect-repair descriptions alone prove minor
semantics, and it does not silently renumber the product. If the Owner decides
the aggregate impact is patch-only, the version target must be revisited by the
Owner; G7 cannot resolve that here.

## Default composition responsibilities

| Responsibility | Result | Evidence / limitation |
|---|---|---|
| `AGENTS.md` | **PASS** | One root instruction file; current R engine corrected to `SOP_GEO_002_v1.7.0.R`; Issue #42/G7 boundary and release permissions recorded. |
| `README.md` | **PASS** | Durable, time-stable v1.7.0 Quick Start/install/upgrade; explicit Development Source / Qualified Candidate / Formal Release / Current Formal distinction; currentness delegated to the official release record, with the prepublication fact in the source-side qualification record. |
| `VERSION` | **PASS** | `VERSION` is `1.7.0`; lifecycle/build derives version from it; installed `--version` tested as `1.7.0`; source version is not represented as published Current Formal. |
| `CHANGELOG.md` | **PASS** | v1.7.0 changes, security closures, validation organization and SemVer rationale are recorded; historical v1.6.2 entries retained. |
| Formal command and main engine | **PASS** | `bin/SOP-GEO-002` is the installed command; `SOP_GEO_002_v1.7.0.R` and `python/geo_eligibility.py` are the identifiable engine paths. |
| `lifecycle/lifecycle.py` | **PASS** | Single maintained lifecycle; build script maps it to bundle/install locations; fresh install, upgrade, NOOP/conflict/corrupt and uninstall were exercised in isolated HOMEs. |
| `docs/` | **PASS** | Scientific contract, installation/runtime, architecture, discovery, identity, delivery and handoff documents; v1.7.0 changed-science platform boundary is explicit. |
| `config/` | **PASS** | `product_dependencies.tsv` and runtime declarations present; controlled fetchngs inventory/provenance and route override are current. |
| `tests/` | **PASS** | Repeatable Python/R tests including security, route, scientific closure, delivery and lifecycle; actual runs recorded in G7 handoff. |
| `validation/` | **PASS** | Version-first v1.6.1/v1.6.2/v1.7.0 entries, legacy v1.5.0/v1.5.1/v1.6.0 entries, canonical frozen assets, relocation ledger and pre/post inventories. |
| `scripts/` | **PASS** | `scripts/build_release_bundle.sh` documents the exact deterministic build invocation; no parallel lifecycle implementation. |
| `.gitignore` | **PASS** | Caches/build residue ignored; selected evidence remains tracked; no raw/private data added. |

## Support-version relationship

v1.6.2 native macOS arm64 is a **historical qualification for the unchanged
v1.6.2 payload**. The v1.7.0 changed scientific module was qualified only on
**WSL2 x86_64**. The v1.7.0 package therefore does not make a positive native
macOS arm64 changed-science claim. The v1.6.2 macOS support record remains
available for that historical release and its unchanged scope; it is not
forward compatibility evidence for the v1.7.0 changed science.

## Applicable specification checks

| Section / topic | Result | Evidence / limitation |
|---|---|---|
| Issue A §§3.3–3.5 authority, identity, status, evidence | **PASS** | Version association, measured installed program, correction candidate and release edition are separated in `validation/README.md` and version entries; Stage F acceptance is overlaid without rewriting. |
| Issue A §6.3 Current / Candidate / Formal | **PASS** | README uses time-stable version-specific instructions and delegates currentness to the release record; source-only G7 record retains the prepublication Current Formal fact. |
| Issue A §6.4 SemVer | **GAP / Owner decision** | 1.7.0 is the Owner-selected target; contract-preserving repairs are patch-like while expanded recognition may be minor-like. Explicit Owner confirmation of the aggregate-minor interpretation is required before tagging; no renumbering in G7. |
| Issue A §6.5–6.6 version/support/evidence boundaries | **PASS** | Historical identities and support line preserved; new evidence is associated with actual installed version. |
| Issue A §7.6 Formal release / stable use | **PASS (local preparation)** | Release sequence, candidate freeze, immutable tag/asset rules and postpublication readback are documented; publication itself is N/A and still gated. |
| Issue B §§7.2–7.9 verification, evidence, acceptance handoff | **PASS** | Impact-proportional tests, frozen hash checks, explicit local vs independent review limits, acceptance references; no 2,000-GSE rerun for documentation-only G7. |
| Issue B §§8.2–8.3 pre-release audit/candidate freeze | **PASS** | Candidate built from committed tree; two clean builds, archive SHA/identity/manifest; earlier candidates retained as history. |
| Issue B §§8.4–8.5 source/tag/asset/Current designation | **GAP / N/A before publication** | No tag, asset upload, remote readback or Current Formal promotion has occurred; authorized release sequence is documented but not executed. |
| Issue B §§8.6–8.7 history, availability, consumer path | **GAP / pending release** | Local isolated install/upgrade verified; consumer download path cannot be verified before publication. |
| Issue B §§8.8–8.9 stable use, correction, withdrawal | **PASS** | G6 P0/P1 corrections are a distinct candidate lineage; no in-place mutation of published assets; limitations retained. |
| Issue B §§9.2–9.3 consumer documentation / Quick Start | **PASS** | Version-specific Quick Start, install, upgrade, `--help`/`--version`, result interpretation and help route. |
| Issue B §9.4 scientific description / Methods | **PASS** | README scientific boundary; generated Run README remains separate; no new Methods claims in G7. |
| Issue B §§9.5–9.6 views/comments | **PASS** | Human version entries, machine records and diagnostic/raw references separated; existing teaching comments retained. |
| Issue B §§9.7–9.9 CHANGELOG, package, consistency | **PASS** | CHANGELOG/release status/identity/support reconciled; docs links checked; validation/ is not bundled runtime payload. |
| Issue C optional evidence/release records | **PASS / N/A** | Existing Stage/Issue/machine records and version entries are reused; no universal schema or duplicate record system created. |
| Guarantee of independent remote archive byte verification | **N/A at G7 handoff** | The GitHub-only reviewer cannot fetch/verify the local archive; G7 reports local deterministic build identity and defers independent readback to the authorized release procedure. |

## Remaining gaps before Release-GO

1. Independent ChatGPT review of the G7 remote diff, moved files, documentation
   and candidate identity.
2. Owner explicit confirmation of the aggregate-minor version interpretation
   (or an authorized decision to revisit the target) before tagging.
3. Postpublication tag/asset creation, consumer download, archive SHA-256,
   manifest/identity and isolated install/upgrade readback.
4. Only after successful consumer verification: Current Formal promotion and
   Issue #41/#42 closure. These are outside this local G7 scope.

This record is a compliance **audit**, not a universal conformity claim and
not an approval to publish.
