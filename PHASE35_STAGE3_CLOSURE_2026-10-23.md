# PHASE 35 — Stage 3 Correctness/Performance Closure (2026-10-23)

**Status: SELF-REVIEW — closure evidence, not independent certification.**
**Stage 4 is not started. Installed MAIN 0.7.8 and accepted installer 0.7.9 are
unchanged. No provider was called and no drawing was uploaded.**

## 1. Scope and preservation

This phase responds to the fresh-session adversarial review that classified
Stage 3 as **TECHNICAL REVIEW PARTIAL — SPECIFIC ACCEPTANCE GAPS REMAIN** and
recorded findings F1–F10. It is targeted remediation of the existing Stage 1–3
work, not a new phase.

Preserved throughout:

- the failed-gate record (`PHASE34_STAGE3_FINAL_GATE_2026-10-23.md`) and the
  earlier Stage 3 reports;
- the production data root (`%LOCALAPPDATA%\Teikningayfirferd`), MAIN 0.7.8,
  accepted offline 0.7.9 and `DEMO21`;
- native PyMuPDF extraction, Shapely/GEOS geometry, dimension/engineering
  rules, the cross-drawing graph, reference reconciliation, snapshots/crops,
  evidence anchors, review/reporting, pause/resume, offline operation, optional
  DeepSeek image input and explicit content-bound consent.

No OCR or geometry library was added. No parallel pipeline was created.

## 2. Pre-edit checkpoint

Created and verified before editing:

- directory:
  `C:\Users\goe\Build\recovery\teikningayfirferd-pre-stage3-final-remediation-2026-10-23T104933Z`
- `working-tree-source.zip` — all tracked + untracked non-ignored source, tests,
  documentation, vendored models and manifests;
- `repo-head.bundle` — `git bundle --all`, verified with `git bundle verify`;
- `tracked-working-tree.patch`, `status-porcelain.txt`, `HEAD.txt` and
  `CHECKPOINT.txt` (SHA-256 of the zip and bundle).

Verified: `611` source entries, zip SHA-256
`0B4A1469D865826B4E25420A7961622921B0FE8478C009484A4C6F8E321268E3`,
bundle SHA-256
`63ABEF3BCB333D20272B9F57306D0B453DFB988AF1CBE029856F305AC80B6EDB`;
`git bundle verify` reports a complete history.

The checkpoint was re-opened and the three vendored ONNX model hashes were
recomputed from the zip:

| model | SHA-256 |
|---|---|
| `PP-OCRv6_det_small.onnx` | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` |
| `PP-OCRv6_rec_small.onnx` | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` |
| `ch_ppocr_mobile_v2.0_cls_mobile.onnx` | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` |

The prior 2026-10-23T030541Z checkpoint's zip hash was rechecked and was not
modified. No existing checkpoint, USB backup or release artifact was
overwritten.

## 3. F1–F10 closure matrix

| Finding | Production change | Evidence |
|---|---|---|
| **F1** same-run re-index inherits stale full analysis | Schema v16 pass history (`storage._SCHEMA_V16_SQL`), pass lifecycle in `index_store.start_coverage_pass/finish_coverage_pass/record_page_coverage/record_page_failure`, `ocr_store.start_coverage_pass/record_completeness/record_interpretation`, `indexing.index_run/index_page`, `analysis_coverage.build_coverage_summary(pass_id=...)` | `tests/test_stage3_closure_2026_10_23.py`: enabled→disabled, enabled→failed page, cached rerun, interruption, historical pass preservation. |
| **F2** numberless page treated as non-drawing | `drawing_identity.classify_identity_applicability`, `non_drawing_heading`; `ocr_evidence.identity_applicability`; `ocr_store.record_interpretation` recomputes read coverage without identity-only regions for `not_applicable` | Closure tests: native cover, raster cover, `PLAN VIEW` page remains `insufficient`/partial. |
| **F3** blank regions still rotate/deskew | `ocr_integration._region_precheck` (blank / sparse / linework / content), blank branch marks `inspected_no_text` and skips inference; bounded sparse/linework fallbacks; inspection recorded in `ocr_regions` | Closure tests: white page = zero inferences, `inspected_no_text`; faint 225-on-white mark is not blank. Benchmarks below. |
| **F4** source change during OCR leaves raw lines current | `ocr_integration._verified_source_snapshot` (copy → SHA-256 verify → render snapshot), page-boundary original stat recheck, scoped observation query; historical rows retained | Closure test mutates the source during region 1, 3 and 5: persisted raw rows > 0, valid scoped observations = 0, audit > 0, identity from OCR absent. |
| **F5** qualification expects schema 14 | `tests/test_ocr_qualification.py` derives `str(SCHEMA_VERSION)` | OCR venv: `5 passed`. |
| **F6** deskew not proven with real OCR | `tests/test_ocr_stage3_real.py` asserts persisted orientation, selected quadrant, generation/source refs, clip, and validates deskew provenance when the real engine selects it; `_stage3_real_fixtures.build_deskew_activation_titleblock_pdf` | Real OCR: rotation/bbox/provenance tests pass. Measured limitation: no real fixture was found where identity resolution *requires* deskew; the degraded fixture also reads upright. The fake-engine regression proves the weak-read fallback branch executes. |
| **F7** filename-only shown as confirmed/native | `drawing_identity` `titleblock_evidence_origin="none"` when no title-block evidence; `analysis_coverage` provenance counts (`title_block_confirmed`, `native_supported`, `ocr_supported`, `filename_only`, `conflicting`, plus ambiguous/unresolved/not-applicable/insufficient) | Closure test: `A-101.pdf` is filename-only, origin `none`, `title_block_confirmed_pages=0`. |
| **F8** observations across generations/runs | `ocr_store.get_observations` requires `region_id`/`generation_id`/`analysis_run_id`; excludes failed regions unless `include_invalidated=True` | Closure contamination test with two generations, different model versions, a failed region and another run. |
| **F9** DPI-mismatched benchmarks | Matched source/render DPI benchmark tool; raw JSON in `snapshots/phase34-stage3-closure/` | Tables below. No global DPI reduction. |
| **F10** minor consistency | `tb_origin="none"`; spatial-cell reference dedupe; `ocr_policy` identifier-only ambiguity; `pyproject.toml` OCR extra mirrors `requirements-ocr.txt` | Closure tests for provenance and ordinary-word ambiguity; dedupe remains covered by fusion tests. |

## 4. F1 reproductions (before → after)

Reproduced against the pre-edit code:

1. **Enabled → disabled same run.** OCR-enabled pass reported `fully_analyzed`
   for `A-101.pdf`; an OCR-disabled `reindex()` of the same run reported
   `fully_analyzed` while the completeness row still carried the earlier pass.
   After: the disabled pass is `not_analyzed`, has a new `pass_id`, its
   `analysis_run_completeness` row is `unread`, and the earlier pass remains
   `fully_analyzed` in `analysis_run_pass_completeness`.
2. **Enabled → failed page same run.** A failing page re-index reported
   `fully_analyzed`. After: the new pass is `not_analyzed`/partial, the failed
   page has an explicit `unread` current-pass row with a “did not complete”
   reason, and the earlier pass is unchanged.

## 5. F4 source-integrity evidence

- The source is resolved and SHA-256 verified before any OCR run/region row.
- The verified bytes are copied to a per-runtime immutable snapshot and the
  copy is re-hashed. All rendering/inference uses the snapshot.
- The original file is stat-checked at the page boundary. A concurrent in-place
  change is detected; current-generation regions become `failed`, current
  observations are not returned, and the completeness row is not full.
- Raw `ocr_lines` remain in SQLite for audit. `get_observations` returns zero
  valid rows for the invalidated generation and all rows only with
  `include_invalidated=True`.
- An unscoped `get_observations(page_uid=...)` is refused.
- Regression tests replace the source during the first, middle and final OCR
  region. No title-block identity or reference is admitted from the invalidated
  generation.

## 6. F6 real orientation/deskew results

Real RapidOCR (pinned models, no network) on synthetic fixtures:

- rotated raster title block: the title-block prior selected rotation 90; its
  persisted line `orientation` is 90 and the line’s `region_id` joins a region
  with the outcome’s `generation_id` and a non-empty source hash;
- mixed native/rotated fixture: native text and the rotated title block are
  indexed together; the real reference-only page resolves `S-202` with no false
  identity;
- degraded 5° fixture: the test validates persisted deskew provenance **when
  present** (deskew degree, line orientation == region rotation, generation
  scope). In the current full real-OCR run the same fixture was read strongly
  upright and no deskew region was selected; an earlier run did select a
  `deskew_degrees=5.0` region. The fake-engine regression proves the fallback
  branch executes for a weak partial read;
- measured limitation: no real fixture was found where identity resolution
  *requires* deskew. The same degraded fixture resolves `A-101` with
  `DESKEW_FALLBACK_CANDIDATES=()`. Production recognition thresholds were not
  altered to force the fallback.

## 7. Non-drawing and blank-region coverage

- A readable native cover/index page with no drawing number is
  `identity_applicability=not_applicable`, `identity_status=not_applicable`,
  `fully_analyzed`; the collection summary counts one `not_applicable_pages` and
  zero `unresolved_pages`.
- A raster cover whose title-block prior is blank is also `not_applicable`; its
  identity-specific title-block region is not required for read coverage.
- A raster page with readable body text but no title-block structure and no
  positive non-drawing heading is `insufficient` and partial, not silently a
  cover.
- A genuinely white page produces `inspected_no_text` rows, zero OCR
  inferences, and remains `unread`/`not_analyzed`; whitespace is not engineering
  completeness.
- Faint low-contrast marks (225 on white) are not classified blank. Sparse and
  line-work regions still run OCR; only confident blankness skips inference.

## 8. Identity provenance breakdown

`coverage.identity_coverage` now exposes:

`required_pages`, `resolved_pages`, `ambiguous_pages`, `unresolved_pages`,
`not_applicable_pages`, `insufficient_pages`, `title_block_confirmed_pages`,
`native_supported_pages`, `ocr_supported_pages`, `filename_only_pages`,
`conflicting_pages`.

Filename-only identity keeps `identifier_source`/`agreement=filename_only` and
`titleblock_evidence_origin="none"`; it is not reported as title-block
confirmation.

## 9. F9 matched-DPI performance

Environment: Windows, ONNX Runtime 1.31.0 `CPUExecutionProvider`, 4 intra-op /
1 inter-op threads. Source raster DPI = the DPI at which the page image was
created. Render DPI requested = 200 in every row. Effective crop DPI is the
persisted `ocr_regions.dpi` range (the title-block prior is capped by the
16 Mpx page budget). Cold includes engine initialisation; warm re-indexes the
same run and reuses the OCR cache. Peak RSS is the process peak including the
large synthetic fixture; it is not a pure engine-memory claim.

### 9.1 Line-work-heavy fixture (border + 12 full-width lines), before/after F3

| Page | Source DPI | Effective crop DPI | Regions | Inferences before → after | Cold before → after | Blank skipped after | Identity before/after |
|---|---:|---|---:|---:|---:|---:|---|
| A1 | 200 | 143.9–200 | 13 | 68 → 52 | 290.75 s → 238.23 s | 1 | `S-201` / `S-201` |
| A0 | 200 | 101.7–200 | 21 | 121 → 76 | 524.41 s → 370.32 s | 5 | none / none |

The A0 dense fixture did not resolve a title-block identity before or after;
this is a pre-existing Stage 2 spatial-candidate limitation, not an F3
regression. No faster configuration was accepted at the expense of A1 identity.

### 9.2 Blank-heavy fixture (title block + three short details), final code

| Page | Source DPI | Effective crop DPI | Regions | Inferences | Blank skipped | Cold | Warm | Identity |
|---|---:|---|---:|---:|---:|---:|---:|---|
| A1 | 200 | 143.9–200 | 13 | 9 | 8 | 54.9 s | 3.9 s | `S-201` |
| A1 | 150 | 143.9–200 | 13 | 9 | 8 | 54.59 s | 3.41 s | `S-201` |
| A1 | 120 | 143.9–200 | 13 | 9 | 8 | 75.31 s | 3.59 s | `S-201` |
| A0 | 200 | 101.7–200 | 21 | 11 | 17 | 98.46 s | 9.02 s | `S-201` |
| A0 | 150 | 101.7–200 | 21 | 23 | 15 | 133.5 s | 8.06 s | `S-201` |
| A0 | 120 | 101.7–200 | 21 | 21 | 15 | 161.9 s | 5.48 s | `S-201` |

Warm runs made zero inferences; cache hits were 4–6. Peak RSS was
1,022–1,254 MB across cases (fixture image included). Source DPI 120/150/200
does not change the OCR crop DPI because render/plan DPI is fixed; the wall-time
differences at 120/150 are dominated by engine start-up and run-to-run
scheduling variance, not by a DPI-driven reduction. The raw JSON is in
`snapshots/phase34-stage3-closure/bench-*.json`; the reproducible tool is
`bim_review_engine/tools/benchmark_stage3_closure.py` (one case per process).

## 10. Small-text and reference recall

- No global OCR or render DPI was reduced. The pre-check only skips inference
  for confident blankness; sparse/line-work regions are still OCRed, and a
  region with a weak/non-empty read runs the deskew fallback.
- The real reference fixture still recovers `S-202` on a rotated raster page, and
  the A1/A0 sparse fixtures recover the independent ground-truth `S-201` at
  120/150/200 source DPI.
- **Not measured:** an independent OCR word-level recall benchmark on real
  small text at each DPI, and the real 44-drawing collection. The synthetic
  fixtures prove identity/reference ground truth only.

## 11. Cache, CPU and RSS

- Cache identity is unchanged (source/page/region/geometry/preprocessing/
  engine/model/renderer/DPI/rotation). Warm re-index produced zero inferences
  and 0.79–9.02 s.
- 4 intra-op / 1 inter-op threads; no thread-count change.
- Peak RSS 1.02–1.25 GB for the large synthetic A1/A0 fixtures at 200 DPI;
  engine/model memory is a subset of that process peak.

## 12. Regression suites

Run on the authoritative working tree:

- focused base suites: **83 passed** including the frozen-artifact contract
  (`test_stage3_closure_2026_10_23.py`,
  `test_stage3_remediation_2026_10_23.py`, `test_ocr_storage.py`,
  `test_ocr_integration.py`, `test_migration.py`,
  `test_phase5i_frozen_artifacts.py`);
- full Python engine suite: **2029 passed, 12 skipped** in 1124.85 s;
- real RapidOCR suite in `.venv-ocr` with network blocked: **21 passed** in
  967.49 s (16:07), including the rotation/orientation/provenance and degraded
  deskew fixture tests;
- OCR-venv qualification: **5 passed**;
- desktop `npm run typecheck`: passed; layout **99/99**; analysis and
  analysis-copy contracts passed;
- Rust: **157 passed, 0 failed, 1 ignored**;
- packaging: workspace paths, release publication, qualification and toolchain
  contracts passed (one environmental symlink scenario skipped, as before).

## 13. Preservation of existing capabilities

No production module was replaced. The changes are additive columns/tables and
narrow guarded branches in the OCR/coverage path. Native extraction, geometry,
rules, graph, reference reconciliation, snapshots/crops, evidence anchors,
review/reporting, pause/resume, offline operation, optional DeepSeek input and
consent behavior are unchanged. OCR remains default OFF and is not invoked by
normal analysis.

## 14. Remaining limitations / not verified

1. This is a **SELF-REVIEW**. An independent adversarial gate is still required.
2. The real 44-drawing collection was **not** tested; only synthetic A1/A0 and
   real-RapidOCR fixtures.
3. Installed offline OCR is **not** a capability of MAIN 0.7.8 or accepted
   installer 0.7.9; neither was changed.
4. Real OCR read the degraded 5° fixture strongly upright in the final run; a
   deskew region was selected in an earlier run but not reliably. No fixture
   was found where identity *requires* deskew. Corrected-text persistence is
   validated when deskew is selected, and the fake-engine regression proves the
   weak-read fallback branch executes; necessity is not proven.
5. A0 dense-fixture title-block identity remains unresolved (baseline also
   unresolved); A1 and both sparse A1/A0 fixtures resolve. No global DPI
   reduction is proposed to hide this.
6. V2 job-layer pause/resume wiring, Stage 6 packaging and Stage 7 real-corpus
   acceptance remain out of scope.
7. Word-level small-text recall at each DPI and reference recall on a real
   corpus were not independently measured.

## 15. Recommendation

F1–F10 have targeted code, regression tests and evidence. The blank-heavy
performance improvement is substantial; the line-work-heavy improvement is
real but smaller, and the A0 dense identity limitation is explicitly recorded.
Proceed to a **final independent adversarial review** before Stage 4. Do not
start Stage 4 automatically and do not publish/package this work as an OCR
release.

**Classification: STAGE 3 CORRECTNESS/PERFORMANCE REMEDIATION PASSED — READY
FOR FINAL REVIEW** (self-review evidence; independent verification still
required).
