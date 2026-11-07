# GENERALIZATION-4C — Termination-Grounded Dimension Membership and Value-Independent Subject Binding

**Status:** implemented in source, committed locally, unreleased, not pushed and
**not independently reviewed**.

**Scope:** determine *what a printed dimension geometrically measures* from
native source geometry, independently of the printed value. Expose the verified
geometric span and explicitly withhold semantic engineering identity where it is
not defensible. The accepted 0.9.5 installed application, MAIN data, the USB
copy and the release channel were not touched and no installer was built.

---

## 1. What was asked and what was delivered

GENERALIZATION-4B separated 15/15 manually identified views and correctly
assigned 30/30 sampled dimensions to their views, but produced **0**
value-independent engineering subject bindings. G4C closes the next gap:

- every annotation now persists an explicit **A–G evidence stage** and a
  **geometry-only identity** for the span it measures;
- a label printed in a gutter may be attributed from the **measured dimension
  line, both terminations and the extension-line far endpoints** instead of its
  text position;
- the printed value is recorded as documentary evidence and is **never used to
  select or rank the subject**;
- generic geometry stays a `generic_geometric_span`; it is never called a wall,
  beam, column or opening;
- on the real corpus **82 dimensions** now have an admitted, source-audited
  value-independent geometric subject, up from **0** in G4B;
- **0** semantic engineering subjects were admitted, because no explicit
  value-independent printed subject exists for those spans. That is a truthful
  withholding, not a failure hidden behind confidence scores.

---

## 2. Function-level inventory (existing owners reused)

| Area | Existing owner / function | G4C use |
|---|---|---|
| Native dimension extraction | `dimension_annotations.detect_dimension_annotations` | builds every annotation and calls the new evidence pass |
| Candidate dimension line | `dimension_annotations._candidate_lines`, `_LineCandidate` | unchanged line reconstruction; geometry is reused |
| Terminations | `_termination`, `_termination_corroborated_boundaries`, `_Termination` | unchanged extension-line/tick detection and scale-corrected boundaries |
| Footprint association | `_associate_geometry`, `SpatialIndex` | unchanged; never promoted to a semantic label |
| Printed marks / profiles / view headings | `_mark_association`, `_member_profile_association`, `_view_heading_association` | reused only when they already provide a value-independent identity |
| View detection | `drawing_views.detect_drawing_views`, `_assign`, `_assign_segmented`, `ViewAssignment` | unchanged; explicit relationships are never overridden |
| View segmentation | `view_segmentation` (`VIEW_SEGMENTATION_VERSION` 1.0.0) | unchanged; `geometry_cluster` regions are the only regions the new gutter rule uses |
| Native geometry | `SpatialIndex`, `page_geometry` | unchanged; no new geometry pipeline |
| Comparison admission | `native_dimension_comparison`, `skill_dimension.compare_dimension_pairs` | unchanged; G4C never writes a comparison or finding |
| Duplicate submissions | `duplicate_submission` (G4A) | unchanged; regression re-run |
| Subject projection | `view_references` | unchanged; G4C persists its evidence in the existing annotation row |
| Grid / reference relationships | `grid_axes`, `grid_correspondence`, `view_references` | unchanged; no stage-F correspondence is invented |

New production owner: `bim_engine/dimension_subject_binding.py`
(`SUBJECT_BINDING_VERSION` 1.0.0, `EVIDENCE_STAGE_VERSION` 1.0.0):

- `build_subject_evidence(...)` — pure A–G stage classification, geometry-only
  identity, competing-span detection and admission/refusal reason;
- `termination_anchor(...)`, `extension_far_point(...)` — the termination
  boundary and the extension-line endpoint that reaches the element;
- `_semantic_subject(...)` — accepts only an existing value-independent printed
  mark/profile/view-heading subject; a value-paired size note is preserved but
  marked value-dependent and cannot reach stage E;
- `_competing_spans(...)` — alternative scale-consistent boundary pairs for the
  same printed value.

New helpers in `dimension_annotations.py`:

- `_resolve_view_from_dimension_geometry`, `_dimension_geometry_points`,
  `_termination_crosses_dimension`, `_geometry_membership_assignment` — the
  gutter-label membership rule;
- `_subject_evidence_for` — computes the final evidence after all existing
  post-processing rules have settled.

New tests: `tests/test_generalization_4c_subject_binding.py` (16 tests).

---

## 3. Evidence stages and persistence

Each `dimension_annotations.evidence_json` now contains `geometric_subject` with:

| Stage | Meaning | Qualified on the real corpus |
|---|---|---|
| A | printed value recognised | 2,453 |
| B | dimension line and a termination at **both** boundaries | 618 |
| C | exactly one view with an explicit view-local scale | 257 |
| D | measured geometric span established (B + C + scale agreement + no competing span + native origin) | **82** |
| E | value-independent engineering property/subject | **0** |
| F | cross-view subject correspondence | 0 (withheld) |
| G | comparison admitted | 0 (owned by the existing comparison pass) |

The persisted record includes:

- `stages` A–G with `qualified` and a reason code;
- `geometric_subject.identity_key` — SHA-256 over page, view, coordinate frame,
  orientation, termination-bounded boundaries and denominator only;
- `measured_boundaries`, `span_pt`, `span_mm`, `mm_per_pt`, `scale_denominator`,
  `scale_error`, `boundary_basis`, `evidence_origin`;
- every termination and extension-line segment plus its far point;
- `semantic_subject` or `null` with an explicit withheld reason;
- `competing_geometric_spans`, `competing_semantic_subjects`;
- `admission`, `admission_reason`, `printed_value_used_for_subject_selection=false`,
  `comparison_admitted=false`.

`DIMENSION_ANNOTATION_VERSION` is **2.11.0**. `INDEX_RULE_VERSION` remains
2.9.7 and schema v18 is unchanged. Existing indexed runs are not silently
reinterpreted; a new analysis or an explicit re-index applies the layer.
No new table, no second result store, no migration.

Stage D deliberately checks the annotation's own **unambiguous** status
(`status=supported`), the native evidence origin and the absence of a competing
scale-consistent boundary pair. An OCR-origin annotation remains documentary
advisory evidence even when native geometry is nearby; it never becomes a G4C
physical measurement.

---

## 4. View membership from measured geometry

G4B used text location and region containment/proximity. G4C adds a narrow,
conservative recovery:

1. only an annotation whose label could **not** be assigned (`view_key is None`)
   is retried;
2. only independently segmented `geometry_cluster` views participate;
3. the candidate's two termination anchors are tested against one view; if the
   two extension-line far endpoints are available, they must be in the **same**
   view;
4. a crossing grid/extension stroke makes the boundary two-sided and therefore
   ambiguous — the retry refuses;
5. the candidate lines are recomputed with the resolved view's own scale and the
   geometry membership must re-verify with the same unique view;
6. the resolved assignment is `dimension_line_geometry` with the view's printed
   declaration as authority.

A valid explicit view relationship is never overridden by proximity. A label
inside a region keeps its existing assignment; the new rule only recovers a
previously unresolved label.

**Real result:** `dimension_line_geometry` assignments on the real corpus =
**0**. This is not a hidden failure: the re-index audit shows no unresolved
label on a multi-segment page whose measured geometry belongs unambiguously to
one view. G4B's memberships already covered the real labels. The rule is proven
on a production-path synthetic PDF and on direct production-pipeline tests
(`test_gutter_label_is_attributed_from_its_dimension_geometry`,
`test_dimension_connecting_two_views_is_not_recovered`). It will apply to a
future page where a label is truly in a gutter.

---

## 5. Independent real-drawing ground truth

Record: `GENERALIZATION_4C_GROUND_TRUTH.json`. It contains **18 real cases from
5 independent families**, plus 4 synthetic adversarial cases. Each case records
the printed value, page index, source SHA-256, rotation, local scale, span in
points, independently recomputed millimetres, dimension-line coordinate,
measured boundaries, termination kinds and the reviewer label.

The truth source is the reviewer's reading of the printed value, the nearby
printed note and the recorded native geometry. The engine's stage/admission is
recorded for comparison and is **not** the truth source.

| Group | Cases | What was verified |
|---|---|---|
| Positive geometric spans | 10 | value = `span_pt × (25.4/72) × local scale` within 2 %; both terminations and the line exist; the span is a real structural extent; semantic identity withheld |
| Negative / refusal | 8 | missing local scale, scale-cohort mismatch, repeated same-value readings and no value-based subject; all refused truthfully |
| Semantic withheld | 9 | a printed note may suggest a slab/member, but binding it would pair the note with the dimension by value; stage E is withheld |
| Comparison | 1 | the G4A duplicate-submission 1445 mm equality remains admitted |
| Synthetic adversarial | 4 | gutter recovery, two-view refusal, same value/different span and same span/different value |

No client drawing text, project address, rendered image or note verbatim is
stored in the ground truth. Coordinates are stored-frame geometry.

### Source audit of every stage-D record

`snapshots/generalization_4c/audit-subject-evidence.json` re-reads the preserved
native geometry for all 82 stage-D annotations:

| Check | Result |
|---|---|
| printed value text exists on the page | 82 / 82 |
| both termination segments exist in `page_geometry` | 82 / 82 |
| a collinear dimension-line stroke spans the recorded boundaries | 82 / 82 |
| `span_pt × (25.4/72) × denominator` reproduces the printed value | 82 / 82 |
| explicit view present | 82 / 82 |
| same geometric span with different printed value (identity collision) | **0** |

This is source consistency, not a substitute for human review of all 82. Ten
positive cases were independently read; the remainder pass the source audit.

---

## 6. Before/after quantitative results

Corpus: the preserved `generalization-1` families, re-indexed on disposable
copies from the unchanged original PDFs. 19 families, 469 pages.

| Metric | G4B baseline | G4C |
|---|---|---|
| Families with native annotations | 8 | 8 (11 image-only families still have none) |
| Annotations | 2,453 | 2,453 |
| Qualified line + 2 terminations (stage B) | not persisted as a stage | 618 |
| Qualified view-local membership (stage C) | not persisted as a stage | 257 |
| Admitted value-independent geometric spans (stage D) | **0** | **82** |
| Distinct value-independent geometric identities | 0 | **82** |
| Value-independent semantic subjects (stage E) | 0 | **0** |
| Identity collisions (same span, different value) | not measurable | **0** |
| Admitted comparisons | 1 (G4A) | **1 (G4A, equal)** |
| Different comparisons / false comparisons | 0 | **0** |
| Findings | 0 | **0** |

Per family (see `GENERALIZATION_4C_SUBJECT_EVIDENCE.json` for the full table):

| Family | Annotations | B | C | D admitted | E | Comparisons |
|---|---:|---:|---:|---:|---:|---:|
| `case-USK23020107` (damaged text encoding) | 112 | 28 | 28 | 28 | 0 | 0 |
| `case-USK23050295` | 3 | 0 | 0 | 0 | 0 | 0 |
| `case-USK23070155` (duplicate submission) | 1,713 | 45 | 45 | 11 | 0 | 1 equal |
| `case-USK23080234` (1:10 detail cohorts) | 188 | 176 | 130 | 0 | 0 | 0 |
| `case-USK23100364` | 26 | 12 | 0 | 0 | 0 | 0 |
| `case-USK24020089` | 161 | 126 | 9 | 0 | 0 | 0 |
| `case-USK24030047` (multi-view) | 248 | 229 | 45 | 43 | 0 | 0 |
| `case-USK24100226` | 2 | 2 | 0 | 0 | 0 | 0 |
| 11 image-only/mixed families | 0 | 0 | 0 | 0 | 0 | 0 |

The 11 image-only families are a truthful limitation: without native vector
geometry and a printed scale there is no deterministic geometric span. OCR was
not enabled in this native qualification and no OCR-only comparison was
fabricated.

---

## 7. False bindings and refusals

- **False geometric subjects:** 0 found among the 10 independently reviewed
  stage-D cases; 0 identity collisions among all 82; 0 comparisons/findings.
- **False semantic subjects:** 0 created, because 0 semantic subjects were
  created. No wall/beam/column/opening label was invented from generic
  geometry.
- **Refusals:** 2,371 annotations with `admission=refused`:
  - 1,835 fail at stage A/B (no qualified line/termination or no printed value);
  - 361 have a line/termination but no qualified view-local scale;
  - 175 have a qualified view but the printed value does not agree with that
    view's scale, the annotation is not unambiguously supported or the evidence
    is OCR-origin.
- **Repeated values:** the 500/500 and 250/250/250 families produce no subject
  and no comparison. Value equality is never treated as identity.
- **Different values on one span:** 0 observed on the real corpus; the unit
  test proves the identity is value-free and a competing value is recorded
  rather than silently resolved.

---

## 8. Transfer across unrelated families

- `case-USK23020107` is the damaged-encoding family (Type0 Identity-H control
  glyphs). The dimension values are still recognised and 28 geometric spans are
  admitted; the garbage text is never used as a subject.
- `case-USK23080234` has 1:10 detail cohorts and repeated 500/700/750 values;
  the engine refuses scale mismatches instead of borrowing the wrong cohort.
- `case-USK24020089` has repeated detail values and no qualified local scale;
  all are refused.
- `case-USK23070155` is the independent archive duplicate-submission family; the
  existing G4A equality is preserved.
- `case-USK24030047` is the multi-view family; 43 spans are admitted and the
  G4B view separation is unchanged (36 views, 21 view-scope, 15
  `geometry_cluster`).

No family ID, building name, exact special-case rectangle or project-specific
pattern is hardcoded in the production rule. No previously inspected drawing is
called blind. No untouched family was available in this preserved corpus, so a
genuine blind test is **not claimed**.

---

## 9. Comparison admission and regression

- The G4A duplicate-submission path was re-run through the production
  extract → index → detect path on `case-USK23070155`: 1 admitted pair, **1
  equal comparison**, 0 different, 0 findings, 5 truthful refusals. The
  1445 mm equality is unchanged.
- G4B view segmentation is unchanged on `case-USK24030047`: 36 views, 21
  view-scope, 15 `geometry_cluster`, 248 annotations, 43 supported, 0
  comparisons, 0 findings.
- No new comparison or finding was created by G4C. The comparison admission
  code path was not modified.
- Project/run isolation was exercised through the isolated source app: only the
  one registered project was visible; no production root write occurred.
- Drawing rotation: the admitted spans include `/Rotate 90` and `/Rotate 270`
  pages; coordinates remain in the stored CropBox frame and the reviewer labels
  were checked on the rotated pages.
- Existing findings/reviewer decisions: the corpus run has 0 findings and 0
  comparisons, so there was no decision to preserve. The review service was not
  modified.

---

## 10. Native UI and provenance behavior

The actual source Tauri/WebView2 debug app was launched with isolated
`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` under
`%TEMP%\kilo\generalization_4c\gui`; target `http://127.0.0.1:1420/`, CDP
`127.0.0.1:9335`.

| Check | Result |
|---|---|
| Isolated project | `G4C Subject Binding`, 4 PDFs, 20 pages, one run, one project visible |
| Results | `Lokið`, 20/20 pages, 0 findings, 0 comparisons, `Hlutaþekja`, model 1.7.0 |
| Provider | 0 configured / 0 attempted / 0 responses |
| Deterministic assistant | “Engir samanburðir eru skráðir í gildandi niðurstöðu. Það staðfestir ekki að teikningasafnið sé gallalaust.”; counts 0/0/0 |
| Reports | management 4 pages / 117,075 bytes; detailed 5 pages / 143,244 bytes, built by the production report builder from the same persisted run |
| Marked evidence / review persistence | not applicable (0 findings, 0 comparisons) |
| New evidence presented as a finding/comparison | no |

An earlier isolated launch emitted a Windows job-object warning
(`could not assign bridge child ... Access is denied (os error 5)`); the final
launch did not reproduce it and both runs completed. It is an environment
permission warning, not a G4C change, and it is **not** treated as a pass.

The new evidence is persisted in `dimension_annotations.evidence_json`; it is
not yet surfaced as a separate Results/PDF section. Results and both reports
remain truthful because they do not claim a subject the evidence does not
support.

---

## 11. Performance and resource impact

- Full 19-family re-index on disposable copies: **21.91 s** wall (469 pages,
  2,453 annotations), including index + detection; per-family timings are in
  `snapshots/generalization_4c/raw-corpus-after.json`. A repeat run on the same
  machine measured **16.44 s**; both are recorded, and neither includes the
  optional reviewer render.
- The new evidence pass is O(annotations): one geometry-only SHA-256, a small
  dict and at most a handful of deterministic comparisons per annotation. It
  adds no geometry scan, database write, provider call, OCR inference, model
  call, scheduler change or extra report work.
- Peak memory was **not** instrumented; this is recorded as a limitation rather
  than estimated.
- The gutter retry recomputes candidate lines only for an unresolved label and
  only when a `geometry_cluster` view exists; it is bounded and absent on the
  real pages re-run here.

---

## 12. Test evidence

Focused:

```powershell
cd bim_review_engine
python -m pytest tests/test_generalization_4c_subject_binding.py -q
python -m pytest tests/test_generalization_4b_view_segmentation.py `
  tests/test_generalization_4a_duplicate_submission.py `
  tests/test_core_q1_detection_quality.py tests/test_core_q2_subject_identity.py `
  tests/test_core_q3_view_label_classification.py tests/test_core_q4_footprint_recovery.py `
  tests/test_core_q5_cross_drawing_binding.py tests/test_core_q6_view_reference_consistency.py `
  tests/test_core_q7_comparison_relationship_truth.py tests/test_core_q10_grid_axes.py -q
```

- New G4C tests: **16 passed**.
- Focused regression batch including G4C: **172 passed** (156 neighbouring
  tests plus 16 G4C).
- OCR group (`test_ocr*`, `test_offline_core1*`, `test_wp1_project_metadata_ocr*`):
  **172 passed, 9 skipped** (environment-gated real-model tests skipped).
- Isolated per-file suite (`tools/run_suite_isolated.py`, fresh process per
  file): **250 files, 2,993 passed, 9 skipped, 3 failed, 0 crashes, 0 timeouts**
  in 1,522.1 s. The three failures are the documented pre-existing baseline
  failures below; the G4C file passes 16/16. This is per-file coverage, not a
  single-process full-suite pass and not proof of long-lived native-process
  safety. See `snapshots/generalization_4c/suite-isolated.json`.

**Two outstanding OCR failures — classification:** both are the pre-existing
baseline failures already recorded by G4B, not regressions:

- `tests/test_real_drawing_verkis_regression.py::test_merged_ocr_verkis_label_recovers_project_metadata`
- `tests/test_real_drawing_verkis_regression.py::test_rotated_ocr_verkis_rows_use_mirrored_reading_frame`

Both fail because `identity.full_identifier` is `None` under the title-block
authority policy (`labelled_field`, `single_admitted_candidate`,
`field_context`). They were **reproduced on a clean HEAD checkout** (extracted
with `git checkout-index`, outside the G4C working tree): the same 2 failed and
9 passed. The test module imports `drawing_identity`, `ocr_fusion` and
`textgroups`; it does not import `dimension_annotations`, `drawing_views`,
`view_segmentation` or `dimension_subject_binding`, so G4C cannot affect it. The
`run_liveness.py: socket` audit failure is also the documented pre-existing
baseline failure.

---

## 13. Remaining engineering limitations

1. **No semantic engineering identity (stage E) on the real corpus.** A printed
   note such as a cast-slab or member profile may suggest a property, but the
   available note-binding rule pairs the note and the dimension by printed
   value. G4C refuses that as value-dependent. 0 semantic subjects, 0 false
   semantic subjects.
2. **No cross-view subject correspondence (stage F).** Equal relative geometry
   in two views is not identity without an admitted transform/reference. No
   comparison is manufactured.
3. **Generic geometry is only a geometric span.** A pair of parallel strokes is
   not a verified wall; no wall/beam/column/opening vocabulary is emitted.
4. **Gutter recovery did not trigger on the preserved real corpus.** It is
   proven synthetically and in the production pipeline; the real pages were
   already covered by G4B membership.
5. **Declaration-anchor-only views** have no region geometry, so the new
   geometry membership cannot use them; the existing value-based
   `ambiguous_local` resolution is unchanged and remains a documented
   limitation.
6. **Image-only/mixed families** have no native geometry/scale and therefore no
   deterministic span. OCR is not enabled in this native qualification.
7. **No blind family.** All evaluated families had been inspected in earlier
   slices; no untouched family was available.
8. **Peak memory was not instrumented.**
9. **Installed/frozen GUI, native Save As, MAIN data and the USB copy were not
   touched or re-verified.**

---

## 14. Recommended next bounded workstream

**G4D — same-sheet cross-view geometric correspondence (stage F) with an
admitted transform.** Reuse the existing CORE 3A same-sheet view pair, CORE-Q5
view-reference binding and CORE-Q12 grid correspondence; require a verified
view-local origin and scale transform (or an explicit reference relationship)
before two view-scoped geometric spans may be called the same subject. If no
transform is proven, keep both spans as stage D and refuse F. Do not admit a
cross-view comparison from equal values or equal relative offsets alone.

A second, independent candidate is value-independent semantic binding from an
explicit printed member-profile note placed **geometrically** on the measured
member, but that must not use the printed value to pair the note and the
dimension; it should be authorized only as a separately bounded slice.

---

## 15. Verdict

The system can now determine, on real drawings from five independent families
and across rotated pages, damaged text encoding, multiple scale cohorts and a
duplicate-submission archive, **what a printed dimension geometrically
measures**, using geometry and the view-local scale rather than the printed
value. 82 admitted geometric subjects are source-audited; 10 were independently
reviewed; 0 false geometric or semantic bindings were found; the G4A equality
remains the only admitted comparison and no new comparison or finding was
created. Semantic engineering identity and cross-view correspondence remain
explicitly withheld.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
