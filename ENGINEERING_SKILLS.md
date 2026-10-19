# ENGINEERING_SKILLS

The Engineering Skills layer turns the engine's generic visual-analysis pipeline
into **named, versioned engineering capabilities** that are selected
deterministically, executed through the existing bounded task system, and
verified deterministically before anything reaches a human reviewer.

This is **not** an autonomous multi-agent framework. A skill is a contract plus
deterministic logic; workers are execution resources.

## 1. Design principles

- **Deterministic first.** A skill extracts and compares with deterministic code
  wherever native evidence exists; a model is only a fallback for unreadable
  native evidence.
- **No second pipeline.** A skill selects *existing* task kinds and relies on the
  existing scheduler, persistence, concurrency, consent and review.
- **Versioned identity.** Behaviour is pinned to `skill_id` + `skill_version`.
  Changing behaviour means a new version — never reinterpreting old results.
- **Evidence and provenance.** Every observation and finding records the skill id
  and version that produced it.
- **Human review is the only path to a conclusion.** Skills produce candidates,
  never confirmed defects.
- **Honest uncertainty.** Missing/ambiguous/combined data is preserved and
  flagged, never fabricated or silently normalised.

## 2. Skill contract

The contract is the runtime-checkable `Skill` protocol in
`bim_engine/skills.py`:

```
skill_id: str            # stable identifier
skill_version: str       # semantic version of this behaviour
title_is: str            # Icelandic display name
description: str
task_kinds: tuple[str, ...]     # existing task kinds this skill may schedule
evidence_requirements: tuple[str, ...]
failure_policy: str
applies_to(ctx: SkillContext) -> bool
required_context(ctx: SkillContext) -> Mapping[str, Any]
applicability_reason(ctx: SkillContext) -> str   # optional, used for audit
relationship_scope: bool = False                 # optional (Phase 9)
```

`SkillContext` is a small, serialisable projection of persisted state (page
identity, category/type/discipline/scale, native-text/dimension counts, axis
grid, relationship-edge count, observation types). It never carries raw drawing
text, so it is safe to log.

`SKILL_API_VERSION = "1.0.0"`.

## 3. Shipped skills

| Skill id | Version | Title (is) | Scope | Task kinds |
|---|---|---|---|---|
| `dimension_consistency` | 1.6.0 | Samræmi málsetningar | page + relationship | `observation_extract`, `cross_compare` |
| `evidence_finding_validation` | 1.0.0 | Réttmæti heimilda og athugasemda | page | (none — validation only) |

### 3.1 Dimension Consistency (`skill_dimension.py`)

- Extracts **individual** dimensions only (a clean native measurement token, an
  explicit unit or the set's declared default). A combined string
  (`7200,5400 mm`) or a prose number is never read as one dimension.
- Normalises units (`7.2 m → 7200 mm`, `7,2 m → 7200 mm`).
- Associates a dimension to an element/property/direction using the page's own
  axis geometry; without a supported association the dimension is preserved but
  not compared.
- **Tagged level annotations (introduced at skill 1.1.0; current extractor 1.4.0).** A printed level with an
  explicit tag (`+59.75_TS50`, `+41.10_TS.10`) is element-bound by that tag and
  normalised to millimetres. The title-block project number supplies the datum
  identity (`project:21031`). Such a level is compared only when the same tag,
  the same datum and an explicit relationship edge are present. An untagged
  level (`+40.610`), a drawing-frame tick, a section-marker glyph and a
  whole-page model observation are never admitted as level evidence.
- **Native concrete-cover specifications (1.4.0, basis
  `native_text_specification_note`).** A declaration is admitted only inside the
  native `Steypuhulur:` (concrete cover) note block: the heading must be present,
  outside the title block and far-right sheet metadata/revision column, and the
  declarations must share its note column immediately below it. Only exact
  whitelisted element-class labels are admitted (`Undirstöður`, `Botnplötur að
  neðan/ofan`, `Berandi plötur inni`, `Veggir að innan/utanverðu`, `Súlur`,
  `Súlur og bitar`). `Slitplata að ofan` and `Ásteypulag á stálplötur` are layer
  thicknesses, not concrete cover, and are not whitelisted. Inside the block the
  label/value colon is optional, so the real colon-less `Berandi plötur inni
  30 mm` lines are admitted. The label is the element-class identity, the value
  must carry an explicit `mm` and lie in 10–100 mm, and the direction is
  `not_applicable`. Repeated identical declarations are deduplicated; malformed,
  out-of-range or contradictory same-page declarations are quarantined with a
  real reason and never compared. The whole note block is consumed, so a split
  label/value line cannot be re-read as a bare measurement or a fabricated grid
  span. Unclassified section-marker numerals (leader dash or adjacent drawing
  reference) are never treated as grid axes; a candidate axis pair must be
  collinear within 2 % of the sheet. This is native-only evidence: a model
  reading never substitutes for the printed cover value. The cover declaration
  is a comparable specification, not an ordinary dimension annotation: it does
  not resolve the page-level `dimensions_not_comparable` question and does not
  remove a page from the V1 model fallback for unreadable native dimensions.
- **Element-bound dimension chains (1.6.0, basis
  `native_tagged_dimension_chain`; extractor `tagged_dimensions.py` 2.0.0).** A
  printed dimension segment is bound to an explicit structural mark only when the
  mark, a **separate** leader into exactly one closed solid or dashed footprint,
  a supported dimension segment on both axes, extension ticks or perpendicular
  extension-line endpoints at both boundaries, the sheet scale, a printed
  millimetre declaration and a printed column-class note all agree. Any number of
  printed values is supported; a symmetric three-value pattern is not required.
  A footprint edge is never a leader. Nested or multiple candidate footprints are
  refused as ambiguous: the nearest footprint is not taken as identity. The
  bounded value becomes `cross_section_width` / `cross_section_depth` of
  `COLUMN TYPE <mark>`. Repeated same-mark occurrences on one sheet are one
  corroborated reading. A chain without the declaration or the printed class note
  is preserved `quarantined`; a bare tag, nearby number, frame tick or missing
  footprint never produces a reading. Differing same-page values for one
  mark/property are preserved but quarantined. Cross-sheet comparison uses a
  `shared_element_mark` edge and is scoped to that mark, so it does not compare
  unrelated notes on the same pair. This is native-only and never substitutes a
  model reading.
- Compares only across **related** drawings (an explicit relationship edge) and
  only when element + property + direction match. Fails closed without
  relatedness.
- Emits a candidate (`severity=inquiry`, `confidence=possible_inconsistency`),
  never a defect. Equivalent units are recognised as equal, not conflicts.
- Provides a model extraction contract (`DIMENSION_SCHEMA_DOC`,
  `validate_dimension_observations`) used only where native text cannot resolve
  comparable dimensions.
- **Localized (model) dimensions (E-1).** A correctly admitted, source-bound
  localized visual observation contributes a comparable dimension only through the
  canonical adapter `canonical_dimension_from_observation` /
  `localized_dimension_observations` (`DIMENSION_ADAPTER_VERSION`, in the same
  module — the adapter's admission rule is unchanged, so that addition did not
  bump the skill; the later tagged-level rule and the native concrete-cover family
  bumped it to 1.4.0 (1.4.0 scopes native cover to its note block), the
  element-bound chain family bumped it to 1.5.0, and the spatial
  footprint/chain generalization bumped it to 1.6.0. The planner that decides
  which evidence is consumed is:
  `SPECIALIST_PLANNER_VERSION = 1.8.0`). The adapter admits a reading only when it
  is a trusted, genuinely localized (`render_kind == "region"`), source-bound
  (the page's current source fingerprint — never on a missing binding), in-crop,
  element-bound grid-span measurement with a valid length unit; it reuses
  `classify_dimension_text` and the shared unit normalisation (no second parser or
  comparison) and applies the shared guards (a bare single-digit token with no
  printed unit is refused; a printed/declared unit disagreement is refused).
- **Element-binding verification (visual-to-element correction,
  `DIMENSION_ADAPTER_VERSION = 1.1.0`).** A model-declared `element_identifier` is
  only a proposal: the production entry (`localized_dimension_observations`) verifies
  it against the **located grid-axis labels of the same acquisition**
  (`v2_element_binding.verify_span_binding`, `ELEMENT_BINDING_VERSION = "1.0.0"`).
  The value is admitted only when both bounding labels were located in the crop, lie
  on one grid band, and the value's source coordinate lies between them along the
  span direction. An isolated number (no located labels), a mis-bound element, or an
  unbracketed value is refused with the reason `binding_not_supported`; a value is
  never bound to `GRID A-B` merely because the inspection task was named after that
  span. A conflict resting on any model-localized reading is an **AI-supported
  candidate**
  (`comparison.evidence_authority = ai_supported_candidate`), never a verified
  native fact. The prerequisite's visual alternative is deliberately paired with
  the routing gate: a page whose only model observation is not a usable dimension
  does not increment the dimension count, so it is not routed into the skill and
  the broader alternative cannot by itself schedule dimension work. When a page
  carries both a native dimension and a model observation, the native kind is
  preferred (`resolve_requirements` orders alternatives by declared kind).

### 3.2 Evidence & Finding Validation (`skill_evidence.py`)

Classifies every candidate as exactly one of `verified_fact`,
`ai_supported_candidate`, `uncertain_observation`, `unsupported_claim`. A claim
supported only by a restatement of itself is unsupported; numbers added to a
restatement are not independent verification. An untrusted validation status can
never be materialised. This skill gates the materialisation of dimension
conflicts. For a cross-drawing dimension conflict the native corroboration is a
property of **both** sides: a conflict with any model-localized side can never be
a `verified_fact` merely because the other side is native (`_execute_evidence_validation`).

## 4. Registry

`SkillRegistry` (`skills.py`) is an ordered, id-keyed registry with
`register`, `get`, `skills`, `applicable(ctx)` and `route(ctx)`. `default_registry()`
builds the shipped registry. Registration requires a non-empty id and version.

## 5. Skill routing (Phase 9)

`SkillRouter` (`skill_router.py`) produces a deterministic `RoutingPlan` of
`SkillDecision`s:

- **Page scope:** for every `(skill, context)` it records `selected` and a
  `reason`, or a `skipped_reason` in
  `{not_applicable, prerequisite_unmet, insufficient_context}` plus
  `missing_context`.
- **Relationship scope:** for each candidate pair from the cross-drawing graph
  where both endpoints selected a `relationship_scope` skill, it schedules a
  targeted cross-drawing comparison and records why.
- **Stable identity:** every decision carries a `dedupe_key` (stable hash over
  run, skill id/version, scope, pages, `context_digest`) so a re-plan is
  idempotent and duplicate work is never dispatched. Contexts are de-duplicated
  by `page_uid` and ordered by `(page_uid, context_digest)`, so a plan is
  independent of the caller's input order and identical decisions are collapsed
  by `dedupe_key`.
- **Prerequisites:** `DEFAULT_PREREQUISITES` requires `evidence_finding_validation`
  to be applicable before `dimension_consistency` is scheduled at the same scope.
  The prerequisite gate applies to relationship-scope scheduling too: a pair is
  only scheduled for a skill both endpoints' page decisions actually selected.
- **Bounded audit:** `RoutingPlan.summary()` is a compact projection persisted on
  the skill-run provenance row so routing is auditable without bloating storage.

The controller (`visual_controller.py::_run_engineering_skills`) builds the graph,
builds contexts, routes, derives the scheduled pages, and records:

- per-observation/finding `skill_id`/`skill_version`;
- one `visual_skill_runs` provenance row per `(skill, version)` with counts and a
  `routing` summary + `relationship_targets`.

Routing never changes *what* is computed, only *why/how* it is scheduled.

## 6. Drawing-relationship integration

Routing consumes `bim_engine/cross_drawing.py::build_cross_drawing_graph` (see
`ARCHITECTURE.md` §5). This is what lets routing schedule *targeted* work instead
of treating a collection as independent PDFs, while `candidate_pairs()` narrows
the comparison set only where stored evidence supports it. No valid pair is
dropped by an arbitrary cap, and no speculative pair is added.

## 7. Evidence requirements and deterministic checks

- **Dimension consistency** requires a source page/drawing, an individual value,
  a unit or declared default, an element/property, and coordinates or a declared
  uncertainty. A missing element/unit makes a dimension incomparable (preserved).
- **Evidence validation** requires page identity, a location or declared
  uncertainty, an original value/reference, related drawings and an explanation;
  it separates verified facts, candidates and uncertain observations.

Deterministic checks include the shared `classify_dimension_text` rule set,
unit normalisation via `visual_comparison.to_base_value`, tolerance-based numeric
comparison, axis-based element association, and the relationship-edge
requirement.

## 8. Concurrent execution

Skills schedule through the **existing** scheduler. A skill-bound
`observation_extract` fallback task is created only for a page whose native text
does not resolve comparable dimensions, and carries a distinct dedupe key and
its skill id/version. Concurrency, atomic claiming, dependencies, retry/rate
limits, consent, checkpoints, pause/stop/resume and progress reporting are
unchanged.

## 9. Qualification fixtures

- Dimension fixture (GT-2/GT-3): plan `7200` vs section `7500` (conflict) and
  elevation `7.2 m` ≡ `7200 mm` (equal).
- `tests/test_phase9_qualification.py` adds independent cases: genuine
  discrepancy, equivalent measurements, element mismatch, unrelated drawings,
  missing references, routing narrowing.
- Artifacts: `snapshots/phase8/phase8-qualification.json`,
  `snapshots/phase9/phase9-qualification.json`.

## 10. Skill version compatibility

- A run stores `skills_enabled` at plan time. A run created without skills (and
  every historical run, e.g. `DEMO21`) is never retroactively reprocessed, even if
  skills are requested later.
- `_record_skill_run_once` records provenance per `(skill_id, skill_version)`; a
  newer version records its own row rather than reusing a stale one.
- Old `skill_version` identifies old behaviour; results are never reinterpreted.

## 11. Adding a future discipline-specific skill

1. Implement a module exporting the `Skill` contract (`skill_id`,
   `skill_version`, `title_is`, `description`, `task_kinds`,
   `evidence_requirements`, `failure_policy`, `applies_to`, `required_context`,
   optional `applicability_reason`, optional `relationship_scope`).
2. Prefer deterministic logic; if a model is needed, define a strict
   input/output schema and validate every field deterministically.
3. Register it in `default_registry()`.
4. Add applicability/routing rules only where evidence supports them; add
   prerequisites if required.
5. Add offline qualification fixtures and regression tests, including a case
   where the skill should **not** fire.
6. Document it here and in `CHANGELOG.md`; add a `VisualController` integration
   only if it needs a new deterministic stage.
7. Do **not** implement a broad catalogue of unqualified skills; each skill must
   demonstrate measurable value first.

## 12. Skills and the project lifecycle (Phase 10)

- Skills are selected per **visual run**, not per project registration. Removing
  or deleting a project does not change any skill or its version.
- A genuinely **new** project created from the original source PDFs
  (`create_project`) starts with a fresh engine database and run and enables the
  **current** Phase 9 skills and cross-drawing routing for a new `Heildargreining`
  run; it inherits no `skills_enabled` state, findings or skill-run provenance
  from a deleted project.
- A **resumed** historical run keeps its recorded `skills_enabled`; enabling
  skills on a new analysis never retroactively reprocesses an old run. This is
  unchanged by project deletion: deletion removes the data rather than altering a
  run's recorded plan.

## 13. Follow-up Evidence & Necessity — architectural assessment

A proposal was assessed to run a dedicated *Follow-up Evidence & Necessity* skill
on a small pool of **local deterministic verification workers** alongside the
eight provider workers, to gate each paid follow-up before dispatch (reuse
validated evidence, consolidate overlapping regions, judge engineering relevance).

Recommendation (see `REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md`):
implement the necessity decision as a **pure, side-effect-free step in the
existing controller/planner**, not as a new worker pool or queue. The decision is
deterministic and cheap; a concurrent pool risks racing changing observations and
adds a second pipeline without improving end-to-end throughput (the latency is the
provider call, not verification). The implemented eligibility policy v2 already
performs this filtering inside the existing scheduler and records durable,
auditable decisions. No new autonomous agent, parallel pipeline or unbounded queue
is introduced.

## 14. Shared canonical evidence (V2 foundation, off by default)

Phase 1 of the V2 architecture adds a shared evidence layer that lets several
Skills consume **one** canonical observation instead of each re-perceiving the
same image. It is additive and disabled by default; it does not change an
existing Skill, the router, or the scheduler.

- **`evidence_envelope.py`** — every model- or deterministically-derived claim is
  described by an immutable `EvidenceEnvelope` with a stable **identity key**
  (what the evidence is: run + source SHA-256 + page + kind + normalized value +
  relationship edge) and a **generation key** (how it was produced: provider,
  model, prompt version, skill id/version, response schema). Independent
  corroboration is a replayable `CorroborationProof` (matched source text + span +
  file hash), never a boolean. Merge on identity; **invalidate on generation or
  source-fingerprint change**, so two drawing revisions never share stale
  evidence.
- **`drawing_model.py`** — the canonical `DrawingModel`/`CollectionModel`
  projection that Skills read; it preserves provenance, coordinates, validation
  status, evidence level and the four-way distinction (extracted / interpreted /
  verified / unsupported), and derives a stable unresolved-question ledger.
- **`orchestration.py`** — the contracts a future orchestrator uses to express
  requirements, evidence prerequisites, applicability, dependencies, follow-up
  necessity and coverage. It is a contract module: no Skill is scheduled by it in
  this phase.
- **"Who may confirm what" (frozen matrix).** A model may only produce an
  `ai_supported_candidate` or `uncertain_observation`; **no model sets
  `verified_fact`**; only deterministic code (or a specialist re-reading bound
  source spans) may, and only with a replayable proof; the orchestrator/synthesis
  may rank, link, merge and raise questions but never raise an evidence level; a
  conclusion remains a human review event.

A Skill that reads shared evidence must still fail closed: an `unsupported_claim`
never materialises, and missing evidence remains distinguishable from confirmed
absence. New skills that consume the shared layer must declare their required
evidence kinds through the `orchestration.AnalysisRequirement` contract and keep
`evidence_finding_validation` as their prerequisite.

## 15. Evidence-driven specialist planning (V2 Phase 3, off by default)

`bim_engine/specialist_planning.py` is the approved Phase 3 slice: it turns the
shared evidence layer into actual, correctly-routed engineering work without
adding a scheduler, a queue or a model loop. It is additive and off by default
(`V2_SPECIALIST_PLANNING_ENABLED is False`); no production module imports it.

- **Evidence-driven selection, not page existence.** The planner projects the
  canonical `CollectionModel` into `SkillContext`s and uses the existing
  `SkillRouter`. A requirement is derived only for a **selected** routing
  decision, so a specialist is never scheduled merely because a drawing exists.
  A blank / unreadable page routes **no** skill.
- **Explicit prerequisites.** `SKILL_EVIDENCE_KINDS` names the canonical evidence
  kinds each specialist consumes; `resolve_requirements` marks a requirement
  `satisfied` only when every kind is present. For a **relationship-scope**
  requirement the evidence must be present on **both** endpoints
  (`AnalysisRequirement.evidence_scopes()`), because a cross-drawing analysis is
  meaningless if either side is missing its evidence.
- **A page whose native evidence is insufficient** yields an explicit
  evidence-gap requirement (prerequisite `visual_observation`) that the run's
  canonical evidence cannot satisfy, so coverage can never report the page as
  complete and the gap stays visible as an unresolved question. No evidence is
  fabricated.
- **Dependency ordering.** `EXECUTION_DEPENDENCIES` declares the *data* edge:
  `evidence_finding_validation` consumes the dimension specialist's candidate
  output, so its task is released only after that analysis is terminal for the
  same scope (and is released **fail-closed** as `blocked` if it is not). This is
  deliberately distinct from the router's *selection* prerequisite.
- **Deterministic execution, no re-perception.** Where prerequisites hold, the
  planner runs the production rules over the canonical evidence
  (`compare_dimension_pairs`, `assess_evidence`, `build_dimension_candidate`).
  Independent specialists share one canonical evidence identity
  (`shared_evidence_use`); no page is re-extracted and no model is called.
- **Structured results.** `SpecialistResult` reports `status`
  (`completed`/`insufficient`/`blocked`/`skipped`), `observations`, `candidates`,
  `questions`, `evidence_refs` and a bounded `detail`. Coverage is never
  `complete` while a requirement is unsatisfied or a question is open.
- **Follow-up proposals are not executions.** `FollowUpProposal` records the
  question, existing/conflicting evidence, the exact missing information, why a
  further read could help, whether equivalent evidence already exists and the
  coverage effect. A follow-up the **model** requested is never re-authorized
  (the DEMO21 anti-amplification regression).
- **Deferred.** Actual concurrent execution (the plan exposes independent
  requirement keys and dependency edges, but no worker pool is introduced), the
  orchestrator runtime/scheduler wiring, coverage persistence and synthesis.

## 16. Orchestrator runtime, concurrent specialist execution & synthesis (V2 Phase 4, off by default)

`bim_engine/orchestrator.py` (ORCHESTRATOR_VERSION 1.0.0) is the Phase 4 runtime.
It is off by default (`V2_ORCHESTRATOR_ENABLED is False`); no production module
imports it and it makes no provider request and no database write.

- **Lifecycle.** `orchestrate(db, run_id)` = plan (`specialist_planning`) ->
  immutable `EvidenceSnapshot` -> bounded dependency-ordered execution ->
  deterministic `synthesize` -> recomputed coverage -> `plan_follow_ups_v3` ->
  `planning_circuit_breaker`. The orchestrator owns the decisions; workers execute
  one assigned deterministic requirement each.
- **Evidence snapshot.** `EvidenceSnapshot` pins the canonical envelopes (identity
  and generation keys), each page's source-content fingerprint and the resolved
  relationship pairs. `assert_snapshot_current` fails closed (`SnapshotStaleError`)
  if the live evidence changed after the snapshot, so no specialist decides from
  inconsistent or stale evidence.
- **Concurrent execution guarantees.** `dependency_waves` gives deterministic
  dependency levels; within a wave the requirements are genuinely independent.
  `execute_specialists` runs a wave through a bounded thread pool, isolates a
  worker exception as status `error` (its dependents become `blocked`), supports
  cooperative cancellation (status `cancelled`), and aggregates results by
  requirement key so the final content is identical regardless of completion
  order. Duplicate work is suppressed (each requirement runs once; a cycle fails
  open to a deterministic order, never an infinite loop).
- **Shared evidence.** One `build_shared_analysis` derivation and one canonical
  evidence index feed every specialist; no page is re-extracted.
- **Synthesis rules.** `synthesize` merges duplicate candidates by stable identity
  (union provenance, never summed confidence), groups concordant observations,
  detects contradictory specialist conclusions, classifies
  extracted/interpreted/verified, preserves unresolved questions, tracks fulfilled
  vs unsatisfied requirements and names evidence gaps. Admission and contradiction
  identity are scoped to the full candidate subject (source page + element +
  property + direction + target page), so an identical element label on another
  drawing cannot interfere. It never raises an evidence level and never confirms a
  defect.
- **Coverage boundary.** The orchestrator recomputes availability and coverage
  from the pinned snapshot (a caller-supplied status is ignored) and folds the
  execution outcome in: a requirement whose analysis did not complete
  (error/blocked/cancelled) is reported unsatisfied, so a scope can never report
  complete while its specialist failed. A satisfied requirement with no executor
  (e.g. an evidence gap closed by a conclusive read) is `skipped`, not failed.
  A truncated canonical projection is a native-only coverage question.
- **Follow-up policy V3.** `plan_follow_ups_v3` (FOLLOWUP_POLICY_V3 = "3.0.0")
  attaches every proposal to a stable question identity and region key, records
  the source/target references, existing and conflicting evidence, the exact
  missing information, a defensible reason, prior-investigation evidence, an
  expected information gain and a testable resolution condition, and suppresses
  equivalent/duplicate regions (a crop cannot request a crop of itself). A region
  is necessary when any of its questions is, so a non-necessary question can never
  suppress a necessary inspection; `prior_region_keys` suppresses earlier rounds.
- **Planning circuit breaker.** `planning_circuit_breaker` flags/suspends
  non-progressing expansion (a duplicate request, a re-inspection of an
  already-investigated question, accelerating expansion across consecutive rounds
  that resolve nothing and add no new evidence, or steady-amplitude expansion
  across three or more such rounds); it preserves the coverage gap and never
  claims completion. Progress is a genuine per-round delta, not a cumulative
  count. It is not a monetary or per-drawing cap.
- **Known limitation.** The V2 execution is in-process and not durable across a
  process restart; it adds no queue and no second scheduler, so it is not
  production-wired and is explicitly off by default.

## 17. Controlled integration and comparative qualification (V2 Phase 5, off by default)

Phase 5 does not add a new skill or a new engine. It **integrates and measures**
the Phase 1–4 V2 method against the shipped V1 deterministic engineering skills
stage on identical synthetic drawings, and defines the two boundaries a future
live enablement must cross.

- **A/B qualification harness** (`bim_engine/v2_qualification.py`,
  `V2_QUALIFICATION_ENABLED = False`). Runs the *real* V1 stage
  (`VisualController._run_engineering_skills`) and the real `orchestrate` on the
  same source PDFs through the same extract → index path and normalises both into
  one comparable shape. Measured metrics: ground-truth discrepancy recall,
  false-positive candidates, evidence validity, coverage completeness,
  unresolved-question correctness, specialist routing correctness, repeated
  perception/analysis, follow-up necessity accuracy, determinism and runtime.
  Eight fixtures (`tests/_v2_phase5_fixtures.py`) cover contradictory/equivalent
  dimensions, complex/absent references, plans/sections/details, dense
  annotations, repeated identifiers, revisions, incomplete evidence, incorrect
  model observations, necessary and unnecessary follow-ups, and cross-discipline
  relationships. Result: V2 **matches** V1 on recall and false positives,
  **adds** coverage/uncertainty/evidence-class accounting, and **regresses on
  nothing**; provider requests are 0. No recall superiority is claimed from these
  deterministic fixtures.
- **Lifecycle interface boundary** (`bim_engine/v2_lifecycle.py`,
  `V2_LIFECYCLE_ENABLED = False`). Adds no queue and no second scheduler: a
  versioned `V2Checkpoint`, resume by re-derivation that **fails closed** on a
  changed source snapshot, an incompatible lifecycle version or a changed plan
  digest, cooperative stop, surfaced partial failure, and no persistent V2 state.
  Durable execution across restart remains deferred.
- **Provider integration boundary** (`bim_engine/v2_provider_boundary.py`,
  `V2_PROVIDER_DISPATCH_ENABLED = False`). Records one versioned,
  provenance-complete dispatch **intent** per justified region (provider, model,
  prompt/schema version, thinking, reasoning effort, output-token budget, request
  fingerprint) and dispatches nothing. Two independently routed specialists
  cannot independently authorize equivalent provider work. A future live
  synthetic qualification experiment (see `PHASE5_V2_REPORT.md` §J) must go
  through this boundary under explicit, content-bound authorization.
- **Skill identity unchanged.** No shipped skill's behaviour or version changed;
  the deterministic dimension/evidence rules are reused, not forked.
