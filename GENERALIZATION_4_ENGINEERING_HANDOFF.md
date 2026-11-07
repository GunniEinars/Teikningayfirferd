# GENERALIZATION-4 — Engineering Subject Binding and Scale Qualification Handoff

**Status:** planning handoff only. No GENERALIZATION-4 engine, comparator,
provider, OCR-model or schema change was implemented in this slice.

**Current successor status (2026-11-07).** GENERALIZATION-4A integrated the one
proven duplicate-submission equality (`GENERALIZATION_4A_INTEGRATION_ACCEPTANCE.md`).
GENERALIZATION-4B then resolved the demonstrated merged-view blocker: a new
native-geometry view segmentation layer (`bim_engine/view_segmentation.py`)
separates independent views that share one printed scale, and view-local
membership fails closed in the printed gutter
(`GENERALIZATION_4B_VIEW_SEGMENTATION_ACCEPTANCE.md`). The remaining
comparison blocker is unchanged and is now the explicit next priority:
**value-independent engineering subject identity** (explicit printed element
marks, grid axes and admitted section/view references). G4B admitted no new
comparison; see `GENERALIZATION_4B_SUBJECT_EVIDENCE.json`.

**Purpose:** turn the measured GENERALIZATION-1/3 reality into a bounded
implementation plan for the next milestone: reliable engineering subject
binding, view-local scale qualification and useful comparisons on unfamiliar
drawings.

---

## 1. Why the real corpus produced 2,453 annotations and zero comparisons

Measured on the GENERALIZATION-1 corpus (19 sets, 201 PDFs, 469 pages; source
hashes verified 201/201):

| Metric | Result |
|---|---:|
| Dimension annotations located | **2,453** |
| `comparison_eligible=1` | **0** |
| Persisted dimension chains | **0** |
| Visual comparisons | **0** |
| Pages with a printed title-block identity string | 3 / 469 (all repeated `LU-23022`) |
| Sets fully analyzed | 0 |

The number is not a bug in counting. The admitted comparison path is a
conjunction of independent proofs, and on these drawings the proofs do not
co-occur:

1. **No value-independent subject.** `dimension_annotations.py`
   (`detect_dimension_annotations`, `_mark_association`,
   `_member_profile_association`, `_view_heading_association`,
   `_note_binding_for_pair`) can bind a printed dimension to an element only
   through a small set of explicit ownership patterns. General printed
   dimensions on unfamiliar drawings do not carry those patterns, so the
   annotation remains `observed`/`ambiguous` with `property_name=""`.
2. **No admitted dimension chain.** `tagged_dimensions.py`
   (`detect_tagged_dimension_evidence`) requires an explicit S-mark, a closed
   footprint, a separate leader, dual-axis extension ticks, a declared scale, a
   printed millimetre declaration and an element-class note. That is the
   conservative Level C path; it is intentionally narrow.
3. **No view-local scale.** `drawing_views.py` (`detect_drawing_views`,
   `detect_unit_authority`, `ViewAssignment.scale_authority`) refuses to
   substitute a page-global scale for an unresolved detail scale. Many modern
   details therefore fail `_scale_error` in `dimension_annotations.py`.
4. **No cross-sheet relationship.** `view_references.py`,
   `cross_view_comparison.py`, `grid_axes.py` and `grid_correspondence.py`
   produce read-only evidence; they do not authorize a comparison without a
   shared, value-independent subject and an admitted relationship.
5. **OCR is advisory.** `ocr_engineering_evidence.py` keeps OCR-only values at
   Level A/B (`observed`) and admits Level C only when native geometry, scale
   and subject evidence corroborate them. OCR text alone can never become a
   comparison.

The correct conclusion is **evidence-correct refusal**, not hidden failure. The
GENERALIZATION-4 problem is to create more *admissible* evidence, not to lower
the guards.

---

## 2. Existing subject-binding methods that can be generalized

All functions below are production code and already have synthetic tests.

| Method | Owner | What it proves today | Generalization candidate |
|---|---|---|---|
| Explicit printed mark inside a closed footprint | `dimension_annotations.py::_mark_association`, `_inside_footprint`, `_footprint_near_edge` | A native mark labels the measured member and the reading is on the member's near-edge band; competing marks refuse | Extend the band/ownership rule to other mark vocabularies and to a dimension line whose termination lies on the footprint (not only a near-edge label) |
| Non-grid member profile (`HEB160`) | `dimension_annotations.py::_member_profile_association` | A profile designation parallel to a long member side labels its transverse extent; two designations refuse | Generalize from one profile vocabulary to a producer-declared profile table, still with a single-designation rule |
| View heading overall extent | `dimension_annotations.py::_view_heading_association` | A dimension under a view heading measures the view extent, not an element | Use view membership to scope subject candidates and scale; do not compare a view extent to a member extent |
| Local detail note pair | `dimension_annotations.py::_note_binding_for_pair` | A size note plus a geometry pair binds a local detail at type level | Extend to producer note layouts only when the note and pair are both native and unambiguous |
| Tagged S-mark chain | `tagged_dimensions.py::detect_tagged_dimension_evidence` | Full Level C chain: mark, footprint, leader, ticks, scale, mm, class | Reuse as the strongest admission template; do not weaken it |
| Same-sheet cross-view pair | `cross_view_comparison.py` | Two unambiguous closed-frame views with headings, compatible scales and the same admitted mark/property/direction | Generalize view identity and scale compatibility; keep the two-reading rule |
| Cross-revision pair | `native_dimension_comparison.py::_revision_pair_proof` | Printed title-block identity, explicit revisions, project/discipline agreement, shared mark | Extend only to producers with printed identities and revisions; never filename-only |
| Printed view reference | `view_references.py` | A callout resolves to exactly one target view and both readings belong to it | Promote read-only candidates to comparison admission only after a subject and scale are independently proven |
| Grid axes | `grid_axes.py::classify_page_grid_axes`, `grid_correspondence.py` | Axis labels, lines, spans and cross-page correspondence are provable read-only evidence | Use grid correspondence to scope shared context, not to invent a dimension subject |

**Do not** create a new parallel subject engine. Extend
`dimension_annotations.DimensionAnnotation` and the existing
`native_dimension_comparison` admission path.

---

## 3. View-local scale evidence already available

`drawing_views.py` is the owner of scale qualification:

- `ScaleDeclaration`: a standalone printed `1:N` token outside the title block,
  with an optional nearest printed view heading.
- `DrawingView`: `view_key`, heading, `scale_declarations`,
  `applicable_scales`, `scale_status`.
- `ViewAssignment`: `view_key`, `applicable_scales`, `scale_authority`,
  `candidate_scales`.
- `_mark_scale_bars` / `_near_scale_bar_labels`: distinguishes a scale-bar
  legend from a view declaration.
- `detect_unit_authority`: printed unit declarations (for example `mm`).
- `dimension_annotations._read_scales` / `_scale_error`: the actual
  value-vs-drawn-span check.

Current limitations that G4 must address:

- view boundaries are inferred from headings, not from a producer's viewport
  frame;
- multiple adjacent details can share a heading/scale token;
- a scale token can be a legend or a slope notation (`classify_printed_notation`);
- a detail callout may define the detail scale implicitly, not by a local token.

The G4 rule should be: **a reading is scale-qualified only when its own view has
one admitted scale cohort**. If two scale cohorts remain, refuse with a persisted
reason. Never fall back to the page-global scale for a detail reading.

---

## 4. Independent ground truth required

A new comparison is not demonstrated by a passing unit test. The acceptance
fixture must be source-hash-bound and independently readable:

For each pair:

- source and target page UID and SHA-256;
- printed drawing identity and revision (native, non-placeholder);
- view key and view heading on both sides;
- the printed value, unit and declared scale on both sides;
- the value-independent subject: `(explicit printed element identifier,
  property, direction)`;
- the human-measured expected outcome: equal, different, or not comparable;
- the exact printed text bounding boxes and the dimension-line/termination
  coordinates;
- an explicit refusal reason for every negative case.

The fixture must include genuinely different scopes/entities, not copies of one
page. A qualified drafter must be able to reproduce each expected outcome from
the source PDF without the engine.

**Do not use annotation count as correctness.** The acceptance gate is admitted
comparisons with correct subjects and outcomes, plus correct refusals.

---

## 5. Suitable real native/vector families for the first bounded slice

| Family | Why it is suitable | What it proves |
|---|---|---|
| 44-sheet `17184` native collection (C50.137/C50.138, U1/U2 pads) | Existing 9 equal type-level comparisons, 13 admitted view links, 55 subjects, source-hash-bound | Regression baseline and a low-risk place to generalize the footprint-relative mark rule to another producer convention |
| Modern USK vector sets (`case-USK23020107`, `case-USK23070155`, `case-USK24030047`) | Native vector/text geometry exists, but identity/subject binding fails | Subject-binding and view-scale work; no raster dependency |
| Six-page `case-157-85` raster family | OCR values are now reliable enough to measure; no native vector geometry | OCR advisory participation only after a deterministic raster line/termination detector exists |
| Held-out blind sets | Independent denominator | A true generalization check, not a tuning set |

The first bounded implementation should target **one** native/vector family with
a printed mark vocabulary and a declared detail scale. The 44-sheet collection is
the safest regression base; the modern USK sets are the safest generalization
base because they already expose the exact subject-binding gap.

---

## 6. How OCR advisory annotations may eventually participate

Only through the existing Level C rule in `tagged_dimensions.py` and
`ocr_engineering_evidence.py`:

- native explicit element mark;
- closed footprint;
- separate leader;
- dual-axis extension ticks;
- declared scale;
- printed millimetre declaration;
- element-class note.

An OCR-involved chain must set `comparison_context_origin` from native-only
context, `evidence_class=ocr_geometry_corroborated`,
`DIM_BASIS_OCR_CORROBORATED_CHAIN`, `pipeline=v1_ocr_assisted` and
`authority=ocr_corroborated_candidate`. V2 keeps `include_ocr=False`. OCR
confidence never establishes Level C, and a VLM proposal can never substitute
for a missing geometric proof.

The missing prerequisite for scanned families is **not OCR text**: it is a
deterministic raster dimension-line/termination detector with independent scale
evidence. Until that exists, OCR annotations stay advisory.

---

## 7. Concrete implementation priorities

1. **P0 — General printed-dimension subject binding (native/vector).**
   Extend `dimension_annotations.py` so a general dimension can bind a
   value-independent subject from termination geometry plus a native element
   identity, with the existing competing-mark/ambiguity refusals. Persist
   property and direction. No comparison authority yet; only
   `comparison_eligible` after P1.
2. **P1 — View-local scale and view membership.**
   Make `drawing_views.ViewAssignment` authoritative for a reading's scale
   cohort; refuse multiple cohorts; require the reading to lie in the admitted
   view. This is the binding constraint measured on the corpus.
3. **P2 — One bounded comparison.**
   Reuse `native_dimension_comparison` and `skill_dimension.compare_dimension_pairs`
   for the same-sheet cross-view or cross-revision pair already admitted by the
   existing contract. Do not add a second comparator.
4. **P3 — Cross-drawing relationship admission.**
   Promote `view_references` / `grid_correspondence` candidates only after P0+P1;
   keep them read-only until then.
5. **P4 — Raster geometry (only if a later slice authorizes it).**
   A deterministic raster line/termination detector plus independent scale
   evidence is the prerequisite for OCR Level C on scanned families. This is a
   new capability, not an OCR tuning task.
6. **P5 — OCR Level C participation.**
   Only after P4 and only through the existing Level C rule.

---

## 8. Source ownership, contracts, fixtures and acceptance gates

| Area | Source owner | Input | Output |
|---|---|---|---|
| Dimension location | `dimension_annotations.py` | native spans, line candidates, terminations, view frames, scale declarations | `DimensionAnnotation` with status, bbox, property, identity scope, comparison eligibility |
| Chain admission | `tagged_dimensions.py` | spans, geometry index, scale, element class | `TaggedDimensionChain` + validation status + provenance |
| View/scale | `drawing_views.py` | native spans, page frame, title block | `DrawingViewDetection`, `ViewAssignment`, `UnitAuthority` |
| Comparison | `native_dimension_comparison.py`, `skills/skill_dimension.py` | admitted annotations/chains, relationship proof | comparison records and advisory findings |
| OCR evidence | `ocr_engineering_evidence.py`, `ocr_fusion.py` | OCR observations, fusion links, page frame | advisory spans; Level C only with native corroboration |
| Read-only relationships | `view_references.py`, `cross_view_comparison.py`, `grid_axes.py`, `grid_correspondence.py` | page identity, views, callouts, grid axes | evidence candidates, never authority by themselves |

### Test fixtures

- `bim_review_engine/tests/_stage3_fixtures.py` — synthetic native/OCR pages.
- `bim_review_engine/tests/_pdf_fixture.py` — production extract/index path.
- `bim_review_engine/tests/_core_q5_fixture.py` — materialised PDF pairs with
  printed identity and mark chains.
- `snapshots/core_q5/tools/build_fixture.py` — full production-pipeline
  two-project native fixture.
- New: `bim_review_engine/tests/test_generalization_4_subject_binding.py` with
  real source-hash-bound pairs and negative/refusal cases.

### Measurable acceptance gates

| Gate | Requirement |
|---|---|
| G4-A1 Correct comparisons | On a source-hash-bound fixture of at least 12 real pairs across at least 2 producers: at least 8 admitted comparisons, at least 2 genuinely different-value findings, **0 false discrepancies** against the independent ground truth |
| G4-A2 Subject authority | Every admitted comparison has a value-independent subject `(identifier, property, direction)`; 0 comparisons from OCR text alone; 0 filename-only identities |
| G4-A3 Scale authority | Every admitted reading has one admitted view-local scale cohort; ambiguous/missing scale is an explicit refusal, never a page-global fallback |
| G4-A4 Refusal truth | Every refused annotation/chain has a persisted reason; the same reason is visible in Results and both PDFs |
| G4-A5 Determinism | Two identical fresh runs produce identical comparison keys, outcomes and finding identities; 0 provider/VLM calls |
| G4-A6 Regression | The 44-sheet reference remains 2,983 native annotations / 55 subjects / 13 equal comparisons / 0 different / 0 dimension findings unless a change is explicitly justified and re-grounded |
| G4-A7 Persistence | A fresh process reads the same comparisons and review state; stale evidence never reactivates a claim; no duplicate finding on re-index |
| G4-A8 Version gates | Any re-queue-worthy change bumps `INDEX_RULE_VERSION`; no schema change unless additive; the Phase 5H/5I registry is re-baselined through the logged mechanism |

### Non-goals for G4

- no VLM as a substitute for missing engineering evidence;
- no universal drawing review claim;
- no weakening of the competing-mark, scale or identity guards;
- no new parallel comparator, scheduler or evidence store.

---

## 9. First task to authorize

Authorize **only** G4-P0: a bounded native/vector subject-binding increment on
the 44-sheet regression family plus one modern USK vector set, with the
acceptance gates above and no comparison authority until G4-P1 is also proven.
