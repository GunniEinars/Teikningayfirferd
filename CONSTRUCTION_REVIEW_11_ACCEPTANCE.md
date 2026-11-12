# CONSTRUCTION REVIEW-11 — acceptance

**Status:** implemented in source, uncommitted, unreleased, not independently
reviewed. **Date:** 2026-11-09.

## Verdict

**PARTIAL.** A legitimate, bounded, real-source engineering-property check
exists and runs in normal analysis. It compares the same door/window type's
width/height across independent views only when the measurement basis is the
same. The real collection supports 10 such comparisons (all consistent) and
explicitly refuses the fabrication↔hole 20 mm relationship because no
documented transformation exists.

The schedule↔elevation property comparison remains **blocked by source
evidence** (no prescribed conversion), and the native Tauri/WebView2 GUI was not
verified for this slice. A complete post-fix full-suite pass is not claimed.

> **CR12 correction (2026-11-09).** The historical “10 same-basis comparisons”
> below are **10 raw observation pairs**, not 10 independent engineering
> claims. On the preserved real run, 6 pairs were the same page's 1:50 and 1:100
> cohorts and the other 4 pairs represented only 2 cross-page claims counted
> twice. CR12 corrects R-J4 so a page is not two independent views: the current
> result is **2 completed checks / 2 distinct claims** (2 consistent, 0
> different), with **12 collapsed duplicate readings**, **8 raw basis refusal
> pairs** and **4 distinct incompatible-basis claims**. A production-path
> two-scale fixture produced 4 false findings before the correction and 0 after.
> The historical gate values and “final report” table below remain as recorded;
> read them with this correction. CR12 also verified the native GUI, which CR11
> did not. See `CONSTRUCTION_REVIEW_12_INTEGRATION_EVALUATION.md`.

## Phase A — targeted CR10 review

Two confirmed CR10 defects were corrected and covered by focused tests:

1. A title containing the words door and window but no schedule cue (for example
   an elevation `HURDIR OG GLUGGAR A SUDURHLID`) was classified as a schedule.
   `_is_schedule_title` now requires a schedule cue in addition to a door/window
   word.
2. When two projects shared a drawing-number series, an undefined occurrence
   could take its evidence schedule from the first series match, not the
   occurrence's printed project. The finding now selects the schedule matching
   the occurrence's project (falling back only to an unprojected schedule), and
   the group key includes both project scopes.

`OPENING_SCHEDULE_VERSION` is 1.0.1. The CR10 test expectation was updated for
this intentional version change.

Remaining documented CR10 limitations (not new defects): when no printed project
number exists, multiple same-series schedules cannot be distinguished from
complementary schedule sheets, and independent drawing revisions are not
chronologically ordered. R-J3 does not invent a chronology; CR3B owns
same-drawing revision comparison.

## Gate results

| Gate | Result | Evidence |
|---|---|---|
| A — Source evidence | **PASS (bounded)** | Real `GATMÁL` hole readings for H1/H2/H3 at 1:50 and 1:100; 10 same-basis property comparisons. Schedule↔hole conversion remains unavailable. |
| B — Property semantics | **PASS** | Fabrication and hole bases are distinct; no cross-basis comparison; 20 mm not treated as tolerance. |
| C — Value-independent correspondence | **PASS** | Type mark + native closed rectangle + native text + declared scale; values never select the correspondence. Synthetic equal-value/unrelated/project tests refuse. |
| D — Engineering review | **PASS** | R-J4 executed in the real production detection pass (15 rules); 10 completed real comparisons. |
| E — Discrepancy sensitivity | **PASS** | A production-path synthetic same-basis 1020 vs 1120 difference created one advisory `opening_property_consistency` inquiry with two-sided evidence. No real different value was found. |
| F — False-positive protection | **PASS** | Fabrication↔hole refused; equal cross-basis values refused; unrelated H/G types with equal values not compared; different projects not compared; changed source bytes refused; G7 5100 implausible candidate refused. |
| G — Bulk reliability | **PASS (bounded)** | Deterministic, read-only, bounded to schedule/`GATMÁL` pages; source SHA-256 checked; detection 4.8 s on the 25-file run; rerun keeps one finding. |
| H — Professional integration | **PARTIAL** | Results coverage rows, contract coverage, management PDF (5 pages), detailed PDF (8 pages) and deterministic assistant verified. Native GUI not verified. |
| I — Preservation | **PASS** | No schema, comparator, `visual_comparisons`, finding lifecycle or installed-data change. CR1–CR10 tests pass; R-J3 corrections are additive and tested. |
| J — Testing integrity | **PARTIAL** | Focused suites measured after the final edits (`144 passed, 2 skipped, 1 known baseline`; final quick regression `71 passed, 1 skipped`). The isolated full suite was stopped after 28 files (no failures in those files) and is **not** a full-suite pass. Known baseline `run_liveness.py: socket` remains. |
| K — Native application | **PARTIAL / limitation** | The source Tauri/WebView2 application was **not** exercised for CR11. Contract/PDF/assistant only. |
| L — Documentation synchronization | **PASS after this file set** | Scope, implementation, real-world and acceptance records created; AGENTS/CHANGELOG/TESTING/ARCHITECTURE updated. |

## Tests actually run

* `tests/test_construction_review_11_opening_property.py` — 11 passed, 1
  skipped (opt-in real-corpus test without the environment variable); the
  opt-in real-corpus test itself passed 1/1 against the isolated persisted run.
* `tests/test_construction_review_10_opening_schedule.py` — 14 passed, 1
  skipped after the Phase A corrections.
* Focused CR11/CR10/assistant/report/contract/foundation/Q7 suite — 157 passed,
  3 skipped.
* Final focused run after the last assistant/rule edits — **144 passed, 2
  skipped, 1 known baseline failure** (`test_detection.py::
  test_package_has_no_network_or_ai_imports` on `run_liveness.py: socket`).
* Real production run — 25 files, 75 pages; R-J4 coverage:
  33 observations, 10 completed, 10 consistent, 0 different, 16 raw
  fabrication/hole refusal pairs (4 distinct type/property claims), 0 R-J4
  findings; 3 pages evaluated/applicable (schedule + two `GATMÁL` sheets).
* Final quick regression after the category-label and assistant edits — **71
  passed, 1 skipped** (`test_construction_review_11`, report consistency,
  assistant).
* Frontend `npm run typecheck` passed; `npm run test:layout` passed 146/146.
* Rust was not changed and was not re-run for this slice.

Known pre-existing/non-CR11 baseline: `test_detection.py::
test_package_has_no_network_or_ai_imports` fails on `run_liveness.py: socket`;
it is unrelated and was not weakened.

The isolated per-file full suite was started (`tools/run_suite_isolated.py`).
It was stopped after 28 files because the available window was exhausted; the
first 28 files had no failures, but this is **not a full-suite pass** and is not
reported as one. Known baseline failures remain visible. Re-run the isolated
suite to completion before any release claim.

## What is proven, implemented and not verified

**Proven (real source):**

* the schedule prints a fabrication basis and the elevation sheets print a hole
  basis;
* the observed 20 mm difference is real for H1/H2 width and height;
* no printed document prescribes a 20 mm conversion;
* 10 same-basis comparisons of the same type are consistent.

**Implemented:**

* R-J4 and its detector, evidence model, refusals, finding lifecycle and
  coverage/PDF/assistant projection;
* Phase A corrections to R-J3 (schedule cue, project-scoped evidence/group key).

**Not verified:**

* native GUI Results/PDF/assistant navigation on this exact slice;
* an installed/frozen build;
* a real contradictory opening value (only synthetic);
* a documented fabrication→hole conversion (none exists);
* a complete post-fix isolated full-suite pass.

## Remaining limitations

* Schedule drawings G5/G6/G7/H3 and some hole rectangles were refused; their
  properties are not claimed.
* The 20 mm conversion is blocked by source evidence. A future slice may add a
  transformation only when a printed, applicable authority is found.
* The check is type-level/advisory; it is not a physical-instance identity, a
  confirmed defect or engineering sign-off.
* One architectural family is evidence, not broad architectural/MEP coverage.
* The source-PDF hairline read is a bounded source-evidence path; the normal
  index still does not persist those strokes.
