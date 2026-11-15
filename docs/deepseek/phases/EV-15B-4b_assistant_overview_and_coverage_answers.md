# EV-15B-4b — Assistant in English, part 2: overview and coverage answers

## Scope
`review_assistant.py` functions `_overview_answer` (lines ~2246-2534), `_coverage_answer` (~2940-3350), `_coverage_facts`
text, `_coverage_label`, `_coverage_pages_phrase`, `_engineering_gap_text`, `_scope_prefix`, `_scope_warnings`,
`_freshness_suffix`, `_native_refusal_summary`, `_comparison_breakdown_text`, `_comparison_claim_qualifier`. These are the
longest and most claim-bearing answers (what was analysed, what was not, what the result does not establish). New catalogue
files `messages/cat_assistant_overview.py`, `cat_assistant_coverage.py`. Convert so each answer builds a message tree and
returns both renderings (see the payload rule); `answer_question` wiring for these intents only.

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
