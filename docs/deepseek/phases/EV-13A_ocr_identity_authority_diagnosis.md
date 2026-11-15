# EV-13A — Why does the OCR identity authority policy refuse labelled title blocks? (read-only diagnosis; NO change to policy, tests or production)

**Why (reviewer + advisor, 2026-11-15).** Under the documented OCR interpreter (`.venv-ocr`) 12 tests in
`tests/test_ocr_stage3_real.py` fail, and the Verkís merged-label fixture is a strict expected failure
(`tests/test_real_drawing_verkis_regression.py::test_merged_ocr_verkis_label_recovers_project_metadata`). In
every case the engine returns no drawing identifier and `identifier_authority = ambiguous` with the reason
`failed checks: labelled_field, single_admitted_candidate, field_context`, although the fixture prints a drawing
number next to a recognised label (`Drawing No.`-style, or `TEIKNING` in the `verkis_is` profile). The policy
(`_qualify_ocr_identity` in `bim_engine/drawing_identity.py`, `IDENTITY_AUTHORITY_CONTRACT_VERSION`) is
documented as intended to fail closed, but a scanned drawing with a clearly printed, labelled number getting NO
identity is a product-visible loss (no reference resolution, no duplicate/convention checks for scans). Nobody
has measured whether the refusal is correct (the label is genuinely not bound to the value) or a binding
defect (the label is read, the value is read, the binding step loses them). This phase measures that. **Do not
change the policy, any test, any production file or any version.** Changing an authority tier is an owner
decision.

## Data rules

* Allowed: the synthetic fixtures the named tests themselves build (code-generated rasters and spans), and
  nothing else. Real drawings are NOT needed and must not be opened. Forbidden: `%LOCALAPPDATA%\Teikningayfirferd`,
  `C:\Users\goe\Build\drawing-corpus\` entirely, held-out and sealed families, network, providers.
* These fixtures contain invented identifiers already committed in the repository; still, print only counts,
  booleans, check names and structural classes in your report. Per-fixture detail goes to a TSV under
  `%TEMP%\kilo\EV-13A\` that the report summarises.
* Use `.venv-ocr\Scripts\python.exe` for every run. Stage 3 tests take about 35 s each on a real OCR engine:
  run the file in the background with a 900 s cap, never the full suite.

## Allowed new files only

* `bim_review_engine/tools/ocr_identity_probe.py` (DEV tool; imports `bim_engine` read-only; writes only its TSV/JSON),
* `bim_review_engine/tests/test_ocr_identity_probe.py` (synthetic only; plus an import-isolation test: no
  `bim_engine` module imports the tool),
* `snapshots/ev11/results_13a.json` (aggregate counts only),
* `docs/deepseek/reports/EV-13A.md`.

Anchored edits only to the queue status cell, one CHANGELOG line and one TESTING line.

## Required work

1. **Enumerate the cases.** The 12 failing Stage 3 tests (list them with `-rf` under `.venv-ocr`) plus the one
   Verkís expected-failure fixture. For each, obtain what the engine persisted or computed WITHOUT changing the
   test: the identity result, `identifier_authority`, the qualification record (the checks and booleans), the
   OCR observations near the label (counts, confidences, bounding-box relations, no text), and the winning and
   losing identifier hypotheses. If you cannot obtain the qualification record without editing production code,
   STOP and report which symbol is missing (a probe may call public functions and read returned objects; it may
   not monkeypatch production code to change behaviour, only to observe).
2. **For each case state, per check, WHY it is false**, using structural classes from this closed list:
   `label_not_detected` (no recognised label among the observations), `label_detected_not_adjacent` (label and
   value found but the binding geometry rejected them: give the measured relation, e.g. the value's offset
   expressed as a multiple of the label height), `value_split_across_observations`, `multiple_admitted_candidates`
   (count them), `field_context_missing` (what the context check requires and what the page provides),
   `confidence_below_bar`, `other` (explain).
3. **Classify each case** as (A) the refusal is correct by the documented policy (the printed label/value pair
   genuinely does not satisfy the stated conditions: say which condition and why a human would agree), or
   (B) a binding defect (a human sees a clean label/value pair; one named step loses it), or (C) cannot tell.
4. **Count the effect on the population you may touch**: none beyond these fixtures. Do not extrapolate to real
   drawings; say what a real-drawing measurement would need (a labelled truth sample) and stop there.
5. **Recommendation** to the reviewer, one of: (i) policy is right, tests should assert refusal (name the cases);
   (ii) a named binding step has a defect shared by N of 13 cases (name the function and the condition), with the
   files a fix phase would touch and the identity-version consequences (`INDEX_RULE_VERSION`, re-queue); (iii)
   mixed. Do not implement the recommendation.

## Gates

New tests pass under `.venv-ocr` and under the system Python (`python -m pytest tests/test_ocr_identity_probe.py -q`);
neighbours: `tests/test_generalization_3_identity.py`, `tests/test_real_drawing_verkis_regression.py`,
`tests/test_ev9f_identity_guard.py`. `git status` shows only the allowed files plus the queue cell, CHANGELOG
and TESTING. Run the probe twice; the JSON must be byte-identical (OCR is deterministic on a fixed fixture; if
it is not, say so and report the variance).

## Report and Done when

The ten headings of the manual. State plainly: read-only, no policy or test change, synthetic fixtures only,
not independently reviewed. Set EV-13A to AWAITING_REVIEW. No commit, push or tag. Do not start any other entry.
