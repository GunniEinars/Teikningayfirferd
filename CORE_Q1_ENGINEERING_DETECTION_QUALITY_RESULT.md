# CORE-Q1 — REAL ENGINEERING DETECTION AND COVERAGE IMPROVEMENT

Status: **implemented in source, committed locally (1c1f8f5), unreleased and
not independently reviewed.** One bounded production correction was made. Evidence:
`snapshots/core_q1/`.

Scope: deterministic PDF/OCR/geometry/subject-binding/evidence/comparison
pipeline only. No provider, no network, no cloud inference, no VLM expansion, no
schema migration, no comparator replacement, no installer or signing work, no
push, no distribution, no installed data touched.

---

## A. SOURCE BASELINE

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (`git rev-parse --show-toplevel`) |
| HEAD | `7a00022b8aa6030bd2989f56d9e59ab59bce6ab8` (`WP9-R: investigate the Defender classification and record the trusted-packaging blocker`) |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Working tree at start | clean (no staged, unstaged or untracked files) |
| Schema | v18 (unchanged) |
| `INDEX_RULE_VERSION` | `2.7.0` → **`2.7.1`** (annotation measurement rule changed) |
| `DIMENSION_ANNOTATION_VERSION` | `2.6.0` → **`2.7.0`** |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | `1.12.0` (unchanged) |
| `CONTRACT_VERSION` | `1.30.0` (unchanged) |
| `TAGGED_DIMENSION_EXTRACTOR_VERSION` | `2.2.0` (unchanged) |
| Reference collection | `C:\Users\goe\OneDrive - Verkis hf\Desktop\17184-Steypa og stál`, 44 PDFs / 44 pages |

Read-only inspection only: the source collection was never modified, and every
run was written to a disposable directory under `%TEMP%\kilo\`.

---

## B. CAPABILITY INVENTORY (comparison pipeline only)

Call path used by every claim below (production, unchanged by CORE-Q1):

```
PDF ──extraction.extract_page──▶ pages + page_geometry (vector primitives)
    ──dimension_annotations.detect_dimension_annotations──▶ dimension_annotations
    ──tagged_dimensions.*──▶ dimension_chains ──reconcile──▶ relationship_edges
    ──skill_dimension.general_annotation_dimensions / native_tagged_dimension_observations──▶ observations
    ──native_dimension_comparison.run_native_dimension_comparison──▶ visual_comparisons / visual_findings
    ──review_contract.build_review_contract──▶ operator-facing result + PDF
```

| Capability | State | Evidence (file :: function) |
|---|---|---|
| Drawing number / revision / project identity | **IMPLEMENTED, INTEGRATED, TESTED** | `drawing_identity.py`, `titleblock.py`, `profiles.py` :: `detect_profile`, `titleblock_label_lookup`; identity row + `evidence_json.titleblock_field_origins`; tests `test_drawing_identity.py`, `test_detection.py` |
| Native dimension annotation detection (value + line + terminations + scale) | **IMPLEMENTED, INTEGRATED, TESTED** | `dimension_annotations.py` :: `detect_dimension_annotations`, `_candidate_lines`, `_termination`, `_scale_error`, `_status_for`; tests `test_dimension_annotations.py` |
| Printed-mark → closed-footprint subject binding | **IMPLEMENTED, INTEGRATED, TESTED** (narrow) | `dimension_annotations.py` :: `_associate_geometry`, `_mark_association`; `test_engineering_subject_association.py`, `test_general_annotation_comparison.py` |
| Structural-profile member subject | **IMPLEMENTED, INTEGRATED, TESTED** (narrow) | `dimension_annotations.py` :: `_member_profile_association`; `test_member_profile_binding.py` |
| Section/detail view-heading subject | **IMPLEMENTED, INTEGRATED, TESTED** (narrow, view extent only) | `dimension_annotations.py` :: `_view_heading_association`, `_view_heading_contexts`; `test_engineering_subject_association.py` |
| Tagged (S-mark) dimension chains with dual-axis geometry | **IMPLEMENTED, INTEGRATED, TESTED** | `tagged_dimensions.py`; `test_tagged_dimension_chains.py`, `test_offline_core1r.py` |
| Cross-drawing relationship graph (`shared_element_mark`, resolved references) | **IMPLEMENTED, INTEGRATED, TESTED** | `reconcile.py`, `cross_drawing.py` :: `build_cross_drawing_graph`, `resolved_page_pairs`; `test_phase9_cross_drawing.py` |
| Cross-page type-level comparison + refusal vocabulary | **IMPLEMENTED, INTEGRATED, TESTED** | `native_dimension_comparison.py` :: `run_native_dimension_comparison`, `_PageContext.refusal_for_pair`, `_edge_subjects`, `_general_annotation_subjects`; `test_stage4b2_native_dimension_comparison.py`, `test_general_annotation_comparison.py` |
| Cross-view (same-sheet) comparison | **IMPLEMENTED, INTEGRATED, TESTED** | `cross_view_comparison.py`; `test_core3a_cross_view.py`, `test_core3ar_correction.py`, `test_core3af_failure_propagation.py` |
| Cross-revision comparison (same base drawing, proven revisions) | **IMPLEMENTED, INTEGRATED, TESTED** | `native_dimension_comparison.py` :: `_revision_pair_proof`, `_proven_revision_page_pairs`; `test_core3b_cross_revision.py` |
| Detailed-to-parent (detail ↔ parent) *property* relationship | **MISSING** | No detail→parent property binding exists. A plan+detail pair is only comparable through an ordinary resolved printed reference (a callout), which the engine treats as a normal cross-drawing relation. The `view_references` property gate stays closed by design |
| OCR-assisted chain comparison | **IMPLEMENTED, INTEGRATED, TESTED** (default OFF; source `--offline-ocr`/offline full review) | `ocr_engineering_evidence.py`, `ocr_integration.py`; `test_offline_core1*.py`, `test_offline_core2_real.py` |
| OCR text without geometry/scale | **correctly refused** (measured, case 8) | `dimension_annotations.py` (Stage A), `native_dimension_comparison._admitted_observations` |
| Finding materialisation + evidence anchors + PDF | **IMPLEMENTED, INTEGRATED, TESTED** | `v2_finding_materialization.py`, `drawing_evidence.py`, `report_pdf.py`; `test_general_annotation_comparison.py` asserts both source locations render |
| VLM-assisted engineering value | **IMPLEMENTED, NOT VALUE-PROVEN** (out of CORE-Q1 scope) | `vlm_assist.py`; no admitted comparison in any recorded run |

Funnel on the reference collection before CORE-Q1 (measured, `snapshots/core_q1/real-baseline.json`):

```
2 983 located printed values
  → 943 supported annotations (real line + 2 terminations + scale agreement)
  → 52 printed-mark/member-profile subject associations (+0 view-heading)
  → 6 pages carrying a subject, 25 subject pairs considered
  → 13 admitted comparisons, all equal; 0 different; 1 deterministic inquiry finding
```

---

## C. GROUND-TRUTH TEST DESIGN

Test assets are synthetic and clearly separated: `tests/_core_q1_fixture.py`
(PDF builders + `CASES` ground truth) and `tests/test_core_q1_detection_quality.py`
(assertions). They are ingested by the production pipeline
(`ProcessingController` → `IndexingController` → `DetectionController`, and via the
real bridge in `tools/core_q1_measure.py`). No expected finding is written into
the database and no comparator result is injected.

| Case | Engineering truth | Expected | Ground-truth justification |
|---|---|---|---|
| 1 `case1_equal` | Same mark `Z1`, same 2000 mm extent, same scale/project/revision, resolved reference between sheets | admitted, **equal**, 0 findings | Identical subject identity and property; values agree |
| 2 `case2_discrepancy` | `Z1` 2000 mm vs `Z1` 2100 mm | admitted, **different**, 1 advisory finding | Same subject/property/unit/scale, values differ by 100 mm with no drawing explanation |
| 2b `case2b_discrepancy_overshoot` | As case 2, both sheets drawn with the reference producer's 3.5 pt dimension-line overshoot | admitted, **different**, 1 finding | Measured boundaries are the extension lines: exactly 2000 mm and 2100 mm apart at 1:50 |
| 3 `case3_cross_view` | One sheet, two closed headed views, declared 1:50, `S2` chain each, both 500 mm | admitted, **equal**, 0 findings | Two independently established views of one subject with the same value |
| 4 `case4_detail_to_parent` | Plan prints a callout to the detail sheet; both print `Z1` at 1:50, 2000 vs 2100 mm | admitted, **different**, 1 finding | Relationship asserted *only* by the printed callout — this is a cross-drawing comparison, **not** a detail→parent property binding |
| 5 `case5_cross_revision` | Same printed drawing number, distinct complete issues A/B, `S2` 500 vs 550 mm (both axes) | admitted, **different**, 2 findings (width + depth) | A changed value between two identified revisions of one drawing |
| 6 `case6_distinct_subjects` | `Z1` 2000 mm vs `U4` 2100 mm on related sheets | **no comparison**, 0 findings | Different printed marks = different column types; similar geometry is not identity |
| 7 `case7_insufficient_evidence` | Same subject/value, one sheet declares no scale | **refused**, 0 comparisons | No scale authority → the drawn span cannot be validated |
| 8 `case8_ocr_only` | Raster-only printed `1500`, native title block, no native dimension geometry or scale | **refused**, 0 comparisons | Text alone (even at OCR confidence 0.99999) is not engineering measurement |

A refusal is scored as a pass only where the ground truth expects a refusal; it is
never counted as a detected discrepancy.

---

## D. BASELINE ENGINEERING PERFORMANCE (before the correction)

Synthetic ground truth, identical harness, pre-fix source
(`snapshots/core_q1/measure-before.json`):

| Case | Observed | Comparisons | Findings | Verdict |
|---|---|---|---|---|
| 1 equal | equal | 1 (equal) | 0 | PASS |
| 2 discrepancy | different | 1 (different) | 1 | PASS |
| **2b discrepancy, production overshoot** | **no comparison** | **0** | **0** | **FAIL — discrepancy missed** |
| 3 cross-view | equal | 2 (equal) | 0 | PASS |
| 4 detail via callout | different | 1 (different) | 1 | PASS |
| 5 cross-revision | different | 2 (different) | 2 | PASS |
| 6 distinct subjects | no comparison | 0 | 0 | PASS (correct refusal) |
| 7 insufficient evidence | no comparison | 0 | 0 | PASS (correct refusal) |
| 8 OCR-only | no comparison | 0 | 0 | PASS (correct refusal) |

Two annotations on the case-2b sheets existed and both were `ambiguous`; the
native comparison pass reported `engineering_gap_reason = no_comparable_subjects`.
A genuine 100 mm conflict between two sheets was **not reported at all**.

Reference collection (44 sheets, `snapshots/core_q1/real-baseline.json`): 44/44
identities, 2 983 annotations (943 supported / 1 650 ambiguous / 217 observed /
165 refused / 8 partial), 13 equal comparisons, 0 different, 1 deterministic
inquiry finding; the pass considered 25 subject pairs drawn from 6 subject-bearing
pages out of the 108 linked page pairs in the relationship graph.

---

## E. BOTTLENECK ANALYSIS — WHERE COMPARISONS ARE LOST

Funnel stage by stage on the real collection, with the earliest proven failure:

1. **Present in the source PDF** — yes: 2 983 dimension-like printed values are
   located natively on 44/44 sheets. Not a loss stage.
2. **Extracted** — yes: every value has text provenance and installed vector
   geometry (`page_geometry`, extractor 2.2.0). Not a loss stage.
3. **Normalised** — yes: printed values are integers in the construction
   millimetre convention; no unit conversion is applied to the value.
4. **Geometry interpretation (annotation boundary)** — **loss stage, proven.**
   Of 1 222 ambiguous annotations that carry a declared scale, the measured span
   disagrees with the printed value at the declared scale (median relative error
   **10.5 %**). Re-measuring the *same persisted termination evidence* reproduces
   the printed value within a median **0.02 %** for **599** of them, on **38 of 44
   sheets**. The dimension-line stroke runs on past both extension lines, and the
   producer measured the stroke, not the terminations. The detector already
   located the correct terminations (they are persisted in
   `termination_json.ends`) but only used them for *validation*, never for
   *measurement*.
5. **Correct drawing** — yes for the surviving rows (identity 44/44, `source_ok`
   verified against the content-addressed page hash).
6. **Correct subject** — second loss stage: 1 549 supported annotations carry no
   subject. Of these, 1 369 have no closed footprint at all (genuine grid/chain
   spans — correctly not element properties) and 126 have a footprint but no
   printed mark inside it under the current mark-band rule
   (`snapshots/core_q1/subject-gap-probe.json`). This is the *next* bottleneck,
   and it is not a defect of the measurement rule.
7. **Correct property** — additionally unsafe before CORE-Q1: a view-heading
   association projected the *view's* overall extent under the same property name
   as a pad's footprint extent (`marked_element_extent`). Not reachable in the
   baseline because such rows were `ambiguous`; it became reachable once more rows
   were admitted, and is corrected in this slice (see F.3).
8. **Matching with the intended counterpart** — bounded by the relationship graph
   (108 resolved page pairs) and by subject identity; correct.
9. **Evidence/admission rules** — identity, revision, project, source and
   provenance gates all fire truthfully (`revision_mismatch`,
   `revision_pair_base_unproven`, `identity_missing_or_conflicting` are all
   present in recorded evidence and are **correct safety refusals**, not defects).
10. **Comparator and reporting** — functioning: equality and difference both
    materialise with both-sided source anchors and advisory authority.

Correct safety refusals observed and **not** treated as defects: cross-sheet
`U2` pairs with different issue letters (`revision_mismatch` /
`revision_pair_base_unproven`), quarantined same-page disagreements, OCR-only
values, and schedule-sheet values.

---

## F. SELECTED CORRECTION

### F.1 Root cause (proven)

`dimension_annotations._candidate_lines` measures the extent of a dimension as
`abs(boundary1 - boundary0)` where the boundaries are the **stroke endpoints** of
the dimension-line segment. It then locates the real terminations
(`_termination`) at those endpoints and reports them as evidence, but never uses
their coordinates. On the reference producer the stroke overshoots both extension
lines by a constant drafting amount, so:

* the measured span is systematically longer than the drawn dimension
  (median +10.5 % on the affected subset, in two fixed clusters ≈ +2.85 pt and
  ≈ +7.02 pt);
* the 2 % scale check fails, the row becomes `ambiguous`, and every downstream
  stage (footprint association, mark association, subject projection, comparison)
  is starved;
* short dimensions are hit hardest, which is why the surviving comparisons are all
  long grid spans.

Direct evidence: page `0fb42f3c…`, printed `100` at 1:50. Dimension-line stroke
`x = 400.56`, `y 527.60 → 548.84` (21.24 pt). The two real extension lines are at
`y = 531.08` and `y = 545.36` (14.28 pt = 100 mm at 1:50). The stroke endpoints
are 3.48 pt outside each extension line.

### F.2 Proposed correction

Re-measure between the located terminations **only** when the stroke span fails
the scale check and the termination span reproduces the printed value at an
assigned declared scale. Guards (all fail closed):

* an agreeing stroke span is never re-measured (no historical row changes);
* both ends must carry a real termination whose own coordinate is read;
* the terminated span must be > 0 and must not exceed the stroke span;
* the same 2 % tolerance applies — it is never widened;
* the basis (`dimension_line_stroke` / `dimension_line_termination`) and the
  replaced stroke span are persisted as evidence.

Reused components: `SpatialIndex`, `_termination`, `_scale_error`,
`_associate_geometry`, `_mark_association`, the existing comparator, the existing
finding lifecycle. No new detector, table, comparator or pipeline.

### F.3 Companion correction (needed by F.2)

Separating the view-heading subject's property from the footprint subject's
property. A section/detail view headed `U2` measures the *view's* overall extent;
a pad marked `U2` measures the pad's closed footprint. Both projected the
property `marked_element_extent`, so once the measurement fix admitted the
view-heading reading, a 550 mm view extent on `C50.141` shared a subject with
1500 mm pad extents on `C50.131/132/133/134`. It was only stopped by a revision
refusal. The view-heading association now projects
`property_name = view_overall_extent` (`identity_scope =
type_level_view_heading` unchanged), so the two can never be compared as one
property. No requirement was weakened.

### F.4 Risks

| Risk | Assessment |
|---|---|
| False subject matches | Not increased. Subject binding still requires a printed mark inside a closed footprint whose edges coincide with the (now more accurate) boundaries. The F.3 change removes one cross-property match path |
| False discrepancies | The correction only re-bounds a measurement using geometry the producer already located, and only when that geometry reproduces the printed value at the declared scale. No numeric value is ever derived from points |
| Correct refusals weakened | None: the 20 corrections that land in a genuinely ambiguous case (two plausible lines / conflicting local scale) stay `ambiguous`; contradictory printed values still fail |
| Dataset-specific constants | None. No project, sheet, mark or label is referenced; the rule is geometry/scale only |
| Reporting/contract regression | No contract version change: no new field type, no new finding class. `termination_json` gains two additive keys |
| Performance | No new I/O; the correction uses the terminations already computed in the same loop |

---

## G. IMPLEMENTATION

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/dimension_annotations.py` | `DIMENSION_ANNOTATION_VERSION` 2.6.0 → 2.7.0; new `SCALE_AGREEMENT_TOLERANCE`, `BOUNDARY_BASIS_STROKE`, `BOUNDARY_BASIS_TERMINATION`, `PROPERTY_VIEW_OVERALL_EXTENT`; `_LineCandidate` gains `boundary_basis` / `stroke_span_pt` (persisted in `to_dict()`); new `_termination_anchor`, `_termination_corroborated_boundaries`; `_candidate_lines` applies the correction and recomputes the placement score; annotation `termination` evidence persists the basis and the replaced stroke span; `_view_heading_association` projects `view_overall_extent` |
| `bim_review_engine/bim_engine/constants.py` | `INDEX_RULE_VERSION` 2.7.0 → 2.7.1 with the rule-change note |
| `bim_review_engine/tests/_core_q1_fixture.py` | Synthetic plan/raster PDF builders and the `CASES` ground truth |
| `bim_review_engine/tests/test_core_q1_detection_quality.py` | 4 rule-regression tests + 5 production-pipeline ground-truth tests |
| `bim_review_engine/tools/core_q1_measure.py` | Bridge-driven ground-truth harness (scan → extract → index → detect) |
| `bim_review_engine/tools/core_q1_real_funnel.py` | Read-only funnel/evidence dump for a run database |
| `bim_review_engine/tools/core_q1_validate_spans.py` | Independent re-computation of corrected spans from persisted terminations |

No schema change, no comparator change, no provider/OCR-model change, no desktop,
Rust or installer change, no installed data touched.

---

## H. BEFORE/AFTER VERIFICATION

Synthetic ground truth, identical harness and identical case bytes
(`measure-before.json` was produced with the correction disabled by reverting only
the two production files; both files were restored afterwards):

| Metric | Before | After |
|---|---:|---:|
| Cases exercised | 9 | 9 |
| Cases matching ground truth | 8 | **9** |
| Expected true discrepancies (admitted) | 5 pairs | 5 pairs |
| True discrepancies detected | 4 | **5** |
| Missed discrepancies | **1 (case 2b)** | **0** |
| Correct equality confirmations | 3 | 3 |
| False discrepancies introduced | 0 | 0 |
| Incorrect subject bindings | 0 | 0 |
| Correct evidence refusals (cases 6, 7, 8) | 3 | 3 |
| Incorrectly admitted comparisons | 0 | 0 |
| Findings with complete source evidence | 4 | 5 |
| Total comparisons recorded | 7 | 8 |
| Harness wall time (9 cases, three fresh bridge steps each) | 30.2 s | 38.9 s |

Timing caveat: the synthetic harness spawns a fresh bridge process per stage, so
its totals are dominated by process/model start-up and by the association work
that newly supported rows now trigger (index 11.9 s → 15.8 s, detect 7.6 s →
10.7 s across nine small collections). On the real 44-sheet workload the same
stages measured 32.8 s → 32.2 s (index) and 1.6 s → 1.8 s (detect). This is not a
controlled benchmark (shared workstation, no warm-up) and no performance claim is
made beyond "no material change on the real workload".

Precision/recall are not reported as project-level figures: 5 positive pairs in a
synthetic set are too few for a meaningful rate, and the reference collection
still yields **zero** true discrepancies, so no recall claim can be made from it.

**New discrepancy detected (synthetic, controlled):** `TYPELEVEL:Z1`,
`marked_element_extent`, 2000 mm on `21031-TC-902-20000-1-01` vs 2100 mm on
`…-1-03`, delta 100 mm, both sides carrying page uid, page identifier, point and
native mark-association provenance, advisory authority
`advisory_type_level_printed_mark_association`. Before the correction this pair
produced **no comparison and no finding**.

**Incorrect findings or binding regressions:** none observed. Cases 6, 7 and 8
still refuse; case 2's contradictory value still fails its scale check.

---

## I. EXISTING DATASET REGRESSION (44 sheets, offline full review)

Same source collection, same configuration (`scan → extract → index → detect`,
typed offline full review, local OCR available, no provider), disposable data
dirs (`snapshots/core_q1/real-baseline.json`, `real-after.json`).

| Metric | Before | After | Explanation |
|---|---:|---:|---|
| Pages / identities | 44 / 44 | 44 / 44 | unchanged |
| Located printed values | 2 983 | 2 983 | unchanged |
| Supported annotations | 943 | **1 602** | +659 rows now measured between real terminations |
| Ambiguous annotations | 1 650 | **997** | −653 |
| Refused / partial / observed | 165 / 8 / 217 | 162 / 5 / 217 | 3 refused and 3 partial rows became supported; observed rows are unchanged (no dimension line) |
| Corrections recorded (`boundary_basis=dimension_line_termination`) | — | 734 | 714 supported, 20 still ambiguous for other reasons |
| Subject associations | 52 | 53 | +1 view-heading, now a distinct property |
| Subject pairs considered | 25 | 25 | unchanged |
| Admitted comparisons / equal / different | 13 / 13 / 0 | 13 / 13 / 0 | unchanged |
| Refusals | 0 | 0 | unchanged |
| Findings | 1 (deterministic inquiry) | 1 | unchanged |
| Extract / index / detect wall time | 9.2 s / 32.8 s / 1.6 s | 17.4 s / 32.2 s / 1.8 s | the change is index/detect only; extraction is untouched, so the extract spread is cold/warm file-cache variance on a shared workstation |

Independent span validation (`annotation-span-validation.json`): of 734
corrections, **714** are `supported`, **all 714** have `scale_agreement = 1`, and
**all 714** have their stored boundaries exactly equal (< 0.05 pt) to the recorded
termination coordinates; max relative span error 1.97 %, median 0.04 %. The 20
remaining corrections are correctly retained as ambiguous ("two plausible dimension
lines", conflicting local scale declarations).

**Impact on the 44-sheet baseline: none in comparison outcome.** Drawing
recognition, extracted values, confirmed comparisons, equal/different counts,
findings and refusals are identical. What changed is the *quality of the
persisted engineering measurement*: 659 previously unverifiable spans are now
geometrically corroborated. A higher comparison count was **not** achieved and was
**not** manufactured.

During an intermediate iteration the measurement fix made one view-heading row
admissible and produced four `not_comparable` cross-revision pairs (`U2`
1500/550). The subject-property separation in F.3 removed the false equivalence;
those pairs are now not considered, exactly as before, and no comparison record
changed.

---

## J. LIMITATIONS

* **The detected discrepancy is synthetic.** It proves the correction works
  end-to-end under controlled conditions; it does **not** validate detection
  performance on real engineering projects. No independently verified real
  discrepancy exists in the available reference set, and none is claimed.
* **No new real-world discrepancy was found.** The reference collection still
  reports 13 equal comparisons, 0 different, 1 deterministic inquiry.
* **Subject association is the new binding constraint.** 1 549 supported
  annotations have no subject: 1 369 have no closed footprint at all (correctly
  not element properties) and 126 have a footprint but no mark inside it under the
  current band rule. The 54 "any text inside the footprint" readings from the
  crude probe are mostly numeric values, not marks, and were not treated as
  candidates.
* **Detail→parent is not implemented.** Case 4 passes only because a printed
  callout establishes an ordinary cross-drawing relationship. There is no
  detail→parent property binding.
* **Cross-revision** is limited to the CORE 3B proof (same printed base drawing
  number, distinct complete revisions, native evidence on both sides). The four
  `U2` cross-sheet pairs on the reference set are correctly refused as
  `revision_pair_base_unproven` because their sheet numbers differ.
* **OCR** contributes no engineering comparison on the reference set (0
  OCR-assisted chains). Case 8 proves a real local OCR read (`1500`, confidence
  0.99999) is still refused without native geometry and scale.
* **VLM** was not touched and produced no admitted comparison.
* **Localised copy**: the new `view_overall_extent` property has no Icelandic label
  in the two property-label maps; a finding of that class would fall back to the
  raw property name. No such finding exists in any recorded run.
* **Pre-existing, unrelated test failures** (present before CORE-Q1, verified by
  file state):
  * `test_detection.py::test_package_has_no_network_or_ai_imports` — `run_liveness.py`
    (WP8-R) imports `socket`; CORE-Q1 adds no import;
  * `test_phase5i_frozen_artifacts.py::test_phase5h_code_is_unmodified_by_phase5i` —
    `bim_engine/constants.py` already diverged from the Phase 5H manifest before
    this slice; CORE-Q1 changes the file again but does **not** re-baseline another
    phase's frozen artifact.
* **The single-process full Python suite was not run** (the documented
  long-lived-process native access violation). Coverage was obtained with
  `tools/run_suite_isolated.py` (one process per file):
  **2 638 passed, 4 skipped** over 229 files, plus the two pre-existing unrelated
  failures below. `test_ocr_stage3_real.py` exceeded the runner's 900 s per-file
  cap and **passed when run separately: 23 passed in 1 188 s**.
* **No installed/frozen build was executed** (the WP9-R blocked binary was not
  run), and no installer, release or distribution work was performed.

---

## K. NEXT-STEP RECOMMENDATION (not implemented)

**Highest-value bounded next task: qualify and, if safe, extend the
mark→footprint subject association for supported annotations that already have a
closed footprint but no accepted printed mark (126 rows on the reference set).**

Why this and not something else:

* measurement is no longer the dominant loss (714 spans now corroborated);
* the binding constraint is subject coverage: 1 602 supported annotations → 53
  subjects → 13 comparisons;
* the 1 369 no-footprint rows are genuine grid/chain spans and must **not** be
  forced into subjects;
* the 126 footprint-without-mark rows are a bounded, inspectable population.

The next slice must first render and visually verify a sample of those 126 crops
(false subject bindings are the main risk), then decide per sub-pattern
(mark outside the footprint edge adjacent to the dimension, mark replaced by a
printed size note, mark part of a view heading) whether a deterministic rule
exists. It must not relax the "mark inside the measured closed footprint" rule
without independent evidence, and it must not treat proximity as identity.

---

## Evidence index (`snapshots/core_q1/`)

| File | Content |
|---|---|
| `measure-before.json` / `measure-after.json` | Bridge-driven ground-truth harness, 9 cases, per-case observations, comparisons, findings and verdicts |
| `real-baseline.json` / `real-after.json` | Reference-collection funnel, evidence basis, subjects, comparisons, refusals |
| `annotation-span-validation.json` | Independent re-computation of every corrected span from persisted terminations |
| `subject-gap-probe.json` + `probe_subject_gap.py` | Where supported annotations lose their subject (next-step evidence) |
| `suite-isolated.json` | Full isolated Python suite run (per file) |
| `README.md` | How each artifact was produced and what it does not prove |
