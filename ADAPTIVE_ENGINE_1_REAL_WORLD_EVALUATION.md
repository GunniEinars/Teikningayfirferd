# ADAPTIVE ENGINE-1 — REAL-WORLD EVALUATION

Date: 2026-11-08
Status: source development; unreleased; not independently reviewed.

## 1. Evaluation question

Did the implementation change actual production analysis behaviour and produce
additional **correct** outcomes, without fabricating comparisons or engineering
discrepancies?

The answer is reported below with the limits stated first.

## 2. Non-blind declaration

**No truly untouched real construction-drawing family was available on this
machine.** The preserved 44-sheet reference collection and the preserved
116-sheet structural collection were used to tune earlier slices and are known.
Evaluation on them is **non-blind** and must not be described as blind
generalization.

The synthetic families are **production-shaped**, not client drawings: real PDFs
written with PyMuPDF, extracted and indexed by the canonical controllers, then
analysed by the canonical detection planner. They are independent of the 44/116
tuning, but they are still synthetic. They test behaviour, not real-project
coverage.

No client drawing content, project number, path or review ledger is committed in
the evidence. The evaluation records only aggregate counts, sanitized labels and
synthetic family names.

## 3. Evaluation method

### 3.1 Real corpora

A disposable copy of each installed database was made under `%TEMP%`. The
installed database was never opened read-write, reindexed, migrated or changed.
On each copy:

* `build_adaptive_plan` read the persisted evidence;
* `detect_duplicate_dimensions` read the persisted annotations;
* `DetectionController.detect` ran the canonical 10-rule detection;
* before/after finding counts and the persisted plan outcome were recorded.

Harness: `snapshots/adaptive_engine_1/tools/evaluate_adaptive.py`.
Evidence: `snapshots/adaptive_engine_1/real_44_evaluation.json`,
`snapshots/adaptive_engine_1/real_116_evaluation.json`.

### 3.2 Synthetic production-shaped families

Each family is a real PDF run through `ProcessingController.start_run` →
`IndexingController.index_run` → `DetectionController.detect`. A "before" run
excluded R-I1 via `rule_ids`; the "after" run used the full rule set. The
difference is the new check's real outcome.

Harness: `snapshots/adaptive_engine_1/tools/build_synthetic_families.py`.
Evidence: `snapshots/adaptive_engine_1/synthetic_families.json`.

## 4. Real-corpus results

| Metric | 44-sheet reference | 116-sheet structural |
|---|---:|---:|
| Pages classified | 44 | 116 |
| Strategy | 40 native geometry, 4 native text | 116 native geometry |
| Pages selected for R-I1 | 18 | 38 |
| R-I1 pages with a duplicate extent | 1 | 7 |
| Corroborated duplicate extents (equal values) | 1 | 8 |
| Conflicting duplicate extents | 0 | 0 |
| New R-I1 findings | 0 | 0 |
| Existing findings before | 1 (`drawing_set_consistency` inquiry) | 38 (20 marker-target + 18 unresolved-target) |
| Existing findings after | 1 | 38 |
| Planning time | 0.03 s | 0.06 s |
| R-I1 check time | 0.05 s | 0.11 s |
| Full canonical detection | 0.22 s | 0.35 s |
| Detection status | completed, 10/10 rules | completed, 10/10 rules |

Interpretation:

* The new check **completed 8 additional independent engineering checks** on the
  116-sheet set and 1 on the 44-sheet set, with **0 false findings**.
* It did **not** add a finding on either real corpus. That is the correct result:
  these corpora contain duplicate dimensions that agree, not conflicting ones.
* The 44-sheet result is unchanged at one stored `drawing_set_consistency`
  inquiry; the 116-sheet result is unchanged at 38 storage/documentary findings.
* All 10 supported rules completed; R-C1 and R-G1 are explicitly recorded as
  unsupported in the plan rather than silently omitted.

### 4.1 A real false-positive case that the evidence gates rejected

During the first read-only pass on the 116-sheet copy, a candidate conflict was
found between a supported `300 mm` dimension and a `20 mm` annotation that shared
the same along-axis coordinate. Inspection showed the `20 mm` line was ~226 pt
away, on a different parallel feature, and its drawn span did not agree with the
declared scale. It was a coincidence of one coordinate, not a duplicate extent.

The guard added before acceptance requires a non-scale-consistent reading to lie
within 60 pt of the anchored footprint's perpendicular span. With that guard the
candidate is excluded and the real corpus reports **0 conflicts**. This is
recorded because it is the kind of false positive that a naive
same-coordinate rule would have produced.

## 5. Synthetic production-shaped results

| Family | Evidence / intent | Strategy | R-I1 selected | Corroborated | Conflicting | New findings |
|---|---|---|---:|---:|---:|---:|
| `native_duplicate_equal` | Same closed footprint, 2000 twice | native geometry | yes | 1 | 0 | 0 |
| `native_duplicate_conflict` | Same closed footprint, 2000 and 2100 near | native geometry | yes | 0 | 1 | **1 inquiry** |
| `native_far_coincidence` | Same along-axis bounds, second line 250 pt away | native geometry | yes | 0 | 0 | 0 |
| `native_no_scale` | No declared scale | native geometry | no | 0 | 0 | 0 |
| `native_no_footprint` | No closed footprint | native geometry | no | 0 | 0 | 0 |
| `unusual_titleblock` | Column title block, `P-2026-001` numbering, equal duplicate | native geometry | yes | 1 | 0 | 0 |
| `rotated_native` | `/Rotate 90`, equal duplicate | native geometry | yes | 1 | 0 | 0 |
| `scanned_raster_only` | Raster-only body, no native title block | raster/OCR | no | 0 | 0 | 0 |

All eight families completed detection. The plan recorded:

* `native_duplicate_conflict`: R-I1 `selected`, one conflicting group, one
  persisted advisory inquiry.
* `native_far_coincidence`: the far reading was not attached; no conflict.
* `native_no_scale`: R-I1 `not_applicable` because no explicit scale was
  grounded.
* `native_no_footprint`: R-I1 `not_applicable`; the plan recorded
  `termination_geometric_association` as applied (the measured line and
  terminations remain located evidence, but no closed footprint exists).
* `unusual_titleblock`: title-block identity resolved to `P-2026-001`; R-I1 ran
  independently and corroborated the duplicate.
* `rotated_native`: the measured axis is derived from the stored footprint, not
  the displayed orientation; the duplicate is corroborated. Before this
  correction the rotated case produced no group because the displayed `V`
  orientation was used against the stored-frame `x` boundaries.
* `scanned_raster_only`: strategy `raster_ocr`; R-I1 not selected; escalation
  `local_ocr_recovery` was `disabled` (OCR was not enabled in that harness) and
  `adaptive_titleblock_inspection` was `available`. No comparison or finding was
  fabricated.

## 6. Correctness and false-admission assessment

* **Real corpora:** 9 completed duplicate-extent checks (8 on 116, 1 on 44),
  0 conflicts, 0 new findings, 0 false subject associations.
* **Synthetic conflict:** exactly one finding, on a scene where the same closed
  extent is genuinely printed twice with 2000 and 2100. The finding is advisory
  (inquiry), not a confirmed defect.
* **Synthetic far coincidence:** no finding; the guard excluded a coincidental
  same-coordinate reading.
* **No false comparison:** the check does not write a `visual_comparison`; it
  writes an ordinary deterministic finding only when two printed values are
  proven to lie on the same closed extent.
* **No value-driven subject selection:** the measured extent is selected from
  geometry, view, scale and footprint association. The printed value never
  selects the pair.

## 7. Missed opportunities and remaining limits

* 96 of 116 pages and 38 of 44 pages have supported dimensions without a closed
  footprint; the duplicate-extent check cannot run there. This is a coverage
  limit, not a false negative hidden as success.
* No raster line/termination detector exists, so a scanned sheet cannot supply a
  geometric comparison. OCR-only values remain documentary/advisory.
* R-C1 (marker-to-view identity) and R-G1 (the deferred numbering subset) remain
  unsupported; the plan says so.
* No architecture, plumbing or electrical engineering check exists; the plan says
  so and does not claim otherwise.
* The 44/116 results are non-blind; no unseen real family was available.
* The plan currently drives the scope of R-I1. The existing documentary rules and
  comparison passes keep their own fail-closed gates and still run on their
  fixed triggers; making every pass plan-gated would be a larger scheduler change
  and was not attempted in this slice.
* The V2 specialist planner remains default-OFF; this slice does not change V2
  scheduling.

## 8. Performance and resource cost

The planner and R-I1 are read-only SQLite queries over already-persisted
evidence. On the real copies:

* planning: 0.03–0.06 s;
* R-I1: 0.05–0.11 s;
* full canonical detection: 0.22–0.35 s.

No PDF parsing, OCR inference, model loading, provider call or network call is
made by either new path. The plan event is append-only JSON; its size grows with
the number of pages (one profile per page), and the contract projection is
bounded to 20 exemplar pages.

## 9. User-visible outcome

* A conflicting duplicate is a normal Results finding with two recorded evidence
  anchors, an Icelandic title/summary/detail, and the existing review workflow.
* The Results coverage card shows the adaptive summary, the R-I1 outcome and the
  unsupported-check disclosure through `analysis_coverage.limitations`.
* Both PDF kinds render the same limitations; the management report now includes
  them explicitly.
* The top-level contract carries the bounded plan and outcome for downstream
  consumers.
* A legacy run without a plan says so; it is not presented as a complete adaptive
  review.
