# EV-15B-1b — Dimension-skill and property-consistency text as bilingual messages

## 1. Phase and goal

Convert the persisted finding text of `skill_dimension.build_dimension_candidate` (the base
candidate that `native_dimension_comparison._enrich_candidate` extends), `project_property_consistency.py`
and `opening_property_consistency.py` (R-J4) to the EV-15B message catalogue, keeping the Icelandic
output byte-identical and adding an English presentation of the same facts.

## 2. Files changed (and files deliberately left untouched)

Changed:

- `bim_review_engine/bim_engine/skill_dimension.py` — `build_dimension_candidate` now builds its
  summary, detail (specification and measured-span branches), reviewer action (base sentence plus
  the model/OCR/annotation suffix), uncertainty (authority prefix plus the shared tail) and title
  from `cat_skill_dimension`; the five printed property labels use the glossary, an unmapped
  property keeps its raw name, and a missing element mark uses `gl.unknown`.
- `bim_review_engine/bim_engine/project_property_consistency.py` — the three candidate builders
  (two-sheet property conflict, same-page conflict, minority printed project number) build all five
  fields from `cat_project_property`; `_property_label` returns a message and the renamed
  `_PROPERTY_LABELS` maps the two known property names to glossary terms (unknown names and the
  empty name keep the former behaviour).
- `bim_review_engine/bim_engine/opening_property_consistency.py` — `OpeningPropertyConsistency._candidate`
  builds title, summary, detail, reviewer action and uncertainty from `cat_opening_property`; the
  width/height and fabrication/hole labels are glossary terms.
- `bim_review_engine/bim_engine/messages/cat_skill_dimension.py` (new, 20 keys),
  `cat_project_property.py` (new, 24 keys), `cat_opening_property.py` (new, 5 keys).
- `bim_review_engine/bim_engine/messages/glossary.py` — 7 new terms: `gl.prop.height`,
  `gl.prop.marked_transverse_extent`, `gl.prop.level_elevation`, `gl.prop.concrete_cover`,
  `gl.property.generic`, `gl.basis.fabrication`, `gl.basis.hole`. The English of the two
  measurement-basis terms matches the module's own established vocabulary
  (`SMÍÐAMÁL|FABRICATION DIMENSION`, `GATMÁL|HOLE DIMENSION`, `opening_property_consistency.py:113-115`).
- `bim_review_engine/bim_engine/messages/__init__.py` — the three new catalogue modules are
  registered statically (a hard requirement of the frozen integrity test; no behaviour change).
- `bim_review_engine/tests/_ev15b1b_cases.py` (new) — 26 deterministic branch cases that call the
  real builders; `_ev15b1b_capture.py` (new, dev capture script);
  `tests/test_ev15b1b_finding_text.py` (new, 61 tests);
  `tests/golden/ev15b1b_finding_text_is.json` (new, captured before the producers were edited).
- `bim_review_engine/tests/golden/ev15b_catalogue_snapshot.json` — regenerated with
  `tools/ev15b_catalogue_snapshot.py --write` (131 → 187 keys; `--check` exit 0).
- `CHANGELOG.md`, `TESTING.md`, `AGENTS.md` (one note), `docs/deepseek/QUEUE.md` (status only).

Deliberately untouched: `constants.py` and every version string, `native_dimension_comparison.py`,
`findings.py`, `review_contract.py`, `report_pdf.py`, `review_assistant.py`, the schema/store, the
desktop/TypeScript and Rust code, `dist/`, installers, existing acceptance files and `snapshots/`.

## 3. Behaviour

None in Icelandic: every produced string is byte-identical (26 branch goldens and the census below).
In English mode (`locale="en"`) findings from these producers now render English next to the
unchanged Icelandic, and the base dimension-candidate summary that `_enrich_candidate` embeds with
`known(...)` resolves to a real message instead of an `untranslated` fragment. Nothing becomes
stronger, weaker or more certain: every model/OCR/annotation authority limitation, every "not a
confirmed …" / "does not confirm" and every "requires review" is preserved in English.

## 4. Verified (command → result)

- `python -m pytest tests/test_ev15b1b_finding_text.py -q` → **61 passed**. Covers: 26 pre-conversion
  goldens (13 `build_dimension_candidate` branches: five property labels plus the fallback, missing
  mark, native/model/OCR/annotation authority, specification, specification+model,
  specification+OCR, fractional delta; 8 project-property cases: level, concrete cover, unmapped
  property, no target, no delta, empty mark, same-page conflict, minority project number; 4 R-J4
  cases: width/height × fabrication/hole); an English render for every produced text; an
  Icelandic-letter guard on every new English template; a denial guard and a
  confirm/defect guard; the generic-property fallback literal; a drift guard that the R-J4 rule
  definition title equals the catalogue title; the `message_index` rows of a persisted candidate.
- The three named standard fixtures, via `Msg.untranslated_texts()` over the stored messages
  (`test_ev15b1b_finding_text.py`): `test_core3b_cross_revision` **12 texts / 12 messages / 0
  untranslated fragments**, `test_core3a_cross_view` **8 / 8 / 0**,
  `test_generalization_4a_duplicate_submission` **5 / 5 / 0**.
- EV-15B gate set: `python -m pytest tests/test_ev15b1b_finding_text.py
  tests/test_ev15b1a_rule_text.py tests/test_ev15b0_native_comparison_text.py
  tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b0_end_to_end.py
  tests/test_ev15b2_locale_plumbing.py -q` → **152 passed** (the two pinned EV-15B-0 coverage
  counts remain 3; no assertion was changed).
- Icelandic census: 16 focused files (every file that produces or asserts these findings plus the
  EV-15B-0/1a fixtures), each in a fresh process, `EV15B_TEXT_DUMP=<file>` before/after, then
  `python tools/ev15b_text_census_compare.py before after` →
  **findings before=281 after=281, distinct_before=184 distinct_after=184, CENSUS: 0 differences**
  (per rule: R-A1 52, R-B1 2, R-D1 62, R-E1 84, R-I1 3, R-J1 3, R-J2 6, R-J3 1, R-J4 4,
  conflicting_dimension 27, conflicting_explicit_property 1, conflicting_project_identity 1,
  dimension_conflict 3, revision_dimension_change 32). The "before" side was produced from a
  disposable `git archive HEAD` copy under `%TEMP%`, i.e. the committed pre-conversion producers.
- Focused suites (fresh process each, after the conversion; all green):
  `test_construction_review_3_project_property` 7, `test_construction_review_11_opening_property`
  11 passed + 1 skipped, `test_construction_review_12_opening_independence` 4,
  `test_core3a_cross_view` 9, `test_core3b_cross_revision` 39,
  `test_generalization_4a_duplicate_submission` 19, `test_offline_core1rd` 6,
  `test_phase8_engineering_skills` 28, `test_phase9_skill_router` 12, `test_review_carry` 27,
  `test_v2_corrective_e1_dimension_bridge` 40, `test_construction_review_7_dimension_chain` 17,
  `test_construction_review_8_foundation` 19, `test_construction_review_9_issue_grouping` 11,
  `test_detection` 15, `test_adaptive_analysis` 6, `test_rules_phase3` 22,
  `test_ev3c_chain_member_rule` 11, `test_visual_controller` 12,
  `test_post_install_presentation_truth` 3.
- `python tools/ev15b_catalogue_snapshot.py --check` → exit 0 (187 frozen keys, none changed or
  unlisted).
- `git diff --quiet` on `constants.py`, `native_dimension_comparison.py` and `desktop/` → unchanged;
  no rule/skill version, `RULE_SET_VERSION`, `INDEX_RULE_VERSION`, `CONTRACT_VERSION`,
  `REPORT_VERSION`, `ASSISTANT_VERSION`, schema or fingerprint change.

## 5. Not verified / limitations / assumptions

- Not verified: the native GUI, the installed 0.10.0/0.10.1 application, and the isolated full
  suite (the manual and the phase name focused files only; no full run was attempted).
- English wording is mine, not owner/reviewer-approved; the claim-bearing keys are listed in
  section 6 so they can be read in one place. The R-J4 title says "in two views" (Icelandic
  "sýnum"), not "instances", so the English does not imply a physical-instance claim.
- **A first census attempt was contaminated and is reported here for honesty.** The first "before"
  dump ran `test_construction_review_3/11/12` once as a combined command and then again in the
  per-file loop, so it held 7 duplicate rows from those three files and reported "7 baseline
  findings changed or missing, 0 new or changed". That comparison already proved no text changed
  (0 added); the clean comparison above was then produced from the `git archive HEAD` copy and is
  the figure the report uses. No test or product file was affected.
- Notes for a branch not reachable from any fixture: the empty property-name fallback renders
  `eiginleiki` / "property"; the literal is pinned directly in the test (no producer golden),
  because the former `property_name or "eiginleiki"` expression cannot be reached by a named
  property.
- The white list of Icelandic printed labels in `skill_dimension.py` (e.g. `Súlur`, `Veggir að
  utanverðu`) is drawing text matching, not finding text; it must stay Icelandic.

## 6. Engineering-claim audit (claim-bearing keys)

Every English template was written from its Icelandic source and keeps its negation and strength.
Claim-bearing keys (reviewer should read these first):

- Dimension conflict: `sk.uncertainty.model`, `sk.uncertainty.ocr`, `sk.uncertainty.annotation`,
  `sk.uncertainty.native`, `sk.uncertainty.tail`, `sk.evidence.model`, `sk.evidence.ocr`,
  `sk.evidence.annotation`, `sk.evidence.native`, `sk.action.specification`,
  `sk.action.measured`, `sk.action.suffix.model`, `sk.action.suffix.ocr`,
  `sk.action.suffix.annotation`.
- Project property: `pp.evidence`, `pp.uncertainty`, `pp.same_page.evidence`,
  `pp.same_page.uncertainty`, `pp.identity.evidence`, `pp.identity.where`,
  `pp.identity.uncertainty`.
- Opening property (R-J4): `op.detail` (all four denials kept: no design error, no statement of
  which measurement is right, no single physical opening, no confirmed type in the building),
  `op.uncertainty` (fabrication and hole dimensions are not compared with each other),
  `op.action`.

Each text still rests on exactly the stored evidence the Icelandic text described (the same
candidate, comparison payload, evidence boxes and versions); the conversion adds no claim and
changes no decision, confidence, severity, group key or fingerprint.

## 7. Documentation updated

- `CHANGELOG.md` — new section `## EV-15B-1b BILINGUAL ENGINE TEXT: DIMENSION AND PROPERTY TEXT …`.
- `TESTING.md` — new bullet `**EV-15B-1b dimension and property text (batch B):**` before the
  EV-15B-1a bullet.
- `AGENTS.md` — one successor note before "Documentation is a release gate".
- `docs/deepseek/QUEUE.md` — status `READY` → `IN_PROGRESS` → `AWAITING_REVIEW`.

## 8. Version/schema changes and pinned tests updated

None: no `RULE_SET_VERSION`, rule/skill version, `INDEX_RULE_VERSION`, `CONTRACT_VERSION`,
`REPORT_VERSION`, `ASSISTANT_VERSION`, `CATALOG_VERSION`, schema or fingerprint change; the
additive `message_index` table already exists from EV-15B-0. Pinned artefacts updated
deliberately: the catalogue snapshot (regenerated with the existing logged tool, never hand-edited,
131 → 187 keys). No pinned English-coverage count needed a change.

## 9. Observations and risks

- Icelandic strings deliberately left for a later slice (all are outside "persisted finding text"):
  `skill_dimension.py:176-177` accent-fold table, `:181-183` and `:548-549`
  docstrings, `:790-804` and `:984` printed-label whitelist, `:2944-2948` rule-definition
  title/description; `project_property_consistency.py:873-893` `_limitations()` coverage sentences;
  `opening_property_consistency.py:113-115` printed-word regexes, `:1477` docstring, `:1601-1611`
  `explanation_is` provenance/explanation, `:1621-1628` rule-definition title/description,
  `:1807-1810` / `:1825` / `:1839-1842` / `:1857` evidence-note locator labels. The evidence notes
  and coverage sentences belong to EV-15B-2 (computed-on-read labels); the rule definitions were
  excluded by EV-15B-1a's accepted precedent.
- `_enrich_candidate` still embeds the candidate uncertainty/summary through `known(...)`; that is
  the designed mechanism and it now resolves for these producers.
- Findings analysed before 0.10.1 have no `message_index` row and stay Icelandic in English mode
  (design consequence, unchanged).
- Workspace hazard observed twice, outside scope: the stale sibling directory
  `…\Formatting\Yfirferð teikninga númera sníða` (with "í") sits beside the authoritative root
  `…\númera sniða` and a shell session's working directory once resolved into the stale, nearly
  empty copy (a `git show` then reported "not a git repository"). All later commands were run after
  an explicit `Set-Location` to the path confirmed by `git rev-parse --show-toplevel`, and the diff,
  census and tests all come from the authoritative tree. Recommend the owner archive the stale
  siblings; this slice did not touch them.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd`), no held-out family, no network or provider
call, no OCR, no installer, no build, no install, no commit, no push and no tag. No other queue
entry was started.

VERDICT: PASS

self-acceptance only, not independent review
