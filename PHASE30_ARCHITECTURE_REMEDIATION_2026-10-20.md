# Phase 30 — Architecture remediation and 0.7.8 release

**Date:** 2026-10-20
**Baseline:** installed MAIN 0.7.6 (`ab474c18d51f9e45d4266ed9a3354b5f960e9732`, tag `v0.7.6`); 0.7.7 offline candidate `eacb46eba682cab2f6105e0dafdb17f795fd72cd`
**Audit:** `ARCHITECTURE_AUDIT_2026-10-20.md` (Claude Opus, 1,472 lines; static review only, no test execution)
**Mode:** controlled implementation on `fix/pdf-localization`, synthetic/disposable test data, no live provider dispatch

This report is the implementation record for the audit findings. It distinguishes
what was **proven** from source/runtime evidence, what was **implemented**, what
was **verified** by a test or real local run, and what remains **unverified**.

---

## A. Finding decision matrix

| ID | Severity | Actual location | Claim verified | Decision | Evidence and minimal correction |
|---|---|---|---|---|---|
| F-01 | P1 | `desktop/src/state.ts` loaders | **Confirmed** | **FIX NOW (done)** | Every project-scoped loader now uses a `ProjectRequestRegistry` ticket; a response is applied only if the selected project, selection generation and per-request sequence still match. Also guards review save/history, start-analysis and the poll loop. |
| F-02 | P1 | Git refs/tags | **Confirmed** | **MITIGATE, OPERATOR ACTION REQUIRED** | `HEAD` is on an unpushed branch; `eacb46e` (0.7.7) had no tag. A local annotated tag is created for the released source. No authorized off-machine destination exists in this environment, and pushing protected history was not authorized. This remains an operational risk, not a code defect. |
| F-03 | P1 | `build_release.ps1`, `workspace_paths.ps1` | **Confirmed** | **FIX NOW (done)** | A `-Channel release` build now refuses a dirty tree before any version stamp. After the build, the deliberately stamped version files are restored and HEAD/cleanliness are re-verified before publication. Qualification remains the dirty-tree channel. |
| F-04 | P1 | `bridge.rs:call` | **Confirmed** | **FIX NOW (done)** | Added `call_with_timeout` (poll + kill + reaped child + truthful operation name). Operation-specific deadlines: doctor 30 s, status reads 60 s, default read 120 s, scan/report 600 s, AI metadata 300 s, connection test 90 s. A timeout can never return success. |
| F-05 | P1 | `controller.py:process` | **Confirmed serial** | **MEASURED, DEFERRED** | Serial 116-PDF extraction measured 19.5 s. A thread-pool prototype over the real extraction/write path measured 21.4 s (2 workers), 24.0 s (4), 19.7 s (8). Indexing alone is 25.4 s. No material gain; changing the ingestion path was not justified. The serial implementation is preserved. |
| F-06 | P2 | `state.ts` poll, `nidurstodur.ts` render | **Confirmed** | **PARTIAL FIX, REMAINDER DEFERRED** | Poll is now a self-rescheduling 2 s `setTimeout` chain, so ticks cannot overlap and spawns cannot pile up. The full Results re-render on `runStatus` remains; splitting nine sections is a larger UI change with no correctness impact. |
| F-07 | P2 | Bridge/report drawing-set assembly | **Confirmed duplication** | **FIX NOW (done)** | Added `load_view_reference_context` / `build_review_from_context` in `drawing_set_review.py`; the bridge and the PDF report both consume it. The report names the exception type instead of hiding every failure as “unavailable”. |
| F-08 | P2 | `report_pdf.py` | **Confirmed** | **FIX NOW (done, minimal)** | The report now carries the review contract inventory, prints quantified extraction coverage when pages are incomplete/failed, states how many registered files lack a completed extraction or identifier, names files whose pages require an alternative (visual) read, and shows a per-file status column. No new source of truth. |
| F-09 | P2 | `bridge_version` | **Confirmed** | **FIX NOW (done)** | `BridgeEnvelope::validate_version` requires the documented major version; a missing/incompatible version is refused at the boundary. |
| F-10 | P2 | `skill_dimension.compare_dimension_pairs` | **Confirmed by reading; unmeasured at scale** | **DEFER** | At 116 drawings the pair loop is not a bottleneck (330 admitted comparisons). Optimizing comparison enumeration would touch the core admission path and requires an output-equivalence study; no scale measurement justifies it now. |
| F-11 | P2 | `bim_bridge.spec` | **Confirmed** | **DEFER** | Harness modules are shipped but production activation is defended (`env_remove` and `v2_dev_runtime` gate). Moving them requires a frozen-engine smoke test first; that is a packaging milestone, not a correctness fix. |
| F-12 | P2 | `review_contract.py`, `nidurstodur.ts` | **Confirmed structurally** | **DEFER** | No payload-size or render-time measurement above 116 drawings. Comparisons are already paginated; applying the same pattern to findings/inventory is low-risk but not tied to a demonstrated defect. |
| F-13 | P2 | Four envelope readers | **Confirmed** | **FIX NOW (done)** | One `BridgeEnvelope` parser, shared by `bridge.rs` and `jobs.rs`; the job runner refuses an empty/unparseable successful reply instead of treating it as completion. |
| F-14 | P3 | `skill_dimension._to_structured` | **Strongly supported** | **DEFER** | The `%g` → label → regex path fails closed (`DCMP_INSUFFICIENT`), never mis-compares. A typed-quantity change touches the comparison core; the practical trigger (|value| ≥ 10⁶ mm) is absent from the benchmark. Documented as a residual limitation. |
| F-15 | P3 | `paths.rs:redact` | **Confirmed** | **FIX NOW (done)** | Inline `sk-` scanning and compact-JSON/query API-key shapes are redacted. Over-redaction is accepted in diagnostics. |
| F-16 | P3 | Three import cycles | **Confirmed** | **DEFER** | No runtime failure; extracting `SkillContext` is a maintainability refactor, not remediation of a defect. |
| F-17 | P3 | `pdf/viewer.ts` | **Confirmed options absent** | **FIX NOW (adapted)** | pdf.js 6 no longer has an eval option (the eval path was removed; CSP also forbids eval). Explicitly disables auto-fetch/streaming for fully supplied bytes. |
| F-18 | P3 | Rust env-mutating tests | **Confirmed** | **DEFER** | Test-only flakiness risk; the suite passes. Fixing it changes test structure, not product behaviour. |
| F-19 | P3 | Job Object assignment window | **Confirmed theoretical** | **ACCEPT** | The audit recommends accepting it; eliminating it requires a hand-rolled `CreateProcessW` with suspended start, which adds more risk than the microsecond window. Documented. |

### Additional audit claims checked

- The 0.7.7 manifest (`source_commit eacb46e…`, `source_dirty false`,
  installer SHA-256 `801D…7876`) matches the artifact on disk.
- The 0.7.6 release identity chain is intact (`v0.7.6` → `ab474c1`).
- The bridge is process-per-call; there is no long-lived engine service to repair.
- The admission gate and tolerances are unchanged by this work.
- No networking module was added; no provider was called.

---

## B. Code changes

### Frontend

- `desktop/src/project_requests.ts` (new): project-selection generations and
  per-request-kind sequence tickets.
- `desktop/src/state.ts`:
  - `selectProject` invalidates all prior project requests before changing the
    model.
  - `loadContract`, `refreshRunStatus`, `refreshVisualStatus`, `refreshJob`,
    `loadReviewHistory`, `saveReview` and `startAnalysis` apply results only while
    their ticket is current.
  - The poll is a self-rescheduling 2 s timeout; a tick that spans a project
    switch cannot finalize the previous project.
- `desktop/src/pdf/viewer.ts`: explicit `disableAutoFetch`/`disableStream`.
- `desktop/scripts/project_requests_test.mjs` (new): A→B, A→B→A, rapid switch,
  same-project newer refresh, late failure, and non-selected request cases.

### Rust

- `desktop/src-tauri/src/envelope.rs` (new): `BridgeEnvelope`, one parser,
  version validation, typed `paused`/`partial_v2` accessors, table-driven tests.
- `desktop/src-tauri/src/bridge.rs`: `call_with_timeout` with pipe-drain threads,
  poll/kill/reap, operation-specific error text; all synchronous calls go through
  it. Added a Windows stalled-child regression test.
- `desktop/src-tauri/src/jobs.rs`: uses the shared envelope; an empty or invalid
  successful reply is a failure; no silent `unwrap_or_default` success path.
- `desktop/src-tauri/src/commands.rs`: operation-specific deadlines at the
  slow/fast call sites.
- `desktop/src-tauri/src/paths.rs`: inline credential redaction; regression tests.
- `desktop/src-tauri/src/lib.rs`: registers the envelope module.

### Python

- `bim_engine/drawing_set_review.py`: shared `load_view_reference_context`,
  `build_review_from_context`, `load_drawing_set_review`.
- `bim_engine/report_pdf.py`: uses the shared loader; quantified coverage and
  per-file status in the drawing-set table; named exception in the unavailable
  reason.
- `desktop/bridge/bim_bridge.py`: uses the shared context/loader.
- `bim_engine/tests/test_report_export_honesty.py`: coverage, status and UI/PDF
  equality regressions.

### Release engineering

- `desktop/packaging/workspace_paths.ps1`: `Assert-ReleaseSourceClean`.
- `build_release.ps1`: clean-tree refusal before the version stamp; restore
  captured version files; post-build HEAD/cleanliness verification; `finally`
  uses the same restore helper.
- `desktop/packaging/workspace_paths.tests.ps1`: release/qualification gate cases.

---

## C. Performance measurements

Environment: development host, 116 distinct PDFs (37,177,594 bytes), disposable
temporary data directories, no production data.

| Stage | Serial measurement |
|---|---|
| Discovery + hashing | 2.33 s |
| Extraction (116 pages) | 19.49 s |
| Indexing | 25.37 s |
| Reconcile / relationship graph | 2.03 s |
| Detect | 0.55 s |

Thread-prototype extraction (same real extraction and per-worker DB write path):

| Workers | Extraction |
|---|---|
| 1 (production serial) | 19.49 s |
| 2 | 21.43 s |
| 4 | 24.00 s |
| 8 | 19.71 s |

**Decision:** no bounded-concurrency change. The offline pipeline is not
extraction-bound on this corpus; indexing dominates. A process pool might help
but would add Windows frozen-process, memory and DB-write complexity without
measured evidence. F-05 is deferred with this record, not “fixed”.

---

## D. Source and release protection

- All release work is on `fix/pdf-localization`; HEAD at implementation time is
  reported in the final handover after the qualified commit.
- A production release now refuses any modified, staged or untracked file. The
  audit report is committed as documentation, not allowlisted.
- The post-build check restores the temporary version stamp and refuses if HEAD
  moved or if the release tree is dirty.
- **F-02 is not claimed resolved.** The local annotated tag preserves the source
  identity against branch/ref loss. It does not protect against disk loss. No
  approved off-machine destination or push authorization was available in this
  session; see the operator action in the final handover.

### Pre-installation production backup

Before any installed-MAIN change, a complete backup was created at:

`C:\Users\goe\TeikningayfirferdAcceptance\phase30-pre-0.7.8-backup-20261020-083959`

- 2,962 files / 1,295,445,769 bytes, per-file SHA-256 manifest.
- Data root including all 12 project databases, `projects.json`, settings,
  consent/authorization records and WAL/SHM sidecars.
- Installed MAIN 0.7.6 application directory.
- Rollback installers 0.7.6 and 0.7.7 plus their manifests.
- 12 consistent SQLite backup-API snapshots; every `integrity_check=ok`,
  0 foreign-key violations.
- Re-verification: 0 missing/mismatched files; manifest SHA-256
  `402816cc48ae4db8fdf0951fcce94634dc52b7489f2b121be9c764882e86d0af`.
- Disposable restore test of the accepted 116-drawing project: integrity `ok`,
  `run_files=116`, `findings=38`, `visual_comparisons=330`.

---

## E. `visual_controller.py` focused review
concurrent dispatch, per-worker controller/connection ownership, task claiming,
pause/resume, recovery, fingerprint reservation, render reuse, provider dispatch
gates, budget checks, response persistence, completion derivation.

**Conclusion: structurally sound for the reviewed paths; no concrete defect found
that warranted a code change.**

- Run/task identity is revalidated against the persisted `run_id`; an explicit
  `visual_run_id` is rejected if it belongs to another run.
- Claiming is exactly-once (`BEGIN IMMEDIATE` + `status = pending` guard); the
  in-flight window is bounded; a worker failure is recorded durably on its own
  connection.
- Duplicate billable calls are prevented by a per-fingerprint reservation held
  across probe → provider call → persist; only `parsed_ok = 1` responses are
  reused.
- Pause is cooperative and durable; interrupted `running` tasks revert to
  `pending`; a paused run is never silently downgraded to running.
- Completion is derived from persisted counts; pending/running/failed/skipped
  cannot be reported as plain `completed`.
- Consent is enforced before dispatch (`authorized` + collection consent,
  destination-local exception); no live path was exercised.
- Residual risk: the module is large (3,634 lines) and combines lifecycle,
  concurrency, provider dispatch, budget and persistence. No split was performed;
  it would be a maintenance change, not a correctness fix.

---

## F. Independent adversarial review

A separate reviewer inspected the uncommitted diff and the production failure
paths, and ran focused Python, Rust, TypeScript and packaging tests. It initially
returned **BLOCK** on one panic path and one report-coverage omission; both were
corrected before the release build.

- **BLOCKER fixed:** the malformed-envelope error excerpt sliced a UTF-8 string
  at a byte index; a non-ASCII malformed reply could panic the `panic=abort`
  shell. It now truncates by characters (`bridge.rs`), with a non-ASCII
  regression test.
- **MAJOR fixed:** the exported PDF counted `alternative_required` pages as
  processed and printed “Útdráttur lokið” without the UI's visual-read caveat.
  The report now states the alternative-read count, marks the file “Krefst
  sjónræns lestrar”, and a regression test covers it.
- **MINOR fixed:** same-finding draft edits typed during a save are no longer
  overwritten; a stale save returns false so “save and next” cannot advance a
  different project; a successful save invalidates older contract/history reads;
  `loadProjects` is generation-guarded; the previous project's job is cleared
  synchronously on selection; the job runner checks `ok:false` and uses the
  shared envelope for error reasons; the coverage sentence no longer
  double-counts failed pages; a PRAGMA read failure is reported as such rather
  than “pre-v13”.
- **TESTS strengthened:** static wiring assertions now fail if a state loader
  drops its ticket or the release gate is removed/reordered; the timeout test
  uses a direct `ping.exe` child; report tests cover the alternative-read class.
- **Residual NITs accepted/documented:** the timeout kills the direct child and
  the app-wide Job Object covers descendants only on app exit; the mid-build
  provenance check is a start/end comparison. The frozen engine spawns no child
  today. These do not alter the release decision.

Verdict after corrections: the reviewer's blocking defect and major finding are
closed; the remaining items are minor/nit and recorded above.

---

## G. Verification performed

- Python: **1,884 passed / 6 skipped / 0 failed** after all corrections
  (`python -m pytest tests -q`, 12:40).
- Focused Python: report/drawing-set/Phase 22 bridge suites 32 passed; report
  suites 17 passed.
- Rust: **157 passed / 1 ignored / 0 failed** (`cargo test`; 154 library + 3
  integration), including the new stalled-child timeout, non-ASCII malformed
  envelope, version/parse, partial/paused and redaction tests.
- TypeScript: `tsc --noEmit` clean; state race test and the new state-wiring
  contract passed.
- Frontend layout 97/97; localization contract passed.
- Packaging: workspace guard scenarios A–K passed, including the release
  cleanliness gate, modified/staged/untracked derivation and the assertion that
  the gate is wired before the version stamp; release publication, qualification,
  toolchain and offline-installer suites passed.
- **Real dirty-release refusal:** with one untracked root file present, an
  attempted `-Channel release -Version 0.7.10` build exited 1 with
  `REFUSED: the working tree is dirty`; no 0.7.10 installer or manifest was
  created. The probe file was deleted and the tree was clean again.
- No production analysis data was written; all analysis was on disposable
  synthetic databases; no provider request was made.

---

## H. Release and installation evidence

- **Release source:** `f503980dcf01e0aad09134b1e9d240a315f7bcf5`
  (`fix/pdf-localization`), clean tree before and after the build, annotated tag
  `v0.7.8`.
- **MAIN 0.7.8 installer:**
  `dist\phase6c\release\Teikningayfirferd-Setup-0.7.8-x64.exe`;
  SHA-256 `C019278E11625D0A776B49365C8DB16BE4823E7FD5EFAF5B350206EEE969F9F9`;
  44,699,999 bytes.
- **Installed executable:** `2769861F5BD039495226400738721794308D4C3360CD4D18BE76814D0F37E7AE`;
  **installed engine:** `8A4280F2C5307A40F83DBCBA278F1D9DF2C5AB6CB16951DEDF3DFA8A7E6E90AD`.
  Both match `build-manifest-0.7.8.json`.
- Registry identity `Teikningayfirferð 0.7.8`; Start Menu shortcut
  `…\Programs\Teikningayfirferð\Teikningayfirferð.lnk`; launched from that
  shortcut.
- Historical state: all **12** project databases remain; the accepted SLN21
  project opens with 116 drawings, 38 findings, 330 comparisons, 151 unresolved
  mandatory questions and 79 package groups. Review state/profile unchanged.
- **Provider accounting:** `visual_usage` rows `0`; input/output tokens `0`;
  comparisons/findings/questions identical to the pre-install backup snapshot.
- **Reports from installed MAIN:** management 6 pages / 571,559 bytes / SHA-256
  `5a794f50…deaa03`; detailed 304 pages / 10,615,101 bytes / SHA-256
  `b3593c7a…697092`; both contain 330/38/79/151/14/69, Verkís branding and
  SLN21.
- **Isolated no-key profile:** installed MAIN launched with a disposable empty
  root, showed “Engin verkefni ennþá”, no key or provider failure.
- **Restart:** MAIN closed and relaunched from the Start Menu; project registry
  and database state persisted (no analysis restarted).

---

## I. Standalone offline installer (0.7.9)

- Path: `dist\phase6c\release\Teikningayfirferd-Setup-0.7.9-x64.exe`.
- Source commit: `f503980dcf01e0aad09134b1e9d240a315f7bcf5` (same clean source as
  0.7.8; 0.7.9 is the immutable packaging identity for the embedded-runtime
  variant — no application/engine behaviour change).
- SHA-256 `CB98E2EC7CD9F6A3C9AA9B8A100BBFBD74A8EF6C1A5C1C2F016B1B49669F403C`;
  261,635,376 bytes.
- Embedded engine `0B8EC50A…F4556`, tree
  `4b8e6de7…e053a`; application executable `DCC4FF19…F13B`.
- WebView2 `offlineInstaller`, silent; source
  `MicrosoftEdgeWebView2RuntimeInstallerX64.exe` 1.3.287.9, 214,156,024 bytes,
  SHA-256 `0625FB5C…FF3E8`, Authenticode **Valid**, signer Microsoft Corporation.
  The build's post-bundle check verifies `INSTALLWEBVIEW2MODE
  "offlineInstaller"`, the embedded runtime path and the final size.
- The exact staged engine (hash above) was copied outside the repository and
  `doctor` returned frozen=true, PyMuPDF 1.27.2.3, Shapely 2.2.0/GEOS-3.14.1.
- Staged engine: 81 files, no PDF/database/project/credential files. Installer
  binary scan found no `SLN21`, `TeikningayfirferdAcceptance`, `phase30`,
  `api_key`, `DEEPSEEK_API_KEY` or `projects.json` markers.
- **Not installed on this host:** the offline artifact carries the release
  identity and would upgrade MAIN. No clean Windows VM/Sandbox is available.
  **Clean-machine qualification remains pending on the second computer.**

---

## J. Known limitations / not verified in this phase

- **F-02:** no independently recoverable off-machine backup. Operator action
  required.
- **F-05:** deferred after measurement; no speedup claimed.
- **F-06:** the Results page still rebuilds on `runStatus`; only poll overlap and
  frequency changed.
- **F-10/F-12/F-14:** not measured at scale; deferred. F-14 remains fail-closed.
- **Clean-machine offline installation:** cannot be certified on this host; see
  section I and the final handover.
- **Residual NITs:** timeout kills the direct child (the app-wide Job Object
  covers descendants on app exit); the mid-build provenance check is a start/end
  comparison. The frozen engine spawns no child today.
