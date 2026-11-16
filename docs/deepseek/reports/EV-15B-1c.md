# EV-15B-1c — Remaining persisted-finding producers as bilingual messages

## 1. Phase and goal

Convert every remaining persisted-finding producer (opening schedule, foundation pads,
dimension chain, R-J7 chain member, V2 materialisation, the read-time issue-group and
drawing-set group text, and the stored type-level scope notes) to the EV-15B message
catalogue, keeping the Icelandic output byte-identical and adding an English
presentation of the same facts.

## 2. Files changed (and files deliberately left untouched)

Changed:

- `bim_review_engine/bim_engine/opening_schedule.py` — R-J3 summary, detail, reviewer
  action, uncertainty and the finding title now come from `cat_opening_schedule`; the
  rule-definition `title_is` stays the literal and is tied to the catalogue by a drift
  guard. Missing schedule identifiers use `gl.unknown`.
- `bim_review_engine/bim_engine/foundation_pads.py` — R-J2 summary, detail, action,
  uncertainty and finding title from `cat_foundation`; missing identifiers use
  `gl.unknown`.
- `bim_review_engine/bim_engine/dimension_chain.py` — R-J1 summary (including the
  conditional raster-authority sentence and its trailing space), detail (head, optional
  raster paragraph, tail), action, uncertainty and finding title from
  `cat_dimension_chain`; the segment list uses the language-aware `gl.list.and`.
- `bim_review_engine/bim_engine/dimension_chain_member.py` — R-J7 summary, detail,
  action, uncertainty and finding title from `cat_chain_member`; the anchor phrase
  (`ends` / `selected boundaries`) is a catalogue message. All advisory and
  "does not say which value is right" statements are preserved in English.
- `bim_review_engine/bim_engine/v2_finding_materialization.py` — the generic title
  fallback, the deterministic-native title and the appended type-level scope sentence
  are messages (`cat_v2_materialization`). The payload's own title/summary/detail/
  action/uncertainty text is still stored as received; when a base uncertainty exists
  it is embedded with `known(...)`.
- `bim_review_engine/bim_engine/bulk_review.py` — the group fallback title, the four
  subject-specific group summaries and the `subject_is` label now come from
  `cat_bulk_review`; the plural nouns are catalogue terms. The unused `_plural_is`
  helper was removed. No grouping logic, key or ordering changed.
- `bim_review_engine/bim_engine/drawing_set_review.py` — every category title,
  summary, checked sentence, resolve-with sentence and reason sentence is a message
  (`cat_drawing_set_review`); the reason map still serves key membership detection and
  the catalogue renders the text.
- `bim_review_engine/bim_engine/native_dimension_comparison.py` — the three stored
  `type_level_scope_note_is` strings are rendered from `nc.scope_note.*` and recorded
  with `Msg.icelandic()`; the Icelandic stored in `comparison_json` is byte-identical.
- `bim_review_engine/bim_engine/review_contract.py` — additive
  `type_level_scope_note_en` on the visual-finding projection and on the comparison
  projection, resolved from the message index (None when no message is stored). No
  stored field, key or count changed.
- `bim_review_engine/bim_engine/messages/` — new `cat_opening_schedule.py`,
  `cat_foundation.py`, `cat_dimension_chain.py`, `cat_chain_member.py`,
  `cat_bulk_review.py`, `cat_drawing_set_review.py`, `cat_v2_materialization.py`
  (108 keys); `cat_native_comparison.py` gains the three scope-note keys;
  `__init__.py` registers all seven modules statically.
- `bim_review_engine/tests/_ev15b1c_cases.py` (new) — 17 deterministic branch cases
  that call the real producers; `_ev15b1c_capture.py` (new, dev capture script);
  `test_ev15b1c_finding_text.py` (new, 47 tests);
  `test_ev15b1c_every_persisted_text_has_a_message.py` (new, 4-fixture sweep);
  `golden/ev15b1c_finding_text_is.json` (captured before conversion).
- `bim_review_engine/tests/golden/ev15b_catalogue_snapshot.json` — regenerated with
  `tools/ev15b_catalogue_snapshot.py --write` (187 → 295 keys; `--check` exit 0).
- `CHANGELOG.md`, `TESTING.md`, `AGENTS.md` (one note), `docs/deepseek/QUEUE.md`
  (status only).

Deliberately untouched: `constants.py` and every version string, the schema/store,
`findings.py`, `report_pdf.py`, `visual_reporting.py`, `findings_report.py`,
`review_assistant.py`, `visual_controller.py` and `visual_discovery.py` (provider/VLM
text), `skill_evidence.py`, the desktop/TypeScript and Rust code, `dist/`, installers,
existing acceptance files and `snapshots/`.

`skill_evidence.py` was examined because Grep finds `title_is` there. Its `title_is`
is the static skill-registry definition (`SKILL_EVIDENCE_VALIDATION`), not one of the
five persisted finding fields; it produces no finding. Nothing was converted there.

## 3. Behaviour

None in Icelandic: every produced string is byte-identical (17 branch goldens and the
523-finding census below). In English mode (`locale="en"`), findings from these
producers now render English next to the unchanged Icelandic, and the stored
type-level scope note is exposed as `type_level_scope_note_en` on findings and
comparisons. Nothing becomes stronger, weaker or more certain: every "not a confirmed
defect", "does not say which value is correct", "advisory", "requires review" and
"not proof that ..." statement is preserved. Provider/VLM and candidate payload text
is still Icelandic-only (its `*_en` stays null and it is counted in
`english_text.icelandic_only`).

The read-time group text of `bulk_review` and `drawing_set_review` now has catalogue
messages, but no consumer exposes an English sibling for those group strings in this
slice (there is no `*_en` field on the group projection); that wiring belongs to the
contract/desktop slices. The English wording exists and is tested.

## 4. Verified (command + result)

- `python -m pytest tests/test_ev15b1c_finding_text.py -q` → **42 passed** (then
  **47 passed** after the contract test was added). Covers: 17 pre-conversion goldens
  (R-J3 with/without schedule; R-J2 with/missing identifiers; R-J1 native/raster;
  R-J7 ends/selected anchor; three stored scope-note variants; four V2 branches —
  generic fallback, deterministic title, append with missing base, append with a
  known base; five issue-group subjects; every drawing-set category
  title/summary/checked/resolve and every reason key); an English render for every
  produced text; no Icelandic-only letters in the new English templates; a denial
  guard; a confirm/defect guard; four rule-title drift guards; the persisted
  `message_index` rows of an R-J7 finding; and the `type_level_scope_note_en`
  contract sibling.
- `python -m pytest tests/test_ev15b1c_every_persisted_text_has_a_message.py -q` →
  **4 passed**. Sweep fixtures and `english_text` coverage:
  - `test_core3a_cross_view`: findings 2, english_complete 2, english_partial 0,
    icelandic_only 0;
  - `test_core3b_cross_revision`: 3 / 3 / 0 / 0;
  - `test_generalization_4a_duplicate_submission`: 1 / 1 / 0 / 0;
  - `test_rules_phase3` (R-E1 + R-E2 on a synthetic 3-page set): 2 / 2 / 0 / 0.
  Every persisted `*_is` text of every run has a stored message with no
  `untranslated` fragment.
- EV-15B gate set (fresh process):
  `test_ev15b1c_finding_text`, `test_ev15b1c_every_persisted_text_has_a_message`,
  `test_ev15b1a_rule_text`, `test_ev15b1b_finding_text`,
  `test_ev15b0_native_comparison_text`, `test_ev15b0_catalogue_integrity`,
  `test_ev15b0_end_to_end`, `test_ev15b2_locale_plumbing` → **198 passed**, then a
  broader 15-file gate after the contract change → **300 passed**.
- Focused producer suites: `test_construction_review_7_dimension_chain`,
  `test_construction_review_8_foundation`,
  `test_construction_review_10_opening_schedule`, `test_dimension_chain_member`,
  `test_drawing_set_review` → **96 passed, 1 skipped**.
- Focused consumer suites: `test_bulk_review`, `test_offline_core1re`,
  `test_v2_comparison_pipeline`, `test_detection`, `test_rules_phase3` → **60
  passed**; `test_core3a_cross_view`, `test_core3b_cross_revision`,
  `test_generalization_4a_duplicate_submission`,
  `test_construction_review_9_issue_grouping`,
  `test_stage4b2_native_dimension_comparison`, `test_review_carry` → **126 passed**.
- Icelandic census: 13 focused test files, run in a fresh process in the worktree and
  in a disposable `git archive HEAD` copy under `%TEMP%\kilo\ev15b1c\before`, with
  `EV15B_TEXT_DUMP` and `python tools/ev15b_text_census_compare.py` →
  **findings before=523 after=523, distinct_before=140 distinct_after=140, CENSUS:
  0 differences**. By rule/category (before): R-A1 1, R-B1 1, R-D1 2, R-E1 39, R-E2 1,
  R-F1 1, R-H1 1, R-J1 3, R-J2 5, R-J3 8, R-T 374, conflicting_dimension 45,
  missing_or_unresolved_target 10, revision_dimension_change 32.
- `python tools/ev15b_catalogue_snapshot.py --check` → exit 0 (295 frozen keys).
- `git diff` on `constants.py`, `desktop/` and `src-tauri/` → empty; no rule/skill
  version, `RULE_SET_VERSION`, `INDEX_RULE_VERSION`, `CONTRACT_VERSION`,
  `REPORT_VERSION`, `ASSISTANT_VERSION`, schema or fingerprint change.

## 5. Not verified / limitations / assumptions

- Not verified: the native GUI, the installed 0.10.0/0.10.1 application, and the
  isolated full suite (the manual and the phase name focused files only).
- English wording is mine, not owner/reviewer-approved; the claim-bearing keys are
  listed in section 6.
- `CONTRACT_VERSION` was deliberately not bumped: the phase says 0 version changes and
  EV-15B-0's 1.69.0 already carries the bilingual `*_en` addition. The version comment
  and the report name the new additive field so the reviewer can decide whether a
  bump is required.
- The V2 append uses `known(base)`; if a candidate payload's base uncertainty is
  provider text, the English rendering embeds that Icelandic fragment and reports it
  as an `untranslated` gap. That is the designed honest gap, not a translation.
- The V2 append reproduces the former `.strip()` for all normal payloads; a payload
  with leading whitespace in its uncertainty could differ by that leading whitespace.
  No fixture or production producer emits such a value.
- The Icelandic strings deliberately left for later slices are the printed-text
  whitelists and regexes in the producers, docstrings, rule descriptions,
  evidence-ref notes and evaluation reasons (EV-15B-2/3 scope), and the provider/VLM
  output (never converted).
- `bulk_review` group text and `drawing_set_review` group text have messages but no
  contract `*_en` sibling yet; their English is not user-visible in this slice.

## 6. Engineering-claim audit (claim-bearing keys)

Every English template was written from its Icelandic source and keeps every negation,
limitation and advisory statement. Claim-bearing keys the reviewer should read first:

- Opening schedule (R-J3): `os.detail` (the mark or its registration may be missing; no
  design defect; no other meaning; no single physical door/window), `os.uncertainty`
  (the mark is interpreted as an opening type; the observation does not apply if the
  mark means something else), `os.action`.
- Foundation pads (R-J2): `fp.detail` (mechanical size inconsistency; no design defect;
  neither size declared correct; no physical foundation identified),
  `fp.uncertainty`, `fp.action`.
- Dimension chain (R-J1): `dc.detail.head` (chain links established without the printed
  values; the sum check follows), `dc.detail.raster` (raster authority is separate from
  native vector evidence), `dc.detail.tail` (no design defect; no position on which
  value is right), `dc.uncertainty`, `dc.action`.
- Chain member (R-J7): `cm.detail` (no statement which number is correct; no position on
  which value should change), `cm.uncertainty` (geometry from terminations; selected
  boundaries may be imprecise; not a confirmed design defect), `cm.action`.
- V2 materialisation: `v2m.scope_sentence` (defined type, not an individual unit;
  does not confirm a design defect; requires engineering review).
- Issue groups: `br.ambiguous`, `br.duplicate` (package observation, not a missing-
  document or wrong-design claim), `br.duplicate_submission` (one documentary item, not
  several engineering occurrences), `br.document_completeness` (documentary closing
  item, not an engineering defect, not confirmation that the reference is wrong).
- Drawing-set review: `dsr.summary.not_supplied`, `dsr.summary.outside`,
  `dsr.summary.target_resolution`, `dsr.summary.target_view` (not proof the view is
  missing), `dsr.summary.source_view` (open review questions), `dsr.summary.revision`,
  `dsr.summary.unresolved`, `dsr.checked.*` (no target chosen without evidence),
  `dsr.resolve.*`.
- Stored type-level notes: `nc.scope_note.cross_drawing`, `nc.scope_note.cross_view`,
  `nc.scope_note.cross_revision` (defined type, not a physical instance; a revision
  change can be intentional).

Each text rests on exactly the stored evidence the Icelandic text described (the same
candidate, comparison payload, evidence boxes and versions); the conversion adds no
claim, changes no decision, confidence, severity, group key or fingerprint, and
changes no stored Icelandic byte.

## 7. Documentation updated

- `CHANGELOG.md` — new section `## EV-15B-1c BILINGUAL ENGINE TEXT: REMAINING
  PERSISTED PRODUCERS …` above EV-16B-2.
- `TESTING.md` — new bullet `**EV-15B-1c remaining persisted producers (batch C):**`
  before the EV-15B-1b bullet.
- `AGENTS.md` — one successor note (3 lines) under "Latest slice state".
- `docs/deepseek/QUEUE.md` — status `READY` → `IN_PROGRESS` → `AWAITING_REVIEW`.

## 8. Version/schema changes and pinned tests updated

None: no `RULE_SET_VERSION`, rule/skill version, `INDEX_RULE_VERSION`,
`CONTRACT_VERSION`, `REPORT_VERSION`, `ASSISTANT_VERSION`, `CATALOG_VERSION`, schema or
fingerprint change. The additive contract field `type_level_scope_note_en` is exposed
under the existing 1.69.0 comment. Pinned artefact updated deliberately: the catalogue
snapshot (regenerated with the existing logged tool, never hand-edited, 187 → 295
keys). No pinned English-coverage count needed a change.

## 9. Observations and risks

- **Workspace hazard observed repeatedly.** The stale sibling
  `…\Formatting\Yfirferð teikninga númera sníða` (with `í`) sits beside the
  authoritative root `…\númera sniða`. Several shell invocations started in, or
  `Set-Location` resolved to, the stale copy: a `pytest` run first reported the test
  file "not found", and a later one ran against the wrong tree. All authoritative
  results in this report were produced after switching to the 8.3 short path
  `C:\Users\goe\Build\Formatting\YFIRFE~1` (confirmed by `Get-Location`), and the
  census/diff/goldens come from the authoritative tree. `cmd /c dir /x` lists three
  sibling variants (`YFIRFE~1`, `YFIRFE~2`, `YFIRFE~3`). I recommend archiving the
  stale siblings; this slice did not touch them.
- `drawing_set_review._REASON_IS` still maps technical keys to Icelandic strings; it
  is now used only for key membership detection, and the catalogue is the rendered
  source. A future cleanup could derive membership from `DSRM.DSR_REASON`, but that is
  outside this phase.
- Findings analysed before 0.10.1 have no `message_index` row and stay Icelandic in
  English mode (design consequence, unchanged).
- Read-time group text records messages in the process buffer; without a finding
  upsert they are not flushed. This is harmless and no English consumer exists yet.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd`), no held-out family, no
network or provider call, no OCR, no installer, no build, no install, no commit, no
push and no tag. No other queue entry was started.

VERDICT: PASS

self-acceptance only, not independent review
