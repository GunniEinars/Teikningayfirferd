# PHASE 49 — Offline Core 1: local OCR evidence in the normal engineering path (2026-10-25)

**Status: IMPLEMENTED IN SOURCE — UNRELEASED — NOT INDEPENDENTLY REVIEWED.**
**Classification: `OFFLINE CORE 1 PARTIAL — SPECIFIC INTEGRATION GAP REMAINS`**
(the integrated OCR → printed-dimension evidence path, truthful coverage and
UI/report exposure are implemented and verified; rotated/skew corpus,
cross-drawing V2 comparison expansion, ambiguous-digit handling and
116/200/500-drawing qualification remain separate gates).

**Baseline.** HEAD `4f89ea98d35d6320fd21689b3cf9c15dd0b27a09`, tree
`00321bf5878474397ddda49922e3cedfe92fb0ae`, branch
`review/stage3-source-freeze-2026-10-23`, clean worktree. A pre-edit Git bundle
was created outside the repository (`offline-core1-pre-edit-20261025/repo.bundle`,
SHA-256 `C3CD58C32F722839024B5B7DCA73E1EA2688DE7561FE591B7CFDEA10BB35ADC7`).

**Authorization.** Project-owner Offline Core 1 directive (2026-10-25). No live
provider call, cloud OCR, model download, installed application change,
production/installed database access, `DEMO21`/SLN21 access, packaging, release,
push or merge occurred.

---

## 1. What was already present and was reused

The implementation does **not** rebuild the engine or the OCR stack. It reuses:

- native PyMuPDF extraction, text groups, title-block/profiles, identity,
  references, the relationship graph and the deterministic rule path;
- `ocr_engine.py`, `ocr_policy.py`, `ocr_evidence.py`, `ocr_fusion.py`,
  `ocr_integration.py`, `ocr_store.py`, the pinned local PP-OCRv6 ONNX models and
  the existing verified source-snapshot lifecycle;
- the existing `indexing.IndexingController` entry point and
  `dimension_annotations.detect_dimension_annotations` /
  `store_dimension_annotations` evidence layer;
- `analysis_coverage.build_coverage_summary` as the single coverage projection;
- the existing Results review contract, Results view and PDF report generator.

No second scheduler, OCR pipeline, finding store, comparison engine or coverage
model was added.

---

## 2. Code integration points

| File | Change |
|---|---|
| `bim_engine/config.py` | `ocr_engineering_min_confidence` (default 0.80), `ocr_engineering_max_spans` (default 64). |
| `bim_engine/cli.py` | Explicit `--offline-ocr` qualification switch (sets the existing Stage 1 + Stage 3 flags) and `--ocr-engineering-min-confidence`. |
| `bim_engine/ocr_engineering_evidence.py` | **New bridge.** Conservative admission, span projection, provenance enrichment and per-page accounting. |
| `bim_engine/indexing.py` | Builds admitted OCR span rows before the dimension pass; passes native + admitted OCR rows to the existing annotation detector; enriches annotations; records counts; fixes contradictory native coverage wording. |
| `bim_engine/dimension_annotations.py` | `_TextSpan` carries origin/confidence; OCR-origin spans may use a documented wider physical text-size band (4–20 pt). Native band unchanged. |
| `bim_engine/ocr_evidence.py` | `compute_completeness` downgrades a native-complete page with an unresolved applicable identity even when OCR is not required. |
| `bim_engine/ocr_store.py` | `record_interpretation` applies the same downgrade regardless of `ocr_required` (G5 parity). |
| `bim_engine/analysis_coverage.py` | `COVERAGE_VERSION` 1.4.0; `engineering_evidence` and `ocr_engineering_evidence`; explicit OCR-value limitations. |
| `desktop/src/views/nidurstodur.ts`, `desktop/src/types.ts`, `desktop/src/i18n.ts` | Truthful coverage card from `analysis_coverage`; `alternative_required` no longer counted as covered; OCR/identity/engineering evidence and limitations shown. |
| `desktop/scripts/layout_contract_test.mjs` | Four new UI coverage contract checks. |
| `bim_engine/report_pdf.py` | PDF management report states reading/identity/OCR evidence and remaining limitations. |
| `bim_review_engine/tests/*` | New deterministic, 12-page integrated and real-model tests; additive fixture helpers. |

No schema change, migration, dependency change, model change or provider-path
change. `INDEX_RULE_VERSION` stays **2.6.0** because native-only index output is
unchanged; the bridge has `OCR_ENGINEERING_EVIDENCE_VERSION` 1.0.0 and reuses
`OCR_INTEGRATION_VERSION` 1.1.0.

---

## 3. Admission and truthfulness rules

1. Native text is always extracted first and remains authoritative.
2. The existing OCR planner decides whether OCR is required (native sufficiency,
   image coverage, sparse/line-work and title-block signals).
3. OCR-only or explicitly conflicting numeric observations are admitted only when
   the fusion status is known and confidence is at or above the configured floor.
4. Native/OCR agreement observations are **not** re-admitted; native already
   covers them.
5. Low-confidence, non-numeric and unclassified observations are refused and
   counted in the page's `ocr_engineering` summary.
6. An admitted OCR value is persisted as `advisory_ocr_text` unless independent
   native vector geometry, terminations and scale agreement corroborate it
   (`geometry_corroborated`). Even then it is a human-review candidate, never a
   confirmed defect, and `comparison_eligible` stays false.
7. OCR-derived engineering evidence never enters a V2 comparison from OCR text
   alone.
8. A page is `fully_analyzed` only when read coverage and applicable identity
   support it; `unread`, OCR failure, OCR ambiguity and unresolved identity remain
   visible in coverage and limitations.

---

## 4. Verified evidence (this machine, 2026-10-25)

### 4.1 Focused regression

```
.venv-ocr\Scripts\python -m pytest tests\test_offline_core1.py \
  tests\test_offline_core1_fixture.py tests\test_offline_core1_real.py -q
12 passed in 45.92 s
```

Earlier impacted regression group:

```
full standard-environment suite                       2230 passed, 13 skipped in 1056.37s
test_ocr_integration, test_ocr_storage, test_ocr_remediation    42 passed, 1 skipped
test_dimension_annotations, test_drawing_views, ...             44 passed
report/pdf/drawing-set/Stage3/4B2R/index/rules/detection        174 passed in 124.43s
migration/storage/report/findings                               50 passed in 17.68s
desktop typecheck / layout / analysis / analysis-copy           passed (103 layout checks)
packaging workspace/release/qualification/toolchain             all scenarios passed
```

The only regression found in the first full-suite run was the Stage 1 test
`test_default_pipeline_modules_do_not_import_ocr`, whose substring assertion
mistook the new `ocr_engineering_evidence` bridge name for the OCR engine. The
test now checks real module-namespace imports and the bridge's own import
boundary; the default modules still bind no OCR engine/policy/store/runtime at
module scope, and the bridge itself imports none of them. The full suite was then
clean.

### 4.2 Twelve-page integrated fixture

Documented ground truth in `tests/_offline_core1_fixture.py`. Actual measured
result:

- 12/12 pages registered and evaluated; aggregate `partially_analyzed`;
- 8 pages required OCR; 3 completed with usable text; 28 required regions, 9
  completed (the rest are truthful `no_text`/partial);
- 3 OCR-derived numeric annotations persisted (1500, 2000, 2200), all
  `observed`/`advisory_ocr_text`, `comparison_eligible=0`;
- low-confidence 1800 observation refused and counted;
- native-sufficient pages 1/8/11 invoked zero OCR;
- OCR reference `F-606` reached the existing reference table;
- unread pages remained `unread`;
- cold 3.5 s / 115 fake-engine calls; warm re-index 0.42 s / 0 new inference calls.

These are synthetic deterministic-engine measurements, not OCR accuracy or
production performance claims.

### 4.3 Real pinned-model proof

`test_offline_core1_real.py` runs the real RapidOCR 3.10.0 / ONNX Runtime stack
with the repository model manifest through `IndexingController.index_run` on a
synthetic raster page. It recovered `1200`, admitted it through the bridge, and
persisted an OCR-origin annotation with engine/model/render/page/source
provenance. The run executes with Python network access blocked by the existing
`_ocr_network` guard. Measured **17.9 s** in the recorded single-test run (model
load + one rendered page, 200 dpi); the combined 12-test run took 45.92 s
including model load and both fixture runs.

### 4.4 Coverage and UI/report

- `analysis_coverage` now reports `engineering_evidence` and
  `ocr_engineering_evidence`.
- The Results view renders the engine projection and limitations; it no longer
  counts `alternative_required` as covered.
- The PDF report states reading/identity/OCR evidence and limitations.
- Contract checks: 103/103 layout checks passed, including four new coverage
  checks; typecheck and analysis-copy contracts passed.

### 4.5 Offline guarantee

- The bridge imports no provider/network stack.
- OCR inference uses the pinned local models and no model download.
- The real test made no provider call and constructed no provider.
- The desktop bridge does not forward `--offline-ocr`; frozen builds need the
  explicit qualification marker.
- No installed `%LOCALAPPDATA%\Teikningayfirferd`, production database, `DEMO21`,
  credentials or release artifact was accessed or modified.

---

## 5. Explicit limitations / not verified

- **Not a 116/200/500-drawing qualification.** Only a 12-page synthetic fixture
  and one real-OCR page were run.
- **Not a rotated/skew OCR corpus proof.** Rotated/skew support is inherited from
  Stage 3 tests; the new 12-page fixture is upright.
- **Not ambiguous-digit resolution.** Confusable OCR digit hypotheses remain
  preserved by the existing ambiguity layer; the new bridge admits only numeric
  observations and does not resolve them.
- **No new V2 comparison.** V1 detection remains dimension/view-blind (PHASE39
  G1); OCR annotations are persisted advisory evidence and are not fed into V2
  comparisons from OCR text alone.
- **Tagged element-bound chains remain native-only** in this slice.
- **No schema/migration change**, so historical databases are unchanged.
- **Installed 0.7.9 is untouched** and cannot activate this path.
- The wider 4–20 pt OCR span band is a deliberate, documented policy for scanned
  text; it applies only to OCR-origin spans and does not relax native detection.
- Coverage counts `dimension_annotations` rows; an annotation is not a verified
  physical dimension.

---

## 6. Remaining product gates

- **Offline Core 2:** universal input/page accountability (non-PDF, zero-page
  corrupt PDF, duplicate content, wizard scope, misleading completion summaries).
- **Offline Core 3:** broader deterministic evidence consumption (dimension/view
  rules, admitted relationships).
- **Offline Core 4:** 116/200/500-drawing end-to-end qualification with exact
  accountability, findings, runtime/memory, restart and zero provider requests.
- **Offline Core 5:** packaging, schema 13→17/index 2.5.0→2.6.0 migration on
  disposable copies, installed Windows GUI qualification, independent acceptance,
  and separate release authorization.

Do not begin these automatically.

---

## 7. Final status

**`OFFLINE CORE 1 PARTIAL — SPECIFIC INTEGRATION GAP REMAINS`**

The normal source path now performs real local OCR, admits conservative OCR
numeric evidence into the existing printed-dimension layer with provenance,
reports truthful coverage, and exposes it in the Results UI and PDF report. The
implementation explicitly does **not** claim universal input accountability,
500-drawing scale, rotated/skew corpus accuracy, V2 comparison expansion or
installed-release readiness.

---

## 8. Successor record (preserves this verdict)

The specific gap above — OCR values were persisted but no deterministic consumer
used them — is addressed by **Offline Core 1R** in
[`PHASE50_OFFLINE_CORE1R_2026-10-25.md`](PHASE50_OFFLINE_CORE1R_2026-10-25.md).
That successor adds a Level A/B/C admission contract, admits only
geometry-corroborated and element-bound OCR chains to the existing V1
type-level comparison, and demonstrates a matching control (no finding) and a
contradictory control (one traceable advisory finding) with real pinned-model
OCR. This section does not rewrite the historical PARTIAL verdict or the
evidence that produced it; the earlier report remains authoritative for the
state it recorded.
