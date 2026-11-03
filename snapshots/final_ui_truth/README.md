# FINAL UI TRUTH — sanitized evidence

Record: `FINAL_UI_TRUTH_AND_PILOT_POLISH_2026-11-03.md`.

| File | Contents |
|---|---|
| `status-display-baseline.json` | Installed 0.9.0 reproduction: 23/100 samples showed the false `not run`/`OCR unknown` pair for ~4.5 s; the stored 44-sheet V2 analysis and 13 current comparisons were correct. |
| `status-display-after-source.json` | Source Tauri/WebView2 app after the correction: 0/100 samples showed the false pair; all in-flight samples showed the loading placeholder. |
| `detailed-save-as.json` | Native detailed report Save As on installed 0.9.0: 47 pages, 1,763,055 bytes, SHA-256 `587D29AF…`; the report was relocated from the dialog's default drawing folder and no source PDF was modified. |
| `tools/summarize_status_probe.py` | Reproduces the status summaries from raw CDP probe JSON. |

No client drawing, project name, path or database is included. The probes used
an isolated byte copy of a preserved local acceptance fixture; the MAIN data
root was not modified.
