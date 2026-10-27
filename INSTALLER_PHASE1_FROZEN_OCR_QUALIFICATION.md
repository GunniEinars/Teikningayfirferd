# INSTALLER PHASE 1 — FROZEN OFFLINE OCR QUALIFICATION

**Status:** implementer's acceptance candidate. This is **not** an independent
review, a release, an installer build or a production certification. No commit,
push, tag, installer publication or installation was performed.

**Scope:** package and qualify the existing offline OCR stack inside the existing
PyInstaller onedir `bim_bridge.exe`, using the existing Tauri staging and release
infrastructure. No engineering rules, comparators, schema, release channels,
Tauri/Rust code or installed data were changed.

## 1. Verified Git baseline

| Item | Value |
|---|---|
| Repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| `git rev-parse --show-toplevel` | the same canonical repository |
| HEAD | `7f64903ceacaaf2a60d1386560e34ebd8933b4f7` |
| Tree | `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94` |
| Accepted Core 3B checkpoint | `6addeb3bfb2ba3b9708217e946a308b55bc651e8` |
| Working tree at start | clean; only ignored staged engine/build paths present |
| Working tree at finish | dirty by design (this implementation slice); see §12 |

The authoritative baseline was confirmed before any edit. Builds were run from
this repository only, in the ASCII-only build workspace
`%USERPROFILE%\Build\bim-pkg\` and with a separately staged frozen engine. The
stale accented sibling repositories were not used.

## 2. Exact files changed

Modified:

- `desktop/packaging/bim_bridge.spec` — conditional OCR collection, model
  integrity/licence checks, `PIL` un-excluded, OCR datas/hidden imports.
- `build_release.ps1` — explicit `-QualificationOcr` and `-FreezeOnly` switches,
  staged marker authorization, payload verification, reproducible freeze env,
  OCR provenance in the freeze summary, manifest wiring.
- `desktop/packaging/qualification.ps1` — additive `ocr_qualification` manifest
  object; packaging workflow version 1.4.0.
- `bim_review_engine/bim_engine/ocr_engine.py` — additive diagnostic only:
  `execution_provider` and `onnxruntime_providers` in `doctor()`.
- `bim_review_engine/tests/test_ocr_engine.py` — asserts the actual local CPU
  execution provider when the OCR environment is present.
- `bim_review_engine/requirements-ocr.txt` — header corrected to describe the
  explicit frozen qualification build.

Added:

- `desktop/packaging/ocr_packaging.ps1` — frozen payload verification, marker
  write/refusal, composite model digest, evidence extraction.
- `desktop/packaging/ocr_packaging.tests.ps1` — synthetic, non-destructive guard
  tests for valid/missing/corrupt payloads and marker scoping.
- `bim_review_engine/tests/test_installer_phase1_ocr_packaging.py` — static
  packaging guards and model-manifest hash checks.
- `bim_review_engine/tests/test_installer_phase1_frozen_ocr.py` — opt-in frozen
  acceptance tests (`BIM_FROZEN_ENGINE` required).
- `snapshots/installer_phase1/qualification-2026-10-27.json` — machine-readable
  evidence snapshot.
- `INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md` — this record.

Documentation updated:

- `BUILD.md` — current OCR packaging/qualification procedure, marker rules,
  reproducible freeze, manifest additions and limitations.
- `CHANGELOG.md` — this slice.
- `AGENTS.md` — status note.
- `WINDOWS_INSTALLER_QUALIFICATION_PLAN.md` — Phase 1 status note; the earlier
  "OCR absent" rows describe the pre-Phase-1 baseline and B1 is marked
  addressed in source with installer gates still open.

No schema file, comparator, OCR policy, finding materialization, provider
routing, Tauri/Rust, installer or release file was changed.

## 3. OCR dependency and model manifest

### 3.1 Freeze environment (exact)

| Component | Version |
|---|---|
| Windows | Windows 11 `10.0.26200` |
| Python | 3.12.10 (64-bit) |
| PyInstaller | 6.22.3 |
| PyInstaller hooks contrib | 2026.9 |
| RapidOCR | 3.10.0 |
| ONNX Runtime (CPU) | 1.31.0 |
| OpenCV headless | 5.0.0.93 |
| Pillow | 13.0.0 |
| NumPy | 2.5.4 |
| PyMuPDF | 1.27.2.3 |
| Shapely | 2.2.0 |
| pyclipper | 1.4.0 |
| omegaconf | 2.4.0 |
| PyYAML | 6.0.3 |
| supporting packages | six 1.17.0, tqdm 4.70.1, requests 2.34.2, colorlog 6.12.0, protobuf 7.36.2, flatbuffers 25.12.19, packaging 26.3, networkx 3.7, tabulate 0.10.0, certifi 2026.10.19, charset-normalizer 3.5.2, idna 3.20, urllib3 2.8.0 |

The spec parses `requirements-ocr.txt` and refuses a missing package or any
version drift. PaddleOCR, Tesseract, GPU runtimes, OpenVINO, TensorRT and MNN
are not collected.

### 3.2 Model bundle

`bim_review_engine/bim_engine/ocr_models/manifest.json`:

| Key | Model | File | Bytes | SHA-256 |
|---|---|---|---:|---|
| det | PP-OCRv6_small_det | `models/PP-OCRv6_det_small.onnx` | 9,929,594 | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` |
| rec | PP-OCRv6_small_rec | `models/PP-OCRv6_rec_small.onnx` | 21,234,383 | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` |
| cls | ch_ppocr_mobile_v2.0_cls | `models/ch_ppocr_mobile_v2.0_cls_mobile.onnx` | 585,532 | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` |

Manifest id: `ppocrv6-small-onnx-rapidocr-3.10.0`.
Composite model SHA-256: `8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179`.

Model/licence provenance: RapidOCR 3.10.0 wheel (PyPI) and the RapidAI/RapidOCR
ModelScope ONNX release v3.9.2; upstream PaddleOCR PP-OCRv6 small (det, rec) and
`ch_ppocr_mobile_v2.0_cls`; **Apache-2.0**, commercial redistribution allowed.
`LICENSE-APACHE-2.0.txt` and `MODEL_LICENSES.md` are bundled. Runtime downloads
are prohibited (`runtime_downloads_allowed=false`). The RapidOCR wheel's own
duplicate ONNX files are explicitly excluded from the bundle; only the engine's
verified copy is packaged.

## 4. Packaging implementation

### 4.1 Spec (`desktop/packaging/bim_bridge.spec`)

- OCR collection is gated by `BIM_OCR_PACKAGING=1`; a normal build remains
  native-only and unchanged.
- With the gate on, the spec fails closed if `rapidocr`, `onnxruntime`, `cv2` or
  `PIL` is not importable, if any pinned version is absent/drifted, if a model
  is missing/wrong-sized/hash-mismatched, if the licence/notice is absent, or if
  a `QUALIFICATION_AUTHORIZED` marker is already present in the source tree.
- Collection: RapidOCR submodules (optional PyTorch/OpenVINO/Paddle/TensorRT/MNN
  adapters filtered out), RapidOCR YAML configuration, ONNX Runtime dynamic
  libraries (including the CPU execution provider), OpenCV dynamic libraries,
  Pillow through its normal hook, and the verified `bim_engine/ocr_models`
  directory under the frozen package path.
- `PIL` was removed from the old exclusion list; `pytesseract` remains excluded;
  `upx=False` is unchanged.

### 4.2 Build switches (`build_release.ps1`)

- `-QualificationOcr` sets `BIM_OCR_PACKAGING=1`, freezes/stages the OCR engine,
  verifies the packaged payload, writes the marker **only into the staged
  engine**, re-hashes the staged tree, and records OCR provenance.
- `-FreezeOnly` stops after the freeze/stage/integrity step. No Tauri
  application, NSIS installer, publication, tag or installation is produced.
  This is the isolated engine-qualification path used here.
- The freeze sets `SOURCE_DATE_EPOCH` to the source commit time and
  `PYTHONHASHSEED=0`, then restores the caller's environment. This makes the
  engine freeze reproducible without changing runtime behavior.
- A normal (non-OCR) build is refused if the staged engine contains the marker.
- The staged tree is compared with the fresh freeze **before** the marker is
  written; the staged tree is re-hashed after it.

### 4.3 Guards and manifest

`desktop/packaging/ocr_packaging.ps1` verifies `bim_bridge.exe`, the model
manifest, model sizes/hashes, licence/notice, RapidOCR YAML, ONNX Runtime DLLs,
`cv2.pyd`, OpenCV ffmpeg, and the Pillow `_imaging` extension. It writes the
marker atomically and computes the same composite model digest the engine
exposes. `desktop/packaging/qualification.ps1` adds an optional
`ocr_qualification` object to the build manifest (marker path/SHA-256, manifest
id, composite digest, engine/runtime versions, execution provider, models and
runtime binaries). Packaging workflow version is **1.4.0**.

## 5. Model qualification evidence

### 5.1 Authorized bundle

Final staged marker:
`desktop/src-tauri/engine/_internal/bim_engine/ocr_models/QUALIFICATION_AUTHORIZED`
(SHA-256 `21219A390F7106D4CE55C1F6398CFEF92EF8172A0F4D3B5EBDEA96A405D9748C`).
It records the qualification id, source commit, build id, manifest id, composite
model digest, engine/runtime versions, CPU execution provider and all three
model hashes. The marker is **not** present in the source tree.

Frozen `ocr-status --offline-full-review` (scrubbed environment, isolated copy):

```json
{
  "state": "available",
  "available": true,
  "frozen_build": true,
  "qualification_authorized": true,
  "provider_required": false,
  "models_verified": true,
  "backend_available": true,
  "manifest_id": "ppocrv6-small-onnx-rapidocr-3.10.0",
  "composite_model_sha256": "8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179",
  "doctor": {
    "execution_provider": "CPUExecutionProvider",
    "onnxruntime_providers": ["AzureExecutionProvider", "CPUExecutionProvider"]
  }
}
```

The model directory resolves under the frozen engine's own `_internal` tree, not
a developer path. No provider credential or development Python is needed.

A source diagnostic that loaded the **same pinned models through the same
`OcrEngine`** reported `['CPUExecutionProvider']` for the det, cls and rec
sessions. The frozen `doctor` reports the available provider list
(`AzureExecutionProvider`, `CPUExecutionProvider`); the engine explicitly sets
`use_cuda/use_dml/use_cann/use_coreml=False`, so CPU is the selected execution
provider. The frozen inference below used this same code and manifest.

### 5.2 Unauthorized / incomplete bundles

| Case | Result |
|---|---|
| Marker removed | `state=unavailable`, reason `frozen_build_ocr_not_qualified`; OCR is not attempted; native analysis remains valid |
| `PP-OCRv6_det_small.onnx` removed | `models_verified=false`; reason `pinned OCR model files are missing or do not match the manifest`; region/page limitations recorded; native analysis remains valid |
| Rec model byte flipped | `models_verified=false`; doctor error `model_hash_mismatch` with actual/expected hashes; region/page limitations recorded; native analysis remains valid |

In the missing-marker native-pair proof, the frozen engine still admitted two
native comparison pairs and inserted two native findings with zero OCR
observations. In the missing/corrupt-model mixed proof, the OCR-required page
was reported as partial with an explicit limitation, `ocr_completed_pages=0`,
and no OCR-derived finding. No provider fallback occurred.

## 6. Frozen build result

Final artifact: `desktop/src-tauri/engine` (qualification id
`installer-phase1-20261027-5`), copied for testing to
`%TEMP%\kilo\installer-phase1\engine-authorized-final` and run with the
developer Python removed from `PATH`, an empty `PYTHONPATH`/`PYTHONHOME`, and no
`BIM_ENGINE_DIR`/`BIM_BRIDGE_SCRIPT`/`BIM_PYTHON`.

| Item | Value |
|---|---|
| Files | 128 |
| Uncompressed bytes | 303,472,619 (≈289 MiB) |
| `bim_bridge.exe` SHA-256 | `AB4F428103EAD7A6CEBF99C5BAE9FBD231827DF6EAE355B0273C1B26BEC2AD72` |
| Fresh freeze tree SHA-256 | `296c641ccde6b2fb2ae26ff9c0bbba1ffe25fbdbf94c6587b4278a958c2dfc1d` |
| Staged tree SHA-256 (with marker) | `c782c8d8415cc9cb5c7fe6592675f47aa35f74a968e524c021b05ec89ce3e622` |
| Marker SHA-256 | `21219A390F7106D4CE55C1F6398CFEF92EF8172A0F4D3B5EBDEA96A405D9748C` |
| Python | 3.12.10 |
| PyInstaller | 6.22.3 |
| Reproducible freeze | Builds `…-4` and `…-5` produced the **same** freeze tree and `bim_bridge.exe` SHA-256 |

`doctor` from the isolated copy reports `frozen=true`, `engine_dir` = the
isolated `_internal` directory, PyMuPDF 1.27.2.3, Shapely 2.2.0/GEOS 3.14.1 and
`engine_importable=true`.

Key runtime binaries present (SHA-256):

- `onnxruntime.dll` `AA7737CC5C987286F09F6F12304FA786EA697B11B4CA7AB59A027FF4CE343A9C`
- `onnxruntime_providers_shared.dll` `029AF27204CFF24103C5837A0EB507E4A31EF269116F400C6B25C5457DDC9A32`
- `onnxruntime_pybind11_state.pyd` `F514D95A3095E85A3708BA051F8747EDD8E4B968FB7B86F6E3478E1DF3292D76`
- `cv2.pyd` `EEFEDF6EE006A84BBC7D3DF5EC66046429B8C95DBFD5F8F8F98C5772B91D6D48`
- `opencv_videoio_ffmpeg500_64.dll` `7AABFF029D1FA47CF56EDE4DBBE05DC62DA3208F07CD16471D4C966A33F9AA31`
- `PIL/_imaging.cp312-win_amd64.pyd` `7140F56D38DD6CD51512F8122386BCB914C5DF2A82EB5F719C973527D9213CEE`

The RapidOCR `config.yaml`, `default_models.yaml` and `arch_config.yaml`, the
three ONNX models, the model manifest/licence/notice and the marker are present
in `_internal/bim_engine/ocr_models` / `_internal/rapidocr`.

No installer was built; no installer size, signature or clean-machine result is
claimed.

## 7. Real frozen local OCR result

The final artifact performed **actual local RapidOCR/ONNX inference**, not just
an import:

- Synthetic source: a native vector page and an image-only scanned width value
  (both synthetic, no client drawings).
- `index`: `ocr_required_pages=1`, `ocr_completed_pages=1`, `ocr_regions=1`,
  `ocr_lines=1`; coverage `partially_analyzed` (truthful, not complete).
- `ocr_runs`: 1 completed, engine `rapidocr` 3.10.0, composite model SHA-256
  `8300A3F6…D179`.
- Model initialization: the `ocr_runs` row is written only after the RapidOCR
  det/cls/rec sessions load and inference completes. A source diagnostic loading
  the same pinned models through `OcrEngine` printed
  `det ['CPUExecutionProvider']`, `cls ['CPUExecutionProvider']` and
  `rec ['CPUExecutionProvider']`. The frozen engine's default OCR log level is
  `error`, so no verbose RapidOCR initialization banner is emitted; the
  completed frozen `ocr_runs` row plus the real `550` inference output are the
  authoritative initialization evidence.
- `ocr_lines`: raw text **`550`**, confidence **0.99999**, model id
  `PP-OCRv6_small_det+PP-OCRv6_small_rec+ch_ppocr_mobile_v2.0_cls`.
- `detect`: 2 comparison pairs admitted, 2 different comparisons, 1 OCR
  observation, 1 OCR-assisted finding, 2 findings total.
- Contract: 2 current findings, 0 stale; the OCR-assisted finding is
  `producer=v1_ocr_assisted`, `origin=v1_ocr_assisted_comparison`,
  `provenance_class=deterministic_ocr_corroborated`,
  `evidence_authority=ocr_corroborated_candidate` and remains **unreviewed**.
  It is advisory, not a confirmed defect or a confirmed native text reading.
- Both PDF kinds generated from the frozen engine: 8-page detailed and 5-page
  management reports, both including the findings; the detailed report contains
  the values 550 and 500 and OCR wording.
- V2 offline `v2_engineering` visual pass: `execution_status=completed`,
  `provider_requests=0`, `provider_live=false`, `external_requests=0`,
  `engineering_complete=false` (truthful partial coverage due to open mandatory
  questions).
- Repeated processing: a second `index` of the same run left `ocr_runs=1` and
  `ocr_lines=1` (no new OCR run, line or inference) and did not duplicate the
  finding.

Additional frozen edge fixtures (same final artifact, 0 provider responses in
every case):

| Fixture | Frozen result |
|---|---|
| Skewed (5°) image-only title block | OCR read the identity (`A-101`, `REVISION C`, `1:50`); 3 regions were inspected and confidently recorded as containing no useful text; coverage `partially_analyzed`; no finding was fabricated |
| Native identifier `A-101` plus conflicting OCR identifier `A-201` | OCR read `A-201` with 0.99997 confidence; identity remained **unresolved** (`selected_pages=0`, `unresolved_pages=1`); no OCR observation and no finding; the page was not reported as clean |
| Mixed native vector and scanned title block | OCR-supported identity resolved; coverage `partially_analyzed`; no unsupported engineering finding |

This is a frozen-runtime result, **not** a real-drawing OCR accuracy claim. The
fixture is synthetic and the finding remains advisory.

## 8. Native/V1/V2 regression evidence

All frozen results below were produced by the final artifact:

- **Frozen acceptance tests:** 4 passed
  (`test_installer_phase1_frozen_ocr.py`): resources/provider, real OCR and
  persistence, missing marker with native comparison, missing model limitation.
- **Frozen Core 3B:** `cross_revision_status=completed`, 2 pairs admitted, 2
  different comparisons, 2 `revision_dimension_change` findings; 8-page PDF
  generated.
- **Frozen Core 3A:** `cross_view_status=completed`, 2 distinct views, 2 pairs
  admitted, 2 findings; 8-page PDF generated.
- **Frozen OCR run with V2:** completed with 0 provider requests and no
  duplicate V2 materialization; the V2 pass opened questions rather than
  duplicating the V1 finding.
- **Source Core 3A/3B suites:** 93 passed.
- **Full source Python suite:** 2421 passed, 11 skipped, excluding the real OCR
  suite that was run separately.
- **Real OCR suite with blocked Python network:** 23 passed.
- **Packaging guards:** `ocr_packaging.tests.ps1` passed (4 scenarios);
  `test_installer_phase1_ocr_packaging.py` 6 passed; `workspace_paths.tests.ps1`,
  `release_publish.tests.ps1`, `qualification.tests.ps1` and
  `toolchain.tests.ps1` passed.
- The spec was also proven to fail closed with `BIM_OCR_PACKAGING=1` in the
  default Python environment (`rapidocr` not importable) rather than silently
  producing an OCR build without the runtime.

No Core 3A/3B comparison semantics, finding authority, schema v18, review state
or PDF report semantics were changed.

## 9. Offline isolation proof

- The frozen OCR run was executed with fake ambient credentials
  (`DEEPSEEK_API_KEY`/`BIM_API_KEY` set to a synthetic sentinel), `BIM_V2_DEV=1`
  for the isolated synthetic root, and no live provider authorization.
- A synthetic **legacy** live-consent document (`consent_version=0.9.0`, fake
  provider/model, fake keys, empty source hashes) was also supplied. The frozen
  engine refused it with `unsupported live consent_version '0.9.0'; expected
  '1.0.0'` (`error_kind=v2_dev_refused`), kept `visual_model_responses=0` and
  left the only visual run deterministic/offline.
- A local TCP proxy canary listened on `127.0.0.1:18766`; the frozen process was
  run with `HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY` pointed at it, `NO_PROXY` empty,
  `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` and `PIP_NO_INDEX=1`.
  **The canary log stayed at 0 bytes** across real OCR inference and the V2
  offline pass.
- `visual_model_responses` remained **0**; all visual runs were
  `provider=deterministic` or `provider=NULL`, `is_live=0`.
- V2 reported `provider_requests=0`, `live_requests=0`,
  `external_requests=0`, `provider_live=false`.
- The source OCR stack was additionally exercised with
  `tests/_ocr_network.block_python_network` in the 23-test real OCR suite.
- The model files are bundled and verified locally; the manifest prohibits
  runtime downloads and the engine passes explicit model paths. No model cache
  in the developer profile or repository is required.

**Limitation:** host-level packet capture or a Windows Firewall block was not
available in this non-elevated session. The runtime proof is therefore the
proxy canary plus zero provider rows, static local-model resolution, the
blocked-socket source suite and the absence of any download path. It is strong
evidence, not a packet-level certification.

## 10. Remaining defects or prerequisites

1. **No installer / clean-machine acceptance.** No installer was built,
   installed, signed, Defender-scanned or run on a second Windows machine. No
   installed-GUI full review was automated.
2. **No independent review.** This is an implementer's acceptance candidate. The
   packaging, marker lifecycle, frozen tests and evidence require independent
   adversarial review before release.
3. **No Tauri/Rust exercise.** The Rust sidecar launcher and Tauri shell were not
   rebuilt or exercised in this slice. The frozen bridge CLI/staging invocation
   contract was verified; the installed-shell provider/OCR environment scrubbing
   was not re-tested.
4. **No OCR accuracy claim.** Only synthetic fixtures were used. Recognition
   accuracy on real scanned drawings, low-quality prints and multiple languages
   is not assessed.
5. **No performance/size measurement.** Compressed installer growth, cold start,
   warm OCR, peak RSS and CPU-thread behavior were not measured. The measured
   uncompressed engine is 128 files / 303,472,619 bytes.
6. **Reproducibility boundary.** The Python engine freeze is reproducible with
   the recorded `SOURCE_DATE_EPOCH` and `PYTHONHASHSEED=0`; the full installer
   is not claimed to be byte-identical.
7. **Build-environment prerequisite.** A reproducible OCR freeze requires the
   `.venv-ocr` environment with the exact `requirements-ocr.txt` pins plus
   `pyinstaller==6.22.3`; the spec refuses drift.
8. **No source marker.** The authorization marker exists only in the staged
   qualification engine. Do not copy or forge it into the source tree.
9. **`rapidocr.__version__` diagnostic is `unknown`.** RapidOCR 3.10.0 does not
   expose `__version__`; the manifest's pinned version is the authoritative
   engine version. This is a diagnostic display limitation, not an inference
   failure.
10. **Two guards are static-only in this slice.** The spec's refusal of a
    source-tree `QUALIFICATION_AUTHORIZED` marker was verified by code/static
    tests but not by creating a real source marker (which is forbidden), and the
    full installer manifest/publication path carrying `ocr_qualification` was
    not exercised because no installer was built.

## 11. Whether Phase 2 can begin

**Yes, for read-only planning only after independent adversarial review of this
candidate and separate project-owner authorization.** The bounded Phase 1
objective — self-contained frozen Windows engine, authorized bundled models,
genuine local OCR inference, native analysis preserved, no external AI service
or development-environment dependency — is met on synthetic fixtures. This
document does not authorize Phase 2 implementation, an installer, a release, a
push, a tag or installed-data changes.

## 12. Final Git state

No commit, stage, push, tag, merge or release was performed. HEAD remains
`7f64903ceacaaf2a60d1386560e34ebd8933b4f7` and the committed tree remains
`ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94`. The working tree is intentionally
dirty with the files listed in §2 and the new evidence snapshot; the exact
`git status` at hand-off is:

```
 M AGENTS.md
 M BUILD.md
 M CHANGELOG.md
 M WINDOWS_INSTALLER_QUALIFICATION_PLAN.md
 M bim_review_engine/bim_engine/ocr_engine.py
 M bim_review_engine/requirements-ocr.txt
 M bim_review_engine/tests/test_ocr_engine.py
 M build_release.ps1
 M desktop/packaging/bim_bridge.spec
 M desktop/packaging/qualification.ps1
?? INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md
?? bim_review_engine/tests/test_installer_phase1_frozen_ocr.py
?? bim_review_engine/tests/test_installer_phase1_ocr_packaging.py
?? desktop/packaging/ocr_packaging.ps1
?? desktop/packaging/ocr_packaging.tests.ps1
?? snapshots/installer_phase1/
```

The staged engine `desktop/src-tauri/engine/` is ignored build output and is not
part of the source change. No installed application or production database was
touched.

**INSTALLER PHASE 1 ACCEPTANCE CANDIDATE — FROZEN OFFLINE OCR VERIFIED**
