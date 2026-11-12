# CONSTRUCTION REVIEW-3 — Scope decision

**Date:** 2026-11-08
**Status:** implemented in source, unreleased, not pushed, not independently reviewed.
**Authority:** actual repository source, the preserved 44-sheet reference run, the
116-sheet real acceptance collection and the 19-family drawing corpus. Documentation
and prior reports were treated as supporting evidence only.

---

## 1. What was inspected

The working tree contained the uncommitted ADAPTIVE ENGINE-2A, CONSTRUCTION
REVIEW-1 and CONSTRUCTION REVIEW-2 implementation, plus the canonical documents
and preserved evidence. Those changes were inventoried first and preserved. The
following implementations were read before selecting a capability:

- drawing identity, drawing type/category and title-block fields
  (`drawing_identity.py`, `titleblock_fields`);
- view segmentation and view-local scale (`drawing_views.py`,
  `view_segmentation.py`);
- printed callouts, view references and source-pointer localization
  (`printed_callouts.py`, `view_references.py`, `source_pointer.py`);
- cross-drawing graph/reconciliation and drawing-set review
  (`cross_drawing.py`, `reconcile.py`, `drawing_set_review.py`);
- dimension/subject evidence stages
  (`dimension_subject_binding.py`, `measurement_subject.py`);
- V1 comparison, grid correspondence and duplicate submission
  (`native_dimension_comparison.py`, `grid_subject_comparison.py`,
  `grid_correspondence.py`, `duplicate_submission.py`);
- adaptive planning, coverage, review contract, PDF reports and the deterministic
  assistant.

The real collections were measured directly from preserved databases and source
PDFs. No production/installed database was modified.

---

## 2. What the available real material actually contains

### 44-sheet reference collection (`17184-Steypa og stál`)

- 44 drawing PDFs, native vector/text; structural concrete and one geotechnical
  sheet. No raster-only pages in the drawing set.
- 2,983 native dimension annotations: 1,485 supported, 1,113 ambiguous, 217
  observed, 163 refused, 5 partial.
- 13 equal type-level V1 comparisons, 1 stored R-H1 drawing-set inquiry.
- **No tagged level annotations** (`TS50 +59.750` style) and **no
  concrete-cover declarations** in the native text.
- 494 printed cross-drawing callouts and 289 admitted view-reference links, but no
  value-independent same-subject pair at the existing evidence stages.
- Four sheets (`C50.001`, `C50.101`, `C50.102`, `C50.103`) carry the printed
  project number **03076**; the other 39 sheets of the same `C50` series carry
  **17184**. The same four have no printed revision/issue, scale or category.

### 116-sheet real acceptance collection (`SLN21-Full-116`)

- 116 native structural concrete drawings: plans, wall elevations, sections and
  details.
- 12 explicit tagged level identities with **349 native printed readings**
  (`TC00`…`TC40`, `TS00`…`TS50`, `TCS1`, `TS.10`).
- 8 explicit concrete-cover element classes with **426 native printed
  declarations** (`Súlur`, `Veggir að utanverðu`, `Botnplötur að neðan`, …).
- One printed project number (`21031`) and one discipline (`90200`).
- 4 equal type-level V1 comparisons and 38 documentary findings from the existing
  rules; no dimension-conflict finding.

### 19-family corpus (`drawing-corpus/generalization-1`)

- Mixed architectural/structural/other drawings, 469 pages.
- Mostly raster or otherwise without admitted native geometry: 2,453 annotations
  with only 82 supported and 82 stage-D subjects. No tagged level evidence.
- The corpus is useful for raster/unknown-accountability regression, not for a
  new native engineering comparison.

---

## 3. Candidate assessment

| Candidate | Real evidence available | Defensible? | Decision |
|---|---|---|---|
| Plan-to-section consistency | Printed callouts and view links exist, but no value-independent same-subject pair; the 44-sheet source balloons have no native leader to one component | Not yet; would invent a subject | Deferred |
| Plan-to-detail consistency | Same limitation; 494 callouts are navigation evidence only | Not yet | Deferred |
| Section-to-detail consistency | No independently admitted source and target subject in the real material | Not yet | Deferred |
| Structural member/detail coordination | 13 type-level width/depth comparisons already exist; no new value-independent cross-drawing subject | Existing coverage, not a new capability | Preserve |
| Explicit opening/component designation correspondence | Type labels exist (`HEB160`, cover labels), but no opening/door/window designation evidence and no leader-bound component on the 44-sheet callouts | Not supported | Deferred |
| **Height/level/property consistency between related views** | **116-sheet: 12 tagged level identities, 349 native readings; 8 cover element classes, 426 declarations** | **Yes, with explicit identity + project scope** | **Selected** |
| Drawing/revision coordination beyond existing checks | Existing R-A1/R-D1/R-E1/R-E2/R-F1/R-H1 already cover references, duplicates and identity convention; G4G/G4H added revision-difference navigation | Largely covered | Deferred |
| Cross-discipline documentary coordination | The 44/116 are single-discipline sets; the 19-family corpus is largely unsupported raster | Not enough real authority | Deferred |
| Intra-drawing dimension vs drawn geometry | Many “ambiguous” rows are notes/rebar spacing, not dimension lines; a broad check would be a false-positive machine and would weaken admission | Rejected as unsafe without a new independent geometry contract | Deferred |
| More grid-axis comparison | Explicitly not the development target; existing grid work is a regression baseline | Not selected | Preserve only |

### Selected capability

**Project-scoped explicit-property consistency** (`project_property_consistency.py`).

It has two tightly related, source-grounded outcomes:

1. **Documentary project identity coherence.** A native printed project number is
   a document-control identity. Within one coherent drawing series, a sheet whose
   printed project number differs from a strict majority is an advisory inquiry,
   not a confirmed error. On the real 44-sheet set this finds the four `03076`
   sheets and prevents them from being mixed into the 17184 property comparison.
2. **Project-scoped engineering property comparison.** Within a resolved project
   scope, compare native printed properties that carry their own
   value-independent identity:
   - a tagged level (`+41.000 TC10`): the printed tag is the identity and the
     project datum is the scope;
   - a concrete-cover declaration (`Súlur: 40 mm` in a printed `Steypuhulur:` note
     block): the printed element class is the identity.

The printed value is never used to establish correspondence. Equal values create
a completed comparison with no finding. Different values create an advisory
inquiry, not a confirmed defect. A page with two different values for one
identity is a same-page inquiry and is excluded from cross-sheet comparison.

This directly addresses the CR3 target: it is **not grid**, it is
**cross-drawing engineering/documentary review**, it is reusable across structural
drawing sets, and it uses evidence that actually exists in the real collections.

---

## 4. Why this is useful in bulk review

- It runs automatically inside the normal V1 comparison pass, which is already
  invoked by `DetectionController.detect`; no manual pair selection or filename
  knowledge is required.
- It is scoped by printed project identity, so unrelated projects in one parent
  folder are not merged.
- It adapts to page content: the adaptive plan selects the property check only on
  pages with explicit level/cover evidence (111/116 on the 116-sheet set; 0/44 on
  the 44-sheet set) while the documentary identity check remains available on all
  identified pages.
- It is bounded: at most one comparison per property identity per additional value
  group, not all-pairs.
- It can find a real document-control problem on a real set (four sheets) and it
  completes a real engineering-property check on a second real set (20 identities,
  775 readings, 20 equal comparisons) that the product did not previously execute
  in the normal offline V1 path.

---

## 5. What is explicitly not claimed

- No physical-instance identity. A level tag or cover class is a project/type-level
  property, not proof that two drawings depict the same physical element.
- No confirmed design defect. Every disagreement is an advisory inquiry requiring
  a reviewer.
- No plumbing/HVAC/electrical or cross-discipline coverage. The real native
  evidence is structural/concrete.
- No blind generalization. The 44/116 collections are known development material.
- No raster engineering geometry. The 19-family corpus remains unsupported for this
  check.
