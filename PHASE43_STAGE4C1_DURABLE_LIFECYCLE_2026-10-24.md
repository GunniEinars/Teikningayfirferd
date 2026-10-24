# PHASE 43 — STAGE 4C-1: durable V2 pause, resume, recovery and truthful progress

**Date:** 2026-10-24
**Status:** IMPLEMENTED — LOCAL, UNRELEASED
**Classification:** `STAGE 4C-1 IMPLEMENTATION PASSED — READY FOR INDEPENDENT REVIEW`
**Authorization:** Project-owner bounded authorization for Stage 4C-1 (V2 operational
reliability only; no performance optimization, no additional provider concurrency).

This report records the Stage 4C-1 implementation. It is **not** an independent
review, a release, a production certification, or a claim of installed-GUI
acceptance. The project owner accepted the separate Stage 4B-2R independent review
result (implementation `e7d7d79`, documentation successor `ca7903f2`) as sufficient
for the authorized 4B-2R scope only; that acceptance is recorded separately below
and is **not** a personal signature, external approval, or release certificate.

---

## 1. Baseline and pre-edit recovery checkpoint

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (verified with `git rev-parse --show-toplevel`) |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD at start / accepted docs successor | `ca7903f200210b0d76f020475ed0dc70e306afa6` |
| Accepted 4B-2R implementation | `e7d7d790067e4de19ce63f602066ca46227f5fe1` (verified ancestor of HEAD) |
| Working tree at start | clean |
| Checkpoint directory | `dist\recovery\stage4c1-pre-edit-20261024-084304\` (git-ignored, durable) |
| `repo-all-refs.bundle` SHA-256 | `5A3B78006C2AAF663153F043CE9EA485FB7670F795D89ED3C1EFD77FB8A301F8` |
| `source-HEAD-ca7903f.zip` SHA-256 | `31AE2480BE186D7541762D3BBEC216D46AB97BDB8B87AF10DA8D9D91431AA2D1` |
| Baseline notes | `BASELINE.txt` (branch, HEAD, ancestry, installer hashes) |

Preserved untouched: accepted 4B-2R source and reports, the existing recovery
archives under `dist/`, and the installed/accepted artifacts. Installer hashes
recorded in the checkpoint: 0.7.8 `C019278E…F9F9`, 0.7.9 `CB98E2EC…403C`.

No production project database, installed data root, SLN21/customer collection,
credential, secret, provider endpoint or paused user run was accessed.

**Local commit provenance (not pushed, not tagged, not released):**

| Commit | Purpose |
|---|---|
| `7f6d66d` | bounded Stage 4C-1 implementation and tests |
| `f7de442` | Stage 4C-1 documentation successor |
| `e4b8fbf` | encoding-preservation correction (changelog/phase report/runtime docstrings; no logic change) |
| `6ed0573` | local commit-provenance record |
| `d1f2060` | changelog owner-acceptance placement correction (no code change) |

The cumulative diff from `ca7903f` is the source of truth for review. The
CHANGELOG diff is additive; the encoding fix restores historical bytes rather than
rewriting them.

---

## 2. Mandatory feasibility gate — findings against current source

The Stage 4A observations were re-verified against `ca7903f2`; later commits had
already added durable V2 lifecycle code that the Stage 4A baseline lacked.

| Gate | Question | Finding |
|---|---|---|
| A | Durable, uniquely identifiable jobs/tasks? | **YES.** `v2_orchestration_runs` + `v2_requirement_results`, keyed by `(run_id, requirement_id, plan_digest)`; `V2DurableRun` is the single ledger. |
| B | Stop scheduling new work while an in-flight task finishes safely? | **PARTIAL → COMPLETED.** A run-level `paused` flag and a per-run control file existed, but the V2 pass never read either. Stage 4C-1 wires the existing `AnalysisControl` file and a `threading.Event`-shaped adapter into the existing orchestrator/renderer/dispatch checkpoints. No new scheduler or watcher. |
| C | Reuse completed tasks after process restart? | **PARTIAL → COMPLETED.** Provider results were already reused by request fingerprint. Deterministic specialist results were only *re-committed* idempotently, not reused. Stage 4C-1 persists the full deterministic result + plan fingerprint and reuses it without re-execution. |
| D | Address the correct V2 job without V1/collection confusion? | **YES.** Desktop → bridge → engine all use the project `run_id` and data dir; recovery/status now verify the persisted analysis mode. |
| E | Transactionally consistent checkpoints? | **YES.** Each claim/commit and the run-state transition are single SQLite transactions. |
| F | Distinguish completed / pending / uncertain in-flight external requests? | **NO → COMPLETED.** A crash during a provider call previously left no durable trace, so a resume could re-send a possibly billed request. Stage 4C-1 persists the request intent *before* dispatch; recovery marks a surviving `running` provider row `uncertain` and dispatch never replays it automatically. |
| G | Can the UI represent actual execution state? | **NO → COMPLETED (smallest safe correction).** V2 had a durable status command but the shell polled only `visual-status`. That command is now mode-aware and projects the durable V2 ledger into the existing `VisualProgress` shape; no UI redesign and no second poller. |
| H | Consent and budget preserved across pause/resume? | **YES.** Pause/resume never changes the recorded consent, source binding or request ceiling; a resume re-validates the source snapshot before any dispatch. |

**Gate verdict: PASSED.** No schema redesign, destructive migration, second job
framework, second source of truth or new provider path was required. The existing
V2 controller, durable ledger, orchestrator, control file and provider boundary
were extended.

---

## 3. Implemented behaviour

### 3.1 Pause (cooperative, durable, per run)

- `AnalysisControl.for_run(data_dir, run_id)` (the existing V1 control channel) is
  now read by the V2 pass at safe checkpoints: task start, dependency wave,
  rendering start, before dispatch, and between provider regions.
- A request observed while a pass is live persists `pausing` **immediately**, then
  `paused` only after the in-flight deterministic task/provider call has reached
  its safe checkpoint. The UI reads the persisted state, not an optimistic button.
- No new deterministic task, render or provider request starts after the observed
  boundary. An in-flight provider call is never killed mid-write; it reaches its
  normal result commit.
- Backlog tasks that never started are re-queued `pending`, not cancelled.
- A late pause request after all work has settled is consumed without relabelling
  a finished engineering result as paused.
- A finished (`completed`/`insufficient`/`error`) or cancelled run refuses Pause
  and Stop; those are outcomes, not operational states.
- Pause never implies completion, failure or cancellation.

### 3.2 Resume and committed-work reuse

- A plain Start never silently continues a paused/stopped/interrupted run: the
  engine refuses with an explicit "choose Resume" error. The desktop Resume passes
  `resume=True`, which is validated against the durable run and the live source.
- Resume reuses committed **provider** results by request fingerprint (existing)
  and committed **deterministic** results by the full plan fingerprint. The latter
  includes the canonical evidence state, so after model evidence is materialized
  the reassessment is re-derived rather than reusing stale pre-materialization
  results.
- Reused results carry their contradictions into synthesis; content fingerprints
  are unchanged by reuse (proven in tests).
- Completed findings, review events and review decisions are preserved; finding
  materialization remains idempotent.
- A changed source collection changes the source snapshot and fails closed with
  "source evidence changed" before any provider work.
- An incompatible lifecycle version is refused by the ledger.
- A terminally cancelled run can never be resumed.

### 3.3 Uncertain external requests (crash boundary)

- `V2DurableRun.begin_provider_attempt()` persists the request intent (`running`)
  **before** the provider call; a successful commit removes one attempt, a failed
  attempt stays counted, so `SUM(attempts) + COUNT(completed)` remains an exact
  cumulative request count (a prior failure is never erased by a later success).
- Recovery (`recover()` / `recover_interrupted` / `visual-recover`) converts a
  surviving `running` provider row to `uncertain` with an explicit reason. It is
  never counted as completed, and `dispatch_provider_requests` returns an explicit
  `uncertain_external_request` outcome without calling the provider.
- The run settles `insufficient` while an uncertain request exists; progress is
  capped below 100% and the shell shows an "uncertain request" warning.
- The only retry path is the explicit operator decision
  `v2-dev-control --action release-uncertain --reason …`, which converts the rows
  to retryable `failed` and records a `v2_uncertain_released` audit event. No UI
  button is added in this slice.
- Provider-side exactly-once billing is **not** claimed; the uncertainty is made
  visible instead.

### 3.4 Truthful progress and status

`V2DurableRun.progress()` and `v2_progress_view()` derive everything from persisted
rows:

- total / completed / failed / blocked / deferred(skipped) / running / pending /
  cancelled / uncertain / outstanding;
- 100% only for a settled `completed` run with no outstanding task (all tasks done
  in a paused/insufficient run is capped at 99%);
- provider known/completed/failed/uncertain counts, never a reset counter;
- last persisted activity;
- `paused`, `pausing`, `stopped`, `resumable` and the durable run status;
- no fabricated ETA or throughput (the ledger does not record enough per-task
  timing for an honest estimate).

`visual-status` detects a V2 run by its recorded analysis mode and returns this
projection read-only (no schema creation, no migration). The existing desktop
poller, progress card and stage list consume it; small additions show `pausing`,
`stopped`, `insufficient` and `uncertain` truthfully.

### 3.5 Stop, cancel and process isolation

- **Pause** preserves work for normal continuation.
- **Stop** is the shell's process kill: Windows job-object cleanup terminates only
  the engine child owned by that job. The shell then calls `visual-recover`; for a
  V2 run it passes `--analysis-mode v2_engineering`, so recovery touches only the
  V2 ledger. Deterministic in-flight rows become `pending`; provider in-flight rows
  become `uncertain`.
- **Crash** is detected on the next Resume/Recovery: `running` rows are recovered
  (deterministic pending, provider uncertain) and the run becomes `stopped`
  (resumable), never `completed`.
- **Cancel** is the explicit terminal abandon (`cancel()`); all unfinished rows
  become `cancelled` and the run can never be resumed or committed.
- No host-wide process-name termination and no change to the existing job-object
  protections.

### 3.6 Consent and cost

- The content-bound consent/authorization is unchanged and is re-verified in the
  engine before any render/transmission.
- A pause does not revoke or extend consent; a resume with changed source bytes is
  refused.
- Request ceilings and accounting are preserved; the `uncertain` state counts as a
  prior attempt and does not reset the counter.
- No live provider call was made in this stage.

---

## 4. Changed files

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/v2_durable.py` | `pausing`/`paused` semantics, terminal-refusal guards, crash recovery split (deterministic → pending, provider → uncertain), pre-dispatch attempt intent, attempt accounting, explicit uncertain release, progress projection, read-only schema option, persisted full result/contradictions for reuse. |
| `bim_review_engine/bim_engine/orchestrator.py` | `execute_specialists`/`run_from_plan` accept committed-result reuse keyed by the caller's plan identity; contradictions are preserved per requirement; reuse telemetry is not part of the content identity. |
| `bim_review_engine/bim_engine/v2_provider_integration.py` | `OUTCOME_UNCERTAIN`; pre-dispatch intent; no auto-replay; no double-counted attempts; report field. |
| `bim_review_engine/bim_engine/v2_dev_runtime.py` | Cooperative pause adapter, explicit resume gate, safe checkpoints, deterministic reuse, truthful paused report fields, read-only `v2_progress_view`, lifecycle helpers usable by the installed runtime, `release-uncertain`, rounds resume. |
| `desktop/bridge/bim_bridge.py` | Mode-aware `visual-status`, V2-aware `visual-recover --analysis-mode`, production-capable lifecycle commands (still data-root authorized), paused envelope, explicit refusals. |
| `desktop/src-tauri/src/jobs.rs` | Recovery asserts the started analysis mode; `uncertain`/`blocked`/`deferred` never classify as complete; tests. |
| `desktop/src/types.ts`, `desktop/src/views/verkefni.ts`, `desktop/src/i18n.ts` | Optional uncertain/pausing progress fields, truthful stage labels and warnings, no redesign; installed-V2 Pause remains hidden pending independent acceptance. |
| `bim_review_engine/tests/test_v2_stage4c1_lifecycle.py` | New 17-test Stage 4C-1 acceptance suite. |
| `bim_review_engine/tools/v2_stage4c1_crash.py` | Real-process crash/restart helper (in-flight intent; inspect). |
| Existing V2 tests | Updated only where the Stage 4C-1 semantics deliberately changed (finished runs are not relabelled paused/stopped; recovery is an explicit resume; rounds opt in). |
| `bim_review_engine/tools/phase116_rehearsal.py` | Passes `resume=True` for the explicit multi-round continuation after a cancellation probe. |

No schema column/table, migration, `INDEX_RULE_VERSION`, `V2_DURABLE_VERSION`,
`ORCHESTRATOR_VERSION`, skill version, OCR flag or provider model/prompt version
changed. Payloads are additive JSON fields; older rows remain readable and are
simply not reused.

---

## 5. Synthetic acceptance matrix

Reproducible isolated synthetic fixtures; no live provider, no real collection.

| # | Case | Evidence |
|---|---|---|
| 1 | Start and persisted task counts | `test_start_persists_the_task_plan_and_truthful_counts` |
| 2 | Pause while pending tasks remain | `test_pause_before_work_persists_paused_and_dispatches_nothing` |
| 3 | Pause while a worker is active | `test_pause_during_dispatch_stops_further_work_and_resume_never_duplicates` |
| 4 | No new dispatch after the boundary | same test (exactly one provider call) |
| 5 | Resume and complete the original job | tests 2/3 |
| 6 | Restart the process while paused, then recover | `test_paused_checkpoint_survives_a_process_restart_then_recovers` (subprocess inspect) |
| 7 | Crash at a safe checkpoint | existing `test_v2_phase7_lifecycle_restart` (real subprocess) + `test_v2_stage4c1_lifecycle` |
| 8 | Crash after dispatch before response persistence | `test_uncertain_request_is_not_replayed_automatically` (real process `os._exit`) |
| 9 | Recover without duplicating completed tasks | case 8 + `test_resume_reuses_committed_deterministic_results` + existing restart test |
| 10 | Repeat pause/resume multiple times | `test_repeated_pause_resume_keeps_progress_monotonic` |
| 11 | Cancel one job without affecting another | `test_cancel_of_one_run_does_not_affect_another` (same DB, two run ids) |
| 12 | Reject wrong job/run identity | `test_wrong_run_identity_and_incompatible_checkpoint_are_refused` |
| 13 | Reject changed source collection | `test_changed_source_collection_is_refused_on_resume` |
| 14 | Reject incompatible checkpoint version | same as 12 (`lifecycle_version="0.0.1"`) |
| 15 | Preserve findings and review decisions | `test_findings_and_review_decisions_survive_resume` |
| 16 | Provider/cost counters do not falsely reset | `test_failed_attempts_are_not_erased_by_a_successful_retry`, case 8 |
| 17 | No provider call without content-bound consent | `test_a_declared_live_provider_without_authorization_is_refused` + existing live-boundary tests |
| 18 | Failed/skipped/pending never shown completed | tests 2, 8; progress projection |
| 19 | True final completion reaches 100% | `test_progress_reaches_100_only_when_the_run_is_completed` |
| 20 | V1 / accepted V2 behaviour retained | full Python, Rust and desktop regression suites (below) |

The real-process boundary test reopens the same persistent SQLite file in the test
process after a subprocess hard-exit; the pause-restart test reads the checkpoint
in a separate process. Neither relies on in-memory mocks.

### Unverified boundary (stated, not hidden)

- Deterministic reuse is exercised end-to-end on synthetic fixtures. It is **not**
  measured on a 44- or 116-PDF collection, and this stage makes no scale claim.
- The exact billing outcome of a real provider request interrupted mid-flight
  cannot be observed without a live provider; the code represents it as
  `uncertain`, and the synthetic acceptance proves only that it is not replayed
  automatically.
- The installed GUI was not launched for this stage; runtime claims are the
  built/native test suites and bridge subprocess contracts.

---

## 6. Verification results

| Suite | Result |
|---|---|
| New Stage 4C-1 suite | **17 passed** |
| Targeted V2 lifecycle/durable/provider/bridge/orchestrator set | **95 passed** |
| Full Python suite (`python -m pytest tests -q`) | **2141 passed, 12 skipped** |
| Rust/Tauri (`cargo test`, MinGW) | **156 passed + 3 integration passed; 1 ignored** |
| Desktop typecheck | passed |
| Desktop layout contract | **99/99 checks passed** |
| Desktop analysis / analysis-copy / localization | passed |
| Packaging guards (workspace paths, release publish, qualification, toolchain) | all scenarios passed (one symlink scenario skipped by host policy) |

### Measured synthetic overhead (single-threaded, isolated fixture)

| Metric | Value |
|---|---|
| Pause settle (request → persisted `paused`, deterministic phase) | **≈ 24–52 ms** (observed across synthetic runs) |
| Resume overhead (pause → final completion) | **≈ 23–38 ms** (observed across synthetic runs) |
| Duplicated deterministic work after resume | **0** (5/5 committed results reused) |
| Content fingerprint across resume | identical |

These are synthetic fixture timings, not a production performance claim. The
additional durable write is one full deterministic-result payload per completed
requirement (plus its contradictions) and one provider-intent row per external
request; no extra transaction is introduced for pause beyond the state transition.

---

## 7. Known limitations and remaining operational risks

1. **Installed V2 Pause control remains hidden** in this slice: the engine honours
   the request and the development shell exposes the control, but enabling the
   installed button is deferred to the independent acceptance/release decision.
   This is deliberate under the stage's development-activation rule.
2. **Uncertain requests have no UI retry action.** They are visible and counted;
   releasing them for a retry is an explicit CLI/dev decision
   (`v2-dev-control --action release-uncertain`). A future authorized UI decision
   is required before offering this to an operator.
3. **Single-owner assumption.** Recovery/resume assumes the shell owns the run and
   that Windows job-object cleanup has terminated any orphan engine child. Two
   desktop instances pointing at the same data root are not coordinated by this
   change; resuming a run that is live in another instance would be unsafe.
4. **Crash detection is explicit.** A run left `running` by a crash is presented as
   resumable; the operator's Resume performs recovery. There is no automatic
   startup sweep.
5. **Reuse is conservative.** A plan-fingerprint change (for example after model
   evidence is materialized) deliberately re-derives deterministic work; this is
   correctness, not redundant work.
6. **No real-collection, live-provider or installed-GUI validation** in this
   stage. No exactly-once provider claim is made.
7. **Progress is task-scoped.** A run whose tasks are all complete but whose
   engineering questions remain open is `insufficient` and capped below 100%; the
   UI shows partial coverage, not a completion.

### Remaining performance work (explicitly not authorized in this slice)

- No additional provider concurrency or worker-count change was introduced.
- The full deterministic-result payload is persisted once per completed
  requirement so a resume can avoid re-execution; the disk/write cost of that
  payload on a real 44/116-sheet collection is **not measured** here.
- A resume after materialized evidence intentionally re-derives deterministic work
  (correctness over reuse), so the achievable reuse ratio depends on where the
  interruption occurred.
- Real-scale pause latency, SQLite contention under the installed shell and
  long-run WAL growth remain to be measured in a separately authorized
  qualification slice.

---

## 8. State-safety confirmation

Unchanged and untouched:

- installed MAIN 0.7.8 and accepted offline installer 0.7.9;
- `%LOCALAPPDATA%\Teikningayfirferd` and any production/registered project database;
- the paused 116-sheet `DEMO21` run and the stopped historical `DEMO21`
  (`prj-1111111111111111`);
- SLN21/real customer collections;
- OCR (default OFF), native dimension comparison (default OFF), content-bound cloud
  consent, credentials/secrets, provider endpoints;
- no push, merge, package, install, release or tag in this stage.

All verification used disposable synthetic fixtures and temporary data directories.

---

## 9. Independent acceptance readiness

The implementation and documentation are ready for an **independent adversarial
review**. This report is a builder's report: it does not certify its own work.
Review should focus on:

- the pre-dispatch intent/accounting invariants and the no-auto-replay policy;
- pause boundary races and terminal-state labelling;
- reuse identity (plan fingerprint vs source snapshot) and contradiction handling;
- V1/V2 mode separation in status/recovery;
- progress truthfulness for uncertain/partial runs;
- the installed-V2 activation decision (deliberately not taken here).

**Final classification:** `STAGE 4C-1 IMPLEMENTATION PASSED — READY FOR INDEPENDENT REVIEW`



---

## 10. Additive correction — 2026-10-24 (Stage 4C-1R)

This historical report is preserved unchanged above. The independent adversarial
acceptance review of Stage 4C-1 **FAILED** on confirmed safety/correctness defects
(provider timeout silently retried, pause/dispatch race, non-atomic run-wide
uncertain release, terminal cancel overwriting a completed run, cumulative
accounting reset after a reuse-only resume, and untruthful completed/workload/
retry projections). The project owner authorized only the bounded **Stage 4C-1R**
remediation, recorded in `PHASE44_STAGE4C1R_REMEDIATION_2026-10-24.md`.

The Stage 4C-1 implementation above is therefore **not** the current safety
contract. In particular, the statements in §3.3 that a retry is "the only retry
path" and in §3.4 that `terminal` is a general terminal count are superseded by
the request-scoped release and completed-only projection in Stage 4C-1R. The
architecture, durable ledger and pause/resume design were retained and corrected,
not rebuilt.
