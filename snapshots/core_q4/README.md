# CORE-Q4 evidence pack

Read-only investigation and one bounded production correction for
order-dependent closed-footprint recovery. The sheets themselves are not stored
here; the reference run records are persisted summaries of a local copy of the
44-sheet collection whose file names and SHA-256 values match the recorded
CORE-Q3 baseline.

## Reproduce

```powershell
$env:PYTHONPATH="$PWD\bim_review_engine"
# Recorded CORE-Q3 reference run (rule 2.7.3) used as the before image:
$beforeDb = "C:\Users\<you>\AppData\Local\Temp\kilo\coreq3_after\bim_review.sqlite3"
$beforeRun = "run-20261101-091855-e8ae5320"

# 1. Phase A: candidate-window reproduction for the 15 CORE-Q2 rows
python snapshots\core_q4\tools\window_reproduction.py --db $beforeDb --run-id $beforeRun `
  --output snapshots\core_q4\window-reproduction.json

# 2. Phase B: candidate-selection cost alternatives
python snapshots\core_q4\tools\measure_design_alternatives.py --db $beforeDb --run-id $beforeRun `
  --output snapshots\core_q4\candidate-design-measurement.json

# 3. Controlled pre/post function benchmark (HEAD method restored from git)
python snapshots\core_q4\tools\benchmark_candidates.py --db $beforeDb `
  --output snapshots\core_q4\candidate-benchmark.json

# 4. 44-sheet reference run after the correction (fresh disposable data dir;
#    .venv-ocr used because the baseline had 4 OCR pages)
.venv-ocr\Scripts\python.exe snapshots\core_q4\tools\reindex_reference.py `
  --source-root "<44-sheet collection>" --data-dir <temp>\coreq4_after `
  --output snapshots\core_q4\reference-after.json --ocr

# 5. Before/after row classification and the 15-row check
python snapshots\core_q4\tools\reference_analysis.py --before-db $beforeDb `
  --after-db <temp>\coreq4_after\bim_review.sqlite3 `
  --output snapshots\core_q4\reference-analysis.json

# 6. Isolated full Python suite (one file per fresh process)
cd bim_review_engine
python tools\run_suite_isolated.py --json ..\snapshots\core_q4\suite-isolated.json
```

## Artifacts

| File | Content |
|---|---|
| `window-reproduction.json` | Per row: full perpendicular candidate counts, genuine side position in storage order, whether the `[:12]` window excludes it, untruncated and corrected results after the caller's filters |
| `candidate-design-measurement.json` | Pair-evaluation counts for the current window, fully unbounded pairing, the geometric rule and closing-coordinate pairs |
| `candidate-benchmark.json` | Controlled pre/post timings over the same 2 766 boundary-bearing annotations, with candidate-window statistics |
| `reference-before.json` | Copy of the recorded CORE-Q3 44-sheet run (rule 2.7.3, 53 subjects, 13 equal comparisons) |
| `reference-after.json` | 44-sheet run with the correction (rule 2.7.4 / annotation 2.10.0) |
| `reference-analysis.json` | Overall counts, all 49 changed rows classified, and the 14/15 recovered-row check with `rectangle_at` re-verification |
| `suite-isolated.json` | Full isolated Python suite, one file per fresh process |

## Result summary

* 14 of the 15 previously identified rows now reconstruct their real footprint
  and are re-verified by `rectangle_at`; 0 gain a subject or a mark.
* The 15th row is not a real closed footprint: the earlier diagnostic's bounds
  came from raw endpoint values that no drawn stroke supports. It is deliberately
  not manufactured.
* 49 annotation rows change geometry state (13 recovered, 2 recovered as
  ambiguous, 17 false variant ambiguities resolved, 15 bounds refined, 2
  member-profile subjects gained). Printed-mark subjects, comparisons, findings
  and all status totals are otherwise unchanged.
* The synthetic storage-order pair now produces the same footprint and subject
  in both PDF object orders; the dense-geometry scene does not promote a
  dimension-line/extension-line artefact.
