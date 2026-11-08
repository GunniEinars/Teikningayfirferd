# PILOT-6 — Build acceptance

**Date:** 2026-11-08
**Build channel:** `pilot`
**Mode:** `installed` (per-user NSIS)
**Application version:** 0.5.3 (committed version unchanged; the pilot identity is
the build id)
**Build id:** `pilot-20261108-01`
**Source commit:** `bf9407b1e192f6cd34c44dd44121d0ed7ab23185` (clean canonical tree)
**Packaging workflow:** 1.5.0

## 1. Artifact

| Property | Value |
|---|---|
| Installer | `dist/pilot/20261108-01/Teikningayfirferd-Pilot-Setup-0.5.3-pilot-20261108-01-x64.exe` |
| Size | 343,512,214 bytes |
| SHA-256 | `A77086FFACF7555DBD09AF5D2FFBDD39A7752E48D3A5F8FF17E7A1CF429860B5` |
| Signature | **NotSigned** |
| Manifest | `build-manifest-pilot-20261108-01.json` (SHA-256 `4083F072…5FC1CE`) |
| Checksums | `SHA256SUMS.txt` (installer + manifest) |
| Product | Teikningayfirferð PILOT |
| Identifier | `is.bimreview.teikningar.pilot` |
| Main executable | `TeikningayfirferdPILOT.exe` (SHA-256 `8907002F…6580C89`) |
| Engine executable | `engine/bim_bridge.exe` (SHA-256 `A299EED5…2B2E7`) |
| Engine files | 129 |
| OCR models | 3 (`ppocrv6-small-onnx-rapidocr-3.10.0`, composite `8300A3F6…3D179`) |
| WebView2 | offline installer 1.3.315.17, embedded, signature Valid |

The installer is unsigned and is **not** a general signed distribution release.
It is an internal, user-local pilot artifact.

## 2. Build configuration

- Tauri config: `desktop/src-tauri/tauri.pilot.conf.json`
- Cargo feature: `pilot-qualification` (precedence over `installed` and
  `dev-qualification`)
- Packaging command:

  ```powershell
  .\.venv-ocr\Scripts\python.exe (on PATH)
  powershell -NoProfile -ExecutionPolicy Bypass -File build_release.ps1 `
    -Mode installed -Channel pilot -QualificationId 20261108-01 `
    -OfflineWebView2 -QualificationOcr
  ```

- Output root: `dist\pilot\20261108-01\` (never `dist\phase6c`).
- The build requires a clean tree and a canonical repository root.
- The frozen engine was built with the isolated `.venv-ocr` environment. The
  system Python's older `pyinstaller-hooks-contrib` was not used for the OCR
  bundle.

## 3. Toolchain recorded in the manifest

| Tool | Version |
|---|---|
| Python | 3.12.10 |
| PyInstaller | 6.22.3 |
| PyInstaller hooks-contrib | 2026.9 |
| PyMuPDF | 1.27.2.3 |
| Shapely | 2.2.0 / GEOS 3.14.1 |
| NumPy | 2.5.4 |
| rustc | 1.97.1 |
| cargo | 1.97.1 |
| Node | v24.12.0 |
| npm | 11.6.2 |
| Tauri CLI | 2.9.6 |
| NSIS | v3.11 |
| MinGW GCC | 16.1.0 |
| Rust target | `x86_64-pc-windows-gnu` |

## 4. Included application layers

The frozen engine includes the deterministic analysis modules, PyMuPDF/Shapely
native dependencies, the approved OCR/ONNX payload, the G5A qualification task
asset and the existing report/assistant code. The installer includes the
WebView2 offline runtime.

Engine contract versions recorded by the installed run:

- contract 1.37.0
- coverage 1.8.0
- view-reference/1.5.0
- drawing-set-review/1.1.0
- report 1.5.11
- assistant 1.3.0
- `INDEX_RULE_VERSION` 2.9.10
- schema 18

## 5. Build validation performed

- Engine-upgrade cleanup hook present in the generated installer.
- Source provenance re-checked after the build (`source_dirty=false`,
  `source_canonical=true`).
- Offline WebView2 embedded and its Microsoft signature valid.
- Installer, manifest and checksum sidecar written to the pilot-specific
  directory.
- No release artifact or MAIN identity was overwritten.

The Tauri build fetched the NSIS helper DLL `nsis_tauri_utils-v0.5.2` after a
local cache hash mismatch. This is a build-host dependency fetch; it is not a
runtime dependency and is not performed on the drafter's machine. The installed
application made no external request.

## 5b. Local security observation

Microsoft Defender was enabled with real-time protection on the build host.
A custom scan of `dist\pilot\20261108-01` completed with **0 new detections**.
The historical WP9 `Trojan:Win32/Bearfoos.A!ml` detections concern a different
engine hash (`87ACC4D…`) and are not a detection of this pilot artifact.

This is a local observation, not a Microsoft vendor determination, an allowlist,
a code-signing result or a security certification. The installer remains
unsigned.

## 6. Not verified / limitations

- The installer is **not signed**; no signing certificate or signing step was
  available.
- No genuine installation over MAIN was attempted. MAIN must never be upgraded by
  this pilot.
- The build is from commit `bf9407b`; documentation and evidence commits added
  after the build do not change the frozen engine or installer bytes.
- General distribution readiness is not claimed.
