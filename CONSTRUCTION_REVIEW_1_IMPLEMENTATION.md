# CONSTRUCTION REVIEW-1 — Implementation

## 1. Scope

This slice connects two existing layers:

1. **ADAPTIVE ENGINE-2A** persisted page-scoped `grid_axis_span` measurement
   subjects in `dimension_annotations.evidence_json`.
2. **CORE-Q12** read-only cross-page grid-system correspondence
   (`grid_correspondence.py`).

Inside a **confirmed** CORE-Q12 correspondence it matches the same value-independent
canonical axis pair on both pages and feeds the two printed readings through the
existing comparator and store. No comparator, schema, planner, provider or OCR path
was added.

## 2. New module — `bim_review_engine/bim_engine/grid_subject_comparison.py`

`GRID_SUBJECT_COMPARISON_VERSION = "1.0.0"`.

Public API:

```python
find_grid_subject_correspondences(db, run_id, *, projection=None) -> GridSubjectResult
grid_subject_engineering_gap(record) -> str | None
```

Data:

* `GridSubjectCorrespondence` — `pair`, `identifier`, `axis_pair`, `direction`,
  `observations` (two `DimensionObservation`s), `proof`.
* `GridSubjectResult` — `status`, `confirmations`, `systems_confirmed`,
  `page_pairs_confirmed`, `pairs_considered/admitted/refused`,
  `distinct_axis_pairs`, `refusal_counts`, `refusal_examples`, `digest_inputs()`,
  `to_report()`.

Behaviour:

* Reads admitted `grid_axis_span` subjects from the existing evidence column.
* Collapses duplicate chain-level readings with the same value.
* Refuses two different readings for one axis pair on one page.
* Requires the canonical axis pair to be inside the confirmed shared interval and
  the subject direction to match the system orientation.
* Requires millimetres, a native value and a recorded scale agreement.
* Restricts candidate page pairs to `load_page_relationship_evidence` keys, so a
  pair the confirmation rule would reject is never evaluated.
* The printed value is never used to select an axis pair.

Observation fields:

* `basis = "native_grid_axis_span"`;
* `property_name = "grid_span_length"`;
* `element_identifier = "GRID:H:A10-A11"` (page-independent by design);
* `unit = "mm"`, `family = "length"`, direction `H`/`V`;
* `evidence_geometry` carries the grid system id, axis pair, printed value,
  measured line span, scale and source page;
* `matching_basis = "grid_axis_span_correspondence"`.

## 3. Integration — `native_dimension_comparison.py`

`NATIVE_DIMENSION_COMPARISON_VERSION` **1.15.0 → 1.16.0**.

### 3.1 Pass

`_run_grid_correspondence_pass(db, run_id, result, contexts, store, vrid)` mirrors
the existing duplicate-submission pass:

* `compare_dimension_pairs(correspondence.observations, connected_pairs={pair})`;
* `_comparison_record(..., grid_correspondence=proof, pair_selection="grid_system_correspondence")`;
* `_persist_record`;
* an equality creates no finding; a different value or incompatible pair would
  use the existing advisory finding lifecycle.

The pass is called after the duplicate-submission pass and its counts are merged
into the run totals.

### 3.2 Provenance

`_comparison_record` gained an additive `grid_correspondence` block:

* `pipeline = "v1_grid_correspondence"`;
* `scope = "cross_page_grid_system"`;
* `classification = "grid_axis_span_agreement"`;
* `correspondence_basis = "confirmed_cross_page_grid_system+value_independent_axis_pair"`;
* `advisory_authority = "advisory_type_level_grid_correspondence"`;
* `evidence_class = "native_geometry_grid_correspondence"`;
* durable key inputs include the adapter version, CORE-Q12 version, system id,
  orientation, axis pair and both scale denominators;
* the payload records both sides’ exact comparator value/unit/coordinates and the
  proven grid values, with `attribution_consistent`, `value_independent_identity`,
  `printed_value_used_for_identity=false`,
  `same_physical_grid_line_claimed=false`, `physical_instance_identity=false`.

### 3.3 Report

Additive fields (defaults preserve legacy decoding):

`grid_correspondence_status`, `_version`, `_reason`, `_systems_confirmed`,
`_page_pairs_confirmed`, `_pairs_considered`, `_pairs_admitted`, `_pairs_refused`,
`_distinct_axis_pairs`, `_equal_comparisons`, `_different_comparisons`,
`_incompatible_comparisons`, `_findings_inserted`, `_findings_refreshed`,
`_refusal_counts`, `_refusal_examples`, `_limited`.

`grid_correspondence_engineering_gap()` is added and included in
`engineering_complete` / `engineering_gap_reason` / `to_dict()`.

Statuses: `completed`, `not_applicable`, `not_evaluated`, `failed`.

## 4. Review contract — `review_contract.py`

`CONTRACT_VERSION` **1.39.0 → 1.40.0**.

* `coverage["native_dimension_comparison"]` exposes the grid block, its engineering
  gap and `grid_correspondence_limited`.
* `engineering_complete` and `rules_complete` require no grid gap and no refused
  grid candidate.
* `has_comparison` / “no comparable subjects” now include admitted grid pairs.
* the comparison projection includes `grid_correspondence` for the detail modal.

## 5. Coverage and detection

* `analysis_coverage.py` — `COVERAGE_VERSION` **1.10.0 → 1.10.1**; the grid-subject
  limitation now says a grid subject is compared only inside a confirmed
  cross-page correspondence (the previous global “not comparisons” wording is no
  longer true).
* `detection.py` — `_grid_correspondence_coverage_limitations` adds truthful text
  for a failed pass, refused candidates and admitted type-level agreements.
* No `INDEX_RULE_VERSION` change: the pass consumes already-persisted AE-2A
  subjects and does not change indexing.

## 6. Reports — `report_pdf.py`

`REPORT_VERSION` **1.5.13 → 1.5.14**.

* Detailed comparison detail adds a `Hnitnetssamsvörun` row with axis pair,
  orientation, printed values, measured line spans and the explicit type-level /
  non-instance / non-sign-off wording.
* Detailed coverage adds `Hnitnetssamsvörun — staðfest kerfi`,
  `— ásapör borin saman` and `— pör hafnuð`.
* The management narrative names the admitted grid spans and confirmed systems
  when present.

## 7. Results — `desktop/`

* `types.ts` — additive `NativeComparisonCoverage` grid fields.
* `nidurstodur.ts` — the comparison “why” disclosure shows confirmed systems,
  admitted grid pairs, equal grid pairs, refused pairs and the reason.
* `i18n.ts` — Icelandic labels.

No new dashboard, view or navigation mechanism was added.

## 8. Assistant — `review_assistant.py`

`ASSISTANT_VERSION` **1.3.1 → 1.3.2**.

* The native facts include the grid status, confirmed systems, admitted/refused
  pairs and limited flag.
* The overview and “why not more comparisons?” answers now say how many grid
  subjects were compared inside confirmed correspondences and that the rest remain
  uncompared because cross-page grid identity is not established.
* No model, provider, network or OCR path.

## 9. Tests

New `bim_review_engine/tests/test_construction_review_1_grid_correspondence.py`:

* positive confirmed correspondence with two value-independent axis pairs;
* value-blind selection (different values are still admitted for the comparator);
* refusal of two different readings on one page;
* collapsing duplicate chain readings;
* non-confirmed correspondence admits nothing;
* axis pair outside the shared interval is not admitted;
* non-mm / non-native / missing-scale refusals;
* no-subject neutrality;
* truthful engineering-gap mapping;
* opt-in real-database integration (`BIM_CR1_REAL_DB`) through the production
  `run_native_dimension_comparison` path.

Version assertions updated in the neighbouring tests:
`test_core_q5`, `test_core_q6`, `test_core_q7`, `test_stage4b_p1`,
`test_core_reports_1`, `test_wp6_review_assistant`.

## 10. Version matrix

| Contract | Before | After |
|---|---|---|
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.15.0 | **1.16.0** |
| `GRID_SUBJECT_COMPARISON_VERSION` | — | **1.0.0** |
| `CONTRACT_VERSION` | 1.39.0 | **1.40.0** |
| `COVERAGE_VERSION` | 1.10.0 | **1.10.1** |
| `REPORT_VERSION` | 1.5.13 | **1.5.14** |
| `ASSISTANT_VERSION` | 1.3.1 | **1.3.2** |
| `INDEX_RULE_VERSION` | 2.9.11 | 2.9.11 (unchanged) |
| Schema | v18 | v18 (unchanged) |

## 11. Deliberately unchanged

* Comparator arithmetic and tolerance.
* `skill_dimension.compare_dimension_pairs`.
* A–G admission stages D/E/F/G.
* V2 planner/orchestrator and provider policy.
* OCR policy and models.
* Scheduler, resume and concurrency.
* Schema, migrations and installed data.
* Existing comparisons, findings and human review.
