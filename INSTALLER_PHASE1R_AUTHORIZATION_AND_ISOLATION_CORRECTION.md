# INSTALLER PHASE 1-R
## Frozen OCR Authorization Integrity and Native-Only Build Isolation

**Date:** 2026-10-27  
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`  
**Status:** implemented in source; **uncommitted**, **unreleased**, **not independently reviewed**.  
**Scope:** the two independently confirmed Installer Phase 1 defects only. No
installer, installation, release, tag, push, schema migration or production-data
change was made.

Evidence snapshot:
`snapshots/installer_phase1r/qualification-2026-10-27.json`.

---

## 1. Verified starting state

| Item | Value |
|---|---|
| Starting HEAD | `7f64903ceacaaf2a60d1386560e34ebd8933b4f7` |
| Starting tree | `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94` |
| Accepted Core 3B checkpoint | `6addeb3bfb2ba3b9708217e946a308b55bc651e8` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Working tree at start | pre-existing uncommitted Phase 1 changes plus untracked Phase 1 files |

The pre-existing Phase 1 changes were inspected and preserved; no reset,
checkout, stash, clean or file deletion was performed. The pre-existing changed
files included `bim_review_engine/requirements-ocr.txt`,
`bim_review_engine/bim_engine/ocr_engine.py`,
`bim_review_engine/tests/test_ocr_engine.py`, `desktop/packaging/ocr_packaging.ps1`,
`desktop/packaging/ocr_packaging.tests.ps1`,
`bim_review_engine/tests/test_installer_phase1_frozen_ocr.py`,
`bim_review_engine/tests/test_installer_phase1_ocr_packaging.py`,
`INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md`,
`INSTALLER_PHASE1_INDEPENDENT_ACCEPTANCE.md` and
`snapshots/installer_phase1/`.

---

## 2. Root causes

### F1 — marker accepted by filename only

`bim_engine/ocr_feature.py::qualification_build_authorized()` returned
`OCR_QUALIFICATION_MARKER.is_file()`. The marker, the bundled
`ocr_models/manifest.json` and the model files were all editable in the installed
tree, and the runtime had no independent record of which model bundle was
approved. Consequently:

- an empty/one-byte/forged JSON file authorized OCR;
- a marker with a different model digest was accepted;
- a modified model plus a bundled manifest edited to match was accepted because
  the manifest only verified itself;
- a marker copied from another build was indistinguishable.

The defect was not in the OCR engine or the model files; it was the missing
qualification-integrity check at the authorization boundary.

### F2 — native-only freeze depended on the build interpreter

PyInstaller's import analysis finds the lazy `rapidocr`, `onnxruntime`, `cv2`
and `PIL` imports inside the engine. A native-only build made from the
OCR-enabled virtual environment therefore collected those packages unless they
were explicitly excluded. `excludes` was not listing them, and there was no
post-freeze assertion over the actual staged tree. The native-only property was
therefore accidentally a property of the developer's environment, not of the
packaging contract.

---

## 3. Implementation

### New trust and validation modules

| File | Purpose |
|---|---|
| `bim_review_engine/bim_engine/ocr_model_approval.py` | Source-controlled compiled approval record: marker kind/version/switch, approved manifest id/version, engine/runtime/provider, three model identities/digests/sizes, composite digest, licence/notice names and runtime package presence list. This is the independent trust anchor. |
| `bim_review_engine/bim_engine/ocr_trust.py` | Strict runtime validator: marker schema, approved-manifest/model comparison, actual model byte/size verification, licence/notice content, exact resource allowlist, executable binding, traversal/symlink/junction refusal, optional OCR runtime-component presence check. Returns a traceable `QualificationResult`. |

### Runtime authorization

| File | Change |
|---|---|
| `bim_engine/ocr_feature.py` | `qualification_build_authorized()` now consumes `qualification_build_status()`; added cached `qualification_build_status()`/`reset_qualification_cache()`; added `ocr_build_refusal()` so a requested-but-refused OCR pass is explicit rather than silently "OCR disabled". |
| `bim_engine/offline_review.py` | `ocr_status()` now returns the qualification code/message/detail and `models_verified=false`/`backend_available=false` on refusal, instead of a generic "marker missing" reason. |
| `bim_engine/indexing.py` | A requested OCR pass whose build qualification fails is marked `ocr_execution_status=unavailable`, with a page-level coverage limitation; the page remains native-complete but is not reported as fully analyzed with OCR. Existing OCR execution behavior is unchanged when qualification succeeds. |

### Packaging

| File | Change |
|---|---|
| `desktop/packaging/ocr_packaging.ps1` | Marker schema 1.1.0; per-model `size_bytes`; `engine_executable_sha256`; `manifest_version`; `Assert-OcrQualificationMarker` (build-time consistency check); `Assert-NativeOnlyFrozenEngine` (post-freeze package-boundary scan). |
| `desktop/packaging/bim_bridge.spec` | Explicit `OCR_RUNTIME_PACKAGES` exclusion list for native-only builds; TOC-level assertion against OCR runtime/model/configuration collection; OCR collection remains unchanged in the OCR branch. |
| `build_release.ps1` | Calls `Assert-FreezeToolchain`; refuses `-QualificationOcr` outside `-Channel qualification`; runs the native-only guard or the marker assertion; records native isolation, toolchain and requirements-lock hashes in the freeze summary; records `native_isolation` in the build manifest. |
| `desktop/packaging/toolchain.ps1` | Captures `pyinstaller-hooks-contrib`; added `Assert-FreezeToolchain` (Python 3.12.10, PyInstaller 6.22.3, OCR hooks-contrib 2026.9). |
| `desktop/packaging/qualification.ps1` | Optional `native_isolation` manifest field. |

### Tests added or extended

| File | Coverage |
|---|---|
| `bim_review_engine/tests/test_installer_phase1r_qualification.py` | New: approved-record/source-manifest consistency; valid authorization; missing/empty/one-byte/malformed/wrong-schema/wrong-digest/wrong-identity/wrong-executable; model modified without manifest; model+manifest edited together; model+manifest+marker replaced together; missing licence; missing model; extra model; path traversal; junction escape; repeated validation. |
| `bim_review_engine/tests/test_installer_phase1_frozen_ocr.py` | Extended: native-only engine refuses OCR and keeps native comparison; empty/forged marker refuses OCR and keeps native comparison; repeated frozen status is consistent; hardlink-copy helper for tamper fixtures. |
| `bim_review_engine/tests/test_installer_phase1_ocr_packaging.py` | Updated: explicit native-only excludes, TOC assertion, post-freeze guard, toolchain assertion, channel restriction, marker 1.1.0/executable binding. |
| `desktop/packaging/ocr_packaging.tests.ps1` | Extended: marker 1.1.0/executable binding; `Assert-OcrQualificationMarker`; native-only guard accepts a native fixture and refuses an OCR fixture; empty/forged marker refusal. |
| `desktop/packaging/toolchain.tests.ps1` | Extended: hooks capture; exact toolchain acceptance/refusal. |

No schema, Tauri/Rust, comparator, scheduler, provider or OCR-engine algorithm
was changed.

---

## 4. Trust boundary and authoritative model manifest

**Authoritative in-application trust anchor:** the compiled constants in
`bim_review_engine/bim_engine/ocr_model_approval.py`:

- manifest id `ppocrv6-small-onnx-rapidocr-3.10.0`;
- composite digest `8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179`;
- engine `rapidocr` 3.10.0, runtime `onnxruntime` 1.31.0,
  provider `CPUExecutionProvider`;
- three model identities, files, sizes and SHA-256 values:
  - `det`: `PP-OCRv6_small_det`, `models/PP-OCRv6_det_small.onnx`,
    `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F`,
    9,929,594 bytes;
  - `rec`: `PP-OCRv6_small_rec`, `models/PP-OCRv6_rec_small.onnx`,
    `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884`,
    21,234,383 bytes;
  - `cls`: `ch_ppocr_mobile_v2.0_cls`,
    `models/ch_ppocr_mobile_v2.0_cls_mobile.onnx`,
    `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C`,
    585,532 bytes;
- licence `LICENSE-APACHE-2.0.txt`, notice `MODEL_LICENSES.md`;
- offline-bundled, CPU-only, no runtime model downloads.

The source-controlled `ocr_models/manifest.json` and the three model files remain
the payload definition; a source test (`test_source_manifest_matches_the_compiled_approval_record`)
fails if they drift from the compiled record. The bundled manifest and marker are
**not** trusted as independent authorities: both are verified against the
compiled record.

**Threat model.** The marker is a build-time qualification record, not a
cryptographic signature. A SHA-256 value in JSON is not secret. The compiled
record prevents accidental drift and self-consistent replacement of the model,
bundled manifest and marker within a writable install tree. It does **not**
provide strong anti-tamper protection: an attacker who can replace
`bim_bridge.exe` or edit the compiled approval module and rebuild/replace the
engine can change the trust anchor. Strong local tamper resistance requires an
OS/ACL or code-signing boundary, which this slice does not add and does not
claim. No signing infrastructure, certification or approval evidence is
fabricated.

---

## 5. Before/after authorization behavior

| Situation | Before (Phase 1) | After (Phase 1-R) |
|---|---|---|
| Marker absent | OCR refused | OCR refused (`frozen_build_ocr_not_qualified`) |
| Empty / one-byte marker | **accepted** | refused (`ocr_qualification_marker_invalid`) |
| Malformed / forged JSON | **accepted** | refused (`ocr_qualification_marker_invalid` / `payload_mismatch`) |
| Marker with wrong composite/model digest | **accepted** | refused (`ocr_qualification_payload_mismatch`) |
| Model changed, manifest not changed | refused by model hash | refused (`ocr_qualification_model_mismatch`) |
| Model changed and bundled manifest edited to match | **accepted** | refused (`manifest_unapproved`/`payload_mismatch`) |
| Model + manifest + marker replaced together | **accepted** | refused (`payload_mismatch`) |
| Marker from another build/executable | **accepted** | refused (`payload_mismatch`) |
| Missing licence/notice | refused only if packaging check ran | refused (`resource_missing`/`license_invalid`) |
| Missing model | refused by engine initialization | refused before inference (`model_missing`) |
| Extra model resource | **accepted** | refused (`unexpected_resource`) |
| Symlink/junction model directory | **accepted** | refused (`path_escape`) |
| Repeated status | filename check only | consistent cached validation; `refresh` for re-check |

On every refusal:

- OCR is unavailable (`ocr-status`: `available=false`,
  `qualification_authorized=false`, `models_verified=false`,
  `backend_available=false`);
- native extraction/index/detect and native Core 3A/3B comparisons continue;
- a requested OCR pass records an explicit coverage limitation
  (`OCR is unavailable: <code>: <message>`), so the page is not falsely reported
  as fully OCR-complete;
- no unsupported OCR finding is created and no provider fallback occurs;
- the reason/code is retained in the status payload and engine evidence.

The first valid authorization is cached per process so repeated OCR
initialization returns the same result and does not re-hash ~31 MB of model data
on every readiness check. `reset_qualification_cache()` exists for tests/explicit
operator re-checks.

---

## 6. Forged / substituted / escape test results

### Source tests

`python -m pytest tests/test_installer_phase1r_qualification.py tests/test_installer_phase1_ocr_packaging.py -q`:
**30 passed**.

The 15 required negative obligations are covered as follows:

| # | Obligation | Evidence |
|---|---|---|
| 1 | Valid marker + matching approved models | PASS (`test_valid_authorized_bundle_is_accepted`) |
| 2 | Missing marker | REFUSE (`frozen_build_ocr_not_qualified`) |
| 3 | Empty marker | REFUSE (`marker_invalid`) |
| 4 | One-byte marker | REFUSE (`marker_invalid`) |
| 5 | Malformed JSON | REFUSE (`marker_invalid`) |
| 6 | Forged marker with incorrect digest | REFUSE (`payload_mismatch`) |
| 7 | Incorrect model identity | REFUSE (`payload_mismatch`) |
| 8 | Model modified without manifest update | REFUSE (`model_mismatch`) |
| 9 | Model + bundled manifest edited together, trusted approval unchanged | REFUSE (`manifest_unapproved`/`payload_mismatch`) |
| 10 | Model + manifest + marker replaced together | REFUSE (`payload_mismatch`) |
| 11 | Missing licence/notice | REFUSE (`resource_missing`/`license_invalid`) |
| 12 | Missing model | REFUSE (`model_missing`) |
| 13 | Unexpected additional model resource | REFUSE (`unexpected_resource`) |
| 14 | Path traversal / symlink or junction escape | REFUSE (`path_escape`/`model_mismatch`; junction test skips only if Windows refuses junction creation) |
| 15 | Valid repeated initialization | PASS, identical result (`test_repeated_validation_is_consistent`) |

### Actual frozen runtime

Authorized engine copy, synthetic tamper fixtures, clean environment, fake
provider credentials, no network:

| Frozen case | Result |
|---|---|
| Authorized control | `available=true`, `qualification_authorized=true`, `models_verified=true` |
| Empty marker | `available=false`, `ocr_qualification_marker_invalid` |
| Forged JSON (wrong composite) | `available=false`, `ocr_qualification_payload_mismatch` |
| Missing model | `available=false`, `ocr_qualification_model_missing` |
| Self-consistent model + manifest + marker substitution | `available=false`, `ocr_qualification_payload_mismatch` |
| Extra `models/extra.onnx` | `available=false`, `ocr_qualification_unexpected_resource` |
| `ocr_models` replaced by a junction | `available=false`, `ocr_qualification_path_escape` |

The frozen tamper tests also ran a native Core 3B pair on the refused bundle:
2 admitted revision pairs, 2 revision-change findings, 0 OCR observations. The
tamper did not break native analysis and created no OCR finding.

`bim_bridge.exe ocr-status` for each case returned
`models_verified=false`, `backend_available=false` and an explicit reason; the
raw results are in `frozen-negative-v2.json` (copied into the snapshot).

---

## 7. Native-only environment-isolation matrix

Both native-only freezes were produced with `-FreezeOnly` from the same source
and toolchain, one from the default interpreter and one from the OCR-enabled
interpreter (which has RapidOCR, ONNX Runtime, OpenCV and Pillow installed).

| Property | Default environment | OCR-enabled environment |
|---|---|---|
| Freeze interpreter | Python 3.12.10, PyInstaller 6.22.3, hooks 2026.8 | Python 3.12.10, PyInstaller 6.22.3, hooks 2026.9 |
| Frozen files / bytes | 78 / 97,469,968 | 79 / 97,601,306 |
| `rapidocr` present | no | no |
| `onnxruntime` present | no | no |
| `cv2` present | no | no |
| `PIL` present | no | no |
| `ocr_models` / `*.onnx` present | no | no |
| `QUALIFICATION_AUTHORIZED` present | no | no |
| `ocr-status` | unavailable, `frozen_build_ocr_not_qualified` | unavailable, `frozen_build_ocr_not_qualified` |
| Native Core 3B comparison | 2/2 pairs, 2 findings, 0 OCR observations | 2/2 pairs, 2 findings, 0 OCR observations |
| Provider responses | 0 | 0 |
| OCR runs / lines | 0 / 0 | 0 / 0 |

The 1-file/131,338-byte difference is the OCR interpreter's NumPy/openblas patch
payload, not an OCR package. The engineering result is identical. Both builds
passed the spec TOC assertion and the post-freeze
`Assert-NativeOnlyFrozenEngine` scan; any OCR package, ONNX file, marker,
`ocr_models` directory, OpenCV ffmpeg DLL or Pillow `_imaging` extension would
have failed the build.

The `-QualificationOcr` switch was also verified to be refused with
`-Channel release`; a release build cannot carry the qualification marker.

---

## 8. Qualified frozen OCR inference

Authorized OCR engine, synthetic scanned value `550`, clean environment:

| Result | Value |
|---|---|
| OCR run | 1 |
| OCR line | `550` |
| Confidence | `0.99999` |
| Models | `PP-OCRv6_small_det` + `PP-OCRv6_small_rec` + `ch_ppocr_mobile_v2.0_cls` |
| ONNX provider | `CPUExecutionProvider` (manifest/engine policy) |
| Coverage | 2 pages, 1 OCR-required page, 1 OCR-completed page, 1 region completed |
| OCR engineering evidence | 1 annotation, 1 geometry-corroborated, 1 comparison-admitted |
| OCR-assisted result | 1 advisory comparison/finding |
| External provider responses | 0 |
| Repeated index | still 1 OCR run / 1 line |
| Repeated detect | 0 new findings, 2 comparisons deduplicated, 2 duplicate findings avoided |
| Detailed PDF | 6 pages, text contains `550` and `OCR` |
| Management PDF | 5 pages, text contains `OCR` |

The OCR finding remains advisory, not a confirmed native text reading or a
confirmed defect.

---

## 9. Frozen Core 3A, Core 3B and V2 results

All from the authorized frozen engine and isolated synthetic roots.

### Core 3A cross-view

| Field | Value |
|---|---|
| `cross_view_status` | `completed` |
| distinct views | 2 |
| view pairs admitted | 1 |
| property comparisons admitted | 2 |
| different comparisons | 2 |
| findings | 2 (advisory) |
| engineering complete | true |

### Core 3B cross-revision

| Case | Result |
|---|---|
| Different values (A/B, 500 vs 550) | `cross_revision_status=completed`, 2 pairs admitted, 2 different comparisons, 2 `revision_dimension_change` findings, 0 OCR observations |
| Equal values (A/B, both 500) | `completed`, 2 pairs admitted, 2 equal comparisons, 0 different comparisons, 0 findings |

Revision chronology is not invented; the changed-value finding remains advisory
and is not a design-defect claim.

### V2 offline

| Field | Value |
|---|---|
| Execution status | `completed` |
| Provider | `--no-provider`, `provider_live=false` |
| Provider requests | 0 |
| `visual_model_responses` | 0 |
| External requests | `null` in the V2 report; independently 0 provider requests and 0 recorded model responses |
| Engineering complete | false (honest: the V2 pass is not a complete engineering claim) |
| Network canary connections | 0 |

---

## 10. Offline isolation evidence

- All frozen runs used a clean environment with a local TCP proxy canary
  (dynamic port), synthetic sentinel values for `DEEPSEEK_API_KEY`/`BIM_API_KEY`,
  `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `PIP_NO_INDEX=1`, and empty
  `PYTHONPATH`/`PYTHONHOME`/`BIM_ENGINE_DIR`/`BIM_BRIDGE_SCRIPT`/`BIM_PYTHON`.
- The canary recorded **0** connections across OCR inference, Core 3A, Core 3B,
  native-only runs, V2 and both PDF reports.
- V2 used `BIM_V2_DEV=1` with an explicitly authorized disposable synthetic root
  under `%TEMP%` and `--no-provider`; it never touched installed/portable data.
- A synthetic **legacy** `BIM_V2_LIVE_CONSENT` document (version `0.9.0`) and
  fake ambient provider keys were present for one additional V2 offline run. The
  offline `--no-provider` path completed with `provider_requests=0`,
  `provider_live=false` and zero canary connections; the legacy ambient state did
  not activate live dispatch. The live-consent refusal/enforcement path itself
  was not exercised in this slice.
- No real external-provider request was made. The earlier Phase 1 disclosed
  DeepSeek incident (8 HTTP 200 responses with synthetic PDFs) is history and is
  not part of this evidence; this slice used no live provider.

---

## 11. Toolchain and artifact hashes

### Toolchain

| Item | Default environment | OCR environment |
|---|---|---|
| Python | 3.12.10 | 3.12.10 |
| PyInstaller | 6.22.3 | 6.22.3 |
| pyinstaller-hooks-contrib | 2026.8 | 2026.9 |
| Required native-only | Python/PyInstaller asserted | Python/PyInstaller asserted |
| Required OCR | — | Python/PyInstaller/hooks 2026.9 asserted |

`requirements.txt` SHA-256:
`4EEA3D16F4F2299811F06060CD821F7BF214B5D2CAD6DA50BCE3E9FC875C304D`.

`requirements-ocr.txt` SHA-256:
`D747E24CA6B04301E201AB92EEA7FDFE7D91166C53BEA628DDB23164D839E381`.
It pins RapidOCR 3.10.0, ONNX Runtime 1.31.0, OpenCV 5.0.0.93, Pillow 13.0.0,
NumPy 2.5.4 and the supporting packages; `bim_bridge.spec` asserts every pin
against the actual freeze environment.

Source model manifest SHA-256:
`8C06E4E47E96542096DA30828E146EF7B3A5418AE0B94327FABB5939EBE0B85F`.

### Frozen artifacts

| Artifact | Files | Bytes | Tree SHA-256 | `bim_bridge.exe` SHA-256 |
|---|---:|---:|---|---|
| Authorized OCR | 128 | 303,490,556 | `d3546755efb219d04f7df93950166f45c1ef2b0b9d20ae92df0727bf914f5a7e` | `4FC39ED05E9916D14ADEC0BC9232BEC766BA8DA6DF03B7B92F32F47A43835EB2` |
| Native-only (default env) | 78 | 97,469,968 | `1f4edd441d73ccf0031a35eb72a0acd80b0355a289318dbb2253157af779b0f2` | `D3E58B780DDBAAA69F8B74A3972FA91E71C2CC6E3E79C0F4A575F7A8C332355C` |
| Native-only (OCR env) | 79 | 97,601,306 | `8d9e3689d842144e865886e02f0fb22fd62277647f3415e5b2ec02c313d1a99c` | `97A7AA51BDA488737E18B6C90F9E764FB6F8967B87ABA6FEE240645893A7DD99` |

Authorized marker SHA-256:
`962E5B57EB1AD7D4EEE8A128778AB38E318EFBA8C997E871BE899D37C1C87A6D`.
Marker schema 1.1.0; declared executable digest
`4FC39ED05E9916D14ADEC0BC9232BEC766BA8DA6DF03B7B92F32F47A43835EB2` matches the
staged executable. Declared composite
`8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179` matches the
approved and actual payload.

### Reproducibility

Two authorized OCR freezes from the same source/toolchain, excluding the
per-build marker, produced the identical pre-marker freeze tree
`b064df0a9d4a322d7efcf92c0803bed1c491b319775c1539bfa1bef11e971d86` and the
identical `bim_bridge.exe` SHA-256
`4FC39ED05E9916D14ADEC0BC9232BEC766BA8DA6DF03B7B92F32F47A43835EB2`.
`SOURCE_DATE_EPOCH` and `PYTHONHASHSEED=0` were preserved. This is same-toolchain
reproducibility only; cross-toolchain reproducibility is not claimed.

---

## 12. Verification summary and remaining limitations

### Verified

- 31 focused qualification/packaging Python tests passed.
- 7 authorized frozen OCR tests passed (1 native-only-only test skipped by design).
- 2 native-only frozen tests passed on each of the two native-only builds.
- 93 Core 3A/3B/PDF focused tests passed.
- 2 real local OCR source tests (`test_offline_core1_real.py`) passed.
- 1 Offline Core 2 real bridge test passed.
- `ocr_packaging.tests.ps1`, `toolchain.tests.ps1`,
  `workspace_paths.tests.ps1`, `release_publish.tests.ps1` and
  `qualification.tests.ps1` passed.
- Full Python suite: **2438 passed, 16 skipped** in 981.32 s from the final
  source tree (including the post-hardening qualification tests).

### Not verified / limitations

- **Not independently reviewed or certified.** This is implementer evidence.
- **No installer, installation, clean-machine run, Defender scan or installed
  GUI Save As.** The `-FreezeOnly` path was used; no desktop app or installer
  was built.
- **Strong anti-tamper is not provided.** The compiled approval record is an
  in-application trust anchor; an attacker who can replace the engine code can
  change it. A signing/OS-enforcement boundary remains future work.
- **The Phase 1 marker schema changed to 1.1.0.** A Phase 1-era 1.0.0 marker is
  refused; a new qualification freeze must write the 1.1.0 record. This is
  intentional and fail-closed.
- **V2 `external_requests` is `null`.** The zero-provider claim is supported by
  `provider_requests=0`, `provider_live=false`, zero
  `visual_model_responses`, and zero canary connections, not by a non-null
  external-request counter.
- **Live-consent enforcement was not exercised.** A synthetic legacy consent
  document was present but inert on the offline `--no-provider` path; no live
  provider was constructed or authorized.
- **Tauri/Rust code, schema v18, comparison policy and OCR inference were not
  changed.** No installed/frozen shell was rebuilt.
- **Native file-count difference** between the two native-only builds is the
  installed NumPy/openblas patch payload; engineering behavior was verified
  identical, but byte-identical equality across interpreters is not claimed.
- **No real external-provider request was made or authorized.** Ambient sentinel
  credentials were inert.

---

## 13. Final Git state and acceptance recommendation

- HEAD and tree remain `7f64903ceacaaf2a60d1386560e34ebd8933b4f7` /
  `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94`.
- The working tree contains the pre-existing Phase 1 changes plus this
  correction; **nothing was committed, pushed, merged, tagged, built into an
  installer, installed or released**.
- Deliverable: this document plus
  `snapshots/installer_phase1r/qualification-2026-10-27.json`.

**Recommendation:** focused independent adversarial acceptance of this
authorization/integrity and native-only-isolation correction. Phase 2 must not
begin automatically; it requires a separate read-only planning authorization
after that acceptance.

**INSTALLER PHASE 1-R IMPLEMENTED — READY FOR FOCUSED INDEPENDENT ACCEPTANCE**

