# INSTALLER 0.8.3 — FUNCTIONAL HANDOFF

**Date:** 2026-10-29
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Scope:** Freeze the functionally accepted source, build the next immutable
internal Windows test installer (0.8.3), verify the packaged executable and
frozen engine against the existing real-world suite, and prepare a
checksum-verified, data-preserving handoff package.
**Authorization:** The project owner requested this bounded packaging and
verification task. No engineering development, broad audit, new feature,
schema change, provider change or cloud call was performed.

This is the builder's self-verification. **Installed-GUI operation, native Save
As, and an actual in-place upgrade are NOT VERIFIED** and require a separate,
explicit authorization.

---

## 1. Source checkpoint

| Item | Value |
|---|---|
| Source commit | `18d9c82badf93202691816985b6ee2e37e61a945` |
| Source tree | `50ca86b5e27f09134748ecb327b247748cfc6eb8` |
| Source state at build | clean (`source_dirty=false`) |
| Acceptance record | `ENGINEERING_FINAL_FUNCTIONAL_ACCEPTANCE.md` |
| Build command | `build_release.ps1 -Mode installed -Channel release -Version 0.8.3 -OfflineWebView2 -ReleaseOcr` |
| Version used | 0.8.3 (next unused release version; 0.8.2 already published) |

The frozen checkpoint contains all accepted corrections:

- thin 0.283 pt dimension-chain recovery (`MIN_SOLID_STROKE_WIDTH = 0.2`,
  extractor 2.1.0);
- conservative U1/U2 subject association through the existing comparator
  (annotation producer 2.3.0, V1 native comparison 1.10.1);
- the nine real 17184 type-level comparisons;
- both-sided comparison evidence and PDF rendering;
- automatic stale-geometry re-indexing in the existing-run processing path
  (`INDEX_RULE_VERSION` 2.7.0);
- the 44/44 run-level coverage projection for incremental passes;
- truthful native-binding limitation copy in Results;
- preserved historical 116 comparisons and findings;
- unchanged optional DeepSeek/provider path.

No uncommitted or untracked implementation change was left outside the build.

---

## 2. Installer

| Item | Value |
|---|---|
| Installer | `dist\phase6c\release\Teikningayfirferd-Setup-0.8.3-x64.exe` |
| Bytes | **338,214,634** |
| **SHA-256** | **`EB3B10D0942E0ABEE3F99C48E79DFBCE09D29F8096AC4CD49B63A718ED1B935A`** |
| 7-Zip archive test | `Everything is Ok`, 137 files |
| Signature | `NotSigned` (expected for this internal build; not a security certification) |
| FileVersion / ProductVersion | **0.8.3** |
| Mode / channel | installed / release |
| Install scope | current user |
| Product / identifier | `Teikningayfirferð` / `is.bimreview.teikningar` |
| Install directory | `%LOCALAPPDATA%\Teikningayfirferð` |
| User-data root | `%LOCALAPPDATA%\Teikningayfirferd` (unchanged) |
| Schema | 18 (unchanged; no migration) |
| WebView2 | bundled offline runtime 1.3.303.7, signature Valid |

The packaged payload was extracted with 7-Zip and re-hashed; the extracted
payload, not the build tree, is the artifact under test.

### Frozen engine

| Check | Result |
|---|---|
| Extracted engine files | **128** |
| Engine tree SHA-256 | `ca9cc61451135a2fe7e5b8d5ecb8aa321d6c974e549d1c504715bcd64ba5c942` |
| `bim_bridge.exe` SHA-256 | `ECA05D8B1F36094E81A486A82DC8F79567021EDF85A9DD037E02608897B60311` |
| Main executable SHA-256 | `B8CCCA9D849DA48839FA4E9C5D2B81B0E69413EB3AF9FA44DA5C4EF8C2029951` |
| OCR state | `available`, frozen, qualification authorized, models verified |
| OCR engine/runtime | RapidOCR 3.10.0 / ONNX Runtime 1.31.0, CPUExecutionProvider |
| OCR manifest | `ppocrv6-small-onnx-rapidocr-3.10.0` |
| OCR composite model SHA-256 | `8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179` |
| Provider required | `false` |

### Prior artifacts preserved

| Installer | SHA-256 (unchanged before/after) |
|---|---|
| 0.8.0 | `EADFA9C0C1C38302232F5BF44F949529E13E35AB7744CA3F0E0427077E73B5D3` |
| 0.8.1 | `86A50651F04930D527FA2E50D4934FDAC64689D87C7881E940763667A31C2B97` |
| 0.8.2 | `3EFD228332DDA2B1A3BC6460773660AAA268C98F90F41F889C9FDE72B1B09D7B` |

---

## 3. Packaged-engine functional verification

The **extracted 0.8.3 engine** was run through the existing local real-world
suite (`run_suite.py --engine frozen`) with provider environment variables
removed. All eight cases completed with `failed=None` and **zero external
provider responses**.

| Case | Pages / identities | Comparisons | Findings | Provider |
|---|---:|---:|---:|---:|
| Historical 116 native | 116 / 116 | **334** (330 V2 + 4 V1, all equal) | **38** (20 R-B1, 18 R-D1) | 0 |
| 17184 native | 44 / 44 | **9** (all `equal_comparable`) | 1 (`R-H1`) | 0 |
| image-only 116 | 5 / 5 | 0 | 42 (5 R-A1, 37 R-D1) | 0 |
| image-only 17184 | 5 / 5 | 0 | 12 (5 R-A1, 7 R-D1) | 0 |
| mixed legacy | 4 / 4 | 0 | 19 (4 R-A1, 15 R-D1) | 0 |
| mixed 17184 | 3 / 3 | 0 | 8 (3 R-A1, 4 R-D1, 1 R-E1) | 0 |
| rotated native 17184 | 4 / 4 | 0 | 0 | 0 |

### 17184: the nine comparisons and both-sided evidence

| Subject | Value | Source | Targets |
|---|---:|---|---|
| U1 horizontal | 2000 mm | `C50.131` | `C50.132`, `C50.133`, `C50.134` |
| U1 vertical | 2000 mm | `C50.131` | `C50.132`, `C50.133`, `C50.134` |
| U2 horizontal | 1500 mm | `C50.131` | `C50.132`, `C50.133`, `C50.134` |

- **9/9** comparisons carry both source and target page, `pdf_x`/`pdf_y`, mark
  bbox, dimension line, text bbox, scale error and view key.
- Scope `type_level`; authority `native_mark_association_candidate`; pipeline
  `v1_general_annotation`; V1 native comparison version 1.10.1.
- 2,982 native annotations; **44/44** identities; **44/44** pages assessed;
  1 `R-H1` finding; **0** different comparisons; **0** adapter findings.
- **43** open mandatory V2 questions, all origin `dimensions_not_comparable`.
  They are a genuine native element/property-binding limitation, not a
  processing failure and not a skipped local stage. The job truthfully reports
  completed-with-limits / partial engineering coverage. Completed local page
  analysis is therefore distinct from unsupported engineering evidence binding.

### OCR and mixed routing

- **image-only 116:** 5/5 identities, 65 OCR regions, 44 OCR advisory
  annotations, 0 comparison-eligible, 0 comparisons, 42 findings.
- **image-only 17184:** 5/5 identities, 65 OCR regions, 74 OCR advisory
  annotations, 0 comparison-eligible, 0 comparisons, 12 findings.
- **mixed legacy:** 4/4 identities, 98 annotations (78 native + 20 OCR), 0
  comparison-eligible, 0 comparisons, 19 findings.
- **mixed 17184:** 3/3 identities, 64 annotations (20 native supported, 2 native
  ambiguous, 42 OCR observed), 0 comparison-eligible, 0 comparisons, 8 findings.
  `MIX-R01` used the OCR title block; `MIX-R02` and `MIX-R03` kept the native
  title block (rotated page included). No false ambiguity.
- **rotated native:** 4/4 identities, 4/4 OCR title-block regions, 0 comparisons.

OCR-only numbers remain advisory; cross-drawing OCR comparison remains an
explicit functional limitation and admission was not weakened.

### Automatic stale-geometry re-index on a previously indexed project

A real 0.8.2-indexed 17184 project database (schema 18, index rule 2.6.0,
geometry 2.0.0, 442 annotations, 0 comparisons) was copied to a disposable data
root and processed by the extracted 0.8.3 engine through the normal
extract → index → detect → visual steps.

| Check | Result |
|---|---|
| Event | `geometry_revalidation: requeued 40 page(s) with stale geometry` |
| Geometry after | `2.1.0` (40 vector pages; 4 raster pages have no vector geometry) |
| Index rule after | `2.7.0` (44 pages) |
| Annotations after | 2,982 |
| Comparisons after | **9** equal, 9/9 both-sided |
| Findings | 1 (`R-H1`) |
| Coverage | **44/44** pages evaluated |
| V2 questions | 43, native-binding |
| Schema | **18** (unchanged) |
| Provider responses | **0** |
| Manual database deletion | **not required** |

### Incremental coverage projection

On a disposable copy of the upgraded project, four of the 40 geometry rows were
set back to 2.0.0 to reproduce an incremental revalidation pass. The engine
requeued exactly four pages; the newest coverage pass recorded **4** pages, while
the run-level projection correctly reported **44/44** pages. The nine
comparisons and the 43 V2 questions were preserved.

This directly exercises the accepted correction that an incremental completed
pass must not hide unchanged pages.

### Fixture smoke (packaged engine)

| Fixture | Result |
|---|---|
| `01-core3a` | 1 page, 2 cross-view comparisons, 2 findings, 0 provider |
| `02-core3b` (whole folder) | 3 pages, 4 comparisons (2 revision changes), 5 findings, 0 provider |
| `03-ocr` | 2 pages, 1 OCR region, 12 annotations, 2 comparisons (1 OCR-assisted), 2 findings, 0 provider |
| `04-ocr-verkis` | 4 pages, 4 identities `T-101`/`99999`, 0 ambiguity, 0 comparisons, 1 finding, 0 provider |

The machine-readable record is
`dist\handoff\installer-0.8.3-upgrade-from-0.8.2\PACKAGED_ENGINE_VERIFICATION.json`.

---

## 4. Test and build gates

| Gate | Result |
|---|---|
| Full Python suite (`.venv-ocr`) | **2,517 passed, 30 skipped, 0 failed** (49:56) |
| Desktop `npm run typecheck` | passed |
| Desktop layout contract | **115/115 checks passed** |
| Desktop analysis-status / analysis-copy | passed |
| Rust `cargo test` | **171 passed, 1 ignored, 0 failed** |
| Packaging guards (`workspace_paths`, `release_publish`, `qualification`, `toolchain`) | all passed |
| Source cleanliness | build refused a dirty tree; build manifest `source_dirty=false` |
| Build manifest | `dist\phase6c\release\build-manifest-0.8.3.json` |

Toolchain used: Python 3.12.10, PyInstaller 6.22.3, hooks-contrib 2026.9,
PyMuPDF 1.27.2.3, Rust 1.97.1, Tauri CLI 2.9.6, Node 24.12.0, NSIS 3.11,
MinGW GCC 16.1.0. No new runtime or engineering framework was added.

---

## 5. Controlled local handoff package

Location:

`dist\handoff\installer-0.8.3-upgrade-from-0.8.2\`

Contents (26 checksum entries, **26 PASS, 0 FAIL** via `VERIFY_PACKAGE.ps1`):

- `Teikningayfirferd-Setup-0.8.3-x64.exe`;
- 0.8.2, 0.8.1 and 0.8.0 rollback installers;
- `PRE_UPGRADE_BACKUP.ps1`, `CHECK_UPGRADE.ps1`, `VERIFY_PACKAGE.ps1`;
- `README_IS.md`, `UPGRADE_TO_0.8.3_IS.md`, `USER_TEST_CHECKLIST_IS.md`,
  `EXPECTED_SMOKE_RESULTS_IS.md`, `UPGRADE_RESULT_TEMPLATE_IS.md`,
  `USB_COPY_INSTRUCTIONS_IS.md`;
- `HANDOFF_MANIFEST.json`, `PACKAGED_ENGINE_VERIFICATION.json`,
  `SHA256SUMS.txt`;
- synthetic fixtures `01-core3a`, `02-core3b`, `03-ocr`, `04-ocr-verkis`.

`CHECK_UPGRADE.ps1` was validated read-only against the current 0.8.2
installation with explicit 0.8.2 expectations: all checks passed.

### Pre-upgrade state of this computer (read-only observation)

| Item | Observed |
|---|---|
| Installed product | `Teikningayfirferð` 0.8.2 (current-user) |
| Separate product | `Teikningayfirferð DEV` 0.5.3; not touched |
| Registered projects | 16 |
| Project databases | 18 |
| User-data root | `%LOCALAPPDATA%\Teikningayfirferd` present |
| Current engine | 0.8.2, `ED6C8450…CD54D0` |
| OCR marker | present |

No data, database, registry, project or installer was modified by this task.

---

## 6. Installed acceptance — outstanding

The following checks require **explicit authorization** before upgrading this
computer. They are not performed or claimed here:

1. Data-preserving in-place upgrade of the current 0.8.2 installation.
2. Existing projects, reviews, notes and settings retained.
3. Automatic re-indexing of the 17184 project without manual database deletion.
4. Installed 17184 Full Review producing **9 equal comparisons** and **44/44**
   assessed pages.
5. Results explaining the **43** unsupported native-binding questions.
6. Both comparison evidence locations visible in the installed GUI.
7. Review decision and note persistence across restart.
8. Both PDF reports through the real native Save As dialog.
9. Restart and stable repeated Full Review.

The technician's laptop is not updated as part of this task.

---

## 7. Limitations and unverified boundaries

- **Installed GUI, native Save As and in-place upgrade are NOT VERIFIED.**
- V2 engineering coverage on 17184 is partial (43 mandatory native-binding
  questions); it is not complete engineering coverage and not a processing
  failure.
- Cross-drawing OCR comparison remains unsupported by the available image-only
  and mixed evidence; admission was not weakened to manufacture a comparison.
- The 116 and OCR/mixed cases were exercised through the packaged engine
  backend, not through the installed GUI.
- The installer is unsigned; integrity is established by SHA-256 and the package
  manifest, not Authenticode.
- No independent adversarial review or human certification is claimed.
- No USB medium was assumed or written; USB instructions are included but the
  physical copy remains undone.

---

## 8. Verdict

**A — INSTALLER BUILT AND ENGINE VERIFIED; READY FOR AUTHORIZED INSTALLATION**

The 0.8.3 installer is built from the accepted source checkpoint, integrity-
verified, and its extracted frozen engine reproduces the historical 116 result,
the 17184 nine-comparison result, automatic stale-geometry re-indexing, the
44/44 run-level coverage projection, the truthful 43-question native-binding
limitation and the OCR/mixed advisory behavior with **zero external provider
requests**. The handoff package is checksum-verified locally.

**Explicit authorization is required before upgrading this computer or the
technician's laptop.** No installation or uninstallation was performed.
