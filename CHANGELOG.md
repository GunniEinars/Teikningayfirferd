# CHANGELOG

Factual version history. Historical benchmark outcomes and limitations are
preserved as recorded; they are not rewritten. Where a phase produced a report,
the report file is named.

## 0.10.1 USB COPY (2026-11-17, owner-authorised): COMPLETE

Staged `dist/usb/Teikningayfirferd-0.10.1/` (installer, `SHA256.txt`, Icelandic `LESTU_MIG.txt`), Defender custom scan 0 detections, copied to `D:\Teikningayfirferð-0.10.1\` and SHA-256 verified equal to the built installer (`A6D8D8B1…03B044`). Drive D: showed no earlier `Teikningayfirferð` folder, so nothing was overwritten. See `OWNER_INSTALL_0101_ACCEPTANCE.md`.

## 0.10.1 INSTALLED (2026-11-17, owner-authorised; installed over 0.10.0)

Verified pre-install backup (`_teikningayfirferd_backups/pre-0.10.1/`, 0 differences), silent per-user install (exit 0, registry `DisplayVersion` 0.10.1), installed exe and engine hashes equal the build manifest, live data root byte-identical after the install, installed frozen engine smoke test passed (OCR available as the app calls it). Installed-GUI acceptance on a disposable data copy (same day): all 16 projects open in Results and Review with 0 toasts/errors; the installed engine `upgrade-database` took all 18 databases of a copy to schema v19 (integrity ok, no row lost); English toggle verified; viewing a project does not migrate it (read-only opens), migration happens on the first write. The real data root was not opened by the app (0 differences). Evidence: `OWNER_INSTALL_0101_ACCEPTANCE.md`. A project is no longer readable by 0.10.0 once it has been migrated. The section below describes the build and is unchanged.

## 0.10.1 RELEASE BUILD (2026-11-17, BUILT; see the install section above)

Owner-authorised build (2026-11-17). Release channel, unsigned, offline WebView2, `-ReleaseOcr`, from clean source commit `cf350ae03e94ade83cca18d2ce42264e660de8f8` = tag `v0.10.1` (annotated tag created after the build; the installer hash is in its message). Installer `dist/phase6c/release/Teikningayfirferd-Setup-0.10.1-x64.exe`, 348,548,850 bytes, SHA-256 `A6D8D8B11ECAAC1AC6050A39F55A8F1A565CA185E1476B8B2A933CDE4D03B044` (re-hashed after the build and equal to the manifest); `Teikningayfirferd.exe` SHA-256 `70EA11FD54D78AD4E44F1D6CBBEB0561C90F16153D1819C2805A55CC04F12672`; `bim_bridge.exe` SHA-256 `ABC5535004C2163223878C6A3AAECC16FE574E0358DC3318AE912FF082835BF1` (129 engine files, tree SHA-256 `f0954f1e...137f61`); manifest `build-manifest-0.10.1.json`. Gates before the build: isolated engine suite 338 files / 5,564 passed / 0 failed (commit `0c7cd59`; later wording-only edits re-checked on targeted selections), Rust 193 + 3 passed, four packaging guards passed, `-ValidateOnly` passed. **Installed production remains 0.10.0.** Not done and each needs fresh owner authorisation: install on any computer, the USB copy, signing, a Defender scan of this installer, an isolated-Windows acceptance run of this build. Declared gaps: `docs/RELEASE_0.10.1_READINESS.md`. A project is migrated to schema v19 on its first write-capable use in 0.10.1 (not by viewing it) and is then no longer readable by 0.10.0.

## EV-15B-9 WALKTHROUGH FIXES: STORED REASONS IN ICELANDIC, PARTIAL-OCR ASSISTANT ANSWER (2026-11-17, UNRELEASED, for 0.10.1)

Found in the no-key native walkthrough. (1) `analysis_coverage._localize_stored_reason` shows the persisted English per-page coverage reasons (`reasons_json`) in Icelandic at render time and drops the internal OCR region id; stored text and every prefix filter are unchanged, English output is byte-identical, an unknown sentence is shown as stored (6 keys in `cat_coverage.py`; two Icelandic goldens updated for exactly this). (2) The assistant no longer says no page was OCR-read when OCR ran on regions but read none completely (`acov.ocr.partial`, `acov.lim.ocr_partial`), and the Results label reads "Síður lesnar að fullu með OCR" / "Pages read completely with OCR". Catalogue 1,889 keys. (3) The assistant's partial-OCR sentence and the Results progress line no longer read as a failure or say "á 1 síðum": they say how many regions were read and that the remaining regions held no recognisable text (e.g. lines or symbols), so the pages count as only partly read; the engine rule itself (a page is completely OCR-read only when every planned region was read or confidently blank) is unchanged. (4) The sidebar footer now also names the local OCR service ("OCR tiltækt" / "OCR available", from the same probe as Settings). Gates: engine suite 338 files / 5,564 passed / 0 failed before (3)/(4); after them the assistant, coverage, catalogue and desktop gates pass (typecheck, layout 162/162, i18n parity 1,727 keys, localization, analysis, assistant, language-switch, ev14c). Not verified: a 0.10.1 package.

## EV-15B-8B COVERAGE LIMITATION SENTENCES ARE BILINGUAL (2026-11-17, UNRELEASED, for 0.10.1)

`analysis_coverage.build_coverage_summary` no longer leaves its remaining limitation sentences in English in an Icelandic run. 32 keys in `messages/cat_coverage.py` cover extraction failure/alternative read, pending and failed indexing, a non-final coverage pass, identity unresolved/ambiguous/competing-title-block/stale/insufficient, unresolved and document-completeness references, qualified/withheld measurement subjects, geometry-first and scale contradiction, OCR recovered/corroborated/comparison-admitted/stale and the two OCR region states, raster/OCR partial coverage, and the page-count and overall status sentences. The English bytes are unchanged (a pre-conversion golden of 17 synthetic branch cases exercises all 32 sentences, including counts above one); the Icelandic text is new and uses "Fjöldi <noun>: {n}" so the noun form is correct for any count. No rule, finding, count, status or stored value changed; stored `reasons_json` text and the adaptive/detection `extra_limitations` are untouched. `COVERAGE_VERSION` 1.32.0, `CONTRACT_VERSION` 1.69.2, `REPORT_VERSION` 1.5.44; `ASSISTANT_VERSION` is unchanged because no answer text changed. Catalogue 1,849 -> 1,881 keys. Remaining gap: the R-D2 `could_not_check` sentence from `ocr_documentary_qualification.py` and `detection.py`/`adaptive_analysis.py` coverage limitations stay as they were. See `docs/deepseek/reports/EV-15B-8B.md`.

## EV-15B-8J EVERY IDENTITY READER USES THE GUARD'S EFFECTIVE VIEW (2026-11-17, UNRELEASED, for 0.10.1)

A sheet number the identity guard rejects is now blank everywhere it is shown, not only in the cross-sheet rules and comparisons. `identity_guard` gains `effective_identity_rows(conn, run_id)` and `effective_identifier_by_page(conn, run_id)`; fifteen readers use them (finding and visual evidence, the PDF drawing set, opening schedule R-J3, opening property R-J4, grid subject comparison, OCR documentary corroboration, comparison sides and input accountability, the page model and its planner/skill contexts, native dimension evidence, the cross-drawing graph, visual controller/planning, semantic verification, index-coverage reporting, coverage provenance (live row only; the per-pass snapshot status is unchanged, reviewer correction 2026-11-17)). A rejected page is shown exactly like a page with no number. This **reverses the EV-9F documented limit** that report and contract labels keep the printed value; stored columns, `INDEX_RULE_VERSION` 2.9.23 and the guard rules are unchanged. `project_property_consistency` stays raw (project/series grouping key), as do producers and dev/evaluation tools, each with a reason in `tests/test_ev15b8j_identity_readers.py`, whose tripwire scan fails for an unclassified new raw reader; the six EV-15B-8E F3 strict xfails are now plain passing tests. Versions: `OPENING_SCHEDULE_VERSION` 1.1.0, `OPENING_PROPERTY_VERSION` 1.1.0, `RULE_SET_VERSION` 3.19.3, `COVERAGE_VERSION` 1.31.0, `CONTRACT_VERSION` 1.69.1, `REPORT_VERSION` 1.5.43, `DRAWING_MODEL_VERSION` 1.5.0, `NATIVE_EVIDENCE_ADAPTER_VERSION` 1.2.0, `GRID_SUBJECT_COMPARISON_VERSION` 1.2.0, `OCR_DOCUMENTARY_EVIDENCE_VERSION` 1.1.0, `SEMANTIC_VERIFICATION_VERSION` 1.1.0, drawing-evidence contract 1.3.0. Census on disposable copies of 41 distinct families (base `c265a9e` vs the new tree): 40 silent roots identical in findings, references, edges, drawing-set labels and the normalised contract; the one firing root (16 per-file-constant pages) lost and gained no finding, only its labels and coverage counts changed; 0 findings added anywhere. Counts: `snapshots/ev11/results_8j_census.json`. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-8J.md`.

## EV-15B-8I F2 AND F3 FIXED (2026-11-16, UNRELEASED, for 0.10.1)

- `textgroups._make_run` keeps a space between abutting OCR lines from different observations (F3); `ocr_fusion._vertical_context_direction` decides per observation from its nearest long line, so a short token no longer inherits a vertical direction from distant lines (F2). The two EV-15B-8A probes now pass (strict xfail markers removed). Isolated suite 335 files / 5,504 passed / 0 failed. Commit `ddc2139`; independent review queued as EV-15B-8E. No version constant change.

## EV-15B-8H ONE GATE FOR EVERY OCR IDENTITY; 8G HYGIENE FIXES (2026-11-16, UNRELEASED, for 0.10.1)

F1 closed: a scanned sheet number counts only when at least three distinct non-revision field labels sit near the drawing-number label (`FALLBACK_MIN_DISTINCT_LABELS` 3, the revision label not counted); the test runs for every OCR-sourced identity, not only the body-tile fallback. A failing identity keeps its stored columns, carries `ocr_identity_gate.passed = false` and is blank in the effective view (`identity_guard` 1.2.0, `REASON_OCR_BLOCK_GATE`). Evidence: the five EV-15B-8A shapes are refused (probe test, and 20 real-OCR cases in both page halves, with and without a legible real block: 20/20); the paired dev-page set is unchanged (8 of 9 native-correct kept; every remaining wrong number is a project number the native engine also reads). Trade: a real scan whose title block shows fewer than three recognisable non-revision labels now has no number rather than a possibly wrong one. The shared stage-3 synthetic title blocks gained a date row for that reason. EV-15B-8G (DeepSeek): raster services require OpenCV (F5), the local vision child gets an allowlisted environment (F4), a failed local-server start no longer deadlocks. Suite 335 files / 5,477 passed / 0 failed. Open: F2, F3, two expected-failure pins (project cell not persisted upright; two values in one cell).

## EV-15B-8F ROTATED SCANS AND THE 8A FINDINGS (2026-11-16, UNRELEASED, for 0.10.1)

Independent review EV-15B-8A (pinned a62bce5) found: F1 the body-tile fallback adopts notes, register, mini-block, stamp and legend shapes as the sheet identity (the EV-15B-7 "never promoted" guarantee and the owner-accepted scope are withdrawn: successor note in `docs/deepseek/reports/EV-15B-7.md`); F2 a vertical-majority crop loses an upright revision; F3 a sideways reference split over two OCR lines is lost; F4 the local vision child inherits the key; F5 raster services reported available without OpenCV. Rotated-scan fix (`OCR_INTEGRATION_VERSION` 1.6.0): two left-edge title-block priors run only when the right-hand priors showed fewer than 3 title-block labels, leave no coverage row when they read nothing and never try deskew; the result score now ranks has-text first, then the reading-frame geometry test, then the raw order test (an upside-down real block had been losing to its garbled 0-degree read). Dev-page evidence (one sample, counts only): one of two previously lost rotated pages now reads at 90 and 180. Suite 333 files / 5,462 passed / 0 failed. F1, F2, F3 open; F4/F5/lock deadlock queued as EV-15B-8G (DeepSeek). The 0.10.1 build stays paused.

## EV-15B-8D OCR IDENTITY GUARD, PAGE-LOCAL (2026-11-16, UNRELEASED, for 0.10.1)

Measured on rasterised dev pages (24 scans, counts only): every wrong scanned identity was the sheet's project number taken as the sheet number, the same wrong value the native engine reads; 0 scan-specific misreads in the sample; rotated (90/180) scans lost 2 of 3 native-correct numbers. `identity_guard` 1.1.0 adds one page-local rule: an OCR-sourced sheet number (title-block or body-tile scope) equal to the same page's own OCR-read `project_number` field is rejected in the effective view (columns unchanged); it reads no other page and never applies to a native number. It closes one of the three wrong pages found; the other two (two values in one cell where the engine picks the job number, also on native; the project value bound to the drawing-number label) remain open. `INDEX_RULE_VERSION` stays 2.9.23 (unreleased). Tool `tools/raster_population.py` now pairs each page with the native reading and reads the effective view. Not verified: rotated-scan identity loss (next), real scanned sets, GUI.

## EV-15B-8 KEY BOUNDARY AND LOCAL-FIRST AUDIT (2026-11-16, UNRELEASED, for 0.10.1)

Owner decision: the AI key/model is parked; the local app must be complete and honest on its own. Audit result in `docs/CAPABILITY_MATRIX_LOCAL_VS_AI.md`. One leak fixed: `start_analysis` (`desktop/src-tauri/src/commands.rs`) gave the credential-carrying bridge to every V1 `heild` request; it now does so only for a cloud request (and the authorised V2 live mode); Rust test `a_saved_key_reaches_only_a_cloud_analysis` pins it. `tests/test_ev15b7_local_without_key.py` also proves a key present without consent equals no key on the V2 step. New DEV measurement tool `bim_review_engine/tools/raster_population.py` (raster copies of dev-export pages; counts only). Queued: EV-15B-8A independent review, 8B coverage-text conversion, 8C raster census. Not verified: saved-key path in the GUI. No 0.10.1 build.

## EV-15B-7 THE LOCAL REVIEW STANDS ON ITS OWN: SCAN IDENTITY, ALL-SERVICES STATUS, NO-KEY PROOF (2026-11-16, UNRELEASED, for 0.10.1)

Owner requirement: the app runs every analysis service it has on its own and an AI key is a separate optional addition. Scanned sheets whose printed number OCR read but identity refused are fixed: the 12 `test_ocr_stage3_real.py` baseline failures are now 0 of 23 (rotated 90/270, mixed native+rotated scan, long identifier, A3 title block, skewed, degraded, provenance). Four defects: the 0/180 read-direction tie (`_label_geometry_score`), title-block priors clipping long identifiers (`TITLEBLOCK_PRIOR_LEFT_FRACTION` 0.50), a bounded body-tile identity fallback (needs >= 2 distinct field labels near the drawing-number label, same authority policy; crosses the old "body OCR never promotes identity" boundary, flagged for the owner), and sideways scans (vertical turns read when 0/180 give tall boxes, stored axis with layout-resolved sign, per-region short-token inheritance). `INDEX_RULE_VERSION` 2.9.23 and `OCR_INTEGRATION_VERSION` 1.5.0 (existing indexes re-queue; cache identity changes). New: `bim_engine/services_status.py`, bridge `services-status`, Rust `services_status` and a Settings "Analysis services" block (real probes, role per service, AI is a separate optional addition); the silent fallback to Basic analysis now shows a toast. Proven without network: local modules import no provider, services status ignores a key, a key present without a content-bound consent equals no key on the V2 step. Phase 5H/5I constants hash rebaselined. Measured: isolated Python 331 files / 5,440 passed / 60 skipped / 0 failed after the rebaseline (1 frozen-hash failure before it), desktop gates, Rust. Declared gaps: scan-versus-native comparison without AI, ~25 English-literal coverage limitations, no census on real scanned sets, no 0.10.1 build. `docs/deepseek/reports/EV-15B-7.md`.

## EV-15B-6 GATES, v19 UPGRADE PROOF, ISOLATED ACCEPTANCE AND OCR WORDING (2026-11-16, UNRELEASED, for 0.10.1)

Full gates measured (isolated Python 328 files, 5,413 passed, 12 baseline failures in `test_ocr_stage3_real`; desktop gates; Rust), v19 upgrade proof on a data copy, and native acceptance on disposable synthetic data. English job phase/messages, the PDF "Reported by" line follows the interface language, the OCR wording never says "disabled"/"not available" for a mere non-use (coverage `cov.ocr.not_run`), and the OCR stage line reports partly-read pages honestly. Declared gaps (native-versus-scan comparison needs AI visual assistance; silent Basic fallback; no all-services health view) are in `docs/deepseek/reports/EV-15B-6.md`. No 0.10.1 build, install or USB copy.

## EV-15B-5 DESKTOP SHOWS THE ENGINE'S ENGLISH TEXT (2026-11-16, UNRELEASED, for 0.10.1)

The desktop now displays the engine's English (`*_en`, `answer`/`warnings`, item `title`/`summary`) when the interface is English and the Icelandic text otherwise; nothing is translated in the desktop. New `desktop/src/engine_text.ts` (typed picker: a misspelt sibling name is a compile error) is used by Results (findings table, issue-group headings, drawing-set block, limitations, assistant answers and items), Review (list, bulk titles, details, reference sides, evidence type) and the project wizard; text that is persisted or sent to the engine keeps the Icelandic value. A finding or plan sentence analysed before 0.10.1 has no stored English and honestly stays Icelandic: Results shows a notice built from the contract's own `english_text` counts and Review shows a one-line hint. The Settings language notice no longer promises Icelandic text and states what stays as it is (older analyses, external-model text, the user's own notes, file and drawing names). `localizeFindingDetail` resolves the English "(kind: …)" marker; search matches English text. New `test:engine-text`; two pinned-source checks follow the text to the catalogues. Gates measured (layout 162/162, ev14c 33/33, i18n parity 1,691 keys, all other desktop gates); native check in the isolated source app on disposable synthetic data (English Review/Results/assistant, fallback case, English PDF through the bridge). Not verified: a fresh analysis started in the app in English and a PDF saved through Save As (EV-15B-6), a 0.10.1 package. See `docs/deepseek/reports/EV-15B-5.md`.

## EV-15B-4d ASSISTANT IN ENGLISH, PART 4: SELECTED-RECORD ANSWERS, FINAL WIRING AND THE INTENT x LANGUAGE MATRIX (2026-11-16, UNRELEASED, for 0.10.1)

The last Icelandic-only answers now render in the requested language. _finding_status_sentence, _finding_evidence_text, _finding_context_answer, _comparison_evidence_text, _comparison_context_answer, _context_answer and _by_id_answer build message trees through a new catalogue, cat_assistant_context.py: the finding severity/status sentences, the located-evidence text (side, page, location, references, recorded basic information, uncertainty), the finding drawings answer, the comparison evidence text, the comparison explain/drawings/admission/open answers, the comparison state and group labels/notes (mirrored from presentation_is.json/presentation_en.json, including the source_conflict/evaluation_error aliases), indings.by_id and every remaining selected-record clarification in nswer_question (not supplied, kind mismatch, mode invalid, a coverage question scoped to one drawing, and the multi-match finding-id clarification). nswer_language in ssistant_info now states the requested language. The payload rule is finished: every nswer_is/warnings_is has its requested-language sibling, item text is localised in inish, the multi-match clarification gains additive questions_en, and the selected-record scope label gains additive label_en. Finding text without an English message is quoted in Icelandic and the English answer states once how many quoted texts have no English rendering; Icelandic never gains that sentence. _VLM_STATUS_LABELS moves to the coverage catalogue and the duplicated dead _freshness_suffix is removed. Icelandic is byte-identical: a 71-case pre-conversion golden (	ests/golden/ev15b4d_assistant_is.json: every context mode for both record kinds, every evidence/status/drawings/admission branch, indings.by_id, the inline clarifications and the published questions on the EV-15B-4a, WP6 and CORE-AI-6 fixtures) with **0 differences**; a 36-pair intent x {is,en} x {full, empty} matrix (18 intents on two standard contracts) asserts every intent against the EV-15B-4a golden, and a cross-golden sweep re-checks all four assistant entries. 153 new tests in the part-4 file and 75 in the matrix file; catalogue snapshot 1,751 -> 1,848; ASSISTANT_VERSION stays 1.4.0. No rule, detection, schema, contract, report or production-data change. Documentation: docs/deepseek/reports/EV-15B-4d.md.

## EV-15B-4c ASSISTANT IN ENGLISH, PART 3: FINDINGS, DRAWINGS, COMPARISON AND CHAIN-MEMBER ANSWERS (2026-11-16, UNRELEASED, for 0.10.1)

The remaining factual assistant answers now render in the requested language. `_findings_answer`, `_pending_answer`, `_review_status_answer`, `_drawing_findings_answer`, `_unresolved_answer`, `_comparison_answer`, `_chain_member_answer`, `_finding_line` and `_comparison_line` build message trees through two new catalogues, `cat_assistant_findings.py` (review-status words, finding line, count/pending/accepted-rejected/drawing-scoped/unresolved sentences, the R-J7 chain-member answer including its finding list, and the drawing item placeholder) and `cat_assistant_comparisons.py` (one comparison line, the comparison count/equal/different/list families, the opening-property coverage note, and the six comparison-group labels). Finding titles quoted in the chain-member answer use the contract's `summary_en`/`title_en`, and the English answer states once how many quoted finding texts have no English rendering and are shown in Icelandic; Icelandic never gains that sentence. Review-status words use the interface vocabulary of `desktop/src/presentation_en.json` (`drawing_set_review_statuses`). `_comparison_summary` gains an additive `group_labels_en` (the interface's `comparison_group_labels`), and `_issue_groups_facts` carries the contract's additive `title_en`/`summary_en`/`subject_en`/`package_context_en` siblings. The drawing item placeholder is localised through `drawing_identifier_en` and applied only to the synthetic "unknown drawing" sentinel, never to a real identifier. Icelandic is byte-identical: a 101-case pre-conversion golden (`tests/golden/ev15b4c_assistant_is.json`: every branch of all nine builders, status labels, line helpers, item projections, and the published questions on the EV-15B-4a, WP6 and CORE-AI-6 fixtures) with **0 differences**. English keeps every hedge: a mechanical advisory is "requiring review, not a confirmed design error", an equal comparison "does not confirm the design as a whole", a zero-comparison answer "does not confirm that the drawing set is defect-free", the R-J7 answer "is not a confirmed design error and does not say whether the number or the drawn length is correct", and absence of a finding is not proof of a clean set. Singular/plural variants avoid English "1 findings" where the count is known. 205 new tests; catalogue snapshot 1,666 -> 1,751; `ASSISTANT_VERSION` stays 1.4.0 (one bump for the assistant series). No rule, detection, schema, contract, report or production-data change. Documentation: `docs/deepseek/reports/EV-15B-4c.md`.

## EV-15B-4b ASSISTANT IN ENGLISH, PART 2: THE OVERVIEW AND COVERAGE ANSWERS (2026-11-16, UNRELEASED, for 0.10.1)

The assistant's two longest and most claim-bearing answers now render in the requested language. `_overview_answer` and `_coverage_answer` build message trees through two new catalogues, `cat_assistant_overview.py` (findings/comparison overview, grid/chain/foundation/opening/property/level blocks, gap line, closing caveats, scope prefix, payload warnings, comparison breakdown and claim qualifier) and `cat_assistant_coverage.py` (coverage labels, page phrases, all four `coverage.ocr` branches, all `coverage.vlm` branches, `coverage.why_not_compared`, every `coverage.limitations` sentence, the engineering-gap labels and the source-freshness suffix); `answer_question` sets `answer_is` from the Icelandic rendering and `answer` from the same message in the requested language for exactly these five intents. `_coverage_facts` now carries the contract's `local_vlm.note_en` sibling, and a new `messages.core.locale_pair` renders a contract-supplied `*_is`/`*_en` pair, so the local-VLM not-run note is English instead of the Icelandic stored note; a contract limitation sentence with no in-process message is still carried with `known()` and is a declared gap. Icelandic is byte-identical: a 127-case pre-conversion golden (`tests/golden/ev15b4b_assistant_is.json`: every overview branch, every coverage label/page phrase, scope warnings, freshness, gap labels, comparison breakdown/qualifier, every OCR/VLM/why-not-compared/limitation branch, and the published questions on the EV-15B-4a, WP6 and CORE-AI-6 fixtures) with **0 differences**, including the former missing space in the "OCR required, none completed" sentence; English keeps every limitation and caveat (coverage is not full, type-level is not a physical instance, investigative observation is not a confirmed defect, an absent finding is not proof of a clean set). 258 new tests; catalogue snapshot 1,503 -> 1,666; `ASSISTANT_VERSION` stays 1.4.0 (one bump for the assistant series). No rule, detection, schema, contract, report or production-data change. Documentation: `docs/deepseek/reports/EV-15B-4b.md`.

## EV-15B-4a ASSISTANT IN ENGLISH, PART 1: ENGLISH QUESTIONS, THE QUESTION CATALOGUE AND REFUSALS (2026-11-16, UNRELEASED, for 0.10.1)

The assistant now understands English questions as well as Icelandic ones, in either interface language. Every intent rule (`interpret_question`, `_context_target_from_question`, `_context_mode_from_question`, `_short_context_followup`, `_context_requested`) gained English stems (for example "how many findings", "what is left to review", "which drawings are missing", "were different dimensions found", "what could the system not review", "was the local VLM used", "chain member", "relate to drawing", "what does finding N say"), and an English question that matches no rule is refused as `unsupported` exactly like an Icelandic one. One real collision was removed: English existential "there" ("how many findings are there?") was in the record-relative deictic vocabulary and turned a count question into a selected-record question; Icelandic "þar" is unchanged. `SUPPORTED_INTENTS` now carries `question_en`/`description_en` next to every Icelandic pair; `assistant_info(locale)` returns the English `question`/`description` for `locale="en"` (the Icelandic catalogue is unchanged) and localises its context note and grounding sentence; the bridge `review-assistant-info` accepts `--locale is|en` and the Rust shell passes `state.locale()`. The refusal, drawing/mark clarification and all ten selected-record context-rejection sentences are catalogue messages (`cat_assistant_core.py`, 20 keys). The payload gains the requested-language siblings `answer` and `warnings`, and finding items gain `title`/`summary`/`uncertainty` (English from the contract's `*_en` when a stored English message exists, otherwise the Icelandic text is carried, never fabricated); every `*_is` field, including `answer_is`/`warnings_is`, is byte-identical to the pre-conversion golden (58 cases: all 18 published questions on a contract with and without findings, refusals, clarifications and context rejections; 0 differences). Answers to the factual questions stay Icelandic here: they are EV-15B-4b..4d. `ASSISTANT_VERSION` 1.4.0 (one bump for the whole assistant series); catalogue snapshot 1,483 -> 1,503; 117 new tests; the pinned version in `tests/test_wp6_review_assistant.py` and `desktop/scripts/assistant_contract_test.mjs` updated. No rule, detection, schema, stored-byte or production-data change. Documentation: `docs/deepseek/reports/EV-15B-4a.md`.

## EV-15B-3d PDF REPORTS IN ENGLISH: AI SECTION, INPUT ACCOUNTABILITY, MANAGEMENT REPORT AND FOOTERS (2026-11-16, UNRELEASED, for 0.10.1)

The PDF reports can now be produced in English, part 4 of 4. The AI/provider-origin section (`_ai_section`: every configured/attempted/used/unknown state, its table rows, HTTP/parse accounting, token/cost rows, the authorisation row and the fixture callout), the input-accountability section (`_input_accountability_section`: heading, caveat, 20 count rows, the deviation table and its overflow line), the whole management report (`_management_body`: overview table, V2 execution line, the coverage paragraph and every coverage block, the comparison summary with the revision/stale notes, the grid and project-property sentences, the package-review sentence, the finding count line, the subject/category tables, the R-J7 and cross-view sections, the package table, the example captions, and the limitations section) and the report chrome (`_finish_report` titles, Verkís meta labels, banners and footers, the "Bls. X af Y" page marker) now render through two new catalogues: `cat_report_ai.py` (44 keys) and `cat_report_management.py` (132 keys). The management report is claim-bearing: the English keeps "Zero suggestions is not a clean engineering review", "the number of comparisons is not the number of confirmed defects", the package "not a confirmation that a document is missing" wording, "type-level ... not a confirmation about an individual concrete element or column", the human-review statement and the closing "An engineer must review every finding ... not an approval, certification or design declaration". Icelandic output is byte-identical: 30 pre-conversion branch cases (all AI states, accountability with and without the overflow line, 17 management variants including V2 failure/paused, grid plain/value-independent, no comparisons, stale-only, unclassified subjects, subject/chain/cross-view overflow, examples, unknown package category, and four footer variants) with 0 differences, and both report kinds on the phase-5D fixture with 0 differences. The drawing-set-review failure reason, the file-level report warnings and the page marker are localised too. `REPORT_VERSION` stays 1.5.42 (bumped once in 3a for the whole English report); no schema, rule, bridge, desktop or Rust change. Catalogue snapshot 1,307 -> 1,483. Remaining declared gaps: coverage limitation sentences produced by `detection.py`/`adaptive_analysis.py`, provider/VLM finding text as received, and the cross-revision fixture excluded from the golden for its random PDF `/ID`s. Documentation: `docs/deepseek/reports/EV-15B-3d.md`.

## EV-15B-3c PDF REPORTS IN ENGLISH: COVER, ISSUE GROUPS, PACKAGE REVIEW AND FINDING BLOCKS (2026-11-16, UNRELEASED, for 0.10.1)

The PDF reports can now be produced in English, part 3 of 4. The cover, the two management/finding summary helpers (`_finding_counts`, `_comparison_subject*`), category rows, the occurrence index, the issue-group section, the drawing-set/reference section and the finding/evidence blocks (including the R-J7 chain-member, cross-view and cross-revision blocks) render through three new catalogues: `cat_report_cover.py` (cover rows and scope line), `cat_report_findings.py` (issue groups, occurrence index, package review, finding block and evidence) and `cat_report_presentation.py` (category, severity, confidence, review-status, evidence, issue-class and drawing-set labels). The English vocabulary is the interface's own: severity/confidence/category/review-status/issue-class come from `desktop/src/i18n_en.ts` (the categories are not present in `presentation_en.json`), the drawing-set availability/evidence/review labels mirror `desktop/src/presentation_en.json`/`presentation_is.json`, and the Icelandic side stays the report's existing `*_IS` constants and `presentation_is` calls. Icelandic output is byte-identical: 37 pre-conversion branch cases (cover, summaries, issue groups, package review, finding/evidence blocks, cross-view/revision, images) with 0 differences, and both report kinds on the phase-5D fixture with 0 differences. English keeps every advisory/type-level claim: the package section "asserts neither that a reference is a mandatory delivery nor that a design is wrong", an issue is not "each an independent design defect", a reference is "not confirmed evidence on the target drawing", and a revision difference is "not a confirmed design defect" requiring human engineering review. `REPORT_VERSION` stays 1.5.42 (bumped once in 3a for the whole English report). Catalogue snapshot 1,001 -> 1,307. The AI section, input accountability, the management narrative and the PDF footers/headers remain Icelandic until EV-15B-3d; the drawing-set failure reason and provider/VLM finding text stay as declared gaps. Documentation: `docs/deepseek/reports/EV-15B-3c.md`.

## EV-15B-3b PDF REPORTS IN ENGLISH: COMPARISON TEXT AND THE TECHNICAL REPORT BODY (2026-11-16, UNRELEASED, for 0.10.1)

The PDF reports can now be produced in English, part 2 of 4. The comparison helpers (`_coverage_page_text`, `_cmp_reading`, `_cmp_side_label`, `_cmp_duplicate_submission`, `_cmp_grid_correspondence`, `_cmp_location`, `_cmp_basis`, `_cmp_detail_pairs`) and the technical report body rendered by `render_report` take a locale; the new catalogues `cat_report_comparison.py` (label vocabulary mirrored from `desktop/src/presentation_is.json`/`presentation_en.json`, the row labels and the comparison sentences) and `cat_report_body.py` (summary, coverage, scope, project, drawing-set, comparison tables, finding-group headings and limitations heading) render English. The Icelandic path still reads `presentation_is` for every shared label and `*_IS` constants for the body, so Icelandic output is byte-identical: 64 pre-conversion comparison-branch cases with 0 differences, and both report kinds on the phase-5D fixture with 0 differences. English wording keeps every advisory/type-level claim: a possible difference stays a "possible inconsistency" (never "error"), "not a confirmed design defect", "not a confirmed physical grid line", "not engineering approval", and "not counted in current totals" for stale comparisons. `REPORT_VERSION` stays 1.5.42 (bumped once in 3a for the whole English report). Catalogue snapshot 528 -> 1001. Cover, summaries/issue groups, package review, finding blocks and the AI section stay Icelandic until EV-15B-3c/3d; the `_input_accountability_section`, package-review and AI text called from the body remain Icelandic (declared). Documentation: `docs/deepseek/reports/EV-15B-3b.md`.

## EV-15B-3a PDF REPORTS IN ENGLISH: LOCALE INFRASTRUCTURE, FINDINGS, LIMITATIONS AND EXECUTION STATUS (2026-11-16, UNRELEASED, for 0.10.1)

The PDF reports can now be produced in English, part 1 of 4. `collect_report_data` builds the contract with `locale=ReportOptions.locale`, adds `title_en`/`summary_en`/`detail_en`/`uncertainty_en` to every report finding through `EnglishResolver` (the same fields and the same stored-message rule the contract uses), and carries the contract's `english_text` block plus the same classification restricted to the report's findings. `_limitations`, `_v1_visual_limitation_lines`, `_provider_limitation_lines`, `_execution_status_projection`, `_v1_visual_callout`, `_provider_mode_label` and `_source_verification_callout` render through the new catalogues `cat_report_limitations.py` (62 keys) and `cat_report_status.py` (61 keys) via a `_t(source, message)` helper; the coverage-gap composition now tracks "partial" structurally instead of testing the Icelandic prefix. In English mode a finding block prints the stored English text when one exists and the Icelandic text otherwise, and the detailed report states once before the finding groups how many report findings are shown wholly or partly in Icelandic. The module sets no PDF metadata and therefore adds no `/Lang` entry. Icelandic output is byte-identical: 115 pre-conversion text cases (0 differences) and both report kinds on the phase-5D fixture (0 differences; the cross-revision fixture is excluded from the golden because its random PDF /IDs change the printed revision orientation and evidence-line order, and its report content is covered by the existing cross-revision PDF test and the deterministic limitation branches). `REPORT_VERSION` 1.5.42; 236 new tests; catalogue snapshot 405 -> 528. Cover, summaries, comparison text, issue groups, package review, finding-block labels, the AI section and the assistant stay Icelandic until EV-15B-3b..3d; the `_drawing_set_review` failure reason and the coverage limitations produced by unconverted modules remain Icelandic (declared). Documentation: `docs/deepseek/reports/EV-15B-3a.md`.

## EV-15B-2b ADAPTIVE-CONTROL COVERAGE SENTENCES IN ENGLISH, AND THE "SEGMENT DIMENSION" TERM (2026-11-16, UNRELEASED, for 0.10.1)

Adaptive-plan coverage text is now bilingual. `adaptive_analysis._plan_limitations` builds its four stored limitation sentences from the new `cat_adaptive` catalogue (raster/mixed pages, unassociated dimension annotations, unknown discipline, unsupported R-C1/R-G1) and records each message with `Msg.icelandic()`, so the stored plan JSON keeps exactly the same Icelandic bytes; `record_adaptive_plan` flushes the registered messages into the append-only `message_index` in the same append, so a plan written by 0.10.1 has English even when the run produced no findings. `plan_limitations_for_contract(plan, locale=, english_resolver=)` renders the computed "Aðlögunarstýring: ..." and duplicate-dimension sentences in the requested language and resolves the stored plan limitations through the message index, falling back to the stored Icelandic text (never a guessed translation) for plans written before 0.10.1; `review_contract.build_review_contract` threads its locale and resolver into it. The two adaptive-control failure limitations in `detection.py` (planning failed, outcome recording failed) are catalogue messages too. English terminology: `cov.chain_member.examined/advisory` now say "segment dimension" (not "partial dimension"), and `glossary.gl.segment_dimension` fixes the term. Icelandic is byte-identical (11 pre-conversion goldens, 0 differences); 23 new tests, including a fresh-process read that proves English resolves from `message_index`; catalogue snapshot 396 -> 405. No rule, logic, fingerprint, schema or version change (`CONTRACT_VERSION` 1.69.0, `COVERAGE_VERSION` 1.30.0, `ADAPTIVE_ANALYSIS_VERSION` 1.0.0). Documentation: `docs/deepseek/reports/EV-15B-2b.md`.

## EV-15B-2 BILINGUAL ENGINE TEXT: COVERAGE, CONTRACT NOTES AND EVIDENCE LABELS (2026-11-16, UNRELEASED, for 0.10.1)

Computed-on-read engine text now follows the interface language. `analysis_coverage.build_coverage_summary(..., locale=)` renders every Icelandic limitation sentence it owns through the new `cat_coverage` catalogue (20 keys; the limitations that were already English keep their bytes); `review_contract._source_freshness` and the contract `notes` render their source-freshness, verification and adaptive-plan texts through `cat_contract` (12 keys); `drawing_evidence` renders the seven reference-resolution labels and eight reference-context notes through `cat_evidence`; `visual_reporting` adds `assessment_en` for the five advisory assessment labels; `drawing_set_review` exposes `*_en` siblings for category titles/descriptions, group title/summary/checked/why/resolve text and its six limitations (new `dsr.category.*`/`dsr.limit.*` keys); `project_metadata` renders the nine field labels, six local-OCR notes and five warnings through `cat_metadata` and exposes `label_en`/`note_en`/`warnings_en`. The contract additionally exposes additive `title_en`/`summary_en`/`subject_en`/`package_context_en` on `finding_issue_groups`, `reason_en` on comparisons and `note_en` on the local-VLM projection; `resolution_label_en`/`evidence_note_en` travel with the evidence entries. The bridge `project-metadata` and `project-metadata-ai` commands accept `--locale` (default `is`) and the Rust shell passes `state.locale()` for `draft_project`/`draft_project_ai`. Icelandic output is byte-identical: 27 golden cases captured before the conversion (`tests/golden/ev15b2_text_is.json`) and 0 differences; `locale="en"` is covered by 42 new tests; unknown locales fall back to Icelandic. No rule, logic, schema, version or stored-byte change; `CONTRACT_VERSION` stays 1.69.0, `COVERAGE_VERSION` 1.30.0. English in the coverage sentences added by `detection.py`/`adaptive_analysis.py` and the drawing-set `technical_reason` codes is unchanged (declared gaps). Documentation: `docs/deepseek/reports/EV-15B-2.md`.

## EV-15B-1c BILINGUAL ENGINE TEXT: REMAINING PERSISTED PRODUCERS (2026-11-16, UNRELEASED, for 0.10.1)

The remaining persisted-finding producers now build their text from the message catalogue: `opening_schedule.py` (R-J3), `foundation_pads.py` (R-J2), `dimension_chain.py` (R-J1), `dimension_chain_member.py` (R-J7), `v2_finding_materialization.py`, the read-time group text of `bulk_review.py` and `drawing_set_review.py`, and the three stored `type_level_scope_note_is` variants of `native_dimension_comparison.py` (new `cat_opening_schedule`, `cat_foundation`, `cat_dimension_chain`, `cat_chain_member`, `cat_bulk_review`, `cat_drawing_set_review`, `cat_v2_materialization`; 108 new keys; catalogue snapshot 187 -> 295). Every one of the five finding fields renders Icelandic byte-identically and gains English; the rule-definition titles stay literals with a drift guard. `CONTRACT_VERSION` stays 1.69.0: the additive `type_level_scope_note_en` sibling is exposed on the finding projection and the comparison projection (None before 0.10.1). Provider/VLM text (`visual_controller`, `visual_discovery`) and candidate payload text stay as received and keep `*_en` null; the `skill_evidence` skill title is a skill-registry definition, not finding text. No rule logic, fingerprint, schema, version or score change. Evidence: `EV15B_TEXT_DUMP` census on 13 focused test files against a clean `git archive HEAD` copy, 523 findings / 140 distinct, **0 differences**; 17 branch goldens (`tests/golden/ev15b1c_finding_text_is.json`); the four sweep fixtures store 2 + 3 + 1 + 2 findings with **english_complete = findings and icelandic_only = 0**; 47 new tests. Documentation: `docs/deepseek/reports/EV-15B-1c.md`.

## EV-16B-2 REVIEW WORKSPACE WIDTH BUDGET (2026-11-15, UNRELEASED, reviewer-coded)

Desktop TypeScript/CSS only; no engine, Rust, schema or version change. EV-16A2 measured each viewer at 136-229 px (1180-1366) and 270 px at 1536. (1) Until the user chooses a layout, a centre column narrower than 640 px (`NARROW_CENTER_PX`, `src/split_layout.ts` `effectiveMaximize`) shows ONE drawing (the source) and the segmented control offers the other drawing and side-by-side; an explicit choice or a carried maximise always wins, an unmeasured (hidden) column never forces one drawing, and at least one viewer is always visible. (2) The viewer toolbar compacts by its own pane width (`container-type` on `.drawing-pane`, `@container drawing-pane (max-width: 360px)`): 26 px buttons, tighter gaps, no zoom percentage; measured two toolbar rows in one-drawing panes (EV-16A2: 6-9 rows). (3) The finding-navigation bar compacts by its own width: below 420 px the back button keeps only its arrow (tooltip and `aria-label` carry the words). `test:split-layout` covers the decision; `test:layout:browser` asserts the untouched default per size (1 drawing at 304/490/572 px, 2 at 956 px), at most three toolbar rows and the existing maximise/counter/title invariants. The left/right layout buttons carry words (existing keys) so the second drawing is discoverable. See `docs/deepseek/reports/EV-16B-2.md`.

## EV-16B-1 MECHANICAL UI FIXES FROM EV-16A/EV-16A2 (2026-11-15, UNRELEASED)

Desktop TypeScript/CSS only; no engine, Rust, schema or version change. Ten defects measured by EV-16A/EV-16A2 are fixed: (1) the review workspace's maximise sequence now sets both panes' `display` and `flex` and the splitter in every branch, so "maximise right" after "maximise left" no longer leaves both viewers blank (pure `src/split_layout.ts`, `scripts/split_layout_test.mjs` walks left→right→side-by-side→left→right); (2) the previous-decision banner is a vertical stack (`.callout.previous-decision`) instead of a four-column flex row; (3) `.finding-nav .progress-text` is `nowrap`/`flex:none` and the nav wraps its own controls, so "1 af 1" stays one line at 1180–1920; (4) the pane title's ellipsis is on the inner `.pane-title-text` span, the icon is `flex:none`, and the full label stays in the tooltip (at 1366 the box is 96 px with an ellipsis, at 1920 the 186/180 px box fits); (5) the context-only evidence badge wraps to two lines instead of clipping; (6) `displayPath()` strips a leading `\\?\` (and `\\?\UNC\` → `\\`) for display only and `shortenPath()` uses it; project paths now render one line with an ellipsis and the full path in `title` (`scripts/format_test.mjs`); (7) `--text-faint` is now `#616e83` (light) / `#7d8ca2` (dark), measured 4.56:1 and 4.63:1 at worst against the app/surface/surface-2/inset backgrounds, asserted in `test:layout`; (8) the no-project Results body is a real second sentence (`results.noProjectBody`, Icelandic and English); (9) the project wizard no longer derives a work package from the first segment of `drawing_type`; it stays empty unless the draft has an explicit `work_package` field (no stored value is rewritten); (10) `layout_browser_check.mjs` uses `checkVisibility(...)` instead of `offsetParent !== null`, carries a synthetic off-screen positive control that must be reported unreachable, and adds a selected-finding review state at 1180x720, 1366x768, 1536x864 and 1920x1080 asserting no page horizontal overflow, a one-line counter, non-clipped/ellipsized-and-titled pane titles and 2/1/1/2 visible panes across the maximise sequence. Final gates: typecheck, `test:layout` 162/162, `test:layout:browser` 0 failures at all sizes with the positive control, `test:split-layout`, `test:format`, `test:i18n-parity` (1,689 keys), `test:language-switch`, `test:review-draft`, `test:review-list`, `test:previous-decision`, `test:viewer-focus`, `test:ev14c` 33/33, `test:wizard`, `test:localization`. Native isolated source Tauri/WebView2 (synthetic EV-16A2 data under `%TEMP%`, one `http://127.0.0.1:1420/` target): `review_finding` and `previous_decision` captured at 1366x768 and 1920x1080 in Icelandic and English, before/after screenshots under `%TEMP%\kilo\ev16b1\shots\` (banner 277x179 at 1366, no horizontal scroll, counter one line). Not verified: a genuine 0.10.1 package or installed GUI. See `docs/deepseek/reports/EV-16B-1.md`.

## EV-15B-1b BILINGUAL ENGINE TEXT: DIMENSION AND PROPERTY TEXT (2026-11-15, UNRELEASED, for 0.10.1)

The persisted finding text of `skill_dimension.build_dimension_candidate` (the base candidate that `native_dimension_comparison._enrich_candidate` extends), `project_property_consistency.py` and `opening_property_consistency.py` (R-J4) is now built from `bim_engine/messages/cat_skill_dimension.py`, `cat_project_property.py` and `cat_opening_property.py` (56 new keys; `gl.prop.height`, `gl.prop.marked_transverse_extent`, `gl.prop.level_elevation`, `gl.prop.concrete_cover`, `gl.property.generic`, `gl.basis.fabrication`, `gl.basis.hole` added to `glossary.py`). Every one of the five finding fields renders Icelandic byte-identically and gains English. The R-J4 finding title now comes from the catalogue while the static rule definition keeps its literal (a guard test ties the two); evidence-ref note strings, evaluation reasons and the rule description stay Icelandic for EV-15B-2. No rule logic, fingerprint, schema, rule/skill version, `RULE_SET_VERSION`, `INDEX_RULE_VERSION` or `CONTRACT_VERSION` change. Evidence: `EV15B_TEXT_DUMP` census on 16 focused test files against a clean `git archive HEAD` copy, 281 findings / 184 distinct, **0 differences**; 26 branch goldens (`tests/golden/ev15b1b_finding_text_is.json`) captured before conversion; the three named standard fixtures (`core3b`, `core3a`, `generalization_4a`) store 12 + 8 + 5 texts, all resolving with **0 untranslated fragments**; 61 new tests. Documentation: `docs/deepseek/reports/EV-15B-1b.md`.

## EV-15B-1a BILINGUAL ENGINE TEXT: CORE RULE TEXT (2026-11-15, UNRELEASED, for 0.10.1)

The persisted finding text of `rules.py`, `level_consistency.py` and `duplicate_dimension.py` is now built from the message catalogue (`bim_engine/messages/cat_rules.py`, `cat_level_consistency.py`, `cat_duplicate_dimension.py`; 70 new keys, `gl.unknown` and the language-aware `gl.list.and` in `glossary.py`). Every one of the five finding fields (`title_is`, `summary_is`, `detail_is`, `reviewer_action_is`, `uncertainty_is`) renders Icelandic byte-identically and gains English; the static rule definitions (`title_is`/`description_is` class attributes) are deliberately untouched. No rule logic, fingerprint, schema, `RULE_SET_VERSION`, rule version, `INDEX_RULE_VERSION` or `CONTRACT_VERSION` change. Evidence: `EV15B_TEXT_DUMP` census on 30 focused test files, 409 findings / 283 distinct, **0 differences** before/after; 15 branch goldens (`tests/golden/ev15b1a_rule_text_is.json`) captured before conversion; 36 new tests (parity, English, denial guard, glossary, persistence). Two EV-15B-0 pinned coverage counts changed from 2 to 3 because the synthetic revision run's R-E1 finding now also resolves in English (no assertion weakened). Documentation: `docs/deepseek/reports/EV-15B-1a.md`.

## EV-15B-0 / EV-15B-2-0 BILINGUAL ENGINE TEXT: MECHANISM (2026-11-15, UNRELEASED, for 0.10.1)

Owner decision 2026-11-15: finish the Icelandic/English toggle end to end. `bim_engine/messages/` is a language-independent message catalogue (`Msg(key, params)`, `define`, `join`, `known`, glossary, `cat_native_comparison`); Icelandic renders byte-identically to the former f-strings, English is a presentation of the same facts. **Schema v19 (additive):** table `message_index(text_sha256, msg_json, catalog_version, created_at)` maps the SHA-256 of an exact Icelandic finding text to its message; written append-only inside the finding upserts (a gap-free message replaces a row that still embeds an untranslated fragment; a rolled-back transaction requeues its rows); the resolver attaches English only when the stored message still renders exactly the stored Icelandic text. `CONTRACT_VERSION` 1.69.0: `title_en/summary_en/detail_en/uncertainty_en` next to each finding's `*_is`, top-level `english_text` coverage and `locale`. `build_review_contract`, `answer_question` and `ReportOptions` take `locale` ("is" default); the Rust shell passes the persisted interface language through the bridge `--locale` flag. Pattern conversion: `native_dimension_comparison._enrich_candidate` (13 branch goldens byte-identical; before/after text census 0 differences on 153 findings in 10 test files; `tests/conftest.py` `EV15B_TEXT_DUMP` + `tools/ev15b_text_census_compare.py`; `tools/ev15b_catalogue_snapshot.py` freezes key templates). The previously stored text is not rewritten: findings analysed before 0.10.1 have no row and stay Icelandic in English mode. A 0.10.1 migration makes a project unreadable by 0.10.0 (the verified pre-migration backup is the way back). Gates: isolated suite 3,850 passed / 38 skipped / 12 failed (the 12 known `test_ocr_stage3_real` cases), Phase 5H/5I manifest hashes of `constants.py` rebaselined, desktop typecheck and `test:ev14c`, cargo 192 + 3, `build_release.ps1 -ValidateOnly -Version 0.10.1`. Not verified: native GUI, real-data census, English wording sign-off by the owner. Docs: `docs/EV-15B_BILINGUAL_ENGINE_TEXT_DESIGN.md`, `docs/EV-15B_CONVERSION_GUIDE.md`, `docs/deepseek/reports/EV-15B-0.md`.

## 0.10.0 BUILD SCRIPT PIN (2026-11-15, UNRELEASED)

The first 0.10.0 release build stopped before producing any artifact: `build_release.ps1` pinned the staged engine's assistant intent count at 17, but the engine has had 18 intents since the R-J7 chain-member intent (the same stale pin as in `assistant_contract_test.mjs`, fixed earlier). The pin is now 18. No artifact or manifest was written by the failed attempt; the version files were restored.

## 0.10.0 UPGRADE PROOF ON A COPY OF THE LIVE DATA (2026-11-15, UNRELEASED)

`UPGRADE_PROOF_0.10.0.md`: the 0.10.0 source opened all 16 projects, Results and Drawing Review on a copy of the 0.9.7 data root; no content change in any of 18 databases (logical digest of every table identical, integrity ok), live root strictly unchanged. Fresh analysis, 0.9.7 read-back and the resumable-run notice NOT RUN (reasons in the document). A first walk used the registry's absolute paths and therefore touched the live databases read-only (only `-shm` mtimes changed); recorded in the document.

## 0.10.0 FREEZE GATES (2026-11-15, UNRELEASED)

Full gates at the frozen commit pass against the recorded baseline (details in `docs/BASELINE_TEST_FAILURES.md` successor note 4). `desktop/scripts/layout_browser_check.mjs`: the review-interaction check no longer expects the retired confirm dialog; it asserts that a dirty draft refuses selection, then discards and switches (test-only change).

## EV-15A-N-R - REVIEW OF THE NATIVE DEV ACCEPTANCE AND REVIEWER CORRECTIONS (2026-11-15, UNRELEASED)

Accepted with recorded limits. Reviewer corrections after the native run: the Settings overlay closes only for a click on the backdrop itself (it closed on every bubbled click since 0.9.7), the project-list title is the key `projects.listTitle` (Icelandic value unchanged, 1,688 keys), the review pane titles have a full-text tooltip and shorter English text (they clipped in both languages), with regression assertions in `desktop/scripts/language_switch_safety_test.mjs`. These corrections are verified by the 18 desktop gates and a built-in-browser check, not natively; cases 16 and 17 were NOT RUN; case 14 is in-session only. No engine, Rust, schema or version change.

## EV-15A-N - NATIVE DEV UI ACCEPTANCE OF THE LANGUAGE SWITCH (2026-11-15, UNRELEASED)

Native acceptance of EV-15A/EV-15A-F in an isolated source Tauri/WebView2 app (dedicated `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` under `%TEMP%\kilo\ev15`, exactly one `http://127.0.0.1:1420/` target, synthetic drawings only). Icelandic first launch and switch back, English after a full restart, draft preservation and abort on a failed draft flush, stored credential/path immunity, a carried previous decision confirmed with the Icelandic provenance note in SQLite, both PDF reports in both interface languages, and the EV-14G F2/F3/F4 fixes all behaved as claimed. One bounded correction: the Settings drawer is mounted inside an overlay whose click handler closes it, so the in-place "unsaved settings" notice of EV-15A-F was never visible (the drawer vanished on the language click) and "Cancel" kept nothing. The three language handlers (choice, Cancel, Switch anyway) now stop that one bubbled click (`stopBubbledDrawerClose` in `language_switch.ts`), and `test:language-switch` guards it; native re-run then showed the notice, a cancel that keeps both fields, and a working "Switch anyway". Reported but not fixed (outside the bounded-correction scope): `Verkefnalisti (N)` and the dev-only V2 DEV page stay Icelandic in English mode, and the two Review pane titles are ellipsized in English. Case 16 (status-less carry entry) and case 17 (resume notice) were not constructible in the native session and are recorded as NOT RUN. Desktop gates re-run: typecheck, layout 147/147, localization, i18n-parity (1,687 keys), language-switch, ev14c 33, settings-remove, review-draft, previous-decision, analysis, analysis-copy, assistant-context; `npm run build` succeeded; no Rust, engine, schema, version or Icelandic value changed. See `docs/deepseek/reports/EV-15A-N.md`.

## EV-15A-F - LANGUAGE SWITCH SAFETY (2026-11-15, UNRELEASED)

Code fixes for the four known EV-15A gaps, desktop TypeScript only (no Rust, engine, schema or version change). A language click in Stillingar now checks the drawer for unsaved input first: an edited Python path or engine directory (compared trimmed, exactly as the save action stores it) or a non-whitespace API-key field shows an in-place notice with "Hætta við"/"Cancel" and "Skipta samt"/"Switch anyway"; only the second proceeds, and the notice disappears on cancel or a re-render. The API-key text is read for dirtiness only and is never stored, copied or toasted. `flushPendingReviewDraft()` now returns a boolean, and the switch flushes the review draft BEFORE saving the locale, so a draft that could not be stored aborts the switch with an error toast and leaves both the persisted locale and the running language unchanged (a dirty draft whose debounce write already failed is still attempted). The resume toast keeps its pinned Icelandic source sentence for `layout_contract_test.mjs` and gains an English branch (`state.resumeRequested`); assistant suggestion chips now display the interface language (`t`) but still send the Icelandic question (`tIs`), moved to `desktop/src/assistant_examples.ts`; the dirty guard and the switch sequence live in the new pure `desktop/src/language_switch.ts`. Five new i18n keys in both tables (1,687 keys, parity checked). New `test:language-switch` (dirty cases, abort on flush/save failure, resume-toast branch, chip rule). Native GUI not run. See `docs/deepseek/reports/EV-15A-F.md`.

## EV-15A - LANGUAGE TOGGLE FOR THE DESKTOP INTERFACE (2026-11-15, UNRELEASED)

The desktop interface can now be shown in Icelandic (default) or English, chosen with a two-option control in Stillingar / Settings. `desktop/src/lang.ts` holds the active language (`normalizeLang` accepts only exactly `"en"`; a missing, empty or invalid value is Icelandic), the persisted preference is the existing `locale` settings field, and `desktop/src-tauri/src/settings.rs` now accepts only `is`/`en` in `save_user` (`valid_locale`), keeping the persisted value for anything else. Boot reads the locale before the first render and sets `document.documentElement.lang`. `desktop/src/i18n_en.ts` carries an entry for every Icelandic key (1,683 keys), `t()` follows the active table and falls back to Icelandic then to the key, and the new `tIs()` always returns Icelandic for text that is persisted or sent (review confirmation note, assistant questions, report `generated_by`). `presentation.ts` selects `presentation_en.json` or the unchanged `presentation_is.json` at call time; a `marker_detail_prefix` key was added to both files. Hardcoded Icelandic in `format.ts`, `nidurstodur.ts`, `verkefni.ts`, `state.ts`, `presentation.ts` and `teikningayfirferd.ts` moved into `i18n.ts` keys whose Icelandic values are identical to the previous text; `views/pilot.ts`, `views/v2dev.ts` and `demo.ts` are not reachable in the installed release and were left alone. Number and date formatting follows the language (English: `,` thousands, `.` decimal, English month names, `at`); Icelandic output is unchanged. The switch saves the locale, flushes a pending review draft and reloads the window, because the shell DOM is built once and has no live re-render path. Findings, coverage sentences, both PDF reports, the assistant and bridge errors remain Icelandic (EV-15B). New `test:i18n-parity` (key set, placeholders, presentation key paths, `normalizeLang`, fallback, `tIs`, no Icelandic-only letters) and glossary checks. No engine, schema, `CONTRACT_VERSION`, `INDEX_RULE_VERSION` or report version change. See `docs/deepseek/reports/EV-15A.md`.

## EV-14G - RELEASE FIX PHASE 2/2, DESKTOP TYPESCRIPT (2026-11-15, UNRELEASED)

Release fix phase for the four confirmed EV-14C desktop findings plus three observations. `PreviousDecision.status` is `string | null` (the engine emits `null` for a `chain_gap` carry entry) and "Nota sem drög" is offered only for a known review status (`unreviewed/open/accepted/rejected/resolved/deferred`): a null, empty or unknown status keeps the banner and its reason text but renders no prefill control, while `rejected`/`resolved` still prefill as before and every confirm rule is unchanged. A discarded draft now stays discarded when `localStorage.removeItem` throws (denied origin/quota): a per-key "discarded this session" marker in `state.ts` stops `resetReviewDraft` from reloading it, the marker is cleared by the next successful draft or decision save, and the stale stored copy expires by the existing 14-day TTL; `clearDraft` reports a failed removal instead of swallowing it. A rapid A→B project switch no longer lets A's late selection continuation act on B: `selectProject` returns after its awaited reads when the project is no longer selected, and `reconcileAbandonedVisual`/`reconcileAbandonedRun` fetch their own status for the project instead of reading the shared projection, re-checking the selection immediately before each bridge write and before the toast (cost: two extra local status reads per project open when no job is active). AI-key removal uses a separate confirming control: the first click arms and hides the arming button, the confirm button is disabled for 600 ms after arming, and the 8-second timeout and re-render disarm are unchanged. A null/empty contract response now shows the fixed Icelandic sentence (`error.contractShape`) and keeps the raw JavaScript text in `console.error`, while a localized shell message still reaches the operator; the resume notice states that resuming re-indexes (`analysis.resumeReindex`). Non-finite R-J7 values (EV-14F, now `null`) render as `—` through `formatMm`/`formatMmWithUnit` in `format.ts` (moved out of the view so it is unit-testable) and `extension_line_boxes` is nullable in the UI type. The EV-14C probe harness is a gate (`npm run test:ev14c`): `EXPECTED_DEFECTS` is empty, 33 probes pass. No version, schema, engine, bridge or Rust change. See `docs/deepseek/reports/EV-14G.md`.

## EV-14F - RELEASE FIX PHASE 1/2, PYTHON ENGINE (2026-11-15, UNRELEASED)

Release fix phase for the confirmed EV-14A/EV-14B Python findings. `R-E1` 3.3.2: when one printed number has two or more unread-project pages, the number is no longer split by project; it is reported once, unscoped, with `comparison.unknown_project_pages` set to the unread count (one unread page still joins every project group; unsplit groups and split groups with at most one wildcard keep their fingerprints). `RULE_SET_VERSION` 3.19.2. The EV-14A F2 xfail is rewritten as documented behaviour (an overall-owned sub-extent alternative is a nested overall/member relation; a member-only alternative stays a conflict by design) with `duplicate_dimension.py` unchanged. The two EV-14A probes are non-vacuous: the fuzz asserts how many rows reach the classifier (74 of 220 observed; the original probe was 0 of 220 and proved nothing) and the determinism probe asserts at least three rules fire (R-E1, R-H1, R-I1). Non-finite persisted R-J7 numbers become `null` in the chain-member projection and `—` in `_mm_display`, so the contract is strict JSON and both report kinds render (`CONTRACT_VERSION` 1.68.1). The detailed report prints only the source folder NAME in `Heimildamappa` (drive root and UNC root print `—`) and carries every coverage limitation in its final limitations section (`REPORT_VERSION` 1.5.41). Registered source lookup rejects a drive-relative component and refuses a junction that resolves outside the source root. Engine-side recovery commands are proved, through the bridge on a disposable database, to leave `paused`, `stopped`, `completed` and `failed` runs and a running run with a live lease byte-identical; an abandoned running run is still reconciled. Pinned Phase 5H/5I constants hash refreshed. `INDEX_RULE_VERSION` 2.9.22 and schema v18 unchanged; no desktop file changed. See `docs/deepseek/reports/EV-14F.md`.

## EV-15A-F-R - REVIEW OF THE LANGUAGE SWITCH SAFETY FIXES (2026-11-15, UNRELEASED, DOCUMENTATION ONLY)

Reviewer acceptance of EV-15A-F after reading the new switch module and the settings/state/Results diffs and re-running 20 desktop scripts. EV-15A-N (native DEV acceptance before the freeze) is released.

## EV-15A-R - REVIEW OF THE LANGUAGE TOGGLE (2026-11-15, UNRELEASED, DOCUMENTATION ONLY)

Reviewer acceptance of EV-15A with known defects (unsaved Settings input dropped by the reload, silent draft-flush failure, one Icelandic resume toast, Icelandic assistant example chips). Verified: no Icelandic value changed, `locale` accepts only `is`/`en`, persisted and sent text stays Icelandic, desktop gates and `cargo test` pass. EV-15A-F (code fixes) is released; EV-15A-N (native DEV acceptance before the freeze) follows it.

## EV-14G-R - REVIEW OF THE DESKTOP FIX PHASE (2026-11-15, UNRELEASED)

Reviewer acceptance of EV-14G after reading the state/settings diffs and re-running 22 desktop scripts. The reviewer also corrected the stale pins of `desktop/scripts/assistant_contract_test.mjs` (18 assistant intents including `findings.chain_member`, ASSISTANT_VERSION 1.3.21); `npm run test:assistant` joins the release gate list. EV-15A (language toggle for the interface) is released.

## EV-14F-R - REVIEW OF THE ENGINE FIX PHASE (2026-11-15, UNRELEASED, DOCUMENTATION ONLY)

Reviewer acceptance of EV-14F after reading the full production diff and re-running the focused gate (176 passed, 2 skipped). The Python fixes of the release review are in: R-E1 3.3.2, non-finite R-J7 values to null, the detailed report prints the source folder name only and carries every coverage limitation, drive-relative source paths are rejected, RULE_SET_VERSION 3.19.2, CONTRACT_VERSION 1.68.1, REPORT_VERSION 1.5.41 (INDEX_RULE_VERSION 2.9.22 and schema v18 unchanged). The recovery-command matrix shows no change to paused, stopped, completed, failed or live-lease runs. EV-14G (desktop fixes) is released.

## EV-14C-R - REVIEW OF THE DESKTOP REVIEW (2026-11-15, UNRELEASED, DOCUMENTATION ONLY)

Reviewer acceptance of EV-14C (non-author read-only review of the desktop surfaces; 25 held probes, 5 expected-defect probes for 4 S2 findings: status-less previous-decision prefill, discarded draft restored when storage removal fails, project-switch recovery race (pre-existing since 0.9.7), key removal without a distinct confirming control). The fixes are split into EV-14F (Python engine side: R-E1 two-unread rule, non-finite R-J7 values, folder name only in the detailed report, source-lookup hardening, version bump) and EV-14G (desktop). EV-14F is released.

## EV-14B-R - REVIEW OF THE SURFACES REVIEW (2026-11-15, UNRELEASED, DOCUMENTATION ONLY)

Reviewer acceptance of EV-14B (non-author read-only review of the review carry-over, contract, coverage, both PDF reports, assistant and registered-file lookup; 17 passing probes, 3 strict xfail). Accepted for the batched fix phase EV-14F: non-finite persisted R-J7 values must not break the contract or the reports; the detailed report must not print the absolute source root. Re-queue trigger table accepted: opening a project does not index, starting or resuming an analysis does, and the automatic on-open recovery acts only on runs in status `running` and is unchanged since 0.9.7. EV-14C (desktop review) is released.

**EV-14C (2026-11-15, UNRELEASED, NO PRODUCTION CHANGE):** independent non-author desktop release review since `943586d` (previous-decision confirmation, draft store, project open/switch, contract field parity, i18n, settings removal, evidence viewer, start/resume/cloud, Results states); 4 S2 findings (null-status prefill, draft discard restored on failed storage remove, cross-project late-selection recovery, double-click key removal), 25 held probes, no fix, no version or schema change; `docs/deepseek/reports/EV-14C.md`.

## EV-14A-R - REVIEW OF THE ENGINE REVIEW (2026-11-15, UNRELEASED, DOCUMENTATION ONLY)

Reviewer acceptance of EV-14A: F1 (R-E1 reports the same unread-project page pair once per project group) is a confirmed S2 defect queued for the batched fix phase EV-14F; F2 (R-I1 nested relation reads the sub-extent from the overall reading) is downgraded to a design question because the persisted alternatives are value-free candidate extents and the existing tests modelled on the real overall/member case use the same shape. EV-14B (review carry-over, contract, coverage, reports, assistant, file lookup and the re-queue trigger table) is released.

## EV-14A - INDEPENDENT ENGINE RELEASE REVIEW (2026-11-15, UNRELEASED, NO PRODUCTION CHANGE)

Read-only review by a non-author of the engine diff since the 0.9.7 build input (`943586d`): 2 defects (R-I1 nested classification built from the wrong reading's alternative extent, S1; R-E1 repeats the same unread-project page pair once per project scope, S2), 14 held-claim probes, findings and probes in `docs/deepseek/reports/EV-14A.md` and `bim_review_engine/tests/test_ev14a_review_probes.py`; no fix, no source or version change.

## EV-13B-R - REVIEW AND RELEASE DECISION (2026-11-15, UNRELEASED, DOCUMENTATION ONLY)

Reviewer acceptance of EV-13B: baseline reproduced byte-identically (SHA-256 `23FB3C07...`). The scanned-title-block identity limitation predates 0.9.7 and is NOT fixed in the 0.10.0 release candidate (it would change the OCR plan signature and re-queue every index and can only be validated on fixtures); it is documented for the drafter and parked as EV-13C. EV-14A (independent engine review) is released as the first of three release-review entries.

## EV-13B - EMPTY TITLE-BLOCK PRIOR ATTRIBUTION (2026-11-15, UNRELEASED, NO PRODUCTION CHANGE)

Read-only attribution of the empty fixed title-block priors behind the EV-13A identity losses: new DEV tool `bim_review_engine/tools/ocr_prior_attribution.py` (10 synthetic tests, `tests/test_ocr_prior_attribution.py`), aggregate counts `snapshots/ev11/results_13b.json`, report `docs/deepseek/reports/EV-13B.md`. Baseline on the 11 EV-13A records (9 with priors, 2 without): all 11 refuse an identity; block geometry is fully outside the priors in 6 records, partly inside in 4 and mostly inside in 1; the closed-list cause is `block_outside_prior` 4, `block_clipped_partially` 4 and `other` 3 (mostly-inside text fragments, region-mode image title block, synthetic spans). Two baseline runs are byte-identical (SHA-256 `23FB3C07...`). Counterfactual priors run only in a disposable package copy: left edge 0.52 recovers 4 of 11 identities (A3, A1, long identifier, Icelandic label) and 0.0 recovers 6 (adds skewed and deskew), both with the policy and title-block-role filter unchanged; A0 stays unresolved because the 4 Mpx prior cap reduces its crop to about 101 dpi even when the block is inside, and rotated 90/270 move only from unresolved to ambiguous (rotation/label association, not only the prior). Inference count on these fixtures is 197 baseline, 189 at 0.52 and 183 at 0.0 with 79 planned regions each. History via detached worktrees: `test_real_raster_a3_titleblock_is_read` passes at `d4ef32b^` (115f7e8) and fails at `d4ef32b`; `test_real_rotated_raster_titleblock_recovers_identity[90]` fails at both. No production file, test, prior, policy, version, schema or installed data changed.

## EV-13A-R - REVIEW OF THE DIAGNOSIS (2026-11-15, UNRELEASED, DOCUMENTATION ONLY)

Reviewer acceptance of EV-13A as a diagnosis: probe re-run reproduces `results_13a.json` byte-identically (SHA-256 `82AD19E5...`). The 8-of-11-records pre-policy finding is accepted; the single unified cause (prior at 0.65 plus the title-block-role filter) is NOT: the zero-observation prior regions completed without error or timeout while the body tiles read the block, `d4ef32b` (GENERALIZATION-3F) narrowed the prior on purpose to save inference time, and whether the Stage 3 tests passed before it is unmeasured. EV-13B (read-only attribution) is queued; no policy, prior or role-filter change is authorised.

## EV-13A - OCR IDENTITY AUTHORITY DIAGNOSIS (2026-11-15, UNRELEASED, NO PRODUCTION CHANGE)

Read-only diagnosis of the 12 failing `tests/test_ocr_stage3_real.py` cases and the strict-xfail Verkís merged-label fixture: new DEV probe `bim_review_engine/tools/ocr_identity_probe.py` and its 10 synthetic tests, aggregate counts `snapshots/ev11/results_13a.json`, report `docs/deepseek/reports/EV-13A.md`. The probe reproduces 13 cases as 11 records; all 11 refuse an identity, but only 3 are `ambiguous` with `labelled_field`/`single_admitted_candidate`/`field_context`: 8 are `unresolved` with `not_applicable` because the OCR-only title-block evidence is empty. Structural classification B 10 / C 1; the refusal is never caused by the authority policy itself. Three upstream defects are named (fixed title-block prior plus title-block-role-only identity evidence; label-span merging in `group_text_runs`; inline label/value association in `extract_titleblock`) with no fix implemented. No policy, test, production file, version, schema or installed data changed.

## EV-12B - VERKIS PAIR AND PER-INTERPRETER GATE (2026-11-15, UNRELEASED, TEST-ONLY)

Reviewer follow-up to EV-12A. `test_rotated_ocr_verkis_rows_use_mirrored_reading_frame` now asserts the policy's refusal (its fixture has no drawing-number label) and keeps its reading-frame assertions, which pass; `test_merged_ocr_verkis_label_recovers_project_metadata` is a strict expected failure because its fixture does carry the `TEIKNING` label (possible label-binding gap, undecided). Isolated-suite gates measured: system Python 301 files / 3,693 passed / 27 skipped / 18 failed (before the edit); `.venv-ocr` 3,737 passed / 37 skipped / 12 failed, all in `tests/test_ocr_stage3_real.py`. The release gate is the `.venv-ocr` run (`docs/BASELINE_TEST_FAILURES.md`). No production code changed.

## EV-12A - BASELINE TEST FAILURE CLASSIFICATION (2026-11-15, UNRELEASED, NO CODE CHANGE)

`docs/BASELINE_TEST_FAILURES.md` classifies the 18 known failures at HEAD `e103740`: 16 are environment-bound (the 13 `tests/test_construction_review_29_ocr_timeout.py` worker tests and the 3 `tests/test_construction_review_27_raster_apparatus.py` tests pass under `.venv-ocr`; the causes are `numpy` missing in the isolated worker child of the Store interpreter and `cv2` missing from the system interpreter) and 2 are stale Verkís OCR identity assertions (deterministic `ambiguous` refusal on `labelled_field`, `single_admitted_candidate` and `field_context`). No test or production file changed.

## EV-9D-M - TEXT-DOCUMENT PAGE ROLE, DEV MEASUREMENT (2026-11-14, UNRELEASED, NO PRODUCTION CHANGE)

Read-only dev measurement of pages the title rule calls drawings when they are registers or specification books. New DEV tool `bim_review_engine/tools/page_role_probe.py` (databases `mode=ro`, map-guarded) and tests (`tests/test_page_role_probe.py`, 9 tests); counts `snapshots/ev11/results_9d_m.json`; report `docs/deepseek/reports/EV-9D-M.md`. On 17 dev roots / 1,073 pages / 101 labelled pages (83 drawing, 18 text) the persisted title rule classes all 18 text pages as drawings and makes 0 drawing->text errors; those pages own 304 dimension-annotation rows, 0 comparison-eligible rows, 0 candidate rows and 0 findings, and 9 of the 18 count in the `analysis_coverage` drawing-page numerator (the other 9 are identity-not-applicable). Of the tested structural signals only a prose-density union (chars per line >= 49.379 or lines per block >= 10.759) reaches 0 drawing->text on dev, capturing 7 of 18 text pages; it cannot reach the five dense register pages that own 263 of the 304 rows. Whole-population census of that candidate: 164 pages called text, 193 annotation rows, 0 findings, 8 coverage-numerator pages. Recommendation: not separable on dev for the material cases; no wiring phase. No production file, version, schema, rule, finding, contract, UI or report output changed.

## EV-9E-R1 - UNREAD PROJECT IS A WILDCARD, NOT A GROUP (2026-11-14, UNRELEASED)

Review of EV-9E found that a page with no printed project reading formed its own group in `R-E1` (so a duplicate between it and a page with a read project was lost) and in `R-H1` (`project:?` and `discipline:?` groups), contradicting the documented rule that missing evidence never splits. `R-E1` 3.3.1 joins an unread page to every project group of its number. `R-H1` stays 3.2.0: a wildcard variant was rejected because it added 10 inquiries on 26 real roots (unread pages are usually a coherent set), so unread pages stay a group judged among themselves. Census EV-9E vs R1: identical finding sets. `RULE_SET_VERSION` 3.19.1; pinned constants hashes refreshed. New production-path tests (`tests/test_ev9e_identity_scope.py`).

## EV-9E - PROJECT/DISCIPLINE SCOPING OF R-E1 AND R-H1 (2026-11-14, UNRELEASED)

`R-E1` 3.3.0 and `R-H1` 3.2.0 now scope a set-wide comparison by the printed
project. A family folder may hold unrelated projects; the same sheet-style
number in two different projects is not a duplicate, and a convention is a
property of a project, not of every PDF in the folder. The project number is
preferred; the printed project name is used only when the numeric field does
not distinguish the set and the name is a short (<=32 characters) stable label
(a whole title-block line is not a project key). `R-H1` additionally splits by
discipline inside a project when at least two disciplines each carry two or
more identified pages. Missing evidence never splits a group, so recall is not
silently removed. `RULE_SET_VERSION` 3.19.0, `CONTRACT_VERSION` 1.68.0,
`REPORT_VERSION` 1.5.40, `ASSISTANT_VERSION` 1.3.21; `INDEX_RULE_VERSION`
2.9.22 and schema v18 unchanged. Evidence: 5 production-path tests
(`tests/test_ev9e_identity_scope.py`); on the same 30 named roots the EV-9F-only
census was 71 -> 64 and EV-9E is 60 -> 56 (scoping removed 11 findings before
the guard, the guard 4 more), 0 added, 28 silent roots identical, i1-f07
21 -> 14 (EV-9F) and 9 -> 5 (EV-9E); planted C1 stays 11/11 with 1 side effect,
C2 5/12 and C7 0/6 are unchanged, so the known blindness remains. Full
isolated Python gate on the EV-9E tree: 300 files / 3,681 passed / 27 skipped /
18 failed in exactly the three named baseline files, 0 crashes,
`test_phase7_benchmark` passed; desktop/Rust/packaging were not re-run because
no desktop/Rust code changed. Counts:
`snapshots/ev11/results_9e_scope.json`. See `ARCHITECTURE.md` 2a-7k. Not
verified: native GUI; a mixed-project family with a clean short printed project
name but no printed project number.

## EV-9F - NUMBER GUARD WIRED INTO THE INDEX (2026-11-14, UNRELEASED)

`bim_engine/identity_guard.py` (`IDENTITY_GUARD_VERSION` 1.0.0) applies the sealed-tested number guard of `titleblock_shadow` (1.2.2, unchanged) at the whole-set index hook and stores only its number decision as `evidence_json["identity_guard"]`; the identifier columns are never rewritten and the reader's project/title/revision readings are never persisted. Reference resolution (`reconcile`), the rule context (`detection`), `bulk_review` document roles, `duplicate_submission` and `drawing_set_review` read identities through the effective view (`IndexStore.iter_effective_identities` / `identity_guard.effective_identity`), where a rejected number is blank. Only a native title-block number can be rejected (not filename-derived, not OCR/fused); the constant rule is per source file, the project-number rule per page. Coverage 1.30.0 does not count a rejected number as an extracted sheet number, reports `guard_rejected_pages` and one truthful limitation; `CONTRACT_VERSION` 1.67.0; `INDEX_RULE_VERSION` 2.9.22 (existing indexes re-queue); schema v18 unchanged. Evidence: production decisions equal the frozen reader on dev (21 rejections) and on the sealed roots (48), zero differences; findings census on disposable copies of 37 roots (`snapshots/ev11/results_9f_census.json`, tool `tools/identity_guard_census.py`): 34 roots where the guard is silent are identical in findings, reference states and edges; 3 roots fire; 8 findings removed (R-E1 3, R-H1 5), 0 added (the dev ones had been examined as false-accusation/cross-file artefacts in EV-8A; that was not a formal adjudication). 16 production-path tests (`tests/test_ev9f_identity_guard.py`). Independent adversarial review done; its confirmed points (scope for filename/OCR numbers, truthful low-coverage sentence, no-op skip digest) are fixed. **Finish pass (2026-11-14):** the full Python isolated gate is 299 files / 3,676 passed / 27 skipped / **18 failed**, all 18 in the three named baseline files, 0 crashes, and `test_phase7_benchmark.py` passed on the idle machine; desktop typecheck, layout 147/147, analysis, analysis-copy and assistant-context pass; Rust 191 unit + 3 integration; the four PowerShell packaging guards pass. Re-queue proof on a copy of the preserved 49-page bench-wcu root: 49/49 pages completed at 2.9.22 from 2.9.20, references 137 and markers 1 rebuilt, no force flag. The remaining pairing readers were decided by a 30-root disposable-copy census (28 silent roots identical, 2 fire, 7 findings removed, 0 added): `native_dimension_comparison`, `grid_correspondence` and `view_references` now read the effective view, so a rejected number cannot pair revisions, correspond grids or name a view; `project_property_consistency` deliberately keeps the printed identifier as its project/series grouping key (a project-identity check, not a sheet-number claim) and report/contract labels keep the printed value, both documented as limits. A partial index pass (pending or failed pages) now withdraws a stale guard decision (`identity_guard_withdrawn`) until the set completes, where it is recomputed. `ARCHITECTURE.md`, `TESTING.md`, `README.md` and `docs/deepseek/QUEUE.md` carry the EV-9F state. Not verified: native GUI.

## EV-9C-H - SEALED PROMOTION TEST OF THE GUARD READER: NUMBER PASS, PROJECT FAIL (2026-11-14, UNRELEASED, NO CODE CHANGE)

Protocol registered before any sealed page was opened (`docs/EV-9C-H_SEALED_PROTOCOL.md`), labels by two independent blind passes (0 disagreements), label hash committed before scoring. Sealed sample, 66 pages / 12 files / 60 drawing pages, scored once at frozen commit d8e1549 (dev hash 9f9748ac... re-checked; the tool's engine values equal `baseline_sealed.tsv`; title and revision identical on 66 of 66). **NUMBER: PASS** - unchanged engine 23 correct / 10 wrong / 25 silent / 2 unscored; guard 23 correct / 2 wrong / 33 silent (8 wrong->silent, all in one file; 0 correct lost in any file; 0 new wrong). **PROJECT: FAIL** - engine 9 correct / 11 wrong / 29 silent; guard 16 correct / 1 wrong / 32 silent (6 silent->correct, 2 wrong->correct, 9 wrong->silent, but 1 correct->silent (P1) and 1 silent->wrong (P2)). Counts: `snapshots/ev11/results_9ch_sealed.json`. The number guard is authorised for production wiring (EV-9F); project recovery is not. The sealed families are spent.

## EV-9C-G-G - GUARD READER NARROWED BEFORE THE SEALED TEST (2026-11-14, UNRELEASED)

Engine-only, read-side and still inert (no production import, row, schema or product version change). `bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` **1.2.2**) narrows the `guard` mode so that it rejects a strict subset of what 1.2.1 rejected: (1) the project-role rule matches **exact shapes only** (the number's digits equal the project digits, or the project number followed by stray single-digit tokens); a `job-sequence`, `job/sequence`, letter-suffixed or longer-digit sheet number is kept; (2) `digit_overlap` is **off by default** (it changed no measured row and could silence a real sheet number); (3) new: an engine number that the page's own **labelled sheet-number cell** reads as the same value is kept even when it repeats through the file (a multi-page drawing that prints one number on every page), trace `guard_engine_label_confirmed`. `GuardOptions` gains `project_role_exact` and `label_agreement_keeps`; the DEV tool variants are now `engine_constants_only` (default, equal to `GuardOptions()`), `engine_plus_shadow_constants`, `digit_overlap_on`, `no_project_role`, `no_label_agreement`, `full` and `legacy_1_2_1`; the census reports `kept_now_rejected_by_legacy`, `rejected_now_kept_by_legacy`, `project_differs_from_legacy` and `kept_by_label_confirmation`. `shadow` and `composed` are untouched. DEV regression (101 pages, whole-file context): guard output byte-identical to 1.2.1 (sha256 `9f9748acd196c9f1695cbfd8d6e6d40c0a04dfd8b50f7e2c9eb4717ccca370ad`, two runs and map-only identical); number 37 correct / 0 wrong / 46 silent (17 wrong->silent, nothing lost), project 45 / 0, title and revision identical to the engine; composed `494a0490...` and shadow `2e077cd7...` unchanged; census 21 rejected (16 constant, 5 project role), 0 differences against the 1.2.1 rules in either direction. The label protection overrides the constant rule only and never applies when the value is also one of the page's project readings, so the project field is decided exactly as in 1.2.1 (census `project_differs_from_legacy` 0); an independent adversarial review found and this entry includes the fix for an earlier draft that could drop an engine project. 70 tests (9 new, including a randomized property that every 1.2.2 rejection is a 1.2.1 rejection and the project is identical). Implemented and reviewed by the same session (Fable as sole architect and coder; the DeepSeek queue loop is retired); dev is regression data only. The sealed protocol is registered in `docs/EV-9C-H_SEALED_PROTOCOL.md` before any sealed page is opened.

## EV-9C-F HOLDOUT RESULT AND EV-9C-G-G ORDER (2026-11-14, UNRELEASED, DOCUMENTATION ONLY)

No code changed in this entry. The EV-9C-F composed shadow reader was frozen at commit 0b79298 and scored once on the 46-page holdout and FAILED the pre-registered bar (number 32 correct vs 33 needed with one silent->wrong; title 17 correct / 3 wrong vs 20 / at most 2; project 22 correct / 0 wrong and revision 11 correct / 2 false positives passed; non-drawing emissions 0). The holdout is spent for tuning and the sealed promotion test is not authorised for the composed reader (`snapshots/ev11/results_9c_holdout.json`). Reviewer error recorded: the EV-9C-F title condition 'zero over-capture' was unattainable by construction (the engine's own title over-captures on one holdout page) and was amended from baseline-only information before scoring. The surviving effects (project recovery; rejecting the engine's per-file-constant and project-role sheet numbers) became the guard reader (EV-9C-G, EV-9C-G-F). EV-9C-G-F's freeze was withdrawn before any sealed page was opened; EV-9C-G-G (narrow the project-role rule to exact shapes and switch `digit_overlap` off by default) is READY. A 66-page sealed sample was drawn by `sha256('ev9ch:' + page_uid)` order but no sealed page has been rendered, labelled or scored. Plan: EV-9C-G-G -> re-freeze -> committed sealed protocol -> EV-9C-H -> EV-9F. EV-9D and EV-9E wait.

## EV-9C-G-F - GUARD READER FIX PASS: PROJECT GATE AND ONE FROZEN DEFAULT (2026-11-14, UNRELEASED)

Engine-only, read-side and still deliberately inert. `bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` **1.2.1**) corrects two review findings without touching `shadow` or `composed` behaviour. (1) The guard's drawing gate now counts a **shadow-read sheet number** as sheet-number evidence, alongside the engine number and a drawing-number/drawing-label cell; the EV-9C-G gate omitted that term and silenced 5 dev projects the engine had right. The number field is unchanged (the engine's value or silent; no shadow fallback); title and revision stay the engine's verbatim. (2) `GuardOptions()` now defaults to the frozen variant the DEV tool uses (`engine_constants_only`, i.e. `shadow_constants=False`), so module and tool freeze one artefact; `engine_plus_shadow_constants` and `full` remain reachable only by explicit options. DEV regression (101 pages, 83 drawing, 18 non-drawing; regression data only, not generalisation): number 37 correct / 0 wrong / 46 silent and title/revision byte-identical to `baseline_dev_predictions.tsv` (0/0 rows differ) — all unchanged; project **45 correct / 0 wrong**, i.e. the 5 `correct->silent` conversions become `silent->correct` with zero rows changed on any other field; 0 of 18 non-drawing pages emits a number or project; two guard runs byte-identical; whole-file and map-only runs identical on all 101 mapped pages (10 fully mapped files, 834 context pages); composed and shadow outputs byte-identical to the EV-9C-F run (SHA-256 `494A0490...6349` and `2E077CD7...D7B2`). A never-worse-than-the-engine check (synthetic test plus dev counts) shows no invented number, no changed title/revision, and no project changed where the engine was correct. Ablation: the four constant-bearing variants still remove the same 17 wrong numbers; `no_project_role` now leaves 5 wrong (the restored gate exposes the 5 project-role numbers that were previously gated off). The reader still imports only `extraction`/`profiles`/`textgroups`, writes nothing, creates no row, is imported by no production path and changes no production version; the census is unchanged by construction (a page with an engine number was already a drawing page). See `docs/deepseek/reports/EV-9C-G-F.md`.

## EV-9C-G - GUARD READER: ENGINE VALUE KEPT, SHADOW FALLBACKS CUT (2026-11-14, UNRELEASED)

**Default and project gate superseded by EV-9C-G-F (above):** `TITLEBLOCK_SHADOW_VERSION` is 1.2.1, `GuardOptions()` now defaults to `engine_constants_only`, and the drawing gate counts a shadow-read sheet number; the text below records the 1.2.0 state.

Engine-only, read-side and deliberately inert. `bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` **1.2.0**) adds a **guard** mode (`read_document(..., mode="guard")`; DEV tool `--mode guard`, default variant `engine_constants_only`). It keeps the unchanged engine's persisted sheet number, title and revision verbatim, and emits a **silent** number - never a shadow number - when a structural guard rejects it: a per-file constant measured over all number-bearing pages of the file, or a number that is (or contains) the page's project number. Title and revision are the engine's and are not gated; number and project emit only on a page with a drawing-number/drawing-label cell or an engine number. The project is the engine's when project-shaped and not the sheet number, otherwise the shadow reader's project, otherwise silent. A frozen module-level `GuardOptions` (defaults = the full guard) and `--guard-variant` expose the ablation `engine_constants_only`, `engine_plus_shadow_constants`, `no_digit_overlap`, `no_project_role`, `full`. In guard mode the DEV tool loads **all persisted pages of each mapped file** (same database, same `sha256`, page-index order, deterministic 300-page cap reported as capped) as context and emits only mapped rows; `--context map` is the ablation control. DEV (101 pages; regression data only, not generalisation): number 37 correct / 0 wrong / 46 silent, all 17 baseline wrong numbers become silent, 0 correct-to-wrong, 0 silent-to-wrong, no family loses a correct number; title and revision **byte-identical** to the baseline (0/0 rows differ); project 40 correct / 0 wrong; 0 of 18 non-drawing pages emits a number or project; two runs byte-identical; whole-file and map-only runs identical on all 101 mapped pages (10 fully mapped files). The four constant-bearing variants are identical on the labelled dev pages; `no_project_role` leaves 3 wrong. Census (17 roots, 1,073 pages): 217 with an engine number, 21 rejected (16 constant, 5 project role), 2 files fire, 14 files with >=3 number pages, 19 silent pages hold a labelled shadow number cell (3 of them a readable value). See `docs/deepseek/reports/EV-9C-G.md`; the holdout was not opened and the reader remains inert with no UI, bridge, schema, index, rule-set, contract, report or assistant change.

## EV-9C-F - SHADOW TITLE-BLOCK READER FIX PASS AND COMPOSED MODE (2026-11-14, UNRELEASED)

Engine-only, read-side and deliberately inert. `bim_engine/titleblock_shadow.py` stays an inert measurement shadow and bumps `TITLEBLOCK_SHADOW_VERSION` to **1.1.0**. It adds a **composed** mode (`read_document(..., mode="composed")`; DEV tool `--mode shadow|composed`, default shadow) that keeps the unchanged engine's own persisted value per field — the page's latest `drawing_identities` row and its `titleblock_fields` project rows, read-only, with multiple distinct values failing closed — unless a structural guard rejects it, then falls back to the shadow value. Guards: a per-file sheet-number constant measured on the file's own number-bearing pages plus the shadow constant set and a digit-subsequence match; a number that is the page's project number; a prose/non-number project; a project equal to the composed sheet number. A page with no sheet-number evidence emits nothing even if the engine persisted a stray title or project cell. Shadow fixes: slot discovery from the label's own cell; a multi-cell slot row is read as cells whose admitted values must agree; a trailing caption after a label is not a value; a declared but unreadable number cell (date-shaped stamp or placeholder) makes the page silent instead of choosing an unrelated token; a labelled dotted number (`99.99.99`) is admitted while a printed chain is not; numbers shorter than four characters are fragments; title bands that join two columns are refused and a title must sit in the block's label column. The short `Útg.`/`Br.` revision cues were re-measured with the final geometry and kept off (silent->correct 1, silent->wrong 1, correct->wrong 1, ok-absent->false-positive 1; 24 correct either way, wrong 1 vs 3, FP 0 vs 1); the labelled title path stays off (3 correct / 5 wrong). DEV (101 pages, 83 drawing, 18 non-drawing, 17 families, 36 files; the unchanged `score_dev.py`), composed: number **45 correct / 2 wrong / 36 silent** versus the baseline 37 / 17 / 29, with **zero correct-to-wrong, zero silent-to-wrong** and no family losing a baseline-correct number; project **45 / 0** versus 24 / 1 / 3 false positives; title **28 / 3** versus 11 / 3 / 69 with over-capture 0; revision **25 / 1** with 3 false positives (the baseline's own) versus 25 / 1 / 3; 0 of 18 non-drawing pages emits a number or title. Shadow mode (information only): number 32 / 2 / 49, title 19 / 3 / 61, revision 24 / 1, project 36 / 0. 40 synthetic tests (12 new). The reader still imports only `extraction`/`profiles`/`textgroups`, writes nothing, is imported by no production pipeline, opens no holdout, and changes no schema, index, rule-set, contract, coverage, report or assistant version. Focused shadow tests 40 passed; desktop typecheck/layout (147/147)/analysis/analysis-copy/assistant-context passed; Rust 191 unit + 3 integration (1 ignored); the four packaging guards passed; full Python gate (isolated runner, fresh process per file) **298 files / 3,630 passed / 27 skipped / 18 failed / 0 errors / 0 crashes / 0 timeouts**, the 18 being only the three named pre-existing baseline files (13 OCR-worker, 3 raster-stack, 2 Verkis). See `docs/deepseek/reports/EV-9C-F.md` and `snapshots/ev11/results_9c.json`.

## EV-9C - INERT SHADOW TITLE-BLOCK READER (2026-11-14, UNRELEASED)

Engine-only, read-side and deliberately inert. New `bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` 1.0.0) reconstructs each page's title block from the persisted native `text_spans` in the visual (`/Rotate`-applied) frame, using the canonical `extraction.PageCoordinateFrame`, the existing `textgroups` grouping and the `profiles` label lexicon and identifier grammar. A title block is located from recognised label cells and structural proximity (bottom band, right-hand strip and stacked table are all admissible; no corner or template is assumed); values come from inline cells or the nearest right/below/above/left slot, and a wide table row is read cell by cell. Without a drawing-number label, purely numeric tokens are refused as sheet numbers (a dimension, date fragment, page count or reference is far more likely), and dates, scales, page counts, dashes and change-row cells are never a number or revision. A per-file constant guard (value present on at least 3 and at least 60 % of the file's block-bearing pages; files with fewer than 3 such pages unaffected) keeps a repeated job number out of the sheet number and reports it as the project; a page that prints the project-number label borrows the file's agreed labelled value; a single digit-only constant printed on at least 80 % of the file's pages fills the project role. Every ambiguity stays silent (selection requires a strictly stronger candidate). A page with no sheet number and no drawing-number cell in its block is treated as a register, cover or specification page and emits nothing. The module imports nothing from the rule, bridge, scheduler or persistence layers, writes nothing, is imported by no production path, and changes no schema, index, rule-set, contract, coverage, report or assistant version. DEV-only `tools/titleblock_shadow.py` reads a page map, opens databases `mode=ro`, refuses any data directory the map did not name, writes one predictions TSV and prints counts only; `snapshots/ev11/results_9c.json` holds DEV counts only. DEV self-check over 91 pages (74 drawing, 17 non-drawing; 14 families, 32 files; scored with the unchanged `score_dev.py`): number 37 correct / 2 wrong / 35 silent versus the baseline's 37 / 17 / 20, with **zero correct-to-wrong and zero silent-to-wrong**; project 31 / 0 / 25 versus 24 / 1 / 31 plus 3 false positives, with the same two zeros; revision 22 / 1 / 17 and 0 false positives versus 25 / 1 / 14 and 3 false positives; title 13 / 5 / 56 versus 11 / 3 / 60 (72 % precision where a title is emitted); 0 of 17 non-drawing pages emits any field (the baseline emits on 1). Silent classes: 7 pages with no native text and 16 with no recognised block, then 47 `no_candidate`, 21 `ambiguous_prose`, 59 `no_revision`. The reader does not open the holdout; the sealed test and its thresholds remain the reviewer's. 28 synthetic tests. Full Python gate (fresh process per file): **298 files / 3,618 passed / 27 skipped / 18 failed / 0 errors / 0 crashes / 0 timeouts**, the 18 being only the named pre-existing baselines (13 OCR-worker, 3 raster-stack, 2 Verkis fail-closed); desktop typecheck, 147/147 layout, analysis, analysis-copy and assistant-context pass; Rust 191 unit + 3 integration (1 ignored); the four packaging guards pass. No bridge, installer or installed-data change. See `docs/deepseek/reports/EV-9C.md`.

## EV-11A - R-D1 TYPO GATE AND IDENTITY-COVERAGE HONESTY (2026-11-14, UNRELEASED)

`INDEX_RULE_VERSION` is **2.9.21**: reference extraction now rejects a printed date/date-time stamp and a series mention as single-sheet references, so existing indexes are re-queued and their reference rows rebuilt (proved on a preserved 2.9.20 root: 49/49 pages, 137 references and 1 marker moved to 2.9.21 without a force flag). `R-D1` 3.5.0 only classifies a foreign prefix as a possible typo when both prefixes are at least five characters and one edit apart (including one adjacent transposition); the phase's own `21031`/`21013` example is a transposition, and the measured false-prefix population is 1-4 characters, so five is the smallest separating length. `R-D1` is `insufficient_evidence` instead of a vacuous clean when the run has no collection identity to compare against. `analysis_coverage` 1.29.0 adds `drawing_pages`, `drawing_pages_with_identifier`, `pages_without_drawing_number`, and the cross-sheet `identity_low` state plus its limitation when at least five drawing pages exist and fewer than half carry an extracted sheet number; Results already renders the limitation, both PDFs carry it (keyed on the contract state), and the deterministic assistant states it. `RULE_SET_VERSION` 3.18.0, `CONTRACT_VERSION` 1.66.0, PDF 1.5.39, `ASSISTANT_VERSION` 1.3.20; schema v18 and the comparator are unchanged. Census over the EV-0A/EV-7A native roots, the open EV-8A blind roots and the 8 open intake-2 roots, plus pooled counts over all 11 sealed roots: named roots 84 -> 70 (native 35 -> 35, open blind 33 -> 32, open intake-2 16 -> 3), no finding added, every untouched rule count identical; sealed pooled 4 -> 4 (11 roots, including the 4 sealed EV-8A blind families). All 13 open `foreign_typo` findings and the 1 open-blind false finding leave or re-class; the 15th earlier `foreign_typo` (SET-A, 5-character prefix) is the EV-7A-adjudicated **real** drafting typo and is intentionally retained, contradicting the phase's premise that all 15 are false. Persisted references: 35 rows dropped (23 date stamps, 12 series codes), 0 added; the 8 remaining false `foreign_typo` findings on 3 roots are re-classed external without dropping their rows. Identity `identity_low` fires on 12 of the 26 named roots (native 3/10, open blind 5/8, open intake-2 4/8; sealed 4/11 pooled); `i2-f10` reports 0 of 169 drawing pages with a number. Planted recall C3 12/12 and C5 9/9, 0 missed, 0 side effects. Full gate `python -m pytest tests -q`: **3,590 passed / 27 skipped / 18 failed**, and the same 18 failures reproduce on a throw-away HEAD worktree (13 OCR-worker + 3 raster-stack environment failures, 2 Verkís fail-closed baselines), so none is an EV-11A regression. Desktop typecheck, 147/147 layout and the analysis/assistant contracts pass; Rust 191 unit + 3 integration (1 ignored); the four packaging guards pass. No bridge, installer or installed-data change. See `docs/deepseek/reports/EV-11A.md`.

## EV-9A-F - REVIEW FIXES FOR EV-9A (2026-11-13, UNRELEASED)

Fix pass after the EV-9A adversarial review. `INDEX_RULE_VERSION` is **2.9.20**: reference extraction runs during indexing, so existing indexes are re-queued and their reference/marker rows are rebuilt (proved on a preserved 2.9.19 root: 49/49 pages moved to 2.9.20, index meta updated, 137 references and 1 marker rebuilt, signatures identical). The reference label list now has a word boundary before every label word, `staður`/`stadur` is removed, and the guards are cue-scoped: a token already preceded by a drawing cue is kept even when a later cue has no printed target, an empty tail is not a placeholder, and a short token whose only cue is after it is not admitted as that cue's target. `R-D1` 3.4.0, `R-E2` 3.2.0. `R-I1` (`DUPLICATE_DIMENSION_VERSION` 1.2.0) now requires (a) the alternative's drawn length to differ from the group extent by more than the value tolerance at the declared scale, (b) the group extent to agree with exactly one printed value, (c) the alternative to match the other value, and a conservative 3 % floor: a 1 pt trim or a 0.5 % duplicate-value edit stays a conflict. `R-D2` 1.2.0 is `not_applicable` on a native-only run (no raster pages) and `insufficient_evidence` with a coverage limitation only when raster pages exist and no OCR evidence was examined; `ocr_documentary_qualification` 1.2.0 carries the state and limitation, `analysis_coverage` 1.28.0 appends it, and `report_pdf` keys the line on the contract state, not a translated substring. `RULE_SET_VERSION` 3.17.0, `CONTRACT_VERSION` 1.65.0, PDF 1.5.38. Disposable-copy census over the same 22 EV-7A/EV-8A roots: native 38 -> 35 (R-D1 -1, R-E2 -1, R-I1 -1), blind 34 -> 34, all 72 -> 69, no finding added, every untouched rule fingerprint identical. Persisted-row diff: native references 2481 -> 2478 (2 placeholder-cue, 1 adjacent review-ID label), open-blind 304 -> 290 (1 placeholder-cue, 13 short tokens whose only cue was after them), sealed 22 -> 22, markers unchanged, 0 added. R-D2 per root: 13 `not_applicable` (no raster pages) and 9 `insufficient_evidence` (raster pages, no OCR evidence), versus 22 blanket `insufficient_evidence` in EV-9A. Planted recall C3 12/12 and C5 9/9, 0 missed, 0 side effects. Full gate `python -m pytest tests -q`: **18 failed / 3,573 passed / 27 skipped**; the 19 failures are proven to pre-date EV-9A on a throw-away HEAD worktree (13 OCR-timeout + 3 raster-apparatus environment failures, 2 known Verkís fail-closed baselines, 1 stale assistant-intent count). Desktop typecheck + 147/147 layout + analysis + analysis-copy + assistant-context pass; Rust 191 unit + 3 integration (1 ignored); the four packaging guards pass. See `docs/deepseek/reports/EV-9A-F.md`.

Assistant-intent test: `test_core_ai_6_context_assistant.py` now asserts the published intent set including `findings.chain_member` (and the 18 unique ids) instead of the stale bare count of 17. This is a test-only correction for the EV-3D acceptance miss; no assistant source changed.

## EV-9A - RULE-LAYER PRECISION FIXES (2026-11-13, UNRELEASED)

**Superseded in part by EV-9A-F (above):** `INDEX_RULE_VERSION` is 2.9.20, not 2.9.19; the rule versions are R-D1 3.4.0, R-E2 3.2.0, R-D2 1.2.0 and DUPLICATE_DIMENSION_VERSION 1.2.0; R-D2 is not a blanket `insufficient_evidence` on native-only runs; and the reference guards were word-bounded and cue-scoped. The text below records the EV-9A state before that fix pass.

Engine-only rule-layer precision. Reference extraction rejects a token printed directly after a documented Icelandic or English non-drawing field label (review ID, submittal, permit, contract, job, phone, fax, kt., VAT, address) and a token before a drawing cue whose printed target slot is an explicit placeholder or empty (`RISER E-1 ON DWG --`); the label may be an adjacent run on the same baseline, and only a cue in the same sentence within 40 characters after the token is considered. `R-D1` 3.3.0 and `R-E2` 3.1.0. `R-I1` (`duplicate_dimension.py`, `DUPLICATE_DIMENSION_VERSION` 1.1.0) adds `nested_extent_relation`: when the selected boundary pair is equal but a reading's persisted plausible alternative extent is a strict sub-interval whose drawn length at the declared scale equals the other reading's value, the group is an overall/member relation, is counted as examined, and produces no finding; a collapsed member extent without a matching persisted alternative remains an advisory conflict. `R-D2` 1.1.0 reports `insufficient_evidence` and an explicit "could not check / not a clean result" reason when the evaluated OCR projection examined no candidate; `ocr_documentary_qualification` 1.1.0 exposes `state="could_not_check"`, `analysis_coverage` 1.27.0 adds one coverage limitation, both PDF kinds carry it in the final limitations section (the concise coverage section truncates to its leading items), and the contract carries the same state and limitation. Examined OCR evidence with no qualified candidate still returns `evaluated_clean`. The real `R-J6` finding was investigated and needs no change: its four persisted boxes are the two claimed-rank markers and the two corroborating-rank markers that its own detail text lists. `RULE_SET_VERSION` 3.16.0, `CONTRACT_VERSION` 1.64.0, PDF 1.5.37; schema v18 and `INDEX_RULE_VERSION` 2.9.19 unchanged. Disposable-copy census over the EV-7A/EV-8A roots (before numbers from those committed results): native 38 -> 35 (R-D1 -1, R-E2 -1, R-I1 -1), blind 34 -> 34, all 72 -> 69, no finding added, and every untouched rule's fingerprint identical; `R-D2` 22 x `evaluated_clean` (0 examined) -> 22 x `insufficient_evidence` (0 examined). Planted re-run on the EV-5A plants: C3 12/12 (R-D1; 3 infeasible `outside_region_diff` sites as before) and C5 9/9 (R-I1), 0 missed, 0 side-effect findings. Full gate `python -m pytest tests -q`: 3563 passed / 27 skipped / 19 failed, of which 16 OCR-worker/raster failures pass under `.venv-ocr`, 2 are the known Verkís fail-closed baselines and 1 is the pre-existing EV-3D assistant-intent count; no EV-9A file is involved. Phase 5H/5I guards 49 passed; desktop typecheck/147 layout and the analysis/assistant contracts pass; Rust 191 unit + 3 integration (1 ignored); packaging guards pass. No installer or release exists. See `docs/deepseek/reports/EV-9A.md`.

## EV-3D - R-J7 SURFACE (2026-11-13, UNRELEASED, NATIVE-VERIFIED)

- 2026-11-13: `AGENTS.md` slimmed losslessly (about 292 KB to about 25 KB); the per-slice paragraphs are archived verbatim in `docs/history/AGENTS_SLICE_HISTORY.md`. Documentation only.

Surface work only; R-J7 detection and the frozen definition are unchanged. `review_contract` now projects the persisted R-J7 payload as an additive `chain_member` block (`CONTRACT_VERSION` 1.63.0); Results shows the `dimension_chain_member_coverage` rows, the count of readings withheld because the view's printed scale was not explicit, and a plain scope sentence; Review reuses the existing evidence overlay for the member/overall text boxes and the two persisted extension-line boxes, adds a bounded numeric evidence block, and lets the evidence navigator reach both appended extension-line items; both PDF kinds render the same evidence and advisory wording (`REPORT_VERSION` 1.5.36); the deterministic assistant adds the `findings.chain_member` intent (`ASSISTANT_VERSION` 1.3.19); `DIMENSION_CHAIN_MEMBER_VERSION` is 1.1.1 for whole-millimetre message text only. Schema v18, `INDEX_RULE_VERSION` 2.9.19, `RULE_SET_VERSION` 3.15.0 and the comparator are unchanged. The 10 % detect-cost gate was **waived** by the reviewer (R-J7 adds about +0.2 to +2.2 s, about 2 % of whole-review time) and remains a low-priority backlog item. Detection re-proved after 1.1.1: EV-3A P2 12 eligible/10 signatures (set-a 5/7, set-b 5/5), P3 497 pages/2 raw/0 gated/2 `gated_out`, P4 deterministic, P5 29 databases unchanged; EV-3C A1 10 planted/0 identity, A2 10 families/0 findings/2 `gated_out`. Native acceptance in the isolated source app: 44-sheet planted project produced one R-J7 finding with both anchors and both extension-line boxes, no finding on its identity control, deferred review survived a process restart, the assistant answered from the contract, both reports were written through native Save As, and the 49-page scale-unverifiable set showed 9 examined chains, 96 skipped members and 338 readings without explicit scale with the plain statement. No installer or release exists. See `docs/deepseek/reports/EV-3D.md`.

## EV-3C - R-J7 CHAIN-MEMBER CONTRADICTION RULE (2026-11-13, UNRELEASED)

Engine-only integration of the frozen EV-3A definition into the ordinary rule/finding lifecycle. `bim_engine/dimension_chain_member.py` (`DIMENSION_CHAIN_MEMBER_VERSION` 1.1.0) now owns `R-J7` (`dimension_chain_member_contradiction`, severity `inquiry`), registered in `rules.ALL_RULES` and selected by the adaptive plan on the same pages as R-J1 with an evidence-based re-add. One gated signature per reconstructed chain becomes one advisory candidate with locatable member/overall/sibling text boxes, the member's printed and geometric lengths, the overall and geometric sum, the stored-frame orientation, the scale, the anchor source and the extension-line boxes; the payload states `confirmed_defect=false` and `states_which_value_is_correct=false`. `RULE_SET_VERSION` 3.15.0, `COVERAGE_VERSION` 1.26.0, `CONTRACT_VERSION` 1.62.0; schema v18 and `INDEX_RULE_VERSION` 2.9.19 unchanged; no desktop, Rust, bridge, PDF or assistant change. Coverage adds `dimension_chain_member_coverage` and explicit limitations for gated-out, no-ends and unit-lost members. Proof: full replant of the 12 eligible EV-2A/EV-2B typos through scan/extract/index/detect gives 12 planted, 10 R-J7 findings and 0 in the identity control; 10 untouched families give 0 findings and 2 `gated_out`; production R-J1 digests identical on 18 roots; repeat detect and re-index keep one finding and an accepted review. See `docs/deepseek/reports/EV-3C.md`.

## EV-3A - INERT CHAIN-MEMBER CONTRADICTION SHADOW (2026-11-13, UNRELEASED)

Engine-only, read-side and deliberately inert. New `bim_engine/dimension_chain_member.py` (`DIMENSION_CHAIN_MEMBER_VERSION` 1.0.0, owned by the module, not `constants.py`) reproduces the frozen EV-2A..EV-2D-F signature: one reconstructed R-J1 chain with exactly one member whose persisted corroboration is `contradicted`, every other member and the overall corroborated, the overall equal to the geometric sum, the contradicted member's geometric length restoring the printed sum, and `candidate_selection.plausible_geometry_count = 1` with `geometry_stable = true` on that member. The extent is the persisted `termination_json.ends` extension-line pair in the stored frame (row column only as fallback) and the selected boundaries only when no usable ends pair exists; the printed value never selects it. It writes nothing, creates no finding/comparison/subject/review/UI/contract/PDF/assistant row, is not imported by the bridge, desktop, Rust or any pipeline step, and bumps no schema, index, rule-set, contract, coverage, report or assistant version. New DEV-only `tools/chain_member_shadow.py` prints counts and an optional private `--detail-out`. Parity: 18 disposable databases byte-identical and production R-J1 output digests identical before/after; planted recall 10 of 12 (set-a 5/7, set-b 5/5); untouched 497 pages 2 signatures without the gate, 0 with it, 2 `gated_out`; deterministic; 14 tests. See `docs/deepseek/reports/EV-3A.md`.

## PHASE 3C-2 - TRUTHFUL RE-ANALYSIS WORDING, LIST BADGE AND FILTER (2026-11-12, UNRELEASED)

Desktop TypeScript-and-docs-only slice; no engine, Rust, bridge, schema, contract-shape, version, PDF, assistant, bulk-review or installed-data change. The three re-analysis strings (`results.missing.reanalyzeConfirm`, `results.missing.addedReanalyze`, `results.missing.howTo`) now state the true Phase 3A/3C-1 behaviour: a matching previous human decision appears as **Fyrri ákvörðun**, must be confirmed, and nothing is applied automatically; the Phase 1D "will make this true; revert wording then" comments are removed and the localization contract asserts the new phrases. The Drawing Review list row shows an informational `Fyrri ákvörðun` badge for a candidate and `Fyrri ákvörðun (óstaðfest)` for needs-confirmation, reusing existing badge classes and never changing the status badge, sorting, counts or selection. New opt-in `ReviewListMode` `previous` lists current, undecided findings whose `previousDecisionView(f, false)` is non-null, with its own empty state; the default stays `unreviewed`/`active` and reveal widening to `all` still applies. All 13 required desktop contracts pass; isolated native Tauri/WebView2 acceptance (reused Phase 3C-1 fixture) covers the badges before/after confirmation, the 4-row filter, reveal widening, the re-analysis confirmation text, the 1B-R dirty-draft guard and 0 console/page/request errors. See `PHASE3C2_ACCEPTANCE.md`.

## PHASE 3C-1 - PREVIOUS-DECISION BANNER IN THE REVIEW PANE (2026-11-12, UNRELEASED)

Desktop TypeScript-only slice; no engine, Rust, bridge, schema, contract-shape, version, PDF, assistant, bulk-review or installed-data change. The review pane now renders a read-only banner above the status/note controls for a finding whose `previous_decision` is a `candidate` (accepted/deferred with unchanged evidence, versions, context and verified-current sources) or `needs_confirmation`. A decision is never applied automatically: the new finding stays `Óyfirfarið` until a human clicks **Staðfesta fyrri ákvörðun** (candidate; fills the draft status plus the Icelandic provenance note and calls the existing `saveReview` expected-revision write) or **Nota sem drög** (needs-confirmation; draft only). A dirty draft disables both actions with „Vistaðu eða hentu óvistuðum breytingum fyrst.“; a rejected/resolved previous decision can never confirm even if a malformed contract claimed `candidate`; unknown reason codes render the generic Icelandic explanation. New pure `desktop/src/previous_decision.ts` plus `PreviousDecision`/`ReviewCarry` types and the `review.previous.*` i18n texts. `npm run test:previous-decision` (unit contract), typecheck, layout 147/147, localization, review-list, review-draft, review-status, bulk-review, state, viewer-focus, settings-remove, analysis and assistant-context pass. Isolated two-run native Tauri/WebView2 acceptance (real extract → index → detect → human review; run B created with the verified-current `previous_run` note): **4/4 journeys** (accepted candidate with date/reviewer, dirty confirm hidden and selection guard, deferred candidate, rejected needs + draft-only prefill, evidence_changed reason), **29/29 DB checks** (one event each, expected 0 → resulting 1, DB note equals the UI provenance note, draft/rejected/evidence-changed rows unwritten), Results and the review list show `Samþykkt`/`Frestað`, 0 console/page/request errors. See `PHASE3C1_ACCEPTANCE.md`.

## PHASE 3A-F - CARRY SOURCE-FRESHNESS FAIL-CLOSED CORRECTION (2026-11-12, UNRELEASED)

Engine-only successor to PHASE 3A; no schema, no review write, no comparator, provider, OCR/VLM, scheduler, bridge, Rust, UI, PDF, assistant, installer, release or installed-data change. `plan_previous_decisions` now accepts the review contract's `source_freshness` projection and treats it as fail-closed: only `current=True` with `status="current"` permits a `candidate`. Each of the real non-current contract states (`changed`, `missing`, `unreadable`, `unverified`, `unavailable`) makes an otherwise-eligible candidate `needs_confirmation` with the new closed reason `current_source_unverified`; source-staleness reasons are replaced by that reason, while every other existing `needs_confirmation` reason is preserved. A missing freshness argument (the default, so callers outside the contract) is treated as unverified. `build_review_contract` passes its current-run freshness. `CONTRACT_VERSION` remains **1.61.0** and `REVIEW_CARRY_VERSION` remains **1.0.0** because PHASE 3A is still unreleased; the reason enum addition is the only policy change. The 3000-finding latency test now warms both paths and measures seven alternating with/without pairs; two final-tree runs recorded median **167.2 ms** and **193.0 ms**, p90 **284.3 ms** and **217.9 ms**, max **325.6 ms** and **247.2 ms** (all medians < 300 ms and all maxima < 1000 ms). A cProfile pass found no hotspot above 30% (JSON mapping load ≈22% cumulative; evidence pages ≈11%; finding fetch ≈9.5%), so no optimisation was made. `tests/test_construction_review_29_ocr_timeout.py` passes **22/22** under `.venv-ocr` and fails under the system interpreter with `ModuleNotFoundError: No module named 'numpy'` in the OCR worker child: environmental, with no test/worker edit. `tests/test_review_carry.py` is **27 passed**; the two pinned-version files pass **17** and **9**. See the PHASE 3A-F successor note in `PHASE3A_ACCEPTANCE.md`.

## PHASE 3A - READ-ONLY PREVIOUS-DECISION PLANNER (2026-11-12, UNRELEASED)

Engine-only, derive-on-read projection; no schema, no review write, no comparator,
provider, OCR/VLM, scheduler, bridge, Rust, UI, PDF, assistant, installer, release
or installed-data change. New `bim_engine/review_carry.py`
(`REVIEW_CARRY_VERSION` 1.0.0) parses the exact
`Fresh review after verified source change; previous_run=<run-id>` note, validates
the predecessor's database/source root/completed detection, and classifies each
current finding against the nearest human `review_events` decision up to three
display links. `accepted`/`deferred` may be `candidate` only with identical
non-empty evidence page sets, equal per-finding `rule_version`, equal run
`rule_set_version`/`INDEX_RULE_VERSION`/`engine_version` and a matching persisted
Q3 context checker; `rejected`/`resolved`, version/evidence/context changes,
unknown rules and missing metadata are `needs_confirmation` with a closed reason
code. Candidates remain `unreviewed` in every existing count, bucket, PDF and
assistant answer. `build_review_contract` adds `previous_decision` to each finding
and the top-level `review_carry` block; `CONTRACT_VERSION` is **1.61.0**. 19 new production-path tests pass, including a changed-sheet R-D1/R-E1 proof, visual
findings, a read-only before/after hash and a 3000-finding latency probe (90.8–
273.6 ms added across four runs, all below the 300 ms budget). See
`PHASE3A_ACCEPTANCE.md`.

## PHASE 2A - VERIFIED PRE-MIGRATION BACKUP (2026-11-12, UNRELEASED)

Engine-only, fail-closed infrastructure: no DDL, `SCHEMA_VERSION` (18), comparator, provider, OCR/VLM, scheduler, UI, installer, release or installed-data change. An existing file database that is about to be migrated now gets a consistent copy first, written under the same `BEGIN IMMEDIATE` lock as the migration and before the first DDL statement. The file is `<dbfilename>.pre-v<from>-<UTC yyyymmddThhmmssZ>.bak` beside the database (numeric suffix on collision, never overwritten); the backup uses `sqlite3.Connection.backup` from a separate source connection (the transaction-holding connection blocks) with a `wal_checkpoint(TRUNCATE)` + `VACUUM INTO` fallback. The copy is verified open read-only for `PRAGMA integrity_check = ok`, source `user_version`, identical table-name set and identical per-table row counts; any failure deletes the partial file, raises the new `BackupError` (`RuntimeError` subclass, because the storage layer had no dedicated error type) and leaves the original byte-identical and unmigrated. A free-space guard requires 1.2x the logical database size. Rotation keeps only the three newest backups for that exact database filename. `Database.migration_backup_path`/`migrated_from_version` expose the result, and the bridge `upgrade-database` response adds `migration_backup` as a file name only. `open_readonly`/`open_worker`, fresh databases, already-current databases and newer-than-engine refusals never back up. New `tests/test_migration_backup.py` (16 tests, `tmp_path` only) covers all of the above including WAL rows, the fallback, rotation/collision, an existing target never being deleted, copying the backup back to restore the pre-migration file, and two concurrent openers producing exactly one backup and one migration. See `PHASE2A_ACCEPTANCE.md`.

## PHASE 1D - UNSAVED REVIEW DRAFTS ACROSS RELOAD (2026-11-12, UNRELEASED)

Desktop TypeScript-only slice; no engine, Rust, schema, contract or evidence change. A reviewer's unsaved status/note draft is now persisted in a 400 ms-debounced `localStorage` record keyed by project + run + finding (`bim.reviewDraft.v1:`) through a new pure, injectable `review_draft_store.ts`; a reload restores it as dirty with a toast, a changed finding revision drops it with a conflict toast, entries expire after 14 days, storage denial never throws, and a successful save or "Henda breytingum" clears it. The 1B-R unsaved-switch guard is unchanged. The three re-analysis strings now state that earlier decisions remain in the old run's history but are not carried into the new run, each with a Phase 3 revert comment. New `npm run test:review-draft` (11 pure cases) and a localization assertion; typecheck, layout 147/147, build and the desktop contracts pass (`test:assistant` retains its pre-existing 1.3.14 version expectation against engine 1.3.18). Native isolated Tauri/WebView2 proof: 8/8 reload/draft journeys, 0 console/page/request errors, and the three re-analysis strings read from the running app with a real project-C missing-drawings card. See `PHASE1D_ACCEPTANCE.md`.

## PHASE 1C - EVIDENCE ZOOM IN THE MAIN REVIEW PANE (2026-11-12, UNRELEASED)

Desktop TypeScript-only slice; no engine, Rust, schema, contract or evidence-data change. The main Drawing Review source and target panes now call the existing `PdfPane.focusEvidence()` instead of `focusActive()`, so selecting a finding (and stepping through its source/target locations) zooms and centres the evidence. Native point anchors and tiny rectangles are expanded around their centre to a minimum 120 x 120 pt (`EVIDENCE_MIN_FOCUS_PT`) before the scale is computed; sheet-only evidence still falls back to a page change. The existing pane fit-page control (`review.zoom.fitPage`) returns to the whole sheet; no new toolbar chrome. A proven 18 px vertical centring defect (the `.pdf-stage` top margin was omitted from the scroll calculation) is corrected in the same viewer method. New `npm run test:viewer-focus` covers the pure `expandFocusRect` helper. Isolated native Tauri/WebView2 proof: normal rectangle fit 0.20 -> 1.20; tiny 0.20 -> 1.52 with expected 120 pt expansion (direct pane 0.61 -> 4.00); point anchor 0.20 -> 1.52 (direct 0.61 -> 4.00); rotated 90 page 0.74 -> 4.00; different page 0.61 -> 2.95 on page 2; every active overlay fully inside and centred (0,0); sheet-only page change with no zoom; source/target location navigation re-focuses each location; rapid switching settles on the final finding with 0 console/page/request errors. See `PHASE1C_ACCEPTANCE.md`.

## PHASE 1S — AI-KEY REMOVAL ASKS BEFORE DELETING (2026-11-12, UNRELEASED)

Desktop TypeScript-only correction; no engine, Rust, schema or contract change. The Phase 1V D1 defect is closed: settings no longer calls `window.confirm`. A first click on „Fjarlægja lykil“ arms an in-place danger „Staðfesta fjarlægingu“ button and a ghost „Hætta við“ button appears; only a confirm after arming calls `api.deleteAiKey()` (once). Cancel, Escape inside the AI section, any drawer re-render and an 8-second timer disarm without deleting. Two new i18n keys; the pure `nextRemoveState` helper plus `npm run test:settings-remove` cover first-click, confirm, unarmed confirm, double-confirm, cancel, timeout and re-render, and assert `settings.ts` has no `window.confirm`/`window.alert`. Typecheck, layout 147/147, localization, review-list, analysis and assistant-context pass. Isolated native Tauri/WebView2 source-app run: save a throwaway fake key → Remove kept the key and showed the armed buttons → Cancel/Escape/timeout/re-render kept it → Remove → Confirm deleted it once with the success toast; 0 page exceptions/errors during the interaction and Remove disabled again after reopening. See `PHASE1S_ACCEPTANCE.md`.

## PHASE 1V — NATIVE ACCEPTANCE OF PHASE 1A + 1B + 1B-R (2026-11-12, VERIFICATION ONLY)

Verification only, no production source change: the isolated Tauri/WebView2 source app passed 11/11 Phase 1A/1B/1B-R native review-workflow journeys with persisted review events and revisions; the pre-existing settings AI-key removal still does not ask before deleting (the native `dialog.confirm` command is refused and its rejection is unawaited) and is reported, not fixed. See `PHASE1V_ACCEPTANCE.md`.

## PHASE 1B-R — UNSAVED REVIEW DRAFT GUARD IN TAURI (2026-11-12, UNRELEASED)

TypeScript-only correction; no engine, Rust, schema or contract change. The
Phase 1B native limitation is closed: `selectFinding` no longer calls
`window.confirm` (asynchronous in Tauri, always truthy). A different finding
selection while `reviewDraft.dirty` now returns `false`, keeps the selection
and draft intact and shows „Óvistuð athugasemd — vistaðu eða hentu henni áður
en þú skiptir um athugasemd.“. New `shouldBlockSelection(dirty, currentKey,
nextKey)` and `discardReviewDraft()` (current finding only, no-op when clean).
The review detail panel shows „Henda breytingum“ only while dirty. The two
existing callers already restore their previous mode on a refusal and were
verified, not changed; `selectFinding` remains synchronous and other caller
signatures are untouched. Production-state tests (red → green) plus typecheck,
layout 147/147, analysis, assistant-context and localization pass. Native
WebView2 click-through and the installed app are NOT VERIFIED. See
`PHASE1BR_ACCEPTANCE.md`.

## PHASE 1B — ÓYFIRFARIÐ SEM UPPHAFSPUNKTUR (2026-11-12, ÓÚTGEFIÐ)

TypeScript-only review-start slice; no engine, Rust, schema or contract change.
The Results page now opens with a compact **Hefja yfirferð** card above the
summary when current findings are still undecided. The card states
„N athugasemdir án ákvörðunar“ and its **Opna fyrstu óyfirfarnu** button opens
the first finding with no recorded human decision. A newly selected project now
starts the review list on **Óyfirfarið** when current undecided work exists,
otherwise on **Virkar**; the choice is made once per project selection, after the
contract loads, and later same-project refreshes (saving a decision, reanalysis)
preserve the reviewer's chosen view. Opening a finding from Results that the
current view excludes (for example an accepted finding while Óyfirfarið is
selected) widens the list to **Allar** so the detail and list always agree; the
original rejected-in-active behaviour is preserved. Stale/historical findings
(`machine_stale`) are not current pending work: they remain visible in **Allar**
with their review history but are excluded from the undecided count/default and
from the Óyfirfarið queue. `open` remains a recorded decision, not undecided.
New pure helpers `modeToRevealFinding` and `defaultReviewListMode`; tests-first
coverage in `scripts/review_list_test.mjs`. Native isolated DEV Tauri/WebView2
acceptance passed 10/10 journeys. A pre-existing Tauri `window.confirm` async
mismatch leaves the existing synchronous dirty-draft confirmation ineffective in
the native runtime; it is disclosed in `PHASE1B_ACCEPTANCE.md` and was not
changed in this slice. *(Superseded by PHASE 1B-R above.)*

## PHASE 1A — ÓYFIRFARIÐ REVIEW VIEW AND NEXT-UNDECIDED ACTION (2026-11-12, UNRELEASED)

TypeScript-only Drawing Review slice; no engine, Rust, schema or contract change.
The review list gains an explicit **Óyfirfarið** view showing only findings with
no recorded human decision (`review_status` `unreviewed` or missing). `open` is a
distinct, explicitly recorded human review status and is therefore not undecided,
along with accepted, deferred, resolved and rejected. Existing Virkar/Allar/Hafnað
membership and save-following selection are unchanged. A new **Næsta óyfirfarna**
action selects the next undecided finding after the current row within the
selected view, wrapping once, and shows a non-blocking hint instead of wrapping
onto the current finding. `findings.ts` exports the single `isUndecided` rule and
`nextUndecidedFinding`; `scripts/review_list_test.mjs` covers the new view,
navigation and save-following cases. See `PHASE1A_ACCEPTANCE.md`.

## TEIKNINGAYFIRFERÐ 0.9.7 — PRODUCTION PRESENTATION RELEASE (2026-11-12; INSTALLED 2026-11-12)

Built on the release channel from clean source commit `943586d` with
`-ReleaseOcr -OfflineWebView2`; the later documentation successor commit is the
release record and is not part of the installer bytes. 0.9.7 is a
presentation-only production build: **no** schema, comparator,
evidence-admission rule, provider, OCR/model, scheduler or engineering-rule
change, and no installed-data change.

- **Artifact.** `dist/phase6c/release/Teikningayfirferd-Setup-0.9.7-x64.exe`,
  **345,599,526 bytes**, SHA-256
  `0BC6314CB92617AE757F38C5DD39AF1DB7833B884EFF9B36CA0CD5ACCC351527`.
  `build-manifest-0.9.7.json` SHA-256
  `4B2531E7F21C3336C271A7E1C336147FBC8CF0B0982DD6AE734A9135B1078BA9`.
  Main executable `Teikningayfirferd.exe` SHA-256
  `3B6487BF6F404F0675B6FB5CE801D72634AC93DA52E643B12202ABE07BF29531`;
  frozen engine 129 files, `bim_bridge.exe` SHA-256
  `3FB89CDDFC2AF1030776F346B118414024D6117316C09271724E5D43AF4E2C73`,
  tree SHA-256
  `c827177e9525a91bec25f200dca7c228743a7f5b0e16d4f9752944f52b51bc74`
  with the approved three-model OCR payload and bundled offline WebView2
  `1.3.315.17`.
- **Changes.** Truthful legacy coverage wording; current-versus-history
  comparison presentation (**Núverandi samanburðir** / **Saga (úrelt)** and the
  fresh-review callout); the assistant coverage-details row now says
  `Ekki metið (116 síður skráðar)` instead of a fabricated `0 / 116` (found
  during the native UI check); the Review-history arrow `→`, the en-dash
  fallbacks and the opening-property check title are correct UTF-8 Icelandic.
- **Verified (actual build).** The extracted 0.9.7 executable was launched with
  isolated `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` / `WEBVIEW2_USER_DATA_FOLDER`
  on a disposable copy of the legacy 116-sheet database. Results rendered
  `Núverandi samanburðir 0` / `Saga (úrelt) 330`, `Þekja ekki metin í þessari
  keyrslu (116 síður skráðar)` and no `0 af 116`; the assistant answered the same
  phrase and its details row was honest; Review history rendered
  `Óyfirfarið → Samþykkt` with the human event preserved. A fresh ordinary V1
  analysis of the same 116 PDFs (frozen engine) produced **24 current / 0 stale
  comparisons and 22 distinct claims**, coverage 116/116, and the UI showed
  `Núverandi samanburðir 24` with V2 truthfully **not run**. Both PDF kinds
  generated by the frozen engine contain the corrected wording and no fabricated
  zero. Focused Python 162 passed / 1 skipped; frontend typecheck, 147/147
  layout, localization/analysis/review-status contracts; Rust 191 unit + 3
  integration (1 ignored). Closing the app left **no** owned bridge/OCR process.
- **Pre-install state (historical build-verification note).** At build
  verification time the live 0.9.6 application and
  `%LOCALAPPDATA%\Teikningayfirferd` were not written: 2,855 files, 18 project
  databases and `projects.json` SHA-256
  `0E9B6D30041F96F193D8FB4BC844EB5090332442B85E33DEEB11913B143CF1A1` were
  unchanged, and the installed executable was 0.9.6
  (`3E460A2420B14636903C915927807984B36EBE3F55346788F21FC10BA39C067B`).
- **Installed (2026-11-12).** The owner separately authorized and completed the
  controlled per-user installation of this exact artifact over 0.9.6, without
  administrator privileges. Installed `Teikningayfirferd.exe` is 0.9.7 with
  SHA-256
  `3B6487BF6F404F0675B6FB5CE801D72634AC93DA52E643B12202ABE07BF29531` and the
  engine `bim_bridge.exe` is
  `3FB89CDDFC2AF1030776F346B118414024D6117316C09271724E5D43AF4E2C73` (129
  files). All 18 project databases remained integrity-clean and byte-identical
  before/after installation and after a runtime verification session; the full
  data root (2,855 files) and both source drawing folders were unchanged.
  Results/Review, the `→` review-history arrow, the legacy `Saga (úrelt)`
  presentation, both PDF kinds from the installed engine (management 4 pages,
  detailed 12 pages) and the offline assistant were verified; the app closed and
  restarted with no orphan bridge/OCR process. A verified pre-install backup is
  at `C:\Users\goe\Build\_teikningayfirferd_backups\pre-0.9.7\`. See
  `OWNER_INSTALL_097_ACCEPTANCE.md` and `snapshots/owner_install_097/`.
- **USB delivery.** Copied to the identified removable USB drive:
  `D:\Teikningayfirferð\Teikningayfirferd-Setup-0.9.7-x64.exe` (same 345,599,526
  bytes and SHA-256 as the build artifact) with
  `D:\Teikningayfirferð\LESTU_MIG.txt` (SHA-256
  `545F99C9115684C9CB8BA00EF2B97BB91E6E590209F575F5F65A81AC14AB719D`). The copied
  hash and size were re-read from the USB after writing and the volume cache was
  flushed; all 194 pre-existing USB files retained their exact SHA-256/size.
- **Boundary (historical build note).** When this build was recorded it was
  built, artifact-verified and USB-delivered but not yet installed; the owner
  subsequently authorized and completed the installation on 2026-11-12. Any
  distribution beyond the owner-approved USB copy remains subject to a separate
  owner decision. The installer is unsigned. The DEV channel is unchanged
  (0.5.3, qualification `dev-20261111`, SHA-256
  `5ACD1EA95E8E0741D965B256C2D5C0C273E5BB8D6270DAA87F7C5FA720ACB735`).

## POST-INSTALL PRODUCT FINISHING (2026-11-12, SUPERSEDED BY 0.9.7)

Presentation and localized-title corrections for two issues observed in the
installed 0.9.6 production application. Records:
`POST_INSTALL_PRODUCT_FINISHING_2026-11-12.md`. This source slice is delivered by
the 0.9.7 entry above. No schema, comparator,
evidence-admission rule, provider, OCR/VLM model, scheduler, bridge/installer or
installed-data change. The installed 0.9.6 application and its data were not
modified.

- **Legacy comparison freshness explained (no migration).** The historical
  116-sheet run has 330 preserved V2 comparison records but no dependency
  snapshots or pass-scoped coverage rows; 324 are
  `source_dependency_page_missing` and 6 are `source_evidence_incompatible`
  because their chains came from extractor 2.0.0. A disposable fresh review of
  the same 116 PDFs produced 24 current comparison records / 22 distinct value
  claims and preserved the old run's 38 findings, 23 review events and decisions.
- **Truthful legacy wording.** Results, the deterministic assistant and both PDF
  report kinds no longer say `0 af 116 síðum metnar` for a legacy run whose read
  coverage was never recorded; they report that coverage is not evaluated and
  give the registered page count. The comparison card distinguishes
  **Núverandi samanburðir** from **Saga (úrelt)** and tells the reviewer that a
  fresh review can re-establish current comparisons.
- **Icelandic encoding fix.** The Review history arrow was a double-decoded
  UTF-8 literal (U+00E2 U+2020 U+2019) instead of `→` (U+2192); three en-dash
  fallbacks in the same UI file and a double-decoded opening-property check title
  were corrected in source. No reviewer event or stored data was rewritten.

A single normal follow-up release (e.g. 0.9.7) is justified for these display
and wording corrections; no migration engine is required.

## TEIKNINGAYFIRFERÐ 0.9.6 — PRODUCTION AND DEV INSTALLERS (2026-11-11; production 0.9.6 installed 2026-11-12)

Builds the accumulated CR1–CR34 source on the canonical non-administrator
development computer into the two intended channels (`Teikningayfirferð DEV`
and `Teikningayfirferð`). No engineering rule, comparator, schema, provider,
OCR/VLM model, scheduler or installed data changed. Both installers carry an
OCR-qualified 129-file frozen engine with the same approved OCR models and the
bundled offline WebView2 runtime (1.3.315.17). The engine executable hash
differs between the two builds because PyInstaller pins archive timestamps to
each build's source commit (DEV pre-commit `dab60c9`, production `95f96a2`).

- **DEV (qualification).** `dist/qualification/dev-20261111/Teikningayfirferd-Setup-0.5.3-qual-dev-20261111-x64.exe`;
  344,953,007 bytes; SHA-256 `5ACD1EA95E8E0741D965B256C2D5C0C273E5BB8D6270DAA87F7C5FA720ACB735`.
  Product `Teikningayfirferð DEV`, identifier `is.bimreview.teikningar.dev`,
  executable `TeikningayfirferdDEV.exe`, data root
  `%LOCALAPPDATA%\Teikningayfirferd-DEV`; no collision with production.
  Frozen engine `FDCC3E8CC3DCA0C20A5F9F1780876B584C0410384C1CBBF65048CC16381BA270`
  (`-QualificationOcr` marker); app executable
  `BE8E785B86CCD74BEFBB24CB59F54E5DBA84349D6FE70A298D8936E6DAC41EF2`.
- **Production.** `dist/phase6c/release/Teikningayfirferd-Setup-0.9.6-x64.exe`;
  344,960,848 bytes; SHA-256 `1BB21CF136C2C3B05916E4AB93E9015D34F7EA5FE5D31026EE8047A63F56C9DA`.
  Product `Teikningayfirferð`, identifier `is.bimreview.teikningar`,
  executable `Teikningayfirferd.exe`, data root
  `%LOCALAPPDATA%\Teikningayfirferd`, built from clean source commit
  `95f96a2ce011ec6690e972c5024311b5a15a9b90` (`source_dirty=false`). Frozen
  engine `E23959A0FC206AE9F6EC412C78176149222D2E7F9955F196B7AA58F0ABBB2963`
  (129 files, `-ReleaseOcr` marker); app executable
  `3E460A2420B14636903C915927807984B36EBE3F55346788F21FC10BA39C067B`.
- Both artifacts are **unsigned**. Neither was installed; no existing
  installation, WebView2 tree or installed data was modified. Installed-app
  acceptance (native Save As, upgrade, stop/resume, restart) remains **NOT
  VERIFIED** because no isolated disposable Windows profile/VM exists on this
  host. The two known Stage 3/Verkís OCR identity baselines and the bounded
  large-raster OCR runtime limitation are unchanged.

## CR34-R1 - FROZEN CANDIDATE CLOSEOUT AND ISOLATED WINDOWS HANDOFF (2026-11-11, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_34_R1_FROZEN_CANDIDATE_CLOSEOUT.md`,
`CONSTRUCTION_REVIEW_34_R1_ISOLATED_WINDOWS_ACCEPTANCE_HANDOFF.md` and
`snapshots/construction_review_34_r1/`. Internal qualification closeout only;
uncommitted, unreleased, not pushed and not independently reviewed. No
production source, schema, comparator, provider, OCR/VLM model, scheduler,
installer or installed-data change; the CR34 candidate is unchanged.

- **Checkpoint reconciliation.** CR33 payload 3,239 files / 461,127,866 bytes;
  the checkpoint directory is 3,242 / 462,961,411 after its own manifests and
  the CR34 recheck file. CR34 payload 3,120 / 156,913,552; directory 3,122 /
  157,500,471. The 134 CR33-only files are the 129-file staged engine and five
  pytest-cache files; 15 CR34-only files are documentation/evidence. No
  production source is missing. CR34's "nothing was written" claim is corrected:
  it wrote `manifest-recheck-cr34.json` into the CR33 directory.
- **Candidate integrity.** `925DE29B…6C6E6C`, 344,967,239 bytes, manifest
  `FCE606C8…`, checksums `634A53EE…`, engine `FDCC3E8C…` (129 files); all match.
  The artifact is unsigned and unchanged.
- **Branding.** Production `productName` is `Teikningayfirferð` (U+00F0);
  identifier `is.bimreview.teikningar`; correct window title and installer
  metadata; no BETA/PILOT/DEV/RC/Qualification user-facing label. The suspicious
  `Teikningayfirð` occurs only in PHASE13 as a warned typo, not in production or
  CR34. The source version 0.5.3 is below installed 0.9.5; a production release
  needs a new immutable release-channel version.
- **Frozen OCR containment.** Independently observed the frozen parent's Job:
  `bim_bridge.exe --ocr-inference-worker` inside the parent-owned Job
  (`worker_in_job=true`, `parent_in_job=false`), with conhost as the only other
  member. The production harness verified `job_object=true`,
  `termination_authority=job_object`, timeout termination,
  `KILL_ON_JOB_CLOSE`, parent-death cleanup, no orphan and no unrelated process
  loss. Verdict PASS; CR29 is not weakened.
- **Packaging diagnosis.** The two failures were in Tauri/NSIS bundling after a
  successful Rust compile; the precise error was not retained. No crash event,
  partial final artifact, journal or stale setup remains. Packaging determinism
  is **NOT PROVEN**; any rebuild requires owner authorization and a new id.
- **OCR limitations.** The Stage 3 case is a long bounded raster workload under
  a test-runner per-file cap (runner default 900 s; CR34 used 600 s), not an
  unbounded production hang; the 90 s inference deadline and owned-Job
  termination remain. The two Verkís cases are deterministic fail-closed
  identity refusals. No test was removed or weakened.
- **Blocked.** No isolated disposable Windows environment exists. Installed
  acceptance, native Save As in the installed app, restart/recovery, OCR timeout
  in the installed app, multi-page installed runtime/memory, uninstall and
  genuine upgrade remain **NOT VERIFIED**. Do not install over MAIN/PILOT,
  distribute, push, tag or promote the candidate. The single next owner decision
  is to authorize and provide the isolated environment.
- **Production readiness:** **NO-GO**.

## CR34 - INTERNAL QUALIFICATION CANDIDATE, FILE-IMPORT SAFETY AND FROZEN ENGINE (2026-11-11, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_34_ACCEPTANCE.md`,
`CONSTRUCTION_REVIEW_34_SOURCE_AND_BUILD_PROVENANCE.md`,
`CONSTRUCTION_REVIEW_34_FILE_IMPORT_PREFLIGHT.md`,
`CONSTRUCTION_REVIEW_34_FROZEN_ENGINE_AND_OCR.md`,
`CONSTRUCTION_REVIEW_34_ISOLATION_AND_INSTALLED_BOUNDARIES.md` and
`snapshots/construction_review_34/`. Internal qualification exercise only;
uncommitted, unreleased, not pushed and not independently reviewed. No schema,
comparator, provider, OCR/VLM model or installed-data change;
`INDEX_RULE_VERSION` 2.9.19, `RULE_SET_VERSION` 3.14.0 and
`CONTRACT_VERSION` 1.60.0 are unchanged. The permanent product/channel policy is
now recorded in `AGENTS.md`, `README.md`, `RELEASING.md` and `BUILD.md`.

- **Verified source snapshot.** The CR1–CR33 candidate tree was snapshotted
  outside Git (`cr34-source-preflight-20261111T195123Z`): 3,106 files /
  156,778,420 bytes, 0 SHA-256 mismatches. The CR33 checkpoint was re-verified
  read-only (3,241 files, 0 mismatches; the two added entries are its manifests).
- **File-import preflight.** `add_source_drawings` now has executable proof for
  the real copy path: an injected mid-call failure rolls back earlier files,
  case-insensitive and directory collisions are never overwritten, an
  interrupted `.tmp` is neither counted nor reused, uppercase PDFs are accepted,
  zero-byte inputs are refused, and real junction sources/cycles are resolved
  without loop recursion. `count_collection_pdfs` no longer traverses nested
  reparse points. Rust: **191 unit + 3 integration (1 ignored)**.
- **Packaging guards.** All guard suites pass. The previously failing
  `workspace_paths` assertion was corrected by adding the observed truncated
  sibling to the stale **deny list** only (no source folder moved or deleted).
  `-ValidateOnly` confirms the isolated `Teikningayfirferð DEV` identity
  (`is.bimreview.teikningar.dev`, `TeikningayfirferdDEV.exe`,
  `dist/qualification/<id>/`).
- **Frozen engine and OCR.** A 129-file frozen engine was built with
  `bim_bridge.exe` `FDCC3E8C…`, the approved three-model OCR bundle and marker.
  Frozen OCR acceptance: **20 passed / 2 expected native-only skips**; real
  local OCR ran through the packaged worker. CR29 containment tests remain
  **22/22**. Stage 3 real-OCR diagnosis: the 600 s per-file cap is a test-runtime
  limit for large raster attempts (bounded 90 s inference timeout/retries), not
  an unbounded production hang; the two Verkís identity cases remain
  deterministic OCR identity-authority refusals.
- **Candidate artifact.** Unsigned
  `dist/qualification/cr34-qual-01/Teikningayfirferd-Setup-0.5.3-qual-cr34-qual-01-x64.exe`
  (344,967,239 bytes, SHA-256
  `925DE29B931566466E3B388CC31675D7B04BADE55333059F72547884B06C6E6C`,
  built `2026-11-11T21:05:32Z`, source `dab60c9`, dirty qualification tree).
  The Tauri/NSIS bundling step failed twice without a diagnostic and succeeded on
  the third run; packaging is **not demonstrated to be deterministic**.
- **Installation blocked.** No genuinely isolated disposable Windows environment
  is available on this host (no Windows Sandbox, Hyper-V VM, VirtualBox/VMware/
  QEMU, WSL or Docker; MAIN/PILOT are live). The candidate was **not installed**;
  installed workflow, native Save As, database upgrade, uninstall and genuine
  upgrade remain **NOT VERIFIED**. MAIN/PILOT data roots were not modified.
- **Verdict.** Internal qualification **NO-GO for distribution**. Do not
  install, distribute, push, tag or promote the candidate; a production release
  requires a separate owner decision and a clean release-channel rebuild.

## CR33 - COMPLETE DRAWING-ADDITION WORKFLOW AND WINDOWS PROCESS LIFECYCLE (2026-11-11, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_33_ACCEPTANCE.md`,
`CONSTRUCTION_REVIEW_33_USER_DRAWING_WORKFLOW.md`,
`CONSTRUCTION_REVIEW_33_JOB_LIFECYCLE.md`,
`CONSTRUCTION_REVIEW_33_REGRESSION.md`,
`CONSTRUCTION_REVIEW_33_FROZEN_CANDIDATE_PLAN.md` and
`snapshots/construction_review_33/`. Uncommitted, unreleased, not pushed and not
independently reviewed. No schema, comparator, provider, OCR/VLM model,
scheduler, installer, release or installed-data change; `INDEX_RULE_VERSION`
2.9.19, `RULE_SET_VERSION` 3.14.0 and `CONTRACT_VERSION` 1.60.0 are unchanged.

- **In-app drawing addition.** New `choose_pdf_files` / `add_source_drawings`
  Tauri commands and a Results **Bæta við teikningum…** action let the user
  select PDFs and copy them into the project's registered source collection
  after an explicit confirmation. Originals are only read, pre-existing names
  are skipped, files are renamed into place, and a failure rolls back the whole
  call. The ordinary re-analysis is offered next; the card's open-folder action
  is no longer the only way to supply a missing sheet.
- **Verified 115 → 116 journey.** A fresh UI-registered 115-PDF project produced
  19 findings / 24 equal comparisons / 14 missing targets / 89 occurrences. The
  omitted sheet was supplied through the new action; re-analysis produced 18
  findings / 24 equal comparisons / 13 targets / 68 occurrences. The resolved
  item is gone, the old run and its deferred review are preserved, and no new
  engineering comparison became eligible.
- **Truthful counts.** 67 `callout_target` + 2 `body_standalone` absent
  references; the one foreign-project target is reference quality, leaving 68
  document-completeness occurrences across 13 missing targets. 450
  `note_reference` tokens are not drawings.
- **Bridge Job warning.** The CR32 `Access is denied` came from assigning an
  already-exited child (Win32 5). The diagnostic now distinguishes an exited
  child from a live failure and reports the enclosing-job state for the latter;
  no suppression or unsafe termination was added. A forced app kill during a
  live report bridge call terminated the child within 8 s with no orphan or
  partial file; clean close left no bridge process; restart preserved state.
- **Native Save As.** Management (9 pages) and detailed (113 pages) reports were
  saved through the real dialog; cancel created no file.
- **Regression.** Frontend typecheck, 146/146 layout, localization, missing
  drawings, analysis/copy/assistant/review/state contracts and the rendered
  browser card passed (3 pre-existing `verkefni` closed-`<details>` failures
  remain). Rust 183 unit + 3 integration. Isolated Python suite 290 files /
  3 498 passed / 37 skipped / 7 failed in 2 315.9 s; five failures were stale
  pre-CR31 marker-kind fixtures (two CLI and three qualification cases) and now
  pass 3/3 and 13/13 after test/fixture-only corrections, while the two known
  Verkís OCR identity failures and the long Stage 3 OCR timeout remain. The CR33
  checkpoint `cr33-source-final-20261111T1915Z` has 3,239 files / 461,127,866
  bytes with 0 SHA-256 mismatches.
- **Verdict.** Source-app scope **PASS** (self-acceptance); frozen candidate
  **NOT RELEASED**. The next step is a separately authorized disposable frozen
  BETA candidate acceptance.

## CR32 - REAL-SUBJECT ADJUDICATION AND USER-ASSISTED MISSING DRAWINGS (2026-11-11, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_32_ACCEPTANCE.md`,
`CONSTRUCTION_REVIEW_32_REAL_SUBJECT_ADJUDICATION.md`,
`CONSTRUCTION_REVIEW_32_MISSING_DRAWING_WORKFLOW.md`,
`CONSTRUCTION_REVIEW_32_AECBENCH_AND_DATASETS.md`,
`CONSTRUCTION_REVIEW_32_WINDOWS_AND_REGRESSION.md` and
`snapshots/construction_review_32/`. Uncommitted, unreleased, not pushed and not
independently reviewed. No schema, comparator, provider, OCR-model, scheduler,
installer, release or installed-data change; `CONTRACT_VERSION` remains 1.60.0
and `INDEX_RULE_VERSION` 2.9.19.

- **Permanent user-centred principle.** An absent drawing is not automatically
  an incorrect drawing; a reference to a drawing outside the supplied collection
  is preserved as documentary completeness, never silently suppressed and never
  presented as an engineering defect.
- **Real-subject adjudication.** The 116-sheet SET-A set has 3 279 annotations /
  2 551 supported / 958 qualified semantic subjects (954 generic feature spans +
  4 leader-bound extents), 208 navigation edges and 304 related page pairs. 24
  comparison records / 22 distinct claims remain (4 type-level = 2 S2 claims +
  20 project-property). **0 new same-subject cross-drawing checks** are
  admissible: the column-schedule type labels are separate declaration-anchor
  views with no region, so binding a label to its section would require a
  forbidden layout/similarity guess.
- **User-assisted missing drawings.** Results gains **“Teikningar sem vantar í
  safnið”** (identifier, resolution status, source drawings, occurrences,
  reviewer state) with real **Opna teikningamöppu** and **Endurgreina eftir
  viðbót** actions. No second store, file manager or automatic retrieval. A
  disposable 115→116-sheet proof resolved the removed target
  (`21031-TC-902-20100-3-00-001`, 21 occurrences), preserved the prior run and
  its accepted review, and inserted no duplicate comparison. All 67 absent
  `callout_target` and 2 `body_standalone` references are surfaced; 450
  unresolved `note_reference` tokens are not drawings.
- **AEC-Bench correction.** The claimed printed `3 / L7-05` callout is not present
  in the extractable native text of the 27-page Lear Theater asset; `L7-05`
  appears only in the index, the `1/L7-05`/`2/L7-05` schedule rows and the page-13
  title block. CR31's “parser missed it” statement is not reproducible as a text
  callout. The real unshipped gap is the US detail#/sheet# convention; no
  speculative parser was added.
- **Verification.** Frontend typecheck, 146/146 layout, localization/analysis/
  copy/assistant/review/state contracts and the new missing-drawings unit test
  pass; the rendered browser harness passes the card with 3 pre-existing
  `verkefni` closed-`<details>` failures; Python focused 140 passed / 1 skipped;
  Rust 179 unit + 3 integration (1 ignored). The isolated source Tauri/WebView2
  app rendered the card with 13 real missing targets, navigated a row to Review
  and opened/cancelled the reanalysis confirmation. Native Save As, full
  folder-to-review, reports, restart and the installed/frozen app remain NOT
  VERIFIED; the full Python suite and real OCR baselines were not run.
- **Verdict.** IMPLEMENTATION BLOCKED for the full CR32 scope (no admissible new
  same-subject check; full Windows/frozen acceptance open).

## CR31 - FINDING PRECISION, R-J6 AUTHORITY AND REAL-WORLD ACCEPTANCE (2026-11-11, UNRELEASED)

Record: `CONSTRUCTION_REVIEW_31_ACCEPTANCE.md`,
`CONSTRUCTION_REVIEW_31_RJ6_AUTHORITY.md`,
`CONSTRUCTION_REVIEW_31_FINDING_PRECISION.md`,
`CONSTRUCTION_REVIEW_31_CROSS_DRAWING_AND_DATASETS.md` and
`snapshots/construction_review_31/`. Uncommitted, unreleased, not pushed and not
independently reviewed. No installer, installed-data, provider, OCR-model,
schema or `INDEX_RULE_VERSION` change.

- **R-J6 project and identity authority.** `LEVEL_CONSISTENCY_VERSION` 1.1.0
  requires a native printed project number, or the single native project present
  in the run; two projects sharing a series can never meet. It records
  `numerically_rank_correlated_level`, `independent_storey_identity=false`,
  `printed_value_order_used_for_rank=true` and `correspondence_proven=false`, and
  replaces “same storey” wording with rank-based coordination. A bounded
  compatible-subgroup pass recovers `13-05`/`13-10`; the real `13-07`/`13-09`
  −20 mm inquiry is preserved (SET-C: 4 checks, 3 consistent, 1 different).
- **R-B1 precision.** Unknown marker kind is `insufficient_evidence`, not a
  finding. SET-A: 20 raw findings retained as stale history, 0 current.
- **R-D1 precision.** Absent target → `document_completeness` (not an engineering
  defect, never suppressed); malformed/foreign → `reference_quality`. SET-A: 13
  document-completeness (2 groups) + 5 reference-quality, 7 current issue groups.
- **R-E1 precision.** An overlapping compiled submission is one
  `duplicate_submission_context`; two independent single-sheet documents with one
  number remain an identifier conflict. SET-C: 8 rows → 4 document-context
  groups.
- **Cross-drawing measurement.** SET-A: 304 related page pairs, 208 navigation
  view references, 4 type-level + 20 project-property equal checks, 301 pairs
  without a subject (284 both absent, 17 one side absent, 0 both-present-no-shared
  identity). No subject was invented; the gap is reported by reason.
- **AEC-Bench.** Read-only Lear Theater evaluation: 27/27 identities, 3 external
  references clean, planted `3 / L7-05` callout not extracted (defect not
  evaluated, no false finding). Asset not committed or redistributed.
- Versions: `RULE_SET_VERSION` 3.14.0, `CONTRACT_VERSION` 1.60.0,
  `COVERAGE_VERSION` 1.25.0, `REPORT_VERSION` 1.5.35, `ASSISTANT_VERSION` 1.3.18,
  `NATIVE_DIMENSION_COMPARISON_VERSION` 1.22.0; `INDEX_RULE_VERSION` 2.9.19 and
  schema v18 unchanged. Focused regression 418 passed / 3 skipped.

## CR30 - CROSS-DRAWING STOREY-LEVEL CONSISTENCY AND CR29 HARDENING (2026-11-11, UNRELEASED)

Record: `CONSTRUCTION_REVIEW_30_ACCEPTANCE.md`,
`CONSTRUCTION_REVIEW_30_LEVEL_COORDINATION_WORKFLOW.md`,
`CONSTRUCTION_REVIEW_30_CR29_HARDENING.md` and
`snapshots/construction_review_30/`. Uncommitted, unreleased, not pushed and not
independently reviewed. No installer, installed-data, provider, OCR-model or
schema change.

- **CR29 F1–F5 hardening.** `_worker_interpreter()` fails closed when the direct
  base interpreter is missing; it no longer returns the venv/Store redirector
  that can escape the owned Job. `_resume_process()` resumes only the intended
  primary thread and checks the `0xFFFFFFFF` `ResumeThread` sentinel.
  `_terminate_process_verified()` verifies identity and terminates through the
  same retained kernel handle (no second PID-based acquisition). The poisoned-PID
  test now exercises the real guarded fallback. The CR29-R3 recovery manifest is
  reconciled to **2,721 files / 0 mismatches**, including the four previously
  omitted nested evidence `manifest.json` files. F8 remains a documented
  release-hardening item. CR29 source containment is conditionally accepted;
  frozen-runtime acceptance remains outstanding.
- **R-J6 cross-drawing storey-level consistency.** New
  `bim_engine/level_consistency.py` (`LEVEL_CONSISTENCY_VERSION` 1.0.0, rule
  `R-J6`, category `level_elevation_consistency`) reads explicit native `GK`
  finished-floor levels and pairs them by ascending rank within the page's level
  set, corroborated by all-but-one levels agreeing within 5 mm and the datum
  agreeing. The printed elevation is the property, never the identity. A
  difference is an advisory type-level cross-drawing inquiry; different counts,
  ambiguous alignment, fewer than three levels, the same drawing and different
  series are explicit refusals.
- **Real evidence.** The real 75-page architectural set `case-USK23070155` gives
  8 pages with GK sets, 3 aligned checks, 2 consistent and one real inquiry:
  `13-09` `GK +40,27` (40.270 m) vs `13-07` `GK +40,25` (40.250 m), −20 mm. R-J3
  (128/128) and R-J4 (2/2) are preserved; the 44-sheet 18-comparison / 10-claim
  baseline is protected by the untouched comparison path and focused regression.
- **Product integration.** `RULE_SET_VERSION` 3.13.0, `COVERAGE_VERSION` 1.24.0,
  `CONTRACT_VERSION` 1.59.0, `REPORT_VERSION` 1.5.34,
  `ASSISTANT_VERSION` 1.3.15; `INDEX_RULE_VERSION` 2.9.19 and schema v18
  unchanged. Both production PDF kinds contain the finding, category and coverage
  paragraph; the assistant narrates the level checks. The actual isolated
  Tauri/WebView2 source app showed the two-pane marked evidence, a UI review
  decision (`Samþykkt → Hafnað`, revision 2) surviving a full app-process
  restart, and the assistant answer. Native Save As was not automated;
  installed/frozen acceptance and a genuine upgrade remain **NOT VERIFIED**.
- **Tests.** `tests/test_construction_review_30_level_consistency.py` (12
  production-path tests); full isolated suite **289 files / 3,491 passed / 37
  skipped / 3 failed / 0 errors / 1 crashed-and-timed-out file** (pre-fix CR29
  count assertion now 22/22; two known Verkís OCR baselines; known
  `test_phase9_evidence_identity.py` crash/timeout; hung legacy
  `test_ocr_stage3_real.py` killed and not counted as passing). The real
  cross-discipline potential is proven only with a controlled production-path
  fixture, not a real professional cross-discipline pair.

## CR29-R3 - OCR CONTAINMENT CORRECTION: REAL INTERPRETER OWNERSHIP AND CREDENTIAL ISOLATION (2026-11-11, UNRELEASED)

Record: `CONSTRUCTION_REVIEW_29_R3_CONTAINMENT_CORRECTION.md` and
`snapshots/construction_review_29_r3/`. This corrects the CR29 containment claim
after the independent CR29-R2 review proved that only the venv/Store launcher
was in the Windows Job (`IsProcessInJob=true` for the launcher,
`IsProcessInJob=false` for the real interpreter). The CR29 evidence and record
are preserved; the incorrect launcher-only claim is superseded.

- **Actual interpreter ownership.** `bim_engine/ocr_worker.py` now launches
  `sys.base_prefix\python.exe` directly (using CPython's
  `__PYVENV_LAUNCHER__` contract in a venv) instead of the redirector, so the
  Popen process is the real interpreter. The child is created with
  `CREATE_SUSPENDED`, assigned to the owned Job before it can run or spawn, then
  resumed. Job creation, assignment, membership and resume failure are
  fail-closed: inference is not started under a false hard-timeout claim.
- **Verified termination and PID-reuse protection.** The ready handshake reports
  the interpreter PID, its Windows creation FILETIME and actual image path; the
  parent re-verifies identity and `IsProcessInJob` before accepting work.
  Termination is `TerminateJobObject` plus `KILL_ON_JOB_CLOSE`; a verified
  creation-time process handle is only a final fallback. A bare child PID is
  never kill authority.
- **Truthful runtime facts.** `launcher_in_job`, `interpreter_in_job`,
  `interpreter_pid`, `termination_authority` and the actual termination outcome
  are reported separately. `job_object` is true only when the actual interpreter
  was verified inside the Job.
- **Credential isolation.** The child environment is a strict allowlist. Names
  such as `MY_PROVIDER_CREDENTIAL`, `GOOGLE_APPLICATION_CREDENTIALS`,
  `MY_PROVIDER_AUTH` and `AWS_ACCESS_KEY_ID`, V2/visual consent flags and
  app/data-root values never reach the child, independent of naming convention.
  A running-child probe verifies the exact environment; secret values are absent
  from errors, stderr and scratch artifacts.
- **64-bit handle correctness.** `OpenProcess`, `WaitForSingleObject`,
  `CloseHandle`, `CreateJobObjectW`, `AssignProcessToJobObject`,
  `IsProcessInJob`, `OpenThread`/`ResumeThread` and
  `QueryFullProcessImageNameW` now use pointer-sized `ctypes` prototypes.
- **Evidence reconciliation.** `snapshots/construction_review_29/suite-summary-corrected.json`
  is regenerated from the authoritative runner 1.0.2 `suite-isolated.json`
  (288 files / 3,482 passed / 37 skipped / 14 failed / 0 errors / 0 crashes /
  0 timeouts). The stale runner 1.0.1 summary is preserved as
  `suite-summary-runner-1.0.1-legacy.json`. The 27 extra skips were previously
  uncounted, not newly disabled; one removed failure was a real package-import
  correction and one a corrected stale expectation. The 14 remaining failures
  are the known Stage 3/Verkís OCR identity/reference limitations, not defects
  fixed by containment.
- **R3 suite result.** The CR29-R3 suite run on the final focused tree is
  **288 files / 3,490 passed / 37 skipped / 14 failed / 0 errors / 0 crashes /
  0 timeouts** (`snapshots/construction_review_29_r3/suite-isolated.json`).
  3,490 is the CR29 3,482 baseline plus the 8 new R3 tests; the same two known
  files (`test_ocr_stage3_real.py`: 12, `test_real_drawing_verkis_regression.py`:
  2) account for all 14 failures.
- **Evidence.** Focused `tests/test_construction_review_29_ocr_timeout.py`
  (**21 tests**, including a GIL-holding native stall, suspended-creation race,
  fail-closed assignment, breakaway refusal, concurrent independent Jobs,
  environment isolation and secret-leak checks). The R3 process probe records
  launcher=interpreter PID, both `IsProcessInJob=true`,
  `termination_authority=job_object`, a terminated GIL-holding stall and the
  exact child environment. The actual source Tauri/WebView2 app passed on a
  freshly rebuilt R3 run: 4/4 pages, the exact `job_object` timeout limitation,
  accepted R-J1 inquiry, assistant, reload persistence, control project and 0
  console/page/request errors. Frozen execution, installed GUI, native Save As
  and a naturally occurring ONNX hang remain **NOT VERIFIED**. No schema,
  comparator, provider, OCR model, scheduler, installer, release or
  installed-data change.
- **Verdict.** Containment implementation gates passed for the corrected OCR
  runtime scope; a new targeted independent adversarial review is required.
  This is not self-certification and not Engineering BETA readiness. Do not
  begin CR30 or build/install/release.

## CONSTRUCTION REVIEW-29 - HARD OCR EXECUTION BOUNDARIES, SAFE RECOVERY AND OPERATIONAL ACCEPTANCE (2026-11-10, UNRELEASED)

**Superseded in part by CR29-R3 (2026-11-11):** this entry's claim that the
owned Job contained both the launcher and the real interpreter was disproved by
the independent CR29-R2 review. The Job contained only the launcher on the
venv/Store path. Preserve this entry as history; use CR29-R3 for the actual
containment guarantee.

Records: `CONSTRUCTION_REVIEW_29_SCOPE_AND_BASELINE.md`,
`CONSTRUCTION_REVIEW_29_OCR_RUNTIME.md`,
`CONSTRUCTION_REVIEW_29_REGRESSION_AND_ACCEPTANCE.md`,
`CONSTRUCTION_REVIEW_29_ACCEPTANCE.md` and
`snapshots/construction_review_29/`.

- **Actual hard per-inference boundary.** New `bim_engine/ocr_worker.py`
  (`OCR_INFERENCE_WORKER_VERSION` 1.0.0) moves the production OCR engine into
  one persistent child process. The parent enforces
  `Config.ocr_inference_timeout_s` (default 90 s), then calls
  `TerminateProcess` (`Popen.kill`), reaps the child and raises the new
  `OcrErrorCode.INFERENCE_TIMEOUT`. A terminated inference is never accepted as
  completed or empty. This closes the CR28 residual limitation.
- **Safe continuation.** The next region may start a fresh child. Per-page (2)
  and per-run (4) timeout caps plus a run-level worker-start cap prevent
  unlimited restart loops; after a cap, remaining regions fail explicitly with
  `backend_unavailable`. A timeout page is forced `partially_analyzed`, and the
  review contract, both PDF sources and the assistant receive the explicit
  limitation. Committed evidence and human review/history are preserved.
- **No orphan and no stale write.** The child has no DB handle, no provider
  credential (the parent filters those environment variables) and no network
  transport. It watches the parent process handle and exits if the parent is
  killed. The parent validates the child PID/protocol/manifest and the
  result's region/page/source/render identity before accepting a result.
- **Frozen compatibility by construction.** The frozen bridge re-enters
  `bim_bridge.py --ocr-inference-worker` from the same executable; the existing
  PyInstaller spec already collects all `bim_engine` submodules and the approved
  OCR payload. No second interpreter or model copy is added. Frozen/installed
  acceptance is NOT VERIFIED (no build/install authorized).
- **Fast path unchanged.** The wrapper and child are lazy; a native-only page
  and a warm-cache hit start no worker. Same-page A/B on the controlled clean
  raster page: 14.5 s isolated vs 12.9 s direct (12.3 % overhead, 1.53 s child
  startup; earlier 8.3 % run noted); peak process-tree working set ~687 MiB.
- **Failure reconciliation.** The historical run-liveness `socket` audit failure
  is corrected by using `platform.node()` (local hostname; no network import).
  The full-suite 12 Stage 3 real-OCR and 2 Verkís failures (15 Stage 3 in the
  standalone run) are classified as an OCR identity limitation (body-role OCR is
  not identity authority; merged title rows/spatial candidates fail the
  labelled-field policy), not a CR29 regression. The Stage 4B2R overall-coverage expectation is classified as a
  stale pre-CR26 assertion; the native comparison remains `engineering_complete`.
  No assertion was weakened. Final isolated suite (runner 1.0.2): **288 files /
  3,482 passed / 37 skipped / 14 failed / 0 errors / 0 crashes / 0 timeouts
  (2,841.8 s)**; the 14 are the 12 Stage 3 + 2 Verkís identity/reference cases.
  The first runner 1.0.1 summary parser undercounted 20 passed and 27 skipped
  tests in the failing files; the pre-fix run is preserved as
  `snapshots/construction_review_29/suite-isolated-pre-fix.json` and the parser
  is fixed in 1.0.2.
- **Review corrections (same slice).** The CR29 review's two critical and four
  warning findings were corrected in the existing architecture. Termination now
  uses an owned Windows Job object (`TerminateJobObject`) containing the launcher
  and real interpreter; no child PID is kill authority and a poisoned-PID test
  proves an unrelated process is not terminated. Startup attempts are counted
  before the ready handshake, so spawn failure/startup timeout/protocol/identity
  failures consume the page/run caps. The child environment uses the redaction
  secret vocabulary and provider-consent scrub. Startup timeouts map to the
  public `INFERENCE_TIMEOUT` contract (`phase=startup`); the stderr tail is
  captured before cleanup. A timeout stops all further rotation/deskew attempts,
  counts actual terminations, and distinguishes a retained validated read from a
  withheld region. Identical image data is staged once per image and reused across
  rotations. The focused file now has **13 tests** covering these regressions.
- **Versions.** `OCR_INFERENCE_WORKER_VERSION` 1.0.0,
  `OCR_INTEGRATION_VERSION` 1.5.0; `INDEX_RULE_VERSION` 2.9.19, schema v18,
  `RULE_SET_VERSION` 3.12.0, `COVERAGE_VERSION` 1.23.0, `CONTRACT_VERSION`
  1.58.0 and `ASSISTANT_VERSION` 1.3.14 unchanged. `REPORT_VERSION` 1.5.33:
  both PDF kinds carry the exact OCR hard-timeout limitation in their final
  limitations section instead of only the truncated concise coverage list.
  No comparator, provider, OCR-model, VLM, scheduler, installer or installed
  data change.
- **Verdict.** Implementation gates passed for the bounded OCR runtime scope;
  Engineering BETA readiness remains **NO-GO/PARTIAL** on the wider engineering
  evidence and frozen-delivery gates. See the CR29 acceptance record.

## CONSTRUCTION REVIEW-28 - RASTER-TO-ENGINEERING VERTICAL SLICE AND OCR OPERATIONAL GATE (2026-11-10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_28_SCOPE_AND_BASELINE.md`,
`_RASTER_VERTICAL_SLICE.md`, `_OCR_RELIABILITY_AND_PERFORMANCE.md`,
`_NATIVE_ACCEPTANCE.md`, `_ACCEPTANCE.md` and
`snapshots/construction_review_28/`.

- **One narrow read-side raster authority.** New
  `RASTER_QUALIFIED_READING_VERSION` 1.0.0 in `raster_dimensions.py` and
  `DIMENSION_CHAIN_VERSION` 1.1.0 admit a CR27 corroborated apparatus reading to
  the existing R-J1 rule only when the apparatus, real line/terminations, one
  agreeing declared scale, explicit resolved view scale, established mm unit,
  positive value and value-independent text association all hold. Native and
  raster readings are separate authorities and never mix in a chain.
- **Advisory boundary preserved.** The persisted annotation remains
  `status=observed` and `comparison_eligible=0`; a raster discrepancy is an
  advisory inquiry, not a confirmed defect; provenance includes render hash,
  clip, DPI, tick count, scale checks and seed bbox.
- **OCR unit context.** `OCR_ENGINEERING_EVIDENCE_VERSION` 1.3.0 adds a printed
  page-level mm declaration recovered by OCR to the view/unit detection spans.
  It cannot create an annotation.
- **Controlled image-only proof.** Verified image-only derivatives (0 native
  text, 0 native paths, 1 image) of a 300 + 200 + 300 = 800 / 1:10 sheet produced
  1 exact raster chain through the real local OCR + production path; the native
  counterpart produced the same 800. Changed overall 810 → one advisory inquiry
  (−10 mm); ambiguous scale, missing termination, interrupted line, decoy line,
  changed-value decoy and OCR glyph error all refused safely.
- **OCR reliability.** A near-zero page budget interrupted a two-page run with
  6 pending regions and no crash; a fresh process resumed the same run
  (attempts 2/1), completed both pages, and produced one exact and one advisory
  chain. A single ONNX inference still has no hard per-region wall-clock timeout
  (residual BETA limitation).
- **Performance.** Fresh single page 15.98 s (15.36 s OCR, ~0.45–0.85 s
  non-OCR), 844.2 MiB peak. R-J1 itself is milliseconds.
- **Native source-app acceptance.** Actual isolated Tauri/WebView2 debug app:
  Results coverage (2 chains, 2 raster, 1 exact, 1 disagreement), advisory
  review evidence, assistant (2 chains / 1 disagreement / 2 raster), both PDFs
  through native Save As (management 5 pages, detailed 8 pages), cancel with no
  file, accepted review event persisted across reload, and
  `visual_model_responses=0`.
- **Versions.** `RASTER_APPARATUS_VERSION` 1.1.0, `DIMENSION_CHAIN_VERSION` 1.1.0,
  `OCR_ENGINEERING_EVIDENCE_VERSION` 1.3.0, `INDEX_RULE_VERSION` 2.9.19,
  `RULE_SET_VERSION` 3.12.0, `COVERAGE_VERSION` 1.23.0,
  `CONTRACT_VERSION` 1.58.0, `REPORT_VERSION` 1.5.32,
  `ASSISTANT_VERSION` 1.3.14; schema v18 and the comparator unchanged.
- **Tests.** CR28 deterministic 24 passed; real OCR 2 passed; focused
  regression 161/161 (after the version-assertion update); frontend 146/146 and
  contracts; WCU 49-page native re-index 244 supported / 8 exact R-J1 / 0
  raster. Rust 179 unit + 3 integration (1 ignored). Final isolated Python
  suite: **287 files / 3,407 passed / 10 skipped / 16 failed / 0 errors /
  0 crashed / 0 timed out** (2,637.2 s); all 16 are the documented historical
  baselines (socket audit 1, real-OCR stage3 identity 12, Verkís OCR identity 2,
  Stage 4B2R coverage expectation 1). Packaging passes except the known
  environment-only mojibake-third-sibling assertion.
- **Readiness.** Raster-origin R-J1 works on the controlled image-only
  derivative; genuine archival scanned-chain generalization and the hard
  per-region OCR timeout remain unproven. Engineering BETA is **PARTIAL** for
  scanned drawings with reduced functionality, not a general scanned-engineering
  claim.

## CONSTRUCTION REVIEW-27 - RASTER DIMENSION EVIDENCE, OCR RUNTIME RELIABILITY AND PRODUCTION INTEGRATION (2026-11-10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_27_SCOPE_AND_EXISTING_CAPABILITIES.md`,
`_RASTER_ORACLE_AND_SOURCE_QUALITY.md`, `_OCR_RELIABILITY.md`,
`_IMPLEMENTATION_AND_TESTING.md`, `_ACCEPTANCE.md`,
`_ENGINEERING_BETA_READINESS.md`, `snapshots/construction_review_27/`.

- **One bounded advisory raster capability.** New
  `bim_engine/raster_dimensions.py` (`RASTER_APPARATUS_VERSION` 1.0.0, method
  `segment_ticks_v1`) segments a real dimension line at independent tick/
  extension crossings instead of collapsing the whole string. On the genuine
  200 dpi HABS IL-1105 sheet 3 it recovers **12/12** adjudicated apparatus spans
  within 0.44% of the declared 1:48 scale (CR26 morphology 0/12; HoughLinesP
  0/12 and 293.66 s, rejected).
- **Value independence.** Same pixels and bbox, `22'-0"` → `25'-0"`: identical
  line/span, corroboration admitted → withheld; the geometry is not redirected.
- **Advisory only.** The pass runs inside an OCR-required page, records
  `evidence_json["raster_apparatus"]`, never sets native geometry fields, never
  changes `status=observed`/`comparison_eligible=false`, and creates no subject,
  comparison or finding. Coverage adds
  `annotations_raster_apparatus_corroborated/withheld/ambiguous`.
- **Source-quality truth.** The public LOC TIFFs are 200 dpi service derivatives
  (7,200 × 4,800, 99,046 bytes); the 400 dpi archival master is not publicly
  exposed. No upscaling is claimed.
- **OCR reliability.** The representative `test_ocr_stage3_real` identity
  failure reproduces identically on the CR25 checkpoint. `test_ocr_engine.py`
  passes 24/24 in isolation; the historical long-lived native crash/timeout is
  not proven fixed. The page budget/cancel and worker lease remain the
  containment; a single-region stall is a residual limitation.
- **Versions.** `COVERAGE_VERSION` **1.22.0**, `CONTRACT_VERSION` **1.57.0**,
  `REPORT_VERSION` 1.5.31, `RASTER_APPARATUS_VERSION` 1.0.0;
  `INDEX_RULE_VERSION` 2.9.18, `RULE_SET_VERSION` 3.11.0 and schema v18
  unchanged. No re-index is forced; existing OCR indexes do not silently gain
  the new evidence.
- **Tests.** New CR27 12 passed; focused 129 passed; offline core 51 passed; OCR
  units 40 passed/1 skipped; Rust 179 unit + 3 integration (1 ignored);
  frontend 146/146 and contracts; packaging guards pass except the known
  environment-only third-sibling assertion. Final frozen-tree isolated Python
  suite: **285 files / 3,381 passed / 10 skipped / 16 failed / 0 errors /
  0 crashed / 0 timed out** (2,229.1 s); all 16 failures are the documented
  baselines (socket audit, real-OCR stage3 identity x12, Verkís OCR identity x2,
  Stage 4B2R coverage expectation). See
  `CONSTRUCTION_REVIEW_27_IMPLEMENTATION_AND_TESTING.md` and
  `snapshots/construction_review_27/suite/`.
- **Readiness.** Engineering BETA remains **NO-GO** for a general engineering
  claim: raster apparatus is advisory, no raster subject/comparison exists, and
  cross-discipline validation is still blocked by source evidence.

## CONSTRUCTION REVIEW-26 - RASTER ENGINEERING EVIDENCE AND COVERAGE TRUTH (2026-11-10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_26_SCOPE_AND_BASELINE.md`,
`_RASTER_BENCHMARK_AND_DECISION.md`, `_REPORTING_RECONCILIATION.md`,
`_IMPLEMENTATION_AND_TESTING.md`, `_ACCEPTANCE.md`,
`_ENGINEERING_BETA_PROGRESS.md` and `snapshots/construction_review_26/`.

- **Raster benchmark, not raster support.** Two genuine public-domain HABS
  Farnsworth House archival scans (200 dpi, 1-bit, 7200 x 4800) and a controlled
  300 dpi image-only derivative were measured. Apparatus-first raster geometry
  recovered dimension lines and terminations (2 of 3 native supported dimensions
  matched within about 0.5 pt on a clean derivative), but the production
  detector still chose between competing raster lines and produced extra
  supported annotations. Architectural fractional-inch OCR was not faithful at
  200 dpi (for example `77'-0 5/8"` read as `77-4/8`). No genuine scan produced a
  qualified subject or a completed engineering check. **No production raster
  admission was implemented.**
- **One bounded production truth correction.** A page that required a raster/OCR
  read is no longer reported as engineering-complete when it has no
  scale-corroborated dimension annotation or qualified geometric measurement. The
  genuine HABS plan moves from `analyzed_with_no_reportable_findings` /
  `engineering_rules=complete` to `partially_analyzed` / `partial` with an
  explicit limitation. Findings, comparisons, admissions, review events and the
  schema are unchanged.
- **Versions.** `COVERAGE_VERSION` **1.21.0**, `CONTRACT_VERSION` **1.56.1**,
  `REPORT_VERSION` **1.5.31**; `INDEX_RULE_VERSION` 2.9.18, `RULE_SET_VERSION`
  3.11.0 and schema v18 unchanged. No re-index is required.
- **Reconciliation.** The 44-sheet 7 issue groups (3 rule + 4 visual), 4 visual
  findings, 31 ledger / 13 current / 5 claim historical snapshot, and CR25's 18
  current / 10 claims are different projections of different runs, not a lost
  finding. WCU's 3 rule findings and 0 visual findings explain the same
  difference. See `CONSTRUCTION_REVIEW_26_REPORTING_RECONCILIATION.md`.
- **Tests.** New CR26 coverage-truth tests; 2 passed. OCR integration + CR26 12
  passed. Focused version/report/contract 64 passed. Rust 179 unit + 3
  integration (1 ignored), frontend 146/146 and analysis/assistant contracts
  passed, packaging guards passed except the known workspace sibling condition.
  Complete isolated Python suite: **284 files / 3,369 passed / 10 skipped / 16
  failed / 0 errors / 1 crashed-timed-out file**. The 16 failures are documented
  baselines (socket audit, real-OCR title-block/deskew identity, two Verkís OCR
  identities, one Stage 4B2R coverage expectation); the first OCR stage3 failure
  was reproduced on the CR25 checkpoint, proving it predates CR26. See
  `CONSTRUCTION_REVIEW_26_IMPLEMENTATION_AND_TESTING.md` and
  `snapshots/construction_review_26/suite-isolated.json`.
- **Source search.** No new coherent professional architectural + structural
  (+ MEP) PDF package was acquired. The strongest lead (Rinker Hall, University
  of Florida) is a complete professional set but the site states all rights
  reserved and forbids reproduction without prior written permission; ASC67
  rights are unproven; the CC BY-SA farmhouse is architectural only. HABS
  Farnsworth remains historical public-domain raster evidence, not contemporary
  multidisciplinary coordination. See
  `snapshots/construction_review_26/source-search.json`.
- **Not verified.** No installed/frozen BETA candidate, native Save As,
  stop/resume, professional cross-discipline raster generalization, metric
  raster measurement or independent review. Do not install, release, push, tag
  or alter MAIN/PILOT/USB from this slice.

## CONSTRUCTION REVIEW-25 — CROSS-DRAWING CORRESPONDENCE INTEGRITY (2026-11-10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_25_SCOPE_AND_BASELINE.md`,
`_CORRESPONDENCE_AUTHORITY_AUDIT.md`, `_IMPLEMENTATION_AND_TESTING.md`,
`_REAL_SOURCE_AND_BENCHMARK.md`, `_NATIVE_ACCEPTANCE.md`,
`_ENGINEERING_BETA_PROGRESS.md`, `_RASTER_ASSESSMENT.md`, `_ACCEPTANCE.md` and
`snapshots/construction_review_25/`.

- **One bounded admission correction.** CR24 promoted a *page-level* printed
  note/mention to subject identity: a general body note between two different
  drawings could compare two same-printed-mark subjects even when the referenced
  view carried a different subject. The different-drawing revision path now
  requires the existing CORE-Q5 subject-local binding (printed callout to exactly
  one target view; both readings inside the referenced views). Page notes,
  mentions, a callout to another view, same-mark reuse and ambiguous target views
  are refused with `cross_drawing_subject_local_reference_unproven`. The page
  relationship remains truthful provenance. `NATIVE_DIMENSION_COMPARISON_VERSION`
  **1.21.0**, `CONTRACT_VERSION` **1.56.0**, `REPORT_VERSION` **1.5.30**;
  `INDEX_RULE_VERSION` 2.9.18, `RULE_SET_VERSION` 3.11.0, coverage 1.20.0 and
  schema v18 unchanged.
- **Revision semantics.** `cross_drawing_revision` records
  `revision_claim=false` and independent revision histories with no chronology;
  same-base CORE 3B ownership is unchanged. Issue/stage compatibility is not
  separately established and is recorded as a limitation.
- **Adversarial result.** The CR24 model-derived clinic page-note equal and
  changed cases are now correctly refused; a controlled subject-local callout
  preserves a valid equal and a valid changed (one advisory inquiry) pair, and a
  page note whose target subject is outside the referenced view is refused. No
  equal value is used as correspondence.
- **Real regression.** The 44-sheet structural baseline remains 18 current
  comparisons (13 type-level + 5 grid), 4 findings before/after, 0 new
  cross-drawing admissions; WCU and Icelandic remain 0 comparisons.
- **Product verification.** The isolated Tauri/WebView2 source app verified the
  equal/changed/refused comparison views, two marked PDF panes (2 evidence
  markers each), advisory review/save, restart persistence, both native Save As
  reports (172,610 and 252,225 bytes) and the deterministic assistant (3
  comparisons: 1 equal / 1 different / 1 refused, type-level, no instance
  claim). Installed/frozen GUI, clean install, upgrade and a real professional
  cross-discipline set are NOT VERIFIED/BLOCKED.
- **Regression evidence.** Isolated Python suite 283 files / 3,353 passed / 15
  skipped / 4 known historical failures; Rust 179 unit + 3 integration (1
  ignored); frontend 146/146 and contracts. The `workspace_paths` guard has one
  environment-only `…snúa` sibling assertion; the sibling was not deleted.
  No commit, push, tag, installer, release or installed-data change.

## CONSTRUCTION REVIEW-24 — CROSS-DRAWING REVISION ADMISSION AND MULTIDISCIPLINE MODEL BENCHMARK (2026-11-10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_24_SCOPE_AND_BASELINE.md`,
`_SOURCE_ACQUISITION.md`, `_CORRESPONDENCE_GAP.md`,
`_IMPLEMENTATION_AND_TESTING.md`, `_ACCEPTANCE.md` and
`snapshots/construction_review_24/`.

- **One bounded admission correction.** Two **distinct**, explicitly
  cross-referenced drawings with independent revision histories were refused
  solely because their revision strings differed. The existing V1 type-level
  comparison now admits such a pair only with a resolved printed
  reference/callout, distinct complete printed identifiers, equal native project,
  native unambiguous revisions, and native value-independent type-level evidence
  on both sides. It is a type-level comparison, not a revision claim, not a
  physical-instance identity and not a value-derived correspondence. The
  same-base revision path (CORE 3B) and the shared-section path are unchanged.
  `NATIVE_DIMENSION_COMPARISON_VERSION` **1.20.0**,
  `CONTRACT_VERSION` **1.55.0**; `REPORT_VERSION` 1.5.29,
  `INDEX_RULE_VERSION` 2.9.18, `RULE_SET_VERSION` 3.11.0 and schema v18 are
  unchanged. Regression: `tests/test_construction_review_24_cross_drawing_revision.py`
  (14 tests).
- **Open multidiscipline source acquired.** The five buildingSMART
  Medical-Dental Clinic IFC2X3 models were fetched through the Git LFS media
  endpoint, hash-verified and recorded as CC BY 4.0. Architectural and structural
  metres and storey elevations agree; HVAC/plumbing use millimetres. A
  model-derived controlled PDF set (A/S plans and sections, HVAC schematic) and a
  hidden oracle were created outside Git; no IFC GUID is present in any PDF text
  or metadata.
- **Controlled result.** The A/S `K1` column-width comparison completes as one
  equal and, with a changed architectural value, one advisory
  `conflicting_dimension` inquiry. The model-derived `ST1/ST2/ST3` level
  comparisons complete through the existing project-property path. Different
  mark, unrelated equal value, no reference, same printed base and wrong project
  all refuse correctly. These are model-derived controls, not professional
  drawing generalization.
- **Real regression.** The preserved real 44-sheet V1 pass remains 18 current
  comparisons (13 type-level + 5 grid), 0 different, 0 new cross-drawing
  admissions and 0 new findings. WCU and Icelandic remain 0 comparisons.
- **Not verified.** Native Tauri/WebView2 GUI, native Save As, installed/frozen
  shell, clean install, upgrade, stop/resume and restart are not verified for
  this slice. No commit, push, tag, installer, release or installed-data change.

## CONSTRUCTION REVIEW-23 — RELEASE READINESS AND ENGINEERING BETA ASSESSMENT (2026-11-10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_23_SCOPE_AND_CURRENT_STATE.md`,
`_SOURCE_SNAPSHOT.md`, `_ACCOUNTING_TRUTH.md`, `_REGRESSION.md`,
`_REAL_DRAWING_REGRESSION.md`, `_NATIVE_ACCEPTANCE.md`,
`_PACKAGING_PREFLIGHT.md`, `_DATA_PROTECTION_AND_INSTALL_PLAN.md`,
`_ENGINEERING_BETA_GAP.md`, `_ACCEPTANCE.md` and
`snapshots/construction_review_23/`.

- **Documentation encoding repair.** Recoverable CP1252-decoded sequences were
  corrected in `ARCHITECTURE.md`, `TESTING.md`, `PHASE6C_REPORT.md`,
  `PROJECT_WORKSPACE_CLEANUP_REPORT.md`,
  `WP7_INTEGRATED_RELEASE_QUALIFICATION_RESULT.md` and
  `CORE_REPORTS_1_PDF_REPORTING_ACCEPTANCE.md`. Only character encoding changed;
  no instruction, result or historical decision was rewritten. The remaining
  artifacts in `CORE_Q12_*`, `CORE_REPORTS_1_*`, `CORE3AR_*` and
  `GENERALIZATION_3_*` are intentional/irrecoverable and are recorded, not
  silently altered.

- **Truth correction: deferred local V2 tasks are not external requests.**
  A fresh real 20-page run with zero provider responses reported 10 “uncertain
  external requests” in Results and the detailed PDF because deferred V2 tasks
  were assigned to the external-uncertain counter. `input_accountability` and
  `review_contract` now use the durable provider accounting
  (`unresolved_uncertain_requests`) as authoritative; deferred local work stays
  visible as outstanding tasks/questions and never raises the external count.
  `CONTRACT_VERSION` **1.54.1**, `REPORT_VERSION` **1.5.29**. Regression:
  `tests/test_construction_review_23_accounting_truth.py` (3 tests).
- **Source protection.** The accumulated CR1–CR22 working tree (240 entries) was
  captured in a SHA-256-verified snapshot outside Git: 2,103 files, 0 missing,
  0 mismatch; CR19 (1,871) and CR17 (5,074) checkpoints re-verified. No commit,
  push, tag, reset or stash.
- **Regression.** Pre-fix isolated suite: 280 files / 3,326 passed / 15 skipped /
  4 known baselines. Final suite and its residual failures are recorded in
  `CONSTRUCTION_REVIEW_23_REGRESSION.md`. Rust 179 unit + 3 integration (1
  ignored); frontend typecheck, 146/146 layout and all contract suites passed
  after correcting one stale `ASSISTANT_VERSION` test expectation (1.3.0 →
  1.3.13; no assistant behaviour change). Packaging guards passed.
- **Fresh native workflow.** A fresh real 20-page folder-to-review source
  Tauri/WebView2 run produced 415 annotations / 17 supported / 33 views /
  14 references / 6 advisory R-D1 / **0 comparisons** / **0 provider
  responses**, truthful partial coverage, an accepted review persisted across
  restart, both PDFs and a truthful 0-comparison assistant answer. Native Save
  As, stop/resume and the frozen/installed GUI are NOT VERIFIED.
- **Real regression.** WCU 49-page imperial: 1,073 annotations / 244 supported /
  0 comparisons / 3 findings, unchanged. Icelandic 20-page: 252 / 43 / 0 / 1,
  unchanged. Preserved 44-sheet: 18 current / 10 claims; V2 re-run 0 inserted /
  13 deduplicated / 92 reused / 89 open.
- **Packaging preflight.** `-Channel pilot -Mode installed -OfflineWebView2
  -QualificationOcr -ValidateOnly` passed and produced no installer. Clean
  install, genuine upgrade, native Save As and frozen parity remain
  authorization-gated/unverified.
- **Verdicts.** Technical installer readiness: **NO-GO for distribution**
  (preflight pass; frozen candidate/install/upgrade unverified). Engineering
  BETA readiness: **NO-GO** (no substantive real-project engineering
  discrepancy/cross-discipline correspondence; raster engineering evidence
  absent). Next bounded step: commit the corrected source, choose the BETA
  identity/version, build/install the isolated candidate, and in parallel
  acquire the authorized multidisciplinary evidence corpus.

## CONSTRUCTION REVIEW-22 — EXISTING V2 ENGINEERING INTEGRATION (2026-11-10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_22_SCOPE_AND_CURRENT_STATE.md`,
`_V2_EXECUTION_AND_INTEGRATION.md`, `_CORRESPONDENCE_AUTHORITY.md`,
`_BENCHMARK_AND_GENERALIZATION.md`, `_PRODUCT_COVERAGE.md`,
`_IMPLEMENTATION_AND_TESTING.md`, `_NATIVE_ACCEPTANCE.md`, `_ACCEPTANCE.md` and
`snapshots/construction_review_22/`.

- **Integration, not a new engine.** The canonical V2 drawing model
  (`DRAWING_MODEL_VERSION` 1.4.0) now projects the already-admitted general
  printed-dimension annotation subjects through the existing
  `skill_dimension.general_annotation_dimensions` adapter. The V2
  router/planner/executor (`SPECIALIST_PLANNER_VERSION` 1.9.0) reuse the existing
  `native_dimension_comparison.shared_section_context_pairs` sibling relation
  with a mandatory exact subject allow-list. No comparator, corroboration policy,
  schema, provider, OCR/VLM, scheduler or installer changed.
- **Real result.** On the preserved 44-sheet structural run: 4 relationship-scope
  requirements (was 0), 4 pairs compared, **13 V2 equal type-level comparisons**,
  0 different/refused/findings. The 13 V2 rows are attached to the 13 V1
  canonical claims as duplicate provenance: current comparisons stay **18**,
  distinct claims **10**. A repeat pass inserts 0, deduplicates 13, and reuses 92
  durable results. V2 execution is `completed` with 89 open mandatory questions,
  so engineering completeness is truthfully false.
- **Controlled sensitivity.** A synthetic changed value reaches the V2 checker as
  one `different_comparable` record and one advisory candidate; a different mark
  with equal values creates no correspondence. The changed-value case is not a
  real construction defect.
- **Execution truth.** `v2_requirement_results` now persists scope/page/target
  (previously NULL, which forced the contract's legacy pair fallback). A V1 run
  is labelled “V2 ekki keyrð (V1 greining)”, not “Á ekki við”. The PDF no longer
  labels an ordinary V1 completion “full engineering coverage”; it says the
  engineering rules ran and states whether there are findings. The V2 card uses
  the V2 pass's own 13-record/4-pair accounting.
- **Performance.** The V3 follow-up planner now builds the per-page envelope
  projection once instead of rebuilding the whole collection per open question:
  `run_from_plan` 43.1 s → **1.03 s** under cProfile, V2 `orchestrate` 17.13 s →
  **0.58–0.79 s**, V2 pass 19.6 s → **3.46–4.52 s** on the reference run
  (8.7–11.0 s under concurrent full-suite load).
- **Versions.** `DRAWING_MODEL_VERSION` 1.4.0, `SPECIALIST_PLANNER_VERSION`
  1.9.0, `V2_COMPARISON_VERSION` 1.2.0, `V2_DEV_RUNTIME_VERSION` 1.3.0,
  `CONTRACT_VERSION` 1.54.0, `REPORT_VERSION` 1.5.28; `COVERAGE_VERSION` 1.20.0,
  `INDEX_RULE_VERSION` 2.9.18, `RULE_SET_VERSION` 3.11.0 and schema v18 unchanged.
- **Native boundary.** The actual isolated Tauri/WebView2 source app loaded the V2
  project (44/44 pages, 18/18 equal comparisons, 10 claims, 7 findings, 89 open,
  `Hlutaþekja`, `V2 Ófullnægjandi gögn`) and persisted an accepted R-H1 review
  across a full process restart; one preset comparison question was answered
  natively with no provider. A fresh native folder-to-V2 run, native Save As,
  free-typed assistant interaction, V2 pause/stop, installed/frozen acceptance
  and real professional cross-discipline generalization are NOT
  VERIFIED/BLOCKED.
- **Protection.** No commit, push, tag, release, installer or installed-data
  mutation; no provider/OCR/VLM/network call. The CR17 and CR19 checkpoints were
  re-hashed with 0 missing / 0 mismatch. Proposed Phase 9 manifests were
  regenerated through the logged tools and remain PROPOSED.

## CONSTRUCTION REVIEW-21 — UNFAMILIAR REAL SOURCE, V1/V2 AUDIT AND SCALE-CUE CORRECTION (2026-11-10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_21_CURRENT_STATE_AND_SCOPE.md`,
`_V1_V2_EXECUTION_AUDIT.md`, `_REAL_PROJECT_SOURCE_EVALUATION.md`,
`_ENGINEERING_OPPORTUNITY.md`, `_IMPLEMENTATION_AND_TESTING.md`,
`_NATIVE_ACCEPTANCE.md`, `_ACCEPTANCE.md` and
`snapshots/construction_review_21/`.

- **V1/V2 execution truth.** The preserved CR20 GUI run is a **V1** run: no
  `analysis_mode` event, no `v2_*` tables, contract `analysis_mode.v2 = null`.
  `V2 Á ekki við` is the absence of a V2 record, not a planner verdict. The
  unauthorized-V2 refusal (`v2_dev_unauthorized_data_dir`) was reproduced on a
  disposable copy and leaves no mode record. A read-only V2 planner on the same
  evidence yields 88 page-scope and **0 relationship-scope** requirements (6
  page contexts carry a grid-axis subject; no resolved pair shares one). The
  CR20 claim that the planner “found 0 eligible comparison tasks” is not
  supported by the preserved run.
- **Finding reconciliation.** 3 rule findings + 4 project-identity visual
  findings = **7 findings**, 6 unreviewed + 1 accepted = **7 distinct issue
  groups**. The former “six” is the unreviewed count. The current 44-sheet run
  has **3 040** dimension annotations (the older 2 983 figure is a previous
  generation).
- **New independently licensed source.** Wikimedia/Amatect *Farmhouse Drawing
  Set V-001*, CC BY-SA 3.0, 25 pages, SHA-256
  `5D3C5552F4FC5710E1BEF0B92C6C5F35F460DA47B22E7A80E9E4183B56DBFDBF`, SHA-1
  matches Wikimedia. SUNY Purchase is metadata-only (rights not established);
  UMD reACT was not acquired. Source bytes stay outside Git.
- **Implemented correction.** The shared scale parser now accepts one explicit
  leading scale cue (`SCALE:`, `MÁLSTIKA:`, `MÆLIKVARÐI@A1:`, ASCII variants)
  before a complete metric/imperial label and the hyphenated mixed inch
  (`1-1/2"`); embedded prose ratios remain refused. No comparator, subject,
  finding, schema, provider, OCR/VLM, scheduler, bridge/installer or
  installed-data rule changed.
- **Required currentness correction.** A re-index creates a new comparison
  visual run. The first post-re-index pass left the 5 deduplicated grid
  comparisons in the superseded run, so the contract reported 13 current / 5
  stale. `record_comparison_once` now inserts a new row when a V1 native claim
  is re-admitted under a different comparison run and selects the **newest**
  matching dedupe row (the oldest-match query re-inserted an identical claim on
  every pass); a same-run replay still deduplicates and V2/provider cross-run
  dedupe is unchanged. Clean fresh-copy proof: first pass 18 inserted / 0
  deduplicated → 18 current; repeat 0 inserted / 18 deduplicated → 18 current /
  0 stale / 10 distinct claims. A new `test_visual_store.py` case covers it.
- **Real result.** Farmhouse: views 25 → 50, unresolved 25 → 4, explicit 45;
  supported dimensions **0 → 9** (exact or ≤0.17 % scale error); 0 comparisons
  and 0 findings preserved. 44-sheet metric regression row-identical: 3 040
  annotations, 293 views, 18 equal comparisons.
- **Versions.** `SCALE_CONVENTION_VERSION` 1.1.0, `VIEW_DETECTION_VERSION` 1.6.0,
  `DIMENSION_ANNOTATION_VERSION` 2.21.0, `INDEX_RULE_VERSION` 2.9.18; schema v18
  unchanged. Phase 5H/5I regenerated through the logged generators.
- **Verification.** 28 CR21 tests (including the opt-in real farmhouse PDF);
  focused Python 138 + 98 + 85 + 103 + 54, Phase 5H/5I 52 passed; Rust 179 + 3
  passed (1 ignored); frontend typecheck/layout/contracts pass; packaging guards
  pass; isolated per-file suite **279 files / 3 318 passed / 15 skipped / 4
  failed / 0 errors / 0 crashes / 0 timeouts**, the 4 failures being the documented
  socket, two OCR title-block and Stage 4B2R baselines. Native source app loaded
  the farmhouse project and Results (25/25, 0 findings/comparisons, 10
  limitations). Native
  Save As, installed/frozen GUI, V2 tasks and cancellation **NOT VERIFIED**.

## CONSTRUCTION REVIEW-20 — EXISTING COMPARISON INTEGRATION AND CONTROLLED METRIC BENCHMARK (2026-11-10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_20_SCOPE_AND_EXISTING_CAPABILITIES.md`,
`_CORRESPONDENCE_AUDIT.md`, `_BIM4LCA_ALIGNMENT.md`,
`_IMPLEMENTATION_AND_TESTING.md`, `_NATIVE_ACCEPTANCE.md`,
`_ACCEPTANCE.md` and `snapshots/construction_review_20/`.

- **Latent V1 path gap.** The V1 `heild` detect step did not forward
  `--native-dimension-comparison`; the V2 local offline-full-review path already
  did. The first V2-disabled UI project was a **grunn** run (3 findings, 0
  comparisons), which is the expected basic path; with `BIM_V2_DEV=1` the V2
  local full review produced 18 comparisons. `jobs.rs` now forwards the flag for
  a non-V2 detect step (unit-verified; the V1 cloud path was not UI-run); the V2
  and `grunn` paths are unchanged.
- **Page-level provenance.** A comparison joined by a printed drawing reference
  now persists `deterministic_json.page_relationship` (edge type, resolution,
  reference type, target identifier, edge orientation) and the review contract
  exposes it. CORE-Q7 `relationship` stays empty; no view relationship,
  physical-instance identity or value-derived correspondence is claimed.
- **Candidate accounting.** CR17 132/72 (204), CR18 111/94 (205, 26
  value-dependent) and CR19 129/84 (213, 8 value-dependent) are reconciled:
  18 reclassified and 8 newly generated, so the denominators are not the same
  population. The nine real WCU geometry/print disagreements are individually
  adjudicated; **0** are confirmed defects.
- **Real 44-sheet run.** 13 type-level + 5 grid equal comparisons (18 records,
  4 project-identity inquiries); repeat detect 0 inserted / 18 deduplicated / 4
  duplicate findings avoided. The actual Tauri/WebView2 source app now produces
  the same 18 comparisons from a fresh folder review, accepts and persists an
  R-I1 decision across restart, answers the deterministic assistant, and exports
  both PDFs through native Save As.
- **Controlled metric benchmark.** BIM4LCA Office Timber ARCH/STRUCT Level_02
  alignment is **VERIFIED** on 48/48 column centres (0.001 mm, no fitted
  transform). A production-path `TYPELEVEL:K1 / marked_element_extent` equal
  comparison is 495 = 495; a changed value produces one advisory inquiry, while
  a different mark, an unrelated equal value and no reference produce none.
  This is a controlled model-derived demonstration, not real-professional
  generalization.
- **Versions.** `NATIVE_DIMENSION_COMPARISON_VERSION` 1.19.0,
  `CONTRACT_VERSION` 1.53.0; all other versions, schema v18 and the comparator
  unchanged.
- **Verification.** Focused Python 73 passed / 2 skipped; Rust 177 + 3 (1
  ignored), jobs 44; frontend 146/146; packaging guards pass; isolated per-file
  suite 278 files / 3,290 passed / 14 skipped / 4 known baselines. Single-
  process suite and installed/frozen 0.9.x acceptance **NOT VERIFIED**.

## CONSTRUCTION REVIEW-19 — GEOMETRY-FIRST CORRESPONDENCE AND OPEN METRIC BENCHMARK (2026-11-09/10, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_19_SCOPE_AND_EXISTING_CAPABILITIES.md`,
`_GEOMETRY_INDEPENDENCE.md`, `_OPEN_METRIC_BENCHMARK.md`,
`_ENGINEERING_COVERAGE.md`, `_IMPLEMENTATION_AND_TESTING.md`,
`_NATIVE_ACCEPTANCE.md`, `_ACCEPTANCE.md` and
`snapshots/construction_review_19/`.

- **Proven root cause.** The annotation candidate score contains a printed-value
  scale-agreement term, so the value participates in line selection, not only in
  later corroboration. CR18's fail-closed withholding was safe but did not fix
  the selection.
- **Implemented correction.** A value-free layout/vector cue
  (`_geometry_first_correspondence`) fixes the line and termination-anchored
  extent when the text centre is over the extent midpoint, the line is on the
  reading side, the reconstruction is stable and the cue decisively beats every
  competing different extent. It applies only where CR18 found competing
  plausible extents. The printed value is then corroboration; a contradiction
  keeps the same subject and is recorded as advisory, never as a finding.
- **Adversarial proof.** Production-path tests cover correct/small/large
  contradictory values, stacked parallel strings, equal-length unrelated
  features, missing terminations, metric/imperial labels and `/Rotate 90`.
- **Real WCU A/B.** 1,073 annotations / 244 supported unchanged; 9 annotation
  rows changed; 111 → **129** admitted subjects with **0 lost** and **18**
  recovered (16 corroborated, 2 recorded contradictions); value-dependent
  withheld 26 → **8**; 0 comparisons and 3 documentary findings preserved.
- **Open metric benchmark.** The CC BY-SA 4.0 BIM4LCA Office Timber
  BuildingPermit ARCH/STRUCTURAL/HVAC/ELE IFC models were acquired and
  hash-verified outside Git; a model-derived 1:150 ARCH plan PDF was read by the
  production engine (2 supported model-derived dimensions) with a separate hidden
  oracle. Cross-discipline alignment is not established.
- **Versions.** `GEOMETRY_CORRESPONDENCE_VERSION` 1.0.0,
  `DIMENSION_ANNOTATION_VERSION` 2.20.0, `INDEX_RULE_VERSION` 2.9.17,
  `FEATURE_SPAN_SUBJECT_VERSION` 1.2.0, `MEASUREMENT_SUBJECT_VERSION` 1.3.0,
  `COVERAGE_VERSION` 1.20.0, `CONTRACT_VERSION` 1.52.0, `REPORT_VERSION` 1.5.27;
  `RULE_SET_VERSION` 3.11.0, `ASSISTANT_VERSION` 1.3.13, schema v18 and the
  comparator are unchanged.
- **Native.** Actual source Tauri/WebView2 app: Results, review accept/persist
  across restart, deterministic assistant, and both PDF report kinds through the
  native Save As dialog. Fresh folder full review, stop/resume and the
  installed/frozen shell were NOT VERIFIED. Uncommitted, unreleased, not
  independently reviewed.

## CONSTRUCTION REVIEW-18 — VALUE-INDEPENDENT CANDIDATE GEOMETRY (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_18_SCOPE_AND_EXISTING_CAPABILITIES.md`,
`_VALUE_INDEPENDENCE_AUDIT.md`, `_METRIC_MULTIDISCIPLINE_SOURCES.md`,
`_IMPLEMENTATION_AND_TESTING.md`, `_NATIVE_INTEGRATION.md`, `_ACCEPTANCE.md`.

- **Proven defect.** The CR17 `feature_span` identity excludes the printed value,
  but the annotation producer ranks candidate lines with a scale-agreement score
  and gates termination correction on the printed value. A byte-identical WCU A/B
  showed that changing only the number can select a different real parallel line
  and measured extent.
- **Rejected fix.** A text-placement-first selection rank was measured on the real
  WCU set and rejected: 5 false refusals and 1 shifted support. Producers often
  place text 3–16 pt from its own line while an unrelated line is closer.
- **Shipped correction.** `dimension_annotations` persists `candidate_selection`
  (basis, `geometry_stable`, plausible extents with two terminations, selected and
  value-preferred line/boundaries; a line group with two viable extents is
  unstable). `feature_span_subject` withholds admission with
  `annotation_geometry_selection_value_dependent` when the extent is not stable;
  the annotation keeps its value-validated line and status. No comparison or
  finding is written.
- **Versions.** `DIMENSION_ANNOTATION_VERSION` 2.19.0, `INDEX_RULE_VERSION` 2.9.16,
  `FEATURE_SPAN_SUBJECT_VERSION` 1.1.0, `MEASUREMENT_SUBJECT_VERSION` 1.2.0,
  `REPORT_VERSION` 1.5.26; schema v18, contract 1.51.0, coverage 1.19.0, rule set
  3.11.0 and assistant 1.3.13 unchanged. Phase 5H/5I artefacts re-baselined with the
  logged generators.
- **Real evidence.** WCU 49 pages: 1,073 annotations / 244 supported unchanged,
  **0** line/boundary/status changes; feature subjects 132 → 111, withheld 72 → 94
  (26 value-dependent), subject-grounded supported rows 171 → 150; 0 comparisons /
  findings in the index-only A/B. Metric `case-USK24030047`: 252 annotations,
  43 supported, 10 feature subjects, 27 withheld (1 value-dependent), 0 comparisons.
- **Reports/UI.** Results shows 111 feature-span subjects, 111 distinct identities,
  244 supported, 94 withheld; both PDFs (management 5 pages, detailed 8 pages via
  native Save As) state that feature spans are geometric spacings, not building
  elements. The deterministic assistant rejects a clean-drawing claim. Actual
  isolated Tauri/WebView2 debug app; 0 console/page/request errors.
- **Blocked.** New Icelandic metric multi-discipline acquisition: Reykjavík portal
  public but development permission not established; Hafnarfjörður no rights
  statement; buildingSMART S1 Trimble links HTTP 404. No drawings acquired and no
  cross-discipline claim or comparison created. A fresh native full-review run,
  finding review persistence and installed/frozen GUI are NOT VERIFIED.

## CONSTRUCTION REVIEW-17 — VALUE-INDEPENDENT FEATURE-SPAN SUBJECT (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_17_SCOPE_AND_BASELINE.md`,
`_GEOMETRY_ASSOCIATION_AUDIT.md`, `_TECHNOLOGY_EVALUATION.md`,
`_SUBJECT_BINDING_IMPLEMENTATION.md`, `_REAL_WORLD_EVALUATION.md`,
`_ACCEPTANCE.md`.

- **CR16 evidence truth established.** 244 supported = 178 no-footprint/D + 16
  no-footprint/C + 10 ambiguous-footprint/D + 1 ambiguous/C + 38 associated/D + 1
  associated/E. The 39 geometric associations are 38 D + 1 E; all 244 supported
  rows have `comparison_eligible = 0`. "Supported" is measurement authority, not
  subject identity.
- **New value-independent subject class.** `bim_engine/measurement_subject.py`
  (`FEATURE_SPAN_SUBJECT_VERSION` 1.0.0, `MEASUREMENT_SUBJECT_VERSION` 1.1.0)
  reconstructs the native line at each measured boundary from strokes
  perpendicular to the dimension line and admits `feature_span` only when exactly
  one independent line meets each boundary. Identity is page/view/orientation,
  boundaries, feature extents and scale; **the printed value is absent**. Property
  `feature_to_feature_spacing`, scope `page_feature_pair`; never a comparison or
  finding. Competing/missing lines are explicit refusals.
- **Stage/integration.** `SUBJECT_BINDING_VERSION`/`EVIDENCE_STAGE_VERSION` 1.5.0,
  `DIMENSION_ANNOTATION_VERSION` 2.18.0, `INDEX_RULE_VERSION` 2.9.15. One shared
  `SpatialIndex` per page with the grid pass. Cross-view correspondence withheld.
- **Imperial arithmetic integration.** R-J1 dimension chains and R-I1 duplicate
  extents accept CR16-normalised `explicit_imperial_value_notation`
  (`RULE_SET_VERSION` 3.11.0); no threshold, chain structure or severity changed.
- **Real WCU (49 pages).** 132 admitted feature-span subjects / 132 identities (72
  withheld) across 16 pages and both orientations; 171/244 supported rows now carry
  a subject (up from 39); 0 comparisons; the 3 documentary findings unchanged; R-J1
  completes 8 real imperial chains, all consistent exact.
- **Real metric `case-USK24030047`.** Annotation status/association row-identical
  to CR16 (43 supported); 11 admitted feature spans; 0 comparisons; 1 R-D1 finding;
  2 R-J1 chains consistent.
- **Boundaries.** The subject is geometric, not a building-element identity; a
  feature line can be a leader/short segment; the upstream candidate line remains
  value-influenced; cross-view correspondence is not established; evaluation is
  non-blind with no untouched holdout. See
  `CONSTRUCTION_REVIEW_17_ACCEPTANCE.md` for the PARTIAL gates.

## CONSTRUCTION REVIEW-16 — UNIFIED MEASUREMENT QUANTITY MODEL (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_16_SCOPE_AND_BASELINE.md`,
`_METRIC_AND_IMPERIAL_CORPUS.md`, `_MEASUREMENT_ADMISSION_AUDIT.md`,
`_TECHNOLOGY_DECISION.md`, `_REAL_WORLD_EVALUATION.md`,
`_IMPLEMENTATION_AND_TESTING.md`, `_ACCEPTANCE.md`.

- **Root cause (verified from the preserved CR15 WCU database).** The
  `dimension_annotations` candidate gate was `^\d{2,5}$` followed by
  `float(text)`, and the unit model was millimetres only. The real WCU set prints
  2,074 imperial-notation spans (`9' - 0"`, `3 1/2"`, `8" / 12"`), but none
  reached the geometry stage: 192 of the 288 retained rows were unclassified bare
  integers and the 96 linear rows failed scale agreement because the printed
  value was not an imperial length.
- **Bounded reusable prerequisite — unified quantity model.** New
  `bim_engine/engineering_quantity.py` (`ENGINEERING_QUANTITY_VERSION` 1.0.0)
  parses metric (mm/cm/m, Icelandic decimal comma) and imperial feet-and-inches
  to an exact millimetre value (Fraction; 1 in = 25.4 mm, 1 ft = 304.8 mm),
  preserving original text/unit/number/precision/authority, and refuses
  non-length quantities (`DN100`, `Ø110`, slope, scale, angle, area, `2x6`,
  datum, drawing identifier). `DIMENSION_ANNOTATION_VERSION` 2.17.0 uses it at
  the candidate gate and inside `_candidate_lines`; the bare-integer path is
  byte-identical.
- **Real result.** WCU annotations **288 / 0 supported → 1,073 / 244 supported**,
  all 244 imperial and scale-corroborated (many exactly), 39 geometric
  associations; views 138 (124 explicit), findings 3 (documentary), comparisons
  0 — unchanged. Metric `case-USK24030047`: only 4 new `observed` explicit-unit
  note values (`20 mm`, `40 mm`); its 43 supported, 186 ambiguous, 17 observed,
  2 refused and 1 R-D1 finding are preserved. Index wall 48.12 s (CR15 53.89 s).
- Versions: `DIMENSION_ANNOTATION_VERSION` 2.17.0, `INDEX_RULE_VERSION` 2.9.14,
  new `ENGINEERING_QUANTITY_VERSION` 1.0.0. No schema, comparator, provider,
  OCR/VLM, scheduler, bridge/installer, release or installed-data change. Phase
  5H/5I artifacts re-baselined through the logged generators.
- Verdicts: metric measurement intelligence **ACCEPTABLE** (prerequisite);
  imperial **ACCEPTABLE** (prerequisite); real engineering advancement
  **BLOCKED BY ENGINEERING EVIDENCE** (no value-independent shared subject on
  WCU); generalization **PARTIAL**; product integration/preservation
  **ACCEPTABLE**. Uncommitted, unreleased, not independently reviewed.

## CONSTRUCTION REVIEW-15 — EXTERNAL CORPUS + IMPERIAL SCALE (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_15_SOURCE_RESEARCH.md`,
`_CORPUS_MANIFEST.md`, `_BASELINE_EVALUATION.md`,
`_GENERALIZATION_STRATEGY.md`, `_IMPLEMENTATION_AND_TESTING.md`,
`_ACCEPTANCE.md`. Benchmark root (outside Git):
`C:\Users\goe\Build\_teikningayfirferd_benchmarks\`.

- **Independent acquisition (not owner-supplied).** A real 49-page, 7-discipline
  professional bid set (Western Carolina University Upper Campus Event Center,
  Bluebeam-native) was downloaded, hashed and evaluated locally under
  copyright-retained, non-redistributable terms (bytes outside Git). The TUM GNI
  BIM dataset (CC BY 4.0, 8 projects / 16 IFC models) was downloaded and
  integrity-verified as Lane B model ground truth. Poughkeepsie/Fairfax/Mendocino
  returned HTTP 404/403 from this host and are recorded as unacquired.
- **Baseline.** On the real set the engine extracted/indexed 49/49 native pages but
  every view was `scale_status=unresolved`, with 0 comparison-eligible annotations,
  0 chains, 0 comparisons and `engineering_gap_reason=no_comparable_subjects`.
- **Bounded reusable prerequisite — imperial architectural scale.** New shared
  `bim_engine/scale_convention.py` recognises `1/8" = 1'-0"` etc. as the same
  unitless denominator as `1:50`, consumed by drawing views, dimension
  annotations, chain/comparison scale reads and callout cleanup. Metric behaviour
  is unchanged. Result on the real set: explicit-scale views **0 → 124 of 138**,
  while comparisons stay **0** and findings stay **3** (fails closed).
- Versions: `VIEW_DETECTION_VERSION` 1.5.0, `DIMENSION_ANNOTATION_VERSION` 2.16.0,
  `INDEX_RULE_VERSION` 2.9.13, new `SCALE_CONVENTION_VERSION` 1.0.0. No schema,
  comparator, provider, OCR/VLM, scheduler, bridge/installer or installed-data
  change. Phase 5H/5I artifacts re-baselined through the logged generators.
- Verdicts: corpus acquisition **ACCEPTABLE**; generalization benchmark
  **PARTIAL** (only one real professional set; no untouched real holdout);
  new engineering capability **PARTIAL — BLOCKED BY ENGINEERING EVIDENCE**
  (prerequisite implemented; no value-independent subject to compare). Uncommitted,
  unreleased, not independently reviewed.

## CONSTRUCTION REVIEW-14 — SOURCE-EVIDENCE GATE (2026-11-09, UNRELEASED)


Record: `CONSTRUCTION_REVIEW_14_EVIDENCE_READINESS.md`; sanitized evidence:
`snapshots/construction_review_14/intake-scan.json`.

- **BLOCKED BY SOURCE EVIDENCE.** The mandatory new-project intake audit found no
  newly supplied, authorized coherent real construction project. `Downloads`,
  `Desktop` and `Documents` had no item newer than 2026-11-07; no removable drive
  was attached; the workspace contains only synthetic fixtures and generated
  report artifacts; the preserved 19-family corpus is unchanged (manifests
  generated 2026-11-06; only SQLite `-shm` sidecars were written on 2026-11-09 by
  read-only analysis).
- Both CR12 source checkpoints verify byte-identical: 2,306 and 2,319 manifest
  entries, 0 missing, 0 mismatched. The working tree remains the accumulated
  AE-2A/CR1–CR13 source, uncommitted, unpushed and untagged.
- Preserved cross-discipline limits are unchanged: the native sets are
  structural, architectural, structural+plumbing or plumbing+electrical;
  `case-USK24100226` has native MEP sheets but raster-only architecture;
  `case-0-51` is all-discipline but raster-only. No native architectural plan and
  native structural plan from the same project with a value-independent shared
  subject/property and independent correspondence is available.
- No production change: no comparator, correspondence heuristic, raster detector,
  OCR/VLM extension, schema, version, bridge, installer or installed-data change.
  Focused CR1 grid + CR12 opening-independence regression: **14 passed,
  2 skipped** (opt-in real-database cases). The CR13 isolated-suite baseline
  (3,201 passed / 14 skipped / 4 documented historical failures) is carried
  forward unchanged and was not re-run because no source changed.
- Request the exact source package described in the record. Do not fabricate a
  correspondence from equal values or reuse the exhausted corpus as new evidence.

## CONSTRUCTION REVIEW-13 — EXECUTION INTEGRITY AND CROSS-DISCIPLINE READINESS (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_13_SCOPE_AND_EXECUTION_BASELINE.md`,
`CONSTRUCTION_REVIEW_13_COMPARISON_PATH_EVALUATION.md`,
`CONSTRUCTION_REVIEW_13_CROSS_DISCIPLINE_READINESS.md`,
`CONSTRUCTION_REVIEW_13_IMPLEMENTATION_AND_TESTING.md`,
`CONSTRUCTION_REVIEW_13_ACCEPTANCE.md`.

- Execution-integrity audit, not a new engineering rule. The normal full review
  forwards `--offline-full-review --native-dimension-comparison --offline-ocr`,
  builds the full-review configuration and executes the native comparison pass.
  The default engine comparison flags remain `False`; a detect-only
  re-detection without the full-review flags writes no comparison pass. This
  explains the CR12 zero-current `visual_comparisons` result: it was a
  workflow/analysis-mode artifact, not a regression.
- Corrected one demonstrated first-pass execution-order defect. The grid pass
  was computed before the type-level comparison rows were persisted, and read
  the confirming `shared_section_reference_context` only from persisted
  `visual_comparisons`, so a fresh full review admitted **0** grid comparisons
  until a second pass. The pass now derives the same bounded, value-independent
  relationship from the admitted annotation subjects and the reconciled graph
  before the grid pass; persisted evidence is merged, not replaced.
- Real 44-sheet reference, fresh first pass through the production bridge:
  **13 type-level + 5 grid = 18 current comparisons**, 2 confirmed grid systems,
  2 page pairs, 5 axis pairs, 0 different/refused, **10 distinct value claims**,
  0 stale. A repeat inserts 0 and deduplicates 18; a pre-fix database is not
  duplicated. Contract current 18 / 10 claims; engineering coverage partial
  because of 4 project-identity conflicts; `findings` 2 + `visual_findings` 4.
- Cross-discipline engineering gate **BLOCKED BY SOURCE EVIDENCE**: no available
  coherent native architectural + structural (+ MEP) project with a
  value-independent shared subject/property and independent correspondence.
  `case-0-51` is the only all-discipline set but is raster-only. No rule,
  correspondence or finding was invented; the exact next source package is in
  the readiness record.
- Versions unchanged (the admitted set on a complete pass is unchanged, only its
  first-pass timing): `NATIVE_DIMENSION_COMPARISON_VERSION` 1.18.0,
  `GRID_SUBJECT_COMPARISON_VERSION` 1.1.0, `CONTRACT_VERSION` 1.50.0,
  `COVERAGE_VERSION` 1.18.0, `REPORT_VERSION` 1.5.24, `ASSISTANT_VERSION`
  1.3.12, `INDEX_RULE_VERSION` 2.9.12, `RULE_SET_VERSION` 3.10.0, schema v18.
- Focused verification: CR1 grid 12 passed (including the new real-DB first-pass
  regression), 199 passed/3 skipped/1 known baseline (grid/comparison/Q10/Q12/
  stage4b2), 100 passed (full review and CORE 3A/3B), 210 passed/3 skipped
  (contracts/reports/assistant/CR4–CR12), 77 passed/1 known baseline
  (detection/rules/tagged/Q1/Q8), Rust 177+3 passed (1 ignored), desktop
  typecheck and packaging contracts passed. The complete isolated per-file
  Python suite is **272 files / 3,201 passed / 14 skipped / 4 failed / 0 errors
  / 0 crashes / 0 timeouts**; all four failures are the documented historical
  baselines (socket audit, two OCR title-block identities, Stage 4B2R coverage
  expectation) and no new failure was found. The single-process suite was not
  run. Native GUI, installed/frozen paths and a 200-sheet benchmark were not
  exercised. No schema, comparator, provider, OCR/VLM, scheduler,
  bridge/installer, release or installed-data change.

## CONSTRUCTION REVIEW-12 — INTEGRATED ACCEPTANCE AND R-J4 INDEPENDENCE (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_12_SCOPE_AND_BASELINE.md`,
`CONSTRUCTION_REVIEW_12_INTEGRATION_EVALUATION.md`,
`CONSTRUCTION_REVIEW_12_TEST_AND_GUI_ACCEPTANCE.md`,
`CONSTRUCTION_REVIEW_12_ACCEPTANCE.md`; evidence under
`snapshots/construction_review_12/`.

- Correction slice, not a new engineering rule. R-J4 treated two printed scale
  cohorts on one page as independent views. `OPENING_PROPERTY_VERSION` **1.0.1**:
  same-page readings collapse to one representative, a value disagreement
  refuses the claim (`same_page_disagreement`), the same-page comparison
  exception is removed, and coverage reports `distinct_claims`,
  `collapsed_duplicates`, `incompatible_basis_pairs` and
  `incompatible_basis_claims` separately.
- The preserved real 75-page run changes from **10 raw pairs** (6 same-page
  1:50/1:100 self-comparisons + 4 pairs for 2 cross-page claims) to **2 completed
  checks / 2 distinct claims** (2 consistent, 0 different), with 12 collapsed
  duplicate readings, 8 raw fabrication/hole refusal pairs and 4 distinct
  incompatible-basis claims. R-J3 is unchanged: 1 schedule, 11 types, 128
  occurrences, 128 defined. A production-path two-scale fixture produced 4 false
  findings before the correction and 0 after.
- R-J3/R-J4 project scope now requires a native title-block field origin
  (`titleblock_field_origins`); OCR/fused values are not project authority. A
  source PDF without a registered SHA-256 refuses the read
  (`source_hash_unavailable`) before `fitz.open`.
- The deterministic assistant now states the 2 same-basis opening-property
  checks / 2 claims separately from 0 persisted drawing comparisons.
- Native Tauri/WebView2 source app on isolated roots: four projects (75-page
  architectural R-J3/R-J4, 116-sheet structural R-J1/R-J2, controlled R-J3 and
  R-J4 inquiries), review accept/save, restart persistence, native management
  (5 pages) and detailed (9 pages) Save As plus cancel, offline assistant and
  0 console/page/request errors.
- Multi-collection read-only evidence: 75-page architectural (R-J3 128, R-J4
  2/2), 116-sheet structural (R-J1 114, R-J2 34), 39-page plumbing/electrical
  (R-D1 only), 20-page mixed (R-J1 2), 91-page/45-file archive (1 034
  occurrences → 25 distinct issues; R-J1 20).
- Final isolated per-file Python suite on the final tree: **272 files, 3 200
  passed, 13 skipped, 4 known historical baselines** (0 previously unseen
  failures, 0 crashes/errors/timeouts). Native Results load 3.69 s (75 pages) and
  5.30 s (116 pages), assistant 2.97 s, finding detail 81 ms; the 116-sheet
  detailed report is 32.96 s / 167 pages. No 200-sheet or cold-OCR extrapolation.
- Versions: `OPENING_PROPERTY_VERSION` **1.0.1**; `RULE_SET_VERSION` 3.9.0 →
  **3.10.0**; `CONTRACT_VERSION` 1.49.0 → **1.50.0**; `COVERAGE_VERSION` 1.17.0
  → **1.18.0**; `REPORT_VERSION` 1.5.23 → **1.5.24**; `ASSISTANT_VERSION`
  1.3.11 → **1.3.12**. `INDEX_RULE_VERSION` 2.9.12 and schema v18 are
  unchanged. Phase 5H/5I tracked artifact hashes were re-baselined through the
  logged generators.
- CR11's “10 completed comparisons / 16 raw refusals” is preserved as a
  historical raw-pair measurement and is superseded by the 2/2 distinct-claim
  result. No schema, provider, OCR/VLM, installer, release, push or tag change.

## CONSTRUCTION REVIEW-11 — DOOR/WINDOW OPENING PROPERTY CONSISTENCY (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_11_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_11_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_11_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_11_ACCEPTANCE.md`.

- Adds the bounded architectural property check
  `bim_engine/opening_property_consistency.py` (`OPENING_PROPERTY_VERSION`
  **1.0.0**, rule **R-J4**, category `opening_property_consistency`). The same
  printed door/window type mark (`H`/`G`) is associated with a closed opening
  rectangle and two dimension texts by native text, native vector geometry and a
  declared scale — never by equal values.
- The real schedule states `ATH ÖLL MÁL ERU SMÍÐAMÁL` (fabrication dimensions);
  the elevation sheets are explicitly titled `GATMÁL` (hole dimensions). Only
  same-basis readings are compared. Fabrication↔hole pairs are refused as
  `incompatible_measurement_basis`; the observed 20 mm difference is **not** a
  tolerance, a transformation, a comparison or a finding. No documented
  conversion exists and none is invented.
- Equal values create no finding; a same-basis difference creates one advisory
  type-level inquiry with two-sided evidence and no physical-instance identity.
  The existing `skill_dimension.compare_dimension_pairs` and finding lifecycle
  are reused; no second comparator, comparison store or schema is added.
- The source PDF is read only for schedule/`GATMÁL` pages after the registered
  SHA-256 check, because the normal index does not persist zero-width `hair`
  outlines. No geometry or index row is written.
- Real isolated 25-file/75-page run: **33 observations, 10 completed
  comparisons (10 consistent, 0 different), 16 raw fabrication/hole refusal
  pairs (4 distinct type/property claims), 0 R-J4 findings**. Coverage,
  management PDF (5 pages), detailed PDF (8 pages) and the deterministic
  assistant expose the result.
- Phase A corrections to R-J3: a schedule title now requires a schedule cue, and
  the finding evidence selects the schedule matching the occurrence's printed
  project scope; the group key includes both project scopes.
- Versions: `OPENING_SCHEDULE_VERSION` 1.0.0 → **1.0.1**;
  `RULE_SET_VERSION` 3.8.0 → **3.9.0**; `CONTRACT_VERSION` 1.48.0 → **1.49.0**;
  `COVERAGE_VERSION` 1.16.0 → **1.17.0**; `REPORT_VERSION` 1.5.22 → **1.5.23**;
  `ASSISTANT_VERSION` 1.3.10 → **1.3.11**. `INDEX_RULE_VERSION` 2.9.12 and
  schema v18 are unchanged.
- Native Tauri/WebView2 GUI and a complete post-fix isolated full-suite pass
  remain **NOT VERIFIED**; schedule↔elevation property comparison remains
  **BLOCKED BY SOURCE EVIDENCE** pending an explicitly applicable documented
  transformation. Not independently reviewed, released or pushed.

## CONSTRUCTION REVIEW-10 — ARCHITECTURAL OPENING TYPE-SCHEDULE COVERAGE (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_10_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_10_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_10_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_10_ACCEPTANCE.md`, `snapshots/construction_review_10/`.

- Adds the bounded architectural element-correspondence check
  `bim_engine/opening_schedule.py` (`OPENING_SCHEDULE_VERSION` **1.0.0**, rule
  **R-J3**, category `opening_schedule_consistency`). A printed door/window type
  (`H` = hurð, `G` = gluggi) referenced on an architectural plan/elevation/
  section of the same drawing-number series must be defined by the project's
  positively identified door/window schedule.
- Correspondence is the printed **type mark**, never a measured value. The
  schedule states clear/fabricated sizes while plans/elevations may state rough
  openings (the real project shows a consistent +20 mm observed difference,
  not a documented allowance; CR11 later verified this), so
  dimensions are recorded as reviewer evidence only and are **not compared**. A
  referenced mark the schedule does not define is one advisory `inquiry`,
  grouped by `(series, mark)`; it is not a confirmed design defect, a
  physical-instance claim or a missing-drawing claim.
- Real 19-family case `USK23070155` (25 files / 75 pages): **1 schedule page
  `13-16`, 11 defined types, 10 occurrence pages (11 pages including the
schedule), 128 referenced marks, 128
  defined, 0 undefined**; the plumbing legend `G1..G8` is correctly excluded by
  the view/discipline/series gates and never flagged as window types.
- `D`/`V`/`W` prefixes are refused (CR8 established them as detail/view
  identifiers). OCR-only text and filename-only identities are refused. A family
  with no schedule suppresses the check for that family; a drawing series with
  no admitted schedule is not applicable.
- Coverage is exposed through `analysis_coverage.opening_schedule_coverage` in
  the review contract, both PDFs, Results coverage rows and the assistant.
  `RULE_SET_VERSION` 3.7.0 → **3.8.0**; `CONTRACT_VERSION` 1.47.0 → **1.48.0**;
  `COVERAGE_VERSION` 1.15.0 → **1.16.0**; `REPORT_VERSION` 1.5.21 → **1.5.22**;
  `ASSISTANT_VERSION` 1.3.9 → **1.3.10**. `INDEX_RULE_VERSION` 2.9.12 and schema
  v18 are unchanged (no re-index required). No comparator, provider, OCR/VLM,
  scheduler, installer or installed-data change.
- The Phase 5H/5I tracked `constants.py` hash was re-baselined through the logged
  `generate_phase5h_artifacts.py` / `generate_phase5i_artifacts.py` mechanism
  after the intentional `RULE_SET_VERSION` change; `test_phase5i_frozen_artifacts.py`
  passes 4/4.
- Evidence: 14 production-path CR10 tests plus an opt-in real-corpus test;
  focused regression; desktop typecheck and layout/analysis/analysis-copy/
  localization contracts. See the CR10 acceptance record for the final suite
  result and classified baseline failures.

## CONSTRUCTION REVIEW-9 — DISTINCT ISSUES AND PACKAGE INTEGRITY (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_9_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_9_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_9_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_9_ACCEPTANCE.md`, `snapshots/construction_review_9/`.

- Adds the read-only projection `bim_engine/bulk_review.py`
  (`FINDING_ISSUE_GROUPING_VERSION` **1.0.0**,
  `SOURCE_DOCUMENT_ROLE_VERSION` **1.0.0**). A **distinct issue** is a
  deterministic key over rule, category, native project/source scope and the
  rule's structured subject; a **finding occurrence** is one persisted finding
  with its evidence and review state. Message text is never identity; different
  target sets, projects, revisions, rules and categories never merge.
- The real 17184 archive's **1,020 R-E2 rows are 11 verified groups**, the 12
  R-E1 rows are 12 groups, and the total is **25 distinct issues / 1,034
  occurrences**. The flat finding list and `counts.total` remain complete.
- Source roles are inferred from persisted page/identity overlap, never
  filename: 44 individual drawings and 1 compiled/repeated candidate, with
  **0 excluded**. The compiled report is explained but never removed
  automatically.
- Results defaults to 25 issue cards with lazy bounded member expansion and a
  separate “Sýna öll tilvik (1.034)” flat toggle. Management (5 pages) and
  detailed (97 pages, down from 471) PDFs state both counts; the detailed report
  keeps a complete 1,034-row occurrence index and one narrative per issue. The
  deterministic assistant answers 25 distinct / 1,034 occurrences.
- `CONTRACT_VERSION` 1.46.0 → **1.47.0**; `REPORT_VERSION` 1.5.20 → **1.5.21**;
  `ASSISTANT_VERSION` 1.3.8 → **1.3.9**. `COVERAGE_VERSION` 1.15.0,
  `RULE_SET_VERSION` 3.7.0, `INDEX_RULE_VERSION` 2.9.12 and schema v18 are
  unchanged. No rule, comparator, OCR/VLM, provider, scheduler, installer or
  installed-data change.
- The apparent CR7 checkpoint hash mismatch was a UTF-8 BOM artifact in the
  checkpoint manifest, not source corruption; both checkpoints verify with a
  BOM-aware reader and were not rewritten.
- Evidence: 11 CR9 tests; 162 focused regression tests after the last edit; CR8
  19/19; desktop typecheck and 146/146 layout. Native source Tauri/WebView2:
  grouped view, lazy expansion, member navigation, accepted-review persistence,
  mixed group state, flat toggle 1,034 rows in 112 ms, assistant 25/1.034, no
  error overlay. The isolated full suite completed 268 files: 3,136 passed, 11
  skipped and 6 failed before rerun; after rerunning the two version-stale files
  (73 passed) four classified failures remain (the known `run_liveness.py:
  socket`, two known OCR title-block identity baselines and one pre-existing
  Stage 4B2R coverage expectation), plus OCR/installer no-test files in this
  non-OCR environment. No architectural/MEP/fire engineering capability was
  added.

## CONSTRUCTION REVIEW-8 — FOUNDATION TYPE VS FOUNDATION-PLAN CONSISTENCY (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_8_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_8_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_8_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_8_ACCEPTANCE.md`, `snapshots/construction_review_8/`.

- Adds the first non-grid, non-documentary construction-element capability:
  `R-J2` (`bim_engine/foundation_pads.py`, `FOUNDATION_PAD_VERSION` **1.0.0**).
  A foundation/footing type (`Undirstaða`) is identified from a dedicated
  printed type view, the native class note `Undirstöður U1 til U9 …`, one
  explicit view scale and a closed solid native plan footprint corroborated by
  supported plan dimensions. A standalone `Ux` mark adjacent to exactly one
  pad-like closed solid footprint on a single-scale foundation plan is a
  type-level occurrence. The check compares the occurrence footprint with the
  type drawing at 1 %/15 mm tolerance; the pair is selected by mark and geometry,
  **never by equal printed values**. Agreement is a completed check with no
  finding; a difference is one advisory `foundation_type_consistency` inquiry
  with both source footprints and the exact mm difference. No physical-instance
  identity is claimed (`physical_instance_identity=false`,
  `printed_value_used_for_identity=false`).
- Refuses competing footprints/marks, a mark inside the footprint, non-pad
  strip/area types, ambiguous type definitions, wrong printed type dimensions,
  missing/mismatched native project authority and rotated sheets. The 44-sheet
  archive and the plumbing/electrical and structural/plumbing corpus cases have
  no foundation type evidence and are explicitly `not_applicable`.
- `RULE_SET_VERSION` 3.6.0 → **3.7.0**; `CONTRACT_VERSION` 1.45.0 → **1.46.0**;
  `COVERAGE_VERSION` 1.14.0 → **1.15.0**; `REPORT_VERSION` 1.5.19 → **1.5.20**;
  `ASSISTANT_VERSION` 1.3.7 → **1.3.8**. `INDEX_RULE_VERSION` 2.9.12 and schema
  v18 are unchanged. The Phase 5H/5I registry was re-baselined through the
  logged mechanism for the changed `constants.py` and its dependent baseline
  manifest.
- Real 116-sheet run: **6 type definitions** (U2, U3, U6, U7, U8, U9), **34
  plan occurrences on 12 pages**, **34 completed comparisons, 34 consistent, 0
  different, 0 findings**; U1/U4/U5/U10 and ambiguous/competing cases refuse.
  Full 116-page detection 4.7–5.3 s; R-J2 direct 1.3–1.8 s. Existing 38 findings
  preserved. The 44-sheet archive R-J2 is `not_applicable`; its 1,034 existing
  findings are preserved.
- A production-path synthetic 1800 × 1800 occurrence against a 2000 × 2000 U7
  type produces one persisted inquiry with both source footprints. Coverage,
  contract, Results rows, both PDFs and the deterministic assistant expose the
  completed checks and advisory authority. The native Tauri/WebView2 Results
  screen was **NOT VERIFIED**.
- CR7 review recorded a real R-J1 false-negative boundary above the 2 %
  dimension-admission tolerance (documented, no gate weakened) and established
  that the 1,020 R-E2 rows are **11** duplicate-submission groups from a combined
  report PDF plus individual sheets, not 1,020 independent defects. See the CR8
  evaluation record.

## CONSTRUCTION REVIEW-7 — CONSECUTIVE DIMENSION-CHAIN ARITHMETIC INTEGRITY (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_7_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_7_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_7_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_7_ACCEPTANCE.md`, `snapshots/construction_review_7/`.

- Adds one reusable, non-grid deterministic rule, `R-J1`
  (`bim_engine/dimension_chain.py`, `DIMENSION_CHAIN_VERSION` **1.0.0**): a run
  of consecutive termination-bounded printed dimensions and a parallel overall
  dimension cover the same extent, so the printed segment values should sum to
  the printed overall value. The chain is established from the native dimension
  line, two terminations, one grounded view, one explicit scale and millimetre
  unit — **never from the printed values**. Only then is the sum compared; a
  different overall value therefore reaches the check and becomes one advisory
  `inquiry`, not a discarded candidate and not a confirmed defect.
- Refuses an inexact overall endpoint (a 3 mm gap at 1:10 is not an arithmetic
  difference), a second distinct chain partition, a second overall value,
  same-extent conflicting values and overlapping/zero-length segments. Excludes
  OCR-origin, non-mm, unresolved-view and non-explicit-scale readings. A
  difference inside the documented integer-millimetre rounding allowance is a
  completed check with no finding. Refusals are recorded, never converted into a
  finding.
- `RULE_SET_VERSION` 3.5.0 → **3.6.0**; `CONTRACT_VERSION` 1.44.0 → **1.45.0**;
  `COVERAGE_VERSION` 1.13.0 → **1.14.0**; `REPORT_VERSION` 1.5.18 → **1.5.19**;
  `ASSISTANT_VERSION` 1.3.6 → **1.3.7**. `INDEX_RULE_VERSION` 2.9.12 and schema
  v18 are unchanged. The Phase 5H/5I registry was re-baselined through the
  logged mechanism.
- Fresh real-source runs (isolated data roots, known development data):
  **114 qualified chains across 25 sheets/85 views** on the 116-sheet structural
  collection (113 exact, 1 within rounding, 0 disagreements, 0 R-J1 findings;
  389 no-overall and 31 competing-partition refusals) and **20 chains across 6
  sheets/four scales** on the 17184 archive folder (20 exact, 0 disagreements, 0
  R-J1 findings). R-J1 direct cost 0.250 s / 0.127 s; full detection 1.307 s vs
  0.861 s without R-J1 on 116 pages.
- A production-path synthetic chain `300 + 200 + 300 = 800` with the overall
  printed `810` (1.25 % scale error, inside the 2 % dimension admission)
  produces one persisted inquiry with four evidence anchors. Both PDFs and the
  deterministic assistant report the arithmetic difference as an investigation
  item, not a confirmed design defect.
- Coverage, contract, both PDFs and the assistant expose the completed checks,
  refusals and advisory authority. The desktop typecheck and layout/analysis/
  assistant contracts pass; the native Tauri/WebView2 Results screen was **NOT
  VERIFIED**. No schema, comparator, provider, OCR/VLM, scheduler, installer,
  release, push or installed-data change. Isolated full Python suite: 3,141
  passed / 11 skipped / 4 known pre-existing failures. See
  `CONSTRUCTION_REVIEW_7_ACCEPTANCE.md`.

## CONSTRUCTION REVIEW-6 — SCALABLE OCR ACQUISITION AND DOCUMENTARY ACTION (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_6_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_6_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_6_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_6_ACCEPTANCE.md`, `snapshots/construction_review_6/`.

- Bounded OCR rotation elision in `ocr_integration.py`
  (`OCR_INTEGRATION_VERSION` 1.3.0 → **1.4.0**): a strong first stage on the
  page-oriented pair stops the quarter-turn search; native title-block regions use
  their supported orientation; a scanned title-block prior is limited to the
  page-oriented pair after the page orientation is established; sparse-tile
  fallback removes only the duplicate upright pass and keeps every remaining
  quarter turn (removing the other axis was rejected after a real Stage 3
  coverage regression). No page, region or candidate is skipped;
  the page budget, partial coverage, resume and retry behaviour are unchanged.
- Measured same-source cold index on the 20-page mixed collection:
  **696.51 s → 518.43 s (−25.6%; 29.2% against CR5's published 732.75 s)**;
  inferences 291 → 201; warm re-index 3.77 s with 0 inferences. Title-block lines
  (918), 19 printed identities, 15 native references and both documentary
  candidates are preserved; OCR lines differ by 2 (one body, one other short/noise token). The 50%
  ambition was not reached; the remaining cost is recogniser inference on large
  raster crops.
- Adds `ocr_documentary_qualification.py`
  (`OCR_DOCUMENTARY_QUALIFICATION_VERSION` **1.0.0**). A repeat-observed OCR
  documentary code is qualified only when explicit confidence ≥ 0.90
  observations on at least two distinct source pages agree on one imported target
  whose printed identity authority is native or OCR-supported; the target is not
  a source page. A filename-only target and a not-present code are refused; two
  same-pass observations are not treated as independent native corroboration.
  Qualified entries keep `creates_reference/relationship/finding=false` and
  `comparison_admitted=false`, and report the target tier separately.
- Adds deterministic rule `R-D2`
  (`OcrDocumentaryReferenceConfirmation`, `RULE_SET_VERSION` 3.4.0 → **3.5.0**).
  Each qualified reference becomes one advisory `inquiry` with exact source
  page/bbox/confidence evidence and the candidate target. It creates no reference,
  graph relationship, comparison, confirmed defect or missing-drawing claim.
- Additive integration: `CONTRACT_VERSION` 1.43.0 → **1.44.0**,
  `COVERAGE_VERSION` 1.12.0 → **1.13.0**, `REPORT_VERSION` 1.5.17 → **1.5.18**,
  `ASSISTANT_VERSION` 1.3.5 → **1.3.6**. The review contract marks OCR evidence
  locations `approximate` with `evidence_origin="ocr"` and
  `native_span_verified=false`. The adaptive plan selects `R-D2` only on pages
  with completed OCR body/documentary text.
- Real 20-page mixed `case-USK24030047`: one qualified `A2 007` reference
  (2 observations, OCR-supported target), one `R-D2` inquiry, the existing one
  `R-D1` `B2011` inquiry and 0 comparisons. Real 39-page
  plumbing/electrical `case-USK23020107`: native-only, 44 body references, four
  `R-D1` inquiries and `R-D2` explicitly `not_applicable`. No provider, OCR
  model, VLM, scheduler, schema/migration, comparator, bridge/installer or
  installed-data change. `INDEX_RULE_VERSION` 2.9.12 and schema v18 are
  unchanged. Raster geometry remains DEFER. The native Tauri/WebView2 GUI was not
  exercised for this slice.

## CONSTRUCTION REVIEW-5 — ADVISORY OCR DRAWING-BODY DOCUMENTARY EVIDENCE (2026-11-09, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_5_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_5_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_5_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_5_RASTER_FEASIBILITY.md`,
`CONSTRUCTION_REVIEW_5_ACCEPTANCE.md`.

- Adds one read-only advisory projection
  (`ocr_documentary_evidence.py`, `OCR_DOCUMENTARY_EVIDENCE_VERSION` 1.0.0) over
  OCR body/tile text that was already persisted but not consumed by normal
  review. It reads only the current coverage-pass generation and emits
  cue-gated printed sheet-code candidates from documentary body roles at
  confidence ≥ 0.80. Each candidate is classified against independently
  persisted printed identities and carries `admission=not_admitted` and
  `creates_reference/finding/relationship/comparison_admitted=false`. A code
  that matches nothing is never a confirmed missing drawing.
- Additive integration: `CONTRACT_VERSION` 1.42.0 → **1.43.0**,
  `COVERAGE_VERSION` 1.11.0 → **1.12.0**, `REPORT_VERSION` 1.5.16 → **1.5.17**,
  `ASSISTANT_VERSION` 1.3.4 → **1.3.5**; schema v18, `INDEX_RULE_VERSION`
  2.9.12, `RULE_SET_VERSION` 3.4.0 and the comparator are unchanged. No
  provider, OCR model, VLM, scheduler, bridge/installer or installed-data
  change.
- Real 20-page structural-steel/plumbing `case-USK24030047` (non-blind):
  native-only 10 native-geometry + 10 raster pages, 15 references, 1 R-D1
  inquiry, 0 comparisons; local-OCR run 20/20 pages, 2,215 OCR lines (1,297
  body / 918 title block), 19 printed identities (9 OCR-supported), the same 15
  references and 1 R-D1 inquiry, 0 comparisons, and 2 corroborated A2-series
  OCR documentary candidates (confidence 0.9924/0.9955, role body). No new
  reference, finding, relationship or comparison was created by the advisory
  projection. OCR index cost 732.75 s vs 2.24 s native.
- Adds three CR4 Phase F guards: a foreign-series reference is external and
  creates no finding; `C50.003` does not partially match `C50.0031`; an
  ambiguous exact reference is not reported as missing.
- Bounded OpenCV raster-geometry feasibility: 929 raw segments on one real raster
  sheet; synthetic recall 0.75/0.25/0.75 at 0°/1°/3°; decision **DEFER**,
  production activation NOT AUTHORIZED.
- Unreleased, uncommitted, not pushed, not independently reviewed. The installed
  GUI, native Save As, a 200-sheet workload and OCR resume/restart are not
  verified.

## CONSTRUCTION REVIEW-4 — MULTI-DISCIPLINE PRINTED BODY-TEXT REFERENCES (2026-11-08, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_4_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_4_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_4_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_4_ACCEPTANCE.md`.

- Adds one bounded documentary capability: cue-gated native body-text drawing
  references in the compact/prefixed sheet-code families used by plumbing,
  electrical and structural producers (`P0 000`, `P1 -11`, `B1 036`, `S-006`,
  `B201`). `references.py` admits a code only after an explicit drawing-reference
  cue, in a conservative sheet-code shape, outside the title block, and not as a
  grade/scale/date/standard/measurement. OCR-only/fused references are refused.
  A sentence-ending period no longer hides a dotted reference.
- Reuses `reconcile.py`, the relationship graph, R-D1, `drawing_set_review.py`,
  the review contract, both PDFs and the deterministic assistant. No new
  comparator, evidence store, schema, provider, OCR/VLM, scheduler, UI dashboard
  or installer path.
- R-D1 3.0.0 → **3.1.0** classifies a body-text reference by its printed drawing
  series (and same-letter series family) so a missing sheet is not misclassified
  as an external reference. `detection.py` preserves whitespace-separated series
  structure.
- `INDEX_RULE_VERSION` 2.9.11 → **2.9.12**, `RULE_SET_VERSION` 3.3.0 → **3.4.0**;
  schema v18, comparator, contract 1.42.0, coverage 1.11.0, report 1.5.16 and
  assistant 1.3.4 unchanged.
- Real `case-USK23020107` (39 pages, plumbing + electrical): 0 → 44 body
  references, 9 resolved document references, 34 missing-target occurrences, 4
  advisory R-D1 inquiries (`P0 000`, `P0 001`, `P2 013`, `R0 000`), 0
  comparisons. Real `case-USK24030047` (20 pages, structural steel + plumbing):
  10 body references and 1 advisory inquiry. 44-sheet structural regression: 13
  comparisons and R-H1 preserved, 1 new `C50.003` advisory inquiry, index +3.3 %;
  30-sheet structural source row-identical; declared held-out unchanged.
- Unreleased, uncommitted, not pushed, not independently reviewed. Native
  Tauri/WebView2 Results, native Save As, installed/frozen GUI, a 200-sheet
  workload and an untouched real family were not verified.

## CONSTRUCTION REVIEW-3 — PROJECT-SCOPED EXPLICIT-PROPERTY CONSISTENCY (2026-11-08, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_3_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_3_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_3_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_3_ACCEPTANCE.md`.

- Adds `bim_engine/project_property_consistency.py`
  (`PROJECT_PROPERTY_CONSISTENCY_VERSION` 1.0.0), the first non-grid CR
  capability. A native printed title-block project number and drawing-number
  series establish the project scope. A sheet in a coherent series whose printed
  project number differs from a strict majority is an advisory
  `conflicting_project_identity` inquiry and is excluded from the property
  comparison; a 1:1 tie or missing native authority is `project_identity_unresolved`
  and is never guessed.
- Within a resolved scope, native tagged levels (`+41.000 TC10`) and printed
  concrete-cover declarations (`Súlur: 40 mm` inside a `Steypuhulur:` note block)
  are compared by their own printed identity through the unchanged
  `compare_dimension_pairs`. The printed value is never used for correspondence.
  Equal → completed comparison with no finding; different → advisory
  `conflicting_explicit_property` inquiry; a same-page value conflict is a separate
  inquiry and is not used as cross-sheet agreement. The payload records
  `physical_instance_identity=false` and `printed_value_used_for_identity=false`.
- `run_native_dimension_comparison` 1.17.0 → **1.18.0** integrates the pass into
  the normal `detect -> V1 comparison` path; the adaptive plan gains
  `v1_project_identity_coherence`, `v1_project_property_consistency` and a cheap
  explicit-property probe. Contract 1.41.0 → **1.42.0**, coverage 1.10.2 →
  **1.11.0**, PDF 1.5.15 → **1.5.16**, assistant 1.3.3 → **1.3.4**. Results types
  and “why” rows, both PDFs and the deterministic assistant expose the outcome.
- Real 44-sheet reference (native-only run): **4 real
  `conflicting_project_identity` inquiries** for `C50.001/.101/.102/.103` (printed
  `03076` vs the C50 series majority `17184`), 13 preserved type-level equal
  comparisons and the existing R-H1 inquiry; coverage truthfully partial because
  the four sheets are excluded from the project scope.
- Real 116-sheet acceptance: **111/116 pages with explicit property evidence**, 12
  tagged-level identities (349 readings), 8 cover classes (426 readings), **20
  property identities / 775 readings / 20 equal comparisons**, 0
  different/refused/findings; 24 current comparisons total and complete coverage.
  Different-value behaviour is proven with production-pipeline PDFs, not found in a
  real pair.
- `INDEX_RULE_VERSION` 2.9.11, `RULE_SET_VERSION` 3.3.0, schema v18, the comparator,
  provider/OCR/VLM paths, scheduler, installer and installed data are unchanged.
  Native Tauri/WebView2 Results acceptance, native Save As, installed/frozen GUI and
  release remain **NOT VERIFIED**. This slice is **PARTIAL** for broad
  cross-discipline generalization and is not independently reviewed.

## CONSTRUCTION REVIEW-2 — VALUE-INDEPENDENT CROSS-DRAWING CORRESPONDENCE (2026-11-08, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_2_ARCHITECTURE.md`,
`CONSTRUCTION_REVIEW_2_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_2_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_2_ACCEPTANCE.md`, `snapshots/construction_review_2/`.

- Adds `bim_engine/correspondence_contract.py`
  (`CORRESPONDENCE_CONTRACT_VERSION` 1.0.0), a reusable versioned vocabulary that
  distinguishes documentary navigation, view relationship, region/assembly
  relationship, type-level subject correspondence, engineering-property
  correspondence, physical-instance correspondence (never claimed) and
  comparison eligibility. It refuses any value that is used both as identity
  evidence and as a compared value.
- Adds an additive `value_independent` mode to
  `build_grid_correspondence` (`VALUE_INDEPENDENT_GRID_CORRESPONDENCE_VERSION`
  1.0.0). It reuses every CORE-Q12 identity, authority, scale, progression,
  ambiguity and shared-section gate but does not require the printed span values
  to agree. The accepted `value_agreement` mode remains the default and is
  unchanged.
- `grid_subject_comparison.py` 1.0.0 → **1.1.0** consumes both confirmed tiers,
  prefers one record per system, validates the contract and reports
  value-independent systems, value-independent pairs and pairs with a value
  difference.
- `run_native_dimension_comparison` 1.16.0 → **1.17.0** feeds genuinely
  different-value corresponding pairs through the unchanged
  `compare_dimension_pairs`; a difference becomes an advisory
  `conflicting_dimension` inquiry (`grid_axis_span_disagreement`), never a
  confirmed defect.
- Exposes the outcome through the review contract (1.41.0), truthful coverage
  (1.10.2), both PDFs (1.5.15), the deterministic assistant (1.3.3) and additive
  Results rows/labels.
- Real 44-sheet reference (non-blind): 2 value-independent structural systems
  (both Q12-corroborated), 5 pairs, 5 equal, 0 different, 0 refused, 0 grid
  findings; 18 current comparisons (13 existing + 5 grid), 10 distinct claims and
  the 1 stored R-H1 inquiry preserved. Full pass median 4.45 s (range
  3.26–4.54 s); 20-page non-grid pass 60.6 ms. The dominant cost remains the
  existing per-page CORE-Q10 classification.
- The different-value capability is proven with materialised production-pipeline
  PDFs and at the production comparison/finding boundary, but **no real
  different-value correspondence was found**; real-world Gate B usefulness is
  **PARTIAL**, not proven. No plan/section/detail, cross-discipline or
  physical-instance correspondence is established.
- `INDEX_RULE_VERSION` 2.9.11, `RULE_SET_VERSION` 3.3.0, schema v18, the
  comparator, provider/OCR/VLM paths, scheduler, installer and installed data are
  unchanged.

## CONSTRUCTION REVIEW-1 — CROSS-PAGE GRID-SYSTEM COMPARISON (2026-11-08, UNRELEASED)

Records: `CONSTRUCTION_REVIEW_1_ARCHITECTURE.md`,
`CONSTRUCTION_REVIEW_1_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_1_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_1_ACCEPTANCE.md`, `snapshots/construction_review_1/`.

- Adds `bim_engine/grid_subject_comparison.py`
  (`GRID_SUBJECT_COMPARISON_VERSION` 1.0.0): inside a CORE-Q12 *confirmed*
  cross-page grid-system correspondence it matches the same value-independent
  canonical axis pair on both pages and projects the two printed readings as the
  existing `DimensionObservation`. The printed value never selects a pair; a
  shared label/equal value/matching measurement is never correspondence; two
  conflicting readings on one page, a non-mm unit, a non-native value, a missing
  scale agreement and an axis pair outside the confirmed interval are explicit
  refusals.
- Integrates the adapter into `run_native_dimension_comparison` as a bounded pass
  after duplicate submission, reusing the unchanged comparator and
  comparison/finding store. A refused candidate keeps coverage partial; an
  equality creates no finding. `_comparison_record` gains additive
  `grid_correspondence` provenance (`pipeline=v1_grid_correspondence`,
  `scope=cross_page_grid_system`, value-independent identity, non-instance and
  non-sign-off flags) and durable key inputs.
- Exposes the outcome through the review contract (contract 1.40.0), truthful
  coverage limitations (coverage 1.10.1), both PDF kinds (report 1.5.14), the
  deterministic assistant (assistant 1.3.2) and additive Results labels.
- Versions: `NATIVE_DIMENSION_COMPARISON_VERSION` 1.16.0,
  `CONTRACT_VERSION` 1.40.0, `COVERAGE_VERSION` 1.10.1, `REPORT_VERSION` 1.5.14,
  `ASSISTANT_VERSION` 1.3.2; `INDEX_RULE_VERSION` 2.9.11 and schema v18 unchanged.
- Real 44-sheet reference (non-blind): 2 confirmed systems, 5 value-independent
  axis pairs, 5 equal grid comparisons, 0 different/refused/findings, 18 current
  comparisons (13 existing + 5 grid) and 10 distinct value claims; the 13 existing
  type-level comparisons and the 1 stored R-H1 inquiry are preserved. The
  comparison pass measured +2.51 s (374 ms → 2,881 ms) on 44 pages. A 20-page
  non-grid control returns `not_applicable` with no coverage downgrade.
- Acceptance is **PARTIAL**: the slice adds valid equalities, not a discrepancy
  detector; broad cross-discipline, plan/section and physical-instance
  correspondence remains unproven. No installer, release, MAIN/PILOT/USB data or
  provider/OCR/VLM change.

## ADAPTIVE ENGINE-2A — GENERALIZED MEASUREMENT SUBJECT (2026-11-08, UNRELEASED)

Records: `ADAPTIVE_ENGINE_2A_DESIGN.md`,
`ADAPTIVE_ENGINE_2A_IMPLEMENTATION.md`,
`ADAPTIVE_ENGINE_2A_REAL_WORLD_EVALUATION.md`,
`ADAPTIVE_ENGINE_2A_ACCEPTANCE.md`.

- Adds `bim_engine/measurement_subject.py`
  (`MEASUREMENT_SUBJECT_VERSION` 1.0.0): a reusable, value-independent
  measurement-subject payload with subject class, explicit property meaning,
  deterministic identity key, native evidence, competing candidates,
  admission/refusal reason and an explicit comparison-authority block.
- Adds the first non-rectangular subject class, `grid_axis_span`: the distance
  between two identified printed axes. Its identity is the page-scoped canonical
  axis pair, not the printed value. It consumes the existing read-only CORE-Q10
  grid-axis classification and the existing A–G builder; stage D must be
  qualified, stage E is admitted only then, stage F remains withheld and stage G
  is false.
- Production integration: `indexing.index_page` runs the classifier after
  annotation persistence, reuses the already-decoded geometry and re-persists the
  enriched evidence on the same `dimension_annotations.evidence_json` rows. An
  existing explicit element subject is never displaced; the grid candidate is
  recorded as competing evidence. Inset/face, ambiguous axis, ambiguous geometry
  and missing scale are preserved as withheld evidence.
- Coverage/presentation: additive `analysis_coverage.measurement_subject_coverage`
  (class counts, qualified observations, distinct identities, withheld
  observations/reasons, comparison authority), Results coverage rows and
  limitations, both PDF kinds, and assistant overview/why-not-compared wording.
  No comparison or finding is created from a grid subject.
- Real 44-sheet reference collection (non-blind): 75 admitted grid-axis subjects
  / 69 distinct identities on 19 pages; stage E rises from 2 to 77; the 13 equal
  comparisons and 1 stored finding are unchanged. 60 candidates are withheld,
  including 32 confirmed spans whose existing stage-D measurement is not
  qualified. Cross-page grid comparison remains unsupported by explicit design.
- Versions: `DIMENSION_ANNOTATION_VERSION` 2.15.0, `INDEX_RULE_VERSION` 2.9.11,
  `SUBJECT_BINDING_VERSION`/`EVIDENCE_STAGE_VERSION` 1.4.0, `COVERAGE_VERSION`
  1.10.0, `CONTRACT_VERSION` 1.39.0, `REPORT_VERSION` 1.5.13,
  `ASSISTANT_VERSION` 1.3.1. Schema v18, `RULE_SET_VERSION` 3.3.0,
  `GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0 and the comparator are unchanged; no
  provider, OCR/VLM, installer, release or installed-data change.
- Status: implemented in source, uncommitted, unreleased, not independently
  reviewed. The evaluation is non-blind and no untouched real family was
  available.

## ADAPTIVE ENGINE-1 — EVIDENCE-DRIVEN ANALYSIS ORCHESTRATION (2026-11-08, UNRELEASED)

Records: `ADAPTIVE_ENGINE_1_ARCHITECTURE_AUDIT.md`,
`ADAPTIVE_ENGINE_1_IMPLEMENTATION.md`,
`ADAPTIVE_ENGINE_1_REAL_WORLD_EVALUATION.md`,
`ADAPTIVE_ENGINE_1_ACCEPTANCE.md`; evidence:
`snapshots/adaptive_engine_1/`.

- Adds `bim_engine/adaptive_analysis.py` (`ADAPTIVE_ANALYSIS_VERSION` 1.0.0): a
  read-only, versioned plan over persisted evidence that classifies each page's
  real strategy, records an explicit supported-check registry, and persists
  planned/outcome-recorded decisions and escalation reasons as append-only `run_events`.
  No schema change; the plan is never evidence by itself.
- Adds `bim_engine/duplicate_dimension.py` (R-I1,
  `DUPLICATE_DIMENSION_VERSION` 1.0.0): the same measured extent must not carry
  two different printed values. The extent is selected from page, grounded view,
  explicit scale and a closed native footprint, never from the printed value. The
  measured axis is derived from the footprint geometry (rotated sheets are
  handled). Equal values are a completed corroboration; conflicting values are
  one advisory inquiry, not a confirmed defect. A far same-coordinate reading is
  rejected by a 60 pt proximity guard.
- Wires the plan into canonical V1 detection: plan before rules, plan-driven R-I1
  scope, real outcome summary, `adaptive_analysis` on the detection outcome, and
  adaptive limitation lines in `analysis_coverage`. A planning failure is
  fail-closed and reported, never presented as a complete adaptive review.
- Exposes the bounded plan/outcome in the review contract and both PDF kinds; the
  management report now renders coverage limitations. The bridge forwards
  `adaptive_analysis`; the desktop gains the Icelandic category label. The
  normal full review needs no developer-only command.
- Versions: `RULE_SET_VERSION` 3.3.0, `CONTRACT_VERSION` 1.38.0,
  `COVERAGE_VERSION` 1.9.0, `REPORT_VERSION` 1.5.12. `INDEX_RULE_VERSION` 2.9.10
  and schema v18 are unchanged; no comparator, provider, OCR/VLM, scheduler,
  installer or installed-data change.
- Evaluation is **non-blind**: no truly untouched real family was available. On
  disposable copies of the preserved 44/116 collections the new check completed 1
  and 8 corroborated duplicate-extent checks respectively with 0 conflicts and 0
  new findings; eight independent production-shaped synthetic families produced
  one genuine conflict inquiry, correct corroborations, correct refusals for
  no-scale/no-footprint, a rotated-sheet corroboration, and a truthful
  raster-only limitation. No fabricated comparison or discrepancy was produced.
- Not independently reviewed. No installer, MAIN upgrade, USB change, tag, push
  or distribution.

## PILOT-6H - FINAL PILOT RECONCILIATION AND CONTROLLED HANDOFF (2026-11-08, UNRELEASED)

Record: `PILOT_6H_HANDOFF_ACCEPTANCE.md`; evidence: `snapshots/pilot_6h/`.
Retains the unchanged qualified installer
`Teikningayfirferd-Pilot-Setup-0.5.3-pilot-20261108-01-x64.exe` (SHA-256
`A77086FF…9860B5`, source `bf9407b`, no rebuild).

- Reconciles the 744 view-reference records exactly: 289 admitted + 408
  unresolved + 45 refused + 2 self-references. The earlier 742 sum omitted the
  two self-links. The 191 drawing-set review occurrences are a narrower layer
  (158 target-view-not-located + 33 source-view-unresolved), not a second total;
  the package block accounts for all 744 records. The status badges omit the 2
  self-links; the documentation/evidence now state the missing 2. No production
  code or installer change was made for this presentation omission.
- Corrects the Q4 evidence reading: all six source panes carry an evidence box;
  Q4's target pane is sheet-only by design because the case has no target-view
  bbox, and Q6 has the same shape. The original "no marker" observation was an
  automation timing artifact, not a product state.
- Verifies a fresh 44-sheet V2 stop/restart/resume in the installed pilot: the
  visual step was stopped after planning 88 tasks, the application was restarted,
  and the same run resumed to 88/88 completed tasks (0 failed, 0 uncertain, one
  attempt per task, one run id). The V2 outcome is `insufficient`/`Lokið með
  takmörkunum` with 43 open mandatory questions, 13 equal type-level comparisons,
  one stored R-H1 inquiry, zero visual findings and zero provider requests.
- Re-verifies the installer hash and source provenance, PILOT identity, frozen
  qualification asset/OCR marker, MAIN byte-identical isolation and the clean
  first-run state (empty project list, no genuine sidecar, synthetic records
  excluded from human totals).
- Adds the local handoff directory `dist/pilot/20261108-01/handoff/` with the
  unchanged installer, checksums/manifest and Icelandic installation, six-case,
  measurement, export/defect, limitations and uninstall guides. No PDF drawings
  are included and the 0.9.5 USB package was not touched.
- No push, tag, distribution, MAIN upgrade, schema/comparator/engineering change,
  provider/OCR/VLM runtime change or installer rebuild is included. The artifact
  remains unsigned and is ready only for an owner-authorized controlled pilot.

## PILOT-6 - ISOLATED WINDOWS PILOT INSTALLER AND FROZEN-APP ACCEPTANCE (2026-11-08, UNRELEASED)

Records: `PILOT_6_BUILD_ACCEPTANCE.md`, `PILOT_6_ISOLATION_VERIFICATION.md`,
`PILOT_6_FROZEN_APP_ACCEPTANCE.md`, `PILOT_6_DRAFTER_GUIDE_IS.md`,
`PILOT_6_RELEASE_DECISION.md`; evidence: `snapshots/pilot_6/`.

- Adds a third build channel, `pilot`, and a fourth runtime distribution,
  `installed-pilot`, with its own product name `Teikningayfirferð PILOT`,
  identifier `is.bimreview.teikningar.pilot`, executable
  `TeikningayfirferdPILOT.exe`, per-user install directory, data root
  `%LOCALAPPDATA%\Teikningayfirferd-PILOT`, WebView2 profile, start-menu folder
  and uninstall registration. The packaging gate refuses any collision with the
  release or DEV identity, and `paths.rs` fails closed on a mismatched identifier.
- Adds `tauri.pilot.conf.json`, the `pilot-qualification` Cargo feature, the
  `dist\pilot\<id>\` output namespace, pilot manifest/checksum records and the
  pilot OCR authority mapping to `-QualificationOcr`. The pilot is installed-mode
  only and requires a clean source tree.
- Exposes the existing G5A qualification workflow in the installed pilot and adds
  a visible PILOT badge/banner. The pilot refuses V2 live consent and the DEV
  runtime controls, and confines V2 to the pilot root.
- Builds the unsigned pilot installer
  `Teikningayfirferd-Pilot-Setup-0.5.3-pilot-20261108-01-x64.exe`
  (343,512,214 bytes, SHA-256 `A77086FF…9860B5`) from clean commit `bf9407b`
  with the offline WebView2 runtime and the approved OCR payload.
- Verifies side-by-side installation, uninstall and reinstall. MAIN 0.9.5 install,
  data and WebView2 trees were byte-identical before/after; MAIN was not
  uninstalled and its uninstall registration remained. The pilot data root
  persisted across reinstall.
- Verifies the installed frozen app on the preserved 44-sheet run: 44/44 pages,
  2,983 annotations, 13 equal type-level comparisons, 0 visual findings, 1 stored
  R-H1 inquiry; single review, bulk review with cancel/confirm, restart
  persistence, both PDF reports through the real native Save As dialog, and the
  offline deterministic assistant (0 provider responses, 0 non-loopback
  connections).
- Verifies the qualification integrity in the frozen app: six cases with evidence,
  neutral question before interpretation, drafts, a corrected decision with
  supersession, a timed trial, sanitized export, synthetic records excluded from
  human totals, and restart persistence. The genuine pilot sidecar stayed empty;
  synthetic data used isolated app/engine roots and was removed afterwards.
- Known limitations: the pilot installer is **unsigned**; no real human reviewer
  has completed the qualification; Q4 appeared to have no overlay marker
  (superseded by PILOT-6H: the source box is present and the target pane is
  sheet-only by design); the assistant has no dedicated
  unresolved-view-reference intent; the preserved run is recorded as legacy V1,
  so the installed UI truthfully refuses automatic resume and directs the
  operator to a new full review (superseded for a fresh V2 run by PILOT-6H); the
  G4A 1445 mm archive pair is not in the pilot fixture.
- No push, tag, distribution, MAIN upgrade, schema/comparator/engineering change
  or provider/OCR/VLM runtime change is included. The pilot remains a controlled
  internal handoff, not a general signed release.

## GENERALIZATION-5A - IN-APP DRAFTER QUALIFICATION AND PILOT EXECUTION READINESS (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_5A_IN_APP_PILOT_ACCEPTANCE.md`,
`GENERALIZATION_5A_PILOT_EXECUTION_GUIDE.md`,
`GENERALIZATION_5A_RELEASE_READINESS.md`; evidence:
`snapshots/generalization_5a/`.

- Adds the in-app **Þátttökumat** view and the five Tauri/bridge qualification
  commands. Six neutral cases and six manual/assisted measurements can be
  completed with source/target PDF evidence opened before any engine
  suggestion. The engine interpretation is a separate explicit reveal with a
  warning that it is not the correct answer.
- Adds an append-only, project-scoped JSONL sidecar for decisions, drafts,
  corrections and trials. Records are `attribution=self_declared`; no schema,
  review-database write, comparator, finding, provider, OCR/VLM, scheduler,
  installer or installed-data change is made.
- Enforces source-set, package and engine-version binding; run/source
  mismatches, invalid decisions and unreasoned corrections are refused. Drafts
  survive restart; corrections retain complete supersession history.
- Adds a test-only `BIM_QUALIFICATION_SYNTHETIC=1` channel that writes
  `record_class=synthetic_test`, `human_qualification=false` and
  `counts_as_human=false`; synthetic decisions/trials are excluded from human
  counts and time-saving calculations.
- Reconciles the G5/G4 finding count: **1 stored finding** is the pre-existing
  R-H1 drawing-set consistency inquiry; the dimension comparator produced **0
  findings** and **13 equal type-level comparisons** (5 distinct claims). The
  earlier G4 “0 findings” statements referred to the dimension-comparison
  slice; no historical row was rewritten.
- Verified in the actual isolated Tauri/WebView2 source app: six correct
  source/target evidence cases, synthetic decisions/drafts/corrections (task and trial),
  application-observed trial timestamps, restart persistence, project
  isolation, run/source/invalid-decision refusals, sanitized export, and intact
  Results/Review surfaces. 7 new tests, 304 focused Python tests, 177 Rust unit
  + 3 integration (1 ignored), 146/146 desktop layout, analysis/copy/assistant
  contracts and packaging contracts passed. No human decision exists; no
  installer was built or installed; no MAIN/USB data was touched.
- Full isolated Python suite is recorded per file: 3062 passed / 9 skipped /
  10 failed across 257 files. The 7 G5A failures were a mid-run module-rename
  artifact and pass 7/7 on the final tree; 1 is the known `run_liveness.py:
  socket` audit and 2 are the known OCR title-block identity cases. The single
  long-lived process suite was not run. Bulk review was not re-exercised
  end-to-end. Native Save As was not used in this slice.
- Ready for a genuine technical-drafter pilot in a separate qualified
  DEV/user-local build; not ready for general signed distribution.

## GENERALIZATION-5 - DRAFTER PILOT READINESS AND REVIEW-VALUE MEASUREMENT (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_5_PILOT_READINESS.md`,
`GENERALIZATION_5_DEVELOPMENT_PRIORITIES.md`; reviewer tasks:
`GENERALIZATION_5_REVIEWER_TASKS.json`; pending results:
`GENERALIZATION_5_PILOT_RESULTS.json`; evidence:
`snapshots/generalization_5/`.

- Establishes the pilot baseline: installed 0.9.5 (source `541caf1`) does not
  contain the unreleased G4A-G4H features. The current-source 44-sheet figures
  (289 admitted view occurrences, 244 view pairs, 13 comparisons / 5 distinct
  type-level claims, 886 stage-D/E spans, 191 review occurrences) are not
  0.9.5 figures.
- Verifies all six G4H reviewer cases read-only against the persisted run and
  authorized PDFs: source/target PDFs and pages, evidence and marker boxes,
  views, comparison/annotation authority, stage-E withheld correspondence and
  reference records. Reviewer fields remain blank. The original G4H questions
  were leading in Q1/Q3/Q4/Q5/Q6; the G5 task prompts are neutral rewrites and
  the G4H package is preserved as provenance.
- Adds a durable, append-only reviewer workflow
  (`snapshots/generalization_5/tools/reviewer_workflow.py`): read-only case
  verification, neutral task build, optional `%TEMP%` evidence crops,
  provenance-bound human decision recording, manual/assisted trial recording
  and observed-only aggregation. It never writes the review database or engine
  evidence; `engine_evidence_modified=false` and a confidentiality guard are
  enforced. No second review platform or schema change.
- Groups the 191 review occurrences into 26 groups and two persisted reason
  families: 158 `no_printed_view_label_match` (20 groups) and 33
  `source_view_unresolved` (6 groups), all with the target drawing present.
  Missing/ambiguous targets, ambiguous views and revision conflicts are zero.
  The count is not suppressed and no new severity score is invented.
- Re-verifies Results, both PDF report kinds and the deterministic assistant:
  zero-not-clean note, type-level scope, distinct-claim count, navigation-only
  wording, 191/26 and 158/33 reference counts, and the assistant's 13 / 5 /
  type-level answer. The management report omits the 289/244 admitted-link
  counts; the detailed report contains them.
- Native source Tauri/WebView2 acceptance on isolated roots: 44/44 pages,
  1 finding, 13/5 type-level comparisons, 289/244/10/104 navigation counts,
  191/26/158/33 review items, comparison detail with two PDF panes, view
  reference detail with the `G → C` revision difference, assistant answer,
  restart persistence and control-project isolation. Native Save As,
  installed/frozen 0.9.5 and a G5 installer are **not verified**.
- **No human reviewer decision, timing, correctness result or time saving is
  recorded. The pilot is PENDING.** A synthetic record was used only in a
  disposable `%TEMP%` sidecar to test validation, duplicate refusal and
  supersession; it is not human data.
- Verification: focused Python 494 passed; G5 workflow 8 passed; Rust 173 unit
  + 3 integration passed (1 ignored); desktop typecheck and 146/146 layout
  checks; both report builders (5 and 27 pages). The single-process full suite
  and isolated per-file full suite were not run. No provider, cloud, OCR/VLM,
  schema, comparator, installer, release, push, tag, MAIN or USB change.
- The next implementation decision is evidence-dependent and pending. A
  provisional technical list (target-view heading resolution, source-view
  grounding, in-app capture, evidence highlighting, review triage) is recorded
  separately from the decision; same-instance identity, additional comparison
  classes and raster/OCR are not justified by this native run.

## GENERALIZATION-4H - ENGINEERING AUTHORITY AUDIT AND REVIEW COVERAGE (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_4H_AUTHORITY_AUDIT.md`,
`GENERALIZATION_4H_REVIEW_COVERAGE.md`,
`GENERALIZATION_4H_DRAFTER_QUALIFICATION.md`; evidence:
`snapshots/generalization_4h/` (`data/authority-audit.json`,
`data/drafter-qualification-package.json`,
`data/pilot-evaluation-template.json`, `data/native-acceptance.json`).

- Reproduces the G4G 44-sheet run (source digest `6e553d31…`) and audits the
  change from 13 to 289 admitted view links. The 289 are 288 cross-drawing + 1
  same-drawing occurrence over 244 distinct documentary relationships; 45
  repeated occurrences have distinct printed boxes, not duplicated rows.
  744/744 resolved target pages match the printed reference identifier.
- Corrects the printed-base authority: a cross-drawing revision difference is
  accepted only when both bases carry proven native/fused printed authority; a
  filename-only, OCR-only or legacy base fails closed. The real corpus is 44/44
  native printed, so its counts do not change. `view-reference/1.5.0`.
- Corrects the drawing-set review classification: an admitted cross-drawing
  revision-difference link is navigation, not an unresolved revision question.
  44-sheet: `references_needing_review` 467 -> 191, `revision_conflict_records`
  276 -> 0, `view_references_resolved` 12 -> 288; 289 links / 244 pairs / 0
  subjects / 0 comparisons unchanged. `drawing-set-review/1.1.0`.
- Audits the 13 type-level comparisons as five distinct value claims (HEB160
  190; U1 2000 H/V; U2 1500 H/V), all supported, 1:50, mm, `scope=type_level`,
  deterministic native advisory. They are not same-instance agreements and no
  equality is converted into a finding. Results, both PDF reports and the
  assistant now state the distinct-claim count and the type-level scope.
- Adds truthful coverage denominators to the contract and both reports:
  annotation statuses (1,485 supported / 1,113 ambiguous / 217 observed / 163
  refused / 5 partial), 886 stage-D spans on 39 pages, 2 stage-E subjects, 0
  stage-F/G, plus a zero-findings-is-not-clean note. Results shows the why-not
  comparison breakdown and reference occurrence/pair counts, and explicitly
  labels view links as navigation, not engineering correspondence.
  `COVERAGE_VERSION` 1.8.0, `CONTRACT_VERSION` 1.37.0, `REPORT_VERSION` 1.5.11.
- Adds a six-case drafter qualification package and a pending pilot-evaluation
  worksheet. No human decision is recorded; no time saving is claimed.
- Verified: 288 focused Python tests, isolated per-file full suite 255 files / 3,054 passed / 9 skipped / 3 known baseline failures (1 run_liveness socket audit, 2 OCR title-block identity), 30 report tests, 74 assistant tests,
  desktop typecheck + 146/146 layout checks, Rust 173 + 3 (1 ignored), packaging
  gates; source Tauri/WebView2 app with isolated roots (reference detail with two
  PDF panes, revision difference, type-level comparison detail, both report
  builders 8/33 pages, restart, project isolation). Native Save As, installed/
  frozen GUI and console-error capture remain NOT VERIFIED. No schema,
  `INDEX_RULE_VERSION` 2.9.10, provider, OCR/VLM, installer, release, push or
  MAIN/USB change.

## GENERALIZATION-4G - CROSS-DRAWING PRINTED REFERENCES AND CORRESPONDENCE QUALIFICATION (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_4G_CROSS_VIEW_ACCEPTANCE.md`; evidence:
`GENERALIZATION_4G_GROUND_TRUTH.json`,
`GENERALIZATION_4G_CORRESPONDENCE_EVIDENCE.json`,
`snapshots/generalization_4g/`.

- Searches both authorized real corpora before any production change. The
  preserved 19-family corpus has no cross-drawing printed callout and no
  same-subject cross-view case. The preserved 44-sheet reference collection has
  494 cross-drawing detail callouts, but no source balloon carries a native
  leader to a unique component; its details carry type-level components only.
  **No real same-component or same-property cross-view relationship is
  available at the required evidence level.** The mandatory checkpoint applies:
  no F.3-only heuristic and no speculative open-geometry subject was added.
- Corrects one real over-refusal in `view_references.py`: the Phase 21 revision
  guard was written for two revisions of the same printed drawing, but it was
  applied to every view link. Two independent drawings have independent
  revision histories, so an explicit printed detail callout between them is now
  admitted as navigation evidence even when their revisions differ. A
  same-printed-base revision pair is still refused (CORE 3B owns it), and an
  unknown printed base still fails closed. Both revisions and
  `revision_difference_accepted` are persisted and exposed in the bridge, the
  Results view-reference inspector and the desktop types.
- The link remains navigation evidence only: `comparison_admitted=false`,
  `comparison_record_written=false`, no subject identity, no property binding,
  no finding. The unique-target-view, bare-marker, source-view-grounding, scale,
  direction and comparison gates are unchanged.
- Real 44-sheet before/after: admitted view links 13 → 289; distinct view pairs
  13 → 244; distinct target drawings 2 → 10; reciprocal printed page references
  10 → 224; 276 new cross-drawing revision-difference links; 0 target
  engineering subjects; 0 native subject matches; 0 new comparisons; 0
  findings. The 13 pre-existing equal type-level comparisons are unchanged. The
  19-family corpus is row-identical (five local callouts preserved).
- Versions: `VIEW_REFERENCE_VERSION` `view-reference/1.4.0`, `CONTRACT_VERSION`
  1.36.0; `INDEX_RULE_VERSION` 2.9.10 and schema v18 unchanged. No extraction,
  annotation, comparator, provider, OCR/VLM, scheduler, installer or
  installed-data change.
- The actual Tauri/WebView2 debug source app was exercised against isolated roots:
  289 supported links, a cross-drawing detail modal with two PDF panes, two
  evidence boxes, the target heading and the new revision-difference note, a
  second project isolated, restart persistence, both production reports (5-page
  management, 40-page detailed) and the deterministic assistant (13 equal
  comparisons). Native Save As and console-error capture were not automated.
- The G4F worker-concurrency observation was investigated: 12/12 isolated and
  10/10 repeated; the load-dependent `max_active>=2` observation is a
  timing-sensitive test, not a reproduced worker defect. No assertion was
  weakened and no production worker code changed.
- Verdict: **IMPLEMENTATION BLOCKED** on the same-component/same-property
  cross-view milestone; the bounded cross-drawing printed-reference distinction
  is implemented and verified. Do not convert a view reference into subject
  identity, do not admit a comparison without a value-independent same-subject
  property pair, and do not begin a later generalization slice automatically.

## GENERALIZATION-4F - SOURCE-POINTER SUBJECT LOCALIZATION (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_4F_SOURCE_TARGET_ACCEPTANCE.md`; evidence:
`GENERALIZATION_4F_GROUND_TRUTH.json`,
`GENERALIZATION_4F_CORRESPONDENCE_EVIDENCE.json`, `snapshots/generalization_4f/`.

- Adds a value-blind source-pointer localizer (`bim_engine/source_pointer.py`,
  `SOURCE_POINTER_VERSION` 1.0.0) for admitted printed callouts. The callout's own
  leader is excluded by exact and collinear-contiguous identity; a pointer inside
  one closed native component is `localized_component`, more than one is
  `ambiguous_source_components`, native geometry without a single closed
  footprint is `localized_region` (region/assembly context), and no contact
  within 6 pt is `pointer_not_on_native_geometry`. A nearest element is never
  chosen by proximity alone.
- Separates four facts in the existing stage-F payload: the printed view
  relationship, the source-pointer localization, the target view's single
  component instance, and a same-instance property correspondence. A source
  stage-E subject is considered only when its persisted footprint is the
  pointer-localized component (IoU >= 0.5 or coverage >= 0.7; a text bbox is
  never used). A region/assembly localization admits only
  `region_or_assembly_correspondence_admitted`; subject identity and comparison
  stay false, and the native page-identity gate applies only to a claimed
  subject-level correspondence.
- The read-only projection (`view-reference/1.3.0`), the bridge custom link
  record, the Results view-reference inspector and the DEV dimension inspector
  expose the stage-F scope and source-pointer status. A region relationship is
  never displayed as same-instance identity.
- Real corpus (19 families / 469 pages / 2,453 annotations / 496 views / 5
  callouts): the two F.3 target annotations move from withheld to
  **region/assembly correspondence** with a real source-pointer localization
  (pointer 2.98 pt from the nearest native drawing stroke; 0.045 pt from its own
  excluded leader; no closed component in the local group). 0 same-subject
  admissions, 0 new comparisons, 0 findings; the G4A `1445 mm` equality is
  preserved. The other four callouts have no target stage-E subject and remain
  view relationships only.
- `INDEX_RULE_VERSION` 2.9.9 -> 2.9.10, `DIMENSION_ANNOTATION_VERSION` 2.13.0 ->
  2.14.0, `SUBJECT_BINDING_VERSION` / `EVIDENCE_STAGE_VERSION` 1.2.0 -> 1.3.0,
  `VIEW_REFERENCE_VERSION` view-reference/1.2.0 -> 1.3.0; `PRINTED_CALLOUT_VERSION`
  1.0.0, contract 1.35.0 and schema v18 unchanged. The mutable Phase 5H/5I
  registry was re-baselined through the logged mechanism.
- 24 synthetic production-pipeline tests; focused Python 185 + 78 passed; desktop
  typecheck and 146/146 layout; Rust 173 + 3 (1 ignored); packaging contracts;
  isolated full Python suite with the three known baseline failures only. The
  actual source Tauri/WebView2 app showed the F.3 source-pointer/region status, a
  truthful comparison refusal, a 0-comparison assistant answer, project
  isolation, restart persistence and both report builders; native Save As was
  not automated. No real family supplies a value-independent same-subject
  callout, so region/assembly is the highest defensible real stage.

## GENERALIZATION-4E - PRINTED CROSS-VIEW CORRESPONDENCE (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_4E_CROSS_VIEW_ACCEPTANCE.md`; evidence:
`GENERALIZATION_4E_GROUND_TRUTH.json`,
`GENERALIZATION_4E_RELATIONSHIP_EVIDENCE.json`, `snapshots/generalization_4e/`.

- Adds exactly one bounded same-page printed cross-view correspondence class: a
  native detail/section callout balloon whose label equals exactly one printed
  view heading, whose source view is the unique printed parent view label
  (`F` for `F.3`), and whose target view contains at most one admitted stage-E
  component instance. It reuses the existing `references`/`markers`,
  `dimension_annotations.evidence_json`, `view_references` projection and
  `relationship_edges` graph. No new schema, comparator, finding route, provider,
  OCR/VLM, scheduler, installer or desktop command is added. Printed values are
  never used; a bare label without a native balloon is refused, as are OCR-only
  labels, competing target headings and self-references.
- Corrects the G4D authority defect found during review: a leader-bound material
  designation such as `Flatstál t=6mm` is a local type-level label, not a global
  component key. Stage-E now records a view-scoped `component_instance_key` from
  the type label and measured footprint, so two identical notes on different
  plates do not merge, while the two extents of one plate share the instance and
  keep distinct H/V axis identities. The comparison value adapter now refuses
  leader-bound component designations, so a type label alone can never create a
  comparison.
- Real corpus (19 families / 469 pages / 2,453 annotations / 496 views): 5 printed
  callouts and view relationships admitted (`B.1`, `F.1`, `F.2`, `F.3`, `H.1`);
  `F.3` localizes one target component (`90`/`200` mm); the source view has no
  independent engineering subject at the callout pointer, so 0 subject-property
  pairs and 0 comparisons are admitted. The G4A `1445 mm` equality is preserved;
  no new finding. The actual Tauri/WebView2 GUI, native Save As and the
  deterministic assistant were not exercised; the bridge, view-reference
  projection, review contract and both PDF builders were.
- `INDEX_RULE_VERSION` 2.9.8 -> 2.9.9, `DIMENSION_ANNOTATION_VERSION` 2.12.0 ->
  2.13.0, `VIEW_DETECTION_VERSION` 1.3.0 -> 1.4.0, `SUBJECT_BINDING_VERSION` /
  `EVIDENCE_STAGE_VERSION` 1.1.0 -> 1.2.0, `PRINTED_CALLOUT_VERSION` 1.0.0,
  `VIEW_REFERENCE_VERSION` view-reference/1.2.0, contract 1.35.0; schema v18
  unchanged. The mutable Phase 5H/5I registry was re-baselined. Isolated Python
  suite 2,962 passed / 9 skipped / 6 failed on the first run; the three
  intentional Phase 5H/5I registry-hash failures were fixed by the logged
  rebaseline and those files then passed 53/53, leaving the three known baseline
  failures. Rust 173 + 3 passed (1 ignored); desktop typecheck and 146/146 layout
  checks.

## GENERALIZATION-4D - LEADER-CONNECTED COMPONENT SEMANTICS (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_4D_SEMANTIC_BINDING_ACCEPTANCE.md`; evidence:
`GENERALIZATION_4D_GROUND_TRUTH.json`,
`GENERALIZATION_4D_SEMANTIC_EVIDENCE.json`, `snapshots/generalization_4d/`.

- Adds exactly one bounded, value-independent stage-E rule in
  `dimension_annotations.py` / `dimension_subject_binding.py`: a dimension may
  bind to a component when an explicit printed dimension-bearing designation
  (a standard profile size or a material/thickness declaration) is connected by
  a real native leader to the exact closed footprint whose extent the admitted
  dimension measures. A leader that crosses the footprint to a component behind
  it is refused; two different designations reaching one footprint are an
  explicit ambiguity. The raw label is preserved separately; identity is
  `COMPONENT:<view>:<LABEL>`, scope `view_component_designation`, property
  `component_extent_along_annotation_axis`, direction included in the identity
  key. `comparison_admitted` remains false.
- Corrects the reproduced stage-D termination-evidence defect: termination
  selection ranks an extension line by its own anchor coordinate before the old
  centre/length tie-break, and the evidence layer now fails closed with
  `recorded_terminations_do_not_bound_the_recorded_span` when the anchors do not
  bound the recorded span. Six baseline plumbing rows were affected; all 82
  stage-D-or-higher rows are source-consistent after the fix.
- The review contract's semantic situation is unchanged; the DEV Results
  dimension evidence modal now displays the evidence stage, semantic subject,
  semantic status and semantic evidence JSON.
- Real corpus (19 families, 469 pages, 2,453 annotations): 80 stage-D + **2
  stage-E** rows (both on one F.3 steel plate, 90 mm and 200 mm face extents),
  2 explicit F.2 competing-designation refusals, 0 new comparisons, 0 findings,
  preserved G4A 1445 mm equality. Stage F is **not established** and
  cross-family transfer is **not proven**; only one family contains the full
  evidence chain.
- `DIMENSION_ANNOTATION_VERSION` 2.11.0 -> 2.12.0,
  `SUBJECT_BINDING_VERSION` 1.0.0 -> 1.1.0,
  `EVIDENCE_STAGE_VERSION` 1.0.0 -> 1.1.0, `INDEX_RULE_VERSION` 2.9.7 -> 2.9.8
  (mutable Phase 5H/5I registry re-baselined), contract 1.34.0 and schema v18.
  No comparator, provider, OCR/VLM model, scheduler, bridge, installer,
  installed-data or release change.
- New `tests/test_generalization_4d_leader_component.py` (7 tests). Isolated
  per-file Python suite 251 files / 3,000 passed / 9 skipped / 3 known baseline
  failures (the two OCR title-block identity failures and
  `run_liveness.py: socket`), 0 crashes and 0 timeouts. Desktop typecheck,
  layout/analysis/assistant contracts, Rust 173 + 3 integration tests and the
  four packaging guards passed. The actual source Tauri/WebView2 app was
  exercised against isolated roots and displayed stage E and the semantic
  subject. Installed/frozen GUI, native Save As, MAIN, USB and 0.9.5 were not
  touched or re-verified.

## GENERALIZATION-4C — TERMINATION-GROUNDED SUBJECT BINDING (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_4C_SUBJECT_BINDING_ACCEPTANCE.md`; evidence:
`GENERALIZATION_4C_GROUND_TRUTH.json`, `GENERALIZATION_4C_SUBJECT_EVIDENCE.json`,
`snapshots/generalization_4c/`.

- Adds `bim_engine/dimension_subject_binding.py`
  (`SUBJECT_BINDING_VERSION` 1.0.0, `EVIDENCE_STAGE_VERSION` 1.0.0). Every
  annotation persists explicit A–G stages, a geometry-only subject identity
  (page, view, frame, orientation, termination-bounded boundaries and scale
  denominator; the printed value is absent), terminations, extension lines,
  competing spans and an admission/refusal reason in the existing
  `dimension_annotations.evidence_json`. No new table or result store.
- A label in a printed gutter may now be attributed from the measured dimension
  line, both termination anchors and the extension-line far endpoints, but only
  when that geometry belongs to exactly one `geometry_cluster` view. A valid
  explicit view relationship is never overridden; a crossing/multi-view
  dimension is refused.
- `DIMENSION_ANNOTATION_VERSION` 2.10.0 → 2.11.0. `INDEX_RULE_VERSION` 2.9.7
  and schema v18 unchanged. No comparator, finding, evidence-store, provider,
  OCR model, VLM, scheduler, bridge, installer or installed-data change.
- Real corpus (19 families, 469 pages, 2,453 annotations): 618 stage-B, 257
  stage-C, **82 admitted stage-D value-independent geometric subjects** (0 in
  G4B), 82 distinct identities, 0 identity collisions, **0 stage-E semantic
  subjects** (explicitly withheld), 0 false comparisons/findings, 1 preserved
  G4A equal comparison. 82/82 stage-D records pass a source audit for printed
  text, both terminations, the dimension line, view-local scale agreement and
  an explicit view.
- 18 independent real ground-truth cases from 5 families (10 positive, 8
  negative/refusal) plus 4 synthetic adversarial cases. 16 new tests; focused
  regression 172 passed including G4C; OCR group 172 passed / 9 skipped;
  isolated per-file suite 250 files / 2,993 passed / 9 skipped / 3 known
  baseline failures, 0 crashes and 0 timeouts. The two known OCR title-block
  identity failures and the `run_liveness.py: socket` audit failure reproduce as
  pre-existing baseline failures and are not caused by G4C.
- The isolated source Tauri/WebView2 app loaded the run (20/20 pages, 0
  findings/comparisons, truthful partial coverage), the deterministic
  assistant agreed, and both production reports built. Installed/frozen GUI,
  native Save As, MAIN data, USB and 0.9.5 were not touched or re-verified.

## GENERALIZATION-4B — VIEW SEGMENTATION AND SUBJECT EVIDENCE (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_4B_VIEW_SEGMENTATION_ACCEPTANCE.md`; evidence:
`GENERALIZATION_4B_VIEW_GROUND_TRUTH.json`,
`GENERALIZATION_4B_SUBJECT_EVIDENCE.json`, `snapshots/generalization_4b/`.

- Adds `bim_engine/view_segmentation.py` (`VIEW_SEGMENTATION_VERSION` 1.0.0)
  and integrates it into `drawing_views.detect_drawing_views`
  (`VIEW_DETECTION_VERSION` 1.3.0). A page with one shared denominator and
  several spatially distinct printed view headings is separated into native
  vector geometry clusters. A real closed frame remains `closed_frame`; open
  views use `region_basis=geometry_cluster`. Ambiguous, missing or overlapping
  evidence falls back instead of inventing a view.
- Dimension membership is `geometry_cluster_containment` or
  `geometry_cluster_proximity`; a label in the printed gutter is
  `ambiguous_view_boundary`/`unknown` with no applicable scale and is not
  awarded to the nearest view. Scale authority is the view's own printed
  declaration.
- `case-USK24030047` page index 4 (the demonstrated `SNIÐ I` / `SNIÐ J` merge)
  moves from 1 page-scope view to 4 native views; the case moves 29 → 36 views
  (11 → 21 view-scope, 15 `geometry_cluster`), 248 annotations, 43 supported /
  186 ambiguous / 17 observed unchanged, 0 comparisons, 0 findings. The other
  18 preserved families are view-count and status identical.
- Four manually checked pages: 15/15 manual views represented, 15/15 correctly
  separated, 0 false splits, 0 false merges, 30/30 dimension-to-view
  assignments. The two gable sections still have no value-independent subject
  identity, so 0 new comparisons are admitted; the missing stage is recorded as
  `engineering_subject_identity`.
- G4A duplicate-submission regression preserved: 1 admitted pair, 1 equal
  comparison, 0 different, 5 refusals, 0 findings.
- 9 new tests, including a real-PDF extract→index proof. The actual isolated
  Tauri/WebView2 source app loaded the run (20/20 pages, 0 findings/comparisons,
  truthful partial coverage) and the deterministic assistant agreed; both
  production report builders rendered. Installed/frozen GUI, native Save As,
  marked evidence (no findings) and reviewer persistence (not applicable) were
  not verified. Runtime: 17–50 ms per segmented page on the real family.
- Versions: `VIEW_SEGMENTATION_VERSION` 1.0.0,
  `VIEW_DETECTION_VERSION` 1.3.0; `INDEX_RULE_VERSION` 2.9.7,
  `DIMENSION_ANNOTATION_VERSION` 2.10.0, `CONTRACT_VERSION` 1.34.0 and schema
  v18 unchanged. Existing indexed runs are not silently reinterpreted; a new
  analysis applies the layer.

## GENERALIZATION-4A — DUPLICATE-SUBMISSION CORRESPONDENCE INTEGRATION (2026-11-07, UNRELEASED)

Record: `GENERALIZATION_4A_INTEGRATION_ACCEPTANCE.md`; evidence:
`GENERALIZATION_4A_COMPARISON_EVIDENCE.json`, `snapshots/generalization_4a/`.

- Integrates the GENERALIZATION-4 proven comparator result into the existing V1
  production path. New `bim_engine/duplicate_submission.py` establishes a
  value-blind duplicate-submission correspondence between two different source
  documents from native project/title/scale, distinct submission dates and
  source hashes, a calibrated page-structure floor (0.90; 0.9563 positive,
  0.8712 strongest labelled negative; never sufficient alone) and at least one
  unique exact native dimension geometry match (0.5 pt). No second comparator,
  review table, evidence store, Results projection, schema, provider or OCR/VLM
  path was added.
- The pass reuses `skill_dimension.compare_dimension_pairs`,
  `_comparison_record`/`_persist_record` and the existing finding lifecycle.
  Equal comparisons create no finding; a changed value at the same geometry is a
  `duplicate_submission_change` advisory inquiry, not a confirmed defect.
  Another submission date never establishes a formal revision or chronology.
- Real archive `case-USK23070155` re-indexed and detected through production:
  two submissions of the same sheet, identical 1445 mm dimension geometry,
  page-structure Jaccard 0.9563, a native printed drawing number on both documents. One
  `comparable_equal` row persisted; Results shows both PDFs with exact native
  evidence rectangles; both report kinds and the deterministic assistant agree.
  The run reports 1 admitted pair, 5 truthful candidate refusals and 7 screened
  negatives, so coverage remains partial by design.
- 19 synthetic qualification tests: 2 positive admissions, 13 negative/refusal
  cases, 1 controlled changed-value case and 1 human-review case. Focused
  regressions passed; the full single-process Python and Rust suites were not
  run. Installed/frozen GUI, native Save As and independent review remain
  outstanding. This is not arbitrary drawing-set generalization.
- Versions: `DUPLICATE_SUBMISSION_VERSION` 1.0.0,
  `NATIVE_DIMENSION_COMPARISON_VERSION` 1.15.0, `CONTRACT_VERSION` 1.34.0,
  `REPORT_VERSION` 1.5.10; `INDEX_RULE_VERSION` 2.9.7 and schema v18 unchanged.

## GENERALIZATION-4 — ENGINEERING SUBJECT BINDING (2026-11-06, UNRELEASED, BLOCKED)

Record: `GENERALIZATION_4_ENGINEERING_ACCEPTANCE.md`; evidence:
`GENERALIZATION_4_GROUND_TRUTH.json`,
`GENERALIZATION_4_COMPARISON_EVIDENCE.json`, `snapshots/generalization_4/`.

- Read-only audit of the unchanged 19-set / 469-page / 2,453-annotation baseline.
  No production source, schema, configuration or installed data changed.
- Separated the three binding stages. Of 82 supported native dimensions, all have
  two reconstructed terminations and explicit scale agreement; 20 have a unique
  structural return stroke at both ends, 62 have no structural boundary at one
  end, and 0 carry a persisted value-independent engineering identity.
- Audited all same-value candidates: 11 cross-page pairs and 5 same-page groups
  (1624×4, 371×4, 1180×2, 2155×2, 45×2). None was admitted by value alone.
  `case-USK24030047` page 5 assigns two non-congruent gable sections to one merged
  view (section-cluster Jaccard 0.6984); `case-USK23020107` identifiers are
  control-glyph data from a Type0 Identity-H subset with no ToUnicode map.
- Proved one real equality at the unchanged comparator level: two archive
  submissions of the same drawing in `case-USK23070155` have the same printed
  project number and drawing title, same 1:50 scale, different printed dates and
  source files, page-structure Jaccard 0.9563, and the identical 1445 mm dimension
  line/boundaries. `skill_dimension.compare_dimension_pairs` returns one `equal`
  pair and no conflict.
- The comparison is **not integrated into the running application**. Both pages
  are persisted as `identity_source=none`; no production correspondence adapter
  supplies the duplicate-layout identity, and the cross-revision adapter requires
  a printed drawing number/revision that these sheets do not carry. The app still
  reports 0 comparisons.
- Verdict: **IMPLEMENTATION BLOCKED** on production integration. The comparator
  result is proven; the next task is conservative identity promotion for
  project + drawing title + scale + date, followed by a duplicate-submission
  layout adapter through the existing comparison path.

## DRAWING-GENERALIZATION-3R — ROTATION, OCR RETENTION AND NATIVE VIEWER (2026-11-06, UNRELEASED)

Records: `GENERALIZATION_3R_CLOSURE.md`,
`GENERALIZATION_4_ENGINEERING_HANDOFF.md`; evidence:
`snapshots/generalization_3r/`.

- Corrected the PDF page-frame mutation: `visual_rendering.open_page_frame` no
  longer leaves the shared in-memory page rotation-neutralised. It reads the
  unrotated frame through a temporary neutralisation and restores the source
  `/Rotate` before returning; `render_clip` suspends rotation only for the
  single `get_pixmap` call. Every render now reports the true source rotation and
  the shared page is unmutated between regions. The obsolete
  `v2_dev_runtime` workaround was removed. Added 0/90/180/270 successive,
  reverse-order and repeated-render regressions with exact stored↔pixel
  round-trip; real-PDF rotation/marker verification passed for 0/90/270 and
  17/17 sampled annotation boxes contained printed ink.
- Fixed the OCR annotation retention defect without reverting the 3F cost-aware
  plan. Engineering span direction now comes from the stored polygon
  (`ocr_fusion.stored_text_direction`); identity/title-block fusion keeps its
  established applied-rotation projection. Title-block/reference OCR roles no
  longer consume the bounded span budget, a suppressed body-tile duplicate
  inherits the overlapping OCR-only evidence, and the bounded budget is 80.
  `INDEX_RULE_VERSION` 2.9.7 re-queues existing indexes; the Phase 5H/5I registry
  was re-baselined through the logged mechanism.
- Six-page result on the same immutable source hashes: advisory annotations
  48 → 67; the previously dropped page-4 value `70` is restored. The set
  comparison is 11 lost / 30 gained signatures, almost all orientation or
  sub-point bbox variants; one printed value (`9600`, page 1) is still returned
  as the rotated/reordered `0096` and is reported as an unresolved OCR
  recognition limitation, not equivalent coverage. Identity is preserved at
  5/6 + 2/2 correct, 0 wrong, 1 abstention.
- Final cold six-page run: index **498.12 s**, total steps 502.29 s, 48 OCR
  regions, 96 recorded region attempts, 1,106 lines, 344 hypotheses. This stays
  in the 3F cost class (documented 461.0 s; same-session reproduction 424.74 s)
  and is far below the pre-3F 862.3 s baseline. No material 3R performance
  regression.
- Updated the stale GENERALIZATION-3F OCR-region fixture expectation in
  `tests/test_offline_core1_fixture.py` from 28/19 to 33/24 after confirming the
  five extra regions are exactly `titleblock-prior-top` on the five OCR pages.
  This is test maintenance for the accepted 3F plan, not a 3R behaviour change.
- Rebuilt the source-development Tauri/WebView2 executable from the cleaned
  canonical workspace and exercised it against isolated synthetic roots: **8/8**
  native journeys passed (rapid A→B→A, finding switch, missing target evidence,
  single/bulk review navigation, same-project run switch) with 0 console, page
  or request errors. Installed/frozen GUI and native Save As remain NOT VERIFIED.
- Verdict: **IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**. This
  is not a release; independent review, a qualified build and installed
  acceptance remain required. No installer, MAIN upgrade, USB change or push.

## DRAWING-GENERALIZATION-3F — OCR PERFORMANCE AND IDENTITY AUTHORITY (2026-11-06, UNRELEASED)

Record: `GENERALIZATION_3F_ACCEPTANCE.md`.

- Profiled the six-page `case-157-85` raster fixture stage by stage. The
  bottleneck was not model initialisation, rendering or fusion: 168
  quarter-turn OCR inferences consumed 663.7 s of a 722 s controlled wall
  (91.9 %). Every body tile attempted all four quarter turns because the
  stored-frame bbox/`orientation_consistency` check scored the upright read
  inconsistent on a rotated page. The fixed right/bottom title-block prior also
  missed the genuine title block, so body tiles were supplying identity.
- Added two bounded right-edge title-block priors (right/top and right/bottom at
  65 % width), a page-oriented two-stage quarter-turn plan for tiled raster body
  regions with a weak-stage four-turn fallback, and an explicit
  `PageOcrOutcome.identity_runs` authority that contains native text plus
  title-block-role OCR only. Body-tile OCR can no longer establish or compete
  for the printed identity. `OCR_INTEGRATION_VERSION` 1.3.0;
  `INDEX_RULE_VERSION` 2.9.0 re-queues existing indexes. Phase 5H/5I hashes were
  re-baselined through the logged mechanism.
- Controlled result on the same fixture: `index` wall 862.3 s → **461.0 s**
  (−46.5 %), inference calls 168 → **130** (−22.6 %), inference seconds
  663.7 → **434.6** (−34.5 %). Advisory OCR annotations 48 → 46; OCR lines
  1,978 → 1,106.
- Identity result: `case-157-85` 4 → **5** correct, 0 wrong, 2 → 1 abstentions;
  `case-USK23050295` 2 → 2 correct, 0 wrong. Combined **7/8 correct, 0 wrong
  authoritative, 1 abstention**; all six previously correct identities preserved
  and one additional correct raster identity recovered.
- Verified: focused and broader Python suites (594 passed, 1 skipped), desktop
  typecheck and `test:evidence-context`. **NOT VERIFIED:** the actual
  Tauri/WebView2 PDF-isolation journeys (no rebuilt debug binary; installed
  0.9.5 predates the guard) and the 44-sheet reference collection (unavailable).
  No new untouched blind family was obtained, so no blind-generalization claim
  is promoted. Verdict: **IMPLEMENTATION BLOCKED** for the full definition of
  done; the bounded OCR slice is ready for adversarial review.

## DRAWING-GENERALIZATION-3 — ADAPTIVE NATIVE/OCR TITLE-BLOCK IDENTITY (2026-11-06, UNRELEASED)

Records: `GENERALIZATION_3_OCR_IDENTITY_ACCEPTANCE.md`,
`GENERALIZATION_3_VALIDATION_RESULTS.md`; evidence:
`snapshots/generalization_3/`.

- Added a native-text reliability signal (`textgroups.text_reliability`,
  `ocr_policy.POLICY_VERSION` 1.1.0): a title-block region whose decoded native
  text contains replacement/control characters, an unexpected script or a low
  lexical ratio requires local OCR even when the page has plenty of native text.
- Added four-quarter-turn identity consensus for title-block OCR
  (`OCR_INTEGRATION_VERSION` 1.2.0), bounded title-block crop expansion, an
  `above`/`inline_left` value-slot fallback, and a page-frame row fallback for
  upside-down title blocks. Rejected quarter-turn readings persist as
  `identity_rotation_observation` hypotheses.
- Added field-only grammars `numeric_composite` (`85.01-101`, `85.01 1.02`,
  `85,01-1,03`), `numeric_dotted_pair` (`85.01`) and `alnum_field_id`
  (`(A+V)34-01`), plus OCR-damaged label wildcard matching. Dates, scales,
  concrete grades, UUID fragments and prose remain refused.
- Added the explicit identity authority contract
  (`IDENTITY_AUTHORITY_CONTRACT_VERSION` 1.0.0): `native_printed`,
  `ocr_supported`, `filename_suggestion`, `ambiguous`, `unresolved`. An
  OCR-only identity is authoritative only when the label slot, uniqueness,
  ambiguity, confidence, field context and label reliability checks all pass;
  otherwise `full_identifier` is withheld and the page is ambiguous/unresolved.
- Added additive `identity_coverage.authority_counts` (`COVERAGE_VERSION`
  1.7.0), `CONTRACT_VERSION` 1.33.0, and read-only
  `set_identity_reconciliation` evidence. `R-A1` 3.1.0 and `RULE_SET_VERSION`
  3.2.0 do not create findings from unqualified OCR; `INDEX_RULE_VERSION` 2.8.0
  re-queues existing indexes. Phase 5H/5I code-registry hashes were re-baselined
  through the logged mechanism.
- Fixed stale cross-project PDF panes with a project+run generation guard
  (`desktop/src/pdf/evidence_context.ts`), awaited-generation re-checks, explicit
  loading/empty panes and `PdfPane.clearDoc` identity reset. Separate desktop
  source ownership and tests.
- Development/validation evidence (not blind): `case-157-85` raster 0 → 4
  correct OCR-supported identities, 0 wrong, 2 abstentions; `case-USK23050295`
  broken native font 0 → 2 correct OCR-supported identities, 0 wrong. Combined
  6/8 correct, 0 incorrect authoritative, 2 abstentions. The 44-sheet reference
  source was unavailable and is NOT VERIFIED; no blind-generalization or release
  claim is made. Verdict: **PARTIAL — IMPLEMENTATION COMPLETE; DEVELOPMENT-LEVEL
  IDENTITY RECOVERY PROVEN.**

## DRAWING-GENERALIZATION-2 — ADAPTIVE DRAWING-SET IDENTITY (2026-11-06, UNRELEASED)

Record: `GENERALIZATION_2_IDENTITY_ACCEPTANCE.md`; evidence:
`snapshots/generalization_2/`.

- Committed the proven UUID/GUID correction first (`305770d`), rejecting opaque
  file stems as drawing identifiers while preserving legitimate short,
  structured, dotted and Tekla forms.
- Extended the existing title-block pipeline with field-context identifier
  grammars (`13-06`, `101481`, `2.00.01`, `P1-11`, `R6 041`, `B1 031`, `S001`),
  generic label variants (`TEIKNINÚMER`, `Teikn. nr.`, `Tegund teikningar`),
  value-shape resolution for the bare `Teikning`/`Drawing` label, a
  below-overlap and inline value-slot fallback, and a prose guard that refuses
  revision-table titles/paths. Filename and unlabelled spatial discovery never
  use the ambiguous grammars.
- Added additive set-level reconciliation: a repeated printed drawing number is
  marked `repeated_drawing_number_with_distinct_sheet_codes` only when every
  page carries a distinct secondary unlabelled code in the same field. `R-E1`
  then reports no duplicate sheet. `R-H1` compares established identifier
  structure/series rather than a literal prefix when multiple series coexist.
- `RULE_SET_VERSION` 3.1.0; `R-E1` and `R-H1` rule versions 3.1.0;
  `INDEX_RULE_VERSION` 2.7.5 so existing indexes re-queue. Additive
  `evidence_json` only; no schema, comparator, provider, OCR/VLM, installer or
  installed-data change.
- Results on the untouched GENERALIZATION-1 corpus: development title-block
  identities 3 → 58 with 0 deterministic findings; validation 0 → 0 (raster or
  garbled native text); non-blind held-out 0 → 6 with two truthful S-006
  findings. Manual 14-page ground truth 14/14. The 44-sheet internal reference
  family remains 44/44 identities, 0 duplicate findings and its single
  `C10.031` convention inquiry.
- Native source Tauri/WebView2 verification on isolated roots: 9/9 additional local family A and
  6 USK identities displayed, marked source PDF evidence opened, reviewer
  decision persisted across reload, project data isolated.
- **Qualification gate not met on the declared blind validation partition**
  because that partition has no recoverable native title-block text. Verdict
  `IMPLEMENTATION BLOCKED` pending an untouched native-text family or an
  explicitly authorized OCR identity path. No installer, release, MAIN
  installation, USB change, push or independent review.

## DRAWING-GENERALIZATION-1 — REAL-WORLD CORPUS AUDIT (2026-11-06, UNRELEASED)

Records: `DRAWING_SET_GENERALIZATION_AUDIT.md`,
`BASELINE_GENERALIZATION_RESULTS.md`, `DRAWING_SET_ADAPTATION_PLAN.md`,
`GENERALIZATION_VALIDATION_RESULTS.md`,
`REAL_WORLD_CORPUS_MANIFEST.json`; evidence:
`snapshots/generalization_1/`.

- Acquired 19 complete public drawing families (201 PDFs, 469 pages, 1,026.6 MiB)
  from the Skjalasafn Reykjavíkur public archive through its public FotoWeb
  endpoints. Originals are stored once outside Git; the repository stores only
  metadata, SHA-256 hashes, classifications and derived results. The public
  terms prohibit publication/redistribution without author consent.
- Partitioned at building/project-family level: 11 development, 4 validation,
  4 held-out blind sets. The baseline was collected before any analysis change.
- Unchanged 0.9.5 native baseline: 2,453 dimension annotations located,
  **0 comparison-eligible annotations, 0 chains, 0 visual comparisons**;
  3/469 pages had a printed title-block identity; 11 sets `not_analyzed`, 8
  `partially_analyzed`, 0 fully analyzed. The OCR pilot recovered 173 printed
  values but 0 were geometry-corroborated and 0 comparisons were admitted.
- Confirmed and corrected one general evidence defect: UUID/GUID file stems were
  admitted as structured drawing identifiers, so every page of a multi-page PDF
  became a duplicate identity. `profiles._candidate_from_match` now rejects
  UUID/GUID tokens. On the same 18-set comparison, identity findings fell from
  243 (`R-E1` 35, `R-H1` 205, `R-A1` 3) to 2; 241 false findings were removed.
  Real identifiers (`A-101`, `S-201`, `C50.030`, Tekla/Tekla-like forms) are
  preserved. No comparison admission, comparator, schema, provider, OCR model,
  report or installed-data behavior changed.
- Added `tests/test_generalization_1_identity.py` and the development-only corpus
  tools under `bim_review_engine/tools/`. Focused regression: 88 passed,
  1 skipped. The full 3,003-test suite reached 26% with the known pre-existing
  `run_liveness.py: socket` audit failure and was stopped in the bounded window;
  the single-process full suite is not claimed as passed. The correction is not
  a claim of general engineering review capability; the held-out sets still
  produced 0 comparisons and 0 findings.
- No installer, release, MAIN installation, USB change, Git push or independent
  review. Existing indexes must be re-indexed for the correction to take effect;
  a release must bump `INDEX_RULE_VERSION` through the established Phase 5H/5I
  re-baseline process.

## PROJECT-HYGIENE-1 — WORKSPACE CONSOLIDATION (2026-11-06)

Record: `PROJECT_WORKSPACE_CLEANUP_REPORT.md`; deletion manifest:
`snapshots/workspace_cleanup_2026-11-06/deletion-manifest.json`.

- Established `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
  as the only active repository. Removed four empty, duplicate or mis-encoded
  sibling directories; archived the original bare-repository backup and the
  older WP3 evidence under
  `%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-11-06`.
- Reclaimed approximately 39.6 GiB of regenerable or duplicate artifacts: the
  configured Cargo target (30.3 GB), frozen-engine staging, old 0.7.6–0.9.3
  release installers, duplicate 0.7.9/0.8.x handoff installer payloads,
  superseded qualification installers, redundant recovery bundles/source ZIPs
  and stale Python caches.
- Retained the 0.9.5 production installer, the 0.9.4 rollback installer, all
  build manifests, accepted snapshots/evidence, pinned OCR models, the local
  development database, `.venv-ocr`, and the installed
  `%LOCALAPPDATA%\Teikningayfirferd` data root untouched.
- Added `clean_dev_workspace.ps1` (dry-run by default, explicit `-Execute`,
  category allowlist, canonical-root guard, protected-path checks) and updated
  `README.md`, `AGENTS.md`, `BUILD.md`, `DEVELOPMENT.md`, `TESTING.md` and
  `RELEASING.md`.
- No application behavior, schema, comparator, provider, OCR/VLM, packaging
  policy or installed data changed.

## REVIEW VISIBILITY CONSISTENCY — RELEASED 0.9.5 (2026-11-06)

Record: `REVIEW_VISIBILITY_CONSISTENCY_ACCEPTANCE.md`; evidence:
`snapshots/review_visibility_unification/`.

- Confirmed defect: a bulk reviewer decision re-read the authoritative contract
  and silently changed the Drawing Review view from `Virkar` to `Allar` when the
  selected row had been rejected. Single review kept the chosen view, so the same
  rejection appeared to behave differently. A single save with a newer unsaved
  note had the same hidden filter widening.
- Correction: `reviewSelectionAfterMutation` resolves the selection inside the
  chosen view (`Allar` keeps the row; `Virkar`/`Hafnað` move to the nearest
  matching row or clear); `loadContract` and the single-save response never
  rewrite `reviewListMode`. A dirty reviewer draft keeps the selected finding
  and its marked PDF evidence.
- Single and bulk review now share the same visibility rules for all four
  decisions: `Allar` shows `Hafnað`; `Virkar`/`Óyfirfarið` hides it; `Hafnað`
  shows it. Active filters remain authoritative, and no success is shown before
  the authoritative persisted write.
- Tests: desktop typecheck and all contracts passed (layout 146/146), focused
  Python review tests 96 passed, Rust 173 passed/1 ignored plus 3 integration,
  and the actual isolated Tauri/WebView2 app passed 17 native single/bulk steps,
  a full restart, project-isolation and explicit Results status-filter checks.
  SQLite verification: 38 findings, 31 append-only events, exact revisions.
- No review backend, status vocabulary, audit semantics, comparator, provider,
  OCR/VLM, schema, engineering-evidence or installed-data-schema change.
- Release identity: clean source `541caf1`, release/installed **0.9.5**,
  installer `Teikningayfirferd-Setup-0.9.5-x64.exe`, 342,747,127 bytes, SHA-256
  `51E62304815F3512B51C1EE30DC2BAC8A5945AA05ECCDDC47CCF522891B6F90F`
  (unsigned), full approved OCR payload and offline WebView2 1.3.315.17.
  Installed over MAIN 0.9.4 with the standard per-user workflow after a verified
  data/application backup; 18 MAIN databases byte-identical (0 changed) and
  2,855 files / 664,631,018 bytes preserved. The installed app passed the same
  17-step source fixture, restart, Results-filter and SQLite acceptance against
  an isolated fixture. The USB was not assumed present or modified; a new 0.9.5
  transfer is required for the technical-drafter handoff. Not independently
  reviewed.

## REPORT-PERF-1 PDF REPORT PERFORMANCE — RELEASED 0.9.4 (2026-11-05)

Record: `REPORT_PERF_RELEASE_ACCEPTANCE.md` and
`REPORT_PERFORMANCE_INVESTIGATION.md`; evidence:
`snapshots/report_perf1/` and `snapshots/report_perf_release/`.

- The detailed PDF report measured every wrapped line, table cell and key/value
  value through PyMuPDF `Font.text_length` (35,141 calls at ~0.4 ms each, ~76% of
  total report time). `Fonts.width` now sums cached per-code-point glyph
  advances; `sum(advance) × fontsize` is numerically identical to
  `text_length`. The committed probe covers every BMP code point, astral
  samples, 40,000 randomized strings and long strings: **342,304 measurements,
  zero mismatches, worst delta 0.0**.
- Identical 82-page detailed fixture: source-app mean **18.97 s → 4.39 s**
  (4.32×), `Fonts.width` **14.3 s → 0.32 s**, peak working set 102.6 → 103.3 MB.
  Installed release: **20.12 s (0.9.3) → 5.64 s (0.9.4)** (3.57×).
- No content change: the strengthened A/B proves identical text layout
  (bbox/origin/font/size/colour), decoded image pixels/rectangles, full drawing
  properties and rendered page pixels across management/detailed and
  default/Verkís; bytes are identical except PyMuPDF's random trailer `/ID`.
- Release identity: clean source `bc3d433`, release/installed 0.9.4, installer
  `Teikningayfirferd-Setup-0.9.4-x64.exe`, 342,716,014 bytes, SHA-256
  `CE2C17CE360391922C2903EEA3D97E355D00300CD642DE7034DBD5A8CF349B08`
  (unsigned), complete OCR payload (3 verified models + marker) and offline
  WebView2 1.3.307.15.
- Installed over MAIN 0.9.3 with the standard per-user path (no elevation) after
  a verified data/application backup. Installed version 0.9.4; 18 main databases
  byte-identical to the backup (composite `00da6ddb…`); 161 findings, 542 visual
  findings and 8 review events preserved; OCR `available` with verified models;
  a synthetic contract/assistant check matched persisted reviewer state.
- Installed engine built both report kinds (82/6 pages); installed 0.9.3 vs
  0.9.4 detailed PDFs are byte-identical except random `/ID`, with identical
  layout, images, drawings and rendered pixels. Installed UI loaded the
  isolated fixture and showed 38 findings, 19 reviewed, 18 needing review and 2
  comparisons with zero console errors. Native Save As through the installed
  0.9.4 UI was not re-automated in this check; the installed engine report path
  was verified.
- Fresh-process per-file Python suite: 244 files, 2,930 passed, 4 skipped,
  1 known pre-existing `run_liveness.py: socket` audit failure, 1 real-OCR
  per-file timeout; the single-process full suite was not completed and is not
  reported as a pass.
- Delivered to `D:\Teikningayferd-0.9.4` with Icelandic instructions,
  limitations, build info and `SHA256SUMS.txt`; the installer hash was recomputed
  from the USB and matched. The old 0.9.3 USB folder was verified, archived
  locally and removed; `0.9.2` and `Forritun` were preserved. The USB was
  flushed and safely ejected.
- No schema, contract/version, comparator, provider, OCR/VLM, scheduler or
  engineering-evidence change. Not independently reviewed. Verdict: **READY FOR
  CONTROLLED TECHNICAL-DRAFTER PILOT** (unsigned), **NOT READY FOR GENERAL
  SIGNED DISTRIBUTION**.

## RESULTS BULK REVIEW AND MULTI-SELECTION (2026-11-05)

Record: `BULK_REVIEW_RELEASE_ACCEPTANCE.md`; evidence:
`snapshots/bulk_review/`.

- **Explicit multi-select mode.** The drawing-review Findings list gains a
  discoverable `Velja margar` control. Inactive mode keeps the existing
  single-click behavior exactly: select the finding, open its two drawings,
  highlight evidence, and show its individual decision controls. Active mode
  adds a checkbox, selected count, `Velja allar sýnilegar`, `Hreinsa val`,
  `Hætta fjölvali`, an explicit `Opna í skoðun` action, and a distinct
  checkbox/outline highlight that does not replace the active-evidence state.
- **Windows-style selection.** Normal/Ctrl-click toggles one stable `kind:id`
  identity, Shift-click selects the contiguous displayed range from an
  independent anchor, Ctrl+Shift extends the range without removing existing
  selections, Space toggles the focused row, arrows move focus only, and
  Ctrl+A is bound to the list (never the document). Escape clears first, then
  exits. Filter changes clear the selection with explicit feedback; project and
  run changes invalidate it; missing identities are pruned.
- **Bulk reviewer decisions.** One atomic action applies `accepted`, `rejected`,
  `deferred` or `resolved` to explicitly selected findings. The confirmation
  dialog names the action, shows the exact eligible and ineligible counts and a
  scrollable affected-finding list, allows one optional shared reviewer note,
  and makes no change on cancel. A blank shared note preserves each finding's
  existing note; individual review records, revisions, provenance and
  append-only `review_events` stay independent. The batch revalidates the exact
  run, per-finding membership and expected revision on the engine side, runs in
  one SQLite transaction and rolls back everything on any conflict. The UI
  refreshes from the authoritative contract after completion and reports one
  truthful success or failure message (no toast flood, no optimistic success).
- **Bounded extension of the existing service.** No parallel review store or
  pipeline: the Python batch helper reuses `_apply_review_in_transaction`/
  `apply_review` semantics; the bridge adds `review-findings-bulk` with a
  bounded request file; Rust adds `review_findings_bulk` with the same
  validation and reviewer identity authority.
- **Verification.** New pure selection test (1/10/38/300-row math, Ctrl/Shift,
  pruning, eligibility), static wiring contract, 10 Python batch tests
  (mixed kinds, note preservation, atomic stale rollback, retry no-duplicates,
  empty/duplicate/cross-run refusal, 10/100/250-row batches, real bridge
  subprocess) and 5 native keyboard/invalidation journeys. Native Tauri/WebView2
  acceptance on a disposable 38-finding production-pipeline fixture: 16/16
  journeys, Ctrl+Shift, scoped Ctrl+A, 38-row confirmation, all four decisions,
  restart persistence, unchanged single-finding save, both PDF report kinds and
  the deterministic assistant agreeing with the persisted state; one native
  concurrent-write failure journey proved the whole batch rolled back with a
  truthful error and no success toast; 0 console/page/request errors. Full Python 2910 passed / 20 skipped (one pre-existing
  `run_liveness.py: socket` audit failure); desktop typecheck/contracts, Rust
  173 unit + 3 integration passed (1 ignored) and packaging guards passed.
- **Release 0.9.3 built, installed and delivered.** Clean commit
  `f7b7b6f664df6813b2a8d0f609ef32b062b90c57`; release-channel installer
  `Teikningayfirferd-Setup-0.9.3-x64.exe`, 342,711,263 bytes, SHA-256
  `91D10699272234AB824550F25AA380A34DF1892489D41F97F0381A18F4DF406D`
  (unsigned), complete OCR payload (3 verified models + marker) and offline
  WebView2 1.3.307.15. Installed over 0.9.2 with standard-user permissions after
  a verified backup (2,823 files / 664,098,538 bytes / 18 databases); all 18 main
  databases remained byte-identical (composite `00da6ddb…`) with unchanged
  totals. Installed evidence: 5/5 read-only UI journeys, 5/5 installed-engine
  bulk changes on a disposable fixture, real local OCR (1 region / 1 OCR
  annotation / 1 corroborated comparison / 0 model responses), native Core 3A/3B
  contracts, both PDF report kinds (6/82 pages) and the assistant reporting 5
  rejected. Delivered to `D:\Teikningayferd-0.9.3` with `SHA256SUMS.txt`,
  Icelandic instructions and limitations; USB hash recomputed and matched, then
  ejected. Verdict: READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT (unsigned), NOT
  READY FOR GENERAL SIGNED DISTRIBUTION. See
  `BULK_REVIEW_RELEASE_ACCEPTANCE.md` and `snapshots/bulk_review/`.

### Installed bulk-write acceptance closure (2026-11-05)

Record: `BULK_REVIEW_INSTALLED_FINAL_ACCEPTANCE.md`; evidence:
`snapshots/bulk_review/` (`installed-bulk-write.json`,
`installed-restart.json`, `report-verification.json`,
`final-review-state.json`, `release-integrity.json`, screenshots and tools).

- The previously missing end-to-end installed 0.9.3 Tauri/WebView2 bulk-write
  journey was exercised on an isolated, disposable 38-finding
  production-pipeline fixture. **8/8 write-path journeys and 5/5
  restart/report/assistant journeys passed.**
- Covered ordinary single-finding two-sided marked evidence, cancellation with
  zero writes, Ctrl+click and Shift+click selection, exact confirmation counts,
  two independent bulk decisions with per-finding SQLite rows/events, atomic
  stale-revision rollback with no partial write and no premature success,
  project/run-context invalidation, native UI quality and keyboard isolation at
  1280×800 and 1600×900, restart persistence, both PDF reports through the
  installed UI and native Save As, and deterministic assistant agreement
  (rejected 8, pending 12).
- Final authoritative synthetic state: 38 findings — 14 accepted, 8 rejected,
  4 deferred, 12 unreviewed; 14 audit events. The management report (6 pages)
  and detailed report (82 pages) match SQLite exactly, including finding-group
  identities and notes.
- Installer SHA-256 still matches the accepted
  `91D10699272234AB824550F25AA380A34DF1892489D41F97F0381A18F4DF406D`; the
  installed app reports 0.9.3. No production source, accepted artifact,
  engineering logic or USB contents were changed. The USB was not attached
  during this session and was not re-hashed.
- Verdict: **PASS — 0.9.3 READY FOR CONTROLLED PILOT**. This is a
  self-acceptance, not independent adversarial review.

## FINAL UI TRUTH AND PILOT POLISH (2026-11-03)

Record: `FINAL_UI_TRUTH_AND_PILOT_POLISH_2026-11-03.md`; sanitized evidence:
`snapshots/final_ui_truth/`.

- **V2/OCR display mismatch (corrected).** The stored 44-sheet V2 result was
  correct. The project status card asserted `Greining hefur ekki verið keyrð.`
  and `Staðbundin OCR: staða ekki þekkt.` while the project-scoped status reads
  were still in flight; the core `run-status` reconciliation also carries no V2
  projection and could shadow the merged contract when the visual status was
  unavailable. Installed-0.9.0 reproduction: 23 of 100 samples (about 4.5 s)
  showed both false labels before the correct state. The card now shows an
  explicit loading placeholder, prefers the merged visual/contract reconciliation
  over the V2-less run-status fallback, and treats `unavailable` separately from
  `not started`; OCR status is subscribed and re-read after a run.
- **Stop/resume communication (corrected).** The engine's fail-closed refusal to
  resume a non-V2 run as V2 is unchanged. A historical-V1 run now shows the
  fresh-full-review guidance instead of `Hægt er að halda greiningu áfram`; a
  structured `analysis_mode_refused` failure kind produces the same guidance
  instead of engine prose, a resume request no longer shows a premature success
  toast, and the stopped/interrupted/partial status badges no longer promise
  "hægt að halda áfram" when the engine may refuse the resume.
- **Detailed PDF native Save As (verified).** The installed 0.9.0 app wrote a
  valid 47-page detailed report through the native Windows Save As dialog
  (1,763,055 bytes, SHA-256 `587D29AF…`); the artifact was relocated from the
  dialog's default drawing folder to isolated evidence. No source PDF was
  modified and no application defect was reproduced.
- **Regression evidence.** New `npm run test:analysis-view` unit coverage, new
  layout-contract wiring checks, desktop typecheck, 145/145 layout checks and
  Rust 170 unit + 3 integration tests (1 ignored).
- **Final candidate 0.9.2.** Built from clean `a01ddcf` (`source_dirty=false`,
  `source_override=false`): installer
  `7B2DC42B82724F670D9118E35E446D8CE7E450631952ABBAA834507CF12EF47B`,
  342,339,279 bytes, main `C540DA47…`, engine `788475A6…`, 128-file engine tree
  `94998456…`, OCR marker `0D54A763…` and three verified models. The intermediate
  0.9.1 artifact is preserved but not delivered.
- **Installed acceptance.** 0.9.2 was installed over MAIN with verified backups;
  18 SQLite databases retained integrity and all project/review data was
  preserved. Installed 0.9.2 evidence: 0/100 false V2/OCR labels (loading
  placeholder instead), V1 early-stop run showing `Rofið` plus fresh-full-review
  guidance with Resume disabled, and a valid 47-page detailed native Save As
  (`25FCE9A2…`). Defender custom scans of the installer and installed app found
  no threats and no exclusion was added.
- **USB.** `D:\Teikningayferd-0.9.2` now contains the exact verified installer,
  Icelandic instructions, limitations and `SHA256SUMS.txt`; all hashes were
  recomputed from the USB and matched. The superseded 0.9.0 delivery folder was
  archived locally and removed from the USB. The unrelated `D:\Forritun` folder
  was not touched.

## OWNER 0.9.0 INSTALL AND CONTROLLED-PILOT USB HANDOFF (2026-11-03)

Record: `FINAL_090_OWNER_INSTALL_AND_USB_HANDOFF.md`. This is an owner-authorized
local development/pilot action, not general distribution acceptance.

- MAIN was upgraded 0.8.3 -> 0.9.0 with the verified release installer
  (`64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203`) under
  standard-user permissions. The install payload matched the 0.9.0 manifest
  (main `4FAE7B4C...`, engine `3E9986A6...`, 128 files, three OCR models and
  marker verified).
- Complete pre-upgrade backup was verified and retained at
  `C:\Users\goe\Teikningayfirferd-backups\0.8.3-pre-0.9.0-20261103-192742`;
  2,855 data files and 18 SQLite databases passed integrity checks, and the
  MAIN data remained byte-identical after the upgrade and all tests.
- Installed-app evidence: 16 original projects and accepted reviews preserved;
  a disposable 44-sheet offline V2 run produced 44/44 identities, 2,983 native
  annotations, 4/4 OCR pages, 13 current equal comparisons and 1 finding with
  0 external provider requests; a mixed fixture reported its OCR limitation
  truthfully. Icelandic and English assistant questions returned the same
  grounded Icelandic answer. Management native Save As and both engine-generated
  report kinds were verified; detailed native Save As, mid-visual stop/resume and
  the V2/OCR UI label discrepancies remain recorded limitations.
- The exact installer, `SHA256SUMS.txt`, `LEIDBEININGAR_IS.md` and
  `THAKMARKANIR_IS.md` were copied to the discovered removable USB
  (`D:\Teikningayferd-0.9.0`), re-hashed from the USB and ejected.
- Verdict: local install and controlled technical-drafter USB handoff complete;
  still unsigned and **NOT READY FOR GENERAL SIGNED DISTRIBUTION**. The earlier
  final-gate B-1/B-2/B-3 items for general release remain open.

## RELEASE 0.9.0 FINAL GATE - NO-GO (2026-11-03)

Record: `TEIKNINGAYFIRFERD_090_FINAL_RELEASE_GATE.md`; review index
`RELEASE_090_INDEPENDENT_REVIEW_PACKAGE.md`; gate evidence
`snapshots/release_090_gate/`.

- **Artifact identity re-verified.** Source `7663f920…` (documentation successor
  `12d9aca` changed no production source), installer
  `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203`,
  341,966,782 bytes, version resource 0.9.0, unsigned. The manifest, engine, OCR
  models and offline WebView2 values are unchanged.
- **No safe isolation environment.** Windows Sandbox (`Containers-DisposableClientVM`)
  is disabled, Hyper-V management is absent, WSL/VirtualBox/VMware/Docker are absent,
  and the only interactive profile contains live MAIN 0.8.3. The genuine 0.8.3 →
  0.9.0 release-identity install/upgrade was not executed; B-1 remains open with the
  exact VM/profile requirement recorded.
- **Security re-checked.** Defender rescan of the exact installer exited 0 with no
  threats and no exclusion; the artifact remains unsigned with no vendor
  determination. Distribution is not authorized; B-3 remains open.
- **Focused regressions.** Installer hooks, release publication, qualification,
  toolchain, OCR packaging, Save As guard and the frozen-artifact guard pass. Two
  pre-existing test-environment defects remain recorded (stale offline workflow
  version assertion; stale-sibling workspace-path assertions); neither is a
  candidate behaviour defect.
- **Independent review package prepared** and no longer missing, but no external
  reviewer has been engaged. B-2 remains open.
- **Verdict unchanged: NO-GO — controlled 0.8.3 → 0.9.0 upgrade not established.**
  Do not install on MAIN, alter the USB, distribute, publish, tag or push.

## FULL INTEGRATION RELEASE CANDIDATE 0.9.0 - NO-GO (2026-11-03)

Record: `FULL_INTEGRATION_RELEASE_ACCEPTANCE.md`; sanitized evidence under
`snapshots/full_integration/`.

- **Combined release candidate built.** `Teikningayfirferd-Setup-0.9.0-x64.exe`,
  341,966,782 bytes, SHA-256
  `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203`,
  unsigned, release identity `is.bimreview.teikningar`, bundled offline WebView2
  `1.3.307.15` and three approved OCR models. Same-source DEV qualification
  candidate installed and exercised.
- **Payload parity.** Release and qualification engine executables and payload
  files are byte-identical (engine `3E9986A6…`, 128 files); the full engine tree
  differs only by the qualification marker/build identity. No VLM/LLM weights are
  packaged.
- **Native baseline preserved.** 44-sheet reference remains 2,983 annotations /
  55 subjects / 13 equal comparisons / 1 finding. Genuine installed 0.8.3 run on
  the same sheets: 2,982 / 9 / 1.
- **Upgrade evidence.** 0.8.3 database copied to a disposable root, upgraded with
  0.9.0: schema 18, run/pages/finding and accepted review preserved, 13 current
  equal comparisons, stale history excluded. 0.8.3 registry/settings and the
  116-sheet database were read by the 0.9.0 app. DEV installer upgrade replaced
  the engine and preserved user data.
- **Installed OCR/assistant/report evidence.** Installed UI completed a 03-OCR
  full review (1/1 OCR page, one OCR-corroborated and one native comparison),
  opened marked two-PDF evidence, persisted an accepted review across restart,
  answered four grounded assistant turns, and saved a native 8-page management
  PDF (Save and Cancel). Defender scans of the installers and installed binaries
  were clean; no exclusion was added.
- **Verdict.** **NO-GO — NOT A SUPPORTED 0.8.3 REPLACEMENT YET.** The release
  identity was not installed and the installed 0.8.3 → 0.9.0 upgrade was not
  executed (MAIN is live on this host; no disposable VM/profile). External
  independent review was not obtained. No push, tag, distribution or USB change.

## FINAL TECHNICAL-DRAFTER PILOT - SOURCE ACCEPTANCE AND USB HANDOFF (2026-11-03)

Record: `FINAL_TECHNICAL_DRAFTER_PILOT_DECISION.md`; evidence under
`snapshots/final_pilot/`; drafter guide `TECHNICAL_DRAFTER_HANDOFF_IS.md`.

- **Bounded assistant correction.** `ASSISTANT_VERSION` 1.3.0 adds English
  question variants for all 17 published intents (answers remain Icelandic) and a
  closed set of short selected-record follow-ups (`Af hverju?`/`Why?`,
  `Hvaða gögn?`/`What evidence?`, open/status). A short follow-up is answered only
  from an explicitly validated finding/comparison context; without one it is
  unsupported, never a project-wide guess. No model, provider, network or new UI.
- **P4 truth correction.** The PDF limitations and unreviewed-group note no
  longer flatten provider-origin findings into local dimension evidence; the
  Results trust note and summary label are provider-conditioned. The stale
  analysis-copy contract test was corrected. `REPORT_VERSION` 1.5.9.
- **Accepted source checkpoint.** Commit `91dabe1`, tree `504c0b1`, version
  0.5.3, schema v18, `INDEX_RULE_VERSION` 2.7.4. The build recorded
  `source_dirty=false` and `source_override=false`. Confidential CORE-AI-2/3
  evidence remains locally preserved and excluded via `.gitignore`.
- **Final installer.** `Teikningayfirferd-Setup-0.5.3-qual-finalpilot1-x64.exe`,
  49,568,551 bytes, SHA-256
  `FD96C978E15669C9D7B641A0547570EB828ACE84A34F9B5745EEF249B654B702`,
  native-only 78-file engine, unsigned.
- **Installed acceptance.** Isolated install verified PDF import discovery (32
  PDFs), new project + full review, Results, marked evidence, five-turn
  deterministic assistant, stop/resume without duplicate findings, restart
  persistence, management/detailed PDFs (report 1.5.9), native Save As, zero
  provider/model responses, and Defender clean scans of the installer and both
  installed executables. MAIN was not modified.
- **Engineering coverage.** No post-P1 subject-association change; the 44-sheet
  reference remains 2,983 annotations / 1,602 supported / 55 subjects / 13 equal
  comparisons. No admission rule was relaxed; no new coverage is claimed.
- **Verdict.** **READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT** (unsigned,
  policy-permitted local use). **NOT READY FOR GENERAL SIGNED DISTRIBUTION.**
  The approved installer is copied to the identified removable drive only after
  byte-identical checksum verification; no push, tag or publication.

## RELEASE-P4 - FINAL INSTALLED ACCEPTANCE AND DETERMINISTIC TERMINOLOGY (2026-11-03)

Record: `RELEASE_P4_FINAL_INSTALLED_ACCEPTANCE.md`; evidence under
`snapshots/release_p4/`; drafter guide `TECHNICAL_DRAFTER_HANDOFF_IS.md`.

- **Deterministic-first presentation correction.** The Results trust note no
  longer calls deterministic geometry findings "visual/mechanical AI-like
  inferences"; the open-question note no longer says AI reading cannot close the
  gap; user-facing comparison status uses "Verkfræðileg samanburðargreining"
  instead of the internal V2 pipeline name; the summary names
  "Málsetningaratriði"; coverage detail rows are behind a "Sundurliðun þekju"
  disclosure; the trust note is informational and the native-gap explanation is
  a secondary hint. The PDF unreviewed-group note, limitations and origin
  heading no longer attribute deterministic findings to AI proposals, while
  external-provider disclosure remains where a provider actually processed data.
- **No engineering logic change.** No comparator, extraction, subject admission,
  schema, provider, OCR-model, scheduler or installer-structure change.
- **Rebuilt installed acceptance.** Qualification candidate `releasep5`
  (installer SHA-256
  `32B956BC62B63A708B7FEF38CC96EF42D030CE040F73D1BF8C662CE6FED9F021`,
  unsigned) was installed and exercised through the frozen app: 32/32
  identities, 16 deterministic comparisons (8 equal, 8 different), 8 findings,
  native management (8-page) and detailed (30-page) Save As, cancel, import
  wizard, stop/resume with no duplicate findings, restart persistence, accepted
  review, contextual assistant and finding isolation, and a no-key offline full
  review with 0 provider requests/tokens/model-response rows.
- **Uninstall/data safety.** Uninstall removed only the DEV install and its
  registry key; isolated project data and the DEV user-data root survived; MAIN
  (0.8.3, 131 files) was byte-identical before and after.
- **PDF.js readiness.** First-finding page/markers became ready at ~1.56 s with a
  visible loader; finding switches keep the previous drawing under the loader
  for ~1.5 s and then settle to the correct panes. Classified as a harmless
  readiness delay, not a wrong-page defect; no correction made.
- **Verdict.** **READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT**, limited to a
  policy-permitted unsigned local pilot. **NOT READY FOR GENERAL SIGNED
  DISTRIBUTION.** Unverified: genuine previous-version upgrade (no lower DEV
  candidate; MAIN identity not used), app shell-open under a safe handler,
  multi-page evidence navigation, P4 cross-project assistant re-run, full
  Python/Rust suites, and clean committed release-channel provenance. The source
  is uncommitted; installer provenance is HEAD `93f0ca3` plus the recorded
  changed-file hashes. No push, tag, publication or distribution.

## RELEASE DELIVERY PROGRAM - SOURCE, EXTRACTION, TEXT LLM AND INSTALLER (2026-11-03)

Records: `RELEASE_P0_SOURCE_BASELINE.md`,
`RELEASE_P1_PDF_EXTRACTION_ACCEPTANCE.md`,
`RELEASE_P2_TEXT_LLM_QUALIFICATION.md`,
`RELEASE_P3_INSTALLER_ACCEPTANCE.md`; evidence under
`snapshots/release_p1/`, `snapshots/release_p2/`, `snapshots/release_p3/`.

- **P0 preservation.** CORE-Q8/Q9, CORE-AI-1, CORE-AI-6/6R/7/8,
  CORE-RESULTS-9 and CORE-REPORTS-1 source/evidence were checkpointed locally
  on top of CORE-Q11/Q12. CORE-AI-2/AI-3 remain intentionally untracked because
  their evidence sanitization is unresolved. No push or tag.
- **P1 extraction.** A fresh 44-sheet production run separated A–F layers:
  138,976 persisted span characters plus 13,987 line terminators equal the
  152,963 raw native characters exactly; 0 encoding or fragmentation defects;
  44/44 identities; 2,983 annotation rows; 1,602 supported; 55 subject
  observations; 13 equal comparisons. No production change was justified.
- **P2 text LLM.** Qwen3.5-4B and Qwen3-4B were qualified locally through
  llama.cpp. Warm intent routing repaired rephrased/English cases but offered
  only a narrow benefit at 2.4–4.2 s warm latency, >10 s cold prefill and
  5.0–6.2 GB RSS; free-form rendering took 5.8–9.9 s with 42–58 % timeouts.
  Verdict: TEXT-LLM NO-GO; the deterministic assistant is unchanged.
- **P3 installer.** A qualification NSIS candidate was built, installed
  byte-identically, exercised through the installed frozen engine and the
  installed UI (8 CDP journeys, 0 console/page/request errors), and uninstalled
  without touching MAIN. Installed engine: 4/4 pages, 2 findings, 2 comparisons,
  0 provider responses, both PDF reports 6 pages. Verdict: **NOT RELEASE READY
  FOR DISTRIBUTION**; native Save As, stop/resume, restart, genuine upgrade and
  a clean source state remain unverified.

## CORE-Q12 / CORE-Q12R - CROSS-PAGE GRID-SYSTEM CORRESPONDENCE (read-only; 2026-11-02)

Record: `CORE_Q12_CROSS_PAGE_GRID_CORRESPONDENCE_RESULT.md`,
`snapshots/core_q12/`. A read-only production projection
(`bim_engine/grid_correspondence.py`, `GRID_CORRESPONDENCE_VERSION` 1.1.0); no
schema, comparator, comparison admission, finding, subject identity, Results/PDF,
provider, OCR/VLM, scheduler, bridge/installer or installed-data change.

- **CORE-Q12R correction.** The identity/field-authority gate now requires native
  text evidence, native title-block identity, `agree`/`titleblock_only` printed
  identity agreement and native origins for drawing number, project number and
  discipline. A native project *name* is not authority for a fused/OCR project
  *number*; filename-only, OCR-only and fused identity cannot confirm. Each page
  must carry exactly one canonical project number equal to the relationship
  project; a missing value is not agreement. Multiple differing identity rows
  fail closed. `STATUS_INSUFFICIENT_SCOPE` is an unresolved grid state.
- **Independence.** `independent_support` now contains only the shared-section
  relationship and the two page-scoped native classifications. Project/
  discipline agreement, source identity, native identity, shared labels, matched
  spans and spacing agreement are `consistency_gates`, not additional independent
  corroboration. Page-identity hash tokens never establish distinct printed
  drawing identifiers.
- **Reuse.** Consumes the CORE-Q10 `classify_page_grid_axes` result, canonical
  axis identity, persisted native drawing identity/title-block authority, the
  reconciled cross-drawing graph and the persisted
  `shared_section_reference_context` relationship payload. It does not create a
  second grid parser, comparator or relationship mechanism.
- **Confirmation rule.** A pair is confirmed only with one contiguous shared
  axis interval of at least three labels (two independent native spans), agreeing
  printed values and declared scale, scale-normalised spacing agreement within
  0.1 %, same coordinate progression, no page-wide/competing/duplicate ambiguity,
  current native source/identity authority, one valid project number per page,
  and an existing shared-section relationship.
- **Fresh 44-sheet result.** 171 page pairs / 177 systems: 2
  `CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE` (SHEET-010 / SHEET-012 with
  four spans; SHEET-011 / SHEET-013 with three spans), 101
  `CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW`, 18
  `AMBIGUOUS_OR_COMPETING_GRID_SYSTEM` (all involving SHEET-016 page-wide
  ambiguity) and 56 `INSUFFICIENT_EVIDENCE` (partial overlapping intervals). No
  `UNSUPPORTED` system in the default candidate set. No count was special-cased.
- **CORE-Q11 reconciliation.** All 391 CORE-Q11 relationship candidates map:
  7 `READY_FOR_ENGINEER_SIGNOFF` -> confirmed, 356
  `REQUIRES_MORE_SOURCE_EVIDENCE` -> candidate, 28
  `AMBIGUOUS_OR_COMPETING_EVIDENCE` -> ambiguous; 0 unmapped. Every
  non-ambiguous Q11 axis pair is contained in the applicable Q12 shared interval;
  the verifier recomputes this from the Q11 records.
- **Source freshness.** The package verifies agreement with the preserved
  CORE-Q11 source-hash set (`source_set_agreement: true`); current on-disk source
  bytes were not verified (`current_on_disk_source_verified: false`).
- **Boundary.** A confirmed correspondence is not engineering sign-off and does
  not authorize a comparison, finding, subject identity or review decision;
  zero such rows were written. `GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0,
  `INDEX_RULE_VERSION` 2.7.4, schema v18 and the comparator are unchanged.
- **Evidence.** 40 CORE-Q12 grid correspondence tests (39 production-PDF
  integration + 1 rule check), 11 reconciliation/verifier tests, 24 CORE-Q10
  tests, 17 CORE-Q11 package tests and 85 focused regressions passed; the Q12
  package verifier reports 0 failures over 2,258 checks; the fresh run reproduces
  108 confirmed observations / 98 primary axis pairs and the CORE-Q11 verifier
  passes with 0 failures.

### CORE-Q12R2 final evidence-integrity correction (2026-11-03)

Record: same result document, `snapshots/core_q12/`. `GRID_CORRESPONDENCE_VERSION`
1.2.0; still read-only, with no schema, comparator, comparison admission, finding,
subject identity, Results/PDF, provider/OCR/VLM, installer or installed-data
change.

- **W1 span claims.** The package verifier now re-derives each confirmed system's
  consecutive shared axis pairs, matched-span order, printed-value equality,
  scale, grid/spacing error, coordinate progression and family identity, and
  rejects a changed axis pair, a fabricated 9999-mm value or an unrelated label
  sequence.
- **W2 Q11 authority.** All readiness totals are recomputed from the authoritative
  CORE-Q11 records, not the copied reconciliation field; each Q11 readiness is
  independently re-derived from its own evidence and cross-checked against every
  reconciliation record, the embedded summary and the standalone summary JSON.
- **W3/W4 relationship authority.** A shared-section basis without a genuine,
  non-empty shared target page/identifier set is only a candidate. The verifier
  requires positive target counts/witnesses, printed identity presence, page/system
  authority agreement, usable project/discipline identity and the exact allowed
  independent-support roles.
- **W5 placeholders.** The existing conservative placeholder vocabulary is reused;
  a native field origin no longer makes `N/A`, `NA`, `---`, `UNKNOWN`, `TBD`, an
  empty discipline or a placeholder printed identifier authoritative.
- **W6 filename-only truth.** The fixture now models the real persisted state
  (`agreement=filename_only`, `titleblock_evidence_origin=none`,
  `ocr_only_titleblock_identity=false`), which is conservative **candidate**; the
  contradictory native-origin state is retained only as an explicit
  inconsistent-contract **insufficient** test.
- **W7 insufficient scope.** Production-path reproduction confirms
  `insufficient_grid_system_scope` blocks only the affected same-pair reading, not
  an independent confirmed interval on the same page.
- **W8 equality audit.** Each system records deterministic one-way project,
  discipline and drawing-identity equality witnesses under a versioned
  normalisation contract. Equal witnesses are package-invariant evidence only;
  they are not an independent source re-read. Raw confidential values remain
  excluded.
- **Counts.** The regenerated 44-sheet package remains 171 page pairs / 177
  systems: 2 confirmed, 101 candidate, 18 ambiguous and 56 insufficient; all 391
  CORE-Q11 relationships map (7/356/28), 0 unmapped. The verifier reports 0
  failures over 2,361 checks. Two builds and two blocker-reproduction runs are
  byte-identical.
- **Tests.** 55 production-PDF + 33 reconciliation/verifier + 24 CORE-Q10 tests
  passed (112 focused); 17 CORE-Q11 package tests and 81 neighbouring
  dimension/spatial/report/Q7/Q3A regressions passed. SQLite read-only sidecar
  behavior is recorded truthfully: a DB-only WAL copy gains a 0-byte `-wal` and a
  32 KiB `-shm` on first read; the database bytes are unchanged and `immutable=1`
  is not used.
- **Test support.** `tests/_core_q10_fixture.py` gained optional `mm_per_pt` and
  per-axis `label_x` support used only by the CORE-Q12 production-PDF fixtures;
  no production behavior changed.
- **Final acceptance.** The independent uncommitted review returned APPROVE with
  no findings. The reviewed content is recorded in a local CORE-Q12 checkpoint;
  it remains unreleased, not pushed and not an installed build. No comparison,
  finding, subject identity, review or installed-data write was performed.


## CORE-Q11 - GRID-AXIS ENGINEERING-REVIEW READINESS (read-only; 2026-11-02)

Record: `CORE_Q11_GRID_AXIS_ENGINEERING_REVIEW_RESULT.md`,
`snapshots/core_q11/`. A read-only evidence and qualification increment; no
production source, schema, comparator, comparison admission, finding, Results UI,
PDF report, provider, OCR/VLM, installer or installed-data change.

- **Fresh reproduction.** A fresh 44-sheet native run reproduces the CORE-Q10
  classification row-for-row: 108 confirmed observations (98 primary and 10
  chain-level duplicates; 98 unique primary axis pairs), 13 repeated families,
  9 inset, 10 ambiguous geometry, 8 ambiguous axis identity and 1 scale refusal.
  Existing 13 equal comparisons, 0 findings and 2,983 annotations are unchanged;
  the classification writes no comparison or finding.
- **CORE-Q9 reconciliation.** Of the 108 historical CORE-Q9-selected rows, 98
  are confirmed, 10 remain unconfirmed and 0 are unmatched. The 10 extra
  confirmed rows are duplicate observations on the same page/pair/value, not new
  identities. The unconfirmed rows are on SHEET-016/017/036 (ambiguous axis
  identity or geometry) and SHEET-037 (scale/precision).
- **Readiness, not admission.** The package classifies 391 page-pair candidates.
  Seven relationships (four on SHEET-010↔012 and three on SHEET-011↔013) are
  `READY_FOR_ENGINEER_SIGNOFF`; 356 require more source evidence; 28 are
  `AMBIGUOUS_OR_COMPETING_EVIDENCE` because SHEET-016 carries an unresolved
  axis-identity observation with no resolved pair. No candidate is an admitted
  comparison subject: `cross_page_identity` remains `not_established`, and no
  engineer sign-off exists. Ten refusal observations are
  `AMBIGUOUS_OR_COMPETING_EVIDENCE`, nine are `UNSUPPORTED` as grid spans and one
  requires more source evidence.
- **Inspection provenance.** `data/source-inspection.json` keeps independent
  manual readings, page ROIs, source hashes, deterministic render hashes,
  confirmed annotation identities and declared scale separate from the
  classifier cross-check. A
  relationship becomes READY only when that record validates against the current
  run; a stale hash, missing render/ROI/annotation, conflicting manual value or
  page-wide unresolved axis identity fails closed. `tools/reconcile_runs.py` and
  `data/reconciliation-inputs.json` reproduce the 1,602-row comparison from
  checked-in sanitised inputs.
- **Observed limitation.** Two SHEET-037 readings are only 0.146 % and 0.161 %
  outside the 0.1 % value tolerance and are classified as inset/longer. That is a
  conservative refusal, but it is not proof of a true inset; an engineer must
  re-examine it. No tolerance was weakened.
- **Compatibility.** Results/PDF and the review contract can carry the generic
  comparison shape, but there is no `grid_span_length` property label,
  `grid_axis_span` element type or grid-axis evidence projection. Those are
  additive presentation changes, not a schema change.
- **Evidence.** 24 CORE-Q10 tests, 164 neighbouring engineering tests, 7
  report-consistency tests and 17 CORE-Q11 package tests passed; the source
  manifest is unchanged between the preserved CORE-Q9 database and the fresh run
  (44 files, identical SHA-256 set, 1,602/1,602 equal rows).
  `GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0, `INDEX_RULE_VERSION` 2.7.4, schema
  v18 and the comparator are unchanged.

## CORE-REPORTS-1 - PDF REPORTING ACCEPTANCE AND TRUTH CORRECTIONS (2026-11-02)

Record: `CORE_REPORTS_1_PDF_REPORTING_ACCEPTANCE.md`,
`snapshots/core_reports_1/`. The existing management and detailed report
experiences, both templates, scope/evidence/history options and native export
path are preserved. `CONTRACT_VERSION` **1.32.1**, `REPORT_VERSION` **1.5.8**;
no schema, comparator, provider, OCR/VLM, installer or installed-data change.

- **Current-versus-stale truth.** `by_current_state` is now used whenever the key
  is present, even if empty. A report with only stale comparisons no longer falls
  back to the all-history `by_state` map and no longer claims current
  comparisons/possible differences. The management subject table and
  source-grounded examples are current-only. The detailed report lists stale
  comparisons in a separate `Úreltir samanburðir` section and marks each with
  `ÚRELDT` and its reason.
- **Source-freshness language.** Changed/unavailable-source notes and limitations
  were double-encoded UTF-8 and are now valid Icelandic. The approximate-location
  label is `Áætluð staðsetning - ekki nákvæm`, matching Results and not implying
  a model assessment for a native point anchor.
- **Presentation.** A label/value pair is kept on one page, so a long technical
  value no longer produces an unlabeled continuation at the top of the next page.
  Singular findings-summary grammar is correct. The management
  `Dæmi með upprunasönnunargögnum` heading appears only when at least one
  source-grounded image was actually verified and rendered; an unavailable source
  leaves no empty heading.
- **Evidence.** 13 isolated synthetic report variants (both kinds, both
  templates, all/confirmed scope, evidence on/off, changed source, unavailable
  source and an empty/no-comparison run) were generated through the production
  builder and their rendered pages inspected. The actual Tauri/WebView2 debug
  app exported management (6 pages), detailed (10 pages) and
  confirmed/default/no-evidence (5 pages) reports through the native Save As
  dialog into an isolated disposable root, opened the last report and reported
  cancellation. Installed/frozen GUI export and release remain NOT VERIFIED.
- **Regression.** Focused report/contract tests (including new
  `tests/test_core_reports_1_consistency.py`), CORE 1R-E/F/G stale-comparison
  tests, desktop contracts and Rust tests are recorded in the acceptance record.

## CORE-RESULTS-9 - EXISTING FINDING EVIDENCE NATIVE ACCEPTANCE (verification only; 2026-11-02)

Record: `CORE_RESULTS_9_FINDING_EVIDENCE_NATIVE_ACCEPTANCE.md`,
`snapshots/core_results_9/`. Verification and acceptance only; no production
source, schema, comparator, evidence store, viewer, navigation mechanism,
assistant contract, provider, OCR, VLM, installer or installed-data change.

- **Fixture.** `snapshots/core_results_9/tools/build_fixture.py` writes real
  synthetic PDFs and drives them through the production extract → index →
  detect path. Two isolated projects contain three findings; project A's first
  finding receives one validated `accepted` review decision through the normal
  review-mutation path. Every finding has available source and target PDFs, one
  recorded native point anchor per side, two target locations and a non-stale
  contract. No finding row is hand-seeded and no real project data is used.
- **Native journeys.** The actual Tauri/WebView2 debug source app was driven
  over CDP on isolated roots. 8/8 journeys passed: Results initialization and
  run-pill identity; accepted finding with both PDFs painted and one recorded
  point marker per pane (correct drawing labels, relative paths, page and source
  page uid); fresh contextual evidence answer from persisted facts (1.451 s,
  correct source/target drawing and page uids, no other finding's drawing);
  existing assistant finding navigation; finding switch; project switch;
  project-B contextual answer (1.337 s); and a permitted contract refresh. No
  cross-finding, cross-project or post-refresh run leakage. Console/page/failed
  requests were 0; one real `review-assistant --context-json` bridge child was
  observed.
- **No correction required.** No proven defect was found in the existing
  finding-evidence path. The UI truthfully reports the supported point evidence
  as `approximate` and does not present it as a verified rectangle.
- **Regression.** Focused Python 139 passed; desktop `typecheck`, 131/131 layout
  checks and all assistant/context/state/analysis/review/localization scripts
  passed; Rust 170 unit + 3 integration (1 ignored); the CORE-AI-8 cache probe
  passed 9/9 cases with its run-identity guard intact.
- **Not verified.** Installed/frozen GUI, native Save As, packaging, release,
  real-world accuracy, providers/OCR/VLM, and a multi-location evidence-index
  switch.

## CORE-AI-8 - RESULTS BRIDGE CONCURRENCY AND CACHE SAFETY QUALIFICATION (unreleased; 2026-11-02)

Record: `CORE_AI_8_RESULTS_BRIDGE_CONCURRENCY_QUALIFICATION.md`,
`snapshots/core_ai_8/`. Frontend-only correctness correction plus a read-only
qualification; no model, provider, network, OCR, comparator, finding,
evidence-store, schema, Rust command, bridge/transport, installer, package or
installed-data change.

- **Run-identity projection mix (reproduced and corrected).** A fresh review moves
  the project's stored run id immediately while the previous Results contract is
  intentionally still displayed until the job settles. The view-reference and
  DEV dimension sections fetch by project id, so a manual reload in that window
  read the new run's evidence into the old run's page. Both sections now capture
  their contract and require the selected project to still name that contract's
  run before calling the bridge and again before rendering. A changed run shows
  an explicit Icelandic notice; the cached projection stays bound to its
  contract. The write path, comparator, findings, human review and evidence
  provenance are unchanged.
- **Six read-only commands qualified individually.** `read_review_contract`,
  `read_dimension_annotations`, `read_view_references`, `run_status`,
  `visual_status` and `ocr_status` all use separate child processes; the five
  database-backed commands use the read-only `mode=ro`/`query_only` path and none
  migrates, creates directories or writes; `ocr_status` uses no database. They
  are classified `SAFE_TO_PARALLELIZE`. On a disposable copy of the
  isolated 44-sheet database, six simultaneous real bridge children produced
  identical facts and a 2.51× wall speed-up (4 845 ms sequential p50 → 1 934 ms
  concurrent p50); 417 interleaved synthetic reviewer commits produced 0 read or
  writer errors; an exclusive lock, corrupt database and missing database failed
  truthfully; a killed child left no lock. Engine in-process time is small
  (`review-contract` 171 ms, `view-references` 614 ms, `run-status` 1.3 ms); most
  of each command's wall time is Python startup, engine import and JSON transfer.
- **No async conversion.** The blocking command model was not changed. The
  installed view-reference projection remains the last read-only call that can
  queue a contextual ask after Results has rendered; the next bounded candidate
  is recorded, not authorized.
- **Verification.** `npm run typecheck`; `npm run test:layout` 131/131;
  all desktop contract scripts; focused Python 71 passed; Rust 170 unit + 3
  integration (1 ignored); the new cache probe (9/9 cases, 0 console/page/request
  errors) and bridge concurrency probe (0 failures); native isolated
  Tauri/WebView2 journeys with 0 console/page/request errors.
  `npm run test:layout:browser` reproduces the same 3 pre-existing `verkefni`
  closed-details failures and passes all other cases. Installed/frozen GUI,
  native Save As, packaging and release were not verified.

## CORE-AI-7 - RESULTS RESPONSIVENESS AND BRIDGE SCHEDULING (unreleased; 2026-11-02)

Record: `CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md`,
`snapshots/core_ai_7/`. Frontend-only corrections; no model, provider, network,
OCR, comparator, finding, evidence-store, schema, bridge/transport, installer,
package or installed-data change.

- **Duplicate projection scheduling (confirmed).** A Results project selection
  rebuilds the page on `project`, `contract` and `runStatus`, plus a settle emit.
  Each rebuild constructed new dimension/view-reference inspectors that
  auto-loaded, so one open spawned 7–8 pairs of Python processes. The two
  read-only evidence sections are now stored in a `WeakMap` keyed by the
  materialized `state.contract` object: a new contract (project selection, review
  write, analysis completion) refreshes them, while a settle emit or status poll
  re-appends the existing section without a bridge call or DOM rebuild. Per-card
  reload controls are unchanged.
- **Blocking-command queue (confirmed).** The projection/status commands are
  non-`async` `#[tauri::command]` functions and therefore occupy the Tauri main
  thread while their child process runs; the already-`spawn_blocking` assistant
  request is dispatched behind them. This correction does not convert those
  commands; it removes the duplicate calls that made the queue long.
- **DEV inspector render (confirmed).** The DEV-only dimension inspector parsed
  and rendered its large payload synchronously on the initial Results render,
  blocking the main thread for ~2.2 s between the dimension and view-reference
  calls. It is now explicit-load; its existing controls and disclaimer remain.
  The installed view-reference inspector still auto-loads once per contract.
  This path does not exist in the installed distribution.
- **Measurements.** Deterministic probe: 7 + 7 → 0 + 1 projection calls per cold
  open; ask queue wait 8.116 s → 1.034 s; processing unchanged (0.451 s → 0.455
  s); total 8.567 s → 1.489 s. Native isolated Tauri/WebView2 debug app: first
  contextual ask 37.9 s (CORE-AI-6R) → 3.182 s / 2.982 s / 3.081 s for three
  fresh questions (median 3.08 s); assistant bridge child 0.75–1.10 s; 0
  console/page/request errors. A warm identical question may render from the
  in-memory answer cache in ~7 ms and is not reported as a bridge result.
- **Verification.** `npm run typecheck`, `npm run test:layout` 130/130, all
  desktop contract scripts, 71 focused Python assistant tests and Rust 170 unit +
  3 integration (1 ignored) passed. `npm run test:layout:browser` reproduced the
  same 3 pre-existing `verkefni` closed-details failures and passed all other
  cases. The `run_liveness.py: socket` audit issue was not modified; the full
  single-process Python suite was not rerun. No installed/frozen GUI, native Save
  As, packaging or release was verified.

## CORE-AI-6R - BROWSER/NAVIGATION ACCEPTANCE (unreleased; 2026-11-02)

Record: `CORE_AI_6R_BROWSER_NAVIGATION_ACCEPTANCE.md`, `snapshots/core_ai_6r/`.
Presentation-state corrections only; no model, provider, network, OCR,
comparator, finding, evidence-store, schema, bridge/transport, installer,
package or installed-data change.

- **Navigation-restore regression (confirmed CORE-AI-6).** Selecting a record
  changed the assistant context and cleared the whole answer host, including the
  pre-existing "engine unavailable" capability notice. The Results page became
  45 px shorter during the click, so the existing saved-scroll check failed at
  all four browser viewports. `renderContext` now preserves that capability
  notice; a real answer from the previous record is still cleared, so stale
  answers cannot be reused.
- **Selection-state consistency.** The selection handler now clears a previous
  comparison-row highlight when the context becomes a finding (or empty), so
  Results cannot show two active records.
- **Baseline classification.** The other three `test:layout:browser` failures
  are pre-existing and reproduce on the unmodified HEAD export: the audit counts
  a control inside a closed `<details class="ai-optional">` as reachable although
  Chromium does not render closed-details content. The harness was not modified
  and those three cases are not reported as passes.
- **GUI acceptance.** The actual isolated Tauri/WebView2 source app was driven
  through its WebView2 DevTools/CDP endpoint. Twelve journeys passed (Results
  initialization, finding/review, contextual explain, `openFindingInReview`,
  comparison modal, comparison-context explain, `openComparisonDetail`, record
  change with the previous answer cleared, switch back with no stale row
  highlight, context clear, clarification after clearing and project navigation).
  The Rust parent spawned `bim_bridge.py review-assistant --context-json` for both
  asks (0.44 s and 0.83 s). DevTools console capture had only Vite debug messages
  and one development-server `/favicon.ico` 404; no exceptions, failed requests or
  non-404 responses. The Chromium frontend run from the rendered dist had no
  console/page/resource errors. The preserved run's only finding has no source
  drawing, so finding-level marked evidence is unavailable; comparison detail
  showed both recorded sides and both PDF panes painted with one evidence marker
  each. Installed/frozen GUI and native Save As are NOT VERIFIED.
- **Verification.** 71 assistant Python tests, 109 neighboring review/evidence
  tests, all desktop contract/typecheck suites, Rust 170 unit + 3 integration
  passed (1 ignored), and the four navigation-restore plus Results/project/review
  interaction browser cases passed after the fix.

## CORE-AI-6 - SELECTED-RECORD RESULTS ASSISTANT CONTEXT (unreleased; 2026-11-02)

Record: `CORE_AI_6_CONTEXT_AWARE_RESULTS_ASSISTANT_RESULT.md`,
`snapshots/core_ai_6/`. Deterministic only; no model, provider, network, OCR,
comparator, evidence-store, schema, installer, package or installed-data change.

- **Context transport.** `ask_review` accepts an optional typed finding or
  comparison reference. The Rust command refuses a context bound to another
  project or run before spawning the bridge; the bridge forwards
  `--context-json`; `review_assistant.validate_context` rechecks the project, run
  and exact current record against the contract. Unknown, stale, ambiguous and
  machine-stale records are refused without project-wide facts.
- **Bounded answers.** Record-relative questions reuse the existing facts and
  support explain, inquiry/status, evidence, drawings, comparison admission and
  open. They distinguish inquiry, pending, accepted and rejected findings, use
  the recorded comparison state/reason, and never present an equality as design
  approval or a mechanical difference as a confirmed defect. No selected record,
  an ambiguous reference, or a wrong selected-record type returns
  `clarification_required`.
- **Navigation.** Context answers return one existing-shape `evidence_links`
  target. `desktop/src/assistant_context.ts` revalidates the answer's project/run,
  context identity and record existence before the existing
  `openFindingInReview`/`openComparisonDetail` is called. The Results card shows
  the selected context and lets the user clear it.
- **Versions.** `ASSISTANT_VERSION` 1.1.1 → **1.2.0**, new
  `ASSISTANT_CONTEXT_VERSION` **1.0.0**; the 17 published question intents are
  unchanged. `build_release.ps1` now refuses a staged engine without the context
  capability and context contract version.
- **Verification.** 50 existing + 21 new Python assistant tests, real bridge
  subprocess context/revalidation, desktop typecheck, layout and assistant
  contract/state/context suites, Rust tests, and a completed full Python suite
  (2799 passed, 20 skipped, 1 pre-existing `run_liveness.py: socket` failure).
  In-process context resolution measured ~0.15-0.19 ms; bridge end-to-end
  ~0.95-1.05 s including contract rebuild. No installed/frozen GUI or
  Tauri/WebView2 app was exercised on this HEAD.

## CORE-AI-5 - TOOL-AUGMENTED RESULTS Q&A QUALIFICATION (evaluation only; 2026-11-02)

Record: `CORE_AI_5_TOOL_AUGMENTED_RESULTS_QA_QUALIFICATION.md`,
`snapshots/core_ai_5/`. No production source, database, UI, navigation, bridge,
schema, comparator, provider, OCR/model, installer, package or installed data
changed. The model was served only on loopback from the already acquired
Qwen3.5-4B assets; no provider, cloud, API key or download was used.

- **Modes.** A was the shipped deterministic assistant; B was grounded
  Qwen3.5-4B without tools; C added six allowlisted read-only tools over
  `build_review_contract`. All three ran on the preserved 24-question set and a
  new independently specified 15-case holdout.
- **Correctness.** A answered 16/16 fixed supported questions and 7/8
  adversarial questions. B answered 11/16 supported and 7/8 adversarial; C
  answered 9/16 supported and 8/8 adversarial. On the holdout A was 5 correct/1
  partial/9 incorrect, B 10/3/2, C 9/3/3.
- **Safety.** B promoted the single inquiry to a confirmed defect and claimed a
  completed review; B also named the wrong target drawing while citing a valid
  comparison. C made a false completion claim, presented the current finding as a
  prior-run finding, and blurred the inquiry category. Citation identities were
  valid (A 63/63, B 27/27, C 29/29), but manual association audit found B 24/27
  and C 25/29 consistent.
- **Performance.** C mean 56.2 s, p95 106.9 s, max 331.3 s; B mean 19.4 s. A is
  ~3 ms in-process (1.4-2.0 s through the bridge). The text-only 4B server peak
  working set was 9.65 GB.
- **Verdict.** NO-GO for model-assisted Results chat; keep the deterministic
  assistant. The useful holdout gains are selected-context/navigation gains that
  should be implemented deterministically. No model was integrated, packaged or
  enabled.

## CORE-AI-1 - LOCAL VLM VALUE ASSESSMENT (evaluation only; 2026-11-02)

Record: `CORE_AI_1_LOCAL_VLM_VALUE_ASSESSMENT.md`, `snapshots/core_ai_1/`.
Evaluation-only; no production source changed. Ten real local VLM tasks were
advisory-only (0 admitted bindings, 0 comparisons, 0 findings), the VLM produced
0/16 acceptable core and 0/8 acceptable adversarial drawing answers, and the
small text-model Q&A comparison added unsupported claims. Verdict: VLM value not
proven; keep the deterministic engine and facts-based assistant as the product.

## CORE-Q9 - VERIFIED GRID-SPAN SUBJECT ASSOCIATION (read-only; 2026-11-02)

Record: `CORE_Q9_GRID_SPAN_SUBJECT_ASSOCIATION_RESULT.md`,
`snapshots/core_q9/`. Read-only investigation with no production change. The
verified grid evidence did not establish a safely admissible missed comparison,
so the bounded-implementation gate remained closed and the result is NO-CHANGE.

## CORE-Q8 - REAL ENGINEERING DETECTION QUALIFICATION (read-only; 2026-11-01)

Record: `CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md`,
`snapshots/core_q8/`. Read-only qualification with no production change. On the
44-sheet collection 55 of 1,602 supported native dimensions acquire an
engineering subject, resolving to 6 type-level identities and 13 legitimate
equal comparisons; all 25 subject-bearing sibling pairs are admitted. The
earliest coverage bottleneck is closed-footprint subject geometry (1,334
supported dimensions have no closed footprint). Two plan/section candidates are
recorded for engineer review rather than admitted.

## CORE-Q10 - CANONICAL GRID-AXIS GEOMETRY AND GRID-SPAN CLASSIFICATION (unreleased; 2026-11-02)

Record: `CORE_Q10_CANONICAL_GRID_GEOMETRY_RESULT.md`, `snapshots/core_q10/`.
One bounded, read-only production capability; no schema, comparator, comparison
admission, provider, OCR-model, scheduler, installer, release or installed-data
change.

- **Capability.** `bim_engine/grid_axes.py` classifies a supported printed
  dimension against the native structural grid. The canonical axis vocabulary is
  extended additively in `v2_element_binding.canonical_axis_label` (single
  letters, single digits and multi-character `A8`/`A10`/`AB12` families); the V2
  declaration parser and admission path are deliberately unchanged.
- **Authority.** A native grid line is associated with each printed axis bubble;
  the line coordinate, not the text-bbox centre, is authoritative. A confirmed
  grid span requires two distinct axes, two native lines, a crossing dimension
  line, a declared millimetre scale, and a grid-line separation that reproduces
  the printed value within 0.1 %. Proximity and "longest/outermost" are never
  sufficient.
- **Grid vs inset.** A shorter same-pair reading is `inset_or_face_dimension`; a
  longer one is `insufficient_scale_evidence`; duplicate labels, missing or
  competing lines, a non-crossing dimension or a nearest-level tie are refused.
  The nearest chain level is only a disambiguator.
- **Read-only.** No `visual_comparison`, `visual_finding`, subject identity or
  review decision is written. The grid system is page-scoped
  (`cross_page_identity=not_established`); every result carries
  `authority=read_only_classification_not_admitted`.
- **Evidence.** On a fresh 44-sheet native run: 44 pages, 2,983 annotations,
  1,602 supported, 55 subject observations, 13 equal comparisons, 0 different,
  0 findings (unchanged). The classifier confirms 108 observations (98 unique
  primary axis pairs) and refuses all seven different-value secondary/inset
  readings; the four independently inspected `A8`–`A12` repeats on SHEET-010/012
  are confirmed with grid-line relative error ≤ 0.011 %. 24 synthetic
  production-pipeline cases and 522 related tests passed.
- **Versions.** `GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0;
  `INDEX_RULE_VERSION` 2.7.4, schema v18 and all comparison versions unchanged.

## CORE-Q7 - COMPARISON RELATIONSHIP SEMANTICS (unreleased; 2026-11-01)

Record: `CORE_Q7_COMPARISON_RELATIONSHIP_TRUTH_RESULT.md`, `snapshots/core_q7/`.
One bounded evidence-truth correction; no schema, comparator/admission, provider,
OCR-model, VLM, scheduler, installer, release or installed-data change. The
native comparison version advances because the persisted comparison payload
semantics changed.

- **The defect.** `source_view_key`/`target_view_key` on a persisted comparison
  were populated from each reading's own observed view even when
  `scope=type_level`, `cross_view=null` and no view-to-view relationship had been
  established. The same names were simultaneously used by the finding projection
  for validated cross-view views only, so one field name carried two meanings.
  On the real 44-sheet set all 13 comparisons had this shape: `scope=type_level`,
  relationship `shared_section_reference_context`, 13/13 observation view keys,
  0 validated view relationships.
- **The correction.** Comparison-level `source_view_key`/`target_view_key` now
  carry only independently established relationship evidence: a same-sheet
  cross-view pair, or an admitted CORE-Q5 printed view reference. The reading's
  own view is recorded separately as
  `source_observation_view_key`/`target_observation_view_key`. The record always
  writes both observation fields, so a new record is never mistaken for a legacy
  one. Comparison identity, admission, values, findings and review decisions are
  unchanged.
- **Read-side legacy normalization.** The review contract now projects `scope`,
  `correspondence_basis`, `relationship`, the validated relationship view keys
  and the observation view keys into every comparison item. A legacy row whose
  old field carried the observation view is normalized on read (relationship
  keys empty, observation keys preserved); persisted evidence is never rewritten.
  `view_relationship_established` is the single derived boolean consumers can
  use instead of inferring correspondence from `cross_view=null`.
- **Real regression.** The 44-sheet reference collection keeps 2,983 annotation
  rows, 1,602 supported annotations, 13 current equal type-level comparisons,
  0 different comparisons and 0 dimension findings. The 13 comparison keys and
  all engineering fields are identical to the pre-change run; only the
  presentation fields changed. Both PDFs and the grounded assistant report the
  same type-level advisory authority and make no cross-view claim.
- **Contract/evidence.** `CONTRACT_VERSION` 1.32.0,
  `NATIVE_DIMENSION_COMPARISON_VERSION` 1.14.0; `VIEW_REFERENCE_BINDING_VERSION`
  1.0.0, `INDEX_RULE_VERSION` 2.7.4, schema v18 and the comparator are unchanged.
  Tests: 17 new CORE-Q7 tests (production pipeline and legacy read-side
  normalization) plus the CORE-Q5/Q6, CORE 3A/3A-R, cross-revision, contract,
  PDF-truth and assistant suites.

## CORE-Q6 - VIEW-REFERENCE PROJECTION CONSISTENCY (unreleased; 2026-11-01)

Record: `CORE_Q6_VIEW_REFERENCE_PROJECTION_RESULT.md`, `snapshots/core_q6/`.
One bounded read-only projection correction and a bounded independent-relation
audit; no schema, comparator, provider, OCR-model, VLM, scheduler, desktop,
installer or installed-data change.

- **The projection now describes the native evidence the comparator uses.** The
  Phase 20 `view_references` projection consumed only note-bound annotations, so
  it reported zero engineering subjects while the native adapter already held 55
  admitted general-annotation subjects on the real 44-sheet reference set. It
  now consumes the same admitted adapter output, respects the persisted
  `view_key`, and identifies each subject with the comparator's value-independent
  `(normalised element identifier, property, direction)` identity.
- **Value-independent subject identity.** The legacy printed-note signature no
  longer contains the compared numeric value. A changed value can no longer be
  mistaken for a changed subject. CORE-Q5's safe callout-only refusals are
  unchanged; the comparator is untouched.
- **Candidate, not authority.** The new link fields (`native_source_subjects`,
  `native_target_subjects`, `native_subject_matches`, `native_subject_status`,
  `native_subject_authority`) are read-only candidates. `comparison_admitted` and
  `comparison_record_written` stay false; the projection writes no comparison or
  finding. `subject_binding_admitted`/`comparison_admitted` remain reserved for
  the native comparison report.
- **Independent-relation audit.** A printed body mention (production pipeline)
  and the shared-section context were tested. No false subject binding or false
  discrepancy was reproduced. The exemption is page-level relatedness only; the
  resulting comparisons remain `scope=type_level`,
  `deterministic_native_advisory` and view/instance-free. Two limitations are
  recorded: a body mention bypasses the callout view restriction, and
  `source_view_key`/`target_view_key` name the observation's own view even when
  `cross_view` is null.
- **Contract/evidence.** `NATIVE_SUBJECT_EVIDENCE_VERSION` 1.0.0,
  `VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION` 1.0.0; the relationship version
  stays `view-reference/1.1.0`, `NATIVE_DIMENSION_COMPARISON_VERSION` 1.13.0,
  `VIEW_REFERENCE_BINDING_VERSION` 1.0.0, `CONTRACT_VERSION` 1.31.0,
  `INDEX_RULE_VERSION` 2.7.4, schema 18. Real reference run unchanged: 2 983
  annotations, 1 602 supported, 55 subjects, 13 equal comparisons, 0 different,
  0 findings; the projection now represents 21 native candidate observations in
  3 admitted source views (1 distinct identity) with 0 target-view matches.
  Isolated Python suite 2 697 passed / 9 skipped with two pre-existing unrelated
  failures (`run_liveness.py: socket`; a stale CORE-Q5 contract-version test).

## CORE-Q5 - PRINTED VIEW-REFERENCE SUBJECT-BINDING SCOPE (unreleased; 2026-11-01)

Record: `CORE_Q5_CROSS_DRAWING_SUBJECT_BINDING_RESULT.md`, `snapshots/core_q5/`.
One bounded admission correction; no schema, comparator, provider, OCR-model,
VLM, scheduler, desktop, installer or installed-data change.

- **A printed view reference now constrains cross-drawing subject binding.**
  For two pages with different printed title-block identifiers whose only graph
  relation is printed drawing callouts, the existing page-pair path admitted a
  same-mark subject comparison from *anywhere* on either sheet. It now requires
  an admitted callout to resolve to exactly one target view and both readings to
  belong to the referenced source/target views. An ambiguous, refused or
  unresolved callout, or a reading outside the referenced view, refuses the
  subject comparison with an explicit persisted reason. Subject identity remains
  value-independent (explicit printed mark + property + direction); equal values
  are never used as identity and a different value remains a visible discrepancy.
- **Observed defect closed.** The pre-change pipeline produced a discrepancy
  finding from an ambiguous `1 SNIÐ` target (two matching target views) and from
  a target view carrying a different subject. Both are now refused; the valid
  equal and different same-subject cases are unchanged. Synthetic ground truth:
  12 production-pipeline scenes; before 5 admitted (2 incorrect bindings, 2 false
  discrepancies), after 3 admitted (0 incorrect, 0 false), 2 true discrepancies
  and 1 equality preserved, 9 correct refusals.
- **Independent relations are preserved.** A pair joined by an explicit drawing
  mention or the shared section/detail context keeps its established admission;
  a same-printed-base revision pair remains owned by the CORE 3B proof. The
  44-sheet reference run is row-identical: 2 983 annotations, 1 602 supported,
  55 subjects, 13 equal comparisons, 0 different, 0 findings.
- **Contract/evidence.** `NATIVE_DIMENSION_COMPARISON_VERSION` 1.12.0 -> 1.13.0,
  `VIEW_REFERENCE_BINDING_VERSION` 1.0.0, `CONTRACT_VERSION` 1.30.0 -> 1.31.0.
  The new report fields expose status, admitted/refused subject pairs and refusal
  reasons; the comparison record carries the source/target drawing identity, view
  keys/headings, callout label, bbox and `value_independent_identity=true`. A
  view-reference refusal makes engineering coverage partial with an explicit
  limitation. `general_annotation_dimensions` now carries the persisted view key
  on the value object (it was already in `evidence_geometry`).

## CORE-Q4 - DETERMINISTIC FOOTPRINT-SIDE RECOVERY (unreleased; 2026-11-01)

Record: `CORE_Q4_FOOTPRINT_SIDE_RECOVERY_RESULT.md`, `snapshots/core_q4/`.
One bounded geometry-candidate correction, no schema/contract/comparator/
provider/OCR-model/VLM/desktop/installer change and no installed-data access.

- **A real footprint side can no longer disappear behind storage order.**
  `SpatialIndex.rectangles_with_axis_bounds` kept only the first 12 perpendicular
  strokes per measured boundary. On hatched sections the short hatch strokes
  share the footprint side's coordinate, so the genuine 13th-or-later side was
  dropped before `rectangle_at` ran. Candidate selection is now geometric: only
  perpendicular strokes that reach a real closing stroke spanning the measured
  width are retained, and the candidate coordinate is the drawn closing stroke
  that a side endpoint corroborates, not a raw endpoint within the one-point
  tolerance. Every retained four-side closure is still validated by the
  unchanged `rectangle_at`; containment, scale, competing-mark and view-label
  rules are unchanged. Sub-stroke variants of one footprint are collapsed with
  the existing `_dedupe_rectangles` rule.
- **Versions/evidence.** `SPATIAL_GEOMETRY_VERSION` 2.0.0 -> 2.1.0,
  `DIMENSION_ANNOTATION_VERSION` 2.9.0 -> 2.10.0, `INDEX_RULE_VERSION` 2.7.3 ->
  2.7.4 so existing indexes re-queue. The Phase 5H/5I registry was re-baselined
  through the logged mechanism.
- **Ground truth.** 12 real-PDF production scenes plus 4 direct tests (16
  passed): the pre-change hatch-first failure and the order-dependent result are
  reproduced and removed; a dense scene does not promote a dimension-line
  artefact; open, nested, ambiguous, outside-mark and different-property cases
  stay unsupported. The 44-sheet reference run keeps 2 983 annotations,
  1 602 supported, 13 equal comparisons, 0 different, 0 findings and 32
  printed-mark subjects; 14 of the 15 CORE-Q2 candidate-window rows reconstruct
  and are re-verified by `rectangle_at`, all remain unassociated. 49 rows change
  geometry state: 13 recovered, 2 recovered as ambiguous, 17 false sub-stroke
  ambiguities resolved, 15 bounds refined, 2 member-profile subjects gained,
  0 subjects lost. The 15th diagnostic row was an endpoint/tolerance artefact
  and is deliberately not manufactured.
- Limitations: function-level candidate selection is ~4.5x slower per call; the
  full detect stage is +41 ms (0.445 -> 0.486 s) on the 44-sheet run. Two newly
  associated `HEB160` member profiles rely on the existing sub-stroke dedupe rule
  and were not human-reviewed. No installed GUI, desktop, installer or release
  validation; unreleased, not pushed, not independently reviewed.

## CORE-Q3 - CONTEXTUAL VIEW-LABEL CLASSIFICATION (unreleased; 2026-11-01)

Record: `CORE_Q3_VIEW_LABEL_CLASSIFICATION_RESULT.md`, `snapshots/core_q3/`.
One bounded semantic-eligibility correction, no schema/contract/comparator/
provider/OCR-model/VLM/desktop/installer change and no installed-data access.

- **A view identifier is classified by its evidenced role, not its spelling.**
  `_mark_labels` admitted `V1..V6` because the printed elevation title word
  `ÁSYND` was not in the narrow subject-heading vocabulary; a `V1` inside a
  measured footprint was therefore claimed as `TYPELEVEL:V1`. A V identifier that
  is structurally part of a printed title cluster with a view-kind word and a
  local scale declaration is now a view label and is excluded from the element
  candidates. Same-line and stacked title structure are required (32/28 pt or
  three text sizes); proximity alone never proves membership. An attached view
  word without a local scale is an explicit unresolved refusal. A V identifier
  elsewhere on the sheet, and the existing `U`/`K` path, keep their eligibility.
- **Evidence.** A `printed_view_label` refusal records role, basis, heading text
  and box, origin and scale evidence; a real element mark in the same footprint is
  associated normally and the excluded view label is preserved as
  `excluded_view_labels`. `DIMENSION_ANNOTATION_VERSION` 2.8.0 -> 2.9.0,
  `INDEX_RULE_VERSION` 2.7.2 -> 2.7.3 so existing indexes re-queue. The Phase
  5H/5I registry was re-baselined through the logged mechanism.
- **Ground truth.** 10 real-PDF production scenes plus rule-level tests: the
  pre-change `TYPELEVEL:V1` admission is reproduced and removed; four legitimate
  V-element associations and the non-V controls are preserved; a competing
  footprint with a view label and `U1` now associates `U1` instead of refusing
  both. The 44-sheet reference collection is row-identical: 2 983 annotations,
  1 602 supported, 53 subjects, 13 equal comparisons, 0 findings, **0 / 2 983**
  row differences.
- Limitations: the reference V labels are outside every footprint, so the real
  collection proves zero regression but does not exercise the inner-footprint
  case; the title-cluster bounds are conservative; no human engineer review; no
  real-world discrepancy claim. Unreleased, not pushed, not independently
  reviewed.

## CORE-Q2 - ENGINEERING SUBJECT ASSOCIATION AND EVIDENCE RECOVERY (unreleased; 2026-11-01)

Record: `CORE_Q2_SUBJECT_ASSOCIATION_QUALITY_RESULT.md`, `snapshots/core_q2/`.
One bounded fail-closed correction, no schema/contract/comparator/provider/
OCR-model/VLM/desktop/installer change and no installed-data access.

- **Two different printed marks in one measured footprint are an ambiguity, not a
  nearest-label subject.** The printed-mark rule ranked admissible labels by
  distance to the dimension line and only refused an exact (< 2 pt) tie, so two
  different marks that both passed containment and the near-edge/line bounds were
  resolved by "nearest label". The annotation now records an explicit
  `mark_refusal` (marks, boxes, footprint, reason), keeps its geometric extent
  evidence and stays unassociated; a duplicated copy of one mark still names one
  subject. `DIMENSION_ANNOTATION_VERSION` 2.7.0 -> 2.8.0,
  `INDEX_RULE_VERSION` 2.7.1 -> 2.7.2 so existing indexes re-queue. The reference
  collection is row-identical: 53 subjects, 13 equal comparisons, 0 findings,
  0 of 2 983 annotation rows changed.
- **Exact subject-gap classification.** Replaying the production detector from the
  persisted page inputs reproduces all 2 983 rows with zero mismatches. Of the
  1 549 supported annotations without a subject: 1 345 have no closed subject
  geometry (1 224 no closed rectangle, 92 a rectangle 1-2 pt from the boundaries,
  18 a page-level rectangle within 1 pt that the boundary-anchored reconstruction
  did not admit, 15 lost to the candidate window), 74 have no mark in the eligible
  evidence, 31 measure a different object/property (profile designations on a
  member length, nested pad/column marks, a view's non-overall extent), 18 are
  co-equal-footprint ambiguities, 81 remain unproven, and **0** had an extracted
  mark incorrectly rejected. CORE-Q1's "126 + 54" was re-derived: every one of the
  54 "candidate present" rows was non-mark text or a profile designation.
- **Adversarial ground truth.** 11 real-PDF scenes plus 2 rule-level tests through
  the production extraction/indexing path: safe containment, far/adjacent outside,
  two subjects, competing marks (baseline failed, now refused), duplicate mark,
  nested footprint, `/Rotate 90`, adjacent unmarked region, symbol enclosure and a
  raster-only mark. CORE-Q1 ground truth re-measured through the production bridge:
  9/9 unchanged.
- Limitations: no real-world discrepancy; the V-family view label is still
  admissible as a plan mark; `rectangles_with_axis_bounds` can lose a real footprint
  side to its `[:12]` candidate window (15 rows, none with a mark); 55 crops
  rendered and 13 visually inspected, no human engineer review; the single-process
  full suite was not run (isolated per-file run: 2 679 passed, 4 skipped, 1
  pre-existing `run_liveness.py: socket` audit failure). Unreleased, not pushed, not
  independently reviewed.

## CORE-Q1 - REAL ENGINEERING DETECTION AND COVERAGE IMPROVEMENT (unreleased; 2026-11-01)

Record: `CORE_Q1_ENGINEERING_DETECTION_QUALITY_RESULT.md`, `snapshots/core_q1/`.
One bounded deterministic correction, no schema/comparator/provider/OCR-model/
desktop/installer change and no installed-data access.

- **Measured boundary of a general printed dimension.** The annotation producer
  used the dimension-line *stroke endpoints* as the measured boundaries. Reference
  producers run the stroke on past both extension lines, so the span was
  systematically too long, the scale check failed, and the row never became
  `supported`. It now re-measures between the real terminations the producer
  already locates - only when the stroke span disagrees, only when the termination
  span reproduces the printed value under the same 2 % tolerance, and never wider
  than the stroke span. The basis (`dimension_line_stroke` /
  `dimension_line_termination`) and the replaced stroke span are persisted.
  `DIMENSION_ANNOTATION_VERSION` 2.6.0 -> 2.7.0, `INDEX_RULE_VERSION` 2.7.0 ->
  2.7.1 so existing indexes re-queue.
- **A view-heading subject is no longer the same property as a footprint
  subject.** A section/detail view headed by an element mark now projects
  `view_overall_extent` instead of `marked_element_extent`, so a view's overall
  extent can never be compared with a pad's closed-footprint extent.
- Reference collection (44 sheets): supported annotations 943 -> 1 602, ambiguous
  1 650 -> 997, corrections recorded 734 (714 supported, all boundaries equal to
  the recorded terminations; max relative span error 1.97 %). Comparisons, equal /
  different counts, findings and refusals are unchanged (13 / 13 / 0, 1 inquiry).
- Ground truth (9 synthetic cases, production pipeline): 8/9 -> 9/9. The added
  case is a real 100 mm conflict drawn with the production drafting overshoot,
  which previously produced no comparison at all. No false discrepancy, binding or
  refusal regression.
- Limitations: the only detected discrepancy is synthetic; no real-world
  discrepancy was found; subject association is now the binding constraint; the
  single-process full suite was not run (isolated per-file run: 2 638 passed,
  4 skipped, plus two pre-existing unrelated failures).

## WP9-R - DEFENDER DETECTION INVESTIGATION AND TRUSTED PACKAGING (unreleased; 2026-11-01)

Record: `WP9R_DEFENDER_SECURITY_AND_PACKAGING_RESULT.md`, `snapshots/wp9r/`.
Read-only investigation; no production source, test, schema, comparator,
provider, OCR-model, installer-policy or desktop change. Confirmed the incident is
a Defender Antivirus malware classification (`Trojan:Win32/Bearfoos.A!ml`, threat
2147731250, four real-time detections, `DidThreatExecute=false`) of the frozen
engine `engine/bim_bridge.exe` (SHA-256 `87ACC4D…`) only, and separated it from
SmartScreen (not the mechanism), Smart App Control (off), WDAC user-mode policy
(none) and the enterprise ASR untrusted-executable rule (audit mode, fires for
every unsigned local build). Corrected the WP9 event-2010 reading: it is a
security-intelligence update, not a cloud lookup. Static review: the frozen
engine's `.text`/`.data`/`.pdata` are byte-identical to the stock PyInstaller
6.22.3 bootloader and match the wheel RECORD digest; 67 native binaries are all
attributable to CPython, Microsoft or declared PyPI packages; three OCR models
hash-match the pinned manifest; one executable, no scripts, no runtime hooks, no
persistence, no unexpected network path. Read-only targeted scans under current
intelligence found no threat for the stock bootloader, the unsigned shell or four
earlier engines (including OCR-bundled builds), so the verdict is specific to this
build; a rebuild was not performed because the reproducible freeze reproduces the
same bytes. Microsoft submission package prepared but **not submitted** (no
transmission authorization, no determination); no code-signing credential,
configuration or build step exists, and signing would not by itself remove an
antivirus verdict. Acceptance gates: 7 passed, 3 partial, 2 blocked on external
approval. **Verdict B — INVESTIGATION COMPLETE; VENDOR OR SECURITY APPROVAL
PENDING.** Do not install the blocked build, add exclusions, repack the engine or
treat a different clean hash as safety.

## WP9 - CONTROLLED USER ACCEPTANCE AND RELEASE DECISION (unreleased; 2026-10-31)

Record: `WP9_CONTROLLED_USER_ACCEPTANCE_RESULT.md`, `snapshots/wp9/`.
Read-only acceptance of the exact WP8-R candidate; no production source, schema,
comparator, provider, OCR-model or installer-policy change. The candidate hashes
were re-verified (installer `F8040E29…`, shell `CAE63DD…`, engine `87ACC4D…`,
128-file tree `7d2fd7c6…`). A fresh installed 44-sheet review reproduced 44/44
identities, 2,983 native annotations, 13 equal comparisons, 1 deterministic
finding, 4/4 OCR pages and 0 provider/VLM activity. The grounded assistant was
verified on ten question families (including a scoped drawing, mark `U2`, an
unknown mark `U9` refusal and rejected findings), and accept/reject/restore was
verified at the append-only review contract level. The Save As guard passes, but
native Save As to an approved disposable destination is **NOT VERIFIED**. During
acceptance Microsoft Defender quarantined the unsigned engine as
`Trojan:Win32/Bearfoos.A!ml` (engine SHA-256 `87ACC4D…`) and subsequently blocked
a clean reinstall from being read or executed; the product cannot run on the
tested managed Windows 11/Defender host. The historic `0xc0000005` root cause
remains unknown and contained only. Focused Python 251 passed, Rust 173 passed
(1 ignored), desktop and packaging contracts passed; the single-process full
Python suite was not run. **Final verdict C — NO-GO** until the binaries are
signed, the false positive is corrected or an approved enterprise allowlist is
in place, and a new release-channel version greater than 0.8.3 repeats the
installed acceptance (including native Save As and stop/resume). Do not install
over 0.8.3, distribute or push.

## WP8-R - RUNTIME RELIABILITY AND OCR QUALIFICATION (unreleased; 2026-10-31)

Record: `WP8R_RUNTIME_RELIABILITY_AND_OCR_QUALIFICATION_RESULT.md`,
`snapshots/wp8r/`. Source-only; unreleased, not pushed and not independently
reviewed. Source checkpoint `ad8ead8fda19a23121d175c001a19c3afc1388df`.
Adds a durable extraction-worker lease and `run-recover` reconciliation so a
killed worker becomes `stopped`/`interrupted`/`partial` instead of remaining
`running` (a live worker is never stolen; pages, findings, comparisons and
human review are preserved). Adds a 300 s per-page OCR ceiling with truthful
partial coverage, a Results performance note, and a tested Save As guard for
isolated UI automation. `CONTRACT_VERSION` 1.30.0; schema v18 and
`INDEX_RULE_VERSION` 2.6.0 unchanged. The clean 0.5.3 qualification candidate
was installed in an isolated root and completed the 44-sheet installed review
(44/44 identities, 2,983 native annotations, 13 equal comparisons, 1 finding,
0 VLM). Native Save As and a mid-pass V2 UI Stop remain NOT VERIFIED; the
historical `0xc0000005` root cause remains unknown. Final verdict **B**.

## WP8 - OFFLINE FULL REVIEW ACTIVATION (unreleased; 2026-10-31)

Record: `WP8_OFFLINE_FULL_REVIEW_RELEASE_ACCEPTANCE_RESULT.md`,
`snapshots/wp8/`. Source-only; unreleased, not pushed and not independently
reviewed. No schema migration, no comparator/provider/OCR-model change, no new
engineering capability and no installed-data change.

- **Root cause of the installed `v2Available=false`.** The local engineering
  runtime gate recognized only the compiled `installed` distribution or the
  portable `BIM_V2_DEV=1` opt-in. The isolated `installed-dev` qualification
  distribution therefore reported no V2 runtime, and the UI fell back to the
  legacy V1 cloud-consent/API-key path for start/resume.
- **Bounded correction.** `v2_runtime_available()` now includes the isolated
  qualification distribution. Its bridge child receives
  `BIM_V2_QUALIFICATION=1` and the exact shell-resolved
  `BIM_V2_QUALIFICATION_ROOT`; the engine admits only that root, refuses release
  and portable roots, and refuses every live consent. The qualification runtime
  is local/offline by construction and is confined to its own engine data root.
  The release production root confinement and the portable DEV opt-in are
  unchanged.
- **Installed acceptance.** A real installed qualification candidate completed
  an offline Full Review of the 44-sheet reference collection through the actual
  Tauri/WebView2 UI: 44/44 pages assessed, 2,983 native annotations, 13 equal
  comparisons, 0 different, 1 deterministic inquiry, 4 OCR pages completed,
  43 open conditional items disclosed, 0 provider requests. Image-only and mixed
  synthetic corpora completed with explicit "no comparable subject" limitations
  and 0 comparisons. A durable V2 stop was issued and resumed through the
  installed UI without duplicate comparisons or findings. A clean candidate
  rebuilt from commit `894e5a0` reproduced the same frozen-engine reference
  figures.
- **Known gaps.** A UI Stop click during the short visual pass was not captured;
  the durable stop was issued through the same engine control the UI stop calls
  while the shell job was still active. True UI-stop-during-visual remains NOT
  VERIFIED. The unresolved long-lived CPython access violation is unchanged and
  no native crash occurred in this acceptance. The native Save As dialog opened
  at the OS default folder on the first automation attempt; the generated test
  report was removed immediately and the regenerated report was saved only to the
  isolated temp root. No installed 0.8.3 file or production user data was changed.


## WP7-R — RELEASE BLOCKER CLOSURE (unreleased; 2026-10-31)

Record: `WP7R_RELEASE_BLOCKER_CLOSURE_RESULT.md`, `snapshots/wp7r/`.
Source-only; unreleased, not pushed and not independently reviewed. No schema
migration, no comparator/provider/OCR-model change, no installed-data change and
no new engineering capability.

- **R1 native crash (R1-B containment, not fixed).** The MSIX CPython 3.12.10
  access violation (`0xc0000005` in `python312.dll`) is not deterministically
  reproducible: the exact full-suite order prefix (files 0–80 plus
  `test_phase5e_qualification.py`, 935 passed / 9 skipped) completed with exit 0.
  Both observed crashes fault at nearly the same `python312.dll` offset, so the
  root cause remains unknown. `bim_review_engine/tools/run_suite_isolated.py`
  adds fresh-process per-file coverage; it is **not** a single-process full-suite
  pass and does not prove long-lived analysis safety. Production bridge commands
  are one process per command; one full-review job is one long-lived process.
- **R2 short unknown mark.** `review_assistant.py` (ASSISTANT_VERSION 1.1.1) now
  refuses or clarifies a short unknown element mark (`U9`) instead of dropping the
  mark scope and answering project-wide. Marks recorded only on findings are
  known; `V1`/`V2` and work-package tokens are not marks. Frozen-engine and
  installed-UI checks: `U9`/`C99.999`/`HEB200` explicit not-found, `U2` six equal
  comparisons on the completed reference run, count/coverage unchanged.
- **R3 confidentiality checkpoint.** Source, tests and documentation were
  classified before staging; real-project-derived snapshots, result reports and
  screenshots remain untracked local evidence. The WP2A real-collection test now
  reads `BIM_REAL_17184_ROOT` instead of a hard-coded client directory path.
- **R4 engine upgrade hygiene.** `desktop/src-tauri/nsis/engine_upgrade_hooks.nsh`
  removes only the application-owned `$INSTDIR\engine` before the new payload is
  copied; both installed configs reference it, the release config sets
  `allowDowngrades=false`, `build_release.ps1` refuses a generated installer that
  lost the hook and `desktop/packaging/installer_hooks.tests.ps1` gates it. An
  in-place DEV upgrade with injected stale engine files converged byte-for-byte
  on a clean install (128 engine files, identical tree hash).
- **R5 installed UI.** A new project was created through the installed candidate
  with the native folder picker (44 PDFs), the full review started and reported
  truthful progress, stop persisted a partial state and left no orphan engine
  process, and restart preserved the run. Completion/resume after restart could
  not be exercised: the qualification UI reports `v2Available=false`, so the
  post-create V1 full-review/resume controls require a cloud consent/key and were
  disabled. The native report Save As dialog opened but its file-name control
  could not be automated; this remains a manual acceptance step.
- **Candidate.** `dist/qualification/wp7r-2026-10-31b/` (installer SHA-256
  `12250395…`, frozen engine 128 files). Installed 0.8.3 and the production data
  root were byte-identical before and after (tree hashes unchanged). The final build records `735cf53d…` with `source_dirty=false`; frozen-engine bytes were not reproducible across two builds of identical source (`snapshots/wp7r/final-candidate/`). Do not treat
  this as release acceptance or distribute the candidate.

## WP6 — ENGINEERING COVERAGE AND GROUNDED REVIEW INTELLIGENCE (unreleased; 2026-10-31)

Record: `WP6_ENGINEERING_COVERAGE_AND_REVIEW_ASSISTANT_RESULT.md`,
`WP6CR_ADVERSARIAL_REVIEW_CORRECTIONS_RESULT.md`, `snapshots/wp6/`,
`snapshots/wp6cr/`. Source-only; unreleased, not pushed and not independently
reviewed. No schema migration, no comparator/provider/OCR-model change, no
installer, no installed-data change, no new VLM and no DeepSeek removal.

- WP6A re-ran image-only and mixed 17184 with the existing local OCR. OCR
  recognized printed values but produced no dimension-line/termination geometry,
  no authoritative scale and no admitted subject binding on raster drawing areas.
  Image-only: 74 annotations, all `observed`, 0 eligible, 0 comparisons. Mixed:
  20 native `supported` annotations but no shared-subject pair, 42 OCR
  annotations advisory, 0 comparisons. No software defect was found and no
  verifier was weakened. No safe deterministic improvement was identified; the
  missing prerequisite is a deterministic raster line/termination detector with
  independent scale evidence and verified subject binding.
- WP6B adds `bim_engine/review_assistant.py` (`ASSISTANT_VERSION` 1.1.0): an
  explicit Icelandic intent contract and two-layer grounded retrieval over the
  existing `build_review_contract` projection. It supports overview/count,
  review-status, drawing/mark-scoped, comparison, coverage/OCR/VLM and
  finding-by-id questions; unsupported or ambiguous questions are refused or
  clarified. No model, provider, network or OCR inference is used.
- **WP6-C-R adversarial corrections (20 findings).** Drawing/mark scoping is
  applied to every supported intent and unknown/ambiguous references are refused;
  overview/equality wording is gated by engineering coverage; comparison states
  are grouped through the shared presentation contract; VLM counters/not-
  applicable state, open-question counts, duplicate finding ids, OCR success
  wording, why-not-compared, and drawing ownership are corrected. Cached answers
  are invalidated by a per-finding review/source fingerprint; the capability probe
  is cached; `ask_review` is async via `spawn_blocking`; the answer payload is
  bounded (findings list 31,772 → 5,654 bytes); detached renderers are pruned; and
  an unsupported engine disables the form with an explicit message. The release
  build now probes the staged engine's 17-intent assistant capability and refuses
  a stale engine. See
  `WP6CR_ADVERSARIAL_REVIEW_CORRECTIONS_RESULT.md`.
- Desktop: a **Spyrja um yfirferðina** section in Results with curated chips,
  asynchronous retrieval, stale-request protection, answer/warning rendering, and
  evidence navigation through the existing review workspace and two-sided
  comparison modal. Bridge command `review-assistant` and `review-assistant-info`
  plus scoped Tauri commands `ask_review` / `review_assistant_info`.
- Preserved real baseline: 44/44 identities, 2,983 annotation rows, 13 equal
  comparisons, 1 deterministic finding. The assistant reports 13 equal, 0
  differing and 0 not-comparable comparisons, and `U2` scoping returns 6.
- Verified in the actual Tauri/WebView2 app on isolated roots: counts, equal/
  differing wording, VLM not-claimed, drawing scope, comparison modal, finding
  navigation, accepted/rejected persistence, `U2` scope, unknown-mark refusal,
  stale-answer invalidation after a Review decision, one cached capability probe,
  responsive UI during an ask, and an unsupported-engine unavailable state.
- Tests: `test_wp6_review_assistant.py` 45 passed; focused 326 passed; desktop
  contracts passed; Rust 168 unit + 3 integration (1 ignored). The complete
  227-file Python suite did not finish in the bounded window (first attempt
  stalled at ~2 %; second unbuffered attempt reached ~55 % and the Python process
  exited without a traceback); `workspace_paths.tests.ps1` has one pre-existing
  environment failure for the mojibake sibling folder. No provider request,
  installer, release or push.
- Verdicts: **WP6A — NO SAFE IMPROVEMENT IDENTIFIED**; **WP6B — GROUNDED REVIEW
  ASSISTANT VERIFIED**. Do not begin WP7 or raster CV automatically.

## WP5 — VISUAL UNDERSTANDING AND EVIDENCE RECOVERY (read-only; 2026-10-31)

Record: `WP5_VISUAL_EVIDENCE_RECOVERY_RESULT.md`, `snapshots/wp5/`. No source
change, no version bump, no schema migration, no comparator/provider/OCR-model
change, no installer and no installed-data change.

- Re-ran the real 44-sheet native collection in isolated temporary storage:
  44/44 identities, 2,983 annotations (943 supported, 1,650 ambiguous, 165
  refused, 217 observed, 8 partial), 55 subject associations, 13 equal
  type-level comparisons, 0 visual findings, 1 deterministic finding.
- Classified real recovery opportunities into A (deterministic), B (VLM
  locate/classify then deterministic verify), C (advisory only) and D
  (unsupported). Parallel same-chain dimension lines (39 ambiguous annotations
  with a scale-agreeing two-termination alternative) share measured boundaries,
  so a line choice adds no evidence. Widening the local line window from 2.4 to
  12 × text size recovered 133 annotation supports and 2 mark associations but
  **zero** comparisons; the experiment was reverted.
- Ran one bounded Class B diagnostic: Qwen3-VL-2B selected one of the
  application-supplied dimension-line regions on six real crops. The model chose
  a different candidate than the engine's supported line in 6/6; 2/6 choices
  were scale-disagreeing lines that the existing deterministic check rejects and
  3/6 were identical-boundary same-chain equivalents. Zero bindings, comparisons
  or findings were admitted. The model never abstained and returned 0.95
  confidence on every crop.
- Image-only and mixed-raster evidence (preserved real-world suite) produces OCR
  annotations but no native geometry or grounded scale, so no engineering
  comparison is claimed.
- Full Python suite 2,564 passed / 19 skipped; focused 85 passed. Adversarial
  cases (roofline `UPN200`, bay `HEB160`, nested pad 400, nearby `190`/`1810`/
  `2000`, cover page, two-mark tie) remain refused or advisory.
- Verdict: **C — no safe or useful VLM-guided recovery path identified.** The
  next deterministic work is the candidate-vocabulary classifier; do not expand
  the VLM's role or begin another WP5 slice automatically.

## WP4B — EVIDENCE-COMPLETABLE LOCAL VLM ASSISTANCE (unreleased; 2026-10-31)

Record: `WP4B_EVIDENCE_COMPLETABLE_VLM_RESULT.md`, `snapshots/wp4b/`.
Source-only; unreleased, not packaged and not independently reviewed. No schema
migration, no comparator change, no provider/OCR-model change, no installer and
no installed-data change.

- Forensic analysis of all 13 unique WP4A proposals: every eligible question was
  an ambiguous/refused *dimension-line/scale* annotation, so no existing
  deterministic verifier could accept a subject choice. Many candidate
  identifiers (`A9`, `A10`, `A13`, `A14`, ...) were printed grid-axis bubbles at
  the sheet border, not element marks. Causes: G (task not appropriate) 13/13,
  E (candidate not an element) 6, C (dimension geometry missing) 4, H (model
  self-contradiction) 3, A (wrong selection/relationship) 2, D 1, F 0. No
  proposal had sufficient independent evidence for admission.
- Corrected one over-narrow deterministic evidence rule: a native printed
  element mark inside an admitted closed footprint is now accepted when it lies
  in the near-edge band of the footprint on the side facing the dimension line,
  instead of only within a fixed 30 pt distance from the line. All other guards
  are unchanged (native text band, element-mark class, context, inside-footprint,
  within measured span, uniqueness, tie refusal). `DIMENSION_ANNOTATION_VERSION`
  2.6.0.
- Real 44-sheet before/after: 2,983 annotations and status counts unchanged;
  subject associations 47 → 55;   printed element marks 24 → 32 (all 8 new are
  `U2`/1500 pad bindings; the pad pattern was visually checked on two rendered
  crops); equal type-level comparisons 10 → 13
  (3 new `TYPELEVEL:U2 marked_element_extent vertical`, 1500 = 1500 across
  C50.131/132/133/134); 0 different, 0 new findings. Rooflight `UPN200`, bay
  `HEB160`, and nested-pad 400 dimensions remain refused. Six-sheet corpus: +3
  `U2` bindings, 0 new comparisons.
- Visual-task selection is now benefit-aware and deterministic
  (`VLM_ASSIST_VERSION`/`VLM_ASSIST_RULE_VERSION` 1.1.0): each task is classified
  as `deterministic_admission_available` or `advisory_only_no_verifier`, then
  scored on partial measurement geometry, candidate count, existing admitted
  subject identifiers, element-mark stability and termination geometry, then
  ordered. The model supplies no priority. On both corpora all 754 (44-sheet) and
  121 (6-sheet) candidate questions are advisory-only.
- Real after-run: 44-sheet 10 calls, 8 advisory, 2 refused, 0 admitted, 0
  comparisons/findings, 234.9 s inference vs 296.6 s before; 6-sheet 6 calls, 5
  advisory, 1 refused, 0 admitted, 139.0 s vs 137.4 s. Cached rerun: 0 calls,
  `cache_hit=True` (5.0 s). Peak RSS 4,877 MB (44) / 4,177 MB (6).
- Versions: `DIMENSION_ANNOTATION_VERSION` 2.6.0,
  `NATIVE_DIMENSION_COMPARISON_VERSION` 1.12.0, `CONTRACT_VERSION` 1.29.0,
  `VLM_ASSIST_VERSION`/`VLM_ASSIST_RULE_VERSION` 1.1.0. `INDEX_RULE_VERSION`
  2.7.0, schema v18, `constants.py`, the comparator and the provider adapter are
  unchanged.
- Evidence: 7 new WP4B tests plus 2 priority tests; full Python 2,564 passed /
  19 skipped; desktop typecheck, 128/128 layout, analysis/copy contracts; Rust
  168 passed / 1 ignored; release, qualification and toolchain packaging guards.
  One pre-existing `workspace_paths.tests.ps1` stale-sibling Unicode assertion
  fails on this machine; no WP4B file is involved.
- Verdict: **B — VLM INTEGRATION IMPROVED, ENGINEERING VALUE STILL UNPROVEN.**
  The deterministic evidence correction is verified; VLM-assisted engineering
  value is not. Do not increase automatic VLM calls to mask this.

## WP4A — CONTROLLED LOCAL VLM INTEGRATION (unreleased; 2026-10-31)

Record: `WP4A_CONTROLLED_LOCAL_VLM_INTEGRATION_RESULT.md`. Source-only;
unreleased, not packaged and not independently reviewed. No schema migration, no
new comparator, no installed-data change and no installer.

- Added `local_vlm.py`: a loopback-only llama.cpp provider implementing the
  existing `VisualModelProvider` contract (`is_local=True`,
  `is_live=False`, `requires_authorization=False`). It verifies a manifest-bound
  model/mmproj/runtime SHA-256 before starting `llama-server`, refuses missing or
  hash-mismatched assets, binds to `127.0.0.1` on an ephemeral port, and stops the
  process in a `finally` block. A frozen build refuses the path entirely because
  no weights are packaged.
- Added `vlm_assist.py`: deterministic eligibility (only persisted ambiguous or
  refused dimension→subject associations with ≥2 computed candidate identifiers
  and verified source bytes), bounded per-run/per-page caps, a tested candidate
  allowlist prompt/schema, strict parsing (allowlist, abstain consistency,
  confidence range, self-contradictory explanation refusal), and advisory-only
  validation. It never writes `dimension_annotations`, `visual_comparisons` or
  `visual_findings`.
- The engine surface adds `--local-vlm`, `local-vlm-status` and `vlm-assist`; the
  bridge adds the same status/run commands and attaches the bounded pass to a
  full-review `detect` step. Content-addressed reports under
  `<data_dir>/vlm/<run_id>/` make an unchanged repeat a zero-inference cache hit.
- `CONTRACT_VERSION` 1.28.0 adds a read-only `local_vlm` projection (status,
  coverage, limitations, explicitly zero engineering admissions). The Results
  progress note says local visual assistance is advisory; it never presents a
  model proposal as a finding.
- Real local inference on the six-sheet WP3 evidence: 6 planned questions, 6
  model calls, 4 advisory candidates, 2 refused (self-contradictory answer), 0
  admitted bindings, 0 comparisons, 0 findings. `UPN200` on the C50.331 roofline
  opening and `UPN160` near the C50.137 dimension network were refused as
  unverified. A cover-page probe produced a false-confident claim, but the
  production eligibility gate creates no task there, so no finding is possible.
- Versions: local VLM adapter 1.0.0, assist contract 1.0.0, `CONTRACT_VERSION`
  1.28.0. `INDEX_RULE_VERSION` 2.7.0, schema v18 and the Phase 5H tracked
  `constants.py` hash are unchanged.

## WP2B — NON-GRID ELEMENT-TO-DIMENSION BINDING (unreleased; 2026-10-30)

Record: `WP2B_NON_GRID_BINDING_RESULT.md`. Source-only; unreleased and not
independently reviewed. No schema, comparator, provider, OCR model, installer,
release or installed-data change.

- Added one bounded V1 general-annotation subject class: a printed structural
  profile designation (`HEB160`) running parallel to the long side of an admitted
  elongated member footprint, touching that side, wholly inside its long extent,
  labelling a dimension that measures the member's transverse side. The label
  must be native text and the only designation in the band; two designations are
  an explicit `ambiguous` refusal.
- Subject vocabulary: `identity_scope = type_level_member_profile`,
  `property_name = member_transverse_extent`,
  `matching_basis/correspondence_basis =
  member_profile_designation+dimension_line_association`,
  `classification = member_profile_association`. The comparison remains a
  type-level advisory and cannot compare with `marked_element_extent` or
  `cross_section_width`.
- Refused by construction: a profile printed inside a bay/opening or inside the
  measured member, a perpendicular label, a length/span dimension, a
  material/clear note (`PL.5`, `Ljósmál`), a nested column inside a marked pad,
  and an OCR-only label. Real 17184 bays (`2010`/`1810`, aspect 1.1) and
  rooflight openings (`1410`, aspect 1.0 with `UPN200` inside) are the primary
  false-association proofs.
- Real 44-sheet 17184 result: 20 new correct type-level bindings (6 on
  `C50.137`, 14 on `C50.138`), 44 total subjects (24 printed-mark + 20
  member-profile), 10 equal comparisons (9 prior `U1`/`U2` + 1 new
  `TYPELEVEL:HEB160`), 0 differing comparisons, 0 new findings, 44/44
  identities. 135 footprint-bound annotations remain explicitly unbound.
- Versions: `DIMENSION_ANNOTATION_VERSION` 2.5.0,
  `NATIVE_DIMENSION_COMPARISON_VERSION` 1.11.0, `CONTRACT_VERSION` 1.27.0.
  The Phase 5H tracked `constants.py`/`visual_controller.py` hashes are not
  affected because neither file changed.
- Tests: `tests/test_member_profile_binding.py` (7 tests), focused dimension /
  Core 3A/3B / Offline Core 1R suites, full Python 2,564 passed / 30 skipped,
  desktop typecheck + layout/analysis/analysis-copy, Rust 171 passed / 1
  ignored and all four packaging guards.
- The isolated rule cost is +0.116 s over 44 pages (median of three), with no
  raster, OCR, provider or all-pairs work.

## WP2A — ROTATION-AWARE NATIVE DIMENSION GEOMETRY (unreleased; 2026-10-30)

Record: `WP2A_ROTATION_GEOMETRY_RESULT.md`. Source-only; unreleased and not
independently reviewed. No schema, comparator, provider, OCR model, installer,
release or installed-data change.

- Removed the extractor's hard skip for `/Rotate` 90/180/270 pages. Native vector
  primitives are preserved in the same unrotated CropBox frame as native text;
  no visual rotation or coordinate rewrite is applied.
- Added `PageCoordinateFrame` (stored↔display point/box/direction mapping and H/V
  orientation mapping). Tagged-chain and annotation detectors classify displayed
  orientation and title-block/scale-bar layout through it, while every persisted
  footprint, annotation box, span box and line segment stays in the stored frame
  expected by the viewer.
- A displayed-horizontal width chain on a `/Rotate` 90/270 page is now compared
  against the stored vertical axis, so an equivalent displayed drawing yields the
  same `cross_section_width` / `cross_section_depth` readings as the upright one.
- Legacy rotated pages extracted by 2.1.0 (no `page_geometry` row) are re-queued;
  a rotated page with no vector work now records an explicit current empty
  geometry row so it is not re-extracted forever.
- Versions: `TAGGED_DIMENSION_EXTRACTOR_VERSION` 2.2.0,
  `DIMENSION_ANNOTATION_VERSION` 2.4.0, `VIEW_DETECTION_VERSION` 1.2.0. The
  mutable Phase 5H/5I code registry was re-baselined through its logged mechanism
  (`snapshots/phase6d/code-registry-history.json`) and the frozen 11/16 Phase 5G
  result is untouched.
- Real 17184 `rotated_native` sheets now persist 15,487 native primitives and 447
  located annotations (35 supported), with 0 S-mark chains and 0 comparisons
  because those sheets carry no admitted comparison subject. The complete
  44-sheet run retains the nine V1 equal type-level comparisons (`U1` 6 + `U2` 3)
  and 44/44 identities.
- Tests: `tests/test_wp2a_rotation_geometry.py` (21 tests), focused extraction /
  tagged-chain / annotation / drawing-view / spatial / controller / indexing /
  storage suites, and the full Python suite.

## WP1 — LOCAL OCR IN THE PROJECT-CREATION DRAFT (unreleased; 2026-10-30)

Record: `WP1_LOCAL_OCR_PROJECT_METADATA_RESULT.md`. Source-only; unreleased and
not independently reviewed. No engineering comparison, finding, report, schema,
provider, packaging or installed-version change.

- The existing automatic project-metadata draft (`project-metadata`, and the
  local part of `project-metadata-ai`) now accepts `--ocr`. It reuses the
  qualifying local OCR engine, the existing rotation-neutral `render_region`, the
  existing OCR observation adapter, and the existing `group_text_runs` /
  `extract_titleblock` parser. There is no new OCR engine or title-block parser.
- Native PDF text remains first. OCR runs only for required fields still missing
  at the draft level (`project`, `project_number`, `discipline`, printed drawing
  number) and only while the sample still needs them; later image-only sheets are
  not OCR-ed once the metadata is established.
- Per-field provenance distinguishes `pdf_text`/`exact_text` from
  `ocr`/`ocr_text`; OCR confidence is capped at 0.80. Native values always outrank
  OCR-only values, and competing OCR values remain explicit conflicts rather than
  silently replacing native text. The wizard shows OCR values as suggestions to
  confirm and keeps them editable.
- An unqualified frozen build, missing OCR stack or missing model fails closed:
  the native draft is returned with `ocr_available=false`, a reason and a truthful
  warning. No provider, API key, network or Full Review is required.
- Coordinate handling uses the unrotated CropBox frame shared by native spans and
  the parser; `/Rotate` pages get a bounded display-frame fallback transformed
  with `page.derotation_matrix`, and quarter-turn retries only when the upright
  crop did not produce evidence.
- Tests: `tests/test_wp1_project_metadata_ocr.py` (12) and
  `tests/test_wp1_project_metadata_ocr_real.py` (6, pinned local models, socket
  blocked; stored-frame and display-frame `/Rotate 270`). Actual isolated
  Tauri/WebView2 wizard proof created a project from an image-only title block and
  a second folder showed different metadata.
  Full Python 2499 passed/19 skipped/0 failed; Rust 168 passed/1 ignored;
  desktop typecheck and contracts 128/128; packaging guards passed.
- Latency: zero OCR work on a real 44-drawing native folder (0 pages attempted);
  1 OCR page on 5 image-only sheets (later sheets skipped); ~2.39 s marginal per
  additional blank/unreadable page; see `snapshots/wp1/latency-2026-10-30.json`.

## PROJECT CREATION, PROGRESS AND REVIEW UX — local metadata default and truthful stages (unreleased; 2026-10-30)

Record: `PROJECT_CREATION_PROGRESS_AND_REVIEW_UX_RESULT.md`.

- Project creation now defaults to **Sækja verkefnisupplýsingar úr teikningum**,
  which calls the existing local `project-metadata` draft. Manual entry is the
  secondary choice; optional DeepSeek refinement is a separate, collapsed
  **Valfrjáls AI-aðstoð** section that still requires explicit consent. No new
  provider or parser path.
- The wizard shows the selected folder name/path, PDF count/size, recursive
  subfolder behaviour, representative and full expandable PDF filenames, empty
  and inspection-error states, and an explicit "discovered, not parsed" note.
- The confirmation step distinguishes confirmed, ambiguous, suggested and
  missing extracted values. Ambiguous identity values are cleared and must be
  selected or typed; multi-project conflicts are shown before creation.
- Creating a project with analysis now starts the existing local V2/offline full
  review (or the base pipeline when V2 is unavailable), never an external AI
  request.
- Progress is regrouped into four user-facing stages built from the existing
  backend state. V2 execution/durable status is authoritative for a V2 run, so a
  completed or incomplete V2 pass no longer reads `Myndgreining — Ekki byrjað`.
  Comparison counts name V1-local vs V2 kinds; zero eligible comparisons say so;
  optional AI not requested is distinct from skipped/not applicable; a completed
  run with insufficient engineering evidence says `Lokið með takmörkunum`.
- `startAnalysis` uses its own request kind so a concurrent status refresh can no
  longer discard a successfully started job (which previously left the UI showing
  an old completed run and refused a retry with "already in progress").
- The completed `Virkar / Allar / Hafnað` reviewer workflow is preserved and was
  verified in the real Tauri/WebView2 shell, including empty notes, accept/reject
  transitions, app restart and repeated Full Review preservation.
- Verified: full Python 2487 passed/18 skipped; Rust 168 passed/1 ignored; all
  desktop contracts and the wizard-helper test; actual isolated Tauri GUI runs on
  the real 44-drawing folder and an image-only single drawing. No installer, no
  installed-data change, no schema migration and no comparator change.

## REVIEW FINDINGS LIST AND OPTIONAL NOTES — active review list (unreleased; 2026-10-30)

Record: `REVIEW_FINDINGS_LIST_AND_OPTIONAL_NOTES_RESULT.md`. The existing review
contract, review-event history and finding identity are unchanged; this is a
frontend review-state correction plus one focused persistence regression test.

- The Athugasemdir list is now governed by an explicit review view: **Virkar**
  (default; every saved decision except `rejected`), **Allar**, and **Hafnað**.
  A saved rejection leaves Virkar immediately after the write succeeds, the
  count updates, and the next visible finding is selected; an empty view shows a
  dedicated Icelandic empty state. Rejected findings remain stored and available
  in Allar/Hafnað.
- Each row shows the saved review decision separately from the original finding
  class, e.g. `Samþykkt · Fyrirspurn` or `Óyfirfarið · Fyrirspurn`. Existing
  `open`/`accepted`/`deferred`/`resolved` semantics are preserved.
- `Skýring yfirferðarmanns` is optional. Empty notes are persisted as no note
  (never replaced with invented text); the previous frontend refusal was
  removed. Existing notes are preserved when only the decision changes.
- The list no longer silently inherits unrelated Results filters, and
  previous/next navigation, selection highlighting and detail stay synchronized
  when a row leaves the current view. No schema, engine, comparator, provider,
  OCR, report-inclusion or review-event change.
- Tests: `desktop/scripts/review_list_test.mjs` (active/all/rejected and
  save-following selection), extended layout/UI contracts, and a fresh-process
  SQLite regression covering empty-note reject → accept → repeated Full Review.
  Browser GUI workflow was exercised with the DEV demo stub; the Tauri/WebView2
  shell was not automated in this change.

## INSTALLER 0.8.3 - accepted functional source packaged (unreleased; 2026-10-29)

Record: `INSTALLER_083_FUNCTIONAL_HANDOFF.md`. The functionally accepted source
checkpoint `18d9c82badf93202691816985b6ee2e37e61a945` (tree
`50ca86b5e27f09134748ecb327b247748cfc6eb8`, clean) was built with
`build_release.ps1 -Mode installed -Channel release -Version 0.8.3
-OfflineWebView2 -ReleaseOcr`.

- Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.8.3-x64.exe`,
  **338,214,634 bytes**, SHA-256
  `EB3B10D0942E0ABEE3F99C48E79DFBCE09D29F8096AC4CD49B63A718ED1B935A`,
  unsigned, FileVersion/ProductVersion 0.8.3.
- Frozen engine: 128 files, tree
  `ca9cc61451135a2fe7e5b8d5ecb8aa321d6c974e549d1c504715bcd64ba5c942`,
  `bim_bridge.exe`
  `ECA05D8B1F36094E81A486A82DC8F79567021EDF85A9DD037E02608897B60311`;
  main executable
  `B8CCCA9D849DA48839FA4E9C5D2B81B0E69413EB3AF9FA44DA5C4EF8C2029951`.
  OCR is frozen, qualification-authorized and model-verified
  (RapidOCR 3.10.0 / ONNX Runtime 1.31.0, CPUExecutionProvider), with
  `provider_required=false`.
- Identity and data paths are unchanged: `Teikningayfirferð`,
  `is.bimreview.teikningar`, current-user install
  `%LOCALAPPDATA%\Teikningayfirferð`, data root
  `%LOCALAPPDATA%\Teikningayfirferd`, schema **18** (no migration). The 0.8.0,
  0.8.1 and 0.8.2 installer artifacts are byte-identical to their previous
  hashes.
- Packaged-engine real-world verification (extracted payload, no provider):
  historical 116 = 116/116 identities, **334** comparisons (330 V2 + 4 V1),
  **38** findings, 0 external requests; 17184 = 44/44 identities, 2,982
  annotations, **9 equal** type-level U1/U2 comparisons with both-sided
  evidence, 1 `R-H1`, **44/44** pages assessed, **43** mandatory native-binding
  V2 questions, 0 external requests. Image-only and mixed OCR remained advisory
  with 0 admitted OCR comparisons; rotated/mixed title-block precedence was
  preserved.
- A real 0.8.2-indexed 17184 database (geometry 2.0.0, index 2.6.0) was
  upgraded in place on a disposable copy: 40 stale pages were requeued
  automatically, geometry became 2.1.0, index 2.7.0, 9 comparisons and 44/44
  coverage were produced, schema stayed 18 and no manual database deletion was
  required. A reproduced four-page incremental pass correctly projected
  **44/44** run-level coverage while preserving the nine comparisons.
- Gates: full Python **2,517 passed, 30 skipped, 0 failed**; desktop typecheck,
  115/115 layout and analysis copy contracts; Rust **171 passed, 1 ignored**;
  all packaging guards passed.
- Handoff package: `dist/handoff/installer-0.8.3-upgrade-from-0.8.2/`, 26
  checksum entries, **26 PASS, 0 FAIL**, with 0.8.2/0.8.1/0.8.0 rollback
  installers, backup/check/verify scripts, Icelandic instructions and synthetic
  fixtures.
- **Installed GUI, native Save As and an actual in-place upgrade are NOT
  VERIFIED.** No installation, uninstallation, USB copy, push or public release
  was performed. The installer is unsigned. This is builder self-verification,
  not independent review or certification.

## FINAL FUNCTIONAL ACCEPTANCE — GUI COMPARISON WORKFLOW (unreleased; 2026-10-29)

Record: `ENGINEERING_FINAL_FUNCTIONAL_ACCEPTANCE.md`. The Tauri/WebView2 source
desktop app was driven against isolated disposable roots with the local pinned
OCR and no provider. The 17184 project produced **9 equal type-level
comparisons**, both-sided U1/U2 evidence, an accepted review decision, restart
persistence, stable repeated Full Review and both PDFs (management 6 pages,
detailed 45 pages). A real re-index defect was found in the GUI path and fixed:
an existing, unchanged project kept geometry 2.0.0 because the existing-run
processing path never revalidated it; `ProcessingController.process()` now
re-queues stale-geometry pages and invalidates their index evidence. The 116
backend run preserved 330 V2 + 4 V1 comparisons and 38 findings. Image-only and
mixed OCR remained advisory (74 / 64 annotations, 0 comparisons). V2 coverage:
all **44/44 pages** executed their enabled local requirements with 0 failures and
0 provider requests; **43 open mandatory native-binding questions** remain and
the job truthfully reports `Lokið með annmörkum` / `Hlutaþekja`. Cross-drawing
OCR comparison is an explicit functional limitation. The installed app and GUI
runs for 116/OCR remain **NOT VERIFIED**; see the record for exact blockers.

**Closeout corrections (same record).** (1) A newly reproduced controller
regression treated an absent persisted geometry version as stale during new-run
discovery, re-extracting text/image-only pages instead of reusing them; an absent
version is now current, consistent with the processing path. (2) The incremental
four-page geometry-cleanup pass was projected as the whole run, displaying
`4 of 44 pages assessed`; the default run-level coverage projection now merges
the newest completed, enabled, same-policy row per page (strict single-pass
history remains for an explicit pass request; a non-completed/disabled pass,
changed source, or pre-v17 row without a snapshot never merges). The real 17184
database now reports 44/44 pages and 44 resolved identities while V2 engineering
coverage remains partial. (3) Results now states completed local analysis,
optional AI not used, the native-binding limitation (not a processing failure)
and keeps actual failures in the reconciliation panel; no coverage value was
relaxed. The final batched Python suite is **2486 passed, 18 skipped, 0 failed**.
See `ENGINEERING_FINAL_FUNCTIONAL_ACCEPTANCE.md`.

## ENGINEERING SUBJECT ASSOCIATION — FINAL (unreleased; 2026-10-29)

Record: `ENGINEERING_SUBJECT_ASSOCIATION_FINAL_RESULT.md`. Implemented in
source; unreleased, not pushed and not independently reviewed.

- **Thin dimension chains recovered.** The production 17184 sheets print their
  dimension chains at exactly **0.283 pt**. The extractor's former 0.3 pt solid
  stroke cut-off discarded the real dimension line and left only the heavier
  element edge as a candidate. `MIN_SOLID_STROKE_WIDTH` is now 0.2 pt (zero-width
  hair strokes are still excluded). `TAGGED_DIMENSION_EXTRACTOR_VERSION` **2.1.0**.
- **Footprint-bound mark association.** A printed type mark now becomes a
  subject only when it lies inside the same **closed footprint** whose extent the
  admitted dimension measures. A mark merely near a long grid dimension line is
  never associated. Section/detail title marks (`U1 SNIÐ`) own only the overall
  admitted dimension in their own printed column; component dimensions are not
  promoted. Callout labels (`U1` over `C50.141`) and profile/rebar sizes
  (`HEB260`, `K12`) are classified and excluded. Same-value horizontal/vertical
  readings of one pad remain separate observations; different values are
  ambiguous. `DIMENSION_ANNOTATION_VERSION` **2.3.0**.
- **Bounded sibling plan context.** The four real foundation-plan parts
  `C50.131`..`C50.134` are not directly related to each other, but each calls
  out the same section/detail sheets `C50.141`/`C50.142`. Two plan parts with
  current source/identity, the same project/discipline and the same printed
  mark/property/direction/unit/scale may therefore enter the **existing**
  comparator. A different sheet number's issue letter is not a revision claim;
  same-sheet revision pairs keep the full CORE 3B proof. `NATIVE_DIMENSION_
  COMPARISON_VERSION` **1.10.1**.
- **Real result.** The 44-sheet 17184 set now produces **9 equal type-level
  comparisons** (U1 2000 mm horizontal and vertical, U2 1500 mm horizontal;
  source anchor `C50.131`, targets `C50.132`/`C50.133`/`C50.134`), with **0
  different** and **0 findings** from this adapter. Both sides carry native
  coordinates, mark bbox, dimension line, text bbox, scale error and view key.
  The previous recorded result was **0** real cross-drawing comparisons.
  The plan-to-section U1/U2 comparison is **not** admitted: the section's
  measured overall span is 2.01% off its declared 1:20 scale (800 spans 2.51%;
  the U2 1500 text is not recovered). That is a source drafting/scale limitation,
  not a subject-association failure; the engine fails closed.
- **Re-index correctness.** `INDEX_RULE_VERSION` **2.7.0**. The processing
  controller now revalidates persisted geometry at the start of every processing
  pass, including a deliberate Full Review of an unchanged existing project
  (which does not re-run discovery). It re-queues pages whose stored geometry is
  older than `TAGGED_DIMENSION_EXTRACTOR_VERSION`, invalidates their index
  evidence and rebuilds annotations/chains without manually clearing application
  data. Pages with no persisted vector geometry are not re-extracted repeatedly.
  The first desktop acceptance attempt exposed the gap: index/annotations had
  advanced but geometry stayed 2.0.0 and the comparison list was empty; after the
  correction the same GUI Full Review produced geometry 2.1.0 and the 9
  comparisons, and a third pass extracted 0 pages.
- **Versions.** `CONTRACT_VERSION` **1.26.0**, PDF report **1.5.7**, V1 native
  comparison **1.10.1**, annotation producer **2.3.0**, geometry extractor
  **2.1.0**, `INDEX_RULE_VERSION` **2.7.0**; schema v18, V2 policy, OCR engine,
  provider path and installed shell unchanged.
- **Post-review corrections.** View-title parsing now rejects a drawing number
  (`C50.101` cannot become `C50`) and generic `V1`/`V2` labels, and requires a
  real `SNIÐ`/`DEILI` title word. A same-run recovery with stale geometry
  explicitly re-queues the shared `run_pages` row and no longer reports
  `shared identical-content evidence`; genuine duplicate-content occurrences
  and current-geometry reuses keep their accounting. Fresh/current/stale/
  same-run cases are tested.
- **Regression.** Legacy 116 native: **116/116** identities, **330 V2 + 4 V1**
  comparisons and **38** findings (20 `conflicting_marker_target`, 18
  `missing_or_unresolved_target`) preserved. 17184 identity set is unchanged
  (44/44). Image-only 17184: 5/5 OCR pages, 74 advisory OCR annotations, 0 mark
  associations/comparisons. Mixed 17184: 3 native + 3 OCR pages, 20 supported
  and 42 advisory annotations, 0 mark associations/comparisons, honest
  limitations. Desktop 115/115 layout checks, Rust 171 passed/1 ignored,
  packaging guards and the full Python suite tail passed with no failures.

## ENGINEERING ASSOCIATION AND CROSS-DRAWING COMPARISON (unreleased; 2026-10-29)

Record: `ENGINEERING_ASSOCIATION_AND_COMPARISON_RESULT.md`. Implemented in
source; unreleased, not pushed and not independently reviewed.

- **Native annotation band corrected.** The hard-coded `4.0 <= size < 10.0`
  gate excluded the production set's 10.0/10.001 pt upright annotations. The
  named band is now `NATIVE_ANNOTATION_MIN_SIZE_PT`/`_MAX_SIZE_PT` = 4.0/14.0.
  Geometry, termination and declared-scale checks are unchanged. On the real
  44-sheet 17184 set this raises located native values from 442 to **2,982**
  (2,010 observed, 554 ambiguous, 278 refused, 131 supported, 9 partial).
- **General annotation→subject adapter.** An admitted annotation
  (`status=supported`, agreeing declared scale) with a conservative standalone
  printed element-mark association is projected into the **existing**
  `skill_dimension.compare_dimension_pairs` contract as an advisory type-level
  subject. Marks that are part of a rebar designation, equally close competing
  marks, and more than one admitted dimension against one mark are refused or
  marked ambiguous. Schedule/notes sheets keep their values but never associate.
- **Truthful no-comparable-subject coverage.** When the existing relationship
  graph has candidate page pairs but no comparable subject at all, engineering
  coverage is partial and the reason is `no_comparable_subjects`; a sheet set
  with no related pairs is not falsely degraded. On 17184: 108 related page
  pairs, 0 comparable subjects, 0 comparisons, partial engineering coverage.
  The 43 mandatory V2 questions now carry the drawing identifier, page and
  recorded source locations instead of only a page UID.
- **Two-sided evidence.** The detailed and management PDFs now render both
  comparison sides, and a V1/V2 comparison finding's target evidence anchor is
  built from the recorded target page/coordinates instead of a sheet-only
  reference. `CONTRACT_VERSION` **1.25.0**, PDF report **1.5.6**, V1 native
  comparison **1.9.0**, annotation extractor **2.2.0**. No schema, migration,
  provider, OCR engine, scheduler or installed-shell change.
- **Regression.** Legacy 116 native: **116/116** identities, **330 V2 + 4 V1**
  comparisons and **38** findings preserved. A controlled derivative of real
  sheets C50.135/C50.137 produced one deliberate 2000→2100 type-level candidate
  with both source locations and both PDF evidence sides; it is test-only and
  does not modify the originals. Full Python suite: **2503 passed, 30 skipped**.

## INSTALLER 0.8.2 - native/OCR correction packaged (unreleased; 2026-10-28)

Record: `INSTALLER_082_REAL_DRAWING_HANDOFF.md` (local-only; excluded from Git
because it refers to the local real-world suite). Built under explicit owner
authorization from the clean checkpoint
`cd5177a3d71e7c7a4553115108f70fd1bbd8b657` (tree
`ea916109ecc63eb6ad7adc77ac14d3157745e6c5`), which contains the correction
commit `d04e67fca467507dfd7d91f32e16e20ffa137eeb` (tree
`ac073ce0d2a5a22b71be3b2a8fa8cc384a7bc197`), with

`build_release.ps1 -Mode installed -Channel release -Version 0.8.2 -OfflineWebView2 -ReleaseOcr`.

- Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.8.2-x64.exe`,
  337,998,843 bytes, SHA-256
  `3EFD228332DDA2B1A3BC6460773660AAA268C98F90F41F889C9FDE72B1B09D7B`.
- Frozen engine: 128 files, tree
  `d7dc5af6def2e0cb49d5a2d2932f7b81b7744c732965eb36511559ec3223d058`,
  `bim_bridge.exe` `ED6C8450F0A8D129890D90D483241F63E98168ED3BB2B716668ED4B770CD54D0`.
  The same payload was extracted from the installer and exercised directly.
- Bundled approved OCR payload unchanged (RapidOCR 3.10.0 / ONNX Runtime
  1.31.0 / CPUExecutionProvider; manifest
  `ppocrv6-small-onnx-rapidocr-3.10.0`; marker schema 1.1.0, `-ReleaseOcr`,
  bound to the 0.8.2 executable and source commit).
- Source and extracted-engine regression: full 116 native **116/116**
  identities, 3,269 annotations, **330 V2 + 4 V1** comparisons, **38**
  findings (20 `R-B1`, 18 `R-D1`); 17184 native **44/44** identities/title
  blocks, 442 annotations, 4/4 rotated OCR regions, 1 advisory `R-H1`, 0
  comparisons; 17184 image-only **5/5** identities with **0** false ambiguity
  and **5/5** exact project numbers; mixed `MIX-R02`/`MIX-R03` project and
  discipline `native`; `MIX-L03` native B41 identity without false ambiguity;
  zero external provider requests in every run.
- The 4 V1 rows are the existing `COLUMN TYPE S2` cross-section width/depth
  equality stage (500/500), reported separately; they are not part of the
  historical 0.7.2 V2 baseline and create no finding.
- No schema, migration, comparator, provider, scheduler, bridge or installer
  identity change. `INDEX_RULE_VERSION` 2.6.0 and schema v18 are unchanged.
  The installed 0.8.0, packaged 0.8.1 and 0.8.0/0.8.1 installers are untouched.
- Upgrade package: `dist/handoff/installer-0.8.2-upgrade-from-0.8.0/` with
  the 0.8.2 installer, 0.8.1/0.8.0 rollback installers, synthetic fixtures,
  backup/verify/check scripts and `SHA256SUMS.txt` (23/23 PASS). Installed-GUI
  operation, native Save As and the actual in-place upgrade remain **not
  verified**; no USB medium was assumed or written.

## NATIVE/OCR INTEGRATION CORRECTION - metadata and identity precedence (unreleased; 2026-10-28)

Record: `NATIVE_OCR_INTEGRATION_CORRECTION_RESULT.md`. Implemented in source and
committed as `d04e67fca467507dfd7d91f32e16e20ffa137eeb` (tree
`ac073ce0d2a5a22b71be3b2a8fa8cc384a7bc197`); unreleased, not pushed, not
independently reviewed. The installed 0.8.0, packaged 0.8.1 and frozen engine
are untouched.

- **SCANNED VERKIS METADATA.** A merged OCR project label (`VERKFANG 17184`,
  `VERKFANG17184TEIKNING`) now anchors the structured project block and yields
  the attached project number. A mirrored row frame handles rotated OCR that
  reports the opposite reading direction, the sheet-zone filter checks all page
  edges, and truncated tile fragments are collapsed within a row. On the five
  17184 scans, project number moved from 0/5 to 5/5; project and discipline moved
  from 0/5 to 5/5 diacritic-insensitive (0/5 and 2/5 exact because OCR loses
  `Ð`/`Æ`). The 150 DPI page now selects the Verkis profile.
- **OCR IDENTITY FRAGMENTS.** A prefix/suffix fragment of a complete title-block
  identifier is recorded as rejected evidence, not a competing admitted
  identity. The 116 image-only false ambiguity fell from 3/5 to 0/5 and
  `MIX-L03` is no longer ambiguous. Complete but different identifiers remain an
  explicit conflict (`A-101` vs `A-201` tests still pass). Same-region duplicate
  observations are collapsed only when the boxes describe the same visual token.
- **NATIVE PRECEDENCE.** An intact native Verkis project block is used for the
  positional project/discipline/title rows; OCR duplicates are evidence but are
  not concatenated into the field. `MIX-R02` and `MIX-R03` now report the exact
  native project and discipline with native origin; `MIX-R01` recovers its OCR
  project number.
- **REGRESSIONS.** Historical 116 suite: 116/116 identities, 3,269 annotations,
  330 V2 + 4 V1 native comparisons, 38 findings (20 `R-B1`, 18 `R-D1`). 17184
  native: 44/44 identities/title blocks, 442 annotations, 0 comparisons, 1
  advisory `R-H1`; rotated 4/4. The five scanned 17184 pages keep 0 admitted
  comparisons and 12 truthful advisories (5 filename `R-A1`, 7 missing-reference
  `R-D1`). Full Python suite: 2,466 passed, 18 skipped.
- No schema, migration, comparator, provider, scheduler, bridge, installer or
  frozen-engine change. `INDEX_RULE_VERSION` 2.6.0 and schema v18 are unchanged.
  A new immutable 0.8.2 build is recommended after independent review; do not
  build or install it without authorization.

## INSTALLER 0.8.1 - real-drawing correction packaged (unreleased; 2026-10-28)

Record: `INSTALLER_081_REAL_DRAWING_FIX_HANDOFF.md` (local-only; it names the
real folder and is excluded from Git). Built from the corrected checkpoint
`430934561ad277cb7d5e2baf0367dcd29e3cf028` (tree
`a6c71142b01a87854f8671ee17c5d6779ed83179`) with

`build_release.ps1 -Mode installed -Channel release -Version 0.8.1 -OfflineWebView2 -ReleaseOcr`.

- Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.8.1-x64.exe`,
  338,000,110 bytes, SHA-256
  `86A50651F04930D527FA2E50D4934FDAC64689D87C7881E940763667A31C2B97`.
- Frozen engine: 128 files, tree
  `e9d83baad12c675f995ec516c2b2d8cdb5824a7230d8c35f290bebb3d230ac03`,
  `bim_bridge.exe` `7AF7D13ADE938CCD7CCFF2B31C6216136E0694B55ED7D4D25858BED1990DBA2E`.
- Bundled approved OCR payload unchanged (RapidOCR 3.10.0 / ONNX Runtime
  1.31.0 / CPUExecutionProvider; manifest
  `ppocrv6-small-onnx-rapidocr-3.10.0`; marker schema 1.1.0, `-ReleaseOcr`).
- Engine-level qualification: 44/44 real identities and title blocks, 4/4
  rotated-page OCR regions, 442 annotations/0 chains/0 V1 pairs, 1 advisory
  `R-H1`, image-only 2/2 identities and 26/26 regions, historical Core 3A/Core
  3B/OCR fixtures identical to their recorded 0.8.0 expectations, zero
  provider responses.
- The 0.8.0 installer is unchanged
  (`EADFA9C0C1C38302232F5BF44F949529E13E35AB7744CA3F0E0427077E73B5D3`).
- No schema, migration, comparator, provider, scheduler, bridge or installer
  identity change. Installed-GUI operation, native Save As and the actual
  in-place 0.8.0 -> 0.8.1 upgrade are **not verified**. No USB medium was
  attached; the verified package is staged under
  `dist/handoff/installer-0.8.1-upgrade-from-0.8.0/`.

## REAL DRAWING 17184 - Verkis identity/title-block/rotation correction (unreleased; 2026-10-28)

Record: `REAL_DRAWING_17184_FAILURE_ANALYSIS.md`. Implemented in source and
committed as `430934561ad277cb7d5e2baf0367dcd29e3cf028`; unreleased and not
independently reviewed. The installed 0.8.0 application is untouched.

- **DOT-SEPARATED SHEET NUMBERS.** The shared candidate grammar now recognises
  `C50.030` / `C10.031` while excluding scales, dates and part codes. Filename
  identity therefore resolves without a new producer-specific filename rule.
- **VERKIS TITLE BLOCK.** A data-driven `verkis_is` profile reads
  `VERKFANG`/`TEIKNING` inline values, newest revision rows above
  `ÚTG`/`DAGS`/`SKÝRINGAR`/`HANNAÐ`, the unlabeled location/project/discipline/
  drawing-title block, and the issue suffix after the drawing number. Label
  clusters prefer labelled regions over a producer prior, and the block reader
  rejects sheet-zone letters and revision-history rows.
- **ROTATED PAGE FRAME.** Title-block, project-metadata and OCR planning use the
  unrotated CropBox frame, because PyMuPDF text coordinates are unrotated while
  `page.rect` swaps width/height for `/Rotate` 90/270. The stored display frame
  remains unchanged for the viewer. This removes the inverted OCR region bbox
  (`region bbox must be ordered`) that aborted OCR on the four rotated sheets.
- **OCR-LINE LABEL TOLERANCE.** Profile detection also considers tokens of short
  merged OCR lines (`VERKFANG 03076 TEIKNING`), and a structured producer bottom
  strip is a last-resort title-block region when OCR merges every label. A
  trailing issue token (`C50.101 A`) is accepted as standalone only for
  OCR/fused evidence; native drawing stamps cannot compete with the labelled
  identity. A scanned image block is no longer deduplicated away by an
  overlapping title-block prior, and an OCR-only value inside a labelled/native
  title block is preserved as raw competing evidence without becoming a second
  admitted identity or a false conflict.
- **FALSE-POSITIVE GUARDS.** A body reference embedded in prose is not admitted
  as the page identity, and a concrete strength/exposure class
  (`C30/37-25-XC3`) is neither an identity nor a reference. `resolved_self`
  references are no longer reported as unresolved. R-H1 treats dots as
  component separators consistently with identity extraction.
- **EVIDENCE.** Synthetic regression `tests/test_real_drawing_verkis_regression.py`
  (8 tests). Real folder: 44/44 sheet identities resolved (native; 4 rotated
  sheets OCR-corroborated), both PDF reports built, project draft extracts
  `17184`, 44 drawing numbers and reports the four mixed `03076` sheets as
  conflicts. Two real pages rendered to image-only 200 DPI JPEG scans resolve
  their identity from OCR alone (26/26 OCR regions). No dimension-chain
  comparison subject exists on this set (`V1 pairs considered 0`), so the
  reports state that limitation rather than claiming a comparison result.
- **BOUNDARIES.** No schema, OCR model, comparator, V1/V2 policy, provider,
  scheduler, bridge, Rust, installer, release or installed-data change. No
  `INDEX_RULE_VERSION` bump: a new Full Review creates a new run; an existing
  run must be re-run to pick up the corrected extraction. The folder mixes
  project `17184` with four `03076` sheets; the draft reports the conflict
  instead of silently choosing one.

## INSTALLER PHASE 2 - release-channel OCR authority (unreleased; 2026-10-27)

Record: `INSTALLER_PHASE2_WINDOWS_QUALIFICATION.md` (Phase 2 build record).
Implemented in source; not an independent review or certification.

- **DISTINCT RELEASE AUTHORITY.** `build_release.ps1` gains `-ReleaseOcr`, valid
  only with `-Channel release` and `-Mode installed`. It packages the same
  pinned, compiled-approval OCR runtime and model payload as the development
  `-QualificationOcr` path. The two switches are mutually exclusive; a release
  without `-ReleaseOcr` remains native-only, and `-QualificationOcr` remains
  refused outside the qualification channel.
- **MARKER BINDING.** The marker records `-ReleaseOcr` for a release build and
  `-QualificationOcr` for a development qualification build. The runtime accepts
  exactly those two switches; the compiled approval record, executable digest,
  model digests and staged tree remain authoritative. A marker relabelled from
  one authority to the other is refused by both the build-time guard and the
  runtime validator.
- **BOUNDARIES.** No schema, comparator, OCR evidence-policy, provider-routing,
  Tauri/Rust, installed-data or release change. The approved model, runtime and
  composite-digest constants are unchanged; only the accepted explicit build
  switches are extended.
- **BUILD RESULT.** A clean release-channel build produced the unsigned
  internal-test candidate installer
  `Teikningayfirferd-Setup-0.8.0-x64.exe` (SHA-256 `EADFA9C0…`) with the
  128-file qualified engine (tree `ee14578…`). Frozen-engine OCR, V1, Core
  3A/3B, offline V2 and both PDF builders passed with zero provider requests.
  Installed-GUI and native Save As qualification are **NOT VERIFIED** (no
  disposable Windows VM/profile); the explicit live-V2 provider action remains
  a pre-distribution boundary. See `INSTALLER_PHASE2_WINDOWS_QUALIFICATION.md`.

## INSTALLER PHASE 1-S - frozen OCR model-directory authority (unreleased; 2026-10-27)

Record: `INSTALLER_PHASE1S_MODEL_DIRECTORY_CORRECTION.md` and
`snapshots/installer_phase1s/`. Implementer's evidence only; not an independent
review, certification, installer, release or push.

- **VALIDATED DIRECTORY == LOADED DIRECTORY.** A qualified frozen engine now
  resolves the model directory through `ocr_feature.resolve_ocr_model_dir()`
  and loads the bundled approved `ocr_models` directory itself. An explicit
  `--ocr-model-dir` that is not an absolute canonical path resolving to that
  exact directory is refused (`ocr_qualification_model_dir_unapproved` or
  `ocr_qualification_path_escape`) before any `OcrEngine` or inference is
  constructed. Relative paths, `..` traversal, junctions, symlinks and aliases
  are refused. Source development keeps the explicit override.
- **LOADER RE-CHECKS THE COMPILED RECORD.** In a frozen build `OcrEngine`
  refuses a non-bundled directory and re-verifies the loaded manifest and all
  three model identities/digests against `ocr_model_approval.py` in
  `verify_models()`, `initialize()` and `doctor()`. A model + manifest rewritten
  together after qualification therefore fails before the backend is built.
- **TRUTHFUL REFUSAL.** `ocr_status()` reports `model_dir`,
  `model_dir_authorized` and the explicit refusal; indexing records
  `OCR is unavailable: <code>: <message>` and partial coverage. The selected
  approved directory, manifest id, composite digest, marker hash and model keys
  are persisted as an `ocr_model_authority` run event (no schema change). Native
  Core 3A/3B analysis and offline V2 continue; no provider fallback occurs.
- **EVIDENCE.** The qualified frozen matrix (13 passed, 1 skipped) covers the
  approved control, exact approved path, alternate valid/self-consistent/invalid
  bundles, same-bytes unapproved identity, relative/traversal/junction/symlink
  overrides, missing/corrupt bundled models, empty/forged markers, native-only
  override, repeated Full Review, Core 3A/3B preservation and offline V2 with
  zero provider requests. A local TCP canary accepted no connection. Two OCR
  freezes from the modified source were byte-identical before the marker.

## INSTALLER PHASE 1-R - qualification authorization and native-only isolation (unreleased; 2026-10-27)

Record: `INSTALLER_PHASE1R_AUTHORIZATION_AND_ISOLATION_CORRECTION.md` and
`snapshots/installer_phase1r/`. Implementer's evidence only; not an independent
review, certification, installer, release or push.

- **STRICT QUALIFICATION AUTHORIZATION.** The frozen runtime no longer treats
  the presence of `QUALIFICATION_AUTHORIZED` as authorization. Marker schema
  **1.1.0** is validated against a source-controlled compiled approval record
  (`bim_engine/ocr_model_approval.py`), including manifest id/composite digest,
  engine/runtime/CPU provider, per-model identity/digest/size, licence/notice
  contents, the exact model allowlist and the staged `bim_bridge.exe` digest.
  Empty, one-byte, malformed, forged, wrong-model, self-consistently substituted,
  extra-resource and symlink/junction-escaped payloads are refused. A refusal
  makes OCR unavailable, records an explicit qualification limitation, preserves
  native analysis and never falls back to a provider.
- **NATIVE-ONLY ISOLATION.** `bim_bridge.spec` explicitly excludes RapidOCR,
  ONNX Runtime, OpenCV, Pillow, pyclipper, omegaconf, YAML and the other OCR-only
  packages when `BIM_OCR_PACKAGING` is off, asserts the collected TOC, and
  `Assert-NativeOnlyFrozenEngine` re-checks the staged tree. Native-only freezes
  from both the default and the OCR-enabled interpreter contain no OCR runtime,
  model payload or marker; native Core 3B comparison still works.
- **TOOLCHAIN AND CHANNEL GUARDS.** Every freeze asserts Python 3.12.10 and
  PyInstaller 6.22.3; an OCR freeze also asserts hooks-contrib 2026.9 and is
  refused outside `-Channel qualification`. Freeze summaries record toolchain,
  requirements-lock hashes, native isolation and the qualification record.
- **EVIDENCE.** Repeated same-toolchain OCR freezes produced identical
  pre-marker freeze trees and `bim_bridge.exe` SHA-256. The authorized frozen
  engine read synthetic scanned `550` (confidence 0.99999), ran Core 3A/3B and
  both PDFs, and completed V2 offline with zero provider requests and zero canary
  connections. No schema, Tauri/Rust, installer, installed-data, release, tag or
  push change.

## INSTALLER PHASE 1 - frozen offline OCR packaging and qualification (unreleased; 2026-10-27)

Record: `INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md`. Implementer's evidence
only; not an independent review, certification, installer, release or push.

- **EXPLICIT OCR PACKAGING PATH.** `build_release.ps1` gains
  `-QualificationOcr` and `-FreezeOnly`. A normal freeze remains native-only and
  unchanged. The OCR switch sets `BIM_OCR_PACKAGING=1`, requires the exact
  `requirements-ocr.txt` pins, collects RapidOCR 3.10.0, ONNX Runtime 1.31.0
  CPU, OpenCV 5.0.0.93, Pillow 13.0.0 and the three verified ONNX models, and
  writes the `QUALIFICATION_AUTHORIZED` marker only into the staged engine.
  `-FreezeOnly` builds no desktop application and no installer.
- **FAIL-CLOSED PAYLOAD.** `desktop/packaging/bim_bridge.spec` refuses dependency
  drift, a missing package, a missing/wrong-sized/hash-mismatched model, a
  missing licence/notice and a source-tree marker. `PIL` is no longer excluded;
  `pytesseract` and GPU/Paddle/TensorRT/MNN backends remain excluded. A normal
  staged engine containing the marker is refused. Missing marker, missing model
  and corrupted model all leave OCR unavailable while native analysis remains
  valid; no provider fallback occurs.
- **REAL FROZEN INFERENCE.** The final isolated frozen engine performed genuine
  local RapidOCR/ONNX inference on a synthetic scanned width: `550`,
  confidence 0.99999, composite model SHA-256 `8300A3F6...D179`; 1 OCR run/region/
  line, 1 OCR-assisted advisory finding, native V1 comparison intact, V2 offline
  pass completed with 0 provider requests and 0 external requests. Both PDF kinds
  rendered. No real-drawing accuracy claim is made.
- **REGRESSION.** Frozen Core 3A (`cross_view_status=completed`, 2 views, 2
  pairs) and Core 3B (`cross_revision_status=completed`, 2 pairs, 2 revision
  changes) passed; source Core 3A/3B 93 passed; full Python 2421 passed / 11
  skipped plus 23 real-OCR tests; packaging guards passed. Frozen acceptance
  tests: 4 passed.
- **REPRODUCIBLE FREEZE.** The build pins `SOURCE_DATE_EPOCH` to the source
  commit time and `PYTHONHASHSEED=0`; two repeated OCR freezes produced identical
  freeze tree `296c641c...` and `bim_bridge.exe` SHA-256
  `AB4F4281...AD72`. Full-installer reproducibility is not claimed.
- **BOUNDARIES.** No schema (v18 unchanged), comparator, OCR policy, finding
  materialization, provider routing, Tauri/Rust, installer, release or
  installed-data change. `doctor()` gains additive `execution_provider` and
  `onnxruntime_providers` diagnostics. Packaging workflow 1.4.0;
  `ocr_qualification` manifest object added. No commit/push/tag.

## CORE 3B-P - Truthful PDF execution, coverage and provider usage (unreleased; 2026-10-27)

Record: `CORE3BP_PDF_TRUTH_CORRECTION.md`. Implementer's evidence only; not an
independent review, certification, release or push. This corrects the single
independently confirmed Core 3B acceptance blocker in both production PDF kinds.

- **NO FALSE "UNUSED PROVIDER".** `collect_report_data` no longer derives provider
  usage from a configured provider name or from `analysis_mode.v2` alone. A V1
  run now projects the persisted `visual_model_responses` of its own
  `visual_runs` and distinguishes configured / attempted / used / scripted /
  offline / unknown. The accepted legacy run with eight DeepSeek HTTP 200
  responses is disclosed as confirmed external activity; it is not described as
  "configured but unused" or "all analysis local".
- **NO FALSE COMPLETION/COVERAGE.** The shared execution projection now consults
  the latest persisted `phase=full` visual run. A `completed_with_failures` pass,
  a failed/stopped/interrupted/paused/running pass, or incomplete page coverage
  yields `Lokið með villum`, `Mistókst`, `Staðvað`, `Rofið`, `Í bið`, `Í vinnslu`
  or `Óvíst` and `Hlutaþekja`; it can no longer print `Lokið` + `Full
  verkfræðileg þekja` solely because detection completed. `analysis_coverage`
  gains explicit `visual_pass_complete`/`visual_pass_limitations` and its rules
  become partial when the visual scope is incomplete.
- **FINDINGS PRESERVED.** Detection findings and accepted reviews remain visible;
  a failed visual task creates no finding and no optimistic status. Both PDF kinds
  and the Results status helper read the same projection; long limitation text
  wraps.
- **VERSIONS.** `CONTRACT_VERSION` **1.24.0**; PDF report **1.5.5**. V1 native
  comparison 1.8.0, cross-revision adapter 1.2.0, dimension skill 1.7.0,
  `COVERAGE_VERSION` 1.6.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged.
- **BOUNDARIES.** No comparator, revision-identity admission, OCR identity
  authority, V1/V2 scheduling, visual resume, provider routing, network
  authorization, SQLite schema, finding materialization or review-persistence
  change; no provider request. Evidence: `tests/test_core3bp_pdf_truth.py`
  (17 tests), the neighboring report/contract suites, full Python **2406 passed,
  14 skipped**, desktop typecheck/status (13 scenarios), Rust **171 passed, 1
  ignored**, packaging guards, and rendered production PDFs from copied isolated
  Core 3BF runs.

## CORE 3B-F - OCR identity authority and Full Review visual resume (unreleased; 2026-10-27)

Record: `CORE3BF_IDENTITY_AND_RESUME_CORRECTION.md`. Implementer's evidence only;
not an independent review, certification, release or push. This corrects the two
independently confirmed Core 3B blockers.

- **OCR-ONLY IDENTITY IS NOT A BASE.** Cross-revision admission now consults the
  persisted identity authority. A page with
  `ocr_only_titleblock_identity=true` or `titleblock_evidence_origin="ocr"` is
  refused with `revision_pair_printed_identity_ocr_supported`; a missing or
  unrecognised origin is refused with
  `revision_pair_printed_identity_authority_unproven`. Native and fused
  title-block identity remain admitted. A field named
  `titleblock_identifier` is not proof of native evidence, and filename
  agreement is not corroboration.
- **REQUIRED FIELDS ARE INDEPENDENT.** The identity layer now additively persists
  `evidence_json.titleblock_field_origins` from the existing field evidence
  origin (no schema change). Revision and project evidence must each be native;
  an OCR, fused, unknown or legacy-missing per-field origin refuses the pair with
  `revision_pair_evidence_authority_unproven`. A native drawing number cannot
  corroborate an OCR-read revision/project value. Refusals create no finding,
  preserve the exact pair and actual origin, and make coverage partial.
- **NO FALSE OCR REVISION.** Two OCR-only readings that appear to match despite
  different source numbers are refused; no `revision_dimension_change` is
  produced. Existing filename-only, ambiguous, placeholder, missing, revision,
  project, context and source refusals are preserved.
- **VISUAL RESUME DECISION CORRECTED.** The shell now asks the engine for the
  persisted `phase=full` visual run before forwarding `--resume`. A
  comparison-only `v1_native_dimension_comparison` checkpoint no longer triggers
  `VisualRunNotFoundError`; a genuine new full visual pass is established.
  Existing full runs are still resumed under the engine's strict compatibility
  checks, and V2 keeps its own ledger/resume semantics. A status-probe failure
  preserves the original fail-closed resume path. The engine still refuses a
  resume it cannot honour; the error is not suppressed.
- **TRUTHFUL FAILURE DISPLAY.** A failed job step now shows the failed step and
  the Icelandic `job.error` in the project progress card; technical detail is
  logged, not rendered as a raw traceback. Completed execution with incomplete
  engineering coverage remains a partial/limitation state, not a crash.
- **VERSIONS.** `CONTRACT_VERSION` **1.23.0**; V1 native comparison **1.8.0**;
  cross-revision adapter **1.2.0**; PDF report **1.5.4**; `COVERAGE_VERSION`
  1.6.0, dimension skill 1.7.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18
  unchanged. Phase 5H/5I registry entries record the authorized
  `visual_controller.py` rebaseline. No schema/migration, comparator, provider,
  OCR engine, scheduler, bridge/installer or release change.
- **EVIDENCE.** `tests/test_core3b_cross_revision.py` (39 tests) and
  `tests/test_core3bf_resume_phase.py` (2 tests); full Python **2390 passed, 14
  skipped**; desktop typecheck/layout/analysis/analysis-copy **115/115 layout**
  plus typecheck and analysis contracts; Rust **171 passed, 1 ignored**; all
  packaging guards passed. Actual Tauri/WebView2 source app with isolated
  synthetic roots: a normal V2 fresh full review produced two V1 revision
  findings, V2 partial and zero external requests; a visible-UI V1 resume with a
  comparison-only checkpoint created a real full visual pass (3/3 tasks,
  `scripted_fixture`, `is_live=0`) and preserved both findings; OCR-only and
  mixed-origin projects refused with partial coverage and correct reasons; both
  PDFs carried the refusal/revision text. **Disclosed verification incident:** the
  first V1 GUI resume used the configured DeepSeek provider with synthetic PDFs
  only (8 HTTP 200 responses) in the isolated root; it is excluded from the
  no-network claim. A later null-provider attempt was refused locally with no HTTP
  and failed honestly in the UI. The native Save As dialog and a human-review UI
  action were **not automated**. Evidence: `snapshots/core3bf/`.

## CORE 3B-R - cross-revision printed-identity authority correction (unreleased; 2026-10-27)

Record: `CORE3BR_IDENTITY_CORRECTION.md`. Implementer's evidence only; not an
independent review, certification, release or push. This corrects the two
independently confirmed Core 3B revision-identity defects.

- **FILENAME-ONLY IDENTITY IS NOT A BASE.** Cross-revision admission now reads
  `drawing_identities.titleblock_identifier` (and its normalized form), not the
  full identity. Two files with the same filename in different folders and no
  printed number are refused with
  `revision_pair_printed_identity_missing`; no base is fabricated and no
  revision-change finding is created.
- **PERSISTED AMBIGUITY IS REFUSED.** Any non-empty
  `drawing_identities.evidence_json.ambiguity`, or independently re-derived
  competing admitted title-block hypotheses, refuses the pair with
  `revision_pair_printed_identity_ambiguous`. A selected primary display number
  is never treated as an unambiguous authoritative identity.
- **DISTINCT REFUSALS AND COVERAGE.** Missing, ambiguous and (for an
  already-admitted malformed value) placeholder printed identities are distinct
  reasons. A refusal preserves the exact page pair, creates no finding and makes
  engineering coverage partial. Valid pairs elsewhere in the same run remain
  admitted; an unrelated project or drawing pair is not made incomplete merely
  for lacking a revision relationship.
- **BOUND PROVENANCE.** `revision_pair.identity_evidence` records both page
  identities, printed and normalized title-block identifiers, filename context,
  agreement classification, ambiguity evaluation, identifier source/evidence
  origin and the admission reason. Each side carries the same fields. Comparator
  reorientation swaps the identity evidence with the source/target sides.
- **NO COMPARATOR/PARSER/OCR CHANGE.** `skill_dimension.compare_dimension_pairs`,
  same-revision cross-sheet comparison, Core 3A cross-view comparison,
  native/OCR admission, V2 materialization, duplicate suppression, finding
  freshness, human-review preservation, the relationship graph and schema v18
  are unchanged. A revision change remains an inquiry, not a confirmed defect;
  `revision_order_known=false` remains.
- **VERSIONS.** `CONTRACT_VERSION` **1.22.0**; V1 native comparison **1.7.0**;
  cross-revision adapter **1.1.0**; PDF report **1.5.3**; `COVERAGE_VERSION`
  1.6.0, dimension skill 1.7.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18
  unchanged. No schema/migration, provider, OCR engine, scheduler,
  bridge/installer or release change.
- **EVIDENCE.** `tests/test_core3b_cross_revision.py` (31 tests) plus the full
  Python **2380 passed, 14 skipped**; desktop typecheck/layout/analysis/
  analysis-copy **114 passed**; Rust **165 passed, 1 ignored** (162 lib + 3
  integration); all four packaging guards passed. The actual Tauri/WebView2
  development app was run with isolated synthetic roots through the normal
  offline Full Review action: filename-only and competing printed identities were
  refused with partial coverage and no finding, the valid printed pair produced
  two advisory revision changes, equal values produced none, and Results plus
  both PDFs carried the same persisted evidence. Repeated resumes did not
  duplicate findings, comparisons or refusals. The native GUI Save As dialog was
  **not automated**. No remote provider was observed or required. Evidence:
  `snapshots/core3br/`.

## CORE 3B - cross-revision engineering comparison (unreleased; 2026-10-27)

Record: `CORE3B_CROSS_REVISION_IMPLEMENTATION.md`. Implementer's evidence only;
not an independent review, certification, release or push.

- **EXPLICIT REVISION-PAIR ADMISSION.** The existing V1 page-pair comparator now
  admits a narrowly proven `drawing_revision_of` pair: the same complete
  normalized printed drawing number, two distinct complete non-placeholder
  explicit revisions, the same normalized project, a positively agreeing
  discipline/type/category with no conflicting context field, current source
  bytes, a shared explicit element mark and native printed-mm S-chains. The
  slice does not parse a revision suffix out of a drawing number, does not pair
  similar-looking identifiers, and does not infer physical-instance identity.
- **REVISION CHANGE IS NOT A DEFECT.** Equal values are completed
  `comparable_equal` comparisons with no finding. A changed value is persisted
  as `revision_dimension_change`, severity `inquiry`, confidence
  `revision_change`, with Icelandic text that says it is a revision change, not
  a confirmed design error, and that neither revision is asserted to be newer or
  correct. No chronology is invented (`revision_order_known=false`). The
  comparator still decides equality/difference/incompatibility; the read path
  re-orients the revision proof to the exact comparator anchors and checks page,
  value, unit and chain key.
- **REFUSAL, QUARANTINE AND FAILURE.** Missing/ambiguous/placeholder revisions,
  an unproven base, project/context/source mismatch and OCR-assisted evidence
  are refused (historical `revision_mismatch` is preserved; an additive
  `revision_pair_refusal` records the precise reason). Quarantined same-subject
  chains on a proven pair are coverage limitations without admission or
  finding. Refusal, quarantine, a failed/deferred cross-revision pass or a
  failed native pass makes engineering coverage partial; no finding is
  fabricated.
- **V2 DUPLICATE PROVENANCE.** V2 materialization authority is unchanged. A V2
  `conflicting_dimension` claim that exactly or subject-equivalently matches a
  canonical V1 revision change is attached as `duplicate_claims` /
  `duplicate_comparisons` (including its review status/note) and is excluded
  from current comparison/finding counts. A stale V1 revision claim never
  absorbs a current V2 claim. Same-revision V1/V2 comparisons still collapse to
  one operator-facing item after the V1 skill version moved ahead.
- **CURRENT VERSUS HISTORY.** The contract adds
  `current_count`/`stale_count`, `by_current_state`/`by_current_kind` and
  `current_revision_changes`. A superseded native container (for example after a
  skill-version change) or a source-mutated comparison is preserved but excluded
  from current totals; Results shows a `Saga (úrelt)` badge/history note and
  both PDFs show a history row. Results and both PDFs count revision changes
  separately from "possible difference" and never label a revision change with
  defect wording.
- **VERSIONS.** `CONTRACT_VERSION` **1.21.0**; V1 native comparison **1.6.0**;
  dimension skill **1.7.0**; cross-revision adapter **1.0.0**; PDF report
  **1.5.2**; `COVERAGE_VERSION` 1.6.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18
  unchanged. The comparison input digest now includes the skill and cross-view/
  cross-revision versions so a version change creates a new container instead of
  reusing stale claims. The Phase 5H tracked `constants.py` hash was
  re-baselined through the logged Phase 5H/5I mechanism. No new parser,
  comparator, graph, evidence store, scheduler, provider or OCR path; V2,
  installed/frozen analysis, the view-reference property gate and later CORE
  slices are untouched.
- **EVIDENCE.** `tests/test_core3b_cross_revision.py` (21 tests) plus the full
  Python **2370 passed, 14 skipped**; desktop typecheck/layout/localization/
  analysis contracts passed; Rust **165 passed, 1 ignored**; all four packaging
  guards passed. The actual Tauri/WebView2 development app was run against
  isolated roots with changed/equal/three-revision/unproven-base projects
  through the normal offline Full Review action, including current-vs-history
  counts, an accepted review surviving a repeat run, a source-mutation warning
  and restore, and both PDFs from the same persisted runs. The native GUI save
  dialog was **not automated**. No remote provider was used
  (`provider_live=false`, `live_requests=0`, `external_requests=0`). Evidence:
  `snapshots/core3b/`.

## CORE 3A-F - cross-view failure propagation correction (unreleased; 2026-10-26)

Record: `CORE3AF_FAILURE_PROPAGATION_CORRECTION.md`. Implementer's evidence
only; not an independent review, certification, release or push. This corrects
the single confirmed Core 3A-R acceptance blocker B-1.

- **FAILED CROSS-VIEW PASS IS AN ENGINEERING GAP.** The persisted
  `cross_view_status` is now authoritative outside the nested cross-view
  projection. `cross_view_engineering_gap()` treats a missing key (legacy) and
  `completed`/`not_applicable` as neutral, and every explicit
  `failed`/`stopped`/`interrupted`/other lifecycle value as an engineering gap.
  `NativeComparisonReport.engineering_complete` and `cross_view_limited`, the
  detection rule-completeness calculation and
  `review_contract._engineering_coverage` all consume that rule instead of
  checking only `failed` in one place.
- **TOP-LEVEL COVERAGE, RESULTS AND BOTH PDFS.** A failed/stopped/interrupted
  cross-view pass makes `analysis_coverage.overall_status` partial and
  `engineering_rules` partial, adds explicit failure/limitation text, and is
  shown in the contract notes. Results no longer suppresses the comparison stage
  for non-completed statuses; the stage is `Mistókst` (failed) or partial with
  Icelandic stopped/interrupted copy, and the overall done stage is never
  `Lokið` while the comparison stage is failed/partial. The management coverage
  label and the detailed `V1 gerðarstigur — þekja` row cannot claim full coverage
  while the gap exists. Existing comparisons, findings and accepted reviews are
  preserved; no finding is fabricated.
- **VERSIONS.** `CONTRACT_VERSION` **1.20.0**; PDF report **1.5.1**;
  `COVERAGE_VERSION` 1.6.0, V1 native comparison **1.5.0**, cross-view adapter
  **1.1.0**, `INDEX_RULE_VERSION` 2.6.0 and schema v18 are unchanged. The
  persisted comparison-report shape is unchanged, so a legacy report without
  cross-view metadata is not treated as failed and is not made stale merely by
  this correction. No schema, comparator, evidence-admission, finding-
  materialization, source-freshness, provider, OCR, scheduler, bridge/installer
  or installed-release change.
- **EVIDENCE.** `tests/test_core3af_failure_propagation.py` (10 tests) covers
  equal values, a supported discrepancy, quarantine, failed with no findings,
  failed after persisted findings, stopped/interrupted, not applicable, a legacy
  completed run without cross-view metadata, and failed cross-view alongside
  completed V1 and V2 work, reconciling persisted status, projection, detection
  completeness, top-level coverage, Results contract data and both PDFs. Full
  Python **2349 passed, 14 skipped** after the version-assertion update (the
  first run had one expected `CONTRACT_VERSION` assertion failure, now fixed);
  desktop typecheck and contracts **109/109**; Rust **165 passed, 1 ignored**.
  The actual Tauri/WebView2 development app was run against isolated synthetic
  roots; it showed the failed comparison stage and partial coverage, and the
  production report builder rendered both PDFs from the same persisted run. The
  native GUI save dialog was not automated.

## CORE 3A-R - cross-view evidence correctness, coverage and reporting repair (unreleased; 2026-10-26)

Record: `CORE3AR_CORRECTION_AND_VALIDATION.md`. Implementer's evidence only;
not an independent review, certification, release or push. This supersedes the
three confirmed Core 3A defects recorded in
`CORE3A_INDEPENDENT_ENGINEERING_ACCEPTANCE.md`.

- **F1 - PAIR-BOUND EVIDENCE.** Cross-view pair evidence was stored in anchor
  order (`views[0]` by view key) while the authoritative comparator orders a
  subject group by value. `CrossViewAnalysis.evidence_for` now returns the stored
  evidence oriented to the **actual** `(source, target)` comparator pair, swapping
  view identity, chain keys and applied scale together and re-validating both
  view keys and both chain keys. A mismatch returns no evidence and produces no
  claim. Comparison values, coordinates, headings, units, directions and chain
  keys stay bound to their original view. No comparator change.
- **F2 - QUARANTINED EVIDENCE IS VISIBLE, NOT ADMISSIBLE.** A same-mark S-chain
  missing a printed class note or explicit millimetre declaration was skipped
  before view membership, so the pass could report `engineering_complete=true`.
  The adapter now resolves the view membership of rejected same-mark candidates
  (`chain_view_membership`), records one durable
  `quarantined_cross_view_candidate` limitation per `(mark, property,
  validation_status)`, exposes `cross_view_quarantined_candidates`, and makes the
  stored/projected coverage partial with explicit limitation text. Rejected
  evidence never becomes comparable and never produces a finding. A rejected
  duplicate of an admitted reading and an unrelated single-view annotation do not
  reduce coverage.
- **F3 - COUNTING UNITS AND PDF EVIDENCE.** The UI no longer labels a property
  comparison count as a count of views. The contract exposes distinct views,
  considered/admitted view pairs, considered/admitted property comparisons and
  quarantined candidates; refusal events are counted once. The management PDF
  gains a wrapped cross-view section showing both full headings, both values and
  units, element/property, drawing/page identity, coordinates, chain keys and
  advisory authority; the detailed PDF shows the same block. Long headings are
  not clipped. No whole-template redesign.
- **VERSIONS.** `CONTRACT_VERSION` **1.19.0**; V1 native comparison **1.5.0**;
  cross-view adapter **1.1.0**; PDF report **1.5.0**. `COVERAGE_VERSION` 1.6.0,
  `INDEX_RULE_VERSION` 2.6.0 and schema v18 are unchanged. No schema, comparator,
  provider, OCR, scheduler, bridge/installer or installed-release change.
- **EVIDENCE.** `tests/test_core3ar_correction.py` (15 tests) covers both value
  orientations, reversed enumeration, equal values, repeated comparison, source
  mutation with review preservation, missing note, missing mm, ambiguous identity,
  duplicate/quarantined chains, an unrelated quarantined annotation, a project
  with valid and invalid subjects, long headings, multiple findings and actual
  rendered PDF line bounds. Full Python **2339 passed, 14 skipped**; desktop
  typecheck and contracts **107/107**. The actual Tauri/WebView2 development app
  ran a normal full review from isolated roots, showed the corrected labels and
  orientation, persisted a review, invalidated a finding after a source change
  while preserving the review, and invoked no external provider. The native GUI
  save dialog for report generation was not automated; the PDFs were rendered by
  the production report builder from the GUI-persisted run.

## CORE 3A - first same-sheet cross-view engineering comparison (unreleased; 2026-10-26)

Record: `CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md`. Implementer's evidence
only; not an independent review, certification, release or push.

- **BOUNDED CROSS-VIEW RULE.** One new V1 native type-level comparison: when a
  single sheet carries two unambiguously identified **closed-frame views** with
  printed headings and compatible explicit scales, and each view carries an
  admitted S-mark chain for the same explicit mark, element class, property and
  direction, the existing `skill_dimension` adapter and
  `compare_dimension_pairs` comparator compare the two view-scoped readings. The
  tag bbox and footprint must both be fully inside the same view; the chain's
  printed scale must be one of the view's explicit scales; exactly one reading
  per view and subject is required. Ambiguous/missing view membership, a
  boundary-crossing reading, incompatible scales, a same-view disagreement or
  multiple readings fail closed with a persisted refusal and
  `engineering_complete=false`. A finding is advisory, same-drawing,
  different-view, type-level and requires human review.
- **REUSE, NOT A SECOND PIPELINE.** The pass runs in the existing V1 native
  comparison container (`v1_cross_view`, `same_sheet_distinct_views`), writes the
  existing `visual_comparisons` rows and materialises through the existing
  `visual_findings` fingerprint/review lifecycle. No schema, comparator, evidence
  store, relationship graph, OCR, provider, scheduler or bridge/installer change.
  The comparator's default same-page refusal is unchanged; only an exact
  independently admitted `(page_uid, view_key)` pair is allowed.
- **VIEW REFERENCES REMAIN CLOSED.** The baseline §13.3 note-based cross-view
  property route is not reopened. `view_references._property_gate` still requires
  an independent source-view subject/property signature and its signature
  includes the value, so a genuine discrepancy cannot be expressed; the code
  still projects `comparison_admitted=false` and writes no comparison. The
  missing prerequisite is a value-independent source-view subject/property
  binding. A printed callout is not used as subject identity.
- **V1/V2 MATERIALIZATION RESOLVED.** A focused regression test proves V2
  executes `dimension_consistency` (2 contradictions), persists 2
  `v2_dimension_consistency` comparison rows, then
  `evidence_finding_validation` classifies both as `unsupported_claim`
  (`materialize=false`, `independent_native_corroboration=false`) and opens 2
  `additional_evidence_required` questions. The same logical rows remain V1
  native findings with a V2 provenance variant; no duplicate finding is created.
  The cause is the V2 policy's native-corroboration list, which omits
  `native_tagged_dimension_chain`; this slice documents that gap and does not
  change it.
- **RESULTS/PDF/UI TRUTH.** The project page no longer says "nothing to compare"
  when a same-sheet cross-view comparison ran; it reports the admitted pairs and
  differences and their advisory status. Results and both PDF kinds show the
  same-drawing/different-view scope, values and exact view/chain coordinates.
  Contract **1.18.0**; V1 native comparison **1.4.0**; cross-view adapter
  **1.0.0**; `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged.
- **EVIDENCE.** Synthetic controls for equal, genuine discrepancy, ambiguous or
  missing view membership, different marks, unsupported evidence, repeated
  identical/different chains and changed source; full Python **2324 passed, 14
  skipped**; desktop typecheck and contracts **105/105**; Rust and packaging
  suites passed. The actual Tauri WebView2 GUI was launched against an isolated
  `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`; the project page reported the cross-view
  pairs/differences and Results displayed both findings with exact coordinates.
  No installed/production data, provider, OCR model or network was used.

## Offline Core 2R-F - final blockers and unavailable-source verification (unreleased; 2026-10-26)

Record: `OFFLINE_CORE2RF_FINAL_CORRECTION_2026-10-26.md`. Implementer's evidence
only; not an independent review, certification, release or push.

- **B1 FRESH RUN AFTER SOURCE CHANGE.** The desktop Full Review probes the
  registered manifest read-only (`run-source-status`). A verified readable
  content change creates a new immutable engine run from the project's current
  source collection, updates the registry `run_id` only after discovery is
  durable, and keeps the previous run, findings, comparisons, evidence and human
  review as history. Unchanged content keeps the compatible run; genuine Resume
  never creates a new run and still fails closed on a changed manifest.
- **B2 HONEST EXECUTION STATUS.** One shared projection feeds the Results
  header, summary card, mode note and both PDF kinds. V2 failure/stop/interruption/pause/
  running outrank extraction completion; successful execution with open
  mandatory questions is `completed_with_limits`, not failure.
- **B3 MATERIALIZATION LIFECYCLE.** `v2_canonical_materialization` finalizes its
  own deterministic visual run (`completed` + `completed_at`) only after all
  finding writes succeed, marks the owned run `failed` on error/interruption,
  and reuses the same run id on idempotent resume (no duplicate findings or
  abandoned running row).
- **UNAVAILABLE SOURCE.** Inaccessible/unverifiable source bytes withhold
  `confirmed_current` and each finding's `current_confirmation` without setting
  `machine_stale`, preserve accepted review and notes, and produce explicit
  Results/PDF warnings. Successful verification restores current confirmation;
  genuine content change remains stale until a proper fresh analysis.
  Contract **1.17.0**, source freshness **1.1.0**, finding materialization
  **1.2.0**; `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged.

## Offline Core 2R - integration recovery, correctness repair and desktop acceptance (unreleased; 2026-10-26)

Record: `PHASE57_OFFLINE_CORE2R_2026-10-26.md`. Implementer's evidence only;
this is not an independent review, certification, release or push.

- **D-1 V2 CONCURRENCY.** The default desktop `--max-concurrency 8` no longer
  shares the main thread's SQLite connection with V2 workers. Workers use
  short-lived thread-owned connections; pause/stop is observed on the main
  thread at dependency-wave boundaries; a worker cancellation check never reads
  the durable ledger. No `check_same_thread=False` workaround. Real bridge run:
  5 completed tasks, 4 comparisons, 2 findings, 4 open questions, 0 duplicates.
- **D-2 TRUTHFUL STATUS.** A failed V2 pass durably records `failed` with its
  real reason and unresolved counts. The read-only contract reconciles the
  analysis-mode event with the terminal durable ledger, separates execution,
  engineering coverage and work disposition, and counts unique limited pages
  separately from limitation events. The UI/PDF no longer show a completed
  analysis when V2 failed, no longer turn unresolved questions into pending
  tasks, and no longer say "not started" when work ran. Case C reconciles
  7/6/1/6/5/1, 0 runnable pending, 13 unresolved items in explicit categories.
- **D-3 SOURCE FRESHNESS.** The contract re-hashes every registered source file
  against the recorded snapshot. Changed, missing, replaced or unreadable sources
  mark affected comparisons/findings stale, set `confirmed_current=0`, preserve
  human review as historical, block stale confirmed export and show an Icelandic
  warning in Results and the PDF. A source root that is unavailable is reported
  as unverifiable, not as a false content change.
- **D-4 INPUT ACCOUNTABILITY PDF.** A structured "Inntök og ábyrgð" section in
  management and detailed reports distinguishes selected/PDF/unsupported/
  processed/failed/corrupt occurrences, discovered/registered/unique evidence
  pages, shared reuse, duplicate content, unique limited pages, limitation
  events and work disposition, with exception rows.
- **D-5 DURABLE TERMINAL STATES.** A V1 visual exception is persisted as failed;
  operator stop and unexpected disappearance are distinct resumable
  `stopped`/`interrupted` statuses. A narrow age-guarded startup reconciliation
  only acts on an observed `running` record with claimed tasks, no owning shell
  job and an activity timestamp older than two minutes. The project badge and
  Results derive from the persisted outcome and survive restart.
- **D-6 OCR CLASSIFICATION.** Local `v1_ocr_assisted` findings are no longer
  counted as provider-origin. The contract exposes `ocr_assisted_findings`
  separately; the PDF reports zero external provider findings with an explicit
  local-OCR row and no implication of a remote service.
- **VERSIONS.** `CONTRACT_VERSION` 1.15.0 → **1.16.0**;
  `INPUT_ACCOUNTABILITY_VERSION` 1.0.0 → **1.1.0**; report version 1.3.0 →
  **1.4.0**. `INDEX_RULE_VERSION` 2.6.0, `COVERAGE_VERSION` 1.6.0 and schema v18
  are unchanged. Phase 5H tracked `constants.py` and `visual_controller.py`
  hashes were re-baselined through the logged 5H/5I mechanism.
- **VERIFICATION.** Full Python **2294 passed, 14 skipped**; focused Core 2R
  **83 passed**; Phase 5I **4 passed**; Rust **165 passed, 1 ignored** + 3
  credential tests; typecheck, layout 104/104, analysis and analysis-copy
  contracts passed. Real source Tauri/WebView2 journey performed with isolated
  roots (full review, default concurrency, review/note, PDF export, source
  change, restart, pause/resume, stop/resume). Screenshots and exported PDFs:
  `snapshots/core2r/` and `%TEMP%\kilo\core2r-gui\`.
- **LIMITATIONS.** A GUI OCR-assisted finding was not produced by the chosen
  raster fixture (identity refusal); the classification is covered by the
  real-engine regression test. Sparse-page OCR cost (D-7) and finding-location
  exposure (D-8) remain deferred. Native folder-picker automation, memory
  profiling, keyboard-only accessibility and very large-list performance are
  NOT VERIFIED. No installed data, production database, DEMO21/SLN21,
  credential, consent, provider call, installer, release, tag or push was
  touched.

## Offline Core 2 - standalone full review and input accountability (unreleased; 2026-10-26)

Record: `PHASE56_OFFLINE_CORE2_2026-10-26.md`. Implementer's classification:
`OFFLINE CORE 2 IMPLEMENTATION PASSED — READY FOR INDEPENDENT END-TO-END
ACCEPTANCE`, with the explicit limitation that the graphical source-desktop
action was not automated and no installed/frozen release was produced. This is
not an independent review or certification.

- **NORMAL FULL REVIEW.** The `heild` desktop action now sends an explicit typed
  `offline_full_review`/`ocr` profile through Rust to the bridge. All pipeline
  steps receive it; `detect` runs the accepted deterministic V1 native/OCR
  comparison and `visual` runs the existing V2 engineering layer. The quick
  `grunn` level remains available but is not substituted for a requested full
  review. A frozen build still refuses OCR without its qualification marker.
- **LOCAL OCR.** The bridge no longer constructs its engine configuration with
  OCR permanently disabled for the full-review path. `ocr-status` reports local
  pinned model/backend readiness without inference, migration or network access.
  The UI states available/disabled/unavailable and never presents an
  OCR-dependent page as fully analyzed. Real isolated OCR produced an
  OCR-corroborated V1 finding (`v1_ocr_assisted`) with no provider or network.
- **SCHEMA v18 / INPUT ACCOUNTABILITY.** Additive `run_inputs` and
  `run_input_pages` preserve one durable disposition per selected occurrence,
  including duplicate-content PDFs, unsupported non-PDF files, corrupt,
  encrypted, zero-page and disappeared inputs. Identical bytes at different
  paths keep distinct `input_id`s and share the existing evidence. Historical
  runs use an explicit legacy projection, never an invented disposition.
- **TRUTHFUL PROGRESS AND REPORTING.** Status, review contract and PDF now expose
  selected/PDF/unsupported/corrupt/duplicate counts, discovered and unique
  evidence pages, native/OCR-required/OCR-completed/limited pages, V1/V2
  completion and outstanding work. A run may be fully accountable while only
  partially analyzed; the UI says "Lokið að hluta" and never claims clean
  completion while mandatory work is unresolved.
- **RESUME.** A resumed detect reuses a completed pass only when the indexed
  digest and rule-set version match. An unchanged source reuses OCR cache
  evidence (measured 1.465 s → 0.002 s). Repeated resume does not duplicate
  occurrence/page rows, comparisons or findings.
- **QUALIFICATION.** `snapshots/offline_core2/qualification-2026-10-26.json`
  records cases A–H with exact run IDs: native full review, mixed real OCR,
  input accountability, matching control, pause/resume, OCR unavailable,
  socket-blocked execution and repeatability. Provider keys were removed from
  every child; `provider_requests=0` throughout.
- **VERSIONS.** `SCHEMA_VERSION` **17 → 18**. `CONTRACT_VERSION` **1.14.0 →
  1.15.0**. `INDEX_RULE_VERSION` 2.6.0, `COVERAGE_VERSION` 1.6.0 and the
  accepted OCR evidence-admission rules are unchanged. The Phase 5H tracked
  `constants.py` hash was re-baselined through the logged Phase 5H/5I mechanism.
- **LIMITATIONS.** The installed Windows GUI action was not automated; the
  installed/frozen shell is not wired for OCR; V2 remains native-equivalent and
  does not consume OCR; same-path duplicate selection is not a normal UI
  operation; sparse abnormal pages can cost ~16–24 s each of local OCR.
- **SAFETY.** No installed data, production database, historical DEMO21/SLN21
  collection, credential, DPAPI secret or cloud consent was touched. No
  provider call, installer, release, tag or push was produced.

## Offline Core 1R-G - per-chain evidence freshness (unreleased; 2026-10-26)

Record: `PHASE55_OFFLINE_CORE1RG_2026-10-26.md`. Implementer's classification:
`OFFLINE CORE 1R-G IMPLEMENTATION PASSED — READY FOR TARGETED ACCEPTANCE` (not
an independent review, release authorization or installer).

- **F2-P1 DEFECT.** A chain-dependent V2 comparison could remain current when the
  exact dimension chain it consumed was missing or invalid, provided another
  chain survived on the same page. The read-side freshness check used page-level
  `has_chains`/`chain_comparison_current` fields, which only prove that *some*
  chain exists. In an A/B width pair, deleting only A's width chain left A's
  depth chain in place; the width comparison, its accepted finding,
  `confirmed_current` and the PDF confirmed bucket all remained current.
- **F2-P1 FIX.** `IndexStore.evidence_revalidation_state()` now exposes a
  per-chain projection in addition to the page summary: canonical chain key,
  element mark, property, direction, value, unit, scale, admission/provenance
  compatibility, validation eligibility, own generation and comparison
  eligibility. The value adapter records the exact consumed
  `evidence_geometry.chain_key`. Both the legacy and snapshot compatibility
  paths require that exact chain on every chain-dependent side; historical
  anchors without a key use a strict page/element/property/direction/value/unit/
  footprint/boundary match, with an ambiguous or unprovable match failing
  closed. A surviving depth chain never validates a missing width chain, and a
  same-value chain for another element or property never validates the old
  claim. Missing/incompatible/generation-less chains yield the existing
  `source_evidence_unproven`/`source_evidence_incompatible`/
  `source_evidence_not_comparable` reasons; a legacy chain re-extracted after
  the result yields `source_evidence_revalidated_since_result`.
- **REVIEW / RECOVERY.** Historical findings and accepted reviews are preserved.
  A re-index alone does not reactivate a V2 comparison; a fresh V2
  comparison/materialization of the same value-specific claim restores current
  status with the same finding id and no duplicate. Coverage and engineering
  completion remain partial while an unsupported V2 result exists.
- **VERSIONS.** `CONTRACT_VERSION` **1.13.0 → 1.14.0**. `EVIDENCE_DEPENDENCY_VERSION`
  stays **1.0.0** (snapshot shape unchanged; per-chain read-side validation
  stricter); `COVERAGE_VERSION` 1.6.0 and `INDEX_RULE_VERSION` 2.6.0 are
  unchanged. No schema or migration.
- **TESTS.** New `tests/test_offline_core1rg.py` **10 passed in 4.26 s**:
  consumed width chain deleted and generation missing in both snapshot and
  legacy paths (P1–P4), unchanged-chain control (P5), same-page depth control
  (P6), same-value different-element control (P7), re-created chain with no
  automatic reactivation then fresh-comparison recovery (P8/P10), and a
  persisted non-chain specification comparison not falsely rejected (P9).
  Baseline proof: **7 failed, 3 passed** against `fed7d1d` (the four P1–P4
  cases, P6 and both P7 cases). Focused V1/V2/evidence/report/contract set
  **206 passed, 1 skipped in 62.56 s**; complete Python suite **2279 passed,
  13 skipped in 835.24 s** (final code state); desktop typecheck and 103/103 layout/analysis
  contracts passed.
- **PERFORMANCE.** On the same 1000-chain synthetic run, the shared
  evidence projection took 70.92 ms versus 60.66 ms on baseline (+10.26 ms,
  ~17%), and a full review-contract build 90.45 ms versus 82.31 ms (+8.14 ms,
  ~10%). The query still uses `idx_dimchains_run_page` and remains one
  run-scoped indexed scan, not a per-finding/table scan.
- **BOUNDARY.** No installed application, production database, bridge,
  installer, package, provider call, OCR inference, model download or release
  change. Offline Core 2 was not started.

## Offline Core 1R-F - V2 claim identity and legacy chain fail-closed (unreleased; 2026-10-25)

Record: `PHASE54_OFFLINE_CORE1RF_2026-10-25.md`. Implementer's classification:
`OFFLINE CORE 1R-F IMPLEMENTATION PASSED — READY FOR FINAL BOUNDED RECHECK` (not
an independent review, release authorization or installer).

- **F1 DEFECT.** A historical V2 finding was matched to a fresh comparison by
  `(pages, element, property, direction)` only. A 500-vs-550 accepted finding
  therefore became current after the source was re-extracted to 500 vs 500 (or
  duplicated a new 500-vs-510 claim), remaining in `confirmed_current` and the
  PDF confirmed bucket.
- **F1 FIX.** Findings and comparison records now share one canonical claim
  signature: ordered pages, element, property, direction, normalised source and
  target values (3-decimal canonical precision), per-side canonical unit and
  datum, and canonical outcome. Sides are sorted by page so orientation cannot
  create an artificial difference; missing/non-numeric components fail closed.
  The new reason is `comparison_claim_not_current`. A changed claim is a new
  unreviewed finding; the old finding keeps its identity and accepted review as
  stale history. Identical evidence keeps the finding current with the same id
  and review, and does not duplicate it.
- **F2 DEFECT.** A legacy chain-dependent comparison without
  `evidence_dependencies` passed the compatibility check when its required chain
  rows were gone (`has_chains=false` skipped the comparison-usability check).
  The fallback then used a preserved coverage-pass generation, so an unrelated
  timestamp concealed the missing chain.
- **F2 FIX.** Chain-dependent current-state and snapshot validation now require
  `has_chains=true`, a present chain evidence generation and
  `chain_comparison_current=true` on every dependent page (and in the recorded
  snapshot). Failure is `source_evidence_unproven:<page>`; a recorded snapshot
  with no consumed chain also fails closed. A chain row whose own generation is
  empty is likewise unproven, so an unrelated coverage-pass timestamp cannot
  conceal it. Non-chain-dependent V2 results are not suppressed. A changed
  generation still yields
  `source_evidence_revalidated_since_result:<page>`.
- **COVERAGE.** The existing detection coverage now receives
  `v2_results_stale`; an unconfirmable V2 comparison/finding makes
  `native_comparison_complete=false` and the projected engineering rules
  `partial`, even when no page is queued for revalidation.
- **VERSIONS.** `CONTRACT_VERSION` **1.12.0 → 1.13.0**.
  `EVIDENCE_DEPENDENCY_VERSION` stays **1.0.0** (snapshot shape unchanged;
  validation stricter). `COVERAGE_VERSION` 1.6.0, `INDEX_RULE_VERSION` 2.6.0,
  schema v17, V1 comparison 1.3.0, native extractor 1.7.0, adapter 1.3.0 and OCR
  engineering evidence 1.2.0 are unchanged. No schema or migration.
- **TESTS.** New `tests/test_offline_core1rf.py` **9 passed in 8.73 s**: F1-A
  resolved discrepancy, F1-B changed discrepancy (exactly one current claim),
  F1-C identical claim (same id/review, no duplicate), F1-D unrelated-pair
  isolation, F2 legacy missing-chain fail-closed → reindex → fresh-comparison
  recovery, F2 snapshot-recorded missing chain, F2 missing chain generation,
  F2 non-chain scoping and F2 changed-generation staleness. The F1-A, F1-B, F2
  missing-chain and F2 missing-generation tests fail against baseline `6314588`
  (**4 failed, 1 passed**). Focused V1/V2/OCR/coverage/report set **184 passed in
  72.47 s**; complete Python suite **2269 passed, 13 skipped in 1007.96 s**;
  desktop typecheck and **103/103** layout/analysis contracts passed. No live
  provider or OCR-model call.
- **BOUNDARY.** No installed application, production database, bridge,
  installer, package, provider call, OCR inference, model download or release
  change. Offline Core 2 was not started.

## Offline Core 1R-E - stale V2 findings and OCR coverage truth (unreleased; 2026-10-25)

Record: `PHASE53_OFFLINE_CORE1RE_2026-10-25.md`. Implementer's classification:
`OFFLINE CORE 1R-E IMPLEMENTATION PASSED — READY FOR FINAL TARGETED VERIFICATION`
(not an independent review, release authorization or installer).

- **D-1 DEFECT.** A historical V2 canonical finding/comparison could remain
  current because V2 staleness was derived only from `latest_visual_run_id` and
  the V2 comparison had no evidence-dependency rule. A page could simultaneously
  report `stale_evidence=true` for V1/coverage while its V2 finding stayed in
  `counts.confirmed_current` and the PDF confirmed bucket. Re-indexing the page
  would also reactivate the old V2 result without a fresh comparison.
- **D-1 FIX.** `IndexStore.evidence_revalidation_state()` is now the single
  read-side state for revalidation and V2 dependency decisions. Every persisted
  chain is validated (including corrupt provenance under a current version
  string). New V2 comparisons record an additive `evidence_dependencies`
  snapshot in the existing `deterministic_json` (no schema): dependency pages,
  chain dependence and per-page evidence generation. `review_contract` marks a
  V2 comparison stale when that snapshot no longer matches current evidence, and
  a V2 deterministic finding stale unless its pages are current and a current
  comparison with the same logical signature exists. The comparison snapshot is
  the freshness authority, so a review edit alone cannot refresh a projection. Findings/comparisons, current/confirmed counts, PDF buckets,
  coverage and analysis-mode completion agree; page-scoped invalidation leaves an
  independent pair current.
- **D-2 DEFECT.** Coverage classified every persisted OCR annotation by
  `engineering_admission` without `ocr_annotation_evidence_is_current()`, so a
  row with no `ocr_engineering_version` was still counted as
  `geometry_corroborated=1`/`comparison_admitted=1` and described as having
  entered a current V1 comparison while the comparison was deferred.
- **D-2 FIX.** `COVERAGE_VERSION` **1.5.0 → 1.6.0**. Coverage separates
  historical total, current, stale, current geometry-corroborated,
  current comparison-admitted, stale historical classifications and deferred
  comparison candidates. Stale OCR evidence is preserved (and the raw cache is
  reused) but never counted as current; it forces partial engineering coverage
  and an explicit limitation. PDF and Results UI show the separated counts and
  never claim a stale value entered a current comparison.
- **REVALIDATION RULE.** Removing the incompatibility is not enough: an old V2
  result stays non-current until a fresh V2 comparison/materialization is
  produced. A fresh identical claim preserves the accepted human review and does
  not duplicate the finding.
- **VERSIONS.** `CONTRACT_VERSION` **1.11.0 → 1.12.0**; new
  `EVIDENCE_DEPENDENCY_VERSION` **1.0.0**. `INDEX_RULE_VERSION` stays 2.6.0;
  schema v17, V1 comparison 1.3.0, native extractor 1.7.0, adapter 1.3.0 and
  `OCR_ENGINEERING_EVIDENCE_VERSION` 1.2.0 are unchanged. No schema migration.
- **TESTS.** New `tests/test_offline_core1re.py` **2 passed in 1.91 s** (final);
  broad focused set **195 passed, 1 skipped in 70.50 s** before the final
  freshness refinement and **160 passed, 1 skipped in 103.59 s** after it; complete
  Python suite **2260 passed, 13 skipped in 1018.71 s** (final); desktop typecheck
  and **103/103** layout/analysis contracts passed; all four packaging PowerShell
  suites passed.
  The focused D-1 control proves: current → stale after source invalidation →
  still stale after revalidation → current only after a fresh V2 comparison,
  with the accepted review preserved, no duplicate finding and an unrelated pair
  still current.
- **BOUNDARY.** No installed application, production database, bridge,
  installer, package, provider call, OCR inference, model download or release
  change. Offline Core 2 was not started.

## Offline Core 1R-D - legacy engineering-evidence reuse correction (unreleased; 2026-10-25)

Record: `PHASE52_OFFLINE_CORE1RD_2026-10-25.md`. Implementer's classification:
`OFFLINE CORE 1R-D IMPLEMENTATION PASSED — READY FOR TARGETED INDEPENDENT RECHECK`
(not an independent review, release authorization or installer).

- **DEFECT.** Before 1R-C a persisted tagged chain could label an OCR-supplied
  element identity as entirely native. After 1R-C the current detector refuses
  it, but an unchanged PDF source hash and `INDEX_RULE_VERSION` could still let
  the old row be reused as current evidence. `validation_status=validated` and
  a missing `component_provenance` were not proof of current native evidence.
- **FIX.** Every current chain persists `CHAIN_EVIDENCE_ADMISSION_VERSION`
  plus complete per-component provenance. A missing/older admission version,
  missing/incomplete provenance, or a native claim containing an OCR component
  is legacy/incompatible: preserved for history but not a current observation.
  V1 and V2 `include_ocr=False` both exclude it. OCR annotation evidence also
  records `ocr_engineering_version`.
- **NARROW REVALIDATION.** `IndexStore.evidence_revalidation_pages` returns only
  pages with stale chain or OCR-annotation evidence; `index_run` re-queues
  exactly those pages. `INDEX_RULE_VERSION` stays 2.6.0 and no schema/migration
  was added. Native-only pages without such evidence are untouched. Raw OCR
  observations/cache remain reusable: warm revalidation performed zero
  inference in the synthetic proof.
- **FAIL CLOSED.** While stale evidence exists, native comparison returns
  `deferred_evidence_incompatible`; stored comparisons/findings are stale and
  excluded from `counts.confirmed_current`/`current_by_review_status` and the PDF
  confirmed bucket. Accepted human reviews and notes remain preserved as stale
  history. An interrupted revalidation stays pending and resumes idempotently.
- **VERSIONS.** `NATIVE_DIMENSION_COMPARISON_VERSION` 1.2.0 → **1.3.0**,
  `NATIVE_DIMENSION_EXTRACTOR_VERSION` 1.6.0 → **1.7.0**,
  `DIMENSION_ADAPTER_VERSION` 1.2.0 → **1.3.0**, new
  `CHAIN_EVIDENCE_ADMISSION_VERSION` **1.0.0**. `OCR_ENGINEERING_EVIDENCE_VERSION`
  1.2.0, `INDEX_RULE_VERSION` 2.6.0, schema v17 and the OCR integration version
  are unchanged. The generated V2 corrective/relationship/schema-escalation/
  binding requalification manifests were re-baselined for the version bumps.
- **BEFORE/AFTER.** A read-only `b50d9ab` direct-detector probe with the native
  `S2` removed and OCR `S2` at the mark bbox produced two chains labelled
  native; the current tree produced zero chains/candidates. The legacy-database
  test starts from the persisted unsafe record and proves refusal, stale review
  preservation, warm revalidation and no duplicate finding.
- **TESTS.** `tests/test_offline_core1rd.py` **6 passed in 5.3 s**; full Python
  suite **2258 passed, 13 skipped** (final rerun; regenerated V2 manifests
  included); real pinned-model OCR **2 passed in 22.29 s**; synthetic two-page
  cold/warm 0.621 s / 0.062 s with 0 repeated OCR calls.
- **BOUNDARY.** No installed application, production database, bridge,
  installer, package, provider call or release change. Stage 4C/Offline Core 2
  were not started.

## Offline Core 1R-C - OCR evidence-provenance and finding-attribution correction (unreleased; 2026-10-25)

Record: `PHASE51_OFFLINE_CORE1RC_2026-10-25.md`. Implementer's classification:
`OFFLINE CORE 1R-C IMPLEMENTATION PASSED — READY FOR TARGETED INDEPENDENT RECHECK`
(not an independent review, release authorization or installer). The independent
1R review returned **PARTIAL**; its confirmed D-1–D-5 findings are corrected
here. No schema/migration, scheduler, comparator replacement, provider path,
desktop bridge, qualification marker, installer, release or production data is
included.

- **D-1 PROVENANCE.** OCR chain candidates must be a bare supported dimension
  number (`is_supported_dimension_number_text`); `S2`, `5000 mm`, class notes,
  identifiers and scales are refused as candidates. Element mark, class note and
  unit declaration must be native-backed; an OCR-only scale quarantines the
  chain. Chains persist `component_provenance` and
  `comparison_context_origin`; a hybrid chain is never labelled entirely native.
  V2 `include_ocr=False` excludes OCR-context chains and quarantined chains are
  non-comparable. OCR observations remain inspectable.
- **D-2 ATTRIBUTION.** `producer_key` now recognises `pipeline=v1_ocr_assisted`.
  The finding projects as producer `v1_ocr_assisted`, origin
  `v1_ocr_assisted_comparison`, provenance class
  `deterministic_ocr_corroborated`; it is current when its comparison pass is
  current, not machine-stale from an unrecognised producer. Fingerprint and an
  `accepted` human review survive rerun. PDF label:
  `Vélræn samanburður - V1 skilgreind gerð (OCR-studningur)`.
- **D-3 LEVEL C.** A corroborated annotation without an admitted element-bound
  chain is Level B/not comparison-admitted. Level C is used only when the chain is
  actually linked and admitted.
- **D-4 CACHE/FAILURE.** The real warm test reuses the exact cold engine identity
  and manifest; a refusing `recognize` proves zero warm inference. The warm pass
  recovers the OCR chain and a fresh detection pass keeps the finding current. A
  forced failure records `ocr_failed` region state,
  `ocr_execution_status=limited`/`failed`, a partial page, and no current OCR
  comparison; a stale accepted finding is not presented as success.
- **D-5 TERMINOLOGY.** Documentation/tests distinguish `text_present`,
  `content_no_text` (`status=no_text`), `inspected_no_text`, `not_inspected` and
  `ocr_failed`. The fixture's 19 no-text regions are `content_no_text`, not
  `inspected_no_text`.
- **VERSIONS.** `OCR_ENGINEERING_EVIDENCE_VERSION` 1.2.0;
  `NATIVE_DIMENSION_COMPARISON_VERSION` 1.2.0; `INDEX_RULE_VERSION`, schema v17
  and `OCR_INTEGRATION_VERSION` unchanged.
- **TESTS.** Full Python suite **2252 passed, 13 skipped in 1013.07 s**; focused
  1R **20 passed in 7.91 s**; related deterministic suites **69 passed in
  36.69 s**; real pinned-model file **2 passed in 22.90 s**; desktop typecheck,
  layout **103/103**, analysis and analysis-copy passed. The 13 skips are the
  pre-existing real-model/qualification skips.
- **BOUNDARY.** Source-only; the normal desktop full-review OCR orchestration,
  desktop bridge, frozen activation marker, installer and production database are
  unchanged. V2 OCR-number consumption remains out of scope.

## Offline Core 1R - OCR values reach an existing deterministic V1 consumer (unreleased; 2026-10-25)

Record: `PHASE50_OFFLINE_CORE1R_2026-10-25.md`. Implementer's classification:
`OFFLINE CORE 1R PASSED — READY FOR INDEPENDENT VERIFICATION` (not an independent
review or release authorization). No schema/migration, scheduler, comparator
replacement, OCR model, installed application, production data, packaging,
release, push or merge is included.

- **LEVEL A/B/C ADMISSION.** OCR text alone (A) and OCR text with partial context
  (B) remain advisory and are never compared. An **OCR-only** numeric span may
  enter the existing tagged-dimension detector only when the native explicit
  element mark, closed footprint, separate leader, dual-axis extension ticks,
  declared scale, printed-mm declaration and element-class note all corroborate
  it (C). OCR confidence is never an admission signal; a native/OCR conflict
  alternative is never promoted.
- **EXISTING V1 CONSUMER.** Only a Level C chain enters the existing
  `run_native_dimension_comparison` / `compare_dimension_pairs` type-level path,
  with new basis `DIM_BASIS_OCR_CORROBORATED_CHAIN`, `pipeline=v1_ocr_assisted`,
  `evidence_class=ocr_geometry_corroborated` and advisory authority
  `ocr_corroborated_candidate`. `comparison_eligible` is now `1` only for such a
  chain-bound OCR annotation; it remains an advisory human-review candidate.
- **DEMONSTRATED RESULTS.** Matching pair: 2 equal comparisons (1 OCR-assisted),
  0 findings. Contradictory pair: 2 different comparisons, exactly 1
  OCR-assisted advisory width finding (plus a separate native depth finding), no
  duplicate stream. A 0.99-confidence number without geometry produces no chain,
  comparison or finding.
- **V1/V2 PRESERVED.** V2 `extract_native_dimensions` keeps `include_ocr=False`,
  so V2 native findings are unchanged and V2 does not inherit OCR chains in this
  slice. Native chain extraction, skill versions and human review decisions are
  preserved; reruns are idempotent.
- **PROVENANCE, COVERAGE, UI/REPORT.** OCR observation/region/confidence/engine/
  model/render/source provenance is preserved on the chain and annotation.
  `COVERAGE_VERSION` 1.5.0 adds `comparison_admitted`; Results and PDF state the
  OCR-assisted authority and limitations.
- **VERSIONS.** `OCR_ENGINEERING_EVIDENCE_VERSION` 1.1.0;
  `NATIVE_DIMENSION_COMPARISON_VERSION` 1.2.0; `INDEX_RULE_VERSION` and
  `TAGGED_DIMENSION_EXTRACTOR_VERSION` unchanged; schema v17 unchanged. The
  Phase 5H/5I registries were re-baselined only for the new constant with a
  logged reason; frozen evaluation artifacts untouched.
- **TESTS.** Full Python suite **2242 passed, 13 skipped in 1146.45 s**; new
  deterministic controls 10/10; real pinned-model pair **2 passed in 21.5–22.3 s**
  (cold ~1.5–2.1 s, warm ~0.10–0.15 s, 1 inference, cache-proven warm with a refusing
  engine); desktop typecheck/layout (103/103)/analysis/analysis-copy and all
  packaging PowerShell suites passed.
- **BOUNDARY.** Source `--offline-ocr` enables the comparison; the desktop bridge
  is still not wired, frozen builds still require the qualification marker, and
  installed 0.7.9 was not touched. Rotated/skew engineering-dimension admission,
  V2 OCR consumption, 116/200/500-drawing qualification and installed GUI proof
  remain future gates.

## Offline Core 1 - local OCR evidence in the normal engineering path (unreleased; 2026-10-25)

**AUTHORIZED SCOPE.** Project-owner implementation authorization for Offline Core 1:
connect the existing local OCR/fusion system to the normal source analysis and
printed-dimension evidence layer, with truthful coverage, Results UI and PDF
reporting. No schema migration, scheduler/provider/comparator change, OCR model
change, installed application, production data, packaging, release, push or merge
is included. Record: `PHASE49_OFFLINE_CORE1_2026-10-25.md`.

- **NORMAL-PATH ACTIVATION.** Added the explicit source CLI switch
  `--offline-ocr` (and `--ocr-engineering-min-confidence`, default 0.80). It sets
  the existing Stage 1 + Stage 3 flags. Frozen/installed builds still fail closed
  without the `ocr_models/QUALIFICATION_AUTHORIZED` marker; the desktop bridge is
  deliberately not wired. Native extraction always runs first; the existing
  evidence-driven OCR planner decides whether OCR is required.
- **OCR → DIMENSION EVIDENCE BRIDGE.** New
  `bim_engine/ocr_engineering_evidence.py` projects OCR-only and explicitly
  conflicting numeric observations onto the existing printed-dimension detector's
  span contract. Native/OCR agreements are not re-admitted; low-confidence,
  non-numeric and unclassified observations are refused and counted. An OCR
  observation is never admitted as a confirmed dimension.
- **PROVENANCE AND ADMISSION.** Persisted annotation evidence now includes
  `evidence_origin`, observation id, region, confidence, engine/version,
  model/manifest hash, render id, preprocessing, page/source hash and an
  admission class (`advisory_ocr_text` or `geometry_corroborated`). OCR-derived
  annotations are never made comparison-eligible from OCR text alone and never
  become confirmed defects.
- **TEXT-SIZE POLICY.** Native printed-text detection keeps its 4–10 pt band. Only
  explicitly OCR-originated spans may use a documented wider band (up to 20 pt),
  because scanned drawings render the same value at a different physical size.
- **COVERAGE TRUTHFULNESS.** `COVERAGE_VERSION` 1.4.0 adds
  `engineering_evidence` and `ocr_engineering_evidence`, plus explicit OCR-value
  limitations. A native-complete page with an unresolved applicable identity is
  now `partially_analyzed` whether or not OCR is required (closing the G5
  asymmetry). Contradictory “native evidence is complete; OCR not required”
  wording is no longer emitted for pages without readable native text.
- **RESULTS UI / REPORT.** The Results view renders a truthful coverage card from
  `analysis_coverage` (pages evaluated, OCR required/completed/regions, identity
  states, native vs OCR engineering evidence, limitations) and no longer counts
  `alternative_required` as covered. The PDF management report states the same
  reading/identity/OCR evidence and limitations.
- **TEST EVIDENCE.** New deterministic, 12-page integrated and real-model tests
  (`test_offline_core1.py`, `test_offline_core1_fixture.py`,
  `test_offline_core1_real.py`). 12 passed in 45.92 s; 12-page fixture 3.5 s cold
  / 0.42 s warm with zero new inference on re-index; real pinned-model numeric
  annotation recovered in 17.9 s with Python network access blocked. Native-only
  index output and
  `INDEX_RULE_VERSION` 2.6.0 are unchanged. No 116/200/500-drawing qualification,
  rotated/skew corpus proof or V2 comparison expansion is claimed.

## Stage 4C-2A - final worker-pilot validation and benchmark documentation correction (unreleased; 2026-10-25)

**AUTHORIZED SCOPE.** The independent Stage 4C-2 adversarial acceptance review returned
**`STAGE 4C-2 INDEPENDENT TECHNICAL REVIEW PARTIAL — SPECIFIC ISSUE REMAINS`**: the core
concurrency, provider ceilings, evidence equivalence, Pause/Resume, crash recovery, SQLite
behavior and synthetic performance gates passed, but benchmark provenance was inconsistent,
an explicit worker count of `0` was coerced to `1`, and the live request-ceiling scan cost
was undocumented. The project owner authorized only those three corrections. No scheduler,
provider-path, schema, OCR, rendering, installed-GUI, release, push or merge work is
included. Record: `PHASE48_STAGE4C2A_CORRECTION_2026-10-25.md`; snapshot provenance:
`snapshots/stage4c2/PROVENANCE.md`.

- **BENCHMARK CORRECTION.** The Stage 4C-2 controlled baseline summary now uses the
  authoritative 48-file accepted-baseline aggregate in
  `snapshots/stage4c2/baseline.json` (`2026-10-25T01:40:33Z`; extracted `695de810`
  interleaved with the candidate): V2 pass 7.399 s; provider 3,007.5 ms / 40.6%; rendering
  2,839.9 ms / 38.4%; reassessment 882.1 ms / 11.9%; orchestration 301.0 ms / 4.1%;
  durable mirror 136.3 ms / 1.8%; complete ingestion 3.58 s (extraction alone 2.77 s);
  127.6 ms / 1.7% uninstrumented residual. The earlier candidate-engine exploratory
  `sequential-baseline.json` (`01:29:59Z`, no accepted source identity) is explicitly
  labelled **not** the accepted baseline; earlier 2,949 ms / 1,591 ms / 430 ms / ≈2.10 s
  figures are no longer presented as the controlled baseline. Historical snapshots are
  preserved unchanged. Reviewer-reported independent reproduction (7.0807 s → 5.1095 s at
  four workers; 1.386x V2-pass, ≈1.233x end-to-end) is recorded separately.
- **WORKER-COUNT VALIDATION.** `validate_worker_pilot` and both bridge boundaries no longer
  use falsy coercion. Omitted/`None` = 1; explicit 1 accepted; 2/4 keep the existing
  DEV + synthetic-root rules; `0`, negative, boolean, float, string/malformed and
  over-limit-without-stress counts are refused with clear errors; environment variables
  alone never select a count; the installed shell still forwards no argument. Sequential
  worker=1 behavior is unchanged.
- **LIVE CEILING SCAN LIMITATION.** Documented in `PHASE47` §8, `OPERATIONS.md` §16 and
  `ARCHITECTURE.md` §24: the live request-ceiling admission scan runs inside the atomic
  transaction, is not exercised by the synthetic mock benchmark, and measured ≈0.4 ms per
  admission on a clean disposable database vs ≈93.9 ms with ≈20,003 historical provider
  rows (≈2.25 s extra for 24 requests). The global request/content ceilings remain
  authoritative; no cached count, weaker atomic enforcement, schema change or new
  accounting mechanism was added.
- **TESTS.** `tests/test_stage4c2_worker_pilot.py` **12 passed** (including explicit
  0/negative/non-integer refusal, no environment-only activation, and the no-shell-forward
  guard); `tests/test_bridge_v2_dev.py` **9 passed** (explicit 0/-1 refusal through the real
  bridge, pipeline `--v2-worker-pilot 0` refusal, malformed argument exit code 2, omitted
  default 1); live-consent/production-runtime/real-project-trial contract routes **48
  passed** (offline, no network). Focused durable-lifecycle, accounting, content-reuse and
  provider-ceiling regressions were also run; details and any skips are in
  `PHASE48_STAGE4C2A_CORRECTION_2026-10-25.md`.
- **VERSIONS.** No version, schema or persisted-format change. `V2_WORKER_PILOT_VERSION`
  remains `1.0.0` (unreleased configuration contract, no persisted compatibility surface).
- **CLASSIFICATION.** `STAGE 4C-2A CORRECTION PASSED — READY FOR FOCUSED VERIFICATION`.
  This is an implementer result, not an independent review.

---

## Stage 4C-2 - performance baseline and bounded concurrent V2 worker pilot (unreleased; 2026-10-25)

**AUTHORIZED SCOPE.** The project owner accepted the independent technical verdict
`STAGE 4C-1 FINAL INDEPENDENT TECHNICAL REVIEW PASSED` for reviewed HEAD
`695de81093fa520661a2f66b57e0a8741c508ee9` / tree
`3181e761d0174d99d3934a5368a90da970fee4c1` as technical acceptance of the bounded
Stage 4C-1 source-development scope (not human certification, an installed release, or
authorization to resume historical runs). Stage 4C-2 was authorized as measure-first,
bounded profiling and, only if safe and beneficial, a first concurrent V2 worker pilot.
No scheduler replacement, schema migration, OCR activation, provider-path change,
installed-GUI activation, push, merge, packaging or release is included. Record:
`PHASE47_STAGE4C2_WORKER_PILOT_2026-10-25.md`.

- **BASELINE (controlled authoritative run).** A reproducible synthetic harness
  (`tools/benchmark_stage4c2.py`) measured 8/24/48 deterministic PDF collections through
  the production discovery/extraction/index path and the V2 pass, with a scripted provider
  and an explicitly **artificial** 120 ms latency. The controlled 48-file accepted-baseline
  pass (extracted `695de810`, interleaved with the candidate in the same session;
  `snapshots/stage4c2/baseline.json`, `2026-10-25T01:40:33Z`) was 7.399 s and was
  dominated by provider waiting (3,007.5 ms, 40.6%), rendering (2,839.9 ms, 38.4%),
  reassessment (882.1 ms, 11.9%), deterministic orchestration (301.0 ms, 4.1%), durable
  mirror (136.3 ms, 1.8%), plan (99.9 ms, 1.3%) and durable plan (5.1 ms, 0.1%), with
  127.6 ms (1.7%) uninstrumented residual. Complete ingestion/discovery/extraction/
  indexing was 3.58 s (extraction alone 2.77 s) outside the V2 pass. An earlier
  candidate-engine exploratory snapshot
  (`snapshots/stage4c2/sequential-baseline.json`, `01:29:59Z`) is **not** the accepted
  baseline; its figures (including ≈2.10 s extraction) are not mixed into these values.
  See `snapshots/stage4c2/PROVENANCE.md`. These are synthetic measurements, not real
  provider throughput. The independent reviewer separately reproduced the comparison
  (7.0807 s → 5.1095 s at four workers; 1.386x V2-pass / ≈1.233x end-to-end) and that
  result remains separately identifiable.
- **FEASIBILITY.** The existing durable ledger, planned intents, atomic-reservation
  boundary, pause/resume checkpoints, single provider boundary and per-run owner already
  support bounded concurrency. No new scheduler, task database, agent framework, provider
  pipeline or ownership system was added.
- **ATOMIC BUDGET ADMISSION (prerequisite).** `begin_provider_attempt` optionally
  enforces the live request ceiling and the per-content attempt ceiling **inside the same
  reservation transaction**. It counts cumulative physical live attempts (a row with no
  `provider_live` flag is conservatively possibly-live) and prior failed/uncertain
  attempts **plus in-flight reservations**. Threaded tests with four simultaneous workers
  and a ceiling/budget of 2 prove exactly two admissions and two refusals; a 4-worker fake
  live pass with `max_requests=2` made exactly two calls and reported exactly two external
  requests. Abandoned/pre-send reservations and definitively unsent refusals still consume
  no budget.
- **PILOT.** An explicit development-only provider-dispatch worker count
  (`worker_pilot`, default **1**) reuses the same planned intents and the same
  `dispatch_task` validation path. Counts 2 and 4 are authorized; higher counts require
  the explicit synthetic-only stress flag (hard cap 8). Activation requires
  `BIM_V2_DEV=1` and an authorized synthetic root. There is no environment-variable
  activation, no installed-GUI control and the installed shell never forwards the new
  argument. Each worker opens its own short-lived SQLite connection to the same file;
  no transaction is held across a call; outcomes are reassembled in plan order.
  Same-content followers reuse one leader's observations (no duplicate billing).
- **PAUSE/RESUME/CRASH.** Per-worker gates use the worker's own ledger; a reservation
  before Pause may finish, no new reservation is admitted after it. A pause test with
  four active workers settled `paused`, dispatched only the four in-flight calls, and
  resumed the unstarted regions with zero repeated fingerprints. A real separate-process
  crash with four concurrent reservations recovered exactly those four as `uncertain`,
  preserved a completed result, refused new attempts while stopped and never replayed
  them after explicit resume.
- **BENCHMARKS (median of 5; synthetic 120 ms latency).** V2 pass, accepted baseline vs
  candidate: 8 files 1.107 s → 0.789 s at 4 workers (1.40×); 24 files 3.497 s → 2.574 s
  (1.36×); 48 files 7.399 s → 5.451 s (1.36×). End-to-end (including ingestion) 1.24×,
  1.21× and 1.22× (the controlled run interleaves the accepted baseline and the candidate
  in the same session; absolute times are host-load dependent). A separate 6-repetition 48-file run measured 5.602 s → 3.753 s (1.49×).
  One earlier preliminary 48/4 run showed a non-reproducing multi-second WAL stall; it is
  disclosed in the report and medians are the decision statistic. Engineering content
  (fingerprints, findings, provider outcomes, durable counts) was identical at 1/2/4
  workers; provider calls/distinct fingerprints/rows were 4/12/24 with zero retries.
- **RESOURCES.** Peak working set was unchanged by worker count (≈159/288/482 MB);
  CPU rose 4–11% at 4 workers; SQLite at 48 files used 571 transactions with 122 ms total
  begin-wait at 4 workers (max 28 ms) and **zero** failed transactions.
- **VERSIONS.** `V2_DEV_RUNTIME_VERSION` **1.2.0**; provider-integration contract
  **1.2.0**; new `V2_WORKER_PILOT_VERSION` **1.0.0**. Durable lifecycle remains 1.1.0;
  persisted attempt-history format remains 1.1.0; schema, request fingerprints, prompts,
  evidence/finding fingerprints and the V1 pipeline are unchanged.
- **TESTS.** `tests/test_stage4c2_worker_pilot.py` (9 focused synthetic tests in the
  original slice; **12** after the Stage 4C-2A validation additions), a
  real-process crash helper (`tools/v2_stage4c2_worker_crash.py`), the existing
  content-reuse/Stage 4C-1 families, and one full Python suite. Desktop/Rust source was
  not changed.
- **RECOMMENDED NEXT OPTIMIZATION.** Independent page rendering or render/provider
  pipelining, because rendering is now the largest stage. Not authorized or started here.

---

## Stage 4C-1R2-F1 - legacy provider attempt accounting correction (unreleased; 2026-10-24)

**AUTHORIZED SCOPE.** The independent adversarial acceptance review of Stage 4C-1R2
returned **PARTIAL**: D-1, D-2, D-4, O-1 and normal/truncated D-3 accounting were
verified; one defect (F1) remained. The project owner authorized **only** the
bounded F1 correction. No Stage 4C-2 work, lifecycle/dispatch/retry/graph/comparison
redesign, provider consent change, schema migration, provider path, OCR activation,
installed-GUI Pause activation, release, installer, push or merge is included.
Record: `PHASE46_STAGE4C1R2F1_LEGACY_ACCOUNTING_2026-10-24.md`.

- **F1 - legacy counter reconciliation.** A synthetic
  `reclassified_legacy_unknown` history entry is not proof that a legacy row's older
  attempts were recorded. The accounting projection now reconciles the durable
  `attempts` counter for the unrepresented gap instead of letting the marker replace
  it. `attempts=5` with no history, reclassified to `uncertain` without dispatch,
  stays five external/unclassified attempts (not one). A later separately recorded
  committed response makes it six; a later known failed response makes it six.
- **HISTORY LIMITATION.** Such a row reports `history_limited=true` and the new
  additive `history_legacy_rows` diagnostic. The gap stays in
  `unclassified_attempts`; it is never fabricated into a confirmed response,
  measured cost or charge. `history_incomplete_rows` remains for missing/
  contradictory history and `history_truncated_rows` for the 100-entry bound.
- **RETRY BUDGET CONSERVATION.** `provider_failed_attempts_by_content` counts a
  synthetic marker once and reconciles the same durable gap, so a no-dispatch
  reclassification cannot reduce the per-content retry allowance. The configured
  `MAX_CONTENT_ATTEMPTS` and the durable experiment-wide request ceiling are
  unchanged and not bypassed.
- **NO DOUBLE COUNT / LOCAL REFUSAL.** A complete history matching the counter is
  counted exactly once. A proven `not_dispatched` refusal or an abandoned pre-send
  reservation remains non-external and consumes no budget, even when an ambiguous
  legacy counter exists. Truncated history keeps its existing conservative
  reconciliation.
- **COST.** The reconciled gap carries no usage evidence: measured and tentative
  costs remain distinct and unknown legacy attempts stay in `cost_unknown_attempts`.
- **VERSIONS.** The persisted attempt-history format remains `1.1.0`; the lifecycle
  remains `1.1.0` and a 1.0.0 lifecycle run is still refused. Only the derived
  accounting-envelope contract changes to **`1.1.1`**. No schema/table/column,
  migration, index rule, OCR/native flag or installed feature changed.
- **TESTS.** 18 focused regressions in
  `tests/test_v2_stage4c1r2f1_legacy_accounting.py` (counts 1/2/5, release, later
  success/failure, complete/truncated/contradictory history, local refusal,
  abandonment, cost uncertainty, fresh process, runtime envelope, real bridge), plus
  the Stage 4C-1R2/4C-1R/4C-1 lifecycle suites and one full Python run.

---

## Stage 4C-1R2 - final provider attempt accounting and retry-budget remediation (unreleased; 2026-10-24)

**AUTHORIZED SCOPE.** The independent adversarial acceptance review of Stage 4C-1R
returned **PARTIAL**, reproducing four accounting defects (D-1..D-4) and observing a
stopped-run dispatch boundary (O-1). The project owner authorized **only** this
bounded accounting remediation. No Stage 4C-2 concurrency/performance work, new
scheduler, schema migration, provider path, OCR activation, installed-GUI Pause
activation, release or push is included. Record:
`PHASE45_STAGE4C1R2_ACCOUNTING_2026-10-24.md`.

- **UNSENT REFUSAL (D-1).** A definitively local, pre-transmission
  `VisionResponse.refused(...)` is recorded with its diagnostic reason but is not an
  external request: `provider_called` is false, no external/live request is counted,
  no measured or tentative cost is claimed, and it consumes neither the request
  ceiling nor the per-content retry budget. A remote refusal received over the
  network remains a real external known failure.
- **TENTATIVE COST (D-2).** `release-uncertain` is an authorization to retry, not
  billing evidence. The original attempt stays historically `uncertain`; its possible
  cost stays in `uncertain_cost_usd`/`tentative_uncertain_cost_usd` and is never
  moved into `measured_cost_usd` by the release.
- **CUMULATIVE HISTORY (D-3).** Cumulative failed/uncertain categories and
  confirmed-response attempts are derived from the append-only attempt history, not
  the final logical-request row. A later success or release no longer erases an
  earlier failed or uncertain attempt. The envelope now distinguishes cumulative
  external/possibly-external attempts, confirmed-response attempts, historical
  failed/uncertain attempts, current unresolved uncertain requests, current request
  status, measured versus tentative cost, unknown potentially billable attempts, and
  current-invocation new/reused work.
- **RETRY BUDGET (D-4).** `provider_failed_attempts_by_content` no longer uses
  `max(1, attempts)`; it counts historical known failures and possible/uncertain
  transmissions (including released ones), and excludes abandoned unsent
  reservations and local refusals. Repeated pause/resume cannot exhaust the budget
  without sending work. Genuine external request ceilings are unchanged.
- **STOPPED-RUN ADMISSION (O-1).** `begin_provider_attempt` refuses a durable
  `stopped`/terminally finished run with `not_running` (no reservation, no send);
  only an explicit resume that moves the run back to `running` admits a new attempt.
  This is the existing-state admission boundary, not a new scheduler or lock.
- **VERSIONS.** Lifecycle remains `1.1.0` (a 1.0.0 run is still refused). The
  additive attempt-history format is **1.1.0**; a 1.0.0 history remains readable, and
  a row without usable evidence is reported as `history_limited` with
  `unclassified_attempts` instead of a fabricated category. New accounting-envelope
  contract version: `1.1.0`.
- **TESTS.** 23 focused regressions in `tests/test_v2_stage4c1r2_accounting.py`
  (local/remote refusal, tentative cost, cumulative categories, retry budget,
  pause/resume, stopped-run admission, legacy evidence), a separate-process SQLite
  reopen (`tools/v2_stage4c1r2_accounting_reopen.py`), a real bridge reuse-only
  resume envelope, and the full Python/desktop/Rust regression boundary.

---

## Stage 4C-1R - bounded V2 lifecycle, dispatch and accounting safety remediation (unreleased; 2026-10-24)

**AUTHORIZED SCOPE.** The independent adversarial acceptance review of Stage 4C-1
**FAILED** on confirmed safety/correctness defects. The project owner accepted that
finding and authorized **only** this bounded remediation: provider timeout
uncertainty, the final pause/dispatch boundary, request-scoped atomic uncertain
release, terminal lifecycle guards, cumulative accounting, truthful
progress/workload/retry projections and lifecycle-version compatibility. No new
scheduler, schema migration, provider path, OCR activation, installed-GUI Pause
activation, release or push is included. Record:
`PHASE44_STAGE4C1R_REMEDIATION_2026-10-24.md`.

- **TIMEOUT / UNCERTAINTY (C1).** A `VRESP_TIMEOUT`, a connection failure with no
  proven non-transmission, or an exception after the dispatch intent is durably
  `uncertain`, not a retryable `failed`. Resume and a repeated identical request do
  not re-send it. A known malformed/unusable response remains a retryable failure
  with its real transport evidence. Historical unclassified failed rows are
  conservatively reclassified `uncertain` rather than silently retried.
- **PAUSE/DISPATCH BOUNDARY (A1).** The final gate re-reads the durable pause inside
  the `begin_provider_attempt` transaction and again immediately after it. A pause
  that wins the race releases the never-sent reservation as `not_dispatched`
  (attempt count decremented) and calls the provider zero times; a durably reserved
  request is in flight and may finish at its safe checkpoint. `pausing` means the
  request is accepted and in-flight work is settling; `paused` means it has settled.
- **REQUEST-SCOPED RELEASE (C2).** `release-uncertain` now requires the exact
  request fingerprint and a non-empty reason; it releases only that request. The
  `uncertain` → retryable transition and its `v2_uncertain_released` audit event
  commit atomically, and an append-only attempt history preserves the uncertainty
  across a later successful retry. Release alone never sends; the retry still
  revalidates live authorization, source binding and the request ceiling.
- **TERMINAL GUARDS (A2/E1).** `cancel()` refuses a completed/insufficient/error
  run, is idempotent on an already cancelled run, and never rewrites committed
  results. Pause/Stop continue to refuse terminal runs.
- **ACCOUNTING (B1).** Cumulative requests/costs are reconstructed from durable
  attempts (all calls, confirmed responses, failed and uncertain attempts, measured
  cost where available, explicit unknown otherwise) and are reported separately
  from the current invocation. A reuse-only resume no longer reports zero total
  requests or fabricated null/zero cost.
- **TRUTHFUL PROGRESS (D1-D3).** "Completed"/"Lokið" counts genuinely completed
  tasks only; cancelled work is separate (`terminal_total`). Initial plan size and
  follow-up provider tasks come from persisted rows; retry counts come from durable
  attempts; the last successful provider response is not inferred from arbitrary
  deterministic activity. Paused/failed/uncertain runs never reach 100%.
- **VERSIONS.** `V2_DURABLE_VERSION`, `V2_DEV_RUNTIME_VERSION` and
  `V2_PROVIDER_INTEGRATION_VERSION` are `1.1.0`. A pre-remediation reader/run is
  refused explicitly; historical data is preserved.
- **TESTS.** 23 focused regressions in
  `tests/test_v2_stage4c1r_remediation.py`, including real SQLite state, a
  second-connection pause race, audit-write rollback, a real bridge subprocess
  reuse-only resume and a 1.0.0 compatibility refusal.

---

## Stage 4C-1 - durable V2 pause, resume, recovery and truthful progress (unreleased; 2026-10-24)

**AUTHORIZED SCOPE.** The project owner authorized bounded V2 operational
reliability only: reliable pause, durable resume/recovery, no unnecessary repeated
work or duplicate findings, truthful progress, and safe interruption/cleanup. No
performance optimization, additional provider concurrency, schema redesign,
parallel job engine, release or installed-GUI activation is included. Record:
`PHASE43_STAGE4C1_DURABLE_LIFECYCLE_2026-10-24.md`.

- **PAUSE.** The existing per-run `AnalysisControl` channel is now read by the V2
  pass at task/wave/render/dispatch checkpoints. A live pass persists `pausing`
  immediately and `paused` only after in-flight work reaches a safe checkpoint;
  no new deterministic task, render or provider request starts after the boundary.
  A finished or cancelled run is never relabelled paused/stopped; a plain Start on
  a paused/stopped/interrupted run is refused and requires an explicit Resume.
- **RESUME / REUSE.** Committed provider results remain reused by request
  fingerprint; committed deterministic specialist results are now reused without
  re-execution when the full plan/evidence fingerprint matches. Reuse preserves
  contradictions, findings and review decisions, and cannot change the content
  fingerprint. A changed source collection or incompatible lifecycle version
  fails closed before any provider work.
- **CRASH UNCERTAINTY.** A provider request intent is persisted before dispatch.
  Recovery converts a surviving in-flight provider row to `uncertain`; it is never
  replayed automatically, never counted as completed, and keeps the run
  `insufficient`. Only the explicit `release-uncertain` control makes it retryable
  and appends a `v2_uncertain_released` audit event. Provider-side exactly-once
  billing is not claimed.
- **TRUTHFUL PROGRESS.** `visual-status` detects the recorded V2 mode and projects
  the durable ledger (total/completed/failed/skipped/running/pending/uncertain/
  outstanding, provider known/uncertain, last activity, pause/resume state) into the
  existing shell shape. 100% is reserved for a settled `completed` run; no ETA is
  fabricated. `pausing`, `stopped`, `insufficient` and `uncertain` are shown
  truthfully without a UI redesign.
- **STOP / CANCEL / ISOLATION.** Stop remains a process kill with Windows job-object
  cleanup; the shell now passes the started analysis mode to `visual-recover`, so a
  V2 run is recovered only through the V2 ledger. Cancel remains the terminal
  abandon. Cooperative cancellation is a resumable stop, not a cancellation outcome.
  No host-wide process termination.
- **CONSENT / COST.** Content-bound consent, source binding, request ceilings and
  accounting are unchanged. A prior failed/uncertain attempt is never erased by a
  later success. No live provider call was made.
- **VERSIONS / SCHEMA.** No schema/table/column change, no migration, and no change
  to `V2_DURABLE_VERSION`, `ORCHESTRATOR_VERSION`, `INDEX_RULE_VERSION`, skill
  versions, OCR flags or provider prompt/model versions. New durable payload fields
  are additive JSON; older rows remain readable and are conservatively not reused.
- **TESTS.** New `tests/test_v2_stage4c1_lifecycle.py` (17 tests) including a real
  process-boundary crash and a separate-process paused-restart read. Full Python
  suite **2141 passed, 12 skipped**; Rust **156 + 3 passed**; desktop typecheck,
  layout (99/99), analysis, analysis-copy and localization passed; packaging guards
  passed. Synthetic measurements: pause settle approx. 24-52 ms and resume approx.
  23-38 ms across synthetic runs, duplicated deterministic work 0, content fingerprint stable.
- **UNCHANGED.** No production database/installed state, OCR activation, live
  provider call, schema/migration, package, installer, tag, release, push or merge.
  Installed MAIN 0.7.8 and accepted offline 0.7.9 are unchanged.
- **LIMITATIONS.** Installed-V2 Pause remains hidden pending independent
  acceptance/release; uncertain retry has no UI action; recovery assumes the shell's
  single-owner/job-object model; no real 44/116-collection or installed-GUI claim.
- **COMMIT.** Bounded local implementation commit; documentation successor follows.
  Not pushed, not tagged, not released.

## Stage 4B-2R - cross-producer evidence integrity and conservative admission (unreleased; 2026-10-24)

**AUTHORIZED SCOPE.** The project owner authorized a targeted remediation of the
adversarial Stage 4B-2 findings D1-D6 within the existing architecture. No new
comparator, parser, graph, store, schema, provider or OCR path is added; the
feature remains default-OFF and absent from installed normal analysis. Record:
`PHASE42_STAGE4B2R_CROSS_PRODUCER_REMEDIATION_2026-10-24.md`.

- **D1 CROSS-PRODUCER INTEGRITY.** `finding_provenance.py` preserves each
  producer's full comparison payload (V1 native, V2 deterministic, provider
  visual) under `comparison_json.provenance_variants`; canonical machine fields
  are projected by evidence authority/class/completeness with a stable
  tie-break, never write order. V1 native provenance stays native, V2
  deterministic stays deterministic (never a provider/AI count), scope/
  `evidence_class`/anchors/values/validation metadata are retained, and one
  logical comparison per `comparison_key` exposes both durable producer records.
  A human review survives a producer switch with the same claim digest and is
  invalidated with a `machine_claim_changed` audit event when the engineering
  claim materially changes. Refresh is transactional.
- **D2 CONSERVATIVE CONTEXT.** Mixed-case/punctuation placeholders, unlabelled
  zero and unparseable revision/project values are refused with explicit reasons.
  Explicit `REV 0` remains supported; project-only-zero is a placeholder.
- **D3 BRIDGE TRANSPORT.** `DetectionOutcome.to_dict()` and the bridge `detect`
  step now carry the real `native_dimension_comparison` result; the `index` step
  no longer reports a field that does not exist there.
- **D4 COVERAGE/PDF.** The review contract exposes true native comparison
  coverage/refusal counts and an additive `analysis_coverage` projection; the PDF
  distinguishes admitted, refused and subject-anchor-suppressed work and reports
  the genuine overall coverage status.
- **D5 FAN-OUT.** Shared-mark graph enumeration remains O(P²); per-subject
  comparison/finding work is bounded to O(P) with a deterministic anchor page,
  while every distinct observation remains in the candidate payload. Measured
  synthetic: 2/3/5/8 pages -> 2/6/20/56 candidate pairs and 2/4/8/14 findings.
- **D6 INDEX VERSION.** A completed index whose
  `index_run_meta.rule_version` differs from `INDEX_RULE_VERSION` is deferred as
  `deferred_index_incompatible` and produces no comparisons/findings. Current
  caches remain reusable; source hashes/page ids and extractor generation are
  checked independently.
- **VERSIONS.** `NATIVE_DIMENSION_COMPARISON_VERSION` 1.0.0 -> **1.1.0**;
  `CONTRACT_VERSION` 1.9.0 -> **1.10.0**; `REPORT_VERSION` 1.2.0 -> **1.3.0**;
  `V2_FINDING_MATERIALIZATION_VERSION` 1.0.0 -> **1.1.0**. No schema,
  `INDEX_RULE_VERSION`, `RULE_SET_VERSION`, `COVERAGE_VERSION` or
  `SKILL_DIMENSION_CONSISTENCY_VERSION` change.
- **TESTS.** New `tests/test_stage4b2r_remediation.py` (27 tests) plus a real
  bridge subprocess contract test. Focused related set **248 passed, 1 skipped**
  before the final remediation additions; final results are recorded in PHASE42.
- **UNCHANGED.** No production database/installed state, OCR activation, provider
  call, V2 runtime behaviour, schema/migration, installer, tag, release or push.
  Installed MAIN 0.7.8 and accepted offline 0.7.9 are unchanged.
- **LIMITATIONS.** Synthetic fixtures only; no real collection accuracy, installed
  GUI, OCR/provider or release claim. The feature is OFF by default. D5 remains
  O(P²) at graph-enumeration level; larger-collection scaling requires a separate
  authorized decision.
- **COMMIT.** `e7d7d79` — bounded local implementation commit (not pushed, not
  tagged); documentation successor commit follows.
- **OWNER ACCEPTANCE (recorded separately, 2026-10-24).** The project owner accepted
  the separate-session independent technical review result for Stage 4B-2R
  (`e7d7d790067e4de19ce63f602066ca46227f5fe1`, documentation successor
  `ca7903f200210b0d76f020475ed0dc70e306afa6`) as sufficient **only** for the
  authorized 4B-2R scope and for proceeding to bounded Stage 4C-1. This is a
  project-owner decision record, not a personal signature, external approval,
  release certificate or human/organizational certification, and it does not
  authorize a release, installed-GUI activation, real-corpus qualification or live
  provider deployment. Historical review evidence is preserved.

## Stage 4B-2 - ordinary V1 reuse of the type-level comparison (unreleased; 2026-10-24)

**AUTHORIZED SCOPE.** The project owner separately authorized Stage 4B-2:
determine and, if the safety gates pass, let ordinary V1 analysis consume the
existing deterministic, type-level cross-drawing dimension comparison. No new
comparator, parser, geometry library, relationship graph, finding store, OCR or
provider path is created. Record:
`PHASE41_STAGE4B2_NATIVE_DIMENSION_COMPARISON_2026-10-24.md`.

- **REUSED (no second comparator).** `native_dimension_comparison.py` calls the
  existing `skill_dimension.native_tagged_dimension_observations()` value
  adapter, `compare_dimension_pairs()` and `build_dimension_candidate()`, then
  persists through the existing `VisualStore.record_comparison_once()` /
  `upsert_visual_finding()`. No PDF is re-extracted and no V2 visual job or
  provider is started.
- **CORRESPONDENCE CONTRACT.** A subject is (explicit normalized element mark,
  declared property, measurement direction); the value is never part of the key.
  A pair is admitted only from a persisted `shared_element_mark` edge, with both
  sides validated native tagged chains, `element_type=column`, an explicit
  `COLUMN TYPE <mark>` identifier, the explicit-mark matching basis, a printed
  millimetre unit basis, and width/horizontal or depth/vertical direction.
- **REVISION/SOURCE CONTRACT (fail closed).** Both pages need a non-conflicting
  identity, exactly one explicit equal normalized title-block issue/revision,
  exactly one explicit equal `project_number`, and current source evidence
  (`pages.sha256 == run_files.sha256`, content-derived `page_uid`, extracted
  page). Missing, ambiguous or different revisions/projects are refused; no
  revision is invented or silently equated.
- **INTEGRATION / ACTIVATION.** Ordinary `DetectionController.detect` runs the
  comparison only after `<index>` is `completed` and shared-mark edges exist.
  `Config.native_dimension_comparison_enabled` defaults to `False` and is not
  wired to the bridge/installed analysis; there is no hidden environment
  override. A deferred/incomplete comparison makes engineering coverage partial.
- **RESULTS.** Equal values persist as `comparable_equal` comparisons with no
  finding. A grounded difference persists as `comparable_different` and produces
  the existing advisory `conflicting_dimension` candidate (severity `inquiry`,
  `scope=type_level`) carrying both drawing identities, both evidence anchors,
  values/units, delta, method/compatibility and revision/project context. It
  never claims a physical-instance mismatch or confirmed design defect. Refused
  or unrelated pairs produce no finding.
- **DEDUPE / PASS ISOLATION.** Comparisons use the existing durable comparison
  key and findings the existing fingerprint key, so a re-run refreshes the same
  rows. A later V2 comparison produces the same candidate fingerprint and
  comparison key; the review projection shows one logical comparison. The V1
  container id includes the index and admitted-input digests; unreconfirmed old
  findings are reported stale.
- **CONTRACT / VERSIONS.** `CONTRACT_VERSION` 1.8.0 -> **1.9.0** adds finding
  `origin`, `native_dimension_comparison` status/counts and native comparison run
  ids, and separates native from provider visual finding counts.
  `REPORT_VERSION` 1.1.0 -> **1.2.0** labels these findings as mechanical V1
  type-level comparisons (not AI) and reports the native limitation. No schema,
  `INDEX_RULE_VERSION`, `RULE_SET_VERSION`, `COVERAGE_VERSION` or
  `SKILL_DIMENSION_CONSISTENCY_VERSION` change. `NATIVE_DIMENSION_COMPARISON_VERSION`
  is 1.0.0.
- **TESTS.** New
  `bim_review_engine/tests/test_stage4b2_native_dimension_comparison.py`
  (21 tests) covers agreement, advisory difference, different marks, direction/
  property mismatch, repeated type-level instances, missing mark/units,
  revision/project mismatch/missing/ambiguity, unrelated pages, invalidated
  source, revision-change invalidation, stale index/version, second-pass
  idempotence, V2-after-V1 identity, R-C1 deferral, disabled flag, review/report
  projection and a loose synthetic performance bound.
- **VERIFIED (development).** Focused Stage 4B-2 **21 passed**; related
  tag/rule/detection/contract/review/comparison/report group **163 passed**;
  full Python engine **2095 passed, 12 skipped** (722.96 s). Desktop typecheck +
  layout 99/99 + analysis + analysis-copy passed; Rust shell 157 passed, 1
  ignored; packaging contract scripts passed with the host-dependent skips.
- **PERFORMANCE (synthetic 2-page, 5 runs).** Detection median 4.5 ms (feature
  off) vs 43.7 ms (on); comparison module median 31.9 ms; traced peak ~0.2 MB.
  Not extrapolated to real 44/116-drawing collections.
- **DOCS.** `ARCHITECTURE.md` section 23, `TESTING.md` section 6.5, `README.md`,
  `AGENTS.md` and the PHASE41 record.
- **UNCHANGED.** No production database/installed state, OCR activation,
  provider/cloud call, V2 runtime, R-C1 logic, schema/migration, installer,
  tag, release or push. Installed MAIN 0.7.8 and accepted offline 0.7.9 are
  unchanged.
- **NOT VERIFIED / LIMITATIONS.** No independent adversarial review, human
  certification, real collection accuracy, instance-level correspondence, OCR,
  provider, installed-GUI or release claim. The feature is OFF by default and
  is not exposed in installed analysis. A difference remains advisory.
- **COMMIT.** `e4a122dfb9af4b8d79777ac9bdbee969d0913cd9` — bounded local
  implementation commit (not pushed, not tagged).

## Stage 4B-P1 — per-finding evidence provenance and truthful R-C1 deferral (unreleased; 2026-10-24)

**AUTHORIZED SCOPE.** On 2026-10-24 the project owner authorized **only**
Stage 4B-P1: preserve per-finding evidence provenance and correct the R-C1
deferral explanation. No other Stage 4B feature is included. Record:
`PHASE40_STAGE4B_P1_EVIDENCE_PROVENANCE_2026-10-24.md`.

- **CHANGED (review contract, `review_contract.py`, `CONTRACT_VERSION` 1.7.0 →
  1.8.0)** each Phase 3 finding's `evidence` object now carries the provenance
  that its own `drawing_evidence.build_finding_evidence()` result produced:
  `origin`, `evidence_contract_version` and `evidence_semantics`. Values are not
  copied from the document-level contract. Only a non-empty string origin/version
  and a mapping semantics object are preserved; missing, `null`, empty or
  malformed optional values become explicit `null`. All existing `source`,
  `target`, `source_locations`, `target_locations`, `target_references` and
  `linked_drawings` fields are unchanged. Visual findings keep their existing
  shape. The evidence locator contract itself remains **1.2.0**; no schema,
  evidence store, index or provider changed.
- **FIXED (rules, `rules.py`)** R-C1's deferral text no longer claims individual
  views/sections are unrecorded. It now states that printed headings are
  persisted, that target-view admission already requires source callout/target
  heading identity equality, and that no independently grounded correspondence
  permits comparing a different target heading. R-C1 still returns
  `deferred_visual`, emits no finding, and its matching logic, link admission,
  findings, thresholds and graph are unchanged. No `rule_version` bump was made
  for diagnostic wording; historical `rule_evaluations` rows are not rewritten.
  The qualification fixture note was corrected to the same fact.
- **CHANGED (desktop types, `desktop/src/types.ts`)** `Evidence` declares the
  three new optional finding-level fields (`string | null`,
  `Record<string, unknown> | null`); the Rust shell remains a pass-through.
- **CORRECTED (PHASE39 successor note).** `PHASE39_STAGE4A_READONLY_AUDIT_2026-10-23.md`
  is preserved byte-for-byte (SHA-256
  `6071B4281EB52C524ED271B5AA4E14AEEEFBA9B738F6B6010C90D72B297C60AC`). Its I1
  premise — an admitted view link with a *different* callout/target heading —
  is not constructible under current admission semantics, so I1 is superseded by
  the successor record. No R-C1 detection capability is claimed. R-C1 remains
  deferred until an independently grounded correspondence/contradiction contract
  is approved.
- **TESTS** new `bim_review_engine/tests/test_stage4b_p1_provenance.py` covers
  full metadata, legacy/partial/null/unexpected types, multiple locators,
  distinct-provenance isolation, JSON round trip and the real bridge subprocess.
  `tests/test_rules_phase3.py` covers the corrected R-C1 reason, no finding, and
  preservation of a historical evaluation row; `test_view_references.py` is the
  unchanged admitted/unresolved/ambiguous/refused regression proof.
- **VERIFIED (development)** focused **29 passed**; related contract/evidence/
  view group **103 passed, 1 skipped**; full Python engine suite **2074 passed,
  12 skipped** (677.74 s); desktop typecheck passed, layout **99/99**,
  analysis and analysis-copy contracts passed; Rust/Tauri **157 passed,
  1 ignored**.
- **DOCS** `ARCHITECTURE.md` (contract 1.8.0, finding vs top-level provenance,
  §12.1 R-C1 semantics, historical Stage 3 status wording), `TESTING.md` §6.4,
  `README.md`, `AGENTS.md` and the PHASE40 record.
- **UNCHANGED.** No R-C1 matching, link admission/refusal, finding generation,
  property comparison, R-G1, schema/migration, `INDEX_RULE_VERSION`, OCR flag,
  evidence store, provider/cloud behavior, installed MAIN 0.7.8, accepted offline
  0.7.9, frozen Stage 3 commit/tag or production data was changed.
- **NOT VERIFIED / LIMITATIONS.** No independent adversarial review or human
  certification; no live provider, real-OCR benchmark, GUI launch, installer or
  release claim. The next engineering comparison slice is **design only** in
  PHASE40 §10 and is not implemented.
- **COMMIT.** Bounded local implementation commit
  `44e83476e4eee9d333ac648db61f9787d65afe42` (not pushed, not tagged).

## Stage 3 project-owner acceptance and Stage 4A read-only authorization (documentation only; 2026-10-24)

**PROVEN.** The frozen Stage 1–3 baseline remains commit
`f8de9c6e8142f9afac47c22cf15897606cfe8615`, tree
`2fed873e9dd6fa1c4530935051fb10cc65f5d2e8`, tagged
`stage3-review-candidate-2026-10-23`. The preserved separate-session AI technical
review report is `STAGE3_FROZEN_COMMIT_REVIEW_EVIDENCE_2026-10-23.md` with SHA-256
`990CBCEC5D5C0787727A2A1C99B15B784B50F203CFA157AA40C15F6D78FF54FD`; the hash was
recomputed and matches.

**RECORDED.** The project owner, acting as **Project Owner / Authorized Operator**,
accepted the recorded verdict **`STAGE 3 FROZEN-COMMIT TECHNICAL REVIEW PASSED`**
as sufficient **only** for **read-only Stage 4A planning**, and authorized Stage 4A
by explicit written instruction dated 2026-10-24T00:05Z. Decision A1 and Decision
B1 are recorded in `PHASE38_STAGE3_ACCEPTANCE_2026-10-23.md`; the authorization
instrument is `STAGE3_ACCEPTANCE_AND_STAGE4A_AUTHORIZATION_2026-10-23.md`. A legal
name and handwritten signature were not supplied and are not invented.

**CLASSIFICATION / LIMITS.** The review was a separate-session AI technical review,
not a human review or organizational certification. The acceptance does not
authorize Stage 4 implementation, Stage 4B or later, OCR enablement, provider
calls, production-data changes, packaging, installation, or release. The installed
MAIN 0.7.8 and accepted offline 0.7.9 remain unchanged.

**DOCUMENTED.** Corrected `ARCHITECTURE.md` schema references that still described
schema v14 as current (`_SCHEMA_V1_SQL … _SCHEMA_V14_SQL`, "Current schema version:
14", the table-range wording, and the historical Stage 2 note). `SCHEMA_VERSION`
is 17 (`bim_review_engine/constants.py:77`). Added a narrowly scoped
`.gitattributes` rule so the LF-only evidence file keeps its pinned SHA-256 across
checkouts. Updated `README.md` and `AGENTS.md` status text to the recorded decision.

**UNCHANGED.** No production code, test, schema, migration, configuration, OCR
flag, dependency, database, installed application, frozen sidecar or release
artifact was changed. Schema remains **v17**; `INDEX_RULE_VERSION` remains
**2.6.0**; both OCR flags remain default **OFF**.

**NOT VERIFIED.** Human certification; real 44-drawing corpus; dense A0
generalization/performance; real deskew necessity; the specific mixed real-OCR
conflict fixture; V2 job-layer OCR pause/resume; Stage 6 packaging; installed OCR
behaviour; any release claim.

## Stage 3 final two-blocker closure — historical attribution and persisted ambiguity (unreleased, SELF-REVIEW)

**No installed application, accepted installer 0.7.9, MAIN 0.7.8, production
database, provider protocol, consent behaviour, default OCR path, relationship
graph, frozen sidecar or schema version was changed.** This section addresses
the two defects found by the separate-session adversarial review; it does not
start Stage 4. Schema remains **v17**.

- **FIXED (A1, historical v16 attribution)** `analysis_coverage` no longer
  credits a later live `drawing_identities` row to an older v16 pass merely
  because the row was created after the pass started. The legacy fallback now
  requires a completed pass window containing the identity creation time, no
  overlapping pass window, a `resolved` pass row and source-hash agreement.
  Missing/unparseable/overlapping timestamps fail closed as
  `stale_identity_pages`/`unresolved_pages`. Pass and identity rows are not
  rewritten; v17 snapshots and explicit pass markers remain authoritative.
- **FIXED (B1, persisted ambiguity)** a single shared
  `identity_status_from_evidence` decision now evaluates admitted competing
  title-block hypotheses and explicit ambiguity before treating a selected
  `full_identifier` as resolution. Native, fused and OCR paths use it. An
  admitted conflict persists `identity_status=ambiguous` and
  `page_status=partially_analyzed`, matching aggregate coverage. Native
  selection and both admitted observations remain; the competing value is not
  promoted. Unadmitted OCR noise remains non-conflicting; agreement,
  native-only, filename-only and OCR-only identities remain resolved.
- **ADDED** `tests/test_stage3_two_blocker_2026_10_23.py` with genuine
  v16→v17 migration fixtures and persisted-row assertions. `test_migration.py`
  now asserts the v17 `identity_snapshot_json` columns explicitly.
- **DOCUMENTED** the persisted/aggregate status contract, the legacy v16
  fail-closed attribution rule, the two packaging skips and the historical
  checkpoint count reconciliation in README, ARCHITECTURE, OPERATIONS, TESTING,
  AGENTS, PHASE36 (additive correction) and `PHASE37`.
- **VERIFIED (development)** focused two-blocker regressions **14 passed**;
  focused Stage 3/migration/OCR suites **124 passed, 1 skipped**; related
  indexing/identity/storage/OCR suites **111 passed, 4 skipped**; desktop
  typecheck and contracts passed (layout 99/99); Rust **157 passed, 1 ignored**;
  packaging contracts passed with **two** host-dependent skips. Full Python
  suite **2,063 passed, 12 skipped** (829.60 s); real local OCR (network
  blocked) **23 passed** (998.28 s); OCR qualification **5 passed**. Remaining
  results are recorded in
  `PHASE37_STAGE3_TWO_BLOCKER_2026-10-23.md`.

## Stage 3 narrow closure — pass-scoped identity, conflicts and snapshots (unreleased, SELF-REVIEW)

**No installed application, accepted installer 0.7.9, MAIN 0.7.8, production
database, provider protocol, consent behaviour, default OCR path, relationship
graph or frozen sidecar was changed.** This section addresses the residual review
findings only; it does not start Stage 4.

- **ADDED (schema v17, additive)** `identity_snapshot_json` on the run-scoped
  and pass-scoped coverage rows. The live `drawing_identities` row is replaced on
  re-index, so each pass now keeps the identity/provenance it actually
  interpreted. Historical v16 rows keep NULL and use the documented
  compatibility path; no historical row or identity is rewritten.
- **FIXED (F1)** `analysis_coverage` derives selected/resolved/OCR-supported
  identity and provenance from the current pass's own snapshot and source hash.
  A failed or disabled re-index reports zero current resolved/OCR-supported
  identity; pass A keeps its original resolved identity and evidence.
- **FIXED (conflicting title-block evidence)** admitted competing title-block
  identifiers from different evidence origins are exposed as
  `conflicting_pages`/`competing_titleblock_pages` and `ambiguous_pages`.
  Native selection is retained, but the page is not reported as a clean
  `fully_analyzed` identity. `selected_pages` is distinguished from
  `resolved_pages`; the competing candidate is not promoted into graph edges or
  findings.
- **IMPROVED (snapshot lifecycle)** verified source snapshots now live under the
  app-owned `<data_dir>/ocr_source_snapshots/` with an ownership marker.
  Cleanup is deterministic on runtime close (including exceptions) and a
  bounded marker-guarded startup sweep reclaims crash leftovers only when the
  owner is gone or the marker is stale on another host. Active runs, unowned
  paths, links/junctions and unrelated files are preserved; cleanup never
  follows links. Per-runtime byte (2 GiB default) and minimum-free-space
  (256 MiB default) budgets fail closed before an unverified read. Immediate
  cleanup after an abnormal process exit is not guaranteed.
- **ADDED** focused regressions
  (`tests/test_stage3_narrow_closure_2026_10_23.py`,
  `tests/test_stage3_snapshot_lifecycle_2026_10_23.py`), real OCR competing-value
  and success→failed-current-pass checks, and a `PHASE36` report. Registry
  transitions were appended for `constants.py` (schema v17) and for the Phase 5H
  manifest hash; historical entries remain unchanged.
- **DOCUMENTED** schema v17, pass-scoped identity snapshots, conflicting-title
  coverage and snapshot retention/limits in README, ARCHITECTURE, OPERATIONS,
  SECURITY and TESTING. OCR remains OFF by default, unpackaged and unadvertised.
- **VERIFIED (development)** standard Python **2,049 passed, 12 skipped**;
  focused Stage 3 **90 passed**; real local OCR **23 passed**; OCR qualification
  **5 passed**; Rust **157 passed, 1 ignored**; desktop typecheck/layout 99/99 and
  analysis contracts passed; packaging safety contracts passed (one pre-existing
  symlink scenario skipped on this host). **Correction (Phase 37):** the
  accurate count is two host-dependent skips — the release-publication symlink
  scenario and the qualification historical-artifact scenario.

## Stage 3 correctness/performance closure — F1–F10 (unreleased, SELF-REVIEW)

**No installed application, accepted installer 0.7.9, MAIN 0.7.8, production
database, provider protocol, consent behaviour, default OCR path, relationship
graph or frozen sidecar was changed.** This section records the targeted
remediation of the fresh-session adversarial review findings F1–F10. The failed
gate and the earlier remediation remain preserved as history.

- **ADDED (schema v16, additive)** pass-scoped coverage history:
  `analysis_run_passes` + `analysis_run_pass_completeness`, with
  `analysis_run_completeness` retained as the latest-row pointer. Every
  `index_run` with work creates a pass; OCR-disabled and failed re-indexes write
  an explicit current-pass row. Earlier passes stay immutable and auditable.
- **ADDED (schema v16, additive)** `identity_applicability` (applicable /
  not_applicable / insufficient / not_evaluated), identity-provenance counts
  (title-block-confirmed, native/OCR-supported, filename-only, conflicting,
  ambiguous, unresolved, not applicable, insufficient) and recorded blank-region
  inspection (`ocr_regions.inspection_status`, `inspection_json`).
- **FIXED (F1)** same-run re-index no longer inherits an earlier pass's
  `fully_analyzed`: OCR-enabled → OCR-disabled and enabled → failed-page
  re-index are covered, as are cached reruns and interruption.
- **FIXED (F2)** non-drawing pages are classified from positive evidence
  (cover/index/notes/legend headings, or a readable text-only page without
  title-block structure/geometry), not from the absence of a drawing number. A
  readable cover no longer downgrades the collection; a numberless
  drawing-like/unclassifiable page remains `insufficient`/partial.
- **FIXED (F3)** a bounded local blank/line-work pre-check skips all rotation and
  deskew inference only for confidently blank regions, records them
  `inspected_no_text`, and never treats whitespace as complete engineering
  analysis. Sparse/line-work regions get one upright pass plus bounded
  fallbacks; faint low-contrast marks are preserved.
- **FIXED (F4/F8)** OCR renders from a per-runtime immutable source snapshot whose
  SHA-256 is verified after copying; the original stat is rechecked at the page
  boundary. Observation retrieval now requires an explicit region/generation/run
  scope, excludes failed/superseded regions by default, and has a deliberate
  `include_invalidated=True` audit path. Invalidated raw lines cannot be returned
  as current evidence or enter identities/references/graph/findings.
- **FIXED (F5)** the OCR qualification test derives the expected schema from
  `SCHEMA_VERSION` (currently 16) instead of the hard-coded `14`; it passes in the
  OCR-enabled virtual environment.
- **EXTENDED (F6)** real-RapidOCR tests assert persisted line orientation,
  selected quadrant correction, source-region/generation references and clip
  transforms, and validate persisted deskew provenance when the real engine
  selects it. Measured limitation: no fixture was found where identity
  resolution *requires* deskew (the degraded 5° fixture also reads upright);
  the fake-engine regression proves the weak-read fallback branch executes.
- **FIXED (F7)** filename-only identity is reported as filename-only and no
  longer claims a `native` title-block origin; coverage exposes the full
  provenance breakdown without promoting filename-only evidence.
- **FIXED (F10)** reference dedupe is no longer quadratic (type/identifier/spatial
  cell index); ordinary words (`SCALE`, `REVISION`, `NOTES`) no longer generate
  identifier-ambiguity hypotheses; `pyproject.toml`'s optional OCR extra now
  mirrors the qualification lock.
- **MEASURED (F9, synthetic, 4 intra-op/1 inter-op threads)** A1/A0 at 200 source
  DPI, matched 200 render DPI and effective crop DPI 143.9/200 and 101.7/200:
  line-work-heavy A1 290.75 s → 238.23 s (68 → 52 inferences), A0 524.41 s →
  370.32 s (121 → 76 inferences); blank-heavy A1 54.9 s (9 inferences, 8/13
  regions skipped), A0 98.46 s (11 inferences, 17/21 skipped), both resolving
  `S-201`. Warm A1 0.79 s, warm A0 2.9 s with zero inferences. Full raw results
  are in `snapshots/phase34-stage3-closure/`. These are synthetic fixtures, not
  the real 44-drawing collection.
- **NOT CLAIMED** independent review, production certification, the real
  44-drawing corpus, V2 job-layer pause/resume wiring, Stage 6 packaging, installed
  offline OCR or any 0.7.8/0.7.9 rebuild. Stage 4 is not started.

## Stage 3 final-gate remediation — run-scoped coverage, rotations and rule scope (unreleased, SELF-REVIEW)

**No installed application, accepted installer 0.7.9, MAIN 0.7.8, production
database, provider protocol, consent behaviour, default OCR path, relationship
graph or frozen sidecar was changed.** The original failed-gate evidence is
preserved below and in `PHASE34_STAGE3_FINAL_GATE_2026-10-23.md`; this section
records the narrow correction and its new evidence.

- **ADDED (schema v15, additive)** `analysis_run_completeness`, keyed by
  `(analysis_run_id, page_uid)`, with `identity_status`. Run-scoped coverage is
  authoritative; the legacy page-scoped `analysis_completeness` table remains for
  historical Stage 1 data and is not consulted for run reporting.
- **ADDED (schema v15, additive)** `ocr_regions.generation_id`,
  `ocr_regions.deskew_degrees`, `ocr_runs.generation_id` and
  `detection_runs.selected_rules_json`. A plan generation is a stable hash of
  analysis run, page, source hash, plan signature and engine/model/renderer generation, so
  a restart with the same plan resumes and a changed plan cannot pollute current
  coverage. Superseded region rows are preserved for audit.
- **FIXED (N1)** rotated/skewed raster identification: bounded 0/90/180/270
  candidates for image-dominant crops, a drawing-number label-order uprightness
  signal, a bounded ±5° deskew fallback when the best quadrant read is weak, and
  correct inverse polygon/deskew transforms. Real OCR recovered `A-101` at
  90/180/270 and 5° skew; a mixed native/rotated title block recovered `A-101`;
  bboxes matched an independent ground-truth transform.
- **FIXED (N2)** each analysis run reports only its own coverage. A later failing
  run cannot overwrite or reinterpret an earlier run; feature-disabled runs
  report `not_evaluated`; cache reuse creates new per-run rows, not shared
  historical coverage.
- **FIXED (N3)** current coverage counts only the active plan generation.
  Historical pending/running regions remain auditable but cannot mark the current
  OCR run interrupted or keep its page partial. Indexing and OCR completion agree:
  a current-generation pending region leaves the page pending.
- **FIXED (N4)** the source is resolved and SHA-256 verified before any durable
  OCR run/region is created; the file stat is rechecked around rendering and a
  mid-render change rejects the new OCR evidence. Changed/missing sources create
  no OCR run, region or inference.
- **FIXED (N5)** detection rule scope is the deduplicated selected rule set.
  `status()`, direct outcomes and the exported report distinguish a subset from
  the full applicable rule set and track completed/failed/incomplete/skipped and
  not-applicable rules. Legacy task `complete` remains separate.
- **FIXED (N7)** cache identity includes the PyMuPDF renderer version (the model
  manifest already binds the ONNX runtime/model generation). Interrupted-work
  recovery is scoped to one analysis run. Current-run fusion consumes only the
  active source/model/plan generation.
- **FIXED (N15)** fusion no longer restores a global same-orientation fallback.
  Native runs are indexed in every bbox cell and queried with a bounded margin;
  OCR dedupe uses a spatial text index, and the cross-block grouping pass uses
  an orientation/perpendicular-band index instead of scanning every group. Candidate enumeration for
  5,000 × 5,000 zero-overlap runs fell from 45.96 s to 0.048 s (968×); boundary
  and rotated agreement links are retained.
- **VERIFIED** Python **2,014 passed, 12 skipped** (839.16 s); real OCR **18
  passed** (1,548.38 s, network blocked); Rust **157 passed, 1 ignored**; desktop
  typecheck and contracts passed (layout 99/99); packaging contracts passed (one
  symlink scenario skipped). Real OCR cold 10.7–57.3 s per rotated/skewed raster
  page, warm 0.04–0.07 s with zero inferences, process peak RSS 633 MB.
- **NOT CLAIMED** independent review, production certification, the real
  44-drawing corpus, V2 job-layer pause/resume wiring, Stage 6 packaging or Stage
  7 real-corpus acceptance. Stage 4 is not started.

## Stage 3 — Experimental native/OCR fusion (unreleased, default OFF)

**No installed application, accepted installer 0.7.9, MAIN 0.7.8, production
database, provider protocol, consent behaviour, default OCR path or frozen
sidecar was changed.** Stage 3 extends the Stage 1+2 working tree only.

- **ADDED** `bim_engine/ocr_fusion.py`: canonical projection of OCR observations
  onto `SpanRef`/`TextRun`; native/OCR agreement, OCR-only and conflict
  preservation; duplicate tile/crop suppression; truncated-fragment replacement;
  ambiguity variants; native-priority reference deduplication.
- **ADDED** `bim_engine/ocr_integration.py`: native-first page inspection,
  region/tile planning, selective render and local OCR, cache reuse, durable
  region/run recording, raster title-block prior, completeness recomputation and
  safe-boundary cancellation.
- **ADDED** `bim_engine/analysis_coverage.py`: run-level coverage separate from
  task completion, including extraction, OCR requirement/execution, indexing,
  reference extraction, rule execution and limitations.
- **ADDED** independent Stage 3 flag `ocr_fusion_enabled` /
  `BIM_OCR_FUSION`; it requires the Stage 1 master flag. Both default OFF.
- **CHANGED** `bim_engine/indexing.py`: guarded fusion path, additive
  `IndexOutcome.analysis_coverage`/`coverage_status`, page/region cancel hook.
- **CHANGED** `bim_engine/drawing_identity.py`: OCR provenance on fields and
  hypotheses, conservative OCR confidence, complete-line tie-break, small
  OCR-only label/value box tolerance.
- **CHANGED** `bim_engine/references.py` and `index_store.py`: reference/run
  provenance and OCR duplicate suppression through the existing contracts.
- **CHANGED** `bim_engine/ocr_policy.py`: a complete native ambiguous title block
  does not trigger OCR; sparse/absent/image-dominant ambiguity still requests
  targeted verification.
- **CHANGED** `bim_engine/textgroups.py`: additive native/OCR provenance fields;
  existing native behaviour and persistence unchanged.
- **CHANGED** `bim_engine/detection.py`: additive coverage fields; legacy
  `complete` meaning retained.
- **ADDED** `tests/test_ocr_fusion.py`, `tests/test_ocr_integration.py`,
  `tests/test_ocr_stage3_real.py`, `tests/_stage3_fixtures.py`,
  `tests/_stage3_real_fixtures.py`, plus native-first policy tests.
- **VERIFIED** standard engine suite **1,992 passed, 12 skipped** after review
  remediation. Real isolated OCR **11 passed in 222.20 s** after remediation,
  covering raster
  A3/A1/A0, mixed scanned title block, scanned reference, in-collection
  resolution, long identifier, Icelandic labels, `0/O` ambiguity, blank raster
  and native-dense/no-OCR. Cache reuse, failure, cancellation and flag-OFF paths
  are covered. Post-remediation synthetic results: A3 20.26 s / 804 MB, A1
  41.62 s / 1,136 MB, A0 79.47 s / 1,191 MB; warm A3 re-index 0.08 s with zero
  region renders.
- **REVIEW REMEDIATION** frozen production builds now fail closed unless they
  carry `QUALIFICATION_AUTHORIZED`; the bridge and Rust launcher strip ambient
  `BIM_OCR_*` variables. OCR sources are resolved through the registered
  project-file resolver and re-hashed before rendering. Truncated-fragment
  selection, distinct-identifier retention, native-over-OCR ranking, OCR-only
  identity confidence, title-block winner reuse, tile/page bounds, in-page
  cancellation, detection rule-subset outcome coverage, warm-cache render
  avoidance, grayscale adaptive contrast, single geometry decode, evidence dedup
  and shared normalization were corrected. Regression coverage:
  `tests/test_ocr_remediation.py` plus the detection subset test. The final gate
  found that the detection `status()`/duplicate-rule path remains open.
- **NOT VERIFIED / LIMITATIONS** rotated/skewed raster-only acceptance; the
  real 44-drawing collection; V2 job-layer pause/resume wiring; Stage 6
  packaging/clean-machine OCR; Stage 4 graph/rules; Stage 5 provider
  enhancements. See `PHASE33_OCR_FUSION_STAGE3_2026-10-22.md`.
- **FINAL GATE 2026-10-23 — FAILED (SELF-REVIEW).** Reproduced the full Python
  (1,992 passed, 12 skipped), real OCR (11 passed, network blocked), Rust (157
  passed, 1 ignored), desktop and packaging suites. New rotated/skewed raster
  tests found a 90-degree raster-only identity failure and a mixed 90-degree
  sheet reported `fully_analyzed` with no drawing identity. A later run over the
  same page can rewrite an earlier run's persisted coverage, and obsolete OCR
  regions from an earlier plan can keep a page permanently partial. Detection
  `status()` and duplicate rule IDs can still report complete engineering
  coverage. Issues 3, 8 and 9 remain partially closed. Do not begin Stage 4
  until the narrow remediation list in
  `PHASE34_STAGE3_FINAL_GATE_2026-10-23.md` is closed and the gate is re-run.
  *Remediation outcome appended in the section above; this failed-gate record is
  preserved as history.*

## Stage 2 — Adaptive native title-block and identifier generalisation (unreleased)

**No installed application, accepted installer 0.7.9, production database,
provider protocol, consent behaviour, OCR default path, relationship graph or
engineering rule was changed.** Stage 2 is a native-PDF-only generalisation on
top of the Stage 1 working tree.

- **ADDED** `bim_engine/titleblock.py`: spatial title-block discovery from page
  geometry with a multilingual label lexicon, right/bottom search priors,
  multiple ranked region hypotheses and direction-aware field geometry.
- **CHANGED** `bim_engine/profiles.py`: adaptive identifier candidates
  (`tekla` / multi-part `structured` / short `A-101`), typographic separator
  normalisation (soft hyphen and non-breaking spaces), collection hints, and
  evidence-based profile selection. `get_profile("auto")` now resolves to the
  general-purpose profile instead of `tekla_is`; genuine Icelandic/Tekla label
  evidence still selects `tekla_is`.
- **CHANGED** `bim_engine/drawing_identity.py`: labelled and unlabeled spatial
  identity observations, filename correlation, competing-candidate ambiguity,
  raw/normalised separation, per-candidate page/source hash, bbox, grammar,
  parsed parts, normalisation steps, evidence origin, score and rejection
  reason. Existing `drawing_identities` / `titleblock_fields` persistence is
  unchanged; Stage 2 evidence is additive JSON, not a schema change.
- **CHANGED** `bim_engine/textgroups.py`: direction-aware grouping for
  horizontal and 90/180/270-degree native text in the text's own reading frame;
  orientations are never merged. Fixes the pre-existing `0.0 or 1.0` direction
  corruption.
- **CHANGED** `bim_engine/references.py`: uses the adaptive grammar; short body
  identifiers require a drawing-reference cue, callout geometry or collection
  membership.
- **CHANGED** `bim_engine/indexing.py`: per-run collection hints and explicit
  profile-selection provenance passed into identity/reference interpretation.
- **CHANGED** `bim_engine/project_metadata.py`: `auto` no longer means Tekla;
  adaptive filename extraction and positive-evidence profile selection.
- **CHANGED** `INDEX_RULE_VERSION` from `2.5.0` to `2.6.0` so older indexes are
  not presented as Stage 2 evidence. The Phase 5H/5I/6D registry transitions are
  logged; frozen Phase 5F/5G artifacts and the 11/16 result are unchanged.
- **ADDED** `tests/test_native_generalization.py` and
  `tests/_stage2_pdfgen.py`: 16 synthetic native pages with independent ground
  truth, precision/recall/revision/discovery metrics, false-positive and
  ambiguity checks, negative cases, collection-aware persistence and an explicit
  no-OCR assertion.
- **VERIFIED** full engine suite: **1950 passed, 10 skipped**; desktop
  `typecheck` and all contract scripts; Rust `cargo test` (154 passed, 1
  ignored); all four packaging qualification scripts. Stage 1 OCR remains OFF;
  no provider call was made.
- **NOT VERIFIED / LIMITATIONS** the real 44-drawing collection; native/OCR
  fusion; Stage 4 graph/rule integration; Stage 5 provider enhancements;
  Stage 2 packaging/installer/GUI acceptance. See
  `PHASE32_NATIVE_GENERALIZATION_STAGE2_2026-10-22.md`.

## Stage 1 — Offline OCR foundation (unreleased, feature-flagged OFF)

**No installed application, accepted installer, production database, provider
protocol, V1/V2 analysis behaviour or finding/report semantic changed.** The
baseline was `000e95fad5bc1289e51670997dc23e2d4931547e`. Stage 1 is an
experimental foundation only; no OCR payload was added to the frozen sidecar or
any installer.

- **ADDED (schema v14, additive)** `ocr_runs`, `ocr_regions`, `ocr_lines`,
  `ocr_hypotheses`, `ocr_cache` and `analysis_completeness`. OCR observations
  live in dedicated tables; `text_spans` remains native-only. v13 rows are
  preserved; migration is transactional and creates no OCR evidence rows.
- **ADDED** `bim_engine/ocr_engine.py`: narrow RapidOCR 3.10.0 / ONNX Runtime
  1.31.0 adapter for PP-OCRv6 small detection/recognition and the PP-OCRv4
  mobile classifier. Lazy loading, explicit CPU threads, pixel/line budgets,
  image→PDF transforms, rotated-region mapping, session reuse and cleanup.
- **ADDED** pinned model bundle with manifest and SHA-256 verification:
  `PP-OCRv6_det_small.onnx` (`090F04AB…F94F`), `PP-OCRv6_rec_small.onnx`
  (`6F327246…4884`) and `ch_ppocr_mobile_v2.0_cls_mobile.onnx`
  (`E47ACEDF…215C`). Missing, corrupt, hash-mismatched or incompatible models
  fail closed; runtime downloads are impossible because every model path is
  explicit and local.
- **ADDED** `bim_engine/ocr_policy.py`: pure native-sufficiency/region-first
  policy, raster-only and image-dominant detection, tiled full-page fallback,
  rotated-text candidates, explicit uncertainty classes and bounded confusion
  hypotheses. It does not change default processing.
- **ADDED** `bim_engine/ocr_evidence.py`: shared OCR observation contract
  compatible with canonical `SourceRef`, plus an isolated read-completeness model
  (`fully_analyzed | partially_analyzed | unread`). OCR success is not
  engineering-fact completeness; a blank OCR result is `unread`, never a clean
  drawing.
- **ADDED** `bim_engine/ocr_store.py`: cache identity over source/page/region/
  bbox/render/rotation/DPI/preprocessing/engine/version/model/params; idempotent
  observations; restart-safe cache; interrupted `running` work recovers to
  `pending` and the run is recorded `interrupted`, never completed.
- **ADDED** feature flag default **OFF** (`BIM_OCR_EXPERIMENTAL` or
  `Config(ocr_experimental_enabled=True)`). The default `grunn`/`heild` and V2
  modules do not import the OCR modules; verified by test.
- **UPDATED (UI copy/presentation only)** the ordinary analysis page is now
  product-neutral: "Heildaryfirferð teikninga" is the primary action; optional
  external assistance is "Gervigreindaraðstoð — valfrjáls"; the authorization
  action is "Heimila gervigreindargreiningu"; offline availability is stated as
  "Staðbundin greining er tiltæk án gervigreindar." Missing optional AI consent
  is an informational state, not a warning. DeepSeek remains identifiable in
  Settings and in the detailed consent text (provider and data categories are
  still disclosed). No analysis mode, routing, consent enforcement, provider
  payload, stored identifier or resume behavior changed. New isolated tests:
  `npm run test:analysis` (assistance-state fixtures) and
  `npm run test:analysis-copy` (provider-neutral copy/consent disclosure).
- **ADDED** isolated synthetic qualification tool
  (`python -m bim_engine.ocr_qualification`) and tests covering correctness,
  provenance, rotated mapping, no-network/no-download, missing/corrupt models,
  cache hit/invalidation, restart, interruption, completeness and idempotency.
- **VERIFIED** 44 native and 36 provider baseline tests still pass. Stage 1
  OCR tests: 52 passed / 4 real-model skips in the standard environment (72 passed
  including the v14 migration test); 56 passed with the isolated OCR environment. Full engine suite: **1937 passed, 10 skipped, 0 failed** (see
  `PHASE31_OFFLINE_OCR_STAGE1_2026-10-22.md`).
- **MEASURED** synthetic crop, development machine: cold init 1,994.2 ms; first
  OCR 4,187.6 ms; warm OCR 3,423.6 ms; cache lookup 0.47 ms; observed RSS
  194.8 MB; 4 intra-op threads; 30.3 MB models. Not production performance or
  installer-size claims.
- **DOCUMENTED** `ARCHITECTURE.md` §19–20, `BUILD.md` (isolated dependencies and
  future packaging plan), `TESTING.md` §20–21, `README.md`,
  `THIRD_PARTY_NOTICES.md`, `DEVELOPMENT.md` and
  `PHASE31_OFFLINE_OCR_STAGE1_2026-10-22.md`.
- **NOT DONE / NOT CLAIMED** OCR in the default pipeline, native/OCR fusion,
  title-block/identifier/reference generalization, provider prompt changes,
  frozen OCR sidecar, installer rebuild/replacement, installed OCR support,
  container/Cloud migration or resolution of the actual 44-drawing failure.

## 0.7.8 — Architecture remediation (Phase 30)

Corrective release on top of accepted MAIN 0.7.6. **No comparison admission,
evidence authority, numeric calculation, tolerance, persisted engineering
result, schema, consent model or provider protocol changed.** The local no-key
analysis path is preserved.

- **FIXED (F-01, cross-project stale state)** every project-scoped asynchronous
  loader in `desktop/src/state.ts` now carries a request ticket
  (`project_requests.ts`). A response is applied only while the selected project,
  selection generation and request sequence still match. This covers contract,
  run/visual/job status, review history, review save and start-analysis, including
  A→B→A and same-project newer-refresh ordering. Regression test:
  `desktop/scripts/project_requests_test.mjs`.
- **FIXED (F-03, release provenance)** `build_release.ps1` refuses a
  `-Channel release` build from a dirty tree before any version stamp. After the
  build, the temporary version stamp is restored and HEAD/cleanliness are
  re-verified before publication. Qualification remains the explicit dirty-tree
  development channel. Tests: `desktop/packaging/workspace_paths.tests.ps1`
  scenarios I/J/K.
- **FIXED (F-04, engine timeout)** synchronous engine calls now have bounded
  deadlines (`Bridge::call_with_timeout`); a stalled child is killed and reported
  with the operation name, never treated as success. Deadlines are
  operation-specific (status 60 s, default read 120 s, scan/report 600 s).
- **FIXED (F-09/F-13, one envelope)** one `BridgeEnvelope` parser is used by the
  command bridge and the job runner, with `bridge_version` major validation. A
  successful step with an empty/unparseable envelope is now a failure. The error
  excerpt is character-truncated, so a non-ASCII malformed reply cannot panic the
  `panic=abort` shell (independent-review blocker).
- **FIXED (F-07/F-08, package review and coverage)** the UI and PDF use one
  `load_drawing_set_review` projection. The exported report states quantified
  extraction coverage, alternative-read pages, per-file status and identifier
  gaps instead of only a qualitative caveat.
- **FIXED (F-15, redaction)** compact-JSON/query-shaped API keys and inline
  `sk-…` credentials are redacted in diagnostics.
- **ADAPTED (F-17, pdf.js)** pdf.js 6 has no eval option; explicit
  `disableAutoFetch`/`disableStream` hardening is set for untrusted PDFs.
- **MEASURED, DEFERRED (F-05)** serial 116-PDF extraction 19.5 s; thread
  prototype 19.7–24.0 s at 2/4/8 workers; indexing 25.4 s dominates. Serial
  implementation preserved; no speedup claimed.
- **DEFERRED with evidence (F-10/F-11/F-12/F-14/F-16/F-18)** no measured scale
  trigger or no correctness impact; F-19 accepted per the audit recommendation.
- **SOURCE PROTECTION (F-02)** a local annotated tag is created for the released
  source; no approved off-machine destination or push authorization was available.
  This remains an operator action; see
  `PHASE30_ARCHITECTURE_REMEDIATION_2026-10-20.md`.
- **STATUS** release, installation and offline-installer evidence are recorded in
  the Phase 30 report and the final handover.

## 0.7.9 — Self-contained offline user installer (Phase 30 packaging)

Same source commit as 0.7.8 (`f503980dcf01e0aad09134b1e9d240a315f7bcf5`) and the
same application/engine behaviour. 0.7.9 is the immutable packaging identity for
the embedded-runtime variant, so the two release artifacts remain distinct and
traceable.

- Windows x64 NSIS setup with the complete frozen Python engine (PyMuPDF,
  Shapely/GEOS, NumPy and bundled dependencies), frontend, Verkís branding,
  Icelandic presentation and both PDF report kinds.
- WebView2 `offlineInstaller`, silent; bundled Microsoft Evergreen Standalone
  Installer 1.3.287.9 (214,156,024 bytes, SHA-256 `0625FB5C…FF3E8`, Authenticode
  Valid, signer Microsoft Corporation). No runtime download is required.
- Installer: `dist\phase6c\release\Teikningayfirferd-Setup-0.7.9-x64.exe`,
  261,635,376 bytes, SHA-256
  `CB98E2EC7CD9F6A3C9AA9B8A100BBFBD74A8EF6C1A5C1C2F016B1B49669F403C`.
- Staged engine SHA-256 `0B8EC50A…F4556`; application executable `DCC4FF19…F13B`.
  The staged engine was run outside the repository (`doctor`: frozen, all native
  dependencies importable). No project data, credentials or customer PDFs are
  included.
- **Clean-machine qualification is pending.** The artifact was not installed on
  this development host (it carries the release identity and would upgrade MAIN);
  no clean Windows VM/Sandbox is available here. The second computer provides the
  final external acceptance.

## 0.7.7 — Self-contained offline Windows installer (Phase 29)

Packaging-only change on top of accepted MAIN 0.7.6. **No comparison
admission, evidence authority, numeric calculation, persisted result state,
schema, consent model, provider protocol, analysis mode or DeepSeek behaviour
changed.** The full 0.7.6 local capability set remains available without a
provider key.

- **ADDED (`-OfflineWebView2`)** an explicit installed-build option that merges
  `desktop/src-tauri/tauri.webview2-offline.conf.json` over the channel
  installer config. The narrow overlay may set only
  `bundle.windows.webviewInstallMode = { type: "offlineInstaller", silent: true }`;
  `Assert-OfflineWebView2Config` fails closed on `skip`, `downloadBootstrapper`,
  `embedBootstrapper`, non-silent installs and any identity/bundle override.
- **VERIFIED (payload)** after a real build the script reads the generated NSIS
  script, requires `INSTALLWEBVIEW2MODE "offlineInstaller"`, an existing
  `WEBVIEW2INSTALLERPATH`, the `File "/oname=...MicrosoftEdgeWebView2RuntimeInstaller...exe"`
  directive and a silent `ExecWait`, rejects a setup under 100 MB, and records the
  source installer's name/version/bytes/SHA-256/Authenticode status/signer plus
  the embedded oname in the manifest's `webview2` object. Phase 29 evidence
  extracted the compiled setup and confirmed the embedded
  `MicrosoftEdgeWebView2RuntimeInstaller.exe` (214,156,024 bytes); its inner
  payload contains WebView2 runtime **155.0.4283.62** (the Edge Update wrapper is
  1.3.287.9, not the runtime version).
- **UNCHANGED (ordinary builds)** the normal release and qualification installer
  configs still use `webviewInstallMode = "skip"`; only an explicit
  `-OfflineWebView2` build changes that. The accepted 0.7.6 installer remains
  byte-for-byte unchanged.
- **TESTS** `desktop/packaging/offline_installer.tests.ps1` (offline, no build)
  covers the overlay contract and negative controls, real `-ValidateOnly`
  provenance for release and qualification, portable refusal, and the 0.7.6 hash
  guard, plus generated-NSIS fixtures for skip/missing path/missing File/wrong
  oname/non-silent. Full suites: Python 1881 passed/6 skipped; Rust **146
  passed/1 ignored** (143 library + 3 credential/redaction integration);
  TypeScript clean; layout 97/97; all packaging guards passed.
- **STATUS** the private 0.7.7 release-identity setup was built from clean commit
  `eacb46eba682cab2f6105e0dafdb17f795fd72cd`:
  `Teikningayfirferd-Setup-0.7.7-x64.exe`, 261,295,544 bytes, SHA-256
  `801DEEDC6B2F5B6EDC7A46C08ED54A1928189599EAF52B7FB76484F4F8E57876`;
  engine `C96128EBB7E65CE5612E17690577C9A4AE0B96E4FDD44D67E83605D0707DB619`.
  The final payload was extracted and its executable, engine and embedded
  WebView2 payload matched the manifest. The release-identity setup was **not**
  installed on the development host, because doing so would upgrade MAIN 0.7.6.
  The installed DEV build was exercised locally with a disposable data root and
  no API key: a fresh 116-PDF project produced 330 admissible equal comparisons,
  38 inquiry findings, 151 unresolved mandatory questions and 79 drawing-set
  reference groups, matching the accepted 0.7.6 baseline; both report kinds
  exported and were inspected; restart persistence passed. A fresh run with the
  final 0.7.7 engine reproduced the same counts and both reports. Silent install
  measured 39.78 s, the GUI was responsive in 3.47 s, and the 116-PDF final-engine
  pipeline took about 115 s (extract 27.9 + index 20.6 + detect 2.5 + visual
  64.5). The DEV qualification build was silently uninstalled: its install
  directory and
  shortcut were removed, its data root was unchanged, and MAIN 0.7.6's
  executable/engine hashes and shortcut were unchanged. **Clean-machine
  qualification remains incomplete:** this environment has no clean Windows
  VM/sandbox and is non-admin, and the development host has WebView2 installed.
  The delivered setup is therefore *built, payload-verified and locally
  exercised*, not certified on a WebView2-absent offline machine. The setup is
  unsigned; Windows SmartScreen may require an explicit "Run anyway" and must not
  be bypassed. See `PHASE29_STANDALONE_OFFLINE_INSTALLER_2026-10-19.md`.
- **CORRECTION** the Phase 27 entry below says MAIN 0.7.6 was "not installed or
  tagged". That statement is superseded: 0.7.6 is installed on the development
  computer, tagged `v0.7.6` → `ab474c1`, and its installed executable and engine
  hashes match the 0.7.6 manifest. The historical entry is preserved.

## Unreleased — PDF reference-status localization (Phase 27)

Report-presentation correction on top of installed MAIN 0.7.4. No comparison
admission, evidence authority, numeric calculation, persisted result state,
schema, consent model, provider adapter or DeepSeek behaviour changed.

- **FIXED (raw enums in the detailed PDF)** drawing-set reference groups now
  render `Staða marks`, `Sönnunargögn` and `Rýnistaða` through the shared
  Icelandic presentation contract. `not_supplied` renders as **Ekki í pakkanum**,
  `confirmed_package_observation` as **Staðfest pakkaathugun**, and
  `open_review_question` as **Opin rýnispurning**. The same mapping is used by
  the desktop UI.
- **ADDED (shared vocabulary)** `drawing_set_availability`,
  `drawing_set_evidence_states` and `drawing_set_review_statuses` were added to
  `desktop/src/presentation_is.json`, with loaders in `presentation.ts` and
  `presentation_is.py`. Unknown values get a truthful Icelandic fallback rather
  than an unexplained raw token.
- **CHANGED (technical traceability)** each detailed-report reference group
  carries explicitly labelled **Tæknileg skráning** rows containing the persisted
  raw `category`, `target_availability`, `evidence_state` and `review_status`.
  These are the only places those tokens may appear.
- **FIXED (typography)** the PDF writer preserves the base-14 font's typographic
  glyphs through `TextWriter`, so **Samanburði lokið — gildi samsvara** now uses
  the same em dash as the GUI instead of a substituted hyphen. Curly quotes and
  other controlled typography in headings and prose are preserved.
- **HARDENED (latent fallbacks)** finding severity, confidence, review status,
  finding-category and evidence-caption fallbacks now use truthful Icelandic
  fallbacks instead of raw values. These paths are not triggered by the accepted
  data, but the invariant is now explicit.
- **TESTS** new `tests/test_phase27_pdf_localization.py` renders the real
  drawing-set reference report layout from controlled fixtures, rejects raw enum
  tokens in user-facing fields, asserts the exact technical values in the
  rendered fixture report, preserves source identifiers verbatim, and verifies
  mixed typography including
  the em dash, middle dot, arrow, `≤`, `≥`, curly quotes and ellipsis. The
  frontend localization contract covers the new vocabulary.
- **STATUS** DEV qualification passed on final commit
  `ab474c18d51f9e45d4266ed9a3354b5f960e9732`. A 0.7.5 candidate was built from
  `5c3ed1a` and is preserved as a **superseded, uninstalled artifact**
  (`479B35003E482A2D022667A83490263918D7FDB159413AC769860CB031ECBFAB`). Because
  the build policy forbids republishing a version, the final approval-ready
  candidate is **0.7.6**, **not installed or tagged**:
  installer `8315C0653002CAB2AA6798DF91564B97EF36C44D418ECB10B043BC1B9AE04423`,
  executable `98BBD156368603F63B0F7C66D0D4344EDC41079B863B3783D3E6E19B10EA6C49`,
  frozen engine `4445FB608F42511F873F74ECDEA4F2B605D5C6DEE43FC226948AB8A438247B56`.
  Installed MAIN 0.7.4 and its production data are preserved. See
  `PHASE27_PDF_REFERENCE_LOCALIZATION_2026-10-19.md`.

## Unreleased — Professional finish, authentic Verkís branding and Icelandic presentation (Phase 25)

Product-finish hardening on top of the accepted Phase 24 navigation fix. No
comparison admission, evidence authority, numeric calculation, persisted result
state, schema or provider protocol changed. See
`PHASE25_PROFESSIONAL_FINISH_AND_BRANDING_2026-10-19.md`.

- **FIXED (report branding)** the Verkís header/footer no longer draws the
  earlier vector reconstruction. Both `management` and `detailed` reports place
  the exact operator-supplied `verkis-logo.png` (188×54, SHA-256
  `f2969ea6f5a042fbd0a636850890eb8d87e0eef48ce9dd80170e3d3cdbd38e19`) at its
  true aspect ratio. The asset is packaged into the frozen engine; a missing or
  hash-mismatched asset fails the export instead of substituting a lookalike.
  Every page carries the logo; `Bls. X af Y` and the footer identity remain.
- **ADDED (Icelandic presentation)** one shared contract,
  `desktop/src/presentation_is.json`, now supplies comparison states, reasons,
  authorities, outcomes, properties, element types, directions, reference
  statuses and controlled dimension clauses to both the desktop UI
  (`presentation.ts`) and the PDF engine (`presentation_is.py`). Internal
  identifiers and stored evidence are unchanged; unmapped English prose is
  replaced by a truthful Icelandic fallback and remains available only in an
  explicitly labelled **Tæknileg skráning** view.
- **CHANGED (equality wording)** `Lokinn jafnvirðis-samanburður` is replaced by
  **Samanburði lokið — gildi samsvara**. The human-review area is headed
  **Takmarkanir og yfirferð verkfræðings** and states that the result confirms
  correspondence of the specified measurements, not the validity of the design
  as a whole. Equal, different, not comparable, unsupported model claim,
  unresolved, incomplete and unknown outcomes have distinct labels and badge
  colours; a green successful-comparison badge is never used for an unresolved
  state.
- **FIXED (mixed language)** comparison detail, dimension reasons, view-reference
  statuses (including `column` / `wall_column`), the drawing-inventory
  `extracted` status, engine marker-type `unknown` inside finding detail,
  drawing-set technical labels and persisted legacy records no longer expose
  unexplained English engine text in normal labels. Original drawing text
  (`COLUMN TYPE S2` etc.), drawing identifiers, filenames and raw evidence remain
  verbatim. PDF reports are fully Icelandic apart from that source evidence.
- **FIXED (adversarial-review corrections)** the presentation contract now
  covers the engine's real `COMPARISON_STATES` (`conflicting_source_observations`,
  `model_verdict_conflicts_with_evidence`, `incomplete_or_failed`), real outcome,
  comparison-type, property, basis, reference, marker-kind, scale, identity,
  orientation, category and inventory vocabularies. Marker `(gerð: section/detail/
  elevation/view)` is no longer collapsed to “óþekkt”. The management subject
  table keeps refused comparisons separate from unresolved/incomplete ones. The
  detailed report now retains a labelled **Tæknileg skráning** row with the raw
  property/type/state/outcome/authority and any unmapped raw reason. Equal wording
  is measurement-aware, and mixed English containing an Icelandic token is no
  longer treated as localized.
- **FIXED (second review pass)** the management summary now counts source
  conflicts with possible differences, matching its subject table; the
  human-review statement is affirmative only when at least one comparison was
  equal; identifier differences use identifier wording; the Icelandic word
  `of` no longer triggers the English-prose fallback; and the remaining
  dimension/reference values (`drawing_identity`, `unclassified`, direction
  `unknown`, scope/heading kinds, property statuses) are localized.
- **FIXED (final review pass)** PDF group summaries use neutral/group-specific
  notes instead of measurement-only wording; `scope_kind="plan"`, legacy
  `source_conflict`/`evaluation_error` states and V1 `depth`/`top_level`/
  `drawing_number` properties are mapped. The candidate passed a final
  independent adversarial review with no blocker/high/medium finding.
- **FIXED (PDF typography)** the base-14 fallback now maps the Icelandic low
  opening quote `„` (and low single quote `‚`) to a readable ASCII quote instead
  of a dash-like glyph.
- **VERIFIED (reports)** the accepted 116-PDF project exported through the bridge
  as a 6-page management report and a 275-page detailed report; the authentic
  logo appeared on 6/6 and 275/275 pages, and a text scan found no
  `deterministic comparison`, `Native`, `Datum`, `Normaliserað`,
  `Native texti` or `equal_comparable` leakage. The `COLUMN TYPE S2` occurrences
  are original drawing text. See the Phase 25 report for crops and hashes.

## Unreleased — Review navigation restoration (Phase 24)

Fixes the operator-reported Results → Drawing Review → `Til baka í niðurstöður`
defect. No analysis, comparison admission, report content, schema or provider
behaviour changed. See
`PHASE24_RELEASE_AUDIT_AND_NAVIGATION_FIX_2026-10-19.md`.

- **FIXED (navigation)** `applyRoute` used to reset the active view's
  `.content.scrollTop` to zero on every route entry. Returning from Drawing
  Review therefore discarded the reader's position. A shared, project-scoped
  viewport snapshot now captures the outgoing Results container and restores the
  exact offset after the view is shown again. Restoration uses animation frames,
  a `ResizeObserver` for delayed layout and a `MutationObserver` for a
  late-inserted selected row; it contains no sleep or polling timer.
- **FIXED (selected finding)** Results finding rows now carry a stable
  `data-finding-key` and a `selected` class. Selection changes toggle the class
  in place without rebuilding the page. The saved finding identity is used only
  when that row was visible when the operator left and the restored list reflowed;
  it never pulls a row the operator had already scrolled past back into view, and
  never jumps to a different item.
- **SAFETY (scope)** Snapshots are keyed by view *and* project id, and the Review
  carries its origin project id, so a position cannot be restored into another
  project or after a project switch. A Drawing Review opened from Verkefni, a
  direct detail entry, and an ordinary sidebar visit all start Results at the
  top. Filters, search text, comparison paging, expanded sections and review
  selection are preserved because the view is not remounted. A background
  contract/run-status refresh on the same project also retains the visible
  Results scroll position.
- **VERIFIED** static layout contract **97/97**; rendered browser check passed at
  1920x1080, 1600x900, 1366x768 and 1180x720, including three distinct deep
  offsets over a 32-row fixture per size, a same-project contract refresh, a real
  reduced filter (1/32 rows), a non-visible anchor that is not pulled into view,
  direct-entry top and project-switch isolation. TypeScript typecheck clean; full Python and Rust
  suites run for the patch candidate (results recorded in the Phase 24 report).

- **VERIFIED (installed DEV)** qualification `qual-phase24-20261019-255796d`
  installed side-by-side and exercised through the installed WebView2 GUI:
  three deep offsets restored exactly (3,453→3,453; 4,757→4,757;
  6,138→6,138), same-project refresh 4,450→4,450, off-screen anchor 100→100,
  filter and selected row preserved, source/target PDFs rendered, package review
  and comparison detail opened read-only, restart reopened the 116-drawing
  project. DEV project DB and MAIN data hashes unchanged; no provider dispatch.
- **BUILT (MAIN candidate, not installed)** `0.7.3`, source commit
  `f839b5a`, installer
  `Teikningayfirferd-Setup-0.7.3-x64.exe` (43,296,885 bytes, SHA-256
  `7092FB80713DC4B89CA03B765CBD82F67D111DD79E308B4E9FA4737C36A945DF`).
  The candidate is not installed, tagged, published or accepted; installation
  awaits explicit operator approval.

## 0.7.2 — MAIN integration, two report experiences and production reference review (Phase 23)

Integrates the accepted Phase 18–22 DEV line into MAIN and closes the
demonstration release gates. No new engineering comparison family and no change
to comparison admission.

- **ADDED (UI)** comparison detail now shows Icelandic outcome, basis, datum, unit-basis and property labels while preserving the raw stored identifiers and source evidence. Canonical stored property/outcome identifiers and the recorded reason remain visible alongside the Icelandic labels. The 0.7.0 and 0.7.1 pre-acceptance builds were superseded by 0.7.2 before final acceptance; neither is a released version.
- **ADDED (MAIN reports)** two explicitly different experiences over the same
  persisted evidence: `management` (`Teikningayfirferð — Yfirlit greiningar`,
  concise, grouped subjects/inquiries/package summary, bounded source crops) and
  `detailed` (`Teikningayfirferð — Ítarleg greinargerð`, full inventory,
  all review groups/occurrences, pairwise values/units/basis/source locations,
  AI provenance and open questions). The report kind is carried through the
  bridge, Rust command and Results UI. Page numbering is `Bls. X af Y`; the
  Verkís header/footer, logo position and date are unchanged.
- **ADDED (report integration)** the Phase 22 drawing-set review is derived
  read-only inside report generation from the same run. Management reports show
  package totals, categories and a bounded set of source crops; detailed reports
  enumerate all 79 groups / 354 occurrences with source drawing, file, page,
  printed reference and exact/absent/ambiguous target state. A pre-v13 or stale
  database reports the review as unavailable instead of inventing counts.
- **CHANGED (production review)** `view-references` and the drawing-set review
  are no longer DEV-gated. The command remains read-only (no comparison, finding
  or provider write) and is available in the installed MAIN release; the
  dimension-annotation inspector remains DEV-only.
- **CHANGED (DeepSeek sizing)** the live V2 session no longer overrides every
  task with a fixed 4096 output-token ceiling. `None` now means “use the
  task-specific budgets” (`page_overview` 12288, localized reads ≥ 4096, with
  reasoning headroom). Truncated responses remain incomplete and are never
  accepted as complete. No provider identifier or endpoint changed
  (`deepseek-flash`, `https://api.deepseek.com`).
- **VERIFIED (fresh 116-PDF run)** project `prj-d69dfa2c00464a72`, run
  `run-20261019-095222-4aa71031`: 116 files/116 pages, 970 reference records,
  330 comparisons (324 baseline native numeric + 6 additional S2/section-detail
  numeric comparisons on three drawing pairs), all closed/equal. All 324 baseline
  rows are preserved unchanged and the six additions are new evidence, not copied
  historical rows; 38 inquiry findings
  (20 `conflicting_marker_target`, 18 `missing_or_unresolved_target`), all
  unreviewed. V2 engineering coverage is **partial** (151 open questions) and is
  reported as such; computational status is completed.
- **VERIFIED (package review)** 79 groups / 354 occurrences / 14 absent target
  identifiers / 69 referring locations in 31 source drawings / 970 reconciled
  records; 7 identifier-variant targets, 4 incomplete identifiers, 40
  target-view-not-located groups (200) and 21 ungrounded-source-view groups (73).
- **VERIFIED (reports, pre-install)** management PDF 6 pages, 4 source crops;
  detailed PDF 260 pages, 160 source crops; every page has `Bls. X af Y`, no
  blank/corrupt pages, all pages readable, Icelandic characters render, and
  contents derive from the new run. Exact hashes are in the Phase 23 handover.
- **ACCEPTED (installed 0.7.2)** installer SHA-256 `021b4cd9…014748`; installed exe `83da4a32…a2ab86`; installed engine `c5517dee…c2777e`. Both report kinds exported through the installed GUI, with and without an API key, opened and page-number-validated. Full acceptance record: `PHASE23_MAIN_RELEASE_HANDOVER_2026-10-19.md`.
- **SAFETY / UNCHANGED** schema v13; no destructive cleanup; no historical
  project removed or reinterpreted; MAIN 0.6.16 and all prior runs preserved;
  local analysis works without an API key. **No live DeepSeek call was made**;
  the new project has no provider consent. Live-provider acceptance remains
  **NOT VERIFIED** and must not be inferred from offline/mock tests.

## Unreleased — Drawing-set reference coverage review (Phase 22, DEV)

Turns the persisted printed-reference/view-link evidence into a grouped,
reviewer-facing package-completeness review. No schema change, no new
comparison, no provider dispatch and no new Findings class. See
`PHASE22_DRAWING_SET_REFERENCE_REVIEW_2026-10-19.md`.

- **ADDED (`bim_engine/drawing_set_review.py`)** read-time deterministic grouping
  of 970 evaluated records into 79 review groups / 354 occurrences on the fresh
  116-drawing project. Categories separate exact absent targets (6 targets, 34
  locations), one-segment identifier variants (7 targets, 34 locations),
  outside-project reference (1), incomplete identifiers (4, 12), target view not
  located (40 groups, 200) and ungrounded source view (21 groups, 73). The review
  distinguishes `referenced_not_supplied` from a confirmed missing deliverable
  and never asserts a design error.
- **ADDED (stable identity/counts)** every group has a versioned, run-scoped
  `issue_key`, occurrence count, distinct source-drawing count, source pages and
  exact PDF bboxes. Category and package totals reconcile explicitly:
  970 evaluated = 116 title-block identities + 41 self references + 218
  cross-drawing admitted view links + 241 document-level mentions + 354 review
  occurrences. The phase-21 total of 222 admitted view links (including four
  same-drawing links) is preserved.
- **ADDED (DEV UI)** the existing results inspector now shows package summary,
  distinct missing targets/sources/locations, category groups and drill-down to
  all occurrences. Target panes open only for an exact supplied target; a variant
  or ambiguous target is never opened as if it were exact. Missing targets show
  source evidence only. The review reuses the existing source/target PDF panes
  and never writes a comparison or a finding.
- **ADDED (evidence tool)** `tools/phase22_reference_evidence.py` builds a
  deterministic 20-group reviewed subset and a disjoint 20-group held-out
  subset, verifies source text/bboxes, exact target availability, PDF SHA-256 and
  size with PyMuPDF, and scans all 116 PDFs for full printed identifiers missing
  from persisted records. Real run: reviewed 20/20, held-out 20/20, 116/116 pages
  scanned, 528 direct identifier occurrences, 0 unmatched pages. This is a
  developer/software review, not qualified-engineer accuracy.
- **SAFETY GATES** stale persisted view evidence is refused; `insufficient` /
  `pending` / unknown target states become an explicit incomplete-resolution
  review question, never present/absent; duplicate identifiers become ambiguous,
  not exact; generic callout labels become ambiguous view markers, not a missing
  view. The review is read-only: the bridge/tool do not change the SQLite file
  (measured size and SHA-256 unchanged).
- **UNCHANGED** schema v13, the 330 historical accepted comparisons, the fresh
  Phase 21 project's zero property comparisons, MAIN 0.6.16 and all historical
  project data. No live provider call was made.
- **MEASURED** Phase 22 review build ~0.2 s; `view-references` bridge response
  ~1.24 s and 2.65 MB on the real 970-record project; SQLite growth 0 bytes.
  Installed DEV GUI: package summary rendered in 2.28 s, group modal in 63 ms,
  source/target PDF panes in ~6 s; review command left the 55,672,832-byte DEV
  project database SHA-256 unchanged. Qualification artifact
  `qual-phase22-20261019-267dea2` (installer SHA-256
  `A2261F4F8E89E34AC6C198BA55073801B2D4D0DE695E7E81E6617A9654F9377A`) was
  installed side-by-side and verified; MAIN 0.6.16 was untouched.

## Unreleased — Cross-view validation and actionable target evidence (Phase 21, DEV)

Validates the Phase 20 view links against original PDFs and makes the accepted
evidence explicit without manufacturing a comparison. No schema change, no new
comparison and no provider dispatch. See
`PHASE21_VIEW_REFERENCE_VALIDATION_REPORT_2026-10-19.md`.

- **VERIFIED (stratified review)** 50 admitted links (plus 14 rejection controls)
  passed independent PyMuPDF text/identity/scale-band checks and visual crop
  review; 20 deterministically held-out admitted links also passed. This is a
  developer/software-review sample, not a corpus-wide precision estimate.
- **CORRECTED (view heading)** a nearby dimension label is no longer joined into
  a view heading. `550 Undirstaða U5` becomes `Undirstaða U5`; the sibling join
  now requires a short marker token within 32 pt.
- **ADDED (scale-conflict evidence)** ambiguous dimension annotations retain the
  competing printed declarations (denominator, heading, anchor bbox, distance)
  and the refusal states that they were not substituted without independent view
  membership. All 43 Phase 19 demotions remain ambiguous; none is promoted by
  circular scale agreement.
- **CORRECTED (provisional false negatives)** one of eight (2000, case-006) is
  admitted by a narrow printed-text placement tie-break between two identical
  parallel dimension lines. The other seven remain refused/ambiguous because the
  candidate geometry does not match the printed chain; termination rules are
  unchanged.
- **ADDED (evidence payload)** admitted links/graph edges now carry the exact
  printed callout marker bbox, marker method/confidence, target heading kind
  (`section_marker_bubble`, `bare_marker_bubble`, `printed_detail_label`,
  `printed_view_label`) and target heading marker bbox. This distinguishes a
  detail label from a mere balloon while preserving the printed scale band.
- **SAFETY GATES** a bare target marker bubble without a printed title/size
  note in its own heading band is ambiguous, not admitted (a note 550 pt away
  does not qualify); an explicit source/target revision mismatch refuses the
  view link. The semantic verifier rejects claimed edge types outside
  `RELATIONSHIP_EDGE_TYPES`, and instance-scoped subjects are not counted as
  type-level context.
- **STALE EVIDENCE** the inspector and reconcile compare
  `index_run_meta.rule_version`, `drawing_views.detection_version` and
  `dimension_annotations.extractor_version` with the current constants. A
  Phase 19/20 project returns `available: false` with the version reasons
  instead of being shown as Phase 21 evidence; reconcile skips writing view
  edges from stale evidence.
- **PROVENANCE** `INDEX_RULE_VERSION` 2.5.0, `VIEW_DETECTION_VERSION` 1.1.0 and
  `DIMENSION_ANNOTATION_VERSION` 2.1.0. Existing pages become pending; a
  Phase 19/20 index is not presented as Phase 21 evidence without reindexing.
- **ADDED (DEV UI)** the inspector highlights the source callout bubble plus
  reference text and the target heading plus note, shows heading-kind and exact
  coordinates, and renders bounded ambiguous/refused lists with reasons. It never
  writes a comparison. Subject-bearing groups render before the large
  no-subject group, and the source/target PDF panes zoom and scroll to the
  printed evidence band (verified in the installed DEV GUI on a fresh
  116-drawing project: 222 links, 3 subjects, 0 comparisons). Artifact
  `qual-phase21-20261019-0d10d58`; GUI navigation measured at 0.87-1.01 s per
  developer-only task, with no professional time-saving claim.
- **UNCHANGED** schema v13, `RELATIONSHIP_EDGE_TYPES`, the 330 accepted
  comparisons, MAIN 0.6.16 and all historical project data.

## Unreleased — View-to-view printed reference evidence (Phase 20, DEV)

Adds a discipline-neutral, source-grounded relationship from a printed callout on
one drawing view to exactly one printed view label on a resolved target drawing.
The accepted 330 comparison records and the page-level relationship vocabulary are
unchanged; view links are navigation/context evidence, not proof of the same
physical component. See `PHASE20_VIEW_REFERENCES_REPORT_2026-10-18.md`.

- **ADDED (`bim_engine/view_references.py`)** a deterministic projection over the
  existing `"references"`, `markers`, `drawing_views`, `drawing_identities`,
  `dimension_annotations` and `text_spans` evidence. It namespaces every
  source/target identity by run, drawing identifier, revision, page and view;
  records the source-view assignment basis and alternatives; resolves a target
  view only by the *complete* printed heading label (hyphenated/dotted labels are
  not split, generic words such as `SNIÐ` are not identities, and a
  cross-reference-list mention is not a view label); preserves ambiguous/refused
  links with reasons; and records reciprocal view/page references without
  upgrading them to instance identity.
- **ADDED (relationship graph)** `drawing_view` nodes and
  `view_references_view` edges written by `reconcile.py` in one transaction. The
  edge type is deliberately outside `RELATIONSHIP_EDGE_TYPES`, so the existing
  page-level comparison scheduler cannot consume it. `IndexStore.count_derived`
  reports `view_reference_edges` and `page_relationship_edges` separately.
- **ADDED (`structural_notes.collect_view_size_notes`)** explicit printed
  structural size notes (for example `Steypt veggsúla 300x300mm`) are associated
  with a view only when the note is the view heading itself or the uniquely
  nearest same-band heading with a bounded horizontal gap. The result is
  type-level context, never a property comparison.
- **ADDED (property gate)** an engineering comparison is *eligible* only when the
  same explicit type-level subject signature is present on both sides, the
  matched source subject itself has an independently supported property, every
  matched property has an explicit unit basis, revisions are explicit and equal,
  and the units are identical. No Phase 20 comparison record is written.
- **ADDED (`dimension_interpretation.py`)** an offline bounded
  `reference_interpretation_task` and deterministic proposal validator for the
  `deepseek-flash` identifier. The task carries source-localized context and
  structured output, cannot authorize dispatch, and cannot admit a relationship,
  comparison or finding.
- **ADDED (DEV UI)** a read-only results inspector showing source/target drawing
  and view, printed reference, target type-level subject/properties, identity
  scope, missing evidence, reciprocal evidence and comparison eligibility. It
  reuses the existing side-by-side PDF panes; the production installed shell
  refuses the command.
- **REVIEWED (Phase 19 demotions, not remediated)** all 43 supported-to-ambiguous
  demotions have a *different* declared scale on the same sheet that agrees with
  the reconstructed span, while the local declaration chosen by view assignment
  does not. They remain ambiguous as unresolved scale-authority conflicts; the
  Phase 19 claim that all 43 were "correctly demoted" is not supported by this
  review. No scale or termination check was weakened to recover the count.
- **UNCHANGED** schema v13 (no migration), MAIN 0.6.16, historical project runs,
  findings/reviews/consent/provider ledgers and the 330 accepted comparisons.
  The graph signature/digest necessarily changes because admitted view edges are
  persisted.

## Unreleased — View-local scale authority and discipline-neutral annotation evidence (DEV)

Makes printed dimension evidence depend on the drawing view that actually
contains it. The previous layer treated every standalone `1:N` token on a sheet
as applicable to every value on that sheet; that could validate a 1:10 detail
against a 1:50 plan declaration elsewhere on the same drawing. The accepted S2
family and all 330 comparison rows are unchanged.

- **ADDED (`bim_engine/drawing_views.py`, schema v13, additive)** a conservative,
  source-grounded view representation. A view stores page identity, a heading
  and heading bbox, the printed declaration bbox, a region in original PDF
  coordinates (`closed_frame | declaration_anchor | page_scope`), applicable
  scales, detail/section/plan kind, references, confidence, detection version and
  every excluded title-block/scale-bar declaration. No view boundary is invented;
  a real closed frame is used only when the PDF contains one.
- **CHANGED (`dimension_annotations.py`, extractor 2.0.0)** scale-dependent
  validation is view-local. When several declarations are local, the printed
  value and measured span must agree with exactly one of them; the alternatives,
  distances and candidate views are preserved. Without a unique agreement the
  row stays `ambiguous` or `unknown`. A page-global declaration is accepted only
  when all standalone declarations agree or the drawing identity supplies the
  only scale. The old blanket bottom-10% title-block rule was narrowed so
  legitimate lower-row details are no longer hidden, while the title strip and
  scale-bar legends remain excluded.
- **ADDED (unit and notation semantics)** `printed_unit` is null unless the value
  or an applicable page declaration states a unit. Bare scaled linear dimensions
  are `inferred_construction_mm_convention`, never presented as explicit.
  `Þvermál stangar í mm` and similar component notes are not page-level unit
  declarations. `annotation_kind` separates line-supported linear dimensions from
  unclassified numeric annotations; diameter/radius/level/slope/spacing/component
  notation is form-only and never promoted to a structural property.
- **CHANGED (`structural_notes.py`)** the cast-element size-note semantics
  (`Steypt súla` / `Steypt veggsúla`, discipline `structural`, specialization
  `cast_element_size_note`) moved out of the common geometry module. The common
  layer preserves the result as a type-level property candidate with the printed
  unit explicit in the note.
- **ADDED (DEV inspector)** the annotation payload now includes view heading,
  view assignment, applicable scales, scale authority, unit status, notation kind
  and property status; the Results table and detail show them. The command
  remains DEV-only.
- **ADDED (`tools/build_annotation_reference_set.py`,
  `tools/score_annotation_reference_set.py`)** a deterministic stratified
  reviewer set (80 cases, nine evidence categories, annotation and view-context
  crops, standalone `review.html`, held-out flag) and a provisional-label scorer.
  Labels are explicitly developer/software-reviewer provisional; no engineer
  approval is claimed.
- **MEASURED (real 116-PDF DEV run)** 450 views on 116 pages, 52 pages with more
  than one view; 3,269 annotation rows, 2,646 supported, 168 ambiguous, 179
  refused, 3 partial, 273 observed; 432 geometric associations plus 14
  printed-note bindings (446 total), 19 ambiguous associations. 2,502 rows use a
  unique local declaration, 191 use printed-value/span agreement among several
  local declarations, 453 use a page declaration, 23 remain locally ambiguous and
  100 remain view-unknown. Units: 14 explicit note, 2,937 inferred construction
  millimetres, 318 unresolved; no page-level explicit unit declaration was found.
  Against v12: 2,577 supported rows stay supported, 43 are correctly demoted to
  ambiguous, 2 title-strip values are dropped, 71 lower-row annotations are added
  (67 supported), and 73 rows change scale evidence. The 330
  `visual_comparisons` rows are byte-identical; the 8 chains and 148 candidates
  keep the same keys and semantic values (per-page stores recreate timestamps).
- **MEASURED (planner envelope projection)** on the same indexed run,
  `plan_specialist_work` fell from 25.4 s to 0.67 s (profile 58.4 s to 1.43 s);
  `_drawing_envelopes` calls fell from 17,632 to 232 and `stable_hash` calls from
  3.8 M to 53 k. The planner fingerprint was byte-identical with and without the
  projection (verified on the real run and by
  `tests/test_planning_envelope_cache.py`), so task order, identities, evidence
  inputs, resume semantics and comparison eligibility are unchanged. The cache is
  per plan and bounded; no global/stateful cache was introduced.
- **PROVISIONAL (reference set, not engineer-validated)** 80 stratified cases;
  22 decisive developer-reviewed labels: 10 true positives, 0 false positives,
  8 false negatives (mostly conservative refusals of small/ambiguous dimensions),
  4 true negatives; precision 1.0 and recall 0.556 **on that deliberately
  non-prevalence labelled subset only**. The held-out subset has only 4 decisive
  labels. These are not whole-corpus metrics and not professional accuracy. See
  `PHASE19_VIEW_LOCAL_EVIDENCE_REPORT_2026-10-18.md`.

## Unreleased — General printed-dimension annotation intelligence (DEV)

Adds a second, deliberately weaker native evidence layer that recognizes real
printed dimension annotations independently of the strict `S2` mark/leader/
dual-axis family. The existing `S2` family, its candidate audit and all 330
accepted comparison rows are unchanged.

- **ADDED (`bim_engine/dimension_annotations.py`, extractor 1.0.0)** stage-separated
  reconstruction: printed value A → line/termination/declared-scale annotation B
  → geometric footprint association C → printed-note local detail D. A and B do
  not require a mark, leader, closed footprint, second axis or second drawing.
  The printed value is always the value source; the PDF-point span is never
  converted into a new millimetre value. A Stage-C footprint that matches an
  already admitted chain records provenance only and never creates a comparison.
- **ADDED (schema v12, additive)** `dimension_annotations`: one row per printed
  value with its line, boundaries, span, declared scale, scale error,
  terminations, every plausible alternative, association, printed-note binding,
  stage/status, exact reason and provenance. No prior table, column or row is
  altered, dropped or rewritten. Migration is atomic and fresh/upgrade paths are
  tested on disposable databases.
- **ADDED (`SpatialIndex.rectangle_at`, `_candidate_is_footprint_edge`)** a
  targeted four-sided closure check and a general rule that a closed-footprint
  edge is not a separate dimension line. This resolves the common "rectangle side
  looks like a dimension line" ambiguity without weakening the scale check.
- **ADDED (DEV-only Results inspector)** a minimal review surface for persisted
  annotation evidence with printed value, stage, status, line/boundaries, scale,
  termination, footprint/note association, alternatives, reason and a focused PDF
  region. The command is refused by the production installed shell and by the
  bridge without the explicit DEV gate.
- **ADDED (`tools/evaluate_dimension_annotations.py`, `dimension_interpretation.py`)**
  a read-only real-run evaluator with optional source-coordinate overlays, and a
  deterministic offline DeepSeek 1017 task builder. No live provider dispatch is
  authorized or performed.
- **CHANGED (`INDEX_RULE_VERSION` 2.3.0)** all existing pages become pending, so a
  migrated run is actually re-indexed and `dimension_annotations` is populated.
  Without this bump the inspector would read an existing run whose index state
  still said 2.2.0 and would show no evidence.
- **MEASURED (real 116-PDF DEV run, developer-reviewed provisional sample)** 3,200
  printed candidates, 2,927 with a plausible line, 2,622 supported, 123 ambiguous,
  179 refused, 3 partial, 273 observed (stage A only); 432 geometric associations
  (418 Stage C + 14 Stage D note-bound), 19 ambiguous; 4 printed notes. Standalone
  annotation recomputation on 116 pages measured 9.7 s; the final disposable
  v11→v12 direct re-index measured 32.3 s and the normal scheduler `index_run`
  measured 39.0 s (an earlier association variant measured 15.7 s; all are
  recorded). The 8 chains and 148 candidates keep the same keys
  and semantic content (per-page stores re-create their row timestamps); the 330
  `visual_comparisons` rows are byte-identical. A normal scheduler `index_run`
  completed 116/116 pages and marked every page 2.3.0. See
  `PHASE18_DIMENSION_ANNOTATION_REPORT_2026-10-18.md`.

## Unreleased — PyMuPDF/Shapely spatial dimension engine (DEV)

Generalizes the geometry association under the accepted `S2` feature without
weakening its admission gates. The working `S2` comparison family is preserved;
the real 116-PDF set still produces no additional admissible engineering subject.

- **ADDED (`bim_engine/spatial_geometry.py`, Shapely 2.2.0 / GEOS 3.14.1)** a
  focused spatial operations layer: normalized native segments with path/item/
  seqno provenance, an `STRtree` index, indexed closed-rectangle closure,
  extension-tick/extension-line queries and containment tests. The index answers
  spatial questions only; it never admits an association.
- **CHANGED (extraction, `get_cdrawings`)** the compact native geometry subset now
  uses PyMuPDF's faster `get_cdrawings()` representation (identical path/item
  content, measured 2.4× faster across the 116 pages) and preserves dashed
  strokes, short extension ticks, non-zero solid axis-aligned dimension/extension
  lines and small curves. Zero-width `hair` strokes are never footprint edges.
  `get_drawings()` remains the fallback.
- **CHANGED (`tagged_dimensions.py`, extractor 2.0.0)** chains are no longer
  restricted to a symmetric three-value pattern or a dashed footprint. Any number
  of printed values is supported; solid or dashed closed footprints are accepted;
  the bounded segment must still match the footprint edges on both axes, with a
  real extension tick or perpendicular extension-line endpoint at both boundaries.
  A footprint edge is never a leader. Nested or multiple candidate footprints are
  refused as `ambiguous_footprint`; the nearest footprint is never taken as
  identity. The element class must now be confirmed by the printed note
  `Steyptar súlur S1 til S11 …`; without it the chain is quarantined rather than
  assuming the S-mark convention.
- **ADDED (schema v11)** additive `dimension_candidates` records every
  mark/footprint/leader/chain attempt and its stage, including refusals and
  ambiguity. No prior table, column or row is altered, dropped or rewritten.
  `INDEX_RULE_VERSION` → `2.2.0`; skill `dimension_consistency` → `1.6.0`;
  `NATIVE_DIMENSION_EXTRACTOR_VERSION` → `1.6.0`; planner → `1.8.0`.
- **REAL-SOURCE RESULT (SLN21, 116 PDFs)** the disposable full run reproduces the
  existing **324** non-S2 comparisons with an identical semantic multiset and
  adds the accepted **6** S2 comparisons (330 total; 4 occurrences; 2 subjects).
  The spatial detector admits only those four `S2 = 500 × 500 mm` occurrences. It
  records **148** candidates: 4 admitted, 5 ambiguous nested/multiple footprints
  (including the real A41 `S3` composite), 41 footprints without a supported
  dual-axis chain, 38 footprints without a separate leader, and 60 marks without
  a footprint. No new subject is admitted. Pages whose v10 geometry is the older
  dashed/extension-tick subset are read explicitly as a legacy subset; they still
  reproduce the S2 family, and the note states that solid-footprint
  generalization requires re-extraction.
- **REVIEW CORRECTIONS** an independent adversarial pass found and the change
  fixes: a stroke that is an edge/collinear with *any* local footprint can no
  longer serve as a leader; one printed dimension segment claimed by two
  footprints is refused (`ambiguous_shared_chain`) instead of borrowing
  evidence; curve chords (`kind="c"`) are excluded from footprint closure,
  leaders and ticks; nesting/overlap is checked against *all* local footprints,
  not only leader-targeted ones; a mark outside the printed note's declared
  range (for example `S12` against `S1 til S11`) is quarantined; STRtree query
  results are sorted so tick/leader selection and persisted evidence are
  deterministic; and legacy v1 geometry is accepted explicitly as a subset.
  Regression tests cover each case.
- **PERFORMANCE** on seven dense real sheets the indexed rectangle search took
  **83.3 ms** versus **2,508.9 ms** for the previous O(n²) dashed search (30.1×);
  all old physical rectangles were preserved within 2 pt. `get_cdrawings()` took
  **16.4 s** versus **40.0 s** for `get_drawings()` across all 116 pages. The
  full disposable run: extraction 57.7 s, indexing 29.6 s, planning 121.2 s,
  execution 111.9 s, persistence 0.30 s; peak traced memory 133 MB.
- **PACKAGING** `shapely==2.2.0` and `numpy>=1.26` are runtime dependencies and
  are included in the frozen engine (GEOS DLLs collected). Shapely is BSD-3-Clause
  and GEOS is LGPL-2.1; the redistribution obligation is recorded in
  `THIRD_PARTY_NOTICES.md`.
- **AI** no provider request was dispatched and no live authorization was used.
- **DEV GUI** the installed DEV qualification `sln21-spatial-20261018b`
  (installer SHA-256 `B993B76B…130A6`) was launched against a fresh disposable
  root. The status bar reports PyMuPDF 1.27.2.3 and Shapely 2.2.0/GEOS-3.14.1;
  the 3-sheet A41/A43/B41 project shows 6/6 S2 width/depth comparisons with
  footprint, dimension-line, scale, unit, matching-basis and type-level
  evidence; the full 116-PDF project shows 330/330 comparisons including the
  native concrete-cover records. The first qualification build was superseded
  after the Rust diagnostics layer was found to drop the new Shapely fields;
  `fix(ui): forward spatial engine diagnostics to the DEV shell` corrects that.
  No production/historical project was migrated or modified. Full report:
  `PHASE17_SPATIAL_ENGINE_REPORT_2026-10-18.md`.

## Unreleased — Element-bound column cross-section comparisons (DEV)

Adds one narrow, source-grounded native comparison family instead of more
generic observations: a printed dimension chain is bound to an explicit column
mark and a closed drawn footprint, then compared across drawings that carry the
same mark.

- **ADDED (schema v10)** additive `page_geometry` (zlib-compressed native vector
  primitives needed for dimension geometry) and `dimension_chains` (validated
  tag/chain/footprint/leader evidence). No prior table or row is altered or
  dropped. `INDEX_RULE_VERSION` is `2.1.0`; a page extracted before v10 has no
  geometry row and therefore yields no chains until it is freshly extracted.
- **ADDED (`tagged_dimensions.py`, extractor `1.0.0`)** the deterministic binder.
  It admits a chain only when an explicit body mark, a dashed leader, a closed
  dashed footprint, a symmetric three-value chain on both axes, four extension
  ticks, the sheet scale and a printed `mm` declaration all agree. The unit is never
  assumed; a geometrically valid chain without the millimetre declaration is stored
  `quarantined`.
- **ADDED (skill `dimension_consistency` 1.4.0 → 1.5.0; planner 1.6.0 → 1.7.0)**
  cross-drawing comparison via a new `shared_element_mark` relationship. It is
  type-level: the same explicit mark and property must exist on both sheets. The
  routing decision carries a subject allow-list, so the new edge cannot inflate
  unrelated general-note comparisons (for example concrete cover).
- **REAL-SOURCE RESULT (SLN21, 116 PDFs, accepted fingerprint
  `647d4c80…`)** four `S2 = 500 × 500 mm` occurrences are bound on A41 (twice),
  A43 and B41. No other sheet produced a chain (zero false positives). The
  local-only run reproduces the previous **324** admitted comparisons exactly and
  adds **6** pairwise records representing **2 unique element/property
  subjects** (S2 width and S2 depth) over 3 drawings. No real difference exists
  in this collection; a synthetic 500 vs 550 control produces
  `comparable_different` as a possible difference, never a defect.
- **AI** no provider request was dispatched. The historical 1,238 DeepSeek
  observations were analysed offline: 231 element-bound numeric observations
  were overwhelmingly duplicate concrete-cover declarations, lacked localized
  crop/geometry authority, and identified note classes rather than structural
  elements. Native geometry alone resolves this family; no AI call was added to
  manufacture incremental value.
- **UI** the existing Results comparison detail now also shows the element type,
  the stated matching basis and the exact source evidence text; it continues to
  show both values, drawing identities, coordinates and side-by-side PDF panes.
- **REVIEW CORRECTIONS** chain identity is run-scoped and edge identity is
  mark-salted, so re-analysing the same PDFs and pairs sharing several marks do
  not collide (both covered by regression tests). The subject allow-list also
  filters `not_comparable`/refused/unpaired coverage, not only equal/conflict
  records. Differing same-page values for one mark/property are preserved but
  quarantined. `CONTRACT_VERSION` is `1.7.0` and `V2_COMPARISON_VERSION` is
  `1.1.0`; the proposed requalification manifests were regenerated for planner
  `1.7.0`.
- **DOCUMENTATION** `ARCHITECTURE.md` §3, §4 and §9 and `TESTING.md` describe the
  new evidence and its refusal boundaries.

## Unreleased — Integrated V2 engineering review in the installed release

The installed release now runs the integrated V2 engineering layer automatically
for a full review. The ordinary user starts one review; the application selects
native/deterministic analysis first and, only with a recorded content-bound
consent, the evidence-justified DeepSeek reads. No end-user native/AI or mode
switch is required or shown in the installed workflow.

- **ADDED (runtime)** `BIM_V2_PRODUCTION=1` is set by the installed shell on its
  own engine child (`bridge.rs`) and is never read from the frontend or an
  inherited user setting. The engine admits only the canonical release data root
  (`%LOCALAPPDATA%\Teikningayfirferd`) for that runtime and refuses the DEV,
  portable and arbitrary roots (`v2_dev_runtime.authorize_production_data_dir`).
  The DEV runtime (`BIM_V2_DEV=1`) keeps its synthetic-root and DEV-root
  confinement unchanged.
- **ADDED (routing)** `start_analysis` accepts the V2 engineering mode in the
  installed release and the GUI runs it automatically at the full-review level.
  With a valid live consent the existing DeepSeek adapter and the planner's
  necessary follow-ups are dispatched automatically; without one the native
  review runs and the UI states that AI-capable tasks were not executed.
- **ADDED (consent)** live-consent grant/read and the project data-root binding are
  available in the installed release, confined to the release root; the engine
  independently re-verifies the exact source SHA-256 set and the bound directory
  before any render or transmission.
- **SAFETY** the DEV offline-fixture and `--live-provider` seams remain
  development-only and are refused by the installed release even if supplied.
  Historical runs are never retroactively reprocessed as V2 (mode selection still
  fails closed on resume).
- **SAFETY (review correction)** the installed shell now refuses to start a V2
  full review on a project whose engine data directory is outside the canonical
  release root, *before* the job's extract/index/detect steps can write there.
  The bridge's V2 visual step repeats the data-root authorization before it opens
  or migrates the database. A recorded V1 run cannot be resumed as V2: the
  installed UI disables that action with an explicit message, while a new full
  review still uses the integrated V2 workflow.
- **TESTS** engine **1713 passed / 6 skipped**, including the new
  `tests/test_v2_production_runtime.py`; Rust **141 passed / 1 ignored** (+3
  credential integration tests); frontend typecheck clean and layout **72/72**;
  all four packaging PowerShell suites passed.
- **DOCUMENTATION** `README.md`, `ARCHITECTURE.md` §17–§18, `OPERATIONS.md` §15 and
  `TESTING.md` §18 describe the production runtime and its boundaries.

## Unreleased — Finding source/target evidence identity repair

Trust-critical correction of the finding evidence projection. No analysis was
re-run, no provider was contacted, no accepted database row was rewritten and no
original drawing was modified.

- **FIXED (evidence contract, `drawing_evidence.py`, version 1.1.0 → 1.2.0)**
  `source_locations[].drawing_identifier` is now the canonical identity of the
  page that actually contains the marker/reference (resolved from
  `drawing_identities`), not `finding_evidence.target_identifier`. A marker label
  such as `2` can no longer appear as the source drawing, and R-D1 findings now
  carry their real source sheet(s) even though `findings.source_identifier` is
  NULL for that rule.
- **FIXED (R-B1 target side)** a persisted Phase 3 `side='target'` evidence row is
  the printed reference text on the source sheet, not an observation on the target
  drawing. Such rows are now reclassified into `source_locations` with
  `evidence_role='reference'`; the referenced target is exposed separately in
  `target_references`. Resolved targets carry the real target PDF as reference
  context (`observed_evidence: false`); unresolved targets carry the referenced
  identifier with no PDF. The source PDF is never substituted for a missing
  target.
- **ADDED (target semantics)** `target_references` (resolution status, resolved
  page/PDF, reference ids, source pages, occurrence count),
  `observed_evidence`/`evidence_role` on every evidence side, `reference_resolution`
  on target context sides, and document-level `evidence_semantics`.
- **FIXED (Results / Review workspace / PDF report)** source labels use the
  observed source drawing(s); the target column shows referenced identifiers and
  an unresolved indicator; the Review workspace distinguishes marker and
  reference locations on the source sheet, loads a resolved target PDF only as
  reference context, and shows an explicit missing/ambiguous/self-reference
  notice instead of a misleading substitute. The PDF report separates
  `Heimild` / `Viðmið` from `Tilvísun`, states that reference PDFs are context,
  and never emits evidence crops for a context side.
- **ADDED (companion inventory)** `findings_report.build_findings_inventory`
  projects every finding from `finding_drawings` + observed source evidence, with
  target references and resolution state kept separate. Regenerated the local
  review package as `review-package-2026-10-18-v2` (outside Git) and verified all
  38 rows and the original 12 selected items against the disposable database copy.
- **TESTS** added regression coverage for marker-label source identity,
  resolved/unresolved/ambiguous/self-reference target semantics, and no
  source-PDF substitution.

## Unreleased — Native element-class specification comparison (concrete cover)

Adds a second real native comparison family beyond tagged elevation labels:
explicit, labelled concrete-cover declarations printed on the structural
drawings. No provider was contacted, no historical run was resumed or modified,
and the installed 0.6.12 release is untouched.

- **ADDED (native extractor, `skill_dimension.py` /
  `_specification_note_observations`)** exact whitelisted element-class cover
  declarations (`Undirstöður`, `Botnplötur að neðan/ofan`, `Berandi plötur
  inni`, `Veggir að innan/utanverðu`, `Súlur`, `Súlur og bitar`) are read only
  inside the native `Steypuhulur:` (concrete cover) note block: from the heading
  left edge across its value width, immediately below the heading. Spans to the
  left of that column and the far-right metadata/revision column are outside the
  block and remain honest non-cover readings. The heading is the property
  declaration; the printed label is the element-class identity. The value must
  carry an explicit `mm` and lie in the defensible 10–100 mm cover range, using
  the new `native_text_specification_note` basis. The block may print the
  label/value colon or omit it; both forms are admitted, including the real
  colon-less `Berandi plötur inni 30 mm` lines. `Slitplata að ofan` and
  `Ásteypulag á stálplötur` are layer thicknesses on the same sheets, not
  cover, and were removed from the whitelist. A repeated identical declaration
  is deduplicated; a malformed, out-of-range or contradictory same-page
  declaration is preserved as quarantined with its real reason and is never
  compared. Every span in the note block is consumed, so a split
  `Undirstöður:` / `40 mm` line can never be re-read as a bare measurement or a
  fabricated grid span. `SKILL_DIMENSION_CONSISTENCY_VERSION` → **1.4.0**,
  `NATIVE_DIMENSION_EXTRACTOR_VERSION` → **1.4.0**,
  `V2_DIMENSION_COMPARISON_SKILL_VERSION` → **1.4.0**,
  `DRAWING_MODEL_VERSION` → **1.3.0**, `V2_ENGINEERING_POLICY_VERSION` → **1.1.0**,
  `SPECIALIST_PLANNER_VERSION` → **1.6.0**.
- **FIXED (native axis identity, `skill_dimension.py`)** an unclassified
  section/detail marker numeral with a leader dash or beside a full
  drawing-number reference is no longer treated as a structural grid axis, and a
  candidate axis pair must be collinear within 2 % of the sheet instead of 5 %.
  On the real 116-sheet set this removed every fabricated `GRID` observation,
  including rebar designations (for example a `K…c…` bar label) that had been
  bound to section-marker numerals. The ISO frame ruler and marker glyphs remain
  excluded; a genuine collinear axis pair still binds (positive control).
- **ADDED (comparison / durability / review)** the new observations flow through
  the existing subject projection, relationship gate, `compare_dimension_pairs`,
  deterministic executor, durable comparison store and review contract. Equal
  cover values on related drawings are completed `comparable_equal` records, a
  real difference is an advisory candidate, unrelated pairs are refused and
  one-sided readings are unpaired. `source_page_uid`, `target_page_uid`,
  `(pdf_x, pdf_y)`, the printed text and the element class are preserved; the
  canonical projection now carries the extractor's located evidence verbatim, so
  a scalar specification is never re-described as an axis span.
- **ADDED (report, `report_pdf.py`)** a cover comparison is labelled
  `element class / concrete_cover` (direction `not_applicable`), so the PDF does
  not present a scalar specification as a dimension span. The Results view
  already displayed element and property separately and required no structural
  change.
- **REAL-SOURCE ACCEPTANCE (offline, read-only)** on a disposable copy of the
  protected 116-drawing run: **324** comparison records over **60** related
  pairs — the existing **59** tagged-level equalities (including six `TS.10`)
  plus **265** concrete-cover equalities over 50 pairs. All 324 are equal
  comparisons, not findings; there were no supported real differences, 0 refused
  and 0 unexamined planned pairs, and 241 candidate pairs remained
  `pairs_not_eligible` because they shared no comparison subject. **426** native
  cover observations were located (all validated) on 82 pages, every one under
  the native `Steypuhulur:` heading: `Berandi plötur inni` 64 (including the 24
  colon-less real lines), `Botnplötur að neðan/ofan` 42 each, `Súlur` 32,
  `Undirstöður` 32, `Veggir að innan/utanverðu` 82 each, `Súlur og bitar` 50.
  `Berandi plötur inni` contributes 9 equalities; `Súlur og bitar` has no
  eligible related counterpart in this set, so its same-subject readings on
  unrelated sheets are refused by the relationship gate (not compared, not
  called unpaired). The source database SHA-256 was identical before and after,
  and all 116 source PDFs matched the run's SHA-256 manifest.
- **ACCEPTANCE HARNESS** `tools/v2_real_comparison_acceptance.py` now also
  asserts the concrete-cover family (426 native observations, 265 equal records
  over 50 pairs), that every admitted cover page carries the native
  `Steypuhulur:` heading, the preserved 59 level records, native-only
  source/target provenance, zero fabricated `GRID` observations, the
  60/60/0/0/241 planned/compared/refused/unexamined/not-eligible pair coverage
  and the source-database hash invariant. It fails closed if any invariant is
  not met.
- **DOCUMENTED AI BOUNDARY** the values are native and authoritative; no model
  reading was substituted and no live call was made. Future AI value is limited
  to contextual interpretation (which element a note governs, note/detail intent,
  graphical context) and would require independent native evidence before any
  comparison is admitted.
- **FIXED (final acceptance review, coverage scope).** Independent adversarial
  review confirmed that a concrete-cover specification note was being counted as
  resolving a page's ordinary dimension annotations. That over-suppressed 65
  mandatory `dimensions_not_comparable` questions (the earlier 268-question
  figure) and removed cover-only pages from the V1 model fallback. A cover note
  is comparable only in its own family: it no longer suppresses the page
  question and no longer removes the page from the fallback. The corrected
  canonical ledger is **333** questions (182 mandatory / 151 advisory:
  151 model-requested, 31 low-trust, 81 reference-resolution, 70
  `dimensions_not_comparable`); only **9** of the original 79 page questions are
  legitimately removed, because those pages carry a genuinely comparable
  non-cover native reading. A fresh offline run with no historical provider
  observations produces **151** mandatory questions (81 reference + 70
  dimension) and the same 324 comparisons over 60 pairs. No comparison family,
  live provider call or historical run was added or resumed.
- **BASELINE** the mutable Phase 5H code registry was rebaselined for
  `constants.py` and `visual_controller.py` with the transition recorded in
  `snapshots/phase6d/code-registry-history.json`; the 1.4.0 note-block
  correction rebaselines `constants.py` only, and the final coverage-scope
  correction rebaselines `visual_controller.py` only. The frozen Phase 5F/5G
  artifacts and the 11/16 result are unchanged.
- **TESTS** engine **1704 passed / 6 skipped** (including the 22
  specification tests); frontend `npm run typecheck` clean and layout contract
  **69/69**; Rust **144 passed / 1 ignored**; all four packaging PowerShell
  suites passed. Documentation: `README.md`, `ARCHITECTURE.md` §9,
  `ARCHITECTURE_V2.md` Phase 9, `ENGINEERING_SKILLS.md` and `TESTING.md`.

## Unreleased - Comparison run provenance and project-scoped comparison filters

Clarifies the deterministic comparison container identity and two Results
usability defects found during the three-drawing acceptance review. No provider
was contacted, no protected run was resumed or changed, and no comparator rule
was relaxed.

- **FIXED (review contract, `review_contract.py`, version 1.6.0)**
  `v2_visual_run_id` remains the canonical V2 materialization run (its
  provider/live provenance is reported separately) and is `null` for a
  deterministic-only pass. The durable container(s) actually holding the V2
  comparison rows are exposed as `comparison_materialization_run_id` (primary),
  `comparison_materialization_run_ids` (all containers),
  `comparison_materialization_deterministic_run_ids` (deterministic subset), and
  `comparison_materialization_deterministic` (true only when every container is
  deterministic), plus `analysis_mode.v2.comparison_run_id(s)`. V1 comparison
  rows are excluded by `comparison_kind`, so a legacy model comparison is never
  described as deterministic V2. When a deterministic container differs from
  the canonical visual run, the contract states that no external AI visual read
  is implied; other containers only report storage identity.
- **FIXED (Results wording, `desktop/src/views/nidurstodur.ts` +
  `desktop/src/i18n.ts`)** textual authority and coordinate precision are now
  separate: the authority badge is `Native texti` or `AI-studningur`; the
  precision badge is `Áætluð staðsetning` or `Punktstaðsetning` and is derived
  only from the canonical evidence-side location status/rect/point. The
  contract's `approximate` reading flag (including V1 non-corroborated/model
  provenance) continues to drive the AI-support warning, so legacy model rows
  keep their warning while a native point-only anchor no longer reads as an
  "unverified reading".
- **FIXED (comparison filters, `desktop/src/views/nidurstodur.ts`)** comparison
  search/outcome/authority filters and paging reset only when the selected
  project changes. Ordinary navigation, contract refreshes and in-project
  re-renders preserve them, and the existing body-only refresh keeps scroll and
  focus intact.
- **INSPECTED (offline, read-only; reported, not a new test artifact)** the
  protected 116-drawing set and the three-drawing run were inspected read-only.
  No genuine AI-required dimension comparison was established: all 116 Tekla
  PDFs carried a complete native text layer (no page required alternative
  extraction; no large raster overlays), and the historical model readings that
  appeared to be missing from native text were checked against rendered crops
  and found to be misreads (for example, a claimed `480/250/175` on
  `20100-3-30-005` is printed natively as `400/208/177`). Accordingly no
  planner/admission change was made and no provider request was issued. The
  59-comparison/6-`TS.10` offline acceptance remains unchanged.
- **TESTS** `tests/test_v2_comparison_pipeline.py` pins the deterministic
  comparison-container identity; `desktop/scripts/layout_contract_test.mjs` pins
  project-scoped filters and the authority/precision wording. Python suite
  1682 passed / 6 skipped; layout contract 69/69.
- **DOCS** `ARCHITECTURE.md` §18 and `TESTING.md` updated.

## Unreleased - V2 comparison results visible and usable in Results, Project and PDF

Makes the already-verified real V2 comparison records understandable and
inspectable in the normal user interface. No engineering comparator rule changed,
no provider was contacted, and the protected 116-drawing acceptance run/database
was read-only (hashed before/after).

- **FIXED (Project page, `desktop/src/views/verkefni.ts`)** a V2 run's comparison
  stage was derived from the legacy V1 visual-task `comparison_summary`, which is
  empty for V2 and therefore read as "no comparison work planned". The stage and a
  new coverage block now use the canonical review contract's persisted
  `pair_coverage` and `comparisons.count`: 301 candidate pairs, 10 eligible and
  planned, 10 compared, 291 not eligible, plus refused/unexamined, stored
  comparison records, engineering completeness and remaining questions. V1
  projects (no recorded V2 mode) keep the existing derivation unchanged.
- **ADDED (Results, `desktop/src/views/nidurstodur.ts`)** a dedicated comparison
  section consuming `contract.comparisons`, separating completed equal
  comparisons, supported potential differences, incomparable/refused
  comparisons and unqualified raw model observations, with deterministic findings
  and human-review decisions kept separate below. Each admitted comparison shows
  both drawing identities, element/property, raw and normalised values, unit,
  unit basis, datum, basis, evidence authority, source/target page and PDF-point
  coordinates, uncertainty and a human-verification note. Search, outcome and
  authority filters plus 40-row paging keep large projects usable without
  scrolling through hundreds of unrelated items; filtering re-renders only the
  comparison body so scroll/focus state is preserved.
- **ADDED (evidence navigation)** comparison items now carry the existing
  canonical `EvidenceSide` objects (`source_side`/`target_side`) built by
  `drawing_evidence.py`; "Skoða samanburð" opens the existing evidence-aware PDF
  panes at the recorded point. A V2 native anchor is point-only and therefore
  labelled `approximate` with its basis in provenance; a model-localized anchor
  stays approximate and is never presented as native verified text. No coordinate
  is invented.
- **FIXED (review contract, `review_contract.py`, version 1.5.0)** each
  comparison item now carries drawing identifiers, page indices, PDF rel paths,
  raw/normalised readings, unit, unit basis, datum, basis, approximate flags and
  the navigable evidence sides, in addition to the existing durable fields.
- **FIXED (PDF report, `report_pdf.py`)** every included comparison now has a
  compact block with both drawing identities, element/property, raw and
  normalised values with units, basis/datum, source/target page and coordinates,
  outcome, evidence authority, reason and human-verification caveat. All included
  comparisons are enumerated (explicit total; an intentional cap states the
  omitted count). `_Writer.key_values` no longer drops value lines longer than the
  label's line count, which silently truncated long evidence values.
- **VERIFIED (disposable, offline)** `tools/v2_real_comparison_acceptance.py`
  gained `--copy-to` and now persists the complete question ledger. On a
  disposable copy of the protected acceptance database it produced 59 equal
  comparison records across 10 eligible pairs (six `TS.10` equalities on three
  related sheets), 301/10/291 pair coverage, 342 durable questions, and a
  byte-identical protected source database. Tests cover the new contract fields
  and the PDF unit/coordinate evidence.
- **DOCS** `ARCHITECTURE.md` §18 and `TESTING.md` "V2 real cross-drawing
  comparison acceptance" updated.

## Unreleased - Real V2 cross-drawing comparison persistence and review exposure

Corrects the real V2 pipeline revealed by the completed 116-drawing acceptance
run. No provider call was made; the recorded acceptance run and database were
inspected read-only and copied to disposable storage for every test.

- **FIXED (planner, `skill_router.py` + `specialist_planning.py`)** a stored
  relationship edge no longer schedules a vacuous pair comparison. The dimension
  skill declares `requires_shared_subject`; the router schedules a relationship
  requirement only when both endpoints carry at least one comparable
  `(element, property, direction)` slot in common. On the recorded 116-drawing
  run this reduced 301 edge-derived requirements to the 10 genuinely eligible
  pairs (the 291 remaining pairs are reported as *not eligible*, not as
  "compared, no issue").
- **FIXED (execution, `specialist_planning.py`)** the relationship dimension
  executor now emits explicit `pair_comparison` records for every performed
  equal, conflicting, incompatible or refused comparison, with both source
  anchors (page, drawing identifier, pdf x/y, raw value, normalised value, unit,
  basis, datum, evidence text and authority). Equal comparisons remain
  comparisons, never findings.
- **ADDED (persistence, `v2_comparison.py`, `visual_store.py`)** durable,
  idempotent comparison persistence through the existing canonical
  `visual_comparisons` store (`comparison_kind='v2_dimension_consistency'`).
  A single `BEGIN IMMEDIATE` check-and-insert is keyed on the deterministic
  comparison identity, so a replay never duplicates a logical evidence pair.
- **ADDED (orchestration, `v2_dev_runtime.py`)** the V2 pass persists all
  comparison outcomes after materialization/reassessment and exposes inserted,
  deduplicated and pair-coverage counts in `V2DevReport.comparisons`.
- **FIXED (lifecycle, `v2_durable.py` + `v2_dev_runtime.py`)** the V2
  orchestration row now transitions `planned -> running -> terminal`
  (`completed`, `insufficient`, `cancelled`, `error`). A technically completed
  execution with unresolved mandatory engineering work is recorded as
  `insufficient`, never as a completed review. The materialized visual run now
  records `completed_at`.
- **ADDED (questions, `v2_durable.py`)** the complete question set is persisted
  in a durable `v2_questions` ledger (id, origin, advisory/mandatory, status,
  page, subject, statement, full payload). The run event retains only a bounded,
  explicitly labelled preview plus the true total.
- **FIXED (review contract, `review_contract.py`)** the canonical contract now
  exposes the actual V2 materialization run identity, the persisted comparison
  records (equal/conflicting/not-comparable) with source evidence, the persisted
  observation count (even when no finding was admitted), honest pair coverage and
  the complete question ledger. Contract version 1.4.0.
- **FIXED (report, `report_pdf.py`)** the normal PDF report describes performed
  comparisons, equality versus difference, refused pairs, provider observation
  counts and incomplete pair coverage separately from findings.
- **ADDED (model contract, `v2_response_schema.py` + prompt)** the V2 response
  schema now advertises `comparison_type` and the datum rule for tagged levels
  (schema 1.2.0); the materializer derives only the comparison family implied by
  the observation kind and normalises a value only when the printed value and
  unit parse cleanly. It never upgrades trust or rewrites historical readings.
- **REAL EVIDENCE (offline, read-only)** `tools/v2_real_comparison_acceptance.py`
  replayed the canonical planner/executor/persistence/review path on a disposable
  copy of the recorded 116-drawing acceptance database: 59 equal comparisons were
  persisted across all 10 eligible pairs, including 6 genuine `+41.10_TS.10`
  equalities on three related SLN21 sheets. The source database SHA-256 was
  unchanged. The report/contract expose 59 comparisons and 716 persisted model
  observations while still admitting zero AI findings (truthful).
- **TESTS** `tests/test_v2_comparison_pipeline.py`,
  `tests/test_v2_run_lifecycle_questions.py` and
  `tests/test_v2_runtime_lifecycle_integration.py` cover eligibility, equality,
  conflict, datum refusal, unlocated-AI refusal, idempotency, lifecycle and full
  question durability.

## Unreleased - Results scroll/focus fix and native tagged-level comparison

Fixes the user-visible Results-page scroll jump and advances the real-drawing
comparison path using only native PDF text. **No live provider call, no new
pipeline, no scheduler change, no schema change and no modification of the
preserved SLN21/DEMO21 runs.** The installed 0.6.12 release is untouched.

- **FIXED (UI, `desktop/src/views/nidurstodur.ts`)** checking or unchecking a
  report option no longer re-renders the whole Results page. The root cause was
  `emit("contract")` on every checkbox change: the view's `render()` called
  `clear(page)`, collapsing the `.content` scroll container (the browser then
  clamped `scrollTop` to 0) and destroying the focused checkbox. The report
  controls now update only the dependent notice/busy/result nodes in place; the
  scope preset updates the four include checkboxes directly; report generation
  updates the button and result row without rebuilding the page. The
  scope-exclusion notice moved below the controls it describes, so toggling it
  cannot move the checkbox the user just activated.
- **FIXED (UI, `desktop/src/views/nidurstodur.ts`)** Results filters now refresh
  only the findings body and count. Previously `setFilters()` rebuilt the page,
  which reset the scroll position and dropped focus from the search input after
  every keystroke. Reset still syncs the filter controls explicitly.
- **FIXED (UI, `desktop/src/views/teikningayfirferd.ts` + `desktop/src/state.ts`)**
  choosing a review status preserves the inner `.details-scroll` position and
  returns keyboard focus to the chosen status control across the details
  re-render; switching to a different finding still opens it at the top. Typing
  an explanation now emits only `reviewDirty`, so the textarea is not replaced
  and keeps focus mid-edit.
- **FIXED (UI, `desktop/src/views/verkefni.ts`)** level/mode/consent controls that
  rebuild the project panel preserve the `.content` scroll position and restore
  focus to the same named control.
- **ADDED (engine, `skill_dimension.py`)** deterministic extraction of **tagged
  level annotations** such as `+59.75_TS50` (extractor `1.2.0`). The printed tag
  (`TS50`, `TS.10`) is the element/property identity; the value is normalised to
  millimetres; the title block project number supplies the datum identity
  (`project:21031`). A level is comparable only when both the tag and the datum
  are established and the two pages have a resolved relationship edge.
- **VERSIONED** the canonical drawing projection (`DRAWING_MODEL_VERSION` 1.1.0)
  and the specialist planner (`SPECIALIST_PLANNER_VERSION` 1.4.0) because the
  projection now carries a level datum and the planner consumes level readings.
- **REFUSED BY DESIGN** a signed untagged level (`+40.610`, `+40`, `+40.610 m`),
  a frame-ruler tick, a section-marker glyph and a whole-page model observation
  are never admitted as element-bound level evidence.
- **REAL EVIDENCE (offline, read-only)** on the existing five isolated SLN21
  PDFs the deterministic extractor now finds 31 tagged level observations. The
  comparison produces 6 pairwise equal results for the named level `TS.10`
  (`+41.10`) across the two elevation sheets and the section sheet, with 0
  conflicts; all values agree. `TS00/TS20/TS30/TS40/TS50` are present on the two
  elevation sheets but those sheets have no direct relationship edge, so the
  comparison is refused rather than inferred through a shared neighbour. The two
  bare plan levels (`+40.610`, `+41.060`) remain unbound (no tag and no
  structural axes), which is an honest refusal, not a silent completion.
- **TESTS** new `bim_review_engine/tests/test_v2_native_level_comparison.py`
  (15; positive tagged-level binding/comparison, canonical projection, level
  conflict materialisation, page-scope provenance, signed-form negatives,
  marker/frame, unrelated-sheet, mismatched-datum, title-block, non-string and
  missing-datum refusals, and unpaired/refused coverage cases).
  `desktop/scripts/layout_browser_check.mjs` now drives
  the real rendered Results report toggles, Results search, project analysis
  level and review-status controls at four viewport sizes and asserts stable
  scroll, retained focus and the updated exclusion notice.

## Unreleased — two-pass live accounting, localized-escalation controls, and report-review corrections

Closes the accounting and localized-escalation gaps diagnosed after the second real
five-drawing DEV run (`run-20261016-230504-e2e84f59`, project `SLN21`), and corrects
the two defects confirmed by independent review of `ac4cbb0`. **No new feature, no
new pipeline, no scheduler change and no live provider call is made by this
change.** Offline only; the preserved run and the installed DEV application are
untouched.

- **FIXED (engine, `v2_dev_runtime.py` + `desktop/bridge/bim_bridge.py`)** the run
  summary (and the review contract) no longer report only the *final* pass. The
  second real run made five real DeepSeek requests in its overview pass, all
  durably reused by the escalation pass, so the final-pass-only summary reported
  **zero** external requests. `aggregate_run_accounting()` sums the honest
  per-pass accounting over **every executed pass**: genuinely new external
  requests (`live_requests`/`external_requests`), durable reuse counted
  separately (`reused_durable`/`reused_content`/`reused_canonical`), and measured
  input/output/image accounting. Retry, deduplication and cancellation behaviour
  are unchanged; no arbitrary request/spending ceiling is introduced.
- **FIXED (engine, `v2_dev_runtime.py`)** `_provider_usage_and_cost` measures usage
  only for outcomes where the provider was actually called
  (`provider_called`). A durable/content/canonical reuse replay maps the *original*
  read's usage, so counting it would have priced the first pass twice. Provider
  cost is reported as `measured_cost_usd` (from the provider's own token/rate
  accounting) and kept distinct from the conservative peak all-cache-miss
  `estimated_cost_usd` upper bound over the same measured tokens
  (`bim_review_engine/bim_engine/review_contract.py`, `desktop/src/types.ts`).
- **REVIEW CORRECTIONS (`ac4cbb0`)** independent adversarial review confirmed two
  low-severity defects, both corrected here:
  - **FIXED (engine, `report_pdf.py`)** the honest fallback scope label (which can
    name every included group) was drawn unwrapped on the cover and overflowed the
    right margin (measured x1 = 593.6 pt vs the 547.0 pt margin edge on an A4
    cover). It is now wrapped inside the accent band, bounded to the content width;
    the authoritative fully wrapped scope stays in the body.
  - **FIXED (UI, `desktop/src/i18n.ts`, `DEMO.md`)** the GUI still called the
    `unreviewed` bucket "tillögur gervigreindar" (AI-only) although that bucket also
    holds deterministic Phase 3 findings; the checkbox and scope wording are now
    provenance-neutral ("gervigreind eða vélræn"). This is a pre-existing wording
    inconsistency, not introduced by `ac4cbb0`, but it contradicted the same
    provenance-honesty fix.
- **VERIFIED OFFLINE — grounded localized escalation.** The second run made five
  whole-page reads and no new localized crop: reproduced offline, this is the
  engine's **correct refusal** — no `low_trust_observation`/`dimensions_not_comparable`
  region had a single trustworthy crop location, so no descriptor was produced and
  the committed whole-page read was durably reused (overview and crop request
  identities are distinct, so this is not a deduplication defect). No production
  planning code was changed. New controls:
  `bim_review_engine/tests/test_v2_localized_escalation_grounding.py` (positive: a
  genuinely located unresolved measurement produces exactly one authorized,
  source-grounded crop whose observation is persisted; negatives: an ungroundable
  ambiguity invents no crop, an unauthorized whole-page read is refused, overview
  and crop identities differ, and a grounded crop is dispatched once then reused).
- **TESTS** new `bim_review_engine/tests/test_v2_live_usage_accounting.py` (11;
  includes the end-to-end run-summary ↔ review-contract ↔ durable-ledger agreement
  through the normal bridge route and the A–E offline cases);
  `tests/test_v2_localized_escalation_grounding.py` (6); two new report guards in
  `tests/test_report_export_honesty.py` (now 6). Full engine suite green;
  `desktop` typecheck and layout contract green.

## Unreleased — report export honesty (false "no report created" + misleading scope label)

Fixes two user-visible reporting defects observed on the second real five-drawing
DEV run (project `SLN21` / `prj-18df250aa93c1d58`, run
`run-20261016-230504-e2e84f59`; the run and its database are preserved
unchanged). **Report/UI only — no engineering behaviour, no schema, no pipeline
and no provider call changed.**

- **FIXED (bridge, `desktop/bridge/bim_bridge.py`)** `review-report` now returns
  `saved: true` on a successful export. Previously the success payload omitted the
  `saved` field that the shell/frontend contract (`ReportResult.saved`) and the
  cancel path (`{"saved": false}`) rely on, so the GUI read `undefined` as *not
  saved* and showed "Skýrslugerð var hætt; engin skrá var búin til" even though the
  PDF had been written.
- **FIXED (UI, `desktop/src/views/nidurstodur.ts`)** the export result is judged by
  the engine's own returned output path; a missing legacy `saved` field, or a
  rejected promise, can no longer turn a genuine export into a false failure. Only
  an explicit cancel (`saved: false`) or an absent output path is treated as not
  saved.
- **FIXED (engine, `report_pdf.py`)** the report's stated scope (`Umfang: …` on the
  cover and in the body) is now derived from the groups **actually included**
  (`ReportOptions.resolved_groups()`), not from the preset name alone. A preset
  refined by an include toggle no longer states a narrower scope than the findings
  it contains (e.g. "staðfestar niðurstöður" while unreviewed candidates are
  present). An unrefined preset keeps its established label.
- **FIXED (engine, `report_pdf.py`)** a deterministic Phase 3 rule finding is no
  longer described with AI wording: the unreviewed bucket, the summary/scope rows
  and the per-finding classification labels now name the finding's actual
  provenance (`vélræn` for a deterministic rule, `gervigreind` for a Phase 4
  visual candidate), preserving the distinction between deterministic findings,
  AI-supported candidates, human-confirmed results and unresolved questions.
- **TESTS** new `bim_review_engine/tests/test_report_export_honesty.py` (4);
  full engine suite green.

## Unreleased — real-drawing V2 coverage fixes (native dimension honesty, grounded dimension escalation, sheet-size-aware projection)

Fixes the three concrete blockers exposed by the first real five-drawing trial
(project `prj-18df1b1ef39605f8`, run `run-20261016-200316-e52ab346`; preserved
unchanged). **No new engineering feature, no new pipeline and no scheduler
change were introduced; no live provider call is made by the source change
itself.** The changes are:

- **FIXED (engine, `skill_dimension.py`)** the deterministic native dimension
  extractor no longer treats the ISO drawing-frame (sheet-ruler) border zone ticks
  or an already-extracted section/detail marker glyph as a structural grid axis.
  On the real vector PDFs those glyphs had been bracketing dimension-like tokens
  and fabricating element identities (`GRID 3-2`, `GRID 1-4`) that were not real
  measured spans. Genuine in-drawing axes (clear of the outer 4 % frame band and
  not a marker glyph) still bind exactly as before; the synthetic fixtures'
  layout (axes at ≈5–11 % from the edge) is unchanged. A marker glyph is excluded
  only when the span *is* the marker (≥ half-overlapped by the marker box), so a
  genuine axis merely beside a bubble is kept. New
  `NATIVE_DIMENSION_EXTRACTOR_VERSION = "1.1.0"`.
- **FIXED (engine, `specialist_planning.py` + `v2_dev_runtime.py`)**: an
  unresolved `dimensions_not_comparable` question can now justify a **grounded,
  bounded, deduplicated** visual read. Previously it was classified as a
  native-only question and could never escalate, so a failed deterministic
  comparison silently produced **zero** provider work. It now requires a *located,
  non-quarantined* measurement (a quarantined/combined token alone authorizes
  nothing), carries a page-scoped non-null `subject_key` so its follow-up region
  identity cannot collide with the other subject-less native questions on the same
  page, and escalates to a genuinely localized crop only when the ambiguous
  annotations form one tight cluster (otherwise the existing bounded
  whole-page-overview regime is used, still subject to `allow_whole_page` and the
  live authorization). The crop's recorded `reason` names the dimension origin,
  not `low_trust_observation`. Replay reuses the durably committed request, so no
  duplicate paid dispatch occurs.
- **UNCHANGED (deliberate, `v2_question_coverage.py`)**: `dimensions_not_comparable`
  is *not* closed by a broad visual-read match. An independent review confirmed
  that a page-scoped `visual_observation` requirement would let an unrelated
  trusted page read silently resolve the dimension question (false completeness),
  so it remains a mandatory native-annotation question with an explicit,
  origin-specific reason. The visual read informs the review (candidates/findings);
  only corrected/extended native dimension evidence closes the question.
- **CHANGED (engine, `v2_dev_runtime.py`)** `dev_plan_digest` now also covers the
  deterministic native evidence base (`NATIVE_DIMENSION_EXTRACTOR_VERSION`,
  `NATIVE_EVIDENCE_ADAPTER_VERSION`) and `V2_DEV_PLAN_IDENTITY_VERSION` is
  `1.1.0`, so an interrupted run planned on the older evidence fails a resume
  closed. `SKILL_DIMENSION_CONSISTENCY_VERSION` is deliberately left at `1.0.0`:
  the skill's analysis contract is unchanged and `bim_engine/constants.py` is under
  the frozen Phase 5H integrity guard (`test_phase5i_frozen_artifacts.py`); the
  evidence-base version in the plan identity is the operative guard.
- **FIXED (engine, `native_evidence.py` + `drawing_model.py`)** the canonical
  native-text projection budget is now **sheet-size aware**
  (`native_span_budget`): a fixed 500-span cap silently truncated two dense A1
  sheets. The budget scales with the sheet's own area relative to an A3 reference,
  is never reduced below the configured bound, and is capped at 8×, so it stays
  bounded. `NATIVE_EVIDENCE_ADAPTER_VERSION` is now `1.1.0`.
- **TESTS** new `bim_review_engine/tests/test_v2_real_drawing_coverage_fixes.py`
  (5) pins the frame-band/marker axis exclusion (with a control), the sheet-size
  budget, and the grounded dimension escalation. Full engine suite: 1623 passed,
  6 skipped.

## Unreleased — DEV real-project V2 trial path (offline implementation + tests; no provider call)

Adds the **one** remaining change needed for a small, explicitly authorized
real-document trial in the normal DEV desktop workflow: a content-bound live
consent may now bind the exact **engine data directory** it authorizes, so the
normal DEV application data root works **without a disposable app-root override**.
**No live provider call was made; no installer was built/launched; no real client
data was accessed; V2 remains DEV-only; the release 0.6.12 application is
unchanged.** See
[`PHASE16_DEV_REAL_PROJECT_TRIAL_REPORT.md`](PHASE16_DEV_REAL_PROJECT_TRIAL_REPORT.md).

- **ADDED (engine)** `v2_dev_runtime.authorize_live_data_dir(data_dir,
  live_authorization)`: admits a run data directory that is either inside an
  authorized synthetic root (unchanged) **or** the exact data root a valid,
  content-bound live authorization binds **and which lies inside the DEV
  application data root** (`%LOCALAPPDATA%\Teikningayfirferd-DEV`). The trial branch
  requires a real authorization object, so the offline fixture/mock path stays
  synthetic-only, and it refuses the installed release and portable production roots
  in all cases. The DEV qualification root is the only non-synthetic root a trial
  may use — a bound root anywhere else is refused.
- **CHANGED (engine)** `v2_dev_runtime._authorize_run_targets` selects the check by
  the *presence of a live authorization*: with one, the bound DEV root is admitted;
  without one, both run targets must be synthetic.
- **ADDED (engine)** `V2LiveConsent.data_root` + `permits_data_dir` and `data_root`
  parsing/validation in `v2_live_consent.load_live_consent` (absolute path or
  null; empty = synthetic-only). `to_provenance` records only a boolean
  `trial_data_root`, never the local path.
- **CHANGED (bridge)** `bim_bridge._run_v2_analysis` parses the consent before the
  data-directory authorization and routes it through `authorize_live_data_dir` when
  a consent is present, else `authorize_synthetic_data_dir` (offline fixtures stay
  synthetic-only).
- **CHANGED (shell)** `v2_consent.rs`: `V2LiveAuthorization` carries a
  `data_root` (serde-defaulted for legacy files); `state()` treats a record with no
  bound root as not-yet-granted. `set_v2_live_authorization` binds
  `project.engine_data_dir` and refuses a project whose data lives in a foreign
  distribution root; `consent_document` carries the bound root.
- **CHANGED (GUI)** the report scope is made explicit: the results view states how
  many **unreviewed** AI candidates the current scope excludes, so an unreviewed
  interpreted finding can never silently disappear merely because the
  confirmed-only default scope was selected. Report scope semantics are unchanged.
- **TESTS** `tests/test_v2_real_project_trial.py` (15): the bound-root parse/refuse
  matrix and the full bridge route (real child process, declared-live offline
  provider) proving the DEV root is admitted with a bound consent, the GRID A-B
  conflict surfaces and the B-C control yields none, the release root and a
  mismatched/unbound root are refused, an offline fixture stays synthetic-only, and
  a historical V1 run is not resumed as V2. Rust: legacy-record and unbound-root
  consent tests plus the shell binding test. Frontend: the report-scope
  explicitness contract.

## Unreleased — live V2 DeepSeek provider mode in the normal desktop workflow (offline implementation + tests; no provider call)

Adds the **one** missing connection between the accepted GUI V2 workflow and the
existing Gate B live DeepSeek provider integration: an explicit, content-bound
operator consent that lets the *same* `start_analysis` → Rust job → bridge → V2
orchestrator route use the live provider for a selected project. **No live
provider call was made; no installer was built/launched; no real client data was
accessed; V2 remains DEV-only; the six-request experimental ceiling is not carried
into ordinary project analysis.** See
[`PHASE15_LIVE_V2_DESKTOP_INTEGRATION_REPORT.md`](PHASE15_LIVE_V2_DESKTOP_INTEGRATION_REPORT.md).

- **ADDED (engine)** `bim_engine/v2_live_consent.py`: a versioned,
  content-bound consent document (`BIM_V2_LIVE_CONSENT`) and
  `V2LiveConsent`/`V2LiveScope`. It implements the *existing* provider-boundary
  contract (`permits_provider`/`permits_content`/`localized_escalation`/
  `max_requests`) plus a source-set binding (`permits_sources`). `max_requests`
  defaults to **`None` = no arbitrary project cap**; a positive integer is an
  optional explicit ceiling. The credential is read at call time from
  `DEEPSEEK_API_KEY` (the shell's existing secure credential), never printed or
  stored. No second provider stack or scheduler was added.
- **CHANGED (engine)** `v2_provider_integration.dispatch_provider_requests`
  accepts `max_requests is None` (unbounded) while retaining the finite
  `MAX_CONTENT_ATTEMPTS` budget, request/content deduplication, canonical/durable
  reuse and cooperative cancellation.
- **CHANGED (engine)** `v2_dev_runtime._run_pass` verifies a live authorization
  either against the internal content fingerprint (Gate B pilot) **or** against
  the run's exact source-file SHA-256 set (the desktop consent), before any render
  or dispatch. `V2DevReport` now reports measured `provider_usage` (tokens/images,
  external requests, reuse) and a conservative `estimated_cost_usd` (peak,
  cache-miss upper bound; reported, never enforced).
- **CHANGED (engine)** `v2_analysis_mode` + `review_contract`: durable
  `provider_authorization` provenance on the run's append-only analysis-mode
  record, surfaced in the review contract (`analysis_mode.v2.provider_authorization`,
  `provider_usage`, `estimated_cost_usd`) with an explicit live-transmission note.
- **CHANGED (bridge)** `bim_bridge._run_v2_analysis`: a live consent builds the
  shipped DeepSeek provider (or a DEV-only `--live-provider module:attr` test seam)
  and passes `live_authorization`/`dispatch_vision_config` through the existing V2
  runtime. A live consent and an offline fixture are **mutually exclusive** (no
  silent fallback); a declared-but-invalid consent fails closed. A declared
  positive ceiling is enforced **cumulatively over the run** (both passes).
- **CHANGED (shell)** `desktop/src-tauri/src/v2_consent.rs` (new):
  `V2ConsentStore`, `V2LiveScope`, `V2ConsentState` and the engine consent
  document. New DEV-only commands `v2_live_authorization` (read state) and
  `set_v2_live_authorization` (grant/revoke, content-bound). `start_analysis`
  requires a recorded, content-bound consent **and** a credential for a live V2
  run; an API key alone is never authorization. The consent travels in the child
  *environment* (`with_v2_live_consent`), never argv.
- **CHANGED (GUI)** the DEV V2 start card gains an explicit live-consent block
  that names the transmitted material (whole-page overview and/or bounded
  localized crops of the approved pages), the DeepSeek provider, and that the
  original PDFs and project database stay local. Live is default-off.
- **TESTS** `tests/test_v2_live_desktop.py` (27): consent validation/expiry/scope;
  source-binding enforced at the provider boundary; the full desktop route
  (real bridge child process) with a live-shaped, network-free provider surfaces
  the GRID A-B `interpreted` discrepancy and the GRID B-C non-finding; no-consent,
  wrong-source and fixture+consent combinations fail closed; the ceiling is
  cumulative; replay re-dispatches nothing; V1 and no-DEV-gate routes are
  unchanged; the credential never appears in stdout/stderr. A **mocked live
  dispatch is not a live-provider verification.**
- **DOCS** `ARCHITECTURE.md` §17, `TESTING.md`, `SECURITY.md`.

## Unreleased — GUI V2 acceptance blockers: genuine relationship evidence + honest completion (offline; no provider call)

Fixes the two blockers the first installed DEV GUI acceptance exposed: (1) the
normal `index` stage rebuilt the relationship graph and dropped a native/raster
edge that had been *injected* by a test helper, so no dimension comparison ran;
(2) with zero candidate pairs the run still reported `engineering_complete=true`.
**No installer was built or launched; no live provider call was made; V2 remains
off by default; no installed/SLN21/DEMO21 or real client data was touched.**
See [`PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md`](PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md).

- **ADDED (fixture)** `tests/_v2_gui_acceptance_fixture.py`: a synthetic
  native/raster pair joined by a **genuine printed reference** — the native sheet
  prints a real callout to the raster sheet's drawing number, and the raster file
  is named with that number so the engine resolves it. The relationship is
  discovered by the production resolver (`reconcile`) and survives a re-`index`;
  no edge is injected. The accepted Gate B fixture (`tests/_v2_realistic_fixture.py`)
  is unchanged.
- **CHANGED (honest completeness, engine)** a new mandatory question origin
  `required_comparison_not_performed`
  (`v2_engineering_policy.COMPARISON_NOT_PERFORMED_ORIGIN`, emitted by
  `specialist_planning._required_comparison_questions`) keeps the review
  incomplete when an alternative-read page's comparison-ready, element-bound
  visual reading has no resolved relationship to a counterpart drawing. Narrow by
  design: natively-readable independent drawings and non-element-bound readings
  are unaffected; a resolved relationship edge (never a further read) closes it.
- **CHANGED (report)** `report_pdf.py` copies the contract's `analysis_mode`
  projection into the report model and adds an explicit Icelandic
  incomplete-review caveat when a V2 run is not `engineering_complete`.
- **TESTS** `tests/test_v2_gui_acceptance.py` (8) drives the real bridge child
  process through the `index` → `detect` → V2 `visual` sequence: the genuine
  relationship survives re-indexing and `candidate_pairs()` is non-empty; GRID
  A-B `9400/9700` yields exactly one `interpreted` finding; the GRID B-C
  `5000/5000` control is admitted/compared and yields no finding; replay inserts
  nothing and re-dispatches nothing; the empty-candidate-pair scenario (the
  original failure) is reported incomplete and observable through the contract
  and the report; and independent native drawings are **not** flagged incomplete.

## Unreleased — DEV-only structured offline provider-response fixture for the normal V2 route (no provider call)

Lets the **normal** V2 desktop analysis route (`start_analysis` → `jobs.rs` →
`bim_bridge.py pipeline --step visual --analysis-mode v2_engineering`) consume
explicitly supplied synthetic provider responses, so a synthetic GUI run can
produce and persist the interpreted `GRID A-B` finding end-to-end. **No installer
was built or launched; no live provider call was made; V2 remains off by default
and is not enabled in the installed 0.6.12 application; no installed/SLN21/DEMO21
or real client data was touched.**
See [`PHASE13_OFFLINE_V2_FIXTURE_REPORT.md`](PHASE13_OFFLINE_V2_FIXTURE_REPORT.md).

- **ADDED (engine)** `bim_engine/v2_offline_fixture.py`: a versioned structured
  JSON fixture (`responses` keyed by the shipped scripted-provider identity),
  DEV-gated, confined to an authorized synthetic root (real-path resolved), checked
  against the provider-response schema, and **bound to the run's `page_uids` +
  source SHA-256 set**; `load_offline_fixture` / `verify_offline_fixture` /
  `page_source_identities`. `v2_dev_runtime` gains a public
  `authorize_synthetic_path` (shared containment; `authorize_synthetic_data_dir`
  now delegates, behaviour-preserving).
- **ADDED (bridge)** `bim_bridge.py pipeline --step visual --offline-responses
  <file>` (V2 mode only), mutually exclusive with the Python-only
  `--offline-responder`; absent/malformed/out-of-root/mis-bound fixtures fail
  closed (`v2_dev_refused`) and dispatch nothing.
- **ADDED (shell)** `JobOptions.offline_responses` forwarded only for the V2 visual
  step; `start_analysis` derives it from the process-scoped
  `BIM_V2_OFFLINE_RESPONSES` variable only (never a frontend/UI field). The shell
  never forwards `--offline-responder`, so no arbitrary `module:attr` import is
  exposed to the application.
- **ADDED (honest provenance)** the run records `provider_fixture`; the review
  contract exposes it durably (a later fixture-less replay cannot wash it away) and
  adds a synthetic-fixture note; the results view shows a DEV/gervigögn callout.
- **ADDED (tooling)** `tools/v2_offline_fixture.py` writes the fixture for a
  synthetic project (A-B discrepancy or B-C control), offline.
- **TESTS** `tests/test_v2_offline_fixture.py` (16) drives the real bridge child
  process: the A-B finding persists, the B-C control is compared and produces no
  finding, replay inserts nothing, and missing/malformed/out-of-root/mis-bound/
  double-fixture inputs fail closed; `V1` forwards nothing. Rust unit tests cover
  the visual/V2-only flag forwarding and the process-scoped helper.

## Unreleased — Opt-in V2 engineering analysis mode in the normal desktop workflow (off by default; no provider call)

Connects the corrected V2 engineering layer to the **normal** `start_analysis` →
`jobs.rs` → bridge `pipeline` → engine workflow as an explicit, DEV-only, opt-in
*analysis mode*, and persists its findings into the existing contract. **No live
provider call was made; V2 remains off by default and is not enabled in the
installed 0.6.12 application; no client/installed/SLN21/DEMO21 data was touched.**
See [`PHASE12_V2_DESKTOP_INTEGRATION_REPORT.md`](PHASE12_V2_DESKTOP_INTEGRATION_REPORT.md).

- **ADDED (durable analysis mode)** `bim_engine/v2_analysis_mode.py`: the mode is
  recorded append-only (`run_events` kind `analysis_mode_selected`) with the exact
  V2 pipeline version set. A run with no record is V1; `select_analysis_mode`
  fails closed — a run may never silently change mode and a resume of a V1 run may
  not become V2.
- **ADDED (findings integration)** `bim_engine/v2_finding_materialization.py`
  routes the V2 synthesis candidates into the **existing** `visual_findings`
  table (idempotent by candidate fingerprint), so the review contract, results
  view and report display them with their comparison payload and evidence
  authority — no second evidence model, no promotion of a candidate.
- **ADDED (workflow wiring)** `StartAnalysisReq.analysis_mode` → `JobOptions` →
  bridge `pipeline --step visual --analysis-mode`; `jobs.rs` forwards the mode on
  the visual step only, lifts a partial V2 envelope to `visual_incomplete`, and
  the UI shows a DEV-gated experimental V2 mode option (hidden unless
  `BIM_V2_DEV=1`). `bim_bridge.py` runs `_run_v2_analysis` (two passes: overview
  + evidence-driven localized escalation) with an optional DEV-only offline
  responder fixture (`module:attr`); its absence means no dispatch.
- **ADDED (fail-closed gates)** the V2 mode requires the explicit selection, the
  DEV flag (checked in the shell *and* the engine) and an authorized synthetic
  root; the shell injects no credential for it; a live provider is never built.
- **ADDED (contract + UI)** the review contract (`CONTRACT_VERSION` **1.3.0**)
  carries the run's `analysis_mode` projection (mode, pipeline versions and — for
  V2 — `engineering_complete`/`partial_coverage`/unresolved counts/open
  questions). The results view shows a partial-coverage warning for a V2 run.
- **TESTS** `tests/test_v2_desktop_integration.py` (8): the bridge contract is
  driven as a real child process against a synthetic project, pinning the V1
  default, the DEV/synthetic-root fail-closed gates, the corrected GRID A-B
  *interpreted* finding persisted into `visual_findings`, the GRID B-C matching
  control (admitted, no finding), replay without duplicate findings or dispatch,
  and no live dispatch without a responder. Rust: `normalize_analysis_mode` and
  the mode forwarding/partial-envelope classification. Layout contract 32 → **39**
  checks. Full engine suite **1549 passed, 6 skipped**; Rust **128 passed**;
  typecheck clean; packaging suites pass.
- **LIMITATION (recorded).** No live-provider verification and no GUI launch were
  performed; the mode is proven offline only and is not enabled in the installed
  application.
- **Review corrections (adversarial review).** Fixed: (1) the V2 bridge ran the
  overview pass twice when the localized escalation was not requested
  (`escalations = (False, True) if localized else (False,)`); (2) the default V1
  run forwarded `--analysis-mode v1` on every `heild` start — the shell now maps
  the default to `None` (`forwarding_analysis_mode`), keeping the shipped V1
  invocation flag-free; (3) the DEV V2 UI toggle could launch a `heild` V2 run
  while a deterministic level was displayed — the mode is now bound to the
  `heild` level and cleared when another level is chosen; (4) the finding
  materializer's duplicated `_ensure_visual_run` set a divergent `skills_enabled`
  — it now delegates to the evidence materializer (one authoritative metadata
  set). Also: removed a redundant `run_events` scan in the analysis-mode
  projection/selection, removed unused test imports, and added regression tests
  (bridge single-pass, materialized-run metadata consistency, shell→job-arguments
  chain bound to the call site, Rust/Python alias parity). Layout contract 37 →
  **39** checks.

## Unreleased — Gate B authorization package, corrected (preparation only; no provider call; V2 off)

Offline preparation of the content-bound authorization package for the Gate B live
synthetic DeepSeek requalification of the GRID A-B relationship correction. **No
live provider call was made; V2 remains off by default; no fixture, model, prompt or
schema was changed; no client/installed/SLN21/DEMO21 data was touched.** See
[`GATE_B_AUTHORIZATION_PACKAGE.md`](GATE_B_AUTHORIZATION_PACKAGE.md).
Verdict: **GATE B AUTHORIZATION PACKAGE READY — NO CALLS DISPATCHED**. The two
preflight blockers are corrected:

- **Request ceiling corrected to the real plan.** The draft four-call ceiling
  covered only the GRID A-B positive path; the declared GRID B-C matching control
  needs a third content identity, so the engine-consistent bound is **six**
  (3 identities × `MAX_CONTENT_ATTEMPTS` 2), matching the sibling
  `phase9-binding` manifest for the same fixture. The draft manifest now declares
  `max_provider_calls: 6` as a **ceiling, not a target**, and separates proposed
  maximum calls / actually dispatched / reused / failed / token usage / cost
  estimate / enforced limits. Authorization state remains `NONE`.
- **Persistent synthetic preparation added.** `bim_review_engine/tools/v2_gateb_prepare.py`
  builds the accepted synthetic pair through the production extract → index path
  and **preserves** the project in an authorized synthetic root (fail-closed:
  default-deny roots, protected-root and directory-link refusal, nonempty-destination
  refusal unless the same hash-verified identity with `--reuse`; `--reuse` re-authorizes
  and opens the manifest's database strictly read-only and re-verifies its persisted
  hash), recording the exact source hashes, content identity, project/database path
  and planned acquisition coordinates. `bim_review_engine/tools/v2_live_pilot_run.py`
  gains a provider-free `open_run` seam (same DEV gate + synthetic-root
  authorization) reused by preparation and preflight; the live `run` path is
  behaviourally unchanged.
- **Tests.** `tests/test_gateb_preparation.py` (21 tests): persistent preparation and
  identity binding, protected-root/directory-link refusal, persisted database-hash
  integrity, duplicate/nonempty destination behaviour (including a manifest pointing
  outside the authorized root and a tampered database hash; byte-identical reuse),
  runner compatibility, three-content planning and the six-attempt bound,
  matching-control inclusion, zero provider dispatch during preflight, budget
  exhaustion failing closed, cancellation and replay. Full engine suite
  **1538 passed, 6 skipped** (baseline 1518+6, +20 new).
- **LIMITATION (recorded, not fixed).** No held-out geometry variant exists; Gate B
  uses the accepted fixture coordinates and does not establish generalization.

The corrected persistent project is prepared locally at
`%TEMP%\kilo\gate-b-synthetic\gate-b` (disposable synthetic state; **not committed**).

## Unreleased — 116-document readiness: offline rehearsal + document inventory (no provider call; V2 off)

Offline engineering work toward a safe, finite 116-document review. No live
provider call was made; no installer was built; V2 remains off by default; no
installed data or historical project was touched. See
[`PHASE11_116_READINESS_REPORT.md`](PHASE11_116_READINESS_REPORT.md).

- **ADDED (offline 116-document rehearsal)** `bim_review_engine/tools/phase116_rehearsal.py`
  + `tests/test_phase116_rehearsal.py`: 116 distinct synthetic engineering PDFs
  (native plans/sections, raster-only scans, unreadable/ambiguous/rotated sheets)
  driven through the real `ProcessingController`/`IndexingController`,
  `DetectionController`, the shipped V1 engineering-skills stage and the V2
  specialist/orchestrator layer (synthetic-only DEV runtime; deterministic mock
  provider). Ground truth is scored, never injected into the validator/adapter/
  matcher. Artifact: `snapshots/phase11-116/phase11-116-rehearsal.json`
  (`synthetic: true`). Measured: V1 native recall 20/28, FP 0; V2 recall 28/28,
  FP 0; the 8 raster-only conflicts recovered entirely by source-grounded span
  **reconstruction** (`binding_reconstructed = 8`); live requests 0.
- **ADDED (document inventory in the review contract + UI)** `review_contract._inventory`
  projects `run_files`/`run_pages`/`drawing_identities` into a read-only inventory
  (per-file status, native identifier, per-page states, processed/incomplete/
  failed/alternative-required counts, and a `needs_alternative` flag for a
  no-native-text sheet). `CONTRACT_VERSION` **1.1.0 → 1.2.0**. The desktop results
  view renders it (`nidurstodur.ts`), so a reviewer can see every registered
  drawing and its state. No Rust change (the whole contract is piped through
  `read_review_contract` unchanged).
- **TESTS** `tests/test_review_inventory.py` (3) and 9 rehearsal tests; desktop
  layout contract extended to 32 checks.
- **FIXED (from independent review)** the rehearsal applies a fail-closed
  production-root guard before its first write; its raster reads use the live
  `GRID 1 - B` mis-declaration so reconstruction is genuinely exercised; cancel is
  proven by telemetry calls and a genuine mid-flight cancel probe; source-file
  distinctness (116 unique SHA-256) is asserted; the inventory distinguishes a
  no-native-text sheet and a deterministic identity pick is used.

## Unreleased — Source-grounded engineering relationship reconciliation (offline; V2 remains off; no provider call)

Corrects the one remaining engineering limitation recorded by the last completed
live DeepSeek V4.1 Flash qualification (revision `0143be9`; diagnostic artifact
`%TEMP%\kilo\v2schema-requal\`). No live provider call was made; V2 remains off by
default; no installed data, installer or build infrastructure was touched.

- **PROVEN (the live failure).** In the localized GRID A-B crop the model read the
  raster value `9700` correctly and located both bounding axis labels `A` and `B`
  with accurate coordinates — but declared the measured element as `GRID 1 - B`,
  mixing the unrelated section-marker numeral `1` visible in the same crop with
  axis `A`. The mixed declaration is not a recognised grid span, so the E-1 adapter
  refused it (`element_not_a_grid_span`) and the planted native `9400` vs raster
  `9700` discrepancy was never compared (TP=0, FP=0, FN=1).
- **FIXED (source-grounded reconstruction)** `bim_engine/v2_element_binding.py`
  (`ELEMENT_BINDING_VERSION` **1.1.0**): `grid_span_declaration_state` classifies
  the model's element field (`recognised` / `inconsistent` / `absent` /
  `not_a_grid_span`) and `reconstruct_span_binding` derives the measured span from
  the located grid-axis labels of the same acquisition **alone**. A declaration is
  `inconsistent` only when it names **two valid axis tokens** (a single letter
  `A`..`H` or numeral `1`..`9`) that are mixed or repeated — a beam/detail
  identifier (`B-12`, `AB-CD`) is `not_a_grid_span` and is never re-read as a grid
  span. Reconstruction requires the value to be printed **clear of** (not inside)
  one grid band and within a bounded perpendicular offset of it, bracketed by the
  **immediate** same-family neighbours, with exactly one candidate span across both
  axis families (repeated bubble rows for the same span are not ambiguous; two
  distinct spans are refused). Every decision now carries a `basis`
  (`declared_verified` | `reconstructed`).
- **FIXED (observability honesty)** `skill_dimension._to_structured` no longer
  labels a model-localized (including reconstructed) reading with the strongest
  `evidence_verified` level — it is `evidence_localized` — so the embedded
  structured observation matches the finding-level `interpreted` authority.
- **FIXED (adapter)** `bim_engine/skill_dimension.py` (`DIMENSION_ADAPTER_VERSION`
  **1.2.0`): a recognised declaration is verified as before; an absent or
  grid-shaped-but-**inconsistent** declaration is reconstructed from the located
  geometry; a recognised-but-*wrong* declaration still fails closed
  (`binding_not_supported`), a non-grid label is never reconstructed, and a
  `target_identifier` is never read as the measured element. A reconstructed
  binding stays an AI-supported candidate (`basis=model_localized_crop`) — never a
  verified fact.
- **FIXED (observability)** `bim_engine/v2_pipeline_diagnostics.py`
  (`PIPELINE_DIAGNOSTICS_VERSION` **2.2.0`): the binding record carries the `basis`
  and a new `binding_reconstructed` count distinguishes a reconstructed admission
  from a declared+verified one.
- **FIXED (contract, no frozen-file edit)** `V2_REGION_READ_PROMPT_VERSION`
  **3.4.0** and `V2_RESPONSE_SCHEMA_VERSION` **1.1.0** state the same-family axis
  rule explicitly (a span is bounded by two labels of the *same* family; never mix
  a letter with a numeral; prefer a null element over a mixed span) so the live
  `GRID 1 - B` shape is discouraged at the contract level. Both the prompt version
  and the rendered-schema digest remain part of the request/content identities.
- **TESTS** `tests/test_v2_relationship_reconciliation.py` (21 tests): the offline
  reproduction of the live `GRID 1 - B` shape end-to-end (overview → escalation →
  crop → parser → validator → materializer → adapter → binding verifier →
  `dimension_consistency` → interpreted finding), a deterministic synthetic
  negative-control harness that reports true positives, false positives, false
  negatives and unresolved relationships **separately** (FP=0, FN=0), the
  declared-vs-reconstructed distinction, the `target_identifier` and non-grid
  refusals, and a provider-disabled replay with zero dispatch.
- **MANIFEST** `snapshots/phase9-relationship/deepseek-requalification-manifest.json`
  (PROPOSED, built by `tools/v2_relationship_manifest.py`; authorizes nothing). The
  earlier Phase 9 / corrective / binding / schema-escalation manifests were
  regenerated for the bumped versions; their allowances remain CLOSED.
- **DOCS** `ARCHITECTURE_V2.md` (§M.11), `TESTING.md`.

## Unreleased — Same-machine installation safety: DEV executable/process identity and runtime guard order (offline; no installer built or installed)

Packaging-identity and startup-ordering hardening only: no engine behaviour,
model integration, analysis skill or data change; no installer was built,
installed or published. The historical DEV qualification installer
(`dist\qualification\20261015-223b0a0-dev\`) and the release identity are
unchanged.

- **WHY (NSIS process-name collision).** The isolated DEV installer and
  uninstaller matched a running application by executable name only
  (`nsis_tauri_utils::FindProcessCurrentUser` / `KillProcessCurrentUser
  "${MAINBINARYNAME}.exe"`, from the Tauri NSIS template) — independently of the
  distinct uninstall registry key. Because the DEV build reused the release
  executable name `Teikningayfirferd.exe`, installing or uninstalling DEV would
  detect the running release application and prompt to close it (interactive) or
  **force-terminate** it (silent/passive), and vice versa. This was a genuine
  same-machine safety defect, not merely a misleading running-process check.
- **FIXED (executable/process identity)** the isolated DEV application now builds
  its own executable: `mainBinaryName = "TeikningayfirferdDEV"` in
  `desktop/src-tauri/tauri.qualification.conf.json` (selected only by the
  qualification channel). The NSIS `MAINBINARYNAME`, the produced `.exe`, the
  shortcut target and the uninstaller's `CheckIfAppIsRunning` all follow it, so
  the DEV installer/uninstaller only ever match the DEV process. The release
  binary name, product name, identifier, install directory, uninstall key,
  start-menu folder and installer behaviour are unchanged.
- **ADDED (offline identity assertion)** `Assert-InstallationIsolation` now also
  fails closed unless the DEV config sets its own `mainBinaryName`, that name is
  a safe single file-name token, and it differs (case-insensitively) from the
  release executable name; `Get-EffectiveMainBinaryName` resolves the effective
  per-channel executable name from the real merged configuration. The
  `build_release.ps1` script verifies the channel's produced executable (instead
  of a hard-coded release name) and records `installation.main_binary_name` in
  the validate-only plan and the manifest.
- **FIXED (runtime guard order)** `desktop/src-tauri/src/lib.rs` now validates
  the compiled-in distribution against the packaged application identifier at the
  very start of `run()`, before the Tauri builder and before any WebView2/WebView runtime or
  filesystem initialization, rather than inside the Tauri `setup` hook (which
  runs only after `tauri::Builder::build`/`run` has created the webview runtime).
  The check reads the identifier from the compile-time generated context — the
  same value `app.config()` returns — so the decision is identical, only earlier.
  The fail-closed behaviour and the distinct release/DEV identifiers are
  preserved.
- **TESTS** new offline scenarios in `desktop/packaging/qualification.tests.ps1`:
  the DEV and release executable/process identities are distinct
  (case-insensitively); a running release process is not matched by the DEV key
  and vice versa (name equality modelled — no process is launched or terminated);
  a missing, colliding, case-colliding or path-bearing DEV `mainBinaryName` fails
  closed; the release executable identity is unchanged; the generated NSIS files
  confirm the check keys on `MAINBINARYNAME.exe`; and a static source check that
  the distribution/identifier guard precedes the Tauri builder and the WebView2
  check in `run()`. All offline; no build, no install, no process termination.
- **DOCS** `BUILD.md` ("Side-by-side DEV qualification installation", manifest
  fields), `ARCHITECTURE.md`, `SECURITY.md`, `TESTING.md`.

## Unreleased — Isolated DEV side-by-side qualification installation (offline; no installer built or installed)

Installation isolation, runtime data isolation and a schema-compatibility guard
only: no engine behaviour, model integration, analysis skill or engineering
change; no installer was built, installed or published; the release identity and
the ordinary release build are unchanged.

- **WHY.** The first qualification-channel installer (`qual-2026-10-15-4b46e69`)
  was a correct packaging artifact but **unsafe to install**: it shared the
  release application's Tauri identity, product name, publisher/NSIS identity,
  installation destination, Windows uninstall registration, WebView2 profile and
  data roots. Installing it would have collided with or downgraded the installed
  `0.6.12` application. Installation identity, application data and build
  identity are three distinct concerns and are now protected independently.
- **ADDED (identity)** a stable, isolated DEV qualification installation identity
  via `desktop/src-tauri/tauri.qualification.conf.json` (selected only by the
  qualification channel): product `Teikningayfirferð DEV`, identifier
  `is.bimreview.teikningar.dev`, start-menu folder `Teikningayfirferð DEV`, NSIS
  `allowDowngrades = false`, and Cargo features `["installed",
  "dev-qualification"]`. The release identity and the release installer config
  are untouched. `build_release.ps1` now selects the merged config from the
  channel plan (`$plan.TauriConfig`) and asserts
  `Assert-InstallationIsolation` offline before building.
- **ADDED (data isolation)** a third runtime distribution, `installed-dev`, in
  `desktop/src-tauri/src/paths.rs` (feature-gated by `build.rs`), whose mutable
  data root is `%LOCALAPPDATA%\Teikningayfirferd-DEV` — distinct from the
  release root, the release/DEV install directories and every WebView2 profile.
  No distribution registers or mutates another's root in place; a
  `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT` override that resolves into another
  distribution's root is refused before it is created — including a junction/
  symlink alias, a Windows case difference, a trailing dot/space or a `..`
  component — and an unresolvable override fails closed. Root selection and
  override validation are parameterized over an injectable base-directory
  environment so they are fully unit-tested hermetically (no test touches the
  real `%LOCALAPPDATA%`/`%USERPROFILE%`). The sole cross-distribution access
  remains the user-selected, copies-only `migrate_project`.
- **HARDENED (cross-distribution reads)** `list_engine_runs` now refuses a
  frontend-supplied engine data directory that resolves inside another
  distribution's application-data root (defense in depth for the import preview;
  the engine's `runs` command is read-only, but a frontend path is not a trust
  boundary).
- **ADDED (fail-closed startup guard)** `check_distribution_matches_identifier`
  refuses to start a build whose compiled-in distribution does not match the
  application identifier it was packaged with.
- **ADDED (schema guard)** fail-closed refusal of future/unsupported schema
  versions for `projects.json` (`REGISTRY_VERSION`), `settings.json`
  (`schema_version`/`SETTINGS_VERSION`, newly added and server-owned),
  `folder_authorizations.json` and `pending-deletions.json`: a newer version, or
  a present-but-malformed (non-integer) version, is never deserialized into a
  lossy view, never rewritten, and the refusal is surfaced with an explicit
  diagnostic. Older documents load unchanged.
- **TESTS** new installation-identity isolation and negative-control scenarios in
  `desktop/packaging/qualification.tests.ps1` (colliding identifier, colliding
  product name, missing `dev-qualification` feature, `allowDowngrades=true`,
  colliding start-menu folder; plus a `paths.rs` ↔ config identifier cross-check);
  new Rust unit tests for the DEV root, protected-root override refusal
  (including junction/case/trailing-dot/`..` aliases), protected legacy-import
  refusal, per-variant identifier/distribution match, the DEV engine-root arm,
  and the future- and malformed-schema guards for every store. The Rust suite is
  green both with plain `cargo test` and with `cargo test --features
  dev-qualification` (which compiles the `installed-dev` arm). All offline; no
  build, no install.
- **DOCS** `BUILD.md` ("Side-by-side DEV qualification installation", manifest
  fields), `ARCHITECTURE.md`, `SECURITY.md`, `TESTING.md`.
- **PRESERVED** `dist\qualification\qual-2026-10-15-4b46e69\` and the historical
  `0.6.13` release-style artifact, unchanged and un-tagged.

## Unreleased — Development qualification build channel (offline; no installer built)

Packaging/build-channel correction only: no engine behaviour, model integration,
analysis skill, schema or data change; no installer was built, installed or
published.

- **WHY.** The first controlled post-cleanup build produced a technically valid
  `0.6.13` NSIS installer, but its qualification **FAILED**: `build_release.ps1`
  could only produce a *unique* installer by consuming a new production-style
  semantic version and writing into the immutable release namespace
  (`dist\phase6c\release\`). There was no non-production channel.
- **ADDED** `-Channel release|qualification` (default `release`) and
  `-QualificationId`. A qualification build writes
  `dist\qualification\<id>\` (installer + `build-manifest-qual-<id>.json` +
  `SHA256SUMS.txt`), never consumes a release number, never advances the
  committed version (`-Version` is refused), and is visibly identified in its
  filename and manifest. A duplicate qualification id fails closed; ids are
  validated (no separators, traversal, whitespace, non-ASCII or reserved device
  names) before any filesystem write. Release behaviour is unchanged and
  backward compatible.
- **ADDED** `-ValidateOnly` / `-PlanPath` — resolves the source guard, toolchain
  and identity/duplicate checks and emits the plan without stamping a version or
  building.
- **ADDED** `desktop/packaging/qualification.ps1` (channel layout, id validation,
  shared manifest builder) and `desktop/packaging/toolchain.ps1` (actual
  toolchain provenance). Both channels' manifests now also carry `channel`,
  `application_version`, `build_id`, `qualification_id`, `target_arch`,
  `source_canonical`, `source_real_root`, `packaging_workflow_version`,
  `build_configuration` and `toolchain`; older readers ignore the appended keys.
- **FIXED (hardening)** `desktop/packaging/release_publish.ps1`:
  `Recover-PendingPublication` treated the on-disk journal as trusted. It now
  containment-checks the journal's artifact/manifest/staged-manifest paths against
  caller-permitted roots, requires the recorded version to match, rejects
  malformed/inconsistent records, and never deletes an orphan whose content does
  not match the recorded hash. A malformed or tampered journal can no longer
  move or delete data outside the permitted roots or destroy a real release.
- **TESTS** `desktop/packaging/qualification.tests.ps1` and
  `desktop/packaging/toolchain.tests.ps1` (new), and journal-security scenarios
  in `desktop/packaging/release_publish.tests.ps1`. All offline; no build.
- **PRESERVED** the `0.6.13` installer and manifest, unchanged and un-tagged; its
  retention/release-status decision is pending operator approval (`BUILD.md` →
  "Retained non-release artifact: 0.6.13"). No production release tag is created.
- **DOCS** `BUILD.md` ("Build channels", manifest fields, retained artifact),
  `RELEASING.md`, `GIT_WORKFLOW.md` §9, `TESTING.md` §1/§1.1/§1.2.

## Unreleased — Repository/build workspace consolidation (offline, no build)

Repository hygiene and build-path safety only: no engine behaviour, schema, data
or release-artifact changes, and no installer was built.

- **ADDED** `desktop/packaging/workspace_paths.ps1` — canonical build-workspace
  resolution and safety guards. `Assert-AuthoritativeRepoRoot` refuses a
  non-repository, a tree whose git toplevel differs from the build root, each
  stale accented sibling (`…sníða`, `…sína`, `…síða`), and — by *real, on-disk*
  path (junctions and 8.3/short-name aliases resolved, stored Unicode preserved so
  a look-alike cannot be folded away) — any source tree that is not the
  authoritative root, including a legitimate clone. A normal build therefore runs
  only from the authoritative root; the root is resolved without a hard-coded
  workstation path (`$env:BIM_AUTHORITATIVE_SOURCE`, else
  `%USERPROFILE%\Build\Formatting\<leaf>`), and a declared root or the deliberate
  `-AllowNonCanonicalSource` switch is an authorized alternate selection that is
  reported (warning) and recorded as `source_override`. The pinned leaf is
  assembled from Unicode code points so a mistyped `i`/`í` cannot pass. `Resolve-BuildWorkspace` refuses an
  empty, drive-relative, relative, UNC/device, filesystem-root or non-existent
  `USERPROFILE` and asserts ASCII-only build paths. `Assert-PathUnderRoot` fails
  closed before any recursive delete.
- **CHANGED** `build_release.ps1` — runs the source-root guard before touching
  any file (with the deliberate `-AllowNonCanonicalSource` switch for authorized
  alternate builds), derives the ASCII build workspace through the guard, wraps
  every recursive cleanup with the containment guard, and records `source_root`,
  `source_commit`, `source_dirty` and `source_override` in both release manifests.
- **ADDED** `desktop/packaging/workspace_paths.tests.ps1` — offline,
  non-destructive guard tests that also verify the pinned stale names against
  the sibling directories that really exist and prove that a non-authoritative
  (but valid) repository, including a same-named clone, is refused. It caught a
  real defect: the `…sníða` leaf had been mistyped, which would have let that
  sibling build.
- **DOCS** `BUILD.md` ("Canonical workspace layout"), `GIT_WORKFLOW.md` §1/§7,
  `RELEASING.md` manifest fields, `TESTING.md` §1.1, `AGENTS.md`.
- **NOT DONE (requires user approval)** — no directory was deleted, moved or
  renamed. The stale siblings, the `bim-*` build outputs and the historical
  backup are preserved pending an explicit decision (the cleanup approval
  inventory is delivered to the operator for approval, not applied here).

## Unreleased — Schema alignment + evidence-aware escalation (offline; V2 off by default, no live calls)

Corrects the two defects demonstrated by the context-aware live DeepSeek
requalification at revision `d2e3793`. The run read the engineering content
correctly (4/4 dimensions, 6/6 grid labels, accurate coordinates) but the
**application** could not act on it: no `GRID A-B` localization was planned and the
`9400`-vs-`9700` discrepancy was missed. No external provider call was made in this
change.

- **ROOT CAUSE (1) — schema mismatch (proven by reading the recorded live shape).**
  The V2 region-read prompt advertised the frozen shared schema
  (`visual_schema.DISCOVERY_SCHEMA_DOC`), which documents `target_identifier` and not
  `element_identifier`; the prose contract, the parser and the E-1 adapter expected
  `element_identifier`. The model followed the advertised schema and put the grid
  span in `target_identifier`, so the adapter saw no element
  (`element_not_a_grid_span`).
- **ROOT CAUSE (2) — escalation suppressed by a narrow validation-status gate.**
  `unverified_target_reference` is not in `VALID_UNTRUSTED`, so
  `drawing_model.derive_questions` routed the overview `GRID A-B` reading to the
  *advisory* origin `model_requested_followup`; `v2_dev_runtime._escalation_descriptors`
  accepts only `low_trust_observation`, so no localized crop was planned. The
  unrelated `2600` detail (classified `overview_only_small_text`, i.e. untrusted) was
  the only region escalated.
- **ADDED (versioned response-schema extension).**
  `bim_engine/v2_response_schema.py` (`V2_RESPONSE_SCHEMA_VERSION = "1.0.0"`): a
  strict, versioned superset of the frozen schema that documents the
  `element_identifier` / `property` / `unit` / coordinate fields the pipeline
  consumes, and keeps `target_identifier` as the distinct cross-reference field. The
  frozen Phase 5H artifacts (`visual_schema.py`, `constants.py`) are **not** modified
  (`test_phase5i_frozen_artifacts.py` still passes).
- **CHANGED (prompt contract).** `V2_REGION_READ_PROMPT_VERSION = "3.3.0"`: the
  region read now renders the versioned schema extension, distinguishes
  `element_identifier` from `target_identifier`, and no longer contains the fixture's
  `GRID A-B` example. The schema version is part of the provider **request** and
  **content-reuse** identities (`v2_provider_boundary._request_fingerprint`,
  `v2_provider_integration._content_key`), so no result produced under the old
  contract can be reused.
  The rendered schema's own digest (`v2_response_schema.schema_digest()`) is
  also part of both identities, so editing a field description without bumping
  the version cannot silently reuse a stale result. The binding fields are
  described for the `dimension` observation the E-1 adapter admits; the prompt
  no longer mentions `elevation_marker`/`top_level` semantics the adapter does
  not implement.
- **DECISION (no `target_identifier` -> element mapping).** An independent
  adversarial review proved that a narrow "typed mapping" from a grid-span-shaped
  `target_identifier` to an element would be unreachable behind the frozen trust
  gate for the observed live value (the validator classifies such a reading
  `unverified_target_reference`), so it cannot rescue the live shape and would only
  risk conflating a cross-drawing reference with a measured element. It was removed.
  The correction is the *contract*: the model is told to use `element_identifier`,
  and the overview escalation re-reads the region under it. A model that still
  misuses `target_identifier` fails closed (the reading is refused and the question
  stays open); `DIMENSION_ADAPTER_VERSION` stays `1.1.0`.
- **CHANGED (inspection necessity separated from evidence authority).**
  `FOLLOWUP_NECESSITY_POLICY_VERSION = "5.0.0-uncertain-measurement-eligibility"`:
  an uncertain-but-**located engineering measurement** now raises an
  inspection-eligible (`low_trust_observation`) question, so a real dimension reading
  is not suppressed merely because its identifier is unverified. The predicate
  (`drawing_model.engineering_reading_requires_localized_inspection`) fires only for
  measurement-like readings with a located coordinate and **never** consults the
  model's `requires_further_inspection` flag — a flag alone cannot create a mandatory
  inspection. One crop per `(page, subject)` region remains the hard bound.
- **CHANGED (planner provenance).** `SPECIALIST_PLANNER_VERSION = "1.3.0"`:
  `_weak_reading_is_engineering_relevant` reuses the shared located-measurement
  predicate, so the two relevance checks cannot silently diverge.
- **CHANGED (observability).** `PIPELINE_DIAGNOSTICS_VERSION = "2.1.0"`: adds
  `model_value_recognized`, `target_identifier_proposed`,
  `identifier_classified_unverified`, `engineering_inspection_necessary` and
  `localized_crop_recorded` (per-observation proposal records plus an `inspection`
  summary), so a correct reading that failed to justify a crop is distinguishable
  from a model that produced nothing. `engineering_inspection_necessary` reports the
  planner's *decided* necessity (an independent-review correction), not the raw
  low-trust question origin, so it never overstates authorizable paid work (the
  eligible subjects remain visible separately).
- **TESTS.** `tests/test_v2_live_schema_escalation.py`: a failing-first reproduction of
  the recorded live shape (`target_identifier` + `unverified_target_reference`) that
  proves the corrected end-to-end path (real parser → coordinate contract → validator
  → canonical materializer → E-1 adapter → binding verifier → planner →
  `dimension_consistency` → findings), non-vacuous matching/binding-negative controls,
  a provider-disabled replay, inspection-identity accounting, prompt/schema agreement,
  and the new manifest.
- **ADDED (proposed manifest).** `tools/v2_schema_escalation_manifest.py` →
  `snapshots/phase9-schema-escalation/deepseek-requalification-manifest.json`:
  fully content-bound, measured from the corrected dry run, **PROPOSED** and
  unauthorized. It does not reuse any previous allowance.

## Unreleased — Visual-to-element binding correction (offline; V2 off by default, no live calls)

Corrects the defect demonstrated by the targeted live qualification at revision
`e663f5c`: the localized dimension **values** were read correctly (2/2) but **no
element binding** was produced (0/2), so no model-assisted discrepancy was found.
No external provider call was made.

- **ROOT CAUSE (proven by code + fixture reading).** (1) The corrective fixture
  drew isolated numbers with no grid lines, dimension lines, extension lines or
  nearby grid bubbles, so a localized crop contained only the value and DeepSeek
  correctly refused to invent an element; (2) the E-1 adapter accepted a *declared*
  `element_identifier` without checking it against source geometry — a value could
  be bound to `GRID A-B` merely because the task/model said so.
- **ADDED (realistic geometry fixture).** `tests/_v2_realistic_fixture.py`: a
  byte-deterministic plan fragment with drawn grid lines, labelled grid bubbles,
  per-span dimension lines (extension lines + arrowheads + value), a default-unit
  note, and unrelated nearby values. `native-a.pdf` (native `GRID A-B = 9400`) vs
  raster-only `scan-b.pdf` (`GRID A-B = 9700`); `GRID B-C = 5000` matching control;
  a local detail measurement and a bare marker as non-bindable labels. Ground truth
  is declared in the module and never fed to the model, request or adapter.
- **ADDED (binding verification).** `bim_engine/v2_element_binding.py`
  (`ELEMENT_BINDING_VERSION = "1.0.0"`): a model-proposed element is admitted only
  when **verified against the located grid-axis labels of the same acquisition** —
  both bounding labels located, on one grid band, and the value's source coordinate
  bracketed between them. An isolated number, a mis-bound element, labels on
  different rows, or an unbracketed value is refused with a reason (fail closed).
- **CHANGED (adapter).** `DIMENSION_ADAPTER_VERSION = "1.1.0"`; the admission now
  returns a machine-readable reason and a `dimension_admission` wrapper;
  `localized_dimension_observations` always supplies the acquisition's located
  labels (production fails closed), while a context-free low-level caller may opt
  out explicitly.
- **CHANGED (context-aware crop).** `LOCALIZED_INSPECTION_VERSION = "2.1.0"`:
  a *dimension* subject escalates with `DIMENSION_CONTEXT_PT = 150.0` so the crop
  contains the dimension geometry and its bounding bubbles; the chosen context is
  part of the request identity.
- **CHANGED (prompt contract).** `V2_REGION_READ_PROMPT_VERSION = "3.2.0"`: the
  region read instructs the model to report every visible grid-axis label as its
  own located `visible_text` observation and to bind a value only to a span whose
  two bounding labels are visible. Proven offline only; not yet followed live.
- **CHANGED (question backlog).** `V2_QUESTION_COVERAGE_VERSION = "1.1.0"` and
  `orchestration.ADVISORY_QUESTION_ORIGINS`: a `model_requested_followup` is
  **advisory** (preserved, reported separately, not a mandatory blocker). The coarse
  scope gate (`build_coverage`) excludes advisory questions from its completeness
  decision and reports `advisory_questions`, so the per-question ledger and the
  scope gate agree. Independently justified requirements (`additional_evidence_required`,
  page-readability, subject/relationship questions, unknown origins) stay mandatory.
  The Phase 9 run's eight mandatory model-requested follow-ups are correctly advisory.
- **ADDED (observability).** `bim_engine/v2_pipeline_diagnostics.py`
  (`PIPELINE_DIAGNOSTICS_VERSION = "1.0.0"`), exposed on `V2DevReport`: a
  deterministic per-stage projection (observation received → coordinate validated →
  source localized → value parsed → unit established → element binding
  established/rejected → comparison-ready admitted → finding generated → human
  verification required) with reason codes and no confidential payloads.
- **TESTS.** `tests/test_v2_visual_element_binding.py` (real end-to-end positive;
  non-vacuous matching control proven admitted+compared; isolated-number, mis-bound,
  geometrically-inconsistent and unrelated-value negatives; TP/FP/FN; fixture
  byte-reproducibility across processes; manifest currency; diagnostics). The E-1
  suite is migrated to the realistic fixture.
- **MANIFEST.** New PROPOSED, content-bound
  `snapshots/phase9-binding/deepseek-requalification-manifest.json`
  (`tools/v2_binding_manifest.py`); ceiling 6 = 3 content identities ×
  `MAX_CONTENT_ATTEMPTS`. It authorizes nothing and amends no prior manifest.
- **INDEPENDENT ADVERSARIAL REVIEW (3 reviewers, read-only) + corrections.**
  Confirmed and fixed: (geometry) the binding rule is crop-independent and the
  fixture span fits comfortably in one crop (documented bound: a span wider than
  `2 x DIMENSION_CONTEXT_PT` stays unresolved); (binding) a non-finite (NaN/inf)
  label or value coordinate could silently skip the band/bracket checks — now
  rejected (`v2_element_binding._finite`, `skill_dimension._float_or_none`); added a
  vertical-span test; (diagnostics) the per-stage counters are now derived
  independently from the admission reason, so a coordinate-less reading is not
  counted as "coordinate passed" and a non-grid element is not counted as
  "value parsed"/"unit established"; the human-verification count uses the finding
  evidence vocabulary; (question backlog) the coarse scope gate now excludes
  advisory questions and reports them separately, so the per-question ledger and
  the scope gate no longer disagree.
- **REGRESSION.** Python `1469 passed, 6 skipped`; desktop typecheck + 27/27 layout;
  Rust `104 passed, 1 ignored` (+ credential/redaction test binaries).

## Unreleased — E-1 localized-dimension bridge (offline; V2 off by default, no live calls)

Completes the one confirmed functional gap left by the Phase 9 corrective action:
the V2 `dimension_consistency` specialist now consumes correctly admitted,
source-bound **localized** (model) dimension observations. No external provider
call was made.

- **ROOT CAUSE (proven).** The specialist gathered dimensions only from
  `drawing.dimensions` (native `extract_native_dimensions`); a trusted localized
  model observation in canonical evidence was never converted into a
  `DimensionObservation`, so `compare_dimension_pairs` never saw it (the
  `dimension_consistency` evidence prerequisite also required a native dimension a
  raster-only page cannot have).
- **ADDED.** Canonical adapter
  (`skill_dimension.canonical_dimension_from_observation` /
  `localized_dimension_observations`, `DIMENSION_ADAPTER_VERSION = "1.0.0"`). It
  admits a localized reading only when it is a trusted, genuinely localized
  (`render_kind == "region"`), source-bound, in-crop, element-bound grid-span
  measurement with a valid length unit; it reuses `classify_dimension_text` and the
  shared unit normalisation (no second parser/store/comparison). Direction is
  derived deterministically from the element label (the native rule); a non-grid
  element, ambiguous text, non-length unit, out-of-crop coordinate, stale source
  fingerprint or overview acquisition is refused (fail closed).
- **WIRED.** `specialist_planning` (`SPECIALIST_PLANNER_VERSION = "1.2.0"`) routes
  and compares localized dimensions: the dimension prerequisite is a disjunction
  (`SKILL_ANY_OF_EVIDENCE_KINDS`: native dimension **or** a localized visual
  observation at `ai_supported_candidate` or better), and `build_skill_contexts` /
  `_observations_for_page` / `_all_observations` include the adapter's dimensions.
  `bim_engine/constants.py` (frozen Phase 5H artifact) is unchanged; the skill's own
  deterministic rules are unchanged (so the *planner* version carries the change).
- **FIXED (evidence authority).** A conflict resting on **any** model-localized side
  is never a `verified_fact`: `_execute_evidence_validation` now derives native
  corroboration from **both** sides (previously the source basis alone, so a native
  source + model target was wrongly promoted). `build_dimension_candidate` states
  the model component requires human verification and sets
  `comparison.evidence_authority` (`ai_supported_candidate` / `verified_native`).
- **ADDED.** `V2_REGION_READ_PROMPT_VERSION = "3.1.0"`: the localized region read
  instructs the model to report the element a dimension measures
  (`element_identifier`), its `property` and printed `unit`, and to omit the element
  rather than guess. **Proven offline only; not yet followed by real DeepSeek.**
- **TESTS.** `tests/test_v2_corrective_e1_dimension_bridge.py` (adapter admission +
  fail-closed refusals; native↔localized comparison; matching/unrelated/extra
  negative controls; same-acquisition non-independence; evidence authority
  both-sides; end-to-end two-pass runtime through the real
  parser/validator/materializer/skill; idempotent replay with no re-dispatch).
- **INDEPENDENT REVIEW (3 reviewers, read-only) + corrections.** Confirmed and
  fixed: **(adapter review, major)** the adapter omitted the shared rule-set guard
  that a bare single-digit token with no printed unit is never a dimension, so a
  nearby grid marker ("1") could have become a comparison-ready dimension — now
  refused, as are a printed/declared unit disagreement and (adapting the same
  principle) a large-magnitude value whose unit family is now probed with a small
  value rather than a round-trip of the value; **(planner review, major)** the
  dimension prerequisite's disjunction matched whichever envelope hashed first, so
  a *native-only* conflict on a page that also carried an unrelated model
  observation could be relabelled `interpreted` — `resolve_requirements` now
  prefers the declared kind order (native before model), so a native result stays
  `verified`; **(adapter review)** the source-content-fingerprint binding was
  fail-open when the caller passed no source — now a missing binding refuses; the
  adapter's ordering key was not total — now total; a structurally quarantined
  evidence level is now refused (aligns with the canonical envelope authority);
  prompt wording now explicitly permits the extra dimension-binding fields
  alongside the schema. The end-to-end negative controls and the replay guard are
  documented honestly as false-positive/anti-amplification guards (only the
  positive end-to-end test is the bridge proof).
- **RE-REVIEW (independent, fresh context) of the corrected code.** Confirmed the
  fixes above and added: the candidate's evidence class now honours the candidate's
  **own** declared model side (`comparison.model_localized_sides`) via
  `classify_candidate_evidence(..., model_involved=...)`, so a model-supported
  candidate is never `verified`/`extracted` even when a native envelope also
  satisfied the page's prerequisite (it can only downgrade, never promote); the
  adapter mirrors the native extractor's 16-character token cap (no `inf`
  dimension from a pathological token) and normalises the resolved unit before use
  (no raise on an upper-case caller-supplied default); the adapter's ordering key
  now includes element/property/direction/source so it is genuinely total.
- **LIMITATION (honest).** `SKILL_DIMENSION_CONSISTENCY_VERSION` remains `1.0.0`:
  `bim_engine/constants.py` is a frozen Phase 5H artifact (frozen-artifact guard)
  and may not be modified. The skill's *deterministic rules* are unchanged; the
  behavioural change (which evidence the specialist consumes, and the added
  candidate provenance) is versioned by `SPECIALIST_PLANNER_VERSION = "1.2.0"`
  and `DIMENSION_ADAPTER_VERSION = "1.0.0"`. A future unfreeze of `constants.py`
  should bump the skill version.
- **VERDICT: READY FOR TARGETED LIVE DEEPSEEK REQUALIFICATION.**

## Unreleased — Phase 9 live-qualification corrective action (offline; V2 off by default, no live calls)

Corrects the specific engineering/orchestration defects the authorized live
DeepSeek V4.1 Flash qualification demonstrated (23 attempts, 3/3 native
discrepancies, **0 admitted localized observations**, 7 redundant whole-page
retransmissions, follow-ups 20→41; PARTIALLY PASSED). Report:
`PHASE9_CORRECTIVE_ACTION_REPORT.md`. No external provider call was made.

- **ROOT CAUSE (proven).** Localized crops were ~121×121 px and the response
  contract never stated the image dimensions or coordinate origin/units (and
  called a bounded crop "the entire page"). The model answered in its own
  image-independent frame (observed ~512/1000 grids); the shipped validator
  correctly rejected every reading. A contract defect, not a validator/render bug.
- **FIXED.** `bim_engine/v2_localized_contract.py` (`LOCALIZED_CONTRACT_VERSION
  = "1.0.0"`): the prompt states the exact image W×H, origin/units, and an explicit
  declared **normalized `[0,1]`** coordinate space + bounding box, mapped
  deterministically to image pixels *before* the frozen validator runs. Fail-closed:
  no guessed rescale; an out-of-bounds raw pixel is never reinterpreted.
  `V2_REGION_READ_PROMPT_VERSION = "3.0.0"`.
- **FIXED (resolution).** Localized crops render at `LOCALIZED_CROP_DPI = 300`
  (~301 px, was 121); source clip unchanged; legibility record +
  `LOCALIZED_INSPECTION_VERSION = "2.0.0"` in the request identity.
- **FIXED (repeated work).** Content-level reuse (`OUTCOME_REUSED_CONTENT`): a
  different question about the same image content reuses the committed read; no
  second external call for identical pixels. Bounded `MAX_CONTENT_ATTEMPTS` stops
  re-paying for a permanently unreadable region.
- **FIXED (fan-out).** `FOLLOWUP_NECESSITY_POLICY_VERSION =
  "4.0.0-engineering-relevance"`: a weak reading authorizes a paid re-inspection
  only when it is engineering-relevant; bare grid markers stay recorded but not
  mandatory.
- **ADDED.** Model-dependent discrepancy fixture + ground truth
  (`tests/_v2_corrective_fixture.py`, `tests/test_v2_corrective_model_dependent.py`):
  native `GRID A-B = 9400` vs raster-only `GRID A-B = 9700`, matching control band
  and unrelated nearby labels; native-only cannot detect it.
- **ADDED.** New PROPOSED, content-bound requalification manifest
  (`snapshots/phase9-corrective/deepseek-requalification-manifest.json`,
  `tools/v2_corrective_manifest.py`) for a future separately authorized run; it does
  not amend the previous authorized manifest and authorizes nothing.
- **ASSESSED.** Durable findings are the intended projection design (report findings
  recomputed from canonical evidence; authoritative rows persisted by the
  production Phase 3/4 path). `test_v2_corrective_findings_durability.py` proves
  restart recoverability.
- **TESTS.** `test_v2_corrective_localized_contract.py`,
  `test_v2_corrective_fanout_and_reuse.py`, `test_v2_corrective_integrated_localized.py`,
  `test_v2_corrective_model_dependent.py`, `test_v2_corrective_findings_durability.py`.
- **INDEPENDENT REVIEW (3 reviewers, read-only) + corrections.** Fixed: normalized
  mapping now uses the **provider-delivered** frame (a downscaled render no longer
  maps twice); a refused normalized coordinate is discarded (was admitted
  coordinate-less); an explicit `pixel` space is honoured verbatim; the
  truncation/salvage path applies the contract; `LOCALIZED_CONTRACT_VERSION` is in
  the request/content identity; the content attempt ceiling sums real attempts (was
  per-row); the relevance filter no longer treats `1A`/`2x` as measurements. See
  ARCHITECTURE_V2 §M.8.
- **REMAINING GAP (honest).** The V2 `dimension_consistency` skill compares **native**
  dimensions only; a production bridge from a trusted localized observation to a
  `DimensionObservation` is **not** wired, so the model-dependent discrepancy is not
  reachable through the skill. Recorded as the manifest `prerequisites`. **Resolved
  by the E-1 localized-dimension bridge entry above.**
- **VERDICT: CORRECTIVE ACTION REQUIRES MORE WORK** (localized-dimension bridge
  pending) — **superseded by the E-1 localized-dimension bridge entry above.**

## Unreleased - Phase 9 Gate-0 remediation (offline; V2 off by default, no live calls)

Resolved the seven Gate-0 blockers that prevented the multi-scenario live DeepSeek
qualification, and corrected two defects found by independent review. Report:
`PHASE9_GATE0_REMEDIATION_REPORT.md`. No external provider call was made.

- **FIXED (G0-3).** Deterministic synthetic PDFs. `tests/_pdf_save.save_deterministic`
  (PyMuPDF `no_new_id`) removes the random trailer `/ID`; `drawing_pdf`/`blank_pdf`/
  `scanned_from`/`make_pdf` gained an opt-in `deterministic=True` (default unchanged)
  used only by the qualification collection, so unrelated accepted fixtures are
  untouched. Byte-reproducibility verified across separate processes
  (`tests/test_phase9_fixture_determinism.py`).
- **FIXED (G0-4).** Localized inspection is now reachable on the sanctioned live path:
  `LivePilotAuthorization.localized_escalation` (env `BIM_V2_LIVE_PILOT_LOCALIZED`,
  default off) is threaded by `run_live_pilot`; `run_v2_dev_analysis` enforces the
  declared regime and fails closed on a contradiction
  (`tests/test_phase9_live_localized_wiring.py`).
- **ADDED (G0-7).** One 14-sheet synthetic qualification collection with independent
  ground truth covering native conflicts, equivalent units, raster-only small
  dimensions, localized escalation, dense/rotated annotations, repeated labels,
  an unreadable sheet and a binding negative case
  (`tests/_v2_phase9_qualification.py`).
- **ADDED.** Offline end-to-end rehearsal through the sanctioned entry point with an
  instrumented mock (`tests/_v2_phase9_rehearsal.py`,
  `tools/phase9_qualification_rehearsal.py`): TP=3/FP=0/FN=0, 3 localized crops,
  0 new dispatch on a repeat, native-only pages never dispatched, no live call.
- **FIXED (review).** Experiment-wide attempt accounting: `run_live_pilot` now uses
  `V2DurableRun.provider_request_count_experiment_wide()`, so a new run id cannot
  reset the authorized ceiling (`tests/test_phase9_pilot_experiment_ceiling.py`).
- **FIXED (G0-5/G0-6).** Manifest v1.3.0 pins the exact synthetic source SHA-256 and
  content fingerprint, the wire model (`deepseek-flash`), the prompt/schema versions
  and the 30-attempt cumulative ceiling; it remains a proposal (unauthorized).

## Unreleased - Phase 9 localized visual intelligence, evidence upgrades & reliable provider reuse (offline; V2 off by default)

Corrected the two Phase 8 review limitations and added a genuinely localized
inspection regime. Report: `PHASE9_LOCALIZED_VISUAL_INTELLIGENCE_REPORT.md`;
proposed (unauthorized) live manifest: `snapshots/phase9/deepseek-qualification-manifest.json`.

- **IMPLEMENTED (A1).** Versioned observation-evidence identity in new
  `v2_evidence_identity.py`: identity is `H(claim, acquisition)` (source content,
  region/crop, image identity, task kind, provider/prompt/schema/validator
  versions), so a stronger localized read of a claim is no longer discarded by
  `INSERT OR IGNORE`, an identical acquisition stays idempotent, and a mere
  validation-status change neither forks the identity nor increases authority.
  Weaker acquisitions are superseded (never deleted), conflicts are preserved, and
  a missing/source-mismatched acquisition fails closed.
- **IMPLEMENTED (A2).** The provider request identity is bound to the *source
  content* and the requested work (region/crop, task kind, provider/model settings,
  prompt/schema/contract versions), never to mutable derived state;
  `V2_PROVIDER_BOUNDARY_VERSION` = `2.0.0`. A crash inside the canonical-
  materialization window can no longer force a duplicate paid dispatch.
- **IMPLEMENTED.** `v2_localized_inspection.py`: a genuine bounded crop (page-bound
  region identity, padded/clamped geometry, rotation-safe render through the
  shipped PyMuPDF renderer), a source-region containment check, and a whole-page
  guard. Uses the already-recognised `region` regime; **no frozen artifact changed**.
- **IMPLEMENTED.** Opt-in overview->localized escalation (`localized_escalation=True`)
  bounded to one justified crop per region; default V2 behaviour is unchanged.
- **VERIFIED (offline).** New tests: `test_phase9_evidence_identity.py`,
  `test_phase9_provider_identity.py`, `test_phase9_localized_inspection.py`,
  `test_phase9_localized_escalation.py`. Engine suite green; the Phase 5I frozen-
  artifact guard passes. No live request; installed data, SLN21 and DEMO21 untouched.
- **ADVERSARIAL REVIEW.** Three independent fresh-context reviews; confirmed
  findings fixed with regressions: escalation convergence when the crop contradicts
  the overview (region-bounded), whole-page-crop trust, rotation provenance,
  enforced source-region containment, claim identity retaining the source
  coordinate (with subject-aware question supersession), refusal of a
  `deterministic` provider identity, canonical `normalized_value` serialisation,
  and fail-closed source binding when no stored page sha exists.
- **NOT DONE (at the time).** Engineering ground-truth harness, per-question
  coverage accounting, and the live DeepSeek qualification (not authorized). V2
  remains off by default. **Superseded by the Phase 9 completion entry below** for
  the first two items; the live DeepSeek qualification remains deliberately
  unexecuted and is only *prepared* (a manifest proposal).

## Unreleased - Phase 9 completion: synthetic ground-truth harness & per-question coverage (offline; V2 off by default)

Completes the two Phase 9 gaps the localized-intelligence report recorded as
outstanding (§G ground-truth harness, §H per-question coverage). Report:
`PHASE9_COMPLETION_REPORT.md`. No live provider call; V2 remains off by default;
no installed data, installer, DEMO21 / SLN21 or Phase 10 change.

- **IMPLEMENTED (per-question coverage).** New `bim_engine/v2_question_coverage.py`:
  an explicit, fail-closed projection of every engineering question onto the
  canonical evidence that genuinely addresses it (`subject_coverage`,
  `question_coverage`, `QuestionCoverageLedger`). It distinguishes a broad
  *page-readability* requirement from a *subject-specific* question, binds a
  localized crop to its own source region (containment), and never lets a weak,
  quarantined, whole-page-overview or source-mismatched reading resolve a question.
- **IMPLEMENTED (fail-closed source binding).** `bim_engine/drawing_model.py`:
  `observation_source_bound(...)` — an observation whose acquisition was taken from
  a *different* source revision than the page's current source SHA-256 is no longer
  trusted to close a question or satisfy a requirement (a reading of an old revision
  is not evidence about the current one). `derive_questions` now also de-duplicates
  a question by identity so two acquisitions of one claim are not double-counted.
- **IMPLEMENTED (wiring).** `OrchestratorExecution.question_coverage` and
  `V2DevReport.question_coverage` expose the ledger; `engineering_complete()` now
  additionally requires the per-question ledger to be complete.
- **IMPLEMENTED (ground-truth harness).** `tools/phase9_ground_truth.py`: a
  reproducible harness that drives real synthetic PDFs through the production
  extraction/index path, the production canonical materializer, specialist
  planning, coverage, and one end-to-end DEV runtime pass with the offline
  instrumented mock. It defines ground truth before each run and measures exact
  discrepancy recall/FP/FN, source-to-element binding, unit interpretation,
  evidence authority/provenance, legitimate unresolved questions, necessary vs
  unnecessary provider inspections, localized evidence upgrades and
  duplicate-inspection suppression. Artifact:
  `snapshots/phase9/phase9-ground-truth.json`.
- **VERIFIED (offline).** New tests `test_phase9_question_coverage.py` (13) and
  `test_phase9_ground_truth.py` (10). Full engine suite: **1347 passed, 6 skipped**.
  Harness aggregate: TP=2 / FP=0 / FN=0 (recall 1.0) for natively-readable
  discrepancies, 0 provider requests on the deterministic path, 0 live calls.
- **ADVERSARIAL REVIEW.** Three independent fresh-context reviews; confirmed
  findings fixed with regressions: row-order-dependent subject resolution, the
  `complete`/`resolved_but_open` contract, a stale trusted duplicate keeping a
  resolved subject open, localized containment failing open when crop geometry is
  absent, a non-mapping acquisition crashing instead of failing closed, and a
  tautological harness duplicate-suppression metric (now a genuine crash-window
  durable reuse).
- **LIMITATIONS.** Mock accuracy does not predict DeepSeek accuracy; only
  natively-readable discrepancies are detectable by the deterministic comparison;
  the live DeepSeek qualification is prepared but not executed (not authorized).

## Unreleased - Phase 8 canonical visual-evidence integration (offline; V2 off by default)

Closed the integration gap the second live pilot exposed: validated, committed
model observations are now materialised into the canonical `visual_observations`
evidence model and consumed by the existing deterministic synthesis. Report:
`PHASE8_CANONICAL_EVIDENCE_REPORT.md`.

- **IMPLEMENTED.** `v2_evidence_materialization.materialize_provider_outcomes`
  routes committed provider observations into the shipped store with full
  provenance; idempotent on `(deterministic visual_run_id, observation_fingerprint)`.
  A model observation is never promoted above `ai_supported_candidate`; a
  quarantined short label is persisted (`unsupported`) but cannot close a question.
- **IMPLEMENTED.** The DEV runtime re-derives the deterministic synthesis over the
  enriched evidence (no provider dispatch); a trusted read completes the scanned
  page's collection scope, a quarantined short label leaves it honestly partial.
- **IMPLEMENTED.** `SKILL_ANY_OF_EVIDENCE_KINDS` lets the evidence-validation
  skill consume a `native_dimension` **or** a `visual_observation` (evidence level
  unchanged) so a raster-only page is not blocked by a native dimension it lacks.
- **IMPLEMENTED.** Durable run identity is run-scoped + source-bound; added
  `V2DurableRun.reopen_deferred`; `pilot_content_fingerprint` is now source-bound
  so derived evidence no longer invalidates content consent.
- **VERIFIED (offline).** New `tests/test_v2_phase8_canonical_materialization.py`
(16 tests) plus updated second-pass contract tests; PDF parity check strengthened
(cover excluded, coverage statement compared). No live request; installed data,
SLN21 and DEMO21 untouched.
- **ADVERSARIAL REVIEW.** An independent read-only review found nine issues; all
  were fixed or explicitly recorded: the durable identity now fails closed on an
  **incompatible planner version** (not only a changed source); the `any_of`
  alternative is **evidence-level restricted** (an `uncertain_observation` model
  reading cannot satisfy it); the report separates the pass's dispatch decision from
  the remaining necessary follow-ups; `reopen_deferred`, the level bar and the
  follow-up split are regression-tested. A second, independent re-review of the
  corrections verified them and closed seven further items (the durable identity now
  also fails closed on a **skill-version** change; the alternative's evidence-level
  bar is **per kind**, so the native-dimension bar is unchanged). See
  `PHASE8_CANONICAL_EVIDENCE_REPORT.md` §J.
- **FINAL REVIEW (independent, focused, read-only; revision 22129c5).**
  Confirmed the acceptance invariants on the production paths: engineering_complete()
  stays false while any mandatory question is open (closing a readability gap does not
  close unrelated requirements); model evidence stays quarantined/capped and page-bound;
  replay, restart, cancellation and crash-before-materialization recovery behave
  correctly (the durable reuse branch reprojects the paid result with zero new calls).
  Two non-blocking items recorded for the next phase: a latent, fail-closed
  observation-identity collision that INSERT OR IGNORE could conceal once a
  localized-crop regime re-reads the same token (§P.2#1), and a bounded
  duplicate-dispatch nuance on a crash inside the materialization window (§P.2#2).
  Engine 1281/6, Rust 107/1, desktop typecheck clean, layout 27/27. See
  PHASE8_CANONICAL_EVIDENCE_REPORT.md §P.

## Unreleased - Second V2 live DeepSeek synthetic pilot (one authorized request)

Ran the second, separately authorized live DeepSeek synthetic pilot on the
corrected region-read contract (`898e2bd`), with a one-request ceiling
(`max_retries=0`). **No source code changed** — the pilot validated existing code.
Result: the corrected evidence contract is **PROVEN** (the first pilot's
`unusable_response` did not recur), but the run is **PARTIALLY PASSED** because the
committed model observations were **not** materialised into the canonical evidence
model, so coverage did not complete. Report: `V2_LIVE_PILOT_REPORT_2.md`.

- **PROVEN.** Exactly **one** external DeepSeek request (HTTP 200,
  `finish_reason=stop`, 2556 in / 1390 out tokens, 0.001198584 USD, 5738 ms); one
  durable `provider_visual_read` row (`completed`, `attempts=0`); the runner is
  single-pass, so the per-invocation ceiling equals the experiment ceiling; no
  retry, no duplicate, no amplification.
- **PROVEN.** The response was schema-conformant: **12** observations, each carrying
  `text_seen` **and** `evidence_text`; **5** admitted as
  `validated_coordinate_approximate` (note, view id, sheet number, drawing type,
  scale) and **7** short labels from the whole-page overview correctly **quarantined**
  (`overview_only_small_text`) — the honest evidence ladder, unchanged.
- **PROVEN.** The scanned (raster-only) sheet's visual ground truth was read
  correctly (sheet number `90071-VS-902-30200-…`, dimension `9500`), but the short
  dimension is a quarantined candidate, not a verified fact. The deterministic native
  conflict `GRID A-B` (7200 vs 7500) was found with **no** provider dependency; the
  equivalent band `GRID B-C` did not fire.
- **GAP (pre-declared, out of scope).** `visual_observations` stayed **empty**; the
  scanned page's coverage stayed `not_covered` (`engineering_complete=false`,
  `partial_coverage=true`, collection 5/6); one question stayed open. This is the
  documented Phase 6 canonical-routing boundary, not a model or validator failure;
  the pilot was **not** expanded to close it.
- Confinement unchanged and verified: `BIM_V2_DEV=1` + synthetic allowlist only;
  installed/portable/SLN21/DEMO21 data untouched (newest installed file predates the
  pilot); the only content transmitted was one synthetic page image; the redacted
  diagnostic capture lives inside the disposable synthetic root and is not committed.
- New documentation: `V2_LIVE_PILOT_REPORT_2.md`,
  `PDF_EXPORT_UPGRADE_ASSESSMENT.md` (Part B review; **blocked** pending the missing
  Verkís reference images — no PDF formatting change was made).

## Unreleased - Verkís PDF export template (opt-in)

Added a selectable **Verkís** presentation template to the PDF export, driven by the
supplied header/footer reference images. It changes only header/footer/cover chrome;
the engineering content is identical for every template, and the neutral **default**
template produces identical text/geometry (raw PDF bytes are not stable run-to-run —
pre-existing). Report: `PDF_EXPORT_UPGRADE_REPORT.md`; the pre-implementation
`PDF_EXPORT_UPGRADE_ASSESSMENT.md` is preserved as historical evidence, marked
superseded.

- `bim_engine/report_pdf.py`: `ReportOptions.template` (`default`/`verkis`) with
  `normalize_template()` fail-safe (unknown → `default`); a branded header (vector
  Verkís logo, centred title/subtitle, right-aligned metadata, navy rule) and footer
  (identity + page number) on every page; a template-aware cover. `template` is
  exposed in `ReportOptions`/`ReportResult`. The default path is preserved exactly
  (the original header/footer body now lives on unchanged as `_finish_default`).
  Right-aligned metadata/footer text is width-clamped with an ellipsis; a
  caller-supplied `logo_path`/`company_name` overrides the reconstruction.
- The logo is drawn as **vector primitives** — no proprietary asset is committed and
  no screenshot is stretched.
- `desktop/bridge/bim_bridge.py`: `--template {default,verkis}`.
  `desktop/src-tauri/src/commands.rs`: `ReportRequest.template` (forwards only a
  supported value). `desktop/src/types.ts`, `desktop/src/views/nidurstodur.ts`,
  `desktop/src/i18n.ts`: small "Snið skýrslu" selector (neutral / Verkís).
- New regressions `tests/test_pdf_template.py` (7): fail-safe selection, branding +
  pagination, **content parity** between templates, chrome-never-overlaps-content,
  multipage pagination, bridge `--template`, long-metadata truncation.
- Independent adversarial review: all six claims SUPPORTED; findings (chrome overlap
  at pathological metadata lengths, ignored logo/company, imprecise "byte-for-byte"
  wording, staged doc deletion, weak parity assertion) all corrected.
- Engine 1265 passed / 6 skipped; Rust 107 passed / 1 ignored; desktop typecheck
  passed; layout 27/27.
- Output visually inspected (both templates, every page of a synthetic 5-page
  report); previews at `%TEMP%\kilo\pdf-preview\` (not committed).
- **LIMITATION:** the installed DEV app predates this change, so the selector appears
  only after a rebuild/installer (no installer was built). The built-in logo is a
  vector reconstruction, not asserted to be the vendor's exact official artwork (a
  supplied `logo_path` overrides it).

## Unreleased - V2 live-pilot response-contract remediation (no new live call)

Diagnoses and corrects why both first-pilot DeepSeek responses were
`unusable_response`. Reading the provider path shows the failure was **ours, not
the model's**: the V2 dispatch request
(`bim_engine/v2_provider_integration.build_provider_task`) sent an ad-hoc one-line
user prompt that carried **no output schema and no evidence-field contract**, so the
model could not know that `observations[].text_seen` / `evidence_text` are required
— which is exactly the gate (`visual_schema._validate_observation`) that rejected
all 7 of its readings. A second, latent adapter defect: the V2 dispatch supplied a
bare `ValidationContext` (no render, no render regime, no native text), so even a
schema-perfect reading could not be coordinate-mapped and a genuine localized label
read was quarantined as overview-only text. Both are reproduced offline and fixed.
No live request was made; V2 stays off by default; no installed data is touched.

- `bim_engine/v2_provider_integration.py`: new `region_read_user_prompt` (versioned
  via `V2_REGION_READ_PROMPT_VERSION`) that names the region/page/reason and embeds
  the shared `DISCOVERY_SCHEMA_DOC` plus an explicit evidence contract (verbatim
  `text_seen`, visual `evidence_text`, pixel location, uncertainty via
  `requires_further_inspection`, empty `observations` when unsupported). The
  evidence ladder is **not** relaxed: the observed failure shape is still rejected.
- `bim_engine/v2_provider_boundary.py`: `V2_REGION_READ_PROMPT_VERSION` is part of
  the request fingerprint, so a result produced under a superseded contract is never
  reused as current.
- `bim_engine/v2_dev_runtime.py`: a necessary V2 read now supplies the real
  `ValidationContext` (render transform, render kind, the page's native source text,
  known/allowed/manifest identifiers), so a coordinate-bound reading maps to the
  source and an identifier contradicted by the page's native text is quarantined
  (an identifier on a page with no native text is recorded `unverified`, never a
  trusted target). The render regime stays the
  honest **`page_overview`** (a necessary region is the whole page — there is no
  crop geometry), so a *short* numeric label read from a whole-page image is
  quarantined (`overview_only_small_text`) rather than trusted; labelling a full
  page a localized high-resolution `region_discovery` would have made any short
  label trusted without any source binding (an independent review confirmed the
  false-acceptance path). A coordinate-bound non-fragment read (note, view label,
  identifier) is admitted as `evidence_localized` / `ai_supported_candidate`.
- New `bim_engine/v2_diagnostic_capture.py`: a narrowly-scoped, **default-off**
  pilot diagnostic capture (opt-in `BIM_V2_LIVE_PILOT_DIAGNOSTIC_DIR`, confined to an
  authorized synthetic root, credential-free via the existing redactor, stored as
  hashes/diagnostic record, separate from canonical evidence). Wired optionally
  through `dispatch_task`/`dispatch_provider_requests`/`run_v2_dev_analysis`/
  `run_live_pilot`/`tools/v2_live_pilot_run.py`; default `None`.
- New regressions: `tests/test_v2_response_contract.py` (16),
  `test_v2_diagnostic_capture.py` (9), `test_v2_pilot_accounting.py` (4). They
  reproduce the pilot failure shape, the false-acceptance/false-rejection
  boundaries, truncation/malformed handling, durable reuse, the fail-safe attempt,
  canonical-evidence consumption and the paid-attempt accounting. The
  *non-vacuous* gate tests (they fail against the pre-fix contract/adapter) are the
  request-contract test, the request-identity test and the short-label-quarantine
  test; the remaining tests are guard tests that are valid before and after the
  change (they exercise unchanged validator/accounting paths) and do not by
  themselves demonstrate the fix.
- Engine suite 1258 passed / 6 skipped; Rust 107 passed / 1 ignored; desktop
  typecheck + layout contract passed.
- Report: `V2_LIVE_PILOT_REMEDIATION_REPORT.md`.

## Unreleased - V2 first live DeepSeek synthetic pilot: execution & report-path correction

Runs the one authorized live DeepSeek synthetic pilot against the prepared
synthetic collection and corrects a defect the live-only path exposed. Two
external `deepseek-flash` attempts (ceiling 3, `max_retries=0`) were dispatched
against the single necessary (scanned-sheet) region; both were durably recorded and
validated as `unusable_response` — the model returned observation objects that
carried neither `text_seen` nor `evidence_text`, so the schema admitted none. The
first run then crashed *building its report* because
`bim_engine/v2_dev_runtime.py::_run_pass` assumed every provider exposes a
`telemetry` property — only the instrumented mock does.

Outcome: the planted native conflict `GRID A-B` (7200 vs 7500) was detected with
**zero** provider dependency and no false positive; the scanned sheet remains a
correctly-preserved open question (`execution_status=insufficient`,
`engineering_complete=false`, `partial_coverage=true`). ~3971 tokens / ≈$0.00088
total. Verdict: LIVE SYNTHETIC PILOT **PARTIALLY PASSED** (safe bounded execution,
exactly-once durable evidence and honest coverage demonstrated; model-assistance
recall unproven).

- Fix `bim_engine/v2_dev_runtime.py`: `provider_telemetry` is now read defensively
  (`getattr(provider, "telemetry", None) or {}`), so a live provider (whose real
  usage lives in the durable dispatch outcomes/usage) can no longer crash report
  construction after a paid external request. No gate, live-pilot authorization,
  request ceiling, content binding or durable exactly-once semantics change; the
  mock's telemetry is still surfaced unchanged.
- Regression test
  `tests/test_v2_live_pilot.py::test_live_provider_without_telemetry_still_builds_report`
  (a declared-live provider with no `telemetry`), which fails against the pre-fix
  code with the exact observed `AttributeError`. `tests/test_v2_live_pilot.py` now
  24 tests.
- Independent adversarial review (read-only, falsification mandate) confirmed the
  defect, the fix and the regression, and found the `telemetry` access was the
  only mock-only provider-attribute assumption on the live dispatch path.
- Engine suite 1229 passed / 6 skipped.
- Report: `V2_LIVE_PILOT_REPORT.md`. Baseline entering the phase: `b6e2859`.

## Unreleased - V2 first live DeepSeek synthetic pilot: preparation & authorization gate

Prepares (but does **not** execute) the first model-assisted V2 engineering review
against a synthetic DeepSeek collection. Adds a narrow, explicit, auditable
live-provider adapter and a mock-qualified pilot. No live request is made; the
default refusal of unapproved live execution is preserved. V2 stays off by
default and no installed data is touched.

- New engine module `bim_engine/v2_live_pilot.py`: the single sanctioned live path.
  It builds the *existing* `DeepSeekVisionProvider` through
  `bim_engine.vision.build_provider` (credential from `DEEPSEEK_API_KEY`, never
  printed/exported/stored) and dispatches through the existing Phase 6 boundary.
  A live provider is admitted only with an explicit `LivePilotAuthorization` that
  is content-bound (`BIM_V2_LIVE_PILOT_CONTENT` == the run's
  `pilot_content_fingerprint`) and bounded (`BIM_V2_LIVE_PILOT_MAX_REQUESTS`); an
  environment variable alone never admits one. `BIM_V2_LIVE_PILOT`,
  `BIM_V2_LIVE_PILOT_ID`, `…_CONTENT`, `…_MAX_REQUESTS` are new and distinct from
  `BIM_V2_DEV`.
- `bim_engine/v2_provider_integration.py`: `_ensure_mock_provider` now refuses a
  live provider *unless* a valid `live_authorization` permits it (default refusal
  unchanged); added `OUTCOME_BUDGET_EXHAUSTED`, a `provider_called` flag and a
  `live_requests` counter; the request ceiling is enforced before dispatch and
  never blocks a free durable reuse.
- `bim_engine/v2_dev_runtime.py`: added `pilot_content_fingerprint()` (binds to
  the source collection digest + per-page source SHA-256), `live_authorization`
  and `dispatch_vision_config` parameters, and `provider_live`/`live_requests` on
  `V2DevReport`.
- `bim_engine/v2_durable.py`: added `provider_request_count()` — a cumulative
  external-request count (`SUM(attempts) + COUNT(completed)` over provider rows)
  so the authorized ceiling is experiment-wide, not per invocation.
- New synthetic pilot fixture `tests/_v2_pilot_fixture.py` (3 generated sheets:
  a native-readable dimension conflict, an equivalent band, and one scanned
  unreadable sheet) with exact ground truth.
- New tool `tools/v2_pilot_manifest.py` (offline; emits the inspectable pilot
  manifest; fails closed unless the base dir is an authorized synthetic root) and
  `tools/v2_live_pilot_run.py` (the single, fully-gated live execution entry point).
- New tests `tests/test_v2_live_pilot.py` (23). Engine suite 1228 passed / 6
  skipped.
- Independent adversarial review (2 reviewers) found and corrected: a non-cumulative
  request ceiling on retryable failures (HIGH), a manifest tool that bypassed the
  synthetic-root allowlist (MEDIUM), and minor claim/format issues.
- Report: `V2_LIVE_PILOT_PREP_REPORT.md`. `ARCHITECTURE_V2.md` §M records the
  implemented preparation.
- Preparation source revision: `f4dc3f78a96bd536c1bc6c9a2d2c4f85b2f774a1`
  (master, pushed 2026-10-14). No live request made.

## Unreleased - V2 Phase 7: controlled runtime integration & synthetic end-to-end qualification

Adds an explicitly DEV-only path that runs a complete V2 analysis end-to-end
through the existing application infrastructure, and qualifies it with synthetic
drawings and a deterministic mock provider. V2 remains off by default, is inert
unless the process sets `BIM_V2_DEV=1`, makes no live provider call, touches no
installed data, and is never exposed as an ordinary production option.

- New engine module `bim_engine/v2_dev_runtime.py` (off by default) that reuses
  canonical evidence, the durable `V2DurableRun` lifecycle, the deterministic
  orchestrator, the Phase 6 provider boundary and the shipped renderer. It
  reports `execution_status` and coverage-derived `engineering_complete`
  separately, so a completed execution is never presented as a completed
  engineering review while a mandatory question is open.
- New bridge commands `v2-dev-run`, `v2-dev-status`, `v2-dev-recover`,
  `v2-dev-control` and Rust commands `v2_dev_available`, `v2_dev_run`,
  `v2_dev_status` (all env-gated), plus a minimal DEV-only UI panel shown only
  when `v2_dev_available` is true.
- New tests: integrated synthetic end-to-end qualification, real subprocess
  crash/restart lifecycle, and the SLN21-style follow-up-amplification
  regression. Two isolation-allowlist guards were extended to permit the new
  off-by-default module (the guard intent is unchanged).
- New tool `tools/benchmark_v2_phase7.py` -> `snapshots/phase7/v2-performance.json`
  (synthetic; deterministic; no network).
- Report: `PHASE7_V2_REPORT.md`.
- Accepted source revision: 98052bf5df002b887a3d9448ce4daf4f86790114 (master, pushed 2026-10-14).

### V2 Phase 7 final branch review correction: synthetic data-directory allowlist

The final independent branch review of the Phase 7 integration found that the DEV
gate was environment-only: an operator who set `BIM_V2_DEV=1` and pointed a DEV
command at an installed database would create `v2_*` rows there. Corrected with a
fail-closed synthetic-data allowlist, applied at every engine entry point and at
the bridge `v2-dev-*` commands before any database access:

- New `BIM_V2_SYNTHETIC_ROOTS` (`os.pathsep`-separated) authorizes the only
  directories V2 may operate on; unset or unmatched fails closed. The known
  installed/portable production roots (`%LOCALAPPDATA%\Teikningayfirferd`,
  `%USERPROFILE%\.teikningayfirferd`) are refused even if listed. This is the
  control that keeps a future live synthetic pilot off installed production and
  SLN21 data.
- New `authorize_synthetic_data_dir()` in `bim_engine/v2_dev_runtime.py`; enforced
  by `run_v2_dev_analysis`, `run_v2_dev_rounds`, all `v2_dev_*` lifecycle helpers,
  the bridge `v2-dev-*` commands (`v2_dev_unauthorized_data_dir`) and the
  `tools/v2_phase7_crash.py` helper.
- New regression tests: `tests/test_v2_phase7_synthetic_allowlist.py`; an
  unrenderable-necessary-region visibility test and a bridge
  unauthorized-directory test. Engine suite 1200 passed / 6 skipped.

#### Final branch review — second correction round (independent adversarial re-review)

- **Allowlist targets the database actually written to.** `_run_pass` now
  authorizes the run's database directory *and* the configured data dir, closing a
  caller-controlled mismatch where an authorized `config.data_dir` accompanied a
  database outside the authorized root. The installed-root deny also reads
  `LOCALAPPDATA`/`USERPROFILE` from the caller's `env` when supplied, so an
  explicit `env` cannot silently disable it.
- **Cancellation during perception.** Cancellation is now honoured during region
  rendering (no further page rendered) and during provider dispatch (no further
  region dispatched); a cancel mid-render skips the paid dispatch, and
  `run_v2_dev_rounds` accepts `cancel_event` and checks it between rounds.
- **Deny hardened against a supplied `env`.** The installed/portable production
  root deny unions the caller's `env` with `os.environ` (and the current home), so
  supplying a falsified `LOCALAPPDATA` cannot hide the real root. Regions not
  rendered because of a mid-render cancel are no longer mislabelled as
  render failures.
- Corrected the `tools/benchmark_v2_phase7.py` docstring/comment (the
  `multi_conflict` fixture has zero necessary regions, so render/dispatch timings
  are absent; repeats share one durable identity) and made the synthetic ground
  truth test assert recall only where discrepancies are planted.
- Engine suite 1205 passed / 6 skipped.

## Unreleased - Repository sanitization for authorized personal-GitHub hosting (published-history rewrite; no application change)

Prepares the project's own source for hosting in the owner's private personal
repository. No application or engine behaviour changed; V2 remains off by
default; no provider call; no installed-data migration; no installer built or
published; the paused run and all production state untouched.

- Removed real client project material from the tracked tree and from the
  published history: the client-specific review ledger, the real-project
  dashboard data export, the real-project desktop demo/analysis export, the
  rendered report pages that embedded the real designer name and project number,
  and the client-specific reviewer agent configuration.
- Replaced the desktop demo export with an explicitly synthetic
  `desktop/src/demo-data.json` of the same shape (no real identifiers, hashes,
  geometry or review text).
- Replaced real client/project references (client, designer, consultants,
  project/verknúmer, project ids, folder name, source-content fingerprint) with
  neutral synthetic equivalents across documentation, source, tests and
  snapshots, and neutralised recorded fingerprints of confidential local state
  (the project database, `projects.json`, the DPAPI credential blob). The
  synthetic project number `77031`, already used by the frozen synthetic vision
  fixtures, is used consistently.
- Removed the real-collection ground-truth fixtures and the two tests plus two
  developer tools that depended on them; they validated a confidential local
  drawing collection and database that cannot be published. Synthetic benchmark
  and vision-qualification coverage is retained (`bim_engine/qualification.py`,
  the vision-qualification suites). The tools remain and accept `--fixture`.
- Re-pointed the visual-integrity protected-artifact guard to the frozen
  evaluation snapshots (the removed real-project artifacts are no longer in the
  repository).
- Rewrote the local Git history to a single sanitized root commit. The original
  history is preserved only in a local-only backup; see `GIT_WORKFLOW.md` §10.

## Unreleased - Source control & GitHub integration workflow (repository/documentation only)

Establishes permanent version control for the project. No application or engine
behaviour changed; V2 remains off by default; no provider call; no installed-data
migration; no installer built or published; the paused `DEMO21` run untouched.

- Added `GIT_WORKFLOW.md` — authoritative local root (and the `sniða`/`sníða`
  sibling-path hazard), GitHub remote, branch strategy, commit/push conventions,
  confidentiality exclusions, installer-to-commit traceability and safe recovery.
- Updated `AGENTS.md`, `DEVELOPMENT.md`, `RELEASING.md`, `BUILD.md`, `README.md`
  to require the workflow (root confirmation; commit/test/review before push;
  source-commit → annotated-tag → installer-SHA-256 traceability).
- Refined `.gitignore` to exclude agent/session artifacts (`.kilo/evidence/`,
  `.kilo/phase*-*/`, `.kilo/plans/`, `.kilo/worktrees/`, `.kilo/*.log`), generated
  installers/archives (`dist/`, `*.zip`) and local logs, while keeping source,
  tests, synthetic fixtures, agent configuration and documentation versioned.
- **GitHub push not performed:** the existing committed history contains
  real client/employer project data (see `GIT_WORKFLOW.md` §5 and the audit
  report); repository upload is blocked pending an authorization decision and
  history remediation.

## Unreleased - Architecture v2 Phase 6: engineering-quality hardening, durable runtime & provider integration foundation (additive, off by default)

The approved sixth implementation phase of the V2 architecture, under
`ARCHITECTURE_V2.md` section M. Phase 6 resolves the Phase 5 engineering-quality
uncertainties, expands the ground-truth benchmark, adds a durable lifecycle and a
controlled provider-dispatch foundation. No legacy behaviour changed for native
dimensions; no schema change (`SCHEMA_VERSION` stays 9; the durable tables are
created **only** by an explicit opt-in and never by `init_schema`); no migration
of installed data; no installer; no live provider call; no drawing content
transmitted; the paused `DEMO21` run untouched; nothing enabled by default.
Report: `PHASE6_V2_REPORT.md`. Added (engine only, off by default):

- `bim_engine/v2_engineering_policy.py` - the frozen engineering-review policy
  (resolved relationships permit comparison; unconfirmed relationships never
  support a confirmed contradiction; non-admitted candidates are `unvalidated`,
  not silently `extracted`; native corroboration is a property of the reading's
  basis).
- `bim_engine/v2_durable.py` - the durable task/evidence lifecycle on the
  **existing** `Database` (no second scheduler, no second database, no migration):
  stable `(requirement_id, plan_digest)` identity, idempotent planning, exactly-once
  commitment, crash-safe `recover()`, fail-closed resume, explicit states and
  deterministic coverage reconstruction.
- `bim_engine/v2_provider_integration.py` - the controlled provider-dispatch path
  through the existing `VisualModelProvider` abstraction (deterministic
  `ScriptedVisionProvider` mock), with canonical-evidence reuse, versioned task
  provenance, durable no-duplicate-billing, truncation salvage and malformed/
  unusable handling. A live provider is refused by construction.
- Tests (69): `tests/test_v2_phase6_engineering_policy.py`, `..._durable.py`,
  `..._provider.py`, `..._benchmark.py`, `..._workload.py`, plus
  `tests/_v2_phase6_fixtures.py` (six stronger synthetic collections).
- `tools/phase6_v2_ab.py` + `snapshots/phase6/v2-ab-qualification.json` and
  `tools/benchmark_v2_phase6.py` + `snapshots/phase6/v2-performance.json`.

Corrections (with regressions):
- `specialist_planning._execute_evidence_validation` no longer asserts
  `native_text_corroborated=True` unconditionally; it derives corroboration from
  the reading's basis (fail closed: only an explicit native basis corroborates), so
  a model-localised conflict can never be promoted to a verified native fact.
- `orchestrator._evidence_class` / `synthesize` classify a candidate its own
  evidence validation did not admit as `unvalidated` and surface an explicit
  `additional_evidence_required` open question (never silently dropped, never
  falsely promoted); that question now reaches the coverage ledger, so coverage can
  never report complete while it is open.
- `v2_provider_integration` refuses duck-typed providers, binds prompt/schema
  version into the dispatch fingerprint, never commits a truncated response as a
  resolved result (retained + tagged `incomplete_output` + retried), reports a
  parsed-but-empty body as `unusable` (with an error), records the
  question/region/page binding and responder identity, and validates the
  region↔page binding.
- `v2_durable` guards terminal states (a committed row cannot be demoted; a
  cancelled task cannot be committed), fails `plan()` closed on a changed plan
  digest or evidence snapshot, scopes every read/write to `(run_id, requirement_id,
  plan_digest)`, and makes `stop()` non-destructive with an explicit terminal
  `cancel()`. All from the independent adversarial review.

Measured result (honest): recall/false-positive **parity** with V1 on every
resolved-relationship case (Phase 5 + Phase 6 fixtures); one documented divergence
(`unresolved_relationship`); one honest gap (`visual_only_conflict` - requires
better visual interpretation, not a new skill); the orchestrator makes zero
provider requests and a repeated deterministic-mock dispatch reuses the durable
result (no duplicate billing); full engine suite green.

Final acceptance check - execution status vs engineering completeness (review D
D2, resolved):

- **Frozen contract.** `OrchestratorExecution.status` is the execution outcome
  only and is now a pure function of the specialist results (the no-results
  branch no longer consults the question set). Engineering completeness is
  carried only by the coverage ledger, exposed as the new
  `OrchestratorExecution.engineering_complete()` (derived from `coverage`, never
  from `status`). A run with unresolved mandatory engineering questions is
  therefore never representable as a completed engineering review by any
  consumer - qualification, durable lifecycle and the run-status view all keep
  the two signals separate (`tests/test_v2_phase6_status_vs_coverage.py`,
  8 tests). No schema, consumer output shape, fingerprint or default changed;
  engine suite 1134 passed / 6 skipped.

Final adversarial review (2026-10-14) - corrections (each with a regression):
- Coverage honesty (engine). A satisfied requirement whose analysis skill has **no
  deterministic executor** reaches the terminal `skipped` state; it is no longer
  counted as satisfied, so a missing mandatory analysis can never make a coverage
  scope read `complete` or `engineering_complete()` read `True`
  (`test_v2_phase6_status_vs_coverage.py::test_skipped_analysis_requirement_is_not_engineering_complete`).
- Coverage honesty (engine). `_non_comparable_questions` now raises the open
  question for any **quarantined** dimension token even when other tokens on the
  page are comparable (previously only when *every* token was non-comparable), so a
  partly-ambiguous sheet can no longer be reported complete; a page whose derived
  question set hit the per-page bound surfaces an explicit `questions_truncated`
  question; and a circuit-breaker suspension folds its preserved unresolved
  questions into the coverage ledger, so a suspended run can never read as
  engineering-complete (regressions in `test_v2_phase6_status_vs_coverage.py`).
- Durable lifecycle (`v2_durable.py`). `cancel()` now cancels **every** unfinished
  task (including `failed`/`blocked`, not only pending/running/deferred) and marks
  the run terminal (`RUN_CANCELLED`) so it can never be resumed; `resume()` refuses
  a cancelled run; `claim()`/`commit()` fail closed on a lifecycle-version
  mismatch; `next_pending(include_failed=True)` is now claimable (retry works); and
  the replan fail-closed guard is read inside the write transaction (no TOCTOU)
  (regressions in `test_v2_phase6_durable.py`).
- Provider integration (`v2_provider_integration.py`). The durable-reuse check runs
  **before** the source-image guard (a resume without the rendered region reuses the
  committed result instead of erroring); the committed payload records
  `task_kind`/`timeout_s`; and the module no longer overclaims the boundary as a
  sandbox - it refuses a provider that *declares* itself live/authorization-
  requiring, but a caller-supplied mock is still caller code that can perform its
  own I/O (regressions in `test_v2_phase6_provider.py`).

Reported but not corrected (documented, with justification): the
`provider_requests` counter counts only dispatched/salvaged exchanges (a separate
product/telemetry decision); the provider request fingerprint binds the region key
(which already encodes page+subject) rather than the page field supplied later at
build time; the image<->page guard accepts the region key as a label (the in-repo
test convention); a truncated observation's nested `comparison["structured"]` record
retains its pre-salvage status while the outer `validation_status` is authoritative
and is what every consumer reads; and `recover()`/`resume()` re-queue in-flight
`running` rows (crash recovery for the single-controller model; concurrent live
resume is out of scope and would require leases). Measured: engine suite 1144
passed / 6 skipped; desktop `typecheck` + layout contract (27/27) and Rust
`cargo test` (103 unit + 3 integration) unaffected (engine-only change).

Final acceptance review (2026-10-14) - corrections (each with a regression):

- Durable lifecycle (`v2_durable.py`). A terminally cancelled run is now enforced
  at the *run* level, not only per task: `cancel()` is durable, so any write into a
  cancelled run fails closed (`claim`/`commit`/`mark_*`/`defer`/`recover`/
  `stop`/`pause`/`plan`/`commit_provider_result`/`record_provider_attempt`), and
  `next_pending()` offers no work. Previously a provider result (or a task) inserted
  *after* `cancel()` could still be committed, and `stop()`/`pause()` could overwrite
  the terminal status and re-enable `resume()` (regressions in
  `test_v2_phase6_durable.py`: `test_cancelled_run_refuses_new_provider_work`,
  `test_stop_and_pause_cannot_reopen_a_cancelled_run`). `checkpoint()` now fails
  closed on a lifecycle-version mismatch like the other reads;
  `resume()` performs its state check and writes inside ONE transaction (no
  read->write window a concurrent `cancel()` could race to resurrect the run);
  `commit_provider_result()` registers and commits in ONE transaction (no bare
  `pending` provider row after a crash); provider rows are stamped with the
  runtime's `lifecycle_version` rather than the module constant.
- Coverage honesty (engine, `orchestrator.py`). A triggered circuit-breaker
  suspension now ALWAYS leaves an open `planning_suspended` question, even when its
  preserved set is empty (the duplicate/re-inspection signals can trigger on an
  already-resolved question), so a suspended run can never read
  `engineering_complete() == True` (regression:
  `test_suspension_with_an_empty_preserved_set_is_not_engineering_complete`).
- Follow-up amplification (`orchestrator.py`). Progress is now a **per-round**
  signal: `planning_circuit_breaker` counts a resolution only when the round
  resolves a question not already resolved (a stale resolved id can no longer
  disable detection), and `_evidence_delta` counts only new *trusted* (non-model)
  evidence keys, so a crop's own model readings cannot manufacture progress. A
  constant 1-2-per-round non-progressing expansion now also suspends (no `min_new`
  blind spot). New trusted evidence is still progress (unchanged policy).
  Regressions in `test_v2_phase6_workload.py`.
- Provider integration (`v2_provider_integration.py`). A durable reuse now
  surfaces the stored observations instead of dropping them while claiming
  resolution; a response that stopped early (`transport_status='incomplete'`) but
  carries no `finish_reason` is treated as truncated and never committed as a
  resolved result; and a region is reused as canonical evidence only when NO
  necessary question about it remains open, so a resolved authoritative proposal can
  no longer mask a still-open necessary member on the same region (regressions in
  `test_v2_phase6_provider.py`).

Still reported, not corrected (documented residuals, with justification): the
`provider_requests` telemetry counter semantics (D4); the request fingerprint
binding the region key rather than the later page field (D6); the image<->page
guard accepting the region key as a label (D5); `V2_PROVIDER_INTEGRATION_ENABLED`
being an informational gate whose real control is `_ensure_mock_provider` plus the
absence of any production import (D7); a non-comparable but non-quarantined
*extracted* dimension token (element unbound) not being surfaced by
`_non_comparable_questions` (a policy decision; the Phase 6 fix targeted
quarantined tokens specifically); per-page localization of breaker-preserved
questions (only the collection scope is forced partial); and the breaker's
per-round "progress" still counting *any* resolution (even a single token
question), so a plan that resolves one question while expanding is not itself
classified as non-progressing — this is the established policy
(`tests/test_v2_orchestrator.py::test_circuit_breaker_treats_new_evidence_as_progress`)
and is defence-in-depth only; the primary amplification controls are region
de-duplication, `already_investigated`, and the model-flag zero-read rule.

## Unreleased - Architecture v2 Phase 5: controlled integration & comparative engineering qualification (additive, off by default)

The approved fifth implementation phase of the V2 architecture, under
`ARCHITECTURE_V2.md` section M. Phase 5 integrates and **measures** the V2 method
against the shipped V1 deterministic engineering skills stage on identical
synthetic drawings. No legacy behaviour changed; no schema change (`SCHEMA_VERSION`
stays 9); no migration; no installer built; no provider call; no drawing content
transmitted; the paused `DEMO21` run untouched; nothing enabled by default. Report:
`PHASE5_V2_REPORT.md`. Added (engine only):

- `bim_engine/v2_qualification.py` (`V2_QUALIFICATION_ENABLED = False`) - the A/B
  qualification harness. It drives the real V1 stage
  (`VisualController._run_engineering_skills`, null network-free provider) and the
  real `orchestrate` on the same synthetic drawings through the same extract ->
  index path, normalises both into one comparable shape (`AnalysisOutcome`) and
  computes measured metrics (ground-truth recall, false positives, evidence
  validity, coverage completeness, open-question correctness, follow-up necessity,
  routing agreement, determinism). It is imported by no production module.
- `bim_engine/v2_lifecycle.py` (`V2_LIFECYCLE_ENABLED = False`) - the durable
  lifecycle **interface boundary**. No queue and no second scheduler: a versioned
  `V2Checkpoint`; resume is re-derivation from the authoritative canonical evidence
  and **fails closed** on a changed source snapshot, an incompatible lifecycle
  version or a changed plan digest; stop is cooperative; partial failure is
  surfaced; nothing is persisted and no provider is called.
- `bim_engine/v2_provider_boundary.py` (`V2_PROVIDER_DISPATCH_ENABLED = False`) -
  the provider dispatch-**intent** boundary: one versioned, provenance-complete
  intent per justified region (provider/model/prompt/schema/thinking/reasoning/
  output-size/request fingerprint) that dispatches nothing; two independently
  routed specialists cannot independently authorize equivalent provider work.
- `tests/_v2_phase5_fixtures.py` - eight real synthetic drawing collections
  (PyMuPDF through the production extract -> index path) covering contradictory
  and equivalent dimensions, complex/absent references, plans/sections/details,
  dense annotation regions, repeated identifiers across drawings, revision
  changes, incomplete evidence, incorrect model observations, genuinely necessary
  follow-ups, large populations of unnecessary follow-up requests, and
  cross-discipline relationships.
- Tests (32): `tests/test_v2_phase5_ab.py`, `..._followup_amplification.py`,
  `..._lifecycle.py`, `..._provider.py`, `..._documentation.py`. Review of the
  two existing V2 isolation allowlists now also permits the Phase 5
  qualification/integration modules.
- `tools/phase5_v2_ab.py` + `snapshots/phase5/v2-ab-qualification.json` - a
  deterministic, offline A/B artifact.

Measured result (honest): V2 **matches** V1 on recall and false positives on all
eight *resolved-relationship* fixtures (V2 reuses V1's deterministic dimension
rules) and has **no unexplained regressions**; V2 **adds** a machine-checkable
coverage ledger, a structured uncertainty/open-question channel, evidence
classification and follow-up necessity accounting. One **documented divergence**
is measured and coded: across an *unconfirmed* relationship edge V1 materialises a
conflict while V2 (stricter) requires a resolved relationship and raises a
`relationship_unresolved` open question instead; the artifact records it as
`divergence_cases` and the no-regression claim is scoped accordingly. On the
DEMO21-shaped adversarial fixture, 80 model-flagged observations yield zero
authorized reads; sustained non-progressing expansion is detected and suspended;
six genuinely unreadable pages yield six necessary inspections (no per-drawing
cap). Provider requests are 0. No live-provider recall/cost claim is made.

Review corrections (independent adversarial review): (C1) the recall metric now
requires a finding to span *exactly* the two planted drawings (a wrong-pair
finding can no longer count as recall); (C2) the unresolved-relationship
divergence above is measured, recorded and scoped; (C3) lifecycle `resume` after
`stop()` now always enforces byte reproducibility; additionally `_region_key`
normalizes page/subject before hashing, and the provider-boundary docstring
states that it makes no network call while transitively importing the vision
module. Regressions added for C1, C2 and C3.

Documentation: `ARCHITECTURE_V2.md` section M (Approved Phase 5),
`ENGINEERING_SKILLS.md` section 17, this entry and `PHASE5_V2_REPORT.md`.



The approved fourth implementation phase of the V2 architecture, under
`ARCHITECTURE_V2.md` section M. No legacy behaviour changed; no schema change
(`SCHEMA_VERSION` stays 9); no migration; no installer built; no provider call;
the paused `DEMO21` run untouched; nothing enabled by default. Added (engine only):

- `bim_engine/orchestrator.py` - the deterministic orchestrator runtime: an
  immutable versioned `EvidenceSnapshot` (fail-closed on a mid-flight source
  change), bounded dependency-ordered concurrent specialist execution
  (`dependency_waves` + `execute_specialists`) with isolated worker failures,
  cooperative cancellation and order-independent deterministic aggregation, a
  deterministic `synthesize` stage (de-duplicated human-reviewable candidates,
  preserved provenance, detected contradictory conclusions, extracted/interpreted/
  verified classification, unresolved-question and evidence-gap tracking), the
  evidence-driven follow-up policy V3 (`plan_follow_ups_v3`, semantic
  page+subject region de-duplication), a deterministic planning circuit breaker
  (`planning_circuit_breaker`) and coverage re-computation across the orchestrator
  boundary (a requirement whose analysis did not complete is reported unsatisfied,
  so a failed specialist cannot leave a scope complete). It writes nothing, makes
  no provider request (`provider_requests == 0`) and is imported by no production
  module.
- `bim_engine/specialist_planning.py` - additive helpers: `build_shared_analysis`
  (one shared deterministic derivation), `execute_single_requirement` +
  `RequirementOutcome` (the per-requirement unit the bounded executor runs) and
  `coverage_report`; plus the `error`/`cancelled` status vocabulary. Phase 3
  behaviour and `run_deterministic_specialists` are unchanged.
- `bim_engine/orchestrator.py` also adds `projection_truncation_questions`,
  which closes the coarse page-level readability limitation at the orchestrator
  boundary: a truncated canonical projection keeps a page's coverage partial and
  never authorizes a paid perception.
- Tests: `tests/test_v2_orchestrator.py` (19) and
  `tests/test_v2_orchestrator_reliability.py` (11) over real synthetic drawing PDFs
  through the production extract -> index path: end-to-end workflow, wave
  ordering, 1/2/4-worker determinism, shared-evidence reuse, synthesis, the
  coverage-recomputation boundary, projection truncation, follow-up V3, the
  planning circuit breaker, worker-failure isolation, cancellation, dependency
  cycles, missing prerequisites, stale snapshots, cross-project isolation,
  read-only/provider-free execution and the DEMO21 amplification negative
  regression. `tools/benchmark_v2_orchestrator.py` + `snapshots/phase4/`.
- Benchmark (honest): 12 synthetic sheets (35 requirements, 23 independent, 2
  waves) at 1/2/4 workers -> mean ~10.9 / ~10.9 / ~10.8 ms with identical
  aggregation and 0 provider requests; the deterministic tasks are sub-millisecond
  so concurrency adds no meaningful speedup and the default stays `max_workers=1`.
- Review corrections (from the local `/review` pass and two independent
  adversarial re-reviews): region de-duplication now marks a region necessary
  when *any* of its questions is (a non-necessary question can no longer suppress
  a necessary inspection); candidate admission/contradiction identity is scoped to
  the full candidate subject (source page + element + property + direction +
  target page); the circuit breaker uses a genuine per-round evidence delta (not
  the cumulative concordant count) and additionally flags sustained steady-amplitude
  non-progressing expansion; `OrchestratorExecution` exposes its `plan_round` for
  reliable multi-round chaining; `duration_ms` covers the whole `run_from_plan`;
  `synthesis_fingerprint` is included in the artifact. Regressions:
  `tests/test_v2_orchestrator_review.py`.
- Deferred (unchanged): durable orchestrator task execution across a process
  restart, coverage/uncertainty persistence, the live follow-up policy v3
  execution, vector-geometry/annotation extraction, provider integration and the
  broader specialist catalogue.

## Unreleased - Architecture v2 Phase 3: evidence-driven specialist planning & routing (additive, off by default)

The approved third implementation phase of the V2 architecture, under the
sequencing revision in `ARCHITECTURE_V2.md` section M. No legacy behaviour
changed; no schema change (`SCHEMA_VERSION` stays 9); no migration; no installer
built; no provider call; the paused `DEMO21` run untouched; nothing enabled by
default. Added (engine only):

- `bim_engine/specialist_planning.py` - a gated vertical slice that derives
  explicit analysis requirements from the canonical `CollectionModel` plus the
  existing deterministic `SkillRouter`, checks each requirement's canonical
  evidence prerequisites (a relationship-scope requirement needs the evidence on
  both endpoints), dependency-orders the specialists, executes the deterministic
  engineering analysis over the canonical evidence (reusing
  `compare_dimension_pairs`, `assess_evidence`, `build_dimension_candidate`
  without re-extracting a page or calling a model), preserves structured
  specialist results / candidates / contradictions / unresolved questions, and
  assembles a reproducible coverage and decision record. `FollowUpProposal`
  records the evidence-driven follow-up contract (question, existing/conflicting
  evidence, missing information, why a read could help, whether equivalent
  evidence exists, coverage effect) as a proposal, never an execution. A page
  whose native extraction is insufficient yields an explicit evidence-gap
  requirement, so coverage can never report it as complete.
- `bim_engine/orchestration.py` - two narrow, additive contract extensions:
  `AnalysisRequirement.evidence_scopes()` + `resolve_requirements` now require a
  relationship-scope requirement to hold its evidence on both endpoints; and
  `SpecialistResult` gained `observations`/`detail` for structured results.
- Tests: `tests/test_v2_specialist_planning.py` (33 offline tests over real
  synthetic drawing PDFs through the production extract -> index path) covering
  evidence-driven routing, the both-endpoint prerequisite, contradictory and
  equivalent-unit dimensions, correct/incorrect cross-drawing references,
  ambiguous combined labels, incomplete extraction, model-perception isolation,
  the DEMO21 anti-amplification regression, shared-evidence reuse with zero
  re-extraction, determinism, fail-closed (insufficient/blocked) handling and
  read-only/off-by-default isolation. Full engine suite: 967 passed, 6 skipped.
  No measured recall/runtime/cost claim is made.
- Independent adversarial review of the new layer was performed; its one
  release-blocking (crash on a low-trust model observation bound to a native
  dimension) and its confirmed correctness/honesty defects (model low-trust
  follow-up re-authorization; unsupported model evidence satisfying the
  evidence-gap prerequisite; router/executor pair-set divergence; ambiguous-only
  pages reporting coverage complete; a duplicated target identifier; a selected
  skill with no declared evidence kinds being trivially satisfied) were fixed
  with regression tests. A focused re-review re-confirmed those fixes closed and
  found one further defect (an arbitrary same-element native-dimension binding)
  plus a latent proof-check gap; both were fixed (value-aware binding; resolution
  now requires usable evidence). A subsequent code review found two further logic
  defects (a quarantined native token binding as a false conflict; a satisfied
  evidence-gap leaving a false open question and a necessary follow-up) and four
  performance/consistency items; both defects were reproduced with failing tests
  before being fixed, and all items were addressed. A focused re-review of those
  fixes then raised four residual items (a raw-magnitude, unit-blind comparison;
  a caller-trusted collection coverage; duplicate relationship coverage rows; a
  mislabelled `equivalent_evidence_exists`); all were fixed with regressions. The
  final focused re-review of those fixes confirmed them and raised three small
  issues (an unhandled `KeyError` for an unlisted length unit; a non-finite
  magnitude producing a false conflict; a directed relationship-coverage key);
  all three were fixed and locked by direct unit tests.
- Deferred: actual concurrent execution (only the independence/dependency
  contracts are exposed), the orchestrator runtime/scheduler wiring, coverage
  persistence and synthesis.

## Unreleased - Architecture v2 Phase 2: native evidence integration & semantic corroboration (additive, off by default)

## Unreleased — Architecture v2 Phase 2: native evidence integration & semantic corroboration (additive, off by default)

The approved second implementation phase of the V2 architecture, under the
sequencing revision in `ARCHITECTURE_V2.md` §M. **No legacy behaviour changed; no
schema change (`SCHEMA_VERSION` stays 9); no migration; no installer built; no
provider call; the paused `DEMO21` run untouched.** Added (engine only):

- `bim_engine/native_evidence.py` — native-PDF → canonical-evidence adapters that
  reuse the production parsers: a live-`PageExtraction` → canonical text/frame
  adapter sharing `drawing_model.native_span_anchor_key` (so the extracted and
  persisted paths derive identical identities); `ExtractionCompleteness`
  (explicit incomplete-extraction and projection-truncation uncertainty);
  `NativeSourceRegion` (evidence-bearing source bboxes with provenance); and the
  composed `NativeEvidenceBundle`. Read-only; no fabrication.
- `bim_engine/semantic_corroboration.py` — replayable **semantic** corroboration
  closing the Phase 1 limitation that a `CorroborationProof` proved only presence
  and binding. A frozen capability matrix (`PROOF_CAPABILITIES`,
  `REQUIRED_ASPECTS`) defines exactly which claims each proof type verifies; every
  verifier enforces a deterministic-producer guard and re-derives the claim
  (source identification, unit/normalisation, entity/relationship binding,
  provenance binding, semantic agreement) from the drawing's own native evidence.
  `semantic_promotion_allowed` fails closed: a model/ambiguous/unresolved/mislocated
  claim, or an unprovable evidence kind, never verifies; an injected verification is
  only trusted when bound to the exact claim (`claim_digest`).
- `bim_engine/drawing_model.py` — additive: shared `native_span_anchor_key`, public
  `drawing_envelopes` accessor, and a repair of pre-existing docstring mojibake (no
  executable string changed).
- Tests: `tests/_pdf_fixture.py` (real synthetic drawing PDFs),
  `tests/test_v2_native_pdf_evidence.py`, `tests/test_v2_semantic_corroboration.py`,
  `tests/test_v2_native_reuse_demo.py` (38 offline tests using actual PDFs through
  the production extract → index path). The reuse demonstration proves a real
  (not structural) avoidance of a model request with a raising provider. No
  recall/precision/runtime/cost claim is made from these tests.
- Independent adversarial review of the new layer was performed; its four blocking
  defects (producer authorization only enforced on two of six verifiers; marker
  kind not re-derived; reference presence not location-bound; unbound injected
  verification) and the minor defects were fixed with regression tests. A second,
  focused adversarial review of those fixes returned **ACCEPT**; on its advice the
  review also (a) extracted the single shared unit-normalisation rule
  (`skill_dimension.normalize_dimension_quantity`, used by both the extractor and
  the verifier), (b) memoised page derivation per verification operation with the
  cache keyed by the page's own source fingerprint, and (c) made malformed/absent
  claim coordinates and numeric fields fail closed instead of raising. Full engine
  suite: **934 passed, 6 skipped**.

## Unreleased — Architecture v2 Phase 1: canonical evidence foundation (additive, off by default)

The approved first implementation phase of the V2 architecture, delivered under
the sequencing revision recorded in `ARCHITECTURE_V2.md` §M. **No legacy
behaviour changed; no schema change (SCHEMA_VERSION stays 9); no migration; no
installer built; no provider call; the paused `DEMO21` run untouched.** Added
(engine only):

- `bim_engine/evidence_envelope.py` — the provenance-complete evidence envelope:
  stable **identity keys** (`run, source_sha256, page_uid, evidence_kind,
  normalized value, relationship edge`) and **generation keys** (producer
  provider/model/prompt/skill/schema versions), immutable source refs, replayable
  `CorroborationProof` objects (replacing a boolean), and the frozen
  "who may confirm what" matrix (no model sets `verified_fact`; the orchestrator
  never raises an evidence level). Also owns the new V2 evidence vocabulary so the
  frozen Phase-5H `constants.py` stays byte-identical.
- `bim_engine/drawing_model.py` — the canonical, pure, read-only, versioned
  `DrawingModel` / `CollectionModel` projection over existing Phase 1–4 evidence
  (spans, identities, markers, references, the relationship graph, regions,
  observations), with a deterministic `fingerprint()`, a derived unresolved-
  question ledger, and an explicit `EVIDENCE_CONTRACT` extension point for vector
  geometry / annotations (declared, **not** fabricated).
- `bim_engine/orchestration.py` — the orchestrator/worker/Skill execution
  **contracts** (`AnalysisRequirement`, `EvidenceAvailability`, `SharedEvidenceUse`,
  `FollowUpDecision`, `CoverageStatus`, `SpecialistResult`, `TaskDependency`,
  `OrchestrationPlan`) and pure decision functions (evidence availability,
  shared-evidence reuse report, follow-up necessity predicate v3 contract,
  machine-checkable coverage). Contracts only: no queue, no scheduler, no
  executor.
- Tests: `tests/test_v2_evidence_envelope.py`, `test_v2_drawing_model.py`,
  `test_v2_orchestration_contracts.py`, `test_v2_evidence_reuse_demo.py`
  (41 offline tests, extended by the independent adversarial review). The reuse
  demonstration drives the production persistence path and the real `SkillRouter`
  and shows two analysis requirements consuming one canonical evidence object with
  no second perception.

  Independent adversarial review (two reviewers, offline) found and this phase
  fixed, with regressions: evidence keys are now **always derived from the fields**
  (a supplied or `replace`-carried key can no longer contradict the data) and the
  identity key includes the evidence `subject_key`, so different subjects/locations
  cannot collide; `verified_fact` requires a corroboration proof that **binds to the
  envelope's page and source fingerprint**, and `materialize_allowed` also rejects
  evidence with no page identity or source fingerprint; reuse is invalidated by an
  `envelope_version` or recorded source-binding change; a quarantined or low-trust
  deterministic reading (for example a combined/ambiguous dimension the skill
  preserves for investigation) is never projected as `verified_fact`; coverage is
  never `complete` while a deferred or needs-human question is outstanding; and a
  stale-generation consumer is no longer reported as satisfied or as avoiding
  duplicate perception. A `target_absent` reference is now classified
  `missing_evidence` (a true gap) rather than `insufficient_evidence`.

Docs updated: `ARCHITECTURE_V2.md` (§M sequencing revision), `ARCHITECTURE.md`
(§16), `ENGINEERING_SKILLS.md` (§14), `DEVELOPMENT.md`, `TESTING.md`,
`OPERATIONS.md`, `SECURITY.md`, `README.md`.

## Unreleased — Architecture v2 proposal (documentation only; no code change)

A decision-ready architecture package for a next-generation engineering review
system. **No production code changed; no installer built; no provider call; the
paused `DEMO21` run untouched.** Added:

- `ARCHITECTURE_V2.md` — the recommended architecture (hybrid intelligent
  engineering orchestrator: canonical shared evidence model, explicit
  deterministic orchestrator, deterministic-first Engineering Skills, evidence-
  driven follow-up policy), three compared alternatives, contracts, roadmap and
  ADR.
- `architecture_v2/SPECIALIST_{A..E}_*.md` — five independent specialist
  investigation reports (orchestration; drawing intelligence; visual AI and
  evidence reuse; performance/workload; verification/reliability/security).
- Documentation pointers in `README.md` (documentation map) and
  `ARCHITECTURE.md` (§15).

Implementation is deliberately deferred pending review (see `ARCHITECTURE_V2.md`
§M and §N).

## Unreleased — DEMO21 follow-up amplification remediation (source only; not released)

**Pending independent adversarial review; no release built and the installed
0.6.12 binary is unchanged.** See
`REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md`.

- Visual follow-up planning (`bim_engine/visual_planning.py`): eligibility policy
  v2 — a paid `region_discovery` crop is scheduled only for a concretely
  unresolved target (failed task; validator low-trust read; first-pass
  model-requested region; comparison gap; incomplete page), never merely because
  the model set `requires_further_inspection` on a read the deterministic
  validator already accepted. Adds anti-amplification (a cell a follow-up already
  saw is never re-cropped; a follow-up's own model request is excluded) and a
  per-drawing cap (`DEFAULT_FOLLOWUP_PER_PAGE_CAP = 25`), and records
  `skipped_by_reason` and `followup_policy_version` for auditability. The policy
  constants live in the planner module so the frozen Phase-5H `constants.py`
  artifact is untouched.
- `VisualPlanner.followup_reconciliation` (read-only) + `VisualStore.cancel_pending_tasks`
  (idempotent, pending-only) + CLI `visual-reconcile-followups [--apply]`: a
  versioned, auditable in-place correction of a paused run's pending follow-ups;
  completed work and evidence are preserved; no schema change; no model call.
- Bridge (`desktop/bridge/bim_bridge.py`): a `visual_followup_estimate` disclosure
  event, a `--max-followup-tasks` approval gate with a
  `visual_followup_approval_required` event, and estimate fields in the visual
  step payload.
- Tests: `bim_review_engine/tests/test_followup_policy.py` (7 tests).

Rationale: one follow-up round on the 116-sheet DEMO21 run added 5,184
`region_discovery` tasks (2.4x the initial 2,156-task plan; $9.5294 already
incurred measured), and 92% of flagged reads were already validator-accepted.
Reconciliation on a disposable copy keeps 1,637 of 4,261 pending tasks and cancels
2,624 (~$7.6 of estimated remaining spend avoided).
## 0.6.12 — Phase 10 (safe project removal, permanent deletion & orphaned-data cleanup)

Source change. Installed DEV **0.6.12** is the accepted release built from this
phase. It contains the Phase 10 implementation and the corrections from three
adversarial reviews (a fresh-context review, a focused review of those
corrections, and the corrections themselves). It introduces an explicit, safe
project lifecycle: two clearly separated removal operations plus a cleanup for
data that earlier releases left behind.

Four internal builds preceded 0.6.12 and are superseded:

- **0.6.8** — first build. GUI verification found the orphan scan handed the
  engine a canonical `\\?\`-verbatim path, which its read-only SQLite open
  rejects, so every orphan was mis-classified *ambiguous*.
- **0.6.9** — fixed the verbatim path (regression test
  `orphans::tests::plain_path_strips_the_verbatim_prefix`), but a subsequent
  adversarial review found further defects.
- **0.6.10** — fixed those defects:
  - `registry.rs`: registry writes could leave the registry absent; now a single
    atomic `fs::rename` replace (`registry::tests::save_replaces_atomically_and_never_removes_the_registry`).
  - `settings.ts`: orphan cleanup counted a `deleted: false` response as success;
    now counts only genuine deletions.
  - `orphans.rs`: refuses a directory overlapping a registered source folder, and
    classifies any reparse point as *unsafe*.
  - `commands.rs`: `import_project` refuses to register a directory already
    another project's engine data directory.

- **0.6.11** — corrected a focused review of the 0.6.10 corrections:
  - `deletion.rs`: permanent delete required the directory name to equal the
    project id, so **imported projects could never be permanently deleted**. The
    plan now proves ownership by canonical confinement (a direct child of the
    engine data root) plus exclusive registration; an imported directory directly
    under the root is deletable, an external directory still fails closed.
  - `orphans.rs`: the registry mutation lock was held across the slow engine
    `runs` probe. The probe now runs before the lock (bounded by
    `PROBE_TIMEOUT_SECS`), while registration/ownership/confinement checks and the
    removal stay atomic under the lock, so an orphan cannot be re-registered
    between the final validation and deletion.
  - `commands.rs`: `scan_orphaned_projects` is offloaded with `spawn_blocking`, so
    a large scan cannot freeze the UI.
  - `i18n.ts`: removed obsolete translations and wired the orphan name/usage
    labels into the row.
- **0.6.12** — corrected the focused review of 0.6.11 (one data-loss defect and
  two related gaps):
  - `deletion.rs`: the shared-directory guard tested only **equality**, so a
    registered project whose directory was *nested inside* the target would have
    been deleted as collateral. It now refuses any **containment** in either
    direction (`dirs_overlap`), and `commands.rs::import_project` likewise refuses
    to register a nested or shared directory.
  - `deletion.rs`: registered deletion protected only the target project's own
    source folder; it now protects **every** registered project's source folder,
    matching the orphan path.

Their artifacts remain in `dist/` but none is accepted.

### Added
- **Remove from application** (`remove_project`) — non-destructive: drops only
  the registry entry. The engine database, stored analysis, evidence, caches and
  reports are preserved, and so are the original source PDFs. It does not free
  disk space. Refused while an analysis is active or durably paused in the
  session.
- **Permanently delete project and analysis data** (`delete_project_data`) —
  removes the application-owned engine data directory for that project and then
  the registration. Original source PDFs and other projects are preserved. A
  typed-name confirmation is required in the UI.
- **Orphaned project data cleanup** (`scan_orphaned_projects` /
  `delete_orphaned_project_data`) — finds engine data directories under the
  canonical engine data root that no registration points at (the residue of
  earlier unregister-only removals) and lets the user delete selected ones.
  Ownership is confirmed by the engine itself (a `runs` probe), never by a
  directory name.
- `desktop/src-tauri/src/deletion.rs` — the closed, auditable destructive core:
  a pure, unit-tested safety classifier plus a crash-recoverable
  `pending-deletions.json` journal reconciled at startup.
- `desktop/src-tauri/src/orphans.rs` — read-only orphan discovery and the
  re-verified orphan deletion.
- Rust tests: safety classifier (empty/relative/wrong-name/parent/root/source
  overlap/shared/reparse), deletion + preservation, crash reconciliation,
  non-destructive remove, orphan name/registration refusal, and job-exclusivity
  admission.
- `bim_review_engine/tests/test_phase10_documentation.py` — Phase 10 label,
  path and changelog integrity.

### Changed
- `remove_project` no longer silently stops a running analysis; it fails closed
  and asks the user to stop first.
- `jobs.rs`: an exclusive remove/delete guard prevents a start racing destructive
  cleanup; `stop` clears a durable in-session pause so removal is never
  deadlocked; a Stop arriving during a Pause now wins.
- `registry.rs`: `upsert`/`remove` are serialized by an internal lock, and a
  compound `lock()` + `remove_locked()` path lets orphan/deletion operations
  re-check registration atomically with the filesystem removal.
- Icelandic UI: the ambiguous "Eyða verkefni" action is replaced by
  **Fjarlægja úr forriti** and **Eyða verkefni og greiningargögnum**, and
  Settings gains **Hreinsa gömul verkefnagögn**.

### Preserved
- Frozen Phase 5F/5G/phase9 artifacts unchanged; the Python engine source is
  unchanged (the freeze is rebuilt but yields the same engine).
- `DEMO21` (`prj-1111111111111111`) and all currently registered projects are
  untouched; the original `Drawings (images and pdf)\Greiningarsýnishorn` source
  folder is untouched.

### Documentation
- `README.md`, `ARCHITECTURE.md`, `BUILD.md`, `TESTING.md`, `RELEASING.md`,
  `OPERATIONS.md`, `SECURITY.md`, `DEMO.md`, `AGENTS.md`, this `CHANGELOG.md`,
  and a new `PHASE10_REPORT.md`.

### Not done (deliberate)
- No deletion of `DEMO21` and no new `DEMO21` analysis were performed; those remain
  under explicit user control.
- No USER installer is produced (DEV only).

## Unreleased — Phase 9 (cross-drawing intelligence & skill routing)

Source change. An Installed DEV **0.6.6** installer was built and hash-verified
(not installed); **0.6.7** is the accepted Installed DEV release built from the
final-acceptance review corrections (see the 0.6.7 entry below).

### Added
- `bim_engine/cross_drawing.py` — deterministic, read-only projection of the
  existing relationship graph, identities, markers and references into a typed
  `CrossDrawingGraph` with provenance, resolution state, missing/ambiguous
  references, evidence-based view kinds, and a narrowed `candidate_pairs()` set.
- `bim_engine/skill_router.py` — deterministic-first `SkillRouter` producing an
  auditable `RoutingPlan` (why each skill is selected/skipped, prerequisites,
  stable dedupe keys) for page and relationship scope.
- `tests/test_phase9_cross_drawing.py`, `tests/test_phase9_skill_router.py`,
  `tests/test_phase9_qualification.py` — independent synthetic cases and
  router/controller integration tests.
- `tools/phase9_qualification.py` and
  `snapshots/phase9/phase9-qualification.json` — reproducible offline
  qualification (TP=1, FP=0, FN=0; candidate pairs 5 vs 10 exhaustive; 0 model
  requests).
- Authoritative documentation set: `README.md`, `ARCHITECTURE.md`, `BUILD.md`,
  `DEVELOPMENT.md`, `TESTING.md`, `RELEASING.md`, `ENGINEERING_SKILLS.md`,
  `OPERATIONS.md`, `SECURITY.md`, `AGENTS.md`, and this `CHANGELOG.md`.

### Changed
- `VisualController._run_engineering_skills` now routes through `SkillRouter`
  and persists an auditable routing summary on the skill-run provenance row.
  Analysis semantics are unchanged; GT-2/GT-3 remain correct.
- `DimensionConsistencySkill` declares `relationship_scope = True`.

### Fixed
- `tests/test_phase8_engineering_skills.py::test_migration_v8_to_v9_preserves_rows`
  is now self-contained: it builds a disposable genuine v8 database in the test's
  own temporary directory instead of assuming the shared fixture stayed at v8.
  It never reads or mutates installed data.
- Rebaselined the mutable code registry
  (`snapshots/phase5h/phase5h-baseline-manifest.json`) for the
  `visual_controller.py` change, with the transition recorded in
  `snapshots/phase6d/code-registry-history.json` and the
  `snapshots/phase5i/phase5i-integrity.json` entry updated.

### Preserved
- Frozen Phase 5F/5G artifacts and the frozen 11/16 result are byte-for-byte
  unchanged.
- The stopped `DEMO21` run is untouched and stays on its original plan and skill
  versions.

### Built (not installed)
- Installer `Teikningayfirferd-Setup-0.6.6-x64.exe`, **27,585,937 bytes**,
  SHA-256 `2308C9B94A9ACA1A41AB4177366B55B37DE09CE69E968C7FDDADE74005EF9B9B`;
  engine `bim_bridge.exe` SHA-256
  `0F15DD2CBEB4C58857CB4394301F9D24A616B3817727E2A7EAFA28185CB923F1`.
  Verified by hash only; the installer was not executed.

## 0.6.7 — Phase 9 final acceptance (accepted Installed DEV)

Installed DEV release built from the Phase 9 final-acceptance review
corrections. Installed non-admin and launched from the Start menu; no production
or historical data changed.

### Fixed (independent adversarial review)
- `cross_drawing.py`: `missing_references` / `ambiguous_references` (and the
  `to_dict()` counts) now include edge-less unresolved references, and the
  projection no longer mislabels an unresolved callout as a `mentions` edge.
- `skill_router.py`: relationship-scope decisions now honour prerequisite
  gating; duplicate `page_uid` contexts are de-duplicated so planning is
  input-order independent and identical decisions collapse by `dedupe_key`; the
  relationship `context_digest` covers both endpoints; the candidate-pair set is
  no longer silently truncated at 100 000 pairs.
- `visual_controller.py`: the skills-stage provenance row is idempotent per
  `(skill_id, skill_version)`, not merely versus the most recent row.
- `tools/phase9_qualification.py`: the emitted qualification artifact is
  byte-for-byte reproducible (no volatile wall-clock runtime field).
- Regression tests added for each confirmed defect in
  `tests/test_phase9_{cross_drawing,skill_router,qualification}.py`.

### Verified
- Python **841 passed, 6 skipped**; Rust `cargo test` 75 passed / 1 ignored;
  `npm run typecheck` clean; `npm run test:layout` 27/27; the frozen-artifact
  guard is green after a recorded code-registry rebaseline.
- Installer `Teikningayfirferd-Setup-0.6.7-x64.exe`, **27,595,228 bytes**,
  SHA-256 `F3C8912352359387A2EC78B1FF9AAD0A3B25346CD2089684FE863CBEC356D97D`;
  installed `Teikningayfirferd.exe` SHA-256
  `ECB625D7ACF47B486C3642F4D59BF6A44C6A422FCA818EE3E1F8B166FCEE65D9`; installed
  engine `bim_bridge.exe` SHA-256
  `5E16EBD43B9233EFBAD1DE628755A5BB8006C8F6EC065DF1EB17EF386FEE099E` (29 files,
  matches the manifest). Registry `DisplayVersion` 0.6.7; the bundled engine's
  `doctor` reports `ok=true, frozen=true`.
- Data preserved: data-root file count **799** and `projects.json` SHA-256
  `0000000000000000000000000000000000000000000000000000000000000000` unchanged;
  `DEMO21` (`prj-1111111111111111`) size 12,345,678 and mtime unchanged.

### Live qualification (performed 2026-10-13 under explicit authorization)
- ~~Live DeepSeek qualification of Phase 9 routing on fresh synthetic drawings:
  no valid content-bound authorization exists for new content, so no provider
  request was made.~~ **Superseded:** a re-inspection found a valid
  content-bound authorization for the unchanged `SYNTH-ACCEPT-061` fixture
  (`14a3d7f0…860f`), and under explicit operator authorization a controlled live
  run was performed. No production code changed.
- Measured (`vis-20261013-150415-4a9c20ea`, live DeepSeek, skills enabled):
  **59** provider requests · **283,952** tokens · **$0.099290** · 182.5 s engine
  elapsed · 8-worker concurrency; deterministic dimension **TP=1/FP=0/FN=0**;
  GT-2 surfaced, GT-3/GT-1/GT-7 correct; 6/6 cross-drawing comparisons
  `consistent`. One provider `region_discovery` call was truncated at the
  output-token ceiling (section page `partial` coverage) — handled honestly, no
  defect.
- `DEMO21` and `projects.json` byte-identical before/after; no prior run reset or
  resumed. Artifact `snapshots/phase9/phase9-live-qualification.json`; evidence
  `.kilo/phase9-live-acceptance/`. See `PHASE9_FINAL_ACCEPTANCE_REPORT.md` §J.

### Documentation — Phase 9 closeout & demo readiness (2026-10-13)

No production code changed. A read-only management-demo readiness pass on the
**installed 0.6.7** build:

- Reconciled the review status: the independent adversarial review (F1–F7 + Cap)
  is complete and covers the final source (no production file changed after the
  0.6.7 build), so no uncovered change remains. A stale "review outstanding"
  sentence in `PHASE9_FINAL_ACCEPTANCE_REPORT.md` §I was withdrawn; the
  superseded review statements in `PHASE9_REPORT.md` §F/§J/verdict were annotated
  and preserved as history.
- Verified the installed GUI end-to-end (Start-menu launch → results → GT-2
  `conflicting_dimension` evidence → native **Save As** PDF export). Exported
  report text contains the finding, 7200/7500, the 300 mm delta, both drawing
  numbers and the uncertainty statement. Documented in
  `PHASE9_FINAL_ACCEPTANCE_REPORT.md` §K and `TESTING.md` §7.1; evidence in
  `.kilo/phase9-demo-readiness/`.
- Added [`DEMO.md`](DEMO.md) — a repeatable, no-live-call management
  demonstration runbook — and registered it as an authoritative document
  (`README.md` map, `AGENTS.md` table, `tests/test_phase9_documentation.py`).
- Recorded the provider-truncation limitation (one `region_discovery` call hit
  the output-token ceiling; section page coverage `partial`) in
  `PHASE9_FINAL_ACCEPTANCE_REPORT.md` §I.

## 0.6.5 — Phase 8 Engineering Skills (accepted Installed DEV)

- Versioned Engineering Skills foundation: `skills.py` (contract, registry,
  routing), `skill_dimension.py` (Dimension Consistency),
  `skill_evidence.py` (Evidence & Finding Validation).
- Deterministic, opt-in Engineering Skills stage on `VisualController.run`,
  gated per run (`skills_enabled`, decided at plan time); schema **v9** adds
  skill provenance columns and `visual_skill_runs`.
- Measured: the GT-2 dimension discrepancy is surfaced as a candidate with
  evidence localisation; the deterministic skill pass uses **0** additional model
  tokens; the accepted live skill-enabled run measured a small bounded model
  fallback (2 tasks · 3,910 tokens · $0.001300). GT-1/GT-3/GT-7 remain correct.
- `PHASE8_ENGINEERING_SKILLS_REPORT.md`,
  `PHASE8_LIVE_SKILL_QUALIFICATION_REPORT.md`, `PHASE8_CLOSEOUT_REPORT.md`.
- Installer `Teikningayfirferd-Setup-0.6.5-x64.exe`, SHA-256
  `A4D1069E578A307E4E3F4CA60BBF8BEB26FC2D5CC6EA313C0A8C7DF4BA844E53`.

## 0.6.4 — Phase 8 interim (superseded by 0.6.5)

- First Phase 8 build; superseded by the review-fix round that produced 0.6.5.

## 0.6.2 — Phase 7 concurrency safety correction

- Live-progress "active workers" gauge reports genuinely executing tasks
  (bounded by `max_concurrency`), not the in-flight claim count.
- `PHASE7_SAFETY_CORRECTION_REPORT.md`.

## 0.6.0 — Phase 7 bounded concurrency

- Bounded worker pool with atomic exactly-once claiming, per-thread SQLite
  connections, a shared 429 brake, priority-band dispatch.
- Durable cooperative Pause/Stop/Resume; crash recovery; authoritative live
  progress; Windows job-object orphan cleanup.
- `PHASE7_CONCURRENCY_RELEASE_REPORT.md`; benchmarks in `snapshots/phase7/`.

## 0.5.x — Phases 5–6 (qualification, GUI, packaging)

- Phase 5D–5J: vision qualification, holdout evaluation, corrections, frozen
  artifacts (`snapshots/phase5*`).
- Phase 6A–6D: desktop GUI, packaging, Installed DEV NSIS release, schema
  migrations, JSON-recovery hardening. See the `PHASE6*_REPORT.md` files.

## Earlier — Phases 1–4

- Phase 1: PDF discovery, hashing, text/geometry extraction.
- Phase 2: drawing identity, references/markers, cross-drawing relationship graph.
- Phase 3: deterministic discrepancy detection, findings, human review.
- Phase 4: provider-neutral visual analysis planning/execution/verification.

## Known limitations (carried forward)

- No general engineering-accuracy claim from synthetic fixtures.
- Model-assisted extraction is validated by unit tests and the deterministic
  routing rule; live behaviour depends on explicit authorization.
- Conservative quarantine of combined/ambiguous annotations.
- No USER distribution installer.
