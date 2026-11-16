# EV-15B-8G — Services status honesty and local-VLM child hygiene

## 1. Phase and goal

Fix the three EV-15B-8A defects it names: the services report must require
OpenCV for the raster entries (F5), the local `llama-server` child must get an
allowlisted environment (F4), and `LocalLlamaServer.start()` must not deadlock on
its own failure paths.

## 2. Files changed and files deliberately left untouched

* `bim_review_engine/bim_engine/services_status.py` — `raster_stack` now probes
  NumPy *and* OpenCV (`available` is the conjunction, the `opencv` detail keeps
  the version or `null`, and the reason names OpenCV); `raster_dimension_apparatus`
  is available only when NumPy, OpenCV and OCR are all available, its reason names
  the missing piece, and it carries the same `opencv`/`opencv_reason` detail. The
  service roles (core/as-needed) are unchanged.
* `bim_review_engine/bim_engine/local_vlm.py` — added the child-environment
  allowlist and forbidden-name rule copied from `ocr_worker.py`, used it in
  `LocalLlamaServer.start()`, and split `stop()` so the failure paths call a lock-
  taking-free `_stop_locked()` (no `RLock`, the smaller change).
* `bim_review_engine/tests/test_ev15b8a_review_probes.py` — removed exactly the
  two xfail markers whose defects are fixed (F4, F5). The F1/F2/F3 markers stay:
  those defects are still open and removing them would turn strict XPASS into
  failures. One whitespace-only repair of the F5 probe line (a newline was lost
  by the marker removal) was needed to keep the file parseable.
* `bim_review_engine/tests/test_ev15b7_services_status.py` — additions only: the
  OpenCV probe is recorded with its version, and a missing OpenCV is named in
  both raster entries.
* `bim_review_engine/tests/test_ev15b8g_hygiene.py` — new: allowlist tests
  (`Popen` intercepted; API-key/token/secret names absent, an explicit extra env
  cannot add a secret, unlisted names are not copied) and bounded `start()`
  failure tests (child exits at once; child never becomes ready; `stop()` after a
  failed start is safe), each run in a thread so a deadlock fails instead of
  hanging the suite.
* `docs/deepseek/reports/EV-15B-8G.md` (this file) and the queue status cell.

Deliberately untouched: `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`,
`ARCHITECTURE.md`, constants/versions, snapshots and `dist/` (the phase allows
only the files above). The pre-existing line-ending-only working-tree entry for
`bim_engine/constants.py` (`git diff` is empty) was not touched.

## 3. Behaviour

* With `cv2` unimportable, Settings now shows the raster stack and the raster
  dimension apparatus as unavailable and names OpenCV, and
  `all_core_available` is false (the raster stack is an as-needed core service,
  as the existing code already treated it). With both NumPy and OpenCV present
  the report is unchanged apart from the recorded OpenCV version.
* The local runtime child receives only the OS/runtime allowlist (plus explicit
  non-secret caller overrides), never `*_API_KEY`, `*_KEY`, `*_TOKEN`,
  `*_SECRET` or the other forbidden tokens.
* A local-VLM start failure (child exit or load timeout) returns a
  `LocalVlmUnavailable` within the load timeout instead of hanging the caller.
* No other behaviour changes; the success path of `start()` is unchanged.

## 4. Verified

All commands ran with cwd `bim_review_engine` and the repository's
`.venv-ocr\Scripts\python.exe`:

* `python -m pytest tests\test_ev15b8g_hygiene.py tests\test_ev15b7_services_status.py -q`
  → **13 passed** (6 new hygiene tests + 5 existing plus 2 new additions in the
  services file).
* `python -m pytest tests\test_ev15b8a_review_probes.py -q` →
  **16 passed, 7 xfailed** (was 14 passed, 9 xfailed; F4 and F5 now pass and the
  7 remaining strict xfails are the five F1 shapes plus F2 and F3).
* `python -m pytest tests\test_phase5i_frozen_artifacts.py tests\test_wp4a_local_vlm.py -q`
  → **34 passed**; the Phase 5I frozen-artifact guard passes (neither edited file
  is in the frozen manifests).
* `python -m pytest tests\test_ev15b7_local_without_key.py tests\test_ev15b7_scan_identity.py -q`
  → **12 passed** (neighbouring EV-15B-7 tests, unchanged).
* Read-only source checks: `raster_dimensions._lazy_cv()` returns `(None, None)`
  without either import and both callers return no dimensions, so the F5 premise
  holds; the desktop `settings.ts` prints `service.reason` raw and only uses
  `settings.services.<key>`/`available`/`unavailable`/`role` keys, so no new
  translation key was needed.

## 5. Not verified / limitations / assumptions

* No real `llama-server` was started and no model was read; `Popen`, the health
  probe and `time.sleep` were intercepted. The allowlist is verified as the
  environment argument, not by inspecting a real child's environment.
* The failing-start tests use synthetic `Popen` doubles; the 0.25 s poll and the
  15 s/10 s terminate/kill waits are not exercised in real time.
* No GPU backend was exercised. The copied allowlist has no CUDA/Vulkan
  variables (the shipped manifest declares `backend: cpu`); a GPU runtime may
  need additions that are not measured.
* No native GUI, desktop or Rust gate was run (no desktop/Rust file changed) and
  the Settings screen itself was not rendered.
* **Can a local VLM be switched on in the shipped configuration? No.** `Config`
  defaults `local_vlm_enabled=False`; the bridge enables it only with an explicit
  `--local-vlm` flag; nothing in `desktop/src-tauri/src` passes that flag or
  `local_vlm` at all, and `local_vlm_status` refuses a frozen build outright.
  So in the shipped app there is no Settings control or code path that turns it
  on, and F4's exposure is bounded to a developer/CLI-launched engine that also
  passes the flag and carries a key. That bounds the severity wording, not the
  correctness of the fix.

## 6. Engineering-claim audit

* Settings "raster stack available" now rests on a successful `cv2` import probe
  (recorded with its version) in addition to NumPy; "raster dimension analysis
  available" rests on NumPy + OpenCV + the OCR status probe. The reason strings
  are machine detail (`requires OpenCV (cv2)`, `requires the raster stack (numpy
  is missing)`, `requires local OCR`) and the real import error, printed raw by
  Settings as the existing reasons already are.
* "The local child never receives the API key" rests on `_server_environment`
  copying only allowlisted names and filtering caller overrides by the copied
  `ocr_worker` name rule; the probe asserts the actual `Popen(env=)` argument.
* "A start failure returns instead of deadlocking" rests on `_stop_locked()`
  being called under the already-held lock and on the bounded-thread tests for
  both failure paths.
* No new user-facing engineering claim about drawings; no finding, comparison or
  report text changed.

## 7. Documentation updated

Only this report and the queue status cell, as the phase's allowed-edit list
directs. `CHANGELOG.md`, `TESTING.md`, `AGENTS.md` and `ARCHITECTURE.md` were
deliberately not edited (the reviewer owns them after acceptance; the completed
documentation gate for this behaviour change is the report plus those rows).

## 8. Version/schema changes and pinned tests updated

None. `SERVICES_STATUS_VERSION` stays 1.0.0, `LOCAL_VLM_ADAPTER_VERSION` stays
1.0.0, no schema, rule, index, contract, report or assistant version changed. No
pinned version string or registry hash was edited; the Phase 5I guard passes.

## 9. Observations and risks

* The allowlist rule is **copied** from `ocr_worker.py` rather than shared (that
  module drags in the OCR/Job machinery); the two lists can drift. Extracting one
  shared helper would be a later, reviewer-owned change.
* The F4 probe still monkeypatches `LocalLlamaServer.stop` (its original workaround
  for the deadlock). It is now unnecessary but harmless; it was left alone per the
  phase's "adjust nothing else".
* The phase says "remove the three xfail markers", but only F4 and F5 had probes;
  the deadlock was observed, not pinned. Two markers were removed and the 7
  unrelated open defects stay strict-xfail.
* `_server_environment` drops the whole ambient environment, including any
  vendor runtime configuration; that is deliberate for hygiene, and the shipped
  CPU backend was not observed to need more.
* GPU-backend requirements are unmeasured (see section 5).

## 10. Confirmation

No production data, `%LOCALAPPDATA%` root, installed application, held-out
family or private truth directory was opened. No network, provider call, real
OCR/model, installer or build was used. Nothing was committed, staged, pushed or
tagged. No other queue entry was started.

VERDICT: PASS — self-acceptance only, not independent review.
