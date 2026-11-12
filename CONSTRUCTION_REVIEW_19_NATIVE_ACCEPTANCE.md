# CONSTRUCTION REVIEW-19 — Native Windows acceptance

**Status:** actual source Tauri/WebView2 debug application exercised against
isolated roots. Installed/frozen 0.9.x, MAIN/PILOT/USB and client data were not
touched. Not independently reviewed.

---

## 1. Environment

| Item | Value |
|---|---|
| Application | `C:\Users\goe\Build\bim-target\x86_64-pc-windows-gnu\debug\bim-teikningar.exe` |
| Build | `cargo build` (debug, incremental), 177 unit + 3 integration tests passed (1 ignored) |
| Frontend | Vite dev server `http://127.0.0.1:1420/` |
| App root | `C:\Users\goe\AppData\Local\Temp\kilo\cr19_gui\app` |
| Engine data | isolated copy of the CR19 WCU database at `...\cr19_gui\engine` |
| WebView2 profile | `...\cr19_gui\webview2` |
| CDP | `BIM_DEBUG_WS_PORT=9333`; verified target `http://127.0.0.1:1420/`, title `Teikningayfirferð` |
| Network/provider | none; the run is local/offline and no provider call was made |

The CDP target was verified by URL and page title before any click. Automation
used only the dedicated application WebView2 target. The report save dialog was
handled with pywinauto against the verified `Save As` window of the same process
(handle 31001434 / later 71961836), not another application.

---

## 2. Results

### 2.1 Project and Results

The isolated app loaded the registered project `CR19 WCU`:

* 49 pages / 1 PDF;
* 3 findings;
* 0 current comparisons;
* analysis status `Lokið` (completed) with partial engineering coverage;
* coverage model 1.20.0;
* 20 limitations listed.

The Results page rendered the project identity, run id, input accountability,
V1 status, comparison panel (0), DEV dimension evidence section, drawing package
summary, view-reference section, review status and report panel.

### 2.2 Finding review and persistence

* opened finding #1 (`R-D1`, unresolved reference to `E-1`);
* the right pane showed the two-sided evidence, approximate point anchor and
  source/disclaimer text;
* clicked `Staðfesta sem raunverulega athugasemd` and `Vista yfirferð`;
* the DB `review_events` recorded:
  `finding_id=1`, `previous_status=unreviewed`, `new_status=accepted`,
  `resulting_revision=1`, `origin=human_reviewer_local`;
* the UI showed `Samþykkt`, reviewer `STOFA\goe`, revision 1 and the review
  history;
* the app was stopped and relaunched against the same isolated roots; Results
  then showed `1 af 3 athugasemdum yfirfarnar` and `Samþykkt`. Persistence is
  verified.

### 2.3 Deterministic assistant

Asked `Hversu margar athugasemdir fundust?` from the Results assistant. The
answer was computed from the persisted contract:

> Samtals eru 3 athugasemdir skráðar. Í gildandi niðurstöðu: 3. Eldri/úreltar:
> 0. Staða í gildandi niðurstöðu: samþykkt: 1, yfirfarið: 2.

This agrees with the DB review event and the Results count. The assistant
reported no comparison because the run has 0. No provider/network call was
observed.

### 2.4 PDF reports through the real native Save As dialog

Both report kinds were generated through the actual Tauri command and native
Windows Save As dialog, saving to an isolated temp folder:

| Report | Pages | Bytes | SHA-256 | Content checks |
|---|---|---|---|---|
| Management | 5 | 256,066 | `DA459F68967883D377D96860AABD5A570B687AF784B103B7D33CACEBC8C01B0A` | project, 49 pages, 3 findings, 1,073/244 dimension counts, review state |
| Detailed | 15 | 793,485 | `15BFBF361B8A62EB8BBFF2B77CD55BE0DFBCE221F5DD918D065CC0893F2DDEB1` | same plus R-D1/R-E1/R-E2 detail, coverage, `Eiginleikaviðföng`, CR19 geometry-first and contradiction wording |

The detailed report contains the CR19 coverage text (`rúmfræðilegri samsvörun`,
`stangast á`), so the new coverage projection reached the real report builder.

### 2.5 Not verified on this candidate

* selecting a source folder and starting a **new** full review through the
  native folder picker;
* a mid-run UI Stop and resume on a fresh V2 run;
* the installed/frozen 0.9.x shell;
* a cross-project assistant run (the slice used one isolated project);
* native Save As under an installed or signed build.

The imported run is a legitimate source-app boundary, but it is **not** a fresh
folder-to-full-review acceptance. The Results, review, assistant and both PDFs
are verified on the actual native app.

---

## 3. Native acceptance verdict

**PARTIAL.** The native application loaded the CR19 run, displayed truthful
Results and coverage, accepted and persisted a review decision across restart,
answered the deterministic assistant truthfully, and produced both PDF report
kinds through the real native Save As dialog. Fresh folder intake, full review,
stop/resume and the installed shell remain **NOT VERIFIED**.
