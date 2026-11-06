# GENERALIZATION-1 evidence index

Metadata-only evidence for `DRAWING_SET_GENERALIZATION_AUDIT.md`. No drawing
content is stored here. Originals are under
`C:\Users\goe\Build\drawing-corpus\generalization-1\originals` and are not
committed.

| File | Contents |
|---|---|
| `REAL_WORLD_CORPUS_MANIFEST.json` (repo root) | 19 sets, 201 files, 469 pages, SHA-256s, source metadata, partitions, classification |
| `manual-classification.json` | Per-set apparent age, title-block layout, representation notes and partition |
| `baseline-summary.json` | Per-set unchanged-engine baseline: pages, identity source, annotations, eligible count, chains, comparisons, findings, coverage, runtime |
| `uuid-correction-comparison.json` | Before/after finding counts for the bounded UUID-identifier correction, including per-set summaries |
| `corpus-integrity.json` | 201/201 file-existence, SHA-256 and page-count verification |
| `ground-truth-pilot.json` | Review protocol and a small pilot; explicitly not independent ground truth |

## Reproduction

```powershell
cd bim_review_engine

# Acquire public sets (bounded; writes outside Git)
python tools/acquire_fotoweb_corpus.py `
  --out C:\Users\goe\Build\drawing-corpus\generalization-1 `
  --cases 732-91,123-64,...

# Classify structure + title-block OCR (pinned local OCR)
.venv-ocr\Scripts\python.exe tools/classify_corpus.py `
  --corpus C:\Users\goe\Build\drawing-corpus\generalization-1

# Unchanged native baseline (V1 comparison, OCR off)
.venv-ocr\Scripts\python.exe tools/run_generalization_baseline.py `
  --corpus C:\Users\goe\Build\drawing-corpus\generalization-1 `
  --out C:\Users\goe\Build\drawing-corpus\generalization-1\analysis\baseline-final `
  --mode native

# Metadata-only manifest
python tools/build_corpus_manifest.py `
  --corpus C:\Users\goe\Build\drawing-corpus\generalization-1 `
  --manual ..\snapshots\generalization_1\manual-classification.json `
  --out ..\REAL_WORLD_CORPUS_MANIFEST.json
```

## Boundaries

- The archive terms prohibit publication/redistribution without author consent;
  originals must stay outside Git.
- The baseline used deterministic native V1; the V2 provider/visual step was not
  run (no external model/cloud in scope).
- No precision/recall is claimed; independent labels are missing.
- The UUID correction is source-only and unreleased; existing indexes must be
  re-indexed (and a release must bump `INDEX_RULE_VERSION`) for it to take
  effect.
