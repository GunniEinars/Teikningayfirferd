# EV-15A — Language toggle (Icelandic / English) for the desktop interface

**Why (owner request 2026-11-15, reviewer + advisor).** The application is Icelandic-only today. The owner needs it to be both
Icelandic and English and wants the user to choose with a toggle in Settings (Stillingar). Release 0.10.0 ships the
**interface** in both languages. Findings text, coverage sentences, the assistant's answers, both PDF reports and bridge error
messages are written in Icelandic by the engine (and the finding text is stored at detection time); they stay Icelandic in
0.10.0 and are the later entry EV-15B (PARKED). The Settings screen must say so truthfully (see "Honest notice").

This entry runs after EV-14G is accepted (EV-14G adds Icelandic keys that need English too; both touch `settings.ts` and
`i18n.ts`). It is desktop-only, plus one small Rust validation.

**Hard constraints (the drafter pilot depends on them):**
* Icelandic is the default. A missing, empty or invalid stored language means Icelandic. A fresh install and an upgraded install
  both start in Icelandic.
* NO existing Icelandic value in `i18n.ts` or `presentation_is.json` changes. NO existing test assertion is edited to make a
  test pass. If an existing test fails because of this work, STOP and report BLOCKED with the failure.
* The product name `Teikningayfirferð`, the Tauri window title/config files and `toLocaleLowerCase("is")` at
  `nidurstodur.ts:1414` (a search-key normalisation) are not touched.
* Nothing is sent to a provider and no engine/bridge command changes.

## Read first (orientation, then act)

`desktop/src/i18n.ts` (1,426 keys, `t()` at the end of the file), `desktop/src/presentation.ts` and `presentation_is.json`
(the engine-vocabulary labels used by Results), `desktop/src/components/settings.ts` (line ~117: a disabled input showing
`settings.language.icelandic`), `desktop/src/main.ts` (boot and the theme control, which already persists through
`saveSettings({ theme })`), `desktop/src/format.ts`, `desktop/src-tauri/src/settings.rs` (a `locale` field already exists,
default `"is"`, persisted, user-editable), `desktop/src/types.ts` (`locale: string` at ~486),
`desktop/scripts/localization_contract_test.mjs` (what it reads).

## Items

### 1. Language module and persisted preference
* New `desktop/src/lang.ts`: `type Lang = "is" | "en"`, `getLang()`, `setLang(lang)`, `normalizeLang(value: unknown): Lang`
  (anything but exactly `"en"` is `"is"`), a subscribe/notify hook if one is needed by the re-render. Persistence reuses the
  existing settings path: the stored `locale` field (`"is"` / `"en"`), saved with the existing `saveSettings`. No second storage
  location, no new Rust field, no localStorage.
* `settings.rs`: `save_user` currently accepts any non-empty `locale`. Add `valid_locale` (accept exactly `"is"` and `"en"` after
  trim; otherwise keep the persisted value), mirroring `valid_theme`, and add Rust unit tests for: `en` accepted, `is` accepted,
  `xx` ignored (persisted value kept), empty ignored, a legacy document with `"locale":"is"` still loads. Do not change
  `SETTINGS_VERSION` and do not change any other behaviour.
* Boot (`main.ts`): read the persisted locale before the first render so the first paint is already in the chosen language;
  set `document.documentElement.lang` to `is` or `en`.

### 2. English dictionary (new file, `desktop/src/i18n_en.ts`)
* Export `const en: Record<string, string>` with an entry for EVERY key of the `is` table, including the keys EV-14G added.
  Keep it in a separate file (do not inline in `i18n.ts`) so source-scanning tests of `i18n.ts` stay valid.
* `t(key, params)` looks up the active language, falls back to the Icelandic value, then to the key (today's behaviour).
  Placeholders `{name}` must be identical in both languages for each key.
* The vocabulary lookup in `i18n.ts` (the function that maps engine values to labels) and `presentation.ts` /
  `presentation_is.json` must also follow the active language: add `presentation_en.json` with the same structure and make the
  loader choose by language. Unmapped values still fall back to the localized "unknown" label, never a raw identifier.
* **Glossary (use exactly these for the truth-critical terms; do not improvise):**
  Icelandic -> English: `ábending` -> `advisory note`; `staðfest` -> `confirmed`; `ekki staðfest hönnunarvilla` ->
  `not a confirmed design error`; `yfirferð` -> `review`; `Teikningayfirferð` stays `Teikningayfirferð`;
  `Niðurstöður` -> `Results`; `Verkefni` -> `Projects`; `Stillingar` -> `Settings`; `greining` -> `analysis`;
  `bíður mannlegrar yfirferðar` -> `awaiting human review`; `fyrri ákvörðun` -> `previous decision`;
  `drög` -> `draft`; `blað` -> `sheet`; `teikning` -> `drawing`; `heimildamappa` -> `source folder`;
  `takmörkun` -> `limitation`. An English string must never be stronger than its Icelandic source (for example never
  "error" for `ábending`, never "confirmed" for an unreviewed or advisory item) and never weaker where the Icelandic says a
  result is not a clean review.
* Do not translate engine terms that are identifiers (rule ids such as `R-J7`, sheet numbers, file names, unit symbols).

### 3. Hardcoded Icelandic outside `i18n.ts`
A scan finds about 159 string-literal lines with Icelandic letters outside `i18n.ts` (largest: `views/pilot.ts` 75, `demo.ts` 22,
`format.ts` 14, `views/v2dev.ts` 13, `views/nidurstodur.ts` 12, `views/verkefni.ts` 12, `state.ts` 6, `presentation.ts` 3,
`views/teikningayfirferd.ts` 2). Re-run the scan yourself with a script (not a grep -P; the Windows locale breaks it).
* User-facing strings in `format.ts`, `nidurstodur.ts`, `verkefni.ts`, `state.ts`, `presentation.ts`, `teikningayfirferd.ts`
  move into `i18n.ts` keys whose Icelandic value is IDENTICAL to today's text (so Icelandic behaviour and every existing
  test are unchanged), with English in `i18n_en.ts`.
* `views/pilot.ts`, `views/v2dev.ts`, `demo.ts`: first decide whether each is reachable in the release build (read `main.ts`
  routing and the build flags). Reachable user-facing text is extracted like the rest; unreachable/developer-only text is left
  alone and listed in the report with the reason.

### 4. Text that must stay Icelandic (persisted or sent to the engine)
A `t()` value that is saved or sent must NOT follow the interface language, otherwise one database holds mixed languages and
reports/assistant context change meaning. Grep for every path where UI text reaches `saveReview` / review notes (for example
the previous-decision confirmation note, "Staðfest eftir endurgreiningu. Fyrri ákvörðun: ..." built in `previous_decision.ts`),
bridge arguments, the assistant context (`assistant_context.ts`), project names or any file written by the shell. For each, add an
explicit Icelandic accessor `tIs(key, params)` and use it there; list every such site in the report with file and line. If a site
is ambiguous, keep Icelandic and say so.

### 5. Switching live
* Find every `t()` evaluated at module load or cached (module-scope constants built from `t()`, memoised labels, built DOM that
  is never rebuilt). Report the list (or "none found" with the grep used).
* If there are none: switching re-renders the shell and the current view without losing the draft (flush any pending review
  draft through the existing `flushDraftSave` first). If any exist, convert them to lazy evaluation; only if that is not
  practical, reload the window after flushing drafts, and say which.
* Locale-dependent formatting follows the language: `toLocaleString("is-IS")` in `components/settings.ts:235` and
  `views/pilot.ts:475` use `is-IS` for Icelandic and `en-GB` for English (day-first dates in both); number formatting in
  `format.ts` (decimal separator, thousands) follows the same rule. Icelandic output must stay byte-identical to today's.

### 6. The toggle (Settings)
* Replace the disabled input at `components/settings.ts` ~117 with a two-option control labelled with the languages' own names
  ("Íslenska" / "English", never translated), keyboard-accessible, showing the active one. Choosing one saves the locale,
  applies it immediately (item 5), and does not close or reset the Settings drawer or any other open work.
* Honest notice under the control, shown in the active language:
  Icelandic: "Enska gildir um viðmótið. Niðurstöður greiningar, skýrslur og aðstoðarmaðurinn eru áfram á íslensku."
  English: "English applies to the interface. Analysis findings, reports and the assistant remain in Icelandic."

### 7. Tests (all new; none edits an existing assertion)
* New `desktop/scripts/i18n_parity_test.mjs` and npm script `test:i18n-parity`: same key set in `is` and `en` (list any missing
  or extra key), identical `{placeholders}` per key, no empty value, `presentation_is.json` and `presentation_en.json` have the
  same key paths, `normalizeLang` cases (`"en"`, `"is"`, `"EN"`, `""`, `null`, `"de"`), `t()` falls back to Icelandic for a
  key missing in `en` (simulate by lookup helper), `tIs` is unaffected by the active language, and no `en` value contains
  Icelandic-only letters (`þ ð æ`) except the allowed list (the product name, a language's own name).
* Extend (new file, do not edit an old one) a check that the glossary terms are used: for the keys that carry the truth-critical
  Icelandic words (`ábending`, `staðfest`, `ekki staðfest hönnunarvilla`, `bíður mannlegrar yfirferðar`), the English value
  contains the glossary translation and does not contain `error` or `defect` where the Icelandic says `ábending`.
* Run ALL existing desktop scripts unchanged (list below) and `cargo test`; they must pass with no edit.

## Documentation (completion gate)
`CHANGELOG.md` (one `## EV-15A` entry), `README.md` (a short "Language" note: Icelandic default, English interface option,
engine text stays Icelandic until EV-15B), `TESTING.md` (the new script), `ARCHITECTURE.md` (a short subsection: where the
language is stored, `t`/`tIs`, what is intentionally not translated). Do not edit `AGENTS.md`.

## Gates and Done when
`npm run typecheck`, `test:layout`, `test:analysis`, `test:analysis-copy`, `test:assistant-context`, `test:previous-decision`,
`test:review-draft`, `test:settings-remove`, `test:localization`, `test:review-status`, `test:review-list`, `test:viewer-focus`,
`test:bulk-review`, `test:evidence-context`, `test:ev14c`, `test:i18n-parity` all exit 0 with NO edit to an existing test file;
`cargo test` in `desktop/src-tauri` with `C:\msys64\mingw64\bin` on PATH passes (existing count + your new tests). Report counts.
`git status` shows only: `desktop/src/**`, `desktop/scripts/i18n_parity_test.mjs` (and a glossary test file), `desktop/package.json`
(one script line), `desktop/src-tauri/src/settings.rs`, the four documents, the queue cell, the report. State plainly: the
native GUI was NOT run; the English pass (toggle, restart, toggle back, clipping on long strings) is part of the native
acceptance later. No commit, push or tag. Set EV-15A to AWAITING_REVIEW. Do not start any other entry.
