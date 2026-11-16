# EV-15B-8G — Services status honesty and local-VLM child hygiene (small fixes found by EV-15B-8A: F5, F4, deadlock)

**Why.** EV-15B-8A (accepted as a source of findings) proved three small defects with strict-xfail probes in
`bim_review_engine/tests/test_ev15b8a_review_probes.py`. You fix exactly these three, remove the matching xfail markers in the
same change and add no other behaviour.

## Rules

* Read first: `docs/deepseek/reports/EV-15B-8A.md` sections 4 and 9 (F4, F5, item 6), `bim_engine/services_status.py`,
  `bim_engine/local_vlm.py`, `tests/test_ev15b7_services_status.py`.
* Allowed edits: `bim_engine/services_status.py`, `bim_engine/local_vlm.py`, `tests/test_ev15b8a_review_probes.py` (only to remove the
  three xfail markers/adjust nothing else), `tests/test_ev15b7_services_status.py` (additions only), new
  `tests/test_ev15b8g_hygiene.py`, `docs/deepseek/reports/EV-15B-8G.md`, queue status cell. No other source, no version change, no snapshot
  or constants edit (the frozen-artifact test pins file hashes: run `tests/test_phase5i_frozen_artifacts.py` and report; if it fails because
  of a file you edited, STOP and report which file, do not edit the snapshot).
* `.venv-ocr\Scripts\python.exe`; no network, no real model, no key.

## Items

1. **F5.** `raster_stack` must probe OpenCV too (record `opencv` version or null); `raster_dimension_apparatus` is available only when
   NumPy, OpenCV and OCR are all importable/available. With `cv2` unimportable (monkeypatch), both report `available=False` with a detail
   that names OpenCV, `all_core_available` reflects the raster stack as the existing code treats a core service (read it; do not change
   which services are core), and the Settings text path (`settings.services.*` keys) needs no change: if a new detail string would
   need a new translation key, stop and report instead of adding one.
2. **F4.** `LocalLlamaServer.start()` must start the child with an allowlisted environment (system and PATH-like variables the server needs;
   read how `ocr_worker.py` builds its allowlist and reuse the same helper if it is importable without side effects, otherwise copy
   its rule). The child must never receive `DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or any variable named `*_API_KEY`,
   `*_TOKEN`, `*_SECRET`. Test with `Popen` intercepted.
3. **Deadlock.** `start()` holds `self._lock` and calls `self.stop()` which takes the same non-reentrant lock. Make the failure path
   not deadlock (an internal `_stop_locked()` or an RLock; choose the smaller change) and add a test with a child that exits at once
   and one that never becomes ready (use the existing test seams; a short timeout), asserting `start()` returns with an error state
   within a bounded time. First check and state in the report whether a local VLM can be switched on in the shipped configuration
   (read `Config` and the Settings code); the answer changes only the report's severity wording.

## Report

`docs/deepseek/reports/EV-15B-8G.md`: per item what changed, the tests, the probe results (the three xfail probes now pass), the
phase-5I frozen-artifact result, what was not verified. Stop after the report.
