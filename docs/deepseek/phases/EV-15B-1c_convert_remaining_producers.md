# EV-15B-1c — Convert the remaining persisted-finding producers

**Why.** Completes the persisted finding text: after this entry every finding the engine can create (except AI-provider
text, see below) carries a stored message and shows English in the contract.

## Read first
`docs/deepseek/reports/EV-15B-1a.md` and `EV-15B-1b.md`, `docs/EV-15B_CONVERSION_GUIDE.md`, the design doc.

## Scope (files you may change)
`bim_engine/opening_schedule.py`, `dimension_chain.py`, `dimension_chain_member.py` (R-J7 text; claim-bearing, handle with
extra care), `foundation_pads.py`, `drawing_set_review.py`, `v2_finding_materialization.py`, `skill_evidence.py`, the
remaining text in `native_dimension_comparison.py` outside `_enrich_candidate` that is persisted (including the
`type_level_scope_note_is` strings stored in `comparison_json`: the Icelandic stays in the JSON, add the message so the
contract can expose `type_level_scope_note_en`), and any other module Grep finds assigning the five `*_is` finding fields
(run `grep -n "title_is\s*=\|summary_is\s*=\|detail_is\s*=\|uncertainty_is\s*=\|reviewer_action_is\s*=" bim_engine/*.py` and
list every file in your report with the decision converted / not persisted / provider text).
New catalogue files `messages/cat_*.py`, tests `tests/test_ev15b1c_*`, goldens.

## Explicitly NOT converted
Text produced by an AI provider/VLM (`visual_controller`, `visual_discovery`): it is model output stored as received and has no
template. The contract leaves `*_en` null for it (English falls back to the Icelandic original, counted in
`english_text.icelandic_only`). State this in the report; do not add machine translation.

## Method, done means, stop conditions
As EV-15B-1a (census before/after, goldens, English checks, 0 version changes). Additionally: write
`tests/test_ev15b1c_every_persisted_text_has_a_message.py`, a sweep test that runs the standard fixture runs of the suite's
cross-view, cross-revision, duplicate-submission and rule fixtures and asserts every persisted `*_is` text of every finding
has a stored message whose English contains no `untranslated` fragment; the test lists the fixtures it covers. Report the
final `english_text` coverage numbers of those runs.
