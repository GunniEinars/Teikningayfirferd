# CONSTRUCTION REVIEW-22 — NATIVE ACCEPTANCE

Date: 2026-11-10

## 1. Boundary used

The actual **Tauri/WebView2 source-development application** was launched from
`C:\Users\goe\Build\bim-target\x86_64-pc-windows-gnu\debug\bim-teikningar.exe`
against the current working-tree frontend served by Vite at
`http://127.0.0.1:1420/`. It was driven only through its own dedicated WebView2
CDP target (`127.0.0.1:9333`); no unrelated browser tab or website was touched.

All roots were disposable:

| Role | Path |
|---|---|
| App root / registry | `%TEMP%\kilo\cr22_gui\app` |
| Engine data root | `%TEMP%\kilo\cr22_gui\engine` |
| Project engine dir | `%TEMP%\kilo\cr22_gui\engine\prj-cr22v2` |
| WebView2 profile | `%TEMP%\kilo\cr22_gui\webview2` |
| Source folder | `%TEMP%\kilo\cr20_gui\source44b` (read-only disposable copy) |

`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, `BIM_BRIDGE_SCRIPT`, `BIM_ENGINE_DIR`,
`WEBVIEW2_USER_DATA_FOLDER` and
`WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9333` were set.
No provider was configured or contacted. Production
`%LOCALAPPDATA%\Teikningayfirferd`, PILOT, USB and installed databases were not
read or written.

The project registry was a deliberate isolated `projects.json` pointing at a
disposable copy of the preserved 44-sheet run. The application resolved the
project, opened the real SQLite run and rendered through the normal Rust → Python
bridge → review contract path.

## 2. Verified in the native application

| Observation | Native value |
|---|---|
| Project loaded | “CR22 V2 integration (44-sheet structural)”, imported, 44 PDFs |
| Analysis status | `Lokið með takmörkunum` |
| Pages | `44 af 44 síðum metnar` |
| Findings | `7` total; `6` unreviewed; `1` reviewed |
| Comparisons | `18` total; `18` equal; `0` different |
| Distinct claims | `10` (`18 samanburðarfærslur byggja á 10 ólíkum gildisviðföngum`) |
| Scopes | `type_level: 13`, `cross_page_grid_system: 5` |
| Coverage | `Þekjumódel 1.20.0`; `Hlutaþekja — verkfræðilegri yfirferð er ekki lokið` |
| Engineering note | `Verkfræðileg samanburðargreining: ÓLOKIÐ — 89 óleystar spurningar. Þetta er ekki fullbúin verkfræðileg yfirferð.` |
| V1 stage | `Lokið` |
| V2 stage | `Ófullnægjandi gögn` |
| Open mandatory | `89` |
| Inputs | `44 valin inntök · 44 skráðar síður · 89 eftir` |
| OCR pages | `0` |
| Provider requests | `0` |
| Zero-finding caveat | `Núll tillögur þýðir ekki hreina verkfræðilega yfirferð…` |
| Comparison caveat | values agreeing is not a statement that the design is correct |
| Assistant (preset question) | `Skráðir eru 18 samanburðir í gildandi niðurstöðu: jafnir: 18. Þeir byggja á 10 ólíkum gildisviðföngum.` — no provider |

The V2 comparison card in the project analysis view showed, after the CR22 card
correction:

| V2 card item | Value |
|---|---|
| Related page pairs | `136` |
| Eligible/planned pairs | `4` |
| Compared pairs | `4` |
| Refused | `0` |
| Unexamined | `0` |
| Not eligible | `132` |
| Persisted V2 comparisons | `13` |
| Engineering completeness | `Að hluta (89 óleystar skilyrtar)` |
| Questions | `89 samtals · 89 skilyrtar` |

The Results comparison list itself shows the canonical 18 comparisons (the 13 V1
type-level + 5 grid-system rows). The 13 V2 equal rows are attached to the
canonical V1 claims as provenance and are not displayed as a second claim.

## 3. Review persistence

An unreviewed finding was opened in the native review panel:

- selected **R-H1** (`phase3_finding` id 2, “Ósamræmi í auðkennavenju innan
  safns”);
- chose **Staðfesta sem raunverulega athugasemd**;
- clicked **Vista yfirferð**.

The persisted row became:

```
review_status=accepted, review_revision=1,
reviewed_at=2026-11-10T08:25:30Z,
reviewer_action_is="Staðfestu hvort auðkennið á blaðinu er rétt."
```

A `review_events` row with `origin=human_reviewer_local` was appended. The
application process was then **fully stopped and relaunched**; the R-H1 row still
showed **Samþykkt**, and the pre-existing accepted R-I1 row was preserved. This
verifies native review persistence across restart on the isolated copy.

## 4. Not verified in this session

| Item | Status |
|---|---|
| A fresh folder-picker selection followed by a new extract/index/detect/V2 run through the native UI | **NOT VERIFIED** — the 44-sheet run was produced through the production V2 runtime on a disposable copy and then loaded into the app |
| Native PDF viewer evidence for a comparison | **NOT VERIFIED** — R-H1 has no source drawing and truthfully shows “Engin teikning tiltæk”; a comparison evidence pane was not opened |
| Native management/detailed PDF Save As | **NOT VERIFIED** — the report builders were exercised by their Python/contract tests; the native save dialog was not automated |
| A free-typed assistant question | **NOT VERIFIED** — one preset comparison question was answered natively and correctly; free-text intent handling is covered by the assistant contract tests |
| V2 UI Pause/Stop/Resume and mid-analysis cancellation | **NOT VERIFIED** — no new analysis was started in the UI |
| Installed/frozen 0.9.x application, genuine upgrade | **NOT VERIFIED** — no installer was built or installed |
| Console/page/failed-request error capture for the whole session | **NOT VERIFIED** |

## 5. What this proves and what it does not

It proves that the current source frontend, the real Rust commands and the real
Python bridge/review contract read the isolated V2 run and rendered the corrected
V2/coverage labels, the 18/10 comparison truth and the V2 status truthfully. It
also proves that a native review decision written by the installed-style review
service survives an application restart.

It does **not** prove a fresh native folder-to-analysis V2 execution, a native
Save As, installed-build acceptance or professional cross-discipline
generalization. Those remain outside the CR22 verified boundary.
