# EV-9C — Inert shadow title-block reader, built on dev labels only (NO production wiring)

> **Reviewer correction (2026-11-14):** the examples in rule 2 (number split across spans, number above its label) and the revision cues in rule 7 were taken from families `i2-f06`/`i2-f07`/`i2-f10`, then holdout. Those families are now DEV and the holdout thresholds below are superseded by EV-9C-F (`phases/EV-9C-F_titleblock_shadow_fix.md`).

**Why.** On the reviewer-labelled truth table (EV-9B, 103 drawing pages, extended by 25 pages from open intake-2
sets) the unchanged engine reads the sheet number correctly on about 55 % of drawing pages, is silent on about a
quarter and is WRONG on about 20 %: every wrong number is a value that repeats on every page of its file (a job
number, or a second per-file constant), which feeds false duplicate-sheet and convention findings. Titles are
silent on most pages and the project number on about half. 32 of the 46 wrong/silent numbers have the true
value in the native text, so most of the gap is reading logic, not OCR. This phase builds a better reader as an
INERT shadow, exactly like EV-3A: it proves the logic against labelled data and changes nothing a user sees.
Promotion needs a separate, later, sealed test (see `docs/deepseek/corpus/INTAKE2_SOURCES.md`, "Sealed promotion
protocol"). Nothing here is shown to a user.

**Depends on:** EV-11A accepted (it is), working tree clean. Held-out family `case-USK23080234`, all sealed
families (`i1-f02/f04/f05/f06`, `i2-f01/f02/f03/f08/f09/f11/f14`) and every HOLDOUT family below are forbidden
inputs.

## Data you may and may not use (hard rule, the reviewer scores the rest)

* **You may read:** `C:\Users\goe\Build\drawing-corpus\truth\dev_export\` only: `dev_labels.tsv` (labels),
  `dev_pages.tsv` (sample_id, family, data_dir, page_uid, file_index, page_index), `score_dev.py` (the dev scorer),
  `baseline_dev_predictions.tsv` (what the unchanged engine outputs on the dev pages). The read-only data roots
  named in `dev_pages.tsv` (`data_dir`) and the PDFs under them, but ONLY for the families in
  `dev_pages.tsv`. Dev has 91 pages (74 drawing pages, 17 non-drawing).
* **You must NOT** open, list, query, render or print anything else under `C:\Users\goe\Build\drawing-corpus\truth\`
  (it holds the reviewer's holdout labels), any data root or PDF of a family that is not in `dev_pages.tsv`
  (the HOLDOUT families are exactly the families listed as `holdout` in
  `snapshots/ev9/truth_9b_summary.json` and `snapshots/ev11/truth_11x_summary.json`), and
  `%TEMP%\kilo\ev9b\truth_sheet.tsv`. Your tool must refuse any `data_dir` not present in the map it is given.
* The reviewer (not you) runs your frozen reader on the full 147-page map (dev + holdout) and scores the holdout
  ONCE. You never see holdout pages, holdout labels or holdout scores. Do not try to guess them.

## Allowed new files only

* `bim_review_engine/bim_engine/titleblock_shadow.py` (new; pure read-side; version constant
  `TITLEBLOCK_SHADOW_VERSION = "1.0.0"` defined in this module, NOT in `constants.py`)
* `bim_review_engine/tools/titleblock_shadow.py` (new; DEV-only command-line wrapper: `--map MAP.tsv --out
  PREDICTIONS.tsv`; read-only SQLite (`mode=ro`); counts on stdout; never imported by the bridge, desktop, Rust
  or any pipeline step)
* `bim_review_engine/tests/test_titleblock_shadow.py` (new; synthetic fixtures only, no real drawing text)
* `snapshots/ev11/results_9c.json` (dev counts only) and `docs/deepseek/reports/EV-9C.md`
* documentation: a short EV-9C paragraph in `CHANGELOG.md`, `TESTING.md`, `ARCHITECTURE.md`, at most 3 lines in
  `AGENTS.md`, and the queue status cell.

No other source or test file may be modified (assert with `git diff --stat`: only the documentation files are
modified; everything else is untracked-new). No schema, migration, index rule, rule-set, contract, coverage,
report, assistant or any existing version constant. No provider/OCR/VLM/network. Never write to any database.

## What the reader must do

Input per page: the persisted `text_spans` (text, boxes, in the stored frame) of the page, its `pages` row
(size, rotation, crop box) and, for the file-level guard, the persisted spans of ALL other pages of the same file
in the same run. Output per page: `number`, `title`, `revision`, `project`; an empty value means "silent".

1. **Visual frame.** Rotated pages store spans in the unrotated frame. Read in the visual (rotated) frame; do not
   assume the title block is lower-right.
2. **Locate the block by structure and vocabulary, not by one template.** Use the existing label lexicon
   (`profiles.py`, Icelandic/English/generic) and layout facts: a value may sit right of its label, BELOW it, or
   ABOVE it (some blocks print the number first and the label under it); a block may be a vertical strip on the
   right, a horizontal band at the bottom, or a stacked table. Join spans that are one token split by letter
   spacing or by the PDF writer (a number can arrive as `EG-L-ÚT-0` + `14`). Prefer silence to a guess.
3. **Number.** The drawing's own sheet number, never the job/project number, never a date, never a page count
   ("7 OF 35 SHEETS"), never a scale or an address.
4. **File-level constant guard (required).** A value that is the candidate sheet number on most pages of one
   file is a per-file constant (a job number, or a second per-file number): do not emit it as `number`; emit it
   as `project` when it fits that role. Define "most" precisely in the module (a minimum page count and a minimum
   share, chosen from the dev pages and justified in the report) so that:
   * a file with fewer than three drawing pages is unaffected;
   * a genuine repeat (two pages of one file that legitimately carry the same sheet number, for example the two
     identical D-22 pages in one dev family) is kept;
   * a constant that is the only identifier on the page is still reported as `project`, not dropped silently.
5. **Project.** The job number / verknúmer / project number printed in the block (tender number only when no job
   number is printed). Not the project NAME, not a site, asset or facility number unless it is the only job
   identifier, not a date.
6. **Title.** Only the drawing-title lines (joined with spaces), NOT the project caption, the firm name, an
   address or the owner. Cap what you emit: a title longer than the evidence supports counts as wrong for the
   reviewer (see over-capture below).
7. **Revision.** Only from a labelled revision cell (Útg., Br., Rev., Revision, ...) that holds a value. A dash,
   an empty cell, a placeholder, a date, a change-list table row or an issue date is NOT a revision: stay silent.
8. **Non-drawing pages** (registers, covers, lists, specifications): emit nothing. Decide from title-block
   evidence on the page, not from a default.

Silence is acceptable and cheap; a WRONG value is expensive (it creates false findings). Where two readings are
plausible and you cannot decide from structure, stay silent. Every rule must be explained by structure,
vocabulary or geometry, never by a family, firm, project, file name or page position specific to a dev page.
The module must be deterministic and must not use any dev identifier, title or number as a literal (tests will
grep for this).

## Development rules

* Work from the dev pages only. After each change run `score_dev.py` on your predictions and keep a private log of
  states under `%TEMP%\kilo\ev9c\`; the report gives final numbers only.
* Do not tune a threshold to one page: a rule that fixes exactly one dev page and is not explained by a general
  structural reason must be dropped or reported as an overfit risk.
* Record in the report which dev pages remain wrong or silent and WHY, by class only (text not native,
  split across spans, rotated, label ambiguity, ...), never by quoting text or numbers.

## Self-check on dev (your own acceptance; NOT the reviewer's)

Pooled over the 74 dev drawing pages (baseline: number 37 correct / 17 wrong / 20 silent; title 11 / 3 / 60;
revision 25 correct, 3 false positive; project 24 correct, 1 wrong, 3 false positive; non-drawing false
positives 1), report with `score_dev.py` unchanged: per field the three states, per-family macro, and these
conversion counts against `baseline_dev_predictions.tsv`: silent→correct, silent→wrong, correct→wrong,
wrong→correct, wrong→silent. A change that turns a baseline-correct value into a wrong one, or a silent field
into a wrong one, must be justified page by page (by class). Required: zero correct→wrong and zero silent→wrong
on dev for `number` and `project`; if you cannot reach zero, say exactly which classes cause it and stop.

## Reviewer acceptance on the holdout (pre-registered now, applied once, by the reviewer)

On the 56 holdout pages (54 drawing pages; baseline number 31 correct / 4 wrong / 19 silent; title 14 / 2 / 38;
project 15 correct / 0 wrong / 32 silent; revision 11 correct, 2 false positive, 1 wrong) the frozen reader must,
using `score_all.py` (frozen scorer) plus the over-capture check:

* number: correct at least 39, wrong at most 4, ZERO silent→wrong and ZERO correct→wrong, and no holdout family
  loses a baseline-correct number;
* project: correct at least 20, ZERO new wrong;
* title: correct at least 22 and ZERO over-capture (a prediction whose normalised length exceeds twice the
  truth's plus ten characters counts as wrong);
* revision: correct at least the baseline (11) and false positives at most the baseline (2);
* non-drawing pages: false positives at most 1.

A fail means: the reader is NOT promoted, the holdout is spent for tuning (new holdout pages must be labelled
before any further iteration), and the report says which condition failed. A pass does NOT authorise production
use; it authorises the later sealed test.

## Tests (synthetic only)

Cover at least: value right of / below / above its label; a number split across two spans; a letter-spaced
number; rotated page (90 and 270); a job number repeated on every page of a 5-page file (not emitted as
`number`, emitted as `project`); a single-page file with a job number (unaffected); two pages of a 6-page file
with the same genuine sheet number (kept); a date next to a label (not a number); "7 OF 35 SHEETS" (not a
number); a revision cell holding "-" (silent) and a change-list table (silent); a register page (silent); a
title that must exclude a project caption; the read-only guard and the map guard (refuses a data_dir not in the
map); determinism (two runs byte-identical); the module imports nothing from the rule, bridge, scheduler or
persistence layers.

## Report (10 headings) and Done when

`results_9c.json` (dev counts only), the report, the tool, the module and the tests exist; the full Python gate
shows only the named baselines; desktop typecheck/layout/analysis, `cargo test` and the four packaging guards pass
unchanged; documentation is current. In the report state plainly: shadow only, nothing user-visible, holdout not
seen, not independently reviewed, native-text-only reader (pages whose title block is not native text are out of
scope here). Set the queue status AWAITING_REVIEW. No commit/push/tag. Do not start any other entry. Do not edit
`snapshots/ev9/`, `snapshots/ev10/` or `snapshots/ev11/truth_11x_summary.json`.
