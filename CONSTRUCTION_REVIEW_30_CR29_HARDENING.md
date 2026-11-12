# CONSTRUCTION REVIEW-30 — CR29 containment hardening closure

**Status:** implemented in source, uncommitted, unreleased, not independently reviewed.
**Date:** 2026-11-11.
**Scope:** the small CR29-R4 follow-ups (F1–F5) only. No new OCR engine, provider,
scheduler, schema or comparison path.

The CR29 source-runtime OCR containment is **conditionally accepted**: the
source path now fails closed on the remaining interpreter-fallback condition and
the termination/resume hardening is implemented and tested. Frozen-runtime
acceptance, installed-GUI acceptance and a genuine ONNX hang remain
**outstanding** (see `CONSTRUCTION_REVIEW_29_R3_CONTAINMENT_CORRECTION.md` and
the limitations below).

## F1 — silent interpreter fallback removed

`bim_engine/ocr_worker.py::_worker_interpreter()` previously returned the
current `sys.executable` when the direct base interpreter
(`sys.base_prefix\python.exe`) was missing. Under a venv/Store install that is a
redirector which starts a *second* process; assigning only the redirector to the
owned Job would leave the real interpreter uncontained.

The source path now raises `_WorkerUnavailable` before any Job, process or
request is created. `bim_engine/ocr_worker.py::IsolatedOcrEngine._start_worker()`
records the exact disabled reason and the caller reports
`OcrErrorCode.BACKEND_UNAVAILABLE`; the page is truthfully limited and the
native analysis remains valid. The explicit frozen-executable path
(`sys.frozen`) and the non-Windows path are preserved.

Regression: `tests/test_construction_review_29_ocr_timeout.py::test_missing_direct_base_interpreter_fails_closed_without_worker`
proves `worker_starts == 0`, `job_object is False`, no worker exists, and the
error names the direct base interpreter/redirector refusal.

## F2 — `ResumeThread` sentinel and primary-thread handling

`_resume_process()` now:

- identifies the intended primary thread as the earliest-created thread owned by
  the new process (lowest thread id as a deterministic tie-break), instead of
  resuming every enumerated thread;
- resumes exactly that thread;
- treats `0xFFFFFFFF` as the documented `ResumeThread` failure sentinel and
  returns failure, instead of treating it as a positive suspend count.

The `GetThreadTimes`/`OpenThread` prototypes use pointer-sized `ctypes`
types.

## F3 — one retained handle for identity verification and termination

`_terminate_process_verified()` opens the process once with
`PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE`, verifies
the creation-time FILETIME (and, when available, the image path) through that
same handle, and terminates through that same handle. The previous
check-then-use window (one handle for verification, a second PID-based
`OpenProcess` for termination) is removed. Helpers
`_process_creation_time_from_handle` and `_process_image_path_from_handle` are
shared by the PID-based read-only helpers.

## F4 — poisoned-PID test now exercises the real guard

The test previously poisoned only `worker.child_pid`, a mirror that the actual
termination path does not use once `interpreter_pid` is populated. It now
poisons `interpreter_pid` (the real termination authority) while retaining the
real interpreter's creation token, so `_terminate_process_verified` opens the
unrelated sentinel, sees a mismatched creation identity, refuses to terminate
it, and the test asserts the sentinel survives while the real interpreter dies.
The test asserts the reported termination authority is not `job_object` in the
poisoned scenario.

## F5 — recovery manifest completeness

The CR29-R3 recovery manifest omitted every file literally named
`manifest.json` because the original generator excluded that name recursively to
avoid hashing its own output. The CR29-R3 checkpoint contained four real nested
evidence manifests:

- `bim_review_engine/bim_engine/ocr_models/manifest.json`
- `snapshots/core_ai_2/synthetic/manifest.json`
- `snapshots/wp9/manifest.json`
- `snapshots/wp9r/manifest.json`

`snapshots/construction_review_30/tools/checkpoint_manifest.py` is a reusable,
deterministic verifier that excludes only its explicit output file. It produced
`cr29r3-source-final-20261111T1100Z/manifest-reconciled.json` with **2,721
files** (the original 2,716 + the four evidence manifests + the original root
manifest itself), **0 mismatches** against the original entries, and no rewrite
of the original manifest or any source file. The reconciliation record is
`snapshots/construction_review_30/data/recovery-manifest-reconciliation.json`.

## F8 — suspended-child crash window

F8 (the small window between `CREATE_SUSPENDED` and Job assignment) is retained
as a documented release-hardening item. No new process framework was added. A
crash in that window is still a residual risk; it is not silently claimed as
closed.

## Verification

- `tests/test_construction_review_29_ocr_timeout.py`: **22 passed** (F1 test
  added; F4 corrected).
- Focused F1/F2/F3/F4/containment selection: all passed.
- No frozen/installed runtime was executed by this slice.

## Remaining CR29 limitations

- Frozen-runtime acceptance and installed-GUI acceptance are **not verified**.
- A naturally occurring ONNX inference hang was **not reproduced**; the
  controlled stall is injected at the exact backend boundary.
- The F8 suspended-child window remains open.
- The 14 real OCR title-block/reference identity failures remain a separate
  product limitation and are not fixed by CR29/CR30.
