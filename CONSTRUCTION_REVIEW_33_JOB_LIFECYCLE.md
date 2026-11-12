# CONSTRUCTION REVIEW-33 — Bridge crash-cleanup Job warning and process lifecycle

Date: 2026-11-11
Status: source correction implemented; not independently reviewed; no installer.

## Reported symptom

The CR32 source application logged:

```
[bim] could not assign bridge child ... to the crash-cleanup job object: Access is denied
```

## Root cause

The precise Win32 failure is **error 5, `ERROR_ACCESS_DENIED`**, and the precise
trigger is assigning a child that has **already exited**:

- `AssignProcessToJobObject` cannot associate a terminated process with a job and
  returns `ERROR_ACCESS_DENIED`.
- The old one-line diagnostic reported every failure as if a live bridge child
  had escaped the crash-cleanup job. A dead child cannot keep running, hold the
  SQLite database open or issue provider requests, so that warning was
  misleading.

Two independent checks establish the mechanism:

1. A Win32 probe spawns `cmd /C exit 0`, waits for it, then calls
   `AssignProcessToJobObject`: `ok=false`, `GetLastError=5`.
2. The new Rust test
   `an_already_exited_child_is_not_reported_as_a_live_containment_failure`
   reproduces the outcome and passes.

It is **not**:

- nested job assignment itself (a controlled nested probe succeeded, including
  under an outer job with UI restrictions);
- the CR29 OCR interpreter Job (the warning names a bridge child);
- a live bridge child escaping (no live assignment failure occurred in the
  CR33 source-app session).

The development host places the source app and its children inside an enclosing
job. The app-owned nested crash-cleanup job still accepted the live bridge
children in this session. The diagnostic now reports the enclosing-job state for
a genuine live failure, so a real development-environment restriction is visible
instead of hidden.

## Correction

`desktop/src-tauri/src/job_object.rs`:

- `assign_child` now takes `&mut Child` and returns a `JobAssignment` outcome.
- On failure it checks `try_wait()` first. An already-exited child is reported
  as exited (`nothing to track`), not as a live containment failure.
- A live failure still prints the Win32 code and the parent/job diagnostic
  (`limit_flags`, breakaway/kill-on-close).
- `desktop/src-tauri/src/bridge.rs` passes a mutable child on both spawn paths.

No bare-PID termination, no blanket breakaway flag, and no warning suppression
was added. CR29's verified interpreter Job containment is unchanged.

## Runtime evidence

| Scenario | Result |
|---|---|
| Normal startup and two-project load | pass; both persisted runs loaded |
| Normal window close | app exited; 0 Python bridge children; 0 real `bim_bridge.py` processes |
| Forced application termination during a live report bridge call | app PID 21064 killed; live child PID 28688 (`review-report --report-kind detailed`) was dead within 8 s; no orphan; no partial report file |
| Restart after unexpected termination | both projects and all three/four runs intact; no partial artifact |
| Multiple review starts | no orphan accumulated |
| OCR active during parent termination | CR29-R3 focused containment tests re-run; the OCR Job design is unchanged |
| Bridge crash / very short child | classified as `ChildAlreadyExited`; covered by the new test |

The warning was not observed in the CR33 source-app session. All live bridge
children were assigned, and the forced-kill test proves that a live child is
terminated with the application.

## Residual limitations

- The frozen/installed application was not exercised in CR33. Its process is not
  launched inside the development host's enclosing job, but that distinction was
  not re-proven on this exact source change.
- A naturally occurring long-running native OCR stall was not reproduced; the
  CR29-R3 tests remain the containment evidence for that boundary.
- The source dev wrapper (npm/tauri dev) exited during two report interactions;
  a directly launched debug executable completed both reports and remained
  alive. That wrapper behaviour is recorded, not explained, and is not a product
  claim; it is not reproducible in the direct run.

Evidence: `snapshots/construction_review_33/job-lifecycle.json`,
`snapshots/construction_review_33/tools/job_assign_probe.py`,
`snapshots/construction_review_33/tools/job_nested_probe.py`, and the Rust test
suite.
