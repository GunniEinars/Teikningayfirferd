# CONSTRUCTION REVIEW-1 — Real-world evaluation

## 1. Collections and provenance

| Collection | Role | Blindness | Pages | Evidence |
|---|---|---|---|---|
| Project **17184**, 44-sheet reference | primary real benchmark | previously inspected (non-blind) | 44 | preserved isolated run `run-20261108-141500-e3853ee4`, disposable copy under `%TEMP%\kilo` |
| `generalization-1 / case-USK24030047` | independent real family, non-grid | previously inspected (non-blind) | 20 | re-indexed with current source in an isolated disposable root |
| `generalization-1` 19-family corpus | broader regression | previously inspected | 469 | **not fully re-indexed in this slice**; baseline records only |
| Any untouched, unseen real collection | blind generalization | — | — | **not available in this environment** |

The 44-sheet and `case-USK24030047` evidence is sanitized: only counts, identifiers,
values and provenance are recorded in `snapshots/construction_review_1/evaluation.json`.
No drawing content is committed.

No provider, cloud, OCR model, installer, MAIN data, PILOT data or USB artifact was
touched during evaluation.

## 2. Drawing-set understanding (Gate A)

Project 17184 (current integrated run):

| Measure | Value |
|---|---|
| pages | 44 |
| resolved drawing identities | 44 / 44 |
| drawing views | 293 |
| dimension annotations | 2,983 |
| supported annotations | 1,485 |
| A/B/C/D/E stage rows | 385 / 446 / 1,266 / 809 / 77 |
| admitted grid-axis-span subjects | 75 |
| printed references | 744 |
| callout markers | 494 |
| relationship edges | 2,142 |

`case-USK24030047` (current source):

| Measure | Value |
|---|---|
| pages | 20 |
| identities | 20 |
| views | 36 |
| annotations | 248 |
| supported | 43 |
| stage D / E rows | 41 / 2 |
| admitted grid-axis-span subjects | 0 |
| references / markers / edges | 5 / 5 / 45 |

Classification and inventory are **preserved**, not changed, by this slice. The
slice adds no new discipline/type classifier and makes no new classification claim.

## 3. Relationship improvements (Gate B)

### 3.1 Before the slice

Project 17184 comparison report (v1.15.0):

* 25 page pairs considered, 13 admitted, 13 equal, 0 different.
* 108 related page pairs with no admitted subject pair.
* 75 admitted grid-axis subjects present but **invisible to the comparator**.
* CORE-Q12 confirmed 2 grid systems, read-only.

### 3.2 After the slice

Project 17184 comparison report (v1.16.0):

| Measure | Value |
|---|---|
| CORE-Q12 confirmed systems | 2 |
| confirmed page pairs | 2 |
| value-independent axis pairs matched | 5 |
| admitted grid comparisons | 5 |
| equal grid comparisons | 5 |
| different grid comparisons | 0 |
| incompatible grid comparisons | 0 |
| refused grid candidates | 0 |
| grid findings created | 0 |
| current comparisons in the run | **18** (13 type-level + 5 grid) |
| distinct current value claims | **10** (5 previous + 5 grid axis pairs) |

The 5 matched grid spans are:

| Axis pair | Orientation | Printed value (both pages) | Measured line span (mm) |
|---|---|---|---|
| A10–A11 | H | 7,400 mm | 7,400.793 |
| A10–A9 | H | 5,820 mm | 5,820.622 / 5,820.624 |
| A11–A12 | H | 7,580 mm | — |
| A12–A13 | H | 7,580 mm | — |
| A13–A14 | H | 7,400 mm | — |

Each record is persisted as `comparison_pipeline="v1_grid_correspondence"`,
`scope="cross_page_grid_system"`, with `value_independent_identity=true`,
`physical_instance_identity=false` and `attribution_consistent=true`.

### 3.3 Refusals and gaps

* 0 grid candidates were refused on this collection.
* 70 of the 75 admitted grid subjects were **not** compared because no confirmed
  cross-page correspondence covers their axis pair.
* 108 related page pairs still have no admitted subject pair.
* The 191 drawing-set review occurrences (158 target-view not located, 33 source
  view unresolved) are unchanged; they remain coverage/ambiguity records, not
  construction errors.

### 3.4 `case-USK24030047` (non-grid control)

The grid pass returned `not_applicable` (`no_admitted_grid_axis_span_subjects`).
No grid comparison was created and coverage stayed complete. The existing 2 stage-E
subjects and 2 region/assembly correspondences are preserved. This is the
fail-closed non-grid behaviour: the slice adds nothing and downgrades nothing.

## 4. Engineering usefulness (Gate C)

New valid engineering outcome: **5 cross-page type-level grid-axis-span comparisons
inside 2 independently confirmed grid systems**, each with two-sided evidence,
recorded scale, measured line span and exact page coordinates.

This satisfies “additional valid comparisons” and “grid-spacing consistency where
correspondence is independently justified”.

It does **not** demonstrate a new discrepancy. The confirmed correspondence rule
requires the shared spans to agree within 0.1 %, so these five comparisons are
expected to be equalities. They are a correspondence verification, not a
discrepancy detector. No finding is manufactured. No different value was observed.

## 5. Correctness and false-positive review (Gate D)

* The adapter selects by value-independent axis pair, never by the printed value.
  A unit test admits a pair whose two values differ, proving the selection is not
  value-dependent.
* Two different readings for one axis pair on one page are refused.
* A non-confirmed correspondence, a non-mm unit, a non-native value, a missing
  scale agreement and an axis pair outside the shared interval are refused.
* A refused candidate keeps coverage partial via
  `grid_correspondence_engineering_gap`; it never becomes a finding.
* The real 44-sheet run produced 0 different, 0 incompatible, 0 refused, 0 grid
  findings. No false subject match or unsupported comparison was observed.
* Existing 13 type-level comparisons and the single stored R-H1 inquiry are
  unchanged in content.

## 6. Bulk performance (Gate E)

Measured on the same machine, same isolated database copies:

| Collection | Comparison pass before | Comparison pass after | Increment |
|---|---|---|---|
| Project 17184 (44 pages) | 373.99 ms | 2,880.68 ms | **+2,506.69 ms** |
| `case-USK24030047` (20 pages) | 31.92 ms | 69.63 ms | **+37.71 ms** (not applicable path) |

* The 20-page non-grid case pays only the cheap subject-availability check.
* The 44-page grid case pays the CORE-Q12 classification cost (~57 ms/page).
  A 200-page grid-heavy set is projected at roughly 11–12 s for this pass; this is
  a projection, **not a measured 200-sheet result**.
* Candidate page pairs are restricted to the reconciled relationship graph; there
  is no all-pairs comparison.
* No new indexing, OCR, provider or network work is performed.
* The pass is idempotent: the durable comparison identity includes the adapter
  version, CORE-Q12 version, system id, axis pair and both scale denominators, so a
  repeat does not create a duplicate record.

## 7. Production integration (Gate F)

Verified in the production source path:

* **Persistence**: 5 rows in `visual_comparisons`, pipeline
  `v1_grid_correspondence`, with full provenance. The 13 previous rows are
  preserved in the database history (31 rows across two visual runs).
* **Review contract**: `contract["native_dimension_comparison"]` exposes the grid
  block; `contract_version` 1.40.0; `analysis_coverage.limitations` includes the
  truthful grid limitation.
* **Reports**: both kinds built from the integrated run. Detailed report 36 pages
  (with evidence) contains the grid comparison row and the three coverage rows;
  management report 5 pages contains the grid sentence and the correct
  18-record / 10-distinct-claim counts.
* **Assistant**: `answer_question` reports 18 current comparisons, 10 distinct
  value subjects, and explains that 5 of 75 grid subjects were compared inside 2
  confirmed correspondences while the rest are not.
* **Results**: `npm run typecheck` passed; the comparison “why” disclosure now
  shows the grid system/pair/equality/refusal rows. The native Tauri/WebView2 UI was
  **not exercised** in this session.

## 8. Tests

| Suite | Result |
|---|---|
| New CR1 unit tests | 9 passed, 1 skipped (real-DB opt-in) |
| CR1 real 44-sheet integration (`BIM_CR1_REAL_DB`) | **1 passed** |
| Comparison/contract/assistant/report focused set | 218 passed, 1 pre-existing failure |
| Assistant + CR1 | 62 passed, 1 skipped |
| Contract + CORE-Q12 | 100 passed, 1 skipped |
| Phase 5H/5I, offline Core 2, bulk review | 58 passed |
| Rust | 177 unit + 3 integration passed, 1 ignored |
| Desktop typecheck | passed |
| Desktop layout | 146/146 passed |
| Desktop analysis / analysis-copy / assistant-context | 5 states / 11 exact strings / context contract passed |
| Packaging qualification / toolchain / workspace / release-publish | all passed |

Pre-existing failure (proven independent of this slice):

`test_stage4b2r_remediation::test_inapplicable_pairs_do_not_downgrade_completed_coverage`.
The failure is `overall_status == partially_analyzed`, forced by the ADAPTIVE
ENGINE-1 plan limitation in `extra_limitations` (`plan_limitations_for_contract`).
Disabling the new grid-limitation helper at runtime reproduces the same failure, so
the cause is not this slice. The native comparison assertions in the same test pass.

The single-process full Python suite was not run (the repository records a known
long-lived CPython access-violation limitation). The isolated per-file runner was
used for focused coverage only.

## 9. Remaining limitations

1. **No blind real collection was available.** The 44-sheet and 19-family corpora
   are previously inspected; results are not blind generalization evidence.
2. **The 19-family corpus was not fully re-indexed.** Only
   `case-USK24030047` was re-run with current source.
3. **The new comparisons are equalities.** The confirmed correspondence gate
   requires agreeing spans, so this slice cannot discover a grid discrepancy. It is
   a verified correspondence, not a defect detector.
4. **70 of 75 grid subjects remain uncompared**, and 108 related page pairs still
   lack a subject pair.
5. **No plan/section/detail, cross-discipline or physical-instance correspondence**
   was established.
6. **No 200-sheet measurement** was performed; the runtime figure is a projection.
7. **The Results UI was not exercised natively**; only typecheck, layout contract
   and the production contract/PDF/assistant were verified.
8. **A refused grid candidate would make coverage partial** but would not create a
   finding; no real refusal was observed to exercise that path end-to-end.
