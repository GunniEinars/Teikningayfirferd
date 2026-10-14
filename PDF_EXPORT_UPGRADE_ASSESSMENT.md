# PDF EXPORT UPGRADE — ASSESSMENT AND BLOCKER (PART B)

> **SUPERSEDED.** This document recorded the B1 review and the blocked state
> before the Verkís reference images were supplied. The template has since been
> implemented: see `PDF_EXPORT_UPGRADE_REPORT.md`. This file is preserved as
> historical evidence of the pre-implementation analysis; its "BLOCKED" status is
> no longer current.

Status: **BLOCKED PENDING REFERENCE IMAGES** *(historical — superseded).* No Part B
code change was made at the time this was written.

Per the operator gate (Gate 0, item 7): *"If the images are missing, proceed only
with Part A and request the images before implementing branded PDF formatting."*
The two Verkís header/footer reference images are **not available** to this session,
so the branded template (B2) has **not** been implemented. This document records the
required **B1 review** of the existing export and the precise plan + request.

---

## 1. Missing reference assets (requested)

The prompt referred to "two attached Verkís header and footer reference images", but
no image attachments were delivered with the request, and none are present anywhere
reachable, including:

- the repository working tree (tracked and untracked; `git status` clean),
- `.kilo/` evidence/plans directories,
- `%TEMP%\kilo`,
- `%USERPROFILE%\Downloads`, `\Desktop`, `\Pictures`,
- the newest files anywhere in the workspace (all predate this session).

**Requested to proceed with Part B:** the two reference images
(**Verkís Header**, **Verkís Footer**), supplied as files. Without them, reproducing
"matching proportions, positioning and alignment" and "correct Verkís logo treatment"
would require guessing branding, which the prompt explicitly forbids.

---

## 2. B1 — Review of the existing PDF export (PROVEN, read-only)

### 2.1 Where it lives

| Layer | Location | Role |
|---|---|---|
| Renderer | `bim_review_engine/bim_engine/report_pdf.py` | Builds the A4 PDF from persisted data (PyMuPDF). ~1,258 lines. |
| Bridge command | `desktop/bridge/bim_bridge.py::cmd_review_report` (`review-report` subcommand, ~line 595) | CLI entry; constructs `ReportOptions`; guards the output path. |
| Rust command | `desktop/src-tauri/src/commands.rs::generate_review_report` (~line 2018) | Spawns the bridge; `open_last_report` opens the result. |
| Frontend | `desktop/src/api.ts::generate_review_report` (~line 175) | UI → Tauri call. |
| Tests | `bim_review_engine/tests/test_phase5d_report.py` (8 tests) + `tests/test_reporting.py` | Includes Icelandic text + page numbers, pagination, overwrite guard. |

### 2.2 Current capabilities (already substantial)

- **Data source**: the persisted SQLite review database (`collect_report_data`),
  not the UI — so the export is deterministic and evidence-bound.
- **Page format**: A4 portrait, 595×842 pt; margins L/R 48 pt, top 64 pt, bottom 58 pt
  (`PAGE_W`, `PAGE_H`, `MARGIN_*`).
- **Cover page**: blue accent band (`ACCENT = (0.13, 0.28, 0.45)`), title, project
  identity, report metadata table, and a disclaimer callout.
- **Header**: a one-line "banner" drawn on every page **after** the cover
  (`_Writer.finish`).
- **Footer**: left = run id + revision, centre = `Síða {i} af {total}` (colour ink),
  right = generation timestamp — on every page.
- **Page numbering**: correct `i+1 of total`.
- **Sections/buckets**: confirmed / investigation / unreviewed / rejected / stale,
  each with an Icelandic heading and note; the disclaimer explicitly states the
  report is a working document, **not** an approval/certification.
- **Tables**: header-bg rows, zebra striping, column widths, word-wrap, page-break
  with repeated headers (`_Writer.table`).
- **Evidence**: rendered evidence images with anchor boxes (`_EvidenceRenderer`,
  `_evidence_images`, `_draw_anchor`) tied to the finding.
- **Findings** include severity, confidence, review status, evidence text and
  review history.
- **Icelandic**: base-14 Helvetica/Times round-trip Latin-1 (incl. `ð þ æ ö` and
  accents) with a typographic-sanitizer fallback (`Fonts.sanitize`); a company font
  can be supplied via `BIM_REPORT_FONT` / `BIM_REPORT_FONT_BOLD`.
- **Branding seam already exists**: `ReportOptions.company_name` and
  `ReportOptions.logo_path`; `_cover_branding` draws a caller-supplied logo only —
  it **never** fabricates a seal/signature/mark. The bridge constrains a logo to the
  data dir or project root (`_safe_logo_path`).
- **Safety**: `_guard_output_not_source` refuses to overwrite an original source
  PDF; the report is written atomically; `test_pdf_export_does_not_migrate_or_touch_sources`
  proves the export does not touch sources.

### 2.3 Where the Verkís template fits

A **selectable template** can be added **without** replacing the pipeline:

- add `ReportOptions.template: str = "default"` (values `default`, `verkis`) and a
  small template registry;
- keep `render_report`/`_Writer` shared; the template only changes:
  - the **header** (logo + title block band vs. the current plain banner),
  - the **footer** (branded footer layout vs. the current three-field footer),
  - the cover branding treatment;
- keep all **data, findings, evidence, pagination and integrity logic identical**, so
  the template cannot change engineering conclusions;
- expose the choice as a small option in the existing export flow
  (`generate_review_report` options → bridge `--template`), defaulting to the current
  neutral layout.

### 2.4 Assets and confidentiality

Per B5: the neutral/default template stays the default; the Verkís template is
opt-in. Brand assets are company-proprietary — per AGENTS.md they must **not** be
published to the personal GitHub repository. Plan: store Verkís assets **locally**
(outside version control, or under a path that the bridge confines like
`_safe_logo_path` already does) and version only the **generic template
implementation** with a **synthetic branding fixture** for tests. Vector
reconstruction (not stretched screenshots) is planned once the references are
available.

---

## 3. Planned Part B execution (once images are supplied)

1. **B2/B3** Implement the Verkís template (header/footer/cover) as an option; keep
   the neutral default; high-quality/vector assets; A4; Icelandic-safe.
2. **B4** Prove data parity: identical findings/evidence/status/open questions
   between templates (byte-level content checks, not just "renders").
3. **B6** Generate synthetic sample PDFs: 1-page, multipage, many-findings, long
   text, incomplete coverage, Icelandic, with evidence images, in **both** templates;
   render pages to images and inspect first/middle/last; compare against the supplied
   references.
4. **B7** GUI option to choose the template; default unchanged.
5. **B8** Independent review (layout fidelity, data completeness, pagination,
   confidentiality), with corrections + regression tests.
6. Documentation + `CHANGELOG.md`; qualified commit; push.

---

## 4. Verdict

**BLOCKED** — the branded (Verkís) PDF template cannot be implemented or accepted
without the two reference images. The existing export is understood, its
template seam is identified, and the neutral default can be preserved. **No Part B
source change was made in this session.**

To unblock: supply **Verkís Header** and **Verkís Footer** reference images.
