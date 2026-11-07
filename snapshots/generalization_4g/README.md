# GENERALIZATION-4G evidence snapshot

Sanitized evidence for the cross-drawing printed-reference distinction and the
real-corpus subject-correspondence qualification.

## Contents

| File | Purpose |
|---|---|
| `cross-drawing-reference-measurement.json` | Read-only projection of the preserved 44-sheet reference collection after the correction. Snapshot-local `SHEET-NNN` labels only; no drawing number, title, file name or path. |
| `native-acceptance.json` | Actual Tauri/WebView2 debug source-app observations against isolated roots. Sanitized. |
| `suite-isolated.json` | Fresh-process isolated Python suite result. |
| `tools/measure_view_references.py` | Reproducible sanitized measurement (`--db` / `--out`). |
| `tools/launch_gui.ps1` | Launches the source app with disposable `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` / WebView2 roots. |

## Reproduction

The real drawing collections are authorized local material and are not stored in
this repository. Set the collection root through the existing CORE-Q8 reference
tool or an equivalent isolated run, then:

```powershell
python snapshots/generalization_4g/tools/measure_view_references.py `
  --db <isolated bim_review.sqlite3> `
  --out snapshots/generalization_4g/cross-drawing-reference-measurement.json
```

The measurement is read-only. It does not run a provider, OCR, VLM, V2 or any
write path.

## Scope boundary

A printed view reference is navigation/context evidence. It is not proof that two
views depict the same physical component. This snapshot records no same-component
identity, no new comparison and no finding.
