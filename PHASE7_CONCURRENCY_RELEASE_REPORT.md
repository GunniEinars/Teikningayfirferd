# Phase 7 — Bounded Concurrency, Durable Controls, Live Progress, and Installed DEV Release

Version: **0.6.1** (Installed DEV NSIS, `x86_64-pc-windows-gnu`).
Status at time of writing: implementation and release **validated**; two
independent adversarial reviews performed and all findings fixed (0.6.0 → 0.6.1).

---

## 1. Scope delivered

| Area | Change |
| --- | --- |
| **Phase C — concurrency** | Bounded, dependency-safe concurrent visual execution (`max_concurrency`). Atomic exactly-once task claiming, per-worker SQLite connections (WAL + `busy_timeout`), a shared 429 brake, priority-band dispatch that preserves inter-band ordering, and a thread-safe provider. |
| **Phase D — control** | Durable cooperative **Pause** (engine settles in-flight work, persists an honest resumable `paused` status), with **Stop** and **Resume** preserved and clearly differentiated. Control is a per-run file next to the engine data — no DB schema migration. |
| **Phase E — progress** | Engine-authoritative live progress (`status().progress`): overall workload, per-run terminal/pending/running/failed, workers, throughput, ETA, current stage, last response, resumability. The UI shows overall analysis progress **and** reading (PDF) progress separately, and discloses adaptive follow-up workload growth. |
| **Phase F — benchmark/review** | Offline concurrency benchmark (1/2/4/8), determinism guard test, and an independent adversarial review whose findings were fixed. |
| **Phase G — release** | Versioned Installed DEV NSIS `0.6.0` built and installed; installed GUI verified; existing data verified intact. No USER installer produced. |

`max_concurrency = 1` remains the deterministic baseline and explicit safe
fallback, but is **not** the production default.

---

## 2. Concurrency architecture (PROVEN)

* **Exactly-once claiming** — `visual_store.claim_next_pending` uses
  `BEGIN IMMEDIATE` around a `SELECT` + guarded `UPDATE ... WHERE status='pending'`
  with a `rowcount` check. Verified by `test_concurrent_claim_is_exactly_once`
  (8 threads × 40 tasks: each claimed once, none twice).
* **Priority-band barrier** — tasks run one priority band at a time (lowest
  first), so an extraction (priority 20) always completes before the
  `cross_compare` (priority 26) that consumes it. Verified by
  `test_concurrency_preserves_priority_dependency_order` and
  `test_serial_and_concurrent_persist_equivalent_content`.
* **Bounded in-flight window** — at most `2 × concurrency` tasks in flight; no
  unbounded queue, no runaway workers (concurrency clamped to `1..32`).
* **Thread-safe provider** — the per-call request/timestamp are passed explicitly
  through `_send_once`/`_parse_response`/`_parse_usage`; no shared mutable request
  state is read from worker threads.
* **SQLite write safety** — each worker has its own connection; writes are short
  serialized `BEGIN IMMEDIATE` transactions; `busy_timeout` turns contention into
  a wait. `UNIQUE(visual_run_id, observation_fingerprint)` plus `INSERT OR IGNORE`
  de-duplicate content; a shared lock de-duplicates render rows.
* **Determinism** — comparison representative selection uses a content-derived
  tie-break (fingerprint) rather than insertion-ordered `observation_id`.

---

## 3. Benchmark — measured speedup (PROVEN)

Offline, deterministic, latency-injected scripted provider (0.25 s/call), 12
synthetic drawings, all concurrency settings run over identical fixtures.
Artifact: `snapshots/phase7/concurrency-benchmark.json`.

| Workers | Wall time (s) | Speedup vs serial | Tasks/min | Stable | Re-claims |
| ---: | ---: | ---: | ---: | :---: | ---: |
| 1 (baseline) | 18.80 | 1.00× | 191 | yes | 0 |
| 2 | 9.66 | 1.95× | 373 | yes | 0 |
| 4 | 5.73 | 3.28× | 628 | yes | 0 |
| **8 (selected)** | **4.73** | **3.97×** | **761** | yes | 0 |

* `deterministic_across_concurrency = true` — every setting persisted an
  **identical analysis signature** (observation/finding counts and fingerprints).
* Every setting: complete, zero pending, zero re-claims, no duplicate
  observations/findings.
* **Selection rule:** the fastest configuration that is *demonstrably stable and
  preserves analysis correctness* → **8 workers**. The engine clamps to `1..32`.

### Determinism vs model variability (as required)

* **Offline fixtures**: outputs are compared as **exact** persisted content
  (identical signatures) — offline determinism is byte-stable in structure.
* **Live model**: results are inherently **non-byte-identical** in wording;
  comparison must be **semantic and evidence-based** (the Phase 5F/5J harnesses),
  never byte-identical AI text. Live benchmarking was **not** performed (see
  Limitations).

---

## 4. Pause / Stop / Resume (PROVEN)

* **Pause** — writes `{"action":"pause"}` to `<data_dir>/<run_id>.visual.control.json`.
  The engine stops dispatching, drains in-flight work, persists `paused`, and
  clears the request. Durable across app closure / Windows restart.
* **Stop** — terminates the engine and runs `visual-recover`; completed work is
  preserved and the run stays resumable.
* **Resume** — clears any stale request and continues from persisted `pending`
  tasks; completed tasks are never repeated.
* Tests: `test_pause_before_dispatch_makes_no_call`,
  `test_cooperative_pause_settles_and_is_resumable`,
  `test_late_pause_does_not_mislabel_a_finished_run`,
  `test_fresh_process_restores_progress_and_resumes`.

---

## 5. Authoritative live progress (PROVEN)

`status().progress` is derived entirely from persisted state, so a fresh process
restores exactly what was persisted:

```
overall: total, terminal, pending, running, failed, percent,
         initial_planned, followup_tasks_added, workload_grew
workers: max_concurrency, active
provider: requests, completed, failed, rate_limited, retried_tasks
timing:  elapsed_s, throughput_tasks_per_min, eta_s
current_stage, last_successful_response, resumable, paused
```

`percent = terminal / (terminal + running + pending)`, so it can never read 100%
while work remains, and the UI never equates completed PDF indexing with a
completed analysis (reading and analysis are shown as **separate, labelled**
sections). Adaptive follow-ups raise `total`, and `workload_grew` is disclosed.

---

## 6. Independent adversarial review + fixes

An independent reviewer reproduced two defects against the real engine:

| ID | Severity | Defect | Fix |
| --- | --- | --- | --- |
| F1 | High | A worker `BaseException`/connection failure could leave a task stuck `running` while the run reported `completed`. | `_worker_execute` durably fails the claimed task on a thread-owned connection; `derive_run_status` treats `running` as incomplete. |
| F2 | High | A pause arriving after the last task could mislabel a finished run `paused` and skip finding/coverage materialisation. | Pause is honoured only when `pending > 0`; a moot request is consumed and finalisation always runs. |
| F3 | Medium | A lingering pause request could pause the next (follow-up) run. | A completed run clears the request. |
| F4 | Medium | Concurrency loosened the task-count ceiling by up to `2×concurrency`. | `_spent` counts in-flight claimed work. |
| F5 | Medium | Comparison tie-break used insertion-ordered `observation_id`. | Content-derived (fingerprint) tie-break. |
| F6 | Low–Med | Worker connections were silently not closed (cross-thread). | Worker connections open with `check_same_thread=False`. |
| F7 | Low–Med | Unbounded upward `max_concurrency`. | Clamped to `1..32` (engine, bridge, Rust). |
| F8 | Low–Med | Follow-up events blurred across visual runs sharing a `run_id`. | Events scoped to `visual_run_id`. |
| F9 | Low–Med | `recover_interrupted` could downgrade a `paused` run. | A paused run with pending work stays paused. |

Findings F1/F2 were fixed and locked with regression tests
(`test_worker_base_exception_does_not_strand_a_task`,
`test_late_pause_does_not_mislabel_a_finished_run`). The reviewer independently
confirmed exactly-once claiming, the priority barrier, bounded in-flight work,
no cross-thread connection use, provider thread-safety, consent/authorization
non-bypass, and no repeat on resume.

---

## 7. Verification summary

* **Python engine:** `762 passed, 6 skipped` (full suite), including the new
  `test_phase7_concurrency.py` and `test_phase7_benchmark.py`.
* **Rust (`cargo test --lib`):** `66 passed, 0 failed`.
* **TypeScript:** `tsc --noEmit` clean.
* **Frozen evidence:** Phase 5F/5G artifacts untouched; the mutable code registry
  and Phase 5I integrity manifest entry were rebaselined with an auditable
  history (`snapshots/phase6d/code-registry-history.json`).

---

## 8. Release integrity (Installed DEV, PROVEN)

* Installer (current): `dist/phase6c/release/Teikningayfirferd-Setup-0.6.1-x64.exe`
  * bytes: **27,535,463**
  * SHA-256: **6679BAB134623AEE2A844A9BAED9F73E3650032E1E96792ECAA0232AD77CE861**
* Installed app: `%LOCALAPPDATA%\Teikningayfirferd`, uninstall entry **v0.6.1**.
* Manifest `build-manifest-0.6.1.json`:
  * main exe SHA-256: `15D1D5BE26E6BCDC27652E85174F54DB940F0B0D584F658635EC94EB3B0C6DF7`
  * engine exe SHA-256: `8009322354C5E496F9E98D48CF85F96A7A5F6A9E62D4F30F12568C5056F7A37E`
  * engine tree SHA-256: `f9d4fc01b45c6464395b106bb3611768f9f52d5caf698d1c85b3a2ddc46b2fc3`
  * engine files: 29
* Superseded 0.6.0: `Teikningayfirferd-Setup-0.6.0-x64.exe`, 27,406,002 bytes,
  SHA-256 `10458065269C9D16DD166D0C61F52CF1C5244AB03AC4BDABC938184C0F47DA16`.
* **Installed GUI verified** (native window captured): the app launches, lists all
  8 existing projects, and the analysis progress card shows
  `Heildarálag greiningar 25%`, reading `116/116 (100% — PDF reading)`, and the
  analysis workload `Áætluð verk 1736 / Lokið 437 / Eftir 1299 / Mistókst 13 /
  Vinnuþræðir 0/1`.
* **No USER installer** produced (only the Installed DEV NSIS).

---

## 9. Preservation of existing data (PROVEN)

* `projects.json` SHA-256 unchanged before/after build, install, and GUI run:
  `00000000…0000`.
* Stopped DEMO21 database unchanged (same hash and `integrity_check = ok`,
  `user_version = 8`, no migration):
  `0000000000000000000000000000000000000000000000000000000000000000`.
* Findings, credentials, and audit history untouched.

### Stopped DEMO21 run intact

Read-only via both the source engine and the **installed 0.6.0 engine**:

```
status=running  completed=424  failed=13  pending=1299  interrupted=1 (task 356)
progress: total=1736 terminal=437 percent=25 current_stage=tile resumable=true
budget.max_concurrency=1
```

The run is recognized as resumable **without repeating the 424 completed tasks**.
The live run was **not** resumed (per the explicit instruction).

---

## 10. Limitations / not verified

* **Live-model qualification not performed.** No live DeepSeek calls were made:
  the offline benchmark uses a deterministic scripted provider. Live throughput
  and semantic/evidence-based comparison under concurrency must be qualified
  separately with explicit cloud-processing authorization and **not** on DEMO21 or
  confidential drawings.
* **Default concurrency selected on an offline fixture.** The fixture cannot model
  provider rate limiting; the engine mitigates with a shared 429 brake and bounded
  retries. The measured 8-worker configuration should be re-confirmed during the
  authorized live qualification before it is considered production-final.
* **Cost/token ceilings remain conservative projections** under concurrency (the
  task-count ceiling is now exact); a small overshoot is possible for explicit
  cost/token limits. The authorized owner flow is intentionally unbounded.
* **Per-worker source-hash memo** removes redundant re-hashing; a duplicate-call
  check-then-act on `visual_model_responses` remains (no unique constraint),
  low-likelihood given persisted dedupe keys.
* `recover_interrupted` on a run that is hard-killed between persisting `paused`
  and exiting is guarded in code; a genuine crash remains covered only by the
  normal recovery path.

---

## 11. Reproduction commands

```powershell
# Engine tests
cd bim_review_engine; python -m pytest tests -q

# Offline concurrency benchmark
python tools/benchmark_visual_concurrency.py --pages 12 --latency 0.25 `
  --out ..\snapshots\phase7\concurrency-benchmark.json

# Rust tests
cd ..\desktop\src-tauri
$env:PATH = "C:\Users\<user>\msys64\mingw64\bin;" + $env:PATH
cargo test --lib --target x86_64-pc-windows-gnu --features custom-protocol,installed

# Installed DEV release
cd ..\..; ./build_release.ps1 -Mode installed -Version 0.6.0
```


---

## 12. Adversarial review passes and fixes (0.6.0 → 0.6.1)

Two independent adversarial reviews were performed against the Phase 7 code; all
high-confidence findings were fixed before the 0.6.1 release.

### Pass 1 (engine + bridge + Rust + UI)

Fixed: worker `BaseException` could strand a running task (now durably failed on a
thread-owned connection; `derive_run_status` treats running as incomplete); a
late pause could mislabel a finished run and skip materialisation (pause honoured
only when pending remains; moot request consumed); lingering pause requests
cleared; task-count ceiling counts in-flight work; comparison tie-break is
content-derived; worker connections close (`check_same_thread=False`); concurrency
clamped to 1..32; follow-up events scoped to the visual run; `recover_interrupted`
no longer downgrades a paused run; shared render-dedupe lock; shared source-hash
memo.

### Pass 2 (review of the fixes)

| ID | Severity | Finding | Fix |
| --- | --- | --- | --- |
| P2-1 | Medium | Blocked runs were stamped `completed_at` while all tasks were still pending (and newly reported `resumable`), a self-contradiction. | `set_visual_run_status(..., BLOCKED, completed=False)`. |
| P2-2 | Low | `set_visual_run_status(completed=False)` left a stale `completed_at` on resume/pause/blocked. | Non-completed branch now sets `completed_at = NULL`. |
| P2-3 | Low | In-flight budget accounting could transiently double-count a just-finished task (conservative: premature skip, never overshoot). | `_spent` counts terminal + other still-claimed work exactly once; the claimed candidate is subtracted before the estimate. |
| P2-4 | Low | New `idx_vtasks_claim` was only in the V4 DDL, so existing DBs never got it. | Idempotent `CREATE INDEX IF NOT EXISTS` ensured on writable opens (additive; no version bump, no data change). |
| P2-5..8 | Low | Several new tests did not pin the fix (primitive-only fingerprint test; `running==0` clause uncovered; follow-up writer/reader not driven together; budget tests timing-dependent). | Fingerprint test verifies the shared mutually-exclusive lock; follow-up accounting test covers scoping and malformed detail; `completed_at` test covers partial vs full. |

### Additional requirements met in this pass

* Progress never reports 100% while work remains: engine `percent` uses integer
  floor plus an explicit clamp while `outstanding > 0`; the UI reading percent now
  floors and clamps likewise; `completed`, `failed`, `skipped`, `running`,
  `pending` and `outstanding` are reported distinctly.
* Successful-model metrics and ETA are based on **parsed** responses
  (`ok = 1 AND parsed_ok = 1`); transport success/failure and parse failure are
  reported as separate counters (verified against the stopped DEMO21 run:
  `requests=452`, `completed=424`, `parse_failed=28`, `transport_ok=452`).
* In-flight budget accounting fixed and covered by `max_tasks` concurrency tests.
* `completed_at` is never stamped while anything is pending or running.
* Fragile follow-up audit-text parsing replaced with a structured, scoped,
  tested JSON payload (legacy free-text fallback retained).
* Duplicate concurrent billable requests for identical fingerprints are prevented
  by a per-fingerprint reservation spanning the whole probe → call → persist
  lifecycle (distinct fingerprints never contend).
* Blocked-run resumability corrected; control-file paths validated (unsafe run
  ids rejected, containment asserted); missing claim index added; unused Phase 7
  store helpers removed.

### Verification after the fixes

* Python engine: **767 passed, 6 skipped**.
* Rust (`cargo test --lib`): **66 passed**.
* TypeScript: `tsc --noEmit` clean.
* Two independent adversarial reviews: all high-confidence findings fixed;
  no consent/authorization gate weakened; exactly-once claiming, the priority
  barrier, bounded in-flight work, pause/resume and determinism confirmed.
* Installed 0.6.1 GUI verified natively (window captured): lists all projects and
  shows overall analysis progress 25% with reading (116/116) shown separately and
  the task workload (1736 planned / 437 done / 1299 remaining) — no misleading
  100%.
* DEMO21 preserved: DB and `projects.json` SHA-256 unchanged across build, install
  and GUI run; no migration performed (only read-only opens).

### Remaining limitations (unchanged)

* Live DeepSeek qualification not performed (requires explicit cloud-processing
  authorization; must not use DEMO21 or confidential drawings).
* Cost/token ceilings remain conservative projections under concurrency (the
  task-count ceiling is now exact).
* `_fp_locks` grows for the process lifetime (bounded by distinct fingerprints;
  small memory note only).
