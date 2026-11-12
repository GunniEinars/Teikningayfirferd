# CONSTRUCTION REVIEW-34 — Frozen engine and OCR

Date: 2026-11-11

> **CR34-R1 successor (2026-11-11).** The "not proven in the frozen runtime"
> limitation below is superseded: CR34-R1 independently identified the frozen
> parent's owned Job and verified worker membership and termination on timeout,
> Job handle close and parent death. See
> `CONSTRUCTION_REVIEW_34_R1_FROZEN_CANDIDATE_CLOSEOUT.md`.

## Frozen engine

Built with the isolated OCR environment (Python 3.12.10, PyInstaller 6.22.3,
hooks-contrib 2026.9) using `-QualificationOcr`:

- Engine directory: `desktop/src-tauri/engine`
- Files: **129**
- `bim_bridge.exe`:
  `FDCC3E8CC3DCA0C20A5F9F1780876B584C0410384C1CBBF65048CC16381BA270`
- `doctor`: `frozen=true`, engine importable, PyMuPDF 1.27.2.3, Shapely
  2.2.0/GEOS 3.14.1.
- `ocr-status`: `qualification_authorized=true`, `models_verified=true`,
  `manifest_id=ppocrv6-small-onnx-rapidocr-3.10.0`,
  `composite_model_sha256=8300A3F6…`, runtime ONNX Runtime 1.31.0 /
  `CPUExecutionProvider`, marker path
  `_internal/bim_engine/ocr_models/QUALIFICATION_AUTHORIZED`, marker SHA-256
  `7B3D748318001EF4…`.
- Grounded assistant capability probe: 17 intents, version 1.3.18, context
  1.0.0.

The approved model bytes are unchanged from the source manifest:

| Key | Bytes | SHA-256 |
|---|---|---|
| cls | 585,532 | `E47ACEDF…D6215C` |
| det | 9,929,594 | `090F04AB…1FF94F` |
| rec | 21,234,383 | `6F327246…B3C14884` |

## Frozen OCR acceptance suites

Run against the staged executable with `BIM_FROZEN_ENGINE` set to
`desktop/src-tauri/engine/bim_bridge.exe`, using `.venv-ocr`:

- `tests/test_installer_phase1_frozen_ocr.py`: **7 passed, 1 skipped** (41 s)
- `tests/test_installer_phase1s_frozen_authority.py`: **13 passed, 1 skipped**
  (75 s)

The two skips are the native-only engine probes, which correctly skip against a
qualified OCR engine. The passing tests cover real local OCR and provenance,
missing/tampered marker, missing/corrupt model refusal, repeated status,
approved-alternate/relative/traversal/junction model-directory refusal,
cross-view/cross-revision preservation after an OCR refusal, and offline V2
without a provider fallback.

## Real local OCR through the packaged worker

A synthetic A3 raster fixture was built with the existing test fixture and
scanned/indexed with the frozen executable:

- `scan` → 1 PDF + 1 unsupported PNG accounted separately.
- `extract` → completed.
- `index --offline-ocr` → completed; the page required OCR:
  **6 regions, 2 completed, 4 `content_no_text`**, page
  `partially_analyzed`, identity `insufficient`. The OCR result is truthful:
  the detector ran and returned text for some regions, and the unread regions
  are recorded as a coverage limitation, not as a clean page.
- A six-file duplicate-content run correctly deduplicated to one unique page and
  produced 14 OCR regions (1 completed, 12 `content_no_text`, 1 confidently
  blank), again with no crash.
- No provider was configured and no cloud inference was used. The frozen OCR
  suites run with clean environments and synthetic credentials only.

## Windows Job containment observation

The frozen engine spawned a child `bim_bridge.exe` for OCR. A read-only
`IsProcessInJob` probe (`snapshots/construction_review_34/tools/process_job_probe.py`)
reported, for both observed child PIDs:

- image path = the staged `bim_bridge.exe`
- `in_any_job = true`
- the child had already exited by the time it was queried (`alive=false`)

An attempt to kill only the frozen parent while the worker was live did not
catch a live worker: the worker had already exited. No orphan remained and no
partial result was produced.

Therefore:

- **Proven:** the frozen engine creates a real `bim_bridge.exe` OCR child; the
  child is in a Windows Job; the child is not left running.
- **Not proven in the frozen runtime:** that the observed Job is the engine-owned
  Job (the probe can only ask “in any job”), or that a controlled uncooperative
  inference is hard-terminated by `TerminateJobObject` on timeout.
- **Supporting evidence:** the CR29 source containment suite passes **22/22**
  (Job membership, GIL-holding stall, timeout termination, startup caps,
  environment isolation, poisoned-PID protection). The frozen acceptance suites
  above exercise frozen startup/refusal and real OCR.

This is recorded as **PARTIAL** in the acceptance matrix, not as a pass.

## Stage 3 real-OCR runtime diagnosis

Command: `.venv-ocr\Scripts\python -m pytest tests\test_ocr_stage3_real.py -v
-o faulthandler_timeout=150`, bounded to 300 s.

Observed:

- 23 tests collected.
- In 300 s: `test_real_raster_a3_titleblock_is_read` **FAILED** (identity
  `None`), mixed scanned **PASSED**, mixed scanned reference **PASSED**, blank
  raster **PASSED**, A1 large raster **FAILED**; the A0 large raster case was
  still running when the 150 s faulthandler fired.
- The faulthandler stack shows the parent in
  `ocr_worker._WorkerHandle.read_response` → `queue.get`, inside the bounded
  `read_response(timeout_s)` path, after `_send_request`. This is a real
  inference attempt waiting for its deadline, not an unbounded lock.
- The per-file suite cap (600 s) is a test-runner limit. The production per-page
  OCR budget (300 s) and per-inference timeout (default 90 s) remain the
  authority; a timed-out region is withheld and the page is partial.

Classification: **test-runtime/coverage limitation**, not an unbounded
production hang. A naturally occurring native ONNX stall was not reproduced. The
long-lived native CPython access-violation risk recorded by earlier phases is
unchanged and remains a release-hardening limitation.

## Known OCR identity refusals

- `tests/test_real_drawing_verkis_regression.py`: **9 passed, 2 failed**
  (`test_merged_ocr_verkis_label_recovers_project_metadata`,
  `test_rotated_ocr_verkis_rows_use_mirrored_reading_frame`).
- Both fail with the current authority reason: the OCR title-block identity did
  not meet `labelled_field`, `single_admitted_candidate`, `field_context`.
- The A3 raster real-OCR case fails the same way (identity `None`).
- These are deterministic, fail-closed identity-authority refusals. The
  production policy was not weakened to admit them, and the synthetic fixtures
  were not rewritten merely to make the suite green.
- Earlier phase evidence from 2026-10-27 recorded these tests passing before the
  stricter OCR identity-authority policy; the change is deliberate, not a CR34
  regression.

## Limitations

- Frozen owned-Job timeout/termination under a controlled stall is not directly
  proven in this frozen executable.
- OCR recognized no text in several regions of the synthetic raster fixtures;
  the page is correctly reported partial. This is not evidence that real scanned
  drawings will be read.
- No provider, cloud, VLM or OCR-model download occurred. The WebView2 runtime
  download performed by the Tauri bundler is build-time packaging input, not
  drawing data.
