# PDF EXPORT UPGRADE — VERKÍS TEMPLATE REPORT (PART B)

Status: **IMPLEMENTED** (opt-in template) — the neutral default is preserved
unchanged. This supersedes `PDF_EXPORT_UPGRADE_ASSESSMENT.md` (the earlier
blocker/plan document).

Honesty legend: **PROVEN** = observed from code/runtime in this session;
**IMPLEMENTED** = production change made; **VERIFIED** = a concrete path was
exercised; **NOT VERIFIED** = needs the installed GUI / another environment;
**LIMITATION** = boundary intentionally left in place.

---

## 1. What changed and why

A **selectable presentation template** was added to the existing PDF export so a
report can be produced in the **Verkís** house style using the supplied header/
footer reference. Only the header, footer and cover chrome change; the engineering
content is identical for every template. The neutral **default** template produces
the **same text, word geometry and vector drawings** as before (raw PDF bytes are
not stable run-to-run — a pre-existing PyMuPDF property, independent of this
change).

Files changed:

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/report_pdf.py` | New `template` option (`default`/`verkis`); branded header/footer + vector Verkís logo; template-aware cover; `template` in `ReportOptions`/`ReportResult`. |
| `desktop/bridge/bim_bridge.py` | New `--template {default,verkis}` argument, forwarded to `ReportOptions`. |
| `desktop/src-tauri/src/commands.rs` | `ReportRequest.template`; forwards only a supported value (`--template default|verkis`). |
| `desktop/src/types.ts` | `ReportRequest.template`. |
| `desktop/src/views/nidurstodur.ts` | Small "Snið skýrslu" selector (neutral / Verkís). |
| `desktop/src/i18n.ts` | Labels for the selector. |
| `bim_review_engine/tests/test_pdf_template.py` | New regression tests (7). |

---

## 2. Interpretation of the two supplied reference images

- **Header:** Verkís logo on the **left** (red chevron over a grey eight-pointed
  star, followed by the navy `VERKÍS` wordmark); a **centred** document title in
  navy with a grey subtitle beneath it; a **right-aligned** bold navy metadata block
  (document no., issue no., date); and a prominent **navy rule** spanning the page
  under the header.
- **Footer:** a thin separator rule, then grey metadata on the left
  (`Verkís hf. · <document>`) and right (`<doc no.> · Útgáfa <n> · <date>`). Page
  numbering was added in the centre for multipage reports (the supplied footer
  excerpt is a single page and does not show numbering; a numbered footer is
  required for multipage reports and is consistent with the reference's metadata
  band).

Brand colours were sampled from the reference: navy `#172A4A`-ish
(`VERKIS_NAVY`), red `#DE0D1C`-ish (`VERKIS_RED`), slate grey (`VERKIS_GREY`).

---

## 3. Design decisions

- **Vector logo, no committed proprietary asset.** The Verkís mark is
  reconstructed from vector primitives (`_draw_verkis_logo`: eight-pointed star +
  red chevron + `VERKÍS` wordmark) so the PDF carries no stretched low-resolution
  screenshot and the repository contains **no proprietary branding asset** — only
  generic drawing code. This also keeps exports working with no external file
  dependency. A caller-supplied `logo_path` (from an authorized root) overrides the
  reconstruction, and `company_name` overrides the footer identity — so the
  vendor's official artwork can be dropped in later without layout work.
- **One shared renderer.** The template is a chrome switch inside the existing
  `_Writer`; the table engine, evidence rendering, pagination and all data
  collection are shared, so the template cannot alter a finding, a reference, a
  classification or the coverage statement.
- **Fail-safe selection.** `normalize_template()` maps any unknown value to
  `default`, in the engine, the bridge and the Rust command.
- **Consistent chrome on every page.** The branded header/footer is drawn on every
  page (including the cover), with the content starting below the header rule
  (`VERKIS_CONTENT_TOP = 86 pt`) so nothing overlaps. Right-aligned metadata and
  footer text are **width-clamped with an ellipsis**, so a pathologically long
  project number can never collide with the centred title/page number or spill past
  the margin.

---

## 4. Actual generated output (visually inspected)

Synthetic review data was rendered through the production
`build_review_report_pdf` path in both templates and every page was rasterised and
inspected. Preview files (synthetic, **not** committed):
`%TEMP%\kilo\pdf-preview\` (`sample-default.pdf`, `sample-verkis.pdf`, and
`sample-*-p1..p5.png`).

- **Verkís cover (p1):** logo left, centred "Yfirferðarskýrsla" + subtitle, right
  metadata block (`Skýrsla nr.`, `Verkefni nr.`, `Dagsetning`), navy rule, then
  project identity, report-property table and the disclaimer. Matches the supplied
  header/footer structure.
- **Verkís middle page (p2) and final page (p5):** identical header position and
  footer on every page; footer left `Verkís hf. · Yfirferðarskýrsla`, centre
  `Síða i af 5` in navy bold, right `<verknr.> · Útgáfa <n> · <date>`.
- **Default cover (p1):** unchanged blue band + three-field footer.

All five pages were inspected: headers and footers are correctly positioned, no
text overlaps them, tables stay inside the margins, Icelandic renders correctly
(`ð þ æ ö`, accents), and page numbering is correct on every page.

---

## 5. Before / after

| Aspect | Before (default) | After (Verkís template, opt-in) |
|---|---|---|
| Header | thin muted banner on pages after the cover | branded logo + centred title + right metadata + navy rule on every page |
| Footer | run id / page / date | `Verkís hf. · document` / page number / project·Útgáfa·date |
| Cover | full-width blue band title | branded header carries the title; body starts with project identity |
| Logo | optional caller logo only | vector Verkís mark + wordmark on the left |
| Content | — | **identical** (findings, evidence, coverage, disclaimer) |
| Default output | — | **unchanged** |

---

## 6. Data-integrity and pagination tests (VERIFIED)

`bim_review_engine/tests/test_pdf_template.py` (7 tests, all passing):

1. template selection fails safe (unknown → default; case-insensitive `VERKIS`);
2. the Verkís template renders the wordmark, the branded footer identity and
   correct `Síða i af N` numbering;
3. **content parity** — with the template chrome removed, both templates produce the
   **same content lines** (findings, tables, values, project identity, disclaimer);
4. chrome never overlaps content — the wordmark stays inside the header band, no
   word straddles the footer rule, and no body text intrudes into the header band;
5. multipage pagination — a 40-finding Verkís report paginates with a correct,
   consistent footer on every page;
6. the bridge accepts `--template verkis` and returns `template="verkis"`;
7. a pathologically long project number is **truncated with an ellipsis**, never
   overlapping the centred title or spilling past the margin.

The pre-existing Phase 5D tests (default template, Icelandic + page numbers,
evidence, overwrite guard, no-migration) still pass unchanged.

---

## 7. Independent review

A separate read-only adversarial reviewer (AST-level function diff; dual-engine
render comparing text/geometry/drawings; instrumented content-call log; layout
audit; fail-safe probes) assessed the change. **All six claims were SUPPORTED**
(default output unchanged; content parity; no proprietary asset; fail-safe
selection; layout integrity; no data-integrity/safety regression). Findings and
disposition:

| Finding | Severity | Disposition |
|---|---|---|
| Long header/footer metadata could overlap the centred title/page number | low | **Fixed** — width-clamped with an ellipsis; regression test added. |
| `company`/`logo_path` accepted but ignored under the Verkís template | low | **Fixed** — a supplied logo/company now overrides the reconstruction. |
| The report's "byte-for-byte unchanged" wording was imprecise | doc | **Fixed** — restated as identical text/geometry/drawings. |
| A staged doc deletion left the new report untracked/dangling | process | **Fixed** — the superseded assessment doc is preserved (marked superseded), not deleted. |
| Weak parity assertion / a dead test variable | test hygiene | **Fixed** — parity now compares the full content-line set; dead code removed. |

No correctness, security or data-integrity defect was found; the review did not
build the Rust binary, so the `cargo test` result for this change is independently
verified by the author run, not by the reviewer.

---

## 8. Limitations

- **LIMITATION (build):** the change is in source and is wired through the bridge,
  Rust and the GUI, but the **currently installed** DEV application is an older
  build, so the new selector appears only after a rebuild/installer. This is a
  DEV/build limitation, not a code gap. No installer was built (per the standing
  boundary).
- **LIMITATION (fidelity):** the logo is a **vector reconstruction** from the
  reference, not the vendor's original artwork. It is high-quality and visually
  consistent with the reference, but it is not asserted to be the exact official
  asset. If the official vector/PNG logo is provided, it can be used via the
  existing `logo_path` seam without further layout work.
- **LIMITATION:** only the header/footer/cover were re-styled. No new report
  sections, data or claims were added.

---

## 9. Export verdict

**IMPLEMENTED and VERIFIED for the production render path and tests; NOT VERIFIED
in the installed GUI (rebuild required).** The Verkís template reproduces the
supplied header/footer layout with a vector logo, preserves all engineering content
exactly, keeps page numbering correct across multipage reports, and leaves the
neutral default untouched.
