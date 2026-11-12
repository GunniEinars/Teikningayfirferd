# CONSTRUCTION REVIEW-13 — CROSS-DISCIPLINE READINESS

**Date:** 2026-11-09
**Purpose:** assess whether the available authorized real collections support a
new value-independent cross-discipline engineering comparison.
**Verdict:** **BLOCKED BY SOURCE EVIDENCE.** No cross-discipline comparison was
invented. The exact evidence requirement is stated in §4.

---

## 1. Collections inspected

All are real, non-blind development collections already authorized in the local
workspace. Counts are from the preserved classification/index metadata; no client
drawing content or supplier identity is reproduced.

| Collection | Files | Pages | Native / raster / mixed | Disciplines evidenced | Notes |
|---|---:|---:|---|---|---|
| `case-USK23070155` | 25 | 75 | 40 / 35 / 2 | Architectural | plans, sections, elevations, door/window schedule |
| `case-USK24030047` | 4 | 20 | 10 / 10 / 0 | Structural (B) + plumbing (P) | B0/B1 and P0/P1 drawing series |
| `case-USK23020107` | 4 | 39 | 15 / 24 / 0 | Plumbing (P) + electrical (R) | P0/P1/P2 and R1/R7 series |
| `case-0-51` | 21 | 21 | 0 / 21 / 0 | Structural, plumbing, electrical, special (archive tags) | historical Reykjavík set; **all raster scans**, no native text/vector |
| `case-157-85` | 6 | 6 | 0 / 6 / 0 | not established (raster) | image-only |
| `case-123-64`, `-205-65`, `-279-62`, `-332-67`, `-440-83`, `-613-94`, `-732-91`, `-747-95`, `-89-87` | 10–17 each | 10–17 each | 0 / all / 0 | not established (raster) | image-only historical sets |
| `case-USK23080234`, `-23100364`, `-24020089`, `-24100226`, `-23050295` | 1–8 | 2–76 | mixed native/raster | not fully classified | no coherent cross-discipline subject evidence established |
| `02_17184_NATIVE` | 44 | 44 | 44 / 0 / 0 | Structural (`C50.*`) | the preserved 44-sheet reference |
| `SLN21` | 116 | 116 | native | Structural | preserved 116-sheet reference |

The archive-level discipline tags for `case-0-51` are the only source that
describes one set as structural + plumbing + electrical + special together. The
application's own persisted `drawing_identities.discipline` is null for those
raster pages, and the set has **no native text layer, no vector geometry and no
declared scale geometry**. Raster line/termination detection is explicitly
deferred and not authorized (CR5).

## 2. What the application can verify today

- Single-discipline native relationships, cross-view and cross-revision
  comparisons, grid-axis spans, project-scoped explicit properties, dimension
  chains, foundation types, opening schedules and opening properties are already
  implemented through the existing comparator and finding lifecycle (R-J1–R-J4,
  CORE 3A/3B, CR1–CR3).
- A printed callout can localize a source region/component and a target view
  (G4E/G4F), but the real corpus produced **0 value-independent same-subject
  property pairs** across views. The admitted result was region/assembly
  correspondence, never a comparison.
- Body-text and OCR documentary references are navigation/documentary evidence;
  they do not create engineering subject identity or comparison authority.
- The 44-sheet structural set has 13 type-level comparisons and 5 grid-axis
  comparisons. Those are single-discipline (structural) claims, not
  cross-discipline coordination.

## 3. Why the available projects cannot support a cross-discipline check

### Candidate A — architectural opening vs structural opening

Blocked. No authorized project contains **both** native architectural plans and
native structural plans. `case-USK23070155` is architectural; `02_17184_NATIVE`
and `SLN21` are structural. `case-USK24030047` is structural + plumbing, not
architectural. `case-0-51` has structural/plumbing/electrical tags but is
raster-only, so neither side has native geometry, a declared scale or a
value-independent opening subject.

### Candidate B — plan vs section/detail coordination

Blocked at the subject level. The real cross-view work (G4C–G4F) already
searched the 19-family corpus and the 44-sheet collection for a value-independent
same-subject plan/section pair. It found printed view relationships and, in one
family, region/assembly correspondence, but **no admitted same-subject property
pair** and **0 comparisons**. A plan/section pair with equal values is never
used as correspondence, and equal-value-only evidence was repeatedly refused.

### Candidate C — plumbing/HVAC documented property coordination

Blocked as a cross-discipline pair. `case-USK23020107` contains plumbing (P) and
electrical (R) sheets, but no shared explicit component/type mark with a
compatible property across those disciplines. A plumbing-only property check
would be a single-discipline slice, not the cross-discipline capability CR13
requires, and was not implemented merely to show progress.

### Candidate D — electrical documented property coordination

Same limitation as C: the electrical sheets are paired with plumbing in one
project, but there is no independently verifiable shared subject/property pair.
Inventing a circuit/equipment correspondence from a nearby label or an equal
value would violate the authority rules.

### Candidate E — another source-supported relationship

No better-supported real relationship was found. The remaining real evidence is
documentary/reference, grid, structural dimension/type or OCR-advisory, all of
which are already handled by existing capabilities.

## 4. Exact source-evidence requirement

To implement one reusable cross-discipline comparison safely, the next source
package must contain **one genuine project** with all of the following:

1. **Both disciplines, native.** At least one native architectural plan and one
   native structural plan (ideally also plumbing/HVAC or electrical) from the
   same project, with a common printed project number and drawing-number series.
2. **Independent identity authority.** Native title-block drawing number, project
   number and discipline (not filename-only, OCR-only or fused-with-OCR).
   Revisions must be explicit and non-placeholder where the check is
   revision-sensitive.
3. **Value-independent subject.** An explicit printed type/element mark or
   designation on both sides (for example a door/window type `H1`/`G2`, an
   element mark `U2`, or a grid axis pair). The printed value must not be used to
   select the subject.
4. **Comparable property with compatible semantics.** A property that can
   legitimately be compared across the two views, with a documented measurement
   basis. If the architectural side states a clear/fabricated opening and the
   structural side states a rough/structural opening, the source must document
   the conversion or the pair must be refused. A tolerance must not be invented.
5. **Native geometry, view and scale.** Located dimension line, two real
   terminations or a closed footprint, a declared scale, millimetre units and a
   verified current source hash.
6. **Independent correspondence.** A printed view reference, shared
   section/detail callout or other reconciled relationship that joins the two
   views. A shared label or equal value is never correspondence.
7. **Sensitivity case.** At least one equal and one genuinely different example
   (or a production-path synthetic disagreement on the same admission path) to
   prove the check is not a tautology.
8. **Explicit authority.** The claim must be type-level unless a physical-instance
   identity is independently proven; no 3D clash or regulatory-compliance claim
   may be inferred from unsupported 2D information.

## 5. Reusable architecture (no new engine required)

If that package arrives, the implementation can reuse:

- `measurement_subject.py` and `dimension_subject_binding.py` (value-independent
  subject identity and A–G evidence stages);
- `correspondence_contract.py` and `printed_callouts.py` (independent
  correspondence, no value leakage);
- `source_pointer.py` and `view_references.py` (source/target localization and
  navigation authority);
- `skill_dimension.compare_dimension_pairs` (the unchanged comparator);
- the existing `visual_comparisons`/`visual_findings` lifecycle, coverage,
  Results, both PDFs and the deterministic assistant.

No second comparator, evidence store, scheduler, schema or provider path is
justified by the evidence assessment.

## 6. Readiness verdict

**CROSS-DISCIPLINE ENGINEERING ACCEPTANCE: BLOCKED BY SOURCE EVIDENCE.**

This is an evidence-gated result, not a claim that the application is unable to
perform the check in principle. The execution path is established; the missing
piece is a coherent native multi-discipline project with an explicit shared
subject and comparable property. Do not fabricate a correspondence from equal
numbers, adjacent labels or a raster-only historical set.
