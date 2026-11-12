# CONSTRUCTION REVIEW-29 — OCR RUNTIME AND HARD BOUNDARY

> **SUPERSEDED IN PART BY CR29-R3 (2026-11-11).** The CR29-R2 independent review
> proved that this record's Job-object claim covered only the venv/Store
> launcher, not the real interpreter. The implementation and merged conclusion
> are corrected in `CONSTRUCTION_REVIEW_29_R3_CONTAINMENT_CORRECTION.md` and
> `snapshots/construction_review_29_r3/`. Preserve this record as history.

**Status:** source-implemented, uncommitted, unreleased, not independently
reviewed.

## 1. Root cause of the unbounded inference

Before CR29, `integrate_page_ocr` called `runtime.engine.recognize(request)` in
the review process. The page time budget was checked only **between** region or
rotation attempts. `RapidOcrBackend.recognize` ultimately calls ONNX Runtime's
native `InferenceSession.run`, which cannot be interrupted by a Python timer,
thread join, future timeout or POSIX signal while the native call is executing.

A page budget could therefore only notice a pathological inference after it
returned. The review child (and the bridge) could be held indefinitely by one
region. Stopping the whole Tauri job would kill the review child but would lose
the in-flight page and was not a bounded inference boundary.

A timed-out `Future.result()` or a daemon thread was explicitly rejected: it
stops the caller's wait, not the native work. The containment must terminate the
**actual execution process**.

## 2. Existing process architecture reused

- The Tauri job runner already runs the engine as a child and assigns it to a
  Windows Job object. UI Stop kills the job child.
- The bridge is a normal CLI process and has a private stdout protocol.
- `OcrStore` is the existing durable region/run ledger; no new ledger was added.
- `analysis_coverage` is the existing honest coverage projection.
- OCR has no provider or network dependency.

The only new boundary is one child process around the existing OCR engine call.
No second scheduler or parallel pipeline was introduced.

## 3. Implemented boundary

New `bim_review_engine/bim_engine/ocr_worker.py`
(`OCR_INFERENCE_WORKER_VERSION` 1.0.0):

- **Persistent child.** `IsolatedOcrEngine` starts one child on the first
  inference, sends a request line and a staged rendered image, and receives one
  JSON `OcrResult`. The child loads the pinned OCR engine/model once and reuses
  it for every inference.
- **Hard deadline.** The parent measures from request send to response and waits
  with `Config.ocr_inference_timeout_s` (default 90 s). On expiry it terminates
  the owned Windows Job object (`TerminateJobObject`) that contains the launcher
  and the real interpreter, then uses the handle-based `Popen.kill` fallback.
  **No child PID is ever used as kill authority.** The parent records the
  job/PID/exit-code evidence and raises `OcrErrorCode.INFERENCE_TIMEOUT`.
- **No false success.** A terminated inference is never converted to an empty or
  completed result. The parent also validates the child protocol/manifest
  identity and the result's region/page/source/render identity before accepting
  anything. A mismatched or partial protocol line fails closed.
- **Safe continuation.** The next region may start a fresh child. Every start
  **attempt** (including spawn failure, startup timeout, protocol failure and
  invalid identity) consumes the per-page/per-run attempt budget; per-page (2
  timeout + 2 spare) and per-run (timeouts + 4) caps stop unlimited restart
  loops. After a cap, remaining regions fail explicitly with
  `backend_unavailable`; the page remains partial.
- **No orphan.** The child has no DB handle and no provider credential (the
  parent scrubs `SECRET_ENV_NAMES`, the secret-token vocabulary, provider
  consent flags and visual-test variables). It opens the parent process handle,
  the launcher handle **and its own actual parent** handle and exits if any
  dies. This covers the venv/Store launcher split. The desktop Job object and
  `KILL_ON_JOB_CLOSE` remain the outer lifetime guard.
- **Frozen path.** In a frozen PyInstaller build the child re-enters the same
  executable through `bim_bridge.py --ocr-inference-worker`. The existing spec's
  `collect_submodules("bim_engine")` includes the worker; the approved OCR models
  are the already-bundled verified payload. No second interpreter/model copy is
  added.
- **Lazy native fast path.** The wrapper and child are created on the first
  `recognize` call only. A native-only page, a cached OCR page and a warm cache
  hit start no worker.
- **Coverage truth.** `PageOcrOutcome` carries `inference_timeouts` and
  `inference_worker`; a timeout adds an explicit completeness reason, forces the
  page to `partially_analyzed`, and reaches the review contract/PDF/assistant
  through the existing limitations path. A region that retained an earlier
  validated read adds a distinct `... validated read was retained` note; the
  page aggregate no longer claims every timed-out region was withheld.
- **Startup and fallback corrections.** Startup timeouts are mapped to the
  public `INFERENCE_TIMEOUT` contract with `phase="startup"` and consume both
  attempt and timeout budgets. The startup-refusal path captures the stderr tail
  before terminating, so a closed log handle cannot mask the error. After any
  hard timeout, the region stops all further rotation/deskew attempts; no second
  worker is terminated for the same region.
- **Staging reuse.** The rendered pixels are staged once per `OcrImage` and
  reused across rotation attempts; the staged file is replaced when a new image
  arrives and cleaned with the runtime scratch root.

`OCR_INTEGRATION_VERSION` is 1.5.0. `Config` gains
`ocr_inference_isolation_enabled` (default on), `ocr_inference_timeout_s`
(90 s), `ocr_inference_startup_timeout_s` (120 s),
`ocr_inference_max_timeouts_per_page` (2) and
`ocr_inference_max_timeouts_per_run` (4). Invalid explicit values are refused.

## 4. Deterministic failure-injection acceptance

The test backend (`tests/_cr29_inference_backend.py`) stalls inside the exact
`recognize` call that ONNX Runtime would execute. A one-shot sentinel file makes
exactly one child stall; later children succeed. This is a **controlled
injection at the same execution boundary**, not a naturally occurring ONNX hang.

`tests/test_construction_review_29_ocr_timeout.py` (**13 tests**):

1. **Normal inference completes.** The fake backend returns one `NOTES` line.
2. **One inference stalls longer than its budget.** 0.8 s timeout; the parent
   terminates the owned Job object. Latest probe: launcher 15120 / interpreter
   6752, `job_object=true`, `worker_child_alive=false`, both PIDs dead after
   the timeout, `last_worker_exitcode=1`, code `inference_timeout`. There is no
   bare-PID kill path.
3. **A second region remains eligible.** The same engine is called again with a
   different region; a new launcher 19156 / interpreter 22816 returns one line.
   `worker_starts=2`, both PID histories show two entries; all four PIDs are dead
   after close.
4. **A later page/region continues.** The raster integration test plans four
   tiles; the first stall is withheld and a later tile completes. The page is
   `partially_analyzed`, the contract contains the hard-budget limitation, and a
   rerun retries the failed region to completion.
5. **Cancellation/interruption and restart.** The existing page-budget,
   cancellation and source-freshness paths remain in force; a changed source is
   refused before any stale OCR write. A persisted review/history marker survives
   both the timeout and the rerun.
6. **Repeated timeout bounded.** With `max_timeouts_per_page=1` and
   `max_timeouts_per_run=2`: request 1 times out (launcher 25832 / interpreter
   28544), request 2 on the same page is refused with no new worker, request 3 on
   a new page times out once (launcher 16696 / interpreter 8680), request 4 is
   refused; `worker_starts=2`, `worker_timeouts=2`, `worker_kills=2`,
   `pid_history_alive` is empty for both histories, and `disabled_reason` is
   explicit. No unlimited retries.
7. **Parent death.** `tests/_cr29_parent_process.py` starts a real child, reports
   its PID, and is killed by the test. The child's parent/launcher/own-parent
   watches exit within the 20 s bound; the test verifies both PIDs are gone and
   do not survive.
8. **Failed startup is bounded.** A controlled startup factory failure is
   retried only to the page attempt cap (3 with `max_timeouts_per_page=1`);
   `worker_starts=0`, `worker_start_attempts=3`, `worker_crashes>=3`, and the
   explicit `stderr` detail survives the closed-handle path.
9. **Startup timeout is public.** A factory that sleeps beyond
   `startup_timeout_s` yields `INFERENCE_TIMEOUT`, `phase="startup"`,
   `worker_terminated=true`, one timeout/kill, one start attempt, and a dead
   launcher PID.
10. **Deskew timeout is bounded/retained.** A direct `_run_region_ocr` case
    returns a weak first read, then the first deskew attempt raises
    `INFERENCE_TIMEOUT`; the engine is called exactly twice, the earlier read is
    returned, and `inference_timeouts_total==1` (no second deskew).
11. **Page retention is truthful.** The integration page retains the first
    validated read and emits the distinct `retained` note; a later region is
    failed; the page is partial.
12. **Staging is reused.** Four inferences on the same image produce
    `staged_images=1`, `staged_reuses=3`, and no request files remain after
    close.
13. **PID poisoning is safe.** A sentinel unrelated process is substituted for
    the worker child PID; closing the engine leaves the sentinel alive and kills
    the actual worker via the Job/handle path. No unrelated process is
    terminated.
14. **No stale write.** The child has no DB handle. A terminated or crashed child
    cannot write a row; only a validated parent response is persisted.
15. **Review decisions preserved.** The integration test writes a human-history
    event before the timeout and verifies it is still present after the rerun.
16. **Source changed while interrupted.** Appending to the source PDF after the
    timeout is refused with a source-verification mismatch; no new OCR lines are
    written, and the old source hash remains in the persisted region rows.

## 5. Process and persistence evidence

`snapshots/construction_review_29/data/process-probe.json` records:

- `fake_timeout.timeout_error`: code `inference_timeout`, `worker_terminated=true`,
  `worker_pid=15120` (launcher), `worker_child_pid=6752` (actual interpreter),
  `job_object=true`, `worker_child_alive=false`, `worker_exitcode=1`,
  `timeout_s=0.8`.
- `fake_timeout.pid_alive_immediately_after_timeout=false`,
  `child_pid_alive_immediately_after_timeout=false`.
- `fake_timeout.second_region`: `region_id=ok`, `lines=1`, `worker_pid=19156`,
  `worker_child_pid=22816`, `worker_starts=2`.
- `fake_timeout.first_pid_alive_after_close=false`,
  `first_child_pid_alive_after_close=false`,
  `second_pid_alive_after_close=false`,
  `second_child_pid_alive_after_close=false`.
- `bounded_repeat.errors`: `inference_timeout` (launcher 25832 / interpreter
  28544), `backend_unavailable` (page cap), `inference_timeout` (launcher 16696 /
  interpreter 8680), `backend_unavailable` (run cap); `worker_starts=2`,
  `worker_timeouts=2`, `worker_kills=2`, `job_object=true`,
  `worker_child_alive=false`, `disabled_reason="...disabled after 2 hard
  timeout(s) in this run"`.

The database path is unchanged: `ocr_runs.status`/`error`, `ocr_regions.status`
and `analysis_completeness` describe the timeout; there is no second status
source. `ocr_regions.source_file_sha256` remains the verified snapshot hash. No
finding, comparison or annotation is fabricated by a timeout.

## 6. Performance and memory

`snapshots/construction_review_29/data/performance-compare.json` (same machine,
same controlled clean raster page, one run each):

| Mode | Total elapsed | OCR duration | Inferences | Worker startup |
|---|---:|---:|---:|---:|
| Isolated worker | 14.500 s | 14.349 s | 4 | 1.531 s |
| Direct in-process | 12.910 s | 12.840 s | 4 | n/a |

The latest isolation overhead is **~1.59 s (12.3 %)** on this clean page,
dominated by child startup; the rest is request/IPC/staging. The staging reuse
recorded `staged_images=3`, `staged_reuses=1` for the four inferences. A prior
run measured 21.805 s vs 20.139 s (8.3 %, 1.827 s startup) and another 23.2 s
total / 2.26 s startup; the machine-load variance is larger than the staging
delta, so the absolute overhead (1.5–2.3 s) is the reliable figure.

`snapshots/construction_review_29/data/memory-tree.json` (recursive process-tree
monitor, no psutil): root/launcher 11.2 MiB, descendant peak 675.9 MiB, combined
peak **687.1 MiB**. The CR28 in-process figure (844.2 MiB peak) was measured by a
different method; the CR29 total is not a strict apples-to-apples comparison but
is not an increase on the same controlled page.

A native-only page starts no worker (focused test), so the native fast path does
not pay the isolation cost. Warm-cache hits bypass the engine entirely.

## 6a. Report truth

The first report pass showed partial coverage and the 3-chain/1-disagreement
evidence in both PDFs, but the exact inference-timeout reason was omitted: the
concise coverage list shows only its leading 5/6 items and the timeout was the
seventh. `report_pdf._limitations` now carries every `analysis_coverage`
limitation matching the hard-budget wording into the final limitations section.
Both management and detailed PDFs were rebuilt from the isolated fixture and
contain the timeout text; the management report shows `Hlutaþekja` and the
detailed report shows the explicit incomplete-coverage limitation. `REPORT_VERSION`
is 1.5.33. No schema, contract, comparator, provider or installed-data change.

## 7. Bounded limitations

- A naturally occurring ONNX hang was **not** reproduced; the injection proves
  the process boundary and kill path, not the frequency or cause of real ONNX
  hangs.
- Rendering and PyMuPDF native calls are not isolated by this change. A
  pathological render can still hold the review process; CR27–CR29 measured
  rendering as a large stage. This is recorded as a remaining runtime limitation.
- The child startup cost (~1.8–2.6 s) is paid once per OCR-required runtime and
  again after a timeout. This is accepted for the safety boundary.
- The frozen/installed application was not built or run in this slice. The
  mechanism is compatible by construction (same executable re-entry, existing
  spec collection), but frozen acceptance is **NOT VERIFIED**.
- OCR identity limitations remain (see the regression record); they are not
  caused by CR29.
