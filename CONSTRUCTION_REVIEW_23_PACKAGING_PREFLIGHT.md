# CONSTRUCTION REVIEW-23 — Windows frozen-runtime and packaging preflight

Date: 2026-11-10.
Scope: **non-destructive preflight only.** No installer was produced, installed,
published or distributed.

## Command exercised

```powershell
$env:PATH = "<repo>\.venv-ocr\Scripts;C:\msys64\mingw64\bin;" + $env:PATH
powershell -NoProfile -ExecutionPolicy Bypass -File build_release.ps1 `
  -Channel pilot -Mode installed `
  -QualificationId cr23-rc-20261110-02 `
  -OfflineWebView2 -QualificationOcr -ValidateOnly `
  -PlanPath <temp>\cr23_pilot_plan_ocr.json
```

Result: **exit 0**. `-ValidateOnly` wrote a plan/manifest only; it created no
installer or release directory.

## Planned candidate identity

| Item | Value |
|---|---|
| Channel | `pilot` (separate from release and DEV) |
| Build id | `pilot-cr23-rc-20261110-02` |
| Application version | 0.5.3 (unchanged; the build id distinguishes the candidate) |
| Product name | `Teikningayfirferð PILOT` |
| Application identifier | `is.bimreview.teikningar.pilot` |
| Executable | `TeikningayfirferdPILOT.exe` |
| Installer name | `Teikningayfirferd-Pilot-Setup-0.5.3-pilot-cr23-rc-20261110-02-x64.exe` |
| Tauri config | `src-tauri/tauri.pilot.conf.json` |
| WebView2 | offline installer, silent |
| OCR packaging | qualification OCR authority (`-QualificationOcr`); release OCR is deliberately refused for the pilot channel |
| Output root | `dist\pilot\cr23-rc-20261110-02` |
| Source commit recorded | `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` |
| Source dirty | **true** |

## Toolchain validated by the preflight

Python 3.12.10, PyInstaller 6.22.3, hooks-contrib 2026.9, PyMuPDF 1.27.2.3,
Shapely 2.2.0/GEOS-3.14.1, NumPy 2.5.4, rustc/cargo 1.97.1,
x86_64-pc-windows-gnu, Node v24.12.0, npm 11.6.2, Tauri CLI 2.9.6,
NSIS v3.11 (`C:\Users\goe\AppData\Local\tauri\NSIS\makensis.exe`),
MinGW GCC 16.1.0.

The OCR freeze requires the `.venv-ocr` interpreter and the OCR requirements;
the base interpreter has hooks-contrib 2026.8 and is correctly refused for an
OCR freeze.

## What the planned payload covers

- Tauri desktop executable and matching frontend assets are built by the same
  packaging workflow; the plan records the main executable hash and engine tree
  hash at actual build time.
- Current frozen Python bridge (`bim_bridge.exe`), engine modules and declared
  native dependencies.
- Approved RapidOCR/ONNX Runtime CPU, OpenCV, Pillow and three-model bundle,
  bound to the compiled approval record and staged-marker authority.
- Offline WebView2 runtime (`1.3.307.15` per the preserved 0.9.0 record; the
  installed candidate must re-read the actual version).
- Configuration, schema/migration resources and the application identity.
- Engine upgrade hook: removes only the application-owned `$INSTDIR\engine`;
  user data under `%LOCALAPPDATA%` is not touched; downgrades are refused.

## Gates already exercised (pass)

- `workspace_paths.tests.ps1`
- `release_publish.tests.ps1`
- `qualification.tests.ps1`
- `toolchain.tests.ps1`
- `installer_hooks.tests.ps1`

All returned 0. The qualification guard explicitly accepts PILOT + qualification
OCR and refuses release-OCR authority for PILOT.

## Source-versus-frozen differences that remain unverified

1. **No frozen candidate was built.** The plan is not evidence that the
   candidate's frozen engine behaves like the source app. The next authorized
   step must build, hash and exercise the frozen engine.
2. **The source tree is dirty.** The manifest would record `source_dirty=true`
   and HEAD `dab60c9`, while actually containing all uncommitted CR1–CR22 work
   and the CR23 correction. This is honest but not release provenance. Commit
   the accepted source before building a distribution candidate.
3. **Version/identity decision is open.** A same-version PILOT build
   (`0.5.3`) would upgrade the existing PILOT 0.5.3 installation. For an
   Engineering BETA delivery, choose a new version and a deliberate distribution
   identity (PILOT or a new BETA channel). Do not silently replace MAIN.
4. **Installed acceptance is not performed.** Clean install, genuine upgrade,
   native Save As, stop/resume, restart and uninstall/reinstall remain
   authorization-gated and require a disposable Windows profile/VM. None is
   available on this host; the live MAIN profile must not be used.

## Authorization-gated next step

Build the isolated frozen candidate **only after the owner authorizes it**, from
the final CR23 snapshot or a committed equivalent, with `pilot` or a newly
defined BETA identity. Then:

1. verify the build manifest hashes, engine tree and OCR approval;
2. install into an isolated Windows profile (not MAIN/PILOT production data);
3. run the frozen 20-page acceptance and the 44-sheet preserved run;
4. verify native Save As, restart, stop/resume and a genuine upgrade;
5. uninstall/reinstall and prove user-data preservation;
6. record installer SHA-256 and commit/tag traceability.

Until then the packaging verdict is **preflight pass; frozen-candidate
verification pending — not release ready.**

