# CONSTRUCTION REVIEW-13 — IMPLEMENTATION AND TESTING

**Date:** 2026-11-09
**Purpose:** record the bounded source correction, its rationale, and the tests
actually executed.
**Status:** implementer's self-assessment; not independent review or release
certification.

---

## 1. Files changed

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/native_dimension_comparison.py` | Compute the admitted annotation subjects and their graph-derived shared-section relationship before the grid pass; pass it as `independent_shared_section`; remove the duplicate later subject computation |
| `bim_review_engine/bim_engine/grid_subject_comparison.py` | Add `_merge_independent_shared_section`; accept optional `independent_shared_section` in `find_grid_subject_correspondences` and merge it with the persisted relationship evidence |
| `bim_review_engine/tests/test_construction_review_1_grid_correspondence.py` | Add a merge-helper unit test and an opt-in real-DB first-pass regression test |

No change was made to the comparator, qualification gates, schema, index rule,
rule set, contract/coverage/report/assistant versions, provider, OCR/VLM,
scheduler, bridge, Rust, frontend or installed data.

## 2. Why no version bump

The correction changes **when** the grid pass sees an independent relationship
that the same invocation already derives; it does not change which comparisons
are admitted on a complete pass. On the 44-sheet reference, the accepted CR1/CR2
result (2 confirmed systems, 5 grid comparisons) is unchanged; it is now produced
by the **first** pass instead of only a repeated pass.

Consequences:

- Historical comparison rows remain valid and are not rewritten.
- A database produced by the old first pass (13 rows) is corrected by a re-run
  that adds the 5 grid rows; a database that already contains all 18 rows
  deduplicates to 18.
- The comparison input digest includes the grid result, so a run that now
  includes grid rows naturally receives a new comparison container. The old
  container remains as history.

A version bump would mark every historical comparison stale and would not
describe a changed rule. It was deliberately avoided.

## 3. Correctness properties preserved

- The candidate relationship is derived from the **reconciled drawing-reference
  graph**, not from a printed value.
- Only a `shared_section_reference_context` basis from an **admitted annotation
  subject** is passed; mentions, page-level relations and unadmitted pairs are
  not.
- The grid correspondence still independently requires the CORE-Q12 gates:
  shared contiguous axes, native grid lines, agreeing scale-normalised spacings,
  coordinate progression, native text/title-block identity, source freshness,
  project/discipline agreement and an existing independent relationship.
- A page with two different readings for one axis pair, a non-mm unit, a
  non-native value, a missing scale or an axis pair outside the shared interval
  is still refused.
- No finding is created from a refusal; a different grid value is an advisory
  inquiry, not a confirmed defect.
- The pass is bounded to admitted subject relationships; it is not an all-pairs
  comparison.

## 4. Runtime proof

### 4.1 Path A — engine comparison directly

On a disposable 44-sheet database after the fixed first pass:
`run_native_dimension_comparison` reported 13 type-level + 5 grid admitted, and
a repeat inserted **0** and deduplicated **18** (no duplicate rows).

### 4.2 Path B — normal application comparison boundary

The bridge command

```
python desktop/bridge/bim_bridge.py pipeline \
  --data-dir <disposable> --run-id <run> --step detect \
  --offline-full-review --native-dimension-comparison
```

on a freshly extracted/indexed 44-sheet collection produced:

- 13 type-level comparisons + 5 grid comparisons = **18 inserted**;
- grid: 2 systems, 2 page pairs, 5 axis pairs, 5 equal, 0 refused;
- contract: `current_count=18`, `stale_count=0`, `distinct_current_claims=10`,
  `by_current_scope={type_level:13, cross_page_grid_system:5}`;
- engineering coverage **partial**, truthfully: 4 project-identity conflicts,
  60 withheld grid-axis classifications, 50 unresolved/ambiguous references and
  198 unapproved dimension chains; the comparison report names the
  project-property gap specifically.

### 4.3 Counterfactual — pre-fix behaviour

On a fresh copy with all comparison rows removed and the independent
shared-section evidence suppressed, the comparison inserted **13** and reported
`grid_correspondence_status=not_applicable`, `systems_confirmed=0`,
`pairs_admitted=0`. This is the defect the regression test guards.

### 4.4 Review contract and reports

The current contract exposes 18 current comparisons, 0 stale, 10 claims, 0
different. `findings` table 2 + `visual_findings` 4; contract findings 6, issue
groups 6. The native comparison report carries the grid fields, and the existing
coverage/limitation wording correctly says the review is partial, listing the
project-identity conflicts alongside the withheld grid subjects, unresolved
references and unapproved chains. No new report shape was introduced.

### 4.5 Performance

The comparison pass on the 44-page disposable run took **4.45 s** (grid
candidates considered: 5). This is consistent with the existing comparison cost;
the correction reuses already-computed subject/graph evidence and adds no
all-pairs scan, provider call, OCR inference or second pipeline. A 200-sheet
grid-heavy workload was **not measured** and is not claimed.

## 5. Tests actually executed

| Suite | Command | Result |
|---|---|---|
| CR1 grid unit + real-DB regression | `pytest tests/test_construction_review_1_grid_correspondence.py -q` with `BIM_CR1_REAL_DB=<disposable 44-sheet db>` | **12 passed** |
| Grid/comparison/Q10/Q12/stage4b2 | focused 9-file pytest run | **199 passed, 3 skipped, 1 known baseline** (`test_stage4b2r_remediation::test_inapplicable_pairs_do_not_downgrade_completed_coverage`) |
| Full review + CORE 3A/3B | focused 8-file pytest run | **100 passed** |
| Contracts/reports/assistant/CR4–CR12 | focused 15-file pytest run | **210 passed, 3 skipped** |
| Detection/rules/tagged chains/Q1/Q8 | focused 5-file pytest run | **77 passed, 1 known baseline** (`run_liveness.py: socket`) |
| Desktop typecheck | `npm run typecheck` | pass |
| Rust | `cargo test --quiet` | **177 unit + 3 integration passed, 1 ignored** |
| Packaging contracts | `workspace_paths.tests.ps1`, `installer_hooks.tests.ps1` | pass |

Both observed failures are the documented historical baselines listed in CR9,
CR10 and CR12. No previously unseen failure was observed in the focused suites.
The counts in the table are per run; the CR1 file appears both in its dedicated
12-test run and inside the 9-file run, so they are not summed into one headline
number.

**Disclosed superseded opt-in expectation.** When the optional
`BIM_CR2_REAL_DB` test is pointed at a **current** 44-sheet database, its grid
assertions pass (2 systems, 5 pairs, 5 equal, 0 refused, value-independent
qualification), but its older `engineering_complete is True` and
`findings count == 1` expectations fail. Those expectations predate CR3's
project-property pass (4 project-identity conflicts on `C50.001/.101/.102/.103`
make engineering coverage partial) and the later R-D1/R-H1 findings. This is a
superseded historical opt-in expectation, **not a CR13 regression**; the test is
not part of the default suite and was left unchanged rather than rewritten as
part of this slice. The CR13 regression evidence is the CR1 real-DB first-pass
test.

The isolated full Python suite was also run to completion:
**272 files, 3,201 passed, 14 skipped, 4 known baseline failures, 0 errors /
crashes / timeouts** (see §6). No previously unseen failure occurred.

## 6. Full isolated suite

The full per-file isolated suite was executed on the final tree with
`python tools/run_suite_isolated.py --json %TEMP%\kilo\cr13-suite-isolated.json
--timeout 600` (1,557.1 s); the result is preserved at
`snapshots/construction_review_13/suite-isolated.json`. Result:

| Measure | Result |
|---|---:|
| Files | 272 |
| Passed | **3,201** |
| Skipped | **14** |
| Failed | **4** |
| Errors | 0 |
| Crashed files | 0 |
| Timed-out files | 0 |

The four failures are exactly the documented historical baselines, with no
previously unseen failure:

1. `tests/test_detection.py::test_package_has_no_network_or_ai_imports`
   (`run_liveness.py: socket` audit baseline).
2. `tests/test_real_drawing_verkis_regression.py::test_merged_ocr_verkis_label_recovers_project_metadata`
   (OCR title-block identity baseline).
3. `tests/test_real_drawing_verkis_regression.py::test_rotated_ocr_verkis_rows_use_mirrored_reading_frame`
   (OCR title-block identity baseline).
4. `tests/test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
   (known coverage expectation baseline).

The CR12 baseline was 3,200 passed / 13 skipped / 4 failed; CR13 adds the new
merge unit test (+1 passed) and the new opt-in real-DB test (+1 skipped). The
5 OCR/real/installer files that collect no tests in the non-OCR environment are
recorded as `exit=5` (no tests), not as passes. The single-process suite was not
run; the known long-lived CPython access-violation risk is unchanged.

## 7. Native GUI and installed boundaries

- The change is in the Python comparison engine; the Rust shell and frontend
  were not changed. Desktop typecheck and Rust tests pass.
- The actual Tauri/WebView2 GUI was **not** re-exercised for CR13. The Results,
  PDF and assistant projections consume the same review contract, and the
  CR13 runtime proof is at the production bridge/contract boundary. Native GUI
  acceptance remains **NOT VERIFIED** for this slice.
- MAIN 0.9.5, PILOT 0.5.3, the USB artifact, installed databases and source
  drawings were not touched.

## 8. Limitations

- The adaptive plan does not enumerate the grid capability as a `v1_*` check;
  the native comparison report is the authoritative execution record for grid.
  This is documented, not silently treated as absence of the capability.
- A persisted grid comparison records the confirmed system id, axis pair and
  `correspondence_basis`; the detailed shared-section relationship remains in
  the CORE-Q12 projection rather than being duplicated inside the comparison
  JSON. Duplicating it would change the deterministic comparison identity and
  is deliberately avoided.
- The 44-sheet real collection is non-blind development data.
- No 200-sheet benchmark, installed/frozen GUI, native Save As or independent
  review was performed in CR13.
- The unresolved long-lived CPython access-violation risk is unchanged; the
  isolated per-file runner is used to avoid claiming a single-process pass.
