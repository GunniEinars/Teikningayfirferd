# CONSTRUCTION REVIEW-30 — native Windows product acceptance

**Status:** exercised against the actual isolated Tauri/WebView2 source
application; uncommitted, unreleased, not independently reviewed.
**Date:** 2026-11-11.

## 1. Composition of the tested application

The test used the actual **source-development Tauri/WebView2 application**, not
a copy or a mock:

- **Shell:** the built debug source shell
  `C:\Users\goe\Build\bim-target\x86_64-pc-windows-gnu\debug\bim-teikningar.exe`
  (2026-11-10 build; the shell embeds the Tauri/Rust command surface, not the
  CR30 frontend).
- **Frontend:** the current source Vite dev server at
  `http://127.0.0.1:1420/` (so the current `desktop/src` including the new
  `category.level_elevation_consistency` label was loaded).
- **Engine:** the current source Python engine (`bim_review_engine`), invoked by
  the shell's bridge.
- **Isolation:** `BIM_APP_ROOT=%TEMP%\kilo\cr30-app`,
  `BIM_ENGINE_DATA_ROOT=%TEMP%\kilo\cr30-real-arch`,
  `WEBVIEW2_USER_DATA_FOLDER=%TEMP%\kilo\cr30-webview2`, and an isolated
  WebView2 debugging port 9333. No installed `%LOCALAPPDATA%` data was read or
  written.

The project was an `imported` project pointing at the real 75-page
`case-USK23070155` source folder and the isolated run
`run-20261111-114408-d4050288`.

## 2. Observed journeys

All observations are from the real rendered WebView2 DOM (CDP
`Runtime.evaluate`) and the visible application controls, not from a Python
projection alone.

| Journey | Result |
|---|---|
| Project registration / import | `CR30 Hæðarsamræmi`, 25 PDFs, 56.9 MB, run shown |
| Results load | 9 findings, 8 pending, 1 reviewed; coverage model 1.24.0; `Hlutaþekja`; 27 limitations |
| R-J6 finding row | `#9 · R-J6 · 13-09 → 13-07`; title `Hæðarkóti sömu hæðar er ólíkur á tveimur teikningum`; `GK-hæðarsamræmi milli teikninga`; `Fyrirspurn`; `Sterkt tilvik` |
| Finding workspace | two PDF panes (left `13-09`, right `13-07`), 2 canvases, `Staðsetning 1 af 2` / `1 af 3`, `Nákvæm staðsetning staðfest gegn texta í teikningunni`, `Staðfest sönnunargagn` |
| Finding detail | summary `40.270 m` vs `40.250 m`, `-20 mm`; rank/corroboration explanation; uncertainty; technical page/record ids |
| Review decision through the UI | selected `Hafna — á ekki við`, saved `Vista yfirferð`; status changed `Samþykkt → Hafnað`, revision 2, reviewer `local reviewer` |
| Review history | `Óyfirfarið → Samþykkt` (CR30 probe) and `Samþykkt → Hafnað` (local reviewer) both present |
| Assistant | `Hvað fannst í yfirferðinni?` with finding #9 context answered with the GK level narration: 3 comparisons on 8 pages, 2 consistent, 1 differing, advisory authority |
| Full app process restart | killed the app tree and relaunched the exe; the finding still shows `Hafnað`, revision 2, reviewer and both history entries |
| Production report builder | management 11 pages and detailed 11 pages; both contain `40.270`, `40.250`, the `GK-hæðarsamræmi` category and the finding title |
| Repeat detection (CLI) | one `R-J6` row; accepted review preserved; no duplicate finding |

The assistant also exposed the truthful partial-coverage state: 40 native pages,
35 pages requiring an alternative read, 0 OCR pages in this run, and 27
limitations.

## 3. What is NOT verified

- **Native Save As dialog automation:** the production PDF builder was used and
  its rendered text was verified, but the native file dialog was not automated
  in this run.
- **Installed/frozen 0.9.x shell:** not exercised. The tested shell is the
  debug source shell, not an installer.
- **Clean install and genuine previous-version upgrade:** not verified.
- **Full-review re-analysis from the folder picker:** not re-run from the UI;
  the imported run's Results, review, assistant and report paths were exercised.
- **V2:** this run is a V1 analysis; V2 is correctly shown as
  `V2 ekki keyrð (þessi greining er V1-greining)`.

## 4. Reproducibility notes

- The exact WebView2 target was verified as
  `http://127.0.0.1:1420/` before any interaction; the probe refuses a different
  target.
- The CDP client is `snapshots/construction_review_30/tools/cdp_probe.mjs`; it
  attaches only to the resolved application target and performs no typing into
  unrelated windows.
- The isolated app root, engine data root and WebView2 profile are disposable
  and under `%TEMP%`.
- The nested project registry was a single `imported` project; no production
  registry or installed database was touched.
