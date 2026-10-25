# Stage 4C-2 — performance profiling and bounded concurrent V2 worker pilot (2026-10-25)

**Status:** implemented in source, tested on synthetic data, **unreleased**, not pushed,
not installed. The new concurrency is **OFF by default** and cannot be activated by the
installed desktop shell.

**Original classification (superseded by the independent review):**
`STAGE 4C-2 WORKER PILOT PASSED — READY FOR INDEPENDENT REVIEW`.

**Current status (2026-10-25).** The independent Stage 4C-2 adversarial acceptance review
returned **`STAGE 4C-2 INDEPENDENT TECHNICAL REVIEW PARTIAL — SPECIFIC ISSUE REMAINS`**.
It verified the core engineering, provider-ceiling, evidence, Pause/Resume, crash-recovery,
SQLite and synthetic-performance gates, and separately reproduced the synthetic speed-up.
Three specific items remained: inconsistent benchmark provenance in the summary
documentation, an explicit worker count of `0` being coerced to `1`, and the undocumented
live request-ceiling scan cost. The bounded Stage 4C-2A correction addresses exactly those
three items (§10). Stage 4C-2A is also unreleased, not pushed and not a new concurrency
slice.


**Owner authorization.** The project owner recorded the independent technical verdict
`STAGE 4C-1 FINAL INDEPENDENT TECHNICAL REVIEW PASSED` for reviewed HEAD
`695de81093fa520661a2f66b57e0a8741c508ee9` / tree
`3181e761d0174d99d3934a5368a90da970fee4c1`, and authorized Stage 4C-2 as a bounded
development task (measure first; implement only a safe, beneficial pilot; no scheduler
replacement, no schema migration, no push/release). This record is a technical acceptance
of a bounded source-development scope only. It is not human certification, an installed
release, or authorization to resume historical customer runs.

## 1. Protected baseline and recovery checkpoint

Verified before any edit:

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| HEAD | `695de81093fa520661a2f66b57e0a8741c508ee9` |
| Tree | `3181e761d0174d99d3934a5368a90da970fee4c1` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Worktree | clean, 0 modified/untracked |
| Tracked files | 651 |

Durable recovery checkpoint (git-ignored, complete history + worktree manifest + source
archive):

`dist/recovery/stage4c2-pre-edit-20261024-235954/`

| File | SHA-256 |
|---|---|
| `repo-all-refs.bundle` (31,196,169 bytes; `git bundle verify`: complete) | `502F9A4EF0D58E7B011B403046F8E16BCAAE6F7BA7DAF9C10034CB8C782A685D` |
| `source-HEAD-695de81.zip` (31,044,304 bytes) | `A4DC3BF0E3731DE6314698136641F6263D8DEC70CCC9046EC991954A513A9AFA` |
| `worktree-sha1-manifest.txt` (651 files) | `8550E63A316D9FFCA952384173C852068B90705DF2866D72890B04A3E9A39642` |
| `BASELINE.txt` | `122D1A94C7308158738288039AD267A78BAA095E06FEE2C44F284927D627B4C1` |

The accepted source was also extracted from that archive and used as the **actual
pre-change sequential baseline** for the benchmark (no repository checkout or rewrite).

## 2. Phase A — what was measured, and how

The harness is `bim_review_engine/tools/benchmark_stage4c2.py`. It:

- builds deterministic synthetic PDF collections of **8, 24 and 48** files (half native,
  half scanned twin; cross-drawing edges; a shared 5000 band on every pair; every fourth
  pair is an equal-value negative control; every eighth native sheet is dimension-dense);
- ingests them through the **production** discovery/extraction/index path (timed
  separately: discovery, extraction, indexing);
- clones the prepared SQLite run database (SQLite backup API, including WAL) so **every
  worker count runs the same run id, pages, edges and evidence**;
- measures the V2 pass in its own subprocess with a deterministic scripted provider and
  an **artificial** 120 ms latency per call (24 provider reads at 48 files);
- records the runtime's own `timings_ms` (plan, durable plan, deterministic orchestration,
  durable mirror, render, provider dispatch, reassessment), the review-contract
  materialisation time, process CPU time, peak working set, provider image volume, SQLite
  transaction/lock counters (opt-in `bim_engine/performance.py`), provider calls,
  distinct request fingerprints, retry rows, findings and content fingerprint;
- runs the **accepted 695de810 source** with the same harness and fixture in `--baseline`
  mode for the sequential comparison.

Five repetitions per (size, worker) scenario; medians are reported. The 120 ms latency is
**synthetic** and must never be presented as real DeepSeek throughput. No real provider,
credential, installed data, customer drawing or production database was touched.

### 2.1 Baseline bottlenecks (accepted sequential source, 48 files, median of 5)

| Stage | ms | Share of pass |
|---|---:|---:|
| Provider dispatch (24 × 120 ms artificial) | 3,007.5 | 40.6% |
| Page rendering (24 scanned twins) | 2,839.9 | 38.4% |
| Reassessment | 882.1 | 11.9% |
| Deterministic orchestration | 301.0 | 4.1% |
| Durable mirror | 136.3 | 1.8% |
| Plan | 99.9 | 1.3% |
| Durable plan | 5.1 | 0.1% |
| Uninstrumented residual | 127.6 | 1.7% |
| **V2 pass total** | **7,399.4** | 100% |

Shares are of the 7.399 s pass. The instrumented rows plus the residual reconcile to
100% (individual percentages are rounded). The residual is wall time inside the pass that
no runtime stage instrumented; it is not attributed to a stage.

Separate ingestion path at 48 files in this session: discovery **0.438 s**, extraction
**2.772 s**, indexing **0.370 s** (complete total **≈3.58 s**), i.e. ≈33% of the end-to-end
run but outside the V2 pass. Extraction alone is ≈2.77 s. Absolute times are host-load
dependent; an earlier exploratory (not the controlled baseline and not stored in these
snapshots) session measured ≈5.37 s baseline pass. The controlled interleaved run is the
source of the ratios in §6.


At 8/24 files the same ordering holds. Provider waiting dominates as soon as realistic
model latency is present; rendering is the second-largest and does **not** scale with
worker count in this slice; deterministic specialist work is sub-100 ms.

## 3. Phase B feasibility decision

The existing V2 architecture already has the pieces concurrency needs:

- one owning V2 run and a durable plan;
- durable per-request identities (`request_fingerprint`) and an append-only attempt
  history;
- a crash-uncertainty boundary (`begin_provider_attempt` before the call);
- pause/resume/stop/cancel state in the same ledger;
- one provider boundary (`dispatch_task`) and one validation path;
- an existing bounded `ThreadPoolExecutor` for dependency-ordered deterministic waves;
- per-run Windows job-object ownership and single-owner process assumptions.

**No new scheduler, task database, agent framework, provider pipeline, schema migration
or cross-process ownership system was added.** The pilot is a concurrent executor over
already-planned independent intents. Each worker creates its own short-lived SQLite
connection to the same file; no transaction is held across a provider call. Outcomes are
reassembled in plan order.

The one prerequisite found was **atomic budget admission**: the sequential dispatch loop
used a local Python counter for the live request ceiling, which two workers could both
observe below the limit. That was corrected narrowly inside the existing ledger
transaction (see §5). Without that correction, concurrent provider dispatch would not
have been permitted.

## 4. Worker configuration and default

| Setting | Value |
|---|---|
| Default | **1** (sequential; unchanged) |
| Authorized pilot counts | **2** and **4** |
| Higher counts | only `worker_pilot_stress=True` (explicit synthetic-only), hard cap 8 |
| Activation | explicit CLI argument only: `pipeline --v2-worker-pilot N` or `v2-dev-run --worker-pilot N` |
| Required gates for N > 1 | `BIM_V2_DEV=1` **and** an authorized synthetic data root |
| Installed shell | never forwards the new argument → **1** |
| Installed GUI | no new control; no activation surface |
| Environment variable | none; the pilot count is not read from the environment |

The already-accepted deterministic-wave `max_workers` (fed by the existing
`--max-concurrency`, which the installed shell sets to 8) is **pre-existing** behavior
and was not changed by this slice. The **new** render/provider concurrency is controlled
only by the new, default-1 pilot argument.

### 4.1 Files changed

| File | Change |
|---|---|
| `bim_engine/v2_provider_integration.py` | optional bounded concurrent dispatch over the same planned intents; per-worker ledger; atomic ceilings; ordered outcome reassembly; report `workers` |
| `bim_engine/v2_durable.py` | optional atomic `request_ceiling` / `content_attempt_ceiling` admission inside `begin_provider_attempt`; conservative live-attempt counter; shared content-budget helper |
| `bim_engine/v2_dev_runtime.py` | `worker_pilot` / `worker_pilot_stress` plumbing, validation, per-worker pause gate, report telemetry, version 1.2.0 |
| `bim_engine/storage.py` | `Database.open_worker()` (same file, thread-affine connection); opt-in transaction counters |
| `bim_engine/performance.py` | new opt-in aggregate counter module (inert unless explicitly enabled) |
| `bim_engine/v2_diagnostic_capture.py` | thread-safe append for concurrent capture |
| `desktop/bridge/bim_bridge.py` | explicit `--v2-worker-pilot` / `--v2-worker-stress` (pipeline) and `--worker-pilot` / `--worker-stress` (dev run); never forwarded by the shell |
| `bim_review_engine/tools/benchmark_stage4c2.py` | reproducible Phase A/B harness |
| `bim_review_engine/tools/v2_stage4c2_worker_crash.py` | real-process crash helper with four concurrent reservations |
| `bim_review_engine/tests/test_stage4c2_worker_pilot.py` | 9 focused acceptance tests in the original slice; 12 after the Stage 4C-2A validation additions |
| `snapshots/stage4c2/*.json` | measured synthetic evidence |
| documentation | this report, `ARCHITECTURE.md`, `OPERATIONS.md`, `SECURITY.md`, `TESTING.md`, `README.md`, `AGENTS.md`, `CHANGELOG.md` |

**Not changed:** schema/tables/columns/migrations; durable lifecycle format (`1.1.0`);
attempt-history format (`1.1.0`); request fingerprint/prompt/schema/provider identity;
finding/evidence fingerprint; V1 pipeline; OCR flags; Rust/Tauri code; installer/packaging.

## 5. Safety properties and proof

### 5.1 Exclusive claiming / no duplicate work

- A provider intent is reserved by `begin_provider_attempt` in one
  `BEGIN IMMEDIATE` transaction before the call. A second reservation for the same
  fingerprint returns `completed`, `in_flight`, `uncertain` or `not_running` — never
  `started`.
- Same-content intents are grouped deterministically: one leader is transmitted, its
  followers reuse the observations (the existing sequential content-dedupe contract).
  A leader that produces no usable observation does not block a follower from a genuine
  attempt.
- Tests prove 6/12/24 provider calls for 6/12/24 necessary regions at 1, 2 and 4 workers,
  6/12/24 distinct request fingerprints, and 0 retry rows. No committed task was executed
  twice.

### 5.2 Atomic ceilings

`begin_provider_attempt(..., request_ceiling=..., request_ceiling_baseline=...,
content_attempt_ceiling=...)` evaluates both ceilings **inside the same write
transaction** as the reservation:

- request ceiling: cumulative physical live attempts (durable `attempts` counter plus a
  completed call; a payload with no `provider_live` is treated as possibly live);
- content ceiling: prior failed/uncertain attempts **plus in-flight reservations**, using
  the same attempt history/durable-counter reconciliation as the existing retry budget.

Threaded tests with four simultaneous workers prove exactly two `started` and two
`ceiling_exhausted` for a ceiling of 2, and exactly two `started` / two
`content_exhausted` for a per-content budget of 2. A fake declared-live provider under a
4-worker pass with `max_requests=2` made exactly 2 calls; accounting reported exactly 2
external requests and `pilot_budget_exhausted` for the rest.

Abandoned/pre-send reservations decrement `attempts`; a definitively unsent refusal
consumes no external request, cost, ceiling or content budget (unchanged Stage 4C-1R2
semantics). Tentative cost is never converted to measured by release.

### 5.3 Pause / resume / crash with active workers

- Each worker gate checks the cancellation Event, the per-run control file and the
  **worker's own** durable ledger. It is evaluated immediately before and after the
  reservation. The main-thread gate is never called from a worker (SQLite connections are
  thread-affine).
- A pause is honoured by all workers: the in-flight reservations may finish at their safe
  checkpoint; no new reservation is admitted after the durable pause boundary.
- Pause test: 4 workers held in flight, pause written, all four completed, exactly 4
  provider calls, run persisted `paused`, no `running` rows, no uncertain rows; resume
  dispatched the two unstarted regions plus any newly justified follow-up with **zero
  overlap** with the four committed fingerprints; the durable row/request counts matched
  exactly.
- Crash test: a separate OS process made **four** concurrent reservations and hard-exited
  with no cleanup. A fresh process recovered exactly those four as `uncertain`, preserved
  a previously completed result, refused new attempts while stopped, and after an explicit
  resume still returned `uncertain` for every recovered request (no automatic retry).
- Existing Windows job-object ownership is unchanged.

## 6. Benchmarks

Medians of 5 repetitions. `candidate w1` is the new implementation in sequential mode;
the **accepted baseline** is the extracted 695de810 source. Pass time excludes fixture
ingestion.

### 6.1 V2 pass time and speedup

The final run interleaves the accepted sequential engine and the candidate **within the
same session and the same repeat**, so host load affects both. Each row is the median of
5 paired repetitions.

| Files | Accepted baseline | Candidate w1 | Candidate w2 | Candidate w4 | Speedup w2 vs baseline | Speedup w4 vs baseline |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 1.107 s | 1.110 s | 0.950 s | 0.789 s | 1.17× | 1.40× |
| 24 | 3.497 s | 3.485 s | 3.090 s | 2.574 s | 1.13× | 1.36× |
| 48 | 7.399 s | 7.354 s | 6.478 s | 5.451 s | 1.14× | 1.36× |

Speedup is `baseline_duration / candidate_duration`. Candidate w1 equals the accepted
baseline within measurement noise (0.998×, 1.003×, 1.006×), which is the expected result
for the unchanged sequential path. The w4 advantage is reproducible across repetitions;
see §6.4 for variance. Absolute durations are host-load dependent; an earlier exploratory
less-loaded session (not the controlled baseline and not stored in these snapshots)
measured 5.37 s baseline / 3.77 s at 4 workers for the 48-file pass, the same ≈1.4× ratio.

**Authoritative snapshot provenance.** The numbers in §6.1-§6.3 are the accepted-baseline
and candidate aggregates in `snapshots/stage4c2/baseline.json`, generated
`2026-10-25T01:40:33Z` by interleaving the extracted accepted source
`695de81093fa520661a2f66b57e0a8741c508ee9` / tree
`3181e761d0174d99d3934a5368a90da970fee4c1` with the candidate in the same session
(`interleaved_baseline: true`). `snapshots/stage4c2/sequential-baseline.json`
(`2026-10-25T01:29:59Z`) is an **earlier candidate-engine exploratory snapshot** with no
accepted source identity; it is **not** the accepted baseline and its figures must not be
mixed with this table. See `snapshots/stage4c2/PROVENANCE.md`.

**Independent reproduction (reviewer-reported).** The independent Stage 4C-2 review
separately reproduced the 48-file comparison: accepted baseline 7.0807 s, candidate 1
worker 6.9434 s, 2 workers 6.1586 s, 4 workers 5.1095 s; four-worker V2 speed-up 1.386× and
end-to-end ≈1.233×. Those are the reviewer's own measurements, not implementer snapshot
values, and are kept separately identifiable here; the absolute difference from §6.1 is
host/session variance.


### 6.2 End-to-end (ingestion + V2 pass)

| Files | Accepted baseline | Candidate w4 | End-to-end speedup |
|---:|---:|---:|---:|
| 8 | 1.66 s | 1.34 s | 1.24× |
| 24 | 5.22 s | 4.29 s | 1.21× |
| 48 | 10.98 s | 9.03 s | 1.22× |

Ingestion/extraction/indexing is still sequential and therefore caps the end-to-end
gain below the V2-pass gain.

### 6.3 Stage timings at 48 files (median)

| Stage | Baseline (w1) | Candidate w2 | Candidate w4 |
|---|---:|---:|---:|
| Plan | 99.9 ms | 103.3 ms | 90.9 ms |
| Durable plan | 5.1 ms | 5.1 ms | 5.0 ms |
| Orchestrate | 301.0 ms | 305.6 ms | 312.5 ms |
| Durable mirror | 136.3 ms | 134.1 ms | 125.2 ms |
| Render | 2,839.9 ms | 2,781.4 ms | 2,728.5 ms |
| Provider dispatch | 3,007.5 ms | 2,065.2 ms | 1,088.0 ms |
| Reassessment | 882.1 ms | 903.7 ms | 914.9 ms |

At 4 workers, rendering (≈2.73 s, 50% of the pass) is now the largest single stage,
followed by provider dispatch (≈1.09 s), reassessment (≈0.91 s) and orchestration
(≈0.31 s). Provider dispatch is 24 × 120 ms = 2.88 s of provider busy time on 4 workers;
wall 1.09 s ⇒ ≈66% worker utilisation (ideal 0.72 s; the gap is
reservation/validation/SQLite serialisation, not waiting).

### 6.4 Variance and contention

An independent 6-repetition 48-file session (less loaded host state) measured:

| Workers | Pass times (s) | Median | Speedup |
|---:|---|---:|---:|
| 1 | 5.778, 5.439, 5.478, 5.630, 5.605, 5.598 | 5.602 | 1.00× |
| 2 | 4.421, 5.041, 4.642, 4.529, 4.568, 4.842 | 4.605 | 1.22× |
| 4 | 3.925, 3.743, 4.024, 3.763, 3.502, 3.453 | 3.753 | 1.49× |

One earlier preliminary run produced a single multi-second 48/4 outlier with a WAL-lock
spike (18.2 s). It did not reproduce in 17 subsequent 48/4 runs across three later
batches and produced identical engineering content; it is recorded here rather than
hidden. Medians, not means, are the decision statistic.

SQLite at 48 files (controlled interleaved session): 571 transactions; w1 begin-wait
total 10.3 ms (max 1.2 ms), w4 122.1 ms (max 28.3 ms), **0 failed transactions**. At 4
workers the total begin-wait is ≈2.2% of the pass. At 24/4 it is 79.0 ms (max 25.4 ms),
at 8/4 18.4 ms (max 13.1 ms). No lock failure occurred.

### 6.5 Memory, CPU, image volume

| Files | Peak working set (w1/w2/w4) | CPU time (w1/w2/w4) | Provider image bytes | Review contract |
|---:|---|---|---|---|
| 8 | 158.8 / 158.8 / 158.9 MB | 0.58 / 0.63 / 0.64 s | 124,892 | 15.7–18.3 ms |
| 24 | 288.1 / 288.1 / 288.1 MB | 1.84 / 1.94 / 1.97 s | 375,557 | 29.4–34.6 ms |
| 48 | 482.4 / 482.3 / 482.3 MB | 4.20 / 4.28 / 4.38 s | 752,582 | 45.9–55.2 ms |

Peak working set is the subprocess high-water mark and is unchanged by worker count
(within measurement noise). CPU rises only 4–11% at 4 workers (reservation/validation
overhead), far below the wall-clock saving. Rendered images are in memory (the existing
renderer does not persist them); the provider-image volume is identical across worker
counts.

### 6.6 Engineering equivalence

For every size, normalized comparison of the cloned runs produced:

| Check | 1 / 2 / 4 workers |
|---|---|
| Content fingerprint | identical |
| Findings (full serialized list) | identical |
| Provider outcomes | identical |
| Durable task counts | identical |
| Provider calls / distinct fingerprints / rows | 4/4/4, 12/12/12, 24/24/24 |
| Retry rows | 0 |
| Run status | identical (`insufficient` on these fixtures, correctly) |

## 7. Test evidence

`bim_review_engine/tests/test_stage4c2_worker_pilot.py` (12 tests after Stage 4C-2A):

1. configuration is explicit, default-1, dev-only, production-refused; 1/2/4 allowed,
   other counts need the stress flag, hard cap enforced;
2. explicit `0`, negative, boolean and non-integer counts are refused, never coerced to
   the default 1;
3. the worker count is never selected from the environment (absent = 1 even under
   `BIM_V2_DEV=1`);
4. the installed Rust shell source contains no worker-pilot activation argument;
5. 1/2/4 worker equivalence + exclusive provider work (cloned identical run, real
   production renderer/ledger/provider boundary);
6. concurrent request ceiling atomicity (4 threads, ceiling 2);
7. concurrent content-attempt ceiling atomicity (4 threads, budget 2);
8. fake declared-live provider under 4 workers cannot exceed `max_requests=2`;
9. pause before concurrent dispatch starts no worker call;
10. pause with four active workers settles, only in-flight calls complete, resume reuses
    committed work with no repeated fingerprint;
11. real-process crash with four concurrent reservations, fresh-process recovery, no
    automatic retry, completed result preserved;
12. wrong-run isolation and changed-source refusal before dispatch.

Original Stage 4C-2 focused regressions and the full suite were run from the implementation
tree:

- `tests/test_stage4c2_worker_pilot.py`: **9 passed** (original pre-4C-2A file).
- `tests/test_v2_corrective_fanout_and_reuse.py` (existing content-reuse contract):
  **12 passed**.
- Stage 4C-1/4C-1R/4C-1R2/4C-1R2-F1, Phase 6 provider, Phase 7 runtime, orchestrator:
  **138 passed** in the focused run; the final Stage 4C-2 + accounting + content-reuse
  focused batch was **62 passed**.
- **Full Python suite (final): 2,214 passed, 12 skipped, 0 failed** (846.35 s). An earlier
  run had two failures in a test double that did not accept the new **optional**
  reservation keywords; `dispatch_task` was corrected to pass those keywords only when a
  ceiling is actually supplied, preserving the old call contract for test doubles.
- Bridge CLI smoke: `pipeline --help` exposes `--v2-worker-pilot` / `--v2-worker-stress`;
  `v2-dev-run --help` exposes `--worker-pilot` / `--worker-stress`.
- Desktop: `npm run typecheck` passed; `npm run test:analysis` passed (5 states).
- Rust/Tauri (source unchanged): **159 passed, 1 ignored, 0 failed**.

**Stage 4C-2A targeted correction run (2026-10-25, this session):**

- `tests/test_stage4c2_worker_pilot.py`: **12 passed**.
- `tests/test_bridge_v2_dev.py`: **9 passed**, including explicit `0`/`-1` refusal through
  the real bridge subprocess, malformed `--worker-pilot not-a-count` refused by argparse
  with exit code 2, the pipeline `--v2-worker-pilot 0` refusal before work, and the
  omitted-argument default of `worker_pilot == 1`.
- `tests/test_v2_live_desktop.py`, `tests/test_v2_production_runtime.py`,
  `tests/test_v2_real_project_trial.py`: **48 passed** (offline contract routes; no
  network, no production data).
- Focused durable-lifecycle/accounting/content-reuse/provider-ceiling regressions were run
  separately in this session; results are recorded in
  `PHASE48_STAGE4C2A_CORRECTION_2026-10-25.md`. The full 2,214-test suite and the synthetic
  performance benchmark were **not** repeated for this documentation/validation correction,
  per the owner's instruction not to repeat the adversarial review or expensive benchmark.


## 8. Known limitations and non-claims

- **Synthetic latency.** 120 ms per call is artificial. No real DeepSeek throughput,
  provider-side concurrency, rate limits, retry-after behaviour or billing is measured.
- **Rendering is still sequential.** At 4 workers it is the largest stage. The next
  targeted optimization should be independent page rendering / render-provider pipelining
  with a bounded per-thread renderer; it was deliberately not added here.
- **Ingestion/indexing are still sequential** (complete discovery + extraction +
  indexing ≈3.58 s at 48 files; extraction alone ≈2.77 s) and are not part of the pilot.
  The ≈2.10 s figure belongs to extraction in the earlier candidate-engine exploratory
  session, not to the controlled baseline's complete ingestion path.
- **Live request-ceiling admission scan (documented, not optimized).** When a live request
  ceiling is supplied, each admission scans the `v2_requirement_results` table for
  `provider_visual_read` rows **inside the same atomic admission transaction**. The
  synthetic worker benchmark uses a scripted non-live provider and therefore does not
  exercise this live-only scan. The independent stage 4C-2 review measured approximately
  0.4 ms per admission on a clean disposable database and approximately 93.9 ms per
  admission on one carrying approximately 20,003 historical provider rows — approximately
  2.25 s of additional admission overhead for 24 requests at that rate. On a long-lived
  database this can affect throughput and SQLite contention. It is **not** a correctness
  blocker for the synthetic pilot, and no live-scale throughput or billing claim is
  justified by these synthetic benchmarks. The existing global request and content
  ceilings remain authoritative. The scan is not replaced with an unsafe cached count and
  atomic budget enforcement is not weakened. A future, explicitly authorized performance
  slice may optimize it with a correctly reconciled durable summary or indexed identity,
  after correctness verification; no schema or accounting change is made here.

- **Four workers are not four times faster.** Provider post-processing, validation,
  reservations and SQLite serialisation bound the gain. No such target is claimed.
- **Single-owner process only.** Multiple independent application instances owning the
  same run are still unsupported. The durable `BEGIN IMMEDIATE` admission coordinates
  threads in one process; it does not add a cross-process ownership system.
- **Installed analysis unchanged.** The new concurrency is not activated by the installed
  shell; the desktop never passes the argument. The pre-existing deterministic-wave
  concurrency (from `--max-concurrency`) is unchanged.
- **Quiet provider failure.** A failed/uncertain provider response still leaves the
  region necessary and the run partial; the pilot does not hide that.
- **Benchmark variance.** The host occasionally shows multi-second WAL/filesystem stalls;
  medians and the separate 6-repetition result are reported. This is not a guarantee for
  other hardware or antivirus configurations.

## 9. Final verification status

| Check | Result |
|---|---|
| Focused Stage 4C-2 acceptance tests | **9 passed** |
| Existing content-reuse contract | **12 passed** |
| Final focused pilot + accounting + content-reuse batch | **62 passed** |
| Full Python engine suite | **2,214 passed, 12 skipped, 0 failed** (846.35 s) |
| Bridge CLI | `pipeline --v2-worker-pilot` / `--v2-worker-stress`; `v2-dev-run --worker-pilot` / `--worker-stress` present |
| Desktop typecheck | passed |
| Desktop analysis status contract | passed (5 states) |
| Rust/Tauri (source unchanged) | **159 passed, 1 ignored, 0 failed** |
| Synthetic benchmark (5 repeats) | completed; equivalence true at 1/2/4 workers for 8/24/48 |
| Real-process concurrent crash | recovery verified; 4 `uncertain`, 0 automatic retries |
| Live request ceiling under 4 workers | exactly 2 calls for `max_requests=2` |
| **4C-2A** worker-count validation | **12 passed** (`tests/test_stage4c2_worker_pilot.py`) |
| **4C-2A** bridge boundary | **9 passed** (`tests/test_bridge_v2_dev.py`) |
| **4C-2A** consent/runtime contract routes | **48 passed** (offline; no network) |
| **4C-2A** benchmark provenance | verified against `baseline.json`; earlier snapshot separately labelled in `snapshots/stage4c2/PROVENANCE.md` |
| **4C-2A** live ceiling scan limitation | documented here, `OPERATIONS.md` and `ARCHITECTURE.md` |

No installed application, production database, historical run, credential, checkpoint,
installer or cloud state was read or modified. No push, merge, packaging, installation or
release was performed.

**Recommended next optimization:** parallel/pipelined independent page rendering (with
the same per-thread-connection and deterministic-output discipline), because rendering is
now the largest stage and does not benefit from provider workers. Do not begin it without
owner authorization.

## 10. Stage 4C-2A correction (2026-10-25)

**Authorization and verdict.** The project owner accepted the independent Stage 4C-2
verdict **`STAGE 4C-2 INDEPENDENT TECHNICAL REVIEW PARTIAL — SPECIFIC ISSUE REMAINS`**
and authorized only this narrow correction. Verified core concurrency behavior is
preserved; no scheduler, provider path, schema, OCR, rendering, installed GUI or release
work is included.

### 10.1 Correction A — benchmark documentation and provenance

- The CHANGELOG baseline summary now uses the controlled 48-file accepted-baseline
  figures (7.399 s pass; provider 3,007.5 ms / 40.6%; rendering 2,839.9 ms / 38.4%;
  reassessment 882.1 ms / 11.9%; orchestration 301.0 ms / 4.1%; durable mirror 136.3 ms /
  1.8%; complete ingestion 3.58 s) and no longer presents the earlier 2,949 ms / 1,591 ms /
  430 ms / ≈2.10 s mix as the controlled baseline.
- §2.1 now separates extraction alone (≈2.77 s), complete discovery + extraction + indexing
  (≈3.58 s), V2-pass wall time (7.399 s), instrumented stages, and the 127.6 ms / 1.7%
  uninstrumented residual. End-to-end wall time remains separately labelled.
- `snapshots/stage4c2/PROVENANCE.md` records the accepted source SHA
  `695de81093fa520661a2f66b57e0a8741c508ee9`, tree
  `3181e761d0174d99d3934a5368a90da970fee4c1`, archive SHA-256, fixture/methodology and
  the exact 48-file medians. It also explicitly labels
  `snapshots/stage4c2/sequential-baseline.json` as an earlier **candidate-engine
  exploratory** snapshot, not the accepted baseline.
- The independent reviewer's separately reproduced figures (7.0807 s → 5.1095 s at four
  workers; 1.386× V2-pass / ≈1.233× end-to-end) are recorded as reviewer measurements,
  kept distinct from the implementer snapshot.
- Historical snapshots and earlier-session evidence were preserved, not deleted or
  rewritten.

### 10.2 Correction B — explicit worker-count validation

Before: `count = int(worker_pilot or 1)` treated an explicit `0` as omitted, and the
bridge/CLI also used falsy coercion (`... or 1`, `max(1, ...)`).

After:

| Input | Result |
|---|---|
| Omitted / `None` | `1` (sequential default) |
| Explicit `1` | accepted |
| Explicit `2` / `4` | accepted only under the existing `BIM_V2_DEV=1` + authorized synthetic-root gates |
| Other counts with `worker_pilot_stress` | existing stress rules, hard cap 8, development-only |
| Explicit `0` or negative | `V2DevError` ("must be >= 1") |
| Non-integer (bool, float, string, malformed) | `V2DevError` ("must be an integer…"); the CLI rejects malformed text at the argparse `type=int` boundary |
| Unauthorized synthetic/production root | existing refusal, unchanged |
| Environment variable alone | never selects a count; absent count remains 1 |

The shared validator is authoritative, and both bridge boundaries validate before run-mode
recording or provider construction:
`pipeline --v2-worker-pilot` / `--v2-worker-stress` and
`v2-dev-run --worker-pilot` / `--worker-stress`. The installed Rust shell still contains no
worker-pilot argument. The default-off activation contract and sequential `worker=1`
behavior are unchanged.

### 10.3 Correction C — live request-ceiling scan limitation

Documented in §8 above, `OPERATIONS.md` §16 and `ARCHITECTURE.md` §24: the live ceiling
admission scan is inside the atomic transaction, is not exercised by the synthetic mock
benchmark, can cost ≈93.9 ms per admission on a database with ≈20,003 historical provider
rows, and therefore can affect live throughput/SQLite contention. No unsafe cached count,
no weakened atomic budget enforcement and no schema/accounting change were introduced. A
future optimization requires separate authorization and correctness verification.

### 10.4 Version and change scope

No version constant, schema version, durable lifecycle format, attempt-history format,
request fingerprint, provider path, finding/evidence fingerprint or default was changed.
`V2_WORKER_PILOT_VERSION` remains `1.0.0`: the correction tightens validation of the same
unreleased configuration contract and adds no persisted compatibility surface.

### 10.5 Classification

`STAGE 4C-2A CORRECTION PASSED — READY FOR FOCUSED VERIFICATION`.

This is an implementer report, not an independent review. Stage 4C-3 and rendering
optimization remain unauthorized and not started.

