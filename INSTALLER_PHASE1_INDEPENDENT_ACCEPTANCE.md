# INSTALLER PHASE 1 — INDEPENDENT ACCEPTANCE REVIEW

**Review type:** independent adversarial acceptance review (read-only).

**Date:** 2026-10-27.

**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`

**Baseline:** HEAD `7f64903ceacaaf2a60d1386560e34ebd8933b4f7`, tree
`ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94`, accepted Core 3B checkpoint
`6addeb3bfb2ba3b9708217e946a308b55bc651e8`.

**Subject:** the uncommitted Installer Phase 1 implementation slice, the staged
frozen OCR engine (`desktop/src-tauri/engine`, ignored build output), the
implementer record `INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md` and
`snapshots/installer_phase1/qualification-2026-10-27.json`.

**Limits of this review:** no installer was built, signed, installed or
published; no source file was edited by this review; no Git history was
modified; no installed production data was read or written; no Tauri/WebView2
shell was exercised; no real-drawing OCR accuracy claim is made; no host
firewall or packet capture was used. The engine itself was independently rebuilt
only in an isolated temporary directory.

## Verdict summary

**B — NOT ACCEPTED.** The authorized offline OCR path genuinely works in the
frozen engine and the native/Core 3A/Core 3B paths are intact, but the
qualification authorization is **filename-only**: an empty, truncated or forged
`QUALIFICATION_AUTHORIZED` file enables OCR, and the marker's declared
`composite_model_sha256`/model binding is never enforced. That fails a mandatory
Phase 1 acceptance condition. A second, lower-severity packaging defect is
recorded in §10: a normal build performed in the OCR environment is not
native-only, and adding the model/YAML payload plus a marker makes it run OCR.

## 1. Verified source and frozen artifact identity

| Item | Independently observed |
|---|---|
| `git rev-parse HEAD` | `7f64903ceacaaf2a60d1386560e34ebd8933b4f7` (matches) |
| `git rev-parse HEAD^{tree}` | `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94` (matches) |
| Accepted Core 3B checkpoint | `6addeb3bfb2ba3b9708217e946a308b55bc651e8` present |
| Working tree | dirty with exactly the 10 modified and 6 untracked implementation paths, plus this report; no unexpected source change |
| Source-tree marker | absent (`bim_review_engine/bim_engine/ocr_models/QUALIFICATION_AUTHORIZED` does not exist) |
| Frozen engine | PyInstaller onedir: `bim_bridge.exe` + `_internal/` under `desktop/src-tauri/engine` |
| Files / bytes | 128 files / 303,472,619 bytes |
| Staged tree SHA-256 | `c782c8d8415cc9cb5c7fe6592675f47aa35f74a968e524c021b05ec89ce3e622` |
| Pre-marker freeze tree SHA-256 | `296c641ccde6b2fb2ae26ff9c0bbba1ffe25fbdbf94c6587b4278a958c2dfc1d` |
| `bim_bridge.exe` SHA-256 | `AB4F428103EAD7A6CEBF99C5BAE9FBD231827DF6EAE355B0273C1B26BEC2AD72` |
| Marker SHA-256 | `21219A390F7106D4CE55C1F6398CFEF92EF8172A0F4D3B5EBDEA96A405D9748C` |
| Isolated evidence copy | `%TEMP%\kilo\installer-phase1\engine-authorized-final`, same 128-file tree hash `c782…` |

I recomputed the staged tree hash, the pre-marker tree hash (staged tree with the
marker excluded), the executable hash, the marker hash, every model hash and the
listed runtime-binary hashes. All match the implementer snapshot. The isolated
evidence copy is byte-identical at tree level to the staged engine.

The artifact is from a **dirty** working tree. The marker records
`source_commit = 7f64903…`, which is HEAD but not a content hash of the build
input. The freeze summary records `source_dirty = true`. This is honest, but it
is not yet release-traceable from a commit alone; see §11.

## 2. Model and dependency provenance

**Manifest.** `bim_review_engine/bim_engine/ocr_models/manifest.json` declares
`ppocrv6-small-onnx-rapidocr-3.10.0`, RapidOCR 3.10.0, ONNX Runtime 1.31.0,
`CPUExecutionProvider`, `offline-bundled`, `runtime_downloads_allowed=false`,
Apache-2.0 licence/notice, composite digest
`8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179`.

**Model hashes.** Independently recomputed and matching the manifest, the source
bundle, the frozen bundle and the installed `rapidocr==3.10.0` wheel:

| Key | File | Bytes | SHA-256 |
|---|---|---:|---|
| det | `models/PP-OCRv6_det_small.onnx` | 9,929,594 | `090F04AB…1FF94F` |
| rec | `models/PP-OCRv6_rec_small.onnx` | 21,234,383 | `6F327246…C14884` |
| cls | `models/ch_ppocr_mobile_v2.0_cls_mobile.onnx` | 585,532 | `E47ACEDF…D6215C` |

The frozen engine contains exactly three `.onnx` files under
`_internal/bim_engine/ocr_models/models`; the RapidOCR wheel's duplicate model
directory was not bundled. The RapidOCR `config.yaml`, `default_models.yaml` and
`arch_config.yaml` are present under `_internal/rapidocr`. The Apache-2.0 text
and `MODEL_LICENSES.md` are present under
`_internal/bim_engine/ocr_models`.

**Native binaries.** Present and matching the snapshot: `onnxruntime.dll`,
`onnxruntime_providers_shared.dll`, `onnxruntime_pybind11_state.pyd`,
`cv2.pyd`, `opencv_videoio_ffmpeg500_64.dll`, `PIL/_imaging.cp312-win_amd64.pyd`.
Removing `onnxruntime.dll` alone did not stop inference in this build; removing
`onnxruntime_pybind11_state.pyd` produced a controlled backend-unavailable
failure. The former is therefore not the essential inference dependency that the
packaging guard's name implies, but this is a diagnostic observation, not the
acceptance blocker.

**CPU execution.** A source diagnostic loading the same pinned models through
`OcrEngine` reported `['CPUExecutionProvider']` for det, cls and rec. The frozen
`ocr-status` reports `CPUExecutionProvider` in the available provider list; the
engine sets `use_cuda/use_dml/use_cann/use_coreml=False`. No GPU runtime is
bundled.

**Provenance-record discrepancy (low severity).** `MODEL_LICENSES.md` and
`manifest.json` cite the RapidAI/RapidOCR ModelScope ONNX release **v3.9.2**,
while the installed RapidOCR 3.10.0 `default_models.yaml` points at **v3.10.0**
for the same SHA-256 values. Model identity and Apache-2.0 evidence are not
affected; the release provenance label is inconsistent and should be corrected
before release.

**Unpinned build tooling.** `requirements-ocr.txt` pins the OCR runtime exactly,
but PyInstaller, `pyinstaller-hooks-contrib` and the Python patch level are not
in that lock and are not asserted by `build_release.ps1`. See §8.

## 3. Authorization-marker integrity assessment — **FAIL (blocker)**

### 3.1 Creation conditions (correct)

`desktop/packaging/ocr_packaging.ps1` writes the marker only through
`Write-OcrQualificationMarker`:

- it calls `Assert-OcrFrozenPayload` first (executable, manifest, model sizes and
  SHA-256, licence/notice, RapidOCR YAML, ONNX Runtime DLLs, `cv2.pyd`, Pillow
  `_imaging`);
- it refuses if a marker already exists;
- it writes a JSON document containing `kind`, `marker_version`,
  `qualification_id`, `build_id`, `source_commit`, `created_at_utc`,
  `build_switch`, `manifest_id`, `composite_model_sha256`, engine/runtime
  versions, `execution_provider` and all three model hashes;
- `build_release.ps1` calls it **after** staging and after the staged tree has
  been proven identical to the fresh freeze, then recomputes the staged tree
  hash;
- the source tree is refused as a marker source when OCR packaging is enabled,
  and a normal staged engine containing a marker is refused.

Those creation-side controls are sound.

### 3.2 Runtime acceptance (fails closed incorrectly)

`bim_review_engine/bim_engine/ocr_feature.py`:

```python
OCR_QUALIFICATION_MARKER = (
    Path(__file__).resolve().parent / "ocr_models" / "QUALIFICATION_AUTHORIZED"
)

def qualification_build_authorized() -> bool:
    try:
        return OCR_QUALIFICATION_MARKER.is_file()
    except OSError:
        return False
```

`offline_review.ocr_status()` trusts this boolean. **No engine code reads,
parses or validates the marker document.** The marker's declared
`composite_model_sha256`, `manifest_id`, `source_commit`, `build_switch` and
model hashes are therefore decorative at runtime.

### 3.3 Independently observed consequences

All tests used isolated copies of the final artifact or an independent rebuild.
The original staged engine and evidence copies were preserved.

| Test | Observed result |
|---|---|
| 0-byte marker on a valid artifact | `state=available`, `available=true`, `qualification_authorized=true` |
| Forged JSON marker (`kind="not-a-real-qualification"`, composite all zeros) | `state=available`, `available=true` |
| 1-byte marker on the independently rebuilt engine | `state=available`, `models_verified=true` |
| Byte-flipped det model **and** updated bundled `manifest.json` SHA-256 | `state=available`, `models_verified=true`, composite `A328372E…B64A9` while the marker still says `8300A3F6…D179` |
| Valid marker removed | `state=unavailable`, reason `frozen_build_ocr_not_qualified` (correct) |

This directly violates the required condition that the marker must not be
accepted merely because its filename exists. It also means the model bundle is
not bound to the recorded composite digest: a self-consistent model + manifest
substitution is accepted at runtime. That is a provenance failure even though the
substituted files would have to be written into the user-writable install tree.

**Additional note:** the installer uses `installMode: currentUser`
(`desktop/src-tauri/tauri.installer.conf.json`), so the installed engine is
user-writable. Content validation of the marker is necessary for fail-closed
packaging integrity, but is not by itself a local-tamper security boundary.
Phase 2 should consider a signature or an ACL for the engine resource.

### 3.4 What does pass on the marker/model side

- Missing marker → OCR unavailable; native analysis remains valid.
- Missing model → `models_verified=false`, OCR unavailable, coverage partial.
- Corrupt model with the manifest unchanged → `model_hash_mismatch`, OCR
  unavailable, coverage partial.
- Model paths `../escape.onnx` and absolute paths are rejected by
  `OcrModelManifest.model_path`.
- Marker path is fixed under the model directory; model directory resolution is
  confined to the engine tree.
- A default-environment native-only build has no marker and is unauthorized.
- A source-tree marker is refused by the spec when OCR packaging is enabled; a
  normal native-only build does not collect `ocr_models`.

## 4. Genuine frozen inference result

The final artifact was copied to an isolated directory and executed with
`PATH=C:\Windows\System32;C:\Windows`, no `PYTHONPATH`/`PYTHONHOME`,
no `BIM_ENGINE_DIR`/`BIM_BRIDGE_SCRIPT`/`BIM_PYTHON`, and synthetic provider
credentials (`DEEPSEEK_API_KEY`/`BIM_API_KEY` sentinels).

`ocr-status --offline-full-review` reported:

- `frozen_build=true`, `qualification_authorized=true`,
  `provider_required=false`, `state=available`, `available=true`;
- `models_verified=true`, `backend_available=true`;
- `model_dir` and `manifest_path` inside the isolated
  `_internal\bim_engine\ocr_models` tree;
- manifest `ppocrv6-small-onnx-rapidocr-3.10.0`, composite `8300A3F6…D179`;
- `execution_provider=CPUExecutionProvider`, providers
  `["AzureExecutionProvider","CPUExecutionProvider"]`.

A real frozen index/detect run on the synthetic OCR pair (native vector page plus
an image-only scanned `550` width) produced:

- `ocr_required_pages=1`, `ocr_completed_pages=1`, `ocr_regions_total=1`,
  `ocr_lines=1`;
- raw text **`550`**, confidence **0.99999**, model id
  `PP-OCRv6_small_det+PP-OCRv6_small_rec+ch_ppocr_mobile_v2.0_cls`, composite
  `8300A3F6…D179`;
- one `ocr_runs` row, engine `rapidocr` 3.10.0, status `completed`;
- detect: 2 pairs admitted, 2 different comparisons, 1 OCR observation, 1
  OCR-assisted finding, 2 findings total;
- the OCR-assisted finding is `severity=inquiry`, `review_status=unreviewed`,
  category `conflicting_dimension`, with `advisory_authority =
  advisory_type_level_type_comparison`; it is not a confirmed defect;
- contract: 2 current findings, 0 stale, 1 OCR-assisted; coverage
  `analyzed_with_findings` with explicit OCR/geometry limitations.

Repeated work was stable:

- a second `index` of the same run left `ocr_runs=1` and `ocr_lines=1` (no new
  inference);
- a second `detect` reported `findings_inserted=0`,
  `comparisons_deduplicated=2`, `findings_refreshed=2`,
  `duplicate_findings_avoided=2` (no duplicate finding).

V2 `v2_engineering` / `phase=full` completed offline with
`provider_requests=0`, `provider_live=false`, `external_requests=0`,
`provider_rows=0`; `engineering_complete=false` truthfully reflected open
mandatory questions.

Both production report builders ran from the frozen engine: the detailed report
was 8 pages with 2 findings (text contained `550`, `500` and OCR wording); the
management report was 5 pages with 2 findings.

## 5. Negative / fail-closed tests

| Case | Observed | Result |
|---|---|---|
| Authorized complete bundle | real local OCR, `550` @ 0.99999, CPU | PASS |
| Missing marker | `frozen_build_ocr_not_qualified`; native 2 pairs / 2 findings / 0 OCR | PASS |
| Missing model | `models_verified=false`; coverage `partially_analyzed`; OCR 0 | PASS |
| Corrupt model (manifest unchanged) | `model_hash_mismatch`; OCR unavailable; limitation recorded | PASS |
| Missing essential runtime (`onnxruntime_pybind11_state.pyd`) | `backend_unavailable`; coverage partial; OCR 0; explicit limitation | PASS |
| Default-environment native-only build | `qualification_authorized=false`; `state=unavailable` | PASS |
| Empty marker | `state=available` | **FAIL** |
| Forged marker | `state=available` | **FAIL** |
| Model + manifest substitution | `state=available`, different composite digest | **FAIL** |
| Repeated OCR/detect | one OCR run/line; no duplicate finding | PASS |
| Model path traversal | rejected | PASS |
| Source-tree marker as authorization | spec refuses when OCR packaging is on; no dynamic source-marker creation was performed (forbidden) | PASS (static) / NOT VERIFIED dynamically |

The frozen acceptance suite (`test_installer_phase1_frozen_ocr.py`, 4 tests)
covers authorized resources/inference/persistence, missing marker with native
comparison, and missing-model limitation. It does **not** test marker content,
truncation, forgery or model+manifest substitution. The PowerShell packaging
guard (`ocr_packaging.tests.ps1`, 4 scenarios) tests valid/missing/corrupt
payloads and marker scoping; it also does not test content validation because
the runtime has no such validation.

## 6. Offline isolation evidence

- A local TCP proxy canary listened on `127.0.0.1:18767`. The frozen process ran
  with `HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY` pointed at it, `NO_PROXY` empty,
  `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `PIP_NO_INDEX=1`. The canary log
  remained **0 bytes** across real OCR, V1 detection, V2 execution and both PDF
  reports.
- Fake ambient `DEEPSEEK_API_KEY`/`BIM_API_KEY` were present; the database had
  `visual_model_responses=0`; V2 reported `provider_requests=0` and
  `external_requests=0`.
- A synthetic legacy consent document (`consent_version=0.9.0`) was refused
  before dispatch with `error_kind=v2_dev_refused` and 0 provider rows.
- The source real-OCR suites using `tests/_ocr_network.block_python_network`
  passed: 25 tests (13:40).
- Limitation: no host-level firewall or packet capture was available. The
  evidence is a proxy canary, zero provider rows, blocked-socket source tests and
  static local model paths; it is not packet-level certification.

## 7. Core 3A / Core 3B frozen integration

- Frozen acceptance tests: **4 passed**.
- Core 3A fixture on the frozen engine: `cross_view_status=completed`,
  2 pairs admitted, 2 findings; no findings fabricated.
- Core 3B fixture on the frozen engine: `cross_revision_status=completed`,
  2 pairs admitted, 2 different comparisons, 2 `revision_dimension_change`
  findings.
- Default-environment native-only frozen build: native-pair fixture produced
  2 pairs admitted, 2 findings inserted, 0 OCR observations.
- Source focused tests: `test_installer_phase1_ocr_packaging.py`,
  `test_ocr_engine.py`, `test_offline_core2_full_review.py` — **37 passed**.
- The OCR read was not promoted to a confirmed engineering defect; the
  OCR-assisted finding remains advisory and unreviewed.

## 8. Reproducibility and build integrity

I rebuilt the OCR engine independently in an isolated temporary directory with
the recorded pins and environment:

- Python 3.12.10, PyInstaller 6.22.3, hooks-contrib 2026.9, `.venv-ocr`;
- `BIM_OCR_PACKAGING=1`, `SOURCE_DATE_EPOCH=1793116611`, `PYTHONHASHSEED=0`;
- result: 127 files / 303,470,922 bytes, tree
  `296c641ccde6b2fb2ae26ff9c0bbba1ffe25fbdbf94c6587b4278a958c2dfc1d`,
  executable `AB4F428103EAD7A6CEBF99C5BAE9FBD231827DF6EAE355B0273C1B26BEC2AD72`.

Those values exactly match the recorded fresh-freeze tree and executable. The
staged `…-5` artifact and this independent rebuild are therefore byte-identical
at freeze-tree and executable level. The snapshot's claim that `…-4` and `…-5`
were also identical is consistent with this, but `…-4` was not re-executed in
this review. The staged tree differs from the fresh-freeze tree only by the
marker, as documented.

Caveats:

- The reproducibility contract is **same-toolchain only**; no cross-toolchain
  byte-identity is claimed or demonstrated.
- PyInstaller 6.22.3, hooks-contrib 2026.9 and Python 3.12.10 are prerequisites,
  not entries in `requirements-ocr.txt`, and `build_release.ps1` does not
  assert them. The default Python environment has hooks-contrib **2026.8**; a
  different environment can produce a different freeze or fail late.
- The normal engine's `requirements.txt` uses open ranges (`PyMuPDF>=1.24`,
  `numpy>=1.26`); the default environment currently has Pillow 12.2.0/numpy
  2.5.2, while the OCR environment has Pillow 13.0.0/numpy 2.5.4.
- The source was dirty; the marker records HEAD, not a source tree hash. The
  freeze evidence honestly records `source_dirty=true`.
- `BUILD.md` reports 303,472,257 bytes; the artifact and snapshot report
  303,472,619. Low-severity documentation inconsistency.

## 9. PASS / FAIL / NOT VERIFIED matrix

| # | Criterion | Result |
|---:|---|---|
| 1 | Source HEAD/tree match the stated baseline | PASS |
| 2 | Frozen PyInstaller onedir structure | PASS |
| 3 | RapidOCR/Pillow/OpenCV/ONNX Runtime dependencies and native DLLs | PASS |
| 4 | Bundled models, hashes, licence/notice | PASS (v3.9.2/v3.10.0 label discrepancy) |
| 5 | Explicit CPU execution providers | PASS |
| 6 | No developer-Python path dependency | PASS |
| 7 | Genuine frozen local OCR inference | PASS |
| 8 | Marker cannot be accepted by filename alone | **FAIL** |
| 9 | Marker binds the declared composite model digest | **FAIL** |
| 10 | Missing marker fails closed | PASS |
| 11 | Missing/corrupt model fails closed (manifest unchanged) | PASS |
| 12 | Missing essential runtime yields a controlled diagnostic | PASS (pybind); `onnxruntime.dll` removal not detected by `ocr-status` |
| 13 | Default-environment native-only build has no OCR authorization | PASS |
| 14 | Normal build is native-only regardless of build environment | **FAIL** (OCR environment collects the RapidOCR runtime; see §10) |
| 15 | Source-tree marker is not authorized evidence | PASS static; dynamic not exercised |
| 16 | Model/marker path escape prevented | PASS |
| 17 | Offline isolation (proxy/zero provider rows) | PASS with no-host-firewall limitation |
| 18 | Core 3A frozen regression | PASS |
| 19 | Core 3B frozen regression | PASS |
| 20 | Offline V2 with zero provider requests | PASS |
| 21 | Both PDF report builders | PASS |
| 22 | Repeated OCR invocation stable, no duplicate findings | PASS |
| 23 | Reproducible freeze under equivalent inputs | PASS |
| 24 | Installer, clean-machine install, Defender, native Save As GUI | NOT VERIFIED (out of scope) |
| 25 | Real-drawing OCR accuracy | NOT VERIFIED (synthetic only) |
| 26 | Performance / compressed installer size | NOT VERIFIED |

## 10. Confirmed blockers and other defects

### B-1 (acceptance blocker) — marker authorization is filename-only

The runtime accepts any file named `QUALIFICATION_AUTHORIZED`, including a
0-byte or forged file, and never validates or enforces the marker's declared
manifest/composite digest. A byte-flipped model with a correspondingly edited
bundled manifest is accepted while the marker still declares the original
composite digest. This fails the explicit Phase 1 requirement and the stated
fail-closed guarantee for unsupported/corrupt authorization.

### Additional confirmed defect — normal build is native-only only by environment

- Default-environment native build (no OCR packages installed): 88 files /
  109,881,648 bytes; no `rapidocr`, `onnxruntime`, `cv2`, `pyclipper` or
  `ocr_models`; `ocr-status` unauthorized. This is the intended native build.
- Normal build performed in `.venv-ocr` **without** `-QualificationOcr`:
  118 files / 271,598,135 bytes, containing RapidOCR Python modules, ONNX
  Runtime, OpenCV, Pillow and OCR dependencies. Copying the model directory,
  RapidOCR YAML data and marker into that build produced `state=available` and a
  real OCR run (`550`, 0.99999, 1 OCR run, 1 OCR-assisted finding).
- The spec does not exclude OCR packages when `BIM_OCR_PACKAGING` is off; the
  `PIL` exclusion was removed globally. The normal build's native-only property
  therefore depends on the interpreter/package environment, not the spec. This
  is a hidden build-environment assumption and a release-hygiene defect. It
  should be corrected before Phase 2, even though the default-environment
  artifact is native-only.

### Other confirmed/recording defects and limitations

- `-QualificationOcr` is not restricted to `-Channel qualification`; a release
  build with the switch explicitly passed would carry the marker. No installer
  was built, so this is a guard gap rather than an observed release artifact.
- PyInstaller/hooks-contrib/Python are not pinned/asserted in the freeze path;
  the recorded reproducible result depends on the exact `.venv-ocr`.
- The implementation slice is uncommitted; the marker's `source_commit` is HEAD,
  not the dirty build input. Phase 2 must commit and re-freeze with a recorded
  source tree hash.
- `installMode: currentUser` makes the installed engine user-writable; content
  binding alone is not anti-tamper. Consider signing/ACL in Phase 2.
- `MODEL_LICENSES.md`/`manifest.json` v3.9.2 label vs RapidOCR 3.10.0
  `default_models.yaml` v3.10.0 label; `BUILD.md` byte-count mismatch.
- No installer, clean-machine run, Defender scan, native Save As automation,
  host firewall or real-drawing accuracy test was performed.

## 11. Narrow Phase 2 prerequisites

Phase 2 must not begin until B-1 is corrected and re-reviewed. The smallest
bounded correction is:

1. **Validate marker content at runtime.** Parse the marker as JSON; require the
   expected `kind`, `marker_version`, `build_switch`, and a `manifest_id` and
   `composite_model_sha256` equal to the locally verified manifest; require every
   model hash/size to match; fail closed on an empty, truncated, malformed,
   unknown, or mismatched marker. Add negative tests for empty, truncated, wrong
   kind/version, wrong composite, a marker copied from another build, and a
   model+manifest substitution. Re-run the frozen acceptance suite and the
   probes in §3.3.
2. **Bind the marker to the package.** Prefer a signature over the marker/engine,
   or a per-build secret embedded in the engine, because the currentUser install
   is user-writable; otherwise document explicitly that the marker is an
   accidental-corruption guard, not a local-tamper boundary.
3. **Make the build gate explicit.** Exclude `rapidocr`, `onnxruntime`, `cv2`,
   `PIL` and OCR data when `BIM_OCR_PACKAGING` is off (or assert the build
   interpreter/package set); add a negative test that a native build contains no
   OCR modules/data. Restrict `-QualificationOcr` to `-Channel qualification`.
4. **Pin and assert the freeze toolchain.** Add Python 3.12.10, PyInstaller
   6.22.3 and hooks-contrib 2026.9 (or the exact accepted equivalents) to the
   freeze contract and refuse drift.
5. **Commit the slice and re-freeze cleanly.** Record commit, source tree hash,
   freeze tree hash, executable hash, marker hash and toolchain; re-baseline
   Phase 5H tracked hashes through the logged mechanism if required.
6. **Then, and only then, Phase 2 frozen Tauri qualification:**
   - embed the frozen engine through the existing `resources: engine/` mapping;
   - build a `-Channel qualification` installer in `dist/qualification/<id>/`
     (never a release), with the OCR qualification manifest;
   - verify the packaged marker/models/YAML/DLLs inside the installed resource;
   - verify installed engine invocation, offline WebView2, SQLite initialisation
     in the isolated DEV data root, Full Review and Resume, Results/status/
     coverage and the **actual native Save As** for both PDFs;
   - execute with network isolation (host firewall/packet capture if possible)
     and prove zero provider requests;
   - record installer SHA-256 → commit traceability, Defender scan, clean Windows
     machine result; do not touch `%LOCALAPPDATA%\Teikningayfirferd` or DEMO21.

## 12. Final Git and working-tree state

- HEAD remains `7f64903ceacaaf2a60d1386560e34ebd8933b4f7`; tree
  `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94`.
- No commit, push, tag, merge, installer build, installation or release was
  performed. No source file was edited by this review; the pre-existing Phase 1
  working-tree changes remain as found. No installed production data was
  touched. The staged engine and the original evidence copies were preserved;
  the staged marker hash is still `21219A39…D9748C`.
- The working tree contains the pre-existing Phase 1 slice:
  10 modified files, 6 untracked implementation/evidence paths, plus this new
  untracked report `INSTALLER_PHASE1_INDEPENDENT_ACCEPTANCE.md`. The staged
  engine `desktop/src-tauri/engine/` remains ignored build output.
- Independent rebuilds and probes are under
  `%TEMP%\kilo\installer-phase1\review-*`; they are outside the repository.

**B — INSTALLER PHASE 1 NOT ACCEPTED — QUALIFICATION MARKER IS ACCEPTED BY FILENAME ONLY; ITS DECLARED MODEL DIGEST IS NOT ENFORCED**
