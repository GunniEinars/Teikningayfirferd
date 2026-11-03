# CORE-REPORTS-1 evidence

This directory is sanitized synthetic evidence for
`CORE_REPORTS_1_PDF_REPORTING_ACCEPTANCE.md`. It contains no employer/client
drawing content and no installed database.

## Provenance

- Fixture builder: `snapshots/core_results_9/tools/build_fixture.py` (preserved
  CORE-RESULTS-9 production-pipeline synthetic fixture).
- Report builder: `bim_engine.report_pdf.build_review_report_pdf` at source HEAD
  `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472` plus the CORE-REPORTS-1 uncommitted
  corrections.
- Report version: 1.5.8. Contract version: 1.32.1.
- Fixture and rendered work roots are disposable `%TEMP%\kilo\core_results_9\...`
  directories. Paths embedded in the synthetic PDFs are those test paths.

## Reproduce the report matrix

From the repository root:

```powershell
python snapshots\core_reports_1\tools\report_probe.py --force
```

The command rebuilds the synthetic fixture, derives stale / unavailable-source /
empty variants, writes `reports/`, `text/`, `rendered/` and
`probe-summary.json`, and exits nonzero on any failed assertion. It refuses a
work root without `core_results_9`. Stop the debug app before `--force`: the
work root also holds its disposable WebView2 profile.

## Reproduce the native export

1. Start the debug source app with isolated roots:

```powershell
$root="$env:TEMP\kilo\core_results_9\core_reports_1_probe\base"
$env:BIM_APP_ROOT="$root\app"
$env:BIM_ENGINE_DATA_ROOT="$root\engine"
$env:WEBVIEW2_USER_DATA_FOLDER="$root\webview2"
$env:BIM_DEBUG_WS_PORT="9334"
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--remote-debugging-port=9334 -force-renderer-accessibility"
$env:PATH="C:\msys64\mingw64\bin;$env:PATH"
cd desktop; npm run tauri dev
```

2. In another terminal:

```powershell
node snapshots\core_reports_1\tools\native_export_probe.mjs `
  --out "$env:TEMP\kilo\core_reports_1\ui_final"
```

The probe drives the existing Results report card, exports management / detailed
/ confirmed-neutral-no-evidence reports, checks the UI page count against the
PDF, opens the last report, and verifies the cancel notice. The save helper
writes only an absolute path inside a disposable `core_reports_1` root.

## Contents

| Path | Meaning |
|---|---|
| `probe-summary.json` | 13 variants, page counts, hashes, assertions, selected renders |
| `reports/*.pdf` | Production-builder synthetic PDFs |
| `text/*.txt` | Extracted per-page text |
| `rendered/<variant>/` | Selected rendered pages used for visual inspection |
| `native/native-export.json` | Native UI controls, paths, page counts and diagnostics |
| `native/*.pdf` | PDFs actually saved through the native Save As dialog |
| `suite-isolated*.json` | Python suite evidence (full run and re-runs) |
| `tools/report_probe.py` | Deterministic report matrix |
| `tools/native_export_probe.mjs` | CDP native export probe |
| `tools/save_as_dialog.ps1` | Bounded Save As/cancel driver |

The PDFs are evidence artifacts, not acceptance of engineering accuracy or a
release. Installed/frozen export and release remain NOT VERIFIED.
