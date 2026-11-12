# CONSTRUCTION REVIEW-6 — Scope decision

**Status:** implemented in source, unreleased, not pushed, not independently
reviewed. This document records the scope decision before acceptance; the
acceptance record is `CONSTRUCTION_REVIEW_6_ACCEPTANCE.md`.

## 1. Starting source state

The work began from a repository containing the accumulated, uncommitted
AE-2A and CR1–CR5 development. The complete working-tree state (tracked
modifications and untracked files, including acceptance evidence) was recorded
before any edit. No branch, stash, reset, bulk reformat, rebuild or protected
data operation was performed.

The relevant baseline at the start of CR6 was:

- CR5 advisory OCR documentary projection
  (`bim_engine/ocr_documentary_evidence.py`, authority
  `ocr_documentary_advisory_candidate`, admission `not_admitted`).
- CR4 cue-gated native body references (`INDEX_RULE_VERSION` 2.9.12,
  `RULE_SET_VERSION` 3.4.0).
- The normal full-review path: extract → index/OCR → reconcile → detect/V1 →
  V2 → review contract → Results/PDF/assistant.
- The pinned `.venv-ocr` runtime (RapidOCR 3.10.0 / ONNX Runtime CPU) and the
  approved local OCR model bundle.

## 2. The two CR5 problems

### Problem A — performance

On the 20-page mixed `case-USK24030047` collection, CR5 measured a local-OCR
full run of 741.56 s against 12.02 s native-only; OCR-enabled indexing was
732.75 s. That is not a bulk-project baseline.

CR6 measured the actual cold index with a bounded, non-sensitive profiler
(`snapshots/construction_review_6/tools/profile_ocr.py`) before changing
production behaviour:

| Stage | Cold baseline (same harness) |
|---|---|
| Index wall time | **696.51 s** |
| Recogniser inference | **671.98 s (96.5%)** |
| Inferences | **291** |
| Rendering | 13.52 s |
| Precheck | 6.78 s |
| Cache lookup/put | 0.03 s |
| Persistence | 0.25 s |
| Engine initialisation | 4.21 s (once) |
| Warm re-index (same run, same source) | **2.88 s**, 0 inferences |

The dominant cost is per-region recogniser inference on large raster crops.
Title-block priors and body tiles dominate. Cache, rendering, precheck and
persistence are together under 5% of the cold index.

The main avoidable work was duplicate quarter-turn inference. The recogniser
already has a line-orientation classifier, and the existing
`_is_strong_content` helper is documented as sufficient evidence to stop paying
for the remaining quarter turns. CR6 found that this early exit was applied only
*after* the page-oriented pair for raster tiles, and identity regions were forced
through the full four-quarter search even when a native orientation existed.

### Problem B — evidence-to-action usefulness

CR5 recovered 2,215 OCR lines (1,297 body) and two source-grounded documentary
reference candidates on raster body pages, but produced zero additional admitted
relationships, comparisons, engineering checks or findings. The advisory
projection is correctly conservative, but an aggregate count alone is not a
review action.

The real CR5 candidates are two distinct raster pages (`A2 002`, `A2 003`) that
both print the same explicit reference (`Sjá teikn. A2 007`) to one imported
target (`A2 007`) whose printed identity is itself OCR-supported. That is
repeat-observed documentary evidence with a unique target, not a single
observation and not a missing drawing.

## 3. Scope decision

CR6 implements two bounded changes inside the existing architecture.

### 3.1 Bounded OCR rotation elision (performance)

- For a raster body tile with a full four-quarter candidate set, the page-oriented
  pair is tried first and a strong first-stage read stops the search. The
  recogniser's line classifier already reads quarter-turn text, so the opposite
  page turn is not an independent hypothesis.
- Identity consensus is required only when the region has more than one plausible
  orientation. A native title-block region already carries a supported native
  direction; forcing four turns on it added cost without an independent
  hypothesis.
- A scanned title-block prior still uses the full page-oriented pair; after the
  page's read orientation is established by a conclusive first region, a later
  prior is limited to that page-oriented pair (two turns) instead of four. The
  other-axis fallback is only needed when the scan orientation is not yet
  established.
- A sparse/line-work tile's cheap upright pass is followed by every remaining
  quarter turn; only the duplicate upright pass is removed. Removing the other
  axis was evaluated and rejected after a real Stage 3 coverage regression.
- No page, region, candidate or evidence is silently skipped. The page time
  budget and partial-coverage behaviour are unchanged. `OCR_INTEGRATION_VERSION`
  is 1.4.0 (cache identity changes because the candidate set/rotation plan is
  part of the cache parameters).

### 3.2 Repeat-observation OCR documentary qualification (action)

- New `bim_engine/ocr_documentary_qualification.py`
  (`OCR_DOCUMENTARY_QUALIFICATION_VERSION` 1.0.0) consumes the CR5 advisory
  projection. A code is qualified only when:
  - every accepted observation has an explicit reference cue and confidence
    ≥ 0.90;
  - the same normalized code is observed on at least two distinct source pages;
  - all observations agree on exactly one imported target;
  - the target is not a source page;
  - the target identity authority is native or OCR-supported (a filename-only
    identity is not corroboration);
  - the classification is a corroborated imported identity. A not-present code
    stays advisory: there is no independent evidence distinguishing an omitted
    drawing from an external document, an OCR misread or a separately delivered
    package.
- The qualification explicitly records `target_identity_authority`; an
  OCR-supported target is never labelled native.
- A new deterministic rule `R-D2` (`OcrDocumentaryReferenceConfirmation`, version
  1.0.0) turns each qualified reference into one advisory `inquiry` through the
  existing findings lifecycle. The finding carries exact source page/bbox/
  confidence evidence for every observation, the candidate target, the
  qualification basis and the OCR-tier uncertainty. It creates no reference,
  relationship, comparison and no confirmed missing-drawing finding.
- The qualification summary is additive in the review contract
  (`ocr_documentary_qualification`) and analysis coverage
  (`ocr_documentary_qualification`), and is shown in Results, both PDF reports
  and the deterministic assistant.
- `R-D2` is registered in the existing adaptive plan and selected only on pages
  with completed OCR body/documentary text; elsewhere it is explicitly
  `not_applicable`.

## 4. Authority boundaries (preserved)

1. OCR text candidate.
2. CR5 OCR documentary reference candidate (advisory, `not_admitted`).
3. CR6 qualified documentary reference (`qualified_for_reviewer_confirmation`).
4. Resolved documentary target (existing reference/reconciliation graph).
5. Qualified view relationship (existing view-reference pipeline).
6. Engineering subject relationship (A–G stage pipeline).
7. Engineering comparison (existing comparator).
8. Confirmed engineering defect.

CR6 adds only stage 3 and a reviewer action. It does not promote OCR to native,
does not create a graph relationship, does not enter a comparator, does not
create a physical-instance identity and does not turn a missing target into a
confirmed defect. A target identity supported only by OCR remains labelled OCR.

## 5. Non-goals

- No raster geometry activation. CR5's raster-geometry probe remains **DEFER**.
- No new OCR engine, model, provider, VLM, scheduler, planner or evidence store.
- No schema or migration change.
- No change to `INDEX_RULE_VERSION`, the comparator, A–G admission, native
  references, V1/V2 execution or installed data.
- No packaging, installer, release, push or tag.

## 6. Evaluation plan

- Profile the cold and warm OCR index on the 20-page mixed collection with the
  pinned runtime and the same source bytes.
- Compare recognition counts and all downstream documentary/identity/reference
  outcomes before and after.
- Run the full pipeline on the 20-page mixed collection and the 39-page
  plumbing/electrical collection.
- Prove qualification positives and refusals with production-path tests
  (single page, low confidence, implicit cue, competing target, OCR-supported
  target, not-present code, no OCR evidence).
- Verify the review contract, both PDFs, the deterministic assistant, desktop
  contracts and the regression suite.
- Mark the native Tauri/WebView2 journey NOT VERIFIED unless it is actually
  exercised.
