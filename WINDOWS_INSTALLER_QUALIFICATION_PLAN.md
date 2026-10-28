# WINDOWS INSTALLER QUALIFICATION PLAN
## Core 3B checkpoint to a fully offline internal-test Windows installer

**Date:** 2026-10-27  
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`  
**Branch:** `review/stage3-source-freeze-2026-10-23`  
**Scope:** Secure the independently accepted Core 3B source scope, inventory the
existing installer architecture, and define the exact gates for a new fully
offline Windows internal-test installer. No product feature was implemented; no
installer was built or installed; nothing was pushed, merged, tagged or released.

> **Phase 1 update (2026-10-27).** The B1 OCR packaging prerequisite is now
> implemented in source and frozen-verified (synthetic fixtures) by
> `INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md`. A normal build remains
> native-only; an explicit `-QualificationOcr` freeze contains RapidOCR/ONNX
> Runtime CPU, OpenCV, Pillow and the pinned models, and writes the staged
> qualification marker. B2-B5 (frozen Core 3B installer run, qualification
> production shape, clean-machine/absent-WebView2/no-network install, native Save
> As/installed Results) remain open. The Phase 1 record is authoritative for the
> OCR packaging state; this plan's earlier "OCR absent" rows describe the
> pre-Phase-1 baseline.

> **Phase 1-R update (2026-10-27).** The two independently confirmed Phase 1
> defects are corrected in source and re-verified: (a) the frozen qualification
> marker is no longer accepted by filename — it is bound to a source-controlled
> compiled approval record, the actual model bytes/manifest/licence/allowlist and
> the staged executable; empty, forged, substituted, extra-resource and
> symlink/junction payloads are refused; (b) native-only freezes explicitly
> exclude OCR packages/data and are re-checked after staging, so both the default
> and OCR-enabled freeze interpreters produce native-only engines. Python/
> PyInstaller (and OCR hooks-contrib) are asserted before building, and
> `-QualificationOcr` is restricted to the qualification channel. See
> `INSTALLER_PHASE1R_AUTHORIZATION_AND_ISOLATION_CORRECTION.md` and
> `snapshots/installer_phase1r/`. B2-B5 remain open; no installer, release, push,
> tag, schema migration or installed-data change was made.

> **Phase 1-S update (2026-10-27).** The remaining Phase 1 blocker is corrected
> in source and frozen-verified: a qualified frozen engine now loads only the
> bundled approved OCR model directory. An explicit `--ocr-model-dir` that is
> not an absolute canonical path resolving to exactly that directory is refused
> before any OCR engine/inference; relative paths, `..` traversal,
> junctions/symlinks and alternate self-consistent bundles are refused. The
> loader re-verifies the manifest/model identities against the compiled approval
> record, closing the post-qualification check-then-use gap. Source development
> keeps the explicit override. A refusal records an explicit coverage limitation
> and preserves native Core 3A/3B/V2 analysis; no provider fallback occurs. See
> `INSTALLER_PHASE1S_MODEL_DIRECTORY_CORRECTION.md` and
> `snapshots/installer_phase1s/`. B2-B5 remain open; no installer, release, push,
> tag, schema migration or installed-data change was made.

> **Phase 2 update (2026-10-27).** The accepted Phase 1/1-R/1-S source is
> checkpointed locally. A distinct `-ReleaseOcr` packaging authority now permits
> the same approved OCR payload in `-Channel release -Mode installed` without
> reusing the development qualification channel or weakening the compiled
> approval/executable binding. The Phase 2 build record is
> `INSTALLER_PHASE2_WINDOWS_QUALIFICATION.md`. The clean release build produced
> the unsigned internal-test installer and verified the frozen engine, offline
> V2 and both PDF builders, but clean-machine installation and installed-GUI
> claims are **NOT VERIFIED**: no disposable Windows VM/profile is available.
> The explicit live-V2 provider action remains a pre-distribution boundary.

**Status vocabulary used in this plan**

- **PROVEN** — directly observed from source, persisted state, tests or the
  existing build tooling.
- **IMPLEMENTED** — present in source.
- **VERIFIED** — actually exercised in this assignment.
- **NOT VERIFIED** — requires a build, installed profile, clean machine or
  environment not exercised here.

---

## 1. Verified Core 3B checkpoint

### 1.1 Baseline and checkpoint identity

| Item | Value | Status |
|---|---|---|
| Parent committed HEAD (expected baseline) | `5a38828aea94c63271c8798a240475a480f9c58d` | **PROVEN** |
| Parent tree (expected baseline) | `1cb22145a87732e93533eb29441ca91b6809893c` | **PROVEN** |
| Accepted Core 3B checkpoint commit | `6addeb3bfb2ba3b9708217e946a308b55bc651e8` | **PROVEN** |
| Checkpoint tree | `0199b7fc8a476fc50c031696f0ecfc66de3ea86a` | **PROVEN** |
| Branch | `review/stage3-source-freeze-2026-10-23` | **PROVEN** |
| Working tree at checkpoint | clean after commit | **PROVEN** |
| Push / merge / tag / release | none | **PROVEN** |

The checkpoint contains 109 files: the accepted modified sources,
documentation, tests, phase/acceptance records, and the synthetic evidence
snapshots (including the report PDFs that the existing `.gitignore` excludes by
default, force-added explicitly as synthetic evidence). No database, log,
installer, archive, credential, production drawing or client material is
staged or committed.

### 1.2 Accepted source versions present in the checkpoint

| Constant | Value | Location |
|---|---|---|
| `CONTRACT_VERSION` | `1.24.0` | `bim_review_engine/bim_engine/review_contract.py` |
| `REPORT_VERSION` | `1.5.5` | `bim_review_engine/bim_engine/report_pdf.py` |
| `SCHEMA_VERSION` | `18` | `bim_review_engine/bim_engine/constants.py` |
| `INDEX_RULE_VERSION` | `2.6.0` | `bim_review_engine/bim_engine/constants.py` |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | `1.8.0` | `bim_review_engine/bim_engine/native_dimension_comparison.py` |
| `CROSS_REVISION_ADAPTER_VERSION` | `1.2.0` | cross-revision adapter |
| `SKILL_DIMENSION_CONSISTENCY_VERSION` | `1.7.0` | `bim_review_engine/bim_engine/constants.py` |
| `COVERAGE_VERSION` | `1.6.0` | coverage projection |
| `ENGINE_VERSION` | `0.4.0` | `bim_review_engine/bim_engine/constants.py` |

These values match the final Core 3B-P independent acceptance
(`CORE3BP_FINAL_INDEPENDENT_ACCEPTANCE.md`, §1 and §4).

### 1.3 Verification performed at checkpoint time

| Suite | Result | Status |
|---|---|---|
| `tests/test_core3b_cross_revision.py` + `test_core3bf_resume_phase.py` + `test_core3bp_pdf_truth.py` | **58 passed** (39 + 2 + 17) | **VERIFIED** |
| Neighboring Core 3A / Core 2 / V2 / provenance suites | **83 passed** | **VERIFIED** |
| Full Python suite | **not completed inside this checkpoint window**; the implementer record (not independently re-run in the final acceptance) is 2406 passed / 14 skipped | **NOT VERIFIED here** |
| Desktop `npm run typecheck` | clean | **VERIFIED** |
| Desktop `npm run test:layout` | 115/115 checks passed | **VERIFIED** |
| Desktop `npm run test:review-status` | 13 scenarios OK | **VERIFIED** |
| Desktop `npm run test:analysis` | 5 states OK | **VERIFIED** |
| Desktop `npm run test:localization`, `test:analysis-copy` | passed | **VERIFIED** |
| Rust `cargo test` | 168 + 3 passed, 1 ignored | **VERIFIED** |
| Packaging guards (`workspace_paths`, `release_publish`, `qualification`, `offline_installer`, `toolchain`) | all passed | **VERIFIED** |

The checkpoint is a local source checkpoint. It is not a build, an installation,
a release, or evidence that the current HEAD has been frozen and run as an
installed application.

---

## 2. Existing installer architecture and retained components

The repository already has a production-shaped Windows packaging path. The
internal-test installer must extend it, not replace it.

### 2.1 Retained architecture

| Layer | Existing implementation | Retain / change |
|---|---|---|
| Desktop shell | Tauri 2, Windows GNU target, WebView2 | Retain |
| Windows installer | NSIS setup produced by Tauri, `currentUser`, no admin | Retain |
| Offline runtime | Microsoft WebView2 Evergreen Standalone Installer embedded via `-OfflineWebView2` | Retain |
| Python engine | PyInstaller **onedir** `bim_bridge.exe`, staged under `desktop/src-tauri/engine/` and bundled as the Tauri `engine` resource | Retain; extend only for OCR |
| Rust ↔ Python boundary | `desktop/src-tauri/src/bridge.rs` launches the frozen engine; JSON envelopes; environment scrubbing | Retain |
| Data roots | Release: `%LOCALAPPDATA%\Teikningayfirferd`; DEV qualification: `%LOCALAPPDATA%\Teikningayfirferd-DEV` | Retain |
| Persistence | SQLite, schema v18, additive atomic migrations | Retain; no migration change |
| PDF | PyMuPDF-based report builder with bundled branding/presentation assets | Retain |
| Build integrity | source-root guard, clean-release gate, staging/tree hashes, manifest, atomic publication | Retain |
| Qualification channel | side-by-side DEV identity with its own data root | Retain for local smoke only; not acceptance-grade for Core 3B (see §4.3) |

### 2.2 Build channels and identity

The existing build script exposes two channels
(`desktop/packaging/qualification.ps1`, `build_release.ps1`):

| | release | qualification |
|---|---|---|
| Output | `dist\phase6c\release\` | `dist\qualification\<id>\` |
| Installer | `Teikningayfirferd-Setup-<ver>-x64.exe` | `Teikningayfirferd-Setup-<ver>-qual-<id>-x64.exe` |
| Identity | release (`is.bimreview.teikningar`) | DEV (`is.bimreview.teikningar.dev`, `TeikningayfirferdDEV.exe`) |
| Data root | `%LOCALAPPDATA%\Teikningayfirferd` | `%LOCALAPPDATA%\Teikningayfirferd-DEV` |
| Version stamp | optional `-Version` | committed version unchanged |
| Release namespace | yes | never |
| Tag/publication | by release procedure | never |

The release channel refuses a dirty working tree; the qualification channel
accepts a dirty tree and is explicitly a development artifact. The checkpoint
is clean, so either channel is technically buildable, but see §4.3 for why the
release channel is required for a production-shaped Core 3B acceptance.

---

## 3. Packaging capability inventory with code evidence

### 3.1 Capability matrix

| # | Capability | Code / evidence | Classification |
|---|---|---|---|
| 1 | Tauri bundle configuration | `desktop/src-tauri/tauri.conf.json` (`bundle.active=false` base); `tauri.installer.conf.json` (`active=true`, `targets=["nsis"]`, resources `engine/`); `tauri.qualification.conf.json` (DEV identity) | **Implemented and verified in frozen execution** |
| 2 | Windows installer format and build script | NSIS via Tauri; `build_release.ps1` (validate, stamp, freeze, stage, build, publish); `desktop/packaging/*.ps1` | **Implemented and verified in frozen execution** (Phase 29 installed DEV; 0.7.7/0.7.9 artifacts built) |
| 3 | Release source cleanliness and publication integrity | `desktop/packaging/workspace_paths.ps1` source-root guard and dirty-tree gate; `release_publish.ps1` journal recovery | **Implemented and verified** (packaging suites) |
| 4 | Qualification / side-by-side isolation | `Assert-InstallationIsolation` in `desktop/packaging/qualification.ps1`; `desktop/src-tauri/build.rs`; `desktop/src-tauri/src/paths.rs` | **Implemented and verified offline**; actual DEV install exercised in Phase 29; current HEAD not installed |
| 5 | Self-contained offline WebView2 | `tauri.webview2-offline.conf.json`; `-OfflineWebView2`; `Assert-OfflineWebView2Config`; `Get-WebView2NsisEvidence` | **Implemented and verified in installed DEV** on a host with WebView2; absent-runtime/no-network branch **NOT VERIFIED** |
| 6 | Rust application packaging | `desktop/src-tauri/Cargo.toml` (Windows GNU only), `build.rs` distribution selection, `mainBinaryName`, release identity | **Implemented and verified in frozen execution** |
| 7 | Python engine packaging | `desktop/packaging/bim_bridge.spec` (PyInstaller onedir), `build_release.ps1` freeze/stage steps, tree-hash comparison | **Implemented and verified for native engine**; current HEAD not rebuilt |
| 8 | Frozen engine launch / resource paths | `desktop/src-tauri/src/bridge.rs` `resolve_frozen_bridge` (`engine/bim_bridge.exe` first); `bim_bridge.py` `_is_frozen()` / `_engine_dir()` | **Implemented and verified in frozen execution** (native engine, Phase 29); current HEAD **NOT VERIFIED** |
| 9 | Offline execution configuration | `bim_engine/offline_review.py` (`build_full_review_config`, `ocr_status`); `bim_bridge.py` `--offline-full-review`, `--offline-ocr`, `--native-dimension-comparison`; `jobs.rs` forwards the flags | **Implemented; verified only in development/source full review** |
| 10 | V2 offline provider isolation | `commands.rs` `live_v2`, `validate_offline_review_request`, consent checks; `bridge.rs` environment removal and `BIM_V2_PRODUCTION`; `v2_dev_runtime` / `v2_provider_boundary` | **Implemented; source/bridge blocked-socket proof exists; installed current HEAD NOT VERIFIED** |
| 11 | V1 legacy online boundary | `commands.rs` attaches the AI bridge for non-V2 `heild`; `verkefni.ts` production UI forces V2 and blocks recorded-V1 resume; legacy V1 can be online with consent/key | **Implemented and documented; not an offline-mode failure; installed current HEAD NOT VERIFIED** |
| 12 | Local RapidOCR/ONNX runtime | `requirements-ocr.txt` pins RapidOCR 3.10.0, ONNX Runtime 1.31.0, OpenCV, Pillow, etc.; engine modules `ocr_engine.py`, `ocr_integration.py`, `ocr_policy.py` | **Implemented in source; not installed in the default environment/frozen engine** |
| 13 | Bundled OCR model files | `bim_engine/ocr_models/manifest.json` and three ONNX files (det ~9.9 MB, rec ~21.2 MB, cls ~0.6 MB), licenses | **Present in source; not collected by the frozen engine** |
| 14 | OCR frozen-build gate | `bim_engine/ocr_feature.py` `QUALIFICATION_AUTHORIZED` marker; `bim_bridge.py` `strip_experimental_ocr_env()`; `bridge.rs` removes `BIM_OCR_*` for installed builds | **Implemented and verified in source; marker correctly absent from normal source/release** |
| 15 | Frozen OCR packaging | `desktop/packaging/bim_bridge.spec` excludes `PIL`, does not collect `rapidocr`, `onnxruntime`, `cv2`, or `ocr_models`; `BUILD.md` "Stage 1 OCR packaging plan (NOT BUILT)" | **Missing** |
| 16 | Visual-stage dependencies | `vision.py` / `visual_controller.py`; V1 default provider `null`; V2 offline has no provider; OCR is local | **Implemented; native V1/V2 frozen path verified for the pre-Core-2/3 engine; current HEAD NOT VERIFIED** |
| 17 | SQLite initialization and migrations | `bim_engine/storage.py` `Database.init_schema` / `_migrate`; `SCHEMA_VERSION=18`; additive atomic migrations | **Implemented and verified** (tests); installed migration **NOT VERIFIED** |
| 18 | Data-root and path isolation | `desktop/src-tauri/src/paths.rs` distribution roots, override refusal, protected roots; Rust tests | **Implemented and verified** |
| 19 | Logging, diagnostics and redaction | `bim_bridge.py` `doctor` and stderr envelope; `paths.rs::redact`; job failure detail logged, Icelandic step error shown | **Implemented and verified** (Rust/desktop tests); installed diagnostics current HEAD **NOT VERIFIED** |
| 20 | PDF report dependencies | PyMuPDF; `report_pdf.py`; `bim_bridge.spec` bundles logo and `presentation_is.json`; `REPORT_VERSION=1.5.5` | **Implemented; production builder verified from persisted evidence; installed current HEAD NOT VERIFIED** |
| 21 | Windows architecture | `x86_64-pc-windows-gnu`, MinGW, no MSVC; `build_release.ps1` asserts the triple and linker | **Implemented and verified** |
| 22 | Packaging guards and offline tests | `desktop/packaging/*.tests.ps1`; `tests/test_phase5i_frozen_artifacts.py`; `tests/test_offline_core2_*`; `tests/test_ocr_stage3_real.py` (isolated OCR venv) | **Implemented and verified for the packaging/offline layers exercised here; the real-model OCR suite requires the isolated `.venv-ocr` and was not run in this checkpoint** |
| 23 | Clean-machine install / uninstall / reinstall | Phase 29 installed and uninstalled a DEV qualification build on the development host; no clean Windows VM/no-WebView2/no-network acceptance | **Incomplete** |
| 24 | Native Windows Save As for both PDFs | Report builder invoked directly; native dialog not automated | **Implemented but NOT VERIFIED** |

### 3.2 Key source evidence

- `desktop/packaging/bim_bridge.spec`:
  - `hiddenimports = ["fitz", "pymupdf", "numpy", "shapely"]`;
  - `excludes=[..., "PIL", ..., "pytesseract", ...]`;
  - datas include the logo and presentation contract only;
  - no `rapidocr`, `onnxruntime`, `cv2`, or `bim_engine/ocr_models` collection.
- `bim_review_engine/requirements-ocr.txt`: the isolated OCR dependency set.
- `bim_review_engine/bim_engine/ocr_feature.py`: a frozen build without
  `ocr_models/QUALIFICATION_AUTHORIZED` cannot enable OCR; an environment
  variable alone is insufficient.
- `desktop/bridge/bim_bridge.py`: frozen processes strip
  `BIM_OCR_EXPERIMENTAL` / `BIM_OCR_FUSION`; `_is_frozen()` and `_engine_dir()`
  make the frozen bundle self-contained.
- `bim_review_engine/bim_engine/offline_review.py`: `ocr_status()` reports
  `frozen_build_ocr_not_qualified`, missing models or missing backend truthfully;
  it never selects a provider.
- `desktop/src-tauri/src/commands.rs`: offline full review requires `heild` and
  V2; `live_v2` requires `req.cloud` plus a content-bound V2 consent; the AI
  bridge is attached only for live V2 or legacy non-V2 `heild`.
- `desktop/src-tauri/src/bridge.rs`: installed builds set `BIM_V2_PRODUCTION=1`
  and remove V2 DEV/offline-response/OCR variables; a credential-free bridge
  removes `DEEPSEEK_API_KEY` and the V2 consent variable.
- `desktop/src/views/verkefni.ts`: production (`v2Production`) forces the V2
  full-review workflow; the offline full review sends
  `analysis_mode="v2_engineering"`, `offline_full_review=true`, `ocr=true`, and
  only adds `cloud=true` when a recorded V2 live consent exists.

---

## 4. Exact build command and expected artifacts

### 4.1 Recommended production-shaped artifact

Use the **release channel** with a new immutable version and the offline
WebView2 overlay. The suggested next version is **`0.8.0`** (Core 3B is a new
capability); `0.7.9` is an immutable accepted release and must not be rebuilt.

```powershell
cd "C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða"

# Preconditions
git status --porcelain        # must be empty
git rev-parse HEAD            # record the exact checkpoint/build commit
git rev-parse "HEAD^{tree}"

# Non-publishing planning check
.\build_release.ps1 -Mode installed -Channel release -Version 0.8.0 `
  -OfflineWebView2 -ValidateOnly -PlanPath .\dist\plan-core3b-0.8.0.json

# Actual build (after the OCR prerequisite in §6 is resolved and reviewed).
# Add the explicit OCR qualification switch once §6.2 introduces it:
.\build_release.ps1 -Mode installed -Channel release -Version 0.8.0 `
  -OfflineWebView2 -QualificationOcr
```

**Expected artifacts**

- `dist\phase6c\release\Teikningayfirferd-Setup-0.8.0-x64.exe`
- `dist\phase6c\release\build-manifest-0.8.0.json`

**Expected manifest fields to verify**

- `source_commit` equals the build commit; `source_dirty=false`;
- `application_version="0.8.0"`, `channel="release"`;
- `installer_bytes` and `installer_sha256`;
- `main_exe_sha256` for `Teikningayfirferd.exe`;
- `engine_exe="engine/bim_bridge.exe"`, `engine_sha256`, `engine_tree_sha256`,
  `engine_files`;
- `webview2.mode="offlineInstaller"`, source installer name/version/bytes/SHA-256,
  Authenticode signer, embedded oname;
- `toolchain` provenance.

Verify after the build:

```powershell
Get-FileHash -Algorithm SHA256 `
  .\dist\phase6c\release\Teikningayfirferd-Setup-0.8.0-x64.exe
Get-Content .\dist\phase6c\release\build-manifest-0.8.0.json
Get-FileHash -Algorithm SHA256 `
  "$env:LOCALAPPDATA\Teikningayfirferd\engine\bim_bridge.exe"
```

The installed engine hash must equal the manifest's `engine_sha256`. The
installer is not committed; `dist/` is ignored.

### 4.2 Qualification alternative (local smoke only)

```powershell
.\build_release.ps1 -Mode installed -Channel qualification `
  -QualificationId core3b-smoke-2026-10-27 -OfflineWebView2
```

Expected:

- `dist\qualification\core3b-smoke-2026-10-27\Teikningayfirferd-Setup-0.5.3-qual-core3b-smoke-2026-10-27-x64.exe`
- `build-manifest-qual-core3b-smoke-2026-10-27.json`
- `SHA256SUMS.txt`

This channel writes only under `dist/qualification/<id>/`, never the release
namespace, and installs side-by-side with the release identity.

### 4.3 Why the qualification channel is not the Core 3B acceptance artifact

`build.rs` treats the `dev-qualification` feature as `installed-dev`.
`commands.rs::v2_runtime_available()` enables V2 only for
`Distribution::Installed` or when `BIM_V2_DEV=1`. Therefore a qualification
installer:

- does **not** expose the production V2 full-review runtime by default;
- can expose DEV controls and is not a production-shaped shell;
- does not exercise the installed-build environment scrubbing path
  (`bridge.rs` uses `is_installed()`, which is false for `installed-dev`).

A qualification build is useful for safe local install/uninstall smoke, but it
cannot prove the accepted Core 3B offline full-review workflow. Use the release
channel on a disposable Windows profile/VM for acceptance, and do not install it
on the development user profile that carries the accepted 0.7.9 installation.

---

## 5. Offline isolation verification

### 5.1 Required test design

Run the installed, release-channel build in a disposable Windows profile/VM
with network access disabled at the host/VM/firewall boundary. Do **not** rely
on missing credentials.

Prepare:

1. A new isolated project with synthetic PDFs and **no** V2 live consent.
2. A synthetic legacy V1 cloud authorization:
   `cloud_authorized=true` with a matching content fingerprint in the disposable
   `projects.json`.
3. A clearly fake credential:
   `DEEPSEEK_API_KEY=sk-synthetic-offline-sentinel-not-a-real-key`, and, if the
   credential store is exercised, a fake stored value in the disposable profile.
4. No `BIM_V2_DEV`, no `BIM_V2_OFFLINE_RESPONSES`, no `BIM_TEST_VISUAL_FIXTURE`,
   no `BIM_OCR_*` in the installed process environment.

### 5.2 Expected results

| Check | Expected |
|---|---|
| Normal offline Full Review (`heild`, V2, no V2 consent) | `provider_requests=0`, `provider_live=false`, `external_requests=0`, no network attempts |
| Persisted `visual_model_responses` | 0 external rows; any local refusal is labelled local |
| Legacy V1 `cloud_authorized=true` with fake key | must not cause a provider request in the V2 offline workflow |
| V1 legacy online path reachable from installed UI | must be false; production UI forces V2 and blocks recorded-V1 resume |
| OCR unavailable | `provider_required=false`; explicit local limitation; no provider fallback |
| V2 live consent absent | same Full Review button must not send `cloud=true` |
| Network capture / blocked-socket log | no external connection attempts in the offline workflow |

### 5.3 Boundary that must be stated explicitly

The installed production shell still supports a **deliberate, content-bound V2
live consent**; when present, the same Full Review action can become an
authorized live run. The legacy V1 path is also online when a legacy consent and
credential are present, although the production UI does not expose it and blocks
resuming a recorded V1 run as V2.

For an artifact that must be **incapable** of external inference (not merely
configured not to use it), add the bounded compile-time offline-only gate
described in §10. Otherwise the artifact is an **offline-default** build with a
consent-gated live mode, and the internal-test instructions must forbid granting
that consent.

---

## 6. Local OCR/model packaging requirements

### 6.1 Pre-Phase-1 state (historical; superseded for source packaging)

Before Installer Phase 1, the source had a complete, pinned local OCR path but the
frozen sidecar did not contain it:

- `desktop/packaging/bim_bridge.spec` excluded `PIL` and did not collect
  `rapidocr`, `onnxruntime`, `cv2`, or `bim_engine/ocr_models`;
- `requirements.txt` did not include the OCR dependency set;
- `BUILD.md` recorded the Stage 1 OCR packaging plan as **NOT BUILT**;
- a frozen build without `ocr_models/QUALIFICATION_AUTHORIZED` refused OCR;
- therefore the pre-Phase-1 installed engine would truthfully report OCR
  unavailable, but it could not satisfy requirement C or workflow step D.6.

Phase 1 (2026-10-27) resolves the **source packaging** prerequisite with
`-QualificationOcr`/`-FreezeOnly`; the installer/clean-machine gates remain open.
See `INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md`.

### 6.2 Bounded packaging change required

In a separately reviewed packaging slice (no comparator, finding, schema or
provider change):

1. Install `requirements-ocr.txt` into the PyInstaller environment and pin the
   exact versions.
2. In `bim_bridge.spec`:
   - remove `PIL` from `excludes`;
   - keep `pytesseract` excluded (Tesseract is not used);
   - collect `rapidocr`, `onnxruntime`, `cv2` and their submodules, data files
     and dynamic libraries;
   - bundle `bim_engine/ocr_models/` (three ONNX files, `manifest.json`,
     `LICENSE-APACHE-2.0.txt`, `MODEL_LICENSES.md`) under the same relative path
     that `ocr_feature.py` resolves from the frozen module;
   - keep `upx=False`.
3. Add an explicit build switch (for example `-QualificationOcr`) that writes
   `ocr_models/QUALIFICATION_AUTHORIZED` **only** into the staged engine of an
   explicitly authorized internal-test/qualification OCR build, and records the
   switch in the build manifest. A normal release build must not contain the
   marker.
4. Add packaging guards that fail closed if:
   - the spec no longer collects OCR when the qualification OCR switch is used;
   - a normal release contains the marker;
   - the model manifest/hashes do not match.
5. Add a frozen smoke test that runs the installed/staged `bim_bridge.exe`:
   - `ocr-status` reports `state=available`, `models_verified=true`,
     `backend_available=true`, `provider_required=false`;
   - a real synthetic crop is OCR-read with network blocked;
   - a missing/mismatched model reports an explicit OCR error, never a silent
     empty result and never a provider fallback.

### 6.3 Truthful limitation if OCR is not packaged

If the internal-test scope deliberately excludes OCR, the application must
report the exact limitation in Results and both PDFs and must not claim OCR
coverage. That satisfies truthfulness but **does not** satisfy requirement C or
workflow step D.6. The recommended path is to package OCR for this installer.

---

## 7. Frozen engine and bridge requirements

### 7.1 Launch and resource resolution

- `desktop/src-tauri/src/bridge.rs::resolve_frozen_bridge()` prefers
  `<app dir>\engine\bim_bridge.exe`, then a flat `<app dir>\bim_bridge.exe`,
  then an explicit absolute `BIM_BRIDGE_EXE`.
- `bim_bridge.py::_is_frozen()` and `_engine_dir()` use `sys._MEIPASS` /
  the executable directory; an ambient `BIM_ENGINE_DIR` is ignored in frozen
  mode.
- The installed application must not fall back to the source tree or to a
  developer Python interpreter.

### 7.2 Required frozen checks

| Check | Method | Expected |
|---|---|---|
| Engine presence | Inspect installed `engine\bim_bridge.exe` | present, hash matches manifest |
| No developer Python | Launch from a shell with Python/Node/Rust removed from `PATH`; clear `BIM_PYTHON`, `BIM_BRIDGE_SCRIPT`, `BIM_ENGINE_DIR` | app and engine launch |
| Engine identity | `bim_bridge.exe doctor --data-dir <empty disposable>` | `frozen=true`; PyMuPDF/Shapely/NumPy versions; no repository path |
| Data root | Launch installed app in disposable profile | writable `%LOCALAPPDATA%\Teikningayfirferd`; no source-tree writes |
| Environment | Inspect child environment | `DEEPSEEK_API_KEY`, V2 consent, V2 DEV, OCR DEV variables absent; `BIM_V2_PRODUCTION=1` for installed |
| SQLite | Open a disposable copy, run additively | schema v18; no data loss; no production migration |
| PDF | Render both report kinds from persisted synthetic runs | both render; branding/pagination; no clipping |
| Diagnostics | Force a controlled failure | Icelandic step error in UI; technical detail in log; secrets redacted |

### 7.3 Known test-hook boundary

The installed `Bridge::base_command` removes V2 DEV/offline-response and OCR
variables, but does not remove `BIM_TEST_VISUAL_FIXTURE` (acceptance L-2). That
hook is local (`is_live=false`) and requires a contained synthetic root, so it
is not external inference. For the internal-test matrix, verify it is absent
from the installed process environment and that its presence cannot create an
external request.

---

## 8. Windows clean-install smoke-test matrix

### 8.1 Environment

- Disposable Windows 10/11 x64 VM, or a new local Windows user profile, with:
  - no Python, Node.js, Rust, NSIS, Git or repository;
  - no WebView2 runtime (to exercise the bundled offline installer);
  - network disabled at the VM/firewall boundary;
  - non-admin user.
- Record the existing production `%LOCALAPPDATA%\Teikningayfirferd` file count
  and `projects.json` hash before and after. Do not open, migrate or resume the
  installed 0.7.9 application or its data.
- Use only synthetic PDFs from the accepted fixtures; never client drawings.

### 8.2 Matrix

| ID | Action | Expected result |
|---|---|---|
| I-01 | Preflight: record build commit, installer SHA-256, manifest; record production data count/hash | traceable; production data unchanged |
| I-02 | Install interactively and silently; note SmartScreen | install succeeds; no admin; unsigned warning recorded, not bypassed |
| I-03 | Launch application | GUI ready; About/version matches build; no login/activation/network |
| I-04 | Verify install paths | app under `%LOCALAPPDATA%\Teikningayfirferð`; `engine\bim_bridge.exe`; no source-tree dependency |
| I-05 | Verify engine | `doctor` frozen; native deps importable; hash matches manifest |
| I-06 | Verify OCR (if packaged) | `ocr-status` available; model hashes; backend available; real synthetic OCR |
| I-07 | Create new isolated project; import synthetic PDFs | project created; inputs accounted; no external call |
| I-08 | Extract and index | completes; schema v18; source hashes recorded |
| I-09 | Normal offline Full Review | extract → index → detect → visual; no provider request; truthful status |
| I-10 | Native engineering comparisons | Core 3A/3B comparisons present; changed revision value is advisory `revision_dimension_change`, not a defect |
| I-11 | Local visual/OCR processing | supported local path runs; OCR limitation truthful if unavailable; no provider |
| I-12 | Results and limitations | execution/coverage/provider truth matches persisted contract; no false `Lokið`/`Full` |
| I-13 | Review and save a finding | accepted review/note persisted; id stable |
| I-14 | Restart application | project, run, findings and review persist |
| I-15 | Safe Resume | paused/stopped/interrupted full run resumes compatibly; no duplicate findings; changed manifest fails closed |
| I-16 | Export management PDF through GUI | native Save As; chosen path; overwrite confirmation; non-ASCII path; file opens and validates |
| I-17 | Export detailed PDF through GUI | same |
| I-18 | Modify a synthetic source PDF | freshness warning; `confirmed_current` withheld; accepted review preserved; no false current claim |
| I-19 | Repeat processing | no duplicate findings; current counts stable; historical rows preserved |
| I-20 | Provider isolation probe | synthetic legacy consent + fake key + no V2 consent → 0 provider requests, 0 network attempts |
| I-21 | Uninstall | app/start-menu/uninstall entry removed; user data retained per policy |
| I-22 | Clean reinstall / upgrade | fresh install succeeds; prior disposable data preserved; no destructive change |
| I-23 | Production isolation | installed 0.7.9 executable/engine/data unchanged; `DEMO21` untouched |
| I-24 | Diagnostics | controlled failure shows Icelandic step error; log contains technical detail with secrets redacted |

The matrix is not satisfied by source-tree execution, a mock provider or a
developer Python interpreter. It must use the built installer and the frozen
engine.

---

## 9. Confirmed release blockers and limitation classification

### 9.1 Blockers

| ID | Blocker | Why it blocks | Classification |
|---|---|---|---|
| B1 | **OCR runtime and models are not packaged (pre-Phase-1 baseline).** `bim_bridge.spec` excluded `PIL` and did not collect RapidOCR/ONNX/OpenCV or `ocr_models`; the frozen gate refused OCR. | Phase 1 now packages the pinned OCR stack/models behind `-QualificationOcr`, writes the marker only into the staged qualification engine, and verifies real frozen local inference on synthetic fixtures. Installer and clean-machine acceptance are still open. | **Addressed in source (2026-10-27); installer proof still required** — see `INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md` |
| B2 | **The current Core 3B HEAD has not been frozen and run as an installed application.** | Source/focused tests do not prove the frozen sidecar, resource paths, OCR, migrations or PDFs. | **Required before distributing an internal-test build** |
| B3 | **The qualification channel is not production-shaped for Core 3B.** `installed-dev` requires `BIM_V2_DEV=1` for V2 and keeps DEV seams. | A qualification installer cannot prove the accepted installed V2/offline workflow. | **Build-path decision required before the build**; use the release channel on a disposable profile/VM |
| B4 | **Clean-machine / absent-WebView2 / no-network installation is unverified.** Phase 29 exercised the DEV installer on a host that already had WebView2. | The primary purpose of the offline installer is a machine without WebView2/network. | **Required before distributing an internal-test build** |
| B5 | **Native Save As and installed Results end-to-end are unverified.** | Workflow steps D.12 and the Results/PDF truth gate cannot be claimed. | **Required before distributing an internal-test build** (verification, not code) |
| B6 | **Offline-only enforcement is not compile-time.** A deliberate content-bound V2 live consent (and the legacy V1 path in source/DEV) can still use a provider. | If the artifact is advertised as *incapable* of external inference, a consent-gated live mode is a boundary gap. | **Required before describing the artifact as fully offline-only; otherwise document the consent-gated live mode and forbid granting it** |

### 9.2 Residual limitations

| Limitation | Classification |
|---|---|
| Results limitation sentence is English in an otherwise Icelandic UI (acceptance limitation 6) | **Acceptable documented limitation for internal testing**; fix before broader distribution |
| V1 provider accounting is run-scoped, not pass-scoped; legacy latest-full ordering uses `started_at` then id | **Acceptable documented limitation for the offline internal test**; required before any multi-pass live-provider workflow |
| Legacy V1 online path exists in source/DEV; installed production UI forces V2 and blocks recorded-V1 resume | **Documented product boundary**, not an offline-mode failure; verify the installed UI path |
| Installer is unsigned; SmartScreen may warn | **Acceptable documented limitation for internal testing**; do not bypass SmartScreen |
| `BIM_TEST_VISUAL_FIXTURE` is not removed by installed `base_command` (local, `is_live=false`) | **Local test-hook exposure, not external inference**; verify absent in the test environment |
| V2 live consent is an explicit authorized live mode | **Documented boundary**; do not grant it for the offline internal test |

---

## 10. Recommended minimum corrective changes

1. **OCR packaging slice (required for B1):**
   - update `desktop/packaging/bim_bridge.spec` as in §6.2;
   - add a build-authorized qualification OCR marker switch;
   - add packaging guards and a frozen OCR smoke test.
2. **Offline-only build gate (only if B6 is in scope):**
   - add a compile-time offline-only feature selected by the packaging config;
   - force `live_v2=false`, refuse V1 `cloud=true`, and never attach a
     credential in that build;
   - add a test with synthetic legacy consent, fake key and a forged V2 consent
     record proving zero provider dispatch and zero network attempts.
3. **No Core 3B changes.** Do not touch the comparator, revision identity
   admission, finding materialization, schema, OCR policy, scheduler or
   provider routing.
4. **Add the build/test guards** for the OCR spec, marker absence in normal
   releases, and the frozen OCR status/inference smoke.
5. **Before internal distribution, fix or explicitly accept** the Results
   localization sentence; do not bundle that change with the OCR packaging slice.
6. **Do not refactor** the legacy provider-accounting edge cases for this
   installer.

---

## 11. Go/no-go criteria

### 11.1 GO for building the internal-test installer

All of the following must be true:

- [ ] The checkpoint commit is clean and exactly traceable (currently
      `6addeb3bfb2ba3b9708217e946a308b55bc651e8`).
- [ ] B1 is corrected: the frozen engine contains RapidOCR/ONNX/OpenCV and the
      pinned model files; the qualification marker is deliberate; a normal
      release has no marker.
- [ ] The frozen OCR smoke test passes with network blocked; missing models fail
      truthfully.
- [ ] The release-channel `-ValidateOnly` plan is correct and the real build
      produces the expected NSIS artifact and manifest with a new immutable
      version (recommended `0.8.0`).
- [ ] The build is made from a clean tree; the manifest records
      `source_dirty=false` and the exact commit.
- [ ] The offline isolation probe passes with synthetic legacy consent and a
      fake key: zero provider requests and zero network attempts.
- [ ] The frozen engine `doctor`, SQLite v18 migration on a disposable copy, and
      both PDF builders pass.
- [ ] Clean-profile install, launch, uninstall and reinstall pass without
      touching the existing 0.7.9 installation or production data.
- [ ] The native Save As dialog and both PDF exports pass in the installed GUI.
- [ ] The full workflow matrix (§8) passes, including restart, resume, source
      freshness, no duplicate findings and persistent human review.

### 11.2 NO-GO

Do not build or distribute the internal-test installer if any of the following
is true:

- the working tree is dirty or contains unexplained source changes;
- OCR is still absent or the frozen OCR proof fails;
- any external provider request occurs in the intended offline workflow;
- the frozen engine cannot launch without the developer Python environment;
- the installer touches the existing installation, `DEMO21`, or production
  `%LOCALAPPDATA%\Teikningayfirferd`;
- either PDF export fails, clips, or reports a false execution/provider state;
- a failed/stopped visual pass is still reported as `Lokið`/`Full`;
- findings duplicate, accepted reviews are lost, or source freshness is ignored;
- the installer cannot be installed or uninstalled cleanly in a disposable
  profile.

### 11.3 Current decision

**Checkpoint: GO.** The accepted Core 3B source is secured in a clean local
commit with its tests and synthetic evidence. It is not pushed, tagged, released,
built or installed.

**Installer: NO-GO until B1, B2, B4 and B5 are closed.** The existing packaging
infrastructure is sufficient and should be reused; the missing piece is the
bounded OCR packaging slice and the installed/frozen qualification evidence, not
a new pipeline or a Core 3B redesign.

**CORE 3B CHECKPOINT SECURED — SPECIFIC INSTALLER PREREQUISITES REMAIN**
