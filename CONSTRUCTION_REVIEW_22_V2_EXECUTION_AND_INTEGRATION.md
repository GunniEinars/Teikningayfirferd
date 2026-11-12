# CONSTRUCTION REVIEW-22 — V2 EXECUTION AND INTEGRATION

Date: 2026-11-10

## 1. Execution truth (Phase A)

The production path is:

```
folder → Tauri project registry → job flags/analysis mode → bridge
       → extract → index → detect → V2 plan → router → orchestrator
       → V2 comparison persistence → review contract → Results/PDF/assistant
```

The states are now explicitly distinguished:

| State | Observable evidence | CR22 treatment |
|---|---|---|
| V2 not requested | No `analysis_mode_selected` record; UI/contract mode is `v1` | The Results row now says **“V2 ekki keyrð (þessi greining er V1-greining)”**, not `Á ekki við` |
| V2 requested but unauthorized | `bim_bridge.py` refuses `--analysis-mode v2_engineering` before opening/migrating the database (`v2_dev_refused`) | No mode record, no `v2_*` row, no task. The job fails honestly; this is not reported as “not applicable” |
| V2 requested, authorized, not yet planned | `analysis_mode_selected` exists; no `v2_orchestration_runs` execution row yet | Contract reports a recorded V2 mode with no execution; truthful pending state |
| V2 planner executed | `v2_requirements`/plan digest and `v2_questions` exist | Reported as planned requirements, never as completed checks |
| V2 tasks admitted | `v2_requirement_results` with scope/evidence availability | Reported separately from planned |
| V2 tasks executed/completed | `v2_orchestration_runs` status and per-requirement results | `execution_status`, task states, open questions |
| V2 tasks refused/insufficient | Requirement result status and evidence-gap question | Explicit refusal, not “checked, no issue” |
| Genuinely not applicable | No supported requirement/evidence for the method | Only when the planner and evidence prove it; a missing V2 record is never called this |

The legacy contract already stored the recorded mode and the durable task ledger.
CR22 did not add a second status store. Two bounded corrections were made in the
existing owners:

1. `desktop/src/views/nidurstodur.ts` now distinguishes a V1 run from a V2
   “not applicable” verdict.
2. `review_contract.py` now exposes the V2 pass's own comparison accounting under
   `analysis_mode.v2.comparisons`, so the V2 card can show the V2 record count
   instead of presenting the combined current-comparison list as V2 work.

## 2. Why the planner had zero relationship requirements (Phase B)

The CR21 planner result was:

- 44 drawings, 3,357 dimensions, 123 comparable dimensions;
- 131 resolved page pairs;
- 88 page-scope requirements, **0 relationship-scope requirements**;
- 44 `dimension_consistency` and 44 `evidence_finding_validation` skills;
- six contexts with comparison subjects;
- no qualified shared subject across the resolved V2 pair set.

That was not a V2 “not applicable” decision. Two concrete integration gaps caused
it:

### Gap 1 — the V2 drawing model omitted the admitted general-annotation subjects

`bim_engine/drawing_model.py::_dimensions` projected only
`skill_dimension.extract_native_dimensions`. The V1 comparison instead consumes
`skill_dimension.general_annotation_dimensions` (the supported printed dimension
annotations with a real line, two terminations, agreeing declared scale and a
conservative printed-mark association). Those subjects (`TYPELEVEL:U1`,
`TYPELEVEL:U2`, `TYPELEVEL:HEB160` on the reference run) never reached the V2
collection, routing contexts or executor.

### Gap 2 — the V2 router omitted the shared-section sibling relation

The V1 comparison admits a type-level pair when two plan quadrants call out the
same section/detail sheet. The relation is computed by
`native_dimension_comparison._shared_section_context_pairs`. The V2 graph had no
direct edge for those sibling quadrants, so `SkillRouter` never considered them.

### What was *not* the cause

- The `native_tagged_dimension_chain` corroboration policy. It correctly refuses
  to treat a tagged chain as an independently native-corroborated V2 finding.
  CR22 did not weaken it.
- The comparator. `compare_dimension_pairs` already pairs admitted observations
  across allowed page pairs.
- The comparison store. `record_comparison_once` and the review contract already
  dedupe equal V2 claims against the V1 canonical row.

## 3. Implementation (Phase D)

### 3.1 Canonical drawing model

`bim_engine/drawing_model.py` (`DRAWING_MODEL_VERSION` **1.4.0**) now:

- projects every admitted `DIM_BASIS_NATIVE_GENERAL_ANNOTATION` observation from
  `general_annotation_dimensions` into the canonical `DimensionEvidence` list;
- collapses repeat readings of one page/subject/value/unit/unit-basis to one
  reading, matching the V1 admitted-observation identity;
- preserves the existing native extractor population unchanged (3,375 dimensions
  on the reference run, 18 of them general-annotation readings);
- does not re-extract a PDF, call a provider or write anything.

The projection is additive. It does not alter the general-annotation association
rules, scale checks, termination checks, view detection or the comparator.

### 3.2 Shared-section relation, one owner

`native_dimension_comparison.shared_section_context_pairs(db, run_id, graph=…)`
is a public, read-only wrapper around the existing private relation. The V1
comparison and the V2 planner now consume exactly the same relation; no second
correspondence authority was created.

`specialist_planning.shared_section_annotation_pair_subjects()`:

- collects the admitted general-annotation subjects per page from the canonical
  collection;
- admits a shared-section sibling pair only when **both** pages carry the same
  value-independent `(element, property, direction)` subject;
- applies the established V1 bound: for each subject, one deterministic anchor
  page is compared with each other page;
- returns each pair together with the exact subject slots it may compare.
  The printed value is never used to select a subject or a pair.

`specialist_planning.comparison_connected_pairs()` is the single pair-set helper:
resolved graph pairs plus the subject-bounded sibling pairs.

### 3.3 Router

`skill_router.SkillRouter.route(..., additional_pair_subjects=…)` admits the
bounded sibling pairs. The subject allow-list is mandatory for those pairs: the
pair relation alone can never widen a comparison to every note the two pages
happen to share. Existing stored-relationship pairs keep their established
authority and their shared-subject router gate.

### 3.4 Planner and executor

- `plan_specialist_work(..., additional_pair_subjects=…)` passes the mapping to
  the router and includes the sibling pairs in the actionable pair set.
- `run_deterministic_specialists(..., connected_pairs=…)`,
  `execute_specialists(...)` and `run_from_plan(..., connected_pairs=…)` use the
  same pair set. The V2 runtime computes it once per pass and passes it to both
  planning and execution, so no all-pairs matching is introduced.
- The executor still derives nothing new: it runs the existing
  `compare_dimension_pairs` and the existing candidate/finding materialization.

### 3.5 Comparison truth

`v2_comparison.py` (`V2_COMPARISON_VERSION` **1.2.0**) persists
`scope=type_level` for a general printed-mark comparison, matching the V1 record
for the same value-specific claim. The comparison key, evidence-dependency
snapshot, currentness and dedupe rules are unchanged.

## 4. Reference-run result

Disposable copy of the preserved 44-sheet structural run. V1 baseline: 18
current comparisons (13 type-level + 5 grid-system), 10 distinct claims.

V2 pass after the integration:

| Quantity | Value |
|---|---|
| Planned requirements | 92 |
| Relationship-scope requirements | **4** (was 0) |
| Pairs compared | 4 |
| V2 comparison rows inserted | 13 |
| Equal / different | 13 / 0 |
| Refused / unexamined | 0 / 0 |
| Finding candidates | 0 |
| Subject/direction counts | `TYPELEVEL:U1` H/V (6), `TYPELEVEL:U2` H/V (6), `TYPELEVEL:HEB160` H (1) |
| V2 execution status | `completed` |
| V2 engineering complete | `false` — 89 unresolved mandatory questions remain |
| Provider requests | 0 |
| V2 rows still current after contract projection | 13 as duplicate provenance, not 13 new claims |
| Canonical current comparisons after V2 | **18** |
| Distinct current claims | **10** |

The V2 rows are attached to the 13 V1 type-level canonical rows as
`duplicate_comparisons` provenance. They are not counted a second time. This was
verified twice:

- first V2 pass: `inserted=13`, `deduplicated=0`;
- repeat pass on the same durable run: `inserted=0`, `deduplicated=13`,
  `reused_results=92`;
- contract after both passes: 18 current / 10 claims;
- persisted rows: 36 historical V1 rows (two V1 passes) + 13 V2 rows, projected
  to 18 current comparisons.

## 5. Does V2 do a genuinely different verification?

For the deterministic `dimension_consistency` skill, V2 uses the **same**
`compare_dimension_pairs` comparator as V1. On an equal-value pair it therefore
repeats the V1 claim; the useful difference is that the claim is independently
planned, evidence-validated, executed and recorded through the durable V2
lifecycle, and the V2 row is retained as provenance. V2 does not invent a second
engineering opinion.

V2 can add a genuinely different outcome when:

- its evidence validation admits a pair that V1's bounded/anchor projection did
  not reach (not observed on the reference run: both reach the same 4 sibling
  pairs);
- the value differs: V2 reaches the checker as an advisory candidate rather than
  a discarded plan (proven with the controlled synthetic case);
- the page-scope `evidence_finding_validation` skill assesses candidate evidence
  that V1 does not materialize as a finding.

On the reference run the honest description is: **13 V2 equal type-level
verifications, deduplicated into the existing V1 claims; 0 new claims and 0 new
findings.** This is a correct integration and execution result, not evidence of a
new engineering discovery.

## 6. Controlled evidence (Phase C)

The new regression file
`bim_review_engine/tests/test_construction_review_22_v2_integration.py` covers:

| Control | Result |
|---|---|
| Same qualified subject, equal value | V2 relationship requirement + 1 equal type-level record |
| Same qualified subject, changed value (2000 → 2100) | 1 `different_comparable` record; one advisory V2 candidate; no defect |
| Different mark, equal value | 0 relationship requirements, 0 comparison records |
| Same value, no relationship and no shared-section relation | 0 relationship requirements (no value-derived pair) |
| Shared-section relation with the same subject | admitted pair with exactly the shared subject; 1 equal record |
| Shared-section relation with different marks | not admitted (`{}`) |
| Persisted V2 equal row beside a V1 row | canonical count stays 1; V2 row is provenance; V2 accounting is exposed separately |

The changed-value case is a **controlled synthetic discrepancy**, not a real
construction defect. No real different-value cross-section pair exists in the
available evidence.

## 7. Performance

The V2 pass originally spent most of its time in
`plan_follow_ups_v3`: every open question rebuilt the entire collection's
envelope list (89 questions × 3,916 envelopes). `plan_follow_ups_v3` now builds
the per-page envelope projection once and passes it to
`propose_follow_up`. The projection and decision output are unchanged
(`test_planning_envelope_cache.py` proves cached/uncached equality).

Measured on the same 44-sheet disposable database:

| Measurement | Before | After |
|---|---|---|
| `run_from_plan` under cProfile | 43.1 s | **1.03 s** |
| V2 `orchestrate` timing | 17.13 s | **0.58–0.79 s** |
| V2 pass (first, including plan/mirror) | 19.6 s | **3.46–4.52 s** |
| V2 pass (repeat) | — | **4.9 s**, 92 results reused, 0 comparisons inserted |

The planner still recomputes the canonical collection and the sibling relation
once per pass; that is the necessary evidence projection, not repeated PDF
extraction. No provider, OCR or render work was added.

## 8. What was not changed

- `native_tagged_dimension_chain` corroboration (unchanged).
- `compare_dimension_pairs` and the comparator thresholds (unchanged).
- `visual_store.record_comparison_once` and the review contract dedupe logic
  (unchanged; verified).
- The V2 provider boundary, authorization and live-consent gates (unchanged).
- Schema v18, `INDEX_RULE_VERSION` 2.9.18 and `RULE_SET_VERSION` 3.11.0
  (unchanged; no re-index is required for the model projection).
- The V1 visual stage, OCR, VLM, scheduler and installer (unchanged).
