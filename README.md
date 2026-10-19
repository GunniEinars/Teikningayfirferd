# Teikningayfirferð (Drawing Review)

Teikningayfirferð is a Windows desktop application for **engineering drawing
review**. It ingests a collection of structural engineering drawings (PDF),
extracts their native text and geometry deterministically, builds a
cross-drawing relationship graph, runs deterministic discrepancy rules, and —
under explicit, content-bound cloud authorization — uses a vision model
(DeepSeek) for the contextual/visual questions that deterministic extraction
cannot answer. Every result is evidence-backed and requires **human review**
before it becomes an engineering conclusion.

> This file is the authoritative entry point. If any other document disagrees
> with the code, the code wins; please correct the document.

## Project purpose

Given a folder of, say, 500 engineering drawings, treat it as a **related
collection**, not 500 independent PDFs:

- discover drawing identities, title blocks, references and relationships;
- schedule targeted (not exhaustive) deterministic and visual comparisons;
- surface discrepancies as **candidate findings** with provenance, never as
  confirmed defects;
- keep a full audit trail (observations, comparisons, skill versions, human
  review events) and export a PDF/JSON report.

## Current functionality

| Capability | Status | Where |
|---|---|---|
| PDF discovery, hashing, text/geometry extraction (PyMuPDF, no OCR) | Implemented, tested | `bim_review_engine/bim_engine/{discovery,extraction,controller}.py` |
| Drawing identity (filename + title block, agreement preserved) | Implemented, tested | `drawing_identity.py`, `indexing.py`, `index_store.py` |
| Reference / marker extraction and reference resolution | Implemented, tested | `references.py`, `reconcile.py` |
| Deterministic discrepancy rules + findings + human review | Implemented, tested | `rules.py`, `detection.py`, `findings*.py`, `review_*.py` |
| Provider-neutral visual analysis (planner/controller/executor) | Implemented, tested | `visual_*.py` |
| Concurrent DeepSeek execution, bounded concurrency, pause/stop/resume, crash recovery | Implemented, tested | `visual_controller.py`, `jobs.rs`, `job_object.rs` |
| Versioned Engineering Skills + deterministic skill router | Implemented, tested | `skills.py`, `skill_dimension.py`, `skill_evidence.py`, `skill_router.py` |
| **V2 canonical evidence foundation** (off by default; canonical `DrawingModel`, provenance-complete evidence envelopes, orchestrator contracts) | Implemented (Phases 1–2), tested | `evidence_envelope.py`, `drawing_model.py`, `orchestration.py` |
| **V2 native evidence integration & semantic corroboration** (off by default; native-PDF→canonical adapters, replayable fail-closed semantic verification) | Implemented (Phase 2), tested | `native_evidence.py`, `semantic_corroboration.py` |
| **V2 evidence-driven specialist planning & routing** (off by default; evidence-derived requirements, both-endpoint prerequisites, dependency-ordered deterministic specialists, reproducible coverage/decision record, follow-up proposals) | Implemented (Phase 3), tested | `specialist_planning.py` |
| **V2 visual-to-element binding** (off by default; a dimension value is bound to a grid span only when the bounding axis labels are located in the same acquisition — verified deterministically, never asserted; context-aware localized crop; per-stage pipeline diagnostics; advisory model-followup policy) | Implemented (correction), tested | `v2_element_binding.py`, `v2_pipeline_diagnostics.py`, `skill_dimension.py`, `v2_localized_inspection.py` |
| **Cross-drawing intelligence** (deterministic graph projection) | Implemented (Phase 9), tested | `cross_drawing.py` |
| **Printed view-to-view references** (read-only inspector in DEV and installed MAIN: printed callout → unique printed target view, source/target evidence, type-level context, explicit refusals; no comparison admission) | Implemented (Phases 20/23), tested | `view_references.py`, `bim_bridge.py`, `commands.rs`, `nidurstodur.ts`, `PHASE20_VIEW_REFERENCES_REPORT_2026-10-18.md` |
| **Validated cross-view evidence** (marker/heading-kind evidence, source-callout and target-note highlighting, competing scale declarations, bounded ambiguous/refused lists; 70-link developer review) | Implemented (Phase 21), tested | `view_references.py`, `drawing_views.py`, `dimension_annotations.py`, `bim_bridge.py`, `nidurstodur.ts`, `PHASE21_VIEW_REFERENCE_VALIDATION_REPORT_2026-10-19.md` |
| **Drawing-set reference coverage review** (grouped missing/variant/ambiguous/ungrounded references, exact source PDF evidence, no design-error inference, no new Findings class; read-only and available in installed MAIN) | Implemented (Phases 22/23), tested | `drawing_set_review.py`, `bim_bridge.py`, `nidurstodur.ts`, `PHASE22_DRAWING_SET_REFERENCE_REVIEW_2026-10-19.md` |
| **116-document offline rehearsal** (116 distinct synthetic PDFs through the production pipeline + DEV specialist layer; measured recall/false-positives, finiteness, cancel/replay) | Implemented (Phase 11), tested | `tools/phase116_rehearsal.py`, `tests/test_phase116_rehearsal.py` |
| **Document inventory in the review workspace** (every registered drawing with status, identifier and processed vs incomplete page counts) | Implemented (Phase 11), tested | `review_contract.py`, `desktop/src/views/nidurstodur.ts` |
| **Review navigation preservation** (Results → Drawing Review → back restores the exact project-scoped scroll position, filters, search and selected finding; no timer-based restore; cannot cross project boundaries) | Implemented (Phase 24), tested | `desktop/src/navigation.ts`, `desktop/src/main.ts`, `desktop/src/state.ts`, `desktop/src/views/nidurstodur.ts` |
| **Integrated V2 engineering review** (the installed release runs it automatically for a full review; the ordinary user does not choose native vs AI; findings persist into the existing `visual_findings` contract; a partial result is never shown as complete) | Implemented, tested; production-enabled in 0.6.13 | `v2_analysis_mode.py`, `v2_dev_runtime.py`, `v2_finding_materialization.py`, `bim_bridge.py`, `jobs.rs`, `commands.rs`, `nidurstodur.ts` |
| PDF reporting (two experiences: management overview and detailed engineering report; selectable neutral / Verkís template; both include Phase 22 reference review and exact `Bls. X af Y` pagination) | Implemented (Phase 23), tested | `report_pdf.py`, `findings_report.py`, `PDF_EXPORT_UPGRADE_REPORT.md`, `PHASE23_MAIN_RELEASE_HANDOVER_2026-10-19.md` |
| Authentic Verkís report branding and Icelandic presentation | Implemented (Phases 25/27): exact operator-supplied logo on every report page, hash-verified and packaged; shared UI/PDF Icelandic state/reason/reference-status contract; equal-comparison wording separated from design approval; drawing-set reference statuses localized in both UI and detailed PDF; approved em dash preserved | `bim_engine/assets/verkis-logo.png`, `desktop/src/presentation_is.json`, `bim_engine/presentation_is.py`, `bim_engine/report_pdf.py`, `PHASE25_PROFESSIONAL_FINISH_AND_BRANDING_2026-10-19.md`, `PHASE27_PDF_REFERENCE_LOCALIZATION_2026-10-19.md` |
| **Safe project lifecycle**: remove from application vs permanent delete | Implemented (Phase 10), tested | `deletion.rs`, `commands.rs` |
| **Orphaned project data discovery & cleanup** | Implemented (Phase 10), tested | `orphans.rs`, `components/settings.ts` |
| **Clean re-import & fresh skill-enabled analysis** | Implemented, documented | `commands.rs`, `visual_controller.py`, `skill_router.py` |
| Installed DEV NSIS qualification | **0.5.3 / phase29-offline-trial-20261019** installed, hash-verified, exercised and silently uninstalled; DEV data root preserved; MAIN 0.7.6 untouched | `build_release.ps1`, `dist/qualification/` |
| MAIN release integration | **0.7.6** installed, tagged `v0.7.6` → `ab474c1`, and hash-verified; source documentation HEAD `ce6b770`. Corrects the Phase 26 detailed-PDF reference-status localization and restores the approved em dash typography. | `bim_engine/report_pdf.py`, `desktop/src/presentation_is.json`, `dist/phase6c/release/Teikningayfirferd-Setup-0.7.6-x64.exe` |
| Self-contained offline test installer (Phase 29) | **0.7.7** built from `eacb46e` with `-OfflineWebView2`: one 261,295,544-byte NSIS setup, SHA-256 `801DEEDC6B2F5B6EDC7A46C08ED54A1928189599EAF52B7FB76484F4F8E57876`, bundling WebView2 runtime 155.0.4283.62 (source wrapper 1.3.287.9, signature Valid). Payload and final engine verified; release-identity setup **not installed** on this host (would upgrade MAIN). Clean-machine qualification is **incomplete** because no clean Windows VM/sandbox is available; see `PHASE29_STANDALONE_OFFLINE_INSTALLER_2026-10-19.md`. | `build_release.ps1 -OfflineWebView2`, `dist/phase6c/release/` |
| USER distribution installer | **Not produced** (commercial distribution remains a separate milestone); the Phase 29 EXE is a private qualification artifact | — |

## Technology stack

- **Desktop shell:** Tauri 2 (Rust `x86_64-pc-windows-gnu`), TypeScript + Vite
  frontend (`desktop/`).
- **Analysis engine:** Python 3.12, frozen with PyInstaller to a single
  `bim_bridge.exe` sidecar (`bim_review_engine/`).
- **Persistence:** SQLite (WAL) with an ordered, additive schema migration chain.
- **Model provider:** DeepSeek vision (content-bound authorization, per-run
  consent, content fingerprint verification).

## Repository overview

```
bim_review_engine/          Python analysis engine (frozen at release)
  bim_engine/               engine modules
  tests/                    pytest suite (offline + live opt-in)
  tools/                    offline qualification/evaluation harnesses
desktop/                    Tauri 2 + TypeScript application
  src/                      TypeScript UI
  src-tauri/                Rust shell, bridge, jobs, IPC commands
  packaging/                PyInstaller spec + release publishing helpers
snapshots/                  qualification artifacts (immutable evidence)
dist/phase6c/release/       built NSIS installers + build manifests
build_release.ps1           one-command reproducible release build
PHASE*.md                   historical phase reports (preserved)
```

## Development prerequisites

See `BUILD.md` for the full list and setup. In short: Python 3.12 + PyMuPDF,
Node.js + npm, Rust with the GNU toolchain and MinGW-w64, the Tauri CLI, and
NSIS (only needed to build the installer).

## Getting started

```powershell
# 1. Engine tests (offline, deterministic)
cd bim_review_engine
python -m pytest tests -q

# 2. Frontend typecheck + layout contract
cd ..\desktop
npm install
npm run typecheck
npm run test:layout

# 3. Rust shell tests (needs MinGW on PATH)
cd src-tauri
$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"
cargo test
```

## Documentation map

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — system architecture and data flows.
- [`BUILD.md`](BUILD.md) — reproducible build instructions and release integrity.
- [`DEVELOPMENT.md`](DEVELOPMENT.md) — developer workflow and conventions.
- [`TESTING.md`](TESTING.md) — tests, fixtures, and acceptance criteria.
- [`DEMO.md`](DEMO.md) — repeatable management demonstration runbook.
- [`RELEASING.md`](RELEASING.md) — versioning and release procedure.
- [`GIT_WORKFLOW.md`](GIT_WORKFLOW.md) — source control, GitHub remote, commit/push
  conventions and installer-to-commit traceability.
- [`OPERATIONS.md`](OPERATIONS.md) — running analyses, recovery, diagnostics.
- [`ENGINEERING_SKILLS.md`](ENGINEERING_SKILLS.md) — the skills contract and routing.
- [`SECURITY.md`](SECURITY.md) — consent, credentials, transmission boundaries.
- [`CHANGELOG.md`](CHANGELOG.md) — factual version history.
- [`ARCHITECTURE_V2.md`](ARCHITECTURE_V2.md) — **proposed** next-generation
  architecture and implementation plan (research; no production change yet),
  with companion [specialist investigation reports](architecture_v2/).
- [`AGENTS.md`](AGENTS.md) — rules for coding assistants working in this repo.

## Demonstration

A short, repeatable, **no-live-call** demonstration of the installed product for
a non-technical manager is documented in [`DEMO.md`](DEMO.md). It replays the
completed `SYNTH-ACCEPT-061` analysis (including the 7200 mm vs 7500 mm
`conflicting_dimension` finding), shows the evidence navigation and the
engineer-review safeguards, and exports the PDF report. Division of
responsibility: the vision model reads drawings, the application indexes and
maps them, Engineering Skills select checks, deterministic Python validates
measurements, and **engineers review the candidates** — the application does not
certify engineering correctness.

## Current known limitations

- **No claim of general engineering accuracy.** Qualification uses small
  synthetic fixtures; results do not generalise to production drawings without
  further qualification.
- The **model-assisted** dimension extraction contract is validated by unit
  tests and the routing rule; it is exercised live only under explicit
  content-bound authorization.
- Drawing **view-kind** classification (plan/section/elevation/detail) is
  evidence-based and reports `unknown` rather than guessing; a title-block
  category is only a hint.
- Quarantine is deliberately conservative: a combined annotation
  (`7200,5400 mm`) is preserved for investigation, never normalised.
- **Tagged level comparison is narrow by design.** A level is admitted only when
  the drawing prints an explicit tag (`+59.75_TS50`), the title block declares a
  project number (the datum identity) and the two sheets have a resolved direct
  relationship edge. An untagged level (`+40.610`), a drawing-frame tick, a
  section-marker glyph and a whole-page model reading are never admitted. On the
  protected 116-sheet SLN21 set this yields 59 agreeing comparisons over 10
  eligible pairs (including six `TS.10` equalities); the remaining named levels
  are refused where the sheets have no direct edge (no comparison is inferred
  through a shared neighbour).
- **Native concrete-cover comparison is a separate, explicitly labelled family.**
  Only printed element-class declarations inside the native `Steypuhulur:`
  (concrete cover) note block, from its left edge across its value width
  (`Undirstöður: 40 mm`, `Veggir að utanverðu: 40 mm`, …), are admitted, with an
  explicit millimetre unit
  and a 10–100 mm cover range; the label is the element-class identity and the
  direction is `not_applicable`. `Slitplata að ofan` and `Ásteypulag á
  stálplötur` are layer thicknesses, not cover, and are not admitted. Inside the
  block the label/value colon is optional; the whole block is consumed, so a
  split value cannot become a dimension. Rebar designations, section/detail
  numbers, frame ticks, arbitrary nearby numbers and malformed or contradictory
  declarations never become comparable cover evidence. On the protected
  116-sheet set this yields 265 equal comparisons over 50 related pairs (426
  native observations on 82 pages, every page carrying the heading) with no
  supported real difference; the values are native text, never model readings.
- A stopped historical run (DEMO21) is kept on its original recorded plan and
  skill versions; new Phase 9 routing does not retroactively change it.
- **Permanent deletion is bounded.** It removes only an application-owned engine
  data directory that is a **direct child of the engine data root** and is
  exclusively registered to that project — so an imported project is deletable
  even when its directory name differs from its id. A project whose engine
  directory lies **outside** the application data root can be *removed from the
  application* but not permanently deleted by the app. Reports the user exported
  elsewhere, and any copy of the drawings outside the engine data directory, are
  **not** erased; no claim of forensic erasure is made.
- Orphaned-data cleanup only deletes **verified** orphans whose database the
  engine can read and whose directory name matches a project id; an incomplete or
  unreadable orphan is reported as *ambiguous* and is not deleted.
- No commercial USER distribution workflow is produced. A **private,
  self-contained offline test setup** can be built for a second computer with
  `-OfflineWebView2`; it keeps the normal release identity and bundles the
  WebView2 offline runtime. It is not a commercial release, and it must not be
  installed over MAIN on the development computer. See `BUILD.md` and
  `PHASE29_STANDALONE_OFFLINE_INSTALLER_2026-10-19.md`.
- **Visual-to-element binding is verified against *located* grid labels**, not
  against an independently extracted grid geometry: for a raster-only sheet the
  engine has no native text, so the binding rests on the model-located labels and a
  deterministic geometric check (bracketing/band). The result is always an
  AI-supported candidate requiring human verification, never a verified fact. The
  wider dimension-context crop and the binding-evidence contract
  (`V2_REGION_READ_PROMPT_VERSION = 3.2.0`) are **proven offline only** — not yet
  exercised against real DeepSeek (see `snapshots/phase9-binding/`).
- **The integrated V2 engineering review is the production full-review workflow
  (0.6.13+).** A full review runs V2 automatically; the ordinary user does not
  choose native vs AI, an analysis mode, or a worker count. The engine runs the
  deterministic/native layer first and, when a content-bound consent is recorded,
  dispatches only the evidence-driven visual follow-ups through the existing
  DeepSeek adapter. Without a consent it runs the native/deterministic review and
  explicitly discloses that AI-capable tasks did not execute. The mode is recorded
  durably; a partial result is never shown as complete. Development/qualification
  processes retain the explicit `BIM_V2_DEV=1` opt-in and synthetic-root
  confinement. The offline provider-response fixture remains DEV-only. The live
  production route is exercised on the protected 116-sheet set for 0.6.13; the
  comparison breadth remains the two proven native families (tagged levels and
  concrete-cover specification notes), and general element/geometry/load
  comparison is **not** claimed.
- **Phase 23 MAIN acceptance is local-only by design.** The fresh 116-drawing
  project (`prj-d69dfa2c00464a72` / `run-20261019-095222-4aa71031`) ran extract,
  index, detect and V2 native engineering with no provider dispatch. The
  DeepSeek adapter, consent gate and no-key path are installed and offline-tested,
  but no live DeepSeek call was authorized for this new project; live-provider
  acceptance remains **NOT VERIFIED**. A configured API key alone is never a
  transmission authorization.
- **The production V2 runtime is confined to the canonical release data root.**
  The installed shell sets `BIM_V2_PRODUCTION=1` on its own engine child; the
  engine admits only `%LOCALAPPDATA%\Teikningayfirferd` and refuses the DEV and
  portable roots. A live consent additionally binds the exact project engine data
  directory and the exact source SHA-256 set. The development runtime remains
  isolated and cannot write production data. A project imported or relinked
  outside that root can still be opened, but a V2 full review is refused before
  the job starts; the project must be moved into the installed root first.
- **Historical V1 runs are readable but are not resumed as V2.** The installed
  release disables the resume action for a run recorded as V1 and explains why;
  the engine independently refuses a V2 resume of a run with no recorded V2 mode.
  A new full review of that project still uses the integrated V2 workflow.
- **The V2 offline provider-response fixture is DEV-only and strictly confined.**
  A synthetic GUI V2 run can only produce the interpreted `GRID A-B` discrepancy if
  it is given a structured offline fixture
  (`bim_engine/v2_offline_fixture.py`; `PHASE13_OFFLINE_V2_FIXTURE_REPORT.md`). The
  fixture is a versioned JSON document that must resolve inside an authorized
  synthetic root, pass the provider-response schema check, and be bound to the run's
  `page_uids` and source SHA-256 set; a missing/malformed/out-of-root/mis-bound
  fixture fails closed (`v2_dev_refused`) and leaves the questions unresolved. It is
  forwarded only by the normal V2 visual step, only from the process-scoped
  `BIM_V2_OFFLINE_RESPONSES` variable (never from the UI), requires no credential,
  and makes no network call. The run records that a synthetic fixture was used and
  the results view labels it; a fixture-derived finding is never presented as a
  live-model reading.
- **A native/raster relationship must rest on genuine printed evidence, and a
  required comparison must actually be performed.** The synthetic GUI acceptance
  fixture (`tests/_v2_gui_acceptance_fixture.py`) therefore carries a real printed
  reference to its counterpart sheet, so the production `index`/reconcile step
  discovers and keeps the relationship; no relationship is ever injected.
  Additionally, an alternative-read page whose comparison-ready, element-bound
  visual reading has no resolved relationship to a counterpart drawing stays an
  explicit `required_comparison_not_performed` open question, so such a run is
  reported **incomplete** (`engineering_complete=false`, visible in the review
  contract, the GUI and the PDF report) — it is never shown as a finished
  engineering review. The rule never marks a plain independent drawing as
  incomplete. See `PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md`.
