# EV-9C-F — shadow title-block reader fix pass

Status: **AWAITING_REVIEW** (uncommitted, unreleased, not independently reviewed).
Phase: `docs/deepseek/phases/EV-9C-F_titleblock_shadow_fix.md`.
Reader: `bim_engine/titleblock_shadow.py`, `TITLEBLOCK_SHADOW_VERSION` **1.1.0**.
Tool: `tools/titleblock_shadow.py` (`--mode shadow|composed`, default `shadow`).

Privacy: this report gives counts, state names, reason codes and family codes only.
No drawing number, drawing title, project number, file name or page content is
reproduced. The DEV holdout was not opened.

## 1. What this pass did

The EV-9C shadow reader lost values that the unchanged engine already read
correctly. This pass (a) diagnosed every loss on DEV by class, (b) fixed the
structural causes where a general rule exists, and (c) added a `composed` mode
that keeps the engine's own persisted value per field unless a structural guard
rejects it.

`composed` (the artefact the sealed test will freeze) reads, per page:

* the latest run that owns the page's `drawing_identities` row
  (`full_identifier`, `drawing_title`, `revision_issue`) and its
  `titleblock_fields` rows (`field_key = 'project_number'`);
* multiple distinct values for one field are treated as absent (fail closed);
* nothing is written anywhere; the reader still queries no database, the DEV
  tool passes the values in.

Guards in `composed`:

| Field | Kept from the engine | Otherwise |
|---|---|---|
| number | value is not a per-file constant, not a value that contains one as a digit sequence, and not the page's project number | shadow number, else silent |
| project | single token, 3–20 chars, ≥3 digits, and not equal to the composed sheet number | shadow project, else silent |
| title | non-empty | shadow title, else silent |
| revision | non-empty | shadow revision, else silent |

A page is a drawing sheet when it has an engine number, a shadow number, or a
drawing-number/drawing-label cell. Otherwise nothing is emitted, even when the
engine persisted a stray title/project cell (EV-9C's non-drawing gate).

Structural shadow fixes (all general, none keyed to a family, firm, project,
file or dev page):

* **Label-cell geometry.** The slot row is found against the label's own cell, so
  a value printed above/below a label in a wide band is no longer hidden by the
  band, and a neighbouring field's value is no longer taken for this label's.
* **Multi-cell slot rows.** A slot row with several separated cells is never
  joined; the value is a cell. A trailing caption after a label is not a value
  (a printed sheet number contains a digit). Where several cells next to the
  label hold identifiers, the label's value must agree; two different values
  are an ambiguity and stay silent.
* **Declared number cell unreadable.** If the drawing-number cell exists but
  holds no admitted identifier (a date-shaped stamp, a placeholder, a caption),
  a structural token elsewhere in the block is not a substitute: the page is
  silent.
* **Dotted numbers.** A labelled dotted value (`99.99.99`) is a plausible sheet
  number; a printed chain (`30+80+30`) still never is.
* **Minimum number length.** A sheet number shorter than 4 characters is a
  fragment of a split value or a suffix, never a printed number.
* **Titles.** A visual band that joins two columns is a table row, not a title;
  a title is read only in the block's own label column.
* **Revision.** The shared lexicon is unchanged. The short cues `Útg.`/`Br.`
  were measured again with the final geometry and kept **off** (section 4).

## 2. DEV result (conditions)

101 DEV pages, 83 drawing, 18 non-drawing, 17 families, 36 files.
Baseline (the unchanged engine): number 37 correct / 17 wrong / 29 silent;
title 11 / 3 / 69; revision 25 / 1 / 3 FP; project 24 / 1 / 3 FP; one
non-drawing number/title emitted.

`composed`, pooled over the 83 drawing pages:

| Field | Correct | Wrong | Silent / other | Condition |
|---|---:|---:|---|---|
| number | **45** | **2** | 36 silent | correct ≥45, wrong ≤3, zero correct→wrong, zero silent→wrong, no family loses — **all pass** |
| project | **45** | **0** | 16 silent, 22 ok-absent | correct ≥30, zero wrong, zero correct→wrong — **pass** |
| title | **28** | **3** | 52 silent | correct ≥18, wrong ≤3, over-capture 0 — **pass** |
| revision | **25** | **1** | 3 FP, 36 ok-absent, 17 silent, 1 unscored | correct ≥25, FP ≤3, wrong ≤1 — **pass** |

Non-drawing pages: **0** number or title emitted.

Key conversions vs baseline:

* number: 37 correct→correct, 15 wrong→silent, 8 silent→correct, 2 wrong→wrong,
  21 silent→silent, **0 correct→wrong, 0 silent→wrong**; per-family table in
  `snapshots/ev11/results_9c.json`. No family loses a baseline-correct number.
* project: 24 correct→correct, 3 FP→ok-absent, 1 wrong→silent, 21 silent→correct,
  0 correct→wrong.
* title: 11 correct→correct, 17 silent→correct, 3 wrong→wrong (all three were
  already wrong in the baseline and are kept because they are the engine's
  value), 0 silent→wrong, 0 over-capture.
* revision: 25 correct→correct, 3 FP→FP (the baseline's own), 1 wrong→wrong.

Shadow mode (information only; the sealed test does not read it) is in
`results_9c.json`: number 32/2/49, title 19/3/61, revision 24/1/39 ok-absent,
project 36/0/25. Shadow recall is deliberately lower than EV-9C's because a
declared-but-unreadable number cell now stays silent instead of guessing.

## 3. Diagnosis of the losses (phase task 1)

EV-9C's original conversions and their classes (traces from the EV-9C rule set):

| Field | Losses | Classes |
|---|---:|---|
| number | 8 | `no_candidate` 5 (numeric-only value with no admitted label/candidate), `ambiguous_candidates` 3 |
| project | 13 | no project label in the selected block 12, `file_constant` 1 |
| revision | 3 | `rejected_shape` 3 (the value cell was not the aligned short code) |

With the final rules the shadow-side losses are: number 13 (`label_slot_unread`
10, `ambiguous_candidates` 1, `constant_suppressed` 1, `no_candidate` 1),
project 9 (no label in the block 8, `file_constant` 1), revision 1
(`rejected_shape` 1).

Every one of these is a value the engine itself persisted correctly; `composed`
recovers all of them (correct→correct above), which is the general rule the
phase asked for ("accept the baseline's value when the shadow's own evidence
agrees with it") implemented at the field level with a guard.

## 4. Silent pages with a visible label (phase task 2)

Four pages in the two newest families had a drawing-number label and a
contiguous value yet stayed silent. Classes and structural answers:

1. **Value above a label in a wide, multi-cell band.** The slot search worked
   from the whole band, so the value was outside the search rectangle. Fixed by
   searching from the label's own cell.
2. **Two labels share one value row** (one label's value stood in the other's
   slot). Fixed by taking the cell, not the band, and requiring the label's
   slots to agree.
3. **A trailing caption after the label** (a word, no digit) was taken as the
   inline value, hiding the real value above. Fixed: a caption is not a number.
4. **The declared number cell holds a date-shaped stamp**; an unrelated
   structural token elsewhere was chosen instead. Fixed: the declared cell
   being unreadable makes the page silent, not guessed.

One of these pages carries a date-shaped *true* number. The reader now stays
silent there (the number is refused as a date) rather than emitting an
unrelated token; the engine's own value is silent too, so `composed` is silent.
That is a known residual silence, not a wrong value.

## 5. Revision cues (phase task 3)

Measured with a local copy of the lexicon (the shared owner is not modified),
final geometry, 83 drawing pages:

| | correct | wrong | false positive | silent | ok-absent |
|---|---:|---:|---:|---:|---:|
| without `Útg.`/`Br.` | 24 | 1 | 0 | 18 | 39 |
| with `Útg.`/`Br.` | 24 | 3 | 1 | 16 | 38 |

Conversions with the cues: `silent→correct` 1, `silent→wrong` 1,
`correct→wrong` 1, `ok_absent→false_positive` 1. A dash, empty cell, date and
change-list row still stay silent through the structural guard. The cues are
**kept off**: no net correct gain, two new wrong readings, one new false
positive. This supersedes EV-9C's earlier reverted measurement with the final
geometry and the same conclusion.

## 6. Labelled title path (phase task 4)

The labelled title path (`drawing_title` label) is still disabled. Measured on
the 8 drawing pages where the label was recognised: **3 correct, 5 wrong** (and 59
other drawing pages print no such label; the rest have no recognised block). Every wrong is the nearest single-token cell of a band that joins
two columns - a table row, not the drawing title. The label does not identify
which cell in such a band is the title, so no structural guard was found. It stays off. Titles are read from the structural
prose path (19 correct / 3 wrong in shadow mode; in `composed` 28 correct and
the 3 wrongs are the engine's own baseline-wrong values, kept by design).

## 7. Files changed

* `bim_review_engine/bim_engine/titleblock_shadow.py` (version 1.1.0): composed
  mode, label-cell slots, multi-cell/multi-slot agreement, caption skip,
  declared-cell silence, dotted labelled numbers, minimum number length,
  multi-column title rejection, label-column title filter, per-file engine
  constant guard, project-shape/role guards, non-drawing gate for composed.
* `bim_review_engine/tools/titleblock_shadow.py`: `--mode`, read-only engine
  value lookup (latest run, fail closed on ambiguity), mode in the summary.
* `bim_review_engine/tests/test_titleblock_shadow.py`: 12 new synthetic tests
  (40 total) covering every new rule and composed mode; deterministic.
* `snapshots/ev11/results_9c.json`: both modes' DEV counts and conversions.
* This report.

No other file is touched: the production rule/bridge/desktop/Rust/persistence
code, the shared label lexicon and the database schema are unchanged. The reader
still imports only `extraction`, `profiles`, `textgroups` and the standard
library and writes nothing.

## 8. Proof run

* `python -m pytest bim_review_engine/tests/test_titleblock_shadow.py -q` →
  40 passed.
* DEV map (101 pages): `--mode shadow` and `--mode composed`; two consecutive
  composed runs are byte-identical (SHA-256 equal).
* DEV scoring via the reviewer's `score_dev.py` (read-only); all conditions in
  section 2 pass.
* Full Python gate with the isolated runner (fresh process per file): 298 files /
  3,630 passed / 27 skipped / 18 failed / 0 errors / 0 crashes / 0 timeouts; the
  18 failures are only the three named pre-existing baseline files (13
  OCR-worker, 3 raster-stack, 2 Verkis).
* Desktop: typecheck, layout (147/147), analysis, analysis-copy and
  assistant-context pass. Rust: 191 unit + 3 integration (1 ignored). The four
  packaging guards pass.
* No schema change, no migration, no network, no UI, no product path.

## 9. Limitations

* DEV only. The sealed DEV holdout was not opened; the reviewer runs it with the
  frozen composed mode.
* The composed mode trusts the engine's persisted identity row for
  title/revision (kept unless empty); three engine titles and one engine
  revision are wrong on DEV and are kept by design (the conditions allow them).
* A date-shaped true sheet number is refused (silent) rather than read.
* The engine's project value is kept when it is number-shaped and not the sheet
  number; a wrong but number-shaped project value would be kept.
* `composed` measures the engine's own per-file constant on the pages of one
  file that carry an engine number, plus the shadow's constant set and a
  digit-subsequence match; it is not a general identity model.
* The reader remains inert: no production pipeline imports it.

## 10. Recommendation

Ready for adversarial review (`AWAITING_REVIEW`). Do not open the holdout, do
not begin a later slice, and do not set `ACCEPTED`/`READY` without the
reviewer's sealed run.
