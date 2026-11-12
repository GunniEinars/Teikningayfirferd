# CONSTRUCTION REVIEW-29-R3 — OCR CONTAINMENT CORRECTION

**Date:** 2026-11-11
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**HEAD at correction:** `dab60c9` (branch
`review/stage3-source-freeze-2026-10-23`), dirty working tree
**Status:** source-implemented, uncommitted, unreleased, not pushed and **not
independently reviewed**.

**Source checkpoint:**
`C:\Users\goe\Build\_archive\teikningayfirferd\cr29r3-source-final-20261111T1100Z`
(SHA-256 manifest verified: 0 missing, 0 hash mismatch; exclusions are listed in
`snapshots/construction_review_29_r3/data/source-checkpoint.json`).

## 1. Why CR29 was rejected

The independent CR29-R2 adversarial review reproduced a containment split on the
real Windows development interpreter path:

- the venv/Store `python.exe` launcher was assigned to the owned Job
  (`IsProcessInJob = true`);
- the **real interpreter** it spawned was not (`IsProcessInJob = false`).

The CR29 `job_object=true` fact therefore described launcher containment only.
On a timeout the parent terminated the launcher; the interpreter exited only
because its Python parent/launcher watch could run. A native OCR call that holds
the interpreter so no Python watcher can execute would survive the claimed hard
timeout. That is not a hard termination guarantee.

A local probe confirmed the process split on this host: with
`.venv-ocr\Scripts\python.exe`, `Popen.pid` was the redirector and the process
printing `os.getpid()` was a different PID. A control probe also showed that
assigning a suspended launcher to a Job did **not** put the redirector's later
interpreter child inside that Job.

## 2. Implemented correction

All changes are inside the existing `bim_engine/ocr_worker.py` worker
architecture. No new scheduler, process manager, comparator, provider, OCR model
or schema was added.

### 2.1 Real interpreter is the Popen process

`_worker_interpreter()` launches `sys.base_prefix\python.exe` directly on
Windows source runs. In a venv it sets CPython's own
`__PYVENV_LAUNCHER__` to the venv `python.exe`, so the base interpreter adopts
the venv prefix and site-packages. This removes the redirector process: the
Popen process is the actual interpreter. Frozen builds keep the same executable
and the private `--ocr-inference-worker` re-entry.

### 2.2 Creation-time ownership

`IsolatedOcrEngine._start_worker()` now:

1. creates the owned Job (with `KILL_ON_JOB_CLOSE`);
2. creates the child with `CREATE_SUSPENDED`;
3. assigns that exact process to the Job;
4. verifies `IsProcessInJob` for the launcher/Popen process;
5. resumes the primary thread with `OpenThread`/`ResumeThread`;
6. only then reads the ready handshake.

Because the child cannot run before assignment, it cannot spawn the real
interpreter outside the Job first. The test
`test_worker_is_created_suspended_before_job_assignment` records that the process
has no child before and immediately after assignment.

Job creation, assignment, membership or resume failure is **fail-closed**: the
suspended process is terminated, no inference request is sent, and
`backend_unavailable` is returned with `phase=containment` and
`hard_timeout_available=false`. A false hard-timeout claim is never reported.

### 2.3 Verified identity and termination authority

The ready handshake now reports:

- `pid` (actual interpreter);
- `creation_time_100ns` (`GetProcessTimes` creation FILETIME);
- `image_path` (`QueryFullProcessImageNameW` of the actual process).

The parent verifies the creation-time token and image path before trusting the
PID, then verifies `IsProcessInJob`. Termination authority is the Job handle
(`TerminateJobObject`, with `KILL_ON_JOB_CLOSE` on close). A bare child PID is
never kill authority. If a final handle-based fallback is needed, it is opened
only after the same creation-time identity check, so a recycled PID cannot
terminate an unrelated process.

### 2.4 Truthful runtime facts

Metrics and timeout details report separately:

- `launcher_in_job`
- `interpreter_in_job`
- `interpreter_pid`
- `termination_authority` (`job_object`, `verified_process_handle` or `none`)
- actual interpreter liveness after termination (`last_interpreter_alive`)

`job_object` is true **only** when the actual interpreter was verified inside the
Job. It is never set from launcher-only assignment.

### 2.5 Complete child credential isolation

The child environment is now a strict allowlist, not a scrub. Only OS/Python
runtime values are copied (`SYSTEMROOT`, `SYSTEMDRIVE`, `WINDIR`, `PATH`,
`PATHEXT`, `TEMP`, `TMP`, `TMPDIR`, `COMSPEC`, `NUMBER_OF_PROCESSORS`,
`PROCESSOR_ARCHITECTURE`, `PROCESSOR_IDENTIFIER`, `OS`), plus
`PYTHONUTF8`, `PYTHONIOENCODING`, the engine `PYTHONPATH` and, in a venv,
`__PYVENV_LAUNCHER__`. The worker receives no V2/visual consent, app/data-root
or provider configuration.

This removes the CR29-R2 leak by construction rather than by adding more names
to a denylist. Dynamically configured names such as
`MY_PROVIDER_CREDENTIAL`, `GOOGLE_APPLICATION_CREDENTIALS`,
`MY_PROVIDER_AUTH` and `AWS_ACCESS_KEY_ID` never enter the child because no
parent value is copied. Explicit test/qualification overrides are filtered for
secret-like names and forbidden app prefixes. The running child itself reports
the exact environment, not merely the parent-side dictionary.

### 2.6 64-bit Win32 handle declarations

`OpenProcess`, `CloseHandle`, `WaitForSingleObject`, `CreateJobObjectW`,
`SetInformationJobObject`, `AssignProcessToJobObject`, `TerminateJobObject`,
`IsProcessInJob`, `CreateToolhelp32Snapshot`, `Thread32First/Next`,
`OpenThread`, `ResumeThread`, `TerminateProcess`, `GetProcessTimes` and
`QueryFullProcessImageNameW` now use pointer-sized `ctypes` return/argument
types. The parent-death watch no longer truncates a HANDLE to `c_int`.

## 3. Runtime evidence

Probe: `snapshots/construction_review_29_r3/tools/cr29_process_probe.py`
Output: `snapshots/construction_review_29_r3/data/process-probe.json`
Worker version: `1.1.0`; protocol `1.1.0`.

**Provenance note.** The CR29 probe tool was rerun with R3 code and its output
was written into the CR29 data directory before the R3 snapshot was separated.
The original CR29 output was recovered from the preserved
`snapshots/construction_review_29/data/process-probe.stdout.log`, validated as
JSON, and restored as `process-probe-original.json` and `process-probe.json`
(worker 1.0.0; launcher 15120; interpreter 6752). The R3 regeneration is
`snapshots/construction_review_29/data/process-probe-r3-code-regeneration.json`.
The confirmed R2 launcher/interpreter finding is preserved in
`snapshots/construction_review_29_r2/README.md` and its probes; it is not
reconstructed from memory.

Recorded on the real Windows development interpreter path:

| Fact | Value |
|---|---|
| Popen/launcher PID | equals the interpreter PID |
| `launcher_in_job` | `true` |
| `interpreter_in_job` | `true` |
| independent `IsProcessInJob` (launcher) | `true` |
| independent `IsProcessInJob` (interpreter) | `true` |
| `termination_authority` | `job_object` |
| both PIDs after close | dead |

GIL-independent timeout proof: the test backend blocks inside
`ctypes.PyDLL("kernel32").Sleep`, which holds the Python GIL for the whole call,
so the child's Python watcher threads cannot run. With a 0.8 s timeout the
parent still terminated the interpreter through the Job:
`worker_terminated=true`, `termination_authority=job_object`,
`interpreter_alive_after_timeout=false` (elapsed ~1.2 s). This is a controlled
test-only native stall; a naturally occurring ONNX hang has **not** been
reproduced.

Credential probe (running child):

```
MY_PROVIDER_CREDENTIAL=0
GOOGLE_APPLICATION_CREDENTIALS=0
MY_PROVIDER_AUTH=0
AWS_ACCESS_KEY_ID=0
BIM_V2_LIVE_CONSENT=0
BIM_DATA_DIR=0
LOCALAPPDATA=0
SYSTEMROOT=1
PATH=1
```

No secret value appeared in an error detail, stderr log or scratch artifact.

## 4. Adversarial tests

`tests/test_construction_review_29_ocr_timeout.py` now has **21 tests**. New
CR29-R3 coverage:

1. actual interpreter is in the owned Job (independent `IsProcessInJob` for both
   PIDs; `launcher_in_job` and `interpreter_in_job` are both true);
2. suspended creation: no child exists before or immediately after assignment;
3. assignment failure is fail-closed: `backend_unavailable`, no worker start, no
   engine initialization, launcher dead;
4. GIL-holding native stall is terminated by the Job;
5. `CREATE_BREAKAWAY_FROM_JOB` is refused (no child escapes);
6. two concurrent engines own independent Jobs; killing A does not affect B;
7. dynamic credential and app values are absent from the running child;
8. secret values do not appear in errors/stderr/scratch;
9. Win32 handle prototypes are pointer-sized.

Existing CR29 coverage remains: normal inference, one-shot stall, later-region
success, bounded repeats, parent-death cleanup, startup caps/timeout, stderr
capture, deskew retention, page withholding/rerun/review preservation,
changed-source refusal, native fast path, staging reuse and poisoned-PID safety.

## 5. Verification performed

- CR29 focused file: **21 passed**.
- Related OCR/regression set (`test_construction_review_28_real`,
  `test_ocr_integration`, `test_ocr_remediation`, `test_ocr_engine`,
  `test_ocr_storage`, CR5/CR6 documentary, Offline Core 1 real, package import
  audit, run liveness): **106 passed, 1 skipped**.
- Rust: **179 unit + 3 integration passed, 1 ignored**.
- Frontend typecheck and **146/146** layout checks; analysis, analysis-copy and
  assistant-context contracts passed.
- Packaging guards: `release_publish`, `qualification`, `toolchain` passed.
  `workspace_paths` retains the documented environment-only mojibake third-
  sibling assertion failure; the guard still refuses that sibling and it was not
  deleted.
- **Actual source Tauri/WebView2 app (isolated roots, CDP 9343): PASS** on a
  **freshly rebuilt CR29-R3 run**, not the pre-existing CR29 fixture. The
  production pipeline (R3 worker) indexed 4/4 pages; the controlled timeout page
  used the test-only stall at the exact `recognize` boundary. Results showed
  truthful partial coverage and the exact limitation: “OCR inference exceeded
  the hard wall-clock budget (1.0 s); the actual interpreter was terminated
  (job_object, exit code 1)”. The R-J1 advisory inquiry was accepted and the
  acceptance persisted across reload; the deterministic assistant agreed; the
  control project still loaded; console/page/request errors were **0**.
  Evidence: `snapshots/construction_review_29_r3/native-acceptance.json` and
  `data/gui-fixture.json`. The native folder-picker registration dialog and
  native Save As were **not automated**; this acceptance distinguishes the
  freshly rebuilt run from merely loading a previously persisted fixture.
- Full isolated Python suite on the CR29-R3 tree:
  **288 files / 3,490 passed / 37 skipped / 14 failed / 0 errors / 0 crashes /
  0 timeouts** (`snapshots/construction_review_29_r3/suite-isolated.json`,
  runner 1.0.2). The 3,490 is the CR29 3,482 baseline plus the 8 new CR29-R3
  tests; the same two known files account for all 14 failures
  (`test_ocr_stage3_real.py`: 12; `test_real_drawing_verkis_regression.py`: 2).
  No containment or environment test failed.
- The 14 known Stage 3/Verkís OCR identity/reference failures remain genuine
  limitations; they are not fixed by containment and are not counted as
  containment regressions.

## 6. Evidence-summary reconciliation

`snapshots/construction_review_29/suite-summary-corrected.json` previously
described runner **1.0.1** and was stale. It is preserved as
`suite-summary-runner-1.0.1-legacy.json`, and the corrected summary is now
generated from the authoritative runner **1.0.2** `suite-isolated.json`:

- 288 test files, 3,482 passed, 37 skipped, 14 failed, 0 errors, 0 crashes,
  0 timeouts.
- The extra 27 skips were previously uncounted by the 1.0.1 parser, not newly
  disabled.
- One removed failure was a real package-import correction.
- One removed failure was a corrected stale test expectation.
- The 14 remaining failures are the known OCR identity/reference cases (12 Stage
  3 and 2 Verkís), not 14 functional defects fixed by this slice.

## 7. Limitations and remaining work

- Frozen/installed execution of the corrected worker is **NOT VERIFIED**. The
  frozen path re-enters the same executable and uses the same suspended Job
  assignment; it was not executed here because no build/install was authorized.
- A naturally occurring ONNX hang was not reproduced. The GIL-holding native
  stall is a controlled, test-only uncooperative execution case.
- The 14 OCR identity/reference failures remain a separate Engineering BETA
  work item. Containment does not resolve them.
- Installed/frozen GUI, native Save As, clean install/upgrade and the native
  folder-picker registration dialog were not exercised. The source
  Tauri/WebView2 app was exercised on a freshly rebuilt R3 run, not through the
  wizard and not on the frozen engine.
- CR29-R3 is not self-certified. A new targeted independent adversarial review
  is required.

## 8. Verdict

**Containment implementation gates passed for the corrected OCR runtime scope;
independent adversarial review is required.** This is not independent
acceptance, not Engineering BETA readiness and not a release decision. Do not
begin CR30, build an installer, distribute, push, tag or alter MAIN/PILOT/USB.
