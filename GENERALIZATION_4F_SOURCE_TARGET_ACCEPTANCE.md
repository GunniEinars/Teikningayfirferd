# GENERALIZATION-4F — Source-Pointer Subject Localization and Cross-View Engineering Correspondence

- **Date:** 2026-11-07
- **Status:** implemented in source, uncommitted at the time of this record, unreleased
- **Independent review:** NOT performed. This document is the implementer's own verification record.
- **Scope:** one bounded extension of the existing printed-callout/view-reference path. No schema, comparator, provider, OCR/VLM, scheduler, packaging, installer or installed-data change.

---

## 1. Why this slice exists

GENERALIZATION-4E admitted five real printed same-page view references and
truthfully withheld subject-property correspondence where the source pointer's
engineering subject was unproven. The remaining gap was the relationship between
the **exact source geometry the callout points at** and the **target engineering
subject** shown in the referenced detail.

A printed view reference is not proof that every object in the referenced detail
is the object at the pointer. G4F therefore separates four facts that were
previously collapsed:

1. the printed view relationship (source view → target view);
2. what the source pointer actually reaches in native source geometry;
3. the single target component instance localized by the target view;
4. a same-instance property correspondence across the two views.

Only fact 4 may ever be comparison-ready, and G4F does not create a new
comparison even then.

---

## 2. Actual source changes and ownership

| File | Change | Why it is the narrowest owner |
|---|---|---|
| `bim_review_engine/bim_engine/source_pointer.py` | **new** | Localizes an admitted callout's native pointer to source drawing geometry. It is a small geometric classifier, not a relationship graph, comparator or store. |
| `bim_review_engine/bim_engine/dimension_subject_binding.py` | extends `cross_view_correspondence_payload` | The existing stage-F authority owner. Adds source-pointer evidence, scope and the explicit region/assembly outcome. |
| `bim_review_engine/bim_engine/dimension_annotations.py` | extends `_bind_cross_view_relationships` | The existing persisted-evidence owner. Selects source stage-E subjects only when their footprint is the pointer-localized component; persists source-pointer and stage-F scope on the target annotation. |
| `bim_review_engine/bim_engine/view_references.py` | read-only projection extension | The existing view-reference owner. Surfaces the persisted stage-F/source-pointer evidence without re-running detection. |
| `desktop/bridge/bim_bridge.py` | passes the new projection fields | The bridge already builds the custom link record; the new fields must cross the same boundary. |
| `desktop/src/types.ts`, `desktop/src/views/nidurstodur.ts`, `desktop/src/i18n.ts` | additive UI fields | The Results view-reference inspector and dimension inspector are the truthful surfaces. |
| `bim_review_engine/bim_engine/constants.py` | `INDEX_RULE_VERSION` 2.9.9 → 2.9.10 | Existing indexes must re-queue so the new evidence is rebuilt. The Phase 5H/5I registry was re-baselined through the logged mechanism. |
| `bim_review_engine/bim_engine/dimension_annotations.py` | `DIMENSION_ANNOTATION_VERSION` 2.13.0 → 2.14.0 | The persisted annotation evidence shape changed. |
| `bim_review_engine/bim_engine/dimension_subject_binding.py` | `SUBJECT_BINDING_VERSION` / `EVIDENCE_STAGE_VERSION` 1.2.0 → 1.3.0 | Stage-F authority changed. |
| `bim_review_engine/bim_engine/view_references.py` | `VIEW_REFERENCE_VERSION` 1.2.0 → 1.3.0 | The embedded link identity gained the read-only stage-F fields. |
| `bim_review_engine/tests/test_generalization_4f_source_pointer.py` | **new** 24 tests | Localization, stage-F authority, binding boundary and projection index. |
| `snapshots/generalization_4f/tools/` | measurement and GUI evidence tools | Reproducible, disposable-copy only. |

No second relationship graph, comparison engine, results store or schema was
created.

---

## 3. Source-pointer localization method

`localize_source_pointer` is value-blind and deterministic:

1. **Callout ink is excluded first.** The callout detector's own native leader
   strokes are removed by exact endpoint identity and by collinear-contiguous
   identity. Without this, a pointer next to its own balloon would localize to
   the balloon ink (measured distance 0.045 pt in the real F.3 case).
2. **Bounded local context.** Native strokes within 240 pt of the pointer are
   collected deterministically; a bounded connected-component pass groups them
   by shared endpoints, T-junctions and a small drafting gap (8 pt).
3. **Component candidates.** Closed native footprints in the local group are
   found with the existing `SpatialIndex.closed_rectangles`. Nested double-line
   drafting (≤ 4 pt) is one component; a larger nested footprint remains a
   distinct competing component.
4. **Classification.** The pointer must lie **inside** a closed component or
   within 12 pt of its edge for `localized_component`. More than one candidate
   is `ambiguous_source_components`. Native geometry without a single closed
   footprint is `localized_region` (region/assembly context). A pointer with no
   native contact within 6 pt is `pointer_not_on_native_geometry`, recorded with
   the nearest non-contact distance rather than snapped to the nearest line.

Constants and evidence (`SOURCE_POINTER_VERSION` 1.0.0) are bounded and recorded
in the payload. The classifier never uses the printed dimension value and never
writes a comparison.

### Real F.3 localization (independent measurement)

- callout bbox stored frame: `[579.2, 756.4, 616.9, 814.1]`
- pointer tip: `(592.86, 756.42)`
- nearest non-callout native drawing distance: **2.98 pt**
- nearest callout-ink distance: **0.045 pt** (excluded)
- pointer lies inside a drawn narrow member band; no closed component footprint
  was found in the local group
- status: **`localized_region`**, region bbox `[290.94, 544.86, 832.56, 1003.74]`,
  53 local strokes, 0 closed components

The human-reviewed interpretation is the vertical gable post and its base
connection immediately above the printed concrete-slab note. The pointer is not
snapped to the nearest element by proximity; it is localized to the geometry its
own leader reaches.

---

## 4. Target-side correspondence method

The existing G4E target evidence is reused unchanged:

- the callout must be an admitted native balloon whose label equals exactly one
  printed target view heading;
- the target view must reduce to exactly one stage-E component instance;
- a same-instance property pair requires an equal value-independent type identity
  (category + non-empty printed type label) and a compatible property/direction;
- the printed value is never used to select or admit the correspondence.

G4F adds only this: the **source** stage-E subject must now be bound to the
pointer-localized component by its persisted `footprint` (IoU ≥ 0.5 or coverage
≥ 0.7). A text bbox is deliberately never used. A nearby source subject whose
footprint is a different component is not promoted.

For F.3 the target view reduces to one admitted instance: `FLATSTÁL T=6MM`, with
the 90 mm and 200 mm component extents. The source pointer does not localize a
component of that type; it localizes the gable post/base connection. The
correspondence is therefore **region/assembly**, not same-instance.

---

## 5. Conservative stage-F authority

`cross_view_correspondence_payload` now returns an explicit
`correspondence_scope` and `region_correspondence_admitted`:

| Outcome | Scope | Subject identity | Comparison |
|---|---|---|---|
| `cross_view_subject_correspondence_admitted` | `component_property` | admitted | false (unchanged) |
| `view_and_component_correspondence_admitted_property_pair_withheld` | `component` | withheld | false |
| `region_or_assembly_correspondence_admitted` | `region_or_assembly` | withheld | false |
| `withheld_source_and_target_components_differ` | `region_or_assembly` | withheld | false |
| `withheld_source_pointer_has_competing_components` | `view_only` | withheld | false |
| `view_correspondence_admitted_source_pointer_unlocalized` | `view_only` | withheld | false |
| `withheld_target_has_no_admitted_component_instance` | `view_only` | withheld | false |
| `withheld_page_identity_authority_unproven` | (subject-level gate) | withheld | false |

The page-identity gate now applies only when a subject-level correspondence is
being claimed; a region/assembly relationship does not require the sheet number
and is not silently downgraded by that gate.

---

## 6. Real positive and negative cases

### Positive real case

One F.3 callout, two target annotations (90 mm and 200 mm extents), both now
record **region/assembly correspondence** with an explicit source-pointer
localization and subject identity withheld. This is a real improvement in
evidence-grounded understanding: the engine now knows *what the callout points
at* (a real gable-base region), not just which two views the label links.

### Real refusal

The same F.3 relationship remains **not a same-instance subject** because the
source region is a gable post/base connection while the target's admitted
component is a flat steel plate. The comparison status is still `refused`. This
is the correct abstention, not a missed measurement.

### Other real callouts

B.1, F.1, F.2 and H.1 each admit a target view but have no target stage-E
component instance, so they remain view relationships only.

---

## 7. Quantified real-corpus outcomes (19 preserved families)

| Metric | G4E baseline | G4F after |
|---|---:|---:|
| annotations | 2,453 | 2,453 |
| supported | 82 | 82 |
| views | 496 | 496 |
| admitted local callout references | 5 | 5 |
| target annotations withheld at stage F | 2 | 0 |
| region/assembly stage-F admissions | 0 | **2** |
| same-subject stage-F admissions | 0 | 0 |
| source-pointer region localizations | — | **2** |
| source-pointer component localizations | — | 0 |
| false source-pointer localizations | — | **0** |
| comparisons | 1 | 1 (G4A 1445 equality preserved) |
| findings | 0 | 0 |
| false comparisons / false findings | 0 | **0** |

The three callouts without a target stage-E subject are not counted as subject
correspondences. Their view relationships remain persisted and truthful.

---

## 8. Negative and adversarial qualification

`bim_review_engine/tests/test_generalization_4f_source_pointer.py` (24 tests)
covers, through the production localizer and the production binding boundary:

- pointer inside one closed component → component;
- pointer on an open drawing line → region;
- pointer in empty space → explicit refusal, not the nearest line;
- pointer between competing components → ambiguous;
- callout's own leader and a contiguous collinear leader stroke excluded;
- double-line drafting collapsed to one component;
- nested but distinct footprints remain competing;
- missing pointer → explicit refusal;
- value-blind and frame-stable localization;
- region localization admits region but not subject identity;
- unlocalized pointer withholds even the region relationship;
- competing source components withheld;
- same-type component admitted **without** a comparison;
- different component types are not the same instance;
- same type but different direction withholds the property pair;
- a nearby unrelated source subject is not promoted;
- no native contact records an explicit refusal;
- the persisted stage-F evidence is indexed by the view-reference projection;
- the real callout detector still admits the view relationship.

No false same-instance relationship is created by equal values.

---

## 9. Comparisons genuinely admitted

**Zero new comparisons.** The existing V1 comparison path and the G4A duplicate
equality (1,445 mm = 1,445 mm) are unchanged. G4F deliberately does not wire a
stage-F relationship into a comparison: the one real region-level relationship
has no comparable property on both sides, and the task explicitly forbids
fabricating a comparison to meet a target.

---

## 10. Transfer across independent project families

The preserved corpus contains **one** real family with dotted printed detail
labels. It does not contain a real callout whose pointer targets a component that
is independently labelled and dimensioned in the target detail, so a real
same-subject stage-F admission is not available.

Transfer of the localization rule is proven by 24 synthetic production-pipeline
scenes (closed components, open regions, empty space, competing candidates,
leader exclusion, double-line drafting, nested distinct components, value-blind
stability, and same/different-type binding). Cross-family transfer is **not**
claimed from a second real family.

---

## 11. Native Tauri/WebView2 and report verification

The actual source Tauri/WebView2 debug app (`npm run tauri dev`) was exercised
against isolated roots:

- `BIM_APP_ROOT=%TEMP%\kilo\generalization_4f\gui\app`
- `BIM_ENGINE_DATA_ROOT=%TEMP%\kilo\generalization_4f\gui\engine`
- `WEBVIEW2_USER_DATA_FOLDER=%TEMP%\kilo\generalization_4f\gui\webview2`
- WebView2 CDP port 9336; verified target `http://127.0.0.1:1420/`
- MAIN user data was never touched.

Verified journeys:

1. The production extract → index → detect path built the real family
   (20 pages, 4 PDFs, 248 annotations, 5 callouts).
2. Results and the **Teikningatengsl** inspector opened; the F.3 row was
   selected and the detail modal showed both PDF panes on the same file/page
   with one evidence marker per pane.
3. The modal displayed **Stig F — samsvörun: Svæðis-/samsetningartengsl** and
   **Staðsetning bendils: Svæði / samsetning · Fjöldi eininga: 0**.
4. The comparison row still showed **Hafnað** (refused).
5. The deterministic assistant answered “Hversu margir samanburðir voru
   gerðir?” with “Engir samanburðir eru skráðir í gildandi niðurstöðu.
   Samanburðir í gildi: 0.”
6. Switching to the isolation-control project showed **0 view links** and no
   F.3 evidence.
7. An app restart preserved the F.3 region/assembly evidence.
8. Both production report builders rendered the same isolated run
   (management 4 pages / 117,094 bytes; detailed 5 pages / 143,252 bytes).
9. Zero provider requests.

The native Save As dialog was **not** automated; that is recorded as NOT
VERIFIED for this slice.

---

## 12. Runtime and memory

The 19-family real-corpus re-index + detect on disposable copies took **123.41 s**
wall with **39.97 MB** peak `tracemalloc`. The F.3 family alone took 10.46 s
index + 0.32 s detect. Localization adds one bounded local `SpatialIndex` and
connected-component pass per admitted callout; it adds no page render, provider
call or OCR inference.

---

## 13. Remaining limitations

- Only one real family supplies dotted detail labels; no real same-subject
  callout exists in the preserved corpus.
- The F.3 pointer reaches a drawn member band that the existing closed-rectangle
  detector does not qualify as a closed component; the honest outcome is
  region/assembly context.
- The F.3 source view region is a title/scale declaration anchor, not a
  drawing-area frame; the pointer-localized geometric region is the bridge.
- Callouts without a target stage-E subject do not persist a source-pointer
  localization on an annotation because no target annotation exists.
- No new comparison is created; the G4A equality and the review state are
  preserved.
- Native Save As, the installed/frozen 0.9.5 app, MAIN data, the USB copy and
  the release channel were not touched or re-verified.

---

## 14. Next highest-value engineering improvement

Bind a pointer-reached **drawn member band** as a component when it is bounded by
two long parallel native strokes and closed by real transverse strokes, without
using the printed value. That would turn the F.3 region-level result into an
explicit **different-component** refusal (post vs plate) and would let a future
same-subject callout be proven rather than withheld. It must remain value-blind,
preserve competing-candidate refusals, and never admit a comparison by proximity
alone.

---

## 15. Verification record

### PROVEN (observed directly)

- The F.3 pointer tip is 2.98 pt from the nearest non-callout native drawing
  stroke and 0.045 pt from its own leader; the leader exclusion is necessary.
- The pointer localizes a region with 53 local strokes and no closed component.
- The target view reduces to one admitted `FLATSTÁL T=6MM` instance with 90 mm
  and 200 mm extents.
- The real corpus is unchanged at 2,453 annotations / 82 supported / 496 views /
  5 callouts / 1 comparison / 0 findings.
- The bridge, view-reference projection and native Results inspector all show
  `region_or_assembly_correspondence_admitted` for F.3.
- The assistant reports 0 comparisons.
- Project switching and app restart preserve truthful, run-scoped evidence.
- Both report builders render the isolated run.

### IMPLEMENTED

- `bim_engine/source_pointer.py` and the bounded integration described in §2.
- Explicit stage-F scope/authority and source-pointer projection.
- Additive UI and bridge surfaces.
- 24 synthetic regression tests.
- Version advances and the logged Phase 5H/5I rebaseline.

### VERIFIED (actually exercised)

- `python -m pytest` G4A–G4F, dimension annotation, spatial, view-reference,
  CORE-Q1/Q2/Q3/Q6/Q7 tests: **185 passed**; version-pin updates: **78 passed**.
- Desktop typecheck; layout contract **146/146**; analysis, analysis-copy and
  assistant-context contracts.
- Rust **173 passed + 3 integration** (1 ignored).
- Packaging installer-hook, release-publish and qualification contracts.
- Isolated full Python suite (post-fix): **253 files, 3,027 passed / 9 skipped /
  4 failed**, 0 crashes, 0 timeouts. The four failures are:
  `test_detection.py::test_package_has_no_network_or_ai_imports` (the documented
  pre-existing `run_liveness.py: socket` audit failure), two documented OCR
  title-block identity failures in `test_real_drawing_verkis_regression.py`, and
  one load-dependent `max_active >= 2` concurrency observation in
  `test_stage4c2_worker_pilot.py` whose engineering-equivalence,
  no-duplicate-work and provider-count assertions all passed; that file passes
  **12/12 in isolation**. The five real/OCR test files that exit 5 are skipped
  qualification tests, not failures.
- Real-corpus re-index/detect on all 19 families.
- Actual source Tauri/WebView2 app journeys listed in §11.

### NOT VERIFIED

- Native Save As from the installed/source report dialog.
- The installed/frozen 0.9.5 application and a genuine upgrade.
- A second real project family with a same-subject callout.
- Independent adversarial review.

### LIMITATIONS

- Region/assembly is the highest defensible stage for the only real target-bearing
  callout in the preserved corpus.
- No new comparison or finding is created.
- The drawn-member closed-footprint gap is documented as the next bounded slice.

---

## Verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

This is the implementer's own verification record. It is not an independent
review, not human certification and not a release gate.
