# CONSTRUCTION REVIEW-16 — Implementation and Testing

Date: 2026-11-09.

## 1. Production changes

### 1.1 New module `bim_engine/engineering_quantity.py`

`ENGINEERING_QUANTITY_VERSION = "1.0.0"`.

- `parse_linear_quantity(text) -> LinearQuantity | None`
- `classify_quantity(text) -> RefusedQuantity | None`
- `normalize_to_mm(quantity) -> float | None`
- `LinearQuantity` carries `raw_text`, `unit`, `unit_authority`,
  `printed_number` (Fraction), `exact_mm` (Fraction), `normalized_mm` (float),
  `precision`, and a `to_evidence()` projection.
- Exact conversions: 1 in = 254/10 mm, 1 ft = 3048/10 mm, 1 cm = 10 mm,
  1 m = 1000 mm.
- Metric: bare mm (dispatched by the caller), `N mm`, `N cm`, `N,NN m`,
  `N.NN m`, space-grouped thousands with `mm`.
- Imperial: feet-and-inches with optional fractional inches and typographic
  primes (`5'-6"`, `5' - 6"`, `3 1/2"`, `2'-10 1/2"`, `20' - 2 3/8"`, `0'-8"`,
  `8'`, `6"`).
- Refused non-length quantities: `DN100` (nominal), `Ø110` (diameter),
  `8" / 12"` (slope), `1:50` and `1/2" = 1'-0"` (scale), `90°` (angle), area,
  `2x6` (component), `+41.000`/negative (datum), drawing identifier, dates.

### 1.2 `bim_engine/dimension_annotations.py`

- `DIMENSION_ANNOTATION_VERSION` 2.16.0 → **2.17.0**.
- Candidate loop: `if not _NUMBER_RE.fullmatch(span.text): continue` +
  `printed_value = float(span.text)` →
  `quantity = parse_linear_quantity(span.text)` + `printed_value =
  quantity.normalized_mm`.
- `_candidate_lines` parses through the same module instead of `float(text)`.
- Explicit-unit rows set `unit = "mm"`, `printed_unit = "mm"`, and
  `unit_status = explicit_metric_value_unit` / `explicit_imperial_value_notation`;
  the original unit/text/exact-mm/authority are stored in
  `evidence_json.quantity`.
- Bare-integer rows keep the historical `unit_status_for` behaviour exactly
  (`inferred_construction_mm_convention` / `unresolved`).
- No comparator, association, status-threshold, finding or schema change.

### 1.3 `bim_engine/constants.py`

- `INDEX_RULE_VERSION` 2.9.13 → **2.9.14** (re-queue persisted annotation
  evidence).

### 1.4 Re-baselined integrity artifacts (logged generators)

- `snapshots/phase5h/phase5h-baseline-manifest.json` — `bim_engine/constants.py`
  hash only (via `generate_phase5h_artifacts.build_baseline_manifest`).
- `snapshots/phase5i/phase5i-integrity.json` — the frozen Phase 5H manifest hash
  (via `generate_phase5i_artifacts.build_integrity`).
- `phase5h-regression-results.json` was **not** regenerated (it is a historical
  record; rewriting it would replace real recorded outcomes with hard-coded
  stale counts).

## 2. Tests

New: `bim_review_engine/tests/test_engineering_quantity.py` — 37 tests.

Updated for the intentional capability change:

- `tests/test_scale_convention.py`: the CR15 guard
  `test_imperial_linear_dimension_units_are_not_silently_treated_as_mm` was
  replaced with
  `test_imperial_linear_dimension_is_normalised_not_read_as_bare_mm`, which keeps
  the "never read bare 5/6 as mm" guard and additionally asserts the correct
  1676.4 mm normalisation, `supported` status, imperial unit provenance and
  `raw_text`. This is a stronger assertion, not a weakened one.
- Version pins updated from `DIMENSION_ANNOTATION_VERSION == "2.16.0"` and
  `INDEX_RULE_VERSION == "2.9.13"` to the new values in
  `test_core_q1_detection_quality.py`, `test_core_q2_subject_identity.py`,
  `test_core_q3_view_label_classification.py`,
  `test_generalization_4c_subject_binding.py`,
  `test_generalization_4d_leader_component.py`.

## 3. Exact results

| batch | result |
|-------|--------|
| `test_engineering_quantity.py` | 37 passed |
| `test_engineering_quantity` + `test_dimension_annotations` + `test_scale_convention` | 78 passed |
| AE-2A, CORE-Q1/Q2/Q3/Q4/Q7, stage4b2, stage4b2r, G4C, G4D, phase5h/5i | **256 passed, 1 failed** |
| CR1/2/3/4/7/8/10/11/12 + CORE-Q5/Q6/Q10/Q12 | 212 passed, 5 skipped |
| CR1..CR12 = `tests/test_construction_review_*.py` plus CORE-Q5/Q6/Q10/Q12 | 212 passed, 5 skipped |
| report/contract/assistant/provenance | 105 passed, 1 skipped |
| phase5h quality + phase5i frozen artifacts | 21 passed |

The **one** failure is
`test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
(`partially_analyzed` vs `analyzed_with_no_reportable_findings`). It is the
**documented pre-existing Stage 4B2R coverage baseline** recorded in CR13 (and
carried by CR15), not a CR16 regression. It was reproduced on an unmodified
fixture and its 12 annotations are all unchanged bare-integer `observed` rows.

### Not run

- The complete isolated per-file Python suite was **not** run in this session
  (time bound). The known single-process-suite CPython access-violation history
  means a single-process "full pass" must never be claimed.
- Rust tests were not run (no Rust change).
- Desktop typecheck/layout were not run (no desktop change).
- Packaging guards: the only packaging-relevant artifacts re-baselined are the
  Phase 5H/5I integrity files, and their focused tests pass.
- Native Tauri/WebView2 GUI and native Save As were **not** exercised.

## 4. Encoding integrity

All touched source/test/JSON files were verified:
- no UTF-8 BOM (`EF BB BF`) on any of
  `engineering_quantity.py`, `dimension_annotations.py`, `constants.py`,
  `test_engineering_quantity.py`, `test_scale_convention.py`,
  `phase5h-baseline-manifest.json`, `phase5i-integrity.json`;
- valid UTF-8 and Icelandic characters preserved;
- edits applied with targeted string replacement, not broad rewrites.
