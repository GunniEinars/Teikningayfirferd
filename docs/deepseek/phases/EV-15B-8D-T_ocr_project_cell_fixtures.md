# EV-15B-8D-T — Real-OCR fixtures for project-number versus drawing-number cells (tests only; no source edit)

**Why (reviewer + advisor, 2026-11-16).** A raster measurement on dev pages showed every wrong scanned identity was the sheet's *project*
number taken as the sheet number. Three shapes occur: (1) the same value printed in a project cell and a drawing-number cell,
(2) one drawing-number cell holding two values (the true sheet number plus a numeric job number), (3) the project cell bound to the
drawing-number label by the OCR slot binding. The reviewer added a page-local guard for shape (1) (`identity_guard` 1.1.0,
`REASON_OCR_PROJECT_FIELD`). Shapes (2) and (3) are known defects with no fix yet. You build the synthetic real-OCR fixtures that pin
all three, so the fixes can be driven and regressions seen.

## Rules

* Read first: `bim_review_engine/tests/test_ocr_stage3_real.py` (its fixture renderer and the way it indexes a rendered PDF with real
  OCR), `tests/_stage3_fixtures.py`, `bim_engine/identity_guard.py`, `tests/test_ev15b8d_ocr_identity_guard.py`.
* Allowed new files only: `bim_review_engine/tests/test_ev15b8d_ocr_project_cells.py`, `docs/deepseek/reports/EV-15B-8D-T.md`.
  Anchored edit: the queue status cell. No source, other test, version, snapshot or document edit.
* Use `.venv-ocr\Scripts\python.exe`; render with the same helper style as stage 3 (synthetic text only; no client drawing, no dev data).
* Rotations 0 only for the three shapes; add one rotated (90) copy of shape (1).

## Cases (each indexes with real OCR under the full-review config, then reads the identity through `identity_guard.effective_identity`)

1. **Shape 1.** Title block with labels `Project no.` / `Drawing no.` (use the Icelandic labels the stage-3 renderer uses) both printing
   `1280863`. Assert the effective `full_identifier` is empty (the guard rejects it) and the stored column is unchanged. Assert the
   same page with distinct values (`1280863` project, `A-101` drawing) keeps `A-101`.
2. **Shape 2.** The drawing-number cell holds `00-2-47-01` and `101481` on two lines (or separated by a bar), the project cell
   `101481`. Assert the effective identity is NOT `101481`. If the engine returns `101481`, mark the test
   `@pytest.mark.xfail(strict=True, reason="EV-15B-8D-T S2: two values in one cell, job number chosen")`; if it returns the right
   value or nothing, make it a plain passing test.
3. **Shape 3.** A block whose project cell value sits directly left of the drawing-number label and the true drawing-number value
   below it. Assert the identity is the true drawing number or empty, never the project value (xfail strict if it is the project value).
4. **Control.** A plain block with one project and one drawing number each: correct identity kept. Assert guard evidence is absent.

5. **F1 shapes, end to end (added after the EV-15B-8A review).** EV-15B-8A proved at predicate level that five non-title-block shapes
   become sheet identities through the body-tile fallback: a notes block printing `DRAWING NO.` + `REV`; a one-row drawing register;
   a detail's mini-title block; a foreign-discipline stamp; a keynote legend printing `SHEET NO.` + `REV`. Read
   `tests/test_ev15b8a_review_probes.py` for the exact label texts. Render each shape on a page whose REAL title block is either
   (a) present and legible in the bottom-right, or (b) absent/unreadable (a blank bottom-right), and place the shape once in the right
   half and once in the left half of the page. Run real OCR + the production indexing path exactly as in cases 1-4 and record the stored
   `full_identifier`, `identity_text_scope` and `identifier_authority`. Assertion (the correct behaviour): the shape's number is NEVER
   the page identity. Mark each (shape, real block, half) combination that currently yields the shape's number
   `@pytest.mark.xfail(strict=True, reason="EV-15B-8D-T F1: <shape> adopted")`; passing combinations are plain tests. In (a) the real
   block's own number must win or the page be silent; a shape number winning over a legible real block is the worst case: say so in the report.
   Keep the case count small (5 shapes x 2 real-block states x 2 halves = 20 renders; use the same compact page size as stage 3).

## Report

`docs/deepseek/reports/EV-15B-8D-T.md`: what each case returned (stored identity, effective identity, scope), which are xfail and why,
runtime. Stop after the report.
