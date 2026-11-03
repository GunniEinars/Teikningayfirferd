# CORE-Q8 evidence bundle

This directory contains the reproducible evidence for
`CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md`.

All real-collection artifacts are sanitized: client drawing numbers, titles,
file names and project identifiers are not recorded. Sheets are referred to by
snapshot-local discovery ranks (`SHEET-001` … `SHEET-044`). Printed element
marks (`U1`, `U2`, `HEB160`) and millimetre values are retained because they are
required to audit the engineering meaning.

## Artifacts

| File | Purpose |
|---|---|
| `baseline.json` | Verified HEAD/tree/branch, versions and environment |
| `capability-inventory.json` | The 16 focused capabilities with file/function evidence |
| `real-funnel.json` | Real 44-sheet funnel, subject distribution, view-link counts and the 13-comparison audit |
| `regression.json` | Independent re-run at HEAD (native-only) with the same engineering result |
| `ground-truth.json` | Independent real qualification set, including `PENDING_ENGINEER_REVIEW` items |
| `fixture-results.json` | 15 synthetic production-pipeline cases with expected vs observed outcomes |
| `before-after.json` | Real and synthetic before/after metrics (identical; no production change) |
| `suite-isolated.json` / `.log` | Partial fresh-process Python suite (47/236 files; 1 documented failure; 2 environment-gated skips) |
| `tools/real_funnel.py` | Read-only sanitized funnel generator |
| `tools/reference_run.py` | Reproducible native-only real-collection runner |
| `tools/fixture_matrix.py` | Synthetic fixture matrix through the production pipeline |

## Reproduction

From the repository root, with an isolated disposable data directory:

```powershell
# 1. Re-run the real collection (read-only source, native-only, no provider)
python snapshots/core_q8/tools/reference_run.py `
  --source-root "<real 44-sheet collection>" `
  --data-dir "<fresh disposable temp dir>" `
  --out snapshots/core_q8/regression.json

# 2. Regenerate the sanitized funnel from an isolated copy of the run database
python snapshots/core_q8/tools/real_funnel.py `
  --db "<disposable copy>/bim_review.sqlite3" `
  --out snapshots/core_q8/real-funnel.json

# 3. Regenerate the synthetic fixture matrix
python snapshots/core_q8/tools/fixture_matrix.py `
  --work-dir "<fresh temp dir>" `
  --out snapshots/core_q8/fixture-results.json

# 4. Focused CORE-Q8 suite
cd bim_review_engine
python -m pytest tests/test_core_q8_detection_qualification.py -q
```

`real_funnel.py` refuses to open the installed production data directory. The
reference runner refuses to write inside `%LOCALAPPDATA%\Teikningayfirferd` and
requires a fresh data directory.

## Result

No production source changed. The real collection remains at 13 type-level
equality comparisons, 0 discrepancies and 0 findings. The only value-producing
comparison candidates cross the deliberate CORE-Q1 property boundary and remain
`PENDING_ENGINEER_REVIEW`.
