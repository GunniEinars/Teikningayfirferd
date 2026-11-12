# CONSTRUCTION REVIEW-15 — Baseline Evaluation

Date: 2026-11-09
Target: `wcu_upper_campus_event_center` (49-page, 7-discipline real bid set).
Entry point: the genuine full-review path used by the benchmark harness
(`scan -> extract -> index -> detect` with the accepted V1 native comparison
enabled). This is **not** a detect-only shortcut and **not** an in-memory mock.
OCR/VLM/provider were off (native-only baseline).

Source-of-truth: `corpus/analysis/native/summary/wcu_upper_campus.json` (before)
and `corpus/analysis/native-cr15/summary/wcu_upper_campus.json` (after).
Sanitized record: `reports/baseline-wcu-cr15.json`.

## 1. Representation verification (measured, not assumed)

| property | value |
|----------|-------|
| pages extracted / indexed | 49 / 49 |
| pages with native text (>20 chars) | 49 |
| pages with native vector (>5 drawings) | 49 |
| pages with raster images | 49 |
| page size | 3024 x 2160 pt (42 x 30 in) |
| producer / creator | Bluebeam PDF Library 21 / Bluebeam Revu x64 |

The whole set is **native** (text + vector), with raster images also present. No
OCR was required to read it.

## 2. Identity and structure (before the CR15 change)

| metric | value |
|--------|-------|
| drawing identities | 49 total: 44 `titleblock`, 5 `none` |
| title-block drawing-number fields | 45 fields / 37 distinct values |
| project fields | 30 |
| discipline classification | **blank for all 49** |
| reference candidates | 141 |
| relationship edges | 72 (`drawing_mentions_drawing` 19, `drawing_references_drawing` 1, self 2, `identity_of_page` 49, `marker_belongs_to_drawing` 1) |
| findings | 3 (R-D1 missing/unresolved target inquiry; R-E1 + R-E2 duplicate-identifier warnings) |

The 3 findings are **documentary**, not engineering defects.

## 3. The gating engineering result (before)

| metric | before CR15 |
|--------|-------------|
| views | 49, **all page-scope, all `scale_status = unresolved`** |
| dimension annotations | 288 (96 linear_dimension, 192 unclassified numeric), all `ambiguous`/`observed`/`refused` |
| comparison-eligible annotations | 0 |
| S-mark tagged chains | 0 |
| visual comparisons | 0 |
| engineering status | `not_evaluated` for all 49 |
| engineering gap reason | `no_comparable_subjects` |

**Diagnosis.** The engine's scale recogniser accepted only the metric ratio
`1:N`. Every sheet in this real US set prints imperial architectural scales
(`1/8" = 1'-0"`, `1/4" = 1'-0"`, `3/4" = 1'-0"`, `1" = 30'-0"`, …). With no scale
authority, no view can validate a measured span, so no engineering evidence can
form. This is the earliest incorrect assumption in the chain
`text → scale → measurement → subject → comparison`.

## 4. The bounded prerequisite change (after)

The shared `scale_convention` parser now also recognises imperial architectural
scales and converts them to the same unitless denominator. Measured on the same
49-page set through the same full-review path:

| metric | before | after |
|--------|--------|-------|
| views | 49 | 138 |
| views with **explicit** scale | 0 | **124** |
| views ambiguous | 0 | 2 |
| views unresolved | 49 | 12 |
| dimension annotations | 288 | 288 (unchanged) |
| comparison-eligible | 0 | 0 |
| S-mark chains | 0 | 0 |
| visual comparisons | 0 | 0 |
| findings | 3 | 3 (unchanged) |
| engineering status | not_evaluated x49 | not_evaluated x49 |
| index wall time (49 pages) | 33.37 s | 53.89 s |

## 5. Honest interpretation

`PROVEN FROM SOURCE` and `VERIFIED AT RUNTIME`:

- The scale prerequisite is real and effective: **124 of 138 views on a genuine
  imperial multidiscipline set now carry explicit scale authority where 0 did
  before**, and the result is truthful (explicit/ambiguous/unresolved are
  distinguished, not forced).
- The change **fails closed** on this set: it creates **0 false comparisons and 0
  false findings**. Annotations and the 3 documentary findings are unchanged.

`PARTIAL` / remaining blockers (the reason no new engineering *check* is admitted):

1. **No value-independent engineering subject.** The US sheets do not present the
   S-mark tagged chains and closed-footprint printed marks that the comparator
   consumes for a native tagged chain. The engine continues to report
   `engineering_gap_reason = no_comparable_subjects`. Scale alone cannot invent a
   subject identity.
2. **Imperial linear units are not the engine's millimetre convention.** An
   imperial `5'-6"` is not parsed as a bare millimetre value, so it is never
   admitted on a false unit basis (this is asserted in
   `tests/test_scale_convention.py`). Supporting imperial linear dimension units
   is a distinct future unit-authority slice, not a scale slice.
3. **Discipline classification is blank** on this US-convention set; the
   discipline classifier is tuned to the Icelandic reference vocabulary. This is a
   separate, independently actionable gap and was not changed here.

## 6. Distinguishing failure modes (required)

- **Extraction failure:** none — 49/49 extracted and indexed natively.
- **Method non-applicability:** the largest source of "no result" — the comparator
  has no admitted subject/property pair on these sheets.
- **Missing evidence:** scale was the first missing piece (now supplied); printed
  imperial linear units and a matching subject model remain missing.
- **Uncertainty:** reflected as `ambiguous` (2 views) and observed/refused
  annotations, not silently resolved.
- **Real detected inconsistency:** none in this slice; the 3 findings are
  documentary references, not engineering contradictions.

A drawing with no implemented eligible check is **not** engineering-verified; this
set is reported as covered at the documentary level and **not** engineering-verified.
