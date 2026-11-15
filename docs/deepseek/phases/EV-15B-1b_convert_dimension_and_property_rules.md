# EV-15B-1b — Convert dimension-skill and property-consistency finding text (skill_dimension.py, project_property_consistency.py, opening_property_consistency.py)

**Why.** Continuation of EV-15B-1a. `skill_dimension.build_dimension_candidate` creates the BASE text that
`native_dimension_comparison._enrich_candidate` extends (it embeds it with `known(...)`); converting it removes the
`untranslated` gaps in the English text of the main dimension findings. Same method, same rules, same acceptance as EV-15B-1a.

## Read first
`docs/deepseek/reports/EV-15B-1a.md` (what worked, deviations), `docs/EV-15B_CONVERSION_GUIDE.md`, the design doc, the
reference conversion and the 1a conversions of `rules.py`.

## Scope (files you may change)
- `bim_engine/skill_dimension.py` — only the text built for findings/candidates (`build_dimension_candidate` and the helpers it
  calls for `title_is/summary_is/detail_is/reviewer_action_is/uncertainty_is`). Leave refusal/diagnostic strings that are not
  persisted as finding text for a later slice and list them in the report with file:line.
- `bim_engine/project_property_consistency.py`, `bim_engine/opening_property_consistency.py`.
- New: `messages/cat_skill_dimension.py`, `cat_project_property.py`, `cat_opening_property.py`; glossary additions; tests
  `tests/test_ev15b1b_*`, goldens.
- `skill_dimension.py` is behaviour-pinned by skill identity: a conversion must NOT change `SKILL_DIMENSION_CONSISTENCY_VERSION`
  (the Icelandic output is identical, so behaviour is unchanged). If you find a text that cannot stay identical, STOP.

## Method, done means, stop conditions
Exactly as EV-15B-1a (census before/after with `tools/ev15b_text_census_compare.py`, goldens for uncovered branches, English
checks, 0 version changes). Additionally: after conversion, `_enrich_candidate` output for the standard fixtures must contain
NO `untranslated` fragment (assert it with `Msg.untranslated_texts()` over the stored messages of
`tests/test_core3b_cross_revision.py`, `tests/test_core3a_cross_view.py`, `tests/test_generalization_4a_duplicate_submission.py`
runs; report the count).
