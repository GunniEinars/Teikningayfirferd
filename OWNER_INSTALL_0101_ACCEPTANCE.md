# Release 0.10.1 — build, install and installed checks (2026-11-17)

Installed production: **0.10.1** (installed 2026-11-17 over 0.10.0, silent per-user `/S`, non-elevated, owner-authorised: "Yes, back up and install"). Unsigned.
USB delivery: **NOT DONE**. The USB drive still holds the 0.10.0 installer; the 0.10.1 USB copy needs fresh owner authorisation.
0.10.0 remains the rollback (see the backup below), with one constraint: a project opened by 0.10.1 is migrated to schema v19 and 0.10.0 can no longer read it.

## Build
* Source: tag `v0.10.1` = commit `cf350ae03e94ade83cca18d2ce42264e660de8f8`, clean tree, release channel, offline WebView2, release OCR (`-ReleaseOcr`).
* Installer `dist/phase6c/release/Teikningayfirferd-Setup-0.10.1-x64.exe`: 348,548,850 bytes, SHA-256
  `A6D8D8B11ECAAC1AC6050A39F55A8F1A565CA185E1476B8B2A933CDE4D03B044` (re-hashed immediately before installing); manifest `build-manifest-0.10.1.json`.
* Gates before the build: isolated engine suite 338 files / 5,564 passed / 0 failed (commit `0c7cd59`), Rust 193 + 3, four packaging guards, `-ValidateOnly`; see `CHANGELOG.md` and `docs/RELEASE_0.10.1_READINESS.md`.

## Backup before installing
`C:\Users\goe\Build\_teikningayfirferd_backups\pre-0.10.1\` holds the 0.10.0 application (`app-0.10.0`, 132 files), the live data root (`data-root`, 2,856 files)
and the 0.10.0 uninstall registry export (`uninstall-0.10.0.reg`). Every file was SHA-256 compared with its source: 0 differences in both trees
(manifests `SHA256-app.txt`, `SHA256-data.txt` in the same folder).

## Install
* Installer exit code 0. Registry entry: `DisplayVersion` 0.10.1, install location `C:\Users\goe\AppData\Local\Teikningayfirferð`.
* Installed `Teikningayfirferd.exe` SHA-256 `70EA11FD54D78AD4E44F1D6CBBEB0561C90F16153D1819C2805A55CC04F12672` and engine `bim_bridge.exe` SHA-256
  `ABC5535004C2163223878C6A3AAECC16FE574E0358DC3318AE912FF082835BF1` (129 engine files); all equal the build manifest.
* The live data root was compared with the pre-install manifest after the install: 2,856 files, **0 differences** (the install did not touch it; the application was not launched).
* Engine smoke test of the INSTALLED frozen `bim_bridge.exe` on an empty isolated data root, called as the app calls it (`services-status --offline-full-review`):
  pdf_reader, vector_geometry, raster_stack, OCR and the raster dimension apparatus available; the local VLM is not packaged (expected). The temporary root was deleted.

## Not done
* The installed GUI was **not** launched, so no live project was opened and none was migrated. The first project the owner opens in 0.10.1 migrates that project to schema v19 (irreversible for 0.10.0; the backup above is the way back).
* Installed-GUI acceptance of 0.10.1 on a disposable data copy (registry repointed, as for 0.10.0), a fresh analysis on real data in the installed build, the Basic-fallback notice, the saved-key path, the English PDF on the final tree, a Defender scan of the 0.10.1 installer, signing, the 0.10.1 USB copy, and a genuinely isolated Windows acceptance environment.
