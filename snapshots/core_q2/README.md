# CORE-Q2 evidence pack

Read-only investigation of subject association for the 44-sheet reference
collection, plus one bounded production correction.

The sheets themselves are **not** stored here. Crops rendered from them live in
`crops/`, which is excluded from version control by `crops/.gitignore` because
they are client drawing content. The manifests link each crop file name to its
page prefix, coordinates and decision; a reviewer with access to the source
collection can regenerate every crop byte-for-byte with the renderer below.

## Reproduce

```powershell
$env:PYTHONPATH="$PWD\bim_review_engine"
$db = "C:\Users\<you>\AppData\Local\Temp\kilo\coreq1_real_after\bim_review.sqlite3"
$run = "run-20261101-033942-62440d35"   # CORE-Q1 reference run

# 1. Exact replay + mutually exclusive classification of the unassociated rows
python snapshots\core_q2\probe_subject_classification.py --db $db --run-id $run `
  --output snapshots\core_q2\subject-funnel.json

# 2. Which mark-shaped tokens exist and why they are (not) eligible
python snapshots\core_q2\tools\mark_token_diagnostic.py --db $db --run-id $run `
  --funnel snapshots\core_q2\subject-funnel.json `
  --output snapshots\core_q2\mark-token-diagnostic.json

# 3. Is a closed rectangle present near the measured boundaries?
python snapshots\core_q2\tools\footprint_tolerance_diagnostic.py --db $db --run-id $run `
  --funnel snapshots\core_q2\subject-funnel.json `
  --output snapshots\core_q2\footprint-tolerance.json

# 4. Does the per-boundary candidate window lose a footprint?
python snapshots\core_q2\tools\truncation_diagnostic.py --db $db --run-id $run `
  --funnel snapshots\core_q2\subject-funnel.json `
  --output snapshots\core_q2\truncation-diagnostic.json

# 5. Is a mark-bearing alternative footprint available?
python snapshots\core_q2\tools\alternative_footprint_diagnostic.py --db $db --run-id $run `
  --funnel snapshots\core_q2\subject-funnel.json `
  --output snapshots\core_q2\alternative-footprint-diagnostic.json

# 6. Can an unambiguous mark resolve a co-equal footprint tie?
python snapshots\core_q2\tools\tie_break_diagnostic.py --db $db --run-id $run `
  --funnel snapshots\core_q2\subject-funnel.json `
  --output snapshots\core_q2\tie-break-diagnostic.json

# 7. Final A-G classification
python snapshots\core_q2\tools\classify_gap.py `
  --funnel snapshots\core_q2\subject-funnel.json `
  --tokens snapshots\core_q2\mark-token-diagnostic.json `
  --tolerance snapshots\core_q2\footprint-tolerance.json `
  --truncation snapshots\core_q2\truncation-diagnostic.json `
  --output snapshots\core_q2\gap-classification.json

# 8. Rendered crops (sample plan is fixed before rendering)
python snapshots\core_q2\tools\build_sample.py --db $db `
  --funnel snapshots\core_q2\subject-funnel.json `
  --output snapshots\core_q2\sample-plan.json
python snapshots\core_q2\render_subject_evidence.py --db $db --run-id $run `
  --funnel snapshots\core_q2\subject-funnel.json `
  --source-root "<reference collection root>" `
  --sample snapshots\core_q2\sample-plan.json `
  --out-dir snapshots\core_q2\crops `
  --manifest snapshots\core_q2\crop-manifest.json
python snapshots\core_q2\render_subject_evidence.py ... `
  --sample snapshots\core_q2\sample-plan-controls.json `
  --manifest snapshots\core_q2\crop-manifest-controls.json

# 9. Before/after reference runs (isolated disposable data directories only)
python snapshots\core_q2\tools\reindex_reference.py `
  --source-root "<collection>" --data-dir <temp>\coreq2_after `
  --output snapshots\core_q2\real-after.json --ocr
python snapshots\core_q2\tools\baseline_reference_run.py `
  --source-root "<collection>" --data-dir <temp>\coreq2_before `
  --output snapshots\core_q2\real-before.json `
  --rows-output snapshots\core_q2\real-before-rows.json --ocr
```

## Artifacts

| File | Content |
|---|---|
| `subject-funnel.json` | Exact replay (2 983/2 983 rows, zero mismatches) and the production-stage category of all 1 549 unassociated supported annotations |
| `gap-classification.json` | Final mutually exclusive reason code + A-G engineering class per row |
| `mark-token-diagnostic.json` | Per page: every mark-shaped token, its size/orientation/context and every filter that excluded it |
| `footprint-tolerance.json` | Per row: smallest boundary-coincidence error of any closed rectangle on the page (histogram + per-row) |
| `truncation-diagnostic.json` | 15 rows whose footprint is lost only by the per-boundary `[:12]` candidate window (a real, separate defect; no subject affected) |
| `tie-break-diagnostic.json` | All 20 co-equal-footprint rows: no candidate footprint contains an eligible mark, so a mark-based tie-break recovers nothing |
| `alternative-footprint-diagnostic.json` | Zero mark-bearing alternative footprints among the 102 mark-outside rows |
| `sample-plan.json`, `sample-plan-controls.json` | Deterministic sample chosen before rendering (36 gap rows + 19 controls) |
| `crop-manifest.json`, `crop-manifest-controls.json` | Per-crop metadata: page prefix, annotation, value, scale, footprint, dimension coordinates, nearby tokens, classification |
| `crops/*.png` | Rendered evidence (local only, not versioned) |
| `real-before.json`, `real-after.json`, `real-after-2.json` | Reference runs before/after the change with all counts and stage timings |
| `real-before-rows.json` | Per-annotation before-image used for the byte-level row comparison (0 differences) |
| `core-q1-ground-truth-after.json` | CORE-Q1 9-case ground truth re-measured through the production bridge under the new rules (9/9) |
| `suite-isolated-after.json` | Full Python suite, one file per fresh process: 2 679 passed / 4 skipped / 1 pre-existing failure |

## Colour key in the crops

* blue rectangle — the closed footprint bound to the dimension;
* red line — the measured dimension line (stored boundaries);
* orange box — the printed value;
* green box — an eligible printed element mark;
* grey box — a mark-shaped token that the vocabulary/filters do not treat as an
  element mark (grid label, rebar designation, profile/plate designation).
