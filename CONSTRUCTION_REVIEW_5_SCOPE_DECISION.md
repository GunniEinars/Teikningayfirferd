# CONSTRUCTION REVIEW-5 — SCOPE DECISION

Status: implemented in source, uncommitted, unreleased and not independently
reviewed.

This is the pre-implementation decision record. It was written after inspecting
the current source, the preserved real corpora and the accepted AE-2A/CR1–CR4
behaviour. Implementation evidence is in
`CONSTRUCTION_REVIEW_5_IMPLEMENTATION.md`; measured results are in
`CONSTRUCTION_REVIEW_5_REAL_WORLD_EVALUATION.md`.

---

## 1. Baseline preserved

- HEAD: `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` (before CR5 edits).
- Branch: `review/stage3-source-freeze-2026-10-23`.
- The working tree already contained the accumulated AE-2A and CR1–CR4 work
  (44 modified tracked files, ~30 untracked records/modules/tests). CR5 was
  layered on top; nothing was reset, stashed, discarded or reformatted.
- CR4's source (`references.py` body-reference pass, R-D1 series classifier,
  detection series split, `INDEX_RULE_VERSION` 2.9.12, `RULE_SET_VERSION` 3.4.0)
  and its 8 tests are present and pass.
- The CR5 change adds no schema migration, provider, OCR model, VLM, scheduler,
  installer or installed-data change and does not touch MAIN, PILOT or USB.

## 2. Real evidence available

| Set | Pages / files | Representation (CR5 profile) | Role |
|---|---:|---|---|
| `case-USK23020107` (project 22150) | 39 / 4 | 15 mixed, 24 raster-only | primary plumbing/electrical mixed/raster set |
| `case-USK24030047` (project 23224) | 20 / 4 | 10 mixed, 10 raster-only | structural steel + plumbing multi-discipline set |
| `case-USK23080234` (declared held-out) | 35 / 6 | 25 mixed, 10 raster-only | held-out regression (previously inspected) |
| 44-sheet reference | 44 / 44 | 40 native geometry, 4 native text | structural regression |
| 30-sheet structural source | 30 / 30 | native | structural regression |
| 19-family archive corpus | 469 pages | mostly raster | context only; not one project |

The page-representation profile matches the engine's own
`ocr_policy.PageContentClass` intent: a page with no native text/vector and a
full-page image is `raster_only`, not `empty`. The 24 pages in
`case-USK23020107` and the 10 pages in `case-USK24030047` are genuine raster
drawings (140–280 image tiles, page-sized coverage), not blank pages.

## 3. What is already implemented (source-proven)

- Whole-page/tiled OCR (`OcrMode.FULL_PAGE/TILED`, role `BODY`) is implemented
  and persisted in `ocr_lines`/`ocr_regions` with engine, model, manifest,
  confidence, bbox/polygon in stored PDF points, rotation/deskew, render id and
  source sha256. `ocr_integration.integrate_page_ocr` is the only indexing entry
  point and is activated by `--offline-ocr` or the typed full-review config.
- OCR body text was **persisted but not consumed by any normal review
  projection** after indexing. Identity consumes only `TITLE_BLOCK`-role OCR
  (`ocr_integration.py:2883-2899`); CR4 body references are native-only
  (`references.py:378-381`); `printed_callouts` is native-only
  (`printed_callouts.py:444-457`); `view_references` requires a proven printed
  base (`view_references.py:203-222`).
- The adaptive plan already classifies every page into
  `native_geometry` / `native_text_documentary` / `mixed_native_and_raster` /
  `raster_ocr` / `unreadable` and records per-check
  selected/eligible/not-applicable/deferred/unsupported decisions. It is
  observational, not the rule gate.
- The coverage model does not distinguish native/mixed/raster/empty; it records
  extraction status, page fully/partially/unread, OCR required/completed and
  region inspection states.

## 4. Actual gap selected for CR5

**OCR drawing-body text that is already persisted has no review projection, so a
mixed or raster sheet contributes no documentary evidence even when the local
OCR recognises a printed drawing reference on it.**

This is not a request for another OCR engine or a new database. It is a missing
read-only projection over evidence the application already produces.

Real evidence that the gap matters:

- On `case-USK23020107` raster page 0 of
  `7b826f5a-8c53-4240-beae-3cf152da164f.pdf`, the pinned local OCR recovered
  `Snið tekið af telikningu R201` (confidence 0.902) and the sheet code `R201`
  (1.000), among 274 recognised lines.
- On `case-USK24030047`, the persisted OCR lines contain
  `Sjá teikn. A2 007` on two body regions (confidence 0.9924 and 1.0 in the
  final run), and `UNP stálbiti, sjá burðarbolsteikn.` on another page.
- The same corpus contains many OCR lines that are notes, equipment labels,
  Icelandic requirement text and misread diacritics. The evidence is real but
  noisy, so it cannot inherit native authority.

## 5. Selected capability

**An advisory, source-grounded OCR drawing-body documentary evidence projection.**

A completed OCR body/tile observation at or above confidence 0.80 may produce a
cue-gated printed sheet-code candidate. The candidate is classified against the
run's independently persisted printed identities:

- `self_reference` — the code is the page's own printed identity;
- `corroborated_imported_identity_native` — the code matches a **native**
  printed identity of another imported page;
- `corroborated_imported_identity_ocr` — the code matches an OCR-supported
  printed identity;
- `corroborated_imported_identity_filename` — only a filename identity exists
  (weakest tier);
- `ambiguous_imported_identity` — the code matches more than one page;
- `not_present_in_imported_set` — no printed identity matches.

Every candidate carries `authority="ocr_advisory_documentary_candidate"`,
`admission="not_admitted"`, `creates_reference=false`,
`creates_finding=false`, `creates_relationship=false` and
`comparison_admitted=false`.

The projection is:
- read-only and deterministic;
- scoped to the current coverage pass's OCR generation, never a legacy or
  superseded generation;
- bounded in candidates and context length;
- exposed in the review contract, coverage, both PDFs, Results and the
  deterministic assistant.

## 6. Why this is genuinely useful and why it does not overreach

Useful: a reviewer looking at a raster plumbing/electrical sheet now sees that
the sheet prints a reference to `A2 007`, with the exact OCR observation,
confidence, page and bbox. Previously the same sheet produced no documentary
evidence at all. If the target is an imported native identity, the candidate is
independent corroboration that the target exists in the set; if it is not, it is
a review lead.

Not overreaching: the candidate is never a reference, a relationship, a
missing-drawing claim, an identity, an engineering subject or a comparison. The
existing native reference/reconciliation/R-D1 pipeline remains the only
authority that can create those outcomes. A recognised string does not become
engineering proof because its confidence is high.

## 7. Alternatives rejected

| Alternative | Why rejected |
|---|---|
| Admit OCR body references into the native `references` table / R-D1 | An OCR misread could create a documentary finding. CR4 deliberately refuses OCR here; CR5 keeps that boundary. |
| Treat OCR text as a drawing identity for body content | Identity authority is title-block-only. Body OCR must not compete for identity. |
| Use matching OCR values to create engineering comparisons | Forbidden by the evidence contract and unsupported by independent scale/termination evidence. |
| Build a raster line/termination geometry engine | Phase D measured the packaged OpenCV detector: 929 raw segments on one real sheet, synthetic recall 0.75/0.25/0.75 at 0°/1°/3° rotation, and no scale/termination semantics. The prerequisites are missing; production activation is not justified. |
| A new OCR engine or model | The existing pinned RapidOCR/ONNX pipeline already produces the text. The gap was consumption, not recognition. |
| A new database or dashboard | The evidence is already in `ocr_lines`/`ocr_regions`; the contract/coverage/PDF/assistant already exist. |
| A third planner or discipline-specific checks | The adaptive plan is already the planner. No verified discipline-specific subject identity exists for plumbing/HVAC/electrical/fire checks, so implementing them would invent authority. |

## 8. Explicit non-goals

- No claim that plumbing/HVAC/electrical/fire/architectural drawings are
  engineering-reviewed.
- No OCR-based comparison or finding; no physical-instance identity or clash
  detection.
- No raster geometry activation.
- No new schema, migration, provider, OCR model, VLM, scheduler, installer,
  release, push or installed-data change.
- No change to CR1–CR4, AE-2A, the comparator, grid, cross-view, cross-revision,
  duplicate-submission or project-property logic.

## 9. Scope discipline checkpoint

The change is one read-only module plus additive projections. It does not
replace a subsystem, introduce a parallel source of truth, create a second
execution pipeline or weaken a safety boundary. If a later review finds that the
advisory tier is being read as authority, the correct correction is to tighten
the projection, not to promote OCR into the native reference pipeline.
