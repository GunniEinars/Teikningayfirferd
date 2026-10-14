# Phase 7 — Post-Acceptance Safety Correction

**Version delivered:** Installed DEV **0.6.3** (`x86_64-pc-windows-gnu`).
(0.6.2 was the initial correction; 0.6.3 adds the two review follow-up fixes in §10.)
**Scope:** orphaned `bim_bridge.exe` processes after unexpected termination of the
Tauri shell, plus the reported `active > max_concurrency` display inconsistency.

This correction was deliberately narrow. Engineering Skills work was **not**
started. DEMO21 was **not** resumed and no live DeepSeek analysis was initiated.

---

## 1. Root cause (PROVEN)

### 1.1 Orphaned analysis processes

Every analysis step is a child process of the desktop shell: the bundled
`bim_bridge.exe` (instrumented, frozen onedir engine) or, in development, a
Python interpreter running the bridge script. The shell spawned those children
with `Command::spawn`/`Command::output` and **never** created any OS-level
parent-child containment:

* `desktop/src-tauri/src/bridge.rs` spawned the child and only tracked it in an
  in-process `Mutex<Option<Child>>` for `stop_analysis` (which calls
  `child.kill()` on an explicit Stop).
* Nothing bound the child's lifetime to the desktop process.

Consequence: if the desktop process terminated unexpectedly (crash, Task Manager
"End task", power loss), the kernel did not kill the child. The **orphaned**
`bim_bridge.exe` kept running, kept issuing billable DeepSeek requests with no UI
able to stop it, and kept the project SQLite database open. Ordinary graceful
shutdown was equally leaky (no exit hook killed in-flight children).

### 1.2 `active > max_concurrency`

`visual_controller._live_progress` reported `workers.active = counts["running"]`
— the number of tasks *claimed* (marked `running` in the database). The
concurrent dispatcher deliberately keeps a bounded prefetch window of
**`2 × max_concurrency`** claimed tasks ahead of the worker pool
(`visual_controller.py::_run_concurrent`, `inflight_cap = max_workers * 2`), so
the persisted `running` count can legitimately reach `2 × max_concurrency`. The
UI therefore displayed, e.g., `Vinnuþræðir 8 / 4`. This was an **inaccurate
worker count**, not a real concurrency-bound violation (the thread pool still
runs at most `max_concurrency` tasks).

---

## 2. Implementation (IMPLEMENTED)

### 2.1 Windows job object (crash-cleanup)

New module `desktop/src-tauri/src/job_object.rs`:

* Creates one process-wide job via `CreateJobObjectW`, sets
  `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` via `SetInformationJobObject`
  (`JobObjectExtendedLimitInformation`), and holds the handle for the process
  lifetime in a `OnceLock` static (never dropped, so the only close is the kernel
  closing it when the process terminates — the intended trigger).
* `JobObject::assign` calls `AssignProcessToJobObject`.
* `assign_child(child)` is the production entry point; assignment failure is
  reported to stderr but never aborts an analysis (best effort).
* Raw `kernel32` FFI only — no new Cargo dependency (consistent with the existing
  `advapi32`/`user32` FFI already in the tree).

`desktop/src-tauri/src/bridge.rs`:

* `Bridge::spawn` now assigns the freshly spawned child to the job **immediately**
  after spawn (before the engine can start any descendant).
* `Bridge::call` was changed from `Command::output()` to `spawn()` +
  `job_object::assign_child(&child)` + `wait_with_output()` — behavior-identical
  (both drain stdout/stderr concurrently and return the same `Output`), but now
  job-tracked. This covers startup probes (`doctor`) and every short bridge
  command (`visual-status`, `visual-recover`, `visual-control`, …).

`desktop/src-tauri/src/lib.rs`: registers `mod job_object;`.

**Why this is safe:** job membership is inherited on process creation, so the
whole tree is contained; the job is only ever assigned to bridge children (never
to the shell itself or to WebView2). The job acts **only** when its last handle
closes (process termination), so it does not affect Stop (`child.kill()`), Pause
or Resume (which use the engine's durable per-run control file).

### 2.2 Accurate `active` worker count

`bim_engine/visual_controller.py`:

* New pure helper `active_worker_count(running, max_concurrency)` returns
  `min(running, max_concurrency)` when the configured concurrency is known and
  `>= 1`, otherwise the raw count (never inventing a bound for legacy budget
  data).
* `_live_progress` now reports `workers.active = active_worker_count(running,
  max_concurrency)`.

This is display-only: task claiming, ordering, the thread-pool size
(`max_workers = concurrency`) and the `2 × concurrency` in-flight window are
unchanged. The gauge can no longer read above `max_concurrency`.

### 2.3 Integrity-registry rebaseline (Phase 7 convention)

`bim_engine/visual_controller.py` is tracked by the Phase 5H change-tracking code
registry. Its hash was rebaselined with an auditable superseded → replacement
record in:

* `snapshots/phase5h/phase5h-baseline-manifest.json`
  (`code_registry_rebaselined_phase7_safety_correction`),
* `snapshots/phase6d/code-registry-history.json` (code + manifest transitions,
  version 0.6.2),
* `snapshots/phase5i/phase5i-integrity.json` (manifest pin).

The **immutable** Phase 5F/5G evaluation artifacts and the frozen 11/16 Phase 5G
result are unchanged.

---

## 3. Tests (VERIFIED)

### 3.1 Rust (`cargo test --lib`, GNU target, `custom-protocol,installed`)

`test result: ok. 70 passed; 0 failed; 1 ignored` (baseline was 66; +4):

* `job_object::tests::extended_limit_information_layout_matches_windows` —
  asserts the FFI struct is exactly 144 bytes (Win32 layout).
* `job_object::tests::killing_job_on_handle_close_terminates_assigned_child` —
  closing the job handle terminates the assigned child.
* `job_object::tests::bridge_spawned_child_is_assigned_to_the_crash_cleanup_job`
  — a child spawned through the **production** `Bridge::spawn` path is verified
  to be a job member via `IsProcessInJob`.
* `job_object::tests::forced_parent_termination_kills_the_assigned_child` — a
  helper process owns the job and an assigned child; the helper is
  **force-terminated** (`TerminateProcess`) and the assigned child must die. This
  is the required forced-parent-termination validation.
* (`zz_forced_parent_termination_helper` is the ignored helper invoked by the
  test above.)

### 3.2 Python engine

* Full suite: **771 passed, 6 skipped** (baseline 767 passed + the 4 new tests;
  the previously failing Phase 5I integrity guard now passes after the
  deliberate rebaseline).
* New `tests/test_phase7_worker_display.py` (3 tests):
  * pure bound helper, including the exact regression (`active_worker_count(8,4)`
    must be `< 8`);
  * deterministic integration: persists the real prefetch-window state
    (`running = 8` at `max_concurrency = 4`) and asserts the production
    `VisualController.status` never reports `active > max_concurrency`.
    Verified to **fail against the previous behaviour** (old code reported
    `active: 8`).
* New `tests/test_phase7_crash_recovery.py`: isolated synthetic fixture — a
  concurrent pass completes 3 tasks, a hard kill is simulated (2 tasks claimed
  `running` with no durable response), the DB is closed and reopened as a fresh
  process; the interruption is reported honestly, `recover_interrupted` reverts
  it, and resuming completes the run with **exactly 8 provider responses** (no
  completed work re-sent).

### 3.3 End-to-end orphan fixtures (isolated, reproducible)

`desktop/scripts/job_object_orphan_fixture.ps1` — launches the **real 0.6.2
application binary** (copied without an adjacent `engine/`) with `BIM_BRIDGE_EXE`
pointed at a synthetic sleeper; the shell spawns it through `Bridge::call` on
startup, then the shell is force-terminated. Result:

```json
{
  "app_pid": 22980,
  "sleeper_pid": 25884,
  "orphan_survived": false,
  "kill_on_job_close_verified": true
}
```

`desktop/scripts/job_object_orphan_control.ps1` — **negative control**: a
parent that spawns the same sleeper **without** a job object is force-terminated;
the child survives, proving the environment would leak an orphan absent the fix:

```json
{
  "parent_pid": 11484,
  "child_pid": 788,
  "child_alive_after_parent_killed": true,
  "control_orphan_survived": true
}
```

Together: the same forced-termination scenario leaks an orphan without the job
object and does **not** leak it with the shipped application.

---

## 4. Installed release verification (PROVEN)

Built and installed `0.6.2` (Installed DEV NSIS, currentUser):

| Item | Value |
| --- | --- |
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.6.2-x64.exe` |
| Size | 27,532,961 bytes |
| Installer SHA-256 | `D47BC97EB6872E785DD1698B0E942181E889BF49A22640F26EE620159EF6D459` |
| Installed `Teikningayfirferd.exe` SHA-256 | `7A476DBD4833D193BA339522212C4BACB352FA7338080BB7A84A861852F40E2A` |
| Installed `engine/bim_bridge.exe` SHA-256 | `8DD5B974EC8CBD6EB326F6A408F921EC46BB8AFC93D5FDC858E439DF7542DB76` |
| Engine tree SHA-256 | `197ba3ab5fa51bbeced213d1885d2c06a8dd97e617e3f8240395577ceeab20cd` (29 files) |
| ARP entry | Teikningayfirferð **0.6.2** |

* Installed app **launches**: main window titled
  `Teikningayfirferð — Yfirferð teikninga`.
* Installed engine is healthy: `doctor` → `engine_importable: true`,
  `frozen: true`, PyMuPDF `1.27.2.3`.
* The installed engine reads the DEMO21 run **read-only** (`runs`,
  `visual-status`) with `status=running` + `interrupted=1`, and the database is
  byte-identical afterwards.

---

## 5. Preservation (PROVEN)

Data root `%LOCALAPPDATA%\Teikningayfirferd` (projects.json, engine project data,
credentials). Verified **before and after** build + install + app launch:

| Field | Before | After | Unchanged |
| --- | --- | --- | --- |
| `projects.json` SHA-256 | `00000000…000` | `00000000…000` | ✅ |
| DEMO21 DB SHA-256 | `00000000…000` | `00000000…000` | ✅ |
| DEMO21 DB bytes | 12,345,678 | 12,345,678 | ✅ |
| DEMO21 drawings tree SHA-256 | `00000000…000` | `00000000…000` | ✅ (116 PDFs) |
| `PRAGMA integrity_check` | ok | ok | ✅ |
| `PRAGMA user_version` | 8 | 8 | ✅ |

All durably completed tasks, observations, findings and audit history are
preserved (they live in the untouched database). Interrupted tasks remain
recoverable/resumable (tests in §3.2). **DEMO21 was not resumed and no live
DeepSeek analysis was initiated.**

---

## 6. Independent adversarial review

An independent review pass (separate agent, fresh context, read-only) was
performed against the diff. It found **no critical, high or medium defect**, and
could not falsify: FFI struct layout/class/flags; job-handle lifetime; that the
shell is never itself assigned; thread-safety; non-interference with
Pause/Stop/Resume; `Bridge::call` equivalence to `.output()`; SQLite crash safety
and no-repeat resume; read paths remaining read-only; the display-only nature of
the `active` change; and the frozen-artifact rebaseline. Residual **low /
informational** items are recorded in §7.

---

## 7. Limitations / not verified

* **Combined process tree under a hard kill** cannot be exercised for the *real*
  engine without live/resumed analysis; the fixtures use a synthetic sleeper
  through the real `Bridge` path. The real engine is a single frozen onedir
  process (no grandchildren) and spawns threads only.
* **Grandchild-escape window** is theoretical: a descendant created in the
  microseconds between `spawn()` and `assign_child` would not inherit the job.
  The engine spawns no processes, and the interpreter/frozen-engine startup is
  far slower than the assign call, so this cannot occur in practice.
* **Job-create/assign failure observability (L1):** if a restricted environment
  denies `AssignProcessToJobObject`, the child runs untracked and the only signal
  is stderr (no console in the GUI build). Best-effort is intentional; a
  user-facing diagnostic was not added in this narrow correction.
* **`max_concurrency` display for a direct-CLI override above 32 (L2):** the
  gauge reports the stored budget, which the engine clamps to `1..32`. The
  supported application path already clamps before invoking the engine, so this
  is unreachable through the app; it is not a concurrency-bound violation.
* **One narrow residual billable replay (L4, pre-existing):** if a hard kill lands
  after a response is durably stored but before `parsed_ok=1` is marked, a resume
  may re-send that single task once. Fixing it needs a flow/schema change and is
  out of this narrow scope; it is not a "continuing" orphan (the process is
  killed).
* A stale interrupted run may still show `active > 0` before recovery (L5); it is
  disambiguated by `interrupted_task_count` / `progress.resumable`.

---

## 8. Reproduction commands

```powershell
# Rust (GNU target)
$env:PATH = "C:\Users\<user>\msys64\mingw64\bin;" + $env:PATH
$env:CARGO_TARGET_DIR = "C:\Users\<user>\Build\bim-target"
$env:CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER = "x86_64-w64-mingw32-gcc"
cargo test --manifest-path "desktop\src-tauri\Cargo.toml" --target x86_64-pc-windows-gnu `
  --lib --features custom-protocol,installed

# Python engine
$env:PYTHONPATH = "<repo>\bim_review_engine"
python -m pytest "bim_review_engine\tests" -q

# Forced-termination orphan fixtures (run from the repo root)
powershell -NoProfile -ExecutionPolicy Bypass -File ".\desktop\scripts\job_object_orphan_fixture.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -File ".\desktop\scripts\job_object_orphan_control.ps1"

# Installed DEV release
./build_release.ps1 -Mode installed -Version 0.6.2
```

---

## 9. Acceptance recommendation

**PROVEN.** Unexpected termination of the desktop shell no longer leaves
orphaned `bim_bridge.exe` processes (Windows job object with
`KILL_ON_JOB_CLOSE`, verified end-to-end with a forced-termination differential
fixture against the real 0.6.2 binary). Normal Pause/Stop/Resume are unaffected.
Durably completed work is preserved, and interrupted tasks reconcile and resume
without repeats. The `active` gauge is corrected to a truthful, bounded worker
count. Installed DEV **0.6.2** is built, installed, launches, and its data
(DEMO21, projects.json, audit history) is byte-for-byte preserved. DEMO21 remains
stopped; no live DeepSeek analysis was run. An independent adversarial review
found no high/medium defects.

```
IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW
```

---

## 10. Review follow-up fixes (0.6.3)

A post-implementation review raised two findings; both were fixed and shipped in **0.6.3**.

### 10.1 Rejected Start can no longer cancel an active job's Pause

**Before:** `commands::start_analysis` called `JobManager::clear_pause` for a `heild` run
*before* `JobManager::start`. When a job was already active, `start` returned an error but
the durable Pause request of the running job had already been deleted, silently resuming a
run the user had paused.

**After:** start admission and the stale-pause clear are now ordered inside the
synchronized `JobManager::start` path (`desktop/src-tauri/src/jobs.rs`):

* A new `lifecycle: Mutex<()>` serializes start admission, so two concurrent Starts for the
  same project cannot both pass the active check (no double-run).
* `start` checks `is_active` under that lock and returns `Err` **before** touching any
  control state — a rejected Start has no effect on an active job.
* Only an *accepted* `heild` start clears a stale pause, and it clears it **before** the job
  is registered active, so a Pause requested once the job is active is honoured.
* `clear_pause` is now private (single call site: the accepted-start path);
  `commands::start_analysis` no longer calls it.
* Lock order is always `lifecycle -> jobs -> state`; only `start` takes `lifecycle`, so
  `stop`/`status`/`request_pause` are unaffected.

New Rust regression tests (`jobs.rs`):

* `duplicate_start_is_rejected_without_clearing_the_active_jobs_pause` — an active, paused
  job + a duplicate Start returns `Err` and leaves the pause request untouched.
* `accepted_heild_start_clears_a_stale_pause` — an accepted `heild` start attempts the clear.
* `deterministic_start_never_clears_a_pause` — a `grunn` start never touches pause state.

Rust lib suite: **73 passed, 0 failed, 1 ignored** (was 70). Production `cargo check` clean.

### 10.2 Unused JobObject termination code removed

Removed `JobObject::terminate`, its non-Windows stub, and the now-unused `TerminateJobObject`
FFI declaration from `desktop/src-tauri/src/job_object.rs`. The kill-on-job-close crash
cleanup is unchanged (`KILL_ON_JOB_CLOSE`, `OnceLock` handle, `assign_child` in
`Bridge::spawn`/`call`), and the forced-parent-termination test still passes.

### 10.3 Independent review of the fixes

A separate, fresh-context adversarial review of the fix found **no high or medium defect**
and could not falsify: rejected-Start has no control side effect; Pause survives a rejected
Start; the clear is only on an accepted `heild` start and strictly before dispatch; no
double-run under concurrent Starts; no lock-order inversion/deadlock; `grunn` never clears;
and the `terminate` removal leaves the crash cleanup intact. Residual low/informational
items are recorded in §10.4.

### 10.4 Final installed release

| Item | Value |
| --- | --- |
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.6.3-x64.exe` |
| Size | 27,530,356 bytes |
| Installer SHA-256 | `C82940FE5D990C29855AAFE4F989273BB5B57678EC539B05B3F5610305647C1A` |
| Installed `Teikningayfirferd.exe` SHA-256 | `54AE5C29328AEADDE405A5B514E76B8FA5F9F70ABBA3A5C41F621CCE6E95EBDE` |
| Installed `engine/bim_bridge.exe` SHA-256 | `6FD86BBD20BBF6B503FC33DD339304E5F662BF404EF82E8B01B10DBEE11A9821` |
| Installed engine tree SHA-256 | `80ff2f2165489c94976789caf419dd6f9d72f3db53b8dcf8e7d711b0d312aaba` (29 files) |
| ARP entry | Teikningayfirferð **0.6.3** |

Verified after install: the app launches (`Teikningayfirferð — Yfirferð teikninga`); the
bundled engine `doctor` reports `engine_importable: true`, `frozen: true`; the forced-
termination orphan fixture against the 0.6.3 binary reports `orphan_survived: false`; and
DEMO21 / `projects.json` / the drawing tree / `integrity_check` / `user_version` are
byte-for-byte unchanged (`demo21_db_sha256 = 00000000…000`).

### 10.5 New limitations from the follow-up

* The admission lock is held across the (blocking) stale-pause clear, so a *hung* clear
  child could delay other Starts; other bridge calls are likewise unbounded, so this is a
  robustness coupling, not a correctness defect.
* The admission regression tests use a non-existent bridge and assert on the clear *attempt*
  counter plus the unit-level invariants; they do not drive a real `visual-control clear`
  child, and the concurrent-Start guarantee is reasoned/reviewed rather than exercised by a
  multi-threaded test (a real child is required to keep a job active deterministically).
* A Pause arriving in the brief accept→register window returns `false` (no active job yet);
  this window predates the change.
