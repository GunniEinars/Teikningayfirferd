# CONSTRUCTION REVIEW-2 — Acceptance

## 1. Summary

CONSTRUCTION REVIEW-2 adds one additive value-independent correspondence tier
for the existing cross-page grid-axis-span path and a reusable correspondence
contract. It does not replace CORE-Q12, the comparator, the evidence store, the
planner, the provider/OCR path or the schema.

The implementation is complete in source and verified through the production
Python path, the desktop contracts and the Rust suite. It is **not independently
reviewed**, not released and not installed.

## 2. Gate results

### Gate A — Value-independent correspondence

**PASS (real + synthetic).**

The structural rule establishes correspondence from a contiguous canonical axis
interval, native grid lines, declared scale, coordinate progression, native
project/drawing/discipline authority and an independent shared-section
relationship. The reusable contract separates those identity inputs from the
observed values and refuses any overlap.

* Real: 2 systems confirmed on the 44-sheet collection, both with
  `correspondence_qualification = "value_independent_structural"` and
  `printed_value_used_for_correspondence = false`.
* Synthetic: the same two-pair structure with A9–A10 = 5,820 vs 6,000 mm is still
  confirmed; CORE-Q12 refuses the same pair because the values differ.

### Gate B — Different-value capability

**PARTIAL.**

A genuine different-value pair reaches the unchanged comparator and produces:

* 1 equal comparison (A8–A9 = 7,380);
* 1 different comparison (A9–A10 = 5,820 vs 6,000);
* 1 `conflicting_dimension` finding with severity `inquiry`;
* comparison classification `grid_axis_span_disagreement`;
* `physical_instance_identity = false`, `value_independent_identity = true`.

This is proven with materialised production-pipeline PDFs and at the production
comparison/finding boundary. It is **not** proven by a real different-value
correspondence: no such case exists in the available real collections. The
acceptance is therefore PARTIAL for real-world engineering usefulness, exactly as
the assignment permits.

### Gate C — Generalization

**PARTIAL.**

The method is demonstrated on two independent real page-pair relationships
(SHEET-010↔SHEET-012 and SHEET-011↔SHEET-013) covering two axis intervals
(A8–A12 and A12–A15) and five axis pairs. It is not demonstrated on
plan-to-section, plan-to-detail, section-to-detail, cross-discipline or
physical-instance relationships. The earlier GENERALIZATION-4E–4G evidence still
shows no admitted real same-subject callout pair; no speculative heuristic was
added.

### Gate D — Correctness

**PASS for the exercised paths.**

* 0 unsupported physical-instance claims.
* 0 invented drawing relationships.
* 0 false engineering comparisons.
* 0 new real findings.
* Refusals are explicit for a missing independent relationship, a competing
  drawing identity, a reversed stored view, a different scale cohort,
  inconsistent native spacing, a changed/stale source hash and a different
  project.
* A refused candidate never becomes a finding.
* A different value is an advisory inquiry, never a confirmed defect.

### Gate E — Bulk performance

**PASS with a bounded claim.**

* 44-page full comparison pass: 3.26 s / 4.54 s / 4.45 s (median 4.45 s).
* CONSTRUCTION REVIEW-1 recorded pass: 2.88 s.
* 20-page non-grid pass: 60.6 ms.
* The dominant cost is the existing per-page CORE-Q10 classification; the
  structural evaluation reuses that one classification.
* Candidate pairs remain restricted to the reconciled relationship graph; there
  is no all-pairs scan.
* A 200-sheet runtime is **not measured** and is not claimed.

### Gate F — Production integration

**PASS for the persisted/contract/report/assistant boundary; native GUI NOT
VERIFIED.**

* 5 current grid comparison rows carry the contract and the value-independent
  qualification.
* Review contract 1.41.0 exposes the new counts; 18 current comparisons, 10
  distinct current claims, 1 stored finding.
* Detailed PDF 1.5.15 contains the three new grid rows; the management PDF
  contains the value-independent narrative.
* Assistant 1.3.3 reports 5 compared grid spans inside 2 value-independent
  systems and explains that the values are compared after correspondence.
* Desktop typecheck, 146/146 layout checks, analysis/copy/assistant-context
  contracts and Rust 177+3 tests pass.
* Native Tauri/WebView2 Results, native Save As, installed/frozen GUI and
  installer behavior were **not** exercised in this session.

### Gate G — Preservation

**PASS.**

* 13 existing type-level comparisons preserved.
* 1 stored R-H1 inquiry preserved.
* 18 current comparisons and 10 distinct current claims unchanged from
  CONSTRUCTION REVIEW-1.
* Historical comparison rows remain append-only; a changed version creates a new
  visual run instead of rewriting the old rows.
* The accepted CORE-Q12 mode remains the default.
* No schema migration, installed-data change, provider/OCR/VLM change or
  scheduler change.

## 3. Evidence

| Evidence | Result |
|---|---|
| New CR2 tests (with `BIM_CR2_REAL_DB`) | 12 passed |
| CR1 + CR2 + CORE-Q12 focused (with `BIM_CR2_REAL_DB`) | 76 passed, 1 skipped |
| Final focused reports/assistant/docs set | 181 passed, 2 skipped |
| Desktop typecheck | passed |
| Desktop layout | 146/146 |
| Desktop analysis / copy / assistant-context | passed |
| Rust | 177 unit + 3 integration passed, 1 ignored |
| Real 44-sheet regression | passed on a disposable copy |
| Isolated per-file full Python suite | 3,086 passed, 10 skipped, 4 known baseline failures, 0 errors/crashes/timeouts |

## 4. Full-suite result

The isolated per-file suite (`tools/run_suite_isolated.py`) completed on the
tree at the start of this run:

| Result | Value |
|---|---|
| Files | 262 |
| Passed | **3,086** |
| Skipped | 10 |
| Failed | 4 |
| Errors | 0 |
| Crashes | 0 |
| Timeouts | 0 |
| Duration | 1,156.1 s |

The 4 failures are the known baseline failures, not CR2 regressions:

* `test_detection.py::test_package_has_no_network_or_ai_imports` — the
  pre-existing `run_liveness.py: socket` audit finding.
* `test_real_drawing_verkis_regression.py::test_merged_ocr_verkis_label_recovers_project_metadata`
  and `test_rotated_ocr_verkis_rows_use_mirrored_reading_frame` — the two known
  OCR title-block identity baseline failures.
* `test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
  — the known ADAPTIVE ENGINE-1 plan-limitation baseline failure.

The environment-gated real/OCR modules
(`test_installer_phase1_frozen_ocr.py`,
`test_installer_phase1s_frozen_authority.py`, `test_ocr_stage3_real.py`,
`test_offline_core1_real.py`, `test_offline_core2_real.py`,
`test_wp1_project_metadata_ocr_real.py`) collect no tests without their explicit
environment and are not counted as CR2 failures.

After the suite started, the tree changed only by:
* the CR2 real-database test becoming env-gated (`BIM_CR2_REAL_DB`);
* two CR2 refusal tests added (changed/stale source and different project);
* an unused-import cleanup;
* the additive `value_independent_correspondence_version` proof field;
* documentation.

The affected CR1/CR2/CORE-Q12 tests were rerun on the final tree:
**76 passed, 1 skipped**, including the opt-in 44-sheet regression with
`BIM_CR2_REAL_DB` set. The single-process Python suite was **not** run; the known
`python312.dll` long-process access violation described in WP7-R is unchanged.

## 5. Known limitations

1. **No real different-value correspondence was found.** Gate B is PARTIAL for
   real-world usefulness.
2. **Non-blind evaluation.** The 44-sheet and 19-family corpora are previously
   inspected; no untouched authorized real collection was available.
3. **No plan/section/detail, cross-discipline or physical-instance
   correspondence.** The contract is reusable, but no such provider is admitted.
4. **Different scale cohorts are refused.** A pair with a different declared
   scale is a candidate, not a comparison, even if the axis identity would
   otherwise hold.
5. **A page whose printed value disagrees with its own drawn geometry produces no
   grid subject.** The page-scoped CORE-Q10 rule is preserved; the detector can
   compare two internally consistent pages, not a page with internally
   inconsistent evidence.
6. **The 19-family corpus was not fully re-indexed.**
7. **Native UI and release behavior were not exercised.**
8. **A false shared-section relationship would produce a false different-value
   candidate.** The structural rule trusts the same independently admitted
   relationship CORE-Q12 uses; every result remains advisory and requires human
   engineering review.

## 6. Acceptance decision

**CONSTRUCTION REVIEW-2: IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL
REVIEW.**

Gate A, D, E, F (at the tested boundary) and G pass. Gate B and Gate C are
explicitly **PARTIAL** for real-world generalization: the different-value path
works and is integrated, but no real different-value correspondence was available
to prove its real-world engineering usefulness. This is not hidden and not
presented as a confirmed real defect.

This acceptance is not an independent review, not a release gate and not a claim
of general cross-discipline construction review. The next step is an independent
adversarial review of this bounded slice; no later CORE/CONSTRUCTION slice should
begin automatically.

## 7. Git working-tree state

The repository is `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera
sniða`, branch `review/stage3-source-freeze-2026-10-23`, HEAD
`dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`.

The working tree already contained the uncommitted ADAPTIVE ENGINE-2A and
CONSTRUCTION REVIEW-1 work before this slice. CONSTRUCTION REVIEW-2 was added on
top of that baseline and did not discard or rewrite it. The CR2-specific changes
are:

* new: `bim_engine/correspondence_contract.py`,
  `bim_engine/tests/test_construction_review_2_value_independent.py`, the four
  `CONSTRUCTION_REVIEW_2_*.md` records and `snapshots/construction_review_2/`;
* modified: `grid_correspondence.py`, `grid_subject_comparison.py`,
  `native_dimension_comparison.py`, `review_contract.py`, `detection.py`,
  `analysis_coverage.py`, `report_pdf.py`, `review_assistant.py`, the desktop
  type/Results/i18n files, the version-assertion tests and the canonical
  `AGENTS.md`/`ARCHITECTURE.md`/`README.md`/`TESTING.md`/`CHANGELOG.md`.

Nothing was committed, staged, pushed, tagged, released or installed. MAIN,
PILOT, the USB artifacts and the installed databases were not modified.
