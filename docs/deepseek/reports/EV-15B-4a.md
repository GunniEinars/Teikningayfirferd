# EV-15B-4a — Assistant in English, part 1: English questions, the question catalogue and refusals

Date: 2026-11-16. Status: implemented in source, uncommitted, unreleased (for 0.10.1).
Scope: engine Python (`review_assistant.py`, one new catalogue module), the bridge
`review-assistant-info` command and the Rust shell call. No desktop TypeScript, contract,
schema, rule, report or production-data change. Answers to the factual questions remain
Icelandic: they are EV-15B-4b..4d.

## 1. Phase and goal

Make the assistant understand English questions in exactly the intents their Icelandic
counterparts reach, publish the question catalogue in English, and render the refusals,
clarifications and selected-record context rejections in the requested language, with
`answer_is`/`warnings_is` byte-identical to the pre-conversion output.

## 2. Files changed (and files deliberately left untouched)

Changed:

- `bim_review_engine/bim_engine/messages/cat_assistant_core.py` (new): 20 catalogue
  keys — the unsupported refusal, six clarification sentences, the ten context-rejection
  reason sentences, the rejection closing sentence, the info context note and the info
  grounding sentence. Icelandic copied character for character from the former strings.
- `bim_review_engine/bim_engine/messages/__init__.py`: imports and lists the new module.
- `bim_review_engine/bim_engine/review_assistant.py`:
  - `ASSISTANT_VERSION` 1.3.21 → 1.4.0 (the single bump for the assistant series).
  - `SUPPORTED_INTENTS`: every entry gained `question_en`/`description_en`;
    `_ENGLISH_QUESTIONS` is now derived from the tuple so the two cannot drift.
  - Every intent rule and its helpers gained English stems: `interpret_question`,
    `_context_target_from_question`, `_context_mode_from_question`,
    `_short_context_followup`, `_context_requested` (see the stem list in section 9).
  - The English existential "there" was removed from `_DEICTIC_RE` (Icelandic "þar"
    stays); English "this/that/these/those + drawing/sheet" now keeps the drawing
    path, like "þessi teikning".
  - `_unsupported_answer(locale)`, `_clarification_answer`, `_context_rejection_text`
    return catalogue messages; `assistant_info(locale)` returns the requested-language
    question/description catalogues and localises its note/grounding.
  - The payload gains `answer` and `warnings` next to `answer_is`/`warnings_is`, and
    finding items gain `title`/`summary`/`uncertainty` (via `_localise_item_texts`,
    English from the contract's `*_en` sibling when a stored English message exists,
    otherwise the Icelandic text is carried).
- `desktop/bridge/bim_bridge.py`: `review-assistant-info --locale is|en` (default `is`)
  passed to `assistant_info(locale)`.
- `desktop/src-tauri/src/commands.rs`: `review_assistant_info` passes
  `state.locale()` through `--locale`.
- `bim_review_engine/tests/_ev15b4a_cases.py`, `tests/_ev15b4a_capture.py` (new):
  deterministic fixtures and the pre-conversion capture.
- `bim_review_engine/tests/golden/ev15b4a_assistant_is.json` (new): 58 captured cases.
- `bim_review_engine/tests/test_ev15b4a_assistant_english.py` (new): 117 tests.
- `bim_review_engine/tests/golden/ev15b_catalogue_snapshot.json`: regenerated,
  1,483 → 1,503 keys.
- Pinned version tests only: `tests/test_wp6_review_assistant.py` (one literal
  1.3.21 → 1.4.0) and `desktop/scripts/assistant_contract_test.mjs` (same literal).
- Documentation: `CHANGELOG.md`, `TESTING.md`, `AGENTS.md` (one latest-slice paragraph),
  `docs/deepseek/QUEUE.md` (status cell), this report.

Deliberately untouched: the answer builders (`_overview_answer`, `_findings_answer`,
`_coverage_answer`, `_comparison_answer`, `_chain_member_answer`, `_by_id_answer`,
`_context_answer` and their texts), `report_pdf.py`, `review_contract.py`,
`analysis_coverage.py`, desktop TypeScript/types, schema, rules, `CONTRACT_VERSION`,
`REPORT_VERSION`, `RULE_SET_VERSION`, `INDEX_RULE_VERSION`, installed data, MAIN/PILOT data,
the held-out family, historical acceptance files and existing snapshots.

## 3. Behaviour

- An English question reaches the same intent as its Icelandic counterpart, whatever the
  interface locale; both languages are always accepted (question classification has no
  locale switch).
- An English question outside every rule is `unsupported` and refused like an Icelandic
  one (never mapped to a nearby intent); the refusal lists the supported questions in the
  requested language.
- Drawing/mark clarifications and all ten selected-record context-rejection sentences
  render in the requested language; the Icelandic `answer_is` text is unchanged.
- `assistant_info(locale="en")` returns English `question`/`description` (plus the
  `question_en`/`description_en` siblings in both languages) and English note/grounding;
  the Icelandic catalogue is unchanged. The bridge `review-assistant-info` accepts
  `--locale`, and the app passes the persisted interface language.
- The payload has `answer`/`warnings` next to `answer_is`/`warnings_is`; finding items
  have `title`/`summary`/`uncertainty`. In this slice the English `answer` is still the
  Icelandic text for the factual answers (declared gap until 4b..4d); refusals and
  clarifications are English.
- No new engineering claim, finding, comparison or stored text.

## 4. Verified (commands and measured results)

Run from the authoritative root (working dirs as shown):

- Pre-conversion capture: `cd bim_review_engine; python tests/_ev15b4a_capture.py` →
  `captured 58 cases`, no error case, 21,551-byte golden.
- Icelandic parity, all cases: script comparing `run_case(name)` to the golden →
  `differences: 0` (58/58). This is after the conversion.
- `python -m pytest tests/test_ev15b4a_assistant_english.py -q` → **117 passed**.
- `python -m pytest tests/test_wp6_review_assistant.py -q` → **54 passed**.
- `python -m pytest tests/test_core_ai_6_context_assistant.py -q` → **21 passed**.
- `python -m pytest tests/test_ev14b_review_probes.py -q` → **24 passed, 1 skipped**.
- `python -m pytest tests/test_ev15b0_catalogue_integrity.py -q` → **9 passed**
  (after `python tools/ev15b_catalogue_snapshot.py --write` → `wrote 1503 keys`;
  `--check` exit 0).
- `python -m pytest tests/test_ev15b2_locale_plumbing.py -q` → **7 passed**.
- Neighbouring assistant consumers: `tests/test_construction_review_4_body_references.py`,
  `_7_dimension_chain`, `_8_foundation`, `_9_issue_grouping`, `_10_opening_schedule`,
  `tests/test_post_install_presentation_truth.py`, `tests/test_generalization_4h_authority.py`
  → **84 passed, 1 skipped**.
- `tests/test_ev15b1c_finding_text.py` + `tests/test_ev15b2_text.py` +
  `tests/test_core_q7_comparison_relationship_truth.py` +
  `tests/test_ev14b_review_probes.py` in one run → **125 passed, 1 skipped**.
- `tests/test_ev15b0_end_to_end.py` + `tests/test_ev15b0_catalogue_integrity.py` +
  the new file → **129 passed**.
- Desktop: `npm run typecheck` exit 0; `npm run test:assistant` OK (18 families);
  `npm run test:assistant-context` OK; `npm run test:assistant-state` OK.
- Rust: `cargo test` → **192 unit + 3 integration passed, 0 failed, 1 ignored** (the same
  baseline as the EV-15B-2 acceptance; the four pre-existing dead-code warnings remain).

Not run: the full Python suite (forbidden by the manual); `.venv-ocr` isolated suite; native
GUI; any installer/build.

## 5. Not verified / limitations / assumptions

- **Answers are not English yet.** Only refusals, clarifications, context rejections and
  the info block are localised. `answer` therefore equals the Icelandic text for the 18
  factual answer intents in English mode; `warnings` is always the Icelandic list.
  `assistant_info(...)["answer_language"]` still says `"is"` (truthful for this slice).
  EV-15B-4b..4d must convert the answers and revisit that field.
- **Inline clarifications inside `answer_question` remain Icelandic** (selected-record
  not supplied, context kind mismatch, invalid context mode, a coverage question scoped
  to one drawing, the multi-match finding-number clarification). They are answer-assembly
  text, not the three named refusal helpers; declared gaps for 4b..4d.
- **Item English can fall back to Icelandic** when the contract finding has no stored
  English message (`title_en`/`summary_en`/`uncertainty_en` null), as designed in the
  payload rule; the number is not counted yet (4d's residual sweep).
- The three named existing test files were **not re-run on the pre-change tree** in this
  session (the tree holds no stash/worktree). The pre-change measurement is the captured
  Icelandic golden (58 cases) plus the fact that the only edit to those files is the
  pinned version literal; the after-run is green.
- No native check: the app is not built or installed here; the desktop still displays the
  Icelandic fields (EV-15B-5 consumes `answer`/`question_en`).
- Unknown locales fall back to Icelandic through `normalize_locale`.

## 6. Engineering-claim audit

The assistant is read-only over the review contract and makes no new engineering claim.

- `asst.unsupported` (and its English): refusal only ("cannot answer this question from
  verified data"); it asserts nothing about the drawings.
- `asst.ctx.reason.*` (10) + `asst.ctx.closing`: all state that a supplied context is not
  used (wrong project/run, unproven, invalid, stale, ambiguous) and that the assistant
  will not answer for the whole project instead. Every Icelandic "ekki" keeps a negation
  in English.
- `asst.info.context_note`: context is optional and used only after verification against
  project, run and contract (true; `validate_context` performs it).
- `asst.info.grounding`: the answer is computed from stored `review_contract` results and
  no network/model/artificial-intelligence request is made (true by code; the module has
  no provider or network import and `test_assistant_module_has_no_model_or_network_dependency`
  still passes).
- Clarification keys (`asst.clarify.*`) ask which drawing/identifier the user meant and
  quote only the supplied token; no source evidence is claimed.
- The question catalogue English describes the same supported question families; it adds
  no capability.

No English sentence is stronger or more certain than its Icelandic source. Claim-bearing
keys for reviewer reading: `asst.unsupported`, `asst.ctx.reason.*`, `asst.ctx.closing`,
`asst.info.context_note`, `asst.info.grounding`.

## 7. Documentation updated

- `CHANGELOG.md`: new top section "EV-15B-4a ASSISTANT IN ENGLISH, PART 1 ...".
- `TESTING.md`: new bullet "EV-15B-4a assistant English part 1 ..." with the command,
  the 58-case golden, the collision matrix and 1,503 keys.
- `AGENTS.md`: one "Latest slice state" paragraph (EV-15B-4a); no history rewritten.
- `docs/deepseek/QUEUE.md`: EV-15B-4a status cell set to `AWAITING_REVIEW`.
- This report.

## 8. Version / schema changes and pinned tests

- `ASSISTANT_VERSION` 1.4.0 (one minor bump, as the phase orders; later 4b..4d do not
  bump it).
- Catalogue: 20 new keys; snapshot 1,483 → 1,503.
- Pinned tests updated deliberately: `tests/test_wp6_review_assistant.py`
  (`info["version"] == "1.4.0"`), `desktop/scripts/assistant_contract_test.mjs`
  (`ASSISTANT_VERSION = "1.4.0"`).
- No schema, migration, `CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
  `INDEX_RULE_VERSION`, rule/skill version, fingerprint or stored-byte change.
- `ASSISTANT_CONTEXT_VERSION` 1.0.0 unchanged (the context contract shape is unchanged).

## 9. English stems added, per intent (for reviewer reading)

- `overview.summary`: "what did the review show", "review summary", "review overview"
  (existing "what did the review find", "what was found", "overview", "summary", "how did
  the review go", "review result").
- `findings.count`: "number of", "count of" with "finding/observation/issue" (existing
  "how many").
- `comparisons.count`: "number of", "count of" with "comparison".
- `findings.pending`: "remains to be reviewed", "remain to be reviewed", "to be reviewed",
  "what is still open", and "still open/still pending" with a finding noun (existing
  "left to review", "pending", "unreviewed", "not yet reviewed").
- `findings.rejected`: "declined", "dismissed". `findings.accepted`: "accept", "approve".
- `findings.for_drawing`: relation stems "about drawing", "regarding", "belong", "linked",
  "tied to" and drawing/sheet nouns (existing "relate/related", "for/on drawing").
- `drawings.unresolved`: "missing", "outstanding", "incomplete", "open items",
  "still open" with drawing/sheet (existing "unresolved", "open questions").
- `comparisons.list`: singular/plural "comparison(s)", "show", "give", "tell" with
  "which/what/list" (existing "compared", "which dimensions").
- `comparisons.different`: "deviat*", "disagree", "inconsisten*", "not equal",
  "not the same".
- `comparisons.equal`: "agree", "identical", "same" with comparison/value/measurement
  nouns.
- `coverage.limitations`: "not checked", "not examined", "not confirm", "unchecked",
  "unverified" (existing "could not review", "limitation").
- `coverage.why_not_compared`: "what reason", "for what reason" with a comparison word.
- `coverage.ocr`: unchanged ("ocr"). `coverage.vlm`: "vision language", "visual language",
  "multimodal", "local model" (existing "vlm", "vision model", "visual model").
- `findings.chain_member`: "chain-member", "member dimension", and "member" with
  "chain/overall/contradict" (existing "r-j7", "rj7", "chain member").
- `findings.by_id`: unchanged regex ("finding N" already English); extra `*_is` item
  English is the payload rule, not an intent.
- `findings.list`: "issue", "remark", "show", "tell" (existing "finding/observation",
  "which/what/list").
- Record-relative intents: English stems for evidence ("source(s)", "documentation",
  "provenance", "what data"), open ("display", "navigate", "jump to", "go to"),
  admission ("reject", "accept", "approve", "declin*", "what reason", "for what reason"),
  status ("flagged", "marked", "advisory"), drawings ("sheet(s)"), and short follow-ups
  ("what data", "which sources", "current status", "review status", "what is it",
  "tell me more"). The deictic vocabulary gained "issue"/"remark" as record nouns and
  lost only English "there".

No intent was left ambiguous in English; every published intent and three natural English
phrasings per intent are asserted in the collision matrix. Two behaviours to be aware of
(not defects): "how many findings are pending?" is a count (the Icelandic word order has
the same rule precedence), and "which drawings are missing?" reaches
`drawings.unresolved`, mirroring the existing Icelandic "Hvaða teikningar vantar?".

## 10. Observations and risks (outside the changed behaviour)

- The existential-"there" collision was a real pre-existing mapping defect for English
  ("how many findings are there?" became `context.record`); fixed here and covered by a
  regression test. Removing "there" also removes English "what is there on this drawing?"
  from the deictic path; that phrasing now needs an explicit finding/comparison noun.
- The new coverage stems "not confirm", "unchecked" and "unverified" are broad: an
  English question such as "was the finding not confirmed?" is answered as a coverage
  limitation, which matches the intent's description ("what was not confirmed") but is a
  judgement call the reviewer may narrow.
- `answer_language` staying `"is"` is deliberate for 4a; 4b..4d must move it when answers
  become English, or the field will understate the capability.
- The info payload's `language` now follows the requested locale, while `answer_language`
  stays `"is"`; the desktop types do not model either field's new value (it reads
  `intents`/`examples` only), so no TS change was needed.
- `Msg.icelandic()` records the refusal/clarification messages in the process registry;
  assistant processes are read-only, so no `message_index` row can be written by a chat
  (the flush only happens inside a finding/plan write transaction).
- The EV-15B-2 report's note about a historical whole-file documentation write is
  respected: this slice's documentation edits used anchored edits; the CHANGELOG rewrite
  was read-modify-write and the file was verified intact afterwards (10,852 lines,
  823,972 bytes, all three top sections present).

## 11. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd`), no MAIN/PILOT data, no held-out
family (`case-USK23080234`), no real drawings, no network/provider/OCR call, no installer,
no `build_release.ps1`, no commit/push/tag. All test data was synthetic or temporary. The
held-out family was not opened. The next phase (EV-15B-4b) was not started.

VERDICT: PASS (self-acceptance only, not independent review).
