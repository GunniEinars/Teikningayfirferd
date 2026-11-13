# PHASE 1B-R — make the unsaved-review-draft guard work in Tauri

**Date:** 2026-11-12
**Status:** implemented in source, uncommitted, unreleased, not independently
reviewed
**Scope:** TypeScript only (`desktop/src/state.ts`,
`desktop/src/views/teikningayfirferd.ts`, `desktop/src/i18n.ts`,
`desktop/scripts/review_list_test.mjs`). No engine, Rust, schema, contract,
provider, OCR/VLM, installer or installed-data change.
**Supersedes:** the disclosed Phase 1B limitation (native `window.confirm`
async mismatch) recorded in `PHASE1B_ACCEPTANCE.md` §6 and `CHANGELOG.md`.

## 1. PROVEN

- The Tauri dialog replacement makes `window.confirm` asynchronous and its
  return value a truthy `Promise`. Phase 1B recorded the running WebView2
  value as `async function(i){return await n('plugin:dialog|confirm',...)}`
  and observed the native draft being discarded with no dialog
  (`PHASE1B_ACCEPTANCE.md` §6).
- The old `selectFinding` guard was
  `if (!window.confirm(...)) return false;`. A truthy Promise therefore never
  reached the refusal branch, so every selection change silently reset the
  draft.
- `setReviewListMode` already restores `previousMode` and emits `reviewList`
  when `selectFinding` returns false; `openFindingInReview` already restores
  `previousMode` and returns before `setView` (verified by reading
  `state.ts`, not changed).
- `desktop/src/state.ts` cannot be imported by the Node test runner directly:
  its relative imports are extensionless (`./api`), which the bundler
  resolves but Node does not (`Cannot find module ...src\api`). The test
  therefore registers a resolve hook that appends `.ts`, then imports the
  real production module.
- A second `window.confirm` remains in
  `desktop/src/components/settings.ts:340` (AI key removal). That is a
  different flow and is left untouched as instructed.

## 2. IMPLEMENTED

### 2.1 Deterministic guard (`state.ts`)

```ts
export function shouldBlockSelection(
  dirty: boolean,
  currentKey: string | null,
  nextKey: string,
): boolean {
  return dirty && currentKey !== nextKey;
}
```

`selectFinding(kind, id)` now:

- computes `key` and calls `shouldBlockSelection(...)`;
- when blocked, calls `toast(t("review.unsaved.blocked"), "info")` and
  returns `false` without touching `state.selection` or `state.reviewDraft`;
- otherwise performs the unchanged selection, `resetReviewDraft(kind, id)`,
  `emit("selection", "reviewDraft")` and `loadReviewHistory`.

The `window.confirm` branch is removed. `selectFinding` remains synchronous.

### 2.2 Explicit discard (`state.ts`)

```ts
export function discardReviewDraft(): void {
  if (!state.reviewDraft.dirty) return;
  const finding = currentFinding();
  if (!finding) return;
  resetReviewDraft(finding.kind, finding.finding_id);
  emit("reviewDraft");
}
```

It resets the draft for the **current** finding from its persisted
`review_status`/`review_note`, clears `dirty`, and re-renders the panel. A
clean draft is a no-op with no event.

### 2.3 Review detail action (`teikningayfirferd.ts`)

- New module-scoped `discardButton` reference, toggled by the existing
  `updateDirtyIndicator()` alongside `dirtyMarker`. Typing still emits only
  `reviewDirty`, so the textarea never loses focus; the button appears and
  disappears through the same lightweight path.
- The button is created next to the dirty marker with
  `t("review.unsaved.discardDraft")`, starts hidden when clean, and calls
  `discardReviewDraft()`. It is rebuilt with correct visibility whenever the
  panel re-renders.
- The reference is cleared in the empty-detail branch, like `dirtyMarker`.

### 2.4 Text (`i18n.ts`)

- `review.unsaved.blocked` = „Óvistuð athugasemd — vistaðu eða hentu henni
  áður en þú skiptir um athugasemd.“
- `review.unsaved.discardDraft` = „Henda breytingum“ (the existing
  `review.unsaved.discard` is „Henda og halda áfram“ and does not fit the
  button).
- The now-unused `review.unsaved.body`, `.discard` and `.keep` strings are
  retained; `review.unsaved.title` is still used by the dirty marker.

### 2.5 Tests first (`review_list_test.mjs`)

Coverage added before the production exports existed; the first run failed
with `TypeError: shouldBlockSelection is not a function`. Tests exercise the
real `state.ts` module (not a copied predicate) with only `window` stubbed:

- dirty + different key returns `false`, keeps selection, draft status, note
  and `dirty`, and records exactly one `info` toast with the exact text;
- dirty + same key returns `true` and re-initialises the draft;
- clean + different key returns `true` and loads the target's saved values;
- `discardReviewDraft` restores saved status/note, clears dirty, emits
  `reviewDraft` once and leaves the selection unchanged;
- clean discard is a no-op with zero events;
- `openFindingInReview` restores the previous list mode and never leaves
  Results on a refusal;
- `setReviewListMode` restores the previous mode and keeps the dirty draft
  when its candidate selection is refused;
- the `window.confirm` stub throws if the dead branch is ever called.

## 3. VERIFIED

Run from `desktop/` on the final tree:

| Command | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm run test:review-list` | pass (new guard block included) |
| `npm run test:layout` | 147/147 checks passed |
| `npm run test:analysis` | pass |
| `npm run test:assistant-context` | pass |
| `npm run test:localization` | pass |

The red state was observed before implementation (missing export), then the
same test file passed after implementation without weakening an assertion.

## 4. NOT VERIFIED

- Native Tauri/WebView2 click-through of the new button and toast. The
  isolated source app was launched on a freshly rebuilt CORE-RESULTS-9
  synthetic fixture with `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT` overrides, but
  its WebView2 process exposed no automatable CDP endpoint: Tauri supplies
  its own additional browser arguments, so
  `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9342` did not
  appear in the running `msedgewebview2.exe` command line. No UI claim is
  made from that attempt.
- Installed/frozen 0.9.7 application and any packaged candidate.
- The `settings.ts` AI-key removal confirmation (intentionally untouched).

## 5. LIMITATIONS

- The guard is a deterministic refusal, not a question. To switch findings
  with an unsaved draft the reviewer must save or press „Henda breytingum“.
  No asynchronous dialog is involved anywhere in this flow.
- `discardReviewDraft` does nothing if the contract/current finding has
  disappeared; it never guesses a key from the draft. This is fail-closed but
  means a theoretically orphaned dirty draft would remain until a contract
  reload.
- `settings.ts:340` retains the same asynchronous-`confirm` defect class for
  removing the saved AI key. It is a separate destructive flow and was
  explicitly out of scope; it is not fixed or certified here.
- The three dead unsaved-dialog strings remain in `i18n.ts` (no behaviour).

## 6. SCOPE AND SAFETY

- No async conversion of `selectFinding`; no caller signature changed.
- The seven other callers keep their existing signatures and behaviour.
- `setReviewListMode` and `openFindingInReview` were read and tested, not
  modified.
- No review status, saved note, `expectedRevision`, save path, finding
  identity, engine evidence, database, schema, contract or version changed.
- Nothing was committed, pushed, installed, released or written to installed
  data.

## 7. TEST DESIGN NOTES

- Node cannot import `state.ts` as-is, so the test uses
  `node:module.registerHooks` to map extensionless relative specifiers to
  `.ts`. This is test-only; production imports are unchanged.
- `window` is stubbed only for `setTimeout` (the toast timer) and a throwing
  `confirm`, proving the dead branch is not consulted.
- Because the real `state` singleton is used, the tests prove selection,
  draft and emit behaviour rather than re-implementing it.

## 8. NATIVE ATTEMPT RECORD

- Fixture rebuilt with
  `python snapshots/core_results_9/tools/build_fixture.py --force` (2
  projects, project A 2 findings with finding 1 accepted, project B 1).
- Debug app launched with isolated roots and a dedicated WebView2 profile;
  the window opened (`Teikningayfirferð — Yfirferð teikninga`) against the
  Vite dev server.
- CDP connection to `http://127.0.0.1:9342` failed. The observed WebView2
  command line contained Tauri's own
  `--disable-features=msWebOOUI,msPdfOOUI,msSmartScreenProtection` but no
  `--remote-debugging-port`, confirming the environment variable was ignored.
- The app and Vite processes were stopped; no installed data was touched.

## 9. FILES CHANGED

- `desktop/src/state.ts` — `shouldBlockSelection`, deterministic
  `selectFinding` refusal, `discardReviewDraft`.
- `desktop/src/views/teikningayfirferd.ts` — dirty-aware discard button and
  import.
- `desktop/src/i18n.ts` — blocked message and button label.
- `desktop/scripts/review_list_test.mjs` — production-state guard tests.
- `CHANGELOG.md`, `TESTING.md`, this report.

## 10. FINAL VERDICT

The source-level defect is corrected: an unsaved draft now blocks any
finding change with a truthful toast, and the only discard path is an
explicit, visible action. Automated gates pass. Native UI and installed
appearance remain **NOT VERIFIED** because no automatable isolated WebView2
target was available in this session.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
