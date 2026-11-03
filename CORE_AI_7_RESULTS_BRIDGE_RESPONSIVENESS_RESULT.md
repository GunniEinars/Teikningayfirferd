# CORE-AI-7 — Results Responsiveness and Bridge Scheduling Qualification

**Date:** 2026-11-02
**Scope:** Investigate and, only where source evidence justified it, correct the
~37.9-second first contextual assistant response recorded in CORE-AI-6R.
**Status:** Implemented in source, unreleased, not pushed and **not independently
reviewed**. No model, provider, network, OCR, comparator, finding, evidence
store, schema, installer, package or installed-data change.

---

## 1. Starting and ending repository state

| Item | Value |
|---|---|
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD (start and end) | `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472` |
| Tree | `cc0ecb891a6a5f0fba3d2c792089d44ffe1e7352` |
| Pre-existing tracked modifications | 21 files (CORE-AI-6 / CORE-AI-6R work) — preserved |
| Pre-existing untracked work | preserved (including `snapshots/core_ai_6/`, `snapshots/core_ai_6r/`) |

CORE-AI-7 adds only:

| Path | Kind |
|---|---|
| `desktop/src/views/nidurstodur.ts` | two bounded frontend corrections |
| `desktop/src/i18n.ts` | one Icelandic prompt string |
| `desktop/scripts/layout_contract_test.mjs` | two regression assertions |
| `CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md` | this report |
| `snapshots/core_ai_7/` | sanitized scripts and evidence |
| `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `CHANGELOG.md`, `AGENTS.md` | documentation gate |

No Rust, Python, schema, comparator, engine, provider, OCR, VLM, installer or
release file was changed. No production data (`%LOCALAPPDATA%\Teikningayfirferd`)
was read or written.

---

## 2. Current bridge architecture and reused functions

The observed path is:

```
desktop/src/views/nidurstodur.ts
  → desktop/src/api.ts (invoke)
  → desktop/src-tauri/src/commands.rs
  → desktop/src-tauri/src/bridge.rs (spawns a fresh child process per call)
  → desktop/bridge/bim_bridge.py
```

Verified facts from source:

- `Bridge::call` / `call_with_timeout` spawn a **fresh Python process for every
  command**; there is no persistent engine or daemon.
- `read_review_contract`, `read_dimension_annotations`, `read_view_references`,
  `run_status`, `visual_status` and `ocr_status` are declared as non-`async`
  `#[tauri::command]` functions. Tauri's command macro documents that such
  commands execute on the **main thread** (`tauri-macros` command wrapper:
  “Runs the command on the async runtime instead of blocking the main thread” is
  the opt-in `async` behaviour). While one child process runs, the IPC/main
  loop cannot dispatch the next request.
- `ask_review` and `review_assistant_info` are `async fn` and already use
  `tauri::async_runtime::spawn_blocking`. They are the correct existing pattern;
  they are nevertheless dispatched behind whatever main-thread work is ahead of
  them.
- `selectProject` calls `Promise.all([loadContract, refreshRunStatus,
  refreshVisualStatus, refreshOcrStatus, refreshJob])`, then reconciliation, then
  a final combined `emit("project", "contract", "runStatus", ...)`.
- Results subscribes to `project`, `contract` and `runStatus` and performs a full
  `render()` for each emit. A single project selection therefore produces several
  full rebuilds.
- Each rebuild constructed **new** `dimensionEvidenceSection()` and
  `viewReferenceSection()` instances. Both called `void load(false)` on
  construction, with the local `loaded` flag reset by the new instance. Caching,
  in-flight deduplication and request priorities for these two projections did
  **not** exist.
- Existing mechanisms that were reused or preserved:
  - `desktop/src/project_requests.ts` generation guards for contract/status
    loads;
  - `assistantInfoPromise` capability-probe reuse;
  - `assistantMemory` / `assistantAnswerCache` answer reuse and fingerprint
    invalidation;
  - `ask_review` `spawn_blocking`;
  - the per-card explicit reload controls already present in both inspectors.

No new scheduler, queue, parallel execution pipeline or second source of truth
was added.

---

## 3. Reproduction of the 37.9-second observation

### 3.1 Deterministic frontend reproduction

`snapshots/core_ai_7/responsiveness_probe.mjs` runs the **real built frontend**
(`desktop/dist`) in headless Chromium with a controlled fake Tauri IPC. It does
not use demo mode: `window.__TAURI_INTERNALS__` is installed before the bundle,
`inTauri()` is true, and the fake `invoke` models Tauri 2's blocking command
model. Durations are the medians from
`snapshots/core_ai_6r/bridge-timeline.txt` (contract 450 ms, dimension 450 ms,
view-reference 1 200 ms, status 20 ms, assistant 450 ms).

Baseline measurements on the unmodified source:

| Scenario | `dimension-annotations` | `view-references` | Assistant |
|---|---:|---:|---:|
| Bootstrap / first project selection | 7 | 7 | — |
| Fresh project switch | 5 | 5 | — |
| Ask during the switch | — | — | 8.116 s queue wait + 0.451 s processing = **8.567 s** |

The CORE-AI-6R native timeline recorded **8** `dimension-annotations` and **7**
`view-references` calls for the same first-open pattern, so the reproduction
matches the observed shape. The native 37.9 s additionally contains browser
parsing/paint and host overhead that the fake IPC deliberately does not model.

### 3.2 Native reproduction / corroboration

The preserved isolated 44-sheet fixture
(`%TEMP%\kilo\coreai6r\gui`, project `prj-a16a000000000001`, run
`run-20261102-034757-30db723f`) was exercised through the actual
Tauri/WebView2 development app over the WebView2 CDP endpoint. A Win32 process
sampler recorded every `bim_bridge.py` child. Representative pre-lazy timeline
(after removing duplicate calls, before the DEV inspector change):

```
review-contract          0.81 s
run-status               0.45 s
visual-status            0.79 s
ocr-status               0.41 s
dimension-annotations    0.74 s
  ... ~2.2 s main-thread gap (dimension JSON parse/DOM render) ...
view-references          1.24 s
review-assistant         1.10 s
```

The assistant bridge itself was fast; the user-visible delay came from the main
thread being occupied before its IPC request could be dispatched.

---

## 4. Per-stage timing breakdown

### 4.1 Queueing versus processing

The deterministic probe separates the stages cleanly:

| Stage | Baseline | After final correction |
|---|---:|---:|
| Main-thread commands pending when the ask is submitted | 10 | 1 |
| Queue wait before the ask can run | 8.116 s | 1.034 s |
| Assistant processing | 0.451 s | 0.455 s |
| **Total first response** | **8.567 s** | **1.489 s** |

### 4.2 Native bridge timings (real child processes)

| Command | Median observed |
|---|---:|
| `review-contract` | 0.72–0.81 s |
| `run-status` | 0.38–0.45 s |
| `visual-status` | 0.36–0.79 s |
| `ocr-status` | 0.36–0.41 s |
| `view-references` | 0.77–1.24 s |
| `review-assistant` | 0.75–1.10 s |
| Direct CLI `review-assistant` (overview) | 0.88–0.94 s |
| Direct CLI `review-assistant` (status) | 0.80–0.82 s |

The direct CLI numbers were measured against the same fixture and show that the
assistant engine is not the bottleneck. The remaining native ask latency is
main-thread rendering/dispatch, not bridge processing.

---

## 5. Verified root cause

Three causes were reproduced from source and runtime evidence:

1. **Repeated projection work on every Results render.** A project selection
   produces several full Results rebuilds (`project`, `contract`, `runStatus`
   and a combined settle emit). Each rebuild constructed fresh evidence
   sections, each of which auto-loaded its projection. There was no reuse across
   renders, so one open spawned 7–8 pairs of Python processes.
2. **Blocking command execution on the Tauri main thread.** The read-only
   projection and status commands are non-`async` and therefore occupy the main
   thread while their child process runs. The already-correct `spawn_blocking`
   assistant command is dispatched only after that work is ahead of it. This is
   the queueing component.
3. **Synchronous DEV inspector render.** The DEV-only dimension inspector parsed
   and rendered its large payload on the initial Results render. The native
   sampler shows a ~2.2 s main-thread gap between the dimension response and the
   next IPC command, delaying the view-reference projection and any ask.

No evidence supports a model, provider, network, SQLite contention, or provider
timeout as the cause.

---

## 6. Bounded corrections

### 6.1 Reuse evidence projections per materialized contract

`desktop/src/views/nidurstodur.ts` now stores the two inspector sections in a
`WeakMap` keyed by the current `state.contract` object:

```ts
const inspectorSectionsByContract = new WeakMap<
  object,
  { dimension?: HTMLElement | null; references?: HTMLElement | null }
>();
```

`loadContract` replaces `state.contract` whenever persisted evidence may have
changed (project selection, review write, analysis completion). Every other
rebuild — the settle emit, a `run-status` poll, a job tick — reuses the same
contract object and therefore re-appends the already-built section instead of
spawning another bridge process. The existing per-card **reload** controls still
force a new read. This is the narrow fix for the 37.9 s duplicate-call cause and
adds no scheduler or concurrency mechanism.

### 6.2 DEV-only dimension inspector is explicit-load

The DEV-only `dimensionEvidenceSection()` no longer calls `void load(false)` on
construction. Its existing “Hlaða sönnunargögnum” / “Endurhlaða” controls remain,
and the card now shows a clear Icelandic prompt
(`results.dimension.loadPrompt`). This removes the 2.2 s synchronous parse/render
from the initial Results render. The installed view-reference inspector is
unchanged and still auto-loads once per contract; the DEV dimension inspector is
not present in the installed distribution.

Both corrections are frontend-only. Engineering evidence, comparison admission,
finding generation, human review, PDF presentation and navigation are untouched.

---

## 7. Before/after responsiveness

### 7.1 Deterministic probe (same fixture, same hardware)

| Metric | Baseline | After correction |
|---|---:|---:|
| Projection calls, bootstrap | 7 + 7 | **0 + 1** |
| Projection calls, project switch | 5 + 5 | **0 + 1** |
| Pending main-thread commands at ask | 10 | **1** |
| Queue wait | 8.116 s | **1.034 s** |
| Assistant processing | 0.451 s | **0.455 s** |
| **First response** | **8.567 s** | **1.489 s** |

(The probe models bridge queueing only; it intentionally excludes V8 paint.)

### 7.2 Actual Tauri/WebView2 dev app (same preserved fixture)

| Metric | Before | After |
|---|---:|---:|
| First contextual ask, CORE-AI-6R | **37.9 s** | — |
| Fresh ask after deduplication only | — | 5.94 s |
| Fresh ask after both corrections | — | **3.18 s / 2.98 s / 3.08 s** (median **3.08 s**) |
| Fresh project open → usable Results | — | 3.45–3.95 s |
| Assistant bridge child | 0.44–0.83 s (6R) | 0.75–1.10 s |
| Warm cached identical ask | — | ~7 ms (not a bridge call) |

The ~3 s remaining native latency is the serialized `review-contract` +
`run-status` + `visual-status` + `ocr-status` + `view-references` main-thread
work and the browser render of Results, not duplicate projections. The first
ask is no longer queued behind 14–15 duplicate child processes.

The measured after runs used three different fresh questions (overview, status,
evidence) so the reported latency is not an in-memory answer-cache hit. A
repeated identical question can legitimately render from `assistantAnswerCache`
in ~7 ms; that is not reported as a bridge improvement.

---

## 8. Native DevTools interaction results

Environment: actual Tauri/WebView2 **debug `tauri dev`** app, isolated
`BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` / `WEBVIEW2_USER_DATA_FOLDER`, CDP on
`127.0.0.1:9334`, driven by `snapshots/core_ai_7/native_probe.mjs`.

| Journey | Result |
|---|---|
| Results initialization | PASS (13 comparisons; active nav `Niðurstöður`) |
| Fresh project open | PASS |
| Finding selection / review detail | PASS (two PDF canvases, back control) |
| Contextual ask while a fresh open is in progress | PASS (chip `Samhengi: athugasemd #1`, grounded answer, open-finding link) |
| Open finding through the existing assistant link | PASS (`openFindingInReview` → review layout) |
| Comparison detail | PASS (2 panes, 2 painted canvases) |
| Console warnings/errors | 0 |
| Page errors | 0 |
| Failed requests | 0 |

The finding in the preserved run has no source drawing, so finding-level marked
evidence is unavailable. Comparison detail displayed both recorded sides and both
PDF panes painted in this environment.

Not verified: installed/frozen GUI, native Save As, packaging, release.

---

## 9. Regression and security results

- **Desktop:** `npm run typecheck` passed; `npm run test:layout` **130/130**;
  all assistant/state/analysis/localization/review/wizard contract scripts
  passed.
- **Python:** `tests/test_wp6_review_assistant.py` +
  `tests/test_core_ai_6_context_assistant.py` **71 passed**. The full
  single-process Python suite was not rerun in this slice; the pre-existing
  `run_liveness.py: socket` security-audit issue is recorded separately and was
  not modified.
- **Rust:** `cargo test` **170 unit + 3 integration passed, 1 ignored**.
- **Browser:** `npm run test:layout:browser` reproduced exactly the CORE-AI-6R
  baseline: 4/4 navigation-restore and all Results/project/review interaction
  checks pass; the same **3 pre-existing `verkefni` closed-details audit
  failures** remain. They were not modified and are not counted as passes.
- **Security / isolation:** no provider request, no model inference, no cloud
  access, no OCR/VLM activation, no API key, no network transmission, no
  installer, no production data. The native run used the preserved isolated
  fixture only. The process sampler read command lines of this user's own child
  processes and stored no drawing/project payload.

---

## 10. Documentation maintenance

Updated in this change:

- `README.md` — grounded-assistant row and report list now include CORE-AI-7.
- `ARCHITECTURE.md` §12.2 — Results render reuse, blocking-command scheduling,
  and the explicit-load DEV inspector.
- `TESTING.md` — CORE-AI-7 test/measurement command and evidence summary.
- `CHANGELOG.md` — CORE-AI-7 entry.
- `AGENTS.md` — current-state note and the next-slice boundary.
- `CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md` — this report.
- `snapshots/core_ai_7/README.md` — evidence inventory and sanitization.

Inspected and verified no change required: `BUILD.md` (no build/release change),
`SECURITY.md` (no credential/network/authorization change), `OPERATIONS.md` (no
operational/recovery change), `DEMO.md`, `RELEASING.md`, `GIT_WORKFLOW.md` (no
release/tag/push change). Historical reports were not rewritten; CORE-AI-6R’s
37.9 s observation is preserved as the “before” evidence.

---

## 11. Remaining limitations

- The native after measurement is the **source dev app**, not an installed or
  frozen build.
- The cold Results open still serially executes `review-contract` and three
  status commands on the main thread. Those child processes are read-only and
  short, but they still occupy the main thread; the duplicate-projection cause is
  fixed, not the general blocking-command model.
- The installed product does not show the DEV dimension inspector. It still
  auto-loads one `view-references` projection per materialized contract
  (~0.8–1.2 s on this fixture).
- The DEV dimension inspector now requires an explicit load. This is a deliberate
  DEV-only change; the card, controls and disclaimer are unchanged.
- A repeated identical assistant question may be answered from the in-memory
  answer cache in ~7 ms. That is not evidence of a faster bridge.
- The three pre-existing `verkefni` browser-harness failures and the
  `run_liveness.py: socket` audit issue remain outside this slice.
- No installed/frozen GUI, native Save As, packaging or release verification was
  performed.

---

## 12. Next bounded recommendation

Convert the six read-only projection/status commands
(`read_review_contract`, `read_dimension_annotations`, `read_view_references`,
`run_status`, `visual_status`, `ocr_status`) to `async fn` plus
`tauri::async_runtime::spawn_blocking`, reusing the exact pattern already used by
`ask_review`. That would let the independent cold-open status calls overlap and
would prevent any future read-only projection from queuing the assistant behind
a child process.

This is **not** authorized by this slice and must not be started automatically:
it introduces concurrent read-only bridge children, so it requires an
adversarial review of SQLite read safety, response ordering/generation guards and
CPU contention before implementation.

---

## Verdict

The duplicate projection scheduling defect and the synchronous DEV inspector
render were reproduced, corrected within the existing architecture, and verified
against the same isolated fixture and hardware. The assistant bridge itself was
never the bottleneck.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

This is a builder report, not an independent review, certification or release
approval.
