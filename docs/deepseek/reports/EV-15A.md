# EV-15A — Language toggle (Icelandic / English) for the desktop interface

1. **Phase and goal.** Give the desktop interface an Icelandic-default / English option chosen in Settings, with English covering the interface only while engine-written findings, reports and assistant text stay Icelandic.

2. **Files changed** (all under `desktop/` unless stated; no engine file changed)
   - `src/lang.ts` (new): `Lang`, `normalizeLang` (only exactly `"en"` is English), `getLang`, `setLang` (also sets `document.documentElement.lang`), `onLangChange`. No storage of its own.
   - `src/i18n_en.ts` (new): the English table, 1,682 keys — one for every Icelandic key.
   - `src/i18n.ts`: `is` exported; English/active-table lookup in `t()`, new `tIs()`; `vocab()` follows the active table with the localized "unknown" fallback; 38 new keys whose Icelandic values are the exact text previously hardcoded elsewhere (plus the two Settings language keys and two presentation fallbacks).
   - `src/presentation_en.json` (new): same structure as `presentation_is.json` (348 leaf paths).
   - `src/presentation.ts`: selects `presentation_en.json` / `presentation_is.json` per call; the three hardcoded Icelandic strings became i18n keys; the marker-detail wrapper uses a new `fallbacks.marker_detail_prefix` (`gerð` / `type`).
   - `src/presentation_is.json`: one additive key (`fallbacks.marker_detail_prefix: "gerð"`); no existing value changed.
   - `src/format.ts`: language-aware thousands/decimal separators, month names, `kl.`/`at`; new `formatDateIcelandic` for persisted text. Icelandic output unchanged.
   - `src/main.ts`: reads the persisted locale before the first render and applies it.
   - `src/components/settings.ts`: the disabled language input is replaced by a two-option control ("Íslenska" / "English", shown in their own language) with the honest notice; the AI verified-at date follows the language.
   - `src/state.ts`: five toasts now use `t()`; new `flushPendingReviewDraft()`.
   - `src/previous_decision.ts`: the saved confirmation note uses `tIs`, an Icelandic status label and `formatDateIcelandic`.
   - `src/views/nidurstodur.ts`: assistant example/follow-up questions (`tIs`, they are sent), unit/datum labels, scale-agreement labels, report `generated_by` (`tIs`).
   - `src/views/verkefni.ts`: run summary, OCR-reason fallback, reading/visual stage details, durations, throughput, relink toast.
   - `src/views/teikningayfirferd.ts`: the four maximize titles (including the previously unaccented "(vinstri)"/"(hægri)").
   - `src/views/pilot.ts`: only the `toLocaleString` locale (item 5); its text stays Icelandic (see below).
   - `src-tauri/src/settings.rs`: `valid_locale` (exactly `is`/`en`, otherwise the persisted value) and `locale_accepts_only_is_en`.
   - `scripts/i18n_parity_test.mjs`, `scripts/i18n_glossary_test.mjs` (new); `package.json` (one script line, `test:i18n-parity`).
   - Documentation: `CHANGELOG.md`, `README.md`, `TESTING.md`, `ARCHITECTURE.md`; queue cell; this report.
   - Deliberately untouched: `AGENTS.md`, `bim_review_engine/**`, all existing test files, `demo.ts`, `views/v2dev.ts`, the installed application and its data, `snapshots/`, `dist/`.
   - Deliberately left Icelandic (not reachable in the installed release): `views/pilot.ts` (qualification build; `qualification_capability` is `!is_installed`), `views/v2dev.ts` (`BIM_V2_DEV`, non-installed only), `demo.ts` (browser demo when not in Tauri). Engine-value comparisons in `verkefni.ts` (`"Lokið"`, `"Lokið með takmörkunum"`) are identifiers and were not translated.

3. **Behaviour.** Settings → Tungumál now offers "Íslenska" / "English"; the active one is marked and the notice says in the active language that English applies to the interface while findings, reports and the assistant remain Icelandic. Choosing a language saves the `locale` setting, flushes a pending review draft and reloads the window in the chosen language. English then covers the shell, Projects, Results, Review, the Settings drawer, the project wizard, report controls and the transient status toasts. Numbers and dates follow the language (English `1,234.5`, "9. October 2026", "at 14:30"); Icelandic rendering is identical to before. Saved review notes, the assistant's questions and the report's `generated_by` remain Icelandic. Findings, coverage sentences, both PDFs, assistant answers and bridge errors remain Icelandic (EV-15B).

4. **Verified** (each command run in this session; all exit 0)
   - `npm run typecheck` → no errors.
   - `npm run test:i18n-parity` → parity OK, 1,682 keys in `is` and `en`, 348 presentation paths; glossary OK, 7 advisory keys, 88 confirmation keys, 6 "not a design error" keys, 0 "awaiting human review" keys.
   - `npm run test:layout` → 147/147 checks passed.
   - `npm run test:localization` → OK (9 states, 46 reasons, 10 clauses).
   - `npm run test:ev14c` → 33 passed, 0 failed, 0 unexpected passes (its "review contract load failed" line is an intentional probe).
   - `npm run test:analysis` (5 states), `test:analysis-copy` (11 exact strings), `test:assistant-context`, `test:previous-decision`, `test:review-draft`, `test:settings-remove`, `test:review-status` (13 scenarios), `test:review-list`, `test:viewer-focus` (8 groups), `test:bulk-review`, `test:evidence-context` → all pass.
   - `cargo test` (`C:\msys64\mingw64\bin` on PATH) → 192 passed, 0 failed, 1 ignored, plus 3 integration tests, including the new `settings::tests::locale_accepts_only_is_en` (192 = the previous 191 + 1).
   - Hardcoded-string scan (script, not `grep -P`): 159 diacritic string lines in 9 files before; 128 in 5 files after — `views/pilot.ts` 75, `demo.ts` 22, `format.ts` 14 (the Icelandic month data), `views/v2dev.ts` 13, `views/verkefni.ts` 4 (engine phase values). `nidurstodur.ts`, `state.ts`, `presentation.ts` and `teikningayfirferd.ts` are clean.
   - `git status` shows only the paths listed in item 2 (no `dist/`, no engine, no snapshot).

5. **Not verified / limitations / assumptions**
   - **The native GUI was NOT run.** The toggle, the reload, restart persistence, switching back and long-string clipping are left to the native acceptance.
   - **The switch reloads the window.** The shell DOM is built once and has no live re-render path; no module-scope `t()` values exist (scan: only the `t` definition itself), but the shell and any open modal/drawer DOM would keep the old language. Item 5's fallback was therefore used: the pending review draft is flushed first, then `window.location.reload()`. Consequence: the Settings drawer closes on a switch and unsaved in-drawer input (for example a typed Python path or AI key) is lost. This is a deliberate trade-off against item 6's "does not close or reset the drawer"; a full live re-render would require moving view mounting into a remountable shell, which is outside this phase.
   - **One string intentionally still inline.** `layout_contract_test.mjs:421` asserts the resume toast sentence inside `state.ts`. That existing assertion may not be edited, so the sentence `"Beiðni um að halda greiningu áfram send."` remains in `state.ts` and is Icelandic in English mode. Its sibling toast (`state.analysisStarted`) is translated. A later phase can move it once the assertion is released to read `i18n.ts`.
   - Demo/browser mode stores settings in memory, so the language reverts after the reload; the real app persists through Rust.
   - The hardcoded-string scan is diacritic-based; unaccented Icelandic strings can be missed. Three such groups were found and fixed manually (`eining:`, `viðmið:`, `verk`, `(vinstri)`/`(hægri)`); no claim is made that every ASCII-only Icelandic string was found.
   - `views/pilot.ts`, `views/v2dev.ts` and `demo.ts` remain Icelandic by the reachability decision above; `pilot.ts` still receives the language-aware date locale.
   - `SUPPORTED_LANGUAGE = "is"` is kept unchanged (unused today) for compatibility; `SUPPORTED_LANGUAGES = ["is","en"]` was added.
   - The English glossary term "awaiting human review" (`bíður mannlegrar yfirferðar`) has no key in the current table; the check exists but exercises zero keys.
   - `pilot.featureFeedback` uses "ábending" in the everyday sense "feedback"; the glossary test exempts it explicitly rather than changing the Icelandic value.
   - No estimate is made of visual overflow on long English strings (no browser/native layout run).

6. **Engineering-claim audit.** No new engineering, comparison, finding or coverage claim is introduced. Every English interface string rests on its Icelandic source string, with the sanctioned glossary for the truth-critical terms: `ábending` → "advisory note" (never "error"/"defect"), `staðfest` → "confirm", `ekki staðfest hönnunarvilla` → "not a confirmed design error", `Teikningayfirferð`/rule ids/identifiers untranslated. The Settings notice ("English applies to the interface; findings, reports and the assistant remain in Icelandic") is true in this build because no engine text path was changed. `presentation_en.json` restates the same comparison meanings as the Icelandic contract; no comparison state or outcome value was altered.

7. **Documentation updated.** `CHANGELOG.md` (new `## EV-15A` entry above EV-14G); `README.md` (new `## Language` section before `## Current functionality`); `TESTING.md` (new EV-15A bullet above the EV-14G bullet); `ARCHITECTURE.md` (new `### 2l-1. Desktop interface language (EV-15A, 2026-11-15)` before `## 3. Persistence`). `AGENTS.md` was not edited.

8. **Version/schema changes and pinned tests.** No engine, rule, contract, report, coverage, assistant, index or schema version changed; `SETTINGS_VERSION` stays 1; schema v18 unchanged. No pinned version assertion needed updating. No existing test file was edited. The only existing-test interaction is the inline resume sentence described in item 5, resolved without touching the test.

9. **Observations and risks.**
   - The reload-based switch is the main UX compromise; a future phase could make the shell rebuildable and switch without reload.
   - `presentation.ts` now resolves the vocabulary map per call; this is cheap (a two-way branch) but every label call allocates nothing new.
   - Two i18n keys were added to both files purely for parity/structure (`presentation.unknownState`, `presentation.projectBasis`), replacing previously hardcoded Icelandic formatting in `presentation.ts`.
   - English uses en-GB day-first dates, so `formatDate` keeps the same shape in both languages; `formatMm` still renders a non-integer millimetre value with "." in Icelandic (pre-existing behaviour, preserved).
   - The `i18n_en.ts` file is large (about 120 KB) and duplicated structurally with `i18n.ts`; the parity test is what keeps them aligned.
   - The `pilot` qualification surface and the DEV V2 panel are not English; if either becomes a release surface it needs the same treatment.

10. **Confirmation.** No production data, installed application, `%LOCALAPPDATA%` root, held-out family, real drawing content, network/provider call, OCR run, installer, `build_release.ps1`, commit, push or tag was used or touched. No other queue entry was started; no status other than EV-15A's own was changed.

VERDICT: PASS WITH DEFECTS (the language switch reloads the window and closes the Settings drawer; one resume-toast sentence stays Icelandic because an existing source-text assertion pins it; native GUI not run)
self-acceptance only, not independent review
