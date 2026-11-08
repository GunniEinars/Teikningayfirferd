# ADAPTIVE ENGINE-1 — IMPLEMENTATION

Date: 2026-11-08
Status: implemented in source; unreleased; not independently reviewed.
No installer, MAIN upgrade, USB change, tag, push or distribution.

## 1. Principle

Adaptive Engine-1 is an **orchestration and evidence-recovery layer over the
existing canonical pipeline**. It is not a second analysis engine.

* It does not create a second parser, comparator, evidence store or scheduler.
* It does not introduce a schema migration.
* It does not weaken any existing evidence-authority gate.
* It does not call a model, provider, network, OCR model or VLM.
* It does not change `INDEX_RULE_VERSION` (2.9.10) or schema v18.
* It runs on the existing persisted evidence and writes only append-only
  `run_events` records plus ordinary deterministic findings from R-I1.

The design choice is deliberate: the engine already had most of the *methods*
(native extraction, OCR, title-block recovery, view-local scale, termination
association, printed references, cross-view/cross-revision/duplicate-submission
comparison). The missing piece was a plan that selected and coordinated them and
told the reviewer what was attempted, skipped and unsupported.

## 2. New production modules

### 2.1 `bim_engine/adaptive_analysis.py`

Version: `ADAPTIVE_ANALYSIS_VERSION = "1.0.0"`.
Event kind: `adaptive_analysis_plan` (append-only `run_events`; no schema change).

Contents:

* `CHECK_REGISTRY` — the explicit supported-check registry. It lists only checks
  that exist in the current engine, with:
  * check id, title, scope;
  * `implemented` (true/false);
  * real owner (module/function);
  * required evidence;
  * supported conditions;
  * alternative evidence routes;
  * whether it is discipline-specific.
* `PageEvidenceProfile` — the per-page evidence facts:
  extraction status, native text/span/char counts, image blocks, native primitive
  count, rotation, drawing identity/authority/agreement, discipline/type/category,
  view count and explicit view scales, annotation counts (total/supported/
  associated), reference/marker/relationship counts, title-block field count,
  OCR status, the selected strategy and the per-check decisions.
* Strategies: `native_geometry`, `native_text_documentary`,
  `mixed_native_and_raster`, `raster_ocr`, `unreadable`, `unsupported_input`.
* Decisions: `selected`, `eligible`, `not_applicable`,
  `deferred_missing_evidence`, `unsupported`.
* Escalation routes and statuses:
  `local_ocr_recovery`, `adaptive_titleblock_inspection`,
  `view_local_scale_investigation`, `termination_geometric_association`,
  `printed_reference_resolution`, `discipline_specific_checks`;
  `applied`, `available`, `disabled`, `unavailable`, `failed`,
  `not_applicable`, `not_implemented`.
* `build_adaptive_plan(db, run_id, ...)` — read-only classification and
  selection. It makes no PDF, model or OCR call.
* `record_adaptive_plan(...)` — appends the plan and later the outcome.
* `latest_adaptive_plan(...)` — reads the latest persisted plan/outcome.
* `outcome_summary(...)` — reads the real per-page R-I1 evaluations.
* `contract_projection(...)` — a bounded read-only projection for Results/PDF.
* `plan_limitations_for_contract(...)` — concise truthful limitation lines.

The planner is **deterministic** for a fixed database. It does not infer a
discipline, a scale or a subject that the engine did not already persist.

### 2.2 `bim_engine/duplicate_dimension.py`

Version: `DUPLICATE_DIMENSION_VERSION = "1.0.0"`.
Rule: `R-I1` — "The same measured extent must not carry two different printed
values."

Evidence required:

* a supported linear dimension with a real dimension line and both terminations;
* a closed native footprint association (`status=associated`);
* an explicit local/page scale;
* an established millimetre unit;
* at least two distinct annotations on the same measured extent.

The measured extent is established **without the printed value**:

* same page;
* same grounded view;
* same explicit scale;
* the boundaries must coincide with opposite edges of one closed native
  footprint;
* the measured axis is derived from the footprint geometry, not from the
  displayed orientation. This is required for rotated sheets, where the stored
  frame and the displayed orientation differ.

Fail-closed rules:

* no closed footprint → not selected;
* no explicit scale → not selected;
* non-mm or unresolved unit → not selected;
* the same along-axis coordinate far across the sheet is **not** the same
  extent: a non-scale-consistent reading is only attached to the anchored
  footprint when its dimension line lies within 60 pt of the footprint's
  perpendicular span;
* an annotation that matches more than one competing footprint anchor is not
  attached;
* one distinct value → `corroborated` (a completed check, no finding);
* more than one distinct value → one advisory inquiry, never a confirmed defect.

The finding is persisted through the existing `Rule`/`FindingsStore` lifecycle,
with the stable group identity and the existing review workflow. It is not a new
finding store and not a new review backend.

## 3. Wiring into the normal analysis

### 3.1 Detection

`DetectionController.detect` now:

1. builds the adaptive plan before executing the rules;
2. appends a `planned` event;
3. passes the plan to `RuleContext.adaptive_plan`;
4. executes the existing rules (now 10, including R-I1);
5. computes the real per-check outcome;
6. appends an `outcome_recorded` event with the outcome and rule-execution summary;
7. attaches the plan/outcome to `DetectionOutcome.adaptive_analysis`;
8. adds the plan's truthful limitation lines to `analysis_coverage.limitations`.

A planning failure is fail-closed: detection continues, the absence is reported
as a limitation and an engine error is recorded. A planning failure is never
presented as a completed adaptive review.

R-I1 uses the planner's selected pages, but it re-reads the evidence itself. If
the planner under-selects a qualifying page, the rule re-adds it from persisted
evidence and records `plan_under_selection`. A plan can never suppress a
qualifying check.

### 3.2 Contract and reporting

* `review_contract.build_review_contract` exposes a top-level
  `adaptive_analysis` projection and adds the same bounded projection under
  `analysis_coverage.adaptive_analysis`.
* A run that predates the layer has `available=false` and an explicit note; that
  absence is not a positive "all checks ran" claim.
* The adaptive limitation lines are added to `analysis_coverage.limitations`.
* The Results coverage card already renders those limitations.
* The detailed PDF already renders `analysis_coverage.limitations`.
* The management PDF now also renders a concise `Takmarkanir greiningar` line
  from the same source, so both report kinds disclose the same adaptive facts.
* The bridge forwards `adaptive_analysis` on the detection step.
* The desktop i18n map gains an Icelandic label for the new category.

### 3.3 Persistence and resume

* The plan is append-only `run_events` (`adaptive_analysis_plan`).
* `planned` and `outcome_recorded` records are separate; the latest is authoritative.
* A crash between them leaves a truthful `planned` record, not a false
  completion.
* No schema, migration, resume key, run identity or project isolation change is
  made.
* R-I1 is read-only over `dimension_annotations`; its only write is the ordinary
  finding/evaluation path.
* Re-running detection appends a new plan/outcome; it does not rewrite history.

## 4. Version changes

| Constant | Before | After | Reason |
|---|---|---|---|
| `RULE_SET_VERSION` | 3.2.0 | **3.3.0** | Additive R-I1 check; existing rule identities unchanged |
| `CONTRACT_VERSION` | 1.37.0 | **1.38.0** | Additive adaptive-plan projection |
| `COVERAGE_VERSION` | 1.8.0 | **1.9.0** | Adaptive limitation disclosure in coverage |
| `REPORT_VERSION` | 1.5.11 | **1.5.12** | Both report kinds disclose adaptive limitations |
| `ADAPTIVE_ANALYSIS_VERSION` | — | **1.0.0** | New plan contract |
| `DUPLICATE_DIMENSION_VERSION` | — | **1.0.0** | New R-I1 check |

Unchanged: schema v18, `INDEX_RULE_VERSION` 2.9.10, native comparator versions,
provider/VLM versions, OCR model versions, scheduler/orchestrator versions.

## 5. What the planner selects in the current implementation

For each page:

* **Documentary checks** — R-A1 only when two identity sources exist; R-E1/R-H1
  when any identity exists; R-B1/R-D1/R-E2/R-F1 when references/markers exist.
* **Unsupported checks** — R-C1 and R-G1 are always recorded as `unsupported`
  with their real reason; they are never silently dropped.
* **R-I1** — selected only when the page has a supported closed-footprint
  dimension with an explicit scale and a millimetre unit.
* **Run-level comparison passes** — marked `eligible` only when the page can
  contribute evidence; the passes keep all their own admission gates.
* **Escalations** — OCR recovery, adaptive title-block inspection, view-local
  scale investigation, termination association, printed-reference resolution and
  discipline-specific check status, with an honest applied/available/disabled/
  unavailable/failed/not_implemented state.

The registry deliberately does **not** list architecture, plumbing or electrical
code checks, because they are not implemented. It also does not list raster line
detection, because it does not exist.

## 6. Tests

New tests:

* `tests/test_duplicate_dimension.py` — production-PDF equal/conflicting/far/
  no-footprint cases, rule registration, JSON payload, canonical detection
  persistence, and the adaptive plan selection.
* `tests/test_adaptive_analysis.py` — evidence classification, planned/outcome-recorded
  persistence, contract exposure, legacy-run absence, bounded limitations and
  both PDF report kinds.

Updated expectations:

* `tests/test_core_q7_comparison_relationship_truth.py` — contract 1.38.0.
* `tests/test_core_reports_1_consistency.py` — report 1.5.12.
* `tests/test_stage4b_p1_provenance.py` — contract 1.38.0.

Phase 5H/5I registry: `constants.py` (RULE_SET_VERSION) was re-baselined through
the logged mechanism; the frozen Phase 5F/5G artifacts and the 11/16 result are
unchanged.

## 7. Explicit non-goals in this slice

* No new parser, comparator, evidence store or scheduler.
* No schema/migration.
* No raster line/termination detector.
* No new discipline-specific engineering check.
* No architecture/plumbing/electrical rule set.
* No provider, cloud, VLM or model integration.
* No installed application, installer, release, tag, push, MAIN/USB change.
* No claim that the 44-sheet/116-sheet evaluation is blind.
