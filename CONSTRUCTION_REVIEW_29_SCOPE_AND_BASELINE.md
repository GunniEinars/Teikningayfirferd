# CONSTRUCTION REVIEW-29 — SCOPE AND BASELINE

> **SUPERSEDED IN PART BY CR29-R3 (2026-11-11).** The containment status,
> test count and suite-summary accounting are corrected in
> `CONSTRUCTION_REVIEW_29_R3_CONTAINMENT_CORRECTION.md` and
> `snapshots/construction_review_29_r3/`. Preserve this record as history.

**Date:** 2026-11-10
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**HEAD:** `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**Working tree:** 306 dirty entries before this slice; 315 after the CR29 source/tests/evidence additions
**Status:** source-implemented, uncommitted, unreleased, not independently reviewed

## 1. Mission boundary

CR29 is a bounded OCR-runtime reliability milestone. It is **not** a new
recognition feature, raster detector, comparator, provider path, scheduler,
schema or review backend.

The required outcome is: **one pathological OCR region cannot indefinitely block
a project review, worker shutdown or application recovery.** The smallest safe
containment is a hard per-inference wall-clock boundary at the native OCR
execution point, with truthful withholding and safe continuation.

## 2. Existing-first inspection

The following existing mechanisms were inspected before any edit:

- **Tauri job lifecycle.** `desktop/src-tauri/src/jobs.rs` runs the engine as a
  child process; `desktop/src-tauri/src/job_object.rs` assigns the child to a
  Windows Job object with kill-on-close. A UI Stop kills the job child.
- **Bridge ownership.** `desktop/bridge/bim_bridge.py` is the engine CLI. It
  redirects `sys.stdout` to stderr and emits its own JSON on `_REAL_STDOUT`.
  Every normal bridge command returns one process result.
- **OCR engine.** `bim_review_engine/bim_engine/ocr_engine.py` wraps
  RapidOCR/ONNX Runtime (`RapidOcrBackend.recognize`) and has manifest/model
  verification, image validation, line limits and an in-process lock.
- **OCR integration.** `ocr_integration.py` plans bounded regions, renders them,
  checks page pixel/time budgets, caches results, runs quarter-turn/deskew
  attempts, writes `ocr_runs`/`ocr_regions`/`ocr_lines`, and recomputes page
  completeness. The page budget is checked only between inference calls.
- **Persistence and recovery.** `ocr_store.py` is the existing OCR status ledger;
  `run_liveness.py` owns the durable run lease/reconciliation; `indexing.py`
  applies the existing source-stat and source-hash guards; `analysis_coverage.py`
  owns user-facing coverage and limitations.
- **Provider/privacy controls.** OCR is local; the OCR child needs no provider
  credential or network transport.
- **User-facing surfaces.** `review_contract.py`, both PDF builders and
  `review_assistant.py` consume the existing coverage/limitation projection.

No second scheduler, generic process manager, OCR pipeline, status ledger or
review database was created.

## 3. Baseline preservation

### Recovery checkpoint

A SHA-256-verified pre-change checkpoint was created **before** any production
edit:

- `C:\Users\goe\Build\_archive\teikningayfirferd\cr29-source-prechange-20261110T211035Z`
- Manifest: `_checkpoint-manifest.json`
- 3,501 entries, 788,455,517 bytes
- HEAD `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`, 306 dirty entries
- Verification: 3,501 entries checked, **0 missing, 0 SHA-256 mismatch**

The earlier external checkpoints (CR25 and the broader CR17 checkpoint) remain
untouched. No `git reset`, `stash`, `discard`, stage, commit, push, tag,
installer build, installation or distribution was performed.

### Existing engineering baseline

The CR28 acceptance record is the reference for the narrow raster/origin path:

- controlled image-only derivative: 300 + 200 + 300 = 800 mm exact;
- changed overall 810 mm → one advisory inquiry (−10 mm);
- ambiguous scale, missing termination, interrupted line, decoy line and OCR
  glyph error refused;
- persisted annotation remains `observed`, `comparison_eligible=0`;
- native and raster readings never mix;
- real source-app evidence: raster coverage rows, advisory evidence, assistant,
  both PDFs, accepted review, zero provider responses.

The 44-sheet structural reference (18 current comparisons / 10 distinct claims,
13 type-level + 5 grid) and the WCU imperial dimensional-chain baseline are
preserved by the untouched native/vector path. The 44-sheet source collection is
not present in this workspace, so a fresh 44-sheet run is **NOT VERIFIED**; the
CR22/CR28 read-only evidence is cited and the OCR wrapper is lazy, so a
native-only run never starts a worker.

## 4. In-scope implementation

1. Add a persistent isolated OCR inference child
   (`bim_engine/ocr_worker.py`, `OCR_INFERENCE_WORKER_VERSION` 1.0.0).
2. Enforce a hard per-inference wall clock; on expiry terminate and reap the
   actual child, never accept the result.
3. Allow a later region/page to continue with a fresh child; bound restarts and
   record explicit withholding after a cap.
4. Keep the child free of DB/provider/network access; watch the parent and exit
   if the parent dies.
5. Preserve the existing completeness/coverage/review contract; force a timeout
   page to `partially_analyzed` and expose the limitation in the contract, PDFs
   and assistant.
6. Preserve native fast-path/warm-cache behavior; no worker when OCR is not
   required.
7. Reconcile the historical Python failures precisely and fix the bounded
   run-liveness socket/import audit regression.
8. Record process IDs, exit/termination evidence, run statuses, persistence,
   performance and regression in a bounded evidence set.

## 5. Explicit non-goals

- No new recognition feature, raster detector, comparator, rule or finding.
- No widening of OCR engineering admission or raster R-J1 eligibility.
- No change to V1/V2, schema v18, `INDEX_RULE_VERSION` 2.9.19, `RULE_SET_VERSION`
  3.12.0, `COVERAGE_VERSION` 1.23.0, `CONTRACT_VERSION` 1.58.0 or
  `ASSISTANT_VERSION` 1.3.14. `REPORT_VERSION` is 1.5.33 **only** because the
  exact hard-timeout limitation must reach the final limitations section of both
  PDF kinds; the concise coverage list alone truncated it.
- No provider, cloud, VLM, OCR model or scheduler change.
- No installer build, installation, release, push, tag or MAIN/PILOT/USB change.
- No claim that a naturally occurring ONNX hang was reproduced or that the
  frozen/installed shell was accepted.
- `ARCHITECTURE_V2.md` is not changed: V2 scheduling, ledger, provider and
  comparison semantics are untouched. The shared OCR adapter boundary is
  documented in `ARCHITECTURE.md` and applies wherever the existing
  `build_ocr_runtime`/offline OCR profile is used.

## 6. Acceptance criteria

- A controlled stall at the backend `recognize` boundary terminates the owned
  Worker Job object (launcher + interpreter) and leaves the region withheld;
  no bare child PID is kill authority.
- A later region succeeds with a new child.
- Repeated stalls stop starting workers at the configured caps.
- A killed parent leaves no orphan child.
- A timeout page is partial, keeps committed evidence and human history, and a
  rerun retries only the withheld work without duplicate claims.
- A changed source is refused before stale OCR writes.
- Native-only and warm-cache paths start no worker.
- Focused OCR, real OCR, audit, Rust, frontend and packaging regressions pass
  except the documented historical baselines.
- The actual source app remains responsive and truthfully presents the
  incomplete OCR page, the preserved raster/native evidence and the assistant
  answer; native Save As/frozen operation are reported as NOT VERIFIED if not
  exercised.
