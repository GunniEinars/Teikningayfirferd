# EV-15B-3b — PDF English 2/4: comparison text and the technical report body

Status: implemented, NOT committed, NOT reviewed, unreleased (for 0.10.1).
Queue entry: `EV-15B-3b` → `AWAITING_REVIEW`. Installed production remains 0.10.0.
No version was bumped: `REPORT_VERSION` stays 1.5.42 (3a bumped it once for the whole
English report), so no new PDF revision is claimed.

## What changed

Engine Python only (`bim_review_engine/`), no desktop, Rust, schema, rule, contract or
production-data change.

1. `bim_engine/report_pdf.py`
   - New `_t`-based helpers `_pres`, `_english_comparison_note`, `_cmp_reason`,
     `_cmp_reason_or_none`, `_cmp_page` and `_label`.
   - `_coverage_page_text`, `_cmp_reading`, `_cmp_side_label`,
     `_cmp_duplicate_submission`, `_cmp_grid_correspondence`, `_cmp_location`,
     `_cmp_basis` and `_cmp_detail_pairs` take an optional `locale` (default `"is"`,
     so every existing caller and test is unchanged). `_measurement_subject_note`,
     `_incl` and `_coverage_page_text` do too.
   - `_scope_label(options)` renders the resolved-scope label in
     `options.locale` (English labels from `cat_report_body`).
   - `render_report` renders the summary, coverage paragraphs, scope table, project
     block, drawing-set table, comparison tables and group headings through
     `cat_report_body`; comparison rows pass `locale` to the comparison helpers.
     The report title/subtitle, disclaimer, file-status labels, group titles/notes
     and V1 key/value row are locale-aware; the `*_IS` constants remain the
     Icelandic source.
   - English comparison labels (state, outcome, authority, value basis, property,
     direction, comparison type, notes/group notes, human-review heading, technical
     fallback, recorded reasons) come from the catalogue, never from a translated
     string; Icelandic continues to read `presentation_is` (byte-identical).
2. New `bim_engine/messages/cat_report_comparison.py` (473 keys total across both new
   files; snapshot 528 → 1,001).
   - `LABELS` mirrors, code for code, the shared presentation contract:
     `desktop/src/presentation_is.json` (Icelandic) and
     `desktop/src/presentation_en.json` (English) for comparison states (9),
     outcomes (18), authorities (6), value bases (35), comparison types (7),
     directions (6), properties (36), comparison notes (12), group notes (6),
     human-review labels (2) and fallbacks (8).
   - `REASON_KEYS` (44 exact engine reasons), `REASON_PATTERNS` (3 regex templates)
     and `REASON_FALLBACK` reproduce `presentation_is.localize_reason`'s behaviour in
     English. Two exact reason keys that contain a literal `{scale}` are skipped:
     `presentation_is` only ever reaches them through the regex patterns, and a
     template with an unfillable placeholder must not be registered as callable.
   - The comparison sentences: reading, side label, duplicate submission (all three
     branches), grid correspondence (both orientations, missing axis/values), location
     (statuses, missing/invalid coordinates, unknown PDF), basis, row labels, result
     string, mechanical explanations and the approximate-reading caveat.
3. New `bim_engine/messages/cat_report_body.py` — titles/subtitles, summary rows and
   table headers, every coverage paragraph and partial branch, the measurement-subject
   note, coverage limitations, scope rows/labels/inclusion values, project and V1 rows,
   drawing-set statuses, every comparison table row and note, the enumeration
   (singular/plural, stale note, omitted), stale/comparison-none text, group titles and
   notes, occurrence and empty-group text, limitations heading.
4. Tests (new): `tests/test_ev15b3b_text.py`, `tests/test_ev15b3b_report_pdf.py`,
   `tests/_ev15b3b_cases.py`, `tests/_ev15b3b_capture.py`, goldens
   `tests/golden/ev15b3b_text_is.json`, `tests/golden/ev15b3b_report_is.json`.
5. Documentation: `CHANGELOG.md`, `TESTING.md`, `ARCHITECTURE.md` ("Report language."),
   `AGENTS.md` (Latest slice state), this report, and the queue status.

## Evidence (measured on 2026-11-16, source tree only)

- Icelandic parity, comparison branches: the 64-case golden
  (`ev15b3b_text_is.json`) was captured from the **un-converted** producers before
  editing `report_pdf.py`; after the conversion `locale="is"` reproduces every case
  **byte for byte, 0 differences** (135 tests in `test_ev15b3b_text.py`, including the
  English-letter-free and claim checks).
- Icelandic parity, reports: `ev15b3b_report_is.json` captured pre-edit from both
  report kinds on the phase-5D fixture; after conversion the extracted text is
  **identical, 0 differences** (`test_icelandic_report_text_is_unchanged`).
- Coverage body branches: a synthetic `analysis_coverage` exercises every coverage
  paragraph and both partial branches; the exact Icelandic sentences and their English
  counterparts are asserted (`test_coverage_branch_sentences_in_both_languages`), and
  the Icelandic phrases are absent from the English text.
- Comparison body: a synthetic 3-comparison report (one equal, one different, one
  stale) in both languages asserts English headings/rows, the stale marker, and the
  absence of the Icelandic counterparts; the Icelandic wording is asserted separately.
- English vocabulary is the interface's own: a test compares every catalogue label to
  the Icelandic value in `presentation_is.json` **and** the English value in
  `presentation_en.json` (so drift breaks the test).
- Catalogue snapshot: `python tools/ev15b_catalogue_snapshot.py --write` wrote
  1,001 keys; `--check` exits 0.
- Combined regression run (all passing, 670 tests):
  `python -m pytest tests/test_ev15b3b_text.py tests/test_ev15b3b_report_pdf.py
  tests/test_phase5d_report.py tests/test_core_reports_1_consistency.py
  tests/test_presentation_is.py tests/test_v2_comparison_pipeline.py
  tests/test_v2_native_specification_comparison.py tests/test_core_q12_grid_correspondence.py
  tests/test_core_q7_comparison_relationship_truth.py tests/test_core3b_cross_revision.py
  tests/test_core3bp_pdf_truth.py tests/test_core3af_failure_propagation.py
  tests/test_phase27_pdf_localization.py tests/test_pdf_template.py
  tests/test_report_terminology.py tests/test_report_export_honesty.py
  tests/test_construction_review_8_foundation.py tests/test_ev11a_identity_coverage.py
  tests/test_offline_core2rf.py tests/test_ev15b0_catalogue_integrity.py
  tests/test_ev15b3a_text.py tests/test_ev15b3a_report_pdf.py -q`
  → **670 passed in 90.44s**.
- Earlier batches (same tree, before the final two test additions) also passed:
  99 tests (report batch 1), 131 (batch 2), 37 + 1 skipped (batch 3), 307 (EV-15B
  batch), 105 (comparison/Q12/Q7), 31 (assistant/consistency), 145
  (3b + phase-5D).

## Claims/limits kept

- "Possible difference" → "possible inconsistency" (never "error"); the Icelandic
  "Þetta er ekki staðfest hönnunarvilla" → "This is not a confirmed design defect".
- Grid correspondence → "type-level agreement … not a confirmed physical grid line and
  not engineering approval".
- Stale comparisons → "STALE — not confirmed in the current analysis", "shown only in a
  separate history section; … not counted in current totals".
- Duplicate submission keeps "does not add a new drawing number" and "not a confirmed
  design defect".
- Coverage paragraphs keep every "not a positive confirmation" / "not a confirmed
  construction defect" negation.

## Deliberately still Icelandic in an English report (owned by later slices)

These are outside the EV-15B-3b scope and are called from the converted body without a
locale, so an English report still contains them:

- `_cover` chrome (cover key/value labels, cover disclaimer, footer line, report date
  formatting) and the management body — EV-15B-3c/3d.
- `_input_accountability_section` ("Inntök og ábyrgð") — EV-15B-3d.
- `_package_review_section` / `_drawing_set_review` ("Teikningasafn og tilvísanir") —
  EV-15B-3c.
- `_ai_section` ("Uppruni niðurstaðna") — EV-15B-3d.
- `_issue_group_section`, `_issue_occurrence_index_section`, `_finding_block`,
  `_evidence_text` ("Mál og tilvik", finding blocks/evidence) — EV-15B-3c.
- The `_drawing_set_review` failure reason and the coverage limitations produced by
  unconverted modules (declared in EV-15B-3a).
- Stored finding text / comparison `reason` that has no stored English message: the
  stored engine text is shown verbatim in the technical record (declared data); the
  friendly "Recorded explanation" row shows the honest English fallback.
- `_comparison_subject_rows` (3c) and the management body call `_cmp_side_label` /
  `_coverage_page_text` without a locale, so they stay Icelandic until their slices.

## Observations for the reviewer

- `_scope_label` is also called by the cover and the management body. It now renders
  English when `ReportOptions.locale == "en"`, so the English cover/management scope
  line is English while the rest of those areas stays Icelandic until 3c/3d. This is
  truthful and in scope (the function is in the 3b line range) but is a visible
  cross-slice effect.
- The shared comparison vocabulary is duplicated into a Python catalogue because the
  frozen `bim_bridge` bundles only `presentation_is.json`; loading
  `presentation_en.json` at runtime would have required a packaging change and would
  silently fall back to Icelandic in the installed app. The mirror test ties the
  catalogue to both JSON contracts.
- No `REPORT_VERSION` bump and no `/Lang` marker (3a decision). No `memory.remember`.

## Not verified

- Native GUI / installed application; a 0.10.1 package; any real drawing.
- The sections owned by 3c/3d (see the declared list) in an English report.
- English wording on a real rendered page (only the synthetic phase-5D/comparison
  fixtures were rendered).

## Files

- `bim_review_engine/bim_engine/report_pdf.py`
- `bim_review_engine/bim_engine/messages/__init__.py`
- `bim_review_engine/bim_engine/messages/cat_report_comparison.py` (new)
- `bim_review_engine/bim_engine/messages/cat_report_body.py` (new)
- `bim_review_engine/tests/_ev15b3b_cases.py`, `_ev15b3b_capture.py` (new)
- `bim_review_engine/tests/test_ev15b3b_text.py`, `test_ev15b3b_report_pdf.py` (new)
- `bim_review_engine/tests/golden/ev15b3b_text_is.json`,
  `ev15b3b_report_is.json` (new)
- `bim_review_engine/tests/golden/ev15b_catalogue_snapshot.json` (528 → 1,001)
- `CHANGELOG.md`, `TESTING.md`, `ARCHITECTURE.md`, `AGENTS.md`
- `docs/deepseek/QUEUE.md` (status), this report
