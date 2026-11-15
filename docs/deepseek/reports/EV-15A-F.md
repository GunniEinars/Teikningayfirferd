# EV-15A-F — Language switch safety fixes (desktop TypeScript only)

1. **Phase and goal.** Fix the four known EV-15A language-switch gaps in code: an unsaved-input guard for the Settings drawer, an abort when the review draft cannot be flushed, an English branch for the pinned resume toast, and assistant chips that display the interface language but send Icelandic.

2. **Files changed** (all under `desktop/` unless stated)
   - `src/language_switch.ts` (new): pure `settingsDirty(input)` (trimmed path comparison against the saved settings value; a key field counts only when non-whitespace) and `performLanguageSwitch(input)` with injected flush/save/apply/reload, returning `"switched" | "draft_not_saved" | "save_failed"`. Nothing here reads or writes storage.
   - `src/assistant_examples.ts` (new): the eight curated assistant intents as `{id, key}` plus `assistantChips(supportedIds, engineExamples)`, which returns `{id, label: t(key), question: tIs(key)}` for curated chips and the engine's own examples unchanged when none is supported.
   - `src/components/settings.ts`: the Python/engine inputs moved above the language control; the API-key field is registered only for the dirtiness probe (`apiKeyInput`, reset each render/close); a language click on a dirty drawer (changed path or typed key) shows an in-place `callout warning` with "Hætta við" / "Skipta samt" and does not switch; only "Skipta samt" calls the switch. The switch now runs through `performLanguageSwitch` (flush first, then save, apply, reload); a failed flush shows the new error toast and leaves inputs in place; a failed locale save keeps the EV-15A re-render and error toast. Removed the now-unused `normalizeLang` import. No `window.confirm`/`alert`/`prompt` is used.
   - `src/state.ts`: `writeCurrentDraft()` and `flushDraftSave()` return `boolean` (false only when a *meaningful* dirty draft could not be stored; "nothing pending", "clean" and no-storage are successes); `flushPendingReviewDraft()` returns `boolean` and attempts the write even when no debounce timer is left (a draft whose earlier write failed has no timer, and the reload would still lose it); the resume toast is `getLang() === "en" ? t("state.resumeRequested") : "Beiðni um að halda greiningu áfram send."` with the pinned literal kept verbatim.
   - `src/views/nidurstodur.ts`: the module-level `ASSISTANT_EXAMPLES` list is replaced by `assistantChips(...)`; the chip's visible text is the language label and the sent/inserted question is the Icelandic one (byte-identical to before).
   - `src/i18n.ts`, `src/i18n_en.ts`: five new keys in both tables — `settings.language.unsavedNotice`, `settings.language.cancel`, `settings.language.switchAnyway`, `settings.language.draftNotSaved`, `state.resumeRequested`. No existing value changed.
   - `scripts/language_switch_safety_test.mjs` (new) and `package.json` (one script line, `test:language-switch`).
   - `docs/deepseek/reports/EV-15A-F.md` (this report); queue cell.
   - Deliberately untouched: `AGENTS.md`, `src-tauri/**` (no Rust change), every existing test file and assertion, `bim_review_engine/**`, `demo.ts`, `views/pilot.ts`, `views/v2dev.ts`, the installed application and `%LOCALAPPDATA%`, `snapshots/`, `dist/`.

3. **Behaviour.** A language click no longer silently discards drawer input: if a path was edited or a key was typed, a notice appears in place with "Hætta við"/"Cancel" and "Skipta samt"/"Switch anyway"; Cancel hides it and the drawer, inputs and language are untouched; Switch anyway performs the original save-and-reload. A clean drawer switches exactly as in EV-15A, with no extra prompt. If a pending review draft cannot be stored, the switch is refused with an error toast and neither the running nor the persisted language changes. In English mode the resume toast is now English and assistant suggestion chips show English labels while still sending the Icelandic question. The typed API key is only read to decide dirtiness and is never stored, copied, logged or shown.

4. **Verified** (final tree, each command run in this session, all exit 0)
   - `npm run typecheck` → no errors.
   - `npm run test:language-switch` → PASS (written first: it failed with `ERR_MODULE_NOT_FOUND` for `src/language_switch.ts` before the implementation, then passed).
   - `npm run test:layout` → 147/147 checks passed, including the pinned resume-toast sentence.
   - `npm run test:i18n-parity` → parity OK, 1,687 keys in `is` and `en`, 348 presentation paths; glossary OK (7 advisory, 88 confirmation, 6 "not a design error", 0 awaiting-review).
   - `npm run test:localization` → OK (9 states, 46 reasons, 10 clauses).
   - `npm run test:ev14c` → 33 passed, 0 expected defects, 0 failed, 0 unexpected (its "review contract load failed" line is an intentional probe).
   - `npm run test:assistant` → 18 question families. `test:review-draft`, `test:settings-remove`, `test:previous-decision`, `test:analysis` (5 states), `test:analysis-copy` (11 exact strings), `test:assistant-context`, `test:viewer-focus` (8 groups), `test:bulk-review`, `test:evidence-context`, `test:review-status` (13 scenarios), `test:review-list` → all pass.
   - `git status` before the report showed only the files listed in item 2 (no engine, Rust, `dist/`, snapshot or existing test file).

5. **Not verified / limitations / assumptions**
   - **Native GUI was NOT run.** The in-place notice, its layout/clipping, the real WebView2 reload and the real `localStorage` failure path are simulated only by the pure test. Native DEV acceptance is EV-15A-N.
   - Order chosen for item 2: the draft flush runs **before** `saveSettings`, so a failed flush has saved nothing and no locale restore is needed; this is asserted by the test (`flush, save, apply, reload`).
   - `writeCurrentDraft` treats "no storage object" as nothing to flush (returns true), matching EV-15A: with no draft storage the text cannot be persisted by any means, so blocking the switch would not save it. A failed write on an available storage object returns false.
   - A failed *locale save* still re-renders the drawer and therefore drops in-drawer edits; that is the pre-existing EV-15A path, unchanged here (the phase's guard is for the language click, and the error is reported).
   - The guard covers the drawer's editable fields: Python path, engine directory and the API-key field. Theme/language are immediate-save buttons; the orphan-cleanup modal is not the drawer.
   - Whitespace-only path/key input counts as unset (the save action trims and refuses an empty key), so it is not treated as unsaved input.
   - A typed API key now exists in memory for the probe as a string; it is not copied elsewhere, and no code path other than the dirty comparison reads it.

6. **Engineering-claim audit.** No engineering, comparison, finding, coverage or report claim is introduced. The only new user-visible statements are UI copy and are true by construction: the notice says unsaved changes would be lost (they would, because the switch reloads), and the failure toast says the draft could not be saved so the language was not changed (that is the code path taken). The English resume toast ("Request to continue the analysis sent.") carries exactly the pinned Icelandic claim and does not say the engine continued.

7. **Documentation updated.** `CHANGELOG.md` (new `## EV-15A-F - LANGUAGE SWITCH SAFETY (2026-11-15, UNRELEASED)`, above the EV-15A entry); `TESTING.md` (new `EV-15A-F language switch safety` bullet above the EV-15A bullet, naming `test:language-switch` and what it proves); `ARCHITECTURE.md` (the `**Switching.**` bullet in `### 2l-1` extended with the dirty guard and the flush/save abort, and the `**What stays Icelandic.**` bullet clarified that only the sent question is `tIs`). `AGENTS.md` not edited.

8. **Version/schema changes and pinned tests updated.** None. No engine, rule, contract, report, coverage, assistant, index, settings or schema version changed; no Rust file changed. No existing test file or assertion was edited; the pinned resume-toast assertion still matches because the Icelandic literal is kept verbatim. The i18n key count rises from 1,682 to 1,687 (five additive keys); the parity test computes it, and the historical EV-15A figures were not rewritten.

9. **Observations and risks**
   - The switch still reloads the window and closes the drawer (EV-15A's accepted trade-off); the guard now makes the discard explicit instead of silent.
   - `ui.ts`/CSS: the new notice reuses `callout warning` and `btn` classes; no new stylesheet rule was added, so native appearance is unverified.
   - `flushPendingReviewDraft` is exported more robustly than before (always attempts a write); it is called only from the settings switch, so no other flow gains a storage write.
   - `src/views/v2dev.ts`, `pilot.ts` and `demo.ts` remain Icelandic by the EV-15A reachability decision; unchanged here.

10. **Confirmation.** No production data, installed application, `%LOCALAPPDATA%` root, held-out family, real drawing content, network/provider call, OCR run, installer, `build_release.ps1`, commit, push or tag was used or touched. No other queue entry was started; no status other than EV-15A-F's own was changed.

VERDICT: PASS (native GUI not run; guard and abort paths proven by the new Node test only)
self-acceptance only, not independent review
