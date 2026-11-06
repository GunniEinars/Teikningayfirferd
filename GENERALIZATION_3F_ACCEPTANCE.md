# GENERALIZATION-3F — OCR PERFORMANCE, NATIVE INTEGRATION AND GENERALIZATION QUALIFICATION

Date: 2026-11-06
Status: **unreleased, locally committed as the GENERALIZATION-3F checkpoint
(implementation commit `d4ef32b`), not independently reviewed**
Scope owner: bounded implementation slice GENERALIZATION-3F

This record reports what was **proven**, what was **implemented**, what was
**verified**, what was **not verified**, and the limits of the result. It is not
a release, installed-application or independent-review record.

## 1. Proven OCR performance bottleneck

The six-page raster fixture is
`drawing-corpus/generalization-1/originals/case-157-85` (six one-page PDFs).
The production `index` step was instrumented on an isolated copy with the
production OCR functions; no recognition or identity logic was duplicated.

### 1.1 Baseline stage timing (before any change)

A controlled cold profile of the six pages produced:

| Stage | Time |
|---|---:|
| OCR model initialisation (once per run) | 0.9 s |
| Page signals / plan / snapshot | < 0.3 s |
| Region rendering (42 regions) | 52.4 s |
| Region pre-check (blank/sparse) | 5.0 s |
| **OCR inference (168 calls)** | **663.7 s** |
| Consensus | 0.04 s |
| Fusion | 0.2 s |
| Sum of page wall time | 722.0 s |
| Recorded production `index` wall (GENERALIZATION-3) | 862.3 s |

Root cause (proven from the profile and per-region cache rows):

1. Every raster page is planned as six body tiles plus one title-block prior.
2. Every body tile attempted all four quarter turns. The first attempt never
   satisfied `_is_strong_result` because `_orientation_consistency` compares the
   line bbox in the **stored CropBox frame** with the quarter turn applied to the
   **rendered display image**. On a rotated scan the same read is mapped back to
   a vertical stored-frame box, so the upright attempt is scored inconsistent
   even when RapidOCR's line-orientation classifier read the text correctly.
3. The fixed right/bottom title-block prior did not contain the title block on
   this rotated family. The genuine title block is in the right/top of the
   stored frame. The best-of-four body tiles therefore supplied the drawing
   number, so identity recovery depended on the expensive body search.
4. Model initialisation was shared across pages and was not a bottleneck.
   Rendering, pre-check and fusion together were under 8 % of wall time.

OCR inference was **91.9 %** of the controlled wall time.

## 2. Exact source changes

`bim_review_engine/bim_engine/ocr_integration.py`

- `OCR_INTEGRATION_VERSION` 1.2.0 → **1.3.0** (OCR cache identity changes).
- Tiled raster plans now add **two bounded right-edge title-block priors**:
  right/top and right/bottom, both at 65 % page width. Both are
  `RegionRole.TITLE_BLOCK`, are placed before body tiles, and keep the existing
  four-quarter identity consensus. This is a bounded region prior, not a fixed
  title-block template; the existing Stage 2 parsers still decide meaning.
- `_staged_rotation_plan()` orders a four-quarter raster plan around the page's
  recorded `/Rotate`: the page rotation and its opposite are tried first, and
  the other two turns remain a fallback. If the better of the first pair is a
  confident, text-rich read (`_is_strong_content()`), the fallback is not paid
  for. A weak stage keeps the full four-quarter search.
- The staged plan is applied only to tiled raster body regions (`tile-*` and
  `full-page`). Native region plans keep their existing bounded candidate
  contract unchanged.
- `page_rotation` is passed from `integrate_page_ocr` into `_run_region_ocr`, so
  the plan does not depend on `render_region`'s mutable `rendered.rotation`
  metadata (that metadata is only correct for the first region on a page because
  the renderer neutralises the page rotation in place).
- Identity authority is now explicit. `PageOcrOutcome.identity_runs` contains
  native text plus **title-block-role OCR only**. Body-tile OCR remains
  engineering evidence and can no longer establish, alter or compete for the
  printed drawing identity.
- `_is_strong_content()` is the orientation-independent half of
  `_is_strong_result()`. It requires at least two lines, mean confidence
  ≥ 0.82, at least four characters and an alphanumeric ratio ≥ 0.5, matching the
  existing strong-read thresholds.

`bim_review_engine/bim_engine/indexing.py`

- `build_identity` consumes `PageOcrOutcome.identity_runs` whenever OCR executed.
  If OCR did not execute, the existing native runs are used. The identity path
  can no longer be re-fed body-tile OCR through a fallback.

`bim_review_engine/bim_engine/constants.py`

- `INDEX_RULE_VERSION` 2.8.0 → **2.9.0** so existing indexes re-queue under the
  new OCR plan and identity authority.

`bim_review_engine/tests/test_generalization_3_identity.py`

- Added the staged-plan, strong-content and bounded-native-plan proof obligations.

`bim_review_engine/tests/test_core_q3_view_label_classification.py`

- Updated the explicit index-rule version assertion to 2.9.0.

`snapshots/phase5h/phase5h-baseline-manifest.json`,
`snapshots/phase5i/phase5i-integrity.json`

- Logged Phase 5H/5I registry re-baseline for the `constants.py` change. No frozen
  Phase 5F/5G evaluation artifact was rewritten.

No comparator, finding rule, schema, database migration, provider, VLM, OCR
model, scheduler, desktop shell, installer or installed-data change is included.

## 3. Before/after performance on the same fixture

The controlled before/after profiles used the same six PDFs, the same isolated
database shape, the same pinned RapidOCR/ONNX models and the same 200 dpi region
policy.

| Measure | Before | After (final) | Change |
|---|---:|---:|---:|
| Production-shaped `index` wall | 862.3 s (recorded) | **461.0 s** (cold) | **−46.5 %** |
| Controlled profile page wall | 722.0 s | ~495 s (same staged plan) | ~−31 % |
| OCR inference calls | 168 | **130** | **−22.6 %** |
| OCR inference seconds | 663.7 s | **434.6 s** | **−34.5 %** |
| Rendered regions / page | 7 | 8 | +1 (second title-block prior) |
| Quarter-turn attempts / page | 28 | 20–24 | −14 % to −29 % |
| OCR model initialisation | 0.9 s | 0.9 s | unchanged |
| Region rendering | 52.4 s | 53.8 s | +1.4 s |
| Region pre-check | 5.0 s | 5.1 s | +0.1 s |
| Fusion | 0.2 s | 0.2 s | unchanged |

The two additional title-block priors add four inferences per raster page, but
the page-oriented two-stage body plan removes more than that. The final narrow
priors render less area than the profile's original wide priors, so the
production-shaped wall (461.0 s) is the authoritative after figure; the profile
figures are the stage attribution.

The 44-sheet historical reference collection was **not accessible** in this
session (`BIM_REAL_17184_ROOT` unset and no local copy found). No 44-sheet
performance or identity claim is made.

## 4. Correctness and identity quality

Ground truth is taken from the printed source-page evidence preserved with the
corpus.

### 4.1 `case-157-85` (six raster pages)

| Page | Ground truth | Before | After |
|---|---|---|---|
| 0001 | 85.01-101 | abstention | abstention |
| 0002 | 85.01 1.02 | 85.01 1.02 | 85.01 1.02 |
| 0003 | 85.01-1.03 | 85,01-1,03 | 85,01-1,03 |
| 0004 | 85.01-1.04 | 85.01-1.04 | 85.01-1.04 |
| 0005 | 85.01-1.05 | 85.01-1.05 | 85.01-1.05 |
| 0006 | 85.01-106 | abstention | **85.01-106** |

- Correct: **4 → 5**
- Wrong authoritative: **0 → 0**
- Abstentions: **2 → 1**
- All four previously correct identities are preserved; one additional correct
  identity is recovered.
- Every resolved identity is `ocr_supported` with a labelled title-block field,
  unique admitted candidate and the existing qualification checks. No filename
  or body-tile number became authoritative.

### 4.2 `case-USK23050295` (two broken-native-font pages)

| Page | Ground truth | Before | After |
|---|---|---|---|
| 1 | (A+V)34-01 | (A+V)34-01 | (A+V)34-01 |
| 2 | (A+V)34-02 | (A+V)34-02 | (A+V)34-02 |

- Correct: **2 → 2**
- Wrong authoritative: **0 → 0**
- Cold `index` wall: **19.5 s** (prior record 19.9–36.6 s)

### 4.3 Combined

- Correct: **7 / 8** (all six previously correct identities preserved, plus one
  new correct raster identity).
- Wrong authoritative: **0**.
- Abstentions: **1** (`85.01-101`, where the OCR reads remain mutually
  contradictory and the authority contract correctly withholds a value).

### 4.4 Evidence and downstream admission

- OCR annotations on `case-157-85`: **48 → 46** (−2, −4.2 %). OCR lines
  **1,978 → 1,106**.
- OCR annotations on `case-USK23050295`: **3 → 3**.
- OCR engineering evidence remains advisory: in the final index coverage
  `geometry_corroborated=0`, `comparison_admitted=0`, `observed_advisory=46`.
- No comparator, comparison, finding or review-admission rule was changed. No
  comparison or finding was created by this slice in the identity fixtures.

The small annotation reduction is a real trade-off: the two-stage body plan can
choose a page-oriented read with two fewer annotations on one page. It is
reported, not hidden. Engineering admission is unchanged at zero; the loss is
advisory OCR text, not an admitted comparison.

## 5. Blind generalization qualification

**NOT COMPLETED.**

No additional untouched drawing family was obtained through authorized archive
access in this session. The available families in the local corpus were already
used or inspected in GENERALIZATION-1/2/3 or the earlier development work, and
the instruction forbids relabelling them as untouched blind tests.

Consequently:

- no holdout was opened after freezing this implementation;
- no blind correct/wrong/abstention rate is claimed;
- the `case-157-85` and `case-USK23050295` results above are development-level
  evidence only;
- the GENERALIZATION-3 generalization claim is **not promoted**.

If additional untouched families become available, the frozen implementation
hash must be recorded before they are opened.

## 6. Native cross-project PDF evidence isolation

The source-level guard from commit `4b14090`
(`desktop/src/pdf/evidence_context.ts`, generation re-checks and
`PdfPane.clearDoc` identity reset) is present and its source contract is
verified.

Verified in this session:

- `cd desktop; npm run typecheck` — pass.
- `cd desktop; npm run test:evidence-context` — pass (`evidence_context_test:
  ok`). The test covers A→B, A→B→A, rapid switching, same-project refresh,
  late-load completion and stale-generation refusal against the production
  request registry.

**NOT VERIFIED:** the actual Tauri/WebView2 application was not exercised. No
rebuilt debug binary exists in `desktop/src-tauri/target`, and the installed
0.9.5 shell predates the guard, so driving it would not verify this change and
would risk the live MAIN profile. Native PDF panes, finding details, evidence
markers, slow PDF loads after project change, missing evidence, switching back
and reviewer decisions during navigation therefore remain a **required native
acceptance step** before any release or installed claim.

No MAIN production data was written. No installed database, USB or installer
was touched.

## 7. Memory and CPU observations

- Peak working set for a one-page cold OCR run with the pinned models:
  **1,023.2 MB**. This includes the interpreter, ONNX Runtime, RapidOCR models,
  the rendered page and the tile buffers. The baseline was not instrumented for
  peak memory, so no before/after memory delta is claimed.
- OCR inference accounted for **91.9 %** of the controlled before wall time and
  **87.8 %** of the after stage time.
- The configured ONNX Runtime threads are 4 intra-op and 1 inter-op. No thread
  count was changed; earlier work already rejected higher thread counts as not
  repeatable.
- No memory-growth or leak signal was observed across the six pages.

## 8. Known regressions, unsupported cases and limits

- Advisory OCR annotations on the raster fixture dropped by 2 (48 → 46).
- One raster page remains an abstention by design.
- The second title-block prior adds four inferences per raster page; the net
  saving comes from the staged body plan.
- Blind generalization: not performed.
- Native Tauri/WebView2 isolation: not exercised; source contract only.
- The 44-sheet historical reference collection: unavailable.
- The final fixture runs covered `index` (identity and OCR evidence); `detect`
  and `visual` were not re-run for this fixture, so no new engineering
  comparison or finding claim is made.
- The renderer's `rendered.rotation` metadata is still only correct for the first
  region on a page because `open_page_frame` mutates the in-memory page. This
  slice avoids relying on it for the plan but does not fix the renderer
  mutation, which is recorded as a separate limitation.
- No independent review, installer, release, push, MAIN upgrade or USB change was
  made.

## 9. Next recommended engineering workstream

The next major workstream is **general-purpose dimension-to-subject association
and scale qualification across unfamiliar drawing views**. It must produce
demonstrably correct new engineering comparisons, not merely more extracted
annotations. It is not started, authorized or implied by this slice.

Do **not** declare complete engineering analysis support. The product remains a
deterministic identity/evidence capability with advisory OCR annotations and
open engineering limits.

## 10. Verdict

The OCR performance and identity-authority correction is implemented and
verified at the source and controlled-fixture level:

- proven bottleneck;
- meaningful runtime reduction;
- all six previously correct identities preserved;
- zero wrong authoritative identities;
- one additional correct raster identity;
- advisory annotation change reported;
- no engineering-admission change.

The full GENERALIZATION-3F definition of done is **not** complete because blind
generalization and the actual native PDF-isolation exercise were not performed.

**IMPLEMENTATION BLOCKED** for the full definition of done. The bounded OCR
slice is ready for adversarial review; native integration and a genuine blind
holdout remain required.
