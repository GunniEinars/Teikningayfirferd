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

## Report

`docs/deepseek/reports/EV-15B-8D-T.md`: what each case returned (stored identity, effective identity, scope), which are xfail and why,
runtime. Stop after the report.
