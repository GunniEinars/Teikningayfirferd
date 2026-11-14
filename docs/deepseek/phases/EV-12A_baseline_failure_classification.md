# EV-12A — Classify and document the 18 baseline test failures (NO test or production change)

**Why (reviewer + advisor, 2026-11-14).** Every release-gate run of the isolated Python suite ends with the
same 18 failures in exactly three files, and the product docs only say "known historical baselines". A gate
whose red is unexplained cannot be trusted or cleaned. The reviewer's current belief (NOT evidence; you must
test it): 13 failures in `tests/test_construction_review_29_ocr_timeout.py` and 3 in
`tests/test_construction_review_27_raster_apparatus.py` are environment-bound (they need the OCR/raster stack of
`.venv-ocr`, which the system Python lacks) and 2 in `tests/test_real_drawing_verkis_regression.py` are
deliberate fail-closed identity refusals on a real drawing. This phase establishes, per failing test, which it
is, with a command and an output excerpt, and records it.

**You must NOT edit, skip, mark, delete or "fix" any test, any production file, any version or any snapshot.**
A coder who makes red turn green by weakening a test breaks the release gate. If you believe a test is wrong,
say so under Observations and stop; the reviewer decides.

## Data rules

* Real drawings: the Verkís regression and the OCR tests may read real PDFs from the paths the tests
  themselves name. Those are read-only inputs: do not copy, print or quote their text, titles, drawing numbers
  or file names. Test output you paste into the report must be stripped of any such content: counts, test ids,
  exception class names and generic reason codes only. If a failure message contains drawing text, replace it
  with `<redacted>` and say so.
* Forbidden: `%LOCALAPPDATA%\Teikningayfirferd`, anything under `C:\Users\goe\Build\drawing-corpus\`, the
  held-out family, sealed families, network, providers.
* Per-test OCR runs are long (runner default 900 s per file). Run each file in its own fresh process, in the
  background if needed, with a per-file wall-clock limit of 900 s, and record the duration. Do not run the full suite.

## Required work

1. **Reproduce under the system Python.** From `bim_review_engine`, run each of the three files separately
   (`python -m pytest tests/<file> -q -rf`). Record, per failing test id: pass/fail, exception class, one generic
   reason class from this closed list: `missing_module` (name the module), `ocr_worker_unavailable`,
   `timeout_bound`, `identity_refusal_by_design`, `assertion_on_value` (name the compared quantity, not a
   drawing value), `other` (explain). The expected total is 18; if it differs, report the real number first.
2. **Re-run under the OCR environment.** `.venv-ocr\Scripts\python -m pytest tests/<same files> -q -rf`
   (this interpreter is the documented one for OCR proofs in `AGENTS.md` / `TESTING.md`). Record per test id
   whether it passes there. If `.venv-ocr` is missing a needed package, report which; do not install anything.
3. **Read, do not change.** For every test that still fails under `.venv-ocr`, read the test and the code path it
   exercises just enough to state WHY it fails and whether the refusal is documented (Grep `AGENTS.md`,
   `docs/history/AGENTS_SLICE_HISTORY.md` and `TESTING.md` for the test name or file name). Specifically for the
   two Verkís tests: state whether the documented intent is that the engine refuses to read that identity.
4. **Write one document**, `docs/BASELINE_TEST_FAILURES.md`, containing: how the 18 were obtained (commands,
   date, HEAD sha, interpreter versions), a table (file, test id, reason class, passes under `.venv-ocr`
   yes/no, documented intent yes/no with the doc anchor), the exact command to reproduce each group, and a
   rule: "a new failure outside this table fails the gate; a row may leave the table only when the test passes
   under the documented interpreter". Counts and ids only; no drawing content.

## Conditions

* Every one of the 18 failing tests appears in the table exactly once with a reason class and evidence; none
  is classed `other` without an explanation.
* `git status` shows ONLY: `docs/BASELINE_TEST_FAILURES.md`, `docs/deepseek/reports/EV-12A.md`, the queue
  status cell, one CHANGELOG line and one TESTING line (anchored edits). No test file, no source file.
* If a test passes under the system Python (a flaky or order-dependent failure), report it as such with the number of
  repetitions you ran (run that single test three times); do not hide it.

## Report and Done when

The ten headings of the manual. State plainly: classification and documentation only, no test or production
change, not independently reviewed. Set the EV-12A queue status to AWAITING_REVIEW. No commit, push or tag.
Do not start any other entry.
