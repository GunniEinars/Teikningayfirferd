# EV-6B — Private annotated crops so the reviewer can judge three populations by eye

**Why (reviewer, after EV-6A).** I opened 4 of the 20 EV-6A locator rows (arrow/tick-terminated,
"no usable extension-line pair") in the real PDFs: 3 of 3 readable ones are real dimensions with
architectural ticks or arrowheads, and the extension lines are drawn. So the largest recoverable loss
(1,753 readings) is probably an extractor limitation, not a non-dimension. One locator crop was blank
(page frame/rotation mismatch), and the locator gives no overlay of what the engine persisted, so I
cannot tell whether the persisted selected boundaries are the true extension lines. Three questions
decide the next engineering step and cannot be answered by counts alone:

* A. Tick/arrow-terminated readings (1,753): are the persisted selected boundaries the real extension
  lines? (If yes, accepting this terminator convention is safe; if no, accepting it would create
  wrong extents and false findings.)
* B. Readings that are `contradicted` by their own drawn extent (310 in EV-6A S6): are they real
  drafting mismatches, wrong extent selection, wrong scale attribution, or not dimensions? (This is
  the precision a standalone "dimension contradicts its own drawing" check would have.)
* C. `not_a_linear_dimension` numeric annotations (2,293, S1): are they really not dimensions?

This phase only PRODUCES the evidence for me to look at. It does not judge and does not change anything.

**Depends on:** EV-6A accepted. Read-only on the EV-0A disposable roots and the original PDFs; no
re-index, no production change, no network/provider/OCR. Held-out family excluded.

**Allowed new files only:** `snapshots/ev1/tools/ev6b_overlay_samples.py`, one unit test file,
`snapshots/ev1/results_6b.json` (counts and class names only), `docs/deepseek/reports/EV-6B.md`.
All images and the sample index go ONLY under `%TEMP%\kilo\ev6b\` (never in the repo, never printed).
Tool/report output: counts and class names only; never drawing text, printed values, titles, file
names, identifiers or coordinates.

## Steps

1. **Deterministic stratified samples** (sorted keys, fixed seed; spread over families and over
   distinct pages; never two samples from the same view; exclude the held-out family):
   * A: 24 readings from `no_usable_extension_line_pair.arrow_only_no_extension_line`
   * B: 40 readings from S6 `contradicted` (stratify: 10 per family-bucket where available, include
     the `agrees_at_another_declaration`, `view_mixed` and `agrees_at_none` sub-buckets if they
     intersect; report the stratum sizes)
   * C: 20 readings from S1 `unclassified_numeric_annotation`, half from views with more than 10
     annotations and half from views with 10 or fewer
2. **Render one annotated PNG per sample** (PyMuPDF, 160 dpi, crop about 250 x 250 pt around the
   annotation text box, enlarged to include the persisted selected boundaries/extension lines if
   they are further away, capped at 700 pt per side). Overlay in distinct colours: the annotation
   text box; the persisted selected boundaries (both ends) as full lines; the persisted dimension
   line if present; for group B also the measured extension span and a small legend of the declared
   scale denominator and the implied denominator (these numbers are allowed in the PRIVATE image
   only). Use exactly the same coordinate frame the engine persisted: apply the page rotation and the
   crop box consistently. **Frame guard (required):** before rendering a sample, extract the native
   text inside the persisted text box from the PDF with the same frame; the sample is `frame_ok` only
   if it yields non-empty text containing the annotation's digits. Report `frame_ok` / `frame_failed`
   counts per group; if more than 5 % of a group fails, STOP that group and report the failure class
   instead of rendering guessed boxes. (This explains the blank crop seen in EV-6A for one family;
   state the cause.)
3. **Private index** `%TEMP%\kilo\ev6b\index.json`: for each sample id, group, family, sub-bucket and
   image path, plus the persisted facts a reviewer needs (ratio, implied denominator, corroboration
   status, terminator class). The reviewer opens the images; DeepSeek does not classify them.
4. **Public result** `results_6b.json`: per group: stratum sizes, sampled counts, `frame_ok` /
   `frame_failed`, per-family counts. Nothing else.
5. **Tests** on synthetic PDFs in `tmp_path`: frame guard passes for a known text box and fails for a
   shifted/rotated frame; sampling is deterministic and never takes two samples from one view; the
   overlay image is produced and non-blank; privacy scan of `results_6b.json`.
6. **Report** in the 10 headings; heading 3 carries the stratum and frame tables only. Do NOT include
   any judgement about what the images show and do NOT recommend building.

## Done when

`results_6b.json`, the report, the private index and 84 images (or the explained `frame_failed`
shortfall) exist. No commit/push/tag. Do not start any other entry. Do not open or describe the images
in the report.
