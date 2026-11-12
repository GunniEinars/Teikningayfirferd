# CONSTRUCTION REVIEW-18 — Native Integration

**Environment:** actual Tauri/WebView2 **debug source application**, built from
the working tree, isolated with:

- `BIM_APP_ROOT=%TEMP%\kilo\cr18_gui\app`
- `BIM_ENGINE_DATA_ROOT=%TEMP%\kilo\cr18_gui\engine`
- `WEBVIEW2_USER_DATA_FOLDER=%TEMP%\kilo\cr18_gui\webview2`
- `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9341 -force-renderer-accessibility`
- `BIM_DEBUG_WS_PORT=9341`
- source bridge `bim_review_engine\bim_bridge.py`

The app was attached only through its own WebView2 debug target
(`http://127.0.0.1:1420/`, title `Teikningayfirferð`). No human browser session
or unrelated website was touched. No installed MAIN/PILOT data was read or
written.

---

## 1. Project import

A disposable copy of the CR18 WCU run database was placed in the isolated engine
root and imported with the real `import_project` command:

- project id `prj-18e680fac7140bd0`
- project name `CR18 WCU`
- run id `run-20261109-221618-342d1210`
- source folder: the WCU benchmark source folder
- engine data dir: the isolated engine root

The Projects screen listed the project and the Results screen loaded it. No
drawing bytes were copied into the repository.

---

## 2. Review contract read through the app

`read_review_contract` returned:

| Field | Value |
|---|---|
| contract version | 1.51.0 |
| coverage version | 1.19.0 |
| measurement subject version | **1.2.0** |
| admitted measurement subjects | **111** (111 distinct identities) |
| subject class counts | `{feature_span: 111}` |
| withheld subjects | **94** |
| withheld reason `annotation_geometry_selection_value_dependent` | **26** |
| supported annotations | 244 |
| total annotations | 1073 |
| comparisons / findings | 0 / 0 |
| limitation: feature spans | 111 native feature-line span subjects (111 identities) qualified as value-independent; a subject is not a comparison; a feature span is a generic geometric spacing that asserts no building-element class and has no cross-page identity |
| limitation: withheld | 94 measurement-subject candidates withheld; exact refusal reasons preserved |

This is the authoritative projection consumed by the UI, PDFs and assistant.

---

## 3. Results rendering

The actual Results screen (isolated app) showed:

- execution status **Lokið** (`49 af 49 síðum metnar`);
- coverage verdict **Hlutaþekja — verkfræðilegri yfirferð er ekki lokið**;
- **Studdar víddarákvarðanir: 244**;
- **Rúmfræðileg viðföng stigs D eða hærra (mæld bil): 227**;
- **Merkingarleg viðföng stigs E: 112** (111 feature-span + 1 printed-mark
  stage-E subject);
- **Eiginleikaviðföng stigs E (án samanburðar): 111**;
- **Ólík viðfangsauðkenni: 111**;
- **Síður með rúmfræðilegt viðfang: 16**;
- eleven analysis limitations, including the two measurement-subject
  limitations quoted above and
  `overall analysis coverage is incomplete; absence of findings is not evidence
  of a clean drawing`.

The Results screen did **not** label a feature span as a wall, opening, column
or structural element. No comparison or finding was invented for the subject
layer.

---

## 4. Deterministic assistant

Three native `ask_review` calls were made against the imported project:

1. **“Hvað fannst í yfirferðinni?”**
   > Engar athugasemdir eru skráðar … Engir samanburðir eru skráðir …
   > Þekja: hlutaþekja … Engir samanburðir voru gerðir; það er ekki staðfesting
   > á því að teikningasafnið sé gallalaust.
2. **“Hversu margir samanburðir voru gerðir?”**
   > Engir samanburðir eru skráðir í gildandi niðurstöðu. Það staðfestir ekki að
   > teikningasafnið sé gallalaust.
3. **“Hvað gat kerfið ekki yfirfarið?”**
   > Þekja: hlutaþekja … 35 síður hafa tvíræða auðkenningu. 5 síður hafa
   > óleyst auðkenni … Verkfræðileg þekja er ekki full … Fjarvera athugasemda er
   > ekki sönnun þess að teikningasafnið sé gallalaust.

The assistant did not claim feature spans as engineering comparisons or
building elements and did not claim a clean drawing.

---

## 5. Native PDF reports and Save As

Both report kinds were generated through the app command and the **native
Windows Save As dialog**, using an isolated disposable output directory:

| Report | Pages | Bytes | SHA-256 |
|---|---|---|---|
| management (`management2.pdf`) | 5 | 126,409 | `370BA457616F2E3EED5E255A4847CBF9AE579F6A5165A8980991C649533F8BB1` |
| detailed (`detailed2.pdf`) | 8 | 220,282 | `FA0ECB6C114DFC8A578EDD7807170A37434DD9F25E1C770623F784DD7E29B7A6` |

`report_version` **1.5.26**. The detailed report’s coverage paragraph now reads:

> Eiginleikaviðföng (mæld bil án einingarákvörðunar): 111. Þau eru rúmfræðileg
> bil, ekki byggingareiningar, og engin þeirra eru sjálfkrafa borin saman eða
> túlkuð sem veggur, opnun eða burðareining. 94 viðfangsefnum var haldið eftir; þar
> af 26 vegna þess að prentað gildi stýrði vali á rúmfræði; nákvæm rök eru
> varðveitt í sönnunargögnum víddarákvarðana.

The rendered pages were inspected and display correct Icelandic glyphs. PyMuPDF
text extraction returns replacement characters for some glyphs (a font
`ToUnicode` extraction limitation); this is a text-extraction limitation, not a
visible PDF corruption, and is recorded rather than hidden.

---

## 6. Diagnostics

- console errors: **0**
- page errors: **0**
- request failures: **0**

(Playwright/CDP listeners attached to the isolated app target; no drawing
content or screenshots are committed.)

---

## 7. Not verified in this slice

- A fresh full-review run started from the UI against the source folder (the
  imported run was already indexed; detection was not re-run, so the native run
  has 0 comparisons/findings).
- Review decision and persistence on a finding (the WCU run has no dimension
  findings to review).
- Drawing evidence navigation and two-sided PDF evidence (no findings).
- Mid-pass stop/resume, cancellation and source-freshness change in the native
  UI.
- Installed/frozen GUI, installer, release identity, MAIN/PILOT data, USB.
- The native Save As dialog is automated through Windows UI Automation; it is a
  real native dialog, but the automation itself is not an independent human
  interaction.

Native integration is therefore **ACCEPTABLE/PARTIAL**, not complete product
certification.
