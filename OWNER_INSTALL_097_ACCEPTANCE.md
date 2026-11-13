# Teikningayfirferð 0.9.7 — Final Owner Installation Acceptance

**Record date:** 2026-11-12
**Scope:** Controlled per-user installation of the verified, existing 0.9.7
production installer over the owner's installed 0.9.6 production application.
**Verdict:** **PASS — 0.9.7 installed and verified.**
**Restoration required:** No.

This record documents an owner-authorized operational installation. It is not an
independent review, a new release build, or a change to engineering logic. No
source, schema, comparator, evidence, provider, OCR/VLM model or packaging rule
was changed. The installed application and its production data remain the owner's
live production state.

## Authorization and method

- The owner explicitly authorized this one controlled production installation
  and prohibited installing DEV, PILOT or BETA.
- The installer was run once with ordinary Windows user permissions as
  `STOFA\goe` at Medium integrity / non-elevated. No administrator privileges,
  virtualization, IT involvement or security-policy bypass was used.
- The installer's configured NSIS `installMode` is `currentUser`; the install
  root is `%LOCALAPPDATA%\Teikningayfirferð` and the data root is
  `%LOCALAPPDATA%\Teikningayfirferd`.

## Pre-install verification

| Item | Result |
|---|---|
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.7-x64.exe` |
| Installer bytes | 345,599,526 |
| Installer SHA-256 | `0BC6314CB92617AE757F38C5DD39AF1DB7833B884EFF9B36CA0CD5ACCC351527` |
| Expected SHA-256 match | **PASS** |
| USB copy | `D:\Teikningayfirferð\Teikningayfirferd-Setup-0.9.7-x64.exe`, same SHA-256 and size; unchanged |
| Running app/bridge processes before install | 0 |
| Installed app before | 0.9.6, `Teikningayfirferd.exe` SHA-256 `3E460A2420B14636903C915927807984B36EBE3F55346788F21FC10BA39C067B` |
| Registered projects / databases | 16 / 18 |
| Database integrity before | All 18 `PRAGMA integrity_check = ok` |
| Native Save As / DB write state before | All databases unlocked; no WAL to recover |

### Backup created and verified

A fresh backup was created outside the repository at:

`C:\Users\goe\Build\_teikningayfirferd_backups\pre-0.9.7\`

- `app-0.9.6\` — 132 files, 329,543,639 bytes; SHA-256 manifest identical to the
  source (132/132).
- `data\` — 2,855 files, 664,631,018 bytes; SHA-256 manifest identical to the
  source (2,855/2,855).
- `before-state.json`, `baseline-before.json`, app/data/drawing manifests and
  before/after comparison records are retained alongside the backup.

All existing project registrations, review decisions and review history were
included in the verified backup.

## Installation

| Item | Result |
|---|---|
| Command | Existing 0.9.7 production installer, silent per-user (`/S`) |
| Exit code | 0 |
| Elapsed | 80.4 s |
| Elevated | No (Medium integrity) |
| Installed app version | **0.9.7** |
| Installed `Teikningayfirferd.exe` SHA-256 | `3B6487BF6F404F0675B6FB5CE801D72634AC93DA52E643B12202ABE07BF29531` (matches build manifest) |
| Installed `engine/bim_bridge.exe` SHA-256 | `3FB89CDDFC2AF1030776F346B118414024D6117316C09271724E5D43AF4E2C73` (matches build manifest) |
| Engine files | 129 |
| Uninstaller / registry version | 0.9.7 / 0.9.7 |
| App directory diff vs 0.9.6 | Exactly the 4 expected files: main exe, engine `bim_bridge.exe`, OCR `QUALIFICATION_AUTHORIZED` marker, uninstaller; no leftovers |

## Installed verification

The actual installed 0.9.7 Tauri/WebView2 application was driven through its own
verified WebView2 CDP target (`http://tauri.localhost/`) with an isolated WebView2
profile and the **real production data root**. No drawing content was transmitted.

| Check | Result |
|---|---|
| Correct product name and version | **PASS** — `Teikningayfirferð`, 0.9.7; About/product metadata from the installed exe |
| Existing projects and databases accessible | **PASS** — 16 projects listed; 18 databases readable |
| Historical reviewer decisions preserved | **PASS** — accepted finding `R-H1` retained; review history shows `Óyfirfarið → Samþykkt`, reviewer `STOFA\goe`, timestamp and note preserved |
| Review-history arrow displays `→` | **PASS** — literal U+2192 in the review history and comparison rows |
| Legacy comparisons correctly marked historical | **PASS** — 44-sheet run: `NÚVERANDI SAMANBURÐIR 0` / `SAGA (ÚRELT) 9`; real 116-sheet legacy run: `NÚVERANDI SAMANBURÐIR 0` / `SAGA (ÚRELT) 330`; comparison detail states the record is preserved history and excluded from current totals |
| Coverage wording reports not-evaluated where applicable | **PASS** — 44-sheet run shows `Lokið með takmörkunum`, `Hlutaþekja` and the zero-findings-is-not-clean note; real 116-sheet legacy run shows `Þekja ekki metin í þessari keyrslu (116 síður skráðar)` and never a fabricated `0 / 116` |
| Existing Results and drawing evidence load | **PASS** — Results rendered 44/44 pages, 1 finding, review state; comparison detail rendered two painted PDF panes (309×218 canvases) |
| Both PDF report types save correctly | **PASS** — installed frozen engine generated management (4 pages, 124,702 bytes, SHA-256 `c066c921…`) and detailed (12 pages, 261,374 bytes, SHA-256 `c35ccf0d…`) reports with `saved=true`, report version 1.5.35 |
| Assistant reports accurate engineering counts | **PASS** — offline assistant answered `Samanburðir í gildi: 0`, `9 eldri samanburðarfærslur` preserved as history, no fabricated clean result |
| Application closes and restarts successfully | **PASS** — graceful `WM_CLOSE`, full exit; restart loaded 16 projects and reproduced the same results/review state |
| No orphan bridge or OCR processes | **PASS** — 0 app/bridge processes after each close |
| No unintended changes to original drawings | **PASS** — 116-sheet and 45-sheet source folders byte-identical before/after |
| Disposable project for new analysis | Not required — all verification was read-only; no new analysis was run |

### Database and data integrity after the runtime session

- All 18 databases: `PRAGMA integrity_check = ok`.
- All 18 database SHA-256 values unchanged.
- All `user_version` values unchanged; all key table counts and review states
  unchanged.
- The full data root was byte-identical before vs after the runtime session
  (2,855/2,855 files, including `projects.json`) — no accidental migration,
  reindex or review write.
- Source drawing folders byte-identical (116 + 45 files).

## USB delivery

The verified USB copy is intact and was not modified:

`D:\Teikningayfirferð\Teikningayfirferd-Setup-0.9.7-x64.exe`
(345,599,526 bytes; SHA-256
`0BC6314CB92617AE757F38C5DD39AF1DB7833B884EFF9B36CA0CD5ACCC351527`), with
`LESTU_MIG.txt`.

## Remaining concrete issues / limitations

- The installer remains **unsigned**. Signing/vendor determination for general
  signed distribution is still outstanding; this is a distribution issue, not an
  installation failure.
- The native OS **Save As dialog** for the installed UI was not automated. Both
  PDF kinds were generated by the same installed frozen engine `review-report`
  command the UI invokes, with `saved=true`; the report file picker itself is not
  part of this record.
- Acceptance drove the installed app through its own WebView2 CDP target using an
  isolated WebView2 profile. No provider/network request was made.
- No new engineering analysis was run, so no disposable project was created.

## Evidence

- `snapshots/owner_install_097/acceptance.json` — machine-readable summary.
- `C:\Users\goe\Build\_teikningayfirferd_backups\pre-0.9.7\` — verified pre-install
  backup and before/after manifests (outside the repository; not committed).
- Generated report PDFs and validation text are retained under
  `%TEMP%\kilo\verify_097\reports\` for the session and are not committed.
- Authoritative status statements were updated in `README.md`, `AGENTS.md`,
  `RELEASING.md`, `BUILD.md`, `TESTING.md`, `ARCHITECTURE.md` and `CHANGELOG.md`.
