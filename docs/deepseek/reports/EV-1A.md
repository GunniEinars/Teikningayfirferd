# EV-1A — Feasibility of in-place printed-value edits (tooling only)

## 1. Phase and goal

Prove that a printed native number can be changed in place in a disposable copy of a real PDF
without disturbing anything else, that the page still renders with only the target region's pixels
changed, and that the production extractor reads the changed number as native text at the same
place.

## 2. Files changed and files deliberately left untouched

Added (the only files the phase allows):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/mutate_pdf.py` | One measurement tool: `replace_native_text(pdf_in, pdf_out, page_index, bbox, old_text, new_text)` plus the per-family feasibility harness. Uses PyMuPDF for redaction/insertion/rendering and the production extractor for the final check. Prints counts/booleans only; mutated values go to a `%TEMP%` ledger. |
| `snapshots/ev1/tools/test_mutate_pdf.py` | One unit test: a code-generated PDF, one value changed, baseline/box preserved, all other text unchanged, non-target pixels identical. |
| `docs/deepseek/reports/EV-1A.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-1A Status cell only (`READY` → `IN_PROGRESS` →
`AWAITING_REVIEW`).

Deliberately untouched: all production Python/Rust/TypeScript source, all tests under
`bim_review_engine/tests` and `desktop/`, `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`,
`ARCHITECTURE.md`, existing `snapshots/ev0/**` evidence and tools, `dist/`, USB/installers, the
installed 0.9.7 application, `%LOCALAPPDATA%\Teikningayfirferd`, and the held-out family (not
copied, opened, indexed, counted or named).

### Reuse audit (step 1)

- No existing in-place value-mutation tool exists. `Grep` for `add_redact_annot`/`apply_redactions`
  over `snapshots/`, `bim_review_engine/` and `desktop/` returned no file; there is no prior
  redaction tool to extend.
- Existing value-change work is generation, not editing: the CR18/CR19 A/B work and the CR27/CR28
  changed-value cases materialise new PDFs or image-only derivatives (tests such as
  `test_construction_review_18_value_independence.py`, `test_construction_review_28_raster_chain.py`
  and many `test_construction_review_*` files build pages with `insert_text`); they do not edit a
  real PDF in place.
- Reused: PyMuPDF (the engine's own PDF library); the production extractor
  `bim_engine.extraction.extract_page`; `page.get_text("dict")` span text/bbox/origin/font evidence;
  the EV-0A disposable copies (`%TEMP%\kilo\ev0\<family>\src` and read-only databases) and the
  EV-0B annotation evidence (`dimension_annotations.printed_text` + `text_bbox_json`) to choose
  annotation-backed numeric spans.

## 3. Behaviour

None: measurement only. No production source, API, schema, rule, version, UI string or report
behaviour changed. The tool and its test live only under `snapshots/ev1/`.

**Tool contract.** `replace_native_text(pdf_in, pdf_out, page_index, bbox, old_text, new_text)`
returns a `MutationResult` with: `success`, `edit_saved`, `font_kept`, `font_source`,
`bbox_before/after`, `bbox_close`, `bbox_edges_within_2pt`, `bbox_origin_within_2pt`,
`bbox_overlap_ratio`, `native_text_found`, `engine_text_found`, `pixels_only_in_region`,
`outside_diff_pixels`, `outside_max_delta`, `page_rotation` and `failure_reason`. It never returns
the drawing text; the harness writes the old/new values to a `%TEMP%` ledger that was not opened.

**Success definition used.** An attempt succeeds only when all of (a) the edit was saved, (b) the
changed value is native text after re-extraction, (c) it is at the same place (baseline origin
within 2 pt and boxes overlap by at least half of the smaller box; the strict all-edge test is
recorded separately), (d) the production `extract_page` returns the new value, and (e) only the
target region's pixels changed (zero differing pixels outside bbox + 8 pt at 2× zoom). Font kept
or replaced is recorded but is not a success condition (the phase records it, it does not gate it).

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Tool test | `python -m pytest snapshots/ev1/tools/test_mutate_pdf.py -q` | **2 passed** (code-generated PDF: value changed; bbox within 2 pt; all other words unchanged; non-target pixels identical; production extractor sees the new value) |
| Compile | `python -m py_compile snapshots/ev1/tools/mutate_pdf.py snapshots/ev1/tools/test_mutate_pdf.py` | OK |
| Feasibility run | `python snapshots/ev1/tools/mutate_pdf.py feasibility --inventory snapshots/ev0/inventory.json --work-root %TEMP%\kilo\ev1\run4 --per-family 40` | **315 attempts, 291 successes (92.4 %), 10 families with attempts**; summary JSON is counts-only under `%TEMP%\kilo\ev1\run4\feasibility-summary.json` |
| Core text checks | same run | `edit_saved` **315/315**, `native_text_found` **315/315**, `bbox_close` **315/315**, `engine_text_found` **315/315** |
| Pixel criterion | same run | `pixels_only_in_region` **291/315**; the only failure reason is `pixels_changed_outside_region` **24/315** |
| Save-only control | throwaway probe, 3 pages of one family, plain `doc.save` with no edit | **3/3 pages byte-identical** after rendering; the out-of-region pixels are caused by the redaction/insertion, not by saving |
| Reuse search | `Grep` `add_redact_annot\|apply_redactions` in `snapshots/`, `bim_review_engine/`, `desktop/` | **0 files**; no prior in-place mutation tool |

### Per-family feasibility (denominators explicit)

`font kept` = exact base-14 family without a style, or the original embedded font bytes. All other
attempts still produced native text in a standard font; the font is replaced, not the value.

| family | attempts | successes | rate | font kept | failure-reason histogram |
|---|---:|---:|---:|---:|---|
| case-USK23020107 | 40 | 40 | 40/40 (100 %) | 40 | — |
| case-USK23050295 | 7 | 6 | 6/7 (85.7 %) | 0 | pixels outside 1 |
| case-USK23070155 | 40 | 40 | 40/40 (100 %) | 0 | — |
| case-USK23100364 | 26 | 26 | 26/26 (100 %) | 0 | — |
| case-USK24020089 | 40 | 40 | 40/40 (100 %) | 0 | — |
| case-USK24030047 | 40 | 18 | 18/40 (45.0 %) | 0 | pixels outside 22 |
| case-USK24100226 | 2 | 2 | 2/2 (100 %) | 0 | — |
| set-a | 40 | 40 | 40/40 (100 %) | 0 | — |
| set-b | 40 | 40 | 40/40 (100 %) | 0 | — |
| bench-wcu | 40 | 39 | 39/40 (97.5 %) | 0 | pixels outside 1 |
| **total** | **315** | **291** | **291/315 (92.4 %)** | **40/315 (12.7 %)** | **pixels outside 24** |

Of the 315 attempts, **231** used a metric-compatible standard substitute (for example an Arial
name mapped to Helvetica), **44** used a blind Helvetica fallback, **40** kept an exact base-14
family, and **0** reused the original embedded font bytes. The last point is a finding: PyMuPDF
could not extract a re-insertable TrueType/OpenType file for the sampled fonts, so no mutation is
byte-identical in font. A replaced font means the mutated value is still native text and is
extracted by the engine, but it is a small departure from a real drafting error (glyph shapes,
weight and possibly width differ). This is reported, not hidden.

### Other recorded measurements

- **Page rotation:** 129 attempts on `/Rotate 0` pages, 150 on `/Rotate 90` and 36 on `/Rotate 270`.
  Rotated pages were not a failure source by themselves: all text/location checks passed on them.
- **Pixel-failure magnitude:** case-USK24030047 **393 differing pixels, max delta 37** (out of 255)
  per affected page; case-USK23050295 **104 pixels, max delta 228**; bench-wcu **19 pixels, max
  delta 255**. In case-USK24030047 a follow-up probe found the differing pixels far from the
  target (up to ~1169 pt) with the same 393-pixel count on every affected page, while a plain save
  alone was pixel-identical on the three pages tested; the cause was not established and is recorded
  as a limitation.
- **Numeric sample:** annotation-backed numeric native spans (the dimension/level/property-value
  classes EV-0B counted), up to 40 per family, spread round-robin over pages. The mutation is a
  same-length change of the last digit (for example a level's last decimal digit or a dimension's
  unit digit); `replace_native_text` accepts any `new_text`, so EV-1B can choose other magnitudes.

### Families with no attempts

- **11 indexed families have 0 native pages** (`case-0-51`, `case-123-64`, `case-157-85`,
  `case-205-65`, `case-279-62`, `case-332-67`, `case-440-83`, `case-613-94`, `case-732-91`,
  `case-747-95`, `case-89-87`). No native text can be mutated; OCR was not authorized. Their
  attempts are 0 and their rate is undefined, not 0 %.
- **8 non-indexed benchmark/working-copy entries** were skipped (`not_indexed`): the HABS scans
  (TIFF/PNG), the two IFC model groups, the benchmark working copies and the CR24/CR25/CR26
  controlled derivatives. They are not real families for this measurement.

### Gate statement (step 5)

The gate is **not triggered**. The success rate is below 50 % on one family only
(`case-USK24030047`, 18/40 = 45.0 %), not on every family. Eight of ten attempted families are at
or above 85.7 %, seven are 100 %, and the overall rate is 291/315 = 92.4 %. The text-level edit is
315/315; the only failure mode is the strict zero-out-of-region-pixel criterion. The smallest
alternative for EV-1B, if the strict criterion is kept, is to use the families that pass it (all
except case-USK24030047) or to record the bounded out-of-region delta for that family; this phase
does not build that alternative.

## 5. Not verified / limitations / assumptions

- **Non-blind evaluation.** These are the already known corpus families and sets; no untouched real
  professional family exists on this host. Counts describe known data only.
- **Strict pixel criterion fails on 24/315 attempts**, all on three families. The affected region
  is a page-level rendering artifact, not a target-location error: all 315 attempts passed the
  text, baseline and engine-extraction checks. The cause of the artifact was not established.
- **Font fidelity is limited.** 0 original embedded fonts were reused; 231 attempts used a
  metric-compatible substitute and 44 a blind fallback. The value is native text, but the glyph
  shapes/weight can differ from the original. A real drafting error would usually keep the original
  font. EV-1B must record `font_source` per mutation so a recall difference cannot be blamed on the
  font.
- **Bbox criterion is "same place", not all-edge equality.** The tool requires the baseline origin
  within 2 pt and at least half-box overlap; a replacement font can change the box height by a few
  points. `bbox_edges_within_2pt` is recorded for audit. This is a stated measurement definition,
  not a weakened success rule: a moved value fails.
- **Only same-length last-digit changes were sampled.** The tool accepts arbitrary `new_text`, but
  the feasibility table measures the same-length variant. A realistic error that changes the
  number's width or integer magnitude is supported but not measured here.
- **Raster-only families cannot be measured natively.** 11 indexed families have no native text;
  OCR is not authorized, so their mutation feasibility is unknown, not zero.
- **Target selection is annotation-backed.** The sample comes from `dimension_annotations` with
  numeric `printed_text`; it excludes numeric text that the engine did not annotate. It is the EV-0B
  class, not every numeric glyph on every page.
- **Disposable data.** All copies, mutated outputs and the ledger are under `%TEMP%\kilo\ev1\`;
  they are not release evidence. The ledger was not opened; the summary JSON contains counts only.
- **No timing claim.** The run completed, but per-attempt or total timing was not recorded.

## 6. Engineering-claim audit

**None.** This phase creates no finding, comparison, subject, review decision or authority tier and
makes no user-visible engineering statement. The only claims are measurement results:

| Statement | Evidence |
|---|---|
| "The changed value is native text at the same place" | `page.get_text("dict")` after the edit + the production `extract_page` over the saved output; `bbox_origin_within_2pt` and `bbox_overlap_ratio` in each result record. |
| "Only the target region's pixels changed" | PyMuPDF `get_pixmap` at 2× zoom, gray, unrotated frame; byte comparison outside the target bbox + 8 pt. The 24 failures are reported, not suppressed. |
| "Font kept/replaced" | Original span font name, `page.get_fonts`, `doc.extract_font`; the recorded `font_source` is `embedded`, `base14_same_family`, `metric_compatible_substitute` or `base14_fallback`. |
| "No prior tool existed" | Repository search for `add_redact_annot`/`apply_redactions` returned no files; existing value-change tests generate PDFs instead of editing them. |

## 7. Documentation updated

None. This phase changes no behaviour and the allowed-file list permits only the tool, its test, the
report and the queue status cell. No `CHANGELOG.md`, `TESTING.md` or `AGENTS.md` anchor was edited.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration or pinned test string changed. The
feasibility databases were the EV-0A disposable v18 databases, opened read-only; no production
database was opened or migrated.

## 9. Observations and risks

- **The edit tool works; the faithful-font problem is real.** All 315 attempts produced native text
  at the recorded place and the engine extracted the new value, but only 40/315 kept the exact
  font. A recall measurement that changes the glyph shapes may be measuring an artifact; EV-1B
  should record the font source and preferably restrict the oracle to base-14/embedded-font spans
  or treat replaced-font samples as a separate stratum.
- **One family has a page-level pixel artifact.** case-USK24030047 has 22/40 strict pixel failures
  (393 pixels, delta ≤ 37) far from the target, while plain saving was pixel-identical on the three
  pages tested. This is a
  limitation of redaction on those pages, not of value placement. If EV-1B needs the strict
  "nothing else changed" guarantee, exclude that family's affected documents or record the bounded
  deviation; do not weaken the criterion silently.
- **The numeric change is deliberately small.** A last-digit +1 change is a realistic single-digit
  error, but it may fall inside a rule's tolerance (for example a 2 % dimension tolerance). EV-1B
  must choose magnitudes that are inside and outside the relevant tolerances; this phase only
  proves the edit, not the detectability.
- **11 native-less families remain outside the oracle** unless OCR is separately authorized. Their
  absence from this table is a coverage limit, not evidence that a mutation would fail.
- **No schema, comparator, provider, OCR/VLM, scheduler, installer or installed-data change.**
  Nothing outside scope was changed; the dirty working tree was preserved (no reset, checkout,
  stash, clean or delete).

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up.
The held-out family was excluded entirely (not copied, opened, indexed, counted or named). No
network call, provider request, OCR inference or model ran. No installer was built, installed or
validated; no push, tag, commit or stage occurred. No other queue entry was started, no status other
than EV-1A's was edited, and no `ACCEPTED`/`READY` status was set.

VERDICT: PASS WITH DEFECTS (the strict zero-out-of-region-pixel criterion fails on 24/315 attempts:
22 on case-USK24030047 with ≤393 px and delta ≤37, 1 on case-USK23050295 with 104 px/delta 228, 1
on bench-wcu with 19 px/delta 255; 0 original embedded fonts were reusable and 275/315 used a
standard substitute) — self-acceptance only, not independent review.
