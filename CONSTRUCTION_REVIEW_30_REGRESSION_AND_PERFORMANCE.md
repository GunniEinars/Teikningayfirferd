# CONSTRUCTION REVIEW-30 — regression, performance and truthfulness

**Status:** implemented in source, uncommitted, unreleased, not independently
reviewed. **Date:** 2026-11-11.

## 1. Focused Python regression

| Command | Result |
|---|---|
| `tests/test_construction_review_30_level_consistency.py` | **12 passed** |
| CR1/CR2/CR3/CR7/CR8/CR10/CR11/CR12/CR17/CR20/CR22/CR23/CR24/CR25/CR29 + Q7/reports/stage4b/assistant/phase5i batch | **264 passed, 5 skipped** |
| `tests/test_construction_review_29_ocr_timeout.py` (direct) | **22 passed** |
| `tests/test_phase5i_frozen_artifacts.py` | **4 passed** (after the logged `constants.py` re-baseline) |

The CR29 file's isolated-runner result was **21 passed / 1 failed** because the
test asserted an exact timeout count while configuring a per-page cap of 2. The
assertion was corrected to the truthful bounded range and the file then passes
**22/22** with the exact runner invocation. The suite JSON is in
`snapshots/construction_review_30/data/suite-isolated.json`.

## 2. Full isolated Python suite

Runner: `bim_review_engine/tools/run_suite_isolated.py`, fresh process per test
file, per-file timeout 900 s. The previous CR29-R3 baseline was **288 files /
3,490 passed / 37 skipped / 14 failed / 0 errors / 0 crashes / 0 timeouts**.

**CR30 result: 289 files / 3,491 passed / 37 skipped / 3 failed / 0 errors /
1 crashed-and-timed-out file / 3,921.6 s**
(`snapshots/construction_review_30/data/suite-isolated.json`).

| Nonzero file | Result | Classification |
|---|---|---|
| `test_construction_review_29_ocr_timeout.py` | 21 passed / 1 failed | The test asserted `inference_timeouts == 1` while the test itself configures `max_timeouts_per_page=2`; under load a second region timed out. Corrected to the truthful bounded `1 <= count <= 2`; the file then passes **22/22** with the exact runner invocation. The source-change refusal and no-stale-write assertions are unchanged. |
| `test_ocr_stage3_real.py` | 0 passed / 0 failed / killed after 356 s | The known legacy real-OCR model-loading/identity test hung in this environment; it was terminated after 356 s and is **not** counted as passing. It is the known Stage 3 OCR identity/reference baseline limitation, not a CR30 regression. |
| `test_phase9_evidence_identity.py` | 22 passed then CRASH/timeout at 1,466.8 s | The known long-lived CPython/native access-violation boundary (documented in WP7R). The runner records it as a crash and timeout; the 22 tests passed before the process died. It is not a CR30 regression. |
| `test_real_drawing_verkis_regression.py` | 9 passed / 2 failed | The known Verkís OCR identity/reference baseline limitations, not CR30 regressions. |

All other 285 files passed or skipped. In particular,
`test_construction_review_30_level_consistency.py` passed **12/12**,
`test_stage4b2r_remediation.py` passed **27/27** (its old coverage expectation
is reconciled by the truthful coverage status), and the CR1/CR2/CR3/CR7/CR8/
CR10/CR11/CR12/CR17/CR20/CR22/CR23/CR24/CR25 comparison suites passed.

No test was silently skipped; the three recorded failures and the crash/timeout
are reported exactly as the runner produced them.

## 3. Rust

`cd desktop/src-tauri; $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test`:

- **179 unit tests passed, 0 failed, 1 ignored**
- **3 integration tests passed, 0 failed**
- 0 compile errors

No Rust command or bridge path changed for CR30.

## 4. Frontend

| Command | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm run test:layout` | **146/146 checks passed** |
| `npm run test:analysis` | pass (5 states) |
| `npm run test:analysis-copy` | pass (11 exact strings, 20 neutral labels) |
| `npm run test:assistant-context` | pass |

The new `category.level_elevation_consistency` label is present in the current
source frontend and was rendered by the isolated app.

## 5. Packaging guards

| Guard | Result |
|---|---|
| `desktop\packaging\release_publish.tests.ps1` | all release-publication recovery scenarios passed (1 symlink skip) |
| `desktop\packaging\qualification.tests.ps1` | all qualification-channel scenarios passed (1 historical-artifact skip) |
| `desktop\packaging\toolchain.tests.ps1` | all toolchain-provenance scenarios passed |
| `desktop\packaging\workspace_paths.tests.ps1` | **1 assertion failed** — the known environment-only protected accented sibling path; never weakened or deleted |

The workspace-path failure is the protected mojibake third-sibling assertion. The
safe correction is to remove/rename the stale sibling only after explicit owner
authorization; deleting or weakening the guard is not acceptable. No source
directory was deleted.

## 6. Performance

| Stage | Observation |
|---|---|
| Real 75-page extraction | **80.254 s** (40 native, 35 alternative, 0 failed) |
| R-J6 level extraction | **0.133 s** for 75 pages |
| R-J6 detection | **0.105 s** for 75 pages |
| R-J6 additional cost | negligible relative to extraction and the whole detect pass |
| Repeat detection | 0 duplicate R-J6 rows; accepted review preserved |

No all-pairs subject match is performed: pages are grouped by `(series, level
count)` and compared to one deterministic consensus reference. No full-project
reprocessing is introduced; R-J6 reads existing persisted spans during a normal
detect pass.

## 7. Truthfulness reconciliation

- The real 75-page set is **partial** because 35 raster pages were not OCR'd;
  the Results/PDF/assistant say so.
- The R-J6 finding is an advisory inquiry, not a confirmed defect.
- The 44-sheet 18-comparison / 10-claim baseline is **not re-run** in this
  workspace (the source is absent); the comparison path is unchanged and the
  focused regression passed.
- The native app was the debug source shell + current Vite dev server + current
  Python engine; an installed/frozen build was not tested.
- The CR29 isolated-runner failure is disclosed, not hidden.
