# EV-13B — What actually empties the title-block prior? (read-only attribution; NO change to production, tests or versions)

**Why (reviewer + advisor, 2026-11-15; EV-13A accepted as a diagnosis).** EV-13A showed that 10 of the 13 failing cases
never reach the authority policy because the identity evidence (`role == title_block` observations) is empty or
fragmentary, and it named one shared cause ("fixed prior at `x0 + width*0.65` plus a role filter"). That is over-unified:

* Only A3 and the Icelandic fixture have a measured clip mechanism (title-block-role readings are suffix fragments of the
  body readings, about 28 pt offset).
* A1, A0, skewed, deskew and rotated 270 have prior regions that completed **without error or timeout** (reviewer
  checked `ocr_regions` in the probe's disposable databases: status `no_text` or `inspected_no_text`, attempts 2, error
  only "OCR produced no text") yet the body tiles of the same page read the block. EV-13A gives no cause for the zero.
  A prior that starts at 0.65 of the width covers most of a block that starts at 0.62, so clipping alone should give
  fragments, not nothing.
* Rotated 90 has one title-block-role run and no label, also unexplained; rotated 270 puts the block elsewhere in the
  stored frame (the 3F acceptance notes that the block of the rotated family sits right/top of the *stored* frame).
* History matters: `d4ef32b` (GENERALIZATION-3F, "Optimize raster OCR and restrict identity authority") deliberately
  narrowed the prior from 0.52 to 0.65 of the page width to save inference time and added the second (top) prior. The
  Stage 3 fixtures were written with the block at `0.62 * width`. Whether these 12 tests ever passed after that commit,
  and whether the narrowing is the cause, is unmeasured. A fix that moves the prior to match 0.62 would be fitting
  production to a synthetic fixture and is NOT acceptable as the conclusion.

This phase attributes the empty prior regions to a cause, with counterfactual and historical evidence, and counts how
much of the problem exists on real dev data. **Do not change production code, tests, versions, schema or installed
data.** Changing the title-block prior or the identity role filter is an owner-reserved decision (WORKFLOW section 2).

## Data rules

* Fixtures: the same synthetic fixtures as EV-13A (the tests' own builders). Dev data only under
  `C:\Users\goe\Build\drawing-corpus\truth\dev_export\` if a population count is attempted (requirement 5); nothing else
  from the corpus, no sealed or holdout family, no `%LOCALAPPDATA%`, no network, no provider.
* Report counts, booleans, fractions and closed-list classes only. Per-case detail to `%TEMP%\kilo\EV-13B\`.
* Use `.venv-ocr\Scripts\python.exe` for every OCR run; run long jobs in the background with a 900 s cap per file.
* Counterfactual runs happen ONLY in a disposable copy of the package under `%TEMP%\kilo\EV-13B\` (copy
  `bim_review_engine\bim_engine` and edit the literal there). The repository file is never edited, not even temporarily.
* The historical check uses `git worktree add "%TEMP%\kilo\EV-13B\wt-<sha>" <sha>` (detached, read-only use), removed with
  `git worktree remove` afterwards. Nothing is checked out in the repository tree itself.

## Allowed new files only

* `bim_review_engine/tools/ocr_prior_attribution.py` (DEV tool; may reuse the EV-13A probe's fixture builders by import),
* `bim_review_engine/tests/test_ocr_prior_attribution.py` (synthetic only; includes an import-isolation test),
* `snapshots/ev11/results_13b.json` (aggregate counts only),
* `docs/deepseek/reports/EV-13B.md`.

Anchored edits only: the queue status cell, one CHANGELOG entry, one TESTING line.

## Required work

1. **Geometry of the empty priors.** For each of the 11 EV-13A records, in the *stored* page frame (account for
   `/Rotate`): the fixture's printed-block rectangle (from the fixture builder's own geometry), each title-block-prior
   rectangle, the fraction of the block's width and area inside each prior, and the persisted region status
   (`completed`/`no_text`/`inspected_no_text`, attempts, error class). State, per case, whether the block lies mostly
   inside, partly inside or outside every prior. No text values.
2. **Why "no text" when the block is mostly inside?** For the cases where the block is mostly or fully inside a prior and
   the region still produced no text: record the inspection classification (`inspection_json` keys such as
   classification, ink/edge fractions), the render DPI and the crop size in pixels, and compare with the body tile that
   did read the same rows (same measurements). Use the closed list: `block_outside_prior`, `block_clipped_partially`,
   `crop_inspected_as_no_text` (the pre-OCR inspection rejected it: give the measured fractions against the thresholds),
   `ocr_returned_nothing_on_inspected_text`, `rotation_attempts_exhausted` (give which quarter turns were tried),
   `other`.
3. **Counterfactual.** In the disposable package copy only, rerun the 11 fixtures with the prior left edge at 0.52 (the
   pre-3F value) and, separately, at 0.0 (full width), policy and role filter unchanged. Report per case: identity
   recovered (yes/no), authority, region count and the OCR inference count (cost). State plainly that this tests the
   prior as a cause and is not a proposed fix.
4. **History.** Using detached worktrees, run `tests/test_ocr_stage3_real.py::test_real_raster_a3_titleblock_is_read`
   and one rotated case (`...recovers_identity[90]`) at `d4ef32b^` and at `d4ef32b`, under `.venv-ocr` with `PYTHONPATH`
   pointing at the worktree's `bim_review_engine`. Report pass/fail at each, so the reviewer can see whether the 3F
   narrowing is when they started failing. If a worktree cannot be built or the run exceeds the cap, say so and stop that
   item; do not guess.
5. **Real-data relevance (counts only).** If `truth\dev_export\` or an index built from it records scanned/raster pages,
   count: raster pages total; pages with an unresolved or empty identity; of those, pages whose title-block-prior regions
   have no text while body tiles have observations. If dev holds no raster pages, say so in one sentence; that is itself
   the answer (the fix could then be validated on fixtures only).
6. **Recommendation** (do not implement): (a) the prior narrowing is the cause for N of 11 records (name them) and the
   alternative is X; or (b) the cause is the OCR/inspection step (name it); or (c) mixed. If the counterfactual recovers
   identity, state the cost delta, because the 3F narrowing was made to save inference time. A recommended fix must name
   its files, its `INDEX_RULE_VERSION` consequence, and must not be "move the prior to 0.62".

## Gates

New tests pass under `.venv-ocr` and under the system Python; neighbours: the EV-13A probe tests,
`tests/test_generalization_3_identity.py`, `tests/test_real_drawing_verkis_regression.py`. `git status` shows only the
allowed files plus the queue cell, CHANGELOG and TESTING (worktrees live outside the repository tree and are removed).
Run the attribution tool twice; the JSON must be byte-identical or the variance reported.

## Report and Done when

The ten headings of the manual. State plainly: read-only, no production/test/version change, counterfactuals only in a
disposable copy, synthetic fixtures (plus dev counts if available), not independently reviewed. Set EV-13B to
AWAITING_REVIEW. No commit, push or tag. Do not start any other entry.
