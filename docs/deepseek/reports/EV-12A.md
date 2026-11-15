# EV-12A — Baseline test failure classification

## 1. Phase and goal

Classify, with a command and an output excerpt, each of the 18 known baseline Python test
failures (system Python vs `.venv-ocr`) and record the classification in
`docs/BASELINE_TEST_FAILURES.md`, without changing any test, production file, version or
snapshot.

## 2. Files changed

- `docs/BASELINE_TEST_FAILURES.md` — new; the classification, mechanism, table, reproduction
  commands and the gate rule.
- `docs/deepseek/reports/EV-12A.md` — this report.
- `docs/deepseek/QUEUE.md` — EV-12A status cell only (`READY` -> `IN_PROGRESS` ->
  `AWAITING_REVIEW`).
- `CHANGELOG.md` — one EV-12A paragraph at the top.
- `TESTING.md` — one line under `## 1. Test layers` pointing at the new document.

Deliberately untouched: every test file, every `bim_engine` source file, every version
constant, every snapshot, `AGENTS.md`, `ARCHITECTURE.md`, and all installed data. No test was
edited, skipped, marked, deleted or weakened.

## 3. Behaviour

None: measurement and documentation only. No user-visible or engine behaviour changed; no test
outcome changed.

## 4. Verified

All commands from `bim_review_engine`, PowerShell, 2026-11-15, HEAD
`e1037401708be66a7b9dee8d1f6a423a5c3e74db`, clean tree before measurement.

- `python --version` -> 3.12.10; `.venv-ocr\Scripts\python.exe --version` -> 3.12.10.
- `python -m pytest tests/test_construction_review_29_ocr_timeout.py -q -rf` ->
  **13 failed, 9 passed** in 9.11 s (10 s wall). Second run of all three files reproduced the
  same 13.
- `python -m pytest tests/test_construction_review_27_raster_apparatus.py -q -rf` ->
  **3 failed, 9 passed** in 0.46 s. Reproduced.
- `python -m pytest tests/test_real_drawing_verkis_regression.py -q -rf` ->
  **2 failed, 9 passed** in 0.73 s. Reproduced.
- Combined second run of the three files: **18 failed, 27 passed** in 10.01 s.
- `..\.venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_29_ocr_timeout.py -q`
  -> **22 passed** in 23.29 s.
- `..\.venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_27_raster_apparatus.py -q`
  -> **12 passed** in 0.99 s.
- `..\.venv-ocr\Scripts\python.exe -m pytest tests/test_real_drawing_verkis_regression.py -q`
  -> **2 failed, 9 passed** in 1.36 s.
- Mechanism checks: system interpreter `import cv2` -> `ModuleNotFoundError`; `.venv-ocr`
  -> `cv2` 5.0.0; system `numpy` 2.5.2 lives in the per-user site directory and the
  `.venv-ocr` copy in the venv site-packages (2.5.4). The isolated worker child sets
  `PYTHONNOUSERSITE=1` and launches `sys.base_prefix\python.exe`, so the system interpreter's
  per-user `numpy` is invisible to it and inference returns
  `image_invalid` / `ModuleNotFoundError: No module named 'numpy'`.
- DEV probe (temporary, under `%TEMP%\kilo\ev12a`, not in the repo) on the two Verkís cases:
  authority `ambiguous`, reason names `labelled_field, single_admitted_candidate, field_context`;
  qualification reports those three `false` and `ocr_confidence_ok`, `standalone_value`,
  `label_text_reliable` `true`; the winning hypothesis source is `titleblock_spatial`.
- `python -m pytest tests/test_generalization_3_identity.py -q` -> **20 passed**, so the
  identity-authority contract the two stale tests contradict is itself covered and green.
- `git status --short` -> only the five intended paths; `git diff --stat` reviewed.

Numbers: 18 = 16 environment-bound (13 CR-29 + 3 CR-27) + 2 stale Verkís assertions.

## 5. Not verified / limitations / assumptions

- Only the three named files were run, not the full suite (per the manual and the phase).
- Wall times are two runs; per-test durations were not captured.
- The exact reason each identity check fails was not traced further than the qualification
  record and the `titleblock_spatial` source; whether the policy should admit such an identity
  is a reviewer question, not decided here.
- The classification of the CR-27 failure as `missing_module: cv2` rests on `_lazy_cv()`
  returning no stack and on `cv2` being absent from the system interpreter; it was not
  re-tested by installing `cv2` into the system interpreter (not allowed).
- No real drawing was opened: all three files generate synthetic pages or images in `tmp_path`.
- Not independently reviewed (self-acceptance only).

## 6. Engineering-claim audit

No new user-visible or report statement was added; the phase produces one internal document.
Its factual claims rest on: the two run results per file (counts and test ids above), the
interpreter versions and module availability, the `ocr_worker.py` launch and
`PYTHONNOUSERSITE` path, the `raster_dimensions.py` `_lazy_cv()` guard, the persisted
`ocr_identity_qualification` record, and the named documentation anchors
(`TESTING.md` §1 and §1.0a/§1.0m, `CHANGELOG.md` CR34, `ARCHITECTURE.md` §2a-4b). No claim is
made that the identity policy is correct.

## 7. Documentation updated

- `docs/BASELINE_TEST_FAILURES.md` (new; the full table and gate rule).
- `CHANGELOG.md`, anchor `## EV-12A - BASELINE TEST FAILURE CLASSIFICATION`.
- `TESTING.md`, anchor `## 1. Test layers` (paragraph before the layer table).

## 8. Version/schema changes and pinned tests updated

None. No version constant, schema, rule set, contract, report or assistant version changed;
no test assertion was touched.

## 9. Observations and risks

- The phase premise is partly contradicted: the two Verkís failures are not a real-drawing
  read that fails closed. The tests are synthetic (generated pages and OCR spans), they assert
  that the OCR-only identity is recovered, and the engine now deterministically refuses it as
  `ambiguous` under the OCR identity-authority policy. That refusal is documented as intended
  in `CHANGELOG.md` (CR34) and `TESTING.md` (§1, CR34 row), while `TESTING.md` §1.0a/§1.0m and
  the test docstrings still describe the old recovery behaviour, so the documentation is
  internally inconsistent. Whether to update or retire the tests is left to the reviewer.
- `TESTING.md` §1, CONSTRUCTION REVIEW-27 row gives the system interpreter for a test file that
  cannot pass without OpenCV. The truthful interpreter is `.venv-ocr`. Recorded, not edited
  (EV-12A permits one `TESTING.md` line only).
- The 18 counts themselves are stable across all runs, so the release gate can keep the current
  "18 failed in exactly the three named files" wording; the new document now explains why.
- Risk: a future cleanup that installs `numpy` into the system interpreter's global site could
  make CR-29 green under the system interpreter and silently change the baseline count; the
  gate text should keep using `.venv-ocr` for that file.

## 10. Confirmation

No production data, installed application, `%LOCALAPPDATA%` state, held-out family, sealed
family, network or provider call, OCR model run on real drawings, installer, build, commit,
push or tag was used. No test was changed, skipped or weakened. No other queue entry was
started.

VERDICT: PASS (classification and documentation only; 16 of 18 environment-bound, 2 documented
stale identity assertions) — self-acceptance only, not independent review.
