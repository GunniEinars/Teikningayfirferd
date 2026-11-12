# CONSTRUCTION REVIEW-20 — NATIVE WINDOWS ACCEPTANCE

Status: the actual Tauri/WebView2 debug source app was exercised on an isolated
disposable root. The installed/frozen 0.9.x shell was not used. Unreleased; not
independently reviewed.

## 1. Isolation and target verification

- Launcher: `npm run tauri dev` and, after restart, the built debug executable
  `C:\Users\goe\Build\bim-target\x86_64-pc-windows-gnu\debug\bim-teikningar.exe`.
- Isolated roots:
  - `BIM_APP_ROOT=%TEMP%\kilo\cr20_gui\app`
  - `BIM_ENGINE_DATA_ROOT=%TEMP%\kilo\cr20_gui\engine`
  - `WEBVIEW2_USER_DATA_FOLDER=%TEMP%\kilo\cr20_gui\webview2_r3` / `_r4` / `_r5`
  - `BIM_BRIDGE_SCRIPT=<repo>\desktop\bridge\bim_bridge.py`
  - `BIM_V2_DEV=1` for the local V2 engineering layer
- CDP target verified as `http://127.0.0.1:1420/` with title
  `Teikningayfirferð`; no arbitrary browser tab was used.
- No provider, API key, OCR backend, installed MAIN/PILOT/USB data or production
  database was touched.

## 2. Fresh folder-to-review

An initial project was created while `BIM_V2_DEV` was unset. The wizard then
started a **grunn** (basic reading) run, not a full review: it produced 3
findings and 0 comparisons and the project card correctly said the full review
had not been run. That is the expected basic path, not a failed full review. The
V2 local full-review path was enabled with `BIM_V2_DEV=1` and exercised on a
second project, described below.

1. The project wizard was opened from the actual **Nýtt verkefni** button.
2. The native **Select Folder** dialog was identified by process
   `bim-teikningar`, its path was set with Win32 `WM_SETTEXT` and the Select
   Folder button was clicked with `BM_CLICK`.
3. The wizard registered the copied 44-sheet real structural C50 source:
   **44 PDFs, 7.7 MB, 44 pages**.
4. The metadata read produced the known mixed-project ambiguity (two project
   names, `17184` vs `03076`, `Burðarvirki` vs `JARÐVINNA`); the wizard showed
   the conflict instead of silently choosing one. Values were selected and the
   project was created.
5. The wizard started the local V2 full review
   (`analysis_mode=v2_engineering`, `offline_full_review=true`, OCR requested).
6. OCR was unavailable in this source environment; four pages were reported as
   OCR-limited, not silently read.
7. The run completed: **44/44 pages, 18 comparisons, 18 equal, 0 different, 7
   findings** (3 deterministic rule findings + 4 printed-project-number
   inquiries), 21 limitations, V1 engineering completed, V2 engineering
   **not applicable**.
8. Run id: `run-20261110-020650-f47ac4a5`.

The V2 visual/comparison stage emitted a transient
`Skrefið „Myndgreining og samanburður teikninga“ mistókst` message because the V2
planner found **0 eligible V2 comparison tasks** on this native-only set. The
final persisted status is `Lokið` with V2 `Á ekki við`; the V1 comparison is the
authoritative engineering result. This status transition is recorded as a
remaining presentation limitation, not as a clean V2 pass.

## 3. Results and comparison inspection

- Results header: 18 comparisons, 18 equal, 0 different, 10 distinct value
  claims; `type_level: 13`, `cross_page_grid_system: 5`.
- The first comparison detail was opened through the actual **Skoða samanburð**
  control:
  - `Samanburður #1`, equal, `native_mark_association_candidate`,
    method `dimension_consistency 1.7.0`, point location.
  - `TYPELEVEL:HEB160`, property
    `Málsett þverbreidd við prentað prófílsmerki`.
  - Source `C50.137`, target `C50.138`, **190 mm = 190 mm**.
  - Identity scope: **type level, not a single physical object**.
  - Correspondence basis:
    `member_profile_designation+dimension_line_association`.
  - Both PDF panes rendered with the recorded source/target annotations.
- The comparison is not a view-to-view correspondence and does not claim a
  physical-instance identity.

## 4. Review decision and restart persistence

- An R-I1 finding (`Sama mælda bil er víddarmerkt með ólíkum gildum`, C50.344,
  80 mm vs 140 mm) was opened in the actual review workspace.
- The finding had a confirmed source drawing, a precise point location, the
  mechanical evidence and the explicit limitation that it is an inquiry, not a
  confirmed defect.
- **Staðfesta sem raunverulega athugasemd** was clicked and the review was saved.
  The resulting status was `Samþykkt`, review version 1, reviewer `STOFA\goe`,
  with an append-only history row.
- The app was restarted with a fresh WebView2 profile. The same run was loaded:
  **18 comparisons, 18 equal, 7 findings, 6 needing review, 1 reviewed and
  accepted; R-I1 still accepted**. The review decision persisted.

## 5. Assistant

Question: **Hversu margir samanburðir voru gerðir?**

Answer (deterministic, offline): **„Skráðir eru 18 samanburðir í gildandi
niðurstöðu: jafnir: 18. Þær byggja á 10 ólíkum gildisviðföngum.“**

The assistant also showed `Samhengi: samanburður #1` and the comparison context
was clearable. No network, API key or model call was used.

## 6. PDF reports through native Save As

The actual report form was used with the default neutral template and the
`Allar niðurstöður` scope. The native Save As dialog was identified by window
title `Save As`; the file name edit was set with Win32 `WM_SETTEXT` and the Save
button was invoked with `BM_CLICK`.

| Report | Pages | Bytes | SHA-256 |
|---|---:|---:|---|
| Management (`Stjórnendayfirlit`) | 9 | 367,193 | `F06F6290EF1C7021DAEDCE647DB3F72B41DDF6EBFFEF4056DA1D1C1A6610BF3E` |
| Detailed (`Verkfræðileg greinargerð`) | 70 | 5,479,328 | `4A1D7B6780C880A7317EFD06C18483EAED50546EDB177ABECBC73990C7BFCEDA` |

Both reports contain the run id, 44 drawings/pages, 7 findings, 18 comparisons and
10 claims; the detailed report also contains the `type_level` comparison scope.
The management report's `has_type_level` text probe was false because that label
is not printed in the management variant; the counts and the type-level
comparisons are still present in its data tables. This is a presentation
limitation, not a data difference.

## 7. Repeat-run idempotence

The production `detect` step was re-run on the same persisted UI run with
`--native-dimension-comparison`:

- `comparisons_inserted=0`, `comparisons_deduplicated=18`;
- `findings_inserted=0`, `findings_refreshed=4`,
  `duplicate_findings_avoided=4`;
- the same 13 type-level + 5 grid equal comparisons and the same 4
  project-identity inquiries remained.

Source freshness and the source hash registration were preserved. A full second
UI re-run was not needed because the production step itself is the authoritative
idempotence boundary.

## 8. Not verified

- The installed/frozen 0.9.x shell and native Save As from the installed
  application.
- A genuine installed upgrade.
- A second real professional project from a different producer.
- A V2 comparison materialization on a corroborated native chain.
- The DEV dimension-evidence inspector did not populate after two explicit load
  attempts (the card stayed in its empty state after 12 s and 35 s). The
  withheld/ambiguous dimension observations were therefore inspected from the
  persisted run, not through this UI panel; the panel path is **NOT VERIFIED**.
- A full-run console/page-error capture; the Playwright listeners captured the
  individual comparison/review/assistant steps only.
- A UI Stop click during the short deterministic pass; durable stop/resume was
  not re-exercised in CR20.
- A clean single-process full Python suite; only isolated per-file coverage was
  run.
