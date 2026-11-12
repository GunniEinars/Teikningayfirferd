# CONSTRUCTION REVIEW-27 — OCR runtime reliability audit

Date: 2026-11-10
Status: audit record; no OCR engine, model or scheduler change was made by CR27.

## Reproduction method

- Same interpreter and environment (`C:\Users\goe\Build\Formatting\Yfirferð
  teikninga númera sniða\.venv-ocr\Scripts\python.exe`, Python 3.12).
- Current final source vs the immutable CR25 checkpoint
  `cr25-source-postchange-final-20261110T142153Z`.
- Same test inputs, model directory, environment and timeout.

## Result 1 — `test_ocr_stage3_real.py::test_real_raster_a3_titleblock_is_read`

- Current source: **FAIL**, identity `None`.
- CR25 checkpoint: **FAIL**, identity `None` (identical assertion).
- Classification: real-OCR title-block identity baseline, not caused by CR27 or
  CR26. The OCR text/identity path is unchanged by CR27.

## Result 2 — `test_ocr_engine.py`

- CR26 reported 24 passed followed by a runner timeout/crash at 1,515 s.
- CR27 isolated run: **24 passed in 9.48 s**, clean process exit.
- Classification: not reproduced in isolation. The historical event remains a
  long-lived CPython / native OCR process risk; it is **not** proven fixed.
  CR27 did not change the OCR engine, model, ONNX runtime or process model.

## Result 3 — OCR unit batches

- `test_ocr_fusion.py`, `test_ocr_qualification.py`, `test_ocr_remediation.py`:
  **40 passed, 1 skipped**.
- `test_ocr_integration.py`, `test_ocr_policy.py`, `test_ocr_storage.py`:
  passed in the focused batch (129 passed across 11 files).
- `test_ocr_stage3_real.py` remains a known real-OCR identity baseline (12
  failed in both CR26 and the CR27 final run; the representative failure
  reproduced on CR25).
- Two CR27 isolated-suite runs are recorded. The earlier run, made while the
  tree was still being edited, hit the runner's 900 s per-file cap and was
  recorded as `CRASH` with 0 results. The final frozen-tree run completed the
  same file in **771.4 s with 12 failed / 11 passed**, matching the documented
  baseline. The timeout is load/state dependent; it is reported explicitly and
  never counted as a pass. It does not indicate a CR27 code regression.

## Safety question: can one raster page silently invalidate a review?

Existing mechanisms (PROVEN FROM SOURCE):

- `ocr_page_time_budget_s` (default 300 s) stops planning further regions after
  the page budget; completed regions and their evidence are persisted.
- Cancellation/stop is checked between regions; a cancelled page records its
  partial evidence rather than a clean completion.
- `ocr_max_image_pixels`, `ocr_page_pixel_budget` and bounded regions cap
  aggregate pixels and memory.
- A changed source during OCR discards the new OCR evidence and records a
  failure rather than attributing text to the original hash.
- The extraction worker lease / `run-recover` reconciliation (WP8-R) turns a
  killed worker into `stopped`/`interrupted`/`partial` without stealing a live
  worker.
- CR27's raster pass is caught inside `integrate_page_ocr`: any failure is
  recorded in the bounded summary and never discards OCR evidence, aborts
  indexing or changes an annotation.

Remaining limitation (documented, not fixed):

- The wall-clock budget is checked between regions. A single pathological ONNX
  inference inside one region is bounded by pixels but not by a hard per-region
  wall-clock timeout. A hard timeout would require process isolation, which is
  outside CR27's authorized scope. A native access violation in a long-lived
  CPython process (`0xc0000005`) is likewise contained, not root-caused.
- Impact on Engineering BETA: a malformed page can still consume up to the page
  budget and, in the worst case, terminate the bridge process; the desktop job
  reports failure and the durable run remains resumable at the last completed
  region. This is an explicit residual release limitation.

## Conclusion

- The CR25/current OCR identity failure is an environmental/real-OCR baseline,
  reproduced identically before CR27.
- CR27 introduces no new OCR failure mode; its own optional pass is fail-open
  for OCR evidence and fail-closed for raster admission.
- The historical native-process crash/timeout remains unproven and is recorded
  as a reliability limitation, not claimed as fixed.
