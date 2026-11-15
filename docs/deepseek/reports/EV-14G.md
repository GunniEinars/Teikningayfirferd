# EV-14G — Release fix phase 2/2: desktop TypeScript fixes for the confirmed EV-14C findings

## 1. Phase and goal

Fix the four S2 desktop defects and the three observations confirmed by EV-14C (status-less
previous-decision prefill, discarded draft restored when storage removal fails, project-switch
recovery race, key removal without a distinct confirming control; localized contract error,
resume re-indexing disclosure, nullable R-J7 values), without touching the Python engine, Rust,
bridge, schema, versions or any installed data.

## 2. Files changed (and files deliberately left untouched)

Production (`desktop/src/`):

* `types.ts` — `PreviousDecision.status` is `string | null` (the engine emits `null` for a
  `chain_gap` carry entry); `ChainMemberEvidence.member.extension_line_boxes` may be `null`
  (the engine drops a non-finite box). No other interface changed.
* `previous_decision.ts` — `KNOWN_REVIEW_STATUSES` + `hasKnownReviewStatus` (a type predicate),
  `canPrefill` requires a known status, `isConfirmableStatus` accepts the nullable value.
  `canConfirm` rules are untouched.
* `format.ts` — `MM_UNKNOWN`, `formatMm`, `formatMmWithUnit`. **Why this file:** `formatMm` was
  private to `views/teikningayfirferd.ts`; a plain unit test cannot import that module (Node ESM
  cannot load its `presentation_is.json` import without an import attribute), so the single
  implementation was moved to the module that already owns number formatting. Behaviour is
  unchanged for real values (nearest millimetre, Icelandic grouping).
* `views/teikningayfirferd.ts` — imports the formatters; the R-J7 detail renders millimetres
  through `formatMmWithUnit` so an unknown value prints `—`, not `— mm`; a status-less or
  unknown-status carry entry renders no prefill control; the confirm handler narrows the
  nullable status before `chooseReviewStatus`.
* `review_draft_store.ts` — `remove` reports success; `clearDraft` returns `boolean`
  (`true` when no stored entry remains, including a non-prefixed key).
* `state.ts` — per-key `discardedDraftKeys` marker (F2); `clearStoredDraftFor` returns removal
  success; `resetReviewDraft` skips a discarded key; `selectProject` returns after its awaited
  reads when the project is no longer selected (F3); `reconcileAbandonedVisual` and
  `reconcileAbandonedRun` fetch their own status for the project and re-check the selection
  before each bridge write and before the toast; `isLocalizedBridgeError` and the O3 mapping in
  `loadContract`.
* `components/settings.ts` — separate `confirmRemoveBtn`; the arming button only arms and is
  hidden while armed; the confirm control is disabled for 600 ms after arming; 8-second timeout
  and re-render disarm unchanged.
* `i18n.ts` — two new Icelandic keys: `error.contractShape`, `analysis.resumeReindex`.
* `views/verkefni.ts` — the resume notice adds the re-indexing sentence next to the existing
  `analysis.resumeAvailable` line; the button label is unchanged.

Tests/scripts (`desktop/scripts/`, `desktop/package.json`):

* `ev14c_review_probes.mjs` — `EXPECTED_DEFECTS` is now empty; the F1 probe also asserts the
  preserved reason text, `canConfirm === false`, the known-status predicate and that no prefill
  control is rendered; the null-contract probe asserts the fixed Icelandic sentence; new probes
  for a localized bridge error, null `chain_member` values, and the resume disclosure. No probe
  was deleted.
* `previous_decision_test.mjs` — null/empty status has no prefill, a known status (including
  rejected/resolved) still does, predicate cases.
* `review_draft_store_test.mjs` — a failed removal is reported and leaves the entry.
* `settings_remove_confirm_test.mjs` — `click-remove, click-remove` never deletes; a separate
  confirm element exists and the arming block never handles `click-confirm`.
* `package.json` — one new script, `test:ev14c` (no version, no dependency change).

Docs: `CHANGELOG.md` (one `## EV-14G` entry), `TESTING.md` (one EV-14G gate line),
`docs/deepseek/QUEUE.md` (status cell), this report. `ARCHITECTURE.md` was **not** changed: it
does not describe the draft store or the removal flow (checked by grep).

Deliberately untouched: `bim_review_engine/`, `desktop/src-tauri/`, `desktop/bridge/`, `dist/`,
`snapshots/`, historical acceptance files, every version constant, the schema, and all installed
data.

## 3. Behaviour

* **Previous decision.** A carry entry whose status is `null`, empty or not one of
  `unreviewed/open/accepted/rejected/resolved/deferred` keeps its banner, reason text,
  reviewer/date and note, but shows no "Nota sem drög" control. `rejected`/`resolved` still offer
  the prefill (draft only, never applied) and every confirm rule is unchanged.
* **Discard.** "Henda breytingum" clears the in-memory draft even when the storage removal
  throws; the discarded entry is never restored in the same session. The still-stored copy
  expires by the existing 14-day TTL (and is removed by the start-up sweep). Nothing is surfaced
  as an error; a new draft write or a successful decision save clears the marker.
* **Project switch.** Switching A→B while A's reads are in flight no longer lets A's
  continuation issue `visual-recover`/`run-recover` for A, refresh status, or show a recovery
  toast for the project now on screen. Each reconciliation now reads its own project's status
  and re-checks the selection immediately before the write and before the toast. Cost: two extra
  local (read-only) status calls per project open when no job is active.
* **Key removal.** The first click on "Fjarlægja lykil" only arms, hides that button and shows a
  distinct "Staðfesta fjarlægingu" control (disabled for 600 ms) plus the existing cancel
  control; a double-click on the arming position cannot delete.
* **Contract error.** A null/empty/malformed contract response shows
  `Gat ekki hlaðið greiningargögnum: Svar frá vélinni var ekki á réttu sniði.` instead of a raw
  English `TypeError`; the raw text goes to `console.error`. A shell-serialized (already
  Icelandic) failure still reaches the operator unchanged.
* **Resume notice.** The available-resume notice now adds "Þegar greiningu er haldið áfram er
  auðkenni og skipulag teikninga lesið aftur."
* **R-J7 values.** A `null`/non-finite persisted number prints `—` (no unit, no exception) in the
  review detail; real values are unchanged.

## 4. Verified

All commands in `desktop/` (Node v24.12.0, npm 11.6.2). Baseline before the change: the EV-14C
harness reported 25 passed / 5 expected defects / 0 failed.

```
npm run typecheck                      exit 0 (after each edit round)
npm run test:ev14c                     exit 0 -> 33 passed, 0 expected defects, 0 failed, 0 unexpected passes
npm run test:layout                    exit 0 -> 147/147 checks passed
npm run test:analysis                  exit 0 -> "5 states"
npm run test:analysis-copy             exit 0 -> "11 exact strings, 20 neutral analysis labels"
npm run test:assistant-context         exit 0
npm run test:previous-decision         exit 0 -> "Previous-decision banner contract OK."
npm run test:review-draft              exit 0 -> "review draft store contract: PASS"
npm run test:settings-remove           exit 0 -> "settings remove-confirm contract: PASS"
npm run test:localization              exit 0 -> "9 states, 46 reasons, 10 dimension clauses"
npm run test:review-status             exit 0 -> "13 scenarios"
npm run test:review-list               exit 0
npm run test:viewer-focus              exit 0 -> "8 groups passed"
npm run test:bulk-review               exit 0
npm run test:evidence-context          exit 0
=> 14/14 scripts exit 0, plus typecheck (15 commands)
```

The five flipped probes (all now ordinary passes): `previous_decision_does_not_offer_prefill_without_a_status`,
`previous_decision_status_type_accepts_the_engine_null`,
`discard_draft_is_not_undone_by_a_failed_storage_remove`,
`late_project_selection_does_not_recover_the_previous_project`,
`settings_confirmation_is_a_distinct_control`. The F3 probe stays non-vacuous (it still observes
B's own `recoverInterrupted`/`reconcileInterruptedRun` calls) and asserts no A call. The F2 probe
drives the real `state.ts` with a storage whose `removeItem` throws.

## 5. Not verified / limitations / assumptions

1. **No native GUI.** No Tauri/WebView2 session, no installed 0.9.7, no production data. The
   settings layout of the new confirm control, the real DOM event order of a double-click, focus
   behaviour and the real WebView2 `localStorage` failure mode are source/unit-level claims only.
2. **F2's failure mode is simulated** by a fake storage that throws on `removeItem`; the real
   denied-origin/quota behaviour was not exercised. The stored entry is assumed to be removable
   later or to expire by TTL; if the origin denies removal permanently, the entry stays on disk
   until eviction (it is never restored by the app in that session).
3. **Two extra read-only status calls per project open** are now made when no job is active
   (visual + run). This is the phase-sanctioned way to avoid another project's shared status; the
   cost is two local bridge reads, not measured separately.
4. At 1024-row status objects the UI still assumes the shared statuses belong to the selected
   project for *display* (only the recovery decision was hardened); a foreign status can still be
   painted briefly while the newer project's reads are in flight, as before.
5. `formatMm`'s `toFixed(1)` branch remains unreachable (EV-14C O7, unchanged behaviour).
6. The `analysis.resumeAvailable` notice is a separate line inside the same callout; the layout
   test's existing assertions on `analysis.resumeAvailable` were not weakened (not edited at all).
7. No real candidate population was rendered: the UI claims were checked with synthetic objects
   and source assertions.

## 6. Engineering-claim audit

* "Nota sem drög" is offered only when the engine supplied a known review status — rests on
  `previous_decision.status` and the closed `reviewStatus.*` vocabulary. No new claim about the
  previous decision's correctness; nothing is applied automatically.
* "Henda breytingum" discards in-memory state — rests on the existing `resetReviewDraft`
  contract; no claim that the storage entry is deleted when removal fails (the report and code
  say the opposite).
* Recovery still states "Fyrri greining fannst rofin … hægt að halda áfram" — unchanged wording,
  now emitted only when the project is still selected.
* "Svar frá vélinni var ekki á réttu sniði." is a format statement, not a claim about the
  analysis; the raw message is kept only in the console.
* "Þegar greiningu er haldið áfram er auðkenni og skipulag teikninga lesið aftur." rests on
  `jobs.rs` sending `extract` and `index` without `--resume` (EV-14C item 8c), quoted, not
  re-derived here.
* "—" for an R-J7 number means the persisted value was absent/non-finite (EV-14F), not that the
  dimension is unknown to the drafter; it never replaces a value-correctness claim.

## 7. Documentation updated

* `CHANGELOG.md` — new `## EV-14G - RELEASE FIX PHASE 2/2, DESKTOP TYPESCRIPT (2026-11-15,
  UNRELEASED)` entry immediately above `## EV-14F`.
* `TESTING.md` — one bullet, "**EV-14G desktop release fixes (EV-14C findings):**", above
  `## 1. Test layers`, recording `test:ev14c`, the five flipped probes and the unit additions.
* `docs/deepseek/QUEUE.md` — EV-14G status cell.
* No `AGENTS.md` or `ARCHITECTURE.md` change (no draft-store/removal description exists there).

## 8. Version/schema changes and pinned tests updated

None. No `CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`, `INDEX_RULE_VERSION`,
`COVERAGE_VERSION` or `ASSISTANT_VERSION` was touched; no schema change; no engine/Rust/bridge
file changed. No existing test assertion was weakened or deleted. Two existing probe assertions
were kept (the `chooseReviewStatus(pd.status)` source pin and the five declared defect names) and
the harness's expected-defect list was emptied as the phase requires.

## 9. Observations and risks

* **Moving `formatMm` to `format.ts`** is the one structural choice the phase did not name. It
  was required to satisfy "a probe (plain test) with a `chain_member` containing `null` values",
  because the review view cannot be imported by Node tests (its `presentation_is.json` import
  needs an import attribute the test runner does not use). The renderer still has one
  implementation and the behaviour for real values is byte-identical.
* `isLocalizedBridgeError` classifies by shape (a thrown string or `{message}` object is the
  shell's serialized failure; a JS `Error` is not). A shell failure that arrives as an `Error`
  instance would be mapped to the fixed sentence; Tauri v2 rejects with the serialized value, so
  this is not reachable today.
* The discarded-key marker is process-scoped and never pruned; it grows only with distinct
  discarded findings per session (a handful).
* The confirm guard is a fixed 600 ms; a very slow double-click (or a deliberate second click
  after 600 ms) reaches the now-visible, correctly labelled confirm control, which is the
  intended two-step gesture.
* Noticed outside scope and NOT changed: the EV-14C report's O2 (removed projects' drafts remain
  in WebView2 storage up to 14 days), O6 (possible duplicate "mm"), O7 (dead `toFixed` branch),
  and the display-only shared-status painting in item 4 above.

## 10. Confirmation

No production data was opened or modified: no `%LOCALAPPDATA%\Teikningayfirferd`, no installed
project, no `DEMO21`, no sealed or held-out family. No network or provider call, no credential,
no OCR, no installer, no build, no commit, no push, no tag. Only source files, synthetic objects
and the test harness were touched. The queue entry is `AWAITING_REVIEW`; no other entry was
started.

VERDICT: PASS (F1–F4 fixed, O3/O4/types fixed; 14/14 desktop scripts + typecheck green; native GUI not run) — self-acceptance only, not independent review.
