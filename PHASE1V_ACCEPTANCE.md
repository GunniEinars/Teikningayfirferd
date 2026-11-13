# PHASE 1V — Native acceptance of Phase 1A + 1B + 1B-R

**Date:** 2026-11-12
**Status:** verification only; no production source changed
**Scope:** the real Tauri/WebView2 source development app, isolated synthetic
fixture root, Phase 1A/1B/1B-R review workflow plus the report-only settings
AI-key check.

## 1. PROVEN

- The Phase 1A/1B/1B-R source is present and is the code the app ran:
  `isUndecided`, `nextUndecidedFinding`, the `unreviewed` list mode, the Results
  **Hefja yfirferð** card, the deterministic unsaved-draft refusal and the
  **Henda breytingum** discard action.
- The app exposes its own debug opt-in: `BIM_DEBUG_WS_PORT=9344` was honoured
  (`WebView2 remote debugging enabled on port 9344 (explicit test run).`) and
  `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS` was **not** used. This is the attach
  method that failed in the 1B-R attempt.
- Before any input, `http://127.0.0.1:9344/json/list` listed **exactly one page
  target** whose URL was `http://127.0.0.1:1420/` and whose title was
  `Teikningayfirferð`. The probe refused to attach unless that was true. No
  Chrome/Edge or user tab was enumerated or driven.
- The fixture is a disposable production-pipeline run (extract → index → detect),
  not hand-seeded presentation rows. Project A has 5 current findings (3
  `unreviewed`, 1 `accepted`, 1 `rejected`) plus 1 synthetic
  `machine_stale`/`unreviewed` row; project B has 2 current findings, both
  decided. The stale row is a copied visual finding under an older native
  comparison run and is reported `machine_stale: true` by the real contract.

## 2. IMPLEMENTED

**No production implementation changed.** Phase 1V is verification only.

Test-only artifacts added under `snapshots/phase1v/tools/`:

- `build_fixture.py` — an adapted copy of the CORE-RESULTS-9 fixture builder that
  adds the required status set and the synthetic stale row. The original builder
  was not edited.
- `native_acceptance_probe.mjs` — a CDP driver adapted from the
  `native_evidence_probe.mjs` pattern. It verifies the single app target first,
  records only counts, booleans, stable keys and UI strings, and refuses any
  non-application URL.
- `verify_db.py` — read-only persisted-state verification (`review_events`,
  `review_revision`, statuses) against the disposable database.
- `finalize_evidence.py` — derives the report-only settings conclusion from the
  captured page error.
- `launch_gui.ps1` — isolated launcher using `BIM_DEBUG_WS_PORT`, isolated
  `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER` under
  `%TEMP%\kilo\phase1v\gui`.

## 3. VERIFIED

The final clean run passed **11/11 logical review-workflow journeys** (task
journeys 1–11; journey 3 was split into advance/wrap and the "none" case so both
could be observed honestly). Task journey 12 (diagnostics) is reported separately
below. Evidence: `snapshots/phase1v/native-acceptance.json`.

| # | Journey | Result / observed |
|---|---|---|
| 1 | Default list mode | **PASS** — mode `unreviewed`; visible keys exactly the 3 current undecided rows (`visual_finding:3`, `:4`, `:5`); stale (`:6`), accepted (`:1`) and rejected (`:2`) absent; count text `3 / 6`. |
| 2 | Results start card | **PASS** — card present and immediately above the **Yfirlit** summary (`card_index 4`, `summary_index 5`); count `3 athugasemdir án ákvörðunar`; **Opna fyrstu óyfirfarnu** opened `visual_finding:3` with mode `unreviewed`. |
| 3 | Next undecided | **PASS** — advance `3 → 4 → 5`, wrap `5 → 3`, no decided row selected; with one undecided row left, the click produced the exact toast `Engin önnur óyfirfarin athugasemd í þessari sýn.` and kept the row selected. |
| 4 | Reveal accepted from Results | **PASS** — while mode was `unreviewed`, opening the accepted row from Results widened the list to `all`, selected `visual_finding:1`, and the stale row was visible in **Allar**. |
| 5 | Unsaved-draft guard | **PASS** — a typed note showed `Óvistuð yfirferð` and `Henda breytingum`. All four attempts were refused with the exact toast `Óvistuð athugasemd — vistaðu eða hentu henni áður en þú skiptir um athugasemd.`: (a) open another finding from Results, (b) **Næsta óyfirfarna**, (c) change list mode, (d) click another list row. Selection, mode and the note text stayed unchanged each time. |
| 6 | Discard | **PASS** — note returned to empty, status to `Óyfirfarið`, dirty marker and discard button disappeared, selection stayed on `visual_finding:3`; the next row switch then worked without a refusal. |
| 7 | Save and save-next | **PASS** — a typed note plus `Samþykkt` was persisted; dirty cleared; revision 1 in the database; **Næsta athugasemd** saved the second decision and advanced. |
| 8 | Card count after saves | **PASS** — count fell from 3 to 1 after the two saves. On project B (all decided) the card was absent. |
| 9 | Project switch with dirty draft | **PASS** — a dirty note in A was reset cleanly by switching to B; B opened on `active` (1 row: the accepted row; `Virkar` excludes the rejected row), clean, and row switching worked. Returning to A re-selected `unreviewed` with the one remaining undecided row. |
| 10 | Rapid A → B → A | **PASS** — the final project was A, mode `unreviewed`, one visible row. |
| 11 | Keyboard focus | **PASS** — 30 characters typed in one go: all 30 stored, textarea still focused, caret at 30, dirty marker visible. |
| 12 | Diagnostics | **FAIL (one explained error)** — 0 console errors, 0 request failures, **1 page error**: `dialog.confirm not allowed. Command not found`. The error comes only from the report-only settings AI-key removal check; a snapshot taken immediately before that check recorded **0 page errors**. No 1A/1B/1B-R review workflow produced an error. |

**Persisted-state verification** (read-only, disposable DB): `visual_finding:3` and
`:4` each have exactly one new `review_events` row (`previous_status` →
`accepted`, `expected_revision 0`, `resulting_revision 1`, the typed synthetic
note, a reviewer identity), and both findings have `review_revision 1`. The stale
row `:6` remains `unreviewed`, revision 0, with **0** events. Current counts
after the run: 5 total, 3 accepted, 1 rejected, 1 undecided (`:5`). See
`native-acceptance.json → db_verification` (`pass: true`).

**Settings AI-key removal (report-only):** with a throwaway fake key in the
isolated root, the key saved (credential file present, Remove enabled), Remove
was clicked, the credential file was deleted, the removal toast appeared and the
Remove button became disabled. `window.confirm` is
`async function(i){return await n("plugin:dialog|confirm",{message:i.toString()})}`,
so its return value is truthy; the Tauri `dialog.confirm` command is not
permitted in this build and rejects with `dialog.confirm not allowed. Command not
found`. The rejection is not awaited and the deletion is committed. **Asked: no**
— no dialog is shown and the user cannot prevent the deletion.

## 4. NOT VERIFIED

- Installed/frozen 0.9.7 or any packaged candidate. Only the source development
  app was driven.
- Native Save As, installer, upgrade/uninstall and any production data.
- Provider, OCR/VLM, scheduler or analysis behaviour. This phase only read the
  pre-built disposable review contracts.
- Human review; no human decision or timing is claimed.
- The settings defect was not fixed (explicitly out of scope) and the settings
  AI-key flow was not exercised beyond save/remove.
- The Phase 1A/1B/1B-R unit/typecheck/layout gates recorded in their own reports
  were **not rerun** in this verification-only session; no production source
  changed here.

## 5. LIMITATIONS

- The "card disappears when current undecided = 0" condition was observed on
  project B (all findings decided), not by zeroing project A. Project A
  deliberately retains one undecided row so journeys 9–11 can verify the
  project-return default. The count-drop half (3 → 1) was observed on A.
- The synthetic stale row is an injected copied finding under an older native
  comparison run, not a naturally superseded detection pass. The real contract
  marks it stale (`superseded_by_newer_pass`).
- The fixture is synthetic; it does not claim engineering accuracy.
- Saving the AI key closes the Settings drawer in the observed build: the click
  bubbles to the drawer overlay's unguarded close handler. Reopening the drawer
  was required to reach Remove. This is reported as an observation, not
  independently root-caused.
- Journey 2 places the start card at DOM card index 4, immediately before the
  summary at 5; it is not the first card on the page because Results also renders
  header/status cards. It is above the summary and the findings, as intended.

## 6. SCOPE-SAFETY

- No production source, schema, contract, comparator, provider, OCR/VLM,
  scheduler, installer or installed data was changed.
- `%LOCALAPPDATA%\Teikningayfirferd`, MAIN, PILOT, the 0.9.7 USB, installed
  databases and the owner's source drawings were never touched.
- Only a disposable synthetic fixture under `%TEMP%\kilo\phase1v\gui` was used.
  The fake API key existed only in that root and was removed again.
- Automation used a dedicated WebView2 profile and the app's verified page
  target; no user browser tab, no unrelated website, and no Chrome/Edge target
  was attached to.
- The app, Vite and bridge processes were stopped after the run; ports 1420 and
  9344 were free afterwards. Unrelated pre-existing processes were left alone.
- Nothing was committed, pushed, tagged or released.

## 7. DEFECTS / OBSERVATIONS

1. **D1 (out of scope, pre-existing, report-only): settings.ts AI-key removal is
   not gated by confirmation.** The native `dialog.confirm` command is not
   permitted in this build; the call rejects with `dialog.confirm not allowed.
   Command not found`, the rejection is unawaited, and the key is deleted. This
   is the same asynchronous-`confirm` defect class left untouched by 1B-R. It is
   the only source of the one page error in journey 12. No fix was attempted
   because `settings.ts` is outside the files changed by 1A/1B/1B-R.
2. **O1 (observation): saving the AI key closes the Settings drawer.** The drawer
   overlay closes on a bubbled click; reopening was needed to test removal.
   Reported for a future UI slice, not fixed here.

No defect was found in the Phase 1A/1B/1B-R review workflow.

## 8. EVIDENCE AND REPRODUCTION

- `snapshots/phase1v/native-acceptance.json` — counts, booleans, stable keys,
  UI strings, diagnostics, settings check and `db_verification`.
- `snapshots/phase1v/tools/` — fixture builder, launcher, CDP probe and
  read-only DB verification. The CORE-RESULTS-9 originals were copied, not
  edited.
- Reproduction (isolated only):
  `python snapshots/phase1v/tools/build_fixture.py --force`;
  launch `snapshots/phase1v/tools/launch_gui.ps1`;
  confirm exactly one app page target on port 9344;
  `node snapshots/phase1v/tools/native_acceptance_probe.mjs ...`;
  `python snapshots/phase1v/tools/verify_db.py ...`.

## 9. DOCUMENTATION

`TESTING.md` and `CHANGELOG.md` each gain one line for this verification. The
Phase 1A, 1B and 1B-R reports are preserved as history; this report supersedes
only their "native UI NOT VERIFIED" limitation for the bounded source-app scope.

## 10. FINAL VERDICT

**PASS WITH DEFECTS**

- Phase 1A + 1B + 1B-R pass 11/11 native review-workflow journeys in the real
  isolated Tauri/WebView2 source app, with persisted review events and revisions
  verified in the disposable database.
- D1: the pre-existing settings.ts AI-key removal does not ask before deleting
  (the native confirm command is refused and the rejection is not awaited); it
  causes the single page error recorded by journey 12. Report-only, not fixed.
