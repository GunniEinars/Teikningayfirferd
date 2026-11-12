# CONSTRUCTION REVIEW-17 — TECHNOLOGY EVALUATION

Date: 2026-11-09

## 1. What the source evidence showed

1. PyMuPDF native vectors are available and preserved per page (`page_geometry`,
   zlib JSON primitives: `k`, `x0/x1/y0/y1`, `style`, `w`, `path`, `seqno`).
2. A dimension annotation already persists its line, two boundary coordinates,
   termination segments (ticks/extension strokes with path ids), view key and
   calibrated scale.
3. For the 194 no-footprint supported WCU dimensions, the extension lines and the
   feature faces are **collinear**: for a horizontal dimension the boundary is an
   x coordinate and the real feature is a vertical native line at that x.
4. The existing closed-rectangle association cannot represent a span between two
   parallel lines, which is the majority of architectural dimensions.

## 2. Approaches compared

### Approach A — existing deterministic methods (baseline)

Closed-footprint association plus grid-axis classification. On WCU it produced 39
closed-footprint subjects and 1 withheld grid candidate; no subject for the 194
no-footprint supported spans. It does not satisfy the CR17 objective alone.

### Approach B — improved vector topology (selected)

Reconstruct the native feature line at each measured boundary by collecting
native stroke segments **perpendicular to the dimension line**, within a 1.0 pt
coordinate tolerance, merging collinear segments across a ≤ 6 pt gap, excluding
every dimension-apparatus stroke path on the page, and requiring exactly one
qualifying run (≥ 20 pt, within 60 pt of the dimension line). This is local,
bounded, per-page topology reconstruction over existing primitives.

Why it wins:

- **Precision:** 132 admitted, all with boundary offsets ≤ 0.00017 pt; 0
  comparison/finding writes; competing/missing evidence refused.
- **Recall:** 132 of 188 no-footprint stage-D rows (70 %), across 16 pages, both
  orientations, many scales, metric and imperial.
- **Traceability:** each subject persists the exact runs, extents, styles, path
  samples, boundary coordinates, dimension line, view and scale.
- **Cost:** shares one `SpatialIndex` per page with the grid pass. Full WCU
  re-index 55.14 s (62.47 s when the index was built twice), detect 0.66 s.
- **Offline/Windows:** pure Python + existing Shapely/`SpatialIndex`; no new
  dependency, no model, no license question.
- **Reproducibility:** deterministic; the identity contains no printed value.

### Approach C — local vision assistance

Not selected. The WP4A/WP4B/WP5 evidence already showed that a bounded local VLM
produced advisory candidates but **zero** admitted engineering bindings, and WP6A
showed raster-only sets lack native scale/termination authority. There is no
demonstrated technical case for adding vision to *vector* drawings that already
carry the needed geometry, and the real WCU set is vector-native. A vision path
would add cost, packaging weight and unproven precision without fixing a measured
failure. It remains a future option only for raster-only sets, which CR5 measured
as blocked by the absence of deterministic scale/termination authority.

## 3. Why not a building-element classifier

The evidence supports a **geometric subject** (the spacing between two native
lines), not a building-element identity. A rectangle or a collinear pair does not
prove "wall", "opening" or "duct". CR17 therefore introduces a value-independent
geometric subject with the explicit property `feature_to_feature_spacing` and does
not promote any candidate to a building-element class. This keeps the
subject-identity ladder honest:

- candidate graphical shape → no element class claimed;
- recognized/qualified element class → not implemented;
- type-level identifier → the existing printed-mark path only;
- physical instance → not implemented;
- engineering property correspondence → `feature_to_feature_spacing` (geometric).

## 4. Decision

Implement **Approach B** as the single bounded CR17 advance, and additionally let
the existing R-J1 dimension-chain and R-I1 duplicate-extent arithmetic checks
consume CR16's exact normalised imperial lengths (a unit-gate integration, not a
new pipeline). No vision dependency, model download, provider call, schema change
or cloud path is introduced.
