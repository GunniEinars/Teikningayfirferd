# CONSTRUCTION REVIEW-11 — implementation

**Status:** implemented in source, uncommitted, unreleased, not independently
reviewed. **Date:** 2026-11-09.

## New capability

`bim_engine/opening_property_consistency.py` implements rule **R-J4**
(`OPENING_PROPERTY_VERSION` **1.0.0**), category
`opening_property_consistency`.

It is registered in the canonical rule set (`bim_engine/rules.py`) and selected
by the adaptive analysis plan on pages already identified as door/window
schedule or occurrence pages. It runs once per detection pass; no separate
scheduler or comparison pipeline exists.

## Evidence model

Each admitted observation records:

* printed type mark and element class (`H` = door, `G` = window);
* project number (when natively printed) and drawing-number series;
* property kind (`opening_width` / `opening_height`);
* measurement basis (`fabrication_dimension` / `hole_dimension`);
* printed value and unit (`mm`), page, drawing number, heading and page index;
* the closed opening rectangle, the mark bbox and the dimension-text bbox in the
  persisted page frame;
* the declared scale denominator and the scale error;
* source PDF rel-path and native/vector/scale evidence origin.

No value is used to select the type mark, the rectangle or the corresponding
view. The value is used only **after** the geometry and scale have established
that a dimension text belongs to the opening rectangle.

## Association algorithm

1. A schedule page is admitted only when its printed title identifies a
   door/window schedule **and** the page contains the explicit fabrication-basis
   note (`SMÍÐAMÁL` / `FABRICATION DIMENSION`). A title alone is not a basis.
2. A hole page is admitted only when its printed title contains `GATMÁL` (or the
   English hole/opening-dimension wording).
3. For each printed `H`/`G` mark, the detector reconstructs closed axis-aligned
   rectangles from the registered source PDF's native vector strokes. A schedule
   mark is accepted above the overall drawing; an elevation mark is accepted
   inside the opening. The outer rectangle must cover the local drawing cell;
   this prevents a perfectly scaled panel of a multi-panel window from being
   mistaken for the overall opening.
4. The width and height dimension texts are associated by their position and by
   agreement between `value / drawn edge` and a scale declared on the same page.
   A panel dimension, a sill dimension or a neighbouring cell does not match the
   full rectangle at the declared scale and is rejected.
5. The accepted source-page size/rotation is read from the indexed
   `pages`/`run_pages` data. Text and vector coordinates are transformed from
   the stored frame to the reading frame with the same convention used by the
   rest of the engine.
6. The registered source SHA-256 is verified before the PDF is read. A missing
   or changed source is an explicit refusal; no comparison is produced.

## Comparison policy

Observations are grouped by `(project, series, mark, property kind)`.

* Only the **same measurement basis** is compared.
* A fabrication reading and a hole reading produce an explicit
  `incompatible_measurement_basis` refusal with both values and the observed
  difference. The 20 mm difference in the reference collection is visible there,
  but it is **not** a comparison, finding, tolerance or transformation.
* Cross-page pairs are accepted only in the same scale cohort; same-page pairs
  are accepted only between distinct printed scale/view cohorts.
* Several printed occurrences of one type in one view collapse to one
  type-level reading for that view. A disagreement inside one view is recorded
  as `same_view_disagreement`; it is not counted as independent agreement.
* The existing `skill_dimension.compare_dimension_pairs` is reused unchanged.
  The check does not implement a second comparator.
* Equal values are completed comparisons with no finding. A different value in
  the same basis creates one advisory `opening_property_consistency` inquiry
  through the existing findings lifecycle. It is not a confirmed defect and it
  never claims a physical-instance identity.
* The correspondence is value-independent: a genuine contradiction still reaches
  the comparator, and equal values on unrelated types or incompatible bases are
  refused.

## Versions

| Item | Version |
|---|---|
| `OPENING_PROPERTY_VERSION` / R-J4 | 1.0.0 |
| `OPENING_SCHEDULE_VERSION` / R-J3 | 1.0.1 (Phase A corrections) |
| `RULE_SET_VERSION` | 3.9.0 |
| `CONTRACT_VERSION` | 1.49.0 |
| `COVERAGE_VERSION` | 1.17.0 |
| `REPORT_VERSION` | 1.5.23 |
| `ASSISTANT_VERSION` | 1.3.11 |
| `INDEX_RULE_VERSION` | 2.9.12 (unchanged) |
| schema | v18 (unchanged) |

`OPENING_SCHEDULE_VERSION` is bumped because Phase A corrected two CR10
behaviours: a title must contain a schedule cue (not merely the words door and
window), and the finding evidence selects the schedule matching the occurrence's
printed project scope instead of the first series match. The finding group key
now includes both project scopes.

## Integration

* `analysis_coverage.opening_property_coverage` is additive.
* Results coverage rows show observations, same-basis comparisons,
  consistent/different counts and the incompatible-basis refusal count.
* The Results/review contract exposes it under `analysis_coverage`.
* Management and detailed PDFs print a property-consistency row, including the
  explicit fabrication/hole refusal and the 20 mm limitation.
* The deterministic assistant exposes the counts and the basis refusal in the
  coverage answer.
* The rule writes findings only; it does not write `visual_comparisons` or a
  second evidence store. R-J2/R-J3 and CR1–CR10 persist/read the same way.

## Non-goals

* No undocumented fabrication→hole transformation.
* No OCR-only, raster, VLM or provider authority.
* No schedule↔elevation property claim while the allowance is undocumented.
* No physical-instance identity, no confirmed defect, no engineering sign-off.

## Known review boundary

The rule reads the registered source PDF for schedule/`GATMÁL` pages because the
normal index does not persist the zero-width hair outlines that form the opening
rectangle. This is a bounded read (three pages in the real run), after SHA-256
verification, and it writes no geometry/index row. An adversarial reviewer may
reasonably prefer extending the geometry extractor to persist those strokes;
that would be a separate, larger authorized slice with re-indexing and is not
done here. The read is not a second indexing or comparison pipeline.

