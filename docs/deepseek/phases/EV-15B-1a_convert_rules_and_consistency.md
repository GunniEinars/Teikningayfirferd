# EV-15B-1a — Convert the core rule text to bilingual messages (rules.py, level_consistency.py, duplicate_dimension.py)

**Why (reviewer + advisor, 2026-11-15).** The owner wants the Icelandic/English toggle finished end to end. EV-15B-0 built the
message mechanism (schema v19 `message_index`, `messages` package, contract `*_en`) and converted the pattern producer
(`native_dimension_comparison._enrich_candidate`). This entry converts the persisted-finding text of the core rules.
Pure conversion: the Icelandic output must stay BYTE-identical; English is a new presentation of the same facts.

## Read first (in this order)
1. `docs/EV-15B_CONVERSION_GUIDE.md` (the procedure; follow it exactly).
2. `docs/EV-15B_BILINGUAL_ENGINE_TEXT_DESIGN.md` sections 2 and 3.
3. The reference conversion: `bim_engine/messages/core.py`, `messages/cat_native_comparison.py`, `messages/glossary.py`,
   `native_dimension_comparison.py` function `_enrich_candidate`, and the tests
   `tests/test_ev15b0_native_comparison_text.py`, `tests/_msg_golden.py`.

## Scope (files you may change)
- `bim_engine/rules.py` — every rule's persisted finding text: `title_is`, `summary_is`, `detail_is`, `reviewer_action_is`,
  `uncertainty_is`. The static `rule_definitions` title/description (class attributes) are NOT converted in this entry; list
  them in the report so the reviewer decides whether the interface needs them.
- `bim_engine/level_consistency.py`, `bim_engine/duplicate_dimension.py`.
- New catalogue files: `bim_engine/messages/cat_rules.py` (split into `cat_rules_<family>.py` if it passes ~600 lines),
  `cat_level_consistency.py`, `cat_duplicate_dimension.py`; additions to `messages/glossary.py`.
- New tests/harness files under `tests/` (names start `test_ev15b1a_` / `_ev15b1a_`), goldens under `tests/golden/`.
- Documentation lines per the guide (CHANGELOG one line, TESTING one line).
Not allowed: any other module, any version constant, any schema or fingerprint change, any rule logic change.

## Method (non-negotiable)
1. **Census first.** `tests/conftest.py` supports `EV15B_TEXT_DUMP=<path>`: it appends one JSON line per persisted finding
   (rule id, fingerprint and the SHA-256 of each of the five Icelandic texts). BEFORE editing, run the focused test files that
   exercise the rules in scope (find them with Grep on the rule ids; include at least every `tests/test_*` file that imports
   `bim_engine.rules`, `level_consistency` or `duplicate_dimension`), each in its own process, with the same dump path per
   file, and keep the dump as the baseline. After conversion rerun the same files and compare with
   `python tools/ev15b_text_census_compare.py <before> <after>`: the result must be 0 differences. Report the number of
   distinct (rule, text) pairs covered per rule id and name the rule ids with no covering fixture.
2. **Branch coverage by golden.** For every text-building branch not reached by the census, add a deterministic case
   (`tests/_ev15b1a_cases.py`) and capture a golden before editing (`tests/_msg_golden.py`).
3. Convert per the guide. Claim-bearing sentences (uncertainty, reviewer action, inquiry/advisory wording, "does not
   confirm") are written conservatively and listed by key in your report for the reviewer.
4. `english_checks` over every produced text: stored message, English renders, no Icelandic outside declared data text.

## Done means
- Census: 0 differences before/after on all covered files. Goldens: 0 differences. English checks green.
- Every focused test file you ran before conversion is green after (list file + counts).
- No version constant changed (`git diff` on `constants.py`, `rules.py` rule versions: none).
- Report lists: templates added per file, claim-bearing keys, rule ids not covered by any fixture, every Icelandic string
  you could not convert (file:line) and why.

## Stop and report (BLOCKED) if
A text depends on a value that is itself Icelandic words from another module (name the module; do not translate by string
replacement); a rule builds its text across a function boundary you cannot follow without changing logic; the census shows
any Icelandic difference you cannot explain.
