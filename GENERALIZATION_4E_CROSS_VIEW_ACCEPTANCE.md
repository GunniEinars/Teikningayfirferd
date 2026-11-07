# GENERALIZATION-4E — Cross-View Engineering Identity and Evidence-Grounded Correspondence

Date: 2026-11-07

Status: implemented in source, uncommitted, unreleased and **not independently
reviewed**. It is a development-level qualification, not an installed release,
an independent review or a certification.

## 1. Scope and outcome

GENERALIZATION-4E adds exactly one bounded, reusable cross-view correspondence
class to the existing evidence model:

> A native printed detail/section callout balloon whose label equals exactly one
> printed view heading on the same page, whose source view is the printed parent
> view label (for example `F` for `F.3`), and whose target view contains at most
> one admitted stage-E component instance.

The rule is value-blind. It never uses a dimension value, layout similarity or
the engine's own inferred subject relationship. It does not create a second
comparator, relationship store, review table, schema or comparison route.

On the real 19-family corpus the slice produces:

| Measure | Before (G4D) | After (G4E) |
|---|---:|---:|
| Pages / views / annotations | 469 / 496 / 2,453 | 469 / 496 / 2,453 |
| Supported annotations | 82 | 82 |
| Stage-D geometric subjects | 80 | 80 |
| Stage-E semantic bindings | 2 | 2 |
| Explicit printed callouts admitted | 0 | **5** |
| Admitted view relationships | 0 | **5** |
| Stage-F view correspondence rows (property withheld) | 0 | **2** |
| Stage-F subject-property correspondences | 0 | **0** |
| Comparison-ready property pairs | 0 | **0** |
| Comparisons / findings | 1 / 0 | 1 / 0 |
| False stage-F admissions | 0 | **0** |

The one comparison is the preserved G4A duplicate-submission `1445 mm = 1445 mm`
equality. No new comparison or finding is created.

The honest headline is: **five real printed view relationships are now explicit;
the only target with an admitted component localizes two extents of one component
(`90 mm`, `200 mm`); the source view has no independent subject/property at the
callout pointer, so the stage-F property pair is truthfully withheld.** This is
an intermediate result, not an engineering comparison.

## 2. G4D semantic authority review

The G4D stage-E bindings are the two dimensions `90` and `200` on the F.3 detail.
The review distinguishes:

- **Material designation** — `Flatstál t=6mm` is a material/thickness note. It is
  not a globally unique component identifier, not a profile type in the
  `RHS 70x70x4` sense, and not a physical-instance identifier.
- **Profile/type designation** — the separate WP2B rule handles `RHS`/`UNP`
  profile labels. It is not reused for `Flatstál`.
- **Component instance** — the measured closed footprint plus the view is the
  instance evidence. The material note is a local type-level label only.
- **Geometric-property identity** — each extent has
  `component_extent_along_annotation_axis` and an H/V direction. The two extents
  of the same footprint share one instance but have distinct property/direction
  identities.
- **Cross-view correspondence** — the F.3 plan callout names the F.3 detail; it
  does not by itself prove that the source view carries the same property.

A real authority defect was found and corrected before promoting any
relationship: the existing comparator value adapter
(`skill_dimension.general_annotation_dimensions`) could emit a comparison
observation for a leader-bound component using only
`TYPELEVEL:<material label>`. Two unrelated plates in different views carrying
the same `Flatstál t=6mm` note could therefore have been compared. The adapter now
explicitly refuses leader-bound component designations as comparison
observations, and the stage-E identity now carries a view-scoped
`component_instance_key` derived from the type label and the measured footprint.
The same material label on two different footprints no longer shares an
instance.

Termination-anchor interaction: the G4D termination fix and its fail-closed
`recorded_terminations_do_not_bound_the_recorded_span` guard are unchanged. The
full-corpus re-index records 43 stage-D-or-higher rows in the F.3 family, all
source-consistent, with zero remaining anchor mismatches and zero reconstruction
failures. The G4A 1445 equality is preserved.

No independent technical reviewer or human expert checked this source
interpretation. It is retained as a **development-level classification**.

## 3. Existing machinery reused

The implementation reuses the existing layers rather than adding a second graph:

- `drawing_views` printed heading/scale detection and view-scope identity;
- `dimension_annotations.evidence_json` stage A–G evidence;
- the existing `references` and `markers` tables for printed callouts;
- `reconcile` reference resolution;
- `view_references` projection and `relationship_edges`
  (`view_references_view`) persistence;
- the existing view-reference Results inspector;
- the existing review contract and both PDF builders.

No new table, schema version, comparator, finding route, provider call, OCR
inference, VLM call, scheduler or desktop command is added.

## 4. Reusable correspondence rules

A printed local detail/section callout is admitted only when all of the following
hold:

1. The label is native printed text matching
   `^[A-Z]{1,3}[.\-]\d{1,3}$` (for example `F.3`, `B.1`, `AH-01`). A dotted label
   is deliberately not an element mark (`U1` remains the element-mark grammar).
2. The label is outside every printed view heading bbox on the page.
3. At least two thin native solid strokes form a balloon/pointer within 25 pt of
   the label bbox. A bare text label with no balloon/pointer is refused.
4. Exactly one printed view heading on the page carries the same label. Two
   competing headings are refused.
5. The target view is a different view. A callout resolving to its own view is
   refused.
6. The source view is the view whose real region contains the balloon, or, when no
   region exists, the unique printed parent view label (`F` for `F.3`). Nearest
   heading alone is never used.
7. The printed value is not an input to any of the above.

A stage-F **subject property** correspondence additionally requires:

- exactly one target stage-E component instance (not one label);
- one source stage-E component instance localized at the callout pointer;
- the same component category and type label;
- a compatible property and direction;
- native printed title-block page identity authority (`native_printed`).

A view relationship can be admitted without a subject property pair. The exact
remaining blocker is recorded.

## 5. Type identity versus instance identity

The stage-E subject now records both:

- `type_label` (`FLATSTÁL T=6MM`) — a local type-level designation;
- `component_instance_key` — a view-scoped key over the type label and the measured
  closed footprint;
- `instance_scope = view_component_instance`.

The two F.3 extents (`90` and `200`) share one instance key because they measure
the same footprint. They keep distinct `identity_key` values because direction is
part of the axis identity. Two different footprints with the same material label
do not share an instance key. A type label alone is never promoted to a physical
instance, a unique mark, a grid-qualified component or a cross-view subject.

## 6. Real positive evidence

The real positive is the F.3 detail on page index 3 of `case-USK24030047`
(source SHA-256 `0a3ebf…`, page rotated 90° for display):

- source view `SNIÐ F` (plan), printed parent label `F`;
- target view `SNIÐ F.3` (detail, 1:10), printed label `F.3`;
- native callout balloon at stored-frame
  `[579.2, 756.4, 616.9, 814.1]` with a pointer;
- target component `FLATSTÁL T=6MM`, one instance, footprint
  `[650.28, 459.66, 706.98, 485.22]`, extents `90 mm` (H) and `200 mm` (V);
- page identity `B1 033`, `native_printed`, `titleblock_only`;
- view relationship admitted; subject property correspondence withheld because
  the source view has no admitted stage-E subject at the callout pointer;
- comparison not admitted; no finding.

The other four admitted real view relationships (`B.1`, `F.1`, `F.2`, `H.1`) are
view-only: their target views have no admitted stage-E subject. They are not
reported as subject correspondences or comparisons.

## 7. Before/after qualified relationships

Before this slice the five printed callouts were not admitted at all: dotted
labels were not parsed as identifiers, the rotated view label was not joined to
its heading, and there was no source-view rule. After the slice the view-reference
projection reports five admitted same-drawing view links, one target component
subject (`FLATSTÁL T=6MM`, 90/200 mm), zero property comparisons and zero
comparisons. The stage-F payload records two rows because both extents belong to
the one target instance.

## 8. False bindings and abstentions

- False stage-F admissions: **0**.
- False subject-property pairs: **0**.
- False comparisons or findings: **0**.
- Real callouts refused: **0**.
- The target `F.3` component is not promoted to a source property because the
  source view has no independent stage-E subject at the pointer.
- A bare `F.3` text label with no balloon is refused.
- An OCR-only `F.3` label is refused as geometry authority.
- Two competing `F.3` headings are refused.
- Two target component instances for one callout are refused.
- The same type label on two footprints does not merge.
- The leader-connected component is not emitted to the comparator.

The 15-test G4E suite covers these positive and negative cases, including a
second unrelated layout with `DEILI A.2` to show the rule is not tied to F.3.

## 9. Cross-family transfer

The preserved 19-family corpus contains printed dotted detail labels in exactly
one family. Eighteen families supply no admitted local callout, so the real
positive cannot be repeated in a second unrelated project family. The transfer
claim is therefore limited and stated as such:

- the same rule is exercised on a second synthetic production-pipeline layout
  (`SNIÐ A` → `DEILI A.2`) with different dimensions and labels;
- no family-specific override, sheet list or layout constant exists;
- a second real family with cross-sheet dotted callouts was not available and is
  not claimed.

Cross-sheet dotted callouts are a remaining blocker. The existing CORE-Q5
path continues to own cross-drawing printed references for marked subjects.

## 10. Native integration and regression

Verified through the source boundary:

- `desktop/bridge/bim_bridge.py view-references` returns five admitted links on
  the re-indexed DB; the F.3 link carries the target subject with `90 mm` and
  `200 mm` properties, `comparison_status=refused` and the exact refusal reason.
- `build_drawing_set_review` reports five admitted same-drawing view links and no
  package issue; local callouts are self-references for package review.
- The desktop `typecheck`, layout contract (146/146), assistant contract and
  review-list contracts pass. The view-reference inspector contract still passes.
- Rust tests pass: 173 unit + 3 integration, 1 ignored.
- The production report builder rendered both report kinds from the same
  persisted run. The management PDF states zero current comparisons and does not
  claim engineering equality; the detailed PDF renders its normal limitations.
  The local view relationship is not listed in the PDF package review (it is a
  same-drawing self-reference by design) — a stated limitation.
- The **actual Tauri/WebView2 GUI and the deterministic assistant were not
  exercised** for this slice. The bridge, view-reference projection, review
  contract and both PDF builders were. The installed application, MAIN data and
  USB were not touched.

## 11. Runtime and memory

The full 19-family isolated re-index took **217.88 s** wall and **39.98 MB**
peak `tracemalloc` on this run. The per-family detection maxima were 10.53 s
(the 1,713-annotation G4A family) and 0.35 s for the other annotated families.
The printed-callout pass itself is **10.0 ms** on the only real page with dotted
callout labels (total annotation detection on that page: 77.1 ms). Extraction and
indexing dominate; the new pass is not a material cost. The G4D wall figure
(93.47 s) came from an earlier run and different machine state, so the two wall
times are not presented as a code-to-code benchmark.

## 12. Verification record

- `tests/test_generalization_4e_cross_view.py`: 15 passed.
- Full isolated Python suite: the first run recorded 2,962 passed / 9 skipped /
  6 failed. Three failures were the expected Phase 5H/5I registry-integrity hashes
  after the intentional `constants.py` rebaseline; the logged manifest and
  integrity hash were updated, and the phase-5H/5I/5J files then passed 53/53.
  The remaining three are known baseline failures (`run_liveness.py: socket` and
  the two OCR title-block identity tests). No G4E regression.
- Focused regressions: G4A 19, G4B 9, G4C 16, G4D 7, CORE-Q5 12, CORE-Q6 17,
  CORE-Q7 17, view references 29, drawing views 15, phase 5H/5I/5J 53.
- Rust 173 + 3 passed, 1 ignored.
- Desktop typecheck, 146/146 layout checks, assistant and review contracts.
- Full-corpus invariants: views 496, annotations 2,453, supported 82, stage D 80,
  stage E 2, comparison 1 (1445 equal), findings 0.
- Both PDFs built from the production builder without a false comparison claim.

## 13. Versions and changed source

- `INDEX_RULE_VERSION` 2.9.8 → **2.9.9** (existing indexes re-queue).
- `DIMENSION_ANNOTATION_VERSION` 2.12.0 → **2.13.0**.
- `VIEW_DETECTION_VERSION` 1.3.0 → **1.4.0**.
- `SUBJECT_BINDING_VERSION` / `EVIDENCE_STAGE_VERSION` 1.1.0 → **1.2.0**.
- `PRINTED_CALLOUT_VERSION` **1.0.0** (new).
- `VIEW_REFERENCE_VERSION` view-reference/1.1.0 → **1.2.0**.
- `CONTRACT_VERSION` 1.35.0 is the current review-contract version after the
  additive projection change.
- `PHASE5H` tracked `bim_engine/constants.py` hash and the Phase 5I integrity
  manifest hash were re-baselined through the logged mechanism; the frozen
  Phase 5F/5G evaluation artifacts are unchanged.
- Schema remains **v18**; no migration.

Source ownership:

| File | Change |
|---|---|
| `bim_engine/printed_callouts.py` | New native balloon/callout detector and vocabulary. |
| `bim_engine/drawing_views.py` | Right-side rotated view label join; mojibake-safe view keyword; `1.4.0`. |
| `bim_engine/dimension_annotations.py` | Callout pass, stage-F binder, page identity authority; `2.13.0`. |
| `bim_engine/dimension_subject_binding.py` | Component-instance key, stage-F payload, type/instance separation; `1.2.0`. |
| `bim_engine/index_store.py` | Persist local callout markers/references. |
| `bim_engine/indexing.py` | Wire callouts and page identity authority. |
| `bim_engine/reconcile.py` | Re-verify and self-resolve local callouts. |
| `bim_engine/view_references.py` | Parent-label source rule; stage-E subject projection; `1.2.0`. |
| `bim_engine/skill_dimension.py` | Refuse leader-component type labels as comparison observations. |
| `bim_engine/constants.py`, `review_contract.py` | Version markers. |
| `bim_review_engine/tests/test_generalization_4e_cross_view.py` | 15 production-pipeline positive/negative tests. |

## 14. Remaining blockers

1. The source view has no independent engineering subject at the F.3 callout
   pointer, so no property pair is admitted. The detail component is localized,
   not the source property.
2. Stage-E leader component properties are not comparison-ready; the comparator
   guard is intentional.
3. Only one real family supplies dotted printed detail labels; a second real
   family with cross-sheet or cross-view callouts is not available.
4. Cross-sheet dotted callouts are not implemented; they require a run-level
   target-page resolution with native sheet identity.
5. The actual Tauri/WebView2 GUI, native Save As and the deterministic assistant
   were not exercised for this slice.
6. The PDF package review does not list same-drawing view relationships; Results
   exposes them through the existing view-reference inspector.

## 15. Recommended next engineering milestone

Implement the **source-view subject localization** that would let the existing
F.3 detail callout reach a true stage-F property pair: locate the plan-view
component at the callout pointer through an explicit printed mark, grid node or
native leader, require native identity authority, and pass the pair to the
existing comparator. Do not infer a source subject from the target value, the
detail title or layout similarity.

## Final verdict

IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW

The implementation is source-backed, bounded and truthful about what it cannot
establish. It is not independently reviewed, not installed and not released.
