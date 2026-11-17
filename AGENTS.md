# AGENTS.md — guidance for coding assistants

This file tells automated coding agents (and humans) how to work safely in this
repository. It is intentionally short; the authoritative detail lives in the
linked documents.

**Agent working method (read first):** `docs/deepseek/WORKFLOW.md` (stable manual) and
`docs/deepseek/QUEUE.md` (current work). One queue entry per session; stop after the report.

**Successor note (2026-11-14, owner decision):** the queue loop above applies to a DeepSeek coder
session only. A Fable session is the sole architect, coder and reviewer and works directly
(`docs/HANDOFF_FABLE_5_2_PRODUCT_STATE_2026-11-14.md`); it reads the queue and reports as history,
writes no phase files and does not maintain the READY/AWAITING_REVIEW states. All safety, evidence,
documentation and review rules in this file still apply.

**Successor note 2 (2026-11-14, later the same day, owner decision):** the DeepSeek queue loop is RESTORED because a Fable session is too expensive to run. The reviewer (Claude with its advisor) writes phase files and sets READY/ACCEPTED/NEEDS_FIX; a DeepSeek session executes the first READY entry and stops. The note above is historical: the Fable-direct period is closed (its entries are marked `DONE (Fable, direct)` in the queue). The safety, evidence and documentation rules below are unchanged.

**Successor note 3 (2026-11-15, release 0.10.0 in preparation, reviewer):** the slices EV-14A through EV-15A-N, EV-14F/G, EV-15A/F were each reviewed by the reviewer with the advisor before acceptance (the "not independently reviewed" wording in older slice paragraphs is superseded for them; independence from the coder is the reviewer, not a separate human). The interface now has an Icelandic (default) / English toggle in Settings (interface only; engine findings, coverage sentences, assistant answers and both PDFs stay Icelandic until the parked EV-15B). Freeze gates (`docs/BASELINE_TEST_FAILURES.md` successor note 4) and the upgrade proof on a copy of the live data (`UPGRADE_PROOF_0.10.0.md`) are recorded. **0.10.0 is NOT built or installed at the time of this note**: installed production remains 0.9.7. Never mark 0.10.0 INSTALLED or a USB copy COMPLETE until it is true and SHA-256 verified. The registry (`projects.json`) stores absolute database paths: never point an app at a copy of the data root without repointing the copy's registry, or it opens the live databases.

**Successor note 4 (2026-11-15, later, owner-authorised install):** **0.10.0 IS NOW THE INSTALLED PRODUCTION RELEASE** (installed 2026-11-15 over 0.9.7, unsigned, non-elevated, release channel, commit `e6957274dbf778386e5b60bfafed6e2d88ffc02c` = tag `v0.10.0`). Installer `dist/phase6c/release/Teikningayfirferd-Setup-0.10.0-x64.exe`, 346,456,240 bytes, SHA-256 `5C55B8B64128C1420ED7298D2072917B902ED17725E27AB05865960C733F6A4D`; `Teikningayfirferd.exe` SHA-256 `85311BB89DD56835D91310C25B06746C8A85AA04D955CA06822111B2727DBAF0`; `bim_bridge.exe` SHA-256 `C7E3BDAB6A3A72C5A1E66DA66E0154E4B4FF48EC80A673A2DF6168A2F88B2340` (129 engine files). A verified pre-install backup of the 0.9.7 application and the live data root is in `C:/Users/goe/Build/_teikningayfirferd_backups/pre-0.10.0/`. Evidence: `OWNER_INSTALL_0100_ACCEPTANCE.md`, `UPGRADE_PROOF_0.10.0.md`. The USB copy for the technical drafter is **COMPLETE (2026-11-15)**: copied to `D:\Teikningayfirferð\` and the installer SHA-256 verified equal to the built installer (see `OWNER_INSTALL_0100_ACCEPTANCE.md`). The installed-state facts in "Current release state (2026-11-12)" below describe 0.9.7 and are historical; 0.9.7 remains the rollback. Still not done: signing, a genuinely isolated Windows acceptance environment, a fresh analysis on real data in the installed build.

**Successor note 5 (2026-11-17, owner-authorised build only):** **0.10.1 IS BUILT BUT NOT INSTALLED.** Release channel, unsigned, offline WebView2, `-ReleaseOcr`, from clean commit `cf350ae03e94ade83cca18d2ce42264e660de8f8` = tag `v0.10.1`. Installer `dist/phase6c/release/Teikningayfirferd-Setup-0.10.1-x64.exe`, 348,548,850 bytes, SHA-256 `A6D8D8B11ECAAC1AC6050A39F55A8F1A565CA185E1476B8B2A933CDE4D03B044`; `Teikningayfirferd.exe` SHA-256 `70EA11FD54D78AD4E44F1D6CBBEB0561C90F16153D1819C2805A55CC04F12672`; `bim_bridge.exe` SHA-256 `ABC5535004C2163223878C6A3AAECC16FE574E0358DC3318AE912FF082835BF1` (129 engine files). **Installed production remains 0.10.0**; the USB copy remains the 0.10.0 installer. Install, USB copy, signing, a Defender scan and an isolated-Windows acceptance of 0.10.1 each need fresh owner authorisation; never mark 0.10.1 INSTALLED or a USB copy COMPLETE until true and SHA-256 verified. A project is migrated to schema v19 on its first write-capable use in 0.10.1 (review decision, new analysis, resume, or `upgrade-database`; merely viewing a project is read-only and does not migrate, proved 2026-11-17) and is then no longer readable by 0.10.0 (take a backup of the live data root first, as for 0.10.0). Evidence and declared gaps: `CHANGELOG.md`, `docs/RELEASE_0.10.1_READINESS.md`.

**Successor note 6 (2026-11-17, owner-authorised install):** **0.10.1 IS NOW THE INSTALLED PRODUCTION RELEASE** (installed 2026-11-17 over 0.10.0, unsigned, non-elevated, silent `/S`, release channel, commit `cf350ae03e94ade83cca18d2ce42264e660de8f8` = tag `v0.10.1`; installer SHA-256 and the installed exe/engine hashes are in successor note 5 and were verified after the install). A verified pre-install backup of the 0.10.0 application and the live data root is in `C:/Users/goe/Build/_teikningayfirferd_backups/pre-0.10.1/`; the live data root was byte-identical after the install and the installed GUI has NOT been launched on the real data root (no live project opened or migrated). Installed acceptance on a disposable data copy PASSED the same day: 16/16 projects open with 0 errors; the installed engine upgraded all 18 databases of a copy to v19 with integrity ok and no row lost; English toggle works; fresh analyses are refused by design outside the production root. The USB copy is still the 0.10.0 installer: **0.10.1 USB copy NOT DONE**. Evidence: `OWNER_INSTALL_0101_ACCEPTANCE.md`. Successor note 5's "not installed" wording is superseded by this note; the 0.10.0 notes above are now historical, 0.10.0 remains the rollback only until a project is migrated by opening it in 0.10.1. Still not done: installed-GUI acceptance on a disposable data copy, Defender scan, signing, the USB copy, an isolated Windows acceptance environment.

**Successor note 7 (2026-11-17, owner-authorised USB copy):** the **0.10.1 USB copy is COMPLETE**: `D:\Teikningayfirferð-0.10.1\` (installer, `SHA256.txt`, Icelandic `LESTU_MIG.txt`), installer SHA-256 `A6D8D8B11ECAAC1AC6050A39F55A8F1A565CA185E1476B8B2A933CDE4D03B044` verified equal to the built installer and the three files byte-identical to `dist/usb/Teikningayfirferd-0.10.1/`; Defender custom scan of the staged folder: 0 detections. Drive D: had no `Teikningayfirferð` (0.10.0) folder at that time, so the "0.10.0 USB copy" of note 4 could not be re-verified and "the USB copy remains 0.10.0" in note 6 is superseded. Still not done: signing, a genuinely isolated Windows acceptance environment, the English/management PDF and Basic-fallback checks in the installed build.

## Authoritative documentation (update these, don't duplicate them)

| Topic | File |
|---|---|
| Entry point / overview / limitations | `README.md` |
| Architecture and data flows | `ARCHITECTURE.md` |
| Build + release integrity | `BUILD.md` |
| Developer workflow and conventions | `DEVELOPMENT.md` |
| Tests and acceptance | `TESTING.md` |
| Management demonstration runbook | `DEMO.md` |
| Release procedure | `RELEASING.md` |
| Engineering Skills contract/routing | `ENGINEERING_SKILLS.md` |
| Operation, recovery, diagnostics | `OPERATIONS.md` |
| Consent, credentials, security | `SECURITY.md` |
| Source control / GitHub / release provenance | `GIT_WORKFLOW.md` |
| Full integration release acceptance | `FULL_INTEGRATION_RELEASE_ACCEPTANCE.md` |
| Version history | `CHANGELOG.md` |

## Product identity and release channel policy (permanent)

**Teikningayfirferð is a real professional engineering application.** It is not
a permanently beta-labelled tool. `BETA`, `PILOT`, `RC` and `Qualification` are
internal development/testing designations only.

- Internal qualification/pilot builds may carry an explicit testing-channel
  identity and must remain isolated: never install them over the owner's
  existing application or production data.
- The application eventually installed for the owner and delivered to the
  technical drafter must use the normal production identity
  (`Teikningayfirferð`, normal semantic versioning, professional installer
  metadata, shortcuts, window titles and About information) and must contain no
  `BETA`, `PILOT`, `RC`, `Qualification` or developer-test branding.
- A successful internal qualification does **not** authorize a production
  release or installation. The owner must separately approve the production
  release and installation.
- Never promote an internal candidate by renaming it or changing only its
  version string. A production release is built on the release channel from
  clean source, with a new immutable version and full acceptance.
- Until that explicit approval, preserve the existing installed applications and
  production data.

See `README.md`, `RELEASING.md`, `BUILD.md` and
`CONSTRUCTION_REVIEW_34_ACCEPTANCE.md`.

## Current release state (2026-11-12)

- **Installed production: 0.9.7**, unsigned, release channel, 16 projects / 18
  project databases. It was installed on 2026-11-12 over 0.9.6 with the verified
  existing 0.9.7 installer, using ordinary non-elevated per-user Windows
  permissions. It is the owner's live application. Do not uninstall, replace,
  migrate or edit it or `%LOCALAPPDATA%\Teikningayfirferd` without a separate
  explicit owner decision. Installation evidence:
  `OWNER_INSTALL_097_ACCEPTANCE.md` and `snapshots/owner_install_097/`.
- **0.9.7 installed facts:** `Teikningayfirferd.exe` SHA-256
  `3B6487BF6F404F0675B6FB5CE801D72634AC93DA52E643B12202ABE07BF29531`; engine
  `bim_bridge.exe` SHA-256
  `3FB89CDDFC2AF1030776F346B118414024D6117316C09271724E5D43AF4E2C73` (129
  engine files); uninstaller and registry entry 0.9.7. Installer
  `dist/phase6c/release/Teikningayfirferd-Setup-0.9.7-x64.exe`, 345,599,526
  bytes, SHA-256
  `0BC6314CB92617AE757F38C5DD39AF1DB7833B884EFF9B36CA0CD5ACCC351527`; the
  SHA-256-verified USB copy is at
  `D:\Teikningayfirferð\Teikningayfirferd-Setup-0.9.7-x64.exe` and was not
  modified. All 18 databases were integrity-clean and byte-identical
  before/after installation and after a runtime verification session; the full
  data root (2,855 files) and both source drawing folders were unchanged. A
  verified pre-install backup exists at
  `C:\Users\goe\Build\_teikningayfirferd_backups\pre-0.9.7\`. The installer is
  unsigned; signing/vendor determination remains outstanding for general signed
  distribution.
- **0.9.6** is the previous installed production release and is retained as a
  historical rollback/evidence installer; it is no longer the installed
  application.
- **Two intended channels only:** `Teikningayfirferð DEV` (internal development,
  separate identity/data root) and `Teikningayfirferð` (real production).
  `BETA`, `PILOT`, `RC` and `Qualification` are never production user-facing
  identities.
- **Documentation is a completion gate.** Every implementation, UI, packaging or
  release change must leave `README.md`, `ARCHITECTURE.md`, `BUILD.md`,
  `RELEASING.md`, `TESTING.md`, `CHANGELOG.md` and this file accurate. Preserve
  historical evidence rather than rewriting it; add a successor note instead.
  Never mark a version INSTALLED unless it was actually installed, or a USB
  delivery COMPLETE until the copied bytes are SHA-256 verified.

Historical phase reports (`PHASE*.md`, `snapshots/**`) are **evidence**: preserve
them. If an instruction is superseded, mark the current authoritative replacement
rather than deleting history.


**Slice history archived (2026-11-13).** The per-slice state paragraphs for Stage 1 through
CONSTRUCTION REVIEW-34 (unchanged wording) are in `docs/history/AGENTS_SLICE_HISTORY.md`.
Read a slice there only when you touch its area; the rules and release facts that always
apply are in this file. Index of archived slices (in order):

Unreleased staged work; native; PASSED; only; Stage 4B-2; PARTIAL; only Stage 4C-2; INSTALLER PHASE 2; CORE-Q8/Q9 and CORE-AI-1 preservation; Offline Core 1; Offline Core 1R; Offline Core 1R-C; Offline Core 1R-D; Offline Core 1R-E; Offline Core 1R-F; Offline Core 2; Offline Core 2R; Offline Core 2R-F; Offline Core 1R-G; CORE 3A; CORE 3A-R; 1.5.0; CORE 3A-F; CORE 3B; CORE 3B-R; CORE 3B-F; CORE 3B-P; INSTALLER PHASE 1; INSTALLER PHASE 1-R; INSTALLER PHASE 1-S; WP2A rotation-aware dimension geometry; WP2B non-grid element binding; WP4A controlled local VLM integration; WP4B evidence-completable VLM assistance; WP5 visual understanding and evidence recovery; WP6 engineering coverage and grounded review intelligence; WP7-R release-blocker closure; WP8 offline Full Review activation; WP8-R runtime reliability, OCR performance and candidate qualification; WP9 controlled user acceptance; WP9-R Defender detection investigation and packaging review; CORE-Q1 real engineering detection and coverage improvement; CORE-Q2 engineering subject association and evidence recovery; CORE-Q3 contextual view-label classification; CORE-Q4 deterministic footprint-side recovery; CORE-Q5 printed view-reference subject-binding scope; CORE-Q6 view-reference projection consistency; CORE-Q7 comparison relationship semantics; CORE-Q10 canonical grid-axis geometry and classification; CORE-Q11 grid-axis engineering-review readiness; CORE-Q12 / CORE-Q12R / CORE-Q12R2 cross-page grid-system correspondence; CORE-AI-5 tool-augmented Results Q&A qualification; CORE-AI-6 selected-record Results context; CORE-AI-6R browser/navigation acceptance; CORE-AI-7 Results responsiveness and bridge scheduling; CORE-AI-8 Results bridge concurrency and cache safety qualification; RESULTS BULK REVIEW; Installed bulk-write acceptance closure; REPORT-PERF-1 PDF report performance; CORE-RESULTS-9 finding-evidence native acceptance; CORE-REPORTS-1 PDF reporting acceptance; RELEASE-P4; FINAL TECHNICAL-DRAFTER PILOT; FULL INTEGRATION RELEASE CANDIDATE 0.9.0; RELEASE 0.9.0 FINAL GATE; GENERALIZATION-3R; GENERALIZATION-4; GENERALIZATION-4A; GENERALIZATION-4B; GENERALIZATION-4C; GENERALIZATION-4D; not established; GENERALIZATION-4E; GENERALIZATION-4F; GENERALIZATION-4G; GENERALIZATION-4H; GENERALIZATION-5; GENERALIZATION-5A; PILOT-6; PILOT-6H; ADAPTIVE ENGINE-1; ADAPTIVE ENGINE-2A; CONSTRUCTION REVIEW-1; CONSTRUCTION REVIEW-2; no real different-value correspondence was found; CONSTRUCTION REVIEW-3; CONSTRUCTION REVIEW-4; CONSTRUCTION REVIEW-5; CONSTRUCTION REVIEW-6; CONSTRUCTION REVIEW-7; without using the printed values; 1.45.0; CONSTRUCTION REVIEW-8; NOT VERIFIED; CONSTRUCTION REVIEW-9; 0 excluded; CONSTRUCTION REVIEW-10; CONSTRUCTION REVIEW-11; BLOCKED BY SOURCE EVIDENCE; CONSTRUCTION REVIEW-12; 1.5.24; 272 files / 3 200 passed / 13 skipped / 4 known historical baselines; CONSTRUCTION REVIEW-13; CONSTRUCTION REVIEW-14; CONSTRUCTION REVIEW-15; CONSTRUCTION REVIEW-16; CONSTRUCTION REVIEW-17; CONSTRUCTION REVIEW-18; CONSTRUCTION REVIEW-19; CONSTRUCTION REVIEW-20; CONSTRUCTION REVIEW-21; 9 scale-corroborated dimensions; CONSTRUCTION REVIEW-22; 4 relationship-scope requirements and 13 real V2 equal type-level comparisons; 18; 13; CONSTRUCTION REVIEW-23 release readiness and Engineering BETA assessment; CONSTRUCTION REVIEW-24; CONSTRUCTION REVIEW-25; 1.21.0; CONSTRUCTION REVIEW-26 raster engineering evidence and coverage truth; CONSTRUCTION REVIEW-27 raster dimension evidence, OCR runtime reliability and pr; 12/12; 1.22.0; CONSTRUCTION REVIEW-28 raster-to-engineering vertical slice and OCR operational ; CONSTRUCTION REVIEW-29; 13 tests; CR29-R3 CONTAINMENT CORRECTION; CONSTRUCTION REVIEW-30; CONSTRUCTION REVIEW-31; CONSTRUCTION REVIEW-32; CONSTRUCTION REVIEW-33; CONSTRUCTION REVIEW-34; does not install it

## Latest slice state (kept inline)

**EV-15B-8B COVERAGE LIMITATION SENTENCES ARE BILINGUAL (2026-11-17, DeepSeek-coded, unreleased, for 0.10.1; self-acceptance only).** `analysis_coverage.build_coverage_summary` renders its remaining 32 limitation sentences from `messages/cat_coverage.py`: the Icelandic coverage panel, both PDFs and the assistant's limitation data are now Icelandic instead of English, and the English bytes are unchanged (17-case pre-conversion golden, all 32 sentences exercised; no English sentence left in Icelandic output). `COVERAGE_VERSION` 1.32.0, `CONTRACT_VERSION` 1.69.2, `REPORT_VERSION` 1.5.44; `ASSISTANT_VERSION` unchanged; catalogue 1,881 keys. Gaps: stored `reasons_json`, `detection.py`/`adaptive_analysis.py` `extra_limitations` and the R-D2 `could_not_check` sentence stay as they were. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-8B.md`.

**EV-15B-8J EVERY IDENTITY READER USES THE GUARD'S EFFECTIVE VIEW (2026-11-17, DeepSeek-coded, unreleased, for 0.10.1; self-acceptance only).** New shared loaders `identity_guard.effective_identity_rows` / `effective_identifier_by_page`; fifteen readers converted (evidence, PDF drawing set, opening schedule/property, grid subject, OCR documentary, contract sides and input accountability, page model, native evidence, cross-drawing graph, visual controller/planning, semantic verification, index-coverage reporting, coverage provenance (live row only; the per-pass snapshot status is unchanged, reviewer correction 2026-11-17)); a tripwire test classifies every module that reads an identifier column (converted, safe context, or an explicit allowlist with a reason). This **reverses the EV-9F limit "report and contract labels keep the printed value"**: a rejected number is shown exactly like a page with no number. Guard rules and stored columns unchanged (`INDEX_RULE_VERSION` 2.9.23). Versions: opening schedule/property 1.1.0, `RULE_SET_VERSION` 3.19.3, `COVERAGE_VERSION` 1.31.0, `CONTRACT_VERSION` 1.69.1, `REPORT_VERSION` 1.5.43, drawing model 1.5.0, native adapter 1.2.0, grid subject 1.2.0, OCR documentary 1.1.0, semantic verification 1.1.0, evidence contract 1.3.0; phase-5H/5I constants and visual-controller hashes rebaselined. Census on disposable copies of 41 distinct families (base `c265a9e` vs new): 40 silent roots identical, the 1 firing root lost and gained no finding (labels/coverage only). Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-8J.md`.

**EV-15B-8I F2/F3 FIXED (2026-11-16, reviewer-coded, unreleased, independent review queued as EV-15B-8E; suite 335 files / 5,504 passed / 0 failed).** Abutting OCR lines keep a separator and short sideways tokens follow their nearest long line (`textgroups.py`, `ocr_fusion.py`). Still open before any 0.10.1 build (owner-paused): the 8E review, one no-key GUI journey on the final tree, the two pinned cell-shape defects, the sparse-title-block trade for the owner. No build, install or USB copy exists.

**EV-15B-8H ONE OCR IDENTITY GATE (2026-11-16, reviewer-coded, unreleased, NOT independently reviewed; suite 335 files / 5,477 passed / 0 failed).** Every OCR-sourced sheet number must sit in a block with at least three distinct non-revision field labels near its drawing-number label, or the effective view reads no number (`identity_guard` 1.2.0, columns unchanged); this replaces the withdrawn body-tile-fallback guarantee (see `docs/deepseek/reports/EV-15B-7.md` successor note). With EV-15B-8F (left-edge title-block priors, geometry-first rotation score, `OCR_INTEGRATION_VERSION` 1.6.0) and EV-15B-8D (page-local project-field rule) the dev-page rotation loss is mostly closed. Open: F2 and F3 (missed readings), two pinned defects, no 0.10.1 build; the owner paused the build until these are resolved or declared.

**EV-15B-8D OCR IDENTITY GUARD (2026-11-16, reviewer-coded, unreleased, NOT independently reviewed; gates pending).** `identity_guard` 1.1.0 rejects, in the effective view only, an OCR-sourced sheet number equal to the same page's own OCR-read project number field (`REASON_OCR_PROJECT_FIELD`); page-local, never cross-page (the "same number on many pages" rule is deliberately left out: it would hide real duplicate-number findings). A raster measurement on dev pages found every wrong scanned identity to be a project number in the sheet field; this closes one of three such pages. Open defects: two values in one drawing-number cell (also on native), a project value bound to the drawing-number label, identity loss on 90/180-degree scans. **The 0.10.1 build is PAUSED by the owner until these are resolved or declared; no build, install or USB copy exists.** See `CHANGELOG.md`, `docs/deepseek/QUEUE.md`.

**EV-15B-7 THE LOCAL REVIEW STANDS ON ITS OWN (2026-11-16, reviewer-coded, unreleased, NOT independently reviewed; gates measured).** Scanned-sheet identity fixed on the 23 synthetic stage-3 fixtures, which were also the development set (0 failed of 23, was 12; the owner's own scan 90071-...-A41 also resolves), `INDEX_RULE_VERSION` 2.9.23, `OCR_INTEGRATION_VERSION` 1.5.0, bounded body-tile identity fallback (owner-accepted 2026-11-16; >= 2 distinct field labels near the drawing-number label; it crosses the former "body OCR never promotes identity" boundary and is flagged for the owner), all-services status (Settings), visible Basic fallback, no-key proof (local modules import no provider; a key without consent equals no key). Isolated Python 331 files / 5,440 passed / 60 skipped, 0 failed after rebaselining the phase-5H constants hash. Declared gaps: scan-versus-native comparison without AI visual assistance, English-literal coverage limitations, no census on real scanned sets (see `docs/deepseek/reports/EV-15B-7.md`). **No 0.10.1 build, install or USB copy exists; each needs fresh owner authorisation.**

**EV-15B-6 GATES, UPGRADE PROOF AND ISOLATED ACCEPTANCE (2026-11-16, reviewer-coded, unreleased; gates measured).** Isolated Python 328 files / 5,413 passed / 60 skipped / 12 failed (all `test_ocr_stage3_real`, known baseline), desktop gates green, v19 proof on a data copy, native acceptance on disposable synthetic data. The installed 0.10.0 reports OCR available; the "not available" seen was the dev environment. OCR wording no longer says "disabled/not available" for a non-use. Declared gaps: scan-versus-native comparison needs AI visual assistance, silent Basic fallback, no all-services health view (see `docs/deepseek/reports/EV-15B-6.md`). **No 0.10.1 build, install or USB copy exists; each needs fresh owner authorisation.**

**EV-15B-5 DESKTOP ENGLISH ENGINE TEXT (2026-11-16, desktop TypeScript only, reviewer-coded, uncommitted until this paragraph's commit, unreleased; gates measured, native check done on disposable synthetic data).** `desktop/src/engine_text.ts` shows the engine's `*_en` text in the English interface and the Icelandic text otherwise (a finding or plan sentence analysed before 0.10.1 has no stored English and honestly stays Icelandic; Results and Review say so, from the contract's `english_text` counts); Results, Review and the wizard use it, text persisted or sent to the engine keeps `*_is`. The Settings language notice is rewritten. Gates: all desktop gates incl. new `test:engine-text`, layout 162/162, ev14c 33/33, i18n parity 1,691 keys. Native isolated source app: English Review/Results/assistant answers and the fallback case seen; the English PDF was generated through the bridge command the app uses. Not verified: a fresh analysis started in the app in English and a PDF saved through Save As (EV-15B-6), a 0.10.1 package. See `docs/deepseek/reports/EV-15B-5.md`.

**EV-15B-4d ASSISTANT ENGLISH 4/4: SELECTED-RECORD ANSWERS, FINAL WIRING AND THE INTENT x LANGUAGE MATRIX (2026-11-16, engine Python only, uncommitted, unreleased; gates measured).** `_finding_status_sentence`, `_finding_evidence_text`, `_finding_context_answer`, `_comparison_evidence_text`, `_comparison_context_answer`, `_context_answer` and `_by_id_answer` build message trees through `messages/cat_assistant_context.py` (97 keys); the comparison state/group labels and notes mirror `presentation_is.json`/`presentation_en.json` (including the `source_conflict`/`evaluation_error` aliases), every remaining `answer_question` clarification is a message, `answer_language` states the requested language, the multi-match clarification gains additive `questions_en` and the selected-record scope label gains additive `label_en`; finding text without English is quoted in Icelandic and counted once in English (never in Icelandic). Icelandic is byte-identical (71-case pre-conversion golden, 0 differences); 153 new tests plus a 75-test matrix asserting 18 intents x {is,en} x {full,empty} against the EV-15B-4a golden and re-checking all four assistant goldens; catalogue snapshot 1,751 -> 1,848; `ASSISTANT_VERSION` stays 1.4.0; no schema, rule, contract, report or production-data change. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-4d.md`.

**EV-15B-4c ASSISTANT ENGLISH 3/4: FINDINGS, DRAWINGS, COMPARISON AND CHAIN-MEMBER ANSWERS (2026-11-16, engine Python only, uncommitted, unreleased; gates measured).** `_findings_answer`, `_pending_answer`, `_review_status_answer`, `_drawing_findings_answer`, `_unresolved_answer`, `_comparison_answer`, `_chain_member_answer`, `_finding_line` and `_comparison_line` build message trees through `messages/cat_assistant_findings.py` and `cat_assistant_comparisons.py` (85 keys); English quotes the contract's `summary_en`/`title_en` and states once how many quoted finding texts have no English rendering (Icelandic never gains that sentence), review-status words use the interface vocabulary, `_comparison_summary` gains `group_labels_en`, `_issue_groups_facts` carries the additive `*_en` siblings, and the unknown-drawing item placeholder is localised without touching a real identifier. Icelandic is byte-identical (101-case pre-conversion golden, 0 differences; 205 new tests); singular/plural variants avoid English "1 findings". Catalogue snapshot 1,666 -> 1,751; `ASSISTANT_VERSION` stays 1.4.0; no schema, rule, contract, report or production-data change. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-4c.md`.

**EV-15B-4b ASSISTANT ENGLISH 2/4: OVERVIEW AND COVERAGE ANSWERS (2026-11-16, engine Python only, uncommitted, unreleased; gates measured).** `_overview_answer` and `_coverage_answer` build message trees through `messages/cat_assistant_overview.py` and `cat_assistant_coverage.py` (163 keys); `answer_question` sets `answer`/`warnings` in the requested language for `overview.summary` and the four `coverage.*` intents, `_coverage_facts` carries `local_vlm.note_en` (new `messages.core.locale_pair`), and the 127-case pre-conversion golden is byte-identical (0 differences; 258 new tests). Catalogue snapshot 1,503 -> 1,666; `ASSISTANT_VERSION` stays 1.4.0; no schema, rule, contract, report or production-data change. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-4b.md`.

**EV-15B-4a ASSISTANT ENGLISH 1/4: ENGLISH QUESTIONS, CATALOGUE AND REFUSALS (2026-11-16, engine Python + bridge + Rust only, uncommitted, unreleased; gates measured).** English questions now reach every intent (all 18 intents carry `question_en`/`description_en`; each rule gained English stems, and the existential-"there" deictic collision was removed so "how many findings are there?" is a count, not a selected-record question); unsupported English questions are refused like Icelandic ones; `assistant_info(locale)` serves the English catalogue and the bridge `review-assistant-info --locale`/Rust `state.locale()` carry it; refusals, drawing/mark clarifications and all ten context-rejection sentences come from `cat_assistant_core.py` (20 keys); the payload gains `answer`/`warnings` and finding items gain `title`/`summary`/`uncertainty` (contract `*_en` when present, else Icelandic carried); `ASSISTANT_VERSION` 1.4.0, catalogue 1,503 keys, 117 new tests, 58-case Icelandic golden 0 differences. Answers stay Icelandic until EV-15B-4b..4d. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-4a.md`.

**EV-15B-3d PDF ENGLISH 4/4: AI SECTION, INPUT ACCOUNTABILITY, MANAGEMENT REPORT AND FOOTERS (2026-11-16, engine Python only, uncommitted, unreleased; gates measured).** `_ai_section`, `_input_accountability_section`, the whole `_management_body` (overview table, V2 line, coverage paragraph and blocks, comparison summary, grid/project-property sentences, package and finding counts, subject/category tables, R-J7 and cross-view sections, package table, example captions, limitations) and `_finish_report`/footers (including the `Bls. X af Y` / `Page X of Y` marker) render through new `cat_report_ai` (44 keys) and `cat_report_management` (132 keys); the drawing-set failure reason and the file-level report warnings are localised too, and every management claim keeps its Icelandic strength. Icelandic is byte-identical (30 pre-conversion branch cases, 0 differences; both report kinds on the phase-5D fixture, 0 differences); 75 new tests; snapshot 1,307 -> 1,483; no version change (`REPORT_VERSION` 1.5.42). Remaining gaps: coverage limitation sentences from `detection.py`/`adaptive_analysis.py` and provider/VLM finding text as received. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-3d.md`.

**EV-15B-3c PDF ENGLISH 3/4: COVER, ISSUE GROUPS, PACKAGE REVIEW AND FINDING BLOCKS (2026-11-16, engine Python only, uncommitted, unreleased; gates measured).** `_cover`, the finding-summary helpers, category rows, the occurrence index, the issue-group and drawing-set/reference sections and the finding/evidence blocks (chain-member, cross-view, cross-revision, evidence text/images) render through `cat_report_cover`, `cat_report_findings` and `cat_report_presentation`; English categories/severity/confidence/review status/issue class come from `desktop/src/i18n_en.ts` (not `presentation_en.json`), drawing-set labels mirror the presentation contracts, and Icelandic still reads the `*_IS` constants and `presentation_is`. Icelandic is byte-identical (37 pre-conversion branch cases, 0 differences; both report kinds on the phase-5D fixture, 0 differences); 87 new tests; snapshot 1,001 -> 1,307; no version change (`REPORT_VERSION` 1.5.42). AI, input accountability, the management narrative and footers stay Icelandic for 3d; the drawing-set failure reason and provider/VLM text remain declared gaps. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-3c.md`.

**EV-15B-3b PDF ENGLISH 2/4: COMPARISON TEXT AND THE TECHNICAL BODY (2026-11-16, engine Python only, uncommitted, unreleased; gates measured).** The comparison helpers (`_coverage_page_text`, `_cmp_reading`, `_cmp_side_label`, `_cmp_duplicate_submission`, `_cmp_grid_correspondence`, `_cmp_location`, `_cmp_basis`, `_cmp_detail_pairs`) and the body drawn by `render_report` take a locale; new `cat_report_comparison` (shared labels mirrored from the presentation contracts, row labels, comparison sentences) and `cat_report_body` (summary, coverage, scope, project, drawing-set, comparison tables, group headings) render English, while the Icelandic path still reads `presentation_is` and the `*_IS` constants. Icelandic is byte-identical (64 pre-conversion comparison cases, 0 differences; both report kinds on the phase-5D fixture, 0 differences); 139 new tests; snapshot 528 -> 1,001; no version change (`REPORT_VERSION` 1.5.42). Cover, issue groups, package review, finding blocks and AI stay Icelandic for 3c/3d; `_input_accountability_section` and the package/AI sections called from the body remain Icelandic (declared). Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-3b.md`.

**EV-15B-3a PDF ENGLISH PART 1 (2026-11-16, engine Python only, uncommitted, unreleased; gates measured).** `collect_report_data` builds the contract with the report locale, adds `title_en`/`summary_en`/`detail_en`/`uncertainty_en` to every finding through `EnglishResolver` and carries the contract `english_text` block plus report-scope counts; `_limitations`, `_v1_visual_limitation_lines`, `_provider_limitation_lines`, `_execution_status_projection`, `_v1_visual_callout`, `_provider_mode_label` and `_source_verification_callout` render through new `cat_report_limitations` (62 keys) and `cat_report_status` (61 keys); English mode prints stored English finding text, falls back once per finding and states the count before the finding groups; no `/Lang` marker is added. Icelandic is byte-identical (115 pre-conversion text cases, 0 differences; both report kinds on the phase-5D fixture, 0 differences (the cross-revision fixture is excluded from the golden because its random PDF /IDs change the printed revision orientation)); 236 new tests; `REPORT_VERSION` 1.5.42; catalogue snapshot 405 -> 528; cover/summaries/comparisons/issue groups/finding labels/AI stay Icelandic for 3b-3d. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-3a.md`.

**EV-15B-2b ADAPTIVE COVERAGE TEXT AND TERMINOLOGY (2026-11-16, engine Python only, uncommitted, unreleased; gates measured).** The four stored `_plan_limitations` sentences, the two computed `plan_limitations_for_contract` sentences, both `detection.py` adaptive-failure limitations and the English "segment dimension" term (`gl.segment_dimension`, `cov.chain_member.*`) now come from `cat_adaptive`; plan messages flush into `message_index` when the plan is recorded, `plan_limitations_for_contract(plan, locale=, english_resolver=)` renders computed sentences in the requested language and resolves stored sentences through the index without guessing (pre-0.10.1 plans stay Icelandic), and `review_contract` threads its locale and resolver. Icelandic is byte-identical (11 pre-conversion goldens, 0 differences), 23 new tests include a full detection run and a fresh-process read; catalogue snapshot 396 -> 405; no rule, logic, schema or version change (`CONTRACT_VERSION` 1.69.0, `COVERAGE_VERSION` 1.30.0, `ADAPTIVE_ANALYSIS_VERSION` 1.0.0). Not verified: native GUI, PDF/assistant English, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-2b.md`.

**EV-15B-2 COMPUTED-ON-READ TEXT (2026-11-16, engine/bridge/Rust, uncommitted, unreleased; gates measured).** Coverage limitation sentences (20 keys, `locale=` on `build_coverage_summary`), contract source-freshness/verification/adaptive notes (12), reference-resolution labels and notes (15), visual assessment labels (5), project-metadata labels/notes/warnings (21) and the drawing-set category/group/limitation siblings (39 keys) now render from four new catalogues; the contract adds `title_en`/`summary_en`/`subject_en`/`package_context_en` (issue groups), `reason_en` (comparisons) and `note_en` (local VLM), evidence entries add `resolution_label_en`/`evidence_note_en`, and the bridge/Rust `project-metadata`/`project-metadata-ai` carry `--locale` from `state.locale()`. Icelandic is byte-identical (27 pre-conversion goldens, 0 differences); 42 new tests; catalogue snapshot 295 -> 396. No rule, logic, schema or version change (`CONTRACT_VERSION` 1.69.0, `COVERAGE_VERSION` 1.30.0); limitations added by `detection.py`/`adaptive_analysis.py` stay as they were. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-2.md`.

**EV-15B-1c REMAINING PERSISTED PRODUCERS (2026-11-16, engine Python only, unreleased; gates measured).** Opening schedule (R-J3), foundation pads (R-J2), dimension chain (R-J1), chain member (R-J7), V2 materialisation, the issue-group and drawing-set group text, and the three stored `type_level_scope_note_is` variants now build from seven new catalogues (108 keys; snapshot 295); Icelandic is byte-identical (census 523 findings / 140 distinct, 0 differences), English is added, and the additive `type_level_scope_note_en` sibling is exposed on findings and comparisons at `CONTRACT_VERSION` 1.69.0. Provider/VLM and candidate payload text stays as received (no `*_en`); no rule, fingerprint, schema, version, desktop, Rust or production-data change. Not verified: native GUI, a 0.10.1 package. See `docs/deepseek/reports/EV-15B-1c.md`.

**EV-16B-2 REVIEW WORKSPACE WIDTH BUDGET (2026-11-15, desktop TypeScript/CSS only, reviewer-coded, committed, unreleased; gates measured, native source-app check done on synthetic data).** The untouched review layout adapts to the centre-column width: below 640 px it shows one drawing (the segmented control offers the other and side-by-side; an explicit choice or carried maximise always wins); the viewer toolbar and the finding-navigation bar compact by container width. Rendered checks at 1180/1366/1536/1920 pass (default panes 1/1/1/2, two toolbar rows in one-drawing panes). Not verified: real client drawings, a 0.10.1 package. See `docs/deepseek/reports/EV-16B-2.md`.

**EV-16B-1 MECHANICAL UI FIXES (2026-11-15, desktop TypeScript/CSS only, uncommitted, unreleased; gates measured, documentation current).** Ten measured defects are fixed: `src/split_layout.ts` gives every maximise branch an explicit pane/splitter visibility (maximise-left then maximise-right no longer blanks both viewers; `scripts/split_layout_test.mjs`); the previous-decision banner is a vertical `.callout.previous-decision` stack instead of a four-column flex row; `.finding-nav .progress-text` is `nowrap`/`flex:none` and the nav wraps its buttons; the pane-title ellipsis lives on the inner `.pane-title-text` span (the container keeps `flex: 1 1 auto` plus `min-width:0`, because the phase's literal `flex: 1 1 0` collapsed the 96 px title box to 3 px at 1366 — measured natively); the context-only evidence badge wraps to two lines; `displayPath()` strips `\\?\`/`\\?\UNC\` for display only and paths render one line with the full path in `title`; `--text-faint` is `#616e83` (light) / `#7d8ca2` (dark), worst measured pair 4.56:1/4.63:1, asserted in `test:layout`; the no-project Results body is `results.noProjectBody` in both languages; the wizard no longer derives a work package from `drawing_type`; `layout_browser_check.mjs` uses `checkVisibility`, has a synthetic off-screen positive control and audits a selected-finding Review state at 1180x720/1366x768/1536x864/1920x1080. Gates: typecheck, layout 162/162, browser 0 failures, i18n parity (1,689 keys), language-switch, review-draft, review-list, previous-decision, viewer-focus, ev14c 33/33, wizard, localization, split-layout, format. Native isolated source Tauri/WebView2 on the synthetic EV-16A2 roots (`%TEMP%`, one `http://127.0.0.1:1420/` target): `review_finding` and `previous_decision` at 1366x768 and 1920x1080 in Icelandic and English; before/after PNGs under `%TEMP%\kilo\ev16b1\shots\` (banner 277x179 at 1366 with no horizontal scroll; counter one line; titles fit at 1920 and ellipsize at 1366/1536). No engine, Rust, schema, version, stored path, stored value, installer or production data change. Not verified: a 0.10.1 package or installed GUI. See `docs/deepseek/reports/EV-16B-1.md`.

**EV-9F IDENTITY GUARD (2026-11-14, implemented, committed, unreleased; gates measured, documentation current).** `bim_engine/identity_guard.py` (`IDENTITY_GUARD_VERSION` 1.0.0) applies the sealed-tested number guard of `titleblock_shadow` (1.2.2, unchanged) at the whole-set index hook and stores only its number decision as `evidence_json["identity_guard"]`; the identifier columns are never rewritten and the reader's project/title/revision readings are never persisted. Reference resolution (`reconcile`), the rule context (`detection`), `bulk_review` document roles, `duplicate_submission` and `drawing_set_review` read identities through the effective view (`IndexStore.iter_effective_identities` / `identity_guard.effective_identity`), where a rejected number is blank. Only a native title-block number can be rejected (not filename-derived, not OCR/fused); the constant rule is per source file, the project-number rule per page. Coverage 1.30.0 does not count a rejected number as an extracted sheet number, reports `guard_rejected_pages` and one truthful limitation; `CONTRACT_VERSION` 1.67.0; `INDEX_RULE_VERSION` 2.9.22 (existing indexes re-queue); schema v18 unchanged. Evidence: production decisions equal the frozen reader on dev (21 rejections) and on the sealed roots (48), zero differences; findings census on disposable copies of 37 roots (`snapshots/ev11/results_9f_census.json`, tool `tools/identity_guard_census.py`): 34 roots where the guard is silent are identical in findings, reference states and edges; 3 roots fire; 8 findings removed (R-E1 3, R-H1 5), 0 added (the dev ones had been examined as false-accusation/cross-file artefacts in EV-8A, not formally adjudicated). 16 production-path tests (`tests/test_ev9f_identity_guard.py`). Independent adversarial review done; its confirmed points (scope for filename/OCR numbers, truthful low-coverage sentence, no-op skip digest) are fixed, and the finish pass converted the remaining pairing readers (`native_dimension_comparison`, `grid_correspondence`, `view_references`) to the effective view after a 30-root disposable-copy census (28 silent roots identical, 2 fire, 7 findings removed, 0 added); `project_property_consistency` keeps the printed identifier as its project/series grouping key (a project-identity check, not a sheet-number claim) and report/contract labels keep the printed value, both documented limits. A partial index pass (pending or failed pages) withdraws stale guard evidence (`identity_guard_withdrawn`) until the set completes. **Gates (measured 2026-11-14):** Python isolated 299 files / 3,676 passed / 27 skipped / 18 failed in exactly the three named baseline files, 0 crashes, `test_phase7_benchmark` passed; desktop typecheck, layout 147/147, analysis, analysis-copy, assistant-context; Rust 191 unit + 3 integration; four packaging guards. Re-queue proved on a copy of the preserved 49-page root: 49/49 completed at 2.9.22, 137 references and 1 marker rebuilt. Not verified: native GUI.

**EV-9E-R1 (2026-11-14):** `R-E1` 3.3.1 treats a page with no project reading as a wildcard that joins every project group of its number (it no longer forms a group of its own); `R-H1` stays 3.2.0 (a wildcard variant added 10 inquiries on real roots and was rejected); `RULE_SET_VERSION` 3.19.1; census on 26 roots identical to EV-9E. Found in review of the paragraph below.

**EV-9E PROJECT/DISCIPLINE SCOPING (2026-11-14, implemented, committed, unreleased).** `R-E1` 3.3.0 and `R-H1` 3.2.0 scope a set-wide comparison by the printed project: the project number is preferred, and the printed project name is used only when the numeric field does not distinguish the set and the name is a short (<=32 characters) stable label (a whole title-block line is not a project key). `R-H1` additionally splits by discipline when at least two disciplines each carry two or more identified pages. Missing project/discipline evidence never splits, so recall is not silently removed. `RULE_SET_VERSION` 3.19.0, `CONTRACT_VERSION` 1.68.0, `REPORT_VERSION` 1.5.40, `ASSISTANT_VERSION` 1.3.21; `INDEX_RULE_VERSION` 2.9.22 unchanged. 5 production-path tests (`tests/test_ev9e_identity_scope.py`). Census on the same 30 named roots: EV-9F-only 71 -> 64; with EV-9E 60 -> 56 (scoping removed 11 findings before the guard, the guard 4 more), 0 added, 28 silent roots identical; i1-f07 21 -> 14 (EV-9F) and 9 -> 5 (EV-9E). Planted C1 11/11 with 1 side effect (unchanged); C2 5/12 and C7 0/6 unchanged, so the known blindness remains. Full isolated Python gate on the EV-9E tree: 300 files / 3,681 passed / 27 skipped / 18 failed in exactly the three named baseline files, 0 crashes, `test_phase7_benchmark` passed; desktop/Rust/packaging were not re-run because no desktop/Rust code changed. Counts: `snapshots/ev11/results_9e_scope.json`. Not verified: native GUI; a mixed-project family with a clean short name but no printed project number. See `ARCHITECTURE.md` 2a-7k.

**TITLE-BLOCK READER 1.2.2 (2026-11-14, supersedes the version and chain wording in the next paragraph).** EV-9C-G-G is implemented (by Fable directly, not through the queue): `TITLEBLOCK_SHADOW_VERSION` 1.2.2, project-role exact shapes only, `digit_overlap` off by default, label-confirmed repeats kept; dev guard output byte-identical to 1.2.1 (`9f9748ac...`), 70 tests, independently reviewed (one project-field defect found and fixed before the freeze). Still inert. The sealed test follows `docs/EV-9C-H_SEALED_PROTOCOL.md` (registered before any sealed page was opened); its outcome is recorded in that file's run record. **RESULT (scored once): NUMBER PASS** (8 of 10 wrong engine numbers silenced, 23 of 23 correct kept, title/revision identical) and **PROJECT FAIL** (one correct project lost, one new wrong). Only the number guard may be wired (EV-9F, judged by a findings census); project recovery is NOT wired; the sealed families are spent and no rule may be tuned on them.

**TITLE-BLOCK READER STATUS (2026-11-14, historical; superseded by the 1.2.2 and EV-9F paragraphs above and by `docs/EV-9C-H_SEALED_PROTOCOL.md`; check `titleblock_shadow.py` for the frozen version).** The reader was an inert read-side shadow (`TITLEBLOCK_SHADOW_VERSION` 1.2.1 at the time of this note); nothing in the app, a rule, the index or a report uses it, and production 0.9.7 is untouched. EV-9C-F's composed reader passed all dev conditions and FAILED the one-shot holdout (46 pages, spent; `snapshots/ev11/results_9c_holdout.json`): number 32 correct (needed 33) with one silent->wrong, title 17 / 3 wrong (needed 20 / at most 2); project 22/0 and revision passed. Real, small gains: project recovery (+7 holdout, zero wrong) and rejecting the engine's own per-file-constant / project-role sheet numbers; the sheet-number and title shadow fallbacks were cut post hoc (EV-9C-G guard mode), so the narrowed reader has NOT been tested on unseen data. Chain in `docs/deepseek/QUEUE.md`: EV-9C-G-G (narrow two guard rules, READY, dev only) -> reviewer re-freeze and committed sealed protocol -> EV-9C-H sealed test of 66 drawn pages (labelled and scored by the reviewer, per file, one shot; NO sealed page has been opened, rendered or labelled yet; the sample map is private under the truth directory) -> EV-9F production wiring only if that passes. EV-9D/EV-9E wait. A DeepSeek agent never opens a sealed family, the 46 spent holdout pages or the private truth directory; dev data is `truth\dev_export\` only.

**EV-9C-G-F (2026-11-14) is implemented in source, committed (fd1d264), unreleased and reviewed by the reviewer on dev only; its freeze was WITHDRAWN before any sealed page was opened (see the status block above).** `bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` 1.2.1) restores a shadow-read sheet number as drawing evidence for the guard's project gate (DEV project 40 -> 45 correct, 0 wrong, number/title/revision unchanged) and makes `GuardOptions()` the frozen tool default (`engine_constants_only`); `shadow`/`composed` byte-identical to EV-9C-F. See `docs/deepseek/reports/EV-9C-G-F.md`; the holdout was not opened and no later slice may start automatically.
**EV-9C-G (2026-11-14) is implemented in source, committed (b674e04), unreleased; superseded in part by EV-9C-G-F.** `bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` 1.2.0) adds an inert `guard` mode that keeps the engine's number/title/revision, silences a per-file-constant or project-role sheet number with **no shadow number/title fallback**, and recovers project numbers; the DEV tool adds whole-file context, `GuardOptions`/`--guard-variant` ablation and `--census`. DEV (regression only): number 37 correct / 0 wrong / 46 silent (17 wrong->silent, 0 correct->wrong, 0 silent->wrong, no family loses), title/revision byte-identical to the baseline, project 40 / 0, deterministic, whole-file and map-only identical on all 101 mapped pages. See `docs/deepseek/reports/EV-9C-G.md`; the holdout was not opened and no later slice may start automatically.
**EV-9C-F (2026-11-14) is implemented in source, committed (0b79298), unreleased; its one-shot HOLDOUT FAILED (see the status block above).** `bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` 1.1.0) adds an inert `composed` mode that keeps the unchanged engine's persisted title-block value unless a structural guard rejects it, and fixes the shadow's label-cell, multi-slot, caption, declared-cell, dotted-number, minimum-length and title-column rules; all DEV conditions pass with zero correct-to-wrong and zero silent-to-wrong on number, 45 correct / 2 wrong, project 45 / 0, title 28 / 3, revision 25 / 1. See `docs/deepseek/reports/EV-9C-F.md`; the holdout is closed and no later slice may start automatically.
**EV-9C (2026-11-14) is implemented in source, committed (1314837), unreleased; dev-measured only, NEEDS_FIX, superseded by EV-9C-F.** `bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` 1.0.0) is an inert read-side shadow that reads sheet number, title, revision and project from persisted native spans in the visual frame, refuses purely numeric tokens as sheet numbers without a label, keeps a per-file repeated job number out of the number, and stays silent on every ambiguity; it imports no rule/bridge/scheduler/persistence code, writes nothing and changes no version. See `docs/deepseek/reports/EV-9C.md`; do not open the holdout or begin a later slice automatically.


**PHASE 3A (2026-11-12) is implemented in source and is uncommitted, unreleased
and not independently reviewed.** It is engine-only and derive-on-read:
`bim_engine/review_carry.py` (`REVIEW_CARRY_VERSION` 1.0.0) projects, per current
finding, whether the immediately preceding analysis run of the same project has a
human decision for the same fingerprint, as `candidate` or
`needs_confirmation` (or no entry). It never writes a review status, review event,
finding, comparison or schema row; candidates remain `unreviewed` in every
existing count and report bucket. The predecessor is parsed only from the exact
`Fresh review after verified source change; previous_run=<run-id>` note, must be
in the same database/source root with a completed latest detection pass, and the
display-only ancestry walk is bounded to three links. Accepted/deferred are
candidates only with identical evidence page sets, equal rule/rule-set/index/
engine versions and a persisted Q3 context match; rejected/resolved, changed or
unprovable context/versions, unknown rules and stale/already-reviewed current
findings are `needs_confirmation`. `build_review_contract` adds
`previous_decision` and the top-level `review_carry` block; `CONTRACT_VERSION` is
**1.61.0**. No UI, bridge or Rust hook exists in this slice. See
`PHASE3A_ACCEPTANCE.md`.

**PHASE 3C status (2026-11-12):** the Review pane UI banner and one-click
confirmation for a clean `candidate`, the informational `Fyrri ákvörðun` list
badge and the opt-in `Fyrri ákvörðun` list filter are implemented (3C-1/3C-2,
TypeScript/docs only). Bulk confirmation is not implemented. No decision is
applied automatically; auto-apply is NOT implemented and is not authorized. See
`PHASE3C1_ACCEPTANCE.md` and `PHASE3C2_ACCEPTANCE.md`.

**EV-3A (2026-11-13) is implemented in source and is uncommitted, unreleased
and not independently reviewed.** It is an inert read-side shadow only:
`bim_engine/dimension_chain_member.py` (`DIMENSION_CHAIN_MEMBER_VERSION` 1.0.0)
reconstructs the frozen EV-2A..EV-2D-F chain-member signature from persisted
evidence with the value-free `termination_json.ends` extent and the
`plausible_geometry_count = 1` / `geometry_stable = true` gate. It creates no
finding, comparison, subject, review, UI, contract, PDF or assistant row, writes
nothing and is imported by no bridge, desktop, Rust or pipeline code.
`tools/chain_member_shadow.py` is DEV-only. Parity: 18 disposable databases and
production R-J1 digests identical, planted 10/12, untouched 2 without gate / 0
with, deterministic, 14 tests. See `docs/deepseek/reports/EV-3A.md`. Do not wire
it, expose it or begin a later slice automatically.

**EV-3C (2026-11-13) is implemented in source, uncommitted, unreleased and not independently reviewed.** It wires the frozen EV-3A chain-member definition into
the ordinary rule/finding lifecycle as `R-J7`
(`dimension_chain_member_contradiction`, severity `inquiry`), with locatable
member/overall/sibling text boxes and value-free extent provenance; it is
advisory, never a confirmed defect, and never says which value is correct.
`DIMENSION_CHAIN_MEMBER_VERSION` 1.1.0, `RULE_SET_VERSION` 3.15.0,
`COVERAGE_VERSION` 1.26.0, `CONTRACT_VERSION` 1.62.0; schema v18 and
`INDEX_RULE_VERSION` 2.9.19 unchanged. Scope is about 2 % of readings; the gate
was chosen after two untouched cases; the untouched false-signature rate is not
established; not a physical-instance or cross-drawing claim. Proof: 12 planted
typos -> 10 findings, identity control 0, untouched 0 findings and 2 `gated_out`,
R-J1 digests identical. See `docs/deepseek/reports/EV-3C.md`; do not begin EV-3D.

**EV-3D (2026-11-13) is implemented in source, uncommitted, unreleased and not independently reviewed.** Results/Review/PDF/assistant surface R-J7 (`CONTRACT_VERSION` 1.63.0, `REPORT_VERSION` 1.5.36, `ASSISTANT_VERSION` 1.3.19, `DIMENSION_CHAIN_MEMBER_VERSION` 1.1.1). The detect-cost gate was waived by the reviewer (R-J7 adds about 2 % of whole-review time). Resume corrections: the Review evidence navigator now reaches the two appended extension-line items, and Results states plainly when a view's printed scale was not explicit and those readings could not be checked against the scale. Native acceptance in the isolated source app passed on the 44-sheet planted/identity pair and the 49-page scale-unverifiable set (evidence boxes, advisory wording, deferred review across restart, assistant, both reports through native Save As). See `docs/deepseek/reports/EV-3D.md`; do not optimise or begin a later slice automatically.


**EV-9A (2026-11-13) is implemented in source, uncommitted, unreleased and not independently reviewed.** Engine-only rule-layer precision: reference extraction rejects a token after a documented non-drawing field label and a token before a cue whose target slot is a placeholder (`R-D1` 3.3.0, `R-E2` 3.1.0); `R-I1` 1.1.0 records a nested overall/member group from persisted alternative extents instead of a conflict; `R-D2` 1.1.0 is `insufficient_evidence` and a coverage limitation when it examined no OCR evidence. `RULE_SET_VERSION` 3.16.0, `COVERAGE_VERSION` 1.27.0, `CONTRACT_VERSION` 1.64.0, PDF 1.5.37; schema v18 and `INDEX_RULE_VERSION` 2.9.19 unchanged. R-J6 was investigated and needs no change (its four persisted boxes are the two claimed ranks and two corroborating ranks). See `docs/deepseek/reports/EV-9A.md`; do not begin EV-9B automatically.

**EV-9A-F (2026-11-13) is implemented in source, uncommitted and not independently reviewed.** It supersedes EV-9A's versions: `INDEX_RULE_VERSION` 2.9.20 (existing indexes re-queue; 49-page requeue proof), R-D1 3.4.0, R-E2 3.2.0, R-D2 1.2.0, DUPLICATE_DIMENSION_VERSION 1.2.0, RULE_SET_VERSION 3.17.0, COVERAGE_VERSION 1.28.0, CONTRACT_VERSION 1.65.0, PDF 1.5.38; schema v18. Reference labels are word-bounded and cue-scoped; R-I1 has an exactly-agreeing overall and a 3 % floor; R-D2 is `not_applicable` without raster pages. See `docs/deepseek/reports/EV-9A-F.md`; do not begin EV-9B automatically.

**EV-11A (2026-11-14) is implemented in source, uncommitted and not independently reviewed.** `INDEX_RULE_VERSION` 2.9.21 re-queues indexes (49/49 proved); date/time stamps and series mentions are not single-sheet references; `R-D1` 3.5.0 gates `foreign_typo` on both prefixes being at least five characters and one edit apart (including one adjacent transposition) and reports `insufficient_evidence` when the run has no collection identity; `analysis_coverage` 1.29.0 exposes `identity_low` with a limitation when at least five drawing pages exist and fewer than half carry an extracted number (Results, both PDFs, assistant). `RULE_SET_VERSION` 3.18.0, `COVERAGE_VERSION` 1.29.0, `CONTRACT_VERSION` 1.66.0, PDF 1.5.39, `ASSISTANT_VERSION` 1.3.20; schema v18. The gate removes 14 of the 15 earlier `foreign_typo` findings but intentionally retains SET-A's EV-7A-adjudicated real typo (the phase's "all 15 false" premise is contradicted). See `docs/deepseek/reports/EV-11A.md`; do not begin a later slice automatically.


**EV-15B-0 / EV-15B-2-0 (2026-11-15, implemented, committed locally, unreleased; for 0.10.1).** Bilingual engine text mechanism: `bim_engine/messages/`, additive schema v19 `message_index`, contract 1.69.0 `*_en` fields + `locale`, `locale` through contract/assistant/report options and the bridge `--locale` flag; pattern conversion of `native_dimension_comparison._enrich_candidate`. A project opened by 0.10.1 is migrated to v19 and is no longer readable by 0.10.0. English engine text for rules, coverage, assistant and PDFs follows in EV-15B-1a..5 (queue); until then English mode shows Icelandic for unconverted text. Installed production remains 0.10.0.

**EV-15B-1a (2026-11-15, implemented, uncommitted, unreleased; for 0.10.1).** The persisted finding text of `rules.py`, `level_consistency.py` and `duplicate_dimension.py` now comes from `bim_engine/messages/cat_rules.py`, `cat_level_consistency.py` and `cat_duplicate_dimension.py` (70 keys plus `gl.unknown` and the language-aware `gl.list.and`); Icelandic is byte-identical (census 409 findings / 283 distinct, 0 differences across 30 focused files; 15 pre-conversion branch goldens) and every one of the five finding fields has English. No rule logic, fingerprint, schema, rule-version, `RULE_SET_VERSION`, `INDEX_RULE_VERSION` or `CONTRACT_VERSION` change; two EV-15B-0 English-coverage counts moved 2 -> 3 because R-E1 now renders English. 36 new tests. See `docs/deepseek/reports/EV-15B-1a.md`.

**EV-15B-1b (2026-11-15, implemented, uncommitted, unreleased; for 0.10.1).** The persisted finding text of `skill_dimension.build_dimension_candidate` (the base candidate that `native_dimension_comparison._enrich_candidate` embeds with `known()`), `project_property_consistency.py` and `opening_property_consistency.py` (R-J4) now comes from `bim_engine/messages/cat_skill_dimension.py`, `cat_project_property.py` and `cat_opening_property.py` (56 keys; seven new glossary terms); Icelandic is byte-identical (census 281 findings / 184 distinct, 0 differences against a clean `git archive HEAD` copy of 16 focused files; 26 pre-conversion goldens) and all five finding fields have English, with 0 untranslated fragments in the three named standard fixtures. No rule logic, fingerprint, schema, version or contract change; R-J4's rule-definition title stays the literal (a guard test ties it to the catalogue). Evidence-ref notes, evaluation reasons and the rule description stay Icelandic for EV-15B-2. See `docs/deepseek/reports/EV-15B-1b.md`.

## Documentation is a release gate

Every change that alters behaviour, commands, architecture, versions, or
requirements **must** update the relevant document(s) above in the same change,
and note it in `CHANGELOG.md`. A phase/prompt is not complete until its
documentation is current.

## Build and test expectations

Before claiming a change works, run the relevant suites:

```powershell
cd bim_review_engine;  python -m pytest tests -q
# Optional isolated OCR/fusion proof (install requirements-ocr.txt in a venv):
# .venv-ocr\Scripts\python -m pytest tests\test_ocr_stage3_real.py -q
# .venv-ocr\Scripts\python -m pytest tests\test_offline_core1.py tests\test_offline_core1_fixture.py tests\test_offline_core1_real.py -q
# .venv-ocr\Scripts\python -m pytest tests\test_offline_core2_accountability.py tests\test_offline_core2_full_review.py tests\test_offline_core2_real.py -q
cd ..\desktop;         npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context
cd src-tauri;          $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\workspace_paths.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\release_publish.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\qualification.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\toolchain.tests.ps1
```

**Development qualification is not production release publication.** A
`-Channel qualification` build writes only to `dist\qualification\<id>\`; it is
never a release, is never tagged and must never be treated or published as one.
Only `-Channel release` consumes an immutable version. Use
`build_release.ps1 -ValidateOnly` to check a build plan without building.

Prefer the built/native artifacts for runtime claims; mocks prove plumbing only.

Build only from the authoritative repository
(`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`).
`build_release.ps1` refuses the historical stale accented sibling leaf names
and any source tree that is not the authoritative root (including a legitimate
clone). An explicitly authorized alternate build (CI, relocation, another
developer) requires the deliberate `-AllowNonCanonicalSource` switch; see
`BUILD.md` → "Canonical workspace layout". The stale siblings themselves were
removed or archived on 2026-11-06; see `PROJECT_WORKSPACE_CLEANUP_REPORT.md`.

## Workspace hygiene

- Keep one active repository root. Do not create sibling project copies,
  experimental clones or per-build directories beside it.
- Regenerable outputs live in `dist/`, `desktop/dist`,
  `desktop/src-tauri/engine` (staged), `%USERPROFILE%\Build\bim-pkg`, and
  `%USERPROFILE%\Build\bim-target`.
- Run `.\clean_dev_workspace.ps1` for a dry-run inventory; add `-Execute` only
  after reviewing the listed paths and sizes. Use `-Categories` to select
  `PythonCaches`, `RustTarget`, `FrontendBundle`, `BuildStaging` (default) or
  the opt-in `StagedEngine` / `NodeModules`.
- Never clean `%LOCALAPPDATA%\Teikningayfirferd`, `bim_review_engine/data`,
  `snapshots`, `bim_review_engine/bim_engine/ocr_models`, `.venv-ocr`, or
  `dist/phase6c/release`.
- The one-time cleanup is recorded in
  `snapshots/workspace_cleanup_2026-11-06/deletion-manifest.json`; historical
  recovery/archive material is under
  `%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-11-06`.

## Browser and UI automation safety (non-negotiable)

Automated browser, DevTools, CDP and UI interaction must never touch a human's
browser session or an unrelated website.

- **Always launch a new, dedicated browser window/session for automated
  testing.** Never reuse or drive whichever tab/window happens to be active or
  focused, and never use an existing user browser tab.
- Use an isolated browser context/profile with a unique temporary user-data
  directory. Keep automation windows separate from the normal browser session,
  and close only automation-owned windows/contexts afterwards.
- Before any click, typing, keyboard shortcut or form submission, explicitly
  identify and verify the target URL, window and page. If the expected
  application target cannot be identified unambiguously, **stop** rather than
  guess. Never type into or submit content on ChatGPT, Kilo, personal tabs or
  any unrelated website.
- For native Tauri/WebView2 testing, attach only to the explicitly identified
  application WebView2 debugging target (verify the expected application URL,
  e.g. `http://tauri.localhost/`), never to an arbitrary Chrome/Edge tab. Launch
  the installed or source application with an isolated
  `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER` and record
  the verified automation target and isolation method in the test evidence.

## Safety rules (non-negotiable)

- **Do not modify installed data.** `%LOCALAPPDATA%\Teikningayfirferd` is
  production state. Do not write, migrate, reindex, reset or resume it. Validate
  migrations on a disposable copy or an in-test temporary database.
- **Preserve `DEMO21`** (`prj-1111111111111111`): a stopped historical run. Do not
  reset its queue, repeat its tasks, or reinterpret its results. Do not use it
  for new benchmark requests.
- **Paused 116-sheet DEMO21 run.** The active project displayed as `DEMO21`
  (`prj-0000000000000000`) is a *different* project from the stopped historical
  id above. It is **durably paused** with a large pending follow-up backlog.
  Do not resume it, reconcile it, or transmit further content to any provider
  without explicit operator authorization. Follow-up eligibility and
  reconciliation are policy-versioned (see
  `REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md`); never resume a run
  planned under an older follow-up policy without reconciling it first.- **No unauthorized cloud transmission.** Live provider calls require explicit,
  content-bound consent and verification of the exact current content
  fingerprint. Historical authorization is not consent for changed files.
- **Never commit secrets** or confidential drawing content.
- **Additive migrations only.** Never drop, rewrite or reinterpret a historical
  row; keep migrations atomic.
- **Preserve skill identity.** A behavioural change to a skill requires a new
  `skill_version`.
- **No new parallel pipelines or autonomous agents.** Extend the existing
  scheduler/controller.
- **Destructive operations are user-selected only.** Never delete `DEMO21`, a
  registered project, or an orphaned project directory during development or
  testing. Verify project removal, permanent deletion and orphan cleanup only on
  disposable synthetic data; never run them against `%LOCALAPPDATA%\Teikningayfirferd`.
  A real orphan may be deleted only after the user has reviewed and explicitly
  selected it in the installed application.

## Review and release requirements

- Substantial changes require an **independent adversarial review**; fix
  confirmed correctness/security defects before release.
- Releases are immutable; use a new version. Follow `RELEASING.md`.
- Validate the **actual installed Windows GUI** for release claims.

## Version control (mandatory workflow)

- Work only in the authoritative repository root confirmed by
  `git rev-parse --show-toplevel` (`…númera sniða`, **not** the stale sibling
  `…númera sníða`). See `GIT_WORKFLOW.md` §1.
- Follow `GIT_WORKFLOW.md` for commit/push conventions, branch strategy, the
  confidentiality exclusions and installer-to-commit traceability.
- **Implementation → tests → adversarial review → corrections → qualified
  commit → push.** Do not accumulate large uncommitted/untracked source backlogs.
- Stage only intended files; never `git add -A` blindly; never commit secrets or
  confidential client/drawing content; never force-push or rewrite history.
- **Never commit or push employer/client material** (real drawings, project
  metadata, review ledgers, production results, installed databases) even to a
  private repository. **Owner decision 2026-11-13:** project numbers, drawing identifiers, screenshots
  and derived analysis results used in development/tests may be committed to the
  private origin (see `GIT_WORKFLOW.md` §5); raw client PDFs, databases, credentials and
  installers remain excluded. If such content is already in history, **stop and report**
  with a remediation plan rather than pushing.
- Every future qualified installer must be traceable to one exact commit
  (commit → annotated version tag → installer SHA-256). Record the source SHA
  before building.

## Honesty rules

- Do not overstate: distinguish **proven**, **implemented**, **verified**, and
  **not verified**. Never present a test as production validation unless that
  validation actually happened.
- Do not claim a USER installer exists unless it was built and verified.
- If a change unexpectedly requires replacing a subsystem or weakening a safety
  boundary, **stop and report** instead of hiding the expansion.

## Latest qualification record (kept inline)

**CONSTRUCTION REVIEW-34-R1 (2026-11-11) is an internal qualification closeout;
it is uncommitted, unreleased, not pushed and not independently reviewed.** It
makes no production change. It reconciles the CR33/CR34 checkpoint counts
(CR33 payload 3,239/461,127,866; CR34 payload 3,120/156,913,552; the difference is
the 129-file staged engine and five pytest-cache files, not source), re-verifies
the unchanged CR34 candidate (`925DE29B…`, 344,967,239 bytes; manifest,
checksums and 129-file engine match), confirms the production identity is the
correct `Teikningayfirferð` (the `Teikningayfirð` spelling occurs only in a
historical typo warning), and independently verifies frozen OCR Job containment:
the frozen parent owns a Windows Job, `bim_bridge.exe --ocr-inference-worker` is
inside it and the parent is not, and the worker terminates on the 90 s deadline,
on Job handle close and on parent death with no orphan. The two Tauri/NSIS build
failures occurred after a successful Rust compile but their precise error was
not retained; packaging determinism remains **NOT PROVEN** and any rebuild
requires explicit owner authorization and a new qualification id. The Stage 3
real-OCR case remains a long bounded workload under a test-runner per-file cap
(runner default 900 s; CR34 used 600 s), not an unbounded production hang; the
two Verkís cases remain deterministic fail-closed identity refusals and no test
was weakened. **Installed acceptance remains BLOCKED** because no genuinely
isolated disposable Windows environment exists; do not install on the owner's
working computer, distribute, push, tag or alter MAIN/PILOT/USB. See
`CONSTRUCTION_REVIEW_34_R1_FROZEN_CANDIDATE_CLOSEOUT.md` and
`CONSTRUCTION_REVIEW_34_R1_ISOLATED_WINDOWS_ACCEPTANCE_HANDOFF.md`. The single
next owner decision is to authorize and provide that isolated environment. The
eventual production application remains the real `Teikningayfirferð`, not a
BETA/PILOT-labelled product.
