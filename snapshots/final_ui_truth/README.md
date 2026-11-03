# FINAL UI TRUTH — sanitized evidence

Record: `FINAL_UI_TRUTH_AND_PILOT_POLISH_2026-11-03.md`.

| File | Contents |
|---|---|
| `status-display-baseline.json` | Installed 0.9.0 reproduction: 23/100 samples showed the false `not run`/`OCR unknown` pair for ~4.5 s; the stored 44-sheet V2 analysis and 13 current comparisons were correct. |
| `status-display-after-source.json` | Source Tauri/WebView2 app after the correction: 0/100 samples showed the false pair; all in-flight samples showed the loading placeholder. |
| `status-display-installed-091.json` | Intermediate installed 0.9.1: 0/100 false labels, 31/100 loading samples, settled correct. |
| `status-display-installed-092.json` | Final installed 0.9.2: 0/100 false labels, 43/100 loading samples, settled on `V2 = Að hluta` / OCR available. |
| `resume-guidance-092.json` | Installed 0.9.2 synthetic V1 early-stop: badge `Rofið`, fresh-full-review guidance, Resume disabled, fresh review enabled; engine guard unchanged. |
| `detailed-save-as.json` | Native detailed report Save As on installed 0.9.0: 47 pages, 1,763,055 bytes, SHA-256 `587D29AF…`; relocated from the dialog's default drawing folder. |
| `detailed-save-as-092.json` | Final installed 0.9.2 detailed Save As: 47 pages, 1,763,047 bytes, SHA-256 `25FCE9A2…`; valid detailed content; relocated from the dialog's default folder. |
| `tools/summarize_status_probe.py` | Reproduces the status summaries from raw CDP probe JSON. |

No client drawing, project name, path or database is included. The probes used
an isolated byte copy of a preserved local acceptance fixture; the MAIN data
root was not modified.
