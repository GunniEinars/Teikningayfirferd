# EV-15B conversion guide (for the DeepSeek slices; written by the reviewer after EV-15B-0)

Reference implementation: `bim_engine/native_dimension_comparison.py::_enrich_candidate` with the catalogue
`bim_engine/messages/cat_native_comparison.py`, `messages/glossary.py`, tests
`tests/test_ev15b0_native_comparison_text.py`, `tests/test_ev15b0_end_to_end.py`, harness `tests/_msg_golden.py`.
Design and decisions: `docs/EV-15B_BILINGUAL_ENGINE_TEXT_DESIGN.md`. Read both before converting anything.

## What a conversion is
Every user-visible Icelandic sentence built in code (f-strings, concatenations, `.format`) becomes a catalogue message:
`define("area.key", is_="<the exact Icelandic template>", en="<English>")`, called with named params. The Icelandic output
MUST stay byte-identical. Nothing else about the producer changes: no new rule, no changed condition, no reordering.

## Steps (per module or per function)
1. **Capture first.** Write deterministic inputs that reach EVERY branch of the text-building code (every `if`/`else`
   that changes the text, every optional fragment, empty/None/float/int values, singular and plural paths).
   Create `tests/_<slice>_cases.py` with `run_case(name) -> {field: icelandic_text}` that calls the real function, then
   capture the golden with `tests/_msg_golden.capture(...)` BEFORE editing the producer. Commit nothing; the golden is part
   of your change.
2. **Catalogue.** Put templates in `bim_engine/messages/cat_<area>.py` (new file per area; Icelandic copied character for
   character from the code, including quotes „ “, dashes and spacing). Shared words go to `glossary.py` first.
3. **Replace** the f-string by `FACTORY(param=...)`; compose paragraphs with `join(a, b, sep="\n")` or `join(a, " ", b)`.
   Literal `str` parts of `join` must contain NO letters (separators and punctuation only). Optional fragments become
   conditional parts. Final persisted/returned text is `msg.icelandic()` (it records the message for persistence).
   Use `msg.render("is")` for intermediate values that are not persisted.
4. **Params.** A plain `str`/number is passed through: identifiers, file names, drawing text, numbers (use format specs
   in the template: `{x:.1f}`, `{n:g}`; Icelandic and English both use the decimal point today, do not change that). Any
   word that differs between languages (property names, "unknown", "page") must be a `Msg` (glossary or `define`).
   A dict/list is not a valid param; pre-join lists with `join`.
5. **Text that arrives as a finished Icelandic string from another module** (for example `candidate.summary_is`): embed
   it with `known(text)`. If that producer is not converted yet it is flagged `untranslated` (English shows the Icelandic
   fragment, which is the honest gap); when it is converted, `known()` resolves to its message automatically.
6. **English wording.** Reuse glossary terms; a new term goes to the glossary first. Do not strengthen, weaken or add
   certainty. Specifically keep every negation and every "does not confirm / not a confirmed ... / requires review /
   advisory" statement. Sentences that carry a claim (uncertainty, reviewer action, advisory/inquiry, coverage
   limitation) are REVIEWED by the reviewer: list their keys in your report so they can be read in one place.
   Never invent an engineering claim that the Icelandic sentence does not make.
7. **Tests.** The golden test must show zero Icelandic differences. `english_checks(...)` must pass with only declared
   data text and declared base gaps. Run the module's existing tests (they pin Icelandic substrings).
8. **Do not**: bump `RULE_SET_VERSION`, rule versions, `INDEX_RULE_VERSION` or `CONTRACT_VERSION` for a pure conversion
   (a conversion changes no behaviour and no stored Icelandic byte); touch `*_is` column names; change a fingerprint seed;
   translate persisted Icelandic anywhere by string replacement; add dependencies.

## Done means
Golden: 0 differences on all branches. English: every produced text renders English with no Icelandic outside declared data.
Existing tests for the module: green (list them). Report lists the number of templates added, the claim-bearing keys, the
declared `untranslated` gaps, and any Icelandic string you could not convert (with file:line) rather than skipping it silently.
