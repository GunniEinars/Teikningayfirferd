# EV-15B-2 — Coverage sentences, contract notes and labels in English (computed-on-read text)

**Why.** Texts computed when the contract is read (coverage sentences and limitations, contract notes, evidence-locator labels)
are not stored, so they need no persistence: they render in the language the app was set to. EV-15B-2-0 (reviewer) already
carries `locale` ("is"/"en", default "is") into `build_review_contract(..., locale=...)`, `answer_question(..., locale=...)`
and `ReportOptions.locale`, from the Rust shell (persisted setting) through the bridge `--locale` flag.

## Read first
`docs/EV-15B_CONVERSION_GUIDE.md` (note: for computed text use `msg.render(locale)`, NOT `msg.icelandic()`; do not write the
message index), the design doc, the reference `native_dimension_comparison._enrich_candidate`, EV-15B-1a/1b/1c reports.

## Scope (files you may change)
`bim_engine/analysis_coverage.py` (~76 strings; add a `locale: str = "is"` keyword to its public builder functions and thread it
down), `bim_engine/review_contract.py` (~29 strings: the `notes` list, labels and any computed Icelandic sentence; thread
`locale` already received by `build_review_contract`), `bim_engine/drawing_evidence.py` (~17), `bim_engine/visual_reporting.py`
(~5), new catalogue files `messages/cat_coverage.py`, `cat_contract.py`, `cat_evidence.py`; tests `tests/test_ev15b2_*`.
Not allowed: version bumps other than what the guide states (this slice adds NO new version: `CONTRACT_VERSION` 1.69.0 already
covers `locale`, `english_text` and the `*_en` fields; `COVERAGE_VERSION` stays), schema changes, logic changes.

## Contract fields the interface displays (must be covered)
The desktop shows these engine-written fields; for each, either render it in `locale` or add an `*_en` sibling next to the
`*_is` field, and say which in the report: `category_title_is`, `subject_is`, group `title_is`/`summary_is` of
`finding_issue_groups` and of the drawing-set groups, `explanation` texts in comparison/evidence projections, the review-carry
labels, `limitations`/`notes`, and every other `*_is` string reachable from `desktop/src/views/nidurstodur.ts`,
`teikningayfirferd.ts`, `findings.ts` (Grep them there first and list them; do not guess). Texts that are static vocabulary
already present in `desktop/src/presentation_en.json` are NOT re-translated in Python; the Python side reuses the same terms
(see 1a/3c) so the two stay consistent.

## Also in scope: project-metadata draft text (found by EV-16A)
The new-project wizard shows engine-written text in English mode that is still Icelandic: the draft field labels ("Heiti
verkefnis", "Verknúmer", "Fagsvið / AD", ...), the local-OCR warning and the source labels of the title-block draft. They come
from the `project-metadata` bridge command (`project_metadata*.py`, `desktop/bridge/bim_bridge.py`). Give that command a `--locale`
flag (default `is`) exactly like `review-contract`, thread it from `commands.rs` the same way (`state.locale()`), and convert
those strings to catalogue messages rendered per call. The date shown by the previous-decision banner ("15. November 2026") is
formatted in the desktop (reviewer, EV-15B-5); do not touch it.

## Method
1. Golden-capture the CURRENT Icelandic output of every function you convert for deterministic inputs that reach every
   branch; capture also the whole contract of the standard fixtures (see the EV-15B-0 end-to-end test) with
   `locale="is"` and assert byte equality after conversion (the default locale must reproduce today's output exactly).
2. Convert with catalogue messages. Computed text is rendered per call: `message.render(locale)`.
3. English must say the same thing: coverage statements are CLAIM-BEARING (what was and was not examined, what is limited).
   Never turn a limitation into a reassurance; keep every "not examined / not established / limited by" sentence equally
   cautious. List every coverage/limitation key in your report for the reviewer.
4. Tests: `locale="en"` renders each branch with no Icelandic-only letters outside declared data text; `locale="is"` equals the
   goldens; an unknown locale equals Icelandic. Run the focused test files that pin these texts (Grep for the Icelandic
   substrings) and list them with counts.

## Done means
Goldens 0 differences; English checks green; existing tests for the touched modules green; no version constants changed;
report lists templates added, claim-bearing keys, any Icelandic string left unconverted (file:line, reason).
