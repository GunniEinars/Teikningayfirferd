# GENERALIZATION-3R — Geometry Correctness, OCR Evidence Retention and Native Acceptance

**Status:** implemented in source, unreleased, not pushed and not independently
reviewed. **No production installer, MAIN data upgrade, USB modification or Git
push was made.** The accepted 0.9.5 installed application and technical-drafter
installer are preserved.

**Scope:** close the three GENERALIZATION-3F acceptance gaps without restarting a
broad OCR architecture investigation and without making new drawing-identity
patterns the focus.

**Records:**
- `snapshots/generalization_3r/data/rotation-marker-verification.json`
- `snapshots/generalization_3r/data/ocr-annotation-delta.json`
- `snapshots/generalization_3r/data/ocr-runtime-and-identity.json`
- `snapshots/generalization_3r/data/native-viewer-isolation.json`
- `GENERALIZATION_4_ENGINEERING_HANDOFF.md`

---

## 1. Corrected PDF page rotation and coordinate invariants

### Root cause

`visual_rendering.open_page_frame` neutralised a page's `/Rotate` by calling
`page.set_rotation(0)` and returned the same page object. The document was never
saved, so the source PDF was safe, but the **in-memory shared page** stayed
mutated. A second region rendered from the same open document therefore saw
`page.rotation == 0` and recorded `RenderedImage.rotation = 0` even when the
source page was 90/180/270. `v2_dev_runtime` contained a local workaround that
restored the rotation before calling the renderer, which proved the defect was
real but did not fix the contract.

### Correction

- `open_page_frame` reads the unrotated page rectangle through a temporary
  rotation-neutralised page and restores the true rotation in a `finally`
  block before returning. The returned `PageFrame.rotation` is the **source**
  rotation and the shared page is unmutated.
- `render_clip` suspends rotation only for the single `get_pixmap` call and
  restores it immediately afterwards. Stored crop/annotation coordinates and
  the unrotated render frame remain consistent; the source PDF is never saved or
  rewritten.
- The redundant `v2_dev_runtime` rotation workaround is removed.
- No engineering dimension, comparison authority, schema or identity behavior
  changed.

### Verified

New regression tests in `bim_review_engine/tests/test_visual_rendering.py`:

- successive regions on pages with 0°, 90°, 180° and 270° report the true
  rotation and leave the shared page unmutated;
- reverse-order and repeated rendering from one open document remain correct;
- a source rectangle drawn in the stored frame maps to the expected rendered
  pixel and `pdf_to_pixel`/`pixel_to_pdf` round-trips exactly for all four
  orientations.

Real-PDF verification (`verify_rotation_and_markers.py`) on representative
corpus pages with `/Rotate` 0, 90 and 270: repeated forward/reverse renders
reported the true rotation, the shared page metadata was stable, and the
stored/pixel round-trip was exact. 17 sampled persisted OCR annotation boxes
across all six real pages contained printed dark ink at their stored
coordinates; `marker_has_printed_ink` was true for 17/17. (The accessible corpus
has no real 180° page; 180° is covered by the synthetic regression above.)

Evidence: `snapshots/generalization_3r/data/rotation-marker-verification.json`.

---

## 2. The two missing OCR annotations

### Method

The preserved pre-3F run (`run-20261106-175015-fe559789`, rule 2.7.5, 48
annotations) and the current post-3R run (`run-20261106-222122-987c98a6`, rule
2.9.7, 67 annotations) were compared on the same immutable six-page source
family (all six source hashes `current` and equal between the two runs). The comparison is set-based: page,
printed text, stored bbox and display orientation. Counts are not treated as
correctness.

The reproduced 3F plan before the retention correction (`run-20261106-215100`,
rule 2.9.0) returned 46 annotations, matching the documented 3F figure.

### What was actually happening

The 48 → 46 3F net change was **not two simple deletions**. Comparing the
pre-3F set (48) with the final 3R set (67) gives 11 lost and 30 gained
signatures, of which almost all are:

- display-orientation or sub-point bbox variants of the same printed value
  (`50`, `3150`, `5850`, `200`, `25`, `70`, `22`, `220`, `80`);
- a partial read corrected at the same location (`100` → `4100`; source imagery
  shows the printed value is `4100`);
- additional legitimate advisory values that the previous projection dropped
  (`3600`, `200`, `2400`, `2100`, `1000`, `800`, `150`, `180`, `350`, `610`,
  `80`, `85`).

After the retention correction, the only value in the pre-3R set that is still
not correctly returned is `9600` on page `02a90891`, which the current
page-oriented read returns as `0096` (same digit multiset, different order). The
previously dropped page-4 value `70` is restored.

### General retention defect (fixed)

The staged 3F plan stores the applied quarter-turn in `OcrLine.orientation`.
Engineering span projection reused that value as the text's stored reading
direction. A rotation-tolerant read of upright stored text after a 90/270 turn
therefore measured the long edge as the text height and dropped the span at the
20 pt OCR admission bound. In addition, title-block/reference text consumed the
bounded span budget and a body-tile duplicate suppressed by fusion could be
refused as `unclassified` while its title-block copy was refused by role.

Corrections in `ocr_fusion.py` and `ocr_engineering_evidence.py`:

1. `stored_text_direction` derives the engineering reading axis from the stored
   polygon. Identity/title-block fusion keeps its established applied-rotation
   projection (`observation_to_span(..., stored_direction=False)`), so drawing
   identity parsing is unchanged.
2. Title-block/reference roles are refused for engineering admission
   (`refused_non_dimension_role`) instead of consuming the bounded budget.
3. A suppressed overlapping same-text OCR observation inherits the explicit
   OCR-only/conflict status of its canonical observation instead of being
   refused as unclassified while the canonical title-block copy is refused by
   role.
4. The bounded engineering span budget is 80 (was 64), so a dense region cannot
   crowd out a real body dimension.

`INDEX_RULE_VERSION` 2.9.0 → **2.9.7** re-queues existing indexes. The mutable
Phase 5H/5I registry was re-baselined through the logged mechanism. No schema,
comparator, provider, OCR-model or finding-pipeline change.

### Fate of the two values

- **`70` (page `887e84b4`, bbox `[302.0, 1434.1, 315.0, 1446.7]`)**: the OCR line
  existed in the previous run but fell outside the 64-span budget. The
  role/duplicate/budget correction now returns it. **Restored and verified.**
- **`9600` (page `02a90891`, bbox `[491.0, 1564.5, 517.7, 1578.9]`)**: the
  current page-oriented quarter-turn read returns `0096` at the same location.
  Source imagery shows the printed value is `9600`; this is a rotated/reordered
  recognition, not a lost annotation. **Unresolved OCR recognition limitation;
  not comparison-eligible and not claimed as equivalent coverage.**

The other previously missing values are restored or present as orientation/bbox
variants. The final advisory set is 67, not 48 or 46. This is **not** claimed as
equivalent OCR coverage, and the annotation count is not claimed as correctness.
Duplicates/partial recognitions such as `22` of `212` and `0096` of `9600`
remain advisory evidence only.

### Verified identity preservation

The engineering-only correction does not change identity fusion. On the final
cold run:

- `case-157-85`: **5/6 correct, 0 wrong, 1 abstention**; all previously correct
  identities preserved.
- `case-USK23050295`: **2/2 correct, 0 wrong**.
- Combined: **7/8 correct, 0 wrong authoritative, 1 abstention**.

Evidence: `snapshots/generalization_3r/data/ocr-annotation-delta.json`,
`snapshots/generalization_3r/data/ocr-runtime-and-identity.json`.

---

## 3. Actual native Tauri/WebView2 viewer acceptance

The source-development debug executable was rebuilt from the cleaned canonical
workspace. The actual Tauri/WebView2 application was launched with isolated
`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, `WEBVIEW2_USER_DATA_FOLDER` and a
dedicated CDP endpoint; it never attached to a personal browser session, and no
installed MAIN data was read or written.

Fixture: a disposable synthetic production-pipeline two-project run (A: two
two-sided findings, one accepted review; B: one independent finding) plus a
second run inside project A.

All **8/8 native journeys passed**:

| Journey | Result |
|---|---|
| Results initialization and run identity | pass |
| Open A1 with two-sided PDFs and markers | pass |
| Rapid A → B → A while loads were in flight | pass; final panes were A1, no B path |
| Same-project finding switch | pass; A2 panes and markers, A1 drawing absent |
| Missing target evidence (file renamed on disk) | pass; target pane showed the explicit "Gat ekki opnað teikningu / Teikningin fannst ekki" placeholder, 0 markers; source pane stayed correct |
| Review workspace single-list navigation | pass; active finding and both panes switched to A2 |
| Review workspace multi-select + "Opna í skoðun" | pass; selection preserved, panes switched to A1 |
| Same-project run switch (registry run id A-run1 → A-run2 → A-run1) | pass; run pill, finding counts and both panes changed; no run2 path remained after returning to run1 |

Diagnostics: **0 console errors, 0 page errors, 0 failed requests**. The test
record contains only synthetic paths/identities and counts.

Evidence: `snapshots/generalization_3r/data/native-viewer-isolation.json`;
driver: `snapshots/generalization_3r/tools/native_viewer_isolation_probe.mjs`.

**Not verified:** installed/frozen GUI, native Save As, and a user-driven run
selector (the application exposes run selection through the project/import
boundary, so the run-identity switch was exercised at the registry/app boundary
with a reload).

---

## 4. Current six-page OCR runtime

Final cold run on `case-157-85` from a fresh isolated data directory:

| Stage | Wall |
|---|---:|
| scan | 0.7 s |
| extract | 0.7 s |
| index (incl. OCR) | **498.12 s** |
| detect | 1.37 s |
| review contract | 1.4 s |
| total steps | 502.29 s |

OCR activity:

| Metric | Value |
|---|---:|
| OCR pages | 6 |
| selected OCR regions | 48 |
| recorded region attempts | 96 |
| OCR lines | 1,106 |
| OCR hypotheses | 344 |
| advisory annotations | 67 |
| comparison-eligible annotations | 0 |
| comparisons / dimension findings | 0 / 0 |
| identity-derived R-H1 inquiries | 2 (drawing-set consistency, not dimension discrepancies) |

Comparison with the reference points:

- pre-3F preserved run: **862.3 s**, 48 annotations, 42 regions, 989 lines;
- documented 3F result: **461.0 s**, 46 annotations, 130 inference calls;
- reproduced 3F plan before retention correction: **424.74 s**, 46 annotations;
- final post-3R cold run: **498.12 s**, 67 annotations.

The 3R changes are post-OCR projection/admission changes and add no inference.
The cold run remains in the 3F cost class (8.1 % above the documented figure,
17.3 % above the same-session reproduction) and is 42.2 % below the pre-3F
baseline. **No material performance regression is attributable to 3R.**

Memory: the harness recorded a **11.8 MB parent-process peak working set**. The
OCR worker's peak was not instrumented in this run; the earlier OCR pilot
observed ~833 MB externally. This is recorded as a measurement limitation, not
as a new memory claim.

The cost-aware two-stage page-oriented OCR orientation strategy is preserved.
The correction does not treat every text-dense page as requiring four-turn
full-page OCR.

---

## 5. Verification summary

| Suite | Result |
|---|---|
| Focused renderer/fusion/retention tests | 37 passed |
| Phase 5H/5I/CORE-Q3 registry tests | 40 passed |
| `test_offline_core1.py` | passed (including new role/duplicate tests) |
| `test_visual_rendering.py` | passed (including new 0/90/180/270 tests) |
| Broad relevant Python suite (22 files) | 246 passed, 1 skipped |
| Rust shell | 173 passed, 1 ignored; 3 integration passed |
| Frontend contract suites (16 scripts) | all passed; layout 146/146 |
| Packaging guards (5 scripts) | all passed |
| Native Tauri/WebView2 journeys | 8/8 passed, 0 diagnostics |
| USK identity regression | 2/2 correct |
| Six-page final cold run | complete; 67 advisory annotations, 0 comparisons |

The broad Python suite initially exposed one stale GENERALIZATION-3F test
expectation: `tests/test_offline_core1_fixture.py` still hard-coded 28 OCR
regions / 19 `no_text`, while the 3F title-block prior plan adds five regions
(33 / 24). The fixture was re-checked (the five extra regions are exactly
`titleblock-prior-top` on the five OCR pages) and the expectation was updated to
the current plan; the test now passes. This is test maintenance for the accepted
3F plan, not a 3R behaviour change.

The single-process full Python suite was attempted but did not finish within a
30-minute bounded window; the isolated per-file suite was started but not
completed within the task window. The focused and broad relevant suites above
are the bounded evidence for this slice. The long-lived CPython access violation
recorded in earlier work is unrelated and remains contained, not fixed.

**Not verified / remaining limitations:**

- the `9600` → `0096` rotated recognition remains unresolved;
- OCR worker memory was not instrumented in the final run;
- the installed/frozen GUI and native Save As were not exercised;
- the accessible corpus has no real 180° page (synthetic coverage only);
- no independent adversarial review of this slice has been performed.

---

## 6. Regressions and remaining blockers

- No known regression in identity, comparison authority, schema or installed
  data.
- The OCR advisory layer now contains more values (67 vs 48) and still contains
  duplicate/partial recognitions. It is advisory only and never
  comparison-eligible.
- One legitimate printed value (`9600`) is returned in a rotated/reordered form
  (`0096`); this is an OCR recognition limitation of the cost-aware orientation
  choice, not a retention defect. It does not affect identity or comparisons.
- The unresolved long-lived CPython access violation recorded in earlier work is
  unchanged and not addressed here.

---

## 7. Exact implementation priorities for GENERALIZATION-4

See `GENERALIZATION_4_ENGINEERING_HANDOFF.md`. The short version:

1. **P0** — generalize native/vector printed-dimension subject binding
   (termination geometry + element identity + persisted property/direction),
   with the existing competing-mark/ambiguity refusals.
2. **P1** — make view-local scale and view membership authoritative; refuse
   multiple scale cohorts; never fall back to a page-global scale.
3. **P2** — admit one bounded comparison through the existing
   `native_dimension_comparison`/`skill_dimension` path (same-sheet cross-view or
   cross-revision), with independent ground truth.
4. **P3** — promote cross-drawing view-reference/grid candidates only after
   P0+P1.
5. **P4/P5** — a deterministic raster line/termination detector before any OCR
   Level C participation. No VLM substitute.

---

## 8. Release readiness

The G3 development implementation is **technically ready for a future qualified
release from a correctness standpoint**: the rotation invariant is fixed and
native-tested, the OCR retention defect is fixed with identity preserved, and the
cross-project/run viewer guard has real Tauri/WebView2 acceptance evidence.

It is **not** a release. Release readiness still requires:

- independent adversarial review of this slice;
- a qualified build and installed-GUI acceptance (native Save As, stop/resume,
  restart, upgrade) on a disposable environment;
- a decision on the one remaining OCR rotated-recognition limitation;
- the normal release provenance, signing/vendor and distribution gates.

---

## Honest classification

**PROVEN (observed directly):**
- `open_page_frame` previously left the shared page rotation mutated; the new
  code restores it and reports the true rotation.
- The pre-3F/3F/post-3R annotation sets and the retention defect described above.
- The native Tauri/WebView2 journeys and diagnostics.
- The final cold-run stage timings, OCR counts, identity table and source
  freshness.

**IMPLEMENTED (production changes):**
- `visual_rendering.py` rotation-neutral render/restore and `PageFrame` frame
  semantics.
- `ocr_fusion.py` stored-polygon engineering direction (identity projection
  unchanged).
- `ocr_engineering_evidence.py` role refusal, duplicate-status inheritance and
  bounded budget.
- `config.py` engineering span budget 80; `constants.py` index rule 2.9.7.
- Removal of the `v2_dev_runtime` rotation workaround.

**VERIFIED (actually exercised):**
- 37 focused renderer/fusion/retention tests, 40 registry tests, real-PDF
  rotation/marker verification, 8/8 native Tauri journeys, 2/2 USK identity and
  the six-page final cold run.

**NOT VERIFIED:**
- installed/frozen GUI and native Save As;
- real 180° corpus pages;
- OCR worker peak memory;
- independent review.

**LIMITATIONS:**
- the `9600` → `0096` recognition variant;
- OCR annotations remain advisory and include duplicate/partial reads;
- the accessible real corpus does not exercise every orientation.

**Final verdict:**

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
