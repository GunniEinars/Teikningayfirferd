# Stage 1 — Offline OCR foundation (2026-10-22)

**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`  
**Starting HEAD:** `000e95fad5bc1289e51670997dc23e2d4931547e` (clean tree)  
**Gate baseline:** accepted OCR architecture gate dated 2026-10-22, recovered
from the recorded local session `ses_e9c1c8a2effevzQNnhPfpmOjKS` (the gate
report itself is not committed as a repository file).  
**Scope:** Stage 1 only — OCR foundation, feature-flagged OFF. No Stage 2 work.

**Classification: STAGE 1 PASSED — OFFLINE OCR FOUNDATION IMPLEMENTED — DEFAULT PIPELINE UNCHANGED**

---

## 1. PROVEN from the implementation and runtime

- The default V1/V2 pipeline does **not** import or invoke OCR. This is enforced
  by `tests/test_ocr_qualification.py::test_default_pipeline_modules_do_not_import_ocr`
  against `controller`, `indexing`, `orchestrator`, `v2_dev_runtime`, `cli` and
  `detection`.
- The feature flag defaults OFF (`Config.ocr_experimental_enabled is False`,
  `BIM_OCR_EXPERIMENTAL` absent). `tests/test_ocr_engine.py` verifies this.
- OCR is fully local. Real RapidOCR inference succeeds with Python sockets and
  RapidOCR's downloader blocked. Every model path is explicit; a download cannot
  occur.
- All three pinned model files match the accepted gate hashes byte-for-byte.
- A missing, size-mismatched, hash-mismatched or incompatible model raises an
  explicit `OcrEngineError`; it never returns empty text as success.
- OCR evidence is isolated in v14 `ocr_*` tables; it is not written to
  `text_spans`, identities, references, edges, rules or findings.
- A blank OCR result is recorded `unread`; `analysis_completeness` never reports
  it as a fully analyzed clean page. OCR success still leaves
  `engineering_analysis_status = not_evaluated`.
- Cache identity includes source, page, region, bbox, render, rotation, DPI,
  preprocessing/version, engine/version, manifest/model hash and parameters.
  Changing any component misses the cache.
- Interrupted `running` work recovers to `pending`; the run is recorded
  `interrupted`, never completed. Re-saving the same result creates no duplicate
  observation.
- Schema v14 is additive and transactional; v13 rows survive verbatim and the
  migration creates no OCR evidence rows.

## 2. IMPLEMENTED

### New modules

| File | Purpose |
|---|---|
| `bim_review_engine/bim_engine/ocr_engine.py` | Typed OCR adapter; pinned manifest verification; lazy RapidOCR/ONNX Runtime; CPU thread/pixel/line limits; image→PDF and rotated-region mapping; session reuse and cleanup; explicit errors. |
| `bim_review_engine/bim_engine/ocr_policy.py` | Pure native-sufficiency/region-first policy; raster/image-dominant classes; tiled fallback; rotation candidates; uncertainty classes; bounded ambiguity hypotheses. |
| `bim_review_engine/bim_engine/ocr_evidence.py` | `OcrObservation` shared contract (compatible with canonical `SourceRef`) and isolated `AnalysisCompleteness`. |
| `bim_review_engine/bim_engine/ocr_store.py` | Transactional runs/regions/lines/hypotheses/cache/completeness; cache-key construction; restart/interruption recovery. |
| `bim_review_engine/bim_engine/ocr_feature.py` | Default-OFF opt-in flag. |
| `bim_review_engine/bim_engine/ocr_qualification.py` | Isolated synthetic title-block qualification with cache/perf/recovery checks and production-root refusal. |
| `bim_review_engine/bim_engine/ocr_models/` | Three pinned ONNX models, `manifest.json`, Apache-2.0 licence and `MODEL_LICENSES.md`. |
| `bim_review_engine/requirements-ocr.txt` | Isolated, pinned OCR dependency set. |
| `bim_review_engine/tests/test_ocr_policy.py` | Policy coverage. |
| `bim_review_engine/tests/test_ocr_engine.py` | Integrity, mapping, limits, flag and real offline OCR. |
| `bim_review_engine/tests/test_ocr_storage.py` | v14/cache/restart/recovery/completeness. |
| `bim_review_engine/tests/test_ocr_qualification.py` | Safety guard, ground truth, failure path, end-to-end flow. |
| `bim_review_engine/tests/_ocr_network.py` | Test-only socket/DNS guard (keeps the engine package network-import-free). |
| `desktop/src/analysis_status.ts` | Pure, product-neutral assistance-state mapper; no I/O and no consent mutation. |
| `desktop/scripts/analysis_status_test.mjs` | Isolated UI-state fixtures: no key/no consent, key/no consent, stale consent, authorized and unknown key. |
| `desktop/scripts/analysis_copy_contract_test.mjs` | Pins neutral analysis wording, consent/provider disclosure, Settings preservation and no premature OCR advertising. |

### Modified files

- `bim_engine/storage.py` — additive `_SCHEMA_V14_SQL`, fresh-schema and
  ordered-migration registration.
- `bim_engine/constants.py` — `SCHEMA_VERSION = 14` with Stage 1 documentation.
- `bim_engine/config.py` — `ocr_experimental_enabled` default `False`.
- `tests/test_migration.py` — v13→v14 migration test and dynamic schema-version
  assertions.
- `pyproject.toml` — optional `ocr` extra; not installed by default.
- UI copy/presentation only: `desktop/src/i18n.ts`, `desktop/src/views/verkefni.ts`,
  `desktop/src/components/settings.ts`, `desktop/src/demo.ts` (read-only demo AI
  settings fixture), `desktop/scripts/layout_contract_test.mjs`, `desktop/package.json`.
- Documentation: `ARCHITECTURE.md`, `BUILD.md`, `TESTING.md`, `README.md`,
  `CHANGELOG.md`, `DEVELOPMENT.md`, `THIRD_PARTY_NOTICES.md`.
- Frozen-registry rebaseline records:
  `snapshots/phase5h/phase5h-baseline-manifest.json`,
  `snapshots/phase5i/phase5i-integrity.json`,
  `snapshots/phase6d/code-registry-history.json` (documented additive schema
  reason; frozen 5F/5G artifacts unchanged).

Only presentation/copy files under `desktop/` changed; analysis modes, V1/V2
routing, consent enforcement, provider requests and stored identifiers were not
changed. No installer, sidecar spec, production database, installed application,
credential, consent record/hash binding or release artifact was modified.

## 3. Dependencies, provenance and model integrity

| Component | Version / identity |
|---|---|
| OCR engine | RapidOCR 3.10.0 (PyPI wheel, Apache-2.0) |
| Runtime | ONNX Runtime 1.31.0, CPUExecutionProvider (MIT) |
| Detection model | `PP-OCRv6_det_small.onnx`, 9,929,594 bytes, `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` |
| Recognition model | `PP-OCRv6_rec_small.onnx`, 21,234,383 bytes, `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` |
| Orientation classifier | `ch_ppocr_mobile_v2.0_cls_mobile.onnx`, 585,532 bytes, `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` |

Provenance: PaddleOCR PP-OCRv6 small det/rec and legacy mobile classifier,
repackaged by RapidOCR 3.10.0 from the RapidAI/RapidOCR ModelScope ONNX release
v3.9.2. Models and engine code are Apache-2.0; the upstream model notice permits
commercial redistribution subject to Apache-2.0 conditions. Hashes were
recomputed from the pinned wheel and installed package and match the gate record
exactly.

## 4. VERIFIED evidence

### 4.1 Established regression suites

| Suite | Result |
|---|---|
| Native: extraction, indexing, profiles, references, reconcile, drawing_identity | **44 passed** (matches gate) |
| Provider: deepseek_integration, vision_providers | **36 passed** (matches gate) |
| Full engine suite | pass — see §4.4 |

### 4.2 Stage 1 isolated tests

Standard environment (no OCR runtime): **52 passed, 4 skipped** for the four OCR
test files (**72 passed, 4 skipped** including the v14 migration test). The four
real-model tests skip intentionally.

Isolated OCR environment (`requirements-ocr.txt`): **56 passed**, including real
RapidOCR inference, rotated mapping and the full qualification flow.

### 4.3 Real qualification evidence

`python -m bim_engine.ocr_qualification --workdir <temp> --json` → `status=passed`.

Recognized text on the fixed synthetic crop:

```text
DWG NO PRJ-2026-STR-DWG-1042
REV C SCALE 1:100
TEIKNING BURDARHONNUN
A-101 S-201 S-202
```

All checks passed: drawing ID, revision, short IDs, English/Icelandic labels,
confidence, provenance, bbox-in-clip, observation/line match, second cache hit,
no duplicate after re-save, warm OCR same text, interrupted-not-completed,
thread limit, completeness recorded, OCR success not engineering analysis, blank
result not clean, cleanup releases engine.

### 4.4 Full engine suite

**1937 passed, 10 skipped, 0 failed** (509.43 s). The one transient failure in an
earlier run was a Windows PermissionError while an existing GUI acceptance test
renamed a temporary .annotated file; the same test passed in isolation (2.37 s)
and the complete suite passed on rerun. The network-import invariant and the
authorized Phase 5H registry rebaseline for schema v14 are green.

## 5. Performance (synthetic crop, development machine)

| Measurement | Result |
|---|---:|
| Cold engine initialization | 1,994.2 ms |
| First OCR after cold init | 4,187.6 ms |
| Warm OCR, same session | 3,423.6 ms |
| Cache lookup | 0.47 ms |
| Observed process RSS | 194.8 MB |
| ONNX intra-op / inter-op threads | 4 / 1 |
| Bundled model weights | 30.3 MB |

The accepted gate measured 7–8 s per region and up to ~1 GB RSS. The Stage 1
crop is smaller and the machine/settings differ; these figures are not
production or installer-size claims. Frozen-sidecar and clean-machine
measurements remain outstanding.

## 6. Storage / migration / cache

- New tables: `ocr_runs`, `ocr_regions`, `ocr_lines`, `ocr_hypotheses`,
  `ocr_cache`, `analysis_completeness`.
- `SCHEMA_VERSION = 14`; migration from v13 is a single atomic transaction.
- Historical v13 rows are preserved; migration fabricates no OCR rows.
- Foreign-key check is clean in tests.
- Cache survives restart; result hash corruption fails closed; cache identity
  changes on model/region/preprocessing/render changes.
- Interrupted runs/regions are recovered without false completion; completed OCR
  is reusable without inference.

## 7. Shared evidence contract

`OcrObservation` retains: source hash, page UID/index, region ID/key, original
PDF polygon/bbox, pixel polygon, rotation/orientation, raw/normalized text,
engine/version, model ID/hash, manifest ID, confidence, preprocessing/version,
render ID, observation status and parent observation. It projects to the existing
canonical `SourceRef`. No OCR observation is promoted to a fact, identity, edge
or finding.

## 8. V1/V2 behavior

Unchanged. The OCR feature flag is OFF; default `grunn`/`heild` and V2 paths do
not import the OCR modules. No prompt, provider, consent, rule, graph, review or
report behavior changed. No live provider call was made.

## 9. Packaging — still outstanding

- Frozen PyInstaller sidecar containing RapidOCR/ONNX Runtime/OpenCV/Pillow and
  the model directory (spec changes documented in `BUILD.md`, not applied).
- Model hash verification from inside the frozen sidecar.
- Measured installer size, cold-start, RSS, CPU and failure behavior on a clean
  Windows machine.
- Defender/AV scan, offline first-run and installed-GUI acceptance.
- New immutable version/tag/installer traceability; **0.7.9 must not be rebuilt
  or replaced**.

## 10. NOT VERIFIED / limitations

- Actual 44-drawing corpus; the 44-drawing failure is not claimed resolved.
- Real scanned/customer drawings and their OCR accuracy distribution.
- Frozen-sidecar OCR import/inference and installed application OCR.
- Production migration of an installed database (Stage 1 used disposable
  synthetic databases only).
- Live DeepSeek behavior (no provider call was made and no provider prompt was
  changed).
- Native/OCR fusion, duplicate suppression across native and OCR, title-block/
  identifier/reference generalization and coverage-gated detection (Stage 2–4).
- A blank OCR result never means a clean drawing, but Stage 1 does not yet gate
  the existing detection `complete` flag; that is a later integration change.

## 11. UI copy/presentation changes (authorized supplement)

This is a **copy/presentation-only** change. It does not alter analysis modes,
V1/V2 routing, consent enforcement, provider requests/payloads, stored provider
identifiers, schema or stored consent/hash bindings.

### 11.1 Product identity and behavior

- Teikningayfirferð is presented as the analysis engine; external AI is optional
  assistance.
- The ordinary analysis page no longer names DeepSeek in headings, option labels,
  standard buttons or missing-AI status. DeepSeek remains identifiable in
  Settings and in the detailed live/cloud/wizard consent text.
- The missing-consent state is now informational (`callout info`), not a warning.
  Warning styling remains for stale consent (an actual AI blocker).
- Offline availability is always stated: "Staðbundin greining er tiltæk án
  gervigreindar."
- A pure mapper, `desktop/src/analysis_status.ts`, derives neutral status copy
  from authorized/consent/key state. It performs no I/O and never grants consent.
- `settings.ts` emits a presentation-only `ai` event after key save/delete so the
  analysis status refreshes; no provider/consent behavior changed.

### 11.2 Exact label changes

| Key | Old | New |
|---|---|---|
| `analysis.title` | Greining | Heildaryfirferð teikninga |
| `analysis.level.heild` | Heildargreining | Heildaryfirferð teikninga |
| `analysis.review.start` | Hefja heildaryfirferð | Hefja heildaryfirferð teikninga |
| `analysis.heild.start` | Hefja heildargreiningu | Hefja heildaryfirferð teikninga |
| `analysis.level.heild.desc` | V2/DeepSeek description | capability-aware local-engine description; optional AI only with content-bound consent |
| `analysis.v2live.title` | Lifandi V2-greining (DeepSeek) | Gervigreindaraðstoð — valfrjáls |
| `analysis.v2live.authorize` | Veita heimild fyrir lifandi V2-greiningu | Heimila gervigreindargreiningu |
| `analysis.v2live.authorized` | Heimild skráð fyrir lifandi V2-greiningu | Heimild fyrir gervigreindaraðstoð skráð |
| `analysis.v2live.run` | Keyra lifandi (sendir valdar myndir til DeepSeek) | Keyra gervigreindaraðstoð (sendir valdar myndir til utanaðkomandi þjónustu) |
| `analysis.v2live.required` | Skrá þarf heimild fyrir lifandi V2-greiningu… | Skrá þarf heimild fyrir gervigreindaraðstoð… |
| `analysis.ai.skipped` | Engin gild … fyrir DeepSeek … | Gervigreindaraðstoð er ekki virk fyrir þetta teikningasafn. Staðbundin yfirferð heldur áfram. |
| `analysis.cloud.title` | Heimild fyrir utanaðkomandi vinnslu | Gervigreindaraðstoð — heimild |
| `analysis.cloud.authorize` | Veita heimild fyrir þessu verkefni | Heimila gervigreindargreiningu |
| `analysis.cloud.authorized` | Heimild skráð fyrir þessu teikningasafni | Heimild fyrir gervigreindaraðstoð skráð |
| `analysis.cloud.required` | Skrá þarf heimild áður en heildargreining með myndgreiningu er keyrð. | Skrá þarf heimild fyrir gervigreindaraðstoð áður en hún er keyrð. |
| `analysis.mode.v2` | V2 verkfræðigreining (heild) | Innbyggt verkfræðigreiningarlag (heild) |
| `analysis.mode.v2.desc` | V2/DeepSeek description | neutral local-engine description; consent-gated assistance |
| `analysis.pause.v2Unsupported` | V2-greining styður ekki bið… | Heildaryfirferðin styður ekki bið… |
| `analysis.resume.v1Unsupported` | eldri V1-keyrslu / V2 | eldri keyrslu / núverandi heildaryfirferð |
| `analysis.level.grunn.desc` | generic native text description | explicit local/offline extraction, references and relationship description |
| `analysis.level.mynd` / `.desc` | Myndgreining / DeepSeek-ferli | Gervigreindaraðstoð / optional external visual interpretation |
| `analysis.level.itarleg.desc` | generic comparison | local comparison + optional AI note |
| `analysis.offline.available` | — | Staðbundin greining er tiltæk án gervigreindar. |
| `analysis.ai.optional` | — | Gervigreindaraðstoð — valfrjáls |
| `analysis.ai.ready` | — | Gervigreindaraðstoð er virk með gildri innihaldsbundinni heimild fyrir þetta teikningasafn. |
| `analysis.ai.keyMissing` | — | Enginn API-lykill er stilltur. Staðbundin greining er fullgild og keyrir án hans. |
| `analysis.ai.keyConfiguredNoConsent` | — | API-lykill er stilltur, en heimild fyrir gervigreindaraðstoð vantar fyrir þetta teikningasafn. |

`analysis.v2live.explain` and `analysis.cloud.explain` retain explicit DeepSeek
provider identity and image/crop/PDF/database data-category disclosure.

### 11.3 Consent and provider settings preserved

- `setCloudAuthorization` and `setV2LiveAuthorization` commands unchanged.
- `provider: "deepseek"` dispatch and `analysis_mode: "v2_engineering"` unchanged.
- Stored consent records, content hashes, API key storage, provider identifier
  and Settings provider label unchanged.
- DeepSeek remains in Settings (`settings.ai.provider.deepseek`,
  `settings.ai.apiKey`) and in wizard/live/cloud consent.
- No live provider call was made; no production project data was used.

### 11.4 UI verification

| Check | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm run test:analysis` | pass — 5 assistance states |
| `npm run test:analysis-copy` | pass — 11 exact strings, 20 neutral labels, consent disclosure preserved |
| `npm run test:layout` | pass — 99/99 checks (including start/resume wiring) |
| `npm run test:localization` | pass — 9 states / 36 reasons / 10 dimension clauses |
| `npm run test:state` | pass |

These are static/pure contract tests. No rendered installed-GUI acceptance was
performed; installed UI behavior remains **not verified** until a new
qualification build is independently tested.

### 11.5 Capabilities deliberately not advertised

- OCR (Stage 1 is feature-flagged OFF, un-fused, unpackaged and uninstalled).
- Automatic or universal full interpretation of every drawing.
- Stage 2–6 capabilities: alternative title-block detection, short-ID
  generalization, cross-drawing reference completion, coverage-gated detection,
  local visual fusion and human-review workflow expansion.
- Any claim that the 44-drawing failure is resolved.

### 11.6 Deferred UI improvements

- Dynamic capability/status rendering from a versioned engine capability
  contract (requires later UI/backend integration).
- Per-provider configuration and provider-neutral settings presentation (the
  provider must remain identifiable in Settings).
- OCR status/coverage indicators after OCR fusion and packaging.
- Rendered GUI/browser state snapshots for the full matrix of live, stale,
  missing-key and offline-running states.

## 12. Recommended Stage 2 scope

Native-first title-block and identifier generalization, exactly as the accepted
gate orders it:

1. spatial/template-free title-block candidates rather than label-only gates;
2. multilingual label lexicon (English/Icelandic and generic engineering labels);
3. collection-adaptive identifier grammar including short IDs (`A-101`, `S-201`)
   and project/drawing/revision separation;
4. direction-aware native text grouping for rotated/vertical text;
5. retain the existing profile path behind a versioned flag and prove no
   regression on Tekla and generic synthetic formats.

Stage 2 must not enable OCR by default and must not start Stage 3 fusion.

> **Additive Stage 3 update (2026-10-22).** Stage 3 fusion was subsequently
> implemented behind a second default-OFF flag in isolated development; the
> Stage 2/default path remains native-only. See
> `PHASE33_OCR_FUSION_STAGE3_2026-10-22.md`.

---

**FINAL:** STAGE 1 PASSED — OFFLINE OCR FOUNDATION IMPLEMENTED — DEFAULT PIPELINE UNCHANGED
