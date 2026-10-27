# INSTALLER PHASE 1-S — FINAL FOCUSED INDEPENDENT ACCEPTANCE

**Review type:** independent, adversarial, read-only acceptance of the Installer
Phase 1-S frozen model-directory authority correction (Windows packaging /
PyInstaller / frozen offline OCR / model-directory provenance).

**Date:** 2026-10-27.

**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`

**Reviewed baseline:** HEAD `7f64903ceacaaf2a60d1386560e34ebd8933b4f7`, tree
`ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94`, branch
`review/stage3-source-freeze-2026-10-23`. The accepted Core 3B checkpoint
`6addeb3bfb2ba3b9708217e946a308b55bc651e8` is present.

**Reviewed subject:** the uncommitted Phase 1/1-R/1-S working-tree slice, the
corrected qualified frozen engine under
`%TEMP%\kilo\installer-phase1s\engine-authorized\`, the native-only frozen
engine under `%TEMP%\kilo\installer-phase1s\native-dist\`, the pre-fix staged
engine under `desktop/src-tauri/engine\`, and the implementation records
`INSTALLER_PHASE1R_FINAL_INDEPENDENT_ACCEPTANCE.md`,
`INSTALLER_PHASE1S_MODEL_DIRECTORY_CORRECTION.md`,
`WINDOWS_INSTALLER_QUALIFICATION_PLAN.md` and
`snapshots/installer_phase1*`.

**Review limits:** no source, test, fixture, model-approval or Git-history
change; no commit, reset, merge, push or tag; no NSIS installer build or
installation; no read or write of `%LOCALAPPDATA%\Teikningayfirferd`, DEMO21 or
the paused historical run; no Tauri/WebView2 shell exercise; no real-drawing
accuracy claim; no host firewall or packet capture. All probes used isolated
copies under `%TEMP%\kilo\installer-phase1s-accept\`.

## Verdict summary

**Verdict: accept the corrected source and corrected qualified frozen artifact,
with mandatory packaging prerequisites.** The original bypass is closed on the
corrected frozen engine, approved bundled OCR remains fully functional, and
every exercised unapproved directory/payload is refused before OCR inference.
The repository-staged engine is still the **pre-fix Phase 1-R artifact**; it is
not the corrected artifact and still demonstrates the original bypass. It must
not be packaged. This acceptance does **not** certify the currently staged
`desktop/src-tauri/engine` as the corrected engine. Re-freeze/re-stage from a
clean local commit is a Phase 2 prerequisite, not a failure of this correction
(see §9–§10).

## 1. Verified source, working tree and artifact identity

The project tree-hash function (`Get-TreeHash`: relative path + size + SHA-256,
sorted by full path) was used. All values below were independently recomputed.

| Item | Independent observation |
|---|---|
| `git rev-parse HEAD` | `7f64903ceacaaf2a60d1386560e34ebd8933b4f7` (matches) |
| `git rev-parse HEAD^{tree}` | `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94` (matches) |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Working tree | dirty: 20 modified files + 17 untracked implementation/evidence paths, all the pre-existing Phase 1/1-R/1-S slice; no unexpected source change |
| Source-tree marker | absent (`bim_review_engine\bim_engine\ocr_models\QUALIFICATION_AUTHORIZED` does not exist) |
| Corrected qualified engine | `%TEMP%\kilo\installer-phase1s\engine-authorized` |
| Corrected `bim_bridge.exe` | `89B2A02FD0D9C77A923C3526D6D27EEBCD9314DCEFC2025EF31D1E817DF29B82` |
| Corrected pre-marker tree | `32e5f52fca8bd85a60b659d5c025f4ddcb1a40e87c6882a2d16395aa0130e24f`, 127 files, 303,494,169 bytes |
| Corrected marker-staged tree | `cb94592934b783dbf2d6d1d28258cbadad9df21e7461ac2aae72283262c5e5b6`, 128 files, 303,496,117 bytes |
| Corrected marker SHA-256 | `54F9357739B4FAACD946CDFF07C407610F0EA0C7AC07BB6ECBF363173DEB8319`, schema `1.1.0`, kind `bim-ocr-qualification-authorization`, `source_commit = 7f64903…`, build switch `-QualificationOcr` |
| Native-only engine | `%TEMP%\kilo\installer-phase1s\native-dist\bim_bridge` |
| Native-only tree | `17e55269d437c106bdcab224d9186ca0c54ea4b5787b854a40cf06c6da33961d`, 78 files, 97,475,573 bytes |
| Native-only `bim_bridge.exe` | `5B014EBB78C2656B53F21F3CAA4A3C7C9D1453BE8BA99CA0C5E49067C396AF11`; no marker, no `ocr_models` |
| **Staged repository engine** | `desktop/src-tauri/engine` tree `5ed96dca3758d653384d87dc18b1e5e3d6a39318c087e7ce7a5320bb4c4d86b5`, 128 files, 303,490,556 bytes |
| Staged `bim_bridge.exe` | `4FC39ED05E9916D14ADEC0BC9232BEC766BA8DA6DF03B7B92F32F47A43835EB2`; marker `DF085633C5A9A1BB2F2795DC849029DEAC6DF4C09CF49579A4ADD46DC80037D8` — **pre-fix Phase 1-R artifact** |

Model provenance in the corrected engine was independently re-hashed and matches
the source model directory, the bundled manifest and the compiled approval
record:

| Key | File | SHA-256 | Bytes |
|---|---|---|---:|
| det | `models/PP-OCRv6_det_small.onnx` | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` | 9,929,594 |
| rec | `models/PP-OCRv6_rec_small.onnx` | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` | 21,234,383 |
| cls | `models/ch_ppocr_mobile_v2.0_cls_mobile.onnx` | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` | 585,532 |

Composite `8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179`;
source manifest `8C06E4E47E96542096DA30828E146EF7B3A5418AE0B94327FABB5939EBE0B85F`;
`requirements-ocr.txt` `D747E24CA6B04301E201AB92EEA7FDFE7D91166C53BEA628DDB23164D839E381`;
engine `rapidocr` 3.10.0 / `onnxruntime` 1.31.0 / `CPUExecutionProvider`.

The working-tree diff is the expected Phase 1/1-R/1-S slice: new
`bim_engine/ocr_trust.py` and `bim_engine/ocr_model_approval.py`; changes to
`ocr_feature.py`, `ocr_engine.py`, `ocr_integration.py`, `offline_review.py`,
`config.py`, `desktop/bridge/bim_bridge.py`, the PyInstaller spec,
`build_release.ps1`, packaging guards, tests and the corresponding documentation.
There is no comparator, OCR evidence-authority, V1/V2 scheduler, SQLite schema
or provider-routing change in this slice.

The corrected artifact was built from a **dirty working tree**. Its marker
records only `source_commit = 7f64903…`, not a content hash of the build input.
It is therefore a **qualification artifact**, not a release artifact.

## 2. Original bypass reproduction and corrected outcome

The original bypass was independently reproduced on the actual pre-fix staged
artifact (`4FC39…`), not only on the implementer's temporary copy. The alternate
bundle `alt-selfconsistent` contains the three approved ONNX bytes but declares
`manifest_id = "unapproved-alt-selfconsistent"` and has no qualification marker.

| Probe on pre-fix artifact | Observed |
|---|---|
| `ocr-status … --ocr-model-dir alt-selfconsistent` | `available=true`, `models_verified=true`, `manifest_id="unapproved-alt-selfconsistent"` |
| `ocr-status … --ocr-model-dir alt-bogus` (invalid det bytes + rewritten manifest) | `available=true`, `models_verified=true`, `manifest_id="unapproved-alt-bogus"` |
| Full `scan → extract → index → detect` with `--ocr-model-dir alt-selfconsistent` | `ocr_runs=1`, persisted `manifest_id="unapproved-alt-selfconsistent"`, `ocr_lines=["550"]` |
| Pre-fix executable/marker before vs after | unchanged; the review did not modify the staged artifact |

The corrected engine on the identical fixtures:

| Probe | Result |
|---|---|
| Approved bundled directory, no override | `available=true`, `models_verified=true`, `model_dir_authorized=true`, `model_dir` = bundled directory; real OCR `550` |
| Explicit exact approved absolute path | accepted; `model_dir` = bundled directory (the loader consumes the returned bundled path, not the caller alias) |
| Alternate valid bundle (approved bytes, no marker) | refused `ocr_qualification_model_dir_unapproved`; 0 OCR runs |
| Alternate approved bundle with a copied, valid marker | refused `ocr_qualification_model_dir_unapproved`; 0 OCR runs |
| Alternate self-consistent manifest (same bytes, unapproved identity) | refused `ocr_qualification_model_dir_unapproved`; 0 OCR runs |
| Alternate invalid model bytes + self-consistent manifest (`alt-bogus`) | refused `ocr_qualification_model_dir_unapproved`; 0 OCR runs |
| Relative path, `..` traversal, junction, junction to the approved directory | refused `ocr_qualification_path_escape`; 0 OCR runs |
| Symlink override | **NOT VERIFIED in this environment** (symlink creation requires a privilege not held); the code checks `st_mode` and the Windows reparse attribute, and the junction case is exercised |
| Missing bundled model (empty det) | refused `ocr_qualification_model_mismatch`; 0 OCR runs |
| Corrupted bundled model (same-size replacement) | refused `ocr_qualification_model_mismatch`; 0 OCR runs |
| Bundled model + manifest rewritten together after qualification | refused `ocr_qualification_manifest_unapproved`; 0 OCR runs |
| Empty marker | refused `ocr_qualification_marker_invalid`; 0 OCR runs |
| Forged marker | refused `ocr_qualification_marker_invalid`; 0 OCR runs |
| Native-only engine + full approved model override + OCR env flags | refused `frozen_build_ocr_not_qualified`; 0 OCR runs; native pair 2/2 |

The alternate invalid-bytes bundle is refused by directory authority **before**
the invalid payload is inspected. The separate case where the *bundled* det file
is replaced with invalid bytes (and the editable manifest is rewritten to match)
is refused by the compiled approval record as `ocr_qualification_manifest_unapproved`
(or `ocr_qualification_model_mismatch` when the manifest is left unchanged);
neither case reaches inference.

## 3. Frozen acceptance matrix

Each row below is an independent full run on isolated synthetic data. For every
rejected case the following were inspected in the persisted SQLite database:
`ocr_runs`, `ocr_lines`, `dimension_annotations`, `run_events`, coverage
limitations and `visual_model_responses`. A returned `available=false` alone was
not accepted as proof.

| Case | Runtime decision | OCR runs / lines | Authority event | Index coverage | Native pair |
|---|---|---:|---|---|---|
| Approved, no override | available | 1 / `550` | 1, bundled path | partial; OCR 1/1; 2 unresolved refs + OCR advisories | 2 pairs / 2 findings |
| Exact approved override | available, bundled path | 1 / `550` | 1, bundled path | partial; OCR 1/1 | not repeated |
| Alternate valid bundle | refused `model_dir_unapproved` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Alternate valid bundle + copied valid marker | refused `model_dir_unapproved` | 0 / 0 | 0 | partial; OCR 0/2 | not repeated |
| Alternate self-consistent identity | refused `model_dir_unapproved` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Alternate invalid bytes | refused `model_dir_unapproved` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Relative path | refused `path_escape` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Traversal | refused `path_escape` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Junction | refused `path_escape` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Missing bundled model | refused `model_mismatch` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Corrupted bundled model | refused `model_mismatch` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Empty marker | refused `marker_invalid` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Forged marker | refused `marker_invalid` | 0 / 0 | 0 | partial; OCR 0/2 | 2 / 2 |
| Native-only + override | refused `frozen_build_ocr_not_qualified` | 0 / 0 | 0 | native pair 2/2; no OCR coverage | 2 / 2 |

For every rejected qualified-engine case (the native-only build has no OCR
coverage to report):

- `analysis_coverage.ocr_required_pages = 2`, `ocr_completed_pages = 0`,
  `overall_status = partially_analyzed`;
- a persisted limitation contained the exact refusal code and message;
- `processing_errors` contained `ocr_runtime_OcrModelDirRefused` with the
  refusal reason (or the qualification refusal for bundled defects);
- no `ocr_runs`, `ocr_lines` or OCR annotation existed;
- status returned `doctor=null`, `models_verified=false` and
  `backend_available=false` for the refused override, so no `OcrEngine` was
  constructed (initialization count 0; execution count 0);
- no `ocr_model_authority` event existed;
- `visual_model_responses = 0`;
- the independent native revision pair still produced **2 admitted pairs / 2
  native findings / 0 OCR observations**.

The positive control produced one OCR run (`completed`), one OCR line `550`,
confidence `1.0`, approved manifest and composite digest, and exactly one
`ocr_model_authority` event naming the bundled directory and marker SHA-256.

## 4. Validation-to-loader provenance reconciliation

The exact exercised path is:

```
CLI --ocr-model-dir
  → bim_bridge._engine_config()
       config.ocr_model_dir_requested = raw Path
       config.ocr_model_dir           = resolved Path
  → Config.__post_init__ preserves the raw path
  → ocr_feature.resolve_ocr_model_dir(config)
       frozen: qualification_build_status() must authorize the bundled payload
       override must be absolute, contain no ".." and contain no
       symlink/junction/reparse component
       override must resolve exactly to OCR_QUALIFICATION_MARKER.parent
       selected directory = the validated bundled directory itself
  → offline_review.ocr_status(): reports model_dir/model_dir_authorized/refusal;
       returns before constructing OcrEngine on refusal
  → ocr_integration.build_ocr_runtime():
       raises OcrModelDirRefused on refusal before constructing OcrEngine
       otherwise OcrEngine(OcrEngineConfig(model_dir=selected_model_dir))
  → OcrEngine.__init__: frozen re-check selected model_dir == bundled OCR_MODEL_DIR
  → OcrEngine.verify_models()/initialize()/doctor():
       manifest.verify(selected)              # actual bytes vs manifest
       _approved_bundle_error(manifest)       # manifest/model identities vs
                                              # compiled ocr_model_approval.py
  → RapidOcrBackend(manifest, config)         # loads only the selected files
  → OcrStore.start_run(...) persists engine, manifest_id and model_sha256
  → _record_model_authority(...) persists model_dir, manifest id, composite,
       marker path/hash and model keys as a normal run event (no schema change)
```

Key conclusions:

- The selected directory returned by `resolve_ocr_model_dir()` is the bundled
  approved directory, not the caller's alias. There is no re-resolution of an
  unchecked override after validation.
- A refused override returns/raises before `OcrEngine` construction. The frozen
  `OcrEngine` also independently refuses any non-bundled model directory.
- The editable bundled `manifest.json` and marker are verified **against** the
  compiled approval record; model + manifest rewritten together (without
  re-freezing) is refused (`ocr_qualification_manifest_unapproved`).
- The compiled record is not a cryptographic signature. A party that can replace
  the engine code or the current-user install tree can change the anchor. That
  pre-existing limitation is not a Phase 1-S blocker and no signing/ACL boundary
  is claimed here.

## 5. Positive frozen integration

Using the corrected frozen engine and isolated synthetic fixtures:

- **Genuine local OCR:** `ocr_runs=1`, status `completed`, engine `rapidocr`
  3.10.0, manifest `ppocrv6-small-onnx-rapidocr-3.10.0`, model digest
  `8300A3F6…D179`, line `raw_text="550"`, confidence `1.0`,
  `span_source=local_ocr`.
- **Provenance:** one `ocr_model_authority` event: selected `model_dir` is the
  bundled directory, marker SHA-256 `54F935…8319`, models `cls/det/rec`.
- **Annotation:** 12 dimension annotations, 11 native + 1 OCR. The OCR
  annotation is `evidence_origin=ocr`, `engineering_level=C`,
  `engineering_admission=geometry_corroborated`,
  `comparison_admission=admitted_to_existing_v1_type_level_comparison`,
  `component_provenance.dimension_value=ocr` and every context component
  (`element_mark`, class note, footprint, leader, terminations, scale, unit,
  comparison context) native.
- **Advisory result:** the OCR-assisted finding is
  `projection_producer=v1_ocr_assisted`, `pipeline=v1_ocr_assisted`,
  `evidence_authority=ocr_corroborated_candidate`, severity `inquiry`,
  confidence `possible_inconsistency`,
  `provenance_class=deterministic_ocr_corroborated`; it is not a confirmed
  defect and not a confirmed native text reading. The second finding is
  `v1_native`.
- **Repeated processing:** still 1 OCR run / 1 line; second `detect` inserted 0
  findings, deduplicated 2 comparisons and avoided 2 duplicate findings; the
  finding count stayed 2.
- **Reports:** detailed PDF 6 pages / 173,635 bytes containing `550` and OCR
  wording; management PDF 5 pages / 144,688 bytes containing OCR wording.
- **Core 3A:** cross-view status `completed`, 1 admitted view pair / 2 property
  comparisons / 2 different comparisons / 2 advisory findings; the same result
  survives a refused OCR override with 0 OCR observations.
- **Core 3B:** equal revision values (500 vs 500) → 2 admitted pairs, 2 equal
  comparisons, 0 different comparisons, 0 findings; the changed native pair
  (500 vs 550) produced 2 pairs / 2 findings in the matrix.
- **V2 offline:** `execution_status=completed`, `engineering_complete=false`
  (truthful: open mandatory questions), `provider_requests=0`,
  `provider_live=false`, `live_requests=0`, `provider_uncertain=0`, 0 persisted
  model responses. On the positive OCR run V2 preserved the 2 V1 findings and
  created 0 provider responses.

## 6. Offline isolation

All runs used a clean environment (`PATH=C:\Windows\System32;C:\Windows`), fake
sentinel provider credentials, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`,
`PIP_NO_INDEX=1`, and proxy variables pointing at a loopback TCP canary.

| Check | Result |
|---|---|
| Canary accepted connections across status, refused-override OCR, V2 and reports | **0** |
| OCR runs after refused override | **0** |
| V2 provider requests / live requests / uncertain | **0 / false / 0** |
| Persisted `visual_model_responses` (refused and positive V2) | **0** |
| Live visual runs | **0** |
| `provider_required` | **false** |
| Model files changed by probes | **no** (hashes unchanged) |
| Runtime download attempted/observed | **none observed**; manifest declares `offline_only=true`, `runtime_downloads_allowed=false` |

**Instrumentation limitation:** a zero-connection loopback proxy canary plus zero
persisted provider/model-response rows is not a host-wide packet-level network
guarantee. No host firewall or packet capture was used. The defensible claim is
"no observed connection attempt, model download, provider request or cloud
fallback in the exercised runs", not "the host cannot reach the Internet".

## 7. Focused regression and packaging guards

| Command | Result |
|---|---|
| `pytest tests\test_installer_phase1s_model_dir_authority.py -q` | **12 passed, 1 skipped** (symlink creation privilege) |
| `BIM_FROZEN_ENGINE=<corrected>` `pytest tests\test_installer_phase1s_frozen_authority.py -q` | **13 passed, 1 skipped** (native-only-only test by design) |
| Native-only engine, `test_native_only_engine_refuses_a_full_approved_model_override` | **1 passed** |
| `BIM_FROZEN_ENGINE=<corrected>` `pytest tests\test_installer_phase1_frozen_ocr.py -q` | **7 passed, 1 skipped** (native-only-only test) |
| `pytest tests\test_installer_phase1r_qualification.py tests\test_installer_phase1_ocr_packaging.py tests\test_ocr_engine.py -q` | **55 passed** |
| `desktop\packaging\ocr_packaging.tests.ps1` | passed (exit 0) |
| `desktop\packaging\toolchain.tests.ps1` | passed (exit 0) |
| `desktop\packaging\workspace_paths.tests.ps1` | passed (exit 0) |
| `desktop\packaging\release_publish.tests.ps1` | passed (exit 0; one symlink scenario skipped) |
| `desktop\packaging\qualification.tests.ps1` | passed (exit 0; one historical-release/host symlink scenario skipped) |

The focused suites cover the changed runtime modules. The full Python suite was
not repeated in this narrow review; the implementer-recorded attempt did not
complete within its command window and is not claimed as a pass.

## 8. PASS / FAIL / NOT VERIFIED matrix

| # | Criterion | Result |
|---:|---|---|
| 1 | Source HEAD/tree match the stated baseline | PASS |
| 2 | Working tree contains only the pre-existing Phase 1/1-R/1-S slice | PASS |
| 3 | Corrected qualified artifact identity (exe, marker, trees) matches the record | PASS |
| 4 | Pre-fix staged artifact identity is the previously reviewed Phase 1-R build | PASS |
| 5 | Original `--ocr-model-dir` bypass reproduced on the pre-fix artifact | PASS (unapproved persisted OCR) |
| 6 | Corrected engine refuses the same alternate directory | PASS |
| 7 | Approved bundled OCR runs with genuine local CPU inference | PASS (`550`, confidence 1.0) |
| 8 | Explicit exact approved path accepted; other overrides refused | PASS |
| 9 | Alternate valid bundle refused (with or without a copied valid marker) | PASS |
| 10 | Alternate self-consistent manifest refused | PASS |
| 11 | Same model bytes / unapproved identity refused | PASS |
| 12 | Invalid alternate model bytes never reach inference | PASS (no OCR run/line) |
| 13 | Relative path, traversal and junction refused | PASS |
| 14 | Symlink override refused | NOT VERIFIED (privilege; code path reviewed; junction exercised) |
| 15 | Modified/missing bundled model refused | PASS |
| 16 | Empty/forged marker refused | PASS |
| 17 | Model + manifest rewritten together after qualification refused | PASS |
| 18 | Native-only build refuses OCR with a full approved override | PASS |
| 19 | Every refusal leaves native analysis usable | PASS (2 pairs / 2 findings each) |
| 20 | Every refusal has 0 OCR runs/lines/annotations/authority events | PASS |
| 21 | Every refusal records an explicit reason and partial coverage | PASS |
| 22 | Positive OCR provenance persisted (manifest, digest, authority event) | PASS |
| 23 | OCR result remains advisory | PASS (`v1_ocr_assisted`, inquiry, candidate) |
| 24 | Repeated work does not duplicate OCR or findings | PASS |
| 25 | Core 3A regression and survival after OCR refusal | PASS |
| 26 | Core 3B changed/equal regression | PASS |
| 27 | V2 offline with zero provider requests | PASS |
| 28 | Both PDF variants | PASS |
| 29 | Offline canary/provider isolation in exercised paths | PASS with instrumentation limitation |
| 30 | No model download observed | PASS (local files, no canary connection) |
| 31 | No external provider fallback after OCR refusal | PASS |
| 32 | Frozen authority tests and packaging guards | PASS |
| 33 | Corrected artifact built from a clean committed tree | **NOT VERIFIED / not claimed** (dirty qualification artifact) |
| 34 | Repository-staged engine is the corrected artifact | **NOT VERIFIED as a packaging state** — staged engine is pre-fix; re-freeze/re-stage is mandatory before packaging |
| 35 | Installed Tauri/WebView2 shell, Full Review/Resume, Save As | NOT VERIFIED (Phase 2) |
| 36 | NSIS installer, clean Windows VM/profile, offline installation | NOT VERIFIED (Phase 2) |
| 37 | Exact `-FreezeOnly` staging-overwrite path | NOT VERIFIED (direct spec freeze/qualified artifact used; no re-stage) |
| 38 | Real-drawing OCR accuracy | NOT VERIFIED (synthetic fixtures only) |
| 39 | Runtime `rapidocr` distribution metadata version | NOT VERIFIED (build-time pin authoritative; runtime metadata absent) |
| 40 | OS signing / ACL / host firewall anti-tamper | NOT VERIFIED (documented limitation) |

## 9. Confirmed blockers

**No new correctness blocker was found in the corrected Phase 1-S slice.** The
original bypass is closed on the corrected frozen artifact, approved bundled OCR
works, every exercised override/payload defect is refused before inference, and
native/Core 3A/Core 3B/V2/report behavior is preserved.

**Mandatory packaging precondition (not a source blocker):** the repository-
staged engine `desktop/src-tauri/engine` is still the pre-fix Phase 1-R artifact
(`4FC39…` / tree `5ed96dca…`) and still demonstrates the old bypass. It must not
be packaged as the Phase 1-S result. The corrected artifact exists only as the
qualification build under `%TEMP%`.

Recorded limitations:

- The corrected artifact was built from a dirty working tree; the marker records
  HEAD, not a content hash of the build input.
- Symlink override creation was unavailable in this environment; the junction
  path and the code's reparse/symlink checks were exercised, but a frozen-engine
  symlink probe is not independently observed.
- The compiled approval record is not a signature; code/install-tree tampering
  can change the anchor. No OS code-signing/ACL boundary is introduced.
- `rapidocr` distribution metadata is not bundled, so the exact version remains
  a build-time pin; module presence and the `onnxruntime` version are checked.
- The full Python suite was not repeated; the full-suite attempt is not claimed
  as a pass.

## 10. Narrow Phase 2 installer prerequisites

1. **Local checkpoint:** commit the accepted Phase 1/1-R/1-S source, tests,
   documentation and evidence on the existing branch; record commit and tree
   hashes. Do not push, merge or tag in this review.
2. **Clean-tree re-freeze and re-stage:** from the committed tree with the pinned
   toolchain (Python 3.12.10, PyInstaller 6.22.3, hooks 2026.9, `.venv-ocr`),
   rebuild the qualified engine, write the 1.1.0 marker and replace
   `desktop/src-tauri/engine`. The current staged engine is pre-fix and must not
   be used.
3. **Packaged engine/resource resolution:** verify Tauri bundles the corrected
   engine and `ocr_models`/marker exactly where the bridge resolves them, and
   that a packaged full review loads only that bundled directory.
4. **Offline WebView2 installation:** verify the offline WebView2 path and a
   clean Windows VM/profile installation without network access.
5. **Installed behavior:** exercise the installed (qualification-channel) Full
   Review and Resume, Results, review persistence and the native Save As dialog
   for both PDF variants.
6. **Installed negative probes:** confirm an alternate `--ocr-model-dir` remains
   refused through the installed engine, and that a native-only installed build
   remains unauthorized even with a full model directory/override.
7. **Provenance and release:** installer SHA-256 → annotated commit/tag
   traceability; Defender scan; no rebuild of an immutable historical release;
   no production data (`%LOCALAPPDATA%\Teikningayfirferd`, DEMO21, paused run)
   is touched.

## 11. Final Git and working-tree state

- HEAD remains `7f64903ceacaaf2a60d1386560e34ebd8933b4f7`; tree
  `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94`; branch
  `review/stage3-source-freeze-2026-10-23`.
- No commit, reset, merge, push, tag, NSIS installer build, installation or
  release was performed. No source, test, fixture, model-approval or installed
  production data was changed by this review.
- The working tree still contains the pre-existing Phase 1/1-R/1-S slice
  (20 modified files, 17 untracked implementation/evidence paths) plus this
  report.
- The staged engine remains the unchanged pre-fix Phase 1-R artifact
  (`4FC39…` / tree `5ed96dca…`); it was treated as read-only and was unchanged
  by the bypass reproduction.
- Independent probes and evidence remain under
  `%TEMP%\kilo\installer-phase1s-accept\`, outside the repository.

**Evidence-integrity note:** one hard-linked clone probe initially wrote through
the cloned manifest. The base manifest was detected as changed by SHA-256,
restored from the untouched pre-marker freeze to
`8C06E4E47E96542096DA30828E146EF7B3A5418AE0B94327FABB5939EBE0B85F`, and the full
tree re-verified to `cb9459…` (marker-staged) / `32e5…` (pre-marker). No
repository source, staged artifact or production data was touched; the final
identity in §1 is the re-verified value.

**A — INSTALLER PHASE 1 ACCEPTED — READY FOR LOCAL CHECKPOINT AND PHASE 2**
