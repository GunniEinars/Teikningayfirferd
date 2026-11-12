# CONSTRUCTION REVIEW-10 — Acceptance

**Date:** 2026-11-09
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. This is the implementer's self-assessment, not independent
certification.

## Gate results

| Gate | Result | Evidence |
|---|---|---|
| **A — Real evidence readiness** | **PASS** | Authorized 19-family case `USK23070155` (25 files / 75 pages) contains a positively titled door/window schedule (`13-16 HURÐA OG GLUGGATEIKNING`) and plans/elevations/sections that print the same H/G type marks. |
| **B — Non-structural element understanding** | **PASS** | The schedule defines 11 opening types (4 doors, 7 windows) from native printed marks; the type is a building element class, not a grid/reference/dimension proxy. |
| **C — Cross-drawing correspondence** | **PASS** | The correspondence is the printed type mark plus the schedule's drawing-number series. It is established before any value is considered; no measured value is used to select or pair a mark. |
| **D — Engineering usefulness** | **PASS (bounded)** | A real-source consistency check completes in normal detection: 10 architectural occurrence pages (plus the schedule page), 128 referenced marks, 128 defined, 0 undefined. It is a type-designation/definition coverage check, deliberately not a measured-value comparison. |
| **E — Discrepancy sensitivity** | **PASS (synthetic)** | A production-path fixture with `H3` used but not scheduled yields one advisory inquiry per occurrence and one grouped issue for two plans. No real undefined type was found; this is disclosed. |
| **F — Correctness** | **PASS** | No invented element identity, no wrong schedule association, no physical-instance claim, no manufactured defect. `D`/`V`/`W` are refused; the plumbing legend `G1..G8` is excluded; filename-only and unprinted identities are refused. |
| **G — Bulk reliability** | **PASS (bounded)** | One page pass + one span query; no all-pairs scan. Direct 111 ms, candidate scan 53 ms on 75 pages. Stable fingerprint upsert (repeat → no duplicate). |
| **H — Professional integration** | **PASS** | Coverage is in the review contract, both PDFs, Results coverage rows and the assistant. The finding is grouped by `(series, mark)` through the existing CR9 projection; evidence anchors use the existing source/target lifecycle. |
| **I — Preservation** | **PASS** | No schema, comparator, provider, OCR/VLM, scheduler, installer or installed data changed. `INDEX_RULE_VERSION` 2.9.12 and schema v18 unchanged. CR1–CR9 focused suites pass (with the documented baseline failures). |
| **J — Regression integrity** | **PASS (bounded)** | Focused and desktop suites pass. Five hardcoded version pins were updated because the corresponding constants advanced; each assertion still checks the current pinned value. The isolated per-file suite ran 270 files (3,180 passed / 12 skipped / 5 failed); after the logged Phase 5H/5I re-baseline the Phase 5I file passes 4/4, leaving the four documented pre-existing baselines. |
| **K — Documentation synchronization** | **PASS** | `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`, `CHANGELOG.md` and the four CR10 records are synchronized; UTF-8 verified. |
| **L — Native GUI** | **NOT VERIFIED** | No installed/frozen GUI or native Save As was exercised for this slice. The Results coverage rows and assistant facts are covered by unit/contract tests, not by a native UI run. |

**Overall classification: PARTIAL** for the bounded documentary-correspondence
slice. The real-source capability is implemented and completes on a real
project, but (a) only one real architectural schedule was available, (b) no real
undefined opening type was found (sensitivity is synthetic), (c) measured opening
dimensions are deliberately not compared, and (d) native GUI acceptance is not
verified. It is not BLOCKED BY SOURCE EVIDENCE: a genuine real schedule/plan/
elevation correspondence exists and was used; the residual gaps are breadth and
integration verification, not absence of source evidence.

## Tests run

### CR10 production tests

`cd bim_review_engine; python -m pytest tests/test_construction_review_10_opening_schedule.py -q`

**14 passed, 1 skipped** (the skipped test is the opt-in real corpus). The run
covers clean coverage, equal-value non-identity, undefined-mark inquiry,
grouping, the plumbing-legend negative, family/series refusals, a single-mark
detail, missing printed number, mixed-project same-series isolation, repeat
idempotence, the contract block, the assistant narration and both PDFs.

### Real corpus (opt-in)

`$env:BIM_REAL_CR10_ROOT=<case-USK23070155 originals>; python -m pytest tests/test_construction_review_10_opening_schedule.py::test_real_corpus_schedule_coverage -q`

**1 passed** (206.41 s first run; **91.53 s** on the final re-run after the
project-scope hardening) — fresh `extract -> index -> detect` over 25 files / 75
pages; 1 schedule page, 11 defined types, 10 occurrence pages (11 pages
including the schedule), 128 referenced marks, 128 defined, 0 undefined, 2
plumbing pages excluded, 0 findings.

### Focused regression

`python -m pytest tests/test_construction_review_7_dimension_chain.py tests/test_construction_review_8_foundation.py tests/test_construction_review_9_issue_grouping.py tests/test_adaptive_analysis.py tests/test_adaptive_engine_2a_measurement_subject.py tests/test_detection.py -q`

**78 passed, 2 failed before the version-pin update.** One was the intentional
`REPORT_VERSION` pin in CR8 (1.5.21 → 1.5.22); the other was the documented
`test_detection.py` `run_liveness.py: socket` baseline. After updating the pin,
the CR8/CR9/report/assistant/Q7/provenance batch was **122 passed**.

Final "after the last code edit" batch (CR10, CR7–CR9, adaptive, detection,
reports, assistant, Q7, provenance):

`python -m pytest tests/test_construction_review_10_opening_schedule.py tests/test_construction_review_9_issue_grouping.py tests/test_construction_review_8_foundation.py tests/test_construction_review_7_dimension_chain.py tests/test_adaptive_analysis.py tests/test_detection.py tests/test_core_reports_1_consistency.py tests/test_wp6_review_assistant.py tests/test_core_q7_comparison_relationship_truth.py tests/test_stage4b_p1_provenance.py -q`

**167 passed, 1 skipped, 1 failed** — the only failure is the documented
`test_detection.py::test_package_has_no_network_or_ai_imports`
(`run_liveness.py: socket`) baseline.

### Desktop

- `npm run typecheck` — passed.
- `npm run test:layout` — **146/146**.
- `npm run test:analysis`, `test:analysis-copy`, `test:localization`,
  `test:assistant-context`, `test:bulk-review` — passed.

### Isolated full suite

`python tools/run_suite_isolated.py --json snapshots/construction_review_10/suite-isolated.json --timeout 900`

The complete per-file isolated suite ran over all **270** test files on the final
tree: **3,180 passed, 12 skipped, 5 failed**. This is **fresh-process per-file
coverage, not a single-process full-suite pass**, consistent with the WP7-R R1
containment note. Six OCR/real opt-in files collect no tests in this non-OCR
environment (`exit=5`) and are not counted as passes.

After the recorded run, one failure was resolved: `test_phase5i_frozen_artifacts.py`
reported the tracked `bim_engine/constants.py` hash mismatch caused by the
intentional `RULE_SET_VERSION`/category change. The Phase 5H/5I artifacts were
re-baselined through the logged mechanism
(`python tools/generate_phase5h_artifacts.py`, then
`python tools/generate_phase5i_artifacts.py`) and the file now passes **4/4**.

The **four remaining failures are the documented pre-existing baselines**, not
CR10 regressions:

| File | Failure | Classification |
|---|---|---|
| `test_detection.py` | `test_package_has_no_network_or_ai_imports` | known `run_liveness.py: socket` audit baseline |
| `test_real_drawing_verkis_regression.py` | `test_merged_ocr_verkis_label_recovers_project_metadata` | known OCR title-block identity baseline |
| `test_real_drawing_verkis_regression.py` | `test_rotated_ocr_verkis_rows_use_mirrored_reading_frame` | known OCR title-block identity baseline |
| `test_stage4b2r_remediation.py` | `test_inapplicable_pairs_do_not_downgrade_completed_coverage` | pre-existing Stage 4B2R coverage expectation |

The Stage 4B2R failure was reproduced and inspected: its `analysis_coverage`
contains `opening_schedule_coverage.status="not_applicable"` with **no**
opening-schedule limitation, and its `partially_analyzed` status comes from the
pre-existing "2 pages lack discipline / overall coverage incomplete" notes. CR10
does not cause it.

## Version-pin updates

The following test assertions pinned the previous constants and were updated
because the constants intentionally advanced; each still asserts the current
pinned value and keeps its surrounding correctness checks:

| Test | Old | New |
|---|---|---|
| `test_construction_review_8_foundation.py` | report 1.5.21 | 1.5.22 |
| `test_core_reports_1_consistency.py` | report 1.5.21 | 1.5.22 |
| `test_core_q7_comparison_relationship_truth.py` | contract 1.47.0 | 1.48.0 |
| `test_stage4b_p1_provenance.py` | contract 1.47.0 | 1.48.0 |
| `test_wp6_review_assistant.py` | assistant 1.3.9 | 1.3.10 |

## Baseline failures (not CR10 regressions)

- `test_detection.py::test_package_has_no_network_or_ai_imports` — the known
  `run_liveness.py: socket` audit baseline.
- Two known OCR title-block identity tests.
- One pre-existing Stage 4B2R coverage expectation.

These are unchanged and are not counted as passes.

## Remaining limitations

1. Only one real architectural project with a door/window schedule was available
   (`USK23070155`); multi-office generalization is not proven.
2. No real undefined opening type was found; sensitivity is synthetic only.
3. Measured opening dimensions are recorded but not compared (clear vs rough
   opening difference is proven in the real data).
4. Multi-sheet schedule conflict and compiled/individual duplicate handling are
   not implemented in this slice.
5. Raster/OCR architectural opening recognition is not covered.
6. Native installed GUI and native Save As are not verified.
7. `D`/`V`/`W` conventions are refused until independently qualified.

## Verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW** for the bounded
door/window type-schedule coverage slice, with the single-real-project,
synthetic-sensitivity, no-value-comparison and no-native-GUI limitations
explicitly disclosed. This is not independent review, not a release, and not
evidence of general architectural/MEP review coverage.
