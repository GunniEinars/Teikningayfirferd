# CORE-AI-8 — Results Bridge Concurrency and Cache Safety Qualification

**Date:** 2026-11-02
**Scope:** Qualify the remaining main-thread blocking and concurrency risk in the
Results bridge before authorizing any broader Rust async conversion; reproduce and
correct only a demonstrated correctness defect.
**Status:** Implemented in source, unreleased, not pushed and **not independently
reviewed**. One bounded frontend correction plus a read-only qualification. No
model, provider, network, OCR, comparator, finding, evidence-store, schema, Rust
command, bridge/transport, installer, package or installed-data change.

---

## 1. Verified repository baseline

| Item | Value |
|---|---|
| Authoritative root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD (start and end) | `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472` |
| Tree | `b8b0dd90e8b37ae667f472a9f799f1996a96db0a` |
| Pre-existing tracked modifications | 21 files (CORE-AI-6 / CORE-AI-6R / CORE-AI-7 work) — preserved |
| Pre-existing untracked work | preserved, including `snapshots/core_ai_6/`, `core_ai_6r/`, `core_ai_7/` |

No reset, clean, stash, checkout, commit, amend, tag or push was performed. The
production tree `%LOCALAPPDATA%\Teikningayfirferd` was not read or written. The
preserved isolated fixture `%TEMP%\kilo\coreai6r\gui` was used read-only for the
native app and copied for the write-interleaving tests.

This slice adds only:

| Path | Kind |
|---|---|
| `desktop/src/views/nidurstodur.ts` | contract-bound projection-run guard (frontend) |
| `desktop/src/i18n.ts` | one Icelandic notice string |
| `desktop/scripts/layout_contract_test.mjs` | two regression assertions (one updated, one new) |
| `CORE_AI_8_RESULTS_BRIDGE_CONCURRENCY_QUALIFICATION.md` | this report |
| `snapshots/core_ai_8/` | sanitized probes and evidence |
| `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `CHANGELOG.md`, `AGENTS.md` | documentation gate |

The files above already carried uncommitted CORE-AI-6/7 changes; this slice does
not revert or reinterpret them.

---

## 2. Exact six-command execution map

The observed path is:

```
desktop/src/views/nidurstodur.ts / state.ts / main.ts
  → desktop/src/api.ts (invoke)
  → desktop/src-tauri/src/commands.rs (command wrapper)
  → desktop/src-tauri/src/bridge.rs::Bridge::call / call_with_timeout
  → a fresh desktop/bridge/bim_bridge.py child process
  → bim_engine read-only SQLite connection (`mode=ro`, `query_only=ON`)
```

`Bridge::call_with_timeout` spawns a new child for every command, drains stdout
and stderr on dedicated threads, polls `try_wait` with a deadline, kills and
reaps on expiry, and parses the versioned envelope. There is no persistent
daemon, connection pool or request queue. Commands declared without `async` are
executed on the Tauri main thread; `ask_review` and `review_assistant_info` are
`async` and already use `tauri::async_runtime::spawn_blocking`.

| # | Command | Rust signature | Caller / purpose | Child + timeout | DB / transaction | Output scope | Existing cache | Independent concurrency |
|---|---|---|---|---|---|---|---|---|
| 1 | `read_review_contract` | `pub fn read_review_contract(state, project_id) -> AppResult<Value>` | `state.ts::loadContract`; defines the whole Results page | `review-contract --data-dir <p> --run-id <r>`; default 120 s | `_open_ro` (URI `mode=ro`, `query_only=ON`); `build_review_contract` issues many SELECTs with no explicit enclosing transaction | Project + current run; full contract | `state.contract`; `ProjectRequestRegistry` ticket `contract`; replacement creates a new object | `SAFE_TO_PARALLELIZE` |
| 2 | `read_dimension_annotations` | `pub fn read_dimension_annotations(state, project_id)` | DEV-only explicit-load `dimensionEvidenceSection` | `dimension-annotations --data-dir <p> --run-id <r> --dev-inspection`; default 120 s | `_open_ro`; direct SELECTs | Project + run; DEV evidence | Per-contract `WeakMap` section; explicit-load; `loaded`/`loading` | `SAFE_TO_PARALLELIZE` |
| 3 | `read_view_references` | `pub fn read_view_references(state, project_id)` | Installed auto-load `viewReferenceSection`; manual reload | `view-references --data-dir <p> --run-id <r>`; default 120 s | `_open_ro`; `load_view_reference_context` + `build_review_from_context` (read-only) | Project + run; view links / drawing-set review | Per-contract `WeakMap` section; auto-load once per contract; `loaded`/`loading`; reload forces | `SAFE_TO_PARALLELIZE` |
| 4 | `run_status` | `pub fn run_status(state, project_id)` | `selectProject`, `pollOnce`, stop/pause refreshes | `run-status --data-dir <p> --run-id <r>`; 60 s | `_open_ro`; `ProcessingController.status` + `reconcile_inputs` (read-only) | Project + run; progress/counts | `state.runStatus`; ticket `runStatus` | `SAFE_TO_PARALLELIZE` |
| 5 | `visual_status` | `pub fn visual_status(state, project_id)` | `selectProject`, `pollOnce`, stop/pause/start | `visual-status --data-dir <p> --run-id <r>`; 60 s | `_open_ro`; V2 projection or `VisualController.status` + `reconcile_inputs` (read-only) | Project + run; visual/V2 progress | `state.visualStatus`; ticket `visualStatus` | `SAFE_TO_PARALLELIZE` |
| 6 | `ocr_status` | `pub fn ocr_status(state, project_id)` | `selectProject`; readiness card | `ocr-status --data-dir <p> --offline-full-review`; 60 s | No database; `Config` + `ocr_status` model/backend probe | Project data dir; readiness only | `state.ocrStatus`; ticket `ocrStatus` | `SAFE_TO_PARALLELIZE` |

`read_drawing_evidence` (also non-`async`) is outside the six named commands and
was not changed. `read_dimension_annotations` is refused before the bridge in an
installed distribution (`paths::is_installed()`), so it is not on the installed
cold-open path.

**Classification basis (not a guess):** the concurrent probe started all six real
bridge processes simultaneously against a disposable database copy; every batch
returned `ok: true`, all projected facts matched the sequential baseline, and
417 synthetic reviewer commits interleaved with reads produced 0 read or writer
errors. The five database-backed commands use a read-only connection
(`mode=ro` + `query_only`); `ocr_status` uses no database. No command creates
directories, initialises a schema, migrates, or writes. The Rust job-object
assignment is thread-safe (`OnceLock` + kernel handle), and `Bridge` is `Clone`.

---

## 3. Existing scheduler / cache inventory

No new scheduler, queue, thread pool, cache architecture or second source of
truth was introduced.

| Mechanism | Location | Behavior preserved |
|---|---|---|
| `ProjectRequestRegistry` | `desktop/src/project_requests.ts` | Project generation + per-kind sequence; `loadContract`, `refreshRunStatus`, `refreshVisualStatus`, `refreshOcrStatus`, `refreshJob`, `loadReviewHistory`, `saveReview`, `startAnalysis`, `loadProjects` all use tickets |
| Contract-scoped inspector reuse | `nidurstodur.ts::inspectorSectionsByContract` | One dimension section and one view-reference section per materialized `state.contract` object; settle emit/status poll re-appends; per-card reload forces |
| Contract-bound run guard (new) | `nidurstodur.ts::projectionRunIsCurrent` | Refuses a projection load/response when `selectedProject().run_id !== contract.run.run_id`; re-checks `state.contract === contract` after the response |
| Assistant answer cache | `nidurstodur.ts::assistantAnswerCache` | Exact question + review/source fingerprint + selected context; bounded to 24 |
| Assistant per-run memory | `nidurstodur.ts::assistantMemory` / `assistantRenderers` | Last grounded answer per project/run; detached renderers pruned |
| Assistant request sequencing | `nidurstodur.ts::assistantRequestSeq` | A newer ask supersedes an older one per project/run |
| Capability probe | `nidurstodur.ts::assistantInfoPromise` | Module-scoped; a failed probe is an explicit unavailable state |
| Polling | `state.ts::ensurePolling` / `pollOnce` | Self-rescheduling timeout; never overlaps; generation captured at tick start; stops when the job is idle |
| Bridge execution | `bridge.rs::call_with_timeout` | One child per call; deadline + kill + reap; truthful failure |
| Assistant offload | `commands.rs::ask_review` / `review_assistant_info` | `spawn_blocking`, the existing correct pattern |
| Crash cleanup | `job_object.rs::assign_child` | Process-wide job; best effort; never fails the analysis |

---

## 4. SQLite and state-concurrency risk analysis

**Read-only path (PROVEN from source and runtime).** `bim_bridge.py::_open_ro`
opens `sqlite3.connect(file:...?mode=ro, uri=True, isolation_level=None)`, sets
`PRAGMA query_only = ON`, and installs the connection on a `Database` instance
without calling `ensure_dirs` or `init_schema`. It does not use `immutable=1`,
deliberately, because the store is live and concurrently updatable. A failed
read-only open raises `DatabaseNotReadableError` instead of falling back to a
write-capable open. `review-contract`, `run-status`, `visual-status`,
`dimension-annotations` and `view-references` all use this path.

**Writes.** `review_finding` / `review_visual_finding` and the analysis job use
write-capable connections; they are unchanged. The UI's successful review save
applies the returned mutation to the existing contract in place and does not
reload the contract (a conflict reload is the exception). The projection cache is
correctly reused because dimension/view-reference evidence does not depend on the
review decision.

**Transaction scope.** `build_review_contract` issues many independent SELECTs and
does not open an explicit read transaction. In WAL mode each statement sees a
consistent snapshot, but the whole contract is not one snapshot: a concurrent
writer that commits between two SELECTs can make different parts of one contract
come from different points in time. This is pre-existing and not introduced by
this slice. The probe's contract-level check (`counts.by_review_status` versus the
in-memory findings) cannot reveal it because the counts are computed from the same
list; a future slice that requires a single contract snapshot should wrap the
read in an explicit `BEGIN`/`COMMIT` on the read-only connection. This is recorded
as a limitation, not silently claimed as solved.

**Locking.** A rollback-journal database held under `BEGIN EXCLUSIVE` made
`review-contract` fail after 8.16 s with `OperationalError: database is locked`;
it did not report success or fall back to a write-capable open. A corrupt copy
failed with `file is not a database`; a missing database failed before any SQL.
A bridge child killed mid-read was reaped and the next read succeeded.

**Shared Rust state.** `AppState::project` reads the registry; `AppState::bridge`
loads settings and resolves the launcher. Both are the same operations the
already-async assistant performs today. `Bridge` is `Clone`; the child is tracked
in a thread-safe Windows job object. The native acceptance run logged one
best-effort job-object assignment refusal (`Access is denied`, os error 5) in this
environment; the child still ran and the app behaved normally. The job-object
unit tests pass; this is an environment limitation, not a product‑logic result.

**Response ordering.** Contract/status loaders are ticket-guarded. The projection
sections are keyed by the contract object and now also require the project's
current run to match the contract's run. A late response for a previous project
or run cannot be rendered into the current visible section; the probe exercises
this directly.

---

## 5. Cache invalidation test matrix

`snapshots/core_ai_8/cache_safety_probe.mjs` runs the real built frontend
(`desktop/dist`) in headless Chromium with a controlled blocking fake Tauri IPC.
It uses the repository demo contract with synthetic per-project markers; no
production data is read. All cases returned 0 console errors, 0 page errors and 0
failed requests.

| # | Case | Expected | Observed after correction |
|---|---|---|---|
| 1 | Opening a project | One view-reference load; no DEV dimension auto-load; project marker visible | 1 `read_view_references`; 0 `read_dimension_annotations`; marker visible |
| 2 | Changing selected project | One fresh projection for B; no A content | 1 load; `visibleB=true`, `visibleA=false`, run B shown |
| 3 | New analysis contract | New contract object → one fresh projection; old marker gone | `startedB2=true`; 1 load; new marker visible, old absent, run B2 shown |
| 4 | Completing an analysis | Completion poll does its own `loadContract` + `loadProjects` and creates a new section for the current run | `completionReloaded=true`; 2 contract reads (initial + completion), 2 projection loads; marker and run B3 shown |
| 5 | Changing a reviewer decision | Apply in place; evidence projection must not reload; accepted status visible | 0 projection loads; `review_finding` 1; accepted visible; `read_source_pdf` only from the review panes |
| 6 | Manual projection refresh | Exactly one forced read, in-place update | 1 `read_view_references`; new marker visible |
| 7 | Outdated response after a project switch | Late A response cannot appear under B | `visibleB=true`, `visibleLateA=false`; B run shown |
| 8 | Navigate away and back | No bridge projection spawned; existing section reused | 0 projection calls; marker still visible |
| 9 | Analysis-run identity change | A manual reload after the stored run moved must not display the new run's evidence under the old contract | **Before correction:** `mixedRunDisplayed=true` (old run `run-A1` still shown, new-run marker `REF-A-NEW-RUN` displayed). **After:** `mixedRunDisplayed=false`, `runChangedNotice=true`, new marker absent |

**Contract identity is sufficient in cases 1–8**, provided the run guard is
present. Case 9 shows why contract object identity alone is not sufficient for a
*manual* projection reload: the section was keyed by the old contract but the
request was addressed by project id, and the backend resolves the project's
current run. The new guard closes that gap without changing the cache key or
introducing a second cache.

**Re-append behavior.** Re-appending an existing section preserves its DOM event
listeners, reload controls, source-evidence navigation and the Results scroll
restore. The browser probe and the existing navigation-restore checks exercise
this; no duplicated handler or lost click control was observed.

---

## 6. Reproduced performance results

All measurements are on the same machine and the isolated 44-sheet fixture. The
direct bridge probe uses a disposable copy under `%TEMP%\kilo\coreai_8`; the
fixture itself is read-only.

### 6.1 Six commands, sequential versus simultaneous

`bridge_concurrency_probe.py --rounds 5`, p50 / p95 / max in ms:

| Command | Sequential p50 | p95 | Max | Concurrent child p50 |
|---|---:|---:|---:|---:|
| `read_review_contract` | 1 131.1 | 1 179.8 | 1 180.8 | — |
| `read_dimension_annotations` | 989.1 | 1 217.4 | 1 257.1 | — |
| `read_view_references` | 1 432.2 | 2 306.8 | 2 521.1 | — |
| `run_status` | 424.7 | 516.9 | 525.5 | — |
| `visual_status` | 523.4 | 928.0 | 1 012.0 | — |
| `ocr_status` | 344.7 | 397.8 | 403.0 | — |
| **Sequential total p50** | **4 845.2** | | | |
| **All six simultaneously (wall)** | | | | **1 933.6** (p95 2 000.1, max 2 007.6) |

Concurrent child p50 1 607.9 ms; each child slows under CPU contention, but the
wall time improves **2.51×**. All batches had identical projected facts and 0
failures.

### 6.2 Process versus engine/SQLite

`engine_time_probe.py` (5 rounds, p50):

| Operation | In-process engine p50 | Full bridge p50 | Dominant remainder |
|---|---:|---:|---|
| `build_review_contract` | 170.9 ms | 1 131.1 ms | process launch + engine import + JSON |
| `run-status` status | 1.3 ms | 424.7 ms | process launch + engine import + JSON |
| `view-references` projection | 614.2 ms | 1 432.2 ms | process launch + import + JSON |
| `ocr-status` readiness | 34.8 ms | 344.7 ms | process launch + import + JSON |
| Python startup only | — | 96.7 ms | interpreter |
| Bridge with no DB (`review-assistant-info`) | — | 338.5 ms | interpreter + engine import |

SQLite execution is not the dominant cost for the short status commands; per-call
process launch, engine import and JSON serialization are. A broad async
conversion would overlap these costs, not remove them.

### 6.3 Frontend queueing

`snapshots/core_ai_8/probe-ai7-after-fix.json` (deterministic, blocking IPC model):
bootstrap 0 `dimension-annotations` + 1 `view-references`; project burst 1
`view-references`; ask queue wait **1.042 s**, processing 453 ms, total **1.494
s**. This is the same CORE-AI-7 shape (baseline 1.034 s / 1.489 s); the run guard
does not add a bridge call to the normal path.

### 6.4 Native Tauri/WebView2

Actual debug app, isolated fixture, CDP on `127.0.0.1:9334`:

| Run | Fresh project open | First contextual ask |
|---|---:|---:|
| Before correction: overview | 6.042 s | 3.105 s |
| Before correction: status | 3.939 s | 3.331 s |
| Before correction: drawings | 5.094 s | 3.080 s |
| After correction: overview | 3.509 s | 3.078 s |
| After correction: status | 3.938 s | 2.978 s |
| After correction: drawings | 3.987 s | 2.539 s |

The after-fix fresh open is stable at 3.51–3.99 s; the three fresh-question asks
have median **2.978 s**. The difference from the pre-fix samples is within
run-to-run variance; the guard does not change performance. The remaining first-ask
latency is the installed view-reference projection (~1.4 s bridge wall, ~1.2 s
main-thread block in the deterministic model) plus the assistant bridge and
browser render.

---

## 7. Adversarial concurrency results

All tests used the disposable database copy; no production or fixture bytes were
written by the probe.

| Scenario | Result |
|---|---|
| Six simultaneous projection requests | 5 batches × 6 commands; all `ok`; identical facts; 0 failures |
| Review decisions while reads are in flight | 417 synthetic reviewer commits (`findings` update + append-only `review_events`), 0 read errors, 0 writer errors, contract counts consistent |
| Rapid project switching / delayed responses | Deterministic probe case 7: late A response not visible under B; no cross-project marker |
| Analysis-run identity change | Defect reproduced before correction; after correction the reload is refused with an explicit notice and the new run's marker is not displayed |
| Navigation away / delayed response | Case 8: 0 projection calls, section preserved; no stale handler |
| Database busy / locked | Exclusive lock in rollback mode: truthful failure after 8.16 s, no success, no write fallback |
| Corrupt database | `file is not a database`, truthful failure |
| Missing database | `gagnagrunnur fannst ekki`, truthful failure |
| Child killed mid-read | Reaped; subsequent read `ok`; no lock left |
| CPU contention | Six children concurrently: child p50 rises to 1 608 ms, wall still 2.51× faster than sequential; no correctness change |

The six-command classification is therefore **SAFE_TO_PARALLELIZE** for the
read-only bridge layer. That does not by itself authorize converting the Tauri
commands; see §12.

---

## 8. Narrowly justified correction

### 8.1 Defect reproduced

The view-reference section (installed) and the DEV dimension section are cached
per materialized contract object, but they call `api.viewReferences(project.id)` /
`api.dimensionAnnotations(project.id)`. The Rust command resolves
`state.project(project_id).run_id` at call time. `startAnalysis` calls
`loadProjects()` immediately after the shell creates a fresh run, so
`selectedProject().run_id` becomes the new run while `state.contract.run.run_id`
is still the previous run (the page intentionally keeps the previous Results
contract until the job settles).

The cache probe reproduced the sequence:

1. Results shows run `run-A1` and marker `REF-A-20`.
2. A fresh review starts; the project's stored run becomes `proj-A-NEW-RUN`.
3. Results still shows the old contract/run pill (`run-A1`).
4. The operator clicks the view-reference **Endurhlaða** control.
5. The bridge returns the new run's evidence (`REF-A-NEW-RUN`), which is rendered
   inside the section that belongs to the old contract.

Before the correction the probe recorded:

```json
{
  "oldRunStillShown": true,
  "oldMarkerBeforeReload": true,
  "newRunMarkerAfterReload": true,
  "newRunIdShown": false,
  "mixedRunDisplayed": true
}
```

This is a display/provenance correctness defect: the run pill says one run while
the evidence below it belongs to another. It is not a write, finding, comparison or
review-decision change, but it violates the rule that no result from a different
run may be displayed under the current selection.

### 8.2 Correction

`nidurstodur.ts` now passes the materialized contract into both sections and adds
one helper:

```ts
function projectionRunIsCurrent(
  contract: NonNullable<typeof state.contract>,
): boolean {
  const project = selectedProject();
  return Boolean(project && project.run_id === contract.run.run_id);
}
```

Both `load` functions:

1. refuse before spawning the bridge when the project's current run differs;
2. set a truthful Icelandic notice (`results.projection.runChanged`);
3. after the response, discard it when `state.contract !== contract` or the run
   no longer matches (and show the same notice instead of a permanent loading
   label).

No new cache, scheduler, request kind, Rust command, bridge command, schema,
comparator, finding or review path was added. The existing contract-scoped reuse
and per-card reload controls are unchanged.

### 8.3 Focused tests

- `snapshots/core_ai_8/cache_safety_probe.mjs` case 9 exercises the exact
  registry-run-change window and now records `mixedRunDisplayed: false`,
  `runChangedNotice: true`, `newRunMarkerAfterReload: false`.
- `desktop/scripts/layout_contract_test.mjs` asserts the sections receive the
  contract, the helper compares the project run with the contract run, both loads
  check before and after the bridge call, and the notice key exists.

---

## 9. Native WebView2 / DevTools evidence

Environment: actual Tauri/WebView2 **debug `tauri dev`** app (the debug
`bim-teikningar.exe` built from this tree), isolated
`BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` / `WEBVIEW2_USER_DATA_FOLDER`, CDP on
`127.0.0.1:9334`, driven by `snapshots/core_ai_7/native_probe.mjs`. The debug app
loads the Vite dev server, so the after-fix runs use the corrected source. No
Defender-flagged binary was executed; the source bridge was used. No provider,
model, network or OCR request was made.

| Journey | Result |
|---|---|
| Results initialization | PASS; active nav `Niðurstöður`; 2 finding rows (Results + hidden review list); 13 comparison rows |
| Fresh project open | PASS; 3.509–3.987 s after fix |
| Finding selection / review detail | PASS; two PDF canvases, back control |
| Contextual ask | PASS; grounded answer, context chip; median 2.978 s for three fresh questions |
| Assistant finding navigation | PASS (`openFindingInReview` → review layout) |
| Comparison detail | PASS; 2 panes, 2 painted canvases |
| Console warnings/errors | 0 |
| Page errors | 0 |
| Failed requests | 0 |

The native app logged one best-effort Win32 job-object assignment refusal
(`Access is denied`, os error 5) when launching a bridge child in this
environment. The child still ran, the journeys passed, and the Rust job-object
tests (including forced-parent termination) pass. This is recorded as an
environment limitation, not a product behavior change.

Not verified: installed/frozen GUI, native Save As, packaging, release.

---

## 10. Regression results

| Suite | Result |
|---|---|
| `npm run typecheck` | PASS |
| `npm run test:layout` | **131/131** PASS |
| `npm run test:analysis` | PASS (5 states) |
| `npm run test:analysis-copy` | PASS (11 exact strings, 20 labels, consent) |
| `npm run test:assistant-context` | PASS |
| `npm run test:assistant-state` | PASS |
| `npm run test:assistant` | PASS (17 question families) |
| `npm run test:state` | PASS (cross-project generations + wiring) |
| `npm run test:review-status` | PASS (13 scenarios) |
| `npm run test:review-list` | PASS |
| `npm run test:wizard` | PASS |
| `npm run test:localization` | PASS |
| Focused Python assistant tests | **71 passed** (`test_wp6_review_assistant.py` + `test_core_ai_6_context_assistant.py`) |
| Rust `cargo test` | **170 unit + 3 integration passed, 1 ignored** |
| `npm run test:layout:browser` | All navigation/Results/project/review checks pass; the same **3 pre-existing `verkefni` closed-details audit failures** remain |
| CORE-AI-8 cache probe | 9/9 cases; 0 console/page/request errors |
| CORE-AI-8 bridge probe | 0 failed batches; 0 read/writer errors; locked/corrupt/missing/killed paths truthful |
| CORE-AI-8 engine timing probe | PASS (read-only) |

Known unrelated failures, preserved and not modified:

- `run_liveness.py: socket` security-audit issue (pre-existing; not rerun here).
- 3 `test:layout:browser` `verkefni` failures caused by the audit counting a
  control inside a closed `<details class="ai-optional">` as reachable (pre-existing
  test-harness visibility defect; reproduces on the unmodified baseline).

The full single-process Python suite was not run in this slice; the focused
assistant suite and the Rust/desktop/browser suites above were run. No test
expectation was weakened to hide a defect.

---

## 11. Documentation maintenance

Updated in this change:

- `README.md` — grounded-assistant row and report list now include CORE-AI-8 and
  the run-identity guard.
- `ARCHITECTURE.md` §12.2 — corrected the CORE-AI-7 statement that a review write
  replaces the contract object (it applies in place; only a conflict reload
  replaces it) and added the CORE-AI-8 cache/concurrency qualification and the
  no-async decision.
- `TESTING.md` — CORE-AI-8 test matrix row and §1.0s measurement/regression
  evidence.
- `CHANGELOG.md` — CORE-AI-8 entry.
- `AGENTS.md` — current-state note and next-slice boundary.
- `CORE_AI_8_RESULTS_BRIDGE_CONCURRENCY_QUALIFICATION.md` — this report.
- `snapshots/core_ai_8/README.md` — evidence inventory and sanitization.

Inspected and verified no change required: `BUILD.md` (no build/release change),
`SECURITY.md` (no credential/network/authorization change), `OPERATIONS.md` (no
operational/recovery change), `DEMO.md`, `RELEASING.md`, `GIT_WORKFLOW.md` (no
release/tag/push change). Historical reports were not rewritten; the CORE-AI-7
37.9 s observation remains the "before" evidence.

---

## 12. Remaining limitations

- The native acceptance is the **source dev app**, not an installed or frozen
  build. Installed GUI, native Save As, packaging and release are NOT VERIFIED.
- The read-only commands remain blocking `#[tauri::command]` functions on the
  main thread. The installed view-reference projection is the last read-only call
  that can queue a contextual ask after Results has rendered.
- `build_review_contract` does not wrap its many SELECTs in one explicit read
  transaction. A concurrent commit can make different parts of one contract come
  from different points in time. This is pre-existing, was not exposed as a
  correctness failure in the probe, and is recorded rather than claimed solved.
- The six-command concurrent probe measured wall/child time but not aggregate
  memory or per-core CPU saturation; a future activation slice must measure them.
- A bridge child could not be assigned to the crash-cleanup job in this
  environment (`Access is denied`). The child ran normally; the job-object unit
  tests pass. This is an environment limitation, not a product-logic change.
- The full single-process Python suite was not run; the known `run_liveness.py:
  socket` issue and the 3 `verkefni` browser-harness failures remain outside this
  slice.
- The run-identity correction prevents a mixed display but does not cancel an
  already in-flight projection request. The response is discarded; the process
  still completes and is reaped by the existing bridge path.
- If a run change originates outside the app's own start-analysis path, the
  production completion poll calls `loadContract()` before `loadProjects()`. The
  guard can then refuse the first projection load and show the notice until the
  next manual reload. The normal fresh-review path calls `loadProjects()` at start,
  so the project run already matches the completion contract and this window is
  not hit there. The guard is intentionally fail-closed rather than guessing.
- No async conversion was made. The blocking-command model is preserved.

---

## 13. One next bounded recommendation

**Recommendation (not authorized, not started): convert only the installed
view-reference projection to `async fn` + `tauri::async_runtime::spawn_blocking`,
and qualify the change with the same probes.**

This is the single call that still queues a contextual ask after Results has
rendered (~1.0 s deterministic queue wait; ~1.4 s bridge wall). It reuses the
exact `ask_review` pattern:

```rust
#[tauri::command]
pub async fn read_view_references(
    state: State<'_, AppState>,
    project_id: String,
) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    let bridge = state.bridge()?;
    let data_dir = project.engine_data_dir.clone();
    let run_id = project.run_id.clone();
    tauri::async_runtime::spawn_blocking(move || {
        bridge.call(&[
            "view-references",
            "--data-dir",
            &data_dir,
            "--run-id",
            &run_id,
        ])
    })
    .await
    .map_err(|e| AppError::Message(format!("teikningatengsl mistókust: {e}")))?
}
```

Required before implementation: a separate authorization, a native memory/CPU
measurement for concurrent bridge children, a check that the section's contract
guard still holds across the async boundary, and the adversarial/regression
matrix from this report. A broader conversion of the remaining status commands
should be evaluated only after that slice, and the DEV-only
`read_dimension_annotations` should stay blocking because it is explicit-load and
not on the installed path.

---

## 14. Classification summary

### PROVEN (observed from source or runtime)

- The six commands each spawn a fresh child and use the read-only
  `mode=ro`/`query_only` SQLite path; none writes, migrates or creates the data
  directories during a read.
- The read-only command set is `SAFE_TO_PARALLELIZE` at the bridge/SQLite layer:
  six simultaneous real children produced identical facts, 0 failures, 0 writer
  interleaving errors, 2.51× wall speed-up.
- Locked, corrupt, missing and killed-child paths fail truthfully and leave no
  lock.
- The CORE-AI-7 projection cache reuse works for project open/switch, new
  contract, completion, review decision, manual refresh, late response and
  navigation.
- A run-identity mix was reproducible before the correction: the old run pill
  remained while the new run's view-reference marker was displayed after a manual
  reload.
- After the correction the mix is refused with an explicit notice and the new-run
  marker is not displayed.
- The native source app completes all Results/assistant/finding/comparison
  journeys with 0 console/page/request errors.

### IMPLEMENTED (production changes made in this increment)

- `projectionRunIsCurrent` and its pre/post checks in both evidence projection
  sections.
- One Icelandic notice string.
- Two focused layout-contract assertions.
- This report, `snapshots/core_ai_8/` and the documentation gate updates.

### VERIFIED (actually exercised)

- Deterministic cache probe 9/9 cases and the run-identity case.
- Real bridge concurrency probe (sequential/concurrent, writer interleaving,
  locked/corrupt/missing/killed child).
- Engine-versus-process timing probe.
- Native isolated Tauri/WebView2 journeys and timings.
- Desktop typecheck/layout/all contract scripts; focused Python 71; Rust 170+3;
  browser layout check with the known 3 failures.

### NOT VERIFIED

- Installed/frozen GUI, native Save As, packaging, release.
- Full single-process Python suite and the `run_liveness.py: socket` audit.
- Aggregate memory/CPU behavior of more than six concurrent bridge children.
- A real installed-UI fresh-review + reload sequence (the defect was reproduced
  with the production frontend and the production bridge identity model, not
  against the installed distribution).

### BLOCKED

- Nothing blocks this slice. The next async conversion is a recommendation, not a
  blocker, and is not authorized.

---

## Verdict

The remaining main-thread blocking model is safe at the bridge/SQLite layer and
would benefit from a bounded, separately authorized async conversion, but this
slice did not perform a blanket conversion. It reproduced and corrected one real
cross-run evidence-display defect with a focused frontend guard and tests, and
qualified the six commands individually.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

This is a builder report, not an independent review, certification or release
approval.
