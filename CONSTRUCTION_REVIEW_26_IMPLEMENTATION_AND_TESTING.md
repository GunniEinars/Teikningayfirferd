# CONSTRUCTION REVIEW-26 — Implementation and Testing

Status: source only, uncommitted, unreleased, not independently reviewed.

## Production change (IMPLEMENTED)

One bounded truth correction in `bim_review_engine/bim_engine/analysis_coverage.py`:

- The coverage projection now builds the set of pages whose persisted
  completeness row says `ocr_required = 1`.
- It records pages that have at least one `supported` dimension annotation or a
  qualified geometric measurement (`geometric_subject.stage` D/E/F/G).
- An OCR-required page with neither is an **unqualified raster/OCR page**.
- When the caller asks for `engineering_rules="complete"` and such a page
  exists, the effective engineering rule state becomes `partial`, the
  engineering analysis status becomes `partial`, the overall status becomes
  `partially_analyzed`, and one explicit limitation is added.

The 44-sheet reference run has 4 OCR-required pages, and every one of them has
native `supported` annotations. The guard therefore does not downgrade that run;
its existing partial coverage is caused by the previously documented
engineering gaps, not by this correction.

The change:

- does **not** alter an annotation status, subject stage, comparison, finding,
  review decision or admission;
- does **not** treat an OCR value as a measurement;
- does **not** add a raster detector to production;
- does **not** require a re-index (read-time projection);
- is narrow: a native page without OCR, or a page with a supported annotation or
  qualified subject, is not downgraded.

Versions:

- `COVERAGE_VERSION` **1.21.0**
- `CONTRACT_VERSION` **1.56.1**
- `REPORT_VERSION` **1.5.31**
- `INDEX_RULE_VERSION` 2.9.18, `RULE_SET_VERSION` 3.11.0, schema v18 unchanged.

## Why this correction was mandatory

On the genuine HABS sheet 3 scan the pre-change contract reported:

```
status: analyzed_with_no_reportable_findings
engineering_rules: complete
engineering_analysis_status: complete
counts.total: 0
```

with only 4 OCR `observed` annotations, 0 supported, 0 subjects and no
dimension geometry. That is a completed read, not a completed engineering
review. After the correction the same run reports:

```
status: fully_analyzed            # read coverage only
engineering_rules: partial
engineering_analysis_status: partial
overall_status: partially_analyzed
limitation: "1 page(s) required a raster/OCR read but no scale-corroborated
dimension annotation or qualified geometric measurement was established ..."
```

Results and both PDFs read `overall_status`, so the correction reaches the
user-facing status without a frontend change.

The production report builder was exercised on the HABS OCR run: management
4 pages and detailed 5 pages rendered; the management report contains
`Hlutaþekja` (partial coverage) and both reports contain the raster/OCR
limitation text. Native Save As through the GUI was not automated.

## Regression tests (IMPLEMENTED / VERIFIED)

New file `bim_review_engine/tests/test_construction_review_26_raster_coverage_truth.py`:

1. `test_text_only_raster_value_is_not_engineering_complete` — production
   indexing of a native title block plus raster body with one OCR numeric value;
   asserts engineering partial, overall partial and the limitation.
2. `test_native_page_without_ocr_keeps_complete_engineering_coverage` — native
   page, no OCR; asserts engineering remains complete and the limitation is
   absent.

Updated existing test:

- `tests/test_ocr_integration.py::test_raster_only_page_is_ocred_and_fully_covered`
  previously expected `analyzed_with_no_reportable_findings` for a raster-only
  page whose rule set completed. It now asserts full **read** coverage but
  partial **engineering** coverage, which is the corrected truth.

Updated version expectations:

- `test_construction_review_8_foundation.py` → report 1.5.31
- `test_core_reports_1_consistency.py` → report 1.5.31
- `test_core_q7_comparison_relationship_truth.py` → contract 1.56.1
- `test_stage4b_p1_provenance.py` → contract 1.56.1

## Test results (VERIFIED)

| Suite | Result |
|---|---|
| CR26 coverage-truth tests | 2 passed |
| OCR integration + CR26 | 12 passed |
| Focused version/report/contract tests | 64 passed |
| Broad OCR/offline-core set (offline core 1/R/D/E/F/G, CR5, CR6, OCR integration) | 92 passed; one transient Windows file-lock cleanup failure which passed 1/1 on rerun |
| Native coverage-sensitive set (CORE 3B, 3BP, 3AF, adaptive 2A, detection, general-annotation, CR3) | 105 passed; the known historical `run_liveness.py: socket` audit baseline failed |

The known baseline failures across the project remain the `run_liveness.py:
socket` audit, two OCR title-block identity cases and the Stage 4B2R coverage
expectation. No new production failure was observed.

## Full regression (VERIFIED)

| Suite | Result |
|---|---|
| Rust (`cargo test`) | **179 unit + 3 integration passed, 1 ignored** |
| Frontend `npm run typecheck` | passed |
| `npm run test:analysis` / `test:analysis-copy` / `test:assistant-context` | passed |
| `npm run test:layout` | **146/146 checks passed** |
| `release_publish.tests.ps1` | all scenarios passed |
| `qualification.tests.ps1` | all scenarios passed |
| `toolchain.tests.ps1` | all scenarios passed |
| `workspace_paths.tests.ps1` | 1 environment-only assertion failed (see below); all refusal scenarios passed |
| Complete isolated per-file Python suite | **284 files / 3,369 passed / 10 skipped / 16 failed / 0 errors / 1 crashed-timed-out file**; details below |

### Isolated suite failure classification

`snapshots/construction_review_26/suite-isolated.json` (runner 1.0.1, Python
3.12.10, 3,904.9 s) records:

| File | Result | Classification |
|---|---|---|
| `tests/test_construction_review_26_raster_coverage_truth.py` | 2 passed | CR26 proof |
| `tests/test_ocr_integration.py` | 10 passed | CR26-adjacent OCR path |
| `tests/test_detection.py` | 1 failed | known `run_liveness.py: socket` audit baseline |
| `tests/test_ocr_engine.py` | 24 passed, then runner timeout/crash at 1,515 s | known long-lived OCR native-process risk; not a CR26 failure |
| `tests/test_ocr_stage3_real.py` | 12 failed / 11 passed | real-OCR title-block/deskew identity baseline; the first failure (`test_real_raster_a3_titleblock_is_read`) was re-run against the immutable CR25 checkpoint and **reproduced identically** (identity `None`), proving it is not caused by CR26; CR26 changed no identity/OCR source |
| `tests/test_real_drawing_verkis_regression.py` | 2 failed / 9 passed | known real-OCR title-block identity baseline |
| `tests/test_stage4b2r_remediation.py` | 1 failed / 26 passed | documented pre-existing Stage 4B2R coverage-expectation baseline (`analyzed_with_no_reportable_findings` vs `partially_analyzed`); engineering rules remained complete and the CR26 raster guard did not trigger |

No failure is attributed to the CR26 diff. The CR26 tests and the native
coverage-sensitive suites pass. The single-process suite was not run; the
per-file result is never reported as a single-process pass.

### `workspace_paths` environment condition

The only packaging-suite failure is that the actual third sibling
`Yfirferð teikninga númera snúa` is not in the pinned stale-sibling list. The
guard still refuses that sibling; the failing assertion is the test that every
real sibling is pinned. No file was moved or deleted and the guard was not
weakened. The safe owner decision is recorded in
`CONSTRUCTION_REVIEW_26_ACCEPTANCE.md`.

## Not run in this bounded slice

- A frozen/installed BETA candidate was not built or installed.
- Native Save As, installed stop/resume and a genuine installed upgrade were not
  exercised.
- Professional cross-discipline raster generalization and metric raster
  measurement were not verified.

These are recorded as NOT VERIFIED, not as passes.
