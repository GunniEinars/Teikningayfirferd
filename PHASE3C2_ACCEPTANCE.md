# PHASE 3C-2 ACCEPTANCE — TRUTHFUL RE-ANALYSIS WORDING, LIST BADGE AND FILTER

Date: 2026-11-12
Status: implemented in source, uncommitted, unreleased, not independently reviewed
Scope: desktop TypeScript + tests + documentation only

## 1. SCOPE AND INVARIANTS

Changed production files:

- `desktop/src/i18n.ts` — three re-analysis strings and new list/badge labels.
- `desktop/src/findings.ts` — `ReviewListMode` `previous` and its predicate.
- `desktop/src/views/teikningayfirferd.ts` — list badge, list-mode option and
  empty state.

Changed tests/docs:

- `desktop/scripts/localization_contract_test.mjs`
- `desktop/scripts/review_list_test.mjs`
- `CHANGELOG.md`, `TESTING.md`, `ARCHITECTURE.md`, `AGENTS.md`,
  `PHASE1D_ACCEPTANCE.md` (successor note), this file.

No engine, Rust, bridge, schema, contract-shape, version, comparison, finding,
provider, OCR/VLM, scheduler, installer or installed-data change was made. No
decision is applied automatically. Bulk confirmation is not implemented.

## 2. PART 1 — TRUTHFUL RE-ANALYSIS WORDING

The three Phase 1D strings now say what Phase 3A/3C-1 actually does:

- `results.missing.reanalyzeConfirm`: re-analysis creates a new analysis when
  files changed; prior decisions for the same findings appear as **Fyrri
  ákvörðun** and must be confirmed; nothing is applied automatically; the prior
  analysis and its history are preserved.
- `results.missing.addedReanalyze`: the new drawing is in the collection; the
  same carried-decision confirmation wording replaces the old "not carried"
  claim.
- `results.missing.howTo`: the decision sentence now reads that prior decisions
  appear as **Fyrri ákvörðun** and must be confirmed; nothing is applied
  automatically. The unrelated originals/not-overwritten and no-automatic-search
  sentences are unchanged.

All three “Phase 3 (decision carry-over) will make this true; revert wording
then.” comments were removed.

`localization_contract_test.mjs` now extracts each key's value and asserts it
contains all three phrases: `Fyrri ákvörðun`, `þarf að staðfesta` and
`ekkert flyst sjálfkrafa yfir`. It still forbids the old
`ákvarðanir og saga varðveitast` claim and still requires the three keys and the
new list/badge keys.

Other strings found by grepping `desktop/src` for decisions/history/carry
wording:

- `review.previous.reason.rejected_or_resolved_never_auto` — “Hafnað eða leyst
  áður. Slíkar ákvarðanir flytjast aldrei sjálfkrafa yfir.” True: rejected and
  resolved previous decisions are never auto-carried; not edited.
- `review.previous.reason.current_stale` and `review.stale.help` — a prior
  decision is preserved but not confirmed by the newest analysis. True; not
  edited.
- `review.previous.candidate.*`, `review.previous.needs.*`,
  `review.previous.confirm`, `review.previous.prefill` — already truthful from
  3C-1; not edited.
- The remaining “ákvarðanir/varðveitt/saga” matches concern comparisons, pilot
  attribution or normal review history and make no re-analysis carry claim; not
  edited.

## 3. PART 2 — LIST BADGE

In `teikningayfirferd.ts`, each Review list row computes
`previousDecisionView(f, false)` and, when non-null, renders:

- `candidate` → `Fyrri ákvörðun` with the existing `sev-inquiry` badge class.
- `needs` → `Fyrri ákvörðun (óstaðfest)` with the existing `plain` badge class.

No CSS was added. The badge is informational only: it is a sibling of the
unchanged `reviewStatusBadge`, and it does not affect sorting, counts, list
membership or selection logic. Once a finding is human-reviewed or becomes
stale, `previousDecisionView` returns null and the badge disappears.

## 4. PART 3 — OPT-IN “FYRRI ÁKVÖRÐUN” LIST MODE

`findings.ts` adds `ReviewListMode` `"previous"` and:

```ts
hasPendingPreviousDecision(f) =
  !f.machine_stale && isUndecided(f) && f.previous_decision != null &&
  previousDecisionView(f, false) != null
```

`reviewListIncludes(f, "previous")` returns that predicate. The tiny predicate
is owned by `findings.ts`; `previous_decision.ts` has no import of
`findings.ts`, so there is no cycle (the import direction is
`findings.ts → previous_decision.ts`).

The Review select gains `<option value="previous">Fyrri ákvörðun</option>` and
the empty state `Engar athugasemdir með fyrri ákvörðun` /
`Engin athugasemd í þessari greiningu á fyrri ákvörðun sem bíður
staðfestingar.`

`defaultReviewListMode` and `modeToRevealFinding` are unchanged: the default
stays `unreviewed`/`active`, the new mode is opt-in, and an excluded finding
opened from Results still widens to `all`. `nextUndecidedFinding` is unchanged
and still treats a carried candidate as ordinary undecided work (the new mode
does not break it).

## 5. UNIT AND REGRESSION RESULTS

All required commands passed:

- `npm run typecheck`
- `npm run test:layout` — 147/147
- `npm run test:localization`
- `npm run test:previous-decision`
- `npm run test:review-list` — extended with every mode × status plus
  `previous_decision` null/candidate/needs, stale, already-reviewed, confirm
  removal, default mode, next-undecided and reveal widening.
- `npm run test:review-draft`
- `npm run test:review-status`
- `npm run test:bulk-review`
- `npm run test:state`
- `npm run test:viewer-focus`
- `npm run test:settings-remove`
- `npm run test:analysis`
- `npm run test:assistant-context`

## 6. NATIVE ENVIRONMENT

- Fixture: `snapshots/phase3c2/tools/build_fixture.py`, a copy of the Phase 3C-1
  builder (originals not edited). It uses the real production
  extract → index → detect and human-review writer, builds run B from a verified
  source change with the exact `previous_run` note, and writes only under
  `%TEMP%\kilo\phase3c2\gui`.
- Fixture shape: 4 run-B findings — R-A1 accepted candidate, R-A1 deferred
  candidate, R-E1 rejected needs, R-D1 evidence-changed needs.
- Launcher: `snapshots/phase3c2/tools/launch_exe.ps1`, isolated
  `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER`, debug shell,
  `BIM_DEBUG_WS_PORT=9352`.
- The actual Tauri/WebView2 source app was attached through its own single
  `http://127.0.0.1:1420/` CDP target. No browser tab or unrelated site was used.
- Driver: `snapshots/phase3c2/tools/native_acceptance_probe.mjs`.
- Evidence: `snapshots/phase3c2/native-acceptance.json`.

## 7. NATIVE JOURNEYS (5/5 PASS)

1. **List badges** — accepted and deferred candidate rows show
   `Fyrri ákvörðun`; rejected and evidence-changed needs rows show
   `Fyrri ákvörðun (óstaðfest)`, beside the unchanged `Óyfirfarið` status badge.
2. **Opt-in previous list** — the mode lists exactly the 4 fixture findings
   (`4 / 4`), with `Allar` `4 / 4` and `Óyfirfarið` `4 / 4` unchanged. Two
   one-click candidate confirmations and two explicit human decisions reduce the
   view to `3 / 4`, `2 / 4`, `1 / 4`, then `0 / 4`, where the exact empty state
   appears. `Allar` remains `4 / 4`, `Óyfirfarið` becomes `0 / 4`, and all four
   previous-decision badges are gone from `Allar`.
3. **Reveal widening** — from Results, opening an already-reviewed finding while
   the previous mode is active widens the Review list to `Allar` and selects the
   exact row (established 1B behaviour).
4. **Re-analysis confirmation text** — the fixture has a real Results
   missing-drawings card, so the real **Endurgreina eftir viðbót** action was
   used. The in-app modal showed the application-served new text containing
   `Fyrri ákvörðun`, `þarf að staðfesta` and `ekkert flyst sjálfkrafa yfir`;
   cancel closed it and no analysis was started. No fallback rendering was
   needed.
5. **Phase 1B-R dirty-draft guard** — typing an unsaved note and clicking another
   row kept the original active key, kept the dirty marker and showed the
   established refusal toast; discarding cleared the draft.

Diagnostics: 0 console errors, 0 page errors, 0 request failures, 0 native
dialogs, 0 console warnings.

## 8. PERSISTENCE

Read-back of the fixture's SQLite database after the native run: 8
`review_events` total, exactly 4 in run A (fixture setup) and exactly 4 in run B
(one human decision per finding; accepted, deferred, accepted, rejected). No
0 → 1 event was duplicated and no previous value was applied without a human
decision.

## 9. LIMITATIONS AND NOT VERIFIED

- This is an implementer's self-acceptance, not independent review or
  certification.
- No installed/frozen GUI, installer, release, upgrade, native Save As or
  production data was exercised. Only the isolated source debug app was used.
- The native fixture is synthetic and small (4 findings, 4 previous decisions);
  it does not measure large-list rendering cost.
- The list badge is informational; it intentionally does not offer bulk confirm,
  auto-apply or a new review store.
- No engine/Rust/bridge/schema/contract change was made, so none was re-tested
  natively beyond the existing UI calls.

## 10. FINAL VERDICT

**PASS**
