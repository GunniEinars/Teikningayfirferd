# CONSTRUCTION REVIEW-27 — Raster oracle, source quality and method evaluation

Date: 2026-11-10
Status: evidence record; production change is bounded and advisory.

## A. HABS source-resolution verification (PROVEN)

The CR26 Farnsworth TIFFs were checked against the Library of Congress public
service endpoints.

- `sheet3.tif` SHA-256 `421CC1712EF0CE08A14912E5D5C78F1C3247E9BD19FCB1F13CA98982EE0DBA3B`,
  7,200 × 4,800 px, 200 dpi, bitonal, 99,046 bytes.
- `sheet5.tif` SHA-256 `FE6CF9472E547AE99D02B9A21C5FCF380001149FAB67AAAAAD9D637A7DB62F08`,
  7,200 × 4,800 px, 200 dpi.
- Both byte-match the LOC public download `00003a.tif` / `00005a.tif`
  (`https://cdn.loc.gov/service/pnp/habshaer/il/il0300/il0323/sheet/00003a.tif`).
- The LOC technical-information page describes HABS/HAER archival masters as
  generally 400 dpi bitonal TIFF Group IV. The LOC public endpoint exposes only
  the 200 dpi service TIFF; `master` and `u` variants probed from this host
  returned HTTP 404. **The 400 dpi master is not publicly downloadable here.**
- No upscaling was performed or described as recovered detail.

Conclusion: the benchmark uses the best publicly available version, and it is a
reduced-resolution service derivative of an archival master. This is a genuine
source-quality limitation.

## B. Scale and coordinate authority

The checked transform is:

`source raster pixel → rendered PDF point (render zoom) → stored CropBox frame →
view-local declared scale → mm`

- Pixel-to-point mapping uses `RenderedImage.zoom`/`clip`; the detector's
  coordinates are converted back through the same clip origin.
- The page's `/Rotate` is refused by the pass (`rotated_page_refused`); the
  existing rotated-page native geometry work is untouched.
- Image DPI is never used as engineering scale authority. Numerical
  corroboration uses the annotation's already-established `applicable_scales`
  and the existing `_scale_error` rule (2% tolerance, 25.4/72 mm-per-point).
- The printed value is never used to select a line or segment.

## C. Independent oracle inventory

Records: `snapshots/construction_review_27/data/raster_apparatus_oracle.json`.

| Category | Cases |
|---|---|
| Genuine archival scan (HABS IL-1105) | 12 positive apparatus + 6 negative/refusal |
| Controlled rasterized professional PDF (WCU S101) | 2 confirmed + 2 two-half-span + 2 refusal/uncertain |
| Controlled rasterized educational PDF (Farmhouse) | 1 confirmed + 1 text-on-line refusal |

The 12 HABS-positive labels were adjudicated from:

1. the printed drawing and a rendered crop;
2. independently extracted perpendicular tick/extension coordinates on the
   dimension row (for the lower row: 318.96, 420.12, 816.12, 906.30, 1123.20 pt);
3. the declared 1:48 arithmetic (for example 22'-0" → 396.0 pt; measured
   396.36 pt, 0.09%);
4. a visual check that each segment contains its own printed value.

Labels were not chosen by the raster detector. The two WCU 13'-0 1/2" cases are
recorded as exploratory: the native vector extractor merged the two half-spans
because the ridge tick is a leader rather than a full crossing, while the raster
tick segmentation correctly split at the ridge. They are not counted as rigorous
positives.

## D. Detector comparison (same 12 HABS cases)

Record: `snapshots/construction_review_27/data/method_evaluation.json`.

| Method | Correct spans | Full-page time | Note |
|---|---:|---:|---|
| CR26 morphology collapse | **0/12** | 18.09 s | one continuous line is collapsed to one span; e.g. 22'-0" recovered as 1293.84 pt |
| CR27 tick segmentation | **12/12** | 0.885 s | max relative span error 0.44%; band cost ≈ 0.072 s/case |
| HoughLinesP alternative | **0/12 local** | 293.66 s | 5,220 H + 422 V segments; no local dimension-string segments |

The Hough alternative was rejected: it is much slower and produced no usable
dimension-string segmentation. More line pixels is not an engineering
improvement.

## E. Value independence (Gate D)

Same pixels and same text bbox; printed text changed from `22'-0"` to `25'-0"`:

- apparatus line/span identical: `(420.12, 1415.8, 816.48, 1415.8)`, 396.36 pt;
- 22' scale error 0.09% → `corroborated_advisory`;
- 25' scale error 11.92% → `withheld` with `span_does_not_match_declared_scale`;
- geometry was not redirected.

## F. Dependency decision

OpenCV (`5.0.0.93`, headless) and NumPy were already present in `.venv-ocr` and
are part of the OCR packaging payload. No new package was added. The production
module imports them lazily; a native-only build without the raster stack returns
`raster_stack_unavailable` and leaves native analysis unchanged.

## G. Source classes (kept separate)

- Genuine archival scan: HABS IL-1105.
- Native professional PDF: WCU 49-page bid set.
- Controlled rasterized professional PDF: WCU page S101 rendered to pixels.
- Controlled rasterized educational PDF: Farmhouse/Amatect page 23.
- Model-derived PDFs: BIM4LCA/clinic (prior slices; not used for raster claims).
- Synthetic fixtures: unit tests only.

Historical measured drawings are not claimed to demonstrate contemporary
multidisciplinary design coordination.
