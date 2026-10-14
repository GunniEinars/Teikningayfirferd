# PHASE 6C — PROFESSIONAL WINDOWS INSTALLER & INSTALLED APPLICATION

**Status:** NSIS installer built, installed, upgraded and uninstalled **on the user's
development computer (this workstation)**, with the bundled engine verified end-to-end.
**Live DeepSeek calls in this phase:** 0 (all acceptance used a synthetic, non-confidential
drawing and the deterministic offline pipeline; no provider request was made).
**Classification:** see §Final classification.

This report distinguishes **PROVEN** (observed directly from artifact/code/runtime),
**IMPLEMENTED** (production changes made), **VERIFIED** (paths actually exercised),
**NOT VERIFIED** and **LIMITATIONS**.

---

## A. Delivered artifacts

| Item | Value |
|---|---|
| **Current release installer** | `dist/phase6c/release/Teikningayfirferd-Setup-0.5.3-x64.exe` |
| **Current release size** | 26,516,950 bytes |
| **Current release SHA-256** | `13A72BE9D293BA9DD33CC8FEA7AA1618241801D4108CD98EF565155CCDECA85B` |
| Bundled engine `engine/bim_bridge.exe` SHA-256 | `CAAD611D37731DE4EC8F581DF19C5E943F6919B40DD9A7C1D37A85974764D28C` |
| Main executable SHA-256 | `937FAB0A2FDCE0A70CE341AAE6E19426D18D4CF8B74187DE8C1FBED0404789F5` |
| Build manifest | `dist/phase6c/release/build-manifest-0.5.3.json` |

Full release progression retained in `dist/phase6c/release/` (each was actually built and used
for a real upgrade):

| Version | Installer SHA-256 | Engine SHA-256 | Role |
|---|---|---|---|
| 0.5.0 | `B1B2087852F43EC097291F632EAC7EDF23829EFC8D90C81FE74A8A48683CA0D3` | `DF7A3F4E…5E5A` | base install (authoritative starting version) |
| 0.5.1 | `CFF7D6B1DC56C56DD17EDD940CB724ECAD0D9DAD55EE255FF7D44C7DD262EF55` | `CEC0298E…D7A6` | first upgrade candidate |
| 0.5.2 | `F45D0D1E22028BEE9DE18E1DDCF7E16C7C8D660B4EC009410F96955BDC5B17C4` | `23CEF129…37D0` | adds migration command |
| 0.5.3 | `13A72BE9D293BA9DD33CC8FEA7AA1618241801D4108CD98EF565155CCDECA85B` | `CAAD611D…D28C` | **current release** (review fixes) |

The frozen Phase 6A portable artifact is untouched:
`dist/phase6a/Teikningayfirferd-portable-phase6a.zip` still hashes
`AA58054FC5D309DFB982949BAAB85683C9C319C3226D7E9C9BA6B4F45A63D2DC`.

---

## B. Portable vs installed build configurations (Checkpoint A)

Two deliberate, separate configurations:

* **Portable/development** — `desktop/src-tauri/tauri.conf.json` (`bundle.active=false`);
  build with `build_release.ps1 -Mode portable` (ZIP). Mutable state:
  `%USERPROFILE%\.teikningayfirferd`.
* **Installed** — `desktop/src-tauri/tauri.installer.conf.json` overlaid via the build
  script. NSIS `currentUser` installer. Mutable state: `%LOCALAPPDATA%\Teikningayfirferd`.

The distribution is a **compile-time constant** (`paths::DISTRIBUTION`, `env!("BIM_DISTRIBUTION")`),
selected by the Cargo feature **`installed`** which `tauri.installer.conf.json` enables through
`build.features`. Using the installer configuration therefore *cannot* produce a portable-root
installer, and the value cannot be spoofed at runtime. It is reported by the `diagnostics`
command (`distribution`, `installed`).

---

## C. NSIS installer facts (Checkpoint B) — PROVEN

| Requirement | Result |
|---|---|
| Windows x64, Rust `x86_64-pc-windows-gnu` | `diagnostics.build_target = x86_64-pc-windows-gnu`, `is_windows_gnu=true`; MSVC never used |
| NSIS `.exe` (not MSI) | `Teikningayfirferd-Setup-0.5.3-x64.exe` produced by `makensis` |
| `currentUser`, no admin | install dir `%LOCALAPPDATA%\Teikningayfirferð`; no elevation |
| Add/Remove Programs | `HKCU\…\Uninstall\{…}` → `DisplayName=Teikningayfirferð`, `DisplayVersion=0.5.3`, `Publisher=BIM Drawing Analysis` |
| Start-menu entry | `%APPDATA%\…\Start Menu\Programs\Teikningayfirferð\Teikningayfirferð.lnk` |
| Desktop shortcut (default) | `…\OneDrive - Sýnisstofnun\Desktop\Teikningayfirferð.lnk` (created in silent install) |
| Working uninstaller | `%LOCALAPPDATA%\Teikningayfirferð\uninstall.exe` |
| Icons | app + installer/uninstaller use `icons/icon.ico` |
| Icelandic installer text | standard NSIS `Icelandic` language + a project-supplied `nsis/Icelandic.nsh` for Tauri's 27 custom `LangString`s (Tauri ships no Icelandic `.nsh`); compiled successfully |

---

## D. Complete engine bundled (Checkpoint C) — PROVEN

* Build script **re-freezes** the engine (`PyInstaller --clean`, onedir) and **stages it fresh**
  into `desktop/src-tauri/engine/`, then asserts the staged `bim_bridge.exe` SHA equals the
  freshly-frozen SHA (fails on a stale sidecar).
* Tauri bundles it as `resources: { "engine/": "engine/" }` → installed at
  `<install>\engine\`. The app resolves it via `resolve_frozen_bridge()` (exe-relative).
* **Installed engine SHA == build-manifest engine SHA** (verified byte-for-byte after install).
* Installed `diagnostics`: `python_path = …\Teikningayfirferð\engine\bim_bridge.exe`,
  `engine_importable=true`, `pymupdf_version=1.27.2.3`, `startup_ok=true`,
  message `Greiningarvélin er tiltæk.`
* Frozen engine `doctor`: `frozen=true`, CPython 3.12.10, PyMuPDF 1.27.2.3.
* No dependency on repository, dev paths, system Python, pip, Node, Rust or PATH.
  `WebView2Loader.dll` is installed next to the executable (160,880 bytes).
* WebView2 handling unchanged: `runtime_guard` (registry + filesystem probe → Icelandic
  `MessageBoxW` + non-zero exit when absent); `webviewInstallMode = skip`.

---

## E. Data protection & separation (Checkpoint D) — PROVEN

| Environment | Root |
|---|---|
| Installed app state | `%LOCALAPPDATA%\Teikningayfirferd` |
| Portable/development state | `%USERPROFILE%\.teikningayfirferd` |
| NSIS install dir (read-only runtime) | `%LOCALAPPDATA%\Teikningayfirferð` |
| Tauri/WebView2 bundle-id dir | `%LOCALAPPDATA%\is.bimreview.teikningar` |

The installed root is deliberately **distinct from the NSIS install dir and the bundle-id dir**,
so the stock uninstaller cannot reach project data. Verified on the workstation:

* The installed app's `diagnostics` reports `app_data_dir=%LOCALAPPDATA%\Teikningayfirferd` and
  `engine_data_root=…\Teikningayfirferd\engine`; it never wrote to the portable root.
* **Portable/dev data was byte-identical before and after every installed-app operation**
  (project DBs, `projects.json`, and the DPAPI credential
  `00000000…0000` under `%USERPROFILE%\.teikningayfirferd\credentials`).
* No user data (DBs, credentials, settings, PDFs) is inside the installer or the staged engine.
* DPAPI handling unchanged: user-scope `CryptProtectData` (flags = 0) + app entropy; the key is
  only stored as a DPAPI blob and injected into the child **environment**, never argv.
* Historical read-only DB guarantees and source-PDF SHA-256 identity re-check unchanged.

**Controlled, optional migration (IMPLEMENTED).** New `migrate_project` command: validates the
source dir, **refuses** a source already inside the app's own root, **copies** (never moves or
deletes) the project's engine data into the installed root, **verifies it byte-for-byte**, asks
the engine to open the copied DB and find the run, then registers it; any failure removes only the
incomplete copy it created. Additionally, in the installed build, `import_project` now **refuses
to register a portable-root directory in place** (directing the user to the copy-based migration),
so the two distributions cannot share one database. Verified live: a synthetic portable project
was migrated (3 files copied, review history preserved: `accepted`), source manifest unchanged;
the guard rejected a portable-root `import_project` and a self-migration.

---

## F. Real installation, upgrade and uninstall on this workstation (Checkpoints G) — VERIFIED

### F.1 Installation
* `Teikningayfirferd-Setup-0.5.0-x64.exe /S` → exit 0. Install dir contains
  `Teikningayfirferd.exe`, `WebView2Loader.dll`, `uninstall.exe`, and `engine\` (29 files,
  incl. `bim_bridge.exe`). Start-menu + desktop shortcuts and ARP registration present.

### F.2 Installed-app end-to-end workflow (synthetic, offline)
Driven through the **installed binary's own IPC** (`window.__TAURI_INTERNALS__.invoke`, i.e. the
exact command surface the Icelandic UI calls) plus the **WebView2 CDP** UI, no live model:

| Step | Result |
|---|---|
| Window opens | title `Teikningayfirferð — Yfirferð teikninga` |
| Create project (structural scan of the chosen folder) | `create_project` → project + run under `…\Teikningayfirferd\engine\prj-…` |
| Local analysis (`grunn`: extract→index→detect) | `start_analysis` → `Greiningu lokið.`, steps `[extract,index,detect]`, 5/5 pages |
| Findings contract | 2 findings (matches Phase 6A synthetic baseline) |
| Human review persisted | `review_finding` accepted; audit event `reviewed_by=DEMO\user` |
| Review history | `review_history` event_count=1, schema 8 |
| PDF.js viewer | drawing loaded (`…/synthetic_phase6c.pdf`, 5 pages) with evidence location; canvas rendered real pixels (923×652) |
| Review panel | shows persisted decision `Samþykkt` and the audit line |
| Restart & re-read | after restart: project, `review_status=accepted`, and history all survived |
| PDF report via **native save dialog** | `generate_review_report` → 7-page Icelandic PDF, 2 findings, 5 evidence images (Win32 dialog automated: set filename + OK) |
| Source PDF integrity | SHA-256 unchanged `90a272c82d57023b6d853b30cacb0284a004d1f1b55a76b0410526d56a6dcedb` before and after the whole workflow |

No terminal window appears; launch is double-click only.

### F.3 Upgrade over an existing installation — VERIFIED (three times)
`0.5.0 → 0.5.1 → 0.5.2 → 0.5.3`, each installed silently over the previous one. After every
upgrade: **one** ARP entry at the new version, **one** Start-menu shortcut, the installed
`Teikningayfirferd.exe` and `engine\bim_bridge.exe` hashes **changed to the new manifest values**,
and the project database hash was **unchanged**. No duplicate registrations; no stale sidecar.
An upgrade test caught a real defect (see §I) which was fixed and re-proven.

### F.4 Uninstall — VERIFIED
`uninstall.exe /S` → exit 0. Removed: install dir, ARP entry, Start-menu and desktop shortcuts.
**Preserved byte-for-byte:** the installed data root (`%LOCALAPPDATA%\Teikningayfirferd` with its
project DB + `projects.json`) **and** the portable/dev root including its DPAPI credential.

**Residual per-user data (explicit):** `%LOCALAPPDATA%\is.bimreview.teikningar` (WebView2 profile
for this app) remains after uninstall; it holds no project data. `%LOCALAPPDATA%\Teikningayfirferd`
is intentionally retained. An interactive uninstall offers a "delete application data" checkbox
which removes only the bundle-id directory, never `Teikningayfirferd`.

---

## G. Reproducible one-command build (Checkpoint H) — IMPLEMENTED

```powershell
# Current release set (installed .exe):
./build_release.ps1 -Mode installed                 # uses the version in tauri.conf.json
./build_release.ps1 -Mode installed -Version 0.5.4  # bump + build next release
# Portable ZIP (separate command; does not overwrite dist/phase6a):
./build_release.ps1 -Mode portable
```

The script: validates the toolchain (Python/PyMuPDF, Node/npm, cargo, Tauri CLI, MinGW — no
MSVC); optionally bumps `tauri.conf.json`/`Cargo.toml`/`package.json` (UTF-8-safe); freezes and
stages the engine and rejects a stale sidecar; builds the frontend and the Tauri app for
`x86_64-pc-windows-gnu`; runs `makensis`; verifies the artifact; writes SHA-256 hashes into
`dist/phase6c/release/build-manifest-<version>.json`; and places
`Teikningayfirferd-Setup-<version>-x64.exe` in `dist/phase6c/release/`. Machine-specific paths
are derived from `%USERPROFILE%` and MinGW is auto-detected.

---

## H. Regressions & adversarial review (Checkpoints I) — PROVEN

| Check | Result |
|---|---|
| Rust suite (`cargo test --features custom-protocol,installed`) | **41 passed, 0 failed** (38 lib incl. new `paths` + migration tests, 3 integration) |
| Frontend `tsc --noEmit` | exit 0 |
| Python engine suite | **708 passed, 3 skipped** (247 s) — matches the Phase 6A baseline |
| NSIS installer contents | resources verified via install (engine present, hashes match) |

**Independent adversarial review** (separate read-only reviewer): verdict **NO BLOCKER**.
Findings raised and addressed:

| Finding | Severity | Resolution |
|---|---|---|
| `build_release.ps1` corrupted its own non-ASCII literals (manifest product mojibake) | HIGH | manifest product now taken from the UTF-8-parsed config; manifest written UTF-8-no-BOM — re-verified `Teikningayfirferð` |
| Installed/portable isolation bypassable via env override / `import_project` in-place | MEDIUM | installed build now refuses registering a portable-root dir in place (directs to copy migration); env overrides remain explicit/documented |
| `migrate_project` could leave an orphan copy if the engine/registry step failed | MEDIUM | all post-copy steps wrapped; failure removes only the fresh copy |
| Hardcoded per-user build paths | MEDIUM | derived from `%USERPROFILE%`; MinGW auto-detected |
| Installer variant depended on an env var | MEDIUM | variant now driven by the `installed` Cargo feature from the installer config (deterministic) |
| `verify_copy` ignored extra destination files | LOW | destination file count now asserted equal |
| `diagnostics.engine_error` not redacted | NOTE | now redacted |

Not independently certified: the above is a builder's report plus a focused peer review, not a
formal certification.

---

## I. Defect found and fixed during acceptance (traceability)

The **upgrade test** surfaced a genuine defect: the version-bump step in `build_release.ps1`
read `tauri.conf.json` through PowerShell 5.1's ANSI default, corrupting the UTF-8 product name
`Teikningayfirferð` → `TeikningayfirferÃ°`. The resulting 0.5.1 installer registered as a
*different* product and would not upgrade the existing install (duplicate ARP entry + shortcut).
Fix: read/write the config files explicitly as UTF-8. The mis-encoded installation was removed
and the upgrade re-proven. This is exactly the class of failure the mission's real-upgrade
requirement exists to catch.

---

## J. Security / regression preservation (Checkpoint I)

Preserved unchanged: Windows-GNU-only compilation; frozen Python/PyMuPDF engine; DPAPI
credential storage (no plaintext on disk, no argv exposure, no logging); explicit separate
cloud-transmission consent; historical read-only DB open; source-PDF SHA-256 identity; the
visual stop/resume job model; human-review audit history; Phase 5J.1 model validation; the
professional report generator; and the advisory, human-review-required presentation of
AI findings. No Defender/SmartScreen/corporate-policy bypass; the installer is **unsigned**
(no code-signing certificate available) — normal SmartScreen warning expected, documented.

---

## K. Remaining gaps (exact, not substituted)

1. **Native "Nýtt verkefni" folder-picker dialog not automated.** The project was created through
   the same backend command the picker drives (`create_project`), and the folder picker itself is
   the stock `tauri-plugin-dialog` shell dialog. This was also open in 6A.
2. **GUI stop/resume not exercised** — the synthetic deterministic run completes before a stop can
   be issued; engine-level resumability is covered by the Python suite.
3. **Report PDF opened/inspected via PyMuPDF** (7 pages, Icelandic, correct content) rather than
   launched in an external PDF viewer application.
4. **WebView2-missing branch** remains IMPLEMENTED but not runtime-triggered (WebView2 present).
5. **Code signing:** unavailable; installer is unsigned.
6. **PyMuPDF AGPL-3.0/commercial** redistribution obligation remains flagged (pre-existing) for
   organizational/legal review before any sharing beyond the bounded internal use.
7. The bundled engine is frozen from the developer-machine Python/PyMuPDF; a clean-toolchain
   rebuild is recommended before wider distribution (pre-existing).

---

## Final classification

```
PHASE 6C PARTIAL — SPECIFIC ACCEPTANCE GAPS
```

The central requirements are **delivered and verified on this workstation**: a genuine Tauri 2
**NSIS `.exe` installer** (`Teikningayfirferd-Setup-0.5.3-x64.exe`,
SHA-256 `13A72BE9…CA85B`) installs per-user without administrator rights, registers in Windows
Installed Apps, creates Start-menu and desktop shortcuts, bundles and launches the current frozen
Python/PyMuPDF engine from the install location, keeps installed and portable/development data
strictly separate, **upgrades in place** across four real versions (replacing binaries and engine
while preserving the project database), and **uninstalls without deleting** user projects,
review history or the DPAPI credential. The installed app runs the full offline workflow
(project → local analysis → findings → human review with audit history → restart persistence →
PDF.js rendering → native-dialog PDF report) with the source PDF byte-identical. Regressions pass
(Rust 41, Python 708, TypeScript 0) and an independent review found **no blocker**.

It is **PARTIAL** rather than ACCEPTED only because three specific interaction acceptance items
listed in Checkpoint G were **not executed exactly as specified** — the native folder-picker
dialog itself (project created via the same command the picker feeds), GUI-driven stop/resume
(the run completes too fast), and opening the generated report in an external PDF viewer — and
code signing is unavailable. These are acceptance-mechanics gaps, not installation,
upgrade, uninstall or data-integrity failures.
