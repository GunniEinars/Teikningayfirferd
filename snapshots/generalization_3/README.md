# snapshots/generalization_3 - GENERALIZATION-3 evidence

Produced from the authoritative repository
(`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`) on 2026-11-06
from the immutable corpus at
`C:\Users\goe\Build\drawing-corpus\generalization-1`. Derived databases and
renders were written only under
`C:\Users\goe\Build\drawing-corpus\generalization-3` and `%TEMP%\kilo`.

| Artifact | Produced by | Proves |
|---|---|---|
| `results.json` | sanitized extraction from the disposable run databases | Per-page ground truth, final authority, outcome, native/OCR contribution and runtime; no OCR text bodies, images or addresses |
| `suite-isolated.json` | partial `bim_review_engine/tools/run_suite_isolated.py --json ...` run | Fresh-process per-file coverage for 64 files; stopped at the pre-existing `test_ocr_stage3_real.py` 900 s timeout. This is **not** a full-suite pass |
| `GENERALIZATION_3_OCR_IDENTITY_ACCEPTANCE.md` (repo root) | - | Trust contract, source changes, authority policy, limitations, verdict |
| `GENERALIZATION_3_VALIDATION_RESULTS.md` (repo root) | - | Baseline/final quantitative results, ground truth, runtime, viewer regression, limitations |

What these artifacts do **not** prove:

* blind generalization: the validation families were inspected during
  implementation and no untouched family was acquired;
* population precision/recall from 8 pages;
* installed/frozen application or native Tauri/WebView2 viewer behaviour;
* the 44-sheet reference rerun (source unavailable);
* any engineering comparison capability: identity recovery is documentary only.
