# GENERALIZATION-4A evidence

Sanitized evidence for the production duplicate-submission correspondence
integration. See `GENERALIZATION_4A_INTEGRATION_ACCEPTANCE.md` and
`GENERALIZATION_4A_COMPARISON_EVIDENCE.json`.

## What is recorded

- `acceptance-2026-11-07.json` — sanitized production/Results/report/assistant/
  qualification summary (no raw project number, drawing title, client metadata
  or PDF content).
- `screenshots.json` — hashes and the explicit `committed=false` status of the
  native Tauri/WebView2 screenshots. The screenshots themselves contain real
  drawing content and are deliberately not committed.

## Reproduction tools

Both tools only read the real archive PDFs. All generated state is written under
`%TEMP%\kilo\generalization_4a\`; no installed data, MAIN database, DEMO21, USB
content, credential or production project is touched.

```powershell
python snapshots\generalization_4a\tools\setup_gui.py
python snapshots\generalization_4a\tools\export_evidence.py
```

`setup_gui.py` runs the real production `extract → index → detect` path on
`case-USK23070155`, creates a disposable project entry under
`%TEMP%\kilo\generalization_4a\gui\app`, and writes
`setup-summary.json`.

`export_evidence.py` rebuilds the review contract from the isolated database,
re-runs the correspondence pass read-only for timing, asks the deterministic
assistant one factual question, renders both report kinds into the temp root and
writes the sanitized evidence files.

The native source app was launched with isolated
`BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER` roots and
WebView2 remote debugging on an explicit test port. The comparison modal,
both PDF panes and the assistant answer were verified through that target. The
native Save As dialog was not automated.

## Not claimed

- Not independent review.
- Not an installed/frozen release test.
- Not arbitrary drawing-set generalization.
- No provider, cloud, LLM, VLM or OCR inference.
