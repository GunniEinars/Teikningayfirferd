# EV-15A-N — native DEV UI acceptance of the language switch

## 1. Phase and goal

Run the EV-15A/EV-15A-F language-switch behaviour in a real isolated Tauri/WebView2
source app (the EV-3D recipe) and record each of the 17 cases before the 0.10.0
freeze, fixing only defects directly related to the language switch, the Settings
drawer, the review-draft flush or the EV-14G fixes.

## 2. Files changed and files deliberately left untouched

Changed:

- `desktop/src/language_switch.ts` — new `stopBubbledDrawerClose(event)` helper
  (one line of behaviour: `event.stopPropagation()`), with the reason in a comment.
- `desktop/src/components/settings.ts` — the language choice button and the two
  in-place notice buttons call the helper before doing their work. No other
  Settings control changed, no Icelandic value changed.
- `desktop/scripts/language_switch_safety_test.mjs` — one new section: the helper
  stops the propagated event, the language choice is guarded before the dirty
  check, and exactly the three handlers use it.
- `docs/deepseek/QUEUE.md` — EV-15A-N status cell (this session).
- `CHANGELOG.md`, `TESTING.md` — one entry/row each (this session).
- `docs/deepseek/reports/EV-15A-N.md` — this report.

Deliberately untouched: `bim_review_engine/**`, `desktop/src-tauri/**`, every
schema and version constant, `desktop/src/i18n.ts` and `i18n_en.ts` (no string
added or changed), `snapshots/**`, historical acceptance files, the installed
application and `%LOCALAPPDATA%\Teikningayfirferd`, `D:\` USB material.

## 3. Behaviour

The settings drawer no longer disappears while the operator is deciding about an
unsaved change: clicking the other language with an edited engine/Python path or a
typed API key leaves the drawer open and shows the existing in-place notice.
"Cancel" keeps the drawer, both typed values and the current language; "Switch
anyway" switches and reloads. A clean drawer switches exactly as before. No other
user-visible behaviour changed.

## 4. Verified

Native environment (isolation proven before any settings/credential action): the
source app launched with `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and
`WEBVIEW2_USER_DATA_FOLDER` under `%TEMP%\kilo\ev15\gui`, `BIM_DEBUG_WS_PORT=9367`;
`http://127.0.0.1:9367/json` listed exactly one `http://127.0.0.1:1420/` target
before input. The app's own Settings screen showed
`Gagnamappa forrits = %TEMP%\kilo\ev15\gui\app` and the standard engine directory
under the same root; every project database and the credential file were created
there. Only synthetic PDFs generated with the test helper `drawing_pdf` were
imported (project labels A, B, C). No user browser, tab or site was touched; the
automation connected only to the verified app target and to the app's own native
folder/save dialogs (the dialog driver refuses a dialog not owned by the debug app
process and any path outside `%TEMP%\kilo\ev15`).

Results table (evidence files are under `%TEMP%\kilo\ev15\shots\`):

| # | Result | Evidence | Observation |
|---|---|---|---|
| 1 | PASS | `A1_fresh_launch_is.png` | Fresh isolated root: `document.documentElement.lang == "is"`, Icelandic navigation, no stored class defaults. |
| 2 | PASS | `A2_settings_icelandic.png` | Settings → Tungumál shows "Íslenska" and "English" and the honest notice ("Þetta er val skráningar og kemur ekki í stað þess að skoða teikningarnar."), and the two resolved isolated paths. |
| 3 | PASS | `A6_after_switch_english.png` | English after automatic reload; `lang == "en"`; `locale: "en"` persisted in the isolated settings file. The selected project survived; the view fell back to Projects (stated as observed, not required). |
| 4 | PASS | `A7_restart_still_english.png` | Full stop of app and dev server, relaunch on the same isolated root: still English and the same project selected. |
| 5 | PASS | `A8_back_to_icelandic.png` | Icelandic restored; compared with `A1` the navigation, labels, tooltips and spacing are identical (the project list differs only because data now exists). |
| 6 | FAIL | `O6_projects_english_untranslated.png`, `R6b_v2dev_untranslated_english.png`, `P6_layout_review_english.png`, `B7_review_english.png`, `S6_previous_decision_banner_icelandic.png` | English walk of Projects, wizard (all 3 steps, `L6_wizard_english_step1.png`, `L6b_wizard_step3_english.png`), Results, Drawing review, Settings, decisions, previous-decision banner (English `F12b_previous_banner_detail.png`, Icelandic `S6_previous_decision_banner_icelandic.png`), dialogs (`M6_delete_dialog_english.png`) and toasts. No overflow/overlap found in buttons, table headers or badges. Untranslated non-engine UI: "Verkefnalisti (3)" (Projects list header) and the whole dev-only V2 DEV page ("V2 (DEV) — innbyggð greining", "DEV-only: krefst BIM_V2_DEV=1…", "Keyra V2 (staðbundið)", "Keyra V2 (prófunarþjónn)", "Staða", "Veldu verkefni."). Layout defect: both Review pane titles are ellipsized in English ("Left — Source drawing" 151 px of text in 121 px, "Right — Related drawing" 164 px in 121 px, no title attribute). Number/date samples: IS "10,8 kB", "15. nóv. 2026 kl. 10:48"; EN "10.8 kB", "15. Nov. 2026 at 10:48". Engine-written text (finding titles/details, coverage sentences, assistant answer) stayed Icelandic as intended. |
| 7 | PASS | `C7_draft_preserved_icelandic.png`, `C8_draft_failure_abort.png` | A typed reviewer note survived the switch (restored draft, no data loss); with `Storage.prototype.setItem` throwing, the switch aborted with "Ekki tókst að vista drögin. Tungumálinu var ekki breytt.", no reload (`window` marker intact), language still Icelandic and the text still on screen. |
| 8 | FAIL → PASS after correction | `C8b_settings_unsaved_notice.png` (before), `C8c_notice_visible_after_fix.png`, `C9_switched_to_english.png` | Before the fix the language click closed the whole drawer, so the in-place notice never appeared and Cancel kept nothing. After the fix: notice visible with Cancel/Switch anyway; Cancel kept the edited engine directory and the typed key and kept the language; Switch anyway switched to English. The dummy key string was searched in every file under the isolated root and in page storage: 0 hits on disk and 0 in storage (DPAPI credential file only, see case 13). |
| 9 | PASS | settings.json read after the switch | The saved Python path persisted across the switch (`python_path` still present, locale changed only). |
| 10 | PASS | `db_before_switch.json` / `db_after_switch.json`, `J10c_midjob_completed_english.png` | A stored credential and both stored review decisions were byte-identical across a clean switch (all three isolated databases SHA-256 identical; `review_events` count and revision sum unchanged; no new run). A review decision was not mutated. A job started and the language switched ~400 ms later: after the reload the same run id was shown, completed once, no duplicate run was created, and the UI reattached. (The 4-page job completed within seconds; a TAURI callback warning showed the reload cut an in-flight Rust async operation. Honest limit: the instant of "running" at reload could not be frozen.) |
| 11 | PASS | `B6_results_english.png`, `F12b_previous_banner_detail.png`, `Q11_assistant_chip_english.png`, `report_EN_management.pdf`, `report_EN_detailed.pdf` | English interface; finding titles/details and coverage sentences Icelandic; assistant chip label English but the sent question Icelandic; the answer is the Icelandic engine text. Both PDF reports generated through the app's native Save As dialog while English was active (5-page management, 8-page detailed) and their text is Icelandic, with no host path inside. |
| 12 | PASS | `F12c_carried_confirmed.png`, database read | A fresh review created a carried previous decision on finding #3 of run 2. It arrived as "needs confirmation" (reason "It could not be shown that the related data is unchanged", because R-D1 has no context checker), so the engine offers the draft path, not the one-click confirm: "Use as draft" + "Save review" were used. The saved `review_events.note` and `findings.review_note` are the Icelandic phrase "Staðfest eftir endurgreiningu. Fyrri ákvörðun: Samþykkt 15. nóvember 2026 af STOFA\goe." plus the previous human note; `unreviewed → accepted`, revision 1, status semantics unchanged. |
| 13 | PASS | `H13_remove_key_guard.png`, `H13b_timeout_no_delete.png` | "Fjarlægja lykil" clicked twice within ~50 ms: no deletion, no toast; the confirm control existed but was disabled at 150 ms; it deleted only after the 600 ms guard ("API-lykill fjarlægður.", credential file gone). Re-saved key + Cancel kept the key; re-saved key + 8.6 s wait disarmed the confirm and kept the key. |
| 14 | PASS (in-session) | `I14_discard_normal.png`, `I14b_discard_failing_storage.png`, `I14c_after_reload.png` | Normal discard cleared the note and the stored draft; leaving and re-entering the finding kept it discarded. With `Storage.prototype.removeItem` throwing, discard cleared the screen and it stayed cleared on leaving/re-entering (in-memory suppression). A later deliberate reload restored the still-stored draft with "Óvistuð athugasemd var endurheimt." — the suppression is not durable across a reload when storage removal is denied (reported, not fixed here). |
| 15 | PASS | `N15_rapid_switch.png`, `db_before_switch.json` / `db_after_switch.json` | Ten A↔B switches at ~280 ms: the selector always showed the chosen project, no toast (in particular no recovery toast naming the wrong project), and all three project databases were SHA-256 identical before/after with unchanged finding/review/run counts. |
| 16 | NOT RUN | — | A status-less carry entry (`chain_gap`, `status: null`) exists only in the engine fixture; it is not constructible through the UI. The existing `test:previous-decision` and EV-14C probe still cover it. |
| 17 | NOT RUN | — | The resume notice is rendered only for a run that still has remaining work; every synthetic run (4, 270 and 270 pages) completed faster than a pause or an abrupt kill could leave it resumable, and Pause was ignored/completed for that reason. Both strings exist (IS "Þegar greiningu er haldið áfram er auðkenni og skipulag teikninga lesið aftur.", EN "When analysis is resumed, drawing identifiers and structure are read again.") and the `resume_notice_discloses_reindexing` probe passes, but the notice was not seen in the native app. |

Summary lines:

- `Native DEV UI: FAIL (case 6: untranslated "Verkefnalisti (N)" and dev-only V2 DEV page, English pane-title clipping; case 14 reload limitation; cases 16 and 17 NOT RUN)`
- `Language switch and restart: PASS (cases 1–5)`
- `Unsaved data preservation: PASS (cases 7–10 after the case-8 correction, 13–15; case 14 reload limitation recorded)`
- `Icelandic engineering output preservation: PASS (cases 11–12)`

Commands and results (all from `desktop`; `npm --prefix desktop run …` from the
repository root was used, which runs the same scripts):

- `npm run typecheck` — exit 0.
- `npm run test:layout` — 147/147 checks passed.
- `npm run test:localization` — "Localization contract OK: 9 states, 46 reasons, 10 dimension clauses."
- `npm run test:i18n-parity` — 1,687 keys in both tables, 348 presentation paths, glossary 7/88/6.
- `npm run test:language-switch` — PASS (new section included).
- `npm run test:ev14c` — 33 passed, 0 failed, 0 expected defects. One non-fatal `review contract load failed TypeError: Cannot read properties of null (reading 'run')` is logged by the probe harness itself and does not fail the suite (unchanged behaviour).
- `npm run test:settings-remove` — PASS.
- `npm run test:review-draft` — PASS.
- `npm run test:previous-decision` — OK.
- `npm run test:analysis`, `test:analysis-copy`, `test:assistant-context` — OK.
- `npm run build` — Vite production build succeeded (61 modules; 1,088.91 kB JS), so the `.ts`-extension imports and the imported JSON bundle.
- `cargo test` was not run: no Rust file changed.

Console/network in the running app: the only recurring entry is the dev server's
favicon 404 (known artefact). One `[TAURI] Couldn't find callback id …` warning
appeared exactly when a reload was deliberately performed during an analysis and is
the documented consequence of that test action; no page errors or failed requests
were otherwise recorded. `npm run build` copied no new artefact into the app.

## 5. Not verified / limitations / assumptions

- Case 6 is not a pass: two untranslated non-engine surfaces and the English
  pane-title clipping remain. They are outside the bounded-correction scope (they
  are not the language-switch drawer/notice and changing the dev-only V2 page or the
  pane CSS would enlarge the phase).
- Case 14: the failed-removal discard survives navigation but not a page reload.
  Fixing that would need a durable tombstone while the same storage is denying
  writes; not attempted.
- Cases 16 and 17 are NOT RUN for the reasons in the table. No acceptance is claimed
  for them.
- The mid-job switch (case 10) could not freeze a visually running job: the
  synthetic jobs completed quickly. The same-run identity, single completion and
  unchanged run count are proven; the exact reload instant is not.
- Native evidence was produced at a 1536×770 logical viewport (WebView2 default in
  this environment); other window sizes were not exercised.
- The dev build's primary review button is labelled with the mode name
  ("Innbyggt verkfræðigreiningarlag (heild)" / "Embedded engineering analysis layer
  (full)") rather than "Start full drawing review"; this is the existing DEV label,
  not a language defect.

## 6. Engineering-claim audit

No new engineering claim. The only persisted statement touched is the existing
Icelandic carry-confirmation note; case 12 shows it stored verbatim from
`review.previous.confirmNote` (status, date and reviewer in Icelandic) and nothing
was applied automatically. The reports shown are the existing engine PDFs; their
hash changed only because a human decision was recorded (B5A6B485… → AFC70A86…),
which is evidence that the decision reached the report, not a new claim.

## 7. Documentation updated

- `CHANGELOG.md` — new top entry "EV-15A-N - NATIVE DEV UI ACCEPTANCE OF THE
  LANGUAGE SWITCH (2026-11-15, UNRELEASED)".
- `TESTING.md` — new row "EV-15A-N native DEV acceptance of the language switch"
  before the EV-15A-F row, with the command list, the isolation recipe, the case
  results and the known limits.
- `docs/deepseek/QUEUE.md` — EV-15A-N status cell set to AWAITING_REVIEW.
- `AGENTS.md` not edited (the phase says not to).

## 8. Version/schema changes and pinned tests updated

None. No `CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
`INDEX_RULE_VERSION`, `COVERAGE_VERSION`, `ASSISTANT_VERSION`, schema version, i18n
key or Icelandic value changed. No pinned assertion needed updating; the
`test:language-switch` addition is new coverage, not a change of an existing
assertion.

## 9. Observations and risks

- The Settings overlay closes the drawer on any bubbled click from its contents
  (theme, Save, Save key, headings). Only the AI-key removal flow and now the
  language controls stop that click. This is broader than the language switch and
  was reported rather than changed; the in-place notice needed the guard.
- "Verkefnalisti (N)" in the Projects list header is hard-coded Icelandic; the
  dev-only `views/v2dev.ts` page is fully Icelandic (EV-15A left `v2dev.ts`,
  `pilot.ts` and `demo.ts` alone as not reachable in the installed release).
- English pane titles clip without a tooltip (`.pane-title`, 121 px column); the
  Icelandic text fits, so this appeared only in the English walk.
- Engine/assistant output mixes English summary labels into the Icelandic answer
  ("Findings in force: 2", "Comparisons in force: 0", "Technical limitations (6)").
  That is EV-15B scope.
- The project path is rendered with the Windows `\\?\` prefix and the analysis
  status row shows "Last analysis: Unknown" on a completed run; both are
  pre-existing and unrelated.
- Pause is offered for the native full review but did not leave a paused run
  (either it arrived after completion or it is not cooperative for this level);
  this is why case 17 could not be reached.
- Two disposable projects grew to 270 sheets during the attempt to surface the
  resume notice; all data is under `%TEMP%\kilo\ev15` and is disposable. The app,
  Vite, the bridge and the CDP endpoint were stopped afterwards; ports 1420/9367
  are free and no `bim-teikningar`/`bim_bridge`/Vite process remains.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd` and the installed 0.9.7 were
never opened or written), no held-out family, no real client drawings, no network,
no provider call, no OCR, no installer, no build release, no commit, push or tag,
and no other queue entry was started. Only disposable synthetic data under
`%TEMP%\kilo\ev15` was used.

VERDICT: FAIL (case 6 untranslated non-engine UI strings and English pane-title
clipping; case 14 reload limitation; cases 16–17 NOT RUN) — self-acceptance only,
not independent review.
