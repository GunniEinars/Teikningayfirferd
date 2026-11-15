# Release 0.10.0 — build, install and installed acceptance (2026-11-15)

Installed production: **0.10.0** (installed 2026-11-15 over 0.9.7, silent per-user `/S`, non-elevated). Unsigned.
USB delivery: **COMPLETE (2026-11-15)**. Copied to `D:\Teikningayfirferð\` on a removable 15.7 GB drive (installer, `SHA256.txt`, `LESTU_MIG.txt`); the copied installer's SHA-256 `5C55B8B64128C1420ED7298D2072917B902ED17725E27AB05865960C733F6A4D` equals the built installer, and all three files are byte-identical to the staged folder `dist\usb\Teikningayfirferd-0.10.0\`. The drive had no earlier 0.9.7 copy folder, so nothing was overwritten; its existing `Forritun` folder was not touched. Whether this is the drafter's drive is the owner's to confirm.

## Build
* Source: tag `v0.10.0` = commit `e6957274dbf778386e5b60bfafed6e2d88ffc02c`, clean tree, release channel, offline WebView2, release OCR.
  The first attempt (commit `07c771a`) stopped before any artifact because `build_release.ps1` pinned 17 assistant intents (engine has 18);
  the pin was fixed in `e695727` and nothing was written by the failed attempt.
* Installer `dist/phase6c/release/Teikningayfirferd-Setup-0.10.0-x64.exe`: 346,456,240 bytes, SHA-256
  `5C55B8B64128C1420ED7298D2072917B902ED17725E27AB05865960C733F6A4D`; manifest `build-manifest-0.10.0.json`.
* Installed `Teikningayfirferd.exe` SHA-256 `85311BB89DD56835D91310C25B06746C8A85AA04D955CA06822111B2727DBAF0`; engine `bim_bridge.exe`
  SHA-256 `C7E3BDAB6A3A72C5A1E66DA66E0154E4B4FF48EC80A673A2DF6168A2F88B2340` (129 engine files); all match the manifest.
* Gates before the build: `docs/BASELINE_TEST_FAILURES.md` successor note 4; upgrade proof: `UPGRADE_PROOF_0.10.0.md`.

## Backup before installing
`C:\Users\goe\Build\_teikningayfirferd_backups\pre-0.10.0\` holds the 0.9.7 application (132 files), the live data root (2,856 files) and
the 0.9.7 uninstall registry export, each SHA-256 verified equal to its source before the install (manifests in the same folder).
The 0.9.7 installer remains in `dist/phase6c/release/` and on the USB (`D:\Teikningayfirferð`, not touched).

## Installed acceptance (installed executable, data copy, API key unset)
The INSTALLED executable was run against the disposable copy of the live data (isolated `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/WebView2
profile, remote-debugging port attached only to the `http://tauri.localhost/` target):
* Release navigation: Verkefni, Niðurstöður, Teikningayfirferð only (no V2 DEV, no Þátttökumat). Settings: "Enginn lykill".
* All 16 projects: project page, Results and Drawing Review load in the frozen engine, no toast, no failed request, no console error.
* Detailed review PDF created by the frozen engine through the app's native Save As: 9 pages, Icelandic, no host path.
* English toggle and back: interface switches and reloads; English Review pane titles ("Source drawing", "Related drawing") unclipped
  with tooltips; no clipped controls. Icelandic pane titles remain clipped by the narrow toolbar (as in 0.9.7) but now carry the full
  text as a tooltip. Settings: a click inside a field keeps the drawer open; the backdrop closes it.
* Not exercised in the installed build: the management PDF (same engine path as the detailed one, verified from source in EV-15A-N),
  a fresh analysis, the resumable-run notice, signing.
* First launch on the REAL data root (Verkefni page of the last project opened): the live data root was compared byte-for-byte afterwards:
  one `-shm` file differs (the WAL shared-memory index of the project that opened); all databases and files are otherwise identical.
