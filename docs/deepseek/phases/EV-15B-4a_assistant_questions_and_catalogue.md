# EV-15B-4a — Assistant in English, part 1: understanding English questions, the supported-question catalogue, refusals

**Why.** The assistant classifies a question by ordered, mutually exclusive stem rules over the normalised (accent-free)
text (`interpret_question`, lines ~745-1125, `_context_*`, `_short_context_followup`). An English question currently matches
nothing. Part 1 makes both languages understood and localises the catalogue and the refusals.

## Scope
`review_assistant.py`: `SUPPORTED_INTENTS` (add English `question`/`description` pairs; the public list for `locale="en"`
returns English; the Icelandic list is unchanged), `assistant_info(locale)` (bridge command `review-assistant-info` gets a
`--locale` flag exactly like the other commands; thread it from `commands.rs` with `state.locale()`), `interpret_question`
and its helpers (add English stems to EVERY intent rule so that an English question reaches the same intent as its
Icelandic counterpart, regardless of the interface locale: both languages are always accepted), `_unsupported_answer`,
`_clarification_answer`, `_context_rejection_text`, the `ASSISTANT_VERSION` bump. New catalogue `messages/cat_assistant_core.py`.
Question understanding is NOT a translation of the answers: answers are parts 2-4.

## Extra method: collision matrix
Add a test that, for every intent, asserts the Icelandic example question and 3 English phrasings reach the intent (the
phrasings are yours; include the shortest natural ones, for example "how many findings?", "what is left to review?", "which
drawings are missing?", "why?"), and that NO existing Icelandic test question changes intent (the existing assistant tests
must stay green untouched). An English question that is not supported must be refused exactly as an Icelandic one is (never
mapped to a nearby intent: a question outside every rule is `unsupported`). Report the stems you added per intent and any
intent you could not make unambiguous in English (do not force it; list it).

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
