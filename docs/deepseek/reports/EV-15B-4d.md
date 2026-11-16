# EV-15B-4d — Assistant in English, part 4: selected-record answers, final wiring and the intent x language matrix

Date: 2026-11-16. Status: implemented in source, uncommitted, unreleased (for 0.10.1).
Scope: engine Python only (`review_assistant.py`, one new catalogue module, tests). No desktop
TypeScript, Rust, bridge, contract, schema, rule, report or production-data change.
`ASSISTANT_VERSION` stays 1.4.0 (the one bump is EV-15B-4a).

## 1. Phase and goal

Make the remaining assistant answers — the selected-record context answers, `findings.by_id`
and the last inline clarifications — render in the requested language while the Icelandic
payload stays byte-identical, and prove every intent in both languages against the four
assistant goldens.

## 2. Files changed (and files deliberately left untouched)

Changed:

- `bim_review_engine/bim_engine/messages/cat_assistant_context.py` (new, 97 keys): the severity
  words, the finding status sentences (inquiry/severity/none plus the accepted, rejected,
  pending and resolved suffixes), the located-evidence fragments (side, page, location, source,
  comparison side, references, recorded basic information and its rule/category/confidence
  items, the basis note, recorded uncertainty), the finding context headers and the drawings
  fragment, the explain/open/pending/rejected/accepted notes, `findings.by_id` (not found,
  summary), the selected-record scope labels, the comparison evidence text, the comparison
  explain/drawings/admission/open answers, the comparison state and group labels/notes,
  the selected-record clarifications (not supplied, kind mismatch, mode invalid, coverage
  scoped to one drawing, multi-match finding id) and the comparison unit/direction fallbacks.
  Icelandic is copied character for character from the former f-strings, including the
  original leading/trailing spaces used as separators; the state/group labels and notes mirror
  `desktop/src/presentation_is.json` and `presentation_en.json` (including the
  `source_conflict`/`evaluation_error` aliases).
- `bim_review_engine/bim_engine/messages/__init__.py`: the new module imported and listed.
- `bim_review_engine/bim_engine/review_assistant.py`:
  - Imports `cat_assistant_context as AIX`; drops the now-unused `comparison_group_note` /
    `comparison_state_label` imports.
  - `_severity_label_msg`, `_comparison_state_msg`, `_comparison_group_key_local`,
    `_comparison_group_label_msg`, `_comparison_group_note_msg`, `_side_entry_msg` and
    `_missing_english_note` helpers; the local state/group helpers reproduce the presentation
    contract's canonicalisation and unknown fallbacks.
  - `_finding_status_sentence_msg`, `_finding_evidence_text_msg`,
    `_finding_context_answer`, `_comparison_evidence_text_msg`,
    `_comparison_context_answer`, `_context_answer` and `_by_id_answer` build message trees and
    return `Msg`; the evidence/status/drawings/admission/explain/open branches, the title and
    summary and the uncertainty are preserved byte for byte in Icelandic. The quoted finding
    text uses the contract's `*_en` sibling when present; otherwise the Icelandic text is
    carried and the English answer states once how many quoted texts have no English rendering
    (the Icelandic side of that note is empty).
  - `_scope_prefix_msg` passes the label through `locale_pair` (drawing labels unchanged); the
    selected-record `scope_applied` gains an additive `label_en`.
  - `answer_question`: the selected-record-not-supplied, kind-mismatch, mode-invalid,
    coverage-scoped and multi-match clarifications are messages; the multi-match clarification
    gains additive `questions_en`; context answers set `answer_is` and `answer` from the same
    tree.
  - `findings.by_id` sets `answer` next to the unchanged `answer_is`.
  - `_VLM_STATUS_LABELS` removed: `facts["vlm"]["status_label"]` now renders the same Icelandic
    string from the coverage catalogue (`AC.VLM_STATUS_LABELS`).
  - The duplicated, dead `_freshness_suffix` definition (hard-coded Icelandic strings,
    superseded by `_freshness_suffix_msg`) is removed; the remaining definition already used
    the catalogue (its Icelandic output is identical).
  - `assistant_info(...)[\"answer_language\"]` now states the requested language.
- `bim_review_engine/tests/_ev15b4d_cases.py` + `_ev15b4d_capture.py` (new): 71 deterministic
  cases (direct branch builders for every context mode and every optional fragment, both
  fixture contracts, the inline clarifications, and the published questions on the EV-15B-4a,
  WP6 and CORE-AI-6 fixtures) and the pre-conversion capture.
- `bim_review_engine/tests/golden/ev15b4d_assistant_is.json` (new): the 71-case pre-conversion
  Icelandic golden.
- `bim_review_engine/tests/test_ev15b4d_assistant_english.py` (new): 153 tests (parity, English,
  item text, branch wording, missing-English count, state/group vocabulary including aliases,
  multi-match `questions_en`, `answer_language`, version).
- `bim_review_engine/tests/test_ev15b4_assistant_matrix.py` (new): 75 tests — every published
  intent on the full and empty EV-15B-4a contracts in both languages against the 4a golden, the
  English completeness checks, and a cross-golden sweep of all four assistant entries.
- `bim_review_engine/tests/golden/ev15b_catalogue_snapshot.json`: regenerated with the logged
  tool, 1,751 -> 1,848 keys.
- Documentation: `CHANGELOG.md`, `TESTING.md`, `AGENTS.md` (one latest-slice paragraph),
  `docs/deepseek/QUEUE.md` (status cell), this report.

Deliberately untouched: `report_pdf.py`, `review_contract.py`, `analysis_coverage.py`, desktop
TypeScript/types, the bridge, Rust, schema, rules, `CONTRACT_VERSION`, `REPORT_VERSION`,
`RULE_SET_VERSION`, `INDEX_RULE_VERSION`, installed data, MAIN/PILOT data, the held-out family,
historical acceptance files and existing snapshots. `_finding_line`/`_comparison_line` stay as
unused Icelandic string wrappers (kept for compatibility; both builders use the message
variants).

## 3. Behaviour

- `context.record` now answers in the requested language for both record kinds and every mode
  (explain, status, evidence, drawings, open for a finding; explain, evidence, drawings,
  admission, open for a comparison). `answer_is`/`warnings_is` are unchanged; `answer`/`warnings`
  carry the same content in the requested language. For `locale=\"is\"` the two are identical.
- `findings.by_id` and the selected-record clarifications (not supplied, kind mismatch, mode
  invalid, a coverage question scoped to one drawing) answer in the requested language.
- A quoted finding title/summary/uncertainty uses the contract's `title_en`/`summary_en`/
  `uncertainty_en` when present; when absent the Icelandic text is quoted and the English answer
  states once how many quoted texts have no English rendering. The Icelandic answer never gains
  that sentence.
- Comparison state and group labels/notes use the interface vocabulary in both languages,
  including the aliases and the unknown-state/unknown-group fallbacks.
- The multi-match finding-number clarification keeps `questions` Icelandic and adds
  `questions_en`; `facts["scope_applied"]` gains an additive `label_en`;
  `assistant_info(...)[\"answer_language\"]` states the requested language.
- No new engineering claim, finding, comparison, stored text or schema row.

## 4. Verified (commands and measured results)

Run from the authoritative root unless shown; no full-suite run.

- Pre-conversion capture (before editing): `cd bim_review_engine; python
  tests/_ev15b4d_capture.py` -> `captured 71 cases`, no error case.
- Post-conversion parity: an ad-hoc script comparing `run_case(name)` to the golden for all 71
  cases -> **0 differences** (the same assertion is in the test file, one test per case).
- `python -m pytest tests/test_ev15b4d_assistant_english.py -q` -> **153 passed**.
- `python -m pytest tests/test_ev15b4_assistant_matrix.py -q` -> **75 passed** (36 intent x
  contract pairs in Icelandic, 36 in English, plus the golden sweep and `answer_language`).
- `python -m pytest tests/test_ev15b4d_assistant_english.py
  tests/test_ev15b4_assistant_matrix.py tests/test_ev15b4c_assistant_english.py
  tests/test_ev15b4b_assistant_english.py tests/test_ev15b4a_assistant_english.py
  tests/test_wp6_review_assistant.py tests/test_core_ai_6_context_assistant.py
  tests/test_ev14b_review_probes.py tests/test_ev15b0_catalogue_integrity.py
  tests/test_ev15b2_locale_plumbing.py -q` -> **923 passed, 23 skipped**; the same ten files in
  reverse order -> **923 passed, 23 skipped** (process-global registry isolation checked).
- `python -m pytest tests/test_ev15b0_catalogue_integrity.py
  tests/test_ev15b2_locale_plumbing.py tests/test_ev15b0_end_to_end.py -q` -> **19 passed**;
  `python tools/ev15b_catalogue_snapshot.py --write` -> `wrote 1848 keys`; `--check` -> exit 0.
- `python -m pytest tests/test_generalization_4h_authority.py
  tests/test_post_install_presentation_truth.py tests/test_ev15b1c_finding_text.py
  tests/test_ev15b2_text.py tests/test_core_q7_comparison_relationship_truth.py -q` ->
  **109 passed**.
- `python -m pytest tests/test_construction_review_4_body_references.py
  tests/test_construction_review_7_dimension_chain.py
  tests/test_construction_review_8_foundation.py
  tests/test_construction_review_9_issue_grouping.py
  tests/test_construction_review_10_opening_schedule.py -q` -> **76 passed, 1 skipped**.
- Individually: `test_ev15b4a_assistant_english.py` -> 117 passed;
  `test_ev15b4b/c` together -> 463 passed, 22 skipped; `test_wp6` + `test_core_ai_6` +
  `test_ev14b` -> 99 passed, 1 skipped.
- Desktop consumers unchanged: `cd desktop; npm run typecheck` -> exit 0;
  `npm run test:assistant` -> OK (18 question families); `npm run test:assistant-context` -> OK.
- `git status --short`: only the files named in section 2 (plus the queue status cell).

Not run: the full Python suite (forbidden by the manual); the `.venv-ocr` isolated suite; native
GUI; any installer/build; Rust (no Rust file changed).

## 5. Not verified / limitations / assumptions

- **Finding text without English.** Context and `by_id` answers quote the Icelandic title/summary/
  uncertainty when the contract has no `*_en` sibling and state the count once in English. Items
  in other answers still carry the Icelandic `*_is` text as their fallback (the declared 4c
  behaviour) and are not counted by the note; the note covers the texts each answer itself quotes.
- **Not converted (no text exists).** `comparisons` have no stored prose, so their answers carry
  only labels and data. `facts` values (counts, state codes) stay language neutral; only the
  assistant text is localised.
- **Desktop still shows Icelandic answers.** `desktop/src/views/nidurstodur.ts` reads
  `answer_is`; displaying `answer`/`questions_en` is EV-15B-5. No desktop file was changed.
- **Number formatting.** Counts use the existing `_n` formatter (thousands separator "." in both
  languages), consistent with 4b/4c.
- **Selected-record scope label.** It is additive in `facts` and not currently rendered by an
  answer path (a whole-review question deliberately does not bind to a selection), but it is
  localised for future consumers.
- **Dead duplicate removed.** The later `_freshness_suffix` definition was unreachable and
  carried the same Icelandic strings the catalogue now renders; removing it cannot change output.
- No native check: the app is not built or installed here.

## 6. Engineering-claim audit

The assistant is read-only over the review contract and makes no new engineering claim. English
is a presentation of the same stored facts and keeps every negation and hedge. Claim-bearing
keys for reviewer reading:

- `aictx.status.inquiry`, `aictx.status.severity`, `aictx.status.none` — severity is a mechanical
  record, "not a confirmation of a design error"; an inquiry "requires review".
- `aictx.status.accepted` — acceptance "is a human decision, not an automatic confirmation of an
  error".
- `aictx.status.rejected` — rejected findings "are not a valid confirmed result and should not be
  presented as a defect".
- `aictx.status.pending`, `aictx.finding.explain_pending` — awaiting review is "not a confirmed result".
- `aictx.evidence.*` — located evidence is "recorded references"; the evidence itself is stored
  and opens with the finding; missing evidence is stated, never invented.
- `aictx.finding.drawings_closing` — drawing references "do not confirm that all drawings are
  correct".
- `aictx.cmp.*` — recorded state and reason; a difference is "a mechanical advisory note
  requiring review, not a confirmed design error"; equal values "confirm that the compared values
  correspond, not the design as a whole"; "both sides were not examined" is stated when the
  contract says so.
- `aictx.groupnote.*` — "does not confirm the design as a whole", "neither agreement nor
  confirmed inconsistency", "requires engineering review", "not a positive confirmation".
- `aictx.clarify.*` — refusals never guess a record or answer a different one; the coverage
  refusal says coverage is recorded for the review as a whole.
- `aicm.missing_english` (reused) — a truthful presentation note about quoted text only.

Stored evidence behind every statement: the contract's persisted finding evidence, review
status, comparison sides/anchors/state/reason and the selected-record identity, read through
`retrieve_facts`. No statement rests on OCR/raster text as authority, no count is changed, and no
English sentence is stronger or more certain than its Icelandic source.

## 7. Documentation updated

- `CHANGELOG.md`: new top section "EV-15B-4d ASSISTANT IN ENGLISH, PART 4 ...".
- `TESTING.md`: new bullet "EV-15B-4d assistant English part 4 ..." with the command, the 71-case
  golden, the matrix, the both-orders requirement and 1,848 keys.
- `AGENTS.md`: one "Latest slice state" paragraph (EV-15B-4d); no history rewritten.
- `docs/deepseek/QUEUE.md`: EV-15B-4d status cell set to `AWAITING_REVIEW`.
- This report.

## 8. Version / schema changes and pinned tests

- `ASSISTANT_VERSION` unchanged at 1.4.0 (the phase orders no further bump).
- Catalogue: 97 new keys; snapshot 1,751 -> 1,848.
- No schema, migration, `CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
  `INDEX_RULE_VERSION`, rule/skill version, fingerprint or stored-byte change.
- No pinned version test needed updating.

## 9. Observations and risks (outside the changed behaviour)

- The residual sweep of `review_assistant.py` leaves no Icelandic **output** literal:
  - the published `SUPPORTED_INTENTS` question/description strings (18 + 18) are the deliberate
    Icelandic half of the public question contract (every one has `question_en`/
    `description_en`);
  - `_ACCENT_MAP` keys are single characters of the normalisation table;
  - `_RAW_TOKEN_RE` and `_FINDING_ID_RE` are regexes;
  - the phrase lists in `_finding_kind_from_question`, `_context_mode_from_question`,
    `_short_context_followup`, `_context_requested` and `interpret_question` are input-matching
    vocabulary (both languages are always matched; they never render);
  - the two `\"hafnað\"`/`\"samþykkt\"` arguments at the `_review_status_answer` call sites are the
    pre-existing, ignored `label` parameter (the catalogue is the source of the status word);
  - all other matches are English docstrings.
- `_finding_line`/`_comparison_line` are now unused; kept as Icelandic wrappers so no external
  caller changes. `_review_status_is`, `_coverage_label`, `_scope_warnings`,
  `_comparison_breakdown_text`, `_comparison_claim_qualifier`, `_engineering_gap_text` and
  `_freshness_suffix` likewise remain as Icelandic text wrappers for existing consumers/tests.
- The comparison state/group vocabulary is duplicated from the presentation JSON into the
  catalogue (as the report catalogues already do); a test asserts equality with both JSON files,
  so drift fails loudly.
- The Icelandic source text has pre-existing wording defects (`\"1 athugasemdir\"`,
  `\"Samanburði lokið ...\"`); they are preserved byte for byte, and English uses the interface
  wording. This is a wording difference only and never changes a claim.
- `assistant_info`'s `ASSISTANT_CAPABILITIES` still says `english_question_variants` and does not
  advertise English answers; adding a capability field is a contract change nobody asked for.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd`), no MAIN/PILOT data, no held-out family
(`case-USK23080234`), no real drawings, no network/provider/OCR call, no installer, no
`build_release.ps1`, no commit/push/tag. All test data was synthetic or temporary. The held-out
family was not opened. The next phase (EV-15B-5) was not started.

VERDICT: PASS (self-acceptance only, not independent review).
