# Phase 29 — Self-contained offline Windows installer (2026-10-19)

## Objective

Produce one self-contained Windows x64 setup EXE for private testing on a second
computer with no repository, IDE, Python/Rust/Node toolchain, WebView2 runtime,
DeepSeek key or required network access. The same full application and the same
local analysis architecture must be installed; DeepSeek remains optional and
unused.

## Verified baseline

- Authoritative repository: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.
- Accepted source commit: `ab474c18d51f9e45d4266ed9a3354b5f960e9732`.
- Documentation HEAD: `ce6b77022e59be8614a4282f879fca1253cc9789`.
- Annotated tag `v0.7.6` resolves to `ab474c1` (verified with
  `git rev-list -n1 v0.7.6`).
- Installed MAIN 0.7.6 executable
  `98BBD156368603F63B0F7C66D0D4344EDC41079B863B3783D3E6E19B10EA6C49`
  and engine
  `4445FB608F42511F873F74ECDEA4F2B605D5C6DEE43FC226948AB8A438247B56`
  match the accepted hashes and the 0.7.6 manifest.
- Accepted 0.7.6 setup
  `8315C0653002CAB2AA6798DF91564B97EF36C44D418ECB10B043BC1B9AE04423`
  remains unchanged.

## What was missing

The existing installed installer configuration uses
`"webviewInstallMode": "skip"`. It works on the development computer because
WebView2 is already installed, but it is not a self-contained offline route for a
machine that has no WebView2 runtime and no network. The frozen engine itself
already bundles Python 3.12, PyMuPDF/MuPDF, NumPy/OpenBLAS, Shapely/GEOS, SQLite,
libyaml, OpenSSL and the VC runtime under `engine/`; no additional Python or
native dependency was missing.

## Packaging change

- Added `desktop/src-tauri/tauri.webview2-offline.conf.json`, a narrow merge
  overlay that sets only
  `bundle.windows.webviewInstallMode = { type: "offlineInstaller", silent: true }`.
- Added `-OfflineWebView2` to `build_release.ps1` (installed mode only). Tauri
  receives a second, ordered `--config` argument, so the overlay is applied after
  the channel config.
- Added `Assert-OfflineWebView2Config`, which refuses a missing overlay,
  `skip`, `downloadBootstrapper`, `embedBootstrapper`, `silent = false`, and any
  attempt to override identity, executable name or other bundle settings.
- After the build, `Get-WebView2NsisEvidence` reads the generated `installer.nsi`
  and requires `INSTALLWEBVIEW2MODE "offlineInstaller"`, a non-empty existing
  `WEBVIEW2INSTALLERPATH`, the `File "/oname=...MicrosoftEdgeWebView2RuntimeInstaller...exe"`
  directive and a silent `ExecWait`. The stale NSIS output directory is removed
  before the build. The script rejects a setup under 100 MB and records the
  **source installer's** name/version/bytes/SHA-256 and Authenticode
  status/signer, plus the embedded oname, in the manifest.
- Added offline packaging tests and updated `BUILD.md`, `TESTING.md`,
  `RELEASING.md`, `README.md` and `CHANGELOG.md`.

## WebView2 offline evidence

A real qualification build used Tauri's `offlineInstaller` mode:

- source installer: `MicrosoftEdgeWebView2RuntimeInstallerX64.exe`, file/product
  version **1.3.287.9**, 214,156,024 bytes, SHA-256
  `0625FB5C1E75BE58A164E14F95AA58A3E5BADB859B3D17C952385F3E4A9FF3E8`,
  Authenticode **Valid** (Microsoft Corporation). This version is Microsoft's
  **Edge Update wrapper**, not the WebView2 runtime version;
- the compiled setup was extracted independently with 7-Zip; the payload listing
  contains `$TEMP\MicrosoftEdgeWebView2RuntimeInstaller.exe` at 214,156,024
  bytes (the NSIS-renamed source installer) and the frozen
  `engine\bim_bridge.exe`;
- the wrapper's inner LZMA payload was extracted with 7-Zip and inspected: its
  manifest names `MicrosoftEdgeWebview_X64_155.0.4283.62.exe`, establishing the
  contained WebView2 runtime version as **155.0.4283.62** (the same version
  installed on the development host);
- the generated NSIS script contains
  `!define INSTALLWEBVIEW2MODE "offlineInstaller"`, the expected `File`
  directive and `ExecWait "$6 /silent /install"`.
- The ordinary installer configurations remain `skip`; the 0.7.6 artifact is
  unchanged.

The offline runtime is installed silently when the target lacks WebView2. The
installer itself does not download it. The trial setup is 261,286,237 bytes
(versus roughly 28 MB for the app-only setup), consistent with the embedded
runtime. The absent-runtime/no-network install branch was not exercised (see
limitation below).

## Runtime dependency inventory (packaged under `engine/`)

- `python312.dll`, Python standard library and extension modules;
- `sqlite3.dll` (SQLite);
- PyMuPDF `_mupdf.pyd`, `mupdfcpp64.dll`, `libmupdf.dll`;
- NumPy and OpenBLAS (`libopenblas*.dll`);
- Shapely extension plus GEOS (`geos*.dll`);
- `libyaml`, `libssl`/`libcrypto`;
- MSVC runtime (`vcruntime140.dll`, `vcruntime140_1.dll`);
- the frozen `bim_bridge.exe` launcher.

The engine is launched as a child process from the installed app directory; it
does not depend on the developer PATH. No project database, PDF, credential,
API-key or provider ledger is included in the setup payload.

## Local qualification performed

Environment: Windows 10/11 development host, x64, non-admin. The accepted MAIN
0.7.6 installation was not modified. The trial qualification build was made from
`ce6b770` with the Phase 29 changes present as an uncommitted diff
(`source_dirty = true`); it exists only to prove the offline payload. The final
0.7.7 release-identity build is made from the clean Phase 29 commit recorded
below.

1. Built a side-by-side DEV qualification installer with `-OfflineWebView2`
   (installation identity `is.bimreview.teikningar.dev`, executable
   `TeikningayfirferdDEV.exe`).
2. Installed silently; installed executable and engine hashes matched the build
   manifest.
3. Launched the installed GUI with `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT` pointed
   at a disposable empty root and an empty `projects.json`; no API key, consent
   token or provider settings were supplied.
4. The GUI reported `Vél innlesanleg · PyMuPDF 1.27.2.3 · Shapely 2.2.0/GEOS-3.14.1`
   and demanded no login, account, activation or connection test.
5. Ran a fresh full local analysis of the authorized 116-PDF corpus into the
   disposable root with `HTTP_PROXY`/`HTTPS_PROXY` pointed at a dead local port:
   - 116 files/pages ingested; extract 13.8 s, index 17.6 s, detect 0.3 s,
     V2 visual 61.8 s (about 93.5 s total pipeline);
   - **330** admissible equal comparisons;
   - **38** inquiry findings;
   - **151** unresolved mandatory questions;
   - **79** drawing-set reference groups;
   - 304 linked pairs, 63 eligible pairs, 330 persisted comparisons.
   These match the accepted 0.7.6 reference values exactly.
6. The installed GUI loaded the project, showed 116 PDFs, 38 comments, completed
   progress, 330 comparisons and the V2 incomplete-review notice. Results opened;
   an inquiry detail rendered source and target PDFs side by side with finding
   text, review status and provenance; back navigation returned to Results.
7. Exported both report kinds through the installed frozen engine with the same
   arguments the shell uses:
   - management report: 6 pages, authentic Verkís logo (188x54, correct aspect
     ratio), Icelandic text, `Bls. X af Y` on every page, no raw enum tokens in
     user-facing fields;
   - detailed report: 302 pages, 160 evidence images, logo and page numbering on
     every page; raw engine tokens appear only in the explicitly labelled
     `Tæknileg skráning` technical-provenance field.
8. Closed and reopened the application from the executable; the project, run id,
   116 PDFs, 38 comments, completed state and results persisted.
9. Ran a second fresh project from a 2-PDF subset of the corpus; it completed and
   produced 6 comparisons, proving analysis of new input rather than baked-in
   demonstration data.
10. Silently uninstalled the disposable DEV qualification build. The DEV install
    directory and Start Menu shortcut were removed; the DEV data root remained
    byte-for-byte unchanged (17 files, 63,999,660 bytes); MAIN 0.7.6's install
    directory, executable, engine and Start Menu shortcut remained present, and
    the MAIN executable/engine hashes were unchanged. No production data or
    unrelated project was removed.

## Test results

- Python: **1881 passed, 6 skipped, 0 failed** (`python -m pytest tests -q`).
- Rust: **146 passed, 0 failed, 1 ignored** (143 library/shell tests plus 3
  credential/redaction integration tests).
- TypeScript: `npm run typecheck` clean.
- Layout/navigation contract: **97/97 passed**.
- Packaging: workspace paths, release publication, qualification, toolchain and
  the new offline installer suite all passed.

## Performance measurements

Measured on the development host (Windows x64, non-admin). The release-identity
0.7.7 setup was not installed; installation/startup figures use the identical
DEV qualification build (same binaries/engine and offline WebView2 mode).

| Measurement | Value |
|---|---|
| Installer size | 261,295,544 bytes (0.7.7 release setup) |
| Installed app + engine | 114,793,270 bytes (84 files) |
| Silent install (DEV qualification) | 39.78 s |
| GUI ready to responsive window | 3.47 s |
| GUI process working set | 37.6 MB (excludes WebView2 child processes) |
| Frozen engine `doctor` | 1.7 s |
| 116-PDF extract | 27.9 s (final 0.7.7 engine; earlier DEV run 13.8 s) |
| 116-PDF index | 20.6 s (final engine; earlier DEV run 17.6 s) |
| 116-PDF detect | 2.5 s (final engine; earlier DEV run 0.3 s) |
| 116-PDF V2 visual/native analysis | 64.5 s (final engine; earlier DEV run 61.8 s) |
| SQLite after 116 PDFs | 64,540,672 bytes (`bim_review.sqlite3`; WAL 0 at measurement) |
| Management report export | 3.8 s, 6 pages |
| Detailed report export | 80.8 s, 302 pages |

Peak memory during the full analysis was **not instrumented**; the reported
working set is the UI process only. Project reopen persistence was verified, but
a separate reload timing was not measured. Run-to-run timing varies with host
load and warm file caches.

## Clean-machine qualification limitation

A genuinely clean Windows environment could not be established on this host:

- the session runs as a standard (non-admin) user;
- no Hyper-V management service, VirtualBox, VMware, QEMU or Windows Sandbox
  executable is available;
- no Windows installation ISO/image is present;
- the development host already has WebView2 155.0.4283.62 installed.

Disconnecting the host network or removing WebView2 would violate the Phase 29
safety rules and would not create a clean machine. Therefore the absent-WebView2,
no-network installation branch is **not** exercised. Static packaging evidence
(offline payload present, 261 MB setup, NSIS offline mode/File/ExecWait) and the
local installed GUI/engine tests are reported as such, not as clean-machine
certification. The dead HTTP proxy and the absence of any key/consent are strong
evidence that no provider dispatch was attempted, but they are not a packet-level
proof that the process made no network syscall.

The setup is **unsigned**. Windows SmartScreen may show a warning or require an
explicit "Run anyway" on the second computer. This must not be suppressed or
bypassed. The embedded Microsoft WebView2 source installer is Authenticode
**Valid** (Microsoft Corporation) and the build refuses a non-valid signature on
that payload.

## Status

**INSTALLER BUILT — CLEAN-MACHINE QUALIFICATION INCOMPLETE.**

The final 0.7.7 release-identity setup was built from clean commit
`eacb46eba682cab2f6105e0dafdb17f795fd72cd` (`source_dirty = false`). No live
DeepSeek call was made; no production MAIN replacement was performed; no customer
data, database or credential was packaged. The final payload was extracted and
verified independently: main executable 0.7.7, engine hash and 81 engine files,
and the embedded WebView2 runtime all match the manifest. A fresh 116-PDF run
with the final engine reproduced 330 admissible equal comparisons, 38 inquiry
findings, 151 unresolved mandatory questions and 79 drawing-set reference groups;
both reports exported (6 and 302 pages) with correct branding and page numbering.

## Final artifact

| Field | Value |
|---|---|
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.7.7-x64.exe` |
| SHA-256 | `801DEEDC6B2F5B6EDC7A46C08ED54A1928189599EAF52B7FB76484F4F8E57876` |
| Bytes | 261,295,544 |
| Source commit | `eacb46eba682cab2f6105e0dafdb17f795fd72cd` |
| Manifest | `dist/phase6c/release/build-manifest-0.7.7.json` |
| WebView2 strategy | `offlineInstaller` (bundled) |
| WebView2 source wrapper | 1.3.287.9 (Edge Update setup) |
| Contained WebView2 runtime | 155.0.4283.62 (extracted and verified) |
| Embedded installer name | `$TEMP\MicrosoftEdgeWebView2RuntimeInstaller.exe` |
| Frozen engine | `bim_bridge.exe` SHA-256 `C96128EBB7E65CE5612E17690577C9A4AE0B96E4FDD44D67E83605D0707DB619`; tree `f6354c7b24b1b6e944399de19f6ff7b73dedb3e309cffa7728781326a8e57ecf` |
| Install location | `%LOCALAPPDATA%\Teikningayfirferð` (currentUser, no admin) |
| Platform | Windows x64 |
| Disk | setup 261 MB; installed app + engine 114,793,270 bytes (~110 MiB), plus the WebView2 runtime footprint if it must be installed. Allow at least 500 MB free. |
