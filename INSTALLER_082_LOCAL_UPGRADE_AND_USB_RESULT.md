# Installer 0.8.2 — local upgrade and USB delivery result

**Date:** 2026-10-29
**Task:** deployment and functional smoke test only (no development phase, code review, security audit, rebuild, push, merge or public release).
**Result status:** local installed operation **PASS**; USB delivery **PASS**.
**Verification type:** self-verified deployment smoke test. This is not an independent review or certification.

**Scope compliance:** no repository source, build, installer, engine or packaging file was modified; no rebuild, commit, push, merge or public release was performed. This report is the only repository file added. The smoke-test projects and their databases are application state under `%LOCALAPPDATA%`, not source changes.

---

## 1. Artifact verification

| Item | Result |
|---|---|
| Installer | `dist\phase6c\release\Teikningayfirferd-Setup-0.8.2-x64.exe` |
| Expected SHA-256 | `3EFD228332DDA2B1A3BC6460773660AAA268C98F90F41F889C9FDE72B1B09D7B` |
| Actual SHA-256 | `3EFD228332DDA2B1A3BC6460773660AAA268C98F90F41F889C9FDE72B1B09D7B` |
| Installer size | 337,998,843 bytes |
| Upgrade package | `dist\handoff\installer-0.8.2-upgrade-from-0.8.0` |
| Package manifest | `SHA256SUMS.txt` and `HANDOFF_MANIFEST.json` verified |
| Package verification | **24 PASS, 0 FAIL** (`VERIFY_PACKAGE.ps1`) |
| Package files | 25 files, 1,018,384,132 bytes |

The package includes the 0.8.2, 0.8.1 and 0.8.0 installers, all fixtures, Icelandic upgrade documents, backup/check scripts and the checksum manifest.

**Artifact verification: PASS.**

---

## 2. Pre-upgrade state

| Item | Observed |
|---|---|
| Installed product | `Teikningayfirferð` |
| Installed version | **0.8.0** |
| Publisher | `BIM Drawing Analysis` |
| Install location | `%LOCALAPPDATA%\Teikningayfirferð` (per-user) |
| User data root | `%LOCALAPPDATA%\Teikningayfirferd` |
| Registered projects | 13 |
| Project databases | 15 |
| Separate product | `Teikningayfirferð DEV 0.5.3`, distinct install; not touched |

Installation identity matched the expected product and version. No stop condition applied.

### Backup

Created with the documented `PRE_UPGRADE_BACKUP.ps1`:

`C:\Users\goe\Teikningayfirferd-backup-20261029-003913`

| Backup item | Result |
|---|---|
| State files copied | 2,840 data/state files (plus `BACKUP_INFO.txt` and `BACKUP_SHA256.txt`) |
| State bytes | 626,654,384 bytes |
| Databases | 15 |
| SQLite sidecars | 24 |
| Hash verification against live data | **0 mismatches** |
| Included | projects, project databases, reviews/notes, settings, V2 authorization state, empty credentials directory |

No encrypted credential store was present: the credentials directory was empty and Windows Credential Manager had no `Teikning`/`BIM`/`DeepSeek` target. The provider key was supplied through the environment and was not stored in the data root.

### Database integrity before upgrade

All 15 pre-existing databases passed `PRAGMA integrity_check` on isolated copies (live files untouched). At the pre-upgrade check, 13 of the 15 were schema `user_version=18` and two legacy project databases were schema `9`; both legacy databases were integrity-clean and were not migrated. After the three smoke-test projects, 16 of 18 databases are schema `18` and the same two legacy databases remain schema `9`.

**Pre-upgrade state: PASS.**

---

## 3. Upgrade procedure

The installer was run interactively. No silent/quiet `/S` installation was used.

1. The NSIS maintenance page was reached. Its first UI action opened the **uninstall** confirmation. That uninstaller was cancelled with **„Hætta við“** before any removal. No uninstall ran and no application files or user data were deleted.
2. The installer returned to the maintenance page. **„Ekki fjarlægja“** (do not uninstall) was selected and verified (`checkstate=1`).
3. The existing install directory `%LOCALAPPDATA%\Teikningayfirferð` was retained.
4. Installation proceeded in place; the installer completed and exited.
5. Post-install check (`CHECK_UPGRADE.ps1`) passed for product version and data-root/database presence. Provider-call evidence comes separately from the run databases and the network check (section 6.4).

No application data was deleted, no source PDF was modified, and no frozen-engine file was manually replaced.

**Upgrade procedure: PASS.**

---

## 4. Final installed identity

| Item | Result |
|---|---|
| Product | `Teikningayfirferð` |
| Version | **0.8.2** |
| Registry `DisplayVersion` | **0.8.2** |
| Executable `ProductVersion` / `FileVersion` | **0.8.2** |
| Publisher | `BIM Drawing Analysis` |
| Install location | `%LOCALAPPDATA%\Teikningayfirferð` |
| Application SHA-256 | `22E699727EA18CA50D0F2E6D3D2608998A770604ADA90A23973544635B73D8EF` |
| Engine `engine\bim_bridge.exe` SHA-256 | `ED6C8450F0A8D129890D90D483241F63E98168ED3BB2B716668ED4B770CD54D0` |
| OCR qualification marker | Present (`...\ocr_models\QUALIFICATION_AUTHORIZED`) |
| OCR models | Approved manifest present (`ppocrv6-small-onnx-rapidocr-3.10.0`) |
| Installed GUI version display | **0.8.2** („Útgáfa forrits“) |

**Engine-level version: PASS. GUI-level version: PASS.**

---

## 5. User-data preservation

| Check | Result |
|---|---|
| Pre-existing project count | 13 |
| Post-test project count | 16 (13 preserved + 3 smoke-test projects) |
| Pre-existing databases | 15 |
| Current databases | 18 (15 preserved + 3 smoke-test databases) |
| Pre-existing database main files | Byte-identical to backup, except one database whose SQLite WAL was checkpointed by normal app startup |
| Checkpointed database | Logical content identical in **all 48 tables** (row-by-row digest comparison) |
| SQLite WAL sidecars | 24 pre-upgrade sidecars were checkpointed/removed by normal app open/close; no logical data loss |
| `settings.json` | Byte-identical to backup |
| V2 authorization state | Byte-identical to backup |
| Project registry | `projects.json` changed only to add the 3 new smoke projects |
| Accepted review data | 5 pre-existing project databases with accepted findings remain present and unchanged |
| Source drawings | 44 PDFs, no files newer than test start, no extra files written to the source folder |
| Current integrity | 18/18 databases `integrity_check=ok` |

**User-data preservation: PASS.**

---

## 6. Engine-level smoke tests

### 6.1 17184 historical drawing set (native + local OCR)

Project created through the installed GUI from the 17184 drawing folder (44 PDFs, 7.7 MB), manual metadata, project number `17184`. A full local review was run through the installed app.

| Metric | Result |
|---|---|
| Run | `run-20261029-010747-ff6a8d53` |
| Status | `completed` |
| PDF inputs / pages | 44 / 44 |
| Drawing identities | **44** |
| Distinct identifiers | **44** |
| Missing identifiers | **0** |
| Identity source | titleblock, filename+titleblock agreement |
| Identity confidence | 1.0 (all 44) |
| Native dimension annotations | **442** |
| OCR-required pages | 4 |
| OCR completed with usable text | 4 / 4 |
| OCR regions read | 4 / 4 |
| OCR engine | RapidOCR 3.10.0 |
| OCR model manifest | `ppocrv6-small-onnx-rapidocr-3.10.0` |
| Deterministic findings | **1** (`R-H1`, C10.031 prefix inconsistency) |
| Saved comparisons | 0 |
| Provider responses / usage / tasks | **0 / 0 / 0** |

The 44 identities are all resolved and distinct. The single `R-H1` finding is the expected advisory anomaly for `C10.031` in a predominantly `C50` set. This matches the packaged expectation: 44/44 identities, 442 native measurements, 1 `R-H1`, 0 comparisons.

### 6.2 `fixtures\03-ocr` (image-only OCR comparison)

| Metric | Result |
|---|---|
| PDFs / pages | 2 / 2 |
| Identities | 2 (`...A41`, `...A42`), 0 ambiguous, 0 unresolved |
| OCR-required pages | 1 |
| OCR completed | 1 / 1 |
| OCR regions read | 1 / 1 |
| OCR result | `550`, confidence **0.99999** |
| OCR-supported V1 comparison | **1** (width) |
| Native V1 comparison | 1 (depth) |
| Total saved comparisons | 3 (2 V1 + 1 V2) |
| Deterministic findings | 2 (`conflicting_dimension`, width and depth) |
| Provider responses / usage / tasks | **0 / 0 / 0** |

The GUI explicitly reports `OCR-gögn í deterministic V1 samanburði: 1` and `ÓVISS UTANAÐKOMANDI BEIÐNI: 0`. The checklist's “1 local OCR comparison” is met by the OCR-supported width comparison; the depth comparison is native-only.

### 6.3 `fixtures\04-ocr-verkis` (image-only, rotated and mixed precedence)

| File | Identity | Origin | Result |
|---|---|---|---|
| `native-a.pdf` | `T-101` | native | project `99999`, resolved |
| `scan-b.pdf` | `T-101` | OCR titleblock, fused text | project `99999`, **no ambiguity** |
| `rotated-native.pdf` | `T-101` | native, rotated page | project `99999`, resolved |
| `mixed-native-titleblock.pdf` | `T-101` | **native** titleblock | native wins over OCR, resolved |

| Metric | Result |
|---|---|
| PDFs / pages | 4 / 4 |
| Identities | 4 (all `T-101`), 0 ambiguous, 0 unresolved |
| Project number | `99999` on all four pages |
| OCR-required pages | 3 |
| OCR completed with usable text | 2 |
| OCR regions read | 8 / 27 |
| Detection rules completed | 9 |
| Saved comparisons | 0 |
| Findings | 1 (`R-E1`, four sheets share `T-101`) |
| Provider responses / usage / tasks | **0 / 0 / 0** |

The duplicate-identifier `R-E1` finding is expected for four representations of the same `T-101` drawing. The GUI truthfully reports **„Hlutþekja — verkfræðileg yfirferð er ekki lokið“**, with 9 recorded limitations and 1 open V2 question. This is a coverage limitation, not an identity or precedence failure.

### 6.4 No external provider activity

Across all three smoke-test projects:

- `visual_model_responses = 0`
- `visual_usage = 0`
- `visual_tasks = 0`
- No non-loopback TCP connections were observed for the app or engine.
- The GUI reported `ÓVISS UTANAÐKOMANDI BEIÐNI: 0`.
- The detailed PDF reports `DeepSeekþjónusta: Ekki notuð` and `Staðfest utanaðkomandi svör: 0`.

A DeepSeek key was present in the environment, but it was not used. No AI-assisted provider action was authorized or performed.

**Engine-level native/OCR/mixed tests: PASS.**

---

## 7. GUI-level smoke tests

### 7.1 Results and coverage

The installed GUI showed the expected results for all three runs:

- **17184:** 44 drawings, 44/44 pages assessed, 44 identities resolved, 442 native measurements, 4 OCR pages, 4/4 OCR regions, 1 finding. Coverage label: **„Full lesþekja; niðurstöður til yfirferðar“**. V1: `Lokið`. V2: `Ófullnægjandi gögn` with 43 open questions. Overall status: `Lokið með annmörkum`.
- **03-ocr:** 2 identities, 1/1 OCR region, 1 OCR-supported V1 comparison, 2 saved V1 comparisons, 3 total comparisons, 2 deterministic findings, external requests 0.
- **04-ocr-verkis:** 4 identities `T-101`, 0 ambiguous, 0 unresolved, 1 duplicate-identifier finding, partial coverage truthfully displayed.

The partial-coverage wording is accurate: V2 engineering analysis remains open and is not presented as a completed full engineering review.

### 7.2 PDF reports

Both PDFs were saved through the **installed GUI's native Save As dialog**:

| Report | Pages | Bytes | SHA-256 |
|---|---:|---:|---|
| Management (`17184-stjornendayfirlit.pdf`) | 5 | 194,778 | `37DCDA02853E82932A5E8327CC7C50B029673370EF0DAB16A2AD51949EB6CF84` |
| Detailed (`17184-itarleg-greinargerd.pdf`) | 41 | 1,675,799 | `FEDDB989690474901F9AEF67B7976A12D4739295577374596C98ADF6DC38164B` |

Content verification:

- Management report: 44 PDFs / 44 pages, 44 identities, 442 native measurements, 4 OCR pages/4 completed, 1 `R-H1`, external requests 0.
- Detailed report: 41 pages, 44 identities, 442 native measurements, `C10.031` finding, OCR-supported evidence section, `DeepSeekþjónusta: Ekki notuð`, `Staðfest utanaðkomandi svör: 0`, and the statement that all analysis is local.

### 7.3 Restart and persistence

The installed app was closed and restarted. After restart:

- All 16 projects were listed, including the three new smoke projects.
- The 17184 project still showed **44/44 pages assessed**, **44 identities resolved**, **442 native measurements**, and **4 OCR pages/4 completed**.
- The 03 and 04 projects and their saved comparisons/findings remained present.
- Installed version remained 0.8.2.

**GUI-level results/coverage/PDF/restart: PASS.**

---

## 8. USB delivery

| Item | Result |
|---|---|
| Removable device detected | USB disk 1, `General UDisk USB Device`, 15,726,735,360 bytes, FAT32 |
| Drive letter | **D:** (detected from the removable disk → partition → logical disk mapping; not assumed) |
| Destination | `D:\Teikningayfirferd-0.8.2-Upgrade-2026-10-29` |
| Files copied | 25 |
| Bytes copied | 1,018,384,132 |
| Package manifest on USB | **24 PASS, 0 FAIL** |
| Source-vs-USB hash comparison | **25/25 identical, 0 mismatches** |
| 0.8.2 installer SHA-256 on USB | `3EFD228332DDA2B1A3BC6460773660AAA268C98F90F41F889C9FDE72B1B09D7B` |
| Existing `0.7.9` installer | Preserved at `D:\Teikningayfirferd-Setup-0.7.9-x64.exe` |
| Existing `0.8.0` package | Preserved at `D:\Teikningayfirferd-0.8.0-Upgrade\` |
| Existing `0.8.1` package | No separate 0.8.1 package existed at the USB root; the verified 0.8.2 package includes the 0.8.1 installer |
| Delivery note | `D:\Teikningayfirferd-0.8.2-Upgrade-2026-10-29\USB_DELIVERY_NOTE.txt` |

**USB delivery: PASS.**

---

## 9. Remaining limitations and unverified items

1. **V2 engineering analysis is not fully closed.** 17184 has 43 open V2 questions, 03 has 3, and 04 has 1. The GUI/PDF correctly present this as partial/limited coverage. This is expected V2 human-review behavior, not a local native/OCR failure.
2. **04 fixture OCR coverage is partial:** 3 pages required OCR, 2 completed with usable text, 8/27 regions read. All four identities still resolved, including the OCR-only scan page with no ambiguity, and the mixed page selected the native titleblock.
3. **17184 OCR was identity-only:** 4 image-only titleblock pages were OCR-read (4/4 regions); they did not add dimension measurements. OCR dimension comparison was exercised by the 03 fixture.
4. **Native Save As dialogs were driven with Windows UI Automation**, not by hand. The actual installed GUI and its native dialogs were used; the file contents were verified afterward.
5. **No independent review or certification** of this deployment result. The result is self-verified.
6. **Authenticode signature was not separately evaluated.** Artifact integrity was verified by SHA-256 and the package manifest.
7. **AI-assisted/provider path was not exercised** (out of scope; no content-bound consent was requested). No external calls occurred.
8. **No clean Windows VM/profile test** and no uninstall/reinstall test were performed; this was an in-place upgrade on the existing installation.
9. New smoke findings were intentionally left unreviewed; the task did not request human review decisions.

---

## 10. Final decisions

### Local installed operation: **PASS**

All requested local smoke checks passed: version 0.8.2, preserved projects/reviews, 17184 metadata creation, 44/44 identities, 442 native measurements, local OCR on image-only pages, mixed native/OCR precedence, truthful results/coverage, both PDFs saved through the installed GUI, restart persistence, and zero external provider calls. The limitations in section 9 are recorded and are consistent with the application's truthful partial-coverage reporting.

### USB delivery: **PASS**

The full verified 0.8.2 upgrade package was copied to a new USB directory. The package manifest passed 24/24, every copied file matched the source by SHA-256, and the 0.8.2 installer hash matched the expected value. Existing 0.7.9 and 0.8.0 material was preserved.
