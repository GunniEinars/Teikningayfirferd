# WP8-R â€” Runtime reliability, OCR performance and final candidate qualification

Record date: 2026-10-31. Repository:
`C:\Users\goe\Build\Formatting\YfirferÃ° teikninga nÃºmera sniÃ°a`.

This is a bounded correction and acceptance package, not a new feature phase. It
keeps the existing deterministic engineering architecture and makes no schema,
comparator, provider, OCR-model, installer-policy or installed-data change.

## 1. Source baseline

| Item | Value |
|---|---|
| Pre-change HEAD | `ade4fad` |
| WP8 commits inspected | `894e5a0`, `a1f43d8`, `ade4fad` |
| Working tree before work | clean |
| WP8-R source checkpoint | `ad8ead8fda19a23121d175c001a19c3afc1388df` |
| Source tree at build start | clean; no untracked evidence in the repository |
| Engine version | 0.4.0 |
| Contract version | **1.30.0** (run-status vocabulary) |
| Schema | v18 (unchanged) |
| `INDEX_RULE_VERSION` | 2.6.0 (unchanged) |
| Python | 3.12.10 |
| Build toolchain | PyInstaller 6.22.3, hooks-contrib 2026.9, Rust 1.97.1, Tauri CLI 2.9.6, NSIS 3.11 |

Machine-readable baseline: `snapshots/wp8r/source-baseline.json`.

The only version change is `CONTRACT_VERSION` 1.29.0 â†’ 1.30.0, because the review
contract now exposes the truthful core-run states `stopped`, `interrupted` and
`partial`. The persisted schema and all engineering rule versions are unchanged.

## 2. Risk-to-code map

| Risk | Owner in the current code | WP8-R correction |
|---|---|---|
| Core run left `running` after a killed pre-V2 worker | `runs.status` is finalized only at the end of `ProcessingController.process`; the shell `jobs.rs` only recovered the visual ledger | durable worker lease (`run_liveness.py`), `run-recover` bridge command, post-job shell call, startup/project-open reconciliation |
| OCR page cost unbounded | `ocr_integration.integrate_page_ocr` loops planned regions without a wall-clock ceiling | per-page OCR time budget, checked at safe region boundaries, explicit partial page |
| Long-lived Python | one `bim_bridge` child per pipeline step; the shell job object owns the children | no long-lived worker; per-step containment plus the new recovery path |
| Dirty-built acceptance | `build_release.ps1` qualification channel | clean source checkpoint, clean OCR qualification build, installed-candidate hash verification |
| Save As automation writing outside the isolated root | UI automation only | reusable `save_as_guard.ps1`; test proves fail-closed outside the root |
| Stop/resume ambiguity | shell `stop_analysis`, V2 durable control, visual recovery | core statuses are now distinct; pre-V2 stop/resume exercised on the installed candidate |

## 3. R1 â€” interrupted/crashed runs

### Root cause (PROVEN by code and runtime)

`ProcessingController.process` sets `runs.status = running` and only returns to
`completed`/`failed` at the end of `_finalize_run_status`. When the extraction
child is killed (Stop, Task Manager, app termination, power loss), no component
reaches that finalizer. The visual ledger has its own recovery command, but the
core run row had no owner after the process disappeared. WP8 observed exactly
that permanent `running` row.

### Implemented correction

* `bim_engine/run_liveness.py` writes a small durable worker lease under
  `<engine_data>/run_leases/<run_id>.json` for the extraction step. A daemon
  heartbeat refreshes it every 5 s. The lease carries liveness metadata only:
  no engineering result and no review state.
* `processing`/`indexing` evidence is untouched. Reconciliation writes only
  `runs.status` and one append-only `run_reconciled` event.
* `desktop/bridge/bim_bridge.py` gains `run-recover --outcome
  probe|completed|stopped|interrupted|failed`.
* `desktop/src-tauri/src/jobs.rs` calls `run-recover` after the shell job ends:
  * `Completed` â†’ `partial` if unresolved extraction work remains;
  * `Cancelled` (operator Stop) â†’ `stopped`;
  * worker/app failure â†’ `interrupted`;
  * cooperative Pause â†’ no call.
* `desktop/src-tauri/src/commands.rs` adds `reconcile_interrupted_run`, which
  refuses while this shell owns an active or paused job and otherwise asks the
  engine for a `probe`.
* `desktop/src/state.ts` calls that command on project selection when the core
  run is `running` and no job is active. The engine still checks the lease, so a
  live worker in any process is never stolen.
* A reconciled run clears `completed_at`; `interrupted` can never retain a
  previous pass's completion timestamp.
* A missing lease is the legacy path. A recent run is left alone; only a run
  older than the stale threshold is reconciled, so a transient UI disconnect or
  a just-started legacy run cannot be mislabelled.

### Evidence

| Test | Result | Evidence |
|---|---|---|
| Active worker mistaken for stale | `probe` returned `changed:false`, `reason:"an active worker owns this run"`, live PID/heartbeat | `r1-crash-recovery.json`, `installed-r1.json` |
| Real frozen-process kill | installed `bim_bridge.exe` killed mid re-extraction; run marked `interrupted`, `completed_at:null` | `installed-r1.json` |
| Source-process kill | extraction child killed; same truthful result; accepted review preserved | `r1-crash-recovery.json` |
| App termination/restart | after restart the project card showed **â€œRofiÃ° â€” hÃ¦gt aÃ° halda Ã¡framâ€**, DB `interrupted`, one `run_reconciled` event | `app-restart-recovery.json` |
| Retry after interruption | extract/index/detect retried; page, finding and comparison counts unchanged | `installed-r1.json` |
| Duplicate prevention | 44 run pages/44 pages before and after; 1 finding before and after | `installed-r1.json` |
| Reviewer decisions retained | accepted review and note preserved through crash and retry | `r1-crash-recovery.json` |
| Idempotence | a second reconciliation is a no-op; only one event | `test_run_liveness.py` |
| A crash is not completion | every interrupted case has `status=interrupted`, `completed_at=null` | tests + evidence |

Tests: `bim_review_engine/tests/test_run_liveness.py` (unit and controller retry),
`test_bridge_commands.py::test_run_recover_marks_an_abandoned_run_and_is_idempotent`,
and the real scripts above. The live-worker unit test uses the production
`lease_liveness` and the production Windows-safe PID probe.

## 4. R2 â€” OCR performance on large raster pages

### Measured bottleneck (PROVEN on the WP8 raster corpus)

| Measurement | Result |
|---|---|
| Model initialization | ~3.7 s once per OCR runtime (not repeated per region) |
| Region render (200 dpi) | ~0.1â€“0.5 s |
| PNG decode | ~0.03â€“0.08 s |
| Blank/sparse pre-check | < 0.01 s |
| One 2000-px body-region inference | ~4â€“8 s |
| Production-path 4-page raster plan | 451 s, 24/13/19/25 inferences/page |
| Installed `ocr_runs` durations | page 1 151 s, page 2 186 s, page 3 197 s (page 4 stopped in WP8) |
| Dominant cost | ONNX text detection/recognition, not rendering, decoding or model startup |

The 13 planned regions per A1 raster page are the existing bounded plan. The
rotation loop is necessary: the stored runs selected 0Â° and 180Â° reads, and a
sideways scan needs 90Â°/270Â°. The title-block prior is already capped at 4 MPx.

### Optimizations investigated and rejected (with evidence)

| Candidate | Measured result | Decision |
|---|---|---|
| 150 dpi instead of 200 dpi | loses text and identifiers; the 200 dpi title-block pick `C10.031` is not recovered at 150 dpi | **rejected**; `ocr-dpi-summary.json` |
| Per-page orientation hint | changed recognised text on the same regions, no reliable gain | **rejected**; `ocr-orientation-hint-experiment.json` |
| More ONNX intra-op threads | 6 threads ~11% faster than 4 in one run, 8/12 slower; not repeatable | **rejected**; `ocr-thread-experiment.json` |
| Crop to the title block only | would discard body OCR evidence that the current product surfaces | **rejected**; prohibited by the brief |
| Reuse model initialization | already reused; only one initialization per pass | no change needed |
| Repeated unchanged crops | already content-addressed in `ocr_cache` | no change needed |

### Implemented bounded correction

`Config.ocr_page_time_budget_s = 300.0` (0 disables) bounds one page's OCR pass
at a safe region boundary. On expiry:

* completed regions remain persisted;
* the remaining planned regions stay pending and a later pass resumes them;
* the page is reported as partially analyzed/unread, never fully analyzed;
* the index pass records an explicit limitation and leaves the page pending.

The installed Results view now states the real expectation: â€œStÃ³r skÃ¶nnuÃ° blÃ¶Ã°
geta tekiÃ° nokkrar mÃ­nÃºtur. Hver sÃ­Ã°a er takmÃ¶rkuÃ° viÃ° 300 sekÃºndur; ef Ã¾vÃ­ er
nÃ¡Ã° er afgangurinn skrÃ¡Ã°ur sem takmÃ¶rkun, ekki sem fullur lestur.â€

This is a **bounded limitation with truthful reporting**, not a claim of a
speed-up. Normal pages measured 151â€“197 s, so the default ceiling does not
change their behaviour; it only prevents a pathological page from running
unbounded. No OCR evidence was discarded and no engineering comparison was
created from OCR text alone.

### Known OCR quality finding (not changed in this slice)

On one body tile the backend classifier read the drawing number correctly in the
upright orientation (`C10.031`) while the stored 180Â° candidate read `C10031`.
The scoring path is outside WP8-R and was not changed. This is recorded as a
remaining OCR-quality risk, not as a comparison or identity change.

## 5. R3 â€” long-lived Python process risk

### What the installed application actually does (PROVEN)

* Every pipeline step is a separate `bim_bridge` invocation spawned by
  `jobs.rs`; the Tauri process hosts no Python.
* The shell assigns the child to a Windows Job Object with
  `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, so a shell crash kills the child.
* A child that exits unexpectedly is detected by the existing `try_wait` /
  `status.success()` path; the job reports failure and the new `run-recover`
  marks an abandoned core run.
* No worker is reused across projects. A new Full Review starts new processes.

### Controlled repetition (5 full reviews, 44 native sheets)

| Metric | Result |
|---|---|
| Repetitions | 5 |
| Steps per review | extract, index, detect, visual |
| Step exit codes | all 0; no crash |
| Process tree per step | 2 in the source venv (launcher + interpreter); the installed frozen `bim_bridge.exe` is one process per step |
| Peak working set | ~417 MB (index/OCR step) |
| Long-lived worker across projects | none |
| Historical `0xc0000005` root cause | **not resolved**; not reproduced in this bounded repetition |

Evidence: `stress-process-boundary.json`. This is a controlled repetition test,
not a proof that the historical access violation is fixed. Containment is
sufficient for controlled technician acceptance because a crash is confined to
one step process, the shell reports failure, no completed status is fabricated,
and retry is idempotent. Release-grade certification of the historical crash
still requires a root cause or a much longer soak.

## 6. R4 â€” clean candidate qualification

### Build identity (PROVEN)

| Item | Value |
|---|---|
| Source commit | `ad8ead8fda19a23121d175c001a19c3afc1388df` |
| Build ID | `qual-wp8r-2026-10-31` |
| Qualification ID | `wp8r-2026-10-31` |
| Channel / mode | qualification / installed |
| Installer | `Teikningayfirferd-Setup-0.5.3-qual-wp8r-2026-10-31-x64.exe` |
| Installer bytes / SHA-256 | 122,094,056 / `F8040E29902039C3CB342F7E70DB399E770ED4E381476FBF002EBA2E3946DD02` |
| Main executable SHA-256 | `CAE63DD37EA816F7726E691EBA55E241BF7C6FC10BD3093BDBC965377ABC03CB` |
| Engine `bim_bridge.exe` SHA-256 | `87ACC4D2C4AA8E878D49DAA205898D99800917B215E383DC3F0213E5F26C017A` |
| Engine tree SHA-256 | `7d2fd7c6a7fbc38409b0fac8274b1a7b5a279ddd1d6f18813538f7a6d8f03e12` |
| Engine files | 128 |
| OCR qualification | `-QualificationOcr`; marker v1.1.0; models `ppocrv6-small-onnx-rapidocr-3.10.0` |
| Installed root | isolated `%TEMP%\kilo\wp8r\install` (not the production 0.8.3 location) |
| Hash verification | installed executable and engine matched the build manifest exactly |

Machine-readable: `snapshots/wp8r/installed-candidate.json` and
`dist/qualification/wp8r-2026-10-31/build-manifest-qual-wp8r-2026-10-31.json`.

### Installed acceptance matrix

| Item | Result | Evidence |
|---|---|---|
| Application launch | **VERIFIED** â€” Tauri/WebView2 window, isolated app/data/webview roots | UI dump + `installed-candidate.json` |
| New project creation | **VERIFIED** â€” wizard, native folder selection, manual metadata | installed native project |
| Native folder selection | **VERIFIED** â€” 44 PDFs, 7.7 MB, no subfolders | UI |
| Native Full Review | **VERIFIED** â€” 44/44 pages, 2,983 native annotations, 4 OCR pages, 13 comparisons, 1 deterministic finding, 43 open conditional items | `installed-reference-summary.json` |
| Results and evidence navigation | **VERIFIED** â€” Results view, comparisons table, finding row, two-sided review workspace | UI |
| Reviewer decisions | **VERIFIED** â€” accepted finding with note; revision 1; history shows `Ã“yfirfariÃ° â†’ SamÃ¾ykkt` | UI + `report-checks.json` |
| Grounded review assistant | **VERIFIED** â€” â€œVar OCR notaÃ°?â€ answered from persisted data: 4 of 4 OCR pages, 0 OCR dimension text, no external provider | UI |
| Image-only review | **VERIFIED at the installed engine boundary** â€” 2/2 pages, 2/2 OCR completed, 0 comparisons, explicit native/OCR limitations | `installed-image-mixed.json` |
| Mixed review | **VERIFIED at the installed engine boundary** â€” 4 pages, 2 OCR pages completed, 0 comparisons, 2 findings, explicit limitations | `installed-image-mixed.json` |
| PDF builder | **VERIFIED** â€” 45-page detailed report, 1 included finding, 12 evidence images, 0 unavailable, SHA-256 recorded | `report-checks.json` |
| Native PDF Save As dialog | **NOT VERIFIED** â€” see Â§8 | â€” |
| Offline/provider-free operation | **VERIFIED for the installed full review** â€” UI states no external request; 0 external requests/responses; no VLM; no API key | UI + `installed-reference-summary.json` |
| Stop during real processing | **VERIFIED** â€” stop during pre-V2/index; UI `StÃ¶Ã°vaÃ° â€” hÃ¦gt aÃ° halda Ã¡fram` | Â§9 |
| Restart and recovery | **VERIFIED** â€” startup/project-open reconciliation marked an abandoned run `interrupted` | `app-restart-recovery.json` |
| V2 resume | **PARTIALLY VERIFIED** â€” durable resume was idempotent; a mid-pass UI stop was not captured | Â§9 |
| Native Save As isolation | guard **VERIFIED**; dialog automation **NOT VERIFIED** | Â§8 |

The installed full review completed with **â€œLokiÃ° meÃ° takmÃ¶rkunumâ€** because 43
open conditional items remain. That is the truthful status, not a failure.

## 7. Engineering regression

Installed candidate, 44-sheet native reference:

| Invariant | Result |
|---|---|
| Drawing identities | **44 / 44** with a printed number |
| Native annotation rows | **2,983** |
| Verified/ambiguous/refused/observed/partial | 943 / 1,650 / 165 / 217 / 8 |
| Saved comparisons | **13**, all `equal_comparable` |
| Different/incompatible | 0 / 0 |
| Visual findings | 0 |
| Deterministic findings | **1** (R-H1, identifier-sequence inconsistency) |
| VLM-admitted comparisons | **0** |
| Rotation handling | unchanged (extractor 2.2.0) |
| Reviewer decisions | preserved through stop/crash/retry |
| SQLite persistence | intact; no schema change |
| Two-sided PDF navigation | exercised during report generation; 12 evidence images |
| Assistant results | grounded in the same persisted counts |

The WP5 â€œ55 subject associationsâ€ figure is a diagnostic derived from the
supported annotation set, not a persisted aggregate in schema v18. The installed
database preserves 189 supported geometric association objects and the
deterministic outputs that depend on them (13 comparisons, 1 finding). The exact
55 diagnostic count was **not re-derived** in this bounded acceptance; it is
listed as a verification limitation, not as a change in engineering output.

## 8. R5 â€” Save As output isolation

`desktop/packaging/save_as_guard.ps1` provides:

* `Resolve-SaveAsTarget` â€” normalizes the target, refuses a path outside the
  isolated root, refuses the root itself, refuses an existing file, and refuses
  a reparse-point component;
* `Complete-SaveAsVerification` â€” verifies the actual file is inside the root,
  records length and SHA-256, and fails on a missing/mismatched file;
* `Remove-TestSaveAsOutput` â€” removes only a proven in-root file.

`desktop/packaging/save_as_guard.tests.ps1` passes: inside accepted, outside
refused, `..` traversal refused, existing file refused, hash mismatch refused,
outside cleanup refused, generated file removed. Log:
`snapshots/wp8r/save-as-guard-test.txt`.

The actual native dialog was opened on the clean candidate. It opened in the
operating system's default folder (OneDrive) â€” exactly the recurrence risk. The
harness did **not** confirm Save: the UIA â€œFile nameâ€ control was not reliably
settable, and the dialog was cancelled. No file was written to the default
folder. The guard proves the harness fails closed, but **native Save As itself
is NOT VERIFIED** for this candidate. A controlled manual Save As remains
required. The engine PDF builder was verified separately into the isolated root
(45 pages, 1 finding, 12 evidence images, 0 unavailable).

## 9. R6 â€” Stop and resume honesty

| Path | Result |
|---|---|
| Stop during pre-V2/index (installed UI) | **VERIFIED**: `StÃ¶Ã°vaÃ° â€” hÃ¦gt aÃ° halda Ã¡fram`; engineering incomplete; no false completion |
| Resume pending work (installed UI) | **VERIFIED**: resumed from step 2/4, completed with limits; 44 identities, 2,983 annotations, 13 comparisons and 1 finding unchanged |
| Restart full review from the beginning | **VERIFIED**: the â€œHefja heildaryfirferÃ°â€ action creates a new pass; no duplicate pages/findings |
| Stop during extraction (frozen engine) | **VERIFIED**: `run-recover` marks `interrupted`, retry completes, no duplicates (`installed-r1.json`) |
| Durable V2 resume | **VERIFIED as idempotent**: `v2-dev-control --action resume` requeued 0 completed tasks; no duplicate comparisons/findings (`v2-resume-summary.json`) |
| Mid-pass V2 UI Stop | **NOT VERIFIED**: the 44-sheet V2 pass is too short to intercept reliably; no artificial production delay was added. A pre-dispatch pause was refused because no active V2 run existed. WP8's earlier candidate demonstrated durable V2 stop/resume; the V2 lifecycle code is unchanged in WP8-R. |

These paths are not interchangeable and the UI/contract now names them
separately.

## 10. Tests and qualification limits

| Suite | Result |
|---|---|
| Focused affected Python suite (16 files) | **232 passed, 0 failed** |
| New run-liveness tests | 15 passed (live worker, dead worker, stale heartbeat, outcomes, legacy age guard, foreign host, idempotence, completed_at clearing, retry without duplicate pages) |
| OCR integration tests | passed, including the new page-time-budget test |
| Bridge command test | `run-recover` end-to-end passed |
| Desktop | `npm run typecheck`, `test:layout`, `test:analysis`, `test:analysis-copy` passed |
| Rust | `cargo test` passed (unit + integration; 1 ignored) |
| Save As guard | passed |
| Full isolated Python suite | **NOT COMPLETED** â€” 10 files passed before the bounded window ended; this is a partition, not a full-suite pass. The known long-single-process native access-violation risk is unchanged. |

No provider, DeepSeek, Ollama or local VLM request was made in any WP8-R test.
No production `%LOCALAPPDATA%\Teikningayfirferd` data was read or written. The
0.8.3 installation was not touched.

## 11. Remaining release risks

1. **Native Save As is not verified on the clean candidate.** The guard is
   proven, but the dialog could not be automated with a verified in-root target.
   A manual Save As into a disposable root is required.
2. **Mid-pass V2 UI Stop is not verified on the clean candidate.** The pass is
   too short to intercept; the durable resume is verified and the V2 code is
   unchanged, but this is still an acceptance gap.
3. **The historical `0xc0000005` root cause is unknown.** Five controlled
   repetitions did not reproduce it. Per-step process containment, job-object
   cleanup, truthful failure reporting and idempotent retry are sufficient for
   controlled technician acceptance, not for a claim that the defect is fixed.
4. **OCR remains inference-bound.** A large raster page costs 151â€“197 s on this
   hardware; the 300 s ceiling bounds a pathological page but does not make the
   normal case fast. Image-only/mixed reviews remain OCR-supported but
   comparison-free by design.
5. **The exact WP5 55-subject diagnostic was not re-derived.** The deterministic
   outputs (13 comparisons, 1 finding, 44 identities, 2,983 annotations) are
   preserved.
6. **The full Python suite was not completed in the bounded window.** Focused
   coverage is broad but not a substitute for a full partition run.

## 12. Release decision

The runtime corrections are implemented and verified. Interrupted runs recover
truthfully, a live worker is never stolen, the clean frozen candidate completes
the real 44-sheet installed workflow, OCR is bounded and honestly reported, and
the Save As harness fails closed.

Two acceptance items remain unverified: native Save As on this exact candidate
and a mid-pass V2 UI Stop. The historical native crash is contained, not fixed.

**FINAL VERDICT: B â€” RUNTIME CORRECTIONS VERIFIED; SPECIFIC ACCEPTANCE GAPS
REMAIN.**

Do not distribute this qualification candidate, do not install it over 0.8.3,
and do not push without separate authorization. The next step is a controlled
manual Save As and V2-stop acceptance on this exact binary, followed by an
independent adversarial review of the WP8-R source checkpoint.

