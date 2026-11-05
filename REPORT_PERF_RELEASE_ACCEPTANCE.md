# REPORT-PERF-1 — 0.9.4 review, release and USB acceptance (2026-11-05)

## Verdict

**0.9.4 is built, installed over MAIN 0.9.3, verified and delivered to the
connected USB.** The release is the newest fully integrated build and is the
intended technical-drafter handoff. It is **unsigned** and intended for a
controlled local pilot, not general signed distribution.

This is a builder self-acceptance plus a separate subagent adversarial review of
the bounded optimization. It is **not** an external independent review, human
certification or release certification.

## 1. Bounded review of `Fonts.width`

The production change (`9a9ec79`) replaces repeated PyMuPDF
`Font.text_length` calls with cached per-code-point glyph advances summed and
multiplied once by the font size. The measured string, font selection and line
breaking are unchanged.

A separate adversarial subagent reviewed the committed diff and the installed
PyMuPDF 1.27.2.3 implementation. It confirmed that `text_length` and
`glyph_advance` use the same encode/advance call and the same summation order,
and returned **PASS for the bounded production change** while identifying
evidence gaps. Those gaps were corrected in `b92862b`:

- explicit test that the cache key includes regular/bold style;
- explicit test that the sanitize path measures sanitized, not raw, text;
- explicit test of the defensive per-character `text_length` fallback;
- tests for `None`, empty, combining and astral text;
- committed exhaustive probe
  (`snapshots/report_perf1/tools/equivalence_probe.py`): every BMP code point,
  astral samples, 40,000 randomized strings and long strings to 50,000
  characters, base-14 and Arial — **342,304 measurements, 0 mismatches, worst
  absolute delta 0.0**;
- strengthened A/B comparator and a fresh A/B run: text layout
  (bbox/origin/font/size/colour), decoded images, full drawing properties and
  rendered page pixels are identical for management/detailed × default/Verkís;
  bytes are identical except PyMuPDF's random trailer `/ID`;
- corrected unsupported documentation claims and a whitespace defect.

`test_report_performance.py` now has 20 passing tests. The full focused report
set passed **96/96**.

## 2. Release identity

| Item | Value |
|---|---|
| Version | **0.9.4** |
| Channel / mode | release / installed |
| Source commit | `bc3d4332d52e5ca23e2084ad7cbfbedcfe46df5a` |
| Source dirty | false |
| Built at (UTC) | 2026-11-05T16:52:11Z |
| Installer | `Teikningayfirferd-Setup-0.9.4-x64.exe` |
| Installer bytes | 342,716,014 |
| Installer SHA-256 | `CE2C17CE360391922C2903EEA3D97E355D00300CD642DE7034DBD5A8CF349B08` |
| Main exe SHA-256 | `C41C3742FD3B13B22AC96C67F4FBECAFCE47F311D920A2F1BE335F6EB44B5826` |
| Engine SHA-256 | `C729364C1D90358858BE51AD06BE946D9FACE06C608144E33E94AE4513692176` |
| Engine files | 128 |
| OCR | RapidOCR 3.10.0 / ONNX Runtime 1.31.0 CPU; 3 verified models; `QUALIFICATION_AUTHORIZED`, marker `0173A4DB…`; composite `8300A3F6…` |
| WebView2 | offline installer 1.3.307.15 (`62863F0F…`, valid Microsoft signature) |
| Signature | **NotSigned** |

Manifest: `dist/phase6c/release/build-manifest-0.9.4.json`.
Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.9.4-x64.exe`.

## 3. Test and gate results

- Focused report suite: **96 passed** (`test_report_performance.py` 20).
- Bridge/review/assistant regression set: **206 passed, 1 skipped**.
- Desktop: typecheck, layout, analysis, analysis-copy, assistant,
  assistant-context, assistant-state, review-status, review-list,
  review-multiselect, bulk-review, wizard, localization and state — **passed**.
- Rust: **173 unit + 3 integration passed, 1 ignored**.
- Packaging: release-publish, qualification, toolchain, installer-hooks and
  save-as-guard passed. `workspace_paths.tests.ps1` retains the documented
  pre-existing 3 failures for the stale mojibake sibling folder; no product
  failure.
- Defender: installer, installed main exe and installed engine scanned with
  `MpCmdRun -ScanType 3` — **no threats**, no exclusion added.
- Full single-process Python suite did **not** complete in the bounded window
  (the documented long-lived CPython stall). It is **not** reported as a pass.
- Fresh-process per-file suite: **244 files, 2,930 passed, 4 skipped, 1 failed,
  0 errors**; one real-OCR file hit the runner's 240 s cap. The single failure is
  the known pre-existing
  `test_detection.py::test_package_has_no_network_or_ai_imports` audit
  (`run_liveness.py: socket`); the rest of that file passes 14/14. Neither is a
  REPORT-PERF-1 regression. Artifact:
  `snapshots/report_perf_release/isolated-suite.json`.

## 4. Backup and per-user upgrade

Before installation:

- Data backup:
  `%LOCALAPPDATA%\Teikningayfirferd-backup-0.9.3-20261105-161649`
  — 2,855 files, 664,622,826 bytes, 18 SQLite databases, all integrity checks
  `ok`, composite `00da6ddb…`.
- Application backup:
  `%LOCALAPPDATA%\Teikningayfirferð-backup-0.9.3-20261105-161649`
  — 131 files, 326,742,198 bytes; main exe `2F747D73…`, engine `DB7FB607…`.
- 0.9.3 installer remains in `dist/phase6c/release` and in the archived USB
  delivery.

Installation used the standard per-user NSIS path, no elevation, exit code 0.

## 5. Installed verification

- Windows registry `DisplayVersion` = **0.9.4**; exe file/product version =
  **0.9.4**.
- Installed hashes match the manifest exactly (main exe and engine).
- MAIN data after upgrade: 2,855 files, 664,622,826 bytes, 18 databases, all
  integrity checks `ok`, composite `00da6ddb…` — **byte-identical to the
  pre-upgrade scan**. Counts unchanged: 18 runs, 161 findings, 542 visual
  findings, 8 review events.
- OCR: `ocr-status --offline-full-review` reports
  `state=available`, `qualification_authorized=true`,
  `models_verified=true`, `backend_available=true`, three models and the
  approved composite digest.
- Review contract on an existing synthetic MAIN project (read-only):
  contract 1.32.1, 2 findings, 1 accepted / 1 unreviewed, 12 comparisons,
  engineering coverage `complete`, provider accounting present.
- Deterministic assistant on the same project: intent `findings.accepted`,
  answer “1 athugasemd hefur verið samþykkt…”, matching persisted state; the
  source-verification warning is truthful because the source is unavailable.
- Provider activity: 0 `visual_model_responses` in the checked synthetic
  project; no external request was made by these checks.

## 6. Installed detailed-report performance and equivalence

Same disposable 38-finding synthetic fixture, same options
(`scope=all`, history, detailed/default):

| Engine | Runs (s) | Mean | Pages | Evidence images |
|---|---|---:|---:|---:|
| installed 0.9.3 (backed up) | 22.497 / 19.298 / 18.575 | 20.123 | 82 | 76 |
| installed 0.9.4 | 5.635 / 5.717 / 5.569 | **5.640** | 82 | 76 |

Speed-up: **3.57×**. Management report in 0.9.4: 6 pages, 4 evidence images,
1.621 s.

The 0.9.3 and 0.9.4 generated detailed PDFs were compared directly:

- 82/82 pages;
- bytes identical except the random PDF trailer `/ID`
  (`bytes_identical_except_document_id=true`);
- page text, text layout, placed images, full drawings/markers and rendered
  page pixels all identical.

Artifacts: `snapshots/report_perf_release/installed-report-performance.json`,
`installed-pdf-equivalence-0.9.3-vs-0.9.4.json`.

## 7. Installed UI check

The installed 0.9.4 app was launched against an isolated synthetic fixture
(`BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` / `WEBVIEW2_USER_DATA_FOLDER`), not
MAIN data. Observed:

- target `http://tauri.localhost/`, title `Teikningayfirferð`;
- two projects visible; selected project showed 38 findings, 19 reviewed,
  18 needing review and 2 comparisons;
- OCR availability message present;
- report card present; generate clicked, busy label `Bý til skýrslu…`, maximum
  event-loop gap 65.6 ms; no console errors.

**Native Save As in the installed 0.9.4 UI is NOT VERIFIED in this check.** The
native dialog opened, but the automated address/file-name interaction did not
take effect, so no report was written through the UI. The installed engine
report builder was verified separately and produced the 82-page and 6-page
reports above. The 0.9.3 installed acceptance verified native Save As, and the
report/UI code path is unchanged in 0.9.4; nevertheless this check does not
claim it.

## 8. Python suite coverage

The single-process full suite was not completed. A fresh-process per-file run
(`bim_review_engine/tools/run_suite_isolated.py`, 240 s per file) completed all
244 files in 1,796 s: **2,930 passed, 4 skipped, 1 failed, 0 errors**.
`tests/test_ocr_stage3_real.py` hit the per-file cap (`timed_out=true`) and is
not counted as a pass. The one failure is the known pre-existing
`test_detection.py::test_package_has_no_network_or_ai_imports` audit
(`run_liveness.py: socket`); the same file passes its other 14 tests. The
result is recorded in `snapshots/report_perf_release/isolated-suite.json` and
must not be reported as a single-process full-suite pass.

## 9. USB delivery

The USB was identified by device identity, not an assumed letter:

- disk 1, `General UDisk`, serial `2510221753106700621811`, bus USB, removable;
- volume `D:`, FAT32, 15,713,239,040 bytes.

Delivered to `D:\Teikningayferd-0.9.4`:

| File | Bytes |
|---|---:|
| `Teikningayfirferd-Setup-0.9.4-x64.exe` | 342,716,014 |
| `LEIDBEININGAR_IS.md` | 5,975 |
| `THAKMARKANIR_IS.md` | 7,966 |
| `BUILD-INFO.json` | 1,634 |
| `SHA256SUMS.txt` | 104 |

The installer was hashed **from the USB**:
`CE2C17CE360391922C2903EEA3D97E355D00300CD642DE7034DBD5A8CF349B08`
— exact match to the build output. `D:\NYJASTA_UTGAFAN_0.9.4.md` marks the new
version as the intended handoff.

The old `D:\Teikningayferd-0.9.3` folder was verified
(`91D10699…`, 5 files, 342,724,763 bytes), archived locally to
`%LOCALAPPDATA%\Teikningayfirferd-USB-archive\Teikningayferd-0.9.3-20261105-171418`
with the installer hash re-verifed there, and only then removed from the USB.
`D:\Teikningayferd-0.9.2` and `D:\Forritun` were preserved.

The volume cache was flushed and the device ejected; `D:` was no longer
accessible and disk 1 reported `No Media`. Artifact:
`snapshots/report_perf_release/usb-verification.json`.

## 10. Limitations and NOT VERIFIED

- Native Save As through the installed 0.9.4 UI was not automated successfully
  in this check (see §7). The installed engine report path was verified.
- The single-process full Python suite was not completed (documented stall).
- The 44-sheet and 116-sheet real collections were not re-analysed in this
  release check.
- Real OCR inference was not re-run; OCR availability/model verification was
  checked, and the prior 0.9.3 installed OCR evidence is preserved.
- Performance is measured on a synthetic 82-page fixture; times vary by machine
  and data.
- The build is unsigned and is not approved for general signed distribution.
- This is not an external independent review, human certification or release
  certification.

## 11. Final state

- MAIN: installed **0.9.4**, exact manifest hashes, data preserved.
- USB: **0.9.4** installer, instructions, limitations and checksum verified from
  the device; old 0.9.3 archived and removed; USB safely ejected.
- Source: `bc3d433` (build commit) plus this documentation successor commit.

Verdict: **READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT (unsigned); NOT READY
FOR GENERAL SIGNED DISTRIBUTION.**
