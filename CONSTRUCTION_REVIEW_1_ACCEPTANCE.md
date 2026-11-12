# CONSTRUCTION REVIEW-1 — Acceptance

## 1. Gate-by-gate decision

| Gate | Decision | Evidence |
|---|---|---|
| **A — Drawing-set understanding** | **PASS (preserved)** | 44/44 identities, 293 views, 2,983 annotations and 75 admitted grid subjects on project 17184; 20/20 identities, 36 views, 248 annotations on `case-USK24030047`. No classifier was changed, so this is preservation, not improvement. |
| **B — Cross-drawing relationships** | **PASS (bounded)** | A reusable, versioned adapter turns a CORE-Q12 confirmed grid-system correspondence into a value-independent cross-page subject correspondence and executes in normal full analysis. 2 confirmed systems → 5 admitted axis-pair comparisons. |
| **C — Engineering usefulness** | **PARTIAL** | 5 additional valid type-level comparisons were admitted (13 → 18 current comparisons; 5 → 10 distinct value claims). All are equalities. No new discrepancy, no new finding and no previously blocked non-grid check was enabled. |
| **D — Correctness** | **PASS (bounded)** | Value-independent identity, confirmed-only gate, five explicit refusal classes, no finding from a refusal, 0 different / 0 refused / 0 grid findings on the real run. 9 unit tests plus a real-DB integration test. |
| **E — Bulk operation** | **PASS (with projection limit)** | 44-sheet real collection: +2.51 s comparison pass (374 → 2,881 ms). 20-page non-grid case: +38 ms. Candidate pairs bounded to the relationship graph; no all-pairs scan; no new indexing/OCR/provider work. A 200-sheet run is projected (~11–12 s), not measured. |
| **F — Integration** | **PARTIAL** | Persistence, review contract, both PDF kinds and the deterministic assistant verified from the integrated run. Desktop typecheck/layout and the new Results rows pass. The native Tauri/WebView2 Results view was not exercised. |
| **G — Preservation** | **PASS (source and data)** | The 13 existing type-level comparisons are preserved as durable history; a re-run creates 18 current rows; the stored R-H1 inquiry is unchanged; human review, MAIN 0.9.5, PILOT 0.5.3, the USB release and installed databases were not touched. |

## 2. Status vocabulary

### PROVEN FROM SOURCE

* The existing comparison path could not consume persisted grid-axis-span subjects.
* CORE-Q12 confirmed 2 grid systems on the 44-sheet reference.
* ADAPTIVE ENGINE-2A admitted 75 page-scoped grid subjects on that collection.
* The new adapter is the only bridge between those two persisted layers.
* No comparator, schema, planner, provider, OCR or scheduler path changed.

### IMPLEMENTED

* `grid_subject_comparison.py` (adapter, refusals, digest, report).
* `_run_grid_correspondence_pass` inside the existing comparison pass.
* `grid_correspondence` provenance in `_comparison_record`.
* comparison/report/contract/coverage/PDF/assistant/Results projections.
* versioned contracts (see the implementation document).

### VERIFIED AT RUNTIME

* Real 44-sheet integration through `run_native_dimension_comparison`:
  2 confirmed systems, 5 admitted comparisons, 5 equalities, 0 different,
  0 refused, 0 findings, engineering coverage complete.
* Real `case-USK24030047`: grid status `not_applicable`, 0 comparisons, coverage
  complete, no regression.
* Both PDF reports built from the integrated run; grid rows/sentence present.
* The deterministic assistant reports 18 current comparisons / 10 distinct value
  claims and truthful grid wording.
* 9 new unit tests and the real-DB integration test pass.
* Focused Python, contract, Phase 5H/5I, offline Core 2, bulk review, Rust and
  desktop suites pass (one proven pre-existing failure, see §3).

### PARTIAL

* Only equalities were produced; no discrepancy detection is demonstrated.
* The native Results UI was not exercised.
* The 200-sheet runtime is projected, not measured.
* The 19-family corpus was not fully re-indexed.
* Cross-discipline / plan-section / physical-instance correspondence is not achieved.

### NOT VERIFIED

* Installed/frozen GUI, native Save As, installer packaging, MAIN/PILOT/USB data.
* A blind, previously unseen real collection.
* A real refused grid candidate end-to-end.

### UNSUPPORTED

* Structural safety, plumbing, electrical, HVAC or fire-engineering checks.
* Any claim that an equal grid span proves a construction design is correct.
* Any claim that a grid span is the same physical grid line or instance.

## 3. Pre-existing failure

`test_stage4b2r_remediation::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
fails because `outcome.analysis_coverage["overall_status"]` is `partially_analyzed`.
The cause is the ADAPTIVE ENGINE-1 plan limitation added to `extra_limitations`
(`plan_limitations_for_contract`), which forces partial coverage. Monkeypatching
`_grid_correspondence_coverage_limitations` to return `()` reproduces the same
failure, proving the new slice is not the cause. The test’s native comparison
assertions (`pairs_refused == 0`, `engineering_complete is True`) pass.

## 4. Test record

| Suite | Result |
|---|---|
| New CR1 tests | 9 passed, 1 skipped (real-DB opt-in) |
| CR1 real 44-sheet integration | 1 passed |
| Comparison/contract/assistant/report focused set | 218 passed, 1 pre-existing failure |
| Assistant + CR1 | 62 passed, 1 skipped |
| Contract + CORE-Q12 | 100 passed, 1 skipped |
| Phase 5H/5I + offline Core 2 + bulk review | 58 passed |
| Rust | 177 unit + 3 integration passed, 1 ignored |
| Desktop typecheck | passed |
| Desktop layout | 146/146 |
| Desktop analysis / copy / assistant-context | passed |
| Packaging qualification / toolchain / workspace / release-publish | passed |

The full single-process Python suite was not run (known CPython access-violation
limitation recorded in `WP7R_RELEASE_BLOCKER_CLOSURE_RESULT.md`).

## 5. Acceptance decision

**PARTIAL.**

A genuinely new, reusable, value-independent cross-drawing relationship
qualification is implemented and executes in the normal full analysis path, and it
produces five valid additional engineering comparisons with exact two-sided
evidence. The broader CONSTRUCTION REVIEW-1 objective — robust subject-level
correspondence across disciplines, plans, sections and details — is **not** proven.
No new discrepancy was discovered, and the five new comparisons are equalities by
construction of the correspondence gate.

This is an honest partial advance, not broad engineering-review success.

## 6. Git status

No commit, push, tag, installer, release or installed-data change was made. The
working tree contains this slice plus the pre-existing uncommitted ADAPTIVE
ENGINE-2A work and the earlier working-tree modifications. The new files are:

* `CONSTRUCTION_REVIEW_1_ARCHITECTURE.md`
* `CONSTRUCTION_REVIEW_1_IMPLEMENTATION.md`
* `CONSTRUCTION_REVIEW_1_REAL_WORLD_EVALUATION.md`
* `CONSTRUCTION_REVIEW_1_ACCEPTANCE.md`
* `bim_review_engine/bim_engine/grid_subject_comparison.py`
* `bim_review_engine/tests/test_construction_review_1_grid_correspondence.py`
* `snapshots/construction_review_1/evaluation.json`
