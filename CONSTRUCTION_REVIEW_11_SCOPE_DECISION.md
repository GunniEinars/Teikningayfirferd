# CONSTRUCTION REVIEW-11 — scope decision

**Status:** implemented in source, uncommitted, unreleased, not independently
reviewed. **Date:** 2026-11-09.

## Objective

CR10 (R-J3) established real door/window type membership: a printed `H`/`G`
type mark on an architectural plan/elevation is checked against the project's
door/window schedule. CR11 asks the next engineering question:

> Do independently identified **properties** of the same opening type agree
> between the corresponding schedule, plan, elevation, section or detail?

The priority is a real property comparison, not another identifier or
membership check.

## Source evidence examined

The authorized architectural collection `USK23070155` contains:

* `13-16 HURÐA OG GLUGGATEIKNING` — the door/window schedule, with printed types
  `G1`–`G7` and `H1`–`H4`;
* `13-11 GATMÁL NORÐURHLIÐ` and `13-10 GATMÁL SUÐURHLIÐ` — elevation sheets
  explicitly titled **hole dimensions** (`GATMÁL`), with a 1:50 elevation and a
  1:100 hole-dimension view;
* plans, sections, elevations and details.

The schedule prints the basis note:

> `ATH ÖLL MÁL ERU SMÍÐAMÁL.`

(“Note: all dimensions are fabrication dimensions.”) The elevation sheets are
separately and explicitly titled `GATMÁL` (“hole dimensions”). These are
different engineering measurement bases, not interchangeable values.

## The 20 mm question

The CR10 report mentioned a “consistent 20 mm allowance”. CR11 verified the
source rather than assuming it:

* the schedule states a **fabrication** basis;
* the elevations state a **hole** basis;
* for the types with both readings, the legal difference is consistently
  **+20 mm** (`H1` 3000 → 3020; `H2` 2000/2100 → 2020/2120);
* **no printed note, detail or schedule statement prescribes a 20 mm
  transformation.** The schedule instead says installation follows the
  manufacturer's specification;
* the 20 mm is therefore an observed numeric difference, not a documented
  conversion rule. It must not be hardcoded or inferred from the desired result.

## Decision

The source evidence supports **one bounded, value-independent property check**:

* the same printed type mark (`H`/`G`) is associated with a closed opening
  rectangle and two printed dimensions by **native text, native vector geometry
  and a declared page scale**, never by equal values;
* only readings with the **same measurement basis** are compared
  (fabrication↔fabrication or hole↔hole);
* a fabrication reading and a hole reading are refused explicitly as
  `incompatible_measurement_basis`; the observed 20 mm difference is preserved
  as evidence but is never treated as a discrepancy, a tolerance or a
  transformation;
* no documented transformation exists in this collection, so none is applied.

This is deliberately **not** a schedule↔elevation property comparison. That
relationship is blocked by the missing documented transformation. It is a
same-basis comparison of the same type across independent views (for example
the 1:50 elevation and the 1:100 hole view on one sheet, or the north and south
sheets).

## Scope boundaries

* No new provider, OCR model, VLM, scheduler, schema or installer path.
* No change to R-J1/R-J2/R-J3 comparison admission, CR1–CR10 findings,
  `visual_comparisons`, human review or installed data.
* The check is type-level and advisory. It is not a confirmed design defect, a
  physical-instance identity or an engineering sign-off.
* The source PDF is read only for the few pages that carry an explicit
  door/window schedule or `GATMÁL` title, after verifying the registered
  SHA-256. No geometry or index row is written. This is required because the
  normal index deliberately persists only non-zero solid/dashed strokes; the
  architectural opening outlines are zero-width `hair` strokes.
