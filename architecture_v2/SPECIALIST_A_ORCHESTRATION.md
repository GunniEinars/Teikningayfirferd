# SPECIALIST A — Orchestration and Multi-Agent Systems

Independent architecture research for **Teikningayfirferð** (Windows engineering
drawing review). This report is **read-only** with respect to production code,
config, tests and databases. It independently tests (a) the repo rule *"No new
parallel pipelines or autonomous agents — extend the existing
scheduler/controller"* (`DEVELOPMENT.md` §Development conventions; `AGENTS.md`)
and (b) the remediation conclusion that a separate verification worker pool
would be a second pipeline and race mutable state
(`REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md`, *Architectural
option*).

Evidence labels used throughout: **[FACT-repo]** read from this repository;
**[FACT-source]** supported by a cited primary document; **[INFERENCE]** a
reasoned conclusion from facts; **[SPECULATION]** an unverified hypothesis.

---

## Scope

I studied the existing orchestration surfaces and asked whether a *bounded,
well-justified orchestrator/specialist model* can be adopted **within** the
existing scheduler without becoming a second pipeline. In scope:

- the deterministic planner/controller/scheduler
  (`visual_planning.py`, `visual_controller.py`, `visual_store.py`);
- the Engineering Skills layer (`skills.py`, `skill_router.py`,
  `skill_dimension.py`, `skill_evidence.py`);
- the cross-drawing projection (`cross_drawing.py`);
- the bridge-level adaptive follow-up loop (`desktop/bridge/bim_bridge.py`);
- persistence and audit (`storage.py`, schema v9, `visual_skill_runs`,
  `review_events`).

Out of scope: building or modifying anything; the paused 116-sheet `DEMO21` run
(`prj-0000000000000000`) and the stopped historical `prj-1111111111111111`; any
provider call.

## Method & sources

1. **Repository trace** (primary evidence, code wins over docs): I read
   `README.md`, `ARCHITECTURE.md` (§7–§9, §14), `ENGINEERING_SKILLS.md`
   (§1, §5, §13), `DEVELOPMENT.md`, `TESTING.md`, both 2026-10-13 DEMO21
   documents, and the source modules listed in Scope. I confirmed the schema
   version (**9**, `constants.py: SCHEMA_VERSION = 9`), the worker ceiling
   (`_MAX_CONCURRENCY = 32`, `visual_controller.py`), the follow-up policy
   (`FOLLOWUP_POLICY_VERSION = 2`, `DEFAULT_FOLLOWUP_PER_PAGE_CAP = 25`,
   `visual_planning.py`), and the bridge round cap
   (`DEFAULT_MAX_FOLLOWUP_ROUNDS = 2`, `bim_bridge.py:46`).
2. **Primary-source pattern research** (industrial documentation, not model
   memory):
   - Anthropic, *Building effective agents* —
     <https://www.anthropic.com/engineering/building-effective-agents>;
     *How we built our multi-agent research system* —
     <https://www.anthropic.com/engineering/multi-agent-research-system>;
     *Building Effective AI Agents: Architecture Patterns and Implementation
     Frameworks* (PDF) —
     <https://resources.anthropic.com/hubfs/Building%20Effective%20AI%20Agents-%20Architecture%20Patterns%20and%20Implementation%20Frameworks.pdf>.
   - Claude Code docs: subagents <https://code.claude.com/docs/en/sub-agents>;
     run-agents-in-parallel <https://code.claude.com/docs/en/agents>;
     agent teams <https://code.claude.com/docs/en/agent-teams>; dynamic
     workflows <https://code.claude.com/docs/en/workflows>.
   - LangGraph (LangChain) docs: persistence
     <https://docs.langchain.com/oss/python/langgraph/persistence>;
     checkpointers
     <https://docs.langchain.com/oss/python/langgraph/checkpointers>; fault
     tolerance
     <https://docs.langchain.com/oss/python/langgraph/fault-tolerance>; graph
     API / re-execution & idempotency
     <https://docs.langchain.com/oss/python/langgraph/graph-api>; supervisor
     migration / "subagents pattern"
     <https://docs.langchain.com/oss/python/migrate/langgraph-supervisor>.
   - OpenAI Agents SDK: handoffs
     <https://openai.github.io/openai-agents-python/handoffs/>; guardrails
     <https://openai.github.io/openai-agents-python/guardrails/>; tracing
     <https://openai.github.io/openai-agents-python/tracing/>; orchestration
     guide <https://developers.openai.com/api/docs/guides/agents/orchestration>.
   - Microsoft AutoGen: teams
     <https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/teams.html>;
     selector group chat
     <https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html>;
     Magentic-One <https://arxiv.org/abs/2411.04468> and
     <https://www.microsoft.com/en-us/research/articles/magentic-one-a-generalist-multi-agent-system-for-solving-complex-tasks/>.
3. **Synthesis** against this system's constraints: single SQLite source of
   truth, one authoritative scheduler, human review as the only path to a
   conclusion, fail-closed evidence rules, and the "no second pipeline" rule.

## Findings (facts vs speculation)

### F1. The LLM here is a perception tool, not an agent [FACT-repo]

Anthropic distinguishes a **workflow** ("LLMs and tools orchestrated through
predefined code paths") from an **agent** ("LLMs dynamically direct their own
processes and tool usage") [FACT-source, building-effective-agents]. In
Teikningayfirferð the vision model is invoked only through a fixed,
schema-validated task contract (`visual_schema.py`; `_build_request` /
`_execute_task` in `visual_controller.py`); it never chooses its next step and
cannot schedule work. The system therefore contains **no agent in the
architectural sense today** — it is a deterministic workflow with a model
tool-call inside one step. [INFERENCE] This reframes the whole question: adding
"agents" would be a genuine architectural change, not a naming change.

### F2. A deterministic orchestrator already exists — distributed across four places [FACT-repo]

- **Planner** (`VisualPlanner`, `visual_planning.py`): decomposes the graph into
  bounded tasks; dedupes by `dedupe_key`. This is the "orchestrator-workers"
  decomposition step, implemented deterministically.
- **Router** (`SkillRouter`, `skill_router.py`): produces an auditable
  `RoutingPlan` of `SkillDecision`s with `reason`, `skipped_reason`,
  prerequisites, `missing_context`, `context_digest` and stable `dedupe_key`;
  page scope **and** relationship scope. This is a supervisor/router pattern
  [FACT-source, building-effective-agents; agents-as-tools
  [orchestration guide]] — but with no LLM.
- **Scheduler/executor** (`VisualController._run_concurrent`): bounded
  `ThreadPoolExecutor`, atomic exactly-once claiming
  (`claim_next_pending` with `UPDATE … WHERE status='pending'`), priority bands
  preserving dependency order, per-thread WAL connections, shared 429 brake,
  per-fingerprint reservation preventing duplicate billable calls, durable
  pause/stop/resume and crash recovery. This is a supervised worker pool with
  state checkpointing and idempotency — the analogue of LangGraph's
  checkpointer + per-task writes [FACT-source, checkpointers; graph-api
  idempotency], but with a stronger single-writer guarantee.
- **Adaptive follow-up loop** (`_run_visual_followups`, `bim_bridge.py`): an
  outer loop of ≤ 2 rounds that re-plans and re-enqueues into the same store.
  This is the closest existing thing to an **orchestrator loop**, and it lives
  *above* the controller, in the Python bridge [FACT-repo, AUDIT §1.3].

[INFERENCE] The "orchestrator" is not missing. What is missing is an explicit,
durable **synthesis/evaluation stage** and an orchestrator loop that is bounded
by *cost/tasks* rather than only by *rounds*.

### F3. Shared task state, structured intermediate results and independent verification already exist [FACT-repo]

- Shared, durable task state: `visual_tasks` with `UNIQUE(visual_run_id,
  dedupe_key)`; authoritative progress derived from the DB.
- Structured intermediate results: schema-validated `visual_observations`,
  deterministic `visual_comparisons`; the `Observation` contract is the
  "structured output" that makes verification possible.
- Independent evidence verification: `skill_evidence.assess_evidence`
  classifies `verified_fact` / `ai_supported_candidate` /
  `uncertain_observation` / `unsupported_claim`; "a model cannot validate its
  own claim by restating it"; comparison fails closed without a relationship
  edge (`visual_comparison.py`, `skill_dimension.py`). This is the system's
  strongest differentiator and maps directly to the OpenAI *guardrail/tripwire*
  idea [FACT-source, guardrails] — except it is deterministic, not a second
  model.

### F4. Human approval is a batch, expensive ground-truth signal — not a tight loop [FACT-repo + INFERENCE]

`review_events` is append-only (v8, triggers forbid UPDATE/DELETE) and
optimistic-concurrency-guarded. Agents close their loop on cheap, frequent
ground truth from the environment [FACT-source, building-effective-agents:
"gain ground truth from the environment at each step"]. Here the ground truth
is an engineer's review, which is batched and expensive. [INFERENCE] An
autonomous, self-directed loop would therefore be reasoning *without* frequent
verification — the opposite of the repo's fail-closed principle
(`DEVELOPMENT.md`).

### F5. Magentic-One's value is tied to a different problem class [FACT-source + INFERENCE]

Magentic-One's Orchestrator plans, tracks progress in two ledgers and re-plans
to recover from stalls, with ablation showing the ledgers matter (−31% without
them) [FACT-source, arXiv 2411.04468]. But its tasks are open-ended web/file
tasks whose success is externally checkable (GAIA/WebArena/AssistantBench).
[INFERENCE] The ledgers are valuable precisely because the environment supplies
cheap verification and the step sequence is genuinely unknown. Teikningayfirferð
has neither property: the step sequence is a fixed pipeline, and verification
is a human engineer. Copying the orchestrator without its verification loop
would import cost and nondeterminism without the benefit.

### F6. Vendor consensus is "start simple; workflows before agents" [FACT-source]

Anthropic recommends the simplest solution and adds complexity only when it
demonstrably improves outcomes; the PDF states multi-agent systems use roughly
10–15× the tokens of single agents and "you can deploy a single agent in weeks
[but] multi-agent systems take months". LangGraph's own supervisor library is
now **deprecated in favour of the subagents pattern** ("a main agent
coordinates specialized workers by calling them as tools") [FACT-source,
migrate/langgraph-supervisor]. AutoGen says "start with a single agent…,
transition to a multi-agent team when a single agent proves inadequate".
[INFERENCE] Adopting an autonomous multi-agent architecture here would run
against the explicit guidance of every primary source reviewed.

### F7. The bridge currently owns an orchestration decision the engine arguably should [FACT-repo]

The follow-up rounds (what to re-inspect, when to stop) are decided in
`bim_bridge.py`, i.e. one layer above `VisualController`. [INFERENCE] This is
the real "orchestration" gap: the loop is invisible to the engine's own
planning/audit projections (`RoutingPlan`) and its bound is round-count, not
cost. `_run_visual_followups` also re-enters `controller.run(...)` — reusing the
one scheduler, which is exactly the correct pattern; the issue is only that the
policy lives outside the controller.

### F8. The remediation's rejection of a verification pool is correct as stated [INFERENCE over FACT-repo]

The remediation argues a concurrent verification pool "actively endangers" a
stable snapshot because workers mutate observations/task state, and that the
real latency is the paid provider call, not verification. [FACT-repo] The
eligibility decision reads `visual_observations`, `visual_tasks`,
`visual_regions`, `visual_coverage` and runs *before* enqueue, atomically. A
concurrent pool would need snapshot/claim coordination and would brush the
"second pipeline" rule. [INFERENCE] The conclusion is correct **for that
proposal** — but it does not follow that *no* orchestrator layer is allowable.
The remediation itself concedes the decision may be "a pure, side-effect-free
function/step in the existing controller". Note this is a reasoning
conclusion, not independent runtime measurement; throughput is `[SPECULATION]`
beyond the audit's measured "provider latency dominates".

## Candidate designs

All designs below **reuse** the single scheduler; none adds a queue, a
concurrent mutator, or an LLM that spawns work.

**Design A — Deterministic Orchestration Layer (plan + synthesize in-process).**
Introduce `visual_orchestrator.py` exposing two pure functions called at fixed
points inside `VisualController.run`: `build_plan(...)` (wrap the existing
planner + `SkillRouter`, emit one durable, versioned `OrchestrationPlan`
artifact like `RoutingPlan.summary()`) and `synthesize(...)` (aggregate
persisted candidates per relationship cluster into a ranked, deduplicated
review queue). No concurrency, no new task kinds; the same DB.

**Design B — Engine-owned, cost-bounded re-planning loop.** Move the bridge's
≤2-round loop into the controller as an explicit bounded loop whose stop
condition is a `max_followup_tasks`/cost budget *and* the existing round cap,
re-entering the existing scheduler each round. This is the audit's own
recommendation ("2-round-budget guard measured in tasks/cost").

**Design C — Read-only Specialist Advisors.** Register deterministic
"specialists" as `Skill`s with empty `task_kinds` (already precedented by
`evidence_finding_validation`): e.g. a reference-integrity advisor and a
view-kind consistency advisor. They read persisted state and emit
`SkillDecision`-style annotations only — exactly AutoGen's "agents as tools"
and OpenAI's "specialist as a bounded capability" shape, but deterministic.

**Design D (candidate, rejected) — LLM supervisor / autonomous agent team /
second worker pool.** An LLM that dynamically selects skills, spawns workers,
or runs a parallel verification pool.

## Trade-offs

| Concept | This system | Verdict |
|---|---|---|
| Central orchestrator | Exists as planner+router+follow-up loop (F2); Design A makes it explicit | **Adopt** (deterministic, in-process) |
| Parallel specialist execution | Exists: bounded pool + skills (F2/F3) | **Adopt** (already present) |
| Supervisor-worker | Deterministic supervisor selects tasks; no LLM supervisor | **Adopt deterministic; reject LLM supervisor** |
| Shared task state | `visual_tasks`, single SQLite source of truth | **Adopt** (already present) |
| Specialist delegation | Skills select existing task kinds | **Adopt** (already present) |
| Structured intermediate results | Schema-validated observations/comparisons | **Adopt** (already present) |
| Evaluator / synthesis stage | `assess_evidence` + comparison exist; no cross-cluster synthesis | **Adopt** Design A `synthesize()` (deterministic) |
| Human approval | `review_events` append-only | **Adopt** (already present) |
| Bounded iterative reasoning | Follow-up rounds, cap 2, policy v2 | **Adopt** Design B (add cost bound) |
| Failure recovery | Crash recovery, retries, fingerprint reservation | **Adopt** (already present) |
| Independent evidence verification | `skill_evidence`, fail-closed comparison | **Adopt** (core strength) |
| Autonomous agent / dynamic spawn | No cheap verification loop (F4) | **Reject** |
| Second/parallel worker pool | Races mutable state (F8) | **Reject** |

Cost note: Design A/B/C add CPU-only passes over persisted rows. Anthropic's
10–15× token figure applies to multi-*model* systems, not to these; [INFERENCE]
their incremental cost is negligible beside the ~$0.0029 measured per paid crop
(AUDIT §4.2).

## Failure modes

- **Design A — synthesis over-fits.** Consolidating findings by relationship
  cluster could silently drop a valid candidate if the clustering key is wrong.
  Mitigation: synthesis only *ranks* and *links*; it must never delete or merge
  a persisted candidate, mirroring the append-only review model.
- **Design A — determinism drift.** If synthesis depends on iteration order or
  unpinned versions, replays diverge. Mitigation: stable hashes
  (`index_store.stable_hash`) and a `synthesis_version`, as `RoutingPlan` does.
- **Design B — budget guard deadlock.** A paused run planned under policy v1
  (the current `DEMO21` state) must not resume into a v2 budget guard without
  the §E reconciliation; otherwise kept/cancelled counts mismatch. Mitigation:
  version the budget policy; refuse to resume across versions (already the
  pattern in `_resume_incompatibilities`).
- **Design C — false confidence.** A read-only advisor that reports "consistent"
  could be read as validation. Mitigation: advisors emit
  `ai_supported_candidate`-style classifications, never `verified_fact`, and
  never materialise findings.
- **Design D — verification race / double billing.** A concurrent pool reading
  observations while workers write them, or a second path issuing provider
  calls, breaks exactly-once and duplicate-call protection. This is the
  remediation's failure mode and remains the reason to reject.
- **Any design — scope creep into autonomy.** A "re-planning loop" can drift
  into unbounded recursion (the exact DEMO21 amplification). Mitigation: hard
  task/cost/round ceilings, each recorded as a versioned event, extending the
  existing `visual_followup_approval_required` gate.

## Recommendation

**Rule re-examination (question 5).** The rule's *letter* ("no new parallel
pipelines or autonomous agents") is correct; its *intent* is "no second
concurrent mutation path and no autonomous work-spawner", as evidenced by
`ENGINEERING_SKILLS.md` §1 ("a skill selects *existing* task kinds") and §13.
A **deterministic planning/synthesis layer inside the existing controller** is
architecturally distinct (new explicit phase + durable artifact) and useful (it
makes orchestration auditable and adds cross-cluster synthesis), yet shares the
one DB, the one scheduler, the one consent/budget gate and the one review path.
It therefore does **not** violate the rule's intent. A second pool or an
autonomous agent **would**.

**Adopt**
1. **Design A** — an explicit deterministic orchestrator (plan + synthesize)
   inside `VisualController.run`, with a versioned durable plan artifact.
2. **Design B** — an engine-owned re-planning loop bounded by tasks/cost, not
   only by `DEFAULT_MAX_FOLLOWUP_ROUNDS`.
3. **Design C** — additional deterministic specialist advisors as `Skill`s with
   empty `task_kinds`.

**Reject**
4. **Design D** — LLM supervisor, autonomous agent teams and any second worker
   pool. Value is not demonstrable here: no cheap verification loop (F4), a
   fixed step sequence (F1), and every primary source advises against it for
   this shape (F6). This is a defensible rejection of fashion, not a
   compromise.

**Position on the earlier conclusion.** The remediation's rejection of a
*verification worker pool* is upheld. But the stronger claim that this implies
no orchestrator layer is *not* upheld: a deterministic orchestrator stage is
permitted by the rule's intent and delivers a real, measurable benefit
(auditable plan + synthesis) without a second pipeline.

## Open questions

1. Does a cross-cluster **synthesis** stage measurably improve engineer review
   (fewer duplicate candidates, better ordering), or is `RoutingPlan` already
   sufficient? Needs an A/B on synthetic fixtures, not an assertion.
2. What is the correct **cost/task ceiling** for the re-planning loop, and can
   it be derived from measured per-crop cost rather than chosen? The audit
   recommends it but gives only a range.
3. Should the orchestrator artifact live in `visual_skill_runs.detail` (no
   migration) or need a new additive table in schema v10? The former avoids a
   migration; the latter is cleaner.
4. Does moving the follow-up loop from the bridge to the engine change the
   consent/authorization boundary? `_can_transmit_collection` and the budget
   gates are per `run()`, so it should be neutral — unverified.
5. Would specialist advisors (Design C) ever need model input, and if so does
   that re-open the guardrail question in a way `skill_evidence` does not cover?

## Confidence & limitations

- **High confidence** in the repo facts (F1–F3, F7, F8) — read directly from
  source and constants.
- **High confidence** in the source citations — primary vendor documentation and
  the Magentic-One paper, quoted with URLs.
- **Medium confidence** in F4/F5/F6 *as applied here*: these are reasoned
  inferences about this domain, not measured experiments in this codebase.
- **Not verified here:** throughput/latency of a would-be orchestrator stage;
  recall/precision impact of synthesis; whether `DEMO21` will fire round 2; the
  real behavior of the paused run. No benchmark was run; no provider call was
  made; no production state was touched.
- This is **independent architecture research**, not an adversarial code review,
  not certification of engineering correctness, and not authorization to
  implement. Any adoption still requires the independent adversarial review and
  release process in `AGENTS.md` / `RELEASING.md`.
