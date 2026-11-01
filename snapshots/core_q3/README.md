# CORE-Q3 evidence pack

Bounded semantic-eligibility correction for printed V-family view labels. The
real drawing PDFs are **not** stored here. The reference comparison records only
run identifiers, hashes/counts and row-level equality; no client drawing content,
crops or report pages are versioned.

## Artifacts

| File | Content |
|---|---|
| `before-after.json` | Production-pipeline capture of the synthetic `view_heading_inside` scene before (HEAD `052f45a`, rule 2.8.0) and after (rule 2.9.0), plus the `V2` element-mark control |
| `focused-tests.xml` | JUnit result for the CORE-Q1/Q2/Q3 + dimension/views focused regression (94 tests, 0 failures) |
| `reference-after.json` | The 44-sheet reference collection re-run under rule 2.7.3 / annotation 2.9.0 |
| `reference-comparison.json` | Baseline (rule 2.7.2) versus after (rule 2.7.3): 2 983 rows, 0 row differences, identical status/subject/comparison counts |
| `suite-isolated.json` | Full Python suite, one file per fresh process (written by `tools/run_suite_isolated.py`) |

## Reproduce the focused gate

```powershell
$env:PYTHONPATH="$PWD\bim_review_engine"
python -m pytest bim_review_engine\tests\test_core_q3_view_label_classification.py -q
python -m pytest bim_review_engine\tests\test_core_q1_detection_quality.py `
  bim_review_engine\tests\test_core_q2_subject_identity.py `
  bim_review_engine\tests\test_engineering_subject_association.py `
  bim_review_engine\tests\test_dimension_annotations.py `
  bim_review_engine\tests\test_general_annotation_comparison.py `
  bim_review_engine\tests\test_member_profile_binding.py `
  bim_review_engine\tests\test_drawing_views.py -q
```

## Reproduce the 44-sheet comparison

Use a local copy of the reference collection and a fresh disposable data
directory. The baseline run in `reference-comparison.json` is the CORE-Q2
reference run (`run-20261101-080020-9561ad47`, rule 2.7.2); the after run is
`run-20261101-091855-e8ae5320` (rule 2.7.3). Both use the same configuration,
including the local pinned OCR (`--ocr`, 4 OCR pages).

```powershell
.venv-ocr\Scripts\python.exe snapshots\core_q2\tools\reindex_reference.py `
  --source-root "<local 44-sheet copy>" `
  --data-dir "<temp>\coreq3_after" `
  --output snapshots\core_q3\reference-after.json --ocr
```

The comparison ignores only `run_id`, `extractor_version` and `created_at`; every
other persisted annotation field is compared by `annotation_key`.

## Reproduce the full isolated suite

```powershell
cd bim_review_engine
python tools\run_suite_isolated.py --json ..\snapshots\core_q3\suite-isolated.json
```

The single-process full suite is **not** claimed green; the documented CPython
access-violation risk is unchanged.
