# CONSTRUCTION REVIEW-13 — COMPARISON PATH EVALUATION

**Date:** 2026-11-09
**Purpose:** trace the normal full-analysis execution path, explain the CR12
zero-current-`visual_comparisons` observation, and record the one production
execution-order defect found and corrected.
**Status:** implementer's self-assessment; not independent review or release
acceptance.

---

## 1. Production execution trace

The ordinary installed/source full review is:

```
folder selection
  → project creation / registered source collection
  → extract        (PDF pages, native text/vector primitives)
  → index          (drawing identity, views, annotations, grid subjects, OCR when requested)
  → detect         (adaptive plan; native comparison; R-A1..R-J4 rules)
  → visual         (V1 visual or the integrated V2 engineering layer)
  → review contract → Results / management PDF / detailed PDF / assistant
```

Key wiring, verified in source:

| Boundary | Evidence |
|---|---|
| Frontend full review | `desktop/src/views/verkefni.ts` `startLocalProjectReview` / `startFullReview` select `analysis_mode="v2_engineering"`, `offline_full_review=true`, `ocr=true` |
| Rust job options | `desktop/src-tauri/src/commands.rs` builds `JobOptions.offline_full_review`; `jobs.rs` `pipeline_args` forwards `--offline-full-review --native-dimension-comparison --offline-ocr` to every step |
| Bridge configuration | `desktop/bridge/bim_bridge.py` `_engine_config` calls `build_full_review_config(..., native_comparison=True, ocr_engineering_comparison=True)` |
| Engine configuration | `bim_engine/offline_review.py` sets `native_dimension_comparison_enabled=True` and `ocr_engineering_comparison_enabled=True` |
| Comparison executor | `bim_engine/detection.py` calls `run_native_dimension_comparison` when either flag is enabled |
| Comparison passes | `bim_engine/native_dimension_comparison.py` runs type-level, cross-view, cross-revision, duplicate-submission, grid, project-property and view-reference passes through the existing comparator and store |
| Rules | `bim_engine/rules.py` registers R-A1..R-J4; `adaptive_analysis.py` records an **observational** plan (not a scheduler) |

The **default engine flags are `False`**. The comparison pass therefore executes
only when an explicit full-review configuration is supplied, or when a caller
passes `--native-dimension-comparison`. This is the distinction that explains
CR12.

The V2 engineering layer is a separate analysis of the same ingested run. It
has its own durable specialist/orchestrator ledger and materializes its own
comparisons; it is not the V1 `visual_comparisons` family that CR12 reported as
zero. CR13 did **not** re-run the V2 visual/specialist layer on the real corpus
(that requires the DEV/qualification runtime and either an offline fixture or a
provider). The preserved 116-sheet SLN21 database contains **330 historical V2
comparisons**; it is preserved evidence, not a CR13 current result. The CR13
correction and regression are entirely in the V1 comparison pass.

The adaptive plan records per-page applicability/selection
(`selected`, `not_applicable`, `unsupported`, `eligible`). It is not the
executor: the actual outcome is the comparison report and the rule evaluation
rows.

## 2. Per-capability execution on the real 44-sheet reference

Fresh disposable run `run-20261109-172654-669548c1` (index rule 2.9.12), bridge
`pipeline --step detect --offline-full-review --native-dimension-comparison`.

### 2.1 Rule/check rules

| Check | Plan selection | Actual detection outcome |
|---|---|---|
| R-A1 | selected 44 | completed; 44 evaluated clean |
| R-B1 | selected 30 / N/A 14 | completed; 271 clean, 62 N/A |
| R-C1 | unsupported 44 | completed; deferred to visual (1 evaluation, 0 applicable) |
| R-D1 | selected 44 | completed; 1 documentary candidate (50 examined) |
| R-D2 | N/A 44 | completed; 0 applicable |
| R-E1 | selected 44 | completed; 44 clean |
| R-E2 | selected 44 | completed |
| R-F1 | selected 30 / N/A 14 | completed; insufficient evidence (0 applicable) |
| R-G1 | unsupported 44 | completed; deferred to visual (0 applicable) |
| R-H1 | selected 44 | completed; 43 clean + 1 candidate |
| R-I1 | selected 25 / N/A 19 | completed; 4 clean + 40 N/A |
| R-J1 | selected 38 / N/A 6 | completed; 12 applicable, 1 498 examined |
| R-J2 | selected 9 / N/A 35 | completed; not applicable (no foundation type view) |
| R-J3 | N/A 44 | completed; not applicable |
| R-J4 | N/A 44 | completed; not applicable |

All 15 rule states completed; no rule failed. R-C1/R-G1 are explicitly
deferred-to-visual, not silently skipped.

### 2.2 Comparison capabilities

| Capability | Applicability / selection | Executed | Outcome |
|---|---|---|---|
| Native type-level annotation comparison | eligible on subject pages | yes | 25 candidate pairs considered, **13 admitted**, 13 equal, 0 refused; 131 related page pairs had no subject; 12 suppressed by the subject anchor |
| Same-sheet cross-view (CORE 3A) | eligible 18 pages | yes | completed; 267 distinct views; 0 admitted pairs (`no_admitted_same_sheet_view_pairs`) |
| Cross-revision (CORE 3B) | eligible 40 pages | yes | not applicable (`no_proven_explicit_revision_pair`) |
| Duplicate submission (G4A) | eligible 44 pages | yes | not applicable (`no_shared_native_project_title_scale_group`) |
| Cross-page grid-axis span (CR1/CR2) | subject pages present | yes, **first pass** | 2 confirmed systems, 2 page pairs, 5 value-independent axis pairs, **5 admitted**, 5 equal, 0 refused |
| Project-scoped explicit property (CR3) | N/A on this collection | yes | completed; 44 pages, 40 resolved, 4 project-identity conflicts, 0 property readings/pairs, 4 advisory inquiries |
| Printed view-reference subject binding (CORE-Q5) | eligible 30 pages | yes | not applicable (`no_cross_drawing_subject_pair`) |

Persisted current result: **18 comparisons** (13 `v1_general_annotation` + 5
`v1_grid_correspondence`), **10 distinct value claims** (5 type-level subjects +
5 grid axis pairs), 0 different, 0 stale; `findings` table 2 (R-D1, R-H1),
`visual_findings` 4 project-identity inquiries; contract findings 6 / 6 issue
groups. Engineering coverage is truthfully **partial** for several independent
reasons: 4 project-identity conflicts, 60 withheld grid-axis classifications,
50 unresolved/ambiguous references and 198 unapproved dimension chains. The
comparison report's `engineering_complete=False` specifically names the
project-property gap, but the overall coverage limitation list is broader.

Neighboring non-grid control: the same first-pass production path on the
20-page structural/plumbing collection `case-USK24030047` produced
`pairs_admitted=0`, `comparisons_inserted=0`, grid
`not_applicable` / 0 systems / 0 pairs, cross-view `completed`, cross-revision
and duplicate-submission `not_applicable`, project-property `completed`, and
`engineering_gap_reason=no_comparable_subjects`. The correction did not create a
false grid comparison on a collection without admitted grid subjects.

## 3. Explanation of the CR12 zero-current comparison result

CR12 recorded `comparisons.current_count = 0` for every integrated case in
`snapshots/construction_review_12/multi_collection.json`, while
`engineering_rules` was `complete`. The same record shows
`analysis_mode.v1_status` empty (no visual run) and the sources were
**re-detected**, not run through a V1 visual comparison.

Cause, proven from source and reproduced:

1. `Config.native_dimension_comparison_enabled` and
   `ocr_engineering_comparison_enabled` default to `False`.
2. The bridge enables them only for an explicit full-review configuration
   (`--offline-full-review` / `--native-dimension-comparison`).
3. A detect-only re-detection without those flags returns
   `native_dimension_comparison = None`, writes no comparison rows and runs no
   comparison pass.
4. The rule set can still complete, so the coverage projection can say
   `engineering_rules = complete` while the comparison capability was never
   requested. That is exactly the CR12 shape.

This is **not a production regression**. The ordinary full review enables the
comparison capability; a fresh run through the production boundary produces 18
current comparisons. A detect-only invocation is a different requested analysis,
not a full review. A legacy development-only V1 cloud "heild" action also does
not pass `offline_full_review`; it is likewise not the installed full review.

The exact contract shape for such a run was reproduced read-only on a disposable
copy (comparison event and rows removed): `comparisons.count=0`,
`current_count=0`, `distinct_current_claims=0`,
`native_dimension_comparison=null`, `analysis_coverage.engineering_rules=complete`,
and `analysis_mode.v1.execution_status=not_started`. The absent comparison
capability and absent visual run are explicit; `complete` refers only to the
rule set. The correct reading is "no comparison pass was recorded", never
"comparison ran and found nothing".

The CR13 correction below removes a separate, genuine first-pass under-count
inside the enabled comparison path.

## 4. The demonstrated execution-order defect and correction

### 4.1 Reproduction

On a fresh indexed 44-sheet run, the **first** enabled comparison pass:
- persisted 13 type-level comparisons;
- reported `grid_correspondence_status = not_applicable`,
  `systems_confirmed = 0`, `pairs_admitted = 0`.

A second comparison pass on the same evidence reported:
- `grid_correspondence_status = completed`;
- `systems_confirmed = 2`, `page_pairs_confirmed = 2`,
  `pairs_admitted = 5`, `equal = 5`.

The counterfactual on a fresh database (comparison rows removed, independent
shared-section evidence suppressed) reproduces the pre-fix result exactly:
**13 inserted, 0 grid, `not_applicable`, 0 systems**.

### 4.2 Root cause

`run_native_dimension_comparison` computed `grid_subject_result` before the
type-level comparison rows were written. `find_grid_subject_correspondences`
consumed the confirming `shared_section_reference_context` relationship only
from already-persisted `visual_comparisons` rows. On a first pass those rows did
not exist yet, so the grid correspondence had no independent page relationship
and admitted nothing. The grid capability therefore depended on a **previous**
comparison pass. The adaptive plan did not cause this; the executor order did.

### 4.3 Correction (bounded)

- `native_dimension_comparison.run_native_dimension_comparison` now computes the
  admitted annotation subjects and their graph-derived shared-section
  relationship **before** the grid pass, and passes that pair-keyed evidence to
  the grid adapter.
- `grid_subject_comparison.find_grid_subject_correspondences` accepts the
  optional `independent_shared_section` evidence and merges it with the persisted
  relationship set. Only a genuine `shared_section_reference_context` basis from
  an **admitted annotation subject** is passed; a mention or a page-level
  relation stays non-confirming.
- No comparator, qualification gate, comparison identity, finding lifecycle,
  schema or version was changed.

The candidate set stays bounded to the admitted subject relationships already
used by the type-level pass; this is not an all-pairs scan.

### 4.4 Result after correction

| Measure | Before (first pass) | After (first pass) |
|---|---:|---:|
| Type-level comparisons | 13 | 13 |
| Grid confirmed systems | 0 (not applicable) | 2 |
| Grid confirmed page pairs | 0 | 2 |
| Grid axis-pair comparisons | 0 | 5 |
| Total current comparisons | 13 | **18** |
| Distinct value claims | 5 | **10** |
| Different / refused | 0 / 0 | 0 / 0 |

A repeat on the same database inserts 0 and deduplicates 18; a pre-fix database
that already contains the 18 rows also inserts 0 and deduplicates 18. Historical
rows are not rewritten.

## 5. Current vs historical comparison truth

These are different categories and must not be conflated:

| Measure | CR13 current (44-sheet) | Meaning |
|---|---:|---|
| Completed deterministic engineering checks | R-J1 12 applicable pages; R-I1 4; R-D1 1 | rule/check outcomes, not `visual_comparisons` rows |
| Admitted V1 engineering comparisons | 18 | persisted current comparison rows |
| Distinct engineering claims | 10 | value-specific claim identity |
| Equal / different outcomes | 18 / 0 | comparison result |
| Raw rule findings | 2 | `findings` (R-D1, R-H1) |
| Comparison/project advisory findings | 4 | `visual_findings` project-identity inquiries |
| Distinct actionable issue groups | 6 | CR9 grouping over all finding rows |
| Historical 0.8.3 44-sheet DB | 9 historical rows | older index/version; not a current CR13 result |
| CR12 integrated collections | 0 current | detect-only re-detection without the comparison capability |
| Preserved 116-sheet SLN21 | 330 historical V2 comparisons | not re-run in CR13 |

A zero comparison count is never, by itself, evidence that drawings agree.
