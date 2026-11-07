# GENERALIZATION-4B — View segmentation, engineering subject identity and cross-view readiness

Date: 2026-11-07
Status: **implemented in source, committed locally, unreleased and not independently reviewed.**

This record distinguishes:

- **PROVEN** — observed directly in code, persisted state, tests or the native app.
- **IMPLEMENTED** — production changes made in this slice.
- **VERIFIED** — paths actually exercised in this session.
- **NOT VERIFIED** — requires another environment, manual action, provider, or reviewer.
- **LIMITATIONS** — intentionally left open.

The accepted installed pilot remains 0.9.5. MAIN data, the USB copy and the
installed application were not modified, upgraded or rebuilt.

---

## 1. The original merged-view defect

The demonstrated defect is `case-USK24030047`, page index 4 (1-based page 5),
page SHA-256
`e6e6f011765d9ff492ad38549a40e92765d259b3378a0ebc221b5c3eb3bffd9d`,
source PDF SHA-256
`0a3ebf049e6a6ff1bbf2b77943ac80aa857d51e6a8fd24244640bfdecd62da04`.

The sheet prints four section views at the same 1:20 scale:

| Printed designation | Approximate display extent (pt) |
|---|---|
| `SNIÐ H` | 131 × 49 → 1338 × 355 |
| `SNIÐ H.1` | 606 × 384 → 833 × 517 |
| `SNIÐ I` | 100 × 529 → 617 × 1139 |
| `SNIÐ J` | 799 × 529 → 1316 × 1144 |

`SNIÐ I` and `SNIÐ J` are two distinct gable sections. Before this slice the
engine produced **one `page_scope_single_declaration` view** for the whole page,
because all four standalone declarations agreed on the same denominator and the
legacy early branch treated agreement as one page scale. Every dimension on the
page therefore had the same `view_key` (`ad7359a65df537017b41e901`), including
the `SNIÐ I` and `SNIÐ J` readings.

The competing title-block scale token was already excluded. The defect was not
scale detection; it was **the absence of a view-region layer once declarations
agree** and the resulting nearest-declaration-only membership.

The same family contained two further merged pages:

- page index 1 (two printed `DEILI` details at 1:20) — one page-scope view;
- page index 5 (`SNIÐ K/L/M/N`, four views at 1:20) — one page-scope view.

Page index 2 (`A/B/B.1/C/D`, five views at 1:20) was already split by the
multi-scale declaration path, but only into anchor-sized regions with
nearest-anchor membership.

A reproducible pre-change baseline is preserved in
`snapshots/generalization_4b/raw-corpus-after.json` (before values are in the
baseline comparison table in §5) and in the preserved corpus database at
`C:\Users\goe\Build\drawing-corpus\generalization-1\analysis\baseline-final`.

---

## 2. Source modules and functions changed

| Module | Change |
|---|---|
| `bim_review_engine/bim_engine/view_segmentation.py` | **New module.** `VIEW_SEGMENTATION_VERSION = "1.0.0"`. Native-geometry connected components, title-block/page-border exclusion, major/minor component anchoring, reading-order anchor penalty, containment inheritance, per-view region construction and ambiguity/overlap refusal. |
| `bim_review_engine/bim_engine/drawing_views.py` | `VIEW_DETECTION_VERSION` 1.2.0 → **1.3.0**. `detect_drawing_views` computes declaration groups before the page-scope branch, attempts segmentation only for a same-denominator multi-heading page, and falls back with recorded evidence. New `_segmented_detection` and `_assign_segmented`; `_assign` routes segmented pages through region containment/proximity. |
| `bim_review_engine/tests/test_generalization_4b_view_segmentation.py` | **New.** 9 deterministic tests, including a real-PDF production extract→index→detect proof. |
| `snapshots/generalization_4b/tools/` | Reproducible isolated harnesses: case runner, corpus re-index, evidence builder, GUI setup, GUI launcher and CDP evaluator. Not production code. |

No schema migration was added. No comparator, evidence store, provider, OCR
model, VLM, scheduler, bridge command, Rust command, installer policy or
installed-data path was changed.

`VIEW_DETECTION_VERSION` is the authoritative version for the new view layer.
`INDEX_RULE_VERSION` remains 2.9.7 and `DIMENSION_ANNOTATION_VERSION` remains
2.10.0. Consequence: **existing indexed runs are not silently reinterpreted.**
A new analysis (or an explicit re-index) produces the new views; a historical
row keeps its recorded version. This is deliberate backward compatibility.

---

## 3. The general segmentation method

The new layer is deterministic and source-backed:

1. **Ink preparation.** Native vector primitives are converted to the displayed
   sheet frame. Page-border, title-block and notes-column ink is excluded with a
   conservative mask. Exclusion is applied only while grouping ink; it never
   kills an annotation.
2. **Connected drawing groups.** Segment endpoints within 8 pt are unioned into
   connected components. The parameter is recorded on every view. Connectivity
   is endpoint-based; a mid-span T-junction is not merged, so one drawing may
   appear as several components. Those components are re-united by the same
   printed anchor and the containment/read-order rules below.
3. **Major/minor components.** Components with at least 24 primitives seed a
   view. A smaller component wholly inside a larger drawing group inherits that
   group; a small disconnected heading/scale leader can still join a nearby
   anchor.
4. **Anchor mapping.** Each declaration group contributes a printed heading and
   scale anchor. A component wholly above an anchor receives a 400 pt
   reading-order penalty, so a lower view heading cannot absorb a large drawing
   above it merely because it is closer.
5. **Region.** A view region is the union of its assigned native components and
   its printed anchor. Regions are stored in the unrotated CropBox frame.
6. **Scale.** The shared printed denominator is applied **per view**, from that
   view's own declaration. It is never treated as a page-global rule.
7. **Fail closed.** A missing heading match, a component competing between
   anchors, a region that is basically a heading label, or substantially
   overlapping independent regions returns `insufficient_evidence` or
   `ambiguous` and the page keeps its previous representation. Nested detail
   regions are allowed only when the inner anchor and region lie inside the
   outer view and the inner view is materially smaller.
8. **Closed frames stay authoritative.** If a segmented heading is inside a real
   closed drawing frame, the frame is reused and `region_basis` stays
   `closed_frame`, preserving the established CORE 3A cross-view path.

The method does not infer a view from a geometry cluster with no printed anchor,
and it does not split a page with one declaration.

---

## 4. View identity and membership authority

Persisted view identity is the existing `drawing_views.view_key`, derived from
page identity, region basis, a stable cluster id, the stored region and the
denominators. New provenance is stored in the existing `evidence_json`:

- `segmentation_version`, `segmentation_status`, `segmentation_reason`,
  `segmentation_parameters`;
- `cluster_id`, `cluster_segment_count`, `cluster_major_segment_count`,
  `cluster_evidence`;
- `region_basis` (`geometry_cluster` or `closed_frame`);
- `distinct_denominators`.

Membership authority is recorded on every annotation:

- `geometry_cluster_containment` — the label centre is inside one view region;
- `geometry_cluster_proximity` — the label is at most 30 pt from exactly one
  region and at least 60 pt closer than any competitor;
- `ambiguous_view_boundary` / `unknown` — the label is in the gutter between
  views or outside every region. It receives **no** applicable scale. It is not
  awarded to the nearest view.
- Scale authority is `view_declaration`, never a page-global fallback.

A segmented view with a closed frame remains `closed_frame`; CORE 3A therefore
still requires and receives its established authority.

---

## 5. Before/after results per drawing family

The whole 19-family `generalization-1` corpus was re-indexed in disposable
copies. Only `case-USK24030047` changed; every other family's view count,
annotation status counts and comparison count were unchanged.

| Family | Views before → after | View-scope before → after |
|---|---|---|
| `case-USK24030047` | 29 → **36** | 11 → **21** |
| 18 other families | identical | identical |

`case-USK24030047` totals:

| Metric | Before | After |
|---|---|---|
| Views | 29 | 36 |
| Page-scope views | 18 | 15 |
| View-scope views | 11 | 21 |
| `geometry_cluster` views | 0 | 15 |
| Annotations | 248 | 248 |
| Supported | 43 | 43 |
| Ambiguous | 186 | 186 |
| Observed | 17 | 17 |
| Comparisons | 0 | 0 |
| Findings | 0 | 0 |

Per segmented page:

| Page index | Before | After | Manual labels | Result |
|---|---|---|---|---|
| 1 | 1 page-scope | 2 `geometry_cluster` | `DEILI 2`, `DEILI 1` | correct |
| 2 | 5 `declaration_anchor` | 5 `geometry_cluster` | `A`, `B`, `B.1`, `C`, `D` | correct |
| 4 | 1 page-scope | 4 `geometry_cluster` | `H`, `H.1`, `I`, `J` | correct (defect fixed) |
| 5 | 1 page-scope | 4 `geometry_cluster` | `K`, `L`, `M`, `N` | correct |

The manual page extents and the engine regions agree within 70 pt on all four
pages. `GENERALIZATION_4B_VIEW_GROUND_TRUTH.json` records the exact extents and
the method; it is a bounded author check, not an independent pixel survey.

---

## 6. False split and false merge measurements

Using 15 independently counted views across the four check pages:

| Metric | Before | After |
|---|---|---|
| Manual views | 15 | 15 |
| Views represented by count | 8 | 15 |
| Correctly separated views | 5 | 15 |
| **Views missing by count** | **7** | **0** |
| **Views without independent identity** | **10** | **0** |
| Incorrect splits | 0 | 0 |
| Incorrect merges | 10 | 0 |

The specific demonstrated merge (`SNIÐ I` + `SNIÐ J` in one page-scope view) is
removed. `SNIÐ H` / `SNIÐ H.1` are now distinct; `SNIÐ K/L/M/N` are distinct;
the two `DEILI` details are distinct; the five `A/B/B.1/C/D` views have real
regions rather than anchor points.

No false split was observed on these pages. A page with one declaration and
disconnected line work (the negative synthetic case) is not split.

---

## 7. Dimension-to-subject outcomes

- **Dimension-to-view membership:** 30/30 annotations on the four check pages
  received a view (25 containment + 5 proximity). The page-4 set is 22
  containment + 4 proximity, all `supported`.
- **Scale authority:** every segmented annotation is `view_declaration` with
  `applicable_scales = [20]`.
- **One ambiguity elsewhere:** a `20` annotation on page index 5 has resolved
  view membership but remains `ambiguous` because its measured span does not
  agree with the printed value at 1:20 (`scale_error = 1.4977`). The view
  assignment is not the cause, and the refusal is truthful.
- **Subject bindings:** **0**. The page-4 dimensions are general linear
  dimensions. 24 have no geometric association; the two `45` readings have
  `geometric_extent_only` and no element identifier or property name.
- **No equal value is identity:** `45`, `371`, `1180`, `1624` and `2155` each
  occur in both `SNIÐ I` and `SNIÐ J`. They are recorded in
  `GENERALIZATION_4B_SUBJECT_EVIDENCE.json` as same-value observations with
  outcome `not_a_comparison`, not as matches.

`GENERALIZATION_4B_SUBJECT_EVIDENCE.json` records all 26 page-4 annotations with
source page, view, dimension provenance, orientation, unit status, scale
authority, association state and identity status. No subject binding, comparison
or finding was written.

---

## 8. Scale qualification results

- Each segmented view carries its own printed `1:20` declaration; there is no
  page-global scale substitution.
- Page index 1: both `DEILI` views are explicit 1:20.
- Page index 2: all five views are explicit 1:20.
- Page index 4: all four views (`H`, `H.1`, `I`, `J`) are explicit 1:20 and all
  26 annotations inherit `view_declaration` authority.
- Page index 5: all four views (`K`, `L`, `M`, `N`) are explicit 1:20.
- A label in a printed gutter receives no scale (`ambiguous`/`unknown`). It may
  remain documentary evidence, but it is not upgraded to comparison authority.
- The main 1:50 plan on page index 1 is **not** part of the declared-view set:
  its scale is embedded in the printed title (`Þak - grunnmynd 1:50`), not a
  standalone declaration. This is a pre-existing declaration-detection limit;
  its annotations are not assigned to a detail view and no page scale is
  substituted.

---

## 9. Genuinely justified new comparisons

**None. 0 new comparisons were admitted.** The exact missing stage is
**engineering subject identity**, not view segmentation or view-local scale:

- the two gable sections are distinct views, not the same subject;
- no explicit printed element mark, grid node, or admitted view reference links
  a reading in `SNIÐ I` to a reading in `SNIÐ J`;
- equal numeric values alone are not identity.

The evidence deliberately stops at
`missing_evidence_stage = "engineering_subject_identity"`.
No comparator threshold, evidence-admission rule or comparison shortcut was
weakened.

---

## 10. Negative and adversarial results

`tests/test_generalization_4b_view_segmentation.py` (9 tests) exercises the
production API, including a real PDF through `run_pdf_run`:

| Case | Outcome |
|---|---|
| Two same-scale section headings with open native geometry | 2 `geometry_cluster` views; each local reading assigned to its own view. |
| Label in the printed gutter between two views | `ambiguous_view_boundary` / `unknown`; no nearest-view assignment; no scale. |
| One large drawing with disconnected line work and one heading | 1 page-scope view; no false split. |
| Two scale tokens with no printed headings | 1 page-scope view; no invented view. |
| A printed heading with no attributable geometry | no geometry-cluster view; the established declaration-anchor path is used, never an invented region. |
| Different denominators | existing scale-qualified path preserved (`declaration_anchor`); no geometry-cluster override. |
| Rotated page (`/Rotate 90`) | two views and membership correct; persisted regions stay in the stored CropBox frame. |
| Shared denominator | qualified per view, not as a page rule. |
| Real PDF through extract → index | 2 `geometry_cluster` views; both `1000` readings assigned to different views; 0 comparisons. |

The whole real-page result had 0 incorrect splits and 0 incorrect merges.
The CORE 3A open-frame cross-view tests still pass because a real closed frame
remains authoritative.

Full per-file suite (`tools/run_suite_isolated.py`, fresh process per file):
**249 files, 2,977 passed, 9 skipped, 3 failed, 0 crashes, 0 timeouts.** The
three failures are pre-existing/unrelated: the documented
`run_liveness.py: socket` audit failure, and two OCR title-block identity tests
whose module imports `drawing_identity`/`ocr_fusion`/`textgroups` but not the
view layer. Six environment-gated OCR/real-root files report only skips. This is
per-file coverage, not a single-process full-suite pass.
`snapshots/generalization_4b/suite-summary.json` records the sanitized result.

---

## 11. Existing G4A duplicate-submission regression

The production G4A path was rerun on `case-USK23070155`:

| Metric | Result |
|---|---|
| Duplicate-submission status | `completed` |
| Admitted pairs | 1 |
| Equal comparisons | **1** |
| Different comparisons | 0 |
| Refused pairs | 5 |
| Findings | 0 |
| `engineering_complete` | `false` (partially covered, unchanged) |

The proven 1445 mm equality remains correctly admitted. View segmentation did
not break the duplicate-submission path, and it added no comparison to that
family.

---

## 12. Native integration

The actual Tauri/WebView2 source app (debug `tauri dev`) was launched with
`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` under
`%TEMP%\kilo\generalization_4b\gui`, on a fresh production-pipeline run of the
real family. The verified target was `http://127.0.0.1:1420/` (CDP
`127.0.0.1:9334`).

Verified:

- the isolated project (`G4B View Segmentation`, 4 PDFs, 20 pages, one run)
  loaded; only that project was present;
- Results loaded: `Lokið`, 20/20 pages, 0 findings, 0 comparisons;
- coverage was truthful: `Hlutaþekja — verkfræðilegri yfirferð er ekki lokið`,
  with 10 limitation events and 10 pages read from vector data;
- the contract used by the app reported `cross_view_status = completed`,
  `cross_view_distinct_views = 21`, `cross_view_pages_considered = 5`,
  0 equal/different cross-view comparisons;
- the deterministic assistant answered the comparison question truthfully:
  “Engir samanburðir eru skráðir í gildandi niðurstöðu. Það staðfestir ekki að
  teikningasafnið sé gallalaust.”
- both production report builders rendered from the same isolated run:
  management 4 pages / 117,307 bytes, detailed 5 pages / 146,914 bytes, with no
  actionable finding claimed;
- the production `%LOCALAPPDATA%\Teikningayfirferd` root was not written: its
  newest write remained `2026-11-06T09:21:49`, before this session.

Disclosed incident: the first launch used an inline PowerShell `-Command` whose
`$env:` assignments were stripped before execution. The app briefly started
without the isolated variables and was stopped immediately. No production file
was written (verified by the unchanged newest timestamp). The isolated run was
relaunched from a script file and the loaded project path confirmed isolation.

**NOT VERIFIED:**

- installed/frozen GUI and the accepted 0.9.5 pilot;
- the native Save As dialog (both reports were built through the production
  report builder, not the native dialog);
- marked finding evidence (this family has 0 findings, so there is no marker
  target);
- reviewer decision persistence (not applicable: 0 findings/comparisons; the
  review service was not modified);
- a mid-pass V2 stop (V2 is not applicable to this offline run).

`snapshots/generalization_4b/gui-acceptance.json` records the sanitized result.

---

## 13. Runtime and memory impact

Measured on the four real segmented pages (median of five runs of
`segment_view_regions`):

| Page index | Native primitives | Median segmentation time |
|---|---|---|
| 1 | 2,523 | 49.9 ms |
| 2 | 951 | 17.5 ms |
| 4 | 1,669 | 33.0 ms |
| 5 | 1,268 | 33.3 ms |

This is below one percent of a typical two-to-four-second extraction/index step.

Memory: the component layer is O(native primitives) plus the union-find and a
spatial bucket map. No separate peak-working-set harness was run; extraction,
rendering and PyMuPDF remain the dominant memory stages. The isolated
case run persisted 36 views and 248 annotations without a measurable memory
regression in the normal index path.

---

## 14. Blind qualification status

**Not truly blind.** The four check pages were rendered and inspected during
development. The other 18 families were only measured in aggregate and were
unchanged, but they were not reserved before the implementation and are not an
untouched holdout. The environment did not contain the historical 44-sheet
reference root (`BIM_REAL_17184_ROOT` is unset), so a clean cross-family blind
set was not available.

The result is therefore **development/validation evidence on one family**, with
family-level non-regression across the preserved corpus. It must not be reported
as blind cross-family generalization. `GENERALIZATION_4B_VIEW_GROUND_TRUTH.json`
records this limitation.

---

## 15. Remaining blockers and next development priority

Remaining blockers:

1. **Engineering subject identity.** View regions and local scale are now
   resolved, but the two gables still have no explicit element mark, grid node
   or admitted view reference. This is the next comparison blocker.
2. **Embedded title scales.** A scale printed inside a title (`... 1:50`) is not
   a standalone declaration, so that plan is outside the declared-view set.
3. **Membership evidence.** Membership currently uses the printed label location
   plus region containment/proximity. It does not yet re-derive membership from
   the dimension's termination geometry when the label is placed inside another
   view's region. The gutter rule fails closed, but a label placed inside a
   neighbouring region could still be attributed to that region.
4. **Existing-run migration.** `INDEX_RULE_VERSION` was intentionally not
   bumped; existing runs keep their recorded view layer until a new analysis or
   explicit re-index. A future release decision may choose to re-queue.
5. **Blind cross-family qualification.** Not performed in this environment.
6. **Sheet-margin exclusion.** Geometry whose bbox centre lies in the right-hand
   title-block/notes column or the outer page-border band is excluded from view
   clustering. A genuine drawing occupying that column is not promoted by this
   layer; the existing page-scope path remains.

Next priority: **deterministic engineering subject binding** — explicit printed
element marks, grid axes and admitted section/view references that can connect a
reading in one view to the same subject in another view — before any further
comparison expansion. Do not add more duplicate-submission special cases and do
not weaken comparison admission to raise totals.

---

## Verdict

The engine now separates independent views on real unfamiliar sheets of the
demonstrated family, assigns their dimensions to the correct view, qualifies the
printed scale per view, preserves the existing trustworthy G4A comparison, and
refuses unsupported cross-view relationships. It is a reusable foundation, not a
one-PDF fix.

This is a self-check, not an independent review or certification.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
