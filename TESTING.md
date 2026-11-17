# TESTING

How the project is tested, what the fixtures are, and what counts as acceptance.
Tests are proof obligations: a mocked success is plumbing, not production
correctness.

### Browser and UI automation safety (non-negotiable)

- Always launch a **new, dedicated browser window/session** for automated
  testing; never reuse or drive whichever browser tab/window happens to be
  active or focused, and never use an existing user browser tab.
- Use an isolated browser context/profile with a unique temporary user-data
  directory; keep automation windows separate from the normal browser session
  and close only automation-owned windows/contexts afterwards.
- Explicitly identify and verify the target URL, window and page before any
  click, typing, keyboard shortcut or form submission. If the expected target
  cannot be identified unambiguously, **stop** instead of guessing. Never type
  into or submit content on ChatGPT, Kilo, personal tabs or any unrelated
  website.
- For native Tauri/WebView2 acceptance, attach only to the explicitly identified
  application WebView2 debugging target after verifying the expected application
  URL (for example `http://tauri.localhost/`), never to an arbitrary Chrome/Edge
  tab. Launch the installed or source application with isolated
  `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER`, and
  record the verified target and isolation method in the evidence.

### Current measured gates and acceptance state (2026-11-17, release 0.10.1)

- **Engine:** isolated per-file suite under `.venv-ocr` (`python tools/run_suite_isolated.py --json <path> --timeout 2400`;
  the long real-OCR file needs more than the 900 s default): 338 files, **5,564 passed, 70 skipped, 0 failed**. The gate
  rule is zero failures; strict xfails pin declared defects. Catalogue snapshot: `python tools/ev15b_catalogue_snapshot.py --check`.
- **Rust:** `cargo test` 193 + 3 passed (1 ignored). **Packaging:** the four `desktop\packaging\*.tests.ps1` guards pass; the
  release build also runs `-ValidateOnly` first. **Desktop:** typecheck, layout 162/162, i18n parity (1,727 keys), localization,
  analysis, analysis-copy, assistant, assistant-context, assistant-state, language-switch, engine-text and ev14c pass.
- **Installed-app acceptance (2026-11-17):** the installed exe was run against a disposable copy of the data root (isolated
  `BIM_APP_ROOT` = the copy, `BIM_ENGINE_DATA_ROOT` = its `engine` folder, repointed `projects.json`, WebView2 debug port on the single
  `http://tauri.localhost/` target): 16/16 projects open in Results and Review with 0 toasts and 0 console errors; the installed
  engine's `upgrade-database` took 18/18 databases to v19 (integrity ok, no row lost); the English toggle works. Evidence:
  `OWNER_INSTALL_0101_ACCEPTANCE.md`.
- **Not covered by any measurement yet:** a fresh analysis in the installed build (the release exe refuses analyses outside the
  production data root, so this needs a qualification build or the source app); the English/management PDF, the Basic-fallback
  notice and the saved-key path in the installed build; `test:layout:browser` and a single-process full run on the final tree;
  real scanned-sheet populations (no census); the signed-installer and isolated-Windows acceptance.

- **PHASE 1S AI-key removal confirmation:** `cd desktop; npm run test:settings-remove` exercises the pure `nextRemoveState` arm/confirm state machine directly (first click never deletes; confirm after arm deletes once; confirm without arm, cancel, timeout, re-render and double-confirm do not delete) and asserts `settings.ts` contains no `window.confirm`/`window.alert`. Isolated native check derived from the Phase 1V launcher (`BIM_DEBUG_WS_PORT`, `%TEMP%\kilo\phase1s\`): save a throwaway fake key, Remove → Cancel, and Remove → Confirm; the key survives until the confirm and is then deleted once with the success toast and 0 page exceptions/errors. See `PHASE1S_ACCEPTANCE.md`.

- **PHASE 1V native review-workflow acceptance:** build the isolated synthetic fixture (`python snapshots/phase1v/tools/build_fixture.py --force`), launch with `snapshots/phase1v/tools/launch_gui.ps1` (`BIM_DEBUG_WS_PORT=9344`), verify exactly one `http://127.0.0.1:1420/` page target, run `node snapshots/phase1v/tools/native_acceptance_probe.mjs` and `python snapshots/phase1v/tools/verify_db.py`; 11/11 Phase 1A/1B/1B-R journeys pass and the report-only settings AI-key check records that removal is not gated by confirmation. See `PHASE1V_ACCEPTANCE.md`.

- **PHASE 1D unsaved review-draft persistence:** `cd desktop; npm run test:review-draft; npm run typecheck; npm run test:layout; npm run test:localization; npm run test:review-list; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context`. The pure test imports `review_draft_store.ts` and passes a fake `Storage`: round trip, empty/unchanged not stored, status-only change, revision mismatch, 14-day expiry, corrupt JSON, oversize refusal, throwing storage, prefix-only sweep and per-project/run/finding keys. Native isolated proof: `python snapshots\phase1d\tools\build_fixture.py --force`; launch `snapshots\phase1d\tools\launch_gui.ps1` (`BIM_DEBUG_WS_PORT=9346`); verify exactly one `http://127.0.0.1:1420/` target; run `node snapshots\phase1d\tools\native_acceptance_probe.mjs --fixture "$env:TEMP\kilo\phase1d\gui\fixture.json" --endpoint http://127.0.0.1:9346 --out snapshots\phase1d\native-acceptance.json`. 8/8 journeys (start-up sweep, restore after reload, save/discard clears, revision conflict toast, finding/project isolation, 30-character debounce focus/caret, 1B-R guard) with 0 console/page/request errors; the three re-analysis strings were read from the running app's real missing-drawings card/dialog. See `PHASE1D_ACCEPTANCE.md`.

- **PHASE 1C main-pane evidence focus:** `cd desktop; npm run test:viewer-focus; npm run typecheck; npm run test:layout; npm run test:review-list; npm run test:localization; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context`. Isolated native proof: `python snapshots\phase1c\tools\build_fixture.py --force`; launch `snapshots\phase1c\tools\launch_gui.ps1` (`BIM_DEBUG_WS_PORT=9345`); verify exactly one `http://127.0.0.1:1420/` target; run `node snapshots\phase1c\tools\native_acceptance_probe.mjs --fixture "$env:TEMP\kilo\phase1c\gui\fixture.json" --endpoint http://127.0.0.1:9345 --out snapshots\phase1c\native-acceptance.json`. Records scale before/after, page, active-overlay containment and centre offset for readable/tiny rectangles, point anchors, rotated 90 pages, different pages and sheet-only evidence, plus source/target location navigation and rapid switching. See `PHASE1C_ACCEPTANCE.md`.

- **PHASE 3C-1 previous-decision banner:** `cd desktop; npm run test:previous-decision; npm run typecheck; npm run test:layout; npm run test:localization; npm run test:review-list; npm run test:review-draft; npm run test:review-status; npm run test:bulk-review; npm run test:state; npm run test:viewer-focus; npm run test:settings-remove; npm run test:analysis; npm run test:assistant-context`. The unit test imports the pure `previous_decision.ts` helper: no banner for missing/already-reviewed/stale findings; candidate only for accepted/deferred + unreviewed + clean draft; rejected/resolved never confirm even when classified candidate; dirty draft disables confirm/prefill; unknown reason/classification is generic; the provenance note contains the status/date/reviewer, appends and caps the previous note at 300 characters and strips raw HTML; every closed reason key exists in `i18n.ts`. Native isolated proof: `python snapshots\phase3c1\tools\build_fixture.py --force` (real two-run production-pipeline fixture; refuses non-current freshness), Vite plus the debug shell launched with `snapshots\phase3c1\tools\launch_exe.ps1` (`BIM_DEBUG_WS_PORT=9351`), verify exactly one `http://127.0.0.1:1420/` target, run `node snapshots\phase3c1\tools\native_acceptance_probe.mjs --fixture "$env:TEMP\kilo\phase3c1\gui\fixture.json" --endpoint http://127.0.0.1:9351 --out snapshots\phase3c1\native-acceptance.json`, then `python snapshots\phase3c1\tools\verify_db.py --fixture ... --probe-result ... --out snapshots\phase3c1\db-verification.json`. 4/4 journeys, 29/29 DB checks, Results/list `Samþykkt`/`Frestað`, 0 console/page/request errors. See `PHASE3C1_ACCEPTANCE.md`.

- **PHASE 3C-2 truthful re-analysis wording and previous-decision list:** `cd desktop; npm run typecheck; npm run test:layout; npm run test:localization; npm run test:previous-decision; npm run test:review-list; npm run test:review-draft; npm run test:review-status; npm run test:bulk-review; npm run test:state; npm run test:viewer-focus; npm run test:settings-remove; npm run test:analysis; npm run test:assistant-context`. The localization contract asserts that all three re-analysis strings contain "Fyrri ákvörðun", "þarf að staðfesta" and "ekkert flyst sjálfkrafa yfir" and still forbids the old "ákvarðanir og saga varðveitast" claim; the review-list test covers every mode × status plus `previous_decision` null/candidate/needs, stale, already-reviewed and reveal widening. Native isolated proof reuses `snapshots\phase3c1\tools\build_fixture.py --force` (copied, not edited) and `snapshots\phase3c1\tools\launch_exe.ps1` (`BIM_DEBUG_WS_PORT=9351`); badge, 4-row filter, reveal widening, re-analysis confirmation text and the 1B-R dirty-draft guard pass with 0 console/page/request errors. See `PHASE3C2_ACCEPTANCE.md`.

- **0.10.0 freeze gates (2026-11-15, frozen commit bb072c9):** isolated suite under `.venv-ocr` 305 files / 3,802 passed / 38 skipped / 12 failed (all `test_ocr_stage3_real.py`, the documented release-gate baseline); desktop typecheck, build and 23 npm test scripts exit 0; `test:layout:browser` 3 known `verkefni` failures only (its review-interaction check now asserts the designed refusal-then-discard flow); `cargo test` 192 + 3; four packaging guards. See `docs/BASELINE_TEST_FAILURES.md` successor note 4.
- **EV-16B-2 review-workspace width budget (2026-11-15):** `test:split-layout` now also asserts the width-adaptive default (`effectiveMaximize`: below 640 px an untouched layout shows one drawing, an explicit choice or carried maximise always wins, an unmeasured column never forces one drawing, at least one viewer always visible); output line "split layout: 6 sequence steps + 6 state invariants + adaptive default passed". `test:layout:browser` per review size (1920/1536/1366/1180) asserts the untouched default pane count (2 at a 956 px centre, 1 at 572/490/304 px), at most three toolbar rows per visible viewer, and keeps the maximise, counter and pane-title invariants; the check awaits two animation frames because the default is applied by a `ResizeObserver`.
- **EV-16B-1 successor to the three `verkefni` browser failures (2026-11-15):** the false positive is fixed. `layout_browser_check.mjs` now uses `checkVisibility({contentVisibilityAuto, visibilityProperty, opacityProperty})` (controls inside a closed `<details>` are correctly excluded), carries a synthetic off-screen positive control that must be reported unreachable before any page is called clean, and adds a selected-finding review state at 1180x720 / 1366x768 / 1536x864 / 1920x1080. Final run: **0 failures** at every size, `RENDERED LAYOUT CHECK: PASSED`. `test:layout` is 162/162 (was 147/147) with the new small-text contrast, work-package and path-display assertions; i18n tables are 1,689 keys. Run `cd desktop; npm run build; npm run test:layout:browser; npm run test:layout; npm run test:split-layout; npm run test:format`.
- **EV-15B-4a assistant English part 1 (English questions, catalogue, refusals):** `cd bim_review_engine; python -m pytest tests/test_ev15b4a_assistant_english.py tests/test_wp6_review_assistant.py tests/test_core_ai_6_context_assistant.py tests/test_ev14b_review_probes.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b2_locale_plumbing.py -q`. `test_ev15b4a_assistant_english.py` (117 tests) asserts the 58-case pre-conversion Icelandic golden byte-identically (`tests/golden/ev15b4a_assistant_is.json`: every published Icelandic question on a contract with and without findings, refusals, both clarification families, selected-record answers and all ten context rejections), the frozen 18-pair Icelandic question/description catalogue, three English phrasings per intent reaching that intent (including "how many findings?", "what is left to review?", "which drawings are missing?"), the existential-"there" regression, an unsupported English question refused like an Icelandic one with English examples, English clarification/context-rejection text free of Icelandic-only letters, `assistant_info("en")` question/description/note/grounding, the `answer`/`warnings`/item siblings (English from `*_en`, Icelandic carried when no English message exists), and the bridge `review-assistant-info --locale en` (and `de` refused). `test_wp6_review_assistant.py` pins `ASSISTANT_VERSION` 1.4.0 and `desktop/scripts/assistant_contract_test.mjs` the same; `python tools/ev15b_catalogue_snapshot.py --check` freezes 1,503 keys. After the run: desktop `npm run typecheck; npm run test:assistant; npm run test:assistant-context; npm run test:assistant-state`, Rust `cargo test` (192 + 3).
- **EV-15B-4d assistant English part 4 (selected-record context answers, final wiring and the intent x language matrix):** `cd bim_review_engine; python -m pytest tests/test_ev15b4d_assistant_english.py tests/test_ev15b4_assistant_matrix.py tests/test_ev15b4c_assistant_english.py tests/test_ev15b4b_assistant_english.py tests/test_ev15b4a_assistant_english.py tests/test_wp6_review_assistant.py tests/test_core_ai_6_context_assistant.py tests/test_ev14b_review_probes.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b2_locale_plumbing.py -q` (also run the assistant files in reverse order: the message registry is process-global). The new file asserts the 71-case pre-conversion Icelandic golden (`tests/golden/ev15b4d_assistant_is.json`: every context mode for both record kinds, every evidence/status/drawings/admission branch, `findings.by_id`, the inline selected-record clarifications and the published questions on the EV-15B-4a, WP6 and CORE-AI-6 fixtures) byte-identically and English for every answer with only the declared data/Icelandic finding-text gaps; the matrix file runs all 18 intents on the full and empty EV-15B-4a contracts in both languages against the 4a golden and re-checks the goldens of all four assistant entries. `python tools/ev15b_catalogue_snapshot.py --check` freezes 1,848 keys; `ASSISTANT_VERSION` stays 1.4.0.
- **EV-15B-8 key boundary:** `cd desktop/src-tauri; $env:PATH="C:\msys64\mingw64in;$env:PATH"; cargo test --lib a_saved_key_reaches_only_a_cloud_analysis` (source pin) and `tests/test_ev15b7_local_without_key.py` under `.venv-ocr`.
- **EV-15B-8B coverage limitation sentences (Icelandic/English):** `cd bim_review_engine; python -m pytest tests/test_ev15b8b_text.py tests/test_ev15b2_text.py tests/test_ev15b2b_adaptive_text.py tests/test_ev15b2_locale_plumbing.py tests/test_ev15b3a_report_pdf.py tests/test_ev15b3b_report_pdf.py tests/test_ev15b3c_report_pdf.py tests/test_ev15b3d_report_pdf.py tests/test_ev15b4a_assistant_english.py tests/test_ev15b4b_assistant_english.py tests/test_ev15b4c_assistant_english.py tests/test_ev15b4d_assistant_english.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev11a_identity_coverage.py tests/test_construction_review_26_raster_coverage_truth.py tests/test_ocr_integration.py tests/test_offline_core1.py tests/test_offline_core1_fixture.py tests/test_construction_review_17_feature_span.py tests/test_construction_review_19_geometry_first.py tests/test_adaptive_engine_2a_measurement_subject.py tests/test_core3af_failure_propagation.py -q`; `cd desktop; npm run test:i18n-parity`. `tests/test_ev15b8b_text.py` compares 17 synthetic branch cases in `locale="en"` to a golden captured before the conversion (all 32 sentences exercised; one case runs several sentences with counts above one), asserts the Icelandic output contains no English sentence, that every new key's English has no Icelandic letter, that no `page(s)`-style plural appears in the Icelandic templates, and that the measurement description composes grid/feature/generic forms. `python tools/ev15b_catalogue_snapshot.py --check` freezes 1,881 keys.
- **EV-15B-8J every identity reader uses the effective view:** `cd bim_review_engine; python -m pytest tests/test_ev15b8j_identity_readers.py tests/test_ev15b8e_review_probes.py tests/test_ev9f_identity_guard.py tests/test_ev15b8d_ocr_identity_guard.py -q`. The new file's tripwire scan reads every `bim_engine/*.py`, flags any module that selects or subscripts `full_identifier` / `normalized_identifier` / `titleblock_identifier`, and fails a module that is neither routed through the `identity_guard` effective-view helpers nor named in `RAW_READER_ALLOWLIST` with a reason (a synthetic new SQL, `SELECT *` and `get_identity_for_page` reader proves the scanner fires); its reader tests reject a page with an OCR-gate-rejected number in the same database for the drawing model, index-coverage rows, input accountability, cross-drawing node, coverage counts and known visual identifiers. The six EV-15B-8E F3 strict xfails in `test_ev15b8e_review_probes.py` are now plain passing tests. Before/after census (`python` driver in `%TEMP%\kilo\EV-15B-8J`, base `c265a9e` vs the new tree, disposable sqlite-backup copies, 41 distinct families / 5,171 pages): 40 silent roots identical in findings, references, edges, drawing-set labels and the normalised contract, the one firing root lost and gained no finding, 0 findings added; counts in `snapshots/ev11/results_8j_census.json`. Frozen phase-5H/5I hash guards: `python -m pytest tests/test_phase5i_frozen_artifacts.py tests/test_phase5j1_corrections.py -q`.
- **EV-15B-7 scan identity and no-key proof:** `cd bim_review_engine; ..\.venv-ocr\Scripts\python.exe -m pytest tests/test_ev15b7_scan_identity.py tests/test_ev15b7_local_without_key.py tests/test_ev15b7_services_status.py -q` (no OCR runtime needed) and, under `.venv-ocr`, `tests/test_ocr_stage3_real.py` (23 pass; about 12 minutes; the OCR identity tests are the product gate for scanned sheets). Release-gate rule update: the isolated suite under `.venv-ocr` must now have **0** failures (the 12 historical stage-3 failures are fixed); a failure in `test_ocr_stage3_real.py` is a regression.
- **EV-15B-6 acceptance:** the isolated suite under `.venv-ocr` (`tools/run_suite_isolated.py --json`) gave 12 known failures, all in `test_ocr_stage3_real.py` (fixed by EV-15B-7: now 0); the v19 upgrade proof and the native acceptance run on disposable copies only (`docs/deepseek/reports/EV-15B-6.md`). A source/dev app needs `BIM_V2_DEV=1`, `BIM_V2_SYNTHETIC_ROOTS` and `.venv-ocr` as `BIM_PYTHON`, or it reports OCR unavailable although the shipped product has it.
- **EV-15B-5 desktop English engine text:** `cd desktop; npm run test:engine-text` (picker, English-only-when-it-exists, fallback, any-candidate rule, fallback counts from the contract's `english_text`, source pins that Results/Review/the wizard use the picker and the assistant context does not, and that the old "stays Icelandic" notices are gone); run the usual desktop set too (`typecheck`, `test:i18n-parity` 1,691 keys, `test:language-switch`, `test:localization`, `test:assistant`, `test:assistant-context`, `test:assistant-state`, `test:layout` 162, `test:layout:browser`, `test:split-layout`, `test:format`, `test:review-draft`, `test:review-list`, `test:previous-decision`, `test:viewer-focus`, `test:ev14c` 33, `test:wizard`).
- **EV-15B-4c assistant English part 3 (findings, drawings, comparison and chain-member answers):** `cd bim_review_engine; python -m pytest tests/test_ev15b4c_assistant_english.py tests/test_ev15b4b_assistant_english.py tests/test_ev15b4a_assistant_english.py tests/test_wp6_review_assistant.py tests/test_core_ai_6_context_assistant.py tests/test_ev14b_review_probes.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b2_locale_plumbing.py -q` (the new file must also be run with the 4a and 4b files in both orders: the message registry is process-global). The new file asserts the 101-case pre-conversion Icelandic golden (`tests/golden/ev15b4c_assistant_is.json`: every branch of the nine converted builders, status labels, line helpers, item projections, and the published questions on the EV-15B-4a, WP6 and CORE-AI-6 fixtures) byte-identically, English for every answer with only the declared Icelandic finding-text gaps, the chain-member missing-English count appearing once in English and never in Icelandic, English item text with the Icelandic fallback when the contract has no English message, the localised unknown-drawing placeholder leaving a real identifier untouched, the interface review-status vocabulary and the comparison-group labels. `python tools/ev15b_catalogue_snapshot.py --check` freezes 1,751 keys; `ASSISTANT_VERSION` stays 1.4.0.
- **EV-15B-4b assistant English part 2 (overview and coverage answers):** `cd bim_review_engine; python -m pytest tests/test_ev15b4b_assistant_english.py tests/test_ev15b4a_assistant_english.py tests/test_wp6_review_assistant.py tests/test_core_ai_6_context_assistant.py tests/test_ev14b_review_probes.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b2_locale_plumbing.py tests/test_generalization_4h_authority.py tests/test_post_install_presentation_truth.py -q`. The new file asserts the 127-case pre-conversion Icelandic golden (`tests/golden/ev15b4b_assistant_is.json`: every overview branch, all coverage labels and page phrases, scope warnings, source freshness, engineering-gap labels, comparison breakdown/qualifier, every OCR/VLM/why-not-compared/limitation branch, and the published questions on the EV-15B-4a, WP6 and CORE-AI-6 fixtures) byte-identically, English for every produced text with only the declared contract-text gap, the contract `note_is`/`note_en` pair rendering the local-VLM note in English, and `answer`/`warnings` for the five wired intents. `python tools/ev15b_catalogue_snapshot.py --check` freezes 1,666 keys; `ASSISTANT_VERSION` stays 1.4.0.
- **EV-15B-3d PDF English part 4 (AI section, input accountability, management report, footers):** `cd bim_review_engine; python -m pytest tests/test_ev15b3d_text.py tests/test_ev15b3d_report_pdf.py tests/test_ev15b3a_text.py tests/test_ev15b3a_report_pdf.py tests/test_ev15b3b_text.py tests/test_ev15b3b_report_pdf.py tests/test_ev15b3c_text.py tests/test_ev15b3c_report_pdf.py tests/test_ev15b0_catalogue_integrity.py -q`. `test_ev15b3d_text.py` asserts 30 pre-conversion branches (all seven AI provider states plus the external/offline sub-branches, input accountability with 3/45/no deviation rows, 17 management variants, four footer/Verkís variants, the localised drawing-set failure reason) byte-identical in Icelandic and Icelandic-letter-free in English outside declared data text (the synthetic limitation sentences and the product/company proper names); it also asserts the claim-bearing English sentences (AI conclusions, management zero-suggestions/non-assertion wording, human-review statement, closing limitations paragraph) and the footer/page-marker catalogue. `test_ev15b3d_report_pdf.py` compares both report kinds on the phase-5D fixture to a pre-conversion golden and renders detailed and management reports in both languages (English management narrative, AI table, footers and `Page X of Y`; Icelandic wording preserved; no `/Lang` entry). `python tools/ev15b_catalogue_snapshot.py --check` freezes 1,483 keys.
- **EV-15B-3c PDF English part 3 (cover, issue groups, package review, finding blocks):** `cd bim_review_engine; python -m pytest tests/test_ev15b3c_text.py tests/test_ev15b3c_report_pdf.py tests/test_ev15b3b_text.py tests/test_ev15b3b_report_pdf.py tests/test_ev15b3a_text.py tests/test_ev15b3a_report_pdf.py tests/test_ev15b0_catalogue_integrity.py tests/test_phase5d_report.py tests/test_core_reports_1_consistency.py tests/test_presentation_is.py tests/test_v2_comparison_pipeline.py tests/test_v2_native_specification_comparison.py tests/test_core_q12_grid_correspondence.py tests/test_core_q7_comparison_relationship_truth.py tests/test_core3b_cross_revision.py tests/test_core3bp_pdf_truth.py tests/test_core3af_failure_propagation.py tests/test_phase27_pdf_localization.py tests/test_pdf_template.py tests/test_report_terminology.py tests/test_report_export_honesty.py tests/test_construction_review_8_foundation.py tests/test_ev11a_identity_coverage.py tests/test_offline_core2rf.py -q`. `test_ev15b3c_text.py` asserts 37 pre-conversion branches (cover variants, comparison subjects, category rows, issue-group rows and sections, occurrence index, package summary/section/images, finding blocks with chain/cross-view/revision evidence, evidence text/images) byte-identical in Icelandic and Icelandic-letter-free in English, plus claim checks (package non-assertion, "not each an independent design defect", "no coordinates are invented", "not a confirmed design defect", "requires human engineering review"). `test_ev15b3c_report_pdf.py` compares both report kinds on the phase-5D fixture to a pre-conversion golden and renders detailed and management reports in both languages with injected issue groups and a drawing-set review (English cover/finding/issue/package labels, Icelandic counterparts absent; Icelandic wording preserved; no `/Lang` entry). `python tools/ev15b_catalogue_snapshot.py --check` freezes 1,307 keys.
- **EV-15B-3b PDF English part 2 (comparison text, technical body):** `cd bim_review_engine; python -m pytest tests/test_ev15b3b_text.py tests/test_ev15b3b_report_pdf.py tests/test_phase5d_report.py tests/test_core_reports_1_consistency.py tests/test_presentation_is.py tests/test_v2_comparison_pipeline.py tests/test_v2_native_specification_comparison.py tests/test_core_q12_grid_correspondence.py tests/test_core_q7_comparison_relationship_truth.py tests/test_core3b_cross_revision.py tests/test_core3bp_pdf_truth.py tests/test_core3af_failure_propagation.py tests/test_phase27_pdf_localization.py tests/test_pdf_template.py tests/test_report_terminology.py tests/test_report_export_honesty.py tests/test_construction_review_8_foundation.py tests/test_ev11a_identity_coverage.py tests/test_offline_core2rf.py tests/test_ev15b0_catalogue_integrity.py -q`. `test_ev15b3b_text.py` asserts 64 pre-conversion comparison-branch cases (reading, side label, duplicate submission, grid correspondence, location, basis, detail rows, coverage page text, scope/inclusion labels) byte-identical in Icelandic and Icelandic-letter-free in English, with claim checks (possible inconsistency, not a confirmed design defect, not a confirmed physical grid line, not engineering approval, stale marked). `test_ev15b3b_report_pdf.py` compares both report kinds on the phase-5D fixture to a pre-conversion golden and renders a synthetic 3-comparison report in both languages (English headings/rows, Icelandic counterparts absent). `python tools/ev15b_catalogue_snapshot.py --check` freezes 1,001 keys.
- **EV-15B-3a PDF English part 1 (locale, findings, limitations, execution status):** `cd bim_review_engine; python -m pytest tests/test_ev15b3a_text.py tests/test_ev15b3a_report_pdf.py tests/test_phase5d_report.py tests/test_core_reports_1_consistency.py tests/test_report_terminology.py tests/test_report_export_honesty.py tests/test_construction_review_8_foundation.py tests/test_ev11a_identity_coverage.py tests/test_offline_core2rf.py -q`. `test_ev15b3a_text.py` asserts 115 pre-conversion branch cases for `_limitations` (base/provider origin, every coverage-promotion, cross-view, native-comparison and cross-revision branch, freshness, V2, inventory, package review, V1 lines), `_execution_status_projection`/`_v1_visual_callout` (every V1/V2/raw status and coverage-gap composition), `_provider_limitation_lines`/`_provider_mode_label` and `_source_verification_callout`; Icelandic is byte-identical and every English rendering has no Icelandic-only letter, with explicit claim checks. `test_ev15b3a_report_pdf.py` rebuilds both report kinds on the phase-5D fixture and compares the extracted text to a pre-conversion golden (normalised clock/run-id tokens), and proves the English detailed report uses stored English finding text, falls back to Icelandic once with a counted notice, renders the English limitations, and that the management labels are English and no `/dev/lang` marker is added (`doc.xref_get_key(..., "Lang") == "null"`). `python tools/ev15b_catalogue_snapshot.py --check` freezes 528 keys.
- **EV-15B-2b adaptive-control coverage text:** `cd bim_review_engine; python -m pytest tests/test_ev15b2b_adaptive_text.py tests/test_adaptive_analysis.py tests/test_adaptive_engine_2a_measurement_subject.py tests/test_duplicate_dimension.py tests/test_ev15b2_text.py tests/test_ev15b2_locale_plumbing.py tests/test_ev15b1c_finding_text.py tests/test_ev15b1c_every_persisted_text_has_a_message.py tests/test_ev15b1a_rule_text.py tests/test_ev15b1b_finding_text.py tests/test_ev15b0_native_comparison_text.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b0_end_to_end.py -q`. The new file asserts 11 pre-conversion goldens (every `_plan_limitations` branch, the two computed contract sentences with/without stored limitations, none, and two real analysed runs with a persisted plan), English for every `ad.*` template with all coverage caveats kept, and the "segment dimension" term; it also runs a full planning -> detection -> contract English pass and a fresh-process contract read that proves the stored plan limitation resolves English from `message_index`. `python tools/ev15b_catalogue_snapshot.py --check` freezes 405 keys.
- **EV-15B-2 coverage, contract notes and evidence labels (computed on read):** `cd bim_review_engine; python -m pytest tests/test_ev15b2_text.py tests/test_ev15b2_locale_plumbing.py tests/test_ev15b1c_finding_text.py tests/test_ev15b1c_every_persisted_text_has_a_message.py tests/test_ev15b1a_rule_text.py tests/test_ev15b1b_finding_text.py tests/test_ev15b0_native_comparison_text.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b0_end_to_end.py -q` (241 passed). `test_ev15b2_text.py` asserts 27 pre-conversion goldens for every coverage branch (identity low with/without the identity guard, all six producer limitation groups), the contract notes and analysis limitations of six source-freshness states, every reference-resolution label/note, the five visual assessment labels, the project-metadata labels/notes/warnings and the drawing-set siblings; `locale="en"` renders English with no Icelandic letters; unknown locales equal Icelandic; and the additive contract siblings (`title_en`/`summary_en`/`reason_en`/`note_en`) are present. `test_ev15b2_locale_plumbing.py` also proves the bridge `project-metadata --locale en` path (and rejects `de`). `python tools/ev15b_catalogue_snapshot.py --check` freezes 396 keys. Existing text-pinning suites to run: `tests/test_ev11a_identity_coverage.py`, `tests/test_core_reports_1_consistency.py`, `tests/test_wp6_review_assistant.py`, `tests/test_project_metadata*.py`, `tests/test_drawing_set_review.py`, `tests/test_construction_review_7_dimension_chain.py`, `tests/test_construction_review_8_foundation.py`, `tests/test_construction_review_10_opening_schedule.py`, `tests/test_construction_review_26_raster_coverage_truth.py`, `tests/test_dimension_chain_member.py`, `tests/test_phase4e4_contracts.py`; Rust `cargo test` for the locale argument threading.
- **EV-15B-1c remaining persisted producers (batch C):** `cd bim_review_engine; python -m pytest tests/test_ev15b1c_finding_text.py tests/test_ev15b1c_every_persisted_text_has_a_message.py tests/test_ev15b1a_rule_text.py tests/test_ev15b1b_finding_text.py tests/test_ev15b0_native_comparison_text.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b0_end_to_end.py tests/test_ev15b2_locale_plumbing.py -q`. The EV-15B-1c file asserts 17 pre-conversion branch goldens (R-J3 with/without schedule, R-J2 with/missing identifiers, R-J1 native/raster, R-J7 ends/selected anchor, the three stored scope-note variants, four V2 materialisation branches, five issue-group subjects, every drawing-set category title/summary/checked/resolve sentence plus the reason map); an English render for every produced text; no Icelandic-only letters in the English templates; denial and confirm/defect guards; four rule-title drift guards; and the `type_level_scope_note_en` contract sibling. The sweep file runs the cross-view, cross-revision, duplicate-submission and rule fixtures and requires a stored message with no `untranslated` fragment for every persisted `*_is` text and `english_text.icelandic_only == 0`. The Icelandic census for this slice covered 13 focused files (523 findings, 0 differences); `python tools/ev15b_catalogue_snapshot.py --check` now freezes 295 keys.
- **EV-15B-1b dimension and property text (batch B):** `cd bim_review_engine; python -m pytest tests/test_ev15b1b_finding_text.py tests/test_ev15b1a_rule_text.py tests/test_ev15b0_native_comparison_text.py tests/test_ev15b0_end_to_end.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b2_locale_plumbing.py -q`. The EV-15B-1b file asserts 26 pre-conversion branch goldens for `build_dimension_candidate` (specification/measured, native/model/OCR/annotation authority, all five property labels plus fallback, missing mark, fractional delta), the project-property candidates (level, concrete cover, unmapped property, missing target, missing delta, empty mark, same-page conflict, minority project number) and R-J4 (width/height, fabrication/hole basis); an English render for every produced text; no Icelandic-only letters in the English templates; a denial guard; and that the enriched findings of `test_core3b_cross_revision`, `test_core3a_cross_view` and `test_generalization_4a_duplicate_submission` store no `untranslated` fragment. The Icelandic census for this slice covered 16 focused files (281 findings, 0 differences); `python tools/ev15b_catalogue_snapshot.py --check` now freezes 187 keys.
- **EV-15B-1a core rule text (batch A):** `cd bim_review_engine; python -m pytest tests/test_ev15b1a_rule_text.py tests/test_ev15b0_native_comparison_text.py tests/test_ev15b0_end_to_end.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b2_locale_plumbing.py -q`. The EV-15B-1a file asserts 15 pre-conversion branch goldens (R-A1, R-B1, R-D1 missing/malformed/foreign-typo, R-E1 plain/unread-project/overlapping-submission, R-E2, R-F1, R-H1 structure/prefix, R-I1, R-J6), an English render for every produced text (R-D2 through the CR6 harness), no Icelandic-only letters in the English templates, a denial-preservation guard and the persisted `message_index` rows of a real rule finding. The Icelandic census for this slice covered 30 focused files (409 findings, 0 differences); follow the EV-15B-0 census procedure when converting another producer. `python tools/ev15b_catalogue_snapshot.py --check` now freezes 131 keys.
- **EV-15B-0 bilingual message mechanism:** `cd bim_review_engine; python -m pytest tests/test_ev15b0_native_comparison_text.py tests/test_ev15b0_end_to_end.py tests/test_ev15b0_catalogue_integrity.py tests/test_ev15b2_locale_plumbing.py -q` (Icelandic goldens, English checks, fresh-process contract, v18-to-v19 migration, rollback requeue, locale plumbing); text census: `EV15B_TEXT_DUMP=<file> python -m pytest <file>` before and after a conversion, then `python tools/ev15b_text_census_compare.py before after` (0 differences required); `python tools/ev15b_catalogue_snapshot.py --check`. Isolated suite 3,850 passed / 38 skipped / 12 known failures.
- **EV-15A-N-R reviewer corrections (not natively verified):** the Settings overlay closes only for a backdrop click, `projects.listTitle` replaces the hard-coded list title, the review pane titles carry a tooltip; asserted in `test:language-switch` (section 6); i18n tables are now 1,688 keys. Check them in the installed acceptance.
- **EV-15A-N native DEV acceptance of the language switch:** `cd desktop; npm run typecheck; npm run test:layout; npm run test:localization; npm run test:i18n-parity; npm run test:language-switch; npm run test:ev14c; npm run test:settings-remove; npm run test:review-draft; npm run test:previous-decision; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context; npm run build`. Native proof: the `snapshots\phase1v\tools\launch_gui.ps1` recipe was followed by launching `desktop` `npm run tauri dev` with `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` under `%TEMP%\kilo\ev15\gui`, `BIM_DEBUG_WS_PORT=9367`, exactly one `http://127.0.0.1:1420/` target verified before input, and synthetic PDFs only; roles were driven via CDP (`Page.captureScreenshot`, `Runtime.evaluate`) and the app's own native folder/save dialogs (process-owned, restricted to the disposable root). 15 of 17 cases ran: Icelandic first launch/switch back, English after restart, draft preserved and failed-flush abort, stored credential and python path untouched, decision unchanged across a switch, a carried `needs` decision confirmed with the Icelandic note in `review_events`, both PDF kinds in both interface languages, and F2/F3/F4. Case 8 failed first (the drawer closed before the in-place notice) and passes after the bounded `stopBubbledDrawerClose` fix; case 14's failed-removal discard stays discarded in-session but a reload resurrects the stored copy (reported). Case 16 and case 17 are NOT RUN (not constructible through the UI). Untranslated in English mode: `Verkefnalisti (N)` and the dev-only V2 DEV page; the two Review pane titles clip in English. No Rust, engine, schema or version change. See `docs/deepseek/reports/EV-15A-N.md`.

- **EV-15A-F language switch safety:** `cd desktop; npm run typecheck; npm run test:language-switch; npm run test:i18n-parity; npm run test:layout; npm run test:localization; npm run test:ev14c; npm run test:assistant; npm run test:review-draft; npm run test:settings-remove; npm run test:previous-decision; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context; npm run test:viewer-focus; npm run test:bulk-review; npm run test:evidence-context; npm run test:review-status; npm run test:review-list`. `test:language-switch` runs `scripts/language_switch_safety_test.mjs` against the pure `src/language_switch.ts` and `src/assistant_examples.ts`: the dirty guard (clean, changed path, typed API key, whitespace-only key and path), the switch sequence (a failed draft flush saves nothing, applies nothing and leaves the persisted locale unchanged; a failed locale save applies nothing; the success order is flush, save, apply, reload), the resume toast (pinned Icelandic sentence still in `state.ts`, English branch via `state.resumeRequested`) and the assistant chips (display label follows `is`/`en`, the sent question is the Icelandic `tIs` text for every chip, and the engine fallback is unchanged). No Rust change; no native GUI run.

- **EV-15A desktop interface language (Icelandic/English):** `cd desktop; npm run typecheck; npm run test:i18n-parity; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context; npm run test:previous-decision; npm run test:review-draft; npm run test:settings-remove; npm run test:localization; npm run test:review-status; npm run test:review-list; npm run test:viewer-focus; npm run test:bulk-review; npm run test:evidence-context; npm run test:ev14c`; `cd src-tauri; cargo test`. `test:i18n-parity` runs `scripts/i18n_parity_test.mjs` and `scripts/i18n_glossary_test.mjs`: identical `is`/`en` key sets (1,683 keys), identical `{placeholders}`, no empty value, identical `presentation_is.json`/`presentation_en.json` key paths, `normalizeLang` cases, fallback to Icelandic for a missing English key, `tIs` unaffected by the active language, no Icelandic-only letters in English values (product name and language name excepted), and the glossary check that `ábending` is never strengthened into an error/defect and `staðfest` always maps to confirm. Rust adds `settings::tests::locale_accepts_only_is_and_en` (192 unit tests, 3 integration). No native GUI run: the toggle, reload and long-string clipping are part of the native acceptance. See `docs/deepseek/reports/EV-15A.md`.

- **EV-14G desktop release fixes (EV-14C findings):** `cd desktop; npm run typecheck; npm run test:ev14c; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context; npm run test:previous-decision; npm run test:review-draft; npm run test:settings-remove; npm run test:localization; npm run test:review-status; npm run test:review-list; npm run test:viewer-focus; npm run test:bulk-review; npm run test:evidence-context`. `test:ev14c` (`node --experimental-transform-types scripts/ev14c_review_probes.mjs`) is now part of the gate: `EXPECTED_DEFECTS` is empty and the five EV-14C expected-defect probes are ordinary passes (status-less previous-decision prefill, nullable `PreviousDecision.status`, discard surviving a failed storage remove, no recovery for a project that is no longer selected, distinct AI-key removal confirmation); the script adds the null `chain_member` rendering probe, the localized-contract-error and localized-bridge-error probes, and the resume re-indexing notice probe (33 passed, 0 failed, 0 unexpected passes). Unit additions: null/empty/unknown status has no prefill while rejected/resolved still does (`test:previous-decision`), a failed draft removal is reported (`test:review-draft`), and `click-remove`, `click-remove` never deletes plus a distinct confirm element (`test:settings-remove`). No native GUI run: layout, DOM event order and the real WebView2 storage-failure path are not exercised. See `docs/deepseek/reports/EV-14G.md`.

## 1. Test layers

The 18 known baseline failures are classified in `docs/BASELINE_TEST_FAILURES.md`: 16 are
environment-bound (the CR-29 worker and CR-27 raster files pass under `.venv-ocr`) and 2 are
the deterministic Verkís OCR identity-authority refusals; a new failure outside that table
fails the gate.

- **EV-13B title-block prior attribution:** `cd bim_review_engine; ..\.venv-ocr\Scripts\python.exe tools\ocr_prior_attribution.py --mode baseline --output-dir "%TEMP%\kilo\EV-13B\baseline"`; counterfactual copies with `--mode prepare` then `--mode counterfactual` under `BIM_ENGINE_ROOT` (disposable `%TEMP%` package copy only); `python -m pytest tests/test_ocr_prior_attribution.py -q`. Measures printed-block/prior geometry, inspection and crop size, closed-list cause classes and the cost delta; writes fractions and classes only; see `docs/deepseek/reports/EV-13B.md` and `snapshots/ev11/results_13b.json`. Neighbours: `tests/test_ocr_identity_probe.py`, `tests/test_generalization_3_identity.py`, `tests/test_real_drawing_verkis_regression.py`.
- **EV-13A OCR identity-authority diagnosis:** `cd bim_review_engine; ..\.venv-ocr\Scripts\python.exe tools\ocr_identity_probe.py --output-dir "%TEMP%\kilo\EV-13A\run"`; `python -m pytest tests/test_ocr_identity_probe.py -q`; neighbours `tests/test_generalization_3_identity.py tests/test_real_drawing_verkis_regression.py tests/test_ev9f_identity_guard.py`. The DEV probe reproduces the 12 failing Stage 3 cases and the strict-xfail Verkís fixture on disposable data and writes counts, booleans and closed-list classes only; see `docs/deepseek/reports/EV-13A.md` and `snapshots/ev11/results_13a.json`.

| Layer | Command | Notes |
|---|---|---|
| **EV-14F release fix (Python engine)** | `cd bim_review_engine; python -m pytest tests/test_ev14a_review_probes.py tests/test_ev14b_review_probes.py tests/test_ev9e_identity_scope.py tests/test_ev9f_identity_guard.py tests/test_review_carry.py tests/test_core_reports_1_consistency.py tests/test_phase5d_report.py tests/test_phase4e4_contracts.py tests/test_bridge_commands.py tests/test_phase5i_frozen_artifacts.py -q`; full isolated gate `python tools/run_suite_isolated.py --json <temp>.json` | The two probe files are now plain tests: no strict xfail remains from EV-14A/EV-14B (the only remaining strict xfail in the Python tree is the Verkís merged-label one). R-E1 3.3.2: the EV-14A shape reports one finding with `unknown_project_pages == 2`, all-unread is one finding, one unread page still joins both project groups, one read project plus unread pages is one finding, and unaffected shapes keep frozen fingerprints. The fuzz asserts 74 of 220 rows reach the classifier (the original probe was 0 of 220 and proved nothing); determinism asserts R-E1/R-H1/R-I1 fire. Non-finite R-J7 values become null/`—` in the contract and both reports; the detailed report prints the folder name only and carries every coverage limitation; a junction and a drive-relative path are refused; the recovery commands leave paused/stopped/completed/failed and live-lease running runs byte-identical. See `docs/deepseek/reports/EV-14F.md` |
| Python unit + integration | `cd bim_review_engine; python -m pytest tests -q` | Offline and deterministic by default |
| GENERALIZATION-1 identifier authority | `cd bim_review_engine; python -m pytest tests/test_generalization_1_identity.py -q` | UUID/GUID file stems and printed tokens never become drawing identifiers; short, structured, dotted, Icelandic-producer and Tekla identifiers are preserved. Regression for the real-corpus false duplicate/set-convention findings |
| GENERALIZATION-2 layout-adaptive identity | `cd bim_review_engine; python -m pytest tests/test_generalization_2_identity.py tests/test_rules_phase3.py -q` | Field-only numeric-pair/numeric/bare/dotted/prefixed/compact grammars, UUID refusal in field context, filename refusal of ambiguous grammars, prose guard against revision-table titles, secondary sheet-code capture, R-H1 multi-series structure, R-E1 set-wide-number reconciliation |
  | GENERALIZATION-3 adaptive native/OCR identity | `cd bim_review_engine; python -m pytest tests/test_generalization_3_identity.py tests/test_ocr_fusion.py tests/test_ocr_remediation.py tests/test_ocr_integration.py tests/test_ocr_policy.py -q`; `cd desktop; npm run test:evidence-context` | Four-quarter-turn identity consensus, corrupt-native OCR triggering, expanded title-block crop, above/inline-left/page-frame value slots, field-only composite grammars, OCR label wildcard, `ocr_supported` authority qualification, fail-closed unqualified OCR, and project+run PDF-pane generation isolation. Real raster/broken-font corpus reruns are recorded in `GENERALIZATION_3_VALIDATION_RESULTS.md`; the native Tauri viewer and 44-sheet reference rerun are NOT VERIFIED |
  | GENERALIZATION-3F OCR performance and identity authority | `cd bim_review_engine; python -m pytest tests/test_generalization_3_identity.py tests/test_core_q3_view_label_classification.py tests/test_ocr_integration.py tests/test_indexing.py -q`; `cd desktop; npm run typecheck; npm run test:evidence-context` | Page-oriented two-stage quarter-turn plan, weak-stage four-turn fallback, dual right-edge title-block priors, strong-content threshold, native/title-block-only identity runs, body-tile OCR refused as identity authority. Controlled cold fixture: 862.3 s → 461.0 s `index` wall, 168 → 130 inferences, 7/8 correct identities, 0 wrong, 1 abstention. No blind holdout; native Tauri journeys and the 44-sheet reference remain NOT VERIFIED. See `GENERALIZATION_3F_ACCEPTANCE.md` |
| GENERALIZATION-3R rotation, OCR retention and native viewer | `cd bim_review_engine; python -m pytest tests/test_visual_rendering.py tests/test_ocr_fusion.py tests/test_offline_core1.py tests/test_phase5h_quality_safeguards.py tests/test_phase5i_frozen_artifacts.py -q`; `.venv-ocr\Scripts\python.exe snapshots\generalization_3r\tools\verify_rotation_and_markers.py ...`; `.venv-ocr\Scripts\python.exe snapshots\generalization_3r\tools\analyze_ocr_annotation_delta.py ...`; isolated Tauri/WebView2 app + `node snapshots\generalization_3r\tools\native_viewer_isolation_probe.mjs ...` | Page rotation is restored after every frame/render (0/90/180/270, reverse/repeated order, exact stored↔pixel round-trip); engineering OCR span direction comes from the stored polygon while identity fusion keeps its established projection; title-block roles no longer consume the bounded span budget and a suppressed body duplicate inherits overlapping OCR-only evidence; INDEX_RULE_VERSION 2.9.7. Real 44-sheet regression is not claimed. Native: 8/8 journeys (A→B→A rapid switch, finding switch, missing target, single/bulk review navigation, same-project run switch), 0 console/page/request errors. OCR: 48→67 advisory annotations, one rotated recognition (`9600`→`0096`) remains; 5/6 + 2/2 identities, 0 wrong. See `GENERALIZATION_3R_CLOSURE.md` |
| ADAPTIVE ENGINE-1 evidence planner and R-I1 | `cd bim_review_engine; python -m pytest tests/test_adaptive_analysis.py tests/test_duplicate_dimension.py -q`; `python snapshots\adaptive_engine_1\tools\build_synthetic_families.py`; `python snapshots\adaptive_engine_1\tools\evaluate_adaptive.py --db <disposable-copy.sqlite3> --label <label> --out <json> [--detect]` | Production-PDF equal/conflicting/far/no-scale/no-footprint cases; canonical detection persistence of the R-I1 inquiry; planned/outcome-recorded plan events; contract and both PDF report sources; legacy-run absence; eight production-shaped synthetic families (including rotated and raster-only). Real-corpus evaluation is non-blind on disposable copies of the 44/116 databases and never touches installed data. See `ADAPTIVE_ENGINE_1_ACCEPTANCE.md` |
| ADAPTIVE ENGINE-2A generalized measurement subject | `cd bim_review_engine; python -m pytest tests/test_adaptive_engine_2a_measurement_subject.py -q`; focused neighbours `tests/test_dimension_annotations.py tests/test_engineering_subject_association.py tests/test_generalization_4c_subject_binding.py tests/test_generalization_4d_leader_component.py tests/test_core_q10_grid_axes.py tests/test_core_q2_subject_identity.py -q` | 12 production-path tests: a native grid-axis span reaches stage E with a value-independent page-scoped identity; missing axes, inset/face, ambiguous axis, missing scale and geometric coincidence are refused/withheld; equal values on different pairs stay distinct; conflicting values on one pair admit only the geometric match; rotation keeps stored-frame coordinates; an existing closed-footprint subject wins and the grid candidate is competing evidence; restart persistence; normal full analysis, contract coverage and both PDFs. Real 44-sheet evaluation: 75 admitted / 69 distinct / 19 pages, 60 withheld, 13 equal comparisons and 1 finding unchanged. The evaluation is non-blind; 32 confirmed spans are withheld because the existing stage-D rule is not qualified. See `ADAPTIVE_ENGINE_2A_ACCEPTANCE.md` |
| PHASE 3A / 3A-F previous-decision carry projection | `cd bim_review_engine; python -m pytest tests/test_review_carry.py -q`; OCR timeout check `.venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_29_ocr_timeout.py -q` (system python is an environment-bound failure); every file importing `review_contract` or pinning `CONTRACT_VERSION` must be re-run in a fresh process after a version bump | 27 production-path tests: identical accepted/deferred are candidates; rejected/resolved need confirmation; an unreviewed predecessor has no entry; an unrelated extra sheet keeps an evidence-local candidate; a changed sheet with the same R-D1/R-E1 fingerprint but different evidence pages is `evidence_changed`; R-D1/R-E1/R-H1 identical evidence is `context_unproven`; rule/rule-set/index/engine differences and missing metadata are truthful; machine-only history is ignored; current-reviewed, current-stale, unavailable pointers and the 3-link display chain are covered; visual findings are covered; a byte-identical before/after hash proves no review state is written; two builds are identical; verified-current sources permit a candidate, while every non-current contract state (`changed`/`missing`/`unreadable`/`unverified`/`unavailable`) and a missing freshness argument are `current_source_unverified` without overwriting another existing reason; a 3000-finding synthetic contract measured median 167.2/193.0 ms, p90 284.3/217.9 ms and max 325.6/247.2 ms added carry latency over seven alternating pairs in two final-tree runs (all medians < 300 ms and maxima < 1000 ms); cProfile found no >30% hotspot. `CONTRACT_VERSION` **1.61.0**, `REVIEW_CARRY_VERSION` **1.0.0**. See `PHASE3A_ACCEPTANCE.md` |
| CONSTRUCTION REVIEW-5 advisory OCR documentary evidence | `cd bim_review_engine; python -m pytest tests/test_construction_review_5_ocr_documentary.py tests/test_construction_review_4_body_references.py -q`; real local-OCR proof `.venv-ocr\Scripts\python.exe snapshots\core_q8\tools\reference_run.py --source-root <case> --data-dir <disposable> --out <json> --ocr` then `snapshots/construction_review_5/tools/page_inventory.py` and `snapshots/construction_review_5/tools/build_evaluation.py`; `cd desktop; npm run typecheck` | 9 CR5 tests prove the advisory boundary (corroboration/native-vs-OCR tier, not-present is not missing, OCR-tolerant cue, title-block/low-confidence exclusion, current-generation scope, no-current-pass, coverage projection) and 11 CR4 tests include three Phase F guards (foreign series external, no partial `C50.003`/`C50.0031` match, ambiguous exact reference not missing). Real 20-page structural/plumbing OCR run: 2,215 lines, 19 printed identities (9 OCR-supported), 2 corroborated A2-series candidates, 15 references/1 R-D1/0 comparisons unchanged. The projection is read-only and creates no reference/finding/relationship/comparison. Raster geometry is DEFER. Evaluation is non-blind; installed GUI, native Save As, 200-sheet and OCR resume are not verified. See `CONSTRUCTION_REVIEW_5_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-6 scalable OCR acquisition and documentary action** | `cd bim_review_engine; .venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_6_ocr_documentary.py tests/test_ocr_integration.py tests/test_ocr_engine.py tests/test_ocr_policy.py tests/test_construction_review_5_ocr_documentary.py -q`; profiling `.venv-ocr\Scripts\python.exe snapshots\construction_review_6\tools\profile_ocr.py --source <case> --data-dir <disposable> --mode cold --out <json>` then `--mode warm --run-id <id>`; full pipeline `--offline-ocr` index/reconcile/detect/review-contract | 10 CR6 tests: repeat-observation qualification on two distinct pages; refusals for one page, confidence < 0.90, implicit cue, not-present target and competing target; OCR-supported target reported as `ocr` never native; the `R-D2` inquiry carries two source bboxes plus the target and creates no reference/relationship/comparison; no-OCR is `not_applicable`; review-contract OCR locations are `approximate` with `evidence_origin=ocr`; adaptive R-D2 selection only on OCR body text. Measured cold index 696.51 s → 518.43 s (−25.6%), 291 → 201 inferences, warm 3.77 s/0 inferences; title-block lines, 19 identities, 15 references and 2 documentary candidates preserved. Real 20-page run: one qualified `A2 007` reference, one `R-D2` inquiry, one `R-D1` `B2011` inquiry, 0 comparisons. Real 39-page plumbing/electrical: R-D2 not applicable, four R-D1 inquiries. Native Tauri/WebView2 GUI NOT VERIFIED. See `CONSTRUCTION_REVIEW_6_ACCEPTANCE.md` |
| **EV-9A rule-layer precision fixes** | `cd bim_review_engine; python -m pytest tests/test_references.py tests/test_construction_review_4_body_references.py tests/test_duplicate_dimension.py tests/test_construction_review_6_ocr_documentary.py tests/test_construction_review_5_ocr_documentary.py -q`; neighbours `tests/test_adaptive_analysis.py tests/test_construction_review_7_dimension_chain.py tests/test_review_carry.py tests/test_phase5i_frozen_artifacts.py tests/test_phase5h_quality_safeguards.py -q`; full gate `cd bim_review_engine; python -m pytest tests -q`; replant `python snapshots\ev1\tools\ev5a_recall_matrix.py run --out <json> --classes "C3_dead_cross_reference,C5_duplicate_extent_two_values"`; `cd desktop; npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context`; Rust and packaging guards as in `AGENTS.md` | Unit and production-path tests: a review-ID-labelled token and a blank-target-slot tag are not references, while a drawing-labelled number and a real target after the cue still are (4 unit + 3 synthetic-PDF pipeline tests); R-I1 first proves the conflict, then persists a plausible child extent on the overall reading and proves `nested_extent_relation` with no conflict; R-D2 with evaluated OCR but no candidate yields `insufficient_evidence`, coverage `could_not_check` and the report limitation. Disposable-copy census over the EV-7A/EV-8A roots: native 38 -> 35 (R-D1 -1, R-E2 -1, R-I1 -1), blind 34 -> 34, all 72 -> 69, 0 added; every untouched rule's fingerprint identical; R-D2 22 x clean/0 -> 22 x insufficient/0. Named: WCU 3 -> 1, set-a 18 -> 18, set-b 3 -> 2, `case-USK23020107` 4 -> 4, `case-USK23070155` 9 -> 9 (R-J6 unchanged), `blind i1-f01` 407 pages 0 -> 0. Planted re-run: C3 12/12 (R-D1; 3 infeasible `outside_region_diff` sites as before) and C5 9/9 (R-I1), 0 missed, 0 side-effect findings. Full gate `python -m pytest tests -q`: 3563 passed / 27 skipped / 19 failed - the 16 OCR-worker/raster failures pass under `.venv-ocr`, 2 are the known Verkís fail-closed baselines and 1 is the pre-existing EV-3D assistant-intent count (17 vs 18); no EV-9A file is involved. Phase 5H/5I guards 49 passed; desktop typecheck/147 layout and the analysis/assistant contracts pass; Rust 191 unit + 3 integration (1 ignored); packaging guards pass. See `docs/deepseek/reports/EV-9A.md` |
| **EV-9A-F review fixes** | `cd bim_review_engine; python -m pytest tests/test_references.py tests/test_construction_review_4_body_references.py tests/test_duplicate_dimension.py tests/test_construction_review_6_ocr_documentary.py -q`; full gate `python -m pytest tests -q` (**18 failed / 3,573 passed / 27 skipped**; the 18 are the named pre-existing environment/historical baselines); `python snapshots\ev1\tools\ev5a_recall_matrix.py run --out <json> --classes "C3_dead_cross_reference,C5_duplicate_extent_two_values"`; `cd desktop; npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context`; Rust and packaging guards as in `AGENTS.md`; requeue proof `%TEMP%\kilo\ev9af_requeue.py` | Word-bounded non-drawing labels (including `staður` removed) keep a real reference after `verkstaður`, `starfsleyfi` and `SEE CONTRACT DRAWING`; an empty trailing cue is not a placeholder, so a cue-wrapped `A-101` is kept while `E-1 ON DWG` does not admit `E-1`; R-I1 requires the literal value-tolerance difference, exactly one agreeing overall value and the other value, plus a 3 % floor, so a 1 pt-trimmed alternative stays a conflict and a 140/80 overall/member is not one; R-D2 is `not_applicable` on a native-only run and `insufficient_evidence` only with raster pages; `report_pdf` keys the line on the contract state. `INDEX_RULE_VERSION` 2.9.20 re-queue proved on a preserved 2.9.19 root: 49/49 pages, meta, 137 references and 1 marker rebuilt at 2.9.20 with identical signatures. Census 22 roots: native 38 -> 35 (R-D1 -1, R-E2 -1, R-I1 -1), blind 34 -> 34, all 72 -> 69, 0 added, untouched rule fingerprints identical. Persisted references: native 2481 -> 2478 (2 placeholder, 1 adjacent review-ID label), open-blind 304 -> 290 (1 placeholder, 13 cue-after-only), sealed 22 -> 22, markers unchanged, 0 added. R-D2 13 `not_applicable` / 9 `insufficient_evidence`. C3 12/12 and C5 9/9, 0 side effects. The 19 full-gate failures are proven on a throw-away HEAD worktree (13 OCR-timeout + 3 raster-apparatus environment, 2 Verkís fail-closed, 1 stale assistant-intent); the assistant test now asserts the 18-intent set including `findings.chain_member`. See `docs/deepseek/reports/EV-9A-F.md` |
| **EV-11A R-D1 typo gate and identity-coverage honesty** | `cd bim_review_engine; python -m pytest tests/test_ev11a_rd1_typo_gate.py tests/test_ev11a_identity_coverage.py tests/test_references.py tests/test_construction_review_4_body_references.py tests/test_rules_phase3.py -q`; full gate `python -m pytest tests -q` (**3,590 passed / 27 skipped / 18 failed**, the same 18 reproduce on a throw-away HEAD worktree); replant `python snapshots\ev1\tools\ev5a_recall_matrix.py run --out <json> --classes "C3_dead_cross_reference,C5_duplicate_extent_two_values"`; `cd desktop; npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context`; `cd ../src-tauri; $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test`; the four packaging guards | 17 new production-path tests: a 5-character prefix transposition (`21031`/`21013`) and a one-substitution prefix stay `foreign_typo`; 1- and 4-character near matches (`B-101` vs `A-101`, `A500` vs `A501`) are external clean; a series mention (`A500 SERIES`, `SERIES A500`) and a fused print-stamp date (`11.06.202517`) are not extracted; `85.01-101` is kept; R-D1 with no collection identity is `insufficient_evidence`, not clean; `identity_low` fires at 5 drawing pages and <50 % identifiers, not at exactly 50 % or below 5 pages, and the PDF limitation is keyed on the state. Census 26 named roots + 11 sealed: native 35 -> 35, open blind 33 -> 32, open intake-2 16 -> 3, sealed pooled 4 -> 4, 0 added; all 13 open `foreign_typo` leave and the 1 open-blind false one re-classes; SET-A's 5-character real typo is retained (phase premise contradicted). Persisted references: 35 dropped (23 date, 12 series), 0 added. `identity_low` 12/26 named roots (native 3, open blind 5, open intake-2 4; sealed 4/11 pooled); `i2-f10` 0/169. Re-queue 49/49 at 2.9.21, 137 references and 1 marker rebuilt. Planted C3 12/12 and C5 9/9, 0 missed, 0 side effects. Phase 5H/5I 39 passed; desktop suites and Rust/packaging pass. See `docs/deepseek/reports/EV-11A.md` |
| **EV-9C inert shadow title-block reader** | `cd bim_review_engine; python -m pytest tests/test_titleblock_shadow.py -q`; DEV wrapper `python -m tools.titleblock_shadow --map <dev map> --out <temp predictions>` | 28 synthetic tests (no real drawing, number, title, project or family): a value right of / below / above its label; a number split across two spans; a letter-spaced number; rotation 90 and 270 in the visual frame; an unlabelled and a labelled job number repeating on a five-page file (not the sheet number; reported as project); a single-page file unaffected; a genuine two-page repeat inside a six-page file kept; a date, a page count, a revision dash and a date cell refused; a revision-history cell in the label column read; a register page, empty text and an unknown rotation silent; a project caption excluded from the title; ambiguous prose silent; determinism; the import set limited to `extraction`/`profiles`/`textgroups`; `GRAMMAR_ORDER` equal to `profiles._GRAMMAR_PRIORITY`; no identifier-shaped literal; the wrapper read-only (database hash unchanged, byte-identical repeat) and refusing a directory the map did not name. DEV counts only: number 37 correct / 2 wrong / 35 silent, project 31 / 0 / 25, revision 22 / 1 / 17, title 13 / 5 / 56; the two required conversions (correct->wrong, silent->wrong) are zero for number and project; 0 of 17 non-drawing pages emits any field. Not wired; no finding, UI, schema, contract or version change. Full isolated gate **298 files / 3,618 passed / 27 skipped / 18 failed / 0 errors / 0 crashes** (the named baselines only). See `docs/deepseek/reports/EV-9C.md` and `snapshots/ev11/results_9c.json` |
| **EV-9E project/discipline scope of R-E1/R-H1** | `cd bim_review_engine; python -m pytest tests/test_ev9e_identity_scope.py tests/test_rules_phase3.py -q` (8 tests in the EV-9E file after EV-9E-R1); neighbours `tests/test_detection.py tests/test_drawing_set_review.py tests/test_bulk_review.py tests/test_core_q7_comparison_relationship_truth.py tests/test_phase5h_quality_safeguards.py tests/test_phase5i_frozen_artifacts.py -q`; census `python -m tools.identity_guard_census <map> <workdir>`; planted `python snapshots/ev1/tools/ev5a_recall_matrix.py run --out <json> --classes C1_duplicate_drawing_number` | 5 production-path tests: the same printed number in two printed projects is clean; a duplicate inside one project is still reported with `project_scope`; a per-project convention does not flag another project's prefix; a per-discipline convention inside one project does not flag another discipline; a real structure break inside one project is still reported with `identity_scope`; missing project/discipline evidence never splits (tested through the rule helpers). Census on the same 30 named roots: EV-9F-only 71 -> 64; EV-9E 60 -> 56, 0 added, 28 silent roots identical; i1-f07 21 -> 14 and 9 -> 5. Planted C1 11/11, one side effect (unchanged); C2 5/12 and C7 0/6 unchanged. Versions R-E1 3.3.0, R-H1 3.2.0, RULE_SET 3.19.0, CONTRACT 1.68.0, REPORT 1.5.40, ASSISTANT 1.3.21; INDEX 2.9.22 unchanged. Full isolated Python gate on the EV-9E tree: 300 files / 3,681 passed / 27 skipped / 18 failed in exactly the three named baseline files, 0 crashes, `test_phase7_benchmark` passed; desktop, Rust and packaging were not re-run because no desktop/Rust code changed in this slice. Counts: `snapshots/ev11/results_9e_scope.json`. Not verified: native GUI; mixed-project family with a short clean name but no printed project number |
| **EV-9F file-level sheet-number guard in the index (production path)** | `cd bim_review_engine; python -m pytest tests/test_ev9f_identity_guard.py -q`; neighbours `tests/test_titleblock_shadow.py tests/test_stage4b2_native_dimension_comparison.py tests/test_core_q12_grid_correspondence.py tests/test_view_references.py tests/test_core_q5_cross_drawing_binding.py tests/test_core_q6_view_reference_consistency.py tests/test_core3b_cross_revision.py tests/test_indexing.py -q`; full gate `python tools/run_suite_isolated.py --json <temp>`; census `python -m tools.identity_guard_census <map> <workdir>`; re-queue proof on a copy of the preserved 49-page root | 16 production-path tests: the synthetic extractor constant is marked `per_file_constant` with `evidence_json` the only changed column; a project-role number is rejected per page; filename/OCR/fused numbers are outside the scope; a label-confirmed repeat is kept; one-PDF-per-sheet is not guarded; the effective view blanks exactly the number columns; reconcile, the rule context, bulk-review roles, duplicate submission, drawing-set review and coverage use it; `native_dimension_comparison._contexts`, `grid_correspondence._load_page_meta` and the view-reference projection pair from the effective view (a raw-number read fails the test) while `project_property_consistency` keeps its documented project-series key; a partial pass (pending or failed pages) withdraws stale evidence (`identity_guard_withdrawn`) and a complete pass recomputes it, asserted on the stored rows rather than the cached count. Full isolated gate **299 files / 3,676 passed / 27 skipped / 18 failed** in exactly the three named baseline files, 0 crashes, `test_phase7_benchmark` passed; desktop typecheck, layout 147/147, analysis, analysis-copy, assistant-context; Rust 191 unit + 3 integration; four packaging guards. Census on disposable copies of 30 named roots: 28 silent roots identical, 2 fire, 7 findings removed (R-E1 2, R-H1 5), 0 added; sealed pooled 4 -> 3. Re-queue on a copy of the preserved 49-page root: 49/49 completed at 2.9.22 from 2.9.20, 137 references and 1 marker rebuilt, no force. Counts: `snapshots/ev11/results_9f_finish.json`. Not verified: native GUI |
| **EV-9D-M text-document page role, dev measurement** | `cd bim_review_engine; python -m pytest tests/test_page_role_probe.py -q`; neighbours `tests/test_titleblock_shadow.py tests/test_ev9f_identity_guard.py tests/test_ev9e_identity_scope.py -q`; DEV tool `python tools/page_role_probe.py --map <dev map> --labels <dev labels> --json-out <json> --pages-out <temp tsv>` | 9 synthetic tests (no real identifier, title, number or family literal): read-only database hash unchanged and byte-identical repeat output; the map guard refuses an unlisted directory; the current rule cross-tab and text-page cost (annotation rows, findings by rule); the prose-density signals reach 0 drawing->text on the fixture; the per-family census counts annotations and findings; the per-page TSV carries no title; labels are optional; no identifier-shaped or family-code literal in the tool or test; and no `bim_engine` module imports the tool. DEV counts only (17 roots, 1,073 pages, 101 labelled = 83 drawing + 18 text): current title rule classes 18/18 text pages as drawings and 0 drawings as text; those pages own 304 annotation rows, 0 comparison-eligible, 0 candidate rows, 0 findings, and 9 count in the coverage numerator (9 identity-not-applicable); only `chars_per_line >= 49.379 or lines_per_block >= 10.759` reaches 0 drawing->text, capturing 7/18 (the five dense register pages owning 263 rows are not separable); candidate-rule census 164 pages called text, 193 annotation rows, 0 findings, 8 numerator pages. No production change. See `docs/deepseek/reports/EV-9D-M.md` and `snapshots/ev11/results_9d_m.json` |
| **EV-9C-G-G guard reader narrowed (inert, dev regression only)** | `cd bim_review_engine; python -m pytest tests/test_titleblock_shadow.py -q`; DEV `python -m tools.titleblock_shadow --map <dev map> --out <temp> --mode guard` and `--census` | 70 tests (9 new): exact and stray-digit project-role shapes rejected; `job-1`, `job/01`, `jobA`, a longer digit run and a prefixed run kept; a constant plus suffix kept by default and rejected by `digit_overlap_on`; a label-confirmed repeat kept and an unconfirmed repeat rejected; a labelled value that is also a project reading not protected (project field identical to 1.2.1); a seeded randomized property that every 1.2.2 rejection is also a 1.2.1 rejection and the project is identical, with each rule and each narrowing exercised; `GuardOptions()` equals the tool default and `legacy_1_2_1` is reachable. DEV: guard output sha256 `9f9748ac...` identical to 1.2.1 (two runs, map-only identical), composed and shadow unchanged, census 21 rejected with 0 differences against the 1.2.1 rules. Not verified here: unseen data (see `docs/EV-9C-H_SEALED_PROTOCOL.md`) |
| **EV-9C-G-F guard reader fix pass: project gate and one frozen default (inert, dev regression only)** | `cd bim_review_engine; python -m pytest tests/test_titleblock_shadow.py -q`; DEV wrapper `python -m tools.titleblock_shadow --map <dev map> --out <temp predictions> --mode guard [--guard-variant ...] [--context file|map]`; scorer `python <dev export>\score_dev.py <dev labels> <predictions> --baseline <baseline>` | 61 synthetic tests (56 EV-9C/EV-9C-F/EV-9C-G plus 5 new): the module default equals the tool variant (`GuardOptions() == GUARD_VARIANTS[GUARD_DEFAULT_VARIANT]`, `full` reachable only explicitly); a correct engine project survives on a page with shadow-number evidence, on a page with a number label but no readable number, and on a page whose engine number is rejected; a never-worse-than-the-engine invariant over every field (title/revision exact engine bytes, number only the engine's or silent, project only the engine's, silent, or a shadow recovery), with the non-drawing page still silent. DEV counts only (101 pages, 83 drawing): number 37 / 0 / 46 and title/revision byte-identical to the baseline (0/0 rows differ); project **45 correct / 0 wrong** (5 `correct->silent` become `silent->correct`); 0 of 18 non-drawing pages emits a number or project; two guard runs byte-identical (SHA-256 `9F9748AC...70AD`); whole-file and map-only identical on all 101 mapped pages (10 fully mapped files, 834 context pages, 10.3 s vs 1.7 s); composed `494A0490...6349` and shadow `2E077CD7...D7B2` byte-identical to the EV-9C-F run. Ablation (number): the four constant-bearing variants identical (37/0/46, 17 wrong->silent); `no_project_role` leaves 5 wrong (the restored gate exposes the 5 project-role numbers). Census unchanged by construction. Not wired; no finding, UI, schema, contract or production version change. See `docs/deepseek/reports/EV-9C-G-F.md` and `snapshots/ev11/results_9c.json` |
| **EV-9C-G guard reader, whole-file context and ablation (inert, dev regression only)** | `cd bim_review_engine; python -m pytest tests/test_titleblock_shadow.py -q`; DEV wrapper `python -m tools.titleblock_shadow --map <dev map> --out <temp predictions> --mode guard [--guard-variant ...] [--context file|map]`; counts `--census`; scorer `python <dev export>\score_dev.py <dev labels> <predictions> --baseline <baseline>` | 56 synthetic tests (40 EV-9C/EV-9C-F plus 16 guard tests): no shadow number fallback; the engine title/revision copied byte-for-byte (double space preserved); project recovered from the shadow; a number that is the page's project rejected; a per-file engine constant rejected; each `GuardOptions` element ablated (`project_role`, `digit_overlap`, `shadow_constants`); a non-drawing page emits no number/project but keeps the engine title/revision; determinism; and the whole-file context: a 6-page file with the repeated engine number on 5 pages and only 2 mapped pages rejects it, the same file alone (map-only) does not reach the minimum, a 2-page file is unaffected, two genuine repeats in a 6-page file are kept, a fully mapped file gives byte-identical whole-file and map-only output, two guard runs are byte-identical, and `--census` returns counts for a synthetic root. DEV counts only (101 pages, 83 drawing, 18 non-drawing, 17 families, 36 files): number 37 correct / 0 wrong / 46 silent; all 17 baseline-wrong numbers silent; 0 correct->wrong, 0 silent->wrong; no family loses a correct number; title and revision byte-identical to `baseline_dev_predictions.tsv` (0 and 0 rows differ); project 40 / 0 / 21; 0 of 18 non-drawing pages emits a number or project. Ablation (number): `engine_constants_only`, `engine_plus_shadow_constants`, `no_digit_overlap` and `full` identical (37/0/46, 17 wrong->silent); `no_project_role` leaves 3 wrong. Whole-file context adds 834 pages (36 files; one 340-page file capped at 300 + 1 mapped page beyond), 11.4 s against 1.7 s map-only. Census 17 roots / 1,073 pages: 217 engine numbers, 21 rejected by the default guard (16 constant, 5 project role; `full` 22 and `no_project_role` 19), 2 files fire, 14 files with >=3 number-bearing pages, 19 silent pages with a labelled shadow number cell (3 of them with a readable value). Not wired; no schema, index, rule-set, contract, report, assistant, UI or production version change. See `docs/deepseek/reports/EV-9C-G.md` and `snapshots/ev11/results_9c.json` |
| **EV-9C-F shadow reader fix pass and composed mode** | `cd bim_review_engine; python -m pytest tests/test_titleblock_shadow.py -q`; DEV wrapper `python -m tools.titleblock_shadow --map <dev map> --out <temp predictions> [--mode shadow|composed]` | 40 synthetic tests: the 28 EV-9C tests plus label-cell slots (a value above a label in a wide band; two labels sharing a value row), a trailing caption after a label not the number, agreement required across the label's cells (two different values stay silent), a declared number cell holding a date stays silent instead of choosing an unrelated token, a labelled dotted number read while a printed chain is refused, numbers shorter than four characters refused, a band joining two columns never a title, and composed mode (engine value kept; per-file engine constant rejected; project number used as the sheet number rejected; prose project rejected; non-drawing page emits nothing; shadow fallback when the engine is empty; determinism). DEV counts only, 101 pages (83 drawing, 18 non-drawing, 17 families, 36 files), composed: number 45 correct / 2 wrong / 36 silent vs baseline 37 / 17 / 29 with zero correct->wrong, zero silent->wrong and no family losing a baseline-correct number; project 45 / 0 vs 24 / 1 / 3 FP; title 28 / 3 vs 11 / 3 / 69 (over-capture 0); revision 25 / 1 / 3 FP vs 25 / 1 / 3 FP; 0 of 18 non-drawing pages emits a number or title. Shadow mode: number 32 / 2 / 49, title 19 / 3 / 61, revision 24 / 1, project 36 / 0. Not wired; no finding, UI, schema, contract or version change. See `docs/deepseek/reports/EV-9C-F.md` and `snapshots/ev11/results_9c.json` |
| **EV-3D R-J7 surface (Results, Review, PDFs, assistant)** — native-verified | `cd bim_review_engine; python -m pytest tests/test_ev3c_chain_member_rule.py tests/test_dimension_chain_member.py tests/test_wp6_review_assistant.py tests/test_core_reports_1_consistency.py -q`; `cd desktop; npm run typecheck; npm run test:localization; npm run test:layout`; parity `%TEMP%\kilo\ev3a\p2_plants.py`, `p3_noise.py`; replant `%TEMP%\kilo\ev3c\a1_replant.py`, `a2_untouched.py`; isolated native app via `%TEMP%\kilo\ev3d\tools\launch_gui.ps1` | 11 EV-3C surface tests and 54 assistant tests pass, including the contract `chain_member` projection, preserved evidence roles, both PDF kinds and the `findings.chain_member` intent. Detection re-proved at 1.1.1: P2 12 eligible/10 gated signatures (set-a 5/7, set-b 5/5), P3 497 pages/2 raw/0 gated/2 `gated_out`/11 in a reconstructed chain, P4 identical repeated runs, P5 29 databases unchanged; A1 12 planted/10 findings/0 identity/0 batch errors, A2 10 families/0 findings/2 `gated_out` with all source databases unchanged. Shared Python 185 passed/1 skipped and Phase 5H/5I 59 passed; desktop typecheck, localization, 147/147 layout and the review/assistant/state contracts pass; Rust 191 unit + 3 integration (1 ignored); packaging guards pass. Detect cost with R-J7 enabled versus skipped: set-a 4.566 s vs 2.987 s (+53 %), set-b 2.681 s vs 1.398 s (+92 %), WCU 1.056 s vs 0.833 s (+27 %); the reviewer waived the 10 % gate because the share of whole-review time is about 2 %. Native acceptance in the isolated source app: 44-sheet planted project one R-J7 finding with member/overall anchors and both extension-line boxes (6/6 reachable), identity control 0, deferred review persisted across a process restart, assistant answer from the contract, management (9 pages) and detailed (73 pages) PDFs through native Save As; 49-page set 9 chains, 96 skipped members, 338 readings without explicit scale and the plain statement. See `docs/deepseek/reports/EV-3D.md` |
| **EV-3C R-J7 chain-member contradiction rule** | `cd bim_review_engine; python -m pytest tests/test_ev3c_chain_member_rule.py tests/test_dimension_chain_member.py -q`; neighbours `tests/test_construction_review_7_dimension_chain.py tests/test_construction_review_30_level_consistency.py tests/test_adaptive_analysis.py tests/test_phase5h_quality_safeguards.py tests/test_phase5i_frozen_artifacts.py -q`; full replant `%TEMP%\kilo\ev3c\a1_replant.py`; untouched `%TEMP%\kilo\ev3c\a2_untouched.py` | 9 production-path tests (locatable inquiry; idempotent repeat and re-index with accepted review; all-agree; two contradicted; overall mismatch; gated out; rotated stored frame; no-ends fallback; rule/plan registration) and 24 module tests, including coverage truth and the additive contract block. Full replant of the 12 eligible EV-2A/EV-2B typos: 12 planted, **10 R-J7 findings**, identity control **0**. Untouched 10 families: **0 findings**, 2 `gated_out`, source databases unchanged. Production R-J1: 18/18 digests and hashes identical, totals 634 chains / 629 exact / 5 rounding / 0 disagreements. Phase 5H/5I registry re-baselined through the logged generators. See `docs/deepseek/reports/EV-3C.md` |
| **EV-3A inert chain-member contradiction shadow** | `cd bim_review_engine; python -m pytest tests/test_dimension_chain_member.py -q`; wrapper `python tools/chain_member_shadow.py --data-root <disposable run>` | 14 tests on the production schema: gated signature with member/overall evidence; negatives (two contradicted members, overall mismatch, all agree, another member uncorroborated); gate -> `gated_out`; stored-frame ends extent on a rotated row; tick-pair fallback to selected boundaries; extent independent of the printed value; diagonal pair refused; read-only (`total_changes` unchanged and DB hash unchanged); reconstruct API classes; `results_3a.json` privacy scan. Parity on the private disposable roots: 18 databases / production R-J1 digests identical before/after; planted 10/12 (set-a 5/7, set-b 5/5); untouched 497 pages, 2 without gate / 0 with gate / 2 gated_out, 760 contradicted readings / 481 gate-passing / 202 usable ends / 11 in a reconstructed chain; deterministic repeat. Not wired; no finding, UI, schema or version change. See `docs/deepseek/reports/EV-3A.md` |
| **CONSTRUCTION REVIEW-7 consecutive dimension-chain arithmetic integrity** | `cd bim_review_engine; python -m pytest tests/test_construction_review_7_dimension_chain.py -q`; neighbours `tests/test_duplicate_dimension.py tests/test_adaptive_analysis.py tests/test_rules_phase3.py tests/test_core_q7_comparison_relationship_truth.py tests/test_core_reports_1_consistency.py tests/test_stage4b_p1_provenance.py tests/test_wp6_review_assistant.py -q`; real sources via `snapshots\construction_review_7\tools\run_real_116.py` and `run_real_44.py` with `BIM_REAL_116_ROOT`/`BIM_REAL_17184_ROOT`; `cd desktop; npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context` | 17 production-path tests: exact chain, rounding allowance (no finding), different overall 810 vs sum 800 (one inquiry, 4 evidence anchors), geometric 3 mm gap refusal, unrelated equal values, competing partitions, same-extent conflict, wrong view, non-mm exclusion, rotation, repeat idempotence, adaptive selection, coverage/contract, assistant and JSON. Real 116: 114 chains/25 sheets/85 views, 113 exact + 1 rounding + 0 disagreements; 17184: 20 chains/6 sheets/4 scales, 20 exact + 0 disagreements. Direct 0.250 s/0.127 s; full detection 1.307 s vs 0.861 s without R-J1. Isolated full suite 3,141 passed / 11 skipped / 4 known pre-existing failures. Native Results GUI NOT VERIFIED. See `CONSTRUCTION_REVIEW_7_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-8 foundation type vs foundation-plan consistency** | `cd bim_review_engine; python -m pytest tests/test_construction_review_8_foundation.py -q`; neighbours `tests/test_construction_review_7_dimension_chain.py tests/test_adaptive_analysis.py tests/test_detection.py tests/test_rules_phase3.py tests/test_wp6_review_assistant.py tests/test_phase5d_report.py tests/test_core_reports_1_consistency.py -q`; real evidence `snapshots\construction_review_8\tools\phase2_foundation_candidate.py` and `phase1_cr7_sensitivity.py`; `cd desktop; npm run typecheck; npm run test:layout` | 19 production-path tests: matching U7 occurrence; 1800 vs 2000 advisory inquiry; ambiguous competing pad; mark inside footprint; non-pad strip type; project mismatch; no type; repeat idempotence; registration; adaptive selection; coverage/contract; assistant; JSON; rotated refusal; ambiguous type definitions; wrong printed type dimension; one mismatch among two occurrences; same mark in two projects is not merged. Real 116: 6 types, 34 occurrences/12 pages, 34 consistent/0 different/0 findings; existing 38 findings preserved; full detect 4.7–5.3 s, R-J2 direct 1.3–1.8 s. 44 archive: not applicable, 1,034 findings preserved. 149 focused tests passed with one known `run_liveness.py: socket` baseline failure; desktop typecheck and 146/146 layout. Breadth PARTIAL (structural foundation sheets only); rotated sheets refused; native Results GUI NOT VERIFIED. See `CONSTRUCTION_REVIEW_8_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-11 door/window opening property consistency (R-J4)** | `cd bim_review_engine; python -m pytest tests/test_construction_review_11_opening_property.py -q`; opt-in real corpus `$env:BIM_REAL_CR11_ROOT=<disposable indexed USK23070155 run>; python -m pytest tests/test_construction_review_11_opening_property.py::test_real_architectural_opening_properties -q`; neighbours `tests/test_construction_review_10_opening_schedule.py tests/test_wp6_review_assistant.py tests/test_core_reports_1_consistency.py tests/test_construction_review_8_foundation.py tests/test_stage4b_p1_provenance.py tests/test_core_q7_comparison_relationship_truth.py -q`; `cd desktop; npm run typecheck` | 11 production-path tests: same-basis equal is clean; same-basis different produces one advisory `opening_property_consistency` inquiry; equal values across fabrication/hole bases are refused; unrelated H/G types with equal values do not compare; different projects do not compare; missing fabrication note blocks the schedule basis; changed source bytes are refused; rerun keeps one finding; the rotation coordinate transform is pinned; CR10 schedule-cue and occurrence-project schedule selection are covered. Real isolated 25-file/75-page run: 33 observations, 10 completed comparisons (10 consistent / 0 different), 16 raw fabrication/hole refusal pairs, 0 R-J4 findings; management 5-page and detailed 8-page PDFs plus the deterministic assistant expose the result. Native Tauri/WebView2 GUI and a complete post-fix isolated full suite are NOT VERIFIED. See `CONSTRUCTION_REVIEW_11_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-12 integrated acceptance and R-J4 independence correction** | `cd bim_review_engine; python -m pytest tests/test_construction_review_12_opening_independence.py tests/test_construction_review_11_opening_property.py tests/test_construction_review_10_opening_schedule.py -q`; isolated full suite `python tools/run_suite_isolated.py --json ..\snapshots\construction_review_12\suite-isolated.json --timeout 1200`; native isolated app `node snapshots\construction_review_12\tools\native_acceptance.mjs`, `node snapshots\construction_review_12\tools\native_reports.mjs`, `node snapshots\construction_review_12\tools\native_restart.mjs` | 4 production-path CR12 tests: a page's 1:50/1:100 cohorts are one view (2 checks/2 claims, no same-page comparison); disagreeing same-page readings refuse the claim; a changed cross-page value yields one finding; a NULL registered SHA-256 refuses before `fitz.open`. The real 75-page run moves from 10 raw pairs to 2 checks/2 claims, 12 collapsed duplicates, 8 raw basis pairs/4 claims; R-J3 128/128 unchanged. Native: four isolated projects (arch R-J3/R-J4, 116-sheet R-J1/R-J2, R-J3/R-J4 inquiry fixtures), review accept/save, restart persistence, deterministic assistant (2 opening-property checks separately from 0 persisted comparisons), native management (5 pages) and detailed (9 pages) Save As plus cancel, 0 console/page/request errors. Multi-collection: 91-page/45-file archive 1 034 occurrences → 25 issues; 116-sheet 38 → 30; 39-page R-D1 only; 20-page R-J1 2. Final isolated per-file suite **272 files / 3 200 passed / 13 skipped / 4 known baselines** (0 new, 0 crashes); native Results 3.69 s/5.30 s, assistant 2.97 s, finding 81 ms; 116-sheet detailed report 32.96 s/167 pages. See `CONSTRUCTION_REVIEW_12_TEST_AND_GUI_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-10 door/window type schedule coverage (R-J3)** | `cd bim_review_engine; python -m pytest tests/test_construction_review_10_opening_schedule.py -q`; opt-in real corpus `$env:BIM_REAL_CR10_ROOT=<case-USK23070155 originals>; python -m pytest tests/test_construction_review_10_opening_schedule.py::test_real_corpus_schedule_coverage -q`; neighbours `tests/test_construction_review_9_issue_grouping.py tests/test_construction_review_8_foundation.py tests/test_adaptive_analysis.py tests/test_detection.py tests/test_core_reports_1_consistency.py tests/test_wp6_review_assistant.py -q`; `cd desktop; npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:localization` | 14 production-path tests: all-defined plan is clean; equal values are never identity; one undefined mark per occurrence with one stable group; two plans group to one issue (bulk_review); plumbing legend `G1..G8` is excluded and never flagged; a family with no schedule is not a finding; another drawing series cannot borrow the schedule; a single-mark detail is not a schedule; a schedule without a printed number is refused; two projects sharing a drawing series never cross-associate when a printed project number differs; repeat detection does not duplicate; review contract exposes the coverage block; the assistant narrates the counts; both PDFs state the coverage. Opt-in real corpus: 1 schedule (`13-16`), 11 types, 10 occurrence pages (11 pages including the schedule), 128 marks, 128 defined, 0 undefined, 2 plumbing pages excluded. See `CONSTRUCTION_REVIEW_10_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-30 cross-drawing storey-level consistency (R-J6)** | `cd bim_review_engine; .venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_30_level_consistency.py tests/test_construction_review_29_ocr_timeout.py tests/test_phase5i_frozen_artifacts.py -q`; real run `python -m bim_engine.cli --data-dir <disposable> run/index/detect` on `case-USK23070155`; native isolated app `node snapshots\construction_review_30\tools\cdp_probe.mjs` | 12 production-path tests: matching/changed/cross-discipline level sets; two differing levels, different counts, fewer than three levels, same drawing identifier and different series refused; duplicate printed levels deduplicated; 5 mm tolerance; rule registration and evaluation outcomes. Real 75-page architectural set: 8 pages with GK level sets, 3 rank-aligned checks, 2 consistent, 1 differing (`13-09` 40.270 m vs `13-07` 40.250 m, −20 mm), 11 refusal events; R-J3 128/128 defined and R-J4 2 same-basis checks preserved. Both production PDF kinds (11 pages each) contain the finding, category and coverage paragraph; the assistant narrates 3 comparisons / 2 consistent / 1 differing. Native isolated Tauri/WebView2: Results, two-pane marked evidence, UI reject with revision 2, full app-process restart persistence and assistant; native Save As was not automated. Full isolated suite **289 files / 3,491 passed / 37 skipped / 3 failed / 0 errors / 1 crashed-and-timed-out file** (pre-fix CR29 count assertion now 22/22; two known Verkís OCR baselines; known `test_phase9_evidence_identity.py` crash/timeout; hung legacy `test_ocr_stage3_real.py` killed and not counted as passing). See `CONSTRUCTION_REVIEW_30_REGRESSION_AND_PERFORMANCE.md` and `CONSTRUCTION_REVIEW_30_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-29 hard OCR inference boundary (CR29-R3 containment correction)** | `cd bim_review_engine; .venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_29_ocr_timeout.py tests/test_ocr_integration.py tests/test_ocr_remediation.py tests/test_construction_review_28_real.py -q`; probe `snapshots\construction_review_29_r3\tools\cr29_process_probe.py`; package audit `python -m pytest tests/test_detection.py::test_package_has_no_network_or_ai_imports tests/test_run_liveness.py -q` | 21 production-path tests: a controlled backend stall at the exact `recognize` boundary; **the actual interpreter is launched directly, created suspended, assigned to an owned Job before resume, and independently verified with `IsProcessInJob`; a GIL-holding native stall is terminated even though the child's Python watcher cannot run; assignment failure is fail-closed with no inference; `CREATE_BREAKAWAY_FROM_JOB` is refused; two concurrent engines own independent Jobs; dynamically configured credentials/app values are absent from the running child and from errors/stderr/scratch; Win32 handle prototypes are pointer-sized**; a later region succeeds with a new child; repeated timeouts stop starting workers at the per-page/per-run caps; a killed parent leaves no orphan; failed startup attempts are bounded and keep an explicit stderr; startup timeout is `INFERENCE_TIMEOUT`/`phase=startup`; deskew stops after a timeout and retains an earlier valid read; page retention is distinguished from withholding; the same image is staged once; a poisoned child PID cannot kill an unrelated sentinel; a timeout page remains `partially_analyzed`, keeps committed review/history, and a rerun retries the withheld region; a changed source is refused before stale OCR writes; a native-only page starts no worker; provider secrets are absent from the child. Same-page A/B 14.5 s isolated vs 12.9 s direct (12.3 %), 1.53 s startup, ~687 MiB process-tree peak (earlier 8.3 % run noted). Full isolated suite (runner 1.0.2) on the CR29-R3 tree 288 files / 3,490 passed / 37 skipped / 14 failed / 0 errors / 0 crashes / 0 timeouts (3,482 CR29 baseline + 8 new R3 tests; the 14 are the same 12 Stage 3 + 2 Verkís OCR identity/reference cases; the pre-fix 1.0.1 undercount is preserved as `suite-isolated-pre-fix.json`; parser 1.0.2). Controlled injection is not a natural ONNX hang; frozen execution, installed GUI and native Save As remain NOT VERIFIED. The actual source Tauri/WebView2 app passed on a freshly rebuilt R3 run (4/4 pages, exact `job_object` timeout limitation, accepted R-J1 inquiry, assistant, reload, control project, 0 console/page/request errors); see `snapshots/construction_review_29_r3/native-acceptance.json`. See `CONSTRUCTION_REVIEW_29_R3_CONTAINMENT_CORRECTION.md` |
| **CONSTRUCTION REVIEW-9 distinct issues and source-role integrity** | `cd bim_review_engine; python -m pytest tests/test_construction_review_9_issue_grouping.py -q`; neighbours `tests/test_construction_review_8_foundation.py tests/test_construction_review_7_dimension_chain.py tests/test_phase5d_report.py tests/test_core_reports_1_consistency.py tests/test_wp6_review_assistant.py tests/test_core_ai_6_context_assistant.py tests/test_stage4b_p1_provenance.py tests/test_core_q7_comparison_relationship_truth.py -q`; real evidence `snapshots\construction_review_9\`; `cd desktop; npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context` | 11 production tests: real archive 25 issues / 1,034 occurrences; R-E2 11 groups / 1,020 rows; R-E1 12/12; C50.341 291 occurrences with one subject drawing and compiled context; 44 individual + 1 compiled source, 0 excluded; different target set/project/revision not merged; mixed-project singleton; review/stale aggregation; idempotence; 116-sheet negative control (30 groups/38 occurrences, no R-E2/R-E1); management PDF two-level counts; assistant 25/1.034; detailed PDF occurrence preservation. Focused regression 162/162 after the last edit; desktop typecheck and 146/146 layout. Native source Tauri/WebView2: 25 cards, 0 eager members, 25-row lazy expansion + bounded “Sýna fleiri”, member review save persisted and group became `Blandað`, flat toggle 1,034 rows in 112 ms, assistant 25/1.034, no error overlay. Isolated full suite completed 268 files (3,136 passed, 11 skipped); after rerunning the two version-stale files, four classified failures remain (known `run_liveness.py: socket`, two known OCR title-block, one pre-existing Stage 4B2R coverage expectation), plus OCR/installer no-test files in this non-OCR environment. See `CONSTRUCTION_REVIEW_9_ACCEPTANCE.md` |
  | Rust shell | `cd desktop/src-tauri; cargo test` | Needs MinGW on `PATH` |
| Rust distribution/data-root (DEV variant) | `cd desktop/src-tauri; cargo test --features dev-qualification` | Also compiles the `installed-dev` arm so the DEV data-root selection and identifier guard are exercised (`DISTRIBUTION == "installed-dev"`); offline |
| TypeScript typecheck | `cd desktop; npm run typecheck` | `tsc --noEmit` |
| Frontend layout contract | `cd desktop; npm run test:layout` | CSS/DOM structural checks |
| Review list view | `cd desktop; npm run test:review-list` | Virkar/Óyfirfarið/Allar/Hafnað membership, the `isUndecided` rule, `nextUndecidedFinding` navigation, save-following selection, the Phase 1B `modeToRevealFinding` widening and `defaultReviewListMode` start choice, and exclusion of stale `machine_stale` rows from the current undecided work (production helpers) |
| Results start-review and reveal (Phase 1B) | `cd desktop; npm run typecheck; npm run test:review-list; npm run test:layout; npm run test:analysis; npm run test:assistant-context; npm run test:localization` | Static/pure contracts plus the isolated native DEV Tauri/WebView2 acceptance recorded in `PHASE1B_ACCEPTANCE.md`: top Results card and current-only count, first-undecided entry, Óyfirfarið/navigation, Allar reveal widening, project-switch default mode, save-without-mode-reset and stale-row exclusion |
| Unsaved review draft guard (Phase 1B-R) | `cd desktop; npm run typecheck; npm run test:review-list; npm run test:layout; npm run test:analysis; npm run test:assistant-context; npm run test:localization` | Production `state.ts` tests (Node resolve hook, stubbed `window`): dirty + different key refuses with the exact toast and keeps selection/draft, dirty + same key and clean selections succeed, `discardReviewDraft` restores saved status/note and emits once, clean discard is a no-op, `setReviewListMode`/`openFindingInReview` restore their previous mode on refusal; native WebView2 click-through and the installed app are NOT VERIFIED (`PHASE1BR_ACCEPTANCE.md`) |

| Bulk review selection | `cd desktop; npm run test:review-multiselect` | Production pure helpers: stable `kind:id` identities, ordinary/Ctrl toggle, Shift range, Ctrl+Shift extension, list-scoped select-all, focus/arrow separation, Escape clear-then-exit, filtering/stale pruning and the engine-matching eligible/ineligible split; includes 1/10/38/300-row cases |
| Bulk review wiring | `cd desktop; npm run test:bulk-review` | Static contract: unchanged ordinary click, four authoritative actions, no global key capture, confirmation/cancel, optional shared note, run-scoped invalidation and the single-service Rust/bridge wiring |
| Bulk review batch service | `cd bim_review_engine; python -m pytest tests/test_bulk_review.py -q` | Real SQLite: mixed finding kinds, independent audit events, note preservation, atomic stale rollback, retry/no duplicate writes, empty/duplicate/cross-run/status refusal, 10/100/250-row batches and real `review-findings-bulk` bridge subprocesses |
| Bulk review native acceptance | `python snapshots\bulk_review\tools\build_fixture.py --force`; isolated Tauri/WebView2 debug app with `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`; `node snapshots\bulk_review\tools\native_bulk_probe.mjs --out snapshots\bulk_review\native-acceptance.json`; `node snapshots\bulk_review\tools\native_keyboard_probe.mjs --out snapshots\bulk_review\native-keyboard.json`; `node snapshots\bulk_review\tools\native_failure_probe.mjs --out snapshots\bulk_review\native-failure.json`; full restart then `node snapshots\bulk_review\tools\native_restart_probe.mjs --out snapshots\bulk_review\native-restart.json` | 16/16 workflow journeys, 5/5 keyboard/invalidation journeys, 1/1 atomic-failure/rollback journey and 2/2 restart journeys on a disposable 38-finding production-pipeline fixture: Ctrl/Shift/Ctrl+Shift, list-scoped Ctrl+A, Space/arrows, cancel, all four bulk decisions, explicit eligible/ineligible scope, unchanged unselected findings, persisted review revisions/events, unchanged single-finding save, both PDF report kinds and assistant agreement; screenshots under `snapshots/bulk_review/screenshots/`; 0 console/page/request errors. The run-change path is code/identity-prune tested, not natively exercised |
| Review visibility consistency (released 0.9.5) | `cd desktop; npm run typecheck; npm run test:review-list; npm run test:layout`; `python snapshots\bulk_review\tools\build_fixture.py --force`; isolated Tauri/WebView2 debug app on the disposable fixture; `node snapshots\review_visibility_unification\tools\native_visibility_probe.mjs --out ...`; `node snapshots\review_visibility_unification\tools\native_restart_visibility_probe.mjs --out ...`; `node snapshots\review_visibility_unification\tools\native_results_filter_probe.mjs --out ...` | Single and bulk review under Virkar/Allar/Hafnað and the explicit Results status filters: a rejection leaves the actionable/unreviewed view but remains visible with `Hafnað` in Allar/Hafnað; the chosen filter never changes; the selected finding and two PDF panes stay loaded under Allar; all four decisions produce identical visibility for single and bulk; SQLite revisions/events, restart persistence, project isolation and zero cross-project leakage verified; 0 console/page/request errors. The same probe set also passed on the installed 0.9.5 frozen app against the isolated fixture (`installed-native-*.json`) |
| Post-install presentation truth (0.9.7 production build) | `cd bim_review_engine; .venv-ocr\Scripts\python.exe -m pytest tests\test_post_install_presentation_truth.py tests\test_construction_review_23_accounting_truth.py tests\test_core3bp_pdf_truth.py tests\test_core_reports_1_consistency.py tests\test_report_export_honesty.py tests\test_report_terminology.py tests\test_presentation_is.py tests\test_core_q7_comparison_relationship_truth.py tests\test_wp6_review_assistant.py tests\test_phase4e4_contracts.py -q`; `cd desktop; npm run typecheck; npm run test:layout; npm run test:localization; npm run test:analysis; npm run test:analysis-copy; npm run test:review-status`; isolated source Tauri/WebView2 app on a disposable copy of the legacy 116-sheet database (`BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER`, verified CDP target `http://127.0.0.1:1420/`); `python desktop\bridge\bim_bridge.py review-report --data-dir <copy> --run-id <legacy-run> --out <pdf> --report-kind management|detailed` | Legacy Results renders `Þekja ekki metin í þessari keyrslu (116 síður skráðar)` and **never** `0 af 116`; the comparison card separates `Núverandi samanburðir 0` from `Saga (úrelt) 330` and tells the reviewer a fresh review can re-establish current comparisons; the assistant answers `116 síður skráðar; lestrarþekja þessarar keyrslu er ekki metin` and its details row says `Ekki metið (116 síður skráðar)`; Review history renders `Óyfirfarið → Samþykkt` with no mojibake; both production PDF kinds contain the corrected phrase, no fabricated zero and no mojibake. 162 passed / 1 skipped focused Python; 147/147 frontend layout plus typecheck/localization/analysis/review-status contracts; Rust 191 unit + 3 integration (1 ignored). A fresh ordinary V1 run of the same 116 PDFs through the frozen 0.9.7 engine produced 24 current / 0 stale comparisons and 22 distinct claims at coverage 116/116, and the rendered UI showed `Núverandi samanburðir 24` with V2 truthfully not run. Both PDF kinds generated by the frozen engine contained the corrected phrase. The installed 0.9.6 application and production data were not written (2,855 files, 18 databases and the `projects.json` hash unchanged) |
| Owner installation 0.9.7 (actual installed app) | Verify installer SHA-256 `0BC6314C…`; back up app + data and compare SHA-256 manifests; run the existing NSIS `currentUser` installer silently as a non-elevated user; verify installed exe/engine/registry 0.9.7; compare all 18 database SHA-256/integrity/review counts and the full data root and source-drawing manifests; drive the installed Tauri/WebView2 app through its own CDP target (`http://tauri.localhost/`) with an isolated WebView2 profile and the real data root; run `engine\bim_bridge.exe review-report --data-dir <project> --run-id <run> --out <pdf> --report-kind management|detailed`; close and restart, then re-compare | **PASS** on 2026-11-12: installer exit 0 in 80.4 s with no elevation; installed `Teikningayfirferd.exe` `3B6487BF…`, engine `3FB89CDD…` (129 files), registry/uninstaller 0.9.7; 18/18 databases integrity `ok` with unchanged hashes, schema versions, counts and review status; full data root 2,855/2,855 files and both drawing folders byte-identical; Results showed 44/44 pages, `Lokið með takmörkunum`, `Hlutaþekja`, 1 accepted finding, `NÚVERANDI SAMANBURÐIR 0` / `SAGA (ÚRELT) 9`, review history `Óyfirfarið → Samþykkt`, and two-side PDF evidence; management (4 pages) and detailed (12 pages) PDFs generated with `saved=true`; the offline assistant reported 0 current / 9 historical accurately; graceful close/restart passed with 0 orphan app/bridge processes. Native OS Save As dialog automation is the only unverified step. See `OWNER_INSTALL_097_ACCEPTANCE.md` and `snapshots/owner_install_097/acceptance.json` |
| Project wizard presentation | `cd desktop; npm run test:wizard` | PDF preview limits, recursive-folder summary, confirmed/ambiguous/missing metadata and multi-project conflict (pure helpers used by the production wizard) |
| WP1 project-metadata OCR adapter | `cd bim_review_engine; python -m pytest tests/test_wp1_project_metadata_ocr.py -q` | Native-first, OCR-only fill, provenance/confidence cap, native conflict precedence, failure/unavailable refusal, no-leak, and no repeated OCR after metadata is established (fake engine) |
| WP1 real local OCR | `cd bim_review_engine; .venv-ocr\Scripts\python -m pytest tests/test_wp1_project_metadata_ocr_real.py -q` | Pinned-model image-only, mixed, `/Rotate 270`, missing-field and native-conflict cases; primary proof blocks the Python socket |
| WP2A rotation geometry | `cd bim_review_engine; python -m pytest tests/test_wp2a_rotation_geometry.py -q` | 0/90/180/270 stored-frame vectors, CropBox origin, display orientation, equivalent displayed drawing, evidence/viewer mapping, legacy requeue; the opt-in real-collection test runs only when `BIM_REAL_17184_ROOT` points at a local copy |
| Review-assistant scoping | `cd bim_review_engine; python -m pytest tests/test_wp6_review_assistant.py -q` | Unknown short element marks (`U9`) are refused/clarified, never answered project-wide; known short marks still filter; drawing/mark ambiguity, coverage and reviewer-state honesty |
| CORE-AI-6 selected-record assistant context | `cd bim_review_engine; python -m pytest tests/test_core_ai_6_context_assistant.py -q`; `cd desktop; npm run test:assistant-context; npm run test:assistant` | Validated finding/comparison context, project/run/stale/unknown-record refusals, ambiguous-reference clarification, inquiry/rejected/pending wording, evidence/drawing/admission answers, navigation-target validation and a real bridge subprocess |
| CORE-AI-6R browser/navigation acceptance | `cd desktop; npm run build; npm run test:layout:browser`; isolated Tauri/WebView2 run with `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT` | 4/4 navigation-restore cases, Results/project/review interaction, assistant context chip, contextual finding/comparison answers and `openFindingInReview`/`openComparisonDetail`; 3 pre-existing `verkefni` closed-details audit failures are reported separately, never counted as passes |
| CORE-AI-7 Results/bridge responsiveness | `cd desktop; npm run build; node ..\snapshots\core_ai_7\responsiveness_probe.mjs --out ..\snapshots\core_ai_7\probe.json`; isolated Tauri/WebView2 run | Duplicate projection calls 7+7 → 0+1 per cold open, ask queue wait 8.116 s → 1.034 s (processing unchanged ~0.45 s), native cold ask 37.9 s → ~3.08 s median, contextual finding/comparison navigation, 0 console/page/request errors |
| CORE-AI-8 projection cache/run identity + bridge concurrency | `cd desktop; npm run build; node ..\snapshots\core_ai_8\cache_safety_probe.mjs --out ..\snapshots\core_ai_8\cache-safety.json`; `python ..\snapshots\core_ai_8\bridge_concurrency_probe.py --rounds 5 --out ..\snapshots\core_ai_8\perf-concurrency.json`; `python ..\snapshots\core_ai_8\engine_time_probe.py`; isolated Tauri/WebView2 run | Eight cache/invalidation cases plus a reproduced run-identity mix (new run's evidence under the old run) now refused with an explicit notice; six read-only bridge children concurrent with identical facts (2.51× wall speed-up), 417 writer commits interleaved with 0 read/writer errors, locked/corrupt/missing database and killed-child paths fail truthfully; native Results/contextual/finding/comparison journeys with 0 console/page/request errors; no async conversion |
| CORE-RESULTS-9 finding-evidence native acceptance | `python snapshots\core_results_9\tools\build_fixture.py --force`; isolated Tauri/WebView2 debug app on `%TEMP%\kilo\core_results_9\gui`; `node snapshots\core_results_9\tools\native_evidence_probe.mjs --fixture ... --out ...` | 8/8 native journeys: Results initialization, accepted finding with two-sided PDFs and recorded point markers, fresh contextual evidence answer from persisted facts, existing finding navigation, finding switch, project switch, project-B answer, and contract refresh; drawing/path/page/uid/status agreement and no cross-finding/project/run leakage; 0 console/page/request errors; one real `review-assistant --context-json` bridge child observed. No production source change |
| CORE-REPORTS-1 PDF reporting acceptance | `cd bim_review_engine; python -m pytest tests/test_core_reports_1_consistency.py tests/test_phase5d_report.py tests/test_reporting.py tests/test_report_export_honesty.py tests/test_pdf_template.py tests/test_phase27_pdf_localization.py tests/test_core3bp_pdf_truth.py tests/test_core_q7_comparison_relationship_truth.py -q`; `python snapshots\core_reports_1\tools\report_probe.py --force`; isolated Tauri/WebView2 app + `node snapshots\core_reports_1\tools\native_export_probe.mjs --out <isolated core_reports_1 dir>` | 13 production-builder variants (both kinds/templates, all/confirmed scope, evidence on/off, changed source, unavailable source, empty run) with rendered-page inspection and 0 failed assertions; native management/detailed/confirmed-default-no-evidence exports saved, page-counted and opened, cancel notice verified; stale comparisons never current, no mojibake, no empty evidence heading. Installed/frozen GUI export remains NOT VERIFIED |
| REPORT-PERF-1 report text-measurement fast path (released 0.9.4) | `cd bim_review_engine; python -m pytest tests/test_report_performance.py -q`; `python snapshots\report_perf1\tools\equivalence_probe.py --custom-font C:\Windows\Fonts\arial.ttf --out ...`; `python snapshots\report_perf1\tools\stage_profile.py --legacy-width ...` vs without; `python snapshots\report_perf1\tools\ab_compare.py ...`; native source app + `node snapshots\report_perf1\tools\native_report_probe.mjs ...`; installed 0.9.3/0.9.4 engine report timings | 20 tests prove `Fonts.width` is exactly `Font.text_length`, the bold cache key, the sanitize path, the defensive fallback and stable wrapping. The committed probe covers every BMP code point, astral samples, randomized strings and long strings: 342,304 measurements, 0 mismatches, worst delta 0.0. On the 82-page fixture: source app 18.97 s → 4.39 s (4.32×); installed 0.9.3 → 0.9.4 20.12 s → 5.64 s (3.57×); peak memory 102.6 → 103.3 MB. The strengthened A/B proves identical text layout, decoded image pixels/rects, full drawings/markers, rendered page pixels and evidence counts across both kinds and templates (raw bytes differ only by PyMuPDF's random trailer `/ID`). Native source-app Save As/cancel verified. Installed 0.9.4 engine built both report kinds; installed UI native Save As was not re-automated in the 0.9.4 check (0.9.3 verified it; path unchanged). No schema/contract/installer change |
| RELEASE-P4 deterministic terminology contract | `cd desktop; npm run test:layout`; `cd ..\bim_review_engine; python -m pytest tests/test_report_terminology.py tests/test_report_export_honesty.py -q` | Trust/open-question/report wording no longer attributes deterministic findings to AI inference; the coverage detail rows are secondary; the PDF origin heading is neutral and external-AI disclosure is preserved only where a provider actually processed data. Presentation-only; no comparator/schema/provider change |
| FINAL PILOT assistant and provider-origin truth | `cd bim_review_engine; python -m pytest tests/test_wp6_review_assistant.py tests/test_core_ai_6_context_assistant.py tests/test_report_terminology.py tests/test_report_export_honesty.py -q`; `cd ..\desktop; npm run test:assistant; npm run test:assistant-context; npm run test:analysis-copy; npm run test:layout` | 53 assistant tests: 17 English variants map to their own intent; short follow-ups require a validated selected record and do not override explicit questions; provider-origin limitations/trust note/summary label are not presented as local dimension evidence; the installed five-turn journey is recorded in `snapshots/final_pilot/assistant-multiturn.json` |
| CORE-Q1 detection quality | `cd bim_review_engine; python -m pytest tests/test_core_q1_detection_quality.py -q` | 4 rule regressions (termination-corroborated span, unchanged agreeing span, contradictory value still refused, annotation version) + 5 production-pipeline ground-truth cases (equal, discrepancy, discrepancy drawn with production overshoot, distinct subjects, missing scale); the overshoot rules fail against the pre-CORE-Q1 implementation |
| CONSTRUCTION REVIEW-1 cross-page grid correspondence | `cd bim_review_engine; python -m pytest tests/test_construction_review_1_grid_correspondence.py -q`; opt-in real DB via `$env:BIM_CR1_REAL_DB=<preserved 44-sheet sqlite3>` | 9 unit cases: confirmed-only gate, value-independent axis-pair selection (different values still admitted), two conflicting readings on one page refused, duplicate chain readings collapsed, non-confirmed/outside-interval/non-mm/non-native/missing-scale refusals, truthful gap mapping; the opt-in production-path case re-runs `run_native_dimension_comparison` on a disposable copy and asserts 2 confirmed systems, 5 admitted grid comparisons, 5 equalities, 0 different/refused/findings and `v1_grid_correspondence` provenance |
| **CONSTRUCTION REVIEW-13 first-pass execution order** | `cd bim_review_engine; python -m pytest tests/test_construction_review_1_grid_correspondence.py -q`; opt-in real DB via `$env:BIM_CR1_REAL_DB=<current 44-sheet sqlite3>` | 12 tests: the existing CR1 unit/real coverage plus `test_merge_independent_shared_section_adds_confirming_basis` (graph-derived relationship merged without invented targets/values) and `test_real_44_sheet_first_pass_admits_grid_without_prior_comparison_rows`, which deletes all persisted comparison/finding rows on a disposable copy and asserts the **first** production comparison pass inserts 18 rows (13 type-level + 5 grid), 2 systems, 2 page pairs, 5 admitted/equal grid comparisons and 0 refused. The test fails against the pre-CR13 order (13 inserted, grid `not_applicable`, 0 systems) |
| **CONSTRUCTION REVIEW-14 source-evidence gate** | `git status` + checkpoint hash verification; `cd bim_review_engine; python -m pytest tests/test_construction_review_1_grid_correspondence.py tests/test_construction_review_12_opening_independence.py -q` | No production change. The intake audit found no newly supplied coherent real project: 0 files newer than 2026-11-07 in `Downloads`/`Desktop`/`Documents`, no removable drive, workspace PDFs are synthetic/report artifacts, preserved 19-family corpus manifests dated 2026-11-06. Both CR12 checkpoints verify (2,306 and 2,319 entries; 0 missing/mismatched). Focused tests **14 passed / 2 skipped** (opt-in real-database cases). The CR13 isolated-suite baseline is carried forward and was not re-run because no source changed. See `CONSTRUCTION_REVIEW_14_EVIDENCE_READINESS.md` and `snapshots/construction_review_14/intake-scan.json` |
| **CONSTRUCTION REVIEW-15 external corpus + imperial scale** | `cd bim_review_engine; python -m pytest tests/test_scale_convention.py -q`; neighbours `tests/test_drawing_views.py tests/test_dimension_annotations.py tests/test_dimension_interpretation.py tests/test_generalization_4b_view_segmentation.py tests/test_generalization_4a_duplicate_submission.py tests/test_core3a_cross_view.py tests/test_core3b_cross_revision.py tests/test_phase5h_quality_safeguards.py tests/test_phase5i_frozen_artifacts.py -q`; real set through `python tools/run_generalization_baseline.py --corpus <benchmark>\\corpus --out <analysis> --mode native` | 29 scale tests: metric preservation, imperial conversions (`1/8"=1'-0"`→96 … `1"=30'-0"`→360), non-label refusals, heading cleanup, an imperial view becomes `explicit` `(48,)`, a 100 pt span is validated at `1/4"=1'-0"`, a non-agreeing span is refused, and an imperial `5'-6"` dimension is never admitted as mm. Real 49-page 7-discipline set: 49/49 native pages, explicit views 0→124/138, comparisons 0, findings 3 unchanged, index 33.37→53.89 s. Focused regression 29+49+168+39+163(+2 skipped, 1 documented pre-existing Stage 4B2R baseline)+109 passed. Full single-process suite NOT run (documented CPython access-violation history). Native GUI/Save As NOT VERIFIED. Source bytes outside Git. See `CONSTRUCTION_REVIEW_15_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-16 unified measurement quantity model** | `cd bim_review_engine; python -m pytest tests/test_engineering_quantity.py tests/test_scale_convention.py tests/test_dimension_annotations.py -q`; neighbours `tests/test_core_q1_detection_quality.py tests/test_core_q2_subject_identity.py tests/test_core_q3_view_label_classification.py tests/test_core_q4_footprint_recovery.py tests/test_core_q7_comparison_relationship_truth.py tests/test_adaptive_engine_2a_measurement_subject.py tests/test_stage4b2_native_dimension_comparison.py tests/test_stage4b2r_remediation.py tests/test_generalization_4c_subject_binding.py tests/test_generalization_4d_leader_component.py tests/test_construction_review_*.py tests/test_core_q5_cross_drawing_binding.py tests/test_core_q6_view_reference_consistency.py tests/test_core_q10_grid_axes.py tests/test_core_q12_grid_correspondence.py tests/test_phase5i_frozen_artifacts.py tests/test_phase5h_quality_safeguards.py tests/test_core_reports_1_consistency.py tests/test_stage4b_p1_provenance.py tests/test_report_export_honesty.py tests/test_report_terminology.py tests/test_wp6_review_assistant.py -q`; real sets through `python tools/run_generalization_baseline.py --corpus <benchmark>\\corpus --out <analysis> --mode native --sets wcu_upper_campus --force` | 37 quantity-model tests: bare-mm identity, `mm`/`cm`/`m`, Icelandic decimal comma, space-grouped mm, imperial feet-inches incl. mixed fractions and typographic primes, exactness (not rounded to whole mm), and refusals for `DN100`, `Ø110`, slope, scale, angle, area, `2x6`, datum, negative datum, date, boilerplate and drawing identifier. Real 49-page WCU set: annotations **288→1,073 / 0→244 supported** (all imperial, scale-corroborated), views 138 (124 explicit), findings 3, comparisons 0 unchanged; index 48.12 s (CR15 53.89 s). Real Icelandic metric `case-USK24030047`: 43 supported, 186 ambiguous, 17 observed (4 new explicit-unit note values), 2 refused, 1 R-D1 finding, 0 comparisons. Focused regression 78 + 157(+1 documented pre-existing Stage 4B2R baseline) + 212(+5 skipped) + 105(+1 skipped) + 21 passed. Full single-process suite NOT run. Native GUI/Save As NOT VERIFIED. See `CONSTRUCTION_REVIEW_16_IMPLEMENTATION_AND_TESTING.md` |
| **CONSTRUCTION REVIEW-17 value-independent feature-span subject** | `cd bim_review_engine; python -m pytest tests/test_construction_review_17_feature_span.py -q`; neighbours `tests/test_adaptive_engine_2a_measurement_subject.py tests/test_construction_review_1_grid_correspondence.py tests/test_core_q10_grid_axes.py tests/test_core_q12_grid_correspondence.py tests/test_dimension_annotations.py tests/test_construction_review_7_dimension_chain.py tests/test_core_q4_footprint_recovery.py -q` | 11 production-path tests: a horizontal and a vertical feature span reach stage E with a value-independent `page_feature_pair` identity; competing and missing feature lines are withheld; a third distractor line never moves a binding; 1000 and 1005 on the same feature pair keep one identity; a closed footprint keeps its footprint subject; an imperial `3'-6"` span is admitted from a normalised quantity; coverage/contract expose the class with 0 comparison-admitted subjects; `1'-0" + 2'-0" = 3'-0"` completes consistently and a `3'-0 1/2"` overall produces one advisory R-J1 inquiry. Real WCU 49 pages: 132 admitted / 72 withheld / 132 identities, 171/244 supported rows with a subject (up from 39), 0 comparisons, 3 findings unchanged, 8 imperial R-J1 chains all consistent exact; re-index 55.14 s, detect 0.66 s. Real metric `case-USK24030047`: annotation rows identical (43 supported), 11 admitted feature subjects, 0 comparisons, 1 R-D1 finding, 2 R-J1 chains consistent. Isolated full suite 275 files / 3,274 passed / 14 skipped / 5 failed (4 documented baselines + the then-stale Phase 5H/5I hash, now 49/49) / 0 crashes; Rust 177+3 (1 ignored); desktop typecheck + 146/146 layout + analysis/assistant contracts; packaging guards. Native GUI rendering of the new Results row and Save As NOT VERIFIED. See `CONSTRUCTION_REVIEW_17_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-18 value-independent candidate geometry** | `cd bim_review_engine; python -m pytest tests/test_construction_review_18_value_independence.py tests/test_construction_review_17_feature_span.py -q`; neighbours `tests/test_dimension_annotations.py tests/test_construction_review_7_dimension_chain.py tests/test_duplicate_dimension.py tests/test_core_q1_detection_quality.py tests/test_core_q2_subject_identity.py tests/test_adaptive_engine_2a_measurement_subject.py tests/test_construction_review_8_foundation.py tests/test_construction_review_10_opening_schedule.py tests/test_construction_review_11_opening_property.py tests/test_construction_review_12_opening_independence.py tests/test_core_reports_1_consistency.py -q` | 3 production-path adversarial tests: the same drawing with 1000 vs 1300 selects a real line but is `geometry_stable=false` / `value_validated_competing_extent`, and the feature subject is withheld with `annotation_geometry_selection_value_dependent`; two overlapping extents are withheld; a single plausible line stays admitted with `value_used_for_identity=false`. Both adversarial tests fail against the pre-CR18 qualification functions. Real WCU A/B: 1,073 annotations / 244 supported unchanged, 0 line/boundary changes; feature subjects 132 → 111, withheld 72 → 94, value-dependent 26, subjects 171 → 150. Real metric `case-USK24030047`: 43 supported, 10 feature subjects, 27 withheld (1 value-dependent). Results coverage, both PDFs (1.5.26) and the assistant do not call a feature span a building element. Native debug app: 111/94/26, 244/1073, both native Save As reports. New Icelandic metric multidiscipline acquisition BLOCKED. See `CONSTRUCTION_REVIEW_18_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-19 geometry-first correspondence and open metric benchmark** | `cd bim_review_engine; python -m pytest tests/test_construction_review_19_geometry_first.py tests/test_construction_review_18_value_independence.py tests/test_construction_review_17_feature_span.py -q`; focused neighbours `tests/test_dimension_annotations.py tests/test_dimension_interpretation.py tests/test_duplicate_dimension.py tests/test_phase4e4_contracts.py tests/test_phase5d_report.py tests/test_reporting.py tests/test_report_terminology.py tests/test_core_reports_1_consistency.py tests/test_construction_review_8_foundation.py tests/test_core_q7_comparison_relationship_truth.py tests/test_stage4b_p1_provenance.py -q`; real WCU pipeline via `desktop/bridge/bim_bridge.py scan/pipeline --native-dimension-comparison` in an isolated data root; native source app with isolated `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER` and `BIM_DEBUG_WS_PORT` | 7 new production-path tests: correct/small/large contradictory values keep the same selected line, boundaries and subject; stacked parallel strings; equal-length unrelated features; missing termination; metric and imperial; `/Rotate 90`; coverage/contract contradiction counts. CR18 test updated to the corrected invariant; 134 focused tests passed/1 skipped. Real WCU A/B: 1,073 annotations / 244 supported unchanged, 9 rows changed, 111 → 129 subjects, 0 lost, 18 recovered, 26 → 8 value-dependent withheld, 0 comparisons, 3 findings, R-J1 8/8 exact. BIM4LCA CC BY-SA 4.0 Office Timber BuildingPermit ARCH/STRUCTURAL/HVAC/ELE IFC acquired and hash-verified (ARCH 80,494,660 / DF2A…; STRUCTURAL 2,459,650 / 3BEF…; HVAC 403,631,472 / 5711…; ELE 6,253,677 / 1142…); model-derived 1:150 ARCH plan PDF (SHA 545D…) read by the production engine with 2 supported model-derived dimensions and a separate hidden oracle. Native app: 49 pages, 3 findings, 0 comparisons, review accepted/persisted across restart, assistant and both PDFs through native Save As (5-page management / 15-page detailed). Rust 177+3 (1 ignored), frontend 146/146 + contracts, packaging guards. Isolated per-file suite 277 files / 3,284 passed / 14 skipped / 5 failed (4 known baselines + the Phase 5I hash, which passed 21/21 after the logged re-baseline). Fresh folder full review, stop/resume, installed/frozen GUI NOT VERIFIED. See `CONSTRUCTION_REVIEW_19_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-20 existing comparison integration and controlled metric benchmark** | `cd bim_review_engine; python -m pytest tests/test_construction_review_20_page_relationship.py tests/test_general_annotation_comparison.py tests/test_core_q5_cross_drawing_binding.py tests/test_core_q6_view_reference_consistency.py tests/test_core_q7_comparison_relationship_truth.py tests/test_stage4b_p1_provenance.py tests/test_construction_review_1_grid_correspondence.py -q`; `cd desktop/src-tauri; $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test`; `cd desktop; npm run typecheck; npm run test:layout`; packaging guards; `cd bim_review_engine; python tools/run_suite_isolated.py --json ..\snapshots\construction_review_20\suite-isolated.json` | 2 new tests use a real printed reference (no edge injection) and assert the equal type-level comparison carries `page_relationship` while CORE-Q7 `relationship` stays empty; the no-reference case produces no comparison. Focused 73 passed/2 skipped; Rust 177 unit + 3 integration (1 ignored), jobs 44; frontend 146/146; packaging passes; isolated 278 files / 3,290 passed / 14 skipped / 4 known baselines. Real 44-sheet first pass 13 type-level + 5 grid equal comparisons (18 records, 4 project-identity inquiries), repeat 0 inserted / 18 deduplicated. Actual source Tauri/WebView2 UI with `BIM_V2_DEV=1`: fresh V2 local folder review 18 comparisons (V2-disabled grunn: 0) / 18 equal / 7 findings, R-I1 accepted and persisted across restart, assistant 18/18/10, both PDFs via native Save As (9/70 pages). Model-derived BIM4LCA ARCH/STRUCT Level_02 alignment 48/48 columns (0.001 mm) and one equal `TYPELEVEL:K1` comparison; changed value → one inquiry, different mark/unrelated equal/no reference → 0. Installed/frozen GUI, single-process suite and a second real producer holdout NOT VERIFIED. See `CONSTRUCTION_REVIEW_20_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-21 scale-cue recognition and V1/V2 audit** | `cd bim_review_engine; python -m pytest tests/test_construction_review_21_scale_cue.py tests/test_scale_convention.py tests/test_drawing_views.py tests/test_dimension_annotations.py -q`; opt-in real source `$env:BIM_CR21_FARMHOUSE_PDF=<CC BY-SA 3.0 farmhouse PDF>; python -m pytest tests/test_construction_review_21_scale_cue.py -q`; full suite `python tools/run_suite_isolated.py --json ..\snapshots\construction_review_21\suite-isolated.json`; `cd desktop; npm run typecheck; npm run test:layout`; `cd desktop/src-tauri; $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test`; packaging guards | 28 CR21 tests: explicit metric/imperial/Icelandic cue forms, `@A1`, ASCII variants, hyphenated mixed inch, refusal of prose and incomplete labels, a cue-prefixed scale becomes an explicit view, it governs a real 100 pt measurement, a wrong cue scale refuses a contradiction, a title-block token stays a non-declaration, and the opt-in real farmhouse PDF yields explicit scales 48 and 8. Real farmhouse: 25 pages, 25 → 50 views, 45 explicit/1 ambiguous/4 unresolved, 0 → 9 scale-corroborated dimensions, 0 comparisons/0 findings. 44-sheet metric regression row-identical (3 040 annotations, 293 views, 18 equal comparisons). V1/V2 audit: preserved CR20 run is V1, no `analysis_mode`/`v2_*` record; unauthorized V2 refusal reproduced; read-only planner 88 page + 0 relationship requirements. Rust 179 + 3 (1 ignored); frontend 146/146; packaging guards pass. Native isolated Tauri/WebView2 loaded the farmhouse Results (25/25, 0 findings/comparisons, V2 `Á ekki við`, 10 limitations); native Save As, installed GUI, V2 tasks and cancellation NOT VERIFIED. See `CONSTRUCTION_REVIEW_21_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-22 V2 engineering integration** | `cd bim_review_engine; python -m pytest tests/test_construction_review_22_v2_integration.py tests/test_planning_envelope_cache.py -q`; regression `python -m pytest tests/test_v2_drawing_model.py tests/test_v2_comparison_pipeline.py tests/test_v2_native_pdf_evidence.py tests/test_construction_review_20_page_relationship.py tests/test_core_q7_comparison_relationship_truth.py -q`; `cd desktop; npm run typecheck; npm run test:layout; npm run test:localization; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context`; `cd desktop/src-tauri; $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test`; packaging guards; `cd bim_review_engine; python tools/run_suite_isolated.py --json ..\snapshots\construction_review_22\suite-isolated.json` | 7 CR22 tests: drawing-model projection, V2 relationship requirement + equal record, changed-value advisory candidate, different-mark refusal, shared-section exact-subject admission, no-subject refusal, and V2-duplicate provenance with no double claim; envelope-cache test proves one projection per follow-up plan. Real 44-sheet disposable copy: 92 requirements, 4 relationship, 13 V2 equal comparisons inserted, 0 different/refused, 0 findings; repeat 0 inserted / 13 deduplicated / 92 reused; contract 18 current / 10 claims; V2 mode `completed` with 89 open mandatory (truthful partial). Performance `run_from_plan` 43.1 s → 1.03 s; V2 pass 19.6 s → 3.46–4.52 s. Native isolated Tauri/WebView2 loaded the V2 project, showed 18/18 equal comparisons, 10 claims, 7 findings, 89 open, `Hlutaþekja`, `V2 Ófullnægjandi gögn`, and persisted an accepted R-H1 review across a full process restart. A fresh native folder-to-V2 run, native Save As, assistant interaction, V2 pause/stop, installed/frozen and real professional cross-discipline generalization NOT VERIFIED/BLOCKED. See `CONSTRUCTION_REVIEW_22_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-23 release readiness / accounting truth** | `cd bim_review_engine; python -m pytest tests/test_construction_review_23_accounting_truth.py tests/test_offline_core2_accountability.py tests/test_construction_review_22_v2_integration.py tests/test_core_q7_comparison_relationship_truth.py tests/test_stage4b_p1_provenance.py tests/test_construction_review_8_foundation.py tests/test_core_reports_1_consistency.py tests/test_core3bp_pdf_truth.py -q`; `cd desktop; npm run typecheck; npm run test:layout; npm run test:localization; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context; npm run test:assistant; npm run test:state`; `cd desktop/src-tauri; $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test`; packaging guards; `cd bim_review_engine; python tools/run_suite_isolated.py --json ..\snapshots\construction_review_23\suite-final.json` | 3 accounting-truth tests: deferred local V2 tasks never raise external-request counts, explicit external uncertainty is preserved, durable provider usage overrides task states; focused 85 passed. Fresh real 20-page source-app run: 415 annotations/17 supported/33 views/14 references/6 advisory R-D1/0 comparisons/0 provider responses, partial coverage truthful, accepted review persisted across restart, both PDFs, assistant 0 comparisons. Real regressions: WCU 49 pages/1,073 annotations/244 supported/0 comparisons/3 findings; Icelandic 20 pages/252/43/0/1; preserved 44-sheet 18 current/10 claims and V2 0 inserted/13 deduplicated/92 reused/89 open. Packaging preflight pass; no installer built. Native Save As, stop/resume, installed/frozen and genuine upgrade NOT VERIFIED; Engineering BETA NO-GO. See `CONSTRUCTION_REVIEW_23_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-33 drawing addition and process lifecycle** | `cd desktop; npm run typecheck; npm run test:layout; npm run test:localization; npm run test:missing-drawings; npm run build; npm run test:layout:browser`; `cd src-tauri; $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test`; `cd ../bim_review_engine; python tools\run_suite_isolated.py --json ..\snapshots\construction_review_33\suite-isolated.json --timeout 600` | Rust: `add_source_drawings` copies a valid PDF and leaves the original byte-identical; invalid extension/header, duplicate selection and pre-existing names are refused/skipped without overwrite; case-insensitive containment; the bridge Job test proves an already-exited child is reported as exited, not as a live assignment failure. Native isolated Tauri/WebView2: fresh 115-PDF wizard registration, 19 findings / 24 equal comparisons / 14 missing targets / 89 occurrences, source evidence, deferred review, in-app `Bæta við teikningum…` copy of the omitted 21-occurrence sheet, UI re-analysis to 13 targets / 68 occurrences / 18 findings / 24 equal comparisons, no new comparison, old run and deferred review preserved, restart, duplicate-input deduplication, unchanged-repeat reuse, assistant 24/22, management 9-page and detailed 113-page native Save As, cancel with no file. Process lifecycle: forced app kill during a live `review-report` child (28688) left no orphan and no partial file; clean close left 0 bridge processes. CR29 containment 22/22. CR33 checkpoint `cr33-source-final-20261111T1915Z` has 3,239 files / 461,127,866 bytes with 0 SHA-256 mismatches. Full installed/frozen acceptance and a natural long OCR stall NOT VERIFIED. See `CONSTRUCTION_REVIEW_33_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-34 internal qualification candidate preflight** | `cd desktop/src-tauri; $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test`; `powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\workspace_paths.tests.ps1`; the other `desktop\packaging\*.tests.ps1`; `$env:BIM_FROZEN_ENGINE="...\desktop\src-tauri\engine\bim_bridge.exe"; .venv-ocr\Scripts\python -m pytest tests\test_installer_phase1_frozen_ocr.py tests\test_installer_phase1s_frozen_authority.py -q`; `.\build_release.ps1 -Mode installed -Channel qualification -QualificationId cr34-qual-01 -QualificationOcr -OfflineWebView2 -ValidateOnly` | Rust 191 unit + 3 integration (1 ignored); 11 add-drawings tests including injected rollback, case-insensitive collision, leftover `.tmp`, and real junction/cycle cases. All packaging guard suites pass; the real sibling `…sn` was added to the stale deny list (no source folder moved) and `workspace_paths` is now fully green. Frozen OCR acceptance 20 passed / 2 expected native-only skips; real frozen OCR ran (6 regions, 2 completed) and `ocr-status` verified the approved marker/models. The qualification artifact is `dist/qualification/cr34-qual-01/Teikningayfirferd-Setup-0.5.3-qual-cr34-qual-01-x64.exe` (344,967,239 bytes, SHA-256 `925DE29B931566466E3B388CC31675D7B04BADE55333059F72547884B06C6E6C`), unsigned and not installed. Stage 3 real OCR diagnosis: 23 collected, 5 completed in 300 s, the A0 case still inside bounded 90 s inference attempts at 150 s; Verkís 9 passed / 2 deterministic OCR-identity refusals; CR29 containment 22/22. Installed review workflow, native Save As in an installed app, database upgrade, uninstall and genuine upgrade are BLOCKED/NOT VERIFIED because no isolated disposable Windows environment exists. See `CONSTRUCTION_REVIEW_34_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-32 user-assisted missing drawings and real-subject adjudication** | `cd desktop; npm run typecheck; npm run test:layout; npm run test:localization; npm run test:missing-drawings; npm run build; npm run test:layout:browser`; `cd ../bim_review_engine; python -m pytest tests/test_references.py tests/test_view_references.py tests/test_construction_review_31_finding_precision.py tests/test_construction_review_4_body_references.py tests/test_phase4e4_contracts.py tests/test_reporting.py tests/test_report_export_honesty.py tests/test_wp6_review_assistant.py -q`; `cd desktop/src-tauri; $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test` | The missing-drawings helper groups document-completeness targets, sums occurrences, collects observed source drawings, excludes stale/reference-quality rows and ignores context-only sources (5 scenarios). The rendered browser harness passes the synthetic card (heading, target, both actions, honesty copy) and retains the 3 pre-existing `verkefni` closed-`<details>` failures. A disposable SET-A 115→116-sheet add-back proof resolved the removed target (`21031-TC-902-20100-3-00-001`, 21 occurrences), preserved the prior run and accepted review, and inserted no duplicate comparison; all 67 absent callout targets and 2 body references are surfaced while 450 note tokens are not drawings. SET-A adjudication: 24 records / 22 claims, 0 new same-subject checks (schedule type labels are separate declaration-anchor views with no region). AEC-Bench: the claimed `3 / L7-05` callout is not present in the extractable native text. Isolated source Tauri/WebView2: 13 real missing targets, row→Review, reanalysis confirmation cancel. Full Python suite, real OCR baselines, native Save As, reports, restart and installed/frozen app NOT VERIFIED. See `CONSTRUCTION_REVIEW_32_ACCEPTANCE.md` |
| **CONSTRUCTION REVIEW-34-R1 frozen candidate closeout and containment** | `python snapshots\construction_review_34_r1\tools\reconcile_checkpoints.py`; `.venv-ocr\Scripts\python snapshots\construction_review_34_r1\tools\frozen_job_containment.py harness`; `.venv-ocr\Scripts\python snapshots\construction_review_34_r1\tools\frozen_job_containment.py frozen-ocr`; candidate `Get-FileHash`/manifest/`SHA256SUMS.txt` checks | Checkpoint reconciliation is exact: CR33 payload 3,239/461,127,866; CR34 payload 3,120/156,913,552; the 134 CR33-only files are the staged engine (129) and pytest cache (5), not source; the CR34 recheck file corrects the "nothing was written" claim. Candidate `925DE29B…6C6E6C` / 344,967,239 bytes and its manifest, checksums and 129-file engine all match. Frozen OCR Job containment PASS: the frozen parent owns a Job, `bim_bridge.exe --ocr-inference-worker` is inside it and the parent is not, and the worker dies on the 90 s deadline, `KILL_ON_JOB_CLOSE` and parent death with no orphan; a sentinel survives. Tauri/NSIS failed twice before success and the precise error was not retained; packaging determinism NOT PROVEN. Installed acceptance remains BLOCKED (no isolated Windows environment). See `CONSTRUCTION_REVIEW_34_R1_FROZEN_CANDIDATE_CLOSEOUT.md` |
| **CONSTRUCTION REVIEW-25 subject-local cross-drawing authority** | `cd bim_review_engine; python -m pytest tests/test_construction_review_25_subject_local_correlation.py tests/test_construction_review_24_cross_drawing_revision.py tests/test_core_q5_cross_drawing_binding.py tests/test_core_q6_view_reference_consistency.py tests/test_core_q7_comparison_relationship_truth.py -q`; benchmark `python snapshots\construction_review_25\tools\run_subject_local_benchmark.py`; real regression `python snapshots\construction_review_25\tools\measure_preserved_runs.py`; CR24 clinic reclassification `python snapshots\construction_review_25\tools\rerun_cr24_clinic.py`; native acceptance `node snapshots\construction_review_25\tools\native_acceptance.mjs` (isolated app) | 9 new tests: subject-local callout equal and changed; page note with target subject outside the referenced view refused with `cross_drawing_subject_local_reference_unproven`; callout to another view refused; equal value/different mark and missing reference produce no pair; ambiguous target view refused; repeat detection keeps one current claim; declared ground truth. CR24 tests reclassified: page-note positives now assert the CR25 refusal; direct helper tests prove the default subject-local requirement. Controlled 7-scene production benchmark matches ground truth (2 admitted, 5 refused/no-pair); CR24 clinic page-note equal/changed now 0 cross-drawing; real 44-sheet remains 18 current (13+5), 4 findings, 0 cross-drawing; WCU/Icelandic unchanged. Full isolated suite 283 files / 3,353 passed / 15 skipped / 4 known baselines. Native source app: equal/changed/refused rows, 2 panes + 2 markers, review/save/restart, both native Save As reports, assistant 3 comparisons. Installed/frozen GUI NOT VERIFIED. See `CONSTRUCTION_REVIEW_25_IMPLEMENTATION_AND_TESTING.md` |
| **CONSTRUCTION REVIEW-24 cross-drawing revision admission** | `cd bim_review_engine; python -m pytest tests/test_construction_review_24_cross_drawing_revision.py tests/test_general_annotation_comparison.py tests/test_construction_review_20_page_relationship.py tests/test_core_q5_cross_drawing_binding.py tests/test_core_q6_view_reference_consistency.py tests/test_core_q7_comparison_relationship_truth.py tests/test_stage4b_p1_provenance.py -q`; benchmark `python snapshots\construction_review_24\tools\run_clinic_benchmark.py`; product `python snapshots\construction_review_24\tools\verify_clinic_product.py`; real regression `python snapshots\construction_review_24\tools\measure_preserved_runs.py`; full suite `python tools/run_suite_isolated.py --json ..\snapshots\construction_review_24\suite-isolated.json` | 14 new tests: distinct explicitly cross-referenced drawings with different revisions are admitted as value-independent type-level comparisons; equal and changed values; no reference, same printed base, project mismatch, different mark, unrelated equal value, ambiguous revision, non-native revision, bare reference and third-page reference refuse. Controlled buildingSMART Medical-Dental Clinic model-derived set (CC BY 4.0, hidden oracle): A/S K1 204/204 equal, 204/190 one advisory inquiry, ST1/ST2/ST3 level checks, negative controls correct. Real 44-sheet V1 baseline 18 current (13 type-level + 5 grid), 0 new cross-drawing, 0 new findings; WCU/Icelandic 0. Contract 1.55.0, native comparison 1.20.0; reports/assistant verified; native GUI/installed/frozen NOT VERIFIED. See `CONSTRUCTION_REVIEW_24_IMPLEMENTATION_AND_TESTING.md` |
| CONSTRUCTION REVIEW-2 value-independent cross-drawing correspondence | `cd bim_review_engine; python -m pytest tests/test_construction_review_2_value_independent.py tests/test_construction_review_1_grid_correspondence.py tests/test_core_q12_grid_correspondence.py -q`; opt-in 44-sheet regression via `$env:BIM_CR2_REAL_DB=<preserved 44-sheet sqlite3>` | 12 real-PDF tests: structural equal-value correspondence through the production comparator; genuine different-value correspondence reaching the unchanged comparator and producing one advisory `conflicting_dimension` inquiry; refusal without an independent relationship; refusal with a competing identity; refusal with a reversed view; refusal with a different scale cohort; contract overlap and fail-closed checks; changed-source and different-project refusals; repeat-pass idempotence; opt-in 44-sheet regression (2 structural systems, 5 pairs, 5 equal, 0 different/refused/findings, engineering complete, existing 13 comparisons and 1 finding preserved) |
| **CONSTRUCTION REVIEW-3 project-scoped explicit-property consistency** | `cd bim_review_engine; python -m pytest tests/test_construction_review_3_project_property.py -q`; regression: `python -m pytest tests/test_construction_review_1_grid_correspondence.py tests/test_construction_review_2_value_independent.py tests/test_adaptive_analysis.py tests/test_adaptive_engine_2a_measurement_subject.py tests/test_core_q12_grid_correspondence.py tests/test_core_q5_cross_drawing_binding.py tests/test_core_q6_view_reference_consistency.py tests/test_core_q7_comparison_relationship_truth.py -q` | 7 real-PDF production-pipeline tests: equal/different tagged levels and cover declarations, same-page value conflict, minority project number and exclusion, 1:1 project-number refusal, production V1 persistence and contract exposure, adaptive selection; the fixture writes real PDFs, runs the production extract+index path, and seeds the persisted native identity/title-block contract the production layer writes (the synthetic title block is not always recognized). No provider/OCR/VLM call |
| CORE-Q1 bridge measurement | `cd bim_review_engine; .venv-ocr\Scripts\python.exe tools\core_q1_measure.py --label after --work-dir $env:TEMP\core_q1_after --output snapshots\core_q1\measure-after.json` | Runs the 9 ground-truth collections through the real bridge (`scan` -> `extract` -> `index` -> `detect`, typed offline full review); the OCR case uses the pinned local engine. No provider, no network |
| CORE-Q11 grid-axis review package | `python -m pytest snapshots\core_q11\tests -q`; `python snapshots\core_q11\tools\verify_package.py ...`; `python snapshots\core_q11\tools\reconcile_runs.py --inputs snapshots\core_q11\data\reconciliation-inputs.json --out <result>` | Validated-inspection readiness, stale source/hash/ROI/annotation/manual-reading/scale refusals, page-wide ambiguity blocking, exact-pair blocking, missing/shared-context downgrade, 1,602-row reconciliation; no production database or comparison/finding write |
| CORE-Q8 real detection qualification | `cd bim_review_engine; python -m pytest tests/test_core_q8_detection_qualification.py -q` | Synthetic production-pipeline matrix plus the read-only 44-sheet funnel measurement; no production source change |
| CORE-Q12 / CORE-Q12R2 cross-page grid correspondence | `cd bim_review_engine; python -m pytest tests/test_core_q12_grid_correspondence.py tests/test_core_q12_reconciliation.py tests/test_core_q10_grid_axes.py -q`; `python snapshots\core_q12\tools\build_correspondence_package.py ... --expected-source-set snapshots\core_q12\data\expected-source-set.json`; `python snapshots\core_q12\tools\verify_correspondence_package.py ... --q11-summary snapshots\core_q11\readiness-summary.json`; `python snapshots\core_q12\tools\build_blocker_reproduction.py --out snapshots\core_q12\data\q12r-blocker-reproduction.json`; `python snapshots\core_q12\tools\observe_sqlite_sidecars.py --db <disposable> --out snapshots\core_q12\data\sqlite-sidecar-observation.json`; `python snapshots\core_q12\tools\record_preservation_q12r2.py --out snapshots\core_q12\data\preservation-q12r2.json` | 55 production-PDF cases + 33 reconciliation/verifier cases + 24 CORE-Q10 tests: confirmed two-span correspondence, no-relationship/mention-only candidate, scale-cohort candidate, partial-sequence/inset-only/changed-source insufficient, reversed/180-degree/multiple-family/identity-ambiguity ambiguous, rotated/no-shared-system/project-mismatch unsupported, page-wide ambiguity, fused/OCR/real-filename-only/contradictory-filename-only/missing-origin/missing-project/conflicting-project authority refusals, empty shared-target/identifier sets, placeholder discipline/identifier, same-pair `insufficient_grid_system_scope` production reproduction, loader comparison/graph/transitive paths, out-of-interval reconciliation, strict verifier span/Q11/shared-target/authority/equality mutation matrix, read-only and deterministic; real 44-sheet package maps 391/391 CORE-Q11 relationships (7 confirmed / 356 candidate / 28 ambiguous) with 0 failures over 2,361 checks; no comparison, finding, subject identity or review write |
| Installer engine-upgrade hook | `powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\installer_hooks.tests.ps1` | Static: both installed channels apply a pre-install hook that removes only the app-owned `$INSTDIR\engine`, never user data, and refuse downgrades; offline, no build |
| WP2B member-profile binding | `cd bim_review_engine; python -m pytest tests/test_member_profile_binding.py -q` | Production PDF path: profile alongside an elongated member strip becomes a type-level subject; one equal advisory comparison; refusals for a profile inside a bay, inside the measured member, a length/span dimension, two competing designations and an OCR-only label |
| GENERALIZATION-4A duplicate-submission correspondence | `cd bim_review_engine; python -m pytest tests/test_generalization_4a_duplicate_submission.py -q`; `python snapshots\generalization_4a\tools\setup_gui.py`; `python snapshots\generalization_4a\tools\export_evidence.py` | 19 production-path tests: equal duplicate submission, equal native printed identifier, controlled changed value, human review, different project/title, same date, same physical source, OCR-only authority, one-sided printed identity, below-floor structure, no matching geometry, ambiguous geometry, conflicting annotation scale, competing candidates and missing identity. The real `case-USK23070155` pair is re-indexed/detected through the production path, persisted, projected into Results with exact evidence rectangles, rendered in both report kinds and answered by the deterministic assistant. Synthetic PDFs; no provider/OCR/model; real PDFs only read |
| GENERALIZATION-4C termination-grounded subject binding | `cd bim_review_engine; python -m pytest tests/test_generalization_4c_subject_binding.py -q`; `python -m pytest tests/test_generalization_4b_view_segmentation.py tests/test_generalization_4a_duplicate_submission.py tests/test_core_q1_detection_quality.py tests/test_core_q2_subject_identity.py tests/test_core_q3_view_label_classification.py tests/test_core_q4_footprint_recovery.py tests/test_core_q5_cross_drawing_binding.py tests/test_core_q6_view_reference_consistency.py tests/test_core_q7_comparison_relationship_truth.py tests/test_core_q10_grid_axes.py -q`; `python snapshots\generalization_4c\tools\reindex_and_measure.py`; `python snapshots\generalization_4c\tools\audit_subject_evidence.py`; `python snapshots\generalization_4c\tools\build_ground_truth.py`; `python snapshots\generalization_4c\tools\build_evidence.py` | 16 tests: A–G stage separation, geometry-only identity independent of the printed value, competing span/value refusal, missing termination, view-local scale disagreement, semantic withholding, printed-mark stage E, rotated frame, OCR-origin advisory refusal, gutter geometry membership and two-view refusal, plus an extract→index persistence proof. Real corpus 82 admitted stage-D subjects, 82/82 source audit, 0 collisions, 0 semantic/false comparisons; G4A 1445 equality preserved. Synthetic PDFs; no provider/OCR/model; real PDFs only read |
| GENERALIZATION-4D leader-connected component semantics | `cd bim_review_engine; python -m pytest tests/test_generalization_4d_leader_component.py tests/test_generalization_4c_subject_binding.py -q`; `python snapshots\generalization_4d\tools\reindex_and_measure.py`; `python snapshots\generalization_4d\tools\build_evidence.py` | 7 tests: a material/thickness designation with a native leader to the measured plate reaches stage E; a profile leader that crosses the plate to the tube is refused; a label without a leader does not bind; two different leader-connected designations on one footprint are ambiguous; the semantic identity is identical for different printed values; stage D fails closed when the terminations do not bound the recorded span; versions. Real corpus 80 stage-D + 2 stage-E rows, 2 F.2 ambiguous refusals, 82/82 stage-D source-consistent (six baseline anchor mismatches corrected), 0 new comparisons/findings, stage F withheld, G4A 1445 equality preserved. Synthetic PDFs; no provider/OCR/model; real PDFs only read |
| GENERALIZATION-4E printed cross-view correspondence | `cd bim_review_engine; python -m pytest tests/test_generalization_4e_cross_view.py tests/test_generalization_4d_leader_component.py tests/test_drawing_views.py tests/test_view_references.py -q`; `python snapshots\generalization_4d\tools\reindex_and_measure.py` (19-family disposable re-index); `desktop\bridge\bim_bridge.py view-references --data-dir <isolated> --run-id <id>`; production `review-report` for both kinds | 15 tests: rotated right-side view label joins the heading; a native balloon admits a printed callout; no balloon, OCR-only label and competing target headings are refused; a second unrelated layout (`DEILI A.2`) transfers; same type label on two footprints is not one instance; two extents of one footprint share the instance but not the axis; stage F withholds without a source subject; a type/property pair without a comparison is representable; competing target instances are refused; leader components are not emitted to the comparator. Real corpus: 5 admitted view relationships, 2 stage-F view-correspondence-withheld rows, 0 subject-property pairs, 0 comparisons, G4A 1445 preserved, 2,453 annotations / 82 supported / 80 D / 2 E / 496 views unchanged. Bridge returns the F.3 target subject (90/200 mm) and a refused comparison. Both PDFs built; native Tauri GUI not exercised |
| GENERALIZATION-4G cross-drawing printed references | `cd bim_review_engine; python -m pytest tests/test_generalization_4g_cross_drawing_reference.py tests/test_view_references.py tests/test_core_q5_cross_drawing_binding.py tests/test_core_q6_view_reference_consistency.py tests/test_core_q7_comparison_relationship_truth.py -q`; `python snapshots\generalization_4g\tools\measure_view_references.py --db <isolated> --out <sanitized.json>`; `powershell -NoProfile -ExecutionPolicy Bypass -File snapshots\generalization_4g\tools\launch_gui.ps1` (isolated roots) | 8 new tests: a cross-drawing, cross-revision, unique-target printed reference is admitted with both revisions and `revision_difference_accepted`; a same-printed-base revision pair is still refused; a cross-drawing same-revision link keeps the legacy basis; an unknown printed base fails closed; an ambiguous target view, a bare marker bubble and an ungrounded source view are still refused; no subject/comparison authority is created. Real 44-sheet before/after: 13 → 289 admitted view links (276 new cross-drawing revision-difference links, 224 with reciprocal printed page references), 0 target engineering subjects, 0 new comparisons/findings, 13 equal type-level comparisons unchanged; 19-family corpus row-identical. Native Tauri/WebView2 source app: 289 supported links, two PDF panes, two evidence boxes, revision-difference note, project isolation, restart persistence, both reports and the assistant; native Save As and console-error capture not automated. Synthetic PDFs and real PDFs only read; no provider/OCR/model |
| CONSTRUCTION REVIEW-27 advisory raster apparatus | `cd bim_review_engine; python -m pytest tests/test_construction_review_27_raster_apparatus.py -q`; benchmark `.venv-ocr\Scripts\python.exe snapshots\construction_review_27\tools\evaluate_habs3.py`; production probe `.venv-ocr\Scripts\python.exe snapshots\construction_review_27\tools\production_habs_probe.py`; neighbours `python -m pytest tests/test_construction_review_26_raster_coverage_truth.py tests/test_dimension_annotations.py tests/test_ocr_integration.py tests/test_ocr_policy.py tests/test_offline_core1.py tests/test_offline_core2_full_review.py -q` | 12 tests: tick-bounded segment, text-on-line mask without glyph-edge ticks, missing termination refusal, advisory-only attach, changed printed value does not redirect geometry, no-scale/ambiguous-scale withholding, native/native-geometry untouched, disabled no-op, rotated refusal. Genuine HABS sheet 3: 12/12 apparatus spans within 0.44% at 1:48 (CR26 0/12; HoughLinesP rejected); production e2e 12 seeds / 2.09 s, 0 comparisons/findings/subjects. No provider/OCR model change; installed GUI and native Save As NOT VERIFIED |
| **CONSTRUCTION REVIEW-28 raster-origin R-J1 vertical slice and OCR gate** | `cd bim_review_engine; python -m pytest tests/test_construction_review_28_raster_chain.py tests/test_construction_review_28_real.py tests/test_construction_review_27_raster_apparatus.py tests/test_construction_review_7_dimension_chain.py -q`; benchmark `.venv-ocr\Scripts\python.exe snapshots\construction_review_28\tools\benchmark_suite.py`; reliability `.venv-ocr\Scripts\python.exe snapshots\construction_review_28\tools\ocr_reliability_probe.py low` then `high` in a fresh process; native acceptance `.venv-ocr` setup + `snapshots\construction_review_28\tools\launch_gui.ps1` + `node snapshots\construction_review_28\tools\native_acceptance.mjs` and `report_acceptance.mjs` | 24 deterministic + 2 real-OCR tests: narrow qualification gates, no native/raster mixing, tolerant OCR association, unit-declaration span, equal chain, changed-value inquiry, provenance. Image-only derivatives (0 native text/paths) produce 1 exact raster chain through the real OCR path; native counterpart same 800. Eight controls: changed 810 → 1 advisory inquiry; ambiguous scale/missing tick/interrupted line/OCR glyph error/decoy → safe refusals/no false join. OCR low budget interrupted with 6 pending regions and no crash; fresh process resumed attempts 2/1 and completed. Native Tauri/WebView2 source app: coverage, review evidence, assistant, both PDFs through native Save As, cancel, accepted review event persisted, 0 provider responses. Genuine archival scanned-chain generalization and hard per-region ONNX timeout remain NOT VERIFIED |
| Cross-project state guard | `cd desktop; npm run test:state` | A→B, A→B→A, rapid switching, same-project refresh and late-failure ordering against the production request registry |
| Icelandic presentation contract | `cd desktop; npm run test:localization` | Shared UI/PDF state, reason and dimension wording; English-leak negatives |
| Authentic report branding | `cd bim_review_engine; python -m pytest tests/test_pdf_template.py tests/test_presentation_is.py -q` | Packaged logo digest, true aspect ratio, per-page placement, fail-closed missing asset, localized comparison detail |
| Build-workspace guards | `powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\workspace_paths.tests.ps1` | Source-root + artifact-path guards; offline, no build |
| Release publication recovery | `powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\release_publish.tests.ps1` | Crash-recovery of publication + journal containment; offline |
| Qualification build channel | `powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\qualification.tests.ps1` | Release/qualification layout, id validation, duplicate refusal, DEV installation-identity + data-root isolation, `-ValidateOnly`; offline, no build |
| Self-contained WebView2 packaging | `powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\offline_installer.tests.ps1` | Narrow overlay, refusal of skip/download/embed modes, `-ValidateOnly` provenance, accepted 0.7.6 hash unchanged; offline, no build |
| Toolchain provenance | `powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\toolchain.tests.ps1` | Actual tool versions captured best-effort; offline |
| Isolated Save As harness guard | `powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\save_as_guard.tests.ps1` | Accepts only a fresh file inside the disposable root; refuses outside/traversal/existing files; verifies the actual result and cleanup; offline |
| Durable run recovery | `cd bim_review_engine; python -m pytest tests\test_run_liveness.py tests\test_bridge_commands.py -q` | Live worker is never reconciled; dead/stale worker becomes interrupted/stopped/partial; retry does not duplicate pages; accepted review survives |
| Offline qualification | `python -m tools.phase9_qualification`; `python -m tools.phase9_ground_truth` | Emits `snapshots/*` artifacts |
| Offline 116-document rehearsal | `python -m tools.phase116_rehearsal` | 116 distinct synthetic PDFs through the production + DEV pipeline; emits `snapshots/phase11-116/` |

Current results (this repository state):

- Python (RESULTS BULK REVIEW, single-process `python -m pytest tests -q`):
  **2 910 passed, 20 skipped, 1 failed** in 24m00s. The sole failure is the
  documented pre-existing audit `test_detection.py::test_package_has_no_network_or_ai_imports`
  (`run_liveness.py` imports `socket` since WP8-R); it is unrelated to bulk
  review. This run completed in one process; the historical long-lived native
  access violation did not reproduce. The isolated per-file runner remains the
  fallback when a single-process run stalls.
- Review visibility consistency (0.9.5): desktop typecheck and all contract
  scripts passed (layout **146/146**, review list, bulk review, localization,
  analysis, assistant, state); focused Python review tests **96 passed**; Rust
  **173 passed, 0 failed, 1 ignored** plus 3 integration tests. The isolated
  Tauri/WebView2 fixture passed single/bulk review under Virkar/Allar/Hafnað
  (all four decisions), the explicit Results `Óyfirfarið`/Allar/`Hafnað` filters,
  SQLite event/revision verification, full-process restart persistence and
  project A/B isolation with zero console/page/request errors. The installed
  0.9.5 frozen app repeated the same acceptance on the isolated fixture
  (`installed-native-*.json`); MAIN had 18 databases byte-identical to the
  pre-install backup after the upgrade.
- Python (historical, single process, before CORE-Q1): **1884 passed, 6 skipped,
  0 failed** (Phase 30 architecture regressions plus the Phase 25/27/29 coverage).
- Rust (RESULTS BULK REVIEW): **173 unit tests passed, 0 failed, 1 ignored; 3 integration tests passed** for the
  bulk command/validation additions; the full shell/integration execution is
  recorded in `BULK_REVIEW_RELEASE_ACCEPTANCE.md`.
- Rust (historical): **157 passed, 0 failed, 1 ignored** (154 library/shell
  including the new timeout/envelope/redaction tests + 3 credential/redaction
  integration tests).
- TypeScript typecheck: clean.
- Cross-project state guard: **passed** (`npm run test:state`; A→B, A→B→A, rapid
  switching, same-project newer refresh and late failure).
- Layout contract: **97/97 passed**.
- Rendered browser interaction check: **passed at 1920x1080, 1600x900,
  1366x768 and 1180x720** (scroll, focus, filter, report-notice and
  Results → Drawing Review → Results restore controls).
- Packaging guards: workspace paths (including the release cleanliness gate and
  modified/staged/untracked derivation), release publication, qualification
  channel, toolchain provenance and self-contained WebView2 packaging all passed.

The 6 skips are environmental/opt-in only (live provider tests that require
authorization, a symlink-privilege test, and fixture-absent offline tests).

### 1.0b WP7-R fresh-process suite containment (2026-10-31)

The workstation MSIX CPython 3.12.10 can terminate a long, accumulated
single-process pytest run with a native access violation (`0xc0000005` in
`python312.dll`) at more than one test site. Individual files, ordered blocks and
per-file fresh processes pass; the trigger is cumulative/order-dependent and its
root cause is not established. See `WP7R_RELEASE_BLOCKER_CLOSURE_RESULT.md`.

For bounded coverage, run every test file in a fresh process:

```powershell
cd bim_review_engine
python tools\run_suite_isolated.py --json ..\snapshots\wp7r\suite-isolated.json
```

This records the exit code and pytest counts per file and fails on any crash,
timeout or non-zero exit. **It is not a single-process full-suite pass** and does
not prove that a long-lived analysis process is free of the native crash. The
normal installed application spawns one bridge process per command, but one
`--offline-full-review` analysis job is one long-lived engine process, so the
risk is bounded by that job lifetime, not eliminated.

### 1.0c WP8 installed offline Full Review acceptance (2026-10-31)

`WP8_OFFLINE_FULL_REVIEW_RELEASE_ACCEPTANCE_RESULT.md` and `snapshots/wp8/`
record the installed qualification acceptance. The candidate was installed to a
disposable root and launched with isolated `BIM_APP_ROOT`,
`BIM_ENGINE_DATA_ROOT` and WebView2 user-data folder, no API key and no
`BIM_V2_DEV`.

- The 44-sheet native reference collection completed through the real
  Tauri/WebView2 UI: 44/44 pages, 2,983 native annotations, 13 equal comparisons,
  0 different, 1 deterministic inquiry, 4 OCR pages completed, 43 open
  conditional items, 0 provider requests.
- Image-only and mixed synthetic corpora completed with explicit
  "no comparable subject" limitations and 0 comparisons.
- A durable V2 stop was issued and resumed through the installed UI without
  duplicate comparisons or findings.
- A clean candidate built from commit `894e5a0` (`source_dirty=false`) was
  installed separately; its frozen engine reproduced 44/44 identities, 2,983
  annotations, 13 equal / 0 different comparisons, 1 finding and 43 open
  conditional items.
- Focused Python 88 passed / 22 skipped; broader V2/bridge/contract 81 passed;
  Rust 169 unit + 3 integration with 1 ignored; desktop contracts and packaging
  guards passed.
- **Not covered:** a UI Stop click during the short visual pass (durable stop was
  issued through the same engine control while the shell job was active), a
  single-process full Python suite, and an upgrade over the existing 0.8.3
  installation. The unresolved long-lived CPython access violation is unchanged.

### 1.0a Native/OCR integration correction (2026-10-28)

`tests/test_real_drawing_verkis_regression.py`, `tests/test_ocr_fusion.py` and
`tests/test_profiles.py` cover the OCR metadata/identity correction:

- a merged OCR row (`VERKFANG 17184`, `VERKFANG17184TEIKNING`) still anchors the
  Verkis project block and yields the attached project number;
- a rotated OCR read whose row direction is mirrored still finds the same
  project/discipline/title rows;
- an intact native project block is used instead of OCR duplicate rows, without
  concatenation;
- a truncated prefix/suffix of a complete title-block identifier is rejected as
  a fragment (same region or overlapping tile), while a complete different
  identifier remains an explicit conflict;
- an unspaced low-resolution title-block row selects the Verkis profile, but
  prose cannot.

The local real-world suite (outside Git) records the measured outcomes in
`NATIVE_OCR_INTEGRATION_CORRECTION_RESULT.md`: 116/116 historical identities,
3,269 annotations, 330 V2 + 4 V1 comparisons and 38 findings preserved; 17184
44/44 identities/title blocks; image-only ambiguity 3/5 -> 0/5; 0 admitted
comparisons on the OCR/mixed cases. The full Python suite is 2,466 passed,
18 skipped.

### 1.0b Element-bound dimension chain acceptance

`tests/test_tagged_dimension_chains.py` is the regression gate for the native
column cross-section family:

- a synthetic real PDF carries `S2`, a printed column note, a dashed
  footprint/leader, `750/500/750` chains, extension ticks and a printed
  `5000 mm` declaration; it is driven through the production extract → index →
  plan → execute → persist path;
- two sheets with the same explicit mark must produce exactly two unique
  subjects (S2 width and S2 depth) and no unrelated concrete-cover comparison,
  proving the subject allow-list on the `shared_element_mark` edge;
- a 500 vs 550 pair must be persisted as `comparable_different` (a possible
  difference), never as a defect;
- a missing `mm` declaration must quarantine the chain, and a bare tag with nearby
  numbers and no geometry must produce nothing;
- when the external SLN21 acceptance collection is present, the test also asserts
  the four authentic `S2 = 500 × 500 mm` occurrences on A41/A43/B41. The test is
  skipped when that collection is absent; it is not replaced by synthetic data
  for the real-source claim.

### 1.0c Spatial dimension engine acceptance

`tests/test_spatial_dimension_engine.py` is the regression gate for the
Shapely/GEOS association layer (`bim_engine/spatial_geometry.py`,
`tagged_dimensions.py` extractor v2.0.0):

- a non-symmetric printed chain (`400 / 500 / 600` horizontally,
  `300 / 500 / 700` vertically) binds the bounded `500 × 500` segment; the old
  symmetric-only pattern is generalized, not weakened;
- a solid footprint with a separate dashed leader binds; a footprint edge is
  never accepted as a leader;
- nested composite footprints (the real A41 `S3` case) are recorded
  `ambiguous_footprint` and produce no chain;
- a missing printed column note quarantines the chain while preserving it;
- zero-width `hair` strokes (text-bounding-box artifacts) can never form a
  footprint;
- the candidate audit is persisted in `dimension_candidates`, is page-scoped and
  is idempotent on re-index;
- when the external SLN21 collection is present, exactly the four authentic `S2`
  occurrences bind and the A41 `S3` nested footprint is refused.

`tools/benchmark_spatial_engine.py` measures raw `get_drawings()` vs
`get_cdrawings()`, the old O(n²) dashed-rectangle search vs the STRtree-indexed
search, chain detection, and peak memory on the dense real sheets. It is a
measurement tool; the full 116-PDF comparison run remains the acceptance proof.

### 1.0d General dimension-annotation acceptance

`tests/test_dimension_annotations.py` is the regression gate for the general
printed-dimension layer (`bim_engine/dimension_annotations.py`, extractor
v2.0.0; schema v13):

- a single supported line, a line broken around printed text, real extension
  lines and termination ticks, and a declared-scale agreement at 1:50;
- a rebar-spacing-looking value beside a line whose drawn span contradicts every
  declared scale remains `ambiguous` and is never promoted;
- a footprint edge is not used as the dimension line when a separate line is
  present; non-crossing extension lines that stop at the candidate are
  conservatively recorded `ambiguous` rather than guessed;
- a value with no plausible line is persisted as `observed` (stage A), not
  silently dropped;
- an embedded ratio such as `1:52 kN` is not a declared scale;
- S2 provenance linkage requires the chain value/unit to agree with the printed
  value and never emits a new comparison;
- a printed size note plus a matching footprint binds both local detail views at
  type level (`comparison_eligible = false`);
- title-block numerals are excluded, while a legitimate bottom-row detail is not
  hidden by the old blanket bottom-10% rule;
- `SpatialIndex.rectangle_at` requires four drawn sides, and
  `rectangles_with_axis_bounds` returns only closed rectangles sharing the known
  measured boundaries.

`tests/test_drawing_views.py` is the gate for v13 view-local scale authority:

- two views with different declarations use their own scales; a 1:50 plan value
  and a 1:10 detail value remain distinct;
- a nearer wrong-scale label does not win when the printed value and measured
  span agree only with another local declaration (scale agreement, not nearest);
- genuinely conflicting local declarations with no unique agreement refuse
  scale-dependent validation and preserve every alternative;
- a scale-bar legend and a title-block scale are not view declarations;
- a page-global scale is accepted only when all standalone declarations agree;
- explicit page-level unit declarations, inferred construction-millimetre
  convention and unresolved units are distinguished; a component note such as
  `Þvermál stangar í mm` is not a page declaration;
- notation categories describe form only and do not promote a structural
  property.

`tests/test_structural_notes.py` proves the structural cast-element note parser
(`structural_notes.py`) is separate from the common geometry layer and refuses
generic component sizes. `tests/test_planning_envelope_cache.py` proves the
bounded per-plan envelope projection does not change the planner fingerprint and
limits full-collection projections.

`tests/test_dimension_interpretation.py` proves the DeepSeek 1017
task builder is deterministic, offline, and cannot authorize a comparison or an
element-instance identity.

`tools/evaluate_dimension_annotations.py` recomputes the evidence on a real run
or reads persisted rows, reports aggregate counts and per-page timing, and can
render source-coordinate overlays for manual review. Overlay PNGs contain
drawing content and must stay outside Git.

**Engineering subject association (2026-10-29).**
`tests/test_engineering_subject_association.py` pins the corrected rules:

- a 0.283 pt production dimension chain survives extraction; a zero-width hair
  stroke still does not;
- a mark is associated only inside the same closed footprint; a mark near a long
  grid dimension is rejected;
- a view title requires a real element mark (`U1 SNIÐ`), not an ordinal
  (`1 SNIÐ`) or a profile size (`HEB260`);
- a callout mark (`U1` over `C50.141`) is not a plan element label;
- sibling plan parts that call out the same section/detail sheet are a bounded
  shared context; a different discipline is refused;
- an old `INDEX_RULE_VERSION` re-queues a previously indexed page;
- an existing run with older persisted geometry re-extracts it and rebuilds its
  index evidence on a normal processing pass (no new discovery), while a page
  with no persisted vector geometry is not re-extracted repeatedly.

The real 44-sheet 17184 run produces 9 equal type-level comparisons across
`C50.131`/`C50.132`/`C50.133`/`C50.134` (U1 2000 mm, U2 1500 mm), both-sided
native evidence and 0 findings. The plan-to-section U1/U2 comparison is refused
because the C50.141 overall span is 2.01% off its declared 1:20 scale; this is a
source limitation, not a test failure. `ENGINEERING_SUBJECT_ASSOCIATION_FINAL_RESULT.md`
is the full record. The actual Tauri/WebView2 source workflow (project creation,
Full Review, Results, both evidence panes, review decision, restart persistence,
automatic re-index, repeated Full Review and both PDFs) is recorded in
`ENGINEERING_FINAL_FUNCTIONAL_ACCEPTANCE.md`; its remaining limitations are
listed there.

### 1.0e Printed view-to-view reference acceptance (Phase 20)

`tests/test_view_references.py` is the regression gate for
`bim_engine/view_references.py` and the view-level relationship extension:

- a callout resolves only when its printed label equals the complete target view
  heading label; hyphenated (`S1-2`), dotted (`1.2`) and multi-token (`S1 2`)
  headings are not split, generic words (`ELEVATION`, `SNIÐ`) are not identities,
  and a cross-reference-list mention does not admit a view;
- duplicate headings are ambiguous; a page with one unlabelled view is not a
  fallback; an ambiguous source anchor is refused rather than guessed;
- a target type-level note does not create a property comparison;
- the comparison gate examines only the matched subject pair, requires an
  independently supported source property, explicit equal revisions and
  explicit identical units, and writes no comparison record;
- `drawing_view` nodes/edges are idempotent, atomic, and the edge type is outside
  `RELATIONSHIP_EDGE_TYPES`, so the page-level comparison graph is unchanged;
- structural size notes are bound to the view heading itself or the uniquely
  nearest same-band heading, never to a neighbouring view.

`bim_layout`/TypeScript contracts also assert that the DEV inspector reuses the
source/target PDF panes, exposes `comparison_record_written`, and is refused by
the installed production shell. The Phase 20 real-corpus evidence pack and the
offline DeepSeek 1017 task fixture live outside Git under
`C:\Users\goe\TeikningayfirferdAcceptance\phase20-view-references-20261018\`.

**Phase 21 additions.** `test_drawing_views.py` now covers:

- a nearby dimension value (`550`) is not joined into a view heading;
- competing page declarations are preserved but not substituted;
- two identical parallel dimension lines are resolved only by a clear
  printed-text placement margin, never by a new scale rule.

`test_view_references.py` now covers the exact source marker bbox,
marker method/confidence, target heading kind and target heading marker bbox in
the link and its serialized evidence. The DEV inspector contract also asserts
the bounded ambiguous/refused lists and the marker/note highlighting unions.
The Phase 21 stratified review pack is generated outside Git by
`C:\Users\goe\AppData\Local\Temp\kilo\phase21\audit.py`; it is evidence, not a
pytest fixture, and contains drawing crops that must not enter Git.

**Phase 22 additions.** `test_drawing_set_review.py` covers the read-time package
review:

- absent targets are grouped once per target, with distinct source-drawing and
  referring-location counts, and are never worded as a design error or required
  deliverable;
- exact-absent, one-segment variant, outside-project variant, incomplete and
  ambiguous identifiers are distinct; `insufficient`/`pending`/unknown target
  states become `target_resolution_incomplete`, never present/absent;
- duplicate supplied identifiers are ambiguous, not exact; a generic callout
  label is ambiguous, not a missing view; a revision conflict is unresolved;
- source groups spanning several target drawings keep every target and a null
  singular target;
- category-specific why text, dynamic supplied-count limitations and
  run-scoped/versioned issue keys are asserted;
- cross-process `PYTHONHASHSEED` replay produces the same category for a
  segment-count tie;
- negative controls prove ordinary dimensions, scale legends, sheet numbers and
  reinforcement notation are not reference identifiers, and title-block /
  self references are excluded from package issues.

`test_phase22_bridge.py` proves the DEV bridge returns the review read-only
(SQLite SHA-256 unchanged), refuses stale evidence with
`drawing_set_review: null`, and still requires `--dev-inspection`.
`test_phase22_evidence_tool.py` proves the reviewed/held-out subsets are
deterministic and disjoint and that the direct-identifier scan fails closed when
PDFs are missing or their SHA-256/size does not match persisted evidence.
`tools/phase22_reference_evidence.py` produces the real evidence pack outside
Git; it refuses output inside the repository/source tree and aborts on stale
evidence. It verifies source text/bboxes, exact target availability and PDF
hashes with PyMuPDF directly; it does not use qualified-engineer labels.

`tools/build_annotation_reference_set.py` writes a deterministic, stratified
reviewer reference set (annotation crops + view-declaration context + a standalone
`review.html`). `tools/score_annotation_reference_set.py` scores decisive
developer/software-reviewer labels and labels every metric as **provisional**.
Neither tool claims qualified-engineer approval. The real-source evaluation is a
developer-reviewed provisional sample, not an engineer-labelled accuracy set.

### 1.0f MAIN report and production reference-review integration (Phase 23)

`tests/test_phase23_release_integration.py` guards the release integration:

- **Both report kinds** are generated from one persisted run: the management
  overview is concise and grouped, the detailed report keeps the full appendix.
  Both include the Phase 22 drawing-set review, the AI/provenance statement and
  `Bls. X af Y` on every page (asserted per page, not over a joined string).
- **Production read-only review**: `view-references` is available without the
  historical DEV gate, returns the same deterministic review, and leaves the
  SQLite file (and all comparisons/findings) byte-for-byte unchanged.
- **Live output budgeting**: the live V2 session no longer passes a fixed 4096
  output-token cap; real task-specific budgets apply (`page_overview`,
  `region_discovery` and `tile` ≥ 8192). Truncation is still surfaced as an
  incomplete response, never accepted as complete.
- **Scope reconciliation**: the management narrative counts exactly the findings
  selected into the report (`scope`/include toggles), not every stored group.

Acceptance on the real 116-PDF collection:

- Fresh run `run-20261019-095222-4aa71031` in project
  `prj-d69dfa2c00464a72`: **330** closed comparisons, exactly matching the
  accepted 324 native + 6 S2 baseline; 38 inquiry findings; V2 coverage
  **partial** (151 open questions) and therefore not reported as complete.
- Drawing-set review: **79** groups, **354** occurrences, **14** target
  identifiers absent from the package, **69** referring locations in **31**
  source drawings; reconciles to **970** evaluated records.
- Management PDF: **6 pages**, 4 source crops, all page numbers correct.
- Detailed PDF: **260 pages**, 160 source crops, all page numbers correct.
- Both PDFs are opened with PyMuPDF; no blank/corrupt pages, no missing page
  numbers, no mojibake, and no text outside the page box. See the Phase 23
  handover for SHA-256 values.

### 1.0g CORE 3A same-sheet cross-view comparison (2026-10-26)

`tests/test_core3a_cross_view.py` (9 tests) is the regression gate for
`bim_engine/cross_view_comparison.py` and the bounded comparator extension:

- the ordinary comparator still refuses a same-page pair; only an exact
  `(page_uid, view_key)` pair explicitly admitted by the cross-view pass may be
  compared;
- an OCR-corroborated cross-view claim keeps `pipeline=v1_ocr_assisted` and
  producer `v1_ocr_assisted`; a native cross-view claim remains `v1_cross_view`
  with producer `v1_native`;
- two closed-frame views on one sheet with the same explicit S2 mark and equal
  500 mm width/depth produce two performed equal comparisons and **no** finding;
- the same pair at 500 vs 550 produces exactly two advisory findings (width and
  depth), each with the same-drawing/different-view wording, both view headings,
  exact PDF coordinates, chain keys, tag/footprint boxes and view regions;
- an unclosed or missing second-view frame, a missing column-class note, a
  missing printed-mm declaration, a different mark (S2 vs S3) or a non-column
  subject produces no cross-view finding;
- a repeated identical chain in one view is one reading (still two findings, not
  four); a repeated chain with a different value is a `same_view_disagreement`
  refusal, not a fabricated discrepancy;
- a second detection pass changes no finding fingerprint, inserts no duplicate
  and refreshes the two existing claims;
- a changed source PDF makes the previous finding `machine_stale`, sets
  `confirmed_current=0`, and preserves the accepted human review;
- the contract exposes `cross_view_*` counts and sets
  `native_dimension_comparison.engineering_complete` false on a refusal.

`tests/_core3a_cross_view_fixture.py` builds the isolated synthetic sheet (two
closed frames, two scale declarations, two S-mark chains, optional duplicate
chain). It contains no client drawing content.

`tests/test_core3a_v1_v2_materialization.py` (1 test) resolves the accepted Core
2R-F V1/V2 ambiguity from persisted records: V2 executes `dimension_consistency`
(2 contradictions), writes 2 `v2_dimension_consistency` comparison rows, then
`evidence_finding_validation` classifies both as `unsupported_claim`
(`materialize=false`, `independent_native_corroboration=false`) and opens 2
`additional_evidence_required` questions. It does not create a duplicate
finding; the two operator-facing rows remain V1 native with a V2 provenance
variant.

Run:

```powershell
cd bim_review_engine
python -m pytest tests/test_core3a_cross_view.py tests/test_core3a_v1_v2_materialization.py -q
python -m pytest tests -q
```

The final full offline suite was **2324 passed, 14 skipped**. The actual Tauri
WebView2 GUI was launched against an isolated `BIM_APP_ROOT`/
`BIM_ENGINE_DATA_ROOT` with a synthetic run; the project page reported the
same-sheet comparison and the Results table displayed both findings with exact
coordinates. See `CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md`.

### 1.0h CORE 3A-R cross-view correctness, coverage and reporting (2026-10-26)

`bim_review_engine/tests/test_core3ar_correction.py` (15 tests) is the regression
gate for the three confirmed Core 3A defects:

- **F1 orientation.** View A/B at 500/550 and 550/500, plus reversed draw
  enumeration, assert for every finding that the persisted comparison
  `source`/`target` value, `view_key`, `evidence_geometry.chain_key`, PDF
  coordinates and view heading are bound to the same reading; the persisted
  `cross_view.source_chain_key` equals the comparison source chain and the
  contract `cross_view` projection reports `attribution_consistent=true`. Equal
  values produce two equal comparisons and no finding. A repeated pass keeps the
  same fingerprints and orientation. A changed source preserves the accepted
  review while marking the finding stale and leaving historical orientation
  untouched. A unit test forces a reverse-oriented stored pair and asserts the
  swap is whole (view, chain, applied scale) and that a chain-key mismatch yields
  no evidence.
- **F2 coverage.** A missing printed class note and a missing explicit
  millimetre declaration each produce exactly two
  `quarantined_cross_view_candidate` limitations (width/depth), zero findings,
  `engineering_complete=false`, `cross_view_limited=true`, partial
  `analysis_coverage`, and explicit quarantine text in both contract notes and
  coverage limitations. Duplicate quarantined chains do not multiply the
  limitation. An unrelated quarantined S99 annotation present in only one view
  leaves the valid two-comparison result complete. A project with one valid and
  one invalid sheet preserves the valid findings while coverage is partial. A
  blanked element mark produces no invented same-mark comparison.
- **F3 reporting.** Long view headings, multiple findings and both value
  orientations are rendered through the production report builder; the test
  asserts both full heading/value pairs, element, drawing, page, advisory text,
  and that every extracted text line lies inside the page box. The management
  report contains the dedicated cross-view section; the detailed report contains
  the same evidence block.
- **Counting units.** `desktop/scripts/layout_contract_test.mjs` asserts that the
  UI reads `cross_view_distinct_views`, `cross_view_view_pairs_admitted` and
  `cross_view_property_comparisons_admitted` and never renders a comparison count
  as a view count, and that the cross-view copy is also used for mixed completed
  runs.

Run:

```powershell
cd bim_review_engine
python -m pytest tests/test_core3ar_correction.py -q
python -m pytest tests -q
cd ..\desktop
npm run typecheck; npm run test:layout
```

The final full offline suite was **2339 passed, 14 skipped**; the layout
contract was **107/107**. The actual Tauri/WebView2 development app was launched
from isolated app/engine/WebView2 roots and performed a normal offline full
review. It displayed the corrected view/view-pair/property-comparison units, the
source values under the correct headings and coordinates, created no finding for
equal values, reported partial coverage for quarantined evidence, persisted a
human review, invalidated a finding after a source change while preserving the
review, and recorded zero provider responses/usage. The native GUI save dialog for
PDF generation was **not automated**; the PDFs were rendered by the production
report builder from the GUI-persisted run and inspected as rendered images. See
`CORE3AR_CORRECTION_AND_VALIDATION.md`.

### 1.0i CORE 3A-F cross-view failure propagation (2026-10-26)

`bim_review_engine/tests/test_core3af_failure_propagation.py` (10 tests) is the
focused gate for the confirmed Core 3A-R blocker B-1. Each scenario reconciles
the persisted native report, the contract projection, detection completeness,
top-level `analysis_coverage`, and both rendered PDFs:

- completed equal values (no findings, full coverage);
- a completed supported discrepancy (two advisory findings, full coverage);
- a completed pass with quarantined evidence (partial, not failed);
- a failed pass with no findings (partial coverage, explicit failure text, no
  fabricated finding);
- a failed pass after findings were persisted (rows and contract findings remain,
  coverage partial, execution status still completed);
- stopped and interrupted lifecycle values (preserved verbatim, partial
  coverage);
- an inapplicable pass (neutral, full coverage, not a failed review);
- a legacy completed report with all `cross_view_*` keys removed (neutral, not
  stale, no failure claim);
- a failed cross-view pass alongside completed V1 page-level findings, and then
  a successfully completed V2 pass (the V2 completion does not repair the gap).

The test injects the failure through the production
`build_cross_view_inputs` boundary and asserts the original independent
reproducer now reports `cross_view_status=failed`, `engineering_complete=false`,
`overall_status=partially_analyzed` and `engineering_rules=partial`, with the
failure in coverage limitations and contract notes.
`desktop/scripts/layout_contract_test.mjs` also asserts the failed/stopped/
interrupted stage stays visible, the done stage is not softened, and the
Icelandic failure copy exists.

Run:

```powershell
cd bim_review_engine
python -m pytest tests/test_core3af_failure_propagation.py -q
python -m pytest tests -q
cd ..\desktop
npm run typecheck; npm run test:layout
```

The full offline suite was **2349 passed, 14 skipped** after the version
assertion update (the first run had one expected `CONTRACT_VERSION` mismatch,
now fixed); desktop contracts were **109/109**; Rust was **165 passed, 1
ignored** (162 library tests plus 3 credential tests). The actual
Tauri/WebView2 development app was launched against
isolated synthetic roots containing a failed cross-view run. It showed the
comparison stage as `Mistókst` with the failure reason, the overall done stage as
`Að hluta`, the Results coverage card as `Hlutaþekja — verkfræðilegri yfirferð er
ekki lokið` with the failure limitation, and both persisted findings. The
production report builder rendered the management and detailed PDFs from the
same persisted run; both contain the failure label and neither claims full
coverage. The native GUI save dialog was **not automated**. Evidence:
`snapshots/core3af/`. See `CORE3AF_FAILURE_PROPAGATION_CORRECTION.md`.

### 1.0j CORE 3B cross-revision engineering comparison (2026-10-27)

`bim_review_engine/tests/test_core3b_cross_revision.py` (21 tests) is the
focused gate for `drawing_revision_of` admission and revision-change
classification. It uses real synthetic PDFs through the production
extract → index → reconciliation → detection path:

- the same complete drawing number with explicit revisions A/B and 500/500
  produces two completed equal comparisons and **no** finding;
- 500/550 produces two `revision_dimension_change` findings, severity `inquiry`,
  confidence `revision_change`, and no `conflicting_dimension`/design-error
  wording; both revision identities, readings, page ids and exact chain keys are
  attributed to the correct comparator side;
- reversed file order and reversed value orientation (A=550, B=500) keep that
  attribution and never assume A is newer;
- context mismatch, ambiguous revision evidence, missing/placeholder revisions
  and similar-looking but unproven identifiers are refused with no finding and
  partial engineering coverage;
- different marks or incompatible width/depth subjects produce no shared subject;
  duplicate footprint chains still produce two findings, not four;
- supported `0.5 m → 500 mm` normalisation and non-length incompatibility are
  checked against the existing quantity/comparator contract;
- the historical same-revision number pattern (`…-A41`/`…-A42` with equal issue)
  remains an ordinary `conflicting_dimension`, not a revision change;
- three explicit revisions A/B/C produce four current revision changes with two
  redundant pairs suppressed by the existing subject anchor, and every finding
  says `revision_order_known=false`;
- a source-mutated run withholds `confirmed_current`, marks findings stale and
  preserves an accepted review; repeat detection inserts no duplicate;
  quarantine on one revision is a coverage limitation, not a finding;
- a monkeypatched proof failure yields `cross_revision_status=failed`, partial
  coverage and no fabricated finding;
- the contract projection and both rendered PDFs carry the revision block,
  readings, order uncertainty and the V2 duplicate-provenance note.

`tests/_core3b_revision_fixture.py` builds the isolated synthetic sheets. It
contains no client drawing content.

Run:

```powershell
cd bim_review_engine
python -m pytest tests/test_core3b_cross_revision.py -q
python -m pytest tests -q
cd ..\desktop
npm run typecheck; npm run test:layout; npm run test:localization
```

The final full offline suite was **2370 passed, 14 skipped**; desktop
typecheck/layout/localization/analysis contracts passed; Rust **165 passed, 1
ignored**; all four packaging PowerShell guards passed.

The actual Tauri/WebView2 development app was launched against isolated
`BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER` roots with
four synthetic projects (changed, equal, three revisions, unproven base). Through
the normal offline Full Review action it showed 2/2 current revision changes
(changed), 0 findings for equal values, 4 current revision changes with 2
suppressed pairs (three revisions), and 0 revision changes with explicit
refusals (unproven base). Results showed the `Breytingar milli útgáfa` card, the
row badges `Útgáfa A · … → Útgáfa B · …`, the detail `Útgáfa C → A` and `Röð
útgáfa: Ekki staðfest af heimildum`, and a separate history count after a skill
version change. An accepted human review survived a repeat Full Review without
duplicating the finding. Changing `rev-b.pdf` on disk produced the Icelandic
"Upprunateikningar hafa breyst" currentness warning; restoring the exact bytes
removed it. The production report builder rendered management and detailed PDFs
from the same persisted runs; both preserve the revision-change classification,
and the detailed PDF carries both revisions, values, exact locations, chain keys
and the order limitation. The native GUI Save As dialog was **not automated**.
No remote provider was used (`provider_live=false`, `live_requests=0`,
`external_requests=0`). Evidence: `snapshots/core3b/`. See
`CORE3B_CROSS_REVISION_IMPLEMENTATION.md`.

### 1.0k CORE 3B-R cross-revision identity correction (2026-10-27)

`bim_review_engine/tests/test_core3b_cross_revision.py` (31 tests) adds the
focused gate for printed-titleblock identity authority. It uses real synthetic
PDFs through the production extract → index → reconciliation → detection path:

- same filename in different folders with no printed number → refused with
  `revision_pair_printed_identity_missing`, no finding, coverage partial;
- competing printed title-block numbers persisted as `ambiguity` → refused with
  `revision_pair_printed_identity_ambiguous`, no finding, coverage partial;
- one printed number plus one filename-only number → refused;
- a complete unambiguous printed base with distinct revisions → admitted, with
  `identity_evidence` recording both printed/normalized identifiers;
- equal values → `comparable_equal`, no finding;
- changed values → `revision_dimension_change`, inquiry/`revision_change`;
- different printed bases → refused; matching printed bases with different
  filenames → admitted; placeholder printed number → refused at identity
  admission; same revision → no revision-change finding; conflicting context →
  refused; unavailable source bytes → no current claim; three revisions →
  bounded pairs; reversed comparator orientation → identity provenance swaps
  with the sides; repeat/resume → no duplicate finding or refusal; valid pair
  plus unrelated invalid identity → valid pair remains supported; human review
  and historical findings remain preserved.
- Contract/PDF assertions cover the persisted refusal reason, exact page pair,
  printed identifiers, agreement, ambiguity evaluation, admission reason, no
  base fabricated from a filename, and both PDFs.

Run:

```powershell
cd bim_review_engine
python -m pytest tests/test_core3b_cross_revision.py -q
python -m pytest tests -q
cd ..\desktop
npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy
```

The actual Tauri/WebView2 source app was exercised through the normal offline
Full Review action against isolated synthetic roots. Filename-only and competing
printed identities were refused; the valid printed pair produced two advisory
revision changes; equal values produced none; Results and both PDFs reported the
same persisted evidence. The native GUI Save As dialog was **not automated**.
No remote provider was used. Evidence: `snapshots/core3br/`. See
`CORE3BR_IDENTITY_CORRECTION.md`.

### 1.0l CORE 3B-F identity evidence authority and visual resume (2026-10-27)

`bim_review_engine/tests/test_core3b_cross_revision.py` (39 tests) adds the
evidence-authority gate over real synthetic PDFs and the production
extract → index → reconciliation → detection path:

- both sides native, same printed base and distinct revisions → admitted;
- both sides OCR-only with the same apparent base → refused with
  `revision_pair_printed_identity_ocr_supported`, no finding, coverage partial;
- one native plus one OCR-only → refused; the native side never lends authority;
- two OCR-only readings that falsely match despite genuinely different source
  numbers → refused, no revision finding;
- native/fused printed identity with native revision/project fields → admitted;
- native base with an OCR-read revision field → refused with
  `revision_pair_evidence_authority_unproven`;
- missing/unverified identity origin (legacy) → refused with
  `revision_pair_printed_identity_authority_unproven`;
- filename-only, competing printed identifiers and missing/placeholder values
  keep their existing refusals;
- equal/changed pairs, reversed orientation, repeat/resume idempotence, valid
  pair alongside an OCR-only pair, source freshness and both PDFs.

`bim_review_engine/tests/test_core3bf_resume_phase.py` (2 tests) proves the
engine-side authority the shell now consults: a
`v1_native_dimension_comparison` visual run is not a `phase=full` checkpoint, and
a resume with no full run still raises `VisualRunNotFoundError` (the correction
is the job step's decision, not a weakened engine boundary).

Run:

```powershell
cd bim_review_engine
python -m pytest tests/test_core3b_cross_revision.py tests/test_core3bf_resume_phase.py -q
python -m pytest tests -q
cd ..\desktop
npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy
cd ..\desktop\src-tauri
$env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test
```

The actual Tauri/WebView2 source app was exercised through the normal offline
Full Review action against isolated synthetic roots. A V2 fresh full review
produced two V1 revision findings and an honest V2 partial result with zero
external requests. A visible-UI V1 resume whose project had only a
`v1_native_dimension_comparison` checkpoint created a real `phase=full` visual
pass (3/3 tasks, DEV `scripted_fixture`, `is_live=0`) and preserved both
findings. OCR-only and mixed-origin projects refused with partial coverage and
the correct persisted reasons; Results and both PDFs agreed. A null-provider
visual attempt failed honestly in the UI (local no-key refusal, no HTTP) rather
than as a missing-run error. The native Save As dialog was **not automated**.
**Disclosed limitation:** the first V1 GUI run used the configured DeepSeek
provider with synthetic PDFs only (8 HTTP 200 responses); it is excluded from the
no-network claim. Evidence: `snapshots/core3bf/`. See
`CORE3BF_IDENTITY_AND_RESUME_CORRECTION.md`.

#### Core 3B-P PDF execution/provider truth

`bim_review_engine/tests/test_core3bp_pdf_truth.py` (17 tests) uses disposable
synthetic cross-revision runs with injected persisted visual evidence and
asserts both production PDF kinds against the contract. It covers: eight
confirmed external responses; configured provider with zero requests; a live
attempt refused locally; null and scripted local providers; successful visual
completion; `completed_with_failures` with three failed tasks; a visual pass that
failed before any success; detection success followed by visual failure with
finding-id preservation; V2 offline, V2 partial (unavailable local OCR) and V2
failed with earlier findings; absent accounting reported as unknown; a historical
run without visual metadata; a stale historical run; and repeated generation
stability. Each case asserts positive and negative statements (for example, a
confirmed external run must not contain "all analysis local" or "configured but
unused").

`desktop/scripts/review_status_test.mjs` adds five V1 scenarios so the Results
status helper cannot report `completed` when the persisted full visual pass
failed or is incomplete.

Run:

```powershell
cd bim_review_engine
python -m pytest tests/test_core3bp_pdf_truth.py -q
python -m pytest tests -q
cd ..\desktop
npm run typecheck; node scripts/review_status_test.mjs
```

The verification PDFs were generated by the production builder from **copied**
isolated Core 3BF evidence databases (the live 8-response run, the null-provider
3-failure run, the scripted fixture and the V2 offline run) and rendered; the
reports were inspected for false completion/coverage/provider statements and text
overflow. No provider request was made. See
`CORE3BP_PDF_TRUTH_CORRECTION.md`.

### 1.0a Results scroll/focus and native-level regression coverage

- `desktop/scripts/layout_browser_check.mjs` (run after `npm run build`) drives
  the real rendered DOM at 1920x1080, 1600x900, 1366x768 and 1180x720 and
  asserts: toggling a report option leaves `.content.scrollTop` unchanged, keeps
  the checkbox focused and connected, and updates the unreviewed-exclusion
  notice; changing the report scope checks the preset's four boxes without
  rebuilding the page; typing in the Results search keeps focus in the same
  input; selecting an analysis level on the project page preserves `.content`
  scroll and the chosen radio; choosing a review status preserves `.details-scroll`
  and returns focus to the status control; switching findings opens the new one
  at the top; typing an explanation leaves the textarea focused. The script
  prints SKIP (exit 0) when Playwright/Chromium is unavailable; run it with
  `--require` to make absence a failure. The Phase 24 release gate used
  `node scripts/layout_browser_check.mjs --require`.
- The same rendered check now runs `NAVIGATION_RESTORE_CHECK` on a fresh page
  before any other audit navigation. It asserts, at every viewport size:
  a direct Drawing Review entry returns Results at the top; three repeated
  deep-scroll → finding → Drawing Review → back cycles (three distinct offsets
  over a 32-row `?longdemo=1` fixture) restore the exact `.content.scrollTop`,
  keep the selected row visible and highlighted; a same-project contract refresh
  retains the visible position; an active search reduces the list (1/32) and
  survives the round trip; a selected row that was already scrolled out of view
  is not pulled back; a Direct Review entry after an earlier Results visit opens
  at the top; and switching project while in Drawing Review cannot restore
  a saved Results position for the new project. The check reads the rendered DOM,
  not an internal variable.
- `desktop/scripts/layout_contract_test.mjs` additionally pins comparison
  filter isolation (reset only on a `selectedProjectId` change) and the
  separation of textual authority (`Native texti` / `AI-studningur`) from
  coordinate precision (`Áætluð staðsetning` / `Punktstaðsetning`); the AI
  warning is asserted to be gated on model authority, not on coordinate
  precision.
- `bim_review_engine/tests/test_v2_native_level_comparison.py` (15 tests) proves
  the native tagged-level rule offline: `+59.75_TS50` is bound to `TS50` on
  `project:21031` and compares equal across related sheets; an untagged level
  (`+40.610`) is preserved as an incomparable level even when real in-drawing
  axes bracket it; section-marker glyphs, frame ticks, unrelated sheets and
  mismatched project datums are refused; a level in the title block is not read;
  a missing project number leaves the level incomparable; a level conflict is a
  native-corroborated elevation comparison that materialises through the V2
  evidence policy; and `refused_unrelated`/`unpaired`/`incompatible_pairs`
  coverage is disjoint and honest.
- `bim_review_engine/tests/test_v2_native_specification_comparison.py` (21 tests)
  proves the native concrete-cover family offline: declarations are admitted
  only inside the native `Steypuhulur:` note block, from its left edge across
  its value width, are bound to an element class with explicit mm and
  `not_applicable` direction, and the block may use the colon form or the real
  colon-less `Berandi plötur inni 30 mm` form. A whitelisted label without the
  heading, a declaration in the far-right metadata column, a left-hand
  measurement or untagged level outside the note column, rebar designations,
  section/detail numbers, frame ticks, arbitrary
  numbers, prose notes, the non-cover `Slitplata`/`Ásteypulag` layer-thickness
  labels, title-block text, a missing unit, out-of-range values and contradictory
  same-page declarations never become comparable cover evidence (the last three
  are preserved as quarantined with their real reason). A split label/value line
  is consumed and never re-read as a measurement or fabricated grid span. Equal
  values persist as completed comparisons, a genuine difference is a supported
  candidate, unrelated pairs are refused and one-sided readings are unpaired;
  the canonical projection preserves the located scalar provenance (never
  "between axes"); and unclassified section-marker numerals (leader dash or
  adjacent drawing reference) are never treated as grid axes, while a genuine
  collinear axis pair still binds.

### 1.1 Build-workspace guards (offline)

`desktop/packaging/workspace_paths.tests.ps1` exercises the release build's
source-root and artifact-path guards without building:

- the canonical repository leaf is pinned by Unicode code point (plain `i`), and
  each stale accented sibling (`…sníða`, `…sína`, `…síða`) is refused — checked
  both synthetically and against the sibling folders that actually sit beside
  the repository;
- a directory that is not a git repository, and a tree whose git toplevel
  differs from the build root, are refused;
- a *legitimate but non-authoritative* git repository (including a clone that
  reuses the canonical leaf at another path) is refused, not warned about; the
  guard's `-AllowNonCanonical` override (the build script's
  `-AllowNonCanonicalSource`) accepts it but reports `IsCanonical=false` and
  emits a warning, and it can **not** bypass the stale-sibling or
  non-repository refusals;
- the authoritative root resolves without a hard-coded workstation path (the
  default lives beneath the current `USERPROFILE`; `BIM_AUTHORITATIVE_SOURCE`
  declares another and is itself reported and recorded as `source_override`), a
  junction to the authoritative tree resolves to it by real on-disk path, a
  case-only distinct directory (on a per-directory case-sensitive folder) is not
  conflated with the authoritative root, and an over-long (>512-char) path
  resolves rather than being misread as a refusal;
- `Resolve-BuildWorkspace` refuses an empty, relative or filesystem-root
  `USERPROFILE`, and every derived build path is asserted ASCII-only;
- `Assert-PathUnderRoot` refuses the root itself, a sibling prefix and a `..`
  escape; and
- a refusal leaves the inspected tree unchanged (no destructive cleanup on
  failure).

`desktop/packaging/release_publish.tests.ps1` covers crash-recoverable
publication and treats the on-disk journal as untrusted. An artifact/manifest/
staged-manifest path that escapes the permitted roots (lexically or through a
junction placed inside a root), a journal that is not JSON, a record missing a
required field (including a content hash), a recorded version that disagrees with
the journal's own name, an artifact and manifest named identically, a journal
that names a *different* real release than the identity's expected artifact/
manifest, and an orphan whose content does not match the recorded hash are all
refused (fail closed), and no file outside the permitted roots is ever moved or
deleted. All of these are offline and write only to throwaway temp directories
(the junction scenario is skipped honestly where junction creation is not
permitted).

### 1.2 Qualification build channel (offline)

`desktop/packaging/qualification.tests.ps1` proves the development qualification
channel without building or installing:

- qualification ids accept only a safe single path component (`1..64`
  letters/digits/`.`/`-`/`_`, starting and ending alphanumeric) and refuse
  empties, whitespace, `..`, path separators, absolute paths, leading/trailing
  dots or spaces, reserved Windows device names and non-ASCII — before any write;
- the layout resolver puts release output in `dist\phase6c\release` and
  qualification output in `dist\qualification\<id>`, and a qualification
  installer/manifest/checksum is visibly identified and never resolves inside the
  release namespace;
- a used qualification id fails closed and leaves the existing artifact
  untouched;
- the manifest distinguishes `application_version` from `build_id`/
  `qualification_id`, records the channel, source provenance, build configuration
  and toolchain, and keeps the previous release fields;
- end-to-end, the **real** `build_release.ps1 -ValidateOnly` succeeds for both
  channels, creates no output, refuses a duplicate qualification id, refuses
  `-Version` with the qualification channel (and `-QualificationId` with the
  release channel), refuses a non-authoritative source root for both channels,
  records `source_override` for the deliberate override, and leaves a historical
  release artifact's hash unchanged. (The duplicate scenario creates one
  throwaway directory under the git-ignored `dist\qualification` and removes it.)

`desktop/packaging/toolchain.tests.ps1` checks that toolchain provenance is
captured best-effort (a missing tool is `null`, never a failure) with the
expected fields.

**Not exercised here:** the actual freeze/Tauri/NSIS build, the artifact-naming
and publication/checksum write, and the `-Mode portable` build path — those run
only in a real build. The suites exercise the real `build_release.ps1` up to the
`-ValidateOnly` return (guard, toolchain, identity/duplicate checks, plan and
manifest construction) and the publication/recovery helpers directly. No
installer may be built as part of these tests.

### 1.3 Installation and data-root isolation (offline)

The same suite (`qualification.tests.ps1`, scenarios G, H, I, J and K) proves the
side-by-side DEV installation identity is genuinely separate, from the **real**
packaging configuration and with synthetic negative controls:

- `Assert-InstallationIsolation` passes for the real repository: the DEV product
  name, application identifier, **executable/process identity** (`mainBinaryName`)
  and start-menu folder all differ from the release identity; the qualification
  config enables `installed` + `dev-qualification`, targets NSIS, installs
  `currentUser`, and sets `allowDowngrades = false`;
- the `paths.rs` release/DEV identifier constants and the DEV data-root folder
  are cross-checked against the configs, so the runtime fail-closed guard and the
  packaged identity cannot drift;
- the channel plan selects the release installer config for release and the DEV
  installer config for qualification;
- **executable/process identity** (scenario I): the release and DEV executable
  names are derived from the real configs and differ case-insensitively, so the
  NSIS running-process check (which matches by executable name
  `${MAINBINARYNAME}.exe`, confirmed from the actual generated NSIS files in
  scenario K) cannot confuse the two — a running release process is not matched
  by the DEV key and vice versa, while each still matches its own. Name matching
  is modelled by name equality; **no process is launched or terminated**;
- **guard order** (scenario J, static source check): the distribution/identifier
  guard runs at the very start of `run()` in `lib.rs`, before the Tauri builder
  and the WebView2 presence check (and thus before any WebView2/WebView or
  filesystem initialization);
- negative controls fail closed — a qualification identifier equal to the release
  identifier, a colliding product name, a missing `dev-qualification` feature,
  `allowDowngrades = true`, a colliding start-menu folder, and a missing,
  colliding, case-colliding or path-bearing DEV `mainBinaryName` are each refused;
- `-ValidateOnly` end-to-end records the DEV identity in the plan and manifest
  (`installation.product_name`, `installation.application_identifier`,
  `installation.main_binary_name`, `installation.isolated = true`) for
  qualification, and the release identity (and unchanged `Teikningayfirferd.exe`)
  for release.

The Rust suites (`cargo test`) cover the runtime half directly: the DEV data root
is distinct from every other root, a `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`
override into a protected root is refused, a legacy directory inside a protected
root is never imported, a distribution/identifier mismatch fails closed, and a
future/unsupported schema version in `projects.json`, `settings.json`,
`folder_authorizations.json` or `pending-deletions.json` is refused and left
byte-for-byte unchanged. The guard's position before the Tauri builder and the
WebView2 check (and thus before any WebView2/WebView or filesystem
initialization) is asserted statically in `qualification.tests.ps1` scenario J.

**Not exercised here:** an actual installation of the DEV variant. It requires a
real installer build and an isolated install, which are separate, explicitly
authorized steps.

### 1.4 Self-contained offline WebView2 packaging (offline)

`offline_installer.tests.ps1` validates the Phase 29 offline route without
building or installing anything:

- the committed overlay is exactly a `bundle.windows.webviewInstallMode`
  override with `type = "offlineInstaller"` and `silent = true`;
- negative controls refuse `skip`, `downloadBootstrapper`, `embedBootstrapper`,
  non-silent installs, any identity override and any other bundle setting;
- `build_release.ps1 -ValidateOnly -OfflineWebView2` records the primary
  installer config, exactly one overlay, `webview2.mode = offlineInstaller` in
  the plan and manifest, and keeps the release/DEV identity unchanged;
- a normal build remains free of offline fields, a portable + offline request is
  refused, and the accepted 0.7.6 installer hash is unchanged.

The **payload itself** is a build-time proof, not a unit test: after a real
`-OfflineWebView2` build, `build_release.ps1` calls
`Get-WebView2NsisEvidence`, which requires
`INSTALLWEBVIEW2MODE "offlineInstaller"`, an existing `WEBVIEW2INSTALLERPATH`,
the `File "/oname=...MicrosoftEdgeWebView2RuntimeInstaller...exe"` directive and
a silent `ExecWait`. The manifest records the **source installer's**
name/version/bytes/SHA-256 and Authenticode status/signer, plus the embedded
oname. The `1.3.x` source version is the Edge Update wrapper, not the runtime
version. The Phase 29 evidence additionally extracted the compiled setup with
7-Zip, confirmed `$TEMP\MicrosoftEdgeWebView2RuntimeInstaller.exe`
(214,156,024 bytes), and extracted its inner payload to establish the contained
WebView2 runtime version **155.0.4283.62** (the wrapper is `1.3.287.9`).

The Phase 29 run additionally installed the DEV qualification variant silently,
exercised the installed GUI/engine, and silently uninstalled it: the DEV install
directory and shortcut were removed, the DEV data root was byte-for-byte
unchanged, and MAIN 0.7.6's executable/engine hashes and shortcut were unchanged.

**Not exercised here:** installation on a machine that has **no** WebView2
runtime and no network. That requires a genuinely clean Windows VM/sandbox or
the intended second computer. The development host has WebView2, so its local
install test exercises the setup and the application but not the absent-runtime
branch.

### 1.0m Real-drawing 17184 / Verkis regression (2026-10-28)

`tests/test_real_drawing_verkis_regression.py` reproduces the confirmed
real-drawing failure characteristics without copying client content:

- a dot-separated Verkis sheet number (`C50.030`) is recognised by the shared
  filename grammar while scales (`1.5`), dates (`2024.05.10`) and part codes
  (`M16.5`) are not;
- a synthetic Verkis title block (project number and drawing number inline
  after `VERKFANG`/`TEIKNING`; newest revision on top; unlabeled project,
  discipline and drawing-title rows) yields `project_number`, `drawing_number`,
  `issue`, `date`, `project`, `discipline` and `drawing_title`, and agrees with
  the filename;
- the same block on a `/Rotate 90` page is read in the unrotated CropBox frame,
  and its title-block region is ordered and inside the page;
- an embedded body reference (`sjá teikningu C50.101`) and a concrete grade
  (`C30/37-25-XC3`) in the title-block region do not compete with the labelled
  identity; the concrete grade is not extracted as a drawing reference;
- `build_project_draft` extracts the Verkis fields from two synthetic sheets;
- dotted identifiers are two-part components for R-H1 convention evaluation.

The real-folder proof is recorded in `REAL_DRAWING_17184_FAILURE_ANALYSIS.md`
(raw evidence outside Git). It includes 44 native sheets (44/44 identities
resolved), two real pages rendered to image-only JPEG scans (OCR identity
resolved with no filename support), and the installed 0.8.0 failure baseline.

### 1.0o WP2B member-profile binding (2026-10-30)

`tests/test_member_profile_binding.py` drives real synthetic PDFs through the
production extract/index/detect path:

- a vertical 190 mm × 2240 mm closed beam strip at 1:50, a horizontal `190`
  dimension across its width, and `HEB160` printed rotated alongside its long
  side becomes a supported annotation with
  `kind = member_profile_designation`, `property_name =
  member_transverse_extent`, `identity_scope = type_level_member_profile`,
  `long_axis = V`, aspect > 3, and `comparison_eligible = false`;
- two such sheets on a real page relationship produce exactly one
  `comparable_equal` comparison (`TYPELEVEL:HEB160`,
  `member_transverse_extent`, horizontal, 190 = 190),
  `classification = member_profile_association`,
  `correspondence_basis = member_profile_designation+dimension_line_association`,
  and no finding;
- a square bay with `HEB160` printed inside and a width dimension across it does
  **not** associate;
- a profile printed inside the measured member does **not** associate;
- a `2240` dimension along the member's long side does **not** associate;
- `HEB160` + `UPN220` on the same member produce
  `evidence_json.member_profile_refusal.status = "ambiguous"` and no subject;
- an OCR-origin `HEB160` label is refused even when a native label at the same
  geometry would be admitted.

Real 44-sheet 17184 result: 20 new observations (6 on `C50.137`, 14 on
`C50.138`), 44 total subjects (24 printed-mark + 20 member-profile), 10 equal
V1 comparisons (9 prior `U1`/`U2` + 1 `HEB160`), 0 differing, 0 findings,
44/44 identities. 135 footprint-bound annotations remain explicitly unbound
(89 no text, 15 numeric-only, 15 numeric + unrelated text, 15 profile inside a
bay/opening, 1 text-only). The isolated rule cost is +0.116 s over 44 pages
(median of three runs). The record is `WP2B_NON_GRID_BINDING_RESULT.md`.

### 1.0n WP2A rotation-aware dimension geometry (2026-10-30)
`tests/test_wp2a_rotation_geometry.py` proves the corrected coordinate contract:

- native vector primitives are preserved for `/Rotate` 0/90/180/270 and for a
  CropBox whose origin is not `(0, 0)`;
- `PageCoordinateFrame` round-trips points, boxes and directions and maps
  stored H/V orientation to the displayed sheet;
- a synthetic width-500 / depth-300 tagged column embedded under `/Rotate`
  90/180/270 (so the displayed drawing is identical) produces the same
  `cross_section_width=500` and `cross_section_depth=300` chains, including the
  displayed-horizontal/stored-vertical axis swap;
- persisted chain and annotation boxes resolve to the same displayed location
  through the viewer's actual `rectToUser` + PDF.js viewport transform as
  PyMuPDF's `page.rotation_matrix`;
- a title-block number is excluded on a rotated equivalent exactly as upright;
- a legacy rotated page with no `page_geometry` row is re-queued and re-extracted
  in a new run and in a same-run Full Review;
- a rotated page with no vector work stores a current empty geometry row instead
  of being re-extracted forever;
- the real 17184 `rotated_native` sheets (`C50.001`, `C50.101`–`103`, all
  `/Rotate 270`) recover native geometry and supported annotations, produce no
  S-mark chains, no mark-associated annotation and no comparison.

Measured on the real 44-drawing collection: the four rotated sheets now persist
15,487 primitives (2,927 / 5,288 / 4,782 / 2,490) and 447 located annotations
(35 supported, 343 ambiguous, 39 observed, 28 refused, 2 partial), with 0 chains
and 0 comparisons. The pre-change path persisted 0 primitives and 446 Stage-A
annotations (0 supported) for those sheets. The complete 44-sheet run keeps the
nine V1 equal type-level comparisons (`U1` 6 + `U2` 3) and 44/44 identities.

### 1.0p WP6 grounded review assistant (2026-10-31; corrected by WP6-C-R and the final pilot slice)

`tests/test_wp6_review_assistant.py` (53 tests) exercises the production
`review_assistant` functions:

- every published example maps to its own explicit intent; unsupported questions
  return no rows;
- every English published variant maps to that same intent, while answers stay
  Icelandic;
- a short follow-up (`Af hverju?`/`Why?`, `Hvaða gögn?`/`What evidence?`,
  open/status) is `context.record` only when a finding/comparison context was
  validated; without one it is `unsupported`, and an explicit comparison or
  finding-id question keeps its own intent;
- exact counts versus the contract, with current and stale findings separated;
- rejected findings excluded from pending/active but preserved in history;
- accepted findings listed only from accepted decisions;
- ambiguous drawing prefixes ask for clarification; unknown drawings/marks are
  explicit `not_found` and never fall back to unrelated rows;
- drawing/mark scoping applies to counts, lists, comparisons and overview;
- drawing-scoped findings and evidence links, subject vs linked drawings, and the
  input-occurrence fallback;
- equal comparisons are not called discrepancies; differing comparisons are
  verification leads; `not_comparable` is never listed as either;
- all persisted comparison states are accounted through the shared presentation
  grouping; revision changes are labelled separately;
- overview completion/equality is gated by engineering coverage, native status
  and an actual equal comparison;
- partial coverage, OCR required/completed/admission, VLM `model_calls`/
  `visual_candidates`/not-applicable and stale source warnings are explicit;
- open-question counts exclude resolved questions;
- duplicate phase3/visual finding ids require kind qualification;
- an empty project invents nothing;
- a real SQLite contract built through `FindingsStore`/`apply_review` is used to
  prove persisted human review decisions flow through retrieval unchanged;
- the module contains no model/network/provider import.

Desktop wiring: `desktop/scripts/assistant_contract_test.mjs` (parses all 17
engine intents, checks project-scoped transport, no caller-supplied run id,
read-only bridge, existing evidence navigation, capability handshake and the
absence of model/network imports). `desktop/scripts/assistant_state_test.mjs`
checks that review decisions, source freshness and comparison changes invalidate
a cached answer even when contract counts are stale, and that detached renderers
are pruned. The actual Tauri/WebView2 app is exercised through its debug CDP port
on isolated roots; the checks and observed output are in
`snapshots/wp6cr/desktop_verification.json`.

**Bounded-suite limitation (2026-10-31):** the complete 227-file Python suite did
not finish in the verification window. A first clean attempt stalled at ~2 %; a
second unbuffered attempt reached ~55 % and then the Python process exited without
a traceback (the wrapper remained). A focused 326-test regression set (review
contract, findings/review mutation, reporting, coverage/PDF truth, evidence
provenance, OCR/offline cores, rotation/native generalization, WP2B, WP4, and WP6)
passed in 211.89 s. Do not report the full suite as passing until it completes in a
suitable environment. `desktop/packaging/workspace_paths.tests.ps1` has one
pre-existing environment failure: the real sibling folder name is mojibake and
does not match the pinned stale-leaf list.

### 1.0q CORE-AI-6 selected-record Results context (2026-11-02)

`tests/test_core_ai_6_context_assistant.py` (21 tests) uses the production
assistant and the real bridge CLI:

- a selected finding is explained only from its current record; a selected
  comparison explains the recorded subject, values, state and drawings;
- unknown, stale, cross-project and stale-run references return `not_found` with
  no items, links or project-wide facts;
- a question with no selected record returns `clarification_required` instead of
  guessing; a selected record of the wrong type is also clarified;
- missing source evidence is stated as missing; rejected, pending and accepted
  review states are distinguished; a pending inquiry is never called a confirmed
  defect;
- admission answers use the recorded comparison state/reason and keep a
  mechanical difference separate from a confirmed design defect;
- no-context questions preserve the previous intent and answer;
- a real `bim_bridge.py review-assistant --context-json` subprocess persists and
  revalidates the context, including a stale-run refusal.

Desktop: `desktop/scripts/assistant_context_test.mjs` imports the production
`assistant_context.ts` helpers and proves that finding/comparison keys do not
collide, a cross-project or stale-run answer cannot navigate, a link that
disagrees with the resolved context is rejected, and an ordinary uncontextual
answer still resolves its own current record. `assistant_contract_test.mjs`
checks the optional context in the TS/Rust/bridge transport and the unchanged 17
published question intents. `npm run test:layout` passes. No installed/frozen
GUI was exercised. The full single-process Python suite completed in this
environment: **2799 passed, 20 skipped, 1 failed** — the pre-existing
`run_liveness.py: socket` import check, not this increment.

**CORE-AI-6R (2026-11-02) browser/navigation acceptance.** The seven rendered
`npm run test:layout:browser` failures were investigated against a safe HEAD
export (no destructive Git operation). Four were a genuine CORE-AI-6 regression:
changing the assistant context cleared the pre-existing engine-unavailable
notice from the answer host, shrinking the Results page by 45 px while the
finding row was clicked and breaking the saved-scroll restore at all four
viewports. `renderContext` now leaves that capability notice in place (a real
answer is still cleared on any selection change). The selection handler also
clears the previous comparison-row highlight so a finding context cannot leave
two rows looking selected. The three remaining `verkefni` failures reproduce
identically on the unmodified HEAD baseline: the audit treats a control inside a
closed `<details class="ai-optional">` (the AI-consent button) as reachable
because it has a layout box even though Chromium does not render closed-details
content; this is a pre-existing test-harness visibility defect, not an
application or CORE-AI-6 defect, and was not modified. After the fixes, all four
navigation-restore cases and all Results/project/review interaction checks pass
with exact offsets; only the three baseline `verkefni` cases still fail. The
actual Tauri/WebView2 source app was exercised with `BIM_APP_ROOT`/
`BIM_ENGINE_DATA_ROOT` on an isolated copy of the preserved 44-sheet run, driven
through the WebView2 DevTools/CDP endpoint. Twelve journeys passed: Results
initialization, finding selection/review, contextual explain, clickable
`openFindingInReview`, comparison modal, comparison-context explain, clickable
`openComparisonDetail`, selected-record change with the previous answer cleared,
switch back to a finding with no stale comparison-row highlight, context clear,
a contextless clarification after clearing, and project navigation/return. The
Rust parent (`bim-teikningar.exe`) spawned the Python bridge with
`review-assistant --context-json` for both finding and comparison asks; the
assistant call itself took 0.44 s and 0.83 s. The first contextual ask after a
fresh Results render waited ~37 s behind the page's pre-existing background
bridge calls (contract, eight dimension-annotation calls and seven view-reference
calls); that serialization is pre-existing and not a CORE-AI-6R regression.
Console capture contained only Vite debug messages and one development-server
`/favicon.ico` 404; there were no JavaScript exceptions, failed requests or
non-404 responses. The Chromium browser frontend was also run from
the rendered dist: no console warnings/errors, page errors or failed requests;
the engine-unavailable assistant notice survived finding selection and repeated
context changes. The finding in the preserved run has no recorded source drawing
or marked rectangle, so finding-level marked evidence is not available; the
comparison detail displayed both recorded sides and coordinates, and both PDF
panes painted with one evidence-overlay marker each (about 8 s in this
development environment). Warm bridge
CLI context latency was ~0.77 s (comparison) and ~1.08 s median (finding). No
installed/frozen GUI, native Save As, provider, OCR, VLM or packaging path was
exercised.

### 1.0r CORE-AI-7 Results/bridge responsiveness (2026-11-02)

`snapshots/core_ai_7/responsiveness_probe.mjs` exercises the **real built
frontend** (`desktop/dist`) in headless Chromium with a controlled fake Tauri IPC
that models Tauri 2's blocking-command main thread. It does not use demo mode.
On the unmodified source it reproduces the CORE-AI-6R shape: 7
`dimension-annotations` + 7 `view-references` on bootstrap, 5 + 5 on a project
switch, and an assistant request queued behind 10 blocking commands
(8.116 s queue + 0.451 s processing). The corrections reuse the two evidence
sections per materialized contract and make the DEV dimension inspector
explicit-load. The final probe reports 0 + 1 projection calls and 1.034 s queue +
0.455 s processing. The probe intentionally excludes V8 paint.

The actual isolated Tauri/WebView2 debug app was run against the preserved
44-sheet fixture with `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT` and driven through the
WebView2 CDP endpoint. A Win32 process sampler recorded every `bim_bridge.py`
child. The final timeline contains no `dimension-annotations` call and one
`view-references`; the assistant bridge child took 0.75–1.10 s (direct CLI
0.80–0.94 s). Three fresh questions (overview, status, evidence) measured
3.182 s, 2.982 s and 3.081 s end-to-end (median 3.08 s) against the CORE-AI-6R
37.9 s baseline. A repeated identical question can render from the in-memory
answer cache in ~7 ms; that is not reported as a bridge result. The finding was
opened through the existing assistant link and a comparison showed two painted
PDF panes. Console warnings/errors, page errors and failed requests were all 0.

`npm run typecheck`, `npm run test:layout` (130/130), all assistant/state/
analysis/localization/review/wizard contract scripts, the focused Python
assistant suite (71 passed) and Rust 170 unit + 3 integration (1 ignored) passed.
`npm run test:layout:browser` reproduced exactly the CORE-AI-6R baseline: 4/4
navigation-restore and all Results/project/review interaction checks pass, with
the same 3 pre-existing `verkefni` closed-details failures. The pre-existing
`run_liveness.py: socket` audit issue was not modified; the full single-process
Python suite was not rerun in this slice. No provider, model, network, OCR, VLM,
installer, release or production-data path was exercised.

### 1.0s CORE-AI-8 projection cache/run identity and bridge concurrency (2026-11-02)

`snapshots/core_ai_8/cache_safety_probe.mjs` runs the real built frontend in
headless Chromium with a blocking fake Tauri IPC and exercises: opening a
project, switching projects, a new analysis contract, analysis completion, a
reviewer decision, manual projection refresh, an outdated response after a
project switch, navigation away/back, and an analysis-run identity change. The
first eight cases keep one projection load per materialized contract, keep the
displayed project/run identity correct, reuse the cached projection after a
review decision and navigation, and never display a late response for a
different project. The ninth case reproduced a genuine defect: a fresh review
moved the stored run id while the previous Results contract was still shown, and
a manual view-reference reload displayed the new run's evidence under the old
run. The contract-bound guard (`projectionRunIsCurrent`) now refuses that load,
shows an explicit Icelandic notice, and the probe records
`mixedRunDisplayed: false`.

`snapshots/core_ai_8/bridge_concurrency_probe.py` copies the isolated 44-sheet
database with SQLite's backup API into `%TEMP%\kilo\coreai_8`, then runs the real
`desktop/bridge/bim_bridge.py` commands. Sequential p50 totals were 4 845 ms for
the six commands; all six simultaneously took 1 934 ms wall (2.51×), with
identical command facts, 0 failed batches, and 417 synthetic reviewer commits
interleaved with 0 read or writer errors. A rollback-journal exclusive lock made
`review-contract` fail truthfully (`database is locked`, 8.16 s); a corrupt copy
failed with `file is not a database`; a missing database failed; a killed child
left the next read working. `engine_time_probe.py` separates the cost:
`review-contract` engine p50 171 ms vs 1 131 ms full process,
`view-references` 614 ms vs 1 432 ms, `run-status` 1.3 ms vs 425 ms,
`ocr-status` 35 ms vs 345 ms, Python startup 97 ms and a no-DB bridge call
339 ms. The remaining cost is dominated by per-call process launch, engine import
and JSON serialization, not SQLite execution. No async conversion was made.

The actual isolated Tauri/WebView2 debug app (CDP on `127.0.0.1:9334`) repeated
the Results initialization, fresh project open, finding detail, fresh contextual
ask, assistant finding navigation and two-pane comparison modal. After the
guard: fresh project open 3.938–3.987 s and first contextual ask 2.539 / 2.978 /
4.533 s (median 2.978 s) across three fresh questions; 0 console, page or request
errors. Installed/frozen GUI, native Save As and packaging remain NOT VERIFIED.

### 1.0t CORE-RESULTS-9 finding-evidence native acceptance (2026-11-02)

`snapshots/core_results_9/tools/build_fixture.py` writes real synthetic PDFs and
drives them through the production extract → index → detect path with
`Config.native_dimension_comparison_enabled = true`. It creates two isolated
projects: A has two findings (one receives a validated `accepted` review
decision through `review_mutation.apply_review`) and B has one finding. Every
finding has an available source PDF and target PDF, one recorded native point
anchor per side, two target locations (anchor plus printed reference) and a
non-stale contract. No finding row is hand-seeded.

`snapshots/core_results_9/tools/native_evidence_probe.mjs` drives the actual
Tauri/WebView2 debug source app over CDP. 8/8 journeys pass:

1. Results initialization (2 findings, 2 comparisons, run-pill match);
2. accepted finding: `Samþykkt` row, both canvases painted, one
   `.evidence-marker` per pane inside the stage, `loc-approximate`, source and
   target drawing labels, relative paths, page 1 and source page uid matching
   the contract, plus reviewer/revision/note/provenance;
3. fresh contextual evidence question (1.451 s; 1628 chars; chip
   `Samhengi: athugasemd #1`; recorded source/target drawing and page uids;
   recorded-evidence notice; no other finding's drawing; existing link);
4. existing assistant link opens the same finding's review workspace;
5. finding switch to the unreviewed finding with correct panes/markers and no
   previous finding's drawing;
6. project switch to B with run-pill match, correct panes/markers and no
   project-A drawing;
7. project-B contextual evidence question (1.337 s) with B's own drawings/pages
   and no project-A leakage;
8. permitted same-project contract refresh (real DOM mutation observed) with the
   accepted status/evidence restored and no project-B drawing.

The host produced one real assistant bridge child
(`python3.12.exe` → `bim_bridge.py review-assistant --project-id ...
--context-json {...finding_id:1...}`, parent `bim-teikningar.exe`). Console
warnings/errors, page errors and failed requests were 0. The evidence is
sanitized in `snapshots/core_results_9/native-acceptance.json` and
`bridge-timeline.txt`. No production source changed.

### 1.0u CORE-REPORTS-1 PDF reporting acceptance (2026-11-02)

`snapshots/core_reports_1/tools/report_probe.py` reuses the preserved
CORE-RESULTS-9 production-pipeline fixture and derives changed-source,
unavailable-source and empty/no-comparison variants. It generates 13 reports
through `report_pdf.build_review_report_pdf`: management and detailed, Verkís
and neutral templates, all/confirmed scope, evidence on/off, source history
on/off, plus stale, unavailable and empty runs. Every report is checked for page
count, footer `Bls. X af Y`, Icelandic content, absence of double-encoded text,
evidence-image expectations, current/stale separation and explicit empty
coverage. Selected pages are rendered for visual inspection in
`snapshots/core_reports_1/rendered/`.

The actual Tauri/WebView2 debug source app was driven over CDP against the same
isolated synthetic run. `native_export_probe.mjs` configured the existing
Results report controls and used the native Save As dialog with an absolute path
inside a disposable `core_reports_1` root. It exported management (6 pages),
detailed (10 pages) and confirmed/default/no-evidence (5 pages) reports, verified
the UI page count matched the PDF, opened the last report in the OS PDF viewer,
and verified the cancel notice. The save helper refuses a relative path or any
path outside a disposable `core_reports_1` root. Installed/frozen GUI export and
release remain NOT VERIFIED.

Desktop `typecheck`, 131/131 layout/contract checks, state, review-list, wizard,
analysis, assistant and localization contracts pass. `test:layout:browser` passes
the Results/report/navigation interactions at all four viewports and retains the
3 pre-existing `verkefni` closed-details harness failures (reported separately,
never counted as passes).

The corrections and their regressions are covered by
`tests/test_core_reports_1_consistency.py`: empty `by_current_state` does not
fall back to history, subject rows/examples are current-only, a stale detail row
is marked `ÚRELDT`, changed-source notes are valid Icelandic in both PDF kinds,
an unavailable source produces no empty examples heading, the approximate label
is not a model assessment, and a single-finding summary uses singular Icelandic.

### 1.0v CORE-Q8/Q9 and CORE-AI-1 evidence preservation (2026-11-01/02)

```powershell
cd bim_review_engine
python -m pytest tests/test_core_q8_detection_qualification.py -q
```

CORE-Q8 adds a synthetic production-pipeline qualification matrix plus a
read-only funnel measurement over the preserved 44-sheet collection; it changes
no production source. CORE-Q9 and CORE-AI-1 are evidence-only (the Q9
grid-span investigation made no production change, and the AI-1 VLM value
assessment is evaluation-only). Their records are
`CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md`,
`CORE_Q9_GRID_SPAN_SUBJECT_ASSOCIATION_RESULT.md` and
`CORE_AI_1_LOCAL_VLM_VALUE_ASSESSMENT.md`, with evidence under
`snapshots/core_q8/`, `snapshots/core_q9/` and `snapshots/core_ai_1/`.

### 1.0w Release delivery program (2026-11-03)

```powershell
cd bim_review_engine
python -m pytest tests/test_core_ai_6_context_assistant.py tests/test_wp6_review_assistant.py `
  tests/test_core_reports_1_consistency.py tests/test_core_q8_detection_qualification.py `
  tests/test_core_q7_comparison_relationship_truth.py tests/test_core3bp_pdf_truth.py `
  tests/test_phase23_release_integration.py tests/test_stage4b_p1_provenance.py -q
```

Release gate recorded 141 passed. Desktop typecheck, 131/131 layout and the
assistant/context/analysis contracts passed; Rust recorded 170 unit + 3
integration passed with 1 ignored. The qualification installer built from
`6c8fe10` was installed, exercised through the installed frozen engine and eight
CDP UI journeys, and uninstalled without touching MAIN. Packaging guards passed
except the known pre-existing `workspace_paths.tests.ps1` stale-sibling encoding
comparison. Native Save As, installed stop/resume, restart and genuine upgrade
were **not** verified; see `RELEASE_P3_INSTALLER_ACCEPTANCE.md`.

### 1.0x CONSTRUCTION REVIEW-4 body-text printed references (2026-11-08)

`tests/test_construction_review_4_body_references.py` (8 tests) exercises the
production extract → index → reconcile → detect path for the cue-gated
compact/prefixed printed reference families.

Covered:

- admission of `P0 000`, `B1 036`, `S-006`, `P1 -11`, `B201` after a native
  reference cue;
- refusal of cue-less codes, `c400`, `K12`, `S235`, `1:50`, a unit-suffixed code
  and an OCR-only line;
- a sentence-ending period after a dotted code (`teikn. C50.003.`) is accepted;
- a self reference is stored as `resolved_self` and creates no finding;
- a resolved reference creates a `drawing_mentions_drawing` relationship and no
  R-D1 finding;
- four missing compact references (`P0 000`, `P0 001`, `P2 013`, `R0 000`)
  create four severity-`inquiry` R-D1 findings with exact anchor text, and the
  drawing-set review reports four not-supplied groups;
- the review contract and deterministic assistant report the same count.

Run:

```powershell
cd bim_review_engine
python -m pytest tests\test_construction_review_4_body_references.py -q
```

The real-world before/after evidence is in
`CONSTRUCTION_REVIEW_4_REAL_WORLD_EVALUATION.md`. The 44-sheet structural run
preserves its 13 comparisons and R-H1 inquiry while adding one `C50.003`
documentary inquiry; the 30-sheet structural source is row-identical; the
declared held-out plumbing/electrical family is unchanged.

## 2. Synthetic drawing fixtures and ground truth

Synthetic drawings are built in code (no PDF rendering needed) by driving the
**production** persistence path (`Database.save_page_extraction` /
`tests/_seed.seed_run`) — the same code a real run uses.

- `tests/_seed.py` — `seed_run`, `span`, `title_block_spans`, `callout_spans`.
- **GT-2** (Phase 8/9): a plan prints `7200` for grid A–B, an elevation prints the
  equivalent `7.2 m`, and a section prints the conflicting `7500`. The genuine
  discrepancy must surface; the equivalent-unit pair must not.
- **GT-3** (unit equivalence): `7.2 m ≡ 7200 mm` must be recognised as equal.
- **GT-1/GT-7**: the matching `5400` (B–C) and the notes-page `7200` must not
  become false positives.

Ground-truth cases live in the `tests/` modules and in `snapshots/` qualification
artifacts.

## 3. Regression and qualification

- `tests/test_migration.py` and `tests/test_phase8_engineering_skills.py` cover
  the **v1→…→v9** migration boundaries. The v8→v9 test builds a **disposable,
  genuine v8 database in `tmp_path`** and asserts rows and historical records
  are preserved; it never reads or mutates an installed fixture.
- `tests/test_phase9_cross_drawing.py` — deterministic cross-drawing graph:
  attributes, resolution/provenance, missing/ambiguous references, unrelated
  pairs excluded, determinism, view-kind honesty. Includes a regression that
  edge-less unresolved references are counted by `missing_references`/
  `ambiguous_references` and the `to_dict()` counts.
- `tests/test_phase9_skill_router.py` — router selection/skip reasons,
  determinism, dedupe stability, insufficient-context honesty, prerequisite
  reporting, relationship-scope scheduling, the controller's persisted routing
  audit, and the final-acceptance regressions: duplicate page contexts are
  de-duplicated and order-independent, relationship scope honours prerequisites,
  the candidate set is never silently truncated, skill-run audit rows are
  idempotent per `(skill_id, skill_version)`, and the controller's compared pair
  set equals the graph's resolved pairs.
- `tests/test_phase9_qualification.py` — independent synthetic cases:
  genuine discrepancy, equivalent measurements, incorrectly associated
  dimensions, unrelated drawings, missing references, routing narrowing, and a
  byte-for-byte determinism check of the emitted qualification artifact.
- `tests/test_phase9_question_coverage.py` — the explicit per-question coverage
  contract: several independent questions per page, one resolution not settling the
  others, a localized crop satisfying only its own region, a page-overview read not
  granting page-wide completeness, a weak/quarantined reading staying unresolved, a
  source-mismatched observation failing closed (a confirmed defect regression),
  restart-consistent reconstruction, and ``engineering_complete()`` requiring every
  mandatory question to be genuinely addressed.
- `tests/test_phase9_ground_truth.py` — the dedicated synthetic engineering
  ground-truth harness (`tools/phase9_ground_truth.py`): exact discrepancy
  recall/FP/FN with correct source-to-element binding, equivalent units, unrelated
  drawings, raster-only overview→localized escalation, conflicting overview/crop,
  model interpretations never becoming verified facts, source/coordinate mismatch
  refusal, multiple regions/dimensions, rotated annotations, whole-page
  non-localization, and DEV-runtime provider necessity + duplicate suppression.
- `tests/test_phase5i_frozen_artifacts.py` — immutable-evidence guard. The frozen
  Phase 5F/5G artifacts are hashed and never rewritten; the **mutable** code
  registry (`snapshots/phase5h/phase5h-baseline-manifest.json`) is deliberately
  rebaselined when tracked code changes, with the transition recorded in
  `snapshots/phase6d/code-registry-history.json`.
- `tests/test_phase10_documentation.py` — Phase 10 integrity: the report exists,
  the documented Rust/TS paths exist, the two removal labels and the orphan
  cleanup entry point are present, and the changelog records the phase.

### 3.1 Project deletion and orphan cleanup (Phase 10, Rust)

The destructive core is deliberately small and unit-tested with disposable
synthetic directories under the system temp dir. No test ever touches real
installed data or `DEMO21`.

- **Safety classifier** (`deletion::plan_deletion`): rejects an empty/relative
  path, a directory not named for the project id, a target outside/above the
  engine root (including the engine root itself and a drive root), a source
  folder that equals/contains/lies inside the data directory, a directory shared
  with another registration, and a target that is a junction or contains one.
- **Deletion flow**: removes the target and its contents, keeps the source folder
  and other projects, reports file/byte counts, and fails closed for an unknown
  or externally-located project.
- **Non-destructive remove**: drops the registration and leaves the database and
  PDFs untouched.
- **Crash reconciliation**: an interrupted unregistration (directory gone) is
  completed; a still-present directory keeps its registration.
- **Job exclusivity** (`jobs`): an exclusive guard refuses a start, refuses a
  duplicate remove/delete, refuses an active job, and a Stop clears a durable
  pause so removal cannot deadlock.
- **Orphans** (`orphans`): safe-component/name validation, refusal of a
  registered directory, and reporting of a junction as *unsafe* (skipped honestly
  when junction creation is not permitted).

## 4. Offline vs live qualification

- **Offline** harnesses (`tools/phase8_qualification.py`,
  `tools/phase9_qualification.py`, `tools/benchmark_visual_concurrency.py`) make
  **no** model/network call and are byte-for-byte reproducible.
- **Live** DeepSeek qualification (vision/skill runs) is **opt-in** and requires
  **explicitly authorized synthetic content** and verification of the exact
  current content fingerprint before transmission. Historical authorization is
  **not** consent for changed files. Live results are recorded in
  `PHASE*_LIVE_*_REPORT.md` and `snapshots/`.

Phase 9 offline qualification (`snapshots/phase9/phase9-qualification.json`)
reports: TP=1, FP=0, FN=0 for the discrepancy case, candidate pairs 5 vs 10
exhaustive, and 0 model requests.

Phase 9 **live** qualification (2026-10-13, explicitly authorized,
`snapshots/phase9/phase9-live-qualification.json`) reports on the synthetic
`SYNTH-ACCEPT-061` fixture: 59 DeepSeek requests · 283,952 tokens · $0.099290 ·
182.5 s · 8-worker concurrency; deterministic dimension TP=1/FP=0/FN=0; GT-2
surfaced, GT-3/GT-1/GT-7 correct; 6/6 cross-drawing comparisons `consistent`.
One provider `region_discovery` call was truncated at the output-token ceiling
(section-page coverage `partial`), handled honestly. See
`PHASE9_FINAL_ACCEPTANCE_REPORT.md` §J.

## 5. Concurrency, pause/stop/resume, recovery

- `tests/test_phase7_concurrency.py`, `tests/test_phase7_crash_recovery.py`,
  `tests/test_phase7_worker_display.py` — bounded concurrency, atomic claiming,
  ordering, pause/stop/resume, crash recovery, progress honesty.
- `tools/benchmark_visual_concurrency.py` — throughput benchmark
  (`snapshots/phase7/`).

## 6. Migration tests

Every migration boundary is covered by a self-contained test that builds a
genuine old-version database and asserts additive, non-destructive behaviour and
row preservation. Validate migrations on **disposable copies**, never on the
installed database or `DEMO21`.

Schema v14/v15/v16/v17 is covered by `tests/test_migration.py`,
`tests/test_ocr_storage.py` and the Stage 3 remediation/closure tests. Migration
tests build historical databases, preserve rows verbatim, apply the additive
OCR/cache/completeness tables (v14), the additive run-scoped
coverage/generation/selected-rule columns and table (v15), the additive
pass-history/identity-applicability/blank-inspection columns and tables (v16),
and the additive pass-scoped identity-snapshot columns (v17) in
one transaction, assert `PRAGMA foreign_key_check` is empty, and confirm that
migration creates no OCR evidence rows. The v17 assertion explicitly checks
`identity_snapshot_json` on `analysis_run_completeness` and
`analysis_run_pass_completeness`, and that pre-existing pass rows keep NULL.
`tests/test_stage3_two_blocker_2026_10_23.py` additionally migrates a genuine
v16-shaped database with historical passes and asserts that the original pass,
completeness and identity rows survive verbatim. No production database is
migrated by the test suite.

`tests/test_migration_backup.py` covers the fail-closed pre-migration backup on
`tmp_path` databases only: an old database produces a verified
`.pre-v<from>-<UTC>.bak` whose integrity, `user_version`, table set and row
counts equal the pre-migration source; an already-current or new database
creates none; a newer-than-engine database is refused with none; a failing or
corrupt backup aborts with `BackupError`, deletes the partial file and leaves
the original byte-identical and unmigrated; insufficient free space aborts
before writing; rotation keeps the three newest backups for that exact filename
and touches no unrelated file; a name collision gains a suffix; the
`VACUUM INTO` fallback works; `open_readonly`/`open_worker` never back up;
WAL-committed rows are captured; and two concurrent openers produce exactly one
backup and one migration.

## 6.1 Stage 3 closure regressions (2026-10-23)

`tests/test_stage3_closure_2026_10_23.py` covers F1–F10 with production
functions and persisted SQLite state:

- **F1** same-run OCR-enabled → OCR-disabled re-index, enabled → failed page
  re-index, cached re-run and interruption; earlier pass rows remain immutable.
- **F2** native and raster covers, notes/index headings, and a page without a
  number that must remain `insufficient` rather than be assumed non-drawing.
- **F3** a genuinely white page (zero inferences, `inspected_no_text` rows) and
  a faint low-contrast mark that must not be treated as blank.
- **F4** source replacement during the first, middle and final OCR region: raw
  audit rows remain, zero invalid observations are returned as current evidence.
- **F7/F10** filename-only provenance has no fake `native` title-block origin;
  ordinary words do not create identifier ambiguity.
- **F8** several generations/model versions/runs and a failed region cannot
  contaminate a scoped observation query.

F6 real-OCR assertions live in `tests/test_ocr_stage3_real.py` and require the
OCR virtual environment (below). Benchmarks are in
`snapshots/phase34-stage3-closure/` and `PHASE35_STAGE3_CLOSURE_2026-10-23.md`.

```powershell
# Base environment (fakes, persistence, migration, coverage):
cd bim_review_engine; python -m pytest tests -q
# OCR qualification environment (real RapidOCR, no network):
& ..\.venv-ocr\Scripts\python.exe -m pytest tests\test_ocr_stage3_real.py -q
& ..\.venv-ocr\Scripts\python.exe -m pytest tests\test_ocr_qualification.py -q
```

The qualification test derives the expected schema from
`bim_engine.constants.SCHEMA_VERSION` rather than a hard-coded historical
version. A skipped OCR test in the base environment is **not** a pass.

## 6.2 Stage 3 narrow closure (2026-10-23)

`tests/test_stage3_narrow_closure_2026_10_23.py` proves the two review findings
with production controller and coverage functions plus persisted SQLite state:

- **F1** a failed current pass reports zero `selected`/`resolved`/OCR-supported
  identity counts while pass A keeps its own result; enabled→disabled re-index
  uses current-pass evidence; a warm cache re-run revalidates the identity for
  the new pass; a same-run retry after failure restores resolution.
- **conflict** native and OCR title-block candidates that are both admitted are
  exposed as `conflicting_pages`, `competing_titleblock_pages` and
  `ambiguous_pages`; native selection is retained; the page is not
  `fully_analyzed`; agreement, same-source ambiguity, filename-only and genuine
  no-conflict cases remain clean. A body reference outside the title block does
  not create a title-block conflict.

`tests/test_stage3_snapshot_lifecycle_2026_10_23.py` proves normal completion,
exception/context cleanup, cancellation through `index_run`, crash-orphan
reclamation at the next startup, active-run preservation, byte/free-space
budget refusal, idempotent cleanup, unowned/unexpected/linked-path preservation
and source-hash tamper rejection. All fixtures are disposable temp directories.

`tests/test_ocr_stage3_real.py` adds a real local OCR competing-title-block
smoke and a real success→failed current-pass check. The competing raw OCR value
is retained in evidence but is not promoted to a scored conflict when the
title-block parser does not admit it; the admitted-conflict projection is
proven by the deterministic fused fixture above.

## 6.3 Stage 3 final two-blocker closure (2026-10-23)

`tests/test_stage3_two_blocker_2026_10_23.py` proves the two defects found by
the separate-session review. A1 fixtures are genuine v16 databases (schema
v1..v16) migrated through the production additive v16→v17 path; B1 fixtures use
the production controller and inspect the actual persisted SQLite rows.

- **A1** two v16 passes with different identities: the older pass reports zero
  selected/resolved and `stale_identity_pages=1`, while the pass that wrote the
  live identity remains attributable. A demonstrated pass-window attribution is
  preserved. Missing completion, missing identity timestamp and overlapping
  pass windows fail closed as unproven. The v16→v17 migration preserves every
  original row and leaves historical snapshots NULL.
- **B1** native `A-101` versus admitted OCR `A-201` persists
  `identity_status=ambiguous` and `page_status=partially_analyzed` in both
  `analysis_run_pass_completeness` and the run-scoped latest-row pointer, and
  aggregate coverage reports the same ambiguity. Native selection and both
  admitted observations are retained; the competing value is not promoted.
  Agreement, native-only, filename-only and OCR-only identities remain
  resolved/fully analyzed; an unadmitted OCR body reference is not a
  title-block conflict. A later competing pass cannot rewrite an earlier
  pass's persisted identity, and a failed same-run re-index writes an explicit
  empty snapshot.

```powershell
cd bim_review_engine
python -m pytest tests\test_stage3_two_blocker_2026_10_23.py -q
```

## 6.4 Stage 4B-P1 evidence provenance and R-C1 deferral (2026-10-24)

`tests/test_stage4b_p1_provenance.py` drives the real evidence producer,
indexing/detection path and review-contract projection. It asserts that every
Phase 3 finding's `evidence` object carries its own `origin`,
`evidence_contract_version` and `evidence_semantics`; that `source`, `target`,
`source_locations`, `target_locations`, `target_references` and
`linked_drawings` are byte-for-value unchanged; that the values survive
`json.dumps`/`json.loads` and the real `bim_bridge.py review-contract`
subprocess boundary; and that two findings cannot share or mix provenance.

Optional metadata is covered with real projection calls for: absent fields,
partial fields, `null`, empty/whitespace strings and unexpected types (int,
mapping, list). Missing or malformed values become explicit `null`; the document
level `evidence_contract_version`/`evidence_semantics` is never substituted.
`tests/test_rules_phase3.py` also verifies that R-C1 stays `deferred_visual`,
generates no finding, reports the real missing-correspondence limitation, does
not claim views/sections are unrecorded, and leaves a pre-existing historical
evaluation row untouched.

```powershell
cd bim_review_engine
python -m pytest tests\test_stage4b_p1_provenance.py tests\test_rules_phase3.py -q
python -m pytest tests\test_phase4e4_contracts.py tests\test_phase5c_bridge_review.py `
  tests\test_phase5c_review.py tests\test_review_inventory.py `
  tests\test_view_references.py tests\test_drawing_views.py -q
```

The view-reference suite is the regression proof that admitted, unresolved,
ambiguous and refused relationships are unchanged; Stage 4B-P1 touched only the
R-C1 diagnostic text and the review-contract finding projection, not the
view-reference graph, admission gate, rules or findings.


## 6.5 Stage 4B-2 native type-level comparison in V1 (2026-10-24)

`tests/test_stage4b2_native_dimension_comparison.py` (21 tests) drives independent
synthetic PDFs through the real production extraction, indexing,
`shared_element_mark` reconciliation, detection controller, durable comparison
store, review contract and report-data projection. It does **not** inject
comparison results into storage. The only direct comparator calls are the two
narrow direction/property contract cases, because a single-axis PDF would be
quarantined by the native extractor before it could prove a supported-vs-
unsupported distinction.

Covered ground truth:

| Case | Expected result |
|---|---|
| Same explicit S2, 500/500 | 2 `comparable_equal` records, 0 findings |
| Same explicit S2, 500/550 | 2 `comparable_different` records, 2 advisory `conflicting_dimension` findings |
| Different marks S2/S3 | no shared edge, no pair, no finding |
| Same element/property, different direction or property | no pair |
| Type-level mark repeated on two instances per sheet | still 2 findings, not 4; `scope=type_level` |
| Missing mark / unsupported binding | no admitted chain, no comparison |
| Missing millimetre declaration | quarantined, no comparison |
| Different / missing / ambiguous revision | explicit refusal, no finding, coverage partial |
| Different / missing project | explicit refusal, no finding, coverage partial |
| Unrelated pages (no shared-mark edge) | no comparison |
| Invalidated current source (`page_uid`/index mismatch) | explicit source refusal |
| Second V1 detection pass | comparisons deduplicated, findings refreshed, no duplicate |
| Index digest changes after a comparison | stored comparison marked stale; old findings stale; no current check |
| V2 after V1 | identical candidate fingerprints; one operator-facing comparison per logical pair |
| R-C1 | still `deferred_visual`, no Phase 3 finding |
| Feature flag off | historical V1 behaviour, no comparison rows/events/findings |

The end-to-end mismatch case also verifies both source evidence anchors, both
drawing identifiers, both values/units, revision and project context,
`scope=type_level`, the review-contract `origin`, and the report's separated
native/provider finding counts. The synthetic 2-page performance check runs both
paths in one test (loose bounds only); measured development numbers are in
`PHASE41_STAGE4B2_NATIVE_DIMENSION_COMPARISON_2026-10-24.md`.

```powershell
cd bim_review_engine
python -m pytest tests\test_stage4b2_native_dimension_comparison.py -q
python -m pytest tests\test_tagged_dimension_chains.py tests\test_rules_phase3.py `
  tests\test_detection.py tests\test_phase4e4_contracts.py `
  tests\test_phase5c_bridge_review.py tests\test_phase5c_review.py `
  tests\test_review_inventory.py tests\test_phase4c1_comparison.py `
  tests\test_v2_comparison_pipeline.py tests\test_v2_native_level_comparison.py `
  tests\test_phase5d_report.py tests\test_reporting.py `
  tests\test_report_export_honesty.py -q
```

**Non-claims.** The fixtures are synthetic and small. No real 44/116-drawing
accuracy, instance-level correspondence, OCR, provider, installed-GUI or release
claim is made. The feature is OFF by default and is not wired to the bridge.

## 7. Installed Windows GUI acceptance (Installed DEV)

Manual, because it exercises the real installed binary and NSIS install:

1. Build with `./build_release.ps1 -Mode installed -Version <v>`.
2. Verify installer hash against `build-manifest-<v>.json`.
3. Install (no admin prompt) and confirm the Start-menu shortcut launches.
4. Confirm the bundled `bim_bridge.exe` SHA-256 matches the manifest.
5. Run a small authorized analysis end-to-end; confirm findings, evidence and
   review flow.
6. Confirm `%LOCALAPPDATA%\Teikningayfirferd` data (file count, `projects.json`)
   is unchanged by the install/upgrade.

### 7.1 Verified on Installed DEV 0.6.7 (2026-10-13)

The installed WebView2 UI was driven end-to-end (Windows UI Automation +
`PrintWindow`) on `SYNTH-ACCEPT-061 (synthetic)`, read-only, with **no** DeepSeek
request and **no** finding modified:

- **Start-menu launch** of the installed binary: window appears and the last
  project loads selected (`Lokið`).
- **Results:** 6 drawings, 30 findings (1 deterministic + 29 visual), 30 need
  review / 0 reviewed; the "not a confirmed defect" safeguard text is rendered.
- **GT-2** row `#8` (`conflicting_dimension`) shows source
  `90001-ST-101-00001-1-00-A01` and related `90001-ST-101-00003-1-00-A01`
  (7200 vs 7500).
- **Evidence navigation:** the finding opens a side-by-side source/related
  drawing view with rendered pages, zoom controls, provenance and an explicit
  uncertainty block.
- **PDF export via the native Save As dialog:** exported report text contains the
  finding, 7200/7500, the 300 mm delta, both drawing numbers and the uncertainty
  statement (11 pages, 8 embedded evidence images).
- **Scope safeguard:** the default report scope is *confirmed-only*; the
  unreviewed GT-2 finding is included only when the operator opts in.

Evidence: `.kilo/phase9-demo-readiness/` (screenshots + element dumps);
[`PHASE9_FINAL_ACCEPTANCE_REPORT.md`](PHASE9_FINAL_ACCEPTANCE_REPORT.md) §K;
operator runbook [`DEMO.md`](DEMO.md).

**Not verified:** drawn PDF pages were checked by text extraction and rendered
thumbnails, not pixel-similarity.

### 7.2 Verified on Installed DEV 0.6.12 — project deletion & orphan cleanup (2026-10-13)

The installed WebView2 UI was driven with Windows UI Automation against a
**disposable temporary application-data root** (`BIM_APP_ROOT` /
`BIM_ENGINE_DATA_ROOT`), using synthetic projects only. The real
`%LOCALAPPDATA%\Teikningayfirferd` data root was never targeted.

Install/integrity:

- Installer `Teikningayfirferd-Setup-0.6.12-x64.exe` (28,076,587 bytes, SHA-256
  `6E7E3F93…2565`); installed `DisplayVersion` 0.6.12; installed
  `Teikningayfirferd.exe` and `engine\bim_bridge.exe` hashes equal the manifest.
- The real data root was unchanged by the upgrade (854 files, same
  `projects.json` SHA-256 `00000000…0000`, 10 engine directories, `DEMO21`'s
  database present at 12,345,678 bytes) and the source folder still holds its 116
  PDFs.

Workflow (all on synthetic data; evidence in `.kilo/phase10-release/`):

- **Remove from application:** the card shows **Fjarlægja úr forriti**; the
  confirmation explains that analysis data and source PDFs are preserved and that
  disk space is **not** freed ("losar EKKI um diskpláss"). After confirming, the
  registration was gone while the project's database, its `visual/` evidence and
  the source PDF were all still present, and another registered project was
  untouched.
- **Permanent delete:** the card shows **Eyða verkefni og greiningargögnum**
  (danger styling). The modal lists what is deleted and what is preserved,
  requires typing the project name to enable **Eyða varanlega**, and only then ran.
  The project's engine directory and database were removed, the source PDF was
  preserved, and the success toast appeared only after the operation resolved.
- **Imported project (review fix G1):** a project registered against a directory
  directly under the engine root whose **name differs from its id** (an import)
  was permanently deleted through the same UI; its directory and database were
  removed, its source PDF preserved. (Before G1 the delete failed closed for every
  imported project.)
- **Orphan cleanup (Settings → Hreinsa gömul verkefnagögn):** after removing a
  project, the scan listed it (and a synthetic unregistered directory) with the
  recovered name (**Heiti (úr gagnagrunni)**), candidate id and disk usage
  (**Pláss**); verified orphans showed **Gömul gögn — hægt að hreinsa** with a
  selectable checkbox. Selecting one and typing `eyða gögnum` deleted **only**
  that directory; the unselected orphan and every source PDF were preserved; the
  toast reported "Hreinsun lokið: 1 gagnamöppur fjarlægðar."

Reviews and corrections: GUI verification caught a defect in **0.6.8** (the scan
passed the engine a canonical `\\?\`-verbatim path its read-only SQLite open
rejects, mis-classifying every orphan as *ambiguous*), fixed in **0.6.9**. A
fresh-context adversarial review then found further defects (registry write not
atomic, orphan cleanup counting a non-deletion as success, orphan source-overlap
and exotic-reparse classification, shared-directory registration on import), fixed
in **0.6.10**. Two further focused reviews found: imported-project deletion
unreachable and the registry lock held across the engine probe (**0.6.11**), then
a nested-registration collateral-deletion defect and a cross-project source-folder
gap (**0.6.12**) — all corrected and covered by tests in the accepted **0.6.12**
build verified here.

**Not verified:** a real orphan in the production data root was **not** deleted
(the user must review and select any real orphan in the installed app); the
re-import step was not driven through the installed UI (it is covered by the
Rust/Python suites and documented in `OPERATIONS.md`).

## 8. Release acceptance criteria

A release is acceptable only when: Python/Rust/TypeScript suites pass; frozen
artifacts are unchanged (guard test green); the installer builds for
`x86_64-pc-windows-gnu` without admin rights; its hashes match the manifest; the
Start-menu launch works; existing installed data and `DEMO21` are preserved; and
the documentation in this repository is current.

For a change that alters the destructive project lifecycle (Phase 10):
**destructive operations must be verified against the installed application using
disposable synthetic projects only.** Removing, permanently deleting and orphan
cleanup are each exercised on synthetic data; original PDFs, other projects,
credentials and shared resources are confirmed unchanged; `DEMO21` and the real
drawing folder are confirmed byte-identical before/after. Readiness must not be
claimed if destructive operations were not verified in the installed app.

## 9. Not claimed

No general engineering-accuracy claim is made from synthetic fixtures. Live
model behaviour on arbitrary drawings is not validated by offline tests.

## 10. Follow-up eligibility policy (DEMO21 remediation)

`bim_review_engine/tests/test_followup_policy.py` pins the adaptive follow-up
eligibility policy v2 (`bim_engine/visual_planning.py`):

1. an observation the deterministic validator already accepted does **not**
   trigger a paid re-crop, even when the model set `requires_further_inspection`;
2. a validator low-trust read (`quarantined_unverified_identifier`,
   `overview_only_small_text`, `unverified_target_reference`, `incomplete_output`)
   **does**;
3. a `(page, 64 pt cell)` already targeted by a `region_discovery` task is never
   re-scheduled (anti-amplification);
4. a model-requested region produced by a follow-up task is excluded, while a
   first-pass model request is kept;
5. the per-drawing cap (`DEFAULT_FOLLOWUP_PER_PAGE_CAP`) bounds a round and the
   skip is recorded in `stats["skipped_by_reason"]`;
6. `VisualPlanner.followup_reconciliation` classifies pending tasks by their real
   provenance (kept/cancelled with per-reason counts);
7. `VisualStore.cancel_pending_tasks` cancels only *pending* tasks and is
   idempotent.

The policy tests fail against the pre-change planner and pass with it. The
existing Phase 6D follow-up tests (`test_phase6d_followups.py`,
`test_phase6d_readiness_retries.py`) and the full engine suite
(`python -m pytest tests -q`) must also pass.

The reconciliation is additionally demonstrated on a **disposable copy** of a
paused run; it must never be exercised against `%LOCALAPPDATA%\Teikningayfirferd`
(`AGENTS.md`). No recall/precision delta is claimed from these tests: fewer tasks
alone is not evidence of better performance.

## 8. V2 canonical evidence foundation tests

Offline test modules cover the Phase 1 foundation and the Phase 2 native-evidence
and semantic-corroboration layer (`ARCHITECTURE_V2.md` §M sequencing revision).
They are part of the default suite:

- `tests/test_v2_evidence_envelope.py` — identity vs generation keys; merge on
  identity, invalidation on generation/source-fingerprint change; no model sets
  `verified_fact`; `verified_fact` requires a replayable proof; the orchestrator
  cannot raise an evidence level; unsupported claims never materialise.
- `tests/test_v2_drawing_model.py` — projection determinism and stable
  `fingerprint()`; revision-separated identity; provenance preservation; missing
  vs insufficient evidence; no writes / schema unchanged; concurrent read safety;
  the foundation is off by default and network-free.
- `tests/test_v2_orchestration_contracts.py` — requirement/availability/reuse/
  follow-up/coverage contracts and the follow-up necessity predicate matrix.
- `tests/test_v2_evidence_reuse_demo.py` — the synthetic end-to-end evidence-reuse
  demonstration: two analysis requirements consume one canonical evidence object
  via the real `SkillRouter`, with zero provider calls and no duplicate
  perception.
- `tests/test_v2_native_pdf_evidence.py` (Phase 2) — **real synthetic PDFs**
  (`tests/_pdf_fixture.py`, driven through `ProcessingController` →
  `IndexingController`) reach the canonical model: native text/coordinates,
  identity, dimensions/units, markers, references, relationships, source regions
  and explicit incompleteness. The live-extraction adapter is proven identical to
  the database projection, and the manual-seed and real-PDF paths agree.
- `tests/test_v2_semantic_corroboration.py` (Phase 2) — dimension/reference/marker/
  identity/edge/observation claims verified by native replay; every fail-closed
  case (model producer, wrong unit, wrong element, relocated claim, ambiguous
  measurement, tampered source fingerprint, unresolved reference, unknown marker
  kind, non-measurement observation, unprovable kind, unbound injected
  verification, malformed/non-numeric claim, absent source location);
  determinism/replay; concurrent read safety; the shared unit-normalisation rule
  agreeing with the extractor on every branch; and per-operation,
  fingerprint-scoped memoisation (a batch equals per-claim verification).
- `tests/test_v2_native_reuse_demo.py` (Phase 2) — real-PDF reuse across two
  specialist requirements with a raising provider (a real, not structural,
  avoidance of a model request), contradictory measurements detectable, equivalent
  measurements non-conflicting, revision/generation invalidation, and absent
  evidence left explicitly unresolved.
- `tests/test_v2_phase6_status_vs_coverage.py` — the Phase 6 contract that
  `OrchestratorExecution.status` (execution outcome) and engineering completeness
  are orthogonal: a `completed` execution with an open mandatory question is
  **not** engineering-complete; `status` is a pure function of the specialist
  results and `engineering_complete()` is derived from the coverage ledger only;
  the qualification, durable-lifecycle and run-status-view consumers keep the two
  signals separate. The D2 regression fails against the pre-change orchestrator.
  A final adversarial review (2026-10-14) added regressions that a `skipped`
  analysis requirement can never read as covered, that a partly-ambiguous
  (quarantined + comparable) dimension page and a truncated question set stay
  partial, and that a circuit-breaker suspension is never engineering-complete.

Run: `cd bim_review_engine; python -m pytest tests -q`. No test in this layer
makes a network or model call, and all databases are temporary (pytest
`tmp_path`). No recall/precision/cost claim is made from these tests.

### 10.1 Stage 4C-1 durable lifecycle acceptance

`tests/test_v2_stage4c1_lifecycle.py` (17 tests) proves the operational
reliability contract on isolated synthetic PDFs with the instrumented mock
provider (no live call):

- persisted task counts and truthful progress projection;
- pause before work and during an active provider dispatch, with exactly no
  further dispatch after the boundary;
- explicit Resume of the same durable run, including a plain-start refusal that
  leaves the paused run unmutated;
- committed deterministic-result reuse (content fingerprint unchanged, duplicated
  work 0) and repeated pause/resume;
- **real process boundary**: `tools/v2_stage4c1_crash.py` hard-exits after writing
  an in-flight provider intent; the test reopens the persistent SQLite file and
  proves recovery marks it `uncertain`, Resume does not re-send it, and only an
  explicit `release-uncertain` makes it retryable;
- a separate process reads a paused checkpoint, then recovery preserves the pause;
- wrong run identity, incompatible lifecycle version and changed source collection
  are refused;
- findings and review decisions survive resume; failed attempts are not erased by
  a later successful retry; 100% requires a settled completed run;
- a declared live provider without content-bound authorization is refused.

Run: `python -m pytest tests\test_v2_stage4c1_lifecycle.py -q -s`. The `-s` output
includes the measured synthetic pause/resume overhead; the numbers are fixture
timings, not a production performance claim. The existing Phase 7 restart test and
the full suite remain the regression boundary for V1 and accepted V2 behavior.

### 10.2 Stage 4C-1R remediation regressions

`tests/test_v2_stage4c1r_remediation.py` (23 tests) reproduces the independently
confirmed Stage 4C-1 defects against the production durable ledger and provider
boundary, on disposable synthetic databases (no live provider):

- `VRESP_TIMEOUT` and connection errors with no proven non-transmission become
  `uncertain`; they are not stored as retryable `failed` and are not re-sent on
  resume or by a second dispatch of the same request fingerprint;
- an exception after the dispatch intent becomes `uncertain`; a known malformed
  response stays a retryable failure with its real transport evidence;
- the final dispatch gate is deterministic: a pause that wins after the intent
  was prepared releases the reservation as `not_dispatched`, calls the provider
  zero times, and is retryable after an explicit resume; a second SQLite connection
  racing the gate is also proven to send nothing;
- release is request-scoped (one uncertain request is released, another remains
  uncertain), requires the exact fingerprint and a non-empty reason, records an
  atomic audit event, rolls back on audit failure, survives a real process death
  between the state update and the audit/commit, preserves the uncertainty in an
  append-only attempt history, and does not bypass live authorization;
- `cancel()` refuses a completed run, is idempotent on a cancelled run, and leaves
  committed results intact;
- cumulative request/cost accounting survives a reuse-only resume (a six-call run
  remains six calls and its measured cost, with the current invocation separated),
  and unavailable cost is exposed as unknown, never a fabricated zero;
- "Lokið" counts genuinely completed tasks only; cancelled work is separate;
  workload growth and retry counts are derived from persisted provider rows; the
  last successful provider response is not inferred from arbitrary activity;
- lifecycle 1.1.0 refuses a 1.0.0 reader/run, and an unclassified historical
  failed row is conservatively converted to `uncertain` instead of retried;
- a real bridge subprocess performs a reuse-only resume and its final envelope
  agrees with the durable cumulative counters.

Run: `python -m pytest tests\test_v2_stage4c1r_remediation.py -q`.

### 10.3 Stage 4C-1R2 attempt accounting and retry-budget regressions

`tests/test_v2_stage4c1r2_accounting.py` (23 tests) reproduces and fixes the four
independently reported Stage 4C-1R accounting defects on disposable synthetic
SQLite databases and scripted fake providers (no live provider, no production
data):

- **D-1 local refusal.** `VisionResponse.refused(...)` is a definitively unsent
  local refusal: `provider_called` is false, `external_requests` stays 0,
  `not_dispatched_attempts` is 1, no measured/tentative cost is reported,
  `provider_request_count()` stays 0, and the diagnostic reason remains in the
  attempt history. A live-shaped local refusal consumes no live request ceiling.
  A provider-side refusal received over the network (HTTP 403) remains a real
  external known failure.
- **D-2 release.** Releasing an uncertain request with a tentative `$0.01` cost
  keeps `measured_cost_usd` absent, keeps the tentative cost in
  `uncertain_cost_usd`, leaves `historical_uncertain_attempts` at 1, and clears only
  the *current* unresolved uncertain request count. A later retry adds its own cost
  evidence.
- **D-3 cumulative history.** A known malformed response followed by success keeps
  two external attempts and one historical failed attempt; a timeout released and
  followed by success keeps two external attempts, one historical uncertain attempt
  and one released decision. Confirmed-response attempts and completed logical
  requests are separately named.
- **D-4 retry budget.** Four `begin` → `abandon` cycles send nothing and leave
  `provider_failed_attempts_by_content == 0`. A known failure and a possible
  transmission then count; release does not erase them. The budget is checked at
  and near `MAX_CONTENT_ATTEMPTS`.
- Additional matrix coverage: HTTP 408/504, exception after intent, release then a
  second timeout, two uncertain requests with only one released, release without
  runtime authorization, pause/resume cycles that dispatch nothing, reuse-only
  cumulative cost/categories, a stopped run refusing a new attempt (`not_running`)
  until explicit resume, completed-run cancellation refusal, and a legacy row with
  no usable history reported as `history_limited`/`unclassified_attempts`.
- **Fresh process.** `tools/v2_stage4c1r2_accounting_reopen.py` reopens the same
  persistent SQLite file in a separate OS process and the production
  `provider_accounting()` projection reproduces the durable attempts, costs and
  categories.
- **Bridge/runtime envelope.** A real desktop bridge subprocess performs a first
  run and a reuse-only resume; the final JSON exposes the cumulative attempt
  categories, current request status, measured/tentative cost, invocation new-request
  count and reused-result count consistently with `provider_accounting`.

Run: `python -m pytest tests\test_v2_stage4c1r2_accounting.py -q`.

### 10.4 Stage 4C-1R2-F1 legacy provider attempt accounting regressions

`tests/test_v2_stage4c1r2f1_legacy_accounting.py` (18 tests) reproduces the one
remaining defect from the independent Stage 4C-1R2 PARTIAL review: a synthetic
`reclassified_legacy_unknown` marker caused the accounting projection to ignore a
pre-history legacy row's durable attempt counter. All tests use the production
durable ledger, retry-budget projection, runtime envelope and disposable synthetic
SQLite databases; no live provider or production data is used.

- **Core no-count-loss.** A legacy `failed` row with `attempts=5` and no history
  reports five external/unclassified attempts, `history_limited=true`, a retry
  budget of five and a request ceiling of five. A `begin_provider_attempt`
  reclassification without dispatch keeps all four totals unchanged, marks
  `history_legacy_rows=1`, keeps `history_incomplete_rows=0`, reports one current
  `uncertain` request, and keeps measured/tentative cost absent with five cost-unknown
  attempts. The same preservation is checked for counters 1, 2 and 5.
- **Release and later attempts.** An operator release keeps five external and five
  unclassified attempts plus one released decision. A separately recorded later
  committed response (production ledger, no provider send) yields six external
  attempts, one confirmed response, five unclassified, measured cost only for the
  later response and a budget of five (the success is not a failure). A later known
  failed response yields six external attempts, one known failure, five
  unclassified and a budget of six.
- **Completeness distinctions.** A complete two-failure history matching the counter
  is counted exactly twice, not four times. Truncated histories of 100 and 101
  entries with five extra durable attempts (105 and 106) report those totals with
  five conservative unclassified attempts. A non-truncated history of two entries
  with `attempts=5` is reported as `history_incomplete_rows` and reconciles the three
  missing attempts.
- **Local refusal and abandonment.** A production `not_dispatched` record is not
  external and consumes no budget; an ambiguous legacy counter with a proven refusal
  still reports zero external attempts. An abandoned pre-send reservation sends
  nothing and consumes no budget. Legacy unknown attempts never produce measured or
  tentative cost.
- **Fresh process, runtime and bridge.** The corrected six-attempt totals,
  `history_legacy_rows`, `history_limited`, measured cost and cost-unknown count are
  reproduced by `tools/v2_stage4c1r2_accounting_reopen.py` in a separate OS process.
  The runtime `aggregate_run_accounting` envelope carries the corrected projection,
  and the real desktop bridge subprocess exposes the `history_legacy_rows` field in
  both the raw `provider_accounting` object and the final JSON.

Run: `python -m pytest tests\test_v2_stage4c1r2f1_legacy_accounting.py -q`.

## 11. Phase 9 live-qualification corrective-action tests (offline)

Regressions for the defects the authorized live DeepSeek qualification measured
(0 admitted localized observations; 7 redundant whole-page retransmissions;
follow-ups 20→41). All are offline; the instrumented mock is a compliant model
double, never a live provider.

- `tests/test_v2_corrective_localized_contract.py` — the exact live failure (raw
  pixels far outside a small crop) is still rejected by the **real** validator; a
  *declared normalized* coordinate/box is mapped with the stated dimensions and
  validated; out-of-range values fail closed; no guessed rescale; legible crop
  resolution; bounded single-candidate binding. Fails against the pre-change code
  (the contract module and `LOCALIZED_CROP_DPI` did not exist).
- `tests/test_v2_corrective_fanout_and_reuse.py` — the same page image is
  dispatched once for two questions (`OUTCOME_REUSED_CONTENT`); distinct content is
  never conflated; an exhausted content identity is not retried; a weak reading is
  a mandatory inspection only when engineering-relevant.
- `tests/test_v2_corrective_integrated_localized.py` — end-to-end on a raster-only
  sheet: the live-style response admits no localized observation and stays
  partial; the corrected normalized response is trusted, resolves the subject and
  completes honestly.
- `tests/test_v2_corrective_model_dependent.py` — native-only misses the planted
  raster conflict; a validated localized reading supports the deterministic
  comparison; the control band and nearby labels are not confused; the PROPOSED
  requalification manifest is content-bound and current.
- `tests/test_v2_corrective_findings_durability.py` — findings are recomputed
  identically after a restart from canonical evidence.

Offline end-to-end rehearsal: `tests/_v2_phase9_rehearsal.py` now drives the
corrected normalized coordinate contract through the sanctioned entry point
(3 localized crops, 3 subjects resolved, unreadable sheet stays open, 0 new
dispatch on a repeat).

## 12. E-1 localized-dimension bridge tests (offline)

`tests/test_v2_corrective_e1_dimension_bridge.py` closes the one confirmed gap the
corrective action left: the V2 `dimension_consistency` specialist now consumes
correctly admitted, source-bound **localized** (model) dimension observations
through the canonical adapter (`skill_dimension.canonical_dimension_from_observation`,
`DIMENSION_ADAPTER_VERSION`). Covers:

- adapter admission (trusted/localized/source-bound/in-crop/element-bound/valid
  length unit) and fail-closed refusal (overview acquisition, quarantined status,
  stale source fingerprint, out-of-crop coordinate, missing coordinates, missing or
  non-grid element, combined/ambiguous text, non-length unit, drawing-number-like
  text with no binding);
- native↔localized comparison (conflict detected; matching control band equal;
  unrelated element, unrelated page and same-acquisition readings never compared);
- evidence authority: a conflict with a model-localized side is never a
  `verified_fact` (both-sides corroboration), while a native-only conflict still is;
  the dimension prerequisite prefers the native kind, so a native result is never
  relabelled `interpreted` because an unrelated model observation shares the page;
- end-to-end through the real parser/validator/materializer/skill (two passes:
  overview weak read → localized crop): the planted raster-only discrepancy is
  detected as `interpreted` with the correct refs; the matching control band,
  unrelated element binding and out-of-frame coordinates produce no finding;
  coverage stays partial with an open verification question; a further pass
  re-dispatches nothing and reproduces the same findings (idempotent replay).

All offline; the instrumented mock is a compliant model double, never a live
provider. The revised dimension-binding prompt contract
(`V2_REGION_READ_PROMPT_VERSION = "3.2.0"`) is proven **offline only** — it has not
yet been followed by real DeepSeek.

## 13. Visual-to-element binding tests (offline)

The targeted live qualification at revision `e663f5c` read the raster values
correctly (2/2) but produced **no element binding** (0/2): the values were isolated
numbers with no drawn geometry, and the adapter accepted a *declared* element.
`tests/test_v2_visual_element_binding.py` proves the correction over the realistic
geometry fixture (`tests/_v2_realistic_fixture.py`, drawn grid lines, dimension
lines, extension lines, arrowheads and bounding grid bubbles; native-readable
`native-a.pdf` vs raster-only `scan-b.pdf`, `GRID A-B` 9400 vs 9700, control
`GRID B-C` 5000, unrelated `GRID C-D`/detail/marker values):

- native text extraction cannot recover the raster value (0 text spans);
- the binding-supported planted discrepancy is detected through the **real**
  parser → validator → materializer → adapter → binding verifier → planner →
  `dimension_consistency` as an `interpreted` (AI-supported) candidate only;
- the matching control **is admitted and compared** (non-vacuous) and produces no
  finding — an empty findings list from both sides being rejected is not accepted;
- negatives: an isolated number with no located labels cannot manufacture a binding;
  a model returning an element inconsistent with the located labels is rejected
  (`binding_not_supported`); a value not bracketed by the claimed span's labels is
  rejected; an unrelated C-D value mis-bound to A-B is rejected;
- TP/FP/FN are measured over the prepared cases (TP=1, FP=0, FN=0);
- `bim_engine/v2_element_binding.py` unit semantics (bracketing, band, isolated
  number, order-independence);
- the fixture is byte-reproducible across **separate processes**, and the new
  PROPOSED binding manifest (`tools/v2_binding_manifest.py`) is current,
  unauthorized and content-bound;
- `bim_engine/v2_pipeline_diagnostics.py` distinguishes *reading* from *binding* on
  `V2DevReport`: a bounded result admits `comparison_ready_admitted == 1`; an
  unbounded result records `binding_rejected >= 1` with a reason.

`tests/test_phase9_question_coverage.py` and related suites continue to pass with
the advisory-policy change (`V2_QUESTION_COVERAGE_VERSION = "1.1.0"`): a
`model_requested_followup` is advisory (reported separately, not a mandatory
blocker), while `additional_evidence_required`, page-readability, subject and
relationship questions stay mandatory.

All offline; no live provider call is made or authorized.

## 14. Schema-alignment & evidence-aware escalation tests (offline)

The context-aware live DeepSeek requalification at revision `d2e3793` read the
engineering content correctly (4/4 dimensions, 6/6 grid labels, accurate
coordinates) but missed the `GRID A-B` `9400`-vs-`9700` discrepancy. The central
failure was application-side: (1) the model-facing schema advertised
`target_identifier` while the prompt/parser/adapter expected `element_identifier`,
and (2) `unverified_target_reference` suppressed the localized crop.
`tests/test_v2_live_schema_escalation.py` reproduces the recorded live shape
(overview `9700` with `target_identifier="GRID A-B"`, `element_identifier` absent,
`property="span_length"`, `unit="mm"`, `requires_further_inspection=true`,
classification `unverified_target_reference`; matching `GRID B-C = 5000`; unrelated
`2600` detail) and proves the corrected path through the **real** parser, coordinate
contract, validator, canonical materializer, E-1 adapter, binding verifier,
specialist planner and `dimension_consistency`:

- the live-shaped overview still justifies exactly one `GRID A-B` context crop and
  the planted discrepancy is detected as `interpreted` (AI-supported), never a
  verified fact, with human verification outstanding;
- the unrelated `2600` detail does not displace the engineering question and never
  binds;
- the matching `GRID B-C` control **is admitted and compared** (non-vacuous) and is
  not flagged;
- the actual live field usage on a *localized* reading (`target_identifier` only) is
  not auto-accepted: the frozen validator classifies it `unverified_target_reference`
  and it is refused at the trust gate (`reading_not_trusted`) — the correct
  fail-closed outcome, not acceptance;
- `target_identifier` (a cross-drawing reference) is never read as the measured
  element, under any status: the adapter refuses a grid span carried only there
  (`element_not_a_grid_span`), so a proposed reference never masquerades as fact;
- a provider-disabled replay dispatches nothing and reproduces equivalent findings;
- the rendered prompt advertises `element_identifier`/`target_identifier` and does not
  leak the fixture's `GRID A-B` example; the proposed manifest
  (`tools/v2_schema_escalation_manifest.py`) is current, unauthorized and
  content-bound.

The frozen Phase 5H artifacts remain unmodified (`tests/test_phase5i_frozen_artifacts.py`).

## 15. Source-grounded relationship reconciliation tests (offline)

The last completed live DeepSeek requalification at revision `0143be9` read the
raster `GRID A-B` value (`9700`) and located both bounding labels `A`/`B` correctly,
but declared the span as `GRID 1 - B` (mixing the section-marker numeral `1` with
axis `A`), so the adapter refused it and the planted `9400`-vs-`9700` discrepancy
was missed. `tests/test_v2_relationship_reconciliation.py` proves the correction:

- `v2_element_binding` declaration classification (`recognised`/`inconsistent`/
  `absent`/`not_a_grid_span`) and pure reconstruction semantics: the unique
  immediate same-family bracket is admitted; ambiguity (two families, two bands),
  missing geometry, a lone label, an out-of-band value and non-finite coordinates
  all fail closed; reconstruction is order-independent;
- the adapter reconstructs the live `GRID 1 - B` shape to `GRID A-B`
  (`basis=reconstructed`) as an AI-supported candidate, keeps a declared+verified
  binding distinct (`basis=declared_verified`), and still fails closed on a
  recognised-but-wrong declaration, a `target_identifier`-only reading and a
  non-grid label;
- a **deterministic synthetic control harness** scores 16 scenarios and reports
  true positives, false positives, false negatives and unresolved relationships
  **separately** (FP=0, FN=0; genuine ambiguities stay unresolved), with ground
  truth that never enters the request/parser/verifier;
- end-to-end through the real DEV runtime: the live shape reaches
  `dimension_consistency` and surfaces the planted discrepancy as `interpreted`
  (never `verified`), the diagnostics distinguish it (`binding_reconstructed == 1`),
  the correctly-declared `GRID B-C` control is admitted/compared and not flagged,
  and a provider-disabled replay dispatches nothing and reproduces the finding;
- the rendered prompt and the advertised schema both state the same-family axis
  rule (and neither leaks the fixture answer); the proposed relationship manifest
  (`tools/v2_relationship_manifest.py`) is current, unauthorized and content-bound.

The full applicable Python (1505 passed, 6 skipped), Rust and desktop suites pass.
No live provider call is made or authorized; the frozen Phase 5H artifacts remain
unmodified.

## 16. GUI V2 acceptance: genuine relationship evidence + honest completion (offline)

The first installed DEV GUI acceptance failed because the accepted synthetic
fixture's native/raster relationship was **injected** by a helper after indexing;
the normal `index` stage (`reconcile`) rebuilt the graph from stored evidence and
removed it, so `candidate_pairs()` was empty, no comparison ran, and the run still
read as `engineering_complete=true`.

`tests/_v2_gui_acceptance_fixture.py` replaces that with genuine evidence: the
native sheet prints a real callout to the raster sheet's drawing number, and the
raster file is named with that number so the engine resolves the reference to its
identity. Nothing is injected. `tests/test_v2_gui_acceptance.py` (8) drives the real
bridge child process through the `index` → `detect` → V2 `visual` sequence over a
DEV-gated synthetic root:

- the printed callout (`callout_target`, `resolved_unique`) yields a
  `drawing_references_drawing` edge, and the pair **survives** a forced re-`index`;
- the run yields exactly one `interpreted` GRID A-B `9400`/`9700` finding that
  persists once, and the GRID B-C `5000/5000` control is admitted/compared and
  produces no finding;
- a replay re-dispatches nothing and stores no duplicate; no live request is made
  (`live_requests == 0`, `provider_live is False`) — only the DEV offline fixture;
- the **empty-candidate-pair** scenario (the original failure) is reported
  `engineering_complete=false` / `partial_coverage=true` with the mandatory
  `required_comparison_not_performed` question, observable through the review
  contract and the PDF report model; and
- independent, natively-readable drawings with no cross-references are **not**
  flagged incomplete (the rule is deliberately narrow).

The accepted Gate B fixture (`tests/_v2_realistic_fixture.py`) and its evidence are
unchanged. The full applicable Python suite passes; no live provider call is made
or authorized.

## 17. Live V2 desktop integration (offline, no network)

`tests/test_v2_live_desktop.py` (27) exercises the **live** V2 path — an explicit,
content-bound consent (`BIM_V2_LIVE_CONSENT`) that admits the *existing* provider
boundary — through the **real bridge child process**, with a DEV-only
`--live-provider module:attr` seam in place of the shipped DeepSeek provider. **No
network request is made, and a mocked live dispatch is not a live-provider
verification**; the shipped DeepSeek provider build is exercised only for
credential fail-closed behaviour.

- consent document validation: absent consent is inert; a declared-but-malformed
  consent fails closed (wrong kind/version/provider/model, empty/invalid source
  set, non-positive or non-integer ceiling, impossible scope); the default is
  `max_requests=None` (no arbitrary cap); `max_requests=0/negative` is refused;
- source-binding is enforced **at the backend provider boundary**: an authorization
  bound to a different source set raises before any dispatch and the provider's
  `analyze` is never called;
- the full route surfaces exactly one `interpreted` GRID A-B `9400/9700` finding
  (persisted once, `binding_reconstructed == 1`, `provider_live is True`,
  `live_requests >= 1`), and the GRID B-C control yields no finding;
- the review contract exposes the durable `provider_authorization` provenance
  (no fixture), the whole-run measured `provider_usage` (`aggregate_run_accounting`
  over **every** executed pass), the provider-reported `measured_cost_usd` and the
  conservative `estimated_cost_usd`;
- no consent, a wrong source set, and a consent combined with an offline fixture
  each fail closed (`v2_dev_refused`) — there is no silent fallback;
- an explicit ceiling is enforced **cumulatively over the run** (the localized
  pass is left unresolved, honestly partial, `provider_request_count() <= 1`);
- replay inserts no duplicate finding, performs no new external request (durable
  reuse precedes dispatch) and keeps the live provenance durable;
- the V1 route and the no-DEV-gate route are unchanged, and the credential never
  appears in stdout/stderr.

The live path remains DEV-gated and synthetic-root constrained; the first
authorized live test is therefore synthetic. Lifting that constraint for real
documents is a separate, explicitly authorized change.

## 18. DEV real-project V2 trial (offline, no network)

`tests/test_v2_real_project_trial.py` (15) pins the one narrow relaxation that lets
the **normal DEV application data root** work for a single explicitly authorized
project (Phase 16, `PHASE16_DEV_REAL_PROJECT_TRIAL_REPORT.md`), through the **real
bridge child process** with a declared-live, network-free provider. **No provider
call and no production data are used.**

- `authorize_live_data_dir` unit matrix: a bound consent admits the DEV-root data
  directory (and a subdirectory); the installed release root is refused even when
  the consent names it; an unbound or mismatched consent (and `None`) admit nothing;
  `V2LiveConsent` parses/validates an absolute `data_root` (a relative one is
  refused) and `permits_data_dir` contains the run target;
- the full route admits a **non-synthetic** DEV root with a bound consent, surfaces
  exactly one `interpreted` GRID A-B conflict and persists it into the review
  contract, while the GRID B-C control yields no finding;
- an unbound consent, a mismatched root and a release-root data root are each
  refused (`v2_dev_refused`); an offline fixture against a non-synthetic root stays
  refused (synthetic-only);
- a historical V1 run cannot be resumed as V2 (`analysis_mode_refused`); without
  `BIM_V2_DEV=1` the route is refused; and the previous synthetic route still works.

The trial remains development-only and is proven **offline only**; a live
real-document run is a separate, explicitly authorized deployment.

**Production V2 runtime (0.6.13).** `tests/test_v2_production_runtime.py` (4) pins
the production boundaries: the runtime is inert without `BIM_V2_PRODUCTION=1`;
only the canonical release root is admitted and the DEV/portable roots are refused;
a live consent must bind the exact project directory; and a valid consent document
is admitted in production but refused when neither runtime flag is set. Rust tests
pin that the release bridge sets `BIM_V2_PRODUCTION=1` and removes the DEV fixture
seams, and that consent grant/read require the available runtime. The frontend
layout contract pins that the installed release runs V2 automatically, presents one
full-review scope, and selects live AI from the recorded consent (with an explicit
native-only disclosure when no consent exists).

## 19. Two-pass live usage accounting and grounded escalation (offline)

`tests/test_v2_live_usage_accounting.py` (11) proves that the run summary, the review
contract and the durable ledger agree over **every** executed pass, not the final
pass alone (the second real run made five overview requests and reported zero because
its escalation pass only reused them). It covers: new requests in pass one + durable
reuse in pass two; new requests in both passes; a failed/incomplete second pass; a
fully reused run with zero new paid requests; and measured (`measured_cost_usd`) vs
conservative (`estimated_cost_usd`) cost reporting. The end-to-end cases run the real
runtime and the normal bridge route with a live-shaped, network-free provider and
assert `provider_request_count()` agreement; no network request is made.

`tests/test_v2_localized_escalation_grounding.py` (6) pins the localized-escalation
decision offline: a genuinely located unresolved measurement produces exactly one
authorized, source-grounded crop whose observation is persisted with the source
page/region identity preserved; an ungroundable ambiguity (annotations that chain
wider than one bounded crop) invents no crop location; an unauthorized whole-page
read is refused rather than widened; overview and crop request identities are
distinct; and a grounded crop is dispatched once, then durably reused. This is the
offline explanation for the second run's five whole-page reads and no new crop
(a correct refusal, not a deduplication defect); no production planning code changed.

`tests/test_report_export_honesty.py` (6) additionally guards the corrections found
by independent review of `ac4cbb0`: a long fallback scope label stays inside the
cover's right margin, and the GUI unreviewed-bucket wording is provenance-neutral
(`gervigreind eða vélræn`).

## V2 real cross-drawing comparison acceptance

The comparison path is proven at three levels:

- `tests/test_v2_comparison_pipeline.py` - production planner -> executor ->
  persistence -> review contract on disposable synthetic pages. It asserts that a
  shared tagged level plans exactly one relationship requirement, an equal and a
  conflicting level persist as `comparable_equal` / `comparable_different`, a
  different datum is refused (no conflict finding), an unrelated pair is refused,
  an unlocated/unbound AI reading is not comparison-ready, and replay inserts
  nothing. It also asserts the workspace projection carries raw/normalised values,
  unit, the canonical evidence sides with page/point coordinates, and that the PDF
  report emits the same values with units and source/target coordinates (all
  enumerated, with an explicit total). A deterministic-only run is additionally
  pinned: `v2_visual_run_id` stays `null`, while
  `comparison_materialization_run_id`,
  `comparison_materialization_run_ids` and
  `analysis_mode.v2.comparison_run_id(s)` name the comparison container(s),
  `comparison_materialization_deterministic` is true, and the contract states
  that no external AI visual read is implied. A mixed run whose primary
  container is canonical AI and which also holds a deterministic container is
  also pinned: the deterministic subset is named explicitly and the note claims
  no provider read only for that subset. A legacy V1 model comparison is
  asserted to leave all of those V2-only fields empty and to produce no
  deterministic note.
- `tests/test_v2_run_lifecycle_questions.py` - `planned -> running -> terminal`
  lifecycle, truthfulness of `insufficient`, and retrieval of all 342 questions
  from the durable ledger.
- `tests/test_v2_runtime_lifecycle_integration.py` - a real two-pass V2 runtime
  finalizes the run and the review contract reads the full question set.
- `tools/v2_real_comparison_acceptance.py` - **read-only real-source acceptance**.
  It copies the recorded 116-drawing acceptance database to a disposable
  directory, hashes the source before/after, runs the canonical
  planner/executor/persistence/review chain, and asserts genuine
  `+41.10_TS.10` equalities, the concrete-cover family, the native
  `Steypuhulur:` heading on every admitted cover page, zero fabricated `GRID`
  observations and idempotent replay. It also persists the complete question
  ledger. `--copy-to <path>` keeps the disposable database for GUI
  acceptance; it refuses a destination inside an installed/portable data root
  and refuses to overwrite an existing file without `--force`. Run as:

  ```powershell
  cd bim_review_engine
  python -m tools.v2_real_comparison_acceptance --out <result.json> --copy-to <disposable.sqlite3>
  ```

  No provider is contacted and the recorded run is never resumed or rewritten.
  The harness also fails closed unless it observes the concrete-cover family
  (426 native observations, 265 equal records over 50 pairs), the preserved 59
  level records, every admitted cover page carrying the native `Steypuhulur:`
  heading, zero fabricated `GRID` observations, native-only source/target
  provenance, and the 60/60/0/0/241 planned/compared/refused/unexamined/not-eligible
  pair coverage. The normal Results view consumes the same contract: **324** stored comparisons
  over **60** eligible pairs with 301/60/241 pair coverage (59 tagged-level
  equalities including six `TS.10`, plus 265 concrete-cover equalities over 50
  pairs), no equality presented as a defect, no supported real difference, 426
  located native cover observations, no fabricated `GRID` observation, and the
  complete question ledger retained in the contract. On the canonical database
  the corrected planner retains **333** questions (182 mandatory / 151 advisory):
  151 model-requested follow-ups, 31 low-trust observations, 81 reference
  resolutions and 70 `dimensions_not_comparable` pages. A *fresh* offline run
  that deliberately seeds no historical provider observations produces **151**
  mandatory questions (81 reference resolutions and 70
  `dimensions_not_comparable`; no advisory follow-ups), while preserving the
  same 324 comparisons over 60 pairs. The earlier **268**-question figure is
  superseded: it suppressed 65 mandatory page questions because a concrete-cover
  specification note had been counted as resolving ordinary dimension
  annotations. Only **9** of the original 79 `dimensions_not_comparable`
  questions are legitimately removed (pages with a genuinely comparable
  non-cover native reading); 65 cover-only pages retain the question. A cover
  note also no longer removes a page from the V1 model fallback. The PDF report
  shows the element class and `concrete_cover` (not just the raw note) for every
  cover comparison. V1 projects (no recorded V2 mode) continue to use the
  legacy comparison-stage derivation.

## 20. Stage 1 offline OCR foundation (isolated, feature-flagged OFF)

Stage 1 introduces OCR infrastructure but **does not run OCR in the default
pipeline**. The standard suite exercises policy, storage and failure contracts
with no OCR runtime; real-model tests skip when RapidOCR is absent. The isolated
OCR environment runs all of them.

### 20.1 Standard suite (no OCR runtime installed)

```powershell
cd bim_review_engine
python -m pytest tests -q
```

The new files are:

- `tests/test_ocr_policy.py` — native sufficiency (character count alone is not
  proof), region-first planning, image-dominant/raster-only handling, tiled
  fallback, rotated-text candidates, low contrast, bounded ambiguity hypotheses
  for `0/O`, `1/I`, `5/S`, `2/Z`, `8/B`, `6/G`, and serialization.
- `tests/test_ocr_engine.py` — pinned manifest/hash verification, missing and
  corrupt model failure, wrong engine/hash failure, path traversal rejection,
  pixel→PDF mapping, 0/90/180/270 round-trip, session reuse, pre-rotated box
  mapping, empty-result warning, pixel budget, cleanup/reinitialization, feature
  flag default OFF, and real offline OCR (skipped without RapidOCR).
- `tests/test_ocr_storage.py` — v14 tables, cache-key stability and every
  invalidation input, cache hit/miss, result-hash corruption, idempotent saves,
  blank-result unread semantics, successful-read/engineering-not-evaluated
  separation, restart cache reuse, interrupted-work recovery, no duplicate
  observations, shared `SourceRef` projection, and hypothesis persistence.
- `tests/test_ocr_qualification.py` — production-path refusal, synthetic ground
  truth, reported failure on missing models, proof that default V1/V2 modules do
  not import OCR, and the full real-model qualification flow.
- `tests/test_migration.py` — v13→v14 additive migration and historical-row
  preservation.

Expected in the standard environment (current run): **52 passed, 4 skipped** for
the four OCR test files; including the v14 migration test, **72 passed, 4
skipped**. The four skips are the real-model tests. The established
architecture-gate suites remain **44 passed** (extraction, indexing, profiles,
references, reconcile, drawing_identity) and **36 passed** (DeepSeek integration,
vision providers).

### 20.2 Isolated OCR environment (full real-model proof)

```powershell
cd bim_review_engine
python -m venv .venv-ocr
.venv-ocr\Scripts\python -m pip install -r requirements-ocr.txt pytest
.venv-ocr\Scripts\python -m pytest tests\test_ocr_policy.py tests\test_ocr_engine.py tests\test_ocr_storage.py tests\test_ocr_qualification.py -q
```

This runs the real RapidOCR/ONNX tests, including:

- a fixed synthetic title-block crop with long drawing ID, revision, short IDs,
  English labels and an Icelandic label;
- a 90°-rotated crop mapped back into the PDF clip;
- Python sockets and RapidOCR's downloader blocked during OCR (test-only guard),
  proving no model download or cloud call;
- the full synthetic qualification flow, including cache reuse and interrupted
  recovery.

Current isolated result: **56 passed** (the four real-model tests replace the
skips).

### 20.3 Synthetic qualification measurements

```powershell
.venv-ocr\Scripts\python -m bim_engine.ocr_qualification --workdir $env:TEMP\ocr-stage1 --json
```

The report includes model hashes, policy plan, OCR lines/confidence/bbox,
provenance, cache hit/miss, read completeness, cold/warm/cache timings, peak RSS,
thread limits, cleanup and interrupted-run recovery. Stage 1 measured on the
development machine (synthetic crop, 1400×520 px):

| Measurement | Result |
|---|---:|
| Cold engine initialization | 1,994.2 ms |
| First OCR after cold init | 4,187.6 ms |
| Warm OCR (same session) | 3,423.6 ms |
| Cache lookup | 0.47 ms |
| Observed process RSS | 194.8 MB |
| ONNX intra-op / inter-op threads | 4 / 1 |
| Bundled model weights | 30.3 MB |

These numbers are environment-specific and **not** a production-performance or
installer-size claim.

### 20.4 Explicit non-claims

- No OCR runs in the default `grunn`/`heild` or V2 path.
- No OCR payload exists in the frozen sidecar or any installer.
- Stage 1 itself adds no native/OCR fusion, fact promotion or coverage-gated
  detection. Stage 3 adds experimental fusion behind two default-OFF flags (§23).
- No live provider call was made.
- The actual 44-drawing corpus was not used; the 44-drawing failure is not
  claimed resolved.
- Installed OCR support on a clean Windows machine is **not verified**.

## 21. Product-neutral analysis UI copy (Stage 1)

The UI copy/presentation update is verified without live provider calls or
production project data.

```powershell
cd desktop
npm run typecheck
npm run test:analysis
npm run test:analysis-copy
npm run test:layout
npm run test:localization
npm run test:state
```

### 21.1 States covered

| State | Expected presentation |
|---|---|
| No API key, no consent | `callout info`: optional AI is not active; offline analysis remains available; "Enginn API-lykill er stilltur…" hint. |
| API key configured, no consent | `callout info`: optional AI is not active; key-configured/no-consent hint. |
| Consent stale after content change | Warning + reconfirm control in the consent block (an actual blocker for AI use). |
| Valid content-bound consent | Consent badge + "Gervigreindaraðstoð er virk…" status. |
| Offline analysis selected/running | Offline availability remains stated; existing run/progress status is unchanged. |
| Optional AI unavailable/skipped | Informational, not an error; the run continues locally. |
| Existing completed analysis | Results view and resume path unchanged. |

### 21.2 Copy and consent invariants

- Ordinary analysis labels do not contain "DeepSeek", "V1" or "V2".
- DeepSeek remains in Settings (`settings.ai.provider.deepseek`, API-key
  management) and in the detailed live/cloud/wizard consent text.
- Consent text still identifies the receiving provider and the image/crop data
  categories; API key alone is never consent.
- Consent commands and `provider: "deepseek"` dispatch are unchanged.
- Start and resume controls still call `startFullReview(false)` /
  `startFullReview(true)`.
- No OCR is advertised; Stage 1 OCR remains feature-flagged OFF and uninstalled.

### 21.3 Deferred

Dynamic per-capability UI state derived from a versioned engine capability
contract is deferred to the later UI integration stage. It is not simulated with
marketing copy in Stage 1. OCR-specific status, title-block/identifier coverage
and universal-completeness claims are not advertised.

## 22. Stage 2 adaptive native generalisation

Stage 2 tests are native-only and isolated: synthetic PDFs are generated in a
temporary directory, no real drawing/project data is used and no provider is
called. OCR remains feature-flagged OFF; the native suite never invokes it.

### 22.1 Commands

```powershell
cd bim_review_engine
python -m pytest tests\test_native_generalization.py -q
python -m pytest tests -q
```

The full suite on the Stage 2 working tree: **1950 passed, 10 skipped**. The ten
skips are the pre-existing real-model/qualification skips. The Stage 1 OCR tests
remain part of this suite and still prove the default pipeline does not import or
invoke OCR.

### 22.2 Ground truth and fixtures

`tests/_stage2_pdfgen.py` builds synthetic native PDFs for:

1. SLN21/Tekla title block;
2. English title block in the right margin;
3. Icelandic alternative field order;
4. unlabeled structured right-side title block;
5. A3 portrait;
6. A2 landscape;
7. short `A-101`;
8. short `S-201` / `S-202`;
9. long `PRJ-2026-STR-DWG-1042`;
10. rotated native text (0/90/180/270 mixed);
11. missing project title but valid drawing number;
12. competing title-block candidates;
13. an unrelated detail reference;
14. two visually similar but distinct identifiers (`A-101` / `A-102`);
15. a clean drawing.

`tests/test_native_generalization.py` declares the expected identifier,
revision and scale before exercising the implementation. It measures exact-match
precision/recall, revision accuracy, title-block discovery recall, ambiguity and
a conservative time/memory envelope. It also asserts:

- body-only text/dimensions/dates do not become a sheet identity;
- a detail reference is retained as evidence but not promoted to identity;
- short body references require a cue, callout or collection membership;
- `get_profile("auto")` is general-purpose, while genuine Icelandic/Tekla labels
  still select `tekla_is`;
- all four reading directions group correctly and never merge across
  orientations;
- competing unlabeled long identifiers produce explicit ambiguity;
- short identities/references survive the production indexing/reconciliation
  path and resolve through collection hints;
- a missing project title does not suppress a valid drawing identity;
- the native path does not invoke OCR.

### 22.3 Compatibility

The established Tekla/SLN21 tests, provider-mock tests and Stage 1 OCR tests are
part of the same full-suite run. `INDEX_RULE_VERSION` 2.6.0 invalidates older
index rows by design. No schema migration, installed-data change or installer
rebuild is part of Stage 2.

### 22.4 Non-claims

- The real 44-drawing collection was not available and is not claimed fixed.
- Stage 2 itself adds no native/OCR fusion; Stage 3 adds it experimentally
  behind two default-OFF flags (§23).
- No cross-drawing graph/rule redesign is included.
- No installed-GUI or installer acceptance was performed for Stage 2.

## 23. Stage 3 native/OCR fusion (experimental, default OFF)

Stage 3 tests are isolated from production data and providers. The deterministic
orchestration tests use a fake OCR engine to prove plumbing, cache, failure,
cancellation and coverage semantics. Real local OCR acceptance uses RapidOCR,
ONNX Runtime and the pinned models with Python network access blocked.

### 23.1 Deterministic suite (no OCR runtime)

```powershell
cd bim_review_engine
python -m pytest tests\test_ocr_fusion.py tests\test_ocr_integration.py tests\test_ocr_policy.py tests\test_ocr_remediation.py -q
python -m pytest tests -q
```

Final Stage 3 + narrow-closure result: **2,049 passed, 12 skipped** in the
standard environment (949.51 s). The skips are the pre-existing
real-model/qualification skips, the module-level real-OCR file, and one
platform-specific symlink test; the Windows junction variant passes.

What the new tests prove:

- agreement produces one canonical run linked to native + OCR observations;
- an OCR-only region reaches the existing Stage 2 label-field parser;
- native/OCR disagreement retains both observations and never replaces native;
- overlapping-tile duplicates and truncated tile fragments are suppressed;
- quarter-turn OCR coordinates and reading direction survive projection;
- ambiguous `0/O`/`1/I` variants are retained and collection-matched only where
  supported;
- OCR-only references enter the existing reference pipeline; duplicate references
  are suppressed with native priority; a duplicate identifier does not create a
  second identity;
- raster-only OCR, unread raster truthfulness, mixed scanned title block,
  scanned reference, cache reuse (0 new inferences on the second pass), OCR
  failure, region cancellation, run-level cancellation and flag-OFF behavior;
- a complete native ambiguous title block does **not** trigger OCR; a sparse
  ambiguous native token requests targeted verification.

### 23.2 Real local OCR acceptance

```powershell
cd bim_review_engine
.venv-ocr\Scripts\python -m pytest tests\test_ocr_stage3_real.py -q
```

Result on the development machine after narrow closure: **23 passed in
802.38 s**. Fixtures:
raster A3/A1/A0, mixed scanned title block, rotated raster 90/180/270, skew 5°,
mixed native/rotated scanned title block, rotated reference, independently
computed bbox/evidence crop, native title block + scanned reference, in-collection
reference resolution, long identifier, Icelandic labels, ambiguous `0/O`, blank
raster, native-dense (no OCR), a real competing title-block value, and a real
success→failed current-pass identity check.

Ground truth is declared independently in `tests/_stage3_real_fixtures.py`
before the production path is exercised. The 9 single-identity fixtures were all
correct; the blank fixture produced no identity; the ambiguous fixture preserved
both plausible variants without inventing a target. Absent references stayed
unresolved; a second page in the run resolved uniquely.

### 23.3 Measured performance (synthetic, one worker)

| Case (real OCR, synthetic) | Cold | Warm (cache) | Identity | Coverage |
|---|---:|---:|---|---|
| Raster 90° | 54.6 s | 0.06 s / 0 inferences | `A-101` | partially analyzed |
| Raster 180° | 51.1 s | 0.06 s / 0 inferences | `A-101` | partially analyzed |
| Raster 270° | 51.3 s | 0.05 s / 0 inferences | `A-101` | partially analyzed |
| Raster skew 5° | 37.0 s | 0.05 s / 0 inferences | `A-101` | partially analyzed |
| Mixed native + rotated 90° | 10.7 s | 0.05 s / 0 inferences | `A-101` | fully analyzed |
| Rotated reference | 57.3 s | 0.06 s / 0 inferences | none (truthful) | partially analyzed |

Observed process peak RSS: **633.2 MB**. Candidate enumeration (5,000 native ×
5,000 zero-overlap OCR runs) fell from **45.96 s** with the old global fallback
to **0.048 s** with the bbox grid (968×). Full fusion over 3,000 × 3,000 runs is
**2.2–4.0 s** (grouping/dedupe included). The benchmark tool is
`tools/benchmark_stage3_remediation.py`. These are development-machine synthetic
measurements, not production accuracy, installer-size or performance claims.

These are development-machine synthetic measurements, not production accuracy,
installer-size or performance claims.

### 23.4A Offline Core 1 normal-path integration (2026-10-25)

```powershell
cd bim_review_engine
.venv-ocr\Scripts\python -m pytest tests\test_offline_core1.py tests\test_offline_core1_fixture.py -q
.venv-ocr\Scripts\python -m pytest tests\test_offline_core1_real.py -q
```

`test_offline_core1.py` proves the conservative admission policy, provenance,
coverage downgrade parity and the native-sufficient no-OCR rule.
`test_offline_core1_fixture.py` runs a documented 12-page synthetic collection
through the real `IndexingController.index_run` entry point with a deterministic
per-page OCR engine. `test_offline_core1_real.py` performs real pinned-model
inference through the same entry point and requires an OCR-derived numeric
annotation with engine/model/render provenance.

Measured on this development machine (2026-10-25):

| Evidence | Result |
|---|---|
| Offline Core 1 focused suite (3 files, real model included) | 12 passed in 45.92 s |
| 12-page fixture cold | 3.5 s, 115 fake-engine OCR calls |
| 12-page fixture warm re-index | 0.42 s, 0 new inference calls |
| 12-page coverage | 12/12 pages evaluated; 8 required OCR; 3 advisory OCR annotations; aggregate `partially_analyzed` |
| Real pinned-model numeric annotation | passed in 17.9 s (200 dpi synthetic raster, Python network blocked) |
| Native-sufficient pages | zero OCR calls |
| Low-confidence numeric OCR | refused and counted; no annotation |

The fixture is not a rotated/skew corpus, not a V2 comparison benchmark and not a
116/200/500-drawing qualification. It records the OCR-only limitations rather
than claiming full engineering comprehension.

### 23.4B Offline Core 1R OCR-to-engineering integration (2026-10-25)

```powershell
cd bim_review_engine
python -m pytest tests\test_offline_core1r.py tests\test_offline_core1_fixture.py -q
.venv-ocr\Scripts\python -m pytest tests\test_offline_core1_real.py -q
```

`tests/_offline_core1r_fixture.py` builds a real PDF whose width number exists
**only** as raster text while the element mark, closed footprint, leader,
extension ticks, scale, printed-mm declaration and column-class note remain
native. `tests/test_offline_core1r.py` asserts:

- the matching pair produces two equal comparisons (one OCR-assisted) and **no
  finding**;
- the contradictory pair produces exactly one OCR-assisted advisory finding
  (plus the separate native depth finding) with
  `pipeline=v1_ocr_assisted`, `evidence_class=ocr_geometry_corroborated`,
  `evidence_authority=ocr_corroborated_candidate` and full OCR provenance;
- a 0.99-confidence OCR number with no footprint/leader/ticks produces no chain,
  no comparison and no finding, and its annotation stays Level A/B advisory;
- a native/OCR conflict alternative is not promoted to a chain candidate;
- a rotated or diagonal OCR span cannot form an orthogonal chain;
- the V2/native adapter excludes the OCR chain by default;
- detection re-runs are idempotent and preserve an `accepted` human review;
- the review contract and PDF report carry the OCR provenance;
- no model provider factory is called.

`tests/test_offline_core1_fixture.py` additionally reconciles the 12-page OCR
region disposition: **28 required regions = 9 text reads + 19
content-bearing no-text regions (`content_no_text`), 0
`inspected_no_text`, 0 `not_inspected`, 0 `ocr_failed`, 0 pending/running**. The
19 no-text regions are the deterministic fixture engine's configured-output
limit: they were inspected and visibly contain content, but OCR recognized no
text. They are not confidently blank regions and not silently dropped work.

`tests/test_offline_core1_real.py` adds a real pinned-model pair through the
normal extract/index/detect path: cold **~1.5–2.1 s** (after model init), warm
re-index **~0.10–0.15 s** with **0** new inferences (a refusing engine proves cache
reuse), one real OCR-assisted advisory finding, network blocked and no provider
constructed.

Full suite on this working tree: **2242 passed, 13 skipped in 1146.45 s**.
Real OCR file: **2 passed in 21.5–22.3 s**. The skipped tests are the pre-existing
real-model/qualification skips in the base environment.

### 23.4C Offline Core 1R-C correction proofs (2026-10-25)

```powershell
cd bim_review_engine
python -m pytest tests\test_offline_core1r.py tests\test_offline_core1_fixture.py -q
cd ..
.venv-ocr\Scripts\python -m pytest bim_review_engine\tests\test_offline_core1_real.py -q
```

The 1R-C tests add explicit adversarial controls:

- **D-1 candidate boundary.** `comparison_candidate_spans` accepts only a bare
  supported dimension number; `S2`, `5000 mm`, a class note, a scale and
  title-block/notes-role text are refused. A direct detector test supplies an
  OCR `S2` at the native mark bbox with native geometry and asserts **no chain**;
  a native-mark control admits width/depth.
- **D-1 context boundary.** OCR-only unit and class notes leave the chain
  quarantined; an OCR-only scale quarantines an otherwise native chain and
  persists `component_provenance.scale=ocr` and
  `comparison_context_origin=ocr`. Isolated controls prove that an OCR-only
  `5000 mm` cannot replace a missing native unit (`unit_declaration=ocr`,
  `unit_basis=unverified_unit`), an OCR-only class note cannot replace a missing
  native note (`element_class_note=ocr`), a missing scale produces no chain, and a
  contradictory `1:100` scale fails drawn-size agreement. The hybrid integration
  removes the native `S2`, supplies OCR `S2` + OCR width `550`, and asserts no
  chain, no V2 observation, no finding, while OCR observations and the advisory
  width annotation remain inspectable.
- **D-2 attribution.** The OCR-assisted finding projects as producer
  `v1_ocr_assisted`, origin `v1_ocr_assisted_comparison`, provenance class
  `deterministic_ocr_corroborated`, not stale; the native finding remains
  `v1_native`/`deterministic_native`. An accepted review survives a detection
  rerun with the same fingerprint. The PDF label contains `OCR-studningur` and
  no V2 label.
- **D-3 Level C.** A corroborated annotation with no chain is Level B/not
  admitted; the same annotation with an admitted chain is Level C/admitted.
- **D-4 cache/failure.** The real pinned-model warm test reuses the exact cold
  engine manifest identity and a refusing `recognize` proves **zero** inference,
  then a fresh detection pass consumes the recovered OCR chain and keeps the
  finding current. A forced cache-miss failure records `ocr_failed` region state,
  `ocr_execution_status=limited`, a partial page and no current OCR comparison;
  the old accepted finding is stale, not false success.
- **D-5 terminology.** The fixture asserts 9 `text_present`, 19
  `content_no_text`, 0 `inspected_no_text`, 0 `not_inspected`, 0 `ocr_failed`.

Focused 1R-C suite: **20 passed in 7.91 s**. Full Python suite after the added
controls: **2252 passed, 13 skipped in 1013.07 s**. Real pinned-model file:
**2 passed in 22.90 s**.

### 23.4D Offline Core 1R-D legacy-evidence reuse proofs (2026-10-25)

```powershell
cd bim_review_engine
python -m pytest tests\test_offline_core1rd.py -q
```

`tests/test_offline_core1rd.py` (6 tests) starts from a **persisted legacy
record**, not an empty database, and reopens the SQLite file as a fresh process
would:

- a chain whose OCR-supplied `S2` identity was persisted as native, without
  `evidence_admission_version`/`component_provenance`, plus a derived visual
  finding and an accepted review;
- the old chain is refused by V1 and V2 `include_ocr=False`, comparison returns
  `deferred_evidence_incompatible`, the finding is stale/not in
  `confirmed_current`, the PDF puts it in the stale bucket, and the accepted
  review/note survive;
- `index_run(limit=0)` simulates interruption after invalidation; the page stays
  pending and no partial chain is current. Resume completes, performs **zero**
  additional OCR inferences, produces no unsupported finding/duplicate and keeps
  the historical review stale;
- removing `ocr_engineering_version` from a real OCR annotation makes that page
  require revalidation; a warm re-index restores the current marker with zero
  inference;
- a valid current OCR-assisted pair stays current (admission version,
  provenance, finding producer `v1_ocr_assisted`) and a native-only pair is not
  re-processed (`indexed_now=0`, no OCR call);
- with OCR disabled, re-indexing cannot promote the legacy OCR chain to native;
  the legacy finding stays stale;
- a version/provenance unit control refuses a missing/older admission version,
  a partial provenance record and a native claim with an OCR component.

A read-only baseline `b50d9ab` direct-detector probe with the native `S2`
removed and an OCR `S2` at the mark bbox produced two chains labelled
`evidence_origin=native` (width/depth 500). The same probe on the current tree
produced **zero chains and zero candidates**.

Synthetic cold/warm measurement (2 pages, 1 OCR call cold): cold run **0.621 s**;
after removing the OCR annotation version marker, warm revalidation of the one
affected page took **0.062 s**, **1 indexed page, 0 OCR engine calls**. This is a
bounded two-page measurement, not a 500-drawing performance claim.

Focused 1R-D suite: **6 passed in 5.3 s**. Real pinned-model file: **2 passed in
22.29 s**. Full Python suite: **2258 passed, 13 skipped in 909.05 s** (final rerun;
the generated V2 manifests are included).

### 23.4E Offline Core 1R-E stale V2 / OCR coverage proofs (2026-10-25)

`tests/test_offline_core1re.py` reproduces both confirmed projection defects
through production APIs.

**D-1 — stale V2 finding/comparison.** A synthetic four-page run contains two
independent native chain pairs (S2: A/B, S3: C/D). The test:

1. produces V2 canonical comparisons/findings through
   `persist_dimension_comparisons` + `materialize_candidate_findings`;
2. accepts one finding on each pair;
3. verifies both are current and `counts.confirmed_current == 2`;
4. removes the `evidence_admission_version` from one A chain;
5. verifies only the A/B finding/comparison is machine-stale, the C/D control is
   current, `confirmed_current == 1`, the PDF puts A/B in the stale bucket and
   C/D in confirmed, coverage is partial, and the accepted review/note survives;
6. re-indexes A and verifies the historical A/B result is **still** stale (no
   automatic reactivation from removing the incompatibility);
7. runs the V2 pipeline again and verifies A/B becomes current only through the
   fresh comparison, the review is preserved, and the finding row count is
   unchanged (no duplicate).

**D-2 — stale OCR annotation.** A synthetic OCR-assisted 500 vs 550 pair first
reports `annotations_total/current`, current `geometry_corroborated` and current
`comparison_admitted`. Removing only `ocr_engineering_version` from the persisted
annotation (the raw OCR cache is untouched) must then produce
`annotations_current=0`, `annotations_stale=all`, current
`geometry_corroborated=0`, current `comparison_admitted=0`, stale historical
counts, `deferred_comparison_candidates>=1`, partial engineering coverage and the
two explicit limitations. The comparison is `deferred_evidence_incompatible` and
the limitation text explicitly says the stale value is **NOT** currently admitted.
Warm revalidation with the existing cache makes zero new inference calls and
restores the current counts.

Focused 1R-E suite: **2 passed in 1.91 s** (final). Broad focused V1/V2/OCR/
coverage/report set: **195 passed, 1 skipped in 70.50 s** before the final
freshness refinement and **160 passed, 1 skipped in 103.59 s** after it. Complete
Python suite: **2260 passed, 13 skipped in 1018.71 s** (final). Desktop `typecheck` passed; layout
contract **103/103**; analysis status and analysis-copy contracts passed. All four
packaging PowerShell suites passed. Real pinned-model OCR was not rerun because
the model/real-model contract was not changed.

### 23.4F Offline Core 1R-F value-claim and legacy-chain proofs (2026-10-25)

`tests/test_offline_core1rf.py` reproduces both 1R-E verification defects through
the production V2 materialization and review-contract paths.

**F1 — value-specific claim identity.** The synthetic four-page run contains two
independent native chain pairs (S2: A/B, S3: C/D).

- **F1-A**: accept a 500-vs-550 width finding; re-extract B from 550 to 500;
  produce the fresh equal comparison. The old finding must be
  `machine_stale_reason=comparison_claim_not_current`, keep its accepted review,
  leave `confirmed_current`, leave the PDF confirmed bucket, and not be replaced
  by a new current finding. The persisted comparison items show the old
  `different_comparable` claim stale and the new `equal_comparable` claim current.
- **F1-B**: re-extract to 500 vs 510. The old accepted claim is stale; exactly one
  current width finding exists (500 vs 510, unreviewed); the acceptance does not
  transfer; `confirmed_current=0`.
- **F1-C**: re-execute an identical claim after an evidence-generation change. The
  finding stays current with the same id and accepted review; row count is
  unchanged and no duplicate is created.
- **F1-D**: an unrelated C/D pair stays current while A/B changes.

**F2 — legacy chain-dependent fail-closed.**

- Remove the additive `evidence_dependencies` snapshot (simulating a historical
  row) while chains exist: the comparison and finding must remain current (the
  legacy fallback is not falsely stale).
- Delete the required chain rows on A while preserving the coverage-pass
  generation: the finding and every A/B comparison become stale with
  `source_evidence_unproven:<A>`, the accepted review is preserved,
  `confirmed_current=0`, the PDF moves the row to stale, coverage is `partial`,
  `v2_results_stale=true` and `native_comparison_complete=false`.
- Re-index A only: chains are restored, but the historical comparison stays stale
  (`source_evidence_revalidated_since_result:<A>` for the comparison; the finding
  reports `comparison_claim_not_current`) until a fresh V2 comparison.
- Run the fresh V2 pass: the original finding becomes current with its accepted
  review, no duplicate row, PDF confirmed, and the unrelated C/D pair remains
  current.
- A snapshot that records `has_chains=false` for a chain-dependent result fails
  closed even when a generation string matches.
- A chain row whose own generation is empty is `source_evidence_unproven`; a
  preserved coverage-pass generation cannot conceal it.
- Non-chain-dependent pages without chain rows remain current (`chain_dependent`
  scoping is explicit), in both the current-state and snapshot validators.
- A same-value newer source generation makes a legacy comparison stale
  (`source_evidence_revalidated_since_result`).

Focused 1R-F suite: **9 passed in 8.73 s**. The F1-A, F1-B, F2 missing-chain and
F2 missing-generation tests fail against baseline `6314588` (**4 failed, 1
passed**). Focused V1/V2/OCR/coverage/report set: **184 passed in 72.47 s**.
Complete Python suite: **2269 passed, 13 skipped in 1007.96 s**. Desktop
`typecheck` passed; layout contract **103/103**; analysis status and analysis-copy
contracts passed. No live provider, DeepSeek or OCR-model call was made.

### 23.4G Offline Core 1R-G per-chain freshness proofs (2026-10-26)

`tests/test_offline_core1rg.py` reproduces the confirmed F2-P1 defect through the
production V2 materialization, persisted SQLite state, review contract and PDF
report projection.

The synthetic four-page run contains two independent native chain pairs (S2:
A/B, S3: C/D). Each page carries both a width and a depth chain, so deleting one
width chain leaves a valid depth chain on the same page.

- **P1 consumed width chain deleted.** Accept width and depth findings on A/B,
  delete only A's `cross_section_width` chain, rebuild the contract. The width
  finding and comparison are stale (`source_evidence_unproven:<A>`), the accepted
  review is preserved, the width finding leaves `confirmed_current` and the PDF
  confirmed bucket, and the independent depth comparison/finding stays current.
  Coverage is `partial`, `v2_results_stale=true`,
  `native_comparison_complete=false`.
- **P2 consumed width generation missing.** Clear only the width chain's
  `created_at` while keeping the row and the valid depth chain. The width
  comparison/finding are stale; the depth evidence is unaffected.
- **P3/P4 snapshot and legacy paths.** The P1/P2 matrix is repeated with the
  current `evidence_dependencies` snapshot and after removing it (legacy path).
  Both fail closed identically.
- **P5 unchanged chain.** A plain replay keeps both findings current with their
  accepted reviews, creates no duplicate, leaves no pending index state and does
  not re-queue evidence.
- **P6 unrelated property on the same page.** Invalidating width leaves depth
  and an independent C/D control current.
- **P7 same value, different element.** A valid S9 chain with the same value,
  property, direction and geometry cannot validate the S2 comparison; the test
  covers both snapshot and legacy (with `chain_key` stripped to exercise the
  strict historical geometry match).
- **P8/P10 re-created chain and fresh comparison.** Delete A's width chain,
  re-index the drawing, and rebuild without a fresh comparison: the historical
  width result stays stale and the accepted review is preserved. A fresh V2
  comparison/materialization then makes the same finding current with its review
  and no duplicate row.
- **P9 non-chain result.** A persisted native-specification comparison with
  `chain_dependent=false` and no chain rows is not falsely rejected.

Focused 1R-G suite: **10 passed in 4.26 s**. Against baseline `fed7d1d`, the P1,
P2, P3, P4, P6 and both P7 cases fail (**7 failed, 3 passed**), reproducing the
defect. The wider focused V1/V2/evidence/report/contract set: **206 passed, 1
skipped in 62.56 s**. Complete Python suite: **2279 passed, 13 skipped in
835.24 s** (final code state). Desktop `typecheck` passed; layout contract **103/103**; analysis
status and analysis-copy contracts passed. No provider, DeepSeek, OCR-model or
model-download call was made.

Focused performance on the same 1000-chain synthetic run: the shared evidence
projection took **70.92 ms** versus **60.66 ms** on baseline (+10.26 ms, ~17%);
a full review-contract build took **90.45 ms** versus **82.31 ms** (+8.14 ms,
~10%). `EXPLAIN QUERY PLAN` still reports
`SEARCH dimension_chains USING INDEX idx_dimchains_run_page (run_id=?)`;
the projection remains one run-scoped indexed scan and is shared across all V2
comparisons/findings.

### 23.4H Offline Core 2 full review and input accountability (2026-10-26)

New permanent tests:

```powershell
cd bim_review_engine
python -m pytest tests/test_offline_core2_accountability.py tests/test_offline_core2_full_review.py -q
.venv-ocr\Scripts\python -m pytest tests/test_offline_core2_real.py -q
```

`test_offline_core2_accountability.py` proves one durable disposition per
selected occurrence for a seven-input synthetic collection (one unsupported
non-PDF, one corrupt PDF, one encrypted PDF, one zero-page PDF, one
duplicate-content PDF at a different path, one multipage PDF and one normal
PDF). It asserts distinct `input_id`s, shared page evidence, exact
reconciliation counts, contract/PDF agreement, repeated-resume idempotence and
disappeared-source handling.

`test_offline_core2_full_review.py` drives the actual bridge child process:

- extract/index/detect/visual with `--offline-full-review --offline-ocr`;
- V1 native finding(s), recorded V2 engineering mode, no duplicate V2 finding;
- no provider request;
- detect resume reuse;
- pause at a safe boundary then resume;
- no duplicate findings/comparisons/occurrence rows after resume;
- `ocr-status` reports local availability and `provider_required=false`.

`test_offline_core2_real.py` uses the isolated pinned RapidOCR/ONNX Runtime
stack. A raster width number is recovered through the bridge, reaches the
dimension-evidence layer with `evidence_origin: ocr`, is admitted only with
native geometry corroboration, and produces a `v1_ocr_assisted` finding. No
provider, API key, network or model download is used.

Isolated qualification (not a GUI action): run
`python bim_review_engine/tools/offline_core2_qualification.py --output
snapshots/offline_core2/qualification-2026-10-26.json`. It records cases A–H
(native, mixed real OCR, accountability, matching control, pause/resume, OCR
unavailable, socket-blocked offline execution and repeatability) with exact run
IDs. The repeatability case produced identical finding fingerprints and reused
OCR cache evidence (1.465 s → 0.002 s). The network-blocked case completed with
`provider_requests=0`.

Focused Core 2 suite: **10 passed in 15.25 s**. The complete Python suite on the
final code state: **2318 passed, 7 skipped in 1535.02 s**. Desktop `typecheck`
and layout **104/104**; analysis and analysis-copy contracts passed; Rust
`cargo test` **165 passed, 1 ignored**; packaging contracts passed.

The actual installed Windows GUI action was **not automated** in this
environment. The source bridge/Rust contract, real OCR and isolated qualification
are evidence for the integration boundary; they are not an installed GUI PASS.

### 23.4I Offline Core 2R integration recovery (2026-10-26)

Focused permanent tests:

```powershell
cd bim_review_engine
python -m pytest tests/test_offline_core2_accountability.py tests/test_offline_core2_full_review.py tests/test_offline_core1r.py tests/test_phase7_crash_recovery.py tests/test_phase5c_review.py tests/test_v2_stage4c1_lifecycle.py -q
python -m pytest tests/test_phase5i_frozen_artifacts.py -q
```

New/updated regressions:

- `test_v2_default_concurrency_8_has_no_sqlite_thread_violation` runs the real
  bridge V2 path at the desktop default concurrency 8 (two-page fixture, more
  than one pending requirement) and asserts no cross-thread SQLite exception,
  terminal task states, no duplicates and a truthful insufficient outcome.
- `test_failed_v2_pass_is_durably_failed_with_its_open_questions` induces an
  orchestration failure and proves the persisted analysis-mode outcome is
  `failed` with its real reason and durable unresolved counts, not "not
  started"/zero.
- `test_case_c_thirteen_unresolved_items_are_explicit_and_not_pending` asserts
  the 7/6/1/6/5/1 reconciliation, 0 runnable pending tasks, 13 unresolved items
  in explicit categories, and unique page counts.
- `test_changed_source_invalidates_current_confirmation_and_preserves_review`
  replaces a source PDF at the same path, asserts SHA-256 detection, stale
  affected results, `confirmed_current=0`, preserved human note/status and the
  Icelandic PDF warning.
- `test_unexpected_visual_failure_is_persisted_as_failed` and
  `test_operator_stop_is_durably_stopped_and_resumable` cover the V1 failure
  guard and durable stopped/interrupted recovery; the crash-recovery test now
  asserts `interrupted`.
- The Offline Core 1R OCR-assisted test now asserts
  `provider_visual_findings=0`, `ocr_assisted_findings>=1`, and the PDF's
  separate local-OCR/provider wording.

Measured on the final code state: full Python **2294 passed, 14 skipped**;
focused Core 2R **83 passed**; Phase 5I frozen artifacts **4 passed**; Rust
**162 passed, 1 ignored** plus 3 credential tests; frontend typecheck, layout
**104/104**, analysis and analysis-copy contracts passed.

Real source Tauri/WebView2 acceptance was performed with isolated
`BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT` roots: project creation/selection, the
visible full-review action, real extract/index/detect/visual, default V2
concurrency, results/review, accepted note, PDF export, source change, restart
persistence, pause/resume and stop/resume. Screenshots are under
`snapshots/core2r/`. Native OS dialogs were partly automated through Win32/UIA
and keyboard; the source folder picker itself was not automated and the project
was registered through the app backend. A GUI run that produces an
OCR-assisted finding was not demonstrated (the raster fixture was refused on an
identity conflict); the classification is covered by the real-engine regression
test. Installed/frozen 0.7.9 was not touched.

### 23.4 Compatibility and non-claims

- `INDEX_RULE_VERSION` remains 2.6.0; schema is **v18**. v18 adds only
  `run_inputs` and `run_input_pages` occurrence-level accountability; the
  earlier v17 pass-scoped coverage history, identity applicability/provenance,
  snapshots, blank-region inspection, OCR plan generations, renderer-version
  cache identity and detection selected-rule scope are unchanged. No production
  project data was migrated.
- Offline Core 1R-D adds no schema. It advances
  `NATIVE_DIMENSION_COMPARISON_VERSION` to 1.3.0,
  `NATIVE_DIMENSION_EXTRACTOR_VERSION` to 1.7.0 and
  `DIMENSION_ADAPTER_VERSION` to 1.3.0, and adds
  `CHAIN_EVIDENCE_ADMISSION_VERSION` 1.0.0 in `chain_json`; OCR annotation
  evidence carries `ocr_engineering_version` 1.2.0. Old V2 plans/manifests and
  old comparison versions fail closed; the generated Phase 9 requalification
  manifests were re-baselined.
- Offline Core 1R-E adds no schema. It advances `CONTRACT_VERSION` to 1.12.0 and
  `COVERAGE_VERSION` to 1.6.0, and adds `EVIDENCE_DEPENDENCY_VERSION` 1.0.0
  inside the existing `visual_comparisons.deterministic_json` (no new table or
  column). `INDEX_RULE_VERSION` remains 2.6.0; V1 comparison 1.3.0, native
  extractor 1.7.0, adapter 1.3.0, OCR engineering evidence 1.2.0 and schema v17
  are unchanged.
- Offline Core 1R-F adds no schema. It advances `CONTRACT_VERSION` to **1.13.0**
  for the value-specific claim signature, the explicit legacy chain-proof
  requirement, the `v2_results_stale` coverage field and
  `comparison_claim_not_current`. `EVIDENCE_DEPENDENCY_VERSION` stays 1.0.0
  (snapshot shape unchanged, validation stricter); `COVERAGE_VERSION` 1.6.0 and
  `INDEX_RULE_VERSION` 2.6.0 are unchanged.
- Offline Core 1R-G adds no schema. It advances `CONTRACT_VERSION` to **1.14.0**
  for the per-chain consumed-evidence rule. `EVIDENCE_DEPENDENCY_VERSION` stays
  1.0.0 (snapshot shape unchanged; read-side validation stricter);
  `COVERAGE_VERSION` 1.6.0 and `INDEX_RULE_VERSION` 2.6.0 are unchanged.
- Offline Core 2 adds schema **v18** and advances `CONTRACT_VERSION` to
  **1.15.0** for the occurrence-level inventory/reconciliation and merged V2
  completeness. `COVERAGE_VERSION` 1.6.0, `INDEX_RULE_VERSION` 2.6.0 and the
  accepted OCR/V1/V2 admission rules are unchanged.
- Feature flag OFF leaves the native path unchanged. A feature-disabled
  processing pass writes an explicit current-pass row and cannot inherit an
  earlier OCR-enabled pass's coverage or identity; a raster page with no native
  text is `unread`/`not_analyzed`, not silently full.
- No provider call is made; OCR activation cannot trigger one.
- Rotated/skewed raster-only acceptance is verified only on synthetic fixtures.
  The real 44-drawing collection, V2 job-layer pause/resume wiring and Stage 6
  packaging remain **not verified**.
- The original final gate performed 2026-10-23 (classified SELF-REVIEW) is
  preserved as **FAILED** evidence below. The remediation outcome is §23.7.

### 23.5 Review remediation regression tests

`tests/test_ocr_remediation.py` pins the 19 local-review findings:

- frozen-build gating and bridge environment stripping;
- qualification refusal before directory creation (production root, `..`,
  symlink and Windows junction);
- source re-hash/registration failure before OCR inference;
- truncated-fragment and distinct-identifier duplicate handling;
- native-over-OCR conflict authority and OCR-only identity confidence;
- bounded tile planning and partial coverage when a plan is truncated;
- in-page cancellation leaving the page pending;
- warm-cache reuse with zero region renders;
- grayscale adaptive contrast and one geometry decode per page;
- one canonical hypothesis array and shared normalization.

The original finding that `DetectionController.status()` could report
`complete` for a subset (and that repeated rule IDs were not compared) is now
covered by `tests/test_stage3_remediation_2026_10_23.py`: one selected rule,
repeated copies of one rule ID, interrupted evaluation, a forced rule failure,
a missing/skipped selected rule, the full applicable rule set with no reportable
findings, and report agreement. Selected rule IDs are deduplicated and
`full_applicable_ruleset` is explicit. The original failed-gate evidence is
preserved in §23.6.

Run the focused remediation set with:

```powershell
cd bim_review_engine
python -m pytest tests\test_ocr_remediation.py -q
```

### 23.6 Final gate results (2026-10-23, SELF-REVIEW)

The final gate re-ran the full suites and independently rebuilt an isolated OCR
venv. Results: Python **1,992 passed, 12 skipped** (909 s); real OCR **11
passed** (312 s, network blocked); Rust **157 passed, 1 ignored**; desktop
typecheck and contracts **passed** (layout 99/99); packaging scripts **passed**
with **two** host-dependent skips: the release-publication symlink scenario
(`release_publish.tests.ps1`, Scenario P) and the qualification
historical-artifact scenario (`qualification.tests.ps1`).

New rotated/skewed raster acceptance (real RapidOCR) found:

| Case | Identity | Coverage | Result |
|---|---|---|---|
| Raster 90 degrees | `NULL` | partially_analyzed | OCR text read but no identity |
| Raster 180/270 degrees | `A-101` (0.65) | partially_analyzed | accepted, confidence capped |
| Raster skew 5 degrees | `NULL` | partially_analyzed | truthful refusal; duplicates suppressed |
| Mixed 90 degrees | `NULL` | **fully_analyzed** | **FALSE FULL COVERAGE** |

The gate also reproduced: (a) a later run changing an earlier run's persisted
coverage from `fully_analyzed` to `not_analyzed` (page-scoped
`analysis_completeness`); (b) an obsolete failed/pending region from an earlier
plan keeping a page permanently partial or marking the OCR run interrupted while
the page is indexed; (c) OCR run/region provenance rows attributed to the
original hash before a changed-source verification; and (d) the detection
status/duplicate-rule coverage defect above.

The gate verdict is **FAILED**; Stage 4 must not begin until these are fixed and
the final gate is re-run. This section is historical evidence; it has not been
rewritten.

### 23.7 Final-gate remediation outcome (2026-10-23)

The narrow remediation requested by the failed gate is implemented and verified:

| Original gap | Verification |
|---|---|
| N1 rotated/skewed raster | real OCR 90/180/270 + 5° skew recovered `A-101`; mixed native/rotated title block recovered `A-101`; bbox matched an independent transform; unread identity became `partially_analyzed` |
| N2 run-scoped coverage | a later failing run cannot alter an earlier run's coverage; feature-disabled run is `not_evaluated`; cache reuse keeps runs isolated |
| N3 stale generations | old pending generation remains auditable but is excluded; current plan completes and indexes; current pending count is zero |
| N4 source integrity | changed/missing source creates no OCR run or region; no inference occurs |
| N5 rule completeness | selected IDs dedupe; subset/interrupted/failed/missing rules are partial; full appropriate rule set is complete; run/status/report agree |
| N15 fusion fallback | bbox grid removes the global quadratic fallback; cross-block grouping uses a perpendicular-band index; boundary and rotated links retained; 968× candidate-enumeration improvement |
| N7 cache/recovery | renderer version and model generation are cache inputs; recovery is scoped to one analysis run |

Run the focused remediation suite with:

```powershell
cd bim_review_engine
python -m pytest tests/test_stage3_remediation_2026_10_23.py -q
.venv-ocr\Scripts\python tools/benchmark_stage3_remediation.py
```

Verification on this working tree: Python **2,049 passed, 12 skipped**; real OCR
**23 passed**; OCR qualification **5 passed**; Rust **157 passed, 1 ignored**; desktop typecheck and contracts
passed (layout 99/99); packaging contracts passed with **two** host-dependent
skips (release-publication symlink scenario and qualification
historical-artifact scenario). The classification remains **SELF-REVIEW**
because no independent reviewer was available. At that time Stage 4 had not
started; the later Stage 4A/4B-P1 authorization is recorded separately.

### 23.8 Final two-blocker verification (2026-10-23)

The A1/B1 closure was re-verified on the fixed tree:

| Suite | Result |
|---|---|
| New two-blocker regressions | **14 passed** |
| Focused Stage 3/migration/OCR group | **124 passed, 1 skipped** |
| Related indexing/identity/reference/storage/OCR | **111 passed, 4 skipped** |
| Full Python engine suite | **2,063 passed, 12 skipped** (829.60 s) |
| OCR-enabled qualification | **5 passed** |
| Real local RapidOCR, network blocked, isolated venv | **23 passed** (998.28 s, 0 skipped) |
| Rust/Tauri | **157 passed, 1 ignored** |
| Desktop | typecheck passed; layout **99/99**; analysis/copy contracts passed |
| Packaging | all scenarios passed; **2 host-dependent skips** |

The two packaging skips are the release-publication symlink scenario and the
qualification historical-artifact scenario. The focused group's single skip is
`test_ocr_remediation.py`'s symlink-creation scenario (not permitted on this
host); the related group's four skips are the real-RapidOCR-absent checks, which
are run successfully in the isolated OCR venv (23 passed). The baseline pre-edit
checkpoint failed both new regressions, proving they exercise the defects rather
than the fixed behavior. No A0/A1 OCR benchmark was rerun; inference and
rendering were not changed. The classification remains **SELF-REVIEW**; at that
time Stage 4 had not started.

## 6.6 Stage 4B-2R cross-producer, validation and coverage remediation (2026-10-24)

`tests/test_stage4b2r_remediation.py` (27 tests) reuses the same production
synthetic-PDF, index/reconcile/detect, durable store, review contract and PDF
paths. It adds independent regressions for:

| Area | Cases |
|---|---|
| D1 cross-producer | V1→V2 comparison persistence; V1→V2 materialization; V2 materialization→V1; repeated V1; repeated V2; accepted finding followed by materially changed machine evidence; rejected finding followed by a new producer; failed refresh rollback; stale source after review; distinct subjects do not collide |
| D2 context | missing, mixed-case/punctuation placeholders, unlabelled `0` placeholder, explicit `REV 0`, mixed-case valid revision, ambiguous competing project values |
| D3 bridge | real `scan`→`index`→`detect` subprocess contract (field present and truthfully `null` when the development flag is OFF; index does not invent it) plus `DetectionOutcome.to_dict` serialisation |
| D4 coverage | persisted refusal→review contract→PDF; inapplicable pairs do not downgrade completed coverage |
| D5 fan-out | 5-page shared mark: 10 edges, 20 candidate pairs, 8 bounded comparisons, 12 suppressed, all 5 readings preserved |
| D6 index | `rule_version=0.0.0` deferred with no findings; current index reusable; mismatched extractor generation not admitted |

The D1 tests query the real `visual_findings.comparison_json`, the append-only
`review_events`, the review contract counts/origins and report data; they do not
assert a copied test model. The enabled D3 path is proven at the outcome
serialisation boundary because installed/bridge analysis deliberately cannot
enable the flag. D5 measurements are synthetic and must not be extrapolated.

```powershell
cd bim_review_engine
python -m pytest tests\test_stage4b2r_remediation.py -q
python -m pytest tests\test_stage4b2_native_dimension_comparison.py `
  tests\test_stage4b_p1_provenance.py tests\test_bridge_commands.py `
  tests\test_v2_comparison_pipeline.py tests\test_phase4e4_contracts.py -q
```

**Non-claims.** No installed GUI, provider, OCR, real-project accuracy,
performance extrapolation or release qualification is claimed. The feature
remains OFF by default.

## 24. Stage 4C-2 performance baseline and bounded concurrent worker pilot (2026-10-25)

`tests/test_stage4c2_worker_pilot.py` (12 tests) exercises the production durable
ledger, orchestrator, renderer, provider boundary and cloned SQLite databases:

| Area | Cases |
|---|---|
| Configuration | default 1 (omitted/`None`); explicit 2/4; production/dev-gate refusal; stress-flag and hard-cap enforcement |
| Invalid configuration | explicit `0`, negative, boolean, float, string and malformed counts refused (never coerced); no environment-only activation; installed shell forwards no worker argument |
| Equivalence | identical content fingerprint, findings, provider outcomes and durable counts at 1/2/4 workers on the same cloned run |
| Exclusive work | provider calls == distinct fingerprints == provider rows (4/12/24) with zero retries |
| Atomic budgets | 4 simultaneous workers, request ceiling 2 → exactly 2 admissions; per-content budget 2 → exactly 2 admissions |
| Consent boundary | fake declared-live provider, 4 workers, `max_requests=2` → exactly 2 calls and 2 external requests |
| Pause/resume | pause before dispatch starts no call; 4 active workers, pause mid-flight, only in-flight calls complete, resume reuses committed work with no repeated fingerprint |
| Crash | real separate OS process with 4 concurrent reservations → fresh-process recovery marks exactly 4 `uncertain`, preserves completed work, never auto-retries |
| Isolation | wrong run id cannot claim; changed source fails closed before dispatch |

`tests/test_bridge_v2_dev.py` (8 tests) also runs the real bridge subprocess and
pins the CLI boundary: omitted `--worker-pilot` reports `worker_pilot == 1`,
explicit `0`/`-1` returns a `v2_dev_refused` JSON error, and a malformed
`--worker-pilot not-a-count` is refused by argparse with exit code 2.

Commands:

```powershell
cd bim_review_engine
python -m pytest tests\test_stage4c2_worker_pilot.py -q
python -m pytest tests\test_bridge_v2_dev.py -q
python -m pytest tests\test_v2_corrective_fanout_and_reuse.py -q
# authoritative synthetic baseline/candidate profile (accepted source interleaved;
# artificial latency). See snapshots/stage4c2/PROVENANCE.md for the recorded run.
python tools\benchmark_stage4c2.py --sizes 8,24,48 --worker-counts 1,2,4 `
  --repeat 5 --latency-ms 120 `
  --baseline-engine-root <extracted-695de810>\bim_review_engine `
  --baseline-label accepted-695de810 --out ..\snapshots\stage4c2\baseline.json
# standalone accepted baseline, if a separate file is wanted (NEW file; the
# existing exploratory sequential-baseline.json is NOT the accepted baseline)
python tools\benchmark_stage4c2.py `
  --engine-root <extracted-695de810>\bim_review_engine --baseline `
  --sizes 8,24,48 --repeat 5 --latency-ms 120 `
  --out ..\snapshots\stage4c2\accepted-standalone.json
```

Expected invariants: the content fingerprint/findings/provider outcomes/durable
counts are identical at 1/2/4 workers; provider calls equal distinct request
fingerprints and provider rows; retry rows are zero; the run status is unchanged.
The 120 ms latency is synthetic and must not be read as real provider throughput.
The synthetic harness does not supply a live request ceiling, so it does not
exercise the live admission scan (documented in `OPERATIONS.md` §16).
The full suite, bridge CLI, desktop typecheck and any affected Rust checks are
recorded in the final verification table of
`PHASE47_STAGE4C2_WORKER_PILOT_2026-10-25.md`; the Stage 4C-2A targeted results
are in `PHASE48_STAGE4C2A_CORRECTION_2026-10-25.md`.

### 1.0i Final functional acceptance closeout (2026-10-29)

`tests/test_stage3_closure_2026_10_23.py` adds two production-projection
regressions: a completed incremental revalidation pass merged with a preceding
same-policy full pass reports 2/2 pages and 2 identities (while an explicit
`pass_id` request remains 1 page), and a changed source SHA-256 or a completed
disabled pass does not inherit the older full coverage.
`tests/test_controller.py::test_new_run_reuses_extraction` is the regression for
reusing pages without persisted vector geometry. The focused controller batch
(124 tests), the coverage-related batch (88 tests) and the complete batched
Python suite are recorded in `ENGINEERING_FINAL_FUNCTIONAL_ACCEPTANCE.md` and
`snapshots/final_functional_acceptance/summary.json`.

## 25. WP4A controlled local VLM assistance (advisory, development assets)

Focused suite:

```powershell
cd bim_review_engine
python -m pytest tests/test_wp4a_local_vlm.py -q
```

It covers deterministic eligibility/caps, the computed candidate allowlist, the
strict response contract (unknown candidate, contradictory abstention,
out-of-range confidence, explanation/selection mismatch), the advisory-only
decision, zero comparison/finding writes, abstention, malformed output, the
pause gate, the content-addressed cache and a changed-source exclusion. It also
checks the adapter is `is_local=True`/`is_live=False`/`requires_authorization=False`,
uses a loopback URL and a data URI, refuses cancellation, and fails closed on a
manifest hash mismatch or a frozen build.

Real local inference is not part of the default CI because the 1.5 GB weights and
the llama.cpp runtime live outside Git. To reproduce the recorded evidence, set
up a manifest (see `snapshots/wp4a/model_manifest.json`) and run:

```powershell
python -m bim_engine.cli --data-dir <isolated-copy> --local-vlm `
  --local-vlm-manifest snapshots/wp4a/model_manifest.json `
  vlm-assist --run-id <run-id> --out <report.json>
```

The recorded run used a temporary copy of the isolated WP3 validation database
and its source PDFs; no installed data was read or written. A second identical
invocation returned the same report key with zero model calls. If the model
answers with a candidate its explanation contradicts, the answer is refused
(`explanation_selection_ambiguous`) rather than accepted.

Regression expectation: `tests/test_detection.py` allows `local_vlm.py` alongside
`vision.py` as a network-transport module because it can call only the loopback
server it started itself and refuses a non-loopback endpoint. Every other engine
module remains free of network imports.

## 26. WP4B evidence-completable VLM assistance and footprint-relative marks

Focused suites:

```powershell
cd bim_review_engine
python -m pytest tests/test_wp4b_evidence_completion.py -q
python -m pytest tests/test_wp4a_local_vlm.py -q
python -m pytest tests/test_engineering_subject_association.py tests/test_member_profile_binding.py -q
```

`test_wp4b_evidence_completion.py` proves the corrected element-mark rule at both
the function and production-pipeline level: a `U2` printed in the corner of a
1500 mm pad binds when the dimension line is 40 pt away (the former 30 pt bound
refused it); a mark at the far side or floating in the middle of a large bay is
refused; a `U2` mark at the far side of the same pad is refused; and two identical
pads produce one equal `TYPELEVEL:U2` comparison with no finding. The WP4A suite
adds two benefit-aware selection tests: an ambiguous question outranks a refused
one deterministically, and a candidate already admitted as a subject raises the
score; every task is classified `advisory_only_no_verifier` and the eligibility
block reports the ordering and score distribution.

Real before/after evidence (isolated directories, read-only sources) is recorded in
`snapshots/wp4b/before_after.json`: the 44-sheet collection went from 47 to 55
subject associations and from 10 to 13 equal type-level comparisons (3 new
`TYPELEVEL:U2 marked_element_extent vertical`, 1500 = 1500), with 0 different and
0 new findings. The VLM pass itself stayed at 0 admitted in both corpora.

Testing boundary: the deterministic correction applies to a fresh index pass. An
existing project that is not re-indexed keeps its persisted annotations; a later
release must schedule the re-index through the normal index-rule path rather than
rewrite user data. No installed database was touched by WP4B.

## CONSTRUCTION REVIEW-26 raster coverage truth

The raster/OCR engineering-coverage correction is covered by:

```powershell
cd bim_review_engine
..\.venv-ocr\Scripts\python.exe -m pytest tests\test_construction_review_26_raster_coverage_truth.py -q
..\.venv-ocr\Scripts\python.exe -m pytest tests\test_ocr_integration.py -q
```

The first test proves a raster body with one OCR numeric value is engineering
partial even when the caller requests `engineering_rules="complete"`. The second
proves a native page without OCR keeps complete engineering coverage. The
existing OCR integration test now asserts that a raster-only page with completed
OCR has full **read** coverage but partial **engineering** coverage.

The raster benchmark tool is read-only and is not part of the product test suite:

```powershell
python snapshots\construction_review_26\tools\run_native_raster_geometry_benchmark.py `
  "C:\Users\goe\Build\_teikningayfirferd_benchmarks\corpus\originals\farmhouse_amatect\Farmhouse_Drawing_Set_V-001.pdf" 10 300
```

It requires PyMuPDF and OpenCV (the OCR qualification environment provides both)
and never writes a comparison, finding or subject. Genuine HABS scan bytes remain
outside Git under `C:\Users\goe\Build\_teikningayfirferd_benchmarks\`; the
registry in `snapshots/construction_review_26/source-inventory.json` records the
hashes and public-domain status.

## Workspace cleanup

- Preview: `.\clean_dev_workspace.ps1` (never deletes without `-Execute`).
- Execute selected categories:
  `.\clean_dev_workspace.ps1 -Execute -Categories PythonCaches,FrontendBundle`.
- The canonical-root guard is exercised by
  `powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\workspace_paths.tests.ps1`.
  With no stale siblings present, the sibling-matching block is skipped, not
  treated as a failure.
- The one-time PROJECT-HYGIENE-1 manifest is
  `snapshots/workspace_cleanup_2026-11-06/deletion-manifest.json`. A dry-run
  report is not evidence of deletion; only the executed manifest and the
  post-cleanup measurements are.

## CONSTRUCTION REVIEW-31 focused tests

- `tests/test_construction_review_30_level_consistency.py` — R-J6 project
  authority, rank-correlation provenance, cross-project refusal, compatible
  subgroup recovery and the identity-honesty fields.
- `tests/test_construction_review_31_finding_precision.py` — production-PDF
  tests for R-D1 document completeness vs reference quality and R-E1 overlapping
  submission context vs identifier conflict.
- `tests/test_rules_phase3.py` — unknown-marker R-B1 is insufficient evidence;
  known-marker conflicts still warn.
- `tests/test_detection.py` — cross-batch convergence with the corrected R-B1.
- `tests/test_bulk_review.py`, `tests/test_construction_review_9_issue_grouping.py`
  — issue-class and document-context grouping.
- Real-world evidence is recorded in
  `snapshots/construction_review_31/real-world-acceptance.json`; it is not a
  substitute for an installed/frozen acceptance run.
