# EV-16A — UI capture and defect inventory (IS/EN, 1440x900 and 1024x700)

## 1. Phase and goal

Capture every reachable production view of the isolated source app in Icelandic and English at 1440x900 and 1024x700, and diagnose (without fixing) the three `test:layout:browser` failures, the clipped review pane titles and case 14, plus first-time-user observations.

## 2. Files changed (path + reason) and files deliberately left untouched

Changed in the repository:

- `docs/deepseek/reports/EV-16A.md` — this report (new).
- `docs/deepseek/QUEUE.md` — EV-16A Status `IN_PROGRESS` → `AWAITING_REVIEW`.

No product file, CSS file, i18n file, test, version constant, schema, `CHANGELOG.md`, `TESTING.md` or `AGENTS.md` was edited. The phase forbids code, CSS, i18n and test edits.

Note on provenance: the `IN_PROGRESS` queue edit was made by this session before the work started; the concurrent EV-15B-1a acceptance commit `85f45b8` swept that working-tree edit into itself. This session made no commit and no push.

Outside the repository (evidence only, disposable): `%TEMP%\kilo\ev16a\{tools,data,gui,shots,logs}\` (73 PNGs, JSON audits, logs). The installed `%LOCALAPPDATA%\Teikningayfirferd`, the installed 0.10.0 app, real projects/drawings, the USB and every held-out family were not opened or written.

## 3. Behaviour

None: measurement only. No user-visible behaviour changed and no fix was applied.

The app under test was the source Tauri/WebView2 app (`npm run tauri dev`, Vite `http://127.0.0.1:1420/`, WebView2 Chromium 157.0.0.0) with `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` under `%TEMP%\kilo\ev16a\gui\`. Isolation was proven from the app's Settings screen: app data `...\Temp\kilo\ev16a\gui\app`, engine data `...\Temp\kilo\ev16a\gui\engine`. CDP listed exactly one page target, `http://127.0.0.1:1420/`; no other browser was touched.

## 4. Verified (command + result for each check; counts)

- `npm run test:layout:browser` (from `desktop`, current `desktop/dist` built after the last `src` edit): **26 PASS, 3 FAIL, "RENDERED LAYOUT CHECK: FAILED (3)"**. The three failures are exactly `1600x900 verkefni: 1 vertically-unreachable controls`, `1366x768 verkefni: 1 …` and `1180x720 verkefni: 1 …`; 1920x1080 passes. Re-run twice, identical.
- `audit_probe.mjs` (same `PAGE_AUDIT` predicate, own probe): six sizes, 15 controls each; 0 failures at 1920x1080 and **exactly 1 at 1600x900, 1440x900, 1366x768, 1180x720 and 1024x700** — always `button.btn` "Heimila gervigreindargreiningu" (EN "Authorize AI analysis").
- Native reproduction at 1600x900: same control, `rect.bottom=922` vs viewport 900; its `<details>` is closed and 56 px high; `checkVisibility()=false`; `focus()` does not move focus; `elementFromPoint()` at the control's position returns a different `button.btn`. At 1920x1080 the same probe reports 0 failures.
- Minimal browser reproduction (Chromium 145 headless): a **plain** closed `<details>` with no app CSS behaves the same (child keeps a layout rect and `offsetParent`, is not painted/focusable; `::details-content` has `height: 0`), so the app's `.stack` class is not the cause.
- Pane-title geometry, populated Drawing Review, `Emulation.setDeviceMetricsOverride` at exact sizes: **1440x900** — title box 93 px; IS text 152 px (+22 px icon/gap = 174 px content → 81 px hidden); EN text 88 px (110 px content → 17 px hidden). **1024x700** — title box 17 px; IS 135 px hidden, EN 71 px hidden. `.pdf-toolbar .pane-title` is `display:flex; max-width:46%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap`; the text `<span>` has `min-width:auto` and `nowrap`.
- Case 14: sentinel note stored under `bim.reviewDraft.v1:prj-…:run-…:phase3_finding:1`; `Storage.prototype.removeItem` made to throw (injected failure); "Henda breytingum" cleared the field but the storage key remained; page reload (the same reload a language switch performs) → selecting the same finding restored the sentinel and showed `Óvistuð athugasemd var endurheimt.` (toast captured). With working storage the same discard leaves no key.
- Screenshots: **73 PNGs**, each captured at exactly 1440x900 or 1024x700 after setting the logical viewport, with an in-page audit (horizontal page overflow, clipped leaf text, elements outside the viewport, pane/title clipping, toast text). The audit found **no page-level horizontal overflow** on any view; the only horizontal scrollbar seen is inside the previous-decision banner's detail pane at 1024x700.
- Console/page/request errors: one recurring 404 for `/favicon.ico` (Vite dev; `desktop/index.html` has no favicon link) and 0 page exceptions; `/src/main.ts` returns 200. The bridge logged the known `could not assign bridge child … to the crash-cleanup job object: Access is denied` on every invocation (the app runs inside the Kilo job object); it did not fail a job.
- `git status`/`git diff`: no source change from this session.

### Part 1 — screenshot matrix

Files are under `%TEMP%\kilo\ev16a\shots\`; the name pattern is `<view>__<lang>__<WxH>.png`. "Clean" means no clipped/overflowing/overlapping text, no unreachable *visible* control, no scroll trap, no mixed-language *interface* string. The 1024x700 column is below the app's declared minimum window (see limitations).

| View / state | IS 1440x900 | IS 1024x700 | EN 1440x900 | EN 1024x700 |
|---|---|---|---|---|
| Projects — empty | `projects_empty__is__1440x900.png` clean | `…__is__1024x700.png` clean | `projects_empty__en__1440x900.png` clean | `…__en__1024x700.png` clean |
| Projects — populated (list + project page) | `projects__is__1440x900.png` **DEFECT**: drawing-folder path fragments over 3 lines (`\ \ ?` / path / `rc`); analysis-data path wraps mid-token | `projects__is__1024x700.png` clean (single column, path fits) | `projects__en__1440x900.png` **DEFECT**: same path fragmentation; "Drawing / folder" label wraps | `projects__en__1024x700.png` clean |
| Project page — analysis card, AI section closed | `project_analysis__is__1440x900.png` clean (section collapsed, no leaked content) | `…__is__1024x700.png` clean | `project_analysis__en__1440x900.png` clean | `…__en__1024x700.png` clean |
| New-project wizard — step 1, no folder | `wizard_step1__is__1440x900.png` clean | `…__is__1024x700.png` clean | `wizard_step1__en__1440x900.png` clean | `…__en__1024x700.png` clean |
| Wizard — step 1, folder chosen | `wizard_step1_folder__is__1440x900.png` clean; `\\?\` path prefix shown | `…__is__1024x700.png` clean | `wizard_step1_folder__en__1440x900.png` clean | `…__en__1024x700.png` clean |
| Wizard — step 2, local draft | `wizard_step2__is__1440x900.png` clean | `…__is__1024x700.png` clean | `wizard_step2__en__1440x900.png` layout clean; draft field labels and OCR warning are Icelandic (engine/draft text — observation, not counted as an interface defect) | `…__en__1024x700.png` same |
| Wizard — step 3, confirm | `wizard_step3__is__1440x900.png` clean (modal scrolls) | `…__is__1024x700.png` clean | `wizard_step3__en__1440x900.png` layout clean; field labels Icelandic (engine text) | `…__en__1024x700.png` same |
| Results — empty | `results_empty__is__1440x900.png` **DEFECT (minor)**: heading and body are the same sentence, repeated | `…__is__1024x700.png` same | `results_empty__en__1440x900.png` same ("Choose a project…" twice) | `…__en__1024x700.png` same |
| Results — findings | `results_findings__is__1440x900.png` clean | `…__is__1024x700.png` clean | `results_findings__en__1440x900.png` clean | `…__en__1024x700.png` clean |
| Drawing Review — empty | `review_empty__is__1440x900.png` **DEFECT**: both pane titles hard-clipped ("Vinstri — Upp", "Hægri — Tei"), no ellipsis | `review_empty__is__1024x700.png` **DEFECT**: both viewer panes collapse to ~65 px; toolbars stack vertically; viewer text overlaps/clips (below min window) | `review_empty__en__1440x900.png` **DEFECT**: "Source draw", "Related draw" clipped | `…__en__1024x700.png` **DEFECT**: same collapse |
| Drawing Review — finding selected | `review_finding__is__1440x900.png` **DEFECT**: finding counter "1 af 2" wraps into 3 lines and inflates the toolbar; pane titles clipped; "Aðeins samhengi — ekki staðfest sönnun…" badge clipped; `phase3_finding_evidence` wraps | `…__is__1024x700.png` **DEFECT**: workspace unusable; toolbar/nav clipped at 148 px; panes ~65 px (below min window) | `review_finding__en__1440x900.png` **DEFECT**: "1 of 2" wraps into 3 lines; titles clipped; "Context only — not confirmed evidenc…" clipped; evidence value wraps | `…__en__1024x700.png` **DEFECT**: same collapse |
| Previous-decision banner (needs confirmation) | `previous_decision__is__1440x900.png` **DEFECT**: banner is a 4-column horizontal squeeze; title/body/reason break one or two words per line; "Nota sem drög" at the edge | `previous_decision__is__1024x700.png` **DEFECT**: same plus horizontal scrollbar in the detail pane; "Nota sem" cut | `previous_decision__en__1440x900.png` **DEFECT**: same squeeze ("Use as draft" at the edge) | `…__en__1024x700.png` **DEFECT**: same |
| Settings drawer | `settings__is__1440x900.png` clean | `…__is__1024x700.png` clean (body scrolls) | `settings__en__1440x900.png` clean | `…__en__1024x700.png` clean (body scrolls) |
| Participation assessment (reachable in this build) | `pilot__is__1440x900.png` clean | `…__is__1024x700.png` clean | `pilot__en__1440x900.png` clean | `…__en__1024x700.png` clean |
| Remove-from-application dialog | `dialog_remove__is__1440x900.png` clean | `…__is__1024x700.png` clean | `dialog_remove__en__1440x900.png` clean | `…__en__1024x700.png` clean |
| Folder-confirmed toast | `toast_verify__is__1440x900.png` clean ("Verkefni staðfest.") | `…__is__1024x700.png` clean | `toast_verify__en__1440x900.png` clean ("Project confirmed.") | `…__en__1024x700.png` clean |
| Case 14 (supplementary) | `case14_discarded__is__1440x900.png` (discard cleared the field), `case14_after_reload__is__1440x900.png` and `case14_restored_note__is__1440x900.png` (**DEFECT**: discarded note restored after reload), `case14_toast__is__1440x900.png` (restore toast) | `case14_*__is__1024x700.png` same | not captured | not captured |

All four required combinations exist for every view in the phase list. Supplementary states (wizard step 1 with a folder, step 3, case 14) are complete for both languages except case 14, which is Icelandic only.

### Part 2 — root causes (read-only)

**2.1 The three `test:layout:browser` failures — one control, and it is a test false positive.**

- Exact assertion: `desktop/scripts/layout_browser_check.mjs` lines 121–131 collect `button, select, input, textarea, a, .list-item, tr` inside the active `.content` with `e.offsetParent !== null`, call `b.scrollIntoView({block:"center"})`, and fail when `!(r.top >= 0 && r.bottom <= window.innerHeight)`; line 791 prints `"${a.vFail} vertically-unreachable controls"`. Sizes are at line 738.
- Failing control: the `button.btn` "Heimila gervigreindargreiningu" / "Authorize AI analysis" inside the closed `<details class="stack ai-optional">` of the project page's `Heildaryfirferð teikninga` card (`desktop/src/views/verkefni.ts:933-936`, the second instance at `:2715` in wizard step 2).
- Sizes: 1600x900, 1366x768, 1180x720 (the three named) and, reproduced by the same predicate, 1440x900 and 1024x700; 1920x1080 passes. The failure count is always exactly 1.
- What a user sees: **nothing different**. In the native app at 1600x900 the details is closed (56 px, summary only); the control has a stale layout rect (bottom 922 > viewport 900) but `checkVisibility()` is false, `focus()` is a no-op, and `elementFromPoint()` at its position returns the button of the card underneath. The closed AI section is correctly hidden; no content leaks (screenshot `project_analysis__is__1440x900.png`).
- Root cause: the audit's visibility filter `offsetParent !== null` is not a visibility test for descendants of a closed `<details>` in current Chromium/WebView2. Closed details content lives in `::details-content` with `content-visibility: hidden` and `height: 0`; descendants keep layout rectangles (so `offsetParent` is non-null) but are not painted or focusable, and their static rect can sit below the scrollable content's `scrollHeight`, where `scrollIntoView` cannot bring them into the viewport. A plain closed `<details>` without the app's CSS reproduces it, so `.stack { display:flex }` on the `<details>` is **not** the cause and there is no product CSS defect here.
- Conclusion: **tool problem, not a product problem**. A test-only correction (for EV-16B) would be to filter with `el.checkVisibility({contentVisibilityAuto:true, visibilityProperty:true, opacityProperty:true})` or to exclude `details:not([open]) *` from the control list. Not applied.

**2.2 Icelandic review pane titles.**

- Source: the `.pane-title` element in `desktop/src/pdf/viewer.ts` (icon + text `<span>` + chevron) and the rule `.pdf-toolbar .pane-title` in `desktop/src/styles/pdf.css` (`display:flex; max-width:46%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap`).
- What a user sees: the labels end in the middle of a word with no ellipsis (IS "Vinstri — Upp…" / "Hægri — Tei…" at 1440; EN "Source draw…" / "Related draw…"). The full string is in the `title` attribute (tooltip), but the visible truncation has no affordance.
- Measurements (populated review, exact viewport):
  - 1440x900: available title box 93 px. IS `Vinstri — Upprunateikning` needs 152 px of text; icon+gap take 22 px, so 174 px of content in 93 px → **81 px hidden**. IS `Hægri — Tengd teikning` needs 139 px → 161 px content → 68 px hidden. EN `Source drawing` needs 88 px → 110 px content → **17 px hidden**; EN `Related drawing` needs 92 px → 114 px → 21 px hidden.
  - 1024x700: available title box 17 px (only the icon is visible); IS 135 px hidden, EN 71 px hidden.
- Mechanism: `text-overflow: ellipsis` does not apply to a flex container's text; the inner `<span>` has `white-space: nowrap` and the default `min-width: auto`, so it cannot shrink; the flex container clips the overflow instead of ellipsizing it.
- Candidate fixes (neither applied):
  - **A. Ellipsis on the inner span:** keep `.pane-title` as the flex row, remove its `max-width`, and give the existing text span `min-width:0; flex:1 1 auto; overflow:hidden; text-overflow:ellipsis; white-space:nowrap`. Trade-off: a real "…" affordance and no vertical cost, but the IS text is still truncated at ~71 px visible at 1440 (ellipsis, not full text); at 1024 it is still only an icon plus "…".
  - **B. Full-width title row:** remove `max-width:46%` and `white-space:nowrap` and let the title take a full row (or two lines) above the toolbar. Trade-off: the full IS title (152–174 px) fits in the 230–288 px viewer header at 1440/1600 with no truncation, but it costs 17–34 px vertical per viewer (drawing viewport shrinks) and still does not fit the 17 px slot at 1024.

**2.3 Case 14 — a failed-removal discard returns after a reload.**

- Source: `desktop/src/review_draft_store.ts` `remove()`/`clearDraft()` returns false when `storage.removeItem` throws; `desktop/src/state.ts` `clearReviewDraft` then adds the key to the in-memory `discardedDraftKeys` set, and `resetReviewDraft` suppresses only keys in that set. The set dies with the document.
- Reproduction in the isolated app: select finding 1 → type a note → wait for the debounced save (key present) → make `Storage.prototype.removeItem` throw → click "Henda breytingum" (field cleared, key still present) → reload the page → select the same finding: the note is back and the toast `Óvistuð athugasemd var endurheimt.` appears (screenshots `case14_discarded`, `case14_restored_note`, `case14_toast`).
- Exact user-visible consequence: the note/status the reviewer explicitly discarded is restored as an unsaved draft after any reload — application restart, F5, or the interface-language switch (which reloads the window) — and can then be saved by mistake. Nothing is lost; a decision is not applied automatically.
- Can it happen in ordinary use? Only when the storage removal actually fails (denied origin, quota/storage failure, an exception). With working storage the removal succeeds, no key remains, and the draft does not return. It is not reachable through normal storage behaviour alone.

## 5. Not verified / limitations / assumptions

- **1024x700 is below the app's declared minimum window** (`desktop/src-tauri/tauri.conf.json`: `minWidth: 1180`, `minHeight: 720`). The 1024x700 captures were produced with `Emulation.setDeviceMetricsOverride`, not by resizing a native window, so they show a state a user cannot reach by resizing. The review-workspace collapse and the banner's horizontal scrollbar at 1024 are therefore *out-of-range* observations, not reproducible production defects. 1440x900 is a supported size.
- The capture ran the **source dev app**, not the installed 0.10.0. In a dev process without `BIM_V2_DEV=1`, `v2Available` is false (the v1 path): the "Start full drawing review" button is disabled (tooltip: AI authorization required) and the analysis card uses the v1 AI wording. The installed release runs the V2 production path, so that disabled button and that wording are **not** production claims. The layout defects reported here are outside the `v2Mode` conditionals.
- The native window was not physically resized; the logical viewport was overridden at 1.0 device scale. Windows display scaling was not varied.
- The synthetic title blocks contain no project/revision fields, so the wizard draft reported "not found" and the project name/number were typed manually; the two expected synthetic findings (R-D1 missing target, R-E1 duplicate sheet number) were used. No OCR model directory was configured, so OCR was unavailable and no OCR claim is made.
- The environment exposed an inherited `DEEPSEEK_API_KEY`, and the AI card truthfully reported "API-lykill er stilltur". No folder AI authorization was granted, the authorize control was never clicked, and every run was the local/basic path. No provider call was made by this session; a packet-level network trace was not retained, so "no call" rests on the run mode and consent state.
- All EN case-14 states were not captured; case 14 is proven in Icelandic only.
- A Projects card once showed "0 Athugasemdir" immediately after a wizard-created run while the Results view already had 2 (body-text evidence only, before navigating). It did not reproduce on a second project creation (the card showed 2 at once). Recorded as an observation, not a confirmed defect.
- No independent review; this is self-acceptance only.

## 6. Engineering-claim audit

Every user-visible or report statement and its stored evidence:

- "The three layout failures are one and the same control" — `audit_probe.json` (six sizes, 1 failure each at the five failing sizes, 0 at 1920x1080), with the control's tag, text and ancestor chain.
- "That control is not visible, not focusable and not clickable" — native `native_audit_1600.json`: `detailsOpen:false`, details height 56, `checkVisibility:false`, `focused:false`, `hitIsSelf:false`; plus the Chromium 145 minimal repro.
- "Pane title needs 152 px but has 93 px at 1440" — `measure_review_is_1440.json` / `_en_1440.json` / `_1024.json` (scrollWidth/clientWidth of the title and its span, computed `max-width`, `display`, `text-overflow`, `white-space`).
- "The counter wraps to three lines" — `measure_review_*`: `.progress-text` 9–10 px wide, 52 px tall, `white-space:normal`; `.finding-nav` 476 px wide with 523 px content at 1440 and 148 px with 523 px at 1024.
- "The previous-decision banner is a four-column squeeze" — screenshot `previous_decision__is__1440x900.png` plus the DOM: `.callout` is `display:flex` (row) and the banner adds four block children without `.stack`; no `.previous-decision` CSS rule exists.
- "Case 14 requires failed storage" — injected `removeItem` exception, key still present, reload restore, toast text; with working storage the key is removed (the normal `Henda breytingum` run left 0 keys).
- "Path display fragments" — `projects__is__1440x900.png`, `projects__en__1440x900.png`; the values come from `shortenPath` in a narrow mono value column with the `\\?\` prefix.
- "Contrast 3.9:1" — computed from `theme.css` `--text-faint:#6b7c93` on `--bg-surface-2:#17202c` (11 px `.evidence-nav .loc-reason`), WCAG formula.
- "No page-level horizontal overflow; one pane-level scrollbar in the banner at 1024" — per-shot audit `pageHScroll`/`clipped`/`outside` fields in the `logs\*.json` files, plus the banner screenshot.
- Infrastructure-only statements (processes stopped, target count, ports) rest on the shell/CDP checks above; "none" for anything not listed.

## 7. Documentation updated (file + anchor phrase)

None for product documentation: no behaviour, command, architecture, version or requirement changed, so `README.md`, `ARCHITECTURE.md`, `BUILD.md`, `RELEASING.md`, `TESTING.md`, `CHANGELOG.md` and `AGENTS.md` are deliberately untouched (also avoiding collision with the concurrent EV-15B-1a acceptance). The only documentation produced is this report; the queue status cell is updated.

## 8. Version/schema changes and pinned tests updated

None. No engine, contract, coverage, report, assistant, rule-set, index-rule version, schema version or pinned test constant changed.

## 9. Observations and risks

### Part 3 — usability observations (ranked by how likely a first-time drafter is to hit it)

1. **Previous-decision banner is unreadable when it appears** (`Drawing review` → a finding carried from the previous run). At 1440 it is a four-column squeeze: each sentence is one or two words per line, and the action sits at the pane edge; at 1024 the detail pane gains a horizontal scrollbar and the action is cut. A first-time user who re-runs after adding a drawing will meet it. Screenshots `previous_decision__{is,en}__{1440x900,1024x700}.png`.
2. **The finding counter wraps into three lines** in the review toolbar ("1 af 2" at 9 px wide; EN "1 of 2" in 10 px), inflating the toolbar from ~40 px to 69 px at 1440 and clipping the whole nav at 1024. Every review of more than one finding shows it. Screenshot `review_finding__{is,en}__1440x900.png`.
3. **Review pane titles are cut mid-word with no visible ellipsis** in Icelandic at every size and in English at 1440 (and in the empty state). Screenshots `review_empty__*`, `review_finding__*`.
4. **The project page shows raw paths**: the `\\?\` prefix and a three-line fragment ("\ \ ?" / path / "rc") for the drawing folder at 1440, and a mid-token wrap for the analysis-data folder. The user cannot read or copy the path at a glance. Screenshots `projects__{is,en}__1440x900.png`.
5. **The evidence footnote is clipped** in the right viewer at 1440: "Aðeins samhengi — ekki staðfest sönnun…" / "Context only — not confirmed evidenc…". Screenshot `review_finding__*__1440x900.png`.
6. **Low-contrast small text**: `.evidence-nav .loc-reason` is 11 px `--text-faint` (#6b7c93) on `--bg-surface-2` (#17202c) = **3.9:1**, below WCAG AA 4.5:1 for small text (other `--text-faint` uses are 3.9–4.3:1). Visually legible on the screenshots but the weakest text in the review workspace.
7. **Empty Results repeats itself**: the heading and the body are the same sentence ("Veldu verkefni á síðunni Verkefni." / "Choose a project on the Projects page."), so the empty state has no explanation of what Results will show. Screenshots `results_empty__*` (all four).
8. **English mode still shows Icelandic engine/draft text**: the wizard's draft field labels ("Heiti verkefnis", "Verknúmer", "Fagsvið / AD", "Verkþáttur"…), the local-OCR warning, the finding titles/details, and the carry date ("15. November 2026"). These are engine-written per the EV-15B design and are expected to remain Icelandic until EV-15B-1+; recorded so the mixed language is not mistaken for a regression. Screenshots `wizard_step2__en__*`, `review_finding__en__*`, `previous_decision__en__*`.
9. **"Verkþáttur" is pre-filled with the drawing type** ("Grunnteikning") from the title block because the draft has no work-package field (`verkefni.ts:2935-2937`); the label reads like a real work package. Screenshot `wizard_step3__is__1440x900.png`.
10. **Long analysis feedback is present, not missing**: the 3–5-page basic runs showed "Lokið", per-stage progress, 3/3–5/5 pages and a completion toast within seconds; no dead end was observed there. (No observation to add.)
11. **Not reproduced**: the Projects card showing "0 Athugasemdir" right after a wizard run while Results already had 2 (once, body text only). If it recurs it would mislead a first-time user at the exact moment they expect the result; not claimed as a defect.
12. **Destructive actions were checked and are clearly confirmed**: "Fjarlægja úr forriti" and "Eyða verkefni og greiningargögnum" both open an in-DOM confirmation, the permanent delete is danger-styled and names what is deleted, and the folder-confirm toast is plain (`dialog_remove__*`, `toast_verify__*`). No unclear destructive action was found.

### Other observations and risks

- The layout test now yields a false failure on every supported size below 1080 px height because of the closed-details control; it will keep failing until the audit filter is corrected (EV-16B candidate), which may mask a real regression in the same counter.
- 1024x700 is below the declared minimum window; future UI work should state whether it is a target, because the review workspace cannot work there without a different layout.
- The installed 0.10.0 (V2 production path) cannot be rendered exactly from this dev build; only an installed (or installed-dev) build gives `v2Available=true` with `v2DevAvailable=false`. Stating this avoids treating the v1-path AI card as production.
- The report's banner screenshot contains the local reviewer account name recorded by the app; it remains in `%TEMP%` (not the repository). The synthetic identifiers (P0 000 / P0 009, "EV-16A Synthetic A") are disposable test data.
- A concurrent session committed the working tree (including this session's queue `IN_PROGRESS` edit) as `85f45b8`; this session committed and pushed nothing.
- Disposable state left for the reviewer: `%TEMP%\kilo\ev16a\gui` (3 projects: A with a fresh-review run and an accepted decision, C with 2 findings, B unregistered folder), the synthetic PDFs under `%TEMP%\kilo\ev16a\data`, and the 73 screenshots/logs. It is not production data and can be deleted after review.

## 10. Confirmation

No production data was opened or written (`%LOCALAPPDATA%\Teikningayfirferd` and the installed 0.10.0 were untouched); no held-out family, sealed family or private truth directory was opened; no real client drawing was viewed; no network/provider authorization was granted or used (no OCR, no local VLM, no AI run); no installer, build release, USB copy or tag was produced; nothing was committed or pushed; and no later queue entry was started. The only writes were the queue status cell, this report, and disposable files under `%TEMP%\kilo\ev16a\`.

VERDICT: PASS WITH DEFECTS — (1) previous-decision banner unreadable at 1440/1024; (2) review finding counter wraps and clips the toolbar; (3) review pane titles hard-clipped without ellipsis (IS all sizes, EN 1440); (4) project paths fragment/overflow in the detail card; (5) the three `test:layout:browser` failures are a test false positive on a correctly hidden closed-details control. Self-acceptance only, not independent review.
