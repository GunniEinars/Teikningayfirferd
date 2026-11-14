# EV-9D-M — How big is the text-document problem? (read-only measurement on dev; NO production change)

**Why (reviewer + advisor, 2026-11-14).** The engine's only page-role rule is
`classify_page_role(drawing_title)` in `bim_engine/dimension_annotations.py` (line ~702): a page is
`schedule_or_notes` only when its printed drawing TITLE contains a schedule word, otherwise `drawing`.
Registers (drawing lists) and specification books have no dimension annotations and often no usable title,
so they are treated as drawings. Nobody has measured how often that happens, what it costs (annotations,
findings, coverage numerators) or whether a structural signal could separate them. This phase measures it.
It decides whether a later wiring phase (EV-9D, which would touch indexing and the Phase 5H/5I baselines)
is worth doing. **Do not change any production file in this phase.**

## Data you may and may not use

* ALLOWED (read-only): `C:\Users\goe\Build\drawing-corpus\truth\dev_export\` (`dev_pages.tsv`, `dev_labels.tsv`,
  `baseline_dev_predictions.tsv`, `score_dev.py`) and the data roots named in `dev_pages.tsv` (`data_dir`
  column; open every database with `mode=ro`, never write to it). Dev has 101 pages. `dev_labels.tsv`
  column `truth_is_drawing` is `yes` (83), `no` (15) or `register` (3): treat `no` and `register` together as
  "text/non-drawing" (18 pages) and report the two separately where it matters.
* FORBIDDEN: everything else under `C:\Users\goe\Build\drawing-corpus\` (the private truth directory, sealed
  families, the 46 spent holdout pages, any `sealed` path), `%LOCALAPPDATA%\Teikningayfirferd`, the held-out
  family `case-USK23080234`. If a path is not named above, do not open it.
* Privacy (manual section 4.2): print COUNTS and structural classes only. Never print a title, drawing number,
  project name, file name or page text. Write per-page detail to a TSV under `%TEMP%\kilo\EV-9D-M\` that you do
  not open; reports carry aggregates only. Dev is regression data: nothing measured here is evidence of
  generalisation, and the report must say so.

## Allowed new files only

* `bim_review_engine/tools/page_role_probe.py` (read-only DEV tool; opens databases `mode=ro`; refuses a
  `data_dir` that is not named in the map it was given; may import `bim_engine` read-only helpers; writes
  only its output files),
* `bim_review_engine/tests/test_page_role_probe.py` (synthetic fixtures only; plus a grep-style test that no dev
  identifier/title/number appears as a literal in the tool or test, modelled on the existing
  `tests/test_titleblock_shadow.py` grep test, and an import-isolation test: the tool must not be imported by
  any `bim_engine` module),
* `snapshots/ev11/results_9d_m.json` (aggregate counts only),
* `docs/deepseek/reports/EV-9D-M.md`.

Edit nothing else except the queue status cell, one CHANGELOG line and one TESTING line (anchored edits).
No version constant changes. No schema change. Nothing user-visible.

## Required measurements (per class, counts only; "text" = labels `no` + `register`, "drawing" = `yes`)

1. **Current rule on dev.** For each dev page, `classify_page_role` applied to the page's persisted engine
   drawing title (read-only, from the page's persisted identity row; empty title counts as `drawing`).
   Report the 2x2 (text/drawing x schedule_or_notes/drawing) and the number of text pages classed `drawing`.
2. **What the misclassified text pages cost today.** For the text pages the rule classes as `drawing`: how many
   persisted dimension-annotation / dimension-candidate rows they own (find the table by Grep in
   `bim_engine/storage.py`; if you cannot identify it unambiguously, STOP and report), how many current
   findings cite them (by rule id), and whether they count in the "drawing page" numerator of
   `analysis_coverage` (the rule at `analysis_coverage.py` ~lines 990-1015 uses `classify_page_role`; report
   what it counts, do not change it).
3. **Candidate structural signals, computed from persisted page data only** (page row fields such as
   `char_count`, `text_line_count`, `span_count`, `image_block_count`, page size, plus the count of persisted
   dimension annotations; no OCR, no rendering, no network). For each signal give the distribution split by
   class (min/median/max or histogram buckets, counts only) and, for a threshold chosen from the text-versus-
   drawing separation on the pages themselves, the confusion matrix. Signals to try: characters per line,
   lines per page, fraction of pages of the same file that look the same (a book of near-identical text
   pages), zero persisted dimension annotations combined with a line count above a bound, absence of a
   title-block identity. State for every signal whether its separation is structural (explainable without
   looking at which family a page is in) or only fits dev.
4. **Safety direction.** Any role rule would be used to REMOVE a page from comparison subjects, so the error that
   matters is a real drawing wrongly called text. Report, for each candidate rule, drawing pages wrongly called
   text (must be 0 to be considered) and text pages correctly called text.
5. **Whole-population census (counts only, no labels needed).** Over EVERY page of every data root named in
   `dev_pages.tsv` (not only the labelled sample): pages the best candidate rule would call text, per family
   (family code only), and how many persisted dimension annotations and current findings those pages own.
   This sizes the real effect.

## Conditions and what happens next

There is no pass bar: this is measurement. The report ends with a recommendation to the reviewer, one of
(a) a structural rule exists that makes 0 drawing->text errors on dev and has a stated structural reason: name it
and the files a wiring phase would touch; (b) the existing title rule is adequate and the cost is small: say so
with the counts; (c) not separable on dev: say why. Do not implement the recommendation.

## Gates

New tests pass (`python -m pytest tests/test_page_role_probe.py -q`); the existing neighbours still pass:
`tests/test_titleblock_shadow.py`, `tests/test_ev9f_identity_guard.py`, `tests/test_ev9e_identity_scope.py`.
`git status` must show only the allowed files, the queue cell, CHANGELOG, TESTING.

## Report and Done when

The ten headings of the manual. State plainly: read-only, dev only, regression data, nothing user-visible,
holdout and sealed families never touched, not independently reviewed. Set the queue status of EV-9D-M to
AWAITING_REVIEW. No commit, push or tag. Do not start any other entry; the wiring phase is not yours to write.
