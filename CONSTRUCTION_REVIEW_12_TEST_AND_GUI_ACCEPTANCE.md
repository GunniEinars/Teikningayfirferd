# CONSTRUCTION REVIEW-12 — TEST AND GUI ACCEPTANCE

**Date:** 2026-11-09  
**Scope:** final applicable Python suite, desktop/Rust/packaging checks, and the
actual source Tauri/WebView2 application on isolated roots. This is a
self-assessment; it is not independent review or release certification.

---

## 1. Test environment

- Base Python 3.12 (`python` on PATH) with the repository test dependencies.
- Separate `.venv-ocr` exists; OCR-specific tests were not re-run in CR12 and
  the known cold-OCR cost is not re-measured here.
- Node v24.12.0; Rust/Cargo with the MinGW target used by the desktop debug app.
- Native target: actual Tauri/WebView2 debug source app, verified CDP target
  `http://127.0.0.1:1420/` on port 9340, isolated `BIM_APP_ROOT`,
  `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` under
  `%TEMP%\kilo\cr12\gui`.
- No installed MAIN/PILOT database, USB artifact, client drawing, provider or
  network was used.

---

## 2. Focused Python tests

New regression file `tests/test_construction_review_12_opening_independence.py`:

- 4 passed.
- Reproduced the pre-fix failure: a consistent two-scale page produced 4 false
  R-J4 findings; a changed-value page produced 5.
- After the correction: 2 cross-page checks / 2 claims; disagreeing same-page
  readings refused; changed cross-page value one finding; NULL source hash
  refused.

Neighbouring focused suites after the final edits:

- `tests/test_wp6_review_assistant.py`,
  `tests/test_construction_review_12_opening_independence.py`,
  `tests/test_construction_review_11_opening_property.py` — **68 passed, 1
  skipped**.
- CR10 opening schedule, CR11 opening property, CR12 independence — **passed**
  (the opt-in real-corpus test passes against a fresh disposable copy with
  `BIM_REAL_CR11_ROOT`; it asserts 2 checks / 2 claims / 4 incompatible-basis
  claims).
- Phase 5I frozen-artifact tests — **4/4 passed** after the logged re-baseline.

## 2. Final applicable Python suite

Final run on the final tree, using the existing fresh-process per-file runner
(`bim_review_engine/tools/run_suite_isolated.py`, runner 1.0.1):

| Measure | Result |
|---|---:|
| Test files | **272** |
| Passed | **3 200** |
| Skipped | 13 |
| Failed | 4 |
| Errors | 0 |
| Crashed files | 0 |
| Timed-out files | 0 |
| Wall time | 1 503.3 s (25 min 3 s) |
| Python | 3.12.10 |
| Raw evidence | `snapshots/construction_review_12/suite-isolated.json` |

All four failures are the known historical baselines, reproduced in isolation:

1. `tests/test_detection.py::test_package_has_no_network_or_ai_imports` —
   `run_liveness.py: socket` audit baseline. The liveness watchdog uses a local
   socket; the product's deterministic path does not call a provider.
2. `tests/test_real_drawing_verkis_regression.py::test_merged_ocr_verkis_label_recovers_project_metadata`
   — known OCR title-block identity baseline.
3. `tests/test_real_drawing_verkis_regression.py::test_rotated_ocr_verkis_rows_use_mirrored_reading_frame`
   — known OCR title-block identity baseline.
4. `tests/test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
   — known pre-existing Stage 4B2R coverage-expectation conflict.

There are no previously unseen failures. Six OCR/installer files collected no
tests in this non-OCR base environment (`test_installer_phase1_frozen_ocr.py`,
`test_installer_phase1s_frozen_authority.py`, `test_ocr_stage3_real.py`,
`test_offline_core1_real.py`, `test_offline_core2_real.py`,
`test_wp1_project_metadata_ocr_real.py`); they are **not** counted as passes.
This is the isolated per-file runner, **not** a long-lived single-process pass;
the historical native access violation is not fixed.

Focused tests after the final edits:

- CR12 independence file: 4 passed.
- Assistant + R-J4 + CR11 focused: 68 passed, 1 skipped.
- The opt-in real CR11 test passed on a fresh disposable copy
  (`BIM_REAL_CR11_ROOT`), asserting 2 checks / 2 claims / 4 incompatible-basis
  claims.
- Phase 5I frozen-artifact tests: 4/4 after the logged re-baseline.

---

## 3. Desktop, Rust and packaging checks

| Check | Result |
|---|---|
| `npm run typecheck` | PASS |
| `npm run test:layout` | **146/146** layout checks passed |
| `npm run test:analysis` | PASS (5 assistance states) |
| `npm run test:analysis-copy` | PASS (11 exact strings, 20 neutral labels) |
| `npm run test:assistant-context` | PASS (selected keys, project/run scope, navigation targets) |
| `cargo test` | **177 unit passed, 0 failed, 1 ignored; 3 integration passed** (`ai_credentials`) |
| `desktop/packaging/workspace_paths.tests.ps1` | all scenarios passed |
| `desktop/packaging/release_publish.tests.ps1` | all scenarios passed (symlink creation skipped by host policy) |
| `desktop/packaging/qualification.tests.ps1` | all scenarios passed |
| `desktop/packaging/toolchain.tests.ps1` | all scenarios passed |

No release, installer, USB or installed-data operation was performed by these
checks.

---

## 4. Native Tauri/WebView2 acceptance

### 4.1 Seeded isolated projects

Four disposable projects were built from the production pipeline:

| Project | Purpose | Pages |
|---|---|---:|
| CR12 USK23070155 architectural | R-J3 + R-J4 + documentary inquiries | 75 |
| CR12 116-sheet structural | R-J1 + R-J2 | 116 |
| CR12 R-J3 inquiry fixture | controlled R-J3 discrepancy | 3 |
| CR12 R-J4 inquiry fixture | controlled R-J4 same-basis discrepancy | 3 |

The app's registry and engine data were entirely under the isolated root. No
source folder was written.

### 4.2 Results journeys (actual app)

| Project | Header | Engineering coverage shown |
|---|---|---|
| Architectural | 25 drawings, 8 comments | 1 schedule / 11 types / 128 occurrence marks / 128 defined; 33 property observations; **2 comparisons, 2 distinct claims, 2 consistent, 8 raw basis pairs (4 claims)** |
| Structural 116 | 116 drawings, 38 comments | **114 R-J1 chains** (113 exact, 1 rounding, 420 refused); **6 R-J2 types / 34 occurrences / 34 checks / 34 consistent / 7 refused** |
| R-J3 fixture | 3 drawings, 2 comments | 4 R-J3 checks, 3 consistent; 1 R-J3 inquiry |
| R-J4 fixture | 3 drawings, 1 comment | 10 observations; **2 checks / 1 consistent / 1 different**; 8 raw basis pairs |

The 116-sheet results header also reported the full engineering coverage and
the partial limitations; the architectural run truthfully reported
`Hlutaþekja` (partial) because identity/OCR gaps remain.

### 4.3 Review lifecycle

- The R-J3 finding was opened and displayed as current (not stale), with rule
  line `R-J3` and the review controls.
- Accepting the finding and saving recorded status **Samþykkt**, review version
  **1**, reviewer identity and timestamp.
- The R-J4 finding was opened, showed both recorded sides and the basis
  limitation, and recorded the same accepted state.
- After a full app restart, both findings still showed **Samþykkt**, version 1,
  and the same decision. `native-restart.json` records `ok: true`.

### 4.4 Deterministic assistant

The actual app answered “Hversu margir samanburðir voru gerðir?” offline:

> Engir samanburðir eru skráðir í gildandi niðurstöðu. Það staðfestir ekki að
> teikningasafnið sé gallalaust. Auk þess luku 2 samanburðir á
> opnunareiginleikum (2 ólík tegund/eiginleiki) á sama mæligrunni; þeir eru
> þekjuathuganir en ekki vistaðir teikningasamanburðir.

This is consistent with the Results coverage and the PDFs: 0 persisted drawing
comparisons, 2 same-basis opening-property checks / 2 claims.

### 4.5 Native Save As

Dedicated native journey (`native-reports.json`, actual Save As dialog):

| Report | Pages | Bytes | Facts |
|---|---:|---:|---|
| Management | **5** | 152 408 | management header, opening coverage, “2 samanburðir”, Icelandic text, no mojibake |
| Detailed | **9** | 244 396 | detailed header/limitations, opening coverage, “2 samanburðir”, Icelandic text, no mojibake |
| Cancel | — | — | dialog `cancelled`; “Skýrslugerð var hætt; engin skrá var búin til”; button re-enabled |

The integrated probe also saved both report kinds (`cr12-probe-management.pdf`
152 411 bytes and `cr12-probe-detailed.pdf` 244 398 bytes), verified the
in-app save notice and “Opna skýrslu”, and captured the cancel notice. It
reported 0 console, page and request failures.

The native Save As used only `%TEMP%\kilo\cr12\reports`; the path guard refuses
anything outside a disposable root containing `cr12`. The OS Save As dialog was
driven through Windows UI Automation; the app itself was never given a
client/installed output path.

### 4.6 Native limitations

- The automated Save As helper is sensitive to an existing target file (Windows
  overwrite prompt) and to a stale modal left by a previous harness run. The
  authoritative evidence was collected with fresh target names and a clean app
  process. This is a harness limitation, not a product finding; the dedicated
  cancel test re-enabled the button immediately.
- The native evidence contains synthetic fixture identifiers only; no client
  drawing or screenshot is stored in the repository.
- The installed 0.9.5 / PILOT 0.5.3 and a packaged installer were not exercised.

---

## 5. Multi-collection and performance evidence

### 5.1 Multi-collection

Counts: `CONSTRUCTION_REVIEW_12_INTEGRATION_EVALUATION.md` and
`snapshots/construction_review_12/multi_collection.json` (sanitized counts).

### 5.2 Source-side timings

Measured on disposable database copies on an otherwise idle local Windows host,
no provider/network, source Python 3.12. Median of the stated runs.

| Path | Result |
|---|---|
| 75-page architectural, R-J3 only | 0.294 s |
| 75-page architectural, R-J4 only (source PDF reread) | **1.359 s** (median; ≈1.07 s more than R-J3) |
| 75-page architectural, full detection (all rules) | 1.226 s |
| 75-page contract + issue grouping | 0.312 s; 231 KB contract JSON |
| 75-page management report | 0.84 s; 5 pages; 141 KB |
| 75-page detailed report | 1.38 s; 8 pages; 232 KB |
| 116-sheet contract + issue grouping | 2.254 s; 1.14 MB contract JSON |
| 116-sheet detailed report with evidence | **32.96 s**; 167 pages; 9.5 MB |

The R-J4 source reread is bounded to the schedule/`GATMÁL` pages and is a small
fraction of a full review. Evidence on/off made no material difference for the
75-page architectural report because its findings carry no rendered source
crops; the 116-sheet detailed report is the largest measured reporting cost.

### 5.3 Native interaction timings

Actual Tauri/WebView2 source app, isolated roots:

| Interaction | Result |
|---|---|
| Architectural Results load (75 pages, 8 findings) | **3.69 s** |
| 116-sheet Results load (116 pages, 38 findings) | **5.30 s** |
| Deterministic assistant answer | **2.97 s** |
| Open a finding and load its review detail | **81 ms** |

No console, page or request failures were observed. A 200-sheet workload and a
cold local-OCR run were not measured; CR12 does not extrapolate them.

Raw evidence: `performance.json` (source-side) and
`native-performance.json` (interaction), plus `suite-isolated.json`,
`native-acceptance.json`, `native-reports.json` and `native-restart.json`.

---

## 6. Honest boundaries

- No independent adversarial review of CR12 was performed.
- The full suite result is only the isolated per-file runner; the historical
  long-lived single-process access violation is not fixed.
- OCR-specific and installed/frozen GUI coverage is not part of CR12.
- Evaluation is non-blind; no untouched real family is available.
