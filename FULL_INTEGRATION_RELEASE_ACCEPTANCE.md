# FULL INTEGRATION RELEASE ACCEPTANCE

**Date:** 2026-11-03  
**Scope:** combined native + OCR release-channel successor to installed 0.8.3  
**Release candidate:** `Teikningayfirferd-Setup-0.9.0-x64.exe` (unsigned)  
**Source commit for the build:** `7663f9201c8b5cb0f23e045eb0229fe364b89596`  
**Review class:** builder self-review plus a fresh-context internal adversarial review.
This is **not** an external independent certification and not an installed release.
No push, tag, publication, USB change or distribution was performed. MAIN 0.8.3 and
its production data root were not modified.

---

## 1. Decision summary

**NO-GO — the candidate is not yet a supported 0.8.3 replacement.**

The combined product is integrated end to end and passed the installed-application
gates that could be executed safely on this host. The release **identity** was not
installed and the installed 0.8.3 → 0.9.0 **in-place upgrade** was not executed,
because this host has the live MAIN 0.8.3 installation and no disposable Windows
VM/profile is available; the build system warns and repository policy prohibits
installing the release identity over MAIN. The artifacts are also unsigned and the
historical Defender classification has no vendor determination. The exact blockers
and the already-completed upgrade evidence are in §7–§8 and §12.

The same-source, same-engine DEV qualification candidate
`Teikningayfirferd-Setup-0.5.3-qual-fullint-2026-11-03-x64.exe` was installed,
driven through the actual Tauri/WebView2 application, upgraded over a previous DEV
installation, and uninstalled without touching user data. It is the installed
integration evidence for the release payload, **not** a release-identity claim.

---

## 2. Artifact identity

| Artifact | Value |
|---|---|
| Release installer | `Teikningayfirferd-Setup-0.9.0-x64.exe` |
| Release installer bytes | `341,966,782` |
| Release installer SHA-256 | `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203` |
| Main executable SHA-256 | `4FAE7B4C329AE80DAF9709D1B089C5B5D366D1DBEBF055FDED9F55CCC57CBBEB` |
| Frozen engine `bim_bridge.exe` SHA-256 | `3E9986A67C35CD9E172981F84F9DD69001577FEA88A2005D9D5A37B68A254041` |
| Frozen engine tree SHA-256 | `ac93064c71fdd4c2985093e8daf26447e2d48a8fe801f0c1804412468fa87d42` |
| Frozen engine files | `128` |
| Application identifier | `is.bimreview.teikningar` |
| Product / executable | `Teikningayfirferð` / `Teikningayfirferd.exe` |
| Installation channel | `release`, version `0.9.0`, NSIS |
| Qualification installer SHA-256 | `48AC9AA1E6D0279CC53FDD69DCD59A4BBCEB3DD1A1065E9D0E9D192F1DE47EEE` |
| Qualification engine SHA-256 | same `3E9986A6…` (payload parity) |
| Installed 0.8.3 engine SHA-256 | `ECA05D8B1F36094E81A486A82DC8F79567021EDF85A9DD037E02608897B60311` |
| Authenticode | unsigned (neither installer nor executable is signed) |

The release and qualification installers were built from the same clean commit.
Their frozen engine executables and payload files are identical; the full engine
trees differ only in the staged qualification marker/build identity. They differ
in application identity and version; the qualification build was the safe
installed proxy.

Toolchain asserted by the build: Python 3.12.10, PyInstaller 6.22.3,
hooks-contrib 2026.9, PyMuPDF 1.27.2.3, Shapely 2.2.0/GEOS-3.14.1,
NumPy 2.5.4, Rust 1.97.1, Tauri CLI 2.9.6, NSIS 3.11, MinGW GCC 16.1.0.
The build ran with `-ReleaseOcr -OfflineWebView2` from `.venv-ocr`.

### OCR payload

| Model | Bytes | SHA-256 |
|---|---:|---|
| `ch_ppocr_mobile_v2.0_cls` | 585,532 | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` |
| `PP-OCRv6_small_det` | 9,929,594 | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` |
| `PP-OCRv6_small_rec` | 21,234,383 | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` |

No VLM/LLM weight file (`.gguf`, `.safetensors`, `.pt`, `.pth`) is present in the
staged engine. The installed frozen engine reports OCR `available: true`,
`qualification_authorized: true`, three verified models, and local inference.

### Offline WebView2

| Property | Value |
|---|---|
| Mode | `offlineInstaller` |
| Version | `1.3.307.15` |
| Bytes | `215,017,168` |
| SHA-256 | `62863F0F0611A16CCF124B4F15650C3B66624504EBA74D7CDE1E2AE5D951249B` |
| Signer | Microsoft Corporation (`Valid`) |

---

## 3. Capability and integration matrix

| # | Capability | Production entry point | Dependencies / resources | Acceptance evidence | Status |
|---|---|---|---|---|---|
| 1 | Native PDF text/vector analysis | `desktop/bridge/bim_bridge.py` → `scan`, `extract`, `index`, `detect`; `bim_engine/indexing.py`, PyMuPDF geometry | PyMuPDF, Shapely, engine payload | 44-sheet, 116-sheet, rotated, 14-sheet level corpora; installed engine and installed UI | VERIFIED |
| 2 | OCR selection and activation | `ocr_policy.assess_page` / `plan_ocr`, `ocr_integration`, `ocr_feature`, `--offline-ocr` full review | RapidOCR 3.10.0, ONNX Runtime 1.31.0, three ONNX models, qualification marker | `ocr-status` available; installed UI 03-OCR full review 1/1 OCR page; image-only 5/5 pages | VERIFIED |
| 3 | Mixed native/image behaviour | native extraction first; region-level OCR plan; explicit `not_required` / `available` / `failed` / `unavailable` | same as 1–2 | image-only 44/74 OCR annotations, mixed 20/42 OCR annotations, 0 admitted comparisons in either | VERIFIED (coverage correctly limited) |
| 4 | OCR/native provenance and authority | `dimension_annotations`, `ocr_integration`, evidence validation, V1 comparison adapter | evidence store, page UID/coordinates, confidence, engine/model/render provenance | 03-OCR comparison `ocr_assisted=true`, `evidence_class=ocr_geometry_corroborated`, `provenance_class=deterministic_ocr_corroborated`; image/mixed 0 comparison-admitted | VERIFIED |
| 5 | Subject association and comparison | `skill_dimension`, `dimension_subject`, V1 native comparison through `detect` | persisted annotations/chains, scales, identity authority | 44-sheet: 2,983 annotations, 55 subjects, 13 equal comparisons, 1 finding; 0.8.3 baseline 9; 116-sheet 3,279/330 records/38 findings | VERIFIED |
| 6 | Results, review, marked PDF evidence | Tauri Results + `read_review_contract`, `drawing-evidence`, PDF.js viewer, `review-finding` | WebView2, PDF.js, installed engine | Installed UI: 44/44 pages, 13 comparisons, 1 finding; synthetic finding opened with 2 PDF canvases and approximate-location markers; accepted review persisted (revision 1) | VERIFIED |
| 7 | Reports and grounded assistant | `review-report` management/detailed; `review-assistant` | report builder, persisted contract, no model/network | Native Save As management report 8 pages/334,639 bytes; detailed engine report 46 pages; image-only 5/54; four assistant turns in the installed UI (overview, OCR, limitations, status) | VERIFIED (management native save; detailed engine; native Open not exercised) |
| 8 | Stop/resume, restart, durability | engine `run-recover`, pipeline resume, Rust job lifecycle | durable ledger, worker lease | Installed engine killed after 7/44 pages → `run-recover` → resume → 44/44, 2,983 annotations, 13 comparisons, 1 finding; app process restart preserved 2 projects and accepted review | VERIFIED (engine-level stop; UI Stop not repeated) |
| 9 | Offline runtime/resources | bundled offline WebView2, local OCR models, no provider env | offline installer, pinned models, local engine | Installed UI and engine ran with no provider key/env; provider responses 0; VLM not used; Defender scans clean | VERIFIED |
| 10 | Release identity and upgrade | `tauri.installer.conf.json`, `engine_upgrade_hooks.nsh`, version `0.9.0` | NSIS, application identifier, schema 18 | Data upgrade 0.8.3 DB → 0.9.0: schema 18, run/pages/finding/accepted review preserved, 13 current equal comparisons; DEV installer upgrade replaced engine and preserved data; release installer install/upgrade **not executed** | PARTIAL — release identity install/upgrade NOT VERIFIED |

---

## 4. OCR/native routing and evidence review

Source-level trace (no new scheduler introduced):

1. `ocr_policy.assess_page` decides `native_sufficient`, `ocr_required`,
   `ocr_available_not_required`, `unsupported` or `failed` from page evidence.
2. `indexing` plans OCR only for regions/pages that need it and prefers reliable
   native text.
3. `ocr_integration` records explicit failure, unread regions, partial completion
   and page time-budget expiry; an OCR failure cannot become a clean completed
   review.
4. OCR annotations are admitted into the existing `dimension_annotations` layer
   with page, coordinates, confidence, engine/model, render and source provenance.
5. OCR text alone is advisory. Only a Level C corroborated chain (native mark,
   closed footprint, leader, ticks, scale, printed-mm and class note as applicable)
   can enter the existing V1 type-level comparison.
6. Image-only and mixed corpora produced OCR text/annotations but **zero**
   comparison-admitted OCR dimensions. That is the correct documented limitation,
   not a recognition failure.

The installed 03-OCR run demonstrates both sides of the boundary: one
OCR-corroborated comparison/finding and one native-only comparison. The assistant
reports “OCR-gögn studd af rúmfræði og mælikvarða: 0 … Notaðar í samanburð: 0” for
the 44-sheet native corpus, and “OCR var unnið á 4 af 4 svæðum … Engir
málsetningartextar fundust með OCR” where applicable. It never claims AI inference.

---

## 5. Corpus acceptance at HEAD

Runs used the production bridge with `--offline-full-review --offline-ocr
--native-dimension-comparison`, no provider keys, and fresh disposable data roots.
The evidence files under `snapshots/full_integration/cases/` contain aggregate
counts only (no drawing text, filenames, identifiers, coordinates or values).

| Case | Pages | Annotations | OCR annotations | Subjects | Comparison records | Findings | V1 rules | V2 partial |
|---|---:|---:|---:|---:|---:|---:|---|---|
| 17184 native 44 | 44 | 2,983 | 0 | 55 | 13 | 1 | complete | true |
| legacy native 116 | 116 | 3,279 | 0 | 16 | 330 | 38 | complete | true |
| legacy levels 14 | 14 | 255 | 0 | 0 | 59 | 8 | partial | true |
| rotated native 4 | 4 | 447 | 0 | 0 | 0 | 0 | partial | true |
| image-only legacy | 5 | 44 | 44 | 0 | 0 | 42 | partial | true |
| image-only 17184 | 5 | 74 | 74 | 0 | 0 | 12 | complete | true |
| mixed legacy | 4 | 98 | 20 | 0 | 0 | 19 | partial | true |
| mixed 17184 | 3 | 64 | 42 | 0 | 0 | 8 | complete | true |
| synthetic 32 | 32 | 32 | 0 | 32 | 16 | 8 | complete | true |
| core3a / core3b / 03-ocr | 1 / 3 / 2 | 12 / 18 / 12 | 0 / 0 / 1 | — | 2 / 6 / 2 | 2 / 7 / 2 | complete | true |

**How to read the coverage columns.** `V1 rules` is
`analysis_coverage.engineering_rules`: *complete* means every **applicable** V1
rule ran. Image-only sheets have no related page pair, shared subject or native
geometry/scale, so no comparison is applicable; *complete* does not mean a
scanned comparison was made. `V2 partial` is
`analysis_mode.v2.partial_coverage` and is **true for every corpus**. The contract
field `visual_pass_complete` is the V1 visual-pass field, not a V2 completeness
claim. The assistant and the limitations list explicitly say engineering coverage
is not full whenever V2 is partial, OCR evidence is advisory, or no comparison was
admitted; image-only/mixed runs report 0 OCR comparison-admitted dimensions.

The 44-sheet native reference is preserved exactly: **2,983 annotations / 55
subjects / 13 equal comparisons / 1 finding**. The 0.8.3 installed engine on the
same 44 sheets produced **2,982 annotations / 9 comparisons / 1 finding**, so the
0.9.0 engine keeps the documented 9 → 13 improvement.

The 116-sheet run reproduces the recorded 0.8.3-era **3,279 annotations / 330
comparison records / 38 findings** in a fresh 0.9.0 analysis. Loading the old
0.8.3 database without re-analysis correctly marks its 330 comparisons stale
(current 0) while preserving 38 findings; that is fail-closed evidence semantics,
not a count regression.

---

## 6. Installed-application acceptance (DEV identity proxy)

The DEV qualification candidate was installed silently into a disposable root,
using the identical frozen engine executable and payload files as the release
candidate (full tree differs only by the staged marker/build identity).

| # | Journey | Result |
|---|---|---|
| 1 | Clean installation | PASS — installed under a disposable root; MAIN untouched |
| 2 | First startup / offline operation | PASS — app starts, local engine, no provider |
| 3 | PDF import | PARTIAL — native folder picker opened; desktop session was locked; production `create_project` backend then validated/listed/scanned a 2-PDF collection and created the project |
| 4 | Native PDF analysis | PASS — installed engine 44-sheet run; installed UI full review |
| 5 | OCR-required / mixed | PASS — installed UI 03-OCR full review: 2 pages, 1/1 OCR page, 2 findings, 2 comparisons |
| 6 | OCR routing | PASS — one OCR-corroborated comparison and one native-only comparison; image-only/mixed 0 admitted |
| 7 | Comparisons and refusals | PASS — 13 equal native comparisons; no false OCR admission; image/mixed limitations explicit |
| 8 | Marked PDF evidence | PASS — synthetic finding opened with two PDF canvases, approximate-location markers and source/target identity |
| 9 | Review decisions | PASS — accepted finding persisted as revision 1 with reviewer, timestamp, note and history |
| 10 | Grounded multi-turn assistant | PASS — four installed-UI turns; OCR, limitations, status and overview answers grounded in persisted facts; no AI claim |
| 11 | Reports | PARTIAL — native Save As saved an 8-page management PDF (334,639 bytes) and Cancel worked; detailed PDF verified through the installed engine (46 pages); native Open not exercised |
| 12 | Native Save As / open / cancel | PARTIAL — Save and Cancel PASS; Open NOT VERIFIED (avoided launching a user-owned default PDF viewer) |
| 13 | Mid-analysis stop/resume | PARTIAL — installed engine killed at 7/44 pages, `run-recover` then resume completed 44/44; UI stop click not repeated |
| 14 | Restart and persistence | PASS — process restart retained projects, run, findings and accepted review |
| 15 | 0.8.3 data upgrade | PASS at database/app-root level — see §7; installer-level upgrade NOT VERIFIED |
| 16 | Safe uninstall and retention | PASS — DEV install removed; `%LOCALAPPDATA%\Teikningayfirferd-DEV` data retained; MAIN untouched |

UI automation used only the explicitly identified application target
`http://tauri.localhost/` (`/json/list` verified) and app-owned native dialogs
(`#32770` “Save As” under the app PID). No user-owned browser tab or unrelated
website was touched.

---

## 7. 0.8.3 data and installer upgrade evidence

### 7.1 Genuine 0.8.3 database, disposable copy

The installed 0.8.3 engine (`ECA05D8B…`) was run read-only against a fresh data
directory on the 44-sheet corpus:

- 44 pages, 2,982 annotations, 4/4 OCR pages, 9 comparisons, 1 finding,
  schema `18`.

A human accepted review was recorded on the 0.8.3 finding (`accepted`,
revision `1`). The data directory was copied to a disposable 0.9.0 directory.

`upgrade-database` with the 0.9.0 engine returned `integrity: ok`, schema `18`,
`upgraded: true`. After re-index/detect:

- same run id and 44 pages;
- the finding and its accepted review (revision 1, reviewer, note) preserved;
- **13 current equal comparisons** (the 9 → 13 improvement);
- 3 stale historical comparison records retained and excluded from current
  counts;
- no duplicate finding.

### 7.2 0.8.3 app root, disposable clone

A copy of the 0.8.3 `projects.json` (version 1, 16 projects) and
`settings.json`, plus the 116-sheet project database, was loaded by the 0.9.0
installed app. The app listed all 16 registered projects with their identities and
settings, and the 116-sheet Results contract returned 116 pages, 38 findings and
330 comparison records. This demonstrates registry/settings/database read
compatibility. It does not replace an installer-level upgrade.

### 7.3 Installer upgrade mechanics (same-source DEV identity)

The new DEV qualification installer was installed over the previous DEV
installation:

- old engine `B9C4A913…` → new engine `3E9986A6…` (replaced);
- `%LOCALAPPDATA%\Teikningayfirferd-DEV\projects.json` unchanged (data preserved);
- OCR available with three verified models after upgrade;
- uninstall removed the install/engine and retained user data.

The same pre-install engine-removal hook and downgrade refusal are asserted for the
release channel by `installer_hooks.tests.ps1`.

---

## 8. Security status

- Defender `MpCmdRun -Scan -ScanType 3` on the release installer, qualification
  installer, installed DEV executable and installed frozen engine: **no threats**
  (exit 0).
- Installed execution produced no Defender quarantine or block.
- No exclusion, allowlist, suppression or endpoint-security change was made.
- The artifacts are **unsigned**. A clean static scan is not a substitute for
  installed execution acceptance on the target machine, and it does not guarantee
  that a future Defender intelligence update will not classify the frozen engine.
- The previous `Trojan:Win32/Bearfoos.A!ml` quarantine of the WP9-R/WP8-R engine
  (`87ACC4D…`) is an unresolved distribution risk. This candidate is a different
  hash and scanned clean, but the underlying vendor/security determination was never
  obtained.

---

## 9. Test evidence

| Gate | Result |
|---|---|
| Focused Python OCR/engineering/assistant suite | **224 passed** |
| Desktop typecheck | PASS |
| Desktop layout/analysis/copy/assistant-context contracts | **140/140** layout checks plus analysis status/copy/assistant context PASS |
| Rust unit/integration tests | **170 passed, 3 integration passed, 1 ignored** |
| Packaging: installer hooks, release publication, qualification, toolchain | PASS |
| Packaging: workspace paths | 3 pre-existing environment assertions fail on stale accented siblings; the refusal behavior itself passes |
| Full isolated Python suite | **2,923 passed / 4 skipped / 1 failed**, 242 files, 2,375.9 s; no crashes or timeouts (`snapshots/full_integration/suite-isolated.json`) |
| Known isolated-suite failure | `test_detection.py::test_package_has_no_network_or_ai_imports` — `run_liveness.py` imports `socket`; the same pre-existing audit failure is recorded in CORE-Q2 and is not a release regression |
| Real-world corpora | 13 cases, table in §5 |
| Installed UI journeys | §6 |

The single-process Python full suite was **not** run; the repository documents an
unresolved long-lived CPython native access-violation risk. Per-file isolation is
the supported coverage mode and is not evidence that a long-lived analysis process
is safe. The isolated run's single non-zero file is the known `run_liveness.py:
socket` static-audit failure; all 2,923 other tests passed and no file crashed or
timed out.

### Committed sanitized evidence

- `snapshots/full_integration/cases/*.json` — 13 production-pipeline case
  summaries (counts/states only).
- `snapshots/full_integration/coverage-summary.json` — coverage/OCR/assistant
  flags derived from the case files.
- `snapshots/full_integration/assistant-verification.json` — intent/status
  verification with no answer text.
- `snapshots/full_integration/artifact-identity.json` — artifact, engine, OCR
  model and WebView2 hashes.
- `snapshots/full_integration/upgrade-083-090.json` — 0.8.3 baseline, disposable
  upgrade, registry/app-root read and DEV installer-mechanics evidence.
- `snapshots/full_integration/installed-acceptance.json` — installed-UI journey
  matrix and observations.
- `snapshots/full_integration/security-scan.json` — Defender scan results and the
  unresolved signing/vendor risk.
- `snapshots/full_integration/suite-isolated.json` — per-file Python suite
  result (written by the isolated runner; see the run status below).
- `snapshots/full_integration/tools/` — the read-only measurement/sanitisation
  tools.

All of these files contain counts, states, hashes and generic labels only. No
drawing text, filename, coordinate, measurement value, credential, review ledger,
client folder path or production database is included. The ignored local
`dist/handoff/.../PACKAGED_ENGINE_VERIFICATION.json` contains real subject
identifiers and **must not be committed**.

---

## 10. Adversarial review findings

A fresh-context internal review independently re-read the code, manifests,
sanitized case files and this record. It confirmed the OCR authority and failure
paths, caught the ambiguous coverage-column wording and the missing committed
upgrade/installed evidence, and agreed that the release-identity upgrade and
external review are blockers. Those documentation/evidence gaps were corrected in
this revision; the remaining blockers are below.

### BLOCKER

**B-1 — Release-identity clean installation and installed 0.8.3 → 0.9.0 upgrade
were not executed.** The only host has the live MAIN 0.8.3 installation, the build
system explicitly warns that installing the release identity would upgrade MAIN,
and no disposable Windows VM, Windows Sandbox or second profile is available.
Everything else about the upgrade is evidenced (schema 18, data/finding/review
preservation, 9 → 13 current comparisons, hook replacement, data retention), but
the actual release installer upgrade cannot be represented as verified. This is the
sole reason question 8 is answered “not established”.

### NON-BLOCKING LIMITATIONS

- Native folder-picker selection was not completed because the desktop session was
  locked; the production import backend was exercised instead.
- Native “Open report” was not exercised to avoid launching a user-owned default
  PDF viewer. Save and Cancel were exercised; the detailed report was verified
  through the installed engine.
- A mid-analysis **UI** Stop click was not repeated; engine-level stop/recover/
  resume was verified.
- Detailed report native Save As was not exercised; management native Save As was.
- One unexplained app exit occurred on the first report-button invocation before
  the Save dialog was handled; it did not reproduce (subsequent open/save/cancel
  worked) and no Application-error event was recorded.
- `workspace_paths.tests.ps1` retains 3 pre-existing stale-sibling environment
  failures; the real siblings are correctly refused.
- The product remains unsigned and the historical Defender classification is
  unresolved, even though this candidate scans clean and executed normally. This
  is elevated to blocker **B-3** for distribution.
- Coverage naming is easy to misread: `engineering_rules=complete` means all
  applicable V1 rules ran (image-only has no comparison pair), while
  `visual_pass_complete` is a V1 field. V2 `partial_coverage=true` and the
  assistant/limitations carry the actual engineering limitation. The acceptance
  table and Q4 now state this distinction; no production coverage rule was
  changed in this release slice.

### VERIFIED

- Native 44-sheet baseline exact: 2,983 / 55 / 13 / 1.
- 0.8.3 44-sheet baseline: 2,982 / 9 / 1; upgraded to 13 current equal.
- 116-sheet 3,279 / 330 / 38 at HEAD; old DB read correctly with stale
  comparisons and current findings.
- OCR available and used locally in the installed UI; OCR-only/mixed evidence
  never became an admitted comparison without corroboration.
- Assistant grounded, local, no model/provider/AI claim.
- 0.8.3 registry/settings/database read by 0.9.0; accepted review preserved.
- Installer upgrade hook replaces the engine and preserves user data (DEV identity).
- Offline WebView2 and three OCR models packaged; no VLM/LLM payload.
- Release and qualification engine executables/payload files are byte-identical;
  the full engine tree differs only by the qualification marker/build identity.
- Defender scans clean; no exclusion added.

---

## 11. Answers to the required questions

1. **Is the combined release complete and correctly packaged?** Yes for the
   combined source/engine payload: native analysis, OCR models/runtime, offline
   WebView2, reports, assistant and desktop shell are present in one release
   candidate. The release installer itself was not installed, so packaging is
   verified by manifest, staged-engine parity and the same-engine DEV installation,
   not by a release-identity install.

2. **Does OCR work through the actual installed application?** Yes through the
   installed DEV application built from the same source and frozen engine: the UI
   completed a 2-page OCR-required review with 1/1 OCR page, one OCR-corroborated
   comparison, one native comparison, and truthful partial coverage. The release
   identity was not installed.

3. **Does native analysis retain its verified improvements?** Yes. The 44-sheet
   reference remains exactly 2,983 annotations / 55 subjects / 13 equal
   comparisons / 1 finding; the 0.8.3 9-comparison baseline upgrades to 13 current
   equal comparisons without duplicate findings.

4. **Are scanned/mixed coverage limitations accurately stated?** Yes, with a
   precision note. OCR recognition succeeds and reading coverage can be complete,
   but image-only and mixed corpora produce **zero** comparison-admitted OCR
   dimensions and every corpus has `analysis_mode.v2.partial_coverage=true`. The
   assistant explicitly says the engineering coverage is not full, that 0 OCR
   measurements were geometry-corroborated/used in comparison, and that OCR text
   alone is not engineering proof; the Results V2 note and both report kinds carry
   the same limitation. The V1 `engineering_rules=complete` field for image-only
   means “no applicable comparison pair”, not “scanned comparison succeeded”; that
   distinction is documented here and must not be read as full engineering
   coverage.

5. **Does the assistant work correctly with all supported evidence types?** Yes for
   the supported deterministic evidence types exercised: native findings and
   comparisons, OCR coverage, limitations, status, selected project/run and English
   variants. It does not invent measurements or claim advisory OCR evidence is a
   confirmed discrepancy.

6. **Is existing 0.8.3 data preserved through a tested upgrade?** Yes at the
   database and app-root level: schema 18, run/page identities, findings and an
   accepted reviewer decision survived; current comparisons updated 9 → 13 with
   stale history retained. The installer-level upgrade is not verified.

7. **Are security and offline-runtime requirements satisfied?** Offline runtime
   requirements are satisfied and evidenced. Security is **not fully satisfied for
   distribution**: static scans are clean and installed execution succeeded, but the
   artifact is unsigned and the historical Defender classification has no vendor
   determination.

8. **Is the new installer a safe replacement for 0.8.3?** **Not established.**
   The release installer was not installed over a disposable 0.8.3 environment, so
   this cannot be asserted. Do not distribute it as a supported replacement yet.

---

## 12. Final verdict

**NO-GO — EXACT BLOCKERS LISTED**

- **B-1:** Execute the release installer on a clean/disposable Windows VM or second
  profile with a cloned 0.8.3 installation and data; verify first startup, native
  and OCR full reviews, Results, marked evidence, review persistence, both reports,
  Save As/cancel/open, stop/resume, restart, and uninstall retention. This is the
  only way to turn the installer-level upgrade claim from NOT VERIFIED into
  VERIFIED.
- **B-2:** Obtain an external independent adversarial review of the release; this
  document is a builder self-review plus a fresh-context internal review, not
  independent certification.
- **B-3:** Distribution security remains open. The installer and executables are
  unsigned and the historical Defender classification
  (`Trojan:Win32/Bearfoos.A!ml`, different engine hash) has no vendor
  determination. Static scans of this candidate are clean and installed execution
  succeeded, but no exclusion, allowlist or suppression may be used. For a
  controlled unsigned pilot this can be accepted only by explicit policy; for
  general distribution it is a blocker.

Until B-1, B-2 and (for distribution) B-3 close, the candidate must not be
represented as a supported 0.8.3 replacement, distributed, pushed, tagged,
published or handed off on the USB.

---

## 13. Addendum — 2026-11-03 final release gate

`TEIKNINGAYFIRFERD_090_FINAL_RELEASE_GATE.md` records the final gate. No production
source, build configuration or installer changed.

- **Artifact re-verified.** Installer SHA-256 remains
  `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203`; the build
  manifest, version resource and the documentation successor are consistent. The
  installer is still unsigned.
- **Isolation re-assessed.** Windows Sandbox is disabled, Hyper-V management is
  absent, WSL/VirtualBox/VMware/Docker are absent, and the only interactive profile
  contains live MAIN 0.8.3. No safe disposable environment exists, so the
  release-identity install/upgrade was not executed. B-1 remains open; the exact
  requirement is recorded in the gate document.
- **Security re-checked.** Defender scanned the installer again on 2026-11-03 with
  no threats and no exclusions; this still does not authorize distribution. B-3
  remains open.
- **Focused regressions re-run.** Installer hooks, release publication,
  qualification, toolchain, OCR packaging and Save As guard pass. The frozen-artifact
  guard passes. `offline_installer.tests.ps1` has one pre-existing stale
  workflow-version assertion (`1.3.0` vs the current `1.4.0`); `workspace_paths.tests.ps1`
  retains its three pre-existing stale-sibling environment failures. Neither is a
  release-candidate behaviour defect.
- **Independent review package prepared** at
  `RELEASE_090_INDEPENDENT_REVIEW_PACKAGE.md`. No external reviewer has been
  engaged; the earlier internal fresh-context review is not external certification.
  B-2 remains open.
- **Decision unchanged: NO-GO.** The package does not establish a supported
  0.8.3 → 0.9.0 replacement. See
  `snapshots/release_090_gate/` for the gate evidence.

---

## 14. Addendum - owner-authorized local install and USB pilot handoff (2026-11-03)

The project owner explicitly authorized local development, installation, upgrade
and preparation of the connected USB for a controlled technical-drafter pilot.
Under that authorization, MAIN was upgraded 0.8.3 -> 0.9.0 after a complete
verified backup, using the exact installer
`64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203` and standard
per-user permissions. The installed payload matched the 0.9.0 manifest, the 16
original projects and accepted reviews remained available, and the MAIN data was
byte-identical to the backup after the upgrade and all disposable-project tests.

Evidence: `FINAL_090_OWNER_INSTALL_AND_USB_HANDOFF.md`.

This addendum records the owner-authorized local/pilot action only. It does not
close B-1 (isolated rehearsal), B-2 (independent review) or B-3 (signing/vendor
determination), and it does not authorize general signed distribution. The
installation, results, USB copy and checksums were verified; the remaining
limitations are listed in the handoff report.
