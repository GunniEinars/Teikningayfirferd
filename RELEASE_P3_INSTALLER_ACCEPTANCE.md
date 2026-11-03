# RELEASE P3 — INSTALLER AND INSTALLED-APPLICATION ACCEPTANCE

**Date:** 2026-11-03
**Source commit:** `6c8fe10` (RELEASE P2), plus this report
**Branch:** `review/stage3-source-freeze-2026-10-23`
**Channel:** qualification (side-by-side DEV identity), **not a distribution release**
**Installer:** `dist/qualification/releasep3/Teikningayfirferd-Setup-0.5.3-qual-releasep3-x64.exe`
**Installer SHA-256:** `2568C6D7ECF25A19188312646729670546CDFB893EE47141F15F51CAF40CB12E`
**Installer bytes:** 49,076,247
**Evidence:** `snapshots/release_p3/`
**Final classification:** **NOT RELEASE READY FOR DISTRIBUTION — QUALIFICATION CANDIDATE PASSED CORE INSTALLED JOURNEYS**

---

## 1. Release source state

- Tracked working tree was clean at build start; the build manifest records
  `source_commit=6c8fe10…`.
- `source_dirty=true` because the deliberately untracked CORE-AI-2/AI-3 evidence
  remains outside Git in the same working tree. Those files are not imported by
  the build. This is disclosed, not hidden.
- The build used the canonical repository root; `source_canonical=true`.
- Toolchain: Python 3.12.10, PyInstaller 6.22.3, PyMuPDF 1.27.2.3,
  Shapely 2.2.0/GEOS 3.14.1, NumPy 2.5.2, Rust 1.97.1 (GNU target),
  Node 24.12.0, Tauri CLI 2.9.6, NSIS 3.11.
- The frozen engine is native-only: 78 files, 97,717,403 bytes, no OCR marker,
  no OCR models.

## 2. Regression gates

| Gate | Result |
|---|---|
| Focused Python (assistant, context, reports, Q7, Q8, 3B-P, Phase 23, 4B-P1) | **141 passed, 0 failed** |
| Desktop typecheck | passed |
| Desktop layout contract | **131/131** |
| Desktop assistant / assistant-context / analysis | passed |
| Rust | **170 unit + 3 integration passed, 1 ignored, 0 failed** |
| `release_publish.tests.ps1` | all scenarios passed |
| `qualification.tests.ps1` | all scenarios passed |
| `toolchain.tests.ps1` | all scenarios passed |
| `workspace_paths.tests.ps1` | **2 assertions failed** |

The `workspace_paths` failure is the pre-existing test-harness encoding defect:
the pinned stale-sibling name list is compared through a legacy mojibake literal,
so two of the four name comparisons fail, while every functional check that
refuses a real stale sibling passes. It is not a build-path safety regression.
It is recorded as a known limitation, not waived as a pass.

## 3. Build

`build_release.ps1 -Mode installed -Channel qualification -QualificationId
releasep3` completed with exit code 0.

- Tauri/Rust release build: 4 m 27 s.
- NSIS bundle produced; engine-upgrade cleanup hook verified.
- Source provenance re-verified after the build.
- Staged engine: `92CA127FCC31F7452950FD830317DC1706CAEED1AF924FD984703B1EDDB561C4`.
- Main executable: `7C0C64940E81DED9A2B67576AF64EF1E5B68B025E76C1039A598593106C676E6`.

## 4. Installation

The qualification installer uses product `Teikningayfirferð DEV`, identifier
`is.bimreview.teikningar.dev`, and data root `%LOCALAPPDATA%\Teikningayfirferd-DEV`.
It is side-by-side with the installed MAIN application.

A stale DEV registration from a prior WP9 acceptance pointed at
`%TEMP%\kilo\wp9\install`. Its two HKCU keys were exported to
`%TEMP%\kilo\dev_reg_backup` and removed before installing. No production key,
file or data root was touched. After that cleanup, the silent install
(`/S`, exit 0) installed the expected bytes:

| Artifact | Expected | Observed |
|---|---|---|
| `TeikningayfirferdDEV.exe` SHA-256 | `7C0C6494…76E6` | `7C0C6494…76E6` |
| `engine/bim_bridge.exe` SHA-256 | `92CA127F…61C4` | `92CA127F…61C4` |

## 5. Installed application verification

The installed application was launched with isolated `BIM_APP_ROOT`,
`BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` pointing at the synthetic
CORE-RESULTS-9 fixture, with WebView2 CDP on `127.0.0.1:9335`. The page loaded as
`Teikningayfirferð` and the existing CDP driver completed eight journeys with
**0 console errors, 0 page errors and 0 request failures**.

### 5.1 Installed frozen engine

A fresh 4-page synthetic production run through the installed
`bim_bridge.exe` (not the source engine):

| Stage | Result |
|---|---|
| `doctor` | bridge 1.0.0, frozen, PyMuPDF 1.27.2.3, Shapely/GEOS 2.2.0/3.14.1 |
| scan → extract → index → detect | exit 0; 4/4 files, 4/4 pages |
| Coverage | `task_complete=true`, extraction 4/4, indexing 4/4, engineering rules `complete` |
| Findings / comparisons | 2 findings (inquiry), 2 comparisons, 0 stale |
| Provider accounting | configured false, attempted false, 0 external responses, 0 total provider responses |
| Database | 0 `visual_model_responses`, 0 processing errors |
| Assistant | answered, intent `findings.count`, assistant 1.2.0 |
| Management PDF | 6 pages, 161,347 bytes, Icelandic first page, run id rendered |
| Detailed PDF | 6 pages, 185,358 bytes |

### 5.2 Installed UI journeys

| Journey | Result |
|---|---|
| Results initialisation | pass (2 findings, 2 comparisons) |
| Accepted finding + marked evidence | pass with one timing note: both panes rendered one marker inside the stage, the reviewed status/note/revision and the source page UID were shown; the PDF.js page-input check was false on this first finding and true on the next finding in the same session |
| Contextual evidence question | pass (914 ms, evidence links, recorded source/target and no other finding) |
| Assistant → open finding | pass |
| Switch finding | pass (unreviewed state, previous drawing absent) |
| Switch project | pass (project isolation) |
| Project-B contextual question | pass (901 ms, no project-A drawing) |
| Contract refresh and return | pass |

## 6. Uninstallation and isolation

- Silent uninstall exit 0; install directory removed; DEV uninstall key removed.
- DEV data root preserved: 17 files before and after, `projects.json` present.
- MAIN (`%LOCALAPPDATA%\Teikningayfirferð`) unchanged: **131 files before and
  after**, identical main-executable SHA-256
  `B8CCCA9D…9951`, last write `2026-10-28T08:53:30`.
- No production database, `DEMO21` data or installed profile was migrated,
  reset or written.

## 7. Requirement-by-requirement status

| # | Requirement | Status |
|---:|---|---|
| 1 | Clean installation | **PASS** (after removing a stale prior DEV registration; production untouched) |
| 2 | First startup | **PASS** (installed binary, WebView2 page, isolated roots) |
| 3 | Project creation and selection | **PARTIAL** — selection/isolation verified; wizard creation not re-run in the installed app |
| 4 | Real PDF import | **PARTIAL** — real PDFs imported through the installed engine scan; drag/drop UI import not exercised |
| 5 | Extraction and indexing | **PASS** (4/4, installed engine) |
| 6 | Automatic analysis | **PASS** (2 findings, 2 comparisons, coverage complete) |
| 7 | Stop/resume and application restart | **NOT VERIFIED** |
| 8 | Results findings and comparisons | **PASS** |
| 9 | Marked original PDFs and evidence navigation | **PASS** (one first-finding page-input timing note) |
| 10 | Reviewer decisions and persistence | **PARTIAL** — a persisted accepted review was displayed; a new decision was not written through the installed UI |
| 11 | Context-aware deterministic chat | **PASS** (two contextual questions and navigation) |
| 12 | Optional text-LLM chat | **N/A** — P2 returned NO-GO; no model is integrated |
| 13 | Management PDF report | **PASS** (installed engine, 6 pages) |
| 14 | Detailed PDF report | **PASS** (installed engine, 6 pages) |
| 15 | Native Save As, cancel and open | **NOT VERIFIED** on the installed build |
| 16 | Offline startup and use | **PASS** — installed engine had zero provider attempts/responses and the UI recorded zero request failures |
| 17 | Upgrade compatibility | **NOT VERIFIED** — the candidate reused version 0.5.3 after cleaning a stale registration; no genuine prior-version upgrade was exercised |
| 18 | Database persistence and safe uninstall | **PASS for uninstall/isolation**; restart persistence **NOT VERIFIED** |

## 8. Release decision

**NOT RELEASE READY FOR DISTRIBUTION.**

The qualification candidate is a working, isolated Windows installation: it
builds, installs byte-identically, starts, runs a real PDF analysis through the
installed frozen engine, renders both PDF reports, answers contextual questions,
navigates evidence, and uninstalls without touching MAIN or its data. Those are
substantial positives.

It is not classified as a distribution release because:

1. The runtime verification gaps above (native Save As, stop/resume, restart,
   genuine upgrade, wizard import, new review write) are release gates in this
   repository's own rules.
2. The build records `source_dirty=true` because CORE-AI-2/AI-3 evidence remains
   intentionally untracked; a distribution build must be traceable to a clean
   source state.
3. The candidate reuses version 0.5.3; a distribution release must use a new
   immutable version.
4. The installer is unsigned. WP9 previously recorded a Defender false-positive
   quarantine of a different engine build; this candidate ran on the same host
   without a new detection, but that is not an enterprise distribution approval.
5. `workspace_paths.tests.ps1` retains its known encoding-only assertion failure.

The installer artifact remains local under `dist/qualification/releasep3/`.
Nothing was pushed, tagged, published or distributed.

## 9. What would change the classification

- Run the installed GUI native Save As/open/cancel plus a mid-pass stop/resume
  and an application restart against this exact candidate.
- Build a genuinely new version and install it over the prior version to prove
  upgrade compatibility.
- Repeat the installed analysis with a clean source tree (or a documented
  exclusion for the untracked evidence) so `source_dirty=false`.
- Resolve or formally document the Defender/signing boundary before any
  distribution claim.
