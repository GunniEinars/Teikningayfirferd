# EV-15B-2b — Adaptive-control coverage sentences in English, and one English terminology fix

**Why (reviewer, 2026-11-16).** EV-15B-2 accepted. Its report discloses the remaining English gap: coverage
sentences produced by `adaptive_analysis.py` (`_plan_limitations`, lines ~1440-1500, and `plan_limitations_for_contract`,
lines ~1617-1660) and the two adaptive-control failure limitations in `detection.py` (~318, ~509) still reach the contract and
the coverage summary in Icelandic only. They are claim-bearing coverage statements ("X pages were not assessed", "coverage is
not claimed"), so they must exist in English in 0.10.1.

## Read first
`docs/EV-15B_BILINGUAL_ENGINE_TEXT_DESIGN.md`, `docs/EV-15B_CONVERSION_GUIDE.md`, `docs/deepseek/reports/EV-15B-0.md`,
`EV-15B-2.md` (how computed-on-read text takes `locale`) and `EV-15B-1c.md`. Mind the persistence rule: text that is STORED
at analysis time (the plan JSON written by the adaptive controller; the detection failure limitation) can only gain English
through the `message_index` mechanism (`.icelandic()` records the message; the flush happens inside the append-only store
writes) or through an additive structured sibling; text computed from stored counts at read time (the "Aðlögunarstýring: N
blaðsíður greindar ..." summary and the duplicate-dimension sentence in `plan_limitations_for_contract`) takes `locale`
directly (`msg.render(locale)`).

## Scope
1. `plan_limitations_for_contract(plan, locale="is")`: render the computed-on-read sentences through new catalogue messages
   (`messages/cat_adaptive.py`); thread `locale` from `review_contract.py` (line ~4676) and the coverage path.
2. `_plan_limitations(profiles)` (stored in the plan JSON): choose, and justify in the report, the mechanism that needs NO
   `ADAPTIVE_*` version change, NO schema change and keeps the stored Icelandic bytes identical (message_index registration
   at the point the plan is persisted is the expected route; an additive `limitations_en`/message-key sibling is acceptable only
   if the plan's existing consumers and version gates are provably unaffected). Plans stored before 0.10.1 keep Icelandic and
   must be counted by the existing English-gap counter, never guessed.
3. `detection.py` lines ~318 and ~509 (adaptive-control failure limitations): same route as item 2; they carry
   `type(exc).__name__`, which is a technical token and stays as passed.
4. English-only terminology fix (no Icelandic effect): EV-15B-1c renders the Icelandic term "hlutmál" as "segment dimension"
   (R-J1, R-J7 and the chain-member catalogue); `messages/cat_coverage.py` (`cov.chain_member.*`) uses "partial dimension".
   Make the English side consistent ("segment dimension") and add the term to the glossary module if a glossary entry fits.
   List every English string you changed for this.

## Method
Golden before editing: run the adaptive-control tests and `build_review_contract` on the two EV-15B-2 fixtures that carry an
adaptive plan and store the Icelandic coverage/contract payload; after conversion `locale="is"` is byte-identical. For
`locale="en"` every sentence of those payloads is English (a residual-Icelandic check like the EV-15B-2 one). Claim-bearing
sentences listed by key for the reviewer; English must never sound more certain ("not claimed", "not assessed" stay).
Run the existing adaptive tests (`tests/test_adaptive_analysis.py`, `tests/test_adaptive_engine_2a_*`), the EV-15B gate and the
catalogue snapshot check (`python tools/ev15b_catalogue_snapshot.py --update`, review the key diff). No `RULE_SET_VERSION`,
`INDEX_RULE_VERSION`, `COVERAGE_VERSION` or `CONTRACT_VERSION` change; if you believe one is unavoidable, STOP and report.

## Done means
No Icelandic-only coverage sentence remains for an adaptive plan produced by 0.10.1 (prove it with the sweep: every sentence in
`coverage.limitations` of the two fixtures renders English), Icelandic byte-identical, report per `WORKFLOW.md` section 7
including the mechanism choice and the changed English strings.

## Rules
Same as the other EV-15B entries (explicit paths, no commit, no version change, honest report; never run two suite processes
at once in one temp directory; when a census hook run shows unexpected failures rerun those files without `EV15B_TEXT_DUMP`).
