# CONSTRUCTION REVIEW-18 — Implementation and Testing

**Status:** implemented in source, uncommitted, unreleased, not independently
reviewed. No schema, comparator, provider, OCR/VLM, planner, bridge or installer
change.

---

## 1. Production changes (exact)

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/dimension_annotations.py` | `DIMENSION_ANNOTATION_VERSION` 2.19.0. `_LineCandidate` gains `geometry_selection_stable`. `_candidate_lines` records every viable extent in a line group and marks a candidate unstable when two different extents are viable. New `_selection_geometry_stable` classifies plausible parallel lines (two real terminations) and same-extent stability. `detect_dimension_annotations` persists `candidate_selection` and appends a truthful reason when the extent is not value-independent. |
| `bim_review_engine/bim_engine/measurement_subject.py` | `FEATURE_SPAN_SUBJECT_VERSION` 1.1.0. `feature_span_subject` withholds admission with `annotation_geometry_selection_value_dependent` when the annotation selection is not stable, and carries `annotation_candidate_selection` in the subject evidence. |
| `bim_review_engine/bim_engine/constants.py` | `INDEX_RULE_VERSION` 2.9.16, `MEASUREMENT_SUBJECT_VERSION` 1.2.0. |
| `bim_review_engine/bim_engine/report_pdf.py` | `REPORT_VERSION` 1.5.26. `_measurement_subject_note` adds the feature-span class, the withheld count and the value-dependent count to both PDF kinds, with the explicit statement that a feature span is not a building element. |
| `bim_review_engine/tests/test_construction_review_18_value_independence.py` | New production-path adversarial tests (3). |
| `bim_review_engine/tests/test_construction_review_17_feature_span.py` | Corrected the historical over-strong "both subjects admitted" expectation; each annotation still binds its own boundaries, but a competing plausible extent is withheld. |
| version assertions | Updated in the CORE-Q1/Q2/Q3, G4C/G4D, CR8 and CORE-REPORTS-1 tests. |
| `snapshots/phase5h/`, `snapshots/phase5i/` | Historical registry restored from the verified CR17 checkpoint; only the changed `bim_engine/constants.py` hash and the dependent baseline-manifest hash were updated, with a logged CR18 rebaseline note. The generator was not used because it compacted the historical transition log. |

No other production file changed.

---

## 2. What the correction does and does not do

**Does:**

- records which independent evidence fixed the measured geometry;
- refuses to describe a value-selected extent as a value-independent subject;
- keeps the annotation, its status and its value-validated association;
- exposes the refusal reason in coverage and both reports.

**Does not:**

- change the comparator, findings, review status or schema;
- weaken scale/termination gates;
- create a new rule, subject store, geometry engine or parallel pipeline;
- claim a wall/opening/column/pipe/duct identity for `feature_span`.

---

## 3. Tests added / changed

### 3.1 New adversarial tests

`tests/test_construction_review_18_value_independence.py`:

1. `test_changed_value_cannot_become_a_value_independent_subject` — the same
   drawing with `1000` and `1300`; both select a real line, both are
   `supported`, but both are `geometry_stable=false`, basis
   `value_validated_competing_extent`, `plausible_geometry_count>=2`, and the
   subject is explicitly withheld. This test fails against the pre-CR18 code.
2. `test_value_selected_extent_is_not_claimed_value_independent` — two
   overlapping extents on one line; the annotation commits one extent but the
   subject is withheld with the same reason.
3. `test_single_plausible_line_keeps_the_value_independent_subject` — a single
   line remains admitted with `value_used_for_identity=false`.

The first two were run against the pre-change implementation by restoring the
old qualification functions in-process; both fail there, as required.

### 3.2 Updated current-state tests

- The CR17 feature-span test now asserts the corrected truth: the 1300
  annotation keeps its own boundaries, but its subject is withheld because a
  competing plausible extent exists.
- Version assertions were updated; no behavioural assertion was weakened.

---

## 4. Focused regression (current source)

Passed:

- `test_construction_review_18_value_independence.py` (3)
- `test_construction_review_17_feature_span.py` (11)
- dimension annotation/interpretation/spatial suites
- CORE-Q1/Q2/Q3/Q4/Q5/Q7 suites
- CR1/CR2/CR7/CR8/CR10/CR11/CR12 suites
- AE-2A measurement subject
- G4C/G4D subject binding
- Phase 5H/5I frozen-artefact suites
- report suites (CORE-REPORTS-1, CR8 report version, CR9 grouping)

One known baseline remains: `tests/test_detection.py::test_package_has_no_network_or_ai_imports`
fails on the pre-existing `run_liveness.py: socket` audit finding. It is not a
CR18 regression.

---

## 5. Real-data and performance evidence

### 5.1 WCU 49-sheet A/B

- same source bytes, configuration and environment;
- CR17 qualification vs CR18 qualification;
- 1,073 annotations, 244 supported, **zero** line/boundary/status changes;
- feature subjects 132 → **111**; withheld 72 → **94**; value-dependent **26**;
- annotations with an engineering subject 171 → **150**;
- detection on the same indexed run: **3** documentary findings preserved
  (R-D1 1, R-E1 1, R-E2 1), **0** visual comparisons, R-J1 8 applicable /
  5 clean / 0 findings.

### 5.2 Index cost

The isolated WCU extract + cold index completed in **51.6 s** (49 pages). The
CR17 report recorded a 55.14 s re-index; the difference is within environment /
cache variation and no optimisation was added. The change is O(candidates) per
annotation and does not add I/O or external work.

### 5.3 Metric case

`case-USK24030047` (20 pages, structural+plumbing): 252 annotations, 43
supported, 10 admitted feature subjects, 27 withheld, 1 value-dependent. No new
comparison or finding. See the metric-source record.

---

## 6. Python suite (isolated per-file)

The repository's `tools/run_suite_isolated.py` was used (fresh process per test
file). The final result after the last source edit is recorded in
`snapshots/construction_review_18/suite-isolated.json`.

- Files executed: **276**
- Passed: **3,281**
- Skipped: **14**
- Failed: **4** (all classified historical baselines)
- Errors/crashes/timeouts: **0**
- Known baseline failures: the `run_liveness.py: socket` audit, the two OCR
  title-block identity cases and the Stage 4B2R coverage expectation.
- Opt-in real/OCR files that require an absent venv or environment report
  `exit=5` (no tests collected); they are not counted as passes.
- The single-process full suite was **not** run; it is not reported as a pass.

---

## 7. Rust and frontend

- `npm run typecheck` — passed.
- Desktop contract scripts (analysis, analysis copy, assistant context, review
  status, state wiring) — passed.
- `cargo test` — result recorded in the native-integration record.

No Rust or frontend source changed in CR18. The native app was exercised against
the isolated debug build (see `CONSTRUCTION_REVIEW_18_NATIVE_INTEGRATION.md`).

---

## 8. Honesty notes

- The 111 feature subjects are a **real reduction** from CR17's 132; it is an
  integrity correction, not a regression to be hidden.
- The metric-source objective is not met; no new multi-discipline project was
  acquired (see the sources record).
- The source app was driven through an imported, pre-indexed WCU run; a fresh
  full-review re-run through the UI was not performed.
- Native Save As was automated for both report kinds; the PDF text extraction
  via PyMuPDF shows replacement glyphs for some Icelandic characters, but the
  rendered PDF pages were inspected and display correct Icelandic. The glyph
  extraction limitation is recorded, not hidden.
