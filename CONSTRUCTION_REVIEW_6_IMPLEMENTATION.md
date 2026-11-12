# CONSTRUCTION REVIEW-6 — Implementation

**Status:** implemented in source, unreleased, not pushed, not independently
reviewed. Evidence: `CONSTRUCTION_REVIEW_6_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_6_ACCEPTANCE.md`, `snapshots/construction_review_6/`.

## 1. Summary

CR6 does two things inside the existing production architecture:

1. **Bounded OCR rotation elision** removes duplicate quarter-turn inference on
   raster body tiles and scanned title-block priors while preserving the full
   fallback when the read is weak or the orientation is not yet established.
2. **Repeat-observation OCR documentary qualification** turns the CR5 advisory
   projection into a reviewer-confirmable documentary reference and one advisory
   `R-D2` inquiry with exact source evidence. It never creates a reference,
   relationship, comparison or defect.

No new OCR engine, model, provider, VLM, scheduler, planner, comparator,
evidence store, schema or migration was added.

## 2. Performance implementation

File: `bim_review_engine/bim_engine/ocr_integration.py`
(`OCR_INTEGRATION_VERSION` `1.3.0` → `1.4.0`).

### 2.1 Native/bounded identity regions

`_identity_consensus_region(entry)` now requires more than one rotation
candidate. A native title-block region with a supported native direction uses
its own bounded candidate set (one horizontal turn, or the two vertical turns).
The full four-quarter search is used only for a scanned region with no native
direction. `_region_cache_context` therefore uses the region's own candidate set
for every role, matching the executor.

### 2.2 Page-oriented first-stage early exit

For a full four-quarter raster body tile, the page-oriented pair
(`page_rotation`, `page_rotation+180`) is tried first. The existing
`_is_strong_content` helper — explicitly documented as sufficient evidence to
stop paying for remaining quarter turns — now also stops after the first stage.
The recogniser's line-orientation classifier already reads quarter-turn text, so
the opposite page turn is not an independent hypothesis. A weak stage still
searches the remaining turns.

### 2.3 Identity consensus staging

The page-oriented pair is evaluated first for a scanned identity region. A
two-turn consensus that produces a complete, well-formed drawing identifier
(≥ 4 characters, alphanumeric or explicitly separated) stops the search. A short
or ambiguous token keeps the full four-quarter search;
`_identity_consensus_conclusive` is the only new acceptance predicate, and it is
used only to decide whether to *stop*, never to accept an identity. The actual
identity selection remains the existing consensus/identity pipeline.

### 2.4 Later title-block prior after orientation is settled

`OcrRuntime.last_identity_evidence` records the consensus evidence of the most
recent identity region. When a first title-block region establishes the page's
read orientation, a later title-block prior is limited to the page-oriented pair
(two turns) instead of four. It still detects a competing identity in the other
half; only the other-axis turns are elided. The cache candidate set and params
hash stay unchanged, so a warm run can still reuse the cold result.

### 2.5 Sparse/line-work fallback

A sparse/line-work tile still gets the cheap upright pass first. If that produces
no text, the fallback keeps **all remaining quarter turns**; only the already
attempted upright pass is removed. Removing the other axis was evaluated and
rejected: a genuinely rotated dimension or callout can be in either axis, and a
real Stage 3 regression test proved that the narrower fallback lost coverage.

### 2.6 What did not change

- No page, region, candidate or evidence is silently skipped.
- The page time budget, partial coverage, resume and retry behaviour are
  unchanged.
- No OCR accuracy guard was weakened. The same confidence floor, qualification
  and evidence persistence apply.

## 3. Documentary qualification

New file: `bim_review_engine/bim_engine/ocr_documentary_qualification.py`
(`OCR_DOCUMENTARY_QUALIFICATION_VERSION` 1.0.0,
`QUALIFY_MIN_CONFIDENCE` 0.90, `QUALIFY_MIN_DISTINCT_PAGES` 2).

### 3.1 Input and authority

The module consumes `build_ocr_documentary_evidence(db, run_id)` from CR5. It
does not read pixels, run OCR, write evidence or create a finding.

Result authority:

```
authority              = "ocr_documentary_qualified_reference"
admission              = "qualified_for_reviewer_confirmation"
creates_reference      = False
creates_relationship   = False
creates_finding        = False
comparison_admitted    = False
```

Each qualified entry records `target_identity_authority` (`native` or `ocr`),
the source pages, every observation's page/bbox/confidence/cue/classification,
the target page, the qualification basis and its limitations. An OCR-supported
target is never labelled native.

### 3.2 Qualification rules

A normalized code is qualified only if all hold:

- every accepted observation is a completed current-generation OCR line from a
  documentary body role with an explicit cue and confidence ≥ 0.90;
- at least two distinct source pages produced the same normalized code;
- every observation agrees on one imported target page;
- the target page is not a source page;
- the target's printed identity authority is native or OCR-supported;
- the candidate classification is a corroborated imported identity.

Refusals are explicit and counted by reason: single page, low confidence,
implicit/tolerant cue, not-present target, ambiguous/competing target,
filename-only target, self reference, inconsistent target set.

A not-present code is **not** qualified. There is no independent evidence in
this slice that distinguishes an omitted drawing from a legitimate external
document, an OCR misread or a separately delivered package. It stays advisory.

Two observations from the same OCR recognition pass are not treated as
independent *native* corroboration. The qualification basis is explicitly
"repeat OCR observation"; the target tier is reported separately.

## 4. Actionable reviewer item (`R-D2`)

File: `bim_review_engine/bim_engine/rules.py`.

`OcrDocumentaryReferenceConfirmation` (`R-D2`, version 1.0.0,
`RULE_SET_VERSION` `3.4.0` → `3.5.0`):

- returns `not_applicable` when OCR documentary evidence was not evaluated;
- records bounded `insufficient` evaluations for refused codes;
- creates one `inquiry` per qualified reference;
- severity `inquiry`, confidence `possible_inconsistency`, category
  `ocr_documentary_coordination`;
- evidence: one source entry per OCR observation with its exact page, bbox,
  printed code, normalized code and confidence, plus one target identity entry;
- the finding text explicitly says the reference is OCR-tier, not native, and
  that the item is a review request, not a defect or a missing drawing;
- fingerprint/group identity are value-independent (`normalized_code`,
  `target_page_uid`) and stable across repeats.

The finding uses the ordinary findings lifecycle, so it is visible in Results,
both PDF reports and the deterministic assistant without a new UI workflow.

## 5. Contract, coverage, Results, PDF and assistant

### 5.1 Review contract

`bim_review_engine/bim_engine/review_contract.py` (`CONTRACT_VERSION`
`1.43.0` → `1.44.0`) adds:

- top-level `ocr_documentary_qualification` (full read-only projection).
- The existing finding evidence projection now distinguishes OCR evidence:
  `drawing_evidence.py` marks an `ocr_documentary_reference` location as
  `status="approximate"`, reason "bbox recorded from an OCR observation, not a
  native PDF text layer", provenance `evidence_origin="ocr"` and
  `native_span_verified=false`.

### 5.2 Analysis coverage

`bim_review_engine/bim_engine/analysis_coverage.py` (`COVERAGE_VERSION`
`1.12.0` → `1.13.0`) adds nested `ocr_documentary_qualification`. It is advisory
and never enters the engineering-gap list or downgrades the coverage status.

### 5.3 Results

`desktop/src/types.ts` and `desktop/src/views/nidurstodur.ts` show
`ocrDocumentaryQualified` from the nested coverage record. The i18n label is
"OCR-tilvísanir sem uppfylla endurtekna athugun (yfirferðarbeiðni)". The
category label is "OCR-tilvísun úr skönnuðu blaði".

### 5.4 PDF reports

`bim_review_engine/bim_engine/report_pdf.py` (`REPORT_VERSION` `1.5.17` →
`1.5.18`) adds a qualification sentence to both report kinds and the category
label. The sentence states that qualified references are reviewer-confirmation
items only and confirm neither a defect nor a missing drawing. The detailed
report renders the source evidence crops through the existing evidence renderer.

### 5.5 Deterministic assistant

`bim_review_engine/bim_engine/review_assistant.py` (`ASSISTANT_VERSION` `1.3.5`
→ `1.3.6`) exposes `documentary_qualified`,
`documentary_qualified_observations` and the qualification authority in coverage
facts, and adds a bounded coverage sentence. The ordinary findings answers
already include the `R-D2` inquiry in current counts.

## 6. Adaptive plan

`bim_review_engine/bim_engine/adaptive_analysis.py`:

- `PageEvidenceProfile` gains `ocr_body_line_count`, computed from completed OCR
  body/documentary lines scoped to the analysis run.
- The registry gains `R-D2`, with its required/supported evidence and
  non-discipline-specific scope.
- `_page_checks` selects `R-D2` only where OCR body text exists; elsewhere it is
  `not_applicable`. This is an explicit decision, not a silent skip.

## 7. Versions

| Constant | Before | After |
|---|---|---|
| `OCR_INTEGRATION_VERSION` | 1.3.0 | **1.4.0** |
| `OCR_DOCUMENTARY_QUALIFICATION_VERSION` | — | **1.0.0** |
| `RULE_SET_VERSION` | 3.4.0 | **3.5.0** |
| `CONTRACT_VERSION` | 1.43.0 | **1.44.0** |
| `COVERAGE_VERSION` | 1.12.0 | **1.13.0** |
| `REPORT_VERSION` | 1.5.17 | **1.5.18** |
| `ASSISTANT_VERSION` | 1.3.5 | **1.3.6** |
| `INDEX_RULE_VERSION` | 2.9.12 | **unchanged** |
| Schema | v18 | **unchanged** |

`INDEX_RULE_VERSION` is intentionally unchanged: CR6 adds no new indexing
artifact. The OCR rotation plan is part of the OCR integration/cache identity,
and existing OCR evidence remains valid. A new analysis applies the optimized
plan; an existing run's persisted OCR lines are still valid input to the new
qualification.

## 8. Tests

New: `bim_review_engine/tests/test_construction_review_6_ocr_documentary.py`
(10 tests). It proves qualification positive/refusal boundaries, the OCR-tier
target label, the R-D2 finding/evidence/no-authority-write contract, the
approximate OCR location, the no-OCR `not_applicable` path and the adaptive
selection.

Updated version pins in existing tests for the additive contract/coverage/report/
assistant versions.

See `CONSTRUCTION_REVIEW_6_ACCEPTANCE.md` for the exact suite results.
