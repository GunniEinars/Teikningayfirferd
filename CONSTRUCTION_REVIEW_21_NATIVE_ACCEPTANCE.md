# CONSTRUCTION REVIEW-21 — NATIVE WINDOWS ACCEPTANCE

Date: 2026-11-10
Application: the actual **Tauri/WebView2 source application** debug build
`C:\Users\goe\Build\bim-target\x86_64-pc-windows-gnu\debug\bim-teikningar.exe`
(built 2026-11-10 01:59, before this slice; the slice changed only Python).

## 1. Isolation

All roots were disposable and under `%TEMP%\kilo\cr21_gui`:

| Role | Isolated path |
|---|---|
| App root / registry | `...\cr21_gui\app\projects.json` |
| Engine data root | `...\cr21_gui\engine` |
| Project DB | `...\cr21_gui\engine\prj-cr21farmhouse01\bim_review.sqlite3` (copy of the farmhouse run) |
| Source folder | `...\cr21_farmhouse_source` (copy of the CC BY-SA PDF) |
| WebView2 profile | `...\cr21_gui\webview2` |
| Bridge | source `desktop\bridge\bim_bridge.py` |
| Engine module path | source `bim_review_engine` |

Environment: `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, `BIM_BRIDGE_SCRIPT`,
`BIM_ENGINE_DIR`, `WEBVIEW2_USER_DATA_FOLDER`,
`WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9333`.

No production `%LOCALAPPDATA%\Teikningayfirferd` data was read or written by the
isolated app run. No provider was configured or contacted. The verification used
the dedicated WebView2 target at `http://127.0.0.1:1420/`, never an unrelated
browser tab.

## 2. Verified native behaviour

The project appeared in the app ("FARMHOUSE DRAWING SET V-001 (CC BY-SA 3.0)",
`Lokið`, `25 síður · 1 skrá`, `0 athugasemdir`). Clicking **Skoða niðurstöður**
opened the real Results screen.

Observed Results content (Icelandic, verbatim values):

| Item | Value |
|---|---|
| Analysis status | `Lokið` |
| Pages | `25 af 25 síðum metnar` |
| Findings | `0` |
| Comparisons | `0` (`0 tengd pör · 0 skipulögð · 0 metin · 0 hafnað · 0 óskoðuð · 0 ekki hæf`) |
| Coverage | `Þekjumódel 1.20.0`, `Full lesþekja; engar tillögur` |
| Coverage caveat | `Núll tillögur þýðir ekki hreina verkfræðilega yfirferð. Þekjan hér sýnir hvað var raunverulega skoðað og hvar gögn vantar.` |
| Limitations | `Takmarkanir greiningar (10)` |
| Inputs | `1 valin inntök · 25 skráðar síður · 0 eftir`; `SÍÐUR LESNAR ÚR VEKTORRÖGNUM 25`; `SÍÐUR SEM ÞURFTU OCR 0` |
| Processing | `V1 VERKFRÆÐIGREINING Lokið`; `V2 VERKFRÆÐIGREINING Á ekki við`; `0` pending/running/failed inputs |
| Drawing package | `Teikningar í pakka: 25`; `Auðkenndar markteikningar: 2`; `Markteikningar í pakka: 0`; `Tilvísanir: 3`; groups `F-62` (1) and `X-00` (2) |
| View links | `Studd tengsl: 0`; `Hafnað: 1`; `Óleyst: 2` |
| Assistant | "Spyrja um yfirferðina" is present and states the answer is computed from persisted data with no network, API key or model |

The package wording is correct: a printed reference to a drawing not in the
package is explicitly **not** proof that the sheet is missing or that the design
is wrong. The zero-finding state is explicitly not presented as a clean review.

## 3. Not verified in this slice

| Item | Status |
|---|---|
| Native management/detailed PDF Save As for this farmhouse project | **NOT VERIFIED** (the native OS save dialog was not automated; the report builders themselves are unchanged and were exercised in CR20) |
| Review accept/reject on this farmhouse project | **NOT APPLICABLE** (0 findings) |
| V2 Pause/Resume | **NOT VERIFIED** (V2 did not run; no V2 task exists) |
| Installed/frozen 0.9.x application | **NOT VERIFIED** (no installer built or installed) |
| Mid-analysis cancellation on this project | **NOT VERIFIED** (the run completed before UI interaction) |
| Console/page/request error capture | **PARTIAL** (the app and Results rendered; a full DevTools console capture was not performed) |

## 4. Why this is still a real native boundary

The Results values above are produced by the real Rust commands calling the real
Python bridge and the real review contract over the persisted run. The app was
not fed a pre-rendered contract: it read the isolated registry, resolved the
project's engine data directory, opened the SQLite run and rendered Results and
coverage through the normal frontend. The correction's effect (scale resolution
and 9 supported dimensions) is in the persisted run the app reads; the app does
not need a new binary because the Python engine changed, not Rust or the
frontend.
