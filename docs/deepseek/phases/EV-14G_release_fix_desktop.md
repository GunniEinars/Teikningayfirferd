# EV-14G — Release fix phase, desktop TypeScript side (fixes confirmed by EV-14C)

**Why (reviewer + advisor, 2026-11-15).** EV-14C found four S2 defects (F1-F4) and several observations in the desktop
surfaces. This entry fixes them. EV-14F (Python) was accepted before this entry; do not touch `bim_review_engine/`, `desktop/src-tauri/`
or any snapshot. You may change production code under `desktop/src/` and `desktop/scripts/`, but ONLY what is listed. No
refactor, no restyle, no new feature, no version change (the release version is bumped later by the reviewer).

Read first: `docs/deepseek/reports/EV-14C.md` (findings, evidence, observations O1-O8) and
`desktop/scripts/ev14c_review_probes.mjs` (the five expected-defect probes that these fixes must flip).

## Items

### F1 - previous-decision prefill with no status (`previous_decision.ts`, `types.ts`, `views/teikningayfirferd.ts`)
* `PreviousDecision.status` is typed `string | null` in `types.ts` (the engine emits `null` for a `chain_gap` entry); fix every
  type error this causes without `as` casts that hide it.
* `previousDecisionView`: `canPrefill` must be false when `pd.status` is `null`, empty or not one of the known review statuses.
  Entries whose status is a known status (including `rejected` and `resolved`) must STILL offer "Nota sem drög" as today; only a
  missing/invalid status loses it. `canConfirm` rules are unchanged. The banner for a status-less entry must still show its
  reason text and must not render a button that does nothing.
* Flip the two F1 probes in the probe script (remove them from `EXPECTED_DEFECTS`). Add a unit assertion to
  `scripts/previous_decision_test.mjs` for null status, empty string and a rejected status.

### F2 - discarding a draft must stick even if storage removal fails (`state.ts` ~470-485, `review_draft_store.ts` ~74-80)
* `discardReviewDraft` must leave the in-memory draft cleared and not dirty even when `localStorage.removeItem` throws:
  `resetReviewDraft` must not reload an entry the user just discarded. Implement with a small per-key "discarded this session"
  marker (module-level `Set`, cleared on the next successful save of that key), or by passing the knowledge that removal failed.
  The stored entry then still expires by the existing 14-day TTL; say so in the report. Never swallow the failure silently in a
  way that restores the draft; a failed removal may log through the existing mechanism but must not surface an error toast.
* Flip the F2 probe; add a case to `scripts/review_draft_store_test.mjs`.

### F3 - project-switch race around recovery (`state.ts` ~1024-1029, 1045-1104; pre-existing since 0.9.7)
* In `selectProject`, after all awaited reads, if the selected project is no longer `projectId`, return before any recovery
  decision. `reconcileAbandonedVisual(projectId)` and `reconcileAbandonedRun(projectId)` must (a) re-check
  `state.selectedProjectId === projectId` immediately before each bridge write call AND immediately before showing a toast, and
  (b) never read shared `state.visualStatus` / `state.runStatus` that may belong to another project: either read the status of
  that project through the function's own fetch, or verify that the shared status object's project id equals `projectId`
  (use whichever field already exists; if none exists, fetch fresh status for `projectId` inside the function).
* Flip the F3 probe (it must now show NO `recoverInterrupted`/`reconcileInterruptedRun` call for the project that is no longer
  selected, while the call log still shows the currently selected project's calls so the probe stays non-vacuous).

### F4 - AI-key removal needs a distinct confirming control (`components/settings.ts` ~357-390, `settings_remove.ts`)
* The first click on "Fjarlægja lykil" only arms. The destructive step must be a SEPARATE button element, not the same element
  re-labelled (a double-click on one button must never delete). Render, once armed: a distinct confirm button and a distinct
  cancel button next to it (Icelandic labels from `i18n.ts`; reuse the existing keys where they exist and add new keys only
  if needed). The existing 8-second timeout disarm and the "rerender disarms" behaviour stay. The arming button is disabled or
  hidden while armed so that a second click on the same screen position cannot hit the confirm control within the same
  gesture (the confirm control appears at a different position, or is disabled for 600 ms after arming; pick one and state it).
* `nextRemoveState` stays pure; keep `scripts/settings_remove_confirm_test.mjs` green and extend it with an event sequence
  `click-remove, click-remove` that must not delete.
* Flip the F4 probe. `EXPECTED_DEFECTS` in `ev14c_review_probes.mjs` is then EMPTY and the script must still exit 0 (an empty
  list stays supported; no probe is deleted).

### Observations to fix (small)
* **O3**: a `null` or empty contract response produces the raw English `TypeError` text after "Gat ekki hlaðið greiningargögnum:".
  Map any non-`Error`-with-Icelandic-message failure of the contract load to a fixed Icelandic sentence from `i18n.ts`
  ("Svar frá vélinni var ekki á réttu sniði.") and keep the raw message only in `console.error`.
* **O4**: the resume notice must say that resuming re-runs the indexing step. Add one Icelandic sentence to the existing
  `analysis.resumeAvailable` notice text path (a new i18n key, shown next to the existing notice; do not change the
  button label). Wording: "Þegar greiningu er haldið áfram er auðkenni og skipulag teikninga lesið aftur." Update only the
  tests that pin this notice, and only the minimal assertion.
* **Types**: `chain_member` numeric fields and boxes may now be `null` (the engine, after EV-14F, replaces a non-finite value with
  `null`). Make the matching `types.ts` fields nullable and make `formatMm` and the R-J7 detail rendering print "—" for `null`
  without throwing. Add a probe (plain test) with a `chain_member` containing `null` values.

### Make the probe script part of the gate
Add one npm script `"test:ev14c": "node --experimental-transform-types scripts/ev14c_review_probes.mjs"` to
`desktop/package.json` (the only `package.json` edit; do not change the version or any dependency).

## Documentation (completion gate)
`CHANGELOG.md` (one `## EV-14G` entry), `TESTING.md` (the new npm script and the five flipped probes), `ARCHITECTURE.md` only if
it describes the draft store or the removal flow (a one-sentence update), nothing else. Do not edit `AGENTS.md`.

## Gates and Done when
Run and report: `npm run typecheck`, `test:layout`, `test:analysis`, `test:analysis-copy`, `test:assistant-context`,
`test:previous-decision`, `test:review-draft`, `test:settings-remove`, `test:localization`, `test:review-status`,
`test:review-list`, `test:viewer-focus`, `test:bulk-review`, `test:evidence-context`, `test:ev14c` (all must exit 0). If the layout
test pins counts or markup that a fix legitimately changes, update only that assertion and say which and why. `git status` shows only the
files named above (desktop `src/`, `scripts/`, `package.json`, `CHANGELOG.md`, `TESTING.md`, the queue cell, the report).
No commit, push or tag. No native GUI claim: state plainly that the native GUI was not run. Set EV-14G to AWAITING_REVIEW.
Do not start any other entry.
