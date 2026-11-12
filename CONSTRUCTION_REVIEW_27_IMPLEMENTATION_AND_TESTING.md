# CONSTRUCTION REVIEW-27 — Implementation, versions and testing

Date: 2026-11-10
Status: implemented in source; uncommitted, unreleased, not independently reviewed.

## Exact production changes

### New module

`bim_review_engine/bim_engine/raster_dimensions.py`
(`RASTER_APPARATUS_VERSION` = `1.0.0`, method `segment_ticks_v1`)

- `segment_proposals(image, dpi, mask_bbox_pt=None)` — vectorised Otsu →
  horizontal/vertical morphology → tick/extension crossing mask → consecutive
  tick intervals. A dimension line is segmented at real perpendicular
  crossings. No printed value is used.
- Text-on-line handling: only when the printed text overlaps a candidate line,
  the known text bbox is masked from the line and crossing sources and the line
  is closed across the gap. The glyph edges are therefore not counted as
  terminations, and a text above its line is not altered.
- `detect_page_raster_apparatus(...)` — seeds from admitted numeric OCR
  observations (role, confidence, parseable length), renders a bounded band via
  the existing verified source snapshot, associates the text bbox to one
  segment by projection, records ambiguous/no-apparatus outcomes, refuses
  rotated pages, bounds seeds/DPI/pixels, and never raises.
- `attach_raster_apparatus(...)` — adds
  `evidence_json["raster_apparatus"]` to OCR-only `observed` annotations with no
  native geometry. It records line, boundaries, span, gap, ticks, render hash,
  clip, DPI, scale checks and status. It requires exactly one applicable
  declared scale within the existing 2% tolerance for
  `corroborated_advisory`; no scale, competing segments, or a value mismatch are
  explicit withheld/ambiguous outcomes.
- Never changes `status`, `dimension_line`, `boundaries`, `span_pt`,
  `comparison_eligible`, subject/property fields, comparisons or findings.

### Integration

| File | Change |
|---|---|
| `contracts/config` (`config.py`) | `raster_apparatus_enabled=False`, `raster_apparatus_dpi=200`, `raster_apparatus_max_candidates=12`, `raster_apparatus_max_roi_pixels=6_000_000` |
| `ocr_integration.py` | `PageOcrOutcome.raster_apparatus`/`raster_apparatus_summary`; bounded optional pass while the verified source snapshot is open; source-change discards the candidates; summary is exposed |
| `indexing.py` | after OCR provenance enrichment, attach advisory evidence; counts `raster_apparatus_candidates/corroborated/withheld/ambiguous` |
| `analysis_coverage.py` | additive counters `annotations_raster_apparatus_corroborated/withheld/ambiguous`; `COVERAGE_VERSION` 1.22.0 |
| `review_contract.py` | `CONTRACT_VERSION` 1.57.0 (coverage payload is contract-visible) |
| `offline_review.py` | `apply_full_review_config` enables the pass (OCR full review only) |
| `cli.py` | the explicit `--offline-ocr` source profile enables it |

No schema change, no `INDEX_RULE_VERSION` change, no `RULE_SET_VERSION` change,
no comparator/provider/OCR-model/scheduler/installer change.

## Why no `INDEX_RULE_VERSION` bump

The pass is additive and only runs when OCR runs. Existing indexed runs keep
their persisted evidence and are not silently reinterpreted; a new analysis is
required to record the new advisory rows. This follows CR26's coverage-truth
precedent. The raster block carries its own `RASTER_APPARATUS_VERSION`.

## Tests added

`bim_review_engine/tests/test_construction_review_27_raster_apparatus.py`
(12 tests):

1. recovers a tick-bounded segment;
2. bridges text printed on the line without counting glyph edges as ticks;
3. a missing termination is not promoted;
4. a corroborated candidate is advisory only and changes no status/geometry;
5. a changed printed value does not redirect geometry;
6. no scale authority → withheld but geometry preserved;
7. competing segments → ambiguous, status unchanged;
8. native annotation untouched;
9. native-geometry annotation untouched;
10. multiple admissible scales → withheld (`ambiguous_scale`);
11. disabled pass is a no-op;
12. rotated page is refused.

## Existing tests updated

Only exact version assertions:

- `tests/test_core_q7_comparison_relationship_truth.py` — `CONTRACT_VERSION`
  1.56.1 → 1.57.0.
- `tests/test_stage4b_p1_provenance.py` — `CONTRACT_VERSION` 1.56.1 → 1.57.0.

No behavioural assertion was weakened.

## Verification run (current source)

| Suite | Result |
|---|---|
| CR27 raster tests | 12 passed |
| Focused batch (CR26 coverage, dimension annotations/interpretation, duplicate dimension, OCR integration/policy/storage, spatial, tagged chains, Stage 4B2) | **129 passed** |
| Offline Core 1 / 1R-D/E/F/G / Core 2 accountability / full-review | **51 passed** |
| OCR fusion/qualification/remediation | **40 passed, 1 skipped** |
| `test_ocr_engine.py` | **24 passed in 9.48 s**, clean exit |
| Core Q7 + Stage 4B-P1 version tests | 26 passed |
| Rust | **179 unit + 3 integration passed, 1 ignored** |
| Frontend typecheck | passed |
| Frontend layout / analysis / analysis-copy / assistant-context | **146/146**, all contracts passed |
| Packaging guards | release_publish, qualification, toolchain passed; `workspace_paths` has the known environment-only third-sibling assertion |
| Complete isolated Python suite (final frozen tree) | **285 files / 3,381 passed / 10 skipped / 16 failed / 0 errors / 0 crashed / 0 timed out** (2,229.1 s). The 16 failures are exactly the documented baselines: socket audit (1), real-OCR stage3 identity (12), Verkís OCR identity (2), Stage 4B2R coverage expectation (1). No new failure. Evidence: `snapshots/construction_review_27/suite/suite-isolated-final.json` |

## Real-data performance

- HABS sheet 3 (7,200 × 4,800, 200 dpi), 12 seeds, render + detection:
  **2.09 s** idle and **3.30 s** under concurrent full-suite load
  (≈0.17–0.26 s/seed including band render).
- Full-page vectorised segmentation alone: **0.885 s**.
- OCR on the same class of raster page remains the dominant cost
  (CR26/CR6: 113–173 s/page; CR5 mixed 732.75 s reduced to 518.43 s by CR6).
- Peak working set of the 12-seed HABS probe (Python + OpenCV + NumPy +
  renderer): **162.3 MiB** (`snapshots/construction_review_27/data/peak_memory.json`).
  The pass is additionally bounded by `raster_apparatus_max_roi_pixels` (6 M px)
  and at most 12 seeds.

## Known limitations

- Text printed directly on the dimension line with an adjacent long label can
  still be a safe refusal (WCU `10'-6"`); the bounded mask covers the seed text,
  not an arbitrary neighbouring label.
- Dense structural plans can produce many candidate lines; the pass still
  requires an unambiguous text projection and numerical corroboration, so the
  expected failure mode is refusal, not a wrong admission.
- The raster pass produces advisory evidence only. No raster engineering subject
  or completed engineering check is established by this slice.

