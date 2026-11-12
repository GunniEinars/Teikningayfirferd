# CONSTRUCTION REVIEW-15 — Implementation and Testing

Date: 2026-11-09

## 1. Production changes (all source, uncommitted, unreleased)

| file | change |
|------|--------|
| `bim_engine/scale_convention.py` | **new** shared parser `SCALE_CONVENTION_VERSION 1.0.0`: metric `1:N` and imperial `N/D" = F'-0"` → one unitless denominator; `is_scale_notation`, `scale_denominator_in_text`, `strip_scale_notation`. Dependency-free. |
| `bim_engine/drawing_views.py` | `_scale_tokens` uses the parser; scale-label exclusion and identity fallback use it; removed the dead metric-only token regex. `VIEW_DETECTION_VERSION 1.4.0 -> 1.5.0`. |
| `bim_engine/dimension_annotations.py` | `_read_scales`, `_title_has_scale`, standalone-mark scale rejection use the parser; removed the dead `_TITLE_SCALE_RE`. `DIMENSION_ANNOTATION_VERSION 2.15.0 -> 2.16.0`. |
| `bim_engine/tagged_dimensions.py` | chain scale read uses `scale_denominator_in_text`; removed dead metric regex. |
| `bim_engine/cross_view_comparison.py` | `_scale_denominator` uses the shared parser; removed dead metric regex. |
| `bim_engine/duplicate_submission.py` | `_scale_denominator` uses the shared parser. |
| `bim_engine/printed_callouts.py` | heading cleanup uses `strip_scale_notation`. |
| `bim_engine/constants.py` | `INDEX_RULE_VERSION 2.9.12 -> 2.9.13` (re-queue pages for rebuild). |

No schema migration. No comparator, provider, OCR/VLM, scheduler, bridge/installer
or installed-data change. No second parser, evidence store or pipeline.

## 2. Version changes

- `VIEW_DETECTION_VERSION` 1.4.0 → 1.5.0
- `DIMENSION_ANNOTATION_VERSION` 2.15.0 → 2.16.0
- `INDEX_RULE_VERSION` 2.9.12 → 2.9.13
- `SCALE_CONVENTION_VERSION` 1.0.0 (new)
- `CONTRACT_VERSION`, `RULE_SET_VERSION`, `COVERAGE_VERSION`, `REPORT_VERSION`,
  `ASSISTANT_VERSION` unchanged (review-contract shape unchanged).

## 3. Test evidence

New: `tests/test_scale_convention.py` (29 tests) — parser conversions, refusals,
metric-preservation, heading cleanup, and production integration:

- `test_imperial_scale_declaration_becomes_an_explicit_view_scale` — 124-view
  behaviour, reproduced at unit level (`scale_status=explicit`, `(48,)`).
- `test_metric_scale_declaration_is_unchanged` — `(50,)` control.
- `test_imperial_scale_governs_measurement` — a 100 pt span is validated at
  `1/4" = 1'-0"` (written proof the scale is applied, not just detected).
- `test_imperial_scale_does_not_admit_a_span_that_does_not_agree` — refusal.
- `test_imperial_linear_dimension_units_are_not_silently_treated_as_mm` — a
  `5'-6"` dimension is never admitted as a bare millimetre value.

Regression batches actually executed (fresh):

| batch | result |
|-------|--------|
| `test_scale_convention.py` | 29 passed |
| `test_core_q1_detection_quality, test_core_q2_subject_identity, test_core_q3_view_label_classification, test_generalization_4d_leader_component` | 49 passed |
| `test_drawing_views, test_generalization_4a/4b/4e/4f, test_view_references, test_drawing_set_review, test_core_q6, test_general_annotation_comparison, test_engineering_subject_association` | 168 passed |
| `test_phase5h_quality_safeguards, test_phase5i_frozen_artifacts, test_phase5i_safeguards` | 39 passed |
| `test_construction_review_7/8/10/11/12, test_tagged_dimension_chains, test_generalization_4a_duplicate_submission, test_core_q7, test_stage4b2, test_stage4b2r` | 163 passed, 2 skipped, 1 known pre-existing baseline failure (`test_stage4b2r_remediation::test_inapplicable_pairs_do_not_downgrade_completed_coverage`, documented in AGENTS.md) |
| `test_dimension_annotations, test_dimension_interpretation, test_core3a*, test_core3b*, test_core3bf_resume_phase, test_core3bp_pdf_truth` | 109 passed |

`NOT VERIFIED`: the single-process full Python suite was **not** run (the
repository documents a long-lived CPython access-violation history and prior slices
use the isolated per-file runner); the isolated full-suite runner was also not run
this slice. No test is reported as passing that was not executed.

## 4. Phase 5H / 5I registry

`constants.py` is a Phase 5H tracked file. It was re-baselined through the logged
generator mechanism:

```
python tools/generate_phase5h_artifacts.py
python tools/generate_phase5i_artifacts.py
```

Changed sanitized snapshots: `snapshots/phase5h/phase5h-baseline-manifest.json`,
`phase5h-reconstructed-raw-outputs.json`, `phase5h-regression-results.json`,
`snapshots/phase5i/phase5i-integrity.json`. The Phase 5H/5I tests then pass (39).

## 5. Runtime (measured)

On the real 49-page set through the full-review path:

| step | before | after |
|------|--------|-------|
| extract | 32.69 s | 37.00 s |
| index | 33.37 s | 53.89 s |
| detect | 1.84 s | 1.70 s |
| review-contract | 1.80 s | 1.65 s |

Index cost rose ~20 s on 49 sheets because imperial declarations now create real
view anchors and drive more assignment work. This is a documented cost, not a
regression in correctness; it is proportional to the number of printed scale
declarations, not to page count alone.

## 6. Safety of the change

- Fails closed: no comparison and no finding is created on the imperial set; a
  non-agreeing span stays ambiguous/observed.
- Metric behaviour is preserved (parser returns the same integers for `1:N`; all
  metric regression batches pass).
- Imperial **linear units** are not treated as mm, so no false unit admission is
  possible.
- No rights-restricted drawing bytes were committed; only sanitized counts/hashes
  are recorded.
