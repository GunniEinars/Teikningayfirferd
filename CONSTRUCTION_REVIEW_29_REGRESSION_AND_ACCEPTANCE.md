# CONSTRUCTION REVIEW-29 — REGRESSION AND ACCEPTANCE EVIDENCE

> **SUPERSEDED IN PART BY CR29-R3 (2026-11-11).** The launcher-only containment
> and the runner 1.0.1 summary accounting in this record are corrected in
> `CONSTRUCTION_REVIEW_29_R3_CONTAINMENT_CORRECTION.md`,
> `snapshots/construction_review_29_r3/` and the regenerated
> `snapshots/construction_review_29/suite-summary-corrected.json`. Preserve this
> record as history.

**Status:** source-implemented, uncommitted, unreleased, not independently
reviewed.

## 1. Focused CR29 failure injection and process lifecycle

Command:

```
cd bim_review_engine
..\.venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_29_ocr_timeout.py -q
```

Result: **6 passed in 21.60 s** (final tree).

The tests cover normal inference, one hard-timeout termination, a later
successful region/child, repeated-timeout caps, parent-death orphan cleanup,
page-level withholding/rerun/review preservation, changed-source refusal and the
native fast path. The actual child interpreter PID as well as the launcher PID
is checked dead after a timeout and after close.

Process probe (latest):
`snapshots/construction_review_29/data/process-probe.json`.

- Timeout at 0.8 s: launcher 15120 / interpreter 6752; `job_object=true`,
  `worker_child_alive=false`; both `pid_alive=false` immediately after
  termination; `last_worker_exitcode=1`; code `inference_timeout`.
- Second region: launcher 19156 / interpreter 22816; one result line;
  `worker_starts=2`; all four PIDs dead after close.
- Bounded repeat: 4 requests â†’ 2 starts, 2 timeouts, 2 kills, no third start;
  `pid_history_alive` empty for both histories; explicit `disabled_reason`.

## 1a. Adversarial review corrections

The CR29 local review found two critical and four warning issues plus one staging
suggestion. All were corrected in the existing architecture and covered by
focused tests:

- termination authority is an owned Windows Job object (`TerminateJobObject`)
  containing the launcher and interpreter; no child PID is kill authority. A
  poisoned-PID sentinel test proves an unrelated process survives; the job handle
  / `KILL_ON_JOB_CLOSE` is the parent-death guard, and the child watches its
  parent, launcher and own actual parent.
- every worker start **attempt** consumes the per-page/per-run budget, including
  Popen failure, startup timeout, protocol failure and invalid identity; the
  focused cap test stops at 3 attempts with `worker_starts=0`.
- the child environment is scrubbed with the redaction secret vocabulary plus
  explicit provider-consent/test variables; the env-probe test sees zero keys.
- startup refusal captures stderr before cleanup; `stderr_tail()` tolerates a
  closed handle; startup timeout maps to `INFERENCE_TIMEOUT` with
  `phase="startup"`.
- a timeout stops all rotation/deskew attempts for the region; actual
  terminations are counted; a retained earlier read is noted separately from a
  withheld region.
- identical image data is staged once and reused across rotations
  (`staged_images=1`, `staged_reuses=3` in the focused test).

The corrected file is **13 passed** in 22.6 s. The pre-fix suite JSON was
preserved as `suite-isolated-pre-fix.json`; the corrected full-suite rerun is
recorded below.

## 2. Existing OCR regression

```
python -m pytest tests/test_ocr_integration.py tests/test_ocr_remediation.py tests/test_ocr_engine.py -q
python -m pytest tests/test_construction_review_28_real.py -q
python -m pytest tests/test_offline_core1_real.py -q
```

Results:
- focused OCR integration/remediation/engine: **54 passed, 1 skipped**;
- CR28 real raster chain: **2 passed** (through the isolated worker);
- Offline Core 1 real: **2 passed** (through the isolated worker).

The real OCR path produces the same CR28 exact/contradictory chain evidence
through the child: worker startup ~1.6–2.6 s, 4 inferences per image-only page,
no timeout on normal input.

## 3. Historical Python failure reconciliation

The CR28 full suite reported 3,407 passed / 10 skipped / 16 failed. CR29
investigated all 16.

### 3.1 Run-liveness `socket` audit — FIXED

`bim_engine/run_liveness.py` imported `socket` only for the local hostname. The
package audit forbids a network-transport import outside provider adapters. It
now uses `platform.node()`, preserving liveness metadata without a network
import. The full suite confirms `tests/test_detection.py` **15 passed** and
`tests/test_run_liveness.py` **15 passed** (the focused audit selection was 16
tests including the audit test).

### 3.2 Stage 3 real OCR — 15 observed failures, NOT a CR29 regression

Standalone command: `python -m pytest tests/test_ocr_stage3_real.py -q`
(845.61 s): **15 failed, 8 passed**. The later corrected isolated full-suite run
of the same file (948.7 s, runner 1.0.2) reported **12 failed, 11 passed**,
matching the CR28 historical count. The 12/15 difference is OCR tile/ordering nondeterminism, not
a wrapper change; the direct-vs-isolated A/B below is the authority.

Failure families (all from the file):
- 13 identity expectations: `full_identifier` is `None` although the OCR text is
  read (A3, A1, A0, long identifier, Icelandic label, 90/180/270 rotation,
  skewed, mixed native/rotated, rotated provenance, degraded deskew, deskew
  disabled).
- `test_real_in_collection_reference_resolves`: reference is
  `resolved_self`, expected `resolved_unique`.
- `test_real_rotated_reference_is_extracted`: reference `None`.

A direct-vs-isolated A/B on `test_real_raster_a3_titleblock_is_read` produced
**identical OCR line text** and the same `None` identity in both modes:

```
isolated lines: AWING NO., 101, VISION, ALE, 50, DRAWING NO., A-101, REVISION, C, SCALE, 1:50
direct  lines:  AWING NO., 101, VISION, ALE, 50, DRAWING NO., A-101, REVISION, C, SCALE, 1:50
identity: None in both modes
```

The root cause is the OCR identity authority: body-plan OCR evidence is not
identity authority, and the OCR-only spatial/labelled-field qualification
requires `field_context`/a labelled field. The printed value `A-101` is present
but the identity layer refuses to promote it. This is a real OCR identity
coverage limitation (no false identifier is produced), not a worker-runtime
change. The CR28 total of 12 vs the current 15 is consistent with pre-existing
OCR tile/ordering nondeterminism; the direct/isolated A/B shows the wrapper is
not the cause. No assertion was weakened or removed.

### 3.3 Verkís real OCR — 2 failures, NOT a CR29 regression

`test_real_drawing_verkis_regression.py`: **2 failed, 9 passed**. Both failures
are because `group_text_runs` merges the adjacent title-block rows into
`VERKFANG 17184TEIKNING`, so `_run_is_label` does not recognize a label and the
spatial OCR candidate is refused by the labelled-field authority policy. The
number is read but identity is withheld. This is the same OCR identity
limitation; it is not caused by CR29 and no assertion was weakened.

### 3.4 Stage 4B2R coverage expectation — STALE TEST RECONCILED

`test_inapplicable_pairs_do_not_downgrade_completed_coverage` asserted the
pre-CR26 overall status `analyzed_with_no_reportable_findings`. The authoritative
coverage contract truthfully reports `partially_analyzed` because this fixture
also has supported-but-unevaluated rule families (R-C1/R-G1) and no
discipline-specific check. The test now asserts:
- the native comparison remains `engineering_complete=True`,
- `engineering_rules == "complete"`,
- the overall status is `partially_analyzed`,
- the explicit `R-C1/R-G1` / not-evaluated limitation is present.

This is a test-contract reconciliation, not a weakened production assertion.
The full suite confirms `tests/test_stage4b2r_remediation.py` **27 passed**.

## 4. Full isolated Python suite

Command:

```
cd bim_review_engine
..\.venv-ocr\Scripts\python.exe tools\run_suite_isolated.py \
  --json ..\snapshots\construction_review_29\suite-isolated.json --timeout 1800
```

Result (corrected runner 1.0.2, final tree): **288 files, 3,482 passed,
37 skipped, 14 failed, 0 errors, 0 crashed files, 0 timed-out files,
2,841.8 s**. The runner executes each file in a fresh process; it is **not** a
single-process full-suite claim. The only nonzero files are:
- `tests/test_ocr_stage3_real.py`: **12 failed, 11 passed** (948.7 s);
- `tests/test_real_drawing_verkis_regression.py`: **2 failed, 9 passed**.

The 14 failures are the historical OCR identity/reference family. The socket
audit and the Stage 4B2R stale expectation are fixed.

**Runner-count correction.** The first full-suite runner (1.0.1) parsed only the
first pytest summary token, so `12 failed, 11 passed` was recorded as
`0 passed, 12 failed` and skipped counts in failing files were missed. The raw
1.0.1 totals were 3,455 passed / 10 skipped / 14 failed. The per-file summaries
add 20 missed passed tests (11 + 9) and 27 missed skips. The parser is fixed in
`bim_review_engine/tools/run_suite_isolated.py` 1.0.2 (`SUMMARY_TOKEN_RE`
collects every count regardless of order), and the final corrected run above
reports 3,482 passed / 37 skipped. The pre-fix run is preserved as
`suite-isolated-pre-fix.json` / `suite-summary-pre-fix.json`. No test was
skipped, weakened or removed by this correction.

## 5. Rust, frontend and packaging

- Rust: `cargo test` â†’ **179 passed, 0 failed, 1 ignored**, plus **3** integration
  tests passed.
- Frontend: `npm run typecheck` passed; `npm run test:layout` **146/146**;
  `test:analysis`, `test:analysis-copy`, `test:assistant-context` passed.
- Packaging: `release_publish.tests.ps1`, `qualification.tests.ps1` and
  `toolchain.tests.ps1` passed. `workspace_paths.tests.ps1` has the documented
  environment-only failure for the third accented sibling
  `Yfirferð teikninga númera snúa`; the guard still refuses that sibling and no
  directory was deleted or protection relaxed.

## 6. Performance and memory

Same-machine A/B on the controlled clean raster page
(`data/performance-compare.json`):

| Mode | Total | OCR duration | Inferences | Startup |
|---|---:|---:|---:|---:|
| Isolated child | 14.500 s | 14.349 s | 4 | 1.531 s |
| Direct in-process | 12.910 s | 12.840 s | 4 | n/a |

Isolation overhead: **~1.59 s (12.3 %)**, dominated by child startup; staging
reuse recorded 3 images / 1 reuse for the four inferences. Earlier runs measured
8.3 % (21.805 vs 20.139 s) and 23.2 s / 2.26 s startup; the absolute overhead is
1.5–2.3 s. Native-only pages start no worker.

Memory (`data/memory-tree.json`, recursive tree monitor): launcher 11.2 MiB,
descendant peak 675.9 MiB, combined peak **687.1 MiB**. This is not a strict
comparison with the CR28 in-process 844.2 MiB figure (different measurement
method), but it is not an increase on the same controlled page.

## 7. Actual source-app acceptance

Environment: actual Tauri/WebView2 debug source app, isolated
`BIM_APP_ROOT=<temp>\kilo\cr29\gui\app`,
`BIM_ENGINE_DATA_ROOT=<temp>\kilo\cr29\gui\engine`, isolated WebView2 profile,
CDP 9343. Fixture built by the production extract â†’ index â†’ detect path:
native 300+200+300=800 sheet, exact image-only raster chain, changed 810
image-only raster chain, and one raster page with a persisted hard-timeout
region. The R-J1 finding was accepted before the UI run.

`snapshots/construction_review_29/native-acceptance.json`:

- Results: project name, **4 drawings / 4 pages**, 1 finding,
  **Hlutaþekja**, the exact timeout limitation in "Takmarkanir greiningar (23)",
  3 continuous chains, 2 raster chains, 1 disagreement, R-J1, accepted status.
- Finding: R-J1 advisory wording, raster authority, accepted reviewer
  `cr29-acceptance`, preserved after page reload and after a full
  application-process restart (the final post-fix acceptance was run against the
  restarted app, same isolated DB).
- Assistant: answer explicitly says partial coverage, OCR pages, 0
  geometry-corroborated/0 comparison-eligible OCR values, no VLM; no invented
  clean result.
- Control: the copied CR28 project still shows its raster evidence.
- Diagnostics: **0 console errors, 0 page errors, 0 failed requests**.
- The app remained responsive at 1280Ã—800.

Both production PDF kinds were built from the same persisted fixture via the
normal report builder:

- management: 5 pages, 1 included finding, `Hlutaþekja`, timeout limitation;
- detailed: 6 pages, 1 included finding, 3 chains / 1 disagreement, timeout
  limitation;
- `REPORT_VERSION` 1.5.33.

Native Save As through the GUI save dialog was **not automated** for CR29; the
report builder proof is backend/native-engine, not a native save-dialog claim.

## 8. Frozen Python bridge and packaging compatibility

The mechanism is compatible by construction:

- the frozen bridge re-enters the same executable via the private
  `--ocr-inference-worker` sentinel before argparse;
- `bim_bridge.spec` uses `collect_submodules("bim_engine")`, so
  `bim_engine.ocr_worker` is included;
- the approved three-model OCR payload is already bundled; the child loads the
  same verified model directory/manifest and the frozen qualification check
  remains authoritative;
- the child is a normal `subprocess` (no multiprocessing `freeze_support`), uses
  `CREATE_NO_WINDOW`, inherits the desktop Job object, and has its own
  parent-handle watch;
- provider credentials and visual-test env vars are filtered from the child.

No frozen build, installer or installation was performed in CR29 (not
authorized). Frozen/installed GUI, native Save As, clean install/upgrade and a
genuine ONNX hang remain **NOT VERIFIED**.

## 9. Remaining blockers and next priority

- Real ONNX hang frequency/cause is unproven; the boundary is proven with a
  controlled backend stall.
- Rendering/PyMuPDF native calls remain outside this boundary.
- OCR identity coverage (Stage 3/Verkís body-role, merged-label and
  labelled-field authority) is a real Engineering BETA limitation; it is not a
  CR29 regression and should be a separate bounded identity slice if prioritized.
- 44-sheet source collection is unavailable in this workspace; the native
  baseline is preserved by the lazy path and cited from CR22/CR28 evidence.
- Frozen/installed delivery and native Save As are not accepted for CR29.

The next Engineering BETA priority is **meaningful native-vector multidisciplinary
engineering checks and independent professional evaluation**, not further raster
detector refinement or an unlimited OCR identity workstream.

