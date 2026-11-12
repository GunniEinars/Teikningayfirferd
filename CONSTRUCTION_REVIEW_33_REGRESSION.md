# CONSTRUCTION REVIEW-33 — Regression and operational stability

Date: 2026-11-11
Status: source focused suites pass; the isolated full-suite result is recorded
below with its known historical baselines separated from CR33.

## Frontend

| Check | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm run test:layout` | 146/146 |
| `npm run test:localization` | pass |
| `npm run test:missing-drawings` | pass |
| `npm run test:analysis` | pass |
| `npm run test:analysis-copy` | pass |
| `npm run test:assistant-context` | pass |
| `npm run test:review-status` | pass |
| `npm run test:state` | pass |
| `npm run build` | pass |
| `npm run test:layout:browser` | missing-drawing card **PASS** (heading, target, add/open/reanalyse actions, honesty copy); 3 remaining failures are the pre-existing `verkefni` closed-`<details>` visibility defect |

The rendered harness requires a fresh `npm run build`; against the stale bundle
it correctly reported the new action and copy as absent. That is a harness
ordering fact, not a product failure.

## Rust

`cargo test` (mingw PATH): **183 unit passed, 1 ignored; 3 integration passed**.

New/updated coverage:

- `add_drawings_tests::a_valid_pdf_is_copied_and_the_original_is_left_untouched`
- `add_drawings_tests::invalid_selections_are_refused_or_skipped_and_never_overwritten`
- `add_drawings_tests::a_source_inside_the_project_folder_is_recognised`
- `job_object::tests::an_already_exited_child_is_not_reported_as_a_live_containment_failure`
- the existing Job assignment/termination/forced-parent tests

## Python focused

- `test_construction_review_29_ocr_timeout.py` — **22/22 passed** (CR29 Job
  containment; included in the isolated suite).
- `test_construction_review_30_level_consistency.py` — 19 passed (R-J6 authority).
- `test_construction_review_31_finding_precision.py` — 4 passed.
- `test_construction_review_7_dimension_chain.py` — 17 passed (native R-J1).
- `test_construction_review_28_raster_chain.py` — 24 passed (raster R-J1).
- `test_construction_review_4_body_references.py` — 11 passed.
- `test_core_reports_1_consistency.py` — 7 passed; the report/contract tests in
  the suite.
- `test_cli_phase3.py` — **stale CR31 expectation corrected**. R-B1 intentionally
  no longer emits a finding for an unrecognised marker kind; the fixture now
  keeps a resolvable absent callout (R-D1) so the CLI/review-persistence path is
  still exercised. After the test-only correction: **3/3 passed**.
- `test_phase5d_qualification.py` / `test_phase5e_qualification.py` — **stale
  CR31 qualification fixture corrected**. The planted `c5_marker_conflict` used
  a callout with `MARKER_UNKNOWN`; it now carries the already-provided
  `_section_callout` section glyph, matching `c18_section_marker_conflict`.
  R-B1's production contract is unchanged. After the fixture correction:
  **13/13 passed**.

## Isolated full Python suite

Command (run from `bim_review_engine`):

```
python tools\run_suite_isolated.py --json ..\snapshots\construction_review_33\suite-isolated.json --timeout 600
```

Result: **290 files / 3 498 passed / 37 skipped / 7 failed / 0 errors /
2 315.9 s**; one file (`test_ocr_stage3_real.py`) timed out and was killed at the
600 s per-file cap (`exit=-1`, `crashed=true`).

Classification of every failed file:

| File | Failures | Classification | Final state |
|---|---|---|---|
| `test_cli_phase3.py` | 2 | stale pre-CR31 expectation (R-B1 no longer emits for `MARKER_UNKNOWN`) | test-only fixture corrected; **3/3 passed** on rerun |
| `test_phase5d_qualification.py` | 2 | same stale planted `c5_marker_conflict` (unknown marker kind) | fixture now uses the recognised section glyph; **6/6 passed** |
| `test_phase5e_qualification.py` | 1 | same stale `c5` total | **7/7 passed** with phase5d |
| `test_real_drawing_verkis_regression.py` | 2 | known Verkís OCR identity/reference baseline | unchanged; not CR33 |
| `test_ocr_stage3_real.py` | timeout | known long-lived real-OCR identity/reference file | unchanged; killed at 600 s, not counted as passing |

The suite was started before the three test-only fixture corrections above; it
is preserved unchanged in `snapshots/construction_review_33/suite-isolated.json`
as the pre-fix snapshot. Every affected file was rerun on the final tree:

- `test_cli_phase3.py` — 3 passed.
- `test_phase5d_qualification.py` + `test_phase5e_qualification.py` — 13 passed.

No production engine source changed in CR33. The remaining two Verkís OCR
identity failures and the Stage 3 OCR identity/hang are known historical
baselines, not CR33 regressions. The long-lived native CPython access-violation
risk is unchanged. The single-process full suite was not run; the isolated
per-file run is not evidence that a long-lived production process is safe.

## Preserved engineering baselines

- SET-A 116-sheet current run: 18 findings, 24 comparisons (24 equal, 0
  different), 13 missing targets / 68 occurrences, 314 related page pairs.
- SET-A 115-sheet run: 19 findings, 24 comparisons, 14 missing targets / 89
  occurrences.
- The accepted/deferred review on the 115-sheet run is preserved; the new run
  has no transferred acceptance.
- No engine comparator, schema, index rule, provider, OCR model, VLM or
  scheduler was changed, and no installed database was read or written.
