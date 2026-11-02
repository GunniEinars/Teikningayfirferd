# CORE-Q10 snapshot — canonical grid-axis geometry and classification

Read-only diagnostic projection. **No native comparison, finding or subject
identity is created.**

| Artifact | Purpose |
|---|---|
| `real-run-summary.json` | Fresh 44-sheet run: before/after counts, runtime, the 8 verified positive observations on SHEET-010/012, and all 7 negative inset readings. |
| `before-after.json` | Metric table, audit against the CORE-Q9 inventory, and the read-only write check. |
| `regression.json` | Fresh 44-sheet native regression (44 pages, 2,983 annotations, 1,602 supported, 55 subjects, 13 equal comparisons, 0 different, 0 findings). |
| `fixture-results.json` | 24 synthetic production-pipeline cases (all passed). |
| `suite-isolated.json` | 34 related test files, one fresh process per file (522 passed, 0 failed, 0 crashes). |
| `capability-inventory.json` | Focused inventory with actual owner functions and reuse/risk notes. |
| `tools/classify_run.py` | Reproducible read-only classifier over a disposable run database. |
| `tools/fixture_matrix.py` | Reproducible synthetic fixture matrix summary. |

## Reproduce the real classification

Use a **disposable** run database produced by
`snapshots/core_q8/tools/reference_run.py`; never the installed production
data.

```powershell
python snapshots/core_q10/tools/classify_run.py `
  --db C:\path\to\disposable\bim_review.sqlite3 `
  --out snapshots/core_q10/real-run-full.json
```

The tool opens the database in SQLite `mode=ro`, refuses a database under
`%LOCALAPPDATA%\Teikningayfirferd`, writes no database row, and assigns only
rank-based `SHEET-nnn` presentation labels.

## Reproduce the synthetic matrix

```powershell
python snapshots/core_q10/tools/fixture_matrix.py `
  --out snapshots/core_q10/fixture-results.json
```

The cases are defined in `bim_review_engine/tests/test_core_q10_grid_axes.py`;
each writes a real PDF and runs the production extraction/indexing path.

## Result

The four independently source-inspected `A8`–`A12` repeated spans on SHEET-010
and SHEET-012 are classified `grid_axis_span_confirmed` from the native grid
lines (grid-line-derived relative error ≤ 0.011 %). The seven different-value
secondary/inset readings (`5670`, `5520`, `8520`) are refused as
`inset_or_face_dimension`. No grid comparison is created: the only authority is
`read_only_classification_not_admitted`.

Cross-page grid identity is deliberately **not established**
(`cross_page_identity = not_established`); the grid system is page-scoped.

## Confidentiality

No source file name, drawing number, project name, customer identifier, PDF or
rendered crop is stored here. Sheet labels are rank-based (`SHEET-001` …).
