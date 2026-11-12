# CONSTRUCTION REVIEW-21 — CURRENT STATE AND SCOPE

Date: 2026-11-10
Status: UNRELEASED, NOT PUSHED, NOT INDEPENDENTLY REVIEWED
Source identity at start: branch `review/stage3-source-freeze-2026-10-23`,
HEAD `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`.

## 1. Source and recovery protection

The canonical repository resolves to
`C:/Users/goe/Build/Formatting/Yfirferð teikninga númera sníða` (note:
`sniða`, the authoritative leaf; the accented `sníða` sibling is the historical
stale path and was not touched).

At the start of this slice the tree already contained the accumulated
AE-2A/CR1–CR20 work: **55 tracked modifications and 149 untracked files**. This
slice preserved all of it. No reset, stash, discard, stage, commit, push, tag,
installer, release or installed-data mutation was performed. New work is
additive: one shared-parser correction, one new test file, one regenerated
Phase 5H/5I baseline (the logged mechanism for a `constants.py` change), CR21
documentation and CR21 evidence snapshots. The source bytes of the new external
corpus are stored outside Git.

Checkpoint integrity was re-verified read-only:

| Checkpoint | Verification |
|---|---|
| `cr17-source-checkpoint-20261109T2005Z` | 5 074 entries, 0 missing, 0 SHA-256 mismatch |
| `cr19-source-prechange-20261109T2330Z` | 1 871 entries; 1 849 match live source; the 22 differences are exactly the documented CR20 edits |

## 2. Existing-first capability map

The following map was built by reading the current source and the preserved CR20
runs; it is not taken from documentation alone.

| # | Area | Current owner | State |
|---|---|---|---|
| 1 | Folder/project intake | `desktop/src-tauri/src/commands.rs`, `registry.rs`, `jobs.rs` | Existing; folder picker, scan, registry, source hash |
| 2 | Source registration/revision authority | `indexing.py`, `drawing_identity.py`, `revision_scope` | Existing; native/OCR/fused origin, revision authority, source snapshots |
| 3 | Native PDF text/vector extraction | `pdf.py`, `indexing.py` | Existing; 25/25 and 44/44 native pages in this slice |
| 4 | OCR/raster | `ocr_integration.py`, `ocr_documentary_*` | Existing, feature-gated and unused on the native sets here |
| 5 | View segmentation/scales/disciplines | `drawing_views.py`, `view_segmentation.py`, `scale_convention.py` | Existing; **scale-cue prefix was the demonstrated gap** |
| 6 | Metric/imperial quantities | `engineering_quantity.py` | Existing; exact mm normalisation, imperial support |
| 7 | Measurement apparatus/geometry-first subjects | `dimension_annotations.py`, `measurement_subject.py`, `dimension_subject_binding.py` | Existing; value-free cue, A–G evidence stages |
| 8 | Structural/grid/level subjects | `grid_axes.py`, `grid_correspondence.py`, `tagged_dimensions.py` | Existing; read-only classification and correspondence |
| 9 | Drawing/printed-reference relationships | `references.py`, `reconcile.py`, `view_references.py`, `cross_drawing.py` | Existing; navigation evidence is separated from engineering identity |
| 10 | Opening/foundation/schedule intelligence | `opening_schedule.py`, `opening_property_consistency.py`, `foundation_pads.py` | Existing |
| 11 | R-J1…R-J4 and other engineering rules | `dimension_chain.py`, `foundation_pads.py`, `opening_*` | Existing; selected by the adaptive plan |
| 12 | V1/V2 comparison execution | `native_dimension_comparison.py`, `specialist_planning.py`, `orchestrator.py` | Existing; V1 executes, V2's relationship path is not reached on this evidence (see V1/V2 audit) |
| 13 | Source-qualified comparison persistence | `visual_comparisons`, `visual_findings` | Existing; current/stale state, dedupe, review |
| 14 | Coverage and CR9 issue grouping | `review_contract.py`, `bulk_review.py` | Existing; `distinct_issue_groups`, occurrence rows |
| 15 | Review events/persistence | `review_events`, review service | Existing; append-only |
| 16 | PDF reports and assistant | `report.py`, `review_assistant.py` | Existing; verified by earlier slices, not re-exported here |
| 17 | Native Windows workflow | Tauri/WebView2 source app | Exercised in this slice against isolated roots (results load; Save As not re-automated) |

## 3. Classification of the selected gap

The unfamiliar real source printed every scale as a single run:

```
SCALE: 1/4" =1'-0"
SCALE: 1-1/2" =1'-0"
```

`scale_convention.parse_scale_denominator` required the **whole** string to be a
bare label, so the cue prefix made the label unrecognisable. Every page view
therefore resolved `scale_status=unresolved`, and **no** scale-dependent
dimension could be supported even though the drawings print a valid scale and
the geometry agrees with it.

Classification: **existing but incompletely implemented / insufficient for an
unfamiliar producer** — a shared-parser gap, not a missing subsystem. The
correction is decision-order item 2/3 (a bounded, reusable extension of an
existing parser), not a new recognition pipeline.

## 4. Scope decision

Implemented the demonstrated scale correction and one required currentness remediation:

1. `bim_engine/scale_convention.py` recognises one explicit leading scale cue
   (`SCALE:`, `MÁLSTIKA:`, `MÆLIKVARÐI@A1:`, ASCII variants) before a complete
   metric/imperial label, and accepts the common hyphenated mixed inch
   (`1-1/2"`). Embedded prose ratios and non-complete labels are still refused.
2. Version discipline: `SCALE_CONVENTION_VERSION` 1.1.0,
   `VIEW_DETECTION_VERSION` 1.6.0, `DIMENSION_ANNOTATION_VERSION` 2.21.0,
   `INDEX_RULE_VERSION` 2.9.18. The Phase 5H/5I registry was regenerated through
   its logged generators.
3. A required persistence/currentness correction: a V1 native comparison that
   is re-admitted in a **new** comparison visual run (the normal consequence of
   the index-rule bump) now inserts a current row under that run instead of
   deduplicating into the superseded run. A replay inside the same run still
   deduplicates; V2/provider cross-run dedupe is unchanged. Without this, the
   contract reported 13 current comparisons (5 grid rows stale) after a
   re-index even though the pass re-admitted all 18.

Not changed: comparator, subject identity, finding admission, V1/V2 policy,
schema v18, provider path, OCR/VLM, scheduler, bridge, installer and installed
data.

## 5. Related records

- `CONSTRUCTION_REVIEW_21_V1_V2_EXECUTION_AUDIT.md`
- `CONSTRUCTION_REVIEW_21_REAL_PROJECT_SOURCE_EVALUATION.md`
- `CONSTRUCTION_REVIEW_21_ENGINEERING_OPPORTUNITY.md`
- `CONSTRUCTION_REVIEW_21_IMPLEMENTATION_AND_TESTING.md`
- `CONSTRUCTION_REVIEW_21_NATIVE_ACCEPTANCE.md`
- `CONSTRUCTION_REVIEW_21_ACCEPTANCE.md`
- `snapshots/construction_review_21/`
