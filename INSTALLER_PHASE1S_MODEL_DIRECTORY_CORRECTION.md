# INSTALLER PHASE 1-S
## Frozen OCR Model-Directory Authority Enforcement

**Date:** 2026-10-27  
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`  
**Status:** implemented in source; **uncommitted**, **unreleased**, **not independently reviewed**.  
**Scope:** the single independently confirmed Installer Phase 1 blocker — a
qualified frozen engine could load an unapproved OCR model directory through
`--ocr-model-dir` while its qualification gate validated only the bundled
approved payload.

Evidence snapshot: `snapshots/installer_phase1s/qualification-2026-10-27.json`.

---

## 1. Verified starting state

| Item | Value |
|---|---|
| Starting HEAD | `7f64903ceacaaf2a60d1386560e34ebd8933b4f7` |
| Starting tree | `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Working tree at start | pre-existing uncommitted Phase 1 + 1-R slice (15 modified files, 12 untracked implementation/evidence paths) |

The Phase 1 and 1-R changes were inspected and preserved. No reset, checkout,
stash, clean, commit, merge, tag, push, installer build, installation or
production-data write was performed.

The independently confirmed blocker was reproduced from
`INSTALLER_PHASE1R_FINAL_INDEPENDENT_ACCEPTANCE.md` §5: an `alt-good` bundle
loaded and produced a persisted OCR line under an unapproved manifest identity,
and an `alt-bogus` bundle with arbitrary bytes plus a self-consistent manifest
reported `models_verified=true` and reached an inference attempt.

---

## 2. Exact bypass root cause

Four facts combined:

1. `ocr_feature.qualification_build_status()` always validated
   `OCR_QUALIFICATION_MARKER.parent` — the bundled directory.
2. `offline_review.ocr_status()` and
   `ocr_integration.build_ocr_runtime()` passed `Config.ocr_model_dir` straight
   to `OcrEngine`.
3. `bim_bridge.py` exposed `--ocr-model-dir` on `ocr-status` and `pipeline`, and
   `_engine_config()` copied it into `Config.ocr_model_dir`.
4. `OcrEngine` verified only the selected directory's own `manifest.json`
   against its own files. It never consulted the compiled approval record, so a
   self-consistent alternate manifest was indistinguishable from the approved
   bundle.

The qualification result was therefore separated from the directory that was
actually loaded. The fix closes both the selection gap (wrong directory) and the
check-then-use gap (bytes replaced after qualification, with the manifest
rewritten to match).

---

## 3. Modified files and functions

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/ocr_feature.py` | New `resolve_ocr_model_dir(config)` returns the validated directory that OCR may load and a `QualificationResult` refusal. New `OcrModelDirRefused`. `ocr_build_refusal()` now also reports an unapproved override, so indexing records a truthful coverage limitation. |
| `bim_review_engine/bim_engine/ocr_trust.py` | New `evaluate_model_dir_override(requested, approved_dir=..., requested_resolved=...)`: absolute-path, no-`..`, no-reparse-component and exact-resolved-directory checks. Refusals: `ocr_qualification_path_escape` or `ocr_qualification_model_dir_unapproved`. |
| `bim_review_engine/bim_engine/ocr_engine.py` | New `MODEL_DIR_UNAPPROVED`, `MODEL_BUNDLE_UNAPPROVED`, `_frozen_build()`, `_frozen_model_dir_error()`, `_approved_bundle_error()`. `OcrEngine.__init__` refuses any non-bundled directory in a frozen build. `verify_models()`, `initialize()` and `doctor()` re-check the manifest/model identities against `ocr_model_approval.py` before the backend is constructed. |
| `bim_review_engine/bim_engine/ocr_integration.py` | `build_ocr_runtime()` resolves the selected directory through `resolve_ocr_model_dir()` and raises before constructing any engine on refusal. `_record_model_authority()` verifies models, then persists `model_dir`, manifest id, composite digest, marker path/hash and model keys as a normal `run_events` row (no schema change). |
| `bim_review_engine/bim_engine/offline_review.py` | `ocr_status()` uses the resolved selected directory, reports `model_dir`, `model_dir_authorized` and the explicit refusal, and never constructs an engine for a refused override. |
| `bim_review_engine/bim_engine/config.py` | `ocr_model_dir_requested` preserves the caller's exact path for the authority check while `ocr_model_dir` remains the resolved path used by source development. |
| `desktop/bridge/bim_bridge.py` | `_engine_config()` preserves the raw `--ocr-model-dir` value as well as the resolved path. |
| `bim_review_engine/tests/test_installer_phase1s_model_dir_authority.py` | New source-level authority tests. |
| `bim_review_engine/tests/test_installer_phase1s_frozen_authority.py` | New frozen matrix (requires `BIM_FROZEN_ENGINE`). |
| `AGENTS.md`, `ARCHITECTURE.md`, `BUILD.md`, `CHANGELOG.md`, `SECURITY.md`, `WINDOWS_INSTALLER_QUALIFICATION_PLAN.md` | Documentation of the frozen model-directory policy and this slice. |

No comparator, OCR evidence authority, V1/V2 scheduler, SQLite schema, provider
routing, human review, source freshness, PDF semantics, native-only isolation,
pinned toolchain or model licensing/approval data was changed.

---

## 4. Frozen versus development model-directory policy

### Source development

`Config.ocr_model_dir` remains supported and is passed through unchanged after
normal path resolution. This preserves isolated model qualification and tests.
No frozen authority rule is applied when `sys.frozen` is false.

### Qualified frozen engine

The bundled directory `bim_engine/ocr_models` is the only payload the compiled
approval record and the marker validated, so it is the only directory that may
be loaded.

- No override → the bundled directory is selected.
- Explicit override equal to the bundled directory → accepted only if it is an
  absolute canonical path with no `..` and no symbolic-link/junction/reparse
  component, and it resolves to exactly the bundled directory.
- Any other override → refused with
  `ocr_qualification_model_dir_unapproved` (different directory) or
  `ocr_qualification_path_escape` (relative, traversal, link/junction, alias).
- The loader consumes the returned bundled directory, not the caller's alias.
- A native-only frozen engine still refuses OCR regardless of the override; an
  explicit model directory is never an authorization path.

The refusal is explicit and fail-closed; a self-consistent alternate manifest is
never a substitute for the compiled approval record.

---

## 5. Actual validation-to-loader path reconciliation

```
CLI --ocr-model-dir
  → Config.ocr_model_dir_requested (raw) + Config.ocr_model_dir (resolved)
  → ocr_feature.resolve_ocr_model_dir(config)
      frozen:
        qualification_build_status() must be authorized
        request must be canonical and equal to marker.parent
        selected = marker.parent (the validated directory)
        otherwise return a QualificationResult refusal
      source: selected = config.ocr_model_dir
  → ocr_status(): reports model_dir / model_dir_authorized / refusal; no engine
  → build_ocr_runtime(): raises OcrModelDirRefused on refusal; otherwise
        OcrEngine(OcrEngineConfig(model_dir=selected))
  → OcrEngine.__init__: frozen build rechecks selected == bundled OCR_MODEL_DIR
  → OcrEngine.verify_models()/initialize()/doctor():
        manifest.verify(selected)               # actual bytes vs manifest
        _approved_bundle_error(manifest)        # manifest vs compiled record
  → RapidOcrBackend(manifest, config)            # loads only selected paths
  → OcrStore.start_run(...) persists engine, manifest_id and model_sha256
```

There is no re-resolution of an unchecked override after validation, and no
inference can start from a refused directory.

---

## 6. Positive and negative frozen results

Rebuilt from the modified source with the pinned toolchain
(`.venv-ocr`, Python 3.12.10, PyInstaller 6.22.3, hooks 2026.9), then authorized
with the project’s own 1.1.0 marker writer. All probes used isolated synthetic
roots under `%TEMP%\kilo\installer-phase1s\`.

| # | Frozen case | Result |
|---:|---|---|
| 1 | Approved bundled models, no override | `available=true`, `models_verified=true`, `model_dir` = bundled directory; real OCR `550` (0.99999); persisted manifest/digest and `ocr_model_authority` event |
| 2 | Explicit exact approved path | accepted; `model_dir` = bundled directory |
| 3 | Alternate valid model directory | refused `ocr_qualification_model_dir_unapproved`; 0 OCR runs |
| 4 | Alternate self-consistent manifest | refused; 0 OCR runs |
| 5 | Alternate model/manifest with a different digest | refused; 0 OCR runs |
| 6 | Alternate directory with arbitrary invalid model bytes | refused before inference; 0 OCR runs |
| 7 | Same model bytes, unapproved identity | refused; 0 OCR runs |
| 8 | Relative path, `..` traversal, junction (and symlink when Windows permits it) | refused `ocr_qualification_path_escape` |
| 9 | Missing approved bundled model | refused `ocr_qualification_model_mismatch` / `model_missing`; native pair intact |
| 10 | Corrupted bundled model | refused `ocr_qualification_model_mismatch` before inference; 0 OCR runs |
| 11 | Empty / forged marker | refused `ocr_qualification_marker_invalid`; native pair intact |
| 12 | Native-only engine + full approved model override | OCR unavailable, `frozen_build_ocr_not_qualified` |
| 13 | Repeated Full Review | 1 OCR run / 1 line, second detect `findings_inserted=0`, duplicates avoided |
| 14 | Core 3A / Core 3B after OCR refusal | cross-view `completed` (2 different comparisons, 2 findings); cross-revision 2 pairs / 2 findings; 0 OCR observations |
| 15 | Offline V2 after OCR refusal | `completed`, `provider_requests=0`, `provider_live=false`, 0 `visual_model_responses` |

Every refusal also produced an explicit coverage limitation of the form
`OCR is unavailable: <code>: <message>` and `overall_status=partially_analyzed`.

### Focused test commands and results

- `pytest tests\test_installer_phase1s_model_dir_authority.py -q` → **12 passed, 1 skipped**
  (the skip is symlink creation not permitted; the junction path is exercised).
- `pytest tests\test_installer_phase1s_frozen_authority.py -q` (qualified
  engine) → **13 passed, 1 skipped** (native-only-only test skipped by design).
- `pytest tests\test_installer_phase1_frozen_ocr.py -q` (prior Phase 1-R matrix)
  → **7 passed, 1 skipped**.
- Native-only build: `test_native_only_engine_refuses_a_full_approved_model_override`
  → **1 passed**; prior native-only test → **passed**.
- Related source suites: Phase 1/1-R qualification and OCR engine/remediation
  **80 passed, 1 skipped**; offline Core 1/2 **22 passed**; bridge and offline
  Core 1R-D/E/F/G **60 passed**; Core 3A/3B/PDF **80 passed**; isolated real OCR
  (`test_ocr_stage3_real.py`) **23 passed**.
- PowerShell guards (`ocr_packaging`, `toolchain`, `workspace_paths`,
  `release_publish`, `qualification`) → all passed.
- Full Python suite was attempted but exceeded the 25-minute command window at
  57%; it is **not claimed as a full-suite pass** in this slice. The focused
  suites above cover every changed runtime module and the frozen matrix.

---

## 7. Native analysis preservation

For every OCR refusal the frozen probes ran an independent native two-revision
pair: **2 admitted pairs / 2 native findings / 0 OCR observations**. The
Core 3A cross-view fixture remained `completed` with 2 view comparisons and 2
advisory findings, and the Core 3B equal/changed cases retained their accepted
semantics. V2 completed offline with no provider. A refused OCR pass sets
`ocr_execution_status=unavailable` and a coverage limitation; it does not fail,
delete or reinterpret native evidence.

---

## 8. Offline isolation evidence

A local TCP proxy canary was started on `127.0.0.1:<ephemeral>` and
`HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY` were pointed at it while a frozen
`--offline-full-review --offline-ocr` pipeline ran with a refused override and a
`v2-dev-run --no-provider` followed on the same isolated synthetic root.

| Signal | Result |
|---|---|
| Canary accepted a connection | **False** |
| V2 `provider_requests` | **0** |
| V2 `provider_live` | **False** |
| V2 `execution_status` | `completed` |
| `ocr_runs` after refused override | **0** |
| `visual_model_responses` | **0** |

Fake sentinel provider credentials were present. No provider was constructed, no
model download occurred and no real external request was made.

---

## 9. Artifact hashes and model provenance

Built directly from the modified source with the pinned spec (no `-FreezeOnly`
staging overwrite of the accepted artifact). Two independent OCR freezes were
byte-identical before the marker.

| Artifact | Files | Bytes | Tree SHA-256 | `bim_bridge.exe` SHA-256 |
|---|---:|---:|---|---|
| Qualified OCR, pre-marker | 127 | 303,494,169 | `32e5f52fca8bd85a60b659d5c025f4ddcb1a40e87c6882a2d16395aa0130e24f` | `89B2A02FD0D9C77A923C3526D6D27EEBCD9314DCEFC2025EF31D1E817DF29B82` |
| Qualified OCR, marker staged | 128 | 303,496,117 | `cb94592934b783dbf2d6d1d28258cbadad9df21e7461ac2aae72283262c5e5b6` | same |
| Second pre-marker freeze | 127 | 303,494,169 | `32e5f52fca8bd85a60b659d5c025f4ddcb1a40e87c6882a2d16395aa0130e24f` | same |
| Native-only (default env) | 78 | 97,475,573 | `17e55269d437c106bdcab224d9186ca0c54ea4b5787b854a40cf06c6da33961d` | `5B014EBB78C2656B53F21F3CAA4A3C7C9D1453BE8BA99CA0C5E49067C396AF11` |

Authorized marker SHA-256:
`54F9357739B4FAACD946CDFF07C407610F0EA0C7AC07BB6ECBF363173DEB8319`
(schema 1.1.0, executable digest `89B2A02F…9B82`, composite
`8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179`).

Model bundle provenance (validated against the compiled approval record):

| Key | Model identity | File | SHA-256 | Bytes |
|---|---|---|---|---|
| det | `PP-OCRv6_small_det` | `models/PP-OCRv6_det_small.onnx` | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` | 9,929,594 |
| rec | `PP-OCRv6_small_rec` | `models/PP-OCRv6_rec_small.onnx` | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` | 21,234,383 |
| cls | `ch_ppocr_mobile_v2.0_cls` | `models/ch_ppocr_mobile_v2.0_cls_mobile.onnx` | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` | 585,532 |

Source model manifest SHA-256:
`8C06E4E47E96542096DA30828E146EF7B3A5418AE0B94327FABB5939EBE0B85F`.
`requirements-ocr.txt` SHA-256:
`D747E24CA6B04301E201AB92EEA7FDFE7D91166C53BEA628DDB23164D839E381`.

The authorized run persisted `manifest_id=ppocrv6-small-onnx-rapidocr-3.10.0`,
`model_sha256=8300A3F6…D179`, and one `ocr_model_authority` run event containing
the selected `model_dir`, manifest id, composite digest, marker path/hash and
model keys. A refusal writes no OCR run and no authority event.

---

## 10. Remaining unverified behavior and limitations

- **Not independently reviewed or certified.** This is implementer evidence.
- **No installer, installation, clean-machine run, Defender scan or installed
  GUI Save As.** Only direct PyInstaller spec freezes and frozen CLI probes were
  used. The exact `-FreezeOnly` staging-overwrite path was not exercised.
- **The qualified freeze was built from a dirty working tree.** The marker
  records `source_commit = 7f64903…` (HEAD), not a content hash of the build
  input; clean-commit rebuild provenance remains a Phase 2 prerequisite.
- **No Tauri/WebView2 shell exercise** in this slice; the installed shell does
  not forward `--ocr-model-dir`, but the engine CLI is now fail-closed anyway.
- **No real-drawing OCR accuracy claim.** Synthetic fixtures only.
- **No strong anti-tamper.** The compiled approval record is not a signature; an
  attacker who can replace the engine code or the current-user install tree can
  change the anchor. OS code signing/ACL remains future work.
- **Runtime `rapidocr` distribution metadata is not bundled**, so the exact
  version remains a build-time pin (recorded as `unknown` at runtime); module
  presence and the `onnxruntime` version are checked.
- **Same-toolchain reproducibility only**; cross-toolchain byte identity is not
  claimed.
- **The full Python suite did not complete within the command window** (57% at
  25 minutes). Focused suites cover the changed modules; no full-suite pass is
  claimed.
- **No external provider call was made or authorized.**

---

## 11. Final Git state

- HEAD remains `7f64903ceacaaf2a60d1386560e34ebd8933b4f7`; tree remains
  `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94`; branch
  `review/stage3-source-freeze-2026-10-23`.
- The working tree contains the preserved Phase 1/1-R slice plus this Phase 1-S
  correction and its tests/evidence. **Nothing was committed, pushed, merged,
  tagged, built into an installer, installed or released.**
- The ignored staged engine under `desktop/src-tauri/engine/` was not modified.
  All new frozen artifacts and probes live under
  `%TEMP%\kilo\installer-phase1s\`, outside the repository.
- Deliverable: this document plus
  `snapshots/installer_phase1s/qualification-2026-10-27.json`.

---

**INSTALLER PHASE 1-S IMPLEMENTED — READY FOR FOCUSED INDEPENDENT ACCEPTANCE**
