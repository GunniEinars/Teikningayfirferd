# GENERALIZATION-4B evidence snapshots

This directory contains the sanitized evidence for
`GENERALIZATION_4B_VIEW_SEGMENTATION_ACCEPTANCE.md` (2026-11-07).

## Isolation and redaction

The checks used the real `generalization-1` family `case-USK24030047` and the
preserved duplicate-submission family `case-USK23070155`, both read-only. No
installed MAIN data, `%LOCALAPPDATA%\Teikningayfirferd`, DEMO21, USB content or
accepted 0.9.5 artifact was modified.

Committed evidence contains page SHA-256 identities, view regions, view
designations, counts, scale denominators, printed dimension values needed for
the subject-identity argument, and sanitized native-app results. It does **not**
contain PDFs, rendered drawing images, project numbers, drawing titles, client
names or database copies. The GUI root and reports live only under `%TEMP%`.

## Files

| File | Meaning |
|---|---|
| `raw-case-USK24030047.json` | Fresh production-pipeline counts for the demonstrated family. |
| `raw-corpus-after.json` | Aggregate before/after counts for all 19 preserved families after re-index in disposable copies. |
| `gui-acceptance.json` | Sanitized isolated Tauri/WebView2 Results, contract, assistant and report results, plus the disclosed launch incident. |
| `tools/run_case.py` | Fresh extract→index→detect run for one family. |
| `tools/reindex_corpus.py` | Force re-index a disposable copy of each preserved case and collect counts. |
| `tools/build_evidence.py` | Build `GENERALIZATION_4B_VIEW_GROUND_TRUTH.json` and `GENERALIZATION_4B_SUBJECT_EVIDENCE.json`. |
| `tools/setup_gui.py` | Build the isolated native-app root. |
| `tools/launch_gui.ps1` | Launch the debug Tauri app with isolated `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/WebView2 profile and CDP on port 9334. |
| `tools/cdp_eval.ps1` | Evaluate a JS expression on the verified `http://127.0.0.1:1420/` WebView2 target. |

## Reproducing

The corpus paths are environment variables; no client path is stored in source.

```powershell
$env:BIM_G4B_CASE = "<case-USK24030047 folder containing the PDFs>"
$env:BIM_G4B_BASELINE_DB = "<preserved baseline case bim_review.sqlite3>"
$env:BIM_G4B_NEW_DB = "<re-indexed disposable case bim_review.sqlite3>"
$env:BIM_G4B_BASELINE_ROOT = "<baseline-final\data>"
$env:BIM_G4B_ORIGINALS_ROOT = "<generalization-1\originals>"
python snapshots\generalization_4b\tools\run_case.py
python snapshots\generalization_4b\tools\reindex_corpus.py
python snapshots\generalization_4b\tools\build_evidence.py
python snapshots\generalization_4b\tools\setup_gui.py
powershell -NoProfile -ExecutionPolicy Bypass -File snapshots\generalization_4b\tools\launch_gui.ps1
```

The native app must be closed between runs. The `launch_gui.ps1` script sets the
isolated roots itself; never launch the UI acceptance without them.
