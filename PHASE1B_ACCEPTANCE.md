# PHASE 1B — make the undecided view the starting point

**Date:** 2026-11-12
**Status:** implemented in source, uncommitted, unreleased
**Scope:** TypeScript only (`desktop/src/findings.ts`, `desktop/src/state.ts`,
`desktop/src/views/nidurstodur.ts`, `desktop/src/i18n.ts` additions,
`desktop/scripts/review_list_test.mjs`). No engine, Rust, schema or contract
change. Phase 1A (`isUndecided`, `nextUndecidedFinding`, the `unreviewed` mode
and **Næsta óyfirfarna**) keeps its status semantics; the helper bodies that
define the undecided rule were not changed.

## 1. Verified current source state

- `openFindingInReview(kind, id)` previously widened the review list only for a
  rejected finding while `active` was selected. Every other excluded finding
  (for example accepted under `unreviewed`) could be selected while the list no
  longer contained it, so previous/next could jump to row 0.
- `selectProject` reset `reviewListMode = "active"` before the contract existed.
  Same-project `loadContract` refreshes (save, reanalysis) never reset it, which
  is the required behaviour to preserve.
- `contract.findings` can contain `machine_stale` historical rows (the contract
  explicitly preserves them; the report scope already excludes them from its
  "unreviewed" count). `isUndecided` is intentionally status-only, so the stale
  scope had to be handled in the new default/card and in the `unreviewed` list
  membership, without changing `isUndecided` itself.
- `findingStats.needsReview` groups `unreviewed` and `open`. The new card does
  not use it: it counts `isUndecided` only, so `open` is a recorded decision.

## 2. Implemented

### 2.1 New pure helpers (`findings.ts`)

- `modeToRevealFinding(finding, mode)` returns `mode` unchanged when
  `reviewListIncludes` already contains the finding, otherwise `"all"`.
- `defaultReviewListMode(findings)` returns `"unreviewed"` when at least one row
  is `isUndecided`, otherwise `"active"`; an empty list returns `"active"`.
- `reviewListIncludes(f, "unreviewed")` now requires `isUndecided(f) &&
  !f.machine_stale`. A stale row keeps its row and review and remains visible in
  **Allar**, but it is not current pending work. `isUndecided` and
  `nextUndecidedFinding` themselves are unchanged.

### 2.2 Reveal (`state.ts`, `openFindingInReview`, lines 312–333)

`const revealMode = finding ? modeToRevealFinding(finding, state.reviewListMode)
: state.reviewListMode;` is computed before `selectFinding`. If it differs from
the current mode it is applied, `selectFinding` runs with its existing
unsaved-draft guard and history load, a failed selection restores the previous
mode, and `setView("teikningayfirferd")` is followed by `emit("reviewList")`.
The original rejected-in-active case still resolves to `"all"`; the old
`revealRejected` boolean is replaced by the general mode comparison.

### 2.3 Default mode (`state.ts`, `selectProject`, lines 794–808)

The mode is chosen **after** the `loadContract`/status `Promise.all` and its
`finally` block, from the now-loaded contract:

```ts
const loadedContract = state.contract as ReviewContract | null;
const currentFindings = (loadedContract?.findings ?? []).filter((f) => !f.machine_stale);
const initialReviewMode = defaultReviewListMode(currentFindings);
if (state.reviewListMode !== initialReviewMode) {
  state.reviewListMode = initialReviewMode;
  emit("reviewList");
}
```

**Why this location.** `selectProject` is the single project-change boundary: it
is the only place that assigns `state.selectedProjectId` and the existing code
that resets `reviewListMode = "active"` lives there. That reset happens before
the contract exists, so the contract-driven default must be applied after the
initial load. `loadContract` also runs for same-project refreshes after a saved
decision or a reanalysis, so placing the default there would override a
reviewer's chosen view on reload; it was deliberately not used. The assignment
is guarded so a later refresh cannot re-run it.

### 2.4 Results card (`nidurstodur.ts` + `i18n.ts`)

`startReviewSection(contract)` is appended before `summarySection` in the
Results render (line 425/426). It returns `null` unless at least one **current**
(`!machine_stale`) finding is `isUndecided`. The compact card reuses the existing
`card`, `card-head`, `card-body`, `spacer`, `hint` and `btn primary` classes; no
CSS was added. It shows:

- title `Hefja yfirferð`;
- count `N athugasemdir án ákvörðunar` with `formatNumber`, matching neighbouring
  count strings (the project has no plural-form table);
- primary button `Opna fyrstu óyfirfarnu`, which calls `openFindingInReview` for
  `nextUndecidedFinding(currentFindings, null)`. The reveal logic then widens the
  list if necessary.

The existing summary cards, filters, issue grouping and findings table are
unchanged.

## 3. Tests first

`scripts/review_list_test.mjs` gained coverage for both new helpers before the
exports existed; `npm run test:review-list` failed first because
`../src/findings.ts` did not export `defaultReviewListMode`/`modeToRevealFinding`,
then passed after implementation.

Coverage includes all four modes × `unreviewed`/`open`/`accepted`/`deferred`/
`resolved`/`rejected`, the explicit rejected-in-active and accepted-under-
unreviewed boundaries, `defaultReviewListMode` for empty/undecided/all-decided/
open-only lists, and stale `machine_stale` exclusion from the undecided view and
save-following navigation.

## 4. Automated verification (from `desktop/`)

| Command | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm run test:review-list` | pass |
| `npm run test:layout` | 147/147 checks pass (unchanged total) |
| `npm run test:analysis` | pass |
| `npm run test:assistant-context` | pass |
| `npm run test:localization` | pass |

No cargo or pytest was run: no Rust/Python source changed.

## 5. Native DEV Tauri/WebView2 acceptance (Phase 1A + 1B)

**UI ran.** The actual source DEV application was launched with isolated
`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, `WEBVIEW2_USER_DATA_FOLDER` and a
dedicated WebView2 CDP port. The only target driven was the verified application
page `http://127.0.0.1:1420/` (title `Teikningayfirferð`); no personal browser
tab or installed production data was touched.

Fixture: the preserved synthetic CORE-RESULTS-9 production-pipeline fixture
(`python snapshots/core_results_9/tools/build_fixture.py --force`), rebuilt in
`%TEMP%\kilo\core_results_9\gui`. Project A has two findings (one accepted), B
has one unreviewed finding. One additional **synthetic stale unreviewed row** was
inserted into A's disposable SQLite database by copying a visual finding under a
superseded native visual run; the read-only contract check confirmed
`machine_stale: true` for it before the UI run. No client or installed data was
involved.

10/10 journeys passed:

1. Results shows the **Hefja yfirferð** card above the summary (DOM index 1 vs
   the summary container at 2) and reports `1 athugasemdir án ákvörðunar` — the
   current undecided row only, not the stale unreviewed row.
2. The card button opens the first current undecided finding with the list on
   **Óyfirfarið** (visible list row only `visual_finding:2`).
3. **Næsta óyfirfarna** works in that view and shows the no-other-undecided hint
   instead of jumping to the stale row.
4. Opening the accepted finding from Results while Óyfirfarið is selected widens
   the list to **Allar**, selects and shows it.
5. The **Óyfirfarið** filter shows only current undecided work.
6. The reveal path consults the existing dirty-draft guard once. With a
   controlled synchronous `window.confirm` returning `false`, the chosen mode is
   restored, the drafted finding stays selected and the unsaved note is
   preserved.
7. Saving a decision (accept) keeps the chosen **Óyfirfarið** mode; the decided
   row leaves the queue and the honest empty state appears.
8. With no current undecided row, the Results card is absent (the stale
   unreviewed row is not counted).
9. Switching to project B selects **Óyfirfarið** by default and opens B's own
   undecided finding.
10. Switching back to project A (now all current rows decided) selects **Virkar**
    by default; the stale row does not force the undecided queue.

Console errors, page errors and failed requests: **0**. One Results screenshot
was captured from the synthetic fixture only.

## 6. Confirmed limitation — pre-existing native dirty-draft confirmation

The first native dirty-draft attempt (before instrumenting `window.confirm`)
showed that the unsaved note was discarded with no dialog. The running WebView2
reports:

```js
String(window.confirm)
// "async function(i){return await n('plugin:dialog|confirm',{message:i.toString()})}"
```

`selectFinding` guards a dirty draft with `if (!window.confirm(...))`. In the
native Tauri runtime the call returns a Promise (always truthy), so the decline
branch never runs and every selection change silently discards the draft. This is
a pre-existing defect in the selection workflow, not introduced by Phase 1B, and
it affects the reveal path and ordinary row navigation alike. A correct fix
requires an asynchronous confirmation/selection flow (or a safe synchronous
refusal) across callers and files outside this bounded slice; the save path,
`expectedRevision` logic and review decisions were not changed.

Consequently the Phase 1B acceptance criterion "the automatic reveal behavior
must not lose unsaved review text" is **NOT satisfied in the native runtime**,
even though the reveal path correctly honours the guard's boolean contract when
the guard receives a synchronous answer. This is the reason for the blocked
verdict below.

## 7. Engineering and safety boundaries

- No finding status, save path, `expectedRevision`, contract or the meaning of
  `open`/`rejected` changed; the card is navigation only.
- No finding is hidden from **Allar**; stale rows keep their review and stay
  visible there.
- `isUndecided` still treats only `unreviewed`/missing as undecided; `open` is a
  recorded decision.
- No engine, Rust, schema, contract, provider, OCR/VLM, scheduler, installer or
  installed-data change.
- No page-number column, zoom behaviour or Phase 1C work was added.

## 8. Final verdict

**IMPLEMENTATION BLOCKED** for the full Phase 1B acceptance: the bounded source
slice is implemented and all automated gates plus 10/10 native DEV journeys pass,
but the required native unsaved-draft safeguard is defeated by the pre-existing
Tauri `window.confirm` async mismatch. Unblocking requires a separate authorized
correction to the selection/confirmation workflow.
