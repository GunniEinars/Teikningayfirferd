# RESULTS BULK REVIEW — RELEASE ACCEPTANCE

Date: 2026-11-05
Scope: multi-selection and bulk reviewer decisions in the Drawing Review
(`Teikningayfirferð`) Results workspace; release build, installed acceptance and
USB handoff.

Status: **SOURCE, AUTOMATED TESTS AND NATIVE SOURCE-APP ACCEPTANCE PASS. RELEASE
AND INSTALLED ACCEPTANCE ARE RECORDED BELOW WHEN COMPLETED.** This is an
implementer's record, not an independent adversarial review or organizational
certification.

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
  pass.
- Rust library: **171 passed, 0 failed**.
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

_Pending build and installed acceptance. The target is release-channel 0.9.3
with the full OCR payload and offline WebView2, built from the exact committed
source checkpoint below._

## 8. OCR/native/assistant/report regression verification

_Pending the frozen release build and installed run. Source-level evidence is in
section 5; no claim is made here until the installed artifact is exercised._

## 9. MAIN backup and installed-upgrade results

_Pending. MAIN is currently 0.9.2; no installed data has been modified by this
slice yet._

## 10. USB hash and delivery record

_Pending. The connected USB device will be discovered rather than assumed, and
the installer SHA-256 will be recomputed directly on the USB._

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

## 12. Final controlled-pilot verdict

**SOURCE IMPLEMENTATION, AUTOMATED TESTS AND NATIVE SOURCE-APP ACCEPTANCE:
PASSED.** Release/install/USB verdict is recorded after the release gates in
sections 7–10. The feature is not presented as independently reviewed or as
signed general distribution.
