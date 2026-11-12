# CONSTRUCTION REVIEW-25 — Raster Engineering-Evidence Assessment

Status: read-only assessment; no production raster capability was added.

## Existing capability

The source already uses PyMuPDF (native text/vector and rendering), Shapely
(spatial/geometry predicates), Pillow (image operations), the existing OCR path
(PaddleOCR/ONNX Runtime CPU in the qualification environment) and a spatial
index. No SciPy, OpenCV, scikit-image or other scientific stack is imported by
the normal analysis path.

## Real evidence from prior controlled work

- CR5 measured an OpenCV raster-geometry probe on one real raster sheet:
  929 raw segments; synthetic recall 0.75 / 0.25 / 0.75 at 0° / 1° / 3°.
  The decision was **DEFER** because termination/scale authority was not
  established and false associations remained.
- CR16/CR17 established that image-only/mixed sheets can produce OCR text but
  no native dimension-line/termination geometry or independent scale, so OCR
  readings remain `observed` and are never comparison-admitted from OCR alone.
- CR5/CR6 qualified OCR documentary references and reduced OCR cost; they did
  not create raster engineering measurement authority.
- CR21 found that a raster-only all-discipline set cannot exercise the
  cross-discipline comparison gate; that is a source-evidence limitation, not a
  reason to add a CV library.

## What is lost in rasterized versions

- dimension-line and extension-line geometry, exact termination anchors;
- the printed scale relationship to measured geometry;
- native text/glyph identity for the subject mark;
- the source-coordinate evidence needed for a two-sided comparison.

OCR can recover some text and page-level title-block identity, but not a
subject-local dimension geometry or an independent scale. A raster line detector
alone would not solve the subject-binding and correspondence problem.

## Library decision

No new scientific library is justified. Adding OpenCV/scikit-image/SciPy would:

- increase installer size and frozen-engine surface;
- add a new dependency/licensing and reproducibility burden;
- not by itself establish scale, termination, subject or correspondence
  authority;
- risk a high false-association rate if admitted without independent evidence.

The existing PyMuPDF/Pillow/Shapely/OCR set is sufficient for the current
deterministic contract. Any future raster experiment must be a controlled,
read-only benchmark with independent ground truth and a measurable correctness
gain before production activation; it must not be enabled by default.

## Readiness verdict

**DEFER / NOT READY.** Raster engineering measurement remains unsupported. The
normal review reports this as an explicit limitation and never treats an OCR
value as a confirmed measurement.
