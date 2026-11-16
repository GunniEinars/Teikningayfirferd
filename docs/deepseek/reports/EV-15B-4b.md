# EV-15B-4b — Assistant in English, part 2: overview and coverage answers

Date: 2026-11-16. Status: implemented in source, uncommitted, unreleased (for 0.10.1).
Scope: engine Python only (`review_assistant.py`, `messages/core.py`, two new catalogue
modules, tests). No desktop TypeScript, Rust, bridge, contract, schema, rule, report or
production-data change. `ASSISTANT_VERSION` stays 1.4.0 (the one bump is EV-15B-4a).

## 1. Phase and goal

Make the assistant's two longest and most claim-bearing answers — the review overview and
the coverage/limitation family — render in the requested language while the Icelandic
payload stays byte-identical, converting `_overview_answer`, `_coverage_answer`, their
helpers and the `_coverage_facts` text they consume.

## 2. Files changed (and files deliberately left untouched)

Changed:

- `bim_review_engine/bim_engine/messages/cat_assistant_overview.py` (new, 53 keys): the
  overview sentences (findings/comparisons totals, issue groups, the coverage line, the
  grid/chain/foundation/opening/property/level blocks, the engineering-gap line and the
  closing caveats), the scope prefix, the payload warnings, the comparison breakdown and
  the comparison claim qualifier. Icelandic copied character for character from the former
  f-strings; optional fragments keep their own leading space exactly like the f-strings.
- `bim_review_engine/bim_engine/messages/cat_assistant_coverage.py` (new, 110 keys):
  coverage status labels, local-VLM status labels, the page phrase, every `coverage.ocr`,
  `coverage.vlm`, `coverage.why_not_compared` and `coverage.limitations` sentence, the
  engineering-gap labels and the source-freshness suffix.
- `bim_review_engine/bim_engine/messages/core.py`: a small `locale_pair(is_text, en_text)`
  message for a contract-supplied `*_is`/`*_en` pair (each side renders as given; never
  persisted by the assistant). Exported through `messages/__init__.py`; both new catalogue
  modules are registered there.
- `bim_review_engine/bim_engine/review_assistant.py`:
  - Imports the two catalogues and `known`/`locale_pair`.
  - Adds message builders `_coverage_label_msg`, `_coverage_pages_phrase_msg`,
    `_vlm_status_label_msg`, `_scope_prefix_msg`, `_scope_warnings_msg`,
    `_comparison_breakdown_msg`, `_comparison_claim_qualifier_msg`,
    `_engineering_gap_msg`, `_freshness_suffix_msg`. The existing `str` helpers are kept
    and now delegate to them (external tests and the not-yet-converted answers keep their
    exact signatures).
  - Rewrites `_overview_answer` and `_coverage_answer` to build a message tree and return
    `(Msg, warnings)`; `_coverage_answer` preserves the former missing space in the
    "OCR required, none completed" sentence (a captured quirk) so Icelandic is unchanged.
  - `_coverage_facts` carries `local_vlm.note_en`; the unavailable-VLM branch renders the
    pair when both sides exist, so the real contract's not-run note is English.
  - `answer_question` writes `warnings_is`/`warnings` from the warning messages and, when
    the branch returned a `Msg`, sets `answer_is` from `icelandic()` and `answer` from
    `render(locale)`; all other branches still use the old string path and `finish()`.
  - Removes the now-unused module-level `_COVERAGE_STATUS_LABELS` (the catalogue is the
    source; `_VLM_STATUS_LABELS` stays because `_coverage_facts` still exposes its string
    label in `facts`).
- `bim_review_engine/tests/_ev15b4b_cases.py` + `_ev15b4b_capture.py` (new): 127
  deterministic cases (direct branch builders plus the published questions on the
  EV-15B-4a, WP6 and CORE-AI-6 fixtures) and the pre-conversion capture.
- `bim_review_engine/tests/golden/ev15b4b_assistant_is.json` (new): the 127-case
  pre-conversion Icelandic golden.
- `bim_review_engine/tests/test_ev15b4b_assistant_english.py` (new): 258 tests (parity,
  English, wiring, version).
- `bim_review_engine/tests/_ev15b4a_cases.py`: the shared fixture's `local_vlm` block gained
  the contract's `note_en` sibling (no answer text changes).
- `bim_review_engine/tests/golden/ev15b_catalogue_snapshot.json`: regenerated with the
  logged tool, 1,503 -> 1,666 keys.
- Documentation: `CHANGELOG.md`, `TESTING.md`, `AGENTS.md` (one latest-slice paragraph),
  `docs/deepseek/QUEUE.md` (status cell), this report.

Deliberately untouched: the other answer builders (`_findings_answer`,
`_pending_answer`, `_review_status_answer`, `_drawing_findings_answer`,
`_unresolved_answer`, `_comparison_answer`, `_chain_member_answer`, `_by_id_answer`,
`_context_answer`), the inline clarifications in `answer_question`, `report_pdf.py`,
`review_contract.py`, `analysis_coverage.py`, desktop TypeScript/types, the bridge, Rust,
schema, rules, `CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
`INDEX_RULE_VERSION`, installed data, MAIN/PILOT data, the held-out family, historical
acceptance files and existing snapshots.

## 3. Behaviour

- `overview.summary`, `coverage.ocr`, `coverage.vlm`, `coverage.why_not_compared` and
  `coverage.limitations` now return the requested-language `answer` (and English
  `warnings`) next to the unchanged `answer_is`/`warnings_is`. For `locale="is"` the two
  are identical.
- Every overview and coverage sentence keeps the same claim strength in English: coverage
  not being full is stated, a type-level comparison is not a physical instance, an
  investigative observation is not a confirmed defect, a missing finding is not proof of a
  clean set, OCR text alone is not engineering proof, the local VLM is advisory with no
  engineering authority, and the legacy page-coverage phrase still says reading coverage
  was not evaluated.
- The local-VLM not-run note uses the contract's `note_en` when present; a contract built
  before that sibling existed carries its Icelandic note (declared gap, see section 5).
- No new engineering claim, finding, comparison, stored text or schema row.

## 4. Verified (commands and measured results)

Run from the authoritative root unless shown; no full-suite run.

- Pre-conversion capture (before editing): `cd bim_review_engine; python
  tests/_ev15b4b_capture.py` -> `captured 127 cases`, no error case.
- Post-conversion parity: a script comparing `run_case(name)` to the golden for all 127
  cases -> **0 differences**. Includes every overview branch, all 12 coverage labels plus
  an unknown state, normal and legacy page phrases, all three scope warnings, three
  freshness states, all gap labels and both fallbacks, the comparison breakdown
  (default/include-zero/empty) and all four qualifier branches, every OCR branch (none,
  prior annotations, required-with-none-completed, one, many, regions, 0/1/many
  annotations, documentary-qualified), every VLM branch (unavailable with/without note,
  not-applicable, failed, not-used, used with zero admitted, used with admitted, not
  completed), every why-not-compared branch (no status, not completed, none found, pairs,
  cross-view, cross-revision, grid admitted/unadmitted, ineligible pairs, OCR, refusal
  counts, alternative reading, gap, freshness) and every limitation branch (alternative
  1/many, failed 1/many, ambiguous 1/many, unresolved 1/many, identity-low with/without
  text, OCR pages, OCR annotations 1/many, documentary, documentary-qualified, native
  not-completed/none/refused 1/many, opening property with/without basis, questions 1/many,
  VLM used/not used, gap, both closings, freshness), plus the published questions on the
  EV-15B-4a, WP6 and CORE-AI-6 fixtures.
- One golden entry was corrected before comparison: `vlm_not_applicable` had an
  inconsistent fixture label (`status="not_applicable"` with the default
  `status_label="ekki keyrt"`); the fixture now carries the label `_coverage_facts`
  actually derives for that status (`ekki viðeigandi`) and the golden entry was updated to
  the pre-conversion output of the corrected fixture. No production text is affected (real
  facts derive the label from the same status).
- `python -m pytest tests/test_ev15b4b_assistant_english.py -q` -> **258 passed, 4 skipped**
  (the skips are cases that produce no text).
- `python -m pytest tests/test_ev15b4a_assistant_english.py -q` -> **117 passed** (the
  4a 58-case golden and catalogue remain green).
- `python -m pytest tests/test_wp6_review_assistant.py -q` -> **54 passed**.
- `python -m pytest tests/test_core_ai_6_context_assistant.py -q` -> **21 passed**.
- `python -m pytest tests/test_ev14b_review_probes.py -q` -> **24 passed, 1 skipped**.
- `python -m pytest tests/test_generalization_4h_authority.py
  tests/test_post_install_presentation_truth.py -q` -> **8 passed** (the direct
  `_comparison_claim_qualifier` and `_coverage_pages_phrase` consumers).
- `python -m pytest tests/test_ev15b1c_finding_text.py tests/test_ev15b2_text.py
  tests/test_core_q7_comparison_relationship_truth.py -q` -> **101 passed**.
- `python -m pytest tests/test_construction_review_4_body_references.py
  tests/test_construction_review_7_dimension_chain.py
  tests/test_construction_review_8_foundation.py
  tests/test_construction_review_9_issue_grouping.py
  tests/test_construction_review_10_opening_schedule.py -q` -> **76 passed, 1 skipped**.
- `python -m pytest tests/test_ev15b0_catalogue_integrity.py
  tests/test_ev15b0_native_comparison_text.py tests/test_ev15b2_text.py -q` -> **87
  passed**; `python tools/ev15b_catalogue_snapshot.py --write` -> `wrote 1666 keys`;
  `--check` -> exit 0.
- `python -m pytest tests/test_ev15b0_end_to_end.py -q` -> **3 passed**.
- `python -m pytest tests/test_ev15b2_locale_plumbing.py -q` -> **7 passed**.
- Real synthetic contract (the EV-15B-0 end-to-end detection run, built with
  `locale="en"`, disposable `%TEMP%` directory): all five wired intents answered,
  non-empty, **5/5 free of Icelandic-only letters**, `answer != answer_is`, 0 warnings.
- Desktop consumers unchanged: `cd desktop; npm run test:assistant` -> OK (18 families);
  `npm run test:assistant-context` -> OK.

Not run: the full Python suite (forbidden by the manual); the `.venv-ocr` isolated suite;
native GUI; any installer/build; Rust (no Rust file changed).

## 5. Not verified / limitations / assumptions

- **Contract-supplied limitation text.** `_coverage_facts` still passes the contract's
  `analysis_coverage.limitations` through unchanged (they are computed on read in the
  contract's locale, EV-15B-2). `identity_coverage.limitation` is embedded with `known()`:
  when the contract was built in Icelandic and only English is requested, the English
  answer carries that one Icelandic sentence (declared gap; it is the same text the old
  answer carried). It is not counted in the payload; EV-15B-4d's residual sweep can count
  remaining Icelandic fragments.
- **VLM note without `note_en`.** A contract that predates the `note_en` sibling (or a
  synthetic fixture) still returns its stored `note_is` in both languages. The live
  contract's not-run projection carries both sides, which the pair renders.
- **Not converted in this slice.** Inline clarifications in `answer_question` (selected
  record not supplied, context kind/mode mismatch, a coverage question scoped to one
  drawing, the multi-match finding-number clarification) and the other eight answer
  builders remain Icelandic in `answer`. They are EV-15B-4c/4d.
- **Raw codes.** An unknown coverage/VLM state is a language-neutral code and is shown
  unchanged in both languages.
- No native check: the app is not built or installed here; EV-15B-5 displays `answer`.

## 6. Engineering-claim audit

The assistant is read-only over the review contract and makes no new engineering claim.
English is a presentation of the same stored facts and keeps every negation and hedge.

Claim-bearing keys for reviewer reading:

- Overview: `aov.total.*`, `aov.groups`, `aov.compiled`, `aov.comparisons.*`,
  `aov.coverage.line`, `aov.grid.*` (the correspondence "does not require equal measured
  values" and "others are not compared"), `aov.chain.*` (the chain links are confirmed
  without printed values; raster chains are indications, not confirmation),
  `aov.foundation*` (pairing is not equal printed values and does not assert the same
  physical foundation), `aov.opening*`, `aov.property.*` (same), `aov.level*` (a numerical
  ordering connection, not an independently identified level or revision order),
  `aov.gap*`, `aov.caveat.*` (no comparisons / no equal comparisons / coverage not full /
  absence of findings is not proof), `aov.warn.*` (stale source, unverified source,
  non-final run).
- Coverage: `acov.label.*`, `acov.pages.*` (the legacy "reading coverage not evaluated"
  honesty), `acov.ocr.*` (OCR alone is not engineering proof; documentary OCR is advisory
  and confirms neither an error nor a missing drawing), `acov.vlm.*` (advisory, no
  engineering authority; not-applicable/failed/not-used are never "used"),
  `acov.wnc.*` (reasons come from recorded coverage; grid correspondence does not require
  equal values; OCR text alone is advisory), `acov.lim.*` (every limitation, the opening
  property basis refusal, the closing "results cover only the comparisons made" / "absence
  of findings is not proof"), `acov.gap.*`, `acov.fresh.*`.

Stored evidence behind every statement: the contract's persisted `analysis_coverage`,
findings, comparisons and `native_dimension_comparison` blocks, read through
`retrieve_facts`. No statement rests on OCR/raster text as authority, no count is changed,
and no English sentence is stronger or more certain than its Icelandic source.

## 7. Documentation updated

- `CHANGELOG.md`: new top section "EV-15B-4b ASSISTANT IN ENGLISH, PART 2 ...".
- `TESTING.md`: new bullet "EV-15B-4b assistant English part 2 ..." with the command, the
  127-case golden, the branch coverage and 1,666 keys.
- `AGENTS.md`: one "Latest slice state" paragraph (EV-15B-4b); no history rewritten.
- `docs/deepseek/QUEUE.md`: EV-15B-4b status cell set to `AWAITING_REVIEW`.
- This report.

## 8. Version / schema changes and pinned tests

- `ASSISTANT_VERSION` unchanged at 1.4.0 (the phase orders no further bump).
- Catalogue: 163 new keys (53 overview + 110 coverage); snapshot 1,503 -> 1,666.
- `messages/core.py` gains `locale_pair` (no key; no registry change beyond the catalogues).
- No schema, migration, `CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
  `INDEX_RULE_VERSION`, rule/skill version, fingerprint or stored-byte change.
- No pinned version test needed updating.

## 9. Observations and risks (outside the changed behaviour)

- The `_coverage_facts` `vlm.status_label` string field remains Icelandic for consumers of
  `facts`; the answer now derives its label from the same status through the catalogue.
  Real facts always derive the label from that status, so no production text changes; an
  artificially inconsistent facts dict would differ (only the test fixture did, and it was
  corrected).
- `locale_pair` is a general mechanism for contract `*_is`/`*_en` pairs. It is used only
  for the VLM note here; later slices may reuse it for other pairs that are stored but
  whose message is not registered in the assistant process.
- The `answer` for non-wired intents is still Icelandic while `warnings` may be English
  (the warning helper is shared). The desktop will show `answer ?? answer_is` in
  EV-15B-5 after 4c/4d; until then the mixed payload is not displayed by the current
  desktop code.
- A contract limitation sentence is carried with `known()`; if a future producer registers
  its message in-process, the English improves automatically without touching the
  assistant.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd`), no MAIN/PILOT data, no held-out
family (`case-USK23080234`), no real drawings, no network/provider/OCR call, no installer,
no `build_release.ps1`, no commit/push/tag. All test data was synthetic or temporary. The
held-out family was not opened. The next phase (EV-15B-4c) was not started.

VERDICT: PASS (self-acceptance only, not independent review).
