# Phase 3 report — Evidence-driven specialist planning, routing & deterministic execution

Roadmap: `ARCHITECTURE_V2.md` §M (approved Phase 3, off by default).
Status: **PHASE 3 ACCEPTED** (see §K). Not a release; nothing is enabled by
default and no application version was built or installed.

Honesty legend: **PROVEN** = observed from code/runtime/tests; **IMPLEMENTED** =
production code added; **VERIFIED** = a specific runtime path was exercised here;
**NOT VERIFIED** = needs another environment/provider/reviewer; **LIMITATION** =
known boundary intentionally left in place.

---

## A. Phase 2 closure confirmation (independent)

Gate 0 re-verified the Phase 2 adversarial findings F1–F4 **independently of the
Phase 2 test suite**, with fresh executable counterexamples
(`gate0_probe.py`, deleted after use; results reproduced below):

| id | Claim | Independent probe | Result |
|---|---|---|---|
| F1 | Every verifier rejects a model producer; a model claim never promotes | Replaced the producer of a real dimension/marker/reference envelope with `PRODUCER_MODEL` and re-verified | `dimension=unsupported`, `marker=unsupported`, `reference=unsupported`; `semantic_promotion_allowed(...) is False` |
| F2 | Marker kind is re-read from the persisted `markers` row, not the claim string | Tampered a verified section marker's claim to `detail` | `refuted` — `"re-derived marker kind 'section' disagrees with the claimed kind 'detail'"` |
| F3 | Reference presence is location-bound | Moved a resolved reference's bound bbox to an empty region (text still elsewhere on the page) | `refuted` — `"the reference text is present on the page but not at the bound location"` |
| F4 | An injected verification is trusted only when bound to the exact claim | Supplied a `verified=True` verification with a mismatched `claim_digest` | The forgery is discarded and the real recomputation governs the outcome |

`GATE0_F1_F4_ALL_CLOSED: True`. The fixes close the underlying exploit (the guard
runs in every verifier, the binding is re-derived from persisted rows / bound
geometry, and the promotion gate re-checks the claim digest), not merely the
Phase 2 test cases. The other reported findings remain closed by inspection:
F5 (coordinate-guarded box handling), F6 (`violations` vs `gaps`), F7
(`is_fully_extracted` requires not-truncated), F8 (coordinate-less region rows
skipped), F9 (`SemanticProof` removed; 0 occurrences), F10 (isolation assertions),
F11 (documented limitation).

**Source-control provenance of the untracked V2 files.** The checkout contains a
single commit, `4f6fd7a "Phase 5I baseline: recoverable source snapshot"`. The
entire `bim_review_engine/bim_engine` V2 set — `drawing_model.py`,
`evidence_envelope.py`, `orchestration.py`, `native_evidence.py`,
`semantic_corroboration.py`, `skills.py`, `skill_dimension.py`,
`skill_evidence.py`, `skill_router.py`, `cross_drawing.py` — and the V2 tests are
**untracked** working-tree files (`git ls-files --error-unmatch` fails;
`git status --porcelain` reports them as `??`): they were never committed, so no
git baseline exists to diff `drawing_model.py` against. This is the Phase 2 F11
limitation, restated. Nothing unrelated was modified; no commit was made.

**Provider avoidance vs. unmeasured efficiency.** The Phase 3 tests use no
provider at all (the planner imports no vision/provider module; a test asserts the
production modules do not import the Phase 3 module). This demonstrates that the
deterministic path *makes no model request*, not that production recall, runtime
or cost improved. **No live-recall, speed or cost improvement is claimed.**

## B. Roadmap alignment

`ARCHITECTURE_V2.md` §M sequences Phase 1 (canonical evidence foundation) → Phase 2
(native evidence integration + semantic corroboration) → the deferred Stage 1
(efficiency/resilience). The Phase 2 report's §J lists the next dependencies:
"the orchestrator/worker runtime …; the coverage/uncertainty ledger wiring; … the
specialist catalogue"; and explicitly "Phase 2 provides the shared evidence
foundation and the semantic verification they depend on". The operator's Phase 3
instruction ("move beyond evidence infrastructure and demonstrate meaningful
engineering analysis"; "evidence-driven specialist planning") is the smallest
next step that *uses* the foundation without enabling the deferred runtime.

**PROVEN — no material sequencing conflict.** Phase 3 does not touch the deferred
Stage 1 (evidence reuse / output efficiency / resilience), introduces no
scheduler, no queue, no new worker pool, no provider gate and no schema change.
It is additive and off by default. The §M roadmap is **not** silently changed:
this report records Phase 3 as an approved implementation phase; Stage 1 remains
deferred and unchanged.

## C. Implemented specialist planning and routing

**IMPLEMENTED** `bim_engine/specialist_planning.py`
(`SPECIALIST_PLANNER_VERSION = "1.0.0"`, `V2_SPECIALIST_PLANNING_ENABLED = False`):

- `build_skill_contexts(collection, *, graph)` — projects the canonical
  `CollectionModel` (never re-extracting a page) into `SkillContext`s.
- `derive_requirements(run_id, routing, *, evidence_kinds)` — one
  `AnalysisRequirement` per **selected** routing decision, carrying the canonical
  evidence kinds the specialist needs. A skill the router did not select yields
  **no** requirement (a specialist never runs merely because a drawing exists).
- `derive_evidence_gap_requirements(db, run_id, collection)` — an explicit
  evidence-gap requirement (prerequisite `visual_observation`) for a page whose
  native extraction is insufficient, so the page can never be reported as covered.
- `dependency_graph` / `independent_requirements` / `_plan_order` — deterministic
  execution ordering; independent page-scope readings have no edges while
  `evidence_finding_validation` depends on the dimension specialist's output.
- `propose_follow_up(db, collection, question)` → `FollowUpProposal` with the §I.1
  ledger fields and a `decide_follow_up` necessity verdict. **No** model-powered
  follow-up pipeline is activated.
- `plan_specialist_work(...)` → `SpecialistPlan` (requirements, routing,
  availability, dependencies, shared evidence, coverage, questions, follow-up,
  and the assembled `OrchestrationPlan`).
- `run_deterministic_specialists(...)` → `SpecialistExecution` (structured
  results, candidates, contradictions, unresolved questions).
- `assemble_decision_record(plan, execution)` → the reproducible record.

**Narrow, additive contract extensions** in `bim_engine/orchestration.py`:
`AnalysisRequirement.evidence_scopes()` + `resolve_requirements` (a
relationship-scope requirement is satisfied only when its evidence is present on
**both** endpoints); `AnalysisRequirement.required_evidence_levels` (an optional
allow-list so a prerequisite cannot be satisfied by unusable evidence);
`resolve_requirements` now admits a candidate only when `materialize_allowed(e)`
(an `unsupported_claim`, or a `verified_fact` without its replayable proof, is not
evidence); and `SpecialistResult.observations`/`detail` for structured results.

Rule reuse (no duplicated engineering logic): `compare_dimension_pairs`,
`assess_evidence`, `build_dimension_candidate`, `SkillRouter`, `default_registry`,
`resolve_requirements`, `build_coverage`, `assemble_plan`,
`extraction_completeness`. The only new value adapter maps canonical
`DimensionEvidence` to the comparison value type; the comparison rule itself is
untouched.

## D. Real synthetic PDF end-to-end demonstration

**VERIFIED** by `tests/test_v2_specialist_planning.py` (16 tests) driving real
PDFs (`tests._pdf_fixture`) through the production `ProcessingController` →
`IndexingController` → canonical model path, then through Phase 3:

```
synthetic PDF → extract/index → CollectionModel (+ envelopes)
  → build_skill_contexts → SkillRouter.route → derive_requirements
  → resolve_requirements (prerequisites) → dependency order
  → run_deterministic_specialists (reuse production rules)
  → candidates / contradictions / unresolved questions
  → SpecialistPlan + SpecialistExecution → decision record
```

On the two-related-sheet fixture (page A `7200`/`5400` with a callout to an
absent drawing; page B `7500`/`5400`; an explicit relationship edge) the planner
derives five requirements (two page-scope readings, one relationship-scope
comparison, two page-scope validations; plus an evidence-gap requirement for a
blank third sheet in the mixed fixture), routes exactly the two shipped Skills,
and executes them to produce **one `conflicting_dimension` candidate** (7200 vs
7500) and its contradiction, while the equal `5400/5400` pair stays an equal
pair.

## E. Engineering correctness and coverage results

| Case (real synthetic PDF) | Expected | Result |
|---|---|---|
| Contradictory dimensions (7200 vs 7500) | one candidate + contradiction, severity `inquiry` | VERIFIED |
| Equivalent measurement in a different unit (7200 vs `7.2 m`) | equal, not a conflict | VERIFIED |
| Correct cross-drawing reference (target present) | no unresolved question; scope can report complete | VERIFIED |
| Incorrect cross-drawing reference (target absent) | open question, coverage partial, follow-up not necessary | VERIFIED |
| Wrong-element / model claim binding | never a `verified_fact`; deterministic read verified | VERIFIED |
| Ambiguous combined label (`7200,5400 mm`) | preserved as a non-comparable reading, no false conflict | VERIFIED |
| Incomplete extraction (blank page) | no skill routed; explicit evidence-gap requirement; coverage not complete; a further read genuinely required | VERIFIED |
| Missing prerequisite evidence | requirement `insufficient` with the missing kind named | VERIFIED (forced-empty index) |
| Permanent dependency failure | dependent specialist released `blocked`, never runs on empty input | VERIFIED (forced-empty index) |
| Model-flagged follow-up (DEMO21) | never re-authorized | VERIFIED |
| Coverage while unresolved | never `complete` with an open question/unsatisfied requirement | VERIFIED |

Guarantees held by construction and test: a model assertion cannot become a
verified fact (producer + structural + semantic gates); native evidence does not
imply semantic correctness (`native_dimension` is *re-derived*, not trusted);
unresolved questions remain visible; coverage is never marked complete while
required analysis remains unresolved; human review remains the only path to a
conclusion.

## F. Shared-evidence reuse evidence

**PROVEN.** Two eligible specialists (page-scope `dimension_consistency` and
`evidence_finding_validation`) consume the **same** canonical
`EVK_NATIVE_DIMENSION` envelope identity: `shared_evidence_use` reports
`reuse_count >= 1` with `avoids_duplicate_perception=True`. The relationship-scope
requirement additionally consumes both endpoints' dimension evidence from the same
index. A test monkeypatches `skill_dimension.extract_native_dimensions` to count
calls and asserts **zero** calls during planning and execution (the canonical
model is built once and reused). No provider is touched.

**Independence vs. dependency (evaluated).** The per-page dimension readings are
genuinely independent (no dependency edges; the plan exposes
`independent_requirement_ids`). The validation specialist is dependency-ordered
because it consumes the dimension specialist's candidate output. **Deferred
(NOT VERIFIED):** actual *concurrent* execution. The contracts are
concurrency-ready (independent keys + explicit dependency edges), but no worker
pool or second scheduler was introduced, per the instruction.

## G. Follow-up necessity contracts

**IMPLEMENTED** `FollowUpProposal`: for every unresolved question it records the
engineering question, existing supporting evidence, conflicting evidence (where a
deterministic re-derivation contradicts a low-trust read), the exact missing
information, why a further read could resolve it, whether equivalent evidence
already exists, and the effect on coverage — with the deterministic
`decide_follow_up` verdict.

**DEMO21 negative regression (VERIFIED).** A model observation flagged
`requires_further_inspection` becomes a `model_requested_followup` question whose
proposal is **not** necessary (`already_investigated=True`) — a model request is
not a licence for a paid crop. A question already answered by native evidence
(`native_answer_available`) is likewise not necessary. A genuinely unresolved
absent-target reference stays visible with a **not-necessary** decision (a crop
cannot add the missing drawing). An unreadable page yields a **necessary**
proposal (native gap + marginal gain) that is *recorded, never executed*. No
per-drawing limit or monetary budget determines coverage; `budget_exceeded`
defaults to `False` and is not used to reduce coverage.

## H. Independent adversarial review

An independent adversarial review of the new Phase 3 layer was performed (a
separate agent, no code writes, executable probes) against the off-by-default
slice. It found one release-blocking defect and several correctness/honesty
defects; all confirmed substantial defects were fixed with regression tests.

| id | Severity | Defect (confirmed by counterexample) | Fix (with regression) |
|---|---|---|---|
| F1 | **critical** | `_matching_native_dimension` read `ObservationEvidence.direction`, a field that is not projected, so a low-trust model observation bound (by element/property) to a native dimension raised `AttributeError` and made the whole plan unusable on the model-fallback path | Match only the projected element/property binding (no `obs.direction`); `test_low_trust_observation_does_not_crash_and_is_not_reauthorized` |
| F2 | major | A model-produced low-trust reading with an element identifier was not recognised as equivalent to its own envelope, so it became a *necessary* follow-up proposal — the DEMO21 amplification class | `_related_envelope_refs` matches a visual observation by its claim identity, and a low-trust question is explicitly already-investigated; same regression test |
| F3 | major | The evidence-gap prerequisite was satisfied by an `unsupported_claim` model envelope (`resolve_requirements` matched on kind alone) | `AnalysisRequirement.required_evidence_levels` allow-list (additive); the gap requires a *usable* level; `test_evidence_gap_is_not_satisfied_by_unsupported_model_evidence` |
| F4 | minor (latent) | The router's candidate pairs (`candidate_pairs()`) and the comparison's allowed pairs (`resolved_page_pairs()`) could diverge, so a routed-but-unresolved pair was reported covered without any comparison | A relationship requirement whose pair has no resolved edge is dropped and surfaced as a `relationship_unresolved` open question; `test_routed_but_unresolved_pair_is_surfaced_not_reported_covered` |
| F5 | minor | A page whose dimension tokens were all ambiguous/combined (no comparable reading) reported coverage `complete` with no visible question | `dimensions_not_comparable` open question; `test_ambiguous_combined_label_is_preserved_but_not_compared` now asserts partial coverage |
| F6 | nit | The built candidate duplicated the target identifier | `build_dimension_candidate` called without re-passing the target; assertion added |
| F7 | minor (latent) | A selected skill with no declared canonical evidence kinds was trivially "satisfied" by zero evidence | `derive_requirements` fails closed to no work for an unmapped skill; `test_selected_skill_without_declared_evidence_kinds_does_not_run` |

F8 (nit: the validation specialist hardcodes `native_text_corroborated=True` for
deterministic-native conflicts) is kept as a documented, defensible assertion; the
unused `prior_candidates` field was removed. F9 (gap detection ignores unread
image content; upstream extraction policy) is recorded as a limitation. The
review could **not** falsify the relationship both-endpoint prerequisite, the
absence of fabricated observations/candidates, the no-model-verified path, the
dependency ordering/no deadlock, determinism (`PYTHONHASHSEED` 0/1/42/random),
read-only/off-by-default isolation (a SQLite authorizer recorded zero writes), or
the Phase 1/2 regressions.

A second, focused adversarial review of the fixes was performed (separate agent,
executable probes, no code writes). It **re-confirmed F1–F7 closed** (no
counterexample against the original exploits survived) and found one new defect
and two low items, which were then fixed:

| id | Severity | Defect | Fix |
|---|---|---|---|
| N1 | medium (new) | `_matching_native_dimension` removed the F1 crash but bound a low-trust observation to an *arbitrary* native dimension sharing the element/property pair (a grid span is commonly dimensioned more than once), producing a false conflict / false "native answer" and a missed disagreement | The binding is now value-aware (`_native_reading`): the observed magnitude selects the exact native match; if none matches and more than one candidate exists the binding is refused (never guessed). Regression `test_native_reading_binding_is_value_aware_not_arbitrary` |
| N2 | low (latent) | The new evidence-level allow-list checked only the level, not proof/materialization, so a proof-less `verified_fact` could satisfy a requirement | `resolve_requirements` now admits a candidate only when `materialize_allowed(e)` (an unsupported claim or a `verified_fact` without its replayable proof is not evidence) |
| N3 | low (test fidelity) | The F4 regression used a graph stub, not a real/PDF-derived divergence | Added `test_real_graph_relationship_sets_are_consistent` asserting `resolved_page_pairs() ⊆ candidate_pairs()` on a real run; the F4 stub test remains as the defensive contract test for the latent case |

The second review could not re-confirm any of F1–F7 as open and found no new
crash, false `satisfied`, or false `complete`.

A third, `/review`-style pass (per-track sub-agents) found two warning-level
logic defects in the follow-up/native-answer helpers plus four lower-impact
items. Both warnings were reproduced with failing regression tests **before** the
fixes were applied (the tests fail against the pre-fix logic), then closed:

| id | Severity | Defect | Fix (with regression) |
|---|---|---|---|
| W1 | warning | `_native_reading` bound an observation to an arbitrary or quarantined native dimension (a combined token is stored with the `0.0` placeholder and `comparable=False`), producing a false conflict or a false "native answer" | The candidate set now requires `claim["comparable"] is True`; `test_quarantined_native_dimension_is_not_a_comparison_candidate` |
| W2 | warning | The `native_evidence_incomplete` question was emitted for every gap requirement even when satisfied, leaving a false open question, permanent partial coverage and a `necessary=True` follow-up despite a usable visual read already existing | The gap question is emitted only while the requirement is unsatisfied; the gap is closed only by a conclusive read (`verified_fact`/`ai_supported_candidate`, not a weak/unsupported observation); a gapped page with a prior inspection gets `already_investigated=True` (`necessary=False`); `test_satisfied_evidence_gap_leaves_no_false_open_question`, `test_weak_visual_evidence_does_not_close_the_gap_but_suppresses_a_re_read` |
| S3 | suggestion | Passing `known_envelopes=index` made the reuse/staleness guard a self-comparison that could never fire | The planner no longer passes the live index as its own "known" set; generation fail-closed remains in `resolve_requirements` for callers that supply a real prior set (`test_stale_evidence_generation_fails_closed`) |
| S4 | suggestion | `_coverage` rescanned the whole collections per page | Inputs are indexed once by page/requirement; `test_optimized_coverage_matches_direct_computation` proves the indexed result equals `build_coverage` applied directly |
| S5 | suggestion | Per-question `extraction_completeness` SELECT | Completeness is computed once per page and reused |
| S6 | suggestion | `assemble_plan` recomputed prerequisites/shared evidence/coverage already computed by the planner | `assemble_plan` gained optional precomputed `availability`/`shared_evidence`/`collection_coverage` (defaults unchanged); the planner passes them |

A focused adversarial re-review of these fixes confirmed W1/W2/S3–S6 closed and
raised four residual items (R1–R4), which were fixed:

| id | Severity | Defect | Fix (with regression) |
|---|---|---|---|
| R1 | warning | `_native_reading` compared raw magnitudes, so native `7200 mm` and an observation `7.2 m` were reported as a false conflict | Both magnitudes are normalised through the shared `normalize_dimension_quantity` rule and compared within one unit family; a cross-family/unknown-unit pair is refused; `test_equal_measurements_in_different_units_are_not_a_false_conflict` |
| R2 | warning (new) | The S6 precomputed `collection_coverage` made `orchestration`'s "never complete while unresolved" invariant caller-trusted | The `collection_coverage` parameter was removed; collection coverage is always derived from the resolved availability; `test_assemble_plan_derives_coverage_from_availability` (and a signature assertion) |
| R3 | low (latent) | Two relationship-scope requirements on the same pair produced duplicate coverage rows with the same scope key | Relationship coverage aggregates by page pair; `test_relationship_coverage_aggregates_by_pair` |
| R4 | low | A gap proposal reported `equivalent_evidence_exists=True` when its only prior observation was unusable | Only a *usable* observation counts as equivalent evidence, while an existing (even unusable) inspection still sets `already_investigated` and suppresses a redundant re-read; the weak-evidence regression asserts `equivalent_evidence_exists is False` and `existing_evidence == ()` |

A final focused review confirmed the R1–R4 fixes and found three further issues
(N1/N2/N4), which were fixed and locked by direct (non-fixture) unit tests:

| id | Severity | Defect | Fix (with regression) |
|---|---|---|---|
| N1 | medium | `_normalized_reading_key` caught only `TypeError`/`ValueError`, but the shared rule raises `KeyError` for `family="length"` with an unlisted unit (e.g. `ft`), crashing planning | The refusal now catches `KeyError` too; `test_native_reading_refuses_non_finite_and_unknown_units`, `test_unknown_length_unit_observation_does_not_crash_planning` |
| N2 | low | A non-finite magnitude (`NaN`/`Inf`) was treated as a genuine same-unit disagreement → false conflict | Non-finite magnitudes are refused before comparison; same unit test |
| N4 | low | A relationship coverage row keyed on the *directed* pair could duplicate for reversed endpoints via a non-normalised caller | The pair key is order-normalised (the router already sorts, so the production key is unchanged); `test_relationship_coverage_aggregates_by_pair` now includes a reversed endpoint |

`N3` (a `normalized_value` supplied as a double-encoded JSON string does not parse)
is a harmless, non-reachable storage nuance; the dict/JSON-text path that the
store actually produces is parsed and tested. The final review found no further
defect and re-confirmed determinism, read-only/off-by-default and the full suite.

## I. Full regression results

- Engine suite: `cd bim_review_engine; python -m pytest tests -q` →
  **967 passed, 6 skipped** (Phase 2 baseline: 934 passed, 6 skipped; +33 new
  Phase 3 tests, including the adversarial/code-review regressions).
  One run of the suite saw `test_phase7_benchmark` (a wall-clock concurrency
  speedup assertion, `>= 1.3`) fail at `1.21` under load; it passes in isolation
  and on the clean re-run and is unrelated to Phase 3 (no shared code path).
- Phase 3 tests: `tests/test_v2_specialist_planning.py`.
- Frozen-artifact guard (`test_phase5i_frozen_artifacts`) and documentation tests
  (`test_phase9_documentation`, `test_phase10_documentation`) pass unchanged.
- No desktop/Rust/TypeScript file or installed artifact was changed; those suites
  are not required for this engine-only, off-by-default change and were **NOT
  re-run** here.

## J. Explicit deferred functionality and risks

Deferred (unchanged from the roadmap): the orchestrator **runtime**/scheduler
wiring; actual concurrent specialist execution (only contracts exposed);
persistent coverage/uncertainty ledger; deterministic synthesis;
vector-geometry/annotation extraction; `drawing_identity`/`relationship_edge`
envelopes in the projection; the live follow-up policy v3 execution; the broader
specialist catalogue; and provider calls. Risks: the planner still rebuilds
`collection.envelope_list()` per page/question (`_page_envelopes`) — a memoised
index would be needed at collection scale (coverage/completeness and per-question
DB reads are now computed once); the planner deliberately resolves prerequisites
against the current run's evidence and supplies no prior accepted generation, so
generation-staleness fail-closed is the responsibility of callers of
`resolve_requirements` that do have one; the evidence-gap requirement's
`skill_id is None` is a planner-level construct, not a shipped Skill; and
follow-up "marginal gain" is a conservative deterministic heuristic, not a
measured yield. Documented limitations: `_native_reading` refuses a
cross-family/unknown-unit comparison (conservative — the unit-aware comparison
layer handles cross-unit agreement); a page-level readability gap is closed by a
single conclusive visual read on the page (coarse by design); and a relationship
coverage row is counted against its source page (the existing coverage contract,
now aggregated per pair).

## K. Final verdict

**PHASE 3 ACCEPTED.**

The approved Phase 3 vertical slice is implemented, off by default, and
demonstrates meaningful, correctly-routed engineering work on real synthetic
drawings. Three rounds of independent adversarial review found one
release-blocking defect, several correctness/honesty defects and four
performance/consistency items; every confirmed defect was fixed with a
regression test, the warnings were reproduced before their fixes, and the
reviews re-confirmed the fixes closed. The full engine suite is green
(967 passed, 6 skipped) and production isolation is verified. No measured live
recall, runtime or cost gain is claimed. This is **not** a release and **not**
an independent certification of the implementer's work; human review remains the
authority for engineering conclusions, and the deferred items in §J remain
deferred. Phase 4 was **not** started, no production V2 analysis was activated,
and no installer was built.
