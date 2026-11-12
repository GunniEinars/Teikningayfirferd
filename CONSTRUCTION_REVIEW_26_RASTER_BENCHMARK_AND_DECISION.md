# CONSTRUCTION REVIEW-26 — Raster Engineering Evidence, Benchmark and Decision

Status: read-only benchmark plus one bounded coverage-truth production correction.
No production raster admission was implemented.

## Evidence levels

CR26 measured five separate levels; a lower level is never reported as a higher
one:

1. geometry detected;
2. geometry assigned to a dimension;
3. dimension assigned to an engineering subject;
4. measurement numerically corroborated;
5. engineering check completed.

## Independent sources and rights (PROVEN)

### HABS Farnsworth House, HABS IL-1105

- NPS states: “Materials created for HABS, HAER, or HALS are in the public
  domain.”
- LOC rights advisory for the item: “No known restrictions on images made by the
  U.S. Government; images copied from other sources may be restricted.”
- Wikimedia Commons extmetadata for both selected files:
  `LicenseShortName = Public domain`, `UsageTerms = Public domain`.
- Two bounded sheets were acquired (sheet 3 plan; sheet 5 elevations/sections).
  Both are 7200 × 4800, 1-bit, Group-4 TIFF, 200 dpi metadata, 36 × 24 in.

| File | Bytes | SHA-256 |
|---|---|---|
| `sheet3.tif` | 99,046 | `421CC1712EF0CE08A14912E5D5C78F1C3247E9BD19FCB1F13CA98982EE0DBA3B` |
| `sheet5.tif` | 100,052 | `FE6CF9472E547AE99D02B9A21C5FCF380001149FAB67AAAAAD9D637A7DB62F08` |

These are genuine archival scans, not rasterized vector PDFs. They are historical
measured drawings, not contemporary multidisciplinary design coordination.

### Controlled derivatives

- Farmhouse page 10 (existing CC BY-SA educational source) was rendered at
  300 dpi and embedded as an image-only PDF. The derivative has 0 native text
  characters, 0 native drawings and 1 image. SHA-256
  `6D9C3B51031A83A04D91DBD969B7BAE3E5EBD1D03741448EA3B82C6C63B12B72`.
- HABS sheets were embedded as image-only PDFs at 2592 × 1728 pt. Both have
  0 native text characters, 0 native drawings and 1 image.

A rasterized derivative is a **derived benchmark**, not an independently scanned
professional drawing.

## Baseline: current production reviewer on the raster samples (PROVEN)

### HABS sheet 3 (plan)

- OCR run `run-20261110-144802-4a6b7a95`; index 113.4 s; 12/12 regions.
- 160 OCR lines, 70 numeric lines; both scale declarations read
  (`SCALE: 1/4"=1'-0"`, `SCALE: 1:48`, confidence 0.9587 / 0.9957).
- 4 admitted dimension annotations, all `observed`:
  `22'-0"`, `5'-0"`, `22'-0"`, `11'-04"`.
- 0 supported, 0 ambiguous, 0 geometric subjects, 0 comparisons, 0 findings.
- Fractional-inch text was not faithful: for example `77'-0 5/8"` was read as
  `77-4/8`, `5'-7 1/2"` as `5-7/2`, and `11'-0 1/8"` as `11'-0/8"`. The shared
  quantity parser correctly refused to coerce malformed notation.
- Before CR26 the contract reported `engineering_rules=complete` and
  `status=analyzed_with_no_reportable_findings`. After CR26 the same run reports
  `engineering_rules=partial`, `overall_status=partially_analyzed`, with an
  explicit raster/OCR limitation.

### HABS sheet 5 (elevations/sections)

- OCR run `run-20261110-145648-320a905e`; index 173.1 s; 12/14 regions, 2
  visible-content regions recognized no text.
- 169 OCR lines, 49 numeric lines, 10 scale lines; identity scale `1:48`.
- 0 admitted dimension annotations, 0 supported, 0 subjects, 0 comparisons,
  0 findings.
- After CR26: `engineering_rules=partial`, `overall_status=partially_analyzed`.

### Farmhouse page 10 controlled derivative

- OCR run `run-20261110-145318-3c4caa92`; index 53.3 s.
- 341 OCR lines, 186 numeric lines, 4 scale declarations
  (`SCALE: 1/2" =1'-0"`). Identity A1.7 (OCR title block).
- 12 admitted annotations, all `observed`; 0 supported, 0 subjects, 0
  comparisons, 0 findings; one page-scope view.
- After CR26: engineering partial, overall partially analyzed.

## Native-versus-raster geometry experiment (IMPLEMENTED, read-only)

An apparatus-first prototype was evaluated outside production:

- render grayscale;
- Otsu threshold;
- long axis-aligned strokes via a short morphological opening;
- retain a long stroke only when a real perpendicular stroke crosses each
  endpoint;
- return the retained strokes and termination strokes as the same compact
  primitive shape the production detector consumes.

| Page | Native supported | Raster supported | Matched | Missing | Extra supported |
|---|---|---|---|---|---|
| Farmhouse p10 | 3 | 5 | 2 | 1 | 3 |
| Farmhouse p23 | 2 | 1 | 1 | 1 | 0 |

On the matched p10 dimensions the raster dimension line and boundaries were
within about **0.5 pt**; the p10 run found 4 views, the same as native. The
full level-3 path (OCR text + raster geometry) produced **0 supported**
annotations: candidates were ambiguous or refused, because competing raster lines
remained and the OCR text was not a trustworthy fractional-inch reading.

Cost: render + geometry about **20–22 s per farmhouse page at 300 dpi**;
detector about 0.4–0.5 s. OCR was 53.3 s for the clean derivative, 113.4 s and
173.1 s for the two genuine 1-bit archival scans. Peak memory was not measured.

## Wrong matches, refusals and false refusals

- The production detector produced **extra supported annotations** on the
  controlled p10 derivative (`36"`, `6'`, `36"`) that the native run did not
  support. A manual oracle for every dimension was not available, so they are
  reported as unadjudicated, not as true or false.
- The p23 vertical `24"` dimension remained `ambiguous` because a competing
  longer raster line was present; the native run supported it. This is a **false
  refusal** at the raster level.
- No raster annotation entered a comparison, a subject identity, an engineering
  rule, a finding or a human review decision.

## Metric and imperial authority

- Imperial scale declarations were read correctly on both HABS sheets and on the
  farmhouse derivative.
- Metric raster measurement was **not** verified in CR26. The selected metric
  source pages with supported dimensions are rotated; the prototype deliberately
  supports upright pages only and refuses rather than guessing a coordinate
  transform.
- Scan DPI is not treated as drawing scale. The printed scale declaration is the
  only scale authority; a scale bar is not converted into scale authority.

## Dependency decision (PROVEN)

- No new production dependency was added.
- The prototype uses PyMuPDF rendering, NumPy thresholding/morphology and the
  existing Shapely-backed production spatial index. OpenCV is already part of
  the OCR qualification environment; it was not added to the native default
  engine.
- No SciPy, scikit-image or other scientific stack was installed or imported by
  production.

## Production decision

**NO PRODUCTION RASTER ADMISSION IN CR26.**

Reasons:

1. A line detector can recover apparatus, but the production detector still
   chooses between competing raster lines and produced extra supported
   annotations on a controlled page.
2. Architectural fractional-inch OCR text is not faithful at the available
   200 dpi archival scan resolution; the engine correctly refuses malformed
   notation rather than coercing it.
3. No existing engineering rule accepts non-native evidence. R-J1 explicitly
   excludes non-native origin; R-I1 requires a closed-footprint association that
   raster evidence does not establish. Admitting raster evidence would be a
   safety-policy change, not a bounded extension.
4. No genuine archival scan produced a qualified subject or a completed
   engineering check.

The smallest justified follow-up is a manual per-dimension oracle benchmark and a
bounded, explicitly advisory raster apparatus candidate class that is never
comparison-eligible. Only after that passes adversarial positive/negative controls
should an existing engineering check accept raster evidence.

## Professional multidisciplinary source search (bounded, 2026-11-10)

The search looked for a legally usable coherent architectural + structural (+
MEP) construction drawing package. It did not acquire one. The leads and exact
blockers are:

| Lead | Content | Rights | Decision |
|---|---|---|---|
| M. E. Rinker, Sr. School of Construction Management, University of Florida — Rinker Hall drawing archive | Architectural, landscape, structural, mechanical, plumbing, electrical, fire protection, civil/site utilities; full professional sheet register | Site states “Copyright © 2026 … All rights reserved. No part of this website may be reproduced or transmitted in any form … without prior written permission.” | **Not acquired.** No permission; do not download or redistribute. |
| ASCE/ASC67 “Open” 2018 problem drawings | Architectural 325 MB, structural 91 MB, mechanical 42 MB, electrical 51 MB, civil 31 MB | No license or permission statement found on the index page | **Not acquired.** Rights unproven. |
| American Farmhouse (freefarmhouse.com) | CC BY-SA 3.0 open-source architectural set; single-family house | CC BY-SA 3.0 stated in the drawing set | Not acquired in CR26; architectural only, no independent structural/MEP package |
| Glyn Davis Building Archive (University of Melbourne) | Structural drawings | CC BY-NC-SA; non-commercial share-alike | Already excluded by CR25; not imported |
| BIM4LCA / VTT | Architectural, structural, HVAC, electrical IFC models | CC BY-SA 4.0 | Already used as controlled model-derived evidence; not a PDF drawing package |
| buildingSMART Duplex Apartment | Architectural + discipline-specific IFC models | CC BY 4.0 | Controlled model-derived evidence only; not a professional PDF set |
| HABS/HAER/HALS (NPS / Library of Congress) | Historical measured drawings, including the Farnsworth House sheets | Public domain for U.S. Government material; individual externally sourced items may differ; two selected sheets checked | **Acquired (two sheets)** as genuine historical raster evidence; not contemporary multidisciplinary design coordination |

No new professional architectural + structural + MEP PDF package was acquired. The
permanent cross-discipline BETA source gap therefore remains **BLOCKED BY SOURCE
EVIDENCE / PERMISSION**, not by a comparison algorithm.

## Highest-value next step

The next step is **not** another line detector. It is a **raster apparatus oracle
benchmark**: manually adjudicate every dimension line, both terminations and the
declared scale on a small bounded set of genuine scans, then implement a
candidate class that can be measured against that oracle. Until then, raster
pages remain truthfully partial, not engineering-complete.
