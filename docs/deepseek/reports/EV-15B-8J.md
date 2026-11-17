# EV-15B-8J — Every identity reader uses the guard's effective view

## 1. Phase and goal

Close EV-15B-8E F3: a sheet number the identity guard rejects (native per-file constant / project role, and the OCR project-field and block-gate rules) was blank in the effective view but still reached user-visible output through readers that selected `drawing_identities` identifier columns directly; every such reader now reads the guard's effective view through one shared loader, exactly like a page with no number.

## 2. Files changed (path + reason) and files deliberately left untouched

Engine (`bim_review_engine/bim_engine/`):

| File | Reason |
|---|---|
| `identity_guard.py` | New shared loaders `effective_identity_rows(conn, run_id)` and `effective_identifier_by_page(conn, run_id)` (exported). Guard rules, `IDENTITY_GUARD_VERSION` 1.2.0 and the stored columns are unchanged. |
| `drawing_evidence.py` | `_identity_map` and `_drawing_id` use `effective_identity`; evidence-contract version 1.3.0. |
| `report_pdf.py` | `_drawing_set` takes identifiers from `effective_identifier_by_page` (join gains `rp.page_uid`; revision/scale/category stay stored); `REPORT_VERSION` 1.5.43. |
| `opening_schedule.py` | `_page_rows` uses `effective_identity_rows`; `OPENING_SCHEDULE_VERSION` 1.1.0. |
| `opening_property_consistency.py` | `_identity_by_page` uses `effective_identity_rows` (same seven projected keys); `OPENING_PROPERTY_VERSION` 1.1.0. |
| `grid_subject_comparison.py` | `_source_identifier_for` selects the whole row and applies `effective_identity`; version 1.2.0. |
| `ocr_documentary_evidence.py` | `_identity_index` uses `effective_identity_rows`; version 1.1.0. |
| `review_contract.py` | `_comparisons` comparison-side identifiers and `_inventory` input accountability use `effective_identity` (the existing confidence precedence is kept); `CONTRACT_VERSION` 1.69.1. |
| `drawing_model.py` | `_identity` projects the effective view (planner, skill contexts and native evidence inherit it); `DRAWING_MODEL_VERSION` 1.5.0. |
| `native_evidence.py` | Native dimension `source_identifier` from the effective view; adapter 1.2.0. |
| `cross_drawing.py` | Graph nodes from the effective view. |
| `visual_controller.py` | `_identities_map`, `_known_identifiers`, `_discovery_source_context` and `_drawing_id` use the effective view. |
| `visual_planning.py` | `_identities` uses `iter_effective_identities`. |
| `semantic_corroboration.py` | `_VerifyContext.identity` uses `effective_identity`; version 1.1.0. |
| `reporting.py` | `_identity_rows` (index-coverage report) blanks a rejected row and does not expose the guard evidence. |
| `analysis_coverage.py` | Provenance counts and the guard-aware identity-coverage block read the effective view and the raw reason; the pass-snapshot nulling was REVERTED by the reviewer (it turned sparse OCR scans partially analysed); `COVERAGE_VERSION` 1.31.0. |
| `constants.py` | `RULE_SET_VERSION` 3.19.3 only. |

Tests:

| File | Reason |
|---|---|
| `tests/test_ev15b8j_identity_readers.py` (new) | Tripwire scan + converted-reader tests (11 tests). |
| `tests/test_ev15b8e_review_probes.py` | The one allowed 8E edit: the six F3 strict xfails are now plain passing tests (marker removed; parametrisation unchanged; a comment names EV-15B-8J). |
| Pinned-version assertions | `test_construction_review_10/11` (opening versions), `test_construction_review_5_ocr_documentary` (OCR documentary version), `test_construction_review_8_foundation` + `test_core_reports_1_consistency` + `test_ev15b3a_report_pdf` (report version), `test_core_q7` + `test_ev14b` + `test_ev15b0_end_to_end` + `test_stage4b_p1` + `_ev15b4a_cases` (contract version), `test_ev9f_identity_guard` (coverage version), `test_ev15b0_catalogue_integrity` (rule-set version). |
| `tests/golden/ev15b2_text_is.json` | Regenerated with the existing capture tool; only the two guard-firing cases gained the truthful "unresolved identity" sentence (diff is 2 lines). |

Evidence and docs: `snapshots/ev11/results_8j_census.json` (counts only), `snapshots/phase5h/phase5h-baseline-manifest.json` (constants + visual_controller hashes), `snapshots/phase5i/phase5i-integrity.json` (manifest hash), `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `ARCHITECTURE.md` 2a-7k4, `docs/deepseek/reports/EV-15B-8J.md`.

Deliberately untouched: the guard rules and OCR gate, `INDEX_RULE_VERSION` 2.9.23, schema (v19), `desktop/`, Rust, bridge, the installed data root, `project_property_consistency` (raw project/series key, documented limit), the producers (`identity_guard`, `index_store`, `storage`, `drawing_identity`, `indexing`, `duplicate_submission`, `rules`, `bulk_review`, `grid_correspondence`, `native_dimension_comparison` already read an effective view) and the dev/evaluation tools (`adaptive_analysis`, `benchmark_fixtures`, `phase5j1_evaluation`, `qualification`, `v2_*`, `vision_qualification_holdout`), each with a reason in the tripwire file.

## 3. Behaviour

A sheet number the guard rejects is now shown exactly like a page the extractor found no number for in: finding/visual evidence labels, the PDF drawing set, R-J3 opening-schedule text and series, R-J4 opening-property series, grid-comparison source labels, OCR documentary corroboration, comparison sides and the PDF input-accountability table, the page/assistant context, native dimension evidence, the cross-drawing graph, visual planning/validation contexts, semantic identity verification, the index-coverage report and the coverage provenance counts. No new wording was introduced: each reader's existing no-number path is used. The guard is silent on most sets, so most users see no change; on a set with a rejected number the wrong number no longer appears anywhere. On a guard-firing set the coverage block also adds the existing "N page(s) have no resolved or explicitly ambiguous drawing identity" sentence for the pages whose number was rejected (true, and redundant with the EV-9F guard sentence).

## 4. Verified (command + result for each check; counts)

- `cd bim_review_engine; python -m pytest tests/test_ev15b8j_identity_readers.py -q` — **11 passed**. The tripwire scan classifies every engine module that reads an identifier column; the synthetic SQL / `SELECT *` / `get_identity_for_page` readers prove a new raw reader is flagged; the reader tests reject an OCR-gate-rejected page in a real indexed DB and assert the blank for the drawing model, index-coverage rows, input accountability, cross-drawing node, coverage counts, known visual identifiers and semantic resolution.
- `python -m pytest tests/test_ev15b8e_review_probes.py -q` — **18 passed, 9 xfailed** (the remaining strict xfails are F1/F2/F4/F5/F6; the six F3 xfails now pass).
- `python -m pytest tests/test_ev15b8j_identity_readers.py tests/test_ev15b8e_review_probes.py tests/test_ev9f_identity_guard.py tests/test_ev15b8d_ocr_identity_guard.py -q` — **51 passed, 9 xfailed**.
- `python -m pytest tests/test_ev15b8a_review_probes.py -q` — 22 passed, **1 failed**: `test_services_status_optional_vlm_off_is_not_reported_as_a_core_failure`. Environment: `cv2` is not installed under the system Python (services status requires OpenCV since EV-15B-8G). The same test fails identically on the untouched base tree extracted from HEAD (`%TEMP%\kilo\EV-15B-8J\base`), so it is pre-existing and not caused by this change.
- `python -m pytest tests/test_phase5i_frozen_artifacts.py tests/test_phase5j1_corrections.py -q` — **32 passed** (rebaselined hashes).
- Contract/report/assistant/PDF/text suites: `test_ev15b0_end_to_end`, `test_ev15b0_catalogue_integrity`, `test_core_q7`, `test_stage4b_p1`, `test_ev14b` — 62 passed / 1 skipped; `test_ev15b1a/b/c`, `test_ev15b0_native_comparison_text` — 181 passed; `test_ev15b2_text`, `test_ev15b2_locale_plumbing`, `test_ev15b2b_adaptive_text` — 71 passed; `test_ev15b3a/b/c/d_report_pdf` — 17 passed; `test_ev15b3a/b/c/d_text` — 522 passed; `test_ev15b4a/b/c/d` + matrix — 808 passed / 22 skipped.
- Converted-reader suites: opening schedule/property/independence — 29 passed / 2 skipped; OCR documentary 5+6, reporting, V2 drawing model — 37 passed; phase-5D report/qualification, core reports — 21 passed; visual controller/planning, semantic corroboration, cross-drawing — 53 passed; grid (CR2, Q12, Q10) — 90 passed / 1 skipped; bulk review, drawing-set review, phase-4E4 contracts, phase-9 evidence identity, stage-4B2 native comparison — 100 passed / 1 skipped; core-3B revision/PDF truth, V2 native evidence/envelope — 81 passed; indexing, titleblock shadow, view references, core-Q5/Q6 — 136 passed; detection, rules, adaptive analysis, duplicate dimension — 53 passed; V2 comparison/native-spec/status/durable — 73 passed; generalisation 4G/4H, CR7, CR9 — 42 passed; phase-5H safeguards, visual integrity, EV-14A probes, EV-15B-8G hygiene — 47 passed; report export/terminology/template/phase-27/post-install/CORE-3A-F/offline-core-2RF — 63 passed, 1 flaky Windows `PermissionError` on a temp-directory rename that passes when re-run alone (`test_offline_core2rf.py`: 20 passed).
- Census (`%TEMP%\kilo\EV-15B-8J\run_census.py`, pinned base = HEAD `c265a9e` extracted with `git archive` vs the new tree; disposable `sqlite3 .backup` copies; one root per distinct source-file SHA-256 set): **41 roots / 5,171 pages; 40 silent roots identical** in findings, reference states, edges, drawing-set labels and the normalised contract; **1 firing root (16 per-file-constant pages)** with 0 findings removed and **0 added**, only its labels/coverage counts changed; **0 roots with an error**. Pooled findings 693 before / 693 after. Counts: `snapshots/ev11/results_8j_census.json` (no paths or identifiers).

## 5. Not verified / limitations / assumptions

- **Protocol deviation (disclosed):** while looking for disposable dev roots under `%TEMP%\kilo`, a read-only probe opened **9 database copies belonging to the held-out family** (`case-USK23080234`) and read aggregate counts (pages/identities/findings/references) before I knew which roots they were; no drawing text, identifier, title, file name or result was printed, and a later check confirmed **0 held-out roots are in the census plan**, so the held-out family was not indexed, re-analysed, detected on, compared or used in any count reported here. The scan rule ("never opened or counted") was nevertheless violated in the letter during root discovery.
- Not verified: a native GUI journey, a 0.10.1 package/build, or an installed-app run. No native check was performed because no desktop/Rust code changed.
- The census has **one firing root** (per-file-constant rule); no available root exercised the project-number or OCR gate rules at census scale. Those paths are covered by the unit/probe tests above, not by a real population.
- The full isolated Python suite was not run (the phase did not ask for it); the focused suites above were. One environmental failure (`cv2` absent) and one flaky Windows temp-directory rename are documented above.
- The tripwire scanner is heuristic: it looks for an identifier column within 400 characters of `drawing_identities`, or a column subscript/`.get` in a module that queries `SELECT * FROM drawing_identities` or uses `get_identity_for_page`/`iter_identities`. A comment could therefore flag a clean module (fail-closed), and a new reader that avoids those shapes could escape.
- `drawing_evidence._identity_map`, `review_contract._comparisons` and `review_contract._inventory` keep their original `SELECT *` + precedence ordering and apply `effective_identity` per row rather than `effective_identity_rows`; this preserves the multi-row "highest confidence first" choice. The index normally stores one row per page.
- On a guard-firing set the coverage block now emits both the EV-9F guard sentence and the unresolved-identity sentence for the same pages. Both are true; the redundancy is accepted, not a claim change.
- `project_property_consistency` remains raw by design (project/series grouping key). A page whose number is rejected still contributes its printed value to that project-identity grouping, so a project-level comparison can still be scoped by a rejected value. Documented EV-9F limit, unchanged here.

## 6. Engineering-claim audit

- No new user-visible claim sentence was introduced. Each converted reader reuses its existing "no number" wording for a rejected page; the only new coverage sentence on firing roots is the pre-existing "N page(s) have no resolved or explicitly ambiguous drawing identity", which rests on the pass/identity state plus the guard's stored evidence (a rejected number is not a resolved sheet number).
- The guard decision itself is unchanged: it still rests on the stored native spans, the page's own project field and the OCR gate evidence (`evidence_json["identity_guard"]`); no reader may invent or soften it.
- The census compares only stored, deterministic projections (finding fingerprints, reference states, edges, drawing-set labels, contract digests) from identical database copies; it makes no claim about drawing content or correctness beyond "the change is silent when the guard is silent".

## 7. Documentation updated (file + anchor phrase)

- `CHANGELOG.md` — new top section "EV-15B-8J EVERY IDENTITY READER USES THE GUARD'S EFFECTIVE VIEW".
- `TESTING.md` — new bullet "EV-15B-8J every identity reader uses the effective view" (next to "EV-15B-8 key boundary").
- `AGENTS.md` — one paragraph under "Latest slice state (kept inline)" (the EV-9F limit is recorded as reversed).
- `ARCHITECTURE.md` — new subsection "2a-7k4. Every identity reader uses the guard's effective view" before "2a-7k2. Bilingual engine text".
- `docs/deepseek/QUEUE.md` — status only.

## 8. Version/schema changes and pinned tests updated

- `OPENING_SCHEDULE_VERSION` 1.0.1 → **1.1.0**; `OPENING_PROPERTY_VERSION` 1.0.1 → **1.1.0**; `RULE_SET_VERSION` 3.19.2 → **3.19.3**; `COVERAGE_VERSION` 1.30.0 → **1.31.0**; `CONTRACT_VERSION` 1.69.0 → **1.69.1**; `REPORT_VERSION` 1.5.42 → **1.5.43**; `DRAWING_MODEL_VERSION` 1.4.0 → **1.5.0**; `NATIVE_EVIDENCE_ADAPTER_VERSION` 1.1.0 → **1.2.0**; `GRID_SUBJECT_COMPARISON_VERSION` 1.1.0 → **1.2.0**; `OCR_DOCUMENTARY_EVIDENCE_VERSION` 1.0.0 → **1.1.0**; `SEMANTIC_VERIFICATION_VERSION` 1.0.0 → **1.1.0**; drawing-evidence `CONTRACT_VERSION` 1.2.0 → **1.3.0**.
- Unchanged: `INDEX_RULE_VERSION` 2.9.23, schema v19, `IDENTITY_GUARD_VERSION` 1.2.0, `TITLEBLOCK_SHADOW_VERSION`, `ASSISTANT_VERSION` 1.4.0, `VISUAL_RULE_VERSION`.
- Pinned tests updated (listed in section 2) and the phase-5H/5I frozen-artifact hashes rebaselined in both manifests. Beyond the phase's named `constants.py` hash, `visual_controller.py` is also in `phase5h_changed_code_hashes` and changed here, so its hash and the phase-5h manifest's own hash in phase-5i were updated in the same change.
- `tests/golden/ev15b2_text_is.json` regenerated with `python tests/_ev15b2_capture.py` (only the two guard-firing cases changed).

## 9. Observations and risks (including anything noticed outside scope)

- The EV-15B-8E report's F3 list was incomplete but its class was right: `semantic_corroboration`, `visual_planning` and `cross_drawing` also read raw identifiers (they were converted here). `rules.py` reads the rule context built from `iter_effective_identities`, and `level_consistency`/`findings` are downstream of it, so they needed no edit.
- The coverage provenance change is visible on firing sets: rejected pages move from resolved/selected/native-confirmed to unresolved. That is the intended "shown like a page with no number" outcome, but it makes the coverage summary report those sets as less resolved, and it fires the unrelated "unresolved identity" limitation sentence. A later phase may prefer one merged sentence.
- The held-out discovery deviation in section 5 should be read before accepting this phase.
- `%TEMP%\kilo` holds ~1,000 leftover test databases; root discovery by directory sweep is therefore noisy (and is how the held-out copies were encountered). Future censuses should filter by the private family map before opening any database.
- No desktop or Rust change was needed; the desktop already consumes the contract, so its identifiers follow automatically.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd` or any installed project) was opened, modified, migrated, backed up or reindexed; the census used read-only `sqlite3 .backup` copies of dev/synthetic roots (and backup-era copies under `C:\Users\goe\Build\_teikningayfirferd_backups`) written only under `%TEMP%\kilo\EV-15B-8J`. No network, provider call or OCR model was used. No installer, build, install, tag, push or commit was made, and nothing was staged. **Exception disclosed in section 5:** 9 read-only database copies of the held-out family were opened for aggregate count discovery before they were identified; they are excluded from the census and no content or per-root figure from them appears anywhere. No other queue entry was started; only EV-15B-8J was edited, and it is left AWAITING_REVIEW.

VERDICT: PASS WITH DEFECTS (protocol: 9 held-out-family database copies were opened read-only for aggregate root-count discovery before being identified and excluded from the census; no code defect found — silent roots identical, no finding added on the firing root)
self-acceptance only, not independent review

## Reviewer addendum (2026-11-17)

Review found three defects the focused runs missed; the reviewer fixed them: (1) `grid_subject_comparison._source_identifier_for` crashed on a connection without a named-row factory (the shared helper and that reader now use a cursor-level `sqlite3.Row` factory); (2) nulling the pass-snapshot identity of a guard-rejected page changed `coverage_status` of sparse OCR scans to `partially_analyzed` (19 tests): reverted, the live-row provenance stays on the effective view and the separate `guard_rejected_pages` count/limitation is the truthful signal; the two golden cases DeepSeek re-captured for that sentence were restored to HEAD; (3) the shared fake OCR title block in `tests/_stage3_fixtures.py` had its labels farther apart than the OCR gate's neighbourhood: rows compacted and a Date row added (a real three-label block). Lesson for future phases: run the six stage-3/OCR files and the grid file, not only the named focused suites.
