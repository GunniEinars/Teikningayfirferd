# EV-15B-4c — Assistant in English, part 3: findings, drawings, comparison and chain-member answers

Date: 2026-11-16. Status: implemented in source, uncommitted, unreleased (for 0.10.1).
Scope: engine Python only (`review_assistant.py`, two new catalogue modules, tests). No
desktop TypeScript, Rust, bridge, contract, schema, rule, report or production-data change.
`ASSISTANT_VERSION` stays 1.4.0 (the one bump is EV-15B-4a).

## 1. Phase and goal

Make the remaining factual assistant answers — findings count/list/pending/accepted/rejected,
drawing-scoped findings, unresolved drawings, all comparisons modes and the R-J7 chain-member
answer — render in the requested language while the Icelandic payload stays byte-identical.

## 2. Files changed (and files deliberately left untouched)

Changed:

- `bim_review_engine/bim_engine/messages/cat_assistant_findings.py` (new, 60 keys): the six
  review-status words (interface vocabulary), the finding-line templates (normal and stale),
  the finding/drawing fallbacks, the findings count sentences (none/distinct/one/many,
  current/stale, compiled source, status breakdown and its item), the pending sentences, the
  accepted/rejected sentences and the current/older split, the drawing-scoped sentences
  (subject, none/one/many, comparison note), the unresolved-drawing sentences (none/one/many
  with an `item`/`items` unit, open questions, documentary closures, documentary quality
  questions — each with a singular variant), the unknown-drawing placeholder, and the whole
  R-J7 chain-member answer (intro, no-chain, qualified + inquiry, none-qualified, skipped,
  stale, list header/item, none-current, and the English-only missing-English count).
  Icelandic is copied character for character from the former f-strings, including the
  original singular/plural forms (which are grammatical defects in Icelandic but must stay
  byte-identical) and the leading spaces of the optional fragments.
- `bim_review_engine/bim_engine/messages/cat_assistant_comparisons.py` (new, 25 keys): the
  comparison line and unknown-identifier fallback, the opening-property coverage note (normal
  and singular), the no-comparison sentences and the one staler-record variant, the
  count/equal/different/list sentences (singular and plural), the equal note, the different
  advisory sentences, the revision-change note, and the six comparison-group labels copied
  from `desktop/src/presentation_en.json` (`comparison_group_labels`).
- `bim_review_engine/bim_engine/messages/__init__.py`: both modules imported and listed.
- `bim_review_engine/bim_engine/review_assistant.py`:
  - Imports the two catalogues and the glossary.
  - `_review_status_msg` (message, raw code when unknown) and `_review_status_is` (Icelandic
    rendering; `_REVIEW_STATUS_LABELS` removed, the catalogue is the source).
  - `_finding_line_msg`/`_comparison_line_msg`: message builders for the two line helpers;
    the existing `_finding_line`/`_comparison_line` remain as Icelandic string wrappers for
    the not-yet-converted answers (EV-15B-4d).
  - `_with_scope(facts, text)` joins an optional scope prefix without adding a separator.
  - `_quoted_finding_text` chooses the contract's `summary_en`/`title_en` and reports when
    no English exists.
  - `_chain_member_answer`, `_findings_answer`, `_pending_answer`,
    `_review_status_answer`, `_drawing_findings_answer`, `_unresolved_answer` and
    `_comparison_answer` build message trees and return `(Msg, warnings)`;
    `_comparison_answer`'s scoped variant lowercases the first letter of the sentence in
    each language through `locale_pair` (the former `f"{prefix}{sentence[0].lower()}..."` is
    reproduced for Icelandic and applied to the English sentence as well).
  - `_comparison_summary` gains additive `group_labels_en`; `_issue_groups_facts` carries the
    contract's `title_en`/`summary_en`/`subject_en`/`package_context_en` siblings.
  - `_items_for_intent` uses the catalogue's unknown-drawing placeholder for grouping and
    adds `drawing_identifier_en` only for that sentinel; `_localise_item_texts` applies it in
    English and never touches a real identifier.
- `bim_review_engine/tests/_ev15b4c_cases.py` + `_ev15b4c_capture.py` (new): 101 deterministic
  cases (direct branch builders plus the published questions on the EV-15B-4a, WP6 and
  CORE-AI-6 fixtures in both locales) and the pre-conversion capture.
- `bim_review_engine/tests/golden/ev15b4c_assistant_is.json` (new): the 101-case pre-conversion
  Icelandic golden.
- `bim_review_engine/tests/test_ev15b4c_assistant_english.py` (new): 205 tests (parity,
  English, item text, plural handling, interface vocabulary, group labels, issue-group
  siblings, version).
- `bim_review_engine/tests/golden/ev15b_catalogue_snapshot.json`: regenerated with the logged
  tool, 1,666 -> 1,751 keys.
- Documentation: `CHANGELOG.md`, `TESTING.md`, `AGENTS.md` (one latest-slice paragraph),
  `docs/deepseek/QUEUE.md` (status cell), this report.

Deliberately untouched: `_by_id_answer`, the context answers (`_finding_context_answer`,
`_comparison_context_answer`, `_context_answer`), the inline clarifications in
`answer_question`, `_coverage_answer`, `_overview_answer`, `report_pdf.py`,
`review_contract.py`, `analysis_coverage.py`, desktop TypeScript/types, the bridge, Rust,
schema, rules, `CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
`INDEX_RULE_VERSION`, installed data, MAIN/PILOT data, the held-out family, historical
acceptance files and existing snapshots.

## 3. Behaviour

- `findings.count`, `findings.list`, `findings.pending`, `findings.rejected`,
  `findings.accepted`, `findings.for_drawing`, `drawings.unresolved`, `comparisons.count`,
  `comparisons.equal`, `comparisons.different`, `comparisons.list` and
  `findings.chain_member` now return the requested-language `answer` next to the unchanged
  `answer_is` (`warnings` next to `warnings_is`). For `locale="is"` the two are identical.
- Finding titles quoted in the chain-member answer use the stored English text when the
  contract has one; otherwise the Icelandic text is quoted and the English answer states once
  how many quoted finding texts have no English rendering. The Icelandic answer never gains
  that sentence.
- Review-status words in answers use the interface vocabulary (`unreviewed`, `open`,
  `accepted`, `rejected`, `resolved`, `deferred`).
- Items carry English `title`/`summary`/`uncertainty` from the contract's `*_en` siblings
  (falling back to Icelandic, never fabricated), and the synthetic unknown-drawing item text
  is English in English mode without changing a real drawing identifier.
- `facts` gain `comparisons.group_labels_en` and the issue-group `*_en` siblings;
  `_issue_groups_facts` also carries `summary_is`/`summary_en` (previously it carried only
  the title, subject and package context).
- No new engineering claim, finding, comparison, stored text or schema row.

## 4. Verified (commands and measured results)

Run from the authoritative root unless shown; no full-suite run.

- Pre-conversion capture (before editing): `cd bim_review_engine; python
  tests/_ev15b4c_capture.py` -> `captured 101 cases`, no error case.
- Post-conversion parity: a script comparing `run_case(name)` to the golden for all 101 cases
  (the additive `drawing_identifier_en` item key is excluded) -> **0 differences**. Includes
  every findings count branch, all pending/accepted/rejected branches, every drawing-scoped
  branch (drawing and mark, with/without comparisons), every unresolved branch (none, one,
  many, unknown drawing, questions, documentary, reference, scoped), every comparison mode
  (none/stale, count/equal/different/list, singular/plural, scoped, opening note, revision
  change), every chain-member branch (no block, not applicable, qualified 0/1/many, skipped,
  stale, current list with summary/title/no-English, none current), all status labels, both
  line helpers (defaults, stale, statuses, English title, unknown status), item projections,
  and the published questions on the EV-15B-4a, WP6 and CORE-AI-6 fixtures.
- `python -m pytest tests/test_ev15b4c_assistant_english.py -q` -> **205 passed, 18 skipped**
  (the skips are the two item-only cases that produce no answer text).
- `python -m pytest tests/test_ev15b4c_assistant_english.py
  tests/test_ev15b4b_assistant_english.py tests/test_ev15b4a_assistant_english.py -q` ->
  **580 passed, 22 skipped**; the same three files in reverse order -> **580 passed, 22
  skipped** (process-global registry isolation checked).
- `python -m pytest tests/test_ev15b4c_assistant_english.py
  tests/test_ev15b4b_assistant_english.py tests/test_ev15b4a_assistant_english.py
  tests/test_wp6_review_assistant.py tests/test_core_ai_6_context_assistant.py
  tests/test_ev14b_review_probes.py -q` -> **679 passed, 23 skipped**.
- `python -m pytest tests/test_ev15b0_catalogue_integrity.py
  tests/test_ev15b2_locale_plumbing.py tests/test_ev15b0_end_to_end.py -q` -> **19 passed**;
  `python tools/ev15b_catalogue_snapshot.py --write` -> `wrote 1751 keys`; `--check` -> exit 0.
- `python -m pytest tests/test_generalization_4h_authority.py
  tests/test_post_install_presentation_truth.py tests/test_ev15b1c_finding_text.py
  tests/test_ev15b2_text.py tests/test_core_q7_comparison_relationship_truth.py -q` ->
  **109 passed**.
- `python -m pytest tests/test_construction_review_4_body_references.py
  tests/test_construction_review_7_dimension_chain.py
  tests/test_construction_review_8_foundation.py
  tests/test_construction_review_9_issue_grouping.py
  tests/test_construction_review_10_opening_schedule.py -q` -> **76 passed, 1 skipped**.
- Real synthetic contract (the EV-15B-0 end-to-end detection run, built with
  `locale="en"`, disposable `%TEMP%` directory): all 12 wired intents answered, non-empty,
  **12/12 free of Icelandic-only letters**, `answer != answer_is`, 0 warnings. The payloads
  also serialise to JSON for all 12 intents in both locales.
- Desktop consumers unchanged: `cd desktop; npm run test:assistant` -> OK (18 families);
  `npm run test:assistant-context` -> OK; `npm run typecheck` -> exit 0.

Not run: the full Python suite (forbidden by the manual); the `.venv-ocr` isolated suite;
native GUI; any installer/build; Rust (no Rust file changed).

## 5. Not verified / limitations / assumptions

- **Finding text without English.** A contract finding whose `*_en` sibling is null is quoted
  in Icelandic by the chain-member answer, and the English answer states the count once. Other
  answers carry such text only in items (`title`/`summary`/`uncertainty` fall back to the
  Icelandic fields, never a fabricated translation) and do not count it in the payload; the
  residual sweep belongs to EV-15B-4d.
- **Not converted here.** `findings.by_id` (`_by_id_answer`) and all selected-record context
  answers stay Icelandic for `locale="en"`; `_finding_line`/`_comparison_line` are ready for
  that conversion (they return messages) but their callers still render Icelandic. The inline
  clarifications in `answer_question` (selected record not supplied, context kind/mode
  mismatch, a coverage question scoped to one drawing, the multi-match finding-number
  clarification) are also 4d.
- **Comparison line property name.** The answer prints the stored property code (for example
  `marked_element_extent`), not an interface label; that is data and unchanged. A missing
  property prints the glossary term "property"/"eiginleiki".
- **English-only count note.** The Icelandic answer must stay byte-identical, so the
  missing-English sentence is appended through `locale_pair("", <English>)`, whose Icelandic
  side renders empty. It is a deliberate, documented use of the pair mechanism.
- **Number formatting.** Counts use the existing `_n` formatter (thousands separator "." in
  both languages), consistent with EV-15B-4b; no locale-aware number formatting was added.
- **Item placeholder.** The unknown-drawing item is localised through an additive
  `drawing_identifier_en`; the Icelandic payload and every real identifier are unchanged.
  A consumer that compares `drawing_identifier` across languages should treat the sentinel as
  text.
- **`facts` additions.** `group_labels_en` and the issue-group `*_en` siblings are additive
  facts fields; the desktop does not display `facts` and its types do not model them.
- `assistant_info(...)["answer_language"]` still says `"is"` (unchanged; 4d must revisit it).
- No native check: the app is not built or installed here; EV-15B-5 displays `answer`.

## 6. Engineering-claim audit

The assistant is read-only over the review contract and makes no new engineering claim.
English is a presentation of the same stored facts and keeps every negation and hedge.

Claim-bearing keys for reviewer reading:

- `aif.findings.*` — a count is a count; "repeated occurrences are the same item in several
  files, not an independent design error each"; a compiled source "is not excluded and all its
  occurrences are preserved".
- `aif.review.rejected/accepted.*` — rejected findings "are preserved in the review history
  and are not counted in the default active list"; acceptance "is a human decision and is
  separate from the machine's original severity classification".
- `aif.drawing.none` — "That does not confirm that it is correct."
- `aif.unresolved.*` — open analysis questions "are not findings and are not a confirmation of
  an error"; documentary closures "not a confirmed design error and not a sign that the
  reference is wrong".
- `aicm.intro`, `aicm.no_chain`, `aicm.none_qualified`, `aicm.none_current`, `aicm.skipped` —
  the R-J7 check is mechanical, "not a confirmed design error", does not say which value is
  correct, skipped members mean zero observations are not a clean result, and absence means
  only that no single deviating member was found, not that all dimensions were compared.
- `aicm.missing_english` — a truthful presentation note about quoted text only.
- `aicmp.none`, `aicmp.none_stale` — "does not confirm that the drawing set is defect-free";
  stale records are history and a new review can restore valid comparisons.
- `aicmp.equal.*` — an equal comparison "does not confirm the design as a whole".
- `aicmp.different.*` — a mechanical advisory "requiring review, not a confirmed design
  error"; revision changes are "normal drawing evolution and not an inconsistency".
- `aicmp.opening_note*` — opening-property comparisons are "coverage checks, not stored
  drawing comparisons".
- `aicmp.group.*` — the interface's own comparison-group labels ("Possible difference —
  requires review", "Not comparable — comparison refused", etc.).

Stored evidence behind every statement: the contract's persisted `findings` counts, review
statuses, issue-group projection, `comparisons` summary, `analysis_coverage.chain_member` and
`analysis_coverage.opening_property` blocks, read through `retrieve_facts`. No statement rests
on OCR/raster text as authority, no count is changed, and no English sentence is stronger or
more certain than its Icelandic source.

## 7. Documentation updated

- `CHANGELOG.md`: new top section "EV-15B-4c ASSISTANT IN ENGLISH, PART 3 ...".
- `TESTING.md`: new bullet "EV-15B-4c assistant English part 3 ..." with the command, the
  101-case golden, the branch coverage, the both-orders requirement and 1,751 keys.
- `AGENTS.md`: one "Latest slice state" paragraph (EV-15B-4c); no history rewritten.
- `docs/deepseek/QUEUE.md`: EV-15B-4c status cell set to `AWAITING_REVIEW`.
- This report.

## 8. Version / schema changes and pinned tests

- `ASSISTANT_VERSION` unchanged at 1.4.0 (the phase orders no further bump).
- Catalogue: 85 new keys (60 findings + 25 comparisons); snapshot 1,666 -> 1,751.
- No schema, migration, `CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
  `INDEX_RULE_VERSION`, rule/skill version, fingerprint or stored-byte change.
- No pinned version test needed updating.

## 9. Observations and risks (outside the changed behaviour)

- `_review_status_is`, `_comparison_breakdown_text`, `_comparison_claim_qualifier` and
  `_scope_prefix` remain as Icelandic string helpers (kept for existing consumers and tests;
  the converted builders use the message variants).
- `_findings_summary` needed no sentence conversion (it only counts); `_comparison_summary`
  gained only `group_labels_en`.
- The Icelandic source text has several pre-existing singular/plural defects ("1 atriði eru",
  "1 samanburðir"). They are preserved byte for byte in Icelandic; English uses grammatical
  singular/plural variants where the count is known, which is a wording difference only and
  never changes a claim.
- The scope prefix is followed by a capital letter in findings answers and a lowercased first
  letter in comparison answers, exactly as before; the difference is in the source wording,
  not introduced here.
- `_review_status_answer` still receives an unused `label` argument from `answer_question`
  (pre-existing signature, left unchanged to avoid touching the caller table).
- `_issue_groups_facts` now also carries the group `summary`, which was absent before; it is
  additive and no answer or count uses it yet.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd`), no MAIN/PILOT data, no held-out
family (`case-USK23080234`), no real drawings, no network/provider/OCR call, no installer, no
`build_release.ps1`, no commit/push/tag. All test data was synthetic or temporary. The
held-out family was not opened. The next phase (EV-15B-4d) was not started.

VERDICT: PASS (self-acceptance only, not independent review).
