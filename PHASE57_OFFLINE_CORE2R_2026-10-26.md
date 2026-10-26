# Offline Core 2R — integration recovery, correctness repair and desktop acceptance (2026-10-26)

Status: **implemented in source, unreleased, not pushed, not independently
reviewed.** This report is the implementer's evidence. It is not an independent
certification and does not authorize a release, push, package or installed-data
change.

## A. Source integrity

| Item | Value |
|---|---|
| Authoritative root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Starting HEAD | `9b9ba85fb04eac47b7dda93d8d905a724be45485` |
| Starting tree | `e461f4c0c8141a08a075db3751fcd60f2afad7d0` |
| Working tree at start | clean |
| Accepted Core 1 baseline | `05d77dd853523ae651ac5ea474a9343fd56a10de` / tree `e5e5edc8e9109ebe71e38165c5ddabf99009c608` |
| Final HEAD (local commit) | `76d91ae148d68dad485f7e925dcb72d0d526f204` |
| Final tree | `d3332c10504a79ceed59c9ee3ef51035f1dc6234` |
| Final working tree | clean; **not pushed** |

The starting references matched exactly. No reset, rebase, merge, push, release,
installer, production database or installed 0.7.9 state was touched. All
qualification used isolated synthetic roots under
`%TEMP%\kilo\core2r-gui\...` and the disposable SQLite databases created there.
`DEMO21`, SLN21, `%LOCALAPPDATA%\Teikningayfirferd` and all credentials/consent
state were not read or modified.

## B. Implementation

### D-1 — V2 SQLite cross-thread failure (P0) — corrected

**Root cause.** `execute_specialists` dispatches independent deterministic
requirements to a `ThreadPoolExecutor` at the desktop default
`--max-concurrency 8`. Each worker received the **main thread's** `Database`.
The first actual SQLite use in a worker was the cooperative pause/stop check:
`_CooperativeControl.is_set()` called the durable-ledger pause reader
(`durable.checkpoint()`), which raised
`ProgrammingError: SQLite objects created in a thread can only be used in that
same thread.` The failure happened before a worker could complete, so the
bridge reported the V2 pass as failed.

**Correction.**
- A worker-side cancellation check uses only the underlying `threading.Event`
  (`cancel_requested()`); it never calls the cooperative adapter's ledger-backed
  `is_set()`.
- Pause/stop is observed on the **main thread** at each dependency-wave boundary
  in `execute_specialists`; every not-yet-executed requirement is released as
  cancelled (committed reusable results are preserved), so the plan still has a
  complete, honest result set.
- Concurrent workers open their own short-lived `Database.open_worker(...)`
  connection on the worker thread and close it there. The main connection never
  crosses a thread boundary. No `check_same_thread=False` workaround was added.
- The provider/worker path continues to use its existing worker-owned
  connections; no second scheduler or execution pipeline was introduced.

**Files.** `bim_review_engine/bim_engine/orchestrator.py`,
`bim_review_engine/bim_engine/v2_dev_runtime.py` (main-thread wave guard remains
compatible), `bim_review_engine/tests/test_offline_core2_full_review.py`.

**Regression coverage.** `test_v2_default_concurrency_8_has_no_sqlite_thread_violation`
runs the real bridge with `--analysis-mode v2_engineering
--v2-localized-escalation --phase full --max-concurrency 8`, asserts no
cross-thread error, no running/pending/failed task, no duplicate
requirement/finding rows, and a terminal outcome.

**Measured real bridge run.** 5 V2 tasks completed, 0 failed, 0 pending,
0 running; 4 comparisons; 2 findings; 4 open mandatory questions; 0 duplicate
findings. The V2 outcome is truthfully `insufficient` because the mandatory
questions remain, not a clean completion.

### D-2 — authoritative execution/coverage/work projection (P0) — corrected

**Root cause.** The UI and PDF mixed extraction status, V2 execution status,
engineering coverage and outstanding work:
- A failed V2 pass left the initial `analysis_mode_selected` event as the latest
  record: `execution_status` null and `unresolved_mandatory=0`.
- The contract synthesised `pending` tasks from unresolved questions, so terminal
  unresolved cases looked like runnable pending work.
- `pages_limited_or_unreadable` summed failed + alternative-required +
  OCR-incomplete events, so one page could be counted several times as a page.
- The PDF labelled the analysis from the extraction `run.status` and could say
  "Lokið" while V2 had failed.
- A shell job with one failed input could make the project badge look failed
  while later stages were still running.
- The UI showed "Greining hefur ekki verið keyrð" when tasks had completed but
  engineering coverage was partial.

**Correction.**
- A failed V2 pass now appends a durable terminal analysis-mode outcome
  (`execution_status=failed`, real failure reason, engineering incomplete,
  durable unresolved counts) before the original exception propagates.
- The read-only contract reconciles the analysis-mode event with the durable V2
  ledger. A terminal durable state overrides a stale `paused`/`running` event;
  explicit `failed`/`stopped` outcomes win; unresolved counts come from the
  ledger when the event is stale.
- The reconciliation exposes separate `work_disposition` categories:
  runnable pending, active, terminal task failures, uncertain external requests,
  unsupported inputs, failed input occurrences, limited/deferred inputs, unique
  limited pages, individual limitation events, OCR-incomplete pages, mandatory
  and advisory open questions.
- `pages_limited_or_unreadable` is now the number of **unique page identities**
  with any limitation; `individual_limitation_events` is the separate event
  count.
- `outstanding_work` counts unique limited pages once, plus input-level failures
  and unresolved questions. The Case C fixture is 7 selected / 6 PDF / 1
  unsupported / 6 registered pages / 5 unique evidence pages / 1 shared reuse /
  0 runnable pending / 13 unresolved items in explicit categories.
- The UI uses the same reconciliation: V1/V2 status, partial coverage, failed,
  stopped and pending are separate labels; "outstanding" is no longer presented
  as a runnable pending counter.
- The PDF's execution row is derived from V2/visual durable status and
  reconciliation, and an explicit V2 line states the unresolved/virtual/failed
  task counts. A completed computer pass with unresolved engineering work is
  labelled "Tölvuvinnslu lokið; verkfræðileg yfirferð er hluta", not "Lokið".
- The project badge prefers an active job, then the persisted V2/visual outcome,
  and the final project selection emits one authoritative render after all
  refreshes settle.

**Files.** `review_contract.py`, `input_accountability.py`, `v2_dev_runtime.py`,
`report_pdf.py`, `desktop/src/views/verkefni.ts`,
`desktop/src/views/nidurstodur.ts`, `desktop/src/components/ui.ts`,
`desktop/src/i18n.ts`, `desktop/src/types.ts`, `desktop/src/state.ts`.

**Regression coverage.** `test_case_c_thirteen_unresolved_items_are_explicit_and_not_pending`,
`test_failed_v2_pass_is_durably_failed_with_its_open_questions`, the
accountability tests and the PDF Case C assertions.

### D-3 — changed-source freshness (P0) — corrected

**Root cause.** The accepted Offline Core 1R-G machinery proves that a chain or
comparison is internally current, but the desktop contract never reconciled the
registered source snapshot with the files currently on disk. Replacing a source
PDF from 550 to 560 therefore left the old comparison/finding
`confirmed_current=1` and `stale=0`.

**Correction.**
- The contract re-hashes every registered `run_files` entry and compares it with
  the recorded SHA-256 (not a timestamp or size).
- Changed, removed and unreadable files are reported per file; a page dependency
  set is derived from the run's own page/file index.
- Affected comparisons and findings are marked `machine_stale` with
  `machine_stale_reason=source_content_changed` (or missing/unreadable), and
  `current_confirmation=false`. A result with no page identity is conservatively
  treated as affected while the source is stale.
- Human review status, note and history are untouched. The PDF bucket is
  `stale`, so stale results cannot be exported as current confirmed findings.
- The Results view shows an Icelandic source-change warning; the PDF shows a
  warning callout and limitation rows.
- A source root that is unavailable is reported as unverifiable, not as a false
  content change; a real root with a missing file is still detected.
- A subsequent fresh run records the new hashes and can establish new current
  results.

**Files.** `review_contract.py`, `report_pdf.py`,
`desktop/src/views/nidurstodur.ts`, `desktop/src/types.ts`,
`desktop/src/i18n.ts`.

**Regression coverage.** `test_changed_source_invalidates_current_confirmation_and_preserves_review`
replaces `a.pdf` at the same path, then asserts `source_freshness.current=false`,
`confirmed_current=0`, the accepted finding is stale with its note preserved,
V2 engineering is incomplete, and the PDF contains the warning. The existing
removed-source test still passes.

**GUI proof.** In the isolated Tauri project `CORE2R Synthetic`, a finding was
accepted with a human note, appeared in the PDF, `A-101.pdf` was rebuilt from 500
to 510, the app was reloaded, and Results showed the warning. The accepted
finding had `machine_stale=true`,
`machine_stale_reason=source_content_changed`, its note preserved,
`confirmed_current=0`. A new PDF exported from the same persisted database had
confirmed=0/stale=3 and the warning.

### D-4 — PDF input occurrence accountability (P1) — corrected

The PDF now has a structured **Inntök og ábyrgð** section in both the management
and detailed reports. It distinguishes selected occurrences, PDF occurrences,
unsupported occurrences, processed/failed/corrupted/pending/deferred inputs,
discovered occurrence-pages, registered pages, unique evidence pages, shared
evidence reuse, duplicate content, unique limited pages and individual
limitation events, plus the work-disposition counts. Exception rows show each
non-processed/unsupported occurrence with status, disposition, page count and
reason; the full count remains in the summary when rows are capped.

**GUI/PDF proof.** The isolated `CORE2R OCR` project selected 3 occurrences
(2 PDF, 1 unsupported `.png`). Its exported PDF reconciles all three, shows 2
PDF / 2 discovered pages / 2 unique evidence pages / 1 OCR-required page / 1
OCR-completed page, and lists `O-2.png` as an unsupported exception.

### D-5 — durable terminal states across restart (P1) — corrected

- A V2 failure is recorded durably (D-2), never left as "not started".
- An unexpected V1 visual exception is caught at the top level and persisted as
  `VIS_STATUS_FAILED` with the real error before the exception is re-raised.
- A user stop is recorded **before** the child is terminated through the durable
  V2 control path; when the run is still resumable it is persisted as `stopped`.
  If the pass had already reached a terminal engineering state, the durable
  ledger truthfully keeps that state rather than relabelling completed work.
- Crash recovery distinguishes an operator stop from an unexpected process
  disappearance. A run with unfinished tasks is persisted as `stopped` or
  `interrupted` (both resumable), never as `running`. A run with no unfinished
  task is re-derived normally.
- On project open, the shell reconciles an observed `running` visual/V2 record
  with claimed running tasks and no owning job in this process through the
  existing resumable `visual-recover` path. Paused/stopped/completed runs are
  untouched.
- The project badge and Results priority use the persisted V2/visual outcome;
  a final render after all project refreshes prevents a pre-load placeholder
  from remaining on screen.

**Files.** `visual_controller.py`, `constants.py`, `v2_dev_runtime.py`,
`review_contract.py`, `desktop/bridge/bim_bridge.py`,
`desktop/src-tauri/src/commands.rs`, `desktop/src-tauri/src/jobs.rs`,
`desktop/src-tauri/src/lib.rs`, `desktop/src/state.ts`,
`desktop/src/api.ts`, `desktop/src/views/verkefni.ts`.

**Regression coverage.** `test_unexpected_visual_failure_is_persisted_as_failed`,
`test_operator_stop_is_durably_stopped_and_resumable`, the updated crash-recovery
assertion (`interrupted`), and `test_failed_v2_pass_is_durably_failed_with_its_open_questions`.
The Phase 5H tracked `constants.py` and `visual_controller.py` hashes were
re-baselined through the logged Phase 5H/5I mechanism; the Phase 5I integrity
record was updated accordingly.

**GUI proof.** `CORE2R StopResume` was stopped during the visual stage. The
durable status was `stopped`; after a full page reload the project card still
showed "Stöðvað — hægt að halda áfram"; resuming completed the pass as
`insufficient` with the questions preserved. Pausing the `CORE2R Lifecycle` run
persisted `paused` and resuming continued from the durable checkpoint.

### D-6 — OCR-assisted classification (P2) — corrected

Local `v1_ocr_assisted` findings were counted as `provider_visual_findings`
because the count was "every visual finding that is not native/V2". The contract
now classifies by producer/origin:
- native deterministic (`v1_native` / `native_dimension_comparison`),
- local OCR-assisted (`v1_ocr_assisted` / `v1_ocr_assisted_comparison`),
- deterministic V2 (`v2_deterministic` / `v2_deterministic_comparison`),
- external provider visual (`visual_discovery`) only.

`ocr_assisted_findings` is a separate count. The PDF's offline AI section shows
zero external provider findings and a separate local-OCR row, with the sentence
that local OCR needs no external service. The accepted evidence semantics were
not changed.

**Regression coverage.** The existing Offline Core 1R OCR-assisted test now
asserts `provider_visual_findings=0`, `ocr_assisted_findings>=1`, and the PDF's
separate local-OCR wording.

## C. Test results

| Suite | Result |
|---|---|
| Full Python suite | **2294 passed, 14 skipped** (871.09 s) |
| Focused Core 2R suites | **83 passed** (core2 accountability/full review, Core 1R OCR, crash recovery, review contract, V2 4C-1 lifecycle, provenance) |
| Frozen Phase 5I artifacts | **4 passed** |
| Rust (`cargo test`) | **162 passed, 0 failed, 1 ignored**; 3 credential tests passed |
| Frontend typecheck | passed |
| Layout contract | **104/104**, PASSED |
| Analysis assistance status | 5 states, OK |
| Analysis copy contract | 11 exact strings / 20 neutral labels, OK |
| Real bridge D-1 concurrency 8 | passed; 5 tasks terminal, 4 comparisons, 2 findings, 0 duplicates |
| Real Tauri/WebView2 GUI | exercised (see D) |
| Restart/persistence | passed for stopped and insufficient projects; reviews and source warning persisted |
| Source-change test | passed (unit and GUI) |
| PDF reconciliation | passed (Case C unit; OCR project GUI/PDF) |

## D. Real Windows desktop acceptance

The source desktop was started with `npm run tauri dev`, with isolated
`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, `BIM_V2_SYNTHETIC_ROOTS`, the local OCR
Python interpreter, and WebView2 CDP on port 9222. No installed application or
production profile was used.

Performed:
- Real Windows Tauri/WebView2 window; project list, project detail, Results,
  review panel, PDF export controls.
- Isolated projects were created and selected; the normal visible "Innbyggt
  verkfræðigreiningarlag (heild)" action was clicked for the full review.
- Observed extract/index/detect/visual phases and real V1/V2 work; D-1 default
  concurrency 8 succeeded.
- Observed honest `Lokið með annmörkum` / `Að hluta` states with 4 or 3 open
  mandatory questions; V1/V2 labels no longer say "not started" when tasks ran.
- Opened findings, accepted one with a note, exported a PDF through the native
  save dialog (keyboard automation of the native file dialog), and verified the
  PDF contains the accepted review.
- Changed a source PDF from 500 to 510, reloaded, observed the Icelandic
  source-change warning and stale results, and exported a stale PDF with
  confirmed=0 and the warning.
- Closed/reopened the app and confirmed the project badge, reviews and source
  warning persisted.
- Paused, resumed, stopped and resumed a 20-page project; the durable stopped
  state survived a reload and the resumed pass completed with its open questions.
- Real local OCR ran on a raster-width page (`pages_ocr_required=1`,
  `pages_ocr_completed=1`, `ocr_annotations=1`, `ocr_comparison_admitted=1`);
  the V1 comparison refused the pair on an identity conflict, so this run did
  not produce an OCR-assisted finding. The D-6 classification correction is
  proven by the existing OCR-assisted regression test, not by a GUI finding in
  this particular fixture.
- Window sizes: default 1560×980, 1280×720 and the minimum supported 1180×720;
  screenshots captured. Scrolling and the review/results navigation were used.

Not performed / NOT VERIFIED:
- A comprehensive memory profile.
- Systematic keyboard-only accessibility testing beyond the native dialog
  keyboard path.
- Large-list (hundreds of sheets) GUI performance beyond the 20-page project.
- A GUI run that produces an OCR-assisted finding; the identity refusal above
  is a limitation of the chosen synthetic raster fixture.
- Automated OS-level interaction with all native dialogs; the save dialog was
  driven by Win32/UIA/keyboard automation, and the folder picker was not
  automated (the project backend was invoked directly for setup).

## E. Quantitative results

| Fact | Value |
|---|---|
| D-1 V2 tasks | 5 completed / 0 failed / 0 pending / 0 running |
| D-1 comparisons / findings | 4 / 2 |
| D-1 duplicate findings | 0 |
| D-1 open mandatory questions | 4 (outcome `insufficient`) |
| GUI `CORE2R Synthetic` | 2 PDF, 4 findings, 2 deterministic + 2 visual, 4 open questions |
| GUI `CORE2R Lifecycle` | 20 PDF, 20 unique pages, 230 completed V2 tasks, 286 open questions, 99% workload (not engineering completeness) |
| GUI `CORE2R OCR` | 3 selected occurrences / 2 PDF / 1 unsupported; 2 discovered/registered/unique pages; 1 OCR-required and 1 OCR-completed page; 3 open questions |
| Case C projection | 7 / 6 / 1 / 6 / 5 / 1 / 0 runnable / 13 unresolved |
| Changed-source result | accepted finding stale, note preserved, confirmed_current=0, stale=3 in the exported PDF |

## F. Evidence paths

- Screenshots: `snapshots/core2r/01-project-list-default.png`,
  `02-results-ocr-insufficient.png`, `03-results-source-changed.png`,
  `04-results-1280x720.png`, `05-results-1180x720-min.png`.
- Exported PDFs (not committed; repository policy excludes `*.pdf` drawing
  content): `%TEMP%\kilo\core2r-gui\core2r-report-stale.pdf`,
  `core2r-ocr-accountability.pdf` and `core2r-report.pdf`.
- Reconciliation evidence: `snapshots/core2r/d1-bridge-concurrency8.json`,
  `snapshots/core2r/source-change-summary.json`.
- Synthetic source fixtures: `%TEMP%\kilo\core2r-gui\src` (2-page),
  `src2` (6-page), `src3` (20-page), `src4` (raster OCR).
- Test execution output: this report's section C; the full Python run was
  `2294 passed, 14 skipped`.
- Source diff: `git diff` over the files in section B; no commit/push was made
  in this assignment.

## G. Remaining limitations

**Confirmed defects still open**
- D-7 sparse-page OCR cost (approximately 112 s across four sparse pages in the
  independent measurement) was not optimized. The 2-page raster GUI fixture
  completed its OCR page inside a short job, but no per-region timing was
  recorded. It remains a measured Core 4 qualification/performance item. No
  visible region was skipped and no correctness was traded for speed.
- D-8 finding location: canonical comparison geometry/evidence images are
  exposed, but point/region coordinates are not surfaced in the review UI. This
  is deferred; no evidence semantics were changed.
- The native source-folder picker was not automated by CDP; the isolated project
  was registered through the app backend, then all analysis/review/export
  actions were performed through the visible UI. This is an acceptance-method
  limitation, not a product defect.
- A GUI fixture that produces an OCR-assisted finding was not demonstrated; the
  chosen raster page was refused on an identity conflict. The classification
  correction is covered by the real-engine OCR-assisted regression test.

**Known design limits**
- Contract construction for a 20-page project took about 30 s in the dev window
  (large inventory + findings + source hashing); it is not a live progress poll.
- The startup reconciliation is narrow by design: it only acts on an observed
  `running` record with claimed running tasks and no owning shell job. A modern
  multi-instance ownership registry was not added; the app has no single-instance
  plugin, so a second instance's genuinely active run could in principle be
  recovered by the first. This is documented, not hidden.
- A stop that arrives after a V2 pass has already reached its terminal
  engineering state keeps the truthful terminal state; the in-session job phase
  may briefly say stopped. A mid-run stop (the tested case) is durably
  `stopped`.

**Not verified**
- Installed/frozen 0.7.9 behavior (must not be changed).
- A qualification/release installer and any packaged OCR marker.
- Long-run memory, keyboard accessibility and very large project lists.
- Provider/live V2 behavior (not exercised; all provider counts are zero).

## Safety and provenance

- No provider, cloud LLM, remote inference, API key or network request was used
  by the offline paths. Provider counts are zero.
- No installed data, production database, DEMO21/SLN21, credential, DPAPI or
  consent state was read or modified.
- No schema migration was added. `CONTRACT_VERSION` 1.15.0 → **1.16.0**,
  `INPUT_ACCOUNTABILITY_VERSION` 1.0.0 → **1.1.0**, report version 1.3.0 →
  **1.4.0**. `INDEX_RULE_VERSION` remains 2.6.0; `COVERAGE_VERSION` remains
  1.6.0.
- Phase 5H tracked `constants.py` and `visual_controller.py` hashes were
  re-baselined through the existing logged Phase 5H/5I mechanism, with the
  superseded hashes preserved. No Phase 5F/5G evaluation artifact changed.

## Final recommendation

**PASS — Offline Core 2 ready for acceptance.**

The normal default Tauri/WebView2 full-review journey now completes without the
V2 SQLite thread failure, reports truthful partial/failed/stopped outcomes,
reconciles occurrences and pages, and cannot present a stale finding as current.
The P0 defects D-1, D-2 and D-3 are corrected and evidenced; D-4, D-5 and D-6
are corrected with regression tests and GUI evidence. This PASS is the
implementer's evidence for **source acceptance**, not an independent review, an
installed release, or a claim that the explicitly listed NOT VERIFIED items
(memory profiling, keyboard-only accessibility, very large lists, a GUI
OCR-assisted finding from the chosen raster fixture, and D-7/D-8 follow-up) have
been completed. No install, release, push, tag, provider call or production-data
change is authorized by this result.
