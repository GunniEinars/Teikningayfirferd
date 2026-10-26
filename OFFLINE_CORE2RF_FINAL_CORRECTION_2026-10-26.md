# OFFLINE CORE 2R-F — FINAL BLOCKING CORRECTIONS

**Date:** 2026-10-26
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Scope:** B1 fresh review after source change, B2 honest V2 failure status on every
Results/PDF surface, B3 canonical materialization run lifecycle, and the related
unavailable-source verification gap.

This is **implementer evidence only**. It is not an independent review,
certification, release, installer, merge, push or production change.

---

## 1. Baseline and source state

| Item | Value |
|---|---|
| Starting HEAD | `9cdca2608482720a2de02950cedad2169d2a5aab` |
| Starting tree | `671791dfc0fd2da25360a5b0709c8a8e1ef42357` |
| Ending HEAD | `9cdca2608482720a2de02950cedad2169d2a5aab` (unchanged; no commit requested) |
| Ending tree | `671791dfc0fd2da25360a5b0709c8a8e1ef42357` (unchanged; changes are in the working tree) |
| Core 2R baseline commit | `76d91ae148d68dad485f7e925dcb72d0d526f204` |
| Git operations | No commit, tag, merge, push, reset, checkout, stash or force operation |
| Working-tree evidence | `snapshots/core2rf/worktree-sha256.txt` (35 hashed files; the manifest itself excluded) |

The repository was verified clean at the expected HEAD/tree before the changes.
All work is uncommitted so it can be reviewed as a bounded patch.

There were **16 changed/untracked entries** in the source patch plus the evidence
files under `snapshots/core2rf/`.

---

## 2. Implementation files changed

### Engine

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/controller.py` | Added read-only `ManifestState` and `ProcessingController.manifest_state()` (current/changed/missing/unreadable/unavailable), and `status.total_bytes`. |
| `bim_review_engine/bim_engine/review_contract.py` | Source freshness **1.1.0**; explicit `verification_limited`, per-file reason, withheld `current_confirmation`, `confirmed_current` excludes unverified confirmations. Contract **1.17.0**. |
| `bim_review_engine/bim_engine/report_pdf.py` | One shared `_execution_status_projection()` for both report kinds; detailed report no longer uses raw extraction status; V2 failure/interrupted/stop/pause/running precedence; unavailable-source callout and `ReportResult.warnings`. |
| `bim_review_engine/bim_engine/v2_finding_materialization.py` | Finding materialization **1.2.0**; finalizes only its own deterministic `v2_canonical_materialization` run (`completed`/`completed_at`), marks it `failed` on error/interruption, reuses the same run on resume. |
| `bim_review_engine/tests/test_offline_core2rf.py` | New 20-test regression suite for B1, B2, B3 and unavailable source. |
| `bim_review_engine/tests/test_stage4b_p1_provenance.py` | Contract-version assertion updated to **1.17.0**. |

### Desktop shell / UI

| File | Change |
|---|---|
| `desktop/bridge/bim_bridge.py` | New read-only `run-source-status` command. |
| `desktop/src-tauri/src/commands.rs` | Fresh-run transition after all refusal checks: probe manifest, create immutable new run on verified change, atomically update registry `run_id`/hash/count/bytes, then admit job. `start_transition` mutex serializes the transition. Resume never creates a run. |
| `desktop/src-tauri/src/lib.rs` | Initializes `start_transition`. |
| `desktop/src/review_status.ts` | Single contract-to-status projection for all Results surfaces. |
| `desktop/src/views/nidurstodur.ts` | Header, summary card, coverage note and mode note all use the shared projection; unavailable-source banner. |
| `desktop/src/state.ts` | Reloads projects after a fresh review starts so the selected project names the new run. |
| `desktop/src/types.ts` | Source-freshness and verification-limit types. |
| `desktop/src/i18n.ts` | Icelandic failure/interrupted/stop/pause/running and source-unavailable strings. |
| `desktop/package.json` | `test:review-status` script. |
| `desktop/scripts/review_status_test.mjs` | Eight scenario checks for the shared projection. |

### Documentation / evidence

| File | Change |
|---|---|
| `AGENTS.md` | Core 2R-F unreleased status paragraph. |
| `CHANGELOG.md` | Core 2R-F entry. |
| `OFFLINE_CORE2RF_FINAL_CORRECTION_2026-10-26.md` | This report. |
| `snapshots/core2rf/` | Screenshots, PDFs, isolated GUI fixture scripts, database/contract evidence, worktree hashes. |

---

## 3. Root causes and corrections

### B1 — Full Review reused a run whose manifest had changed

**Root cause.** `start_analysis` passed the existing `project.run_id` to the
fixed pipeline. Extraction always ran the engine resume path, which correctly
refuses a changed source manifest. The desktop had no explicit fresh-run
transition, so a deliberately re-analyzable changed drawing failed as if the
operator had asked to resume stale evidence.

**Correction.** A Full Review (`resume=false`) first performs a read-only
manifest reconciliation:

1. `run-source-status` re-hashes the current source against the registered
   manifest without writing.
2. `current` → reuse the compatible run (unchanged evidence).
3. `changed` (readable content changed or new readable PDFs) → `scan` creates a
   new immutable run from the project's current source collection; the project's
   `run_id`, source hash, PDF count and total bytes move to the new run only
   after discovery has durably registered it.
4. `missing`, `unreadable` or `unavailable` → refuse with a truthful message and
   do not create/point at a new run.
5. A genuine Resume (`resume=true`) never probes/creates a run; the engine still
   fails closed on a changed manifest.

The previous run and all of its findings, comparisons, evidence and human
reviews are left untouched. The transition is serialized by
`AppState.start_transition`, so two concurrent Full Review clicks cannot move
the registry to a run whose job lost admission.

### B2 — Extraction completion masked V2 execution failure

**Root cause.** The Results header treated any engineering-incomplete V2 run as
`completed_with_failures`, even when V2 had failed. The summary card used raw
`contract.run.status` (extraction). The detailed PDF used raw `run.status` for
`Greiningarstaða` and `Tölvuvinnsla`. The management PDF already had the right
precedence.

**Correction.** One shared projection is now used by the detailed PDF,
management PDF, Results header, summary card, coverage note and mode note:

- `failed` (V2 execution failed / durable error) wins over extraction
  `completed`;
- `stopped`, `interrupted`, `paused`, `running` remain distinguishable and take precedence;
- successful execution with open mandatory questions is
  `completed_with_limits`, not a failed execution;
- only genuinely completed full coverage is `completed`.

The failed stage/reason remains visible from the analysis-mode projection.

### B3 — Materialization left its own visual run running

**Root cause.** `materialize_candidate_findings` created the deterministic
`v2_canonical_materialization` visual run and never finalized it. The evidence
materializer only finalizes runs it created itself, so this pass could leave a
permanent `status=running`, `completed_at=NULL` row.

**Correction.** The finding materializer now wraps its own pass:

- success and at least one considered candidate → `completed` with
  `completed_at`;
- error/`KeyboardInterrupt`/`SystemExit` → the same owned run becomes `failed`,
  never completed;
- a hard process kill leaves `running` as a recoverable marker; the next
  idempotent resume reuses the same deterministic run id, completes it, and
  creates no duplicate finding or run;
- unrelated historical runs are never touched.

### Unavailable-source verification gap

**Root cause.** `_source_freshness` returned `current=false`, `stale=false` for
an inaccessible root. `_apply_source_freshness_stale` only acted on `stale`, so
`confirmed_current` stayed `1`; the PDF only warned on `stale`.

**Correction.** Unavailability/unverifiability is now a distinct state:

- `stale` remains reserved for verified changed/missing/unreadable content;
- `verification_limited` is true when current bytes cannot be verified;
- findings/comparisons receive `current_confirmation=false` and
  `source_verification_limited=true`, but **not** `machine_stale`;
- accepted human review and notes are preserved;
- `confirmed_current` excludes withheld confirmations;
- Results and both PDFs show an explicit source-unavailable warning and the
  report warnings array carries it;
- restoring access to unchanged bytes restores current confirmation because the
  flags are recomputed, not persisted; genuinely changed bytes remain stale
  until a proper fresh analysis.

---

## 4. Test results

### Focused Core 2R-F regression suite

```text
python -m pytest tests/test_offline_core2rf.py -q
20 passed
```

Covers:

- manifest current/changed/missing/unavailable and fail-closed resume;
- new run creation, old manifest immutability, fresh-run resume;
- bridge `run-source-status` read-only current/changed;
- shared execution-status precedence for complete, partial, failed, stopped,
  interrupted, paused and running, including plain (non-V2)
  failed/stopped/interrupted/paused/running run states;
- V2 failure in detailed and management PDFs;
- successful materialization completion, replay, forced failure, `running`
  recovery, `failed` recovery, no duplicates;
- real six-sheet V2 pass with one completed materialization row and zero
  running rows;
- unavailable-source withholding, PDF warnings, review preservation, restoration
  and genuine-change staleness.

### Full Python suite

The full suite was run after the B1/B2/B3/unavailable implementation:

```text
2305 passed, 14 skipped, 1 failed in 1475.80s
```

The single failure was the unrelated performance-timing test
`tests/test_phase7_benchmark.py::test_concurrency_is_deterministic_and_faster`
(speedup 1.1x vs its 1.3x wall-clock threshold). It passed immediately in
isolation:

```text
1 passed in 9.29s
```

This is a load-sensitive benchmark threshold, not a correctness failure in the
changed paths. All correctness tests passed.

A final, narrowly scoped change extended the same PDF precedence to plain
(non-V2) failed/stopped/paused/running/interrupted run states. After that change,
the focused tests and report/contract subsets passed:

```text
20 passed  (Core 2R-F focused suite)
72 passed  (report/localization/Core 2/V2 GUI subset)
 9 passed  (4B provenance/version subset)
```

The report subset covered PDF templates, localization, report export honesty,
Core 2 full review and V2 GUI acceptance.

### Rust

```text
cargo test
162 passed, 0 failed, 1 ignored
3 integration tests passed
```

### Frontend

```text
npm run typecheck                         PASS
npm run test:layout                       104/104 PASS
npm run test:analysis                     5 states PASS
npm run test:analysis-copy                11 exact strings / 20 labels PASS
npm run test:review-status                8 scenarios PASS
```

### Packaging

All workspace, release-publication recovery, qualification and toolchain
scenario suites passed.

---

## 5. Real Windows desktop acceptance

The actual debug Tauri/WebView2 application was built from this source and run
against isolated temporary roots:

```text
C:\Users\goe\AppData\Local\Temp\kilo\core2rf\gui
```

Environment:

```text
BIM_APP_ROOT=<isolated app root>
BIM_ENGINE_DATA_ROOT=<isolated engine root>
BIM_V2_DEV=1
BIM_V2_SYNTHETIC_ROOTS=<isolated root>
WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9333 --force-renderer-accessibility
```

No installed data, `%LOCALAPPDATA%\Teikningayfirferd`, DEMO21, SLN21, provider,
credential, DPAPI or cloud consent was touched.

### B1 scenario (GUI)

1. **Initial Full Review** was clicked in the real GUI (`Innbyggt
   verkfræðigreiningarlag (heild)`), using the default `--max-concurrency 8`.
   The job completed all four steps. Run:
   `run-20261026-125234-fb7e19fe`, source hash
   `8bae40d8…55c3ae5`. Two V1 findings were produced.
2. **Accept with note** was performed in the real Review UI:
   finding #1 → `Staðfesta sem raunverulega athugasemd`, note
   `2R-F GUI acceptance review note`, save. UI showed `Samþykkt`, review
   revision 1, and the history entry.
3. **Source change** was applied outside the app to `a.pdf` (500 → 560 mm
   drawn value), same path.
4. Results reload showed the stale-source banner: `1 breyttar, 0 horfnar,
   0 ólæsilegar`; old findings were excluded from current confirmation.
5. **Full Review was clicked again in the GUI.** Before extraction finished,
   the registry had already moved to a new run:
   - old run: `run-20261026-125234-fb7e19fe`,
     hash `8bae40d8…55c3ae5`, a.pdf `70260f0c…`
   - new run: `run-20261026-125713-e422f723`,
     hash `a3477055…4804d5f8`, a.pdf `984b5fff…`, b.pdf unchanged
     `dfd52825…`
6. New V1/V2 comparison and materialization runs completed; new findings #3/#4
   are current and unreviewed and compare the updated source value **560** with
   the target **550** (width and depth), not the old 500/550 claim. Results
   showed the new run id and no stale banner. The old run, its two findings, and
   the accepted review note remained in SQLite.
7. **Restart:** the app was stopped and relaunched. The project still pointed to
   `run-20261026-125713-e422f723`; the old run remained historical.
8. **Unchanged-source Resume** was exercised separately with the real
   `Halda greiningu áfram` button. The registry kept
   `run-20261026-125713-e422f723`; the run count stayed two; no new analysis run
   was created.

### B2 scenario (GUI + engine PDFs)

A separate isolated project contained a real V2 pass that failed with
`RuntimeError: 2R-F GUI induced V2 failure`.

Real GUI Results after restart:

- header badge: `Mistókst`
- summary card `GREININGARSTAÐA`: `Mistókst`
- no raw extraction-stage `Lokið` as the final full-review status.

Both PDF variants were generated from that exact persisted run:

- `failed-detailed.pdf` (8 pages): `Greiningarstaða` and `Tölvuvinnsla` =
  `Mistókst - verkfræðilegri yfirferð lauk ekki`; coverage `Hlutaþekja - V2
  keyrsla mistókst`; explicit V2 failure reason.
- `failed-management.pdf` (5 pages): `Framkvæmdarstaða` = `Mistókst …`;
  coverage `Hlutaþekja - V2 keyrsla mistókst`.

The successful main project with four open mandatory questions was reported as
`Lokið með annmörkum` in Results and
`Tölvuvinnslu lokið; verkfræðileg yfirferð er hluta` in the detailed report —
coverage limitation, not execution failure.

### B3 scenario (real SQLite state)

From the real GUI Full Review and later Resume:

```text
run-20261026-125234-fb7e19fe  v2_canonical_materialization  completed  2026-10-26T12:54:24.872982Z
run-20261026-125713-e422f723  v2_canonical_materialization  completed  2026-10-26T12:57:21.150056Z
```

No `status='running'` materialization row remained in any of the three isolated
project databases. A later Resume reused the same deterministic materialization
run id and updated its completion stamp; it did not create a duplicate row or
duplicate findings. The Python suite additionally covers forced failure,
hard-kill `running` recovery and duplicate-free replay.

### Unavailable-source scenario (GUI + PDFs)

The real GUI was opened on an isolated project whose accepted finding was
created before its source root was made inaccessible:

- Results showed `VIÐVÖRUN: Ekki tókst að sannreyna … ekki aðgengileg …`
  and stated that this is not a claim that the drawings changed.
- Contract: `status=unavailable`, `current=false`, `stale=false`,
  `verification_limited=true`, `confirmed_current=0`,
  `verification_limited=2`.
- Finding #1 remained `accepted` with note
  `2R-F GUI acceptance review note`; `machine_stale=false`;
  `current_confirmation=false`.
- Both PDFs contained
  `UPPRUNAGÖGN EKKI STAÐFEST` and the limitation text; `ReportResult.warnings`
  contained the limitation.
- Restoring the unchanged source and reloading showed no warning;
  `confirmed_current` returned to 1 and the accepted review note remained.
- Genuine content change remains `stale` with `confirmed_current=0` until a
  fresh analysis (covered by the Python regression).

### Restart persistence

The app was stopped and relaunched after the B1 sequence. The project list,
latest run id, failed-V2 status, and unavailable/restored source state all
persisted. Screenshots and the database/contract evidence are in
`snapshots/core2rf/`.

---

## 6. Requirement classification

| Requirement | Status | Evidence |
|---|---|---|
| B1 detect source mismatch | PASS | `run-source-status`, Python test, GUI stale banner |
| B1 create new immutable run with new manifest | PASS | New run/hash in `gui-evidence.json` and GUI |
| B1 preserve old run/findings/review | PASS | Old run/finding/review rows; old-run PDF |
| B1 atomic registry update | PASS | Registry `run_id` changed only with new run; mutex/sequence reviewed; GUI |
| B1 subsequent stages use new run | PASS | New V1/V2/materialization rows under new run |
| B1 unchanged-source resume keeps run | PASS | GUI Resume; run count stayed 2 |
| B1 changed-source Resume fails closed | PASS | Python `ManifestChangedError` test |
| B2 V2 failure across Results/PDF | PASS | Real GUI `Mistókst`; both PDFs; warnings |
| B2 successful partial coverage not failure | PASS | Real GUI `Lokið með annmörkum`; detailed PDF partial |
| B2 complete/failed/stopped/interrupted/paused/running distinguishable | PASS | Shared projection tests; frontend 8 scenarios |
| B3 successful materialization terminal | PASS | SQLite `completed` + `completed_at` |
| B3 no abandoned running row | PASS | Zero running rows; DB evidence |
| B3 failure/interruption not completed | PASS | Forced-failure test → `failed`; running recovery |
| B3 resume idempotent / no duplicates | PASS | Replay tests; GUI Resume reused run |
| Unavailable source withholds current confirmation | PASS | `confirmed_current=0`, finding `current_confirmation=false` |
| Unavailable source not marked changed | PASS | `stale=false`, `machine_stale=false` |
| Unavailable warning in Results and both PDFs | PASS | GUI banner; detailed/management PDF text and warnings |
| Restore current confirmation without deleting review | PASS | GUI restored; accepted note preserved |
| Real GUI Full Review on unchanged input | PASS | Initial GUI Full Review |
| Real GUI Full Review after source change | PASS | New run sequence |
| Real GUI Resume | PASS | Same run id; no new run |
| Real GUI restart persistence | PASS | Relaunched app screenshots |
| Real GUI default concurrency 8 | PASS (source path) | `jobs.rs` default; GUI job used default; V2 rows completed |
| GUI PDF Save As dialog interaction | NOT VERIFIED | Native dialog opened but could not be automated; PDFs generated via the engine bridge from the same runs |
| GUI run-history switcher | NOT VERIFIED / LIMITATION | Historical data preserved in SQLite and exportable; no run selector added |
| Complete-coverage / stop / interrupted GUI scenarios | NOT VERIFIED | Verified at unit/contract level only |
| Installed/frozen application, installer, release, push | NOT DONE | Out of scope by instruction |

---

## 7. Evidence locations

### Repository

- `snapshots/core2rf/gui-evidence.json` — projects, run ids/hashes, findings,
  reviews, visual runs, contracts and PDF checks.
- `snapshots/core2rf/unavailable-pre-restore.json` — exact withheld-confirmation
  contract state.
- `snapshots/core2rf/failed-detailed.pdf`, `failed-management.pdf` —
  V2-failure surfaces.
- `snapshots/core2rf/main-current-detailed.pdf` — partial successful execution.
- `snapshots/core2rf/main-history-detailed.pdf` — old run + accepted review
  note after source change.
- `snapshots/core2rf/unavailable-detailed.pdf`,
  `unavailable-management.pdf` — source-unavailable warnings.
- `snapshots/core2rf/shot-*.png` — real GUI screenshots.
- `snapshots/core2rf/gui-app.log` — launch log.
- `snapshots/core2rf/setup_gui.py`, `cdp.mjs` — isolated fixture and CDP driver.
- `snapshots/core2rf/worktree-sha256.txt` — per-file SHA-256 manifest.

### Disposable roots

- `C:\Users\goe\AppData\Local\Temp\kilo\core2rf\gui\` — isolated app/engine/
  source roots.
- `C:\Users\goe\AppData\Local\Temp\kilo\core2rf\reports\` — generated PDFs.
- `C:\Users\goe\AppData\Local\Temp\kilo\core2rf\target\` — debug build target.

### Tests

- `bim_review_engine/tests/test_offline_core2rf.py` — 20 focused tests.
- `desktop/scripts/review_status_test.mjs` — 8 frontend projection scenarios.

---

## 8. Remaining known limitations

1. **No GUI run-history switcher.** The previous run and its accepted review are
   preserved and exportable (`review-report` produced
   `main-history-detailed.pdf`), but Results only exposes the project's current
   run. No new navigation feature was added.
2. **Native Save As dialog not automated.** Clicking “Búa til yfirferðarskýrslu”
   opened the real Windows save dialog, but the dialog was not completed by the
   automation. The PDF content was verified by generating the same report kinds
   from the same persisted run through the engine bridge. GUI button wiring is
   unchanged and pre-existing.
3. **Not every status scenario was driven through the GUI.** Complete coverage,
   user stop and interrupted/resumable runs are covered by the shared contract/
   unit tests; the real GUI exercised successful partial, failure, unchanged
   resume, changed-source fresh run and restart.
4. **Offline full review is `completed_with_limits` on the two-sheet fixture**
   because V2 correctly reports four open mandatory questions; it is not a
   claimed complete engineering coverage.
5. **A final additive `status.total_bytes` field** was added after the GUI
   session so a fresh project registration can refresh its displayed byte size.
   It is covered by the focused Python test and the Rust build, but the GUI
   fresh-run sequence itself predates that additive field. It does not affect
   any B1/B2/B3 decision.
6. **Full-suite performance timing.** The unrelated
   `test_phase7_benchmark` wall-clock threshold failed once under load
   (1.1x vs 1.3x) and passed in isolation; no correctness test failed.
7. **Unreleased.** No installer, release, merge, push, schema migration,
   `INDEX_RULE_VERSION` change, provider call, OCR model change or installed
   data change.

---

## 9. Recommendation

**CORE 2R-F IMPLEMENTATION PASSED — READY FOR FINAL INDEPENDENT ACCEPTANCE**
