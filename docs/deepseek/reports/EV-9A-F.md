# EV-9A-F — review fixes for EV-9A

**Status:** implemented in source, uncommitted, unreleased and **not independently
reviewed**. This report is the implementer's self-assessment only.

## 1. Phase and goal

Close the five blocking findings of the EV-9A adversarial review on top of the
uncommitted EV-9A work: bump the index rule version and prove the re-queue,
repair the R-D1 empty-tail hole, give the R-I1 nested exclusion a real floor,
diff persisted reference/marker rows and word-bound the label list, and restrict
R-D2 to runs that actually have raster pages; also key the PDF line on the
contract state, prove the 19 full-gate failures pre-date EV-9A, and fix the stale
assistant-intent test.

## 2. Files changed and deliberately untouched

Changed:

* `bim_review_engine/bim_engine/constants.py` — `INDEX_RULE_VERSION` 2.9.20
  (references are an indexing change) and `RULE_SET_VERSION` 3.17.0.
* `bim_review_engine/bim_engine/references.py` — word boundary before every
  non-drawing label word, `staður`/`stadur` removed, cue-scoped trailing guard,
  empty tail is not a placeholder, and a short token is not admitted from a cue
  printed after it.
* `bim_review_engine/bim_engine/duplicate_dimension.py` — R-I1 nested relation
  now requires the value-tolerance difference, exactly one agreeing overall
  value, the other value, and a conservative 3 % floor;
  `DUPLICATE_DIMENSION_VERSION` 1.2.0.
* `bim_review_engine/bim_engine/ocr_documentary_qualification.py` — raster-page
  detection, `not_applicable` / `could_not_check` state and the stable
  limitation string; `OCR_DOCUMENTARY_QUALIFICATION_VERSION` 1.2.0.
* `bim_review_engine/bim_engine/analysis_coverage.py` — append the summary's
  limitation instead of a duplicated literal; `COVERAGE_VERSION` 1.28.0.
* `bim_review_engine/bim_engine/rules.py` — `R-D1` 3.4.0, `R-E2` 3.2.0,
  `R-D2` 1.2.0 and the native-only `not_applicable` branch.
* `bim_review_engine/bim_engine/report_pdf.py` — the R-D2 line is keyed on the
  contract `could_not_check` state and its carried limitation, never on a
  translated substring; `REPORT_VERSION` 1.5.38.
* `bim_review_engine/bim_engine/review_contract.py` — `CONTRACT_VERSION` 1.65.0.
* Tests: `test_references.py`, `test_construction_review_4_body_references.py`,
  `test_duplicate_dimension.py`, `test_construction_review_6_ocr_documentary.py`,
  `test_core_ai_6_context_assistant.py`, `test_core_q3_view_label_classification.py`,
  `test_generalization_4d_leader_component.py`, `test_core_q7_comparison_relationship_truth.py`,
  `test_core_reports_1_consistency.py`, `test_construction_review_8_foundation.py`,
  `test_stage4b_p1_provenance.py`.
* Documentation: `CHANGELOG.md`, `TESTING.md`, `ARCHITECTURE.md`, `README.md`,
  `AGENTS.md` and the queue status.
* `snapshots/phase5h/*` and `snapshots/phase5i/*` — regenerated with the logged
  generators; `snapshots/ev9/results_9a_f.json` — new census/recall/requeue
  evidence (counts only).

Deliberately untouched: schema v18, comparator/admission logic, desktop
TypeScript, Rust/Tauri, the bridge, provider/OCR/VLM code, the scheduler, the
installer, installed data, `%LOCALAPPDATA%\Teikningayfirferd`, the held-out
family (not opened), the sealed blind families (aggregate counts only), and the
EV-9A report itself (a successor note is added instead).

## 3. Behaviour

* Existing indexed projects are re-queued on the next ordinary index run; their
  references and anchors are rebuilt at 2.9.20 without a force flag.
* A token after a documented non-drawing field label (review ID, submittal,
  permit, contract, job, phone, fax, kt., VAT, address) is still not a drawing
  reference; the label matching is now word-bounded and no longer treats a
  normal Icelandic word tail such as `verkstaður` or `starfsleyfi` as a label.
* A wrapped real reference whose own cue precedes it is kept even when a later
  cue has no printed target; a legend tag before a cue with an explicit blank
  slot is still dropped; an empty tail is not a blank slot; a short tag whose
  only cue is after it is not invented as that cue's target.
* R-I1 no longer treats a one-point-trimmed alternative as a nested
  overall/member relation; a genuine nested member (for example 80 inside 140)
  is still recorded as `nested_extent_relation` with no finding.
* R-D2 reports `not_applicable` on a run with no raster pages (no coverage
  limitation and no PDF line); a run with raster pages and no OCR evidence still
  reports `insufficient_evidence` with the explicit "could not check / not a
  clean result" limitation in Results and both PDFs.
* The assistant-intent test now asserts the published 18-intent set including
  `findings.chain_member`; no assistant source changed.

## 4. Verified

All commands were run in the authoritative repository root unless a step names
another directory.

* `cd bim_review_engine; python -m pytest tests/test_references.py
  tests/test_construction_review_4_body_references.py -q` — **31 passed**.
* `python -m pytest tests/test_duplicate_dimension.py -q` — **10 passed**,
  including the new 140/80 positive and 1 pt-trim negative tests.
* `python -m pytest tests/test_construction_review_6_ocr_documentary.py
  tests/test_core_ai_6_context_assistant.py
  tests/test_core_q3_view_label_classification.py
  tests/test_generalization_4d_leader_component.py -q` — **59 passed** after the
  assistant assertion was corrected to the intent set.
* `python -m pytest tests/test_phase5i_frozen_artifacts.py
  tests/test_phase5h_quality_safeguards.py
  tests/test_phase5h_vision_qualification_v2.py tests/test_references.py
  tests/test_construction_review_4_body_references.py
  tests/test_duplicate_dimension.py
  tests/test_construction_review_6_ocr_documentary.py -q` — **85 passed**.
* Neighbour suites (`stage4b_p1` provenance, core Q7, core reports, CR8
  foundation, adaptive analysis, dimension chain, review carry, Phase 5H/5I) —
  **160 passed / 1 failed** before the 5H/5I re-baseline; the single failure was
  the expected stale `constants.py` hash. After the logged re-baseline the
  Phase 5H/5I guards pass (included in the 85 above).
* Full Python gate `python -m pytest tests -q` — **18 failed, 3573 passed, 27 skipped in 808.55 s**.
* Desktop: `npm run typecheck`, `npm run test:layout` (**147/147**),
  `npm run test:analysis`, `npm run test:analysis-copy`,
  `npm run test:assistant-context` — all pass.
* Rust: `cargo test` — **191 unit tests passed, 3 integration tests passed, 1
  ignored**.
* Packaging: `workspace_paths`, `release_publish`, `qualification` and
  `toolchain` guards — all pass (the release-publication symbolic-link scenario
  is skipped where link creation is not permitted, as before).
* **Index re-queue proof** on a preserved bench-wcu root already indexed at
  2.9.19, ordinary `pipeline --step index` with no force flag: index states
  49 × `2.9.19|indexed` → 49 × `2.9.20|indexed`; `index_run_meta.rule_version`
  2.9.19 → 2.9.20; references 137 × 2.9.19 → 137 × 2.9.20; markers 1 × 2.9.19
  → 1 × 2.9.20; reference signatures identical (0 dropped, 0 added). This is a
  re-queue/rebuild proof, not just a fresh index.
* **Census over the 22 EV-7A/EV-8A disposable roots** (fresh `scan → extract →
  index → detect` on a copy; the after roots are fresh indexes, not re-queued
  production databases): native 38 → 35 findings, blind 34 → 34, all 72 → 69;
  removed exactly R-D1 1, R-E2 1, R-I1 1; added 0; every untouched rule's
  finding fingerprints identical. Named: bench-wcu 3 → 1 (R-D1, R-E2 removed;
  R-E1 remains); set-b 3 → 2 (R-I1 removed); set-a 18 → 18;
  `case-USK23020107` 4 → 4; `case-USK23070155` 9 → 9 (R-J6 unchanged);
  `blind i1-f01` 407 pages 0 → 0.
* **Persisted reference/marker row diff** over the same 22 roots, before =
  original EV-7A/EV-8A run, after = EV-9A-F (the after roots were re-copied
  before the run, so the two comparison keys in the JSON are the same
  before/after comparison): native references 2481 → 2478 (2
  `placeholder_trailing_cue`, 1 adjacent-run non-drawing label; stages
  `note_reference` 2, `body_standalone` 1); open blind 304 → 290 (1
  `placeholder_trailing_cue`, 13 short tokens whose only cue was after them;
  all `note_reference`); sealed 22 → 22; markers 0 dropped / 0 added
  everywhere; total 0 added. The adjacent-run label is the review-ID family
  (the R-E2 case); the 13 open-blind rows are `target_absent` short tokens on a
  407-page specification book and none resolves to an in-set identity. A
  private locator with the actual contexts is at
  `%TEMP%\kilo\ev9af\dropped_locator.json` for reviewer adjudication; the
  implementer did not print or read drawing text.
* **R-D2 scope** per root: 13 roots with no raster pages → `not_applicable`
  (no limitation); 9 roots with raster pages and no OCR evidence →
  `insufficient_evidence` (limitation present). EV-9A had 22 ×
  `insufficient_evidence`.
* **Planted recall re-run** (`snapshots/ev1/tools/ev5a_recall_matrix.py run
  --classes C3_dead_cross_reference,C5_duplicate_extent_two_values`): C3
  **12/12** caught by R-D1 (3 infeasible `outside_region_diff` sites as
  before), C5 **9/9** caught by R-I1, 0 missed, 0 caught by another rule,
  0 side-effect findings.
* **Pre-existing failures proof**: a throw-away `git worktree` of `HEAD`
  (`41d43c1`) was created under `%TEMP%\kilo\ev9af\head`, the four known files
  were run with the system interpreter, and the same **19** test ids failed:
  13 `test_construction_review_29_ocr_timeout.py` (numpy/isolated-worker
  environment), 3 `test_construction_review_27_raster_apparatus.py` (raster
  stack), 2 `test_real_drawing_verkis_regression.py` (known fail-closed
  Verkís baselines) and 1
  `test_core_ai_6_context_assistant.py::test_context_contract_is_published_and_still_has_seventeen_question_intents`
  (stale 17-vs-18 count). The worktree was removed afterwards. The assistant
  test is fixed in this change, so the full gate is expected to have 18
  pre-existing failures; the 18 are exactly the 19 HEAD failures minus the fixed assistant-intent test (3 raster-apparatus environment, 13 OCR-timeout numpy/worker environment, 2 Verkís fail-closed); no EV-9A-F file is among them.
* **Phase 5H/5I** baselines were regenerated only with the existing logged
  generators (`tools/generate_phase5h_artifacts.py`,
  `tools/generate_phase5i_artifacts.py`); no hash was hand-edited.

## 5. Not verified / limitations / assumptions

* No native Tauri/WebView2 GUI acceptance was run for this fix pass; it is
  engine/census work plus tests. The PDF limitation is exercised through the
  report-data unit test, not through a native Save As.
* No independent adversarial review: this is self-acceptance only.
* The 13 open-blind dropped references were not text-adjudicated by the
  implementer (the privacy rule forbids printing drawing text). They are all
  short, `target_absent`, `note_reference` rows on a specification book whose
  only drawing cue is printed after them; the private locator is left for the
  reviewer. If the reviewer finds a real reference among them, the short-token
  cue-scope guard must be refined again.
* The R-I1 extra floor (alternative at most 97 % of the overall) is a
  conservative implementation choice made to satisfy the required 1 pt-trim
  negative test and keep the C5 0.5 % plants as conflicts. A genuine member
  within 3 % of its overall would stay a conflict; that is deliberate and can
  only keep more conflicts, never hide one.
* `run_has_raster_pages` uses the persisted `requires_alternative` /
  `alternative_required` markers, the same markers the extraction pipeline sets.
  A run whose pages were all read natively has no such marker.
* The census after roots are fresh index runs on disposable copies; the
  re-queue proof is a separate preserved-root experiment. Neither is an
  installed-application acceptance.
* The two known Verkís failures and the OCR/raster environment failures remain
  environmental/known; they are not repaired in this phase.
* The held-out family was not opened; sealed blind families contributed
  aggregate counts only.

## 6. Engineering-claim audit

* R-D1/R-E2 changes only remove or keep reference rows from printed label/cue
  geometry; they make no new defect, correspondence or engineering claim.
* The R-I1 `nested_extent_relation` is a relation claim recovered from the
  persisted alternative extent geometry; it says nothing about which printed
  value is correct and produces no finding.
* R-D2 is a coverage-truth statement only: "could not check" is not a finding,
  not an engineering-gap claim and not evidence that an OCR reference is
  absent.
* All counts in this report come from persisted rows or the census JSON
  (`snapshots/ev9/results_9a_f.json`), not from drawing text.
* No new user-visible engineering statement was added.

## 7. Documentation updated

* `CHANGELOG.md` — new `EV-9A-F` section plus a successor note on the EV-9A
  section; a separate assistant-intent test line.
* `TESTING.md` — one `EV-9A-F review fixes` row with the commands and counts.
* `ARCHITECTURE.md` — `EV-9A-F successor note` after the EV-9A rule-layer
  section.
* `README.md` — `EV-9A-F supersedes the EV-9A versions above` bullet in Current
  known limitations.
* `AGENTS.md` — one 3-line `EV-9A-F` paragraph under Latest slice state below
  the EV-9A paragraph.
* `docs/deepseek/QUEUE.md` — this entry's status only.

## 8. Version/schema changes and pinned tests updated

| Constant | Before | After |
|---|---|---|
| `INDEX_RULE_VERSION` | 2.9.19 | **2.9.20** |
| `RULE_SET_VERSION` | 3.16.0 | **3.17.0** |
| `COVERAGE_VERSION` | 1.27.0 | **1.28.0** |
| `CONTRACT_VERSION` | 1.64.0 | **1.65.0** |
| PDF `REPORT_VERSION` | 1.5.37 | **1.5.38** |
| `OCR_DOCUMENTARY_QUALIFICATION_VERSION` | 1.1.0 | **1.2.0** |
| `DUPLICATE_DIMENSION_VERSION` | 1.1.0 | **1.2.0** |
| `R-D1` | 3.3.0 | **3.4.0** |
| `R-E2` | 3.1.0 | **3.2.0** |
| `R-D2` | 1.1.0 | **1.2.0** |

Schema v18 is unchanged. Pinned tests updated deliberately:
`test_core_q3_view_label_classification.py` and
`test_generalization_4d_leader_component.py` (`INDEX_RULE_VERSION` 2.9.20);
`test_core_q7_comparison_relationship_truth.py` and
`test_stage4b_p1_provenance.py` (`CONTRACT_VERSION` 1.65.0);
`test_construction_review_8_foundation.py` and
`test_core_reports_1_consistency.py` (`REPORT_VERSION` 1.5.38); the assistant
test now asserts the intent set rather than a count.

## 9. Observations and risks

* `INDEX_RULE_VERSION` 2.9.20 re-queues every existing indexed project on its
  next index run. That is intended (reference rows are persisted indexing
  output), but it is a heavier first run after upgrade.
* The reference diff shows a real recall trade-off on a specification book:
  13 short tokens whose only cue is printed after them are no longer admitted.
  They are not shown to be drawing references, but the reviewer should open the
  private locator before accepting the guard.
* The generated `snapshots/phase5h` / `phase5i` files produce CRLF
  trailing-whitespace warnings in `git diff --check` (the generators emit CRLF);
  this is a formatting artefact, not a content change.
* `snapshots/ev9/results_9a.json` (EV-9A) is left intact; the new evidence is
  `snapshots/ev9/results_9a_f.json`.
* The full gate still has the known environment/historical failures; the one
  test failure that was in scope (the stale assistant-intent count) is fixed.

## 10. Confirmation

No production data was opened or modified; no installed application was
touched; the held-out family was not opened; sealed families contributed counts
only. No network/provider/OCR/VLM call was made. No installer was built or
installed. Nothing was committed, pushed or tagged. No later queue entry was
started.

VERDICT: PASS WITH DEFECTS (the 13 open-blind cue-after-only reference drops are not text-adjudicated by the implementer; the R-I1 3 % floor is a conservative addition beyond the literal requirement). The 18 full-gate failures are the named pre-existing environment/historical baselines, not EV-9A-F failures. Self-acceptance only, not independent review.
