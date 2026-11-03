# FULL SYSTEM INTEGRITY AND RECOVERY REPORT

**Date:** 2026-11-03  
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`  
**Branch:** `review/stage3-source-freeze-2026-10-23`  
**HEAD:** `5689b37d6dad829d8a03f11aa3326315e362c730`  
**Audited source identities:** current HEAD; final-pilot build `91dabe1eea562c6c68a54c7bd1a13b6baf81b265`; 0.8.3 source `18d9c82badf93202691816985b6ee2e37e61a945`  
**Audit class:** read-only builder/auditor self-review. **Not an independent review or certification.** No installer was built, installed, distributed, or pushed; MAIN and production data were not modified.

---

## Executive summary

1. **OCR is still fully present in the current source.** The native-first extraction, OCR policy, RapidOCR/ONNX adapter, model manifest/approval, OCR provenance, OCR engineering-evidence admission, and OCR-assisted V1 comparison paths all exist and are tested. `419` focused Python tests passed, including OCR, offline full review, cross-view, cross-revision, reporting, assistant, and recovery tests.
2. **OCR is absent from the 0.5.3 DEV installer because that artifact was deliberately built native-only.** `finalpilot1` has `qualification_ocr: false`, `native_isolation.mode = native-only`, `marker_present = false`, `ocr_models_present = false`, and `78` engine files. It also omitted the bundled offline WebView2 runtime (`webviewInstallMode: skip`). This is a packaging omission, not a source deletion.
3. **The frozen native-only engine proves the omission directly.** Running the staged engine that matches the final-pilot manifest hash (`B9C4A913…`) with `ocr-status --offline-full-review` returned `frozen_build_ocr_not_qualified` and `available: false`.
4. **Nothing in the OCR or core pipeline was deleted after 0.8.3.** `git diff --diff-filter=D 18d9c82..HEAD` returns zero files. The OCR modules are unchanged except `ocr_integration.py` gaining the WP8-R page-time budget. The model bundle hashes in the current source exactly match the 0.8.3 marker.
5. **The release-channel OCR build path is valid at HEAD, but only with the correct freeze environment.** `build_release.ps1 -ValidateOnly -ReleaseOcr -OfflineWebView2` succeeds with `.venv-ocr` (PyInstaller 6.22.3, hooks-contrib 2026.9, numpy 2.5.4). The default Windows Store Python is refused because it has hooks-contrib 2026.8.
6. **The 0.5.3 code line has already carried a working installed OCR artifact.** The earlier `wp8r-2026-10-31` 0.5.3 qualification candidate (`ad8ead8`) had `128` engine files, `-QualificationOcr`, verified models, and installed OCR completing 4/4 OCR pages on the real 44-sheet corpus. That engine hash (`87ACC4D…`) was later quarantined by Defender; that is a distribution/security problem, not an OCR-code regression.
7. **All previously accepted core capabilities remain in source.** No files were removed. Cross-view and cross-revision comparison are reachable through the normal detect/full-review path. OCR is reachable when the build contains the qualifying payload. Grid-axis classification and cross-page grid correspondence are implemented but **not reachable from the production UI or normal analysis pipeline**; they are read-only test/snapshot capabilities.
8. **The current 0.5.3 DEV artifact is suitable for native drawings only.** It cannot read image-only pages at all (OCR unavailable), and mixed collections are limited to their native pages. A source build with OCR can read scanned text and title blocks, but image-only pages still cannot produce engineering comparisons unless a separately native-corroborated chain exists; the real image-only corpora produced zero. This is an evidence limitation, not a software failure.
9. **0.8.3 and current source are the same engineering system, not competing systems.** Current source adds substantial accepted work (rotation geometry, subject-association corrections, cross-drawing binding, reports truth, deterministic assistant, recovery, read-only grid evidence). The only capabilities 0.8.3 has that the current *artifact* lacks are bundled OCR and bundled WebView2.
10. **Recovery is bounded and does not require an architecture change.** The minimal successor is a clean build from current source with `-ReleaseOcr` and `-OfflineWebView2`, followed by isolated installed acceptance. The main risks are packaging/toolchain discipline, data re-indexing after version bumps, and the unsigned/Defender distribution gate.

**Verdict: GO for bounded integration recovery. NO-GO for treating the 0.5.3 DEV installer as the successor, and NO-GO for claiming full-system release parity before a combined OCR/WebView2 artifact passes installed acceptance and independent review.**

---

## 1. Decision answers at a glance

| # | Question | Answer | Basis |
|---|---|---|---|
| 1 | Is OCR still fully integrated in current source? | **YES** | Full chain present; 419 focused tests pass; model hashes match 0.8.3; release OCR build plan validates. |
| 2 | Why is OCR absent from the 0.5.3 DEV installer? | **Deliberate native-only packaging omission** | `finalpilot1` manifest `qualification_ocr: false`, 78 files, no marker/models; frozen `ocr-status` returns `frozen_build_ocr_not_qualified`. |
| 3 | Are all previously implemented core capabilities still reachable? | **YES in source; PARTIAL in the artifact** | Zero deleted files; OCR/WebView2 not packaged in finalpilot1; grid modules are read-only and not wired to UI. |
| 4 | What functions/dependencies are missing or regressed? | **No source functions removed. Artifact lacks OCR runtime/models/marker and WebView2.** | `git diff --diff-filter=D` = 0; spec excludes OCR packages; Tauri config uses `skip`. |
| 5 | Is the current system suitable for native, scanned and mixed PDFs? | **Native: yes. Scanned: OCR text/title-block/advisory; comparison only with a native-corroborated chain (real image-only corpora: 0). Mixed: native pages compare, scanned pages advisory.** | OCR eligibility/admission code; 0.8.3 image/mixed results; 0.8.3 `03-ocr` fixture 1 OCR-assisted; WP8-R 0/0 OCR comparisons. |
| 6 | What does 0.8.3 do that current source cannot? | **Nothing at source level. At artifact level: bundled OCR and bundled WebView2.** | 0.8.3 manifest: 128 files, `-ReleaseOcr`, offline WebView2; current staged engine: 78 files, no OCR. |
| 7 | What accepted improvements does current source add? | Rotation geometry, subject-binding corrections, cross-drawing binding, relationship truth, reports, assistant, recovery, read-only grid evidence. | Commit log and module/version evidence. |
| 8 | What bounded work is needed for a complete successor? | **One combined build (OCR + WebView2) + isolated installed acceptance + upgrade test + security/review gate.** | Build plan validates at HEAD; no code restoration required. |
| 9 | What tests establish safe parity and improvement? | 116/44 native, image-only 116/17184, mixed, rotated; frozen OCR inference; installed Save As/stop-resume/restart/upgrade; packaging guards. | Existing 0.8.3/WP8-R evidence plus current test results. |
| 10 | Which claims remain unverified? | Combined HEAD artifact, installed OCR at HEAD, current 116-sheet rerun, grid UI, genuine upgrade, signing/Defender for the new hash, independent review. | See §14. |

---

## 2. Method and evidence actually used

### 2.1 Read-only checks run

| Check | Result |
|---|---|
| Repository status before/after audit | Clean; no source changes made by this audit. |
| `git diff --diff-filter=D --name-only 18d9c82..HEAD` | **0 deleted files.** |
| `git diff --stat 91dabe1..HEAD -- bim_review_engine desktop build_release.ps1` | **Empty**; the five post-build commits are documentation/evidence only. |
| Staged engine hash | `B9C4A913ACAB5AED9DD7EBA6362096AD865E397DF3A24D7F33F2E4E3224370EC` — matches finalpilot manifest. |
| Frozen engine `ocr-status --offline-full-review` | `available: false`, `qualification_authorized: false`, reason `frozen_build_ocr_not_qualified`. |
| Frozen engine `review-assistant-info` | Version `1.3.0`; `model_required: false`, `network_required: false`; 17 intents. |
| Focused Python suite (22 files) | **419 passed** in 160.47 s. |
| `npm run typecheck` | Passed. |
| `npm run test:analysis` | Passed. |
| `npm run test:assistant-context` | Passed. |
| `cargo test` | **170 unit + 3 integration passed; 1 ignored.** |
| `qualification.tests.ps1` | All scenarios passed. |
| `ocr_packaging.tests.ps1` | All six scenarios passed. |
| `build_release.ps1 -ValidateOnly -ReleaseOcr -OfflineWebView2` with `.venv-ocr` | Plan written successfully at source HEAD. |
| Same validation with default Store Python | Refused: hooks-contrib 2026.8; OCR freeze requires 2026.9. |

### 2.2 Evidence classes used in this report

- **PROVEN:** read directly from source/artifacts or executed in this audit.
- **RECORDED:** from a preserved build manifest, handoff record, or snapshot; not independently reproduced here.
- **UNVERIFIED:** not executed or not observable in the available evidence.

### 2.3 Deliberate limits

- No installer was built or installed.
- The 0.8.3 installer payload was not extracted in this audit; its composition is taken from the preserved 0.8.3 build manifest and packaged-engine verification record.
- The 44-sheet/116-sheet real corpora were not re-run in this audit. Their numbers are **RECORDED** from preserved evidence.
- No independent adversarial review of the combined HEAD system was performed.

---

## 3. Artifact comparison: 0.8.3 vs 0.5.3 DEV vs current source

| Property | 0.8.3 release | 0.5.3 finalpilot1 DEV | Current source (HEAD) |
|---|---|---|---|
| Source commit | `18d9c82badf93202691816985b6ee2e37e61a945` | `91dabe1eea562c6c68a54c7bd1a13b6baf81b265` | `5689b37` (build inputs identical to `91dabe1`) |
| Product identity | `Teikningayfirferð` / `is.bimreview.teikningar` | `Teikningayfirferð DEV` / `is.bimreview.teikningar.dev` | Tauri config still says `0.5.3`; identities are build-time overlays |
| Channel / mode | release / installed | qualification / installed | source |
| Installer | 338,214,634 bytes | 49,568,551 bytes | — |
| Installer SHA-256 | `EB3B10D0…1B935A` | `FD96C978…654B702` | — |
| Engine files | **128** | **78** | Build-dependent |
| Engine SHA-256 | `ECA05D8B…B60311` | `B9C4A913…4370EC` | Staged engine matches finalpilot |
| OCR state | **available**, qualification-authorized, models verified | **unavailable**, no marker, no models | Code and models present; build gate decides |
| OCR engine/runtime | RapidOCR 3.10.0 / ONNX Runtime 1.31.0 CPU | none packaged | Same pinned stack in `requirements-ocr.txt` and `manifest.json` |
| OCR models | det/rec/cls ONNX, composite `8300A3F6…` | none | Same three files; hashes verified in this audit |
| OCR marker | `_internal/bim_engine/ocr_models/QUALIFICATION_AUTHORIZED`, marker 1.1.0, `-ReleaseOcr` | absent | Written only by explicit build switch |
| WebView2 | bundled offline 1.3.303.7, 214,884,560 B | `skip` (not bundled) | Overlay available via `-OfflineWebView2` |
| Fresh-install self-contained | yes (WebView2 + OCR) | no for WebView2; no OCR | yes if built with both switches |
| Schema | 18 | 18 | 18 |
| Index rule | 2.7.0 | 2.7.4 | 2.7.4 |
| Annotation producer | 2.3.0 | 2.10.0 | 2.10.0 |
| V1 native comparison | 1.10.1 | 1.14.0 | 1.14.0 |

**Interpretation.** The 0.8.3 and 0.5.3 artifacts are not comparable as whole products: 0.8.3 is a self-contained OCR-capable release; finalpilot1 is a native-only DEV qualification candidate. The 288,646,083-byte installer size gap is mostly the 214,884,560-byte WebView2 offline installer plus the compressed OCR runtime/model payload. Current source contains the 0.8.3 OCR stack and the later improvements. The only missing element in the current *artifact* is packaging.

---

## 4. Capability inventory

Status key: **YES** = present/reachable; **PARTIAL** = present but limited; **NO** = absent; **READ-ONLY** = present but cannot write comparisons/findings or is not wired to UI; **DEV-ONLY** = explicit development flag; **UNVERIFIED** = not executed in this audit.

### 4.1 Core extraction and OCR

| # | Subsystem | Source implementation evidence | Production UI reachability | 0.8.3 artifact | 0.5.3 finalpilot artifact | Verification | Notes |
|---|---|---|---|---|---|---|---|
| 1 | Native PDF extraction and vector geometry | `extraction.py::extract_page`, `_extract_vector_geometry`, `PageCoordinateFrame`, `page_frame_size`; `indexing.py::IndexingController.index_page` | YES — `jobs.rs::pipeline_args` → `pipeline --step extract` | YES (unrotated); rotated vector geometry added after 0.8.3 | YES | 419 focused tests; 0.8.3 packaged 116/44; current 44 baseline recorded | Rotated pages preserved in unrotated CropBox frame; WP2A extractor 2.2.0. 0.8.3 skipped rotated vector geometry. |
| 2 | OCR selection and fallback | `ocr_policy.py::assess_page`, `native_sufficiency`, `region_need`, `plan_ocr`; `ocr_integration.py::_page_signals`, `_planned_regions` | YES when full review requests OCR; build gate applies | YES | **NO at runtime** | `test_ocr_policy.py`, `test_ocr_integration.py`; WP8-R installed 4/4 pages | Native-first, region-based; title block + image regions; page time budget 300 s. |
| 3 | RapidOCR integration | `ocr_engine.py::RapidOcrBackend`, `OcrEngine`, `verify_models`, `initialize`, `doctor`, `recognize` | YES when OCR payload present | YES | **NO** | `test_ocr_engine.py`; 0.8.3 packaged OCR verified; frozen qualification inference `550` (Phase 1/1-S); WP8-R installed | Pinned RapidOCR 3.10.0; explicit local model paths, no downloads. |
| 4 | ONNX Runtime and packaged models | `ocr_models/manifest.json`; `ocr_model_approval.py`; `ocr_trust.py::evaluate_qualification`; `requirements-ocr.txt`; `bim_bridge.spec` | YES when OCR build | YES | **NO** | Model hashes verified; packaging guard tests pass | ONNX Runtime 1.31.0 CPU; three ONNX files; composite digest `8300A3F6…`. |
| 5 | OCR/native provenance and coordinate transform | `ocr_evidence.py::OcrObservation`, `observations_from_result`; `ocr_store.py`; `visual_rendering.open_page_frame`; `ocr_engine.py::pixel_to_pdf` | YES when OCR runs | YES | **NO** | `test_ocr_storage.py`, `test_ocr_integration.py` | Persists source/page/region/render/engine/model/confidence/polygon; inverse rotation/deskew; stored frame is unrotated CropBox. |

### 4.2 Engineering interpretation and comparison

| # | Subsystem | Source implementation evidence | Production UI reachability | 0.8.3 | 0.5.3 finalpilot | Verification | Notes |
|---|---|---|---|---|---|---|---|
| 6 | Dimension recognition and normalization | `dimension_annotations.py::detect_dimension_annotations`, `classify_candidate_text`, `_termination_corroborated_boundaries`; `tagged_dimensions.py::detect_tagged_dimension_evidence`, `detect_tagged_dimension_chains`; `dimension_interpretation.py` | YES — detect step | YES | YES | Q1–Q4 tests; 419 suite; 44 baseline | Q1 measures between real terminations; OCR numeric spans are exact-number only. |
| 7 | Engineering subject binding | `dimension_annotations.py::_mark_association`, `_member_profile_association`, `_view_heading_association`, `_inside_footprint`, `_footprint_near_edge`; `skill_dimension.py`; `native_dimension_comparison.py::_admitted_observations`, `_view_reference_subject_gate` | YES — detect step | YES | YES | Q1–Q5 tests; 44 baseline 55 subjects | Binding constraint: 1,602 supported annotations → 55 subjects on the 44-sheet reference. |
| 8 | Cross-view and cross-revision identity | `native_dimension_comparison.py::run_native_dimension_comparison`, `_run_cross_view_pass`, `_revision_pair_proof`; `cross_view_comparison.py::build_cross_view_inputs`, `compare_cross_view` | YES — detect step when comparison enabled | YES | YES | Core 3A/3B suites; 419 suite | Advisory type-level; fail-closed on missing/ambiguous printed identity; no revision chronology invented. |
| 9 | Cross-drawing grid correspondence | `grid_axes.py::classify_page_grid_axes`, `classify_run_grid_axes`; `grid_correspondence.py::build_grid_correspondence` | **NO** — no production caller in bridge, contract, Results, PDF or pipeline | NO (added later) | NO | Q10/Q12 tests and snapshot tools | Read-only: no comparison, finding, subject identity or sign-off. |
| 10 | Comparison qualification and refusals | `native_dimension_comparison.py::_comparison_record`, `_comparison_state`, `run_native_dimension_comparison`; `detection.py::DetectionController.detect` | YES | YES | YES | 419 suite; 0.8.3 334 comparisons; current 44 baseline 13 equal | Strict evidence; no admission rule relaxed. |
| 11 | Findings and evidence authority | `findings_store.py`; `visual_store.py`; `evidence_envelope.py`; `finding_provenance.py`; `review_contract.py` | YES — Results and Drawing Review | YES | YES | Focused reports/findings tests; finalpilot installed 8 findings | Current/stale is read-time; accepted human review preserved. |

### 4.3 User-facing system

| # | Subsystem | Source implementation evidence | Production UI reachability | 0.8.3 | 0.5.3 finalpilot | Verification | Notes |
|---|---|---|---|---|---|---|---|
| 12 | Results and PDF.js viewer | `desktop/src/views/nidurstodur.ts`; `teikningayfirferd.ts`; `desktop/src/pdf/viewer.ts`; commands `read_review_contract`, `read_source_pdf` | YES | YES | YES | finalpilot installed journeys; typecheck; layout tests | Two-pane evidence; PDF bytes resolved through engine identity/hash. |
| 13 | Reviewer decisions and persistence | `review_mutation.py::apply_review`; `storage.py::review_events` (`:989–1021`); `findings_store.upsert_finding` | YES | YES | YES | `test_phase5c_review.py`; finalpilot accepted review | Append-only event table; optimistic revision; re-detection preserves review columns. |
| 14 | Management and detailed reports | `report_pdf.py::build_review_report_pdf`; `commands.rs::generate_review_report`; `nidurstodur.ts::reportSection` | YES — native Save As | YES | YES | `test_core_reports_1_consistency.py`; finalpilot 8/27 pages | Report 1.5.9; current/stale separated; deterministic-first wording. |
| 15 | Deterministic assistant and chat context | `review_assistant.py::answer_question`; bridge `review-assistant`; `commands.rs::ask_review`; `assistant_context.ts` | YES — Results | **NO** (added after 0.8.3) | YES | 419 suite; finalpilot 5-turn; `model_required=false` | No model/provider/network; Icelandic answers, Icelandic/English questions; selected-record context. |
| 16 | Stop, resume, recovery and SQLite | `v2_durable.py::pause`, `recover`, `resume`; `run_liveness.py::RunLease`, `reconcile_run_status`; `jobs.rs`; `commands.rs` | YES — Stop/Resume; V2 Pause hidden in installed UI | PARTIAL (durable V2 ledger; worker lease added later) | YES | 170 Rust tests; 419 Python; finalpilot stop/resume/restart | Uncertain provider requests are never auto-replayed; `release-uncertain` has no UI. |
| 17 | Release packaging, dependencies, paths | `build_release.ps1`; `bim_bridge.spec`; `ocr_packaging.ps1`; `tauri.*.conf.json`; `paths.rs` | Build-time | YES (OCR + WebView2) | YES (native-only, WebView2 skip) | Packaging guards pass; release OCR plan validates | Must run OCR freeze from `.venv-ocr`; default Python is refused. |
| 18 | Offline behavior and provider isolation | `config.py` defaults; `v2_provider_boundary.py`; `vision.py`; `deepseek.py`; `local_vlm.py`; OCR modules have no network imports | YES | YES | YES | finalpilot 0 provider; 0.8.3 0 provider; 419 suite | Strict import audit currently has one known failure: `run_liveness.py` imports `socket` for `gethostname`; not a network call. |

---

## 5. OCR integration trace (actual production chain)

### 5.1 Call chain

```
User starts full review
  desktop/src/views/verkefni.ts::startFullReview
  → desktop/src/state.ts::startAnalysis (offline_full_review=true, ocr=true)
  → desktop/src-tauri/src/commands.rs::start_analysis
  → desktop/src-tauri/src/jobs.rs::JobManager::start / run_steps
  → jobs.rs::pipeline_args: --offline-full-review --native-dimension-comparison --offline-ocr
  → desktop/bridge/bim_bridge.py::_engine_config
  → bim_engine/offline_review.py::build_full_review_config
       ocr_experimental_enabled=true
       ocr_fusion_enabled=true
       ocr_engineering_comparison_enabled=true
       native_dimension_comparison_enabled=true
  → pipeline --step extract
       extraction.py::extract_page
       extraction.py::_extract_vector_geometry
  → pipeline --step index
       indexing.py::IndexingController.index_page
       ocr_feature.py::ocr_fusion_enabled  (build gate)
       ocr_integration.py::build_ocr_runtime
       ocr_integration.py::integrate_page_ocr
         ocr_policy.py::plan_ocr / _planned_regions
         visual_rendering.py::render_region
         ocr_engine.py::OcrEngine.recognize
         ocr_engine.py::OcrEngine.pixel_to_pdf (inverse rotation/deskew)
         ocr_evidence.py::observations_from_result
         ocr_store.py::start_run / upsert_region / save_result
         ocr_fusion.py::observation_to_span
         ocr_engineering_evidence.py::admitted_dimension_spans
         ocr_engineering_evidence.py::comparison_candidate_spans
       index_store.py: persist dimension_annotations / chains
  → pipeline --step detect
       detection.py::DetectionController.detect
       native_dimension_comparison.py::run_native_dimension_comparison
         _admitted_observations (include_ocr)
         _run_cross_view_pass
         _revision_pair_proof
       visual_store.py / findings_store.py: persist comparisons/findings
  → pipeline --step visual
       V2 native-equivalent path (include_ocr=False)
  → review_contract.py::build_review_contract
  → Results / PDF / deterministic assistant
```

### 5.2 OCR condition classification

| Option | Finding | Evidence |
|---|---|---|
| A. Present and functional in source but omitted from DEV packaging | **This is the correct classification for the finalpilot artifact.** | Current source modules complete; 419 tests pass; finalpilot manifest `qualification_ocr: false`; frozen `ocr-status` unavailable. |
| B. Present but not correctly connected in production execution | **Not the primary condition.** The desktop full-review path does request OCR and forwards the flags. | `jobs.rs::pipeline_args`; `bim_bridge.py::_engine_config`; `commands.rs::start_analysis`. |
| C. Partially regressed | **No source regression found.** OCR modules unchanged after 0.8.3 except the page-time-budget addition. | `git diff` for OCR modules; zero deleted files. |
| D. Intentionally unavailable only in native-only qualification builds | **Yes, for the packaged artifact.** A build without `-QualificationOcr`/`-ReleaseOcr` must fail closed and does. | `bim_bridge.spec`; `build_release.ps1`; `ocr_feature.py`; frozen `ocr-status` proof. |

### 5.3 Why the frozen engine refuses OCR

- `ocr_feature.py::is_frozen_build()` detects `sys.frozen`.
- `ocr_feature.py::_build_allows_ocr()` returns false unless `qualification_build_authorized()`.
- `qualification_build_status()` validates the marker, model bytes, licence/notice, allowlist, runtime components, and executable digest against `ocr_model_approval.py`.
- `resolve_ocr_model_dir()` refuses a frozen build when the bundled `ocr_models` directory is absent.
- `indexing.py` records the refusal as `ocr_execution_status = "unavailable"` and keeps native analysis valid.
- The UI shows an explicit `analysis.ocr.unavailable` warning with the engine reason.

**Direct proof:** running the staged finalpilot engine produced:

```json
{
  "state": "unavailable",
  "available": false,
  "reason": "frozen_build_ocr_not_qualified: The frozen engine has no bundled OCR model directory",
  "qualification_authorized": false,
  "models_verified": false,
  "backend_available": false
}
```

### 5.4 Shared OCR payload identity

Current source model hashes:

| Model | Bytes | SHA-256 |
|---|---:|---|
| `ch_ppocr_mobile_v2.0_cls_mobile.onnx` | 585,532 | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` |
| `PP-OCRv6_det_small.onnx` | 9,929,594 | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` |
| `PP-OCRv6_rec_small.onnx` | 21,234,383 | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` |

These exactly match the 0.8.3 build manifest marker. The 0.8.3 payload additionally contains ONNX Runtime binaries (`onnxruntime.dll`, providers shared DLL, pybind state, `cv2.pyd`), Pillow, OpenCV FFmpeg, RapidOCR YAML, and the qualification marker.

---

## 6. Why OCR is absent from the 0.5.3 DEV installer

### 6.1 Exact build evidence

From `dist/qualification/finalpilot1/build-manifest-qual-finalpilot1.json`:

| Field | Value | Consequence |
|---|---|---|
| `build_configuration.qualification_ocr` | `false` | No OCR collection requested. |
| `native_isolation.mode` | `native-only` | Post-freeze boundary asserts no OCR resources. |
| `native_isolation.marker_present` | `false` | Frozen OCR gate refuses. |
| `native_isolation.ocr_models_present` | `false` | No model payload. |
| `engine_files` | `78` | No OCR runtime/model files. |
| `build_configuration.tauri_config` | `tauri.qualification.conf.json` | DEV identity, qualification channel. |
| WebView2 | absent; config uses `webviewInstallMode: skip` | Not self-contained on a clean machine. |

### 6.2 Build mechanism

- `desktop/packaging/bim_bridge.spec` sets `OCR_PACKAGING` only when `BIM_OCR_PACKAGING` is truthy (`:41–43`).
- When false, it adds all 18 OCR runtime packages to `excludes` and asserts no `ocr_models`, `.onnx`, `QUALIFICATION_AUTHORIZED`, or `default_models.yaml` leaks (`:229–265`).
- `build_release.ps1` sets `BIM_OCR_PACKAGING=1` only for `$PackOcr`, which is true only for `-QualificationOcr` or `-ReleaseOcr` (`:302–317`, `:525–570`).
- Without OCR, it calls `Assert-NoOcrQualificationMarker` and `Assert-NativeOnlyFrozenEngine` (`:650–652`).

### 6.3 Prior 0.5.3 OCR proof

The earlier `wp8r-2026-10-31` candidate used the same 0.5.3 application version but was built from `ad8ead8` with `-QualificationOcr`:

| Evidence | Value |
|---|---|
| Engine files | 128 |
| Engine SHA-256 | `87ACC4D2…6C017A` |
| Marker | present, 1.1.0, `-QualificationOcr` |
| Installed OCR | 4 pages required, 4 completed; 4 regions; 63 OCR lines; 0 comparisons admitted from OCR |
| Image/mixed installed | 2-page image and 4-page mixed runs completed with OCR pages 2/2 |
| Provider requests | 0 |

This proves the 0.5.3 code line and packaging path can produce an OCR-capable installed artifact. It does not prove the finalpilot artifact, which omitted the payload.

**Important distribution caveat:** the WP8-R engine hash `87ACC4D…` was later quarantined by Defender (WP9/WP9-R). The finalpilot engine `B9C4A913…` scanned clean, but it has no OCR. A future combined OCR build will have a new hash and must be scanned and reviewed again.

---

## 7. Actual regressions and capability gaps

### 7.1 Code-level

| Finding | Classification | Evidence |
|---|---|---|
| Zero deleted files since 0.8.3 | **No source removal** | `git diff --diff-filter=D` count 0. |
| OCR modules unchanged except page-time budget | **No OCR regression** | `ocr_integration.py +24`; other `ocr_*.py` unchanged. |
| Cross-view/revision remain in the detect path | **Reachable** | `detection.py::detect` → `run_native_dimension_comparison`. |
| Grid classification/correspondence have no production caller | **Unreachable read-only capability** | Only imports are within the two grid modules; callers are tests/snapshot tools. |
| Local VLM is explicit-opt-in and not packaged | **DEV-only / unproven value** | `local_vlm.py`, `vlm_assist.py`; shell does not forward `--local-vlm`. |
| V2 Pause hidden in installed UI | **Deliberate release boundary** | `analysis.pause.v2Unsupported`; engine supports pause. |
| `release-uncertain` has no desktop command path | **Recovery control gap** | Bridge command exists; no Rust/UI path. |
| Strict no-network import audit fails | **Pre-existing test-policy failure** | `test_detection.py::test_package_has_no_network_or_ai_imports` flags `run_liveness.py: socket`; `socket.gethostname()` is local only. |

### 7.2 Artifact-level

| Missing from finalpilot1 | Root cause | Impact |
|---|---|---|
| RapidOCR/ONNX runtime | Build omitted `-QualificationOcr`/`-ReleaseOcr` | Image-only pages cannot be read. |
| Three ONNX models | Same | No OCR text/title-block extraction. |
| Qualification marker | Same | Frozen gate refuses even if models were copied in. |
| Bundled WebView2 | Build omitted `-OfflineWebView2` | Clean machine without WebView2 cannot start. |
| Release identity | Qualification channel/product identity | Not a replacement for 0.8.3. |

### 7.3 Versioning and upgrade

- The Tauri config version is `0.5.3`, lower than `0.8.3`, while the code is later. A successor release must use a new immutable version greater than `0.8.3` (for example `0.8.4`) and a release identity.
- Current `INDEX_RULE_VERSION` is `2.7.4` and tagged geometry extractor is `2.2.0`; a 0.8.3 database (2.7.0 / 2.1.0) will re-extract/re-index rather than reuse stale geometry.
- Schema remains 18; no destructive migration is expected, but the upgrade must be tested on a disposable copy of a 0.8.3 database.
- `allowDowngrades=false` is set; a successful upgrade must be planned with a higher version.

---

## 8. Persistence, recovery, and authority

| Concern | Evidence | Status |
|---|---|---|
| Append-only review history | `storage.py:989–1021` `review_events` with `BEFORE UPDATE`/`BEFORE DELETE` triggers | PROVEN in source |
| Human review preserved on re-detection | `findings_store.upsert_finding` does not touch `review_*` columns (`:285–308`) | PROVEN in source |
| Stale source withholds current confirmation without deleting review | `review_contract.py::_apply_source_freshness_stale` (`:3859–3898`) | PROVEN in source |
| V2 pause/recover/resume | `v2_durable.py::pause` (`:1051`), `recover` (`:1002`), `resume` (`:1314`) | PROVEN in source |
| Extraction worker lease | `run_liveness.py::RunLease` (`:259`), `reconcile_run_status` (`:347`) | PROVEN in source; Rust/Python tests pass |
| Stop is a kill + durable recovery, not a graceful pause | `commands.rs::stop_analysis`; `jobs.rs` calls `visual-recover` and `run-recover` | PROVEN in source; finalpilot installed stop/resume passed |
| Uncertain external request is not replayed | V2 recovery marks possibly-transmitted work `uncertain` | PROVEN in source; no UI release command |
| No production data touched by this audit | Repository tests only; temp OCR status directory | PROVEN |

---

## 9. Results, PDF.js, reports, and assistant usability

### 9.1 Results and evidence navigation

- Results is a read-only projection of the persisted review contract: `desktop/src/views/nidurstodur.ts::mountNidurstodur`, `summarySection`, `comparisonsSection`, `findingsSection`.
- Finding rows open the Drawing Review workspace through `openFindingInReview`; comparison rows open a two-pane PDF.js modal through `PdfPane` / `read_source_pdf`.
- PDF bytes are resolved by the engine (`resolve-file`), not read from an untrusted caller path. This preserves source identity and hash checks.

### 9.2 Reviewer decisions

- UI: `teikningayfirferd.ts::reviewPanel` / `saveReview`.
- Transport: `state.ts::saveReview` → `api.reviewFinding` → `commands.rs::review_finding` → `review_mutation.apply_review`.
- Authority: project/run/finding identity is revalidated in Rust and in the engine; the reviewer identity is derived server-side; `expected_revision` provides optimistic concurrency; finding update + `review_events` insert are one transaction.

### 9.3 Reports

- Management and detailed PDFs share `build_review_contract` data; `report_pdf.py::build_review_report_pdf` dispatches to `_management_body` or the detailed path.
- Current/stale separation is authoritative: stale comparisons are not presented as current; detailed report has a separate stale section.
- Finalpilot installed evidence: management 8 pages, detailed 27 pages, 0 stale, 0 evidence-unavailable images; report 1.5.9.

### 9.4 Deterministic assistant

- `review_assistant.py` imports no HTTP, socket, provider, or model package; it reports `model_required: false`, `network_required: false` (`ASSISTANT_VERSION 1.3.0`).
- The bridge builds the existing review contract and calls `answer_question`; the Rust command uses `spawn_blocking`.
- Context is revalidated against the exact project/run/finding/comparison in `assistant_context.ts`; stale or mismatched context is refused rather than answered project-wide.
- OCR-assisted findings flow into the contract as `PRODUCER_V1_OCR_ASSISTED` / `origin = v1_ocr_assisted_comparison`; report counts include `ocr_assisted_findings`; the assistant exposes OCR coverage and "why not compared" intents.
- Direct probe of the frozen engine returned 17 intents and `model_required: false`, `network_required: false`.

### 9.5 UI copy audit

| Observation | Assessment |
|---|---|
| Deterministic findings no longer attributed to AI | Corrected in current source (P4); report 1.5.9. |
| OCR unavailable reason | Truthful, but the raw engine reason (`frozen_build_ocr_not_qualified: ...`) is English technical text. This is a polish item, not a correctness defect. |
| Multiple incomplete/limitation notices | `summarySection` can show `modeNote`, `fixtureNote`, `localOnlyNote`, `nativeGapNote`, `coverageSection`, and `incomplete` in adjacent surfaces. They are consistent but repetitive. |
| `results.comparison.observations` calls `visual_observations` "raw AI observations" | Accurate for provider/model observations; not applied to deterministic V1/V2 comparisons. Keep, but consider explicit producer wording. |
| Assistant copy says no model/network | Matches code and probe. |
| OCR status UI | Uses `ocr-status` per project; shows available/unavailable and the 300 s page budget. Good. |

No UI change is required for integrity recovery. These are optional polish items after parity.

---

## 10. Engineering validation matrix

### 10.1 Preserved evidence (not re-run in this audit)

| Corpus / artifact | Source | Extracted | Interpreted | Subjects / comparisons | Findings | Provider |
|---|---|---|---|---|---|---|
| 0.8.3 · 116 native | `18d9c82` packaged engine | 116/116 pages, 116/116 identities | 3,279 annotations | **334** comparisons (330 V2 + 4 V1), all equal | 38 (20 R-B1, 18 R-D1) | 0 |
| 0.8.3 · 44 native 17184 | `18d9c82` packaged engine | 44/44 pages, 44/44 identities | 2,982 annotations | **9** equal V1 comparisons | 1 (R-H1); 43 open V2 questions | 0 |
| 0.8.3 · image-only 116 | `18d9c82` packaged engine | 5/5 identities, 65 OCR regions | 44 OCR advisory annotations | 0 eligible, 0 comparisons | 42 | 0 |
| 0.8.3 · image-only 17184 | `18d9c82` packaged engine | 5/5 identities, 65 OCR regions | 74 OCR advisory annotations | 0 eligible, 0 comparisons | 12 | 0 |
| 0.8.3 · mixed legacy | `18d9c82` packaged engine | 4/4 identities | 98 annotations (78 native + 20 OCR) | 0 eligible, 0 comparisons | 19 | 0 |
| 0.8.3 · mixed 17184 | `18d9c82` packaged engine | 3/3 identities | 64 annotations (20 native supported, 2 ambiguous, 42 OCR) | 0 eligible, 0 comparisons | 8 | 0 |
| 0.8.3 · rotated native 17184 | `18d9c82` packaged engine | 4/4 identities, 4/4 OCR title-block regions | — | 0 comparisons | 0 | 0 |
| 0.8.3 · `01-core3a` fixture | `18d9c82` packaged engine | 1 page | — | 2 cross-view comparisons | 2 | 0 |
| 0.8.3 · `02-core3b` fixture | `18d9c82` packaged engine | 3 pages | — | 4 comparisons (2 revision changes) | 5 | 0 |
| 0.8.3 · `03-ocr` fixture | `18d9c82` packaged engine | 2 pages, 1 OCR region | 12 annotations | 2 comparisons (**1 OCR-assisted**) | 2 | 0 |
| 0.8.3 · `04-ocr-verkis` fixture | `18d9c82` packaged engine | 4 pages, 4 identities | 0 ambiguity | 0 comparisons | 1 | 0 |
| WP8-R 0.5.3 OCR candidate | `ad8ead8` installed | 44/44 native; 4/4 OCR pages | 2,983 annotations | **13** equal V1 comparisons | 1 | 0 |
| WP8-R image/mixed | `ad8ead8` installed | image 2/2 OCR pages; mixed 2/2 OCR pages | — | 0 comparisons | 2 mixed | 0 |
| finalpilot 0.5.3 native-only | `91dabe1` installed | 32 synthetic pages | 8 findings | — | 8 | 0 |
| Current HEAD source | `5689b37` | 419 focused tests | — | 44 reference baseline recorded: 2,983 / 1,602 / 55 / 13 / 0 | 1 | 0 |

**Warning:** the 0.8.3 numbers are builder self-verification of the packaged engine, not independent certification. The 44-sheet current baseline is recorded in CORE-Q/RELEASE-P1/P4 documents; this audit did not rerun it. The 44-sheet annotation count moved from 2,982 (0.8.3) to 2,983 (current CORE-Q1 reference) because termination-geometry measurement added one supported observation; the accepted comparison outcome is unchanged.

### 10.2 Required validation for unseen drawing collections

| Class | What must be measured | Current status | Pass criterion |
|---|---|---|---|
| Native/vector PDFs, text present | Native chars/lines; annotations; supported annotations; subjects; comparisons; findings | 44-sheet and 116-sheet evidence exists; unseen collections unverified | No silent drop; extracted text reconciliation exact; subject/comparison counts reproducible |
| Image-only scanned PDFs | OCR pages/regions/lines; title-block identity; OCR annotations; comparison eligibility | 0.8.3/WP8-R evidence; 0 comparison-eligible | OCR pages complete; title block correct; zero comparisons unless native geometry/scale/subject corroborates |
| Mixed PDFs | Native vs OCR page split; identities; comparisons | 0.8.3/WP8-R evidence; 0 comparisons | Native pages retain native authority; OCR pages limited truthfully |
| Multiple layouts/title blocks | Title-block detection; ORC title-block hypothesis; identity correctness | Synthetic and 2 corpora only | Correct identity or explicit ambiguity; no filename-only identity |
| Dimension typography/geometry | Exact-number recognition; termination geometry; scale; units | Q1/Q4 tests; real 44 | Printed value and scale agree; refusals recorded |
| Cross-view relationships | View identity; same mark; scale; footprint; boundary | Core 3A tests; real 44 has no admitted cross-view pair | Only validated same-sheet pair; no whole-page fallback |
| Cross-revision relationships | Printed drawing number; revision; project; discipline; shared mark; source | Core 3B tests; real 44 has no admitted revision pair | No chronology invented; change is advisory; identity refusals explicit |
| Cross-drawing grid systems | Canonical axes; spans; scale; shared interval; relationship | Q10/Q12 read-only evidence; not in UI | Read-only classification; no comparison/finding/sign-off |
| Large multi-drawing collections | Runtime, memory, stop/resume, no duplicates | 116-sheet 0.8.3; current 116 not rerun | Same findings/IDs on resume; bounded runtime; no duplicate findings |
| Legitimately unsupported evidence | Explicit refusal reasons; coverage partial | Fail-closed rules exist | Refusal is truthful; no fabricated comparison; coverage says partial |

### 10.3 Information vs interpretation vs subject vs comparison

The system must keep these separate, and it does:

1. **Extracted:** native text/vector primitives; OCR lines/regions. OCR text is not written into `text_spans`; it lives in `ocr_*` tables and derived annotation provenance.
2. **Interpreted:** dimension annotations/chains, with basis and status.
3. **Subject identified:** element mark / profile / view heading / footprint / chain with native context.
4. **Comparison admitted:** only when direction, unit, scale, subject and evidence survive the comparator.
5. **Finding:** only when the comparison outcome and rule authority support it.

OCR-only numbers never become comparison-eligible without a native-corroborated chain. OCR cannot supply the mark, class note, unit, scale, footprint, leader or terminations.

### 10.4 Incorrect admissions/refusals

| Evidence | Before | After |
|---|---|---|
| CORE-Q5 synthetic scenes | 5 admitted; 2 incorrect bindings; 2 false discrepancies | 3 admitted; 0 incorrect; 2 true discrepancies; 1 equality; 9 correct refusals |
| CORE-Q2 competing marks | Nearest-mark promotion could claim `TYPELEVEL:U1` | Explicit `mark_refusal`; no comparison |
| CORE-Q3 view label | `V1` could be admitted as an element mark | View heading with local scale is a view label, not an element mark (real 44 unaffected) |
| 44-sheet reference | 2,983 / 1,602 / 55 / 13 / 0 / 1 | Row-identical after Q2–Q7 recorded checks |

These are **RECORDED** from the slice evidence. They are not a broad precision/recall measurement on unseen drawings.

### 10.5 Engineering value and time savings

**No general drawing-review coverage or time-saving claim is supported by this audit.** The defensible statement is:

- On the 44-sheet reference, current source deterministically finds 55 type-level subjects and 13 equal comparisons, with 1 finding, and explicitly refuses the rest.
- On 0.8.3's 116-sheet corpus, the packaged engine found 334 comparisons and 38 findings, but that is historical artifact evidence and has not been reproduced at HEAD.
- Image-only/mixed real collections yield OCR text/title-block evidence but **zero** admitted engineering comparisons. That is the real coverage limit.
- The 0.8.3 synthetic `03-ocr` fixture did admit **1 OCR-assisted comparison** (2 pages, 1 OCR region, 12 annotations, 2 comparisons total). This proves the OCR-assisted V1 path can operate end-to-end when a native-corroborated chain exists; it does **not** prove real scanned-drawing coverage.

Time savings can only be claimed after a controlled drafter pilot measures review time against the same drawings with and without the tool. That has not been done.

---

## 11. Bounded recovery plan

No broad refactoring is required. The source already contains the intended system. The recovery is ordered by dependency and release authority.

### R1 — Produce one combined successor build from HEAD

| Item | Detail |
|---|---|
| Root cause | Finalpilot1 was built native-only, omitting OCR and WebView2. |
| Reuse | Existing `build_release.ps1`, `bim_bridge.spec`, `ocr_packaging.ps1`, `.venv-ocr`, `tauri.webview2-offline.conf.json`, existing model bundle. |
| Action | Build from clean current source with `-Mode installed -Channel release -Version <new version greater than 0.8.3> -OfflineWebView2 -ReleaseOcr` (or `-Channel qualification -QualificationOcr` for a non-release qualification candidate). Run the freeze from `.venv-ocr` so hooks-contrib 2026.9 and numpy 2.5.4 match the approved toolchain. |
| Expected impact | Restores RapidOCR/ONNX/models/marker and bundled WebView2; one self-contained artifact. |
| Tests | Packaging guards; staged engine `ocr-status` must report `available`; frozen OCR inference test; 116/44 native regression; image-only/mixed; rotated; installed GUI journeys. |
| Risk to correctness | Low code risk; packaging/toolchain risk. The OCR admission rules are already fail-closed. |
| Release gate | **Required.** This is the core recovery item. |

### R2 — Verify data upgrade and re-index on a disposable 0.8.3 database copy

| Item | Detail |
|---|---|
| Root cause | Current `INDEX_RULE_VERSION 2.7.4` and tagged geometry 2.2.0 differ from 0.8.3's 2.7.0 / 2.1.0. |
| Reuse | Existing additive schema 18 and re-index/queue logic. |
| Action | Copy a 0.8.3 project database to an isolated root; run the current engine through extract/index/detect/visual; verify pages, findings, comparisons, accepted reviews and review history. |
| Expected impact | Proves upgrade without data loss or stale reuse. |
| Tests | Before/after counts; accepted review preserved; no duplicate findings; source hash/current status correct. |
| Risk | Re-index time; stale-source behavior. |
| Release gate | **Required.** |

### R3 — Installed acceptance on an isolated Windows profile/VM

| Item | Detail |
|---|---|
| Root cause | The combined artifact does not exist yet; prior installed evidence is split between 0.8.3 (OCR) and finalpilot1 (native-only). |
| Reuse | Existing installed-dev isolation (`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, `WEBVIEW2_USER_DATA_FOLDER`, `installed-dev` roots). |
| Action | Install to a disposable profile; run native, image-only, mixed; verify OCR pages/regions; verify Results, evidence, review, reports, assistant, Save As, stop/resume, restart, uninstall/retention. |
| Expected impact | Proves the one coherent system, not disconnected experiments. |
| Tests | The installed journey matrix in §10.2; zero provider responses; OCR status available; PDF export. |
| Risk | Host policy/Defender; WebView2 presence; native dialog automation. |
| Release gate | **Required.** |

### R4 — Security/distribution gate

| Item | Detail |
|---|---|
| Root cause | The product is unsigned; a prior OCR engine hash was quarantined by Defender. |
| Reuse | Existing build manifest/traceability; no exclusion or repack. |
| Action | Scan the new combined installer and installed engine; obtain organizational approval or code signing; submit a false-positive report if needed. Do not add exclusions. |
| Expected impact | Makes distribution possible; does not change engineering behavior. |
| Tests | Defender scan of installer + installed exe + engine; signature status; hash traceability to one commit. |
| Risk | New hash may be flagged even if code is unchanged. |
| Release gate | **Required for distribution**, not for technical integrity. |

### R5 — Independent adversarial review of the combined artifact

| Item | Detail |
|---|---|
| Root cause | No independent review of the combined HEAD + OCR + WebView2 system exists. |
| Reuse | Existing review evidence for bounded slices; new review must cover integration. |
| Action | Review the exact commit, installer hash, engine tree, OCR marker/models, installed evidence, and recovery behavior. |
| Expected impact | Converts builder self-verification into an independently reviewed release candidate. |
| Tests | Adversarial packaging/OCR/identity/recovery checks; installed denial paths. |
| Risk | Review may find defects; fix in a new commit, not by weakening guards. |
| Release gate | **Required** before release/distribution. |

### R6 — Optional post-parity improvements (not recovery blockers)

| Item | Detail |
|---|---|
| Grid correspondence UI | `grid_axes.py` / `grid_correspondence.py` are read-only and unwired. Wiring them into `review_contract`, Results and PDF would be a **new feature**, not restoration. Requires a new authorization and evidence that it improves reviewer decisions. |
| UI polish | Show the OCR refusal reason in Icelandic/user-friendly text; consolidate duplicate "incomplete" notices; make the producer label explicit for `visual_observations`. |
| VLM | Local VLM remains DEV-only and unproven; do not package or enable it as part of recovery. |
| Raster geometry | Image-only comparison requires a new deterministic raster line/termination detector with independent scale and subject evidence. This is a new engineering capability, not a bounded correction. |

---

## 12. Tests and verification status

### 12.1 Executed in this audit

| Suite | Result |
|---|---|
| Focused Python (OCR, offline Core 1/2, Core 3A/3B, Q1–Q12, reports, assistant, liveness) | **419 passed**, 160.47 s |
| Desktop TypeScript typecheck | Passed |
| Desktop analysis status contract | Passed |
| Desktop assistant context contract | Passed |
| Rust unit/integration tests | **170 passed + 3 integration passed; 1 ignored** |
| Qualification packaging guard tests | All scenarios passed |
| OCR packaging guard tests | All six scenarios passed |
| Release OCR build plan (`-ValidateOnly`) | Passed with `.venv-ocr` |
| Frozen native-only engine `ocr-status` | Unavailable, explicit refusal |
| Frozen assistant capability probe | 17 intents, no model/network |

### 12.2 Recorded from preserved evidence, not re-executed

| Suite / proof | Result |
|---|---|
| 0.8.3 packaged-engine suite | 8 cases, 0 failures, 0 provider responses |
| 0.8.3 packaged fixture smoke | Core 3A 2 cross-view comparisons; Core 3B 4 comparisons (2 revision changes); `03-ocr` 1 OCR-assisted comparison; `04-ocr-verkis` 0 comparisons |
| 0.8.3 full Python suite (`.venv-ocr`) | 2,517 passed / 30 skipped / 0 failed |
| 0.8.3 Rust tests | 171 passed / 1 ignored / 0 failed |
| Frozen OCR qualification inference (Phase 1/1-S) | Synthetic scanned value `550`, confidence 0.99999 |
| WP8-R installed OCR | 4/4 pages, 4 regions, 63 lines, 0 OCR comparisons |
| finalpilot installed journeys | 32 pages, 8 findings, assistant, stop/resume, restart, reports, Save As, 0 provider |
| finalpilot isolated Python suite | 2,886 passed / 9 skipped / 1 known failure / 0 errors |
| Current 44-sheet reference | 2,983 annotations / 1,602 supported / 55 subjects / 13 equal / 0 different / 1 finding |

### 12.3 Known test failure

`test_detection.py::test_package_has_no_network_or_ai_imports` fails because `run_liveness.py` imports `socket` to call `socket.gethostname()`. This is a local host identity call, not a network request. The test's strict allowlist does not exempt it. It is a pre-existing audit finding and does not create a provider/network path.

### 12.4 Not run in this audit

- Single-process full Python suite (known native access violation; per-file isolated suite is the supported runner).
- Real 44-sheet/116-sheet corpus re-run at HEAD.
- Installed GUI of a combined OCR+WebView2 artifact.
- 0.8.3 installer execution.
- Independent review.
- Defender scan of a future combined engine hash.

---

## 13. Answers to the ten decision questions

### 1. Is OCR still fully integrated in the current source?

**Yes.** The full chain exists: `ocr_policy` → `ocr_integration` → `ocr_engine` (RapidOCR/ONNX) → `ocr_evidence`/`ocr_store` → `ocr_fusion` → `ocr_engineering_evidence` → `dimension_annotations`/`tagged_dimensions` → `native_dimension_comparison` → `review_contract`/reports/assistant. The model hashes match 0.8.3; 419 focused tests pass; the release OCR build plan validates at HEAD.

### 2. Exactly why is OCR absent from the 0.5.3 DEV installer?

Because the finalpilot1 build was explicitly native-only. The manifest records `qualification_ocr: false`, 78 engine files, no marker, no models; `bim_bridge.spec` excludes OCR packages and asserts their absence; the build command did not include `-QualificationOcr` or `-ReleaseOcr`. It also did not include `-OfflineWebView2`. This is a packaging decision, not a source removal. The earlier WP8-R 0.5.3 candidate proves the same code line can carry OCR when built with `-QualificationOcr`.

### 3. Are all previously implemented core capabilities still reachable?

**In source: yes for the 0.8.3 core.** Zero files deleted; cross-view/cross-revision reachable; OCR reachable when the build contains the payload; native/dimension/subject/comparison/findings/Results/review/reports/recovery intact. **In the finalpilot artifact: no** for OCR, and **no** for bundled WebView2. Grid classification/correspondence is implemented but not reachable from the production UI or normal analysis pipeline; it is read-only test/snapshot capability.

### 4. What functions or dependencies are actually missing or regressed?

- **Source:** no deleted functions/files; no known OCR regression. OCR modules unchanged except the page-time budget.
- **Artifact:** missing RapidOCR/ONNX runtime binaries, three ONNX models, qualification marker, and bundled WebView2.
- **Reachability gap:** grid modules have no production caller; local VLM not packaged; V2 Pause hidden; `release-uncertain` has no UI.
- **Test gap:** strict no-network import audit fails on `run_liveness.py: socket` (local hostname only).

### 5. Is the current system suitable for native, scanned and mixed PDFs?

- **Native/vector:** yes, subject to the documented subject-association limit.
- **Scanned/image-only:** OCR text/title-block/advisory evidence only. **No engineering comparison on the real image-only corpora** because no admitted native geometry, scale and subject binding exists. The synthetic `03-ocr` fixture demonstrates that an OCR-assisted comparison can occur when a native-corroborated chain exists; that is not general scanned coverage. Current finalpilot1 cannot run OCR at all.
- **Mixed:** native pages can be compared; scanned pages contribute OCR evidence only. Current finalpilot1 leaves scanned pages unread.
- **0.8.3 comparison:** same fundamental image-only limitation; its OCR runs and produces advisory annotations, with 0 comparison-eligible rows on both real image corpora.

### 6. What does the 0.8.3 release do that the current source cannot?

**At source level: nothing.** The 0.8.3 OCR stack and model bundle are present in current source. **At artifact level:** 0.8.3 bundles OCR and WebView2 and can run scanned/mixed; finalpilot1 cannot. Current source can regain that by building with `-ReleaseOcr -OfflineWebView2`.

### 7. What accepted improvements does the current source add?

- WP2A rotation-aware native geometry (extractor 2.2.0).
- WP2B member-profile subject binding.
- CORE-Q1 termination-geometry measurement and view-extent separation.
- CORE-Q2 competing-mark refusal.
- CORE-Q3 contextual view-label classification.
- CORE-Q4 geometric footprint-side recovery.
- CORE-Q5 printed view-reference subject binding.
- CORE-Q6 value-independent view-reference projection.
- CORE-Q7 comparison relationship truth.
- CORE-Q10/Q11/Q12 read-only grid-axis classification/correspondence.
- WP6/CORE-AI-6/6R/7/8 deterministic Results assistant, selected-record context, responsiveness and cache safety.
- CORE-REPORTS-1/P4 report truth and deterministic-first wording.
- WP8-R extraction worker lease, recovery, bounded OCR page time.
- WP1 OCR-assisted project metadata; WP4A/WP4B local VLM (unproven value, not packaged).

### 8. What exact bounded work is needed to produce a complete successor?

1. Build one combined artifact from clean HEAD with `-OfflineWebView2 -ReleaseOcr` (or `-QualificationOcr` for a qualification-only candidate) using `.venv-ocr`.
2. Verify the staged engine: 128-file OCR payload, marker, model hashes, `ocr-status available`, frozen OCR inference.
3. Test upgrade/re-index on a disposable 0.8.3 database copy.
4. Run the full installed acceptance matrix (native, image-only, mixed, rotated; Results; evidence; review; reports; assistant; Save As; stop/resume/restart; uninstall retention).
5. Resolve signing/Defender/policy gate.
6. Obtain independent adversarial review of the combined artifact.
7. Only then consider optional grid UI or raster-geometry work.

**No source restoration is required.** The work is packaging, data migration, installed acceptance, and release authority.

### 9. What tests are needed to establish safe release parity and improvement?

- Packaging: `qualification.tests.ps1`, `ocr_packaging.tests.ps1`, `installer_hooks.tests.ps1`, `workspace_paths.tests.ps1`, release publish tests.
- Frozen engine: marker/model/executable binding; `ocr-status`; real OCR inference; missing/corrupt/forged model failures; native-only exclusion.
- Source: 419 focused tests; the isolated full suite via `run_suite_isolated.py`; single-process suite remains unsupported.
- Real corpora: 116 native, 44 native, image-only 116/17184, mixed legacy/17184, rotated native; record extracted/interpreted/subjects/comparisons/findings and refusals.
- Installed: launch/import/project/full review, OCR pages, Results, evidence navigation, accepted review, reports, assistant, Save As, stop/resume, restart, upgrade, uninstall.
- Offline: local TCP canary or equivalent; zero provider responses; zero external connections.
- Security: Defender scan of installer, main exe, engine; signature status.
- Regression: before/after counts; no duplicate findings on resume; accepted reviews preserved; stale source not current.

### 10. Which claims remain unverified?

- A combined HEAD artifact with OCR and WebView2 does not exist.
- Installed OCR on HEAD has not been run.
- The 44-sheet current HEAD baseline was not re-run in this audit; it is recorded evidence.
- The 116-sheet current HEAD baseline was not re-run.
- The 0.8.3 installed-GUI operation, native Save As, and in-place upgrade were explicitly **NOT VERIFIED** in the preserved 0.8.3 handoff record; only the packaged engine was verified.
- Grid correspondence is not reachable from Results/PDF.
- Genuine upgrade from 0.8.3, multi-page evidence navigation, V2 mid-pass UI stop, 300 s OCR budget expiry, and large-raster cancellation remain unverified on the final artifact.
- The single-process full Python suite was not run.
- No independent review of the combined system exists.
- Defender/signing status of a future combined OCR engine is unknown; the WP8-R OCR engine was quarantined, the finalpilot native engine was clean.
- No general drawing-review coverage or time-saving claim is established.

---

## 14. GO / NO-GO recommendation

### GO — bounded integration recovery

**The source is intact.** The intended architecture is already one coherent system: native extraction, local RapidOCR/ONNX, deterministic dimension/subject/comparison logic, evidence authority, Results/PDF.js, review persistence, reports, and the deterministic assistant. The release OCR build plan validates at HEAD. The only thing that removed OCR from the delivered DEV candidate was the native-only packaging switch.

**Bounded recovery means:**

1. Build one combined successor from clean HEAD with OCR and WebView2.
2. Prove it on the known native/image/mixed/rotated matrices and the installed journey matrix.
3. Prove upgrade/re-index on a disposable 0.8.3 database copy.
4. Close the signing/Defender/policy gate.
5. Obtain independent adversarial review.

### NO-GO — 0.5.3 DEV installer as the successor

Do **not** distribute, install over MAIN, or present `Teikningayfirferd-Setup-0.5.3-qual-finalpilot1-x64.exe` as the replacement. It is a DEV identity, native-only, has no OCR payload, and does not bundle WebView2. Its own decision record says it is not ready for OCR-enabled scanning production or general signed distribution.

### NO-GO — claiming full-system parity before the combined artifact is accepted

Do **not** claim that the current artifact retains 0.8.3's OCR capability, general scanned-drawing coverage, or time savings. Those claims require the combined artifact and the installed validation described above.

**Final position:** the product should continue as **one engineering system**, not as a native-only subset and not as disconnected experiments. The shortest safe path is a packaging/integration recovery, not a rewrite or a new pipeline.

---

## Appendix A — Primary source/evidence index

| Area | Evidence |
|---|---|
| OCR gate and qualification | `bim_review_engine/bim_engine/ocr_feature.py` (`is_frozen_build`, `qualification_build_status`, `resolve_ocr_model_dir`, `ocr_fusion_enabled`, `ocr_build_refusal`) |
| OCR model trust | `ocr_model_approval.py`, `ocr_trust.py`, `ocr_models/manifest.json` |
| OCR engine | `ocr_engine.py` (`RapidOcrBackend`, `OcrEngine.verify_models`, `initialize`, `doctor`, `recognize`, `pixel_to_pdf`) |
| OCR policy | `ocr_policy.py` (`assess_page`, `native_sufficiency`, `region_need`, `plan_ocr`) |
| OCR integration/provenance | `ocr_integration.py` (`build_ocr_runtime`, `integrate_page_ocr`, `_planned_regions`, `_verified_source_snapshot`), `ocr_evidence.py`, `ocr_store.py` |
| OCR engineering admission | `ocr_engineering_evidence.py` (`admitted_dimension_spans`, `comparison_candidate_spans`, `enrich_annotation_provenance`), `ocr_fusion.py` |
| Native extraction | `extraction.py` (`extract_page`, `_extract_vector_geometry`, `PageCoordinateFrame`) |
| Dimension detection | `dimension_annotations.py` (`detect_dimension_annotations`, `_mark_association`, `_member_profile_association`, `_termination_corroborated_boundaries`), `tagged_dimensions.py` |
| Comparison | `native_dimension_comparison.py` (`run_native_dimension_comparison`, `_run_cross_view_pass`, `_revision_pair_proof`), `cross_view_comparison.py` |
| Grid (read-only) | `grid_axes.py` (`classify_page_grid_axes`, `classify_run_grid_axes`), `grid_correspondence.py` (`build_grid_correspondence`) |
| Findings/review | `findings_store.py`, `visual_store.py`, `review_mutation.py`, `storage.py` (`review_events`) |
| Contract/reports | `review_contract.py` (`build_review_contract`), `report_pdf.py` (`build_review_report_pdf`) |
| Assistant | `review_assistant.py` (`answer_question`), `desktop/src-tauri/src/commands.rs` (`ask_review`) |
| Recovery | `v2_durable.py` (`pause`, `recover`, `resume`), `run_liveness.py` (`RunLease`, `reconcile_run_status`), `desktop/src-tauri/src/jobs.rs` |
| Packaging | `build_release.ps1`, `desktop/packaging/bim_bridge.spec`, `desktop/packaging/ocr_packaging.ps1`, `desktop/src-tauri/tauri.*.conf.json` |
| 0.8.3 artifact record | `dist/phase6c/release/build-manifest-0.8.3.json`, `dist/handoff/installer-0.8.3-upgrade-from-0.8.2/` |
| finalpilot artifact record | `dist/qualification/finalpilot1/build-manifest-qual-finalpilot1.json`, `snapshots/final_pilot/acceptance-results.json` |
| WP8-R OCR artifact record | `dist/qualification/wp8r-2026-10-31/build-manifest-qual-wp8r-2026-10-31.json`, `snapshots/wp8r/installed-candidate.json`, `snapshots/wp9/ocr-coverage.json` |
| 0.8.3 packaged-engine results | `dist/handoff/installer-0.8.3-upgrade-from-0.8.2/PACKAGED_ENGINE_VERIFICATION.json`, `INSTALLER_083_FUNCTIONAL_HANDOFF.md` |

## Appendix B — Audit command summary

```text
git rev-parse --show-toplevel
git status --short
git diff --diff-filter=D --name-only 18d9c82..HEAD          -> 0 files
git diff --stat 91dabe1..HEAD -- bim_review_engine desktop build_release.ps1 -> empty
Get-FileHash desktop/src-tauri/engine/bim_bridge.exe        -> B9C4A913...
desktop/src-tauri/engine/bim_bridge.exe ocr-status --data-dir <temp> --offline-full-review
  -> available=false, reason=frozen_build_ocr_not_qualified
desktop/src-tauri/engine/bim_bridge.exe review-assistant-info
  -> version 1.3.0, model_required=false, network_required=false, 17 intents
.venv-ocr\Scripts\python -m pytest <22 focused files> -q -> 419 passed
npm run typecheck                                         -> passed
npm run test:analysis                                     -> passed
npm run test:assistant-context                            -> passed
cargo test                                                -> 170 passed + 3 passed; 1 ignored
desktop/packaging/qualification.tests.ps1                 -> passed
desktop/packaging/ocr_packaging.tests.ps1                 -> passed
build_release.ps1 -ValidateOnly -ReleaseOcr -OfflineWebView2 (with .venv-ocr) -> valid plan
build_release.ps1 -ValidateOnly -ReleaseOcr -OfflineWebView2 (default Python) -> refused (hooks 2026.8)
```

**No installer was produced. No production data, MAIN installation, USB, or browser session was touched.**
