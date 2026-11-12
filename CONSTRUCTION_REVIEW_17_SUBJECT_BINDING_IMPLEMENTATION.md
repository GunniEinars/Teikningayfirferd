# CONSTRUCTION REVIEW-17 — SUBJECT BINDING IMPLEMENTATION

Date: 2026-11-09
Status: implemented in source, uncommitted, unreleased, not independently reviewed

## 1. New capability — `feature_span` measurement subject

File: `bim_review_engine/bim_engine/measurement_subject.py`
(`FEATURE_SPAN_SUBJECT_VERSION` 1.0.0, `MEASUREMENT_SUBJECT_VERSION` 1.1.0).

For one supported native linear dimension with no closed-footprint association:

1. Use the annotation's stored coordinate orientation, dimension line and two
   measured boundary coordinates. **The printed value is not read.**
2. At each boundary, collect native strokes perpendicular to the dimension line
   within `FEATURE_COORD_TOLERANCE_PT = 1.0`, excluding every dimension
   apparatus path on the page (all annotations' termination `segment.path`).
3. Merge collinear strokes across `FEATURE_MERGE_GAP_PT = 6.0`.
4. Qualify a run when `length ≥ FEATURE_MIN_LENGTH_PT = 20.0` and its distance to
   the dimension line is `≤ FEATURE_MAX_REACH_PT = 60.0` (a run spanning the line
   has distance 0).
5. Admit only when **exactly one** qualifying run exists at each boundary. Zero
   runs → `no_feature`; more than one → `competing`. Neither is promoted.

Admitted payload:

- `subject_class = feature_span`
- `property = feature_to_feature_spacing`
- `identity_scope = page_feature_pair`
- `identity_key = hash(page, view, coordinate orientation, boundaries, feature A
  extent, feature B extent, scale denominator)` — **no printed value**
- `value_independent = true`, `value_used_for_identity = false`
- `comparison.admitted = false`, `comparison_authority = not_established`
- `cross_page_identity = not_established`

Withheld payload preserves the exact refusal reason and the candidate runs. All
candidates (admitted or withheld) are persisted in
`dimension_annotations.evidence_json.geometric_subject.measurement_subject`.

## 2. Stage model integration

File: `dimension_subject_binding.py` (`SUBJECT_BINDING_VERSION` /
`EVIDENCE_STAGE_VERSION` 1.5.0).

- `SUBJECT_CATEGORY_FEATURE_SPAN`, `PROPERTY_FEATURE_SPACING`,
  `IDENTITY_SCOPE_PAGE_FEATURE_PAIR`, `MEASUREMENT_SUBJECT_CATEGORIES`.
- `_measurement_semantic_subject` now accepts the feature class as well as the
  grid class; unknown classes remain documentary evidence.
- Stage E is reached only when stage D is qualified. A feature subject that is not
  stage-D-qualified is withheld (`REASON_FEATURE_STAGE_D`), never admitted.
- If an existing value-independent element subject owns the annotation, the
  feature candidate is preserved as `competing_measurement_subjects`, not promoted.
- Cross-view/cross-page correspondence is explicitly withheld
  (`withheld_feature_span_cross_page_identity_not_established`), because a shared
  coordinate or equal printed value is not the same feature.

## 3. Indexing integration

File: `indexing.py`. After annotation persistence, per page:

- build **one** `SpatialIndex` and share it between the feature-span pass and the
  grid-axis pass (removes the previous duplicate index construction);
- compute feature candidates from the settled annotations and the already-decoded
  geometry;
- merge grid candidates over feature candidates for the same annotation (a named
  grid-axis pair is stronger);
- attach through the existing `attach_measurement_subjects`, re-store, and count
  admitted/withheld by class;
- a classifier failure is recorded (`measurement_subject_error`) and never fails
  indexing or fabricates a subject.

## 4. Annotation persistence

File: `dimension_annotations.py` (`DIMENSION_ANNOTATION_VERSION` 2.18.0).
`attach_measurement_subjects` now projects any known measurement-subject category
to `property_name` / `identity_scope` at stage E, not only the grid category.
`comparison_eligible` and annotation `status` are unchanged; the feature subject
never makes a row comparison-eligible.

## 5. Imperial arithmetic integration

Files: `dimension_chain.py`, `duplicate_dimension.py`
(`RULE_SET_VERSION` 3.11.0).

`_MM_UNIT_STATUSES` now includes `explicit_imperial_value_notation`. CR16
normalises explicit imperial feet-and-inches to an exact millimetre value and sets
`printed_unit = "mm"`, so the existing arithmetic is unit-agnostic once
normalised. The raw printed text is retained on every reading. No threshold,
tolerance, chain structure or finding severity was changed.

## 6. Coverage, contract, report, assistant, Results

- `analysis_coverage.py` (`COVERAGE_VERSION` 1.19.0): class-aware feature/grid
  subject coverage text; `qualified_observations`, `qualified_distinct_identities`,
  `withheld_by_reason`, `comparison_admitted_subjects` are unchanged in shape.
- `review_contract.py` (`CONTRACT_VERSION` 1.51.0) projects
  `analysis_coverage.measurement_subject_coverage` unchanged in shape (additive
  class count).
- `report_pdf.py` (`REPORT_VERSION` 1.5.25) and `review_assistant.py`
  (`ASSISTANT_VERSION` 1.3.13) read the same coverage.
- Results (`desktop/src/views/nidurstodur.ts`, `desktop/src/i18n.ts`) shows a
  "Eiginleikaviðföng stigs E (án samanburðar)" row and a shared distinct-identity
  row. The `MeasurementSubjectCoverage` TypeScript type already carried
  `subject_class_counts`, so no type change was required.

## 7. What this slice does **not** do

- It does not claim a wall, opening, door, pipe or any building-element class.
- It does not write a `visual_comparison` or `visual_finding` from a feature span.
- It does not establish cross-page/cross-view feature correspondence.
- It does not change the comparator, the candidate-line selection, the schema, the
  provider/OCR/VLM paths, the scheduler, the bridge or installer.
