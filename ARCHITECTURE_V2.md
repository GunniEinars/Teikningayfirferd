# ARCHITECTURE_V2 — Next-Generation Engineering Review Architecture (Decision-Ready Proposal)

Status: **research proposal for review — no production code changed, no installer
built, no provider call made, the paused DEMO21 run untouched.**

Scope: the architecture and implementation plan for a significantly more capable
engineering drawing review system for Teikningayfirferð. This document is the
deliverable requested by the assignment; implementation is explicitly deferred
until this package is reviewed and accepted.

Guiding principle (applied to every decision below):

> **How do we perform the best possible engineering review of this particular
> drawing collection, with the least unnecessary work?**

Priority order (fixed by the assignment): (1) engineering review quality and
appropriate coverage; (2) correctness and verifiability; (3) intelligent
elimination of unnecessary work; (4) efficient parallel execution; (5)
transparent operational cost. **Cost does not determine review depth.** DeepSeek
V4.1 Flash remains the intended visual provider and is to be made *more capable
through better orchestration*, not artificially restricted.

Evidence labels used throughout:

- **[PROVEN]** — read directly from this repository's code, tests, or the two
  2026-10-13 DEMO21 audits (the audits are read-only and DB/state-derived).
- **[PROPOSED]** — a design decision in this document, not yet implemented.
- **[ESTIMATE]** / **[HYPOTHESIS]** — an unverified projection, labelled as such.

Companion documents (independent specialist investigations):

- [Specialist A — Orchestration and Multi-Agent Systems](architecture_v2/SPECIALIST_A_ORCHESTRATION.md)
- [Specialist B — Engineering Drawing Intelligence](architecture_v2/SPECIALIST_B_DRAWING_INTELLIGENCE.md)
- [Specialist C — Visual AI and Evidence Reuse](architecture_v2/SPECIALIST_C_VISUAL_AI_EVIDENCE_REUSE.md)
- [Specialist D — Performance and Workload Intelligence](architecture_v2/SPECIALIST_D_PERFORMANCE_WORKLOAD.md)
- [Specialist E — Verification, Reliability and Security](architecture_v2/SPECIALIST_E_VERIFICATION_RELIABILITY_SECURITY.md)

Existing authoritative documentation this proposal builds on:
[`README.md`](README.md), [`ARCHITECTURE.md`](ARCHITECTURE.md),
[`ENGINEERING_SKILLS.md`](ENGINEERING_SKILLS.md), [`TESTING.md`](TESTING.md),
[`DEVELOPMENT.md`](DEVELOPMENT.md), [`SECURITY.md`](SECURITY.md),
[`AGENTS.md`](AGENTS.md),
[`AUDIT_LIVE_116_0.6.12_2026-10-13.md`](AUDIT_LIVE_116_0.6.12_2026-10-13.md),
[`AUDIT_WORKLOAD_EXPANSION_2026-10-13.md`](AUDIT_WORKLOAD_EXPANSION_2026-10-13.md),
[`REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md`](REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md).

---

## A. Executive recommendation

**Adopt Option B — a Hybrid Intelligent Engineering Orchestrator — implemented as
deterministic layers inside the existing controller, not as a new framework or an
autonomous agent system.**

In one sentence: *keep the working deterministic core, add (1) a canonical
shared evidence representation, (2) an explicit deterministic orchestrator stage
that plans, decides follow-up necessity and synthesizes, and (3) a set of
deterministic-first Engineering Skills that inspect shared evidence in parallel —
while the only model calls that remain are the ones native evidence cannot
answer.*

Why this direction:

1. **The strongest asset is already here and must not be weakened.** Native
   PDF text/geometry extraction, the deterministic relationship graph, fail-closed
   comparison, the four-way evidence ladder (`verified_fact` /
   `ai_supported_candidate` / `uncertain_observation` / `unsupported_claim`),
   append-only human review, exactly-once task claiming, and content-bound
   consent are all [PROVEN] present and working. The DEMO21 failure was **not**
   correctness; it was *unnecessary workload amplification* (2,156 planned tasks
   grew to 7,340 after one follow-up round; 92% of the re-inspected reads had
   already been validator-accepted) [PROVEN, audits].
2. **The DEMO21 mechanism was bounded and safe but not intelligent.** It was
   marginal-value fan-out, not duplicate billing (0 duplicate `dedupe_key`, 0
   duplicate billable successes) [PROVEN]. The fix is *better selection and better
   evidence reuse*, not a smaller budget and not more agents.
3. **No architectural "agent" exists today, and none is warranted.** The vision
   model is a schema-validated perception tool inside one fixed step; it cannot
   choose steps or schedule work [PROVEN, Specialist A]. Every primary
   orchestration source reviewed (Anthropic, LangGraph, OpenAI Agents SDK,
   AutoGen/Magentic-One) advises *workflows before agents* and reserves
   autonomous multi-agent designs for tasks with cheap, frequent environmental
   verification — which this domain does not have (verification is a human
   engineer) [Specialist A].
4. **Most of the missing engineering capability is deterministic and free.** The
   real error classes from the project's own review ledger (duplicate/ambiguous
   section-marker numbers, markers pointing at wrong drawings, dangling markers,
   references to non-issued drawing series, mixed scales, prefix
   inconsistencies) are computable from evidence the engine *already stores*
   [PROVEN, Specialist B, confidential project review ledger (local only)]. They
   need **zero** model calls.
5. **Cost-efficiency and quality point the same way.** The dominant cost and
   failure driver is output-token generation (13.42M output vs 8.21M input;
   truncation is ~3.7% of requests) [PROVEN, audits]. Reducing *unnecessary*
   model work and per-call output — not adding concurrency — improves both
   engineering throughput and stability.

What would change this recommendation:

- If a *measured* holdout shows that deterministic specialist checks add no
  recall beyond existing rules, the skill catalogue stage is reduced or dropped
  (Section N, unknown U2).
- If a cross-cluster synthesis stage shows no measurable engineer benefit, it is
  dropped and the existing `RoutingPlan` reasoning is kept (unknown U4).
- If native vector geometry (`page.get_drawings`) is added and qualified, more
  geometry checks become deterministic and the model's role shrinks further
  (unknown U3).
- If the provider's true concurrent-request ceiling were shown to be much higher
  *and* work-reduction levers were exhausted, a measured concurrency ramp could
  be revisited — but only as an explicit, reversible policy decision (Section K).

---

## B. Current system analysis

### B.1 What works (and must be preserved)

[PROVEN from code, tests, docs, and audits unless noted.]

- **Two-level analysis with an honest deterministic core.** `grunn`
  (discover → extract → index → detect) is offline, deterministic and
  consent-free; `heild` adds the visual step. Digital drawings' native text and
  geometry are extracted with PyMuPDF (no OCR); combined/ambiguous annotations
  are quarantined, never normalised.
- **Collection-level relationship graph.** `indexing.py`/`reconcile.py` build
  drawing identities, markers, references and a typed relationship graph; a
  number match alone never becomes `confirmed`; partial matches stay
  `insufficient`/`ambiguous`. `cross_drawing.py` projects this into a read-only
  `CrossDrawingGraph` with honest `unknown` view kinds.
- **Evidence discipline.** `visual_schema.py` validates every model response
  against a schema, maps coordinates through a verified transform, rejects
  out-of-bounds points, guards identifiers against the source manifest, and
  records `recognition_basis`. `skill_evidence.py` classifies every candidate and
  refuses self-restatement; `VALID_UNTRUSTED` never materialises. The model cannot
  confirm an engineering defect.
- **Deterministic, fail-closed comparison.** `visual_comparison.py` compares only
  matching element/property/direction across an explicit relationship edge and
  returns `insufficient`/`not_comparable` otherwise. The model's verdict can
  never override the deterministic result.
- **Durable execution.** Bounded worker pool with atomic exactly-once claiming,
  per-thread WAL connections, priority bands, per-fingerprint reservation
  (duplicate billable calls prevented), cooperative pause/stop/resume, crash
  recovery that never downgrades a paused run, and Rust job objects for orphan
  cleanup.
- **Human review is the only conclusion path.** `review_events` is append-only
  (DB triggers forbid UPDATE/DELETE) with optimistic concurrency.
- **Versioned skills + auditable routing.** `skill_router.py` produces a
  `RoutingPlan` where every decision states *why* a skill was selected or
  skipped, with stable `dedupe_key`/`context_digest`. Skills select existing task
  kinds only.
- **Content-bound confidentiality.** Cloud transmission requires explicit
  per-run consent bound to a SHA-256 content identity, single-use, TTL-bounded,
  and re-hashed before each render; credentials live in the Windows credential
  store.
- **Provider transport was clean.** 2,978/2,978 HTTP 200; 0 rate limits; 0
  transport failures; 0 duplicate billable successes [PROVEN, audit].

### B.2 What failed or is structurally limiting

1. **Follow-up planning was uncertainty-driven, not evidence-driven.** One
   adaptive round added 5,184 `region_discovery` crops (2.4× the plan; ~44.7 per
   sheet; max 354 on one sheet) because *every* `requires_further_inspection=1`
   observation and *every* model-requested region triggered a paid crop —
   including 92% of flagged reads the deterministic validator had already
   accepted [PROVEN, audits]. Follow-up output seeded the next round.
2. **The planner does not ask whether native evidence already answers the
   question.** The native layer (spans, identities, markers, references, graph)
   is used as *prompt context*, never as a *scheduling decision* [Specialist C].
   Dense sheets are read more than once: `page_overview` + tiles that already
   cover the frame (116 overviews + 463 tiles); comparison pairs are read up to
   three times (two per-side extraction crops plus one four-image comparison
   task) even though the deterministic comparison already uses persisted
   observations [Specialist C].
3. **Output-token generation dominates cost and causes the dominant failure.**
   8.21M input vs 13.42M output tokens; 110 of 115 terminal failures are
   `finish_reason=length` truncation at ~3.7% of requests [PROVEN, audits]. The
   reasoning/thinking configuration of the run was not recorded, so the cause is
   not root-caused [Specialist C/D].
4. **The orchestrator decision lives above the engine.** The ≤2-round follow-up
   loop is in `desktop/bridge/bim_bridge.py`, invisible to the engine's own
   auditable planning and bounded only by round count, not by task/cost
   [PROVEN, Specialist A].
5. **A global priority-band barrier over-serialises the pipeline.** One band
   drains fully before the next, so `cross_compare` (band 30) for a pair cannot
   start until *every* page's `observation_extract` (band 26) has finished
   [Specialist D].
6. **Coverage counts work, not completeness.** "0 complete / 116 partial" is
   honest but there is no machine-checkable "analysis complete for scope X"
   object; "no error" is not "complete" [Specialist E].
7. **Evidence identity is content-derived but not provenance-complete.** It does
   not bind prompt/skill/model generations, so invalidation after a prompt/skill/
   model change is handled by a separate resume-compatibility check rather than
   by evidence identity [Specialist E].
8. **8 workers is a fixture default, not a measured optimum.** The Phase 7
   benchmark was offline (60 synthetic tasks, 0.25 s injected latency) and
   explicitly could not model provider rate limits; live throughput (~16
   tasks/min at ~30 s/call) is provider-latency-bound, not CPU-bound
   [Specialist D].
9. **Free, strongly-typed evidence is unused.** The project's own ledger shows
   28/32 sheets carry machine-readable reviewer FreeText annotations
   (`page.annots()`), never read by the engine, plus deterministic reference
   checks that fall through R-B1/R-D1 [PROVEN, Specialist B, confidential project
   review ledger (local only)].

### B.3 The structural limit

The system treats *every page* as receiving the same fixed pipeline, and it
re-pays for perception it has already performed or could have answered natively.
It has no durable **question ledger** ("what engineering question remains
unanswered, and what evidence already exists?") and no canonical shared evidence
object. These are the two structural additions the target architecture makes.

---

## C. Independent specialist findings

Five independent investigations were run in parallel (links in the header). Each
report contains its own scope, evidence, candidate designs, trade-offs, failure
modes and recommendation. This section summarises the material findings and,
critically, **the disagreements**, and resolves them.

### C.1 Material findings by specialist

**Specialist A — Orchestration / multi-agent.** No architectural agent exists
today; an orchestrator already exists *distributed* across the planner, skill
router, controller and the bridge-level follow-up loop. The "no new parallel
pipelines / no autonomous agents" rule means *no second concurrent mutation path
and no autonomous spawner*, not "no new deterministic stage". Conclusion: adopt a
deterministic in-process orchestrator (plan + synthesize) with a versioned
durable artifact; adopt an engine-owned, task/cost-bounded re-planning loop;
adopt read-only deterministic specialist advisors; **reject** an LLM supervisor,
autonomous agent teams, and any second worker pool.

**Specialist B — Drawing intelligence.** The highest-value additions are
deterministic and computable from stored evidence: per-sheet duplicate marker
numbers (including the single-target case R-B1 misses), view/number collisions,
dangling cut markers, series-with-no-issued-pages, wrong-level tokens, mixed
scale within a series, and generalized plan↔elevation reciprocity/bijection.
Proposes skills S1 (`view_discipline_classification`), S2
(`marker_numbering_consistency`), S3 (`reference_series_integrity`), S4
(`marker_reciprocity`, relationship scope), S5 (`scale_calibration_consistency`),
with `evidence_finding_validation` as a universal prerequisite; defers geometry
and pixel→mm because no vector/annotation evidence is persisted. Key anti-
amplification rule: **no model task unless native evidence is proven
insufficient.**

**Specialist C — Visual AI / evidence reuse.** Native evidence is rich but used
only as prompt context. Recommends a read-only canonical `DrawingModel`; reuse of
persisted observations for comparison instead of re-uploading crops; collapse of
overview/tile duplication; native-first, marginal-resolution-gated follow-ups
(policy v3); per-task thinking policy; image batching; salvage of **all** output
arrays (not just `observations`); output budgets sized from measured per-kind
usage. Preserve the provenance chain (`VALID_UNTRUSTED`, `qualify_potential`,
`assess_evidence`) — never weaken it for efficiency.

**Specialist D — Performance / workload.** The bottleneck is provider inference
latency (~30 s/call), not CPU/SQLite/memory/network (a crop renders in ~35 ms, a
full page ~180 ms). Biggest levers in priority order: per-task output/reasoning
policy; right-size full-page renders (the provider normalises to ~1.69 Mpx; the
engine renders up to 8 Mpx); render cache + document reuse; evidence-based
follow-up selection (coalesce adjacent cells, require marginal-resolution gain,
yield-based stop); dependency-aware readiness gating to replace the global band
barrier; and *last*, a measured concurrency ramp (the only "more concurrent
billable requests" lever).

**Specialist E — Verification / reliability / security.** Reliable today:
four-way evidence classification with the materialise gate, fail-closed
comparison, strict schema/coordinate/identifier validation, append-only review,
content-bound single-use consent with re-hash-before-render, atomic guarded
claiming, crash recovery, duplicate-call protection, non-retroactive resume.
Gaps: the anti-restatement check is lexical not semantic; `verified_fact` rests
on a caller-supplied boolean rather than a replayable proof; adjacency-derived
observations can become comparable evidence; the serial claim path is not
status-guarded; coverage is not machine-checkable completeness; evidence identity
is not provenance-complete; reviewer identity is a local OS account. Requires a
provenance-complete evidence envelope, a "who may confirm what" matrix (no model
sets `verified_fact`; no specialist verifies by restatement), generation-keyed
invalidation, deterministic merge with contradiction detection and no
double-counting, and a coverage/partial object.

### C.2 Documented disagreements and lead resolution

| # | Disagreement | Positions | **Lead resolution** |
|---|---|---|---|
| G1 | Is a new orchestrator layer permitted? | A: adopt an explicit deterministic orchestrator stage with a durable artifact. D/E: stay inside one bounded provider gate; no new pipeline. | **Adopt A, bounded by D/E.** The orchestrator is a *pure, deterministic planning+synthesis layer inside `VisualController.run`* — same DB, same scheduler, same consent gate, no new queue, no second mutator. It is a new *phase*, not a new *pipeline*. Its artifact is versioned and durable. |
| G2 | May we skip the model's fresh comparison read when persisted observations exist? | C: yes, remove duplicate uploads. E: the model's independent read is the only independent cross-check; do not create correlated confirmation. | **Adopt C with E's guard.** Reuse only when *both* sides have validated, coordinate-bearing observations **and** the deterministic comparison is decisive; never reuse across quarantined / `VALID_UNVERIFIED_REF` / coordinateless evidence; keep producer identity recorded so correlated errors are detectable. |
| G3 | How hard may follow-ups be capped? | D: yield-based stop + coalescing. E/B: never suppress legitimate uncertainty; unresolved questions must stay visible. A: bound by tasks/cost, not rounds. | **Adopt all three as one policy (v3).** The follow-up must (a) attach to a stable question identity, (b) prove a native-evidence gap, (c) prove marginal-resolution gain, (d) dedupe semantically (not just by 64 pt cell), and (e) stop on measured marginal yield. A hard circuit-breaker suspends planning on *anomalous growth* for diagnosis — it never silently reduces coverage, and unresolved questions are recorded as `deferred`/`needs_human`. The fixed `25/page` is **not** a permanent principle. |
| G4 | Should concurrency increase? | D: 8 is unproven; a ramp is the only "more billable requests" lever and should be last. A/E: not a priority. | **Defer; work-reduction first.** Default concurrency stays bounded and unchanged. A ramp is a separate, measured, reversible policy decision, only after A–F in Specialist D's list, and only behind one global gate. |
| G5 | May a model ever set `verified_fact`? | E: no model should; only deterministic code reading bound source spans, or a human for a conclusion. B/C: not contradicted. | **Adopt E.** Freeze the confirmation matrix (Section F.4). |
| G6 | How much new skill surface to build? | B: S1–S5 now. A: read-only advisors. Assignment: capabilities are candidates, not a mandate. | **Deterministic rules first, then skills, each qualified.** Implement the proven deterministic gaps (which need no model) before adding any model-assisted skill; defer geometric/pixel→mm skills until evidence exists (Section M). |

No specialist disagreement was left unresolved. Where a position was rejected,
the rejection is because it would either (a) add an autonomous/mutating path,
(b) weaken the evidence discipline, or (c) add complexity without a demonstrated
quality gain.

---

## D. Architecture alternatives

### Option A — Evolved existing pipeline

Keep the current visual pipeline, scheduler and persistence; improve only
planning, evidence reuse and follow-up logic (e.g. ship policy v2/v3).

- Retains everything working; lowest integration risk; smallest change.
- Limits: does not add a canonical shared evidence object, does not make the
  orchestrator explicit/auditable, does not add deterministic engineering
  specialists, and leaves the "one fixed pipeline for every page" structure —
  so the DEMO21 class of inefficiency can recur in a new form and there is no
  durable question ledger or cross-cluster synthesis.

### Option B — Hybrid Intelligent Engineering Orchestrator *(recommended)*

Add a canonical evidence model, an explicit deterministic orchestrator
(plan → route → execute → evaluate follow-up necessity → synthesize), and
deterministic-first Engineering Skills over shared evidence. The model remains a
bounded perception tool reached only when native evidence cannot answer.

- Directly targets the DEMO21 failure (evidence-driven follow-ups), the quality
  gap (deterministic specialists over free native evidence) and the efficiency
  gap (reuse, native-first planning, per-kind output policy).
- Adds architecturally distinct but *in-intent* layers, not a second pipeline.
- Complexity is real but bounded, testable, and reversible per stage.

### Option C — Autonomous multi-agent engineering review

Independent reasoning specialist agents coordinated by an LLM supervisor.

- Rejected. No cheap, frequent verification loop exists (human review is batched
  and expensive); the step sequence is a fixed pipeline; correlated model errors
  would masquerade as independent confirmation; it would add nondeterminism,
  unbounded spawn risk and a second mutation path, against the repository's
  explicit rule and every primary source reviewed [Specialist A].

### D.1 Comparison

Assessed qualitatively from [PROVEN] capabilities and [Specialist] findings;
this is not an unsubstantiated numeric score.

| Criterion | Option A (evolved) | **Option B (hybrid)** | Option C (autonomous) |
|---|---|---|---|
| Engineering review quality | Incremental | **High** (deterministic specialists + targeted model) | Uncertain; correlated-error risk |
| Expected recall | Improved follow-ups only | **Higher** (proven deterministic gaps closed) | Unproven |
| Precision / false positives | Good (fail-closed) | **Good** (fail-closed + evidence matrix + contradiction control) | Degraded risk |
| Evidence quality | Unchanged | **Provenance-complete envelope** | Provenance risk across agents |
| Complex drawing relationships | Narrow (R-F1 limited) | **Generalized reciprocity + graph checks** | Possible but hard to audit |
| Repeated model work | Partially reduced | **Materially reduced** (reuse + native-first) | Likely increased |
| Execution speed | Slightly better | **Better** (work-reduction first) | Worse (more calls) |
| Operational cost | Lower | **Lower for equal-or-better coverage** | Higher |
| Reliability | High (small change) | **High** (deterministic layers, fail closed) | Low (nondeterminism, drift) |
| Complexity | Low | **Medium** | Very high |
| Debuggability / auditability | High | **High** (versioned plan, question ledger, coverage report) | Poor |
| Maintainability | High | **Medium-high** (one scheduler preserved) | Poor |
| Security / authorization | Unchanged | **Unchanged boundary preserved** | New leakage/consent risks |
| Integration with Windows app | Trivial | **Moderate** (same engine/bridge, additive) | Large |

**Selected: Option B.** It is the only option that improves review coverage and
evidence quality while *reducing* unnecessary work, without importing an
autonomous or nondeterministic subsystem. Changes that would alter this choice
are listed in Section A and Section N.

---

## E. Recommended system architecture

### E.1 Components and responsibilities

| # | Component | Responsibility | New or existing |
|---|---|---|---|
| 1 | **Deterministic ingest** | discovery → extraction → indexing → reconcile; builds the evidence base | Existing (`discovery/extraction/indexing/reconcile`) |
| 2 | **Canonical Drawing Model** | pure, read-only, versioned projection of a page into one shared object (identity, dimensions, references, markers, regions, observations, questions) | **New** (`drawing_model.py`), modelled on `cross_drawing.py` |
| 3 | **Evidence envelope & provenance** | immutable claim records with producer/generation identity; "who may confirm what" | **New** (additive; extends `skill_evidence`/`visual_schema` provenance) |
| 4 | **Deterministic Orchestrator** | build plan, route skills, decide follow-up necessity, synthesize; one versioned durable plan artifact | **New phase** inside `visual_controller`, optionally `visual_orchestrator.py` |
| 5 | **Engineering Skills / specialists** | versioned, deterministic-first capabilities over shared evidence; select existing task kinds only | **New** skills + existing `skills.py`/`skill_router.py` |
| 6 | **Bounded provider workers** | claim exactly-once and execute one task (deterministic or one model call); per-kind output policy | Existing (`visual_controller`) |
| 7 | **Verification & merge** | class/reverify, detect contradictions, merge without double-counting | **New** (extends `skill_evidence`/`visual_comparison`) |
| 8 | **Coverage & uncertainty ledger** | machine-checkable completeness + unresolved-question register | **New** (extends `visual_coverage` / `review_contract`) |
| 9 | **Human review** | accept/reject/defer; the only path to a conclusion | Existing (`review_events`) |
| 10 | **Reporting** | JSON + PDF with provenance, confidence and coverage | Existing (`report_pdf`, `findings_report`) |

No new database, no new queue, no new provider gate, no autonomous spawner. The
new modules are pure projections and pure decision steps; all writes go through
the existing store and the single guarded claim path.

### E.2 Component diagram

```mermaid
flowchart TB
  subgraph Shell["Tauri 2 shell (Rust, x86_64-pc-windows-gnu)"]
    UI[TypeScript UI: review, coverage, provenance]
    BRIDGE[Rust bridge + jobs + consent]
  end
  subgraph Engine["Frozen Python engine (bim_bridge.exe)"]
    ING[Ingest: discovery - extraction - indexing - reconcile]
    DM[Canonical Drawing Model (read-only)]
    ORCH[Deterministic Orchestrator: plan / route / follow-up / synthesize]
    SK[Engineering Skills: deterministic specialists]
    POOL[Bounded provider workers - one gate]
    VER[Verification and merge]
    COV[Coverage and uncertainty ledger]
    REV[Human review: append-only]
  end
  DB[(SQLite WAL: single source of truth)]
  PROV[[DeepSeek V4.1 Flash - content-bound consent]]
  UI --> BRIDGE --> ORCH
  ING --> DM --> SK --> ORCH
  ORCH --> POOL --> PROV
  POOL --> VER --> COV --> REV
  SK --> VER
  ORCH <--> DB
  VER <--> DB
  COV <--> DB
  REV <--> DB
  ING <--> DB
```

### E.3 Boundaries and invariants

- **One scheduler, one source of truth.** All work is a row in the existing task
  store, claimed exactly-once. Skills and the orchestrator *select existing task
  kinds*; they never create an execution path.
- **Deterministic-first.** A deterministic check or comparison is always
  preferred; the model is reached only when native evidence cannot answer.
- **Fail closed.** Without evidence or relatedness: `insufficient`, never a
  fabricated comparison or resolution.
- **Human-only conclusions.** Skills and the orchestrator produce candidates and
  questions; only a reviewer event yields a conclusion.
- **Consent unchanged.** No orchestrator, cache or specialist may treat a saved
  key or historical authorization as consent; re-hash-before-render stays.
- **Versioned behavior.** New routing, follow-up policy and skill behavior carry
  a version; old runs are never reinterpreted.

---

## F. Orchestrator, worker, agent and Skill contracts

### F.1 Definitions (adopted)

- **Worker** — an execution unit that processes exactly one assigned work item
  (deterministic code or one bounded model call). It has **no scheduling
  authority**, no own queue, and no memory beyond the claimed task. It must be
  idempotent and fail closed. [Existing concept.]
- **Skill** — a versioned capability contract (the existing `Skill` protocol) that
  declares applicability, required context, evidence requirements, failure
  policy, and only *existing* task kinds it may schedule; it emits candidates,
  never conclusions, and its routing is pure. [Existing; extended with
  deterministic specialists.]
- **Agent** — a goal-directed component that may *choose its own steps* within a
  constrained assignment. **Not adopted as an architectural primitive.** Where a
  bounded reasoning step is genuinely needed, it is expressed as a Skill with a
  fixed tool/step set and no spawning authority. LLM supervisors, autonomous
  teams and dynamic spawners are **rejected**. [Specialist A.]
- **Orchestrator** — the single authoritative, **deterministic** decision-maker:
  it builds the plan, routes skills, decides follow-up necessity, and synthesizes.
  It runs "between turns" inside the controller, uses the same DB and consent
  gate, and records a versioned durable artifact. [New phase.]

### F.2 Orchestrator contract

```
orchestrator_version: str
inputs:  canonical DrawingModel per page; persisted observations/comparisons/
         findings; relationship graph; skill registry; policy versions
outputs: OrchestrationPlan (durable, versioned):
           - plan: ordered/targeted work items with reasons and dedupe keys
           - skill routing decisions (reuse RoutingPlan)
           - follow-up decisions (per question, with necessity justification)
           - coverage/uncertainty estimate
guarantees:
  - deterministic for a given DB + policy + versions (stable ordering/hashes)
  - no new queue, no new provider gate, no autonomous spawn
  - never deletes or rewrites a persisted candidate or observation
  - every decision is auditable (reason / skip reason) and versioned
```

### F.3 Skill contract (delta from the shipped contract)

Unchanged and **enforced by the runtime-checkable `Skill` Protocol** in
`bim_engine/skills.py`: `skill_id`, `skill_version`, `title_is`, `description`,
`task_kinds`, `applies_to`, `required_context`.

Unchanged but **documented/conventional only (not Protocol-enforced today)**:
`evidence_requirements` and `failure_policy` — defined as plain attributes by the
shipped skills (`skill_dimension.py`, `skill_evidence.py`) and by
[`ENGINEERING_SKILLS.md`](ENGINEERING_SKILLS.md) §2, but not declared on the
Protocol. This is a **pre-existing doc-vs-code discrepancy** (the code is
authoritative); a later stage should either widen the Protocol to enforce them or
keep them explicitly conventional. Optional-by-convention attributes:
`applicability_reason` (read via `getattr`) and `relationship_scope` (default
`False`).

Additions [PROPOSED]:

- `output_schema` — the candidate(s)/questions the skill emits.
- `validation_rules` — deterministic checks each output must pass.
- `uncertainty_policy` — how `unknown`/`insufficient` are represented.
- `provenance_requirements` — the source rows every output must reference.
- `qualification_fixtures` — must-fire **and** must-not-fire cases.
- `deterministic_or_model` — an explicit declaration; a model-assisted part must
  name the existing task kind and the native-evidence gap that justifies it.
- `prerequisite_skills` — declared deps (already expressed via router
  prerequisites).

Non-negotiable: a skill may only schedule existing task kinds; a new behavior
requires a new `skill_version`; a skill never becomes an untracked work
amplifier (it must fail closed to *no work* when it cannot establish
applicability).

### F.4 "Who may confirm what" matrix (frozen)

| Producer | May set at most |
|---|---|
| Deterministic extraction / rules / comparison | `verified_fact` (with a replayable proof) or `insufficient` |
| Model perception task (via a Skill or the pipeline) | `ai_supported_candidate` / `uncertain_observation` |
| Deterministic specialist re-reading bound source spans | may confirm/refute another producer's claim **only** by reading the source, never by restating it |
| Orchestrator / synthesis | may rank, link, merge and raise questions; **never** raises an evidence level |
| Human reviewer | the only origin of a *conclusion* |

No model sets `verified_fact`. No specialist verifies another specialist's claim
by re-asserting it; verification must be a different mechanism reading the same
source, and the producer identity/model is recorded so correlated errors are
detectable.

### F.5 Interaction sequence

```mermaid
sequenceDiagram
  participant O as Orchestrator
  participant S as Skills
  participant W as Provider workers
  participant V as Verification/merge
  participant H as Human review
  O->>S: route over canonical evidence (deterministic)
  S-->>O: candidates + questions (no model unless native gap)
  O->>W: targeted tasks (existing kinds, exactly-once)
  W-->>V: validated observations (provenance-complete)
  V->>V: classify, cross-check, merge, detect contradictions
  V-->>O: verified/candidate/questions
  O->>O: follow-up necessity per question (evidence-driven)
  O->>V: synthesize clusters (rank/link only)
  V-->>H: candidates + unresolved questions + coverage
  H-->>O: decisions (append-only) - the only conclusions
```

---

## G. Canonical evidence model

A durable shared evidence layer so specialists inspect **one** representation
instead of re-perceiving pages.

### G.1 Objects

| Layer | Object | Contents | Status |
|---|---|---|---|
| Source | `Page`, `TextSpan`, `ImageRegion`, `Geometry` | frame/cropbox/rotation, spans with bbox/font/direction, drawing count, (later) vector paths/annotations | Existing; vector/annotations [PROPOSED additive] |
| Identity | `DrawingIdentity` | filename + title-block fields, agreement, discipline, type, scale, revision, area | Existing (+ area field [PROPOSED]) |
| Relationship | `Marker`, `Reference`, `RelationshipEdge` | kind/label/bbox, target id, resolution status (`resolved_*`/`ambiguous`/`absent`/`insufficient`), provenance | Existing |
| Region | `Region` | rect, source (native anchor / model request / comparison gap / coverage), status | Existing (`visual_regions`) |
| Observation | `Observation` | type, normalized value, target, coordinates, `recognition_basis`, `validation_status`, evidence level, producer | Existing (extended with envelope) |
| Comparison | `Comparison` | element/property/direction, state, both-side refs, model-verdict cross-check | Existing |
| Question | `Question` | stable id, engineering question, existing evidence, why insufficient, what new observation would resolve it, status | **New** |
| Candidate | `Candidate` | category, severity `inquiry`, confidence, evidence refs, producer, skill id/version | Existing (findings) |
| Conclusion | `ReviewEvent` | append-only human decision | Existing |

### G.2 Provenance-complete envelope [PROPOSED, Specialist E C1]

Every model-derived claim is stored as an immutable envelope:

```
{ claim,
  source_evidence_refs[],        # spans/ids + their hashes
  corroboration_proofs[],        # matched native text + span coords + file hash
  producer{ provider, model, model_version, prompt_version,
            skill_id, skill_version, task_id },
  input_hash, generation_key, identity_key,
  decode_method,                 # parsed | recovered | salvaged | truncated
  validation }
```

The `materialize` decision consumes only the envelope. `native_text_corroborated`
becomes a **replayable proof object**, not a boolean.

### G.3 Identity vs generation keys [PROPOSED, Specialist E C4]

- **Identity key** — stable across re-analysis: what the evidence *is*
  (`run`, `source_file_sha256`, `page_uid`, `evidence_kind`, normalized value,
  relationship edge).
- **Generation key** — how it was produced: prompt/skill/model versions.

Merge on identity; invalidate on generation change. Explicit invalidation
triggers: source file hash change, page content change, prompt-version change,
skill-version change, model-version change.

### G.4 Evidence distinctions

The model must keep visible the six distinctions the assignment requires:
extracted source data · model interpretation · deterministically verified facts ·
hypotheses · unresolved questions · human-confirmed findings. A model assertion
never silently becomes an engineering fact (the existing ladder is preserved and
strengthened, never relaxed).

---

## H. End-to-end execution design

### H.1 Pipeline

1. **Ingest** (deterministic): discovery (hash) → extraction (spans/geometry) →
   indexing (identity/markers/references) → reconcile (relationship graph).
   *Optionally* harvest `page.annots()` reviewer notes as first-class evidence
   [PROPOSED, Specialist B] and persist vector geometry if qualified [PROPOSED].
2. **Canonical model build** (pure, read-only): project each page into a
   `DrawingModel`; version it.
3. **Deterministic specialist pass** (parallel, zero model calls): view/discipline
   classification, marker-numbering consistency, reference/series integrity,
   marker reciprocity/bijection, scale calibration, dimension consistency (page
   scope), evidence validation. Emit candidates and questions.
4. **Orchestrator plan** (deterministic): combine the graph, skill decisions and
   questions; select only the model tasks that native evidence cannot answer;
   assign reasons and dedupe keys; persist the versioned plan.
5. **Dependency-gated execution** (existing bounded pool): a task is released
   when *its own* inputs are terminal (e.g. a pair comparison after both sides'
   extractions; a tile after its overview), replacing the global band barrier
   while preserving deterministic ordering.
6. **Verification & merge**: classify each candidate via the ladder; cross-check
   model claims against the source; merge compatible evidence (union provenance,
   never sum confidence); surface contradictions; forbid double-counting.
7. **Follow-up decision** (per question; Section I): evidence-driven, versioned,
   audited.
8. **Synthesis**: rank/link candidates by relationship cluster and engineering
   relevance; never delete or merge persisted candidates; never raise an evidence
   level.
9. **Coverage & uncertainty**: emit the machine-checkable coverage/partial object
   and the unresolved-question register.
10. **Human review**: accept/reject/defer; append-only.
11. **Report**: JSON/PDF with provenance, confidence, coverage and unresolved
    questions.

### H.2 Execution graph

```mermaid
flowchart LR
  I[Ingest] --> DM[Canonical model]
  DM --> D1[Det. specialists - parallel]
  D1 --> Q[Questions + candidates]
  Q --> P[Orchestrator plan]
  P --> X[Dependency-gated pool]
  X --> V[Verify + merge]
  V --> F{Follow-up necessary?}
  F -- no --> SY[Synthesize]
  F -- yes: native gap + marginal gain --> P
  SY --> C[Coverage + unresolved questions]
  C --> H[Human review]
  H --> R[Report]
```

---

## I. Intelligent follow-up strategy

This is the direct answer to the DEMO21 failure. **A follow-up is scheduled only
when it is justified by a specific unresolved engineering question and a proven
evidence gap** — never because a model politely set `requires_further_inspection`
on a read the validator already accepted.

### I.1 The question ledger

Every follow-up attaches to a stable `Question` id. The question record answers,
before any spend:

1. What exact engineering question remains unanswered?
2. What evidence already exists (native spans, markers, references, persisted
   observations, comparisons)?
3. *Why* is that evidence insufficient?
4. What new observation would resolve the uncertainty?
5. Has this question already been investigated (question identity/dedupe)?
6. Is the proposed region genuinely different (semantic dedupe, not just a 64 pt
   cell)?
7. Can a deterministic Skill resolve it (preferred)?
8. Can evidence from another drawing resolve it?
9. Is a further model request actually necessary?

### I.2 Necessity predicate (policy v3) [PROPOSED]

A paid crop is eligible only if **all** hold:

- a concrete unresolved subject exists (failed task, validator low-trust read,
  unresolved reference/region, coverage gap, or a comparison gap);
- **no native-evidence explanation exists** (the native layer does not already
  contain the label/reference/dimension being sought);
- the crop yields a **marginal resolution gain** over the image already seen
  (computed from `effective_label_px`, not merely "a strict sub-region");
- the question/region is **semantically new** (normalized identity, not just a
  different grid cell);
- the round budget (tasks/cost), versioned and auditable, is not exceeded.

Anti-amplification: a follow-up's own output is never a seed for the next round;
a question already resolved (by native evidence or another drawing) is not
re-cropped.

### I.3 Bounding and termination

- **Bounded but not blind:** round caps remain as a coarse bound; the real bound
  is the evidence-driven necessity predicate plus a task/cost ceiling measured
  from the run's **own** per-crop cost.
- **Yield-aware stop:** stop a page/round when marginal yield (new, non-duplicate
  observations per crop) falls below a measured threshold.
- **Circuit breaker, not coverage reducer:** anomalous *growth* (workload
  growing without proportional new evidence) **suspends planning and emits
  diagnostics** for diagnosis. It must distinguish a genuine complex-drawing
  workload from a planner defect, and it must **never** silently claim full
  coverage after skipping necessary analysis.
- **Unresolved stays visible:** a genuinely unresolved important question is
  recorded as `open`, explicitly `deferred`, or `needs_human_review` — never
  silently discarded.
- **No permanent `25/page`.** The per-page cap is a policy parameter, not an
  architectural principle; the yield-based rule replaces it as the primary
  control while preserving the `skipped_by_reason` audit.

---

## J. Engineering quality strategy

Quality is measured, not asserted, and "fewer tasks" is explicitly **not** proof
of equal quality (the repo already states this).

- **Coverage accounting.** A machine-checkable `CoverageReport` per scope (page,
  pair, collection): planned vs resolved, tasks by terminal state, unresolved
  questions (quarantined/low-trust/failed/unreadable), and an explicit
  `completeness` verdict with the reason it is not complete. "No error" is never
  reported as "complete".
- **Per-question coverage.** *Implemented (Phase 9).* The coarse scope report is
  complemented by an explicit, fail-closed **per-question projection**
  (`v2_question_coverage.QuestionCoverageLedger`, exposed on the orchestrator
  execution and the DEV report): each engineering question is resolved only by
  canonical evidence that genuinely addresses *that* subject — a broad
  page-readability requirement is distinguished from a subject-specific question; a
  localized crop must contain the subject's source coordinate; and a weak,
  quarantined, whole-page-overview or source-mismatched reading never resolves a
  question. `OrchestratorExecution.engineering_complete()` requires the ledger to
  be complete in addition to all scopes. The ledger is off by default and pure.
- **Recall / precision.** Measured on the existing GT-1..GT-7 fixtures plus a new
  independent holdout (Section L). Any change must hold recall on the must-fire
  cases while not introducing must-not-fire false positives.
- **Evidence strength.** The four-way ladder plus the confirmation matrix
  (Section F.4). A stronger claim requires a stronger, replayable proof.
- **Unresolved-question accounting.** Every question is `resolved` (with the
  evidence that resolved it), `open`, `deferred`, or `needs_human_review`. The
  count of unresolved questions is a first-class report metric.
- **Provenance completeness.** Every candidate/finding is traceable to source
  spans + page/file hash + producer + generation. No anonymous findings.
- **Fail-closed honesty.** A missing/ambiguous input yields `insufficient`, never
  a fabricated comparison.

---

## K. Performance and efficiency strategy

Ordering (fixed): quality → correctness → eliminate unnecessary work → efficient
parallelism → transparent cost.

### K.1 Eliminate unnecessary work first [Specialist C/D]

1. **Per-task output/reasoning policy.** Set thinking/reasoning per task kind
   (keep for whole-sheet discovery; disable/low for bounded extraction/verify/
   region crops), and **record the effective setting in provenance** so
   truncation attribution is verifiable rather than assumed.
2. **Right-size full-page renders** to the provider's normalisation budget while
   keeping region crops at full effective dpi (the crop buys legibility).
3. **Evidence reuse.** Use persisted observations as the comparison substrate
   when both sides are validated (within E's guard); collapse overview/tile
   double-reading; render cache + per-worker document reuse.
4. **Salvage every output array** on truncation (not only `observations`), and
   size output budgets from measured per-kind usage.
5. **Native-first targeted inspection** (policy v3, Section I) so a paid crop is
   only made where native evidence cannot answer.
6. **Semantic dedupe and yield-aware stop** for follow-ups.

### K.2 Pipelining [Specialist D]

- Replace the global priority-band barrier with **dependency-aware readiness
  gating**: release a task when its own inputs are terminal, preserving
  determinism and fail-closed behavior. This overlaps the cross-drawing stage
  with extraction of unrelated pages.

### K.3 Parallelism (last, measured) [Specialist D]

- The default bounded concurrency is unchanged. The bottleneck is provider
  inference latency (~30 s/call), not CPU/SQLite/memory/network (crop ≈35 ms,
  page ≈180 ms). A concurrency ramp is the **only** "send more concurrent
  billable requests" lever; it is a separate, reversible, policy-gated decision
  taken only after work-reduction, behind one global gate with a 429 brake, and
  stopped at the first rung without throughput gain or with rate limits.

### K.4 Telemetry (visibility, not a budget)

Cost/token telemetry remains: calls and tokens; cost by stage and task type;
workload growth; request efficiency (unique new observations per call);
estimated remaining effort; and **anomaly detection** for self-amplifying
planning. Financial measurement **does not dictate** what evidence is examined;
there is no mandatory per-project dollar ceiling or per-increase operator
approval. The only cost-shaped control is the anomaly circuit-breaker for
*abnormal* execution (Section I.3).

---

## L. Comparative evaluation plan

### L.1 Baseline and holdout

- **Baseline:** existing Phase 8/9 synthetic fixtures GT-1..GT-7 and the offline
  qualification artifacts (`snapshots/phase8`, `snapshots/phase9`); recognise
  their limited scope.
- **New independent holdout** (synthetic, built by driving the production
  persistence path, never real client content) covering at minimum:
  dense drawings; many genuine dimension conflicts; equivalent dimensions in
  different units; ambiguous short labels; repeated annotation regions; complex
  cross-drawing references; inconsistent plans vs sections; multiple revisions;
  missing evidence; misleading model-requested follow-ups; truncated responses;
  malformed structured output; multi-round follow-up amplification; collections
  with highly variable drawing complexity.
- **No DEMO21 content is used for new benchmarks, and DEMO21 is never re-run.**

### L.2 Metrics

- Important-discrepancy **recall** (must-fire cases).
- **False positives** (must-not-fire cases).
- **Evidence validity** (share of candidates with complete provenance and a
  legitimate evidence level).
- **Cross-drawing relationship coverage.**
  CR25 note: the V1 cross-drawing revision admission now requires the CORE-Q5
  subject-local printed-callout binding; a page-level note/mention is refused as
  subject identity with `cross_drawing_subject_local_reference_unproven`. The V2
  engine, planner, ledger and comparison policy are unchanged.
- **Unresolved-question accounting** (open/deferred/needs-human counts).
- **Useful tasks vs redundant tasks** (unique new observations per task/crop).
- **Provider requests and tokens** (per stage/kind).
- **Wall-clock performance** and **stability/reproducibility** (byte-identical
  artifacts for identical inputs where determinism is claimed).

### L.3 Acceptance gates (defined before any production change)

1. No regression in must-fire recall on GT-1..GT-7; no new must-not-fire false
   positive.
2. New deterministic specialist checks each ship with a must-fire **and** a
   must-not-fire fixture (GT-8..GT-13 per Specialist B), and the must-fire test
   fails against the pre-change implementation.
3. Every follow-up policy change is pinned by a policy test proving: a
   native-answerable or already-accepted read is **not** re-cropped; a genuine
   native gap **is** eligible; a resolved question is not re-cropped; the
   anomaly breaker halts anomalous growth; unresolved questions remain visible.
4. Efficiency changes (reuse, render sizing, thinking policy, salvage) must show
   the intended metric improved **and** holdout recall flat — a reduction in task
   count alone is not acceptance.
5. **Offline vs live separated.** Offline harnesses make no network/model call
   and are byte-reproducible. Live provider tests are opt-in, require explicit
   content-bound authorization for the exact current content, and never run on
   real client drawings without organizational authorization.
6. Determinism: serial vs dependency-gated vs concurrent execution persist an
   identical content signature on the fixtures (existing determinism tests
   extended).

---

## M. Staged implementation roadmap

Evolutionary, each stage independently verifiable, behind a versioned interface
so current and proposed behavior can be compared on identical synthetic projects.
No stage touches the paused DEMO21 run; no production DB migration without an
additive, version-gated, disposable-copy-validated change.

### Sequencing revision (2026-10-14) — approved Phase 1

The operator approved a **narrower first implementation phase** than the Stage 1
below: the *V2 canonical evidence foundation* (the foundations of Stages 2–4)
implemented as **additive, off-by-default** modules, with legacy behaviour
byte-identical until the documented integration/quality benchmarks pass. The
rationale is that the canonical shared evidence model is the keystone that makes
every later stage safe, and the operator's rule that no new V2 behaviour become
active before qualification takes precedence over the original low-risk-first
ordering.

- **Implemented (Phase 1, this repository state):** the canonical evidence
  envelope and identity/generation keys (Stage 3 foundation),
  `bim_engine/drawing_model.py` (Stage 2 projection), and the
  orchestrator/worker/Skill execution **contracts** (Stage 4 foundation, no
  executor). Off by default; no schema change; no scheduler; no provider gate.
- **Deferred, not cancelled:** the original Stage 1 below (evidence reuse,
  output efficiency, resilience) remains the next efficiency stage; it is
  preserved here unchanged.
- **Unchanged:** the ordering rationale, the acceptance gates (§L.3), and the
  risk register (§N).

### Approved Phase 1 (implemented) — Canonical evidence foundation & orchestration contracts [off by default]

- **Retained:** all execution semantics; the single scheduler, DB, consent gate
  and human-review path. **New (pure, read-only):** `evidence_envelope.py`,
  `drawing_model.py`, `orchestration.py`; four offline test modules.
- **Reuses:** `cross_drawing.py` (projection pattern + view classification),
  `skill_dimension.extract_native_dimensions`, `IndexStore`/`VisualStore` reads,
  `skills.py`/`skill_router.py` (routing is exercised, not changed).
- **Gates:** stable evidence identity; revision/generation invalidation;
  provenance preservation; extracted vs interpreted vs verified separation;
  missing vs insufficient evidence; shared-evidence reuse with no duplicate
  perception; no provider dispatch; no new network/AI import; frozen Phase-5H
  `constants.py` byte-identical; full engine suite green.
- **Explicitly deferred to later phases:** the executor/orchestrator *runtime*,
  the coverage/uncertainty ledger wiring, synthesis, the specialist catalogue
  (S1–S5), vector-geometry/annotation extraction, and the live follow-up
  policy v3 execution.

### Approved Phase 2 (implemented) — Native evidence integration & semantic corroboration [off by default]

- **Retained:** every Phase 1 guarantee, all execution semantics, the single
  scheduler, DB, consent gate and human-review path. **New (pure, read-only):**
  `native_evidence.py` (native-PDF → canonical adapters, explicit incompleteness,
  source regions, `NativeEvidenceBundle`) and `semantic_corroboration.py`
  (replayable semantic verification with a frozen proof-type/claim-kind capability
  matrix and a fail-closed promotion gate); three offline test modules driven by
  **real synthetic PDFs** through the production extract → index path.
- **Reuses:** the production extraction/indexing path and parsers,
  `drawing_model` projection (shared `native_span_anchor_key`),
  `skill_dimension.extract_native_dimensions`, `evidence_envelope`
  (`materialize_allowed`, `proof_binding_violations`), and the deterministic
  Engineering Skills stage (exercised, not changed).
- **Gates:** native text/coordinates/identity/dimensions+units/markers/references/
  relationships/regions/incompleteness reach the canonical model from real PDFs;
  only deterministic producers verify; only claims re-derived from the drawing's own
  evidence — with a valid unit/normalisation, a re-derived entity/relationship
  binding, a bound provenance and a matching normalised value — become
  `verified_fact`; model/ambiguous/unresolved/mislocated/absent claims and
  unprovable evidence kinds stay uncertain/unsupported/unprovable; verification is
  deterministic and a supplied verification is trusted only when bound to the exact
  claim; no provider dispatch; no production-DB mutation.
- **Explicitly deferred to later phases:** the executor/orchestrator *runtime*, the
  coverage/uncertainty ledger wiring, synthesis, the specialist catalogue (S1–S5),
  vector-geometry/annotation extraction, identity/relationship-edge envelopes in the
  projection (their proof types exist and are tested directly), and the live
  follow-up policy v3 execution.

### Approved Phase 3 (implemented) — Evidence-driven specialist planning & routing [off by default]

- **Retained:** every Phase 1/2 guarantee, all execution semantics, the single
  scheduler, DB, consent gate and human-review path. **New (pure, read-only, off
  by default):** `bim_engine/specialist_planning.py` — a gated vertical slice that
  (a) projects the canonical `CollectionModel` into routing contexts, (b) derives
  explicit analysis requirements from the *selected* deterministic Skill routing,
  (c) checks each requirement's canonical evidence prerequisites against the
  shared evidence index (a relationship-scope requirement needs the evidence on
  **both** endpoints), (d) dependency-orders the specialists, (e) executes the
  deterministic engineering analysis where the evidence is sufficient, reusing
  the production rules (`compare_dimension_pairs`, `assess_evidence`,
  `build_dimension_candidate`), (f) preserves structured specialist results,
  candidates, contradictions and unresolved questions, and (g) assembles a
  reproducible coverage/decision record. `FollowUpProposal` records, per
  unresolved question, the existing/conflicting evidence, the exact missing
  information, why a further read could resolve it, whether equivalent evidence
  already exists and the effect on coverage — as a **proposal**, never an
  execution.
- **Reuses:** `drawing_model` (`CollectionModel`/`envelopes`), `evidence_envelope`,
  `native_evidence.extraction_completeness`, `orchestration` contracts,
  `skill_router.SkillRouter`, the two shipped Skills, and the deterministic
  dimension/evidence rules. No page is re-extracted and no model is called.
- **Narrow contract extensions:** `AnalysisRequirement.evidence_scopes()` +
  `resolve_requirements` now require both endpoints for relationship scope;
  `AnalysisRequirement.required_evidence_levels` adds an optional usable-evidence
  allow-list and `resolve_requirements` now admits a candidate only when
  `materialize_allowed`; `SpecialistResult` gained `observations`/`detail`. All
  additive.
- **Gates:** a specialist is never routed merely because a drawing exists (a blank
  page routes no skill); a page whose native extraction is insufficient yields an
  explicit evidence-gap requirement that can never be satisfied by absent
  evidence; coverage is never `complete` while a requirement is unsatisfied or a
  question is open; a model-flagged follow-up is never re-authorized
  (DEMO21 anti-amplification regression); plan/execution are byte-reproducible;
  the module writes nothing, calls no provider and is not imported by any
  production module; full engine suite green.
- **Explicitly deferred:** actual concurrent execution (the contracts expose
  independent requirement keys and dependency edges, but no worker pool is
  introduced); the orchestrator *runtime*/scheduler wiring; coverage/uncertainty
  persistence; synthesis; vector-geometry/annotation extraction; identity/
  relationship-edge envelopes in the projection; the live follow-up policy v3
  execution; and the broader specialist catalogue (S1–S5).

### Approved Phase 4 (implemented) — Orchestrator runtime, concurrent specialist execution & synthesis [off by default]

- **Retained:** every Phase 1–3 guarantee, all execution semantics, the single
  scheduler, DB, consent gate and human-review path. **New (pure, read-only, off
  by default):** `bim_engine/orchestrator.py` — the *runtime* of the deterministic
  orchestrator (component #4) and the synthesis/coverage parts of #8:
  - **Immutable evidence snapshot.** `EvidenceSnapshot` pins the canonical
    evidence (identity/generation keys, per-page source fingerprints, resolved
    pairs) and `assert_snapshot_current` fails closed if the live evidence changed
    after the snapshot — specialists never decide from inconsistent state.
  - **Bounded, dependency-ordered execution.** `dependency_waves` groups
    requirements into deterministic levels; `execute_specialists` runs each wave
    through a bounded `ThreadPoolExecutor` (`max_workers`), isolates worker
    exceptions (status `error`) and supports cooperative cancellation (status
    `cancelled`), and aggregates results by requirement key so the aggregation is
    identical regardless of completion order (verified at 1/2/4 workers). A
    dependent specialist whose prerequisite did not complete is released
    `blocked` (fail closed). No recursive/unbounded spawn.
  - **Deterministic synthesis.** `synthesize` combines compatible observations
    (concordant equal-pairs), preserves provenance (union of skill ids and
    evidence refs), de-duplicates candidate findings by stable identity, detects
    contradictory specialist conclusions (including a candidate its own evidence
    validation did not admit) without resolving them by vote or confidence,
    scoping admission/contradiction identity to the full candidate subject
    (source page + element + property + direction + target page) so an identical
    element label on another drawing cannot interfere,
    distinguishes extracted/interpreted/verified information, keeps every
    unresolved question visible, tracks fulfilled vs unsatisfied requirements and
    names the evidence gaps. It never confirms a defect.
  - **Follow-up policy V3.** `plan_follow_ups_v3` reuses the Phase 3 necessity
    predicate, adds the full §I.1 ledger (source/target refs, missing information,
    defensible reason, prior-investigation evidence, expected information gain,
    testable resolution condition, coverage effect, policy version) and
    de-duplicates by *region identity* so a crop cannot request a crop of itself
    and overlapping specialists cannot independently request the same analysis. A
    region is necessary when *any* of its questions is (the authoritative proposal
    is a necessary member), so a non-necessary question can never suppress a
    necessary inspection, and `prior_region_keys` suppresses earlier rounds.
  - **Planning circuit breaker.** `planning_circuit_breaker` deterministically
    flags/suspends abnormal *non-progressing* expansion (duplicate request,
    re-inspection of an already-investigated question, accelerating expansion
    across consecutive non-progressing rounds, or sustained steady-amplitude
    expansion across three or more non-progressing rounds). Per-round progress is
    a genuine delta (new canonical evidence / resolved questions), never a
    cumulative count. On a trigger it suspends planning and preserves the
    unresolved questions; it never declares the review complete and imposes no
    monetary ceiling or fixed per-drawing limit.
  - **Coverage re-computation.** The orchestrator recomputes availability,
    shared-evidence reuse and coverage from the pinned snapshot
    (`coverage_report`); a caller-supplied coverage/status is never trusted. It
    closes the coarse page-level readability limitation at its boundary: a page
    whose canonical projection was truncated yields a `native_projection_truncated`
    open question (native-only, never a paid perception), keeping coverage partial.
    The execution outcome is folded in: a requirement whose analysis did not
    complete (error/blocked/cancelled) is reported unsatisfied, so a scope can
    never report complete while its specialist failed.
  - **Real-drawing coverage fixes (first live five-drawing trial).** The canonical
    native-text projection budget is sheet-size aware
    (`native_evidence.native_span_budget`, adapter v1.1.0): it scales with the
    sheet's own area relative to an A3 reference, never falls below the configured
    bound and is capped at 8×, so a dense A1 sheet is not silently truncated by a
    fixed 500-span cap. Native dimension element identity (extractor v1.1.0) comes
    only from a structural grid axis — never the ISO drawing-frame ruler ticks or
    section-marker glyphs. An unresolved `dimensions_not_comparable` question
    authorizes a bounded, grounded visual read only when the page carries a located,
    non-quarantined measurement, escalating to a localized crop only when the
    ambiguous annotations form one tight cluster (else the bounded whole-page
    overview, still gated by `allow_whole_page`); replay reuses the durably
    committed request, so no duplicate paid dispatch occurs. Closure stays native:
    a broad page read can never resolve it (only corrected/extended native
    annotation evidence), and it carries a page-scoped non-null `subject_key` so its
    follow-up region cannot collide with other subject-less native questions.
- **Reuses:** `specialist_planning` (the plan and its deterministic executors,
  reused unchanged), `orchestration` (contracts/coverage), `evidence_envelope`,
  `drawing_model`, `cross_drawing`, `native_evidence` and the production rules. No
  page is re-extracted and no model is called (`provider_requests == 0`).
- **Additive contract extension:** `specialist_planning` gained
  `build_shared_analysis`, `execute_single_requirement`, `RequirementOutcome` and
  `coverage_report` (per-requirement execution + one shared derivation) and the
  `error`/`cancelled` status vocabulary. The Phase 3 `run_deterministic_specialists`
  is unchanged.
- **Gates:** concurrent and sequential aggregation are byte-identical
  (1/2/4 workers); a worker failure is isolated and its dependent is `blocked`; a
  dependency cycle fails open deterministically; cancellation is cooperative; a
  stale/source-changed snapshot fails closed; the DEMO21 negative regression holds
  (a large population of model-flagged/already-supported observations yields
  **zero** necessary inspections); a dense genuinely-unreadable collection is
  **not** suppressed (every necessary inspection is still proposed) and does not
  trip the breaker; the orchestrator writes nothing (a SQLite authorizer records
  zero writes), makes no provider request and is not imported by any production
  module; the full engine suite is green.
- **Benchmark (honest).** `tools/benchmark_v2_orchestrator.py` measures the same
  deterministic work at 1/2/4 workers on a 12-sheet synthetic collection (35
  requirements, 23 independent, 2 waves): mean ~10.9 / ~10.9 / ~10.8 ms,
  aggregation identical, 0 provider requests. The deterministic tasks are
  sub-millisecond, so concurrency adds no meaningful speedup; the default remains
  `max_workers=1` and concurrency is available where a workload is genuinely
  heavier (e.g. bounded model tasks, not enabled here).
- **Explicitly deferred:** durable/persistent orchestrator task execution across a
  process restart (the V2 runtime is in-process and does not add a queue or a
  second scheduler); the coverage/uncertainty ledger *persistence*; the live
  follow-up policy v3 *execution* (proposals are recorded, never dispatched);
  vector-geometry/annotation extraction; provider integration; and the broader
  specialist catalogue (S1–S5).

### Approved Phase 5 (implemented) — Controlled integration & comparative engineering qualification [off by default]

- **Retained:** every Phase 1–4 guarantee, all execution semantics, the single
  scheduler, DB, consent gate and human-review path. **New (off by default,
  imported by no production module):**
  - `bim_engine/v2_qualification.py` (`V2_QUALIFICATION_ENABLED = False`) — the
    **A/B qualification harness**. It drives the *real shipped* V1 deterministic
    engineering-skills stage (`VisualController._run_engineering_skills`, null
    provider) and the real `orchestrate` on the **same** synthetic drawings through
    the same extract → index path, normalises both into one comparable shape and
    computes measured metrics (recall, false positives, evidence validity,
    coverage, open-question correctness, follow-up necessity, routing,
    determinism).
  - `bim_engine/v2_lifecycle.py` (`V2_LIFECYCLE_ENABLED = False`) — the
    **durable-lifecycle interface boundary**. It adds no queue and no second
    scheduler: a versioned `V2Checkpoint`; resume is re-derivation from the
    authoritative canonical evidence that **fails closed** on a changed source
    snapshot, an incompatible lifecycle version or a changed plan digest; stop is
    cooperative; partial failure is surfaced; nothing is persisted and no provider
    is called.
  - `bim_engine/v2_provider_boundary.py` (`V2_PROVIDER_DISPATCH_ENABLED = False`)
    — the **provider dispatch-intent boundary**: one versioned, provenance-complete
    intent per justified region (provider/model/prompt/schema/thinking/reasoning/
    output-size) that **dispatches nothing**; two independently routed specialists
    cannot authorize equivalent provider work.
  - `bim_review_engine/tests/_v2_phase5_fixtures.py` (real synthetic drawings
    covering contradictory/equivalent dimensions, complex/absent references,
    plans/sections/details, dense annotations, repeated identifiers, revisions,
    incomplete evidence, incorrect model observations, necessary/unnecessary
    follow-ups, cross-discipline), five offline test modules, and
    `tools/phase5_v2_ab.py` → `snapshots/phase5/v2-ab-qualification.json`.
- **Reuses:** `orchestrator`, `specialist_planning`, `drawing_model`,
  `evidence_envelope`, `skill_router`, the shipped V1 skill stage, the production
  extraction/indexing path and the existing vision configuration/provenance. No
  second pipeline, no second datastore, no scheduler, no provider gate.
- **Measured result (honest):** V2 **matches** V1 on recall and false positives on
  all eight *resolved-relationship* fixtures (it reuses V1's deterministic rules),
  **improves** on coverage accounting, uncertainty/open-question reporting and
  evidence classification, and has **no unexplained regression**; provider
  requests are 0. One **documented divergence** is measured: across an
  *unconfirmed* relationship edge V1 materialises a conflict while V2 (stricter)
  requires a resolved relationship and raises a `relationship_unresolved` open
  question instead; the artifact distinguishes `regression_cases` from
  `divergence_cases`. No live-provider recall/cost claim is made.
- **Gates:** the A/B artifact is offline, deterministic and regression-free; the
  DEMO21 amplification property holds (model flags authorize zero reads; sustained
  non-progressing expansion is detected and suspended; no hard per-drawing limit);
  the lifecycle boundary fails closed and is idempotent; V2 stays off by default;
  production data is untouched; full engine suite green.
- **Explicitly deferred:** durable V2 execution across restart, coverage-ledger
  persistence, live follow-up V3 execution, provider integration (live calls), and
  the broader specialist catalogue (S1–S5).

### Approved Phase 6 (implemented) — Engineering-quality hardening, durable runtime & provider-integration foundation [off by default]

- **Retained:** every Phase 1–5 guarantee, all execution semantics, the single
  scheduler, DB, consent gate and human-review path. **New (off by default, engine
  only):**
  - `bim_engine/v2_engineering_policy.py` — the frozen policy: a *resolved*
    relationship enables the deterministic comparison; an *unconfirmed* one never
    supports a confirmed contradiction; a candidate its own validation did not
    admit is `unvalidated` (never silently `extracted`) and its additional-evidence
    requirement is explicit; native corroboration is derived from the reading's
    basis.
  - `bim_engine/v2_durable.py` — the durable lifecycle on the **existing**
    `Database`: stable `(requirement_id, plan_digest)` identity, idempotent
    planning, exactly-once commitment, crash-safe `recover()`, fail-closed resume,
    explicit `pending/running/completed/failed/blocked/deferred/cancelled` states,
    deterministic coverage reconstruction, and provider-intent idempotency. It adds
    **no** second scheduler and **no** second database; the two additive tables are
    created only by an explicit opt-in (`ensure_v2_durable_schema`), so an installed
    database is untouched by `init_schema` and `SCHEMA_VERSION` is unchanged.
  - `bim_engine/v2_provider_integration.py` — the controlled dispatch path through
    the existing `VisualModelProvider` abstraction (the deterministic
    `ScriptedVisionProvider` mock in this phase): canonical-evidence reuse,
    versioned task provenance, durable no-duplicate-billing, output validation
    (JSON recovery, truncation salvage, malformed/unusable handling) and routing of
    validated observations to the Engineering Skills. A live provider is refused by
    construction.
- **Corrections (with regressions):** `_execute_evidence_validation` derives native
  corroboration from the reading's basis (a model-localised conflict can no longer
  be promoted to a verified fact); `_evidence_class`/`synthesize` classify and
  surface a non-admitted candidate instead of labelling it `extracted`.
- **Gates:** recall/false-positive parity with V1 on every resolved-relationship
  case (Phase 5 + Phase 6 fixtures); the documented `unresolved_relationship`
  divergence and the `visual_only_conflict` gap are recorded, not hidden; the
  durable lifecycle is exactly-once, idempotent, crash-safe and fails closed;
  deterministic at 1/2/4 workers; off by default; production data untouched; full
  engine suite green.
- **Execution status vs engineering completeness (frozen contract).**
  `OrchestratorExecution.status` is the *execution* outcome only: `completed`
  means every planned requirement ran to a terminal success. It is a pure
  function of the specialist results and never of the engineering question set
  (a plan that executes no requirement is `insufficient` whether or not a
  question is open). Engineering completeness is a **separate** signal carried
  only by the coverage ledger, exposed authoritatively as
  `OrchestratorExecution.engineering_complete()`: a scope is complete only when
  every requirement is satisfied and **no** question is unresolved, so a run can
  be `completed` while coverage stays `partial`. A run with unresolved mandatory
  engineering questions must never be presented as a fully completed engineering
  review; consumers that answer "is the review complete?" must use
  `engineering_complete()` (or the coverage ledger), never `status`. Locked by
  `tests/test_v2_phase6_status_vs_coverage.py` across the engine, qualification,
  durable-lifecycle and run-status-view consumers.
- **Explicitly deferred (requires a separate, explicit authorization):** live
  DeepSeek calls (a synthetic qualification procedure is specified but not
  executed), coverage-ledger *persistence* wiring into the UI/report, the broader
  specialist catalogue (S1–S5), and vector-geometry/annotation extraction.
  The coverage-ledger *persistence and GUI wiring* is deferred in full: the shipped
  GUI completion checks remain bound to the legacy V1 `visual-status` artifact
  (`desktop/src/views/verkefni.ts`, `jobs.rs::classify_visual_incomplete`) and no V2
  module feeds the GUI. A final adversarial review (2026-10-14) hardened
  coverage/suspension honesty and the durable lifecycle; see the
  `PHASE6_V2_REPORT.md` addendum and `CHANGELOG.md`.

### Stage 0 — Architecture package and benchmark scaffolding (this deliverable)

- **Retained:** everything. **Replaced:** nothing. **New:** this document,
  specialist reports, ADR.
- **Fixtures:** design the new holdout specification.
- **Gate:** proposal reviewed and accepted; no production code changed.
- **Risk:** none to production.

### Stage 1 — Evidence reuse, output efficiency, resilience [Specialist C/D, lowest risk] *(deferred to a later phase; see the 2026-10-14 sequencing revision above)*

- **Retained:** all execution semantics. **Refactored:** rendering/request build,
  truncation salvage, output-budget selection.
- **New abstractions:** none required; policy/config + provenance recording.
- **Changes:** per-task thinking policy (recorded); salvage all output arrays;
  per-kind budgets from measured usage; right-size full-page renders; render
  cache + document reuse; comparison observation reuse (within E's guard).
- **Fixtures/gates:** L.3 (4); prove recall flat and the target metric improved.
- **Compatibility:** additive; no schema change required. **Risk:** quality if
  reasoning is disabled incorrectly → per-kind allowlist + recall A/B.
- **User-visible:** longer effective coverage per spend; fewer truncations.

### Stage 2 — Canonical Drawing Model + native-first planning [Specialist C]

- **Retained:** extraction/graph. **New:** `drawing_model.py` (pure, read-only,
  versioned).
- **Fixtures/gates:** projection determinism (stable hash, pinned version);
  native-gap predicate must fail *open to inspection*, never to "resolved".
- **Risk:** projection drift → determinism test; completeness of native rows.

### Stage 3 — Deterministic engineering specialists + evidence envelope
[Specialist B/E]

- **Retained:** `rules.py`, `skills.py`, `skill_router.py`. **New:** proven
  deterministic checks (prefer `Rule` subclasses); S1–S5 as versioned skills
  where appropriate; the provenance-complete envelope and the confirmation
  matrix.
- **Fixtures/gates:** GT-8..GT-13 must-fire/must-not-fire; L.3 (1)(2)(5).
- **Risk:** false positives → inquiry-only severity, fail-closed, per-sheet
  scoping; scope creep → defer geometry/pixel→mm until evidence exists.

### Stage 4 — Engine-owned orchestrator, follow-up policy v3, dependency gating
[Specialist A/D]

- **Retained:** one scheduler, one DB, one consent gate. **Replaced:** the
  bridge-level round loop moves into the engine as a bounded, evidence-driven
  loop.
- **New:** versioned OrchestrationPlan artifact; question ledger; necessity
  predicate; yield stop; anomaly circuit-breaker; dependency-aware gating.
- **Fixtures/gates:** L.3 (3)(6); determinism preserved; pause/resume/recovery
  unchanged; version-gated resume.
- **Risk:** over-complex gating → determinism/deadlock tests (fail-closed
  release on permanent prerequisite failure); amplification drift → hard
  ceilings recorded as versioned events.

### Stage 5 — Coverage/uncertainty ledger, synthesis, UX/reporting [Specialist A/E]

- **New:** machine-checkable CoverageReport; unresolved-question register;
  deterministic synthesis (rank/link only); provenance/coverage in results and
  PDF.
- **Gate:** an engineer can see, per drawing, what was inspected, what is
  unresolved, and why; "partial" is explicit.
- **Risk:** synthesis over-fits → it may only rank/link, never delete/merge.

### Stage 6 — Qualification, independent adversarial review, release

- **Gate:** full suites (Python/Rust/TS/layout), frozen-artifact guard green,
  benchmark gates met, independent adversarial review of every confirmed
  correctness/security defect fixed, Installed DEV validation on the actual GUI
  with **synthetic** data, DEMO21 and production state byte-identical before/
  after. Optionally, a measured concurrency ramp as a separate decision.

**Migration principle:** migrate tested capabilities rather than rebuild working
components; a new behavior is a new version, never a silent reinterpretation.
### Phase 7 -- Controlled runtime integration & synthetic end-to-end qualification

- **New module:** `bim_engine/v2_dev_runtime.py` (off by default;
  `V2_DEV_RUNTIME_ENABLED = False`). Every entry point fails closed unless the
  process sets `BIM_V2_DEV=1` (development/testing only). No production module
  imports it.
- **Synthetic-data allowlist (final-review correction).** Even when enabled, every
  entry point (`run_v2_dev_analysis`, `run_v2_dev_rounds` and the
  `v2_dev_status|recover|pause|stop|cancel|resume` lifecycle helpers) refuses to
  run unless **every** directory it writes to is inside an explicitly authorized
  synthetic root (`BIM_V2_SYNTHETIC_ROOTS`, a `os.pathsep`-separated path list)
  and is not a known installed/portable production data root
  (`%LOCALAPPDATA%\Teikningayfirferd`, `%USERPROFILE%\.teikningayfirferd`). The
  database actually written to is authorized independently of the configured data
  dir, so a caller cannot authorize one directory and operate on another. The
  bridge `v2-dev-*` commands apply the same check before opening any database.
  Installed production and SLN21 data are therefore excluded by construction,
  including for a future live synthetic pilot.
- **Cooperative cancellation during perception (final-review correction).**
  Cancellation is honoured *during* rendering (no further page is rendered) and
  *during* provider dispatch (no further region is dispatched); a cancel that
  arrives mid-render stops the paid dispatch entirely, and `run_v2_dev_rounds`
  checks the cancel between rounds. Regions not dispatched stay necessary and
  unresolved, so coverage cannot over-claim.
- **Whole-run usage accounting.** A live run may execute more than one pass (an
  overview pass, then an evidence-driven localized-escalation pass). Usage is
  therefore aggregated over **every executed pass**
  (`v2_dev_runtime.aggregate_run_accounting`), never read from the final pass
  alone: genuinely new external requests and durable reuse are summed separately
  (a reused response replays the original read's usage and is never re-billed),
  and the provider-reported cost (`measured_cost_usd`) is kept distinct from the
  conservative peak `estimated_cost_usd` upper bound. The bridge records the same
  aggregate in the analysis-mode record, so the run summary, the review contract
  and the durable ledger agree. No arbitrary request/spending ceiling is imposed.
- **One integrated path, no parallel stack.** It reuses, unchanged: the
  canonical evidence the shipped `ProcessingController`/`IndexingController`
  produced; the durable lifecycle `V2DurableRun` (additive `v2_*` tables, no
  migration, `SCHEMA_VERSION` unchanged); the deterministic orchestrator
  `orchestrator.run_from_plan` (bounded dependency waves); the Phase 6 provider
  boundary `dispatch_provider_requests`; and the shipped page renderer.
- **Honest, orthogonal reporting.** `V2DevReport` carries `execution_status` (a
  pure execution signal) beside coverage-derived `engineering_complete` and
  `partial_coverage`. A technically completed execution is never presented as a
  completed engineering review while a mandatory question is open.
- **Provider path (mock only).** Necessary follow-up regions are rendered with
  the real renderer and dispatched through the existing `VisualModelProvider`
  abstraction with a deterministic instrumented mock; canonical evidence is
  checked first and every committed result is persisted, so an identical request
  is reused rather than re-billed. A declared live provider is still refused.
  No network call is made in this phase.
- **Lifecycle.** Pause/Stop/Resume via the durable cooperative flags; `recover()`
  re-queues exactly the in-flight (`running`) row; `cancel()` is terminal and a
  cancelled run cannot be resumed or committed.
- **Surface.** Bridge commands `v2-dev-run|v2-dev-status|v2-dev-recover|
  v2-dev-control` (all env-gated) and Rust commands `v2_dev_available`,
  `v2_dev_run`, `v2_dev_status` (env-gated); a minimal DEV-only UI panel is shown
  only when `v2_dev_available` is true, so it never appears in a production
  process.
- **Guarantee boundary.** Exactly-once **durable result commitment** is
  guaranteed; provider-side exactly-once execution after a crash during an
  in-flight external request is not (it needs provider-supported idempotency).
- **Anticipated predecessor:** Phase 6 (`PHASE6_V2_REPORT.md`). Report:
  `PHASE7_V2_REPORT.md`.

### Phase 8 (preparation) -- First live DeepSeek synthetic pilot: adapter & authorization gate

- **New module:** `bim_engine/v2_live_pilot.py` (not imported by any production
  module). It is the single sanctioned live path: it builds the *existing*
  `DeepSeekVisionProvider` through `bim_engine.vision.build_provider` (credential
  from `DEEPSEEK_API_KEY` in the process environment, never printed/exported/
  stored) and dispatches through the Phase 6 boundary. A live provider is admitted
  only with an explicit `LivePilotAuthorization`; the default refusal of unapproved
  live execution is unchanged.
- **Authorization (narrow, explicit, auditable, bounded).** All of: `BIM_V2_DEV=1`;
  the data dir inside `BIM_V2_SYNTHETIC_ROOTS` (fail-closed allowlist, production
  roots denied); `BIM_V2_LIVE_PILOT=1` with `BIM_V2_LIVE_PILOT_ID`,
  `BIM_V2_LIVE_PILOT_CONTENT` (the exact `pilot_content_fingerprint` of the run's
  pinned source collection), `BIM_V2_LIVE_PILOT_MAX_REQUESTS` (a positive ceiling)
  and, only when the experiment must exercise the Phase 9 localized regime,
  `BIM_V2_LIVE_PILOT_LOCALIZED=1` (default off; the declared regime is enforced and
  an over-broad `localized_escalation` fails closed). An environment variable alone
  never admits a live provider: the
  content binding and the ceiling are checked against the *actual* evidence before
  anything is rendered or transmitted.
- **Bounded scope.** The ceiling counts cumulative external attempts across the
  whole pilot database (`V2DurableRun.provider_request_count_experiment_wide()`),
  so neither repeated invocations nor a new `run_id` can multiply it; exhaustion
  leaves the remaining regions necessary and *unresolved*
  (`OUTCOME_BUDGET_EXHAUSTED`), never silently dropped. `max_retries=0` makes the
  ceiling exact. One active dispatcher (sequential).
- **Synthetic qualification.** `tests/_v2_pilot_fixture.py` (3 generated sheets),
  `tests/test_v2_live_pilot.py`, `tools/v2_pilot_manifest.py` (offline manifest),
  `tools/v2_live_pilot_run.py` (the single gated live entry point).
- **Guarantee boundary.** Exactly-once durable result commitment is preserved;
  provider-side exactly-once delivery/billing is not claimed. The boundary is not
  a sandbox (documented).
- **Status:** preparation implemented, mock-qualified and independently reviewed;
  **no live request has been made**. A separate, explicit operator authorization
  of the exact proposed pilot is required before any external DeepSeek call.
  Report: `V2_LIVE_PILOT_PREP_REPORT.md`.

### Phase 8 (executed) -- First live DeepSeek synthetic pilot (one authorized run)

- **Executed** under explicit operator authorization against a disposable
  synthetic root. Baseline `b6e2859`; correction revision `e4272e2`. Exactly two
  external `deepseek-flash` attempts (ceiling 3; `max_retries=0`), both against the
  single necessary (scanned-sheet) region, both validated `unusable_response`
  (no admissible observation). The planted native conflict `GRID A-B` 7200 vs 7500
  was detected with **zero** provider dependency and no false positive.
- **Defect found and corrected.** The pilot report path read `provider.telemetry`
  unconditionally (only the mock exposes it); the first live run crashed *building
  its report* after the paid request. Fixed in `v2_dev_runtime.py` (defensive
  read), with a regression that fails pre-fix; independently reviewed and committed
  (`e4272e2`). No gate, authorization, credential boundary, request ceiling,
  content binding or durable exactly-once semantics changed.
- **No committed provider result** was produced, so the scanned sheet remains a
  correctly-preserved open question (`execution_status=insufficient`,
  `engineering_complete=false`, `partial_coverage=true`). Cumulative external
  attempts: 2 of 3.
- **Verdict:** LIVE SYNTHETIC PILOT **PARTIALLY PASSED**. Report:
  `V2_LIVE_PILOT_REPORT.md`.

### Phase 8 (remediation) -- live-pilot response-contract correction (no live call)

- **Diagnosis (proven offline).** Both live responses were `unusable_response`
  because the V2 dispatch request carried **no output schema and no evidence
  contract**: `v2_provider_integration.build_provider_task` sent a one-line user
  prompt (the shared, versioned discovery schema was never included), so the model
  could not know the mandatory `observations[].text_seen` / `evidence_text` fields —
  the exact gate that rejected all seven of its readings. A second, latent adapter
  defect: the V2 dispatch supplied a bare `ValidationContext` (no render, no render
  regime, no native text), so even a schema-perfect reading could not be
  coordinate-mapped and a genuine localized label read was quarantined as
  overview-only text. The evidence ladder was **not** weakened: the observed failure
  shape is still rejected.
- **Corrections.** A versioned `region_read_user_prompt`
  (`V2_REGION_READ_PROMPT_VERSION`, part of the request fingerprint) embeds the
  shared schema plus an explicit evidence contract; a necessary V2 read supplies the
  real validation context (render transform, render kind, native text,
  known/manifest/allowed identifiers). The render regime stays the honest
  `page_overview` — a necessary region is the whole page, and a whole-page image is
  not a localized crop, so a short numeric label read from it is quarantined rather
  than trusted (a genuinely localized crop is required to trust a short label). See
  `V2_LIVE_PILOT_REMEDIATION_REPORT.md`.
- **Diagnostic capture.** A default-off, synthetic-root-confined, credential-free
  pilot capture (`v2_diagnostic_capture.py`) retains the raw response for a *future*
  authorized synthetic pilot only; it never touches canonical evidence.
- **No live request** was made in this remediation. V2 remains off by default.
- **Verdict:** READY FOR SECOND LIVE SYNTHETIC PILOT AUTHORIZATION.


### Phase 8 (implemented) -- Canonical visual-evidence integration (off by default)

- **Diagnosis (proven offline).** The second live pilot committed twelve
  source-bound, schema-valid observations durably, but the V2 DEV runtime never
  **materialised** them into the canonical `visual_observations` evidence model,
  so the scanned sheet stayed unresolved and coverage stayed partial. No second
  evidence model was needed: the correction is one adapter
  (`v2_evidence_materialization.materialize_provider_outcomes`) that routes the
  *already validated and committed* provider observations into the shipped store
  under the shipped provenance and authority rules.
- **Materialisation.** Each row retains page/drawing identity, the provider
  request fingerprint (durable lineage), region provenance, image + PDF
  coordinates, provider/model/prompt/schema versions, confidence/uncertainty and
  its validation classification. A model observation is never promoted: the
  envelope projection caps it at `ai_supported_candidate` and a quarantined read
  becomes `unsupported`. Idempotent: `INSERT OR IGNORE` on
  `(deterministic visual_run_id, observation_fingerprint)`, so a replayed durable
  event stores nothing new.
- **Consumption.** After materialisation the deterministic synthesis is
  re-derived over the enriched canonical evidence (same planner/orchestrator, no
  provider dispatch), so a trusted read closes the page's readability gap and a
  collection scope can complete, while a quarantined short label stays a visible
  open question and coverage stays honestly partial. The evidence-validation
  skill now declares a *disjunction* prerequisite (`SKILL_ANY_OF_EVIDENCE_KINDS`:
  `native_dimension` **or** `visual_observation`), so a raster-only page is not
  forced to supply a native dimension it can never have; the evidence *level*
  bar is unchanged.
- **Durable identity.** The DEV runtime durable plan identity is now run-scoped
  (`dev_plan_digest`) and **source-bound** (`source_snapshot_id`): enriching the
  canonical evidence is not a replan (committed results are never orphaned),
  while a changed source file still fails closed. `reopen_deferred` re-queues
  only `deferred` requirements whose missing evidence has now been supplied
  (never `completed`/`cancelled`, never a cancelled run). The crash/restart
  helper delegates to the same identity, so a restart reproduces the same
  evidence and coverage.
- **Consent.** `pilot_content_fingerprint` is now purely source-bound (page
  source SHAs + projection schema version): materialising derived evidence can
  no longer invalidate an operator's content consent, while a changed source
  file still does.
- **Boundary.** V2 remains off by default; no live request; no change to the
  paused SLN21 run, the installed data, or the DEMO21 fixtures. See
  `PHASE8_CANONICAL_EVIDENCE_REPORT.md`.
- **Verdict:** IMPLEMENTATION GATES PASSED -- READY FOR ADVERSARIAL REVIEW.


---

### Phase 9 (executed) — live DeepSeek V4.1 Flash qualification + corrective action (offline; no live call in the correction)

The authorized live qualification ran on the 14-sheet synthetic collection: 23
external attempts, 3/3 native discrepancies found, correct overview readings, but
**13 genuine localized crop requests and zero admitted localized observations**,
**seven redundant whole-page retransmissions**, and pending follow-ups growing
**20 → 41**. Verdict: PARTIALLY PASSED.

**§M.1 Root cause of the rejected crop coordinates (proven).** The localized
crops were supplied as ~121×121 px PNGs (72 pt at 120 dpi). The response contract
never stated the image dimensions or the coordinate origin/units, and described a
bounded crop as "the entire page". The model answered in its own image-independent
frame (e.g. `image_x=260, image_y=560`; two records used a ~512 grid, two a ~1000
grid). The shipped containment validator correctly rejected every reading. This
was a **contract** defect, not a validator, transform or rendering-resolution
defect. Evidence: `diagB/provider_diagnostics.json` records 0, 4, 7, 9, 12, 14, 18,
19 all out of frame; the DB shows the 72 pt clips.

**§M.2 Corrected localized response contract (implemented).** New versioned module
`bim_engine/v2_localized_contract.py`
(`LOCALIZED_CONTRACT_VERSION = "1.0.0"`): the prompt now states the exact supplied
image width/height, the top-left pixel origin and units, and offers an explicit
**declared normalized `[0,1]`** coordinate space plus a normalized bounding box.
`apply_coordinate_contract` maps a *declared* normalized point/box to image pixels
using the stated dimensions **before** the shipped validator runs, so the frozen
validator performs the PDF mapping and containment check unchanged. Fail-closed:
an out-of-range normalized value yields no coordinate, and an out-of-bounds **raw
pixel** is never reinterpreted as normalized (no guessed rescale). Prompt version
bumped `V2_REGION_READ_PROMPT_VERSION = "3.0.0"`.

**§M.3 Rendering resolution (implemented).** Localized crops render at
`LOCALIZED_CROP_DPI = 300` (72 pt → ~301 px) instead of 120 dpi (~121 px), with a
deterministic legibility record (`localized_crop_legibility`, `MIN_LEGIBLE_CROP_PX`)
and `LOCALIZED_INSPECTION_VERSION = "2.0.0"` (part of the request identity). The
source clip is unchanged (a real bounded region, never enlarged).

**§M.4 Content-aware reuse (implemented).** The dispatch loop computes a
content-level key (page + image SHA-256 + regime + clip + contract/provider/model)
and, before any budget check or external call, reuses an already-obtained read of
the *same content* (`OUTCOME_REUSED_CONTENT`); a new question identifier no longer
justifies re-transmitting identical pixels. Distinct crops have distinct clips/SHAs
and are never conflated. A bounded content attempt budget
(`MAX_CONTENT_ATTEMPTS`) stops re-paying for a permanently unreadable region.

**§M.5 Follow-up fan-out control (implemented).** `FOLLOWUP_NECESSITY_POLICY_VERSION
= "4.0.0-engineering-relevance"`: a weak (low-trust) reading authorizes a paid
re-inspection only when it is **engineering-relevant** (a measurement/reference
type, a unit, or a ≥3-digit / decimal quantity). A bare grid marker/fragment
(`A`, `1`, `B`) stays recorded and audit-visible but is not, on its own, a
mandatory inspection.

**§M.6 Model-dependent discrepancy fixture and the completed localized-dimension
bridge (E-1).**
`tests/_v2_corrective_fixture.py` plants a cross-drawing conflict that is
undetectable natively: `native-a.pdf` (native `GRID A-B = 9400`, default unit mm)
vs a raster-only `scan-b.pdf` (`GRID A-B = 9700`), with a matching control band
(`GRID B-C = 5000`) and unrelated nearby grid labels (the raster sheet carries no
native text layer).
`test_v2_corrective_model_dependent.py` proves native-only misses it and that a
correctly validated localized reading supports the deterministic comparison
function the skill calls (`compare_dimension_pairs`).

**E-1 completion (this change).** The confirmed gap was that the V2
`dimension_consistency` specialist gathered only native dimensions
(`drawing.dimensions`), so a trusted localized visual observation was never
converted into a `DimensionObservation`. That bridge is now wired end-to-end:

* **Canonical adapter — `skill_dimension.canonical_dimension_from_observation` /
  `localized_dimension_observations` (`DIMENSION_ADAPTER_VERSION = 1.0.0`).** It
  converts a canonical observation into a comparison-ready `DimensionObservation`
  **only when** it is simultaneously: a `dimension` reading; trusted (a validation
  status that may be trusted); acquired from a genuine **localized crop**
  (`render_kind == "region"`, never a whole-page overview); bound to the page's
  **current source-content fingerprint**; located **inside** the crop that was sent;
  associated with a **specific engineering element** that resolves to a recognised
  grid span (so the direction is derived deterministically from the element label —
  the same rule the native extractor applies; a non-grid element is refused); and a
  **single, valid, non-ambiguous length measurement** (printed unit, model-declared
  unit, or the drawing set's declared default). It reuses the existing
  `classify_dimension_text` parser and unit normalisation — there is no second
  parser, no parallel dimension store and no second comparison. It also applies the
  shared rule-set guards: a **bare single-digit token with no printed unit** (a
  grid bubble / marker glyph) is refused, and a **printed/declared unit
  disagreement** is refused (the shipped model contract quarantines it) rather than
  silently resolved, and the adapter honours **both** the validation status and the
  structured evidence level (a structurally quarantined reading is refused, exactly
  as the canonical envelope authority quarantines it). Otherwise the observation
  stays canonical evidence / a human-review candidate (fail closed).
* **Planner — `specialist_planning` (`SPECIALIST_PLANNER_VERSION = 1.2.0`).** The
  dimension specialist's evidence prerequisite becomes a disjunction
  (`SKILL_ANY_OF_EVIDENCE_KINDS`): a native dimension **or** a correctly admitted
  localized model dimension at `ai_supported_candidate` or better.
  `resolve_requirements` selects alternatives deterministically **by declared kind
  order** (native before model), so a native-only result is never relabelled
  `interpreted` merely because an unrelated model observation shares the page. The
  routing context (`build_skill_contexts`) and the specialist's own observations
  (`_observations_for_page`, `_all_observations`) include the adapter's dimensions,
  so a raster-only page with a trustworthy localized dimension is routed and
  compared exactly like a natively readable page. The planner version, not the
  skill version, is bumped: the skill's deterministic rules are unchanged, and
  `SKILL_DIMENSION_CONSISTENCY_VERSION` cannot change because `constants.py` is a
  frozen Phase 5H artifact (a known limitation, recorded in the CHANGELOG).
* **Evidence authority.** A conflict resting on **any** model-localized side is
  classified as an AI-supported candidate (`evidence_authority =
  ai_supported_candidate`, report `evidence_class = interpreted`), never a verified
  native fact: the evidence validator derives a conflict's native corroboration from
  **both** sides (`_execute_evidence_validation`), and the synthesis classifies a
  candidate from the candidate's **own** declared model side
  (`classify_candidate_evidence(..., model_involved=...)`), so the reported authority
  never depends on which prerequisite envelope a page happened to satisfy. A
  model-supported candidate is always `interpreted` (never `verified`/`extracted`),
  matching the pre-existing precedence in which model-produced evidence outranks the
  admission check; it can never be raised to `verified`. `build_dimension_candidate`'s
  uncertainty text states the visual component requires human verification. Two
  observations from the same acquisition are never counted as independent sources;
  one observation may support several requirements but never implies additional
  verification.
* **Prompt contract — `V2_REGION_READ_PROMPT_VERSION = 3.1.0`.** The localized
  region read now instructs the model, for a `dimension`/`elevation_marker`, to
  report the element it measures (`element_identifier`), its `property` and its
  printed `unit`, and to omit the element rather than guess (a dimension with no
  identified element is recorded but not compared). The revised prompt/coordinate
  contract is **proven offline only** — it has **not** yet been followed by real
  DeepSeek.

`tests/test_v2_corrective_e1_dimension_bridge.py` proves the bridge end-to-end
through the real parser/validator/materializer/skill (planted discrepancy detected
as `interpreted`; matching control band and unrelated elements produce no finding;
out-of-frame coordinates fail closed; replay is idempotent and re-dispatches
nothing). A new PROPOSED, content-bound manifest
(`snapshots/phase9-corrective/deepseek-requalification-manifest.json`) is prepared
for a future, separately authorized run; it does **not** amend the previous
authorized manifest and authorizes nothing.

**Current CR22 implementation note (2026-11-10).** The shipped planner is
`SPECIALIST_PLANNER_VERSION = 1.9.0`, the canonical drawing model is `1.4.0`, the
V2 comparison contract is `1.2.0` and the durable runtime is `1.3.0`. The drawing
model now projects the already-admitted general printed-dimension annotation
subjects, and the V2 plan/routing/execution path consumes the existing shared
section/detail sibling relation with a mandatory exact subject allow-list. The
V2 duplicate of a V1 value-specific claim is retained as provenance and not
counted twice. The historical versions and design reasoning above are preserved
as the record of the earlier phases; see `CONSTRUCTION_REVIEW_22_*` for the
current evidence and limitations.


**§M.7 Durable findings (assessed — projection design, not a gap).** The V2 dev
report's `findings` list is an **advisory projection** recomputed deterministically
from canonical evidence; it is deliberately not a second source of truth. The
**authoritative** candidate findings are durably persisted by the production
pipeline (Phase 3 detection → `findings`; Phase 4 visual discovery →
`visual_findings`). `test_v2_corrective_findings_durability.py` shows the
projection is recomputed identically from canonical evidence after reopening the
database.

**§M.8 Independent adversarial review findings and corrections.** A focused
independent review (three reviewers across coordinate geometry, reuse/fan-out and
evidence/durability) confirmed and this change fixed: (F1) normalized mapping used
the *render* pixels while the shipped validator expects the **provider-delivered**
frame — now `geometry_from_render` records `provider_img_*` so a downscaled render
maps correctly; (F3) a refused normalized coordinate was admitted coordinate-less —
it is now **discarded** (fail closed); (F6) an explicit `pixel` space was overridden
by an echoed box — now honoured verbatim; (F5) the truncation/salvage path bypassed
the contract — now applied; (C1) the content attempt ceiling counted rows not
attempts — now sums the durable `attempts` column; (F4) the contract version was
not in the request/content identity — now included; (C4/C5) the relevance filter
treated a suffixed marker ("1A") as a measurement — now requires a real length
family. The §M.6 localized-dimension bridge (E-1) — the one remaining confirmed
gap — is **now completed** (see §M.6 "E-1 completion"); the Phase 9 corrective
action's own review findings are recorded here. See
`PHASE9_CORRECTIVE_ACTION_REPORT.md`.

**Boundary.** V2 remains off by default; no live request in this correction; the
frozen Phase-5H artifacts (`constants.py`, `visual_schema.py`,
`visual_controller.py`) are unchanged; no change to SLN21/DEMO21/installed data.

**§M.9 Visual-to-element binding (the E-1 follow-up).** The targeted live
qualification at revision `e663f5c` proved the E-1 bridge *reachable* but
demonstrated its remaining defect: the model read the raster dimensions correctly
(2/2 values, 2/2 in-frame coordinates) but produced **0/2 element bindings**,
because the E-1 adapter accepted a *declared* `element_identifier`. Reading a
dimension is not the same as knowing what it measures.

* **Root cause.** Two faults. (1) The corrective fixture drew the numbers with no
  grid lines, no dimension lines, no extension lines and no nearby axis bubbles, so
  a localized crop around a value contained only the number and DeepSeek correctly
  refused to invent an element. (2) Independently, the adapter would have accepted
  any syntactically valid grid span the model asserted, without checking it against
  source geometry — a value could be bound to `GRID A-B` merely because the
  inspection task (or the model) said so.
* **Realistic geometry fixture — `tests/_v2_realistic_fixture.py`.** A
  byte-deterministic plan fragment with drawn vertical/horizontal grid lines, grid
  bubbles, a dimension line per span (extension lines + arrowheads + value),
  a default-unit note, and *unrelated* nearby values (an equal `GRID C-D` band, a
  local detail measurement, a bare marker). A native-readable reference sheet
  (`native-a.pdf`, `GRID A-B = 9400`) pairs with a raster-only corresponding sheet
  (`scan-b.pdf`, no text layer, `GRID A-B = 9700`); `GRID B-C = 5000` on both is the
  matching control. Ground truth (`PLANTED_CONFLICT`, `CONTROL_BAND`,
  `UNRELATED_VALUES`) is declared in the module, never passed to the model, request
  or adapter. Native text extraction is proven unable to recover the raster value.
* **Binding verification — `bim_engine/v2_element_binding.py`
  (`ELEMENT_BINDING_VERSION = 1.0.0`).** A model-proposed element is admitted only
  when it is **verified against the located grid-axis labels of the same
  acquisition**: both bounding labels must have been located in the crop, they must
  lie on one grid band, and the value's source coordinate must lie between them
  along the span direction. An isolated number (no located labels), a mis-bound
  element, labels on different rows, or a value not bracketed by its claimed span
  is refused with a machine-readable reason — never guessed. This is a bounded,
  geometric consistency check over already-located observations; it introduces no
  parallel engineering graph.
* **Context-aware crop — `v2_localized_inspection`
  (`LOCALIZED_INSPECTION_VERSION = 2.1.0`).** A *dimension* subject is escalated
  with the wider `DIMENSION_CONTEXT_PT` (150 pt) so the crop genuinely contains the
  dimension geometry and its bounding bubbles; other subjects keep the default
  context. The chosen context is part of the request identity (`region_digest`).
  One wider localized crop is preferred over inventing a composite two-view
  coordinate system. **Documented bound:** the geometric binding rule is
  crop-independent and supports wide spans, but a span much wider than
  `2 x DIMENSION_CONTEXT_PT` cannot fit in one crop and stays an unresolved
  observation (never a guess); widening the constant is a measured-live policy
  decision, not assumed here.
* **Independent review corrections (this change).** A focused adversarial review
  (geometry/binding, provenance/authority, backlog/observability) confirmed and this
  change fixed: non-finite (NaN/inf) label or value coordinates could silently skip
  the band/bracket checks — now rejected; the pipeline-diagnostics counters are now
  derived independently per stage from the admission reason (a coordinate-less
  reading is no longer counted as "coordinate passed"; a non-grid element is no
  longer counted as "value parsed"/"unit established"), and the human-verification
  count uses the finding evidence vocabulary; and the coarse scope gate
  (`build_coverage`) now excludes advisory questions so it agrees with the
  per-question ledger.
* **Adapter & prompt.** `skill_dimension` (`DIMENSION_ADAPTER_VERSION = 1.1.0`)
  verifies the binding only when acquisition context is supplied, and
  `localized_dimension_observations` (the production entry) always supplies it
  (production fails closed). `V2_REGION_READ_PROMPT_VERSION = 3.2.0` instructs the
  model to report every visible grid-axis label as its own located `visible_text`
  observation and to bind a value only to a span whose two bounding labels it can
  see. AI-supported evidence is never promoted to a verified fact; the native side
  keeps its independent authority.
* **Question backlog correction — `v2_question_coverage`
  (`V2_QUESTION_COVERAGE_VERSION = 1.1.0`) + the coverage gate
  (`orchestration.ADVISORY_QUESTION_ORIGINS`).** A `model_requested_followup` is a
  model's own suggestion: it is preserved and reported as an **advisory** candidate
  and no longer a mandatory blocker. The coarse scope gate (`build_coverage`) now
  excludes advisory questions from its completeness decision and reports
  `advisory_questions` separately, so both the per-question ledger and the scope
  gate agree (a run with only advisory questions open is not kept permanently
  partial). Independently justified requirements (`additional_evidence_required`,
  page-readability, subject and relationship questions, and any unknown origin —
  which fails closed) remain mandatory. The Phase 9 run's eight mandatory
  model-requested follow-ups are therefore correctly advisory, without removing any
  genuine engineering question.
* **Observability — `v2_pipeline_diagnostics.py`
  (`PIPELINE_DIAGNOSTICS_VERSION = 1.0.0`).** A deterministic, pure per-stage
  projection over canonical evidence and findings records, for every dimension
  observation, which stage it reached (`model_observation_received` →
  `coordinate_validation_passed` → `source_localization_passed` →
  `dimension_value_parsed` → `unit_established` → `element_binding_established` /
  `binding_rejected` → `comparison_ready_admitted` → `engineering_finding_generated`
  → `human_verification_required`) with a machine-readable reason. No raw provider
  payload or credential is recorded. It is exposed on `V2DevReport`.
* **Acceptance tests — `tests/test_v2_visual_element_binding.py`.** The full real
  path (parser → validator → materializer → adapter → binding verifier → planner →
  `dimension_consistency`) over the realistic geometry: the positive discrepancy is
  detected as `interpreted`; the matching control is *proven admitted and compared*
  (non-vacuous) and not flagged; isolated-number, mis-bound-element,
  geometrically-inconsistent-label and unrelated-value cases are refused; TP/FP/FN
  are measured; the fixture is byte-reproducible across processes; and the
  diagnostics distinguish reading from binding.
* **Requalification manifest — `snapshots/phase9-binding/…`** (PROPOSED, built by
  `tools/v2_binding_manifest.py`): exact per-file SHA-256, collection fingerprint,
  source-snapshot identity, rendering/crop identity, versions, provider/model/
  endpoint, ground truth, positive/control/binding-negative scenarios, cumulative
  attempt accounting and abort conditions; ceiling 6 = 3 content identities ×
  `MAX_CONTENT_ATTEMPTS`. It authorizes nothing and amends no prior manifest.

**§M.10 Schema alignment and evidence-aware escalation (the `d2e3793` correction).**
The context-aware live DeepSeek requalification at revision `d2e3793` read the
engineering content correctly (4/4 dimensions, 6/6 grid labels, accurate
coordinates, one safe unbound rejection) but produced **no GRID A-B localization**
and missed the `9400`-vs-`9700` discrepancy. Two application-side defects were
confirmed (the model was not the limit).

* **Defect 1 — schema mismatch (proven).** `V2_PROVIDER_INTEGRATION.region_read_user_prompt`
  advertised the *frozen* shared schema (`visual_schema.DISCOVERY_SCHEMA_DOC`), which
  documents `target_identifier` (a cross-drawing reference) and not
  `element_identifier`. The prose DIMENSION BINDING CONTRACT, the parser
  (`visual_schema._validate_observation`) and the E-1 adapter all expected
  `element_identifier`. The model — correctly following the *machine-readable*
  schema — put the grid span in `target_identifier`, so the adapter saw no element
  (`element_not_a_grid_span`) and every localized dimension was refused.
* **Defect 2 — escalation suppressed by a narrow validation-status gate (proven).**
  `unverified_target_reference` is not in `VALID_UNTRUSTED`, so
  `drawing_model.derive_questions` routed the overview `GRID A-B` reading to the
  *advisory* origin `model_requested_followup`. `v2_dev_runtime._escalation_descriptors`
  accepts only `low_trust_observation` with a known coordinate, so **no** localized
  crop was planned. The unrelated `2600` detail — classified
  `overview_only_small_text`, i.e. genuinely untrusted — was the only region
  escalated (the exact recorded symptom).
* **Correction 1 — versioned response-schema extension (no frozen-file edit).**
  `bim_engine/v2_response_schema.py` (`V2_RESPONSE_SCHEMA_VERSION = "1.0.0"`) is a
  strict, versioned superset of the frozen schema that documents the
  `element_identifier` / `property` / `unit` / coordinate fields the pipeline
  consumes, and keeps `target_identifier` as the distinct cross-reference field.
  `V2_REGION_READ_PROMPT_VERSION = "3.3.0"` renders it and drops the fixture's
  `GRID A-B` example. The schema version participates in the provider **request**
  (`v2_provider_boundary._request_fingerprint`) and **content-reuse**
  (`v2_provider_integration._content_key`) identities, together with the rendered
  schema's digest (`v2_response_schema.schema_digest()`), so a result produced under
  the old contract is never reused even if the version string is not bumped. The
  frozen `visual_schema.py`/`constants.py` are
  unchanged (`test_phase5i_frozen_artifacts.py` still passes).
* **Correction 1b — no `target_identifier` -> element mapping (independent review
  finding).** A focused adversarial review proved that a "typed mapping" from a
  grid-span-shaped `target_identifier` to an element would be **unreachable** behind
  the frozen trust gate for the observed live value (`verify_identifier_evidence`
  classifies such a reading `unverified_target_reference` before the adapter is
  consulted), so it cannot rescue the live shape. It was removed rather than kept as
  dead, misleading code. The resolution is the contract plus fail-closed behaviour:
  the model is instructed to use `element_identifier`; the overview still escalates
  the region for a corrected re-read; and a model that still carries the span in
  `target_identifier` is refused (question stays open), never silently accepted.
  `DIMENSION_ADAPTER_VERSION` remains `1.1.0` (the adapter is behaviourally
  unchanged; a proposed model relationship still never masquerades as fact).
* **Correction 2 — necessity separated from authority.**
  `drawing_model.engineering_reading_requires_localized_inspection` makes an
  uncertain-but-**located engineering measurement** inspection-eligible
  (`low_trust_observation`), independent of the exact validation status and of the
  model's `requires_further_inspection` flag. `FOLLOWUP_NECESSITY_POLICY_VERSION =
  "5.0.0-uncertain-measurement-eligibility"`. The bound is unchanged: one crop per
  `(page, subject)` region, `MAX_CONTENT_ATTEMPTS` per content identity, and
  content-level reuse. A cross-reference, view title or bare marker still stays
  advisory.
* **Observability — `v2_pipeline_diagnostics.PIPELINE_DIAGNOSTICS_VERSION = "2.1.0"`.**
  Adds `model_value_recognized`, `target_identifier_proposed`,
  `identifier_classified_unverified`, `engineering_inspection_necessary`,
  `localized_crop_recorded` (per-observation proposal records + an `inspection`
  summary), so a correct reading that failed to justify a crop is distinguishable
  from a model that produced nothing. `engineering_inspection_necessary` is the
  planner's *decided* necessity (not the raw low-trust origin), so it never
  overstates authorizable paid work.
* **Acceptance tests — `tests/test_v2_live_schema_escalation.py`.** A failing-first
  reproduction of the recorded live shape (`target_identifier` +
  `unverified_target_reference`) proves the corrected end-to-end path (overview →
  escalation → context crop → localized response → validator → materializer →
  E-1 adapter → binding verifier → `dimension_consistency` → finding), with the
  unrelated detail not displacing the engineering question, non-vacuous matching/
  binding-negative controls, a provider-disabled replay, prompt/schema agreement, and
  the new manifest.
* **Requalification manifest — `snapshots/phase9-schema-escalation/…`** (PROPOSED,
  built by `tools/v2_schema_escalation_manifest.py`), measured from the corrected dry
  run and explicitly unauthorized; it reuses no previous allowance.
* **Documented limitations (from the independent adversarial reviews).**
  (i) The subject identity used by the question ledger is built from
  `target_identifier`, not `element_identifier`; an overview reading that carries the
  span in `target_identifier` therefore has a *different* subject identity from the
  corrected localized reading that corroborates it. The overview question stays
  **open but exhausted** (no further crop is justified for that region and no paid
  work results) — an honest incomplete status, not artificial debt. Changing the
  shared identity key is deliberately out of scope (it would rewrite durable
  identities broadly).
  (ii) The two relevance predicates (`drawing_model`'s located-measurement predicate
  and `specialist_planning._weak_reading_is_engineering_relevant`) are kept separate;
  the drawing-model predicate is a strict subset, so the two can never *silently
  suppress* an escalation. An unlocated weak reading may still be proposed for a
  whole-page re-read (pre-existing policy, unchanged).
  (iii) Any unrecognised validation-status string (including `""`) on a located
  measurement-like reading is treated as inspection-eligible (fail-closed direction).

**§M.11 Source-grounded relationship reconciliation (the `0143be9` correction).**
The last completed live DeepSeek V4.1 Flash qualification at revision `0143be9`
read the raster `GRID A-B` value (`9700`) correctly and located both bounding axis
labels `A` and `B` with accurate coordinates, but declared the measured element as
`GRID 1 - B` — it conflated the unrelated section-marker numeral `1` visible in the
same crop with axis `A`. The mixed declaration is not a recognised grid span, so
the E-1 adapter correctly refused it (`element_not_a_grid_span`) and the planted
native-`9400`-vs-raster-`9700` discrepancy was missed (TP=0, FP=0, FN=1). Reading a
dimension is not the same as knowing what it measures; but reading a *number* and
*locating the labels that bracket it* is source evidence of the measured span.

* **Reconstruction — `bim_engine/v2_element_binding.py`
  (`ELEMENT_BINDING_VERSION = "1.1.0"`).** `grid_span_declaration_state`
  deterministically classifies the model's element field (`recognised`;
  `inconsistent` — the model named **two valid axis tokens** (a single letter
  `A`..`H` or a single numeral `1`..`9`) but mixed their families (`GRID 1-B`) or
  repeated one (`A-A`); `absent`; `not_a_grid_span` — a beam/detail identifier such
  as `B-12`/`AB-CD` has no axis tokens and is **never** re-read as a grid span).
  `reconstruct_span_binding` derives the measured span from the located grid-axis
  labels of the *same* acquisition alone: the value must be printed **clear of**
  (not inside) one grid band and within a bounded perpendicular offset of it
  (`MIN_SPAN_OFFSET_PT`/`MAX_SPAN_OFFSET_PT`), bracketed by the **immediate**
  same-family neighbours, and exactly one span may exist across both axis families
  — two-or-more distinct enclosing spans is ambiguous and refused, while repeated
  bubble rows for the *same* span are not ambiguous. Every `BindingDecision` now
  carries a `basis` (`declared_verified` | `reconstructed`), so a reconstructed
  relationship is never conflated with a declared+verified one. This is a bounded,
  geometric consistency check over already-located observations — no parallel
  engineering graph, and it never reads `target_identifier`.
* **Adapter — `skill_dimension` (`DIMENSION_ADAPTER_VERSION = "1.2.0"`).** A
  recognised declaration is verified as before. An absent or *inconsistent*
  declaration is reconstructed from the located geometry. A recognised-but-*wrong*
  declaration still fails closed (`binding_not_supported`): the model's own
  declaration and the located labels conflict, so the question stays open — geometry
  never silently overrides a valid declaration. A non-grid label (`beam:B12`) is
  never reconstructed, and a `target_identifier` is never read as the element. A
  reconstructed reading stays `model_localized_crop` (an AI-supported candidate,
  never a verified fact) and needs human verification.
* **Observability — `v2_pipeline_diagnostics.py`
  (`PIPELINE_DIAGNOSTICS_VERSION = "2.2.0"`).** The binding record carries the
  `basis` and a new `binding_reconstructed` count distinguishes a reconstructed
  admission from a declared+verified one.
* **Contract — no frozen-file edit.** `V2_REGION_READ_PROMPT_VERSION = "3.4.0"` and
  `V2_RESPONSE_SCHEMA_VERSION = "1.1.0"` state the same-family axis rule explicitly
  (two letters or two numerals; never mix; prefer a null element over a mixed span)
  so the live shape is discouraged at the source. Both the prompt version and the
  rendered-schema digest remain part of the request and content-reuse identities.
* **Acceptance tests — `tests/test_v2_relationship_reconciliation.py`.** The offline
  reproduction of the live `GRID 1 - B` shape through the real parser, coordinate
  contract, validator, canonical materializer, E-1 adapter, binding verifier,
  specialist planner and `dimension_consistency` (the planted discrepancy surfaces
  as `interpreted`, never `verified`); a deterministic synthetic negative-control
  harness that reports true positives, false positives, false negatives and
  unresolved relationships **separately** (FP=0, FN=0; genuine ambiguities stay
  unresolved); the declared-vs-reconstructed distinction; the `target_identifier`
  and non-grid refusals; a provider-disabled replay with zero dispatch.
* **Requalification manifest — `snapshots/phase9-relationship/…`** (PROPOSED, built
  by `tools/v2_relationship_manifest.py`): exact per-file SHA-256, collection/
  snapshot identity, versions, the reconciliation rule, the control measurements and
  the abort/replay rules. It authorizes nothing and amends no prior manifest; the
  earlier manifests were regenerated for the bumped versions and their allowances
  remain CLOSED.
* **Documented limitation.** The mapping from a located point to a grid span is a
  bounded geometric consistency check over the labels the model reported; it is
  proven offline only. A model that reports *no* labels (or that misplaces them)
  yields an honest unresolved relationship, never a guess. A two-token label whose
  tokens are both axis tokens (`D-1`) is indistinguishable from a mixed grid span,
  so only the located geometry decides it; a section-marker numeral colinear with a
  real axis column is not excluded by construction. The one live test of this
  contract remains to be run, under new content-bound authorization.

### Phase 9 (implemented) — native element-class specification comparison

The real SLN21 set prints concrete cover as an explicitly labelled element-class
note under a native `Steypuhulur:` heading, e.g. `Undirstöður: 40 mm`,
`Veggir að utanverðu: 40 mm`, `Súlur: 40 mm`.
The label names the element class and the value carries an explicit millimetre
unit, so no graphical leader or nearby dimension line has to be guessed. This is
a native-only comparison family that extends the existing pipeline without a
second parser, store or executor:

* **Extractor (`skill_dimension._specification_note_observations`).** A
  declaration is admitted only inside the native `Steypuhulur:` (concrete cover)
  note block: the heading must be present, outside the bottom-right title block
  and outside the far-right sheet metadata/revision column, and the declarations
  must lie from the heading's left edge across its value width immediately below
  it. Spans left of that column and in the far-right metadata/revision column
  are outside the block and remain honest non-cover readings. The heading is the property
  declaration; only exact whitelisted element-class labels are then admitted
  (`Undirstöður`, the two `Botnplötur` faces, `Berandi plötur inni`, the two
  `Veggir` faces, `Súlur`, `Súlur og bitar`). `Slitplata að ofan` and
  `Ásteypulag á stálplötur` are layer thicknesses on the same sheets, not cover,
  and are deliberately not whitelisted. Inside the block the label/value colon
  is optional, so the real colon-less `Berandi plötur inni 30 mm` lines are
  admitted. The value must be a single number with an explicit `mm` and lie in
  10–100 mm. The observation carries `basis = native_text_specification_note`,
  `direction = not_applicable`, `property_name = concrete_cover`, the exact
  printed label, and the located `(pdf_x, pdf_y)` of the native span. A repeated
  identical declaration on one page is deduplicated. A malformed declaration
  (no explicit mm), an out-of-range value, or contradictory values for the same
  label on one page is preserved as `quarantined` with a real `validation_note`
  and is never compared. Every span in the note block is consumed, so a split
  label/value line is not re-read as a bare measurement or a fabricated grid
  span. A specification note is comparable in its own family, but it is **not**
  an ordinary dimension annotation: it must not suppress the
  `dimensions_not_comparable` question and must not remove the page from the V1
  model fallback for genuinely unreadable native dimensions.
* **Axis hardening (same extractor).** Section/detail marker numerals that the
  marker table did not classify are excluded as axes when they carry a leader
  dash or sit beside a full drawing-number reference; a candidate axis pair must
  be collinear within 2 % of the sheet (previously 5 %). On the real 116-sheet
  set this removed every fabricated `GRID` observation, including rebar
  designations that had been bound to section-marker numerals.
* **Planner / executor / durability.** The normal `build_skill_contexts` subject
  projection, relationship subject gate, `compare_dimension_pairs`,
  `_execute_dimension_consistency`, `persist_dimension_comparisons` and review
  contract are unchanged in shape. The new observations simply contribute a
  `(element class, concrete_cover, not_applicable)` subject; equal values on
  related drawings become completed `comparable_equal` records, a real difference
  becomes an advisory candidate, and unrelated/one-sided readings are refused or
  reported unpaired. No provider call is made.
* **Real-source acceptance (offline, read-only).** On a disposable copy of the
  protected 116-drawing run the deterministic pass produced **324** records over
  **60** related pairs: the pre-existing **59** tagged-level equalities
  (including the 6 `TS.10` equalities) plus **265** concrete-cover equalities
  over 50 pairs. All 324 are equal comparisons, not findings; there were no
  supported real differences, 0 refused pairs and 0 unexamined planned pairs.
  **426** native cover observations were located on 82 pages, all `validated`;
  all 82 admitted pages carry the native `Steypuhulur:` heading. The remaining
  241 candidate pairs had no shared comparison subject and are reported
  `pairs_not_eligible`, never as "compared, no issue". The source database hash
  was identical before and after.
* **Coverage of the family.** `Undirstöður` 31 pairs, `Súlur` 31,
  `Botnplötur að neðan/ofan` 47 each, `Veggir að innan/utanverðu` 50 each,
  `Berandi plötur inni` 9 (64 observations, including 24 colon-less real lines).
  `Súlur og bitar` (50 observations) is located, but no eligible related pair in
  this set shares that subject; its same-subject readings on unrelated sheets are
  refused by the relationship gate, not counted as compared and not called
  unpaired. The comparison subject is element class + `concrete_cover` +
  `not_applicable`; it has no zone, grade or revision qualifier, which is
  correct for this set's global cover note but would need an explicit scope
  qualifier before a per-zone specification family could be admitted. All 50
  cover pairs have a resolved relationship edge, but 27 rest only on a
  `drawing_mentions_drawing` edge; that is sufficient for a repeated class-level
  cover note, while an instance-level dimension family would require a stronger
  reference or geometry basis. The report and Results view show both the element
  class and `concrete_cover`; the PDF report labels the direction
  `not_applicable` rather than implying a dimensional span.
* **Native vs AI provenance.** The family is native text only. The printed value
  is authoritative; a model-localized reading cannot replace it, and the
  existing `DIM_BASIS_MODEL_LOCALIZED` authority rules are unchanged. Potential
  future AI value (not authorized here) is contextual interpretation of which
  physical element a note governs, note/detail intent, and graphical context
  around a located annotation; each would require independent native/source
  evidence before any comparison could be admitted.
* **Versioning / registry.** `SKILL_DIMENSION_CONSISTENCY_VERSION` 1.4.0,
  `NATIVE_DIMENSION_EXTRACTOR_VERSION` 1.4.0,
  `V2_DIMENSION_COMPARISON_SKILL_VERSION` 1.4.0,
  `DRAWING_MODEL_VERSION` 1.3.0, `V2_ENGINEERING_POLICY_VERSION` 1.1.0 and
  `SPECIALIST_PLANNER_VERSION` 1.6.0. The
  mutable Phase 5H code registry was rebaselined for `constants.py` and
  `visual_controller.py` (the 1.4.0 correction rebaselines `constants.py` only),
  with the transition recorded in
  `snapshots/phase6d/code-registry-history.json`; no frozen Phase 5F/5G
  evaluation artifact changed.
* **Known V1 resume boundary.** The V2 plan digest fails closed across these
  version changes. The legacy V1 task/observation dedupe identity does not
  include the dimension skill version, so a V1 run planned under an older
  version and later resumed is not covered by the same guard. No V1 run was
  resumed in this work and no stored V1 row was changed; a future V1 migration
  must add the skill version to that durable identity before any resume.

---

## N. Risks and unknowns

| id | Risk / unknown | Why it matters | Resolution |
|---|---|---|---|
| U1 | Provider's true concurrent-request ceiling | Determines whether 8 is optimal; affects cost/latency only | Measured ramp on a disposable/authorized fixture, last, behind the global gate (K.3) |
| U2 | Do deterministic specialists add recall beyond existing rules? | If not, the skill catalogue is unjustified complexity | Build must-fire/must-not-fire fixtures; A/B recall on holdout (L.3) |
| U3 | Is vector geometry / annotation evidence worth persisting? | Unlocks deterministic geometry and free reviewer-note harvest | Prototype additive extraction; measure storage + recall vs model call |
| U4 | Does cross-cluster synthesis measurably help an engineer? | Avoids complexity for its own sake | A/B on synthetic projects; drop if no gain |
| U5 | Reasoning tokens vs verbose JSON as the output driver | Determines whether per-kind thinking policy is the main lever | Read `visual_usage.reasoning_tokens` from a disposable snapshot; record effective config |
| U6 | Marginal-resolution threshold and yield stop values | Wrong values lose small labels or let fan-out return | Derive from the paused run's own read-only marginal-yield curve; pin in policy tests |
| U7 | Provenance envelope reachability of `verified_fact` from any model origin | Security/integrity of the evidence bar | Freeze the confirmation matrix; make corroboration a replayable proof |
| U8 | Reviewer identity is a local OS account | Accountability in a multi-role workflow | Decide whether authenticated identity is in scope; keep append-only until then |
| U9 | Resume across policy/skill/model versions | A paused run planned under an older policy must not silently continue | Version-gated resume; refuse cross-version continuation without reconciliation |
| U10 | Scope creep into a second pipeline or autonomous spawn | Violates the repository rule; reintroduces nondeterminism and racy mutation | The orchestrator is a deterministic phase inside the controller; enforced by review and determinism tests |

Honesty note: recall/precision/cost impacts of the proposed changes are
**not measured here**; every efficiency figure is an estimate grounded in
measured per-crop cost and audits, labelled as such.

---

## O. Architecture decision record (ADR)

### O.1 Decision

**Adopt Option B — a Hybrid Intelligent Engineering Orchestrator implemented as
deterministic layers inside the existing controller, with a canonical shared
evidence model and deterministic-first Engineering Skills, reached through the
existing single scheduler and a single, content-bound provider gate.**

### O.2 Status

Proposed — this document. No production code changed; implementation requires
review and the repository's independent adversarial review and release process.

### O.3 Context

- The system already has a strong deterministic core, evidence discipline, human
  review, durable execution and content-bound consent [PROVEN].
- DEMO21 showed safe-but-unintelligent follow-up fan-out, driven by uncertainty
  signals rather than evidence gaps, with 92% of re-inspected reads already
  accepted [PROVEN].
- The dominant cost/failure driver is model output (13.42M vs 8.21M tokens;
  ~3.7% truncation) [PROVEN].
- The project's own review ledger shows real defect classes computable from
  already-stored native evidence [PROVEN, Specialist B].
- No architectural agent exists; primary sources advise workflows before agents
  [Specialist A].
- Repository rules forbid new parallel pipelines/autonomous agents and require
  deterministic-first, fail-closed, human-reviewed behavior [PROVEN, AGENTS.md].

### O.4 Options considered

- **Option A (evolved pipeline)** — rejected: does not close proven deterministic
  gaps, does not make orchestration explicit/auditable, leaves the fixed
  per-page structure and has no durable question ledger.
- **Option C (autonomous multi-agent)** — rejected: no cheap verification loop;
  correlated-error risk; nondeterminism; second mutation path; against the
  repository rule and every primary source reviewed.
- **Option B (hybrid orchestrator)** — **selected**: improves coverage and
  evidence quality while reducing unnecessary work, within the existing
  scheduler/DB/consent/review boundaries.

### O.5 Evidence supporting the decision

- DEMO21 audits (task counts, trigger composition, 92% already-accepted,
  duplicate-billing = 0, transport clean, tokens/cost, truncation class).
- Repo code (deterministic pipeline, evidence ladder, fail-closed comparison,
  exactly-once claiming, pause/resume/recovery, content-bound consent, versioned
  skills/routing).
- Specialist reports A–E (each with its own evidence, trade-offs and failure
  modes).
- A confidential project review ledger (retained locally; not published) with
  the real defect classes and the deterministic checks that would catch them.

### O.6 Consequences

- Positive: evidence-driven follow-ups; higher deterministic coverage of known
  defect classes; less repeated model work; auditable orchestration and coverage;
  a durable question ledger; no weakening of safety boundaries.
- Negative / cost: more code surfaces (canonical model, orchestrator phase,
  envelope, coverage object) and more tests; a phased migration; provider cost
  remains driven by genuine engineering need and is measured, not capped.
- Neutral: the Windows Rust/Tauri shell, the frozen Python engine sidecar, the
  `x86_64-pc-windows-gnu` builds, the SQLite schema approach and the human-review
  contract are all retained.

### O.7 What would reverse or revise this decision

See Section A and Section N (U2, U3, U4, U1). The design is deliberately staged
so each uncertain bet is validated before the next is committed.

---

## Appendix 1 — Constraint compliance (assignment §12)

| Constraint | Compliance |
|---|---|
| Keep Rust/Tauri unless proven otherwise | Kept; no shell change proposed. |
| Keep the Python engine where appropriate | Kept; all new logic is Python engine layers. |
| Maintain `x86_64-pc-windows-gnu`; no MSVC | No toolchain change. |
| No new USER installer | None produced; none proposed. |
| Do not change the installed application during research | Nothing changed; no build. |
| Do not resume/mutate the paused DEMO21 run | Untouched; not used for new benchmarks. |
| No production DB migration or destructive cleanup | None performed; any future change is additive + version-gated + disposable-copy validated. |
| No new external model calls on real drawings without authorization | No call made; live tests remain opt-in and content-bound. |
| Preserve source drawings and evidence | Preserved. |
| No uncontrolled autonomous loops | Orchestrator is deterministic and bounded; autonomous agents rejected. |
| No agent framework for novelty | Frameworks evaluated then rejected on evidence. |
| Document assumptions/decisions | This ADR + specialist reports. |
| Follow AGENTS.md; update authoritative docs | This document added; doc pointers updated. |

## Appendix 2 — What is proven vs proposed in this document

- **PROVEN (from code/tests/audits):** the current architecture, the evidence
  ladder, fail-closed comparison, durable execution, content-bound consent,
  versioned skills/routing, the DEMO21 workload/cost/failure figures, and the
  deterministic gaps verified **by code reading** (`rules.py`/`cross_drawing.py`;
  e.g. R-B1 requires ≥2 distinct targets, so the single-target case 005 does not
  fire). The mapping of specific review-ledger cases to those gaps is
  **design analysis** (Specialist B), not test-verified.
- **PROPOSED:** the canonical model, the orchestrator phase, the evidence
  envelope and confirmation matrix, the specialist skills, policy v3, dependency
  gating, coverage/uncertainty ledger, synthesis, and the staged roadmap.
- **NOT VERIFIED:** any post-change recall/precision/cost, the provider's live
  concurrency ceiling, the effective reasoning configuration of the paused run,
  and every [ESTIMATE]/[HYPOTHESIS] figure. These are the subject of the
  evaluation plan (Section L) and the unknown-resolution plan (Section N).
- **NOT CLAIMED:** independent review, certification, or a general
  engineering-accuracy claim.

---

**FINAL VERDICT: IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW.**
(Refers to this architecture deliverable, not to any production change: no
production code was modified, no installer was built, and no provider call was
made. Production implementation must not begin until this package is reviewed,
the advisory unknowns in Section N are addressed or explicitly accepted, and the
staged gates in Section M are approved.)
