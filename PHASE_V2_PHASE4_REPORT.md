# PHASE V2 PHASE 4 REPORT — Orchestrator runtime, concurrent specialist execution & synthesis

Status: **complete, additive, off by default.** No legacy behaviour changed.
No schema change (`SCHEMA_VERSION` stays 9). No migration. No installer. No
provider call. The paused `DEMO21` run was not touched. Nothing is enabled by
default.

Governing principle: *how do we perform the best possible engineering review of
this particular drawing collection, with the least unnecessary work?* Engineering
quality and evidence coverage decide the necessary work; no arbitrary cost ceiling
and no fixed per-drawing task limit is introduced.

Related authoritative documents: [ARCHITECTURE_V2.md](ARCHITECTURE_V2.md) (section
M, "Approved Phase 4"), [ENGINEERING_SKILLS.md](ENGINEERING_SKILLS.md) (section
16), [CHANGELOG.md](CHANGELOG.md),
[PHASE_V2_PHASE3_REPORT.md](PHASE_V2_PHASE3_REPORT.md),
[REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md](REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md).

---

## A. Roadmap and source-control integrity

- The Phase 1–3 qualification reports, `ARCHITECTURE_V2.md` section M, the five
  specialist reports and the DEMO21 remediation note were read before any change.
- The repository has a single initial commit (`Phase 5I baseline: recoverable
  source snapshot`) with a large pre-existing untracked/uncommitted backlog. No
  `git reset`, `clean`, `checkout`, `stash`, staging or discard was performed.
  The Phase 4 work is **additive new files plus small append-only edits** to
  existing files; the historical backlog was left byte-for-byte alone.
- Preserved as evidence (not modified): the Phase 1–3 reports, the historical
  `DEMO21` evidence, `snapshots/phase*`, and the deferred evidence/
  output-efficiency and resilience work (still listed as deferred below).
- Baseline before changes: `python -m pytest tests -q` → **967 passed, 6 skipped**.
- Roadmap alignment: Phase 4 implements the deterministic orchestrator *runtime*
  (component #4 / Stage 4) and the synthesis + coverage + follow-up-policy parts
  of component #8, as the sequencing revision in `ARCHITECTURE_V2.md` section M
  approved. No sequencing conflict was found: the Stage-0/1 deferred items
  (vector-geometry extraction, provider integration, broader specialist
  catalogue) are genuinely upstream of a live Phase 4 and remain deferred.
- New files added by this phase: `bim_review_engine/bim_engine/orchestrator.py`,
  `bim_review_engine/tools/benchmark_v2_orchestrator.py`,
  `bim_review_engine/tests/test_v2_orchestrator.py`,
  `bim_review_engine/tests/test_v2_orchestrator_reliability.py`,
  `bim_review_engine/tests/test_v2_phase4_documentation.py`,
  `snapshots/phase4/orchestrator-concurrency.json`, this report.

## B. Implemented orchestrator architecture

`bim_review_engine/bim_engine/orchestrator.py` (`ORCHESTRATOR_VERSION = "1.0.0"`,
`V2_ORCHESTRATOR_ENABLED = False`). It reuses the Phase 1–3 contracts and the
Phase 3 deterministic executors unchanged; it introduces **no second scheduler,
no task database, no external multi-agent framework, no autonomous agents, no
queue and no provider gate**.

Lifecycle — `orchestrate(db, run_id)`:

1. **Plan** — `plan_specialist_work` (Phase 3) derives `AnalysisRequirement`s,
   routes Skills, checks prerequisites and orders dependencies.
2. **Immutable evidence snapshot** — `EvidenceSnapshot` pins the canonical
   envelopes (identity and generation keys), each page's source-content
   fingerprint, the resolved/candidate relationship pairs and the question ids.
   `assert_snapshot_current` fails closed (`SnapshotStaleError`) if the live
   collection fingerprint **or** the resolved relationship graph changed after the
   snapshot, so no specialist decides from inconsistent or stale evidence.
3. **Bounded, dependency-ordered execution** — `dependency_waves` assigns
   deterministic levels; `execute_specialists` runs a wave through a bounded
   `ThreadPoolExecutor(max_workers)`.
4. **Deterministic synthesis** — `synthesize` (see D).
5. **Coverage re-computation** — `coverage_report` over the *effective*
   availability (see F); a caller- or plan-supplied coverage/status is never
   trusted.
6. **Follow-up policy V3** — `plan_follow_ups_v3` (see E).
7. **Planning circuit breaker** — `planning_circuit_breaker` (see E).

The durable artifact is `OrchestratorExecution`; `to_dict()` is the deterministic
artifact (content only) and `telemetry()` carries mode/worker-count/timing.

## C. Actual specialist execution and concurrency

- Independent requirements in a wave run concurrently; a dependent requirement is
  released only after its own prerequisites completed, and is released
  `blocked` (fail closed) otherwise.
- Results are aggregated by requirement key and sorted, so the aggregation is
  **identical regardless of completion order** — verified at 1, 2, 4 (and 8/16 in
  review) workers: identical `content_fingerprint()`, results, candidates and
  contradictions.
- A worker exception is isolated as status `error`; its dependents become
  `blocked`; the run does not crash. Cancellation is cooperative
  (`cancelled` before a task starts). A dependency cycle is broken to a
  deterministic order and its dependents are released fail-closed (never an
  infinite loop). Repeated requirement keys run once.
- Overhead: see H. The deterministic tasks are sub-millisecond, so concurrency
  does **not** improve wall-clock time for this workload; the default remains
  `max_workers=1`. Concurrency is retained and exercised because a genuinely
  heavier (e.g. bounded model) specialist would benefit, and the ordering
  guarantees are what make the workflow safe either way.

## D. Evidence reuse and synthesis

- One canonical evidence index and **one** `build_shared_analysis` derivation feed
  every specialist (proved: the derivation runs exactly once per orchestration and
  `shared_evidence_use` reports reuse). No page is re-extracted and no model is
  called. (A monkeypatched `extract_native_dimensions` counter records **zero**
  calls during an end-to-end run.)
- `synthesize`:
  - combines compatible observations (concordant equal-pair measurements become
    one grouped record, not N findings);
  - preserves independent provenance (union of producing skill ids and evidence
    refs; duplicates merged by a **subject-bound** identity so a bare fingerprint
    collision cannot false-merge);
  - detects contradictory specialist conclusions, including a candidate its own
    evidence validation did not admit, and carries the deterministic
    `conflicting_dimension` conflicts through to the synthesis report;
  - distinguishes extracted / interpreted / verified information — a candidate is
    `verified` only when **every** deterministic assessment of its subject admits
    it (the same AND used for the contradiction check), `interpreted` when it rests
    on model-derived evidence, otherwise `extracted`;
  - keeps every unresolved engineering question visible and tracks fulfilled vs
    unsatisfied requirements and the evidence gaps;
  - produces human-reviewable **candidates** only. It never raises an evidence
    level and never confirms a defect.

## E. Follow-up policy V3 and amplification tests

- `plan_follow_ups_v3` (`FOLLOWUP_POLICY_V3 = "3.0.0"`) records every proposal
  against a stable question identity and gives each the full ledger: source/target
  references, existing and conflicting evidence, the explicit missing information,
  a defensible reason, prior-investigation evidence, an **expected information
  gain**, a **testable resolution condition**, the coverage effect and the policy
  version.
- De-duplication is by **semantic region identity** (`stable_hash(page_uid,
  subject_key)`), so a crop cannot request a crop of itself and two overlapping
  questions about the same region (regardless of which specialist asked or which
  origin/missing-kind they carry) schedule **one** inspection, while distinct
  references/observations on the same page remain distinct. A resolved question
  yields no proposal; a model-flagged or low-trust question is never re-authorized
  (`already_investigated`).
- **Planning circuit breaker** — `planning_circuit_breaker` deterministically
  flags/suspends: a duplicate request in one round; a re-inspection of a question
  already requested/investigated; or accelerating expansion across **consecutive
  rounds that resolve nothing and add no new evidence**. On a trigger, planning is
  suspended and the unresolved questions are preserved; coverage stays partial and
  is never reported complete. It imposes no monetary ceiling and no fixed
  per-drawing limit.
- **DEMO21 negative regression** (mandatory): a synthetic page with **80**
  model-flagged observations yields **80+ visible questions** and **zero**
  necessary inspections — no observation is re-authorized. **Dense genuine
  review is not suppressed**: six genuinely unreadable pages yield **six**
  necessary inspections (one per page region), the breaker does not trip, and
  coverage stays partial with the questions visible.
- This phase dispatches **zero** follow-up requests to any provider; proposals are
  records, never executions.

## F. Engineering quality and coverage results

- Known-ground-truth discrepancy recall (controlled synthetic): the planted
  7200-vs-7500 dimension conflict across a related pair is identified as exactly
  one `conflicting_dimension` candidate (severity `inquiry`), and the concordant
  5400 dimension produces **no** false conflict.
- False positives: equivalent/valid measurements do not create conflicts
  (unit-aware, relationship-scoped comparison; two unrelated same-labelled spans
  are never compared). Quarantined/non-comparable readings never become
  authoritative conflict candidates.
- Correct specialist routing and dependency correctness: reading wave then
  dependent validation wave; a validation requirement is `blocked` if its
  dimension prerequisite fails.
- Evidence reuse: one shared derivation, zero page re-extraction.
- Unresolved-question accuracy: insufficient evidence is distinguished from
  absent evidence; satisfied requirements stay closed unless evidence meaningfully
  changes; a truncated canonical projection is a **native-only** coverage gap
  (never a paid perception) that keeps the page partial at the orchestrator
  boundary (the coarse page-level readability limitation).
- Coverage is recomputed across the orchestrator boundary and **folds the
  execution outcome**: a requirement whose analysis did not complete
  (error/blocked/cancelled) is reported unsatisfied, so a scope can never report
  complete while its specialist failed. A `skipped` result (a satisfied
  requirement with no deterministic executor, e.g. an evidence gap closed by a
  conclusive read) is not a failure and does not demote the requirement.
- No improved *production* recall or operational cost is claimed: the study is
  synthetic and offline. No live-provider A/B was performed (a raising-provider
  stub is not a live benchmark); live-provider measurement is deferred.

## G. Determinism, recovery and lifecycle safety

- Sequential vs concurrent determinism: byte-identical content fingerprints at
  1/2/4 workers, and across repeated calls (verified by test and by review
  probes at 8/16 workers).
- Dependency cycles, missing prerequisites, self/unknown dependencies: released
  fail-closed deterministically; no requirement is dropped.
- Worker exceptions and cancellation: isolated and visible; dependents blocked.
- Evidence snapshot consistency: a mutated projection or a changed relationship
  graph fails closed before any specialist runs.
- Duplicate work suppression: each requirement runs once; repeated keys collapse.
- Stable task/question identities: plan fingerprints, requirement dedupe keys and
  follow-up question ids are stable across calls.
- Cross-project isolation: two runs in separate databases have disjoint evidence
  identity keys and different snapshot fingerprints.
- No loss of valid evidence or questions: every planner question is preserved and
  every proposal attaches to a preserved question.
- The orchestrator performs **zero** database writes (proved with a SQLite
  authorizer) and creates no visual task.
- **Not integrated:** durable orchestrator task execution across a process
  restart. The V2 runtime is in-process and adds no queue and no second scheduler,
  so it is intentionally **not** production-wired and stays off by default. The
  remaining durability work is stated explicitly here rather than claimed as
  ready.

## H. Performance measurements

`tools/benchmark_v2_orchestrator.py`, 12 synthetic sheets, 35 requirements (23
independent, 2 waves), 5 repeats, offline, no provider:

| workers | mean ms | min ms | max ms | speedup vs 1 | content fingerprint |
|---|---|---|---|---|---|
| 1 | 10.85 | 7.15 | 20.41 | 1.000 | identical |
| 2 | 10.93 | 8.88 | 13.68 | 0.992 | identical |
| 4 | 10.82 | 9.42 | 12.47 | 1.003 | identical |

Observed honestly: concurrency gives **no meaningful speedup** for these
sub-millisecond deterministic tasks; the aggregation is identical across worker
counts and provider requests are 0. Default remains `max_workers=1`. Artifact:
[snapshots/phase4/orchestrator-concurrency.json](snapshots/phase4/orchestrator-concurrency.json).
Memory/CPU and SQLite overhead were not separately instrumented (the run is
read-only and short-lived); no claim is made about them.

## I. Independent adversarial review and corrections

Two independent reviewers (fresh context, no repo modifications) falsified the
invariants against the on-disk revision and produced executable counterexamples.
Confirmed defects were fixed and covered by regressions:

1. The synthesis report dropped the executed `conflicting_dimension` conflicts →
   `synthesize` now receives them (regression:
   `test_synthesis_surfaces_executed_conflicts`).
2. A candidate could be reported `verified` while its subject also had a
   non-admitting assessment → admission is now a single AND used by both the
   classification and the contradiction check (regression:
   `test_evidence_class_never_contradicts_admission`).
3. Region de-duplication was not semantic across question origins → now
   `page_uid + subject_key` (regression:
   `test_follow_up_region_dedupes_across_origins`).
4. Coverage completed a scope whose specialist failed → execution outcome folds
   into availability (regression:
   `test_coverage_not_complete_when_specialist_errors`).
5. The circuit-breaker growth signal was permanently disarmed after any prior
   resolution, tripped on 1→2, and ignored new evidence → consecutive-rounds rule,
   `min_new=3`, and new evidence counts as progress (regressions:
   `test_circuit_breaker_trips_on_sustained_runaway_after_progress`,
   `test_circuit_breaker_treats_new_evidence_as_progress`).
6. Duplicate `dedupe_key` requirements ran twice and double-counted contradictions
   → waves de-duplicate keys (regression:
   `test_duplicate_requirement_keys_run_once`).
7. `assert_snapshot_current` ignored the relationship graph → it now compares the
   resolved pairs (regression: `test_snapshot_staleness_covers_relationships`).
8. An empty plan reported `completed` while questions were open → corrected
   (regression: `test_empty_plan_with_open_question_is_not_completed`).
9. Candidate identity trusted a bare fingerprint string → subject-bound identity
   (regression: `test_candidate_identity_is_subject_bound`).
10. `round_from_plan` drew `resolved` from a different question population than
    `necessary` → same set now.
11. A cycle's docstring said "fails open" while dependents are blocked fail-closed
    → docstring corrected.
12. Worker-failure isolation was only tested sequentially → now tested at
    `max_workers=4`.
13. Fix #4 initially mis-demoted a `skipped` (no-executor) satisfied requirement →
    only real failures (error/blocked/cancelled) demote; regression
    `test_satisfied_evidence_gap_is_not_demoted_by_skipped_result`.
14. Two weak tests were strengthened (Phase-3 parity now compares full structured
    results; the no-loss test checks proposal/question coupling).

A local `/review uncommitted` pass plus two independent adversarial re-reviews
then examined the corrections and found three further confirmed defects in the new
code, all fixed with regressions (`tests/test_v2_orchestrator_review.py`, 4 tests):

15. Region de-duplication (by page+subject) could let a non-necessary page-level
    question (e.g. a native-only projection-truncation question) sort first and
    suppress a genuinely necessary inspection -> a region is now necessary when
    **any** of its questions is, the authoritative proposal is a necessary member,
    and authority is keyed by position (robust to any duplicate id).
16. Admission/contradiction identity was keyed on the bare element label, which
    recurs across sheets -> now scoped to the full candidate subject (source page
    + element + property + direction + target page); the evidence-validation
    observation emits those fields.
17. The breaker was fed the cumulative `compatible_observations` count (identical
    every round), permanently disarming its growth signal -> it now uses a genuine
    per-round evidence delta (`prior_evidence_keys`) and additionally flags
    sustained steady-amplitude non-progressing expansion; multi-round integration
    tests prove detection without false positives.

Re-review-verified: the three regression tests fail against a faithful simulation
of the pre-correction behaviour and pass after the fix; correction 2 matches
end-to-end on the real executor (both real candidates `verified`, zero
`unadmitted_candidate`); `duration_ms` <= external wall time; the synthesis
fingerprint is mode-independent; no Phase 3 drift; the 6 skips are all
environment-gated and no Phase 4 test is skipped or weakened. Residual latent
items accepted: a steady-rate (non-accelerating) disjoint-id expansion needs the
new 3-round signal (covered); admission is per-subject for the current executor
set (all real assessments admit); relationship-scope coverage does not attribute
open questions (unreachable today).

Deferred as documented limitations (not fixed): relationship-scope coverage does
not itself attribute open questions (currently unreachable — a relationship
question is attributed to its page); cooperative cancellation is tested only
pre-set, not mid-flight; `PlanRound.evidence_new` is now consumed by the breaker
but is a coarse proxy for "progress".

## J. Full regression results

- Engine suite after the additions and review fixes:
  `python -m pytest tests -q` → **1018 passed, 6 skipped** (baseline was 967
  passed, 6 skipped; +51 Phase 4 tests).
- Phase 4 tests: `test_v2_orchestrator.py` (27) +
  `test_v2_orchestrator_reliability.py` (14) + `test_v2_orchestrator_review.py` (4) + `test_v2_phase4_documentation.py` (6). The Phase 3 isolation guard was
  updated so the off-by-default orchestrator is the only permitted V2 consumer of
  the planner; no production module imports either.
- Desktop/Cargo suites were **not** run: the change is engine-only and no
  front-end or Rust surface was touched.

## K. Legacy and production isolation verification

- `V2_ORCHESTRATOR_ENABLED is False`; no module under
  `bim_review_engine/bim_engine/` other than `orchestrator.py` references the
  orchestrator import, and the orchestrator is imported by no production path
  (CLI/bridge/scheduler/controller). The orchestrator imports no provider module
  and makes no network call.
- The legacy eight-worker DeepSeek execution path is untouched; `specialist_
  planning.py`'s `run_deterministic_specialists` is unchanged (only additive
  helpers were added).
- The orchestrator writes nothing (SQLite authorizer records zero
  DELETE/INSERT/UPDATE) and queues no visual task; it therefore cannot dispatch
  provider work.
- No production/database state was modified; only synthetic temp databases and
  the repository's own test fixtures were used. The installed data under
  `%LOCALAPPDATA%` was never touched.

## L. Deferred functionality and remaining risks

- **Durable orchestrator execution** across a process restart (no queue, no second
  scheduler) — the V2 runtime is in-process; the existing single scheduler remains
  authoritative. This is the main remaining risk for a future enablement.
- **Coverage/uncertainty ledger persistence** and **live follow-up policy V3
  execution** — proposals are recorded, never dispatched.
- **Provider integration** (DeepSeek V4.1 Flash visual reasoning) — deferred; no
  live calls were made and no authorized content was transmitted.
- **Vector-geometry/annotation extraction**, identity/relationship-edge envelopes
  in the projection, and the broader specialist catalogue (S1–S5).
- **Live-provider A/B benchmark** — not performed; no production recall/cost claim
  is made.
- Relationship-scope coverage does not attribute open questions (unreachable
  today); mid-flight cooperative cancellation is not exercised.

## M. Final verdict

**PHASE 4 ACCEPTED.**
