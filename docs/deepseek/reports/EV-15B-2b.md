# EV-15B-2b — Adaptive-control coverage sentences in English, and the "segment dimension" term

Date: 2026-11-16. Status: implemented in source, uncommitted, unreleased (for 0.10.1).
Engine Python only; the bridge, Rust and desktop TypeScript were not touched.

## 1. Phase and goal

Make every coverage sentence an adaptive plan reaches the contract in English
(stored plan limitations, the two computed plan-limitation sentences, and the two
adaptive-control failure limitations) and make the English chain-member term say
"segment dimension", with Icelandic byte-identical and no version or schema change.

## 2. Files changed (path + reason) and files deliberately left untouched

Changed:

- `bim_review_engine/bim_engine/messages/cat_adaptive.py` (new) — 8 catalogue keys:
  the four stored plan limitations (`ad.plan.raster`, `ad.plan.unassociated`,
  `ad.plan.unknown_discipline`, `ad.plan.unsupported`), the two computed contract
  sentences (`ad.summary.plan`, `ad.summary.duplicate`) and the two failure
  limitations (`ad.fail.plan`, `ad.fail.outcome`). Icelandic is the former
  f-string verbatim.
- `bim_review_engine/bim_engine/messages/__init__.py` — statically imports and lists
  `cat_adaptive` (the integrity test requires this).
- `bim_review_engine/bim_engine/adaptive_analysis.py` — `_plan_limitations` builds the
  four stored sentences from the catalogue with `Msg.icelandic()`; `record_adaptive_plan`
  flushes the registered messages into `message_index` inside an append-only write
  after the plan event, so a plan written by 0.10.1 has English even when the run
  produced no findings; `plan_limitations_for_contract(plan, locale="is",
  english_resolver=None)` renders the two computed sentences in `locale` and resolves
  the stored sentences for English (process registry, then `message_index`), falling
  back to the stored Icelandic text and never guessing. The stored plan JSON is
  unchanged (`to_dict()` untouched, so the plan fingerprint is unchanged).
- `bim_review_engine/bim_engine/detection.py` — the two adaptive-control failure
  limitations (planning failed `~316`; outcome recording failed `~507`) are catalogue
  messages rendered with `.icelandic()`; the exception class name stays a pass-through
  technical token.
- `bim_review_engine/bim_engine/review_contract.py` — `build_review_contract` passes its
  `locale` and its `EnglishResolver` to `plan_limitations_for_contract` (the one call
  site at ~4676); no other contract field or count changed.
- `bim_review_engine/bim_engine/messages/cat_coverage.py` — English only:
  `cov.chain_member.examined` "a single partial dimension" -> "a single segment
  dimension"; `cov.chain_member.advisory` "partial dimension(s)" / "other partial
  dimensions" -> "segment dimension(s)" / "other segment dimensions". Both Icelandic
  templates are untouched.
- `bim_review_engine/bim_engine/messages/glossary.py` — new term
  `gl.segment_dimension` (`hlutmál` / `segment dimension`).
- `bim_review_engine/tests/_ev15b2b_cases.py`, `_ev15b2b_capture.py`,
  `golden/ev15b2b_text_is.json`, `tests/test_ev15b2b_adaptive_text.py` — 11 branch
  cases (every `_plan_limitations` branch, the computed sentences with/without stored
  limitations and with no plan, and two real analysed runs carrying a persisted plan)
  captured BEFORE the conversion, plus 12 English/persistence tests (23 total).
- `bim_review_engine/tests/golden/ev15b_catalogue_snapshot.json` — regenerated with
  `tools/ev15b_catalogue_snapshot.py --write` (396 -> 405 keys; no pre-existing entry's
  template hash or placeholder set changed).
- `CHANGELOG.md`, `TESTING.md`, `AGENTS.md` (one paragraph), `docs/deepseek/QUEUE.md`
  (status), this report.

Deliberately untouched: `bim_review_engine/bim_engine/analysis_coverage.py` (it already
takes `locale`; its call sites are unchanged), every rule module, `constants.py`, the
schema and stores, the bridge, Rust, desktop TypeScript/i18n, `report_pdf.py`,
`review_assistant.py`, `dist/`, installers, existing acceptance files and `snapshots/`.

## 3. Behaviour

- Icelandic: none. All 11 pre-conversion goldens are byte-identical, including the two
  EV-15B-2 contract fixtures that carry a detected plan and the full plan path; every
  pre-existing catalogue template hash and placeholder set is unchanged. The stored
  plan JSON, its fingerprint, findings, counts and comparisons are unchanged.
- English (`locale="en"` on `build_review_contract`): `analysis_coverage.limitations`
  no longer contains an adaptive-control sentence in Icelandic for a plan written by
  0.10.1. The computed "Adaptive control: ..." and duplicate-dimension sentences render
  directly; the stored plan sentences resolve from `message_index` (proven in a fresh
  process). A plan written before 0.10.1 has no row and keeps the stored Icelandic
  sentence — no translation is fabricated. The "segment dimension" term is consistent
  between the R-J1/R-J7 finding text and the coverage sentence.
- No UI change: the desktop still shows the Icelandic fields until EV-15B-5.

## 4. Verified (command + result)

All Python runs used the authoritative root through the 8.3 short path
`C:\Users\goe\Build\Formatting\YFIRFE~1` (`git rev-parse --show-toplevel` resolves to
`…\Yfirferð teikninga númera sniða`), from `bim_review_engine`.

- `python tests\_ev15b2b_capture.py` — 11 cases captured before the conversion.
- `python -m pytest tests\test_ev15b2b_adaptive_text.py -q` — **23 passed**.
- Consolidated EV-15B gate: `test_ev15b2b_adaptive_text`, `test_adaptive_analysis`,
  `test_adaptive_engine_2a_measurement_subject`, `test_duplicate_dimension`,
  `test_ev15b2_text`, `test_ev15b2_locale_plumbing`, `test_ev15b1c_finding_text`,
  `test_ev15b1c_every_persisted_text_has_a_message`, `test_ev15b1a_rule_text`,
  `test_ev15b1b_finding_text`, `test_ev15b0_native_comparison_text`,
  `test_ev15b0_catalogue_integrity`, `test_ev15b0_end_to_end` — **292 passed**.
- Producer/consumer gate: `test_ev11a_identity_coverage`,
  `test_construction_review_26_raster_coverage_truth`, `test_dimension_chain_member`,
  `test_construction_review_7_dimension_chain`, `test_construction_review_8_foundation`,
  `test_construction_review_10_opening_schedule`, `test_detection`,
  `test_phase4e4_contracts`, `test_v2_corrective_localized_contract`,
  `test_wp6_review_assistant`, `test_core_reports_1_consistency`,
  `test_construction_review_9_issue_grouping`, `test_review_carry`,
  `test_project_metadata`, `test_project_metadata_ai`, `test_wp1_project_metadata_ocr`,
  `test_drawing_set_review` — **282 passed, 2 skipped**.
- `python tools\ev15b_catalogue_snapshot.py --check` — exit 0, 405 frozen keys.
  Compared with `HEAD`: every pre-existing key's `is_sha256` and `placeholders` are
  unchanged; 9 new keys (`ad.*` 8, `gl.segment_dimension` 1).
- `git diff` on `constants.py`, `desktop/`, `desktop/src-tauri/` — empty; no rule,
  skill, schema, `RULE_SET_VERSION`, `INDEX_RULE_VERSION`, `COVERAGE_VERSION`,
  `CONTRACT_VERSION`, `REPORT_VERSION`, `ASSISTANT_VERSION` or fingerprint change.

Specific evidence the tests assert: 11 Icelandic goldens equal the pre-conversion
output; every `ad.*` English template renders with no Icelandic-only letters and keeps
"not supported in this version", "not as acceptance", "coverage is not asserted",
"could not be carried out"; a stored plan sentence with no message stays the stored
Icelandic text; a full planning -> detection -> contract English run has no Icelandic
letter in `analysis_coverage.limitations`; a fresh process reading the database resolves
"no recognised discipline" in English from `message_index`; the two EV-15B-2 contract
fixtures render their adaptive lines English; both detection failure paths use the
catalogue message; and the coverage/finding English terms both say "segment dimension".

## 5. Not verified / limitations / assumptions

- Not verified: native GUI, the installed 0.10.0 application, a 0.10.1 package, PDF and
  assistant English (EV-15B-3/4), and desktop consumption (EV-15B-5).
- The full Python suite was not run (the manual requires focused files).
- The two `detection.py` failure limitations are registered through `Msg.icelandic()`
  at the failure point; their `message_index` row is written by the next append-only
  store write in the same run (findings, or the outcome plan record). In the narrow
  case where planning failed AND the run created no findings AND no later store write
  occurs, the row is not written; the run-time coverage payload is in any case computed
  by the detection process, which has no locale and stays Icelandic. This is stated as
  a limit rather than papered over.
- `detection_coverage["adaptive_analysis"]["limitations"]` (the read-only mirror of the
  stored plan in `contract_projection`) remains the stored Icelandic list. The phase's
  done-means is the top-level `coverage.limitations`, which is now English; the
  projection is the same four sentences and adding a sibling there was outside the
  phase scope.
- The glossary term `gl.segment_dimension` is defined as the canonical English term but
  is not a parameter inside `cov.chain_member.*`: their Icelandic templates use
  inflected forms ("hlutmáls"), and changing a template to take the term would change
  the frozen template hash even though the rendered text would stay the same. Keeping
  the templates literally unchanged is the stricter reading of "no Icelandic effect".
- The phase file names `tools/ev15b_catalogue_snapshot.py --update`; the existing tool's
  flag is `--write` (as logged in EV-15B-0/2). The existing tool was used with its real
  flag; no tool change.
- The phase says pre-0.10.1 plans "must be counted by the existing English-gap counter".
  No counter for coverage limitation text exists: `english_text` counts finding fields
  only. The `EnglishResolver` used here does count every stored plan sentence it
  attempts (`requested`/`translated`), but the contract exposes no coverage-text counter,
  and adding a contract field was outside this phase. Pre-0.10.1 plans therefore stay
  visibly Icelandic in English mode without being counted; this needs a reviewer
  decision if a counter is required.

## 6. Engineering-claim audit

Claim-bearing English sentences and the stored evidence each rests on:

- `ad.plan.raster` — page strategy counts in the stored plan (`raster_ocr`/`mixed`).
  Keeps "only local OCR and the checks that the analysis itself can confirm are
  carried out"; no completeness claim. (The English was tightened from an earlier
  "confirmed from native evidence", which narrowed the Icelandic `eigið nám` more
  than the source does; Icelandic bytes are unaffected.)
- `ad.plan.unassociated` — stored `annotation_supported > annotation_associated` page
  count. Keeps "the correspondence/duplicate check could not be carried out for them".
- `ad.plan.unknown_discipline` — stored pages with no discipline. Keeps "only general
  documentary and mechanical geometric checks were applied" and "discipline-specific
  checks do not exist in this version".
- `ad.plan.unsupported` — the plan registry's unsupported checks (R-C1/R-G1). Keeps
  "not supported in this version" and "independent view correspondence is not asserted".
- `ad.summary.plan` — stored `selection.pages_total`, strategy counts and
  `unsupported_checks`. Keeps "shown as a limitation, not as acceptance".
- `ad.summary.duplicate` — stored `outcome.duplicate_dimension` counts only. No new
  grouping or comparison claim.
- `ad.fail.plan` / `ad.fail.outcome` — the exception class name; keeps "coverage is not
  asserted".
- `cov.chain_member.examined` / `.advisory` — unchanged Icelandic sentences; only the
  English noun changed to the term the R-J1/R-J7 finding text already uses. No claim,
  certainty or negation changed.

No rule, threshold, severity, grouping, fingerprint or stored value changed; the
English never strengthens or weakens the Icelandic sentence.

## 7. Documentation updated (file + anchor phrase)

- `CHANGELOG.md` — new section above `## EV-15B-2 BILINGUAL ENGINE TEXT: COVERAGE…`.
- `TESTING.md` — new bullet above `- **EV-15B-2 coverage, contract notes and evidence
  labels (computed on read):**`.
- `AGENTS.md` — one paragraph under `## Latest slice state (kept inline)`.
- `docs/deepseek/QUEUE.md` — EV-15B-2b status cell only.

## 8. Version/schema changes and pinned tests updated

None: no `ADAPTIVE_ANALYSIS_VERSION`, `RULE_SET_VERSION`, rule/skill version,
`INDEX_RULE_VERSION`, `COVERAGE_VERSION`, `CONTRACT_VERSION`, `REPORT_VERSION`,
`CATALOG_VERSION`, schema, migration or fingerprint change. The only pinned artefact
updated deliberately is the catalogue snapshot (regenerated with the existing logged
tool, never hand-edited, 396 -> 405 keys). No test assertion was weakened.

## 9. Observations and risks

- Mechanism choice and its cost: the flush in `record_adaptive_plan` adds one small
  append-only transaction per plan record (planned, and outcome-recorded). It writes no
  row for a pre-v19 database (`flush_pending` requeues) and never alters the plan event.
- The failure-path limit in section 5 is the main residual English gap.
- The read-only adaptive projection's stored `limitations` array remains Icelandic in
  English mode (see section 5); the reviewer may want it rendered through the same
  resolver in a later slice.
- The EV-15B-2 report declared the adaptive/detection sentences as a known English gap;
  this slice closes the plan path and the two failure texts. `drawing_set_review`
  `technical_reason` codes and provider/VLM text remain as declared there.
- The stale accented sibling `…númera sníða` still exists beside the authoritative root;
  this session used the short path `YFIRFE~1` and verified it with
  `git rev-parse --show-toplevel`. Nothing was written to the sibling.
- No desktop change means the interface still shows Icelandic engine text until
  EV-15B-5; nothing in this slice is user-visible natively yet.
- **Environment note (concurrent writer).** A second session in the same folder
  was executing this queue entry at the same time (its files appeared and changed
  while this session was capturing/verifying). The implementation and tests
  described above are that session's work; after it stopped, this verification
  pass re-ran the 292-test EV-15B gate and the 282-test producer gate on the
  settled tree (both pass, snapshot exit 0) and tightened one English phrase
  (`ad.plan.raster`, see section 6). The queue status AWAITING_REVIEW was set by
  the concurrent session. No producer file was edited by this pass except that one
  English template.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd`), no held-out family, no network
or provider call, no OCR, no installer, no build, no install, no commit, no push and no
tag. No other queue entry was started.

VERDICT: PASS

self-acceptance only, not independent review
