# CONSTRUCTION REVIEW-28 — Scope, baseline and source integrity

Date: 2026-11-10
Status: implementation slice; unreleased, uncommitted, not independently reviewed.
No installer, installation, release, tag, push, provider call or installed-data change.

## Objective

Establish the first defensible **raster-origin engineering check** through the
existing review engine, and decide whether OCR/runtime reliability permits a
Powerful Engineering BETA. The slice reuses R-J1 (consecutive dimension chain)
rather than inventing a new rule or detection subsystem.

## Source state

- Canonical repository root: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.
- Working tree is the accumulated CR1–CR27 source (dirty by design); HEAD is
  `dab60c9` on `review/stage3-source-freeze-2026-10-23`.
- CR28 changes are source + tests + canonical Markdown + evidence under
  `snapshots/construction_review_28/`.
- No checkpoint, stash, reset, commit, push, tag, installer or installed data was
  created or modified.

## Existing raster capability classification (before CR28)

| Capability | Classification | Evidence |
|---|---|---|
| Raster dimension-apparatus detector (`segment_ticks_v1`) | Implemented, connected to the offline OCR indexing path, advisory only | CR27; 12/12 HABS spans; `evidence_json["raster_apparatus"]` |
| Raster apparatus → comparison eligibility | Insufficient evidence authority | CR27 deliberately keeps `status=observed`, `comparison_eligible=false`, no subject/comparison |
| Raster engineering subject / chain identity | Genuinely missing | CR27: 0 subjects, 0 comparisons |
| Native R-J1 dimension chain | Implemented and verified | CR7/CR8; real 116-sheet and 17184 runs |
| OCR page budget / cancellation / partial coverage | Implemented, bounded | WP8-R; CR27 reliability baseline |
| Hard per-region ONNX wall-clock timeout | Genuinely missing (residual limitation) | CR27; unchanged by CR28 |
| Raster-only UI/PDF/assistant presentation | Implemented for advisory apparatus counts; no raster chain distinction | CR27 |

## Selected rule and required evidence

R-J1 was selected because it needs no closed footprint or element subject; its
identity is the grounded dimension chain itself.

Required by the existing rule:

- native PDF-vector reading with `status=supported`, `annotation_kind=linear_dimension`;
- explicit view scale, millimetre unit, real dimension line and two terminations;
- boundary/span consistency and a parallel overall dimension sharing endpoints;
- chain membership established without using the printed values.

CR28 adds a **narrow, read-side raster authority** only when the CR27 apparatus is
corroborated, the text was associated by projection (value-independent), exactly
one declared scale agrees with the span, the view scale is explicit and resolved,
and the printed unit is an established millimetre measurement. Native readings
and raster readings are never mixed in one chain.

## Baseline honesty

CR27's 12/12 HABS result is a narrow apparatus benchmark. It does **not**
establish that a genuine archival scan carries an R-J1 chain (segments plus a
parallel overall) or a value-independent subject. CR28's positive raster check is
proven on a controlled image-only derivative of a native production-shaped sheet;
the genuine archival chain case remains unproven and is recorded as a limitation.
