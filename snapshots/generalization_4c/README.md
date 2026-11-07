# GENERALIZATION-4C evidence bundle

Sanitized, reproducible evidence for the termination-grounded dimension
membership and value-independent subject-binding slice. The production record is
`GENERALIZATION_4C_SUBJECT_BINDING_ACCEPTANCE.md`; the machine-readable
deliverables are `GENERALIZATION_4C_GROUND_TRUTH.json` and
`GENERALIZATION_4C_SUBJECT_EVIDENCE.json` at the repository root.

## Files

| File | Contents |
|---|---|
| `raw-corpus-after.json` | Per-family re-index counts: pages, views, annotations, status, stage totals, comparisons/findings, wall time. |
| `audit-subject-evidence.json` | Every stage-D record re-checked against preserved native geometry: printed text, both terminations, the dimension line, value/span agreement, explicit view, identity collisions. |
| `suite-isolated.json` | Fresh-process per-file Python suite result (not a single-process full-suite claim). |
| `gui-observation.json` | Isolated Tauri/WebView2 observation: project, Results, assistant, reports, provider, safety boundaries. |
| `tools/reindex_and_measure.py` | Read-only baseline → disposable copy → production index/detect → aggregate measurement. |
| `tools/audit_subject_evidence.py` | Source audit of every stage-D annotation. |
| `tools/sample_ground_truth.py` | Reviewer-facing sample with nearby printed text; writes to the temp root only. |
| `tools/build_ground_truth.py` | Builds the committed `GENERALIZATION_4C_GROUND_TRUTH.json` from selected rows. |
| `tools/build_evidence.py` | Builds the committed `GENERALIZATION_4C_SUBJECT_EVIDENCE.json`. |
| `tools/setup_gui.py` | Creates an isolated GUI root and project from a real family. |
| `tools/launch_gui.ps1` | Launches the source Tauri/WebView2 app with isolated roots and CDP port 9335. |
| `tools/cdp_eval.ps1` | Evaluates expressions in the verified isolated application target. |
| `tools/verify_gui_run.py` | Builds both reports and the review contract from the isolated run. |

## Isolation

All generated state is under `%TEMP%\kilo\generalization_4c\`:

- `reindex\<case>\bim_review.sqlite3` — disposable copies of the preserved
  baseline databases;
- `gui\app`, `gui\engine`, `gui\webview2` — isolated application roots;
- `renders\` — optional reviewer crops (never committed);
- `report-check\` — disposable report builds.

The original PDFs, the preserved baseline, `%LOCALAPPDATA%\Teikningayfirferd`,
MAIN data, the USB copy and the accepted 0.9.5 installation are read only or not
touched.

## Reproduce

```powershell
$env:BIM_G4C_BASELINE_ROOT = "C:\Users\goe\Build\drawing-corpus\generalization-1\analysis\baseline-final\data"
$env:BIM_G4C_ORIGINALS_ROOT = "C:\Users\goe\Build\drawing-corpus\generalization-1\originals"
cd bim_review_engine
python ..\snapshots\generalization_4c\tools\reindex_and_measure.py
python ..\snapshots\generalization_4c\tools\audit_subject_evidence.py
python ..\snapshots\generalization_4c\tools\build_ground_truth.py
python ..\snapshots\generalization_4c\tools\build_evidence.py

$env:BIM_G4C_CASE = "C:\Users\goe\Build\drawing-corpus\generalization-1\originals\case-USK24030047"
$env:BIM_G4C_GUI_ROOT = "$env:TEMP\kilo\generalization_4c\gui"
python ..\snapshots\generalization_4c\tools\setup_gui.py
```

Do not commit rendered drawing crops or any real drawing text.
