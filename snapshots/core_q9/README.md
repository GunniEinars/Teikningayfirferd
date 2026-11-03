# CORE-Q9 snapshot — verified grid-span subject association

Read-only investigation. **No production source changed.**

| Artifact | Purpose |
|---|---|
| `grid-span-inventory.json` | Per-sheet axis labels, 127 endpoint matches, 475 refusals, 108 outermost-selected grid spans, 19 excluded inset/duplicate rows, 13 repeat groups. |
| `fixture-results.json` | 15 real-PDF fixtures through the production extract/index/detect path. |
| `regression.json` | Fresh 44-sheet native regression; field-identical to `snapshots/core_q8/regression.json`. |
| `before-after.json` | Before/after metric table (no production change). |
| `suite-isolated.json` | 28 focused test files, one fresh process per file (390 passed). |
| `tools/grid_span_inventory.py` | Reproducible inventory tool (read-only SQLite). |
| `tools/grid_fixture_matrix.py` | Reproducible 15-case fixture harness. |

## Reproduce the inventory

Use a **disposable** run database produced by
`snapshots/core_q8/tools/reference_run.py`; never the installed production
data.

```powershell
python snapshots/core_q9/tools/grid_span_inventory.py `
  --db C:\path\to\disposable\bim_review.sqlite3 `
  --out snapshots/core_q9/grid-span-inventory.json
```

The tool refuses a database under `%LOCALAPPDATA%\Teikningayfirferd`, records
only rank-based sheet labels, and writes no source database row.

## Reproduce the fixtures

```powershell
python snapshots/core_q9/tools/grid_fixture_matrix.py `
  --work-dir $env:TEMP\core-q9-fixtures `
  --out snapshots/core_q9/fixture-results.json
```

## Result

Real repeated grid spans exist (4 independently verified relationships between
two related plan quadrants), but the canonical grid model is single-character
(`A`–`H` / `1`–`9`) and the real drawings use multi-character `A<n>` labels for
both directions. Endpoint proximity alone would also bind inset dimensions
(`5670`/`5520` at `A9`–`A10`, `8520` at `A14`–`A15`) to the same axis pair.

A safe correction requires a canonical multi-character axis-label and grid-line
geometry model, a deterministic grid-span-vs-inset property classifier, a
grid-system scope, and truthful contract/PDF/UI presentation. That is a broader
architectural change than one bounded CORE-Q9 correction, so this slice is
**NO-CHANGE**.

## Confidentiality

No source file name, drawing number, project name, customer identifier or
rendered crop is stored here. Sheet labels are rank-based (`SHEET-001` …).
