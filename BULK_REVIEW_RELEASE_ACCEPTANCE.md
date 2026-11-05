# RESULTS BULK REVIEW — RELEASE ACCEPTANCE

Date: 2026-11-05
Scope: multi-selection and bulk reviewer decisions in the Drawing Review
(`Teikningayfirferð`) Results workspace; release build, installed acceptance and
USB handoff.

Status: **PASSED FOR CONTROLLED TECHNICAL-DRAFTER PILOT.** Source, automated
tests, native source-app acceptance, release build, installed 0.9.3 acceptance
and USB delivery are recorded below. This is an implementer's record, not an
independent adversarial review or organizational certification.

**Update 2026-11-05 — installed UI write-path acceptance closure.** The
previously unexercised installed UI bulk-write journey is now recorded in
`BULK_REVIEW_INSTALLED_FINAL_ACCEPTANCE.md` and `snapshots/bulk_review/`:
**8/8 write-path journeys and 5/5 restart/report/assistant journeys passed** on
an isolated 38-finding production-pipeline fixture, with per-finding SQLite
row/event verification, cancellation zero-write, atomic stale-revision rollback,
project/run invalidation, two-sided evidence, both PDFs through the installed UI
and native Save As, and deterministic assistant agreement. The 0.9.3 installer
hash still matches the accepted artifact. No production source, accepted
artifact, engineering logic or USB contents were changed; the USB was not
attached during that session. The §11 limitations stating that bulk write was
proven only through the installed engine, and that native Save As was not
re-automated, are superseded by that record for the installed UI; the MAIN
read-only constraint remains.

## 1. Exact source changes and architecture reuse

The change reuses the existing single-finding review path end to end. There is
no second review store, scheduler, comparator, provider, OCR/VLM path, schema
migration or installed-data change.

| Layer | File | Change |
|---|---|---|
| Pure selection model | `desktop/src/review_multiselect.ts` (new) | Stable `kind:id` selection, anchor/focus separation, toggle/range/select-all/clear/prune and the engine-matching eligible/ineligible split. |
| Results state | `desktop/src/state.ts` | `reviewMulti` state; project/run/filter invalidation; list-scoped actions; `applyBulkReview` that re-reads the authoritative contract. |
| Review workspace | `desktop/src/views/teikningayfirferd.ts` | `Velja margar` entry, checkboxes/outline, selected count, toolbar, inspect action, list-scoped keyboard handler, confirmation dialog, success/failure feedback. |
| API/types/i18n | `desktop/src/{api.ts,types.ts,i18n.ts}` | Typed `review_findings_bulk` wrapper, `BulkReviewItem`/`BulkReviewResult`, Icelandic copy. |
| Demo | `desktop/src/demo.ts` | Atomic in-memory bulk path and `?bulkdemo=1` 38-row scenario. |
| Rust boundary | `desktop/src-tauri/src/{commands.rs,lib.rs}` | `review_findings_bulk` validates a bounded item list, creates an owned temporary request file, invokes the engine and removes the file. |
| Bridge | `desktop/bridge/bim_bridge.py` | `review-findings-bulk` reads the bounded request file and delegates to `apply_review_batch`. |
| Engine service | `bim_review_engine/bim_engine/review_mutation.py` | `apply_review_batch` reuses `_apply_review_in_transaction` inside one SQLite transaction; independent events; note preservation. |

The existing `apply_review` helper was factored out without changing its public
semantics: a single-finding save with no status/note change still raises the
existing no-change conflict; the bulk path explicitly allows and reports
unchanged rows.

## 2. Multi-selection interaction specification

- `Velja margar` enters an explicit mode. Inactive mode keeps the ordinary
  single click: select the finding, open both drawings, highlight evidence, show
  the individual decision panel.
- In active mode, a row renders a checkbox; every selected row gets a checkbox
  plus an inset outline and a distinct background. The active-evidence row keeps
  its own style, so active evidence and bulk membership remain distinguishable.
- Selection identities are `_KIND_TABLE`-equivalent `(kind, id)` keys, never
  list positions.
- Normal/Ctrl-click toggles one row. Shift-click selects the contiguous range in
  the displayed filtered order from the anchor. Ctrl+Shift adds that range
  without removing existing rows. A second click on a selected row deselects it.
- Ctrl+A is bound to the Findings list body; it selects only the currently
  visible filtered rows. It is not bound to `document`/`window` and does not
  fire when another control owns focus.
- Space toggles the focused row. Arrow keys move focus only and never change
  selection or engineering data.
- Escape clears the selection; a second Escape (selection already empty) exits
  the mode.
- `Velja allar sýnilegar`, `Hreinsa val`, `Hætta fjölvali` and an explicit
  per-row `Opna í skoðun` action are available. Inspecting a finding does not
  discard the bulk selection.
- Entering/leaving the mode does not clear or reload the active evidence. The
  PDF panes are not rebuilt for each selected row.
- Changing the list filter clears the selection with a visible toast. Changing
  the project or the analysis run resets the mode; missing identities are pruned.

## 3. Four bulk-action implementations

The toolbar offers exactly the existing four reviewer decisions:

1. `accepted` — `Staðfesta sem raunverulega athugasemd`
2. `rejected` — `Hafna — á ekki við`
3. `deferred` — `Þarfnast frekari rannsóknar`
4. `resolved` — `Merkja sem leyst`

`unreviewed` is deliberately not offered in bulk: it is a reset, not a review
decision. All four use the existing `REVIEW_STATUSES`/allowed-transition table
and the existing `review_events` audit. The machine finding, evidence and
classification are untouched.

## 4. Transaction and persistence semantics

- The engine opens **one** SQLite transaction for the whole batch.
- For every item it rechecks: the exact run exists, the row exists, the row
  belongs to that run, the expected revision matches, and the requested
  transition is allowed.
- Any validation/conflict/not-found/duplicate item raises and rolls the entire
  transaction back. The caller never sees a partially applied batch as success.
- Each changed finding gets its own `UPDATE`, `review_revision + 1` and its own
  append-only `review_events` row. Records, revisions and provenance are not
  merged.
- A finding already in the requested status with the same effective note is
  reported `changed=false` and writes nothing. A retry of the same batch is a
  no-op, not a duplicate audit event.
- When no shared explanation is supplied, **each finding keeps its existing
  note**. When a shared explanation is supplied, it is recorded independently on
  every affected finding and the UI labels it as a shared reviewer note; it
  never replaces engineering evidence.
- The frontend does not treat its optimistic state as persistence. After the
  native call it re-reads the authoritative review contract and reports one
  success/failure message. The affected findings remain individually reviewable.

## 5. Tests and native screenshots

Automated:

```powershell
cd desktop
npm run typecheck
npm run test:review-multiselect
npm run test:bulk-review
npm run test:layout
npm run test:review-list
npm run test:analysis
npm run test:analysis-copy
npm run test:assistant-context

cd ..\bim_review_engine
python -m pytest tests\test_bulk_review.py -q
python -m pytest tests\test_phase5c_review.py tests\test_phase5c_bridge_review.py -q
python -m pytest tests -q
```

- Selection helper: 1/10/38/300-row cases; toggle, Shift range, Ctrl+Shift,
  scoped select-all, arrow/focus separation, Escape, pruning, mixed-state
  eligibility.
- Static wiring: ordinary click preserved, four actions, no global key capture,
  confirmation/cancel, shared-note path, run invalidation, single-service
  Rust/bridge wiring.
- Engine: mixed phase-3/visual findings, independent note/history, atomic stale
  rollback, retry no-duplicates, empty/duplicate/cross-run/status refusals,
  10/100/250-row batches and real bridge subprocesses (10 tests).
- Full Python: **2 910 passed, 20 skipped, 1 failed** in 24m00s. The failure is
  the documented pre-existing `run_liveness.py: socket` audit, unrelated to this
  slice.
- Desktop: typecheck clean; 145/145 layout checks; review-list, analysis,
  analysis-copy, assistant-context, bulk selection and bulk wiring contracts
  pass. `test:layout:browser` retains the same 3 pre-existing `verkefni`
  closed-`<details>` harness failures recorded in CORE-AI-6R; the rendered review
  interactions themselves pass and this is not a bulk-review regression.
- Rust: **173 unit + 3 integration passed, 0 failed, 1 ignored**.
- Packaging guards: release publication, qualification, toolchain and installer
  hooks pass. `workspace_paths.tests.ps1` retains its documented 3
  environment failures for mojibake sibling folders; this is not a bulk-review
  regression.

Native Tauri/WebView2 (isolated debug app, CDP target verified as the
application page only; `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and
`WEBVIEW2_USER_DATA_FOLDER` under `%TEMP%\kilo\core_results_9\bulk`):

- Fixture: `snapshots/bulk_review/tools/build_fixture.py`, a disposable
  38-finding clone of the preserved CORE-RESULTS-9 synthetic production-pipeline
  fixture. No real client data is used.
- `native-acceptance.json`: **16/16 PASS** — ordinary click, enter mode without
  changing the active evidence, Ctrl selection, Shift range, inspect without
  clearing, list-scoped Ctrl+A/Escape, filter clear, cancel, bulk reject with a
  shared note, defer/accept/resolve, mixed eligible/ineligible confirmation,
  38-row selection and viewer stability.
- `native-keyboard.json`: **5/5 PASS** — Ctrl+Shift extension, Ctrl+A outside
  the list unchanged, list Ctrl+A/Escape, Space/Arrow focus, project switch
  invalidation.
- `native-restart.json`: **2/2 PASS** — statuses persisted after a full process
  restart; multi-select off on restart; the unchanged single-finding decision +
  `Vista yfirferð` path still works; 2 PDF panes remain.
- `native-failure.json`: **1/1 PASS** — a legitimate concurrent reviewer write
  to one selected finding made the whole batch fail atomically: the other
  selected finding stayed `Óyfirfarið`, the concurrently written finding showed
  `Frestað`, the single failure toast read `Engum athugasemdum var breytt
  (2 í lotunni): athugasemdin hefur breyst síðan hún var sótt (vænt 0, raun 1)`,
  no success toast appeared, the modal closed, and the selection/toolbar stayed
  available for a corrected retry.
- Console/page/request diagnostics: 0 errors in all probes.
- Screenshots: `snapshots/bulk_review/screenshots/` —
  `01-multi-selected-38.png`, `02-bulk-confirm.png`, `03-bulk-notes.png`,
  `04-bulk-confirm-38.png`, `05-restart-persisted.png`.

Persistence spot-check (read-only SQLite): the rejected group kept independent
revisions/events with the shared note; the defer/accept/resolve groups each
advanced independently; IDs 1, 2 and 3 ended `resolved` with their own notes
preserved; unselected unreviewed IDs remained revision 0. Both report kinds
were generated from the same run: management 6 pages / 38 findings / buckets
15 confirmed, 1 investigation, 15 unreviewed, 7 rejected; detailed 82 pages /
38 findings. The detailed report contains `Leyst`, `Hafnað`, `Frestað` and the
shared note. The deterministic assistant answered
`4 athugasemdum hefur verið hafnað` and reported the same current status counts
(`resolved 3`, `unreviewed 15`, `rejected 4`, `accepted 15`, `deferred 1`).

## 6. Regression outcomes

- The ordinary single-finding click/workflow is unchanged and was exercised in
  the native probe and restart probe.
- The side-by-side PDF panes remained loaded while 38 rows were selected.
- Existing review semantics (append-only events, revisions, no-change conflict)
  pass the original Phase 5C tests.
- No comparison rule, OCR authority, finding generation, schema, provider,
  assistant contract, report builder or installed data changed.

## 7. Installed release version and hashes

The release was built with the existing release process from clean commit
`f7b7b6f664df6813b2a8d0f609ef32b062b90c57` (`source_dirty=false`,
`source_override=false`) using:

```powershell
.\build_release.ps1 -Mode installed -Channel release -Version 0.9.3 `
    -OfflineWebView2 -ReleaseOcr
```

with `.venv-ocr` on PATH (Python 3.12.10 / PyInstaller 6.22.3 / hooks 2026.9).

| Artifact | Value |
|---|---|
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.3-x64.exe` |
| Installer bytes | 342,711,263 |
| Installer SHA-256 | `91D10699272234AB824550F25AA380A34DF1892489D41F97F0381A18F4DF406D` |
| Main executable SHA-256 | `2F747D734756C3549015A6BD9A98F15FC569139C139ED518F5C1EC3DDDE0171C` |
| Engine executable SHA-256 | `DB7FB6078D0B4AA561D9350DB32335E2F8F3E5D5C89B23EB15C92D4FCEC2F370` |
| Engine tree SHA-256 | `5fb10f76c9c6573696e6ee01d737ffbcda8dbf940b3611188e833640a2134230` |
| Engine files | 128 |
| OCR marker SHA-256 | `6BA0884DE7098CBC4157C191D9D967C2FCF2F034B6CF1B55870CCD14BB8D03C6` |
| OCR models | cls `E47ACEDF…`, det `090F04AB…`, rec `6F327246…` (3 verified) |
| Offline WebView2 | 1.3.307.15, `62863F0F…`, Microsoft signer valid |
| Signature | `NotSigned` |
| Defender | No threats on identical installer bytes, installed main exe or `bim_bridge.exe` (local scan; not vendor certification) |

The manifest is `dist/phase6c/release/build-manifest-0.9.3.json`. No source
version files remain modified after the build (clean tree).

## 8. OCR/native/assistant/report regression verification

All of this was exercised through the **installed frozen engine**, not the
source Python environment:

- **OCR:** `ocr-status` reported `available`, frozen build, qualification
  authorized, three models verified, ONNX Runtime 1.31.0 CPU. A fresh run on a
  disposable synthetic scanned source performed real local OCR: 2 pages, 1 OCR
  region required/completed, 12 dimension annotations (11 native + 1 OCR), 1
  OCR annotation geometry-corroborated, 1 OCR-assisted V1 comparison admitted,
  and **0** `visual_model_responses`. No provider or network path was used.
- **Native contracts:** installed `review-contract` succeeded on the preserved
  synthetic Core 3A/3B data (2 and 3 findings, 12 comparisons represented in
  each contract) with no schema change.
- **Bulk decisions:** installed `review-findings-bulk` on a disposable copy of
  the 38-finding fixture changed exactly 5 of 5 selected unreviewed findings,
  left the 14 unselected unreviewed findings at revision 0, preserved the 19
  pre-existing accepted findings, appended 5 independent review events and
  recorded the shared note on each selected finding.
- **Reports:** installed `review-report` produced the management report
  (6 pages, 38 findings, reviewer decisions in aggregate) and the detailed
  report (82 pages, 38 findings, `Hafnað` rows and the shared note present).
- **Assistant:** installed `review-assistant` answered
  `5 athugasemdum hefur verið hafnað.` for intent `findings.rejected`, matching
  the authoritative state.
- **Native installed UI, read-only:** 5/5 journeys on an installed 38-finding
  project — ordinary single click (2 PDF panes, detail panel), enter
  multi-select (38 checkboxes, active evidence unchanged), 3-row Ctrl selection,
  confirmation with exact affected list, cancel (no status changed), and exit.
  No review write was made to MAIN. The installed project identifier and
  screenshots are withheld because they show installed project metadata and
  drawing content; the aggregate result is
  `snapshots/bulk_review/installed-ui-readonly.json`.

## 9. MAIN backup and installed-upgrade results

- MAIN was 0.9.2 (`%LOCALAPPDATA%\Teikningayfirferð`, exe
  `C540DA47…`, data root `%LOCALAPPDATA%\Teikningayfirferd`).
- A verified backup was created while the application was closed:
  `%LOCALAPPDATA%\Teikningayfirferd-backup-0.9.2-20261105-121930`
  (2,823 files, 664,098,538 bytes, 18 SQLite databases, all integrity checks
  `ok`, 161 findings / 542 visual findings / 8 review events).
- The installer ran silently with the current user's standard permissions
  (no administrator elevation). Installed version is **0.9.3**; the installed
  main and engine hashes match the manifest above.
- After upgrade, all 18 main `.sqlite3` files are **byte-identical** to the
  backup: composite SHA-256
  `00da6ddb0d68f73aff6b40be6c7721505b8a28f214c9ea41aa71c7183cb16852` before and
  after; 0 integrity failures; row totals unchanged (18 runs / 161 findings /
  542 visual findings / 8 review events). Only SQLite `-wal`/`-shm` sidecars
  changed from read-only audit opens. Evidence:
  `snapshots/bulk_review/installed-pre-upgrade.json`,
  `installed-post-upgrade.json` and `installed-release-verification.json`.
- Existing review decisions remain available (the installed read-only UI
  displayed existing statuses; no write was performed).

## 10. USB hash and delivery record

- The USB device was discovered rather than assumed: one removable USB volume,
  `D:`, FAT32, 15,713,239,040 bytes, 15,037,431,808 bytes free at discovery.
- Unrelated contents were preserved. A new version-specific folder was created:
  `D:\Teikningayferd-0.9.3`. The existing `D:\Teikningayferd-0.9.2` and
  `D:\Forritun` folders were not modified.
- Contents: `Teikningayfirferd-Setup-0.9.3-x64.exe`,
  `LEIDBEININGAR_IS.md`, `THAKMARKANIR_IS.md`, `SHA256SUMS.txt`,
  `BUILD-INFO.json`.
- The installer copy was re-hashed **directly on the USB**:
  `91D10699272234AB824550F25AA380A34DF1892489D41F97F0381A18F4DF406D` — identical
  to the release artifact.
- The volume was ejected safely; `D:` is no longer accessible after ejection.

## 11. Remaining limitations

- The source slice is not independently reviewed or certified.
- The run-change invalidation path is implemented and its identity pruning is
  unit-tested, but the native probes exercised project-switch invalidation; a
  real re-analysis run change was not driven through the native UI.
- The bulk action is intentionally **all-or-nothing**. A concurrent change to any
  selected finding rolls the whole batch back and shows one truthful failure;
  the reviewer must refresh and retry. There is no per-item partial-success mode.
- Bulk selection is scoped to the review list's own filter. Results-page filters
  are not used to define the review list, preserving the existing behavior.
- The shared explanation is one optional note per action. There is no per-finding
  note editor inside the bulk dialog.
- No new schema; existing databases and review events are unchanged.
- Installed MAIN was exercised read-only for the UI journeys. Bulk write
  persistence was proven with the installed frozen engine on a disposable
  fixture, not by writing to MAIN. A real re-analysis run change was not driven
  through the installed UI. Native Save As was not re-automated in this slice;
  both report builders were run through the installed engine.
- The installed UI screenshots are intentionally not committed because they show
  installed project metadata and drawing content. Synthetic-fixture screenshots
  are committed instead.

## 12. Final controlled-pilot verdict

**READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT** — unsigned, policy-permitted
local use. **NOT READY FOR GENERAL SIGNED DISTRIBUTION.**

The release-channel 0.9.3 installer was built from clean commit `f7b7b6f`,
installed with standard-user permissions over 0.9.2, preserved all 18 main
databases byte-for-byte, passed installed OCR/native/bulk/report/assistant
verification, and was delivered with a recomputed hash to
`D:\Teikningayferd-0.9.3` on the USB.

This verdict is the implementer's evidence record, not independent adversarial
review, human certification or vendor signing.
