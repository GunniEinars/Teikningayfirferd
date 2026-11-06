# Single and bulk review visibility — evidence snapshots

Verification evidence for `REVIEW_VISIBILITY_CONSISTENCY_ACCEPTANCE.md`
(2026-11-06, released 0.9.5).

## Isolation and redaction

- The native runs used the actual Tauri/WebView2 **debug source application**
  (`npm run tauri dev`) with `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and
  `WEBVIEW2_USER_DATA_FOLDER` pointed at the disposable
  `%TEMP%\kilo\core_results_9\bulk` root.
- The fixture is the preserved 38-finding synthetic production-pipeline run
  produced by `snapshots/bulk_review/tools/build_fixture.py` (real synthetic
  PDFs, production extract → index → detect path, two projects).
- `%LOCALAPPDATA%\Teikningayfirferd` (MAIN) was not read or written by these
  probes. No client drawing, project metadata or production review ledger is
  included.
- The JSON evidence contains only synthetic finding ids, status labels, counts,
  class names and booleans. The SQLite verifier records the disposable database
  path as redacted.
- The screenshots show only the synthetic fixture.

## Reproduce

```powershell
# 1. Build the disposable 38-finding fixture (real synthetic PDFs).
python snapshots\bulk_review\tools\build_fixture.py --force

# 2. Launch the actual Tauri/WebView2 debug app against it.
$root = "$env:TEMP\kilo\core_results_9\bulk"
$env:BIM_APP_ROOT = "$root\app"
$env:BIM_ENGINE_DATA_ROOT = "$root\engine"
$env:WEBVIEW2_USER_DATA_FOLDER = "$root\webview2"
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=9335 -force-renderer-accessibility"
$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"
cd desktop; npm run tauri dev

# 3. Run the single/bulk review workspace probe.
cd ..
node snapshots\review_visibility_unification\tools\native_visibility_probe.mjs `
  --out snapshots\review_visibility_unification\native-visibility.json

# 4. Close the app, relaunch it against the same fixture, then verify persistence.
node snapshots\review_visibility_unification\tools\native_restart_visibility_probe.mjs `
  --out snapshots\review_visibility_unification\native-restart.json

# 5. Verify the explicit Results status filters and the authoritative SQLite rows.
node snapshots\review_visibility_unification\tools\native_results_filter_probe.mjs `
  --out snapshots\review_visibility_unification\native-results-filters.json
python snapshots\review_visibility_unification\tools\verify_sqlite.py `
  --db "$env:TEMP\kilo\core_results_9\bulk\engine\prj-coreresults9a01\data\bim_review.sqlite3" `
  --out snapshots\review_visibility_unification\native-sqlite.json
```

## Files

| File | Meaning |
|---|---|
| `native-visibility.json` | 17-step native acceptance: single and bulk review under Virkar/Allar/Hafnað, all four decisions, filter preservation, visible status labels and the two PDF panes retained under Allar |
| `native-restart.json` | Fresh-process restart: 32 actionable rows, 38 under Allar, 6 under Hafnað, project B isolated, project A state restored |
| `native-results-filters.json` | Explicit Results `Óyfirfarið`/Allar/`Hafnað` filters after single and bulk rejection |
| `native-sqlite.json` | Authoritative SQLite verification: 38 rows, exact status counts, 31 append-only events, revision sequences |
| `installed-native-visibility.json` | Installed 0.9.5 frozen-app run of the same 17-step single/bulk workspace acceptance |
| `installed-native-restart.json` | Installed 0.9.5 fresh-process restart and project-isolation verification |
| `installed-native-results-filters.json` | Installed 0.9.5 explicit Results status-filter verification |
| `installed-native-sqlite.json` | Installed 0.9.5 authoritative SQLite verification |
| `installed-engine-diagnostics.json` | Installed frozen-engine OCR availability, grounded-assistant answer and both PDF report kinds |
| `screenshots/01-allar-rejected-evidence.png` | Allar keeps a `Hafnað` row selected with both PDF evidence panes |
| `screenshots/02-virkar-hides-rejected.png` | Virkar hides rejected rows without changing the filter |
| `tools/native_visibility_probe.mjs` | Single/bulk workspace acceptance driver |
| `tools/native_restart_visibility_probe.mjs` | Restart and project-isolation driver |
| `tools/native_results_filter_probe.mjs` | Results status-filter driver |
| `tools/verify_sqlite.py` | Read-only SQLite assertion and summary |

## What is proven and what is not

Proven by execution: a persisted rejection leaves Virkar/`Óyfirfarið` but
remains visible with `Hafnað` under Allar and `Hafnað`; both single and bulk
review keep the chosen filter, never silently widen it, and retain the selected
finding and marked PDF evidence under Allar. All four decisions and both review
paths produce the same visibility. SQLite revisions/events, restart persistence
and project isolation agree with the UI. The same acceptance passed on the
installed 0.9.5 frozen application against this isolated fixture
(`installed-native-*.json`).

Not verified here: native Save As was not part of this UI-only slice;
real-world drawing accuracy, providers, OCR and VLM are out of scope.
