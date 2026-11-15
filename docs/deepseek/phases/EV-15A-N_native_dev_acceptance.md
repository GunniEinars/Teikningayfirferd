# EV-15A-N — Native DEV UI acceptance (language switch and the EV-14G desktop fixes) with bounded corrections

**Why (reviewer + advisor, 2026-11-15).** Every desktop entry since EV-14C reports "native GUI not run". Releases are immutable, so
clipping, reload or flow defects found after the build cost a new version and a second gate run. This entry runs the real
Tauri/WebView2 application from source in an isolated environment BEFORE the freeze, against the current tree (EV-14G + EV-15A +
EV-15A-F), and corrects only directly related confirmed defects. Do not repeat any implementation. Do not start another phase.

## Isolation (non-negotiable; AGENTS.md "Browser and UI automation safety")
Follow the recipe recorded in `docs/deepseek/reports/EV-3D.md` section 4 ("Native app identity"): launch the source app (the
dev server at `http://127.0.0.1:1420/`) with `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` pointing to a
NEW directory under `%TEMP%\kilo\ev15\gui\`, `BIM_V2_DEV=1` only if EV-3D needed it for the same journey, system Python, no OCR
model directory. Attach only to the explicitly identified application WebView2 target and verify its URL before the first
action; if exactly one application target cannot be identified, STOP. Never use or attach to a browser tab of the user. Before any
step that touches settings or credentials, PROVE the isolation: print the resolved data/credentials directory of the running app and
confirm it is under `%TEMP%\kilo\ev15\gui\`. If you cannot prove it, record those cases as NOT RUN.
Forbidden: `%LOCALAPPDATA%\Teikningayfirferd`, the installed application, stored real credentials, the USB installer, the real
project databases, any sealed/held-out family, network, provider, a release installer, commit, push, tag.
Data: disposable synthetic drawings only (reuse the generators the EV-3D evidence used if they still exist under
`%TEMP%\kilo\ev3d` or `%TEMP%\kilo\ev3a`; otherwise create PDFs with the test helper `drawing_pdf`).
Save screenshots and logs under `%TEMP%\kilo\ev15\shots\` with descriptive names (the reviewer will open them); never into the repo.

## Cases (record PASS / FAIL / NOT RUN each, with the evidence file name)

**A. Language switch and restart.**
1. First launch (fresh isolated root) is Icelandic. `document.documentElement.lang == "is"`.
2. Settings -> Tungumál shows "Íslenska" and "English" and the honest notice.
3. Choose English: the app reloads in English; `lang == "en"`; the selected project/view is consistent after the reload (state the
   observed behaviour: which view and project are shown).
4. Stop the dev application completely and relaunch with the same isolated root: still English.
5. Switch back to Icelandic: the Icelandic interface is restored; compare against the fresh-launch screenshots.
6. Walk the reachable production views in BOTH languages: Projects, project wizard/page, Results (with findings), Drawing Review,
   Settings, review decisions and a previous-decision banner, dialogs, toasts, empty states. For English: no clipping, overflow or
   overlap on buttons, tabs, table headers, badges (record each defect with a screenshot). Record untranslated strings: any Icelandic
   text visible in English mode that is NOT engine-written text (engine findings, coverage sentences, assistant answers, PDFs are
   intentionally Icelandic). Number/date samples in both languages (decimal separator, date order).

**B. Unsaved data protection (EV-15A-F).**
7. Review draft with unsaved text, then switch language: the draft is present after the reload. Then simulate a draft that
   cannot be stored (deny/fill `localStorage` in the page through the debugging target): the switch must abort with the error toast,
   the language stays unchanged and the text stays on screen.
8. Settings drawer with an unsaved edit (for example the engine directory field) and with a typed dummy API key: clicking the
   other language shows the in-place confirm; "Cancel" keeps everything; "Switch anyway" switches. Verify the typed key was never
   written anywhere (search the isolated root and the page storage for the dummy string afterwards; report counts only).
9. A stored configuration value (set a dummy python path, save, switch, check it persists).
10. The switch must not delete a stored credential (use a DUMMY key saved into the PROVEN-isolated credentials directory), mutate a
    review decision, or start/stop an analysis. Switch language WHILE a job is running (a small synthetic run): the job continues and
    the UI reattaches after the reload; no duplicate job starts.

**C. Engineering outputs stay Icelandic in English mode.**
11. With English selected: finding titles/details, coverage sentences and assistant answers remain Icelandic; both PDF reports
    (management and detailed, through the native Save As dialog or the app's own export path) generate and are Icelandic; the
    assistant example chips show English labels but the question sent is Icelandic.
12. Confirm a carried-over previous decision in English mode (create the situation with a fresh-review project using the same
    disposable data, or with the persisted fixture from `tests/test_review_carry.py` if building it through the UI is impractical:
    say which): the saved review note in the SQLite database is the Icelandic confirmation text, status semantics unchanged.

**D. The EV-14G desktop fixes in the real app.**
13. F4: with a dummy key stored in the isolated root, click "Fjarlægja lykil" twice quickly: the key is NOT deleted; the separate
    confirm control deletes it after the 600 ms guard; cancel and the 8 s timeout do not delete.
14. F2: discard a review draft normally (it stays discarded after leaving and re-entering the finding); then, with storage removal
    failing (override `Storage.prototype.removeItem` to throw in the page), discard again: it stays discarded.
15. F3: with two disposable projects, switch A -> B rapidly several times: no recovery toast naming the wrong project, no
    unexpected bridge write (compare the isolated databases' SHA-256 before/after, except for what the app writes during normal open).
16. F1: a status-less carry entry offers no "Nota sem drög" (only if constructible; else NOT RUN with the reason).
17. Resume notice: it says that resuming re-reads the drawings (Icelandic and English).

**E. Bundle and console.** Confirm the frontend bundle builds with the new `.ts`-extension imports and JSON (the dev server serves it;
also run `npm run build` once and report the result). Capture console and network: report application errors and failed requests
(the dev server's favicon 404 is a known artefact).

## Bounded corrections
You may fix a defect that is confirmed in this run AND directly related to the language switch, the Settings drawer, the review-draft
flush or the EV-14G fixes, with the smallest change, plus a test for it. Anything else is only reported. Never weaken or delete an
existing assertion. Never change an Icelandic value. If a fix is needed that touches Rust, the engine or a version, STOP and
report instead.

## Report (ten headings of the manual) must contain
A results table: case number, PASS/FAIL/NOT RUN, evidence file, one-line observation; then the summary lines
`Native DEV UI: PASS|FAIL|NOT RUN`, `Language switch and restart: PASS|FAIL`, `Unsaved data preservation: PASS|FAIL`,
`Icelandic engineering output preservation: PASS|FAIL`; layout and untranslated-string findings (file, view, English text, screenshot);
corrections made; test results (rerun `typecheck`, `test:layout`, `test:localization`, `test:i18n-parity`, `test:language-switch`,
`test:ev14c`, `test:settings-remove`, `test:review-draft`, `test:previous-decision`, plus any test you touched, and `cargo test` only if
a Rust file changed, which it must not); remaining limitations. If a native session is impossible, write NOT RUN and do not claim
acceptance; a simulated pass is not a pass. Update `docs/deepseek/QUEUE.md` (the cell), `CHANGELOG.md` (one entry) and
`TESTING.md` (one row). Not `AGENTS.md`. No commit, push or tag. Set EV-15A-N to AWAITING_REVIEW (or BLOCKED). Do not start any
other entry.
