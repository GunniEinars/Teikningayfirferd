# ADAPTIVE ENGINE-2A — Acceptance

## Verdict

**ACCEPTABLE** for the bounded subject-identity scope, with **partial**
comparison coverage reported explicitly.

This is a self-acceptance record based on source, production-path tests and real
reference-corpus evidence. It is **not** an independent review, certification,
installed release or production-release approval.

## 1. Acceptance criteria

| Criterion | Result | Evidence |
|---|---|---|
| At least one genuinely reusable non-rectangular subject class | **PASS** | `grid_axis_span` representation in `measurement_subject.py`; 75 real admitted subjects on 19 pages |
| Correct value-independent subject qualification | **PASS** | printed value absent from identity; equal values on different pairs stay distinct; conflicting values on one pair admit only the geometric match |
| Demonstrated execution through normal full analysis | **PASS** | real `extract -> index -> detect` run; review contract, Results coverage, both PDFs and assistant projection |
| Source-grounded positive and negative evidence | **PASS** | 44-sheet baseline/final runs; four positive and four negative/withheld crops manually inspected |
| No unsupported engineering admissions | **PASS** | 60 withheld candidates; no comparison or finding from any grid subject; existing explicit subject wins |
| Preservation of previously admitted evidence and comparisons | **PASS** | 2,983 annotations unchanged; 13 equal comparisons unchanged; 1 stored finding unchanged |
| Honest evaluation of real-world usefulness | **PASS** | non-blind limitation stated; 32 stage-D withholdings and 10 ambiguous-geometry false negatives reported |
| Complete relevant documentation | **PASS** | design, implementation, evaluation, acceptance and canonical doc updates |

## 2. What is proven

- The existing read-only grid-axis classifier can qualify a native grid-axis
  span without a closed object footprint.
- The new subject layer admits 75 real grid-axis subjects with 69 distinct
  value-independent identities on the reference collection.
- The printed value is documentary only; it does not select or rank the subject.
- Equal values on different axis pairs remain distinct; a conflicting value on
  one pair does not displace the geometry-confirmed reading.
- A shorter inset/face reading, an ambiguous axis identity, an ambiguous geometry
  and a missing scale are withheld with explicit reasons.
- An existing closed-footprint element subject is preserved; the grid candidate
  is recorded as competing evidence.
- The new evidence persists in the existing annotation evidence, survives a
  database restart and is deterministic.
- The review contract, Results coverage, management/detailed PDFs and the
  deterministic assistant expose the qualified subjects and the explicit
  no-comparison authority gap.
- All pre-existing annotations, comparisons and the stored finding are preserved.

## 3. What is implemented

- `bim_engine/measurement_subject.py` — reusable measurement-subject payload and
  the grid-axis span class.
- Annotation enrichment after the read-only grid classification.
- Additive coverage projection and versioned contract/report/assistant text.
- 12 focused production-path tests.

## 4. What is verified

- 12 new tests pass.
- 301 focused annotation/subject/grid/contract/assistant/report tests pass.
- 179 focused comparison/report/adaptive/revision tests pass.
- The real 44-sheet run completes with 2,983 annotations, 1,485 supported, 13
  equal comparisons, 0 different comparisons and 1 stored finding.
- Both report kinds build and contain the grid subject count and the no-comparison
  statement.
- A restart reads the same subject identity and coverage.

## 5. What is not verified

- Independent adversarial review or certification.
- Installed/frozen GUI, native Save As, installer or release acceptance.
- A full single-process Python suite without the known native-process risk.
- Any cross-page or cross-drawing grid comparison.
- Any OCR/VLM/provider path (not changed and not exercised).
- A truly untouched real drawing family; the evaluation is non-blind.

## 6. Test-suite outcome

- New tests: **12 passed**.
- Focused annotation/subject/grid/contract/assistant/report suites:
  **301 passed**.
- Focused comparison/report/adaptive/revision suites: **179 passed**.
- Full Python suite (single process): **3,116 passed, 20 skipped, 4 failed**
  in 925.66 s.

The four full-suite failures are not caused by this slice:

1. `test_detection.py::test_package_has_no_network_or_ai_imports` — known
   baseline `run_liveness.py: socket` audit finding.
2. `test_real_drawing_verkis_regression.py::test_merged_ocr_verkis_label_recovers_project_metadata`
   — known baseline OCR title-block identity case.
3. `test_real_drawing_verkis_regression.py::test_rotated_ocr_verkis_rows_use_mirrored_reading_frame`
   — known baseline OCR title-block identity case.
4. `test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
   — pre-existing adaptive-plan coverage expectation. It reproduces with the
   new grid enrichment disabled; the downgrade comes from the pre-existing
   adaptive-plan limitations, not from this slice.

Two failures observed earlier in the same full-suite attempt were corrected and
re-verified: the geometry-once-per-page contract (the classifier now receives the
already-decoded geometry) and the Phase 5H/5I registry hash (re-baselined through
the logged mechanism).

Desktop typecheck, 146/146 layout checks, analysis/copy/assistant contracts and
all four packaging-guard scripts pass. Rust: **177 unit passed, 1 ignored, 3
integration passed**.

## 7. Known limitations

- 32 confirmed grid spans are withheld because the existing stage-D rule is not
  qualified by the annotation's termination evidence. A later slice could
  explicitly justify an independent grid-line stage-D basis; this slice does not.
- 10 visually plausible spans are classified `ambiguous_geometry` and withheld by
  the existing conservative classifier.
- The subject is page-scoped, type-level and not a physical grid-line instance.
- No comparison authority exists for the new subject class; no comparison is
  invented.
- One real annotation already had an explicit element subject, so the grid
  candidate is preserved as competing evidence rather than admitted alongside it.
- The evaluation collection is known and non-blind.

## 8. Engineering coverage statement

The subject class is useful and production-integrated: 75 real measurements now
have an explicit value-independent engineering meaning instead of being a bare
qualified span. Cross-drawing comparison remains unsupported and is reported as
partial engineering coverage. The comparator, finding pipeline, schema, provider,
OCR/VLM, scheduler and installed/release state are unchanged.

## 9. Final direction

This slice improves what a measurement represents, not merely how many numbers
are extracted. It does not build a second planning system, does not optimize only
for the reference collection, and does not weaken any identity, geometry, scale or
comparison admission gate.

**Final verdict: ACCEPTABLE — subject class implemented and production-integrated;
cross-drawing comparison coverage remains partial by explicit design.**
