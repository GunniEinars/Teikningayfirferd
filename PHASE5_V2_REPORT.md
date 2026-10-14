# PHASE 5 REPORT — Controlled Integration & Comparative Engineering Qualification

Roadmap: `ARCHITECTURE_V2.md` §M (approved Phase 5, off by default).
Status: see §L.

Honesty legend: **PROVEN** = observed from code/runtime/tests here; **IMPLEMENTED**
= production/qualification code added; **VERIFIED** = a specific runtime path was
exercised here; **NOT VERIFIED** = needs another environment/provider/reviewer;
**LIMITATION** = a boundary intentionally left in place.

Related authoritative documents: [ARCHITECTURE_V2.md](ARCHITECTURE_V2.md) (section
M), [ENGINEERING_SKILLS.md](ENGINEERING_SKILLS.md) (section 17),
[CHANGELOG.md](CHANGELOG.md), and the Phase 1–4 reports
([PHASE_V2_PHASE4_REPORT.md](PHASE_V2_PHASE4_REPORT.md),
[PHASE_V2_PHASE3_REPORT.md](PHASE_V2_PHASE3_REPORT.md),
[PHASE_V2_PHASE2_REPORT.md](PHASE_V2_PHASE2_REPORT.md)).

Governing principle: *how do we perform the best possible engineering review of
this particular drawing collection, with the least unnecessary work?* Phase 5
integrates and **measures**, it does not assume.

---

## A. Roadmap and source-control integrity (Gate 0)

**PROVEN.** Before any change, AGENTS.md, `ARCHITECTURE_V2.md` §M, the Phase 1–4
reports, both DEMO21 audit notes, the DEMO21 follow-up-amplification remediation and
the specialist research were read.

- **Actual implementation roadmap.** The §M sequencing revision (2026-10-14)
  replaced the original Stage-1-first ordering with narrower, off-by-default
  implementation phases. Phase 1 (canonical evidence + contracts), Phase 2
  (native evidence + semantic corroboration), Phase 3 (evidence-driven planning &
  routing) and Phase 4 (orchestrator runtime, bounded concurrency, synthesis,
  follow-up V3, coverage, circuit breaker) are implemented and accepted. The
  original **Stage 1** (evidence reuse, output efficiency, resilience) remains
  recorded as deferred in §M.
- **Necessary prerequisites.** Phase 5 requires a *complete* V2 path, which
  already exists (`orchestrate`); a *faithful* V1 baseline, which exists as the
  shipped deterministic engineering-skills stage
  (`VisualController._run_engineering_skills`); and a reproducible fixture
  collection, which did not exist and is added here. **No material sequencing
  conflict was found.**
- **DEMO21 and production preserved.** The paused DEMO21 run and the installed DEV
  application were not touched. Everything in Phase 5 runs on disposable
  temporary databases and synthetic PDFs. No `%LOCALAPPDATA%` path is read or
  written.
- **Untracked Git backlog.** The repository has a single commit
  (`4f6fd7a "Phase 5I baseline: recoverable source snapshot"`) and a large
  pre-existing untracked/uncommitted backlog (V1 and V2 sources, docs, phase
  reports, `.kilo/**` evidence, snapshots). Phase 5 performs **no** `git reset`,
  `clean`, `checkout`, `stash`, stage or commit. Its changes are additive new
  files plus small append-only edits (two isolation allowlists, `CHANGELOG.md`
  and `ARCHITECTURE_V2.md`/`ENGINEERING_SKILLS.md` sections, and a `git status`
  line `?? snapshots/phase5/`). **Source provenance plan:** the untracked V2 set
  cannot be diffed against a git baseline (the Phase 2 F11 limitation); establish
  provenance by committing the whole working tree in a separate, authorized step
  (not part of Phase 5). No unrelated change was staged or discarded.
- **Deferred Stage-1 items — where they belong.** Audit result (see §G): most
  Stage-1 mechanisms already exist in the shipped vision path (truncation salvage
  `visual_schema.salvage_truncated_objects`, fragmented-object recovery,
  per-task output sizing `vision.resolve_max_output_tokens`, per-kind thinking
  policy, `_config_snapshot` provenance including `thinking`/`reasoning_effort`).
  Their **V2-side** use cannot be exercised until V2 may call a provider, which
  remains gated. Phase 5 adds the *provider-boundary provenance/plan*
  (`v2_provider_boundary.py`) that a future live V2 call must go through.

---

## B. Integrated V2 workflow

**IMPLEMENTED / VERIFIED.** The complete V2 path is a single entry point,
`bim_engine.orchestrator.orchestrate(db, run_id)`; Phase 5 adds no competing
pipeline, no second datastore and no second scheduler. On one synthetic project
the workflow is:

```
real synthetic PDFs
  → ProcessingController.start_run         (PDF ingestion & indexing)   [existing]
  → IndexingController.index_run            (identity, markers, refs, relationships)
  → build_collection_model                  (canonical evidence projection)
  → plan_specialist_work                    (requirements, routing, dependency order)
  → build_evidence_snapshot                 (immutable, versioned evidence snapshot)
  → execute_specialists                     (bounded, dependency-ordered waves)
  → synthesize                              (de-duped candidates, contradictions,
                                             extracted/interpreted/verified classes)
  → coverage_report                         (recomputed; never trusts the plan)
  → plan_follow_ups_v3 + circuit breaker    (necessity, region de-dup, suspension)
  → human-reviewable candidates + unresolved questions
```

**PROVEN** end-to-end on real synthetic PDFs by
`tests/test_v2_phase5_ab.py` and `tests/test_v2_phase5_followup_amplification.py`:
the run produces human-reviewable candidates, a coverage ledger, structured
unresolved questions and follow-up proposals with **zero** provider requests.

Phase 5 adds three thin, off-by-default modules around this path — never inside
it:

| Module | Role | Gating |
|---|---|---|
| `bim_engine/v2_qualification.py` | the A/B harness (V1 baseline + V2 + metrics) | `V2_QUALIFICATION_ENABLED = False`; imported by nothing |
| `bim_engine/v2_lifecycle.py` | the durable-lifecycle **interface boundary** (no queue/scheduler) | `V2_LIFECYCLE_ENABLED = False`; imported by nothing |
| `bim_engine/v2_provider_boundary.py` | provider dispatch-**intent** provenance (no live call) | `V2_PROVIDER_DISPATCH_ENABLED = False`; imported by nothing |

**V2 remains gated and is not the default engine** (`V2_ORCHESTRATOR_ENABLED`,
`V2_SPECIALIST_PLANNING_ENABLED`, `V2_QUALIFICATION_ENABLED`,
`V2_LIFECYCLE_ENABLED`, `V2_PROVIDER_DISPATCH_ENABLED` are all `False`).

---

## C. V1 versus V2 comparative results

**VERIFIED.** A reproducible A/B harness (`tools/phase5_v2_ab.py`, artifact
[snapshots/phase5/v2-ab-qualification.json](snapshots/phase5/v2-ab-qualification.json))
runs **both** engines on **identical** source drawings through the identical
production extract → index path. The V1 side is the real shipped
`VisualController._run_engineering_skills` (null, network-free provider) — not a
re-implementation that could be tuned toward V2.

Eight synthetic engineering fixtures cover: contradictory dimensions, equivalent
dimensions/units, complex and absent references, plans/sections/details, dense
annotation regions, repeated identifiers across drawings, revision changes,
incomplete evidence, incorrect model observations, genuinely necessary follow-ups
and large populations of unnecessary follow-up requests, plus cross-discipline
relationships (discipline-coded identifiers).

| case | recall V1 | recall V2 | FP V1 | FP V2 | routing | open-Q correct | f/u necessity correct | verdict |
|---|---|---|---|---|---|---|---|---|
| clean_plans | 1.0 | 1.0 | 0 | 0 | ✓ | ✓ | ✓ | improve (coverage ledger) |
| unreadable_page | 1.0 | 1.0 | 0 | 0 | ✓ | ✓ | ✓ | improve (coverage/uncertainty) |
| absent_reference | 1.0 | 1.0 | 0 | 0 | ✓ | ✓ | ✓ | improve (coverage/uncertainty) |
| repeated_identifiers | 1.0 | 1.0 | 0 | 0 | ✓ | ✓ | ✓ | improve (coverage/uncertainty) |
| model_amplification | 1.0 | 1.0 | 0 | 0 | ✓ | ✓ | ✓ | improve (coverage/uncertainty) |
| dense_annotations | 1.0 | 1.0 | 0 | 0 | ✓ | ✓ | ✓ | improve (coverage/uncertainty) |
| projection_truncation | 1.0 | 1.0 | 0 | 0 | ✓ | ✓ | ✓ | improve (coverage/uncertainty) |
| many_unreadable | 1.0 | 1.0 | 0 | 0 | ✓ | ✓ | ✓ | improve (coverage/uncertainty) |
| unresolved_relationship (documented divergence) | 1.0 | 0.0 | 0 | 0 | ✓ | ✓ | ✓ | **diverge (see below)** |

**Measured outcome (honest):**

- **Improves.** On every fixture V2 adds a machine-checkable **coverage ledger**
  and a structured **uncertainty/open-question channel** that V1 does not have.
  V2 classifies each candidate's evidence (`verified`/`extracted`/`interpreted`);
  V1 records no evidence class. V2's follow-up planning authorizes exactly the
  genuinely necessary reads and records the rest as duplicates/non-necessary.
- **Matches.** On **recall** and **false positives** V1 and V2 are identical on
  all eight *resolved-relationship* fixtures. This is expected — V2 reuses V1's
  deterministic dimension rules — and is reported as parity, **not** as a V2
  gain. **No engineering-quality recall improvement is claimed from these
  deterministic fixtures.**
- **Diverges (documented, coded, reproducible).** On `unresolved_relationship`
  V1 materialises a `GRID A-B` 7200/7500 conflict across an **unconfirmed**
  relationship edge (basis `inferred`), while V2 requires a *resolved*
  relationship (evidence on both endpoints) and therefore raises a
  `relationship_unresolved` open question instead (recall V1 1.0, V2 0.0). This
  is a deliberate, stricter V2 design choice, **not a silent drop**: the
  uncertainty is preserved and coverage stays partial. It is measured, recorded
  in the artifact (`divergence_cases == ["unresolved_relationship"]`) and guarded
  by a test, so the no-regression claim is explicitly **scoped to resolved
  relationships** (`recall_parity_excluding_documented_divergences: true`).
- **Regresses (unexplained).** **None**: `regression_cases: []`.

Runtime/overhead: both engines are sub-second and offline; `provider_requests`
is `0` for both. Timing is recorded as telemetry but excluded from the
deterministic artifact.

---

## D. Engineering recall and evidence-quality results

**VERIFIED.** On `clean_plans` both engines surface exactly the planted
`GRID A-B` 7200/7500 conflict and nothing else; the equivalent `GRID B-C` 5400 and
the equal detail sheet produce no false positive. On `repeated_identifiers` the
same element label on an unrelated sheet (9999) is never compared — zero false
positives in both engines. `v2_evidence_validity == 1.0` on every case: every V2
candidate is source-bound (two real drawing identifiers and two non-empty
readings) and rests on `extracted`/`verified` evidence.

**PROVEN (defect-free negative result).** The A/B harness deliberately measures
the *absence* of superiority: on these deterministic fixtures V2 does not out-
recall V1. The V2 value demonstrated here is in **accounting and safety**
(coverage, uncertainty, evidence class, follow-up necessity), not in recall.

---

## E. Follow-up policy V3 and amplification regression evidence

**VERIFIED.** The DEMO21 mechanism is reproduced adversarially and synthetically
(`tests/test_v2_phase5_followup_amplification.py`):

- **Model-flag amplification.** 80 model-flagged (quarantined) observations
  yield ≥80 visible `low_trust_observation` questions and **zero** necessary
  inspections; coverage stays partial. 40 model flags likewise authorize no
  duplicate region dispatch. The planner distinguishes already-answered,
  new-evidence, deterministically-answerable, human-review and equivalent
  requests through the V3 necessity predicate.
- **Independent specialists cannot double-authorize.** Two questions of
  *different* origins about the same region yield exactly **one** authorizable
  inspection; the second is recorded as a `duplicate_of` the authoritative member
  (`plan_follow_ups_v3` region identity = `page_uid + subject_key`). The provider
  boundary (`plan_provider_dispatch`) emits at most one dispatch intent per
  region.
- **Non-progressing expansion is detected and suspended.** Accelerating growth
  (1 → 4 → 10 new inspections, resolving nothing) and sustained steady-amplitude
  growth (3 → 3 → 3 new inspections, resolving nothing) both trip
  `planning_circuit_breaker`; genuine per-round progress (questions resolved or
  new evidence) does not. On suspension, every unresolved question is preserved
  and coverage remains partial — the review is never declared complete.
- **No hard per-drawing limit.** Six genuinely unreadable pages produce **six**
  necessary inspections (not capped), with coverage partial and the breaker
  untripped. A prior-round region is never re-authorized.

---

## F. Concurrency and lifecycle results

**VERIFIED** (see §B). The Phase-4 concurrency guarantees are unchanged and
re-exercised through the qualification path: 1/2/4 workers produce byte-identical
content, worker failure is isolated (dependents `blocked`), cancellation is
cooperative.

**IMPLEMENTED / VERIFIED — lifecycle interface boundary** (`v2_lifecycle.py`).
No durable V2 runtime is added (no queue, no second scheduler). The boundary:

- **Pause/resume** = re-derivation from the authoritative canonical evidence,
  wrapped in a versioned `V2Checkpoint`. Resume **fails closed** on a changed
  source evidence snapshot (`source evidence changed`), an incompatible
  lifecycle version, or a changed plan digest. A successful resume is
  **byte-idempotent** (identical content fingerprint).
- **Stop** = cooperative cancellation (`status == "cancelled"`, no candidates, no
  scope reported complete).
- **Partial failure** = a failed specialist is isolated, dependents are
  `blocked`, no candidate is fabricated, and the checkpoint records the
  unsatisfied requirement; coverage never reports complete.
- **Progress reporting** is available from the checkpoint without persistence.
- **No writes and no provider request** at the boundary (verified with a SQLite
  authorizer; `provider_requests == 0`).

**LIMITATION.** *Durable* V2 execution across a process restart is **not**
implemented — this is the tested interface boundary, exactly as Phase 4
deferred. Crash recovery of *ingestion* remains the existing controller's job.
The V2 runtime writes nothing, so "resume" is re-derivation.

---

## G. Deferred efficiency/resilience integration status

**Audited (PROVEN).** The original Stage-1 items are implemented for the V1
vision path and covered by existing tests:

| Stage-1 item | Status |
|---|---|
| Native-evidence reuse before interpretation | Implemented for V2: `orchestrate` re-extracts **0** pages and derives the shared comparison **once** (`tests/test_v2_phase5_provider.py::test_v2_reuses_native_evidence_without_re_extraction_or_perception`). |
| Avoid repeated whole-page perception | V2 makes no perception call (`perception_calls == 0`); V1 offline likewise. |
| Reuse compatible comparison observations | V2 shares one `build_shared_analysis` across all specialists (verified count == 1). |
| Structured-output completeness / truncation / malformed handling | Implemented in the V1 path (`salvage_truncated_objects`, `_recover_fragmented_object`) with existing tests; **not exercisable by V2** until live dispatch is enabled. |
| Appropriate per-task output sizing | Implemented (`vision.resolve_max_output_tokens`); the provider boundary records the exact budget a future V2 call would use. |
| Provider/prompt/reasoning provenance | Implemented for V1 (`_config_snapshot`); Phase 5 adds the V2 dispatch-intent provenance (`ProviderDispatchPlan`: provider, model, prompt/schema version, thinking, reasoning_effort, max_output_tokens, request fingerprint). |

**Gated change made:** `v2_provider_boundary.plan_provider_dispatch` records one
versioned dispatch intent per justified region and **dispatches nothing**
(`V2_PROVIDER_DISPATCH_ENABLED = False`; `dispatch_allowed` requires the flag
*and* operator authorization; `provider_requests == 0`, `live == False`). No
useful model output is removed and no token ceiling is introduced.

---

## H. Independent adversarial review and corrections

**PROVEN.** An independent adversarial reviewer was run against the on-disk
revision with fresh context, asked to falsify the Phase 5 claims (V1 baseline
fidelity, metric correctness, no-regression, amplification, provider boundary,
lifecycle fail-closed, off-by-default isolation, artifact determinism, no
production data). Findings and their corrections are recorded here and in
`CHANGELOG.md`. See §H.1.

### H.1 Confirmed defects and corrections

The reviewer read the on-disk revision, wrote throwaway probes and produced
executable counterexamples. Three confirmed defects; all fixed with regressions.

1. **Recall metric could be gamed (C1).** `GroundTruthDiscrepancy.matches` only
   required a non-empty *intersection* of the finding's refs with the planted
   pair, so a wrong-pair finding (e.g. the same drawing twice, or one ref plus an
   unrelated drawing) counted as recall and was not counted as a false positive.
   **Fixed:** the finding must now span **exactly** the two planted drawings
   (`want == have`). Regression:
   `test_v2_phase5_ab.py::test_recall_metric_requires_the_exact_drawing_pair`.
2. **Unscoped no-regression claim (C2).** V1 compares across **every** page→page
   edge (`_connected_page_pairs` ignores resolution); V2 compares only across
   **resolved** relationships and raises a `relationship_unresolved` question
   otherwise. On an unconfirmed (`inferred`) edge V1 finds a conflict V2 does not,
   so the general "V2 never regresses" claim was false. **Fixed by honesty and
   coverage:** a `unresolved_relationship` fixture is added, measured and recorded
   as a documented divergence; the artifact distinguishes
   `regression_cases` (empty) from `divergence_cases`
   (`["unresolved_relationship"]`) and reports
   `recall_parity_excluding_documented_divergences`. Regression:
   `test_v2_phase5_ab.py::test_documented_divergence_on_unresolved_relationship`.
   The design choice (require a resolved relationship) is retained as the safer
   behaviour.
3. **Lifecycle resume could skip its reproducibility check (C3).** After
   `stop()`, `resume` returned a cancelled (non-reproducible) execution without
   raising, contradicting the documented idempotence guarantee. **Fixed:** resume
   re-derives with a fresh cancellation event and always enforces byte
   reproducibility. Regression:
   `test_v2_phase5_lifecycle.py::test_resume_after_stop_still_verifies_reproducibility`.

Two further items were addressed defensively:

- **Region identity is now normalized** (`orchestrator._region_key` strips and
  case-folds the page/subject before hashing), matching its docstring, so a
  future necessary question carrying a `subject_key` cannot defeat region/provider
  de-duplication through case/format variance. (Unreachable today; hardened.)
- **Provider-boundary wording corrected**: the module *makes no network call* but
  transitively imports `vision` (which imports `urllib`/`socket` at module load);
  the docstring now states this precisely.

Other review items were **not reproduced** (the V1 baseline is faithful;
`extract_native_dimensions` outputs and connected pairs match; the amplification,
provider-gate, lifecycle fail-closed, off-by-default isolation, artifact
determinism and no-production-data claims all held). One residual item is
accepted as a documented limitation (§K, S3).

---

## I. Full regression results

**VERIFIED.** Full engine suite after all Phase 5 additions:

- `python -m pytest tests -q` → **1057 passed, 6 skipped** (Phase 4 baseline:
  `1018 passed, 6 skipped`; +39 Phase 5 tests). The 6 skips remain the
  environment-gated pre-existing skips.
- All 39 new Phase 5 tests (A/B 10, amplification 8, lifecycle 10, provider 6,
  documentation guards 5) pass.
- **Not run:** desktop `npm run typecheck`/`test:layout` and Rust `cargo test`.
  Phase 5 changes no front-end or Rust surface (engine-only, additive), so these
  were intentionally not run.

---

## J. Remaining provider/runtime integration requirements

**NOT VERIFIED (by design).** No live provider call was made; no client drawing
content was transmitted; the paused DEMO21 project was not run.

- **Live synthetic qualification experiment (specified, not executed).** On a
  *disposable* synthetic collection, with explicit content-bound operator
  authorization and a verified content fingerprint: (1) run the V1 pipeline to
  its current depth; (2) run V2 with an identical budget, using the existing
  authorized provider (`bim_engine.vision.build_provider`) through
  `plan_provider_dispatch`'s recorded configuration, dispatching at most one call
  per necessary region; (3) measure ground-truth recall, false positives,
  evidence validity (semantic corroboration), repeated perception/cost, and
  follow-up necessity against the labels planted in the fixture. This separates
  *simulated* provider behaviour (proved here) from *measured live* behaviour
  (not proved).
- **Durable V2 execution** across restart; **coverage/uncertainty ledger
  persistence**; **live follow-up V3 execution**; **vector-geometry/annotation
  extraction**; the **broader specialist catalogue (S1–S5)** — all remain
  deferred.

---

## K. Limitations and risks

- **Unresolved-relationship divergence (measured).** V2 requires a *resolved*
  relationship before comparing across drawings; V1 compares across unresolved
  edges too. This is intentional (V2 is stricter and keeps the uncertainty open),
  recorded as `divergence_cases` in the artifact, and scopes the no-regression
  claim to resolved relationships. Whether V1's unresolved-edge comparison is
  itself desirable remains a policy question.
- **Candidate gating asymmetry (SUSPECTED, not reproduced).** V1 suppresses a
  conflict whose source observation fails its evidence-materialisation bar; V2's
  dimension specialist emits the raw conflict and surfaces a non-admitting
  assessment as an `unadmitted_candidate` contradiction. On real evidence with a
  conflict whose source lacks coordinates this could be a V2 false positive V1
  would suppress. Not reproducible with native-coordinate fixtures; documented
  rather than claimed fixed.
- **Cross-page identity leakage** was not separately re-audited in Phase 5; V2
  synthesis keys candidates on the full subject (source page + element + property
  + direction + target page) and this is covered by existing Phase-4 regressions.
- **Provider-level repetition/cost** is not measurable offline; the A/B measures
  the deterministic path only.
- **V2 recall superiority is unproven**; on the deterministic fixtures it is
  parity. Any recall gain must come from a live-provider experiment (§J).
- **Durable runtime** and **live follow-up execution** are unimplemented (§F, §J).
- The V1 baseline in the harness is the *engineering-skills* stage, not the full
  image-interpretation pipeline; a provider-level A/B is deferred. The `routing`
  metric compares two reconstructions from the router over the same evidence (it
  agrees on every fixture), not the shipped stage's in-run provenance.
- The untracked source backlog has no git baseline (Phase 2 F11 limitation).

---

## L. Verdict

See the final line of the delivery. Acceptance requires: no regression on
established engineering ground-truth cases; valid source-bound evidence and
human-reviewable candidates; correct unresolved-question reporting; meaningful
specialist coordination; no unjustified repeated provider work; no uncontrolled
follow-up amplification; correct lifecycle behaviour at the boundaries actually
implemented; V2 gated and off by default; production data untouched.

**PHASE 5 ACCEPTED.**
