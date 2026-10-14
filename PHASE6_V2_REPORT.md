# PHASE 6 REPORT — Engineering Quality Hardening, Durable Runtime & Provider Integration Foundation

Roadmap: `ARCHITECTURE_V2.md` §M (approved Phase 6, off by default).
Status: see §M (final verdict).

Honesty legend: **PROVEN** = observed from code/runtime/tests here; **IMPLEMENTED**
= production/qualification code added; **VERIFIED** = a specific runtime path was
exercised here; **NOT VERIFIED** = needs another environment/provider/reviewer;
**LIMITATION** = a boundary intentionally left in place.

Related authoritative documents: [ARCHITECTURE_V2.md](ARCHITECTURE_V2.md) (§M),
[ENGINEERING_SKILLS.md](ENGINEERING_SKILLS.md), [CHANGELOG.md](CHANGELOG.md), and
the Phase 1–5 reports ([PHASE5_V2_REPORT.md](PHASE5_V2_REPORT.md),
[PHASE_V2_PHASE4_REPORT.md](PHASE_V2_PHASE4_REPORT.md),
[PHASE_V2_PHASE3_REPORT.md](PHASE_V2_PHASE3_REPORT.md),
[PHASE_V2_PHASE2_REPORT.md](PHASE_V2_PHASE2_REPORT.md)).

Governing principle (unchanged): *how do we perform the best possible engineering
review of this particular drawing collection, with the least unnecessary work?*
Phase 6 hardens engineering *quality*, then reliability, then controlled provider
integration — in that order.

---

## A. Roadmap and source-control assessment (Gate 0)

**PROVEN.** Before any change: `AGENTS.md`, `ARCHITECTURE_V2.md` §M, the Phase 1–5
reports, both DEMO21 audit notes, the DEMO21 follow-up-amplification remediation and
`ENGINEERING_SKILLS.md` were read.

- **Actual implementation roadmap.** The §M sequencing revision (2026-10-14)
  replaced the original Stage-1-first ordering with off-by-default implementation
  phases. Phase 1 (canonical evidence + contracts), Phase 2 (native evidence +
  semantic corroboration), Phase 3 (evidence-driven planning & routing), Phase 4
  (orchestrator runtime, bounded concurrency, synthesis, follow-up V3, coverage,
  circuit breaker) and Phase 5 (controlled integration & A/B qualification) are
  implemented and accepted. The original **Stage 1** (evidence reuse, output
  efficiency, resilience) remains recorded as deferred in §M. **No material
  sequencing conflict was found.** Phase 6 is added to §M as one new subsection.
- **Source-control state.** The repository has a single commit
  (`4f6fd7a "Phase 5I baseline: recoverable source snapshot"`) and a large
  pre-existing untracked backlog (V1 and V2 sources, docs, phase reports,
  `.kilo/**`, snapshots). Phase 6 performs **no** `git reset`, `clean`, `checkout`,
  `stash`, stage or commit. Its changes are additive new files plus small
  append-only edits (`CHANGELOG.md`, `ARCHITECTURE_V2.md`, two source edits,
  `snapshots/phase6/`).
- **Versioned checkpoint strategy (proposed, not executed).** Because the V2 set
  has no git baseline (the Phase 2 F11 limitation), provenance should be
  established by committing the whole working tree in a **separate, authorized**
  step — never by a partial stage that could mix unrelated generated files. This
  is proposed, not performed here.
- **DEMO21 and production preserved.** The paused DEMO21 run and the installed DEV
  application were not touched. Everything runs on disposable temporary databases
  and synthetic PDFs; no `%LOCALAPPDATA%` path is read or written (see §K).
- **Reproducibility hazard (reported by review D).** The parent folder contains a
  second, near-identically named sibling directory (a "sníða" vs "sniða" accent
  difference) that is **not** this repository (it lacks `.git` and is a small
  stray copy). Tooling or a human using a relative path or a fuzzy name match can
  silently operate on the stray copy. All Phase 6 work was performed against the
  `.git` repository; the stray directory was not modified and should be removed or
  renamed outside this phase.

---

## B. Candidate-gating and relationship-divergence investigation (§1)

**PROVEN / IMPLEMENTED.** Two Phase-5 uncertainties were investigated with
executable counterexamples (`tests/test_v2_phase6_engineering_policy.py`), and a
consistent policy is now encoded in `bim_engine/v2_engineering_policy.py`.

### B.1 Candidate-gating asymmetry — what is actually true

Phase 5 §K recorded a *suspected* asymmetry: V1 drops a conflict whose evidence
validation does not materialise, while V2 keeps it and flags an `unadmitted_candidate`
contradiction. The investigation establishes exactly what is true:

- **Structural divergence is real.** The shipped V1 stage
  (`visual_controller.py`, in `_run_engineering_skills`) executes
  `if not assessment.materialize: … continue` — the conflict is dropped (only a
  `visual_skill_candidate_suppressed` event is recorded). V2's
  `_execute_dimension_consistency` emits every conflict as a candidate and
  `synthesize` records an `unadmitted_candidate` contradiction.
- **Reachability is latent on the current native path.** Both paths share
  `skill_evidence.assess_evidence`, native dimensions always carry coordinates, and
  both historically passed `native_text_corroborated=True`; therefore
  `assess_evidence` returns `verified_fact` (materialise `True`) for every native
  conflict, and the asymmetry cannot be triggered by a *native* fixture. It becomes
  reachable the moment a non-native (model-localised) reading enters a comparison.
- **An adjacent defect IS reachable in principle and is fixed.** Passing
  `native_text_corroborated=True` unconditionally is an evidence-authority defect:
  a `DIM_BASIS_MODEL_LOCALIZED` reading would be promoted to a *verified native
  fact*. `_execute_evidence_validation` now derives corroboration from the reading's
  basis (`native_corroboration_for_basis`), so the same inputs that produced
  `verified_fact` no longer do (regression:
  `test_model_localized_conflict_is_not_promoted_to_verified_fact`,
  `test_basis_derived_corroboration_is_the_root_fix`).
- **Classification is now explicit.** A candidate its own validation did not admit
  is classified `unvalidated` — never `extracted` (which implies supported
  evidence) — and its additional-evidence requirement is surfaced as an
  `additional_evidence_required` open question. It is neither silently dropped
  (V1's behaviour) nor falsely promoted (the old V2 behaviour).

### B.2 Unresolved-relationship divergence — consistent policy

V1 compares across *every* page→page edge; V2 requires a *resolved* relationship
and raises a `relationship_unresolved` open question otherwise. The policy is now
explicit and frozen (not merely a behavioural accident):

> A resolved relationship enables the deterministic comparison. An unconfirmed
> relationship can never support a confirmed engineering contradiction; the
> uncertainty remains visible and traceable; additional evidence requirements are
> explicit; human review remains authoritative.

This is retained as the **safer** behaviour (§ do not force parity where V1 is less
defensible). The divergence is measured, coded in the artifact
(`divergence_cases == ["unresolved_relationship"]`) and guarded by
`test_unresolved_relationship_stays_visible_and_authorizes_no_comparison`.

**Verdict:** one confirmed, *latent* evidence-authority defect (unconditional native
corroboration) — fixed with failing-then-passing regressions; one control-flow
asymmetry that is documented rather than "corrected toward V1"; one deliberate,
stricter divergence retained and tested.

### B.3 Corrections found by the independent review (§I)

The independent reviewers falsified three further policy defects, all now fixed
with regressions:

- **F1 — wrong relationship-status vocabulary.** `relationship_permits_comparison`
  accepted fictional statuses (`resolved`/`direct`/`confirmed`) instead of the
  engine's real resolved vocabulary (`resolved_unique`/`resolved_self`). Fixed to
  the production constants; an `inferred` basis is never confirmed.
- **F2 — element-less non-admitted candidate silently `extracted`.** Admission is
  now keyed on the full subject and `unvalidated` is returned even when the
  candidate carries no element label.
- **F3 — model evidence shadowed the non-admission.** The
  `additional_evidence_required` question is now generated from the admission
  decision, not from the evidence class, so a model-interpreted candidate that was
  not admitted still names the evidence it needs.
- **F4 — an over-broad docstring guarantee.** The policy docstring claimed V1 and
  V2 "cannot diverge"; the shipped V1 stage still hard-codes corroboration. The
  claim was corrected (V1 is unchanged; changing its evidence behaviour is a
  skill-versioned step out of Phase 6 scope). No production code emits
  `DIM_BASIS_MODEL_LOCALIZED`, so V1 behaviour is unchanged in practice.
- **D1 — coverage could report `complete` with an open question.** The
  additional-evidence question generated inside `synthesize` now enters the same
  question population the coverage ledger is recomputed from
  (`orchestrator.run_from_plan`), so coverage can never report complete while it is
  open (regression: `test_nonadmitted_candidate_keeps_coverage_partial`).

---

## C. Expanded V1/V2 ground-truth results (§2)

**IMPLEMENTED / VERIFIED.** `tests/_v2_phase6_fixtures.py` adds six stronger
collections (real PyMuPDF drawings through the production extract → index path):
multiple true conflicts, equivalent dimensions with/without an explicit unit,
ambiguous/quarantined dimensions, an interdisciplinary (AR/ST) conflict, a genuine
visual-only gap, and a conflict-plus-unreadable-plus-dense case. The A/B artifact
`snapshots/phase6/v2-ab-qualification.json` (tool: `tools/phase6_v2_ab.py`) runs
both engines on 15 cases (Phase 5 + Phase 6).

| case | truth | V1 recall | V2 recall | FP V1 | FP V2 | detected_by | note |
|---|---|---|---|---|---|---|---|
| multi_conflict | 2 conflicts | 1.0 | 1.0 | 0 | 0 | both | plans + detail |
| mixed_units | 0 (equivalent) | 1.0 | 1.0 | 0 | 0 | nothing_planted | `7200` vs `7200 mm` equal |
| quarantined | 0 | 1.0 | 1.0 | 0 | 0 | nothing_planted | ambiguity kept visible |
| interdisciplinary | 1 | 1.0 | 1.0 | 0 | 0 | both | AR ↔ ST |
| visual_only_conflict | 1 | 0.0 | 0.0 | 0 | 0 | **neither** | scanned-pixel gap |
| incomplete_and_dense | 1 | 1.0 | 1.0 | 0 | 0 | both | + unreadable + dense |
| Phase 5 (8 resolved) | — | 1.0 | 1.0 | 0 | 0 | both | parity |
| unresolved_relationship | 1 | 1.0 | 0.0 | 0 | 0 | v1_only | documented divergence |

Measured outcome (honest):

- **What V1 detects:** every planted native dimension conflict on every resolved
  case, and (via its all-edges comparison) the conflict across the *unconfirmed*
  edge.
- **What V2 detects:** the same native conflicts on resolved cases; it refuses the
  unconfirmed edge and keeps an explicit open question.
- **What neither detects:** `visual_only_conflict` — a genuine conflict that exists
  only in scanned pixels. The fixture rasterises the real drawing content (title
  block, axes and the `7000`/`7500` dimensions) into an image, so the conflict
  genuinely exists in the drawing but not in any machine-readable text layer. This
  is a perception gap, not a rule gap.
- **Gaps requiring a new Engineering Skill:** none in this benchmark. The
  dimension/evidence skills cover every planted native discrepancy; the remaining
  gap is visual interpretation.
- **Gaps requiring better visual interpretation:** `visual_only_conflict` (two
  scanned sheets). V2 correctly keeps two explicit necessary visual reads and
  coverage partial rather than declaring the review complete.
- **Legitimately unresolved:** `quarantined` (ambiguous reading kept visible),
  `unresolved_relationship` (unconfirmed edge), `incomplete_and_dense` and
  `visual_only_conflict` (native evidence incomplete).

**No recall superiority is claimed.** On the deterministic fixtures V2 is at
**parity** with V1 (it reuses V1's rules); V2's measured value is accounting and
safety (coverage ledger, uncertainty channel, evidence class, follow-up necessity).

---

## D. Engineering recall, precision and unresolved-question analysis

**VERIFIED.** Because both engines consume the same canonical evidence and reuse the
same deterministic rules, V1 and V2 have identical recall and zero false positives
on every resolved case. V2's precision is protected three ways: (1) false positives
that require comprehension of the medium are impossible on equivalent/ambiguous
readings (measured: `mixed_units`, `quarantined` → zero); (2) a non-admitted
candidate is `unvalidated` and cannot inflate the "verified" class; (3) the
`evidence_class` is derived from the candidate's own subject so an identical element
label on another drawing cannot interfere (Phase 4 regression, unchanged).

Unresolved-question analysis: `native_evidence_incomplete`,
`native_projection_truncated`, `relationship_unresolved`,
`dimensions_not_comparable`, `low_trust_observation` and
`additional_evidence_required` are all preserved and traceable; coverage is never
`complete` while any of them is open.

---

## E. Durable task and evidence lifecycle (§3)

**IMPLEMENTED / VERIFIED.** `bim_engine/v2_durable.py` connects the V2 orchestrator
to the **existing** durable infrastructure without a second scheduler, a second
database or a migration:

- writes go through the same `Database` connection and the same
  `BEGIN IMMEDIATE` transaction boundary as the rest of the engine;
- the two additive tables (`v2_orchestration_runs`, `v2_requirement_results`) are
  created **only** by the explicit `ensure_v2_durable_schema` opt-in — never by
  `init_schema` (`SCHEMA_VERSION` stays 9; verified: no `v2_*` DDL in `storage.py`).

Guarantees implemented and tested on disposable databases
(`tests/test_v2_phase6_durable.py`, 14 tests):

| Requirement | Mechanism | Test |
|---|---|---|
| Stable task identity | `(requirement_id, plan_digest)` primary key | `test_plan_is_idempotent` |
| Idempotent planning | `INSERT OR IGNORE` | `test_plan_is_idempotent` |
| Exactly-once commitment | `status='completed'` short-circuit + stable fingerprint | `test_commit_is_exactly_once_and_idempotent` |
| Claim exactly-once | `UPDATE … WHERE status='pending'` + rowcount | `test_claim_is_exactly_once` |
| Crash-safe recovery | `recover()` resets `running→pending`, never `completed` | `test_crash_recovery_requeues_running_without_duplicating_completed` |
| Restart durability | new connection over same file keeps committed work | `test_restart_durability_across_a_new_connection` |
| Fail-closed resume | changed snapshot / plan / version / run | `test_resume_fails_closed_*` |
| Pause / stop / resume | cooperative flags; committed work preserved | `test_pause_stop_and_resume_semantics` |
| Explicit states | `pending/running/completed/failed/blocked/deferred/cancelled` | `test_explicit_failed_and_deferred_states_keep_coverage_unsatisfied` |
| Deterministic coverage | recomputed from committed rows, order-independent | `test_coverage_reconstruction_is_deterministic_and_content_stable` |
| Provider idempotency | `provider_result` / `commit_provider_result` / `record_provider_attempt` | `test_provider_result_is_idempotent_no_duplicate_work` |

**LIMITATION (explicit, as required).** These tests prove the durable lifecycle
**interface** — identity, idempotency, crash recovery, fail-closed resume and
deterministic coverage — on disposable data. They do **not** prove restart-durable
execution of a *live provider run* (which requires the §L authorization). Ingestion
crash recovery remains the existing controller's job, unchanged.

**Hardened after the independent review** (reviewer C; §I): a committed row can no
longer be demoted by a late failure/defer marker; a `cancelled` task can never be
committed; `plan()` **fails closed** on a changed plan digest or evidence snapshot
for an existing run (so a replan can never orphan committed work and re-execute
it); every read/write is run-scoped (`(run_id, requirement_id, plan_digest)`
identity); and `stop()` is non-destructive (in-flight work is re-queued, never
stranded) while terminal `cancel()` is explicit.

---

## F. DeepSeek provider integration boundary and synthetic mock execution (§4)

**IMPLEMENTED / VERIFIED (mock only).** `bim_engine/v2_provider_integration.py`
implements the full 10-step dispatch path through the **existing**
`VisualModelProvider` abstraction, using the deterministic `ScriptedVisionProvider`
mock (`tests/test_v2_phase6_provider.py`, 10 tests):

| Step | Where | Evidence |
|---|---|---|
| 1. interpretation genuinely needed | `plan_provider_dispatch` (Phase 5 boundary) | one intent per necessary region |
| 2. canonical evidence checked first | `dispatch_provider_requests` open-question check | `test_canonical_evidence_is_reused_without_dispatch` |
| 3. region + question identified | `ProviderTask.question_id/region_key` | provenance test |
| 4. versioned provider task | `build_provider_task` (provider/model/prompt/schema/thinking/reasoning/output-size) | `test_provider_task_records_full_provenance` |
| 5. identity + provenance persisted | `V2DurableRun.commit_provider_result` | idempotency test |
| 6. existing provider infrastructure reused | `VisionRequest`/`VisionResponse`/`VisualModelProvider` | all tests |
| 7. output validated before the evidence model | `validate_provider_response` (JSON recovery, truncation salvage, schema validation) | `test_responses_are_validated_before_entering_the_evidence_model` |
| 8. results routed to Skills | validated observations returned for routing | observation assertions |
| 9. follow-up necessity reassessed | `resolved_question` + durable coverage | §E coverage tests |
| 10. coverage + candidates updated | durable coverage reconstruction | `test_provider_telemetry_…` |

Included handling: source-content authorization boundary (a **live provider is
refused by construction**), truncation (`salvage_truncated_objects`) and malformed
JSON (existing recovery), prompt/model/version provenance, canonical-evidence
reuse, duplicate/equivalent-request detection (one intent per region + durable
fingerprint), recovery without duplicate billing, and explicit unusable/refused
outcomes (recorded as *retryable failures*, never as completed results).

**NOT VERIFIED (by design):** no live DeepSeek call was made; no client content was
transmitted. The live synthetic qualification procedure is specified in §L and is
**not** executed.

**Hardened after the independent review** (reviewer B; §I): the dispatch fingerprint
binds the prompt/schema version; a truncated response is retained but never
committed as a resolved result and is retried (salvaged observations are tagged
`incomplete_output`); a parsed-but-empty body is `unusable_response` (not
`malformed`), with an explanatory error; the committed payload records the
question/region/page binding and the responder identity; only a
`VisualModelProvider` instance is accepted (duck-typed providers are refused); and a
region with no page binding — or an image bound to a different page — is refused.

---

## G. Follow-up V3 correctness and amplification testing (§5)

**VERIFIED.** Phase 5's amplification suite is unchanged and still green. Phase 6
adds `tests/test_v2_phase6_workload.py` and confirms:

- **No arbitrary ceiling.** Twelve genuinely unreadable sheets yield twelve
  necessary reads (not capped) and do not trip the breaker.
- **No equivalent provider work across specialists.** Two necessary questions about
  one region authorize exactly one dispatch intent.
- **No recursive self-reproduction.** A region already investigated in a prior round
  is not re-authorized (`prior_region_keys`).
- **Satisfied questions stay closed.** Repeated orchestration yields an identical
  open-question set and content fingerprint.
- **Telemetry does not determine coverage.** Provider usage/request telemetry is
  observable, but engineering coverage is reconstructed only from durably committed
  requirements; a provider attempt with no usable observation is recorded as
  *unsatisfied*.

---

## H. Performance and parallel execution measurements (§7)

**VERIFIED (deterministic processing only).** `tools/benchmark_v2_phase6.py` →
`snapshots/phase6/v2-performance.json`, on a dense 12-sheet collection (35
requirements):

| Metric | Measurement |
|---|---|
| pages / requirements | 12 / 35 |
| cold orchestration | ~3.85 ms |
| warm orchestration | ~3.98 ms (byte-identical fingerprint) |
| shared analysis reuse | one derivation shared by all specialists |
| perception calls / re-extractions | 0 / 0 |
| durable plan → commit all | idempotent; coverage complete |

Concurrency (`benchmark_execution`, 3 repeats): mean ≈ 10.4 / 8.6 / 9.5 ms at
1 / 2 / 4 workers. **No speedup is claimed**: the deterministic tasks are
sub-millisecond, the differences are within noise, and the default remains
`max_workers=1`. Provider latency and cost are excluded (zero provider requests).
Durable-state write amplification is bounded: one row per requirement plus one row
per committed provider result.

---

## I. Independent adversarial review and corrections (§8)

**VERIFIED.** Four independent reviewers were run read-only with fresh context,
each asked to falsify a specific set of Phase 6 claims and to produce executable
counterexamples:

- **A** — engineering correctness and false negatives;
- **B** — evidence authority, provenance and semantic binding;
- **C** — provider idempotency, lifecycle and crash recovery;
- **D** — concurrency, deterministic synthesis/coverage and follow-up amplification.

### I.1 Confirmed findings and corrections

| # | Reviewer | Sev | Finding | Disposition |
|---|---|---|---|---|
| F1 | A | correctness | `relationship_permits_comparison` used a fictional status vocabulary, so no real resolved edge permitted a comparison | **Fixed** — uses `RESOLVED_UNIQUE`/`RESOLVED_SELF`; `inferred` never confirmed; test updated |
| F2 | A | correctness | An element-less non-admitted candidate was silently classified `extracted` | **Fixed** — admission keyed on the full subject; `unvalidated` returned regardless of element; regression added |
| F3 | A | correctness | Model provenance shadowed the non-admission, dropping the additional-evidence question | **Fixed** — the question is generated from admission, not evidence class; regression added |
| F4 | A | correctness | The docstring claimed V1/V2 "cannot diverge", but V1 still hard-codes corroboration | **Corrected** — claim reworded; V1 left unchanged (skill-versioned change out of scope); latency noted |
| F5 | A | minor | `_detected_by` conflated partial detection with "neither" | **Fixed** — `partial` classification added |
| F6 | A | minor | The "phase5 and phase6" regression test ran only Phase 5 fixtures | **Fixed** — parametrised over Phase 5 + Phase 6 resolved cases |
| F7 | A | minor | `visual_only_conflict` used empty pages, so the "scanned conflict" was unverifiable | **Fixed** — the fixture now rasterises the real drawing (including `7000`/`7500`) into an image, so the conflict genuinely exists in pixels |
| F8 | A | nit | Dead `verified_subjects` local in `synthesize` | **Removed** |
| F9 | A | minor | Recall assertion over zero-discrepancy (vacuous) cases was described as "detected" | **Fixed** — equivalence cases asserted as no-findings, not detection |
| F10 | A | minor | The asymmetry test is a boundary-level counterexample, not a live V1 call | **Accepted** — labelled as a boundary counterexample; the native path cannot trigger it (documented) |
| F11 | A | nit | `RELATIONSHIP_UNRESOLVED_ORIGIN` was hard-coded in the planner | **Fixed** — the planner now uses the constant |
| B1 | B | medium | A truncated-salvaged response was committed as a resolved result and never retried (contradicting the salvage contract) | **Fixed** — a truncated response is retained but `complete=False`, `resolved_question=False`, never committed, and retried; regression added |
| B2 | B | medium | The request fingerprint did not bind prompt/schema version, so a result under a superseded prompt could be reused | **Fixed** — `PROMPT_VERSION`/`VISUAL_SCHEMA_VERSION` are part of the dispatch fingerprint |
| B3 | B | medium | `native_corroboration_for_basis(None)`/unknown bases were fail-open (treated as native) | **Fixed** — fails closed: only the two explicit native bases corroborate; regression added |
| B4 | B | low/med | A well-formed but empty/unsupported body was reported `malformed` with no error | **Fixed** — parsed-but-empty is `unusable_response` with an explanatory error; regression added |
| B5 | B | low | A truncated response whose salvaged object(s) were all rejected was reported `truncated_salvaged` (inconsistent with the no-object case) | **Fixed** — any truncated response with no usable observation is `unusable_response` |
| B6 | B | low | Surviving salvaged observations were not tagged incomplete | **Fixed** — salvaged observations are `incomplete_output` (in `VALID_UNTRUSTED`) with a note |
| B7 | B | low | The committed payload omitted the semantic binding and the responder identity | **Fixed** — provenance now records question/region/page/origin and responder provider/model/finish_reason |
| B8 | B | low | The module docstring implied steps 8–10 were implemented inside it | **Corrected** — the docstring now states they are realized by the orchestrator/planner consuming the module's outputs |
| BS1 | B | low (suspicion) | `_ensure_mock_provider` was attribute-based, not type-based | **Hardened** — a `VisualModelProvider` instance is now required, so a duck-typed provider cannot bypass the refusal |
| BS2 | B | low (suspicion) | Region↔page binding was caller-supplied and unvalidated | **Hardened** — dispatch now refuses a region with no page binding or an image whose `page_uid` does not match |
| C1 | C | high | A committed row could be demoted by a late `mark_failed`/`defer`, then overwritten by a new commit | **Fixed** — terminal-state guard; `_set_state` refuses terminal rows; regression added |
| C2 | C | high | `stop()`+`resume()` stranded cancelled work; the run could never complete | **Fixed** — `stop()` is non-destructive (in-flight re-queued); terminal `cancel()` added; regression added |
| C3 | C | medium | `commit()` could complete a `cancelled` task | **Fixed** — `commit()` fails closed on cancelled rows; regression added |
| C4 | C | med/high | `plan()` with a changed digest orphaned committed work and re-executed it | **Fixed** — `plan()` fails closed on a changed digest/snapshot; regression added |
| C5 | C | medium | `commit`/`_set_state`/provider queries were not run-scoped; two runs could contaminate | **Fixed** — identity `(run_id, requirement_id, plan_digest)`; all reads/writes run-scoped; regression added |
| D1 | D | medium | Coverage could report `complete` while an `additional_evidence_required` question was open | **Fixed** — the question now reaches the coverage ledger; regression added |
| D2 | D | low/med | `run_from_plan` returns `status="completed"` for a run with open questions (inconsistent with the no-results branch) | **Documented, not changed.** The change was attempted: making the all-completed branch return `insufficient` when a question is open breaks the established Phase 4 acceptance test `test_end_to_end_orchestration_on_real_pdfs`, which asserts `completed` for the clean two-sheet case. So `status` (execution outcome) and `coverage` (engineering completeness) are intentionally distinct signals; recorded as a limitation (§K.1). |
| D3 | D | low | `assert report.provider_requests >= 0` was vacuous | **Fixed** — exact telemetry counts asserted |
| D4 | D | low | The "satisfied questions" test was trivially true | **Fixed** — asserts no question invented/changed and no re-authorized proposal across runs |
| D5 | D | low | A vacuous assertion in the pre-existing Phase 5 amplification test | **Not changed** — a pre-existing Phase 5 test, out of Phase 6 scope (noted) |

Checks the reviewers found **no** defect in: determinism at 1/2/4 workers (including
the forced unvalidated path); the claim guard under 5 concurrent connections (0
duplicate claims); no SQL injection; the `provider_result` / `record_provider_attempt`
state machine; `ensure_v2_durable_schema` additivity and `SCHEMA_VERSION`
invariance; the `matches()` ground-truth metric (not gameable); and the
`mixed_units`/`quarantined` zero-false-positive results (genuine, not vacuous).

---

## J. Full regression results

**VERIFIED.** Baseline before Phase 6: `python -m pytest tests -q` →
**1057 passed, 6 skipped**. After Phase 6 and every review correction:
`python -m pytest tests -q` → **1126 passed, 6 skipped** (69 new Phase 6 tests).
The 6 skips remain the environment-gated pre-existing skips. The Phase 6 A/B and
performance artifacts regenerate deterministically
(`snapshots/phase6/v2-ab-qualification.json`, `snapshots/phase6/v2-performance.json`).

**Not run:** desktop `npm run typecheck`/`test:layout` and Rust `cargo test`.
Phase 6 changes no front-end or Rust surface (engine-only, additive), so these are
intentionally not run — the same scoping as Phase 5.

---

## K. Production isolation verification (§9)

**PROVEN.**

- **V2 off by default.** `V2_ORCHESTRATOR_ENABLED`, `V2_SPECIALIST_PLANNING_ENABLED`,
  `V2_QUALIFICATION_ENABLED`, `V2_LIFECYCLE_ENABLED`,
  `V2_PROVIDER_DISPATCH_ENABLED`, `V2_PROVIDER_INTEGRATION_ENABLED`,
  `V2_ENGINEERING_POLICY_ENABLED`, `V2_DURABLE_ENABLED` are all `False`.
- **No production import.** No production module (CLI / bridge / controller /
  scheduler) imports any Phase 6 module; the new modules are imported only by the
  off-by-default V2 modules and tests. (Verified by scanning `bim_engine/*.py`,
  `desktop/bridge/bim_bridge.py`, `cli.py`, `controller.py`.)
- **No schema change / no migration.** `SCHEMA_VERSION` stays 9; `storage.py`
  contains no `v2_*` DDL; the durable tables are created only by an explicit opt-in.
  Installed production databases are untouched.
- **No transmission.** No live provider call; a live provider is refused by
  `_ensure_mock_provider`.
- **No installer / no app replacement / no DEMO21 action.** None performed.
- **Isolation allowlists.** The two existing V2 isolation allowlists were reviewed;
  no production consumer was added. (One allowlist test needed a docstring reword so
  a *mention* of the planner module was not mistaken for an import — the guard's
  intent is unchanged.)

### K.1 Limitations deliberately left in place

- **Candidate-gating asymmetry is latent, not eliminated.** On the current native
  path both engines share `assess_evidence`, native dimensions always carry
  coordinates and V1 still hard-codes corroboration; the asymmetry is documented
  and would matter only if a model-localised reading entered a comparison.
- **V1 is not routed through the Phase 6 policy.** Making V1 derive corroboration
  from basis would be a skill-versioned behavioural change, out of Phase 6 scope.
- **`status` vs coverage (review D).** `OrchestratorExecution.status` is the
  *execution* outcome; `coverage` is the *engineering completeness* signal. A run
  can be `completed` (all requirements ran) while coverage is `partial` (questions
  open). This is unchanged Phase 4/5 semantics — it is *intentional*, as
  `test_end_to_end_orchestration_on_real_pdfs` asserts `completed` for the clean
  two-sheet case, and changing it would break that accepted test; now stated
  explicitly so the two signals are not conflated.
  **Superseded by the addendum (§N, 2026-10-14):** the record above is preserved
  as the Phase 6 evidence, but the *justification* ("changing it would break an
  accepted test") was insufficient. The final acceptance check makes `status` a
  pure execution signal, adds the authoritative coverage-derived
  `engineering_complete()` and locks the contract with tests; the all-completed
  semantics are unchanged.
- **Durable provider execution across a real restart** is not exercised; only the
  deterministic-mock path is. The live procedure remains §L.
- **`v2_engineering_policy.relationship_permits_comparison` is not yet called by
  the production planner** (which uses `graph.resolved_page_pairs()`); it is the
  policy source of truth exercised by tests until wired.

---

## L. Remaining requirements for a small authorized live synthetic DeepSeek qualification

**NOT VERIFIED (specified, not executed).** A future, separately authorized live
experiment must:

1. use a *disposable* synthetic collection (never client drawings, never DEMO21);
2. require explicit, content-bound operator authorization plus verification of the
   exact current content fingerprint (historical authorization is not consent for
   changed files);
3. run the V1 pipeline to its current depth and the V2 path with an identical
   budget through `plan_provider_dispatch`'s recorded configuration, dispatching at
   most one call per necessary region (via the existing authorized provider
   `bim_engine.vision.build_provider`, replacing the mock in
   `dispatch_provider_requests`);
4. measure ground-truth recall, false positives, evidence validity (semantic
   corroboration), repeated perception/cost, follow-up necessity and duplicate
   billing against the planted labels;
5. separate model/provider latency and cost from the deterministic-processing
   measurements in §H.

---

## M. Final verdict

Phase 6 resolves the Phase 5 engineering-quality uncertainties with executable
counterexamples and a frozen policy, fixes one confirmed (latent) evidence-authority
defect, expands the ground-truth benchmark with honest gap reporting, adds a durable
lifecycle that is exactly-once and crash-safe on disposable data, and adds a
controlled provider-dispatch foundation that is fully exercised with a deterministic
mock and refuses live calls by construction. V2 remains off by default; production
data is untouched; the full engine suite is green.

Acceptance requires: no regression on established ground-truth cases; valid,
source-bound evidence and human-reviewable candidates; correct unresolved-question
reporting; meaningful specialist coordination; no unjustified repeated provider
work; no uncontrolled follow-up amplification; correct lifecycle behaviour at the
boundaries actually implemented; V2 gated and off by default; production data
untouched; and confirmed defects from the independent review corrected and verified.

**PHASE 6 ACCEPTED.**

All four independent reviewers' **confirmed** defects (A F1–F4, B B1–B7, C C1–C5,
D D1/D3/D4) are corrected with regressions; the two documented non-changes
(review D D2 `status`-vs-coverage semantics, review D D5 a pre-existing Phase 5
test) and the accepted boundaries (§K.1) are recorded. The full engine suite is
green (1126 passed, 6 skipped), the A/B and performance artifacts regenerate
deterministically, and production isolation is verified (§K).

---

## N. Addendum — final acceptance check (2026-10-14): execution status vs engineering completeness (review D D2)

**Scope.** A final Phase 6 acceptance check re-examined review D D2: *is the
deliberate distinction between `status="completed"` (execution finished) and
incomplete engineering coverage consistently enforced across every consumer, and
is any run with unresolved mandatory engineering questions ever presented as a
fully completed engineering review?* The original D2 disposition rested on "an
existing test expects `completed`"; that was not, on its own, sufficient
justification.

**PROVEN (audit).** Every consumer already keeps the two signals separate; none
derives completeness from `status`:

- **Result materialisation** — `OrchestratorExecution.to_dict()` carries `status`
  and `coverage` side by side; `V2DurableRun.coverage()` reports a requirement
  `satisfied` only when it is durably `completed` (every other state is
  unsatisfied).
- **Reporting/qualification** — `AnalysisOutcome` records coverage completeness and
  open questions and exposes **no** execution-status field, so a reporter cannot
  mistake one for a finding-completeness flag.
- **Lifecycle decisions** — `V2RunBoundary.status()` returns `status` and
  `coverage` separately; `running` is a pure lifecycle question; resume/stop
  never treat coverage as execution.
- **GUI status presentation** — the shipped UI derives visual completeness from the
  per-page coverage map, `completed_with_failures` and the backend
  `visual_incomplete` verdict (Tauri `classify_visual_incomplete`), never from a
  bare `completed` status (`desktop/src/views/verkefni.ts`). The V2 coverage
  ledger's UI/report wiring remains explicitly deferred (§M), so no planned V2 GUI
  surface may read completeness from `status`.

**Correction (the one real inconsistency).** `run_from_plan`'s no-results branch
mixed the engineering question set into `status` (`completed` only when nothing
was unresolved), unlike the all-completed branch — so `status` was not a pure
execution signal. Fixed: `status` is now a pure function of the specialist
results (a run that executes no requirement is `insufficient` regardless of the
question set). This is strictly *more* conservative and changes no consumer
output shape, fingerprint or default.

**Enforcement.** `OrchestratorExecution.engineering_complete()` is added as the
single authoritative, coverage-derived completeness signal (`status` is never
consulted). `tests/test_v2_phase6_status_vs_coverage.py` (8 tests) locks the
contract on the production path and across the qualification, durable-lifecycle
and run-status-view consumers; the D2 regression fails against the pre-change
implementation. The authoritative statement lives in `ARCHITECTURE_V2.md` §M.

**VERIFIED.** Full engine suite: **1134 passed, 6 skipped**. No schema change, no
migration, no installer, no live provider call, no `DEMO21` action, V2 still off by
default.

**Verdict for the addendum.** `IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL
REVIEW`.

---

## Addendum - final adversarial review (2026-10-14)

Independent review of the complete Phase 6 implementation and the
status-versus-coverage corrections, run against the engine on disposable temporary
databases only: no installed/`DEMO21` data touched, no provider call, no application
version installed, V2 off by default.

### Confirmed defects corrected (each with a regression)

1. **A missing mandatory analysis could read as covered.** A satisfied requirement
   whose analysis skill had no deterministic executor reached the terminal
   `skipped` state and was still counted as satisfied, so a coverage scope could
   read `complete` and `engineering_complete()` `True`. Now a `skipped` *analysis*
   requirement (one with a skill) is demoted; a satisfied evidence-gap requirement
   (no skill) still legitimately stays satisfied.
2. **A partly-ambiguous sheet read as complete.** `_non_comparable_questions`
   raised its open question only when *every* dimension token was non-comparable, so
   a page with one comparable token plus one quarantined/combined token (e.g.
   `5200/5300`) reported `complete` with the ambiguous reading silently gone. Now any
   **quarantined** token keeps the page partial.
3. **A truncated question set dropped surplus open questions.** `questions_truncated`
   now surfaces an explicit open question (no artifact-level silence).
4. **A suspended run could read engineering-complete.** A circuit-breaker suspension
   preserved unresolved questions that never reached the coverage ledger; they are
   now folded in, so coverage stays `partial` while planning is suspended.
5. **Durable lifecycle (`v2_durable.py`).** `cancel()` did not cover
   `failed`/`blocked` (a cancelled run could still be completed through a leftover
   failed row); `resume()` reopened a terminally cancelled run; `claim()`/`commit()`
   did not enforce the lifecycle version; `next_pending(include_failed=True)`
   returned tasks `claim()` could never claim; and `plan()`'s fail-closed guard was
   a check-then-upsert TOCTOU. All corrected (terminal `RUN_CANCELLED`, version guard
   in `_plan_digest`, failed rows reclaimable, guard read inside `BEGIN IMMEDIATE`).
6. **Provider integration (`v2_provider_integration.py`).** The durable-reuse check
   ran *after* the source-image guard, so a resume without the rendered region
   raised instead of reusing the committed result; and the committed provenance
   omitted `task_kind`/`timeout_s`. Corrected.

### Status versus coverage (verified)

- `OrchestratorExecution.status` is a pure function of the specialist results and
  never of the question set. `engineering_complete()` derives only from `coverage`
  (planned requirements + effective evidence + every unresolved question); it is
  unrelated to `status` and was confirmed to remain `False` when `status` is
  relabelled.
- The four states are distinguishable: *empty plan with no applicable work* ->
  `coverage` complete with the distinct reason "no analysis requirement and no
  unresolved question" while `status` is `insufficient`; *missing mandatory
  analysis* -> `not_covered`/`partial`; *failed execution* -> `status` error with
  `partial`; *legitimately complete coverage* -> `status` completed with complete
  coverage.
- No consumer derives completeness from `status`: qualification (`AnalysisOutcome`,
  which has no status field), the durable `V2Checkpoint`/run-status view (status and
  coverage kept separate) and result materialisation.

### GUI (verified)

The current GUI completion checks (`desktop/src/views/verkefni.ts` and
`desktop/src-tauri/src/jobs.rs::classify_visual_incomplete`, plus the frontend
`GUIConsent`/completeness contract) apply to the shipped **legacy V1 visual engine**
artifacts (`visual-status`: `status`, per-page `coverage`, `task_states`, and the
backend `visual_incomplete`/`completed_with_failures` verdict). No V2 module feeds
the GUI. The V2 coverage-ledger persistence and its GUI wiring remain **explicitly
deferred** (ARCHITECTURE_V2.md section M).

### Reviewed with no defect found

Concurrency determinism at 1/2/4 workers (byte-identical content fingerprint),
thread-safety (no worker touches the shared SQLite connection), follow-up
region deduplication ("never suppress a necessary read"), `dependency_waves` cycle
handling, evidence-class/admission subject matching, and the status/coverage
orthogonality. Lower-severity findings deliberately left as documented limitations
(provider telemetry counter, fingerprint page-binding, image<->page label,
truncated nested structured record, concurrent live resume) are recorded in
`CHANGELOG.md` with justification.

### Suites

`tests/test_v2_phase6_status_vs_coverage.py` (+4), `..._durable.py` (+4),
`..._provider.py` (+2); engine suite **1144 passed / 6 skipped**; desktop
`typecheck` + layout contract 27/27; Rust `cargo test` 103 + 3 (engine-only change,
desktop/Rust unaffected).

---

## Addendum — final independent acceptance review (2026-10-14)

An independent, fresh-context adversarial review (five reviewers plus one
re-reviewer, lead-consolidated) examined the corrected Phase 6 code on disposable
temporary databases only: no installed/`DEMO21` data touched, no provider call, V2
off by default.

**Verified closure of the six corrected defect classes.** (1) *Missing mandatory
analysis* — a satisfied requirement whose analysis skill has no deterministic
executor is demoted (`_availability_with_execution`); a scope can no longer read
`complete`. (2) *Partially quarantined evidence* — any quarantined token keeps the
page partial (`_non_comparable_questions`). (3) *Truncated questions* —
`questions_truncated` surfaces an open question through `run_from_plan`. (4)
*Suspended-run coverage* — a triggered breaker now ALWAYS leaves an open
`planning_suspended` question, even when its preserved set is empty. (5) *Durable
lifecycle* — terminal-run enforcement is now complete (below). (6) *Provider
reuse/provenance* — durable reuse, incomplete-transport handling and open-member
canonical reuse are corrected (below). Classes (1)-(3) and the coverage-derived
`engineering_complete()` contract were independently reproduced and PROVEN.

**New defects found and corrected** (each with a failing-first regression, then
independently re-reviewed):

- Durable (`v2_durable.py`): a cancelled run could accept *new* work (a provider
  result inserted after `cancel()` committed); `stop()`/`pause()` could overwrite
  the terminal status and re-enable `resume()`; `checkpoint()` had no
  lifecycle-version guard; `commit_provider_result()` was not atomic; provider rows
  stamped the module version; and `resume()` had an unguarded read->write window a
  concurrent `cancel()` could race. All fixed.
- Coverage (`orchestrator.py`): a triggered suspension with an empty preserved set
  could still read `engineering_complete()==True`. Fixed.
- Provider (`v2_provider_integration.py`): durable reuse dropped the stored
  observations; `transport_status='incomplete'` with no `finish_reason` was
  committed as resolved; and a resolved authoritative proposal could suppress a
  still-open necessary member on the same region. Fixed.
- Follow-up V3 (`orchestrator.py`): a stale resolved id no longer marks every later
  round as progress; `_evidence_delta` now excludes model-produced evidence keys
  (so a crop's own readings cannot manufacture progress); and a constant
  1-2-per-round non-progressing expansion is now detected.

**Real process-restart / failure-injection evidence (not simulated).** A separate
OS process performed plan -> claim -> commit -> claim-and-crash (`os._exit(0)`),
leaving committed work and one `running` row; a NEW OS process re-opened the same
file, `recover()`ed exactly the running row (committed work preserved), reused the
durable provider result (no re-billing), refused a changed plan digest, and
produced a byte-identical `content_fingerprint` in two independent processes.
Cancel + a fresh process refused commit/resume. (Contrast: the in-suite
`test_restart_durability_across_a_new_connection` is an in-process connection
re-open — a simulated restart.)

**Suites.** Engine: **1157 passed / 6 skipped** (1144 baseline + 13 regressions).
Desktop `npm run typecheck` exit 0 and layout contract 27/27. Rust
`cargo test --features custom-protocol,installed` 103 unit + 3 integration = 106
passed. V2 remains off by default; `SCHEMA_VERSION` 9; no `v2_*` DDL in
`storage.py`; no production import of any V2 module; no credential or
`%LOCALAPPDATA%` access.

**Documented residuals (not corrected).** The breaker still treats *any* per-round
resolution (even a token question) or trusted new evidence as progress (the
established policy; the primary amplification controls remain region
de-duplication, `already_investigated`, and the model-flag zero-read rule); a
non-comparable but non-quarantined extracted dimension token is not surfaced; the
provider telemetry counter semantics; the fingerprint binds the region key rather
than the later page field; the image<->page guard accepts the region key as a
label; `V2_PROVIDER_INTEGRATION_ENABLED` is informational (the real control is
`_ensure_mock_provider` plus the absence of any production import); breaker-preserved
questions are not localized per page; and the `.kilo/` acceptance evidence is not
gitignored. See `CHANGELOG.md`.

