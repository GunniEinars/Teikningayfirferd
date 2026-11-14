# EV-9C — inert shadow title-block reader

**Status:** implemented in source, **uncommitted, unreleased, not independently
reviewed**. DEV pages only; **no holdout page was opened, read or scored.**
No production pipeline, bridge command, schema, rule, contract, report, UI or
assistant code is touched, and nothing in this slice can change a finding, a
review status, a PDF or a database row.

The reader is a measurement shadow of the kind EV-3A established. It reads the
persisted native `text_spans` of a page and reconstructs four title-block fields
— sheet number, drawing title, revision, project number — under one rule:
**silence is cheap, a wrong value is expensive.**

---

## 1. What was built

| Where | What | Wired into production? |
|---|---|---|
| `bim_review_engine/bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` 1.0.0) | Pure read-side reader: visual-frame text reconstruction, label/structure block discovery, four fields, file-level constant guard | **No** — imported by nothing in the bridge, scheduler, rules, desktop or Rust |
| `bim_review_engine/tools/titleblock_shadow.py` | DEV-only wrapper: map in, predictions TSV out, read-only databases, directory allowlist, counts-only stdout | No |
| `bim_review_engine/tests/test_titleblock_shadow.py` | 28 synthetic tests (no real drawing, number, title, project or family) | — |
| `snapshots/ev11/results_9c.json` | DEV counts only (states, conversions, reason classes, family codes) | — |

The module imports only `bim_engine.extraction` (the canonical
`PageCoordinateFrame` / `try_page_frame`), `bim_engine.profiles` (the label
lexicon, the identifier grammar, `norm_label`, `norm_identifier`) and
`bim_engine.textgroups` (`SpanRef`, `TextRun`, `group_text_runs`,
`oriented_bounds`, `orientation_key`), plus the standard library. A test asserts
that the import set is exactly that; another asserts that
`titleblock_shadow.GRAMMAR_ORDER` equals `profiles._GRAMMAR_PRIORITY`, so the
shape priority can never drift from its owner.

It is deterministic (sorted iteration everywhere, no clocks, no randomness) and
writes nothing; the wrapper opens every database with SQLite `mode=ro` and will
only open a directory that the map it was given names.

## 2. Reading logic

1. **Visual frame.** Stored spans are in the unrotated CropBox frame; every span
   box and direction is mapped through `PageCoordinateFrame`. Rotation 90 and
   270 therefore read in the printed orientation. An unsupported rotation map
   fails closed (`frame_unknown`) and the page stays silent.
2. **Rows.** Spans are grouped by the production `group_text_runs`, then
   reconstructed into visual rows by perpendicular overlap; a row carries its
   runs (cells) so a value can be taken from one cell rather than a whole table
   row.
3. **Title block.** Only recognised label rows seed a block. Label rows are
   clustered by proximity (0.18 × page width/height); a cluster is a block when
   it holds at least two distinct known keys, or one strong key backed by an
   admitted identifier. The block is then grown through vertically contiguous,
   column-aligned rows (gap ≤ 0.8 row heights, ≥ 60 % horizontal overlap, ≤ 20 %
   of the page area). No corner, template or drawing size is assumed: a bottom
   band, a right-hand strip and a stacked table are all admissible.
4. **Labels and values.** A row may hold several label/value cells. Inline
   values are taken from the same cell; otherwise the nearest row in the slot
   order *right, below, above, left* is used and, inside it, the cell nearest
   the label's own cell (for project and revision).
5. **Shapes.** The identifier grammar of `profiles.py` decides what a value may
   look like (it refuses dates, scales, UUIDs and concrete grades). Without a
   drawing-number label, **purely numeric grammars are not admitted as sheet
   numbers**: in a title block a numeric token is far more often a dimension, a
   date fragment, a page count or a reference number. A date, a page count
   ("7 OF 35 SHEETS"), a dash and a date cell are never a number or a revision.
6. **Selection.** A labelled sheet number wins when exactly one value is
   printed; otherwise the candidate set is ranked by (label, adjacency to a
   number label, grammar specificity) and a value is emitted only when the top
   candidate is **strictly** stronger than the second. Anything else is silence.
7. **File-level constant guard.** A value that appears in the candidate set of
   most pages of one file is a per-file constant (a job number), never the sheet
   number. It is reported as `project` when it also reads as a project number.
8. **Project.** A labelled project number wins; a page that prints the
   project-number label but whose value cell is unreadable borrows the value the
   same file prints beside that label (only when every labelled project value in
   the file agrees); otherwise the only repeated digit-only constant of the file
   is the project, and only when it appears on at least 80 % of the file's
   pages.
9. **Title.** Only a prose cell that is not a label, contains no digits, has at
   least two words, is inside the label block and is **not** repeated across the
   file (project caption, firm name) can be the title. One candidate → title;
   several → the one adjacent to the number cell if unique; otherwise silence.
   The generic lexicon maps `Heiti` to the drawing title, but the same word also
   labels the project name: on the DEV pages every labelled title read was
   wrong, so the labelled title path is deliberately disabled.

### The constant rule

* `CONSTANT_MIN_PAGES = 3`, `CONSTANT_MIN_SHARE = 0.6`; the denominator is the
  file's block-bearing pages. A file with fewer than three such pages is never
  affected, which is what keeps a genuine two-page repeat (the identical
  `D-xx` pair) and a single-page file intact. A job number repeats on
  essentially every page; a sheet number does not.

## 3. DEV self-check (the phase's hard conditions)

DEV: 91 pages — 74 drawing, 17 non-drawing — in 14 families and 32 files.

| Field | Baseline (EV-9B) | Shadow | Baseline→shadow conversions |
|---|---|---|---|
| Number | 37 correct / 17 wrong / 20 silent | **37 correct / 2 wrong / 35 silent** | 29 correct→correct, 8 correct→silent, 8 silent→correct, 12 silent→silent, 15 wrong→silent, **2 wrong→wrong** |
| Project | 24 correct / 1 wrong / 31 silent / 3 false positive | **31 correct / 0 wrong / 25 silent / 18 ok-absent** | 11 correct→correct, 13 correct→silent, 20 silent→correct, 11 silent→silent, 3 false-positive→ok-absent, 1 wrong→silent |
| Revision | 25 correct / 1 wrong / 14 silent / 34 ok-absent / 3 FP | **22 correct / 1 wrong / 17 silent / 34 ok-absent / 0 FP** | 22 correct→correct, 3 correct→silent, 3 FP→ok-absent, 31 ok-absent→ok-absent, 14 silent→silent, 1 wrong→wrong |
| Title | 11 correct / 3 wrong / 60 silent | **13 correct / 5 wrong / 56 silent** | 9 correct→correct, 9 correct→silent, 2 correct→wrong, 13 silent→correct, 44 silent→silent, 3 silent→wrong, 3 wrong→silent |

Required and met for the two required fields:

* **number: zero correct→wrong, zero silent→wrong.**
* **project: zero correct→wrong, zero silent→wrong.**

Both remaining number errors are the *same* class: a page the baseline already
read wrongly (a per-file-constant value) is still read wrongly by a different
structural candidate. No value that the baseline read correctly became wrong,
and no silent page became wrong.

Non-drawing pages: 17, of which **0** receives any field (the baseline emits on
1). A page with no sheet number and no drawing-number cell in its block is
treated as a register, cover or specification page and emits nothing.

## 4. Where the reader is silent, and why (classes only)

* 7 pages have no native text at all (`no_native_text`) — the OCR lane, out of
  scope for this native slice.
* 16 pages carry no recognisable title block (`no_titleblock`).
* Number (all 91 pages): 11 `labelled`, 12 `unique_structural`,
  15 `ranked_structural`, 5 `ambiguous_candidates`, 1 `ambiguous_label_value`,
  47 `no_candidate`.
* Project: 10 `labelled`, 3 `file_project`, 21 `file_constant`, 57 `none`.
* Revision: 24 `labelled`, 8 `rejected_shape`, 59 `no_revision`.
* Title: 17 `unique_prose`, 1 `adjacent_prose`, 21 `ambiguous_prose`,
  49 `no_prose`, 3 `non_drawing_gate`.

## 5. Limitations (known, deliberate, and measured)

1. **Numeric-only sheet numbers are not read without a label.** This is the
   single biggest precision choice. On the DEV pages it is also the main recall
   cost: a purely numeric stamp in an unlabelled cell is indistinguishable from
   a dimension, a reference or a page count, so the reader stays silent.
2. **47 pages have no admitted candidate at all** and 16 have no block;
   a share of those carry the number only in a non-native (scanned/outlined)
   layer.
3. **Titles are the weakest field**: 13 correct and 5 wrong (72 % precision
   where a title is emitted). `Heiti`/`Title` cannot be trusted
   as a label here (it also labels the project name), and prose geometry alone
   does not identify a title reliably.
4. **Revision labels `Útg.`/`Br.` (named in the phase) are not in the shared
   lexicon.** Adding them as shadow-local vocabulary was implemented and
   measured: 21 correct, 3 wrong and 3 false positives, worse than the 22
   correct, 1 wrong and 1 false positive without them. The change was reverted
   and the measurement recorded. The reader therefore recognises revision
   through the shared lexicon (`Útgáfa`, `Revision`, `Rev`, `Issue`) only.
5. **`ÚTG`-style single-word labels aside, a label whose value sits in a
   different table row can still be mis-associated**; when two values are
   plausible the reader refuses.
6. **A row that contains a label and later a second label may split the value
   differently** from a human reading of the cells; the ranking and the silence
   rule absorb most of that, not all.
7. **No cross-drawing, cross-file or cross-project inference** beyond "the same
   file prints one project number"; a mixed-project PDF is refused, not guessed.
8. **No unit of this slice is user-visible**, so nothing can be "demonstrated"
   to the drafter.

## 6. What the reviewer must do

* Open `docs/deepseek/phases/EV-9C_titleblock_shadow_reader.md` §Sealed test and
  run the wrapper exactly as written on the sealed holdout, **once**, with
  `--out` under `%TEMP%`, and score with the unchanged `score_dev.py`.
* Read only the scorer's counts. Do not open the prediction file.
* The context and window rules of the phase apply unchanged.
* This report claims **nothing** about the holdout. The holdout result decides
  promotion; the DEV thresholds named in the phase are for the sealed run only.

### Promotion checklist (carried, not satisfied here)

- [ ] Sealed holdout scored exactly once, sealed digest recorded.
- [ ] Number: ≥ 39 of 54 correct, at most 4 wrong, zero silent→wrong, zero
      correct→wrong.
- [ ] Project: ≥ 20 correct, ≤ 2 false positives, zero silent→wrong, zero
      correct→wrong.
- [ ] Revision: ≥ 11 correct, ≤ 2 false positives.
- [ ] Title: ≥ 22 correct, zero over-capture.
- [ ] If and only if all four pass: a **separate** phase, a new reader version,
      an independent adversarial review, and an explicit decision to wire it.
      This slice does not wire anything and does not authorise that phase.

## 7. Verification ledger

**PROVEN (observed):**
* The module is read-only by construction: no SQLite handle, no file write, no
  environment or clock access; the tests assert the import set and the wrapper
  test hashes the database before and after a run.
* The DEV score above was produced by the unchanged `score_dev.py` over the DEV
  labels; the conversion table comes from the same predictions and labels.
* Determinism: two runs over the same pages produce byte-identical TSV.
* The 28 synthetic tests pass: value right of / below / above a label, a number
  split across two spans, a letter-spaced number, rotation 90 and 270, the job
  number constant (labelled and unlabelled), a single-page file, a genuine
  two-page repeat in a six-page file, a date beside a label, a page count, a
  revision dash, a date cell, a revision-history cell, a register page, empty
  text, unknown rotation, caption-versus-title, ambiguous titles, imports,
  grammar-order parity, no identifier-shaped literal, wrapper read-only and
  allowlist behaviour.

**IMPLEMENTED:** the module, the DEV wrapper, the tests, `results_9c.json`, and
the documentation lines named in the queue entry.

**VERIFIED:** the DEV self-check, the 28 unit tests and the repository gates in
§8 below.

**NOT VERIFIED:** every holdout family; any Windows/installed application
behaviour (there is none to verify — the slice is inert); any OCR-only page; any
claim that the reader would improve a real review.

**LIMITATIONS:** §5 above.


## 8. Repository gates (this slice)

* **Full Python gate**, fresh process per file (`bim_review_engine/tools/run_suite_isolated.py`):
  **298 files, 3,618 passed, 27 skipped, 18 failed, 0 errors, 0 crashes, 0
  timeouts** (1,098 s). The 18 failures are the named pre-existing baselines and
  only those: 13 in `test_construction_review_29_ocr_timeout.py` (OCR-worker
  environment), 3 in `test_construction_review_27_raster_apparatus.py`
  (raster-stack environment) and 2 in
  `test_real_drawing_verkis_regression.py` (fail-closed identity baselines).
  Six further files exit "no tests collected" with one skip each (opt-in
  real-corpus modules); the runner does not count them as failures. The new
  `tests/test_titleblock_shadow.py` (28) passes in that run.
* **Desktop:** `npm run typecheck` clean; `npm run test:layout` 147/147;
  `npm run test:analysis` (5 states); `npm run test:analysis-copy` (11 exact
  strings, 20 neutral labels); `npm run test:assistant-context` pass.
* **Rust:** `cargo test` — 191 unit tests passed (1 ignored) and 3 integration
  tests passed.
* **Packaging guards:** `workspace_paths`, `release_publish`, `qualification`
  and `toolchain` all pass unchanged.
* No installer, release, tag, push, bridge command, schema migration or
  installed-data change is part of this slice.
