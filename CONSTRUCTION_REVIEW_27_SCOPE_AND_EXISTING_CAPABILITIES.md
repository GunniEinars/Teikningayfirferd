# CONSTRUCTION REVIEW-27 — Scope and existing capabilities

Date: 2026-11-10
Status: implemented in source; uncommitted, unreleased, not independently reviewed.

## Repository and checkpoint integrity (PROVEN)

- Canonical root: `C:/Users/goe/Build/Formatting/Yfirferð teikninga númera sniða`.
- Branch: `review/stage3-source-freeze-2026-10-23`.
- HEAD: `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`.
- Working tree: the accumulated AE-2A/CR1–CR26 source was preserved; CR27 adds
  six source/test files and edits six existing modules. Nothing was reset,
  stashed, staged, committed, pushed, tagged, packaged, installed or released.
- CR25 final checkpoint
  `C:\Users\goe\Build\_archive\teikningayfirferd\cr25-source-postchange-final-20261110T142153Z`
  was re-verified read-only against `_checkpoint-manifest.json`: **2,494 entries,
  0 missing, 0 SHA-256 mismatches**. No earlier checkpoint was modified.
- The canonical source was not moved and the historical accented sibling folders
  were not removed.

## CR26 baseline verification (PROVEN FROM SOURCE)

Actual current constants:

| Constant | Value |
|---|---|
| `COVERAGE_VERSION` | **1.22.0** (CR27 bump; was 1.21.0) |
| `CONTRACT_VERSION` | **1.57.0** (CR27 bump; was 1.56.1) |
| `REPORT_VERSION` | 1.5.31 |
| `INDEX_RULE_VERSION` | 2.9.18 (unchanged by CR27) |
| `RULE_SET_VERSION` | 3.11.0 |
| Schema | v18 |
| `RASTER_APPARATUS_VERSION` | **1.0.0** (new) |

CR26's reported values (`1.21.0`, `1.56.1`, `1.5.31`, `2.9.18`, `3.11.0`, v18)
were correct for its baseline. CR27 changes only the coverage/contract payload
and adds an advisory evidence class; it does not change the rule set, index rule,
schema, comparator or report renderer.

## Capability classification

| Capability | Classification |
|---|---|
| Native text/vector extraction and dimension annotation | Existing and working |
| Metric and imperial engineering quantity parsing | Existing and working |
| Native geometry-first line selection and A–G subject stages | Existing and working |
| R-J1–R-J4, V1/V2 native and cross-drawing comparisons | Existing and working |
| OCR text recovery and documentary evidence | Existing and working |
| OCR-required page coverage truth (CR26) | Existing and working |
| Raster dimension *apparatus* detection in a normal run | **Genuinely missing** (CR26 was a read-only experiment) |
| Raster apparatus evidence in the annotation/coverage layer | **Implemented by CR27 as advisory evidence** |
| Raster engineering subject and completed comparison | **Not established** (no value-independent subject on the genuine scans) |
| OCR runtime isolation of a single malformed page | Existing page budget/cancel; a single-region native stall remains a documented limitation |

## Dataflow reused (no parallel pipeline)

```
OCR-required page
  → render_region (existing verified source snapshot)
  → bounded band around each admitted numeric OCR text
  → segment_proposals (NEW: tick/extension segmentation)
  → value-blind text↔segment association
  → attach_raster_apparatus (NEW: evidence_json only)
  → existing dimension_annotations store
  → existing coverage/report/assistant projections
```

The raster pass never writes a comparison, finding, subject or a second evidence
store. It does not set `dimension_line`, `boundaries` or `span_pt` on the
annotation and does not change `status` from `observed`.

## Scope limits

- No new dependency: OpenCV and NumPy were already in the OCR qualification
  environment; no SciPy/scikit-image/pdfplumber was added.
- No schema migration, no second scheduler, no provider/OCR-model change, no
  installer/build, no MAIN/PILOT/USB or installed-data change.
- Existing indexed OCR runs do not silently acquire the new evidence: a new
  analysis is required. `INDEX_RULE_VERSION` is intentionally unchanged.
