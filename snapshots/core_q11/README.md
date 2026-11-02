# CORE-Q11 grid-axis engineering-review evidence

Read-only evidence from `CORE_Q11_GRID_AXIS_ENGINEERING_REVIEW_RESULT.md`.
No production source, database schema, comparator, comparison admission,
finding, Results UI, PDF report, provider, OCR/VLM, installer or installed data
was changed.

## Files

| File | Content |
|---|---|
| `readiness-summary.json` | Counts and limits: **7** ready page-pair relationships, **356** requiring more evidence, **28** blocked by page-wide unresolved axis identity, **10** unconfirmed CORE-Q9 rows |
| `engineer-review-package.json` | 108 confirmed observations, 28 refusals, 13 repeated families, 391 page-pair candidates with readiness and inspection evidence |
| `adversarial-checks.json` | Invariant and provenance results from `tools/verify_package.py` |
| `data/classification-slim.json` | CORE-Q10 projection reduced to grid-confirmed and grid-refused rows (non-grid rows omitted) |
| `data/source-inspection.json` | Independent visual inspection: manual readings, page ROIs, source hashes, render hashes and annotation identities; no image stored |
| `data/reconciliation.json` | Recomputed comparison of the preserved CORE-Q9 and fresh 44-sheet runs |
| `data/reconciliation-inputs.json` | Sanitised 1,602-row inputs for both runs plus the 44 source hashes; sufficient to recompute the comparison |
| `data/regression-fresh.json` | Fresh 44-sheet reference run baseline (44 pages, 2,983 annotations, 55 subjects, 13 equal comparisons, 0 findings) |
| `tools/build_review_package.py` | Builds the review package and validates inspection provenance |
| `tools/verify_package.py` | Checks classification, inspection, reconciliation and package invariants |
| `tools/reconcile_runs.py` | Deterministic row/source-hash reconciliation |
| `tests/test_review_package.py` | Regression tests for stale inspection, changed source, missing identities, ambiguity, conflicting readings and reconciliation |

## Reproduction

A disposable 44-sheet run is produced by
`snapshots/core_q8/tools/reference_run.py`. All tools open the database
`mode=ro` and refuse the installed `%LOCALAPPDATA%\Teikningayfirferd` root.

```powershell
python snapshots\core_q10\tools\classify_run.py `
  --db <disposable-run.sqlite3> --out classification.json
python snapshots\core_q11\tools\build_review_package.py `
  --classification classification.json --db <disposable-run.sqlite3> `
  --inspection snapshots\core_q11\data\source-inspection.json `
  --q9 snapshots\core_q9\grid-span-inventory.json `
  --out snapshots\core_q11\engineer-review-package.json `
  --summary snapshots\core_q11\readiness-summary.json
python snapshots\core_q11\tools\verify_package.py `
  --classification classification.json `
  --package snapshots\core_q11\engineer-review-package.json `
  --db <disposable-run.sqlite3> `
  --inspection snapshots\core_q11\data\source-inspection.json `
  --reconciliation snapshots\core_q11\data\reconciliation.json `
  --reconciliation-inputs snapshots\core_q11\data\reconciliation-inputs.json `
  --out snapshots\core_q11\adversarial-checks.json
```

Recompute the row comparison from the checked-in sanitised inputs:

```powershell
python snapshots\core_q11\tools\reconcile_runs.py `
  --inputs snapshots\core_q11\data\reconciliation-inputs.json `
  --out snapshots\core_q11\data\reconciliation.json
```

Rebuild the inputs from two fresh classification projections and their run
databases:

```powershell
python snapshots\core_q11\tools\reconcile_runs.py `
  --preserved-classification <preserved.json> --preserved-db <preserved.sqlite3> `
  --fresh-classification <fresh.json> --fresh-db <fresh.sqlite3> `
  --out snapshots\core_q11\data\reconciliation.json `
  --write-inputs snapshots\core_q11\data\reconciliation-inputs.json
```

Run the focused regression tests:

```powershell
python -m pytest snapshots\core_q11\tests -q
```

## Fail-closed behavior

- A missing inspection record produces **zero** `READY_FOR_ENGINEER_SIGNOFF`
  relationships.
- A stale page source hash, missing render hash, missing ROI, missing annotation
  identity, missing/conflicting manual reading or a declared-scale mismatch
  invalidates the affected relationship.
- An ambiguous axis-identity observation with no resolved axis pair blocks every
  relationship involving that page, because the tool cannot prove it is
  unrelated.
- An unresolved exact-pair reading blocks only the matching pair.
- Conflicting source/target printed values are `AMBIGUOUS_OR_COMPETING_EVIDENCE`.
- An inspection record that does not explicitly deny engineer approval is
  rejected.
- The render hash is a deterministic 110 dpi PNG hash for the recorded PyMuPDF
  version; re-rendering with a different engine version may change the hash and
  must be treated as a provenance mismatch until explained.

## Confidentiality

Only rank-based `SHEET-nnn` labels, opaque drawing-identity tokens, source
SHA-256 prefixes, render hashes, view/annotation hashes and printed millimetre
readings are stored. No drawing number, file name, project number, rendered crop
or source drawing image is written. Numeric dimension readings, page
coordinates and hashes are retained as engineering evidence.

## Readiness meaning

`READY_FOR_ENGINEER_SIGNOFF` means the evidence package is complete enough for a
human structural engineer to review the named relationship. It does **not** mean
admitted, compared, verified by an engineer, or safe to treat as a finding. All
candidates remain page-scoped (`cross_page_identity=not_established`).
