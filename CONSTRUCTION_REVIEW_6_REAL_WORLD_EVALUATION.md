# CONSTRUCTION REVIEW-6 — Real-world evaluation

**Status:** measured on real collections in the canonical repository using the
pinned `.venv-ocr` runtime. Non-blind: the 20-page case is the known CR5
development collection; the 39-page case is a separate non-structural
native-text collection. No method tuning was performed on the 35-page held-out
family. Sanitized evidence: `snapshots/construction_review_6/`.

## 1. Test environment

- Interpreter: the repository's pinned `.venv-ocr` (RapidOCR 3.10.0 / ONNX
  Runtime CPU) — the same runtime required by the OCR tests.
- Engine data: isolated temporary roots; no installed data
  (`%LOCALAPPDATA%\Teikningayfirferd`) was read or written.
- Source PDFs: the real drawing PDFs were read only. No PDF was modified.
- Profiling tool: `snapshots/construction_review_6/tools/profile_ocr.py`. It
  wraps existing production functions to accumulate wall-clock timings and
  writes an aggregate JSON. It does not change production behaviour and does
  not emit drawing text or filenames.

The earlier CR5 report of six OCR/real-model test files exiting with code 5 was a
wrong-interpreter/optional-dependency issue, not an assertion failure. CR6 ran
the OCR-relevant suites with `.venv-ocr`; the native-only suite can use the
default interpreter.

## 2. Collections

| Collection | Pages | Classification | OCR required | Discipline mix |
|---|---|---|---|---|
| `case-USK24030047` | 20 | mixed: 10 native geometry + 10 raster | 15 pages | structural steel + plumbing |
| `case-USK23020107` | 39 | 39 native text | 0 pages | plumbing + electrical |

The 20-page case is the same mixed development collection used by CR5. The
39-page case is a materially different non-structural collection with native
text and no OCR requirement.

## 3. Performance profile (Problem A)

All figures are the same-source cold index on the 20-page collection, same
runtime, same machine, isolated root.

| Stage | Baseline | Optimized | Change |
|---|---|---|---|
| Index wall time | **696.51 s** | **518.43 s** | **−178.08 s (−25.6%)** |
| Recogniser inference | 671.98 s | 492.86 s | −179.12 s (−26.7%) |
| Inferences | 291 | 201 | −90 (−30.9%) |
| Rendering | 13.52 s | 13.73 s | +0.22 s |
| Precheck | 6.78 s | 7.00 s | +0.22 s |
| Persistence (`save_result`) | 0.25 s | 0.36 s | +0.11 s |
| Engine initialisation | 4.21 s | 0.65 s | (one initialisation) |
| Warm re-index | 2.88 s | 3.77 s | 0 inferences, cache hits |

The cold index reduction is **25.6%** against the same-harness baseline. Against
CR5's published 732.75 s OCR-index figure it is **29.2%**. The 50% ambition was
not reached; the remaining cost is dominated by recogniser inference itself
(title-block priors and raster body tiles), not by avoidable orchestration.

Where the remaining time goes (optimized cold run):

| Role / rotation | Calls | Seconds |
|---|---|---|
| Body, 90° | 59 | 180.73 |
| Body, 0° | 17 | 30.85 |
| Body, 270° | 15 | 28.85 |
| Body, 180° | 12 | 20.80 |
| Title block, 90° | 30 | 70.40 |
| Title block, 270° | 30 | 69.63 |
| Title block, 0° | 14 | 31.83 |
| Title block, 180° | 14 | 31.95 |
| Deskew variants | 10 | 27.83 |

Body tiles account for ~280 s and title-block priors ~213 s. Rendering,
precheck, cache and persistence together are under 5% of the cold index.

### Why the 50% target was not reached safely

The safe rotation elision is exhausted. Each remaining inference is a real
detection + recognition call on a large raster crop. Further reduction requires
one of:

1. reconstructing the title-block identity from the body-tile OCR that already
   covers the same pixels, eliminating the two 4-million-pixel priors; or
2. a different execution path that shares detection across rotations or batches
   recognition across crops.

Both are larger architectural changes than this slice authorizes. Neither was
attempted. The page time budget, partial coverage and fallback candidates remain
intact, and no difficult page or candidate was suppressed to obtain the measured
number.

## 4. Recognition-quality preservation

Same-source before/after counts:

| Item | Baseline | Optimized |
|---|---|---|
| OCR lines | 2,215 | 2,213 |
| Body lines | 1,296 | 1,295 |
| Title-block lines | 918 | 918 |
| Printed identities | 19 | 19 |
| OCR-supported identities | 9 | 9 |
| Native references | 15 | 15 |
| Body references | 10 | 10 |
| Callout references | 5 | 5 |
| OCR documentary candidates | 2 | 2 |
| Views | 40 | 40 |
| Dimension annotations | 460 | 463 |
| Comparisons | 0 | 0 |

The the two lost OCR lines are one body and one other short/noise token; all title-block lines, all 19
printed identities, all 15 native references and both documentary candidates are
preserved. No engineering evidence was lost, and three additional dimension
annotations were produced. The result is **no material recognition loss**.

## 5. Documentary evidence-to-action (Problem B)

### 5.1 What the real OCR evidence contains

The 20-page cold run persisted 2,213 OCR lines (1,295 body and 918 title block) on 15 OCR-required pages. The CR5 projection found **2** body documentary
candidates. Both are the same normalized code (`A2 007`, printed as
`A2 007`), with an explicit cue (`Sjá teikn.`) and confidence 0.9924 and 0.9987,
on two distinct raster pages (`A2 003` and `A2 002`). The target `A2 007` is one
imported page, and its printed identity is OCR-supported (not native).

### 5.2 What CR6 qualifies

The qualification admitted **1** repeat-observed documentary reference:

- 2 explicit observations on 2 distinct source pages;
- 1 unique imported target;
- target identity authority `ocr`;
- classification `corroborated_imported_identity_ocr`;
- admission `qualified_for_reviewer_confirmation`;
- no reference, relationship, comparison or missing-drawing claim.

This is a genuine source-grounded documentary coordination fact: two plumbing
sheets reference one imported target sheet. It is not an engineering comparison
and not a defect.

### 5.3 What the reviewer receives

The full pipeline (extract → index → reconcile → detect → contract) produced
**2 current findings** on the 20-page run:

1. the existing `R-D1` inquiry for the genuinely unresolved `B2011` reference;
2. the new `R-D2` inquiry for the qualified `A2 007` reference.

The `R-D2` finding carries:

- two source evidence entries with exact page, bbox, printed code and confidence;
- one target identity entry for `A2 007`;
- OCR-tier uncertainty text;
- a reviewer action to open the pages and confirm the printed reference;
- category `ocr_documentary_coordination`, severity `inquiry`.

The review contract labels both source locations `status="approximate"`, reason
"bbox recorded from an OCR observation, not a native PDF text layer",
`evidence_origin="ocr"` and `native_span_verified=false`.

## 6. 39-page non-structural collection

Native-only full pipeline:

- 39 pages, 15 native printed identities, 3,313 text spans.
- 44 cue-gated body references across the plumbing/electrical set.
- 4 `R-D1` inquiries: `P0000`, `P0001`, `P2013`, `R0000`.
- `R-D2` is explicitly `not_applicable`: the collection has no OCR body text and
  does not need OCR. This is the evidence-driven method decision, not a silent
  skip.
- Native index wall time 3.25 s; no provider requests.

This collection demonstrates native text reuse, multi-discipline body-reference
recovery and the correct refusal to manufacture OCR documentary evidence where
none exists.

## 7. False positives, refusals and ambiguity

The qualification boundary was exercised through production-path tests:

| Case | Result |
|---|---|
| Two pages, explicit cue, confidence ≥ 0.90, unique target | qualified |
| One page only | refused (`single_page_observation`) |
| Confidence 0.85 | refused (`confidence_below_qualification_floor`) |
| Implicit/tolerant cue | refused (`implicit_or_tolerant_cue`) |
| Not-present code | refused (`not_present_target_not_qualified`) — never a missing drawing |
| Two competing targets | refused (`ambiguous_or_competing_target`) |
| OCR-supported target | qualified but labelled `ocr`, never native |
| No OCR evidence | `not_applicable`, no finding |
| Self reference | refused |

The real 20-page run produced exactly the one qualified reference and no false
missing-drawing finding. The new rule does not alter the existing `R-D1`
behaviour: the 39-page collection still produces the same four `R-D1` inquiries,
and the 20-page collection still produces the one `B2011` inquiry.

## 8. Runtime, cache and failure behaviour

- **Warm cache:** re-indexing the same run and source took 3.77 s with 0
  inferences; 94 regions were served from cache. Cache correctness is tied to the
  same page uids, source hash, engine/model identity and OCR integration version.
- **Cold-cache separation:** the profile separates engine initialisation (once)
  from per-region inference; initialisation is 0.65 s of the optimized run.
- **Partial processing:** the existing page time budget and per-region failure
  paths are unchanged. `tests/test_ocr_integration.py` covers the budget leaving
  work pending and reporting partial coverage.
- **Resume:** the existing controller/detection resume tests still pass; CR6 adds
  no scheduler or ledger.
- **Cache invalidation:** the OCR integration version changed (1.4.0), so an
  upgraded re-index invalidates the affected OCR cache entries and recomputes
  them. Existing persisted runs remain valid evidence; a new analysis applies the
  optimized plan.

## 9. What remains unproven

- The 50% cold-index target was not reached; the measured reduction is 25.6%
  (same harness) / 29.2% (against CR5's published figure). The remaining
  bottleneck is per-region inference on large raster crops.
- The native Tauri/WebView2 GUI was not exercised for this slice. Results/PDF/
  assistant were verified through the production contract, report builders and
  assistant API, not through the installed GUI.
- The 35-page held-out family was not used. Method freezing and independence are
  preserved by not tuning against it.
- Documentation-only OCR candidates (not-present codes) are not qualified; that
  decision is deliberate and is the main remaining documentary limitation.
- No raster geometry is admitted; CR5's DEFER decision stands.
