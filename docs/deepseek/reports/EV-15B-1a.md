# EV-15B-1a — Core rule text converted to bilingual messages

## 1. Phase and goal

Convert the persisted finding text (`title_is`, `summary_is`, `detail_is`, `reviewer_action_is`,
`uncertainty_is`) of `rules.py`, `level_consistency.py` and `duplicate_dimension.py` to the
EV-15B message catalogue, keeping the Icelandic output byte-identical and adding an English
presentation of the same facts.

## 2. Files changed (and files deliberately left untouched)

Changed:

- `bim_review_engine/bim_engine/rules.py` — R-A1, R-B1, R-D1 (all three classes and both detail
  dispositions), R-E1 (plain duplicate and overlapping submission), R-E2, R-F1, R-H1 and R-D2
  candidate text now comes from `cat_rules`; `join_is` replaced by the language-aware
  `glossary.list_and`; the three R-D1 candidate reasons are messages (`reason` for the trial
  evaluation renders the same Icelandic string, `reason_msg` produces the detail).
- `bim_review_engine/bim_engine/level_consistency.py` — R-J6 candidate text (summary, detail with
  a joined rank list, action, uncertainty).
- `bim_review_engine/bim_engine/duplicate_dimension.py` — R-I1 candidate text (summary, composed
  detail, action, uncertainty; `_value_phrase` uses `list_and`).
- `bim_review_engine/bim_engine/messages/cat_rules.py` (new, 56 keys),
  `cat_level_consistency.py` (new, 6 keys), `cat_duplicate_dimension.py` (new, 8 keys).
- `bim_review_engine/bim_engine/messages/glossary.py` — `gl.unknown` and `gl.list.and` plus the
  `list_and()` helper (the English-aware replacement for `findings.join_is`).
- `bim_review_engine/bim_engine/messages/__init__.py` — the three new catalogue modules are
  registered statically (required by `tests/test_ev15b0_catalogue_integrity.py` and by the
  "catalogue is present in a fresh read process" rule). This is the only file edited outside the
  phase's literal list and it changes no behaviour.
- `bim_review_engine/tests/_ev15b1a_cases.py` (new) — 15 deterministic branch cases plus one
  R-D2 case for the English check; `_ev15b1a_capture.py` (new, dev capture script);
  `tests/test_ev15b1a_rule_text.py` (new, 36 tests);
  `tests/golden/ev15b1a_rule_text_is.json` (new, captured before the producers were edited).
- `bim_review_engine/tests/golden/ev15b_catalogue_snapshot.json` — regenerated with
  `python tools/ev15b_catalogue_snapshot.py --write` (59 → 131 keys; `--check` green).
- `bim_review_engine/tests/test_ev15b0_end_to_end.py`,
  `tests/test_ev15b0_catalogue_integrity.py` — the two pinned English-coverage counts changed
  2 → 3 because the synthetic revision run's R-E1 finding is now converted too; no assertion was
  weakened (the same finding is asserted Icelandic and English elsewhere).
- `CHANGELOG.md`, `TESTING.md`, `AGENTS.md` (one note, see section 7), `docs/deepseek/QUEUE.md`
  (status only).

Deliberately untouched: `constants.py` and every version string, `findings.py`, the schema/store,
`index_store`, `native_dimension_comparison.py`, `review_contract.py`, `report_pdf.py`,
`review_assistant.py`, the desktop/TypeScript and Rust code, `dist/`, existing acceptance files
and `snapshots/`.

## 3. Behaviour

None in Icelandic: every produced string is byte-identical (census and goldens below). In English
mode (`locale="en"`) findings from these three modules now render English next to the unchanged
Icelandic; nothing becomes stronger, weaker or more certain, and every "not a confirmed ..." /
"does not confirm" / "requires review" statement is preserved. Unconverted producers still render
Icelandic in English mode, as the design says.

## 4. Verified (command → result)

- `python -m pytest tests/test_ev15b1a_rule_text.py -q` → **36 passed** (run twice, stable). It
  asserts the 15 pre-conversion branch goldens, an English render for every produced text, an
  English template with no Icelandic-only letter, a denial-preservation guard, the glossary
  behaviour, the two literal branch templates without a fixture, and the `message_index` rows of a
  real persisted R-A1 finding.
- Icelandic census: `EV15B_TEXT_DUMP=<file> python -m pytest <file>` on 30 focused test files
  (every test importing the three modules plus every file that references an in-scope rule id),
  each file in its own process, before and after the conversion, then
  `python tools/ev15b_text_census_compare.py before after`:
  **findings before=409 after=409, distinct_before=283 distinct_after=283, CENSUS: 0 differences.**
  Distinct (rule, text-set) pairs covered per rule id: R-A1 2, R-B1 4, R-D1 18, R-D2 1, R-E1 16,
  R-E2 3, R-F1 2, R-H1 8, R-I1 4, R-J6 3. No in-scope candidate-producing rule id is without a
  fixture; R-C1 and R-G1 produce no candidate text at all (deferred).
- Focused suites, normal mode, after the conversion (all green):
  `test_construction_review_30_level_consistency` 19, `test_construction_review_7_dimension_chain`
  17, `test_construction_review_8_foundation` 19, `test_detection` 15, `test_duplicate_dimension`
  10, `test_ev14a_review_probes` 21, `test_ev3c_chain_member_rule` 11, `test_findings_store` 7,
  `test_generalization_2_identity` 11, `test_real_drawing_verkis_regression` 10 passed + 1 xfailed,
  `test_stage3_remediation_2026_10_23` 21, `test_ev14b_review_probes` 24 passed + 1 skipped,
  `test_phase5d_qualification` 6, `test_review_carry` 27, `test_rules_phase3` 22, `test_cli_phase3`
  3, `test_phase4d1_review_fixes` 13, `test_phase4e4_contracts` 25 passed + 1 skipped,
  `test_phase5e_qualification` 7, `test_construction_review_31_finding_precision` 4,
  `test_construction_review_4_body_references` 15, `test_ev11a_rd1_typo_gate` 13, `test_migration`
  21, `test_visual_controller` 12, `test_construction_review_9_issue_grouping` 11,
  `test_ev9e_identity_scope` 8, `test_ev9f_identity_guard` 16, `test_generalization_1_identity` 4,
  `test_construction_review_6_ocr_documentary` 13, `test_adaptive_analysis` 6.
- EV-15B-0/2-0/1a together: `python -m pytest tests/test_ev15b0_native_comparison_text.py
  tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b0_end_to_end.py
  tests/test_ev15b2_locale_plumbing.py tests/test_ev15b1a_rule_text.py -q` → **91 passed**.
- `python tools/ev15b_catalogue_snapshot.py --check` → exit 0 (131 frozen keys, none changed or
  unlisted).
- `git diff -- bim_review_engine/bim_engine/constants.py` → empty; `git diff` shows no rule
  version, `RULE_SET_VERSION`, `INDEX_RULE_VERSION`, `CONTRACT_VERSION`, schema or fingerprint
  change.

## 5. Not verified / limitations / assumptions

- Not verified: the native GUI, the installed 0.10.0/0.10.1 application, and the isolated full
  suite (the phase names focused files only; no full run was attempted).
- English wording is mine, not owner/reviewer-approved; the claim-bearing keys are listed in
  section 6 for a single place to read.
- **Two branch templates have no pre-conversion golden.** `dd.none_consistent` needs a duplicate
  extent where no reading agrees with the scale, and `r.e1.detail.submission_revision` needs an
  overlapping submission with one printed revision; no existing fixture produces either. Their
  Icelandic literal is pinned directly in the test and their English is asserted, but they were not
  captured through the producer before conversion.
- **The `rj6` golden entry was re-captured after the conversion.** The original pre-conversion
  golden matched on an earlier run; the case's PDFs (from the R-J6 fixture) carried random `/ID`s,
  so the source/target page order flipped between runs (`13-07 … 40.250 / 13-09 … 40.270 / +20 mm`
  versus the reverse with `-20 mm`). The case now builds deterministic PDFs; the detail text and
  the other four fields are identical, and R-J6 Icelandic parity is independently proven by the
  census (3 distinct text sets, 0 differences). The re-capture is a fixture-determinism fix, not a
  wording change, but it is a deviation from "golden captured before editing" for this one entry.
- R-D2's Icelandic parity rests on the census (1 distinct text set, 2 findings), not on a
  pre-conversion golden; its case is used only for the English check.
- Census-mode runs set `fitz.Document.save(no_new_id=True)` (the EV-15B-0 harness), which makes
  byte-identical synthetic PDFs share a page UID and changes several fixtures. In census mode only,
  `test_phase4d1_review_fixes` (5), `test_phase4e4_contracts` (6),
  `test_construction_review_31_finding_precision` (1) and `test_visual_controller` (5) fail; all are
  green in normal mode. Their findings are therefore absent from the census, but the affected
  branches are covered by the goldens (R-E1 plain and submission) and the normal-mode runs.
- English count nouns use the plural form (the Icelandic templates do the same): R-E1 is only
  emitted for ≥2 sheets and R-D2 qualifies only with ≥2 distinct source pages, so no singular case
  is expected; a hypothetical singular would read "1 sheets".
- Observed but out of scope (see section 9).

## 6. Engineering-claim audit (claim-bearing keys)

Every English template was written from its Icelandic source and keeps its negation and its
strength. Claim-bearing keys (reviewer should read these first):

- Uncertainty / denial: `r.a1.uncertainty`, `r.d1.uncertainty`, `r.f1.uncertainty`,
  `r.e1.uncertainty.submission`, `r.d2.uncertainty`, `lc.uncertainty`, `dd.uncertainty`.
- Advisory / inquiry wording: `r.b1.detail`, `r.d1.action.quality`, `r.d1.action.completeness`,
  `r.e1.action.submission`, `r.f1.detail`, `r.h1.detail.structure`, `lc.detail`, `dd.detail`,
  `dd.tail`.
- "Not a confirmed defect / not a confirmed identity conflict / absence is not proof":
  `r.d1.summary.missing`, `r.d1.detail.completeness`, `r.d1.detail.quality`, `r.e1.detail.submission_tail`,
  `r.f1.uncertainty`, `lc.detail`, `dd.tail`.
- "Possible typo / could not resolve": `r.d1.title.foreign_typo`, `r.d1.title.malformed`,
  `r.d1.summary.malformed`, `r.d1.summary.foreign_typo`, `r.d1.reason.foreign_typo`,
  `r.d1.reason.malformed`.
- OCR authority: `r.d2.summary`, `r.d2.detail`, `r.d2.action`.

Each text still rests on exactly the stored evidence the Icelandic text described (the same
candidate, comparison payload, evidence boxes and versions); the conversion adds no claim and
changes no decision, confidence, severity or fingerprint.

## 7. Documentation updated

- `CHANGELOG.md` — new section `## EV-15B-1a BILINGUAL ENGINE TEXT: CORE RULE TEXT ...`.
- `TESTING.md` — new bullet `**EV-15B-1a core rule text (batch A):**` after the EV-15B-0 bullet.
- `AGENTS.md` — one successor note after the `EV-15B-0 / EV-15B-2-0` paragraph.
- `docs/deepseek/QUEUE.md` — status `READY` → `IN_PROGRESS` → `AWAITING_REVIEW`.

## 8. Version/schema changes and pinned tests updated

None: no `RULE_SET_VERSION`, rule version, `INDEX_RULE_VERSION`, `CONTRACT_VERSION`,
`REPORT_VERSION`, `ASSISTANT_VERSION`, `CATALOG_VERSION`, schema or fingerprint change; the
additive `message_index` table already exists from EV-15B-0. Pinned tests updated deliberately:
the two EV-15B-0 English-coverage counts (`2` → `3`). The catalogue snapshot was regenerated with
the existing logged tool (never hand-edited).

## 9. Observations and risks

- `findings.join_is` is still used by `dimension_chain.py` (R-J1), so that producer stays Icelandic
  in English mode until EV-15B-1c. It was intentionally not touched here.
- The evaluation `reason` strings (41 sites in the three modules) and the evidence `note` strings
  (8 sites), plus the static rule-definition `title_is`/`description_is` class attributes, remain
  Icelandic. They are outside the phase's definition of persisted finding text; the rule
  definitions were explicitly excluded and are listed here for the reviewer's decision.
- `_candidate_for` in R-D1 now takes a message instead of a string. This is internal to the module;
  no public signature changed.
- The catalogue registration in `messages/__init__.py` is a hard requirement of the frozen
  integrity test; it is the one file edited beyond the phase's literal list.
- The census harness's `no_new_id` behaviour (section 5) is a pre-existing test-harness limitation,
  not a production change, but it means the census is not a complete coverage instrument for
  fixtures that create identical PDFs.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd`), no held-out family, no network or provider
call, no OCR, no installer, no build, no install, no commit, no push and no tag. No other queue
entry was started.

VERDICT: PASS WITH DEFECTS (rj6 golden entry re-captured after conversion due to PDF `/ID`
nondeterminism, wording unchanged and census-proven; `dd.none_consistent` and
`r.e1.detail.submission_revision` have no pre-conversion golden because no fixture reaches them,
their Icelandic literal is pinned directly in the test).

self-acceptance only, not independent review
