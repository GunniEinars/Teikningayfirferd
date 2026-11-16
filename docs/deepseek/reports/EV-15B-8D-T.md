# EV-15B-8D-T — real-OCR fixtures for project-number versus drawing-number cells

1. **Phase and goal (one sentence).** Build synthetic real-OCR fixtures that pin three scanned
   title-block identity shapes (same value in the project and drawing-number cells; two values in
   one cell; a project value bound to the drawing-number label) and the five EV-15B-8A F1
   non-title-block shapes end to end, tests only, with strict xfail where the defect is open.

2. **Files changed (path + reason) and files deliberately left untouched.**
   - `bim_review_engine/tests/test_ev15b8d_ocr_project_cells.py` (new): 27 tests — 7 base-case
     tests (cases 1-4, the rotated shape-1 copy and an added second shape-2 pin) and the 20 F1
     combinations. It renders synthetic Arial pages at the stage-3 compact size (842 x 1191 pt,
     200 dpi), indexes them with the real local OCR engine under the stage-3 full-review config,
     and reads the identity through `identity_guard.effective_identity`.
   - `docs/deepseek/reports/EV-15B-8D-T.md` (new, this report).
   - `docs/deepseek/QUEUE.md`: the EV-15B-8D-T status cell only (now `AWAITING_REVIEW`).
   - Deliberately untouched: no engine/source, no existing test, no version string, no schema, no
     snapshot, no CHANGELOG/TESTING/AGENTS or other document (the phase forbids them), no
     desktop/Rust, no installed data. Measurement records are outside the repo:
     `%TEMP%\kilo\ev15b8d-t\observations.json` (synthetic values only).

3. **Behaviour.** None: measurement/tests only. No production code, data or user-visible surface
   changed.

4. **Verified (command + result for each check; counts).**
   Isolated OCR interpreter (`.venv-ocr\Scripts\python.exe`), from `bim_review_engine`:
   - `python -m pytest tests/test_ev15b8d_ocr_project_cells.py --collect-only -q` → 27 tests
     collected.
   - `python -m pytest tests/test_ev15b8d_ocr_project_cells.py -q -k "not test_f1" -p no:cacheprovider -rxX`
     → 5 passed, 2 xfailed in 255.00 s.
   - `... -k "test_f1 and (detail_mini_title_block or foreign_discipline_stamp)" ... -rxX`
     → 4 passed, 4 xfailed in 295.93 s.
   - `... -k "test_f1 and (keynote_legend or notes_block_with_rev or single_row_register)" ... -rxX`
     → 6 passed, 6 xfailed in 465.80 s.
   - Total: 15 passed, 12 strict xfailed, 0 failed; about 17 min of real OCR across the three
     processes. Re-running the base cases reproduced every recorded stored/effective value.

   Measured rows (stored = extractor column, effective = what cross-sheet consumers read):

   | Case | stored | effective | scope | authority | guard reason | result |
   |---|---|---|---|---|---|---|
   | shape 1, same value, upright | `1280863` | `1280863` | `body_tile_fallback` | `ocr_supported` | none (project field absent) | strict xfail |
   | shape 1, same value, rotated 90 | `1280863` | none | none | `ocr_supported` | `ocr_project_number_field` | pass |
   | shape 1, distinct values | `A-101` | `A-101` | none | `ocr_supported` | none | pass |
   | shape 2, two values in one cell | `101481` | none | none | `ocr_supported` | `ocr_project_number_field` | effective pass; stored strict xfail |
   | shape 3, value left of the label | `A-101` | `A-101` | none | `ocr_supported` | none | pass |
   | control, one project + one number | `A-101` | `A-101` | none | `ocr_supported` | none (no guard evidence) | pass |
   | F1, real block present, left half (all 5 shapes) | `A-101` | `A-101` | none | `ocr_supported` | none | pass (5) |
   | F1, real block present, right half (all 5 shapes) | none | none | none | `ambiguous` | none | pass (5, silent) |
   | F1, no real block, left half (all 5 shapes) | shape number | shape number | none | `ocr_supported` | none | strict xfail (5) |
   | F1, no real block, right half (all 5 shapes) | shape number | shape number | none | `ocr_supported` | none | strict xfail (5) |

   F1 shape numbers observed as adopted: `A-102` (notes block), `D-301` (register row), `D-201`
   (detail mini-title block), `V-9001` (foreign stamp), `K-1` (keynote legend). The worst case the
   phase names — a shape number winning over a legible real block — did **not** occur: with the
   block present the block's `A-101` wins in the left half and the page is silent (ambiguous, the
   shape still enters the candidate set) in the right half.

5. **Not verified / limitations / assumptions (explicit).**
   - Synthetic renders only; no real scanned drawing was read. Arial must exist (the stage-3
     renderer's requirement).
   - The left-half "no real block" path was exercised through a **title-block prior**, not through
     `body_tile_fallback`: the recorded `identity_text_scope` is null and the source `titleblock`.
     EV-15B-8F's left-hand priors (and the right priors) cover both page halves, so no placement
     leaves the shape to the body tiles alone. The assertion (the shape is never the identity)
     still holds, but the fixture does not isolate the fallback path the phase's premise names.
   - Shape 1 was rendered in one upright layout and one 90-degree copy; other geometries, other
     rotations and degraded scans are untested.
   - Shape 3 did not reproduce the label-binding defect on this layout: the engine read `A-101`.
     Whether the real-world shape needs a different geometry is not established by this fixture.
   - Real-OCR sensitivity: the strict xfails depend on today's reads; a future engine/model change
     can legitimately turn one into a strict XPASS, which is the intended forcing signal.
   - The stage-3 real-OCR suite's 12 known Stage 3 failures were not re-run; this file is a
     separate module. No native GUI, packaging or installed-app check.

6. **Engineering-claim audit.** None: no new user-visible or report statement rests on stored
   evidence; the file asserts existing and currently-failing behaviour only.

7. **Documentation updated (file + anchor phrase).** This report (new file). `docs/deepseek/QUEUE.md`
   entry status cell set to `AWAITING_REVIEW`. No other document was touched, per the phase's
   allowed-file rule.

8. **Version/schema changes and pinned tests updated.** None. No engine, schema, contract, report or
   assistant version changed; no existing test or pinned hash was edited.

9. **Observations and risks (including anything noticed outside scope).**
   - **New defect exposed (S1, upright).** The same value in the project and drawing-number cells
     reaches the page identity through the body-tile fallback, whose persisted title-block fields
     are `drawing_number`, `issue`, `scale` only — **no `project_number`** — so the EV-15B-8D OCR
     project-field rule has nothing to compare and the effective identity keeps `1280863`. The
     same content rotated 90 degrees qualifies through the title block, persists the project field
     and is rejected. The guard's coverage therefore depends on which path produced the identity,
     not only on the printed shape.
   - **S2 is masked, not closed.** The engine chose `101481` (the second value in the drawing-number
     cell), but the guard blanks the effective view because the project cell prints the same value.
     The stored column is still wrong; the strict xfail pins that, while the effective-view test
     passes. A future guard change that stops blanking this shape would fail the effective test.
   - **F1 remains open without a real block** in both halves for all five shapes; with a legible
     block the real number wins on the left and the page is silent on the right. The silent right
     outcome loses the sheet identity on a page that carries a perfectly legible real block — worth
     the reviewer's attention, though it satisfies the phase's allowed outcome.
   - Runtime is about 3-4 min per shape group (four pages, one OCR runtime) and about 17 min for the
     file in three processes; a single-process full run takes longer than the 10-minute tool cap but
     is one logical session.
   - Working-tree note: `bim_review_engine/bim_engine/constants.py` was already reported as modified
     when this session started and `git diff` shows no content change (line-ending index only); it
     was not touched by this phase.

10. **Confirmation.** No production data (`%LOCALAPPDATA%\Teikningayfirferd`), no held-out family
    (`case-USK23080234`), no network/provider/OCR cloud call (real local OCR only, Python network
    blocked around indexing), no installer/build, nothing committed, staged or pushed, and no other
    queue entry started. All fixture text is synthetic; only counts and synthetic values appear in
    this report and in the temp record.

VERDICT: PASS WITH DEFECTS (12 strict xfails pin open failures: upright shape 1 escapes the 8D
rule through the body-tile fallback with no persisted project field; shape 2's engine still chooses
the job number; all five F1 shapes are adopted in both halves when no real title block is legible).
Self-acceptance only, not independent review.
