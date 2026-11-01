# snapshots/core_q1 — CORE-Q1 evidence

All artifacts here were produced from the authoritative repository
(`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`) at HEAD
`7a00022b8aa6030bd2989f56d9e59ab59bce6ab8` plus local commit 1c1f8f57fe7244c3e3cab6d2fb806dab2dcae7e7 for the CORE-Q1 change itself.
Runs wrote only to disposable directories under `%TEMP%\kilo\`; the reference
drawing collection was read-only.

| Artifact | Produced by | Proves |
|---|---|---|
| `measure-before.json` | `bim_review_engine/tools/core_q1_measure.py --label before` with the CORE-Q1 production change temporarily reverted (`git stash` of `dimension_annotations.py` + `constants.py`, restored afterwards) | Pre-CORRECTION behaviour of the 9 ground-truth cases through the real bridge |
| `measure-after.json` | the same harness with the correction in place | Post-correction behaviour of the identical cases |
| `real-baseline.json` | `tools/core_q1_real_funnel.py` over the pre-correction 44-sheet run database | Reference-collection funnel before the change |
| `real-after.json` | the same tool over the post-correction 44-sheet run database | Reference-collection funnel after the change |
| `annotation-span-validation.json` | `tools/core_q1_validate_spans.py` | Every corrected span, re-computed independently from the persisted termination segments |
| `subject-gap-probe.json`, `probe_subject_gap.py` | read-only probe saved with its source | Where supported annotations lose their subject (next-step evidence) |
| `suite-isolated.json` | `python tools/run_suite_isolated.py --json snapshots\core_q1\suite-isolated.json` | Per-file Python suite coverage (one process per file) |

What these artifacts do **not** prove:

* that the pipeline detects discrepancies in real customer projects (the only
  detected discrepancy is a synthetic ground-truth case);
* that the installed/frozen application behaves this way (no installed build was
  executed; the WP9-R blocked binary was not run);
* that the single-process full Python suite is green (it was not run; see
  `suite-isolated.json` and the report's limitations);
* that any client drawing content is safe to redistribute. The artifacts contain
  counts, coordinates, sheet identifiers and numeric values only — no drawing
  text bodies, images or geometry payloads.

Reproduction (Windows PowerShell, repository root):

```powershell
$env:PYTHONPATH="$PWD\bim_review_engine"
.venv-ocr\Scripts\python.exe bim_review_engine\tools\core_q1_measure.py `
    --label after --work-dir $env:TEMP\core_q1_after `
    --output snapshots\core_q1\measure-after.json
```
