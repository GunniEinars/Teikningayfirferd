# GENERALIZATION-2 identity evidence

This directory preserves the sanitized evidence for the layout-adaptive drawing
identity slice. It contains no client PDFs, no rendered drawing crops and no
production database.

- `manual-ground-truth.json` — 14-page representative sample. Each entry records
  the page uid, the printed label, the printed value, the normalized value and
  the native text-span bounding boxes. Values were established from rendered
  title-block crops and raw span geometry; the engine's identity output was not
  used as the answer key.
- `ground-truth-score.json` — precision/recall against that sample (14/14).
- `before-after.json` — per-set before/after counts taken from
  `snapshots/generalization_1/baseline-summary.json` and isolated production runs
  of the GENERALIZATION-2 source tree.

The blind validation partition remains limited by raster-only pages and broken
native font encodings. See `GENERALIZATION_2_IDENTITY_ACCEPTANCE.md` for the
qualification verdict and the distinction between development, validation and
non-blind transfer results.
