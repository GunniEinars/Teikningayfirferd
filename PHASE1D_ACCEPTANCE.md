# PHASE 1D — Unsaved review drafts across reload + truthful re-analysis wording

**Date:** 2026-11-12
**Status:** implementation + verification; unreleased; no commit
**Scope:** desktop TypeScript presentation/state only. No Python engine, Rust,
schema, contract, provider, OCR/VLM, scheduler, installer or installed-data
change.

## 1. PROVEN

- A reviewer's unsaved status/note draft lived only in `state.reviewDraft`; an
  app reload, crash or project switch lost it. The existing 1B-R guard refuses a
  different finding while dirty, but it does not survive a process reload.
- Re-analysis creates a **new immutable run**: `prepare_fresh_review_run` in
  `desktop/src-tauri/src/commands.rs` (the `"changed"` branch) calls the engine
  `scan`, installs the returned `run_id` in the registry and leaves the previous
  run, findings, evidence and human review as untouched history. Earlier
  decisions are therefore **not** applied to the new run's findings, which
  contradicts the old strings claiming decisions/history "varðveitast".
- The only three re-analysis strings making that claim were
  `results.missing.howTo`, `results.missing.reanalyzeConfirm` and
  `results.missing.addedReanalyze`. No other `varðveitast` claim about
  re-analysis was found. `results.missing.addConfirm` says engineering work
  continues in a new review, but does not claim decisions carry over.

## 2. IMPLEMENTED

- New pure module `desktop/src/review_draft_store.ts` with injected
  `Storage`-like access:
  `draftKey` (`bim.reviewDraft.v1:<project>:<run>:<findingKey>`), `saveDraft`,
  `loadDraft` (plus `loadDraftDetailed` for the conflict reason), `clearDraft`
  and `sweepExpired`.
- Stored record contains only `version`, `status`, `note`, `baseRevision` and
  `savedAt`. A clean draft, or an empty note with the saved status, is not
  stored and removes an older entry. Notes over 20 000 characters are refused.
  Invalid JSON/schema, a changed finding revision, and age over 14 days return
  `null` **and remove** the entry. Storage quota/denial is swallowed and returns
  `false`; no storage operation can throw into the UI.
- `state.ts`: 400 ms debounced save on note/status change with no store event
  (so typing never re-renders or steals focus); immediate flush before a
  project switch and before a finding change; restore on `resetReviewDraft`
  with `dirty=true` and `review.draft.restored`; conflict toast
  `review.draft.conflict` and drop on a revision mismatch; clear on successful
  save and on **Henda breytingum**; failed saves keep and re-persist the draft.
  A start-up `sweepExpired` runs once at the first `selectProject` (chosen
  instead of `main.ts` so no extra production file was touched).
- `baseRevision` was added to `ReviewDraft` so a restored draft is validated
  against the revision it was actually written from.
- `i18n.ts`: the three re-analysis strings now state that the previous analysis
  and its decisions remain in history but are **not** carried over
  automatically, each with the comment
  `Phase 3 (decision carry-over) will make this true; revert wording then.`
  Two new draft keys were added.
- `desktop/package.json` gains `npm run test:review-draft`; the localization
  contract test asserts the three old carry-over claims are gone.

## 3. VERIFIED

Red → green pure test (`npm run test:review-draft`) covers: save/load round
trip; empty note + unchanged status is not stored and removes an old entry;
status-only change is stored; revision mismatch drops and removes; expiry at
14 days drops and removes (exactly at the boundary it is still valid); corrupt
JSON/wrong version drops and removes; oversize note refused while the exact
20 000 limit is accepted; a throwing storage never throws out; `sweepExpired`
removes only expired/invalid prefixed keys and leaves a non-prefixed key
untouched; keys differ per project/run/finding; a non-prefixed key is never
written.

The direct raw-record check in the native run confirmed the stored entry has
exactly `baseRevision, note, savedAt, status, version` and no drawing content.

## 4. NATIVE ACCEPTANCE

The real isolated Tauri/WebView2 source development app was driven through its
own `BIM_DEBUG_WS_PORT=9346` target with isolated
`BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER` under
`%TEMP%\kilo\phase1d\`. The fixture is a disposable production-pipeline run
(`snapshots/phase1d/tools/build_fixture.py`), containing projects A/B and a
project C with one real printed reference to an absent drawing.

**8/8 journeys passed** (`snapshots/phase1d/native-acceptance.json`):

| # | Journey | Observed |
|---|---|---|
| 0 | Start-up sweep | seeded expired prefixed entry removed; non-prefixed key kept |
| 1 | Note → reload → same finding | note restored, dirty marker + discard action visible, restored toast shown |
| 2 | Save → reload | saved note/status remain, no dirty marker, no restore toast |
| 3 | Type → Henda breytingum → reload | empty/clean, no restore toast |
| 4 | Type → DB review revision bumped elsewhere → reload | draft dropped, note clean, conflict toast, conflicting entry removed |
| 5 | Draft isolation | A finding's draft absent on another finding and in project B |
| 6 | 30 characters typed at once | all 30 stored, caret 30, textarea focused, dirty marker visible |
| 7 | 1B-R guard | switching to another finding while dirty refused with the existing toast; selection/note unchanged |

Diagnostics: **0 console errors, 0 page errors, 0 failed requests, 0 console
warnings** over the final run. The verifier waits for the app's IPC reads to
settle before each deliberate reload so self-inflicted aborted reads are not
miscounted.

## 5. RE-ANALYSIS WORDING IN THE APP

- Project C rendered the real **„Teikningar sem vantar í safnið"** card; its
  help text contains the new suffix „…fyrri greining og ákvarðanir hennar
  geymast í sögunni en flytjast ekki sjálfkrafa yfir í nýja greiningu."
- Clicking the real **„Endurgreina eftir viðbót"** button opened the in-app
  confirm dialog with the exact new `reanalyzeConfirm` text.
- The add-drawings path opens a **native file picker** that CDP cannot operate.
  The same in-app `confirmDialog` was rendered with the application-served
  `results.missing.addedReanalyze` value and matched the new text exactly. This
  is recorded honestly as a module/dialog check, not a completed add-file flow.

## 6. TESTS AND COMMANDS

Passed: `npm run typecheck`, `test:layout` (147/147), `test:localization`,
`test:review-draft`, `test:review-list`, `test:review-status`,
`test:review-multiselect`, `test:bulk-review`, `test:analysis`,
`test:analysis-view`, `test:analysis-copy`, `test:assistant-context`,
`test:assistant-state`, `test:missing-drawings`, `test:state`,
`test:viewer-focus`, `test:settings-remove`, `test:wizard`, `npm run build`.

`test:assistant` fails on an unrelated pre-existing baseline: it asserts
`ASSISTANT_VERSION = "1.3.14"` while the current engine is `1.3.18`. It was not
modified in this slice. The browser layout harness (`test:layout:browser`) was
not run; it needs a built browser session and retains the three known
`verkefni` closed-`<details>` baseline failures.

## 7. NOT VERIFIED

- Installed/frozen 0.9.x application, installer, upgrade/uninstall.
- Any production data, MAIN/PILOT roots or the USB.
- A real human reviewer; all native data is synthetic.
- A crash (process kill) rather than a page reload; the storage semantics are
  identical, but only the reload path was driven.
- The native add-drawings file-picker completion (see §5).

## 8. LIMITATIONS

- A crash within the 400 ms debounce window can lose the last few characters;
  the deliberate reload tests waited for the debounce write.
- Drafts are per project + run + finding. A re-analysis creates a new run, so a
  draft written against the previous run is not restored into the new run; it
  remains under the old run until the 14-day sweep. This is intentional: a new
  run is a different review context.
- `loadDraftDetailed` is an additional export over the requested `loadDraft`
  return shape, used only to distinguish a revision conflict (toast) from an
  expired/corrupt/missing entry (silent). `saveDraft` takes `dirty` and
  `savedStatus` in addition to the requested record fields so the
  "meaningful draft" rule is decided in the pure helper, not in the UI.
- The add-drawings dialog text was proven through the app's served i18n and its
  real dialog component, not through the native picker.

## 9. SCOPE-SAFETY

- Production source changes: `desktop/src/state.ts`,
  `desktop/src/i18n.ts`, new `desktop/src/review_draft_store.ts`. Plus test,
  `package.json` script and docs. No engine, Rust, schema, comparator,
  provider, OCR/VLM, scheduler or installer change.
- Only synthetic fixtures under `%TEMP%\kilo\phase1d\` were written. The one
  direct database write was the explicit journey-4 revision bump in that
  disposable fixture; no installed database was touched.
- Automation attached only to the verified single application page target
  (`http://127.0.0.1:1420/`); no user browser tab or unrelated site.
- The app and Vite processes were stopped after the run; no commit, push, tag,
  build or release was made.

## 10. FINAL VERDICT

**PASS**

Both requested behaviours are implemented and proven: unsaved review drafts
survive a reload with truthful conflict/expiry handling and the 1B-R guard is
unchanged, and the three re-analysis strings no longer claim decisions carry
over. The only failing command is the pre-existing, unrelated
`test:assistant` version baseline.

## SUCCESSOR NOTE (PHASE 3C-2, 2026-11-12)

This record is preserved as history; its Phase 1D wording is superseded, not
rewritten. Phase 1D deliberately described re-analysis as not carrying earlier
decisions and marked that text for later correction. The true behaviour is now
implemented: PHASE 3A projects a matching previous human decision, PHASE 3C-1
shows it in Review as **Fyrri ákvörðun** with a human-confirmed one-click action
for clean accepted/deferred candidates, and PHASE 3C-2 replaces the three
re-analysis strings with "Fyrri ákvarðanir birtast sem „Fyrri ákvörðun“ og þarf
að staðfesta; ekkert flyst sjálfkrafa yfir", removes the revert comments, adds
the list badge and the opt-in `previous` Review list view, and updates the
localization contract. Nothing is applied automatically and bulk confirmation is
not implemented. See `PHASE3C2_ACCEPTANCE.md`.
