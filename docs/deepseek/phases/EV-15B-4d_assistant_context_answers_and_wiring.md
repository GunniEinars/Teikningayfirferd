# EV-15B-4d — Assistant in English, part 4: selected-record (context) answers and the final wiring

## Scope
`_finding_status_sentence`, `_finding_evidence_text`, `_finding_context_answer`, `_comparison_evidence_text`,
`_comparison_context_answer`, `_context_answer`, `_by_id_answer`, and the remaining direct `payload[...]` assignments in
`answer_question` (lines ~3351-3700, ~3797-4123). Finish the payload rule everywhere: every `answer_is`/`warnings_is`/`*_is`
item has its locale sibling. Then a residual sweep: list every remaining Icelandic string literal in `review_assistant.py`; the
list must end empty or have an explicit reason per entry (for example a fixed token that is part of an identifier). New
catalogue files `messages/cat_assistant_context.py`. Finally add `tests/test_ev15b4_assistant_matrix.py`: every intent x
{is, en} on two standard contracts, asserting the Icelandic payload equals the goldens of all four entries and the English
payload is complete.

## Read first
`docs/EV-15B_CONVERSION_GUIDE.md`, the design doc, `docs/deepseek/reports/EV-15B-2.md` (how computed text takes `locale`) and,
for 4b-4d, the previous assistant reports. The assistant is read-only over the review contract (`build_review_contract`); it
never reads the database, a model or the network. Do not change that. `answer_question(contract, question, *, project_id,
context, locale)` already receives `locale` (EV-15B-2-0). Contract findings carry `title_en/summary_en/detail_en/uncertainty_en`
(null when no English message exists: then the Icelandic text is quoted and the answer says so once).

## Assistant payload rule (decision)
`answer_is`, `warnings_is` and every `*_is` item field stay ALWAYS Icelandic and byte-identical to today. Add the same
content in the requested language as `answer`, `warnings` and `*` item fields (for example `title`) next to them (for
`locale="is"` they equal the `*_is` values). The desktop (EV-15B-5, reviewer) shows `answer ?? answer_is`. Do not rename or
remove any existing key; `ASSISTANT_VERSION` is bumped ONCE, in EV-15B-4a, by one minor level (new fields); later entries do not
bump it.

## Method (all assistant entries)
Golden before editing: for every `SUPPORTED_INTENTS` example question (Icelandic) run `answer_question` on the standard fixture
contracts (the EV-15B-0 end-to-end run, the `tests/test_wp6_review_assistant.py` and `tests/test_core_ai_6_context_assistant.py`
fixtures, a contract with and without findings, with and without a selected-record context) and store the Icelandic payload
(`answer_is`, `warnings_is`, items) as a golden; after conversion `locale="is"` must reproduce it byte for byte. For
`locale="en"` every answer renders English with no Icelandic-only letters outside quoted drawing names, user text and Icelandic
finding text that has no English message (the answer lists how many). Claim-bearing sentences (what was and was not checked,
what the review does not confirm, unsupported-question refusals, coverage statements) are listed by key for the reviewer;
English must never sound more certain. Run `tests/test_wp6_review_assistant.py`, `tests/test_core_ai_6_context_assistant.py`
and the assistant tests in `tests/test_ev14b_review_probes.py` before and after.


## Test isolation (reviewer, from EV-15B-4b)
The message registry is process-global (`known()` finds a text any earlier test rendered). A fixture that relies on an Icelandic text having NO English must use a text no other fixture or test supplies with an English pair (4b had to be fixed for this). Always run your new test file together with the earlier assistant test files, in both orders, before reporting.
