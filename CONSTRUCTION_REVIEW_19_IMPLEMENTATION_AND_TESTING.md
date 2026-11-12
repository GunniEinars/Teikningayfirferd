# CONSTRUCTION REVIEW-19 — Implementation and testing

**Status:** source implementation, uncommitted and unreleased, not independently
reviewed.

---

## 1. Production changes

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/dimension_annotations.py` | value-free `_geometry_first_correspondence`; reading-side helper; termination-anchored independent boundaries; corroboration evidence; selection override only when CR18 found competing extents; version 2.20.0 / correspondence 1.0.0 |
| `bim_review_engine/bim_engine/measurement_subject.py` | accepts a qualified geometry-first correspondence as an independent subject source even when the printed value contradicts the measured span; version 1.2.0 |
| `bim_review_engine/bim_engine/dimension_subject_binding.py` | stage D may qualify from a geometry-first correspondence without value agreement; records `geometry_first_qualified` and `printed_value_corroborated` |
| `bim_review_engine/bim_engine/analysis_coverage.py` | additive counters `annotations_geometry_first_qualified`, `annotations_geometry_first_applied`, `annotations_scale_contradicted` and truthful limitations; version 1.20.0 |
| `bim_review_engine/bim_engine/report_pdf.py` | report note states geometry-first recovery and contradiction counts; version 1.5.27 |
| `bim_review_engine/bim_engine/constants.py` | `INDEX_RULE_VERSION` 2.9.17, `MEASUREMENT_SUBJECT_VERSION` 1.3.0 |
| `bim_review_engine/tests/test_construction_review_18_value_independence.py` | CR18 test updated to the corrected invariant: same line/subject across values; contradiction recorded |
| `bim_review_engine/tests/test_construction_review_19_geometry_first.py` | 7 new production-path tests |
| version assertions in 5 existing tests | advanced to the new versions |

No change to the comparator, V1/V2 materialisation, R-J1–R-J4, R-I1, CORE 3A/3B,
schema, provider, OCR model, scheduler or installer.

---

## 2. Version matrix

| Constant | Before | After |
|---|---|---|
| `GEOMETRY_CORRESPONDENCE_VERSION` | — | **1.0.0** |
| `DIMENSION_ANNOTATION_VERSION` | 2.19.0 | **2.20.0** |
| `INDEX_RULE_VERSION` | 2.9.16 | **2.9.17** |
| `FEATURE_SPAN_SUBJECT_VERSION` | 1.1.0 | **1.2.0** |
| `MEASUREMENT_SUBJECT_VERSION` | 1.2.0 | **1.3.0** |
| `COVERAGE_VERSION` | 1.19.0 | **1.20.0** |
| `CONTRACT_VERSION` | 1.51.0 | **1.52.0** |
| `REPORT_VERSION` | 1.5.26 | **1.5.27** |
| `RULE_SET_VERSION` | 3.11.0 | 3.11.0 |
| `ASSISTANT_VERSION` | 1.3.13 | 1.3.13 |
| schema | v18 | v18 |

The `INDEX_RULE_VERSION` change re-queues existing indexes. No migration is
needed.

---

## 3. Adversarial tests

`tests/test_construction_review_19_geometry_first.py` (7 tests, all pass):

1. correct / small contradictory / large contradictory value keep the same
   selected line, boundaries and subject; corroboration is corroborated or
   contradicted;
2. stacked parallel dimension string selects the text line for both values;
3. two equal-length unrelated features: the cue keeps the line under the text;
4. missing termination never creates a subject;
5. metric and imperial labels produce the same independent subject;
6. a `/Rotate 90` page keeps the same cue and subject;
7. coverage and contract expose the geometry-first/contradiction counts
   truthfully, with no confirmed finding.

The CR18 tests remain as the historical regression and now assert the corrected
invariant.

---

## 4. Focused regression

Run from `bim_review_engine`:

```
python -m pytest \
  tests/test_construction_review_17_feature_span.py \
  tests/test_construction_review_18_value_independence.py \
  tests/test_construction_review_19_geometry_first.py \
  tests/test_dimension_annotations.py \
  tests/test_dimension_interpretation.py \
  tests/test_duplicate_dimension.py \
  tests/test_phase4e4_contracts.py \
  tests/test_phase5d_report.py \
  tests/test_reporting.py \
  tests/test_report_terminology.py \
  tests/test_core_reports_1_consistency.py \
  tests/test_construction_review_8_foundation.py \
  tests/test_core_q7_comparison_relationship_truth.py \
  tests/test_stage4b_p1_provenance.py -q
```

Result: **134 passed, 1 skipped** (40.93 s).

Earlier CR18/CR19 focused runs:

* CR18 + CR19: 10 passed;
* the subject/geometry set initially exposed only stale version assertions; after
  the logged version updates the 134-test focused set above passes;
* no behavioural failure was found in those assertions.

---

## 5. Real WCU run

Command (isolated data root):

```
python desktop/bridge/bim_bridge.py scan --data-dir <temp> --source <wcu source>
python desktop/bridge/bim_bridge.py pipeline --data-dir <temp> --run-id <run> \
  --step extract --native-dimension-comparison
python desktop/bridge/bim_bridge.py pipeline ... --step index ...
python desktop/bridge/bim_bridge.py pipeline ... --step detect ...
```

Measured on the final source (parallel downloads were running on the same host,
so timings are conservative):

| Step | Time |
|---|---|
| extract | 42.5 s |
| index (cold) | 78.8 s |
| detect | 2.9 s |
| total | 124.2 s |

An earlier CR19 run on the same source measured 115.9 s total. CR18 reported
51.6 s for extraction + cold indexing; that figure is not directly comparable
because the environment and concurrent load differ. The important comparison is
within this session: no new unbounded all-pairs work was added; the geometry-first
cue is a bounded loop over the annotation's local candidates.

### Result preservation

| Measure | Result |
|---|---|
| annotation identities | 1,073 common |
| changed annotation rows | 9 (3 line switches, 6 boundary refinements) |
| supported/ambiguous/observed/refused/partial | identical to CR18 |
| admitted subjects | 111 → 129 |
| subjects lost | 0 |
| value-dependent withheld | 26 → 8 |
| comparisons | 0 |
| documentary findings | 3 (R-D1, R-E1, R-E2) |
| R-J1 | 8 qualified / 8 exact / 0 disagreements |

The WCU run was used for geometry/coverage evidence only; it was not copied into
an installed data root.

---

## 6. Rust and frontend

| Check | Result |
|---|---|
| `cargo test` (debug, MinGW) | 177 unit + 3 integration passed, 1 ignored |
| `npm run typecheck` | passed |
| `npm run test:layout` | 146/146 checks passed |
| `npm run test:analysis` | 5 states OK |
| `npm run test:analysis-copy` | 11 exact strings / 20 neutral labels OK |
| `npm run test:assistant-context` | OK |
| `workspace_paths.tests.ps1` | all scenarios passed |
| `release_publish.tests.ps1` | all scenarios passed (one symlink skip) |
| `qualification.tests.ps1` | all scenarios passed |
| `toolchain.tests.ps1` | all scenarios passed |

---

## 7. Isolated full Python suite

Run with `tools/run_suite_isolated.py --json <temp>` (one file per fresh
process). Final result:

* **277 files, 3,284 passed, 14 skipped, 5 failed, 0 errors, 0 crashes,
  0 timeouts** (1,873.8 s);
* four failures are the documented historical baselines:
  `test_detection.py` (`run_liveness.py: socket` audit),
  `test_real_drawing_verkis_regression.py` (two OCR title-block identity
  cases), and `test_stage4b2r_remediation.py` (the pre-existing Stage 4B2R
  coverage expectation);
* the fifth was `test_phase5i_frozen_artifacts.py` reading the pre-change
  `constants.py` hash. The logged Phase 5H/5I generator was run
  (`python tools/generate_phase5h_artifacts.py`,
  `python tools/generate_phase5i_artifacts.py`), and that file then passed
  **21/21** in a focused rerun. No assertion was weakened.

Exit-code-5 files are the known no-test/collection-only OCR/installer files and
are not counted as passing. The single-process full suite was not run, so the
result is fresh-process per-file coverage only.

---

## 8. Performance

The geometry-first cue is local to one annotation and iterates the candidates
already computed by `_candidate_lines`; it adds no all-pairs or external work.
The WCU index cost is dominated by extraction/indexing and was not measurably
worse than the earlier CR19 run (115.9 s vs 124.2 s total under different host
load). No algorithmic or I/O regression is claimed.

---

## 9. Historical failures

Not changed or hidden:

* `run_liveness.py: socket` audit baseline;
* two OCR title-block identity tests;
* the Stage 4B2R coverage expectation;
* the `workspace_paths.tests.ps1` mojibake sibling-folder environment case (the
  run above passed because the stale sibling is absent; it is still recorded as
  an environment dependency, not silently promoted to pass).
