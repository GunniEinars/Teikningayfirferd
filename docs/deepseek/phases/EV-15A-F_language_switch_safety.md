# EV-15A-F — Language switch safety fixes (code only, node-testable)

**Why (reviewer + advisor, 2026-11-15).** EV-15A is accepted with four known gaps. This entry fixes them in code. It changes
desktop TypeScript only (no Rust, engine, schema or version change). The native GUI acceptance is the next entry (EV-15A-N);
do not attempt it here.

**Hard constraints.** No existing Icelandic value in `i18n.ts` or `presentation_is.json` changes. No existing test assertion is
edited to obtain a pass (if one fails, STOP and report BLOCKED). An unsaved API key or any other unsaved value must NEVER be
written to storage, a file, a URL, the console or a toast to survive a reload.

Read first: `docs/deepseek/reports/EV-15A.md`, `desktop/src/components/settings.ts` (the language buttons and the drawer's inputs),
`desktop/src/state.ts` (`flushPendingReviewDraft`, `flushDraftSave`, the resume toast around the string
"Beiðni um að halda greiningu áfram send"), `desktop/src/views/nidurstodur.ts` lines ~280-295 (assistant example questions),
`desktop/scripts/layout_contract_test.mjs` around line 421 (the pinned resume-toast assertion).

## Items

### 1. Unsaved Settings input must not be silently lost on a language switch
The switch reloads the window, which drops every unsaved value in the open Settings drawer (python path, engine directory, a
typed API key, anything else editable there). Implement an in-place guard, not a carry-through:
* Determine whether the drawer has unsaved input: any editable field whose current value differs from the saved settings value,
  or a non-empty API-key field. Reuse existing dirty tracking if the drawer has any; otherwise compare against `state.settings`.
* If dirty: the language click does NOT switch. Show, in place in the drawer, a short Icelandic/English notice (new i18n keys in
  both `i18n.ts` and `i18n_en.ts`, with parity) that unsaved changes would be lost, with two buttons: "Hætta við" / "Cancel" and
  "Skipta samt" / "Switch anyway". Only "Switch anyway" proceeds to the existing save-and-reload path. The notice disappears on
  cancel or when the drawer re-renders.
* If clean: today's behaviour (no extra prompt).
* The API-key input value is only READ to decide dirtiness (non-empty); it is never copied or stored anywhere.

### 2. A failed review-draft flush must abort the switch
`flushPendingReviewDraft()` returns `void`, so a draft that could not be stored is silently lost on reload. Make it return a
boolean (`true` when there was nothing pending or the pending draft was stored; `false` when storage failed). Read how
`flushDraftSave` reports failure (`saveDraft` returns whether it stored); if it cannot report, extend it minimally without changing
any existing return type used elsewhere. In the language click handler, when it returns `false`: do not reload, do not call
`setLang`, show an error toast (new key, both languages: the draft could not be saved, so the language was not changed), and keep
the persisted locale unchanged (so if `saveSettings` already ran, restore the previous locale through the same
`saveSettings` path, or run the flush BEFORE `saveSettings`; pick the order that leaves nothing half-applied and state it).

### 3. The resume-toast sentence
`state.ts` keeps the literal "Beiðni um að halda greiningu áfram send." inline because `layout_contract_test.mjs:421` requires
that text in the source. Do NOT edit that assertion. Make the Icelandic branch keep the literal exactly and add an English branch
that uses a new key, for example `getLang() === "en" ? t("state.resumeRequested") : "Beiðni um að halda greiningu áfram send."`,
so the pinned regular expression still matches and English mode shows English. If the assertion turns out to require a different
shape that makes this impossible, keep today's behaviour and say precisely why in the report (quote the assertion).

### 4. Assistant example questions show the interface language but SEND Icelandic
`nidurstodur.ts` ~283-290 builds the example chips with `tIs(...)`, so they are Icelandic in English mode. Change the list to
carry a display label (`t(...)`) and a sent question (`tIs(...)`); the text sent to the assistant stays byte-identical to today.
Add a plain test that the sent question is Icelandic for every chip in both languages and that the display label follows the
language. Do not change `assistant_context.ts` or any engine behaviour.

## Tests (new; none edits an existing assertion)
A new script `desktop/scripts/language_switch_safety_test.mjs` and an npm script `test:language-switch` covering: the dirty-detection
logic (pure function extracted to a small module if needed; cases: clean, changed path, empty vs non-empty API key field, whitespace),
the abort-on-flush-failure behaviour (simulated storage failure: the language is not applied and the persisted locale is unchanged),
the resume-toast English branch with the pinned Icelandic literal still present in the source text, and the assistant chip rule.
Add the script to `test:i18n-parity`'s neighbours only by its own npm script; add it to the gate list in `TESTING.md`.

## Documentation
`CHANGELOG.md` (one `## EV-15A-F` entry), `TESTING.md` (the new script), `ARCHITECTURE.md` (extend the EV-15A language subsection by
two sentences: the dirty guard and the flush-failure abort). Not `AGENTS.md`.

## Gates and Done when
`npm run typecheck`, `test:layout`, `test:localization`, `test:i18n-parity`, `test:language-switch`, `test:ev14c`, `test:assistant`,
`test:review-draft`, `test:settings-remove`, `test:previous-decision`, `test:analysis`, `test:analysis-copy`, `test:assistant-context`,
`test:viewer-focus`, `test:bulk-review`, `test:evidence-context`, `test:review-status`, `test:review-list` all exit 0 with no edit to an
existing test file. `git status` shows only desktop `src/` and `scripts/` (new script), `package.json` (one line), the three documents,
the queue cell, the report. No Rust change. State plainly: native GUI not run. No commit, push or tag. Set EV-15A-F to
AWAITING_REVIEW. Do not start any other entry.
