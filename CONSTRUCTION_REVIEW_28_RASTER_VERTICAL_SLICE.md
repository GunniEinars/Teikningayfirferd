# CONSTRUCTION REVIEW-28 — Raster-to-engineering vertical slice

Date: 2026-11-10
Status: implemented in source, uncommitted, unreleased, not independently reviewed.

## What was implemented

One narrow **read-side** authority, not a new comparator, evidence store or
schema:

- `bim_engine/raster_dimensions.py`
  - `RASTER_APPARATUS_VERSION` 1.1.0.
  - Tolerant OCR-to-apparatus association: fused OCR text boxes may drift a few
    tenths of a point from the raw observation; the association is still made by
    text and bbox agreement, never by the printed value.
  - `qualify_raster_reading()` / `RASTER_QUALIFIED_READING_VERSION` 1.0.0: a
    read-only qualification that requires corroborated apparatus, a real line and
    both terminations, a single agreeing declared scale, explicit resolved view
    scale, an established mm unit, a positive printed value, and
    `value_independence=printed_value_not_used_to_select_segment`. The persisted
    annotation is never mutated and is never made comparison-eligible.
- `bim_engine/dimension_chain.py`
  - `DIMENSION_CHAIN_VERSION` 1.1.0.
  - Loads raster-qualified rows as a **separate reading authority**
    (`native` vs `raster_qualified`); the grouping key includes the authority, so
    a chain never mixes native and raster readings.
  - `candidate_pages()` selects pages whose only line evidence is a narrow raster
    chain, so the adaptive plan and the rule both reach them.
  - R-J1 details/candidates carry `evidence_authority`, `raster_qualified`,
    `native_pdf_vector_authority` and the per-reading render/clip/scale/seed
    provenance.
  - The finding remains an advisory `inquiry` and says in Icelandic that the
    reading is scanned raster/OCR evidence, not original PDF vector authority.
- `bim_engine/ocr_engineering_evidence.py`
  - `OCR_ENGINEERING_EVIDENCE_VERSION` 1.3.0.
  - `unit_declaration_spans()` adds a printed page-level mm declaration recovered
    from OCR to the span set used for view/unit detection. It carries no length
    and cannot create an annotation.
- `bim_engine/indexing.py`: adds those unit-context spans.
- `bim_engine/drawing_views.py`: shared `is_page_unit_declaration()` predicate.
- Versions: `INDEX_RULE_VERSION` 2.9.19, `RULE_SET_VERSION` 3.12.0,
  `COVERAGE_VERSION` 1.23.0, `CONTRACT_VERSION` 1.58.0,
  `REPORT_VERSION` 1.5.32, `ASSISTANT_VERSION` 1.3.14.
  Schema v18 and the comparator are unchanged.

## Controlled image-only benchmark

Two productions-shaped native sheets (300 + 200 + 300 = 800 mm at 1:10) were
rasterised at 300 dpi to image-only PDFs. Each derivative is verified to contain
**0 native text characters, 0 native vector drawings and exactly 1 embedded
image**; the native counterpart remains outside the runtime input.

The real local OCR + production indexing + R-J1 path produced, on the clean
derivative:

- 4 annotations (300/200/300/800), all `status=observed`;
- 4 corroborated raster apparatus candidates;
- 1 narrow raster-qualified chain with 3 segments and 1 overall;
- boundaries exactly consecutive and matching (200.16 / 285.12 / 341.28 /
  426.96 pt), scale 1:10, unit mm, `consistent_exact=1`, 0 findings.

The same chain is produced by the **native** counterpart through the unchanged
native path; the native result and the raster result are both 800 = 800.

## Controlled cases

| Case | Genuine image-only edit | Result |
|---|---|---|
| `equal` | clean derivative | 1 completed raster chain, exact, 0 findings |
| `changed` | overall glyphs 800 → 810, same geometry | 1 raster chain, 1 advisory inquiry, −10 mm |
| `ambiguous_scale` | local `1:20` competing declaration | 0 chains, 4 `view_scale_not_explicit` refusals |
| `missing_tick` | shared termination erased in pixels | 0 chains, 2 `span_does_not_match_declared_scale` |
| `interrupted` | overall line broken in pixels | 0 chains, no parallel overall + span refusal |
| `unrelated_line` | decoy 800 line elsewhere | clean 800 chain; decoy never joined |
| `changed_decoy` | 810 overall plus decoy 810 line | 1 chain, 1 advisory inquiry; geometry not redirected |
| `ocr_error_glyph` | middle glyph changed to `3l0` | 0 chains, OCR/scale refusal |

No false subject association was observed. The changed-value case keeps the same
chain identity and recorded geometry; only the printed overall differs.

## Authority boundary

- `corroborated_advisory` alone is **not** comparison-eligible.
- A raster row enters R-J1 only after `qualify_raster_reading()` rechecks every
  scope/scale/unit/geometry fact.
- The annotation remains `observed` and `comparison_eligible=0`.
- A discrepancy is an advisory inquiry, never a confirmed design defect.
- Native chains retain their exact previous grouping and outcome.

## Limitation

The positive raster chain is a controlled rasterised derivative, not an
independently authored archival scan. The genuine CR27 HABS sheet supplies
advisory apparatus evidence but no R-J1 chain/subject. Real archival scanned-chain
generalization is therefore **not yet proven**.
