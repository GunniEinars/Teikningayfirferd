# RELEASE P1 — PDF EXTRACTION CAPABILITY VERIFICATION

**Date:** 2026-11-03
**Source baseline:** `400e2c2` (RELEASE P0), tree from `9565d51`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**Engine:** current source; schema v18; `INDEX_RULE_VERSION` 2.7.4
**Corpus:** 44-sheet native reference collection (read-only, outside the repository)
**Evidence:** `snapshots/release_p1/`
**Production changes in this phase:** **none**

---

## 1. Objective and method

The phase asked where information is actually lost between the PDF and an
engineering comparison, rather than treating the historical
1,602/2,983 annotation ratio as an extraction-accuracy score.

A fresh disposable run was produced with the production bridge on the 44-sheet
native collection:

```powershell
python desktop\bridge\bim_bridge.py scan --data-dir %TEMP%\release_p1 --source <44-sheet folder>
python desktop\bridge\bim_bridge.py pipeline --data-dir %TEMP%\release_p1 --run-id <run> --step extract --offline-full-review --native-dimension-comparison
python desktop\bridge\bim_bridge.py pipeline --data-dir %TEMP%\release_p1 --run-id <run> --step index   --offline-full-review --native-dimension-comparison
python desktop\bridge\bim_bridge.py pipeline --data-dir %TEMP%\release_p1 --run-id <run> --step detect  --offline-full-review --native-dimension-comparison
python desktop\bridge\bim_bridge.py review-contract --data-dir %TEMP%\release_p1 --run-id <run>
```

All three steps completed with exit code 0. No provider, network, installed
database, installed profile, `DEMO21` data or client file was written. The
run database is disposable.

Measurements were taken independently of the persisted evidence:

- PyMuPDF was re-read over the same 44 PDFs and compared with the engine's
  persisted spans and primitives (`snapshots/release_p1/measurement.json`).
- The review contract was built from the persisted run
  (`snapshots/release_p1/contract-summary.json`).
- A read-only geometry probe searched the raw PDF paths around every stage-A
  observation.

## 2. Pipeline trace (actual production path)

| Layer | Implementation |
|---|---|
| Discovery / hashing | `discovery.py`, `controller.py`, `run_files`/`run_inputs` |
| Native text + vector extraction | `extraction.py` (`extract_page`, `_extract_vector_geometry`), stored in `text_spans` / `page_geometry` |
| OCR (when enabled) | `ocr_policy.py`, `ocr_engine.py`, `ocr_evidence.py`, `ocr_store.py`; native-first, explicit profile |
| Title block / identity | `titleblock.py`, `drawing_identity.py`, `profiles.py`, `drawing_identities`, `titleblock_fields` |
| View and scale evidence | `drawing_views.py`, `dimension_annotations.py` (`_read_scales`, `_scale_error`) |
| Dimension reconstruction | `dimension_annotations.py` (`detect_dimension_annotations`, `_candidate_lines`, `_termination`) |
| Subject / property association | `dimension_annotations.py` (`_mark_association`, `_member_profile_association`, `_view_heading_association`) |
| Comparison | `native_dimension_comparison.py`, `skill_dimension.compare_dimension_pairs` |
| Coverage / refusal truth | `analysis_coverage.py`, `review_contract.py`, `report_pdf.py` |

Coordinates remain in the stored unrotated CropBox frame; displayed orientation
is interpreted through `PageCoordinateFrame`. No new extraction framework was
introduced.

## 3. A–F layer separation (44-sheet run)

| Layer | Measured result |
|---|---|
| **A. Present on the page** | 152,963 native text characters, 13,987 text lines, 234,837 raw vector path objects, 1 embedded image, 4 rotated pages |
| **B. Native extraction** | 138,976 persisted span characters in 14,241 spans / 13,987 lines / 7,807 blocks; 130,813 dimension-relevant vector primitives; 0 pages with no native text; 44/44 identities |
| **C. OCR** | Native-only run: 4 OCR-recommended pages, 0 OCR pages run, 0 OCR texts admitted. Preserved WP6A evidence: image-only 5 pages → 2,799 OCR lines / 65 regions / 74 annotation rows, 0 geometry-corroborated, 0 admitted; mixed 3 pages → 0 admitted |
| **D. Recognised annotation** | 2,983 rows: 2,766 `linear_dimension` + 217 `unclassified_numeric_annotation` |
| **E. Geometric/property support** | 1,602 `supported`, 997 `ambiguous`, 217 `observed`, 162 `refused`, 5 `partial`. 55 observations carry an engineering subject identity (6 distinct type-level identities); 267 supported rows carry a property name |
| **F. Comparison eligible** | 13 current equal type-level comparisons; 1 deterministic inquiry finding; 0 different-value comparisons |

**Text completeness is proven, not asserted.** The extracted span characters
plus one line terminator per line equal the raw PyMuPDF text length exactly:
`138,976 + 13,987 = 152,963`. All four rotated pages, every text block and every
span were persisted. Replacement characters, control characters and adjacent
numeric-span fragmentation are all **0**.

The vector difference (234,837 raw path objects vs 130,813 persisted primitives)
is not loss: `_extract_vector_geometry` deliberately persists a bounded,
dimension-relevant subset (dashed strokes, axis-aligned solid strokes, extension
ticks and path provenance) and drops hatches, fills, decorative curves and
zero-width hair artifacts. Raw path objects and persisted primitives are
different units.

## 4. Failure taxonomy with measured counts

| Category | Count | Assessment |
|---|---:|---|
| Native text not extracted | **0** | No page lost native text |
| Wrong character encoding | **0** | 0 replacement/control characters; no mojibake sequence in persisted spans |
| Fragmented text | **0** | 0 adjacent numeric-span fragments |
| Incorrect text ordering | not established | No labelled ordering reference; spans keep block/line/span order and direction |
| OCR failure | 0 software failures | OCR simply not enabled in this native run; preserved image-only evidence shows recognised text but no raster geometry |
| Missing geometry | 217 stage-A observations | "No plausible dimension line with termination geometry"; these are numeric values, all plain integers |
| Incorrect location or transform | **0 observed** | Stored-frame reconciliation and 4/4 rotated pages matched raw text counts |
| Title-block identification failure | **0** | 44/44 printed identifiers, disciplines and titles; 40/44 revision/date fields |
| Dimension parsing failure | 1,164 conservative non-admissions | 997 ambiguous + 162 refused + 5 partial; these are scale/termination ambiguity, not text loss |
| Incorrect subject association | **0 demonstrated** | 55 admitted type-level subjects; CORE-Q2/Q3 rules refuse competing marks |
| Unsupported annotation form | 217 `unclassified_numeric_annotation` | Deliberate: no linear line/termination evidence |
| Correct extraction, conservative refusal | **1,547** | Supported rows without an engineering subject; 1,335 have no property evidence at all |

Downstream interpretation, not extraction, dominates the funnel:

- 1,602 supported readings → 55 subject observations → 13 comparisons.
- 1,335 supported readings have property status `none`; 264 are
  `geometric_extent_only`; 3 are `ambiguous_geometry`.
- Ambiguity categories: 553 scale/termination-centred, 234 conflicting or
  co-equal scale, 106+65 no view-local scale, 45 closed-footprint-side,
  77 other printed declarations.
- Refusal categories: 106 no view-local scale, 54 scale conflict, 2 other.
- The earliest bottleneck remains **closed-footprint subject geometry** and
  **target-view subject evidence**, consistent with CORE-Q8/Q9.

## 5. Geometry probe on the 217 stage-A observations

For every `observed` number the raw PDF paths were searched within a 260 pt
window for an axis-aligned stroke matching the printed orientation:

- 81 had no aligned line in the window;
- 130 had a nearby solid aligned stroke;
- 67 had a nearby zero-width (hairline) aligned stroke.

The same probe on 200 supported readings found nearby hair strokes in 121 and
solid strokes in 165. Mere proximity is therefore **not** evidence of a missed
dimension line: supported and unsupported readings have similar surroundings,
and the supported case additionally has a termination/scale-corroborated line.
Persisting more hairline strokes would add many text-box and table-rule
artifacts and could only be justified by a labelled reference and adversarial
false-positive tests. That is a separate, non-bounded decision.

## 6. Bounded implementation decision

**No production change is made in Phase 1.**

- Native text extraction is complete on this corpus (exact character
  reconciliation, zero encoding/fragmentation defects).
- Vector geometry is a deliberate, documented subset; broadening it is an
  architectural change with real false-admission risk.
- The 217 stage-A values are correctly retained for audit and correctly refused
  comparison admission.
- The remaining loss is subject association and scale/termination evidence.
  Relaxing any of those guards to raise counts would violate the release
  constraints and prior accepted slices.

Recorded for a separate decision, not implemented:

1. A labelled reference corpus for precision/recall of stage-A→supported.
2. Raster dimension-line/termination detection with independent scale evidence
   (WP6A conclusion, not bounded).
3. Subject binding for common closed-footprint geometries.

## 7. Native verification

- The production bridge performed scan → extract → index → detect on the real
  collection; the review contract was built from the persisted run.
- Contract: version **1.32.1**, coverage version **1.6.0**, status
  `partially_analyzed` (native-only: 4 OCR-recommended pages unread), 44/44
  pages evaluated, extraction 44/44, indexing 44/44, reference extraction 744
  references (165 resolved_self, 579 resolved_unique), 13 comparisons,
  1 inquiry finding.
- The Results-facing contract therefore receives the same extraction that the
  engine measured; no separate lossy adapter exists.
- The Tauri/WebView2 Results UI and the installed application were **not**
  re-exercised in this phase. Phase 3 (installer) exercises the installed UI
  end to end; that is the authoritative UI evidence.

## 8. Limitations

- The 217/997/162 classifications are counts, not precision/recall; no
  trustworthy labelled row-level reference exists.
- OCR was not enabled on the native collection in this fresh run. OCR layer C is
  taken from preserved WP6A evidence and was not re-inferred.
- One embedded image and four OCR-recommended pages remain unread in a
  native-only profile; coverage truthfully reports this.
- The 44-sheet collection is a real Verkis reference set and remains outside the
  repository; evidence here is aggregate and sanitized.

## 9. Decision

**PHASE 1 COMPLETE — EXTRACTION VERIFIED, NO BOUNDED DEFECT FOUND.**

No production code was changed, so there is no before/after extraction delta to
claim. The measured evidence supports the existing conservative pipeline:
native text and geometry are captured faithfully, and the counts that look like
"missing extraction" are downstream, deliberate admission decisions that must
not be relaxed for a release.
