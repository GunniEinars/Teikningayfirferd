# CONSTRUCTION REVIEW-29 — FINAL ACCEPTANCE

**Date:** 2026-11-10
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**HEAD:** `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` (branch
`review/stage3-source-freeze-2026-10-23`), dirty working tree
**Scope:** hard OCR inference execution boundary, safe recovery and operational
acceptance
**Status:** source-implemented, uncommitted, unreleased, not independently
reviewed

> **SUPERSEDED IN PART BY CR29-R3 (2026-11-11).** The CR29-R2 independent review
> proved that the owned Job contained only the venv/Store launcher, not the real
> interpreter. The actual containment guarantee and corrected evidence are in
> `CONSTRUCTION_REVIEW_29_R3_CONTAINMENT_CORRECTION.md` and
> `snapshots/construction_review_29_r3/`. Preserve this record as history.

## A. Source and user-data preservation — ACCEPTABLE

- Pre-change SHA-256 checkpoint:
  `C:\Users\goe\Build\_archive\teikningayfirferd\cr29-source-prechange-20261110T211035Z`
  — 3,501 entries, 788,455,517 bytes, **0 missing / 0 mismatch**.
- The CR25/CR17 external checkpoints and historical documentation were not
  touched.
- No `git reset`, `stash`, discard, stage, commit, push, tag, installer build,
  installation or distribution.
- MAIN/PILOT/USB installed data and the 44-sheet source collection were not
  modified. The source app was exercised against an isolated temp root only.
- Icelandic UTF-8 source content was preserved; no source file was re-encoded.

## B. Actual ONNX execution-boundary inspection — ACCEPTABLE

The pre-change path called `runtime.engine.recognize` in the review process. The
page/region budget was checked only between calls; ONNX Runtime's native
`run` cannot be interrupted by a Python timer, thread join, future timeout or a
non-Windows signal. The actual boundary is one native call inside
`RapidOcrBackend.recognize`. This was proven by source inspection and by the
CR28/CR29 measurements. No thread-timeout workaround was used as proof.

## C. Hard timeout and worker termination — ACCEPTABLE

The production OCR engine now runs in a persistent child
(`ocr_worker.py`, `OCR_INFERENCE_WORKER_VERSION` 1.0.0). The parent enforces a
hard per-inference deadline (`ocr_inference_timeout_s`, default 90 s). On expiry
it terminates the owned Windows **Job object** containing the launcher and the
real interpreter (`TerminateJobObject`, with handle-based `Popen.kill` as the
fallback), reaps the tree, records the job/PID/exit-code evidence, and raises
`OcrErrorCode.INFERENCE_TIMEOUT`. No child PID is ever used as kill authority.

Controlled 0.8 s stall evidence: launcher 15120 / interpreter 6752;
`job_object=true`, `worker_child_alive=false`, both dead immediately after the
timeout, `last_worker_exitcode=1`. The result is never accepted as completed or
empty.

## D. No orphan processes or late stale writes — ACCEPTABLE

- The child has no database handle; the parent scrubs `SECRET_ENV_NAMES`, the
  secret-token vocabulary, provider consent flags and visual-test variables. It
  has no provider credential and no network transport; it can only return a
  result over its stdout protocol.
- The parent validates the protocol/manifest identity and the result's
  region/page/source/render identity; a mismatch fails closed.
- The child opens the parent process handle, the launcher handle **and its own
  actual parent** handle and exits if any is killed. The focused parent-death
  test kills the helper and verifies both launcher and interpreter PIDs are
  gone. The watches cover a desktop Stop that terminates only the venv/Store
  launcher while the real bridge interpreter briefly remains.
- The launcher/child split observed on this host is handled by the owned Job
  object and the own-parent watch; `Popen.kill` alone would have left the real
  interpreter alive. The final `pid_history_alive` set is empty for both
  histories, and a sentinel test proves a poisoned child PID cannot terminate an
  unrelated process.

## E. Safe cancellation, restart and recovery — ACCEPTABLE

- The next region may start a fresh child; the integration test withholds the
  first stalled tile and completes a later tile.
- Per-page (2) / per-run (4) timeout caps and a run-level worker-start cap stop
  unlimited retries; after a cap, remaining regions fail explicitly
  (`backend_unavailable`).
- The timeout page is `partially_analyzed`; committed OCR evidence remains.
- A rerun retries the failed region and completes it with no duplicated claims.
- A source file changed after the timeout is refused before any stale OCR
  write; the old source hash remains on the persisted region rows.
- The existing run lease/reconciliation and source-freshness controls are
  unchanged.
- **Partial:** a live UI Stop during the stall was not exercised in this slice;
  the durable Stop/Resume path is the pre-existing WP8-R control.

## F. Honest incomplete OCR coverage — ACCEPTABLE

- `PageOcrOutcome.inference_timeouts` and `inference_worker` are additive
  evidence; a timeout adds an explicit completeness reason and forces the page
  to `partially_analyzed`.
- The review contract exposes the limitation in
  `analysis_coverage.limitations`.
- `REPORT_VERSION` 1.5.33 carries the exact hard-budget limitation into the final
  limitations section of both PDF kinds (the concise 5/6-item coverage list alone
  truncated it).
- The deterministic assistant answered: partial coverage, OCR pages, 0
  geometry-corroborated/0 comparison-eligible OCR values, no VLM; it did not
  invent a clean result.
- No annotation, comparison or finding is fabricated from a timed-out region.

## G. Review/history and database integrity — ACCEPTABLE

- The integration test writes a human-history event before the timeout and
  verifies it survives the timeout and rerun.
- The GUI fixture's R-J1 finding was accepted and remains accepted after page
  reload; both PDFs report 1 included finding.
- SQLite rows remain the single status/evidence authority. No second ledger,
  review store or parallel scheduler was added.
- All writes on a timeout path happen in the parent; a terminated child cannot
  write.

## H. Normal OCR performance and memory — ACCEPTABLE / PARTIAL

Same-machine A/B on the controlled clean raster page:
**14.500 s isolated vs 12.910 s direct** (12.3 % overhead; 1.531 s child
startup), 4 inferences each; the staging reuse recorded 3 images / 1 reuse. A
prior run measured 21.805 s vs 20.139 s (8.3 %, 1.827 s startup) and another
23.2 s / 2.26 s startup; the absolute overhead is 1.5–2.3 s. Peak recursive
process-tree working set: **687.1 MiB** combined (descendant peak 675.9 MiB).
The native-only and warm-cache paths start no worker.

**Partial:** a genuinely large (200-sheet/HABS) workload was not re-benchmarked;
the 44-sheet source collection is not present in this workspace. The 116-sheet
dev database is not the 44-sheet reference.

## I. Historical OCR failure classification — PARTIAL

- **Fixed:** the run-liveness `socket`/import audit (now `platform.node()`);
  full suite `test_detection.py` 15 passed and `test_run_liveness.py` 15 passed.
- **Fixed/reconciled:** the stale Stage 4B2R overall-coverage expectation now
  asserts the truthful `partially_analyzed` status and the explicit R-C1/R-G1
  limitation while preserving `engineering_complete=True`; full suite
  `test_stage4b2r_remediation.py` 27 passed.
- **Classified, not CR29-caused:** Stage 3 real-OCR identity/reference failures
  (12 in the isolated full-suite run, 15 in the standalone run; 13 identity,
  1 `resolved_self` reference, 1 missing rotated reference in the standalone
  set) and 2 Verkís failures. A direct-vs-isolated A/B on the A3 case produced
  identical OCR line text and the same `None` identity. The root cause is OCR
  identity authority (body-role evidence, merged label rows,
  labelled-field/field-context policy), not the worker boundary. No assertion
  was weakened or excluded.
- The 12/15 difference is consistent with pre-existing OCR tile/ordering
  nondeterminism; the 12-failure full-suite result matches the CR28 historical
  count. The wrapper was not the cause. This remains a real user-visible
  identity-coverage limitation and is recorded as the next bounded identity
  candidate (not implemented in CR29).

## J. Native-vector and raster R-J1 regression — ACCEPTABLE

- CR28 real raster chain test: **2 passed** through the isolated worker; the
  exact 800 mm chain and the 810 mm advisory inquiry are preserved.
- The isolated GUI fixture produced 3 continuous chains, 2 raster-qualified and
  1 disagreement; the finding is an R-J1 inquiry, not a confirmed defect.
- The native fast path starts no worker.
- The 44-sheet 18-comparison/10-claim baseline is preserved by the untouched
  native path and cited from CR22/CR28 read-only evidence; a fresh 44-sheet run
  is **NOT VERIFIED** because the source collection is unavailable. WCU/imperial
  and the 44-sheet source were not rerun in CR29.

## K. Actual Windows source-app integration — ACCEPTABLE

Actual Tauri/WebView2 debug source app, isolated `BIM_APP_ROOT` /
`BIM_ENGINE_DATA_ROOT` / WebView2 profile, CDP 9343. The app:
- showed the CR29 project with **4 drawings / 4 pages**, 1 finding,
  `Hlutaþekja`, and the exact hard-timeout limitation under
  "Takmarkanir greiningar (23)";
- showed 3 continuous chains, 2 raster-qualified, 1 disagreement, R-J1;
- opened the accepted finding with raster/advisory wording and reviewer
  `cr29-acceptance`;
- kept the accepted status after a page reload and after a **full
  application-process restart** against the same isolated root; the final
  post-fix acceptance also passed;
- answered the assistant truthfully (partial coverage/OCR, no invented result);
- kept the CR28 control project's raster evidence;
- recorded **0 console errors, 0 page errors, 0 failed requests** and remained
  responsive.

Both production PDFs were rebuilt from the same persisted fixture: management
5 pages / detailed 6 pages, 1 included finding, timeout limitation, 3-chain/1
disagreement. Native Save As through the GUI save dialog was **not automated**;
that specific installed-UI claim is NOT VERIFIED.

## L. Frozen Windows compatibility assessment — PARTIAL

The mechanism is compatible by construction: the frozen bridge re-enters
`bim_bridge.py --ocr-inference-worker`, the spec collects all `bim_engine`
submodules, the approved models are already bundled, and the child is a plain
subprocess inheriting the desktop Job object with its own parent watch. No
second interpreter or model copy is added. No frozen build/install was performed
(not authorized), so frozen/installed runtime, native Save As, clean install and
a genuine upgrade are **NOT VERIFIED**.

## M. Documentation and regression — ACCEPTABLE

Updated `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`,
`CHANGELOG.md` and this CR29 record set. `REPORT_VERSION` is 1.5.33;
`OCR_INTEGRATION_VERSION` 1.5.0; `OCR_INFERENCE_WORKER_VERSION` 1.0.0.
`INDEX_RULE_VERSION` 2.9.19, schema v18, `RULE_SET_VERSION` 3.12.0,
`COVERAGE_VERSION` 1.23.0, `CONTRACT_VERSION` 1.58.0 and `ASSISTANT_VERSION`
1.3.14 are unchanged.

Regression:
- focused CR29 **13/13**; OCR focused **54 passed / 1 skipped**; CR28 real **2/2**;
  Offline Core 1 real **2/2**; focused audit selection **16/16** (full suite:
  `test_detection.py` 15 passed, `test_run_liveness.py` 15 passed);
- Rust **179 passed / 0 failed / 1 ignored** + **3** integration;
- frontend typecheck, **146/146** layout, analysis/copy/assistant contracts;
- packaging: release/qualification/toolchain passed; `workspace_paths` has the
  one documented environment-only third-sibling assertion failure and still
  refuses it; no directory was deleted or protection relaxed;
- full isolated Python suite (corrected runner 1.0.2, final tree): **288 files,
  3,482 passed, 37 skipped, 14 failed, 0 errors, 0 crashed files, 0 timed-out
  files, 2,841.8 s**. The 14 failures are 12 `test_ocr_stage3_real.py`
  identity/reference cases and 2 Verkís identity cases; the socket audit and
  Stage 4B2R stale expectation are fixed. The first runner 1.0.1 JSON
  undercounted 20 passed and 27 skipped tests in the two failing files; the
  corrected parser and final run are authoritative. The pre-fix run is
  preserved as `suite-isolated-pre-fix.json`. The runner is per-file
  fresh-process; it is not a single-process full-suite claim.

## N. Engineering BETA readiness — NO-GO / PARTIAL

CR29 closes the **operational unbounded-inference** blocker and demonstrates
bounded failure, safe continuation and truthful incomplete coverage in the real
source app. It does **not** establish Engineering BETA readiness:

- OCR identity coverage remains incomplete on real scanned title blocks
  (body-role classification, merged rows, labelled-field authority);
- no genuine natural ONNX hang was reproduced;
- rendering/PyMuPDF remains outside the hard boundary;
- real professional cross-discipline comparison remains source-limited;
- frozen/installed delivery, signing, native Save As and a genuine upgrade remain
  open.

The CR29 adversarial review findings (two critical, four warnings, one staging
suggestion) were corrected in source with 13 focused tests and a fresh full
suite; **the CR29 acceptance gate remains NO-GO for independent acceptance
until the requested follow-up adversarial review is completed.** This document
records self-acceptance evidence, not independent certification.

The next Engineering BETA development priority is **meaningful native-vector
multidisciplinary engineering checks and independent professional evaluation**.
OCR identity recovery is a separate bounded candidate if the owner prioritizes
it; further speculative raster detector refinement is not the default.

## Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

This verdict applies to the bounded CR29 OCR runtime scope only. It is not human
or organizational certification, not a frozen/installed acceptance, and not a
claim of Engineering BETA release readiness. The CR29 acceptance gate remains
**NO-GO for independent acceptance** until the requested follow-up adversarial
review of the corrected execution boundary is completed.

