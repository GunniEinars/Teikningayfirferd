# CONSTRUCTION REVIEW-7 — ACCEPTANCE

**Date:** 2026-11-09
**Status:** Source implementation accepted for adversarial review; unreleased; not independently reviewed.
**Scope:** One reusable non-grid engineering check — consecutive dimension-chain arithmetic integrity (R-J1).

## 1. Gate verdicts

| Gate | Verdict | Evidence |
|---|---|---|
| **A — Engineering capability** | **PASS** | R-J1 is a reusable non-grid, non-documentary check over real native dimension geometry, views and scales. |
| **B — Genuine review execution** | **PASS** | It executes through the normal `DetectionController` rule path in fresh project-folder runs (116 pages and 91 pages), not only in isolated tests. |
| **C — Discrepancy sensitivity** | **PASS** | A production-path synthetic chain with overall printed 810 vs segment sum 800 qualifies geometrically and produces one advisory inquiry; the different value is not discarded by an equality admission rule. |
| **D — Correctness** | **PASS for evaluated evidence** | 0 real R-J1 findings; 5 representative real chains visually confirmed; a 3 mm geometric gap, competing partitions, same-extent conflicts, unrelated equal values, wrong view, non-mm units and rounding are refused or treated as clean. No invented identity. |
| **E — Real-world usefulness** | **PASS** | 114 qualified checks across 25 sheets/85 views on the 116-sheet project; 20 qualified checks across 6 sheets/four scales on the 17184 project. |
| **F — Generalizability** | **PASS (bounded)** | Two real projects, four scale denominators (1:5, 1:10, 1:20, 1:50), chain lengths 2–6 segments, multiple views. Not a cross-office or all-discipline qualification. |
| **G — Bulk reliability** | **PASS** | Isolated data roots; per-document isolation; deterministic repeat; R-J1 direct 0.250 s on 116 pages and 0.127 s on 91 pages; full-detection incremental cost ≈ 0.446 s on 116 pages. No 200-sheet benchmark attempted. |
| **H — Professional integration** | **PARTIAL** | Contract, coverage, evidence anchors, both PDF kinds and the deterministic assistant verified. The native Tauri/WebView2 Results screen was not exercised; its new rows are typechecked and layout-tested but visually **NOT VERIFIED**. |
| **I — Preservation** | **PASS for unchanged paths** | The comparator, V1/V2 execution, OCR/VLM, schema and index rule are unchanged. The 116 fresh run preserved its 38 pre-existing findings with 0 R-J1 findings; the 44 fresh run preserved its pre-existing findings. A comparison-enabled detection on the already-indexed 44 run still completes and produces a comparison. Existing accepted release artifacts were not touched. |
| **J — Verification integrity** | **PASS** | Tests were re-run after the final code changes; all failures are classified with reproducible causes; the source checkpoint is external and recoverable; no clean single-process full-suite claim is made. |

## 2. Actual test results

### Focused and neighbouring suites

| Suite | Result |
|---|---|
| CR7 production-path tests | **17 passed** |
| Neighbouring rule/adaptive/contract/assistant tests | **121 passed** |
| Phase 5H/5I integrity tests after re-baseline | **59 passed** |
| Desktop typecheck | **passed** |
| Desktop layout | **146/146 passed** |
| Desktop analysis contracts | **passed** (5 states) |
| Desktop analysis-copy contracts | **passed** (11 strings, 20 labels) |
| Desktop assistant-context contracts | **passed** |
| Packaging: workspace paths | **all scenarios passed** |
| Packaging: release publication | **all scenarios passed** |
| Packaging: qualification channel | **all scenarios passed** |
| Packaging: toolchain | **all scenarios passed** |
| Rust | **Not run — no Rust code changed** |

### Isolated full Python suite

Runner: `python tools/run_suite_isolated.py --json … --timeout 900`
(fresh process per file; the long-single-process suite was not run).

| Metric | Result |
|---|---|
| Files | 267 |
| Passed | **3,141** |
| Skipped | **11** |
| Failed | **4** |
| Errors | 0 |
| Crashes | 0 |
| Timeouts | 0 |
| Wall time | 1,298.6 s (final rerun after the last code change) |

### The four failures

1. `tests/test_detection.py::test_package_has_no_network_or_ai_imports` —
   known pre-existing `run_liveness.py: socket` audit failure.
2. `tests/test_real_drawing_verkis_regression.py::test_merged_ocr_verkis_label_recovers_project_metadata` —
   known pre-existing OCR title-block identity failure
   (`single_admitted_candidate` policy).
3. `tests/test_real_drawing_verkis_regression.py::test_rotated_ocr_verkis_rows_use_mirrored_reading_frame` —
   known pre-existing OCR title-block identity failure.
4. `tests/test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage` —
   pre-existing adaptive-plan limitation downgrade. Suppressing
   `plan_limitations_for_contract` restores the test's expected
   `analyzed_with_no_reportable_findings`; R-J1's own coverage is
   `not_applicable` in that fixture and adds no limitation. This is **not** a
   CR7 regression.

No failure was concealed or reclassified as a pass. The single-process full
suite remains risky because of the known CPython access violation; the isolated
per-file result is what is claimed.

## 3. Real-source execution evidence

### 116-sheet structural collection

- 116/116 pages extracted and indexed; 3,279 annotation rows; 2,561 supported.
- **114 qualified chains, 25 sheets, 85 views, segments 2–6, scales 1:10/1:20/1:50.**
- **113 exact + 1 within rounding + 0 disagreements + 0 R-J1 findings.**
- 389 no-overall refusals and 31 competing-partition refusals.
- Coverage `completed`; contract 1.45.0; assistant named the check.
- Management report 5 pages; detailed report 97 pages.
- R-J1 direct 0.250 s; full detection 1.307 s vs 0.861 s without R-J1.

### 17184 archive collection

- 91 pages; 3,463 annotation rows; 1,485 supported; 57 printed identities.
- **20 qualified chains, 6 sheets, segments 2/3/5, scales 1:5/1:10/1:20/1:50.**
- **20 exact + 0 disagreements + 0 R-J1 findings.**
- 196 no-overall refusals and 2 competing-partition refusals.
- Extraction 6.74 s; index 26.11 s; full detection 1.33 s; R-J1 direct 0.127 s.
- The archive's pre-existing 1,032 duplicate-identifier findings are unrelated to
  CR7; no existing finding was altered by R-J1.

### Visual confirmation

Five representative real chains across the two projects were rendered with
segment boxes and an overall box and visually inspected. Each inspected positive
chain was a genuine consecutive dimension string whose printed segments summed
to the printed overall. A nearby competing `5 × 1100` string was correctly not
selected because it had no matching overall. Client drawing crops were not
committed.

## 4. Discrepancy path

The only different-value proof is a synthetic real PDF built through the normal
extraction/index/detection path:

- segments `300 + 200 + 300 = 800`;
- overall drawn over the exact 800 mm union, printed `810` (1.25 % scale error,
  inside the 2 % dimension admission);
- one persisted R-J1 inquiry, severity `inquiry`, 4 evidence anchors
  (3 × `chain_segment` + 1 × `chain_overall`);
- coverage reports 1 disagreement; the detailed PDF contains the full finding;
  the management PDF contains the chain coverage and finding title; both PDFs
  say the difference is not a confirmed defect;
- the assistant overview reports the arithmetic difference as an investigation
  item, not a defect.

No real arithmetic disagreement was found. Gate C is therefore proven at the
production boundary but not demonstrated on a real defect.

## 5. Preservation and release state

- No `schema` change; schema v18.
- `INDEX_RULE_VERSION` unchanged at 2.9.12; no re-index obligation.
- No comparator, provider, OCR-model, VLM, scheduler, bridge, installer or
  installed-data change.
- `RULE_SET_VERSION` 3.6.0; `CONTRACT_VERSION` 1.45.0; `COVERAGE_VERSION` 1.14.0;
  `REPORT_VERSION` 1.5.19; `ASSISTANT_VERSION` 1.3.7;
  `DIMENSION_CHAIN_VERSION` 1.0.0.
- Phase 5H/5I registry re-baselined through the logged mechanism; 59/59 integrity
  tests pass.
- MAIN 0.9.5, PILOT 0.5.3, accepted USB artifacts, installed user data and the
  preserved real runs were not modified.
- No stage, commit, push, tag or release was performed. The external source
  checkpoint remains at `C:\Users\goe\Build\_checkpoints\cr7-source-20261109\`.

## 6. Not verified

- Native Tauri/WebView2 Results screen rendering of the new coverage rows
  (**NOT VERIFIED**).
- Installed/frozen GUI, installer, upgrade, native Save As, release and
  distribution (**NOT VERIFIED; not in CR7 scope**).
- Rust integration (**not affected; not run**).
- A 200-sheet workload (**not attempted**).
- A real arithmetic disagreement, a cross-office producer, or a truly held-out
  drawing family (**not available**).

## 7. Remaining limitations

- The check is arithmetic, not physical-design verification. It never says which
  printed value is correct.
- OCR-origin and raster dimension geometry are excluded.
- A difference inside the documented integer-mm rounding allowance is treated as
  consistent and produces no finding.
- Competing partitions and inexact overall endpoints are refused; some valid
  relationships may be missed.
- Two projects only; no claim of universal multi-discipline coverage.
- The native Results GUI remains the only integration surface not exercised.

## 8. Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

Gate H is **PARTIAL** only because the native Results GUI was not exercised;
the engine contract, coverage projection, evidence anchors, both PDF kinds and
the deterministic assistant were verified. All engineering-capability,
real-source, discrepancy-sensitivity, bulk and preservation gates pass on the
evidence recorded here.
