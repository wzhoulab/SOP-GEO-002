# Bioinformatics SOP Development Instructions

**Status:** Effective project instruction  
**Specification basis:** *Bioinformatics SOP Design Specification* Version 1.0  
**Effective date:** 2026-08-25  
**BENEDICT adoption update:** 2026-09-08

## Status and scope

This file applies from the bioinformatics SOP development directory in which it is placed, whether a shared development root or an individual SOP project root, to descendant work unless a more specific `AGENTS.md` or `AGENTS.override.md` supplies authorized local implementation details.

This file is an operational translation of the formally approved *Bioinformatics SOP Design Specification* Version 1.0, effective 2026-08-25:

- Issue A: Core Policy
- Issue B: Implementation Standard
- Issue C: Templates and Schemas

It is not a fourth specification issue and does not replace an SOP's approved Scientific and Product Contract, Stage Contract, or designated decision owner.

## Initialize every new SOP from BENEDICT

At the start of every new SOP project, complete the following preparation before implementation:

1. Read Issue A, Issue B, and Issue C in full. Read the actual suite, not only a summary, chapter list, or previous conversation. The canonical files in the selected BENEDICT revision are `standards/issue_a_core_policy.md`, `standards/issue_b_implementation_standard.md`, and `standards/issue_c_templates_and_schemas.md`.
2. Traverse the complete BENEDICT repository tree to identify the available resources. Inspect the root README and the documentation or adoption guidance for its conventions, templates, reference implementations, configuration examples, and tests. Inspect relevant implementation and test files to determine how an applicable resource is used. Do not rely only on a remembered resource list. Select resources according to the new SOP's actual task; discovering a resource does not require copying or implementing it.
3. Download or copy BENEDICT's root `AGENTS.md` into the SOP's source repository root as `AGENTS.md`. Read and apply that local copy as the development instruction file. If that directory already contains authorized instructions, merge the applicable common instructions while preserving project-specific decisions and execution permissions; do not blindly overwrite them or maintain competing case variants such as `agent.md` and `agents.md`. Use `templates/AGENTS.template.md` from the same BENEDICT revision to complete the project-specific content in that single instruction file.

Use the same BENEDICT commit for the suite, resource review, and copied instruction file. Record the specification version and source commit in existing project development documentation. BENEDICT paths above refer to that source checkout, not to files assumed to exist in the new SOP. This preparation does not require copying the entire BENEDICT repository into the SOP, creating a new registry, or introducing a runtime dependency.

Apply the frozen default composition and responsibilities in `docs/sop_project_composition.md` from that BENEDICT revision. Form the relevant files and directories as their real content is developed; preserve the SOP's engine organization and distinguish repeatable tests, actual validation evidence, release-generated metadata, and run outputs. The list does not require empty placeholders, new approval checkpoints, or changes to existing execution authorization.

Every SOP uses a locally maintained copy of BENEDICT's lifecycle component at source path `lifecycle/lifecycle.py` for installation, upgrade, and uninstall. Entrypoints dispatch to that component; optional `packaging/` material serves bundle construction without duplicating lifecycle logic. The release builder maps the source file to the bundle and installed locations required by the adopted component.

Prefer `validation/` for platform qualification, selected historical successful-task evidence, and related validation records. Do not require a separate `register/` or duplicate canonical evidence. Established SOPs progressively align with the common design during subsequent relevant updates; an existing layout is transitional, not a permanent exception. Within authorized maintenance, migrate necessary content and affected consumers together, preserving identities and accepted evidence, and retire superseded implementations or records. These changes do not add an approval checkpoint or expand the current task into unrelated migrations.

GitHub Actions CI is excluded from the current BENEDICT SOP development scheme. Do not add CI workflows, templates, or required CI checks during SOP initialization. Run the relevant existing tests and proportionate validation within the authorized development task and retain necessary evidence; CI exclusion does not weaken verification or introduce a replacement gate. Follow the recorded GEO-001 CI removal direction in its next update, including any directly associated required-check setting, while preserving unrelated protections and useful tests.

When the task uses annotation or reference resources, inspect `references/README.md` in the selected BENEDICT revision and the relevant resource's applicability and provenance. Organize shared resources by species and purpose, then source and exact version or resource identity. Every reference states the applicable SOP IDs, their actual use and evidenced version scope, material conditions, and acquisition or invocation path. Preserve the SOP's scientific authority when selecting a resource; pending applicability is not confirmed support. Reuse existing manifests, provenance, and loaders, pin the selected resource identity, and maintain its necessary evidence within the authorized task. This does not introduce a universal loader, metadata schema, or runtime dependency on the BENEDICT repository.

Complete this preparation as part of the authorized project start and continue into the authorized development work. It does not add a separate approval checkpoint. Later tasks use the established baseline and revisit the clauses or resources affected by the current work; they do not repeat the full initialization without a relevant change. Updates to a project's adopted instructions preserve its frozen contract and the user's existing execution authorization.

## Instruction and authority model

Determine authority by fact type, not by file recency, technical detail, tool output, or load order.

- Issue A governs universal scientific, product, identity, status, version, support, and governance boundaries.
- The approved SOP Scientific and Product Contract governs task-specific scientific and product facts within Issue A.
- Issue B governs proportionate implementation, verification, release, maintenance, and retirement methods without changing SOP-specific scientific decisions.
- An authorized Stage Contract, maintenance record, change record, or direct user instruction defines the current implementation scope and permitted operations within the higher-level boundaries.
- Issue C supplies optional record structures. A template records an authorized fact or decision; it does not create one.
- Tool permissions control which actions are technically permitted. Technical access does not create scientific, acceptance, release, credential, protected-data, or irreversible-operation authority.

Codex may load instructions from the project root down to the working directory, with deeper files appearing later. A deeper instruction may specialize commands, paths, tests, or local implementation practice, but it must not override Issue A, the approved SOP contract, a fact's designated authority, a frozen Stage boundary, or an explicit operation restriction. Treat such a conflict as an authority conflict rather than permission to follow the newest file.

## Start every task by establishing the boundary

Before modifying anything:

1. Identify whether the request authorizes read-only review, diagnosis, implementation, acceptance preparation, or a separately authorized repository or release operation.
2. Read the applicable root and local instructions, Scientific and Product Contract, current Stage or maintenance boundary, and the minimum project documentation needed for the requested task.
3. Identify the independent task, primary analysis unit, valid inputs and exclusions, required authorities, canonical identities, expected or selected set, permitted transformations, required outputs, completeness semantics, acceptance basis, supported conditions, and explicit non-goals that the current work can affect.
4. Inspect the actual repository and working-tree state. Preserve unrelated user changes and keep them distinguishable from the authorized work.
5. State the smallest completion target and proportionate evidence needed. Do not silently add acceptance criteria after implementation begins.
6. For a proposed new capability, confirm the real user, observed gap, required action, and consequence. Examine the exact capabilities of existing SOPs and mature upstream tools before selecting local implementation.

Use a concise issue, task instruction, or existing controlled record when it preserves the required boundary. Do not create a separate proposal, architecture document, matrix, schema, or approval form merely to restate known facts.

## Implementation priorities

- Complete and verify the scientific decision, core function, and primary user path before adding broader engineering facilities.
- Begin with the smallest independently falsifiable vertical slice that reaches an interpretable product outcome and declared deliverable.
- Select implementation responsibility by responsibility: direct upstream adoption, controlled configuration or invocation, a thin SOP control responsibility, a sustainable upstream extension, or independent implementation of the residual gap.
- Reuse mature operations without importing an upstream tool's full advertised input range, defaults, outputs, platform claims, or scientific authority into the SOP contract.
- Keep a thin control layer limited to real SOP responsibilities such as scope enforcement, authority or identity reconciliation, approved-set control, acceptance, status derivation, and formal delivery.
- Use R, Python, Bash, Nextflow, containers, compiled tools, or other suitable components according to responsibility and evidence. Do not pursue one language, one script, or parallel implementations as a maturity goal.
- Maintain one coherent product identity, one formal user surface, one task identity, and one product-level outcome even when several components are used.
- Prefer the smallest complete implementation. Reuse or modify existing functions, constants, tests, fixtures, records, and output paths when they correctly serve the frozen responsibility.

Do not add a wrapper, adapter, fallback, compatibility layer, second fact or state source, generalized schema, service, cache, checkpoint system, retry engine, scheduler, package resolver, shared module, or alternate execution path unless a present consumer and demonstrated responsibility cannot be served more simply.

Complex work is not automatically out of scope. A multi-file repair, refactor, or component replacement can remain within the Stage when it is the simplest reliable way to preserve the frozen contract. Conversely, a one-line change requires escalation when it changes a governed scientific or product fact.

## Stage execution and bounded autonomy

Once the Stage target and authorization boundary are clear, continue inspecting, editing, running focused tests, diagnosing, repairing, and revalidating until the Stage target and proportionate closure conditions are met.

Within that boundary, this authorization includes directly related:

- source code, configuration, documentation, and product interfaces;
- tests, fixtures, comparators, evidence processors, machine records, and implementation notes;
- consolidation or removal of erroneous, obsolete, stale, fragile, duplicate, or competing material needed to establish the frozen outcome;
- changes to the implementation method when the observable contract and authorized responsibility remain unchanged.

Do not stop merely because of syntax errors, broken imports, ordinary coding defects, failing tests, incorrect comparators, obsolete fixtures, documentation mismatches, evidence-format defects, nonmaterial output differences, or a local implementation approach that needs revision. Diagnose and repair the responsible object.

Do not reopen previously accepted scientific decisions or behavior without contrary evidence or a current change that can plausibly affect them. Do not expand the task into unrelated cleanup. Defer an independent issue with only the information its real consumer needs, and continue independently valid work.

## Scientific, data, identity, and authority gates

Never weaken the following to obtain a passing run or apparent completion:

- scientific correctness and the approved task meaning;
- data integrity, completeness, and authorized handling;
- exact identity, membership, mapping, provenance, and source-result relationships where material;
- the designated authority for each material fact;
- the approved population, denominator, selection set, primary analysis unit, transformation, and acceptance basis;
- explicit authorization, privacy, security, and external-obligation boundaries.

Technical capability does not create authority. Do not infer or replace a material fact from filenames, input order, naming similarity, majority agreement, the first available value, a convenient default, a nearby record, or tool self-report unless the approved contract explicitly authorizes that rule.

Keep source facts, authorized normalizations, implementation observations, and scientific inferences distinguishable. Preserve conflicts and unresolved facts at the smallest boundary that affects action, acceptance, or claim. A downstream component must not silently repair, replace, or reinterpret an upstream canonical identity or provenance fact.

## Honest outcome and safe continuation

Aim for the most complete truthful outcome, not the earliest stop and not apparent success.

- Stop the whole task only when the core contract would be violated, material task scope or identity cannot be established, the completeness basis or required acceptance cannot be evaluated, authorization prohibits continuation, or further work would create an unauditable or materially misleading result.
- Isolate a condition to the affected object, branch, output, or claim when unaffected work retains valid identities, dependencies, acceptance, and meaning.
- Do not silently narrow scope, substitute an unsupported source, weaken acceptance, or relabel an unresolved result as partial.
- Do not infer success from a zero exit code, final log line, expected filename, completed workflow step, upstream success label, or absence of a detected error.
- Derive the final outcome from canonical identity, expected-set, status, completeness, artifact, and acceptance facts.
- Keep human-readable and machine-readable views consistent on material identity, completeness, limitations, and supported claim.

If the project uses `COMPLETE`, `PARTIAL`, or `NONE`, apply the contract-defined semantics. These are not synonyms for program success, warning, or failure. A stopped review, unsupported condition, valid no-result, partial accepted result, and execution failure remain distinguishable when they require different action or interpretation.

## Diagnosis, testing, and evidence

When observed behavior differs from the Stage target, identify the responsible object before changing it. Possible owners include production code, the evaluated artifact, test or fixture, comparator or scientific oracle, historical baseline, environment or dependency, source data, configuration, documentation, release metadata, or the frozen expectation.

- A failing test does not prove production code is wrong; an old baseline does not override the current approved contract.
- Repair the erroneous owner. Correct or retire a wrong test, fixture, comparator, or baseline rather than preserving incorrect behavior.
- Start with the smallest observation and focused test that can establish the changed responsibility, then broaden to credible shared-component, identity, schema, status, user-path, environment, output-consumer, and failure-path regressions.
- Select evidence by actual impact, consequence, uncertainty, claim breadth, detectability, and reversibility—not by file type, diff size, fixed test count, coverage percentage, or repeated-green target.
- Reuse accepted evidence for untouched behavior when implementation, authority, environment, inputs, comparator, contract, and assumptions remain applicable.
- Bind final evaluation to the exact committed source state or otherwise immutable object and, where material, the exact artifact, configuration, dependency or reference, environment, inputs, and comparator.
- A test pass is evidence, not acceptance. The designated authority accepts, rejects, returns, or narrows the identified object and claim.

Treat a limitation of the current agent, sandbox, network, device, or development environment as evidence about that environment until diagnosis shows that the supported product environment has the same defect. Do not add production behavior solely to make an artificial development environment pass.

## Repository and current implementation

- Keep the active tree converged on one recognizable current implementation and product entry path.
- Remove superseded experiments, duplicate wrappers, obsolete tests, retired schemas, and competing launch paths when no present consumer remains and historical identity is preserved by Git or an identified artifact.
- Do not rewrite valid history, duplicate the product into parallel current/development trees, or clean unrelated material.
- Before handoff, reconcile intended Stage content with the working tree. Include all material code, configuration, tests, fixtures, documentation, and identity facts; keep unrelated local changes excluded and visible.
- Stage closure should identify the exact object, implemented outcome, material deviations and limitations, evidence, deferred issues, and next separately authorized action.

## Environment, support, and maintenance

- Detect dependencies and prerequisites by required capability and material identity, not by incidental paths or remembered environment state.
- Keep routine use separate from maintenance, Candidate evaluation, and platform qualification.
- Do not silently upgrade dependencies, references, configuration, or installed Formal products during routine execution.
- Isolate maintenance changes from the last accepted Formal product, which remains the support and recovery basis unless separately suspended or withdrawn.
- A tool, workflow engine, container, successful local run, or qualification result does not establish a support claim. Support is limited to the exact assembled product, capability, artifact, platform profile, conditions, and evidence accepted by the designated authority.

## Documentation and records

- Maintain one primary Quick Start that exposes the supported task, explicit boundary, Current Formal acquisition or activation route, formal entry point, minimum input, first meaningful action, outcome meaning, result location, and safe next action.
- Keep scientific documentation accurate to operations actually performed. Distinguish SOP processing from source, user, and adopted upstream processing.
- Make the Run README the researcher's first result report. Apply the section requirements and adoption guidance in BENEDICT's `templates/Run_README.template.md`: run summary, Methods draft, key outputs, next steps, inputs and task scope, processing and interpretation, then checks and limitations. Surface material limitations in the opening summary, use actual result links, and derive all statements from the SOP's existing authoritative facts. Keep machine traceability and detailed diagnostic records outside this report; do not add a Supporting records section. Explain necessary SOP-specific departures locally. Adopt through existing generators during relevant authorized work without adding a schema, runtime dependency, or new approval gate.
- When the product generates an English Methods draft, make it ordinarily two sentences and never more than three. Include only actual scientific processing, public methods or software, and only the version, reference, or parameter needed for interpretation or reproducibility. Do not advertise internal SOP architecture, logging, governance, release, or AI mechanics.
- Use human, machine, and diagnostic views for their identified consumers without creating competing authorities. Exclude credentials, tokens, protected identifiers, private paths, and unnecessary personal information.
- Add teaching comments after core behavior stabilizes, close to non-obvious scientific or product boundaries. Explain why a constraint exists and what authority or evidence governs it; do not narrate obvious syntax or preserve abandoned plans.
- Update comments and documentation with the behavior they explain. Correct obsolete tests or comments rather than retaining them as historical requirements in the current tree.

Use Issue C templates only when an identified consumer needs a durable record. Tailor, combine, or omit fields without losing a material decision, identity, authority, or consumer. Prefer references to canonical records over copied facts. Do not instantiate all templates, create a universal schema, or add a record merely because a template exists.

## Actions requiring separate explicit authorization

Stage implementation or successful verification does not by itself authorize:

- push, pull-request creation, merge, Formal-branch change, or history rewrite;
- tag creation or movement, product version assignment, release, asset publication, deployment, or Current Formal designation;
- external publication, irreversible external effects, destructive repository or data operations, credential use outside the established project route, or access to protected data beyond the approved purpose;
- approval of the scientific contract, acceptance of a Candidate or result, support expansion, exception approval, withdrawal, deprecation, retirement, reanalysis, or the next Stage.

Use the specific authorization already granted for the action, including authorization established earlier in the conversation or current task, and verify the exact target before acting. Ask for authorization only when it has not already been granted; target verification is not a requirement for repeated user confirmation. Never move or reuse a Formal tag, replace bytes behind an existing published identity, or combine evidence from materially different Candidates.

## Escalation conditions

Pause only the affected responsibility and request a governing decision when resolution would materially change or introduce:

- a scientific conclusion or the Scientific and Product Contract;
- a canonical authority, identity relationship, primary object, expected set, denominator, transformation, acceptance basis, output meaning, or supported claim;
- a persistent schema or I/O direction, independent capability, or user obligation;
- a supported platform, support boundary, product version target, or Formal identity;
- an unauthorized irreversible action, external publication, protected-data use, or credential boundary;
- a genuine ambiguity or contradiction that the current authorities and frozen decisions cannot resolve.

Also escalate when no feasible implementation can satisfy the frozen contract. Do not declare success by weakening or silently narrowing it. Continue other authorized work whose validity does not depend on the unresolved decision.

## Completion report

At the end of the authorized Stage or task, report concisely:

- the implemented or reviewed outcome and exact object;
- changed files and directly affected responsibilities;
- tests and other evidence run, what they establish, and the result;
- material limitations, unresolved or deferred issues, and effects on earlier Formal results if any;
- repository, release, deployment, or next-Stage actions actually taken under explicit authorization, if any, without implying that completion alone authorized them.

Completion means the current authorized target and proportionate evidence are closed. It does not imply acceptance, Formal status, release, or authorization to begin the next Stage.

## Primary specification map

- Authority, interpretation, safe outcome, product boundary, lifecycle, and AI execution: Issue A Sections 1.4, 1.7-1.8, 3.1-3.6, 4.1-4.6, 5.1-5.7, 6.1-6.7, and 7.1-7.8.
- Capability assessment, architecture, execution, data and artifact patterns, environment, development, testing, release, and documentation: Issue B Chapters 1-9, especially Sections 1.3-1.6, 2.5, 6.3-6.9, 7.2-7.9, 8.2-8.9, and 9.3-9.7.
- Optional reusable records: Issue C Chapters 1-10. Templates document authorized facts and decisions but do not create authority or requirements.

## SOP-GEO-002 project boundary

This repository adopts BENEDICT specification v1.0 from commit
`3081ead99eb349053aca5753caf92fc9a294c239`. The approved scientific
authority is [docs/scientific_contract.md](docs/scientific_contract.md), with
Stage A member-scope decisions and Stage B handoff semantics retained under
immutable `v1.6.0:validation/stage_a/` and `v1.6.0:validation/stage_b/`.
A GSE is one task; GEO defines
the GSM roster, linked SRA/ENA evidence defines experiment, run and supported
direct FASTQ facts, and no discovery label alone authorizes a download.

The current Formal product is v1.6.2, an evidence, documentation and
version/packaging closeout over v1.6.1 (itself a contract-preserving patch over
v1.6.0, the Formal release that added the accepted G1–G5 metadata/UMI/strand
corrections, the R1–R3 runtime corrections and the controlled fetchngs 1.13.0
projection to the accepted v1.5.1 payload). A v1.7.0 Formal release candidate
is prepared locally from the Owner-accepted Stage F r12 scientific module under
Stage G [Issue #41](https://github.com/wzhoulab/SOP-GEO-002/issues/41); it is
not published or a Current Formal change. Stage E was accepted under
[Issue #39](https://github.com/wzhoulab/SOP-GEO-002/issues/39) and Stage F under
[Issue #40](https://github.com/wzhoulab/SOP-GEO-002/issues/40)
(acceptance #6257186346). The v1.6.1 substantive Stage
(Issue #25) corrected recognized implementation defects and replaced the
then-current validation evidence with the accepted first-round 1,000-GSE stress
test; its Formal release closeout ran under Issue #26. The v1.6.2 evidence
closes out the second-round, independently accepted target-positive 1,000-GSE
reference and cohort (Issue #30) and the full stress test measured with the
exact installed v1.6.1 Formal (Issue #31). The frozen scientific contract,
supported acquisition route and platform scope are unchanged.
Stages A–D (#11–#14) are accepted and closed at
`ab0c5806bb8574c47e02449aeb904f179ca8d25e`; v1.5.0 was released under
[issue #15](https://github.com/wzhoulab/SOP-GEO-002/issues/15). The v1.5.1
release closeout is recorded under
[issue #18](https://github.com/wzhoulab/SOP-GEO-002/issues/18). The v1.6.0
scope was accepted through [issue #20](https://github.com/wzhoulab/SOP-GEO-002/issues/20)
(Stage A), [issue #21](https://github.com/wzhoulab/SOP-GEO-002/issues/21)
(Stage B) and [issue #22](https://github.com/wzhoulab/SOP-GEO-002/issues/22)
(Stage C dual-platform qualification), and the Formal release closeout is
authorized by [issue #23](https://github.com/wzhoulab/SOP-GEO-002/issues/23),
including directly necessary documentation, focused verification, commit/push,
merge, a new v1.6.0 tag and formal assets. The release record distinguishes
prepared source from actual publication; authorization does not make an
unfinished publication complete. Formal v1.6.2 support is qualified for WSL2
x86_64 and native macOS arm64. The v1.7.0 candidate’s changed scientific module
is qualified from the accepted installed evidence on WSL2 x86_64; native macOS
arm64 is not newly claimed for the changed v1.7.0 science. No other platform
profile is claimed. Do not
replace the user's active installation, rewrite history, expand scientific or
platform support, or start BRS development. Preserve all accepted evidence, the
GSE186775 delivery and GSE148465 exhausted occurrence. Use isolated task-owned
homes and outputs for validation.

The accepted v1.6.1 substantive Stage
[Issue #25](https://github.com/wzhoulab/SOP-GEO-002/issues/25) was closed at
`d9e5291eb282110091800211be9a20ce12550163` on `work/v1.6.1-issue-25`: the locked
1,000-GSE cohort, installed exact-Formal execution, independently reconstructed
member references frozen before comparison, explicit scientific denominators and
metrics, supported pre-transfer validation with zero FASTQ authorization, and
the complete replacement of current validation evidence, with 1,303
evidence-qualified product-defect rows (1,071 corrected, 232 unfixed), 42 known
reference errors and 8,697 unresolved-ownership rows retained explicitly.

The current authorized maintenance boundary is the v1.7.0 G7 final
BENEDICT/validation/documentation release preparation
[Issue #42](https://github.com/wzhoulab/SOP-GEO-002/issues/42), under parent
Stage G [Issue #41](https://github.com/wzhoulab/SOP-GEO-002/issues/41), on
`review/v1.7.0-stage-g`. G7 aligns the version-organized validation evidence,
release-facing user documentation, BENEDICT compliance and the final candidate
qualification. The scientific implementation is the Owner-accepted Stage F r12
module; G7 must not refactor the scientific classifier or alter accepted
scientific decisions. Push to the review branch is allowed; push main,
PR/merge, tag, GitHub Release and Current Formal transition require separate
explicit release-go authorization. Preserve frozen scientific contract,
previous Formal archives/tags/asset identity, original raw/recovery evidence,
accepted user runs/outputs and all unrelated work; never move or overwrite an
existing tag or asset.

Current BENEDICT was reviewed at
`bdc993d624fc052fb144f04f9a4b08cbd2f03c2b`; its v1.0 Issues A/B/C are
byte-identical to the adopted suite. The frozen GEO-002 scientific contract
is not changed by this review or the evidence reset.

The maintained lifecycle source is `lifecycle/lifecycle.py`, built by
`scripts/build_release_bundle.sh` into the bundle root and installed control
location. The installed `bin/SOP-GEO-002` is the formal user command. The R
engine is `SOP_GEO_002_v1.7.0.R`, with scientific modules in `R/` and
`python/`. Run affected repeatable checks from `tests/`; put actual candidate,
survey, and installation evidence in the compact current `validation/` set.
Older evidence remains reachable under immutable Formal tags. The current
product `README.md` is the Quick Start; each task's generated `README.md` is
its result report. Tests and candidate runs do not confer Formal support.
