# TECHNOLOGY & CAPABILITY AUDIT-1

**Complete Source-Grounded Architecture, Technology and Engineering Capability Inventory**

| Field | Value |
|---|---|
| Application | Teikningayfirferð (Teikningayfirferd) |
| Repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` |
| Working tree | clean at audit start |
| Audit date | 2026-11-08 |
| Audit type | read-only investigation. No production source, dependency, schema, database, installer, pilot, USB or MAIN state was changed. |
| Target of the audit | establish what is actually built, what it can actually do, and what is genuinely missing, as input to ADAPTIVE ENGINE-2 |

---

## 0. Scope, method and evidence status

### 0.1 What was inspected

- Git branch, HEAD and working-tree state.
- All dependency manifests: `bim_review_engine/requirements.txt`, `requirements-ocr.txt`, `pyproject.toml`, `desktop/src-tauri/Cargo.toml`, `Cargo.lock`, `desktop/package.json`, `package-lock.json`, `tauri.conf.json`, `desktop/packaging/bim_bridge.spec`.
- The Python package `bim_review_engine/bim_engine` (118 modules), its tests (259 test files, ~3.5 MB), and the bridge `desktop/bridge/bim_bridge.py`.
- The Rust/Tauri shell (`desktop/src-tauri/src`, 16 source modules) and the TypeScript frontend (`desktop/src`, 20 modules plus views and scripts).
- Persisted evidence records under `snapshots/` and the acceptance records for the most relevant slices (CORE-Q1/Q2/Q8/Q10/Q11/Q12, GENERALIZATION-1/2/3/4A–4H/5A, ADAPTIVE ENGINE-1, PILOT-6/6H).
- Installed Python package versions and a small number of import/version probes (read-only).

### 0.2 What was not done

- No application was launched; no installed GUI, frozen engine, installer, OCR inference, provider call, migration or report build was executed by this audit.
- No test suite was run by this audit. Test and runtime figures below are **recorded evidence from the repository’s own acceptance records**, not re-executed by this audit.
- No client drawing content, production database or USB artifact was opened, copied or modified.

### 0.3 Evidence labels used in this report

| Label | Meaning |
|---|---|
| **PROVEN FROM SOURCE** | Directly read in the current source tree at the stated `file:line`. |
| **RECORDED RUNTIME EVIDENCE** | Produced by an earlier authorized run and preserved in `snapshots/` or an acceptance record; not re-run by this audit. |
| **INFERRED** | A reasoned conclusion from source plus recorded evidence, not directly proven. |
| **NOT VERIFIED** | Not established by source inspection or by the recorded evidence available here. |

### 0.4 Measurement-version caveat

The application’s counts have changed across slices. For example, CORE-Q8 measured 1,602 supported annotations on the 44-sheet collection; GENERALIZATION-4H, on a later fresh run of the same collection, measured 1,485 supported and 1,113 ambiguous. **These figures belong to different rule/annotation versions and must not be added together or compared as if they were the same measurement.** Where a figure matters, this report names the record that produced it.

---

## 1. Executive technical summary

### 1.1 What the application actually is today

Teikningayfirferð is a **Windows desktop evidence-qualification application for PDF construction drawings**, not a general CAD or drawing-understanding system.

Its actual structure is:

- A **Tauri 2 / Rust shell** that owns windows, project registry, data-root isolation, consent, process lifetime and the native Save dialog.
- A **frozen CPython 3.12 analysis engine** (`bim_bridge.exe`) spawned over a one-JSON-envelope bridge.
- A **PDF-only ingestion path**: recursive discovery of `.pdf` files, SHA-256 content identity, native PyMuPDF text/vector extraction, optional local RapidOCR for pages or title-block regions that native text cannot supply reliably.
- A **deterministic evidence model**: drawing identity, title-block fields, views and view-local scales, printed references and markers, dimension annotations, tagged dimension chains, geometric subject stages A–G, and cross-page relationships.
- A **small deterministic rule set** plus a **bounded family of type-level dimension comparisons**.
- A **V2 engineering layer** (`v2_engineering` analysis mode) that runs a separate specialist planner/orchestrator with the same persisted evidence, writes comparisons and visual findings, and produces open questions.
- A **read-only review contract**, two PDF report kinds, and an **offline deterministic question-answering assistant**.

The application is deliberately conservative. It extracts far more evidence than it admits as engineering fact. The dominant design principle is fail-closed qualification: an annotation or comparison is admitted only when identity, view, scale, geometry, unit and source authority all agree. That is a strength for defensibility and a direct cause of low engineering coverage.

### 1.2 How far its engineering capabilities extend

**Genuinely implemented and reachable in the normal installed full review:**

- Native PDF text and vector-geometry extraction, rotation-aware coordinate handling, and spatial indexing (Shapely/GEOS `STRtree`).
- Printed title-block identity, revision/issue, project, discipline, drawing type/category and scale extraction, with native/OCR/fused authority and explicit ambiguity.
- View detection and view-local scale assignment (closed-frame and geometry-cluster segmentation).
- Printed dimension annotation detection with dimension-line, termination and extension-line evidence; status classification (`supported` / `partial` / `ambiguous` / `refused`).
- Tagged element dimension chains (`S` marks), native concrete-cover specification notes, tagged level annotations, and general printed dimension annotations.
- Eight genuine deterministic documentary/geometry rules plus two registered-but-deferred placeholders.
- Five bounded V1 comparison families: same-subject type-level page pair, same-sheet cross-view, cross-revision, duplicate-submission, and a printed-view-reference subject-scope gate.
- A V2 specialist path that can also consume localized model observations (only when a live provider is explicitly authorized) and that produces deterministic dimension/evidence-validation outcomes and open questions.
- Evidence marking in Results (PDF.js overlay), evidence crop rendering in both report kinds, and a deterministic Icelandic review assistant.

**Not implemented or not reachable as engineering authority:**

- Raster line/termination/scale-bar detection. OCR reads printed text, but a scanned sheet has no independently admitted vector geometry and therefore no geometric comparison.
- Cross-drawing engineering correspondence based on detected views. Printed view references are navigation evidence only: on the 44-sheet reference, 289 view links are admitted, but 0 target engineering subjects, 0 property comparisons and 0 comparisons are admitted from them.
- Physical-instance identity across drawings. Subject identity is type-level; the only instance-scoped identity is a view-local component-instance key used by two stage-E rows.
- Discipline-specific checks for architecture, plumbing, electrical, HVAC or fire. Only narrow structural observation families exist.
- A unified adaptive controller. ADAPTIVE ENGINE-1 is an **observational plan** over the V1 evidence; the installed V2 full review has a **separate** specialist plan. The two are not one orchestration strategy.

### 1.3 The dominant limitations

1. **Semantic subject association is the bottleneck, not extraction.** On the 44-sheet reference, 2,983 annotations are extracted but 1,485 are supported and only 70 carry a subject scope; 884 reach geometric stage D and only 2 reach stage E. The engine can measure a span but frequently cannot say what engineering object or property it belongs to.
2. **The subject model is object-centric.** The only broadly admitted geometric subject is a closed native rectangle whose opposite edges are the measured boundaries. Engineering dimensions on open features (grid spans, wall faces, member axes, levels, openings) are not closed rectangles and therefore have no admissible subject by construction.
3. **Raster sources remain second-class.** OCR recovers text, but the engine has no raster geometry. Eleven of the 19 real generalization families are raster-only, and the baseline recorded 11 sets not analyzed / 8 partially analyzed / 0 fully analyzed.
4. **Generalization evidence is weak and non-blind.** Identity is 44/44 on the internal reference, but native title-block identity recovered 0 authoritative identities on the declared blind validation partition; OCR identity recovered 6/8 correct with 0 wrong and 2 abstentions on two families, explicitly development-level only.
5. **Adaptive Engine-1 is mostly a reporting/selection artifact.** It classifies pages and checks and persists a plan, but only R-I1 consumes the plan (to bound page scope, with re-adding of qualifying pages). It does not choose among extraction methods, does not retry alternatives, and does not drive V2.
6. **The engine finds few real engineering discrepancies.** The 44-sheet reference has one stored documentary inquiry; the 116-sheet structural collection has 38 documentary findings and 0 dimension findings. The 13 comparisons are equal type-level claims, not defect findings. Conflict detection is real but rarely triggers on the available corpora.
7. **The rule set is narrow.** Eight real rules plus two deferred placeholders; no discipline-specific code checks; the broadest engineering conclusion is an advisory type-level equality or a duplicate-extent inquiry.

### 1.4 Bottom line

The application has a **strong evidence/provenance architecture and a weak semantic coverage layer**. It is good at proving what it knows and refusing what it cannot prove. It is not yet good at turning large-scale extraction into broad engineering review, because most extracted dimensions lack a defensible engineering subject and most unseen drawing sets lack the identity, scale and geometry authority the admission gates require.

---

## 2. Complete technology inventory

### 2.1 Runtime and platform

| Technology | Version (actual) | Purpose | Source location | Production status | Packaging |
|---|---|---|---|---|---|
| Python | 3.12.10 | Engine runtime | `bim_review_engine` | Active | Frozen private runtime inside `bim_bridge.exe` |
| SQLite | CPython stdlib | Canonical evidence store | `bim_engine/storage.py` | Active | Bundled |
| PyMuPDF (`fitz`, `pymupdf`) | 1.27.2.3 (MuPDF 1.27.2) | PDF text, vector, image-block, page geometry, rendering, report output | `extraction.py`, `visual_rendering.py`, `report_pdf.py`, `ocr_integration.py` | Active | Bundled; AGPL-3.0/commercial licensing note in `THIRD_PARTY_NOTICES.md` |
| NumPy | 2.5.2 in base Python; 2.5.4 in OCR lock | Array work for OCR/image paths | `ocr_engine.py`, `ocr_integration.py`, `ocr_qualification.py` | Active only when OCR runs | Bundled with native engine (base), OCR pin differs |
| Shapely | 2.2.0 | `LineString`, `box`, `STRtree` spatial index | `spatial_geometry.py:29-39`, `241-326` | Active | Bundled; GEOS 3.14.1 DLLs explicitly collected in `bim_bridge.spec:78-93` |
| GEOS | 3.14.1 (bundled in Shapely wheel) | Geometry engine behind Shapely | `spatial_geometry.py` | Active | Bundled; LGPL-2.1-or-later notice |
| PyInstaller | 6.22.3 | Freeze `bim_bridge.py` into onedir engine | `build_release.ps1:539-578`, `bim_bridge.spec` | Build-time | Not shipped as a runtime tool |
| PyInstaller hooks-contrib | 2026.8 installed in base; build records assert higher for OCR | Hooks for hidden imports | `build_release.ps1:334` | Build-time | Not shipped |
| Rust | 1.97.1 | Tauri shell | `desktop/src-tauri` | Build/active | Compiled into shell |
| Tauri | 2.12.2 | Desktop shell, IPC, resource bundling | `desktop/src-tauri/Cargo.toml`, `lib.rs` | Active | Shell executable |
| tauri-plugin-dialog | 2.8.1 | Native folder picker and Save As | `commands.rs` | Active | Shell |
| Node.js | 24.12.0 | Frontend build | `desktop/` | Build-time | Not shipped |
| npm | 11.6.2 | Frontend build | `desktop/` | Build-time | Not shipped |
| Vite | 8.3.4 | Frontend bundler | `desktop/vite.config.ts` | Build-time | Not shipped |
| TypeScript | 5.9.3 | Frontend typecheck | `desktop/tsconfig.json` | Build-time | Not shipped |
| pdfjs-dist | 6.4.299 | PDF rendering in Results/Review | `desktop/src/pdf/viewer.ts` | Active | Bundled frontend |
| `@tauri-apps/api` | 2.12.2 | IPC bindings | `desktop/src/api.ts` | Active | Bundled frontend |
| NSIS | Build toolchain | Windows installer | `build_release.ps1` | Build-time | Installer |
| Microsoft WebView2 Evergreen Standalone | Pinned by build record when `-OfflineWebView2` | Offline WebView2 runtime | `tauri.webview2-offline.conf.json`, build script | Optional packaging | Installed channel only |
| MinGW-w64 | Build toolchain | GNU Rust target | `Cargo.toml` comments, build script | Build-time | Not shipped |

### 2.2 Python engine dependency status — declared vs imported vs executed

| Dependency | Declared | Imported directly by engine | Executed in production normal review | Notes |
|---|---|---|---|---|
| PyMuPDF | Yes (`requirements.txt`, `pyproject.toml`) | Yes, 11 modules | Yes | Core extraction, rendering, report, metadata |
| NumPy | Yes | Yes, only OCR modules | Only when OCR is enabled/runs | Not used by the native-only extraction path |
| Shapely | Yes | Yes, `spatial_geometry.py` (hard dependency) | Yes | `STRtree`, `LineString`, `box`; not a general polygon library in current use |
| pytest | Yes (test extra) | No | No | Test-only |
| RapidOCR | OCR lock only | Yes, `ocr_engine.py` | Only in OCR-enabled/frozen-qualified review | Pinned 3.10.0 |
| ONNX Runtime | OCR lock only | Yes, `ocr_engine.py` | Only in OCR-enabled review | CPU execution provider only |
| OpenCV (`cv2`) | OCR lock only | **No direct engine import** | Only inside RapidOCR | Used by RapidOCR for image processing; not used by Teikningayfirferð directly |
| Pillow (`PIL`) | OCR lock only | Yes, OCR modules | Only in OCR review | Image decode/contrast |
| PyYAML / OmegaConf / pyclipper / tqdm / requests / colorlog / protobuf / flatbuffers / packaging / tabulate / certifi / charset-normalizer / idna / urllib3 | OCR lock | Not directly (transitive) | Only inside OCR stack | `requests` is never used for network by the OCR path |
| NetworkX | OCR lock | **Never imported** | No | Installed 3.7; `pip show` reports no required-by; unused |
| SciPy | Not declared | No | No | Explicitly excluded from the freeze (`bim_bridge.spec:204-217`) |
| scikit-image | Not declared | No | No | Absent |
| pdfplumber / pdfminer | Not declared | No | No | Explicitly excluded from the freeze |
| pytesseract / pdf2image / pypdfium2 | Not declared | No | No | Explicitly excluded |
| CAD/DXF/IFC readers | Not declared | No | No | Absent; discovery is `.pdf` only |

> **PROVEN FROM SOURCE:** `requirements.txt` declares only PyMuPDF, NumPy, Shapely and pytest. `requirements-ocr.txt` is an explicit isolated OCR lock. `bim_bridge.spec:204-219` excludes `pdfplumber`, `pdfminer`, `pdf2image`, `pytesseract`, `pypdfium2`, `scipy`, `pytest` and, in native-only builds, the entire OCR runtime package set.
>
> **PROVEN FROM SOURCE:** `discovery.py:70-105` accepts only files whose lowercase name ends in `.pdf`; every other file is recorded as an unsupported occurrence.

### 2.3 OCR and local inference stack

| Technology | Version | Purpose | Source | Status | Packaging |
|---|---|---|---|---|---|
| RapidOCR | 3.10.0 | Local OCR adapter | `ocr_engine.py:35`, whole module | Explicit OCR-enabled review only; frozen build requires qualification marker | OCR bundle only (`-QualificationOcr` / `-ReleaseOcr`) |
| ONNX Runtime | 1.31.0 | CPU inference | `ocr_engine.py:36`, `783-815` | Same | OCR bundle only |
| OpenCV headless | 5.0.0.93 | Image processing used by RapidOCR | Not imported by engine | Transitive | OCR bundle only |
| Pillow | 13.0.0 | Decode/contrast | `ocr_integration.py:1366-1389` | Same | OCR bundle only |
| PP-OCRv6 det/rec + PP-OCRv4 cls ONNX models | three files, manifest id `ppocrv6-small-onnx-rapidocr-3.10.0` | Local OCR | `bim_engine/ocr_models/manifest.json` | Present in source; bundled only with explicit OCR switch | OCR bundle only |

**Local VLM / llama.cpp.** `bim_engine/local_vlm.py` implements a loopback-only `llama.cpp` (`llama-server`) provider and is wired into `bim_engine/vlm_assist.py`, but it is not packaged, not wired to the desktop bridge, and produces only advisory visual candidates. `local-vlm-status` and `vlm-assist` bridge commands exist but are not called by the Rust shell. **Status: optional/experimental, not production.**

**Cloud providers.** `vision.py` implements `NullVisionProvider` (refuses), `ScriptedVisionProvider` (test), `OpenAICompatibleVisionProvider`, `DeepSeekVisionProvider` and `OllamaVisionProvider`. Only a provider explicitly configured and authorized by the operator is used. The installed V2 full review constructs no provider unless a live consent is present. **Status: optional, consent-gated.**

### 2.4 Rust/Tauri and frontend inventory

| Component | Source | Purpose | Status |
|---|---|---|---|
| Tauri commands | `desktop/src-tauri/src/lib.rs:356-419` (62 commands) | IPC surface | Active |
| Bridge process | `bridge.rs` | Resolve frozen vs source engine, spawn child, parse one JSON envelope, enforce job object | Active |
| Job runner | `jobs.rs` | `extract → index → detect → visual`; resume/recover; pause/cancel | Active |
| Paths / distribution | `paths.rs` | portable, installed, installed-dev, installed-pilot roots; identifier guard | Active |
| Consent / credentials | `authorization.rs`, `v2_consent.rs`, `credentials.rs` | Content-bound folder/live consent; credential env only | Active |
| Frontend API | `desktop/src/api.ts:48-49` | Single `invoke()` wrapper | Active |
| PDF viewer | `desktop/src/pdf/viewer.ts` | PDF.js canvas + evidence overlay | Active |
| Results | `desktop/src/views/nidurstodur.ts` | Contract-driven results, comparisons, evidence inspection, reports, assistant | Active |
| Review workspace | `desktop/src/views/teikningayfirferd.ts` | Findings list, single/bulk review, side-by-side evidence | Active |
| Project/analysis | `desktop/src/views/verkefni.ts` | Import, analysis controls, progress, V2 consent | Active |
| Pilot view | `desktop/src/views/pilot.ts` | G5A qualification workflow | Active only when capability allows |
| V2 DEV view | `desktop/src/views/v2dev.ts` | DEV-only V2 runtime panel | DEV-only |

**No Rust PDF, geometry, imaging, OCR or graph library is used.** Rust handles file hashing (`sha2`), JSON, process control, registry/settings and native dialogs. All PDF/geometry/OCR work is in Python.

### 2.5 Build and packaging

- **Engine:** PyInstaller `onedir`, spec `desktop/packaging/bim_bridge.spec`; hidden imports `fitz`, `pymupdf`, `numpy`, `shapely`, all `bim_engine` submodules; Shapely `shapely.libs` DLLs collected explicitly.
- **Native-only default:** OCR packages are excluded unless `BIM_OCR_PACKAGING` is set by the explicit `-QualificationOcr` or `-ReleaseOcr` build switch. The spec asserts no OCR runtime, model, ONNX file or OCR config leaks into a native-only freeze (`bim_bridge.spec:238-271`).
- **OCR bundle:** rapidocr/onnxruntime/cv2/PIL and the three verified ONNX models; the source-tree marker is refused and the marker is written only into the staged engine (`bim_bridge.spec:96-191`).
- **Shell:** Tauri 2 NSIS installer, current-user, optional offline WebView2. A `pilot` channel produces a separate product identity/data root/executable. A `qualification` channel produces an isolated DEV installer.
- **Distribution isolation:** portable `%USERPROFILE%\.teikningayfirferd`; installed `%LOCALAPPDATA%\Teikningayfirferd`; DEV `%LOCALAPPDATA%\Teikningayfirferd-DEV`; PILOT `%LOCALAPPDATA%\Teikningayfirferd-PILOT`. The compiled distribution is enforced by `paths.rs` and the identifier guard.

### 2.6 Declared-but-not-used / stale surface

| Item | Evidence | Assessment |
|---|---|---|
| `networkx==3.7` | `requirements-ocr.txt:23`; no engine import; `pip show` required-by empty | Declared and installed, unused |
| `V2_SPECIALIST_PLANNING_ENABLED = False` | `specialist_planning.py:160`; never read by a gate; `plan_specialist_work` is called at `v2_dev_runtime.py:2274` | Dead constant; stale docstring |
| `_read_scales` | `dimension_annotations.py:1829-1851`; no caller | Dead/legacy scale reader |
| `Point` import | `spatial_geometry.py:31`; no `Point(...)` construction | Unused import |
| `read_drawing_evidence` Tauri command | `commands.rs:1515`; no production frontend caller (only `demo.ts` override) | Reachable but unused by normal UI |
| `resolve_source` Tauri command | `commands.rs:2271`; no production frontend caller | Unused by normal UI |
| `update_project` Tauri command | `commands.rs:1234`; no production UI caller | Unused by normal UI |
| `migrate_project` | Registered in Rust (`lib.rs:367`); no frontend wrapper | Unused by normal UI |
| `local-vlm-status`, `vlm-assist` bridge commands | `bim_bridge.py:4289,4300`; not called by Rust | Not wired |
| `pause_analysis` | Command exists in all builds; the installed UI control is hidden | Engine honors pause; UI not activated |
| Adaptive plan in frontend | `review_contract.py:4968` emits `adaptive_analysis`; `types.ts:1443-1530` has no property; no production renderer | Contract-only, not rendered as a plan |

---

## 3. End-to-end architecture

### 3.1 Repository structure and entry points

| Layer | Entry point | Responsibility |
|---|---|---|
| Desktop shell | `desktop/src-tauri/src/main.rs:4-6` → `lib.rs::run` | Tauri app, commands, paths, jobs |
| Bridge | `desktop/bridge/bim_bridge.py:3939-4708` | CLI subcommands, JSON envelope, DB open/write policy |
| Engine core | `bim_engine/controller.py:155` (`ProcessingController`) | Discovery, manifest, extraction, run status |
| Indexing | `bim_engine/indexing.py:206` (`IndexingController`) | Identity, references, views, dimension evidence |
| Detection | `bim_engine/detection.py:136` (`DetectionController`) | Adaptive plan, comparison pass, all rules |
| V2 engineering | `bim_engine/v2_dev_runtime.py:1984` (`run_v2_dev_analysis`) | Specialist plan, orchestrator, durable ledger, visual/provider follow-up |
| Contract | `bim_engine/review_contract.py` | Read-only review projection |
| Reports | `bim_engine/report_pdf.py` | Management and detailed PDFs |
| Assistant | `bim_engine/review_assistant.py` | Offline deterministic Q&A |
| Frontend | `desktop/src/main.ts:319-399` | Shell, views, polling |

### 3.2 Normal full-review path

The installed normal full review is **V1 `detect` followed by V2 `visual`**, in one job:

```
Rust start_analysis
  → engine run-source-status
  → engine scan (if needed)
  → pipeline --step extract   → ProcessingController.process
  → pipeline --step index     → IndexingController.index_run
  → pipeline --step detect    → DetectionController.detect
        ├─ build_adaptive_plan + record run_event (observational)
        ├─ run_native_dimension_comparison (V1 comparison pass)
        └─ run ALL_RULES (R-A1 … R-I1)
  → pipeline --step visual    → _run_visual
        ├─ analysis_mode = v2_engineering → _run_v2_analysis
        │     → plan_specialist_work
        │     → run_from_plan (deterministic specialists; optional provider)
        │     → persist comparisons / findings / questions
        └─ analysis_mode = v1 → VisualController (legacy/visual AI path)
```

**Important:** the frontend’s normal full review sends `analysis_mode: "v2_engineering"`, `offline_full_review: true`, `ocr: true` (`desktop/src/views/verkefni.ts:762-767`). The installed build’s `v2_runtime_available` returns true for installed, installed-dev and installed-pilot; portable requires `BIM_V2_DEV=1` (`desktop/src-tauri/src/commands.rs:3523-3544`). Therefore the V1 cloud visual path (`VisualController` with DeepSeek) is **not the ordinary installed full-review path**; it is a legacy/optional path reachable only where V2 is unavailable or the V2 mode is not selected.

#### Stage-by-stage contract

| Stage | Entry point | Principal functions | Input | Output | Persistence | Failure / disabled path |
|---|---|---|---|---|---|---|
| Import / scan | Rust `create_project` → bridge `scan` | `cmd_scan`, `ProcessingController.create_run`, `_discover` | Folder, PDFs | Run id, manifest, input occurrences | `runs`, `run_files`, `run_inputs`, `run_input_pages` | Non-PDF/corrupt/encrypted/zero-page/disappeared are explicit dispositions; never analysed as PDFs |
| Extract | bridge `pipeline --step extract` | `ProcessingController.process`, `extract_page` | PDF pages | Text spans, vector primitives, page frame, image-block metadata | `pages`, `text_*`, `page_geometry` | Page failure recorded; resume retries; OCR not involved yet |
| Index | bridge `pipeline --step index` | `IndexingController.index_run`, `index_page`, OCR integration | Extracted page + optional OCR | Identity, title block, references, markers, views, dimension annotations/chains | `drawing_identities`, `titleblock_fields`, `markers`, `references`, `drawing_views`, `dimension_annotations`, `dimension_chains` | Per-page failure recorded; OCR failure preserves native evidence and records explicit limited/failed status |
| Reconcile | bridge `pipeline --step reconcile` | `IndexingController.reconcile`, `reconcile.py` | Indexed references | Resolved graph edges | `relationship_nodes`, `relationship_edges` | Unresolved/ambiguous remain explicit |
| Detect (V1) | bridge `pipeline --step detect` | `DetectionController.detect`, `build_adaptive_plan`, `run_native_dimension_comparison`, `ALL_RULES` | Indexed evidence | Findings, comparisons, rule evaluations, adaptive plan | `findings`, `visual_comparisons`, `rule_evaluations`, `run_events` | A failing rule is recorded and does not abort the pass; comparison failure fails closed |
| Visual / V2 | bridge `pipeline --step visual` | `_run_visual` → `_run_v2_analysis` → `plan_specialist_work` → `run_from_plan` | Persisted collection/graph/snapshot | Deterministic specialist results, V2 comparisons, open questions, optional provider observations | `visual_*`, `visual_comparisons`, `visual_findings`, `run_events` | Pause/stop is durable; provider absent = deterministic-only; live dispatch requires content-bound consent |
| Contract | bridge `review-contract` | `build_review_contract` | Persisted run | Read-only Results/PDF projection | None (read-only) | Missing run/schema/version is explicit; stale source is marked stale |
| Reports | bridge `review-report` | `build_report_data`, `render_report` | Contract data + source PDFs | Management or detailed PDF with evidence crops/markers | Report file written to native Save path | Unavailable source is stated, never invented |
| Assistant | bridge `review-assistant` | `ask_review` / deterministic intent engine | Contract facts, optional selected record | Bounded Icelandic answer + evidence links | None (read-only) | Unsupported question/ambiguous reference returns clarification, never a guessed answer |

### 3.3 Architecture diagram

```mermaid
flowchart TD
    A[Tauri 2 shell<br/>Rust commands + job runner] -->|one JSON envelope| B[bim_bridge.exe<br/>frozen CPython 3.12]
    B --> C[Discovery + SHA-256<br/>PDF-only]
    C --> D[Native extraction<br/>PyMuPDF text + get_cdrawings]
    D --> E[Optional local OCR<br/>RapidOCR/ONNX CPU]
    D --> F[(SQLite schema v18<br/>pages, text_spans, page_geometry)]
    E --> F
    F --> G[Indexing<br/>identity, title block, references, markers]
    G --> H[Views + view-local scale<br/>drawing_views / view_segmentation]
    H --> I[Dimension evidence<br/>annotations, tagged chains, stages A–G]
    I --> J[V1 DetectionController<br/>adaptive plan + comparison pass + 10 rules]
    J --> K[V2 engineering<br/>specialist plan + orchestrator + durable ledger]
    K --> L[(comparisons / visual_findings / questions)]
    J --> M[(findings / rule_evaluations)]
    F --> N[Review contract<br/>read-only projection]
    M --> N
    L --> N
    N --> O[Results UI<br/>PDF.js + evidence overlay]
    N --> P[Management PDF]
    N --> Q[Detailed PDF]
    N --> R[Offline deterministic assistant]
    K -. optional live consent .-> S[DeepSeek / OpenAI-compatible / Ollama]
    K -. optional local .-> T[llama.cpp local VLM<br/>not packaged]
```

### 3.4 Major evidence contracts and persistence

Schema version **18** (`constants.py:SCHEMA_VERSION = 18`). Key tables (`storage.py`):

| Table | Content | Producer |
|---|---|---|
| `runs`, `run_files`, `run_pages`, `run_inputs`, `run_input_pages` | Run, source occurrence, page, input accountability | `controller.py`, Core 2 |
| `source_files`, `pages`, `text_blocks`, `text_lines`, `text_spans` | Native extraction | `controller.py`, `storage.py` |
| `page_geometry` | zlib-compressed native vector primitives, one row per page | `controller.py`, `storage.py:2257-2360` |
| `drawing_identities`, `titleblock_fields`, `text_groups` | Printed identity and title-block evidence | `indexing.py`, `drawing_identity.py` |
| `markers`, `references`, `reference_candidates`, `relationship_nodes`, `relationship_edges` | Markers, printed references, cross-drawing graph | `indexing.py`, `reconcile.py` |
| `dimension_chains`, `dimension_candidates`, `dimension_annotations`, `drawing_views` | Dimension evidence, chains, views | `indexing.py`, `dimension_annotations.py`, `drawing_views.py` |
| `ocr_runs`, `ocr_regions`, `ocr_lines`, `ocr_hypotheses`, `ocr_cache` | OCR provenance, observations, reusable cache | `ocr_integration.py`, `ocr_store.py` |
| `analysis_completeness`, `analysis_run_completeness`, `analysis_run_passes`, `analysis_run_pass_completeness` | Pass-scoped read/identity coverage | `ocr_integration.py`, `analysis_coverage.py` |
| `rule_definitions`, `detection_runs`, `detection_states`, `rule_evaluations` | Rule registry and per-rule outcomes | `findings_store.py`, `detection.py` |
| `findings`, `finding_groups`, `finding_drawings`, `finding_evidence` | Deterministic findings and evidence | `findings_store.py` |
| `visual_runs`, `visual_tasks`, `visual_renders`, `visual_observations`, `visual_comparisons`, `visual_assessments`, `visual_findings`, `visual_usage`, `visual_coverage`, `visual_links`, `visual_regions` | Visual/V2 evidence and comparisons | `visual_controller.py`, `v2_dev_runtime.py`, `v2_comparison.py` |
| `review_events` | Append-only human review history and run events | `review_mutation.py`, `adaptive_analysis.py` |

### 3.5 Persistence and restart behavior

- Extraction is per file/page; a failed page is recorded and retried on resume (`controller.py:910-998`).
- Indexing is per page; existing evidence is replaced atomically for that page (`indexing.py:680-935`).
- Detection is per rule with durable rule states; a resume re-runs only pending/running rules (`detection.py:240-388`). The detection resume path reuses a completed detection when rule set and index digest are unchanged (`bim_bridge.py:_run_detect`).
- V2 uses a durable run ledger (`v2_durable.py`), explicit pause/resume, and never automatically replays an uncertain external request; `release-uncertain` is the only retry path.
- Human review is append-only (`review_events`) and is preserved across re-indexing; source changes mark derived results stale.
- The bridge’s read commands open SQLite with `mode=ro` and `PRAGMA query_only=ON`; they refuse to fabricate an empty database (`bim_bridge.py:299-352`).

### 3.6 Duplicated processing and disconnected paths

| Observation | Evidence | Consequence |
|---|---|---|
| Two planners | `adaptive_analysis.build_adaptive_plan` (V1) and `specialist_planning.plan_specialist_work` (V2) | The installed full review produces two plans; only the V2 plan actually selects specialists. AE-1’s plan is not a controller for V2. |
| Two dimension evidence paths | V1 comparison uses `native_tagged_dimension_observations` + `general_annotation_dimensions` (`native_dimension_comparison.py:1865-1939`); V2 uses `extract_native_dimensions` + `localized_dimension_observations` (`specialist_planning.py:2417-2445`) | Different observation families and admission rules; the review contract dedupes overlapping comparisons/findings (`review_contract.py:1144,1303,2627,1982`). |
| V1 visual AI and V2 provider path | `VisualController` (V1) vs `run_v2_dev_analysis` (V2) | V2 is the installed path; V1 visual/cloud is legacy/optional. |
| Read-only grid work not admitted | `grid_axes.py`, `grid_correspondence.py` | Real engineering classifications exist but are explicitly `read_only_*_not_admitted`; they do not feed comparisons. |
| Frontend does not render adaptive plan | `review_contract.py:4968` vs `types.ts:1443-1530` | The plan is available in the contract but not shown as a plan/check ledger. |
| Local VLM not wired | `local_vlm.py`, `vlm_assist.py`; bridge commands not called by Rust | Development capability only. |
| Unused commands | `read_drawing_evidence`, `resolve_source`, `update_project`, `migrate_project` | Dead API surface. |

---

## 4. Engineering capability matrix

### 4.1 Document reconnaissance

| Capability | Implementation | What it actually does | Status |
|---|---|---|---|
| PDF discovery and content identity | `discovery.py:70-145` | Recursively lists `.pdf`; SHA-256; records every non-PDF as unsupported | Active |
| Page classification (native/raster/mixed) | `ocr_policy.assess_page` (`ocr_policy.py:515-620`) | Produces `PageContentClass` from text layer, image coverage, vector paths, metadata and region signals | Active when OCR policy runs |
| Native text reliability | `textgroups.text_reliability`, OCR policy `native_text_unreliable` | Replacement/control/private-use characters, script and lexical signals mark a region unreliable and require OCR | Active |
| Discipline identification | Title-block field `discipline` (`drawing_identity.py:109`); `adaptive_analysis._normalized_discipline` | Extracts and normalizes a printed discipline string; only `structural` has implemented discipline-specific observation families | Active but not routing |
| Drawing type/category | Title-block `drawing_type`, `drawing_category` (`drawing_identity.py:109-110`) | Extracted and displayed; not used to choose checks | Active |
| Title-block detection | `titleblock.py:382-500`; `drawing_identity.extract_titleblock` | Labeled, spatial and fallback hypotheses; profile-specific layouts (`tekla_is`, `verkis_is`, `default`) | Active |
| Printed drawing identity | `drawing_identity.build_identity` | Drawing number, project, revision, issue, date, scale, agreement, authority, ambiguity | Active |
| Revision identification | Title-block fields; `native_dimension_comparison._revision_pair_proof` | Revision/issue extracted; cross-revision admission requires complete non-placeholder printed identity and native field authority | Active |
| Sheet/drawing relationships | `references.py`, `reconcile.py`, `cross_drawing.py` | Printed references, callouts, markers, target resolution, graph edges | Active |
| Drawing-set reconciliation | `drawing_set_review.py` | Read-only review groups/occurrences for unresolved targets/views | Active, not a finding rule |

**Limitation:** identity extraction is profile-assisted but not layout-general. It supports Tekla and Verkis layouts plus a generic fallback and an OCR path. It does not infer arbitrary title-block geometry from a learned model. On the 19-family real corpus, the baseline recorded 466/469 pages with `identity_source=none` and only 3 title-block identities; later native/OCR work recovered some families but the declared blind validation still recovered 0 native identities.

### 4.2 Native PDF extraction

**PyMuPDF APIs actually used (PROVEN FROM SOURCE):**

| API | Location | Use |
|---|---|---|
| `fitz.open` | `extraction.py:308` | Open document |
| `page.rect`, `page.mediabox`, `page.cropbox`, `page.rotation` | `extraction.py:573-584` | Frame and rotation |
| `page.get_text("dict")` | `extraction.py:587` | Blocks/lines/spans, bboxes, directions, fonts, origins, image-block metadata |
| `page.get_cdrawings()` | `extraction.py:489` | Primary native vector path/item extraction |
| `page.get_drawings()` | `extraction.py:491` | Deterministic fallback only |
| `page.get_pixmap(matrix=..., clip=..., alpha=False)` | `visual_rendering.py:324-326` | OCR/report rendering |
| `page.set_rotation(0)` / restore | `visual_rendering.py:221-228,320-331` | Rotation-neutral rendering for a single pixmap |
| `page.get_images` / `extract_image` | **not used** | No image bytes/transform extraction |
| Explicit `clip=` in text/vector extraction | **not used** | Whole page frame |

**What is preserved:** text spans with block/line/span numbers, text, bbox, origin, font, size, flags, colour, ascender/descender, direction, bidi, char count. Vector primitives: solid/dashed line segments, short diagonal ticks, curve chords, style, width, path/item, sequence number, layer. Rectangle/quad path items are expanded into edges; curves are reduced to start/end chord (no Bézier control points). A defensive cap of 150,000 primitives per page applies.

**Coordinate model:** all persisted text/vector coordinates are in the **unrotated CropBox frame with origin (0,0)**. `PageCoordinateFrame` maps stored↔display for 0/90/180/270; unsupported rotations are refused. Detectors may interpret layout in the display frame but must persist stored-frame coordinates. The non-zero-CropBox-origin case is asserted verified in a comment but was not re-proven by this audit.

**What is not extracted:** image bytes, image transforms, optional content groups/layers, PDF annotations/links, hatch/fill semantics, Bézier geometry beyond chords, embedded OCG visibility state, text trace/character geometry. No CAD primitives exist.

### 4.3 Raster and OCR

| Capability | Implementation | Actual behavior | Boundary |
|---|---|---|---|
| Rasterization | `visual_rendering.render_clip` (`visual_rendering.py:296-352`) | `get_pixmap` at 200 dpi default, 300 dpi fallback for image-dominant/low-contrast; adaptive zoom bounded by max pixels; rotation neutralized around the pixmap call | Render only; no geometry extraction |
| Preprocessing | `ocr_integration.py:1366-1389`; `ocr_policy.py:485-487` | `none` or `adaptive_contrast` (grayscale autocontrast); no binarization/denoise/line removal | Text-oriented |
| OCR engine | `ocr_engine.py` | RapidOCR 3.10.0 + ONNX Runtime 1.31.0 CPU; pinned local models; SHA-256 verification; no download branch | Text boxes only |
| Orientation | `ocr_engine.py:542-554,1265-1307`; `ocr_integration.py:1133-1138,1634-1659` | 90° pre-rotations, four-turn title-block consensus, ±5° deskew candidates, orientation hints from native direction | OCR text direction, not drawing geometry |
| Text-region identification | `ocr_policy.region_need` (`ocr_policy.py:406-512`) | Title/reference/notes/dimension/body roles; region need from native absence/sparsity/corruption/image dominance; role priority | Region plan only |
| Line/endpoint detection | **none** | No Hough/LSD/contour/skeletonization raster line detector | This is the hard boundary |
| OCR-to-native reconciliation | `ocr_fusion.py:64-66,704-855` | `AGREEMENT`, `CONFLICT`, `OCR_ONLY`; IoU/containment/proximity match; native authoritative | Text only |
| Raster-derived engineering evidence | `ocr_engineering_evidence.py` | OCR-only/conflict numeric spans admitted to the annotation layer with provenance; Level A/B/C | Level C requires an existing admitted native element-bound chain and native-only comparison context |

**Exact OCR authority boundary:** an OCR-origin annotation can never reach geometric stage D (`dimension_subject_binding.py:861-871`). OCR Level C is only “admitted to an existing V1 type-level comparison” when an existing admitted element-bound chain has a native-only comparison context and the OCR observation is exactly bound to it. Without that chain, a corroborated OCR value is Level B, advisory. A native/OCR conflict is never admitted to comparison; native text remains authoritative. Title-block/reference/notes roles cannot supply a dimension value. OCR confidence below 0.80 is refused. The accepted numeric form is a bare 2–5 digit value in 50–20,000; `S2`, `5000 mm`, class notes and arbitrary digit strings cannot enter the chain-number slot.

**Raster engineering conclusion:** the application can read printed values from scans, but it cannot independently establish raster line/termination/scale geometry. Therefore a scanned sheet cannot supply an admitted geometric dimension comparison. This is not a configuration issue; the algorithm does not exist.

### 4.4 Dimension analysis

| Capability | Implementation | What it actually does |
|---|---|---|
| Dimension candidate | `dimension_annotations.py:3205-4335` | Bare 2–5 digit text, size 4–14 pt native (4–20 pt OCR), H/V, outside title-block/border, value 20–20,000 |
| View-local scale | `drawing_views.py:432-472,573-699,941-1244`; `dimension_annotations.py:3312-3317` | Scale token must match `1:N` (5–500); grouped with nearest heading; view assignment supplies `applicable_scales`; no page-global fallback when a view cannot be grounded |
| Dimension line | `dimension_annotations.py:2092-2269` | Candidate window around text; solid/dashed H/V; group within 0.75 pt; line through text rejected; `line_segment` or `broken_line` reconstruction; scale-agreeing span preferred |
| Terminations | `dimension_annotations.py:1866-1963` | Tick or perpendicular extension line within axis/perpendicular tolerance; ranks extension line over tick, then anchor distance, centre distance, length |
| Measured span | `dimension_annotations.py:1966-2021,3753-3760` | Span from boundary anchors; a stroke span that disagrees with scale may be replaced by a termination-bounded span only if the correction itself passes 2% scale agreement and is not wider than the stroke span |
| Status | `dimension_annotations.py:2298-2305` | `supported` = scale + 2 terminations; `partial` = scale + 1; `ambiguous` = 2 terminations but scale disagrees; `refused` otherwise |
| Dimension chains | `tagged_dimensions.py` | `S` tag grammar, printed mm value, footprint match, termination and leader evidence; sheet/identity scale authority |
| Repeated/conflicting dimensions | `duplicate_dimension.py:563-787` | R-I1; same closed footprint, view, orientation, explicit scale; equal = corroboration; different = one advisory inquiry |
| Rotated dimensions | `extraction.PageCoordinateFrame`; `duplicate_dimension` uses stored-frame footprint axis | Rotation handled in extraction and evidence framing |
| Dimension-to-view | `drawing_views.py:1478-1757`; `dimension_annotations.py:3312-3317` | Containment, proximity, local declaration, ambiguity refusal |
| Dimension-to-object | `dimension_annotations.py:2353-2475` (footprint), `986-1169` (mark), `1189-1329` (member profile), `1468-1708` (leader), `1801-1826` (view heading), `2499-2565` (size note) | Multiple subject rules, each fail-closed |

**Why many dimensions do not obtain a qualified footprint:** see §5.2. The root cause is not a single bug; the dominant class is that no closed native rectangle exists near the measured boundaries, and many engineering dimensions are not measurements of a closed object at all.

### 4.5 Geometric and semantic subject analysis

| Capability | Implementation | Admission | Current real result |
|---|---|---|---|
| Closed footprint near measured boundaries | `dimension_annotations._associate_geometry` (`2353-2475`); `spatial_geometry.rectangles_with_axis_bounds` | Four real strokes; boundaries match within 1.0 pt; distance to line; page-size guard; competing footprint ambiguity | Dominant path when it exists |
| Printed element mark | `_mark_association` (`986-1169`) | Mark inside footprint, within measured span, near line/near-edge band; two different marks = refusal | 32 `type_level_printed_mark` subjects on 44-sheet |
| Member profile designation | `_member_profile_association` (`1189-1329`) | Elongated footprint aspect ≥ 3.0; label parallel to long side; measures short side; native text; unique designation | 22 `type_level_member_profile` subjects |
| Leader-bound component | `_leader_component_association` (`1468-1708`) | Real native leader path ≤ 4 segments/400 pt; label outside footprint; boundary match; no crossing; two designations = ambiguity | 2 stage-E rows in 19-family corpus; 16 `view_component_designation` in 44-sheet audit |
| View-heading subject | `_view_heading_association` (`1801-1826`) | Recognized view word + element mark + local scale; largest dimension retained as view overall extent | 1 `view_overall_extent` in one run |
| Note binding | `_note_binding_for_pair` (`2499-2565`) | Note above footprint, centered, bounded distance; `value_independent=False` | Cannot establish stage E |
| View segmentation | `drawing_views.py:941-1244`; `view_segmentation.py:335-659` | Closed frame or geometry-cluster; headings and shared denominator; ambiguity refused | Real G4B split: 29 → 36 views on one family |
| Grid-axis classification | `grid_axes.py` (read-only) | Two printed axes + two native grid lines + crossing dimension + scale + 0.1% agreement | 108 confirmed observations / 98 primary pairs on 44-sheet; not admitted |
| Cross-page grid correspondence | `grid_correspondence.py` (read-only) | Shared ≥3-axis interval, two spans, same scale, direction, project and identity authority | 2 confirmed systems on 44-sheet; not admitted |
| Printed callout / source pointer | `printed_callouts.py`, `source_pointer.py` | Callout marker + unique target view; pointer localization to component/region | 5 callouts; 2 region/assembly correspondences; 0 same-subject |
| Duplicate submission | `duplicate_submission.py:1047-1394` | Distinct source docs, native project/title/scale, distinct dates, page-structure Jaccard ≥ 0.90, exact native geometry match | 1 real equality (1445 mm) |
| Cross-revision | `native_dimension_comparison.py:1213-1328,4560-4692` | Same complete printed base, distinct revisions, native field authority, shared explicit mark | Implemented; refuses missing/ambiguous/OCR identity |
| Type-level identity | `dimension_subject_binding.py:286-387` | `(normalized element, property, direction)`; value-independent | Dominant identity scope |
| Physical instance identity | `dimension_subject_binding.py:323-361` | `view_component_instance` only for leader-bound component designations | 2 real rows; no cross-drawing physical identity |

**Which relationships are grounded:** documentary references and target-page resolution; title-block identity agreement; view membership and view-local scale; a closed footprint when it exists; explicit printed marks/profiles/leaders; duplicate submission; cross-revision with complete printed authority.

**Which remain unsupported:** cross-drawing same-instance correspondence; cross-view same-subject correspondence without a validated printed relation; grid-based engineering correspondence as comparison authority; semantic element types beyond the explicit printed mark/profile/leader/view-heading rules; any discipline-specific semantic model.

**Intersection, adjacency and topology.** There is no general polygon overlay/adjacency engine. Current logic is:
- Shapely `STRtree` lookup over `LineString`/`box` primitives (`spatial_geometry.py:241-326`);
- custom point/segment distance, rectangle containment, near-edge bands and axis-bound rectangle reconstruction (`spatial_geometry.py:328-828`);
- union-find over a spatial hash grid for view clustering (`view_segmentation.py:209-297`);
- BFS over line segments for leader paths (`dimension_annotations.py:1468-1565`);
- rectangle containment/proximity for view and footprint assignment.

This is sufficient for the current rules but is not a topological model of the drawing. There is no polygon union, no face/region graph, no line arrangement and no true adjacency graph. That is a deliberate gap to keep in mind when considering Shapely/GEOS expansion.

### 4.6 Deterministic rule matrix

Registry: `ALL_RULES` at `rules.py:1048-1064`; `RULE_SET_VERSION` 3.3.0. Eight genuine evaluators, two deferred placeholders.

| Rule | Implementation | Engineering purpose | Required evidence | Output | Normal full review | Real-world evidence |
|---|---|---|---|---|---|---|
| **R-A1** | `rules.py:175-290` | Filename vs title-block drawing number disagreement | `drawing_identities`, both identifiers, normalized disagreement | `warning` finding | Yes | Active |
| **R-B1** | `rules.py:298-406` | Same callout marker points to ≥2 resolved targets | `markers`, `references`, resolved callouts | `warning`/`inquiry` finding | Yes | 20 marker-target findings on 116-sheet |
| **R-C1** | `rules.py:414-442` | Marker-to-view identity correspondence | Markers/references only | **Deferred**: one run-scope `EVAL_DEFERRED_VISUAL`; no finding | Registered, no evaluator | Placeholder; adaptive registry `implemented=False` |
| **R-D1** | `rules.py:450-591` | Unresolved/foreign/typo/malformed printed reference | References + candidates | `inquiry` finding for typo/malformed/missing | Yes | 18 unresolved-target findings on 116-sheet |
| **R-E1** | `rules.py:599-677` | Two pages carry the same drawing identity | `drawing_identities`; sheet-code exception | `warning` finding | Yes | Active |
| **R-E2** | `rules.py:680-734` | An ambiguous reference resolves to ≥2 exact targets | References + exact candidates | `warning` finding | Yes | Active |
| **R-F1** | `rules.py:742-878` | Reciprocal section marker mismatch (plan↔elevation) | Typed markers, resolved refs, plan/elevation categories | `inquiry` finding when reciprocal mismatch | Yes | Active |
| **R-G1** | `rules.py:886-910` | Cross-sheet numbering consistency | Resolved references only | **Deferred**: one run-scope `EVAL_DEFERRED_VISUAL`; no finding | Registered, no evaluator | Placeholder; adaptive registry `implemented=False` |
| **R-H1** | `rules.py:918-1041` | Drawing-set identity convention consistency | `drawing_identities`; dominant prefix/signature | `inquiry` finding | Yes | 1 inquiry on 44-sheet |
| **R-I1** | `duplicate_dimension.py:563-787` | Same measured closed-footprint extent printed with different values | Supported annotation, explicit scale, closed footprint, view, orientation, mm unit | `inquiry` per conflicting group; equal = `EVAL_CLEAN` | Yes | 8 corroborated / 0 conflicts on 116-sheet; 1 corroborated / 0 on 44-sheet; 1 synthetic conflict |

**Rule-set defects found:** R-C1 and R-G1 are registered and executed but are deferred stubs; they complete with `EVAL_DEFERRED_VISUAL` and do not block `engineering_complete` (`detection.py:426-435`). The `rules.py` module docstring lists them as implemented and omits R-I1. The adaptive registry correctly marks them `implemented=False`.

#### Persistence, Results and report integration, test evidence

- **Persistence:** every rule evaluation is stored in `rule_evaluations`; every finding is stored in `findings` + `finding_groups` + `finding_drawings` + `finding_evidence`; comparison records are stored in `visual_comparisons` (V1 and V2 adapters); open questions are a durable V2 projection. Detection status and per-rule states are durable and resumable.
- **Results:** phase-3 findings appear in the Findings table; comparisons appear in the Comparisons section and the two-pane detail modal; coverage and rule limitations appear in the coverage card; review history is append-only. The adaptive plan itself is not rendered as a dedicated panel.
- **Reports:** management and detailed PDFs render findings, comparisons, evidence crops, coverage, limitations and review state. Evidence crops are rendered from the original registered PDFs, only at recorded exact/approximate locations; an unavailable source is stated, never invented (`report_pdf.py:1644-1733`).
- **Tests:** `tests/test_rules_phase3.py`, `test_duplicate_dimension.py`, `test_dimension_annotations.py`, `test_tagged_dimension_chains.py`, `test_spatial_dimension_engine.py`, `test_core3a_cross_view.py`, `test_core3b_cross_revision.py`, `test_generalization_4a_duplicate_submission.py`, `test_generalization_4c_subject_binding.py`, `test_generalization_4d_leader_component.py`, `test_core_q10_grid_axes.py`, `test_core_q12_grid_correspondence.py`, `test_adaptive_analysis.py`, plus the real-drawing regression test.
- **Real-world evidence:** see §5.3 and Appendix C. The most important qualification is that the 44-sheet reference is non-blind and the 19-family corpus is partially raster; no untouched blind family exists.

### 4.7 Comparison families

All V1 comparison families share `skill_dimension.compare_dimension_pairs` (`skill_dimension.py:2338`). Only a `different` outcome creates an advisory finding; `equal` is a completed comparison with no finding; refusals are explicit comparison records/coverage gaps.

| Family | Implementation | Admission | Scope | Output |
|---|---|---|---|---|
| Native type-level page pair | `native_dimension_comparison.py:4207-4237`; `_admitted_observations` at `1865-1939` | Current index, compatible `INDEX_RULE_VERSION`, no stale evidence, native tagged chain or admitted general annotation, element type column, mm, width/depth, explicit mark, `VALID_OK`, page identity/source/revision/project | Cross-drawing type-level | Equal/different comparisons; different = advisory `conflicting_dimension` inquiry |
| Same-sheet cross-view | `cross_view_comparison.py:1018`; pass at `native_dimension_comparison.py:3693` | Two views with printed headings and compatible explicit scales; chain tag/footprint inside the same closed-frame view; exactly one reading per view | Same sheet, two views | Equal/different; different = advisory finding |
| Cross-revision | `native_dimension_comparison.py:4560-4692`, proof at `1213-1328` | Complete non-placeholder printed base, distinct explicit revisions, native revision/project authority, shared explicit mark, current source, native-only observations | Same base drawing, two revisions | Different = `revision_dimension_change` advisory inquiry; equal = comparison |
| Duplicate submission | `duplicate_submission.py:1047-1394` | Distinct source docs, native project/title/scale, distinct dates, different hashes, Jaccard ≥ 0.90, exact geometry match, no competing printed number | Two submissions of one sheet | Different = advisory `conflicting_dimension` with classification `duplicate_submission_change`; equal = comparison |
| View-reference subject scope gate | `view_references.py:2380`; gate at `native_dimension_comparison.py:2145` | Callout resolves to exactly one target view; both readings in referenced views; same value-independent subject | Cross-drawing scope constraint | Admission/refusal only; no comparison by itself |

### 4.8 Engineering skills and V2 specialists

| Skill | Version | What it does | Where active |
|---|---|---|---|
| `dimension_consistency` | V2 skill 1.6.0; V1 persisted comparison skill version 1.7.0 | Deterministic extraction/comparison of dimension observations; page and relationship scope; conflicts/equalities/refusals | V2 planner/executor; V1 comparison uses the same comparator but a different observation adapter |
| `evidence_finding_validation` | 1.0.0 | Classifies evidence as verified/extracted/interpreted/unvalidated; rejects restatement and numeric-only addition | V2 executor and Phase 8 dimension stage |

**V2 planner:** `specialist_planning.py` `SPECIALIST_PLANNER_VERSION` 1.8.0; `plan_specialist_work` builds contexts, routes skills with a subject gate, derives requirement evidence, drops relationship requirements without a resolved graph edge, adds evidence-gap/non-comparable/relationship/uncompared questions, and returns a read-only plan. `run_deterministic_specialists` executes exactly the two shipped executors; a skill with no executor is `skipped`, never silently complete.

**Dimension observation families in the V2 path:** `extract_native_dimensions` reads concrete-cover specification notes, tagged levels, grid-axis span measurements, and printed measurements; `native_tagged_dimension_observations` reads element-bound chains; general annotations are a separate V1 adapter; `localized_dimension_observations` projects validated model-localized observations. These are not all interchangeable; each carries a different `basis` and admission status.

### 4.9 Read-only classifications and projections (not engineering checks)

| Module | Version | What it produces | Authority |
|---|---|---|---|
| `grid_axes.py` | 1.0.0 | Confirmed/inset/ambiguous/scale-refused grid-span classifications | `read_only_classification_not_admitted` |
| `grid_correspondence.py` | 1.2.0 | Cross-page grid-system correspondence | `read_only_correspondence_not_admitted` |
| `view_references.py` | `view-reference/1.5.0` | Navigation links, target views, revision-difference note | `comparison_admitted=false`; no comparison writer |
| `drawing_set_review.py` | `drawing-set-review/1.1.0` | Review groups/occurrences for unresolved/ambiguous references | Review question, not a finding |
| `source_pointer.py` | 1.0.0 | Callout pointer localization to component/region | Evidence provenance; no finding |
| `dimension_subject_binding.py` | 1.3.0 | Stages A–G and value-independent subject evidence | Admission evidence; no comparison writer |

### 4.10 Discipline coverage

| Discipline | Implemented checks | Evidence |
|---|---|---|
| Structural | Native concrete-cover specification comparison; native tagged level comparison; native tagged element dimension chain comparison; generic dimension equality/duplicate-extent checks | `adaptive_analysis.IMPLEMENTED_DISCIPLINE_CHECKS`; `skill_dimension.py:786-1060` (cover), `1150-1267` (level/axis/measurement), `tagged_dimensions.py` |
| Architectural | None discipline-specific; generic documentary/geometry only | `_page_escalations` emits `discipline_specific_checks: not_implemented` |
| Plumbing | None discipline-specific | Same |
| Electrical | None discipline-specific | Same |
| HVAC / fire / other | None discipline-specific | Same |

The application extracts a `discipline` string but does not route checks by it except to report that no discipline-specific check exists for non-structural disciplines.

---

## 5. Geometry and evidence recovery analysis

### 5.1 The evidence-stage model A–G

Defined in `dimension_subject_binding.py:76-92`; persisted inside `dimension_annotations.evidence_json.geometric_subject` (`dimension_annotations.py:4273-4286`). The SQL `stage` column is **not** this model; it stores annotation stages (`dimension_annotation`, `geometric_association`, `note_bound_local_detail`).

| Stage | Name | Exact qualification |
|---|---|---|
| A | `printed_value_recognized` | Printed value and non-empty text |
| B | `dimension_line_and_terminations_qualified` | A + real dimension line + both boundary coordinates + exactly 2 terminations + positive span |
| C | `view_membership_qualified` | B + `view_key` + `view_scale_status="explicit"` + non-empty applicable scales + assignment not unknown/ambiguous |
| D | `measured_geometric_span_established` | C + `evidence_origin="native"` + status `supported` + 2 anchors bound to boundaries within 1.0 pt + 2% scale agreement + denominator in applicable scales + no competing scale-consistent span |
| E | `engineering_property_subject_qualified` | D + explicit value-independent subject (printed mark, member profile, view heading, leader-bound component) |
| F | `cross_view_subject_correspondence_qualified` | Initially withheld; later attached from an admitted printed callout; a subject-level claim also requires native printed page identity; region/assembly can be admitted without subject identity |
| G | `comparison_admitted` | Always false in this module; owned by the comparison pass |

**Hard boundary:** stage D requires native evidence. OCR-origin annotations cannot reach D–G. The stage model is monotonic; a failure stops promotion.

**Important terminological trap:** OCR “Level C” (admitted to an existing type-level comparison) is unrelated to geometric “Stage C” (view membership qualified). Do not conflate them in UI, reports or future code.

### 5.2 Why supported dimensions fail to obtain a qualified footprint

The best available classification is CORE-Q2 (`snapshots/core_q2/gap-classification.json`), measured on a 1,549-annotation unassociated-supported population:

| Engineering class | Count | Meaning |
|---|---:|---|
| `E_no_closed_subject_geometry` | 1,345 | No closed native footprint near the measured boundaries (86.8%) |
| `B_subject_mark_absent_from_eligible_evidence` | 74 | A mark exists but is not in the eligible evidence/position |
| `D_mark_belongs_to_another_object` | 31 | The mark belongs to a different object/property |
| `F_ambiguous_subject_requires_refusal` | 18 | Competing subject candidates; refusal is correct |
| `G_unresolved_unknown` | 81 | Not proven either way |
| **Incorrectly rejected extraction** | **0** | No case where an extracted mark was wrongly discarded |

**Reason codes (same population):**

| Reason | Count |
|---|---:|
| `no_closed_rectangle_near_boundaries` | 1,224 |
| `closed_rectangle_between_1_and_2pt` | 92 |
| `nearest_mark_beyond_120pt` | 77 |
| `no_eligible_mark_after_context_filters` | 40 |
| `two_or_more_coequal_closed_footprints` | 20 |
| `only_out_of_band_tokens_on_page` | 19 |
| `closed_rectangle_within_1pt_not_admitted` | 18 |
| `nearest_mark_30_to_120pt_outside_footprint` | 17 |
| `footprint_lost_by_candidate_window` | 15 |
| `only_rebar_and_profile_tokens_on_page` | 9 |
| `no_mark_shaped_token_on_page` | 8 |
| `nearest_mark_within_30pt_outside_footprint` | 8 |
| `view_heading_but_not_the_overall_extent` | 2 |

CORE-Q4 later recovered 14 of the 15 `footprint_lost_by_candidate_window` rows; the 15th is a tolerance-blended endpoint artefact deliberately not manufactured.

**Interpretation (INFERRED, strongly supported):** the dominant failure is not a shortage of extracted vector primitives. It is the **closed-rectangle subject model**. A dimension between two grid lines, two wall faces, two opening edges, a member axis and a reference line, or a level datum is not a closed rectangle. The engine’s primary subject rule therefore has no admissible subject for a large class of real engineering dimensions. Adding more geometry will not fix a mismatch between the subject model and the measurement being made.

**Secondary causes:** title-block/scale ambiguity; a mark that is present but outside the narrow near-edge band; competing marks/footprints requiring refusal; dimensions whose boundaries are not exactly the footprint edges; rotated/multi-scale sheets where the wrong scale authority is used (tagged chains use the sheet/identity scale, general annotations use view-local scale).

### 5.3 Quantified coverage — three reference measurements

These are different versions and must not be combined.

| Metric | 44-sheet reference (GENERALIZATION-4H, current) | 116-sheet structural (ADAPTIVE ENGINE-1) | 19-family real corpus (GENERALIZATION-4C/4D) |
|---|---:|---:|---:|
| Pages | 44 | 116 | 469 |
| Native geometry / native text / raster | 40 native geometry, 4 native text, 0 raster | 116 native geometry | mixed; 11 families raster-only |
| Printed identity | 44/44 native | not restated | baseline 3 title-block / 466 none |
| Annotations | 2,983 | not restated | 2,453 |
| Supported | 1,485 | not restated | 82 admitted |
| Ambiguous | 1,113 | not restated | 536 |
| Observed | 217 | not restated | 1,610 |
| Refused | 163 | not restated | 220 |
| Partial | 5 | not restated | not restated |
| Stage D geometric spans | 884 (886 including E) on 39 pages | not restated | 82 (80 D + 2 E after G4D) |
| Stage E semantic subjects | 2 | not restated | 2 (one family) |
| Stage F/G | 0 / 0 | not restated | 0 / 0 |
| Comparisons | 13 equal type-level, 5 distinct claims | 0 dimension findings | 1 equal (G4A 1445 mm) |
| Stored findings | 1 documentary inquiry | 38 documentary (20 marker + 18 unresolved) | 0 |
| Admitted view links | 289 (288 cross-drawing + 1 same-drawing) | not restated | not restated |
| Target engineering subjects from view links | 0 | not restated | 0 |
| Review occurrences | 191 in 26 groups | not restated | not restated |

**What this says:** the engine can extract and classify thousands of annotations, but the number that become an engineering comparison is tiny. On the 44-sheet reference, 13 equal comparisons represent 5 distinct value claims; they are type-level equalities, not same-instance agreements and not findings. On 19 real families, **only 8 produced any annotations at all**, and one equality is admitted (a duplicate submission). The application is **extraction-rich on native sheets and comparison-poor everywhere**.

### 5.4 The funnel on the 44-sheet reference

CORE-Q8 recorded the funnel before later corrections:

- 1,602 supported annotations → 55 subject observations (6 distinct identities) → 108 related page pairs → 25 pairs considered → **13 pairs admitted**, 12 suppressed by subject anchor, 0 refused.
- The 13 comparisons are all `scope=type_level`, `provenance_class=deterministic_native_advisory`, from `shared_section_reference_context`.
- 0 target engineering subjects from 289 admitted view links.

This is the clearest evidence that **subject identity, not pair discovery, is the binding constraint**. The graph already finds related pages; the comparator cannot find a defensible shared subject on most of them.

### 5.5 Scale, view and identity constraints

- Scale must be printed as `1:N` (5–500) and attached to a view heading; there is no page-global fallback when a view cannot be grounded.
- Tagged chains use the sheet/identity scale (`indexing.py:592`), while general annotations use view-local scales (`dimension_annotations.py:3312-3317`). On multi-scale sheets, these can legitimately disagree. This is an architectural inconsistency to inspect before expanding chain coverage.
- Cross-revision admission requires a complete, non-placeholder, unambiguous printed title-block base on both pages, distinct explicit revisions, and native revision/project field authority. OCR-only or missing origin fails closed. This is correct for defensibility but blocks many real pairs.
- View references require a unique printed target view; 191 occurrences on the 44-sheet reference remain unresolved (158 target view not located, 33 source view not grounded). These are navigation gaps, not engineering refusals, but they also block CORE-Q5 subject binding.
- Duplicate submission requires page-structure Jaccard ≥ 0.90 and exact native dimension geometry; it is deliberately narrow.

### 5.6 What more extraction would and would not buy

**Would help:** more complete vector primitives (arcs/Béziers, fills, hatch boundaries, OCG layers) could recover closed footprints and view boundaries in complex drawings; better title-block OCR could recover identity on scans; raster line detection could open scanned sets.

**Would not help by itself:** adding more annotated numbers without a subject model. The Q2 evidence shows that 1,345 of 1,549 unassociated supported annotations fail because there is no closed subject geometry, not because a number is missing. More extraction of numbers would increase the unassociated population, not the comparison count.

**The correct question is not “how do we extract more?” but “what is the engineering subject of this measurement, and what independent evidence can establish it?”**

### 5.7 Bottleneck classification

| # | Bottleneck class | Root cause | Affected modules | Prevalence (measured) | Engineering checks blocked | Existing available method | New algorithm? | Existing library? | Architectural? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Missing extraction technology | No raster line/termination/scale detector; no CAD input | `extraction.py`, `ocr_*`, new raster module | 11/19 families raster-only; 0 fully analysed in baseline | Raster geometric comparisons, R-I1 on scans, any subject binding on scans | OCR text, native extraction | Yes | OpenCV (already in OCR bundle) | Partly |
| 2 | Missing geometric reconstruction | Closed-rectangle subject model; curves reduced to chords; no polygon/topology; hatch/fills not modelled | `spatial_geometry.py`, `dimension_annotations.py`, `dimension_subject_binding.py` | 1,345/1,549 unassociated supported annotations have no closed subject geometry | Subject binding, footprint-based comparison | Rectangle reconstruction, mark/profile/leader rules | Yes (subject model), no (more of the same) | Shapely/GEOS for polygon/topology | Yes |
| 3 | Missing semantic association | No general rule for “what property does this span measure?”; only explicit mark/profile/leader/view-heading | `dimension_annotations.py`, `dimension_subject_binding.py` | 55 subjects on 1,602 supported annotations (Q8); 2 stage-E on 44-sheet (G4H) | Almost all cross-drawing checks | Explicit mark/profile/leader/view heading; read-only grid classification | Yes | No (algorithmic/semantic) | Yes |
| 4 | Missing drawing-view relationships | View links are navigation only; target views have 0 engineering subjects | `view_references.py`, `native_dimension_comparison.py` | 289 admitted view links, 0 target subjects, 0 comparisons (G4H) | Cross-drawing subject binding, CORE-Q5 | Printed callout + unique target view; view segmentation | Yes (subject binding at target) | No | Yes |
| 5 | Missing engineering rules | Only 8 real rules + 5 comparison families; 2 deferred; no discipline-specific checks | `rules.py`, `native_dimension_comparison.py`, `specialist_planning.py` | 1 finding on 44-sheet; 38 documentary on 116-sheet; 0 dimension findings | Broad engineering review | Generic geometry/documentary checks | Yes per check | No | Partly |
| 6 | Missing cross-discipline relationships | No discipline evidence model or router | `specialist_planning.py`, `skill_dimension.py` | 0 architecture/plumbing/electrical checks | Discipline-specific review | Structural cover/level/tagged dimension only | Yes | No | Yes |
| 7 | Missing orchestration | AE-1 observational; V1/V2 separate plans; no method retry | `adaptive_analysis.py`, `detection.py`, `specialist_planning.py`, `orchestrator.py` | Only R-I1 consumes AE-1 plan | Recovery/coverage reporting, method selection | V2 durable plan is a real foundation | No (coordination), yes (methods) | No | Yes |
| 8 | Excessively restrictive or incorrect qualification | Deliberate fail-closed gates; some are correct but reduce coverage; a few known defects were fixed (Q2/Q4) | `dimension_annotations.py`, `native_dimension_comparison.py`, `view_references.py` | 18 ambiguous subject refusals; 0 wrong rejections in Q2 audit | Some legitimate comparisons are refused | Evidence-gated admission | No (keep gates) | No | No |
| 9 | Genuine source-evidence insufficiency | No native text/vector, no title block, no scale, no printed mark | `ocr_*`, `drawing_identity.py`, `extraction.py` | 11/19 families raster; 0 native identity on blind validation | Any geometric comparison on those sheets | OCR text, manual review, explicit limitation | Partly (OCR/raster) | OCR present | Partly |
| 10 | Production integration defects | Plan not surfaced; dead constants; duplicate observation paths; V2 naming/docs; unused commands | `adaptive_analysis.py`, `review_contract.py`, `types.ts`, `specialist_planning.py`, `commands.rs` | Plan absent from Results; `V2_SPECIALIST_PLANNING_ENABLED` dead; two dimension adapters | Truthful adaptive presentation, maintainability | Existing V2 ledger/contract | No | No | Yes |

**Reading the table:** bottlenecks 2, 3 and 4 are the dominant engineering-value blockers. Bottleneck 1 is the dominant coverage blocker on scanned sets. Bottleneck 7 is the dominant architectural blocker. Bottlenecks 5 and 6 are real but should follow 2/3, not precede them. Bottleneck 8 is mostly a correct safety posture, not a defect to “fix” by loosening gates. Bottleneck 9 is a genuine limit that must remain explicit. Bottleneck 10 is a bounded integration cleanup.

---

## 6. Adaptive engine assessment

### 6.1 What ADAPTIVE ENGINE-1 actually is

`bim_engine/adaptive_analysis.py` (`ADAPTIVE_ANALYSIS_VERSION` 1.0.0) is a **read-only planner/reporter**. It:

- Classifies each page’s evidence strategy: `native_geometry`, `native_text_documentary`, `mixed_native_and_raster`, `raster_ocr`, `unreadable`, `unsupported_input`.
- Selects a supported check family from the explicit `CHECK_REGISTRY` (R-A1 … R-I1, plus `v1_*` comparison families).
- Records decisions: selected / eligible / not applicable / deferred for missing evidence / unsupported.
- Records escalation routes: applied / available / disabled / unavailable / failed / not applicable / not implemented.
- Persists `planned` and `outcome_recorded` records as append-only `run_events` (`ADAPTIVE_PLAN_EVENT_KIND`).
- Exposes a bounded projection in the review contract (`review_contract.py:4251-4263,4968`).

It is invoked inside `DetectionController.detect` before rules run (`detection.py:259-297`) and its outcome is recorded after rules run (`detection.py:436-490`).

### 6.2 What it actually controls

**Only R-I1 uses the plan.** `DuplicateDimensionConsistency.evaluate` reads `ctx.adaptive_plan`, collects pages whose R-I1 decision is `selected`, compares that set with `candidate_pages`, and re-adds any qualifying page the plan missed (`duplicate_dimension.py:579-616`). This is a real but narrow coordination effect: it bounds R-I1’s page scope and records under-selection.

No other rule reads `ctx.adaptive_plan`. The V1 comparison pass is triggered by config flags, not by the plan (`detection.py:305-327`). The V2 specialist planner does not read the AE-1 plan at all.

### 6.3 What it does not do

- It does not choose between extraction methods. Native extraction and OCR are decided earlier by the OCR policy/integration, not by the plan.
- It does not retry an alternative method after a failure. The escalation records are descriptions; they are not an execution controller.
- It does not change downstream engineering outcomes except through R-I1 page scoping.
- It does not drive V2. The installed full review’s V2 stage calls `plan_specialist_work` independently (`v2_dev_runtime.py:2274`).
- It is not rendered as a plan/check ledger in the Results frontend. Only its limitation lines are merged into `analysis_coverage.limitations`, which the coverage card renders generically. `types.ts` has no `adaptive_analysis` property.
- The detection resume path returns `adaptive_analysis: None` (`bim_bridge.py:_run_detect` resume branch), so a reused detection pass does not surface the prior plan in the step result (the persisted event remains available to the contract).

### 6.4 The V2 planner is the real orchestration layer

`specialist_planning.py` and `orchestrator.py` are a genuine, evidence-driven execution plan:

- `plan_specialist_work` builds skill contexts from the canonical collection, routes the two shipped skills, derives requirement evidence, drops relationship requirements without a resolved graph edge, and emits evidence-gap/non-comparable/relationship/uncompared questions.
- `run_from_plan` recomputes coverage and requirement availability from a pinned evidence snapshot, executes in dependency waves, aggregates contradictions, synthesizes hypotheses, and plans bounded follow-ups.
- `v2_durable.py` provides durable lifecycle, pause/resume, attempt accounting and no automatic replay of uncertain external requests.

**But it is separate from AE-1.** The installed full review runs V1 detection (where AE-1 lives) and then V2 (where the real specialist plan lives). The two plans do not share a selection record, a method registry or an outcome ledger. This is the central architectural finding for ADAPTIVE ENGINE-2.

### 6.5 Verdict

ADAPTIVE ENGINE-1 is **architectural capability plus observational behavior**, not a demonstrated adaptive controller. It can truthfully say what evidence exists and which supported checks are applicable; it cannot yet choose a recovery method, execute an alternative, or coordinate the V1 and V2 paths.

---

## 7. Technology gap assessment

The candidates below were assessed against the **current implementation**, not against generic library capability.

| Candidate | Current equivalent | Missing capability | Expected engineering benefit | Integration point | Performance | Windows/offline | Packaging/licensing | Duplication risk | Prototype justified? | Classification |
|---|---|---|---|---|---|---|---|---|---|---|
| **Shapely / GEOS** | `LineString`, `box`, `STRtree` for spatial lookup; custom rectangle reconstruction and distance logic | Polygon overlay/union, prepared geometry, polygonization from linework, robust containment/adjacency at scale | Could support closed-region/member/grid-cell subjects and footprint validation; not a semantic model by itself | `spatial_geometry.py`, `dimension_annotations.py`, `view_segmentation.py` | Good; GEOS is native and already bundled | Yes | Already bundled (BSD / LGPL notice) | Low if used for new subject classes, high if it replaces tuned rectangle logic | Yes, only for a specific subject-binding prototype | **ALREADY COVERED for spatial indexing; POTENTIALLY VALUABLE for polygon/topology** |
| **OpenCV** | Present only as a RapidOCR dependency; no direct engine use | Raster line detection (Hough/LSD), morphology, contours, endpoint/termination detection, scale-bar detection | The only credible path to engineering geometry on scanned/image-only sheets | New `raster_geometry.py` producing the same primitive model + provenance, consumed by existing dimension/annotation logic | Heavy CPU; must be bounded; tiled/region processing | Yes | Already in OCR bundle; Apache-2.0 | High if it duplicates native geometry; must be a tagged evidence source, not a replacement | Yes, a bounded synthetic-scan prototype | **POTENTIALLY VALUABLE** |
| **scikit-image** | None | Skeletonization, ridge detection, advanced morphology | Possible complement to OpenCV for centerline/skeleton extraction | New raster module | Heavy; adds dependency | Yes | New BSD-3-Clause; larger bundle | Medium | Not until an OpenCV prototype shows a specific gap | **NOT CURRENTLY NECESSARY** |
| **pdfplumber** | PyMuPDF text extraction | None material; different text/table API | Low | — | — | Yes | New MIT dependency | High (duplicate parser) | No | **UNSUITABLE** |
| **Advanced PyMuPDF APIs** | `get_text("dict")`, `get_cdrawings`, `get_pixmap(clip)`, rotation handling | `get_texttrace` (character geometry), `get_image_info`/image transforms, OCG/layers, annotations/links, optional content state | Could improve character-level text evidence, layer-aware extraction, image-region geometry | `extraction.py`, `ocr_policy.py`, `drawing_views.py` | Low incremental cost | Yes | Already bundled (AGPL) | Low if additive | Yes, a read-only capability probe on real PDFs | **POTENTIALLY VALUABLE (limited)** |
| **CAD/DXF/IFC** | None | Semantic building objects, layers, real geometry | Would be a different product scope (CAD-native review), not a PDF generalization fix | New import pipeline | N/A | Yes | New parsers/licenses | Very high (new pipeline) | No | **NOT CURRENTLY NECESSARY / UNSUITABLE for this objective** |
| **Graph/topology library (NetworkX)** | Custom `relationship_edges`, union-find view clustering, BFS leader path; NetworkX installed but unused | Advanced graph algorithms (centrality, path, clustering) if the relationship graph grows | Low now; the graph is small and deterministic | `cross_drawing.py`, `view_segmentation.py` | Fine | Yes | Already installed (BSD) | Medium | No; use existing custom graph | **NOT CURRENTLY NECESSARY** |
| **SciPy** | None | Clustering/linear algebra/optimization | Not tied to the demonstrated bottleneck | — | — | Yes | New dependency | Medium | No | **NOT CURRENTLY NECESSARY** |
| **Local VLM (llama.cpp)** | `local_vlm.py`, `vlm_assist.py`; no packaged weights | Visual candidate selection | CORE-AI-1 measured **VLM VALUE NOT PROVEN**: 0 admitted bindings/comparisons/findings; no improvement over deterministic assistant | `vlm_assist.py` | Heavy; 180 s timeouts; model startup | Yes | Model weights not packaged; licence per model | High (new model path) | No, until a deterministic verifier exists | **INSUFFICIENT EVIDENCE / NOT CURRENTLY NECESSARY** |
| **OCR (RapidOCR/ONNX)** | Implemented and qualified | Better recognition on rotated/low-quality scans | Already the correct OCR architecture; improve via preprocessing/consensus, not a new engine | `ocr_engine.py`, `ocr_integration.py` | 498 s cold index for 6 pages (documented) | Yes | Already bundled with marker | Low | No new engine | **ALREADY COVERED** |
| **NumPy / Pillow** | Used by OCR | — | — | — | — | Yes | Already bundled | — | No | **ALREADY COVERED** |
| **pdfjs-dist** | Used by frontend | — | — | — | — | Yes | Already bundled | — | No | **ALREADY COVERED** |

### 7.1 What the application already provides that candidates must not duplicate

- Spatial indexing and line geometry (Shapely/GEOS).
- PDF text/vector extraction and rendering (PyMuPDF).
- Local OCR (RapidOCR/ONNX) with model verification and provenance.
- A deterministic relationship graph and view clustering.
- Evidence stages, refusal reasons and provenance.
- PDF marking and report rendering.

Any new library must be introduced at a **specific missing capability**, not as a parallel architecture.

---

## 8. Five prioritized engineering development opportunities

Ranked by expected increase in **defensible** engineering usefulness (not by novelty).

### 8.1 Opportunity 1 — A value-independent subject model for non-object dimensions (highest value)

**Current limitation.** The only broadly admitted geometric subject is a closed native rectangle whose opposite edges are the measured boundaries. On the 44-sheet reference, 884 annotations reach stage D but only 2 reach stage E; on the 19-family corpus, 1,345 of 1,549 unassociated supported annotations have no closed subject geometry. The engine extracts the number and the line but cannot say what engineering property it measures.

**Affected code.** `dimension_annotations._associate_geometry`/`_mark_association`/`_member_profile_association`/`_leader_component_association`/`_view_heading_association`; `dimension_subject_binding` A–G; `skill_dimension` comparison adapters; `native_dimension_comparison`; `specialist_planning` dimension skill.

**Capability unlocked.** Admissible subjects for grid spans, wall/face distances, opening widths, member axes, level datums and view overall extents. This is the prerequisite for any broad cross-drawing or cross-view engineering comparison.

**Reusable vs drawing-specific.** The subject *classes* are reusable; the *instances* must be established per drawing from native evidence. Do not encode an office layout or a project vocabulary.

**Existing tools.** Shapely/GEOS polygon/topology; existing grid-axis read-only classification (`grid_axes.py`, `grid_correspondence.py`); existing view segmentation; existing printed mark/profile/leader logic. No new dependency is required for the first prototype.

**Implementation complexity.** High. The hard part is not geometry; it is deciding which geometric relation is the engineering property, and refusing ambiguity.

**Confidence.** High that this is the binding constraint; medium that a single generic subject model will cover most dimensions.

**Evidence required.** On untouched real families: newly admitted subject identities, newly admitted comparisons, false-subject rate against manual ground truth, and no value-driven subject selection.

### 8.2 Opportunity 2 — Raster line/termination/scale geometry for scanned drawings

**Current limitation.** No raster geometry. OCR reads text but cannot supply the independent line/termination/scale evidence that the deterministic gates require. Eleven of 19 real families are raster-only; baseline coverage was 0 fully analyzed. WP6A explicitly concluded that a deterministic raster line/termination detector with independent scale evidence and verified subject binding is the missing prerequisite.

**Affected code.** New raster-geometry module; `extraction.py` (image-block model), `ocr_integration.py` (render/region planning), `ocr_engineering_evidence.py` (OCR Level C gate), `dimension_annotations.py` (primitive consumption), `spatial_geometry.py` (index reuse).

**Capability unlocked.** Admitted measured spans on scanned sheets; same-sheet R-I1; cross-view/cross-drawing comparison when identity and subject also exist.

**Reusable vs drawing-specific.** Reusable if it detects generic line/termination/scale-bar geometry, not project-specific symbols.

**Existing tools.** OpenCV already present in the OCR bundle (Hough/LSD/morphology/contours); scikit-image only if a specific skeletonization need appears.

**Implementation complexity.** High. Optical line detection on busy construction scans is noisy; false positives are a safety risk.

**Confidence.** Medium. The technical path is real; production-grade precision is unproven.

**Evidence required.** Synthetic scans with known geometry and scale; real raster families; precision/recall of lines/terminations/scale; false comparison rate; explicit refusal when quality is insufficient.

### 8.3 Opportunity 3 — Generalize title-block identity and revision evidence across unseen producers

**Current limitation.** Native identity is 44/44 on the internal reference, but the declared blind validation partition recovered 0 native identities; OCR identity recovered 6/8 correct on two families with 2 abstentions, explicitly development-level. In the 19-family baseline, 466/469 pages had no identity. Without identity, cross-drawing relationships, cross-revision checks and duplicate-submission checks cannot run.

**Affected code.** `profiles.py`, `titleblock.py`, `drawing_identity.py`, `textgroups.py`, `ocr_integration.py` identity fusion, `index_store.annotate_set_identity_scope`, `rules.py` R-A1/R-E1/R-H1.

**Capability unlocked.** A defensible base identity for cross-drawing comparisons and revision relationships on unfamiliar layouts.

**Reusable vs drawing-specific.** Reusable layout/field association and identifier grammar; no office-specific templates.

**Existing tools.** Existing native/OCR pipeline; no new model required for the first step. A learned layout model is not necessary until the deterministic/OCR path is exhausted.

**Implementation complexity.** Medium-high, but lower than raster geometry.

**Confidence.** Medium-high on native/OCR title blocks with readable text; low on severely degraded scans without OCR consensus.

**Evidence required.** Field-level precision/recall on an untouched real corpus; wrong-authority rate must be zero or explicitly refused; revision and project fields must carry native authority where required.

### 8.4 Opportunity 4 — Make orchestration genuinely adaptive and unify V1/V2 planning

**Current limitation.** AE-1 is observational; only R-I1 consumes it. V2 has a separate specialist planner. The installed full review produces two plans, and the user-visible contract does not render either as an execution ledger. No alternative method is attempted after a failure.

**Affected code.** `adaptive_analysis.py`, `detection.py`, `specialist_planning.py`, `orchestrator.py`, `v2_dev_runtime.py`, `review_contract.py`, frontend types/Results.

**Capability unlocked.** A single authoritative plan that selects methods from evidence, records attempts/outcomes, escalates (native → OCR → raster → view/subject recovery), and truthfully reports what was tried. This is the architectural enabler for the other opportunities.

**Reusable vs drawing-specific.** Architectural, fully reusable.

**Existing tools.** The existing V2 plan/durable ledger is the better foundation; AE-1’s registry can become a projection of it rather than a second planner.

**Implementation complexity.** Medium. The risk is introducing a third pipeline; do not.

**Confidence.** High that this improves truthfulness and coordination; medium that it improves coverage unless the underlying methods exist.

**Evidence required.** A plan record that provably changes method selection, with before/after coverage and no new false admissions; one plan visible in Results and reports.

### 8.5 Opportunity 5 — A small, general set of geometry-grounded engineering checks

**Current limitation.** Eight real rules plus two deferred; five comparison families; no discipline-specific checks beyond narrow structural observations. The 44-sheet reference has 1 documentary inquiry and 0 dimension findings; the 116-sheet set has 38 documentary findings and 0 dimension findings. The engine is better at documentary consistency than engineering review.

**Affected code.** `rules.py`, `duplicate_dimension.py`, `native_dimension_comparison.py`, `skill_dimension.py`, `specialist_planning.py`.

**Capability unlocked.** Checks that operate on admitted subjects, e.g. dimension-chain continuity, grid spacing consistency, level consistency across views, opening size vs schedule, member size consistency, duplicate/conflicting extents. Every check must be evidence-gated and advisory unless the evidence is independently corroborated.

**Reusable vs drawing-specific.** Reusable if expressed over subject/property/direction identities, not over a specific drawing.

**Existing tools.** Existing comparator and evidence stages; possibly Shapely topology; no new dependency for the first checks.

**Implementation complexity.** Medium per check; high aggregate because false positives are costly.

**Confidence.** Medium. The checks are only as good as the subject binding; do this after Opportunity 1.

**Evidence required.** Synthetic ground truth for each check plus real-family review; zero fabricated findings; explicit refusal when the subject is not admitted.

### 8.6 Ranked summary

| Rank | Opportunity | Expected defensible-usefulness gain | Confidence | Dependency |
|---:|---|---|---|---|
| 1 | Value-independent subject model | Very high | High (problem), Medium (solution) | None; uses existing geometry |
| 2 | Raster geometry recovery | High for scanned sets | Medium | OCR/render infrastructure |
| 3 | Identity/revision generalization | High for cross-drawing | Medium-high | OCR/native identity |
| 4 | Real adaptive orchestration | Medium-high (enabler) | High | Existing V2 plan |
| 5 | Geometry-grounded check library | Medium (after 1/3) | Medium | Subject + identity |

**Do not** start with a new check library or a new library dependency. The evidence says the binding constraint is subject identity, then source coverage, then identity.

---

## 9. Recommended ADAPTIVE ENGINE-2 direction

### 9.1 The core decision

ADAPTIVE ENGINE-2 should **not** be a larger version of ADAPTIVE ENGINE-1’s reporting plan. AE-1 answered “what evidence exists and which checks are applicable?” It did not answer “which method will we actually run, and what will we do when it fails?” A second observational layer would add bookkeeping without changing engineering outcomes.

**Recommended direction:** make the **V2 specialist/orchestrator plan the single authoritative execution plan** for the installed full review, and make AE-1 a bounded projection of that plan (or retire its separate persistence). Then extend that plan with the missing **methods** that the evidence shows are needed.

### 9.2 Work packages, in order

**AE2-P1 — Evidence and method ledger (architectural, low risk).**
- One plan record per run/pass, with per-page/view/discipline evidence state.
- One method sequence per evidence class, with recorded attempts and outcomes.
- Explicit `attempted / succeeded / refused / unavailable / not_implemented` states.
- V1 detection and V2 specialist execution both read the same plan.
- Results and both PDFs render the plan and its limitations.
- Do not add a third pipeline; do not duplicate the V2 durable ledger.

**AE2-P2 — Subject model expansion (engineering, highest value).**
- Add subject classes for grid spans, face-to-face distances, opening extents, member axes, level datums and view overall extents.
- Every subject identity must be value-independent and accompanied by the exact native evidence used.
- Reuse `grid_axes.py`/`grid_correspondence.py` classifications where they are independently verified, but keep them read-only until an engineer-signoff path exists.
- A dimension may enter comparison only after a subject is admitted; no nearest-match, no value-driven selection.
- Measure newly admitted subjects and comparisons on an untouched corpus.

**AE2-P3 — Raster evidence recovery (coverage).**
- Add a bounded raster geometry method that produces the same primitive model plus provenance.
- Require independent scale and termination evidence; OCR text alone is never enough.
- Fail closed with an explicit quality limitation when the raster evidence is insufficient.
- Prototype on synthetic scans first; do not enable on production data until precision is proven.

**AE2-P4 — Identity/revision generalization (cross-drawing).**
- Extend the existing title-block/OCR path, not a second identity pipeline.
- Require native field authority for revision/project where the comparator requires it.
- Add a measured identity coverage report per run (resolved/ambiguous/unresolved/not applicable).
- Test on an untouched real family with a manually established ground truth.

**AE2-P5 — Checks over admitted subjects (engineering value).**
- Add only checks that consume admitted subject/property/direction identities.
- Start with dimension-chain continuity and grid spacing/level consistency; expand only with real evidence.
- Every check must produce an explicit `not_applicable`/`insufficient_evidence` outcome when its subject is absent.
- No discipline-specific claim without a discipline-specific evidence model.

### 9.3 What AE-2 should explicitly not do

- Do not add CAD/DXF/IFC as a way to avoid the PDF subject problem.
- Do not add a general chat model or VLM to “understand” drawings; VLM engineering value is unproven.
- Do not add a third planner or a second comparison pipeline.
- Do not weaken scale, identity, revision, source-freshness or authority gates to raise comparison counts.
- Do not turn read-only grid classifications into comparisons without independent verification and sign-off.
- Do not claim generalization from the 44-sheet reference; it is known and non-blind.

### 9.4 Success criteria for AE-2

1. On an untouched real corpus, a measurable increase in **admitted subject identities** and **admitted comparisons**, with a zero or explicitly refused false-admission rate.
2. Every new comparison traceable to an admitted subject, native evidence and a current source.
3. A single plan/ledger that truthfully reports attempted, failed and recovered methods.
4. Raster sheets either produce admitted geometry with explicit provenance or an explicit limitation; never a silent success.
5. No weakening of existing fail-closed gates and no fabricated findings.

---

## 10. Uncertainties and verification limitations

### 10.1 Established by source inspection (not runtime)

- The module structure, call paths, rule registry, comparison admission, stage model, schema v18 and packaging configuration.
- The absence of direct OpenCV/scikit-image/pdfplumber/CAD/graph use in the engine.
- The presence of Shapely/GEOS, PyMuPDF, NumPy, RapidOCR/ONNX and the OCR model bundle.
- The AE-1 plan is consumed only by R-I1; V2 uses a separate planner.
- The frontend does not render the adaptive plan.
- The V1 cloud visual path is not the ordinary installed full-review path.
- The V2 specialist planning constant is dead.

### 10.2 Established by recorded runtime evidence (not re-run here)

- 44-sheet, 116-sheet and 19-family coverage figures.
- Identity 44/44 on the reference; 0 native on the declared blind validation; 6/8 OCR identity on two families.
- R-I1 corroborations/conflicts.
- View-reference admission/refusal counts.
- Report, assistant and installed-pilot acceptance results.
- Test-suite counts and known baseline failures.

### 10.3 Not verified

- **No untouched blind real corpus.** Every real evaluation is non-blind; the 44/116 collections were used to tune earlier slices. Synthetic families are production-shaped but not real.
- **No re-run of the installed or frozen GUI.** Installed-GUI claims are from earlier acceptance records, not this audit.
- **No native Save As, OCR inference, provider call, migration or report build** was re-executed.
- **Non-zero CropBox origin.** `PageCoordinateFrame` assumes stored coordinates start at CropBox (0,0); extraction does not subtract `cropbox.x0/y0`. The source comment asserts verification, but this audit did not probe a non-zero-origin PDF.
- **Tagged-chain scale authority.** Chains use the sheet/identity scale, while general annotations use view-local scales; multi-scale behavior was not re-evaluated.
- **Raster line-detection feasibility.** No prototype exists; the audit cannot state a precision/recall expectation.
- **Performance.** OCR cold index 498 s for 6 pages, 461 s documented for an earlier version, 862 s pre-3F; these are recorded, not re-measured. Raster geometry cost is unknown.
- **Packaging variants.** OCR is channel-dependent; native-only is the default, OCR is bundled only with the explicit switch. The exact packaged contents of every historical installer were not re-hashed by this audit.
- **PyInstaller hooks version.** The base environment has hooks-contrib 2026.8; the build records assert a higher version for OCR freezes. This audit did not build an OCR freeze, so the exact freeze environment is not re-verified.
- **V2 live consent gating.** The Rust `set_v2_live_authorization` comment says DEV-only but the code refuses only installed-dev/installed-pilot and permits installed release (`commands.rs:2951-2984`). The intended production policy should be confirmed before any release claim.
- **Frontend typing drift.** `ReviewContract` does not type `adaptive_analysis`, `v1_visual`, `provider_accounting` or `source_stale_results`, although the engine emits them. A future consumer cannot rely on typed access.
- **Count drift.** The 1,602-supported Q8 run and the 1,485-supported G4H run are different versions; do not combine them.

### 10.4 Documentation conflicts found

| Document claim | Source reality |
|---|---|
| `ARCHITECTURE.md:3550-3583` says the adaptive plan is part of the review contract and limitations are rendered; it does not say the plan is a controller. This is accurate but easy to over-read. | The plan is a projection; only R-I1 consumes it. |
| `rules.py:8-18` lists R-C1/R-G1 among implemented rules and omits R-I1. | R-C1/R-G1 are deferred stubs; R-I1 is in `ALL_RULES` (`rules.py:1061`). |
| `specialist_planning.py:26-27,160` says the module is not imported by a production path and sets `V2_SPECIALIST_PLANNING_ENABLED=False`. | `v2_dev_runtime.py:78,2274` imports and calls `plan_specialist_work`; the constant is dead. |
| `dimension_annotations._read_scales` exists. | It has no caller; view-local scale assignment is authoritative. |
| `V2_SPECIALIST_PLANNING_ENABLED` suggests a gate. | No gate reads it. |
| Stage/Level terminology is easy to conflate. | OCR Level C ≠ geometric Stage C. |

### 10.5 What still requires independent research

- Whether a raster vectorization method can reach engineering-grade precision on the real scanned corpus.
- Whether a generalized subject model can cover multiple drawing conventions without project-specific rules.
- Whether additional PyMuPDF APIs (text trace, image info, OCG layers) materially improve real extraction.
- Whether a graph library is justified if the relationship graph grows.
- Whether a CAD-native path is a separate product decision, not a PDF generalization fix.

---

## Appendix A — Version and commit baseline

| Item | Value | Evidence |
|---|---|---|
| Git HEAD | `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` | `git rev-parse HEAD` |
| Branch | `review/stage3-source-freeze-2026-10-23` | `git branch --show-current` |
| Working tree | clean | `git status --porcelain` |
| Engine version | `0.4.0` | `constants.py:ENGINE_VERSION` |
| Schema version | `18` | `constants.py:SCHEMA_VERSION` |
| Index rule version | `2.9.10` | `constants.py:INDEX_RULE_VERSION` |
| Rule set version | `3.3.0` | `constants.py:RULE_SET_VERSION` |
| Contract version | `1.38.0` | `review_contract.py:114` |
| Coverage version | `1.9.0` | `analysis_coverage.py:59` |
| Report version | `1.5.12` | `report_pdf.py:66` |
| Assistant version | `1.3.0` | `review_assistant.py:36` |
| Adaptive analysis version | `1.0.0` | `adaptive_analysis.py:37` |
| PyMuPDF | 1.27.2.3 | `pip show` |
| Shapely / GEOS | 2.2.0 / 3.14.1 | import probe |
| NumPy | 2.5.2 base; 2.5.4 OCR lock | `pip show` |
| RapidOCR / ONNX Runtime / OpenCV / Pillow | 3.10.0 / 1.31.0 / 5.0.0.93 / 13.0.0 | `pip show` in `.venv-ocr` |
| PyInstaller | 6.22.3 | `pip show` |
| Rust | 1.97.1 | `rustc --version` |
| Tauri | 2.12.2 | `Cargo.lock` |
| Node / npm / Vite / TypeScript / pdfjs-dist | 24.12.0 / 11.6.2 / 8.3.4 / 5.9.3 / 6.4.299 | `node --version`, `package-lock.json` |

---

## Appendix B — Key source references

| Concern | Source |
|---|---|
| Discovery / PDF-only | `bim_engine/discovery.py:70-145` |
| Native extraction | `bim_engine/extraction.py:305-313,387-558,562-695` |
| Rotation frame | `bim_engine/extraction.py:180-289` |
| Vector persistence | `bim_engine/storage.py:2257-2360` |
| Spatial index | `bim_engine/spatial_geometry.py:29-39,241-326,328-756` |
| Dimension annotations | `bim_engine/dimension_annotations.py:3205-4335` |
| Termination correction | `bim_engine/dimension_annotations.py:1966-2021` |
| Subject stages A–G | `bim_engine/dimension_subject_binding.py:76-92,789-999,1001-1019` |
| View detection | `bim_engine/drawing_views.py:941-1244,1478-1757` |
| View segmentation | `bim_engine/view_segmentation.py:335-659` |
| OCR engine / models | `bim_engine/ocr_engine.py:35-41,126-343,404-499,783-815` |
| OCR policy | `bim_engine/ocr_policy.py:94-106,406-620` |
| OCR engineering evidence | `bim_engine/ocr_engineering_evidence.py:24-42,148-235,289-417,420-499` |
| OCR fusion | `bim_engine/ocr_fusion.py:64-66,704-855` |
| Rules registry | `bim_engine/rules.py:1048-1064` |
| Rule execution | `bim_engine/detection.py:201-535` |
| Adaptive plan | `bim_engine/adaptive_analysis.py:73-280,652-997,1106-1299` |
| R-I1 | `bim_engine/duplicate_dimension.py:563-787` |
| V1 comparison | `bim_engine/native_dimension_comparison.py:1865-1939,4207-4237` |
| Cross-view | `bim_engine/cross_view_comparison.py:1018` |
| Cross-revision proof | `bim_engine/native_dimension_comparison.py:1213-1328,4560-4692` |
| Duplicate submission | `bim_engine/duplicate_submission.py:1047-1394` |
| View references | `bim_engine/view_references.py:48,2380` |
| Grid axes (read-only) | `bim_engine/grid_axes.py:77-80,840,1247` |
| Grid correspondence (read-only) | `bim_engine/grid_correspondence.py` |
| V2 runtime | `bim_engine/v2_dev_runtime.py:1984,2274` |
| Specialist planner | `bim_engine/specialist_planning.py:156-215,1658-1787,2409-2695` |
| Orchestrator | `bim_engine/orchestrator.py:1863` |
| Review contract | `bim_engine/review_contract.py:114,4251-4263,4968` |
| Reports | `bim_engine/report_pdf.py:66,1644-1733,2466-2994` |
| Assistant | `bim_engine/review_assistant.py:36,52-140` |
| Bridge subcommands | `desktop/bridge/bim_bridge.py:3939-4708` |
| Rust commands | `desktop/src-tauri/src/lib.rs:356-419` |
| Bridge process | `desktop/src-tauri/src/bridge.rs` |
| Job runner | `desktop/src-tauri/src/jobs.rs:189-211,589-707` |
| Frontend API | `desktop/src/api.ts:48-49` |
| PDF viewer | `desktop/src/pdf/viewer.ts:176-316,443-493` |
| Results | `desktop/src/views/nidurstodur.ts` |
| Packaging spec | `desktop/packaging/bim_bridge.spec` |
| Build | `build_release.ps1` |

---

## Appendix C — Snapshot evidence used

| Evidence | Location |
|---|---|
| 44-sheet adaptive plan/funnel | `snapshots/adaptive_engine_1/real_44_evaluation.json` |
| 116-sheet adaptive plan/funnel | `snapshots/adaptive_engine_1/real_116_evaluation.json` |
| Synthetic families | `snapshots/adaptive_engine_1/synthetic_families.json` |
| Q2 gap taxonomy | `snapshots/core_q2/gap-classification.json` |
| Q8 funnel | `snapshots/core_q8/real-funnel.json` |
| G4C real corpus | `snapshots/generalization_4c/raw-corpus-after.json` |
| G4D semantic evidence | `snapshots/generalization_4d/semantic-evidence.json` |
| G4H authority audit | `snapshots/generalization_4h/data/authority-audit.json` |
| G4H coverage | `GENERALIZATION_4H_REVIEW_COVERAGE.md`, `GENERALIZATION_4H_AUTHORITY_AUDIT.md` |
| G5 reviewer readiness | `GENERALIZATION_5_PILOT_READINESS.md`, `GENERALIZATION_5_REVIEWER_TASKS.json` |
| Pilot 6H | `PILOT_6H_HANDOFF_ACCEPTANCE.md`, `snapshots/pilot_6h/` |
| Adaptive evaluation | `ADAPTIVE_ENGINE_1_REAL_WORLD_EVALUATION.md` |

---

*End of audit.*
