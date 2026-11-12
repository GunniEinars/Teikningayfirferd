# CONSTRUCTION REVIEW-5 — RASTER GEOMETRY FEASIBILITY

Status: bounded feasibility evaluation. **No production activation.** The probe
is an evaluation tool under `snapshots/construction_review_5/tools/`, not a
geometry engine and not a second evidence store.

---

## 1. Question

The application has no validated raster line/termination geometry. Mixed and
raster sheets therefore cannot contribute engineering dimension evidence, even
when the local OCR reads their printed values. CR5 asked whether the packaged
OpenCV toolchain can recover drawing-like line and endpoint geometry well enough
to justify a future raster qualification contract.

The question is deliberately narrower than "can we compare scanned dimensions?".
A raster route is only defensible if it can eventually produce the **existing**
evidence model with explicit raster provenance **and** independent scale and
termination authority. This probe measures only the first part.

## 2. Method

`snapshots/construction_review_5/tools/raster_geometry_probe.py`:

- Synthetic raster scenes with known ground truth: an outer rectangle, an
  internal vertical, a dimension line and two end ticks (8 ground-truth lines),
  plus a printed value and Gaussian noise. Ground truth is transformed with the
  same rotation matrix as the image, so rotation is not scored unfairly.
- Detection: grayscale → Gaussian blur → Canny (50/150) → probabilistic Hough
  (`threshold=40`, `minLineLength=35`, `maxLineGap=6`).
- Matching: a truth line is recovered when a detected segment lies within a
  12 px band and covers at least 60 % of its span. Endpoint error is a coarse
  quality signal, not an engineering tolerance.
- Real observation: one real full-page raster drawing
  (`case-USK23020107`, `7b826f5a-…pdf`, page 0), rendered at 200 dpi and bounded
  to 2000 px on the long side. No ground truth exists for this page; only
  segment count and orientation mix are reported.

Environment: OpenCV `5.0.0` (the pinned OCR environment), CPU only. Runtime is a
single image in memory; no PDF is modified.

## 3. Measured results

Synthetic ground-truth scenes (`snapshots/construction_review_5/raster-feasibility.json`):

| Rotation | Detected segments | Truth matched / 8 | Recall | Mean endpoint error | Unmatched detections |
|---:|---:|---:|---:|---:|---:|
| 0° | 12 | 6 | 0.75 | 2.51 px | 6 |
| 1° | 44 | 2 | 0.25 | 6.81 px | 42 |
| 3° | 15 | 6 | 0.75 | 9.29 px | 9 |

Real raster sheet:

| Metric | Value |
|---|---:|
| Rendered size | 2000 × 1413 px |
| Detected segments | 929 |
| Horizontal / vertical / other | 750 / 126 / 53 |
| Median segment length | 54 px |
| Detection time | 0.067 s |

## 4. Interpretation

- A simple Hough detector recovers clean synthetic lines at 0° and 3° with low
  endpoint error, but **fragments badly at 1°** (44 segments, 2 matched). A
  small scan skew is not a cosmetic problem: it breaks span coverage and makes
  the detected segment set unstable.
- On a real A1-scale raster sheet the detector returns **929 segments**, most
  of them short (median 54 px): hatching, text strokes, symbols, borders and
  drawing line fragments are indistinguishable at this stage. There is no
  semantic separation between a dimension line, a hatch stroke and a border.
- The probe produces **no scale declaration, no verified termination semantics
  and no source-aligned evidence model**. A line in image coordinates is not a
  measured engineering span.
- The detector's runtime is cheap (0.067 s per sheet), but that is irrelevant
  while the precision/authority problem is unsolved. Treating raw Hough output
  as geometry would lower the existing evidence bar.

## 5. Decision

**DEFER. Production activation is NOT AUTHORIZED.**

The line-recovery component is not sufficient to establish raster geometry. The
following prerequisites are missing and each requires independent evidence:

1. an independent raster scale declaration or a verified scale-bar binding;
2. verified termination semantics in image coordinates (not stroke endpoints);
3. a source-aligned raster evidence model with explicit raster provenance;
4. a precision/recall qualification against real scanned drawings with ground
   truth;
5. an explicit engineering review of the raster authority rules.

## 6. What would change the decision

A future slice could move to ADOPT only if it demonstrates, on real scanned
construction drawings with ground truth:

- stable line/termination recovery under real skew and scan noise;
- independent scale evidence that is not inferred from the value being checked;
- exact source-region alignment and auditability;
- a precision/recall and false-positive rate that does not weaken the native
  Stage-D contract;
- a review of how raster evidence would be labelled so it can never be
  mistaken for native vector authority.

Until then, a raster sheet remains documentary-OCR-only: it can contribute
qualified identity (title-block OCR) and advisory documentary candidates, but no
engineering dimension comparison.

## 7. Authority boundary

The probe does not write to a project database, does not create a
`visual_comparison`, `visual_finding`, `dimension_annotation`, identity or
relationship, and does not promote any observation to native Stage-D authority.
It is evidence for a decision, not a capability.
