# GENERALIZATION-4D — Evidence-Grounded Engineering Semantics and Cross-View Identity

**Status:** implemented in source, uncommitted, unreleased, **not independently reviewed**.
**Scope:** bounded stage-E semantic binding on real construction drawings; stage-F
preparation and truthful withholding. No installer, MAIN upgrade, USB change, push or
public distribution.
**Recorded:** 2026-11-07.

---

## 1. Source functions inspected and changed

### Inspected (authoritative production path)

| Area | Function / module |
|---|---|
| Native text and vector geometry | `extraction.py`, `page_geometry`, `spatial_geometry.py` (`SpatialIndex`, `Segment`, `Rectangle`, `near_box`, `closed_rectangles`) |
| Dimension-to-line correspondence | `dimension_annotations.py` (`_candidate_lines`, `_local_rectangles`, `_associate_geometry`, `_termination`, `_termination_anchor`) |
| Termination / structural-return evidence | `_termination`, `_termination_corroborated_boundaries`, `_termination_payload` in `dimension_subject_binding.py` |
| Stage-D geometric span identity | `dimension_subject_binding.py` (`build_subject_evidence`, stages A–E) |
| View segmentation and view-local coordinates | `drawing_views.py`, `view_segmentation.py`, `PageCoordinateFrame` |
| Printed labels, notes and callouts | `text_spans`, `text_blocks`, `references.py`, `view_references.py`, `tagged_dimensions.py` |
| Leader lines / endpoints | `tagged_dimensions._leader_candidates`, `SpatialIndex.near_point`, `near_box` |
| Grid / axis references | `grid_axes.py`, `grid_correspondence.py` |
| Section / detail reference markers | `references.py`, `view_references.py`, `markers`/`references` tables |
| Native element identity / connectivity | `spatial_geometry.rectangle_at`, `closed_rectangles`, `dimension_annotations._mark_association`, `_member_profile_association` |
| Engineering property representation | `dimension_annotations.PROPERTY_*`, `dimension_subject_binding.SUBJECT_CATEGORY_*` |
| Subject correspondence / comparator admission | `skill_dimension.py`, `native_dimension_comparison.py`, `duplicate_submission.py` |
| Results / reports / assistant | `desktop/bridge/bim_bridge.py` (`read_dimension_annotations`), `desktop/src/views/nidurstodur.ts`, `review_contract.py`, `reporting.py`, `review_assistant.py` |

### Changed

- `bim_review_engine/bim_engine/dimension_annotations.py`
  - Termination selection now ranks an extension line by the distance of its
    **own anchor coordinate** (the recorded boundary) before the old
    centre/length tie-break.
  - New `_component_designation_kind`, `_component_label_candidates`,
    `_leader_path_to_footprint`, `_leader_component_association`.
  - New association kind `leader_bound_component_designation` and property
    `component_extent_along_annotation_axis`.
  - The generic "same printed mark with different values" ambiguity rule now
    groups a leader-bound component by **direction**, so a plate's width and
    length are distinct extents while two different values in the same
    direction remain ambiguous.
  - `DIMENSION_ANNOTATION_VERSION` 2.11.0 → 2.12.0.
- `bim_review_engine/bim_engine/dimension_subject_binding.py`
  - New `leader_bound_component_designation` kind maps to
    `leader_bound_component_extent`.
  - Stage D now requires both termination anchors to bound the recorded span
    (1.0 pt); new reason `recorded_terminations_do_not_bound_the_recorded_span`.
  - Semantic identity key now includes the engineering direction.
  - New `cross_view_correspondence` record: withheld for a stage-E subject,
    not applicable without one. **No correspondence is admitted.**
  - `SUBJECT_BINDING_VERSION` 1.0.0 → 1.1.0; `EVIDENCE_STAGE_VERSION` 1.0.0 → 1.1.0.
- `bim_review_engine/bim_engine/constants.py`
  - `INDEX_RULE_VERSION` 2.9.7 → 2.9.8. The mutable Phase 5H/5I registry was
    re-baselined through the logged mechanism.
- `desktop/src/views/nidurstodur.ts` and `desktop/src/i18n.ts`
  - The DEV dimension evidence modal now shows `Sönnunarstig`, `Skilgreint efni`,
    `Staða efnis` and the semantic-subject evidence block.
- Tests:
  - New `tests/test_generalization_4d_leader_component.py` (7 tests).
  - Version assertions in the G4C/Q1/Q2/Q3 tests advanced to the new annotation
    and index-rule versions.
- Evidence:
  - `snapshots/generalization_4d/tools/reindex_and_measure.py`
  - `snapshots/generalization_4d/tools/build_evidence.py`
  - `snapshots/generalization_4d/raw-corpus-after.json`
  - `snapshots/generalization_4d/semantic-evidence.json`
  - `GENERALIZATION_4D_SEMANTIC_EVIDENCE.json`
  - `GENERALIZATION_4D_GROUND_TRUTH.json`

No new parser, semantic database, comparison engine, provider, OCR/VLM path,
scheduler, schema or migration was added.

---

## 2. Independent stage-D validation

The 82 G4C stage-D admissions were challenged before semantic authority was
extended.

**Method.** Every stage-D-or-higher row was recomputed from its persisted drawn
span, declared local denominator, native dimension line, two termination
segments and competing-span alternatives. The audit uses the production
geometry, not a copy of the subject logic.

**Finding.** Six plumbing rows (family `case-USK23070155`) paired a long
crossing extension/grid line **2.8–2.9 pt away** from the recorded boundary as
the second termination. The drawn stroke span was correct, but the persisted
"termination-bounded" evidence was not exact.

**Correction.** `_termination` now ranks extension lines by the distance of
their own constant coordinate from the recorded boundary before the old
centre/length tie-break. The affected rows now use the short witness line drawn
at the boundary.

**Guard.** The evidence layer fails closed with
`recorded_terminations_do_not_bound_the_recorded_span` when the two anchors do
not agree with the recorded boundaries within 1.0 pt.

**Result.**

| Measure | Baseline G4C | G4D after correction |
|---|---:|---:|
| Stage-D-or-higher rows | 82 | 82 (80 D + 2 E) |
| Source-consistent rows | 76 | **82** |
| Termination-anchor mismatches | 6 | **0** |
| Reconstruction failures | 0 | 0 |
| False stage-D subject bindings found | 0 | 0 |

The printed value is used only to validate the reconstructed span against the
local declared scale. It is **not** used to select the subject, label, leader or
footprint. The stage-E rule has no printed-value argument. The printed value can
still reject a scale-inconsistent candidate line under the pre-existing stage-C
rule, but it never selects the label, leader or footprint; the stage-E rule is
invoked only after the span is established.

**Human-review boundary.** All 82 rows were source-audited. The F.2/F.3 detail
page, the B1 034 framing/elevation page, the B1 035 slab/detail page and the
plumbing plan overview were visually inspected. The remaining rows were not each
visually inspected and are **not** reported as manually verified.

---

## 3. Semantic evidence and authority rules

The new stage-E rule is deliberately narrow and value-independent.

A dimension may bind to a component designation only when **all** of the
following hold:

1. The dimension is already a qualified stage-D span with a closed native
   footprint whose opposite edges coincide with the measured boundaries.
2. A native, non-title-block printed label is a standalone **explicit
   dimension-bearing designation**:
   - a standard structural profile size (`RHS 70x70x4`, `UNP 160`, …), or
   - an explicit material/thickness declaration (`Flatstál t=6mm`, …).
   Arbitrary alphanumeric text, a dimension value, a view heading and a
   free-prose note never match.
3. A real native solid leader stroke (width ≤ 1.2 pt) starts at the label and
   reaches the **exact** closed footprint boundary within a drafting tolerance
   (≥ 4 pt, 0.8 × text size).
4. The leader does **not** cross through the footprint interior. A leader that
   passes through the footprint to a component behind it is refused.
5. The label is outside the footprint and within 160 pt of it (a performance
   bound, not a semantic one).
6. Two different admissible designations reaching the same footprint are an
   explicit **ambiguity**, never a nearest-wins choice.

The raw printed label is preserved separately (`raw_label`), the normalized
identity is `COMPONENT:<view_key>:<COMPACT_LABEL>`, and the scope is
`view_component_designation`. The identity is **type-level within one view**,
not proof of a physical instance. The property is
`component_extent_along_annotation_axis`; direction is part of the identity key.
`comparison_eligible` and `comparison_admitted` remain false. Both admitted
stage-E rows use `boundary_basis=dimension_line_stroke`; no printed-value span
correction was applied to their boundaries.

The grammar currently covers two explicit drafting conventions: a standard
profile size and a `t=<n> mm` thickness declaration. A component named only by a
local word, a schedule code, or a different notation is not automatically
admitted; adding such a convention requires its own bounded grammar/admission
rule and validation. The material word is preserved, never interpreted into a
wall/beam/column category.

Stage F is prepared but **not admitted**: a qualified stage-E subject carries
`cross_view_correspondence.status =
withheld_no_validated_view_relationship` and an explicit list of the missing
independent evidence. A shared label or equal value is never correspondence.

---

## 4. Positive and negative real examples

### Positive (real drawing, family `case-USK24030047`, detail F.3)

- Source PDF SHA-256 `0a3ebf049e6a6ff1bbf2b77943ac80aa857d51e6a8fd24244640bfdecd62da04`, page index 3.
- View `SNIÐ F.3`, declared 1:10.
- Printed designation `Flatstál t=6mm` (material/thickness).
- Native leader `(639.84, 434.22) → (648.66, 455.94)`, width 0.54 pt, ending
  4.058 pt from the plate corner (tolerance 6.338 pt), no crossing.
- Closed component footprint `[650.28, 459.66, 706.98, 485.22]`; drawn face
  200.02 × 90.17 mm at 1:10.
- **90 mm** reading: boundaries `[459.66, 485.22]`, span 25.56 pt, scale error
  0.189 %, engineering direction H, identity key
  `0cb9f152969101f13e0606e8`.
- **200 mm** reading: boundaries `[650.28, 706.98]`, span 56.7 pt, scale error
  0.0125 %, engineering direction V, identity key
  `a395ada39ca2d40ff1edc3b5`.
- Both rows reach **stage E**, `leader_bound_component_extent`, with the same
  component identifier and two distinct extents. No comparison is written.

### Negative (real drawing)

1. **F.2 competing labels.** `Flatstál t=6mm` and `RHS 70×70×4` both have native
   leaders reaching footprint `[454.62, 464.4, 480.12, 505.5]`. The rule records
   `competing_semantic_candidates` and withholds stage E for the 90 mm and
   145 mm readings.
2. **F.3 RHS crossing.** The `RHS 70×70×4` leader crosses the plate and ends
   inside it; it designates the tube behind the plate and is refused.
3. **Plumbing legend symbols.** `U1`, `U2`, `K5`, etc. are near dimensions but
   are not leader-connected component designations; no binding.
4. **Damaged encoding.** `case-USK23020107` labels are Type0 Identity-H control
   glyphs; no readable designation; no binding.
5. **Same label, different detail.** F.2 and F.3 carry the same material label
   but different face dimensions; equal labels are not correspondence.
6. **Same component, two extents.** 90 mm and 200 mm are the component's width and
   length, not an equality or a discrepancy.
7. **Same value, different components.** Plumbing dimensions with equal printed
   values do not create a comparison because no semantic subject or cross-view
   correspondence is established.

---

## 5. Before/after stage-E results

| Stage | G4C baseline | G4D |
|---|---:|---:|
| A — printed value / no line | 1,835 | 1,835 |
| B — line + view/scale not complete | 361 | 361 |
| C — line + view/scale, span not qualified | 175 | 175 |
| D — measured geometric span | 82 | 80 |
| E — value-independent semantic subject | **0** | **2** |
| F — cross-view correspondence | 0 | 0 |

Totals: 2,453 annotations, 82 supported, 536 ambiguous, 1,610 observed, 220
refused, 469 pages, 496 views, 1 real comparison (equal), 0 findings.

The two stage-E rows are the F.3 plate's 90 mm and 200 mm face extents. The
F.2 rows remain stage D with an explicit ambiguity. No other family produced a
stage-E subject.

---

## 6. Stage-F correspondence evidence

**Status: not established. 0 admitted correspondences. 0 new comparisons.**

The corpus run persists no printed section/detail reference or view-reference
relationship for F.3, and no second view carries a dimension of the same plate.
The F.2 detail is ambiguous and its plate face is 90 × 145 mm, not 200 × 90 mm.
A shared material label and equal values were explicitly refused as
correspondence.

The exact missing evidence is recorded in
`GENERALIZATION_4D_GROUND_TRUTH.json` → `stage_f.required_next_evidence`:

1. a validated printed section/detail callout from the source view to F.3, and
2. a dimension of the same component in the source view, or a second
   independently admitted value-independent same-component subject in the target
   view, and
3. compatible property type/direction with independent local scale authority.

This is the honest boundary: stage E is complete as a bounded capability;
stage F is not proven by this corpus and was not fabricated.

---

## 7. New comparisons

**None.**

- The single real-corpus comparison remains the G4A duplicate-submission
  1445 mm equality.
- No stage-D-to-comparison shortcut was added.
- No stage-E subject was converted into a comparison.
- No finding was created.
- The F.2/F.3 different face dimensions were **not** treated as a discrepancy.

---

## 8. Wrong bindings and refusal reasons

| Case | Refusal reason | Outcome |
|---|---|---|
| F.2 two leaders to one footprint | `competing_semantic_candidates` | stage E withheld; both candidates preserved |
| F.3 RHS leader crosses the plate | leader-crossing check | no binding; plate stays with Flatstál |
| F.3 fastener/weld notes | designation grammar / crossing | refused |
| Plumbing legend symbols | no leader + not a component grammar | no binding |
| Damaged encoding | no readable designation | no binding |
| F.2 vs F.3 same label | not a validated relationship | stage F withheld |
| 90 vs 200 same plate | different direction/extent | no comparison |
| Six plumbing termination rows | anchor-boundary mismatch (before fix) | corrected; not silently accepted |

No wrong semantic binding was observed in the admitted set. The admitted set is
two rows; the rule is intentionally conservative.

---

## 9. Cross-family transfer

**Not proven.** Only one of the 19 families (`case-USK24030047`) contains the
full chain: stage-D span + explicit dimension-bearing designation + native leader
+ closed footprint. The other two families with stage-D spans have no readable
component designation (`case-USK23020107`) or only legend symbols near dimensions
(`case-USK23070155`). The remaining 16 families are image-only/mixed and produce
no stage-D span.

The grammar itself is family-agnostic. This corpus does not exercise it in a
second unrelated family, so the method is **not** claimed as general across
unrelated real drawing families yet.

---

## 10. Native application verification

The actual source Tauri/WebView2 application was exercised against isolated
`BIM_APP_ROOT` and `BIM_ENGINE_DATA_ROOT` roots under
`%TEMP%\kilo\g4d-app`, with an isolated WebView2 user-data folder. The CDP
target was the Tauri application window, not a user browser.

Verified:

- The isolated project loaded (20 pages / 4 files) and Results rendered.
- The DEV dimension evidence loaded 248 rows, 43 supported.
- The 90 mm row opened with `Sönnunarstig E`, `Skilgreint efni
  COMPONENT:...:FLATSTÁLT=6MM (leader_bound_component_extent)` and `Staða efnis
  Skilgreint`.
- The final 90 mm evidence showed direction **H** and identity key
  `0cb9f152969101f13e0606e8`.
- The semantic subject row showed `Sýnartenging / Ekki staðfest`, so the
  stage-F withholding is visible in Results, not only in JSON.
- The 200 mm row opened with the same identifier, stage E and a distinct
  identity key.
- The marked PDF pane showed the recorded source file and page.
- Results reported 0 comparisons and 0 findings for this family.

Not verified: installed/frozen GUI, native Save As, any provider/OCR/VLM path.

---

## 11. Performance and resource impact

Full cold re-index and detection of the 19-family corpus:

- **93.47 s** wall, **39.95 MB** peak tracemalloc.
- Largest family (`case-USK23070155`, 1,713 annotations): 37.81 s index,
  2.84 s detect.
- The stage-E family (`case-USK24030047`, 248 annotations): 8.34 s index,
  0.25 s detect.
- The label-to-footprint 160 pt prefilter was added after the first measurement;
  the plumbing detect time was 3.35 s before it and 2.66–2.84 s in the measured
  runs after it.
- The earlier G4C warm run was 21.91 s; the G4D run is a cold re-extraction
  after `INDEX_RULE_VERSION` 2.9.7 → 2.9.8, so the difference is dominated by
  forced re-indexing, not by per-annotation semantic work. A controlled
  warm/cold A/B with the old binary was not performed.

No unbounded loop, network call or new process was added. The leader search is
bounded by 160 pt label distance, 4 segments and 400 pt path length.

---

## 12. Remaining blockers and limitations

1. **No independent human review.** The positive interpretation is
   source-grounded and visually checked by the implementer, not independently
   human-reviewed.
2. **Stage F withheld.** No validated cross-view relationship exists in this
   corpus. The exact missing evidence is recorded above.
3. **Single-family stage E.** Cross-family transfer is not demonstrated.
4. **Label view membership is `None`.** The F.3 label sits in the parts-list
   area outside the segmented view; the native leader, not the label's view
   region, is the binding evidence.
5. **Only two admitted stage-E rows.** This is a capability proof, not a broad
   engineering ontology.
6. **Installed 0.9.5 / MAIN / USB / technical-drafter pilot untouched.** No
   installed GUI or native Save As was verified for this slice.
7. **No production installer, release, tag or push.**

---

## 13. Recommended next engineering implementation

The next bounded, evidence-based step is **stage-F correspondence from a
validated printed section/detail callout**, not a broader ontology:

1. Populate and validate the existing `references`/`view_references` path for
   the detail callouts (F.1/F.2/F.3) on this family.
2. Require a source-view observation of the **same component designation and
   property direction**; an equal value alone is insufficient.
3. Only then allow the existing `skill_dimension.compare_dimension_pairs` path
   to compare the two view-scoped readings, with the existing finding/review
   lifecycle and marked evidence.
4. Treat the F.2 ambiguity and the F.2/F.3 different face sizes as negative
   controls: they must remain refusals.

A second independent family with the same explicit evidence chain is required
before claiming general transfer.

---

## Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

The slice adds one bounded, value-independent stage-E semantic binding on real
construction drawings, corrects a reproduced stage-D termination-evidence
defect, preserves the separation between geometric span, component identity,
cross-view correspondence and admitted comparison, and refuses stage F rather
than fabricating it. It is not independently reviewed and is not a release.
