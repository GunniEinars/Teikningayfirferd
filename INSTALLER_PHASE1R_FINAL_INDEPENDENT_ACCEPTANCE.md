# INSTALLER PHASE 1-R — FINAL INDEPENDENT ACCEPTANCE

**Review type:** independent, adversarial, read-only acceptance of the Installer
Phase 1-R correction (Windows packaging / PyInstaller / offline OCR security /
frozen runtime validation).

**Date:** 2026-10-27.

**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`

**Reviewed source identity:** HEAD `7f64903ceacaaf2a60d1386560e34ebd8933b4f7`,
tree `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94`, branch
`review/stage3-source-freeze-2026-10-23`. Accepted Core 3B checkpoint
`6addeb3bfb2ba3b9708217e946a308b55bc651e8` is present.

**Reviewed subject:** the uncommitted Installer Phase 1 + Phase 1-R working-tree
slice, the staged qualified engine `desktop/src-tauri/engine` (ignored build
output), the implementer records
`INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md`,
`INSTALLER_PHASE1R_AUTHORIZATION_AND_ISOLATION_CORRECTION.md`,
`INSTALLER_PHASE1_INDEPENDENT_ACCEPTANCE.md`,
`WINDOWS_INSTALLER_QUALIFICATION_PLAN.md` and
`snapshots/installer_phase1/`, `snapshots/installer_phase1r/`.

**Limits of this review:** no source, test, fixture, model-approval or Git
history change; no commit, reset, merge, push or tag; no NSIS installer build or
installation; no read or write of `%LOCALAPPDATA%\Teikningayfirferd` or DEMO21;
no Tauri/WebView2 shell exercise; no real-drawing OCR accuracy claim; no host
firewall or packet capture. All probes used isolated copies under
`%TEMP%\kilo\installer-phase1r-accept\`.

## Verdict summary

**B — NOT ACCEPTED.** The two Phase 1-R corrections are substantially real:

- the runtime no longer authorizes by marker filename;
- an empty, truncated, forged, wrong-digest, wrong-identity, substituted,
  extra-resource or linked payload is refused with an explicit reason;
- native-only freezes from both the default and the OCR-enabled interpreter are
  byte-identical to the recorded native artifacts and contain no OCR runtime,
  model or configuration;
- the independently rebuilt qualified engine performs genuine local CPU OCR
  (`550`, confidence `0.99999`), persists provenance, keeps the result advisory,
  preserves Core 3A/3B, completes V2 offline and renders both PDFs.

One acceptance-blocking gap remains: **the runtime validates the bundled model
directory but does not bind the model directory that is actually loaded.** The
bridge exposes `--ocr-model-dir`; a qualified frozen engine accepts an arbitrary
self-consistent model directory, reports `models_verified=true` /
`available=true`, and executes OCR from it, while the compiled approval record
and the qualification marker validated the untouched bundled directory. This
violates the explicit success condition that only the approved OCR payload is
enabled and the required check that the validated resource paths are the same
resources subsequently loaded by the OCR runtime.

## 1. Verified source, working tree and artifact identity

| Item | Independently observed |
|---|---|
| `git rev-parse HEAD` | `7f64903ceacaaf2a60d1386560e34ebd8933b4f7` (matches) |
| `git rev-parse HEAD^{tree}` | `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94` (matches) |
| Accepted Core 3B checkpoint | `6addeb3bfb2ba3b9708217e946a308b55bc651e8` present |
| Working tree | dirty with exactly the pre-existing Phase 1/1-R slice: 15 modified files and 12 untracked implementation/evidence paths; no unexpected source change |
| Source-tree marker | absent (`bim_review_engine\bim_engine\ocr_models\QUALIFICATION_AUTHORIZED` does not exist) |
| Staged engine | PyInstaller onedir `bim_bridge.exe` + `_internal\` |
| Staged files / bytes | 128 / 303,490,556 |
| Staged tree SHA-256 (project `Get-TreeHash`) | `5ed96dca3758d653384d87dc18b1e5e3d6a39318c087e7ce7a5320bb4c4d86b5` |
| `bim_bridge.exe` SHA-256 | `4FC39ED05E9916D14ADEC0BC9232BEC766BA8DA6DF03B7B92F32F47A43835EB2` |
| Staged marker SHA-256 | `DF085633C5A9A1BB2F2795DC849029DEAC6DF4C09CF49579A4ADD46DC80037D8` |
| Marker schema | `1.1.0`, kind `bim-ocr-qualification-authorization` |

The current staged engine is the snapshot's `authorized_b` artifact; the
snapshot's `authorized_a` differs only in marker metadata (its pre-marker tree
and executable are the same). I reproduced the pre-marker tree independently
(§7) and recomputed every model hash; no artifact was modified.

The staged artifact is built from a **dirty** tree. Its marker records
`source_commit = 7f64903…` (HEAD) and the freeze record honestly says
`source_dirty = true`; it is not a content hash of the build input. This is a
Phase 2 traceability prerequisite, not the acceptance blocker.

## 2. Method and evidence

- Runtime authorization was exercised through the **frozen engine**
  (`bim_bridge.exe`), not just the standalone validator.
- Every F1 probe ran on a hard-linked isolated copy; any modified file was
  deleted and rewritten so the base artifact's hard links were never written
  through.
- Each F1 case ran a full two-page `scan → extract → index → detect` with the
  canonical `--offline-full-review --offline-ocr` profile, plus a separate fully
  native two-revision pair to prove native engineering remained functional.
- A local TCP canary recorded every accepted connection while
  `HTTP(S)_PROXY`/`ALL_PROXY` pointed at it; fake provider credentials were
  present throughout.
- Evidence JSON (not repository content):
  - `%TEMP%\kilo\installer-phase1r-accept\f1-matrix.json`
  - `%TEMP%\kilo\installer-phase1r-accept\f1-path-binding.json`
  - `%TEMP%\kilo\installer-phase1r-accept\f2-negative.json`
  - `%TEMP%\kilo\installer-phase1r-accept\frozen-regression.json`
  - `%TEMP%\kilo\installer-phase1r-accept\offline-isolation.json`
  - `%TEMP%\kilo\installer-phase1r-accept\case-repeat.json`
  - independent engines under `%TEMP%\kilo\installer-phase1r-accept\`.

I reproduced the freeze with the **same spec and PyInstaller flags**
(`--noconfirm --clean --distpath … --workpath … --log-level WARN
desktop\packaging\bim_bridge.spec`, `SOURCE_DATE_EPOCH=1793116611`,
`PYTHONHASHSEED=0`) directly rather than running `-FreezeOnly`, because
`-FreezeOnly` stages over `desktop/src-tauri/engine` and would overwrite the
accepted staged artifact. The post-freeze guards and marker writer were then
executed against the independently built trees. The exact `-FreezeOnly`
staging-overwrite path is therefore **NOT VERIFIED** (see §13).

## 3. F1 — runtime authorization attack matrix

All 14 required refusal cases, the authorized control and one additional
path-binding probe ran on the frozen engine.

| # | Case | OCR availability | Refusal code | Native pair | OCR runs / lines | Provider responses |
|---:|---|---|---|---|---:|---:|
| 1 | Valid approved bundle + marker | `available=true`, `qualification_authorized=true`, `models_verified=true`, CPU | — | 2 pairs / 2 findings | 1 / 1 | 0 |
| 2 | Missing marker | refused | `frozen_build_ocr_not_qualified` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 3 | Empty marker | refused | `ocr_qualification_marker_invalid` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 4 | One-byte marker | refused | `ocr_qualification_marker_invalid` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 5 | Malformed JSON | refused | `ocr_qualification_marker_invalid` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 6 | Forged marker, wrong composite | refused | `ocr_qualification_payload_mismatch` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 7 | Wrong model identity in marker | refused | `ocr_qualification_payload_mismatch` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 8 | Modified model, manifest unchanged | refused | `ocr_qualification_model_mismatch` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 9 | Modified model + rewritten manifest | refused | `ocr_qualification_manifest_unapproved` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 10 | Model + manifest + marker substituted together | refused | `ocr_qualification_payload_mismatch` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 11 | Missing licence | refused | `ocr_qualification_resource_missing` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 12 | Missing notice | refused | `ocr_qualification_resource_missing` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 13 | Additional unapproved `models/extra.onnx` | refused | `ocr_qualification_unexpected_resource` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 14 | `ocr_models` replaced by a junction | refused | `ocr_qualification_path_escape` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 15 | Valid marker/models, wrong staged executable digest (one appended byte) | refused | `ocr_qualification_payload_mismatch` | 2 pairs / 2 findings | 0 / 0 | 0 |
| 16 | Valid repeated initialization and repeated work | stable, `available=true` both times | — | 2 pairs / 2 findings | 1 / 1 after repeats | 0 |
| 17 | **Approved bundled dir, `--ocr-model-dir` → unapproved self-consistent bundle** | **accepted: `available=true`, `models_verified=true`** | **NOT REFUSED (blocker, §5)** | — | 1 / 1 under the unapproved manifest | 0 |

For every refusal the OCR two-page run recorded:

- `ocr_required_pages=2`, `ocr_completed_pages=0`,
  `overall_status=partially_analyzed`;
- an explicit limitation of the form
  `OCR is unavailable: <code>: <message>`;
- `ocr_runs=0`, `ocr_lines=0`, `visual_model_responses=0`;
- no OCR-assisted finding.

The OCR-pair fixture's raster page has no admitted native dimension chains when
OCR is refused (its only complete width chain depends on the OCR value), so the
OCR-pair run truthfully has no `pairs_considered` in that state. Native analysis
was therefore proved on the separate, fully native two-revision pair: **2
admitted pairs / 2 native findings in every one of the 14 refusal cases and in
the control.** No native functionality was lost to a refused OCR authorization.

The valid control produced:

- index coverage `fully_analyzed`, `ocr_required_pages=1`,
  `ocr_completed_pages=1`, 12 annotations (11 native, 1 OCR);
- detect `pairs_admitted=2`, `ocr_observations=1`,
  `ocr_assisted_findings=1`, 2 findings total;
- `ocr_runs=1`, `ocr_lines=1`, `visual_model_responses=0`.

### 3.1 Repeated initialization / duplicate check

| Sequence | OCR runs | OCR lines | Findings |
|---|---:|---:|---:|
| after first `index` | 1 | 1 | 0 |
| after second `index` | 1 | 1 | 0 |
| after first `detect` | 1 | 1 | 2 |
| after second `detect` | 1 | 1 | 2 |

Second `detect`: `findings_inserted=0`, `comparisons_deduplicated=2`,
`duplicate_findings_avoided=2`. Two independent `ocr-status` processes returned
identical authorization/model fields. There is no duplicate OCR work or finding.

## 4. F1 — trust-boundary verification

**Authoritative trust anchor.** The compiled constants in
`bim_engine/ocr_model_approval.py` are authoritative:

- manifest id `ppocrv6-small-onnx-rapidocr-3.10.0`, manifest version `1.0.0`;
- composite `8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179`;
- engine `rapidocr` 3.10.0, runtime `onnxruntime` 1.31.0, provider
  `CPUExecutionProvider`, offline-bundled, CPU-only;
- `det` `PP-OCRv6_small_det`, `090F04AB…1FF94F`, 9,929,594 bytes;
- `rec` `PP-OCRv6_small_rec`, `6F327246…C14884`, 21,234,383 bytes;
- `cls` `ch_ppocr_mobile_v2.0_cls`, `E47ACEDF…D6215C`, 585,532 bytes.

The module performs no file I/O and does not read `ocr_models/manifest.json`,
the marker or the model files. The bundled manifest and the marker are verified
**against** it, not trusted as peers. Editing model + manifest, or model +
manifest + marker together, is refused (§3 cases 9 and 10), which empirically
demonstrates that the editable manifest is not the authority.

**Validated paths vs loaded paths.** Without an override both paths are the same:
`ocr_feature.OCR_QUALIFICATION_MARKER.parent` and
`ocr_engine.OCR_MODEL_DIR` both resolve to
`Path(__file__).resolve().parent / "ocr_models"`. The frozen `ocr-status` doctor
reports `model_dir`/`manifest_path` inside the engine tree and the same three
models that were validated.

**With the bridge's `--ocr-model-dir` override they are not the same.** The
qualification gate still validates the bundled directory, while
`build_ocr_runtime()` constructs `OcrEngine` with `Config.ocr_model_dir` and
`OcrEngine` verifies only the alt directory's own `manifest.json`. There is no
approval/marker check on the supplied directory. This is the confirmed blocker
in §5.

**Anti-tamper limitation (not a Phase 1 blocker).** The compiled SHA-256 record
is not a signature. A marker value is derivable, and an attacker who can replace
the PyInstaller archive/embedded approval module, or who can write the
currentUser install tree, can change or satisfy the anchor. No code signing,
OS ACL or packet-level boundary is introduced. That limitation is documented in
`INSTALLER_PHASE1R_AUTHORIZATION_AND_ISOLATION_CORRECTION.md` and is not treated
here as a Phase 1 failure.

## 5. Confirmed acceptance blocker

### F1-R-B1 — `--ocr-model-dir` bypasses the approved-payload binding in a qualified frozen engine

**Reproduction (staged artifact and independently rebuilt qualified artifact).**

Alternate bundle `alt-good`: the three approved ONNX files plus licence/notice,
but `manifest.json` declares an unapproved identity
(`manifest_id = "unapproved-alt-good"`) and no qualification marker.

```
bim_bridge.exe ocr-status --offline-full-review --ocr-model-dir <alt-good>
  available=true
  qualification_authorized=true
  models_verified=true
  backend_available=true
  manifest_id="unapproved-alt-good"
  composite_model_sha256=F3391E0C894A42820E17701FD65A36F1F440FE31A01E0674399B9F4FE104878B
```

A full OCR run with `--ocr-model-dir <alt-good>` then produced:

```
ocr_runs:  1, status completed, manifest_id "unapproved-alt-good"
ocr_lines: raw_text "550", confidence 0.99999, manifest_id "unapproved-alt-good"
```

Alternate bundle `alt-bogus`: the `det` file replaced by arbitrary non-ONNX
bytes and the alt manifest made self-consistent with those bytes, still no
marker:

```
ocr-status → available=true, qualification_authorized=true,
             models_verified=true, backend_available=true,
             manifest_id="unapproved-alt-bogus"
pipeline index → OCR run attempted; status failed, 0 lines
```

The second case shows the engine verifies the *alt manifest's self-consistency*
and reports `models_verified=true` for bytes the compiled approval record never
approved. The first case shows a real, persisted OCR result under an unapproved
manifest identity. Both were reproduced with `ocr-status` on the **staged**
artifact and with the full pipeline on the independently rebuilt qualified
artifact; the staged artifact's marker and executable were untouched.

**Root cause.** Three facts combine:

1. `ocr_feature.qualification_build_status()` always validates
   `OCR_QUALIFICATION_MARKER.parent` (the bundled directory).
2. `ocr_integration.build_ocr_runtime()` uses `config.ocr_model_dir` if set.
3. `bim_bridge.py` exposes `--ocr-model-dir` on `ocr-status` and `pipeline`;
   `_engine_config()` copies it into `Config.ocr_model_dir`.

`OcrEngine.doctor()` reports the alt manifest as "verified" because it only
compares the alt files to the alt manifest. The qualification result is never
applied to the loaded directory.

**Exposure and non-exposure.** The installed Tauri shell does not forward
`--ocr-model-dir` (searched `desktop/src-tauri/src/*.rs` and `desktop/src/**`;
only `bim_bridge.py` defines it), and a native-only build still refuses OCR even
with a full qualified model directory supplied as the override. The defect is
therefore in the **shipped engine CLI surface of a qualified build**, not in the
normal installed full-review argument path. It nevertheless defeats the stated
Phase 1 success condition that only the approved OCR payload is enabled, and the
required validated-path == loaded-path check.

**Smallest correction.** In a frozen build, treat the bundled qualified directory
as authoritative: if `config.ocr_model_dir` is set and resolves to a different
directory than the qualified marker parent, refuse with a distinct code (for
example `ocr_qualification_model_dir_unapproved`) before constructing
`OcrEngine`/running OCR, record the same coverage limitation as other refusals,
and add frozen negative tests for a same-bytes/different-identity alt bundle and
an unapproved-bytes alt bundle. The alternative — fully qualifying the supplied
directory against the compiled record and an executable-bound marker — is larger
and is not required for the smallest fix. Any fix changes the engine, so it
requires a new freeze, marker and re-verification.

This is the only blocker found. It is not a marker-bypass in a native-only build,
not an external-provider fallback and not a regression in the OCR/Core 3A/3B
engineering results described below.

## 6. F2 — native-only isolation across build environments

Both native-only trees were independently frozen from the same dirty source and
the recorded toolchain, with the spec's OCR branch off.

| Property | Default environment | OCR-enabled environment |
|---|---|---|
| Python | 3.12.10 | 3.12.10 |
| PyInstaller | 6.22.3 | 6.22.3 |
| pyinstaller-hooks-contrib | 2026.8 | 2026.9 |
| `BIM_OCR_PACKAGING` | unset | unset |
| Files / bytes | 78 / 97,469,968 | 79 / 97,601,306 |
| Tree SHA-256 | `1f4edd441d73ccf0031a35eb72a0acd80b0355a289318dbb2253157af779b0f2` | `8d9e3689d842144e865886e02f0fb22fd62277647f3415e5b2ec02c313d1a99c` |
| `bim_bridge.exe` SHA-256 | `D3E58B780DDBAAA69F8B74A3972FA91E71C2CC6E3E79C0F4A575F7A8C332355C` | `97A7AA51BDA488737E18B6C90F9E764FB6F8967B87ABA6FEE240645893A7DD99` |
| `rapidocr` / `onnxruntime` / `cv2` / `PIL` / `pyclipper` | absent | absent |
| `ocr_models`, `*.onnx`, `default_models.yaml` | absent | absent |
| `QUALIFICATION_AUTHORIZED` | absent | absent |
| OpenCV ffmpeg DLL / Pillow `_imaging` | absent | absent |
| `Assert-NativeOnlyFrozenEngine` | pass (`native-only`, 78 files) | pass (`native-only`, 79 files) |

Both tree and executable hashes exactly match the implementer snapshot's
`native_default` and `native_ocr_env` artifacts. The 1-file/131,338-byte
difference is the OCR interpreter's NumPy/openblas payload, not an OCR package.
An independent filesystem scan for every documented forbidden package,
`ocr_models`, `.onnx`, `default_models.yaml`, the marker, the OCR DLLs and
Pillow extensions found **zero hits** in both trees.

### 6.1 Negative runtime checks on both native builds

With `BIM_OCR_EXPERIMENTAL=1` and `BIM_OCR_FUSION=1` plus a full copy of the
approved model directory (including its marker) passed via `--ocr-model-dir`:

| Check | Default env | OCR env |
|---|---|---|
| `ocr-status` plain | `available=false`, `frozen_build_ocr_not_qualified` | same |
| `ocr-status` + env flags | `available=false`, `ocr_feature_enabled=false`, `ocr_fusion_enabled=false` | same |
| `ocr-status` + env flags + model dir | `available=false`, still `frozen_build_ocr_not_qualified` | same |
| Forced two-page OCR run | 0 OCR runs, 0 OCR lines, `partially_analyzed`, explicit limitation | same |
| Native two-revision pair | 2 pairs / 2 findings | 2 pairs / 2 findings |
| Core 3A cross-view | `completed`, 2 view pairs, 2 findings | same |
| V2 offline (`--no-provider`) | `completed`, `provider_requests=0`, `provider_live=false`, 0 model responses | same |

The native-only result is determined by the **build mode**, not by packages that
happen to be installed in the freeze interpreter. Ambient OCR flags cannot
activate it and an explicit model directory does not become an authorization
path.

## 7. Qualified OCR build and genuine frozen inference

An independent OCR freeze was produced from the same source and `.venv-ocr`
toolchain (`BIM_OCR_PACKAGING=1`, `SOURCE_DATE_EPOCH=1793116611`,
`PYTHONHASHSEED=0`), then authorized with the project's own
`Write-OcrQualificationMarker`/`Assert-OcrQualificationMarker` helpers.

| Item | Independently observed |
|---|---|
| Pre-marker freeze files / bytes | 127 / 303,488,564 |
| Pre-marker tree SHA-256 | `b064df0a9d4a322d7efcf92c0803bed1c491b319775c1539bfa1bef11e971d86` |
| `bim_bridge.exe` SHA-256 | `4FC39ED05E9916D14ADEC0BC9232BEC766BA8DA6DF03B7B92F32F47A43835EB2` |
| Marker | schema 1.1.0, kind, manifest id, composite and executable digest all validated against the payload; no source-tree marker |
| Staged files / bytes | 128 / 303,490,540 |
| Staged marker SHA-256 | `6E46AB0E802768CF03E3200049A1D559E655AF9E38D428AB5E8F6DD98FECF176` |
| Packages present | `rapidocr`, `onnxruntime`, `cv2`, `PIL`, `pyclipper`, `yaml`; exactly 3 `.onnx` files; RapidOCR YAML; ONNX Runtime CPU DLLs; OpenCV ffmpeg DLL; Pillow `_imaging` |
| Execution provider | `CPUExecutionProvider` (available providers: `AzureExecutionProvider`, `CPUExecutionProvider`) |
| Provider required | `false` |

The pre-marker tree and executable are **byte-identical** to the recorded
Phase 1-R freeze; only the marker differs (different qualification/build id and
timestamp). The current staged `authorized_b` marker validates against that
payload, and the pre-marker payload itself is independently reproducible; the
snapshot's `authorized_a` marker was recorded but is not present to re-validate.

Genuine frozen OCR on the synthetic scanned `550` fixture:

- `ocr_runs=1`, status `completed`, engine `rapidocr` 3.10.0,
  manifest `ppocrv6-small-onnx-rapidocr-3.10.0`;
- `ocr_lines.raw_text = "550"`, confidence `0.99999`,
  model id `PP-OCRv6_small_det+PP-OCRv6_small_rec+ch_ppocr_mobile_v2.0_cls`,
  model composite digest `8300A3F6…D179`, `span_source=local_ocr`;
- 12 dimension annotations: 11 native, 1 OCR. The OCR annotation is
  `evidence_origin=ocr`, `engineering_level=C`,
  `engineering_admission=geometry_corroborated`,
  `comparison_admission=admitted_to_existing_v1_type_level_comparison`,
  `comparison_context_origin=native`, with `component_provenance` showing the
  dimension value as OCR and every other component (mark, class note, footprint,
  leader, terminations, scale, unit declaration, comparison context) native;
- the OCR finding is `severity=inquiry`, `review_status=unreviewed`, producer
  `v1_ocr_assisted`, pipeline `v1_ocr_assisted`, class
  `ocr_geometry_corroborated`, authority
  `advisory_type_level_type_comparison` — advisory, not a confirmed defect or a
  confirmed native text reading;
- the second finding is `v1_native` (depth) and remains advisory type-level.

Repeated processing: still 1 OCR run / 1 line; second `detect` inserted 0
findings, deduplicated 2 comparisons and avoided 2 duplicate findings; the
finding count stayed 2.

Both report builders: detailed **6 pages / 172,260 bytes** containing `550`,
`500` and OCR wording; management **5 pages / 144,678 bytes** containing OCR
wording (numeric values are not printed in the management body by design).

## 8. Frozen Core 3A / Core 3B regression

| Case | Result |
|---|---|
| Core 3A cross-view fixture | `cross_view_status=completed`, 2 view pairs admitted, 2 advisory findings |
| Core 3B changed revision (500 vs 550) | `completed`, 2 pairs admitted, 2 different comparisons, 2 `revision_dimension_change` findings, 0 OCR observations |
| Core 3B equal revision (500 vs 500) | `completed`, 2 pairs admitted, 2 equal comparisons, 0 different comparisons, 0 findings |

Revision chronology is not invented and the changed-value finding remains an
advisory, type-level revision change rather than a design-defect claim. The
accepted Core 3A/3B semantics are intact on the independently built qualified
artifact and on both native-only artifacts.

## 9. V2 offline and duplicate behaviour

On the frozen qualified engine, `v2-dev-run --no-provider` on an isolated
synthetic root:

- `execution_status=completed`, `engineering_complete=false` (truthful: open
  mandatory questions), `provider_requests=0`, `provider_live=false`,
  `live_requests=0`, `provider_uncertain=0`;
- `visual_model_responses=0`; 2 V1 findings preserved; V2 opened questions and
  inserted V2 comparison records without materializing duplicate findings (the
  OCR run ended with 2 V1 + 1 V2 comparison; the Core 3B run with 2 V1 + 2 V2);
- a second V2 run on the OCR run reused the completed work, kept
  `visual_findings=2` and did not grow `visual_comparisons` (3 before and after;
  `reused_results=5` on the second run).

On the native-only builds, V2 also completed offline with
`provider_requests=0`, `provider_live=false` and `visual_model_responses=0`.

## 10. Offline isolation evidence

All runs used a clean environment (`PATH=C:\Windows\System32;C:\Windows`, no
`PYTHONPATH`/`PYTHONHOME`/`BIM_ENGINE_DIR`/`BIM_PYTHON`), fake provider
credentials, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `PIP_NO_INDEX=1`, and
proxy variables pointing at a local TCP canary.

| Scenario | Canary connections | Provider evidence |
|---|---:|---|
| OCR status + real OCR index/detect | 0 | `visual_model_responses=0` |
| Core 3A + Core 3B | 0 | no provider rows |
| V2 `--no-provider` with synthetic legacy consent (`consent_version=0.9.0`) present | 0 | `provider_requests=0`, `provider_live=false`, `live_requests=0`, 0 model responses |
| Detailed + management PDF | 0 | 0 |
| OCR initialization failure (missing pinned model) | 0 | 0; explicit `ocr_qualification_model_missing`, partial coverage, no fallback |

No model download occurred; the manifest declares
`runtime_downloads_allowed=false`/`offline_only=true`, the loaded models are the
local files with the approved hashes, and the OCR provenance names the local
engine/model/manifest. The marker only gates local OCR; it does not add a
provider or consent path (`provider_required=false`; the full-review profile has
no provider).

**Instrumentation limitation:** a zero-connection proxy canary plus zero
provider rows and blocked-socket source suites is not a host-wide packet-level
network prohibition. No host firewall or capture was available. The claim is
precisely "no observed connection attempt/download/provider request in these
runs", not "the host cannot reach the Internet".

Live-consent enforcement itself was not exercised: the synthetic legacy consent
was inert on the `--no-provider` path. No real credential or external AI call
was made.

## 11. Toolchain, marker and reproducibility

| Item | Observed |
|---|---|
| Python (both environments) | 3.12.10 |
| PyInstaller (both) | 6.22.3 |
| pyinstaller-hooks-contrib | 2026.8 default / 2026.9 OCR |
| OCR pins (`.venv-ocr`) | rapidocr 3.10.0, onnxruntime 1.31.0, opencv-python-headless 5.0.0.93, Pillow 13.0.0, numpy 2.5.4 |
| `requirements.txt` SHA-256 | `4EEA3D16F4F2299811F06060CD821F7BF214B5D2CAD6DA50BCE3E9FC875C304D` |
| `requirements-ocr.txt` SHA-256 | `D747E24CA6B04301E201AB92EEA7FDFE7D91166C53BEA628DDB23164D839E381` |
| Source model manifest SHA-256 | `8C06E4E47E96542096DA30828E146EF7B3A5418AE0B94327FABB5939EBE0B85F` |
| Model digests | all three match manifest, compiled approval and files |
| Licence / notice | `LICENSE-APACHE-2.0.txt` 11,422 bytes; `MODEL_LICENSES.md` 8,398 bytes |
| Marker schema | 1.1.0 with executable digest binding |
| Same-toolchain reproducibility | native default, native OCR env and pre-marker qualified trees/executables all reproduce exactly |

`Assert-FreezeToolchain` is enforced before the freeze. I exercised it by
running `build_release.ps1 -ValidateOnly`:

- `-Channel release -QualificationOcr` **refused** with the explicit
  "only valid with -Channel qualification" error (exit 1);
- `-Channel qualification -QualificationOcr` with the OCR environment active
  **accepted**, recording `qualification_ocr=true`, `channel=qualification`,
  Python 3.12.10 / PyInstaller 6.22.3 / hooks 2026.9 (exit 0).

Packaging guards (`ocr_packaging.tests.ps1`, `toolchain.tests.ps1`,
`workspace_paths.tests.ps1`, `release_publish.tests.ps1`,
`qualification.tests.ps1`) all passed, including marker 1.1.0/executable
binding, empty/forged marker refusal, native-only fixture refusal of an OCR
payload and exact toolchain acceptance/refusal.

Recorded low-severity discrepancies/limitations (not the acceptance blocker):

- `ocr_models/manifest.json` labels the model distribution as RapidOCR
  ModelScope release **v3.9.2**, while the pinned RapidOCR 3.10.0
  `default_models.yaml` points at **v3.10.0** for the same SHA-256 values. Model
  identity and Apache-2.0 evidence are unaffected; the release label is
  inconsistent.
- PyInstaller does not bundle RapidOCR/ONNX Runtime distribution metadata, so
  the runtime's `importlib.metadata.version()` check is best-effort and
  effectively absent for `rapidocr`; the exact version is enforced at build time
  by the spec against `requirements-ocr.txt`, not re-proved at runtime.
- `requirements.txt` uses open ranges for the native dependencies; the
  reproducible result is same-toolchain/same-environment, not a cross-environment
  byte-identity claim.
- The marker validator treats `manifest_version` as optional; all writers emit
  it and the manifest must still match the approved record, so this is a minor
  schema-strictness gap, not a bypass.

## 12. Regression testing performed

- `python -m pytest tests\test_installer_phase1r_qualification.py
  tests\test_installer_phase1_ocr_packaging.py -q` → **31 passed**.
- `.venv-ocr\Scripts\python.exe -m pytest
  tests\test_installer_phase1_frozen_ocr.py -q` against the independently built
  qualified engine (`BIM_FROZEN_ENGINE`) → **7 passed, 1 skipped** (the
  native-only-only test is skipped by design on a qualified engine).
- The five PowerShell packaging/guard suites above → all passed.
- Full Python suite (implementer-reported 2438/16 skipped) was **not** repeated;
  this review used the focused Phase 1-R, frozen acceptance and packaging
  suites, plus independent frozen probes.
- Dynamic source-tree marker authorization was not exercised (creating a marker
  in the source tree would modify approval state and is forbidden by this
  review); the spec's refusal of a source marker and the absent source marker
  were verified statically.

## 13. PASS / FAIL / NOT VERIFIED matrix

| # | Criterion | Result |
|---:|---|---|
| 1 | Source HEAD/tree match the stated baseline | PASS |
| 2 | Working tree contains only the pre-existing Phase 1/1-R slice | PASS |
| 3 | Staged artifact identity and hashes match the recorded snapshot | PASS |
| 4 | Marker is not accepted by filename alone (empty/one-byte/malformed) | PASS |
| 5 | Marker schema, composite, per-model identity/digest/size are enforced | PASS |
| 6 | Wrong executable digest is refused | PASS |
| 7 | Model modified without manifest update is refused | PASS |
| 8 | Model + manifest rewritten together is refused | PASS |
| 9 | Model + manifest + marker substituted together is refused | PASS |
| 10 | Missing licence/notice is refused | PASS |
| 11 | Extra model resource is refused | PASS |
| 12 | Symlink/junction escape is refused | PASS |
| 13 | Every refusal keeps native analysis functional and records a limitation | PASS (2/2 native pairs in all 14 cases) |
| 14 | Every refusal produces no OCR finding/run and no provider fallback | PASS |
| 15 | Valid repeated initialization and repeated work are stable | PASS |
| 16 | Compiled approval record is independent of the editable manifest/marker | PASS |
| 17 | Authoritative model identities/digests are the compiled values | PASS |
| 18 | Validated path == loaded path for the default qualified bundle | PASS |
| 19 | Validated path == loaded path for a caller-supplied model directory | **FAIL (blocker)** |
| 20 | Native-only freeze from the default environment | PASS |
| 21 | Native-only freeze from the OCR-enabled environment | PASS |
| 22 | Native artifacts contain no OCR runtime/model/config/marker | PASS (0 hits; guard passes) |
| 23 | Native artifacts refuse OCR with env flags and an explicit model dir | PASS |
| 24 | Native artifacts still perform native Core 3A/3B/V2 engineering | PASS |
| 25 | Qualified OCR freeze is internally reproducible | PASS (pre-marker tree/exe exact) |
| 26 | Qualified build contains pinned authorised dependencies/models | PASS |
| 27 | Genuine local CPU OCR and provenance persistence | PASS (`550`, 0.99999) |
| 28 | OCR evidence remains advisory unless corroborated | PASS (level C, advisory only) |
| 29 | Frozen Core 3A regression | PASS |
| 30 | Frozen Core 3B changed/equal regression | PASS |
| 31 | V2 offline with zero provider requests | PASS |
| 32 | Management + detailed PDFs | PASS |
| 33 | No duplicate findings from repeat processing | PASS |
| 34 | Offline canary/provider isolation in the exercised paths | PASS with instrumentation limitation |
| 35 | OCR init failure has no cloud fallback | PASS |
| 36 | Exact Python/PyInstaller/hooks and OCR pins | PASS |
| 37 | Release channel cannot carry `-QualificationOcr` | PASS |
| 38 | Toolchain assertion accepts/refuses the exact versions | PASS |
| 39 | Marker schema 1.1.0 and build-time marker/payload validation | PASS |
| 40 | Runtime verifies the actual `rapidocr` package version | NOT VERIFIED (metadata absent; build-time pin authoritative) |
| 41 | Dynamic source-tree marker authorization | NOT VERIFIED (static refusal only) |
| 42 | Exact `-FreezeOnly` staging-overwrite path | NOT VERIFIED (direct spec freeze + guard/marker helpers used instead, to preserve the staged artifact) |
| 43 | Cross-environment byte identity of native builds | NOT VERIFIED / not claimed (same-environment only) |
| 44 | Tauri release installer / installed frozen GUI | NOT VERIFIED (Phase 2) |
| 45 | Clean Windows VM/profile install/uninstall | NOT VERIFIED (Phase 2) |
| 46 | Installed OCR resource resolution and Full Review | NOT VERIFIED (Phase 2) |
| 47 | Native Save As dialog | NOT VERIFIED (Phase 2) |
| 48 | Offline WebView2 installation | NOT VERIFIED (Phase 2) |
| 49 | Real-drawing OCR accuracy | NOT VERIFIED (synthetic fixtures only) |
| 50 | OS signing / ACL / host firewall anti-tamper | NOT VERIFIED (documented limitation) |

## 14. Confirmed blockers and other defects

### Blocker

1. **F1-R-B1 — unapproved model directory can be loaded in a qualified build**
   (`--ocr-model-dir`). The compiled approval record and marker validate the
   bundled directory; the OCR engine then loads the caller-supplied directory
   and verifies it only against its own editable manifest. A same-bytes/different
   identity bundle produced real persisted OCR; an arbitrary-bytes bundle was
   reported `models_verified=true` and an inference attempt was made. The
   installed shell does not pass the flag, and native-only builds remain
   refused, but the shipped engine CLI defeats the "only the approved payload"
   condition.

### Other confirmed defects / limitations (not blockers under this review)

- No strong anti-tamper: the compiled record is not a signature; a user-writable
  currentUser install or a modified embedded archive can change the anchor.
- `rapidocr` distribution metadata is not bundled, so the runtime version check
  is effectively build-time only.
- Model release label v3.9.2 vs v3.10.0 (documentation/provenance label).
- `requirements.txt` native ranges mean cross-environment reproducibility is not
  claimed.
- Marker `manifest_version` is optional in the validator.
- The staged artifact was built from a dirty tree; the marker records HEAD, not
  a source tree hash.
- The exact `-FreezeOnly` staging path and dynamic source-marker refusal were not
  executed in this review.

## 15. Smallest Phase 2 handoff (only after re-acceptance)

Phase 2 must **not** begin from this state. The smallest next slice is the
bounded binding correction in §5, followed by a new independent acceptance.

1. **Fix + test:** refuse a non-qualified `Config.ocr_model_dir` in frozen
   builds (or qualify that directory fully against the compiled record), at both
   `ocr-status` and `build_ocr_runtime`, with a distinct reason and the same
   coverage limitation. Add frozen tests for the same-bytes/different-identity
   and arbitrary-bytes alt bundles, and keep a positive default-directory test.
2. **Local checkpoint:** commit the accepted Phase 1/1-R implementation plus the
   correction on the existing branch (no push); record commit and source tree
   hashes. Do not use the dirty-tree marker as release provenance.
3. **Re-freeze:** from the clean commit with the pinned toolchain
   (Python 3.12.10, PyInstaller 6.22.3, hooks 2026.9, `.venv-ocr`) and
   `-Channel qualification`; use `-FreezeOnly`/the qualification build, write the
   1.1.0 marker, and record pre-marker tree, staged tree, executable and marker
   hashes.
4. **Re-run the gates:** the full F1 matrix including the alt-directory cases,
   both native-only builds, genuine OCR/Core 3A/3B/V2/PDF/offline checks, and
   the packaging guards. No Phase 2 installer work before that passes.
5. **Phase 2 Tauri qualification (after re-acceptance):** build the
   `qualification` channel in `dist\qualification\<id>` (never a release) with
   the qualified engine as the existing `resources: engine/` resource; verify
   packaged engine/model/marker paths, offline startup and installed Full
   Review, Results, review persistence, Resume and the actual native Save As
   for both PDFs.
6. **Clean-machine / network:** test an isolated Windows VM/profile with
   WebView2 absent/present as required, no network (host firewall or capture if
   available), and prove zero external AI requests. Do not touch
   `%LOCALAPPDATA%\Teikningayfirferd`, DEMO21 or the paused historical run.
7. **Provenance:** installer SHA-256 → annotated commit/tag traceability,
   Defender scan, and a different installer version; no immutable release is
   rebuilt in place.

No NSIS installer, installation or release was built, signed, installed or
published by this review.

## 16. Final Git and working-tree state

- HEAD remains `7f64903ceacaaf2a60d1386560e34ebd8933b4f7`; tree
  `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94`; branch
  `review/stage3-source-freeze-2026-10-23`.
- No commit, reset, merge, push, tag, installer build, installation or release
  was performed. No source, test, fixture or model-approval file was changed by
  this review. No installed production data was read or written.
- The working tree still contains the pre-existing Phase 1/1-R slice (15
  modified files, 12 untracked implementation/evidence paths) plus this new
  report `INSTALLER_PHASE1R_FINAL_INDEPENDENT_ACCEPTANCE.md`.
- The staged engine `desktop/src-tauri/engine/` is unchanged ignored build
  output: tree `5ed96dca…`, executable `4FC39ED0…`, marker `DF085633…`.
- Independent rebuilds and probes remain under
  `%TEMP%\kilo\installer-phase1r-accept\`; they are outside the repository.

**B — INSTALLER PHASE 1 NOT ACCEPTED — A QUALIFIED FROZEN ENGINE CAN LOAD AN UNAPPROVED MODEL DIRECTORY VIA `--ocr-model-dir` WHILE THE COMPILED APPROVAL RECORD VALIDATES ONLY THE BUNDLED DIRECTORY**
