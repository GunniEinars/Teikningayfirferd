# Release 0.10.1 — build, install and installed checks (2026-11-17)

Installed production: **0.10.1** (installed 2026-11-17 over 0.10.0, silent per-user `/S`, non-elevated, owner-authorised: "Yes, back up and install"). Unsigned.
USB delivery: **COMPLETE (2026-11-17, owner-authorised: "Yes, copy")**. Copied to `D:\Teikningayfirferð-0.10.1\` on the removable 14.6 GB drive D: (installer, `SHA256.txt`, Icelandic `LESTU_MIG.txt`); the copied installer's SHA-256 `A6D8D8B11ECAAC1AC6050A39F55A8F1A565CA185E1476B8B2A933CDE4D03B044` equals the built installer, and all three files are byte-identical to the staged folder `dist\usb\Teikningayfirferd-0.10.1\`. The staged folder was scanned with Microsoft Defender (custom scan, signatures of 2026-11-17, real-time protection on): 0 detections. The drive's existing `Forritun` folder was not touched. The `D:\Teikningayfirferð\` folder with the 0.10.0 installer recorded on 2026-11-15 was **not present** on D: at this time (only `Forritun`), so nothing was overwritten and the 0.10.0 USB state could not be re-checked; the owner confirmed on 2026-11-17 that drive D: is the technical drafter's drive. The read-me describes the 0.10.1 behaviour (bilingual results, local OCR, migration on first write, scan/OCR limits).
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

## Installed acceptance (installed executable, disposable data copy, API key unset) — 2026-11-17, later
The INSTALLED `Teikningayfirferd.exe` (hash above) was run against a disposable copy of the pre-install backup (isolated `BIM_APP_ROOT` = the copy of the data root, `BIM_ENGINE_DATA_ROOT` = its `engine` folder, isolated WebView2 profile, remote-debugging port attached only to the single verified `http://tauri.localhost/` target). The copy's `projects.json` was repointed first (16 of 16 absolute database paths); a first launch with the wrong `BIM_APP_ROOT` showed no projects and touched nothing. The live data root and the installed files were compared afterwards: 2,856 files, 0 differences, installed exe/engine hashes unchanged.
* Release navigation: Verkefni, Niðurstöður, Teikningayfirferð only. Sidebar footer: "Vél innlesanleg · PyMuPDF · Shapely · OCR tiltækt" (English: "Engine importable · … · OCR available").
* **All 16 projects**: project page, Results and Drawing Review opened for each (about 13 s each, 3 views): 0 toasts, 0 error callouts, 0 console/page errors. Results of a 44-page project rendered correctly (coverage panel, findings, assistant chips).
* **Reads do not migrate (correction):** after that walk the 18 databases in the copy were still at schema 18 (16) and 9 (2), all integrity-clean, with no `message_index` table: the read paths open `mode=ro` and never migrate (`bim_bridge._open_readonly`). Earlier notes that "opening a project migrates it" are corrected: migration happens only on a write-capable open (a review decision, a new analysis, a resume) or the explicit `upgrade-database` command.
* **Upgrade proof with the installed engine:** on a second disposable copy of all 18 databases, the installed frozen `bim_bridge.exe upgrade-database` returned ok for 18 of 18: schema 18 -> 19 (16) and 9 -> 19 (2), `integrity_check` ok, no row count decreased, only new tables added (`message_index`; for the two v9 databases the v10-v19 tables).
* English toggle: the interface reloads in English (navigation "Projects / Results / Drawing review", footer in English, Results with no Icelandic headings left); the setting is stored in the copy only.
* Not possible in the installed release exe by design: a fresh analysis outside the production root ("V2-greining má aðeins keyrð í gagnarót þeirrar uppsetningar …", `paths::v2_allowed_root`). The release channel is confined to the production root, so this journey needs a qualification (DEV-identity) build or the source app; it was exercised in the source app on the final tree (no-key local review, Icelandic PDF).

## Not done
* The installed app has not been launched on the REAL data root, so no live project has been opened or migrated by 0.10.1. A project is migrated to schema v19 on its first write (review decision, new analysis, resume), which 0.10.0 cannot read afterwards; the backup above is the way back.
* A fresh analysis in the installed build, the management PDF and the English PDF from the installed build, the Basic-fallback notice, the saved-key path, signing, and a genuinely isolated Windows acceptance environment. (The Defender scan and the USB copy were done later the same day; see the top of this file.)
