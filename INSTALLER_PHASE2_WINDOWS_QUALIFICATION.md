# INSTALLER PHASE 2 — WINDOWS QUALIFICATION RECORD

**Date:** 2026-10-27
**Scope:** Accepted Installer Phase 1 source checkpoint, clean release-channel OCR
re-freeze/re-stage, Tauri 0.8.0 installer build, and offline engine/PDF
qualification. This is a build record, not an independent review or a release
certification.

**Verdict:** **B — WINDOWS INSTALLER QUALIFICATION BLOCKED — NO DISPOSABLE
WINDOWS VM/PROFILE FOR INSTALLATION AND INSTALLED-GUI QUALIFICATION**
(see §13–§14). The release-channel installer was built and its engine payload
was verified, but installation, installed-GUI operation and native Save As were
not executed on an isolated Windows target and are **NOT VERIFIED**.

---

## 1. Local Phase 1 checkpoint identity

The repository was verified at the expected pre-checkpoint state:

| Item | Value |
|---|---|
| Expected baseline HEAD | `7f64903ceacaaf2a60d1386560e34ebd8933b4f7` |
| Expected baseline tree | `ed6b6bbb56ccd670f899b210cdfac8dbc9c16a94` |
| Working tree before checkpoint | Accepted Phase 1/1-R/1-S slice: 20 modified, 18 untracked paths (source, tests, documentation, synthetic JSON evidence) |
| **Phase 1 checkpoint commit** | `813be4fc40d1f104b2eb2c9f22f126c6fed0caca` |
| **Phase 1 checkpoint tree** | `9e7a8da32799169c51e7cef9639a4dac9623c0aa` |
| Commit message | `Installer: checkpoint accepted Phase 1/1-R/1-S OCR qualification source` |
| Post-commit working tree | Clean |

The checkpoint preserves the accepted Phase 1, 1-R and 1-S source and test
changes, the authoritative documentation, and the synthetic qualification
snapshots. It excludes generated builds (`desktop/src-tauri/engine`,
`dist/`, PyInstaller work/output), runtime databases, credentials, temporary
models and logs. No generated binary or production data was committed.

The accepted Phase 1-S evidence remains available under
`snapshots/installer_phase1/`, `snapshots/installer_phase1r/` and
`snapshots/installer_phase1s/`.

## 2. Clean-build source provenance

A second local commit adds the bounded release-channel OCR authority required
for a release installer. It changes packaging policy and marker validation; it
does not change the OCR models, comparator, evidence policy or schema.

| Item | Value |
|---|---|
| **Build source commit** | `8b08898530b4cbe1b8cf90ffe0606fa23105471c` |
| **Build source tree** | `a02035317b657d4e8d01d0a69bb69b6f53b4a0e8` |
| Commit message | `Installer: add explicit release-channel OCR packaging authority` |
| `source_dirty` at build | `false` |
| `source_canonical` | `true` |
| `source_real_root` | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Packaging workflow version | `1.4.0` |
| Build time (manifest) | `2026-10-27T23:44:40.8471567Z` |
| Push / merge / tag | None |

The release build gate checked the committed tree before building. The
documentation in this record is a successor commit after the build; it does not
change the artifact identity recorded below.

## 3. Release-channel compatibility and bounded changes

The prior Phase 1 implementation deliberately refused `-QualificationOcr`
outside `-Channel qualification`. That guard was preserved.

The smallest supported extension is a **distinct release switch**:

- `build_release.ps1 -ReleaseOcr` is valid only with `-Channel release` and
  `-Mode installed`.
- `-QualificationOcr` and `-ReleaseOcr` are mutually exclusive.
- A release build without `-ReleaseOcr` remains native-only.
- A qualification build with `-QualificationOcr` remains the development
  qualification path.
- Both switches use the same pinned OCR runtime/model collection, the same
  compiled approval record, the same executable binding and the same staged
  tree verification.
- The marker records `-ReleaseOcr` for a release build and
  `-QualificationOcr` for a development qualification build.
- The runtime accepts exactly those two explicit switches. The build-time
  marker guard refuses a marker relabelled from one authority to the other.
- The compiled model-approval record remains the payload trust anchor. The
  approved model identities, runtime identities and composite digest were not
  altered to make the build pass; only the accepted explicit build-switch set
  was extended.

Focused guards added:

- `desktop/packaging/ocr_packaging.tests.ps1` Scenario F: release and
  qualification markers are distinct; a release marker is refused for
  qualification, a relabelled marker is refused, and a development marker is
  refused for release.
- `desktop/packaging/qualification.tests.ps1` Scenario F4b: qualification OCR
  authority is refused for release; release OCR authority is refused for the
  qualification channel and for portable mode; the two authorities are refused
  together.
- `bim_review_engine/tests/test_installer_phase1r_qualification.py`:
  `test_release_ocr_build_switch_is_accepted`.
- Existing marker, model, executable-binding, path-escape and tree checks were
  run unchanged.

No new release script, parallel packaging pipeline or release-channel bypass
was created. Release environment scrubbing and native-only isolation remain.

## 4. New frozen engine artifact identity

The previous staged engine was the known pre-fix Phase 1-R artifact. It was
replaced, not preserved.

| Item | Value |
|---|---|
| Pre-marker frozen tree (reproducibility check) | `def72c0c2e4a8bb1d570ac5f9d7edfe7448f8d28624953b28d7a556eb6d69448` |
| Pre-marker files / bytes | 127 / 303,494,248 |
| **Marker-staged engine tree** | `ee14578f494e5c769cdea97215037a08e9674956c7a74a4af3eefe6c7d793c28` |
| Marker-staged files / bytes | 128 / 303,496,171 |
| **`bim_bridge.exe` SHA-256** | `42553BA91116973F3126EE6D79A26E8E9A090D331D294E81D434DCE8A00DC231` |
| `bim_bridge.exe` bytes | 11,254,514 |
| **Marker SHA-256** | `5C751DCE062F81EB857FA4A182D7C96B1261D88F5CF86FEEB844B27371FD6D9C` |
| Marker bytes | 1,923 |
| Marker schema / kind | `1.1.0` / `bim-ocr-qualification-authorization` |
| Marker build switch | `-ReleaseOcr` |
| Marker `source_commit` | `8b08898530b4cbe1b8cf90ffe0606fa23105471c` |
| Marker `engine_executable_sha256` | `42553BA9…DC231` (matches the staged executable) |
| OCR manifest id / version | `ppocrv6-small-onnx-rapidocr-3.10.0` / `1.0.0` |
| Composite model digest | `8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179` |
| OCR engine / runtime / provider | RapidOCR `3.10.0` / ONNX Runtime `1.31.0` / `CPUExecutionProvider` |
| Pillow extension / OpenCV FFmpeg present | true / true |

The pre-marker tree hash was reproduced by removing the marker from the final
staged tree and recomputing the build's tree-hash algorithm. The executable
SHA-256 was identical across the freeze-only stage and the full release build.

Bundled model identities (unchanged from accepted Phase 1-S):

| Key | File | SHA-256 | Bytes |
|---|---|---|---|
| det | `models/PP-OCRv6_det_small.onnx` | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` | 9,929,594 |
| rec | `models/PP-OCRv6_rec_small.onnx` | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` | 21,234,383 |
| cls | `models/ch_ppocr_mobile_v2.0_cls_mobile.onnx` | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` | 585,532 |

Bundled runtime binaries were hash-verified in the build manifest
(`onnxruntime.dll`, `onnxruntime_providers_shared.dll`,
`onnxruntime_pybind11_state.pyd`, `cv2.pyd`).

## 5. Confirmed replacement of the old staged engine

| Engine | Tree | Files / bytes | Executable | Marker |
|---|---|---|---|---|
| Old staged pre-fix Phase 1-R engine | `5ed96dca3758d653384d87dc18b1e5e3d6a39318c087e7ce7a5320bb4c4d86b5` | 128 / 303,490,556 | `4FC39ED05E9916D14ADEC0BC9232BEC766BA8DA6DF03B7B92F32F47A43835EB2` | `DF085633C5A9A1BB2F2795DC849029DEAC6DF4C09CF49579A4ADD46DC80037D8` |
| New staged release-qualified engine | `ee14578f494e5c769cdea97215037a08e9674956c7a74a4af3eefe6c7d793c28` | 128 / 303,496,171 | `42553BA91116973F3126EE6D79A26E8E9A090D331D294E81D434DCE8A00DC231` | `5C751DCE062F81EB857FA4A182D7C96B1261D88F5CF86FEEB844B27371FD6D9C` |

The staging step removes the entire previous `desktop/src-tauri/engine`
directory before copying the fresh frozen tree. No old `bim_bridge.exe` or old
OCR marker remains. The new marker is bound to the new executable, and the
manifest/tree hash covers all 128 staged files.

## 6. Tauri packaging integration

| Item | Value |
|---|---|
| Release config | `desktop/src-tauri/tauri.installer.conf.json` (`features: ["installed"]`) |
| Tauri version | `2.12.2` / CLI `2.9.6` |
| Runtime | `x86_64-pc-windows-gnu`, Rust `1.97.1` |
| WebView2 mode | `offlineInstaller`, `/silent` |
| NSIS | `v3.11`, `lzma`, current-user install, Icelandic |
| Main executable SHA-256 | `D1D4AC83E050C8353A830165F2B18E1873BB4FC03F7B2DA021460434801F9666` |
| Engine resource | `engine/` → `engine/` |
| NSIS engine `File` directives | 128 — exactly the 128 staged engine paths |
| Marker in NSIS payload | `engine\_internal\bim_engine\ocr_models\QUALIFICATION_AUTHORIZED` |
| OCR models in NSIS payload | `engine\_internal\bim_engine\ocr_models\manifest.json` and all three model files |
| Install layout | `$INSTDIR\Teikningayfirferd.exe` + `$INSTDIR\engine\bim_bridge.exe` |
| Installer artifact | `dist/phase6c/release/Teikningayfirferd-Setup-0.8.0-x64.exe` |
| Installer bytes / SHA-256 | 337,977,710 / `EADFA9C0C1C38302232F5BF44F949529E13E35AB7744CA3F0E0427077E73B5D3` |
| Build manifest | `dist/phase6c/release/build-manifest-0.8.0.json` |
| Build manifest SHA-256 | `8844CA64461580123541DCF64C1EFF8DAC86EA1AB18D787B564F266A28DC81A1` |
| Authenticode | **Not signed** (internal-test artifact only) |

The Tauri build workspace at
`C:\Users\goe\Build\bim-target\...\release\engine` retained 25 stale files from
an earlier native build (for example `numpy-2.5.2.dist-info` and
`charset_normalizer` mypyc files). The NSIS directives were compared against the
staged engine and contained none of those stale files: the installer payload is
the 128-file qualified tree, not the stale workspace copy.

The Rust bridge resolves `<application directory>\engine\bim_bridge.exe` before
any development interpreter, and the frozen executable is launched directly
with no `-X utf8` or bridge-script argument. The NSIS install layout places the
engine exactly at that path. This was verified statically and with the frozen
engine; a launched installed application was not available for runtime path
verification (§8 and §12).

## 7. Offline isolation

The engine-level end-to-end probe used the final staged release-qualified
engine with:

- a synthetic `DEEPSEEK_API_KEY` sentinel value (not a real credential);
- `HTTP_PROXY`, `HTTPS_PROXY` and `ALL_PROXY` pointing at a local canary
  listener;
- `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `PIP_NO_INDEX=1`;
- a stripped `PATH` without developer Python;
- no ambient `BIM_*` variables.

Observed for the full offline workflow (`scan`, `extract`, `index`, `detect`,
`visual`, V2 `--no-provider`, both reports):

| Check | Result |
|---|---|
| Canary TCP connections | **0** |
| V2 provider requests / live requests / uncertain | 0 / 0 / 0 |
| `visual_model_responses` rows | 0 |
| Real local OCR inference | **yes** — `550` recovered, one `ocr_runs` row, one `ocr_lines` row |
| OCR model download | none; all models were bundled and hash-verified |
| Provider fallback after OCR refusal | none (frozen test matrix) |
| Native V1 comparison with provider absent | completed |
| Ordinary engineering review requiring internet | no |

The release UI still contains the explicit DeepSeek key/connection controls and
the installed release can select live V2 when a valid recorded content-bound
live consent exists. That is a **distribution boundary**, not a hidden
fallback: the tested offline flow carried no valid live consent and made no
external request. The live-V2 consent path was not exercised with a real
provider and is recorded as an open pre-distribution item (§13). No real
provider credential was used.

ONNX Runtime reports both `AzureExecutionProvider` and `CPUExecutionProvider`
as compiled providers in this build. The selected execution provider is
`CPUExecutionProvider`; the local OCR probe made no network connection. The
provider list is recorded here so that the presence of the optional Azure
provider is not mistaken for cloud inference.

## 8. Installed GUI test matrix

No disposable Windows VM or isolated Windows user profile is available in this
environment. The installed release application and its production data at
`%LOCALAPPDATA%\Teikningayfirferd` were not launched, modified, migrated or
installed over. The installer was not installed on the developer workstation.

| # | Required GUI operation | Result |
|---|---|---|
| 1 | Launch the frozen Tauri application | **NOT VERIFIED** |
| 2 | Create a new synthetic project | **NOT VERIFIED** |
| 3 | Import vector and scanned PDFs | **NOT VERIFIED** |
| 4 | Execute Full Offline Review | **NOT VERIFIED** (engine-level equivalent PASS) |
| 5 | Verify native comparison findings | **PASS at engine level; GUI NOT VERIFIED** |
| 6 | Verify genuine local OCR and advisory authority | **PASS at engine level; GUI NOT VERIFIED** |
| 7 | Verify Core 3A and Core 3B results | **PASS at frozen-engine level; GUI NOT VERIFIED** |
| 8 | Display Results and engineering limitations | **NOT VERIFIED** (engine/PDF projection PASS) |
| 9 | Open drawings and inspect evidence attribution | **NOT VERIFIED** |
| 10 | Accept a finding and add a review note | **NOT VERIFIED** |
| 11 | Close and restart the application | **NOT VERIFIED** |
| 12 | Confirm persistent project and review data | **NOT VERIFIED** (engine persistence across processes PASS) |
| 13 | Resume an interrupted compatible run | **NOT VERIFIED** |
| 14 | Test incompatible resume refusal | **NOT VERIFIED** |
| 15 | Export management PDF through native Save As | **NOT VERIFIED** |
| 16 | Export detailed PDF through native Save As | **NOT VERIFIED** |
| 17 | Render and inspect the saved reports | **PASS for engine-generated PDFs; native Save As NOT VERIFIED** |
| 18 | Modify a source PDF and verify currentness | **NOT VERIFIED** in the GUI |
| 19 | Repeat processing and confirm no duplicate findings | **PASS at engine level; GUI NOT VERIFIED** |
| 20 | Verify zero external inference attempts in the tested offline flow | **PASS at engine level; GUI NOT VERIFIED** |

## 9. Actual OCR and engineering findings

The final staged engine was exercised on the synthetic tagged-column fixture
(native 500 mm vs raster-recovered 550 mm):

- OCR region required/completed: 1/1; unread: 0.
- OCR text recovered: `550`; OCR confidence was not used to establish
  authority.
- Coverage: `ocr_engineering_evidence.annotations_total = 1`,
  `geometry_corroborated = 1`, `comparison_admitted = 1`.
- V1 `native_dimension_comparison`: `status=completed`, version `1.8.0`,
  `pairs_admitted=2`, `findings_inserted=2`, `ocr_assisted_comparisons=1`,
  `ocr_assisted_findings=1`, `engineering_complete=true`.
- The OCR-assisted finding is advisory, with
  `evidence_authority=ocr_corroborated_candidate` and an explicit
  `comparison_basis` of native geometry/scale corroboration; it is not a
  confirmed defect.
- Repeated `detect` on the same source: `findings_inserted=0`,
  `duplicate_findings_avoided=2`, `comparisons_deduplicated=2`; stored findings
  remained 2.
- Core 3A and Core 3B frozen tests passed; both survived an OCR refusal and
  preserved native analysis.
- Offline V2: `execution_status=completed`, `engineering_complete=false` with
  truthful open mandatory questions, `provider_requests=0`,
  `provider_live=false`, `live_requests=0`, `provider_uncertain=0`, and zero
  `visual_model_responses` rows.

The full frozen matrix against the final engine: **20 passed, 2 skipped**
(the skips are native-only-engine probes that require a native build).

## 10. Native PDF exports

Both engine report builders produced non-empty PDFs from the same persisted
run:

| Report | Path in the isolated probe | Pages | Bytes |
|---|---|---|---|
| Management | `C:\Users\goe\AppData\Local\Temp\phase2-probe-gexwikin\management.pdf` | 5 | 148,260 |
| Detailed | `C:\Users\goe\AppData\Local\Temp\phase2-probe-gexwikin\detailed.pdf` | 8 | 211,021 |

Rendered pages were visually inspected. They show the Icelandic review
disclaimer, execution status, input-occurrence accountability, engineering
coverage, comparison totals, OCR advisory wording, and the 500 mm → 550 mm
comparison with evidence attribution. The detailed report renders the OCR
advisory authority and the deterministic V1 comparison basis without clipping.

**Native Save As** (the Tauri dialog) was not exercised; the files were written
by the engine's `review-report` command in an isolated temporary data root.
The PDFs are **not** installed-application exports.

## 11. Installer artifact and install/uninstall evidence

| Item | Result |
|---|---|
| Candidate installer built | **yes** — `Teikningayfirferd-Setup-0.8.0-x64.exe` |
| Installer SHA-256 | `EADFA9C0C1C38302232F5BF44F949529E13E35AB7744CA3F0E0427077E73B5D3` |
| Installer bytes | 337,977,710 |
| Version metadata | FileVersion `0.8.0`, ProductVersion `0.8.0`, ProductName `Teikningayfirferð` |
| Signature | **NotSigned** |
| Install without developer Python | **NOT VERIFIED** (static layout and frozen engine only) |
| Offline WebView2 availability | **NOT VERIFIED** (offline installer payload embedded; not installed) |
| First launch | **NOT VERIFIED** |
| Model/DLL loading from installed resources | **NOT VERIFIED** (staged tree and NSIS payload verified) |
| Writable user data directories | **NOT VERIFIED** |
| Application restart / repeated Full Review | **NOT VERIFIED** |
| Both native PDF Save As exports | **NOT VERIFIED** |
| Uninstallation without damage | **NOT VERIFIED** |
| Clean reinstallation | **NOT VERIFIED** |

No install, uninstall or reinstall was performed. The installer is an
isolated-qualification candidate only and must not be distributed.

## 12. PASS / FAIL / NOT VERIFIED matrix

| Gate | Result |
|---|---|
| Expected baseline HEAD/tree matched | **PASS** |
| Accepted Phase 1 source committed; clean tree | **PASS** |
| Release-channel OCR authority bounded and tested | **PASS** |
| Fresh freeze from clean commit | **PASS** |
| Staged engine replaced; old binary/marker gone | **PASS** |
| Staged tree hash and file count verified | **PASS** |
| Marker bound to staged executable | **PASS** |
| Approved model and runtime digests verified | **PASS** |
| `--ocr-model-dir` bypass refused | **PASS** (frozen matrix) |
| Genuine bundled OCR inference | **PASS** (`550`) |
| V1 native comparison | **PASS** |
| Core 3A / Core 3B | **PASS** (frozen matrix) |
| Offline V2, truthful limitations, zero provider | **PASS** (engine) |
| Repeat processing without duplicate findings | **PASS** (engine) |
| Engine persistence across processes | **PASS** |
| Both PDF builders and rendered reports | **PASS** (engine) |
| Tauri bundles exactly the 128-file qualified engine | **PASS** (NSIS directives) |
| Installer artifact built | **PASS** |
| Installed GUI matrix | **NOT VERIFIED** |
| Native Save As exports | **NOT VERIFIED** |
| Installation/uninstallation on isolated target | **NOT VERIFIED** |
| Offline-only release UI (no live provider action) | **FAIL / OPEN** — explicit DeepSeek controls and content-bound live V2 remain; not exercised with real credentials |
| Installer signing | **FAIL / OPEN** — internal-test artifact is unsigned |
| Independent adversarial review of Phase 2 | **NOT PERFORMED** |

**Verification suites actually executed**

| Suite | Result |
|---|---|
| Full Python suite in the pinned OCR venv | **2,482 passed, 30 skipped** in 1,980.06 s |
| Frozen engine matrix against the final staged engine | **20 passed, 2 skipped** (native-only-only controls) |
| Focused frozen Core 3A/3B/V2/traversal selection | **6 passed** |
| Desktop `npm run typecheck` | **passed** |
| Desktop layout contract | **115/115 checks passed** |
| Desktop analysis status / copy contracts | **passed** (5 states; 11 exact strings, 20 neutral labels) |
| Rust `cargo test` | **168 unit + 3 integration passed, 1 ignored** |
| Packaging guards (`workspace_paths`, `release_publish`, `qualification`, `toolchain`, `ocr_packaging`) | **passed** (one host symlink scenario skipped) |

These suites prove source and frozen-engine behavior. They do not substitute for
the installed-GUI matrix in §8.

## 13. Exact remaining blockers

1. **No disposable Windows VM or isolated Windows profile.** The current
   account is a standard user and no VM/sandbox runtime is available. Creating
   a local test account or enabling Windows Sandbox requires administrator
   access that is not present. Therefore install/uninstall, first launch,
   installed resource resolution, installed SQLite/user-data writes, restart
   persistence, resume, native Save As and the full installed-GUI matrix cannot
   be truthfully claimed.
2. **Release UI still exposes the explicit live-provider action.** The
   installed release can select live V2 when a valid recorded content-bound
   consent exists, and the settings drawer exposes DeepSeek key/test controls.
   The tested offline flow used no valid live consent and made zero external
   requests, but distribution must either disable this boundary or explicitly
   accept and document it. It was not changed in this slice because that would
   be an application-policy change beyond the authorized packaging contract.
3. **The candidate installer is unsigned.** It is suitable only for isolated
   internal qualification, not distribution.
4. **Native Save As was not exercised.** Engine PDF generation is verified, but
   the installed Tauri dialog and its output paths are not.
5. **Build-time network was used** for NSIS utilities and the WebView2 offline
   installer. This is build-tooling network, not runtime inference; the
   resulting installer embeds the offline WebView2 runtime. Build
   reproducibility of the Tauri/NSIS layers was not re-run offline.

## 14. Recommended next release decision

Do **not** distribute 0.8.0. Treat
`dist/phase6c/release/Teikningayfirferd-Setup-0.8.0-x64.exe` as an internal
qualification candidate only.

Before any distribution decision:

1. Perform the installed-GUI matrix in a disposable Windows VM or a genuinely
   isolated Windows profile with no existing Teikningayfirferð data.
2. Verify first launch, installed resource resolution, SQLite/user-data
   creation, restart persistence, resume/refusal, both native Save As exports,
   uninstall and clean reinstall.
3. Decide and implement the offline-only release boundary for the live-provider
   UI, or record an explicit operator acceptance of the live-V2 path.
4. Sign the installer and bind it to the exact source commit and tag under the
   existing release procedure.
5. Obtain an independent adversarial review of the Phase 2 build and install
   evidence before any release claim.

---

**B — WINDOWS INSTALLER QUALIFICATION BLOCKED — NO DISPOSABLE WINDOWS VM/PROFILE FOR INSTALLATION AND INSTALLED-GUI QUALIFICATION**
