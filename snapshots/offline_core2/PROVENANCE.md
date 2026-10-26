# Offline Core 2 qualification — provenance

| Item | Value |
|---|---|
| Runner | `bim_review_engine/tools/offline_core2_qualification.py` |
| Evidence | `snapshots/offline_core2/qualification-2026-10-26.json` |
| Baseline checkpoint | tag `offline-core2-baseline-2026-10-26` / `05d77dd853523ae651ac5ea474a9343fd56a10de` |
| Implementation commit recorded in JSON | `a1047adef1c71db438329c87c332a01454dac4a9` / tree `c91bc9690b063edb4bc0428e745d5985fba0b1c2` |
| Isolated OCR environment | `.venv-ocr` (Python 3.12), `requirements-ocr.txt` |
| OCR engine | RapidOCR 3.10.0, ONNX Runtime, pinned PP-OCRv6 small models |
| OCR manifest | `ppocrv6-small-onnx-rapidocr-3.10.0` |
| Provider keys in child | removed; `provider_keys_present: false` |
| Network-blocked case | Python `socket.socket`, `create_connection` and `getaddrinfo` replaced by failing stubs |
| Graph GUI | not automated |

## What the JSON contains

- Exact run IDs, source/data directories, run status and per-stage wall times.
- Occurrence-level reconciliation: selected/PDF/unsupported/corrupt/duplicate
  inputs, discovered/registered/unique pages, native/OCR-required/completed/
  incomplete pages, V1/V2 completion, outstanding work and limitations.
- Every input's occurrence identity, kind, status, disposition, reason, page
  counters and duplicate-content source.
- Finding fingerprints/producers (including `v1_ocr_assisted`) and comparison
  counts.
- OCR run region/line counts and durations.
- Pause/resume status for case E.
- Repeatability comparison: identical finding fingerprints across two runs and
  the OCR cache duration difference.

## Reproduction

```powershell
.venv-ocr\Scripts\python -m pytest bim_review_engine\tests\test_offline_core2_accountability.py `
  bim_review_engine\tests\test_offline_core2_full_review.py `
  bim_review_engine\tests\test_offline_core2_real.py -q
.venv-ocr\Scripts\python bim_review_engine\tools\offline_core2_qualification.py `
  --output snapshots\offline_core2\qualification-2026-10-26.json
```

The runner deletes its temporary root at the end. Use `--keep` only for a local
debugging session; do not commit the temporary root.

## Non-claims

- This is the source bridge, not the installed Windows GUI. No GUI click-through
  was performed.
- The JSON's `source.head` is the commit at which the runner was executed. A later
  commit may supersede it; the implementation record names the baseline and the
  final commits separately.
- The collection is small and synthetic; it is not a 116/200/500-sheet corpus
  benchmark.
- V2 remains native-equivalent and does not consume OCR.
